"""ADR-PENDING D10: value/cost ranking - deterministic order, aging, budget gate."""

from __future__ import annotations

import pytest

from arion.resource.errors import ResourceGovernorError
from arion.resource.scheduling import (
    SchedCandidate,
    SchedulingPolicy,
    monetize,
    priority,
    rank,
    rank_with_budget,
)


def cand(key: str, value: float, cost: float, at: float = 0.0,
         weight: int = 1) -> SchedCandidate:
    return SchedCandidate(key=key, value=value, cost_usd=cost,
                          enqueued_at=at, weight=weight)


# --------------------------------------------------------------------------- #
# validation (fail closed)
# --------------------------------------------------------------------------- #

def test_candidate_validation():
    with pytest.raises(ValueError):
        cand("", 1.0, 0.0)
    with pytest.raises(ValueError):
        cand("k", -1.0, 0.0)
    with pytest.raises(ValueError):
        cand("k", 1.0, float("nan"))
    with pytest.raises(ValueError):
        cand("k", 1.0, 0.0, weight=0)


def test_policy_validation():
    with pytest.raises(ResourceGovernorError):
        priority(cand("k", 1.0, 0.0), 0.0, SchedulingPolicy(cost_alpha=-1.0))
    with pytest.raises(ResourceGovernorError):
        priority(cand("k", 1.0, 0.0), 0.0,
                 SchedulingPolicy(aging_per_second=float("inf")))


# --------------------------------------------------------------------------- #
# ordering
# --------------------------------------------------------------------------- #

def test_higher_value_wins_at_equal_cost():
    order = rank([cand("cheap-low-value", 1.0, 0.1),
                  cand("rich", 5.0, 0.1)], now=0.0)
    assert [c.key for c in order] == ["rich", "cheap-low-value"]


def test_lower_cost_wins_at_equal_value():
    order = rank([cand("expensive", 2.0, 1.0),
                  cand("cheap", 2.0, 0.01)], now=0.0)
    assert [c.key for c in order] == ["cheap", "expensive"]


def test_value_per_cost_tradeoff():
    # value 4 @ cost 3 -> 4/(1+3)^0.5 = 2.0 ; value 3 @ cost 0 -> 3.0
    order = rank([cand("big", 4.0, 3.0), cand("small", 3.0, 0.0)], now=0.0)
    assert [c.key for c in order] == ["small", "big"]


def test_weight_multiplies_value():
    order = rank([cand("a", 1.0, 0.0, weight=1),
                  cand("b", 0.9, 0.0, weight=2)], now=0.0)
    assert [c.key for c in order] == ["b", "a"]  # ADR-027 weight semantics


def test_fifo_among_equals():
    a = cand("a", 1.0, 0.0, at=5.0)
    b = cand("b", 1.0, 0.0, at=1.0)
    order = rank([a, b], now=10.0, policy=SchedulingPolicy(aging_per_second=0.0))
    assert [c.key for c in order] == ["b", "a"]  # earlier enqueued first


def test_aging_prevents_starvation():
    # fresh cheap work keeps arriving; an old medium item must eventually win
    pol = SchedulingPolicy(cost_alpha=0.5, aging_per_second=0.1)
    old = cand("old", 1.0, 0.5, at=0.0)
    fresh = cand("fresh", 1.2, 0.0, at=100.0)
    # at t=100: old aged 100s * 0.1 = +10 -> value 11.0 / (1.5)^0.5 ~ 8.98 ;
    # fresh: 1.2 / 1 = 1.2 -> old wins
    order = rank([fresh, old], now=100.0, policy=pol)
    assert order[0].key == "old"


def test_deterministic_and_replayable():
    pool = [cand(f"k{i}", (i * 7) % 5 + 1.0, (i * 13) % 7 * 0.1,
                 at=float(i)) for i in range(25)]
    p1 = SchedulingPolicy(cost_alpha=0.5, aging_per_second=0.01)
    first = [c.key for c in rank(pool, now=50.0, policy=p1)]
    second = [c.key for c in rank(list(reversed(pool)), now=50.0, policy=p1)]
    assert first == second


def test_rank_does_not_mutate_input():
    pool = [cand("b", 2.0, 0.0), cand("a", 1.0, 0.0)]
    rank(pool, now=0.0)
    assert [c.key for c in pool] == ["b", "a"]


# --------------------------------------------------------------------------- #
# monetize
# --------------------------------------------------------------------------- #

class Est:
    def to_dict(self):
        return {"cost_usd": 0.05, "cpu_seconds": 3600.0,
                "network_bytes": 5 * 1024 * 1024, "storage_bytes": 1024}


def test_monetize_default_coefficients_use_model_dollars_only():
    assert monetize(Est()) == pytest.approx(0.05)


def test_monetize_with_operator_coefficients():
    total = monetize(Est(), usd_per_cpu_hour=2.0, usd_per_network_mb=0.1,
                     usd_per_storage_mb=1.0)
    # 0.05 model + 1h*2.0 + 5MB*0.1 + (1024B ~ 0.000977MB)*1.0
    assert total == pytest.approx(0.05 + 2.0 + 0.5 + 0.000977, abs=1e-4)


def test_monetize_rejects_non_estimate():
    with pytest.raises(ResourceGovernorError):
        monetize(object())


# --------------------------------------------------------------------------- #
# budget gate
# --------------------------------------------------------------------------- #

def test_rank_with_budget_admits_greedily_in_priority_order():
    pool = [cand("cheap", 1.0, 0.1), cand("mid", 3.0, 0.5),
            cand("pricey", 2.0, 5.0)]
    # only items with cost <= 0.2 are affordable; an unaffordable head is
    # SKIPPED, not a blocker (each admission reserves atomically)
    admitted, deferred = rank_with_budget(
        pool, now=0.0, affordable=lambda c: c.cost_usd <= 0.2)
    assert [c.key for c in admitted] == ["cheap"]
    # deferred keep priority order: mid 3/(1.5)^.5=2.449 before
    # pricey 2/(1+5)^.5=0.816
    assert [c.key for c in deferred] == ["mid", "pricey"]


def test_rank_with_budget_all_when_all_afford():
    pool = [cand("a", 1.0, 0.1), cand("b", 2.0, 0.2)]
    admitted, deferred = rank_with_budget(
        pool, now=0.0, affordable=lambda c: True)
    assert len(admitted) == 2 and deferred == []
