"""ADR-PENDING D9: degradation levels, hysteresis, operator override."""

from __future__ import annotations

import pytest

from arion.resource.degradation import (
    LEVEL_ACTIONS,
    DegradationConfig,
    DegradationController,
    DegradationLevel,
    PressureSample,
)


def sample(cost_frac: float, **kw) -> PressureSample:
    return PressureSample(budget_fractions={"cost_usd": cost_frac}, **kw)


# --------------------------------------------------------------------------- #
# pressure scoring
# --------------------------------------------------------------------------- #

def test_pressure_score_takes_max_signal():
    s = PressureSample(budget_fractions={"a": 0.2, "b": 0.9},
                       cpu_percent=50.0)
    assert s.score() == pytest.approx(0.9)


def test_pressure_score_refusals_add_small_weight():
    s3 = PressureSample(refusals_recent=3)
    s10 = PressureSample(refusals_recent=10)  # capped at 0.3
    assert s3.score() == pytest.approx(0.15)
    assert s10.score() == pytest.approx(0.3)
    assert s10.score() > s3.score()


def test_empty_sample_is_zero_pressure():
    assert PressureSample().score() == 0.0


# --------------------------------------------------------------------------- #
# level transitions
# --------------------------------------------------------------------------- #

def test_levels_follow_thresholds():
    c = DegradationController()
    assert c.evaluate(sample(0.1)).level is DegradationLevel.FULL
    assert c.evaluate(sample(0.65)).level is DegradationLevel.THROTTLED
    assert c.evaluate(sample(0.85)).level is DegradationLevel.REDUCED
    assert c.evaluate(sample(0.96)).level is DegradationLevel.ESSENTIAL
    # ONE exhausted dimension tops out at ESSENTIAL (1.00 < paused 1.05):
    assert c.evaluate(sample(1.0)).level is DegradationLevel.ESSENTIAL
    # TOTAL exhaustion (two dimensions at cap) crosses into PAUSED
    both = PressureSample(budget_fractions={"cost_usd": 1.0,
                                            "model_calls": 1.0})
    assert c.evaluate(both).level is DegradationLevel.PAUSED


def test_single_exhaustion_never_auto_pauses():
    c = DegradationController()
    d = c.evaluate(PressureSample(budget_fractions={
        "cost_usd": 1.0, "model_calls": 0.99, "tokens_in": 0.5}))
    assert d.level is DegradationLevel.ESSENTIAL


def test_hysteresis_prevents_flapping_on_demotion():
    c = DegradationController(DegradationConfig(throttle_at=0.6,
                                                hysteresis_margin=0.05))
    c.evaluate(sample(0.7))  # -> THROTTLED
    # 0.58 is below throttle_at but only 0.02 below the 0.60 threshold:
    # margin not cleared -> hold at THROTTLED
    d = c.evaluate(sample(0.58))
    assert d.level is DegradationLevel.THROTTLED
    assert any("hysteresis" in r for r in d.reasons)
    # clearly below (0.60 - 0.05 - eps) -> demote
    d = c.evaluate(sample(0.54))
    assert d.level is DegradationLevel.FULL


def test_escalation_has_no_hysteresis_delay():
    c = DegradationController()
    d = c.evaluate(sample(0.99))
    assert d.level is DegradationLevel.ESSENTIAL
    assert d.changed


def test_operator_force_overrides_and_is_visible():
    c = DegradationController()
    c.evaluate(sample(0.1))
    c.force(DegradationLevel.ESSENTIAL)
    d = c.evaluate(sample(0.1))
    assert d.level is DegradationLevel.ESSENTIAL
    assert any("operator_forced" in r for r in d.reasons)
    snap = c.snapshot()
    assert snap["forced"] == "essential"
    assert snap["automatic_level"] == "full"
    c.force(None)
    assert c.evaluate(sample(0.1)).level is DegradationLevel.FULL


def test_force_validates_level():
    c = DegradationController()
    with pytest.raises(ValueError):
        c.force("throttled")  # string, not DegradationLevel


def test_actions_map_covers_every_level():
    for level in DegradationLevel:
        assert level in LEVEL_ACTIONS
    assert LEVEL_ACTIONS[DegradationLevel.FULL] == {}
    assert LEVEL_ACTIONS[DegradationLevel.ESSENTIAL]["model_tier_cap"] is None
    assert LEVEL_ACTIONS[DegradationLevel.PAUSED]["new_admissions"] is False


def test_decision_is_serializable():
    c = DegradationController()
    d = c.evaluate(sample(0.5))
    out = d.to_dict()
    assert out["level"] == "full"
    assert isinstance(out["reasons"], list)


def test_budget_only_mode_ignores_system_signals():
    c = DegradationController(DegradationConfig(system_thresholds=False))
    # cpu 99% alone must NOT degrade when budget is calm
    d = c.evaluate(PressureSample(budget_fractions={"cost_usd": 0.1},
                                  cpu_percent=99.0))
    assert d.level is DegradationLevel.FULL


def test_history_is_bounded():
    c = DegradationController(history_len=4)
    for i in range(10):
        c.evaluate(sample(0.1 + 0.01 * i))
    snap = c.snapshot()
    assert len(snap["history"]) <= 8  # snapshot tail
    # transitions counted, not stored unboundedly
