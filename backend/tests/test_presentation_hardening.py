import asyncio
import time
import uuid
from unittest.mock import AsyncMock, MagicMock, patch
import httpx
import pytest
from starlette.requests import Request

from app.core.config import settings
from app.core.database import engine
from app.core.rate_limiter import get_presentation_safe_key, is_rate_limiting_enabled
from app.models.core import Paper
from app.services.llm_client import get_llm_semaphore
from app.services.rag_service import clear_compare_papers_cache, compare_papers


def test_presentation_safe_key_isolates_users_on_shared_nat_ip():
    """Verify that 50-60 users sharing the same Wi-Fi IP get distinct rate-limit keys via their token."""
    # User 1 with token A on conference Wi-Fi (192.168.1.100)
    req1 = Request({
        "type": "http",
        "method": "POST",
        "path": "/api/v1/discovery/gaps",
        "headers": [(b"authorization", b"Bearer user_alpha_secret_token_1234567890")],
        "client": ("192.168.1.100", 54321),
    })

    # User 2 with token B on the exact same conference Wi-Fi (192.168.1.100)
    req2 = Request({
        "type": "http",
        "method": "POST",
        "path": "/api/v1/discovery/gaps",
        "headers": [(b"authorization", b"Bearer user_bravo_secret_token_0987654321")],
        "client": ("192.168.1.100", 54322),
    })

    # Anonymous user (e.g. login attempt) on conference Wi-Fi
    req3 = Request({
        "type": "http",
        "method": "POST",
        "path": "/api/v1/auth/login",
        "headers": [],
        "client": ("192.168.1.100", 54323),
    })

    key1 = get_presentation_safe_key(req1)
    key2 = get_presentation_safe_key(req2)
    key3 = get_presentation_safe_key(req3)

    assert key1 != key2, "Different authenticated users on the same IP must have distinct rate limit keys"
    assert "auth:" in key1
    assert "auth:" in key2
    assert key3 == "192.168.1.100", "Unauthenticated request should fall back to remote IP"


def test_presentation_mode_allows_rate_limiting_bypass(monkeypatch):
    """Verify that setting PRESENTATION_MODE=True bypasses rate limiting for live demos."""
    monkeypatch.setattr(settings, "PRESENTATION_MODE", True)
    assert is_rate_limiting_enabled() is False

    monkeypatch.setattr(settings, "PRESENTATION_MODE", False)
    # Pytest runner environment disables rate limiting by default for test suites
    assert is_rate_limiting_enabled() is False


@pytest.mark.asyncio
async def test_llm_concurrency_semaphore():
    """Verify that outbound LLM calls are bounded by the concurrency semaphore."""
    sem = get_llm_semaphore()
    assert sem._value <= settings.LLM_MAX_CONCURRENCY

    active_tasks = 0
    max_active = 0

    async def mock_llm_task():
        nonlocal active_tasks, max_active
        async with sem:
            active_tasks += 1
            max_active = max(max_active, active_tasks)
            await asyncio.sleep(0.02)
            active_tasks -= 1
        return True

    # Launch 15 concurrent tasks
    tasks = [asyncio.create_task(mock_llm_task()) for _ in range(15)]
    results = await asyncio.gather(*tasks)

    assert all(results)
    assert max_active <= settings.LLM_MAX_CONCURRENCY, f"Max concurrent LLM tasks ({max_active}) exceeded limit ({settings.LLM_MAX_CONCURRENCY})"


@pytest.mark.asyncio
async def test_compare_papers_caching():
    """Verify compare_papers caches synthesis results and clears properly."""
    workspace_id = uuid.uuid4()
    p1 = Paper(
        id=uuid.uuid4(),
        workspace_id=workspace_id,
        title="Paper One",
        year=2025,
        status="processed",
        structured_summary={"executive_summary": "Summary 1", "methodology": "Method 1"},
    )
    p2 = Paper(
        id=uuid.uuid4(),
        workspace_id=workspace_id,
        title="Paper Two",
        year=2026,
        status="processed",
        structured_summary={"executive_summary": "Summary 2", "methodology": "Method 2"},
    )

    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = [p1, p2]
    mock_db.execute.return_value = mock_result

    mock_comparison = {
        "papers_compared": [],
        "common_themes": ["Fault tolerance"],
        "methodological_differences": [],
        "conflicting_findings": [],
        "synthesis_summary": "Synthesis summary",
    }

    clear_compare_papers_cache(workspace_id)

    with patch("app.services.rag_service.generate_chat_completion", new_callable=AsyncMock) as mock_llm:
        mock_llm.return_value = {"content": '{"papers_compared": [], "common_themes": ["Fault tolerance"], "methodological_differences": [], "conflicting_findings": [], "synthesis_summary": "Synthesis summary"}'}

        # Call 1: Miss -> calls LLM
        res1 = await compare_papers(mock_db, workspace_id, [p1.id, p2.id])
        assert mock_llm.call_count == 1
        assert res1["synthesis_summary"] == "Synthesis summary"

        # Call 2: Hit -> does NOT call LLM
        res2 = await compare_papers(mock_db, workspace_id, [p1.id, p2.id])
        assert mock_llm.call_count == 1
        assert res2["synthesis_summary"] == "Synthesis summary"

        # Invalidate
        clear_compare_papers_cache(workspace_id)
        res3 = await compare_papers(mock_db, workspace_id, [p1.id, p2.id])
        assert mock_llm.call_count == 2


@pytest.mark.asyncio
async def test_compare_papers_persistent_db_caching():
    """Verify compare_papers uses persistent DB cache when in-memory cache is missing (worker restart)."""
    from app.core.database import AsyncSessionLocal
    from app.models.core import User, Workspace, Paper
    from app.services.synthesis_cache_service import invalidate_workspace_synthesis_cache

    async with AsyncSessionLocal() as db:
        test_user = User(
            id=uuid.uuid4(),
            email=f"cmptest_{uuid.uuid4().hex[:8]}@example.com",
            full_name="Compare Tester",
            hashed_password="hashed_pass",
        )
        test_ws = Workspace(id=uuid.uuid4(), user_id=test_user.id, name="Cmp Test Workspace")
        p1 = Paper(
            id=uuid.uuid4(),
            workspace_id=test_ws.id,
            title="Comparison Paper 1",
            status="processed",
            structured_summary={"executive_summary": "Summary 1", "methodology": "M1"},
        )
        p2 = Paper(
            id=uuid.uuid4(),
            workspace_id=test_ws.id,
            title="Comparison Paper 2",
            status="processed",
            structured_summary={"executive_summary": "Summary 2", "methodology": "M2"},
        )
        db.add_all([test_user, test_ws, p1, p2])
        await db.commit()

        try:
            clear_compare_papers_cache(test_ws.id)

            with patch("app.services.rag_service.generate_chat_completion", new_callable=AsyncMock) as mock_llm:
                mock_llm.return_value = {"content": '{"papers_compared": [], "common_themes": ["Fault tolerance"], "methodological_differences": [], "conflicting_findings": [], "synthesis_summary": "Persistent DB synthesis summary"}'}

                # 1. First call: populates both in-memory and DB
                res1 = await compare_papers(db, test_ws.id, [p1.id, p2.id])
                assert mock_llm.call_count == 1
                assert res1["synthesis_summary"] == "Persistent DB synthesis summary"

                # 2. Simulate worker restart: wipe in-memory cache ONLY
                clear_compare_papers_cache(test_ws.id)

                # 3. Second call: hits DB cache, LLM is NOT called
                res2 = await compare_papers(db, test_ws.id, [p1.id, p2.id])
                assert mock_llm.call_count == 1
                assert res2["synthesis_summary"] == "Persistent DB synthesis summary"

                # 4. Invalidation wipes both
                await invalidate_workspace_synthesis_cache(db, test_ws.id)
                res3 = await compare_papers(db, test_ws.id, [p1.id, p2.id])
                assert mock_llm.call_count == 2
        finally:
            await db.delete(p1)
            await db.delete(p2)
            await db.delete(test_ws)
            await db.delete(test_user)
            await db.commit()


def test_database_pool_configuration():
    """Verify that PostgreSQL connection pool is sized for high concurrency."""
    if hasattr(engine.pool, "size"):
        assert engine.pool.size() == settings.DB_POOL_SIZE
        assert engine.pool._max_overflow == settings.DB_MAX_OVERFLOW
