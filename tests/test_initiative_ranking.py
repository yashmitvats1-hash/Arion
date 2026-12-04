"""Task-ranking model tests (ADR-064 §5, Agent 6). Deterministic, offline."""

from __future__ import annotations

import pytest

from arion.initiative.models import AutonomyLevel, InitiativeCandidate
from arion.initiative.ranking import (
    MIN_PROMOTION_SCORE, TaskRankingModel, estimate_risk_cost)


def _cand(cid="cand_1", **kw):
    base = dict(candidate_id=cid, description="summarize repository files",
                goal_id="goal_1", usefulness=0.8, urgency=0.6, risk=0.2,
                cost=0.3, confidence=0.9)
    base.update(kw)
    return InitiativeCandidate(**base)


def test_ranking_is_deterministic():
    model = TaskRankingModel(level=AutonomyLevel.L1_READ_ONLY)
    cand = _cand()
    first = model.score(cand)
    second = model.score(cand)
    assert first.score == second.score
    assert first.breakdown == second.breakdown


def test_ranking_orders_high_usefulness_first():
    model = TaskRankingModel(level=AutonomyLevel.L1_READ_ONLY)
    high = _cand("cand_high", usefulness=0.95, urgency=0.9, risk=0.1, cost=0.1)
    low = _cand("cand_low", usefulness=0.2, urgency=0.2, risk=0.8, cost=0.8)
    ranked = model.rank([low, high])
    assert ranked[0].candidate_id == "cand_high"
    assert ranked[0].score > ranked[1].score


def test_ranking_breakdown_is_explainable():
    model = TaskRankingModel(level=AutonomyLevel.L1_READ_ONLY)
    result = model.score(_cand())
    for key in ("usefulness", "urgency", "confidence", "risk", "cost",
                "aging_bonus", "repetition_penalty", "raw", "weights"):
        assert key in result.breakdown


def test_ranking_aging_bonus_prevents_starvation():
    model = TaskRankingModel(level=AutonomyLevel.L1_READ_ONLY)
    cand = _cand()
    fresh = model.score(cand, age_hours=0.0)
    aged = model.score(cand, age_hours=20.0)
    assert aged.score > fresh.score
    assert aged.breakdown["aging_bonus"] == pytest.approx(0.10)  # capped


def test_ranking_repetition_penalty_prevents_loops():
    model = TaskRankingModel(level=AutonomyLevel.L1_READ_ONLY)
    cand = _cand()
    clean = model.score(cand, prior_failures=0)
    repeated = model.score(cand, prior_failures=5)
    assert repeated.score < clean.score
    assert repeated.breakdown["repetition_penalty"] == pytest.approx(-0.25)  # capped


def test_ranking_below_threshold_not_promotable():
    model = TaskRankingModel(level=AutonomyLevel.L1_READ_ONLY)
    worst = _cand(usefulness=0.0, urgency=0.0, confidence=0.0, risk=1.0, cost=1.0)
    result = model.score(worst)
    assert result.score < MIN_PROMOTION_SCORE
    assert result.promotable is False


def test_ranking_weights_must_sum_to_one():
    with pytest.raises(ValueError):
        TaskRankingModel(weights={"usefulness": 0.5, "urgency": 0.5, "confidence": 0.5})


def test_estimate_risk_cost_read_only_is_low():
    specs = {"filesystem.read": [{"risk": "low", "side_effects": "read_only"}]}
    risk, cost = estimate_risk_cost(["filesystem.read"], specs)
    assert risk == pytest.approx(0.2)
    assert cost == pytest.approx(0.3)


def test_estimate_risk_cost_unknown_fails_closed():
    risk, cost = estimate_risk_cost(["unknown.capability"], {})
    assert risk == pytest.approx(0.9)
    assert cost == pytest.approx(0.9)


def test_estimate_risk_cost_irreversible_is_high():
    specs = {"filesystem.write": [{"risk": "high", "side_effects": "irreversible"}]}
    risk, _cost = estimate_risk_cost(["filesystem.write"], specs)
    assert risk == pytest.approx(0.9)


def test_ranking_fifo_tiebreak():
    model = TaskRankingModel(level=AutonomyLevel.L1_READ_ONLY)
    older = _cand("cand_old", usefulness=0.5, urgency=0.5, risk=0.5, cost=0.5)
    older.created_at = "2026-01-01T00:00:00+00:00"
    newer = _cand("cand_new", usefulness=0.5, urgency=0.5, risk=0.5, cost=0.5)
    newer.created_at = "2026-01-02T00:00:00+00:00"
    ranked = model.rank([newer, older])
    assert ranked[0].candidate_id == "cand_old"
