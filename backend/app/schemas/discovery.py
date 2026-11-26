from typing import Any, Optional
import uuid
from pydantic import BaseModel, Field


class DiscoverySearchRequest(BaseModel):
    query: Optional[str] = None
    limit: int = Field(default=8, ge=1, le=50)


class DiscoveredPaperItem(BaseModel):
    external_id: str
    title: str
    authors: Optional[list[str]] = Field(default_factory=list)
    year: Optional[int] = None
    venue: Optional[str] = None
    cited_by_count: Optional[int] = 0
    abstract: Optional[str] = ""
    url: Optional[str] = None
    pdf_url: Optional[str] = None
    relevance_score: Optional[float] = None
    relevance_reason: Optional[str] = None
    llm_score: Optional[int] = None
    importance_label: Optional[str] = None
    importance_tier: Optional[str] = None
    fit_category: Optional[str] = None


class DiscoverySearchResponse(BaseModel):
    query_used: str
    results: list[DiscoveredPaperItem]


class ImportDiscoveredPaperRequest(BaseModel):
    external_id: str
    title: str
    authors: Optional[list[str]] = Field(default_factory=list)
    year: Optional[int] = None
    venue: Optional[str] = None
    cited_by_count: Optional[int] = 0
    abstract: Optional[str] = ""
    url: Optional[str] = None
    pdf_url: Optional[str] = None
    relevance_score: Optional[float] = None
    relevance_reason: Optional[str] = None
    llm_score: Optional[int] = None
    importance_label: Optional[str] = None
    importance_tier: Optional[str] = None
    fit_category: Optional[str] = None


class GapAnalysisRequest(BaseModel):
    paper_ids: Optional[list[uuid.UUID]] = None
    force_refresh: bool = False


class GapAnalysisResponse(BaseModel):
    analyzed_papers: list[dict[str, Any]]
    recurring_limitations: list[dict[str, Any]]
    conflicting_findings: list[dict[str, Any]]
    underexplored_areas: list[dict[str, Any]]
    research_gaps: list[dict[str, Any]]
    future_scope_recommendations: list[dict[str, Any]]
    validation_disclaimer: str
    metrics: dict[str, Any]
    design_tradeoffs: Optional[list[dict[str, Any]]] = Field(default_factory=list)
