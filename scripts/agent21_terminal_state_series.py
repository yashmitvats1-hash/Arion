"""Agent 21 diagnostic: repeated `run_goal` over restarts for every unsuccessful
outcome class, on a pinned candidate tree.

Each iteration builds a FRESH engine over the same SQLite database, so nothing is
carried in process memory: this measures durable convergence (or the lack of it)
and whether repeated invocations manufacture tasks and episodes.

The scenario builders are imported from the Agent 21 probe module (loaded by file
path, so no `tests/conftest.py` can re-point `sys.path` at another tree).

Read-only. Usage:
  .venv/bin/python scripts/agent21_terminal_state_series.py <candidate-tree> [calls] [outcomes]
  # e.g. ... /tmp/agent21-pr31b 9
  #      ... /tmp/agent21-pr31b 6 optional_failure,optional_skip
"""
import importlib.util, json, os, sys, tempfile
from pathlib import Path

def pin(p):
    r = str(Path(p).resolve())
    sys.path[:] = [e for e in sys.path if str(Path(e or ".").resolve()) != "/home/user/Arion"]
    if r in sys.path: sys.path.remove(r)
    sys.path.insert(0, r)
    for m in [m for m in sys.modules if m == "arion" or m.startswith("arion.")]: del sys.modules[m]

tree = sys.argv[1]
calls = int(sys.argv[2]) if len(sys.argv) > 2 else 4
pin(tree)
import arion
spec = importlib.util.spec_from_file_location("probe", os.environ.get("AGENT21_PROBE", "/home/user/Arion/tests/test_agent21_30_terminal_state_proposal.py"))
probe = importlib.util.module_from_spec(spec); spec.loader.exec_module(probe)
DEFAULT_OUTCOMES = ("skip", "failure", "denial", "unverifiable")
outcomes = tuple(sys.argv[3].split(",")) if len(sys.argv) > 3 else DEFAULT_OUTCOMES
out = {"tree": tree, "arion": arion.__file__, "calls": calls, "scenarios": {}}
for outcome in outcomes:
    with tempfile.TemporaryDirectory(prefix="agent21-series-") as tmp:
        root = Path(tmp)
        db, sandbox, goal_id, task_id, steps = probe._scenario(root, outcome)
        probe._drive(db, sandbox, goal_id, task_id, "run_goal", steps)
        series = []
        for i in range(calls):
            with probe._reopen(db, sandbox, steps) as eng:
                returned = eng.run_goal(goal_id).status.value
                res, goal = eng.goal_manager.evaluate(goal_id)
                tasks = eng.goal_manager.task_history(goal_id)
                series.append({"call": i+1, "returned": returned,
                               "next_action": res.next_action,
                               "reason": (res.evidence or {}).get("reason"),
                               "task_count": len(tasks),
                               "task_statuses": [t.status.value for t in tasks],
                               "goal_blockers": [b.get("key") or b.get("type") for b in (goal.blockers or [])]})
        out["scenarios"][outcome] = {"after_drive": probe._durable(db, sandbox, goal_id, task_id, steps),
                                     "series": series}
print(json.dumps(out, indent=1, default=str))
