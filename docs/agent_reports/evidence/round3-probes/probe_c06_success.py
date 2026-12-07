"""HTTP 200 with the declared http_status_ok policy must still be a success.
Usage: python probe_c06_success.py <repo>"""
import importlib, sys, tempfile
from pathlib import Path
repo = Path(sys.argv[1]).resolve(); sys.path.insert(0, str(repo))
r21 = importlib.import_module("tests.test_round21_outcome_truth")
root = Path(tempfile.mkdtemp(prefix="c06ok-"))
engine, _ = r21._engine(root, planner=r21.FixedPlanner([r21._http_step()], {"probe.http"}), capabilities=[r21.FakeHttp(200)])
goal = engine.submit_goal("fetch https://example.invalid/x"); final = engine.run_goal(goal.id)
task = engine.goal_manager.task_history(goal.id)[-1]
print("goal:", final.status.value, "| task:", task.status.value)
for s in task.steps:
    print("   step", s.index, s.status.value, "| outcome:", getattr(s, "outcome", None), "| error:", (s.error or "")[:120])
print("   events:", [e.kind for e in engine.storage.list_events(task.id) if e.kind.startswith(("verification", "task.", "error"))])
engine.close()
