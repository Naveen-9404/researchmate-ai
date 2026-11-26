import uuid
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict


class WorkspaceCreate(BaseModel):
    name: str
    domain: Optional[str] = None
    description: Optional[str] = None


class WorkspaceUpdate(BaseModel):
    name: Optional[str] = None
    domain: Optional[str] = None
    description: Optional[str] = None


class WorkspaceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    name: str
    domain: Optional[str] = None
    description: Optional[str] = None
    created_at: datetime
