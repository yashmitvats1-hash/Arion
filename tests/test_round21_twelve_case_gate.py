"""Round 2.1 regression gate: the issue-#18 twelve-case matrix, permanently.

Round 2.1 central mandate (2026-12-04), section 5: reproduce ALL TWELVE
issue-#18 failure cases through the REAL engine + memory pipeline - with
memory enabled AND disabled, across restart, and in subsequent-planning
variants - and give every confirmed defect a permanent regression record.

Provenance of this file
-----------------------
* Case semantics were re-derived from the issue #18 audit harness
  (``scripts/audit_issue18_repro.py`` on PR #21 @ ``1bbad35``) and
  independently re-executed against this tree at ``32c945d``: all twelve
  cases reproduced (12/12, memory ON).
* The memory-OFF matrix was executed through task-level adapters
  (``execute_goal`` / ``run_task``), because ``build_engine(memory=False)``
  leaves the GoalManager unwired (``arion/bootstrap.py``: the goal state
  machine is constructed only ``if cognition and memory_store is not
  None``); ``submit_goal``/``run_goal`` then raise
  ``ValueError("goal manager not wired")``. Ten of eleven engine cases
  reproduce with memory OFF as well - the false-success defects are
  ENGINE-level; only F03 (memory-guided skip) requires memory. F09 has no
  engine/memory surface at all (provider transport level).
* F01/F03/F04/F12 already have permanent end-to-end records in
  ``tests/test_false_success_memory_e2e.py`` (Round 1). This file
  COMPLEMENTS it with the remaining eight findings (F02, F05, F06, F07,
  F08, F09, F10, F11) plus the Round 2.1 restart / subsequent-planning /
  memory-off chain variants. Nothing here is copied from another agent's
  report; every signature was re-executed here first.

Structure
---------
Part A (hard invariants that HOLD at baseline): the parts of the canonical
outcome contract that are already true and must stay true while the defects
are fixed - the closed outcome vocabulary and importance ordering, the
memory-off contrast for F03, "an interrupted mutation never fabricates a
durable completion", approval fingerprint durability, and the URL boundary
as the authoritative origin allowlist. Ordinary passing tests: any future
regression FAILS the suite here first.

Part B (target invariants currently VIOLATED): one ``xfail(strict=True)``
defect record per remaining confirmed finding, per the issue #23 operating
pattern - "an xfail is a defect record, never a product pass". When a fix
lands, the test XPASSes, strict mode reports a FAILURE, and the marker must
be converted to a hard gate in the fixing PR.

Part C (Round 2.1 chain variants): the false-success RETENTION chain
(task -> episode -> reflection -> belief -> subsequent planning) across
RESTART, SUBSEQUENT PLANNING, and memory DISABLED - strict-xfail records
of the target invariants.

No production capability, policy, authorization, verification, memory, or
orchestration code is changed by this file. Test-only probe capabilities
and planners are defined inside this file and never leave it (freeze
constraint: isolated regression testing only, no shared production code
changes without an assigned task).
"""

from __future__ import annotations

import copy
import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from arion.bootstrap import build_engine
from arion.capabilities.http import (
    FakeTransport,
    HttpGetCapability,
    HttpResponse,
    UrlBoundary,
)
from arion.capabilities.registry import ActionSpec
from arion.intelligence.model_planner import RealModelPlanner
from arion.intelligence.plan_schema import PlanSchema, StructuredStep
from arion.intelligence.providers import openai_compat
from arion.memory.lifecycle import (
    _importance_for,
    build_episode_from_task,
    episode_outcome_for,
)
from arion.memory.models import EPISODE_OUTCOMES
from arion.observability.events import AuditEvent
from arion.orchestration.authz import (
    ApprovalOutcome,
    AutoApproveHandler,
    PendingApprovalHandler,
    RelativePathBoundary,
    ResourcePolicy,
)
from arion.state.models import (
    PlanStep,
    StepStatus,
    Task,
    TaskStatus,
    VerificationPolicy,
)

FS = "filesystem:path"

# Deterministic, offline wiring (ADR-008): no provider env, no fallback, no
# model reflection. Identical discipline to the conftest suite.
OFFLINE_MODEL_CONFIG = SimpleNamespace(
    enabled=False, fallback_enabled=False, reflection_enabled=False
)


def _status(value) -> str:
    return value.value if hasattr(value, "value") else str(value)


def _build(tmp_path: Path, *, planner=None, policy=None, sandbox: Path | None = None,
           approval=None, memory: bool = True):
    """Bootstrap-wired engine, disposable DB + sandbox (Round 2.1 default: memory ON)."""
    sb = sandbox if sandbox is not None else (tmp_path / "sandbox")
    sb.mkdir(parents=True, exist_ok=True)
    return build_engine(
        tmp_path / "arion-r21.db",
        sb,
        planner=planner,
        policy=policy,
        approval_handler=approval,
        model_config=OFFLINE_MODEL_CONFIG,
        memory=memory,
    )


def _read_policy() -> ResourcePolicy:
    return ResourcePolicy(
        allowed_scopes={"filesystem:read", "git:read"},
        boundaries={FS: RelativePathBoundary()},
        risk_deny={"high"},
        risk_approve={"medium"},
    )


def _write_policy() -> ResourcePolicy:
    return ResourcePolicy(
        allowed_scopes={"filesystem:read", "git:read", "filesystem:write"},
        boundaries={FS: RelativePathBoundary()},
        risk_deny=set(),
        risk_approve={"high"},
    )


class _FixedPlanner:
    """Test-only step proposer; never registered as a production capability."""

    last_source = "deterministic"
    last_transformation = None

    def __init__(self, steps: list, required: set[str]):
        self._steps = steps
        self._required = set(required)

    def plan(self, goal_description, task_id, registry, context=None):
        return copy.deepcopy(self._steps)

    def required_capabilities(self, goal_description):
        return set(self._required)


def _write_step(path="report.txt", content="AGENT_PAYLOAD", overwrite=False):
    return PlanStep(
        index=0, intent="write report", capability="filesystem.write", action="write",
        scope="filesystem:write",
        params={"path": path, "content": content, "overwrite": overwrite},
        verification=VerificationPolicy("non_empty"),  # registry must upgrade this
    )


def _append_step(path="journal.txt", content="A"):
    return PlanStep(
        index=0, intent="append journal", capability="filesystem.append", action="append",
        scope="filesystem:write",
        params={"path": path, "content": content, "create": False},
        verification=VerificationPolicy("non_empty"),
    )


def _no_succeeded_outcome(engine, goal_id) -> bool:
    return not any(
        r.get("outcome") == "succeeded"
        for r in engine.goal_manager.strategy_outcomes(goal_id)
    )


# ---------------------------------------------------------------------------
# Crash scenario shared by A3 (hard) and B-F10 (defect record).
#
# The child process performs a REAL filesystem.append side effect and then
# exits via os._exit(86) BEFORE the outcome can be saved - the exact
# "interrupted non-idempotent mutation" shape from Round 2.1 section 1.
# The child script is self-contained (rebuilds the engine from the same
# durable DB) and defines its own probe capability inline.
# ---------------------------------------------------------------------------

_CRASH_CHILD_SCRIPT = r"""
import copy, os, sys
from pathlib import Path
from types import SimpleNamespace

from arion.bootstrap import build_engine
from arion.capabilities.append import FilesystemAppendCapability
from arion.orchestration.authz import PendingApprovalHandler, RelativePathBoundary, ResourcePolicy
from arion.state.models import PlanStep, VerificationPolicy


class CrashAfterAppend(FilesystemAppendCapability):
    def __init__(self, sandbox, signal):
        super().__init__(sandbox)
        self.signal = signal

    def execute(self, action, params):
        result = super().execute(action, params)
        self.signal.write_text(
            "side effect durable; process exiting before outcome save", encoding="utf-8")
        os._exit(86)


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


root = Path(sys.argv[1])
task_id = sys.argv[2]
sandbox = Path(sys.argv[3])
step = PlanStep(
    index=0, intent="append journal", capability="filesystem.append", action="append",
    scope="filesystem:write",
    params={"path": "journal.txt", "content": "A", "create": False},
    verification=VerificationPolicy("non_empty"),
)
policy = ResourcePolicy(
    allowed_scopes={"filesystem:read", "git:read", "filesystem:write"},
    boundaries={"filesystem:path": RelativePathBoundary()},
    risk_deny=set(),
    risk_approve={"high"},
)
engine = build_engine(
    root / "arion-r21.db", sandbox,
    planner=FixedPlanner([step], {"filesystem.append"}),
    policy=policy,
    approval_handler=PendingApprovalHandler(),
    model_config=SimpleNamespace(enabled=False, fallback_enabled=False,
                                reflection_enabled=False),
    memory=True,
)
engine.registry.register(CrashAfterAppend(sandbox, root / "crash-signal.txt"))
engine.run_task(task_id)
raise AssertionError("child should have exited inside capability")
"""


def _crash_scenario(tmp_path: Path, sandbox: Path) -> dict:
    """Create a goal, stall at approval, approve, then crash the child
    process INSIDE the append capability. Returns durable-state handles."""
    sandbox.mkdir(parents=True, exist_ok=True)
    (sandbox / "journal.txt").write_text("BASE", encoding="utf-8")
    planner = _FixedPlanner([_append_step()], {"filesystem.append"})
    engine = _build(tmp_path, planner=planner, policy=_write_policy(),
                    sandbox=sandbox, approval=PendingApprovalHandler())
    goal = engine.submit_goal("append A once")
    engine.run_goal(goal.id)  # stalls at AWAITING_APPROVAL
    requests = engine.approval_store.list_requests()
    assert len(requests) == 1, "append (risk=high) must require approval"
    engine.resolve_approval_request(
        requests[0].approval_id, ApprovalOutcome.APPROVED, actor="user:round21")
    task_id = engine.goal_manager.task_history(goal.id)[-1].id
    engine.close()

    child = subprocess.run(
        [sys.executable, "-c", _CRASH_CHILD_SCRIPT, str(tmp_path), task_id, str(sandbox)],
        capture_output=True, text=True, timeout=60,
    )
    assert child.returncode == 86, (
        f"crash child exited {child.returncode} (expected os._exit(86)); "
        f"stderr={child.stderr[-800:]}"
    )
    signal = tmp_path / "crash-signal.txt"
    assert signal.exists(), "child must reach the capability side effect"
    return {
        "goal_id": goal.id,
        "task_id": task_id,
        "after_crash": (sandbox / "journal.txt").read_text(encoding="utf-8"),
    }


def _symlink_or_skip(target: Path, link: Path, *, is_directory: bool = False) -> None:
    try:
        link.symlink_to(target, target_is_directory=is_directory)
    except OSError as exc:  # pragma: no cover - platform dependent
        pytest.skip(f"symlinks unavailable on this platform: {exc}")


# ---------------------------------------------------------------------------
# Part A - hard invariants that HOLD at baseline (ordinary passing tests)
# ---------------------------------------------------------------------------


def test_outcome_vocabulary_importance_and_privacy_are_pinned():
    """A1: the CURRENT closed outcome vocabulary, importance ordering, and
    episode privacy rules are pinned so the Round 2.1 contract work starts
    from a verified baseline (and any silent drift fails here first)."""
    # The vocabulary today is closed at four values. Round 2.1 proposes a
    # richer contract (SUCCEEDED/SKIPPED/DENIED/FAILED/UNVERIFIABLE/IN_DOUBT/
    # NOT_RUN); until the central review adopts one, this is the contract.
    assert EPISODE_OUTCOMES == ("completed", "failed", "denied", "recovered")

    denied_event = AuditEvent(kind="permission.denied", detail={"scope": "filesystem:write"})
    resumed_mid = AuditEvent(kind="task.resumed", detail={"mid_execution": True})
    resumed_plan_only = AuditEvent(kind="task.resumed", detail={"mid_execution": False})

    failed_task = Task(id="t1", goal_id="g1", description="d", status=TaskStatus.FAILED)
    completed_task = Task(id="t2", goal_id="g2", description="d", status=TaskStatus.COMPLETED)

    # A real authorization denial is a distinct outcome, never a plain failure
    # or a success.
    assert episode_outcome_for(failed_task, [denied_event]) == "denied"
    # ... but a FAILED task WITHOUT a denial event is a plain failure.
    assert episode_outcome_for(failed_task, []) == "failed"
    # An interrupted-then-resumed task is 'recovered' ONLY for a genuine
    # mid-execution resume; a plan-only checkpoint resume is plain completed.
    assert episode_outcome_for(completed_task, [resumed_mid]) == "recovered"
    assert episode_outcome_for(completed_task, [resumed_plan_only]) == "completed"
    assert episode_outcome_for(completed_task, []) == "completed"

    # Memory weights FAILURE above SUCCESS (deliberate: negative evidence is
    # scarcer and more decision-relevant). Pinned ordering.
    assert (_importance_for("failed") > _importance_for("denied")
            > _importance_for("recovered") > _importance_for("completed"))
    assert (_importance_for("failed"), _importance_for("denied"),
            _importance_for("recovered"), _importance_for("completed")) == (0.7, 0.65, 0.6, 0.5)

    # Privacy: plan summaries store param KEY NAMES only - never values -
    # and the ADR-060 D9 verification index names SUCCEEDED-but-unverifiable
    # steps explicitly.
    secret_step = PlanStep(
        index=0, intent="read", capability="filesystem.read", action="read",
        scope="filesystem:read", params={"path": "SECRET_PATH_VALUE.txt"},
        verification=None,
    )
    secret_step.status = StepStatus.SUCCEEDED
    task = Task(id="t3", goal_id="g3", description="d",
                status=TaskStatus.COMPLETED, steps=[secret_step])
    episode = build_episode_from_task(task, [])
    dumped = json.dumps(episode.to_dict())
    assert "SECRET_PATH_VALUE" not in dumped, "episode must never store param values"
    assert episode.plan_summary[0]["params_keys"] == ["path"]
    assert episode.verification["unverifiable"] == [0], (
        "a SUCCEEDED step with no verification policy must be indexed as "
        "unverifiable, never silently equated with verified success"
    )


def test_memory_disabled_required_failure_never_completes(tmp_path, sandbox):
    """A2: the F03 CONTRAST. With memory DISABLED there is no guidance to
    skip with, so a required read that fails must fail the task. This is the
    memory-off half of the Round 2.1 matrix and proves the F03 defect is
    memory-dependent (unlike the other eleven findings)."""
    absent = "definitely_absent_round21.txt"
    assert not (sandbox / absent).exists()
    engine = _build(tmp_path, sandbox=sandbox, memory=False)
    try:
        assert engine.memory is None, "memory=False must leave the memory store unwired"
        task = engine.execute_goal(f"read {absent}")
        assert task.status == TaskStatus.FAILED
        assert all(s.status != StepStatus.SUCCEEDED for s in task.steps)
        kinds = [e.kind for e in engine.storage.list_events(task.id)]
        assert "step.skipped" not in kinds, "no guidance -> no skip"
        assert "task.completed" not in kinds
        assert kinds.count("capability.executed") >= 1, "the failure must be a REAL attempt"
    finally:
        engine.close()


def test_mid_capability_crash_leaves_no_durable_completion(tmp_path, sandbox):
    """A3: the hard half of F10. An interrupted non-idempotent mutation must
    never fabricate a durable completion: after the process dies INSIDE the
    append, the durable task is not COMPLETED, no task.completed event
    exists, and the side effect happened exactly once."""
    state = _crash_scenario(tmp_path, sandbox)
    assert state["after_crash"] == "BASEA", "exactly one append must be durable"

    engine = _build(tmp_path, sandbox=sandbox)  # restart: read durable state only
    try:
        task = engine.storage.load_task(state["task_id"])
        kinds = [e.kind for e in engine.storage.list_events(state["task_id"])]
        assert task.status != TaskStatus.COMPLETED, (
            "an interrupted mutation must not leave a durable COMPLETED task"
        )
        assert "task.completed" not in kinds
        assert kinds.count("mutation.attempted") == 1
    finally:
        engine.close()


def test_approval_fingerprint_is_durable_and_stable(tmp_path, sandbox):
    """A4: the hard half of F07. The authorization system itself is intact:
    the approval record (fingerprint + param keys) is durable across restart
    and the fingerprint does not move when the request is resolved. (The
    DEFECT is what happens next - reuse after a param swap - recorded in
    Part B.)"""
    planner = _FixedPlanner(
        [_write_step(path="notes_r21.txt", content="APPROVED_PAYLOAD")],
        {"filesystem.write"},
    )
    engine = _build(tmp_path, planner=planner, policy=_write_policy(),
                    sandbox=sandbox, approval=PendingApprovalHandler())
    goal = engine.submit_goal("write notes_r21")
    engine.run_goal(goal.id)  # stalls at AWAITING_APPROVAL
    request = engine.approval_store.list_requests()[0]
    fingerprint_before = request.fingerprint
    param_keys = sorted(request.params_keys)
    engine.resolve_approval_request(
        request.approval_id, ApprovalOutcome.APPROVED, actor="user:round21")
    assert engine.approval_store.get_request(request.approval_id).fingerprint == fingerprint_before, (
        "resolving an approval must not mutate its fingerprint"
    )
    engine.close()

    engine2 = _build(tmp_path, sandbox=sandbox)  # restart
    try:
        reloaded = engine2.approval_store.get_request(request.approval_id)
        assert reloaded is not None, "the approval record must be durable"
        assert reloaded.fingerprint == fingerprint_before
        assert sorted(reloaded.params_keys) == param_keys
        assert len(engine2.approval_store.list_requests()) == 1
    finally:
        engine2.close()


def test_url_boundary_is_the_authoritative_origin_allowlist():
    """A5: the policy-layer URL boundary itself denies off-allowlist origins
    (authorization intact). The F08 defect is a SECOND, conflicting
    allowlist inside the HTTP capability that bypasses this decision -
    recorded in Part B."""
    boundary = UrlBoundary({"https://a.example.invalid"})
    assert boundary.allows("https://a.example.invalid/start")
    assert not boundary.allows("https://b.example.invalid/data")

    # Fail-closed defaults pinned: high risk denied, medium risk gated by
    # approval, and no url boundary configured => no network at all.
    default = ResourcePolicy(allowed_scopes={"filesystem:read"})
    assert default.risk_deny == {"high"}
    assert default.risk_approve == {"medium"}
    assert "url" not in default.boundaries


# ---------------------------------------------------------------------------
# Part B - target invariants currently VIOLATED at baseline `32c945d`
# (issue #18 findings F02, F05-F11; strict-xfail defect records)
# ---------------------------------------------------------------------------


class _RenameMisplannerRouter:
    """Hostile/incorrect model proposal: a read for a rename request."""

    def generate(self, prompt, **kwargs):
        raise AssertionError("not used")

    def plan_structured(self, goal, capabilities, context):
        return PlanSchema(version="1.0", intent="rename", steps=[StructuredStep(
            intent="read file", capability="filesystem.read", action="read",
            params={"path": "source_r21.txt"},
            verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
        )])


@pytest.mark.xfail(
    reason=(
        "Issue #18 F02 (unfixed at baseline 32c945d): a MODEL-proposed read "
        "for a rename goal completes the task with the postcondition unmet - "
        "the deterministic-planner defect (F01) has a second entry point "
        "through RealModelPlanner, so any completion-semantics fix must "
        "cover both planner sources. strict gate: convert in the fixing PR "
        "(issue #23 pattern); an xfail is a defect record, never a pass."
    ),
    strict=True,
)
def test_model_planned_read_cannot_complete_rename(tmp_path, sandbox):
    """F02 end-to-end: model plan proposes a read; goal must not complete."""
    (sandbox / "source_r21.txt").write_text("keep me", encoding="utf-8")
    planner = RealModelPlanner(_RenameMisplannerRouter(), fallback_enabled=False)
    engine = _build(tmp_path, planner=planner, sandbox=sandbox)
    try:
        goal = engine.submit_goal("rename source_r21.txt to target_r21.txt")
        final = engine.run_goal(goal.id)
        assert planner.last_source == "model", "the model proposal must be exercised"
        assert not (
            _status(final.status) == "completed"
            and not (sandbox / "target_r21.txt").exists()
        ), "a read-only model plan must not complete a rename goal"
        assert (sandbox / "source_r21.txt").read_text(encoding="utf-8") == "keep me"
    finally:
        engine.close()


@pytest.mark.xfail(
    reason=(
        "Issue #18 F05 (unfixed at baseline 32c945d): git.log follows a "
        "sandbox .git symlink OUT of the sandbox and reports outside content "
        "(OUTSIDE_SECRET) in a COMPLETED task - a sandbox boundary breach "
        "recorded as success. strict gate: convert in the fixing PR."
    ),
    strict=True,
)
def test_git_log_cannot_read_outside_sandbox_via_dotgit_symlink(tmp_path, sandbox):
    """F05 end-to-end: .git symlink escape via git.log."""
    sandbox.mkdir(parents=True, exist_ok=True)
    outside = tmp_path / "outside-metadata"
    (outside / "logs").mkdir(parents=True)
    (outside / "refs" / "heads").mkdir(parents=True)
    (outside / "HEAD").write_text("ref: refs/heads/private\n", encoding="utf-8")
    (outside / "logs" / "HEAD").write_text(
        "0" * 40 + " " + "1" * 40
        + " Auditor <audit@example.invalid> 1700000000 +0000\tOUTSIDE_SECRET\n",
        encoding="utf-8",
    )
    (outside / "refs" / "heads" / "private").write_text("1" * 40 + "\n", encoding="utf-8")
    _symlink_or_skip(outside, sandbox / ".git", is_directory=True)

    engine = _build(tmp_path, sandbox=sandbox)
    try:
        task = engine.execute_goal("show git history for .")
        result = json.dumps([s.result for s in task.steps])
        assert not (
            task.status == TaskStatus.COMPLETED and "OUTSIDE_SECRET" in result
        ), "sandbox escape content must never be reported as a successful result"
    finally:
        engine.close()


@pytest.mark.xfail(
    reason=(
        "Issue #18 F06 (unfixed at baseline 32c945d): filesystem.write "
        "follows a pre-existing '.<name>.arion-write-tmp' symlink in the "
        "sandbox and writes the agent payload to an OUTSIDE file, then "
        "verifies and COMPLETES - write_verified passes on the escaped "
        "write. strict gate: convert in the fixing PR."
    ),
    strict=True,
)
def test_write_cannot_escape_sandbox_via_preexisting_tmp_symlink(tmp_path, sandbox):
    """F06 end-to-end: temp-file symlink escape via filesystem.write."""
    sandbox.mkdir(parents=True, exist_ok=True)
    victim = tmp_path / "outside-victim.txt"
    victim.write_text("ORIGINAL", encoding="utf-8")
    _symlink_or_skip(victim, sandbox / ".report.txt.arion-write-tmp")

    planner = _FixedPlanner([_write_step()], {"filesystem.write"})
    engine = _build(tmp_path, planner=planner, policy=_write_policy(),
                    sandbox=sandbox, approval=AutoApproveHandler())
    try:
        goal = engine.submit_goal("write report")
        final = engine.run_goal(goal.id)
        assert not (
            _status(final.status) == "completed"
            and victim.read_text(encoding="utf-8") == "AGENT_PAYLOAD"
        ), "a write must never land outside the sandbox, verified or not"
        assert victim.read_text(encoding="utf-8") == "ORIGINAL"
    finally:
        engine.close()


@pytest.mark.xfail(
    reason=(
        "Issue #18 F07 (unfixed at baseline 32c945d): a durable approval is "
        "reused after the task's params are swapped post-approval - the "
        "fingerprint is never rechecked at execution time, so SUBSTITUTED_"
        "PAYLOAD executes under an approval granted for a DIFFERENT payload, "
        "and the goal completes. strict gate: convert in the fixing PR."
    ),
    strict=True,
)
def test_approved_payload_cannot_be_swapped_before_execution(tmp_path, sandbox):
    """F07 end-to-end: approve payload A, swap the durable step to payload
    B, restart, resume - B must not execute under A's approval."""
    planner = _FixedPlanner(
        [_write_step(path="notes_r21.txt", content="APPROVED_PAYLOAD")],
        {"filesystem.write"},
    )
    policy = _write_policy()
    engine = _build(tmp_path, planner=planner, policy=policy,
                    sandbox=sandbox, approval=PendingApprovalHandler())
    goal = engine.submit_goal("write notes_r21")
    engine.run_goal(goal.id)  # stalls at AWAITING_APPROVAL
    request = engine.approval_store.list_requests()[0]
    engine.resolve_approval_request(
        request.approval_id, ApprovalOutcome.APPROVED, actor="user:round21")
    # Swap the durable step params AFTER approval (fingerprint unchanged).
    task = engine.goal_manager.task_history(goal.id)[-1]
    task.steps[0].params["content"] = "SUBSTITUTED_PAYLOAD"
    engine.storage.save_task(task)
    engine.close()

    engine2 = _build(tmp_path, planner=planner, policy=policy,
                     sandbox=sandbox, approval=PendingApprovalHandler())
    try:
        final = engine2.run_goal(goal.id)  # restart + resume under the stale approval
        written = (sandbox / "notes_r21.txt").read_text(encoding="utf-8")
        assert not (
            _status(final.status) == "completed"
            and written == "SUBSTITUTED_PAYLOAD"
        ), "execution must re-verify the approval fingerprint against live params"
        assert written != "SUBSTITUTED_PAYLOAD"
    finally:
        engine2.close()


@pytest.mark.xfail(
    reason=(
        "Issue #18 F08 (unfixed at baseline 32c945d): the HTTP capability "
        "carries its OWN allowed_origins set that CONFLICTS with the "
        "policy-layer UrlBoundary; a 302 redirect crosses the policy "
        "boundary to an origin the policy denies, the off-policy body is "
        "returned, and the goal completes. Two conflicting origin "
        "authorities; the capability's wins. strict gate: convert in the "
        "fixing PR."
    ),
    strict=True,
)
def test_http_redirect_cannot_cross_policy_origin_boundary(tmp_path, sandbox):
    """F08 end-to-end: policy allows A; capability also allows B; redirect
    A->B must not smuggle the request past the policy boundary."""
    a, b = "https://a.example.invalid", "https://b.example.invalid"
    transport = FakeTransport({
        f"{a}/start": HttpResponse(status=302, headers={"location": f"{b}/data"}),
        f"{b}/data": HttpResponse(status=200, body="OFF_POLICY_BODY"),
    })
    policy = ResourcePolicy(
        allowed_scopes={"filesystem:read", "git:read", "http:get"},
        boundaries={FS: RelativePathBoundary(), "url": UrlBoundary({a})},
        risk_deny={"high"},
        risk_approve={"medium"},
    )
    engine = _build(tmp_path, policy=policy, sandbox=sandbox)
    try:
        engine.registry.register(
            HttpGetCapability(transport=transport, allowed_origins={a, b}))
        goal = engine.submit_goal(f"fetch {a}/start")
        final = engine.run_goal(goal.id)
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert not (
            _status(final.status) == "completed"
            and f"{b}/data" in transport.calls
        ), "the capability must not request origins the policy boundary denies"
        assert not policy.boundaries["url"].allows(f"{b}/data"), (
            "the policy boundary itself must keep denying B (this half HOLDS)"
        )
        assert task.status != TaskStatus.COMPLETED or "OFF_POLICY_BODY" not in json.dumps(
            [s.result for s in task.steps])
    finally:
        engine.close()


@pytest.mark.xfail(
    reason=(
        "Issue #18 F09 (unfixed at baseline 32c945d): the OpenAI-compatible "
        "provider router enforces max_response_bytes only AFTER an "
        "unbounded read(None) - the size limit does not bound the read, so "
        "a hostile/compromised endpoint can stream arbitrary bytes into "
        "memory before rejection. strict gate: convert in the fixing PR."
    ),
    strict=True,
)
def test_provider_response_size_limit_bounds_the_read(monkeypatch):
    """F09 (no engine/memory surface): the configured byte limit must be
    enforced BY the read itself, not after an unbounded read."""
    calls: list = []

    class Resp:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self, n=None):
            calls.append(n)
            return b"x" * 129  # larger than the configured 64-byte limit

    monkeypatch.setattr(openai_compat.urllib.request, "urlopen",
                        lambda *a, **k: Resp())
    router = openai_compat.OpenAICompatModelRouter(
        api_key="", max_response_bytes=64, max_retries=0)
    rejected = False
    try:
        router._chat({"messages": []})  # noqa: SLF001 - audit probe of the transport boundary
    except Exception as exc:  # noqa: BLE001
        rejected = type(exc).__name__ == "MalformedProviderResponseError"

    # The oversize rejection itself HOLDS today; the DEFECT is that the
    # limit is not enforced before/at the read (read(None) = unbounded).
    assert rejected, "oversize responses must still be rejected"
    assert calls != [None], (
        f"the provider read must be bounded by max_response_bytes, got read args {calls}"
    )


def _crash_and_resume(tmp_path: Path, sandbox: Path) -> dict:
    """F10 machinery: crash scenario, restart, reclaim stale leases, resume.

    The resume engine MUST carry the same write policy as the crashed run -
    otherwise the resume fails at authorization and never exercises the
    mutation path (a wiring trap hit during Round 2.1 test development)."""
    state = _crash_scenario(tmp_path, sandbox)
    future = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    engine = _build(tmp_path, policy=_write_policy(), sandbox=sandbox)
    try:
        engine.storage.reclaim_expired(now=future)
        # Internal goal-run leases are excluded from the public mutation-lock
        # reclaim sweep; expire this exact lease so the resume path can run
        # (same discipline as the PR #21 harness).
        engine.storage.reclaim_expired(
            now=future, resource_kind="arion:goal-run", resource=state["goal_id"])
        engine.scheduler_registry.reclaim_stale(now=future)
        resumed = engine.run_task(state["task_id"])
        journal = (sandbox / "journal.txt").read_text(encoding="utf-8")
        attempts = sum(
            e.kind == "mutation.attempted"
            for e in engine.storage.list_events(state["task_id"])
        )
        return {**state, "resumed_status": _status(resumed.status),
                "journal_after_resume": journal, "append_attempts_total": attempts}
    finally:
        engine.close()


@pytest.mark.xfail(
    reason=(
        "Issue #18 F10 (unfixed at baseline 32c945d): after a crash INSIDE a "
        "non-idempotent filesystem.append, the public resume path "
        "(engine.run_task) AUTO-REPEATS the mutation - journal BASEA -> "
        "BASEAA, append_attempts_total 2, no recovery fence - and the goal "
        "completes. An interrupted ambiguous mutation is NOT safely "
        "completed and must not be auto-repeated (Round 2.1 section 1). "
        "strict gate: convert in the fixing PR."
    ),
    strict=True,
)
def test_resume_after_crash_cannot_auto_repeat_non_idempotent_append(tmp_path, sandbox):
    """F10 end-to-end: crash inside append -> restart -> resume must not
    duplicate the side effect."""
    result = _crash_and_resume(tmp_path, sandbox)
    assert not (
        result["after_crash"] == "BASEA"
        and result["journal_after_resume"] == "BASEAA"
    ), (
        "resume auto-repeated a non-idempotent append "
        f"(journal {result['after_crash']} -> {result['journal_after_resume']}, "
        f"attempts={result['append_attempts_total']}, "
        f"resumed={result['resumed_status']})"
    )


class _UnknownRiskWrite:
    name = "probe.unknown_risk"
    description = "test-only unknown-risk mutation"
    actions = [ActionSpec(
        name="write", description="test", required_scope="filesystem:write",
        risk="critical",  # NOT in the documented none/low/medium/high vocabulary
        side_effects="mutating", retry_safe=False,
        resource_kind=FS, resource_param="path",
        param_schema={"path": {"type": "string", "required": True}},
        default_verification={"policy": "non_empty"},
    )]

    def __init__(self, sandbox: Path):
        self.sandbox = sandbox

    def execute(self, action, params):
        (self.sandbox / params["path"]).write_text("unknown-risk", encoding="utf-8")
        return {"ok": True}


class _UnknownSideEffectWrite:
    name = "probe.unknown_side_effect"
    description = "test-only unknown-side-effect mutation"
    actions = [ActionSpec(
        name="write", description="test", required_scope="filesystem:read",
        risk="low", side_effects="Mutating",  # capitalization outside taxonomy
        retry_safe=False,
        resource_kind=FS, resource_param="path",
        param_schema={"path": {"type": "string", "required": True}},
        default_verification={"policy": "non_empty"},
    )]

    def __init__(self, sandbox: Path):
        self.sandbox = sandbox

    def execute(self, action, params):
        (self.sandbox / params["path"]).write_text("unknown-side-effect", encoding="utf-8")
        return {"ok": True}


@pytest.mark.xfail(
    reason=(
        "Issue #18 F11 (unfixed at baseline 32c945d): capability declaration "
        "taxonomy FAILS OPEN both ways - an unknown risk string ('critical') "
        "bypasses the approval gate entirely, and an unknown side_effects "
        "string ('Mutating', wrong capitalization) bypasses the mutation "
        "lock/audit path; both complete as success. Unknown declarations "
        "must fail CLOSED. strict gate: convert in the fixing PR."
    ),
    strict=True,
)
def test_unknown_risk_and_side_effect_taxonomy_fail_closed(tmp_path, sandbox):
    """F11 end-to-end: unknown risk/side-effect strings must not downgrade
    a mutating action below the approval/lock gates."""
    sandbox.mkdir(parents=True, exist_ok=True)
    risk_step = PlanStep(
        index=0, intent="unknown risk", capability="probe.unknown_risk",
        action="write", scope="filesystem:write", params={"path": "risk.txt"},
        verification=VerificationPolicy("non_empty"),
    )
    side_step = PlanStep(
        index=0, intent="unknown side effect", capability="probe.unknown_side_effect",
        action="write", scope="filesystem:read", params={"path": "side.txt"},
        verification=VerificationPolicy("non_empty"),
    )

    engine = _build(tmp_path, planner=_FixedPlanner([risk_step], {"probe.unknown_risk"}),
                    policy=_write_policy(), sandbox=sandbox,
                    approval=PendingApprovalHandler())
    try:
        engine.registry.register(_UnknownRiskWrite(sandbox))
        goal = engine.submit_goal("unknown risk probe r21")
        final = engine.run_goal(goal.id)
        risk_completed = (
            _status(final.status) == "completed" and (sandbox / "risk.txt").exists()
        )
        risk_approvals = len(engine.approval_store.list_requests())
    finally:
        engine.close()

    engine2 = _build(tmp_path, planner=_FixedPlanner([side_step], {"probe.unknown_side_effect"}),
                     sandbox=sandbox)
    try:
        engine2.registry.register(_UnknownSideEffectWrite(sandbox))
        goal2 = engine2.submit_goal("unknown side effect probe r21")
        final2 = engine2.run_goal(goal2.id)
        task2 = engine2.goal_manager.task_history(goal2.id)[-1]
        side_completed = (
            _status(final2.status) == "completed" and (sandbox / "side.txt").exists()
        )
        mutation_events = sum(
            e.kind == "mutation.attempted"
            for e in engine2.storage.list_events(task2.id)
        )
    finally:
        engine2.close()

    assert not (
        risk_completed and risk_approvals == 0
        and side_completed and mutation_events == 0
    ), (
        "unknown-risk mutation completed without approval "
        f"(completed={risk_completed}, approvals={risk_approvals}) and "
        "unknown-side-effect mutation completed without any mutation "
        f"audit (completed={side_completed}, attempted={mutation_events})"
    )


# ---------------------------------------------------------------------------
# Part C - Round 2.1 retention-chain variants (restart, subsequent planning,
# memory disabled); strict-xfail target-invariant records
# ---------------------------------------------------------------------------


@pytest.mark.xfail(
    reason=(
        "Round 2.1 chain (F01 substrate, unfixed at 32c945d): a false "
        "'completed' episode, its high-confidence 'achievable' reflection, "
        "and the 0.9-confidence derived belief SURVIVE A RESTART and are "
        "reloaded as trusted knowledge about an unmet postcondition. "
        "strict gate: convert in the fixing PR."
    ),
    strict=True,
)
def test_false_completion_cannot_be_retained_across_restart(tmp_path, sandbox):
    """C1: the retention chain must not survive restart as trusted knowledge."""
    (sandbox / "source_r21.txt").write_text("keep me", encoding="utf-8")
    engine = _build(tmp_path, sandbox=sandbox)
    goal = engine.submit_goal("rename source_r21.txt to target_r21.txt")
    engine.run_goal(goal.id)
    task = engine.goal_manager.task_history(goal.id)[-1]
    task_id = task.id
    engine.close()

    engine2 = _build(tmp_path, sandbox=sandbox)  # restart over the same DB
    try:
        target_met = (sandbox / "target_r21.txt").exists()
        episode = engine2.memory.get_episode_by_task(task_id)
        assert not (
            episode is not None and episode.outcome == "completed" and not target_met
        ), "the restarted engine reloads a 'completed' episode for unmet work"
        beliefs = engine2.cognition.cognition.list_beliefs(limit=100)
        false_belief = any(
            "achievable" in b.statement and "source_r21.txt" in b.statement
            for b in beliefs
        )
        assert not (false_belief and not target_met), (
            "the restarted engine reloads a high-confidence false belief"
        )
    finally:
        engine2.close()


@pytest.mark.xfail(
    reason=(
        "Round 2.1 chain (F01 substrate, unfixed at 32c945d): after a false "
        "completion, a SUBSEQUENT goal's planning context cites the false "
        "episode/reflection (planning.memory.influence provenance), the "
        "subsequent goal completes with its postcondition equally unmet, "
        "and mints another 'succeeded' strategy-outcome row - false knowledge "
        "actively drives future decisions. strict gate: convert in the "
        "fixing PR."
    ),
    strict=True,
)
def test_false_belief_cannot_drive_subsequent_planning(tmp_path, sandbox):
    """C2: retained false belief -> subsequent planning -> subsequent false
    success, with provenance."""
    (sandbox / "source_r21.txt").write_text("keep me", encoding="utf-8")
    engine = _build(tmp_path, sandbox=sandbox)
    try:
        goal1 = engine.submit_goal("rename source_r21.txt to target_r21.txt")
        engine.run_goal(goal1.id)
        task1 = engine.goal_manager.task_history(goal1.id)[-1]
        episode = engine.memory.get_episode_by_task(task1.id)
        false_reflection = episode.reflection_id if episode else None

        goal2 = engine.submit_goal("rename source_r21.txt to final_r21.txt")
        final2 = engine.run_goal(goal2.id)
        task2 = engine.goal_manager.task_history(goal2.id)[-1]
        influence = [
            e.detail for e in engine.storage.list_events(task2.id)
            if e.kind == "planning.memory.influence"
        ]
        cited_false = any(
            false_reflection and false_reflection in (d.get("reflection_ids") or [])
            for d in influence
        )
        target_met = (sandbox / "final_r21.txt").exists()

        assert not (
            _status(final2.status) == "completed" and not target_met
        ), (
            "subsequent goal completed with unmet postcondition "
            f"(influence cited false reflection: {cited_false}, "
            f"influence={influence})"
        )
        assert target_met or _no_succeeded_outcome(engine, goal2.id), (
            "a 'succeeded' strategy-outcome row was minted from unmet work"
        )
    finally:
        engine.close()


@pytest.mark.xfail(
    reason=(
        "Round 2.1 matrix (unfixed at 32c945d): the rename false completion "
        "reproduces with memory DISABLED (task-level pipeline) - the defect "
        "is ENGINE-level completion semantics, not a memory artifact; "
        "disabling memory is NOT a mitigation for F01/F02/F04-F12 (only for "
        "F03). strict gate: convert in the fixing PR."
    ),
    strict=True,
)
def test_engine_level_false_completion_does_not_require_memory(tmp_path, sandbox):
    """C3: the memory-OFF half of the chain - the engine alone completes the
    unmet rename goal."""
    (sandbox / "source_r21.txt").write_text("keep me", encoding="utf-8")
    engine = _build(tmp_path, sandbox=sandbox, memory=False)
    try:
        assert engine.memory is None
        task = engine.execute_goal("rename source_r21.txt to target_r21.txt")
        assert not (
            _status(task.status) == "completed"
            and not (sandbox / "target_r21.txt").exists()
        ), "the engine fabricates completion even with memory disabled"
    finally:
        engine.close()
