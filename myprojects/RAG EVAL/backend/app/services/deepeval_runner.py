"""
Phase 4 – DeepEval Metric Runner
===================================
Evaluates a single (question, answer, contexts, reference_answer) tuple
using the installed version of DeepEval.

IMPORTANT:
- We inspect the actual installed DeepEval API.
- Each metric is independent; failure of one does not abort the rest.
- Missing data or missing API key → status="unavailable", never 0.

Metrics:
  faithfulness     requires: answer, contexts
  answer_relevancy requires: question, answer
  hallucination    requires: answer, contexts
  answer_correctness requires: answer, reference_answer
"""
from __future__ import annotations

import logging
import os
from typing import Any, Dict, List, Optional

logger = logging.getLogger("raglens.deepeval_runner")


def _ok(metric_name: str, value: float, reason: str = "") -> Dict:
    return {"metric_name": metric_name, "status": "success", "value": round(float(value), 4), "reason": reason}

def _unavail(metric_name: str, reason: str) -> Dict:
    return {"metric_name": metric_name, "status": "unavailable", "value": None, "reason": reason}

def _fail(metric_name: str, reason: str) -> Dict:
    return {"metric_name": metric_name, "status": "failed", "value": None, "reason": reason}


def _import_deepeval():
    try:
        import deepeval
        return deepeval, getattr(deepeval, "__version__", "unknown")
    except ImportError:
        return None, "deepeval is not installed"


def _check_api_key() -> Optional[str]:
    """Return None if an LLM API key is set, else return error string."""
    if os.environ.get("OPENAI_API_KEY", "").strip():
        return None
    # DeepEval also supports Azure / Anthropic but check the default
    return "OPENAI_API_KEY environment variable is not set. DeepEval requires an LLM judge."


def _should_run(name: str, requested: Optional[List[str]]) -> bool:
    if requested is None:
        return True
    return name in requested


def run_deepeval_metrics(
    question: str,
    generated_answer: str,
    retrieved_contexts: Optional[List[str]],
    reference_answer: Optional[str],
    requested_metrics: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    """
    Run DeepEval metrics on ONE test case sample.
    The generated_answer and retrieved_contexts come from the RAG call —
    which has already been made exactly once upstream.
    """
    deepeval_mod, ver_or_err = _import_deepeval()
    if deepeval_mod is None:
        reason = f"deepeval library not available: {ver_or_err}"
        all_names = ["faithfulness", "answer_relevancy", "hallucination", "answer_correctness"]
        return [_fail(n, reason) for n in all_names]

    key_error = _check_api_key()
    results: List[Dict] = []

    # ----------------------------------------------------------------
    # faithfulness
    # ----------------------------------------------------------------
    if _should_run("faithfulness", requested_metrics):
        if key_error:
            results.append(_unavail("faithfulness", key_error))
        elif not retrieved_contexts:
            results.append(_unavail("faithfulness",
                "retrieved_contexts required for DeepEval faithfulness."))
        else:
            results.append(_run_deepeval_single(
                "faithfulness", deepeval_mod,
                question=question, answer=generated_answer,
                contexts=retrieved_contexts, reference_answer=reference_answer,
            ))

    # ----------------------------------------------------------------
    # answer_relevancy
    # ----------------------------------------------------------------
    if _should_run("answer_relevancy", requested_metrics):
        if key_error:
            results.append(_unavail("answer_relevancy", key_error))
        else:
            results.append(_run_deepeval_single(
                "answer_relevancy", deepeval_mod,
                question=question, answer=generated_answer,
                contexts=retrieved_contexts, reference_answer=reference_answer,
            ))

    # ----------------------------------------------------------------
    # hallucination
    # ----------------------------------------------------------------
    if _should_run("hallucination", requested_metrics):
        if key_error:
            results.append(_unavail("hallucination", key_error))
        elif not retrieved_contexts:
            results.append(_unavail("hallucination",
                "retrieved_contexts required for hallucination detection."))
        else:
            results.append(_run_deepeval_single(
                "hallucination", deepeval_mod,
                question=question, answer=generated_answer,
                contexts=retrieved_contexts, reference_answer=reference_answer,
            ))

    # ----------------------------------------------------------------
    # answer_correctness
    # ----------------------------------------------------------------
    if _should_run("answer_correctness", requested_metrics):
        if key_error:
            results.append(_unavail("answer_correctness", key_error))
        elif not reference_answer:
            results.append(_unavail("answer_correctness",
                "reference_answer is required for answer_correctness."))
        else:
            results.append(_run_deepeval_single(
                "answer_correctness", deepeval_mod,
                question=question, answer=generated_answer,
                contexts=retrieved_contexts, reference_answer=reference_answer,
            ))

    return results


def _run_deepeval_single(
    metric_name: str,
    deepeval_mod,
    question: str,
    answer: str,
    contexts: Optional[List[str]],
    reference_answer: Optional[str],
) -> Dict[str, Any]:
    try:
        metric = _get_deepeval_metric(metric_name, deepeval_mod, contexts, reference_answer)
        if metric is None:
            return _unavail(metric_name, f"Metric '{metric_name}' not found in installed DeepEval version.")

        # Build LLMTestCase
        tc = _build_test_case(deepeval_mod, question, answer, contexts, reference_answer)

        metric.measure(tc)

        score = getattr(metric, "score", None)
        reason = getattr(metric, "reason", "")

        if score is None:
            return _unavail(metric_name, "DeepEval returned no score.")

        return _ok(metric_name, float(score), reason or "")

    except Exception as e:
        logger.exception(f"DeepEval metric '{metric_name}' failed")
        return _fail(metric_name, str(e))


def _build_test_case(deepeval_mod, question, answer, contexts, reference_answer):
    """Build a DeepEval LLMTestCase compatible with 0.20+ and 0.21+ APIs."""
    try:
        from deepeval.test_case import LLMTestCase
    except ImportError:
        # Older path
        LLMTestCase = deepeval_mod.LLMTestCase

    kwargs = {
        "input": question,
        "actual_output": answer,
    }
    if contexts:
        kwargs["retrieval_context"] = contexts
    if reference_answer:
        kwargs["expected_output"] = reference_answer

    return LLMTestCase(**kwargs)


def _get_deepeval_metric(metric_name: str, deepeval_mod, contexts, reference_answer):
    """
    Instantiate the appropriate DeepEval metric.
    Handles import path differences between DeepEval 0.20+ and 0.21+.
    """
    import_map = {
        "faithfulness": [
            ("deepeval.metrics", "FaithfulnessMetric"),
            ("deepeval.metrics.faithfulness", "FaithfulnessMetric"),
        ],
        "answer_relevancy": [
            ("deepeval.metrics", "AnswerRelevancyMetric"),
            ("deepeval.metrics.answer_relevancy", "AnswerRelevancyMetric"),
        ],
        "hallucination": [
            ("deepeval.metrics", "HallucinationMetric"),
            ("deepeval.metrics.hallucination", "HallucinationMetric"),
        ],
        "answer_correctness": [
            ("deepeval.metrics", "GEval"),
        ],
    }

    paths = import_map.get(metric_name, [])
    for module_path, class_name in paths:
        try:
            import importlib
            mod = importlib.import_module(module_path)
            cls = getattr(mod, class_name)

            if metric_name == "answer_correctness":
                # GEval requires explicit criteria
                from deepeval.test_case import LLMTestCaseParams
                return cls(
                    name="Answer Correctness",
                    evaluation_params=[
                        LLMTestCaseParams.ACTUAL_OUTPUT,
                        LLMTestCaseParams.EXPECTED_OUTPUT,
                    ],
                    criteria=(
                        "Determine whether the actual output is factually correct "
                        "and semantically equivalent to the expected output."
                    ),
                )
            else:
                return cls()
        except (ImportError, AttributeError, Exception):
            continue
    return None


def get_deepeval_version() -> str:
    _, ver = _import_deepeval()
    return ver
