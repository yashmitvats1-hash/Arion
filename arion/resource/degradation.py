"""Graceful degradation under resource shortage (ADR-PENDING D9).

When budget pressure or system pressure rises, Arion must shed load in a
PREDICTABLE order instead of falling over or silently burning money. The
controller maps a pressure sample to one of five levels with HYSTERESIS
(demotion needs the pressure to drop a margin below the entry threshold, so
the system cannot flap between levels on noisy signals).

Levels (worst-to-best):

    FULL       everything enabled; normal scheduling
    THROTTLED  concurrency halved; model tier capped at SMALL
    REDUCED    reflection off; planning cache preferred; tier capped at LOCAL
    ESSENTIAL  no model spend at all (deterministic planner only); optional
               goals deferred
    PAUSED     no new admissions; in-flight work drains; operator notified

The controller is SIGNAL-ONLY: it reports the level and the actions that
SHOULD apply. Enforcement belongs to the consumers (scheduler caps, planner
routing, goal admission), each of which reads the level from
``ResourceGovernor.status()`` or the decision it receives. Like the
scheduler (ADR-024), degradation is coordination - it can pause spending,
it can never pause or grant AUTHORIZATION.
"""

from __future__ import annotations

import math
import threading
from collections import deque
from dataclasses import dataclass, field
from enum import IntEnum
from typing import Any, Callable, Mapping


def _check_finite_nonneg(value: Any, what: str) -> float:
    """Fail-closed numeric guard: rejects bool, non-numeric, NaN/Inf, and < 0."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{what} must be a finite number >= 0 (got {type(value).__name__})")
    f = float(value)
    if not math.isfinite(f) or f < 0.0:
        raise ValueError(f"{what} must be a finite number >= 0 (got {value!r})")
    return f


class DegradationLevel(IntEnum):
    FULL = 0
    THROTTLED = 1
    REDUCED = 2
    ESSENTIAL = 3
    PAUSED = 4

    @property
    def label(self) -> str:
        return self.name.lower()


#: Static action map per level (consumers translate to behavior).
LEVEL_ACTIONS: dict[DegradationLevel, dict[str, Any]] = {
    DegradationLevel.FULL: {},
    DegradationLevel.THROTTLED: {
        "concurrency_scale": 0.5,
        "model_tier_cap": "small",
    },
    DegradationLevel.REDUCED: {
        "concurrency_scale": 0.25,
        "model_tier_cap": "local",
        "reflection_enabled": False,
        "planning_cache_preferred": True,
        "defer_optional_goals": False,
    },
    DegradationLevel.ESSENTIAL: {
        "concurrency_scale": 0.25,
        "model_tier_cap": None,          # deterministic planner only
        "reflection_enabled": False,
        "planning_cache_preferred": True,
        "defer_optional_goals": True,
    },
    DegradationLevel.PAUSED: {
        "new_admissions": False,
        "drain_inflight": True,
        "notify_operator": True,
    },
}


@dataclass(frozen=True)
class PressureSample:
    """One pressure observation.

    ``budget_fractions`` maps dimension name -> used_fraction (>= 1.0 means
    that dimension is exhausted). ``cpu_percent`` / ``memory_percent`` are
    optional system signals (0..100). ``refusals_recent`` is an optional
    count of recent budget/limit refusals (a leading indicator that the
    caps are being hit, not just approached)."""

    budget_fractions: Mapping[str, float] = field(default_factory=dict)
    cpu_percent: float | None = None
    memory_percent: float | None = None
    refusals_recent: int = 0

    def __post_init__(self) -> None:
        if not isinstance(self.budget_fractions, Mapping):
            raise ValueError("budget_fractions must be a mapping")
        for dim, frac in self.budget_fractions.items():
            if not isinstance(dim, str) or not dim:
                raise ValueError(f"budget_fractions key must be non-empty str (got {dim!r})")
            _check_finite_nonneg(frac, f"budget_fractions[{dim!r}]")
        if self.cpu_percent is not None:
            _check_finite_nonneg(self.cpu_percent, "cpu_percent")
        if self.memory_percent is not None:
            _check_finite_nonneg(self.memory_percent, "memory_percent")
        if (isinstance(self.refusals_recent, bool)
                or not isinstance(self.refusals_recent, int)
                or self.refusals_recent < 0):
            raise ValueError(
                f"refusals_recent must be an int >= 0 (got {self.refusals_recent!r})")

    def score(self) -> float:
        """The single pressure number the controller thresholds on: the max
        of all signals, normalized. Budget fractions dominate; system
        percentages are divided by 100; refusals add 0.05 each (capped 0.3)
        so a stream of refusals alone can escalate one level.

        TOTAL exhaustion escalates: each budget dimension at/over its cap
        adds +0.05 beyond the first. One exhausted dimension therefore tops
        out at 1.00 (ESSENTIAL: deterministic-only, still admitting); two or
        more exhausted dimensions cross the PAUSED threshold (1.05 by
        default) - stopping the system entirely requires either total
        exhaustion or operator force, never a single spent cap."""
        signals: list[float] = []
        exhausted = 0
        for dim, frac in self.budget_fractions.items():
            f = _check_finite_nonneg(frac, f"budget_fractions[{dim!r}]")
            signals.append(f)
            if f >= 1.0:
                exhausted += 1
        if self.cpu_percent is not None:
            signals.append(_check_finite_nonneg(self.cpu_percent, "cpu_percent") / 100.0)
        if self.memory_percent is not None:
            signals.append(_check_finite_nonneg(self.memory_percent, "memory_percent") / 100.0)
        if self.refusals_recent:
            signals.append(min(0.3, 0.05 * float(self.refusals_recent)))
        base = max(signals) if signals else 0.0
        if exhausted >= 2:
            base += 0.05 * (exhausted - 1)
        return base


@dataclass(frozen=True)
class DegradationConfig:
    """Thresholds + hysteresis (frozen; replace() for variants).

    Entry thresholds are on the pressure score; demotion requires the score
    to fall ``hysteresis_margin`` BELOW the current level's entry threshold.
    """

    throttle_at: float = 0.60
    reduced_at: float = 0.80
    essential_at: float = 0.95
    #: > 1.0 by design: budget fractions alone cap at 1.0 per dimension, so
    #: automatic PAUSED requires TOTAL exhaustion (two+ dimensions at cap,
    #: see PressureSample.score) or operator force().
    paused_at: float = 1.05
    hysteresis_margin: float = 0.05
    system_thresholds: bool = True   # include cpu/mem signals in the score

    def __post_init__(self) -> None:
        t = _check_finite_nonneg(self.throttle_at, "throttle_at")
        r = _check_finite_nonneg(self.reduced_at, "reduced_at")
        e = _check_finite_nonneg(self.essential_at, "essential_at")
        p = _check_finite_nonneg(self.paused_at, "paused_at")
        _check_finite_nonneg(self.hysteresis_margin, "hysteresis_margin")
        if not isinstance(self.system_thresholds, bool):
            raise ValueError("system_thresholds must be a bool")
        if not (t <= r <= e <= p):
            raise ValueError(
                "degradation thresholds must be ordered: "
                "throttle_at <= reduced_at <= essential_at <= paused_at")


@dataclass(frozen=True)
class DegradationDecision:
    level: DegradationLevel
    previous: DegradationLevel
    changed: bool
    score: float
    reasons: tuple[str, ...]
    actions: Mapping[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "level": self.level.label,
            "previous": self.previous.label,
            "changed": self.changed,
            "score": round(self.score, 4),
            "reasons": list(self.reasons),
            "actions": dict(self.actions),
        }


def _natural_level(score: float, cfg: DegradationConfig) -> DegradationLevel:
    if score >= cfg.paused_at:
        return DegradationLevel.PAUSED
    if score >= cfg.essential_at:
        return DegradationLevel.ESSENTIAL
    if score >= cfg.reduced_at:
        return DegradationLevel.REDUCED
    if score >= cfg.throttle_at:
        return DegradationLevel.THROTTLED
    return DegradationLevel.FULL


_ENTRY_THRESHOLD: dict[DegradationLevel, Callable[[DegradationConfig], float]] = {
    DegradationLevel.FULL: lambda c: 0.0,
    DegradationLevel.THROTTLED: lambda c: c.throttle_at,
    DegradationLevel.REDUCED: lambda c: c.reduced_at,
    DegradationLevel.ESSENTIAL: lambda c: c.essential_at,
    DegradationLevel.PAUSED: lambda c: c.paused_at,
}


class DegradationController:
    """Stateful level tracker with hysteresis (thread-safe).

    ``evaluate(sample)`` returns the decision for THIS sample and updates
    the retained level. ``force(level)`` is the operator override (manual
    degradation); while forced, automatic evaluation reports the forced
    level but keeps tracking what automatic logic WOULD choose (so the
    override is visible and reversible without losing signal)."""

    def __init__(self, config: DegradationConfig | None = None,
                 history_len: int = 16) -> None:
        if isinstance(history_len, bool) or not isinstance(history_len, int) or history_len < 1:
            raise ValueError(f"history_len must be an int >= 1 (got {history_len!r})")
        self.config = config or DegradationConfig()
        self._lock = threading.Lock()
        self._level = DegradationLevel.FULL
        self._forced: DegradationLevel | None = None
        self._history: deque[dict[str, Any]] = deque(maxlen=history_len)
        self._transitions = 0

    @property
    def level(self) -> DegradationLevel:
        with self._lock:
            return self._forced if self._forced is not None else self._level

    def force(self, level: DegradationLevel | None) -> None:
        """Operator override; None clears the override."""
        if level is not None and not isinstance(level, DegradationLevel):
            raise ValueError("force() expects a DegradationLevel or None")
        with self._lock:
            self._forced = level

    def evaluate(self, sample: PressureSample) -> DegradationDecision:
        if not isinstance(sample, PressureSample):
            raise ValueError("evaluate() expects a PressureSample")
        score = sample.score()
        if not self.config.system_thresholds:
            # budget-only mode: ignore system signals entirely, preserving
            # multi-exhaustion escalation across budget dimensions
            exhausted = 0
            vals: list[float] = []
            for dim, frac in sample.budget_fractions.items():
                f = _check_finite_nonneg(frac, f"budget_fractions[{dim!r}]")
                vals.append(f)
                if f >= 1.0:
                    exhausted += 1
            score = max(vals, default=0.0)
            if exhausted >= 2:
                score += 0.05 * (exhausted - 1)
        natural = _natural_level(score, self.config)
        reasons: list[str] = []
        with self._lock:
            current = self._level
            if natural > current:
                self._level = natural
                self._transitions += 1
                reasons.append(f"escalated score={score:.3f} natural={natural.label}")
            elif natural < current:
                # hysteresis: demote only when clearly below the current
                # level's entry threshold minus the margin
                threshold = _ENTRY_THRESHOLD[current](self.config)
                if score <= threshold - self.config.hysteresis_margin:
                    self._level = natural
                    self._transitions += 1
                    reasons.append(
                        f"demoted score={score:.3f} natural={natural.label} "
                        f"(margin ok: threshold={threshold:.3f})")
                else:
                    reasons.append(
                        f"held_at={current.label} score={score:.3f} "
                        f"(hysteresis margin not cleared)")
            else:
                reasons.append(f"stable={current.label} score={score:.3f}")
            effective = self._forced if self._forced is not None else self._level
            if self._forced is not None:
                reasons.append(f"operator_forced={self._forced.label}")
            decision = DegradationDecision(
                level=effective,
                previous=current,
                changed=effective != current or natural != current,
                score=score,
                reasons=tuple(reasons),
                actions=LEVEL_ACTIONS[effective],
            )
            self._history.append(decision.to_dict())
            return decision

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "level": (self._forced if self._forced is not None
                          else self._level).label,
                "automatic_level": self._level.label,
                "forced": self._forced.label if self._forced is not None else None,
                "transitions": self._transitions,
                "history": list(self._history)[-8:],
            }
