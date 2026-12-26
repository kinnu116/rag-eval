import re
from typing import Dict, List, Any
from backend.app.services.analyzer.context import ProjectScanContext

LLM_PROVIDERS = {
    "openai": {
        "packages": ["openai", "langchain-openai"],
        "patterns": [
            r"import\s+openai\b",
            r"from\s+openai\s+import",
            r"\bOpenAI\s*\(",
            r"\bChatOpenAI\s*\(",
            r"['\"]gpt-4['\"]|['\"]gpt-3\.5['\"]|['\"]gpt-4o['\"]"
        ]
    },
    "anthropic": {
        "packages": ["anthropic", "langchain-anthropic"],
        "patterns": [
            r"import\s+anthropic\b",
            r"from\s+anthropic\s+import",
            r"\bAnthropic\s*\(",
            r"\bChatAnthropic\s*\(",
            r"['\"]claude-3['\"]|['\"]claude-2['\"]"
        ]
    },
    "gemini": {
        "packages": ["google-generativeai", "google-genai", "langchain-google-genai"],
        "patterns": [
            r"google\.generativeai\b",
            r"genai\.configure\b",
            r"genai\.GenerativeModel\b",
            r"['\"]gemini-1\.5['\"]|['\"]gemini-pro['\"]|['\"]gemini-flash['\"]"
        ]
    },
    "groq": {
        "packages": ["groq", "langchain-groq"],
        "patterns": [
            r"import\s+groq\b",
            r"from\s+groq\s+import",
            r"\bGroq\s*\(",
            r"\bChatGroq\s*\("
        ]
    },
    "ollama": {
        "packages": ["ollama", "langchain-community"],
        "patterns": [
            r"import\s+ollama\b",
            r"\bOllama\s*\(",
            r"\bChatOllama\s*\("
        ]
    },
    "mistral": {
        "packages": ["mistralai"],
        "patterns": [
            r"import\s+mistralai\b",
            r"\bMistralClient\s*\(",
            r"\bChatMistralAI\s*\("
        ]
    },
    "cohere": {
        "packages": ["cohere"],
        "patterns": [
            r"import\s+cohere\b",
            r"cohere\.Client\s*\("
        ]
    }
}

def detect_llm_provider(ctx: ProjectScanContext, detected_packages: List[str]) -> Dict[str, Any]:
    """
    Detect LLM provider used by the project.
    """
    scores = {}
    evidence_by_prov = {}
    pkg_set = set(p.lower() for p in detected_packages)

    for prov, sigs in LLM_PROVIDERS.items():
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
            scores[prov] = score
            evidence_by_prov[prov] = evidence

    if not scores:
        return {
            "value": "not detected",
            "confidence": 0.0,
            "evidence": []
        }

    best_prov = max(scores, key=scores.get)
    confidence = min(1.0, round(scores[best_prov] / 5.0, 2))

    return {
        "value": best_prov,
        "confidence": confidence,
        "evidence": evidence_by_prov.get(best_prov, [])[:5]
    }
