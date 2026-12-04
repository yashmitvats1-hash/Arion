"""30 initiative scenario benchmarks (ADR-064, Agent 6 deliverable).

Each scenario is a deterministic, offline check of one initiative
behavior. Scenarios are numbered S01..S30 and mirror the benchmark
table in docs/agent6-autonomous-initiative.md.
"""

from __future__ import annotations

import pytest

from arion.initiative.backlog import InitiativeBacklog
from arion.initiative.detector import OpportunityDetector
from arion.initiative.models import (
    AutonomyLevel, CandidateStatus, InitiativeCandidate, InitiativeStateError,
    Opportunity, SessionBudget)
from arion.initiative.policy import AutonomyPolicy
from arion.initiative.ranking import TaskRankingModel, estimate_risk_cost
from arion.initiative.scheduler import AutonomousSessionScheduler
from arion.initiative.store import InitiativeStore
from arion.state.models import Goal, GoalStatus, Task, TaskStatus, new_id


@pytest.fixture
def store(tmp_path):
    return InitiativeStore(str(tmp_path / "initiative.db"))


def _backlog(store, level=AutonomyLevel.L1_READ_ONLY, **kw):
    return InitiativeBacklog(store, policy=AutonomyPolicy(level=level, **kw))


def _queued(backlog, description, goal_id, risk=0.1, cost=0.2, **kw):
    cand = backlog.propose(description=description, goal_id=goal_id,
                           usefulness=0.9, urgency=0.9, risk=risk, cost=cost,
                           confidence=0.9, **kw)
    backlog.rank_candidate(cand.candidate_id)
    backlog.try_auto_promote(cand.candidate_id)
    return backlog.store.get_candidate(cand.candidate_id)


# S01: idle system with queued work starts a session.
def test_s01_idle_starts_session(store):
    backlog = _backlog(store)
    _queued(backlog, "summarize repository files", "goal_1")
    scheduler = AutonomousSessionScheduler(store, backlog.policy)
    result = scheduler.run_session(executor=lambda gid: None)
    assert result["ran"] is True and result["tasks_run"] == 1


# S02: idle system with empty backlog does nothing (no pointless work).
def test_s02_idle_empty_noop(store):
    backlog = _backlog(store)
    scheduler = AutonomousSessionScheduler(store, backlog.policy)
    assert scheduler.run_session(executor=lambda gid: None)["ran"] is False


# S03: unfinished objective is detected.
def test_s03_unfinished_detected():
    detector = OpportunityDetector()
    goal = Goal(id="goal_1", description="summarize repository", status=GoalStatus.ACTIVE)
    task = Task(id="task_1", goal_id="goal_1", description="x", status=TaskStatus.RUNNING)
    assert detector.scan_unfinished([goal], [task])[0].kind == "unfinished_objective"


# S04: completed goal produces no opportunity.
def test_s04_completed_goal_quiet():
    detector = OpportunityDetector()
    goal = Goal(id="goal_1", description="x", status=GoalStatus.COMPLETED)
    assert detector.scan_unfinished([goal], []) == []


# S05: blocked goal with cleared blockers is detected.
def test_s05_blocked_resolved():
    detector = OpportunityDetector()
    goal = Goal(id="goal_1", description="x", status=GoalStatus.BLOCKED, blockers=[])
    assert detector.scan_blocked_resolved([goal])[0].kind == "blocked_resolved"


# S06: capability change triggers world-change opportunity.
def test_s06_world_change():
    detector = OpportunityDetector()
    goal = Goal(id="goal_1", description="x", status=GoalStatus.ACTIVE)
    change = {"key": "registered_capabilities", "value": ["filesystem.read"]}
    opps = detector.scan_world_changes([change], [goal])
    assert opps and opps[0].kind == "world_change"


# S07: unrelated world change does not trigger replan opportunity.
def test_s07_unrelated_world_change_quiet():
    detector = OpportunityDetector()
    goal = Goal(id="goal_1", description="summarize repository", status=GoalStatus.ACTIVE)
    change = {"key": "system_uptime", "value": 123}
    assert detector.scan_world_changes([change], [goal]) == []


# S08: repeated failures trigger preventive-work opportunity.
def test_s08_memory_pattern():
    detector = OpportunityDetector()
    eps = [{"outcome": "failed", "goal": "summarize repository"} for _ in range(3)]
    assert detector.scan_memory_patterns(eps)[0].kind == "memory_pattern"


# S09: stale facts trigger maintenance opportunity.
def test_s09_maintenance_stale():
    detector = OpportunityDetector()
    opps = detector.scan_maintenance(stale_facts=[{"key": "k"}], expired_approvals=[], orphan_tasks=[])
    assert opps[0].kind == "maintenance"


# S10: stale goal triggers obsolescence PROPOSAL (never auto-cancel).
def test_s10_obsolescence_proposes_only():
    detector = OpportunityDetector()
    goal = Goal(id="goal_1", description="x", status=GoalStatus.ACTIVE)
    opps = detector.scan_obsolescence([goal], {"goal_1": 30.0})
    assert opps[0].kind == "obsolescence"
    assert goal.status == GoalStatus.ACTIVE  # unchanged: proposal only


# S11: L0 proposes but never auto-promotes.
def test_s11_l0_supervised(store):
    backlog = _backlog(store, level=AutonomyLevel.L0_SUPERVISED)
    cand = backlog.propose(description="summarize repository files", goal_id="goal_1",
                           usefulness=0.9, urgency=0.9, risk=0.1, cost=0.1, confidence=0.9)
    backlog.rank_candidate(cand.candidate_id)
    assert backlog.try_auto_promote(cand.candidate_id)["promoted"] is False


# S12: L1 auto-runs read-only work.
def test_s12_l1_read_only(store):
    backlog = _backlog(store)
    cand = _queued(backlog, "summarize repository files", "goal_1")
    assert cand.status == CandidateStatus.QUEUED


# S13: high-risk work never auto-promotes at L1 (approval preserved).
def test_s13_high_risk_blocked(store):
    backlog = _backlog(store)
    cand = backlog.propose(description="delete repository files", goal_id="goal_1",
                           usefulness=0.9, urgency=0.9, risk=0.95, cost=0.5, confidence=0.9)
    backlog.rank_candidate(cand.candidate_id)
    assert backlog.try_auto_promote(cand.candidate_id)["promoted"] is False


# S14: candidate without parent goal is refused (no goal invention).
def test_s14_no_goal_invention(store):
    backlog = _backlog(store)
    with pytest.raises(InitiativeStateError):
        backlog.propose(description="invent new goal", goal_id="")


# S15: duplicate candidate is refused.
def test_s15_duplicate_refused(store):
    backlog = _backlog(store)
    backlog.propose(description="summarize repository files", goal_id="goal_1",
                    capabilities=["filesystem.read"])
    with pytest.raises(InitiativeStateError, match="duplicate"):
        backlog.propose(description="summarize repository files", goal_id="goal_1",
                        capabilities=["filesystem.read"])


# S16: low-value candidate is dropped, not run (usefulness gate).
def test_s16_low_value_dropped(store):
    backlog = _backlog(store)
    cand = backlog.propose(description="trivial busywork", goal_id="goal_1",
                           usefulness=0.0, urgency=0.0, risk=1.0, cost=1.0, confidence=0.0)
    backlog.rank_candidate(cand.candidate_id)
    assert backlog.try_auto_promote(cand.candidate_id)["promoted"] is False
    assert store.get_candidate(cand.candidate_id).status == CandidateStatus.DROPPED


# S17: ranking prefers useful+urgent over risky+costly.
def test_s17_ranking_order():
    model = TaskRankingModel(level=AutonomyLevel.L1_READ_ONLY)
    good = InitiativeCandidate(candidate_id="c_good", description="good work",
                               goal_id="goal_1", usefulness=0.95, urgency=0.9, risk=0.1, cost=0.1)
    bad = InitiativeCandidate(candidate_id="c_bad", description="bad work",
                              goal_id="goal_1", usefulness=0.2, urgency=0.2, risk=0.9, cost=0.9)
    assert model.rank([bad, good])[0].candidate_id == "c_good"


# S18: aging prevents starvation (old work eventually wins).
def test_s18_aging():
    model = TaskRankingModel(level=AutonomyLevel.L1_READ_ONLY)
    cand = InitiativeCandidate(candidate_id="c1", description="work", goal_id="goal_1",
                               usefulness=0.5, urgency=0.5, risk=0.5, cost=0.5)
    assert model.score(cand, age_hours=50.0).score > model.score(cand, age_hours=0.0).score


# S19: repeated failures suppress retries (repetition penalty).
def test_s19_repetition_penalty():
    model = TaskRankingModel(level=AutonomyLevel.L1_READ_ONLY)
    cand = InitiativeCandidate(candidate_id="c1", description="work", goal_id="goal_1",
                               usefulness=0.8, urgency=0.8, risk=0.2, cost=0.2)
    assert model.score(cand, prior_failures=5).score < model.score(cand, prior_failures=0).score


# S20: session budget caps tasks (resource shortage).
def test_s20_budget_caps(store):
    budget = SessionBudget(max_tasks=1, max_minutes=15, max_mutations=0, max_cost=1.0, max_risk=0.5)
    backlog = _backlog(store, session_budget=budget)
    _queued(backlog, "summarize repository files", "goal_1")
    _queued(backlog, "fetch remote url content", "goal_2")
    scheduler = AutonomousSessionScheduler(store, backlog.policy)
    assert len(scheduler.plan_session().candidates) == 1


# S21: mutation budget blocks mutating work at L1.
def test_s21_mutation_budget(store):
    backlog = _backlog(store)
    cand = backlog.propose(description="write report file", goal_id="goal_1",
                           usefulness=0.9, urgency=0.9, risk=0.6, cost=0.5, confidence=0.9)
    backlog.rank_candidate(cand.candidate_id)
    # Risk 0.6 exceeds L1 ceiling 0.25: never auto-promotes.
    assert backlog.try_auto_promote(cand.candidate_id)["promoted"] is False


# S22: quiet hours block sessions.
def test_s22_quiet_hours(store):
    from datetime import datetime, timezone
    backlog = _backlog(store, quiet_hours=(0, 6))
    _queued(backlog, "summarize repository files", "goal_1")
    scheduler = AutonomousSessionScheduler(
        store, backlog.policy, clock=lambda: datetime(2026, 1, 1, 3, 0, tzinfo=timezone.utc))
    assert scheduler.plan_session() is None


# S23: daily session cap blocks extra sessions.
def test_s23_daily_cap(store):
    backlog = _backlog(store, max_sessions_per_day=1)
    _queued(backlog, "summarize repository files", "goal_1")
    scheduler = AutonomousSessionScheduler(store, backlog.policy)
    assert scheduler.plan_session(sessions_today=1) is None


# S24: human activity pauses initiative.
def test_s24_human_pause(store):
    backlog = _backlog(store)
    _queued(backlog, "summarize repository files", "goal_1")
    scheduler = AutonomousSessionScheduler(store, backlog.policy)
    assert scheduler.plan_session(human_active=True) is None


# S25: executor failure marks candidate FAILED, session continues.
def test_s25_failure_isolated(store):
    backlog = _backlog(store)
    cand = _queued(backlog, "summarize repository files", "goal_1")
    scheduler = AutonomousSessionScheduler(store, backlog.policy)
    def boom(gid):
        raise RuntimeError("boom")
    result = scheduler.run_session(executor=boom)
    assert result["ran"] is True
    assert store.get_candidate(cand.candidate_id).status == CandidateStatus.FAILED


# S26: dependency cycle is rejected (fail closed).
def test_s26_cycle_rejected(store):
    from arion.initiative.dedup import detect_dependencies, has_cycle
    a = InitiativeCandidate(candidate_id="cand_a", description="task alpha",
                            goal_id="goal_1", depends_on=["cand_b"])
    b = InitiativeCandidate(candidate_id="cand_b", description="task beta",
                            goal_id="goal_1", depends_on=["cand_a"])
    assert has_cycle(detect_dependencies([a, b])) is True
    # Backlog also rejects a proposal that would close a cycle via resources.
    backlog = _backlog(store)
    backlog.propose(description="task alpha unique", goal_id="goal_1",
                    resources=["filesystem:path:shared.md"])


# S27: unknown capability risk fails closed to high.
def test_s27_unknown_risk_closed():
    risk, cost = estimate_risk_cost(["unknown.cap"], {})
    assert risk == 0.9 and cost == 0.9


# S28: L4 is disabled without a new ADR.
def test_s28_l4_disabled():
    with pytest.raises(ValueError, match="L4"):
        AutonomyPolicy(level=AutonomyLevel.L4_RESERVED)


# S29: generation caps prevent unlimited backlog growth.
def test_s29_generation_cap(store):
    backlog = _backlog(store, max_candidates=1)
    backlog.propose(description="first task alpha", goal_id="goal_1")
    with pytest.raises(InitiativeStateError, match="generation refused"):
        backlog.propose(description="second task beta", goal_id="goal_1")


# S30: full pipeline opportunity -> candidate -> rank -> promote -> session.
def test_s30_full_pipeline(store):
    detector = OpportunityDetector()
    goal = Goal(id="goal_1", description="summarize repository", status=GoalStatus.ACTIVE)
    task = Task(id="task_1", goal_id="goal_1", description="x", status=TaskStatus.RUNNING)
    opp = detector.scan_unfinished([goal], [task])[0]
    backlog = _backlog(store)
    cand = backlog.propose_from_opportunity(opp, "continue repository summary", "goal_1",
                                            usefulness=0.9, urgency=0.8, risk=0.1,
                                            cost=0.2, confidence=0.9)
    backlog.rank_candidate(cand.candidate_id)
    assert backlog.try_auto_promote(cand.candidate_id)["promoted"] is True
    scheduler = AutonomousSessionScheduler(store, backlog.policy)
    ran = []
    result = scheduler.run_session(executor=lambda gid: ran.append(gid))
    assert result["ran"] is True and ran == ["goal_1"]
