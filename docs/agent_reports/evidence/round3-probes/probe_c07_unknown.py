"""What does a tree record when the verification policy is unknown? Usage: python probe_c07_unknown.py <repo>"""
import importlib, sys, tempfile
from pathlib import Path
repo = Path(sys.argv[1]).resolve(); sys.path.insert(0, str(repo))
r22 = importlib.import_module("tests.test_round22_false_success_loop")
from arion.state.models import PlanStep, VerificationPolicy
step = PlanStep(index=0, intent="probe", capability="probe.plain", action="get",
                scope="filesystem:read", params={}, verification=VerificationPolicy("no_such_policy"), max_attempts=1)
root = Path(tempfile.mkdtemp(prefix="c07unk-"))
engine, _ = r22._engine(root, memory=True, planner=r22.FixedPlanner([step], {"probe.plain"}), capabilities=[r22.Plain()])
goal = engine.submit_goal("probe the plain tool"); final = engine.run_goal(goal.id)
task = engine.goal_manager.task_history(goal.id)[-1]
print("goal:", final.status.value, "| task:", task.status.value)
for s in task.steps:
    print("   step", s.index, s.status.value, "| outcome:", getattr(s, "outcome", None), "| error:", (s.error or "")[:100])
print("   events:", [e.kind for e in engine.storage.list_events(task.id)])
for e in engine.storage.list_events(task.id):
    if e.kind.startswith(("verification", "task.outcome", "error")):
        print("      ", e.kind, "->", str(e.detail)[:220])
eps = list(engine.memory.search_episodes(__import__("arion.memory.models", fromlist=["EpisodeFilter"]).EpisodeFilter()))
print("   episodes:", [(e.outcome, dict(e.verification or {})) for e in eps])
engine.close()
