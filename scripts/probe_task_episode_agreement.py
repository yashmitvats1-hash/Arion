"""Probe: do task status, canonical outcome and episode outcome agree?

Agent 15 reported a `task=failed` / `episode=completed` contradiction on an
earlier candidate. This probe re-derives the answer independently on a given
tree by running four scenarios and printing the three verdicts side by side.

    PYTHONPATH=. python3 scripts/probe_task_episode_agreement.py

Exit code 1 if any scenario disagrees, 0 otherwise. "Agreement" means: a task
that is not COMPLETED never yields a `completed` episode, and a COMPLETED task
never yields a non-`completed` episode.
"""
from __future__ import annotations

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
from arion.state.models import (
    PlanStep,
    StepStatus,
    Task,
    TaskStatus,
    VerificationPolicy,
)
from arion.state.store import SQLiteStorage


class _Broken:
    name = "probe.broken"
    description = "always fails"
    actions = [ActionSpec(
        name="read", description="read", required_scope="probe:read",
        risk="low", side_effects="read_only", retry_safe=True, idempotent=True,
    )]

    def execute(self, action, params):
        raise CapabilityError("backend exploded")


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


def _run(name, sandbox, root, *, scopes, capability=None, mutate=None):
    engine, storage, memory = _engine(root / f"{name}.db", sandbox,
                                      scopes=scopes, capability=capability)
    goal = engine.submit_goal("read README.md")
    task = Task(id=f"task-{name}", goal_id=goal.id, description="read README.md")
    step = PlanStep(
        index=0, intent="read", capability=(capability or FilesystemReadCapability(sandbox)).name,
        action="read", scope="probe:read" if capability else "filesystem:read",
        params={"path": "README.md"},
        verification=VerificationPolicy("non_empty"), max_attempts=1,
    )
    if mutate is not None:
        mutate(step)
    task.steps = [step]
    storage.save_task(task)
    result = engine.run_task(task.id)
    events = storage.list_events(task.id)
    episode = build_episode_from_task(result, events, registry=engine.registry)
    engine.shutdown()
    memory.close()
    return {
        "scenario": name,
        "task_status": result.status.value,
        "episode_outcome": episode.outcome,
        "episode_verification_outcome": (episode.verification or {}).get("outcome"),
        "episode_denied_steps": (episode.verification or {}).get("denied"),
        "agrees": (result.status is TaskStatus.COMPLETED) == (episode.outcome == "completed"),
    }


def main() -> int:
    root = Path(tempfile.mkdtemp(prefix="agreement-"))
    sandbox = root / "repo"
    sandbox.mkdir()
    (sandbox / "README.md").write_text("hello", encoding="utf-8")

    rows = [
        _run("success", sandbox, root, scopes={"filesystem:read"}),
        _run("denied", sandbox, root, scopes=set()),
        _run("capability_failure", sandbox, root, scopes={"probe:read"},
             capability=_Broken()),
        _run("required_skipped", sandbox, root, scopes={"filesystem:read"},
             mutate=lambda step: setattr(step, "status", StepStatus.SKIPPED)),
    ]
    print(json.dumps(rows, indent=2))
    bad = [row["scenario"] for row in rows if not row["agrees"]]
    print(f"\nDISAGREEMENTS: {bad or 'none'}", file=sys.stderr)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
