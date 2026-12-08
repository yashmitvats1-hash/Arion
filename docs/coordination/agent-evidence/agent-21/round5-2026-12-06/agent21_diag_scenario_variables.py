"""Controlled 2x2: does the terminal state after ONE run_goal depend on the goal
DESCRIPTION or on the sandbox CONTENTS? (Agent 21, round 5, frozen pin.)"""
import importlib.util, sys, tempfile
from pathlib import Path
def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); sys.modules[name]=m; spec.loader.exec_module(m); return m
P = load("agent21_probe64", "/tmp/agent21-probe/terminal-state-probe-64.py")
from arion.bootstrap import build_engine

SPECIFIC = "read agent21-absent.txt"
MIXED = P.MIXED_GOAL

def run(description, extra_file, outcome="skip"):
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        steps = P.AGREEMENT_SCENARIOS[outcome]()
        sandbox = root/"sandbox"; sandbox.mkdir()
        (sandbox/P.PRESENT).write_text("agent21 payload", encoding="utf-8")
        if extra_file:
            (sandbox/"agent21-second.txt").write_text("agent21 second payload", encoding="utf-8")
        db = root/"state.db"
        planner = P.FixedPlanner(steps, {s.capability for s in steps})
        eng = build_engine(db, sandbox, planner=planner, model_config=P.OFFLINE)
        goal = eng.submit_goal(description)
        task = eng._plan_for_goal(goal.id)
        eng.close()
        with P._reopen(db, sandbox, steps) as e:
            e.run_goal(goal.id)                     # invocation 1
        with P._reopen(db, sandbox, steps) as e:    # pure durable read
            g = e.goal_manager.get_goal(goal.id)
            t = e.storage.load_task(task.id)
            r1 = (g.status_value, [b.get("key") or b.get("type") for b in (g.blockers or [])], t.status.value)
        with P._reopen(db, sandbox, steps) as e:
            e.run_goal(goal.id)                     # invocation 2
        with P._reopen(db, sandbox, steps) as e:
            g = e.goal_manager.get_goal(goal.id)
            tasks = e.goal_manager.task_history(goal.id)
            r2 = (g.status_value, [b.get("key") or b.get("type") for b in (g.blockers or [])], len(tasks))
        return r1, r2

for outcome in ("skip","failure","denial","unverifiable"):
    for desc, label in ((SPECIFIC,"specific"),(MIXED,"MIXED_GOAL")):
        for extra in (False,True):
            r1,r2 = run(desc, extra, outcome)
            print(f"{outcome:13s} desc={label:11s} extra_file={str(extra):5s} | after 1 call: goal={r1[0]:9s} blockers={r1[1]} task={r1[2]:9s} | after 2 calls: goal={r2[0]:9s} blockers={r2[1]} tasks={r2[2]}")
