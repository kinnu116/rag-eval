from typing import List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
import re

from backend.app.core.database import get_db
from backend.app.models.project import Project
from backend.app.models.analysis import ProjectAnalysis
from backend.app.models.adapter import RagAdapter
from backend.app.models.dataset import Dataset
from backend.app.schemas.adapter import (
    AdapterCreate, AdapterResponse, AdapterValidationResult, ReadinessCheckResponse
)

router = APIRouter(tags=["adapters"])

URL_RE = re.compile(r"^https?://[^\s/$.?#].[^\s]*$", re.IGNORECASE)


def _validate_adapter_config(data: AdapterCreate) -> AdapterValidationResult:
    """
    Pure-static validation of adapter config.
    Does NOT execute, connect, or start the RAG.
    """
    errors: List[str] = []
    warnings: List[str] = []

    # Validate endpoint format
    if data.adapter_type in ("http_post", "http_get"):
        if not URL_RE.match(data.endpoint):
            errors.append(f"endpoint '{data.endpoint}' does not look like a valid HTTP URL.")
        if not data.endpoint.startswith("http://127.0.0.1") and not data.endpoint.startswith("http://localhost"):
            warnings.append(
                "endpoint does not point to localhost (127.0.0.1). "
                "RAGLens runs uploaded RAGs locally. External URLs will likely fail."
            )

    # Check response_mapping completeness
    rm = data.response_mapping
    if "answer_path" not in rm:
        errors.append("response_mapping must include 'answer_path'.")
    if "contexts_path" not in rm:
        warnings.append(
            "'contexts_path' missing from response_mapping. Contexts will be marked unavailable. "
            "Metrics requiring context (faithfulness, context recall) will be unavailable."
        )

    # Check question key in request_schema
    if "question_key" not in data.request_schema:
        warnings.append(
            "'question_key' missing from request_schema. Will default to 'question'. "
            "If your RAG expects a different field name, set this explicitly."
        )

    return AdapterValidationResult(
        is_valid=len(errors) == 0,
        errors=errors,
        warnings=warnings
    )


@router.put("/projects/{project_id}/adapter", response_model=AdapterResponse)
def upsert_adapter(project_id: str, data: AdapterCreate, db: Session = Depends(get_db)):
    project = db.query(Project).filter(Project.id == project_id, Project.is_archived == False).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    # Validate before saving
    validation = _validate_adapter_config(data)
    if not validation.is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Adapter configuration invalid: {'; '.join(validation.errors)}"
        )

    existing = db.query(RagAdapter).filter(RagAdapter.project_id == project_id).first()
    if existing:
        existing.adapter_type = data.adapter_type
        existing.endpoint = data.endpoint
        existing.http_method = data.http_method
        existing.request_schema = data.request_schema
        existing.response_mapping = data.response_mapping
        existing.headers = data.headers
        existing.timeout_seconds = data.timeout_seconds
        existing.is_configured = True
        db.commit()
        db.refresh(existing)
        return AdapterResponse.from_db(existing)
    else:
        adapter = RagAdapter(
            project_id=project_id,
            adapter_type=data.adapter_type,
            endpoint=data.endpoint,
            http_method=data.http_method,
            request_schema=data.request_schema,
            response_mapping=data.response_mapping,
            headers=data.headers,
            timeout_seconds=data.timeout_seconds,
            is_configured=True,
        )
        db.add(adapter)
        db.commit()
        db.refresh(adapter)
        return AdapterResponse.from_db(adapter)


@router.get("/projects/{project_id}/adapter", response_model=AdapterResponse)
def get_adapter(project_id: str, db: Session = Depends(get_db)):
    project = db.query(Project).filter(Project.id == project_id, Project.is_archived == False).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    adapter = db.query(RagAdapter).filter(RagAdapter.project_id == project_id).first()
    if not adapter:
        raise HTTPException(
            status_code=404,
            detail="No adapter configured for this project. Use PUT /api/projects/{id}/adapter to configure."
        )
    return AdapterResponse.from_db(adapter)


@router.post("/projects/{project_id}/adapter/validate", response_model=AdapterValidationResult)
def validate_adapter(project_id: str, data: AdapterCreate, db: Session = Depends(get_db)):
    """
    Validates adapter config statically. Does NOT start or call the RAG.
    """
    project = db.query(Project).filter(Project.id == project_id, Project.is_archived == False).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return _validate_adapter_config(data)


@router.get("/projects/{project_id}/readiness", response_model=ReadinessCheckResponse)
def get_readiness(project_id: str, db: Session = Depends(get_db)):
    """
    Returns a checklist of what is ready and what still needs to be configured
    before evaluation can run on this project.
    """
    project = db.query(Project).filter(Project.id == project_id, Project.is_archived == False).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    analysis = db.query(ProjectAnalysis).filter(ProjectAnalysis.project_id == project_id).first()
    adapter = db.query(RagAdapter).filter(RagAdapter.project_id == project_id).first()
    # Check if any dataset version exists (dataset doesn't need to be linked to project in Phase 2)
    any_version = db.query(Dataset).filter(Dataset.is_archived == False).first()

    checks = [
        {
            "key": "static_analysis",
            "label": "Static analysis complete",
            "status": "ok" if (analysis and project.status == "ready") else "pending",
            "detail": f"Framework: {analysis.framework}, Compatibility: {analysis.compatibility}" if analysis else "Upload a ZIP archive first.",
        },
        {
            "key": "adapter_configured",
            "label": "Adapter configuration set",
            "status": "ok" if (adapter and adapter.is_configured) else "warning",
            "detail": f"Endpoint: {adapter.endpoint}" if adapter else "Configure the RAG adapter endpoint and response mapping.",
        },
        {
            "key": "dataset_exists",
            "label": "Evaluation dataset created",
            "status": "ok" if any_version else "warning",
            "detail": "Go to Test Cases to create a dataset with questions." if not any_version else "Dataset available.",
        },
        {
            "key": "evaluation_run",
            "label": "Evaluation run completed",
            "status": "pending",
            "detail": "No evaluation run yet (Phase 4).",
        },
    ]

    ok_count = sum(1 for c in checks if c["status"] == "ok")
    if ok_count == len(checks):
        overall = "ready"
    elif ok_count >= 2:
        overall = "needs_config"
    else:
        overall = "not_ready"

    is_ready = overall == "ready"

    return ReadinessCheckResponse(
        project_id=project_id,
        is_ready=is_ready,
        checks=checks,
        overall_status=overall,
    )
