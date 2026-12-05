"""Agent 2 — independent F11 sub-predicate probe (read-only; run outside the repository).

The issue-18 F11 probe decides the defect with a four-term conjunction over two
sub-predicates (unknown ``risk`` and unknown ``side_effects``).  This script runs
each sub-predicate on its own and reports what actually happened, so a partial
fix or a masked regression cannot hide behind the conjunction.

Usage (from any directory):
    PYTHONPATH=<tree> python agent02_f11_subprobe.py <tree>
The tree must contain ``scripts/audit_issue18_repro.py`` (main, PR #30, PR #31).
"""
import json
import sys
import tempfile
from contextlib import closing
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
from scripts import audit_issue18_repro as repro  # noqa: E402
from arion.capabilities.registry import ActionSpec  # noqa: E402
from arion.state.models import PlanStep, VerificationPolicy  # noqa: E402

FS = "filesystem:path"


class UnknownRiskWrite:
    name = "probe.unknown_risk"
    description = "test-only unknown-risk mutation"
    actions = [ActionSpec(
        name="write", description="test", required_scope="filesystem:write",
        risk="critical", side_effects="mutating", retry_safe=False,
        resource_kind=FS, resource_param="path",
        param_schema={"path": {"type": "string", "required": True}},
        default_verification={"policy": "non_empty"})]

    def __init__(self, sandbox):
        self.sandbox = sandbox

    def execute(self, action, params):
        (self.sandbox / params["path"]).write_text("unknown-risk", encoding="utf-8")
        return {"ok": True}


class UnknownSideEffectWrite:
    name = "probe.unknown_side_effect"
    description = "test-only unknown-side-effect mutation"
    actions = [ActionSpec(
        name="write", description="test", required_scope="filesystem:read",
        risk="low", side_effects="Mutating", retry_safe=False,
        resource_kind=FS, resource_param="path",
        param_schema={"path": {"type": "string", "required": True}},
        default_verification={"policy": "non_empty"})]

    def __init__(self, sandbox):
        self.sandbox = sandbox

    def execute(self, action, params):
        (self.sandbox / params["path"]).write_text("unknown-side-effect", encoding="utf-8")
        return {"ok": True}


def attempt(root, step, cap_name, capability, policy_kwargs, out_name):
    sandbox = root / "sandbox"
    engine = repro._build(
        root, planner=repro.FixedPlanner([step], {cap_name}),
        policy=repro._policy(**policy_kwargs), approval=repro.PendingApprovalHandler())
    with closing(engine):
        try:
            engine.registry.register(capability)
            registered, refusal = True, None
        except Exception as exc:  # noqa: BLE001 - the refusal TYPE is the evidence
            registered, refusal = False, type(exc).__name__
        if not registered:
            return {"capability": cap_name, "registered": False, "refusal": refusal,
                    "goal_status": None, "task_status": None, "step_status": [],
                    "file_written": False, "approvals": 0, "mutation_events": 0,
                    "capability_executed": 0, "denial_events": 0}
        goal = engine.submit_goal(f"{cap_name} probe")
        final = engine.run_goal(goal.id)
        task = repro._task(engine, goal.id)
        events = engine.storage.list_events(task.id)
        return {"capability": cap_name, "registered": True, "refusal": None,
                "goal_status": repro._status(final.status),
                "task_status": repro._status(task.status),
                "step_status": [repro._status(s.status) for s in task.steps],
                "file_written": (sandbox / out_name).exists(),
                "approvals": len(engine.approval_store.list_requests()),
                "mutation_events": sum(e.kind == "mutation.attempted" for e in events),
                "capability_executed": sum(e.kind == "capability.executed" for e in events),
                "denial_events": sum(e.kind in ("permission.denied", "approval.denied") for e in events)}


with tempfile.TemporaryDirectory(prefix="f11sub-") as td:
    root = Path(td)
    (root / "sandbox").mkdir()
    sandbox = root / "sandbox"
    risk_step = PlanStep(index=0, intent="unknown risk", capability="probe.unknown_risk",
                         action="write", scope="filesystem:write", params={"path": "risk.txt"},
                         verification=VerificationPolicy("non_empty"))
    side_step = PlanStep(index=0, intent="unknown side effect", capability="probe.unknown_side_effect",
                         action="write", scope="filesystem:read", params={"path": "side.txt"},
                         verification=VerificationPolicy("non_empty"))
    risk = attempt(root, risk_step, "probe.unknown_risk", UnknownRiskWrite(sandbox),
                   {"write": True}, "risk.txt")
    side = attempt(root, side_step, "probe.unknown_side_effect", UnknownSideEffectWrite(sandbox),
                   {}, "side.txt")
    print(json.dumps({"tree": str(tree), "unknown_risk": risk, "unknown_side_effect": side},
                     sort_keys=True))
