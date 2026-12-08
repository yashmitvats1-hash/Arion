"""All-optional plan (optional=True spelling) that is REFUSED by P0: what happens
over bounded repeated invocations, and what does memory record?"""
import json, sys, tempfile, copy
from pathlib import Path
from types import SimpleNamespace
tree = Path(sys.argv[1]); sys.path.insert(0, str(tree))
import arion
assert arion.__file__.startswith(str(tree)), arion.__file__
from arion.bootstrap import build_engine
from arion.state.models import PlanStep, VerificationPolicy
OFFLINE = SimpleNamespace(enabled=False, fallback_enabled=False, reflection_enabled=False)
PRESENT = "agent21-present.txt"

class FixedPlanner:
    last_source = "deterministic"; last_transformation = None
    def __init__(self, steps, required): self._steps, self._required = steps, set(required)
    def plan(self, d, t, r, context=None): return copy.deepcopy(self._steps)
    def required_capabilities(self, d): return set(self._required)

def steps_for(n, spelling):
    out = []
    for i in range(n):
        s = PlanStep(index=i, intent=f"read {PRESENT}", capability="filesystem.read",
                     action="read", scope="filesystem:read", params={"path": PRESENT},
                     verification=VerificationPolicy("schema_keys", {"keys": ["content"]}))
        if spelling == "optional_true": s.optional = True
        else: s.required = False
        out.append(s)
    return out

report = {}
for spelling in ("optional_true", "required_false"):
    tmp = Path(tempfile.mkdtemp(prefix="p0s-")); sandbox = tmp / "repo"; sandbox.mkdir()
    (sandbox / PRESENT).write_text("payload", encoding="utf-8")
    steps = steps_for(2, spelling)
    engine = build_engine(tmp / "arion.db", sandbox,
                          planner=FixedPlanner(steps, {s.capability for s in steps}),
                          model_config=OFFLINE)
    goal = engine.submit_goal(f"read {PRESENT} twice")
    rows = []
    for i in range(6):
        r = engine.run_goal(goal.id)
        g = engine.goal_manager.get_goal(goal.id)
        h = engine.goal_manager.task_history(goal.id)
        rows.append({"invocation": i + 1, "returned": r.status.value, "durable": g.status.value,
                     "blockers": [b.get("type") or b.get("key") for b in (r.blockers or [])],
                     "tasks": len(h), "task_statuses": [t.status.value for t in h],
                     "persisted_steps": [len(t.steps) for t in h],
                     "planned": 2})
    eps = []
    try:
        for e in engine.memory.list_episodes(goal_id=goal.id):
            eps.append({k: str(getattr(e, k, None))[:60] for k in ("id", "outcome", "task_id", "goal_id", "valence", "polarity")})
    except Exception as exc:
        eps = [{"error": repr(exc)}]
    kinds = sorted({e.kind for e in engine.storage.list_events()})
    report[spelling] = {"series": rows, "episodes": eps, "event_kinds": kinds}
    engine.shutdown()
print(json.dumps({"probe": "P0-refusal-series", "tree": str(tree), "report": report}, indent=2, default=str))
