import json
import math
import uuid
from typing import Any
import pymupdf as fitz
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.services.evaluation_service import (
    compute_citation_accuracy,
    compute_retrieval_metrics,
    estimate_openai_cost_usd,
)


def create_sample_pdf(title: str, text: str) -> bytes:
    doc = fitz.open()
    page1 = doc.new_page()
    page1.insert_text((50, 72), f"{title}\nPage 1 Content:\n{text}")
    page2 = doc.new_page()
    page2.insert_text((50, 72), f"{title}\nPage 2 Content:\nDetailed scaling and fault-tolerant thresholds: {text}")
    data = doc.tobytes()
    doc.close()
    return data


def deterministic_mock_embed(text: str) -> list[float]:
    vec = [0.0] * 1536
    text_lower = text.lower()
    if "surface" in text_lower or "code" in text_lower:
        vec[0] = 1.0
    if "threshold" in text_lower or "error" in text_lower:
        vec[1] = 1.0
    if "syndrome" in text_lower:
        vec[2] = 1.0

    h = abs(hash(text)) % 400
    vec[3 + h] = 0.5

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
        # LLM judge output
        content = json.dumps(
            {
                "answer_accuracy": 0.95,
                "faithfulness": 0.98,
                "summary_quality": 0.92,
                "rationale": "The generated answer closely matches the reference and is supported by context.",
            }
        )
    else:
        # RAG answer with inline source citation
        content = (
            "The fault-tolerant threshold for surface codes is approximately 1.0% under "
            "depolarizing noise [Source 1], with syndrome extraction cycles executing in 200ns [Source 2]."
        )

    return {
        "content": content,
        "prompt_tokens": 160,
        "completion_tokens": 40,
        "total_tokens": 200,
        "latency_ms": 130.0,
    }


def test_retrieval_metrics_unit():
    pid1 = uuid.uuid4()
    pid2 = uuid.uuid4()

    # 1. Both empty
    assert compute_retrieval_metrics([], []) == {"precision": 1.0, "recall": 1.0, "f1_score": 1.0}

    # 2. Expected empty, retrieved not empty
    ret = [{"paper_id": pid1, "page_number": 1}]
    assert compute_retrieval_metrics(ret, []) == {"precision": 0.0, "recall": 1.0, "f1_score": 0.0}

    # 3. Expected not empty, retrieved empty
    exp = [{"paper_id": pid1, "page_number": 1}]
    assert compute_retrieval_metrics([], exp) == {"precision": 0.0, "recall": 0.0, "f1_score": 0.0}

    # 4. Perfect match with page_number
    res = compute_retrieval_metrics(
        [{"paper_id": pid1, "page_number": 1}],
        [{"paper_id": pid1, "page_number": 1}],
    )
    assert res == {"precision": 1.0, "recall": 1.0, "f1_score": 1.0}

    # 5. Mismatch on page_number
    res_page_diff = compute_retrieval_metrics(
        [{"paper_id": pid1, "page_number": 2}],
        [{"paper_id": pid1, "page_number": 1}],
    )
    assert res_page_diff == {"precision": 0.0, "recall": 0.0, "f1_score": 0.0}

    # 6. Match without page_number constraint in expected
    res_no_page = compute_retrieval_metrics(
        [{"paper_id": pid1, "page_number": 2}],
        [{"paper_id": pid1, "page_number": None}],
    )
    assert res_no_page == {"precision": 1.0, "recall": 1.0, "f1_score": 1.0}


def test_citation_accuracy_and_cost_units():
    cits = [{"source_index": 1}, {"source_index": 2}]

    # Valid citations
    assert compute_citation_accuracy("Surface codes improve fidelity [Source 1] and [Source 2].", cits) == 1.0

    # Invalid out of range citation
    assert compute_citation_accuracy("Claim with invalid source [Source 3].", cits) == 0.0

    # No citation when sources exist
    assert compute_citation_accuracy("Claim with no source tags.", cits) == 0.0

    # No citation when no sources exist
    assert compute_citation_accuracy("No sources available.", []) == 1.0

    # Cost calculation: 1000 prompt tokens + 500 completion tokens
    cost = estimate_openai_cost_usd(1000, 500)
    expected_cost = round((1000 * 0.15 / 1e6) + (500 * 0.60 / 1e6), 6)
    assert cost == expected_cost


@pytest_asyncio.fixture
async def async_client():
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        yield ac


@pytest.mark.asyncio
async def test_end_to_end_evaluation_benchmark_and_isolation(
    async_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
):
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
    monkeypatch.setattr(
        "app.services.evaluation_service.generate_chat_completion",
        mock_generate_chat_completion,
    )

    # 1. Setup User A & Workspace A
    email_a = f"eval_user_{uuid.uuid4().hex[:8]}@example.com"
    reg_a = await async_client.post(
        "/api/v1/auth/register",
        json={
            "email": email_a,
            "password": "Password123!",
            "full_name": "Dr. Benchmark Evaluator",
        },
    )
    headers_a = {"Authorization": f"Bearer {reg_a.json()['access_token']}"}

    ws_a = await async_client.post(
        "/api/v1/workspaces/",
        json={"name": "Fault Tolerance Evaluation Lab", "domain": "Quantum Error Correction"},
        headers=headers_a,
    )
    ws_a_id = ws_a.json()["id"]

    # 2. Upload Paper
    pdf_bytes = create_sample_pdf(
        "Surface Code Thresholds",
        "We report a 1.0 percent fault-tolerant threshold with 200ns syndrome cycles.",
    )
    up_res = await async_client.post(
        f"/api/v1/workspaces/{ws_a_id}/papers/upload",
        files={"file": ("surface_codes.pdf", pdf_bytes, "application/pdf")},
        data={"title": "Surface Code Thresholds", "year": "2026"},
        headers=headers_a,
    )
    assert up_res.status_code == 201
    paper_id = up_res.json()["id"]

    # 3. Execute Benchmark Evaluation Run
    eval_req = {
        "run_name": "QEC RAG Precision Benchmark",
        "manual_baseline_minutes_per_paper": 20.0,
        "test_cases": [
            {
                "question": "What is the fault-tolerant threshold for surface codes?",
                "reference_answer": "The threshold is 1.0 percent with 200ns syndrome measurement cycles.",
                "expected_sources": [
                    {"paper_id": paper_id, "page_number": 1}
                ],
                "top_k": 3,
            }
        ],
    }
    eval_res = await async_client.post(
        f"/api/v1/workspaces/{ws_a_id}/evaluation/run",
        json=eval_req,
        headers=headers_a,
    )
    assert eval_res.status_code == 201
    eval_data = eval_res.json()
    run_id = eval_data["id"]
    assert eval_data["run_name"] == "QEC RAG Precision Benchmark"
    assert eval_data["dataset_size"] == 1

    agg = eval_data["aggregate_metrics"]
    assert "retrieval_precision" in agg
    assert "retrieval_recall" in agg
    assert "f1_score" in agg
    assert "citation_accuracy" in agg
    assert "faithfulness" in agg
    assert "answer_accuracy" in agg
    assert "time_saving_efficiency_pct" in agg
    assert agg["time_saving_efficiency_pct"] > 0
    assert "estimated_cost_usd" in agg
    assert "baseline_comparison" in agg

    # Verify baseline comparison structure
    base_comp = agg["baseline_comparison"]
    assert "researchmate_ai" in base_comp
    assert "traditional_manual_analysis" in base_comp
    assert "standard_single_pdf_chatbot" in base_comp
    assert base_comp["researchmate_ai"]["multi_paper_synthesis"] is True
    assert base_comp["standard_single_pdf_chatbot"]["multi_paper_synthesis"] is False

    # Detailed results
    assert len(eval_data["detailed_results"]) == 1
    case_detail = eval_data["detailed_results"][0]
    assert case_detail["question"] == eval_req["test_cases"][0]["question"]
    assert "judge_metrics" in case_detail
    assert case_detail["judge_metrics"]["answer_accuracy"] >= 0.8

    # 4. List Evaluation Runs
    list_res = await async_client.get(
        f"/api/v1/workspaces/{ws_a_id}/evaluation/runs",
        headers=headers_a,
    )
    assert list_res.status_code == 200
    runs = list_res.json()
    assert any(r["id"] == run_id for r in runs)

    # 5. Fetch Single Evaluation Run
    single_res = await async_client.get(
        f"/api/v1/workspaces/{ws_a_id}/evaluation/runs/{run_id}",
        headers=headers_a,
    )
    assert single_res.status_code == 200
    assert single_res.json()["id"] == run_id

    # 6. Test Cross-User Isolation
    email_b = f"intruder_{uuid.uuid4().hex[:8]}@example.com"
    reg_b = await async_client.post(
        "/api/v1/auth/register",
        json={
            "email": email_b,
            "password": "Password123!",
            "full_name": "Intruder User",
        },
    )
    headers_b = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}

    # User B cannot run evaluations on User A's workspace
    b_run = await async_client.post(
        f"/api/v1/workspaces/{ws_a_id}/evaluation/run",
        json=eval_req,
        headers=headers_b,
    )
    assert b_run.status_code == 404

    # User B cannot list runs from User A's workspace
    b_list = await async_client.get(
        f"/api/v1/workspaces/{ws_a_id}/evaluation/runs",
        headers=headers_b,
    )
    assert b_list.status_code == 404

    # User B cannot get User A's evaluation run
    b_get = await async_client.get(
        f"/api/v1/workspaces/{ws_a_id}/evaluation/runs/{run_id}",
        headers=headers_b,
    )
    assert b_get.status_code == 404
