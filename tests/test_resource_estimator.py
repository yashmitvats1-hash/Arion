"""ADR-PENDING D3: task-level resource estimation - deterministic shapes,
conservative unknowns, history blending, difficulty bands."""

from __future__ import annotations

import pytest

from arion.resource.estimator import (
    DEFAULT_STEP_PROFILES,
    EstimateConfig,
    ResourceEstimate,
    assess_difficulty,
    estimate_from_history,
    estimate_plan,
    profile_for,
)
from arion.resource.errors import EstimateError
from arion.resource.pricing import PriceTable


class FakeStep:
    """Minimal step stand-in (the estimator duck-types PlanStep)."""

    def __init__(self, capability: str, action: str, depends_on=None):
        self.capability = capability
        self.action = action
        self.depends_on = depends_on or []


def steps_read(n: int = 4):
    return [FakeStep("filesystem.read", "read") for _ in range(n)]


# --------------------------------------------------------------------------- #
# static estimates
# --------------------------------------------------------------------------- #

def test_estimate_plan_is_deterministic():
    a = estimate_plan(steps_read(4), goal="summarize this repository")
    b = estimate_plan(steps_read(4), goal="summarize this repository")
    assert a.to_dict() == b.to_dict()


def test_estimate_plan_scales_with_steps_and_goal_length():
    small = estimate_plan(steps_read(2), goal="list files")
    large = estimate_plan(steps_read(10), goal="x" * 400)
    assert large.tokens_in > small.tokens_in
    assert large.tokens_out > small.tokens_out
    assert large.storage_bytes >= small.storage_bytes


def test_unknown_capability_is_conservative_not_free():
    known = estimate_plan(steps_read(1), goal="read README.md")
    unknown = estimate_plan([FakeStep("mystery.cap", "do")], goal="read README.md")
    assert unknown.unknown_steps == 1
    # conservative: cpu at least the penalty-adjusted unknown profile
    assert unknown.cpu_seconds > known.cpu_seconds
    # and never a zero-cost pass
    assert unknown.cpu_seconds > 0


def test_mutating_steps_carry_retry_weight():
    read = estimate_plan([FakeStep("filesystem.read", "read")], goal="read a file")
    write = estimate_plan([FakeStep("filesystem.write", "write")], goal="write a file")
    prof_r = DEFAULT_STEP_PROFILES[("filesystem.read", "read")]
    prof_w = DEFAULT_STEP_PROFILES[("filesystem.write", "write")]
    # write's expected attempts exceed read's (mutating retry weight)
    assert prof_w.mutating and not prof_r.mutating
    assert write.cpu_seconds / prof_w.cpu_seconds > read.cpu_seconds / prof_r.cpu_seconds


def test_network_steps_are_counted():
    est = estimate_plan([FakeStep("http.get", "get")] * 3, goal="fetch pages")
    assert est.network_requests == 3
    assert est.network_bytes > 0


def test_reflection_call_included_when_enabled():
    with_refl = estimate_plan(steps_read(1), goal="g", reflection_enabled=True)
    without = estimate_plan(steps_read(1), goal="g", reflection_enabled=False)
    assert with_refl.model_calls == without.model_calls + 1
    assert with_refl.tokens_in > without.tokens_in


def test_pricing_follows_tier():
    cheap = estimate_plan(steps_read(2), goal="g", tier="small")
    pricey = estimate_plan(steps_read(2), goal="g", tier="large")
    assert pricey.cost_usd > cheap.cost_usd > 0
    local = estimate_plan(steps_read(2), goal="g", tier="local")
    assert local.cost_usd == 0.0


def test_price_table_override_changes_cost():
    table = PriceTable.planning_snapshot()
    from arion.resource.pricing import ModelPrice

    table.register(ModelPrice("medium", 100.0, 100.0, note="test override"))
    est = estimate_plan(steps_read(2), goal="g", tier="medium", prices=table)
    # the override wins: cost == tokens * 100/1M, recomputed exactly
    expected = (est.tokens_in + est.tokens_out) * 100.0 / 1_000_000.0
    assert est.cost_usd == pytest.approx(expected)
    assert est.cost_usd > 0.1  # dramatically above snapshot prices


def test_unknown_tier_fails_closed():
    with pytest.raises(KeyError):
        estimate_plan(steps_read(1), goal="g", tier="quantum")


def test_malformed_steps_raise_typed_error():
    with pytest.raises(EstimateError):
        estimate_plan([{"capability": 42, "action": "x"}], goal="g")


def test_dict_steps_are_accepted():
    est = estimate_plan([{"capability": "filesystem.read", "action": "list"}],
                        goal="list root")
    assert est.cpu_seconds > 0


def test_estimate_add_and_scale():
    a = ResourceEstimate(cpu_seconds=1.0, storage_bytes=10, memory_bytes=100)
    b = ResourceEstimate(cpu_seconds=2.0, storage_bytes=5, memory_bytes=50)
    s = a.add(b)
    assert s.cpu_seconds == 3.0
    assert s.storage_bytes == 15
    assert s.memory_bytes == 100  # peak working set = max, not sum
    d = a.scale(2.5)
    assert d.cpu_seconds == 2.5
    assert d.memory_bytes == 250
    with pytest.raises(EstimateError):
        a.scale(-1.0)


# --------------------------------------------------------------------------- #
# history blending
# --------------------------------------------------------------------------- #

def test_history_with_no_records_returns_base_unchanged():
    base = estimate_plan(steps_read(3), goal="g", reflection_enabled=False)
    learned = estimate_from_history([], base=base)
    # no observations -> no learned adjustment; the static estimate is
    # returned untouched (learning only blends MEASURED actions)
    assert learned is base
    empty = estimate_from_history([])
    assert empty.to_dict() == ResourceEstimate().to_dict()


def test_history_blends_measured_costs():
    records = [
        {"capability": "filesystem.read", "action": "read", "attempts": 1,
         "duration_s": 0.5, "status": "completed", "storage_bytes": 1_000_000}
        for _ in range(10)
    ]
    est = estimate_from_history(records)
    static, _known = profile_for("filesystem.read", "read")
    # 10 samples with weight 3: measured dominates (0.5s vs 0.01s static)
    assert est.cpu_seconds > static.cpu_seconds * 10


def test_history_failure_rate_raises_retry_weight():
    records = [
        {"capability": "http.get", "action": "get", "attempts": 2,
         "status": "failed", "duration_s": 1.0}
        for _ in range(10)
    ]
    est = estimate_from_history(records)
    static, _ = profile_for("http.get", "get")
    assert est.cpu_seconds > static.cpu_seconds  # failures inflate attempts


def test_history_rejects_malformed_records():
    with pytest.raises(EstimateError):
        estimate_from_history([{"capability": None, "action": "x"}])


# --------------------------------------------------------------------------- #
# difficulty
# --------------------------------------------------------------------------- #

def test_difficulty_easy_read_only_plan():
    d = assess_difficulty("summarize this repository", steps_read(3))
    assert d.band == "easy"
    assert 0.0 <= d.score <= 1.0


def test_difficulty_hard_mutating_networked_plan():
    steps = ([FakeStep("filesystem.write", "write")] * 6
             + [FakeStep("http.get", "get")] * 2)
    goal = ("design and optimize the deployment strategy for the multi-region "
            "migration, including rollback planning and stakeholder review "
            "scheduling across all affected services")  # > 200 chars
    d = assess_difficulty(goal, steps)
    assert d.band == "hard"
    assert any("mutating_steps" in f for f in d.factors)
    assert any("network_steps" in f for f in d.factors)


def test_difficulty_is_deterministic():
    steps = steps_read(5)
    a = assess_difficulty("compare architectures", steps)
    b = assess_difficulty("compare architectures", steps)
    assert a == b


def test_difficulty_bands_boundaries():
    cfg = EstimateConfig()
    easy = assess_difficulty("list files", steps_read(1), cfg)
    medium = assess_difficulty("read and inspect configs",
                               [FakeStep("git.log", "log")], cfg)
    assert easy.band == "easy"
    assert medium.band in ("easy", "medium")  # git.log alone is not hard
