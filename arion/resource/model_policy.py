"""Adaptive model selection and local/cloud placement (ADR-PENDING D5/D6).

The policy answers ONE question per task: *which model tier should do the
cognitive work, given difficulty, budget pressure, and placement
constraints?* - and it answers with an AUDITABLE reason list.

Authority boundary (same rule as the scheduler, ADR-024/026):

- The policy is coordination, never authorization. Selecting a tier does
  not admit a step to execute; every step still passes live
  authorization/approval/locks in the engine.
- "deterministic" is always a legal, free destination: when no model may be
  spent (budget exhausted, ESSENTIAL/PAUSED degradation, local-only
  constraint with no local model), the route falls to the DeterministicPlanner
  instead of failing the task. Graceful degradation beats hard failure for
  cognitive work; authorization failures still fail hard (they are not the
  governor's to soften).

Placement rules (local vs cloud), deterministic and ordered:

1. ``local_only`` constraint (any step's resources are operator-flagged, or
   the config forbids cloud): cloud profiles are ineligible. No local model
   available -> deterministic route with reason.
2. Difficulty hard + budget healthy -> highest tier the catalog offers and
   the pressure cap allows (cloud allowed when not local_only).
3. Difficulty easy/medium -> cheapest tier that can plausibly do the job
   (LOCAL when present, else SMALL): easy work does not justify frontier
   prices.
4. Budget pressure caps the tier from above (THROTTLED -> SMALL cap,
   REDUCED -> LOCAL cap, ESSENTIAL/PAUSED -> deterministic).
5. Unknown tier demand or empty catalog -> ModelPolicyError (fail closed;
   never silently route to tier 0).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from arion.resource.degradation import DegradationLevel
from arion.resource.errors import ModelPolicyError
from arion.resource.estimator import DifficultyAssessment, ResourceEstimate


class ModelTier(str, Enum):
    """Cognitive-work tiers, ordered by expected cost (cheap -> expensive).

    DETERMINISTIC is a first-class route (the no-model planner), not a
    tier: it has no price and no latency budget.
    """

    LOCAL = "local"      # model running on Arion's own hardware
    SMALL = "small"      # mini-class cloud/open model
    MEDIUM = "medium"    # mid-tier cloud model
    LARGE = "large"      # frontier-class cloud model


#: Tier ordering used for "step down under pressure" logic.
TIER_ORDER: tuple[ModelTier, ...] = (ModelTier.LOCAL, ModelTier.SMALL,
                                     ModelTier.MEDIUM, ModelTier.LARGE)

#: Deterministic route marker: model name is None, cost 0.
DETERMINISTIC_ROUTE = "deterministic"


@dataclass(frozen=True)
class ModelProfile:
    """One routable model behind a tier."""

    tier: ModelTier
    name: str                          # provider model id (e.g. "llama3.1:8b")
    placement: str                     # "local" | "cloud"
    latency_p50_ms: int = 200          # planning figure for scheduling
    context_tokens: int = 32_000       # planning figure for fit checks
    available: bool = True             # operator/probe state; False -> skip
    note: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.tier, ModelTier):
            raise ModelPolicyError(f"model tier must be a ModelTier (got {self.tier!r})")
        if self.placement not in ("local", "cloud"):
            raise ModelPolicyError(
                f"model placement must be 'local' or 'cloud' (got {self.placement!r})")
        if not isinstance(self.name, str) or not self.name:
            raise ModelPolicyError("model profile needs a non-empty name")
        if (isinstance(self.latency_p50_ms, bool)
                or not isinstance(self.latency_p50_ms, int)
                or self.latency_p50_ms < 0):
            raise ModelPolicyError("latency_p50_ms must be an int >= 0")
        if (isinstance(self.context_tokens, bool)
                or not isinstance(self.context_tokens, int)
                or self.context_tokens < 1):
            raise ModelPolicyError("context_tokens must be an int >= 1")
        if not isinstance(self.available, bool):
            raise ModelPolicyError("available must be a bool")


@dataclass
class ModelCatalog:
    """Tier -> list of profiles (first AVAILABLE profile per tier wins;
    deterministic order = registration order)."""

    profiles: dict[ModelTier, list[ModelProfile]] = field(default_factory=dict)

    def register(self, profile: ModelProfile) -> None:
        self.profiles.setdefault(profile.tier, []).append(profile)

    def pick(self, tier: ModelTier, *, local_only: bool = False) -> ModelProfile | None:
        """First available profile of the tier honoring local_only, else None."""
        for p in self.profiles.get(tier, ()):
            if not p.available:
                continue
            if local_only and p.placement != "local":
                continue
            return p
        return None

    def tiers_available(self, *, local_only: bool = False) -> list[ModelTier]:
        out = []
        for tier in TIER_ORDER:
            if self.pick(tier, local_only=local_only) is not None:
                out.append(tier)
        return out

    def is_empty(self) -> bool:
        return not any(self.profiles.values())


@dataclass(frozen=True)
class RouteDecision:
    """The routable outcome + WHY (bounded reason codes for audit)."""

    tier: ModelTier | None      # None == deterministic route
    model: str | None           # None == DeterministicPlanner
    placement: str | None       # None for deterministic
    reasons: tuple[str, ...]
    difficulty_band: str
    pressure_cap: ModelTier | None

    @property
    def deterministic(self) -> bool:
        return self.tier is None

    def to_dict(self) -> dict[str, Any]:
        return {
            "tier": self.tier.value if self.tier else DETERMINISTIC_ROUTE,
            "model": self.model,
            "placement": self.placement,
            "difficulty_band": self.difficulty_band,
            "pressure_cap": self.pressure_cap.value if self.pressure_cap else None,
            "reasons": list(self.reasons),
        }


@dataclass(frozen=True)
class RoutingPolicy:
    """Tunable routing constants (frozen)."""

    #: difficulty >= this band demands the highest allowed tier
    hard_difficulty: float = 0.67
    #: difficulty >= this band may use MEDIUM even when easy work would not
    medium_difficulty: float = 0.34
    #: budget pressure (max used_fraction over cost/call dimensions) at and
    #: above which tier stepping-down begins
    pressure_step_down: float = 0.75
    #: local-only placements are mandatory regardless of difficulty
    local_only: bool = False

    def __post_init__(self) -> None:
        for name in ("hard_difficulty", "medium_difficulty", "pressure_step_down"):
            val = getattr(self, name)
            if (isinstance(val, bool)
                    or not isinstance(val, (int, float))
                    or not math.isfinite(float(val))
                    or float(val) < 0.0):
                raise ModelPolicyError(f"{name} must be finite >= 0 (got {val!r})")
        if self.medium_difficulty > self.hard_difficulty:
            raise ModelPolicyError("medium_difficulty must be <= hard_difficulty")
        if not isinstance(self.local_only, bool):
            raise ModelPolicyError("local_only must be a bool")


#: Degradation level -> max tier allowed for model work (None = deterministic).
_LEVEL_TIER_CAP: dict[DegradationLevel, ModelTier | None] = {
    DegradationLevel.FULL: ModelTier.LARGE,
    DegradationLevel.THROTTLED: ModelTier.SMALL,
    DegradationLevel.REDUCED: ModelTier.LOCAL,
    DegradationLevel.ESSENTIAL: None,
    DegradationLevel.PAUSED: None,
}


def _tier_at_or_below(tier: ModelTier, cap: ModelTier | None) -> bool:
    if cap is None:
        return False
    return TIER_ORDER.index(tier) <= TIER_ORDER.index(cap)


def select_route(
    difficulty: DifficultyAssessment,
    estimate: ResourceEstimate,
    *,
    level: DegradationLevel = DegradationLevel.FULL,
    pressure: float = 0.0,
    catalog: ModelCatalog | None = None,
    policy: RoutingPolicy | None = None,
) -> RouteDecision:
    """Choose the model tier for one task (deterministic; see module rules).

    ``pressure`` is the caller-computed budget pressure in [0, inf) - the max
    used_fraction over the money/call dimensions of the active ledgers.
    ``estimate`` carries the unpriced token shape used for context-fit
    checks. Never raises for budget reasons: budget exhaustion is expressed
    as a degraded route, not an exception (the LEDGER raises on real spend).
    """
    pol = policy or RoutingPolicy()
    cat = catalog or ModelCatalog()
    if not isinstance(level, DegradationLevel):
        raise ModelPolicyError(f"level must be a DegradationLevel (got {level!r})")
    if (isinstance(pressure, bool)
            or not isinstance(pressure, (int, float))
            or not math.isfinite(float(pressure))
            or float(pressure) < 0.0):
        raise ModelPolicyError(f"pressure must be finite >= 0 (got {pressure!r})")
    pressure = float(pressure)
    reasons: list[str] = []
    band = difficulty.band

    # Rule 4/1 (degradation caps) come FIRST: they dominate everything.
    cap = _LEVEL_TIER_CAP[level]
    if level in (DegradationLevel.ESSENTIAL, DegradationLevel.PAUSED):
        return RouteDecision(
            tier=None, model=None, placement=None,
            reasons=(f"degradation_level={level.label}",
                     "deterministic_planner_only"),
            difficulty_band=band, pressure_cap=cap,
        )

    if cat.is_empty():
        # No models configured at all: deterministic spine (ADR-057 D8).
        return RouteDecision(
            tier=None, model=None, placement=None,
            reasons=("catalog_empty", "deterministic_planner_only"),
            difficulty_band=band, pressure_cap=cap,
        )

    local_only = pol.local_only
    if local_only:
        reasons.append("local_only_constraint")

    # Demand: which tier does the work deserve, before pressure/caps?
    if difficulty.score >= pol.hard_difficulty:
        demand = ModelTier.LARGE
        reasons.append(f"hard_difficulty={difficulty.score}")
    elif difficulty.score >= pol.medium_difficulty:
        demand = ModelTier.MEDIUM
        reasons.append(f"medium_difficulty={difficulty.score}")
    else:
        # easy: cheapest plausible tier
        demand = ModelTier.SMALL if cat.pick(ModelTier.LOCAL, local_only=False) is None \
            else ModelTier.LOCAL
        reasons.append(f"easy_difficulty={difficulty.score}")

    # Pressure stepping: above pressure_step_down, demand one tier per 0.25
    # of excess pressure (bounded, deterministic).
    if pressure >= pol.pressure_step_down:
        excess = pressure - pol.pressure_step_down
        demotions = min(int(excess / 0.25) + 1, len(TIER_ORDER) - 1)
        idx = max(0, TIER_ORDER.index(demand) - demotions)
        demand = TIER_ORDER[idx]
        reasons.append(f"budget_pressure={pressure:.2f}_demoted_{demotions}")

    # Hard cap from degradation level.
    if cap is not None and not _tier_at_or_below(demand, cap):
        demand = cap
        reasons.append(f"capped_by_degradation={level.label}")

    # Walk DOWN from demand (toward cheaper/more-local) until an available
    # profile is found: the safe fallback direction is never cost escalation.
    start = TIER_ORDER.index(demand)
    for tier in TIER_ORDER[start::-1]:
        profile = cat.pick(tier, local_only=local_only)
        if profile is not None:
            if tier is not demand:
                reasons.append(f"demand_{demand.value}_unavailable")
            if estimate and estimate.tokens_in > profile.context_tokens:
                # context overflow: still route (the caller truncates the
                # digest), but say so - silent overflow is how token bills
                # explode.
                reasons.append("context_overflow_truncation_expected")
            return RouteDecision(
                tier=tier, model=profile.name, placement=profile.placement,
                reasons=tuple(reasons), difficulty_band=band, pressure_cap=cap,
            )

    # Nothing available under the constraints.
    if local_only:
        return RouteDecision(
            tier=None, model=None, placement=None,
            reasons=tuple(reasons + ["no_local_model_available"]),
            difficulty_band=band, pressure_cap=cap,
        )
    raise ModelPolicyError(
        "no routable model: catalog has no available profile for any tier "
        f"at or below {demand.value} (fail closed; configure a catalog or "
        "run the deterministic spine)")
