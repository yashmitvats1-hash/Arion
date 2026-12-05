"""Evidence probe: what does a denied-then-skipped goal leave behind?

Run from the root of the tree under review:
    python /tmp/probe_chain.py
"""
import sys, tempfile, pathlib, json

from arion.bootstrap import build_engine
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.memory.retrieval import MemoryRetriever, build_planning_context

GOAL = "read README.md"


class DenyReadmeBoundary:
    """Allows every relative path except README.md (a policy denial)."""

    def allows(self, resource: str) -> bool:
        return resource != "README.md"


def main():
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="arion-probe-"))
    sandbox = tmp / "sandbox"
    sandbox.mkdir()
    (sandbox / "README.md").write_text("hello\n")
    (sandbox / "notes.txt").write_text("notes\n")
    db = tmp / "arion.db"
    engine = build_engine(
        db, sandbox,
        policy=ResourcePolicy(
            allowed_scopes={"filesystem:read"},
            boundaries={"filesystem:path": DenyReadmeBoundary()},
        ),
    )
    out = {}
    try:
        goal = engine.submit_goal(GOAL)
        runs = []
        for cycle in (1, 2):
            g = engine.run_goal(goal.id)
            tasks = [t for t in engine.storage.list_tasks() if t.goal_id == goal.id]
            t = tasks[-1]
            runs.append({
                "cycle": cycle,
                "goal_status": g.status,
                "goal_progress": getattr(g, "progress", None),
                "goal_strategy": getattr(g, "strategy", None),
                "task_status": t.status.value,
                "task_plan_version": t.plan_version,
                "steps": [(s.capability, s.action, s.status.value) for s in t.steps],
            })
        out["runs"] = runs
        out["strategy_outcomes"] = [
            {k: r.get(k) for k in ("goal_id", "plan_version", "strategy", "outcome", "reason")}
            for r in engine.goal_manager.strategy_outcomes(limit=50)
        ]
        ep = engine.memory.get_episode_by_task(
            [t for t in engine.storage.list_tasks() if t.goal_id == goal.id][-1].id)
        out["episode"] = None if ep is None else {
            "outcome": ep.outcome,
            "tags": ep.tags,
            "verification": ep.verification,
            "resources": ep.resources,
        }
        refl = engine.memory.get_reflection(ep.reflection_id) if ep and ep.reflection_id else None
        out["reflection"] = None if refl is None else {
            "confidence": refl.confidence,
            "lesson": refl.lesson,
            "recommendation": refl.recommendation,
        }
        out["beliefs"] = [
            (b.category, b.statement, round(b.confidence, 3))
            for b in engine.cognition.cognition.list_beliefs(limit=200)
        ]
        ctx = build_planning_context(MemoryRetriever(engine.memory), GOAL)
        out["next_planning_guidance"] = [
            (g.category, g.capability, g.action, g.resource, g.reason)
            for g in ctx.guidance
        ]
        out["events"] = [
            (e.kind, e.detail if e.kind in ("task.completed", "goal.evaluated", "goal.state.changed") else None)
            for e in engine.storage.list_events()
            if e.kind.startswith(("task.", "goal.", "step.", "strategy."))
        ]
    finally:
        engine.shutdown()
    print(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
