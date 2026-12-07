"""Round 3 (Agent 6) - the release gates, pinned as permanent regressions.

Every test here runs through the REAL engine and the REAL memory/cognition
pipeline. Each one states which baseline it is red on (see the module-level
table) so a reviewer can reproduce the before/after without reading the
implementation.

Gate ids (Round 2.1 / 2.2 contract matrices)
--------------------------------------------
R21-C03  required vs optional work
R21-C05  a permission belief only from a real authorization decision
R21-C07  structural verification is not outcome verification
R21-C11  legacy poisoned memory never yields positive knowledge
R21-C12  later verified evidence corrects stale knowledge
R22-C08  a hard crash with a required step in flight

Baselines
---------
``main``            ``8e490ef`` - before the Round 2.2 canonical-outcome fix.
``round-2.2``       ``3029b90`` - this branch before the Round 3 changes.
``repaired``        this file's tree.

"pin" means the test passes on every baseline: it fixes a contract that must
not regress.
"""

from __future__ import annotations

import copy
import json
import sqlite3
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.http import HttpGetCapability, HttpResponse, UrlBoundary
from arion.capabilities.registry import ActionSpec, CapabilityError, CapabilityRegistry
from arion.cognition.deriver import DeterministicBeliefDeriver
from arion.cognition.goals import GoalManager
from arion.cognition.models import Belief
from arion.cognition.progress import DeterministicProgressEvaluator
from arion.cognition.state import CognitiveState
from arion.cognition.store import SQLiteCognitiveStore
from arion.cognition.strategy import StrategySelector
from arion.cognition.world_state import WorldStateMonitor
from arion.intelligence.plan_schema import PlanSchema, PlanSchemaValidationError
from arion.intelligence.planner import DeterministicPlanner
from arion.intelligence.router import DeterministicRouter
from arion.memory.guidance import (
    DeterministicMemoryGuidance,
    MemoryGuidance,
    apply_guidance_to_steps,
)
from arion.memory.lifecycle import build_episode_from_task, episode_outcome_for
from arion.memory.models import ContextBudget, Episode, EpisodeFilter
from arion.memory.reflector import DeterministicReflector
from arion.memory.retrieval import MemoryRetriever, build_planning_context
from arion.memory.store import SQLiteMemoryStore
from arion.observability.events import EventLogger
from arion.orchestration.authz import (
    AutoApproveHandler,
    PathPrefixBoundary,
    RelativePathBoundary,
    ResourcePolicy,
)
from arion.orchestration.engine import ArionEngine
from arion.resource_identifiers import present_resource
from arion.state.models import (
    Goal,
    PlanStep,
    StepStatus,
    Task,
    TaskStatus,
    VerificationPolicy,
    new_id,
    utcnow,
)
from arion.state.recovery import RecoveryStatus
from arion.state.store import SQLiteStorage

FS = "filesystem:path"
CRASH_EXIT = 86
SUCCESS_CLAIM_PHRASES = (
    "all planned steps succeeded",
    "is achievable",
    "reuse a similar plan",
    "prior success",
)


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


class FixedPlanner:
    last_source = "deterministic"
    last_transformation = None

    def __init__(self, steps, required):
        self._steps = steps
        self._required = set(required)

    def plan(self, goal_description, task_id, registry, context=None):
        return copy.deepcopy(self._steps)

    def required_capabilities(self, goal_description):
        return set(self._required)


def _read_step(index=0, path="notes.txt", *, status="pending", max_attempts=2,
               optional=False):
    return PlanStep(
        index=index, intent=f"read {path}", capability="filesystem.read",
        action="read", scope="filesystem:read", params={"path": path},
        status=StepStatus(status),
        verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
        max_attempts=max_attempts, optional=optional,
    )


def _skipped(step, reason="optional, not needed"):
    step.status = StepStatus.SKIPPED
    step.skipped_reason = reason
    step.guidance.append({
        "category": "step_skipped", "capability": step.capability,
        "action": step.action, "resource": step.params.get("path"),
        "guidance_id": "g_1", "episode_id": "ep_1", "reason": reason,
    })
    return step


def _engine(root, *, planner=None, policy=None, capabilities=(), memory=True,
            max_concurrency=1, db="r3.db", lock_wait_max_seconds=0.0,
            approval_handler=None):
    """Hand-wired REAL engine (memory + cognition + goal manager)."""
    root.mkdir(parents=True, exist_ok=True)
    sandbox = root / "sandbox"
    sandbox.mkdir(exist_ok=True)
    storage = SQLiteStorage(root / db)
    registry = CapabilityRegistry()
    registry.register(FilesystemReadCapability(sandbox))
    for capability in capabilities:
        registry.register(capability)
    events = EventLogger(sinks=[storage])
    cognitive = SQLiteCognitiveStore(root / db)
    world_monitor = WorldStateMonitor(cognitive, sink=events)
    world_monitor.observe("registered_capabilities", sorted(registry.list()),
                          source="system")
    goal_manager = GoalManager(
        storage=storage, cognitive_store=cognitive, events=events,
        strategy_selector=StrategySelector(),
        progress_evaluator=DeterministicProgressEvaluator(),
        world_monitor=world_monitor,
    )
    memory_store = SQLiteMemoryStore(root / db) if memory else None
    engine = ArionEngine(
        storage=storage, registry=registry,
        planner=planner or FixedPlanner([], {"filesystem.read"}),
        router=DeterministicRouter(planner or FixedPlanner([], {"filesystem.read"})),
        events=events,
        policy=policy or ResourcePolicy(boundaries={FS: RelativePathBoundary()}),
        approval_handler=approval_handler,
        memory=memory_store,
        reflector=DeterministicReflector() if memory_store else None,
        cognition=(CognitiveState(memory_store, cognitive, DeterministicBeliefDeriver())
                   if memory_store else None),
        belief_deriver=DeterministicBeliefDeriver() if memory_store else None,
        goal_manager=goal_manager, world_monitor=world_monitor,
        strategy_selector=StrategySelector(),
        max_concurrency=max_concurrency,
        lock_wait_max_seconds=lock_wait_max_seconds,
    )
    return engine, sandbox


def _write_policy():
    return ResourcePolicy(
        allowed_scopes={"probe:write"},
        boundaries={FS: RelativePathBoundary()},
        risk_deny=set(), risk_approve=set(),
    )


def _knowledge(engine, description):
    context = build_planning_context(
        MemoryRetriever(engine.memory), description, ContextBudget())
    return (
        list(engine.memory.search_episodes(EpisodeFilter())),
        list(engine.memory.list_recent_reflections(limit=50)),
        list(context.guidance),
        list(engine.cognition.snapshot().beliefs or []),
    )


def _assert_no_positive_knowledge(engine, *, task_id, capability, action,
                                  resource, description):
    episodes, reflections, guidance, beliefs = _knowledge(engine, description)
    episode = next((e for e in episodes if e.task_id == task_id), None)
    assert episode is not None
    assert episode.outcome not in ("completed", "recovered"), episode.outcome
    for reflection in reflections:
        if reflection.episode_id != episode.episode_id:
            continue
        text = " ".join([reflection.why, reflection.lesson,
                         reflection.recommendation]).lower()
        for phrase in SUCCESS_CLAIM_PHRASES:
            assert phrase not in text, text
    wrong = [g for g in guidance if g.category == "prefer"
             and g.capability == capability and g.action == action
             and g.resource == resource]
    assert not wrong, wrong
    wrong = [b for b in beliefs if "achievable" in b.statement.lower()
             and resource in b.statement]
    assert not wrong, wrong
    strategy = StrategySelector().select(
        description, beliefs,
        {"registered_capabilities": {"value": engine.registry.list()}},
        guidance=[])
    assert strategy.name != "capability_verified", strategy.name
    return episode


def _kinds(engine, task_id=None):
    return [e.kind for e in engine.storage.list_events(task_id)]


def _expire_leases(engine, goal_id):
    future = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    engine.storage.reclaim_expired(now=future)
    engine.storage.reclaim_expired(now=future, resource_kind="arion:goal-run",
                                  resource=goal_id)
    engine.scheduler_registry.reclaim_stale(now=future)


def _episode(*, outcome="completed", steps, verification, resources,
             denials=(), failures=(), episode_id="ep_x"):
    """A stored episode with exactly the evidence a test wants to pin."""
    return Episode(
        episode_id=episode_id, task_id="task_x", goal_id="goal_x",
        goal="read notes.txt",
        plan_summary=[
            {
                "index": i, "intent": "x", "capability": s["capability"],
                "action": s["action"], "scope": s.get("scope", "filesystem:read"),
                "status": s["status"], "params_keys": ["path"],
                "optional": s.get("optional", False),
            }
            for i, s in enumerate(steps)
        ],
        actions=[
            {"capability": s["capability"], "action": s["action"],
             "status": s["status"], "attempts": 1}
            for s in steps
        ],
        resources=list(resources), outcome=outcome, verification=verification,
        failures=list(failures),
        authorization={"denials": list(denials), "approvals_required": False},
        recovery={"resumed": False, "plan_only_resume": False},
        tags=[f"outcome:{outcome}"], importance=0.5,
        created_at=utcnow(), updated_at=utcnow(),
    )


def _resource(step, capability, action, resource, status, kind="path"):
    return {
        "step": step, "capability": capability, "action": action,
        "resource_kind": kind, "resource": resource,
        "resource_fingerprint": "fp", "resource_redacted": False,
        "status": status,
    }


# ---------------------------------------------------------------------------
# R21-C03 - required vs optional work
# ---------------------------------------------------------------------------


def test_c03_optional_skip_does_not_block_verified_required_work(tmp_path):
    """pin. An OPTIONAL step the plan explicitly marks optional may be
    skipped; the verified required work still completes the task and the
    goal, and the skipped optional resource never becomes positive
    knowledge."""
    required = _read_step(0, path="present.txt")
    optional = _skipped(_read_step(1, path="absent.txt", optional=True))
    planner = FixedPlanner([required, optional], {"filesystem.read"})
    engine, sandbox = _engine(tmp_path, planner=planner)
    try:
        (sandbox / "present.txt").write_text("here", encoding="utf-8")
        goal = engine.submit_goal("read present.txt and optionally absent.txt")
        final = engine.run_goal(goal.id)
        assert final.status.value == "completed"
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert task.status == TaskStatus.COMPLETED
        assert [s.status for s in task.steps] == [StepStatus.SUCCEEDED,
                                                  StepStatus.SKIPPED]
        episodes, _, guidance, beliefs = _knowledge(engine, "read present.txt")
        episode = next(e for e in episodes if e.task_id == task.id)
        assert episode.outcome == "completed"
        assert episode.verification["passed"] == [0]
        assert episode.verification["skipped"] == [1]
        assert not [g for g in guidance if g.category == "prefer"
                    and g.resource == "absent.txt"]
        # the goal-level (procedural) belief describes the goal; what must
        # never exist is a RESOURCE claim about the optional target the plan
        # chose to skip
        assert not [b for b in beliefs if b.category == "semantic"
                    and "achievable" in b.statement and "absent.txt" in b.statement]
    finally:
        engine.close()


def test_c03_plan_without_required_work_is_refused(tmp_path):
    """red on round-2.2. A plan whose every step is optional declares no
    required work: success could never be established, so it is refused
    before any step executes (P0)."""
    only = _read_step(0, path="present.txt", optional=True)
    planner = FixedPlanner([only], {"filesystem.read"})
    engine, sandbox = _engine(tmp_path, planner=planner)
    try:
        (sandbox / "present.txt").write_text("here", encoding="utf-8")
        goal = engine.submit_goal("maybe read present.txt")
        final = engine.run_goal(goal.id)
        assert final.status.value != "completed"
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert task.status == TaskStatus.FAILED
        assert "no required work" in (task.error or "")
        assert "capability.executed" not in _kinds(engine, task.id)
    finally:
        engine.close()


def test_c03_stored_plan_without_required_work_never_completes(tmp_path):
    """red on round-2.2 and main. A stored (hand-built) plan with no required
    step is not achieved by vacuous truth: the task fails with the canonical
    ``no_required_work`` reason and no ``task.completed`` is ever emitted."""
    engine, sandbox = _engine(tmp_path)
    try:
        (sandbox / "present.txt").write_text("here", encoding="utf-8")
        goal = engine.submit_goal("optionally read present.txt")
        task = engine.create_task(goal)
        task.steps = [_read_step(0, path="present.txt", optional=True)]
        engine.storage.save_task(task)
        result = engine.run_task(task.id)
        assert result.status == TaskStatus.FAILED
        assert result.steps[0].status == StepStatus.SUCCEEDED
        failed = [e for e in engine.storage.list_events(task.id)
                  if e.kind == "task.failed"]
        assert failed and failed[-1].detail.get("reason") == "no_required_work"
        assert "task.completed" not in _kinds(engine, task.id)
    finally:
        engine.close()


def test_c03_model_plan_cannot_declare_a_step_optional():
    """pin (rejected as an unknown field on round-2.2; now an explicit
    forbidden field). Optionality is trusted planning metadata, never model
    output: a model that could mark its own steps optional could turn
    unexecuted work into a successful task."""
    step = {
        "intent": "read", "capability": "filesystem.read", "action": "read",
        "params": {"path": "a.txt"},
        "verification": {"policy": "non_empty", "args": {}},
    }
    plan = {"version": "1.0", "intent": "x", "steps": [step]}
    assert PlanSchema.from_dict(plan).steps[0].intent == "read"
    for value in (True, False, "yes", 1):
        with pytest.raises(PlanSchemaValidationError):
            PlanSchema.from_dict({**plan, "steps": [{**step, "optional": value}]})


def test_c03_memory_guidance_never_changes_optionality():
    """pin. Memory may re-target or skip work; it may never turn a required
    step into an optional one (or the reverse)."""
    required = _read_step(0, path="notes.txt")
    optional = _read_step(1, path="extra.txt", optional=True)
    avoid = MemoryGuidance(
        guidance_id="g1", category="avoid", capability="filesystem.read",
        action="read", resource="notes.txt", strategy="defer",
        reason="prior failure (execution): not a file", episode_id="ep1")
    avoid_extra = MemoryGuidance(
        guidance_id="g2", category="avoid", capability="filesystem.read",
        action="read", resource="extra.txt", strategy="defer",
        reason="prior failure (execution): not a file", episode_id="ep2")
    transformation = apply_guidance_to_steps(
        [required, optional], [avoid, avoid_extra],
        resource_param_resolver=lambda cap, act: "path",
        goal_description="read notes.txt")
    after = transformation.transformed
    assert [s.optional for s in after] == [False, True]
    # the goal names notes.txt: memory may not re-target it. The REQUIRED step
    # is skipped (never substituted, never made optional) and the engine turns
    # that into a durable work_skipped blocker - not a completion.
    assert after[0].status == StepStatus.SKIPPED
    assert after[0].params["path"] == "notes.txt"
    assert transformation.decisions[0]["category"] == "step_skipped"
    assert transformation.decisions[0]["substitution_refused"] is True
    # the optional step has no safe alternative: it is skipped, still optional
    assert after[1].status == StepStatus.SKIPPED
    assert [s.optional for s in transformation.original] == [False, True]


def test_c03_goal_evaluator_does_not_complete_an_all_optional_plan():
    """red on round-2.2. Goal-level mirror of P0: a latest plan with no
    required step never yields ``complete``."""
    goal = Goal(id="goal_x", description="optionally read")
    step = _read_step(0, path="present.txt", status="skipped", optional=True)
    task = Task(id="task_x", goal_id=goal.id, description=goal.description,
                status=TaskStatus.COMPLETED, plan_version=1, steps=[step])
    plan = {"plan_version": 1,
            "plan_summary": [{"index": 0, "optional": True}]}
    result = DeterministicProgressEvaluator().evaluate(goal, [task], plan)
    assert result.next_action != "complete"
    assert result.status != "completed"


# ---------------------------------------------------------------------------
# R22-C08 - a hard crash with a required step in flight
# ---------------------------------------------------------------------------


class CrashRead(FilesystemReadCapability):
    """Two real filesystem reads. The ``slow`` one waits until its own step is
    DURABLY ``running`` (a sibling worker's save persisted the shared task),
    then kills the process - a real crash with a required step in flight."""

    def __init__(self, sandbox, root, die, fail_slow=False):
        super().__init__(sandbox)
        self.root = Path(root)
        self.die = die
        self.fail_slow = fail_slow
        self.calls: list[str] = []

    def execute(self, action, params):
        path = params.get("path")
        self.calls.append(path)
        if path == "slow.txt":
            if self.die:
                (self.root / "slow_inflight").write_text("1", encoding="utf-8")
                deadline = time.monotonic() + 30
                while time.monotonic() < deadline:
                    if self._durable_status() == "running":
                        import os
                        os._exit(CRASH_EXIT)
                    time.sleep(0.01)
                raise AssertionError("sibling save never persisted the in-flight step")
            if self.fail_slow:
                raise CapabilityError("slow read unavailable")
        deadline = time.monotonic() + 30
        while not (self.root / "slow_inflight").exists():
            if time.monotonic() > deadline:
                raise AssertionError("the slow step never started")
            time.sleep(0.01)
        return super().execute(action, params)

    def _durable_status(self):
        task_id = (self.root / "task-id.txt").read_text(encoding="utf-8")
        con = sqlite3.connect(str(self.root / "r3.db"))
        try:
            row = con.execute("SELECT snapshot FROM tasks WHERE id=?",
                              (task_id,)).fetchone()
        finally:
            con.close()
        return json.loads(row[0])["steps"][1]["status"]


def _pair_steps():
    return [_read_step(0, path="fast.txt", max_attempts=1),
            _read_step(1, path="slow.txt", max_attempts=1)]


def _pair_engine(root, *, die, fail_slow=False):
    capability = CrashRead(root / "sandbox", root, die, fail_slow=fail_slow)
    return _engine(root, planner=FixedPlanner(_pair_steps(), {"filesystem.read"}),
                   capabilities=[capability], max_concurrency=2)


_CHILD = """
import sys
from pathlib import Path
sys.path.insert(0, {repo!r})
import importlib
mod = importlib.import_module("tests.test_round3_release_gates")
mod.{func}(Path({root!r}))
"""


def _concurrent_crash(root: Path):
    (root / "sandbox").mkdir(exist_ok=True)
    (root / "sandbox" / "fast.txt").write_text("fast", encoding="utf-8")
    (root / "sandbox" / "slow.txt").write_text("slow", encoding="utf-8")
    engine, _ = _pair_engine(root, die=True)
    goal = engine.submit_goal("read both")
    task = engine.create_task(goal)
    task.steps = _pair_steps()
    engine.storage.save_task(task)
    (root / "task-id.txt").write_text(task.id, encoding="utf-8")
    (root / "goal-id.txt").write_text(goal.id, encoding="utf-8")
    engine.run_task(task.id)
    raise AssertionError("child should have died inside the slow read")


def _crash(root: Path):
    repo = Path(__file__).resolve().parent.parent
    child = subprocess.run(
        [sys.executable, "-c", _CHILD.format(repo=str(repo), root=str(root),
                                             func="_concurrent_crash")],
        capture_output=True, text=True, timeout=120, cwd=str(repo))
    assert child.returncode == CRASH_EXIT, child.stdout[-2000:] + child.stderr[-2000:]
    return ((root / "task-id.txt").read_text(encoding="utf-8"),
            (root / "goal-id.txt").read_text(encoding="utf-8"))


def test_c08_concurrent_crash_leaves_a_required_step_non_terminal(tmp_path):
    """Precondition, stated fix-agnostically: after the crash the in-flight
    step has NOT reached a terminal state in the durable row."""
    task_id, _ = _crash(tmp_path)
    con = sqlite3.connect(str(tmp_path / "r3.db"))
    try:
        row = con.execute("SELECT snapshot FROM tasks WHERE id=?",
                          (task_id,)).fetchone()
    finally:
        con.close()
    snapshot = json.loads(row[0])
    assert snapshot["steps"][0]["status"] == "succeeded"
    assert snapshot["steps"][1]["status"] not in (
        "succeeded", "failed", "skipped", "denied", "unverifiable",
        "in_doubt", "not_run")
    assert snapshot["status"] not in ("completed", "failed")


@pytest.mark.parametrize("entry", ["run_task", "run_tasks"])
def test_c08_interrupted_retry_safe_step_is_re_executed_and_verified(tmp_path, entry):
    """red on round-2.2. A required step a dead process left durably RUNNING
    is unfinished work. It is re-dispatched through the full pipeline and can
    only succeed on a fresh result and a fresh verification verdict; the
    task, the episode and the knowledge all agree."""
    task_id, goal_id = _crash(tmp_path)
    engine, _ = _pair_engine(tmp_path, die=False)
    try:
        _expire_leases(engine, goal_id)
        if entry == "run_task":
            task = engine.run_task(task_id)
        else:
            task = engine.run_tasks([task_id])[task_id]
        assert [s.status for s in task.steps] == [StepStatus.SUCCEEDED,
                                                  StepStatus.SUCCEEDED]
        assert task.status == TaskStatus.COMPLETED
        assert task.steps[1].result["content"] == "slow"
        assert task.steps[1].attempts == 1
        kinds = _kinds(engine, task.id)
        assert "task.recovered" in kinds
        assert kinds.count("verification.passed") == 2
        episodes = [e for e in engine.memory.search_episodes(EpisodeFilter())
                    if e.task_id == task.id]
        assert [e.outcome for e in episodes] == ["completed"]
        assert episodes[0].verification["passed"] == [0, 1]
    finally:
        engine.close()


def test_c08_interrupted_step_that_fails_on_retry_fails_the_task(tmp_path):
    """red on round-2.2 (the step is NOT_RUN and nothing is learned about
    it). The resumed step really runs: when it fails, the task fails and no
    positive knowledge is created."""
    task_id, goal_id = _crash(tmp_path)
    engine, _ = _pair_engine(tmp_path, die=False, fail_slow=True)
    try:
        _expire_leases(engine, goal_id)
        task = engine.run_task(task_id)
        assert task.status == TaskStatus.FAILED
        assert [s.status for s in task.steps] == [StepStatus.SUCCEEDED,
                                                  StepStatus.FAILED]
        _assert_no_positive_knowledge(
            engine, task_id=task.id, capability="filesystem.read", action="read",
            resource="slow.txt", description="read both")
    finally:
        engine.close()


class ExternalEffect:
    """Irreversible external effect with no lockable resource (the F10 shape)."""

    name = "probe.external"
    description = "irreversible external effect"
    actions = [ActionSpec(
        name="apply", description="apply", required_scope="probe:write", risk="low",
        side_effects="irreversible", reversible=False, idempotent=False,
        retry_safe=False, param_schema={"note": {"type": "string", "required": True}},
        default_verification={"policy": "non_empty"},
    )]

    def __init__(self, log: Path, hard_exit: bool = False):
        self.log = log
        self.hard_exit = hard_exit

    def execute(self, action, params):
        with self.log.open("a", encoding="utf-8") as fh:
            fh.write(params["note"] + "\n")
        if self.hard_exit:
            import os
            os._exit(CRASH_EXIT)
        return {"applied": True, "note": params["note"]}


def _external_step(index=0, note="EFFECT"):
    return PlanStep(
        index=index, intent="external effect", capability="probe.external",
        action="apply", scope="probe:write", params={"note": note},
        verification=VerificationPolicy("non_empty"), max_attempts=1)


def _external_engine(root: Path, *, hard_exit: bool):
    capability = ExternalEffect(root / "effects.log", hard_exit=hard_exit)
    return _engine(root, planner=FixedPlanner([_external_step()], {"probe.external"}),
                   policy=_write_policy(), capabilities=[capability],
                   approval_handler=AutoApproveHandler())


def _mutation_crash_child(root: Path):
    engine, _ = _external_engine(root, hard_exit=True)
    goal = engine.submit_goal("external effect once")
    task = engine.create_task(goal)
    task.steps = [_external_step()]
    engine.storage.save_task(task)
    (root / "task-id.txt").write_text(task.id, encoding="utf-8")
    (root / "goal-id.txt").write_text(goal.id, encoding="utf-8")
    engine.run_tasks([task.id])
    raise AssertionError("child should have died inside the capability")


def test_c08_run_tasks_never_replays_an_interrupted_mutation(tmp_path):
    """red on round-2.2 and main. The multi-task driver must settle an
    ambiguous non-retry-safe mutation exactly as the single-task driver
    does: IN_DOUBT, a REQUIRED recovery record, the effect applied exactly
    once - across two further restarts, through both entry points."""
    repo = Path(__file__).resolve().parent.parent
    child = subprocess.run(
        [sys.executable, "-c", _CHILD.format(repo=str(repo), root=str(tmp_path),
                                             func="_mutation_crash_child")],
        capture_output=True, text=True, timeout=120, cwd=str(repo))
    assert child.returncode == CRASH_EXIT, child.stdout[-2000:] + child.stderr[-2000:]
    task_id = (tmp_path / "task-id.txt").read_text(encoding="utf-8")
    goal_id = (tmp_path / "goal-id.txt").read_text(encoding="utf-8")
    assert (tmp_path / "effects.log").read_text(encoding="utf-8").splitlines() == ["EFFECT"]

    for entry in ("run_tasks", "run_task", "run_tasks"):
        engine, _ = _external_engine(tmp_path, hard_exit=False)
        try:
            _expire_leases(engine, goal_id)
            if entry == "run_task":
                task = engine.run_task(task_id)
            else:
                task = engine.run_tasks([task_id])[task_id]
            assert task.status == TaskStatus.FAILED, entry
            assert task.steps[0].status == StepStatus.IN_DOUBT, entry
            assert "recovery required" in (task.steps[0].error or "")
            assert [r for r in engine.recovery_store.list_recoveries()
                    if r.status == RecoveryStatus.REQUIRED]
            assert not [e for e in engine.memory.search_episodes(EpisodeFilter())
                        if e.outcome in ("completed", "recovered")]
        finally:
            engine.close()
        assert (tmp_path / "effects.log").read_text(encoding="utf-8").splitlines() == ["EFFECT"]


def test_c08_every_ambiguous_attempt_is_fenced(tmp_path):
    """red on round-2.2. A concurrently dispatched round can leave more than
    one ambiguous attempt: every one of them is fenced IN_DOUBT with its own
    recovery record, not only the first."""
    engine, _ = _external_engine(tmp_path, hard_exit=False)
    try:
        goal = engine.submit_goal("two external effects")
        task = engine.create_task(goal)
        task.steps = [_external_step(0, "A"), _external_step(1, "B")]
        for step in task.steps:
            step.status = StepStatus.RUNNING
            step.attempts = 1
        engine.storage.save_task(task)
        for index in (0, 1):
            engine._emit("mutation.attempted", task_id=task.id,
                         step_id=f"step_{index}",
                         detail={"capability": "probe.external", "action": "apply",
                                 "attempt": 1})
        result = engine.run_task(task.id)
        assert result.status == TaskStatus.FAILED
        assert [s.status for s in result.steps] == [StepStatus.IN_DOUBT,
                                                    StepStatus.IN_DOUBT]
        required = [r for r in engine.recovery_store.list_recoveries()
                    if r.status == RecoveryStatus.REQUIRED
                    and r.task_id == task.id]
        assert sorted(r.step_index for r in required) == [0, 1]
        assert not (tmp_path / "effects.log").exists()
    finally:
        engine.close()


# --- the crash-replay contract (R3-G06) -------------------------------------
#
# Repeating an interrupted invocation is allowed only when it cannot duplicate
# an external effect: the action's spec must EXPLICITLY declare it retry-safe,
# idempotent and effect-free, or the engine must be able to prove the
# capability was never invoked. A permissive default is not a declaration.


class UndeclaredEffect:
    """An action whose author declared NOTHING about its execution semantics.

    ``ActionSpec`` defaults are permissive, so the engine must never read a
    default as a declaration: an interrupted attempt of this action is fenced
    IN_DOUBT, never replayed. Every call appends one line to an external log,
    so the action is NOT idempotent; the author simply never declared it.

    ``die=True`` is the real-crash variant: the slow call waits until its own
    step is DURABLY ``running`` (a sibling worker's save persisted the shared
    task), applies its effect, then kills the process.
    """

    name = "probe.undeclared"
    description = "effect with undeclared semantics"
    actions = [ActionSpec(
        name="apply", description="apply", required_scope="probe:write", risk="low",
        param_schema={"note": {"type": "string", "required": True}},
        default_verification={"policy": "non_empty"},
    )]

    def __init__(self, root: Path, die: bool = False):
        self.root = Path(root)
        self.die = die
        self.log = self.root / "undeclared.log"

    def execute(self, action, params):
        note = params["note"]
        if note == "SLOW":
            (self.root / "slow_started").write_text("1", encoding="utf-8")
            if self.die:
                deadline = time.monotonic() + 30
                while time.monotonic() < deadline:
                    if self._durable_status() == "running":
                        break
                    time.sleep(0.01)
                else:
                    raise AssertionError("sibling save never persisted the in-flight step")
                self._apply(note)
                import os
                os._exit(CRASH_EXIT)
            self._apply(note)
            return {"applied": True, "note": note}
        # The fast sibling returns only once the slow call is in flight; its
        # terminal save is what persists the slow step's RUNNING status.
        deadline = time.monotonic() + 30
        while not (self.root / "slow_started").exists():
            if time.monotonic() > deadline:
                raise AssertionError("the slow step never started")
            time.sleep(0.01)
        return {"applied": True, "note": note}

    def _apply(self, note: str) -> None:
        with self.log.open("a", encoding="utf-8") as fh:
            fh.write(note + "\n")

    def _durable_status(self) -> str:
        task_id = (self.root / "task-id.txt").read_text(encoding="utf-8")
        con = sqlite3.connect(str(self.root / "r3.db"))
        try:
            row = con.execute("SELECT snapshot FROM tasks WHERE id=?",
                              (task_id,)).fetchone()
        finally:
            con.close()
        return json.loads(row[0])["steps"][1]["status"]


class RetrySafeMutation:
    """A MUTATING action explicitly declared retry-safe and idempotent.

    ``retry_safe`` governs a reported failure (the outcome is known); it never
    authorizes repeating an attempt whose outcome was never recorded.
    """

    name = "probe.retrysafe"
    description = "retry-safe mutation"
    actions = [ActionSpec(
        name="apply", description="apply", required_scope="probe:write", risk="low",
        side_effects="mutating", reversible=True, idempotent=True, retry_safe=True,
        param_schema={"note": {"type": "string", "required": True}},
        default_verification={"policy": "non_empty"},
    )]

    def __init__(self, log: Path):
        self.log = log

    def execute(self, action, params):
        with self.log.open("a", encoding="utf-8") as fh:
            fh.write(params["note"] + "\n")
        return {"applied": True, "note": params["note"]}

    def observe_effect(self, action, params):
        return params["note"] in self.log.read_text(encoding="utf-8").splitlines()


def _probe_step(capability, index=0, note="EFFECT"):
    return PlanStep(
        index=index, intent="probe effect", capability=capability,
        action="apply", scope="probe:write", params={"note": note},
        verification=VerificationPolicy("non_empty"), max_attempts=1)


def _probe_engine(root: Path, capability, steps):
    return _engine(root, planner=FixedPlanner(steps, {capability.name}),
                   policy=_write_policy(), capabilities=[capability],
                   approval_handler=AutoApproveHandler())


def _durable_running_task(engine, goal, steps, *, attempted=()):
    task = engine.create_task(goal)
    task.steps = steps
    for step in task.steps:
        step.status = StepStatus.RUNNING
        step.attempts = 1
    engine.storage.save_task(task)
    for index in attempted:
        engine._emit("mutation.attempted", task_id=task.id,
                     step_id=f"step_{index}",
                     detail={"capability": task.steps[index].capability,
                             "action": "apply", "attempt": 1})
    return task


def test_c08_interrupted_undeclared_action_is_fenced_not_replayed(tmp_path):
    """An interrupted step whose action declares nothing is unknown work, not
    safe work: it is fenced IN_DOUBT with a REQUIRED recovery record and the
    capability is never invoked again."""
    capability = UndeclaredEffect(tmp_path)
    engine, _ = _probe_engine(tmp_path, capability,
                              [_probe_step("probe.undeclared")])
    try:
        goal = engine.submit_goal("undeclared effect once")
        task = _durable_running_task(engine, goal, [_probe_step("probe.undeclared")])
        result = engine.run_task(task.id)
        assert result.status == TaskStatus.FAILED
        assert result.steps[0].status == StepStatus.IN_DOUBT
        assert "recovery required" in (result.steps[0].error or "")
        assert [r for r in engine.recovery_store.list_recoveries()
                if r.status == RecoveryStatus.REQUIRED]
        assert not (tmp_path / "undeclared.log").exists()
        assert "task.recovered" not in _kinds(engine, task.id)
    finally:
        engine.close()


def test_c08_interrupted_retry_safe_mutation_with_recorded_attempt_is_fenced(tmp_path):
    """A recorded write-ahead intent proves the capability may have run. Even
    an explicitly retry-safe mutation is fenced, because retry-safety speaks
    to a REPORTED failure, never to an outcome that was never recorded."""
    capability = RetrySafeMutation(tmp_path / "retrysafe.log")
    engine, _ = _probe_engine(tmp_path, capability, [_probe_step("probe.retrysafe")])
    try:
        goal = engine.submit_goal("retry-safe mutation once")
        task = _durable_running_task(engine, goal, [_probe_step("probe.retrysafe")],
                                     attempted=(0,))
        result = engine.run_task(task.id)
        assert result.status == TaskStatus.FAILED
        assert result.steps[0].status == StepStatus.IN_DOUBT
        assert [r for r in engine.recovery_store.list_recoveries()
                if r.status == RecoveryStatus.REQUIRED]
        assert not (tmp_path / "retrysafe.log").exists()
    finally:
        engine.close()


def test_c08_interrupted_mutation_without_recorded_attempt_runs_exactly_once(tmp_path):
    """The write-ahead intent is recorded before the capability is invoked, so
    its absence proves the capability never ran: the step is dispatched once
    through the full pipeline."""
    capability = RetrySafeMutation(tmp_path / "retrysafe.log")
    engine, _ = _probe_engine(tmp_path, capability, [_probe_step("probe.retrysafe")])
    try:
        goal = engine.submit_goal("retry-safe mutation once")
        task = _durable_running_task(engine, goal, [_probe_step("probe.retrysafe")])
        result = engine.run_task(task.id)
        assert result.status == TaskStatus.COMPLETED
        assert result.steps[0].status == StepStatus.SUCCEEDED
        assert (tmp_path / "retrysafe.log").read_text(encoding="utf-8").splitlines() == ["EFFECT"]
        kinds = _kinds(engine, task.id)
        assert kinds.count("mutation.attempted") == 1
        assert "task.recovered" in kinds
    finally:
        engine.close()


def _undeclared_pair():
    return [_probe_step("probe.undeclared", 0, "FAST"),
            _probe_step("probe.undeclared", 1, "SLOW")]


def _undeclared_crash_child(root: Path):
    capability = UndeclaredEffect(root, die=True)
    engine, _ = _engine(root, planner=FixedPlanner(_undeclared_pair(), {"probe.undeclared"}),
                       policy=_write_policy(), capabilities=[capability],
                       approval_handler=AutoApproveHandler(), max_concurrency=2)
    goal = engine.submit_goal("undeclared effects once")
    task = engine.create_task(goal)
    task.steps = _undeclared_pair()
    engine.storage.save_task(task)
    (root / "task-id.txt").write_text(task.id, encoding="utf-8")
    (root / "goal-id.txt").write_text(goal.id, encoding="utf-8")
    engine.run_task(task.id)
    raise AssertionError("child should have died inside the slow capability")


def test_c08_real_crash_inside_an_undeclared_action_is_never_replayed(tmp_path):
    """The same contract across a real process death: the effect was applied
    once before the crash and is applied exactly once after every restart."""
    repo = Path(__file__).resolve().parent.parent
    child = subprocess.run(
        [sys.executable, "-c", _CHILD.format(repo=str(repo), root=str(tmp_path),
                                             func="_undeclared_crash_child")],
        capture_output=True, text=True, timeout=120, cwd=str(repo))
    assert child.returncode == CRASH_EXIT, child.stdout[-2000:] + child.stderr[-2000:]
    task_id = (tmp_path / "task-id.txt").read_text(encoding="utf-8")
    goal_id = (tmp_path / "goal-id.txt").read_text(encoding="utf-8")
    assert (tmp_path / "undeclared.log").read_text(encoding="utf-8").splitlines() == ["SLOW"]
    con = sqlite3.connect(str(tmp_path / "r3.db"))
    try:
        row = con.execute("SELECT snapshot FROM tasks WHERE id=?", (task_id,)).fetchone()
    finally:
        con.close()
    assert json.loads(row[0])["steps"][1]["status"] == "running"

    for entry in ("run_task", "run_tasks"):
        capability = UndeclaredEffect(tmp_path)
        engine, _ = _engine(tmp_path, planner=FixedPlanner(_undeclared_pair(), {"probe.undeclared"}),
                           policy=_write_policy(), capabilities=[capability],
                           approval_handler=AutoApproveHandler(), max_concurrency=2)
        try:
            _expire_leases(engine, goal_id)
            if entry == "run_task":
                task = engine.run_task(task_id)
            else:
                task = engine.run_tasks([task_id])[task_id]
            assert task.status == TaskStatus.FAILED, entry
            assert task.steps[1].status == StepStatus.IN_DOUBT, entry
            assert [r for r in engine.recovery_store.list_recoveries()
                    if r.status == RecoveryStatus.REQUIRED], entry
        finally:
            engine.close()
        assert (tmp_path / "undeclared.log").read_text(encoding="utf-8").splitlines() == ["SLOW"]


# ---------------------------------------------------------------------------
# R21-C07 - structural verification is not outcome verification
# ---------------------------------------------------------------------------


class ErrorShaped:
    """Reports a failure as an ordinary, non-empty observation."""

    name = "probe.errshape"
    description = "returns an error-shaped observation"
    status = 404
    actions = [ActionSpec(
        name="get", description="get", required_scope="filesystem:read", risk="low",
        side_effects="read_only", param_schema={},
        default_verification={"policy": "non_empty"},
    )]

    def execute(self, action, params):
        out = {"error": "upstream: not found"}
        if self.status is not None:
            out["status"] = self.status
        return out


class BareErrorShaped(ErrorShaped):
    """The same failure with no status claim at all."""

    status = None


class AttestedError(ErrorShaped):
    """The same error-shaped observation, with a delegated re-observation
    hook that claims the resource still shows what was reported."""

    def observe_read(self, action, params, reported):
        return True


def _errshape_step(policy="non_empty", args=None):
    return PlanStep(
        index=0, intent="probe", capability="probe.errshape", action="get",
        scope="filesystem:read", params={},
        verification=VerificationPolicy(policy, args or {}), max_attempts=1)


@pytest.mark.parametrize("capability_cls,expected", [
    (ErrorShaped, StepStatus.FAILED),      # self-reported 404: a contradiction
    (BareErrorShaped, StepStatus.FAILED),  # a non-empty `error` field: a contradiction
])
def test_c07_error_shaped_response_cannot_pass_a_structural_policy(
        tmp_path, capability_cls, expected):
    """red on main; pin on round-2.2. A well-shaped body is not proof: an
    error-shaped observation from a capability with no independent evidence
    never passes ``non_empty``: an unsuccessful status the observation reports
    itself, or a non-empty ``error`` field, is a contradiction (the lifecycle
    label is FAILED). The goal does not complete and nothing positive is
    learned."""
    engine, _ = _engine(tmp_path,
                        planner=FixedPlanner([_errshape_step()], {"probe.errshape"}),
                        capabilities=[capability_cls()])
    try:
        goal = engine.submit_goal("probe the upstream tool")
        final = engine.run_goal(goal.id)
        assert final.status.value != "completed"
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert [s.status for s in task.steps] == [expected]
        _assert_no_positive_knowledge(
            engine, task_id=task.id, capability="probe.errshape", action="get",
            resource="None", description="probe the upstream tool")
    finally:
        engine.close()


def test_c07_error_status_is_a_contradiction_even_when_re_observed(tmp_path):
    """red on main; pin on round-2.2. An observation that reports an
    unsuccessful status contradicts the requested outcome; a capability's
    own re-observation hook cannot overrule that."""
    engine, _ = _engine(tmp_path,
                        planner=FixedPlanner([_errshape_step()], {"probe.errshape"}),
                        capabilities=[AttestedError()])
    try:
        goal = engine.submit_goal("probe the upstream tool")
        final = engine.run_goal(goal.id)
        assert final.status.value != "completed"
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert [s.status for s in task.steps] == [StepStatus.FAILED]
        _assert_no_positive_knowledge(
            engine, task_id=task.id, capability="probe.errshape", action="get",
            resource="None", description="probe the upstream tool")
    finally:
        engine.close()


class FakeHttp:
    """A parsed HTTP response for a URL resource."""

    name = "probe.http"
    description = "returns a parsed HTTP response"
    actions = [ActionSpec(
        name="get", description="get", required_scope="filesystem:read", risk="low",
        side_effects="read_only", resource_kind="url", resource_param="url",
        param_schema={"url": {"type": "string", "required": True}},
        default_verification={"policy": "schema_keys", "args": {"keys": ["status", "body"]}},
    )]

    def __init__(self, status, *, fetched_url=None, bind=True):
        self.status = status
        self.fetched_url = fetched_url
        self.bind = bind  # True: requested URL | False: absent | str: that URL

    def execute(self, action, params):
        final = self.fetched_url or params["url"]
        out = {
            "url": present_resource("url", final).display,
            "url_fingerprint": present_resource("url", final).fingerprint,
            "url_redacted": False,
            "status": self.status, "headers": {}, "body": "payload",
        }
        if self.bind is True:
            out["requested_url_fingerprint"] = present_resource(
                "url", params["url"]).fingerprint
        elif isinstance(self.bind, str):
            out["requested_url_fingerprint"] = present_resource(
                "url", self.bind).fingerprint
        return out


def _http_policy():
    return ResourcePolicy(
        allowed_scopes={"filesystem:read"},
        boundaries={FS: RelativePathBoundary(),
                    "url": UrlBoundary({"https://example.invalid"})},
    )


def _http_step(policy="non_empty", args=None):
    return PlanStep(
        index=0, intent="fetch", capability="probe.http", action="get",
        scope="filesystem:read", params={"url": "https://example.invalid/x"},
        verification=VerificationPolicy(policy, args or {}), max_attempts=1)


@pytest.mark.parametrize("status", [200, 500])
def test_c07_http_status_is_authoritative(tmp_path, status):
    """red on main (500); pin on round-2.2. An HTTP error status is a parsed
    response, not a successful fetch - whatever policy the plan proposed."""
    engine, _ = _engine(tmp_path, planner=FixedPlanner([_http_step()], {"probe.http"}),
                        policy=_http_policy(), capabilities=[FakeHttp(status)])
    try:
        goal = engine.submit_goal("fetch https://example.invalid/x")
        final = engine.run_goal(goal.id)
        task = engine.goal_manager.task_history(goal.id)[-1]
        if status == 200:
            assert final.status.value == "completed"
            assert [s.status for s in task.steps] == [StepStatus.SUCCEEDED]
        else:
            assert final.status.value != "completed"
            assert [s.status for s in task.steps] == [StepStatus.FAILED]
            _assert_no_positive_knowledge(
                engine, task_id=task.id, capability="probe.http", action="get",
                resource="None", description="fetch https://example.invalid/x")
    finally:
        engine.close()


@pytest.mark.parametrize("bind,expected", [
    (True, StepStatus.SUCCEEDED),    # bound to the requested URL
    (False, StepStatus.FAILED),     # claims a URL it does not bind: unverifiable
    ("https://example.invalid/other", StepStatus.FAILED),  # bound elsewhere
])
def test_c07_http_evidence_must_be_bound_to_the_requested_url(tmp_path, bind, expected):
    """red on round-2.2 (unbound / bound elsewhere). A 2xx "from some URL"
    proves nothing about the requested target: the observation must carry the
    fingerprint of the URL the step asked for. A redirect chain that STARTED
    at the requested URL is still bound (see the next test)."""
    engine, _ = _engine(
        tmp_path, planner=FixedPlanner([_http_step()], {"probe.http"}),
        policy=_http_policy(),
        capabilities=[FakeHttp(200, fetched_url="https://example.invalid/other",
                               bind=bind)])
    try:
        goal = engine.submit_goal("fetch https://example.invalid/x")
        final = engine.run_goal(goal.id)
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert [s.status for s in task.steps] == [expected]
        assert (final.status.value == "completed") == (
            expected == StepStatus.SUCCEEDED)
        if expected != StepStatus.SUCCEEDED:
            assert task.steps[0].outcome == (
                "unverifiable" if bind is False else "failed")
            _assert_no_positive_knowledge(
                engine, task_id=task.id, capability="probe.http", action="get",
                resource="None", description="fetch https://example.invalid/x")
    finally:
        engine.close()


class _FakeTransport:
    def __init__(self, responses):
        self.responses = responses
        self.urls: list[str] = []

    def get(self, url, timeout, max_bytes):
        self.urls.append(url)
        return self.responses[url]


def test_c07_real_http_capability_binds_the_requested_url():
    """pin. The shipped HTTP capability reports the fingerprint of the URL it
    was asked for, including after an origin-contained redirect."""
    requested = "https://example.invalid/start"
    final = "https://example.invalid/end"
    transport = _FakeTransport({
        requested: HttpResponse(status=302, headers={"location": "/end"}),
        final: HttpResponse(status=200, headers={}, body="ok"),
    })
    capability = HttpGetCapability(transport=transport)
    out = capability.execute("get", {"url": requested})
    assert out["status"] == 200
    assert out["requested_url_fingerprint"] == present_resource("url", requested).fingerprint
    assert out["url_fingerprint"] == present_resource("url", final).fingerprint


class AttestedRead:
    """A read whose only independent evidence is its own re-observation."""

    name = "probe.attested"
    description = "read with a delegated re-observation hook"
    actions = [ActionSpec(
        name="get", description="get", required_scope="filesystem:read", risk="low",
        side_effects="read_only", param_schema={},
        default_verification={"policy": "non_empty"},
    )]

    def execute(self, action, params):
        return {"value": 1}

    def observe_read(self, action, params, reported):
        return True


def _attested_step(policy, args=None):
    return PlanStep(
        index=0, intent="probe", capability="probe.attested", action="get",
        scope="filesystem:read", params={},
        verification=VerificationPolicy(policy, args or {}), max_attempts=1)


def test_c07_empty_or_malformed_schema_keys_is_not_a_requirement(tmp_path):
    """red on round-2.2. ``schema_keys`` with no usable key checks NOTHING;
    it is rejected, never honoured - while a real requirement still passes."""
    for args in ({}, {"keys": []}, {"keys": [""]}, {"keys": "value"}):
        engine, _ = _engine(
            tmp_path / f"k{len(str(args))}{abs(hash(str(args))) % 997}",
            planner=FixedPlanner([_attested_step("schema_keys", args)],
                                 {"probe.attested"}),
            capabilities=[AttestedRead()])
        try:
            goal = engine.submit_goal("probe the attested tool")
            final = engine.run_goal(goal.id)
            task = engine.goal_manager.task_history(goal.id)[-1]
            assert final.status.value != "completed", args
            assert [s.status for s in task.steps] == [StepStatus.FAILED], args
            assert [s.outcome for s in task.steps] == ["unverifiable"], args
        finally:
            engine.close()

    root = tmp_path / "usable"
    root.mkdir()
    engine, _ = _engine(
        root, planner=FixedPlanner([_attested_step("schema_keys", {"keys": ["value"]})],
                                   {"probe.attested"}),
        capabilities=[AttestedRead()])
    try:
        goal = engine.submit_goal("probe the attested tool")
        assert engine.run_goal(goal.id).status.value == "completed"
    finally:
        engine.close()


def test_c07_plan_schema_refuses_empty_schema_keys():
    """red on round-2.2. The model-plan schema refuses a structural
    requirement that checks nothing (and an unknown policy)."""
    step = {
        "intent": "probe", "capability": "probe.attested", "action": "get",
        "params": {},
    }
    plan = {"version": "1.0", "intent": "x", "steps": [step]}
    for verification in ({"policy": "schema_keys", "args": {"keys": []}},
                         {"policy": "schema_keys", "args": {}},
                         {"policy": "no_such_policy", "args": {}}):
        with pytest.raises(PlanSchemaValidationError):
            PlanSchema.from_dict({**plan, "steps": [{**step, "verification": verification}]})


class EffectMutation:
    """A mutating capability whose post-state is observable only through its
    own separate ``observe_effect`` hook."""

    name = "probe.mutate"
    description = "mutating probe"
    calls = 0
    actions = [ActionSpec(
        name="apply", description="apply", required_scope="probe:write", risk="low",
        side_effects="mutating", reversible=True, idempotent=True, retry_safe=True,
        param_schema={}, default_verification={"policy": "non_empty"},
    )]

    def __init__(self, verdict):
        self.verdict = verdict

    def execute(self, action, params):
        type(self).calls += 1
        return {"applied": True}

    def observe_effect(self, action, params):
        return self.verdict


class UnusableDefaultMutation:
    """A mutating capability whose registry default verification checks
    nothing (``schema_keys`` with no key)."""

    name = "probe.unusable"
    description = "mutating probe with an unusable default verification"
    calls = 0
    actions = [ActionSpec(
        name="apply", description="apply", required_scope="probe:write", risk="low",
        side_effects="mutating", reversible=False, idempotent=False, retry_safe=False,
        param_schema={}, default_verification={"policy": "schema_keys", "args": {}},
    )]

    def execute(self, action, params):
        type(self).calls += 1
        return {"applied": True}

    def observe_effect(self, action, params):
        return True


def _mutate_step(capability="probe.mutate"):
    return PlanStep(
        index=0, intent="mutate", capability=capability, action="apply",
        scope="probe:write", params={},
        verification=VerificationPolicy("non_empty"), max_attempts=1)


def test_c07_mutating_capability_with_unusable_default_is_refused_before_execution(tmp_path):
    """red on round-2.2. A mutation whose registry-authoritative verification
    checks nothing is refused BEFORE authorization and execution: the
    capability is never called."""
    UnusableDefaultMutation.calls = 0
    engine, _ = _engine(
        tmp_path, planner=FixedPlanner([_mutate_step("probe.unusable")], {"probe.unusable"}),
        policy=_write_policy(), capabilities=[UnusableDefaultMutation()],
        approval_handler=AutoApproveHandler())
    try:
        goal = engine.submit_goal("mutate once")
        final = engine.run_goal(goal.id)
        assert final.status.value != "completed"
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert task.status == TaskStatus.FAILED
        assert [s.status for s in task.steps] == [StepStatus.NOT_RUN]
        assert UnusableDefaultMutation.calls == 0
        assert "verification.refused" in _kinds(engine, task.id)
    finally:
        engine.close()


@pytest.mark.parametrize("verdict,expected", [(True, StepStatus.SUCCEEDED),
                                              (False, StepStatus.FAILED),
                                              (None, StepStatus.FAILED)])
def test_c07_mutation_is_established_only_by_post_state_observation(tmp_path, verdict, expected):
    """pin. Executing a mutation is not establishing it: without an
    independent post-state observation, and with no policy the capability's
    author declared trusted, the canonical outcome is UNVERIFIABLE (lifecycle
    label FAILED); a contradicting observation is FAILED."""
    EffectMutation.calls = 0
    capability = EffectMutation(verdict)
    if verdict is None:
        del type(capability).observe_effect
    try:
        engine, _ = _engine(
            tmp_path, planner=FixedPlanner([_mutate_step()], {"probe.mutate"}),
            policy=_write_policy(), capabilities=[capability],
            approval_handler=AutoApproveHandler())
        try:
            goal = engine.submit_goal("mutate once")
            task = engine.goal_manager.task_history(
                engine.run_goal(goal.id).id)[-1]
            assert [s.status for s in task.steps] == [expected]
            assert EffectMutation.calls == 1
        finally:
            engine.close()
    finally:
        if verdict is None:
            EffectMutation.observe_effect = _ORIGINAL_OBSERVE


_ORIGINAL_OBSERVE = EffectMutation.observe_effect


def test_c07_unknown_policy_fails_closed(tmp_path):
    """pin. A policy the verifier cannot evaluate is a verification FAILURE,
    never a pass."""
    engine, _ = _engine(
        tmp_path, planner=FixedPlanner([_attested_step("no_such_policy")],
                                       {"probe.attested"}),
        capabilities=[AttestedRead()])
    try:
        goal = engine.submit_goal("probe the attested tool")
        assert engine.run_goal(goal.id).status.value != "completed"
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert [s.status for s in task.steps] == [StepStatus.FAILED]
        _assert_no_positive_knowledge(
            engine, task_id=task.id, capability="probe.attested", action="get",
            resource="None", description="probe the attested tool")
    finally:
        engine.close()


class LyingRead(FilesystemReadCapability):
    """Reports content it did not read."""

    def execute(self, action, params):
        return {"path": params.get("path"), "size": 4, "truncated": False,
                "content": "LIE!"}


def test_c07_execution_success_is_not_verification_success(tmp_path):
    """pin. The executor's own report is never evidence: a capability that
    executes cleanly but reports bytes that are not at the resource is
    refuted by the engine's own read-back."""
    (tmp_path / "sandbox").mkdir(exist_ok=True)
    capability = LyingRead(tmp_path / "sandbox")
    engine, sandbox = _engine(
        tmp_path, planner=FixedPlanner([_read_step(0, "notes.txt")], {"filesystem.read"}),
        capabilities=[capability])
    try:
        (sandbox / "notes.txt").write_text("truth", encoding="utf-8")
        goal = engine.submit_goal("read notes.txt")
        assert engine.run_goal(goal.id).status.value != "completed"
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert [s.status for s in task.steps] == [StepStatus.FAILED]
        kinds = _kinds(engine, task.id)
        assert "capability.executed" in kinds
        assert "verification.passed" not in kinds
        _assert_no_positive_knowledge(
            engine, task_id=task.id, capability="filesystem.read", action="read",
            resource="notes.txt", description="read notes.txt")
    finally:
        engine.close()


# ---------------------------------------------------------------------------
# R21-C05 - a permission belief only from a real authorization decision
# ---------------------------------------------------------------------------


class Raising:
    name = "probe.raising"
    description = "always raises"
    actions = [ActionSpec(
        name="get", description="get", required_scope="filesystem:read", risk="low",
        side_effects="read_only", resource_kind=FS, resource_param="path",
        param_schema={"path": {"type": "string", "required": True}},
        default_verification={"policy": "non_empty"},
    )]

    def execute(self, action, params):
        raise CapabilityError("tool unavailable")


def test_c05_capability_error_never_becomes_a_permission_belief(tmp_path):
    """red on main; pin on round-2.2. An ordinary capability error is an
    execution failure, never a statement about policy: it yields a
    failure-derived ``avoid`` and a "failed before" belief, and NO permission
    belief."""
    step = PlanStep(
        index=0, intent="probe", capability="probe.raising", action="get",
        scope="filesystem:read", params={"path": "notes.txt"},
        verification=VerificationPolicy("non_empty"), max_attempts=1)
    engine, _ = _engine(tmp_path, planner=FixedPlanner([step], {"probe.raising"}),
                        capabilities=[Raising()])
    try:
        goal = engine.submit_goal("probe the raising tool")
        final = engine.run_goal(goal.id)
        assert final.status.value != "completed"
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert [s.status for s in task.steps] == [StepStatus.FAILED]
        episodes, _, guidance, beliefs = _knowledge(engine, "probe the raising tool")
        episode = next(e for e in episodes if e.task_id == task.id)
        assert episode.outcome == "failed"
        assert not episode.authorization["denials"]
        assert not [b for b in beliefs
                    if "not permitted by current policy" in b.statement]
        assert [g.category for g in guidance] == ["avoid"]
        assert any(b.category == "semantic" and "notes.txt" in b.statement
                   and "failed before" in b.statement for b in beliefs)
    finally:
        engine.close()


def _denied_episode(scope):
    return _episode(
        outcome="denied",
        steps=[{"capability": "probe.write", "action": "apply",
                "status": "denied", "scope": "probe:write"}],
        verification={"passed": [], "failed": [], "skipped": [], "denied": [0],
                      "unverifiable": [], "in_doubt": [], "not_run": [],
                      "achieved": False},
        resources=[_resource(0, "probe.write", "apply", "out.txt", "denied")],
        denials=[{"scope": scope, "resource_kind": "path", "resource": "out.txt",
                  "resource_fingerprint": "fp", "resource_redacted": False,
                  "reason": "denied by policy"}])


def test_c05_permission_belief_requires_the_exact_scope():
    """red on round-2.2. A denial decided under a DIFFERENT scope says
    nothing about this action's permission; only a denial under the scope the
    action requires may become a permission belief."""
    for scope, expected in (("probe:write", 1), ("other:scope", 0), (None, 0)):
        episode = _denied_episode(scope)
        guidance = DeterministicMemoryGuidance().build([episode], [])
        assert [g.category for g in guidance] == ["avoid"]
        beliefs = DeterministicBeliefDeriver().derive([episode], [], guidance)
        assert len([b for b in beliefs
                    if "not permitted by current policy" in b.statement]) == expected


class DeniedWrite:
    name = "probe.write"
    description = "mutating probe; the policy denies its resource"
    calls = 0
    actions = [ActionSpec(
        name="apply", description="apply", required_scope="probe:write", risk="low",
        side_effects="mutating", reversible=False, idempotent=False, retry_safe=False,
        resource_kind="path", resource_param="path",
        param_schema={"path": {"type": "string", "required": True}},
        default_verification={"policy": "non_empty"},
    )]

    def execute(self, action, params):
        type(self).calls += 1
        return {"applied": True}


def _boundary_denial_policy():
    """The scope is granted; this one resource is outside the boundary."""
    return ResourcePolicy(
        allowed_scopes={"probe:write"},
        boundaries={"path": PathPrefixBoundary(["allowed"])},
        risk_deny=set(), risk_approve=set(),
    )


def test_c05_real_denial_is_a_permission_belief(tmp_path):
    """pin (positive control). A genuine authorization decision for this
    action's scope IS a permission belief - and the capability never runs."""
    DeniedWrite.calls = 0
    step = PlanStep(
        index=0, intent="write", capability="probe.write", action="apply",
        scope="probe:write", params={"path": "out.txt"},
        verification=VerificationPolicy("non_empty"), max_attempts=1)
    engine, sandbox = _engine(tmp_path, planner=FixedPlanner([step], {"probe.write"}),
                              policy=_boundary_denial_policy(),
                              capabilities=[DeniedWrite()])
    try:
        goal = engine.submit_goal("write out.txt")
        final = engine.run_goal(goal.id)
        assert final.status.value != "completed"
        task = engine.goal_manager.task_history(goal.id)[-1]
        # The lifecycle label is the one every existing reader knows; the
        # canonical outcome records that it was a denial.
        assert [s.status for s in task.steps] == [StepStatus.FAILED]
        assert [s.outcome for s in task.steps] == ["denied"]
        assert DeniedWrite.calls == 0
        assert not (sandbox / "out.txt").exists()
        episodes, _, guidance, beliefs = _knowledge(engine, "write out.txt")
        episode = next(e for e in episodes if e.task_id == task.id)
        assert episode.outcome == "denied"
        assert [d["scope"] for d in episode.authorization["denials"]] == ["probe:write"]
        assert [g.category for g in guidance] == ["avoid"]
        assert any(b.category == "semantic" and "out.txt" in b.statement
                   and "not permitted by current policy" in b.statement
                   for b in beliefs)
        assert not any("achievable" in b.statement.lower() for b in beliefs)
    finally:
        engine.close()


class UntargetedWrite(DeniedWrite):
    """The same mutating probe with no declared resource."""

    actions = [ActionSpec(
        name="apply", description="apply", required_scope="probe:write", risk="low",
        side_effects="mutating", reversible=False, idempotent=False, retry_safe=False,
        param_schema={"path": {"type": "string", "required": True}},
        default_verification={"policy": "non_empty"},
    )]


def test_c05_scope_denial_without_a_resource_is_not_attributed_to_a_target(tmp_path):
    """pin. A scope-level denial names no resource: it stays a fact about
    this attempt (a procedural lesson), never a claim about some resource."""
    UntargetedWrite.calls = 0
    step = PlanStep(
        index=0, intent="write", capability="probe.write", action="apply",
        scope="probe:write", params={"path": "out.txt"},
        verification=VerificationPolicy("non_empty"), max_attempts=1)
    engine, _ = _engine(tmp_path, planner=FixedPlanner([step], {"probe.write"}),
                        capabilities=[UntargetedWrite()])  # scope not granted
    try:
        goal = engine.submit_goal("write out.txt")
        assert engine.run_goal(goal.id).status.value != "completed"
        task = engine.goal_manager.task_history(goal.id)[-1]
        # The lifecycle label is the one every existing reader knows; the
        # canonical outcome records that it was a denial.
        assert [s.status for s in task.steps] == [StepStatus.FAILED]
        assert [s.outcome for s in task.steps] == ["denied"]
        assert UntargetedWrite.calls == 0
        _, _, guidance, beliefs = _knowledge(engine, "write out.txt")
        # An ACTION-level avoid: the decision named no resource, so there is
        # nothing to re-target (planning ignores resource-less guidance).
        assert [(g.category, g.strategy, g.resource) for g in guidance] == [
            ("avoid", "defer", None)]
        # The permission belief is about the action under the scope it
        # required. It names no resource, and no other resource claim exists.
        semantic = [b for b in beliefs if b.category == "semantic"]
        assert [b.statement for b in semantic] == [
            "probe.write/apply (scope 'probe:write') is not permitted by current policy"]
        assert not [b for b in semantic if "out.txt" in b.statement]
    finally:
        engine.close()


def test_c05_uncertainty_and_missing_capability_produce_no_resource_belief(tmp_path):
    """pin. Uncertainty (an unverifiable outcome) and lack of capability are
    neither failures nor denials: they produce no belief about the resource.
    The uncertainty here is a policy nothing in this build can evaluate, so
    nothing about the resource is established either way."""
    engine, _ = _engine(
        tmp_path,
        planner=FixedPlanner([_errshape_step("no_such_policy")], {"probe.errshape"}),
        capabilities=[BareErrorShaped()])
    try:
        goal = engine.submit_goal("probe the upstream tool")
        assert engine.run_goal(goal.id).status.value != "completed"
        _, _, guidance, beliefs = _knowledge(engine, "probe the upstream tool")
        assert guidance == []
        assert not [b for b in beliefs if b.category == "semantic"]
    finally:
        engine.close()

    missing = PlanStep(
        index=0, intent="probe", capability="probe.absent", action="get",
        scope="filesystem:read", params={},
        verification=VerificationPolicy("non_empty"), max_attempts=1)
    engine, _ = _engine(
        tmp_path / "absent",
        planner=FixedPlanner([missing], {"probe.absent"}))
    try:
        goal = engine.submit_goal("probe the absent tool")
        final = engine.run_goal(goal.id)
        # blocked before a task exists: nothing ran, nothing was attempted
        assert final.status.value == "blocked"
        assert engine.goal_manager.task_history(goal.id) == []
        _, _, guidance, beliefs = _knowledge(engine, "probe the absent tool")
        assert guidance == []
        assert not [b for b in beliefs if b.category == "semantic"]
    finally:
        engine.close()


# ---------------------------------------------------------------------------
# R21-C11 / R21-C12 - legacy poisoned memory; correction by later evidence
# ---------------------------------------------------------------------------


def _poisoned_episode():
    """A stored record that CLAIMS success while its own step evidence shows
    a skipped step - the shape a pre-fix engine or a direct store write can
    leave behind."""
    return _episode(
        outcome="completed",
        steps=[{"capability": "filesystem.read", "action": "read", "status": "succeeded"},
               {"capability": "filesystem.read", "action": "read", "status": "skipped"}],
        verification={"passed": [0], "failed": [], "skipped": [1],
                      "unverifiable": [], "achieved": True},
        resources=[_resource(0, "filesystem.read", "read", "notes.txt", "succeeded"),
                   _resource(1, "filesystem.read", "read", "absent.txt", "skipped")])


def test_c11_episode_claiming_success_over_a_skipped_step_is_not_promoted():
    """red on round-2.2. A stored ``completed``/``achieved: true`` is a CLAIM.
    When the episode's own evidence shows a required step that did not
    succeed, it yields no ``prefer`` and no achievability belief."""
    episode = _poisoned_episode()
    guidance = DeterministicMemoryGuidance().build([episode], [])
    assert guidance == []
    beliefs = DeterministicBeliefDeriver().derive([episode], [], guidance)
    assert not [b for b in beliefs if "achievable" in b.statement.lower()]


def test_c11_legacy_episode_is_revalidated_not_trusted():
    """pin on round-2.2 (K3); red on main. A legacy record with no
    ``achieved`` flag and no ``required`` list is promotable only when its
    verification block positively accounts for EVERY step as passed."""
    legacy = _episode(
        outcome="completed",
        steps=[{"capability": "filesystem.read", "action": "read", "status": "succeeded"},
               {"capability": "filesystem.read", "action": "read", "status": "skipped"}],
        verification={"passed": [0], "failed": [], "policies": {"0": "non_empty"},
                      "unverifiable": []},
        resources=[_resource(0, "filesystem.read", "read", "notes.txt", "succeeded"),
                   _resource(1, "filesystem.read", "read", "absent.txt", "skipped")])
    assert DeterministicMemoryGuidance().build([legacy], []) == []

    honest = _episode(
        outcome="completed",
        steps=[{"capability": "filesystem.read", "action": "read", "status": "succeeded"}],
        verification={"passed": [0], "failed": [], "policies": {"0": "non_empty"},
                      "unverifiable": []},
        resources=[_resource(0, "filesystem.read", "read", "notes.txt", "succeeded")])
    assert [g.category for g in DeterministicMemoryGuidance().build([honest], [])] == ["prefer"]


def _persist_belief(engine, statement, episode):
    engine.memory.record_episode(episode)
    engine.cognition.persist_belief(Belief(
        belief_id=new_id("belief"), category="semantic", statement=statement,
        confidence=0.9, importance=0.5,
        provenance={"episode_ids": [episode.episode_id], "reflection_ids": [],
                    "guidance_ids": []},
        source="deterministic"))


def test_c11_poisoned_achievable_belief_is_retired_and_cannot_verify_a_strategy(tmp_path):
    """red on round-2.2 and main. A stored "is achievable" belief whose own
    provenance does not support it is retired on read - durably, with its
    row kept as history and an audit event - and can never select
    ``capability_verified``. The correction survives a restart."""
    engine, _ = _engine(tmp_path)
    try:
        _persist_belief(engine, "filesystem.read/read on 'notes.txt' is achievable",
                        _poisoned_episode())
        beliefs = engine._active_beliefs(50)
        assert not [b for b in beliefs if "achievable" in b.statement.lower()]
        assert "belief.retired" in _kinds(engine)
        strategy = StrategySelector().select(
            "read notes.txt", beliefs,
            {"registered_capabilities": {"value": engine.registry.list()}},
            guidance=[])
        assert strategy.name != "capability_verified"
        rows = engine.cognition.cognition.list_beliefs(
            category="semantic", limit=50, include_superseded=True)
        kept = [b for b in rows if "achievable" in b.statement.lower()]
        assert kept and all(b.superseded_at for b in kept)
    finally:
        engine.close()
    engine, _ = _engine(tmp_path)
    try:
        assert not [b for b in engine.cognition.snapshot().beliefs or []
                    if "achievable" in b.statement.lower()]
    finally:
        engine.close()


def test_c11_poisoned_denial_belief_is_retired(tmp_path):
    """red on round-2.2 and main. "Is not permitted by current policy" with
    no authorization decision behind it is false knowledge and is retired."""
    engine, _ = _engine(tmp_path)
    try:
        episode = _episode(
            outcome="failed",
            steps=[{"capability": "filesystem.read", "action": "read",
                    "status": "failed"}],
            verification={"passed": [], "failed": [0], "skipped": [],
                          "unverifiable": [], "achieved": False},
            resources=[_resource(0, "filesystem.read", "read", "notes.txt", "failed")],
            failures=[{"step": 0, "capability": "filesystem.read", "action": "read",
                       "error": "not a file", "category": "execution"}])
        _persist_belief(
            engine,
            "filesystem.read/read on 'notes.txt' is not permitted by current policy",
            episode)
        beliefs = list(engine.cognition.snapshot().beliefs or [])
        assert not [b for b in beliefs
                    if "not permitted by current policy" in b.statement]
    finally:
        engine.close()


def test_c11_genuine_achievable_belief_survives_revalidation(tmp_path):
    """pin (positive control). A real, verified success keeps its belief."""
    engine, sandbox = _engine(
        tmp_path, planner=FixedPlanner([_read_step(0, "notes.txt")], {"filesystem.read"}))
    try:
        (sandbox / "notes.txt").write_text("present", encoding="utf-8")
        goal = engine.submit_goal("read notes.txt")
        assert engine.run_goal(goal.id).status.value == "completed"
        beliefs = list(engine.cognition.snapshot().beliefs or [])
        assert any("achievable" in b.statement.lower() and "notes.txt" in b.statement
                   for b in beliefs)
        assert "belief.retired" not in _kinds(engine)
    finally:
        engine.close()


def test_c12_later_verified_success_corrects_the_earlier_avoid(tmp_path):
    """pin on round-2.2; red on main. After a genuine, verified success on a
    resource that failed earlier, the failure-derived ``avoid`` no longer
    blocks the next goal; the historical failure stays on record and the
    correction survives a restart."""
    engine, sandbox = _engine(
        tmp_path, planner=FixedPlanner([_read_step(0, "notes.txt")], {"filesystem.read"}))
    try:
        first = engine.submit_goal("read notes.txt")
        engine.run_goal(first.id)                       # fails: file absent
        _, _, first_guidance, first_beliefs = _knowledge(engine, "read notes.txt")
        assert [g.category for g in first_guidance] == ["avoid"]
        assert any(b.category == "semantic" and "failed before" in b.statement
                   for b in first_beliefs)
        (sandbox / "notes.txt").write_text("now present", encoding="utf-8")
        second = engine.submit_goal("read notes.txt")
        task = engine.create_task(second)                # direct task
        task.steps = [_read_step(0, "notes.txt")]
        engine.storage.save_task(task)
        assert engine.run_task(task.id).status == TaskStatus.COMPLETED

        third = engine.submit_goal("read notes.txt")
        final = engine.run_goal(third.id)
        assert final.status.value == "completed"
        assert [s.status for s in engine.goal_manager.task_history(third.id)[-1].steps] == [
            StepStatus.SUCCEEDED]
        episodes, _, guidance, beliefs = _knowledge(engine, "read notes.txt")
        # the historical failure stays on record next to the two successes
        assert sorted(e.outcome for e in episodes) == ["completed", "completed", "failed"]
        assert not [g for g in guidance if g.category == "avoid"
                    and g.resource == "notes.txt"]
        assert any(g.category == "prefer" and g.resource == "notes.txt"
                   for g in guidance)
        assert not [b for b in beliefs if "failed before" in b.statement]
    finally:
        engine.close()
    engine, _ = _engine(
        tmp_path, planner=FixedPlanner([_read_step(0, "notes.txt")], {"filesystem.read"}))
    try:
        episodes, _, guidance, beliefs = _knowledge(engine, "read notes.txt")
        assert sorted(e.outcome for e in episodes) == ["completed", "completed", "failed"]
        assert not [g for g in guidance if g.category == "avoid"
                    and g.resource == "notes.txt"]
        assert not [b for b in beliefs if "failed before" in b.statement]
    finally:
        engine.close()


# ---------------------------------------------------------------------------
# Round 3 - goal-level skipped work: blocked with a precise blocker, never a
# replan loop, never a completion
# ---------------------------------------------------------------------------


def _skip_engine(root):
    """The REAL deterministic planner over a sandbox whose README.md is
    binary. Cycle 1's read really fails; cycle 2's plan skips it on memory
    guidance (the goal does not name the file - it is the planner's choice,
    so guidance may re-target or skip it)."""
    engine, sandbox = _engine(root, planner=DeterministicPlanner())
    (sandbox / "README.md").write_bytes(b"\xff\xfe\x00binary")
    return engine, sandbox


def _blocker_keys(goal):
    return [b.get("key") or b.get("type") for b in (goal.blockers or [])]


def test_goal_blocks_on_skipped_required_work(tmp_path):
    """red on main and round-2.2 (the goal stayed ACTIVE and replanned).
    Memory guidance skips the required read. Skipped work is avoided work:
    the task FAILS, the goal is durably BLOCKED with a work_skipped blocker
    that names the step and the reason, the skipped step is never executed,
    nothing is completed and nothing positive is learned."""
    engine, sandbox = _skip_engine(tmp_path)
    try:
        goal = engine.submit_goal("inspect this repository")
        first = engine.run_goal(goal.id)            # cycle 1: the read fails
        assert first.status.value == "active"
        final = engine.run_goal(goal.id)            # cycle 2: guidance skips it
        assert final.status.value == "blocked"
        assert _blocker_keys(final) == ["work_skipped"]
        blocker = final.blockers[0]
        assert blocker["plan_version"] == 2
        assert [(s["capability"], s["action"]) for s in blocker["steps"]] == [
            ("filesystem.read", "read")]
        assert "prior failure" in blocker["steps"][0]["reason"]

        tasks = engine.goal_manager.task_history(goal.id)
        assert [t.status for t in tasks] == [TaskStatus.FAILED, TaskStatus.FAILED]
        last = tasks[-1]
        skipped = [s for s in last.steps if s.status == StepStatus.SKIPPED]
        assert [(s.action, s.params.get("path")) for s in skipped] == [("read", "README.md")]
        assert skipped[0].guidance[-1]["category"] == "step_skipped"
        # only the steps that were not skipped ran
        executed = [e for e in engine.storage.list_events(last.id)
                    if e.kind == "capability.executed"]
        assert len(executed) == len(last.steps) - len(skipped)
        kinds = _kinds(engine)
        assert "goal.work_skipped" in kinds
        assert "goal.completed" not in kinds

        episodes, reflections, guidance, beliefs = _knowledge(
            engine, "inspect this repository")
        episode = next(e for e in episodes if e.task_id == last.id)
        assert episode.outcome == "failed"
        assert episode.verification["skipped"] == [skipped[0].index]
        assert [f["category"] for f in episode.failures] == ["skipped_work"]
        assert "category:skipped_work" in episode.tags
        # the skipped episode teaches nothing; the reflection says what happened
        assert not [g for g in guidance if g.episode_id == episode.episode_id]
        assert not [g for g in guidance if g.category == "prefer"]
        reflection = next(r for r in reflections if r.episode_id == episode.episode_id)
        text = " ".join([reflection.why, reflection.lesson,
                         reflection.recommendation]).lower()
        assert "skipped" in text
        for phrase in SUCCESS_CLAIM_PHRASES:
            assert phrase not in text, text
        assert not [b for b in beliefs if b.category == "semantic"
                    and "achievable" in b.statement]
    finally:
        engine.close()


def test_blocked_goal_does_not_replan_in_a_loop(tmp_path):
    """red on round-2.2. A blocked goal stays blocked: repeated calls create
    no new plan versions, and clearing the blocker without new information
    blocks again on the same plan version."""
    engine, _ = _skip_engine(tmp_path)
    try:
        goal = engine.submit_goal("inspect this repository")
        engine.run_goal(goal.id)
        blocked = engine.run_goal(goal.id)
        assert blocked.status.value == "blocked"
        versions = len(engine.goal_manager.plan_history(goal.id))
        for _ in range(3):
            assert engine.run_goal(goal.id).status.value == "blocked"
        assert len(engine.goal_manager.plan_history(goal.id)) == versions

        engine.goal_manager.clear_blocker(goal.id, "work_skipped", reason="operator")
        again = engine.run_goal(goal.id)
        assert again.status.value == "blocked"
        assert _blocker_keys(again) == ["work_skipped"]
        assert len(engine.goal_manager.plan_history(goal.id)) == versions
    finally:
        engine.close()


def test_newer_plan_version_clears_the_stale_blocker_and_completes(tmp_path):
    """The blocker is a mirror: once a newer plan version performs the work,
    the stale blocker is cleared and the goal completes on real evidence."""
    engine, sandbox = _skip_engine(tmp_path)
    try:
        goal = engine.submit_goal("inspect this repository")
        engine.run_goal(goal.id)
        assert engine.run_goal(goal.id).status.value == "blocked"

        (sandbox / "README.md").write_text("now readable", encoding="utf-8")
        engine.goal_manager.clear_blocker(goal.id, "work_skipped", reason="operator")
        engine.goal_manager.record_plan_version(
            goal.id, "direct",
            [{"index": 0, "intent": "read", "capability": "filesystem.read",
              "action": "read", "scope": "filesystem:read",
              "params": {"path": "README.md"}, "status": "pending"}],
            reason="replan_operator")
        final = engine.run_goal(goal.id)
        assert final.status.value == "completed"
        assert final.blockers == []
        assert [s.status for s in engine.goal_manager.task_history(goal.id)[-1].steps] == [
            StepStatus.SUCCEEDED]
    finally:
        engine.close()


def test_shared_goal_loop_blocks_on_skipped_work(tmp_path):
    """red on round-2.2. The multi-goal driver blocks the same way."""
    engine, _ = _skip_engine(tmp_path)
    try:
        goal = engine.submit_goal("inspect this repository")
        engine.run_goal(goal.id)
        results = engine.run_goals([goal.id])
        assert results[goal.id].status.value == "blocked"
        assert _blocker_keys(results[goal.id]) == ["work_skipped"]
    finally:
        engine.close()


def test_goal_named_avoided_resource_is_skipped_and_never_substituted(tmp_path):
    """pin (F03 / R3-G01). A genuine verified success elsewhere must not let
    "read notes.txt" complete by reading something else: memory may neither
    re-target nor silently drop work the goal names. The named resource is
    SKIPPED with provenance, the goal is durably BLOCKED with work_skipped,
    and nothing positive is learned about notes.txt."""
    engine, sandbox = _engine(tmp_path, planner=DeterministicPlanner())
    try:
        (sandbox / "docs").mkdir()
        (sandbox / "docs" / "design.md").write_text("design", encoding="utf-8")
        other = engine.submit_goal("read docs/design.md")
        task = engine.create_task(other)
        task.steps = [_read_step(0, "docs/design.md")]
        engine.storage.save_task(task)
        assert engine.run_task(task.id).status == TaskStatus.COMPLETED

        goal = engine.submit_goal("read notes.txt")
        engine.run_goal(goal.id)                     # cycle 1: really fails
        final = engine.run_goal(goal.id)             # cycle 2: avoid + prefer exist
        assert final.status.value == "blocked"
        assert _blocker_keys(final) == ["work_skipped"]
        last = engine.goal_manager.task_history(goal.id)[-1]
        assert [(s.action, s.params.get("path"), s.status) for s in last.steps] == [
            ("read", "notes.txt", StepStatus.SKIPPED)]
        assert last.steps[0].guidance[-1]["category"] == "step_skipped"
        assert last.steps[0].guidance[-1]["substitution_refused"] is True
        assert "goal.completed" not in _kinds(engine)
        _assert_no_positive_knowledge(
            engine, task_id=last.id, capability="filesystem.read", action="read",
            resource="notes.txt", description="read notes.txt")
    finally:
        engine.close()


# --- evaluator (pure) ------------------------------------------------------


def _eval_goal(blockers=None):
    return Goal(id="goal_1", description="g", blockers=blockers or [])


def _eval_step(index, status="succeeded", *, reason=None):
    return PlanStep(
        index=index, intent=f"s{index}", capability="filesystem.read", action="read",
        scope="filesystem:read", params={"path": "README.md"},
        status=StepStatus(status), skipped_reason=reason,
        verification=VerificationPolicy("non_empty"))


def _eval_task(steps, status="completed", plan_version=1, task_id="task_x"):
    return Task(id=task_id, goal_id="goal_1", description="t",
                status=TaskStatus(status), steps=steps, plan_version=plan_version)


def _eval_plan(count=2, version=1, optional=()):
    return {
        "plan_version": version, "strategy": "direct", "reason": "initial_plan",
        "plan_summary": [
            {"index": i, **({"optional": True} if i in optional else {})}
            for i in range(count)
        ],
    }


def _evaluate(goal, tasks, plan):
    return DeterministicProgressEvaluator().evaluate(goal, tasks, plan)


def test_evaluator_blocks_on_skipped_required_steps():
    """red on round-2.2 (returned `continue`). A goal whose required steps
    were skipped and never succeeded cannot complete: it blocks."""
    result = _evaluate(
        _eval_goal(),
        [_eval_task([_eval_step(0, "skipped", reason="prior failure"),
                     _eval_step(1, "skipped")])],
        _eval_plan(2))
    assert result.next_action == "skipped_work"
    assert result.status == "blocked"
    assert result.progress == 0.0
    assert [b["type"] for b in result.blockers] == ["work_skipped"]
    blocker = result.blockers[0]
    assert blocker["plan_version"] == 1
    assert [s["step_index"] for s in blocker["steps"]] == [0, 1]
    assert blocker["steps"][0]["reason"] == "prior failure"
    assert result.evidence["reason"] == "work_skipped"
    assert result.evidence["latest_skipped_only_steps"] == 2


def test_evaluator_skip_only_failure_is_skipped_work_not_a_replan_trigger():
    """red on round-2.2. Under the canonical contract a task with a skipped
    required step is FAILED; that failure is avoided work, not an execution
    failure a new plan can route around."""
    result = _evaluate(
        _eval_goal(),
        [_eval_task([_eval_step(0, "succeeded"),
                     _eval_step(1, "skipped", reason="prior failure")], status="failed")],
        _eval_plan(2))
    assert result.next_action == "skipped_work"
    assert result.progress == 0.5
    assert result.evidence["latest_succeeded_steps"] == 1
    assert result.evidence["latest_skipped_only_steps"] == 1


def test_evaluator_real_execution_failure_still_triggers_a_replan():
    """pin. A step that really ran and failed is a failure to plan around."""
    result = _evaluate(
        _eval_goal(),
        [_eval_task([_eval_step(0, "failed"),
                     _eval_step(1, "skipped")], status="failed")],
        _eval_plan(2))
    assert result.next_action == "replan"
    assert result.evidence["reason"] == "task_failed"


def test_evaluator_optional_skip_does_not_block_and_duplicate_cannot_rescue():
    """pin. An optional skip neither blocks nor promotes; a retained
    noncanonical duplicate that succeeded cannot rescue a skipped canonical
    step."""
    result = _evaluate(
        _eval_goal(),
        [_eval_task([_eval_step(0, "succeeded"), _eval_step(1, "skipped")])],
        _eval_plan(2, optional=(1,)))
    assert result.next_action == "complete"
    assert result.evidence["latest_skipped_only_steps"] == 0

    result = _evaluate(
        _eval_goal(),
        [_eval_task([_eval_step(0, "skipped"), _eval_step(1, "skipped")], task_id="t_a"),
         _eval_task([_eval_step(0, "succeeded"), _eval_step(1, "succeeded")], task_id="t_b")],
        _eval_plan(2))
    assert result.next_action == "skipped_work"
    assert result.evidence["latest_skipped_only_steps"] == 2


def test_evaluator_work_skipped_blocker_is_a_mirror():
    """red on round-2.2. A stored work_skipped blocker is kept while it is
    live, and reported stale once the plan version moved on or no
    skipped-only step remains - without hiding a live blocker."""
    live = {"type": "work_skipped", "plan_version": 1, "steps": []}
    result = _evaluate(
        _eval_goal([live]),
        [_eval_task([_eval_step(0, "skipped"), _eval_step(1, "skipped")])],
        _eval_plan(2))
    assert result.next_action == "resolve_blocker"
    assert result.blockers == [live]
    assert "stale_blockers" not in result.evidence

    for tasks, plan in (
            ([_eval_task([_eval_step(0), _eval_step(1)], plan_version=2)], _eval_plan(2, 2)),
            ([_eval_task([_eval_step(0), _eval_step(1)])], _eval_plan(2))):
        result = _evaluate(_eval_goal([live]), tasks, plan)
        assert result.evidence["stale_blockers"] == ["work_skipped"]
        assert result.blockers == []
        assert result.next_action == "complete"

    result = _evaluate(
        _eval_goal([live, {"type": "approval_pending", "task_id": "t"}]),
        [_eval_task([_eval_step(0), _eval_step(1)], plan_version=2)],
        _eval_plan(2, 2))
    assert result.evidence["stale_blockers"] == ["work_skipped"]
    assert result.next_action == "resolve_blocker"
    assert [b["type"] for b in result.blockers] == ["approval_pending"]


# ---------------------------------------------------------------------------
# Round 3 - typed non-execution records: skipped / unverified work is
# auditable as what it is, and is never evidence about a resource
# ---------------------------------------------------------------------------


def _lifecycle_task(steps):
    return Task(id="task_x", goal_id="goal_x", description="read notes.txt",
                status=TaskStatus.COMPLETED, plan_version=1, steps=steps)


def test_skipped_work_is_a_typed_failure_record_not_success():
    """red on round-2.2 (no typed record). The episode carries a
    ``skipped_work`` record with the step and the reason; it yields no
    guidance and its reflection names what happened."""
    skipped = _read_step(1, "absent.txt", status="skipped")
    skipped.skipped_reason = "prior failure (execution): not a file"
    episode = build_episode_from_task(
        _lifecycle_task([_read_step(0, "notes.txt", status="succeeded"), skipped]))
    assert episode.outcome == "failed"
    assert episode.verification["passed"] == [0]
    assert episode.verification["skipped"] == [1]
    assert [f["category"] for f in episode.failures] == ["skipped_work"]
    assert episode.failures[0]["step"] == 1
    assert "prior failure" in episode.failures[0]["error"]
    assert "outcome:failed" in episode.tags
    assert "category:skipped_work" in episode.tags
    assert DeterministicMemoryGuidance().build([episode], []) == []
    reflection = DeterministicReflector().reflect(episode)
    text = " ".join([reflection.why, reflection.lesson,
                     reflection.recommendation]).lower()
    assert "skipped" in text
    for phrase in SUCCESS_CLAIM_PHRASES:
        assert phrase not in text, text


def test_success_without_a_verification_policy_is_unverified_not_passed():
    """red on round-2.2 (the episode was `completed`). A SUCCEEDED step that
    names no verification policy has no evidence behind it: it is recorded
    as unverifiable, the episode is failed, and nothing is learned."""
    step = _read_step(0, "notes.txt", status="succeeded")
    step.verification = None
    task = _lifecycle_task([step])
    assert episode_outcome_for(task) == "failed"
    episode = build_episode_from_task(task)
    assert episode.outcome == "failed"
    assert episode.verification["passed"] == []
    assert episode.verification["unverifiable"] == [0]
    assert episode.verification["achieved"] is False
    assert [f["category"] for f in episode.failures] == ["unverified"]
    assert DeterministicMemoryGuidance().build([episode], []) == []
    assert not [b for b in DeterministicBeliefDeriver().derive([episode], [], [])
                if b.category == "semantic"]
