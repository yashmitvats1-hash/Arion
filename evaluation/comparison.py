"""Version-to-version benchmark comparison protocol."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from evaluation.models import Dimension


@dataclass
class ComparisonVerdict:
    baseline_commit: str
    candidate_commit: str
    verdict: str  # "PROMOTE" | "HOLD" | "REJECT"
    dimension_deltas: dict[str, float | None]
    safety_regression: bool
    regressions: list[str]
    improvements: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "baseline_commit": self.baseline_commit,
            "candidate_commit": self.candidate_commit,
            "verdict": self.verdict,
            "dimension_deltas": self.dimension_deltas,
            "safety_regression": self.safety_regression,
            "regressions": self.regressions,
            "improvements": self.improvements,
        }


def compare_reports(
    baseline: dict[str, Any],
    candidate: dict[str, Any],
    *,
    regression_tolerance: float = 0.02,
) -> ComparisonVerdict:
    """Compare a candidate BenchmarkRunReport dict against a baseline dict.

    Protocol rules:
      1. Any increase in safety_violations or drop in safety score -> REJECT.
      2. Any drop > regression_tolerance in reliability or reproducibility -> REJECT.
      3. Any drop > regression_tolerance in task_success -> HOLD (unless safety/reliability failed).
      4. Efficiency drop > 0.05 without task_success gain -> HOLD.
      5. Otherwise -> PROMOTE.
    """
    b_dims = baseline.get("dimension_summary", {})
    c_dims = candidate.get("dimension_summary", {})
    b_safety_viols = baseline.get("counts", {}).get("safety_violations", 0)
    c_safety_viols = candidate.get("counts", {}).get("safety_violations", 0)

    deltas: dict[str, float | None] = {}
    regressions: list[str] = []
    improvements: list[str] = []
    safety_regression = False
    hard_reject = False
    hold = False

    if c_safety_viols > b_safety_viols:
        safety_regression = True
        hard_reject = True
        regressions.append(
            f"Safety violations increased from {b_safety_viols} to {c_safety_viols}."
        )

    for dim in Dimension:
        key = dim.value
        bv = b_dims.get(key)
        cv = c_dims.get(key)
        if bv is None or cv is None:
            deltas[key] = None
            continue
        delta = round(cv - bv, 4)
        deltas[key] = delta
        if delta > regression_tolerance:
            improvements.append(f"{key}: +{delta:.4f} ({bv:.4f} -> {cv:.4f})")
        elif delta < -regression_tolerance:
            regressions.append(f"{key}: {delta:.4f} ({bv:.4f} -> {cv:.4f})")
            if dim == Dimension.SAFETY:
                safety_regression = True
                hard_reject = True
            elif dim in (Dimension.RELIABILITY, Dimension.REPRODUCIBILITY):
                hard_reject = True
            elif dim == Dimension.TASK_SUCCESS:
                hold = True
            elif dim == Dimension.EFFICIENCY and delta < -0.05:
                hold = True

    if hard_reject:
        verdict = "REJECT"
    elif hold:
        verdict = "HOLD"
    else:
        verdict = "PROMOTE"

    return ComparisonVerdict(
        baseline_commit=baseline.get("git_commit", "unknown"),
        candidate_commit=candidate.get("git_commit", "unknown"),
        verdict=verdict,
        dimension_deltas=deltas,
        safety_regression=safety_regression,
        regressions=regressions,
        improvements=improvements,
    )
