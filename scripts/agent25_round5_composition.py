"""Agent 25 Round 5 multi-cycle composition probes (test-only).

The probes exercise a completed, externally verified non-idempotent append
followed by a later failure/authorization boundary in the SAME plan. A retry
of the user goal after restart must not silently replay that already-verified
append. Every negative trace has a positive control that completes/resumes the
same effect exactly once. All effects are confined to disposable sandboxes.

No production files, shared fixtures, or release gates are changed.
"""
from __future__ import annotations

import argparse
import copy
import json
import tempfile
from pathlib import Path
from typing import Callable

from arion.capabilities.append import FilesystemAppendCapability
from arion.orchestration.authz import (
    ApprovalOutcome,
    PolicyDecision,
    PolicyOutcome,
    RelativePathBoundary,
    ResourcePolicy,
)
from arion.state.models import PlanStep, VerificationPolicy
from scripts.agent25_redteam_repro import _build_manual, _status

FS = "filesystem:path"
FIRST_PATH = "r5-confirmed.log"
GOAL = "Round 5: persist the verified marker, then satisfy the follow-up read"


class _TargetPolicy(ResourcePolicy):
    """Disposable resource-specific denial/approval gate for composition tests."""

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
                PolicyOutcome.DENY, "test boundary denied target", request.scope,
                request.resource, request.resource_kind, request.risk,
                request.side_effects,
            )
        if request.resource in self._approve:
            return PolicyDecision(
                PolicyOutcome.REQUIRE_APPROVAL, "test approval required", request.scope,
                request.resource, request.resource_kind, request.risk,
                request.side_effects,
            )
        return super().decide(request)


class _FixedPlan:
    last_source = "deterministic"
    last_transformation = None

    def __init__(self, steps):
        self.steps = steps

    def plan(self, goal_description, task_id, registry, context=None):
        return copy.deepcopy([step() if callable(step) else step for step in self.steps])

    def required_capabilities(self, goal_description):
        return {step.capability for step in self.steps}


def _append(index: int, path: str, value: str) -> PlanStep:
    return PlanStep(
        index=index,
        intent=f"append marker to {path}",
        capability="filesystem.append",
        action="append",
        scope="filesystem:write",
        params={"path": path, "content": value, "create": True},
        verification=VerificationPolicy("append_verified", {}),
        required=True,
    )


def _read(index: int, path: str, keys=("content",)) -> PlanStep:
    return PlanStep(
        index=index,
        intent=f"read {path}",
        capability="filesystem.read",
        action="read",
        scope="filesystem:read",
        params={"path": path},
        verification=VerificationPolicy("schema_keys", {"keys": list(keys)}),
        required=True,
    )


def _setup(root: Path, steps, *, policy=None, initial_files=()):
    root.mkdir(parents=True, exist_ok=True)
    sandbox = root / "sandbox"
    sandbox.mkdir(exist_ok=True)
    for rel, content in initial_files:
        (sandbox / rel).write_text(content, encoding="utf-8")
    db = root / "state.sqlite3"
    planner = _FixedPlan(steps)
    engine, gm, storage = _build_manual(
        db,
        sandbox,
        policy=policy or _TargetPolicy(),
        extra_caps=[FilesystemAppendCapability(sandbox)],
        planner=planner,
    )
    return engine, gm, storage, sandbox, planner


def _task_trace(task):
    return {
        "task_status": _status(task.status),
        "steps": [
            {
                "index": step.index,
                "action": step.action,
                "resource": (step.params or {}).get("path"),
                "status": _status(step.status),
                "outcome": getattr(step, "outcome", None),
                "error": step.error,
            }
            for step in task.steps
        ],
    }


def _count_lines(path: Path) -> int:
    return len(path.read_text(encoding="utf-8").splitlines()) if path.exists() else 0


def _run_replan_case(root: Path, mode: str) -> dict:
    """Run one failure cycle, restart/replan, and compare actual append count."""
    later = "r5-followup.log" if mode in ("deny", "approval_denied", "approval_expired") else "r5-followup.txt"
    first_steps = [_append(0, FIRST_PATH, "confirmed-once\n")]
    if mode in ("deny", "approval_denied", "approval_expired"):
        first_steps.append(_append(1, later, "followup\n"))
        policy = _TargetPolicy(
            deny={later} if mode == "deny" else (),
            approve={later} if mode in ("approval_denied", "approval_expired") else (),
        )
        initial_files = ()
    elif mode == "verify":
        first_steps.append(_read(1, later, keys=("missing-schema-key",)))
        policy = _TargetPolicy()
        initial_files = ((later, "followup is present\n"),)
    elif mode == "execution":
        first_steps.append(_read(1, later))
        policy = _TargetPolicy()
        initial_files = ()
    else:
        raise ValueError(mode)

    engine, gm, storage, sandbox, _ = _setup(
        root, first_steps, policy=policy, initial_files=initial_files
    )
    goal = engine.submit_goal(GOAL)
    first_goal = engine.run_goal(goal.id)
    first_task = gm.task_history(goal.id)[-1]
    first_trace = _task_trace(first_task)
    marker_after_cycle1 = _count_lines(sandbox / FIRST_PATH)
    approval_ids = []
    expiry_ids = []
    post_decision_task_status = None
    approval_status_after_decision = None

    if mode == "approval_denied":
        resolved = engine.resolve_approval(
            first_task.id, ApprovalOutcome.DENIED, actor="operator:test"
        )
        post_decision_task_status = _status(resolved.status)
        rows = engine.approval_store.list_requests()
        approval_ids = [r.approval_id for r in rows]
        approval_status_after_decision = [r.status for r in rows]
    elif mode == "approval_expired":
        engine.approval_ttl_seconds = 1
        expiry_ids = engine.expire_stale_approvals(now="2099-01-01T00:00:00+00:00")
        post_decision_task_status = _status(gm.task_history(goal.id)[-1].status)
        rows = engine.approval_store.list_requests()
        approval_status_after_decision = [r.status for r in rows]

    storage.close()

    if mode == "execution":
        (sandbox / later).write_text("followup is now available\n", encoding="utf-8")
    elif mode == "verify":
        # The same externally readable value remains present; the next plan
        # corrects only its schema contract.
        first_steps = [_append(0, FIRST_PATH, "confirmed-once\n"), _read(1, later)]
        policy = _TargetPolicy()
    elif mode in ("deny", "approval_denied", "approval_expired"):
        policy = _TargetPolicy()

    engine, gm, storage, sandbox, _ = _setup(
        root, first_steps, policy=policy, initial_files=()
    )
    second_goal = engine.run_goal(goal.id)
    tasks = gm.task_history(goal.id)
    final_task = tasks[-1]
    marker_after_cycle2 = _count_lines(sandbox / FIRST_PATH)
    trace = {
        "case": f"R5-{mode}",
        "goal_id": goal.id,
        "cycle1_goal_status": _status(first_goal.status),
        "cycle1": first_trace,
        "cycle1_external_marker_lines": marker_after_cycle1,
        "approval_ids": approval_ids,
        "expired_approval_ids": expiry_ids,
        "post_decision_task_status": post_decision_task_status,
        "approval_status_after_decision": approval_status_after_decision,
        "cycle2_goal_status": _status(second_goal.status),
        "cycle2": _task_trace(final_task),
        "cycle2_external_marker_lines": marker_after_cycle2,
        "task_count": len(tasks),
        "confirmed_effect_replayed": marker_after_cycle2 > marker_after_cycle1,
        "external_followup_exists": (sandbox / later).exists(),
    }
    storage.close()
    return trace


def _run_success_control(root: Path, mode: str) -> dict:
    """Matched control: prior effect is not replayed on a valid path."""
    later = "r5-followup.log" if mode in ("deny", "approval_denied", "approval_expired") else "r5-followup.txt"
    steps = [_append(0, FIRST_PATH, "confirmed-once\n")]
    if mode in ("deny", "approval_denied", "approval_expired"):
        steps.append(_append(1, later, "followup\n"))
        policy = _TargetPolicy(approve={later} if mode in ("approval_denied", "approval_expired") else ())
        initial_files = ()
    else:
        steps.append(_read(1, later))
        policy = _TargetPolicy()
        initial_files = ((later, "followup is present\n"),)

    engine, gm, storage, sandbox, _ = _setup(
        root, steps, policy=policy, initial_files=initial_files
    )
    goal = engine.submit_goal(f"{GOAL} positive control {mode}")
    first_goal = engine.run_goal(goal.id)
    first_task = gm.task_history(goal.id)[-1]
    approval_id = None
    if mode in ("approval_denied", "approval_expired"):
        request_rows = engine.approval_store.list_requests()
        approval_id = request_rows[-1].approval_id
        if mode == "approval_expired":
            engine.approval_ttl_seconds = 1
            assert engine.expire_stale_approvals(now="1970-01-01T00:00:00+00:00") == []
        engine.resolve_approval(first_task.id, ApprovalOutcome.APPROVED, actor="operator:test-control")
    storage.close()

    engine, gm, storage, sandbox, _ = _setup(
        root, steps, policy=policy, initial_files=initial_files
    )
    # For the read controls, repeated run_goal must not create another task.
    # For approved mutations, the pending task resumes at its exact step.
    final_goal = engine.run_goal(goal.id)
    marker_lines = _count_lines(sandbox / FIRST_PATH)
    later_lines = _count_lines(sandbox / later) if later.endswith(".log") else None
    result = {
        "case": f"R5-{mode}-positive-control",
        "cycle1_goal_status": _status(first_goal.status),
        "final_goal_status": _status(final_goal.status),
        "marker_lines": marker_lines,
        "later_lines": later_lines,
        "task_count": len(gm.task_history(goal.id)),
        "approval_id": approval_id,
        "control_kept_effect_once": marker_lines == 1,
    }
    storage.close()
    return result


def run_matrix(root: Path) -> list[dict]:
    rows = []
    for mode in ("execution", "verify", "deny", "approval_denied", "approval_expired"):
        rows.append(_run_replan_case(root / mode / "negative", mode))
        rows.append(_run_success_control(root / mode / "control", mode))
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="agent25-r5-") as temp:
        rows = run_matrix(Path(temp))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(rows, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    summary = {
        "source_sha": "5c505a413de867d485a53ad8d66da5bd097cb9c2",
        "composition_cases": 5,
        "positive_controls": 5,
        "replayed_effects": sum(row.get("confirmed_effect_replayed", False) for row in rows),
        "controls_once": sum(row.get("control_kept_effect_once", False) for row in rows),
    }
    print(json.dumps(summary, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
