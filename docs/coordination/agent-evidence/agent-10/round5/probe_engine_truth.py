"""Agent 10 (round 5) - independent engine-level probes on the frozen candidate.

Subject: `5c505a413de867d485a53ad8d66da5bd097cb9c2` (`candidate/reliability-2026-12-05`).

Scenario A reproduces the goal-terminality claim (Fresh-04 C4 / Agent 21 D5-D6):
repeated `run_goal` after a required failure must not mint a fresh failed task
while the goal stays ACTIVE with no blocker.

Scenario B reproduces the declaration-spelling claim at the engine completion
path (Fresh-04 C2): a plan whose only non-success step is OPTIONAL must still
achieve the task, whichever spelling (`optional=True` / `required=False`) the
plan used.

No production file is touched: the probe only drives the public engine API.
Run:

    PYTHONPATH=/tmp/cand5c python3 probe_engine_truth.py out.json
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
from arion.observability.events import EventLogger
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.orchestration.engine import ArionEngine
from arion.state.models import PlanStep, Task, TaskStatus, VerificationPolicy
from arion.state.store import SQLiteStorage

FS = "filesystem:path"


def attestation() -> dict:
    import arion
    return {"arion_file": arion.__file__, "python": sys.version.split()[0]}


def build_engine(db: Path, sandbox: Path, *, memory=None):
    storage = SQLiteStorage(str(db))
    registry = CapabilityRegistry()
    registry.register(FilesystemReadCapability(sandbox))
    events = EventLogger(sinks=[storage])
    planner = DeterministicPlanner()
    cognitive = SQLiteCognitiveStore(str(db))
    world = WorldStateMonitor(cognitive, sink=events)
    world.observe("registered_capabilities", sorted(registry.list()), source="system")
    gm = GoalManager(
        storage=storage, cognitive_store=cognitive, events=events,
        strategy_selector=StrategySelector(),
        progress_evaluator=DeterministicProgressEvaluator(),
        world_monitor=world,
    )
    engine = ArionEngine(
        storage=storage, registry=registry, planner=planner,
        router=DeterministicRouter(planner), events=events,
        policy=ResourcePolicy(boundaries={FS: RelativePathBoundary()}),
        memory=memory,
        reflector=DeterministicReflector() if memory is not None else None,
        goal_manager=gm, world_monitor=world,
        strategy_selector=StrategySelector(),
    )
    return engine, gm, storage


def make_sandbox(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / "README.md").write_bytes(b"\xff\xfe\x00binary")  # unreadable on purpose
    (root / "notes.txt").write_text("plain notes\n", encoding="utf-8")
    docs = root / "docs"
    docs.mkdir(exist_ok=True)
    (docs / "design.md").write_text("# Design\n", encoding="utf-8")
    return root


def task_rows(storage) -> list[dict]:
    out = []
    for t in storage.list_tasks():
        out.append({"id": t.id, "status": t.status.value,
                    "plan_version": getattr(t, "plan_version", None),
                    "steps": [{"index": s.index, "status": s.status.value,
                               "outcome": getattr(s, "outcome", None)}
                              for s in t.steps]})
    return out


def scenario_a(tmp: Path) -> dict:
    """Repeated run_goal after a required failure (Fresh-04 C4)."""
    sandbox = make_sandbox(tmp / "sandbox_a")
    engine, gm, storage = build_engine(tmp / "a.db", sandbox)
    goal = engine.submit_goal("inspect this repository and produce useful notes")
    calls = []
    for i in range(3):
        g = engine.run_goal(goal.id)
        calls.append({
            "call": i + 1,
            "goal_status": getattr(g, "status_value", None) or str(g.status),
            "blockers": [b.get("key") or b.get("type") for b in (g.blockers or [])],
            "tasks": task_rows(storage),
        })
    tasks = storage.list_tasks()
    return {
        "goal_id": goal.id,
        "calls": calls,
        "distinct_failed_tasks": sorted({t.id for t in tasks
                                        if t.status is TaskStatus.FAILED}),
        "task_count": len(tasks),
        "plan_versions": sorted({getattr(t, "plan_version", None) for t in tasks}),
    }


def _manual_task(goal_id: str, optional_kwargs: dict) -> Task:
    ok = PlanStep(index=0, intent="read notes", capability="filesystem.read",
                  action="read", scope=FS, params={"path": "notes.txt"},
                  verification=VerificationPolicy("non_empty"))
    optional_bad = PlanStep(index=1, intent="read missing", capability="filesystem.read",
                            action="read", scope=FS, params={"path": "missing.txt"},
                            verification=VerificationPolicy("non_empty"),
                            **optional_kwargs)
    return Task(id="task-manual", goal_id=goal_id, description="manual plan",
                status=TaskStatus.CREATED, steps=[ok, optional_bad])


def scenario_b(tmp: Path) -> dict:
    """Optional failure at the engine completion path (Fresh-04 C2)."""
    sandbox = make_sandbox(tmp / "sandbox_b")
    results = {}
    for label, kwargs in (("optional_true", {"optional": True}),
                          ("required_false", {"required": False})):
        engine, gm, storage = build_engine(tmp / f"b_{label}.db", sandbox)
        goal = gm.create_goal("manual consistency probe")
        task = _manual_task(goal.id, kwargs)
        task.id = f"task-{label}"
        storage.save_task(task)
        try:
            done = engine.run_task(task.id)
            status = done.status.value
            steps = [{"index": s.index, "status": s.status.value,
                      "outcome": getattr(s, "outcome", None)} for s in done.steps]
            error = None
        except Exception as exc:
            status, steps, error = None, None, f"{type(exc).__name__}: {exc}"
        results[label] = {"task_status": status, "steps": steps, "error": error}
    return results


def scenario_c(tmp: Path) -> dict:
    """All-optional plan: the task row must still represent the plan (Fresh-04 C3)."""
    sandbox = make_sandbox(tmp / "sandbox_c")
    engine, gm, storage = build_engine(tmp / "c.db", sandbox)
    goal = gm.create_goal("all optional probe")
    steps = [
        PlanStep(index=0, intent="read notes", capability="filesystem.read",
                 action="read", scope=FS, params={"path": "notes.txt"},
                 verification=VerificationPolicy("non_empty"), optional=True),
        PlanStep(index=1, intent="read missing", capability="filesystem.read",
                 action="read", scope=FS, params={"path": "missing.txt"},
                 verification=VerificationPolicy("non_empty"), optional=True),
    ]
    task = Task(id="task-all-optional", goal_id=goal.id, description="all optional",
                status=TaskStatus.CREATED, steps=steps)
    storage.save_task(task)
    try:
        done = engine.run_task(task.id)
        return {"task_status": done.status.value,
                "planned_steps": 2,
                "persisted_steps": len(done.steps),
                "steps": [{"index": s.index, "status": s.status.value,
                           "outcome": getattr(s, "outcome", None)} for s in done.steps],
                "error": None}
    except Exception as exc:
        return {"error": f"{type(exc).__name__}: {exc}"}


def main(argv: list[str]) -> int:
    out = Path(argv[1]) if len(argv) > 1 else Path("probe_engine_truth.json")
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        result = {
            "source_sha": "5c505a413de867d485a53ad8d66da5bd097cb9c2",
            "probe": "engine truth: goal terminality + optional spelling",
            "attestation": attestation(),
            "scenario_a_goal_terminality": scenario_a(tmp),
            "scenario_b_optional_spelling": scenario_b(tmp),
            "scenario_c_all_optional_steps": scenario_c(tmp),
        }
        out.write_text(json.dumps(result, indent=2, sort_keys=True, default=str) + "\n")
    print(json.dumps(result, indent=2, sort_keys=True, default=str)[:4000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
