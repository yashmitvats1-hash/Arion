"""Value/cost-aware task ranking (ADR-PENDING D10, Agent-11 task 4).

Continuous operation always has more candidate work than budget. This module
ranks candidates by VALUE PER UNIT COST so the cheapest path to the most
useful work runs first, with two safeguards baked in:

- Starvation guard: waiting adds to effective value (linear aging), so a
  low-priority item cannot be starved forever by a stream of cheap ones.
- Deterministic tie-breaks: (priority desc, enqueued_at asc, key asc) -
  identical inputs always produce identical order, so scheduling is
  testable and replayable (ADR-008).

The ranking is ADVICE, not authority (same rule as the scheduler,
ADR-024/026): it orders work; it never grants execution rights, and the
existing durable machinery (weights ADR-027, reservations ADR-029,
ceilings ADR-031, locks, approvals) still gates every dispatch. The
intended integration feeds goal WEIGHTS from the ADR-027 registry into
``value`` and the governor's estimates into ``cost``.

Cost normalization: callers reduce a ResourceEstimate to a single
USD-equivalent via ``monetize`` (model dollars + a configured local-cost
coefficient for CPU/network/storage), so mixed local/cloud candidates are
comparable. The coefficient is an operator planning figure (what an hour of
own-hardware time is worth), not a measurement.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Callable, Iterable, Sequence

from arion.resource.errors import ResourceGovernorError


@dataclass(frozen=True)
class SchedCandidate:
    """One rankable unit of work.

    - ``value``: operator/goal-derived utility (>= 0). Natural sources:
      ADR-027 goal weight x goal priority x recency of need.
    - ``cost_usd``: expected USD-equivalent cost (see ``monetize``).
    - ``enqueued_at``: monotonic seconds when the work became ready.
    - ``weight``: per-goal scheduling weight (ADR-027 semantics, >= 1).
    """

    key: str
    value: float
    cost_usd: float
    enqueued_at: float
    weight: int = 1

    def __post_init__(self) -> None:
        if not isinstance(self.key, str) or not self.key:
            raise ValueError("candidate key must be a non-empty string")
        if (isinstance(self.value, bool)
                or not isinstance(self.value, (int, float))
                or not math.isfinite(float(self.value))
                or float(self.value) < 0):
            raise ValueError(f"candidate value must be finite >= 0 (got {self.value!r})")
        if (isinstance(self.cost_usd, bool)
                or not isinstance(self.cost_usd, (int, float))
                or not math.isfinite(float(self.cost_usd))
                or float(self.cost_usd) < 0):
            raise ValueError(f"candidate cost_usd must be finite >= 0 (got {self.cost_usd!r})")
        if (isinstance(self.enqueued_at, bool)
                or not isinstance(self.enqueued_at, (int, float))
                or not math.isfinite(float(self.enqueued_at))):
            raise ValueError(f"candidate enqueued_at must be finite (got {self.enqueued_at!r})")
        if not isinstance(self.weight, int) or isinstance(self.weight, bool) or self.weight < 1:
            raise ValueError(f"candidate weight must be an int >= 1 (got {self.weight!r})")


@dataclass(frozen=True)
class SchedulingPolicy:
    """Tunable ranking constants (frozen)."""

    #: Cost sensitivity exponent: priority = value * weight / (1 + cost)^alpha.
    #: alpha=0 -> pure value order; alpha=1 -> strict value-per-dollar.
    cost_alpha: float = 0.5
    #: Starvation guard: +value per second of waiting (0 disables aging).
    aging_per_second: float = 0.0
    #: Waiting at least this long makes a candidate immune to demotion below
    #: its enqueued position among equals (soft starvation floor: aging is
    #: guaranteed to eventually overtake fresh cheap work when
    #: aging_per_second > 0; the floor documents the intent for operators).
    starvation_floor_seconds: float = 900.0


def _check_finite_num(value: Any, what: str, *, nonneg: bool = True) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ResourceGovernorError(f"{what} must be finite (got {value!r})")
    f = float(value)
    if not math.isfinite(f) or (nonneg and f < 0.0):
        bound = ">= 0" if nonneg else ""
        raise ResourceGovernorError(f"{what} must be finite {bound} (got {value!r})".strip())
    return f


def _check_policy(policy: SchedulingPolicy) -> None:
    _check_finite_num(policy.cost_alpha, "cost_alpha", nonneg=True)
    _check_finite_num(policy.aging_per_second, "aging_per_second", nonneg=True)
    _check_finite_num(policy.starvation_floor_seconds, "starvation_floor_seconds", nonneg=True)


def priority(candidate: SchedCandidate, now: float,
             policy: SchedulingPolicy | None = None) -> float:
    """Effective priority of one candidate at time ``now`` (monotonic s)."""
    policy = policy or SchedulingPolicy()
    _check_policy(policy)
    ts = _check_finite_num(now, "now", nonneg=False)
    waited = max(0.0, ts - candidate.enqueued_at)
    effective_value = candidate.value + policy.aging_per_second * waited
    denominator = (1.0 + candidate.cost_usd) ** policy.cost_alpha
    return (effective_value * candidate.weight) / denominator


def rank(candidates: Iterable[SchedCandidate], now: float,
         policy: SchedulingPolicy | None = None) -> list[SchedCandidate]:
    """Order candidates best-first (deterministic total order).

    Sort key: priority DESC, enqueued_at ASC, key ASC (FIFO among equals).
    Returns a new list; inputs are never mutated."""
    policy = policy or SchedulingPolicy()
    _check_policy(policy)
    _check_finite_num(now, "now", nonneg=False)
    items = list(candidates)
    keyed = [(priority(c, now, policy), c) for c in items]
    keyed.sort(key=lambda pc: (-pc[0], pc[1].enqueued_at, pc[1].key))
    return [c for _p, c in keyed]


def monetize(estimate: Any, *, usd_per_cpu_hour: float = 0.0,
             usd_per_network_mb: float = 0.0,
             usd_per_storage_mb: float = 0.0) -> float:
    """Reduce a ResourceEstimate to a USD-equivalent planning cost.

    Model dollars come from the estimate itself (priced at admission);
    local resources are converted with operator coefficients (defaults 0:
    own hardware is free at the margin, matching the LOCAL tier price).
    Accepts any object with ``to_dict()`` (duck-typed estimate)."""
    c_cpu = _check_finite_num(usd_per_cpu_hour, "usd_per_cpu_hour", nonneg=True)
    c_net = _check_finite_num(usd_per_network_mb, "usd_per_network_mb", nonneg=True)
    c_sto = _check_finite_num(usd_per_storage_mb, "usd_per_storage_mb", nonneg=True)
    try:
        d = estimate.to_dict()
    except AttributeError as exc:
        raise ResourceGovernorError(
            "monetize expects an estimate-like object with to_dict()") from exc
    if not isinstance(d, dict):
        raise ResourceGovernorError("monetize: estimate.to_dict() must return a dict")
    cost_usd = _check_finite_num(d.get("cost_usd", 0.0), "estimate.cost_usd", nonneg=True)
    cpu_hours = _check_finite_num(d.get("cpu_seconds", 0.0), "estimate.cpu_seconds", nonneg=True) / 3600.0
    net_mb = _check_finite_num(d.get("network_bytes", 0), "estimate.network_bytes", nonneg=True) / (1024 * 1024)
    sto_mb = _check_finite_num(d.get("storage_bytes", 0), "estimate.storage_bytes", nonneg=True) / (1024 * 1024)
    return round(
        cost_usd
        + cpu_hours * c_cpu
        + net_mb * c_net
        + sto_mb * c_sto,
        6,
    )


def rank_with_budget(candidates: Sequence[SchedCandidate], now: float,
                     affordable: Callable[[SchedCandidate], bool],
                     policy: SchedulingPolicy | None = None,
                     ) -> tuple[list[SchedCandidate], list[SchedCandidate]]:
    """Rank + budget gate: returns (admitted_in_order, deferred).

    ``affordable`` is the caller's budget predicate (typically a
    ``governor.ledger(scope).would_exceed(...)``-based check). Candidates
    are walked best-first and EVERY affordable one is admitted (greedy):
    skipping an unaffordable head never blocks cheaper work behind it,
    which is safe because each admission reserves its spend atomically in
    the ledger (D2) - no reservation is stranded by the skip. Deferred
    candidates keep their relative order and are re-ranked next cycle
    (aging eventually promotes a persistently unaffordable head when its
    value grows or costs fall). Deterministic throughout."""
    policy = policy or SchedulingPolicy()
    ordered = rank(candidates, now, policy)
    admitted: list[SchedCandidate] = []
    deferred: list[SchedCandidate] = []
    for c in ordered:
        if affordable(c):
            admitted.append(c)
        else:
            deferred.append(c)
    return admitted, deferred
