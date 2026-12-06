"""Independent R22-C08 reproduction for Agent 23 (no production changes).

The child exits only after SQLite proves that a sibling worker persisted one
SUCCEEDED step while the required concurrent step is still RUNNING. This uses
an observable database barrier, not a sleep-only race.
"""
from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
from datetime import timedelta
from pathlib import Path

import pytest

from arion.capabilities.registry import ActionSpec, CapabilityRegistry
from arion.intelligence.planner import DeterministicPlanner
from arion.intelligence.router import DeterministicRouter
from arion.observability.events import EventLogger
from arion.orchestration.authz import ResourcePolicy
from arion.orchestration.engine import ArionEngine
from arion.state.locks import GOAL_RUN_RESOURCE_KIND
from arion.state.models import (
    PlanStep,
    StepStatus,
    Task,
    TaskStatus,
    VerificationPolicy,
    utcnow,
)
from arion.state.store import SQLiteStorage

CRASH_EXIT = 86


class _PairedRead:
    name = "agent23.paired_read"
    description = "two independent deterministic read actions"
    actions = [
        ActionSpec(
            name=name,
            description=name,
            required_scope="agent23:read",
            side_effects="read_only",
            retry_safe=True,
            idempotent=True,
        )
        for name in ("fast", "slow")
    ]

    def __init__(self, db: Path, marker: Path, crash_slow: bool) -> None:
        self.db = db
        self.marker = marker
        self.crash_slow = crash_slow
        self.calls: list[str] = []

    def execute(self, action, params):
        self.calls.append(action)
        if action == "fast":
            # Keep fast alive until the slow invocation has durably entered
            # its capability body. Its later task save then captures slow=RUNNING.
            ready = self.marker.with_suffix(".slow-started")
            deadline = __import__("time").monotonic() + 15
            while not ready.exists() and __import__("time").monotonic() < deadline:
                __import__("time").sleep(0.005)
            if not ready.exists():
                raise RuntimeError("slow capability did not reach barrier")
            return {"content": "fast-read-result"}

        if self.crash_slow:
            self.marker.with_suffix(".slow-started").write_text("started", encoding="utf-8")
            deadline = __import__("time").monotonic() + 15
            while __import__("time").monotonic() < deadline:
                con = sqlite3.connect(self.db, timeout=5)
                try:
                    row = con.execute(
                        "SELECT status, snapshot FROM tasks WHERE id=?",
                        ("agent23-concurrent-task",),
                    ).fetchone()
                finally:
                    con.close()
                if row is not None:
                    steps = json.loads(row[1])["steps"]
                    if (row[0] == "running"
                            and steps[0]["status"] == "succeeded"
                            and steps[1]["status"] == "running"):
                        os._exit(CRASH_EXIT)
                __import__("time").sleep(0.005)
            os._exit(91)  # bounded failure if the synchronization condition fails
        return {"content": "slow-read-result"}


def _engine(db: Path, marker: Path, cap: _PairedRead) -> ArionEngine:
    storage = SQLiteStorage(db)
    registry = CapabilityRegistry()
    registry.register(cap)
    planner = DeterministicPlanner()
    return ArionEngine(
        storage=storage,
        registry=registry,
        planner=planner,
        router=DeterministicRouter(planner),
        events=EventLogger(sinks=[storage]),
        policy=ResourcePolicy(allowed_scopes={"agent23:read"}),
        max_concurrency=2,
        scheduler_lease_seconds=0.1,
        scheduler_max_lease_seconds=0.2,
        mutation_lock_lease_seconds=0.1,
    )


def _hard_crash_child(db: Path, marker: Path) -> None:
    cap = _PairedRead(db, marker, crash_slow=True)
    engine = _engine(db, marker, cap)
    engine.run_task("agent23-concurrent-task")
    os._exit(92)  # the slow capability should have exited first


def _run_crash_child(db: Path, marker: Path) -> subprocess.CompletedProcess[str]:
    repo = Path(__file__).resolve().parents[1]
    code = (
        "import json, os, sys\n"
        f"sys.path.insert(0, {str(repo)!r})\n"
        "from pathlib import Path\n"
        "import arion, arion.orchestration.engine as engine_module\n"
        f"fingerprint = Path({str(marker)!r}).with_suffix('.import-fingerprint.json')\n"
        "payload = {'arion_file': arion.__file__, 'engine_file': engine_module.__file__}\n"
        "with fingerprint.open('w', encoding='utf-8') as stream:\n"
        "    json.dump(payload, stream); stream.flush(); os.fsync(stream.fileno())\n"
        "from tests.test_agent23_concurrent_crash_review import _hard_crash_child\n"
        f"_hard_crash_child(Path({str(db)!r}), Path({str(marker)!r}))\n"
    )
    return subprocess.run(
        [sys.executable, "-c", code],
        cwd=repo,
        env={**os.environ, "PYTHONPATH": str(repo)},
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )


def _assert_child_import_fingerprint(marker: Path) -> None:
    repo = Path(__file__).resolve().parents[1]
    fingerprint = marker.with_suffix(".import-fingerprint.json")
    assert fingerprint.is_file(), "child did not write the import fingerprint"
    imported = json.loads(fingerprint.read_text(encoding="utf-8"))
    assert set(imported) == {"arion_file", "engine_file"}
    for value in imported.values():
        assert Path(value).resolve().is_relative_to(repo.resolve()), (value, repo)


def _seed(db: Path, marker: Path) -> None:
    cap = _PairedRead(db, marker, crash_slow=False)
    engine = _engine(db, marker, cap)
    goal = engine.submit_goal("read both independent values")
    task = Task(
        id="agent23-concurrent-task",
        goal_id=goal.id,
        description="read both independent values",
        status=TaskStatus.PLANNED,
        steps=[
            PlanStep(
                index=index,
                intent=f"read {action}",
                capability=cap.name,
                action=action,
                scope="agent23:read",
                params={},
                verification=VerificationPolicy("non_empty"),
                max_attempts=1,
            )
            for index, action in enumerate(("fast", "slow"))
        ],
    )
    engine.storage.save_task(task)
    engine.storage.close()


def _observed_state(db: Path):
    with sqlite3.connect(db) as con:
        row = con.execute(
            "SELECT status, snapshot FROM tasks WHERE id=?",
            ("agent23-concurrent-task",),
        ).fetchone()
    assert row is not None
    return row[0], [(s["index"], s["status"]) for s in json.loads(row[1])["steps"]]


def _expire_crashed_leases(engine: ArionEngine, goal_id: str) -> None:
    # Expire leases using the store's supported time argument, avoiding a
    # timing-dependent wait. This models the stale-lease recovery point.
    from datetime import datetime, timezone

    future = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    engine.storage.reclaim_expired(now=future, resource_kind=GOAL_RUN_RESOURCE_KIND)
    engine.scheduler_registry.reclaim_stale(now=future)


def _resume(db: Path, marker: Path, entry: str):
    cap = _PairedRead(db, marker, crash_slow=False)
    engine = _engine(db, marker, cap)
    goal_id = engine.storage.load_task("agent23-concurrent-task").goal_id
    _expire_crashed_leases(engine, goal_id)
    task = (
        engine.run_task("agent23-concurrent-task")
        if entry == "run_task"
        else engine.run_tasks(["agent23-concurrent-task"])["agent23-concurrent-task"]
    )
    return engine, cap, task


def test_c08_crash_precondition_is_sibling_succeeded_and_required_step_running(
    tmp_path: Path,
) -> None:
    db = tmp_path / "c08.db"
    marker = tmp_path / "barrier"
    _seed(db, marker)
    child = _run_crash_child(db, marker)
    assert child.returncode == CRASH_EXIT, child.stdout + child.stderr
    _assert_child_import_fingerprint(marker)
    status, steps = _observed_state(db)
    assert status == "running"
    assert steps == [(0, "succeeded"), (1, "running")]


@pytest.mark.parametrize("entry", ["run_task", "run_tasks"])
@pytest.mark.xfail(strict=True, reason="R22-C08: RUNNING required step is completed after restart")
def test_c08_required_inflight_step_is_not_promoted_to_task_success(
    tmp_path: Path, entry: str,
) -> None:
    db = tmp_path / f"c08-{entry}.db"
    marker = tmp_path / f"barrier-{entry}"
    _seed(db, marker)
    child = _run_crash_child(db, marker)
    assert child.returncode == CRASH_EXIT, child.stdout + child.stderr
    _assert_child_import_fingerprint(marker)
    assert _observed_state(db) == (
        "running", [(0, "succeeded"), (1, "running")]
    )

    engine, cap, task = _resume(db, marker, entry)
    try:
        # Safe retry is acceptable only if the unfinished step really ran and
        # reached verified terminal success after restart. If it was not run,
        # neither task success nor a terminal success for that step is valid.
        if "slow" in cap.calls:
            assert task.steps[1].status is StepStatus.SUCCEEDED
            assert task.steps[1].result is not None
            assert task.steps[1].attempts == 1  # interrupted attempt refunded
            task_events = engine.storage.list_events(task.id)
            assert any(event.kind == "verification.passed" for event in task_events)
            retry_events = [
                event for event in task_events
                if event.task_id == task.id
                and event.step_id == f"step_{task.steps[1].index}"
                and (
                    (event.kind == "step.recovered"
                     and event.detail.get("decision") == "retry")
                    or (event.kind == "task.recovered"
                        and event.detail.get("reason") == "interrupted_in_flight_step")
                )
            ]
            assert retry_events
            if task.status is TaskStatus.COMPLETED:
                assert all(step.status is StepStatus.SUCCEEDED for step in task.steps)
        else:
            assert task.status is not TaskStatus.COMPLETED
            assert task.steps[1].status is not StepStatus.SUCCEEDED
    finally:
        engine.shutdown()
        engine.storage.close()
