from datetime import datetime
from typing import Optional, Any, Dict, List
from pydantic import BaseModel, Field

class DetectedItem(BaseModel):
    value: str
    confidence: float = Field(..., ge=0.0, le=1.0)
    evidence: List[str] = Field(default_factory=list)

class AnalysisReport(BaseModel):
    compatibility: str = "needs_config"
    language: DetectedItem
    framework: DetectedItem
    entry_point: Optional[DetectedItem] = None
    llm_provider: DetectedItem
    embedding_model: DetectedItem
    vector_db: DetectedItem
    chunking_strategy: DetectedItem
    reranker: DetectedItem
    routes: List[Dict[str, Any]] = Field(default_factory=list)
    env_vars: List[str] = Field(default_factory=list)
    dependencies: List[str] = Field(default_factory=list)
    files_inspected: int = 0
    warnings: List[str] = Field(default_factory=list)

class ProjectAnalysisResponse(BaseModel):
    id: str
    project_id: str
    compatibility: str
    language: str
    framework: str
    entry_point: Optional[str]
    llm_provider: str
    embedding_model: str
    vector_db: str
    chunking_strategy: str
    reranker: str
    report_json: Dict[str, Any]
    created_at: datetime

    class Config:
        from_attributes = True
