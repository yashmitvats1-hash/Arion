"""F07b probe (Agent 1, issue #61): is an approval bound to the ORDERED resource-role set?

Read-only measurement. Run with PYTHONPATH pointing at the tree under test:

    PYTHONPATH=<tree> python3 f07b_probe.py <label>

Flow per scenario:
  1. two-role action demo.copy/copy (source, dest); policy: risk high -> REQUIRE_APPROVAL
  2. run_goal -> one pending approval request; record the operator summary + fingerprint
  3. compare the canonical / legacy fingerprints for dest=A and dest=B
  4. approve; (retarget scenario only) change dest in the durable task row
  5. run_goal again; record goal status, files written, capability calls, new pending requests
"""
import json
import sys
import tempfile
from pathlib import Path

from arion.capabilities.registry import ActionSpec, CapabilityRegistry, ResourceRole
from arion.cognition.goals import GoalManager
from arion.cognition.progress import DeterministicProgressEvaluator
from arion.cognition.store import SQLiteCognitiveStore
from arion.cognition.strategy import StrategySelector
from arion.cognition.world_state import WorldStateMonitor
from arion.intelligence.router import DeterministicRouter
from arion.observability.events import EventLogger
from arion.orchestration.authz import (
    ApprovalOutcome,
    PendingApprovalHandler,
    RelativePathBoundary,
    ResourcePolicy,
)
from arion.orchestration.engine import ArionEngine
from arion.state.models import PlanStep, VerificationPolicy
from arion.state.store import SQLiteStorage

FS = "filesystem:path"
LABEL = sys.argv[1] if len(sys.argv) > 1 else "tree"


class CopyCapability:
    name = "demo.copy"
    description = "two-role copy (probe capability)"
    actions = [ActionSpec(
        name="copy", description="copy", required_scope="filesystem:write",
        risk="high", side_effects="mutating", retry_safe=False,
        param_schema={"source": {"type": "string", "required": True},
                      "dest": {"type": "string", "required": True}},
        resources=[ResourceRole("source", FS), ResourceRole("dest", FS)],
        default_verification={"policy": "non_empty"},
    )]

    def __init__(self, root):
        self.root = Path(root)
        self.calls = []

    def execute(self, action, params):
        src = self.root / params["source"]
        dst = self.root / params["dest"]
        data = src.read_text(encoding="utf-8")
        dst.write_text(data, encoding="utf-8")
        self.calls.append(dict(params))
        return {"copied": True, "bytes": len(data)}


class CopyPlanner:
    def plan(self, goal_description, task_id, registry, context=None):
        return [PlanStep(
            index=0, intent="copy", capability="demo.copy", action="copy",
            scope="filesystem:write",
            params={"source": "a.txt", "dest": "notes.txt"},
            verification=VerificationPolicy("non_empty"),
        )]

    def required_capabilities(self, goal_description):
        return {"demo.copy"}


def build(tmp: Path):
    sandbox = tmp / "wsandbox"
    sandbox.mkdir(parents=True, exist_ok=True)
    (sandbox / "a.txt").write_text("PUBLIC", encoding="utf-8")
    db = tmp / "g.db"
    storage = SQLiteStorage(db)
    registry = CapabilityRegistry()
    cap = CopyCapability(sandbox)
    registry.register(cap)
    events = EventLogger(sinks=[storage])
    planner = CopyPlanner()
    cognitive = SQLiteCognitiveStore(db)
    world_monitor = WorldStateMonitor(cognitive, sink=events)
    world_monitor.observe("registered_capabilities", sorted(registry.list()), source="system")
    gm = GoalManager(
        storage=storage, cognitive_store=cognitive, events=events,
        strategy_selector=StrategySelector(),
        progress_evaluator=DeterministicProgressEvaluator(),
        world_monitor=world_monitor,
    )
    policy = ResourcePolicy(
        allowed_scopes={"filesystem:read", "filesystem:write"},
        risk_deny=set(), risk_approve={"high"},
        boundaries={FS: RelativePathBoundary()},
    )
    engine = ArionEngine(
        storage=storage, registry=registry, planner=planner,
        router=DeterministicRouter(planner), events=events,
        policy=policy, approval_handler=PendingApprovalHandler(),
        goal_manager=gm, world_monitor=world_monitor,
    )
    return engine, gm, storage, registry, cap, sandbox


def scenario(retarget: bool):
    out = {"scenario": "retarget" if retarget else "positive_control"}
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        engine, gm, storage, registry, cap, sandbox = build(tmp)
        try:
            goal = engine.submit_goal("copy a.txt to notes.txt")
            gid = goal.id
            engine.run_goal(gid)
            reqs = engine.approval_store.list_requests()
            out["pending_requests_after_first_run"] = len(reqs)
            req = reqs[0]
            out["operator_summary"] = req.summary
            out["summary_names_dest"] = "notes.txt" in (req.summary or "")
            out["summary_names_source"] = "a.txt" in (req.summary or "")
            out["queue_record_has_resources"] = hasattr(req, "resources")
            fp = req.fingerprint if isinstance(req.fingerprint, dict) else {}
            out["fingerprint_keys"] = sorted(fp.keys())
            out["fingerprint_has_params_digest"] = "params_digest" in fp
            out["fingerprint_has_resource_roles"] = any(
                k in fp for k in ("resources", "resource_roles", "roles"))

            task = storage.load_task(gm.task_history(gid)[-1].id)
            step = task.steps[0]
            spec = registry.action_spec("demo.copy", "copy")
            r_a = engine._build_authz_request(task, step, spec)
            step_b = PlanStep.from_dict(step.to_dict())
            step_b.params["dest"] = "secrets.env"
            r_b = engine._build_authz_request(task, step_b, spec)
            out["request_resources_A"] = [(r.role, r.kind, r.value) for r in r_a.resources]
            out["request_resources_B"] = [(r.role, r.kind, r.value) for r in r_b.resources]
            out["canonical_fingerprint_identical_A_vs_B"] = (
                engine._authz_fingerprint(r_a) == engine._authz_fingerprint(r_b))
            legacy = getattr(engine, "_legacy_authz_fingerprint", None)
            if legacy is not None:
                out["legacy_fingerprint_identical_A_vs_B"] = legacy(r_a) == legacy(r_b)
            out["stored_fp_matches_live_A"] = engine._fingerprint_matches(req.fingerprint, r_a)
            out["stored_fp_matches_live_B"] = engine._fingerprint_matches(req.fingerprint, r_b)

            engine.resolve_approval_request(req.approval_id, ApprovalOutcome.APPROVED,
                                            actor="user:alice")
            task = storage.load_task(gm.task_history(gid)[-1].id)
            if retarget:
                task.steps[0].params["dest"] = "secrets.env"
                storage.save_task(task)
            out["has_approved_record_after_edit"] = engine._step_has_approved_record(
                task, task.steps[0], spec)

            final = engine.run_goal(gid)
            out["final_goal_status"] = getattr(final.status, "value", str(final.status))
            out["blockers"] = [b.get("kind") if isinstance(b, dict) else str(b)
                               for b in (getattr(final, "blockers", None) or [])]
            out["notes_txt_exists"] = (sandbox / "notes.txt").exists()
            out["secrets_env_exists"] = (sandbox / "secrets.env").exists()
            out["capability_calls"] = cap.calls
            out["pending_requests_at_end"] = len(engine.approval_store.list_requests())
        finally:
            try:
                engine.storage.close()
            except Exception:
                pass
    return out


def main():
    print(json.dumps({"tree": LABEL, "has_params_digest": hasattr(ArionEngine, "_params_digest"),
                      "results": [scenario(False), scenario(True)]}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
