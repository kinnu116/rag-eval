"""
Phase 3 – RAG Process API
==========================
Endpoints:
  POST   /api/projects/{id}/process/start    – Prepare venv + launch RAG subprocess
  GET    /api/projects/{id}/process          – Current state
  POST   /api/projects/{id}/process/stop     – Graceful stop
  GET    /api/projects/{id}/process/logs     – Tail log file
  GET    /api/projects/{id}/process/entrypoint – Check what would auto-start

These routes are async because the prepare/install steps can be long-running.
The frontend polls GET /process until state == "ready" | "failed" | "timeout".
"""
import asyncio
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.models.project import Project
from backend.app.models.process import RagProcess, RAG_PROCESS_STATES
from backend.app.schemas.process import (
    RagProcessResponse, StartRequest,
    ProcessLogResponse, EntrypointCheckResponse
)
from backend.app.services.process_manager import process_manager, _find_free_port

router = APIRouter(tags=["processes"])

LOG_TAIL_BYTES = 20_000  # last ~20 KB of logs returned to UI


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _get_project_or_404(project_id: str, db: Session) -> Project:
    project = db.query(Project).filter(Project.id == project_id, Project.is_archived == False).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


def _get_or_create_process_record(project_id: str, db: Session) -> RagProcess:
    proc = db.query(RagProcess).filter(RagProcess.project_id == project_id).first()
    if not proc:
        proc = RagProcess(project_id=project_id, state="preparing")
        db.add(proc)
        db.commit()
        db.refresh(proc)
    return proc


# ------------------------------------------------------------------ background task

def _run_start_pipeline(
    project_id: str,
    extracted_path: str,
    start_command: Optional[str],
    health_path: str,
    timeout_seconds: int,
):
    """
    Long-running background task: prepare → start → wait_for_ready.
    Commits state transitions to DB at each step.
    Each DB access uses its own session (background task ≠ request lifecycle).
    """
    from backend.app.core.database import SessionLocal

    def _db_update(**kwargs):
        with SessionLocal() as db:
            proc = db.query(RagProcess).filter(RagProcess.project_id == project_id).first()
            if proc:
                for k, v in kwargs.items():
                    setattr(proc, k, v)
                db.commit()

    # ---- Step 1: Prepare venv ----
    _db_update(state="preparing")

    venv_path, install_log, err = process_manager.prepare(project_id, extracted_path)
    truncated_log = install_log[-5000:] if len(install_log) > 5000 else install_log

    if err:
        _db_update(
            state="failed",
            venv_path=str(venv_path),
            install_log=truncated_log,
            error_message=err
        )
        return

    _db_update(venv_path=str(venv_path), install_log=truncated_log)

    # ---- Step 2: Allocate port ----
    port = _find_free_port()

    # Create a log file inside the extracted directory
    log_path = str(Path(extracted_path) / ".raglens_stdout.log")

    # ---- Step 3: Launch process ----
    _db_update(state="starting", port=port, log_path=log_path, started_at=_utc_now())

    framework = None
    entry_point = None
    with SessionLocal() as db:
        proj = db.query(Project).filter(Project.id == project_id).first()
        if proj and proj.analysis:
            framework = proj.analysis.framework
            entry_point = proj.analysis.entry_point

    pid, err = process_manager.start(
        project_id=project_id,
        extracted_path=extracted_path,
        venv_path=str(venv_path),
        port=port,
        log_path=log_path,
        start_command_override=start_command,
        framework=framework,
        entry_point=entry_point,
    )

    if err:
        _db_update(state="failed", error_message=err)
        return

    _db_update(pid=pid)

    # ---- Step 4: Health check ----
    is_ready, err = process_manager.wait_for_ready(
        project_id=project_id,
        port=port,
        health_path=health_path,
        timeout=timeout_seconds,
    )

    if is_ready:
        _db_update(state="ready", ready_at=_utc_now())
    else:
        state = "timeout" if "within" in (err or "") else "failed"
        _db_update(state=state, error_message=err)


# ------------------------------------------------------------------ routes

@router.post("/projects/{project_id}/process/start", response_model=RagProcessResponse, status_code=status.HTTP_202_ACCEPTED)
def start_process(
    project_id: str,
    body: StartRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    """
    Kick off the prepare → start → health-check pipeline in a background task.
    Returns immediately (202) with state = 'preparing'.
    Poll GET /process to track progress.
    """
    project = _get_project_or_404(project_id, db)

    if not project.extracted_path:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Project has no extracted archive. "
                "Upload a ZIP first via POST /api/projects/{id}/upload."
            )
        )

    proc = db.query(RagProcess).filter(RagProcess.project_id == project_id).first()

    # Reject if already running
    if proc and proc.state in ("starting", "ready"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"RAG process is already in state '{proc.state}'. Stop it first."
        )

    # (Re)create process record
    if proc:
        proc.state = "preparing"
        proc.pid = None
        proc.port = None
        proc.error_message = None
        proc.install_log = None
        proc.started_at = None
        proc.ready_at = None
        proc.stopped_at = None
    else:
        proc = RagProcess(
            project_id=project_id,
            state="preparing",
            extracted_path=project.extracted_path,
        )
        db.add(proc)

    proc.extracted_path = project.extracted_path
    db.commit()
    db.refresh(proc)

    background_tasks.add_task(
        _run_start_pipeline,
        project_id=project_id,
        extracted_path=project.extracted_path,
        start_command=body.start_command,
        health_path=body.health_path,
        timeout_seconds=body.timeout_seconds,
    )

    return RagProcessResponse.model_validate(proc)


@router.get("/projects/{project_id}/process", response_model=RagProcessResponse)
def get_process_state(project_id: str, db: Session = Depends(get_db)):
    """Return the current lifecycle state of the RAG process."""
    _get_project_or_404(project_id, db)
    proc = db.query(RagProcess).filter(RagProcess.project_id == project_id).first()
    if not proc:
        raise HTTPException(
            status_code=404,
            detail="No process record found. Use POST /process/start to launch."
        )
    return RagProcessResponse.model_validate(proc)


@router.post("/projects/{project_id}/process/stop", response_model=RagProcessResponse)
def stop_process(project_id: str, db: Session = Depends(get_db)):
    """Gracefully stop the running RAG subprocess."""
    _get_project_or_404(project_id, db)
    proc = db.query(RagProcess).filter(RagProcess.project_id == project_id).first()

    if not proc:
        raise HTTPException(status_code=404, detail="No process record found.")

    if proc.state in ("stopped", "failed", "timeout", "preparing"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot stop a process in state '{proc.state}'."
        )

    proc.state = "stopping"
    db.commit()

    err = None
    if proc.pid:
        err = process_manager.stop(proc.pid, project_id)

    proc.state = "stopped" if not err else "failed"
    proc.error_message = err
    proc.stopped_at = _utc_now()
    db.commit()
    db.refresh(proc)

    return RagProcessResponse.model_validate(proc)


@router.get("/projects/{project_id}/process/logs", response_model=ProcessLogResponse)
def get_process_logs(project_id: str, db: Session = Depends(get_db)):
    """Return the last ~20 KB of the RAG subprocess stdout/stderr log."""
    _get_project_or_404(project_id, db)
    proc = db.query(RagProcess).filter(RagProcess.project_id == project_id).first()

    if not proc or not proc.log_path:
        return ProcessLogResponse(
            project_id=project_id,
            log_path=None,
            content="No log available yet.",
            truncated=False,
        )

    log_path = Path(proc.log_path)
    if not log_path.exists():
        return ProcessLogResponse(
            project_id=project_id,
            log_path=str(log_path),
            content="Log file not found. Process may not have started yet.",
            truncated=False,
        )

    size = log_path.stat().st_size
    truncated = size > LOG_TAIL_BYTES

    with open(log_path, "rb") as f:
        if truncated:
            f.seek(max(0, size - LOG_TAIL_BYTES))
        raw = f.read()

    content = raw.decode("utf-8", errors="replace")
    if truncated:
        content = f"[... log truncated, showing last {LOG_TAIL_BYTES // 1024}KB ...]\n\n" + content

    return ProcessLogResponse(
        project_id=project_id,
        log_path=str(log_path),
        content=content,
        truncated=truncated,
    )


@router.get("/projects/{project_id}/process/entrypoint", response_model=EntrypointCheckResponse)
def check_entrypoint(project_id: str, db: Session = Depends(get_db)):
    """
    Dry-run the entrypoint detection without launching anything.
    Use this to tell the user what command RAGLens would run.
    """
    project = _get_project_or_404(project_id, db)

    if not project.extracted_path:
        return EntrypointCheckResponse(
            project_id=project_id,
            detected_command=None,
            error="No extracted archive path. Upload a ZIP first.",
            can_auto_start=False,
        )

    framework = project.analysis.framework if project.analysis else None
    entry_point = project.analysis.entry_point if project.analysis else None

    cmd, err = process_manager.detect_entrypoint(
        project.extracted_path,
        framework=framework,
        entry_point=entry_point,
    )

    return EntrypointCheckResponse(
        project_id=project_id,
        detected_command=cmd,
        error=err,
        can_auto_start=cmd is not None,
    )
