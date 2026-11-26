import asyncio
import time
import uuid
from unittest.mock import AsyncMock, MagicMock, patch
import httpx
from openai import RateLimitError
import pytest
from httpx import ASGITransport, AsyncClient

from app.core.http_client import _extract_retry_after, retry_with_backoff
from app.main import app
from app.models.core import Paper
from app.services.gap_analysis_service import (
    clear_gap_analysis_cache,
    identify_research_gaps_and_future_scope,
)


def test_extract_retry_after_utility():
    """Verify _extract_retry_after handles response headers, body dicts, and regex strings."""
    req = httpx.Request("POST", "https://api.openai.com/v1/chat/completions")

    # 1. From response headers
    mock_resp1 = httpx.Response(429, headers={"retry-after": "12.5"}, request=req)
    exc_with_resp = RateLimitError("Rate limit exceeded", response=mock_resp1, body=None)
    assert _extract_retry_after(exc_with_resp) == 12.5

    # 2. From body details dict
    mock_resp2 = httpx.Response(429, request=req)
    exc_with_body = RateLimitError(
        "Resource exhausted",
        response=mock_resp2,
        body={"error": {"details": [{"retry_delay": "18s"}]}},
    )
    assert _extract_retry_after(exc_with_body) == 18.0

    # 3. From string regex
    exc_str = Exception("Please retry after 25 seconds due to quota limits")
    assert _extract_retry_after(exc_str) == 25.0

    # 4. Fallback on non-rate-limit
    assert _extract_retry_after(ValueError("Generic error")) is None


@pytest.mark.asyncio
async def test_gap_analysis_caching_and_invalidation():
    """Verify identify_research_gaps_and_future_scope caches synthesis results and clears properly."""
    workspace_id = uuid.uuid4()
    p1 = Paper(
        id=uuid.uuid4(),
        workspace_id=workspace_id,
        title="Surface Code Thresholds",
        year=2026,
        status="processed",
        structured_summary={"executive_summary": "Fault tolerant decoding analysis.", "limitations": ["Hardware cost"]},
    )
    p2 = Paper(
        id=uuid.uuid4(),
        workspace_id=workspace_id,
        title="Neural Syndrome Decoding",
        year=2025,
        status="processed",
        structured_summary={"executive_summary": "Neural decoding models.", "limitations": ["Inference latency"]},
    )

    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = [p1, p2]
    mock_db.execute.return_value = mock_result

    mock_llm_response = {
        "content": '{"analyzed_papers": [], "recurring_limitations": [{"theme": "Latency", "description": "High latency", "supporting_papers": []}], "conflicting_findings": [], "underexplored_areas": [], "research_gaps": [], "future_scope_recommendations": [], "validation_disclaimer": "Validated"}',
        "total_tokens": 150,
        "latency_ms": 50.0,
    }

    clear_gap_analysis_cache(workspace_id)

    with patch("app.services.gap_analysis_service.generate_chat_completion", new_callable=AsyncMock) as mock_llm:
        mock_llm.return_value = mock_llm_response

        # Call 1: Cache miss -> invokes LLM
        res1 = await identify_research_gaps_and_future_scope(mock_db, workspace_id)
        assert mock_llm.call_count == 1
        assert res1["metrics"]["cached"] is False
        assert len(res1["recurring_limitations"]) == 1

        # Call 2: Cache hit -> returns cached result, does NOT call LLM
        res2 = await identify_research_gaps_and_future_scope(mock_db, workspace_id)
        assert mock_llm.call_count == 1
        assert res2["metrics"]["cached"] is True

        # Call 3: Invalidate cache for workspace -> invokes LLM again
        clear_gap_analysis_cache(workspace_id)
        res3 = await identify_research_gaps_and_future_scope(mock_db, workspace_id)
        assert mock_llm.call_count == 2
        assert res3["metrics"]["cached"] is False


@pytest.mark.asyncio
async def test_retry_with_backoff_honors_retry_after():
    """Verify retry_with_backoff honors Retry-After header with appropriate delay."""
    attempts = 0

    req = httpx.Request("POST", "https://api.openai.com/v1/chat/completions")
    mock_resp = httpx.Response(429, headers={"retry-after": "0.02"}, request=req)
    rate_err = RateLimitError("Rate limit exceeded", response=mock_resp, body=None)

    async def transient_call():
        nonlocal attempts
        attempts += 1
        if attempts < 2:
            raise rate_err
        return "success"

    start = time.perf_counter()
    result = await retry_with_backoff(
        transient_call,
        max_retries=2,
        initial_delay=0.01,
        max_delay=0.1,
        jitter=0.005,
    )
    elapsed = time.perf_counter() - start
    assert result == "success"
    assert attempts == 2
    assert elapsed >= 0.02


@pytest.mark.asyncio
async def test_gap_analysis_graceful_fallback_on_upstream_429():
    """
    Verify that if the upstream LLM raises a 429 quota/rate-limit error and no cache exists,
    identify_research_gaps_and_future_scope gracefully synthesizes structured research gaps
    directly from the workspace papers' structured_summary fields without throwing an error banner,
    tagging metrics.fallback_mode = True.
    """
    workspace_id = uuid.uuid4()
    p1 = Paper(
        id=uuid.uuid4(),
        workspace_id=workspace_id,
        title="Scalable Quantum Low-Density Parity-Check Codes",
        year=2026,
        status="processed",
        structured_summary={
            "executive_summary": "Empirical analysis of qLDPC codes under circuit noise.",
            "methodology": "Syndrome measurement via specialized bipartite graphs.",
            "objectives": ["Evaluate syndrome decoding under high physical error rates."],
            "results": ["Threshold reached at 0.8% physical error rate."],
            "limitations": ["Syndrome extraction circuit depth scales quadratically."],
            "future_work_mentioned": ["Investigate single-shot decoding schemes to reduce circuit depth."],
        },
    )

    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = [p1]
    mock_db.execute.return_value = mock_result

    req = httpx.Request("POST", "https://api.openai.com/v1/chat/completions")
    mock_resp = httpx.Response(429, headers={"retry-after": "5"}, request=req)
    rate_err = RateLimitError("Rate limit exceeded: quota exhausted", response=mock_resp, body=None)

    clear_gap_analysis_cache(workspace_id)

    with patch("app.services.gap_analysis_service.generate_chat_completion", new_callable=AsyncMock) as mock_llm:
        mock_llm.side_effect = rate_err

        res = await identify_research_gaps_and_future_scope(mock_db, workspace_id)

        assert res is not None
        assert res["metrics"]["fallback_mode"] is True
        assert res["metrics"]["cached"] is False
        assert len(res["recurring_limitations"]) > 0
        assert len(res["research_gaps"]) > 0
        assert len(res["future_scope_recommendations"]) > 0
        assert "quadratic" in res["recurring_limitations"][0]["description"].lower()
        assert "single-shot" in res["future_scope_recommendations"][0]["research_direction"].lower()
        assert res["validation_disclaimer"] is not None


@pytest.mark.asyncio
async def test_persistent_db_synthesis_caching_and_worker_survival():
    """
    Verify persistent DB caching survives in-memory cache clears (worker restarts / shared Gunicorn workers)
    and invalidates cleanly when invalidate_workspace_synthesis_cache is triggered.
    """
    from app.core.database import AsyncSessionLocal
    from app.models.core import User, Workspace
    from app.services.synthesis_cache_service import (
        get_cached_synthesis,
        invalidate_workspace_synthesis_cache,
        set_cached_synthesis,
    )

    async with AsyncSessionLocal() as db:
        # Create temporary user and workspace
        test_user = User(
            id=uuid.uuid4(),
            email=f"cachetest_{uuid.uuid4().hex[:8]}@example.com",
            full_name="Cache Tester",
            hashed_password="hashed_test_pass",
        )
        test_ws = Workspace(
            id=uuid.uuid4(),
            user_id=test_user.id,
            name="Cache Test Workspace",
        )
        db.add_all([test_user, test_ws])
        await db.commit()

        try:
            ws_id = test_ws.id
            sample_result = {
                "analyzed_papers": [],
                "recurring_limitations": [{"theme": "Memory Overhead", "description": "High VRAM consumption"}],
                "research_gaps": [{"gap_id": "GAP-01", "title": "Memory compression"}],
                "future_scope_recommendations": [],
                "validation_disclaimer": "Validated",
                "metrics": {"cached": False, "fallback_mode": False},
            }

            # 1. Miss initially
            cached_before = await get_cached_synthesis(db, ws_id, "gap_analysis", "target_papers_1_2")
            assert cached_before is None

            # 2. Persist to DB
            await set_cached_synthesis(db, ws_id, "gap_analysis", "target_papers_1_2", sample_result, ttl_seconds=600)

            # 3. Hit in DB
            cached_after = await get_cached_synthesis(db, ws_id, "gap_analysis", "target_papers_1_2")
            assert cached_after is not None
            assert cached_after["research_gaps"][0]["gap_id"] == "GAP-01"

            # 4. Invalidation deletes DB cache
            await invalidate_workspace_synthesis_cache(db, ws_id)
            cached_invalidated = await get_cached_synthesis(db, ws_id, "gap_analysis", "target_papers_1_2")
            assert cached_invalidated is None
        finally:
            await db.delete(test_ws)
            await db.delete(test_user)
            await db.commit()

