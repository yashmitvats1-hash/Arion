"""ADR-PENDING D1/D10: ResourceGovernor end-to-end admission semantics.

Deterministic: fixed clocks, fixed prices, synthetic plans. No LLM, no
network, no engine wiring (the governor is pure logic by design).
"""

from __future__ import annotations

import pytest

from arion.resource.budget import Dimension, ResourceBudget
from arion.resource.degradation import DegradationLevel
from arion.resource.errors import BudgetExhaustedError, ResourceGovernorError
from arion.resource.governor import ResourceGovernor
from arion.resource.model_policy import ModelCatalog, ModelProfile, ModelTier
from arion.resource.pricing import PriceTable

PRICE_SNAPSHOT = PriceTable.planning_snapshot()


class Step:
    def __init__(self, capability: str, action: str):
        self.capability = capability
        self.action = action
        self.depends_on = []


CATALOG_OBJ = [{"name": "filesystem.read", "actions": []}]


def make_catalog() -> ModelCatalog:
    cat = ModelCatalog()
    cat.register(ModelProfile(ModelTier.LOCAL, "local-8b", "local"))
    cat.register(ModelProfile(ModelTier.SMALL, "mini", "cloud"))
    cat.register(ModelProfile(ModelTier.MEDIUM, "mid", "cloud"))
    cat.register(ModelProfile(ModelTier.LARGE, "frontier", "cloud"))
    return cat


def budget(cost: float = 1.0, calls: float = 10.0,
           cpu: float | None = None, storage: float | None = None) -> ResourceBudget:
    caps = {
        Dimension.COST_USD: cost,
        Dimension.MODEL_CALLS: calls,
    }
    if cpu is not None:
        caps[Dimension.CPU_SECONDS] = cpu
    if storage is not None:
        caps[Dimension.STORAGE_BYTES] = storage
    return ResourceBudget(scope="global", caps=caps)


def gov(**kw) -> ResourceGovernor:
    kw.setdefault("budgets", [budget()])
    kw.setdefault("catalog", make_catalog())
    return ResourceGovernor(**kw)


EASY_STEPS = [Step("filesystem.read", "read") for _ in range(2)]
EASY_GOAL = "summarize this repository"


# --------------------------------------------------------------------------- #
# admission basics
# --------------------------------------------------------------------------- #

def test_admit_routes_easy_work_and_reserves_model_spend():
    g = gov()
    adm = g.admit(EASY_GOAL, EASY_STEPS, catalog_obj=CATALOG_OBJ)
    assert adm.allowed
    assert adm.level is DegradationLevel.FULL
    # easy + local available -> LOCAL tier (cheapest)
    assert adm.route.tier is ModelTier.LOCAL
    assert adm.route.model == "local-8b"
    # local tier is free: no COST_USD reservation, but calls/tokens tracked
    dims = {r.dimension for r in adm.reservations}
    assert Dimension.MODEL_CALLS in dims
    assert Dimension.TOKENS_IN in dims
    assert adm.estimate.model_calls == 2  # planning + reflection
    assert not adm.deterministic


def test_admit_cloud_route_reserves_dollars():
    g = gov(catalog=ModelCatalog())  # empty -> deterministic
    adm0 = g.admit("design the migration strategy", EASY_STEPS)
    assert adm0.deterministic  # no catalog: deterministic floor

    g2 = gov()
    cloud_steps = [Step("filesystem.write", "write"), Step("http.get", "get")]
    adm = g2.admit("design and optimize the strategy", cloud_steps)
    assert adm.allowed
    # mutating + network + hard keywords -> medium band -> MEDIUM tier
    assert adm.route.tier is ModelTier.MEDIUM
    assert adm.route.placement == "cloud"
    assert adm.difficulty_band == "medium"
    dims = {r.dimension for r in adm.reservations}
    assert Dimension.COST_USD in dims


def test_admit_settles_actual_usage():
    g = gov()
    adm = g.admit(EASY_GOAL, EASY_STEPS)
    g.record_model_usage(adm, tokens_in=900, tokens_out=120)
    ledger = g.ledger("global")
    assert ledger.used(Dimension.TOKENS_IN) == 900
    assert ledger.used(Dimension.TOKENS_OUT) == 120
    assert ledger.used(Dimension.MODEL_CALLS) == 1
    # LOCAL tier price is 0 -> cost stays 0
    assert ledger.used(Dimension.COST_USD) == 0.0
    assert all(r.settled for r in adm.reservations)


def test_settlement_overshoot_releases_and_raises():
    # cap fits the ESTIMATED worst-case reserve (~$0.011 at MEDIUM prices)
    # but not the inflated actual below (~$0.33) - the overshoot path.
    g = gov(budgets=[ResourceBudget(scope="global", caps={
        Dimension.COST_USD: 0.08,
        Dimension.MODEL_CALLS: 10,
        Dimension.TOKENS_IN: 100_000,
        Dimension.TOKENS_OUT: 100_000,
    })])
    steps = [Step("filesystem.write", "write")]
    adm = g.admit("design the strategy", steps)
    assert adm.allowed and adm.route.tier is ModelTier.MEDIUM
    with pytest.raises(BudgetExhaustedError):
        g.record_model_usage(adm, tokens_in=50_000, tokens_out=20_000)
    # overshoot released everything pending; nothing is stuck reserved
    ledger = g.ledger("global")
    assert ledger.reserved(Dimension.COST_USD) == 0.0


def test_release_admission_frees_reservations():
    g = gov()
    adm = g.admit(EASY_GOAL, EASY_STEPS)
    held_before = g.ledger("global").reserved(Dimension.MODEL_CALLS)
    assert held_before > 0
    g.release_admission(adm)
    assert g.ledger("global").reserved(Dimension.MODEL_CALLS) == 0.0


# --------------------------------------------------------------------------- #
# budget-driven graceful degradation
# --------------------------------------------------------------------------- #

def test_system_wide_model_exhaustion_degrades_to_essential():
    g = gov(budgets=[ResourceBudget(scope="global", caps={
        Dimension.MODEL_CALLS: 2,   # exactly one planning+reflection pass
    })])
    adm = g.admit(EASY_GOAL, EASY_STEPS)
    assert adm.allowed and not adm.deterministic
    g.record_model_usage(adm, tokens_in=100, tokens_out=50, calls=2)
    adm2 = g.admit(EASY_GOAL, EASY_STEPS)
    # system pressure now shows one exhausted dimension -> ESSENTIAL:
    # deterministic planner only, but work is still ADMITTED (graceful)
    assert adm2.allowed
    assert adm2.deterministic
    assert adm2.level is DegradationLevel.ESSENTIAL


def test_reservation_refusal_degrades_without_system_pressure():
    """A goal hitting ITS OWN cap degrades that admission only; the system
    pressure scope stays healthy and other goals are unaffected."""
    g = gov(budgets=[
        ResourceBudget(scope="global", caps={Dimension.MODEL_CALLS: 1000}),
        ResourceBudget(scope="goal:x", caps={Dimension.MODEL_CALLS: 2}),
    ])
    a1 = g.admit(EASY_GOAL, EASY_STEPS, scope="goal:x")
    g.record_model_usage(a1, tokens_in=10, tokens_out=5, calls=2)
    a2 = g.admit(EASY_GOAL, EASY_STEPS, scope="goal:x")
    assert a2.allowed
    assert a2.deterministic
    assert any("budget_exhausted" in r for r in a2.route.reasons)
    assert a2.level is DegradationLevel.FULL  # system pressure healthy
    # a different scope is untouched
    b1 = g.admit(EASY_GOAL, EASY_STEPS, scope="global")
    assert b1.allowed and not b1.deterministic


def test_local_budget_exhaustion_refuses_admission():
    g = gov(budgets=[ResourceBudget(scope="global", caps={
        Dimension.CPU_SECONDS: 0.0001,  # less than any plan needs
    })])
    adm = g.admit(EASY_GOAL, EASY_STEPS)
    assert not adm.allowed
    assert adm.reason and adm.reason.startswith("budget_exhausted:cpu_seconds")
    # no reservations left dangling
    assert g.ledger("global").reserved(Dimension.CPU_SECONDS) == 0.0


def test_paused_level_refuses_new_admissions():
    g = gov()
    g.degradation.force(DegradationLevel.PAUSED)
    adm = g.admit(EASY_GOAL, EASY_STEPS)
    assert not adm.allowed
    assert adm.reason == "degradation_paused"


def test_essential_level_forces_deterministic_but_allows():
    g = gov()
    g.degradation.force(DegradationLevel.ESSENTIAL)
    adm = g.admit(EASY_GOAL, EASY_STEPS)
    assert adm.allowed
    assert adm.deterministic
    assert adm.level is DegradationLevel.ESSENTIAL


def test_spend_pressure_degrades_and_caps_tier():
    g = gov(budgets=[ResourceBudget(scope="global", caps={
        Dimension.COST_USD: 1.0, Dimension.MODEL_CALLS: 1000})])
    hard_steps = [Step("filesystem.write", "write"), Step("http.get", "get")]
    first = g.admit("design the strategy", hard_steps)
    assert first.route.tier is ModelTier.MEDIUM  # healthy budget: full demand
    # simulate 90% dollar spend landing in the ledger
    g.ledger("global").record(Dimension.COST_USD, 0.9)
    second = g.admit("design another strategy", hard_steps)
    # pressure 0.9 -> REDUCED level -> tier capped at LOCAL
    assert second.level is DegradationLevel.REDUCED
    assert second.route.tier is ModelTier.LOCAL
    assert any("capped_by_degradation" in r for r in second.route.reasons)


# --------------------------------------------------------------------------- #
# experiment limiter integration
# --------------------------------------------------------------------------- #

def test_repeated_model_experiment_is_limited():
    g = gov(experiment_config={"max_per_window": 2})
    fp = "fp-same-goal"
    a1 = g.admit(EASY_GOAL, EASY_STEPS, fingerprint=fp)
    a2 = g.admit(EASY_GOAL, EASY_STEPS, fingerprint=fp)
    a3 = g.admit(EASY_GOAL, EASY_STEPS, fingerprint=fp)
    assert a1.allowed and a2.allowed
    assert not a3.allowed
    assert a3.reason == "experiment_limit"
    # deterministic routes are never experiment-limited
    g2 = gov(catalog=ModelCatalog(), experiment_config={"max_per_window": 1})
    d1 = g2.admit(EASY_GOAL, EASY_STEPS, fingerprint=fp)
    d2 = g2.admit(EASY_GOAL, EASY_STEPS, fingerprint=fp)
    assert d1.deterministic and d2.deterministic
    assert d2.allowed


def test_experiment_refund_releases_reservations():
    g = gov(experiment_config={"max_per_window": 1})
    fp = "fp-x"
    a1 = g.admit(EASY_GOAL, EASY_STEPS, fingerprint=fp)
    g.record_model_usage(a1, tokens_in=10, tokens_out=5, calls=2)  # settle
    a2 = g.admit(EASY_GOAL, EASY_STEPS, fingerprint=fp)
    assert not a2.allowed
    # a2's reservation was released: held calls back to settled usage only
    assert g.ledger("global").reserved(Dimension.MODEL_CALLS) == 0.0
    assert g.ledger("global").used(Dimension.MODEL_CALLS) == 2.0


# --------------------------------------------------------------------------- #
# scopes and fail-closed configuration
# --------------------------------------------------------------------------- #

def test_unknown_scope_without_default_fails_closed():
    g = gov()
    with pytest.raises(ResourceGovernorError):
        g.admit(EASY_GOAL, EASY_STEPS, scope="nowhere")


def test_default_budget_covers_unknown_scopes():
    g = gov(default_budget=ResourceBudget(scope="global", caps={
        Dimension.MODEL_CALLS: 5}))
    adm = g.admit(EASY_GOAL, EASY_STEPS, scope="goal:42")
    assert adm.allowed
    assert g.ledger("goal:42").cap(Dimension.MODEL_CALLS) == 5


def test_per_goal_budget_isolation():
    g = gov(budgets=[
        ResourceBudget(scope="goal:a", caps={Dimension.MODEL_CALLS: 2}),
        ResourceBudget(scope="goal:b", caps={Dimension.MODEL_CALLS: 100}),
    ])
    a = g.admit(EASY_GOAL, EASY_STEPS, scope="goal:a")
    assert a.allowed and not a.deterministic
    g.record_model_usage(a, tokens_in=10, tokens_out=5, calls=2)
    b = g.admit(EASY_GOAL, EASY_STEPS, scope="goal:b")
    assert b.allowed and not b.deterministic  # goal:b still has budget
    a2 = g.admit(EASY_GOAL, EASY_STEPS, scope="goal:a")
    assert a2.deterministic  # goal:a exhausted -> degrades, doesn't fail


# --------------------------------------------------------------------------- #
# status / observability bounds
# --------------------------------------------------------------------------- #

def test_status_is_bounded_and_json_safe():
    g = gov()
    for i in range(50):
        g.admit(EASY_GOAL, EASY_STEPS)
    status = g.status()
    assert status["admissions"] == 50
    assert len(status["decisions"]) <= 32  # bounded tail
    assert "budgets" in status and "degradation" in status
    import json

    json.dumps(status)  # serializable


def test_retry_seam_passthrough():
    g = gov(retry_config={"max_attempts_per_scope": 1})
    assert g.allow_retry("task:1:step:0").allowed
    assert not g.allow_retry("task:1:step:0").allowed
    assert not g.allow_retry("task:1:step:1", retry_safe=False).allowed


def test_admission_serializes():
    g = gov()
    adm = g.admit(EASY_GOAL, EASY_STEPS)
    import json

    out = adm.to_dict()
    json.dumps(out)
    assert out["allowed"] is True
    assert out["route"]["tier"] == "local"


def test_estimate_is_priced_at_the_routed_tier():
    g = gov()
    cloud_steps = [Step("filesystem.write", "write"), Step("http.get", "get")]
    adm = g.admit("design and optimize the strategy", cloud_steps)
    assert adm.route.tier is ModelTier.MEDIUM
    expected = PRICE_SNAPSHOT.cost_usd(
        "medium", adm.estimate.tokens_in, adm.estimate.tokens_out)
    assert adm.estimate.cost_usd == pytest.approx(expected)
    # LOCAL routing prices at $0 (hardware-backed), not at the placeholder
    local_adm = g.admit(EASY_GOAL, EASY_STEPS)
    assert local_adm.estimate.cost_usd == 0.0
