"""ADR-PENDING D2: budget ledger - caps, reservations, fail-closed accounting.

Deterministic; no LLM, no network, no sleeps beyond a bounded concurrency
smoke test.
"""

from __future__ import annotations

import threading

import pytest

from arion.resource.budget import (
    BudgetExhaustedError,
    BudgetLedger,
    BudgetRegistry,
    Dimension,
    ResourceBudget,
    _ReservationState,
)


def ledger_with(**caps) -> BudgetLedger:
    """Helper: keyword caps by dimension value name (cost_usd=1.0, ...)."""
    dims = {Dimension(name): value for name, value in caps.items()}
    return BudgetLedger(ResourceBudget(scope="test", caps=dims))


# --------------------------------------------------------------------------- #
# construction validation (fail closed)
# --------------------------------------------------------------------------- #

def test_budget_rejects_empty_scope():
    with pytest.raises(ValueError):
        ResourceBudget(scope="  ")


def test_budget_rejects_negative_and_nan_caps():
    with pytest.raises(ValueError):
        ResourceBudget(scope="t", caps={Dimension.COST_USD: -1.0})
    with pytest.raises(ValueError):
        ResourceBudget(scope="t", caps={Dimension.COST_USD: float("nan")})
    with pytest.raises(ValueError):
        ResourceBudget(scope="t", caps={Dimension.COST_USD: True})  # bool is not a number


def test_ledger_rejects_non_numeric_amounts():
    led = ledger_with(cost_usd=1.0)
    with pytest.raises(ValueError):
        led.reserve(Dimension.COST_USD, "1")
    with pytest.raises(ValueError):
        led.reserve(Dimension.COST_USD, float("inf"))
    with pytest.raises(ValueError):
        led.reserve(Dimension.COST_USD, -0.5)


# --------------------------------------------------------------------------- #
# reserve / commit / release
# --------------------------------------------------------------------------- #

def test_reserve_then_commit_moves_amount_from_reserved_to_used():
    led = ledger_with(cost_usd=1.0)
    r = led.reserve(Dimension.COST_USD, 0.4)
    assert led.reserved(Dimension.COST_USD) == pytest.approx(0.4)
    assert led.used(Dimension.COST_USD) == 0.0
    assert led.remaining(Dimension.COST_USD) == pytest.approx(0.6)
    led.commit(r, 0.25)
    assert led.used(Dimension.COST_USD) == pytest.approx(0.25)
    assert led.reserved(Dimension.COST_USD) == pytest.approx(0.0)
    assert led.remaining(Dimension.COST_USD) == pytest.approx(0.75)


def test_commit_actual_may_differ_from_reservation():
    led = ledger_with(model_calls=10.0)
    r = led.reserve(Dimension.MODEL_CALLS, 5.0)
    led.commit(r, 1.0)  # one call instead of five
    assert led.used(Dimension.MODEL_CALLS) == pytest.approx(1.0)


def test_reserve_beyond_cap_raises_and_changes_nothing():
    led = ledger_with(cost_usd=1.0)
    led.reserve(Dimension.COST_USD, 0.9)
    with pytest.raises(BudgetExhaustedError) as ei:
        led.reserve(Dimension.COST_USD, 0.2)
    assert ei.value.dimension == "cost_usd"
    assert ei.value.scope == "test"
    # the refusal left the ledger exactly as it was
    assert led.reserved(Dimension.COST_USD) == pytest.approx(0.9)
    assert led.refusals(Dimension.COST_USD) == 1


def test_commit_actual_below_hold_succeeds_reservation_is_worst_case():
    """A reservation is a WORST-CASE hold; the commit check is
    usage + actual <= cap. An actual below the hold always fits."""
    led = ledger_with(cost_usd=1.0)
    r = led.reserve(Dimension.COST_USD, 0.9)
    led.commit(r, 0.2)  # planned 0.9, actually spent 0.2
    assert led.used(Dimension.COST_USD) == pytest.approx(0.2)
    assert led.remaining(Dimension.COST_USD) == pytest.approx(0.8)


def test_commit_overshoot_raises_and_leaves_reservation_pending():
    """The only commit overshoot the ledger can see is usage+actual > cap;
    the reservation stays PENDING so the caller can release it explicitly."""
    led = ledger_with(cost_usd=1.0)
    led.record(Dimension.COST_USD, 0.7)
    r = led.reserve(Dimension.COST_USD, 0.1)
    with pytest.raises(BudgetExhaustedError):
        led.commit(r, 0.5)  # 0.7 + 0.5 > 1.0
    assert r.state is _ReservationState.PENDING
    led.release(r)
    assert r.state is _ReservationState.RELEASED


def test_double_commit_is_refused():
    led = ledger_with(model_calls=5.0)
    r = led.reserve(Dimension.MODEL_CALLS, 1.0)
    led.commit(r, 1.0)
    with pytest.raises(BudgetExhaustedError):
        led.commit(r, 1.0)


def test_release_after_commit_is_refused():
    led = ledger_with(model_calls=5.0)
    r = led.reserve(Dimension.MODEL_CALLS, 1.0)
    led.commit(r, 1.0)
    with pytest.raises(BudgetExhaustedError):
        led.release(r)


def test_release_is_idempotent_for_released():
    led = ledger_with(model_calls=5.0)
    r = led.reserve(Dimension.MODEL_CALLS, 1.0)
    led.release(r)
    led.release(r)  # no-op, not an error
    assert led.reserved(Dimension.MODEL_CALLS) == 0.0


def test_uncapped_dimension_tracks_but_never_refuses():
    led = ledger_with(cost_usd=1.0)  # tokens uncapped
    r = led.reserve(Dimension.TOKENS_IN, 10**9)
    led.commit(r, 10**9)
    assert led.remaining(Dimension.TOKENS_IN) == float("inf")
    assert led.used_fraction(Dimension.TOKENS_IN) == 0.0


def test_record_is_atomic_reserve_plus_commit():
    led = ledger_with(storage_bytes=100.0)
    assert led.record(Dimension.STORAGE_BYTES, 60.0) == 60.0
    with pytest.raises(BudgetExhaustedError):
        led.record(Dimension.STORAGE_BYTES, 60.0)
    # a failed record must not leave a pending reservation behind
    assert led.reserved(Dimension.STORAGE_BYTES) == 0.0
    assert led.used(Dimension.STORAGE_BYTES) == 60.0


def test_would_exceed_and_remaining_never_negative():
    led = ledger_with(cost_usd=1.0)
    assert not led.would_exceed(Dimension.COST_USD, 0.5)
    led.record(Dimension.COST_USD, 1.0)
    assert led.would_exceed(Dimension.COST_USD, 0.0001)
    assert led.remaining(Dimension.COST_USD) == 0.0


def test_snapshot_is_bounded_and_json_safe():
    led = ledger_with(cost_usd=2.0, model_calls=3.0)
    led.record(Dimension.COST_USD, 0.5)
    snap = led.snapshot()
    assert snap["scope"] == "test"
    assert set(snap["dimensions"]) == {d.value for d in Dimension}
    cost = snap["dimensions"]["cost_usd"]
    assert cost == {"cap": 2.0, "used": 0.5, "reserved": 0.0,
                    "remaining": 1.5, "refusals": 0}


def test_reset_clears_accounting():
    led = ledger_with(cost_usd=1.0)
    led.record(Dimension.COST_USD, 1.0)
    led.reset()
    assert led.used(Dimension.COST_USD) == 0.0
    assert led.refusals(Dimension.COST_USD) == 0


# --------------------------------------------------------------------------- #
# registry
# --------------------------------------------------------------------------- #

def test_registry_get_is_fetch_or_create_and_idempotent():
    reg = BudgetRegistry(max_scopes=4)
    b = ResourceBudget(scope="global", caps={Dimension.COST_USD: 5.0})
    l1 = reg.get(b)
    l2 = reg.get(ResourceBudget(scope="global", caps={Dimension.COST_USD: 99.0}))
    assert l1 is l2  # caps of the FIRST registration win (no silent rewrite)
    assert reg.ledger("global").cap(Dimension.COST_USD) == 5.0


def test_registry_evicts_idle_scopes_fifo():
    reg = BudgetRegistry(max_scopes=2)
    reg.get(ResourceBudget(scope="a"))
    reg.get(ResourceBudget(scope="b"))
    busy = reg.get(ResourceBudget(scope="c", caps={Dimension.COST_USD: 1.0}))
    busy.reserve(Dimension.COST_USD, 0.5)  # pending hold -> never evicted
    # 'a' is idle and oldest -> evicted; 'c' (pending) and 'b' survive
    assert reg.ledger("a") is None
    assert reg.ledger("b") is not None
    assert reg.ledger("c") is busy


def test_registry_never_evicts_used_scopes():
    reg = BudgetRegistry(max_scopes=1)
    a = reg.get(ResourceBudget(scope="a", caps={Dimension.COST_USD: 1.0}))
    a.record(Dimension.COST_USD, 0.5)
    reg.get(ResourceBudget(scope="b"))  # triggers an eviction attempt
    # 'a' carries usage: it and its accounting must survive no matter what
    assert reg.ledger("a") is a
    assert reg.ledger("a").used(Dimension.COST_USD) == pytest.approx(0.5)


# --------------------------------------------------------------------------- #
# concurrency
# --------------------------------------------------------------------------- #

def test_concurrent_reservations_never_exceed_cap():
    """8 threads x 200 attempts on a cap of 500 units: accepted total must
    never exceed the cap, and refusals must be counted."""
    cap = 500.0
    led = ledger_with(model_calls=cap)
    accepted = []
    lock = threading.Lock()

    def worker():
        local = 0
        for _ in range(200):
            try:
                r = led.reserve(Dimension.MODEL_CALLS, 1.0)
            except BudgetExhaustedError:
                continue
            with lock:
                local += 1
                led.commit(r, 1.0)
        with lock:
            accepted.append(local)

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=30)
    assert sum(accepted) <= cap
    assert led.used(Dimension.MODEL_CALLS) == pytest.approx(sum(accepted))
    assert led.refusals(Dimension.MODEL_CALLS) == 8 * 200 - sum(accepted)
