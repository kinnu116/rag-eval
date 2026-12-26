import re
from typing import Dict, List, Any
from backend.app.services.analyzer.context import ProjectScanContext

EMBEDDING_MODELS = [
    (r"['\"]text-embedding-3-small['\"]", "text-embedding-3-small"),
    (r"['\"]text-embedding-3-large['\"]", "text-embedding-3-large"),
    (r"['\"]text-embedding-ada-002['\"]", "text-embedding-ada-002"),
    (r"['\"]models/embedding-001['\"]", "models/embedding-001"),
    (r"['\"]text-embedding-004['\"]", "text-embedding-004"),
    (r"['\"]all-MiniLM-L6-v2['\"]", "all-MiniLM-L6-v2"),
    (r"['\"]BAAI/bge-[a-zA-Z0-9\-_]+['\"]", "BAAI/bge"),
    (r"\bOpenAIEmbeddings\s*\(", "OpenAI Embeddings"),
    (r"\bGoogleGenerativeAIEmbeddings\s*\(", "Google Generative AI Embeddings"),
    (r"\bHuggingFaceEmbeddings\s*\(", "HuggingFace Embeddings"),
    (r"\bSentenceTransformer\s*\(\s*['\"]([^'\"]+)['\"]", r"\1"),
    (r"sentence-transformers", "SentenceTransformers")
]

def detect_embedding_model(ctx: ProjectScanContext, detected_packages: List[str]) -> Dict[str, Any]:
    """
    Detect embedding model or family used by the project.
    """
    evidence = []
    detected_name = None

    for rel_path in ctx.relative_files:
        if not rel_path.endswith((".py", ".js", ".ts", ".env", ".txt")):
            continue
        content = ctx.get_file_content(rel_path)
        for pattern, label in EMBEDDING_MODELS:
            match = re.search(pattern, content)
            if match:
                if "\\" in label:
                    # captured group
                    detected_name = match.expand(label)
                else:
                    detected_name = label
                evidence.append(f"Matched '{detected_name}' in {rel_path}")
                break
        if detected_name:
            break

    if not detected_name:
        # Check packages
        pkg_set = set(p.lower() for p in detected_packages)
        if "sentence-transformers" in pkg_set:
            detected_name = "sentence-transformers"
            evidence.append("sentence-transformers in dependencies")

    if not detected_name:
        return {
            "value": "not detected",
            "confidence": 0.0,
            "evidence": []
        }

    return {
        "value": detected_name,
        "confidence": 0.85 if len(evidence) > 0 else 0.5,
        "evidence": evidence[:5]
    }
