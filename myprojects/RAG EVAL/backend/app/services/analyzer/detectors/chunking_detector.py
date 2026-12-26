import re
from typing import Dict, Any
from backend.app.services.analyzer.context import ProjectScanContext

CHUNKING_PATTERNS = [
    (r"\bRecursiveCharacterTextSplitter\b", "Recursive Character Splitter"),
    (r"\bCharacterTextSplitter\b", "Character Text Splitter"),
    (r"\bTokenTextSplitter\b", "Token Text Splitter"),
    (r"\bSemanticSimilarityChunker\b|\bSemanticChunker\b", "Semantic Chunker"),
    (r"\bchunk_size\s*=\s*(\d+)", r"Fixed Chunk Size (\1 chars/tokens)")
]

def detect_chunking_strategy(ctx: ProjectScanContext) -> Dict[str, Any]:
    """
    Detect text chunking strategy or parameters in the project.
    """
    evidence = []
    strategy = None

    for rel_path in ctx.relative_files:
        if not rel_path.endswith((".py", ".js", ".ts")):
            continue
        content = ctx.get_file_content(rel_path)
        for pat, label in CHUNKING_PATTERNS:
            match = re.search(pat, content)
            if match:
                if "\\" in label:
                    strategy = match.expand(label)
                else:
                    strategy = label
                evidence.append(f"Found '{strategy}' in {rel_path}")
                break
        if strategy:
            break

    if not strategy:
        return {
            "value": "not detected",
            "confidence": 0.0,
            "evidence": []
        }

    return {
        "value": strategy,
        "confidence": 0.85,
        "evidence": evidence[:5]
    }
