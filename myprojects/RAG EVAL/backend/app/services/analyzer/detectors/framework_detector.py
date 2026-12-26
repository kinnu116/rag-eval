import ast
import re
from typing import Dict, List, Any
from backend.app.services.analyzer.context import ProjectScanContext

FRAMEWORK_SIGNATURES = {
    "fastapi": {
        "packages": ["fastapi"],
        "patterns": [r"\bFastAPI\s*\(", r"\bAPIRouter\s*\(", r"from\s+fastapi\s+import"],
    },
    "flask": {
        "packages": ["flask"],
        "patterns": [r"\bFlask\s*\(\s*__name__\s*\)", r"from\s+flask\s+import\s+Flask"],
    },
    "django": {
        "packages": ["django"],
        "patterns": [r"django\.core\.management", r"DJANGO_SETTINGS_MODULE"],
    },
    "streamlit": {
        "packages": ["streamlit"],
        "patterns": [r"\bst\.(?:title|sidebar|chat_input|write|button)\b", r"import\s+streamlit\s+as\s+st"],
    },
    "gradio": {
        "packages": ["gradio"],
        "patterns": [r"\bgr\.(?:Interface|Blocks|ChatInterface)\b", r"import\s+gradio\s+as\s+gr"],
    },
    "express": {
        "packages": ["express"],
        "patterns": [r"require\s*\(\s*['\"]express['\"]\s*\)", r"import\s+express\s+from"],
    }
}

def detect_framework(ctx: ProjectScanContext, detected_packages: List[str]) -> Dict[str, Any]:
    """
    Detect web framework (FastAPI, Flask, Django, Streamlit, Gradio, Express, unknown).
    """
    scores = {}
    evidence_by_fw = {}

    packages_set = set(p.lower() for p in detected_packages)

    for fw, sigs in FRAMEWORK_SIGNATURES.items():
        score = 0
        evidence = []

        # Check in packages
        for pkg in sigs["packages"]:
            if pkg in packages_set:
                score += 4
                evidence.append(f"Package '{pkg}' declared in dependencies")

        # Check in code patterns
        for rel_path in ctx.relative_files:
            if not (rel_path.endswith(".py") or rel_path.endswith(".js") or rel_path.endswith(".ts")):
                continue

            content = ctx.get_file_content(rel_path)
            for pat in sigs["patterns"]:
                if re.search(pat, content):
                    score += 2
                    evidence.append(f"Pattern '{pat}' found in {rel_path}")
                    break

        if score > 0:
            scores[fw] = score
            evidence_by_fw[fw] = evidence

    if not scores:
        return {
            "value": "unknown",
            "confidence": 0.0,
            "evidence": []
        }

    # Best framework
    best_fw = max(scores, key=scores.get)
    best_score = scores[best_fw]
    confidence = min(1.0, round(best_score / 6.0, 2))

    return {
        "value": best_fw,
        "confidence": confidence,
        "evidence": evidence_by_fw.get(best_fw, [])[:5]
    }
