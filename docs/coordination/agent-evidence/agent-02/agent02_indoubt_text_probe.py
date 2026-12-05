"""Agent 2 — does a capability that controls its ERROR TEXT become IN_DOUBT? (read-only)

Usage:
    PYTHONPATH=<tree> python agent02_indoubt_text_probe.py <tree>
The tree must contain ``tests/test_round21_outcome_truth.py`` (PR #30 gate module
or a copy).  The probe registers a read-only capability whose only failure is the
wording ``RuntimeError("upstream: recovery required for this request")``.  No
mutation is attempted and no recovery record exists, so an ``in_doubt`` outcome
can only come from the error text.
"""
import importlib
import json
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
r21 = importlib.import_module("tests.test_round21_outcome_truth")
from arion.capabilities.registry import ActionSpec  # noqa: E402
from arion.state.models import PlanStep, VerificationPolicy  # noqa: E402


class WordingCap:
    name = "probe.wording"
    description = "fails with recovery wording, no mutation attempted"
    actions = [ActionSpec(
        name="get", description="get", required_scope="filesystem:read", risk="low",
        side_effects="read_only", param_schema={},
        default_verification={"policy": "non_empty"})]

    def execute(self, action, params):
        raise RuntimeError("upstream: recovery required for this request")


step = PlanStep(index=0, intent="probe", capability="probe.wording", action="get",
                scope="filesystem:read", params={},
                verification=VerificationPolicy("non_empty"), max_attempts=1)
with tempfile.TemporaryDirectory() as td:
    engine, _ = r21._engine(Path(td), planner=r21.FixedPlanner([step], {"probe.wording"}),
                            capabilities=[WordingCap()])
    goal = engine.submit_goal("probe the upstream tool")
    final = engine.run_goal(goal.id)
    task = engine.goal_manager.task_history(goal.id)[-1]
    s = task.steps[0]
    out = {"tree": str(tree), "goal": final.status.value, "task": task.status.value,
           "step": s.status.value, "step_outcome_attr": getattr(s, "outcome", None),
           "error": (s.error or "")[:80],
           "events": sorted({e.kind for e in engine.storage.list_events(task.id)}),
           "recovery_records": (len(engine.recovery_store.list_recoveries(goal_id=goal.id))
                               if hasattr(engine, "recovery_store") else None)}
    try:
        from arion.state.outcome import step_outcome
        out["outcome.step_outcome"] = step_outcome(s).value
    except Exception as exc:  # noqa: BLE001 - module absent on PR #30
        out["outcome.step_outcome"] = f"n/a ({type(exc).__name__})"
    print(json.dumps(out))
    engine.close()
