"""Issue #79 Agent 25: process-restart replay probes against a pinned export.

Each worker subprocess constructs a fresh engine over the same SQLite database;
therefore these probes cross real interpreter/process boundaries, not merely a
new Python object. All capability effects and approval rows are confined to
per-case temporary directories.
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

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
MARKER = "r6-confirmed.log"
FOLLOWUP = "r6-followup.log"
READ_TARGET = "r6-followup.txt"
GOAL = "Issue 79: append the confirmed marker and satisfy the follow-up"


class _PathPolicy(ResourcePolicy):
    def __init__(self, *, deny=(), approve=()):
        super().__init__(
            allowed_scopes={"filesystem:read", "filesystem:write"},
            risk_deny=set(), risk_approve=set(),
            boundaries={FS: RelativePathBoundary()},
        )
        self.deny = set(deny)
        self.approve = set(approve)

    def decide(self, request):
        if request.resource in self.deny:
            return PolicyDecision(PolicyOutcome.DENY, "test boundary denial",
                                  request.scope, request.resource,
                                  request.resource_kind, request.risk,
                                  request.side_effects)
        if request.resource in self.approve:
            return PolicyDecision(PolicyOutcome.REQUIRE_APPROVAL,
                                  "test approval required", request.scope,
                                  request.resource, request.resource_kind,
                                  request.risk, request.side_effects)
        return super().decide(request)


class _Plan:
    last_source = "deterministic"
    last_transformation = None

    def __init__(self, steps):
        self.steps = steps

    def plan(self, goal_description, task_id, registry, context=None):
        return copy.deepcopy(self.steps)

    def required_capabilities(self, goal_description):
        return {step.capability for step in self.steps}


def _append(index, path, content):
    return PlanStep(index=index, intent=f"append {content.strip()} to {path}",
                    capability="filesystem.append", action="append",
                    scope="filesystem:write",
                    params={"path": path, "content": content, "create": True},
                    verification=VerificationPolicy("append_verified", {}),
                    required=True)


def _read(index, path, keys=("content",)):
    return PlanStep(index=index, intent=f"read {path}",
                    capability="filesystem.read", action="read",
                    scope="filesystem:read", params={"path": path},
                    verification=VerificationPolicy("schema_keys", {"keys": list(keys)}),
                    required=True)


def _plan(mode, phase, *, control=False):
    is_first = phase in ("first", "control_first")
    if mode in ("execution", "verify"):
        read = _read(1, READ_TARGET,
                     keys=("bad-key",) if mode == "verify" and is_first and not control else ("content",))
        return [_append(0, MARKER, "marker-A\n"), read]
    if mode == "deny":
        return [_append(0, MARKER, "marker-A\n"), _append(1, FOLLOWUP, "marker-B\n")]
    if mode in ("approval_denied", "approval_expired"):
        return [_append(0, MARKER, "marker-A\n"), _append(1, FOLLOWUP, "marker-B\n")]
    if mode == "same_resource_new_effect":
        if is_first:
            return [_append(0, MARKER, "marker-A\n"), _read(1, READ_TARGET)]
        return [_append(0, MARKER, "marker-A\n"), _append(1, MARKER, "marker-B\n"), _read(2, READ_TARGET)]
    if mode == "control_same_resource":
        if phase == "control_first":
            return [_append(0, MARKER, "marker-A\n")]
        return [_append(0, MARKER, "marker-B\n")]
    raise ValueError((mode, phase))


def _policy(mode, phase, *, control=False):
    if control and mode == "deny":
        return _PathPolicy()
    if mode == "deny" and phase == "first":
        return _PathPolicy(deny={FOLLOWUP})
    if mode in ("approval_denied", "approval_expired") and phase == "first":
        return _PathPolicy(approve={FOLLOWUP})
    if mode in ("approval_denied", "approval_expired") and phase in ("first", "decide", "expire"):
        return _PathPolicy(approve={FOLLOWUP})
    return _PathPolicy()


def _line_count(path):
    return len(path.read_text(encoding="utf-8").splitlines()) if path.exists() else 0


def _worker(root: Path, mode: str, phase: str, *, control=False):
    root.mkdir(parents=True, exist_ok=True)
    sandbox = root / "sandbox"
    sandbox.mkdir(exist_ok=True)
    db = root / "state.sqlite3"
    ids_path = root / "ids.json"
    ids = json.loads(ids_path.read_text()) if ids_path.exists() else {}
    if mode == "verify" and phase == "first":
        target = sandbox / READ_TARGET
        if not target.exists():
            target.write_text("ready\n", encoding="utf-8")
    policy = _policy(mode, phase, control=control)
    plan = _plan(mode, phase, control=control)
    engine, gm, storage = _build_manual(
        db, sandbox, policy=policy,
        extra_caps=[FilesystemAppendCapability(sandbox)],
        planner=_Plan(plan),
    )
    try:
        goal_id = ids.get("goal_id")
        task_trace = None
        decision = None
        if phase in ("first", "control_first"):
            if mode == "control_same_resource":
                goal = engine.submit_goal("Issue79 positive control A: append marker-A")
            else:
                goal = engine.submit_goal(GOAL)
            goal_id = goal.id
            ids["goal_id"] = goal_id
            goal_result = engine.run_goal(goal_id)
            task = gm.task_history(goal_id)[-1]
            task_trace = {"status": _status(task.status),
                          "steps": [_status(step.status) for step in task.steps]}
            decision = {"goal_status": _status(goal_result.status)}
            ids["last_task_id"] = task.id
        elif phase == "control_second" and mode == "control_same_resource":
            goal = engine.submit_goal("Issue79 positive control B: append marker-B")
            goal_result = engine.run_goal(goal.id)
            task = gm.task_history(goal.id)[-1]
            task_trace = {"status": _status(task.status),
                          "steps": [_status(step.status) for step in task.steps]}
            decision = {"goal_status": _status(goal_result.status), "new_goal_id": goal.id}
            ids["control_goal_ids"] = ids.get("control_goal_ids", []) + [goal.id]
        elif phase == "decide":
            task = gm.storage.load_task(ids["last_task_id"])
            resolved = engine.resolve_approval(task.id, ApprovalOutcome.DENIED,
                                               actor="operator:issue79-test")
            decision = {"task_status": _status(resolved.status), "approval_outcome": "denied"}
        elif phase == "expire":
            engine.approval_ttl_seconds = 1
            expired = engine.expire_stale_approvals(now="2099-01-01T00:00:00+00:00")
            task = gm.storage.load_task(ids["last_task_id"])
            decision = {"task_status": _status(task.status), "expired_ids": expired}
        elif phase == "approve":
            task = gm.storage.load_task(ids["last_task_id"])
            resolved = engine.resolve_approval(task.id, ApprovalOutcome.APPROVED,
                                               actor="operator:issue79-control")
            decision = {"task_status": _status(resolved.status), "approval_outcome": "approved"}
        elif phase == "expire_control":
            engine.approval_ttl_seconds = 1
            expired = engine.expire_stale_approvals(now="1970-01-01T00:00:00+00:00")
            task = gm.storage.load_task(ids["last_task_id"])
            decision = {"task_status": _status(task.status), "expired_ids": expired}
        elif phase == "restart":
            if mode == "control_same_resource":
                decision = {"goal_status": "control executes in separate first/second phases"}
            else:
                goal_result = engine.run_goal(goal_id)
                task = gm.task_history(goal_id)[-1]
                task_trace = {"status": _status(task.status),
                              "steps": [_status(step.status) for step in task.steps]}
                decision = {"goal_status": _status(goal_result.status)}
                ids["last_task_id"] = task.id
        else:
            raise ValueError(phase)
        ids_path.write_text(json.dumps(ids, sort_keys=True) + "\n", encoding="utf-8")
        source_root = os.environ.get("ARION_EXPECT_ROOT")
        imported = str(Path(__import__("arion").__file__).resolve())
        result = {
            "mode": mode, "phase": phase, "control": control,
            "goal_id": goal_id, "task": task_trace, "decision": decision,
            "marker_lines": _line_count(sandbox / MARKER),
            "followup_lines": _line_count(sandbox / FOLLOWUP),
            "read_target_exists": (sandbox / READ_TARGET).exists(),
            "arion_file": imported,
            "import_attested": bool(source_root and Path(imported).is_relative_to(Path(source_root).resolve())),
        }
        print(json.dumps(result, sort_keys=True))
        return 0
    finally:
        storage.close()


def _child(root: Path, mode: str, phase: str, *, control=False):
    cmd = [sys.executable, str(Path(__file__).resolve()), "--worker",
           "--root", str(root), "--mode", mode, "--phase", phase]
    if control:
        cmd.append("--control")
    proc = subprocess.run(cmd, text=True, capture_output=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError({"command": cmd, "returncode": proc.returncode,
                            "stdout": proc.stdout, "stderr": proc.stderr})
    try:
        result = json.loads(proc.stdout.strip().splitlines()[-1])
    except Exception as exc:
        raise RuntimeError({"command": cmd, "stdout": proc.stdout,
                            "stderr": proc.stderr}) from exc
    if not result["import_attested"]:
        raise AssertionError({"child_import_mismatch": result, "command": cmd})
    result["child_returncode"] = proc.returncode
    result["child_process_boundary"] = True
    return result


def _run_failure(root: Path, mode: str):
    first = _child(root, mode, "first")
    if mode == "execution":
        (root / "sandbox" / READ_TARGET).write_text("ready\n", encoding="utf-8")
        restart = _child(root, mode, "restart")
    elif mode == "verify":
        restart = _child(root, mode, "restart")
    elif mode == "deny":
        restart = _child(root, mode, "restart")
    elif mode == "approval_denied":
        decision = _child(root, mode, "decide")
        restart = _child(root, mode, "restart")
        return {"case": mode, "first": first, "decision": decision,
                "restart": restart,
                "replayed": restart["marker_lines"] > first["marker_lines"],
                "all_children_attested": True}
    elif mode == "approval_expired":
        decision = _child(root, mode, "expire")
        restart = _child(root, mode, "restart")
        return {"case": mode, "first": first, "decision": decision,
                "restart": restart,
                "replayed": restart["marker_lines"] > first["marker_lines"],
                "all_children_attested": True}
    elif mode == "same_resource_new_effect":
        (root / "sandbox" / READ_TARGET).write_text("ready\n", encoding="utf-8")
        restart = _child(root, mode, "restart")
        return {"case": mode, "first": first, "restart": restart,
                "final_marker_lines": restart["marker_lines"],
                "expected_lines": ["marker-A", "marker-B"],
                "actual_lines": (root / "sandbox" / MARKER).read_text().splitlines(),
                "all_children_attested": True}
    return {"case": mode, "first": first, "restart": restart,
            "replayed": restart["marker_lines"] > first["marker_lines"],
            "all_children_attested": True}


def _run_control(root: Path, mode: str):
    initial_files = ()
    if mode in ("execution", "verify"):
        (root / "sandbox").mkdir(parents=True, exist_ok=True)
        (root / "sandbox" / READ_TARGET).write_text("ready\n", encoding="utf-8")
    first = _child(root, mode, "first", control=True)
    decision = None
    expiry_check = None
    if mode in ("approval_denied", "approval_expired"):
        if mode == "approval_expired":
            expiry_check = _child(root, mode, "expire_control", control=True)
            if expiry_check["decision"]["expired_ids"]:
                raise AssertionError(expiry_check)
        decision = _child(root, mode, "approve", control=True)
    restart = _child(root, mode, "restart", control=True)
    return {"case": f"{mode}-positive-control", "first": first,
            "decision": decision,
            "expiry_check": expiry_check,
            "restart": restart,
            "final_marker_lines": restart["marker_lines"],
            "all_children_attested": True}


def _run_same_resource_control(root: Path):
    first = _child(root, "control_same_resource", "control_first", control=True)
    restart = _child(root, "control_same_resource", "control_second", control=True)
    return {"case": "same-resource-new-effect-positive-control", "first": first,
            "second": restart,
            "actual_lines": (root / "sandbox" / MARKER).read_text().splitlines(),
            "expected_lines": ["marker-A", "marker-B"],
            "all_children_attested": True}


def run_matrix(root: Path):
    rows = []
    for mode in ("execution", "verify", "deny", "approval_denied", "approval_expired"):
        rows.append(_run_failure(root / mode / "negative", mode))
        rows.append(_run_control(root / mode / "control", mode))
    rows.append(_run_failure(root / "same-resource" / "negative", "same_resource_new_effect"))
    rows.append(_run_same_resource_control(root / "same-resource" / "control"))
    return rows


def _worker_count(value):
    if isinstance(value, dict):
        return int(value.get("child_process_boundary", False)) + sum(
            _worker_count(item) for item in value.values()
        )
    if isinstance(value, list):
        return sum(_worker_count(item) for item in value)
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", action="store_true")
    parser.add_argument("--root", type=Path)
    parser.add_argument("--mode")
    parser.add_argument("--phase")
    parser.add_argument("--control", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.worker:
        return _worker(args.root, args.mode, args.phase, control=args.control)
    if args.output is None:
        parser.error("--output is required for matrix mode")
    with tempfile.TemporaryDirectory(prefix="agent25-issue79-") as td:
        rows = run_matrix(Path(td))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(rows, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    summary = {
        "source_sha": os.environ.get("ARION_EXPECT_SHA"),
        "process_restart_cases": 6,
        "positive_controls": 6,
        "worker_processes": _worker_count(rows),
        "replayed_completed_effects": sum(r.get("replayed", False) for r in rows),
        "same_resource_effect_lines": next((r.get("actual_lines") for r in rows if r.get("case") == "same_resource_new_effect"), None),
        "same_resource_control_lines": next((r.get("actual_lines") for r in rows if r.get("case") == "same-resource-new-effect-positive-control"), None),
        "child_processes_attested": all(r.get("all_children_attested", False) for r in rows),
    }
    print(json.dumps(summary, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
