#!/usr/bin/env python3
"""Agent 3 - independent verification of claims previously made by code reading.

D4  consolidation never reaches planning
D9  planning-stage failures produce no episode
D10 verification strength (incl. verification.unverifiable) is ignored by
    reflector / guidance / deriver
Plus two greps: ARION_SANDBOX, world_monitor.observe callers.

ARION_REPO selects the checkout (default /home/user/Arion).
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = os.environ.get("ARION_REPO", "/home/user/Arion")
sys.path.insert(0, REPO)
sys.path.insert(0, str(Path(__file__).resolve().parent))

from arion.bootstrap import build_engine                                   # noqa: E402
from arion.cognition.deriver import DeterministicBeliefDeriver             # noqa: E402
from arion.cognition.state import CognitiveState                           # noqa: E402
from arion.cognition.store import SQLiteCognitiveStore                     # noqa: E402
from arion.memory.consolidation import MemoryConsolidator                  # noqa: E402
from arion.memory.guidance import DeterministicMemoryGuidance              # noqa: E402
from arion.memory.models import ContextBudget, Episode                     # noqa: E402
from arion.memory.reflector import DeterministicReflector                  # noqa: E402
from arion.memory.retrieval import MemoryRetriever, build_planning_context  # noqa: E402
from arion.memory.store import SQLiteMemoryStore                           # noqa: E402
from arion.state.models import new_id                                      # noqa: E402


def hdr(t):
    print("\n" + "=" * 78 + f"\n{t}\n" + "=" * 78)


def ep(i, *, outcome="completed", goal=None, unverifiable=False):
    return Episode(
        episode_id=new_id("ep"), task_id=f"task_{i}", goal_id=None,
        goal=goal or f"read project file number {i} for the quarterly report",
        plan_summary=[{"index": 0, "intent": "read", "capability": "filesystem.read",
                       "action": "read", "status": "succeeded", "params_keys": ["path"]}],
        actions=[{"capability": "filesystem.read", "action": "read",
                  "status": "succeeded", "attempts": 1}],
        resources=[{"step": 0, "capability": "filesystem.read", "action": "read",
                    "resource_kind": "filesystem:path", "resource": "notes.txt",
                    "resource_fingerprint": "fp", "resource_redacted": False,
                    "status": "succeeded"}],
        outcome=outcome,
        verification={"passed": [0], "failed": [], "policies": {"0": "non_empty"},
                      "unverifiable": [0] if unverifiable else []},
        failures=[], authorization={"denials": [], "approvals_required": False},
        recovery={"resumed": False}, tags=["filesystem.read", f"outcome:{outcome}"],
        importance=0.5, created_at=f"2026-01-01T00:00:{i:02d}+00:00",
        updated_at=f"2026-01-01T00:00:{i:02d}+00:00")


def d4():
    hdr("D4 - do ConsolidationRecords ever reach planning?")
    tmp = Path(tempfile.mkdtemp(prefix="arion-d4-"))
    mem = SQLiteMemoryStore(tmp / "m.db")
    cog = SQLiteCognitiveStore(tmp / "m.db")
    facade = CognitiveState(mem, cog, DeterministicBeliefDeriver())
    for i in range(4):
        e = mem.record_episode(ep(i, goal="summarize the quarterly revenue spreadsheet"))
        r = DeterministicReflector().reflect(e)
        mem.record_reflection(r)
        mem.link_reflection(e.episode_id, r.reflection_id)
    MemoryConsolidator(mem).consolidate(limit=100)
    cons = mem.list_consolidations(limit=20)
    print("consolidations in store:", [(c.consolidation_id[:12], c.category, c.count,
                                        c.merged_lesson[:60]) for c in cons])
    ctx = build_planning_context(MemoryRetriever(mem), "summarize the quarterly revenue spreadsheet",
                                 ContextBudget())
    print("PlanningContext fields:", sorted(ctx.__dict__.keys()))
    print("provenance keys       :", sorted(ctx.provenance.keys()))
    digest = ctx.digest() if hasattr(ctx, "digest") else ""
    text = str(digest)
    print("digest mentions a consolidation id / 'consolidation':",
          any(c.consolidation_id in text for c in cons) or "consolidation" in text.lower())
    before = len(cog.list_beliefs(limit=10000))
    facade.refresh_from_memory(limit=50)                      # production default
    after_default = len(cog.list_beliefs(limit=10000))
    facade.refresh_from_memory(limit=50, include_consolidations=True)
    after_true = len(cog.list_beliefs(limit=10000))
    print(f"beliefs: before={before} after refresh(default)={after_default} "
          f"after refresh(include_consolidations=True)={after_true}")
    cats = {}
    for b in cog.list_beliefs(limit=10000):
        cats[b.category] = cats.get(b.category, 0) + 1
    print("belief categories:", cats)
    mem.close(); cog.close()


def d9():
    hdr("D9 - do planning-stage failures produce an episode?")
    # (a) missing capability
    tmp = Path(tempfile.mkdtemp(prefix="arion-d9a-"))
    sb = tmp / "sb"; sb.mkdir()
    (sb / "notes.txt").write_text("x", encoding="utf-8")

    class NoReadPlanner:
        def required_capabilities(self, goal_description):
            return {"filesystem.write"}          # not registered in the sandbox engine

        def plan(self, goal_description, task_id, registry, context=None):
            raise AssertionError("planner must not be reached")

    e = build_engine(db_path=tmp / "e.db", sandbox_root=sb, planner=NoReadPlanner())
    g = e.submit_goal("read notes.txt", source="d9")
    g = e.run_goal(g.id, max_replans=1)
    tasks = e.storage.list_tasks()
    eps = [e.memory.get_episode_by_task(t.id) for t in tasks]
    print("(a) missing capability -> goal:", g.status.value, "| strategy:", g.strategy,
          "| blockers:", [(b.get("type") or b.get("key")) for b in (g.blockers or [])])
    print("    tasks:", [(t.id[:12], t.status.value) for t in tasks],
          "| episodes:", [x is not None for x in eps])
    e.shutdown()

    # (b) planner raises
    tmp = Path(tempfile.mkdtemp(prefix="arion-d9b-"))

    class RaisingPlanner:
        def required_capabilities(self, goal_description):
            return {"filesystem.read"}

        def plan(self, goal_description, task_id, registry, context=None):
            raise RuntimeError("planner exploded")

    e = build_engine(db_path=tmp / "e.db", sandbox_root=sb, planner=RaisingPlanner())
    t = e.execute_goal("read notes.txt", source="d9")
    x = e.memory.get_episode_by_task(t.id)
    print("(b) planner raises -> task:", t.status.value, "| error:", (t.error or "")[:50],
          "| episode:", None if x is None else (x.outcome, x.verification))
    e.shutdown()


def d10():
    hdr("D10 - does verification strength change reflection / guidance / beliefs?")
    tmp = Path(tempfile.mkdtemp(prefix="arion-d10-"))
    mem = SQLiteMemoryStore(tmp / "m.db")
    for n, (label, unver) in enumerate((("clean success", False),
                                        ("success with verification.unverifiable=[0]", True)), start=1):
        e = mem.record_episode(ep(n, unverifiable=unver))   # distinct task ids
        r = DeterministicReflector().reflect(e)
        g = DeterministicMemoryGuidance().build([e], [r])
        b = DeterministicBeliefDeriver().derive([e], [r], g)
        print(f"\n{label}:")
        print("  episode.verification :", e.verification)
        print("  reflection confidence:", r.confidence, "| lesson:", r.lesson)
        print("  guidance             :", [(x.category, x.resource) for x in g])
        print("  beliefs              :", [(x.category, x.statement, round(x.confidence, 3)) for x in b])
    mem.close()


def greps():
    hdr("GREPS")
    for pat in ("ARION_SANDBOX", r"\.observe(", "def learn", "learn_from_terminal_tasks"):
        out = subprocess.run(["grep", "-rn", pat, "arion", "scripts"], cwd=REPO,
                             capture_output=True, text=True).stdout.strip().splitlines()
        print(f"\n{pat!r}: {len(out)} hit(s)")
        for line in out[:12]:
            print("   ", line[:150])


if __name__ == "__main__":
    d4(); d9(); d10(); greps()
