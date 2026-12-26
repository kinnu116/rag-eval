from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class EvalRunCreate(BaseModel):
    project_id: str
    dataset_version_id: str
    requested_ragas_metrics: Optional[List[str]] = None    # None = all applicable
    requested_deepeval_metrics: Optional[List[str]] = None  # None = all applicable


class MetricResult(BaseModel):
    metric_name: str
    status: str   # "success" | "unavailable" | "failed"
    value: Optional[float] = None
    reason: str = ""


class EvalCaseResultResponse(BaseModel):
    id: str
    run_id: str
    test_case_id: str
    question: str
    reference_answer: Optional[str] = None
    category: Optional[str] = None

    # RAG output (captured once, shared by RAGAS and DeepEval)
    generated_answer: Optional[str] = None
    retrieved_contexts: Optional[List[str]] = None
    rag_call_status: str
    rag_error: Optional[str] = None
    rag_latency_ms: Optional[int] = None

    # Metrics
    ragas_metrics: Optional[List[MetricResult]] = None
    deepeval_metrics: Optional[List[MetricResult]] = None

    # Question evaluation status (passed, warning, failed, unavailable)
    status: Optional[str] = None
    overall_score: Optional[float] = None

    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class EvalRunResponse(BaseModel):
    id: str
    project_id: str
    dataset_version_id: Optional[str] = None
    state: str

    total_cases: int = 0
    completed_cases: int = 0
    failed_cases: int = 0

    error_message: Optional[str] = None
    config_snapshot: Dict[str, Any] = Field(default_factory=dict)

    # Names for display
    project_name: Optional[str] = None
    dataset_name: Optional[str] = None
    dataset_version_number: Optional[int] = None

    # Aggregate metric scores
    overall_score: Optional[float] = None
    avg_faithfulness: Optional[float] = None
    avg_answer_relevancy: Optional[float] = None
    avg_context_precision: Optional[float] = None
    avg_context_recall: Optional[float] = None
    hallucination_rate: Optional[float] = None
    avg_latency_ms: Optional[int] = None

    # Counts
    passed_count: int = 0
    warning_count: int = 0
    failed_count: int = 0
    unavailable_count: int = 0

    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class EvalRunDetailResponse(EvalRunResponse):
    case_results: List[EvalCaseResultResponse] = Field(default_factory=list)

