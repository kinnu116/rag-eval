"""
Phase 4 – Evaluation API
==========================
POST /api/eval-runs          – Start an evaluation run (background task)
GET  /api/eval-runs          – List all runs
GET  /api/eval-runs/{id}     – Get run details + all case results
GET  /api/eval-runs/{id}/case-results – Get case results only
"""
from typing import List, Optional
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.core.database import get_db, SessionLocal
from backend.app.models.evaluation import EvalRun, EvalCaseResult
from backend.app.models.adapter import RagAdapter
from backend.app.models.dataset import DatasetVersion
from backend.app.models.project import Project
from backend.app.schemas.evaluation import (
    EvalRunCreate, EvalRunResponse, EvalRunDetailResponse, EvalCaseResultResponse, MetricResult
)
from backend.app.services.evaluator import run_evaluation

router = APIRouter(tags=["evaluations"])


def _build_case_response(cr: EvalCaseResult) -> EvalCaseResultResponse:
    def _coerce_metrics(raw):
        if not raw:
            return None
        result = []
        for m in raw:
            result.append(MetricResult(
                metric_name=m.get("metric_name", ""),
                status=m.get("status", "failed"),
                value=m.get("value"),
                reason=m.get("reason", ""),
            ))
        return result

    ragas = _coerce_metrics(cr.ragas_metrics) or []
    deepeval = _coerce_metrics(cr.deepeval_metrics) or []
    all_metrics = ragas + deepeval

    # Determine question overall status & score
    overall_score = None
    status_val = "unavailable"

    if cr.rag_call_status == "failed":
        status_val = "failed"
    else:
        valid_scores = [m.value for m in all_metrics if m.status == "success" and m.value is not None]
        if valid_scores:
            overall_score = round(sum(valid_scores) / len(valid_scores), 4)
            if overall_score >= 0.70:
                status_val = "passed"
            elif overall_score >= 0.40:
                status_val = "warning"
            else:
                status_val = "failed"
        elif any(m.status == "failed" for m in all_metrics):
            status_val = "failed"
        else:
            status_val = "unavailable"

    return EvalCaseResultResponse(
        id=cr.id,
        run_id=cr.run_id,
        test_case_id=cr.test_case_id,
        question=cr.question,
        reference_answer=cr.reference_answer,
        category=cr.category,
        generated_answer=cr.generated_answer,
        retrieved_contexts=cr.retrieved_contexts,
        rag_call_status=cr.rag_call_status,
        rag_error=cr.rag_error,
        rag_latency_ms=cr.rag_latency_ms,
        ragas_metrics=ragas if ragas else None,
        deepeval_metrics=deepeval if deepeval else None,
        status=status_val,
        overall_score=overall_score,
        created_at=cr.created_at,
        updated_at=cr.updated_at,
    )


def _build_run_response(run: EvalRun, case_responses: Optional[List[EvalCaseResultResponse]] = None) -> EvalRunResponse:
    if case_responses is None:
        case_responses = [_build_case_response(cr) for cr in run.case_results]

    # Names
    proj_name = run.project.name if run.project else (run.config_snapshot.get("project_name") if run.config_snapshot else None)
    ds_name = None
    dv_num = None
    if run.dataset_version:
        dv_num = run.dataset_version.version_number
        if run.dataset_version.dataset:
            ds_name = run.dataset_version.dataset.name
    if not ds_name and run.config_snapshot:
        ds_name = run.config_snapshot.get("dataset_name")
        dv_num = run.config_snapshot.get("dataset_version_number")

    # Aggregate counts
    passed_count = sum(1 for c in case_responses if c.status == "passed")
    warning_count = sum(1 for c in case_responses if c.status == "warning")
    failed_count = sum(1 for c in case_responses if c.status == "failed")
    unavailable_count = sum(1 for c in case_responses if c.status == "unavailable")

    # Aggregate metric scores
    overall_scores = [c.overall_score for c in case_responses if c.overall_score is not None]
    overall_score = round(sum(overall_scores) / len(overall_scores), 4) if overall_scores else None

    faith_scores = []
    relevancy_scores = []
    precision_scores = []
    recall_scores = []
    hallucination_scores = []
    latencies = []

    for c in case_responses:
        if c.rag_latency_ms is not None:
            latencies.append(c.rag_latency_ms)
        for m in (c.ragas_metrics or []):
            if m.status == "success" and m.value is not None:
                if m.metric_name == "faithfulness":
                    faith_scores.append(m.value)
                elif m.metric_name == "answer_relevancy":
                    relevancy_scores.append(m.value)
                elif m.metric_name == "context_precision":
                    precision_scores.append(m.value)
                elif m.metric_name == "context_recall":
                    recall_scores.append(m.value)
        for m in (c.deepeval_metrics or []):
            if m.status == "success" and m.value is not None:
                if m.metric_name == "faithfulness":
                    faith_scores.append(m.value)
                elif m.metric_name == "answer_relevancy":
                    relevancy_scores.append(m.value)
                elif m.metric_name == "hallucination":
                    hallucination_scores.append(m.value)

    def _avg(lst):
        return round(sum(lst) / len(lst), 4) if lst else None

    return EvalRunResponse(
        id=run.id,
        project_id=run.project_id,
        dataset_version_id=run.dataset_version_id,
        state=run.state,
        total_cases=run.total_cases,
        completed_cases=run.completed_cases,
        failed_cases=run.failed_cases,
        error_message=run.error_message,
        config_snapshot=run.config_snapshot or {},
        project_name=proj_name,
        dataset_name=ds_name,
        dataset_version_number=dv_num,
        overall_score=overall_score,
        avg_faithfulness=_avg(faith_scores),
        avg_answer_relevancy=_avg(relevancy_scores),
        avg_context_precision=_avg(precision_scores),
        avg_context_recall=_avg(recall_scores),
        hallucination_rate=_avg(hallucination_scores),
        avg_latency_ms=int(sum(latencies) / len(latencies)) if latencies else None,
        passed_count=passed_count,
        warning_count=warning_count,
        failed_count=failed_count,
        unavailable_count=unavailable_count,
        started_at=run.started_at,
        completed_at=run.completed_at,
        created_at=run.created_at,
        updated_at=run.updated_at,
    )


def _background_run(run_id: str, project_id: str, dataset_version_id: str,
                    requested_ragas_metrics, requested_deepeval_metrics):
    """Background task: run the full evaluation pipeline."""
    with SessionLocal() as db:
        run = db.query(EvalRun).filter(EvalRun.id == run_id).first()
        project = db.query(Project).filter(Project.id == project_id).first()
        adapter = db.query(RagAdapter).filter(RagAdapter.project_id == project_id).first()
        dataset_version = db.query(DatasetVersion).filter(DatasetVersion.id == dataset_version_id).first()

        if not run or not project or not adapter or not dataset_version:
            if run:
                run.state = "failed"
                run.error_message = "Missing project, adapter, or dataset version."
                db.commit()
            return

        try:
            run_evaluation(
                db=db,
                run=run,
                project=project,
                adapter=adapter,
                dataset_version=dataset_version,
                requested_ragas_metrics=requested_ragas_metrics,
                requested_deepeval_metrics=requested_deepeval_metrics,
            )
        except Exception as e:
            run.state = "failed"
            run.error_message = f"Unexpected orchestrator error: {e}"
            db.commit()


@router.post("/eval-runs", response_model=EvalRunResponse, status_code=status.HTTP_202_ACCEPTED)
def create_eval_run(data: EvalRunCreate, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    """
    Start an evaluation run. Returns immediately (202) with state='queued'.
    Poll GET /eval-runs/{id} to track progress.
    """
    # Validate project
    project = db.query(Project).filter(Project.id == data.project_id, Project.is_archived == False).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    # Validate adapter
    adapter = db.query(RagAdapter).filter(RagAdapter.project_id == data.project_id).first()
    if not adapter or not adapter.is_configured:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No adapter configured for this project. Go to Adapter & Process to configure it."
        )

    # Validate dataset version
    dv = db.query(DatasetVersion).filter(DatasetVersion.id == data.dataset_version_id).first()
    if not dv:
        raise HTTPException(status_code=404, detail="Dataset version not found")

    if not dv.snapshot_json:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Dataset version snapshot is empty — cannot run evaluation."
        )

    # Create the run record
    run = EvalRun(
        project_id=data.project_id,
        dataset_version_id=data.dataset_version_id,
        state="queued",
        config_snapshot={
            "project_name": project.name,
            "dataset_name": dv.dataset.name if dv.dataset else "",
            "dataset_version_number": dv.version_number,
        },
        total_cases=len(dv.snapshot_json),
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    background_tasks.add_task(
        _background_run,
        run_id=run.id,
        project_id=data.project_id,
        dataset_version_id=data.dataset_version_id,
        requested_ragas_metrics=data.requested_ragas_metrics,
        requested_deepeval_metrics=data.requested_deepeval_metrics,
    )

    return _build_run_response(run)


@router.get("/eval-runs", response_model=List[EvalRunResponse])
def list_eval_runs(db: Session = Depends(get_db)):
    runs = db.query(EvalRun).order_by(EvalRun.created_at.desc()).all()
    return [_build_run_response(r) for r in runs]


@router.get("/eval-runs/{run_id}", response_model=EvalRunDetailResponse)
def get_eval_run(run_id: str, db: Session = Depends(get_db)):
    run = db.query(EvalRun).filter(EvalRun.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Evaluation run not found")

    case_results = [_build_case_response(cr) for cr in run.case_results]
    run_response = _build_run_response(run, case_results)

    return EvalRunDetailResponse(
        **run_response.model_dump(),
        case_results=case_results,
    )


@router.get("/eval-runs/{run_id}/case-results", response_model=List[EvalCaseResultResponse])
def get_case_results(run_id: str, db: Session = Depends(get_db)):
    run = db.query(EvalRun).filter(EvalRun.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Evaluation run not found")
    return [_build_case_response(cr) for cr in run.case_results]


@router.post("/eval-runs/{run_id}/retry", response_model=EvalRunResponse, status_code=status.HTTP_202_ACCEPTED)
def retry_eval_run(run_id: str, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    """Retry / restart an evaluation run."""
    run = db.query(EvalRun).filter(EvalRun.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Evaluation run not found")

    if run.state in ("running",):
        raise HTTPException(status_code=400, detail="Evaluation run is already currently running.")

    # Remove previous case results
    for cr in list(run.case_results):
        db.delete(cr)

    run.state = "queued"
    run.completed_cases = 0
    run.failed_cases = 0
    run.error_message = None
    run.started_at = None
    run.completed_at = None
    db.commit()
    db.refresh(run)

    req_ragas = run.config_snapshot.get("requested_ragas_metrics") if run.config_snapshot else None
    req_deepeval = run.config_snapshot.get("requested_deepeval_metrics") if run.config_snapshot else None

    background_tasks.add_task(
        _background_run,
        run_id=run.id,
        project_id=run.project_id,
        dataset_version_id=run.dataset_version_id,
        requested_ragas_metrics=req_ragas,
        requested_deepeval_metrics=req_deepeval,
    )

    return _build_run_response(run)

