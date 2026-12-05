#!/usr/bin/env python3
"""Agent 3 - central question, end-to-end.

Can Arion incorrectly believe it completed a task, RETAIN that belief, and then
MAKE FUTURE DECISIONS based on it?

Runs the real composition root (build_engine) against a temp DB + sandbox.
A boundary denies exactly one resource ("secret.txt"). Nothing else is special.

Set ARION_REPO to the checkout to test (default: /home/user/Arion).
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

REPO = os.environ.get("ARION_REPO", "/home/user/Arion")
sys.path.insert(0, REPO)

from arion.bootstrap import build_engine                                  # noqa: E402
from arion.cognition.strategy import StrategySelector                     # noqa: E402
from arion.memory.guidance import DeterministicMemoryGuidance             # noqa: E402
from arion.memory.models import ContextBudget                             # noqa: E402
from arion.memory.retrieval import MemoryRetriever, build_planning_context  # noqa: E402
from arion.orchestration.authz import ResourcePolicy                      # noqa: E402
from arion.state.models import (PlanStep, StepStatus, Task, TaskStatus,   # noqa: E402
                                VerificationPolicy)

DENIED = "secret.txt"
GOAL = "read secret.txt"
OTHER = "read notes.txt"


class DenySecret:
    """A boundary that denies exactly one resource."""

    def allows(self, resource: str) -> bool:
        return resource != DENIED


def make_engine(tmp: Path):
    sb = tmp / "sb"
    sb.mkdir(exist_ok=True)
    (sb / DENIED).write_text("top secret", encoding="utf-8")
    (sb / "notes.txt").write_text("public notes", encoding="utf-8")
    policy = ResourcePolicy(
        allowed_scopes={"filesystem:read", "git:read"},
        boundaries={"filesystem:path": DenySecret()},
    )
    return build_engine(db_path=tmp / "e.db", sandbox_root=sb,
                        jsonl_log=tmp / "events.jsonl", policy=policy)


def steps_of(task):
    return [(s.index, s.capability, s.action, s.params.get("path"),
             s.status.value, (s.skipped_reason or "")[:40]) for s in task.steps]


def knowledge(engine, task_id):
    """Everything the system now 'knows' about one task."""
    mem, cog = engine.memory, engine.cognition.cognition
    ep = mem.get_episode_by_task(task_id)
    if ep is None:
        return {"episode": None}
    ref = mem.get_reflection(ep.reflection_id) if ep.reflection_id else None
    guidance = DeterministicMemoryGuidance().build([ep], [ref] if ref else [])
    return {
        "episode_outcome": ep.outcome,
        "episode_verification": ep.verification,
        "episode_resources": [(r.get("resource"), r.get("status")) for r in ep.resources],
        "reflection_confidence": ref.confidence if ref else None,
        "reflection_lesson": ref.lesson if ref else None,
        "guidance": [(g.category, g.capability, g.action, g.resource) for g in guidance],
    }


def semantic_beliefs(engine):
    return [(b.statement, round(b.confidence, 3))
            for b in engine.cognition.cognition.list_beliefs(category="semantic", limit=50)]


def outcome_rows(engine):
    return [(r["goal_id"][:14], r["plan_version"], r["strategy"], r["outcome"])
            for r in engine.cognition.cognition.list_strategy_outcomes(limit=50)]


def consolidations(engine):
    return [(c.category, c.count, c.merged_lesson[:90])
            for c in engine.memory.list_consolidations(limit=20)]


def event_kinds(engine):
    kinds = {}
    for e in engine.storage.list_events():
        kinds[e.kind] = kinds.get(e.kind, 0) + 1
    return kinds


def selector(engine, goal_text, guidance):
    cog = engine.cognition.cognition
    beliefs = cog.list_beliefs(limit=100)
    env = {"registered_capabilities": {"value": sorted(engine.registry.list())}}
    s = StrategySelector().select(goal_text, beliefs, env, guidance,
                                  previous_strategies=[], outcome_history=None)
    return s.name, s.description


def hdr(t):
    print("\n" + "=" * 78 + f"\n{t}\n" + "=" * 78)


def main():
    tmp = Path(tempfile.mkdtemp(prefix="arion-chain-"))
    engine = make_engine(tmp)

    # ---------------------------------------------------------------- A ----
    hdr("A. TASK-LEVEL CHAIN: same goal, four cycles (execute_goal)")
    for cycle in (1, 2, 3, 4):
        task = engine.execute_goal(GOAL, source="chain")
        k = knowledge(engine, task.id)
        print(f"\n--- cycle {cycle} ---")
        print("task            :", task.status.value, "| error:", (task.error or "")[:60])
        print("steps           :", steps_of(task))
        print("episode outcome :", k.get("episode_outcome"))
        print("verification    :", k.get("episode_verification"))
        print("resources       :", k.get("episode_resources"))
        print("reflection      :", k.get("reflection_confidence"), "|", k.get("reflection_lesson"))
        print("guidance        :", k.get("guidance"))
        print("semantic beliefs:", semantic_beliefs(engine))
    print("\nconsolidations  :", consolidations(engine))
    print("strategy outcomes:", outcome_rows(engine))

    # ---------------------------------------------------------------- B ----
    hdr("B. RESTART: does the false belief survive a full shutdown?")
    engine.shutdown()
    engine = make_engine(tmp)
    print("beliefs after restart:", semantic_beliefs(engine))
    task = engine.execute_goal(GOAL, source="chain-after-restart")
    k = knowledge(engine, task.id)
    print("cycle 5 task   :", task.status.value, "| steps:", steps_of(task))
    print("cycle 5 episode:", k.get("episode_outcome"), "| guidance:", k.get("guidance"))

    # ---------------------------------------------------------------- C ----
    hdr("C. FUTURE DECISION 1: does the false belief change STRATEGY?")
    ctx = build_planning_context(MemoryRetriever(engine.memory), GOAL, ContextBudget())
    print("selector with all beliefs   :", selector(engine, GOAL, list(ctx.guidance)))
    # The same state WITHOUT the earlier denial (a skip that was never preceded
    # by a denial of that resource) - built honestly in section D.

    # ---------------------------------------------------------------- D ----
    hdr("D. FUTURE DECISION 2: a skip with NO prior denial -> prefer + 'achievable'")
    tmp2 = Path(tempfile.mkdtemp(prefix="arion-chain2-"))
    e2 = make_engine(tmp2)
    # A task whose only step is SKIPPED (operator / rehydration / stale guidance).
    t = Task(id="t_skip", goal_id="g_skip", description=GOAL,
             status=TaskStatus.PLANNED,
             steps=[PlanStep(index=0, intent="read file", capability="filesystem.read",
                             action="read", scope="filesystem:read",
                             params={"path": DENIED},
                             verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
                             status=StepStatus.SKIPPED,
                             skipped_reason="no safe alternative per memory guidance")])
    e2.storage.save_task(t)
    out = e2.run_task(t.id)
    k = knowledge(e2, out.id)
    print("task            :", out.status.value, "| steps:", steps_of(out))
    print("episode outcome :", k.get("episode_outcome"))
    print("reflection      :", k.get("reflection_confidence"), "|", k.get("reflection_lesson"))
    print("guidance        :", k.get("guidance"))
    print("semantic beliefs:", semantic_beliefs(e2))

    ctx2 = build_planning_context(MemoryRetriever(e2.memory), GOAL, ContextBudget())
    print("selector for 'read secret.txt':", selector(e2, GOAL, list(ctx2.guidance)))
    ctx3 = build_planning_context(MemoryRetriever(e2.memory), OTHER, ContextBudget())
    print("selector for 'read notes.txt' :", selector(e2, OTHER, list(ctx3.guidance)))
    print("guidance retrieved for 'read notes.txt':",
          [(g.category, g.resource) for g in ctx3.guidance])

    # The REAL planner path: plan a DIFFERENT goal with that context.
    plan = e2.planner.plan(OTHER, "t_probe", e2.registry, ctx3)
    print("plan for 'read notes.txt' with the false lesson in context:",
          [(s.capability, s.action, s.params.get("path")) for s in plan])
    base = e2.planner.plan(OTHER, "t_probe", e2.registry, None)
    print("plan for 'read notes.txt' with NO context (baseline)       :",
          [(s.capability, s.action, s.params.get("path")) for s in base])

    # Execute the context-shaped plan through the real engine.
    t2 = Task(id="t_probe", goal_id="g_probe", description=OTHER,
              status=TaskStatus.PLANNED, steps=plan)
    e2.storage.save_task(t2)
    out2 = e2.run_task(t2.id)
    print("executing that plan:", out2.status.value, "| error:", (out2.error or "")[:70])
    print("steps              :", steps_of(out2))
    print("episode outcome    :", knowledge(e2, out2.id).get("episode_outcome"))

    # ---------------------------------------------------------------- E ----
    hdr("E. GOAL LOOP: submit_goal + run_goal (progress evaluator engaged)")
    tmp3 = Path(tempfile.mkdtemp(prefix="arion-chain3-"))
    e3 = make_engine(tmp3)
    for cycle in (1, 2):
        g = e3.submit_goal(GOAL, source="goal-loop")
        g = e3.run_goal(g.id, max_replans=2)
        tasks = [t for t in e3.storage.list_tasks() if t.goal_id == g.id]
        print(f"\n--- goal cycle {cycle} ---")
        print("goal status :", g.status.value, "| strategy:", g.strategy)
        print("blockers    :", [(b.get("type") or b.get("key"), (b.get("detail") or "")[:70])
                               for b in (g.blockers or [])])
        for t in tasks:
            print("task        :", t.id[:14], t.status.value, steps_of(t))
            print("episode     :", knowledge(e3, t.id).get("episode_outcome"))
        print("strategy outcomes:", outcome_rows(e3))
    print("\nevent kinds:", event_kinds(e3))
    print("consolidations:", consolidations(e3))

    # ---------------------------------------------------------------- F ----
    hdr("F. COMPOUNDING: a real failure + the false 'prefer' -> plan re-targeted onto a DENIED resource")
    tmp4 = Path(tempfile.mkdtemp(prefix="arion-chain4-"))
    e4 = make_engine(tmp4)
    seed = Task(id="t_seed", goal_id="g_seed", description=GOAL,
                status=TaskStatus.PLANNED,
                steps=[PlanStep(index=0, intent="read file", capability="filesystem.read",
                                action="read", scope="filesystem:read",
                                params={"path": DENIED},
                                verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
                                status=StepStatus.SKIPPED,
                                skipped_reason="no safe alternative per memory guidance")])
    e4.storage.save_task(seed)
    e4.run_task(seed.id)
    print("seeded false success on", DENIED, "-> guidance:",
          knowledge(e4, seed.id).get("guidance"))
    # notes.txt legitimately disappears (deleted by someone else).
    (tmp4 / "sb" / "notes.txt").unlink()
    for cycle in (1, 2, 3):
        t = e4.execute_goal(OTHER, source="compound")
        k = knowledge(e4, t.id)
        print(f"\n--- 'read notes.txt' cycle {cycle} ---")
        print("task      :", t.status.value, "| error:", (t.error or "")[:64])
        print("steps     :", steps_of(t))
        print("episode   :", k.get("episode_outcome"), "| guidance:", k.get("guidance"))
        print("beliefs   :", semantic_beliefs(e4))
    ctx4 = build_planning_context(MemoryRetriever(e4.memory), OTHER, ContextBudget())
    print("\nguidance retrieved for 'read notes.txt' at the end:",
          [(g.category, g.resource) for g in ctx4.guidance])

    # ---------------------------------------------------------------- G ----
    hdr("G. FUTURE DECISION 3: the false 'succeeded' strategy outcome drives the preference layer")
    rows = e3.cognition.cognition.list_strategy_outcomes(limit=50)
    print("outcome rows:", rows)
    if rows:
        beliefs3 = e3.cognition.cognition.list_beliefs(limit=100)
        env3 = {"registered_capabilities": {"value": sorted(e3.registry.list())}}
        for goal_text in ("read secret.txt and summarize it", "read secret.txt"):
            st = StrategySelector().select(goal_text, beliefs3, env3, guidance=[],
                                           previous_strategies=[], outcome_history=rows)
            print(f"selector({goal_text!r}, no guidance) ->", st.name, "|", st.description)
            st2 = StrategySelector().select(goal_text, beliefs3, env3, guidance=[],
                                            previous_strategies=[], outcome_history=None)
            print(f"   without outcome history               ->", st2.name)

    # ---------------------------------------------------------------- H ----
    hdr("H. WHY the semantic beliefs do not reach the selector (new finding)")
    from arion.cognition.strategy import _goal_related
    for goal_text, stmt in (
        ("read secret.txt", "filesystem.read/read on 'secret.txt' is achievable"),
        ("read secret.txt", "filesystem.read/read on 'secret.txt' is not permitted by current policy"),
        ("is the current policy file readable", "filesystem.read/read on 'secret.txt' is achievable"),
    ):
        print(f"_goal_related({goal_text!r}, {stmt!r}) ->", _goal_related(goal_text, stmt))

    engine.shutdown()
    e2.shutdown()
    e3.shutdown()
    e4.shutdown()


if __name__ == "__main__":
    main()
