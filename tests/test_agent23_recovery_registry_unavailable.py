"""Independent F10 probe: replay-unsafe work without recovery authority.

The storage adapter deliberately hides only the recovery API while delegating
all ordinary task, scheduler and goal persistence to real SQLite. This models
an engine configured with no usable recovery registry.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from arion.capabilities.registry import ActionSpec, CapabilityRegistry
from arion.cognition.goals import GoalManager
from arion.cognition.progress import DeterministicProgressEvaluator
from arion.cognition.store import SQLiteCognitiveStore
from arion.cognition.strategy import StrategySelector
from arion.cognition.world_state import WorldStateMonitor
from arion.intelligence.router import DeterministicRouter
from arion.observability.events import EventLogger
from arion.orchestration.authz import ResourcePolicy
from arion.orchestration.engine import ArionEngine
from arion.state.models import PlanStep, TaskStatus, VerificationPolicy
from arion.state.store import SQLiteStorage

CRASH_EXIT = 86
NO_DISPATCH_EXIT = 92


class _NoRecoveryStorage:
    """Delegate all storage except the recovery registry methods."""

    _HIDDEN = {
        "create_recovery", "commit_recovery_requirement", "get_recovery",
        "list_recoveries", "update_recovery", "transition_recovery",
    }

    def __init__(self, delegate: SQLiteStorage) -> None:
        self._delegate = delegate

    def __getattr__(self, name):
        if name in self._HIDDEN:
            raise AttributeError(name)
        return getattr(self._delegate, name)


class _ExternalMutation:
    name = "agent23.external"
    description = "append a durable external marker"
    actions = [ActionSpec(
        name="apply",
        description="apply",
        required_scope="agent23:write",
        risk="low",
        side_effects="mutating",
        retry_safe=False,
        idempotent=False,
    )]

    def __init__(self, marker: Path, crash: bool) -> None:
        self.marker = marker
        self.crash = crash

    def execute(self, action, params):
        with self.marker.open("a", encoding="utf-8") as stream:
            stream.write("effect\n")
            stream.flush()
            os.fsync(stream.fileno())
        if self.crash:
            os._exit(CRASH_EXIT)
        return {"ok": True}


class _OneEffectPlanner:
    def plan(self, goal_description, task_id, registry, context=None):
        return [PlanStep(
            index=0,
            intent="apply the requested effect",
            capability="agent23.external",
            action="apply",
            scope="agent23:write",
            params={},
            verification=VerificationPolicy("non_empty"),
            max_attempts=1,
        )]

    def required_capabilities(self, goal_description):
        return {"agent23.external"}


def _engine(db: Path, marker: Path, crash: bool) -> ArionEngine:
    base = SQLiteStorage(db)
    storage = _NoRecoveryStorage(base)
    registry = CapabilityRegistry()
    registry.register(_ExternalMutation(marker, crash=crash))
    events = EventLogger(sinks=[base])
    cognitive = SQLiteCognitiveStore(db)
    world = WorldStateMonitor(cognitive, sink=events)
    planner = _OneEffectPlanner()
    goals = GoalManager(
        storage=base,
        cognitive_store=cognitive,
        events=events,
        strategy_selector=StrategySelector(),
        progress_evaluator=DeterministicProgressEvaluator(),
        world_monitor=world,
    )
    return ArionEngine(
        storage=storage,
        registry=registry,
        planner=planner,
        router=DeterministicRouter(planner),
        events=events,
        policy=ResourcePolicy(
            allowed_scopes={"agent23:write"},
            risk_deny=set(),
            risk_approve=set(),
        ),
        goal_manager=goals,
        world_monitor=world,
    )


def _crash_child(db: Path, marker: Path, goal_id: str) -> None:
    engine = _engine(db, marker, crash=True)
    engine.run_goal(goal_id)
    # Reaching this exit means no effect was dispatched (fail-closed case).
    os._exit(NO_DISPATCH_EXIT)


def test_unknown_recovery_authority_cannot_lead_to_silent_replay(
    tmp_path: Path,
) -> None:
    db = tmp_path / "no-recovery.db"
    marker = tmp_path / "external-effects.txt"
    engine = _engine(db, marker, crash=False)
    goal = engine.submit_goal("apply one external effect")
    engine.shutdown()
    engine.storage.close()

    repo = Path(__file__).resolve().parents[1]
    child_code = (
        "import sys\n"
        f"sys.path.insert(0, {str(repo)!r})\n"
        "from pathlib import Path\n"
        "from tests.test_agent23_recovery_registry_unavailable import _crash_child\n"
        f"_crash_child(Path({str(db)!r}), Path({str(marker)!r}), {goal.id!r})\n"
    )
    child = subprocess.run(
        [sys.executable, "-c", child_code],
        cwd=repo,
        env={**os.environ, "PYTHONPATH": str(repo)},
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert child.returncode in (CRASH_EXIT, NO_DISPATCH_EXIT), (
        child.returncode, child.stdout, child.stderr
    )
    after_child = marker.read_text(encoding="utf-8").splitlines() if marker.exists() else []
    if child.returncode == CRASH_EXIT:
        assert after_child == ["effect"]  # positive control: crash was post-effect
    else:
        assert after_child == []  # positive control: fail-closed before dispatch

    resumed = _engine(db, marker, crash=False)
    try:
        # First restart resolves an in-flight outcome if one was dispatched.
        first = resumed.run_goal(goal.id)
        # A second call must not use absence of a recovery row as permission to
        # silently replan around unresolved non-retry-safe work.
        second = resumed.run_goal(goal.id)
        effects = marker.read_text(encoding="utf-8").splitlines() if marker.exists() else []
        assert len(effects) <= 1
        assert first.status.value != "completed"
        assert second.status.value != "completed"
        assert all(
            task.status is not TaskStatus.COMPLETED
            for task in resumed.goal_manager.task_history(goal.id)
        )
    finally:
        resumed.shutdown()
        resumed.storage.close()
