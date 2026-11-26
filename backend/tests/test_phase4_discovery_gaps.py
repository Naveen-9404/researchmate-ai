import json
import math
import uuid
from typing import Any
import httpx
import pymupdf as fitz
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.main import app

MOCK_OPENALEX_RESPONSE = {
    "results": [
        {
            "id": "https://openalex.org/W4285800001",
            "title": "Scalable Quantum Error Correction with Fault-Tolerant Surface Codes",
            "display_name": "Scalable Quantum Error Correction with Fault-Tolerant Surface Codes",
            "publication_year": 2026,
            "cited_by_count": 84,
            "doi": "https://doi.org/10.1103/PhysRevX.16.011001",
            "authorships": [
                {"author": {"display_name": "Evelyn Reed"}},
                {"author": {"display_name": "Marcus Vance"}},
            ],
            "primary_location": {
                "source": {"display_name": "Physical Review X"}
            },
            "open_access": {"oa_url": "https://arxiv.org/pdf/2601.0001.pdf"},
            "abstract_inverted_index": {
                "This": [0],
                "paper": [1],
                "introduces": [2],
                "fault": [3],
                "tolerant": [4],
                "surface": [5],
                "codes": [6],
                "for": [7],
                "superconducting": [8],
                "architectures": [9],
            },
        },
        {
            "id": "https://openalex.org/W4285800002",
            "title": "Fault-Tolerant Thresholds for Quantum LDPC Codes",
            "display_name": "Fault-Tolerant Thresholds for Quantum LDPC Codes",
            "publication_year": 2025,
            "cited_by_count": 42,
            "doi": "https://doi.org/10.1103/PhysRevA.15.022002",
            "authorships": [
                {"author": {"display_name": "Sarah Lin"}},
            ],
            "primary_location": {
                "source": {"display_name": "Physical Review A"}
            },
            "open_access": {"oa_url": "https://arxiv.org/pdf/2502.0002.pdf"},
            "abstract_inverted_index": {
                "We": [0],
                "analyze": [1],
                "fault": [2],
                "tolerant": [3],
                "thresholds": [4],
                "under": [5],
                "quantum": [6],
                "syndrome": [7],
                "error": [8],
                "models": [9],
            },
        },
        {
            "id": "https://openalex.org/W4285800003",
            "title": "Neural Syndrome Decoding for Surface Code Quantum Processors",
            "display_name": "Neural Syndrome Decoding for Surface Code Quantum Processors",
            "publication_year": 2025,
            "cited_by_count": 31,
            "doi": "https://doi.org/10.1103/PRXQuantum.4.033003",
            "authorships": [
                {"author": {"display_name": "Alex Chen"}},
            ],
            "primary_location": {
                "source": {"display_name": "PRX Quantum"}
            },
            "open_access": {"oa_url": "https://arxiv.org/pdf/2503.0003.pdf"},
            "abstract_inverted_index": {
                "Real": [0],
                "time": [1],
                "neural": [2],
                "decoding": [3],
                "accelerates": [4],
                "quantum": [5],
                "surface": [6],
                "code": [7],
                "cycle": [8],
                "error": [9],
                "correction": [10],
            },
        },
        {
            "id": "https://openalex.org/W4285800004",
            "title": "Macroeconomic Inflation Dynamics and Monetary Policy in Emerging Markets",
            "display_name": "Macroeconomic Inflation Dynamics and Monetary Policy in Emerging Markets",
            "publication_year": 2024,
            "cited_by_count": 120,
            "doi": "https://doi.org/10.1016/j.jmacro.2024.103500",
            "authorships": [
                {"author": {"display_name": "Carlos Gomez"}},
            ],
            "primary_location": {
                "source": {"display_name": "Journal of Macroeconomics"}
            },
            "open_access": {"oa_url": None},
            "abstract_inverted_index": {
                "This": [0],
                "study": [1],
                "evaluates": [2],
                "inflation": [3],
                "dynamics": [4],
                "and": [5],
                "monetary": [6],
                "policy": [7],
                "interventions": [8],
                "across": [9],
                "emerging": [10],
                "economies": [11],
            },
        },
    ]
}


class MockHttpResponse:
    def __init__(self, data: dict[str, Any], status_code: int = 200):
        self._data = data
        self.status_code = status_code

    def raise_for_status(self):
        pass

    def json(self):
        return self._data


def create_sample_pdf(title: str, text: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((50, 72), f"{title}\n{text}")
    data = doc.tobytes()
    doc.close()
    return data


def deterministic_mock_embed(text: str) -> list[float]:
    vec = [0.0] * 1536
    text_lower = text.lower()
    if "quantum" in text_lower:
        vec[0] = 1.0
    if "surface" in text_lower:
        vec[1] = 1.0
    if "error" in text_lower or "fault" in text_lower:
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
    prompt_lower = system_prompt.lower()
    # 1. Stage 1 Query Rewriter
    if "query rewriter" in prompt_lower or "scholarly search parameters" in user_prompt.lower() or "core_entities" in prompt_lower:
        content = json.dumps({
            "core_entities": ["quantum error correction", "surface codes"],
            "subdomains": ["Quantum Computing", "Error Correction"],
            "queries": [
                '"Quantum Error Correction"',
                '"Fault-Tolerant Surface Codes"',
                '"Surface Code Decoders"',
            ],
            "excluded_terms": ["inflation", "monetary policy", "macroeconomics"],
            "s2_fields_of_study": ["Physics", "Computer Science"],
        })
        return {
            "content": content,
            "prompt_tokens": 80,
            "completion_tokens": 40,
            "total_tokens": 120,
            "latency_ms": 30.0,
        }

    # 2. Stage 3 LLM 0-10 Relevance Gate
    if "relevance evaluator" in prompt_lower or "peer reviewer" in prompt_lower or "evaluations" in prompt_lower:
        content = json.dumps({
            "evaluations": [
                {"paper_index": 0, "score": 9, "reason": "Directly presents scalable fault-tolerant surface codes for quantum computing."},
                {"paper_index": 1, "score": 8, "reason": "Analyzes quantum LDPC fault-tolerant thresholds."},
                {"paper_index": 2, "score": 8, "reason": "Real-time neural syndrome decoding for surface code processors."},
                {"paper_index": 3, "score": 1, "reason": "Off-topic economics paper discussing monetary policy."}
            ]
        })
        return {
            "content": content,
            "prompt_tokens": 150,
            "completion_tokens": 60,
            "total_tokens": 210,
            "latency_ms": 40.0,
        }

    # 3. Gap Analysis
    content = json.dumps(
        {
            "recurring_limitations": [
                {
                    "theme": "Physical Qubit Overhead",
                    "description": "High physical-to-logical ratio in surface code architectures.",
                    "supporting_papers": ["Scalable Quantum Error Correction"],
                }
            ],
            "conflicting_findings": [
                {
                    "topic": "Threshold Extrapolation",
                    "conflict_description": "Discrepancy in empirical vs simulated fault-tolerant threshold scaling.",
                    "supporting_papers": ["Scalable Quantum Error Correction"],
                }
            ],
            "underexplored_areas": [
                {
                    "area": "Hybrid Bosonic LDPC Codes",
                    "rationale": "High hardware efficiency with low ancillary requirements.",
                    "supporting_papers": ["Scalable Quantum Error Correction"],
                }
            ],
            "research_gaps": [
                {
                    "gap_id": "GAP-01",
                    "title": "Sub-microsecond Real-Time Decoding Latency",
                    "description": "Decoding latency exceeds fast coherence cycles in superconducting devices.",
                    "evidence_basis": "Syndrome measurement speed limits documented in benchmarks.",
                    "supporting_papers": ["Scalable Quantum Error Correction"],
                }
            ],
            "future_scope_recommendations": [
                {
                    "research_question": "Can systolic FPGA neural decoders achieve <500ns latency under burst noise?",
                    "research_direction": "Hardware-Accelerated Real-Time Decoding",
                    "suggested_methodology": "FPGA-based neural network syndrome decoders.",
                    "evaluation_parameters": [
                        "Latency (ns)",
                        "Logical Error Rate",
                        "Power Dissipation",
                    ],
                    "supporting_papers": ["Scalable Quantum Error Correction"],
                }
            ],
            "validation_disclaimer": "These research gap recommendations represent evidence-linked opportunities requiring domain expert experimental validation.",
        }
    )
    return {
        "content": content,
        "prompt_tokens": 200,
        "completion_tokens": 120,
        "total_tokens": 320,
        "latency_ms": 110.0,
    }


@pytest_asyncio.fixture
async def async_client():
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        yield ac


@pytest.mark.asyncio
async def test_discovery_search_import_gaps_and_isolation(
    async_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
):
    recorded_calls = []

    # Mock external OpenAlex and Semantic Scholar calls
    async def mock_get(self, url, *args, **kwargs):
        params = kwargs.get("params") or {}
        url_str = str(url)
        recorded_calls.append({"url": url_str, "params": params})
        if "api.semanticscholar.org" in url_str:
            if "recommendations" in url_str:
                return MockHttpResponse({"recommendedPapers": []})
            return MockHttpResponse({"total": 0, "data": []})
        return MockHttpResponse(MOCK_OPENALEX_RESPONSE)

    monkeypatch.setattr(httpx.AsyncClient, "get", mock_get)

    # Mock embeddings & LLM chat completions
    monkeypatch.setattr(
        "app.api.papers.generate_embeddings", mock_generate_embeddings
    )
    monkeypatch.setattr(
        "app.services.discovery_service.generate_embeddings",
        mock_generate_embeddings,
    )
    monkeypatch.setattr(
        "app.services.discovery_service.generate_chat_completion",
        mock_generate_chat_completion,
    )
    monkeypatch.setattr(
        "app.services.gap_analysis_service.generate_chat_completion",
        mock_generate_chat_completion,
    )

    # 1. Setup User A & Workspace A
    email_a = f"alice_disc_{uuid.uuid4().hex[:8]}@example.com"
    reg_a = await async_client.post(
        "/api/v1/auth/register",
        json={
            "email": email_a,
            "password": "Password123!",
            "full_name": "Alice Discoverer",
        },
    )
    headers_a = {"Authorization": f"Bearer {reg_a.json()['access_token']}"}

    ws_a = await async_client.post(
        "/api/v1/workspaces/",
        json={"name": "Quantum Computing Laboratory", "domain": "Quantum Error Correction"},
        headers=headers_a,
    )
    ws_a_id = ws_a.json()["id"]

    # 2. Test Discovery Search with Explicit Query
    search_res = await async_client.post(
        f"/api/v1/workspaces/{ws_a_id}/discovery/search",
        json={"query": "surface codes fault tolerance", "limit": 5},
        headers=headers_a,
    )
    assert search_res.status_code == 200
    search_data = search_res.json()
    assert search_data["query_used"] == "surface codes fault tolerance"

    # Verify OpenAlex query parameter was enclosed in exact quotes
    assert len(recorded_calls) > 0
    first_filter = recorded_calls[0]["params"].get("filter", "")
    assert 'title_and_abstract.search:"surface codes fault tolerance"' in first_filter

    # Off-topic macroeconomics paper is filtered out, leaving 3 domain-relevant quantum papers
    assert len(search_data["results"]) == 3
    result_titles = [p["title"] for p in search_data["results"]]
    assert "Scalable Quantum Error Correction with Fault-Tolerant Surface Codes" in result_titles
    assert "Fault-Tolerant Thresholds for Quantum LDPC Codes" in result_titles
    assert "Neural Syndrome Decoding for Surface Code Quantum Processors" in result_titles
    assert "Macroeconomic Inflation Dynamics and Monetary Policy in Emerging Markets" not in result_titles

    # Top paper is highest-relevance paper and includes relevance_score
    found_paper = search_data["results"][0]
    assert found_paper["title"] == "Scalable Quantum Error Correction with Fault-Tolerant Surface Codes"
    assert found_paper["authors"] == ["Evelyn Reed", "Marcus Vance"]
    assert found_paper["venue"] == "Physical Review X"
    assert found_paper["cited_by_count"] == 84
    assert found_paper.get("relevance_score") is not None
    assert found_paper["relevance_score"] >= 0.7
    assert found_paper.get("relevance_reason") is not None
    assert len(found_paper["relevance_reason"]) > 0
    assert found_paper.get("llm_score") == 9
    assert found_paper.get("importance_label") == "Core Reference"
    assert found_paper.get("importance_tier") == "high"

    # Check abstract inverted index was reconstructed into readable text
    assert "introduces fault tolerant surface codes" in found_paper["abstract"].lower()

    # 3. Test Discovery Search with Auto-Derived Query (no query given)
    auto_search_res = await async_client.post(
        f"/api/v1/workspaces/{ws_a_id}/discovery/search",
        json={"limit": 3},
        headers=headers_a,
    )
    assert auto_search_res.status_code == 200
    assert "Quantum Error Correction" in auto_search_res.json()["query_used"]

    # 4. Test Gap Analysis on Empty Workspace (should return 400 since no processed papers exist yet)
    empty_gaps_res = await async_client.post(
        f"/api/v1/workspaces/{ws_a_id}/discovery/gaps",
        json={},
        headers=headers_a,
    )
    assert empty_gaps_res.status_code == 400

    # 5. Test Import Discovered Paper
    import_res = await async_client.post(
        f"/api/v1/workspaces/{ws_a_id}/discovery/import",
        json={
            "external_id": found_paper["external_id"],
            "title": found_paper["title"],
            "authors": found_paper["authors"],
            "year": found_paper["year"],
            "venue": found_paper["venue"],
            "cited_by_count": found_paper["cited_by_count"],
            "abstract": found_paper["abstract"],
            "url": found_paper["url"],
        },
        headers=headers_a,
    )
    assert import_res.status_code == 201
    imported_paper = import_res.json()
    assert imported_paper["title"] == found_paper["title"]
    assert imported_paper["source"] == "discovery"
    assert imported_paper["status"] == "processed"
    imported_id = imported_paper["id"]

    # 6. Verify Imported Paper is searchable via pgvector semantic search
    paper_search_res = await async_client.post(
        f"/api/v1/workspaces/{ws_a_id}/papers/search",
        json={"query": "surface codes superconducting", "top_k": 3},
        headers=headers_a,
    )
    assert paper_search_res.status_code == 200
    chunks = paper_search_res.json()
    assert len(chunks) > 0
    assert any(c["paper_id"] == imported_id for c in chunks)

    # 7. Upload a local PDF to complement the discovered paper
    local_pdf = create_sample_pdf(
        "Empirical Transmon Benchmarks",
        "We benchmarked physical gate fidelity across superconducting transmon circuits.",
    )
    up_res = await async_client.post(
        f"/api/v1/workspaces/{ws_a_id}/papers/upload",
        files={"file": ("benchmarks.pdf", local_pdf, "application/pdf")},
        data={"title": "Empirical Transmon Benchmarks", "year": "2026"},
        headers=headers_a,
    )
    assert up_res.status_code == 201

    # 8. Test Research Gap & Future Scope Analysis with papers present
    gaps_res = await async_client.post(
        f"/api/v1/workspaces/{ws_a_id}/discovery/gaps",
        json={},
        headers=headers_a,
    )
    assert gaps_res.status_code == 200
    gaps_data = gaps_res.json()
    assert len(gaps_data["analyzed_papers"]) >= 2
    assert len(gaps_data["recurring_limitations"]) > 0
    assert len(gaps_data["conflicting_findings"]) > 0
    assert len(gaps_data["underexplored_areas"]) > 0
    assert len(gaps_data["research_gaps"]) > 0
    assert len(gaps_data["future_scope_recommendations"]) > 0
    assert "validation_disclaimer" in gaps_data
    assert "metrics" in gaps_data
    assert "analysis_time_ms" in gaps_data["metrics"]

    # Check future scope recommendation item structure
    rec = gaps_data["future_scope_recommendations"][0]
    assert "research_question" in rec
    assert "research_direction" in rec
    assert "suggested_methodology" in rec
    assert "evaluation_parameters" in rec
    assert isinstance(rec["evaluation_parameters"], list)

    # 9. Test Cross-User Isolation
    email_b = f"bob_disc_{uuid.uuid4().hex[:8]}@example.com"
    reg_b = await async_client.post(
        "/api/v1/auth/register",
        json={
            "email": email_b,
            "password": "Password123!",
            "full_name": "Bob Discoverer",
        },
    )
    headers_b = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}

    # User B cannot search User A's workspace discovery
    b_search = await async_client.post(
        f"/api/v1/workspaces/{ws_a_id}/discovery/search",
        json={"query": "quantum"},
        headers=headers_b,
    )
    assert b_search.status_code == 404

    # User B cannot import papers into User A's workspace
    b_import = await async_client.post(
        f"/api/v1/workspaces/{ws_a_id}/discovery/import",
        json={"external_id": "test", "title": "test"},
        headers=headers_b,
    )
    assert b_import.status_code == 404

    # User B cannot run gap analysis on User A's workspace
    b_gaps = await async_client.post(
        f"/api/v1/workspaces/{ws_a_id}/discovery/gaps",
        json={},
        headers=headers_b,
    )
    assert b_gaps.status_code == 404


@pytest.mark.asyncio
async def test_import_discovered_paper_with_null_and_missing_optional_fields(
    async_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(
        "app.api.papers.generate_embeddings", mock_generate_embeddings
    )
    monkeypatch.setattr(
        "app.services.discovery_service.generate_embeddings",
        mock_generate_embeddings,
    )

    # 1. Setup User & Workspace
    email = f"null_test_{uuid.uuid4().hex[:8]}@example.com"
    reg = await async_client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "Password123!",
            "full_name": "Null Tester",
        },
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    ws = await async_client.post(
        "/api/v1/workspaces/",
        json={"name": "Null Fields Test Lab"},
        headers=headers,
    )
    ws_id = ws.json()["id"]

    # 2. Test importing paper where all optional fields are missing or explicitly None
    import_payload = {
        "external_id": "https://openalex.org/W9999999999",
        "title": "Minimalist Paper with Null Optional Metadata",
        "authors": None,
        "year": None,
        "venue": None,
        "cited_by_count": None,
        "abstract": None,
        "url": None,
        "pdf_url": None,
    }

    import_res = await async_client.post(
        f"/api/v1/workspaces/{ws_id}/discovery/import",
        json=import_payload,
        headers=headers,
    )
    assert import_res.status_code == 201, import_res.text
    imported = import_res.json()
    assert imported["title"] == "Minimalist Paper with Null Optional Metadata"
    assert imported["year"] is None
    assert imported["source"] == "discovery"
    assert imported["status"] == "processed"

    # Also test with empty string abstract and empty authors
    import_payload_2 = {
        "external_id": "https://openalex.org/W8888888888",
        "title": "Second Paper with Empty String Abstract",
        "authors": [],
        "year": None,
        "venue": None,
        "cited_by_count": 0,
        "abstract": "",
        "url": None,
        "pdf_url": None,
    }
    import_res_2 = await async_client.post(
        f"/api/v1/workspaces/{ws_id}/discovery/import",
        json=import_payload_2,
        headers=headers,
    )
    assert import_res_2.status_code == 201, import_res_2.text
    imported_2 = import_res_2.json()
    assert imported_2["title"] == "Second Paper with Empty String Abstract"
    assert imported_2["year"] is None


@pytest.mark.asyncio
async def test_discovery_domain_gate_thresholds_and_forbidden_word_filtering(
    async_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
):
    # Mock LLM returning forbidden standalone words alongside a valid multi-word phrase
    async def mock_llm_with_forbidden(*args, **kwargs):
        system_prompt = kwargs.get("system_prompt", "")
        if not system_prompt and len(args) > 0:
            system_prompt = args[0]
        sys_lower = system_prompt.lower()
        if "relevance evaluator" in sys_lower or "peer reviewer" in sys_lower or "evaluations" in sys_lower:
            content = json.dumps({
                "evaluations": [
                    {"paper_index": 0, "score": 9, "reason": "Direct approximate divider mechanism."},
                    {"paper_index": 1, "score": 8, "reason": "Related restoring array divider."},
                    {"paper_index": 2, "score": 2, "reason": "Off-topic collision."},
                ]
            })
            return {"content": content, "prompt_tokens": 50, "completion_tokens": 20, "total_tokens": 70, "latency_ms": 20.0}

        content = json.dumps({
            "core_entities": ["approximate divider"],
            "subdomains": ["Digital Arithmetic"],
            "queries": ["hybrid", "array", "electronics", '"approximate divider"'],
            "excluded_terms": ["antenna array", "rf filter"],
            "s2_fields_of_study": ["Engineering"],
        })
        return {"content": content, "prompt_tokens": 50, "completion_tokens": 20, "total_tokens": 70, "latency_ms": 20.0}

    monkeypatch.setattr(
        "app.services.discovery_service.generate_chat_completion",
        mock_llm_with_forbidden,
    )

    mock_gate_papers = {
        "results": [
            {
                "id": "https://openalex.org/W111",
                "title": "High Relevance Paper (0.65)",
                "publication_year": 2025,
                "cited_by_count": 10,
                "authorships": [],
                "abstract_inverted_index": {"test": [0]},
            },
            {
                "id": "https://openalex.org/W222",
                "title": "Borderline Relevance Paper (0.58)",
                "publication_year": 2025,
                "cited_by_count": 5,
                "authorships": [],
                "abstract_inverted_index": {"test": [0]},
            },
            {
                "id": "https://openalex.org/W333",
                "title": "Off-Topic Paper (0.35)",
                "publication_year": 2024,
                "cited_by_count": 1,
                "authorships": [],
                "abstract_inverted_index": {"test": [0]},
            },
        ]
    }

    async def mock_gate_get(self, url, *args, **kwargs):
        url_str = str(url)
        if "api.semanticscholar.org" in url_str:
            if "recommendations" in url_str:
                return MockHttpResponse({"recommendedPapers": []})
            return MockHttpResponse({"total": 0, "data": []})
        return MockHttpResponse(mock_gate_papers)

    monkeypatch.setattr(httpx.AsyncClient, "get", mock_gate_get)

    def make_vector(cos_val: float) -> list[float]:
        vec = [0.0] * 1536
        vec[0] = cos_val
        rem = math.sqrt(max(0.0, 1.0 - cos_val * cos_val))
        vec[1] = rem
        return vec

    async def mock_gate_embeddings(texts: list[str]) -> list[list[float]]:
        anchor = [0.0] * 1536
        anchor[0] = 1.0
        return [anchor, make_vector(0.65), make_vector(0.58), make_vector(0.35)]

    monkeypatch.setattr(
        "app.services.discovery_service.generate_embeddings",
        mock_gate_embeddings,
    )

    # 1. Setup User & Workspace
    email = f"gate_test_{uuid.uuid4().hex[:8]}@example.com"
    reg = await async_client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Password123!", "full_name": "Gate Tester"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    ws = await async_client.post(
        "/api/v1/workspaces/",
        json={"name": "Arithmetic Circuits Lab", "domain": "Digital VLSI"},
        headers=headers,
    )
    ws_id = ws.json()["id"]

    # 2. Run search where Paper 1 has score 9 and Paper 2 has score 8 (both >= 7)
    # Off-topic (score 2 < 5) must be excluded
    res = await async_client.post(
        f"/api/v1/workspaces/{ws_id}/discovery/search",
        json={"limit": 8},
        headers=headers,
    )
    assert res.status_code == 200
    data = res.json()
    assert data["query_used"] == "approximate divider"
    assert len(data["results"]) == 2
    assert data["results"][0]["title"] == "High Relevance Paper (0.65)"
    assert data["results"][0]["relevance_score"] == 0.9
    assert data["results"][0]["relevance_reason"] == "Direct approximate divider mechanism."
    assert data["results"][1]["title"] == "Borderline Relevance Paper (0.58)"
    assert data["results"][1]["relevance_score"] == 0.8

    # 3. Test soft fallback when fewer than 2 papers pass score 7:
    # Only Paper 0 scores 8 (>=7), Paper 1 scores 5 (>=5), Paper 2 scores 2 (<5).
    # Since only 1 paper passes 7, soft fallback to >= 5 triggers, returning Paper 0 and Paper 1!
    async def mock_llm_fallback(*args, **kwargs):
        system_prompt = kwargs.get("system_prompt", "")
        if not system_prompt and len(args) > 0:
            system_prompt = args[0]
        sys_lower = system_prompt.lower()
        if "relevance evaluator" in sys_lower or "peer reviewer" in sys_lower or "evaluations" in sys_lower:
            content = json.dumps({
                "evaluations": [
                    {"paper_index": 0, "score": 8, "reason": "Relevant mechanism."},
                    {"paper_index": 1, "score": 5, "reason": "Tangentially related restoring logic."},
                    {"paper_index": 2, "score": 2, "reason": "Off-topic."},
                ]
            })
            return {"content": content, "prompt_tokens": 50, "completion_tokens": 20, "total_tokens": 70, "latency_ms": 20.0}

        content = json.dumps({
            "core_entities": ["approximate divider"],
            "subdomains": ["Digital Arithmetic"],
            "queries": ['"approximate divider"'],
            "excluded_terms": [],
            "s2_fields_of_study": [],
        })
        return {"content": content, "prompt_tokens": 50, "completion_tokens": 20, "total_tokens": 70, "latency_ms": 20.0}

    monkeypatch.setattr(
        "app.services.discovery_service.generate_chat_completion",
        mock_llm_fallback,
    )

    res_fallback = await async_client.post(
        f"/api/v1/workspaces/{ws_id}/discovery/search",
        json={"limit": 8},
        headers=headers,
    )
    assert res_fallback.status_code == 200
    data_fallback = res_fallback.json()
    assert len(data_fallback["results"]) == 2
    titles_fallback = [p["title"] for p in data_fallback["results"]]
    assert "High Relevance Paper (0.65)" in titles_fallback
    assert "Borderline Relevance Paper (0.58)" in titles_fallback
    assert "Off-Topic Paper (0.35)" not in titles_fallback
    assert data_fallback["results"][1]["relevance_score"] == 0.5


@pytest.mark.asyncio
async def test_discovery_semantic_scholar_and_excluded_terms(
    async_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
):
    # Mock LLM query rewriter and gate for CRISPR domain
    async def mock_llm_s2(*args, **kwargs):
        system_prompt = kwargs.get("system_prompt", "")
        if not system_prompt and len(args) > 0:
            system_prompt = args[0]
        sys_lower = system_prompt.lower()
        if "relevance evaluator" in sys_lower or "peer reviewer" in sys_lower or "evaluations" in sys_lower:
            return {
                "content": json.dumps({
                    "evaluations": [
                        {"paper_index": 0, "score": 9, "reason": "Direct match from OpenAlex."},
                        {"paper_index": 1, "score": 9, "reason": "Direct match from Semantic Scholar."},
                        {"paper_index": 2, "score": 8, "reason": "Recommended paper citation expansion."},
                    ]
                })
            }
        return {
            "content": json.dumps({
                "core_entities": ["CRISPR Cas9 base editing"],
                "subdomains": ["Genomics", "Gene Editing"],
                "queries": ['"CRISPR Cas9 base editing"'],
                "excluded_terms": ["antenna array", "off-topic wireless"],
                "s2_fields_of_study": ["Biology", "Medicine"],
            })
        }

    monkeypatch.setattr(
        "app.services.discovery_service.generate_chat_completion",
        mock_llm_s2,
    )

    s2_called = []
    rec_called = []

    async def mock_multi_source_get(self, url, *args, **kwargs):
        url_str = str(url)
        params = kwargs.get("params") or {}
        if "openalex.org" in url_str:
            return MockHttpResponse({
                "results": [
                    {
                        "id": "https://openalex.org/W_OA_1",
                        "title": "High-Fidelity CRISPR Cas9 Base Editing in Human Cells",
                        "publication_year": 2026,
                        "cited_by_count": 50,
                        "authorships": [{"author": {"display_name": "Dr. Watson"}}],
                        "abstract_inverted_index": {"CRISPR": [0], "base": [1], "editing": [2]},
                    },
                    {
                        "id": "https://openalex.org/W_OA_COLLISION",
                        "title": "Antenna Array Beamforming for Wireless Base Stations",
                        "publication_year": 2025,
                        "cited_by_count": 10,
                        "authorships": [],
                        "abstract_inverted_index": {"antenna": [0], "array": [1]},
                    },
                ]
            })
        elif "api.semanticscholar.org/graph/v1/paper/search" in url_str:
            s2_called.append(params)
            return MockHttpResponse({
                "total": 1,
                "data": [
                    {
                        "paperId": "s2_crispr_001",
                        "title": "Precision Adenine Base Editing without Double-Strand Breaks",
                        "year": 2025,
                        "venue": "Nature Biotechnology",
                        "citationCount": 35,
                        "authors": [{"name": "Dr. Crick"}],
                        "abstract": "We develop precision adenine base editors with minimal off-target edits.",
                        "url": "https://www.semanticscholar.org/paper/s2_crispr_001",
                        "openAccessPdf": {"url": "https://arxiv.org/pdf/s2_crispr_001.pdf"},
                    }
                ],
            })
        elif "api.semanticscholar.org/recommendations/v1/papers/forpaper" in url_str:
            rec_called.append(url_str)
            return MockHttpResponse({
                "recommendedPapers": [
                    {
                        "paperId": "s2_rec_002",
                        "title": "Engineered Cas9 Variants with Expanded PAM Compatibility",
                        "year": 2025,
                        "venue": "Science",
                        "citationCount": 18,
                        "authors": [{"name": "Dr. Doudna"}],
                        "abstract": "Engineered Cas9 variants expand targeting scope for genomic base editing.",
                        "url": "https://www.semanticscholar.org/paper/s2_rec_002",
                    }
                ]
            })
        return MockHttpResponse({"results": []})

    monkeypatch.setattr(httpx.AsyncClient, "get", mock_multi_source_get)

    async def mock_crispr_embeddings(texts: list[str]) -> list[list[float]]:
        anchor = [1.0] + [0.0] * 1535
        return [anchor] + [[0.85, 0.52] + [0.0] * 1534 for _ in texts[1:]]

    monkeypatch.setattr(
        "app.services.discovery_service.generate_embeddings",
        mock_crispr_embeddings,
    )

    email = f"crispr_{uuid.uuid4().hex[:8]}@example.com"
    reg = await async_client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Password123!", "full_name": "CRISPR Researcher"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    ws = await async_client.post(
        "/api/v1/workspaces/",
        json={"name": "Genomic Medicine Lab", "domain": "CRISPR Base Editing"},
        headers=headers,
    )
    ws_id = ws.json()["id"]

    res = await async_client.post(
        f"/api/v1/workspaces/{ws_id}/discovery/search",
        json={"limit": 8},
        headers=headers,
    )
    assert res.status_code == 200
    data = res.json()
    assert len(s2_called) > 0
    assert len(rec_called) > 0

    titles = [p["title"] for p in data["results"]]
    assert "High-Fidelity CRISPR Cas9 Base Editing in Human Cells" in titles
    assert "Precision Adenine Base Editing without Double-Strand Breaks" in titles
    assert "Engineered Cas9 Variants with Expanded PAM Compatibility" in titles
    assert "Antenna Array Beamforming for Wireless Base Stations" not in titles


@pytest.mark.asyncio
async def test_discovery_tiered_fill_up_to_limit(
    async_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
):
    # Tests that when only 3 papers score >= 7, discovery does NOT artificially stop at 3,
    # but fills up to limit with papers scoring >= 5, while still discarding papers < 5.
    async def mock_llm_robotics(*args, **kwargs):
        system_prompt = kwargs.get("system_prompt", "")
        if not system_prompt and len(args) > 0:
            system_prompt = args[0]
        sys_lower = system_prompt.lower()
        if "relevance evaluator" in sys_lower or "peer reviewer" in sys_lower or "evaluations" in sys_lower:
            return {
                "content": json.dumps({
                    "evaluations": [
                        {"paper_index": 0, "score": 9, "reason": "Model-based policy search for robot control."},
                        {"paper_index": 1, "score": 8, "reason": "Soft actor-critic continuous control algorithm."},
                        {"paper_index": 2, "score": 7, "reason": "Deep deterministic policy gradient sim-to-real."},
                        {"paper_index": 3, "score": 6, "reason": "Curiosity exploration in sparse rewards."},
                        {"paper_index": 4, "score": 6, "reason": "Hierarchical reinforcement learning locomotion."},
                        {"paper_index": 5, "score": 5, "reason": "PPO advantage estimation baseline."},
                        {"paper_index": 6, "score": 5, "reason": "Experience replay buffer sampling."},
                        {"paper_index": 7, "score": 2, "reason": "Completely off-topic macroeconomic policy."},
                    ]
                })
            }
        return {
            "content": json.dumps({
                "core_entities": ["reinforcement learning", "robot locomotion", "policy search"],
                "subdomains": ["Robotics", "Reinforcement Learning"],
                "queries": ['"reinforcement learning robotics"', '"policy gradient control"'],
                "excluded_terms": ["macroeconomics", "monetary policy"],
                "s2_fields_of_study": ["Computer Science"],
            })
        }

    monkeypatch.setattr(
        "app.services.discovery_service.generate_chat_completion",
        mock_llm_robotics,
    )

    mock_robotics_papers = {
        "results": [
            {"id": "https://openalex.org/W_RL_1", "title": "Model-Based Policy Search in Robotics", "publication_year": 2025, "cited_by_count": 30, "authorships": [], "abstract_inverted_index": {"test": [0]}},
            {"id": "https://openalex.org/W_RL_2", "title": "Soft Actor-Critic for Continuous Control", "publication_year": 2024, "cited_by_count": 40, "authorships": [], "abstract_inverted_index": {"test": [0]}},
            {"id": "https://openalex.org/W_RL_3", "title": "Deep Deterministic Policy Gradients on Sim-to-Real Manipulators", "publication_year": 2024, "cited_by_count": 25, "authorships": [], "abstract_inverted_index": {"test": [0]}},
            {"id": "https://openalex.org/W_RL_4", "title": "Curiosity-Driven Exploration in Sparse Reward Environments", "publication_year": 2024, "cited_by_count": 15, "authorships": [], "abstract_inverted_index": {"test": [0]}},
            {"id": "https://openalex.org/W_RL_5", "title": "Hierarchical Reinforcement Learning for Locomotion", "publication_year": 2023, "cited_by_count": 20, "authorships": [], "abstract_inverted_index": {"test": [0]}},
            {"id": "https://openalex.org/W_RL_6", "title": "PPO with Generalized Advantage Estimation", "publication_year": 2023, "cited_by_count": 12, "authorships": [], "abstract_inverted_index": {"test": [0]}},
            {"id": "https://openalex.org/W_RL_7", "title": "Off-Policy Experience Replay Sampling", "publication_year": 2023, "cited_by_count": 10, "authorships": [], "abstract_inverted_index": {"test": [0]}},
            {"id": "https://openalex.org/W_RL_8", "title": "Macroeconomic Monetary Policy", "publication_year": 2022, "cited_by_count": 5, "authorships": [], "abstract_inverted_index": {"test": [0]}},
        ]
    }

    async def mock_rl_get(self, url, *args, **kwargs):
        url_str = str(url)
        if "api.semanticscholar.org" in url_str:
            if "recommendations" in url_str:
                return MockHttpResponse({"recommendedPapers": []})
            return MockHttpResponse({"total": 0, "data": []})
        return MockHttpResponse(mock_robotics_papers)

    monkeypatch.setattr(httpx.AsyncClient, "get", mock_rl_get)

    async def mock_rl_embeddings(texts: list[str]) -> list[list[float]]:
        anchor = [1.0] + [0.0] * 1535
        return [anchor] + [[0.80, 0.40] + [0.0] * 1534 for _ in texts[1:]]

    monkeypatch.setattr(
        "app.services.discovery_service.generate_embeddings",
        mock_rl_embeddings,
    )

    email = f"rl_test_{uuid.uuid4().hex[:8]}@example.com"
    reg = await async_client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Password123!", "full_name": "Robotics Researcher"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    ws = await async_client.post(
        "/api/v1/workspaces/",
        json={"name": "Robotics AI Lab", "domain": "Deep Reinforcement Learning"},
        headers=headers,
    )
    ws_id = ws.json()["id"]

    res = await async_client.post(
        f"/api/v1/workspaces/{ws_id}/discovery/search",
        json={"limit": 8},
        headers=headers,
    )
    assert res.status_code == 200
    data = res.json()

    # Crucial assertion: Discovery does NOT stop at 3 papers even though only 3 have score >= 7!
    # It fills up to limit=8 using papers with score >= 5, giving 7 valid papers total!
    assert len(data["results"]) == 7

    result_titles = [p["title"] for p in data["results"]]
    # High-relevance papers (score >= 7) are included
    assert "Model-Based Policy Search in Robotics" in result_titles
    assert "Soft Actor-Critic for Continuous Control" in result_titles
    assert "Deep Deterministic Policy Gradients on Sim-to-Real Manipulators" in result_titles
    # Supporting relevant papers (score >= 5) are included to fill up to limit
    assert "Curiosity-Driven Exploration in Sparse Reward Environments" in result_titles
    assert "Hierarchical Reinforcement Learning for Locomotion" in result_titles
    assert "PPO with Generalized Advantage Estimation" in result_titles
    assert "Off-Policy Experience Replay Sampling" in result_titles
    # Off-topic paper (score 2 < 5) is strictly excluded
    assert "Macroeconomic Monetary Policy" not in result_titles


@pytest.mark.asyncio
async def test_discovery_specific_technical_topic_fallback_and_tier4_fill(
    async_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
):
    # Tests specific technical topic like "Selective Hybrid Approximate Restoring Array Divider"
    # 1. Exact phrase search in OpenAlex returns 0 (< 8 candidates), triggering broader 2-term fallback.
    # 2. Words like "hybrid" and "array" in the topic are not excluded, and domain papers containing them are not dropped.
    # 3. True off-topic domain collision ("antenna array") is dropped.
    # 4. Candidates with score >= 5 are kept, and a candidate with score 4 is included to fill up to limit=4.
    # 5. Off-topic candidates with score < 4 are strictly discarded.
    oa_calls = []

    async def mock_llm_technical(*args, **kwargs):
        system_prompt = kwargs.get("system_prompt", "")
        user_prompt = kwargs.get("user_prompt", "")
        if not system_prompt and len(args) > 0:
            system_prompt = args[0]
        if not user_prompt and len(args) > 1:
            user_prompt = args[1]
        sys_lower = system_prompt.lower()
        if "relevance evaluator" in sys_lower or "peer reviewer" in sys_lower or "evaluations" in sys_lower:
            evals = []
            for line in user_prompt.split("\n"):
                if line.startswith("[") and "] Title:" in line:
                    idx_str = line.split("]")[0][1:]
                    title_part = line.split("] Title:")[1].strip().lower()
                    idx = int(idx_str)
                    if "macroeconomic" in title_part or "inflation" in title_part:
                        evals.append({"paper_index": idx, "score": 1, "reason": "Off-topic macroeconomics."})
                    elif "antenna" in title_part:
                        evals.append({"paper_index": idx, "score": 1, "reason": "Off-topic antenna array."})
                    elif "complementary" in title_part or "digital arithmetic" in title_part:
                        evals.append({"paper_index": idx, "score": 4, "reason": "Borderline complementary arithmetic logic cell."})
                    elif "truncated" in title_part or "fpga" in title_part:
                        evals.append({"paper_index": idx, "score": 6, "reason": "Truncated approximate restoring divider."})
                    elif "non-restoring" in title_part:
                        evals.append({"paper_index": idx, "score": 8, "reason": "Restoring array divider comparison."})
                    else:
                        evals.append({"paper_index": idx, "score": 9, "reason": "Direct hybrid approximate restoring array divider match."})
            return {"content": json.dumps({"evaluations": evals})}
        return {
            "content": json.dumps({
                "core_entities": ["approximate divider", "restoring array divider"],
                "subdomains": ["VLSI Arithmetic", "Approximate Computing"],
                "queries": ['"selective hybrid approximate restoring array divider"'],
                # "array" and "hybrid" should be sanitized out because they're part of topic text
                "excluded_terms": ["antenna array", "array", "hybrid", "photovoltaic", "macroeconomics"],
                "s2_fields_of_study": ["Engineering", "Computer Science"],
            })
        }

    monkeypatch.setattr(
        "app.services.discovery_service.generate_chat_completion",
        mock_llm_technical,
    )

    sample_fallback_works = {
        "results": [
            {
                "id": "https://openalex.org/W_DIV_1",
                "title": "A Low-Power Hybrid Approximate Restoring Array Divider",
                "publication_year": 2026,
                "cited_by_count": 25,
                "authorships": [{"author": {"display_name": "Dr. Divider"}}],
                "abstract_inverted_index": {"hybrid": [0], "approximate": [1], "restoring": [2], "divider": [3]},
            },
            {
                "id": "https://openalex.org/W_DIV_2",
                "title": "High-Speed Non-Restoring and Restoring Array Divider Comparison",
                "publication_year": 2025,
                "cited_by_count": 18,
                "authorships": [{"author": {"display_name": "Dr. Array"}}],
                "abstract_inverted_index": {"restoring": [0], "array": [1], "divider": [2]},
            },
            {
                "id": "https://openalex.org/W_DIV_3",
                "title": "FPGA Implementation of Truncated Approximate Restoring Dividers",
                "publication_year": 2024,
                "cited_by_count": 12,
                "authorships": [{"author": {"display_name": "Dr. Logic"}}],
                "abstract_inverted_index": {"approximate": [0], "restoring": [1], "dividers": [2]},
            },
            {
                "id": "https://openalex.org/W_DIV_4",
                "title": "Complementary Logic Cells for Low-Voltage Digital Arithmetic",
                "publication_year": 2024,
                "cited_by_count": 8,
                "authorships": [{"author": {"display_name": "Dr. Gate"}}],
                "abstract_inverted_index": {"digital": [0], "arithmetic": [1]},
            },
            {
                "id": "https://openalex.org/W_COLLISION",
                "title": "Phased Antenna Array Beamforming for 5G Base Stations",
                "publication_year": 2025,
                "cited_by_count": 40,
                "authorships": [],
                "abstract_inverted_index": {"antenna": [0], "array": [1]},
            },
            {
                "id": "https://openalex.org/W_OFF_TOPIC",
                "title": "Macroeconomic Inflation Dynamics and Monetary Policy",
                "publication_year": 2024,
                "cited_by_count": 50,
                "authorships": [],
                "abstract_inverted_index": {"inflation": [0]},
            },
        ]
    }

    async def mock_tech_get(self, url, *args, **kwargs):
        url_str = str(url)
        params = kwargs.get("params") or {}
        if "openalex.org" in url_str:
            flt = params.get("filter", "")
            oa_calls.append(flt)
            # Exact 6-word phrase returns 0 candidates to simulate narrow query
            if '"selective hybrid approximate restoring array divider"' in flt.lower():
                return MockHttpResponse({"results": []})
            # Broader unquoted technical query returns candidates
            return MockHttpResponse(sample_fallback_works)
        if "api.semanticscholar.org" in url_str:
            return MockHttpResponse({"total": 0, "data": []})
        return MockHttpResponse({"results": []})

    monkeypatch.setattr(httpx.AsyncClient, "get", mock_tech_get)

    async def mock_tech_embeddings(texts: list[str]) -> list[list[float]]:
        anchor = [1.0] + [0.0] * 1535
        return [anchor] + [[0.85, 0.45] + [0.0] * 1534 for _ in texts[1:]]

    monkeypatch.setattr(
        "app.services.discovery_service.generate_embeddings",
        mock_tech_embeddings,
    )

    email = f"div_{uuid.uuid4().hex[:8]}@example.com"
    reg = await async_client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Password123!", "full_name": "VLSI Divider Researcher"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    ws = await async_client.post(
        "/api/v1/workspaces/",
        json={"name": "Arithmetic Architecture Lab", "domain": "VLSI Design"},
        headers=headers,
    )
    ws_id = ws.json()["id"]

    res = await async_client.post(
        f"/api/v1/workspaces/{ws_id}/discovery/search",
        json={"query": "Selective Hybrid Approximate Restoring Array Divider", "limit": 4},
        headers=headers,
    )
    assert res.status_code == 200
    data = res.json()

    # Verify exact phrase was queried first
    assert len(oa_calls) >= 2
    assert 'title_and_abstract.search:"selective hybrid approximate restoring array divider"' in oa_calls[0].lower()
    # Verify broader query was triggered without quotes combining 2 core technical terms
    assert any("title_and_abstract.search:" in c and '"' not in c.split("title_and_abstract.search:")[1] for c in oa_calls[1:])

    # 4 papers returned because limit=4
    # Papers with score >= 5 are Paper 1 (score 9), Paper 2 (score 8), Paper 3 (score 6)
    # Paper 4 (score 4) is included to fill up to limit=4!
    assert len(data["results"]) == 4

    titles = [p["title"] for p in data["results"]]
    # Valid papers with "hybrid" and "array" in title are retained!
    assert "A Low-Power Hybrid Approximate Restoring Array Divider" in titles
    assert "High-Speed Non-Restoring and Restoring Array Divider Comparison" in titles
    assert "FPGA Implementation of Truncated Approximate Restoring Dividers" in titles
    assert "Complementary Logic Cells for Low-Voltage Digital Arithmetic" in titles
    # "Antenna Array Beamforming..." dropped by multi-word excluded term "antenna array"
    assert "Phased Antenna Array Beamforming for 5G Base Stations" not in titles
    # "Macroeconomic Inflation Dynamics..." dropped by score 1 < 4
    assert "Macroeconomic Inflation Dynamics and Monetary Policy" not in titles

    # Verify importance tiering and sorting
    top_p = data["results"][0]
    assert top_p["importance_label"] == "Core Reference"
    assert top_p["importance_tier"] == "high"
    assert top_p["llm_score"] == 9
    assert top_p["relevance_score"] == 0.9
    assert top_p["relevance_reason"] == "Direct hybrid approximate restoring array divider match."

    tier_4_paper = next(p for p in data["results"] if p["title"] == "Complementary Logic Cells for Low-Voltage Digital Arithmetic")
    assert tier_4_paper["importance_label"] == "Background Context"
    assert tier_4_paper["importance_tier"] == "low"
    assert tier_4_paper["llm_score"] == 4
    assert tier_4_paper["relevance_score"] == 0.4

    # Verify monotonic relevance_score and valid relevance_reason across all returned items
    scores = [p["relevance_score"] for p in data["results"]]
    assert scores == sorted(scores, reverse=True)
    assert all(bool(p.get("relevance_reason")) for p in data["results"])

