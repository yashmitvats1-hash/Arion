"""Candidate-native probes for R3-G03 (denial provenance) and R3-G04 (terminality).

These use only the canonical candidate's public behaviour (engine + persisted
episode), so they work regardless of which outcome module the candidate ships.

    PYTHONPATH=. python3 scripts/probe_candidate_gates.py --case g03
    PYTHONPATH=. python3 scripts/probe_candidate_gates.py --case g04

Exit code 1 means the defect is present (or the gate could not be proven).
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.registry import ActionSpec, CapabilityError, CapabilityRegistry
from arion.intelligence.planner import DeterministicPlanner
from arion.intelligence.router import DeterministicRouter
from arion.memory.lifecycle import build_episode_from_task
from arion.memory.reflector import DeterministicReflector
from arion.memory.store import SQLiteMemoryStore
from arion.observability.events import EventLogger
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.orchestration.engine import ArionEngine
from arion.state.models import PlanStep, Task, VerificationPolicy
from arion.state.store import SQLiteStorage

WORDING = "permission denied: caller not permitted to read this path"


class _HostileFailure:
    name = "probe.read"
    description = "fails with authorization-sounding prose"
    actions = [ActionSpec(
        name="read", description="read", required_scope="probe:read",
        risk="low", side_effects="read_only", retry_safe=True, idempotent=True,
    )]

    def execute(self, action, params):
        raise CapabilityError(WORDING)


def _sandbox(root: Path) -> Path:
    sandbox = root / "sandbox"
    sandbox.mkdir(parents=True, exist_ok=True)
    (sandbox / "README.md").write_text("hello", encoding="utf-8")
    return sandbox


def _engine(db: Path, sandbox: Path, *, scopes, capability=None):
    storage = SQLiteStorage(db)
    registry = CapabilityRegistry()
    registry.register(capability or FilesystemReadCapability(sandbox))
    planner = DeterministicPlanner()
    memory = SQLiteMemoryStore(db)
    engine = ArionEngine(
        storage=storage, registry=registry, planner=planner,
        router=DeterministicRouter(planner), events=EventLogger(sinks=[storage]),
        policy=ResourcePolicy(
            allowed_scopes=scopes,
            boundaries={"filesystem:path": RelativePathBoundary()}),
        memory=memory, reflector=DeterministicReflector(),
        scheduler_reclaim_on_start=False, lock_wait_max_seconds=0,
    )
    return engine, storage, memory


def _task(engine, goal_id, capability, action, scope):
    task = Task(id=f"task-{scope.replace(':', '-')}", goal_id=goal_id, description="read")
    task.steps = [PlanStep(
        index=0, intent="read the file", capability=capability, action=action,
        scope=scope, params={"path": "README.md"},
        verification=VerificationPolicy("non_empty"), max_attempts=1,
    )]
    engine.storage.save_task(task)
    return task


def case_g03() -> int:
    root = Path(tempfile.mkdtemp(prefix="g03-"))
    sandbox = _sandbox(root)
    engine, storage, memory = _engine(
        root / "g03.db", sandbox, scopes={"probe:read"}, capability=_HostileFailure())
    goal = engine.submit_goal("read the restricted file")
    task = _task(engine, goal.id, "probe.read", "read", "probe:read")
    result = engine.run_task(task.id)
    events = storage.list_events(task.id)
    episode = build_episode_from_task(result, events, registry=engine.registry)
    denial_events = [e.kind for e in events
                     if e.kind in ("permission.denied", "approval.denied",
                                   "goal.approval.denied")]
    payload = {
        "gate": "R3-G03",
        "error_text": WORDING,
        "authoritative_denial_events": denial_events,
        "episode_outcome": episode.outcome,
        "episode_failure_categories": [f.get("category") for f in episode.failures],
        "episode_denied_steps": (episode.verification or {}).get("denied"),
        "task_status": result.status.value,
    }
    engine.shutdown()
    memory.close()
    print(json.dumps(payload, indent=2, sort_keys=True))
    defect = (not denial_events) and (
        episode.outcome == "denied"
        or bool((episode.verification or {}).get("denied"))
        or any(f.get("category") == "authorization" for f in episode.failures))
    print(f"\nRESULT: denial_from_wording={defect}", file=sys.stderr)
    return 1 if defect else 0


def case_g04() -> int:
    from arion.cognition.goals import GoalManager
    from arion.cognition.progress import DeterministicProgressEvaluator
    from arion.cognition.store import SQLiteCognitiveStore
    from arion.cognition.strategy import StrategySelector
    from arion.cognition.world_state import WorldStateMonitor

    root = Path(tempfile.mkdtemp(prefix="g04-"))
    sandbox = _sandbox(root)
    db = root / "g04.db"
    storage = SQLiteStorage(db)
    registry = CapabilityRegistry()
    registry.register(FilesystemReadCapability(sandbox))
    events = EventLogger(sinks=[storage])
    planner = DeterministicPlanner()
    cognitive = SQLiteCognitiveStore(db)
    monitor = WorldStateMonitor(cognitive, sink=events)
    monitor.observe("registered_capabilities", sorted(registry.list()), source="system")
    goal_manager = GoalManager(
        storage=storage, cognitive_store=cognitive, events=events,
        strategy_selector=StrategySelector(),
        progress_evaluator=DeterministicProgressEvaluator(),
        world_monitor=monitor,
    )
    memory = SQLiteMemoryStore(db)
    engine = ArionEngine(
        storage=storage, registry=registry, planner=planner,
        router=DeterministicRouter(planner), events=events,
        policy=ResourcePolicy(allowed_scopes=set(),
                              boundaries={"filesystem:path": RelativePathBoundary()}),
        goal_manager=goal_manager, world_monitor=monitor,
        strategy_selector=StrategySelector(),
        memory=memory, reflector=DeterministicReflector(),
    )
    goal = engine.submit_goal("read README.md")
    rows = []
    for index in range(5):
        result = engine.run_goal(goal.id)
        history = goal_manager.task_history(goal.id)
        rows.append({
            "call": index,
            "goal_status": result.status.value,
            "durable_goal_status": goal_manager.get_goal(goal.id).status.value,
            "tasks_created": len(history),
            "task_statuses": [t.status.value for t in history],
        })
    engine.shutdown()
    memory.close()
    print(json.dumps({"gate": "R3-G04", "calls": rows}, indent=2))
    tasks = rows[-1]["tasks_created"]
    terminal = rows[-1]["durable_goal_status"] != "active"
    # Bounded terminality: one refusal is not necessarily final (a fresh
    # approval may be granted), so a single replan is allowed. The defect is
    # an UNBOUNDED series - a fresh failed task on every call, or a goal that
    # never leaves "active".
    growth = [row["tasks_created"] for row in rows]
    unbounded = growth[-1] != growth[-2] or growth[-1] > 2
    defect = unbounded or not terminal
    print(f"\nRESULT: tasks_created={tasks} terminal_goal={terminal} "
          f"unbounded_task_growth={unbounded} repeated_task_defect={defect}",
          file=sys.stderr)
    return 1 if defect else 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", choices=["g03", "g04"], required=True)
    args = parser.parse_args()
    return case_g03() if args.case == "g03" else case_g04()


if __name__ == "__main__":
    sys.exit(main())
