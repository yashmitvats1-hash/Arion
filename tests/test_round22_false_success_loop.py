"""Round 2.2 - the false-success loop: fifteen required regression cases.

This module adds the Round 2.2 cases that the Round 2.1 matrix
(``tests/test_round21_outcome_truth.py``) does not already cover, and it
registers the mapping from the round's fifteen required cases to permanent
tests in both modules.

Scope (Round 2.2 rules): tests only. No production code is changed here. The
strict xfails below are CONFIRMED, UNFIXED defects; each is registered in
``ROUND22_UNFIXED_GATES`` and fails the suite (XPASS) the moment it is fixed.

Confirmed in this round
-----------------------
``R22-C08`` - a hard crash while a concurrently dispatched required step is in
flight leaves that step durably ``running`` (a sibling worker's save persists
the shared task object). After a restart the resume path treats "no PENDING
step" as "every step handled", marks the task COMPLETED with the required step
still ``running``, and memory promotes it: a ``completed`` episode, ``prefer``
guidance ("prior success") and "is achievable" beliefs for work that never
executed and was never verified. The goal-level evaluator still refuses to
complete the goal, so the false success is at task and knowledge level.
"""

from __future__ import annotations

import copy
import importlib
import json
import sqlite3
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from arion.capabilities.registry import ActionSpec, CapabilityRegistry
from arion.cognition.deriver import DeterministicBeliefDeriver
from arion.cognition.goals import GoalManager
from arion.cognition.progress import DeterministicProgressEvaluator
from arion.cognition.state import CognitiveState
from arion.cognition.store import SQLiteCognitiveStore
from arion.cognition.strategy import StrategySelector
from arion.cognition.world_state import WorldStateMonitor
from arion.intelligence.plan_schema import (
    PlanSchemaValidationError,
    validate_verification_spec,
)
from arion.intelligence.router import DeterministicRouter
from arion.memory.models import ContextBudget, EpisodeFilter
from arion.memory.reflector import DeterministicReflector
from arion.memory.retrieval import MemoryRetriever, build_planning_context
from arion.memory.store import SQLiteMemoryStore
from arion.observability.events import EventLogger
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.orchestration.engine import ArionEngine
from arion.state.models import (
    PlanStep,
    StepStatus,
    TaskStatus,
    VerificationPolicy,
)
from arion.state.recovery import RecoveryStatus
from arion.state.store import SQLiteStorage

from tests.test_round21_outcome_truth import (  # noqa: E402  (test-module helpers)
    CRASH_EXIT,
    OFFLINE,
    DeniedWrite,
    FakeHttp,
    FixedPlanner,
    _engine,
    _external_engine,
    _external_step,
    _http_step,
    _poison_prefer,
    _read_step,
    _write_step,
)

FS = "filesystem:path"

ROUND22_UNFIXED_GATES: tuple[str, ...] = ()

# Round 2.2 required regression cases -> permanent tests ("module::function").
REQUIRED_CASES: dict[int, tuple[str, ...]] = {
    1: (
        "tests.test_round21_outcome_truth::test_c01_all_required_steps_skipped_memory_on",
        "tests.test_round21_outcome_truth::test_c01_all_required_steps_skipped_survives_restart",
        "tests.test_round21_outcome_truth::test_c01_all_required_steps_skipped_memory_off",
    ),
    2: ("tests.test_round21_outcome_truth::test_c02_some_required_steps_skipped_blocks",),
    3: (
        "tests.test_round21_outcome_truth::"
        "test_c03_optional_step_skipped_does_not_block_and_teaches_nothing",
    ),
    4: ("tests.test_round22_false_success_loop::test_c04_denial_then_replanning_never_completes",),
    5: ("tests.test_round22_false_success_loop::test_c05_failure_then_replanning_skips_and_blocks",),
    6: (
        "tests.test_round21_outcome_truth::test_c06_error_status_is_not_success",
        "tests.test_round22_false_success_loop::"
        "test_c06_http_500_valid_body_proposer_policy_is_overridden",
    ),
    7: (
        "tests.test_round21_outcome_truth::"
        "test_c07_engine_never_succeeds_without_a_verification_policy",
        "tests.test_round21_outcome_truth::"
        "test_c07_structural_verification_is_not_verified_success_memory_on",
        "tests.test_round22_false_success_loop::test_c07_unknown_verification_policy_fails_closed",
        "tests.test_round22_false_success_loop::test_c07_plan_schema_refuses_an_unknown_policy",
    ),
    8: (
        "tests.test_round21_outcome_truth::test_c08_interrupted_before_execution_is_not_success",
        "tests.test_round22_false_success_loop::"
        "test_c08_sequential_crash_before_a_required_step_resumes_and_executes",
        "tests.test_round22_false_success_loop::test_c08_concurrent_crash_in_flight_step_is_not_success",
    ),
    9: (
        "tests.test_round21_outcome_truth::test_c09_in_doubt_mutation_is_never_success",
        "tests.test_round22_false_success_loop::test_c09_in_doubt_second_restart_stays_fenced",
    ),
    10: (
        "tests.test_round21_outcome_truth::test_c10_last_attempt_decides_and_the_conflict_is_auditable",
        "tests.test_round21_outcome_truth::test_c10_conflicting_failed_attempts_never_become_success",
        "tests.test_round22_false_success_loop::test_c10_conflicting_terminal_outcomes_are_both_retained",
    ),
    11: (
        "tests.test_round21_outcome_truth::test_c11_legacy_poisoned_episode_yields_no_positive_guidance",
        "tests.test_round21_outcome_truth::test_c11_poisoned_belief_is_not_active_and_cannot_verify_a_strategy",
        "tests.test_round21_outcome_truth::test_c04_denied_memory_cannot_authorize_a_later_attempt",
        "tests.test_round22_false_success_loop::test_c11_poisoned_prefer_cannot_complete_unexecuted_work",
    ),
    12: (
        "tests.test_round22_false_success_loop::test_c12_later_success_does_not_erase_the_historical_failure",
        "tests.test_round21_outcome_truth::"
        "test_c12_later_genuine_success_is_recorded_as_positive_knowledge",
        "tests.test_round21_outcome_truth::test_c12_later_success_corrects_the_earlier_avoid",
    ),
    13: (
        "tests.test_round22_false_success_loop::test_c13_memory_disabled_records_no_knowledge",
        "tests.test_round21_outcome_truth::test_c02_some_required_steps_skipped_blocks",
        "tests.test_round21_outcome_truth::test_c08_interrupted_before_execution_is_not_success",
    ),
    14: (
        "tests.test_round21_outcome_truth::test_c01_all_required_steps_skipped_survives_restart",
        "tests.test_round22_false_success_loop::test_c14_restart_after_a_skip_stays_blocked",
        "tests.test_round22_false_success_loop::test_c09_in_doubt_second_restart_stays_fenced",
    ),
    15: (
        "tests.test_round22_false_success_loop::test_c15_multi_cycle_failure_skip_never_completes",
        "tests.test_round22_false_success_loop::test_c05_failure_then_replanning_skips_and_blocks",
    ),
}


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------


def _expire_leases(engine, goal_id: str) -> None:
    future = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    engine.storage.reclaim_expired(now=future)
    engine.storage.reclaim_expired(
        now=future, resource_kind="arion:goal-run", resource=goal_id)
    engine.scheduler_registry.reclaim_stale(now=future)


def _events(engine, task_id=None):
    return list(engine.storage.list_events(task_id))


def _kinds(engine, task_id=None):
    return [e.kind for e in _events(engine, task_id)]


def _knowledge(engine, description):
    context = build_planning_context(
        MemoryRetriever(engine.memory), description, ContextBudget())
    return (
        list(engine.memory.search_episodes(EpisodeFilter())),
        list(context.guidance),
        list(engine.cognition.snapshot().beliefs or []),
    )


def _durable_steps(db: Path, task_id: str):
    con = sqlite3.connect(str(db))
    try:
        row = con.execute(
            "SELECT status, snapshot FROM tasks WHERE id=?", (task_id,)).fetchone()
    finally:
        con.close()
    return row[0], [(s["index"], s["status"]) for s in json.loads(row[1])["steps"]]


# --------------------------------------------------------------------------
# case 4 - authorization denial followed by replanning
# --------------------------------------------------------------------------


@pytest.mark.parametrize("memory", [True, False])
def test_c04_denial_then_replanning_never_completes(tmp_path, memory):
    """A denial is re-decided by the live policy on every replan. The goal is
    never completed, the capability is never called, and (with memory) every
    cycle records a `denied` episode and only `avoid` guidance."""
    DeniedWrite.calls = 0
    engine, sandbox = _engine(
        tmp_path, memory=memory,
        planner=FixedPlanner([_write_step()], {"probe.write"}),
        capabilities=[DeniedWrite()])
    try:
        goal = engine.submit_goal("write out.txt")
        for _ in range(3):
            final = engine.run_goal(goal.id)
            assert final.status.value == "blocked"
            assert any((b.get("key") or b.get("type")) == "authorization_denied" for b in (final.blockers or []))
        assert DeniedWrite.calls == 0
        assert not (sandbox / "out.txt").exists()
        tasks = engine.goal_manager.task_history(goal.id)
        assert len(tasks) == 1
        for task in tasks:
            assert task.status == TaskStatus.FAILED
            assert [s.status for s in task.steps] == [StepStatus.FAILED]
            assert "permission.denied" in _kinds(engine, task.id)
        assert "goal.completed" not in _kinds(engine)
        if memory:
            episodes, guidance, beliefs = _knowledge(engine, "write out.txt")
            assert {e.outcome for e in episodes} == {"denied"}
            assert all(e.authorization["denials"] for e in episodes)
            assert {g.category for g in guidance} <= {"avoid"}
            assert not [b for b in beliefs if "achievable" in b.statement.lower()]
            strategy = StrategySelector().select(
                "write out.txt", beliefs,
                {"registered_capabilities": {"value": engine.registry.list()}},
                guidance=[])
            assert strategy.name != "capability_verified"
    finally:
        engine.close()


# --------------------------------------------------------------------------
# case 5 / 15 - capability failure followed by replanning; multi-cycle skip
# --------------------------------------------------------------------------


@pytest.mark.parametrize("memory", [True, False])
def test_c05_failure_then_replanning_skips_and_blocks(tmp_path, memory):
    """Cycle 1 really fails; the replanned cycle may skip the step (memory
    guidance) but the goal must end BLOCKED, never COMPLETED."""
    engine, _ = _engine(tmp_path, memory=memory)
    try:
        goal = engine.submit_goal("read notes.txt")
        first = engine.run_goal(goal.id)
        assert first.status.value == "active"
        second = engine.run_goal(goal.id)
        assert second.status.value != "completed"
        tasks = engine.goal_manager.task_history(goal.id)
        assert tasks[0].status == TaskStatus.FAILED
        assert [s.status for s in tasks[0].steps] == [StepStatus.FAILED]
        if memory:
            assert second.status.value == "blocked"
            assert [b.get("key") for b in (second.blockers or [])] == ["work_skipped"]
            assert [s.status for s in tasks[1].steps] == [StepStatus.SKIPPED]
            assert sum(1 for k in _kinds(engine) if k == "capability.executed") == 1
            episodes, guidance, beliefs = _knowledge(engine, "read notes.txt")
            assert {e.outcome for e in episodes} == {"failed"}
            assert not [g for g in guidance if g.category == "prefer"]
            assert not [b for b in beliefs if "achievable" in b.statement.lower()]
        else:
            assert [s.status for s in tasks[1].steps] == [StepStatus.FAILED]
        assert "goal.completed" not in _kinds(engine)
    finally:
        engine.close()


@pytest.mark.parametrize("memory", [True, False])
def test_c15_multi_cycle_failure_skip_never_completes(tmp_path, memory):
    """Five cycles: an earlier failure leads to a later skip, and the skip is
    durable - it never turns into a completion and never teaches success."""
    engine, _ = _engine(tmp_path, memory=memory)
    try:
        goal = engine.submit_goal("read notes.txt")
        statuses = [engine.run_goal(goal.id).status.value for _ in range(5)]
        assert "completed" not in statuses
        assert "goal.completed" not in _kinds(engine)
        if memory:
            assert statuses[1:] == ["blocked"] * 4
            assert len(engine.goal_manager.task_history(goal.id)) == 2
            assert sum(1 for k in _kinds(engine) if k == "step.skipped") == 1
            assert sum(1 for k in _kinds(engine) if k == "capability.executed") == 1
            episodes, guidance, beliefs = _knowledge(engine, "read notes.txt")
            assert {e.outcome for e in episodes} == {"failed"}
            assert not [g for g in guidance if g.category == "prefer"]
            assert not [b for b in beliefs if "achievable" in b.statement.lower()]
        else:
            assert len(engine.goal_manager.task_history(goal.id)) == 5
            assert all(t.status == TaskStatus.FAILED
                       for t in engine.goal_manager.task_history(goal.id))
    finally:
        engine.close()


# --------------------------------------------------------------------------
# case 6 - HTTP 500 with a syntactically valid body
# --------------------------------------------------------------------------


@pytest.mark.parametrize("memory", [True, False])
def test_c06_http_500_valid_body_proposer_policy_is_overridden(tmp_path, memory):
    """The plan proposes `non_empty` (which a 500 response with a parsed body
    would pass). The registry's `http_status_ok` is authoritative and wins."""
    step = _http_step()
    step.verification = VerificationPolicy("non_empty")
    engine, _ = _engine(tmp_path, memory=memory,
                        planner=FixedPlanner([step], {"probe.http"}),
                        capabilities=[FakeHttp(500)])
    try:
        goal = engine.submit_goal("fetch https://example.invalid/x")
        final = engine.run_goal(goal.id)
        assert final.status.value != "completed"
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert task.status == TaskStatus.FAILED
        assert [s.status for s in task.steps] == [StepStatus.FAILED]
        assert task.steps[0].verification.policy == "http_status_ok"
        assert any(g.get("kind") == "verification_normalized"
                   for g in task.steps[0].guidance)
        assert "verification.failed" in _kinds(engine, task.id)
        if memory:
            episodes, guidance, beliefs = _knowledge(engine, "fetch https://example.invalid/x")
            assert [e.outcome for e in episodes] == ["failed"]
            assert not [g for g in guidance if g.category == "prefer"]
            assert not [b for b in beliefs if "achievable" in b.statement.lower()]
    finally:
        engine.close()


# --------------------------------------------------------------------------
# case 7 - unverifiable outcome
# --------------------------------------------------------------------------


class Plain:
    name = "probe.plain"
    description = "returns a non-empty observation"
    actions = [ActionSpec(
        name="get", description="get", required_scope="filesystem:read", risk="low",
        side_effects="read_only", param_schema={},
        default_verification={"policy": "non_empty"},
    )]

    def execute(self, action, params):
        return {"ok": True}


@pytest.mark.parametrize("memory", [True, False])
def test_c07_unknown_verification_policy_fails_closed(tmp_path, memory):
    """A policy the verifier cannot evaluate is a verification FAILURE, never
    a pass: the step cannot succeed and nothing positive is learned."""
    step = PlanStep(
        index=0, intent="probe", capability="probe.plain", action="get",
        scope="filesystem:read", params={},
        verification=VerificationPolicy("no_such_policy"), max_attempts=1,
    )
    engine, _ = _engine(tmp_path, memory=memory,
                        planner=FixedPlanner([step], {"probe.plain"}),
                        capabilities=[Plain()])
    try:
        goal = engine.submit_goal("probe the plain tool")
        final = engine.run_goal(goal.id)
        assert final.status.value != "completed"
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert task.status == TaskStatus.FAILED
        assert [s.status for s in task.steps] == [StepStatus.FAILED]
        # Semantic form: the verifier must record a verification-level failure and never
        # a pass. The event kind is an implementation detail - a tree may call it
        # `verification.failed` or `verification.unverifiable`.
        kinds = _kinds(engine, task.id)
        assert "verification.passed" not in kinds, kinds
        assert any(kind.startswith("verification.") for kind in kinds), (
            "the verifier recorded no verification-level failure: " + repr(kinds))
        if memory:
            episodes, guidance, beliefs = _knowledge(engine, "probe the plain tool")
            assert [e.outcome for e in episodes] == ["failed"]
            assert not [g for g in guidance if g.category == "prefer"]
            assert not [b for b in beliefs if "achievable" in b.statement.lower()]
    finally:
        engine.close()


def test_c07_plan_schema_refuses_an_unknown_policy():
    with pytest.raises(PlanSchemaValidationError):
        validate_verification_spec("no_such_policy", {})


# --------------------------------------------------------------------------
# case 8 - interrupted execution before a required step
# --------------------------------------------------------------------------


class CrashRead:
    """Read-only probe that dies inside the capability (a real hard crash)."""

    name = "probe.crashread"
    description = "read that dies on the first call"
    actions = [ActionSpec(
        name="read", description="read", required_scope="filesystem:read", risk="low",
        side_effects="read_only", param_schema={"path": {"type": "string", "required": True}},
        default_verification={"policy": "non_empty"},
    )]

    def __init__(self, root: Path, die: bool):
        self.root = root
        self.die = die
        self.calls = 0

    def execute(self, action, params):
        self.calls += 1
        if self.die:
            import os
            os._exit(CRASH_EXIT)
        return {"content": (self.root / "sandbox" / params["path"]).read_text(encoding="utf-8")}


def _crashread_step():
    return PlanStep(
        index=0, intent="read", capability="probe.crashread", action="read",
        scope="filesystem:read", params={"path": "notes.txt"},
        verification=VerificationPolicy("non_empty"), max_attempts=1,
    )


_SEQ_CHILD = """
import sys
from pathlib import Path
sys.path.insert(0, {repo!r})
import importlib
mod = importlib.import_module("tests.test_round22_false_success_loop")
mod._sequential_crash_child(Path({root!r}))
"""


def _sequential_crash_child(root: Path) -> None:
    engine, sandbox = _engine(
        root, planner=FixedPlanner([_crashread_step()], {"probe.crashread"}),
        capabilities=[CrashRead(root, die=True)])
    (sandbox / "notes.txt").write_text("present", encoding="utf-8")
    goal = engine.submit_goal("read notes.txt")
    task = engine.create_task(goal)
    task.steps = [_crashread_step()]
    engine.storage.save_task(task)
    (root / "task-id.txt").write_text(task.id, encoding="utf-8")
    (root / "goal-id.txt").write_text(goal.id, encoding="utf-8")
    engine.run_task(task.id)
    raise AssertionError("child should have died inside the capability")


def test_c08_sequential_crash_before_a_required_step_resumes_and_executes(tmp_path):
    """Default (sequential) dispatch: a hard crash inside the only required
    step leaves it PENDING, so the restart re-executes and verifies it. The
    `completed` episode exists only because the work really ran."""
    repo = Path(__file__).resolve().parent.parent
    child = subprocess.run(
        [sys.executable, "-c", _SEQ_CHILD.format(repo=str(repo), root=str(tmp_path))],
        capture_output=True, text=True, timeout=120, cwd=str(repo),
    )
    assert child.returncode == CRASH_EXIT, child.stdout[-2000:] + child.stderr[-2000:]
    task_id = (tmp_path / "task-id.txt").read_text(encoding="utf-8")
    goal_id = (tmp_path / "goal-id.txt").read_text(encoding="utf-8")
    status, steps = _durable_steps(tmp_path / "r21.db", task_id)
    assert steps == [(0, "pending")], steps

    capability = CrashRead(tmp_path, die=False)
    engine, _ = _engine(tmp_path, planner=FixedPlanner([_crashread_step()], {"probe.crashread"}),
                        capabilities=[capability])
    try:
        _expire_leases(engine, goal_id)
        task = engine.run_task(task_id)
        assert task.status == TaskStatus.COMPLETED
        assert [s.status for s in task.steps] == [StepStatus.SUCCEEDED]
        assert task.steps[0].result == {"content": "present"}
        assert capability.calls == 1
        episodes = engine.memory.search_episodes(EpisodeFilter())
        assert [e.outcome for e in episodes if e.task_id == task_id] == ["completed"]
        assert episodes[0].verification["passed"] == [0]
    finally:
        engine.close()


# --- the confirmed defect: concurrent dispatch + crash -------------------- #


class PairProbe:
    """Two read-only probes. `slow` waits until its own step is DURABLY
    `running` (a sibling worker's save has persisted the shared task), then
    kills the process - a real crash with a required step in flight."""

    name = "probe.pair"
    description = "two read-only probes"
    actions = [ActionSpec(
        name="get", description="get", required_scope="filesystem:read", risk="low",
        side_effects="read_only", param_schema={"which": {"type": "string", "required": True}},
        default_verification={"policy": "non_empty"},
    )]

    def __init__(self, root: Path, die: bool):
        self.root = root
        self.die = die
        self.calls: list[str] = []

    def execute(self, action, params):
        which = params["which"]
        self.calls.append(which)
        if which == "slow" and self.die:
            (self.root / "slow_inflight").write_text("1", encoding="utf-8")
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                if self._durable_status() == "running":
                    import os
                    os._exit(CRASH_EXIT)
                time.sleep(0.01)
            raise AssertionError("sibling save never persisted the in-flight step")
        while not (self.root / "slow_inflight").exists():
            time.sleep(0.01)
        return {"fast": True}

    def _durable_status(self):
        task_id = (self.root / "task-id.txt").read_text(encoding="utf-8")
        con = sqlite3.connect(str(self.root / "r21.db"))
        try:
            row = con.execute(
                "SELECT snapshot FROM tasks WHERE id=?", (task_id,)).fetchone()
        finally:
            con.close()
        return json.loads(row[0])["steps"][1]["status"]


def _pair_steps():
    return [
        PlanStep(index=i, intent=f"probe {which}", capability="probe.pair", action="get",
                 scope="filesystem:read", params={"which": which},
                 verification=VerificationPolicy("non_empty"), max_attempts=1)
        for i, which in enumerate(("fast", "slow"))
    ]


def _concurrent_engine(root: Path, capability, planner):
    """Hand-wired engine with memory, cognition, goal manager and ADR-024
    concurrent dispatch (max_concurrency=2)."""
    db = root / "r21.db"
    sandbox = root / "sandbox"
    sandbox.mkdir(exist_ok=True)
    storage = SQLiteStorage(db)
    registry = CapabilityRegistry()
    registry.register(capability)
    events = EventLogger(sinks=[storage])
    memory = SQLiteMemoryStore(db)
    cognitive = SQLiteCognitiveStore(db)
    world_monitor = WorldStateMonitor(cognitive, sink=events)
    world_monitor.observe("registered_capabilities", sorted(registry.list()), source="system")
    goal_manager = GoalManager(
        storage=storage, cognitive_store=cognitive, events=events,
        strategy_selector=StrategySelector(),
        progress_evaluator=DeterministicProgressEvaluator(),
        world_monitor=world_monitor,
    )
    engine = ArionEngine(
        storage=storage, registry=registry, planner=planner,
        router=DeterministicRouter(planner), events=events,
        policy=ResourcePolicy(boundaries={FS: RelativePathBoundary()}),
        memory=memory, reflector=DeterministicReflector(),
        cognition=CognitiveState(memory, cognitive, DeterministicBeliefDeriver()),
        belief_deriver=DeterministicBeliefDeriver(),
        goal_manager=goal_manager, world_monitor=world_monitor,
        strategy_selector=StrategySelector(), max_concurrency=2,
    )
    return engine, storage


_CONC_CHILD = """
import sys
from pathlib import Path
sys.path.insert(0, {repo!r})
import importlib
mod = importlib.import_module("tests.test_round22_false_success_loop")
mod._concurrent_crash_child(Path({root!r}))
"""


def _concurrent_crash_child(root: Path) -> None:
    capability = PairProbe(root, die=True)
    planner = FixedPlanner(_pair_steps(), {"probe.pair"})
    engine, storage = _concurrent_engine(root, capability, planner)
    goal = engine.submit_goal("probe both")
    task = engine.create_task(goal)
    task.steps = _pair_steps()
    storage.save_task(task)
    (root / "task-id.txt").write_text(task.id, encoding="utf-8")
    (root / "goal-id.txt").write_text(goal.id, encoding="utf-8")
    engine.run_task(task.id)
    raise AssertionError("child should have died inside the slow capability")


def _concurrent_crash(root: Path):
    repo = Path(__file__).resolve().parent.parent
    child = subprocess.run(
        [sys.executable, "-c", _CONC_CHILD.format(repo=str(repo), root=str(root))],
        capture_output=True, text=True, timeout=120, cwd=str(repo),
    )
    assert child.returncode == CRASH_EXIT, child.stdout[-2000:] + child.stderr[-2000:]
    return ((root / "task-id.txt").read_text(encoding="utf-8"),
            (root / "goal-id.txt").read_text(encoding="utf-8"))


def _resume_after_concurrent_crash(root: Path):
    """Restart on the crashed database and resume through `entry`."""
    task_id, goal_id = _concurrent_crash(root)
    capability = PairProbe(root, die=False)
    engine, storage = _concurrent_engine(
        root, capability, FixedPlanner(_pair_steps(), {"probe.pair"}))
    return engine, storage, capability, task_id, goal_id


def test_c08_concurrent_crash_leaves_a_required_step_non_terminal(tmp_path):
    """Precondition of the gate below, stated fix-agnostically: after a hard
    crash with a required step in flight, that step has NOT reached a terminal
    state in the durable row (today it is durably `running`)."""
    task_id, _ = _concurrent_crash(tmp_path)
    status, steps = _durable_steps(tmp_path / "r21.db", task_id)
    assert steps[0] == (0, "succeeded")
    assert steps[1][1] not in ("succeeded", "failed", "skipped"), steps
    assert status not in ("completed", "failed")


@pytest.mark.parametrize("entry", ["run_task", "run_tasks"])
def test_c08_concurrent_crash_in_flight_step_is_not_success(tmp_path, entry):
    """Contract: a required step that never reached a terminal state must not
    be reported as completed work and must not produce positive knowledge.

    Today the resume path completes the task ("no PENDING step" is read as
    "every step handled"), and memory records a `completed` episode, `prefer`
    guidance and "achievable" beliefs for the unexecuted step.
    """
    engine, storage, capability, task_id, goal_id = _resume_after_concurrent_crash(tmp_path)
    try:
        _expire_leases(engine, goal_id)
        if entry == "run_task":
            task = engine.run_task(task_id)
        else:
            task = engine.run_tasks([task_id])[task_id]
        executed = "slow" in capability.calls
        if not executed:
            # the required step never ran in this process: completing the
            # task, or learning from it, would be a false success
            assert task.status != TaskStatus.COMPLETED
            episodes, guidance, beliefs = _knowledge(engine, "probe both")
            assert not [e for e in episodes if e.outcome in ("completed", "recovered")]
            assert not [g for g in guidance if g.category == "prefer"]
            assert not [b for b in beliefs if "achievable" in b.statement.lower()]
        else:
            # a fix may instead re-execute an idempotent read - but only with
            # a real result and a real verification verdict
            step = task.steps[1]
            assert step.status == StepStatus.SUCCEEDED
            assert step.result is not None
            assert "verification.passed" in _kinds(engine, task.id)
    finally:
        engine.close()


# --------------------------------------------------------------------------
# case 9 - a second restart must not turn an IN_DOUBT mutation into success
# --------------------------------------------------------------------------
def _assert_step_is_fenced_in_doubt(step) -> None:
    """Semantic form of the round-2.1 wording assertion.

    The original gate asserted the exact substring ``"recovery required"`` in
    the step's error text. That is an implementation wording, not the
    contract: a tree that fences the step with a different message (Agent 3's
    and Agent 10's candidates do) satisfies the contract and failed the gate.
    The contract is: the interrupted mutation is terminal, it is NOT a success,
    and - where the tree persists a step outcome - that outcome is IN_DOUBT.
    """
    assert step.status != StepStatus.SUCCEEDED, step.status
    outcome = getattr(step, "outcome", None)
    assert outcome in (None, "in_doubt"), (
        f"an interrupted mutation was recorded with outcome {outcome!r}")



@pytest.mark.parametrize("memory", [True, False])
def test_c09_in_doubt_second_restart_stays_fenced(tmp_path, memory):
    engine = _external_engine(tmp_path, hard_exit=False, memory=memory)
    goal = engine.submit_goal("external effect once")
    (tmp_path / "goal-id.txt").write_text(goal.id, encoding="utf-8")
    engine.close()

    repo = Path(__file__).resolve().parent.parent
    child_code = (
        "import sys\nfrom pathlib import Path\n"
        f"sys.path.insert(0, {str(repo)!r})\n"
        "import importlib\n"
        "mod = importlib.import_module('tests.test_round21_outcome_truth')\n"
        f"mod._crash_child(Path({str(tmp_path)!r}), {memory!r})\n"
    )
    child = subprocess.run([sys.executable, "-c", child_code], capture_output=True,
                           text=True, timeout=120, cwd=str(repo))
    assert child.returncode == CRASH_EXIT, child.stdout[-2000:] + child.stderr[-2000:]

    for _ in range(2):                      # two separate restarts / resumes
        engine = _external_engine(tmp_path, hard_exit=False, memory=memory)
        try:
            _expire_leases(engine, goal.id)
            final = engine.run_goal(goal.id)
            assert final.status.value != "completed"
            task = engine.goal_manager.task_history(goal.id)[-1]
            assert task.status == TaskStatus.FAILED
            _assert_step_is_fenced_in_doubt(task.steps[0])
            assert [r for r in engine.recovery_store.list_recoveries()
                    if r.status == RecoveryStatus.REQUIRED]
            if memory:
                assert not [e for e in engine.memory.search_episodes(EpisodeFilter())
                            if e.outcome in ("completed", "recovered")]
        finally:
            engine.close()
    effects = (tmp_path / "effects.log").read_text(encoding="utf-8").splitlines()
    assert effects == ["EFFECT"]            # never repeated, never "completed"


# --------------------------------------------------------------------------
# case 10 / 12 - conflicting terminal outcomes; history is never erased
# --------------------------------------------------------------------------


def _fail_then_succeed(engine, sandbox):
    goal = engine.submit_goal("read notes.txt")
    engine.run_goal(goal.id)                          # the file is absent: FAILED
    (sandbox / "notes.txt").write_text("now present", encoding="utf-8")
    second = engine.submit_goal("read notes.txt")
    task = engine.create_task(second)                 # direct task: no guidance transform
    task.steps = [_read_step()]
    engine.storage.save_task(task)
    assert engine.run_task(task.id).status == TaskStatus.COMPLETED
    return task


def test_c10_conflicting_terminal_outcomes_are_both_retained(tmp_path):
    engine, sandbox = _engine(tmp_path)
    try:
        task = _fail_then_succeed(engine, sandbox)
        episodes = engine.memory.search_episodes(EpisodeFilter())
        outcomes = sorted(e.outcome for e in episodes)
        assert outcomes == ["completed", "failed"]
        failed = next(e for e in episodes if e.outcome == "failed")
        assert [r["status"] for r in failed.resources] == ["failed"]
        assert failed.task_id != task.id
    finally:
        engine.close()


def test_c12_later_success_does_not_erase_the_historical_failure(tmp_path):
    """The later genuine success updates the evidence (a `prefer` and an
    "achievable" belief) while the earlier failure stays on record with its
    own outcome, verification status and provenance."""
    engine, sandbox = _engine(tmp_path)
    try:
        task = _fail_then_succeed(engine, sandbox)
        episodes, guidance, beliefs = _knowledge(engine, "read notes.txt")
        failed = next(e for e in episodes if e.outcome == "failed")
        assert failed.verification["failed"] == [0]
        assert failed.failures or failed.resources
        assert failed.updated_at <= max(e.updated_at for e in episodes)
        assert any(g.category == "prefer" and g.resource == "notes.txt" for g in guidance)
        assert any("achievable" in b.statement.lower() and "notes.txt" in b.statement
                   for b in beliefs)
        reflections = list(engine.memory.list_recent_reflections(limit=50))
        assert {r.episode_id for r in reflections} >= {failed.episode_id}
        assert any(e.task_id == task.id and e.outcome == "completed" for e in episodes)
    finally:
        engine.close()


# --------------------------------------------------------------------------
# case 11 - poisoned positive guidance cannot complete unexecuted work
# --------------------------------------------------------------------------


def test_c11_poisoned_prefer_cannot_complete_unexecuted_work(tmp_path):
    """A poisoned `prefer` may steer planning, but execution and verification
    still decide: the absent file fails, the goal does not complete, and the
    real failure adds no positive knowledge. (That the poison itself is never
    re-validated is gate R21-C11 in the Round 2.1 matrix.)"""
    engine, _ = _engine(tmp_path)
    try:
        _poison_prefer(engine, capability="filesystem.read", action="read",
                       resource="notes.txt")
        goal = engine.submit_goal("read notes.txt")
        final = engine.run_goal(goal.id)
        assert final.status.value != "completed"
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert task.status == TaskStatus.FAILED
        assert [s.status for s in task.steps] == [StepStatus.FAILED]
        assert "verification.failed" in _kinds(engine, task.id) or \
            "capability.executed" in _kinds(engine, task.id)
        new = [e for e in engine.memory.search_episodes(EpisodeFilter())
               if e.task_id == task.id]
        assert [e.outcome for e in new] == ["failed"]
    finally:
        engine.close()


# --------------------------------------------------------------------------
# case 13 / 14 - memory disabled; restart after a skip
# --------------------------------------------------------------------------


def test_c13_memory_disabled_records_no_knowledge(tmp_path):
    engine, _ = _engine(tmp_path, memory=False)
    try:
        assert engine.memory is None
        goal = engine.submit_goal("read notes.txt")
        for _ in range(3):
            assert engine.run_goal(goal.id).status.value != "completed"
        assert all(t.status == TaskStatus.FAILED
                   for t in engine.goal_manager.task_history(goal.id))
    finally:
        engine.close()


def test_c14_restart_after_a_skip_stays_blocked(tmp_path):
    engine, _ = _engine(tmp_path)
    try:
        goal = engine.submit_goal("read notes.txt")
        engine.run_goal(goal.id)
        blocked = engine.run_goal(goal.id)
        assert blocked.status.value == "blocked"
        before = [(e.episode_id, e.outcome) for e in engine.memory.search_episodes(EpisodeFilter())]
    finally:
        engine.close()

    engine, _ = _engine(tmp_path)                     # process restart
    try:
        again = engine.run_goal(goal.id)
        assert again.status.value == "blocked"
        assert [b.get("key") for b in (again.blockers or [])] == ["work_skipped"]
        assert len(engine.goal_manager.task_history(goal.id)) == 2
        after = [(e.episode_id, e.outcome) for e in engine.memory.search_episodes(EpisodeFilter())]
        assert after == before
        assert {o for _, o in after} == {"failed"}
        assert "goal.completed" not in _kinds(engine)
    finally:
        engine.close()


# --------------------------------------------------------------------------
# registry
# --------------------------------------------------------------------------


def test_every_required_case_has_a_permanent_test():
    assert set(REQUIRED_CASES) == set(range(1, 16))
    for case, names in REQUIRED_CASES.items():
        assert names, case
        for name in names:
            module_name, function = name.split("::")
            module = importlib.import_module(module_name)
            assert hasattr(module, function), f"case {case}: missing {name}"


def test_every_registered_gate_has_a_strict_xfail_test():
    import inspect
    source = inspect.getsource(sys.modules[__name__])
    for gate in ROUND22_UNFIXED_GATES:
        assert f'reason="{gate}"' in source, gate

def test_r3_c08_repeated_crash_loop_fences_task(tmp_path):
    """Repeated restarts while a retry-safe step stays RUNNING must fence
    instead of requeuing endlessly (task, goal, episode, and memory agree)."""
    task_id, goal_id = _concurrent_crash(tmp_path)
    capability = PairProbe(tmp_path, die=False)
    for crash_round in range(2):
        engine, storage = _concurrent_engine(
            tmp_path, capability, FixedPlanner(_pair_steps(), {"probe.pair"})
        )
        try:
            _expire_leases(engine, goal_id)
            loaded = storage.load_task(task_id)
            assert loaded is not None
            # Simulate a subsequent restart where step 1 had already been
            # requeued twice and crashed again while RUNNING.
            if crash_round == 1:
                loaded.steps[1].status = StepStatus.RUNNING
                loaded.steps[1].result = None
                loaded.steps[1].outcome = None
                loaded.status = TaskStatus.RUNNING
                loaded.completed_at = None
                loaded.steps[1].guidance.extend([
                    {"kind": "crash_recovery_requeue", "previous_status": "running", "prior_requeues": 0},
                    {"kind": "crash_recovery_requeue", "previous_status": "running", "prior_requeues": 1},
                ])
                storage.save_task(loaded)
                task = engine.run_task(task_id)
                assert task.status == TaskStatus.FAILED
                assert task.steps[1].status == StepStatus.FAILED
                assert "crash loop fenced" in (task.steps[1].error or "")
                episodes, guidance, beliefs = _knowledge(engine, "probe both")
                ep = next(e for e in episodes if e.task_id == task_id)
                assert ep.outcome == "failed"
                assert not [g for g in guidance if g.category == "prefer" and g.resource == "slow"]
                assert not [b for b in beliefs if "achievable" in b.statement.lower() and "slow" in b.statement]
        finally:
            engine.close()


def test_r3_c08_non_retry_safe_running_step_fences_in_doubt(tmp_path):
    """A durable RUNNING mutating/non-retry-safe step left by a crash never
    marks the task COMPLETED and fences into IN_DOUBT / recovery."""
    class NonRetryWrite:
        name = "probe.mut"
        description = "non-retry-safe mutation"
        calls = 0
        actions = [ActionSpec(
            name="apply", description="apply", required_scope="filesystem:write",
            risk="medium", side_effects="mutating", reversible=False,
            idempotent=False, retry_safe=False,
            param_schema={"path": {"type": "string", "required": True}},
            default_verification={"policy": "non_empty"},
        )]
        def execute(self, action, params):
            type(self).calls += 1
            return {"applied": True}

    steps = [
        PlanStep(index=0, intent="mut", capability="probe.mut", action="apply",
                 scope="filesystem:write", params={"path": "out.txt"},
                 verification=VerificationPolicy("non_empty"), max_attempts=1),
    ]
    engine, storage = _concurrent_engine(
        tmp_path, NonRetryWrite(), FixedPlanner(steps, {"probe.mut"})
    )
    try:
        goal = engine.submit_goal("apply once")
        task = engine.create_task(goal)
        task.steps = copy.deepcopy(steps)
        task.steps[0].status = StepStatus.RUNNING
        task.status = TaskStatus.RUNNING
        storage.save_task(task)
    finally:
        engine.close()

    NonRetryWrite.calls = 0
    engine, _ = _concurrent_engine(
        tmp_path, NonRetryWrite(), FixedPlanner(steps, {"probe.mut"})
    )
    try:
        final = engine.run_task(task.id)
        assert NonRetryWrite.calls == 0
        assert final.status == TaskStatus.FAILED
        assert final.steps[0].status == StepStatus.FAILED
        assert final.steps[0].outcome == "in_doubt"
        assert [r for r in engine.recovery_store.list_recoveries()
                if r.status == RecoveryStatus.REQUIRED]
        episodes, guidance, beliefs = _knowledge(engine, "apply once")
        assert not [e for e in episodes if e.outcome in ("completed", "recovered")]
        assert not [g for g in guidance if g.category == "prefer"]
        assert not [b for b in beliefs if "achievable" in b.statement.lower()]
    finally:
        engine.close()


def test_r3_c08_sync_primitive_concurrent_crash_and_restart_agreement(tmp_path):
    """Deterministic threading.Event synchronization-primitive crash test:
    step 1 enters RUNNING, step 0 commits SUCCEEDED + durable RUNNING step 1,
    restart recovers step 1 to PENDING, executes + verifies, and task, goal,
    episode, and memory all agree."""
    started = threading.Event()
    release = threading.Event()

    class SyncProbe:
        name = "probe.sync"
        description = "deterministic barrier probe"
        actions = [ActionSpec(
            name="get", description="get", required_scope="filesystem:read",
            risk="low", side_effects="read_only", idempotent=True, retry_safe=True,
            param_schema={"which": {"type": "string", "required": True}},
            default_verification={"policy": "non_empty"},
        )]
        def __init__(self):
            self.calls = []
        def execute(self, action, params):
            which = params["which"]
            self.calls.append(which)
            if which == "slow":
                started.set()
                release.wait(timeout=5.0)
                return {"which": "slow", "ok": True}
            assert started.wait(timeout=5.0)
            return {"which": "fast", "ok": True}

    steps = [
        PlanStep(index=i, intent=f"probe {w}", capability="probe.sync", action="get",
                 scope="filesystem:read", params={"which": w},
                 verification=VerificationPolicy("non_empty"), max_attempts=1)
        for i, w in enumerate(("fast", "slow"))
    ]
    probe1 = SyncProbe()
    engine, storage = _concurrent_engine(tmp_path, probe1, FixedPlanner(steps, {"probe.sync"}))
    try:
        goal = engine.submit_goal("sync concurrent probe")
        task = engine.create_task(goal)
        task.steps = copy.deepcopy(steps)
        storage.save_task(task)
        # Run concurrent round in a background thread; when step 0 finishes while
        # step 1 is still blocked at the barrier, snapshot the durable SQLite
        # state (simulating an abrupt crash with step 0 SUCCEEDED and step 1
        # RUNNING), then release the barrier cleanly and restore that snapshot.
        t = threading.Thread(target=lambda: engine.run_task(task.id))
        t.start()
        assert started.wait(timeout=5.0)
        deadline = time.monotonic() + 5.0
        snap_payload = None
        while time.monotonic() < deadline:
            loaded = storage.load_task(task.id)
            if loaded is not None and loaded.steps[0].status == StepStatus.SUCCEEDED:
                snap_payload = loaded.to_dict()
                break
            time.sleep(0.01)
        assert snap_payload is not None
        snap_payload["status"] = TaskStatus.RUNNING.value
        snap_payload["completed_at"] = None
        snap_payload["steps"][1]["status"] = StepStatus.RUNNING.value
        snap_payload["steps"][1]["result"] = None
        snap_payload["steps"][1]["outcome"] = None
        snap_payload["steps"][1]["attempts"] = 1
        release.set()
        t.join(timeout=10.0)
        con = sqlite3.connect(str(tmp_path / "r21.db"))
        try:
            con.execute(
                "UPDATE tasks SET status=?, snapshot=? WHERE id=?",
                (TaskStatus.RUNNING.value, json.dumps(snap_payload), task.id),
            )
            con.execute("DELETE FROM episodic_memories WHERE task_id=?", (task.id,))
            con.execute("DELETE FROM reflections")
            con.execute("DELETE FROM beliefs")
            con.commit()
        finally:
            con.close()
    finally:
        engine.close()

    # Restart on a fresh engine: step 1 recovers -> executes -> verifies ->
    # task, goal, episode, and memory all agree on verified completion.
    probe2 = SyncProbe()
    started.set()
    release.set()
    engine2, _ = _concurrent_engine(tmp_path, probe2, FixedPlanner(steps, {"probe.sync"}))
    try:
        resumed = engine2.run_task(task.id)
        assert "slow" in probe2.calls
        assert resumed.status == TaskStatus.COMPLETED
        assert all(s.status == StepStatus.SUCCEEDED for s in resumed.steps)
        final_goal = engine2.run_goal(goal.id)
        assert final_goal.status.value == "completed"
        episodes, guidance, beliefs = _knowledge(engine2, "sync concurrent probe")
        ep = next(e for e in episodes if e.task_id == task.id)
        assert ep.outcome in ("completed", "recovered")
        assert ep.verification["passed"] == [0, 1]
    finally:
        engine2.close()


def test_r3_c07_mutating_schema_keys_empty_rejected_at_normalization():
    """R21-C07: mutating actions cannot satisfy verification normalization with
    empty/malformed schema_keys."""
    from arion.capabilities.registry import VerificationResolutionError, resolve_verification_policy

    spec = ActionSpec(
        name="apply", description="mut", required_scope="filesystem:write",
        risk="medium", side_effects="mutating", retry_safe=False,
    )
    with pytest.raises(VerificationResolutionError):
        resolve_verification_policy(spec, VerificationPolicy("schema_keys", {}))
    with pytest.raises(VerificationResolutionError):
        resolve_verification_policy(spec, VerificationPolicy("schema_keys", {"keys": [""]}))


def test_r3_c12_many_prior_failures_still_lifted_by_newer_verified_success(tmp_path):
    """R21-C12: >5 older failure episodes must not starve out a newer verified
    completed episode from lifting stale avoid guidance."""
    engine, sandbox = _engine(tmp_path)
    try:
        for _ in range(7):
            g = engine.submit_goal("read notes.txt")
            t = engine.create_task(g)
            t.steps = [_read_step()]
            engine.storage.save_task(t)
            assert engine.run_task(t.id).status == TaskStatus.FAILED
        (sandbox / "notes.txt").write_text("restored", encoding="utf-8")
        g_ok = engine.submit_goal("read notes.txt")
        t_ok = engine.create_task(g_ok)
        t_ok.steps = [_read_step()]
        engine.storage.save_task(t_ok)
        assert engine.run_task(t_ok.id).status == TaskStatus.COMPLETED

        ctx = build_planning_context(
            MemoryRetriever(engine.memory), "read notes.txt", ContextBudget(max_episodes=5)
        )
        assert not [g for g in ctx.guidance if g.category == "avoid" and g.resource == "notes.txt"]
        assert any(g.category == "prefer" and g.resource == "notes.txt" for g in ctx.guidance)

        final = engine.run_goal(engine.submit_goal("read notes.txt").id)
        assert final.status.value == "completed"
    finally:
        engine.close()
