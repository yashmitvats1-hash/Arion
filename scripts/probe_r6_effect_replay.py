"""Round 6 / Agent 6 probe: does a COMPLETED, VERIFIED external effect replay
after the goal replans (Issue #79 P0, Agent 25's five triggers)?

Trigger used here: a later step in the same plan fails, the goal replans, and
the replanned plan repeats the append that already succeeded.

    PYTHONPATH=. python3 scripts/probe_r6_effect_replay.py
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

from arion.capabilities.append import FilesystemAppendCapability
from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.registry import CapabilityRegistry
from arion.cognition.goals import GoalManager
from arion.cognition.progress import DeterministicProgressEvaluator
from arion.cognition.store import SQLiteCognitiveStore
from arion.cognition.strategy import StrategySelector
from arion.cognition.world_state import WorldStateMonitor
from arion.intelligence.router import DeterministicRouter
from arion.observability.events import EventLogger
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.orchestration.engine import ArionEngine
from arion.state.models import PlanStep, VerificationPolicy
from arion.state.store import SQLiteStorage

FS = "filesystem:path"
MARKER = "RECEIPT-1"


class ReplayPlanner:
    """append (succeeds) + read of a missing file (fails), always the same."""

    def __init__(self):
        self.plans = 0

    def plan(self, goal_description, task_id, registry, context=None):
        self.plans += 1
        return [
            PlanStep(
                index=0, intent="append receipt", capability="filesystem.append",
                action="append", scope="filesystem:write",
                params={"path": "ledger.txt", "content": MARKER + "\n",
                        "create": True},
                verification=VerificationPolicy("append_verified"),
            ),
            PlanStep(
                index=1, intent="read missing", capability="filesystem.read",
                action="read", scope="filesystem:read",
                params={"path": "does-not-exist.txt"},
                verification=VerificationPolicy("non_empty"),
            ),
        ]

    def required_capabilities(self, goal_description):
        return {"filesystem.append", "filesystem.read"}


def _engine(db: Path, sandbox: Path) -> ArionEngine:
    storage = SQLiteStorage(db)
    registry = CapabilityRegistry()
    registry.register(FilesystemReadCapability(sandbox))
    registry.register(FilesystemAppendCapability(sandbox))
    events = EventLogger(sinks=[storage])
    planner = ReplayPlanner()
    cognitive = SQLiteCognitiveStore(db)
    wm = WorldStateMonitor(cognitive, sink=events)
    wm.observe("registered_capabilities", sorted(registry.list()), source="system")
    gm = GoalManager(
        storage=storage, cognitive_store=cognitive, events=events,
        strategy_selector=StrategySelector(),
        progress_evaluator=DeterministicProgressEvaluator(),
        world_monitor=wm,
    )
    engine = ArionEngine(
        storage=storage, registry=registry, planner=planner,
        router=DeterministicRouter(planner), events=events,
        policy=ResourcePolicy(
            allowed_scopes={"filesystem:read", "filesystem:write"},
            risk_deny=set(), risk_approve=set(),
            boundaries={FS: RelativePathBoundary()},
        ),
        goal_manager=gm, world_monitor=wm,
    )
    engine._probe_planner = planner  # probe-only handle
    return engine


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="r6-replay-"))
    sandbox = tmp / "repo"
    sandbox.mkdir()
    ledger = sandbox / "ledger.txt"
    db = tmp / "arion.db"

    engine = _engine(db, sandbox)
    goal = engine.submit_goal("append a receipt and read the ledger")

    rows = []
    for call in range(3):
        result = engine.run_goal(goal.id)
        external = ledger.read_text(encoding="utf-8").count(MARKER) if ledger.exists() else 0
        tasks = engine.goal_manager.task_history(goal.id)
        rows.append({
            "call": call,
            "goal_status": result.status.value,
            "external_effects": external,
            "tasks": len(tasks),
            "task_statuses": [t.status.value for t in tasks],
            "step_statuses": [[s.status.value for s in t.steps] for t in tasks],
        })

    # restart: a fresh engine on the same database must not re-append either
    engine.shutdown()
    engine2 = _engine(db, sandbox)
    result = engine2.run_goal(goal.id)
    external = ledger.read_text(encoding="utf-8").count(MARKER) if ledger.exists() else 0
    rows.append({
        "call": "after-restart",
        "goal_status": result.status.value,
        "external_effects": external,
        "tasks": len(engine2.goal_manager.task_history(goal.id)),
    })

    print(json.dumps({
        "probe": "R6-effect-replay",
        "trigger": "later step failure -> replan",
        "expected_external_effects": 1,
        "calls": rows,
    }, indent=2, default=str))

    effects = [r["external_effects"] for r in rows]
    defect = any(e > 1 for e in effects)
    print(f"\nRESULT: external_effects={effects} replayed={defect}",
          file=sys.stderr)
    engine2.shutdown()
    return 1 if defect else 0


if __name__ == "__main__":
    raise SystemExit(main())
