import io
import zipfile
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.core.database import SessionLocal, Base, engine

client = TestClient(app)
FIXTURES_DIR = Path(__file__).parent / "fixtures"

@pytest.fixture(autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    yield

def make_zip_from_dir(directory: Path) -> io.BytesIO:
    bio = io.BytesIO()
    with zipfile.ZipFile(bio, "w", zipfile.ZIP_DEFLATED) as zf:
        for file in directory.rglob("*"):
            if file.is_file():
                rel = file.relative_to(directory)
                zf.write(file, arcname=str(rel))
    bio.seek(0)
    return bio

def test_api_health():
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "healthy"

def test_project_create_list_get():
    # Create
    create_res = client.post("/api/projects", json={
        "name": "Test Project 1",
        "description": "A demo project for test cases"
    })
    assert create_res.status_code == 201
    data = create_res.json()
    proj_id = data["id"]
    assert data["name"] == "Test Project 1"
    assert data["status"] == "created"

    # List
    list_res = client.get("/api/projects")
    assert list_res.status_code == 200
    ids = [p["id"] for p in list_res.json()]
    assert proj_id in ids

    # Get
    get_res = client.get(f"/api/projects/{proj_id}")
    assert get_res.status_code == 200
    assert get_res.json()["id"] == proj_id

def test_project_upload_and_analysis_flow():
    # 1. Create project
    proj_res = client.post("/api/projects", json={"name": "FastAPI Chroma Project"})
    proj_id = proj_res.json()["id"]

    # 2. Package fixture as ZIP
    fixture_dir = FIXTURES_DIR / "fastapi_chroma"
    zip_stream = make_zip_from_dir(fixture_dir)

    # 3. Upload ZIP
    upload_res = client.post(
        f"/api/projects/{proj_id}/upload",
        files={"file": ("project.zip", zip_stream, "application/zip")}
    )
    assert upload_res.status_code == 200
    uploaded_data = upload_res.json()
    assert uploaded_data["status"] == "ready"
    assert uploaded_data["analysis"] is not None
    assert uploaded_data["analysis"]["framework"] == "fastapi"
    assert uploaded_data["analysis"]["vector_db"] == "chroma"

    # 4. Fetch Analysis endpoint directly
    analysis_res = client.get(f"/api/projects/{proj_id}/analysis")
    assert analysis_res.status_code == 200
    analysis_data = analysis_res.json()
    assert analysis_data["project_id"] == proj_id
    assert analysis_data["framework"] == "fastapi"
    assert analysis_data["compatibility"] == "supported"
    assert "/query" in [r["path"] for r in analysis_data["report_json"]["routes"]]

def test_malicious_zip_upload_rejection():
    # 1. Create project
    proj_res = client.post("/api/projects", json={"name": "Malicious Upload Test"})
    proj_id = proj_res.json()["id"]

    # 2. Build zip-slip archive
    bio = io.BytesIO()
    with zipfile.ZipFile(bio, "w") as zf:
        zf.writestr("../etc/evil.txt", "attack payload")
    bio.seek(0)

    # 3. Upload malicious zip
    upload_res = client.post(
        f"/api/projects/{proj_id}/upload",
        files={"file": ("exploit.zip", bio, "application/zip")}
    )
    assert upload_res.status_code == 400
    assert "Path traversal detected" in upload_res.json()["detail"]

    # Check project status set to failed
    get_res = client.get(f"/api/projects/{proj_id}")
    assert get_res.json()["status"] == "failed"

def test_archive_project():
    proj_res = client.post("/api/projects", json={"name": "To Archive"})
    proj_id = proj_res.json()["id"]

    del_res = client.delete(f"/api/projects/{proj_id}")
    assert del_res.status_code == 200

    # Non-archived list shouldn't include it
    list_res = client.get("/api/projects")
    ids = [p["id"] for p in list_res.json()]
    assert proj_id not in ids
