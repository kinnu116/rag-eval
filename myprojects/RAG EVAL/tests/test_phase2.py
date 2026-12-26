import pytest
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.core.database import Base, engine

client = TestClient(app)

@pytest.fixture(autouse=True)
def reset_db():
    Base.metadata.create_all(bind=engine)
    yield

# -------- Dataset CRUD --------

def test_create_dataset():
    res = client.post("/api/datasets", json={"name": "Healthcare Q&A", "description": "Test set"})
    assert res.status_code == 201
    data = res.json()
    assert data["name"] == "Healthcare Q&A"
    assert data["is_archived"] == False
    assert data["test_case_count"] == 0
    return data["id"]

def test_list_datasets():
    client.post("/api/datasets", json={"name": "DS List Test"})
    res = client.get("/api/datasets")
    assert res.status_code == 200
    assert isinstance(res.json(), list)
    names = [d["name"] for d in res.json()]
    assert "DS List Test" in names

def test_get_dataset():
    r = client.post("/api/datasets", json={"name": "Get Me"})
    ds_id = r.json()["id"]
    res = client.get(f"/api/datasets/{ds_id}")
    assert res.status_code == 200
    assert res.json()["id"] == ds_id
    assert "test_cases" in res.json()

def test_get_nonexistent_dataset():
    res = client.get("/api/datasets/00000000-0000-0000-0000-000000000000")
    assert res.status_code == 404

# -------- Test Cases --------

def _make_dataset(name="Test DS"):
    r = client.post("/api/datasets", json={"name": name})
    return r.json()["id"]

def test_create_test_case():
    ds_id = _make_dataset("TCCreate")
    res = client.post(f"/api/datasets/{ds_id}/test-cases", json={
        "question": "What is RAG?",
        "reference_answer": "Retrieval Augmented Generation",
        "category": "factual"
    })
    assert res.status_code == 201
    tc = res.json()
    assert tc["question"] == "What is RAG?"
    assert tc["reference_answer"] == "Retrieval Augmented Generation"
    assert tc["category"] == "factual"
    assert tc["is_active"] == True

def test_create_test_case_without_reference_answer():
    ds_id = _make_dataset("TCNoRef")
    res = client.post(f"/api/datasets/{ds_id}/test-cases", json={
        "question": "Tell me about chunking",
        "category": "contextual"
    })
    assert res.status_code == 201
    assert res.json()["reference_answer"] is None

def test_invalid_category():
    ds_id = _make_dataset("TCBadCat")
    res = client.post(f"/api/datasets/{ds_id}/test-cases", json={
        "question": "A question",
        "category": "made_up_category"
    })
    assert res.status_code == 422
    detail = str(res.json())
    assert "Invalid category" in detail or "made_up_category" in detail

def test_all_valid_categories():
    ds_id = _make_dataset("TCAllCats")
    valid_cats = ["factual", "contextual", "multi-hop", "negative", "out-of-domain", "custom"]
    for cat in valid_cats:
        res = client.post(f"/api/datasets/{ds_id}/test-cases", json={
            "question": f"Question for {cat}", "category": cat
        })
        assert res.status_code == 201, f"Failed for category '{cat}'"

def test_update_test_case():
    ds_id = _make_dataset("TCUpdate")
    tc_id = client.post(f"/api/datasets/{ds_id}/test-cases", json={"question": "Old Q"}).json()["id"]
    res = client.put(f"/api/test-cases/{tc_id}", json={
        "question": "Updated Question",
        "reference_answer": "New Reference",
        "category": "multi-hop"
    })
    assert res.status_code == 200
    assert res.json()["question"] == "Updated Question"
    assert res.json()["category"] == "multi-hop"

def test_delete_test_case():
    ds_id = _make_dataset("TCDelete")
    tc_id = client.post(f"/api/datasets/{ds_id}/test-cases", json={"question": "Delete me"}).json()["id"]
    res = client.delete(f"/api/test-cases/{tc_id}")
    assert res.status_code == 200
    # Verify gone
    tcs = client.get(f"/api/datasets/{ds_id}/test-cases").json()
    ids = [tc["id"] for tc in tcs]
    assert tc_id not in ids

# -------- Dataset Versioning --------

def test_create_dataset_version():
    ds_id = _make_dataset("DSVer")
    # Add test cases first
    client.post(f"/api/datasets/{ds_id}/test-cases", json={"question": "V1 Q1"})
    client.post(f"/api/datasets/{ds_id}/test-cases", json={"question": "V1 Q2"})
    res = client.post(f"/api/datasets/{ds_id}/versions", json={"name": "v1 Initial"})
    assert res.status_code == 201
    v = res.json()
    assert v["version_number"] == 1
    assert v["test_case_count"] == 2
    assert len(v["snapshot_json"]) == 2

def test_version_snapshot_is_immutable():
    """Verify snapshot captures state at version time, not later modifications."""
    ds_id = _make_dataset("DSImmut")
    tc_id = client.post(f"/api/datasets/{ds_id}/test-cases", json={"question": "Original"}).json()["id"]
    ver = client.post(f"/api/datasets/{ds_id}/versions", json={}).json()
    # Modify test case after snapshot
    client.put(f"/api/test-cases/{tc_id}", json={"question": "Modified after snapshot"})
    # Snapshot should still have original
    ver_list = client.get(f"/api/datasets/{ds_id}/versions").json()
    snapshot = ver_list[0]["snapshot_json"]
    assert snapshot[0]["question"] == "Original"

def test_version_requires_active_test_cases():
    ds_id = _make_dataset("DSEmpty")
    res = client.post(f"/api/datasets/{ds_id}/versions", json={})
    assert res.status_code == 400
    assert "zero active test cases" in res.json()["detail"]

# -------- Adapter Configuration --------

def _make_project():
    r = client.post("/api/projects", json={"name": "Adapter Test Project"})
    return r.json()["id"]

def test_create_adapter():
    proj_id = _make_project()
    res = client.put(f"/api/projects/{proj_id}/adapter", json={
        "adapter_type": "http_post",
        "endpoint": "http://127.0.0.1:8001/query",
        "http_method": "POST",
        "request_schema": {"question_key": "question"},
        "response_mapping": {"answer_path": "answer", "contexts_path": "contexts"},
        "headers": {},
        "timeout_seconds": 30
    })
    assert res.status_code == 200
    data = res.json()
    assert data["endpoint"] == "http://127.0.0.1:8001/query"
    assert data["is_configured"] == True

def test_get_adapter():
    proj_id = _make_project()
    client.put(f"/api/projects/{proj_id}/adapter", json={
        "adapter_type": "http_post",
        "endpoint": "http://127.0.0.1:8001/ask",
        "request_schema": {"question_key": "question"},
        "response_mapping": {"answer_path": "answer", "contexts_path": "contexts"},
    })
    res = client.get(f"/api/projects/{proj_id}/adapter")
    assert res.status_code == 200
    assert res.json()["endpoint"] == "http://127.0.0.1:8001/ask"

def test_secret_header_masking():
    """Secrets in headers must NEVER appear in API responses."""
    proj_id = _make_project()
    client.put(f"/api/projects/{proj_id}/adapter", json={
        "adapter_type": "http_post",
        "endpoint": "http://127.0.0.1:9000/query",
        "request_schema": {"question_key": "question"},
        "response_mapping": {"answer_path": "answer", "contexts_path": "contexts"},
        "headers": {"Authorization": "Bearer sk-secret-key-123", "X-Api-Key": "my-secret"},
    })
    res = client.get(f"/api/projects/{proj_id}/adapter")
    assert res.status_code == 200
    headers = res.json()["headers"]
    # Secret values must be masked
    assert headers.get("Authorization") == "***"
    assert headers.get("X-Api-Key") == "***"
    assert "sk-secret-key-123" not in str(headers)
    assert "my-secret" not in str(headers)

def test_invalid_adapter_endpoint():
    proj_id = _make_project()
    res = client.put(f"/api/projects/{proj_id}/adapter", json={
        "adapter_type": "http_post",
        "endpoint": "not-a-url",
        "request_schema": {"question_key": "question"},
        "response_mapping": {"answer_path": "answer", "contexts_path": "contexts"},
    })
    assert res.status_code == 400

def test_adapter_validation_endpoint():
    proj_id = _make_project()
    res = client.post(f"/api/projects/{proj_id}/adapter/validate", json={
        "adapter_type": "http_post",
        "endpoint": "http://127.0.0.1:9999/query",
        "request_schema": {"question_key": "question"},
        "response_mapping": {"answer_path": "answer", "contexts_path": "contexts"},
    })
    assert res.status_code == 200
    assert res.json()["is_valid"] == True

# -------- Readiness --------

def test_readiness_endpoint():
    proj_id = _make_project()
    res = client.get(f"/api/projects/{proj_id}/readiness")
    assert res.status_code == 200
    data = res.json()
    assert "checks" in data
    assert "overall_status" in data
    assert "is_ready" in data
    # Without upload/adapter the project is not ready
    assert data["is_ready"] == False
