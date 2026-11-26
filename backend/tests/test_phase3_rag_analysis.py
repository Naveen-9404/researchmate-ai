import json
import math
import uuid
from typing import Any
import pymupdf as fitz
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.main import app


def create_sample_pdf(title: str, topic_content: str) -> bytes:
    doc = fitz.open()

    page1 = doc.new_page()
    page1.insert_text(
        (50, 72),
        f"{title}\n"
        f"Abstract: This research investigates advanced computational paradigms in quantum science.\n"
        f"1. Foundations: {topic_content}\n",
    )

    page2 = doc.new_page()
    page2.insert_text(
        (50, 72),
        f"2. Empirical Methodology and Scaling Analysis\n"
        f"We conducted rigorous benchmark experiments evaluating fidelity and error thresholds. {topic_content}\n",
    )

    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def deterministic_mock_embed(text: str) -> list[float]:
    vec = [0.0] * 1536
    text_lower = text.lower()
    if "quantum" in text_lower or "qubit" in text_lower:
        vec[0] = 1.0
    if "superconducting" in text_lower or "transmon" in text_lower:
        vec[1] = 1.0
    if "photonic" in text_lower or "optical" in text_lower:
        vec[2] = 1.0
    if "error" in text_lower or "mitigation" in text_lower:
        vec[3] = 1.0

    h = abs(hash(text)) % 400
    vec[4 + h] = 0.5

    norm = math.sqrt(sum(x * x for x in vec))
    if norm > 0:
        vec = [x / norm for x in vec]
    return vec


async def mock_generate_embeddings(texts: list[str]) -> list[list[float]]:
    return [deterministic_mock_embed(t) for t in texts]


async def mock_generate_chat_completion(
    system_prompt: str,
    user_prompt: str,
    json_mode: bool = False,
    temperature: float = 0.2,
) -> dict[str, Any]:
    if json_mode:
        if "papers_compared" in system_prompt:
            # Comparison prompt
            content = json.dumps(
                {
                    "papers_compared": [
                        {
                            "paper_id": str(uuid.uuid4()),
                            "title": "Superconducting Quantum Error Extrapolation",
                            "year": 2026,
                            "objective": "Mitigate gate infidelity on superconducting qubits",
                            "methodology": "Zero-noise extrapolation with dual-state tomography",
                            "datasets": ["Superconducting hardware logs"],
                            "key_results": ["40% error variance reduction"],
                            "limitations": ["Exponential sampling overhead"],
                        },
                        {
                            "paper_id": str(uuid.uuid4()),
                            "title": "Photonic Cluster States and MBQC",
                            "year": 2026,
                            "objective": "Scale measurement-based optical quantum computation",
                            "methodology": "Continuous-variable GKP cluster states",
                            "datasets": ["Optical interferometer traces"],
                            "key_results": ["Fault tolerance threshold verified"],
                            "limitations": ["Photon loss sensitivity"],
                        },
                    ],
                    "common_themes": [
                        "Fault tolerance pathways",
                        "Quantum error suppression",
                    ],
                    "methodological_differences": [
                        "Superconducting transmon gates vs. Optical measurement-based computing"
                    ],
                    "conflicting_findings": [
                        "Divergent conclusions regarding near-term scaling limits"
                    ],
                    "synthesis_summary": "Both architectures show compelling progress, with superconducting systems leading near-term NISQ trials while optics provides modular long-distance scalability.",
                }
            )
        else:
            content = json.dumps(
                {
                    "executive_summary": "The paper demonstrates error mitigation on 127 superconducting qubits.",
                    "objectives": [
                        "Mitigate gate infidelity on NISQ devices",
                        "Evaluate Richardson extrapolation",
                    ],
                    "methodology": "Quantum state tomography combined with zero-noise extrapolation.",
                    "datasets": [
                        "IBM Quantum 127-qubit hardware logs",
                        "Randomized benchmarking circuit metrics",
                    ],
                    "results": [
                        "Achieved 40 percent variance reduction",
                        "Doubled effective circuit depth",
                    ],
                    "limitations": [
                        "Sampling overhead scales exponentially with noise parameter"
                    ],
                    "future_work_mentioned": [
                        "Integration with low-density parity-check (LDPC) codes"
                    ],
                }
            )
    else:
        content = (
            "Based on the provided research sources, zero-noise extrapolation achieved a 40% "
            "reduction in observable variance [Source 1], allowing deep circuits to maintain "
            "acceptable fidelity on superconducting processors [Source 2]."
        )

    return {
        "content": content,
        "prompt_tokens": 150,
        "completion_tokens": 40,
        "total_tokens": 190,
        "latency_ms": 125.0,
    }


@pytest_asyncio.fixture
async def async_client():
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        yield ac


@pytest.mark.asyncio
async def test_rag_qa_extraction_comparison_and_isolation(
    async_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
):
    # Mock embeddings and chat completions across papers and analysis modules
    monkeypatch.setattr(
        "app.api.papers.generate_embeddings", mock_generate_embeddings
    )
    monkeypatch.setattr(
        "app.services.rag_service.generate_embeddings", mock_generate_embeddings
    )
    monkeypatch.setattr(
        "app.services.rag_service.generate_chat_completion",
        mock_generate_chat_completion,
    )

    # 1. Setup User A & Workspace A
    email_a = f"alice_rag_{uuid.uuid4().hex[:8]}@example.com"
    reg_a = await async_client.post(
        "/api/v1/auth/register",
        json={
            "email": email_a,
            "password": "Password123!",
            "full_name": "Alice RAG Researcher",
        },
    )
    headers_a = {"Authorization": f"Bearer {reg_a.json()['access_token']}"}

    ws_a = await async_client.post(
        "/api/v1/workspaces/",
        json={"name": "Quantum Analysis Workspace"},
        headers=headers_a,
    )
    ws_a_id = ws_a.json()["id"]

    # 2. Upload Paper 1
    pdf1 = create_sample_pdf(
        "Superconducting Quantum Error Extrapolation",
        "We demonstrate zero-noise extrapolation mitigating gate errors across 127 superconducting qubits.",
    )
    up1 = await async_client.post(
        f"/api/v1/workspaces/{ws_a_id}/papers/upload",
        files={"file": ("paper1.pdf", pdf1, "application/pdf")},
        data={"title": "Superconducting Quantum Error Extrapolation", "year": "2026"},
        headers=headers_a,
    )
    assert up1.status_code == 201
    paper1_id = up1.json()["id"]

    # 3. Upload Paper 2
    pdf2 = create_sample_pdf(
        "Photonic Cluster States and MBQC",
        "We evaluate continuous-variable photonic cluster states for measurement-based quantum computing.",
    )
    up2 = await async_client.post(
        f"/api/v1/workspaces/{ws_a_id}/papers/upload",
        files={"file": ("paper2.pdf", pdf2, "application/pdf")},
        data={"title": "Photonic Cluster States and MBQC", "year": "2026"},
        headers=headers_a,
    )
    assert up2.status_code == 201
    paper2_id = up2.json()["id"]

    # 4. Test RAG Q&A with Citations
    qa_res = await async_client.post(
        f"/api/v1/workspaces/{ws_a_id}/ask",
        json={"question": "What variance reduction was achieved in error mitigation?", "top_k": 3},
        headers=headers_a,
    )
    assert qa_res.status_code == 200
    qa_data = qa_res.json()
    assert "[Source 1]" in qa_data["answer"]
    assert len(qa_data["citations"]) > 0
    first_cit = qa_data["citations"][0]
    assert first_cit["source_index"] == 1
    assert "paper_title" in first_cit
    assert "page_number" in first_cit
    assert "excerpt" in first_cit
    assert first_cit["similarity_score"] > 0
    assert "metrics" in qa_data
    assert "retrieval_time_ms" in qa_data["metrics"]
    assert "total_tokens" in qa_data["metrics"]

    # 5. Test RAG Q&A with specific paper_ids filter
    qa_filtered = await async_client.post(
        f"/api/v1/workspaces/{ws_a_id}/ask",
        json={
            "question": "What is the photonic cluster architecture?",
            "top_k": 2,
            "paper_ids": [paper2_id],
        },
        headers=headers_a,
    )
    assert qa_filtered.status_code == 200
    filtered_data = qa_filtered.json()
    assert all(c["paper_id"] == paper2_id for c in filtered_data["citations"])

    # 6. Test Structured Paper Summary Extraction
    extract_res = await async_client.post(
        f"/api/v1/workspaces/{ws_a_id}/papers/{paper1_id}/extract-summary",
        headers=headers_a,
    )
    assert extract_res.status_code == 200
    ext_data = extract_res.json()
    assert ext_data["paper_id"] == paper1_id
    assert "executive_summary" in ext_data
    assert isinstance(ext_data["objectives"], list)
    assert isinstance(ext_data["results"], list)
    assert len(ext_data["results"]) > 0

    # Verify structured summary is now stored in Paper detail
    paper1_detail = await async_client.get(
        f"/api/v1/workspaces/{ws_a_id}/papers/{paper1_id}",
        headers=headers_a,
    )
    assert paper1_detail.status_code == 200
    assert paper1_detail.json()["structured_summary"] is not None

    # 7. Test Multi-Paper Comparative Analysis
    compare_res = await async_client.post(
        f"/api/v1/workspaces/{ws_a_id}/compare-papers",
        json={"paper_ids": [paper1_id, paper2_id]},
        headers=headers_a,
    )
    assert compare_res.status_code == 200
    comp_data = compare_res.json()
    assert len(comp_data["papers_compared"]) >= 2
    assert "common_themes" in comp_data
    assert "methodological_differences" in comp_data
    assert "synthesis_summary" in comp_data

    # Reject comparison with < 2 papers
    invalid_comp = await async_client.post(
        f"/api/v1/workspaces/{ws_a_id}/compare-papers",
        json={"paper_ids": [paper1_id]},
        headers=headers_a,
    )
    assert invalid_comp.status_code == 422 or invalid_comp.status_code == 400

    # 8. Test Cross-User Isolation
    email_b = f"bob_rag_{uuid.uuid4().hex[:8]}@example.com"
    reg_b = await async_client.post(
        "/api/v1/auth/register",
        json={
            "email": email_b,
            "password": "Password123!",
            "full_name": "Bob Intruder",
        },
    )
    headers_b = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}

    # User B cannot ask questions in User A's workspace
    b_ask = await async_client.post(
        f"/api/v1/workspaces/{ws_a_id}/ask",
        json={"question": "Tell me about quantum mitigation."},
        headers=headers_b,
    )
    assert b_ask.status_code == 404

    # User B cannot extract summaries from User A's papers
    b_ext = await async_client.post(
        f"/api/v1/workspaces/{ws_a_id}/papers/{paper1_id}/extract-summary",
        headers=headers_b,
    )
    assert b_ext.status_code == 404

    # User B cannot compare User A's papers
    b_comp = await async_client.post(
        f"/api/v1/workspaces/{ws_a_id}/compare-papers",
        json={"paper_ids": [paper1_id, paper2_id]},
        headers=headers_b,
    )
    assert b_comp.status_code == 404
