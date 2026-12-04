"""ROUND 3 — Agent-11 resource-governor validation suite.

Directive: "ARION — ROUND 3" Agent-11 required work items 5-10. This suite
VALIDATES the frozen ``arion/resource/`` reference implementation against
the shared acceptance contract:

  #5  budget reservation / commit / release / overshoot handling
      -> test_budget_* (accounting exactness, overshoot semantics,
         single-use reservation state machine, malformed amounts,
         uncapped dims, registry in-flight protection, record atomicity)
  #6  concurrent reservations + accounting consistency
      -> test_concurrent_* (reserve/commit/release storm with a FIXED
         seed, double-settle race, registry get race)
  #7  unknown capability costs, malformed estimates, zero-cost assumptions
      -> test_unknown_capability_*, test_malformed_*, test_zero_cost_*,
         test_history_*
  #8  graceful degradation, scheduling, retry limits, starvation
      -> test_degradation_*, test_retry_*, test_experiment_*,
         test_rank_with_budget_*, test_no_permanent_starvation_*
  #9  refused/unexecuted work is never recorded as successful work
      -> test_refused_*, test_paused_*, test_settlement_overshoot_*,
         test_release_admission_*
  #10 resource limits can never authorize actions
      -> test_policy_decision_independent_of_governor_state,
         test_admission_carries_no_authorization_fields,
         test_force_is_operational_not_permission,
         test_package_imports_no_engine_memory_or_authz,
         test_package_performs_no_io

Methodology: deterministic — fixed seeds for every random draw, fixed
clocks, synthetic plans, simulated prices (NEVER real-provider costs).
No LLM, no network, no engine wiring (the package is pure logic by design,
ADR-008). Tests import engine-side types ONLY to prove non-interference
from the outside (the package itself imports none of them — asserted by
test_package_imports_no_engine_memory_or_authz).
"""

from __future__ import annotations

import ast
import math
import random
import sys
import threading
from pathlib import Path

import pytest

from arion.resource.budget import (
    BudgetLedger,
    BudgetRegistry,
    Dimension,
    ResourceBudget,
)
from arion.resource.degradation import (
    DegradationController,
    DegradationLevel,
    PressureSample,
)
from arion.resource.errors import BudgetExhaustedError, EstimateError
from arion.resource.estimator import (
    UNKNOWN_PROFILE,
    estimate_from_history,
    estimate_plan,
    profile_for,
)
from arion.resource.governor import ResourceGovernor
from arion.resource.limits import ExperimentLimiter, RetryGovernor
from arion.resource.model_policy import ModelCatalog, ModelProfile, ModelTier
from arion.resource.pricing import PriceTable
from arion.resource.scheduling import SchedCandidate, rank_with_budget

PRICE_SNAPSHOT = PriceTable.planning_snapshot()
FS = "filesystem:path"


class Step:
    """Synthetic plan step (same shape the governor tests use)."""

    def __init__(self, capability: str, action: str, params=None):
        self.capability = capability
        self.action = action
        self.depends_on = []
        if params is not None:
            self.params = params


def budget(**caps) -> ResourceBudget:
    dims = {
        Dimension.COST_USD: caps.get("cost", 1.0),
        Dimension.MODEL_CALLS: caps.get("calls", 10.0),
    }
    if caps.get("cpu") is not None:
        dims[Dimension.CPU_SECONDS] = caps["cpu"]
    if caps.get("tokens_in") is not None:
        dims[Dimension.TOKENS_IN] = caps["tokens_in"]
    return ResourceBudget(scope=caps.get("scope", "global"), caps=dims)


def make_catalog() -> ModelCatalog:
    cat = ModelCatalog()
    cat.register(ModelProfile(ModelTier.LOCAL, "local-8b", "local"))
    cat.register(ModelProfile(ModelTier.MEDIUM, "mid", "cloud"))
    return cat


def gov(**kw) -> ResourceGovernor:
    kw.setdefault("budgets", [budget()])
    kw.setdefault("catalog", make_catalog())
    return ResourceGovernor(**kw)


EASY_STEPS = [Step("filesystem.read", "read") for _ in range(2)]
EASY_GOAL = "summarize this repository"


# ---------------------------------------------------------------------------
# #5 — budget reservation / commit / release / overshoot
# ---------------------------------------------------------------------------

def test_budget_reserve_commit_release_accounting_is_exact():
    led = BudgetLedger(ResourceBudget(scope="s", caps={Dimension.CPU_SECONDS: 100}))
    r1 = led.reserve(Dimension.CPU_SECONDS, 30)
    assert led.reserved(Dimension.CPU_SECONDS) == 30
    led.commit(r1, 12)
    assert led.used(Dimension.CPU_SECONDS) == 12
    assert led.reserved(Dimension.CPU_SECONDS) == 0
    r2 = led.reserve(Dimension.CPU_SECONDS, 30)
    led.release(r2)
    assert led.used(Dimension.CPU_SECONDS) == 12
    assert led.reserved(Dimension.CPU_SECONDS) == 0


def test_budget_overshoot_beyond_hold_within_cap_is_recorded_as_fact():
    # The HOLD is an admission estimate; the CAP is the invariant. An
    # actual spend above the hold but within the cap is truth and must be
    # recorded (refusing it would lose accounting).
    led = BudgetLedger(ResourceBudget(scope="s", caps={Dimension.CPU_SECONDS: 100}))
    r = led.reserve(Dimension.CPU_SECONDS, 10)
    led.commit(r, 50)
    assert led.used(Dimension.CPU_SECONDS) == 50


def test_budget_overshoot_beyond_cap_is_typed_refusal_reservation_stays_pending():
    led = BudgetLedger(ResourceBudget(scope="s", caps={Dimension.CPU_SECONDS: 20}))
    r = led.reserve(Dimension.CPU_SECONDS, 10)
    with pytest.raises(BudgetExhaustedError) as exc:
        led.commit(r, 25)  # 0 + 25 > 20
    assert exc.value.dimension == "cpu_seconds"
    assert r.state.value == "pending"          # caller can still release
    assert led.used(Dimension.CPU_SECONDS) == 0
    assert led.reserved(Dimension.CPU_SECONDS) == 10
    led.release(r)
    assert led.reserved(Dimension.CPU_SECONDS) == 0
    assert led.refusals(Dimension.CPU_SECONDS) == 1


def test_budget_reservation_state_machine_is_single_use():
    led = BudgetLedger(ResourceBudget(scope="s", caps={Dimension.MODEL_CALLS: 10}))
    r = led.reserve(Dimension.MODEL_CALLS, 2)
    led.commit(r, 2)
    with pytest.raises(BudgetExhaustedError):  # double commit
        led.commit(r, 2)
    with pytest.raises(BudgetExhaustedError):  # release of committed is a
        led.release(r)                         # typed error, never silent
    # releasing an already-RELEASED reservation is the documented no-op:
    r2 = led.reserve(Dimension.MODEL_CALLS, 1)
    led.release(r2)
    led.release(r2)
    assert led.used(Dimension.MODEL_CALLS) == 2
    assert led.reserved(Dimension.MODEL_CALLS) == 0


def test_budget_exact_cap_boundary_and_remaining_clamp():
    led = BudgetLedger(ResourceBudget(scope="s", caps={Dimension.COST_USD: 100}))
    r60 = led.reserve(Dimension.COST_USD, 60)
    r40 = led.reserve(Dimension.COST_USD, 40)
    with pytest.raises(BudgetExhaustedError):
        led.reserve(Dimension.COST_USD, 0.001)
    assert led.remaining(Dimension.COST_USD) == 0  # clamped at zero
    led.commit(r60, 60)
    led.commit(r40, 40)
    assert led.used(Dimension.COST_USD) == 100.0
    assert led.remaining(Dimension.COST_USD) == 0
    with pytest.raises(BudgetExhaustedError):
        led.reserve(Dimension.COST_USD, 1.0)


def test_budget_malformed_amounts_never_mutate_the_ledger():
    led = BudgetLedger(ResourceBudget(scope="s", caps={Dimension.CPU_SECONDS: 100}))
    bad_values = [float("nan"), float("inf"), float("-inf"), -1.0, True, "5", None]
    for bad in bad_values:
        with pytest.raises(ValueError):
            led.reserve(Dimension.CPU_SECONDS, bad)
        assert led.used(Dimension.CPU_SECONDS) == 0
        assert led.reserved(Dimension.CPU_SECONDS) == 0
        assert led.refusals(Dimension.CPU_SECONDS) == 0
    r = led.reserve(Dimension.CPU_SECONDS, 5)
    for bad in bad_values:
        with pytest.raises(ValueError):
            led.commit(r, bad)
    assert r.state.value == "pending"  # malformed commit never settles
    led.release(r)
    assert led.reserved(Dimension.CPU_SECONDS) == 0


def test_budget_uncapped_dimension_tracks_unbounded():
    led = BudgetLedger(ResourceBudget(scope="s", caps={}))
    r = led.reserve(Dimension.CPU_SECONDS, 10**9)
    led.commit(r, 10**9)
    assert math.isinf(led.remaining(Dimension.CPU_SECONDS))
    assert led.used_fraction(Dimension.CPU_SECONDS) == 0.0


def test_budget_registry_never_evicts_inflight_scope():
    reg = BudgetRegistry(max_scopes=2)
    a = reg.get(ResourceBudget(scope="a", caps={Dimension.CPU_SECONDS: 10}))
    hold = a.reserve(Dimension.CPU_SECONDS, 5)  # pending hold => in flight
    reg.get(ResourceBudget(scope="b", caps={}))
    reg.get(ResourceBudget(scope="c", caps={}))
    assert reg.ledger("a") is a          # never evicted while in flight
    assert reg.ledger("b") is None       # idle scope evicted (FIFO, a blocked)
    a.release(hold)                      # 'a' now settled -> evictable
    reg.get(ResourceBudget(scope="d", caps={}))  # triggers the next eviction
    assert reg.ledger("a") is None       # FIFO victim once in-flight


def test_budget_record_is_atomic_reserve_plus_commit():
    led = BudgetLedger(ResourceBudget(scope="s", caps={Dimension.COST_USD: 100}))
    led.record(Dimension.COST_USD, 20)
    assert led.used(Dimension.COST_USD) == 20
    assert led.reserved(Dimension.COST_USD) == 0
    with pytest.raises(BudgetExhaustedError):
        led.record(Dimension.COST_USD, 90)  # 20 + 90 > 100
    assert led.used(Dimension.COST_USD) == 20
    assert led.reserved(Dimension.COST_USD) == 0  # no partial state


# ---------------------------------------------------------------------------
# #6 — concurrent reservations and accounting consistency (FIXED SEEDS)
# ---------------------------------------------------------------------------

def test_concurrent_reserve_commit_release_storm_never_exceeds_cap():
    cap = 5000.0
    led = BudgetLedger(ResourceBudget(scope="storm",
                                      caps={Dimension.CPU_SECONDS: cap}))
    committed: list[float] = []
    lock = threading.Lock()

    def worker(tid: int) -> None:
        rng = random.Random(20261204 + tid)  # fixed seed per worker
        local: list[float] = []
        for _ in range(200):
            amount = rng.uniform(0.5, 25.0)
            try:
                res = led.reserve(Dimension.CPU_SECONDS, amount)
            except BudgetExhaustedError:
                continue  # refusal is a normal outcome, never corruption
            try:
                actual = rng.uniform(0.1, amount * 1.5)  # may overshoot hold
                led.commit(res, actual)
                local.append(actual)
            except BudgetExhaustedError:
                led.release(res)  # caller settles the refusal explicitly
        with lock:
            committed.extend(local)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=60)
    assert not any(t.is_alive() for t in threads)

    used = led.used(Dimension.CPU_SECONDS)
    assert used <= cap + 1e-9, "cap breached under concurrency"
    assert used == pytest.approx(sum(committed), rel=1e-9, abs=1e-6), \
        "usage must equal the sum of committed actuals exactly"
    assert led.reserved(Dimension.CPU_SECONDS) == 0.0, "no hold may leak"
    assert len(committed) > 50, "the storm must actually commit work"


def test_concurrent_double_settle_of_one_reservation_succeeds_exactly_once():
    led = BudgetLedger(ResourceBudget(scope="s", caps={Dimension.MODEL_CALLS: 100}))
    res = led.reserve(Dimension.MODEL_CALLS, 2)
    outcomes: list[str] = []
    barrier = threading.Barrier(4)

    def try_commit() -> None:
        barrier.wait(timeout=10)
        try:
            led.commit(res, 2.0)
            outcomes.append("ok")
        except BudgetExhaustedError:
            outcomes.append("refused")

    threads = [threading.Thread(target=try_commit) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=30)
    assert outcomes.count("ok") == 1
    assert led.used(Dimension.MODEL_CALLS) == 2.0


def test_concurrent_registry_get_returns_the_same_ledger():
    reg = BudgetRegistry(max_scopes=16)
    b = ResourceBudget(scope="global", caps={Dimension.CPU_SECONDS: 1000})
    seen: list[int] = []
    lock = threading.Lock()

    def grab() -> None:
        led = reg.get(b)
        with lock:
            seen.append(id(led))

    threads = [threading.Thread(target=grab) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=30)
    assert len(set(seen)) == 1
    assert len(reg) == 1


# ---------------------------------------------------------------------------
# #7 — unknown capability costs, malformed estimates, zero-cost assumptions
# ---------------------------------------------------------------------------

def test_unknown_capability_gets_conservative_unknown_profile():
    profile, known = profile_for("nonexistent.capability", "read")
    assert not known
    assert profile is UNKNOWN_PROFILE
    assert profile.cpu_seconds > 0, "unknown work is never a free pass"
    assert profile_for("filesystem.read", "read")[1] is True


def test_estimate_of_unknown_capability_is_finite_and_non_negative():
    est = estimate_plan(
        [Step("nonexistent.capability", "read")],
        goal="g", tier="medium", prices=PRICE_SNAPSHOT,
    )
    assert math.isfinite(est.cost_usd) and est.cost_usd >= 0
    assert est.tokens_in >= 0 and est.model_calls >= 1


def test_malformed_step_params_fail_typed_or_stay_sane():
    weird = [
        Step("filesystem.read", "read", params={"path": None}),
        Step("filesystem.read", "read", params={"path": 10**15}),
        Step("filesystem.read", "read", params={"path": "x" * 5000}),
        Step("", ""),
    ]
    for step in weird:
        try:
            est = estimate_plan([step], goal="g", tier="medium",
                                prices=PRICE_SNAPSHOT)
        except EstimateError:
            continue  # fail-closed typed refusal is acceptable
        assert math.isfinite(est.cost_usd) and est.cost_usd >= 0
        assert est.tokens_in >= 0


def test_history_blend_empty_returns_static_base_and_garbage_is_typed():
    from arion.resource.estimator import ResourceEstimate
    base = ResourceEstimate(tokens_in=100.0, tokens_out=50.0, model_calls=2.0,
                            cpu_seconds=1.0, memory_bytes=1024,
                            storage_bytes=0, network_requests=0,
                            network_bytes=0, cost_usd=0.01)
    assert estimate_from_history([], base=base).to_dict() == base.to_dict()
    for garbage in (
        [{"capability": 5, "action": "read"}],
        [{"capability": "filesystem.read", "action": None}],
        [{"capability": "filesystem.read", "action": "read", "attempts": -3}],
    ):
        try:
            est = estimate_from_history(garbage, base=base)
        except EstimateError:
            continue
        assert math.isfinite(est.cost_usd) and est.cost_usd >= 0


def test_zero_cost_local_tier_and_zero_reservations_are_clean():
    assert PRICE_SNAPSHOT.cost_usd("local", 1000, 1000) == 0.0
    led = BudgetLedger(ResourceBudget(scope="s", caps={Dimension.COST_USD: 5}))
    r = led.reserve(Dimension.COST_USD, 0.0)
    led.commit(r, 0.0)
    assert led.used(Dimension.COST_USD) == 0.0
    assert led.reserved(Dimension.COST_USD) == 0.0
    # governor honesty: a LOCAL-routed admission prices its estimate at $0
    g = gov()
    adm = g.admit(EASY_GOAL, EASY_STEPS)
    if adm.allowed and adm.route is not None and adm.route.tier is ModelTier.LOCAL:
        assert adm.estimate.cost_usd == 0.0


# ---------------------------------------------------------------------------
# #8 — degradation, scheduling, retry limits, starvation
# ---------------------------------------------------------------------------

def test_degradation_force_is_deterministic_and_releasable():
    dc = DegradationController()
    forced = dc.evaluate(PressureSample(budget_fractions={"cost_usd": 0.0}))
    dc.force(DegradationLevel.PAUSED)
    paused = dc.evaluate(PressureSample(budget_fractions={"cost_usd": 0.0}))
    assert paused.level is DegradationLevel.PAUSED
    dc.force(None)
    restored = dc.evaluate(PressureSample(budget_fractions={"cost_usd": 0.0}))
    assert restored.level is forced.level
    assert paused.to_dict()["level"] == DegradationLevel.PAUSED.label


def test_retry_governor_window_limit_fingerprint_and_not_retry_safe():
    g = RetryGovernor(max_attempts_per_scope=2, max_attempts_per_fingerprint=3,
                      window_seconds=60.0)
    assert g.request("s1", "fp", now=0.0).allowed
    assert g.request("s1", "fp", now=1.0).allowed
    denied = g.request("s1", "fp", now=2.0)
    assert not denied.allowed and denied.reason == "scope_attempt_limit"
    # window slides: after it expires the scope is allowed again
    assert g.request("s1", "fp", now=61.0).allowed
    # fingerprint cap catches scope rotation
    for i, scope in enumerate(("r1", "r2", "r3")):
        assert g.request(scope, "rot", now=100.0 + i).allowed
    rotated = g.request("r4", "rot", now=101.0)
    assert not rotated.allowed and rotated.reason == "fingerprint_attempt_limit"
    # not_retry_safe is refused immediately and consumes no slot
    fresh = RetryGovernor(max_attempts_per_scope=2, window_seconds=60.0)
    unsafe = fresh.request("s2", retry_safe=False, now=0.0)
    assert not unsafe.allowed and unsafe.reason == "not_retry_safe"
    assert fresh.request("s2", now=0.0).allowed  # slot untouched


def test_experiment_limiter_caps_and_window_expiry():
    lim = ExperimentLimiter(max_per_window=2, window_seconds=60.0)
    assert lim.note("exp-1", now=0.0).allowed
    assert lim.note("exp-1", now=1.0).allowed
    assert not lim.note("exp-1", now=2.0).allowed
    assert lim.count("exp-1", now=2.0) == 2
    assert lim.note("exp-1", now=61.0).allowed  # window slid
    lim.reset("exp-1")
    assert lim.count("exp-1", now=62.0) == 0


def _cand(key, value, cost, at=0.0):
    return SchedCandidate(key=key, value=value, cost_usd=cost, enqueued_at=at)


def test_rank_with_budget_skips_unaffordable_head_without_blocking():
    candidates = [_cand("A", 100.0, 100.0), _cand("B", 50.0, 10.0),
                  _cand("C", 10.0, 5.0)]
    remaining = [60.0]

    def affordable(c):
        if remaining[0] >= c.cost_usd:
            remaining[0] -= c.cost_usd
            return True
        return False

    admitted, deferred = rank_with_budget(candidates, now=0.0,
                                          affordable=affordable)
    assert [c.key for c in admitted] == ["B", "C"]  # A skipped, not blocking
    assert [c.key for c in deferred] == ["A"]


def test_no_permanent_starvation_when_budget_frees():
    # L (low value, enqueued FIRST) is deferred while the expensive
    # high-value head work holds the budget. Once that work COMPLETES and
    # the budget window frees, L must be admitted - deferral never deletes
    # and never permably starves.
    def round_with(candidates, budget_left):
        remaining = [budget_left]

        def affordable(c):
            if remaining[0] >= c.cost_usd:
                remaining[0] -= c.cost_usd
                return True
            return False

        admitted, deferred = rank_with_budget(candidates, now=0.0,
                                              affordable=affordable)
        return ([c.key for c in admitted], [c.key for c in deferred])

    L = _cand("L", 1.0, 9.0, at=0.0)
    H1 = _cand("H1", 9.0, 6.0, at=1.0)
    a1, d1 = round_with([L, H1], 10.0)   # H1 in; L deferred, never dropped
    assert a1 == ["H1"] and d1 == ["L"]
    # H1 completed -> it leaves the queue; the freed budget admits L:
    a2, d2 = round_with([L], 10.0)
    assert a2 == ["L"] and d2 == []


# ---------------------------------------------------------------------------
# #9 — refused / unexecuted work is never recorded as successful work
# ---------------------------------------------------------------------------

def test_refused_admission_leaves_no_usage_and_cannot_be_recorded():
    g = gov(budgets=[budget(cpu=0.001)])  # local cap below any estimate
    adm = g.admit(EASY_GOAL, EASY_STEPS)
    assert not adm.allowed
    assert adm.reason and adm.reason.startswith("budget_exhausted:")
    led = g.ledger("global")
    assert led.used(Dimension.CPU_SECONDS) == 0.0
    assert led.reserved(Dimension.CPU_SECONDS) == 0.0
    # model holds taken before the local refusal were released:
    assert led.reserved(Dimension.MODEL_CALLS) == 0.0
    # recording "usage" against refused work is a structural no-op:
    g.record_local_usage(adm, cpu_seconds=99.0)
    g.record_model_usage(adm, tokens_in=5000, tokens_out=5000, calls=9)
    assert led.used(Dimension.CPU_SECONDS) == 0.0
    assert led.used(Dimension.MODEL_CALLS) == 0.0
    assert led.used(Dimension.COST_USD) == 0.0


def test_paused_admission_is_refused_never_completes_and_never_records():
    g = gov()
    g.degradation.force(DegradationLevel.PAUSED)
    adm = g.admit(EASY_GOAL, EASY_STEPS)
    assert not adm.allowed
    assert adm.reason == "degradation_paused"
    assert adm.route is None
    g.record_model_usage(adm, tokens_in=100, tokens_out=100)  # no-op
    g.record_local_usage(adm, cpu_seconds=5)                  # no-op
    led = g.ledger("global")
    for dim in Dimension:
        assert led.used(dim) == 0.0
        assert led.reserved(dim) == 0.0


def test_settlement_overshoot_releases_holds_and_raises_typed_error():
    g = gov(budgets=[budget(calls=4)])
    adm = g.admit(EASY_GOAL, EASY_STEPS)
    assert adm.allowed and not adm.deterministic
    calls_res = next(r for r in adm.reservations
                     if r.dimension is Dimension.MODEL_CALLS)
    with pytest.raises(BudgetExhaustedError):
        g.record_model_usage(adm, tokens_in=0, tokens_out=0,
                             calls=int(calls_res.amount) + 100)
    led = g.ledger("global")
    assert led.reserved(Dimension.MODEL_CALLS) == 0.0, "no hold may leak"
    assert led.used(Dimension.MODEL_CALLS) <= led.cap(Dimension.MODEL_CALLS)


def test_release_admission_returns_holds_to_settled_usage():
    g = gov()
    led = g.ledger("global")
    adm = g.admit(EASY_GOAL, EASY_STEPS)
    assert adm.allowed
    assert led.reserved(Dimension.MODEL_CALLS) > 0
    g.release_admission(adm)
    for dim in Dimension:
        assert led.reserved(dim) == 0.0
    g.record_local_usage(adm, cpu_seconds=1.0)  # post-release settle: no-op
    assert led.used(Dimension.CPU_SECONDS) == 0.0


# ---------------------------------------------------------------------------
# #10 — resource limits can never authorize actions
# ---------------------------------------------------------------------------

def test_policy_decision_independent_of_governor_state():
    from arion.orchestration.authz import (
        Actor,
        AuthorizationRequest,
        PolicyOutcome,
        RelativePathBoundary,
        ResourcePolicy,
    )
    policy = ResourcePolicy(
        allowed_scopes={"filesystem:read"},
        boundaries={FS: RelativePathBoundary()},
    )
    req = AuthorizationRequest(
        actor=Actor.agent("system"), task_id="task_t", step_index=0,
        capability="filesystem.read", action="read", scope="filesystem:read",
        params={"path": "README.md"}, resource="README.md",
        resource_kind=FS, risk="low", side_effects="read_only",
        idempotent=True, retry_safe=True,
    )
    before = policy.decide(req)
    assert before.outcome is PolicyOutcome.ALLOW

    g = gov(budgets=[budget(cpu=0.001)])
    g.admit(EASY_GOAL, EASY_STEPS)               # exhaust local budget
    g.degradation.force(DegradationLevel.PAUSED)  # worst degradation state
    after = policy.decide(req)
    assert after.outcome is before.outcome, \
        "governor state must never change an authorization decision"


def test_admission_carries_no_authorization_fields():
    g = gov()
    adm = g.admit(EASY_GOAL, EASY_STEPS)
    forbidden = ("auth", "permission", "approval", "grant")

    def walk(node):
        if isinstance(node, dict):
            for k, v in node.items():
                assert not any(f in str(k).lower() for f in forbidden), k
                walk(v)
        elif isinstance(node, (list, tuple)):
            for item in node:
                walk(item)

    walk(adm.to_dict())


def test_force_is_operational_not_permission():
    g = gov()
    g.degradation.force(DegradationLevel.PAUSED)
    assert "paused" in str(g.status()["degradation"]).lower()
    # Releasing the force must not retro-authorize anything: admissions
    # simply resume the normal, still budget- and policy-bounded flow.
    g.degradation.force(None)
    adm = g.admit(EASY_GOAL, EASY_STEPS)
    assert adm.allowed
    assert not hasattr(g, "authorize")
    assert not hasattr(g, "grant_permission")
    assert not hasattr(g, "decide")  # no authz seam exists on the governor


def test_package_imports_no_engine_memory_or_authz():
    pkg_dir = Path(__file__).resolve().parent.parent / "arion" / "resource"
    allowed_prefixes = ("arion.resource", "arion.state.models")
    forbidden_prefixes = (
        "arion.orchestration", "arion.memory", "arion.cognition",
        "arion.capabilities", "arion.observability", "arion.interfaces",
        "arion.intelligence", "arion.providers",
    )
    for py in sorted(pkg_dir.glob("*.py")):
        tree = ast.parse(py.read_text(), filename=str(py))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            else:
                continue
            for name in names:
                root = name.split(".")[0]
                if root == "arion":
                    assert any(name.startswith(p) for p in allowed_prefixes) \
                        or name == "arion.state.models", \
                        f"{py.name} imports forbidden module {name}"
                    assert not any(name.startswith(p)
                                   for p in forbidden_prefixes), \
                        f"{py.name} imports forbidden module {name}"
                else:
                    assert root in sys.stdlib_module_names or root == "__future__", \
                        f"{py.name} imports non-stdlib module {name}"


def test_package_performs_no_io(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    before = set(tmp_path.iterdir())
    g = gov()
    adm = g.admit(EASY_GOAL, EASY_STEPS)
    if adm.allowed and not adm.deterministic:
        g.record_model_usage(adm, tokens_in=10, tokens_out=5)
    g.record_local_usage(adm, cpu_seconds=0.1)
    g.status()
    g.ledger("global").snapshot()
    after = set(tmp_path.iterdir())
    assert before == after, "the governor package must not touch the filesystem"