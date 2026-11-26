import json
import math
import uuid
from typing import Any
from unittest.mock import AsyncMock, MagicMock
import pymupdf as fitz
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from openai import NotFoundError

from app.main import app
from app.services.llm_client import _strip_markdown_json_fences, generate_chat_completion


def create_sample_pdf(title: str, topic_content: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text(
        (50, 72),
        f"{title}\nAbstract: {topic_content}\n1. Introduction and Method\nDetails on computational analysis.",
    )
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def deterministic_mock_embed(text: str) -> list[float]:
    vec = [0.0] * 1536
    h = abs(hash(text)) % 400
    vec[h] = 1.0
    return vec


async def mock_generate_embeddings(texts: list[str]) -> list[list[float]]:
    return [deterministic_mock_embed(t) for t in texts]


@pytest_asyncio.fixture
async def async_client():
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        yield ac


@pytest.fixture
def auth_headers_and_ws(async_client):
    async def _setup():
        email = f"extract_test_{uuid.uuid4().hex[:8]}@example.com"
        reg = await async_client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "password": "Password123!",
                "full_name": "Extraction Tester",
            },
        )
        assert reg.status_code == 201
        token = reg.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        ws = await async_client.post(
            "/api/v1/workspaces/",
            json={"name": "Extraction Hardening Workspace"},
            headers=headers,
        )
        assert ws.status_code == 201
        ws_id = ws.json()["id"]
        return headers, ws_id

    return _setup


@pytest.mark.asyncio
async def test_strip_markdown_json_fences_utility():
    # 1. Plain JSON
    plain = '{"key": "value"}'
    assert _strip_markdown_json_fences(plain) == plain

    # 2. Markdown fenced JSON
    fenced = '```json\n{"key": "fenced_value"}\n```'
    assert json.loads(_strip_markdown_json_fences(fenced)) == {"key": "fenced_value"}

    # 3. Preamble with markdown fence
    with_preamble = 'Here is your structured summary:\n```json\n{"summary": "great"}\n```\nHope this helps!'
    assert json.loads(_strip_markdown_json_fences(with_preamble)) == {"summary": "great"}


@pytest.mark.asyncio
async def test_llm_client_fallback_model_on_404(monkeypatch: pytest.MonkeyPatch):
    """Verify generate_chat_completion attempts fallback models when primary model returns 404."""
    call_counts = {}

    class MockCompletions:
        async def create(self, **kwargs):
            model = kwargs.get("model")
            call_counts[model] = call_counts.get(model, 0) + 1
            if model == "deprecated-model-404":
                # Simulate 404 response
                mock_resp = MagicMock()
                mock_resp.status_code = 404
                raise NotFoundError(
                    message="Model not found or discontinued",
                    response=mock_resp,
                    body={"error": {"code": 404, "message": "Model not found"}},
                )
            # Fallback model succeeds
            mock_choice = MagicMock()
            mock_choice.message.content = '{"fallback": true}'
            mock_res = MagicMock()
            mock_res.choices = [mock_choice]
            mock_res.usage.prompt_tokens = 10
            mock_res.usage.completion_tokens = 5
            mock_res.usage.total_tokens = 15
            return mock_res

    mock_client = MagicMock()
    mock_client.chat.completions = MockCompletions()

    monkeypatch.setattr("app.services.llm_client.get_shared_openai_client", lambda: mock_client)
    monkeypatch.setattr("app.services.llm_client.settings.OPENAI_API_KEY", "test-key")
    monkeypatch.setattr("app.services.llm_client.settings.OPENAI_CHAT_MODEL", "deprecated-model-404")

    res = await generate_chat_completion("System prompt", "User prompt", json_mode=True)
    assert call_counts["deprecated-model-404"] == 1
    assert "gemini-3.5-flash" in call_counts
    assert res["content"] == '{"fallback": true}'


@pytest.mark.asyncio
async def test_extract_summary_fallback_on_malformed_llm_json(
    async_client: AsyncClient,
    auth_headers_and_ws,
    monkeypatch: pytest.MonkeyPatch,
):
    """Verify that malformed or non-JSON model output does not throw 500, but applies safe fallback."""
    headers, ws_id = await auth_headers_and_ws()
    monkeypatch.setattr("app.api.papers.generate_embeddings", mock_generate_embeddings)

    # Mock LLM returning malformed/unparseable text
    async def mock_malformed_chat(*args, **kwargs):
        return {
            "content": "This is definitely not JSON output. I forgot to format as json!",
            "prompt_tokens": 100,
            "completion_tokens": 20,
            "total_tokens": 120,
            "latency_ms": 50.0,
        }

    monkeypatch.setattr("app.services.rag_service.generate_chat_completion", mock_malformed_chat)

    pdf = create_sample_pdf("Robustness In Approximate Multipliers", "Error-tolerant design tradeoffs.")
    up = await async_client.post(
        f"/api/v1/workspaces/{ws_id}/papers/upload",
        files={"file": ("multiplier.pdf", pdf, "application/pdf")},
        data={"title": "Robustness In Approximate Multipliers", "year": "2025"},
        headers=headers,
    )
    assert up.status_code == 201
    paper_id = up.json()["id"]

    # Call extract summary
    ext = await async_client.post(
        f"/api/v1/workspaces/{ws_id}/papers/{paper_id}/extract-summary",
        headers=headers,
    )
    assert ext.status_code == 200
    data = ext.json()
    assert data["paper_id"] == paper_id
    assert "Robustness In Approximate Multipliers" in data["title"]
    assert len(data["executive_summary"]) > 0
    assert isinstance(data["objectives"], list)
    assert isinstance(data["results"], list)


@pytest.mark.asyncio
async def test_extract_summary_fallback_on_llm_exception(
    async_client: AsyncClient,
    auth_headers_and_ws,
    monkeypatch: pytest.MonkeyPatch,
):
    """Verify that an upstream LLM exception (network/quota/timeout) does not crash extract-summary with 500."""
    headers, ws_id = await auth_headers_and_ws()
    monkeypatch.setattr("app.api.papers.generate_embeddings", mock_generate_embeddings)

    async def mock_failing_chat(*args, **kwargs):
        raise RuntimeError("Upstream LLM provider connection reset by peer")

    monkeypatch.setattr("app.services.rag_service.generate_chat_completion", mock_failing_chat)

    pdf = create_sample_pdf("Fault Tolerant Systems", "Self-healing algorithms under noise.")
    up = await async_client.post(
        f"/api/v1/workspaces/{ws_id}/papers/upload",
        files={"file": ("fault_tolerant.pdf", pdf, "application/pdf")},
        data={"title": "Fault Tolerant Systems", "year": "2026"},
        headers=headers,
    )
    assert up.status_code == 201
    paper_id = up.json()["id"]

    # Call extract summary - should recover gracefully via fallback
    ext = await async_client.post(
        f"/api/v1/workspaces/{ws_id}/papers/{paper_id}/extract-summary",
        headers=headers,
    )
    assert ext.status_code == 200
    data = ext.json()
    assert data["paper_id"] == paper_id
    assert len(data["executive_summary"]) > 0
    assert len(data["objectives"]) > 0


@pytest.mark.asyncio
async def test_extract_summary_on_imported_discovery_paper(
    async_client: AsyncClient,
    auth_headers_and_ws,
    monkeypatch: pytest.MonkeyPatch,
):
    """Verify that an imported paper from discovery (with abstract and source=discovery) extracts cleanly."""
    headers, ws_id = await auth_headers_and_ws()
    monkeypatch.setattr("app.services.discovery_service.generate_embeddings", mock_generate_embeddings)

    # Mock chat completion returning structured JSON
    async def mock_valid_chat(*args, **kwargs):
        return {
            "content": json.dumps({
                "executive_summary": "Extracted insights from discovered paper on high-speed dividers.",
                "objectives": ["Analyze high-speed dividers", "Reduce critical path delay"],
                "methodology": "Radix-4 SRT algorithm with carry-save adders.",
                "datasets": ["ISCAS-85 benchmarks"],
                "results": ["22% reduction in latency"],
                "limitations": ["Higher area consumption"],
                "future_work_mentioned": ["Pipelined quotient digit selection"],
            }),
            "prompt_tokens": 120,
            "completion_tokens": 40,
            "total_tokens": 160,
            "latency_ms": 80.0,
        }

    monkeypatch.setattr("app.services.rag_service.generate_chat_completion", mock_valid_chat)

    # Import paper via discovery import endpoint
    import_payload = {
        "external_id": "https://openalex.org/W123456789",
        "title": "Low-Latency SRT Division Architecture",
        "authors": ["Dr. Jane Smith", "Dr. Bob Adams"],
        "year": 2025,
        "abstract": "We introduce a modified radix-4 division unit operating with carry-save arithmetic.",
        "venue": "IEEE Transactions on VLSI",
        "cited_by_count": 42,
        "url": "https://doi.org/10.1109/test",
    }
    imp_res = await async_client.post(
        f"/api/v1/workspaces/{ws_id}/discovery/import",
        json=import_payload,
        headers=headers,
    )
    assert imp_res.status_code == 201
    imported_paper_id = imp_res.json()["id"]

    # Extract summary on imported paper
    ext = await async_client.post(
        f"/api/v1/workspaces/{ws_id}/papers/{imported_paper_id}/extract-summary",
        headers=headers,
    )
    assert ext.status_code == 200
    data = ext.json()
    assert data["paper_id"] == imported_paper_id
    assert "High-speed dividers" in data["executive_summary"] or "Low-Latency" in data["title"]
    assert "ISCAS-85 benchmarks" in data["datasets"]
    assert "22% reduction in latency" in data["results"]


@pytest.mark.asyncio
async def test_extract_summary_unknown_paper_returns_404(
    async_client: AsyncClient,
    auth_headers_and_ws,
):
    """Verify non-existent paper returns HTTP 404 with clear message."""
    headers, ws_id = await auth_headers_and_ws()
    random_id = uuid.uuid4()
    res = await async_client.post(
        f"/api/v1/workspaces/{ws_id}/papers/{random_id}/extract-summary",
        headers=headers,
    )
    assert res.status_code == 404
    assert "not found" in res.json()["detail"].lower()
