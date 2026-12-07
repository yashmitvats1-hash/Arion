"""Round 6 P0 — implicit retry metadata never authorises repeating a mutation.

Issue #79 P0 (Fresh-11 / Agent 11): the engine's retry, journal and in-doubt
decisions read the RESOLVED ``spec.retry_safe``.  For a mutation that value can
be a fail-closed default, and an author can declare ``retry_safe=True`` while
leaving idempotence unknown.  Either way the engine would re-dispatch the same
external invocation after a transient failure.

Contract under test:

* a MUTATION is repeated automatically only on an EXPLICIT
  ``retry_safe=True`` AND ``idempotent=True`` declaration
  (``registry.is_declared_retry_safe``);
* everything else is journaled before dispatch, never retried mid-run, and
  fenced as IN_DOUBT when it fails;
* non-mutating (read-only) actions keep their historical behaviour;
* the retry/idempotency/reversibility declarations are bound into the approval
  fingerprint, so withdrawing one invalidates a stored approval;
* a repetition declaration is never proof that a prior attempt completed -
  that is the verified-effect receipt (tests/test_round6_effect_replay.py).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from arion.capabilities.registry import (
    ActionSpec,
    CapabilityError,
    CapabilityRegistry,
    is_declared_retry_safe,
)
from arion.cognition.goals import GoalManager
from arion.cognition.progress import DeterministicProgressEvaluator
from arion.cognition.store import SQLiteCognitiveStore
from arion.cognition.strategy import StrategySelector
from arion.cognition.world_state import WorldStateMonitor
from arion.intelligence.router import DeterministicRouter
from arion.observability.events import EventLogger
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.orchestration.engine import ArionEngine
from arion.state.models import PlanStep, StepOutcome, StepStatus, Task, TaskStatus, VerificationPolicy
from arion.state.store import SQLiteStorage

FS = "filesystem:path"
CAP = "flaky.mutate"


class _FlakyMutation:
    """Writes a marker then fails; declarations are injected per test."""

    name = CAP
    description = "Flaky mutating capability used to test retry declarations."

    def __init__(self, root: Path, *, spec: ActionSpec, fail_times: int = 10):
        self.root = Path(root)
        self.actions = [spec]
        self.fail_times = fail_times
        self.calls = 0

    def execute(self, action, params):
        self.calls += 1
        target = self.root / params["path"]
        target.write_text("x\n", encoding="utf-8")
        if self.calls <= self.fail_times:
            raise CapabilityError("transient failure after the side effect")
        return {"ok": True}


def _spec(
    *,
    side_effects: str = "mutating",
    retry_safe: bool,
    idempotent: bool | None = None,
    include_idempotent: bool = True,
    include_retry_safe: bool = True,
) -> ActionSpec:
    kwargs = dict(
        name="run",
        description="flaky mutation",
        required_scope="filesystem:write",
        risk="low",
        side_effects=side_effects,
        reversible=False,
        resource_kind=FS,
        resource_param="path",
        param_schema={"path": {"type": "string", "required": True}},
        default_verification={"policy": "append_verified", "args": {}},
    )
    if include_retry_safe:
        kwargs["retry_safe"] = retry_safe
    if include_idempotent and idempotent is not None:
        kwargs["idempotent"] = idempotent
    return ActionSpec(**kwargs)


class _FixedPlanner:
    last_source = "deterministic"
    last_transformation = None

    def __init__(self, step):
        self.step = step

    def plan(self, goal_description, task_id, registry, context=None):
        import copy

        return [copy.deepcopy(self.step)]

    def required_capabilities(self, goal_description):
        return {self.step.capability}


def _engine(db: Path, root: Path, capability, step):
    storage = SQLiteStorage(db)
    registry = CapabilityRegistry()
    registry.register(capability)
    events = EventLogger(sinks=[storage])
    planner = _FixedPlanner(step)
    cognitive = SQLiteCognitiveStore(db)
    world = WorldStateMonitor(cognitive, sink=events)
    world.observe("registered_capabilities", sorted(registry.list()), source="system")
    gm = GoalManager(
        storage=storage,
        cognitive_store=cognitive,
        events=events,
        strategy_selector=StrategySelector(),
        progress_evaluator=DeterministicProgressEvaluator(),
        world_monitor=world,
    )
    engine = ArionEngine(
        storage=storage,
        registry=registry,
        planner=planner,
        router=DeterministicRouter(planner),
        events=events,
        policy=ResourcePolicy(
            allowed_scopes={"filesystem:write"},
            boundaries={FS: RelativePathBoundary()},
        ),
        goal_manager=gm,
        world_monitor=world,
        strategy_selector=StrategySelector(),
    )
    return engine, storage


def _step(params=None) -> PlanStep:
    return PlanStep(
        index=0,
        intent="flaky mutation",
        capability=CAP,
        action="run",
        scope="filesystem:write",
        params={"path": "marker.txt"} if params is None else params,
        verification=VerificationPolicy("append_verified", {}),
        max_attempts=3,
    )


def _run(tmp_path: Path, spec: ActionSpec):
    root = tmp_path / "sandbox"
    root.mkdir(parents=True, exist_ok=True)
    db = tmp_path / "state.db"
    capability = _FlakyMutation(root, spec=spec)
    engine, storage = _engine(db, root, capability, _step())
    goal = engine.submit_goal("retry declaration gate")
    task = engine.create_task(goal)
    task.steps = [_step()]
    storage.save_task(task)
    result = engine.run_task(task.id)
    intents = engine.storage.list_mutation_intents(task_id=task.id)
    kinds = [e.kind for e in storage.list_events(task.id)]
    out = {
        "calls": capability.calls,
        "status": result.status.value,
        "step_status": result.steps[0].status.value,
        "outcome": result.steps[0].outcome,
        "attempts": result.steps[0].attempts,
        "intents": len(intents),
        "kinds": kinds,
    }
    engine.close()
    return out


def test_explicit_retry_safe_and_idempotent_mutation_is_retried(tmp_path):
    """Positive control: an explicit declaration still permits repetition."""
    result = _run(
        tmp_path,
        _spec(retry_safe=True, idempotent=True),
    )
    assert result["calls"] == 3, result
    assert result["attempts"] == 3, result
    assert "step.retrying" in result["kinds"]
    assert result["intents"] == 0, result  # replay-safe work is not journaled


def test_retry_safe_without_idempotence_is_never_retried(tmp_path):
    result = _run(tmp_path, _spec(retry_safe=True, idempotent=None, include_idempotent=False))
    assert result["calls"] == 1, result
    assert result["attempts"] == 1, result
    assert "step.retrying" not in result["kinds"]
    assert result["outcome"] == StepOutcome.IN_DOUBT.value, result
    assert result["intents"] == 1, result


def test_declared_non_idempotent_mutation_is_never_retried(tmp_path):
    result = _run(tmp_path, _spec(retry_safe=True, idempotent=False))
    assert result["calls"] == 1, result
    assert result["outcome"] == StepOutcome.IN_DOUBT.value, result
    assert result["intents"] == 1, result


def test_undeclared_retry_safe_mutation_is_journaled_and_fenced(tmp_path):
    result = _run(tmp_path, _spec(retry_safe=False, include_retry_safe=False))
    assert result["calls"] == 1, result
    assert result["outcome"] == StepOutcome.IN_DOUBT.value, result
    assert result["intents"] == 1, result


def test_read_only_action_keeps_resolved_retry_behaviour(tmp_path):
    result = _run(
        tmp_path,
        _spec(side_effects="read_only", retry_safe=True, idempotent=None, include_idempotent=False),
    )
    # A read-only action has no external effect to duplicate.
    assert result["calls"] == 3, result
    assert "step.retrying" in result["kinds"]


def test_is_declared_retry_safe_matrix():
    assert is_declared_retry_safe(_spec(retry_safe=True, idempotent=True)) is True
    assert is_declared_retry_safe(_spec(retry_safe=True, idempotent=False)) is False
    assert is_declared_retry_safe(_spec(retry_safe=True, include_idempotent=False)) is False
    assert is_declared_retry_safe(_spec(retry_safe=False, idempotent=True)) is False
    assert is_declared_retry_safe(_spec(retry_safe=False, include_retry_safe=False)) is False
    assert is_declared_retry_safe(None) is False


def _authz_request(engine, step):
    spec = engine.registry.action_spec(step.capability, step.action)
    task = Task(id="t", goal_id="g", description="d", steps=[step])
    return engine._build_authz_request(task, step, spec)


def test_withdrawing_a_retry_declaration_invalidates_an_approval(tmp_path):
    root = tmp_path / "sandbox"
    root.mkdir(parents=True, exist_ok=True)
    declared = _spec(retry_safe=True, idempotent=True)
    capability = _FlakyMutation(root, spec=declared, fail_times=0)
    engine, storage = _engine(tmp_path / "state.db", root, capability, _step())
    first = engine._authz_fingerprint(_authz_request(engine, _step()))
    # Same capability, idempotence withdrawn: a stored approval must not match.
    engine.registry.register(
        _FlakyMutation(root, spec=_spec(retry_safe=True, idempotent=False), fail_times=0)
    )
    second = engine._authz_fingerprint(_authz_request(engine, _step()))
    assert first["declarations"] != second["declarations"]
    assert first != second
    engine.close()
