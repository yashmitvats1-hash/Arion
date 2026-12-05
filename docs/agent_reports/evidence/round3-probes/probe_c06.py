"""Round 3 Agent 1 probe: does a plain successful HTTP 200 fetch still complete
the goal on each candidate tree? (test_c06_success_status_is_still_success)
Read-only diagnostic; prints task/goal state and the progress evidence.
"""
import importlib
import json
import sys
import tempfile
from pathlib import Path

repo = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(repo))
m = importlib.import_module("tests.test_round21_outcome_truth")

root = Path(tempfile.mkdtemp(prefix="c06probe-"))
engine, _ = m._engine(root, planner=m.FixedPlanner([m._http_step()], {"probe.http"}),
                      capabilities=[m.FakeHttp(200)])
try:
    goal = engine.submit_goal("fetch https://example.invalid/x")
    final = engine.run_goal(goal.id)
    tasks = engine.goal_manager.task_history(goal.id)
    out = {
        "tree": repo.name,
        "goal_status": final.status.value,
        "last_replan_reason": getattr(final, "last_replan_reason", None),
        "tasks": [
            {
                "id": t.id,
                "status": t.status.value,
                "error": t.error,
                "steps": [(s.index, s.status.value, s.error,
                           (s.verification.policy if s.verification else None)) for s in t.steps],
            }
            for t in tasks
        ],
        "event_kinds": m._kinds(engine) if hasattr(m, "_kinds") else None,
    }
    try:
        ev = m._events(engine)
        out["events"] = [(getattr(e, "kind", None), getattr(e, "success", None),
                          getattr(e, "detail", None)) for e in ev][-14:]
    except Exception as exc:
        out["events_error"] = repr(exc)
    try:
        pe = engine.progress_evaluator
        res = pe.evaluate(final, tasks)
        out["progress"] = {"status": res.status, "next_action": res.next_action,
                           "blockers": res.blockers, "evidence": res.evidence}
    except Exception as exc:
        out["progress_error"] = repr(exc)
    print(json.dumps(out, indent=1, default=str))
finally:
    engine.close()
