from collections import Counter
from typing import Dict, Any
from backend.app.services.analyzer.context import ProjectScanContext

EXT_MAP = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".java": "java",
    ".go": "go",
    ".cpp": "cpp",
    ".c": "c",
    ".rb": "ruby",
    ".php": "php"
}

def detect_language(ctx: ProjectScanContext) -> Dict[str, Any]:
    """
    Detect primary programming language of the uploaded project based on file extension frequency.
    """
    counts = Counter()
    files_by_lang = {}

    for rel_path in ctx.relative_files:
        ext = "." + rel_path.split(".")[-1].lower() if "." in rel_path else ""
        if ext in EXT_MAP:
            lang = EXT_MAP[ext]
            counts[lang] += 1
            files_by_lang.setdefault(lang, []).append(rel_path)

    if not counts:
        return {
            "value": "unknown",
            "confidence": 0.0,
            "evidence": []
        }

    primary_lang, count = counts.most_common(1)[0]
    total_code_files = sum(counts.values())
    confidence = round(min(1.0, count / max(1, total_code_files)), 2)

    return {
        "value": primary_lang,
        "confidence": confidence,
        "evidence": files_by_lang.get(primary_lang, [])[:10]
    }
