from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from pydantic import BaseModel


class RagProcessResponse(BaseModel):
    id: str
    project_id: str
    state: str
    pid: Optional[int] = None
    port: Optional[int] = None
    extracted_path: Optional[str] = None
    venv_path: Optional[str] = None
    log_path: Optional[str] = None
    error_message: Optional[str] = None
    started_at: Optional[datetime] = None
    ready_at: Optional[datetime] = None
    stopped_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class StartRequest(BaseModel):
    """Optional overrides when starting the RAG process."""
    start_command: Optional[str] = None    # override auto-detected entrypoint
    health_path: str = "/health"           # path to poll for readiness
    timeout_seconds: int = 120             # health check timeout


class ProcessLogResponse(BaseModel):
    project_id: str
    log_path: Optional[str]
    content: str                           # last N lines of log file
    truncated: bool


class EntrypointCheckResponse(BaseModel):
    project_id: str
    detected_command: Optional[str]
    error: Optional[str]
    can_auto_start: bool
