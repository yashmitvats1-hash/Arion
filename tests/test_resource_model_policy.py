"""ADR-PENDING D5/D6: adaptive model selection + local/cloud placement."""

from __future__ import annotations

import pytest

from arion.resource.degradation import DegradationLevel
from arion.resource.errors import ModelPolicyError
from arion.resource.estimator import (
    DifficultyAssessment,
    ResourceEstimate,
    assess_difficulty,
)
from arion.resource.model_policy import (
    ModelCatalog,
    ModelProfile,
    ModelTier,
    RoutingPolicy,
    select_route,
)


def catalog_with_local() -> ModelCatalog:
    cat = ModelCatalog()
    cat.register(ModelProfile(ModelTier.LOCAL, "llama-local:8b", "local",
                              latency_p50_ms=800, context_tokens=8_192))
    cat.register(ModelProfile(ModelTier.SMALL, "mini-cloud", "cloud"))
    cat.register(ModelProfile(ModelTier.MEDIUM, "mid-cloud", "cloud"))
    cat.register(ModelProfile(ModelTier.LARGE, "frontier-cloud", "cloud"))
    return cat


EASY = DifficultyAssessment(0.10, ("easy_keywords=1",))
MEDIUM = DifficultyAssessment(0.45, ("step_count=6",))
HARD = DifficultyAssessment(0.80, ("mutating_steps=2",))
EST = ResourceEstimate(tokens_in=2_000, tokens_out=500)


# --------------------------------------------------------------------------- #
# tier selection
# --------------------------------------------------------------------------- #

def test_easy_work_goes_to_cheapest_available_tier():
    route = select_route(EASY, EST, catalog=catalog_with_local())
    assert route.tier is ModelTier.LOCAL  # local exists -> cheapest
    assert route.deterministic is False


def test_easy_work_without_local_goes_to_small():
    cat = ModelCatalog()
    cat.register(ModelProfile(ModelTier.SMALL, "mini-cloud", "cloud"))
    route = select_route(EASY, EST, catalog=cat)
    assert route.tier is ModelTier.SMALL


def test_hard_work_gets_the_highest_tier():
    route = select_route(HARD, EST, catalog=catalog_with_local())
    assert route.tier is ModelTier.LARGE
    assert any("hard_difficulty" in r for r in route.reasons)


def test_medium_work_gets_medium():
    route = select_route(MEDIUM, EST, catalog=catalog_with_local())
    assert route.tier is ModelTier.MEDIUM


# --------------------------------------------------------------------------- #
# pressure and degradation interaction
# --------------------------------------------------------------------------- #

def test_pressure_demotes_tier():
    from arion.resource.model_policy import TIER_ORDER

    free = select_route(HARD, EST, catalog=catalog_with_local(), pressure=0.0)
    pressed = select_route(HARD, EST, catalog=catalog_with_local(),
                           pressure=0.85)  # >= step_down threshold 0.75
    assert TIER_ORDER.index(pressed.tier) < TIER_ORDER.index(free.tier)
    assert any("budget_pressure" in r for r in pressed.reasons)


def test_degradation_levels_cap_tiers():
    cat = catalog_with_local()
    assert select_route(HARD, EST, catalog=cat,
                        level=DegradationLevel.THROTTLED).tier is ModelTier.SMALL
    assert select_route(HARD, EST, catalog=cat,
                        level=DegradationLevel.REDUCED).tier is ModelTier.LOCAL
    essential = select_route(HARD, EST, catalog=cat,
                             level=DegradationLevel.ESSENTIAL)
    assert essential.deterministic
    paused = select_route(HARD, EST, catalog=cat, level=DegradationLevel.PAUSED)
    assert paused.deterministic


# --------------------------------------------------------------------------- #
# placement
# --------------------------------------------------------------------------- #

def test_local_only_forces_local_or_deterministic():
    cat = catalog_with_local()
    route = select_route(HARD, EST, catalog=cat,
                         policy=RoutingPolicy(local_only=True))
    assert route.placement == "local"
    assert any("local_only_constraint" in r for r in route.reasons)


def test_local_only_without_local_model_degrades_to_deterministic():
    cat = ModelCatalog()
    cat.register(ModelProfile(ModelTier.SMALL, "mini-cloud", "cloud"))
    route = select_route(EASY, EST, catalog=cat,
                         policy=RoutingPolicy(local_only=True))
    assert route.deterministic
    assert "no_local_model_available" in route.reasons


def test_unavailable_profiles_are_skipped():
    cat = ModelCatalog()
    cat.register(ModelProfile(ModelTier.LOCAL, "dead-local", "local",
                              available=False))
    cat.register(ModelProfile(ModelTier.SMALL, "mini-cloud", "cloud"))
    route = select_route(EASY, EST, catalog=cat)
    assert route.tier is ModelTier.SMALL


# --------------------------------------------------------------------------- #
# floors and fail-closed
# --------------------------------------------------------------------------- #

def test_empty_catalog_routes_deterministic():
    route = select_route(HARD, EST, catalog=ModelCatalog())
    assert route.deterministic
    assert "catalog_empty" in route.reasons


def test_no_routable_model_raises_instead_of_silent_zero():
    cat = ModelCatalog()
    cat.register(ModelProfile(ModelTier.LARGE, "only-frontier", "cloud",
                              available=False))
    with pytest.raises(ModelPolicyError):
        select_route(EASY, EST, catalog=cat)


def test_context_overflow_is_reported_not_silent():
    cat = catalog_with_local()
    big = ResourceEstimate(tokens_in=100_000, tokens_out=1_000)
    route = select_route(EASY, big, catalog=cat)
    assert route.tier is ModelTier.LOCAL  # 8k-context local model
    assert "context_overflow_truncation_expected" in route.reasons


def test_route_is_serializable_and_bounded():
    route = select_route(MEDIUM, EST, catalog=catalog_with_local())
    d = route.to_dict()
    assert set(d) == {"tier", "model", "placement", "difficulty_band",
                      "pressure_cap", "reasons"}
    assert isinstance(d["reasons"], list)


def test_profile_validation_fails_closed():
    with pytest.raises(ModelPolicyError):
        ModelProfile(ModelTier.SMALL, "x", "satellite")  # bogus placement
    with pytest.raises(ModelPolicyError):
        ModelProfile(ModelTier.SMALL, "", "cloud")  # empty name


def test_difficulty_from_real_plan_shapes():
    class S:
        def __init__(self, cap, act):
            self.capability, self.action, self.depends_on = cap, act, []

    easy = assess_difficulty("show status of the repo", [S("filesystem.read", "list")])
    hard = assess_difficulty("design the migration", [S("filesystem.write", "write")])
    assert easy.score < hard.score
