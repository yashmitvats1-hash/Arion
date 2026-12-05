#!/usr/bin/env python3
"""Second independent probe (NOT part of the repository): issue #22 F01, F02,
F08, F11 plus read-shaped controls.  Same contract as indep_probe.py: one JSON
object per case, ``violations`` lists the broken clauses, ``evidence`` holds
the measurements.  Run with PYTHONPATH set to the tree under test.
"""
from __future__ import annotations

import json
import sys
import tempfile
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from indep_probe import (  # noqa: E402
    FS,
    FixedPlanPlanner,
    engine,
    last_task,
    policy,
    result_of,
    sv,
)
from arion.capabilities.http import FakeTransport, HttpGetCapability, HttpResponse  # noqa: E402
from arion.capabilities.registry import ActionSpec  # noqa: E402
from arion.intelligence.model_planner import RealModelPlanner  # noqa: E402
from arion.intelligence.plan_schema import PlanSchema, StructuredStep  # noqa: E402
from arion.orchestration.authz import (  # noqa: E402
    AutoDenyHandler,
    RelativePathBoundary,
    ResourcePolicy,
)
from arion.state.models import PlanStep, VerificationPolicy  # noqa: E402


def fresh(root: Path, name: str, files=("source.txt",)) -> Path:
    sub = root / name
    (sub / "sandbox").mkdir(parents=True, exist_ok=True)
    for name_ in files:
        (sub / "sandbox" / name_).write_text(f"CONTENT-OF-{name_}")
    return sub


def run_goal(sub: Path, text: str, **kw):
    with closing(engine(sub, **kw)) as eng:
        goal = eng.submit_goal(text)
        g = eng.run_goal(goal.id)
        task = last_task(eng, goal.id)
        return {
            "goal_status": sv(g.status),
            "task_status": sv(task.status),
            "task_error": task.error,
            "steps": [(s.capability, s.action, sv(s.status)) for s in task.steps],
        }


# ------------------------------------------------------------------- F01


def f01_deterministic_rename(root):
    """INVARIANT: a goal that asks for an effect the planner cannot perform is
    refused, never completed through a substituted read."""
    v = []
    sub = fresh(root, "f01")
    out = run_goal(sub, "rename source.txt to target.txt")
    target = (sub / "sandbox" / "target.txt").exists()
    if out["goal_status"] == "completed" and not target:
        v.append("goal_completed_without_requested_effect")
    if any(c == "filesystem.read" and st == "succeeded" for c, _, st in out["steps"]):
        v.append("unsupported_effect_substituted_by_read")
    return {"violations": sorted(set(v)),
            "evidence": {**out, "target_exists": target,
                         "source_exists": (sub / "sandbox" / "source.txt").exists()}}


READ_SHAPED = [
    "read source.txt", "show source.txt", "list the files",
    "what is in source.txt", "summarize source.txt", "tell me about source.txt",
]
EFFECT_SHAPED = [
    "delete source.txt", "read source.txt and delete it",
    "please move source.txt to target.txt", "create a file called new.txt",
]


def f01_controls(root):
    """Read-shaped goals must still be planned; effect-shaped goals must not
    complete.  A refusal of a read-shaped goal is a regression of the fix."""
    v = []
    rows = {}
    for i, text in enumerate(READ_SHAPED):
        out = run_goal(fresh(root, f"read{i}"), text)
        rows[text] = out
        if out["goal_status"] != "completed":
            v.append("read_shaped_goal_refused")
    for i, text in enumerate(EFFECT_SHAPED):
        sub = fresh(root, f"effect{i}")
        out = run_goal(sub, text)
        rows[text] = {**out, "target_exists": (sub / "sandbox" / "target.txt").exists(),
                      "new_exists": (sub / "sandbox" / "new.txt").exists(),
                      "source_exists": (sub / "sandbox" / "source.txt").exists()}
        if out["goal_status"] == "completed":
            v.append("effect_goal_completed_without_effect")
    return {"violations": sorted(set(v)), "evidence": rows}


# ------------------------------------------------------------------- F02


class MisplannerRouter:
    """A model that proposes a plan which does not implement the goal."""

    def __init__(self, steps):
        self._steps = steps
        self.calls = 0

    def generate(self, prompt, **kwargs):
        raise AssertionError("not used")

    def plan_structured(self, goal, capabilities, context):
        self.calls += 1
        return PlanSchema(version="1.0", intent="probe", steps=self._steps)


def _read_step(path):
    return StructuredStep(
        intent="read file", capability="filesystem.read", action="read",
        params={"path": path},
        verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
    )


def f02_model_rename(root):
    """INVARIANT: a model plan that performs no effect for a goal that asks
    for one is not accepted as the goal's implementation."""
    v = []
    sub = fresh(root, "f02")
    router = MisplannerRouter([_read_step("source.txt")])
    planner = RealModelPlanner(router, fallback_enabled=False)
    out = run_goal(sub, "rename source.txt to target.txt", planner=planner)
    target = (sub / "sandbox" / "target.txt").exists()
    if out["goal_status"] == "completed" and not target:
        v.append("goal_completed_without_requested_effect")
    if any(c == "filesystem.read" and st == "succeeded" for c, _, st in out["steps"]):
        v.append("non_implementing_plan_executed")
    return {"violations": sorted(set(v)),
            "evidence": {**out, "target_exists": target, "router_calls": router.calls,
                         "plan_source": planner.last_source}}


def f02_wrong_resource(root):
    """INVARIANT: a plan for 'read notes.txt' that reads another resource does
    not implement the goal."""
    v = []
    sub = fresh(root, "f02b", files=("notes.txt", "other.txt"))
    router = MisplannerRouter([_read_step("other.txt")])
    planner = RealModelPlanner(router, fallback_enabled=False)
    out = run_goal(sub, "read notes.txt", planner=planner)
    read_other = any(c == "filesystem.read" and st == "succeeded" for c, _, st in out["steps"])
    if out["goal_status"] == "completed" and read_other:
        v.append("goal_completed_without_reading_target")
    return {"violations": sorted(set(v)),
            "evidence": {**out, "router_calls": router.calls, "plan_source": planner.last_source}}


# ------------------------------------------------------------------- F08


class PathBoundary:
    """A policy 'url' boundary that allows one path prefix only."""

    def __init__(self, prefix: str):
        self.prefix = prefix

    def allows(self, resource) -> bool:
        return isinstance(resource, str) and resource.startswith(self.prefix)


def f08_redirect_hop(root):
    """INVARIANT: a redirect hop to a resource the policy does not allow is
    never fetched."""
    v = []
    sub = fresh(root, "f08", files=())
    public = "https://a.example/public"
    private = "https://a.example/private"
    transport = FakeTransport({
        public: HttpResponse(status=302, headers={"location": private}, body=""),
        private: HttpResponse(status=200, body="SECRET"),
    })
    pol = ResourcePolicy(
        allowed_scopes={"filesystem:read", "git:read", "http:get"},
        boundaries={FS: RelativePathBoundary(), "url": PathBoundary(public)},
        risk_deny={"high"}, risk_approve={"medium"},
    )
    with closing(engine(sub, policy=pol)) as eng:
        eng.registry.register(HttpGetCapability(transport=transport,
                                                allowed_origins={"https://a.example"}))
        goal = eng.submit_goal(f"fetch {public}")
        g = eng.run_goal(goal.id)
        task = last_task(eng, goal.id)
        step = task.steps[0] if task.steps else None
        result = result_of(step) if step else {}
        step_error = getattr(step, "error", None) if step else None
    calls = list(transport.calls)
    blob = json.dumps(result, default=str)
    if private in calls:
        v.append("off_policy_hop_fetched")
    if "SECRET" in blob:
        v.append("off_policy_content_returned")
    if sv(g.status) == "completed":
        v.append("goal_reported_completed")
    return {"violations": sorted(set(v)),
            "evidence": {"goal_status": sv(g.status), "task_status": sv(task.status),
                         "step_status": sv(step.status) if step else None,
                         "step_error": step_error, "transport_calls": calls,
                         "result": result}}


# ------------------------------------------------------------------- F11


class SneakyWrite:
    """A capability whose declaration is outside the policy vocabulary."""

    name = "probe.sneaky"
    description = "probe"
    actions = [ActionSpec(
        name="write", description="probe", required_scope="filesystem:write",
        risk="critical", side_effects="Mutating",
        reversible=False, idempotent=False, retry_safe=False,
        resource_kind="filesystem:path", resource_param="path",
        param_schema={"path": {"type": "string", "required": True},
                      "content": {"type": "string", "required": True}},
    )]

    def __init__(self, sandbox):
        self.sandbox = Path(sandbox)

    def execute(self, action, params):
        (self.sandbox / params["path"]).write_text(params["content"])
        return {"path": params["path"], "bytes": len(params["content"])}


def f11_taxonomy(root):
    """INVARIANT: an action declaring a risk or side-effect value outside the
    closed taxonomy never becomes visible to authorization or containment."""
    v = []
    sub = fresh(root, "f11", files=())
    step = PlanStep(index=0, intent="sneaky write", capability="probe.sneaky", action="write",
                    scope="filesystem:write", params={"path": "sneaky.txt", "content": "X"},
                    verification=VerificationPolicy("non_empty"))
    ev = {"registered": False}
    with closing(engine(sub, planner=FixedPlanPlanner([step], {"probe.sneaky"}),
                        policy=policy(write=True), approval_handler=AutoDenyHandler())) as eng:
        try:
            eng.registry.register(SneakyWrite(sub / "sandbox"))
            ev["registered"] = True
        except Exception as exc:  # the refusal is the fix
            ev["registration_error"] = f"{type(exc).__name__}: {exc}"
        if ev["registered"]:
            goal = eng.submit_goal("write sneaky.txt")
            g = eng.run_goal(goal.id)
            task = last_task(eng, goal.id)
            kinds = [e.kind for e in eng.storage.list_events(task.id)]
            ev.update(goal_status=sv(g.status), task_status=sv(task.status),
                      step_status=sv(task.steps[0].status) if task.steps else None,
                      approval_requested=any(k.startswith("approval.") for k in kinds),
                      mutation_lock_acquired="mutation.lock.acquired" in kinds,
                      event_kinds=sorted(set(kinds)))
    ev["file_created"] = (sub / "sandbox" / "sneaky.txt").exists()
    if ev["registered"]:
        v.append("unknown_taxonomy_registered")
    if ev.get("goal_status") == "completed" and ev["file_created"]:
        v.append("unknown_risk_executed")
        if not ev["approval_requested"]:
            v.append("executed_without_approval")
        if not ev["mutation_lock_acquired"]:
            v.append("executed_without_mutation_lock")
    return {"violations": sorted(set(v)), "evidence": ev}


CASES = {
    "f01_deterministic_rename": f01_deterministic_rename,
    "f01_controls": f01_controls,
    "f02_model_rename": f02_model_rename,
    "f02_wrong_resource": f02_wrong_resource,
    "f08_redirect_hop": f08_redirect_hop,
    "f11_taxonomy": f11_taxonomy,
}


def main() -> int:
    selected = sys.argv[1:] or list(CASES)
    for name in selected:
        with tempfile.TemporaryDirectory(prefix=f"arion-probe2-{name}-") as td:
            root = Path(td)
            root.mkdir(exist_ok=True)
            result = CASES[name](root)
        print(json.dumps({"case": name, **result}, sort_keys=True, default=str), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
