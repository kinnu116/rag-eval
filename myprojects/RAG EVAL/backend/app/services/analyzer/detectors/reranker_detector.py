import re
from typing import Dict, List, Any
from backend.app.services.analyzer.context import ProjectScanContext

RERANKER_PATTERNS = [
    (r"\bCohereRerank\b|cohere\.rerank", "Cohere Rerank"),
    (r"\bFlashrankRerank\b|flashrank", "FlashRank"),
    (r"\bCrossEncoder\b", "Sentence-Transformers CrossEncoder"),
    (r"bge-reranker", "BGE Reranker"),
    (r"\bContextualCompressionRetriever\b", "Contextual Compression Retriever")
]

def detect_reranker(ctx: ProjectScanContext, detected_packages: List[str]) -> Dict[str, Any]:
    """
    Detect document reranking mechanism or model.
    """
    evidence = []
    reranker = None
    pkg_set = set(p.lower() for p in detected_packages)

    if "flashrank" in pkg_set:
        reranker = "FlashRank"
        evidence.append("flashrank in dependencies")

    if not reranker:
        for rel_path in ctx.relative_files:
            if not rel_path.endswith((".py", ".js", ".ts")):
                continue
            content = ctx.get_file_content(rel_path)
            for pat, label in RERANKER_PATTERNS:
                if re.search(pat, content):
                    reranker = label
                    evidence.append(f"Pattern '{label}' found in {rel_path}")
                    break
            if reranker:
                break

    if not reranker:
        return {
            "value": "not detected",
            "confidence": 0.0,
            "evidence": []
        }

    return {
        "value": reranker,
        "confidence": 0.85,
        "evidence": evidence[:5]
    }
