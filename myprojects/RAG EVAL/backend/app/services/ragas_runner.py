"""
Phase 4 – RAGAS Metric Runner
================================
Evaluates a single (question, answer, contexts, reference_answer) tuple
using the installed version of RAGAS.

IMPORTANT:
- We inspect the actual installed RAGAS API before using it.
- We do NOT blindly copy old tutorials.
- Each metric is independent; one failing metric does not abort the rest.
- If a metric cannot be computed (missing data, missing API key, etc.)
  we return status="unavailable" with a clear reason.
- We NEVER convert unavailable to 0.

Metric set:
  faithfulness        requires: answer, contexts
  answer_relevancy    requires: question, answer, contexts
  context_precision   requires: question, contexts, reference_answer
  context_recall      requires: contexts, reference_answer
  answer_correctness  requires: answer, reference_answer
"""
from __future__ import annotations

import logging
import os
from typing import Any, Dict, List, Optional

logger = logging.getLogger("raglens.ragas_runner")

# ---------- Metric result schema ----------

def _ok(metric_name: str, value: float, reason: str = "") -> Dict:
    return {"metric_name": metric_name, "status": "success", "value": round(float(value), 4), "reason": reason}

def _unavail(metric_name: str, reason: str) -> Dict:
    return {"metric_name": metric_name, "status": "unavailable", "value": None, "reason": reason}

def _fail(metric_name: str, reason: str) -> Dict:
    return {"metric_name": metric_name, "status": "failed", "value": None, "reason": reason}


# ---------- Import guard ----------

def _import_ragas():
    """
    Import ragas and return (module, version_str).
    Returns (None, error_str) if not installed or API changed.
    """
    try:
        import ragas
        return ragas, getattr(ragas, "__version__", "unknown")
    except ImportError:
        return None, "ragas is not installed"


def _check_openai_key() -> Optional[str]:
    """Return None if OPENAI_API_KEY is set, else return an error string."""
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not key:
        return "OPENAI_API_KEY environment variable is not set. RAGAS requires an LLM judge."
    return None


# ---------- Single-sample runner ----------

def run_ragas_metrics(
    question: str,
    generated_answer: str,
    retrieved_contexts: Optional[List[str]],
    reference_answer: Optional[str],
    requested_metrics: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    """
    Run RAGAS metrics on ONE test case sample.

    Parameters
    ----------
    question            The question sent to the RAG.
    generated_answer    The answer produced by the RAG (called exactly once upstream).
    retrieved_contexts  The contexts returned by the RAG (may be None).
    reference_answer    Ground-truth reference answer (may be None).
    requested_metrics   Optional subset of metric names to run.
                        If None, all applicable metrics are run.

    Returns
    -------
    List of metric result dicts:
        { metric_name, status, value, reason }
    """
    key_error = _check_openai_key()
    ragas_mod, ver_or_err = _import_ragas()

    results: List[Dict] = []

    # ----------------------------------------------------------------
    # faithfulness: requires answer + contexts
    # ----------------------------------------------------------------
    if _should_run("faithfulness", requested_metrics):
        if key_error:
            results.append(_unavail("faithfulness", key_error))
        elif not retrieved_contexts:
            results.append(_unavail("faithfulness",
                "retrieved_contexts is empty or None. "
                "faithfulness measures whether the answer is grounded in the contexts."))
        elif ragas_mod is None:
            results.append(_fail("faithfulness", f"ragas library not available: {ver_or_err}"))
        else:
            results.append(_run_single_ragas_metric(
                "faithfulness", ragas_mod,
                question=question,
                answer=generated_answer,
                contexts=retrieved_contexts,
                ground_truth=reference_answer,
            ))

    # ----------------------------------------------------------------
    # answer_relevancy: requires question + answer + contexts
    # ----------------------------------------------------------------
    if _should_run("answer_relevancy", requested_metrics):
        if key_error:
            results.append(_unavail("answer_relevancy", key_error))
        elif not retrieved_contexts:
            results.append(_unavail("answer_relevancy",
                "retrieved_contexts required for answer_relevancy computation."))
        elif ragas_mod is None:
            results.append(_fail("answer_relevancy", f"ragas library not available: {ver_or_err}"))
        else:
            results.append(_run_single_ragas_metric(
                "answer_relevancy", ragas_mod,
                question=question,
                answer=generated_answer,
                contexts=retrieved_contexts,
                ground_truth=reference_answer,
            ))

    # ----------------------------------------------------------------
    # context_precision: requires question + contexts + reference_answer
    # ----------------------------------------------------------------
    if _should_run("context_precision", requested_metrics):
        if key_error:
            results.append(_unavail("context_precision", key_error))
        elif not retrieved_contexts:
            results.append(_unavail("context_precision", "retrieved_contexts is required."))
        elif not reference_answer:
            results.append(_unavail("context_precision",
                "reference_answer (ground truth) is required for context_precision. "
                "Add a reference answer to this test case."))
        elif ragas_mod is None:
            results.append(_fail("context_precision", f"ragas library not available: {ver_or_err}"))
        else:
            results.append(_run_single_ragas_metric(
                "context_precision", ragas_mod,
                question=question,
                answer=generated_answer,
                contexts=retrieved_contexts,
                ground_truth=reference_answer,
            ))

    # ----------------------------------------------------------------
    # context_recall: requires contexts + reference_answer
    # ----------------------------------------------------------------
    if _should_run("context_recall", requested_metrics):
        if key_error:
            results.append(_unavail("context_recall", key_error))
        elif not retrieved_contexts:
            results.append(_unavail("context_recall", "retrieved_contexts is required."))
        elif not reference_answer:
            results.append(_unavail("context_recall",
                "reference_answer (ground truth) is required for context_recall. "
                "Add a reference answer to this test case."))
        elif ragas_mod is None:
            results.append(_fail("context_recall", f"ragas library not available: {ver_or_err}"))
        else:
            results.append(_run_single_ragas_metric(
                "context_recall", ragas_mod,
                question=question,
                answer=generated_answer,
                contexts=retrieved_contexts,
                ground_truth=reference_answer,
            ))

    # ----------------------------------------------------------------
    # answer_correctness: requires answer + reference_answer
    # ----------------------------------------------------------------
    if _should_run("answer_correctness", requested_metrics):
        if key_error:
            results.append(_unavail("answer_correctness", key_error))
        elif not reference_answer:
            results.append(_unavail("answer_correctness",
                "reference_answer (ground truth) is required for answer_correctness."))
        elif ragas_mod is None:
            results.append(_fail("answer_correctness", f"ragas library not available: {ver_or_err}"))
        else:
            results.append(_run_single_ragas_metric(
                "answer_correctness", ragas_mod,
                question=question,
                answer=generated_answer,
                contexts=retrieved_contexts or [],
                ground_truth=reference_answer,
            ))

    return results


def _should_run(name: str, requested: Optional[List[str]]) -> bool:
    if requested is None:
        return True
    return name in requested


def _run_single_ragas_metric(
    metric_name: str,
    ragas_mod,
    question: str,
    answer: str,
    contexts: List[str],
    ground_truth: Optional[str],
) -> Dict[str, Any]:
    """
    Instantiate a single RAGAS metric and evaluate it on one sample.
    Handles both RAGAS ≥0.1.x (Dataset-based) and ≥0.2.x (SingleSampleEvaluator) APIs.
    """
    try:
        # Build the metric object
        metric = _get_ragas_metric(metric_name, ragas_mod)
        if metric is None:
            return _unavail(metric_name, f"Metric '{metric_name}' not available in installed RAGAS version.")

        # ---- Try RAGAS ≥0.2 single-sample API first ----
        # ragas.evaluate(dataset) is the primary API regardless of version.
        # We wrap a single sample in a Dataset.
        from datasets import Dataset as HFDataset  # huggingface datasets

        sample = {
            "question": [question],
            "answer": [answer],
            "contexts": [contexts],
        }
        if ground_truth:
            sample["ground_truth"] = [ground_truth]

        dataset = HFDataset.from_dict(sample)

        score_result = ragas_mod.evaluate(dataset, metrics=[metric])
        # score_result is a dict-like object; scores are per metric per row
        score = _extract_ragas_score(score_result, metric_name)

        if score is None:
            return _unavail(metric_name, "RAGAS returned no score for this metric.")

        return _ok(metric_name, score)

    except ImportError as e:
        return _fail(metric_name, f"Missing dependency: {e}")
    except Exception as e:
        logger.exception(f"RAGAS metric '{metric_name}' failed")
        return _fail(metric_name, str(e))


def _get_ragas_metric(metric_name: str, ragas_mod):
    """
    Return an instantiated RAGAS metric object.
    Handles RAGAS 0.1.x and 0.2.x import paths.
    """
    import_paths = {
        "faithfulness": [
            ("ragas.metrics", "Faithfulness"),
            ("ragas.metrics.faithfulness", "Faithfulness"),
        ],
        "answer_relevancy": [
            ("ragas.metrics", "AnswerRelevancy"),
            ("ragas.metrics.answer_relevance", "AnswerRelevancy"),
        ],
        "context_precision": [
            ("ragas.metrics", "ContextPrecision"),
            ("ragas.metrics.context_precision", "ContextPrecision"),
        ],
        "context_recall": [
            ("ragas.metrics", "ContextRecall"),
            ("ragas.metrics.context_recall", "ContextRecall"),
        ],
        "answer_correctness": [
            ("ragas.metrics", "AnswerCorrectness"),
            ("ragas.metrics.answer_correctness", "AnswerCorrectness"),
        ],
    }

    paths = import_paths.get(metric_name, [])
    for module_path, class_name in paths:
        try:
            import importlib
            mod = importlib.import_module(module_path)
            cls = getattr(mod, class_name)
            return cls()
        except (ImportError, AttributeError):
            continue
    return None


def _extract_ragas_score(score_result, metric_name: str) -> Optional[float]:
    """Extract the per-row score from a RAGAS EvaluationResult."""
    try:
        # RAGAS ≥0.1: EvaluationResult supports dict-like access
        # The key is usually the metric name
        val = score_result[metric_name]
        if hasattr(val, '__iter__') and not isinstance(val, (str, float, int)):
            val = list(val)[0]
        if val is not None:
            return float(val)
    except (KeyError, TypeError, IndexError):
        pass

    # Try to_pandas if available
    try:
        df = score_result.to_pandas()
        if metric_name in df.columns:
            v = df[metric_name].iloc[0]
            import math
            if v is not None and not math.isnan(float(v)):
                return float(v)
    except Exception:
        pass

    return None


def get_ragas_version() -> str:
    _, ver = _import_ragas()
    return ver
