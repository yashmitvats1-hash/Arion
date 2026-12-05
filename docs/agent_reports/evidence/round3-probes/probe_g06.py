"""Mechanism probe for R3-G06: how does a tree treat an interrupted step whose
ActionSpec declares nothing? Usage: python probe_g06.py <repo>"""
import importlib, json, subprocess, sys, tempfile
from pathlib import Path
repo = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(repo))
m = importlib.import_module("tests.test_round3_coordination_gates")
r22 = importlib.import_module("tests.test_round22_false_success_loop")
root = Path(tempfile.mkdtemp(prefix="g06probe-"))
child = subprocess.run([sys.executable, "-c", m._UNDECLARED_CHILD.format(repo=str(repo), root=str(root))],
                       capture_output=True, text=True, timeout=120, cwd=str(repo))
print("child rc:", child.returncode, "| effects after crash:", m._effect_lines(root))
task_id = (root / "task-id.txt").read_text(); goal_id = (root / "goal-id.txt").read_text()
print("durable after crash:", r22._durable_steps(root / "r21.db", task_id))
cap = m._UndeclaredEffect(root, die=False)
engine, storage = m._concurrent_engine(root, cap, m.FixedPlanner(m._undeclared_steps(), {"probe.undeclared"}))
r22._expire_leases(engine, goal_id)
task = engine.run_task(task_id)
print("after resume: task", task.status.value, "| outcome:", getattr(task, "outcome", None))
for s in task.steps:
    print("   step", s.index, s.status.value, "| outcome:", getattr(s, "outcome", None), "| error:", (s.error or "")[:90])
print("effects after resume:", m._effect_lines(root), "| capability calls:", cap.calls)
print("events:", [e.kind for e in storage.list_events(task.id)])
try:
    eps = engine.memory_store.list_episodes(task_id=task.id) if hasattr(engine, "memory_store") else []
    for e in eps:
        print("episode:", e.outcome, json.dumps(e.verification, default=str)[:200])
except Exception as exc:
    print("episode read failed:", exc)
engine.close()
