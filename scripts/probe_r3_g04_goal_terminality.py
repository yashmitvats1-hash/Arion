"""R3-G04 probe: does refused required work terminate the goal?

Runs one goal whose only required read is refused by policy and calls
``run_goal`` five times, printing the goal status and the number of tasks
created by each call.

    PYTHONPATH=. python3 scripts/probe_r3_g04_goal_terminality.py

Exit code 1 = defect present (more than one task created, or the goal never
reaches a durable non-active terminal state).
Exit code 0 = refused work terminates the goal and creates no further work.
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.registry import CapabilityRegistry
from arion.cognition.goals import GoalManager
from arion.cognition.progress import DeterministicProgressEvaluator
from arion.cognition.store import SQLiteCognitiveStore
from arion.cognition.strategy import StrategySelector
from arion.cognition.world_state import WorldStateMonitor
from arion.intelligence.planner import DeterministicPlanner
from arion.intelligence.router import DeterministicRouter
from arion.memory.reflector import DeterministicReflector
from arion.memory.store import SQLiteMemoryStore
from arion.observability.events import EventLogger
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.orchestration.engine import ArionEngine
from arion.state.store import SQLiteStorage

CALLS = 5


def main() -> int:
    root = Path(tempfile.mkdtemp(prefix="r3g04-"))
    sandbox = root / "repo"
    sandbox.mkdir()
    (sandbox / "README.md").write_text("hello", encoding="utf-8")
    db = root / "probe.db"

    storage = SQLiteStorage(db)
    registry = CapabilityRegistry()
    registry.register(FilesystemReadCapability(sandbox))
    events = EventLogger(sinks=[storage])
    planner = DeterministicPlanner()
    cognitive = SQLiteCognitiveStore(db)
    monitor = WorldStateMonitor(cognitive, sink=events)
    monitor.observe("registered_capabilities", sorted(registry.list()), source="system")
    goal_manager = GoalManager(
        storage=storage,
        cognitive_store=cognitive,
        events=events,
        strategy_selector=StrategySelector(),
        progress_evaluator=DeterministicProgressEvaluator(),
        world_monitor=monitor,
    )
    memory = SQLiteMemoryStore(db)
    engine = ArionEngine(
        storage=storage,
        registry=registry,
        planner=planner,
        router=DeterministicRouter(planner),
        events=events,
        # The refusal: no scope at all, but a valid boundary.
        policy=ResourcePolicy(
            allowed_scopes=set(),
            boundaries={"filesystem:path": RelativePathBoundary()},
        ),
        goal_manager=goal_manager,
        world_monitor=monitor,
        strategy_selector=StrategySelector(),
        memory=memory,
        reflector=DeterministicReflector(),
    )

    goal = engine.submit_goal("read README.md")
    rows = []
    for index in range(CALLS):
        result = engine.run_goal(goal.id)
        history = goal_manager.task_history(goal.id)
        rows.append({
            "call": index,
            "goal_status": result.status.value,
            "durable_goal_status": goal_manager.get_goal(goal.id).status.value,
            "tasks_created": len(history),
            "task_statuses": [task.status.value for task in history],
            "blockers": [b.get("type") for b in (result.blockers or [])],
        })
    engine.shutdown()

    print(json.dumps(rows, indent=2))
    tasks = rows[-1]["tasks_created"]
    terminal = rows[-1]["durable_goal_status"] != "active"
    print(f"\nRESULT: tasks_created={tasks} terminal_goal={terminal}", file=sys.stderr)
    return 0 if tasks <= 1 and terminal else 1


if __name__ == "__main__":
    sys.exit(main())
