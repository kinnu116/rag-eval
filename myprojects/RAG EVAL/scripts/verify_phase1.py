import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import json
from fastapi.testclient import TestClient
from backend.app.main import app

def main():
    client = TestClient(app)
    print("Testing Phase 1 End-to-End API Workflows...\n")

    # 1. Healthcheck
    health = client.get("/api/health").json()
    print(f"1. Health Check: {health}")
    assert health["status"] == "healthy"

    fixtures = [
        ("FastAPI Chroma RAG", "sample_data/fastapi_chroma_rag.zip", "supported"),
        ("Flask FAISS RAG", "sample_data/flask_faiss_rag.zip", "supported"),
        ("Unrecognizable Project", "sample_data/unrecognizable_project.zip", "needs_config")
    ]

    for name, zip_path, expected_compat in fixtures:
        print(f"\n--- Testing Project: '{name}' ---")
        # Create project
        create_res = client.post("/api/projects", json={
            "name": name,
            "description": f"Automated test upload of {Path(zip_path).name}"
        })
        assert create_res.status_code == 201
        proj = create_res.json()
        proj_id = proj["id"]
        print(f"Created Project ID: {proj_id}")

        # Upload archive
        with open(zip_path, "rb") as f:
            up_res = client.post(
                f"/api/projects/{proj_id}/upload",
                files={"file": (Path(zip_path).name, f, "application/zip")}
            )
        assert up_res.status_code == 200
        up_data = up_res.json()
        analysis = up_data["analysis"]
        print(f"Upload Status: {up_data['status']}")
        print(f"Detected Framework: {analysis['framework']}")
        print(f"Detected LLM: {analysis['llm_provider']}")
        print(f"Detected Vector DB: {analysis['vector_db']}")
        print(f"Detected Embedding: {analysis['embedding_model']}")
        print(f"Detected Entrypoint: {analysis['entry_point']}")
        print(f"Compatibility: {analysis['compatibility']} (Expected: {expected_compat})")
        print(f"Warnings: {analysis['report_json']['warnings']}")

    # List all projects
    all_projects = client.get("/api/projects").json()
    print(f"\nTotal active projects in database: {len(all_projects)}")
    print("\n[SUCCESS] Phase 1 Verification Completed Successfully!")

if __name__ == "__main__":
    main()
