"""Backlog + policy tests (ADR-064 §2, §4, Agent 6)."""

from __future__ import annotations

import pytest

from arion.initiative.backlog import InitiativeBacklog
from arion.initiative.models import (
    AutonomyLevel, CandidateStatus, InitiativeCandidate, InitiativeStateError,
    Opportunity)
from arion.initiative.policy import AutonomyPolicy
from arion.initiative.store import InitiativeStore
from arion.state.models import new_id


@pytest.fixture
def store(tmp_path):
    return InitiativeStore(str(tmp_path / "initiative.db"))


@pytest.fixture
def l1_policy():
    return AutonomyPolicy(level=AutonomyLevel.L1_READ_ONLY)


@pytest.fixture
def backlog(store, l1_policy):
    return InitiativeBacklog(store, policy=l1_policy)


def test_candidate_requires_parent_goal():
    with pytest.raises(ValueError, match="parent goal"):
        InitiativeCandidate(candidate_id="cand_x", description="do thing", goal_id="")


def test_propose_and_rank(backlog, store):
    cand = backlog.propose(description="summarize repository files", goal_id="goal_1",
                           usefulness=0.9, urgency=0.8, risk=0.2, cost=0.2, confidence=0.9)
    assert cand.status == CandidateStatus.PROPOSED
    result = backlog.rank_candidate(cand.candidate_id)
    assert result["score"] > 0
    stored = store.get_candidate(cand.candidate_id)
    assert stored.status == CandidateStatus.RANKED
    assert stored.score is not None


def test_l0_never_auto_promotes(store):
    policy = AutonomyPolicy(level=AutonomyLevel.L0_SUPERVISED)
    backlog = InitiativeBacklog(store, policy=policy)
    cand = backlog.propose(description="summarize repository files", goal_id="goal_1",
                           usefulness=0.9, urgency=0.9, risk=0.1, cost=0.1, confidence=0.9)
    backlog.rank_candidate(cand.candidate_id)
    result = backlog.try_auto_promote(cand.candidate_id)
    assert result["promoted"] is False
    assert "L0" in result["reason"]


def test_l1_auto_promotes_read_only(backlog, store):
    cand = backlog.propose(description="summarize repository files", goal_id="goal_1",
                           usefulness=0.9, urgency=0.9, risk=0.1, cost=0.1, confidence=0.9)
    backlog.rank_candidate(cand.candidate_id)
    result = backlog.try_auto_promote(cand.candidate_id)
    assert result["promoted"] is True
    assert store.get_candidate(cand.candidate_id).status == CandidateStatus.QUEUED


def test_high_risk_never_auto_promotes_at_l1(backlog):
    cand = backlog.propose(description="delete repository files", goal_id="goal_1",
                           usefulness=0.9, urgency=0.9, risk=0.95, cost=0.5, confidence=0.9)
    backlog.rank_candidate(cand.candidate_id)
    result = backlog.try_auto_promote(cand.candidate_id)
    assert result["promoted"] is False
    assert "risk" in result["reason"].lower()


def test_duplicate_proposal_fails_closed(backlog):
    backlog.propose(description="summarize repository files", goal_id="goal_1",
                    capabilities=["filesystem.read"])
    with pytest.raises(InitiativeStateError, match="duplicate"):
        backlog.propose(description="summarize repository files", goal_id="goal_1",
                        capabilities=["filesystem.read"])


def test_human_promote_works_at_l0(store):
    policy = AutonomyPolicy(level=AutonomyLevel.L0_SUPERVISED)
    backlog = InitiativeBacklog(store, policy=policy)
    cand = backlog.propose(description="summarize repository files", goal_id="goal_1",
                           usefulness=0.9, urgency=0.9, risk=0.9, cost=0.5, confidence=0.9)
    promoted = backlog.promote_human(cand.candidate_id, actor="tester")
    assert promoted.status == CandidateStatus.QUEUED


def test_invalid_transition_fails_closed(backlog, store):
    cand = backlog.propose(description="summarize repository files", goal_id="goal_1")
    with pytest.raises(InitiativeStateError, match="invalid candidate transition"):
        store.transition(cand.candidate_id, CandidateStatus.COMPLETED.value)


def test_propose_from_opportunity(backlog):
    opp = Opportunity(opportunity_id=new_id("opp"), kind="unfinished_objective",
                      goal_id="goal_1", summary="goal has outstanding work")
    cand = backlog.propose_from_opportunity(opp, "continue goal work", "goal_1")
    assert cand.opportunity_id == opp.opportunity_id
    assert cand.origin == "detector"


def test_l4_disabled():
    with pytest.raises(ValueError, match="L4"):
        AutonomyPolicy(level=AutonomyLevel.L4_RESERVED)


def test_generation_caps_enforced(store):
    policy = AutonomyPolicy(level=AutonomyLevel.L1_READ_ONLY, max_candidates=1)
    backlog = InitiativeBacklog(store, policy=policy)
    backlog.propose(description="first task alpha", goal_id="goal_1")
    with pytest.raises(InitiativeStateError, match="generation refused"):
        backlog.propose(description="second task beta", goal_id="goal_1")


def test_drop_and_supersede(backlog, store):
    cand = backlog.propose(description="summarize repository files", goal_id="goal_1")
    dropped = backlog.drop(cand.candidate_id, reason="not worthwhile")
    assert dropped.status == CandidateStatus.DROPPED
    cand2 = backlog.propose(description="fetch remote url content", goal_id="goal_1")
    superseded = backlog.supersede(cand2.candidate_id, reason="replaced")
    assert superseded.status == CandidateStatus.SUPERSEDED
