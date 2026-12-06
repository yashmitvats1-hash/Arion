"""Does pre-planning (`engine._plan_for_goal`) before `run_goal` change the durable
terminal state recorded by invocation 1? Frozen pin 5c505a41."""
import importlib.util, tempfile
from pathlib import Path
import sys
def load(name, path):
    import importlib.util as iu
    spec = iu.spec_from_file_location(name, path)
    m = iu.module_from_spec(spec); sys.modules[name]=m; spec.loader.exec_module(m); return m
P = load("agent21_probe64", "/tmp/agent21-probe/terminal-state-probe-64.py")

def run(outcome, preplan):
    with tempfile.TemporaryDirectory(prefix="agent21-entry-") as td:
        root = Path(td); sandbox = root/"sandbox"; sandbox.mkdir()
        (sandbox/P.PRESENT).write_text("agent21 payload", encoding="utf-8")
        db = root/"state.db"
        steps = P.AGREEMENT_SCENARIOS[outcome]()
        eng = P.build_engine(db, sandbox, planner=P.FixedPlanner(steps, {s.capability for s in steps}), model_config=P.OFFLINE)
        goal = eng.submit_goal(f"{steps[0].action} {steps[0].params['path']}")
        if preplan:
            task = eng._plan_for_goal(goal.id); task_id = task.id
        r1 = eng.run_goal(goal.id).status.value
        if not preplan:
            task_id = eng.goal_manager.task_history(goal.id)[0].id
        eng.close()
        with P._reopen(db, sandbox, steps) as e:
            g = e.goal_manager.get_goal(goal.id); t = e.storage.load_task(task_id)
            tasks = e.goal_manager.task_history(goal.id)
            print(f"{outcome:13s} preplan={str(preplan):5s} inv1 returned={r1:9s} durable_goal={g.status_value:8s} blockers={[b.get('key') or b.get('type') for b in (g.blockers or [])]} task={t.status.value:9s} steps={[s.status.value for s in t.steps]} task_count={len(tasks)}")
        with P._reopen(db, sandbox, steps) as e:
            r2 = e.run_goal(goal.id).status.value
        with P._reopen(db, sandbox, steps) as e:
            g = e.goal_manager.get_goal(goal.id); tasks = e.goal_manager.task_history(goal.id)
            print(f"{'':13s} {'':12s} inv2 returned={r2:9s} durable_goal={g.status_value:8s} blockers={[b.get('key') or b.get('type') for b in (g.blockers or [])]} task_count={len(tasks)}")

for outcome in ("skip","failure","denial","unverifiable"):
    for preplan in (True, False):
        run(outcome, preplan)
