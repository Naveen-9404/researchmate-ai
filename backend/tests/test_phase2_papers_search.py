import math
import uuid
from pathlib import Path
import pymupdf as fitz
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.main import app


def create_sample_pdf_bytes() -> bytes:
    doc = fitz.open()

    # Page 1
    page1 = doc.new_page()
    page1.insert_text(
        (50, 72),
        "Quantum Error Mitigation Techniques\n"
        "Abstract: Fault-tolerant quantum computing requires active error correction and "
        "error mitigation algorithms. In this research, we investigate zero-noise extrapolation "
        "and probabilistic error cancellation on NISQ processors.\n"
        "1. Introduction: As quantum processors scale in qubit capacity, gate infidelity remains "
        "the defining bottleneck for deep circuit fidelity.",
    )

    # Page 2
    page2 = doc.new_page()
    page2.insert_text(
        (50, 72),
        "2. Experimental Benchmarks and Noise Extrapolation\n"
        "We benchmarked state tomography across 127 superconducting qubits. Our experiments "
        "demonstrate an empirical 40 percent variance reduction under linear and exponential "
        "extrapolation models.",
    )

    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def deterministic_mock_embed(text: str) -> list[float]:
    vec = [0.0] * 1536
    text_lower = text.lower()
    if "quantum" in text_lower or "qubit" in text_lower:
        vec[0] = 1.0
    if "benchmark" in text_lower or "reduction" in text_lower:
        vec[1] = 1.0
    if "noise" in text_lower or "error" in text_lower:
        vec[2] = 1.0

    h = abs(hash(text)) % 500
    vec[3 + h] = 0.5

    norm = math.sqrt(sum(x * x for x in vec))
    if norm > 0:
        vec = [x / norm for x in vec]
    return vec


async def mock_generate_embeddings(texts: list[str]) -> list[list[float]]:
    return [deterministic_mock_embed(t) for t in texts]


@pytest_asyncio.fixture
async def async_client():
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        yield ac


@pytest.mark.asyncio
async def test_pdf_upload_search_crud_and_isolation(
    async_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
):
    # Mock embeddings generation in API router
    monkeypatch.setattr(
        "app.api.papers.generate_embeddings", mock_generate_embeddings
    )

    # 1. Setup User A and Workspace A
    email_a = f"alice_{uuid.uuid4().hex[:8]}@example.com"
    reg_a = await async_client.post(
        "/api/v1/auth/register",
        json={
            "email": email_a,
            "password": "Password123!",
            "full_name": "Alice Quantum",
        },
    )
    headers_a = {"Authorization": f"Bearer {reg_a.json()['access_token']}"}

    ws_a_res = await async_client.post(
        "/api/v1/workspaces/",
        json={"name": "Alice Quantum Lab"},
        headers=headers_a,
    )
    ws_a_id = ws_a_res.json()["id"]

    # 2. Reject non-PDF upload
    bad_upload_res = await async_client.post(
        f"/api/v1/workspaces/{ws_a_id}/papers/upload",
        files={"file": ("test.txt", b"plain text", "text/plain")},
        headers=headers_a,
    )
    assert bad_upload_res.status_code == 400

    # 3. Upload valid PDF
    pdf_bytes = create_sample_pdf_bytes()
    upload_res = await async_client.post(
        f"/api/v1/workspaces/{ws_a_id}/papers/upload",
        files={"file": ("quantum_error.pdf", pdf_bytes, "application/pdf")},
        data={
            "title": "Quantum Error Mitigation",
            "authors": "Alice Smith, Bob Jones",
            "year": "2026",
        },
        headers=headers_a,
    )
    assert upload_res.status_code == 201
    paper_data = upload_res.json()
    paper_id = paper_data["id"]
    assert paper_data["title"] == "Quantum Error Mitigation"
    assert paper_data["authors"] == ["Alice Smith", "Bob Jones"]
    assert paper_data["year"] == 2026
    assert paper_data["page_count"] == 2
    assert paper_data["status"] == "processed"
    assert paper_data["chunk_count"] >= 2

    # 4. List papers
    list_res = await async_client.get(
        f"/api/v1/workspaces/{ws_a_id}/papers/",
        headers=headers_a,
    )
    assert list_res.status_code == 200
    papers = list_res.json()
    assert any(p["id"] == paper_id for p in papers)

    # 5. Get paper detail
    detail_res = await async_client.get(
        f"/api/v1/workspaces/{ws_a_id}/papers/{paper_id}",
        headers=headers_a,
    )
    assert detail_res.status_code == 200
    detail = detail_res.json()
    assert detail["id"] == paper_id
    assert detail["chunk_count"] == paper_data["chunk_count"]

    # 6. Semantic search in Workspace A
    search_res = await async_client.post(
        f"/api/v1/workspaces/{ws_a_id}/papers/search",
        json={"query": "quantum error mitigation qubits", "top_k": 3},
        headers=headers_a,
    )
    assert search_res.status_code == 200
    search_results = search_res.json()
    assert len(search_results) > 0
    top_chunk = search_results[0]
    assert top_chunk["paper_id"] == paper_id
    assert top_chunk["paper_title"] == "Quantum Error Mitigation"
    assert "similarity_score" in top_chunk
    assert top_chunk["similarity_score"] > 0.0

    # 7. Semantic search with paper_ids filter
    search_filtered = await async_client.post(
        f"/api/v1/workspaces/{ws_a_id}/papers/search",
        json={
            "query": "benchmarks",
            "top_k": 3,
            "paper_ids": [paper_id],
        },
        headers=headers_a,
    )
    assert search_filtered.status_code == 200
    assert len(search_filtered.json()) > 0

    # 8. User B Isolation Check
    email_b = f"bob_{uuid.uuid4().hex[:8]}@example.com"
    reg_b = await async_client.post(
        "/api/v1/auth/register",
        json={
            "email": email_b,
            "password": "Password123!",
            "full_name": "Bob Intruder",
        },
    )
    headers_b = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}

    # User B cannot access User A's workspace papers
    b_get = await async_client.get(
        f"/api/v1/workspaces/{ws_a_id}/papers/",
        headers=headers_b,
    )
    assert b_get.status_code == 404

    b_paper = await async_client.get(
        f"/api/v1/workspaces/{ws_a_id}/papers/{paper_id}",
        headers=headers_b,
    )
    assert b_paper.status_code == 404

    b_search = await async_client.post(
        f"/api/v1/workspaces/{ws_a_id}/papers/search",
        json={"query": "quantum"},
        headers=headers_b,
    )
    assert b_search.status_code == 404

    b_del = await async_client.delete(
        f"/api/v1/workspaces/{ws_a_id}/papers/{paper_id}",
        headers=headers_b,
    )
    assert b_del.status_code == 404

    # 9. Delete paper as User A
    del_res = await async_client.delete(
        f"/api/v1/workspaces/{ws_a_id}/papers/{paper_id}",
        headers=headers_a,
    )
    assert del_res.status_code == 200

    # Verify deleted
    get_after_del = await async_client.get(
        f"/api/v1/workspaces/{ws_a_id}/papers/{paper_id}",
        headers=headers_a,
    )
    assert get_after_del.status_code == 404
