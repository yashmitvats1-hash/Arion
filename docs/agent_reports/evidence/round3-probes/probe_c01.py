"""Round 3 Agent 1 probe: knowledge footprint of SKIPPED required work
(case 1: cycle 1 the read really fails, cycle 2 memory guidance skips it).
Read-only diagnostic across candidate trees.
"""
import importlib
import json
import sys
import tempfile
from pathlib import Path

repo = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(repo))
m = importlib.import_module("tests.test_round21_outcome_truth")

root = Path(tempfile.mkdtemp(prefix="c01probe-"))
engine, _ = m._engine(root)
try:
    goal = engine.submit_goal("read notes.txt")
    engine.run_goal(goal.id)          # cycle 1: the read really fails
    final = engine.run_goal(goal.id)  # cycle 2: memory guidance skips it
    tasks = engine.goal_manager.task_history(goal.id)
    out = {
        "tree": repo.name,
        "goal_status": final.status.value,
        "blockers": m._blockers(final),
        "n_tasks": len(tasks),
        "tasks": [
            {"status": t.status.value, "error": t.error,
             "steps": [(s.index, s.status.value, s.skipped_reason, s.error) for s in t.steps]}
            for t in tasks
        ],
    }
    episodes, reflections, guidance, beliefs = m._knowledge(engine, "read notes.txt")
    out["episodes"] = [
        {"task_id": e.task_id, "outcome": e.outcome, "verification": e.verification,
         "failures": e.failures}
        for e in episodes
    ]
    out["reflections"] = [
        {"episode_id": r.episode_id, "lesson": r.lesson, "recommendation": r.recommendation}
        for r in reflections
    ]
    out["guidance"] = [
        {"episode_id": g.episode_id, "category": g.category,
         "capability": g.capability, "action": g.action, "resource": g.resource,
         "strategy": getattr(g, "strategy", None), "importance": g.importance}
        for g in guidance
    ]
    out["beliefs"] = [
        {"statement": b.statement, "confidence": b.confidence, "category": b.category,
         "provenance": b.provenance}
        for b in beliefs
    ]
    print(json.dumps(out, indent=1, default=str))
finally:
    engine.close()
