"""Round 3 Agent 1 probe: what does each candidate tree do with a required step
that is durably non-terminal after a concurrent hard crash?

Read-only: imports the Round 2.2 test helpers that were copied into the
candidate worktree and prints the observable outcome. No branch is modified.
"""
import importlib
import json
import sys
import tempfile
from pathlib import Path

repo = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(repo))
m = importlib.import_module("tests.test_round22_false_success_loop")

root = Path(tempfile.mkdtemp(prefix="c08probe-"))
engine, storage, capability, task_id, goal_id = m._resume_after_concurrent_crash(root)
try:
    m._expire_leases(engine, goal_id)
    task = engine.run_task(task_id)
    out = {
        "tree": repo.name,
        "task_status": task.status.value,
        "task_error": task.error,
        "steps": [(s.index, s.status.value) for s in task.steps],
        "slow_executed_after_resume": "slow" in capability.calls,
        "capability_calls": list(capability.calls),
        "step1_result": task.steps[1].result,
        "step1_error": task.steps[1].error,
        "event_kinds": m._kinds(engine, task.id),
    }
    try:
        episodes, guidance, beliefs = m._knowledge(engine, "probe both")
        out["episodes"] = [(e.outcome, getattr(e, "verification", None)) for e in episodes]
        out["guidance"] = [(getattr(g, "category", None), getattr(g, "statement", None) or getattr(g, "text", None) or getattr(g, "recommendation", None) or repr(g)) for g in guidance]
        out["beliefs"] = [(getattr(b, "statement", None) or getattr(b, "text", None) or repr(b), getattr(b, "confidence", None)) for b in beliefs]
    except Exception as exc:  # knowledge read is diagnostic only
        out["knowledge_error"] = repr(exc)
    print(json.dumps(out, indent=1, default=str))
finally:
    engine.close()
