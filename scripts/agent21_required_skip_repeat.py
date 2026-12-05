"""Agent 21 diagnostic: what repeated `run_goal` does after REQUIRED work was
skipped, on a pinned candidate tree.

Answers the work-order question "do repeated calls manufacture progress or an
endless stream of failed tasks?" with durable, restart-separated evidence: every
iteration constructs a FRESH engine over the same SQLite database, so nothing is
carried in process memory.

Read-only. Usage:
  .venv/bin/python scripts/agent21_required_skip_repeat.py --pin /tmp/agent21-pr31 \
      [--calls 6] [--memory]
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

OFFLINE = SimpleNamespace(enabled=False, fallback_enabled=False, reflection_enabled=False)
ABSENT = "agent21-absent.txt"


def _pin(pin: str) -> None:
    resolved = str(Path(pin).resolve())
    sys.path[:] = [p for p in sys.path
                   if str(Path(p or ".").resolve()) != "/home/user/Arion"]
    if resolved in sys.path:
        sys.path.remove(resolved)
    sys.path.insert(0, resolved)
    for name in [m for m in sys.modules if m == "arion" or m.startswith("arion.")]:
        del sys.modules[name]


class FixedPlanner:
    """Replanning can never invent new work: the same skipped step every time."""

    last_source = "deterministic"
    last_transformation = None

    def __init__(self, steps, required):
        self._steps = steps
        self._required = set(required)

    def plan(self, goal_description, task_id, registry, context=None):
        return copy.deepcopy(self._steps)

    def required_capabilities(self, goal_description):
        return set(self._required)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pin", required=True)
    parser.add_argument("--calls", type=int, default=6)
    args = parser.parse_args(argv[1:])
    _pin(args.pin)

    import arion
    from arion.bootstrap import build_engine
    from arion.state.models import PlanStep, StepStatus, VerificationPolicy

    pinned = str(Path(args.pin).resolve())
    if not arion.__file__.startswith(pinned):
        print(json.dumps({"fatal": f"imported {arion.__file__}, expected {pinned}"}))
        return 3

    def skipped_step():
        step = PlanStep(
            index=0, intent=f"read {ABSENT}", capability="filesystem.read", action="read",
            scope="filesystem:read", params={"path": ABSENT},
            verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
        )
        step.status = StepStatus.SKIPPED
        step.skipped_reason = "prior failure (execution): not a file"
        step.guidance.append({
            "category": "step_skipped", "capability": step.capability, "action": "read",
            "resource": ABSENT, "guidance_id": "g_1", "episode_id": "ep_1",
            "reason": step.skipped_reason,
        })
        if "required" in {f.name for f in __import__("dataclasses").fields(PlanStep)}:
            step.required = True
        return step

    def planner():
        return FixedPlanner([skipped_step()], {"filesystem.read"})

    with tempfile.TemporaryDirectory(prefix="agent21-repeat-") as tmp:
        root = Path(tmp)
        sandbox = root / "sandbox"
        sandbox.mkdir()
        db = root / "state.db"

        engine = build_engine(db, sandbox, planner=planner(), model_config=OFFLINE)
        goal = engine.submit_goal(f"read {ABSENT}")
        first = engine.run_goal(goal.id)
        first_task_count = len(engine.goal_manager.task_history(goal.id))
        engine.close()

        iterations = []
        for i in range(args.calls):
            eng = build_engine(db, sandbox, planner=planner(), model_config=OFFLINE)
            try:
                returned = eng.run_goal(goal.id)
                result, goal_row = eng.goal_manager.evaluate(goal.id)
                tasks = eng.goal_manager.task_history(goal.id)
                episodes = []
                if getattr(eng, "memory", None) is not None:
                    from arion.memory.models import EpisodeFilter
                    episodes = [e.outcome for e in eng.memory.search_episodes(EpisodeFilter())]
                iterations.append({
                    "call": i + 1,
                    "returned_goal_status": returned.status.value,
                    "durable_goal_status": goal_row.status_value,
                    "goal_blockers": [b.get("key") or b.get("type")
                                      for b in (goal_row.blockers or [])],
                    "next_action": result.next_action,
                    "evidence_reason": (result.evidence or {}).get("reason"),
                    "required_skipped_steps": (result.evidence or {}).get("required_skipped_steps"),
                    "latest_verified_required_steps": (result.evidence or {}).get(
                        "latest_verified_required_steps"),
                    "task_count": len(tasks),
                    "task_statuses": [t.status.value for t in tasks],
                    "step_statuses": [[s.status.value for s in t.steps] for t in tasks],
                    "step_attempts": [[s.attempts for s in t.steps] for t in tasks],
                    "episode_outcomes": episodes,
                    "task_completed_events": sum(
                        1 for t in tasks
                        for e in eng.storage.list_events(t.id) if e.kind == "task.completed"),
                })
            finally:
                eng.close()

        print(json.dumps({
            "pinned_tree": pinned,
            "arion_file": arion.__file__,
            "first_call_returned_status": first.status.value,
            "first_call_task_count": first_task_count,
            "fresh_engine_calls": iterations,
            "task_count_series": [it["task_count"] for it in iterations],
            "returned_status_series": [it["returned_goal_status"] for it in iterations],
            "episode_outcome_series": [it["episode_outcomes"] for it in iterations],
        }, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
