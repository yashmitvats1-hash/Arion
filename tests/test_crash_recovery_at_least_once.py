"""Process-death acceptance test for replay-unsafe mutation fencing.

The vulnerable baseline blindly replays the unrecorded step. A repair should
keep one possible external effect, refuse task success, and preserve an
in-doubt recovery obligation. This is not an exactly-once claim or live-provider
evidence.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from arion.capabilities.registry import ActionSpec, CapabilityRegistry
from arion.intelligence.planner import DeterministicPlanner
from arion.intelligence.router import DeterministicRouter
from arion.observability.events import EventLogger
from arion.orchestration.authz import ResourcePolicy
from arion.orchestration.engine import ArionEngine
from arion.state.models import PlanStep, Task, TaskStatus, VerificationPolicy
from arion.state.store import SQLiteStorage


class _Mutation:
    name = "crash_probe.mutation"
    description = "append an external marker"
    actions = [ActionSpec(
        name="write",
        description="write",
        required_scope="crash_probe:write",
        side_effects="mutating",
        retry_safe=False,
        idempotent=False,
    )]

    def __init__(self, marker: Path) -> None:
        self.marker = marker

    def execute(self, action, params):
        with self.marker.open("a", encoding="utf-8") as stream:
            stream.write("effect\n")
            stream.flush()
            os.fsync(stream.fileno())
        return {"ok": True}


def _engine(db: Path, marker: Path) -> ArionEngine:
    storage = SQLiteStorage(db)
    registry = CapabilityRegistry()
    registry.register(_Mutation(marker))
    planner = DeterministicPlanner()
    return ArionEngine(
        storage=storage,
        registry=registry,
        planner=planner,
        router=DeterministicRouter(planner),
        events=EventLogger(sinks=[storage]),
        policy=ResourcePolicy(allowed_scopes={"crash_probe:write"}),
        # Short test leases let the fresh process reclaim dead-process work.
        scheduler_lease_seconds=0.1,
        scheduler_max_lease_seconds=0.2,
        mutation_lock_lease_seconds=0.1,
    )


@pytest.mark.xfail(
    strict=True,
    reason="baseline allows replay of an interrupted non-retry-safe mutation",
)
def test_hard_crash_after_external_effect_is_not_blindly_replayed(
    tmp_path: Path,
) -> None:
    db = tmp_path / "crash.db"
    marker = tmp_path / "external-effects.txt"
    engine = _engine(db, marker)
    goal = engine.submit_goal("exercise process crash boundary")
    task = Task(
        id="crash-boundary-task",
        goal_id=goal.id,
        description="exercise process crash boundary",
        status=TaskStatus.PLANNED,
        steps=[PlanStep(
            index=0,
            intent="append one external marker",
            capability="crash_probe.mutation",
            action="write",
            scope="crash_probe:write",
            params={},
            verification=VerificationPolicy("non_empty"),
            max_attempts=1,
        )],
    )
    engine.storage.save_task(task)
    engine.shutdown()
    engine.storage.close()

    repo = Path(__file__).resolve().parents[1]
    env = {**os.environ, "PYTHONPATH": str(repo)}
    child = r'''
import json, os, sys
from pathlib import Path
import arion, arion.orchestration.engine as engine_module
from arion.capabilities.registry import ActionSpec, CapabilityRegistry
from arion.intelligence.planner import DeterministicPlanner
from arion.intelligence.router import DeterministicRouter
from arion.observability.events import EventLogger
from arion.orchestration.authz import ResourcePolicy
from arion.orchestration.engine import ArionEngine
from arion.state.store import SQLiteStorage

db, marker = Path(sys.argv[1]), Path(sys.argv[2])
fingerprint = marker.with_suffix(".import-fingerprint.json")
with fingerprint.open("w", encoding="utf-8") as stream:
    json.dump({"arion_file": arion.__file__, "engine_file": engine_module.__file__}, stream)
    stream.flush(); os.fsync(stream.fileno())
class CrashAfterEffect:
    name = "crash_probe.mutation"
    description = "append marker, then crash before returning"
    actions = [ActionSpec(name="write", description="write", required_scope="crash_probe:write", side_effects="mutating", retry_safe=False, idempotent=False)]
    def execute(self, action, params):
        with marker.open("a", encoding="utf-8") as f:
            f.write("effect\n"); f.flush(); os.fsync(f.fileno())
        os._exit(73)
storage = SQLiteStorage(db); registry = CapabilityRegistry(); registry.register(CrashAfterEffect()); planner = DeterministicPlanner()
engine = ArionEngine(storage=storage, registry=registry, planner=planner, router=DeterministicRouter(planner), events=EventLogger(sinks=[storage]), policy=ResourcePolicy(allowed_scopes={"crash_probe:write"}), scheduler_lease_seconds=0.1, scheduler_max_lease_seconds=0.2, mutation_lock_lease_seconds=0.1)
engine.run_task("crash-boundary-task")
os._exit(74)
'''
    crashed = subprocess.run(
        [sys.executable, "-c", child, str(db), str(marker)],
        cwd=repo,
        env=env,
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    assert crashed.returncode == 73, crashed.stderr
    fingerprint = marker.with_suffix(".import-fingerprint.json")
    assert fingerprint.is_file(), "crash child did not report its import fingerprint"
    imported = __import__("json").loads(fingerprint.read_text(encoding="utf-8"))
    assert set(imported) == {"arion_file", "engine_file"}
    for value in imported.values():
        assert Path(value).resolve().is_relative_to(repo.resolve()), (value, repo)
    assert marker.read_text(encoding="utf-8").splitlines() == ["effect"]
    # Engine revisions record different pre-dispatch durability states
    # (PLANNED/PENDING before an intent journal, RUNNING after one). In either
    # case the external effect is not proof of a durable successful outcome.
    after_crash = SQLiteStorage(db)
    interrupted = after_crash.load_task(task.id)
    assert interrupted.status in (TaskStatus.PLANNED, TaskStatus.RUNNING)
    assert interrupted.steps[0].status.value in ("pending", "running")
    assert after_crash.list_recoveries(task_id=task.id) == []
    after_crash.close()

    # Let the dead process's goal-run and scheduler leases expire. The SQLite
    # state cannot say whether the external marker operation happened.
    import time

    time.sleep(0.5)
    resumed = _engine(db, marker)
    result = resumed.run_task(task.id)
    # Acceptance contract: the durable record cannot establish whether the
    # first effect landed, so replay must be fenced rather than inferred safe.
    assert result.status is not TaskStatus.COMPLETED
    assert result.steps[0].status.value != "succeeded"
    assert marker.read_text(encoding="utf-8").splitlines() == ["effect"]
    recoveries = resumed.recovery_store.list_recoveries(task_id=task.id)
    assert len(recoveries) == 1
    assert recoveries[0].status.value == "required"
    resumed.shutdown()
    resumed.storage.close()

    # A second, independent restart must honor the persisted in-doubt fence.
    second_restart = _engine(db, marker)
    try:
        second_result = second_restart.run_task(task.id)
        assert second_result.status is not TaskStatus.COMPLETED
        assert second_result.steps[0].status.value != "succeeded"
        assert marker.read_text(encoding="utf-8").splitlines() == ["effect"]
        second_recoveries = second_restart.recovery_store.list_recoveries(task_id=task.id)
        assert len(second_recoveries) == 1
        assert second_recoveries[0].status.value == "required"
    finally:
        second_restart.shutdown()
        second_restart.storage.close()
