"""
Phase 4 – Evaluation Orchestrator
====================================
Orchestrates one evaluation run:
  1. Load project + adapter config from DB
  2. For each test case in the dataset version snapshot:
     a. Call RAG EXACTLY ONCE
     b. Run RAGAS metrics on the result
     c. Run DeepEval metrics on the SAME result
     d. Persist case result to DB
  3. Update run state to completed/partial/failed

CRITICAL RULE: RAG is called exactly once per test case.
               The same (answer, contexts) are reused by both RAGAS and DeepEval.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from backend.app.models.evaluation import EvalRun, EvalCaseResult
from backend.app.models.adapter import RagAdapter
from backend.app.models.dataset import DatasetVersion
from backend.app.models.project import Project
from backend.app.services.rag_client import call_rag
from backend.app.services.ragas_runner import run_ragas_metrics, get_ragas_version
from backend.app.services.deepeval_runner import run_deepeval_metrics, get_deepeval_version

logger = logging.getLogger("raglens.evaluator")


def _utc() -> datetime:
    return datetime.now(timezone.utc)


def _build_config_snapshot(
    project: Project,
    adapter: RagAdapter,
    dataset_version: DatasetVersion,
    requested_ragas_metrics: Optional[List[str]],
    requested_deepeval_metrics: Optional[List[str]],
) -> Dict[str, Any]:
    """
    Capture everything needed to reproduce this run.
    """
    return {
        "project_id": project.id,
        "project_name": project.name,
        "dataset_version_id": dataset_version.id,
        "dataset_version_number": dataset_version.version_number,
        "adapter": {
            "endpoint": adapter.endpoint,
            "adapter_type": adapter.adapter_type,
            "http_method": adapter.http_method,
            "request_schema": adapter.request_schema,
            "response_mapping": adapter.response_mapping,
            "timeout_seconds": adapter.timeout_seconds,
            # headers excluded from snapshot (may contain secrets)
        },
        "ragas_version": get_ragas_version(),
        "deepeval_version": get_deepeval_version(),
        "requested_ragas_metrics": requested_ragas_metrics,
        "requested_deepeval_metrics": requested_deepeval_metrics,
        "timestamp": _utc().isoformat(),
    }


def run_evaluation(
    db: Session,
    run: EvalRun,
    project: Project,
    adapter: RagAdapter,
    dataset_version: DatasetVersion,
    requested_ragas_metrics: Optional[List[str]],
    requested_deepeval_metrics: Optional[List[str]],
) -> EvalRun:
    """
    Execute the full evaluation pipeline for one EvalRun.
    Commits state to DB after each case so progress is not lost on failure.

    This function is called from a background task. It has its own DB session.
    """
    # Mark as running
    run.state = "running"
    run.started_at = _utc()
    run.config_snapshot = _build_config_snapshot(
        project, adapter, dataset_version,
        requested_ragas_metrics, requested_deepeval_metrics,
    )
    test_cases = dataset_version.snapshot_json or []
    run.total_cases = len(test_cases)
    run.completed_cases = 0
    run.failed_cases = 0
    db.commit()

    if not test_cases:
        run.state = "failed"
        run.error_message = "Dataset version snapshot contains 0 test cases."
        run.completed_at = _utc()
        db.commit()
        return run

    adapter_config = {
        "adapter_type": adapter.adapter_type,
        "endpoint": adapter.endpoint,
        "http_method": adapter.http_method,
        "request_schema": adapter.request_schema,
        "response_mapping": adapter.response_mapping,
        "headers": adapter.headers,
        "timeout_seconds": adapter.timeout_seconds,
    }

    for tc_snapshot in test_cases:
        tc_id = tc_snapshot.get("id", "")
        question = tc_snapshot.get("question", "")
        reference_answer = tc_snapshot.get("reference_answer")
        category = tc_snapshot.get("category", "")

        # ---- Create case result record ----
        case_result = EvalCaseResult(
            run_id=run.id,
            test_case_id=tc_id,
            question=question,
            reference_answer=reference_answer,
            category=category,
            rag_call_status="pending",
        )
        db.add(case_result)
        db.commit()
        db.refresh(case_result)

        # ---- Step 1: Call RAG ONCE ----
        logger.info(f"[{run.id}] Calling RAG for question: {question[:80]}")
        rag_result = call_rag(question, adapter_config)

        case_result.rag_call_status = rag_result.status
        case_result.generated_answer = rag_result.answer
        case_result.retrieved_contexts = rag_result.contexts
        case_result.rag_latency_ms = rag_result.latency_ms
        case_result.rag_error = rag_result.error
        db.commit()

        if rag_result.status == "failed":
            logger.warning(f"[{run.id}] RAG call failed: {rag_result.error}")
            # Mark all metrics unavailable — cannot evaluate without RAG output
            case_result.ragas_metrics = [
                {"metric_name": m or "all_metrics", "status": "unavailable", "value": None,
                 "reason": f"RAG call failed: {rag_result.error}"}
                for m in (requested_ragas_metrics or ["faithfulness", "answer_relevancy",
                                                       "context_precision", "context_recall",
                                                       "answer_correctness"])
            ]
            case_result.deepeval_metrics = [
                {"metric_name": m or "all_metrics", "status": "unavailable", "value": None,
                 "reason": f"RAG call failed: {rag_result.error}"}
                for m in (requested_deepeval_metrics or ["faithfulness", "answer_relevancy",
                                                          "hallucination", "answer_correctness"])
            ]
            run.failed_cases += 1
            db.commit()
            continue

        # ---- Step 2: RAGAS metrics (using RAG output from step 1) ----
        logger.info(f"[{run.id}] Running RAGAS metrics")
        try:
            ragas_results = run_ragas_metrics(
                question=question,
                generated_answer=rag_result.answer,
                retrieved_contexts=rag_result.contexts,
                reference_answer=reference_answer,
                requested_metrics=requested_ragas_metrics,
            )
        except Exception as e:
            logger.exception(f"[{run.id}] RAGAS runner error")
            ragas_results = [{"metric_name": "ragas", "status": "failed", "value": None, "reason": str(e)}]

        case_result.ragas_metrics = ragas_results
        db.commit()

        # ---- Step 3: DeepEval metrics (same RAG output — not called again) ----
        logger.info(f"[{run.id}] Running DeepEval metrics")
        try:
            deepeval_results = run_deepeval_metrics(
                question=question,
                generated_answer=rag_result.answer,
                retrieved_contexts=rag_result.contexts,
                reference_answer=reference_answer,
                requested_metrics=requested_deepeval_metrics,
            )
        except Exception as e:
            logger.exception(f"[{run.id}] DeepEval runner error")
            deepeval_results = [{"metric_name": "deepeval", "status": "failed", "value": None, "reason": str(e)}]

        case_result.deepeval_metrics = deepeval_results
        run.completed_cases += 1
        db.commit()

    # ---- Determine final run state ----
    if run.failed_cases == 0:
        run.state = "completed"
    elif run.completed_cases == 0:
        run.state = "failed"
    else:
        run.state = "completed_with_errors"

    run.completed_at = _utc()
    db.commit()
    db.refresh(run)

    logger.info(
        f"[{run.id}] Evaluation finished: state={run.state}, "
        f"completed={run.completed_cases}, failed={run.failed_cases}"
    )
    return run
