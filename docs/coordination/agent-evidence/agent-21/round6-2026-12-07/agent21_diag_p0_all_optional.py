"""Does a plan whose ONLY step is declared optional get reported COMPLETED when
that step actually succeeds?  Issue #78/#79 P0 says never.  Two spellings."""
import json, sys, tempfile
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
    def plan(self, goal_description, task_id, registry, context=None):
        import copy; return copy.deepcopy(self._steps)
    def required_capabilities(self, goal_description): return set(self._required)

def step(index, spelling):
    s = PlanStep(index=index, intent=f"read {PRESENT}", capability="filesystem.read",
                 action="read", scope="filesystem:read", params={"path": PRESENT},
                 verification=VerificationPolicy("schema_keys", {"keys": ["content"]}))
    if spelling == "required_false": s.required = False
    elif spelling == "optional_true": s.optional = True
    elif spelling == "both_false":   s.required = False; s.optional = False
    elif spelling == "conflict":     s.required = True;  s.optional = True
    return s

out = {}
for spelling in ("required", "required_false", "optional_true", "both_false", "conflict"):
    tmp = Path(tempfile.mkdtemp(prefix="p0-"))
    sandbox = tmp / "repo"; sandbox.mkdir(); (sandbox / PRESENT).write_text("payload", encoding="utf-8")
    steps = [step(0, spelling)]
    engine = build_engine(tmp / "arion.db", sandbox,
                          planner=FixedPlanner(steps, {s.capability for s in steps}),
                          model_config=OFFLINE)
    goal = engine.submit_goal(f"read {PRESENT}")
    r = engine.run_goal(goal.id)
    g = engine.goal_manager.get_goal(goal.id)
    hist = engine.goal_manager.task_history(goal.id)
    eps = []
    try: eps = engine.memory.list_episodes(goal_id=goal.id) if hasattr(engine, "memory") else []
    except Exception as e: eps = [f"episode-list-error {e!r}"]
    completed_events = [e.kind for e in engine.storage.list_events() if e.kind in ("task.completed", "goal.completed")]
    out[spelling] = {
        "step_fields": {"required": steps[0].required, "optional": steps[0].optional},
        "returned_status": r.status.value, "durable_goal_status": g.status.value,
        "blockers": [b.get("type") or b.get("key") for b in (r.blockers or [])],
        "task_statuses": [t.status.value for t in hist],
        "step_statuses": [[s.status.value for s in t.steps] for t in hist],
        "step_outcomes": [[getattr(s, "outcome", None) for s in t.steps] for t in hist],
        "persisted_steps": [len(t.steps) for t in hist],
        "completed_events": completed_events,
        "episodes": len(eps) if isinstance(eps, list) else eps,
        "progress_metadata_status": (g.progress_metadata or {}).get("status"),
    }
    engine.shutdown()
print(json.dumps({"probe": "P0 all-optional SUCCEEDS", "tree": str(tree), "cases": out}, indent=2, default=str))
