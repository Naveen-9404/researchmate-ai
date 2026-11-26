import uuid
from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, ConfigDict, Field


class PaperOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    workspace_id: uuid.UUID
    title: str
    authors: list[Any]
    year: Optional[int] = None
    source: str
    page_count: int
    status: str
    created_at: datetime
    structured_summary: Optional[dict[str, Any]] = None


class PaperDetailOut(PaperOut):
    chunk_count: int = 0


class SemanticSearchRequest(BaseModel):
    query: str
    top_k: int = Field(default=5, ge=1, le=50)
    paper_ids: Optional[list[uuid.UUID]] = None


class SearchChunkResult(BaseModel):
    chunk_id: uuid.UUID
    paper_id: uuid.UUID
    paper_title: str
    page_number: int
    chunk_index: int
    content: str
    similarity_score: float
