"""ADR-PENDING D7: retry + experiment limits (bounded, deterministic, windowed)."""

from __future__ import annotations

import pytest

from arion.resource.errors import LimitExceededError
from arion.resource.limits import (
    ExperimentLimiter,
    RetryGovernor,
    enforce_limit,
)


class FakeClock:
    def __init__(self, t: float = 1000.0):
        self.t = t

    def __call__(self) -> float:
        return self.t

    def advance(self, seconds: float) -> None:
        self.t += seconds


# --------------------------------------------------------------------------- #
# RetryGovernor
# --------------------------------------------------------------------------- #

def test_retry_unsafe_actions_are_never_allowed():
    gov = RetryGovernor()
    d = gov.request("task:1:step:0", retry_safe=False)
    assert not d.allowed
    assert d.reason == "not_retry_safe"
    # and no slot was consumed
    assert gov.attempts_in_window("task:1:step:0") == 0


def test_retry_scope_limit():
    clock = FakeClock()
    gov = RetryGovernor(max_attempts_per_scope=3, clock=clock)
    for i in range(3):
        assert gov.request("task:1:step:0", now=clock()).allowed
    d = gov.request("task:1:step:0", now=clock())
    assert not d.allowed
    assert d.reason == "scope_attempt_limit"
    assert d.attempts_used == 3


def test_retry_window_rolls_over():
    clock = FakeClock()
    gov = RetryGovernor(max_attempts_per_scope=2, window_seconds=60.0,
                        clock=clock)
    assert gov.request("s", now=clock()).allowed
    assert gov.request("s", now=clock()).allowed
    assert not gov.request("s", now=clock()).allowed
    clock.advance(61.0)
    assert gov.request("s", now=clock()).allowed  # window rolled


def test_fingerprint_limit_catches_scope_rotation():
    gov = RetryGovernor(max_attempts_per_scope=10,
                        max_attempts_per_fingerprint=2)
    assert gov.request("scope-a", "fp-1").allowed
    assert gov.request("scope-b", "fp-1").allowed  # different scope...
    d = gov.request("scope-c", "fp-1")              # ...same fingerprint
    assert not d.allowed
    assert d.reason == "fingerprint_attempt_limit"


def test_retry_governor_validates_config():
    with pytest.raises(ValueError):
        RetryGovernor(max_attempts_per_scope=0)
    with pytest.raises(ValueError):
        RetryGovernor(window_seconds=0)


def test_retry_snapshot_is_bounded():
    gov = RetryGovernor()
    gov.request("s")
    snap = gov.snapshot()
    assert snap["tracked_scopes"] == 1
    assert snap["denials"] == 0


# --------------------------------------------------------------------------- #
# ExperimentLimiter
# --------------------------------------------------------------------------- #

def test_experiment_limit_per_window():
    clock = FakeClock()
    lim = ExperimentLimiter(max_per_window=2, clock=clock)
    assert lim.note("fp-a", now=clock()).allowed
    assert lim.note("fp-a", now=clock()).allowed
    d = lim.note("fp-a", now=clock())
    assert not d.allowed
    assert d.reason == "experiment_limit"
    assert d.count == 2 and d.limit == 2


def test_experiment_window_roll_resets_counts():
    clock = FakeClock()
    lim = ExperimentLimiter(max_per_window=1, window_seconds=3600.0, clock=clock)
    assert lim.note("fp", now=clock()).allowed
    assert not lim.note("fp", now=clock()).allowed
    clock.advance(3601.0)
    assert lim.note("fp", now=clock()).allowed


def test_experiment_limiter_evicts_oldest_beyond_max_entries():
    lim = ExperimentLimiter(max_per_window=5, max_entries=3)
    for i in range(5):
        lim.note(f"fp-{i}")
    snap = lim.snapshot()
    assert snap["tracked_fingerprints"] == 3
    # oldest entries were evicted; newest survive
    assert lim.count("fp-4") == 1
    assert lim.count("fp-0") == 0


def test_experiment_limiter_reset():
    lim = ExperimentLimiter(max_per_window=1)
    lim.note("fp")
    lim.reset("fp")
    assert lim.count("fp") == 0
    assert lim.note("fp").allowed


def test_experiment_limiter_validates_fingerprint():
    lim = ExperimentLimiter()
    with pytest.raises(ValueError):
        lim.note("")
    with pytest.raises(ValueError):
        lim.note(42)


def test_enforce_limit_helper():
    lim = ExperimentLimiter(max_per_window=1)
    lim.note("fp")
    d = lim.note("fp")
    with pytest.raises(LimitExceededError) as ei:
        enforce_limit(d, "experiment fp")
    assert "experiment_limit" in str(ei.value)


def test_denials_are_counted_not_silent():
    gov = RetryGovernor(max_attempts_per_scope=1)
    gov.request("s")
    gov.request("s")  # denied
    lim = ExperimentLimiter(max_per_window=1)
    lim.note("fp")
    lim.note("fp")  # denied
    assert gov.snapshot()["denials"] == 1
    assert lim.snapshot()["denials"] == 1
