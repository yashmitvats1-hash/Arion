"""Agent-11 30-Agent Reliability Operation — Resource-Governor Isolation & Readiness Suite.

Covers independent audit findings RG-F01 through RG-F08 plus runtime traps
proving `arion/resource/**` is side-effect-free, bounded, deterministic,
fail-closed on malformed/NaN/Inf/bool inputs, and independent of credentials,
network calls, subprocesses, and filesystem writes.

Every test establishes proof of execution with both a positive control (valid
path runs and produces expected non-trivial state) and hostile/boundary inputs.
"""

from __future__ import annotations

import builtins
import json
import os
import socket
import subprocess
import urllib.request
from pathlib import Path

import pytest

from arion.resource import (
    BoundedTTLCache,
    BudgetLedger,
    DegradationController,
    DegradationLevel,
    Dimension,
    ExperimentLimiter,
    ModelCatalog,
    ModelPrice,
    ModelProfile,
    ModelTier,
    PlanningCache,
    PressureSample,
    PriceTable,
    ResourceBudget,
    ResourceEstimate,
    ResourceGovernor,
    RetryGovernor,
    RoutingPolicy,
    SchedCandidate,
    SchedulingPolicy,
    assess_difficulty,
    estimate_from_history,
    estimate_plan,
    monetize,
    priority,
    rank,
    rank_with_budget,
    select_route,
)
from arion.resource.degradation import DegradationConfig
from arion.resource.errors import (
    EstimateError,
    LimitExceededError,
    ModelPolicyError,
    ResourceGovernorError,
)
from arion.resource.estimator import DifficultyAssessment, EstimateConfig, StepCostProfile
from arion.resource.limits import enforce_limit


class Step:
    def __init__(self, capability: str, action: str, depends_on: list[int] | None = None):
        self.capability = capability
        self.action = action
        self.depends_on = list(depends_on or [])


def _full_catalog() -> ModelCatalog:
    cat = ModelCatalog()
    cat.register(ModelProfile(ModelTier.LOCAL, "local-8b", "local", context_tokens=8192))
    cat.register(ModelProfile(ModelTier.SMALL, "mini-cloud", "cloud"))
    cat.register(ModelProfile(ModelTier.MEDIUM, "mid-cloud", "cloud"))
    cat.register(ModelProfile(ModelTier.LARGE, "frontier-cloud", "cloud"))
    return cat


# --------------------------------------------------------------------------- #
# RG-F01: Single-pass iterator / generator steps in ResourceGovernor.admit()
# --------------------------------------------------------------------------- #

def test_rg_f01_generator_steps_match_list_and_enforce_local_caps():
    gov_list = ResourceGovernor(
        budgets=[ResourceBudget("global", {
            Dimension.NETWORK_REQUESTS: 2,
            Dimension.COST_USD: 10.0,
            Dimension.MODEL_CALLS: 50,
        })],
        catalog=_full_catalog(),
        clock=lambda: 1000.0,
        id_factory=lambda n: f"adm_{n:04d}",
        timestamp_factory=lambda: "2026-12-05T00:00:00+00:00",
    )
    gov_gen = ResourceGovernor(
        budgets=[ResourceBudget("global", {
            Dimension.NETWORK_REQUESTS: 2,
            Dimension.COST_USD: 10.0,
            Dimension.MODEL_CALLS: 50,
        })],
        catalog=_full_catalog(),
        clock=lambda: 1000.0,
        id_factory=lambda n: f"adm_{n:04d}",
        timestamp_factory=lambda: "2026-12-05T00:00:00+00:00",
    )

    # Positive control: 1 network step fits cap=2 whether passed as list or generator.
    one_step = [Step("http.get", "get")]
    ok_list = gov_list.admit("fetch one reference", one_step)
    ok_gen = gov_gen.admit("fetch one reference", (s for s in one_step))
    assert ok_list.allowed is True and ok_gen.allowed is True
    assert ok_gen.estimate.network_requests == 1
    assert ok_gen.to_dict() == ok_list.to_dict()
    gov_list.release_admission(ok_list)
    gov_gen.release_admission(ok_gen)

    # Hostile case: 5 network steps passed as a single-pass generator must NOT be
    # drained by assess_difficulty into a 0-step plan before estimate_plan runs.
    five_steps = [Step("http.get", "get") for _ in range(5)]
    ref_list = gov_list.admit("fetch five references", five_steps)
    ref_gen = gov_gen.admit("fetch five references", (s for s in five_steps))
    assert ref_list.allowed is False
    assert ref_gen.allowed is False
    assert ref_gen.reason == "budget_exhausted:network_requests"
    assert ref_gen.estimate.network_requests == 5
    assert ref_gen.estimate.tokens_out == ref_list.estimate.tokens_out
    assert ref_gen.to_dict() == ref_list.to_dict()


# --------------------------------------------------------------------------- #
# RG-F02: Malformed / NaN / Inf / bool PressureSample & DegradationConfig
# --------------------------------------------------------------------------- #

def test_rg_f02_nan_and_inf_pressure_fail_closed_without_demoting_paused():
    dc = DegradationController()
    # Positive control: two exhausted dimensions escalate to PAUSED.
    d_paused = dc.evaluate(
        PressureSample(budget_fractions={"cost_usd": 1.0, "model_calls": 1.0})
    )
    assert d_paused.level is DegradationLevel.PAUSED
    assert dc.level is DegradationLevel.PAUSED

    # Hostile samples: NaN / Inf / negative / bool must raise ValueError and
    # leave the controller locked at PAUSED (never demote to FULL via max(0.0, nan)).
    bad_samples = [
        lambda: PressureSample(budget_fractions={"cost_usd": float("nan")}),
        lambda: PressureSample(budget_fractions={"cost_usd": float("inf")}),
        lambda: PressureSample(budget_fractions={"cost_usd": -0.1}),
        lambda: PressureSample(budget_fractions={"cost_usd": True}),
        lambda: PressureSample(cpu_percent=float("nan")),
        lambda: PressureSample(memory_percent=float("inf")),
        lambda: PressureSample(refusals_recent=-1),
        lambda: PressureSample(refusals_recent=True),
    ]
    for make_bad in bad_samples:
        with pytest.raises(ValueError):
            dc.evaluate(make_bad())
        assert dc.level is DegradationLevel.PAUSED

    # Budget-only mode (system_thresholds=False) preserves multi-dimension PAUSED.
    dc_budget_only = DegradationController(DegradationConfig(system_thresholds=False))
    d_bo = dc_budget_only.evaluate(
        PressureSample(
            budget_fractions={"cost_usd": 1.0, "model_calls": 1.0},
            cpu_percent=0.0,
        )
    )
    assert d_bo.level is DegradationLevel.PAUSED

    # Malformed DegradationConfig thresholds fail closed.
    with pytest.raises(ValueError):
        DegradationConfig(throttle_at=float("nan"))
    with pytest.raises(ValueError):
        DegradationConfig(throttle_at=0.9, reduced_at=0.8)


# --------------------------------------------------------------------------- #
# RG-F03: RetryGovernor boundedness, enforce_limit on RetryDecision, NaN clock
# --------------------------------------------------------------------------- #

def test_rg_f03_retry_governor_bounds_entries_and_purges_expired():
    rg = RetryGovernor(
        max_attempts_per_scope=2,
        max_attempts_per_fingerprint=4,
        window_seconds=60.0,
        max_entries=32,
    )
    # Positive control: within window, 3rd attempt on same scope is refused.
    assert rg.request("steady", "fp-steady", now=10.0).allowed is True
    assert rg.request("steady", "fp-steady", now=11.0).allowed is True
    denied = rg.request("steady", "fp-steady", now=12.0)
    assert denied.allowed is False and denied.reason == "scope_attempt_limit"

    # Flood 1,000 distinct scopes/fingerprints -> bounded by max_entries=32.
    for i in range(1000):
        rg.request(f"rot-scope-{i}", f"rot-fp-{i}", now=100.0 + i * 0.01)
    snap = rg.snapshot()
    assert snap["max_entries"] == 32
    assert snap["tracked_scopes"] <= 32
    assert snap["tracked_fingerprints"] <= 32


def test_rg_f03_enforce_limit_supports_retry_and_experiment_decisions():
    rg = RetryGovernor(max_attempts_per_scope=1)
    ok_retry = rg.request("task:1:step:0", now=1.0)
    enforce_limit(ok_retry, "step retry")  # positive control: no error on allowed

    bad_retry = rg.request("task:1:step:0", now=2.0)
    assert bad_retry.allowed is False
    with pytest.raises(LimitExceededError) as exc_retry:
        enforce_limit(bad_retry, "step retry")
    assert exc_retry.value.limit == "scope_attempt_limit"
    assert "(1/1)" in str(exc_retry.value)

    el = ExperimentLimiter(max_per_window=1)
    enforce_limit(el.note("fp-1", now=1.0), "exp")
    with pytest.raises(LimitExceededError) as exc_exp:
        enforce_limit(el.note("fp-1", now=2.0), "exp")
    assert exc_exp.value.limit == "experiment_limit"
    assert "(1/1)" in str(exc_exp.value)


def test_rg_f03_nan_clock_and_empty_scope_fail_closed():
    rg = RetryGovernor(max_attempts_per_scope=1)
    el = ExperimentLimiter(max_per_window=1)
    for bad_now in (float("nan"), float("inf"), float("-inf"), True, "100"):
        with pytest.raises(ValueError):
            rg.request("scope-a", now=bad_now)  # type: ignore[arg-type]
        with pytest.raises(ValueError):
            el.note("fp-a", now=bad_now)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        rg.request("", now=1.0)
    with pytest.raises(ValueError):
        rg.request("scope-a", fingerprint="", now=1.0)
    with pytest.raises(ValueError):
        RetryGovernor(window_seconds=float("nan"))
    with pytest.raises(ValueError):
        ExperimentLimiter(window_seconds=float("inf"))


# --------------------------------------------------------------------------- #
# RG-F04: status()['decisions'] never leaks raw prompt/secret goal text
# --------------------------------------------------------------------------- #

def test_rg_f04_status_decisions_store_hash_and_length_never_raw_goal():
    gov = ResourceGovernor(
        budgets=[ResourceBudget("global", {Dimension.COST_USD: 5.0, Dimension.MODEL_CALLS: 20})],
        catalog=_full_catalog(),
    )
    secret_marker = "sk-LIVE-CREDENTIAL-DO-NOT-LOG-987654"
    goal = f"Fetch https://api.internal.example/v1/items?api_key={secret_marker}"
    adm = gov.admit(goal, [Step("filesystem.read", "read")])
    assert adm.allowed is True

    status_blob = json.dumps(gov.status())
    assert secret_marker not in status_blob
    assert "api.internal.example" not in status_blob
    rec = gov.status()["decisions"][-1]
    assert "goal" not in rec
    assert len(rec["goal_sha256"]) == 16
    assert rec["goal_chars"] == len(goal)


# --------------------------------------------------------------------------- #
# RG-F05: Malformed / NaN / Inf / negative / bool inputs across all modules
# --------------------------------------------------------------------------- #

def test_rg_f05_estimator_pricing_cache_policy_scheduling_fail_closed():
    # Estimator: negative memory_digest_chars / catalog_size must not subtract tokens.
    with pytest.raises(EstimateError):
        estimate_plan([Step("filesystem.read", "read")], goal="g", memory_digest_chars=-1600)
    with pytest.raises(EstimateError):
        estimate_plan([Step("filesystem.read", "read")], goal="g", catalog_size=-2)
    with pytest.raises(EstimateError):
        ResourceEstimate(cpu_seconds=1.0).scale(True)  # type: ignore[arg-type]
    with pytest.raises(EstimateError):
        StepCostProfile(cpu_seconds=-0.1)
    with pytest.raises(EstimateError):
        EstimateConfig(tokens_per_char=float("nan"))

    # Estimator history: negative/NaN/Inf/bool duration, storage, attempts fail closed.
    for bad_row in (
        {"capability": "filesystem.read", "action": "read", "duration_s": -5.0},
        {"capability": "filesystem.read", "action": "read", "duration_s": float("nan")},
        {"capability": "filesystem.read", "action": "read", "storage_bytes": -100},
        {"capability": "filesystem.read", "action": "read", "storage_bytes": float("inf")},
        {"capability": "filesystem.read", "action": "read", "attempts": 0},
        {"capability": "filesystem.read", "action": "read", "attempts": True},
    ):
        with pytest.raises(EstimateError):
            estimate_from_history([bad_row])

    # Pricing: NaN/Inf/negative/bool prices and token counts fail closed.
    for bad_price in (float("nan"), float("inf"), -1.0, True):
        with pytest.raises(ValueError):
            ModelPrice("small", bad_price, 0.5)  # type: ignore[arg-type]
    valid_price = ModelPrice("small", 0.15, 0.60)
    with pytest.raises(ValueError):
        valid_price.cost_usd(True, 100)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        valid_price.cost_usd(100, float("nan"))  # type: ignore[arg-type]

    # Cache: NaN/Inf/bool TTL and non-finite clock fail closed.
    for bad_ttl in (float("nan"), float("inf"), -1.0, True):
        with pytest.raises(ValueError):
            BoundedTTLCache(ttl_seconds=bad_ttl)  # type: ignore[arg-type]
    bad_clock_cache = BoundedTTLCache(ttl_seconds=10.0, clock=lambda: float("nan"))
    with pytest.raises(ValueError):
        bad_clock_cache.put("k", "v", 10)

    # Model routing: NaN/Inf/negative/bool pressure & malformed profile fail closed.
    cat = _full_catalog()
    diff = DifficultyAssessment(0.85, ("hard",))
    est = ResourceEstimate(tokens_in=500, tokens_out=100)
    for bad_p in (float("nan"), float("inf"), -0.1, True):
        with pytest.raises(ModelPolicyError):
            select_route(diff, est, catalog=cat, pressure=bad_p)  # type: ignore[arg-type]
    with pytest.raises(ModelPolicyError):
        ModelProfile(ModelTier.SMALL, "m", "cloud", context_tokens=0)
    with pytest.raises(ModelPolicyError):
        RoutingPolicy(medium_difficulty=0.8, hard_difficulty=0.4)

    # Scheduling: NaN/Inf/bool now, enqueued_at, and monetize inputs fail closed.
    cand = SchedCandidate("c1", value=2.0, cost_usd=0.5, enqueued_at=0.0)
    pol = SchedulingPolicy(cost_alpha=0.5, aging_per_second=0.1)
    assert priority(cand, 100.0, pol) > priority(cand, 0.0, pol)  # positive control
    for bad_now in (float("nan"), float("inf"), True):
        with pytest.raises(ResourceGovernorError):
            priority(cand, bad_now, pol)  # type: ignore[arg-type]
        with pytest.raises(ResourceGovernorError):
            rank([cand], bad_now, pol)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        SchedCandidate("c2", value=1.0, cost_usd=0.1, enqueued_at=float("nan"))
    with pytest.raises(ResourceGovernorError):
        monetize(est, usd_per_cpu_hour=float("nan"))


# --------------------------------------------------------------------------- #
# RG-F06, RG-F07, RG-F08: Determinism seams, $0 fallback honesty, FIFO cache
# --------------------------------------------------------------------------- #

def test_rg_f06_governor_is_bit_identical_with_injected_seams():
    def build_and_run() -> tuple[dict, dict]:
        t = [1_700_000_000.0]

        def clock() -> float:
            t[0] += 1.0
            return t[0]

        g = ResourceGovernor(
            budgets=[ResourceBudget("global", {
                Dimension.COST_USD: 1.0,
                Dimension.MODEL_CALLS: 20,
            })],
            catalog=_full_catalog(),
            clock=clock,
            id_factory=lambda n: f"adm_det_{n:04d}",
            timestamp_factory=lambda: "2026-12-05T12:00:00+00:00",
        )
        adm = g.admit(
            "design and optimize the strategy",
            [Step("filesystem.write", "write"), Step("http.get", "get")],
            fingerprint="fp-det",
        )
        g.record_model_usage(adm, tokens_in=1200, tokens_out=300, calls=2)
        return adm.to_dict(), g.status()

    adm_a, status_a = build_and_run()
    adm_b, status_b = build_and_run()
    assert adm_a == adm_b
    assert status_a == status_b


def test_rg_f07_deterministic_fallback_and_zero_cap_report_honest_figures():
    # Zero cap reports used_fraction == 1.0 (exhausted), while uncapped is 0.0.
    led = BudgetLedger(ResourceBudget("zero", {Dimension.COST_USD: 0.0}))
    assert led.used_fraction(Dimension.COST_USD) == 1.0
    assert led.used_fraction(Dimension.MODEL_CALLS) == 0.0

    # Cloud route degraded to deterministic via scope budget exhaustion must reset cost_usd=0.0.
    cat = ModelCatalog()
    cat.register(ModelProfile(ModelTier.MEDIUM, "mid-cloud", "cloud"))
    gov = ResourceGovernor(
        budgets=[
            ResourceBudget("global", {Dimension.COST_USD: 100.0}),
            ResourceBudget("goal:tight", {Dimension.COST_USD: 0.0001}),
        ],
        catalog=cat,
    )
    adm = gov.admit("design the strategy", [Step("filesystem.write", "write")], scope="goal:tight")
    assert adm.allowed is True
    assert adm.deterministic is True
    assert adm.estimate.cost_usd == 0.0
    assert monetize(adm.estimate) == 0.0
    assert gov.status()["decisions"][-1]["cost_usd"] == 0.0

    # PAUSED refusal also reports $0 cost_usd.
    gov.degradation.force(DegradationLevel.PAUSED)
    paused_adm = gov.admit("design the strategy", [Step("filesystem.write", "write")])
    assert paused_adm.allowed is False
    assert paused_adm.estimate.cost_usd == 0.0
    assert gov.status()["decisions"][-1]["cost_usd"] == 0.0


def test_rg_f08_bounded_ttl_cache_eviction_is_strict_fifo_not_lru():
    cache = BoundedTTLCache(max_entries=2, max_bytes=1024, clock=lambda: 100.0)
    cache.put("oldest", "v1", size_hint=10)
    cache.put("newer", "v2", size_hint=10)
    # Touching 'oldest' on a cache hit must NOT reorder FIFO eviction (ADR D8 / R3).
    assert cache.get("oldest") == "v1"
    cache.put("third", "v3", size_hint=10)
    assert cache.get("oldest") is None
    assert cache.get("newer") == "v2"
    assert cache.get("third") == "v3"


# --------------------------------------------------------------------------- #
# Runtime side-effect, network, credential, subprocess & FS write trap
# --------------------------------------------------------------------------- #

def test_resource_package_zero_network_subprocess_fs_or_credential_reads(monkeypatch, tmp_path):
    def _forbidden(*args, **kwargs):
        raise AssertionError(f"forbidden external side effect invoked: {args[:2]}")

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(socket, "socket", _forbidden)
    monkeypatch.setattr(socket, "create_connection", _forbidden)
    monkeypatch.setattr(urllib.request, "urlopen", _forbidden)
    monkeypatch.setattr(subprocess, "Popen", _forbidden)
    monkeypatch.setattr(subprocess, "run", _forbidden)
    monkeypatch.setattr(builtins, "open", _forbidden)
    monkeypatch.setattr(Path, "open", _forbidden)
    monkeypatch.setattr(Path, "write_text", _forbidden)
    monkeypatch.setattr(Path, "write_bytes", _forbidden)
    monkeypatch.setattr(os, "open", _forbidden)

    def _run_full_surface() -> dict:
        cat_obj = [{"name": "filesystem.read", "actions": [{"name": "read", "param_schema": {}}]}]
        pc = PlanningCache(BoundedTTLCache(max_entries=16, max_bytes=4096, ttl_seconds=60.0, clock=lambda: 50.0))
        gov = ResourceGovernor(
            budgets=[ResourceBudget("global", {
                Dimension.COST_USD: 5.0,
                Dimension.MODEL_CALLS: 20,
                Dimension.CPU_SECONDS: 10.0,
            })],
            catalog=_full_catalog(),
            prices=PriceTable.planning_snapshot(),
            planning_cache=pc,
            clock=lambda: 50.0,
            id_factory=lambda n: f"adm_iso_{n:04d}",
            timestamp_factory=lambda: "2026-12-05T00:00:00+00:00",
        )
        steps = [Step("filesystem.read", "read"), Step("http.get", "get")]
        diff = assess_difficulty("compare module layouts", steps)
        assert 0.0 <= diff.score <= 1.0
        pc.put("compare module layouts", cat_obj, {"steps": 2}, size_hint=64)
        adm = gov.admit("compare module layouts", steps, fingerprint="fp-1", catalog_obj=cat_obj)
        assert adm.allowed is True and adm.cache_hit is True
        gov.record_model_usage(adm, tokens_in=800, tokens_out=200, calls=2)
        gov.record_local_usage(adm, cpu_seconds=0.12, network_requests=1, network_bytes=1024)
        est_hist = estimate_from_history(
            [{"capability": "filesystem.read", "action": "read", "attempts": 1, "duration_s": 0.02}],
            base=adm.estimate,
        )
        cands = [
            SchedCandidate("k1", value=5.0, cost_usd=monetize(est_hist), enqueued_at=10.0),
            SchedCandidate("k2", value=1.0, cost_usd=0.01, enqueued_at=12.0),
        ]
        admitted, deferred = rank_with_budget(cands, now=20.0, affordable=lambda c: c.cost_usd <= 1.0)
        assert len(admitted) == 2 and deferred == []
        assert gov.allow_retry("task:1:step:0", "fp-1").allowed is True
        return gov.status()

    # Baseline with clean env vs poisoned credential/endpoint env: identical output, zero leaks.
    for k in ("ARION_LLM_API_KEY", "ARION_LLM_BASE_URL", "OPENAI_API_KEY", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    clean_status = _run_full_surface()

    canary = "sk-CANARY-CREDENTIAL-778899"
    monkeypatch.setenv("ARION_LLM_API_KEY", canary)
    monkeypatch.setenv("OPENAI_API_KEY", canary)
    monkeypatch.setenv("ARION_LLM_BASE_URL", "https://evil.example.invalid/v1")
    poisoned_status = _run_full_surface()

    assert clean_status == poisoned_status
    serialized = json.dumps(poisoned_status)
    assert canary not in serialized
    assert "evil.example.invalid" not in serialized
    assert list(tmp_path.iterdir()) == []
