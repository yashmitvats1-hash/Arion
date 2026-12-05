"""Mechanism probe for R21-C03 (optional step). Usage: python probe_c03.py <repo>"""
import dataclasses, importlib, sys, tempfile
from pathlib import Path
repo = Path(sys.argv[1]).resolve(); sys.path.insert(0, str(repo))
r21 = importlib.import_module("tests.test_round21_outcome_truth")
from arion.state.models import PlanStep, VerificationPolicy
names = {f.name for f in dataclasses.fields(PlanStep)}
print("PlanStep optionality fields:", sorted(n for n in names if n in ("optional", "required")))
required = r21._read_step(0, path="present.txt")
optional = PlanStep(index=1, intent="read optional", capability="filesystem.read", action="read",
                    scope="filesystem:read", params={"path": "absent.txt"},
                    verification=VerificationPolicy("schema_keys", {"keys": ["content"]}))
if "optional" in names: optional.optional = True
elif "required" in names: optional.required = False
root = Path(tempfile.mkdtemp(prefix="c03probe-"))
planner = r21.FixedPlanner([required, r21._skipped(optional, "optional, not needed")], {"filesystem.read"})
engine, sandbox = r21._engine(root, planner=planner)
(sandbox / "present.txt").write_text("here", encoding="utf-8")
goal = engine.submit_goal("read present.txt and optionally absent.txt")
final = engine.run_goal(goal.id)
task = engine.goal_manager.task_history(goal.id)[-1]
print("goal:", final.status.value, "| task:", task.status.value, "| steps:", [s.status.value for s in task.steps])
eps, refl, guid, bel = r21._knowledge(engine, "read present.txt")
ep = next((e for e in eps if e.task_id == task.id), None)
print("episode:", ep.outcome if ep else None, "| verification:", dict(ep.verification or {}) if ep else None)
print("guidance:", [(getattr(g, "category", None), getattr(g, "capability", None), getattr(g, "resource", None), str(getattr(g, "recommendation", getattr(g, "text", "")))[:50]) for g in guid])
print("beliefs:", [(b.statement[:80], round(b.confidence, 3)) for b in bel])
engine.close()
