"""Round 3 Agent 1 probe: does a goal whose required work keeps failing or is
kept skipped reach a durable terminal state, or does it livelock?
Calls run_goal repeatedly (each call is an operator/agent re-invocation).
"""
import importlib, json, sys, tempfile
from pathlib import Path
repo = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(repo))
m = importlib.import_module("tests.test_round21_outcome_truth")
root = Path(tempfile.mkdtemp(prefix="loopprobe-"))
engine, _ = m._engine(root)
out = {"tree": repo.name, "cycles": []}
try:
    goal = engine.submit_goal("read notes.txt")
    for i in range(6):
        final = engine.run_goal(goal.id)
        tasks = engine.goal_manager.task_history(goal.id)
        out["cycles"].append({
            "call": i + 1,
            "goal_status": final.status.value,
            "blockers": m._blockers(final),
            "n_tasks": len(tasks),
            "last_task": [(s.index, s.status.value) for s in tasks[-1].steps],
            "last_task_status": tasks[-1].status.value,
        })
        if final.status.value in ("completed", "blocked", "failed", "cancelled"):
            break
    episodes, reflections, guidance, beliefs = m._knowledge(engine, "read notes.txt")
    out["n_episodes"] = len(episodes)
    out["episode_outcomes"] = [e.outcome for e in episodes]
    out["beliefs"] = [(b.confidence, b.statement[:120]) for b in beliefs]
    print(json.dumps(out, indent=1, default=str))
finally:
    engine.close()
