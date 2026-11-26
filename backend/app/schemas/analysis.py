from typing import Any, Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field


class CitationRef(BaseModel):
    source_index: int
    chunk_id: uuid.UUID
    paper_id: uuid.UUID
    paper_title: str
    page_number: int
    excerpt: str
    similarity_score: float


class RAGQuestionRequest(BaseModel):
    question: str = Field(..., min_length=3)
    top_k: int = Field(default=5, ge=1, le=20)
    paper_ids: Optional[list[uuid.UUID]] = None


class RAGAnswerResponse(BaseModel):
    question: str
    answer: str
    citations: list[CitationRef]
    metrics: dict[str, Any]


class StructuredExtractionOut(BaseModel):
    paper_id: uuid.UUID
    title: str
    executive_summary: str
    objectives: list[str]
    methodology: str
    datasets: list[str]
    results: list[str]
    limitations: list[str]
    future_work_mentioned: list[str]
    structured_summary: Optional[dict[str, Any]] = None
    project_alignment: Optional[dict[str, Any]] = None


class PaperComparisonItem(BaseModel):
    paper_id: uuid.UUID
    title: str
    year: Optional[int] = None
    objective: str
    methodology: str
    datasets: list[str]
    key_results: list[str]
    limitations: list[str]


class PaperComparisonRequest(BaseModel):
    paper_ids: list[uuid.UUID] = Field(..., min_length=2)


class PaperComparisonResponse(BaseModel):
    papers_compared: list[PaperComparisonItem]
    common_themes: list[str]
    methodological_differences: list[str]
    conflicting_findings: list[str]
    synthesis_summary: str
