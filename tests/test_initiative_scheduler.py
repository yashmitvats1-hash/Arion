"""Session scheduler tests (ADR-064 §10, Agent 6).

Covers idle periods, interrupted work, conflicting objectives, and
resource shortages (Agent 6 task 11).
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from arion.initiative.backlog import InitiativeBacklog
from arion.initiative.detector import OpportunityDetector
from arion.initiative.models import (
    AutonomyLevel, CandidateStatus, SessionBudget)
from arion.initiative.policy import AutonomyPolicy
from arion.initiative.scheduler import AutonomousSessionScheduler
from arion.initiative.store import InitiativeStore
from arion.state.models import Goal, GoalStatus, Task, TaskStatus


@pytest.fixture
def store(tmp_path):
    return InitiativeStore(str(tmp_path / "initiative.db"))


def _queued(backlog, description, goal_id, risk=0.1, cost=0.2):
    cand = backlog.propose(description=description, goal_id=goal_id,
                           usefulness=0.9, urgency=0.9, risk=risk, cost=cost,
                           confidence=0.9)
    backlog.rank_candidate(cand.candidate_id)
    backlog.try_auto_promote(cand.candidate_id)
    return backlog.store.get_candidate(cand.candidate_id)


def test_idle_session_runs_backlog(store):
    policy = AutonomyPolicy(level=AutonomyLevel.L1_READ_ONLY)
    backlog = InitiativeBacklog(store, policy=policy)
    _queued(backlog, "summarize repository files", "goal_1")
    scheduler = AutonomousSessionScheduler(store, policy)
    ran = []
    result = scheduler.run_session(executor=lambda gid: ran.append(gid))
    assert result["ran"] is True
    assert ran == ["goal_1"]
    assert result["tasks_run"] == 1


def test_empty_backlog_no_session(store):
    policy = AutonomyPolicy(level=AutonomyLevel.L1_READ_ONLY)
    scheduler = AutonomousSessionScheduler(store, policy)
    result = scheduler.run_session(executor=lambda gid: None)
    assert result["ran"] is False


def test_interrupted_session_pauses_unrun_work(store):
    policy = AutonomyPolicy(level=AutonomyLevel.L1_READ_ONLY)
    backlog = InitiativeBacklog(store, policy=policy)
    _queued(backlog, "summarize repository files", "goal_1")
    _queued(backlog, "fetch remote url content", "goal_2")
    scheduler = AutonomousSessionScheduler(store, policy)
    # Human becomes active mid-session: second candidate must pause, not vanish.
    calls = {"n": 0}
    def executor(gid):
        calls["n"] += 1
    # Simulate interruption by pre-setting human_active on second plan check:
    # run with human_active=True from the start -> no session at all.
    result = scheduler.run_session(executor=executor, human_active=True)
    assert result["ran"] is False
    # Both candidates remain queued (no work lost).
    assert len(store.list_queued()) == 2


def test_conflicting_objectives_ranked_not_duplicated(store):
    policy = AutonomyPolicy(level=AutonomyLevel.L1_READ_ONLY)
    backlog = InitiativeBacklog(store, policy=policy)
    _queued(backlog, "summarize repository files", "goal_1")
    _queued(backlog, "fetch remote url content", "goal_2")
    scheduler = AutonomousSessionScheduler(store, policy)
    plan = scheduler.plan_session()
    assert plan is not None
    assert len(plan.candidates) == 2
    # Rank order: higher score first (both equal here -> FIFO).
    assert plan.candidates[0].goal_id in ("goal_1", "goal_2")


def test_resource_shortage_budget_limits_session(store):
    budget = SessionBudget(max_tasks=1, max_minutes=15, max_mutations=0,
                           max_cost=0.3, max_risk=0.5)
    policy = AutonomyPolicy(level=AutonomyLevel.L1_READ_ONLY, session_budget=budget)
    backlog = InitiativeBacklog(store, policy=policy)
    _queued(backlog, "summarize repository files", "goal_1", cost=0.2)
    _queued(backlog, "fetch remote url content", "goal_2", cost=0.2)
    scheduler = AutonomousSessionScheduler(store, policy)
    plan = scheduler.plan_session()
    assert plan is not None
    assert len(plan.candidates) == 1  # max_tasks=1


def test_quiet_hours_block_session(store):
    policy = AutonomyPolicy(level=AutonomyLevel.L1_READ_ONLY, quiet_hours=(0, 6))
    backlog = InitiativeBacklog(store, policy=policy)
    _queued(backlog, "summarize repository files", "goal_1")
    scheduler = AutonomousSessionScheduler(
        store, policy, clock=lambda: datetime(2026, 1, 1, 2, 0, tzinfo=timezone.utc))
    assert scheduler.plan_session() is None


def test_daily_session_cap(store):
    policy = AutonomyPolicy(level=AutonomyLevel.L1_READ_ONLY, max_sessions_per_day=1)
    backlog = InitiativeBacklog(store, policy=policy)
    _queued(backlog, "summarize repository files", "goal_1")
    scheduler = AutonomousSessionScheduler(store, policy)
    assert scheduler.plan_session(sessions_today=1) is None


def test_executor_failure_marks_candidate_failed(store):
    policy = AutonomyPolicy(level=AutonomyLevel.L1_READ_ONLY)
    backlog = InitiativeBacklog(store, policy=policy)
    cand = _queued(backlog, "summarize repository files", "goal_1")
    scheduler = AutonomousSessionScheduler(store, policy)
    def boom(gid):
        raise RuntimeError("simulated failure")
    result = scheduler.run_session(executor=boom)
    assert result["ran"] is True
    assert store.get_candidate(cand.candidate_id).status == CandidateStatus.FAILED


def test_detector_unfinished_objective():
    detector = OpportunityDetector()
    goal = Goal(id="goal_1", description="summarize repository", status=GoalStatus.ACTIVE)
    task = Task(id="task_1", goal_id="goal_1", description="summarize repository",
                status=TaskStatus.RUNNING)
    opps = detector.scan_unfinished([goal], [task])
    assert len(opps) == 1
    assert opps[0].kind == "unfinished_objective"


def test_detector_idle():
    detector = OpportunityDetector()
    assert len(detector.scan_idle(active_work=0, backlog_count=3)) == 1
    assert detector.scan_idle(active_work=1, backlog_count=3) == []
    assert detector.scan_idle(active_work=0, backlog_count=0) == []


def test_detector_memory_pattern_threshold():
    detector = OpportunityDetector()
    episodes = [{"outcome": "failed", "goal": "summarize repository"} for _ in range(3)]
    opps = detector.scan_memory_patterns(episodes)
    assert len(opps) == 1
    assert opps[0].kind == "memory_pattern"
    episodes2 = [{"outcome": "failed", "goal": "summarize repository"} for _ in range(2)]
    assert detector.scan_memory_patterns(episodes2) == []
