from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field
from backend.app.schemas.analysis import ProjectAnalysisResponse

class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255, description="Project display name")
    description: Optional[str] = Field(None, max_length=2000, description="Optional project description")

class ProjectUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = Field(None, max_length=2000)

class ProjectResponse(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    status: str
    source_archive_path: Optional[str] = None
    extracted_path: Optional[str] = None
    is_archived: bool
    created_at: datetime
    updated_at: datetime
    analysis: Optional[ProjectAnalysisResponse] = None

    class Config:
        from_attributes = True
