"""Mechanism probe for R3-G01 / R3-G03. Usage: python probe_g01_g03.py <repo>"""
import importlib, sys, tempfile
from pathlib import Path
repo = Path(sys.argv[1]).resolve(); sys.path.insert(0, str(repo))
m = importlib.import_module("tests.test_round3_coordination_gates")
r21 = importlib.import_module("tests.test_round21_outcome_truth")

def show(tag, engine, goal, task, text):
    print(f"[{tag}] goal={goal.status.value} task={task.status.value} outcome={getattr(task,'outcome',None)!r}")
    for s in task.steps:
        print(f"    step {s.index} status={s.status.value} outcome={getattr(s,'outcome',None)!r} error={(s.error or '')[:70]!r}")
    print("    events:", [e.kind for e in engine.storage.list_events(task.id) if not e.kind.startswith(("step.","capability.","permission.checked"))])
    try:
        eps, refl, guid, bel = r21._knowledge(engine, text)
        print("    episodes:", [(e.outcome, dict(e.verification or {})) for e in eps])
        print("    guidance:", [(g.strategy, getattr(g,'capability',None), (g.text or '')[:60]) for g in guid])
        print("    beliefs:", [(b.statement[:70], round(b.confidence,3)) for b in bel])
    except Exception as exc:
        print("    knowledge read failed:", repr(exc))

# G01: only required step skipped, memory off
root = Path(tempfile.mkdtemp(prefix="g01probe-"))
planner = r21.FixedPlanner([m._skipped(m._read_step())], {"filesystem.read"})
engine, _ = r21._engine(root, memory=False, planner=planner)
goal = engine.submit_goal("read notes.txt"); engine.run_goal(goal.id)
task = engine.goal_manager.task_history(goal.id)[-1]
show("G01", engine, goal, task, "read notes.txt"); engine.close()

# G03: upstream wording
root = Path(tempfile.mkdtemp(prefix="g03probe-"))
step = m.PlanStep(index=0, intent="probe", capability="probe.upstream", action="get",
                  scope="filesystem:read", params={}, verification=m.VerificationPolicy("non_empty"), max_attempts=1)
engine, _ = r21._engine(root, planner=r21.FixedPlanner([step], {"probe.upstream"}), capabilities=[m._UpstreamWording()])
goal = engine.submit_goal("probe the upstream tool"); engine.run_goal(goal.id)
task = engine.goal_manager.task_history(goal.id)[-1]
show("G03", engine, goal, task, "probe the upstream tool"); engine.close()
