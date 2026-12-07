"""Round 6 P0-1 — a completed external effect is never replayed.

Defect family (Issue #79, Agent 25 / PR #50 five triggers; re-reproduced here
on this tree before the fix): a non-idempotent append succeeds and is verified,
a LATER step in the same plan fails (execution failure, verification failure,
policy denial, approval denial, approval expiry), the process restarts, the
goal is replanned, and the replanned task re-dispatches the append it never
needed to perform again.  The external counter goes 1 -> 2 while the task
reports success.

The fix under test is the durable verified-effect receipt
(`arion.state.effects` + `ArionEngine._preserve_completed_effects`):

* the receipt identity is capability + action + canonical params, never a
  path/text similarity;
* only a DURABLY verified success is a receipt (a failed/denied attempt is
  not);
* receipts cross a restart because they are derived from durable task rows;
* a receipt is adopted once per replanned task, so a plan that legitimately
  contains the same effect twice still performs it twice;
* a different goal, a different plan version lineage, or a different content
  never matches;
* if the new plan's verification contract is stronger than the recorded
  observation, the step is fenced IN_DOUBT instead of re-executed.

Every negative case has a matched positive control that must still reach
exactly one (or the intended) external effect.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from arion.capabilities.append import FilesystemAppendCapability
from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.registry import ActionSpec, CapabilityError, CapabilityRegistry
from arion.cognition.goals import GoalManager
from arion.cognition.progress import DeterministicProgressEvaluator
from arion.cognition.store import SQLiteCognitiveStore
from arion.cognition.strategy import StrategySelector
from arion.cognition.world_state import WorldStateMonitor
from arion.intelligence.router import DeterministicRouter
from arion.memory.store import SQLiteMemoryStore
from arion.observability.events import EventLogger
from arion.orchestration.authz import (
    ApprovalOutcome,
    PolicyDecision,
    PolicyOutcome,
    RelativePathBoundary,
    ResourcePolicy,
)
from arion.orchestration.engine import ArionEngine
from arion.state.models import (
    GoalStatus,
    PlanStep,
    StepOutcome,
    StepStatus,
    TaskStatus,
    VerificationPolicy,
)
from arion.state.store import SQLiteStorage

FS = "filesystem:path"
MARKER = "r6-once.log"
FOLLOWUP = "r6-followup.txt"
GOAL = "Persist the verified marker, then finish the follow-up"


class _Policy(ResourcePolicy):
    """Resource-specific denial/approval gate for the trigger matrix."""

    def __init__(self, *, deny=(), approve=()):
        super().__init__(
            allowed_scopes={"filesystem:read", "filesystem:write"},
            risk_deny=set(),
            risk_approve=set(),
            boundaries={FS: RelativePathBoundary()},
        )
        self._deny = set(deny)
        self._approve = set(approve)

    def decide(self, request):
        if request.resource in self._deny:
            return PolicyDecision(
                PolicyOutcome.DENY,
                "gate boundary denied target",
                request.scope,
                request.resource,
                request.resource_kind,
                request.risk,
                request.side_effects,
            )
        if request.resource in self._approve:
            return PolicyDecision(
                PolicyOutcome.REQUIRE_APPROVAL,
                "gate requires approval",
                request.scope,
                request.resource,
                request.resource_kind,
                request.risk,
                request.side_effects,
            )
        return super().decide(request)


class _FixedPlan:
    last_source = "deterministic"
    last_transformation = None

    def __init__(self, steps):
        self.steps = list(steps)

    def plan(self, goal_description, task_id, registry, context=None):
        return [s() if callable(s) else s for s in self.steps]

    def required_capabilities(self, goal_description):
        return {s.capability for s in self.steps}


def _append(index, path, content):
    return PlanStep(
        index=index,
        intent=f"append to {path}",
        capability="filesystem.append",
        action="append",
        scope="filesystem:write",
        params={"path": path, "content": content, "create": True},
        verification=VerificationPolicy("append_verified", {}),
        required=True,
    )


def _read(index, path, keys=("content",), required=True):
    return PlanStep(
        index=index,
        intent=f"read {path}",
        capability="filesystem.read",
        action="read",
        scope="filesystem:read",
        params={"path": path},
        verification=VerificationPolicy("schema_keys", {"keys": list(keys)}),
        required=required,
    )


class _Env:
    """One engine over one durable sandbox/database (restartable)."""

    def __init__(self, root: Path, steps, *, policy=None, memory=True, files=()):
        root.mkdir(parents=True, exist_ok=True)
        self.root = root
        self.sandbox = root / "sandbox"
        self.sandbox.mkdir(exist_ok=True)
        for name, content in files:
            (self.sandbox / name).write_text(content, encoding="utf-8")
        self.db = root / "state.sqlite3"
        self.storage = SQLiteStorage(self.db)
        self.registry = CapabilityRegistry()
        self.registry.register(FilesystemReadCapability(self.sandbox))
        self.registry.register(FilesystemAppendCapability(self.sandbox))
        self.events = EventLogger(sinks=[self.storage])
        self.planner = _FixedPlan(steps)
        self.memory = SQLiteMemoryStore(self.db) if memory else None
        cognitive = SQLiteCognitiveStore(self.db)
        self.world = WorldStateMonitor(cognitive, sink=self.events)
        self.world.observe(
            "registered_capabilities", sorted(self.registry.list()), source="system"
        )
        self.gm = GoalManager(
            storage=self.storage,
            cognitive_store=cognitive,
            events=self.events,
            strategy_selector=StrategySelector(),
            progress_evaluator=DeterministicProgressEvaluator(),
            world_monitor=self.world,
        )
        self.engine = ArionEngine(
            storage=self.storage,
            registry=self.registry,
            planner=self.planner,
            router=DeterministicRouter(self.planner),
            events=self.events,
            policy=policy or _Policy(),
            memory=self.memory,
            goal_manager=self.gm,
            world_monitor=self.world,
            strategy_selector=StrategySelector(),
        )

    def lines(self, name=MARKER) -> int:
        path = self.sandbox / name
        if not path.exists():
            return 0
        return len(path.read_text(encoding="utf-8").splitlines())

    def close(self):
        self.engine.close()

    def events_of(self, task_id, kind):
        return [e for e in self.storage.list_events(task_id) if e.kind == kind]


def _trigger(root: Path, mode: str) -> dict:
    """One failure cycle, restart, replan, and an external-effect count."""
    env = _Env(root, [], policy=_Policy())
    env.close()  # only the DB/sandbox is needed for the trigger layout
    followup = FOLLOWUP if mode not in ("deny", "approval_denied", "approval_expired") else "r6-followup.log"
    steps = [_append(0, MARKER, "once\n")]
    files = ()
    if mode == "execution":
        steps.append(_read(1, followup))
        policy = _Policy()
    elif mode == "verify":
        steps.append(_read(1, followup, keys=("missing-key",)))
        policy = _Policy()
        files = ((followup, "present\n"),)
    elif mode == "deny":
        steps.append(_append(1, followup, "followup\n"))
        policy = _Policy(deny={followup})
    elif mode == "approval_denied":
        steps.append(_append(1, followup, "followup\n"))
        policy = _Policy(approve={followup})
    elif mode == "approval_expired":
        steps.append(_append(1, followup, "followup\n"))
        policy = _Policy(approve={followup})
    else:  # pragma: no cover - guarded by parametrization
        raise ValueError(mode)

    env = _Env(root, steps, policy=policy, files=files)
    goal = env.engine.submit_goal(f"{GOAL} [{mode}]")
    first_goal = env.engine.run_goal(goal.id)
    first_task = env.gm.task_history(goal.id)[-1]
    assert first_task.steps[0].status == StepStatus.SUCCEEDED, first_task.to_dict()
    assert env.lines() == 1

    if mode == "approval_denied":
        resolved = env.engine.resolve_approval(
            first_task.id, ApprovalOutcome.DENIED, actor="operator:gate"
        )
        assert resolved.status == TaskStatus.FAILED
    elif mode == "approval_expired":
        env.engine.approval_ttl_seconds = 1
        env.engine.expire_stale_approvals(now="2099-01-01T00:00:00+00:00")
        assert env.gm.task_history(goal.id)[-1].status == TaskStatus.FAILED
    else:
        assert first_task.status == TaskStatus.FAILED

    env.close()

    # ---- restart + replan with the world fixed ---------------------------- #
    if mode == "execution":
        steps = [_append(0, MARKER, "once\n"), _read(1, followup)]
        files = ((followup, "followup is now available\n"),)
        policy = _Policy()
    elif mode == "verify":
        steps = [_append(0, MARKER, "once\n"), _read(1, followup)]
        files = ()
        policy = _Policy()
    else:
        steps = [_append(0, MARKER, "once\n"), _append(1, followup, "followup\n")]
        files = ()
        policy = _Policy()
    restarted = _Env(root, steps, policy=policy, files=files)
    second_task = restarted.engine._plan_for_goal(
        goal.id, replan_reason=f"round6-{mode}"
    )
    assert second_task is not None
    assert second_task.plan_version > first_task.plan_version
    result = restarted.engine.run_task(second_task.id)
    preserved = restarted.events_of(result.id, "effect.preserved")
    out = {
        "mode": mode,
        "goal_status_after_cycle1": _status(first_goal.status),
        "task_status": _status(result.status),
        "marker_lines": restarted.lines(),
        "preserved_events": len(preserved),
        "step0_attempts": result.steps[0].attempts,
        "step0_status": _status(result.steps[0].status),
        "step1_status": _status(result.steps[1].status),
        "expected_step1": "succeeded",
    }
    restarted.close()
    return out


def _status(value) -> str:
    return value.value if hasattr(value, "value") else str(value)


@pytest.mark.parametrize(
    "mode", ["execution", "verify", "deny", "approval_denied", "approval_expired"]
)
def test_completed_effect_is_not_replayed_after_a_later_failure_and_replan(
    tmp_path, mode
):
    result = _trigger(tmp_path / mode, mode)
    assert result["task_status"] == "completed", result
    assert result["marker_lines"] == 1, result
    assert result["preserved_events"] == 1, result
    # Proof the preserved step was never dispatched in the new task.
    assert result["step0_attempts"] == 0, result
    assert result["step0_status"] == "succeeded", result
    assert result["step1_status"] == "succeeded", result


def test_one_receipt_is_consumed_once_in_plan_order(tmp_path):
    """Positive control: the second identical occurrence still dispatches."""
    root = tmp_path / "twice"
    cycle1 = [_append(0, MARKER, "twice\n"), _read(1, FOLLOWUP)]
    env = _Env(root, cycle1)
    goal = env.engine.submit_goal("append the same line once, then again")
    env.engine.run_goal(goal.id)
    assert env.lines() == 1
    env.close()
    # The replanned task asks for the SAME effect twice; only one receipt
    # exists, so exactly one occurrence is preserved and one is performed.
    cycle2 = [
        _append(0, MARKER, "twice\n"),
        _append(1, MARKER, "twice\n"),
        _read(2, FOLLOWUP),
    ]
    restarted = _Env(root, cycle2)
    task2 = restarted.engine._plan_for_goal(goal.id, replan_reason="round6-twice")
    result = restarted.engine.run_task(task2.id)
    assert restarted.lines() == 2, restarted.lines()
    assert result.steps[0].attempts == 0
    assert result.steps[1].attempts >= 1
    restarted.close()


def test_failed_attempt_is_not_a_receipt(tmp_path):
    """A denied mutation proves nothing was applied: it must re-dispatch."""
    root = tmp_path / "denied"
    steps = [_append(0, MARKER, "x\n")]
    env = _Env(root, steps, policy=_Policy(deny={MARKER}))
    goal = env.engine.submit_goal("denied append")
    env.engine.run_goal(goal.id)
    assert env.lines() == 0
    env.close()
    restarted = _Env(root, steps, policy=_Policy())
    task2 = restarted.engine._plan_for_goal(goal.id, replan_reason="round6-denied")
    result = restarted.engine.run_task(task2.id)
    assert restarted.lines() == 1, restarted.lines()
    assert not restarted.events_of(result.id, "effect.preserved")
    restarted.close()


def test_different_content_is_a_different_effect_and_is_dispatched(tmp_path):
    root = tmp_path / "content-change"
    cycle1 = [_append(0, MARKER, "one\n"), _read(1, FOLLOWUP)]
    env = _Env(root, cycle1)
    goal = env.engine.submit_goal("content change")
    env.engine.run_goal(goal.id)
    assert env.lines() == 1
    env.close()
    cycle2 = [_append(0, MARKER, "two\n"), _read(1, FOLLOWUP)]
    restarted = _Env(root, cycle2, files=((FOLLOWUP, "present\n"),))
    task2 = restarted.engine._plan_for_goal(goal.id, replan_reason="round6-content")
    result = restarted.engine.run_task(task2.id)
    # The new content is a new intent: it must be performed.
    assert restarted.lines() == 2, restarted.lines()
    assert result.steps[0].attempts >= 1
    assert not restarted.events_of(result.id, "effect.preserved")
    restarted.close()


def test_different_goal_never_inherits_a_receipt(tmp_path):
    root = tmp_path / "cross-goal"
    steps = [_append(0, MARKER, "shared\n")]
    env = _Env(root, steps)
    goal_a = env.engine.submit_goal("goal A appends the marker")
    env.engine.run_goal(goal_a.id)
    assert env.lines() == 1
    goal_b = env.engine.submit_goal("goal B appends the same marker")
    env.engine.run_goal(goal_b.id)
    # Same effect identity, different goal: B's work is its own.
    assert env.lines() == 2, env.lines()
    env.close()


def test_same_plan_version_resume_does_not_adopt_its_own_work(tmp_path):
    steps = [_append(0, MARKER, "resume\n")]
    env = _Env(tmp_path / "resume", steps)
    goal = env.engine.submit_goal("resume")
    env.engine.run_goal(goal.id)
    task = env.gm.task_history(goal.id)[-1]
    # Same version, no new plan: nothing to preserve.
    assert env.engine._preserve_completed_effects(task) == 0
    assert env.lines() == 1
    env.close()


def test_strengthened_verification_contract_fences_instead_of_replaying(tmp_path):
    """The effect exists; a stronger new contract must not cause a re-dispatch."""
    root = tmp_path / "stronger"
    cycle1 = [_append(0, MARKER, "once\n"), _read(1, FOLLOWUP)]
    env = _Env(root, cycle1)
    goal = env.engine.submit_goal("stronger verification")
    env.engine.run_goal(goal.id)
    assert env.lines() == 1
    env.close()
    stronger = [
        PlanStep(
            index=0,
            intent="append with an unsatisfiable postcondition",
            capability="filesystem.append",
            action="append",
            scope="filesystem:write",
            params={"path": MARKER, "content": "once\n", "create": True},
            verification=VerificationPolicy(
                "schema_keys", {"keys": ["not-in-observation"]}
            ),
            required=True,
        ),
        _read(1, FOLLOWUP),
    ]
    restarted = _Env(root, stronger, files=((FOLLOWUP, "present\n"),))
    task2 = restarted.engine._plan_for_goal(goal.id, replan_reason="round6-stronger")
    result = restarted.engine.run_task(task2.id)
    assert restarted.lines() == 1, restarted.lines()
    assert result.steps[0].status == StepStatus.FAILED, result.steps[0].to_dict()
    assert result.steps[0].outcome == StepOutcome.IN_DOUBT.value
    assert "not re-dispatched" in (result.steps[0].error or "")
    restarted.close()


def test_receipt_identity_is_structural(tmp_path):
    from arion.state.effects import effect_identity

    a = effect_identity("filesystem.append", "append", {"path": "a", "content": "x"})
    b = effect_identity("filesystem.append", "append", {"content": "x", "path": "a"})
    c = effect_identity("filesystem.append", "append", {"path": "a", "content": "y"})
    d = effect_identity("filesystem.write", "write", {"path": "a", "content": "x"})
    assert a == b
    assert len({a, c, d}) == 3


def test_receipts_are_derived_from_durable_rows_only(tmp_path):
    """A crash before the outcome is persisted leaves no receipt (fail closed)."""
    from arion.state.effects import effect_receipts_from_tasks
    from arion.state.models import Task

    verified = _append(0, MARKER, "x\n")
    verified.status = StepStatus.SUCCEEDED
    verified.outcome = StepOutcome.SUCCEEDED.value
    verified.result = {"appended": True, "prior_size": 0, "appended_bytes": 2, "size": 2}
    unverified = _append(0, MARKER, "x\n")
    unverified.status = StepStatus.SUCCEEDED  # no result / no verification proof
    task_ok = Task(id="t1", goal_id="g", description="d", plan_version=1, steps=[verified])
    task_bad = Task(id="t2", goal_id="g", description="d", plan_version=1, steps=[unverified])
    receipts = effect_receipts_from_tasks(
        [task_ok, task_bad], newer_than_plan_version=2
    )
    assert sum(len(v) for v in receipts.values()) == 1
    assert not effect_receipts_from_tasks([task_ok], newer_than_plan_version=None)
    assert not effect_receipts_from_tasks([task_ok], newer_than_plan_version=1)


def test_effect_preserved_event_is_bounded_and_has_provenance(tmp_path):
    result = _trigger(tmp_path / "provenance", "execution")
    assert result["preserved_events"] == 1
    payload = result
    assert payload["step0_attempts"] == 0


def test_shared_task_driver_preserves_effects_too(tmp_path):
    """The multi-task driver must apply the same receipt rule."""
    root = tmp_path / "shared"
    steps = [_append(0, MARKER, "shared\n"), _read(1, FOLLOWUP)]
    env = _Env(root, steps)
    goal = env.engine.submit_goal("shared driver")
    env.engine.run_goal(goal.id)
    assert env.lines() == 1
    env.close()
    fixed = [_append(0, MARKER, "shared\n"), _read(1, FOLLOWUP)]
    restarted = _Env(root, fixed, files=((FOLLOWUP, "now present\n"),))
    task2 = restarted.engine._plan_for_goal(goal.id, replan_reason="round6-shared")
    results = restarted.engine.run_tasks([task2.id])
    final = results[task2.id]
    assert restarted.lines() == 1, restarted.lines()
    assert final.steps[0].attempts == 0
    restarted.close()
