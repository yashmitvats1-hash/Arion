"""R3-G03 probe: can error WORDING manufacture a permission-denial belief?

Runs one task whose only capability fails with authorization-sounding prose and
prints the resulting canonical classification plus the memory episode label.

    python3 scripts/probe_r3_g03_denial_provenance.py

Expected on the fixed tree: outcome=failed, episode=failed, denied=[].
Expected on the pre-fix baseline: outcome=denied, episode=denied,
authorization:denied tag present, and a `defer` permission belief.
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

from arion.capabilities.registry import ActionSpec, CapabilityError, CapabilityRegistry
from arion.intelligence.planner import DeterministicPlanner
from arion.intelligence.router import DeterministicRouter
from arion.memory.lifecycle import build_episode_from_task
from arion.observability.events import EventLogger
from arion.orchestration.authz import ResourcePolicy
from arion.orchestration.engine import ArionEngine
from arion.state.models import PlanStep, Task, VerificationPolicy
from arion.state.outcome import task_outcome
from arion.state.store import SQLiteStorage

MESSAGE = "permission denied: caller not permitted to read this path"


class _HostileFailure:
    name = "probe.read"
    description = "fails with authorization-sounding prose"
    actions = [ActionSpec(
        name="read",
        description="read",
        required_scope="probe:read",
        risk="low",
        side_effects="read_only",
        retry_safe=True,
        idempotent=True,
    )]

    def execute(self, action, params):
        raise CapabilityError(MESSAGE)


def main() -> int:
    root = Path(tempfile.mkdtemp(prefix="r3g03-"))
    storage = SQLiteStorage(root / "probe.db")
    registry = CapabilityRegistry()
    registry.register(_HostileFailure())
    planner = DeterministicPlanner()
    engine = ArionEngine(
        storage=storage,
        registry=registry,
        planner=planner,
        router=DeterministicRouter(planner),
        events=EventLogger(sinks=[storage]),
        policy=ResourcePolicy(allowed_scopes={"probe:read"}),
        scheduler_reclaim_on_start=False,
        lock_wait_max_seconds=0,
    )
    goal = engine.submit_goal("read the restricted file")
    task = Task(id="task-probe", goal_id=goal.id, description="read")
    task.steps = [PlanStep(
        index=0,
        intent="read the file",
        capability="probe.read",
        action="read",
        scope="probe:read",
        params={"path": "secret.txt"},
        verification=VerificationPolicy("non_empty"),
        max_attempts=1,
    )]
    storage.save_task(task)
    result = engine.run_task(task.id)
    events = storage.list_events(task.id)
    episode = build_episode_from_task(result, events, registry=registry)
    authorization_events = [
        e.kind for e in events
        if e.kind in ("permission.denied", "approval.denied", "goal.approval.denied")
    ]
    payload = {
        "error_text": MESSAGE,
        "task_status": result.status.value,
        "canonical_task_outcome": task_outcome(result).value,
        "episode_outcome": episode.outcome,
        "episode_tags": [t for t in episode.tags if t.startswith("authorization")],
        "verification_denied_steps": episode.verification.get("denied"),
        "failure_categories": [f.get("category") for f in episode.failures],
        "authoritative_denial_events": authorization_events,
    }
    engine.shutdown()
    print(json.dumps(payload, indent=2, sort_keys=True))
    # The defect is present when wording alone produced a denial claim.
    return 1 if payload["canonical_task_outcome"] == "denied" else 0


if __name__ == "__main__":
    sys.exit(main())
