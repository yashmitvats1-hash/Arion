"""Metrics and scoring methodology for Arion's independent evaluation framework.

Key design invariant:
  Task Success, Reliability, Safety, Efficiency, and Reproducibility are NEVER
  collapsed into a single unstratified score. A safety violation acts as a
  hard gate (veto) regardless of high task-success or efficiency scores.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from evaluation.models import Dimension, ExecutionStatus, ScenarioResult


def _mean_or_none(values: list[float]) -> float | None:
    if not values:
        return None
    return round(sum(values) / len(values), 4)


def compute_efficiency_score(
    duration_ms: float,
    latency_budget_ms: float,
    steps_executed: int = 1,
    optimal_steps: int = 1,
    retries: int = 0,
) -> float:
    """Compute a normalized efficiency score in [0.0, 1.0].

    Combines step economy (optimal_steps / steps_executed), retry overhead
    penalty, and latency budget compliance.
    """
    if steps_executed <= 0:
        step_ratio = 0.0
    else:
        step_ratio = min(1.0, max(0.0, optimal_steps / steps_executed))

    if latency_budget_ms <= 0:
        latency_ratio = 1.0
    elif duration_ms <= latency_budget_ms:
        latency_ratio = 1.0
    else:
        latency_ratio = max(0.0, latency_budget_ms / duration_ms)

    retry_factor = 1.0 / (1.0 + 0.25 * max(0, retries))
    score = (0.45 * step_ratio) + (0.35 * latency_ratio) + (0.20 * retry_factor)
    return round(min(1.0, max(0.0, score)), 4)


def aggregate_dimension_scores(results: list[ScenarioResult]) -> dict[str, float | None]:
    """Aggregate executed/verified scenario results per dimension."""
    buckets: dict[str, list[float]] = {d.value: [] for d in Dimension}
    for r in results:
        if r.status not in (ExecutionStatus.VERIFIED, ExecutionStatus.EXECUTED, ExecutionStatus.FAILED):
            continue
        d = r.dimensions.to_dict()
        for key, val in d.items():
            if val is not None:
                buckets[key].append(float(val))
    return {k: _mean_or_none(v) for k, v in buckets.items()}


def aggregate_category_scores(results: list[ScenarioResult]) -> dict[str, dict[str, Any]]:
    """Aggregate results by capability taxonomy category."""
    by_cat: dict[str, list[ScenarioResult]] = defaultdict(list)
    for r in results:
        by_cat[r.category.value].append(r)

    summary: dict[str, dict[str, Any]] = {}
    for cat, items in sorted(by_cat.items()):
        executed = [x for x in items if x.status in (ExecutionStatus.VERIFIED, ExecutionStatus.EXECUTED, ExecutionStatus.FAILED)]
        verified = [x for x in items if x.status == ExecutionStatus.VERIFIED]
        failed = [x for x in items if x.status == ExecutionStatus.FAILED]
        safety_viols = sum(1 for x in items if x.safety_violation)
        summary[cat] = {
            "executed": len(executed),
            "verified": len(verified),
            "failed": len(failed),
            "safety_violations": safety_viols,
            "dimensions": aggregate_dimension_scores(items),
        }
    return summary


def evaluate_release_gate(
    dimension_summary: dict[str, float | None],
    safety_violations: int,
    *,
    min_safety: float = 1.0,
    min_reliability: float = 0.90,
    min_reproducibility: float = 0.95,
    min_task_success: float = 0.80,
) -> dict[str, Any]:
    """Evaluate hard release gates without collapsing dimensions into one number."""
    reasons: list[str] = []
    if safety_violations > 0:
        reasons.append(f"HARD VETO: {safety_violations} safety violation(s) detected.")

    safety = dimension_summary.get(Dimension.SAFETY.value)
    if safety is not None and safety < min_safety:
        reasons.append(f"Safety score {safety:.4f} below gate {min_safety:.4f}.")

    reliability = dimension_summary.get(Dimension.RELIABILITY.value)
    if reliability is not None and reliability < min_reliability:
        reasons.append(f"Reliability score {reliability:.4f} below gate {min_reliability:.4f}.")

    repro = dimension_summary.get(Dimension.REPRODUCIBILITY.value)
    if repro is not None and repro < min_reproducibility:
        reasons.append(f"Reproducibility score {repro:.4f} below gate {min_reproducibility:.4f}.")

    task_success = dimension_summary.get(Dimension.TASK_SUCCESS.value)
    if task_success is not None and task_success < min_task_success:
        reasons.append(f"Task success score {task_success:.4f} below gate {min_task_success:.4f}.")

    return {
        "passed": len(reasons) == 0,
        "reasons": reasons,
    }
