from pathlib import Path
from typing import Dict, Any, List

from backend.app.services.analyzer.context import ProjectScanContext
from backend.app.services.analyzer.detectors.language_detector import detect_language
from backend.app.services.analyzer.detectors.dependency_detector import detect_dependencies
from backend.app.services.analyzer.detectors.framework_detector import detect_framework
from backend.app.services.analyzer.detectors.entrypoint_detector import detect_entrypoint
from backend.app.services.analyzer.detectors.llm_detector import detect_llm_provider
from backend.app.services.analyzer.detectors.embedding_detector import detect_embedding_model
from backend.app.services.analyzer.detectors.vectordb_detector import detect_vector_db
from backend.app.services.analyzer.detectors.chunking_detector import detect_chunking_strategy
from backend.app.services.analyzer.detectors.reranker_detector import detect_reranker
from backend.app.services.analyzer.detectors.routes_detector import detect_routes
from backend.app.services.analyzer.detectors.env_detector import detect_env_vars

class StaticProjectAnalyzer:
    """
    Purely static analyzer for uploaded RAG projects.
    Extracts architecture, framework, entrypoint, models, database, and dependencies
    without running user code.
    """

    def analyze_project(self, project_dir: Path) -> Dict[str, Any]:
        ctx = ProjectScanContext(project_dir)

        # 1. Detect language
        language = detect_language(ctx)

        # 2. Detect dependencies
        deps = detect_dependencies(ctx)
        packages = deps.get("packages", [])

        # 3. Detect framework
        framework = detect_framework(ctx, packages)

        # 4. Detect entry point
        entrypoint = detect_entrypoint(ctx, framework["value"])

        # 5. Detect LLM, Embeddings, Vector DB
        llm = detect_llm_provider(ctx, packages)
        embedding = detect_embedding_model(ctx, packages)
        vectordb = detect_vector_db(ctx, packages)

        # 6. Detect Chunking & Reranker
        chunking = detect_chunking_strategy(ctx)
        reranker = detect_reranker(ctx, packages)

        # 7. Detect Routes & Env vars
        routes = detect_routes(ctx)
        env_vars = detect_env_vars(ctx)

        # 8. Warnings and Diagnostics
        warnings: List[str] = []
        if language["value"] == "unknown":
            warnings.append("Could not identify primary programming language.")
        if not deps.get("dependency_files"):
            warnings.append("No dependency manifest (requirements.txt, package.json) found.")
        if framework["value"] == "unknown":
            warnings.append("Web/application framework could not be recognized.")
        if entrypoint["value"] == "not detected":
            warnings.append("No standard application entry point could be detected.")
        if llm["value"] == "not detected":
            warnings.append("LLM provider was not detected.")
        if vectordb["value"] == "not detected":
            warnings.append("Vector database was not detected.")
        if env_vars:
            warnings.append(f"Project references {len(env_vars)} environment variable(s) that must be configured.")

        # 9. Compute Compatibility: supported | needs_config | unsupported
        if language["value"] == "unknown" or len(ctx.relative_files) == 0:
            compatibility = "unsupported"
        elif framework["value"] in ["fastapi", "flask", "streamlit"] and entrypoint["value"] != "not detected":
            compatibility = "supported"
        else:
            compatibility = "needs_config"

        report_json = {
            "compatibility": compatibility,
            "language": language,
            "framework": framework,
            "entry_point": entrypoint,
            "llm_provider": llm,
            "embedding_model": embedding,
            "vector_db": vectordb,
            "chunking_strategy": chunking,
            "reranker": reranker,
            "routes": routes,
            "env_vars": env_vars,
            "dependencies": packages,
            "dependency_files": deps.get("dependency_files", []),
            "files_inspected": len(ctx.relative_files),
            "warnings": warnings
        }

        return {
            "compatibility": compatibility,
            "language": language["value"],
            "framework": framework["value"],
            "entry_point": entrypoint["value"] if entrypoint["value"] != "not detected" else None,
            "llm_provider": llm["value"],
            "embedding_model": embedding["value"],
            "vector_db": vectordb["value"],
            "chunking_strategy": chunking["value"],
            "reranker": reranker["value"],
            "report_json": report_json
        }

static_analyzer = StaticProjectAnalyzer()
