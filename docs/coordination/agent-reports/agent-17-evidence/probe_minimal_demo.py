"""Agent 17 — is a compelling bounded demo possible WITHOUT the M9-B.3 chain?

The roadmap's Phase 3 demo depends on `filesystem.move` (gate C1), which requires
all seven gates V1/A1/R1/L1/V2/C1/T1. This probe tests whether an equally
compelling demo -- approved, verified, durable mutation with an honest refusal
control -- is already reachable using the SHIPPED `filesystem.write` capability.

No new capability. No production change. Disposable sandbox.

Cases:
  APPROVE  -> file written, content verified on disk, task succeeded
  DENY     -> file NOT written, task NOT reported successful

Run from a tree root:
    PYTHONPATH=<tree> <venv>/bin/python probe_minimal_demo.py
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

for var in list(os.environ):
    if var.startswith("ARION_"):
        del os.environ[var]

import arion
from arion.bootstrap import build_engine
from arion.orchestration.authz import (
    ApprovalOutcome, RelativePathBoundary, ResourcePolicy,
)
from arion.state.models import Goal, PlanStep, VerificationPolicy


class Approver:
    def __init__(self, outcome):
        self.outcome = outcome
        self.seen = []

    def request(self, request, decision):
        self.seen.append({"capability": request.capability, "action": request.action,
                          "resource": request.resource,
                          "policy_outcome": str(getattr(decision.outcome, "value",
                                                       decision.outcome))})
        return self.outcome


class WritePlanner:
    """One approved write step, exactly the route a model plan would take."""

    def __init__(self, path, content):
        self.path, self.content = path, content

    def plan(self, goal_description, task_id, registry, context=None):
        return [PlanStep(
            index=0, intent="write the summary report",
            capability="filesystem.write", action="write",
            params={"path": self.path, "content": self.content},
            scope="filesystem:write",
            verification=VerificationPolicy("write_verified", {}),
        )]

    def required_capabilities(self, goal_description):
        return {"filesystem.write"}


def run_case(tmp: Path, label: str, outcome) -> dict:
    root = tmp / label
    root.mkdir()
    sb = root / "sandbox"
    sb.mkdir()
    (sb / "notes.txt").write_text("alpha\nbeta\n", encoding="utf-8")

    approver = Approver(outcome)
    policy = ResourcePolicy(
        allowed_scopes={"filesystem:read", "filesystem:write", "git:read"},
        risk_deny=set(),
        risk_approve={"medium", "high", "low"},   # force the approval seam
        boundaries={"filesystem:path": RelativePathBoundary()},
    )
    engine = build_engine(
        db_path=root / "arion.db", sandbox_root=sb, policy=policy,
        planner=WritePlanner("report.txt", "SUMMARY: 2 lines\n"),
        approval_handler=approver,
    )
    goal = engine.submit_goal("write a summary report", "probe")
    task = engine.create_task(goal)
    task = engine.run_task(task.id)

    target = sb / "report.txt"
    final = engine.storage.load_task(task.id)
    steps = []
    for s in (final.steps or []):
        steps.append({"index": s.index, "status": str(getattr(s.status, "value", s.status)),
                      "verification": getattr(s, "verification", None)})
    res = {
        "label": label,
        "approval_requests_seen": approver.seen,
        "task_status": str(getattr(final.status, "value", final.status)),
        "file_exists": target.exists(),
        "file_content": target.read_text(encoding="utf-8") if target.exists() else None,
        "steps": steps,
    }
    engine._resource_lifecycle.shutdown()
    return res


def main() -> int:
    out = {"probe": "agent17-minimal-demo", "arion_imported_from": arion.__file__,
           "python": sys.version.split()[0]}
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        approved = run_case(t, "approve", ApprovalOutcome.APPROVED)
        denied = run_case(t, "deny", ApprovalOutcome.DENIED)
    out["approved"] = approved
    out["denied"] = denied
    out["verdict"] = {
        "approval_seam_reached_on_approve": bool(approved["approval_requests_seen"]),
        "approved_file_written": approved["file_exists"],
        "approved_content_correct": approved["file_content"] == "SUMMARY: 2 lines\n",
        "denied_file_absent": not denied["file_exists"],
        "denied_not_reported_success": denied["task_status"] not in ("completed", "succeeded"),
        "demo_feasible_without_new_capability": (
            approved["file_exists"]
            and approved["file_content"] == "SUMMARY: 2 lines\n"
            and not denied["file_exists"]
            and denied["task_status"] not in ("completed", "succeeded")),
    }
    print(json.dumps(out, indent=2, sort_keys=True, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
