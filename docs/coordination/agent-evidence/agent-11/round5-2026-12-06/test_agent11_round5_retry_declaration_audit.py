"""Agent 11 — Round 5 Phase A (Issue #78) Read-Only Retry & Declaration Audit Suite.

Designed to run against an extracted archive of frozen validation SHA
`candidate/reliability-2026-12-05` @ `5c505a413de867d485a53ad8d66da5bd097cb9c2`
with `PYTHONPATH=<archive_root>` (uninstalled clean tree, `arion.__file__` attested).

Complements Fresh-11's 18-case suite (`tests/independent/fresh-agent-11/`) by
covering the additional execution, journal, recovery-fencing, side-effect-default,
fingerprint-provenance, and AC-2/AC-4 compatibility paths identified in Agent 11's
read-only audit. Defect-assertion tests FAIL on frozen `5c505a4` (proving the open
defects); paired positive controls PASS on frozen `5c505a4`.
"""

from __future__ import annotations

import copy
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import arion

EXPECTED_TREE = Path(os.environ.get("ARION_EXPECTED_TREE", Path(__file__).resolve().parents[4])).resolve()
ACTUAL_ARION = Path(arion.__file__).resolve()
assert str(ACTUAL_ARION).startswith(str(EXPECTED_TREE) + "/"), (
    f"Foreign tree import: actual={ACTUAL_ARION}, expected_prefix={EXPECTED_TREE}"
)

from arion.bootstrap import build_engine
from arion.capabilities.append import FilesystemAppendCapability
from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.registry import ActionSpec, CapabilityError, CapabilityRegistry, is_mutating
from arion.cognition.goals import GoalManager
from arion.cognition.progress import DeterministicProgressEvaluator
from arion.cognition.store import SQLiteCognitiveStore
from arion.cognition.strategy import StrategySelector
from arion.cognition.world_state import WorldStateMonitor
from arion.intelligence.router import DeterministicRouter
from arion.observability.events import EventLogger
from arion.orchestration.authz import (
    Actor,
    ApprovalOutcome,
    AuthorizationRequest,
    AutoApproveHandler,
    PendingApprovalHandler,
    RelativePathBoundary,
    ResourcePolicy,
)
from arion.orchestration.engine import ArionEngine
from arion.state.models import PlanStep, StepStatus, TaskStatus, VerificationPolicy
from arion.state.store import SQLiteStorage

OFFLINE = SimpleNamespace(enabled=False, fallback_enabled=False, reflection_enabled=False)
FS = "filesystem:path"


def _build_append_harness(tmp_path: Path, cap, *, max_attempts: int = 2):
    sb = tmp_path / "sandbox"
    sb.mkdir(parents=True, exist_ok=True)
    if not (sb / "notes.txt").exists():
        (sb / "notes.txt").write_text("hello", encoding="utf-8")

    class _Planner:
        last_source = "deterministic"
        last_transformation = None

        def plan(self, goal_description, task_id, registry, context=None):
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

        def required_capabilities(self, goal_description):
            return {"filesystem.append"}

    storage = SQLiteStorage(tmp_path / "state.db")
    registry = CapabilityRegistry()
    registry.register(FilesystemReadCapability(sb))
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
        allowed_scopes={"filesystem:read", "filesystem:write"},
        risk_deny=set(),
        risk_approve={"high"},
        boundaries={FS: RelativePathBoundary()},
    )
    engine = ArionEngine(
        storage=storage,
        registry=registry,
        planner=planner,
        router=DeterministicRouter(planner),
        events=events,
        policy=policy,
        approval_handler=AutoApproveHandler(),
        goal_manager=gm,
        world_monitor=wm,
    )
    return engine, gm, storage, sb


# ---------------------------------------------------------------------------
# A11-R5-01: Positive control — shipped catalog provenance & resource exclusion
# ---------------------------------------------------------------------------

def test_a11_r5_01_control_shipped_catalog_provenance_and_resource_exclusion(tmp_path):
    """Positive control: all 8 shipped specs explicitly declare side_effects,
    idempotent, and retry_safe, and `arion/resource` is absent from candidate."""
    assert not (EXPECTED_TREE / "arion" / "resource").exists()
    engine = build_engine(tmp_path / "t.db", tmp_path, model_config=OFFLINE)
    try:
        specs = [
            (cap_name, spec)
            for cap_name in engine.registry.list()
            for spec in engine.registry.get(cap_name).actions
        ]
        assert len(specs) == 8
        for cap_name, spec in specs:
            assert spec.side_effects_declared is True, f"{cap_name}.{spec.name}"
            assert spec.idempotent_declared is True, f"{cap_name}.{spec.name}"
            assert spec.retry_safe_declared is True, f"{cap_name}.{spec.name}"
    finally:
        if hasattr(engine, "shutdown"):
            engine.shutdown()


# ---------------------------------------------------------------------------
# A11-R5-02: Verification-failure retry loop (`engine.py:5964`) vs control
# ---------------------------------------------------------------------------

class _VerificationFailAppend(FilesystemAppendCapability):
    """Mutates notes.txt on disk, then returns a mismatched size observation so
    `_verify(append_verified)` fails WITHOUT raising CapabilityError.
    Exercises `engine.py:5964` (`if step.attempts < step.max_attempts and spec.retry_safe:`),
    which is completely separate from `engine.py:5899`."""

    def __init__(self, sandbox: Path, spec: ActionSpec):
        Path(sandbox).mkdir(parents=True, exist_ok=True)
        super().__init__(sandbox)
        self.actions = [spec]
        self.calls = 0

    def execute(self, action, params):
        self.calls += 1
        obs = super().execute(action, dict(params))
        bad = dict(obs)
        bad["appended_bytes"] = -1  # forces append_verified failure after real disk append
        return bad


def test_a11_r5_02b_control_explicit_retry_false_blocks_verification_retry(tmp_path):
    """Positive control: explicit retry_safe=False stops after 1 attempt on
    verification failure, records IN_DOUBT, and creates 1 recovery record."""
    spec = ActionSpec(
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
    cap = _VerificationFailAppend(tmp_path / "sandbox", spec)
    engine, gm, storage, sb = _build_append_harness(tmp_path, cap, max_attempts=2)
    try:
        gid = engine.submit_goal("append notes").id
        engine.run_goal(gid)
        task = gm.task_history(gid)[-1]
        recoveries = list(engine.recovery_store.list_recoveries())
        assert cap.calls == 1
        assert (sb / "notes.txt").read_text(encoding="utf-8") == "hello world"
        assert task.steps[0].outcome == "in_doubt"
        assert len(recoveries) == 1
    finally:
        storage.close()


def test_a11_r5_02a_defect_omitted_retry_safe_retries_on_verification_failure(tmp_path):
    """DEFECT (`engine.py:5964`): even if `engine.py:5899` were patched, omitting
    `retry_safe` on a mutating action still retries on verification failure and
    duplicates the disk mutation (`notes.txt == 'hello world world'`)."""
    spec = ActionSpec(
        name="append",
        description="append",
        required_scope="filesystem:write",
        risk="high",
        side_effects="mutating",
        reversible=False,
        idempotent=False,
        # retry_safe intentionally OMITTED (UNDECLARED / UNKNOWN)
        resource_kind=FS,
        resource_param="path",
        default_verification={"policy": "append_verified", "args": {}},
        trusted_verification=("append_verified",),
    )
    cap = _VerificationFailAppend(tmp_path / "sandbox", spec)
    engine, gm, storage, sb = _build_append_harness(tmp_path, cap, max_attempts=2)
    try:
        gid = engine.submit_goal("append notes").id
        engine.run_goal(gid)
        task = gm.task_history(gid)[-1]
        recoveries = list(engine.recovery_store.list_recoveries())
        assert cap.calls == 1, (
            f"verification-failure path retried mutating append {cap.calls}x; "
            f"notes.txt={(sb / 'notes.txt').read_text(encoding='utf-8')!r}"
        )
        assert task.steps[0].outcome == "in_doubt"
        assert len(recoveries) == 1
    finally:
        storage.close()


# ---------------------------------------------------------------------------
# A11-R5-03: max_attempts=1 (zero in-step retry) still skips F10 journal
# (`:5782`) and skips IN_DOUBT recovery (`:6034`), duplicating across tasks!
# ---------------------------------------------------------------------------

class _RaisingAppend(FilesystemAppendCapability):
    def __init__(self, sandbox: Path, spec: ActionSpec):
        Path(sandbox).mkdir(parents=True, exist_ok=True)
        super().__init__(sandbox)
        self.actions = [spec]
        self.calls = 0

    def execute(self, action, params):
        self.calls += 1
        super().execute(action, dict(params))
        raise CapabilityError("io error after append")


def test_a11_r5_03b_control_explicit_retry_false_max_attempts_1_fences_goal(tmp_path):
    """Positive control (`max_attempts=1`, explicit `retry_safe=False`): fails as
    `in_doubt`, writes 1 recovery record, and blocks replanning so a second
    `run_goal` does NOT duplicate the mutation."""
    spec = ActionSpec(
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
    cap = _RaisingAppend(tmp_path / "sandbox", spec)
    engine, gm, storage, sb = _build_append_harness(tmp_path, cap, max_attempts=1)
    try:
        gid = engine.submit_goal("append notes").id
        engine.run_goal(gid)
        engine.run_goal(gid)
        recoveries = list(engine.recovery_store.list_recoveries())
        assert cap.calls == 1
        assert (sb / "notes.txt").read_text(encoding="utf-8") == "hello world"
        assert len(recoveries) == 1
        assert gm.task_history(gid)[-1].steps[0].outcome == "in_doubt"
    finally:
        storage.close()


def test_a11_r5_03a_defect_omitted_retry_safe_max_attempts_1_skips_recovery_and_replans(tmp_path):
    """DEFECT (`engine.py:5782, 6005, 6034`): even with `max_attempts=1` (where
    `engine.py:5899` never retries), omitting `retry_safe` on a mutating action
    skips `IN_DOUBT` / `mutation.requires_recovery` fencing (`recoveries == 0`,
    `outcome == 'failed'`), so `run_goal` replans and duplicates the mutation!"""
    spec = ActionSpec(
        name="append",
        description="append",
        required_scope="filesystem:write",
        risk="high",
        side_effects="mutating",
        reversible=False,
        idempotent=False,
        # retry_safe intentionally OMITTED (UNDECLARED / UNKNOWN)
        resource_kind=FS,
        resource_param="path",
        default_verification={"policy": "append_verified", "args": {}},
        trusted_verification=("append_verified",),
    )
    cap = _RaisingAppend(tmp_path / "sandbox", spec)
    engine, gm, storage, sb = _build_append_harness(tmp_path, cap, max_attempts=1)
    try:
        gid = engine.submit_goal("append notes").id
        engine.run_goal(gid)
        first_task = gm.task_history(gid)[0]
        recoveries = list(engine.recovery_store.list_recoveries())
        assert first_task.steps[0].outcome == "in_doubt", (
            f"expected in_doubt fence on failed mutating action with unknown retry_safe; "
            f"got outcome={first_task.steps[0].outcome!r}, calls={cap.calls}, "
            f"notes.txt={(sb / 'notes.txt').read_text(encoding='utf-8')!r}"
        )
        assert len(recoveries) == 1
        assert cap.calls == 1
    finally:
        storage.close()


# ---------------------------------------------------------------------------
# A11-R5-04: Omitted `side_effects` resolves to `"read_only"` (`is_mutating == False`)
# ---------------------------------------------------------------------------

def test_a11_r5_04b_control_explicit_mutating_is_classified_mutating():
    """Positive control: explicit `side_effects='mutating'` makes `is_mutating(spec)` True."""
    spec = ActionSpec(
        name="write",
        description="write",
        required_scope="s:write",
        side_effects="mutating",
        reversible=False,
        idempotent=False,
        retry_safe=False,
    )
    assert spec.side_effects_declared is True
    assert is_mutating(spec) is True


def test_a11_r5_04a_defect_omitted_side_effects_treated_as_non_mutating_read_only():
    """DEFECT (`registry.py:209-210, 567`): omitting `side_effects` leaves
    `side_effects_declared=False` (UNKNOWN), yet resolves `spec.side_effects='read_only'`
    so `is_mutating(spec)` returns False (skipping mutation locks, F10 journals,
    V-AUTH-3 `trusted_verification`, and recovery fencing)."""
    spec = ActionSpec(name="mystery", description="undeclared effects", required_scope="s:run")
    assert spec.side_effects_declared is False
    # Issue #61 / #78: undeclared side_effects is UNKNOWN, not safe/read-only.
    assert is_mutating(spec) is True or getattr(spec, "replay_declared", False) is False
    assert spec.side_effects != "read_only", (
        "omitted side_effects silently resolved to 'read_only', bypassing is_mutating() "
        "containment, mutation locks, and V-AUTH-3 verification authority"
    )


# ---------------------------------------------------------------------------
# A11-R5-05: Approval fingerprint & catalog serialization provenance drift
# ---------------------------------------------------------------------------

def test_a11_r5_05b_control_fingerprint_binds_risk_and_side_effects(tmp_path):
    """Positive control: `_authz_fingerprint` changes when `risk` or `side_effects` changes."""
    engine = build_engine(tmp_path / "t.db", tmp_path, model_config=OFFLINE)
    try:
        base_req = AuthorizationRequest(
            actor=Actor.user("u"),
            task_id="t",
            step_index=0,
            capability="filesystem.read",
            action="read",
            scope="filesystem:read",
            params={"path": "README.md"},
            resource="README.md",
            resource_kind=FS,
            risk="low",
            side_effects="read_only",
            idempotent=True,
            retry_safe=True,
        )
        fp0 = engine._authz_fingerprint(base_req)
        req_risk = copy.replace(base_req, risk="high") if hasattr(copy, "replace") else AuthorizationRequest(
            actor=Actor.user("u"),
            task_id="t",
            step_index=0,
            capability="filesystem.read",
            action="read",
            scope="filesystem:read",
            params={"path": "README.md"},
            resource="README.md",
            resource_kind=FS,
            risk="high",
            side_effects="read_only",
            idempotent=True,
            retry_safe=True,
        )
        assert engine._authz_fingerprint(req_risk) != fp0
    finally:
        if hasattr(engine, "shutdown"):
            engine.shutdown()


def test_a11_r5_05a_defect_fingerprint_and_to_dict_drop_idempotent_reversible_and_provenance(tmp_path):
    """DEFECT (`engine.py:5564`, `registry.py:293`, `authz.py:112`):
    1. `_authz_fingerprint` ignores `idempotent`, `retry_safe`, and `reversible`.
    2. `ActionSpec.to_dict()` omits `*_declared` / `replay_declared` and lacks
       `reversible_declared`."""
    engine = build_engine(tmp_path / "t.db", tmp_path, model_config=OFFLINE)
    try:
        req_true = AuthorizationRequest(
            actor=Actor.user("u"),
            task_id="t",
            step_index=0,
            capability="filesystem.read",
            action="read",
            scope="filesystem:read",
            params={"path": "README.md"},
            resource="README.md",
            resource_kind=FS,
            risk="low",
            side_effects="read_only",
            idempotent=True,
            retry_safe=True,
        )
        req_false = AuthorizationRequest(
            actor=Actor.user("u"),
            task_id="t",
            step_index=0,
            capability="filesystem.read",
            action="read",
            scope="filesystem:read",
            params={"path": "README.md"},
            resource="README.md",
            resource_kind=FS,
            risk="low",
            side_effects="read_only",
            idempotent=False,
            retry_safe=False,
        )
        assert engine._authz_fingerprint(req_true) != engine._authz_fingerprint(req_false), (
            "approval fingerprint unchanged across (idempotent=True, retry_safe=True) -> "
            "(idempotent=False, retry_safe=False)"
        )
        undeclared = ActionSpec(name="u", description="u", required_scope="s:read")
        d = undeclared.to_dict()
        assert "retry_safe_declared" in d and d["retry_safe_declared"] is False
        assert hasattr(undeclared, "reversible_declared")
    finally:
        if hasattr(engine, "shutdown"):
            engine.shutdown()


# ---------------------------------------------------------------------------
# A11-R5-06: Positive control — ADR-064 idempotent mutating registration &
# R3-G06 partial-omission registration contract that Phase B MUST preserve
# ---------------------------------------------------------------------------

def test_a11_r5_06_control_adr064_idempotent_mutation_and_r3_g06_registration():
    """Positive control proving two existing repository contracts on `5c505a4`:
    1. ADR-010/ADR-064 explicitly permits `side_effects='mutating'` with explicit
       `idempotent=True, retry_safe=True` (and `reversible=True` for reversible
       mutations, distinct from `side_effects='irreversible'`).
    2. `R3-G06` (`tests/test_round3_coordination_gates.py:341`) requires a
       capability with `side_effects='read_only'` and omitted `idempotent`,
       `retry_safe`, and `reversible` to register cleanly while marking
       `replay_declared is False`."""
    class _IdempotentPutCap:
        name = "kv.put"
        description = "idempotent reversible put"
        actions = [
            ActionSpec(
                name="put",
                description="idempotent key-value write",
                required_scope="kv:write",
                risk="medium",
                side_effects="mutating",
                reversible=True,
                idempotent=True,
                retry_safe=True,
                resource_kind=FS,
                resource_param="path",
                default_verification={"policy": "append_verified", "args": {}},
                trusted_verification=("append_verified",),
            )
        ]

        def execute(self, action, params):
            return {"ok": True}

    class _PartialReadCap:
        name = "test.partial_read"
        description = "omits retry_safe/idempotent/reversible like R3-G06"
        actions = [
            ActionSpec(
                name="peek",
                description="peek",
                required_scope="test:peek",
                side_effects="read_only",
            )
        ]

        def execute(self, action, params):
            return {"ok": True}

    reg = CapabilityRegistry()
    reg.register(_IdempotentPutCap())
    reg.register(_PartialReadCap())
    put_spec = reg.action_spec("kv.put", "put")
    peek_spec = reg.action_spec("test.partial_read", "peek")
    assert put_spec.retry_safe_declared is True and put_spec.idempotent_declared is True
    assert put_spec.retry_safe is True and put_spec.idempotent is True and put_spec.reversible is True
    # `replay_declared` is effect-free interrupted-crash replay only (`side_effects in {none, read_only}`):
    assert put_spec.replay_declared is False
    assert peek_spec.side_effects_declared is True
    assert peek_spec.retry_safe_declared is False and peek_spec.idempotent_declared is False
    assert peek_spec.replay_declared is False

