import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Text, Boolean, Integer, DateTime, ForeignKey, Float, JSON
from sqlalchemy.orm import relationship
from backend.app.core.database import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _utc() -> datetime:
    return datetime.now(timezone.utc)


# Allowed states for an evaluation run
EVAL_RUN_STATES = {
    "queued",                # created, queued for execution
    "pending",               # alias for queued
    "running",               # queries in progress
    "completed",             # all test cases finished
    "completed_with_errors", # finished with some failed cases
    "partial",               # alias for completed_with_errors
    "failed",                # fatal error before any results
}

# Allowed metric statuses
METRIC_STATUSES = {"success", "unavailable", "failed"}


class EvalRun(Base):
    """
    One evaluation run: project × dataset_version × config.
    Stores the full reproducibility snapshot.
    """
    __tablename__ = "eval_runs"

    id = Column(String(36), primary_key=True, default=_uuid)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    dataset_version_id = Column(String(36), ForeignKey("dataset_versions.id", ondelete="SET NULL"), nullable=True)

    state = Column(String(20), default="pending", nullable=False)

    # Reproducibility snapshot (JSON)
    config_snapshot = Column(JSON, nullable=False, default=dict)
    # Includes: adapter config, dataset version number, judge_model, ragas_version,
    #           deepeval_version, thresholds, timestamp

    # Progress counters
    total_cases = Column(Integer, default=0, nullable=False)
    completed_cases = Column(Integer, default=0, nullable=False)
    failed_cases = Column(Integer, default=0, nullable=False)

    # Human-readable error (top-level only, not per-case)
    error_message = Column(Text, nullable=True)

    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=_utc, nullable=False)
    updated_at = Column(DateTime, default=_utc, onupdate=_utc, nullable=False)

    project = relationship("Project")
    dataset_version = relationship("DatasetVersion")
    case_results = relationship("EvalCaseResult", back_populates="run",
                                cascade="all, delete-orphan", order_by="EvalCaseResult.created_at")


class EvalCaseResult(Base):
    """
    Results for ONE test case inside an EvalRun.
    Stores the exact RAG response plus all metric results.
    """
    __tablename__ = "eval_case_results"

    id = Column(String(36), primary_key=True, default=_uuid)
    run_id = Column(String(36), ForeignKey("eval_runs.id", ondelete="CASCADE"), nullable=False)
    test_case_id = Column(String(36), nullable=False)

    # Inputs (from snapshot)
    question = Column(Text, nullable=False)
    reference_answer = Column(Text, nullable=True)
    category = Column(String(50), nullable=True)

    # RAG output (called EXACTLY once per case)
    generated_answer = Column(Text, nullable=True)
    retrieved_contexts = Column(JSON, nullable=True)  # List[str]
    rag_call_status = Column(String(20), default="pending", nullable=False)
    # "success" | "failed" | "malformed"
    rag_error = Column(Text, nullable=True)
    rag_latency_ms = Column(Integer, nullable=True)

    # RAGAS metrics: List[{ metric_name, status, value, reason }]
    ragas_metrics = Column(JSON, nullable=True)

    # DeepEval metrics: List[{ metric_name, status, value, reason }]
    deepeval_metrics = Column(JSON, nullable=True)

    created_at = Column(DateTime, default=_utc, nullable=False)
    updated_at = Column(DateTime, default=_utc, onupdate=_utc, nullable=False)

    run = relationship("EvalRun", back_populates="case_results")
