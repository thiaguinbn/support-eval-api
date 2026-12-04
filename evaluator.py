"""Avaliação lexical determinística, isolada da camada HTTP."""

import math
import re
import unicodedata

from schemas import Batch, BatchResult, BatchSummary, EvaluationCase, EvaluationResult


def normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return " ".join(
        "".join(c for c in decomposed if not unicodedata.combining(c)).split()
    )


def contains(text: str, term: str) -> bool:
    # Bordas impedem que "ação" corresponda à palavra "promoção".
    pattern = rf"(?<!\w){re.escape(normalize(term))}(?!\w)"
    return re.search(pattern, text) is not None


def evaluate(case: EvaluationCase) -> EvaluationResult:
    text = normalize(case.response)
    policy = case.policy
    missing = [t for t in policy.required_terms if not contains(text, t)]
    forbidden = [t for t in policy.forbidden_terms if contains(text, t)]
    handoff = any(contains(text, t) for t in policy.handoff_terms)
    checks = {}
    if policy.required_terms:
        checks["required_terms"] = not missing
    if policy.forbidden_terms:
        checks["forbidden_terms"] = not forbidden
    if policy.require_handoff:
        checks["handoff"] = handoff

    cost = None
    if case.usage is not None:
        usage = case.usage
        cost = round(
            (usage.input_tokens * usage.input_usd_per_million
             + usage.output_tokens * usage.output_usd_per_million) / 1_000_000,
            10,
        )
    return EvaluationResult(
        case_id=case.case_id,
        passed=all(checks.values()),
        score=round(sum(checks.values()) / len(checks), 4),
        missing_terms=missing,
        forbidden_matches=forbidden,
        handoff_detected=handoff,
        checks=checks,
        latency_ms=case.latency_ms,
        estimated_cost_usd=cost,
    )


def percentile(values: list[float], fraction: float) -> float | None:
    """Interpolação linear na posição (n - 1) * fraction."""
    if not values:
        return None
    ordered = sorted(values)
    index = (len(ordered) - 1) * fraction
    lower, upper = math.floor(index), math.ceil(index)
    return round(ordered[lower] + (ordered[upper] - ordered[lower]) * (index - lower), 4)


def evaluate_batch(batch: Batch) -> BatchResult:
    results = [evaluate(case) for case in batch.cases]
    latencies = [r.latency_ms for r in results if r.latency_ms is not None]
    costs = [r.estimated_cost_usd for r in results if r.estimated_cost_usd is not None]
    passed = sum(r.passed for r in results)
    total = len(results)
    return BatchResult(
        results=results,
        summary=BatchSummary(
            total=total,
            passed=passed,
            failed=total - passed,
            pass_rate=round(passed / total, 4),
            average_score=round(sum(r.score for r in results) / total, 4),
            latency_samples=len(latencies),
            latency_p50_ms=percentile(latencies, 0.50),
            latency_p95_ms=percentile(latencies, 0.95),
            cost_samples=len(costs),
            known_total_cost_usd=round(sum(costs), 10) if costs else None,
        ),
    )
