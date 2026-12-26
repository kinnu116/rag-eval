"""
Phase 4 Tests – RAG Evaluation Engine

ALL RULES ENFORCED:
- RAG called EXACTLY ONCE per test case
- RAGAS and DeepEval metrics share the single RAG result
- Unavailable metrics are status=unavailable, value=null — NEVER 0
- Missing API key → unavailable
- Missing contexts → unavailable for context-dependent metrics
- Missing reference_answer → unavailable for reference-dependent metrics
- All previous tests must pass (regression covered by running full suite)
"""
import pytest
from unittest.mock import patch, MagicMock, call
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.core.database import Base, engine

client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_db():
    Base.metadata.create_all(bind=engine)
    yield


# ================================================================
# Helper: seed project + adapter + dataset version
# ================================================================

def _seed_eval_fixtures():
    """Returns (project_id, dataset_version_id)"""
    proj = client.post("/api/projects", json={"name": "Eval Test Project"}).json()
    proj_id = proj["id"]

    # Configure adapter
    client.put(f"/api/projects/{proj_id}/adapter", json={
        "adapter_type": "http_post",
        "endpoint": "http://127.0.0.1:9876/ask",
        "request_schema": {"question_key": "question"},
        "response_mapping": {"answer_path": "answer", "contexts_path": "contexts"},
    })

    # Create dataset + test case + snapshot
    ds = client.post("/api/datasets", json={"name": "Eval DS"}).json()
    ds_id = ds["id"]

    client.post(f"/api/datasets/{ds_id}/test-cases", json={
        "question": "What is retrieval-augmented generation?",
        "reference_answer": "RAG combines retrieval with generation.",
        "category": "factual"
    })

    ver = client.post(f"/api/datasets/{ds_id}/versions", json={"name": "v1"}).json()
    return proj_id, ver["id"]


# ================================================================
# Rag Client Unit Tests
# ================================================================

class TestRagClient:
    """Tests that the RAG client correctly calls, extracts, and handles responses."""

    def test_successful_call(self):
        from backend.app.services.rag_client import call_rag
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"answer": "RAG answer", "contexts": ["ctx1", "ctx2"]}

        with patch("httpx.Client") as mock_client:
            mock_client.return_value.__enter__.return_value.post.return_value = mock_resp
            result = call_rag("What is RAG?", {
                "adapter_type": "http_post",
                "endpoint": "http://127.0.0.1:9876/ask",
                "http_method": "POST",
                "request_schema": {"question_key": "question"},
                "response_mapping": {"answer_path": "answer", "contexts_path": "contexts"},
                "headers": {},
                "timeout_seconds": 30,
            })

        assert result.status == "success"
        assert result.answer == "RAG answer"
        assert result.contexts == ["ctx1", "ctx2"]
        assert result.error is None

    def test_http_error_response(self):
        from backend.app.services.rag_client import call_rag
        mock_resp = MagicMock()
        mock_resp.status_code = 500
        mock_resp.text = "Internal Server Error"

        with patch("httpx.Client") as mock_client:
            mock_client.return_value.__enter__.return_value.post.return_value = mock_resp
            result = call_rag("question", {
                "adapter_type": "http_post", "endpoint": "http://127.0.0.1:9876/ask",
                "http_method": "POST", "request_schema": {"question_key": "question"},
                "response_mapping": {"answer_path": "answer", "contexts_path": "contexts"},
                "headers": {}, "timeout_seconds": 30,
            })

        assert result.status == "failed"
        assert result.answer is None
        assert "500" in result.error

    def test_malformed_json_response(self):
        from backend.app.services.rag_client import call_rag
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.side_effect = Exception("not json")
        mock_resp.text = "not json at all"

        with patch("httpx.Client") as mock_client:
            mock_client.return_value.__enter__.return_value.post.return_value = mock_resp
            result = call_rag("question", {
                "adapter_type": "http_post", "endpoint": "http://127.0.0.1:9876/ask",
                "http_method": "POST", "request_schema": {"question_key": "question"},
                "response_mapping": {"answer_path": "answer", "contexts_path": "contexts"},
                "headers": {}, "timeout_seconds": 30,
            })

        assert result.status == "malformed"
        assert result.answer is None

    def test_missing_answer_path(self):
        from backend.app.services.rag_client import call_rag
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"response": "RAG answer"}  # wrong key

        with patch("httpx.Client") as mock_client:
            mock_client.return_value.__enter__.return_value.post.return_value = mock_resp
            result = call_rag("question", {
                "adapter_type": "http_post", "endpoint": "http://127.0.0.1:9876/ask",
                "http_method": "POST", "request_schema": {"question_key": "question"},
                "response_mapping": {"answer_path": "answer", "contexts_path": "contexts"},
                "headers": {}, "timeout_seconds": 30,
            })

        assert result.status == "malformed"
        assert "answer_path" in result.error

    def test_connect_error(self):
        import httpx
        from backend.app.services.rag_client import call_rag

        with patch("httpx.Client") as mock_client:
            mock_client.return_value.__enter__.return_value.post.side_effect = httpx.ConnectError("refused")
            result = call_rag("question", {
                "adapter_type": "http_post", "endpoint": "http://127.0.0.1:9999/ask",
                "http_method": "POST", "request_schema": {"question_key": "question"},
                "response_mapping": {"answer_path": "answer", "contexts_path": "contexts"},
                "headers": {}, "timeout_seconds": 5,
            })

        assert result.status == "failed"
        assert result.answer is None

    def test_nested_answer_path(self):
        """Dotted path extraction: response_mapping.answer_path = 'result.text'"""
        from backend.app.services.rag_client import call_rag, _extract_nested
        data = {"result": {"text": "deep answer"}}
        assert _extract_nested(data, "result.text") == "deep answer"
        assert _extract_nested(data, "result.missing") is None


# ================================================================
# RAGAS Runner Unit Tests
# ================================================================

class TestRagasRunner:

    def test_missing_api_key(self, monkeypatch):
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        from backend.app.services.ragas_runner import run_ragas_metrics

        results = run_ragas_metrics(
            question="Q", generated_answer="A",
            retrieved_contexts=["ctx"], reference_answer="ref"
        )

        assert all(r["status"] == "unavailable" for r in results), "All metrics must be unavailable without API key"
        assert all(r["value"] is None for r in results), "No fake 0 values allowed"
        assert all("OPENAI_API_KEY" in r["reason"] for r in results)

    def test_missing_contexts(self, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "test-key")
        from backend.app.services.ragas_runner import run_ragas_metrics

        results = run_ragas_metrics(
            question="Q", generated_answer="A",
            retrieved_contexts=None,  # no contexts
            reference_answer="ref"
        )

        # faithfulness requires contexts
        faith = next(r for r in results if r["metric_name"] == "faithfulness")
        assert faith["status"] == "unavailable"
        assert faith["value"] is None

    def test_missing_reference_answer(self, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "test-key")
        from backend.app.services.ragas_runner import run_ragas_metrics

        results = run_ragas_metrics(
            question="Q", generated_answer="A",
            retrieved_contexts=["ctx1"],
            reference_answer=None   # no reference
        )

        # context_recall needs reference
        recall = next((r for r in results if r["metric_name"] == "context_recall"), None)
        if recall:
            assert recall["status"] == "unavailable"
            assert recall["value"] is None

        # answer_correctness needs reference
        corr = next((r for r in results if r["metric_name"] == "answer_correctness"), None)
        if corr:
            assert corr["status"] == "unavailable"
            assert corr["value"] is None

    def test_ragas_not_installed(self, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "test-key")
        import sys
        with patch.dict(sys.modules, {"ragas": None}):
            from importlib import reload
            import backend.app.services.ragas_runner as rr
            reload(rr)
            results = rr.run_ragas_metrics("Q", "A", ["ctx"], "ref")
            assert all(r["status"] == "failed" for r in results)

    def test_ragas_success_mocked(self, monkeypatch):
        """RAGAS succeeds when API key and ragas are available."""
        monkeypatch.setenv("OPENAI_API_KEY", "test-key")
        from backend.app.services.ragas_runner import run_ragas_metrics

        mock_score_result = {"faithfulness": [0.85]}

        with patch("backend.app.services.ragas_runner._import_ragas") as mock_import, \
             patch("backend.app.services.ragas_runner._run_single_ragas_metric") as mock_run:

            mock_import.return_value = (MagicMock(), "0.2.0")
            mock_run.return_value = {"metric_name": "faithfulness", "status": "success", "value": 0.85, "reason": ""}

            results = run_ragas_metrics(
                question="What is RAG?", generated_answer="RAG is...",
                retrieved_contexts=["ctx1"], reference_answer="RAG is...",
                requested_metrics=["faithfulness"]
            )

        assert any(r["status"] == "success" and r["value"] == 0.85 for r in results)

    def test_ragas_metric_failure_returns_failed_not_zero(self, monkeypatch):
        """If RAGAS throws, return status=failed with value=null, not 0."""
        monkeypatch.setenv("OPENAI_API_KEY", "test-key")

        with patch("backend.app.services.ragas_runner._import_ragas") as mock_import, \
             patch("backend.app.services.ragas_runner._run_single_ragas_metric") as mock_run:

            mock_import.return_value = (MagicMock(), "0.2.0")
            mock_run.return_value = {"metric_name": "faithfulness", "status": "failed", "value": None, "reason": "LLM error"}

            from backend.app.services.ragas_runner import run_ragas_metrics
            results = run_ragas_metrics("Q", "A", ["ctx"], "ref", requested_metrics=["faithfulness"])

        faith = results[0]
        assert faith["status"] == "failed"
        assert faith["value"] is None  # NEVER 0


# ================================================================
# DeepEval Runner Unit Tests
# ================================================================

class TestDeepEvalRunner:

    def test_missing_api_key(self, monkeypatch):
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        from backend.app.services.deepeval_runner import run_deepeval_metrics

        results = run_deepeval_metrics(
            question="Q", generated_answer="A",
            retrieved_contexts=["ctx"], reference_answer="ref"
        )

        assert all(r["status"] == "unavailable" for r in results)
        assert all(r["value"] is None for r in results)

    def test_missing_contexts_for_faithfulness(self, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "test-key")
        from backend.app.services.deepeval_runner import run_deepeval_metrics

        results = run_deepeval_metrics(
            question="Q", generated_answer="A",
            retrieved_contexts=None, reference_answer="ref",
            requested_metrics=["faithfulness"]
        )

        faith = results[0]
        assert faith["status"] == "unavailable"
        assert faith["value"] is None

    def test_missing_reference_for_correctness(self, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "test-key")
        from backend.app.services.deepeval_runner import run_deepeval_metrics

        results = run_deepeval_metrics(
            question="Q", generated_answer="A",
            retrieved_contexts=["ctx"], reference_answer=None,
            requested_metrics=["answer_correctness"]
        )

        corr = results[0]
        assert corr["status"] == "unavailable"
        assert corr["value"] is None

    def test_deepeval_success_mocked(self, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "test-key")

        with patch("backend.app.services.deepeval_runner._run_deepeval_single") as mock_single:
            mock_single.return_value = {"metric_name": "faithfulness", "status": "success", "value": 0.9, "reason": "ok"}
            from backend.app.services.deepeval_runner import run_deepeval_metrics
            results = run_deepeval_metrics(
                "Q", "A", ["ctx"], "ref", requested_metrics=["faithfulness"]
            )

        assert results[0]["status"] == "success"
        assert results[0]["value"] == 0.9


# ================================================================
# Evaluation Orchestrator Tests
# ================================================================

class TestEvaluator:

    def test_rag_called_exactly_once_per_test_case(self):
        """THE MOST CRITICAL TEST: RAG must be called exactly once per case."""
        from backend.app.services import evaluator
        from backend.app.services.rag_client import RagCallResult
        from backend.app.core.database import SessionLocal
        from backend.app.models.evaluation import EvalRun
        from backend.app.models.adapter import RagAdapter
        from backend.app.models.dataset import DatasetVersion
        from backend.app.models.project import Project

        proj_id, dv_id = _seed_eval_fixtures()

        with SessionLocal() as db:
            project = db.query(Project).filter(Project.id == proj_id).first()
            adapter = db.query(RagAdapter).filter(RagAdapter.project_id == proj_id).first()
            dv = db.query(DatasetVersion).filter(DatasetVersion.id == dv_id).first()

            run = EvalRun(project_id=proj_id, dataset_version_id=dv_id, state="pending", config_snapshot={})
            db.add(run)
            db.commit()
            db.refresh(run)

            call_count = {"n": 0}

            def fake_rag_call(question, adapter_config):
                call_count["n"] += 1
                return RagCallResult(
                    status="success", answer="Test answer",
                    contexts=["ctx1"], latency_ms=10
                )

            with patch.object(evaluator, "call_rag", side_effect=fake_rag_call), \
                 patch.object(evaluator, "run_ragas_metrics", return_value=[
                     {"metric_name": "faithfulness", "status": "success", "value": 0.8, "reason": ""}
                 ]), \
                 patch.object(evaluator, "run_deepeval_metrics", return_value=[
                     {"metric_name": "faithfulness", "status": "success", "value": 0.85, "reason": ""}
                 ]):
                evaluator.run_evaluation(db, run, project, adapter, dv, None, None)

            n_cases = len(dv.snapshot_json)
            assert call_count["n"] == n_cases, (
                f"RAG was called {call_count['n']} times for {n_cases} test case(s). "
                "It must be called EXACTLY ONCE per case."
            )

    def test_rag_failure_marks_metrics_unavailable(self):
        from backend.app.services import evaluator
        from backend.app.services.rag_client import RagCallResult
        from backend.app.core.database import SessionLocal
        from backend.app.models.evaluation import EvalRun, EvalCaseResult
        from backend.app.models.adapter import RagAdapter
        from backend.app.models.dataset import DatasetVersion
        from backend.app.models.project import Project

        proj_id, dv_id = _seed_eval_fixtures()

        with SessionLocal() as db:
            project = db.query(Project).filter(Project.id == proj_id).first()
            adapter = db.query(RagAdapter).filter(RagAdapter.project_id == proj_id).first()
            dv = db.query(DatasetVersion).filter(DatasetVersion.id == dv_id).first()

            run = EvalRun(project_id=proj_id, dataset_version_id=dv_id, state="pending", config_snapshot={})
            db.add(run)
            db.commit()
            db.refresh(run)

            def failing_rag(question, adapter_config):
                return RagCallResult(
                    status="failed", answer=None, contexts=None,
                    latency_ms=5, error="Connection refused"
                )

            with patch.object(evaluator, "call_rag", side_effect=failing_rag):
                evaluator.run_evaluation(db, run, project, adapter, dv, None, None)

            db.refresh(run)
            assert run.state in ("failed", "partial")
            assert run.failed_cases > 0

            case = db.query(EvalCaseResult).filter(EvalCaseResult.run_id == run.id).first()
            assert case.rag_call_status == "failed"
            # All metrics must be unavailable, not 0
            for m in (case.ragas_metrics or []):
                assert m["status"] == "unavailable"
                assert m["value"] is None

    def test_persistence_stores_all_fields(self):
        from backend.app.services import evaluator
        from backend.app.services.rag_client import RagCallResult
        from backend.app.core.database import SessionLocal
        from backend.app.models.evaluation import EvalRun, EvalCaseResult
        from backend.app.models.adapter import RagAdapter
        from backend.app.models.dataset import DatasetVersion
        from backend.app.models.project import Project

        proj_id, dv_id = _seed_eval_fixtures()

        with SessionLocal() as db:
            project = db.query(Project).filter(Project.id == proj_id).first()
            adapter = db.query(RagAdapter).filter(RagAdapter.project_id == proj_id).first()
            dv = db.query(DatasetVersion).filter(DatasetVersion.id == dv_id).first()

            run = EvalRun(project_id=proj_id, dataset_version_id=dv_id, state="pending", config_snapshot={})
            db.add(run)
            db.commit()
            db.refresh(run)

            with patch.object(evaluator, "call_rag") as mock_call, \
                 patch.object(evaluator, "run_ragas_metrics", return_value=[
                     {"metric_name": "faithfulness", "status": "success", "value": 0.9, "reason": "good"}
                 ]), \
                 patch.object(evaluator, "run_deepeval_metrics", return_value=[
                     {"metric_name": "faithfulness", "status": "success", "value": 0.88, "reason": "ok"}
                 ]):
                mock_call.return_value = RagCallResult(
                    status="success", answer="Persisted answer",
                    contexts=["context A"], latency_ms=42
                )
                evaluator.run_evaluation(db, run, project, adapter, dv, None, None)

            db.refresh(run)
            case = db.query(EvalCaseResult).filter(EvalCaseResult.run_id == run.id).first()

            # Verify all fields persisted
            assert case.generated_answer == "Persisted answer"
            assert case.retrieved_contexts == ["context A"]
            assert case.rag_latency_ms == 42
            assert case.rag_call_status == "success"
            assert len(case.ragas_metrics) == 1
            assert case.ragas_metrics[0]["value"] == 0.9
            assert len(case.deepeval_metrics) == 1

            # Verify reproducibility snapshot
            assert "ragas_version" in run.config_snapshot
            assert "deepeval_version" in run.config_snapshot
            assert "adapter" in run.config_snapshot
            assert "timestamp" in run.config_snapshot
            # Secret headers must NOT be in snapshot
            assert "headers" not in run.config_snapshot.get("adapter", {})


# ================================================================
# Evaluation API Tests
# ================================================================

class TestEvaluationAPI:

    def test_create_run_no_adapter(self):
        proj = client.post("/api/projects", json={"name": "NoAdapter"}).json()
        ds = client.post("/api/datasets", json={"name": "DS"}).json()
        client.post(f"/api/datasets/{ds['id']}/test-cases", json={"question": "Q"})
        ver = client.post(f"/api/datasets/{ds['id']}/versions", json={}).json()

        res = client.post("/api/eval-runs", json={
            "project_id": proj["id"],
            "dataset_version_id": ver["id"]
        })
        assert res.status_code == 400
        assert "adapter" in res.json()["detail"].lower()

    def test_create_run_returns_202(self):
        proj_id, dv_id = _seed_eval_fixtures()

        with patch("backend.app.api.evaluations._background_run"):
            res = client.post("/api/eval-runs", json={
                "project_id": proj_id,
                "dataset_version_id": dv_id
            })

        assert res.status_code == 202
        data = res.json()
        assert data["state"] in ("pending", "queued")
        assert data["total_cases"] > 0

    def test_list_runs(self):
        proj_id, dv_id = _seed_eval_fixtures()

        with patch("backend.app.api.evaluations._background_run"):
            client.post("/api/eval-runs", json={"project_id": proj_id, "dataset_version_id": dv_id})

        res = client.get("/api/eval-runs")
        assert res.status_code == 200
        assert len(res.json()) >= 1

    def test_get_run(self):
        proj_id, dv_id = _seed_eval_fixtures()

        with patch("backend.app.api.evaluations._background_run"):
            run = client.post("/api/eval-runs", json={"project_id": proj_id, "dataset_version_id": dv_id}).json()

        res = client.get(f"/api/eval-runs/{run['id']}")
        assert res.status_code == 200
        assert "case_results" in res.json()

    def test_get_nonexistent_run(self):
        res = client.get("/api/eval-runs/00000000-0000-0000-0000-000000000000")
        assert res.status_code == 404

    def test_empty_dataset_version_rejected(self):
        proj = client.post("/api/projects", json={"name": "EmptyDS"}).json()
        client.put(f"/api/projects/{proj['id']}/adapter", json={
            "adapter_type": "http_post",
            "endpoint": "http://127.0.0.1:9876/ask",
            "request_schema": {"question_key": "question"},
            "response_mapping": {"answer_path": "answer", "contexts_path": "contexts"},
        })
        ds = client.post("/api/datasets", json={"name": "EmptyDS"}).json()
        # Manually create a version with no snapshot (direct DB)
        from backend.app.core.database import SessionLocal
        from backend.app.models.dataset import DatasetVersion
        with SessionLocal() as db:
            ver = DatasetVersion(dataset_id=ds["id"], version_number=1, snapshot_json=[])
            db.add(ver)
            db.commit()
            db.refresh(ver)
            ver_id = ver.id

        res = client.post("/api/eval-runs", json={
            "project_id": proj["id"],
            "dataset_version_id": ver_id
        })
        assert res.status_code == 400
