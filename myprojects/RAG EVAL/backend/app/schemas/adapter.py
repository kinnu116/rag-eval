from datetime import datetime
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field, field_validator, model_validator

VALID_ADAPTER_TYPES = {"http_post", "http_get", "python_script"}
VALID_HTTP_METHODS = {"POST", "GET"}

# Header keys that contain secrets - mask their values in API responses
SECRET_HEADER_KEYS = {"authorization", "api-key", "x-api-key", "bearer", "token"}

def mask_headers(headers: Dict[str, str]) -> Dict[str, str]:
    """Return a copy of headers with secret values replaced by '***'."""
    masked = {}
    for k, v in headers.items():
        if k.lower() in SECRET_HEADER_KEYS or "key" in k.lower() or "secret" in k.lower() or "token" in k.lower():
            masked[k] = "***"
        else:
            masked[k] = v
    return masked

class AdapterCreate(BaseModel):
    adapter_type: str = Field("http_post", description="Adapter type: http_post, http_get, python_script")
    endpoint: str = Field(..., min_length=1, description="Query endpoint URL or script path")
    http_method: str = Field("POST")
    request_schema: Dict[str, Any] = Field(
        default_factory=lambda: {"question_key": "question"},
        description="Maps question to request payload field"
    )
    response_mapping: Dict[str, Any] = Field(
        default_factory=lambda: {"answer_path": "answer", "contexts_path": "contexts"},
        description="JSON field names for answer and contexts in RAG response"
    )
    headers: Dict[str, str] = Field(
        default_factory=dict,
        description="HTTP headers (secrets are masked in API responses)"
    )
    timeout_seconds: int = Field(30, ge=1, le=300)

    @field_validator("adapter_type")
    @classmethod
    def validate_adapter_type(cls, v: str) -> str:
        if v not in VALID_ADAPTER_TYPES:
            raise ValueError(f"Invalid adapter_type '{v}'. Allowed: {sorted(VALID_ADAPTER_TYPES)}")
        return v

    @field_validator("http_method")
    @classmethod
    def validate_http_method(cls, v: str) -> str:
        v = v.upper()
        if v not in VALID_HTTP_METHODS:
            raise ValueError(f"Invalid http_method '{v}'. Allowed: {sorted(VALID_HTTP_METHODS)}")
        return v

    @model_validator(mode="after")
    def validate_response_mapping(self) -> "AdapterCreate":
        mapping = self.response_mapping
        if "answer_path" not in mapping:
            raise ValueError("response_mapping must include 'answer_path' (field name for the answer in RAG response)")
        if "contexts_path" not in mapping:
            raise ValueError("response_mapping must include 'contexts_path' (field name for retrieved contexts in RAG response)")
        return self

class AdapterValidationResult(BaseModel):
    is_valid: bool
    errors: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)

class AdapterResponse(BaseModel):
    id: str
    project_id: str
    adapter_type: str
    endpoint: str
    http_method: str
    request_schema: Dict[str, Any]
    response_mapping: Dict[str, Any]
    # Headers are always masked in API responses - secrets never leave backend
    headers: Dict[str, str]
    timeout_seconds: int
    is_configured: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

    @classmethod
    def from_db(cls, adapter) -> "AdapterResponse":
        """Build response, masking header secrets."""
        data = {
            "id": adapter.id,
            "project_id": adapter.project_id,
            "adapter_type": adapter.adapter_type,
            "endpoint": adapter.endpoint,
            "http_method": adapter.http_method,
            "request_schema": adapter.request_schema or {},
            "response_mapping": adapter.response_mapping or {},
            "headers": mask_headers(adapter.headers or {}),
            "timeout_seconds": adapter.timeout_seconds,
            "is_configured": adapter.is_configured,
            "created_at": adapter.created_at,
            "updated_at": adapter.updated_at,
        }
        return cls(**data)

class ReadinessCheckResponse(BaseModel):
    project_id: str
    is_ready: bool
    checks: List[Dict[str, Any]]
    overall_status: str  # "ready" | "needs_config" | "not_ready"
