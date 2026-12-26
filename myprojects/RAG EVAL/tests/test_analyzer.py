from pathlib import Path
import pytest
from backend.app.services.analyzer.static_analyzer import static_analyzer

FIXTURES_DIR = Path(__file__).parent / "fixtures"

def test_analyze_fastapi_chroma():
    target = FIXTURES_DIR / "fastapi_chroma"
    res = static_analyzer.analyze_project(target)
    
    assert res["language"] == "python"
    assert res["framework"] == "fastapi"
    assert res["entry_point"] == "main.py"
    assert res["vector_db"] == "chroma"
    assert res["llm_provider"] == "openai"
    assert res["compatibility"] == "supported"
    
    report = res["report_json"]
    routes = report["routes"]
    route_paths = [r["path"] for r in routes]
    assert "/query" in route_paths
    
    env_vars = report["env_vars"]
    assert "OPENAI_API_KEY" in env_vars

def test_analyze_flask_faiss():
    target = FIXTURES_DIR / "flask_faiss"
    res = static_analyzer.analyze_project(target)
    
    assert res["language"] == "python"
    assert res["framework"] == "flask"
    assert res["entry_point"] == "app.py"
    assert res["vector_db"] == "faiss"
    assert "all-MiniLM-L6-v2" in res["embedding_model"]
    assert res["llm_provider"] == "anthropic"
    assert res["compatibility"] == "supported"
    
    report = res["report_json"]
    routes = report["routes"]
    route_paths = [r["path"] for r in routes]
    assert "/ask" in route_paths
    
    env_vars = report["env_vars"]
    assert "ANTHROPIC_API_KEY" in env_vars

def test_analyze_unrecognizable_project():
    target = FIXTURES_DIR / "unrecognizable"
    res = static_analyzer.analyze_project(target)
    
    assert res["framework"] == "unknown"
    assert res["entry_point"] is None
    assert res["vector_db"] == "not detected"
    assert res["llm_provider"] == "not detected"
    assert res["compatibility"] in ["needs_config", "unsupported"]
    
    report = res["report_json"]
    assert len(report["warnings"]) > 0
    # Must explicitly state clear reasons
    warning_text = " ".join(report["warnings"])
    assert "framework" in warning_text.lower() or "entry point" in warning_text.lower()
