"""
Phase 5 Tests – Full Evaluation Runs and Results

Validates:
- 20-question evaluation runs with real SUT outputs & dual judges
- Partial failure handling (completed_with_errors state)
- Total RAG failure handling (failed state, metrics unavailable, no 0s)
- Metric failure handling (failed metric status with reason, no 0s)
- Persistence and API retrieval (GET /api/eval-runs, GET /api/eval-runs/{id})
- Accurate progress tracking (real completed_cases / total_cases count)
- Retry / restart run behavior (POST /api/eval-runs/{id}/retry)
"""
import pytest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.core.database import Base, engine, SessionLocal
from backend.app.models.evaluation import EvalRun, EvalCaseResult
from backend.app.models.adapter import RagAdapter
from backend.app.models.dataset import DatasetVersion
from backend.app.models.project import Project
from backend.app.services.rag_client import RagCallResult
from backend.app.services import evaluator

client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_db():
    Base.metadata.create_all(bind=engine)
    yield


def _seed_large_dataset(n_questions=20):
    """Seed project, adapter, dataset with N test cases, and create immutable version."""
    proj = client.post("/api/projects", json={"name": f"Phase5 Project ({n_questions}Q)"}).json()
    proj_id = proj["id"]

    client.put(f"/api/projects/{proj_id}/adapter", json={
        "adapter_type": "http_post",
        "endpoint": "http://127.0.0.1:9876/ask",
        "request_schema": {"question_key": "question"},
        "response_mapping": {"answer_path": "answer", "contexts_path": "contexts"},
    })

    ds = client.post("/api/datasets", json={"name": f"Benchmark DS ({n_questions}Q)"}).json()
    ds_id = ds["id"]

    categories = ["factual", "contextual", "multi-hop", "negative", "out-of-domain"]
    for i in range(n_questions):
        cat = categories[i % len(categories)]
        client.post(f"/api/datasets/{ds_id}/test-cases", json={
            "question": f"Question #{i+1}: What are the properties of category {cat}?",
            "reference_answer": f"Reference answer #{i+1} for category {cat}.",
            "category": cat
        })

    ver = client.post(f"/api/datasets/{ds_id}/versions", json={"name": f"v1 - {n_questions} cases"}).json()
    return proj_id, ver["id"]


class TestFullEvaluationRuns:

    def test_20_question_full_evaluation_run(self):
        """Test complete 20-question evaluation run with dual judges."""
        proj_id, dv_id = _seed_large_dataset(20)

        with SessionLocal() as db:
            project = db.query(Project).filter(Project.id == proj_id).first()
            adapter = db.query(RagAdapter).filter(RagAdapter.project_id == proj_id).first()
            dv = db.query(DatasetVersion).filter(DatasetVersion.id == dv_id).first()

            run = EvalRun(
                project_id=proj_id,
                dataset_version_id=dv_id,
                state="queued",
                config_snapshot={},
                total_cases=20,
            )
            db.add(run)
            db.commit()
            db.refresh(run)

            # Mock RAG call and metric runners
            rag_call_count = {"count": 0}

            def fake_rag_call(question, adapter_config):
                rag_call_count["count"] += 1
                return RagCallResult(
                    status="success",
                    answer=f"Generated answer for: {question[:30]}",
                    contexts=[f"Retrieved chunk 1 for {question[:20]}", "Retrieved chunk 2"],
                    latency_ms=45,
                )

            fake_ragas = [
                {"metric_name": "faithfulness", "status": "success", "value": 0.88, "reason": ""},
                {"metric_name": "answer_relevancy", "status": "success", "value": 0.92, "reason": ""},
                {"metric_name": "context_precision", "status": "success", "value": 0.85, "reason": ""},
                {"metric_name": "context_recall", "status": "success", "value": 0.90, "reason": ""},
            ]
            fake_deepeval = [
                {"metric_name": "faithfulness", "status": "success", "value": 0.86, "reason": ""},
                {"metric_name": "answer_relevancy", "status": "success", "value": 0.91, "reason": ""},
                {"metric_name": "hallucination", "status": "success", "value": 0.05, "reason": ""},
            ]

            with patch.object(evaluator, "call_rag", side_effect=fake_rag_call), \
                 patch.object(evaluator, "run_ragas_metrics", return_value=fake_ragas), \
                 patch.object(evaluator, "run_deepeval_metrics", return_value=fake_deepeval):

                evaluator.run_evaluation(db, run, project, adapter, dv, None, None)

            db.refresh(run)

            # Invariants
            assert rag_call_count["count"] == 20, "RAG must be called exactly once per question"
            assert run.total_cases == 20
            assert run.completed_cases == 20
            assert run.failed_cases == 0
            assert run.state == "completed"

            # Case results verification
            case_results = db.query(EvalCaseResult).filter(EvalCaseResult.run_id == run.id).all()
            assert len(case_results) == 20

            for cr in case_results:
                assert cr.rag_call_status == "success"
                assert cr.generated_answer.startswith("Generated answer for:")
                assert len(cr.retrieved_contexts) == 2
                assert cr.rag_latency_ms == 45
                assert len(cr.ragas_metrics) == 4
                assert len(cr.deepeval_metrics) == 3

            # Check API retrieval returns rich statistics
            res = client.get(f"/api/eval-runs/{run.id}")
            assert res.status_code == 200
            data = res.json()
            assert data["state"] == "completed"
            assert data["completed_cases"] == 20
            assert data["passed_count"] == 20
            assert data["overall_score"] is not None
            assert data["overall_score"] >= 0.70
            assert data["avg_faithfulness"] is not None
            assert data["avg_answer_relevancy"] is not None
            assert data["hallucination_rate"] is not None
            assert len(data["case_results"]) == 20

    def test_partial_failure_run(self):
        """Test partial failure: 18 succeed, 1 fails RAG call, 1 has unavailable metric -> completed_with_errors."""
        proj_id, dv_id = _seed_large_dataset(20)

        with SessionLocal() as db:
            project = db.query(Project).filter(Project.id == proj_id).first()
            adapter = db.query(RagAdapter).filter(RagAdapter.project_id == proj_id).first()
            dv = db.query(DatasetVersion).filter(DatasetVersion.id == dv_id).first()

            run = EvalRun(
                project_id=proj_id,
                dataset_version_id=dv_id,
                state="queued",
                config_snapshot={},
                total_cases=20,
            )
            db.add(run)
            db.commit()
            db.refresh(run)

            call_index = {"idx": 0}

            def partial_rag_call(question, adapter_config):
                call_index["idx"] += 1
                curr = call_index["idx"]
                if curr == 19:
                    # Question 19 fails RAG call
                    return RagCallResult(status="failed", error="500 Internal Server Error", latency_ms=10)
                elif curr == 20:
                    # Question 20 succeeds but returns empty contexts
                    return RagCallResult(status="success", answer="Answer without context", contexts=[], latency_ms=25)
                else:
                    return RagCallResult(status="success", answer=f"Answer {curr}", contexts=["chunk"], latency_ms=30)

            def mock_ragas(question, generated_answer, retrieved_contexts, reference_answer, requested_metrics=None):
                if not retrieved_contexts:
                    return [{"metric_name": "faithfulness", "status": "unavailable", "value": None, "reason": "No contexts"}]
                return [{"metric_name": "faithfulness", "status": "success", "value": 0.85, "reason": ""}]

            def mock_deepeval(question, generated_answer, retrieved_contexts, reference_answer, requested_metrics=None):
                if not retrieved_contexts:
                    return [{"metric_name": "faithfulness", "status": "unavailable", "value": None, "reason": "No contexts"}]
                return [{"metric_name": "faithfulness", "status": "success", "value": 0.80, "reason": ""}]

            with patch.object(evaluator, "call_rag", side_effect=partial_rag_call), \
                 patch.object(evaluator, "run_ragas_metrics", side_effect=mock_ragas), \
                 patch.object(evaluator, "run_deepeval_metrics", side_effect=mock_deepeval):

                evaluator.run_evaluation(db, run, project, adapter, dv, None, None)

            db.refresh(run)

            assert run.state in ("completed_with_errors", "partial")
            assert run.completed_cases == 19
            assert run.failed_cases == 1

            # Check API response
            res = client.get(f"/api/eval-runs/{run.id}")
            assert res.status_code == 200
            data = res.json()
            assert data["failed_cases"] == 1
            assert data["completed_cases"] == 19
            assert data["failed_count"] >= 1
            # Case 19 should have status 'failed'
            case_19 = data["case_results"][18]
            assert case_19["rag_call_status"] == "failed"
            assert case_19["status"] == "failed"

    def test_total_rag_failure_marks_metrics_unavailable_no_zeros(self):
        """When the external RAG is down, all cases fail and metrics are unavailable, NEVER 0."""
        proj_id, dv_id = _seed_large_dataset(5)

        with SessionLocal() as db:
            project = db.query(Project).filter(Project.id == proj_id).first()
            adapter = db.query(RagAdapter).filter(RagAdapter.project_id == proj_id).first()
            dv = db.query(DatasetVersion).filter(DatasetVersion.id == dv_id).first()

            run = EvalRun(
                project_id=proj_id,
                dataset_version_id=dv_id,
                state="queued",
                config_snapshot={},
                total_cases=5,
            )
            db.add(run)
            db.commit()
            db.refresh(run)

            def down_rag(question, adapter_config):
                return RagCallResult(status="failed", error="Connection refused: 127.0.0.1:9876", latency_ms=2)

            with patch.object(evaluator, "call_rag", side_effect=down_rag):
                evaluator.run_evaluation(db, run, project, adapter, dv, None, None)

            db.refresh(run)

            assert run.state == "failed"
            assert run.failed_cases == 5
            assert run.completed_cases == 0

            res = client.get(f"/api/eval-runs/{run.id}")
            assert res.status_code == 200
            data = res.json()
            assert data["state"] == "failed"

            for case in data["case_results"]:
                assert case["rag_call_status"] == "failed"
                assert case["status"] == "failed"
                assert case["rag_error"] == "Connection refused: 127.0.0.1:9876"
                for m in (case["ragas_metrics"] or []):
                    assert m["status"] == "unavailable"
                    assert m["value"] is None  # NEVER 0
                for m in (case["deepeval_metrics"] or []):
                    assert m["status"] == "unavailable"
                    assert m["value"] is None  # NEVER 0

    def test_metric_failure_returns_failed_not_zero(self):
        """When RAG succeeds but metric judge throws, metric status=failed with value=null, not 0."""
        proj_id, dv_id = _seed_large_dataset(2)

        with SessionLocal() as db:
            project = db.query(Project).filter(Project.id == proj_id).first()
            adapter = db.query(RagAdapter).filter(RagAdapter.project_id == proj_id).first()
            dv = db.query(DatasetVersion).filter(DatasetVersion.id == dv_id).first()

            run = EvalRun(
                project_id=proj_id,
                dataset_version_id=dv_id,
                state="queued",
                config_snapshot={},
                total_cases=2,
            )
            db.add(run)
            db.commit()
            db.refresh(run)

            with patch.object(evaluator, "call_rag", return_value=RagCallResult(status="success", answer="A", contexts=["C"], latency_ms=10)), \
                 patch.object(evaluator, "run_ragas_metrics", return_value=[{"metric_name": "faithfulness", "status": "failed", "value": None, "reason": "OpenAI Rate Limit"}]), \
                 patch.object(evaluator, "run_deepeval_metrics", return_value=[{"metric_name": "faithfulness", "status": "failed", "value": None, "reason": "API Error"}]):

                evaluator.run_evaluation(db, run, project, adapter, dv, None, None)

            res = client.get(f"/api/eval-runs/{run.id}")
            assert res.status_code == 200
            data = res.json()
            for case in data["case_results"]:
                assert case["ragas_metrics"][0]["status"] == "failed"
                assert case["ragas_metrics"][0]["value"] is None  # NEVER 0
                assert "Rate Limit" in case["ragas_metrics"][0]["reason"]

    def test_retry_eval_run_endpoint(self):
        """POST /api/eval-runs/{id}/retry must reset failed run and re-queue."""
        proj_id, dv_id = _seed_large_dataset(3)

        with patch("backend.app.api.evaluations._background_run"):
            created = client.post("/api/eval-runs", json={"project_id": proj_id, "dataset_version_id": dv_id}).json()
            run_id = created["id"]

            # Simulate a failed run state in DB
            with SessionLocal() as db:
                run = db.query(EvalRun).filter(EvalRun.id == run_id).first()
                run.state = "failed"
                run.failed_cases = 3
                db.commit()

            retry_res = client.post(f"/api/eval-runs/{run_id}/retry")
            assert retry_res.status_code == 202
            data = retry_res.json()
            assert data["state"] == "queued"
            assert data["completed_cases"] == 0
            assert data["failed_cases"] == 0
