import json
import uuid
from unittest.mock import AsyncMock, MagicMock, patch
import httpx
import pytest

from app.models.core import Paper, Workspace
from app.services.discovery_service import (
    discover_related_papers,
    import_discovered_paper,
)
from app.services.gap_analysis_service import (
    clear_gap_analysis_cache,
    identify_research_gaps_and_future_scope,
)
from app.services.rag_service import (
    _build_fallback_structured_summary,
    _safe_parse_summary_json,
    extract_structured_paper_summary,
)


@pytest.mark.asyncio
async def test_paper_insights_project_alignment():
    """Verify extract_structured_paper_summary populates rich project_alignment fields."""
    workspace_id = uuid.uuid4()
    paper_id = uuid.uuid4()

    workspace = Workspace(
        id=workspace_id,
        user_id=uuid.uuid4(),
        name="16-Bit Low-Power Restoring Divider VLSI Architecture",
        domain="VLSI Arithmetic & Computer Architecture",
        description="Low-power hardware divider design targeting ASIC 45nm standard cell technology.",
    )

    paper = Paper(
        id=paper_id,
        workspace_id=workspace_id,
        title="High-Speed Restoring Array Divider for Signal Processing",
        year=2024,
        status="processed",
        structured_summary={},
    )

    mock_db = AsyncMock()
    # Mock workspace and paper queries
    def mock_execute(stmt):
        mock_res = MagicMock()
        stmt_str = str(stmt).lower()
        if "from workspaces" in stmt_str:
            mock_res.scalar_one_or_none.return_value = workspace
        elif "from paper_chunks" in stmt_str or "paper_chunk" in stmt_str:
            mock_res.scalars.return_value.all.return_value = []
        else:
            mock_res.scalar_one_or_none.return_value = paper
        return mock_res

    mock_db.execute.side_effect = mock_execute

    mock_llm_json = {
        "executive_summary": "Presents a pipelined restoring array divider operating at 1.2 GHz.",
        "objectives": ["Minimize critical path delay across 16-bit division stages."],
        "methodology": "Carry-save subtractor blocks with dynamic carry propagation logic.",
        "datasets": ["TSMC 45nm cell library"],
        "results": ["Achieved 22% delay reduction and 15% power savings at 1.2 GHz."],
        "limitations": ["Silicon area overhead increases by 18% due to intermediate pipeline flip-flops."],
        "future_work_mentioned": ["Investigate clock gating on inactive quotient bit stages."],
        "project_alignment": {
            "relevance_to_project": "Direct architectural predecessor establishing the 16-bit restoring array baseline.",
            "applicable_techniques": ["Dynamic carry-save subtraction", "Quotient digit selection logic"],
            "architectural_strengths": "Optimized critical path delay through balanced subtractor stages.",
            "project_limitations_or_cautions": "Pipeline flip-flop area penalty requires careful clock-tree budgeting.",
        },
    }

    with patch("app.services.rag_service.generate_chat_completion", new_callable=AsyncMock) as mock_llm:
        mock_llm.return_value = {
            "content": json.dumps(mock_llm_json),
            "total_tokens": 300,
            "latency_ms": 100.0,
        }

        res = await extract_structured_paper_summary(mock_db, workspace_id, paper_id)

        assert res["paper_id"] == paper_id
        assert "project_alignment" in res
        align = res["project_alignment"]
        assert "relevance_to_project" in align
        assert "applicable_techniques" in align
        assert len(align["applicable_techniques"]) >= 2
        assert "architectural_strengths" in align
        assert "project_limitations_or_cautions" in align


def test_fallback_summary_populates_project_alignment():
    """Verify _build_fallback_structured_summary creates deterministic project_alignment."""
    paper = Paper(
        id=uuid.uuid4(),
        workspace_id=uuid.uuid4(),
        title="Comparative Analysis of Array Dividers",
        year=2025,
        structured_summary={},
    )
    fallback = _build_fallback_structured_summary(
        paper=paper,
        combined_text="Evaluation of restoring versus non-restoring dividers.",
        workspace_title="Low-Power Restoring Divider",
        workspace_domain="VLSI Arithmetic",
    )
    assert "project_alignment" in fallback
    align = fallback["project_alignment"]
    assert "Low-Power Restoring Divider" in align["relevance_to_project"]
    assert len(align["applicable_techniques"]) >= 1
    assert "architectural_strengths" in align
    assert "project_limitations_or_cautions" in align


@pytest.mark.asyncio
async def test_gap_analysis_design_tradeoffs_and_paper_grounding():
    """Verify gap analysis generates design_tradeoffs and cleanly maps paper citations to [P#] format."""
    workspace_id = uuid.uuid4()
    workspace = Workspace(
        id=workspace_id,
        user_id=uuid.uuid4(),
        name="Low-Power Restoring Divider",
        domain="Computer Arithmetic",
        description="Hardware divider research.",
    )
    p1 = Paper(
        id=uuid.uuid4(),
        workspace_id=workspace_id,
        title="Restoring Array Divider Hardware Optimization",
        year=2024,
        status="processed",
        structured_summary={
            "executive_summary": "Restoring divider analysis.",
            "limitations": ["High area consumption under parallel unrolling."],
            "results": ["Zero approximation error with full numeric fidelity."],
        },
    )
    p2 = Paper(
        id=uuid.uuid4(),
        workspace_id=workspace_id,
        title="Approximate High-Throughput Non-Restoring Divider",
        year=2025,
        status="processed",
        structured_summary={
            "executive_summary": "Non-restoring approximate divider.",
            "limitations": ["Bounded 3% error rate on least significant bits."],
            "results": ["35% lower power consumption compared to restoring arrays."],
        },
    )

    mock_db = AsyncMock()
    def mock_execute(stmt):
        mock_res = MagicMock()
        stmt_str = str(stmt).lower()
        if "from workspaces" in stmt_str:
            mock_res.scalar_one_or_none.return_value = workspace
        else:
            mock_res.scalars.return_value.all.return_value = [p1, p2]
        return mock_res
    mock_db.execute.side_effect = mock_execute

    clear_gap_analysis_cache(workspace_id)

    # Test local fallback synthesis on 429
    with patch("app.services.gap_analysis_service.generate_chat_completion", new_callable=AsyncMock) as mock_llm:
        mock_llm.side_effect = Exception("HTTP 429: Rate limit exceeded")

        res = await identify_research_gaps_and_future_scope(mock_db, workspace_id, force_refresh=True)

        assert res["metrics"]["fallback_mode"] is True
        assert "design_tradeoffs" in res
        assert len(res["design_tradeoffs"]) >= 1

        tradeoff = res["design_tradeoffs"][0]
        assert "dimension" in tradeoff
        assert "tradeoff_analysis" in tradeoff
        assert "practical_implications" in tradeoff
        assert "supporting_papers" in tradeoff

        # Verify supporting_papers use readable [P#] format
        for paper_ref in tradeoff["supporting_papers"]:
            assert "[P" in paper_ref


@pytest.mark.asyncio
async def test_discovery_fit_category_assignment():
    """Verify discovery service assigns fit_category to discovered candidates."""
    workspace_id = uuid.uuid4()
    workspace = Workspace(
        id=workspace_id,
        user_id=uuid.uuid4(),
        name="16-Bit Low-Power Restoring Divider",
        domain="VLSI Arithmetic",
        description="ASIC implementation of restoring dividers.",
    )

    mock_db = AsyncMock()
    def mock_execute(stmt):
        mock_res = MagicMock()
        stmt_str = str(stmt).lower()
        if "workspace" in stmt_str:
            mock_res.scalar_one_or_none.return_value = workspace
        else:
            mock_res.scalars.return_value.all.return_value = []
        return mock_res
    mock_db.execute.side_effect = mock_execute

    # Verify import_discovered_paper stores fit_category and relevance_reason
    paper_data = {
        "external_id": "https://openalex.org/W99999",
        "title": "Exact Restoring Divider ASIC Baseline",
        "authors": ["Test Author"],
        "year": 2024,
        "abstract": "Exact 16-bit restoring divider ASIC baseline.",
        "fit_category": "Direct Architecture",
        "relevance_reason": "Serves as exact restoring divider baseline.",
    }

    imported = await import_discovered_paper(mock_db, workspace_id, paper_data)
    assert imported.structured_summary.get("fit_category") == "Direct Architecture"
    assert imported.structured_summary.get("relevance_reason") == "Serves as exact restoring divider baseline."


def test_hardware_domain_fallback_specialization():
    """Verify hardware-domain fallback generates specialized delay, PDP, and cell metrics."""
    paper = Paper(
        id=uuid.uuid4(),
        workspace_id=uuid.uuid4(),
        title="High-Speed Restoring Array Divider",
        year=2024,
        structured_summary={},
    )
    fallback = _build_fallback_structured_summary(
        paper=paper,
        combined_text="",
        workspace_title="16-Bit Low-Power Restoring Divider VLSI Architecture",
        workspace_domain="VLSI Computer Arithmetic",
    )
    assert any("critical path" in obj.lower() or "delay" in obj.lower() for obj in fallback["objectives"])
    assert "RTL modeling" in fallback["methodology"]
    assert any("pdp" in res.lower() or "power-delay" in res.lower() for res in fallback["results"])
    assert "project_alignment" in fallback
    align = fallback["project_alignment"]
    assert "Logic Cell Formulation" in align["applicable_techniques"][0]
    assert "carry-propagation" in align["project_limitations_or_cautions"].lower()
