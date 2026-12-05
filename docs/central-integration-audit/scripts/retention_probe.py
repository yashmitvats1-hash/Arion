"""Measure what the strategy selector and the planner can still see after N tasks."""
import json, sys, tempfile
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from arion.bootstrap import build_engine

OFFLINE = SimpleNamespace(enabled=False, fallback_enabled=False, reflection_enabled=False)
N = int(sys.argv[1]) if len(sys.argv) > 1 else 250

with tempfile.TemporaryDirectory(prefix="arion-retention-") as td:
    root = Path(td); (root / "sandbox").mkdir()
    for i in range(N):
        (root / "sandbox" / f"f{i}.txt").write_text("x", encoding="utf-8")
    with closing(build_engine(root / "arion.db", root / "sandbox", model_config=OFFLINE)) as eng:
        for i in range(N):
            g = eng.submit_goal(f"read f{i}.txt")
            eng.run_goal(g.id)
        window = eng.cognition.cognition.list_beliefs(limit=100)
        cats = {}
        for b in window:
            cats[b.category] = cats.get(b.category, 0) + 1
        total = eng.cognition.cognition.count_beliefs()
        sem = eng.cognition.cognition.list_beliefs(category="semantic", limit=10000)
        # what the planner would retrieve for the FIRST goal's tokens now
        from arion.memory.retrieval import MemoryRetriever, build_planning_context
        from arion.memory.models import ContextBudget
        ctx = build_planning_context(MemoryRetriever(eng.memory), "read f0.txt", ContextBudget(),
                                     capabilities={"filesystem.read"})
        retrieved = [e.goal for e in ctx.episodes]
        print(json.dumps({
            "tasks": N,
            "beliefs_total": total,
            "strategy_window_100": cats,
            "semantic_beliefs_total": len(sem),
            "f0_achievable_belief_in_window": any("'f0.txt' is achievable" in b.statement for b in window),
            "f0_achievable_belief_exists": any("'f0.txt' is achievable" in b.statement for b in sem),
            "episodes_total": len(eng.memory.list_recent(limit=10000)),
            "retrieved_for_f0": retrieved,
            "f0_episode_retrieved": any("f0.txt" in g for g in retrieved),
        }, indent=1))
