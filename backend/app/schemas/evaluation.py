from datetime import datetime
from typing import Any, Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field


class ExpectedSourceRef(BaseModel):
    paper_id: uuid.UUID
    page_number: Optional[int] = None


class EvaluationTestCase(BaseModel):
    question: str = Field(..., min_length=3)
    reference_answer: str
    expected_sources: list[ExpectedSourceRef] = []
    top_k: int = Field(default=5, ge=1, le=20)


class RunEvaluationRequest(BaseModel):
    run_name: str = "Benchmark Evaluation"
    test_cases: list[EvaluationTestCase] = Field(..., min_length=1)
    manual_baseline_minutes_per_paper: float = 25.0
    baseline_tool_metrics: Optional[dict[str, Any]] = None


class EvaluationRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    workspace_id: uuid.UUID
    run_name: str
    dataset_size: int
    aggregate_metrics: dict[str, Any]
    detailed_results: list[dict[str, Any]]
    created_at: datetime
