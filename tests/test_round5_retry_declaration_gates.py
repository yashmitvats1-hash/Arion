"""Round 5 (Issue #78) - declaration-aware retry gates for mutations.

Reproduced on candidate/reliability-2026-12-05 @ 5c505a4 (Fresh-11, Phase A):
the engine read the RESOLVED ``spec.retry_safe`` (permissive when the author
omitted it), so a mutation nobody declared retry-safe was

  * not journaled before dispatch (no durable fence before the effect),
  * retried mid-run after a failure (duplicate external effect), and
  * failed cleanly instead of IN_DOUBT (the goal could replan and re-apply).

This module is the focused regression for the scoped remediation:

  * a MUTATING action may be repeated, or treated as definitely not applied,
    only when ``retry_safe=True`` AND ``idempotent=True`` were both EXPLICITLY
    declared;
  * non-mutating behaviour is unchanged;
  * the approval fingerprint binds ``idempotent`` / ``retry_safe`` /
    ``reversible``;
  * ``ActionSpec.to_dict`` reports whether each property was declared.

Every test drives the real engine and asserts the target path executed
(attempt count, durable rows, file content). Controls are named as such.
"""

from __future__ import annotations

import copy
import importlib
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import arion  # noqa: E402

from arion.capabilities.filesystem import FilesystemReadCapability  # noqa: E402
from arion.capabilities import registry as _registry  # noqa: E402
from arion.capabilities.registry import (  # noqa: E402
    ActionSpec, CapabilityError, CapabilityRegistry,
)

# Resolved at import time so this module still COLLECTS on a tree without the
# remediation: the engine-level regressions below then run and fail there,
# which is the negative control for the change.
is_declared_retry_safe = getattr(_registry, "is_declared_retry_safe", None)
from arion.cognition.goals import GoalManager  # noqa: E402
from arion.cognition.progress import DeterministicProgressEvaluator  # noqa: E402
from arion.cognition.store import SQLiteCognitiveStore  # noqa: E402
from arion.cognition.strategy import StrategySelector  # noqa: E402
from arion.cognition.world_state import WorldStateMonitor  # noqa: E402
from arion.intelligence.router import DeterministicRouter  # noqa: E402
from arion.observability.events import EventLogger  # noqa: E402
from arion.orchestration.authz import (  # noqa: E402
    ApprovalOutcome, AutoApproveHandler, PendingApprovalHandler,
    RelativePathBoundary, ResourcePolicy,
)
from arion.orchestration.engine import ArionEngine  # noqa: E402
from arion.state.intents import INTENT_IN_FLIGHT, INTENT_SETTLED  # noqa: E402
from arion.state.models import (  # noqa: E402
    PlanStep, StepStatus, TaskStatus, VerificationPolicy,
)
from arion.state.store import SQLiteStorage  # noqa: E402

FS = "filesystem:path"
CAPABILITY = "probe.effect"
READ_CAPABILITY = "probe.look"


# --------------------------------------------------------------------------- #
# doubles
# --------------------------------------------------------------------------- #


def _mutation_spec(**overrides) -> ActionSpec:
    """A mutating action. ``retry_safe`` / ``idempotent`` are omitted unless a
    test passes them, which is exactly the undeclared case under test."""
    kwargs = dict(
        name="apply", description="append a line to a sandbox file",
        required_scope="filesystem:write", risk="low", side_effects="mutating",
        reversible=False, resource_kind=FS, resource_param="path",
        param_schema={"path": {"type": "string", "required": True},
                      "line": {"type": "string", "required": True}},
        default_verification={"policy": "non_empty"},
    )
    kwargs.update(overrides)
    return ActionSpec(**kwargs)


def _read_spec(**overrides) -> ActionSpec:
    kwargs = dict(
        name="look", description="read a sandbox file",
        required_scope="filesystem:read", risk="low", side_effects="read_only",
        resource_kind=FS, resource_param="path",
        param_schema={"path": {"type": "string", "required": True}},
        default_verification={"policy": "non_empty"},
    )
    kwargs.update(overrides)
    return ActionSpec(**kwargs)


class EffectCapability:
    """Appends one line per call (NOT idempotent), then optionally fails."""

    name = CAPABILITY
    description = "test-only non-idempotent mutation"

    def __init__(self, sandbox: Path, spec: ActionSpec, *, fail_times: int = 0,
                 crash_signal: Path | None = None, storage=None,
                 idempotent_effect: bool = False):
        self.sandbox_root = Path(sandbox).resolve()
        self.sandbox = self.sandbox_root
        self.actions = [spec]
        self.fail_times = fail_times
        self.crash_signal = crash_signal
        self.storage = storage
        self.idempotent_effect = idempotent_effect
        self.calls = 0
        self.saw_intent_before_effect: list[bool] = []

    def execute(self, action, params):
        if action != "apply":
            raise ValueError(action)
        self.calls += 1
        if self.storage is not None:
            rows = self.storage.list_mutation_intents(open_only=True)
            self.saw_intent_before_effect.append(
                any(r.capability == CAPABILITY and r.status == INTENT_IN_FLIGHT
                    for r in rows))
        target = (self.sandbox_root / params["path"]).resolve()
        target.relative_to(self.sandbox_root)
        if self.idempotent_effect:
            # overwrite with the same bytes: repeating the call leaves the
            # same end state (what `idempotent=True` promises)
            with open(target, "w", encoding="utf-8") as handle:
                handle.write(params["line"] + "\n")
                handle.flush()
                os.fsync(handle.fileno())
        else:
            with open(target, "a", encoding="utf-8") as handle:
                handle.write(params["line"] + "\n")
                handle.flush()
                os.fsync(handle.fileno())
        if self.crash_signal is not None:
            self.crash_signal.write_text("side effect durable; exiting", encoding="utf-8")
            os._exit(86)
        if self.calls <= self.fail_times:
            raise CapabilityError("transport failed after the effect")
        return {"applied": True, "path": params["path"]}

    def observe_effect(self, action, params):
        target = (self.sandbox_root / params["path"]).resolve()
        try:
            target.relative_to(self.sandbox_root)
            return target.is_file()
        except (OSError, ValueError):
            return None


class ReadCapability:
    """Read-only action that fails ``fail_times`` times before succeeding."""

    name = READ_CAPABILITY
    description = "test-only read"

    def __init__(self, sandbox: Path, spec: ActionSpec, *, fail_times: int = 0):
        self.sandbox_root = Path(sandbox).resolve()
        self.sandbox = self.sandbox_root
        self.actions = [spec]
        self.fail_times = fail_times
        self.calls = 0

    def execute(self, action, params):
        if action != "look":
            raise ValueError(action)
        self.calls += 1
        if self.calls <= self.fail_times:
            raise CapabilityError("transient read failure")
        target = (self.sandbox_root / params["path"]).resolve()
        target.relative_to(self.sandbox_root)
        return {"text": target.read_text(encoding="utf-8")}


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


def _apply_step(path="notes.txt", line="X"):
    return PlanStep(
        index=0, intent="append a line", capability=CAPABILITY, action="apply",
        scope="filesystem:write", params={"path": path, "line": line},
        verification=VerificationPolicy("non_empty"),
    )


def _look_step(path="notes.txt"):
    return PlanStep(
        index=0, intent="read a file", capability=READ_CAPABILITY, action="look",
        scope="filesystem:read", params={"path": path},
        verification=VerificationPolicy("non_empty"),
    )


def _policy(risk_approve=frozenset()):
    return ResourcePolicy(
        allowed_scopes={"filesystem:read", "filesystem:write"},
        risk_deny=set(), risk_approve=set(risk_approve),
        boundaries={FS: RelativePathBoundary()},
    )


def _engine(db_path: Path, sandbox: Path, planner, capability, *,
            approval_handler=None, risk_approve=frozenset()):
    storage = SQLiteStorage(db_path)
    registry = CapabilityRegistry()
    registry.register(FilesystemReadCapability(sandbox))
    registry.register(capability)
    events = EventLogger(sinks=[storage])
    cognitive = SQLiteCognitiveStore(db_path)
    wm = WorldStateMonitor(cognitive, sink=events)
    wm.observe("registered_capabilities", sorted(registry.list()), source="system")
    gm = GoalManager(storage=storage, cognitive_store=cognitive, events=events,
                     strategy_selector=StrategySelector(),
                     progress_evaluator=DeterministicProgressEvaluator(),
                     world_monitor=wm)
    engine = ArionEngine(
        storage=storage, registry=registry, planner=planner,
        router=DeterministicRouter(planner), events=events,
        policy=_policy(risk_approve),
        approval_handler=approval_handler or AutoApproveHandler(),
        goal_manager=gm, world_monitor=wm,
    )
    return engine, gm, storage


def _sandbox(tmp_path: Path) -> Path:
    sb = tmp_path / "sandbox"
    sb.mkdir()
    (sb / "notes.txt").write_text("hello\n", encoding="utf-8")
    return sb


def _run_mutation(tmp_path: Path, spec: ActionSpec, *, fail_times: int = 1,
                  idempotent_effect: bool = False):
    sb = _sandbox(tmp_path)
    cap = EffectCapability(sb, spec, fail_times=fail_times,
                           idempotent_effect=idempotent_effect)
    engine, gm, storage = _engine(
        tmp_path / "m.db", sb, FixedPlanner([_apply_step()], {CAPABILITY}), cap)
    try:
        goal = engine.submit_goal("append a line")
        engine.run_goal(goal.id)
        task = gm.task_history(goal.id)[-1]
        recoveries = list(engine.recovery_store.list_recoveries(task_id=task.id))
        intents = list(storage.list_mutation_intents(task_id=task.id))
        content = (sb / "notes.txt").read_text(encoding="utf-8")
        return cap, task, recoveries, intents, content
    finally:
        engine.close()


# --------------------------------------------------------------------------- #
# 1. the predicate
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("kwargs, expected", [
    ({}, False),                                        # nothing declared
    ({"retry_safe": True}, False),                      # idempotent omitted
    ({"idempotent": True}, False),                      # retry_safe omitted
    ({"retry_safe": False, "idempotent": True}, False),
    ({"retry_safe": True, "idempotent": False}, False),
    ({"retry_safe": True, "idempotent": True}, True),
])
def test_is_declared_retry_safe_requires_both_explicit_declarations(kwargs, expected):
    assert is_declared_retry_safe is not None, (
        "arion.capabilities.registry does not expose is_declared_retry_safe")
    assert is_declared_retry_safe(_mutation_spec(**kwargs)) is expected


# --------------------------------------------------------------------------- #
# 2. the reproduced defect: an undeclared mutation must not be repeated
# --------------------------------------------------------------------------- #


def test_undeclared_mutation_is_journaled_before_dispatch(tmp_path):
    """The durable fence is written BEFORE the effect for an undeclared
    mutation (Round 5: `engine._execute_step` journals unless the action is
    explicitly declared retry-safe)."""
    sb = _sandbox(tmp_path)
    cap = EffectCapability(sb, _mutation_spec(), fail_times=0)
    engine, gm, storage = _engine(
        tmp_path / "j.db", sb, FixedPlanner([_apply_step()], {CAPABILITY}), cap)
    cap.storage = storage
    try:
        goal = engine.submit_goal("append a line")
        engine.run_goal(goal.id)
        assert cap.calls == 1
        assert cap.saw_intent_before_effect == [True], (
            "no in-flight mutation intent existed when the effect was applied")
        rows = storage.list_mutation_intents()
        assert len(rows) == 1
        assert rows[0].status == INTENT_SETTLED and rows[0].outcome == "succeeded"
    finally:
        engine.close()


def test_undeclared_mutation_failure_is_not_retried_and_is_fenced(tmp_path):
    """REGRESSION (reproduced on 5c505a4: 2 calls, 'hello world world')."""
    cap, task, recoveries, intents, content = _run_mutation(tmp_path, _mutation_spec())
    assert cap.calls == 1, f"undeclared mutation attempted {cap.calls}x"
    assert content == "hello\nX\n", f"effect duplicated: {content!r}"
    assert len(recoveries) == 1, "no recovery record for an undeclared failed mutation"
    assert task.status == TaskStatus.FAILED
    step = task.steps[0]
    # the lifecycle label is FAILED; the canonical outcome is in_doubt
    assert step.status == StepStatus.FAILED
    assert step.outcome == "in_doubt"
    assert len(intents) == 1 and intents[0].attempt == 1


def test_retry_safe_true_without_idempotent_is_not_retried(tmp_path):
    """`retry_safe=True` alone does not authorise repetition: a retry
    re-dispatches the same invocation, so idempotence must be declared too."""
    cap, task, recoveries, _intents, content = _run_mutation(
        tmp_path, _mutation_spec(retry_safe=True))
    assert cap.calls == 1
    assert content == "hello\nX\n"
    assert len(recoveries) == 1
    assert task.steps[0].outcome == "in_doubt"


def test_declared_non_retry_safe_mutation_is_not_retried(tmp_path):
    """CONTROL: the pre-existing declared contract is unchanged."""
    cap, task, recoveries, _intents, content = _run_mutation(
        tmp_path, _mutation_spec(retry_safe=False, idempotent=False))
    assert cap.calls == 1
    assert content == "hello\nX\n"
    assert len(recoveries) == 1
    assert task.steps[0].outcome == "in_doubt"


def test_declared_retry_safe_idempotent_mutation_is_still_retried(tmp_path):
    """CONTROL: an explicitly declared retry-safe + idempotent mutation keeps
    its retry and is NOT fenced (the gate still permits the declared case).
    The double really is idempotent here (overwrite), so the end state is the
    same as a single application."""
    cap, task, recoveries, _intents, content = _run_mutation(
        tmp_path, _mutation_spec(retry_safe=True, idempotent=True),
        idempotent_effect=True)
    assert cap.calls == 2, "explicitly declared retry-safe mutation was not retried"
    assert content == "X\n", f"idempotent retry changed the end state: {content!r}"
    assert recoveries == []
    assert task.steps[0].status == StepStatus.SUCCEEDED


# --------------------------------------------------------------------------- #
# 3. non-mutating behaviour is unchanged (scope control)
# --------------------------------------------------------------------------- #


def _run_read(tmp_path: Path, spec: ActionSpec, *, fail_times: int = 1):
    sb = _sandbox(tmp_path)
    cap = ReadCapability(sb, spec, fail_times=fail_times)
    engine, gm, storage = _engine(
        tmp_path / "r.db", sb, FixedPlanner([_look_step()], {READ_CAPABILITY}), cap)
    try:
        goal = engine.submit_goal("read a file")
        engine.run_goal(goal.id)
        task = gm.task_history(goal.id)[-1]
        return cap, task, list(engine.recovery_store.list_recoveries(task_id=task.id))
    finally:
        engine.close()


def test_non_mutating_action_with_undeclared_retry_safe_is_still_retried(tmp_path):
    """SCOPE CONTROL: the remediation is limited to mutations."""
    cap, task, recoveries = _run_read(tmp_path, _read_spec())
    assert cap.calls == 2
    assert task.steps[0].status == StepStatus.SUCCEEDED
    assert recoveries == []


def test_non_mutating_action_declared_not_retry_safe_is_not_retried(tmp_path):
    cap, task, recoveries = _run_read(tmp_path, _read_spec(retry_safe=False))
    assert cap.calls == 1
    assert task.steps[0].status == StepStatus.FAILED
    assert recoveries == []


# --------------------------------------------------------------------------- #
# 4. hard crash after an undeclared mutation: fenced, never replayed
# --------------------------------------------------------------------------- #


_CHILD = '''
import sys
from pathlib import Path
sys.path.insert(0, {repo!r})
import arion
Path({root!r}, "child-import.txt").write_text(str(Path(arion.__file__).resolve()), encoding="utf-8")
import importlib
mod = importlib.import_module("tests.test_round5_retry_declaration_gates")
mod._crash_child(Path({root!r}))
'''


def _build_for_crash(root: Path):
    sandbox = root / "sandbox"
    cap = EffectCapability(sandbox, _mutation_spec(), crash_signal=root / "crash-signal.txt")
    engine, gm, storage = _engine(
        root / "crash.db", sandbox, FixedPlanner([_apply_step()], {CAPABILITY}), cap)
    return engine, gm, storage


def _crash_child(root: Path) -> None:
    """Child: applies the undeclared mutation and hard-exits (86) before any
    outcome is persisted."""
    engine, _gm, _storage = _build_for_crash(root)
    goal_id = (root / "goal-id.txt").read_text(encoding="utf-8")
    engine.run_goal(goal_id)
    raise AssertionError("child should have exited inside the capability")


def _assert_child_tree(root: Path, child, label: str) -> None:
    """Fail closed unless the child proves it imported THIS tree."""
    expected = Path(arion.__file__).resolve()
    marker = root / "child-import.txt"
    tail = child.stdout[-2000:] + child.stderr[-2000:]
    assert marker.exists(), (
        f"{label}: child did not attest its import (import/setup failure): "
        f"rc={child.returncode}\n" + tail)
    attested = Path(marker.read_text(encoding="utf-8").strip()).resolve()
    assert attested == expected, (
        f"{label}: child imported a foreign tree {attested} (expected {expected})")


def _expire_leases(engine, goal_id):
    future = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    engine.storage.reclaim_expired(now=future)
    engine.storage.reclaim_expired(now=future, resource_kind="arion:goal-run",
                                   resource=goal_id)
    engine.scheduler_registry.reclaim_stale(now=future)


def test_hard_crash_after_undeclared_mutation_is_fenced_not_replayed(tmp_path):
    """GUARD, not a base-defect reproducer: on 5c505a4 the durable
    ``mutation.attempted`` event already makes the resume path fence an
    undeclared mutation (measured: no intent row, one recovery record, no
    replay). This keeps that property true after the change, when the intent
    journal is the fence."""
    sandbox = _sandbox(tmp_path)
    engine, _gm, _storage = _build_for_crash(tmp_path)
    try:
        goal = engine.submit_goal("append a line")
        (tmp_path / "goal-id.txt").write_text(goal.id, encoding="utf-8")
    finally:
        engine.close()

    child = subprocess.run(
        [sys.executable, "-c", _CHILD.format(repo=str(REPO), root=str(tmp_path))],
        capture_output=True, text=True, timeout=120, cwd=str(REPO),
    )
    _assert_child_tree(tmp_path, child, "undeclared mutation crash")
    assert child.returncode == 86, child.stdout[-2000:] + child.stderr[-2000:]
    assert (tmp_path / "crash-signal.txt").exists()
    assert (sandbox / "notes.txt").read_text(encoding="utf-8") == "hello\nX\n"

    engine, gm, _storage = _build_for_crash(tmp_path)
    try:
        _expire_leases(engine, goal.id)
        task = gm.task_history(goal.id)[-1]
        engine.run_task(task.id)
        task = gm.task_history(goal.id)[-1]
        assert (sandbox / "notes.txt").read_text(encoding="utf-8") == "hello\nX\n", (
            "the undeclared mutation was replayed after the crash")
        assert task.status == TaskStatus.FAILED
        recoveries = list(engine.recovery_store.list_recoveries(task_id=task.id))
        assert len(recoveries) == 1, "no recovery record after an in-doubt crash"
    finally:
        engine.close()


# --------------------------------------------------------------------------- #
# 5. the approval fingerprint binds the retry declarations
# --------------------------------------------------------------------------- #


def _approval_engine(tmp_path: Path):
    sb = _sandbox(tmp_path)
    cap = ReadCapability(sb, _read_spec(retry_safe=True, idempotent=True))
    engine, gm, storage = _engine(
        tmp_path / "a.db", sb, FixedPlanner([_look_step()], {READ_CAPABILITY}), cap,
        approval_handler=PendingApprovalHandler(), risk_approve={"low"})
    return engine, gm, storage, cap


def _request(engine, spec):
    from arion.orchestration.authz import Actor, AuthorizationRequest
    return AuthorizationRequest(
        actor=Actor.user("u"), task_id="t", step_index=0,
        capability=READ_CAPABILITY, action="look", scope=spec.required_scope,
        params={"path": "notes.txt"}, resource="notes.txt", resource_kind=FS,
        risk=spec.risk, side_effects=spec.side_effects,
        idempotent=spec.idempotent, retry_safe=spec.retry_safe)


def test_authz_fingerprint_changes_with_each_retry_declaration(tmp_path):
    engine, _gm, _storage, cap = _approval_engine(tmp_path)
    try:
        spec = cap.actions[0]
        base = engine._authz_fingerprint(_request(engine, spec))
        assert engine._authz_fingerprint(_request(engine, spec)) == base  # control

        spec.retry_safe = False
        changed = engine._authz_fingerprint(_request(engine, spec))
        spec.retry_safe = True
        assert changed != base, "fingerprint ignores retry_safe"

        spec.idempotent = False
        changed = engine._authz_fingerprint(_request(engine, spec))
        spec.idempotent = True
        assert changed != base, "fingerprint ignores idempotent"

        spec.reversible = not spec.reversible
        changed = engine._authz_fingerprint(_request(engine, spec))
        spec.reversible = not spec.reversible
        assert changed != base, "fingerprint ignores reversible"
    finally:
        engine.close()


def test_stored_approval_does_not_survive_a_retry_declaration_change(tmp_path):
    """An approval granted for retry_safe=True must not authorise the same
    step after the declaration is withdrawn (Fresh-03 F03-02)."""
    engine, gm, _storage, cap = _approval_engine(tmp_path)
    try:
        goal = engine.submit_goal("read a file")
        engine.run_goal(goal.id)
        requests = engine.approval_store.list_requests()
        assert len(requests) == 1 and cap.calls == 0
        engine.resolve_approval_request(requests[0].approval_id,
                                        ApprovalOutcome.APPROVED, actor="user:alice")

        # Withdraw the retry declaration BEFORE the approved step executes.
        cap.actions[0].retry_safe = False
        engine.run_goal(goal.id)
        assert cap.calls == 0, "stale approval authorised execution after the change"
        requests = engine.approval_store.list_requests()
        assert len(requests) == 2, "no fresh approval request after the change"
        assert requests[1].approval_id != requests[0].approval_id
        assert requests[1].fingerprint != requests[0].fingerprint

        # the fresh approval is the only thing that can authorise the step
        engine.resolve_approval_request(requests[1].approval_id,
                                        ApprovalOutcome.APPROVED, actor="user:alice")
        engine.run_goal(goal.id)
        assert cap.calls == 1, "freshly approved step did not execute"
    finally:
        engine.close()


# --------------------------------------------------------------------------- #
# 6. declaration provenance in the catalog
# --------------------------------------------------------------------------- #


def test_action_spec_to_dict_reports_declaration_provenance():
    declared = _mutation_spec(retry_safe=False, idempotent=False).to_dict()
    assert declared["retry_safe"] is False and declared["retry_safe_declared"] is True
    assert declared["idempotent"] is False and declared["idempotent_declared"] is True
    assert declared["side_effects_declared"] is True

    omitted = _mutation_spec().to_dict()
    assert omitted["retry_safe_declared"] is False
    assert omitted["idempotent_declared"] is False
    assert omitted["side_effects_declared"] is True
