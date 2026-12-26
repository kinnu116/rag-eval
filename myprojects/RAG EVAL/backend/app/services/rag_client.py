"""
Phase 4 – RAG Query Client
============================
Calls the uploaded RAG via the configured adapter.
The RAG is called EXACTLY ONCE per test case.
The returned (answer, contexts) are then re-used by both RAGAS and DeepEval.

Never imports uploaded user code.
Communicates only via HTTP (using the adapter config).
"""
from __future__ import annotations

import json
import logging
import time
from typing import Any, Dict, List, Optional, Tuple

import httpx

logger = logging.getLogger("raglens.rag_client")


def _extract_nested(data: Any, path: str) -> Any:
    """
    Extract a value from a JSON response by a dotted key path.

    Examples:
        _extract_nested({"answer": "Yes"}, "answer")  -> "Yes"
        _extract_nested({"result": {"text": "Yes"}}, "result.text")  -> "Yes"
    """
    keys = path.split(".")
    current = data
    for key in keys:
        if isinstance(current, dict):
            current = current.get(key)
        else:
            return None
    return current


class RagCallResult:
    """
    Outcome of calling the RAG for a single question.
    answer and contexts are the canonical values used by both RAGAS and DeepEval.
    """
    def __init__(
        self,
        status: str,          # "success" | "failed" | "malformed"
        answer: Optional[str] = None,
        contexts: Optional[List[str]] = None,
        latency_ms: int = 0,
        error: Optional[str] = None,
        raw_response: Optional[Dict] = None,
    ):
        self.status = status
        self.answer = answer
        self.contexts = contexts
        self.latency_ms = latency_ms
        self.error = error
        self.raw_response = raw_response


def call_rag(question: str, adapter_config: Dict[str, Any]) -> RagCallResult:
    """
    Send `question` to the RAG endpoint defined in adapter_config.

    Returns a RagCallResult with status, answer, contexts, and timing.
    This function MUST be called exactly once per test case.
    The result is reused by both RAGAS and DeepEval.

    adapter_config keys:
        adapter_type    : "http_post" | "http_get"
        endpoint        : str
        http_method     : "POST" | "GET"
        request_schema  : {"question_key": "question"}
        response_mapping: {"answer_path": "answer", "contexts_path": "contexts"}
        headers         : dict
        timeout_seconds : int
    """
    endpoint = adapter_config.get("endpoint", "")
    method = (adapter_config.get("http_method") or "POST").upper()
    request_schema = adapter_config.get("request_schema") or {"question_key": "question"}
    response_mapping = adapter_config.get("response_mapping") or {}
    headers = adapter_config.get("headers") or {}
    timeout = adapter_config.get("timeout_seconds") or 30

    question_key = request_schema.get("question_key", "question")
    answer_path = response_mapping.get("answer_path", "answer")
    contexts_path = response_mapping.get("contexts_path", "contexts")

    # Build request body / params
    payload = {question_key: question}

    start = time.monotonic()
    try:
        with httpx.Client(timeout=timeout) as client:
            if method == "POST":
                resp = client.post(endpoint, json=payload, headers=headers)
            elif method == "GET":
                resp = client.get(endpoint, params=payload, headers=headers)
            else:
                return RagCallResult(
                    status="failed", answer=None, contexts=None, latency_ms=0,
                    error=f"Unsupported HTTP method: {method}"
                )

        latency_ms = int((time.monotonic() - start) * 1000)

        if resp.status_code >= 400:
            return RagCallResult(
                status="failed", answer=None, contexts=None, latency_ms=latency_ms,
                error=f"RAG returned HTTP {resp.status_code}: {resp.text[:200]}"
            )

        try:
            data = resp.json()
        except Exception:
            return RagCallResult(
                status="malformed", answer=None, contexts=None, latency_ms=latency_ms,
                error=f"RAG response was not valid JSON: {resp.text[:200]}"
            )

        answer = _extract_nested(data, answer_path)
        contexts_raw = _extract_nested(data, contexts_path)

        if answer is None:
            return RagCallResult(
                status="malformed", answer=None, contexts=None, latency_ms=latency_ms,
                error=f"answer_path '{answer_path}' not found in RAG response: {json.dumps(data)[:300]}",
                raw_response=data,
            )

        # Contexts must be a list of strings
        contexts: Optional[List[str]] = None
        if contexts_raw is not None:
            if isinstance(contexts_raw, list):
                contexts = [str(c) for c in contexts_raw]
            elif isinstance(contexts_raw, str):
                contexts = [contexts_raw]
            else:
                logger.warning(f"contexts_path '{contexts_path}' yielded non-list: {type(contexts_raw)}")

        return RagCallResult(
            status="success",
            answer=str(answer),
            contexts=contexts,
            latency_ms=latency_ms,
            raw_response=data,
        )

    except httpx.TimeoutException:
        latency_ms = int((time.monotonic() - start) * 1000)
        return RagCallResult(
            status="failed", answer=None, contexts=None, latency_ms=latency_ms,
            error=f"RAG did not respond within {timeout}s."
        )
    except httpx.ConnectError as e:
        latency_ms = int((time.monotonic() - start) * 1000)
        return RagCallResult(
            status="failed", answer=None, contexts=None, latency_ms=latency_ms,
            error=f"Could not connect to RAG at {endpoint}: {e}"
        )
    except Exception as e:
        latency_ms = int((time.monotonic() - start) * 1000)
        logger.exception("Unexpected error calling RAG")
        return RagCallResult(
            status="failed", answer=None, contexts=None, latency_ms=latency_ms,
            error=f"Unexpected error: {e}"
        )
