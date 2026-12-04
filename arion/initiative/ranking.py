"""Deterministic task-ranking model (ADR-064 §5, Agent 6).

Score = wU*Usefulness + wUr*Urgency + wC*Confidence
        - wR*Risk - wCost*Cost + AgingBonus - RepetitionPenalty

All inputs are 0..1. The model is pure and deterministic: the same
candidate + context always yields the same score and breakdown, so
ranking is testable offline with no model. Hard gates (dedup, budget,
autonomy ceiling, authorization pre-check) run BEFORE scoring in the
backlog/policy layers; this module only orders what survives the gates.

Weights are per-autonomy-level defaults and can be overridden by the
operator. They are POLICY, never authorization: a high score never
grants permission to execute.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from arion.initiative.models import AutonomyLevel, InitiativeCandidate

# Default weights per autonomy level (sum of positive weights = 1.0).
# Higher autonomy levels weight urgency slightly more (time-sensitive
# work matters more when the system acts without a human watching).
DEFAULT_WEIGHTS: dict[AutonomyLevel, dict[str, float]] = {
    AutonomyLevel.L0_SUPERVISED: {
        "usefulness": 0.40, "urgency": 0.30, "confidence": 0.30,
        "risk": 0.15, "cost": 0.10},
    AutonomyLevel.L1_READ_ONLY: {
        "usefulness": 0.40, "urgency": 0.30, "confidence": 0.30,
        "risk": 0.15, "cost": 0.10},
    AutonomyLevel.L2_ASSISTED: {
        "usefulness": 0.35, "urgency": 0.35, "confidence": 0.30,
        "risk": 0.15, "cost": 0.10},
    AutonomyLevel.L3_BOUNDED: {
        "usefulness": 0.35, "urgency": 0.35, "confidence": 0.30,
        "risk": 0.15, "cost": 0.10},
    AutonomyLevel.L4_RESERVED: {
        "usefulness": 0.35, "urgency": 0.35, "confidence": 0.30,
        "risk": 0.15, "cost": 0.10},
}

# Aging: a queued candidate gains +0.01 per hour waited, capped at +0.10,
# so old work cannot starve forever behind newer high-urgency work.
AGING_PER_HOUR = 0.01
AGING_CAP = 0.10

# Repetition: each prior failed attempt on the same fingerprint costs
# -0.05, capped at -0.25. Prevents pointless retry loops (ADR-064 §7).
REPETITION_PER_ATTEMPT = 0.05
REPETITION_CAP = 0.25

# Minimum score for promotion. Below this, a candidate is dropped as
# not worthwhile (fail closed: doing nothing is always an option).
MIN_PROMOTION_SCORE = 0.10


@dataclass
class RankingResult:
    candidate_id: str
    score: float
    breakdown: dict[str, Any] = field(default_factory=dict)
    promotable: bool = False
    reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "candidate_id": self.candidate_id,
            "score": round(self.score, 4),
            "breakdown": self.breakdown,
            "promotable": self.promotable,
            "reason": self.reason[:300],
        }


class TaskRankingModel:
    """Deterministic, explainable ranking (no model, no randomness)."""

    def __init__(self, weights: dict[str, float] | None = None,
                 level: AutonomyLevel = AutonomyLevel.L1_READ_ONLY):
        self.level = level
        base = dict(DEFAULT_WEIGHTS[level])
        if weights:
            base.update(weights)
        # Validate: positive weights must sum to 1.0 (within tolerance).
        positive = base["usefulness"] + base["urgency"] + base["confidence"]
        if abs(positive - 1.0) > 1e-6:
            raise ValueError(
                f"ranking positive weights must sum to 1.0 (got {positive})")
        for name, value in base.items():
            if not (0.0 <= float(value) <= 1.0):
                raise ValueError(f"ranking weight {name!r} must be within [0,1]")
        self.weights = base

    def score(self, candidate: InitiativeCandidate,
              *, age_hours: float = 0.0,
              prior_failures: int = 0) -> RankingResult:
        """Score one candidate. Pure: no I/O, no clock, no randomness."""
        w = self.weights
        u = float(candidate.usefulness)
        ur = float(candidate.urgency)
        c = float(candidate.confidence)
        r = float(candidate.risk)
        co = float(candidate.cost)
        aging = min(AGING_CAP, max(0.0, float(age_hours)) * AGING_PER_HOUR)
        repetition = min(REPETITION_CAP, max(0, int(prior_failures)) * REPETITION_PER_ATTEMPT)
        raw = (w["usefulness"] * u + w["urgency"] * ur + w["confidence"] * c
               - w["risk"] * r - w["cost"] * co + aging - repetition)
        # Clamp to [0,1] for comparability; breakdown keeps the raw terms.
        clamped = max(0.0, min(1.0, raw))
        breakdown = {
            "usefulness": round(w["usefulness"] * u, 4),
            "urgency": round(w["urgency"] * ur, 4),
            "confidence": round(w["confidence"] * c, 4),
            "risk": round(-w["risk"] * r, 4),
            "cost": round(-w["cost"] * co, 4),
            "aging_bonus": round(aging, 4),
            "repetition_penalty": round(-repetition, 4),
            "raw": round(raw, 4),
            "weights": dict(w),
            "age_hours": round(max(0.0, float(age_hours)), 2),
            "prior_failures": int(prior_failures),
        }
        promotable = clamped >= MIN_PROMOTION_SCORE
        reason = ("score above promotion threshold" if promotable
                  else "score below promotion threshold; not worthwhile")
        return RankingResult(candidate_id=candidate.candidate_id,
                             score=clamped, breakdown=breakdown,
                             promotable=promotable, reason=reason)

    def rank(self, candidates: list[InitiativeCandidate],
             *, ages: dict[str, float] | None = None,
             failures: dict[str, int] | None = None) -> list[RankingResult]:
        """Rank a batch: score desc, then created_at asc (FIFO tie-break)."""
        ages = ages or {}
        failures = failures or {}
        scored: list[tuple[RankingResult, str]] = []
        for cand in candidates:
            result = self.score(cand, age_hours=ages.get(cand.candidate_id, 0.0),
                                prior_failures=failures.get(cand.candidate_id, 0))
            scored.append((result, cand.created_at))
        scored.sort(key=lambda pair: (-pair[0].score, pair[1]))
        return [r for r, _ in scored]


def estimate_risk_cost(capabilities: list[str],
                       action_specs: dict | None = None) -> tuple[float, float]:
    """Derive (risk, cost) from declared ActionSpec metadata (ADR-064 §5).

    ``action_specs`` maps capability -> list of ActionSpec-like dicts with
    ``risk`` (none|low|medium|high) and ``side_effects``. Unknown or
    missing metadata fails CLOSED to high risk / high cost, never to low.
    Read-only actions map to low risk; mutating to medium; irreversible
    to high. Cost is a coarse 0..1 estimate (steps + side effects).
    """
    if not capabilities:
        return (0.9, 0.9)  # fail closed: unknown work is risky and costly
    risk_map = {"none": 0.1, "low": 0.2, "medium": 0.6, "high": 0.9}
    side_map = {"none": 0.1, "read_only": 0.2, "mutating": 0.6, "irreversible": 0.9}
    risks: list[float] = []
    costs: list[float] = []
    specs = action_specs or {}
    for cap in capabilities:
        entries = specs.get(cap)
        if not entries:
            risks.append(0.9)
            costs.append(0.9)
            continue
        for spec in entries:
            if isinstance(spec, dict):
                risk_name = str(spec.get("risk", "high")).lower()
                side = str(spec.get("side_effects", "irreversible")).lower()
            else:
                risk_name = str(getattr(spec, "risk", "high")).lower()
                side = str(getattr(spec, "side_effects", "irreversible")).lower()
            risks.append(max(risk_map.get(risk_name, 0.9), side_map.get(side, 0.9)))
            costs.append(0.3 if side in ("none", "read_only") else 0.7)
    if not risks:
        return (0.9, 0.9)
    return (round(max(risks), 3), round(min(1.0, sum(costs) / max(1, len(costs))), 3))
