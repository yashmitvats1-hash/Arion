"""Agent 11 — Round 6 / Issue #79 Pre-Integration Audit Suite for Scoped Retry Patch (`958511d371`).

Runs against clean `git archive` snapshots (`PYTHONPATH=<archive_root>`,
`ARION_EXPECTED_TREE=<archive_root>`, `arion.__file__` prefix-attested) of:
  1. Frozen baseline `candidate/reliability-2026-12-05` @ `5c505a413de867d485a53ad8d66da5bd097cb9c2`
  2. Agent 6 scoped retry patch proposal @ `958511d37117dbfac5761b2165d9e03073e31ac6`
  3. Future Agent-1-designated Round 6 canonical remediation descendant SHA.

Contains 5 paired defect/control checks (10 nodes total):
  - R6-A11-01a / 01b: `engine.py:888` `_replay_unsafe_unfinished` / `_in_doubt_steps`
    still reads bare `getattr(spec, "retry_safe", False)`, skipping open/unreadable
    `MutationIntent` journal fencing when `retry_safe` was omitted or `idempotent=False`.
  - R6-A11-02a / 02b: `engine.py:5747` post-mutation `storage.save_task` failure inside
    `_execute_step` `finally:` still reads `not getattr(spec, "retry_safe", False)`,
    skipping `_record_recovery_required` when `retry_safe` was omitted.
  - R6-A11-03a / 03b: `engine.py:5793` `retry_ok = spec.retry_safe if not mutating ...`
    still retries non-mutating actions that explicitly declare `idempotent=False` (or omit
    `retry_safe`), paired with the mandatory positive control that an explicitly declared
    `(side_effects='mutating', idempotent=True, retry_safe=True)` action DOES retry and succeed.
  - R6-A11-04a / 04b: `engine.py:5576` `_authz_fingerprint_base` hashes resolved booleans
    without `*_declared` provenance, so flipping a mutating action from omitted
    (`is_declared_retry_safe=False`) to explicit `retry_safe=True, idempotent=True`
    (`is_declared_retry_safe=True`) leaves the approval fingerprint unchanged and reuses
    a stale approval; also checks `AuthorizationRequest.reversible` and `to_dict()`.
  - R6-A11-05a / 05b: Cross-task replan boundary (Agent 25 P0 family): confirms that even
    with `958511d371` active, a previously succeeded & verified `filesystem.append`
    (`retry_safe=False, idempotent=False`) replays (`1 -> 2` external appends) when a
    later step in Task #1 fails and `run_goal` replans Task #2, paired with a 1-effect control.
"""

from __future__ import annotations

import os
from pathlib import Path
from types import SimpleNamespace

import arion

EXPECTED_TREE = Path(os.environ.get("ARION_EXPECTED_TREE", Path(__file__).resolve().parents[4])).resolve()
ACTUAL_ARION = Path(arion.__file__).resolve()
assert str(ACTUAL_ARION).startswith(str(EXPECTED_TREE) + "/"), (
    f"Foreign tree import: actual={ACTUAL_ARION}, expected_prefix={EXPECTED_TREE}"
)

from arion.capabilities.append import FilesystemAppendCapability
from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.registry import ActionSpec, CapabilityError, CapabilityRegistry
from arion.cognition.goals import GoalManager
from arion.cognition.progress import DeterministicProgressEvaluator
from arion.cognition.store import SQLiteCognitiveStore
from arion.cognition.strategy import StrategySelector
from arion.cognition.world_state import WorldStateMonitor
from arion.intelligence.router import DeterministicRouter
from arion.observability.events import EventLogger
from arion.orchestration.authz import (
    ApprovalOutcome,
    AutoApproveHandler,
    PendingApprovalHandler,
    RelativePathBoundary,
    ResourcePolicy,
)
from arion.orchestration.engine import ArionEngine
from arion.state.models import PlanStep, StepStatus, TaskStatus, VerificationPolicy
from arion.state.store import SQLiteStorage

FS = "filesystem:path"


def _build_harness(
    tmp_path: Path,
    extra_caps: list,
    steps_fn,
    *,
    required_caps: set[str],
    approval_handler=None,
    risk_approve: set[str] | None = None,
):
    sb = tmp_path / "sandbox"
    sb.mkdir(parents=True, exist_ok=True)
    if not (sb / "notes.txt").exists():
        (sb / "notes.txt").write_text("hello", encoding="utf-8")

    class _Planner:
        last_source = "deterministic"
        last_transformation = None

        def plan(self, goal_description, task_id, registry, context=None):
            return steps_fn()

        def required_capabilities(self, goal_description):
            return set(required_caps)

    storage = SQLiteStorage(tmp_path / "state.db")
    registry = CapabilityRegistry()
    registry.register(FilesystemReadCapability(sb))
    for cap in extra_caps:
        registry.register(cap)
    events = EventLogger(sinks=[storage])
    planner = _Planner()
    cognitive = SQLiteCognitiveStore(tmp_path / "state.db")
    wm = WorldStateMonitor(cognitive, sink=events)
    wm.observe("registered_capabilities", sorted(registry.list()), source="system")
    gm = GoalManager(
        storage=storage,
        cognitive_store=cognitive,
        events=events,
        strategy_selector=StrategySelector(),
        progress_evaluator=DeterministicProgressEvaluator(),
        world_monitor=wm,
    )
    policy = ResourcePolicy(
        allowed_scopes={"filesystem:read", "filesystem:write", "probe:read", "probe:write"},
        risk_deny=set(),
        risk_approve={"high"} if risk_approve is None else set(risk_approve),
        boundaries={FS: RelativePathBoundary()},
    )
    engine = ArionEngine(
        storage=storage,
        registry=registry,
        planner=planner,
        router=DeterministicRouter(planner),
        events=events,
        policy=policy,
        approval_handler=approval_handler or AutoApproveHandler(),
        goal_manager=gm,
        world_monitor=wm,
    )
    return engine, gm, storage, sb


# ---------------------------------------------------------------------------
# R6-A11-01: `engine.py:888` `_replay_unsafe_unfinished` / `_in_doubt_steps`
# still reads bare `getattr(spec, "retry_safe", False)` on `958511d371`!
# ---------------------------------------------------------------------------

class _CustomSpecAppend(FilesystemAppendCapability):
    def __init__(self, sandbox: Path, spec: ActionSpec):
        Path(sandbox).mkdir(parents=True, exist_ok=True)
        super().__init__(sandbox)
        self.actions = [spec]
        self.calls = 0

    def execute(self, action, params):
        self.calls += 1
        return super().execute(action, dict(params))


def _append_step(max_attempts: int = 1) -> list[PlanStep]:
    return [
        PlanStep(
            index=0,
            intent="append notes",
            capability="filesystem.append",
            action="append",
            scope="filesystem:write",
            params={"path": "notes.txt", "content": " world", "create": False},
            max_attempts=max_attempts,
            verification=VerificationPolicy("append_verified"),
        )
    ]


def test_r6_a11_01b_control_explicit_retry_false_fenced_by_in_doubt_steps(tmp_path):
    """Positive control: when an open `MutationIntent` row exists for an
    unfinished step with explicit `retry_safe=False`, `_in_doubt_steps(task)`
    detects it and `_fence_task_on_in_doubt_mutation(task)` fences into recovery
    without invoking the capability."""
    spec = ActionSpec(
        name="append",
        description="append",
        required_scope="filesystem:write",
        risk="low",
        side_effects="mutating",
        reversible=False,
        idempotent=False,
        retry_safe=False,
        resource_kind=FS,
        resource_param="path",
        default_verification={"policy": "append_verified", "args": {}},
        trusted_verification=("append_verified",),
    )
    cap = _CustomSpecAppend(tmp_path / "sandbox", spec)
    engine, gm, storage, _sb = _build_harness(
        tmp_path, [cap], _append_step, required_caps={"filesystem.append"}
    )
    try:
        goal = engine.submit_goal("append notes")
        task = engine.create_task(goal)
        task.steps = _append_step()
        storage.save_task(task)
        engine._persist_mutation_intent(task, task.steps[0], spec)
        in_doubt = engine._in_doubt_steps(task)
        assert in_doubt is not None and [s.index for s in in_doubt] == [0]
        assert engine._fence_task_on_in_doubt_mutation(task) is True
        assert cap.calls == 0
        assert len(list(engine.recovery_store.list_recoveries(task_id=task.id))) == 1
    finally:
        storage.close()


def test_r6_a11_01a_defect_omitted_retry_safe_skipped_by_replay_unsafe_unfinished(tmp_path):
    """DEFECT IN `958511d371` (`engine.py:888`): `_execute_attempts` (`:5802`)
    journals a `MutationIntent` row when `retry_safe` was omitted, YET
    `_replay_unsafe_unfinished` (`:888`) still checks `getattr(spec, 'retry_safe', False)`
    (which is True!) and returns `[]`, causing `_in_doubt_steps` and
    `_fence_task_on_in_doubt_mutation` (including unreadable-journal fail-closed)
    to miss the open journal row completely."""
    spec = ActionSpec(
        name="append",
        description="append",
        required_scope="filesystem:write",
        risk="low",
        side_effects="mutating",
        reversible=False,
        idempotent=False,
        # retry_safe OMITTED (`retry_safe_declared=False`, `is_declared_retry_safe=False`)
        resource_kind=FS,
        resource_param="path",
        default_verification={"policy": "append_verified", "args": {}},
        trusted_verification=("append_verified",),
    )
    cap = _CustomSpecAppend(tmp_path / "sandbox", spec)
    engine, gm, storage, _sb = _build_harness(
        tmp_path, [cap], _append_step, required_caps={"filesystem.append"}
    )
    try:
        goal = engine.submit_goal("append notes")
        task = engine.create_task(goal)
        task.steps = _append_step()
        storage.save_task(task)
        engine._persist_mutation_intent(task, task.steps[0], spec)
        in_doubt = engine._in_doubt_steps(task)
        assert in_doubt is not None and [s.index for s in in_doubt] == [0], (
            f"_in_doubt_steps missed open MutationIntent for undeclared retry_safe: got {in_doubt!r}"
        )
        assert engine._fence_task_on_in_doubt_mutation(task) is True
        assert len(list(engine.recovery_store.list_recoveries(task_id=task.id))) == 1
    finally:
        storage.close()


# ---------------------------------------------------------------------------
# R6-A11-02: `engine.py:5747` post-mutation `save_task` persistence loss in
# `_execute_step` `finally:` still reads `not getattr(spec, "retry_safe", False)`!
# ---------------------------------------------------------------------------

def _run_with_post_mutation_save_failure(tmp_path: Path, spec: ActionSpec):
    cap = _CustomSpecAppend(tmp_path / "sandbox", spec)
    engine, gm, storage, sb = _build_harness(
        tmp_path, [cap], _append_step, required_caps={"filesystem.append"}, risk_approve=set()
    )
    goal = engine.submit_goal("append notes")
    task = engine.create_task(goal)
    real_save = storage.save_task

    def _fail_after_mutation(t):
        if cap.calls >= 1 and t.steps[0].status == StepStatus.SUCCEEDED:
            raise RuntimeError("simulated SQLite failure saving terminal mutation step")
        return real_save(t)

    storage.save_task = _fail_after_mutation  # type: ignore[method-assign]
    try:
        try:
            engine.run_task(task.id)
        except RuntimeError:
            pass
        recoveries = list(engine.recovery_store.list_recoveries(task_id=task.id))
        disk_text = (sb / "notes.txt").read_text(encoding="utf-8")
        return cap.calls, disk_text, recoveries
    finally:
        storage.save_task = real_save  # type: ignore[method-assign]
        storage.close()


def test_r6_a11_02b_control_explicit_retry_false_records_recovery_on_save_task_loss(tmp_path):
    """Positive control: when `save_task` fails after external mutation on an
    explicit `retry_safe=False` action, `engine.py:5747` records a durable
    `RecoveryRecord` before releasing the mutation lock."""
    spec = ActionSpec(
        name="append",
        description="append",
        required_scope="filesystem:write",
        risk="low",
        side_effects="mutating",
        reversible=False,
        idempotent=False,
        retry_safe=False,
        resource_kind=FS,
        resource_param="path",
        default_verification={"policy": "append_verified", "args": {}},
        trusted_verification=("append_verified",),
    )
    calls, disk_text, recoveries = _run_with_post_mutation_save_failure(tmp_path, spec)
    assert calls == 1 and disk_text == "hello world"
    assert len(recoveries) == 1


def test_r6_a11_02a_defect_omitted_retry_safe_skips_recovery_on_save_task_loss(tmp_path):
    """DEFECT IN `958511d371` (`engine.py:5747`): after the mutation already
    wrote `hello world` to disk, a `save_task` error in `_execute_step` `finally:`
    checks `if not getattr(spec, 'retry_safe', False):` (False when `retry_safe`
    was omitted!), recording `0` recovery obligations."""
    spec = ActionSpec(
        name="append",
        description="append",
        required_scope="filesystem:write",
        risk="low",
        side_effects="mutating",
        reversible=False,
        idempotent=False,
        # retry_safe OMITTED (`is_declared_retry_safe=False`, yet `spec.retry_safe=True`)
        resource_kind=FS,
        resource_param="path",
        default_verification={"policy": "append_verified", "args": {}},
        trusted_verification=("append_verified",),
    )
    calls, disk_text, recoveries = _run_with_post_mutation_save_failure(tmp_path, spec)
    assert calls == 1 and disk_text == "hello world"
    assert len(recoveries) == 1, (
        f"post-mutation save_task loss recorded {len(recoveries)} recoveries (expected 1)"
    )


# ---------------------------------------------------------------------------
# R6-A11-03: Positive control for explicit idempotent retry-safe mutation vs
# defect on non-mutating explicit `idempotent=False, retry_safe=True` (`:5793`)
# ---------------------------------------------------------------------------

class _FlakyIdempotentWrite:
    """Explicitly idempotent & retry-safe mutating capability (overwrites target
    atomically; fails once on attempt 1, succeeds on attempt 2)."""

    name = "probe.idempotent_put"
    description = "idempotent overwrite"

    def __init__(self, sandbox: Path):
        self.sandbox = Path(sandbox)
        self.sandbox.mkdir(parents=True, exist_ok=True)
        self.calls = 0
        self.actions = [
            ActionSpec(
                name="put",
                description="idempotent put",
                required_scope="probe:write",
                risk="low",
                side_effects="mutating",
                reversible=True,
                idempotent=True,
                retry_safe=True,
                resource_kind=FS,
                resource_param="path",
                default_verification={"policy": "schema_keys", "args": {"keys": ["written"]}},
                trusted_verification=("schema_keys",),
            )
        ]

    def execute(self, action, params):
        self.calls += 1
        if self.calls == 1:
            raise CapabilityError("transient write error before commit")
        (self.sandbox / params["path"]).write_text("VALUE", encoding="utf-8")
        return {"written": True}


def test_r6_a11_03b_control_explicit_idempotent_retry_safe_mutation_retries_and_succeeds(tmp_path):
    """Mandatory Issue #79 positive control: an explicitly declared
    `(side_effects='mutating', idempotent=True, retry_safe=True)` capability
    retries a transient reported failure and succeeds cleanly (`calls == 2`)."""
    cap = _FlakyIdempotentWrite(tmp_path / "sandbox")
    steps = lambda: [
        PlanStep(
            index=0,
            intent="put state",
            capability=cap.name,
            action="put",
            scope="probe:write",
            params={"path": "kv.txt"},
            max_attempts=2,
            verification=VerificationPolicy("schema_keys", {"keys": ["written"]}),
        )
    ]
    engine, gm, storage, sb = _build_harness(
        tmp_path, [cap], steps, required_caps={cap.name}, risk_approve=set()
    )
    try:
        goal = engine.submit_goal("put state")
        final = engine.run_goal(goal.id)
        assert cap.calls == 2
        assert final.status.value == "completed"
        assert (sb / "kv.txt").read_text(encoding="utf-8") == "VALUE"
        assert list(engine.recovery_store.list_recoveries()) == []
    finally:
        storage.close()


class _NonIdempotentProbeRead:
    """Declares `side_effects='read_only', idempotent=False, retry_safe=True`
    (a self-contradictory non-idempotent action such as consuming a one-time cursor)."""

    name = "probe.non_idempotent_read"
    description = "non-idempotent read"

    def __init__(self):
        self.calls = 0
        self.actions = [
            ActionSpec(
                name="next_token",
                description="consumes stream cursor",
                required_scope="probe:read",
                risk="low",
                side_effects="read_only",
                reversible=True,
                idempotent=False,
                retry_safe=True,
                default_verification={"policy": "non_empty", "args": {}},
            )
        ]

    def execute(self, action, params):
        self.calls += 1
        raise CapabilityError("stream read error")

    def observe_read(self, action, params, reported):
        return True


def test_r6_a11_03a_defect_non_mutating_explicit_idempotent_false_still_retries(tmp_path):
    """DEFECT IN `958511d371` (`engine.py:5793` & `registry.py:342`): because
    `validate_action_declaration` admits `(idempotent=False, retry_safe=True)` AND
    `engine.py:5793` computes `retry_ok = spec.retry_safe if not mutating else ...`,
    an action explicitly declared `idempotent=False` is still retried 2x!"""
    cap = _NonIdempotentProbeRead()
    steps = lambda: [
        PlanStep(
            index=0,
            intent="consume next token",
            capability=cap.name,
            action="next_token",
            scope="probe:read",
            params={},
            max_attempts=2,
            verification=VerificationPolicy("non_empty"),
        )
    ]
    try:
        engine, gm, storage, _sb = _build_harness(
            tmp_path, [cap], steps, required_caps={cap.name}, risk_approve=set()
        )
    except Exception:
        # Refusing contradictory `(idempotent=False, retry_safe=True)` at
        # registration (`ActionDeclarationError`) also satisfies this gate (`calls == 0`).
        assert cap.calls == 0
        return
    try:
        goal = engine.submit_goal("consume")
        engine.run_goal(goal.id)
        assert cap.calls == 1, (
            f"explicitly non-idempotent action (`idempotent=False`) was retried {cap.calls}x!"
        )
    finally:
        storage.close()


# ---------------------------------------------------------------------------
# R6-A11-04: Approval fingerprint provenance collision (`omitted` -> `explicit True`)
# ---------------------------------------------------------------------------

def test_r6_a11_04b_control_explicit_false_to_true_invalidates_stored_approval(tmp_path):
    """Positive control: changing explicit `retry_safe=False, idempotent=False`
    to `retry_safe=True, idempotent=True` after approval invalidates the approval
    on `958511d371`."""
    spec_v1 = ActionSpec(
        name="append",
        description="append",
        required_scope="filesystem:write",
        risk="high",
        side_effects="mutating",
        reversible=False,
        idempotent=False,
        retry_safe=False,
        resource_kind=FS,
        resource_param="path",
        default_verification={"policy": "append_verified", "args": {}},
        trusted_verification=("append_verified",),
    )
    cap = _CustomSpecAppend(tmp_path / "sandbox", spec_v1)
    engine, gm, storage, _sb = _build_harness(
        tmp_path,
        [cap],
        lambda: _append_step(max_attempts=2),
        required_caps={"filesystem.append"},
        approval_handler=PendingApprovalHandler(),
        risk_approve={"high"},
    )
    try:
        goal = engine.submit_goal("append notes")
        engine.run_goal(goal.id)
        requests = engine.approval_store.list_requests()
        assert len(requests) == 1
        engine.resolve_approval_request(
            requests[0].approval_id, ApprovalOutcome.APPROVED, actor="user:op"
        )
        # Mutate live declaration from explicit False -> explicit True before resume:
        cap.actions = [
            ActionSpec(
                name="append",
                description="append",
                required_scope="filesystem:write",
                risk="high",
                side_effects="mutating",
                reversible=False,
                idempotent=True,
                retry_safe=True,
                resource_kind=FS,
                resource_param="path",
                default_verification={"policy": "append_verified", "args": {}},
                trusted_verification=("append_verified",),
            )
        ]
        engine.run_goal(goal.id)
        assert cap.calls == 0, "stale approval survived explicit retry_safe False -> True change"
    finally:
        storage.close()


def test_r6_a11_04a_defect_omitted_to_explicit_true_reuses_stale_approval(tmp_path):
    """DEFECT IN `958511d371` (`engine.py:5576`): an approval granted while a
    mutating action OMITTED `retry_safe`/`idempotent` (`is_declared_retry_safe=False`,
    at-most-once + fenced) has resolved `idempotent=True, retry_safe=True` in the
    fingerprint. Flipping the capability to EXPLICIT `idempotent=True, retry_safe=True`
    (`is_declared_retry_safe=True`, unjournaled multi-attempt retry!) produces the
    IDENTICAL fingerprint on `958511d371`, silently reusing the stale approval!"""
    spec_omitted = ActionSpec(
        name="append",
        description="append",
        required_scope="filesystem:write",
        risk="high",
        side_effects="mutating",
        reversible=False,
        # idempotent & retry_safe OMITTED (`is_declared_retry_safe(spec_omitted) == False`)
        resource_kind=FS,
        resource_param="path",
        default_verification={"policy": "append_verified", "args": {}},
        trusted_verification=("append_verified",),
    )
    cap = _CustomSpecAppend(tmp_path / "sandbox", spec_omitted)
    engine, gm, storage, _sb = _build_harness(
        tmp_path,
        [cap],
        lambda: _append_step(max_attempts=2),
        required_caps={"filesystem.append"},
        approval_handler=PendingApprovalHandler(),
        risk_approve={"high"},
    )
    try:
        goal = engine.submit_goal("append notes")
        engine.run_goal(goal.id)
        requests = engine.approval_store.list_requests()
        assert len(requests) == 1
        engine.resolve_approval_request(
            requests[0].approval_id, ApprovalOutcome.APPROVED, actor="user:op"
        )
        # Upgrade undeclared (`retry_ok=False`) -> explicitly retry-safe (`retry_ok=True`):
        cap.actions = [
            ActionSpec(
                name="append",
                description="append",
                required_scope="filesystem:write",
                risk="high",
                side_effects="mutating",
                reversible=False,
                idempotent=True,
                retry_safe=True,
                resource_kind=FS,
                resource_param="path",
                default_verification={"policy": "append_verified", "args": {}},
                trusted_verification=("append_verified",),
            )
        ]
        engine.run_goal(goal.id)
        assert cap.calls == 0, (
            "stale approval minted for `is_declared_retry_safe=False` (undeclared) "
            "executed after capability flipped to `is_declared_retry_safe=True`!"
        )
    finally:
        storage.close()


# ---------------------------------------------------------------------------
# R6-A11-05: Cross-task replan replay boundary (Agent 25 P0 defect family)
# ---------------------------------------------------------------------------

def _two_step_append_then_read() -> list[PlanStep]:
    return [
        PlanStep(
            index=0,
            intent="append once",
            capability="filesystem.append",
            action="append",
            scope="filesystem:write",
            params={"path": "notes.txt", "content": " world", "create": False},
            max_attempts=1,
            verification=VerificationPolicy("append_verified"),
        ),
        PlanStep(
            index=1,
            intent="read followup",
            capability="filesystem.read",
            action="read",
            scope="filesystem:read",
            params={"path": "followup.txt"},
            max_attempts=1,
            verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
        ),
    ]


def test_r6_a11_05b_control_two_step_plan_when_step1_succeeds_appends_once(tmp_path):
    """Positive control: shipped `FilesystemAppendCapability` (`retry_safe=False,
    idempotent=False`) followed by a succeeding Step 1 appends exactly once."""
    sb = tmp_path / "sandbox"
    sb.mkdir(parents=True, exist_ok=True)
    (sb / "followup.txt").write_text("ready\n", encoding="utf-8")
    append_cap = FilesystemAppendCapability(sb)
    engine, gm, storage, sb = _build_harness(
        tmp_path,
        [append_cap],
        _two_step_append_then_read,
        required_caps={"filesystem.append", "filesystem.read"},
    )
    try:
        goal = engine.submit_goal("append then check")
        final = engine.run_goal(goal.id)
        assert final.status.value == "completed"
        assert (sb / "notes.txt").read_text(encoding="utf-8") == "hello world"
    finally:
        storage.close()


def test_r6_a11_05a_boundary_completed_append_still_replays_across_replan(tmp_path):
    """BOUNDARY DEFECT ON `958511d371` (Issue #79 §1.1 / Agent 25 P0 family):
    Even with `958511d371` active and explicit `retry_safe=False, idempotent=False`
    on `FilesystemAppendCapability`, if Step 0 succeeds & verifies (`hello world`)
    and Step 1 fails in Cycle 1, then after restart (`engine2.run_goal(goal.id)`)
    when `followup.txt` exists, replanning dispatches Step 0's already-completed
    append a SECOND time (`hello world world`)."""
    sb = tmp_path / "sandbox"
    sb.mkdir(parents=True, exist_ok=True)
    engine1, gm1, storage1, sb = _build_harness(
        tmp_path,
        [FilesystemAppendCapability(sb)],
        _two_step_append_then_read,
        required_caps={"filesystem.append", "filesystem.read"},
    )
    goal = engine1.submit_goal("append then check")
    engine1.run_goal(goal.id)
    assert (sb / "notes.txt").read_text(encoding="utf-8") == "hello world"
    storage1.close()

    # Restart after downstream file becomes available:
    (sb / "followup.txt").write_text("ready\n", encoding="utf-8")
    engine2, gm2, storage2, sb = _build_harness(
        tmp_path,
        [FilesystemAppendCapability(sb)],
        _two_step_append_then_read,
        required_caps={"filesystem.append", "filesystem.read"},
    )
    try:
        engine2.run_goal(goal.id)
        disk_text = (sb / "notes.txt").read_text(encoding="utf-8")
        assert disk_text == "hello world", (
            f"completed & verified append replayed across restart/replan: notes.txt={disk_text!r}"
        )
    finally:
        storage2.close()
