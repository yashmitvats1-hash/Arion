"""Agent 21 round 5: does the durable terminal state after invocation 1 depend on
WHETHER the invoking engine is the one that planned the goal (same process) or a
freshly restarted one? Frozen pin 5c505a41."""
import importlib.util, json, sys, tempfile
from pathlib import Path
def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); sys.modules[name]=m; spec.loader.exec_module(m); return m
P = load("agent21_probe64", "/tmp/agent21-probe/terminal-state-probe-64.py")

def read(db, sandbox, steps, goal_id, task_id):
    with P._reopen(db, sandbox, steps) as e:
        g = e.goal_manager.get_goal(goal_id)
        t = e.storage.load_task(task_id)
        return {"goal_status": g.status_value,
                "goal_blockers": [b.get("key") or b.get("type") for b in (g.blockers or [])],
                "task_status": t.status.value,
                "step_statuses": [s.status.value for s in t.steps]}

out = {}
for outcome in ("skip", "failure", "denial", "unverifiable"):
    row = {}
    for mode in ("same_engine", "restarted_engine"):
        with tempfile.TemporaryDirectory(prefix="agent21-rs-") as td:
            root = Path(td)
            steps = P.AGREEMENT_SCENARIOS[outcome]()
            sandbox = root/"sandbox"; sandbox.mkdir()
            (sandbox/P.PRESENT).write_text("agent21 payload", encoding="utf-8")
            db = root/"state.db"
            planner = P.FixedPlanner(steps, {s.capability for s in steps})
            eng = P.build_engine(db, sandbox, planner=planner, model_config=P.OFFLINE)
            goal = eng.submit_goal(f"{steps[0].action} {steps[0].params['path']}")
            task = eng._plan_for_goal(goal.id)
            if mode == "same_engine":
                returned = eng.run_goal(goal.id).status.value   # invocation 1 in the planning engine
                eng.close()
            else:
                eng.close()
                with P._reopen(db, sandbox, steps) as e2:
                    returned = e2.run_goal(goal.id).status.value  # invocation 1 after a restart
            after1 = read(db, sandbox, steps, goal.id, task.id)
            with P._reopen(db, sandbox, steps) as e3:
                returned2 = e3.run_goal(goal.id).status.value     # invocation 2
            after2 = read(db, sandbox, steps, goal.id, task.id)
            row[mode] = {"invocation1_returned": returned, "durable_after_1": after1,
                         "invocation2_returned": returned2, "durable_after_2": after2}
    out[outcome] = row
print(json.dumps(out, indent=1, default=str))
