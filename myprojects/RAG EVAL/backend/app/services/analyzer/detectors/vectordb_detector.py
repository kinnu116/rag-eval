import re
from typing import Dict, List, Any
from backend.app.services.analyzer.context import ProjectScanContext

VECTOR_DATABASES = {
    "chroma": {
        "packages": ["chromadb", "chroma"],
        "patterns": [r"import\s+chromadb\b", r"\bchromadb\.Client\b", r"\bPersistentClient\b", r"\bChroma\s*\("]
    },
    "faiss": {
        "packages": ["faiss-cpu", "faiss-gpu", "faiss"],
        "patterns": [r"import\s+faiss\b", r"\bfaiss\.Index\b", r"\bFAISS\.from_documents\b", r"\bFAISS\s*\("]
    },
    "pinecone": {
        "packages": ["pinecone-client", "pinecone"],
        "patterns": [r"import\s+pinecone\b", r"\bPinecone\s*\(", r"\bpinecone\.init\b"]
    },
    "qdrant": {
        "packages": ["qdrant-client"],
        "patterns": [r"from\s+qdrant_client\b", r"\bQdrantClient\s*\(", r"\bQdrant\s*\("]
    },
    "weaviate": {
        "packages": ["weaviate-client", "weaviate"],
        "patterns": [r"import\s+weaviate\b", r"\bweaviate\.Client\s*\(", r"\bWeaviate\s*\("]
    },
    "pgvector": {
        "packages": ["pgvector"],
        "patterns": [r"from\s+pgvector\b", r"\bPGVector\s*\("]
    },
    "milvus": {
        "packages": ["pymilvus"],
        "patterns": [r"from\s+pymilvus\b", r"\bMilvus\s*\("]
    }
}

def detect_vector_db(ctx: ProjectScanContext, detected_packages: List[str]) -> Dict[str, Any]:
    """
    Detect vector database used by the project.
    """
    scores = {}
    evidence_by_db = {}
    pkg_set = set(p.lower() for p in detected_packages)

    for db_name, sigs in VECTOR_DATABASES.items():
        score = 0
        evidence = []

        # Check packages
        for pkg in sigs["packages"]:
            if pkg in pkg_set:
                score += 3
                evidence.append(f"Package '{pkg}' in dependencies")

        # Check code patterns
        for rel_path in ctx.relative_files:
            if not rel_path.endswith((".py", ".js", ".ts")):
                continue
            content = ctx.get_file_content(rel_path)
            for pat in sigs["patterns"]:
                if re.search(pat, content):
                    score += 2
                    evidence.append(f"Pattern matched in {rel_path}")
                    break

        if score > 0:
            scores[db_name] = score
            evidence_by_db[db_name] = evidence

    if not scores:
        return {
            "value": "not detected",
            "confidence": 0.0,
            "evidence": []
        }

    best_db = max(scores, key=scores.get)
    confidence = min(1.0, round(scores[best_db] / 5.0, 2))

    return {
        "value": best_db,
        "confidence": confidence,
        "evidence": evidence_by_db.get(best_db, [])[:5]
    }
