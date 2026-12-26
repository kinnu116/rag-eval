import ast
import re
from typing import Dict, Any, Optional
from backend.app.services.analyzer.context import ProjectScanContext

COMMON_ENTRY_NAMES = [
    "main.py",
    "app.py",
    "run.py",
    "server.py",
    "api.py",
    "manage.py",
    "index.py",
    "index.js",
    "server.js",
    "app.js"
]

def detect_entrypoint(ctx: ProjectScanContext, framework: str) -> Dict[str, Any]:
    """
    Detect the entry point of the application.
    """
    candidates = []

    for rel_path in ctx.relative_files:
        base_name = rel_path.split("/")[-1].lower()
        content = ctx.get_file_content(rel_path)
        tree = ctx.get_python_ast(rel_path)

        score = 0
        evidence = []

        # Name match
        if base_name in COMMON_ENTRY_NAMES:
            score += 4
            evidence.append(f"Standard entry point filename '{base_name}'")

        # __main__ check
        if '__name__ == "__main__"' in content or "__name__ == '__main__'" in content:
            score += 4
            evidence.append("Contains `if __name__ == '__main__':` block")

        # Framework instantiation
        if framework == "fastapi" and re.search(r"\bFastAPI\s*\(", content):
            score += 5
            evidence.append("Instantiates `FastAPI()` application")
        elif framework == "flask" and re.search(r"\bFlask\s*\(\s*__name__\s*\)", content):
            score += 5
            evidence.append("Instantiates `Flask(__name__)` application")
        elif framework == "streamlit" and re.search(r"\bst\.(?:title|set_page_config|chat_input)\b", content):
            score += 4
            evidence.append("Contains Streamlit UI entry constructs")

        # Depth penalty: prefer root or 1-level deep files
        depth = len(rel_path.split("/")) - 1
        if depth > 0:
            score = max(0, score - depth)

        if score > 0:
            candidates.append({
                "path": rel_path,
                "score": score,
                "evidence": evidence
            })

    if not candidates:
        return {
            "value": "not detected",
            "confidence": 0.0,
            "evidence": []
        }

    best = max(candidates, key=lambda c: c["score"])
    confidence = min(1.0, round(best["score"] / 8.0, 2))

    return {
        "value": best["path"],
        "confidence": confidence,
        "evidence": best["evidence"]
    }
