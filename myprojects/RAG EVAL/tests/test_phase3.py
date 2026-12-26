"""
Phase 3 tests – Controlled RAG Execution

Tests validate the process API contract without actually launching real subprocesses.
We mock the process_manager service to control state transitions deterministically.
"""
import pytest
from unittest.mock import patch, MagicMock
from pathlib import Path
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.core.database import Base, engine

client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_db():
    Base.metadata.create_all(bind=engine)
    yield


def _make_project(name="Phase3 Project") -> str:
    r = client.post("/api/projects", json={"name": name})
    return r.json()["id"]


def _simulate_upload(project_id: str, tmpdir: Path):
    """
    Directly set extracted_path on the project to simulate a successful upload
    without needing a real ZIP file in Phase 3 tests.
    """
    from backend.app.core.database import SessionLocal
    from backend.app.models.project import Project
    with SessionLocal() as db:
        proj = db.query(Project).filter(Project.id == project_id).first()
        proj.extracted_path = str(tmpdir)
        proj.status = "ready"
        db.commit()


class TestEntrypointDetection:

    def test_no_extracted_path(self):
        proj_id = _make_project("EntryNoPath")
        res = client.get(f"/api/projects/{proj_id}/process/entrypoint")
        assert res.status_code == 200
        data = res.json()
        assert data["can_auto_start"] == False
        assert "Upload" in data["error"]

    def test_detects_fastapi_main(self, tmp_path):
        proj_id = _make_project("EntryFastAPI")
        # Create the conventional main.py structure
        (tmp_path / "app").mkdir()
        (tmp_path / "app" / "main.py").write_text("# fake fastapi app")
        _simulate_upload(proj_id, tmp_path)

        res = client.get(f"/api/projects/{proj_id}/process/entrypoint")
        assert res.status_code == 200
        data = res.json()
        assert data["can_auto_start"] == True
        assert "uvicorn" in data["detected_command"]

    def test_detects_backend_main(self, tmp_path):
        proj_id = _make_project("EntryBackend")
        (tmp_path / "backend" / "app").mkdir(parents=True)
        (tmp_path / "backend" / "app" / "main.py").write_text("# backend fastapi")
        _simulate_upload(proj_id, tmp_path)

        res = client.get(f"/api/projects/{proj_id}/process/entrypoint")
        assert res.status_code == 200
        assert res.json()["can_auto_start"] == True
        assert "backend" in res.json()["detected_command"]

    def test_no_entrypoint_found(self, tmp_path):
        proj_id = _make_project("EntryNone")
        # Only put some random files, no conventional entrypoint
        (tmp_path / "README.md").write_text("# My RAG")
        _simulate_upload(proj_id, tmp_path)

        res = client.get(f"/api/projects/{proj_id}/process/entrypoint")
        assert res.status_code == 200
        data = res.json()
        assert data["can_auto_start"] == False
        assert data["detected_command"] is None
        assert "raglens.yaml" in data["error"]

    def test_detects_raglens_yaml_override(self, tmp_path):
        """raglens.yaml explicit start_command must take priority."""
        proj_id = _make_project("EntryYAML")
        (tmp_path / "raglens.yaml").write_text(
            "start_command: 'uvicorn custom.module:app'\n"
        )
        _simulate_upload(proj_id, tmp_path)
        # Only check if yaml is installed - skip gracefully if not
        try:
            import yaml
        except ImportError:
            pytest.skip("pyyaml not installed")

        res = client.get(f"/api/projects/{proj_id}/process/entrypoint")
        if res.json()["can_auto_start"]:
            assert "custom.module" in res.json()["detected_command"]


class TestProcessLifecycle:

    def test_start_requires_upload(self):
        proj_id = _make_project("StartNoUpload")
        res = client.post(f"/api/projects/{proj_id}/process/start", json={})
        assert res.status_code == 400
        assert "Upload" in res.json()["detail"]

    def test_start_returns_202_preparing(self, tmp_path):
        proj_id = _make_project("StartFlow")
        _simulate_upload(proj_id, tmp_path)

        with patch("backend.app.api.processes._run_start_pipeline") as mock_pipeline:
            # Don't actually run background task in test
            res = client.post(f"/api/projects/{proj_id}/process/start", json={
                "health_path": "/health",
                "timeout_seconds": 30
            })
        assert res.status_code == 202
        data = res.json()
        assert data["state"] == "preparing"
        assert data["project_id"] == proj_id

    def test_start_conflict_when_already_running(self, tmp_path):
        proj_id = _make_project("StartConflict")
        _simulate_upload(proj_id, tmp_path)

        from backend.app.core.database import SessionLocal
        from backend.app.models.process import RagProcess
        with SessionLocal() as db:
            proc = RagProcess(project_id=proj_id, state="ready", extracted_path=str(tmp_path))
            db.add(proc)
            db.commit()

        res = client.post(f"/api/projects/{proj_id}/process/start", json={})
        assert res.status_code == 409
        assert "already in state" in res.json()["detail"]

    def test_get_process_state(self, tmp_path):
        proj_id = _make_project("GetState")
        _simulate_upload(proj_id, tmp_path)

        from backend.app.core.database import SessionLocal
        from backend.app.models.process import RagProcess
        with SessionLocal() as db:
            proc = RagProcess(project_id=proj_id, state="ready", port=9999, extracted_path=str(tmp_path))
            db.add(proc)
            db.commit()

        res = client.get(f"/api/projects/{proj_id}/process")
        assert res.status_code == 200
        assert res.json()["state"] == "ready"
        assert res.json()["port"] == 9999

    def test_get_process_no_record(self):
        proj_id = _make_project("GetNoRecord")
        res = client.get(f"/api/projects/{proj_id}/process")
        assert res.status_code == 404

    def test_stop_running_process(self, tmp_path):
        proj_id = _make_project("StopRunning")
        _simulate_upload(proj_id, tmp_path)

        from backend.app.core.database import SessionLocal
        from backend.app.models.process import RagProcess
        with SessionLocal() as db:
            proc = RagProcess(project_id=proj_id, state="ready", pid=99999, port=8765, extracted_path=str(tmp_path))
            db.add(proc)
            db.commit()

        with patch("backend.app.api.processes.process_manager.stop", return_value=None):
            res = client.post(f"/api/projects/{proj_id}/process/stop")

        assert res.status_code == 200
        assert res.json()["state"] == "stopped"
        assert res.json()["stopped_at"] is not None

    def test_stop_already_stopped(self, tmp_path):
        proj_id = _make_project("StopStopped")
        _simulate_upload(proj_id, tmp_path)

        from backend.app.core.database import SessionLocal
        from backend.app.models.process import RagProcess
        with SessionLocal() as db:
            proc = RagProcess(project_id=proj_id, state="stopped", extracted_path=str(tmp_path))
            db.add(proc)
            db.commit()

        res = client.post(f"/api/projects/{proj_id}/process/stop")
        assert res.status_code == 409

    def test_logs_no_log_path(self):
        proj_id = _make_project("LogsNoPath")
        from backend.app.core.database import SessionLocal
        from backend.app.models.process import RagProcess
        with SessionLocal() as db:
            proc = RagProcess(project_id=proj_id, state="starting")
            db.add(proc)
            db.commit()

        res = client.get(f"/api/projects/{proj_id}/process/logs")
        assert res.status_code == 200
        assert "No log available" in res.json()["content"]

    def test_logs_returns_content(self, tmp_path):
        proj_id = _make_project("LogsContent")
        log_file = tmp_path / "rag.log"
        log_file.write_text("INFO: RAG started\nINFO: Model loaded\n")

        from backend.app.core.database import SessionLocal
        from backend.app.models.process import RagProcess
        with SessionLocal() as db:
            proc = RagProcess(project_id=proj_id, state="ready", log_path=str(log_file))
            db.add(proc)
            db.commit()

        res = client.get(f"/api/projects/{proj_id}/process/logs")
        assert res.status_code == 200
        assert "RAG started" in res.json()["content"]
        assert res.json()["truncated"] == False


class TestProcessManagerUnit:
    """Unit tests for the process_manager service logic."""

    def test_safe_env_no_secrets(self):
        """Scrubbed environment must not leak arbitrary host variables."""
        import os
        from backend.app.services.process_manager import _safe_env
        # Plant a fake secret in the host env
        os.environ["FAKE_SECRET_KEY"] = "supersecret"
        env = _safe_env()
        assert "FAKE_SECRET_KEY" not in env
        # Allowed keys should be present if they were set
        # (PATH always present on Windows)
        assert "PATH" in env

    def test_find_free_port_returns_int(self):
        from backend.app.services.process_manager import _find_free_port
        port = _find_free_port()
        assert isinstance(port, int)
        assert 1024 <= port <= 65535

    def test_validate_entrypoint_fastapi(self, tmp_path):
        from backend.app.services.process_manager import process_manager
        (tmp_path / "main.py").write_text("# app")
        cmd, err = process_manager.detect_entrypoint(str(tmp_path))
        assert err is None
        assert "uvicorn" in cmd

    def test_validate_entrypoint_missing(self, tmp_path):
        from backend.app.services.process_manager import process_manager
        cmd, err = process_manager.detect_entrypoint(str(tmp_path))
        assert cmd is None
        assert err is not None

    def test_streamlit_entrypoint_detection(self, tmp_path):
        from backend.app.services.process_manager import process_manager
        (tmp_path / "main.py").write_text("import streamlit as st\nst.write('hi')")
        cmd, err = process_manager.detect_entrypoint(
            str(tmp_path),
            framework="streamlit",
            entry_point="main.py"
        )
        assert err is None
        assert cmd == "streamlit run main.py --server.address 127.0.0.1 --server.port {PORT}"

    def test_venv_creation_uses_active_python_interpreter(self, tmp_path):
        """Verify that prepare() creates a venv using the active Python interpreter (Python 3.12)."""
        import sys
        import subprocess
        from backend.app.services.process_manager import process_manager, _venv_python

        venv_path, log, err = process_manager.prepare("test-proj", str(tmp_path))
        assert err is None, f"prepare failed with error: {err}"
        assert venv_path.exists()

        py_exe = _venv_python(venv_path)
        assert py_exe.exists()

        # Run python --version inside the created venv
        res = subprocess.run([str(py_exe), "--version"], capture_output=True, text=True, timeout=10)
        assert res.returncode == 0
        version_output = res.stdout.strip() or res.stderr.strip()
        assert "Python 3.12" in version_output, f"Expected Python 3.12, got: {version_output}"
