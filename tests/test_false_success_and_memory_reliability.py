"""Permanent end-to-end regression tests for false-success and memory reliability.

Central question investigated:
    Can Arion incorrectly believe it completed a task, retain that belief in
    persistent memory, and then make future decisions based on it?

These tests exercise the real bootstrapped Arion engine (SQLiteStorage,
SQLiteMemoryStore, MemoryRetriever, DeterministicReflector, ArionEngine) to
prove that:
  1. Denied work cannot become validated success or 'completed' memory.
  2. Failed work cannot become validated success or 'completed' memory.
  3. Unverified work (failing verification policy) cannot become validated
     success or 'completed' memory.
  4. Skipped work (downstream of a failed step) cannot become validated
     success or 'completed' memory.
"""

from __future__ import annotations

from pathlib import Path

from arion.bootstrap import build_engine
from arion.memory.retrieval import MemoryRetriever
from arion.state.models import PlanStep, StepStatus, Task, TaskStatus, VerificationPolicy


def _make_sandbox(tmp_path: Path) -> Path:
    sb = tmp_path / "repo"
    sb.mkdir(parents=True, exist_ok=True)
    (sb / "README.md").write_text("# Regression Sandbox\n", encoding="utf-8")
    return sb


def test_denied_work_never_becomes_completed_memory(tmp_path: Path):
    """Unauthorized write must fail closed, record outcome='denied', and never
    appear as validated success in memory."""
    sb = _make_sandbox(tmp_path)
    engine = build_engine(tmp_path / "arion.db", sb, memory=True, cognition=True)
    try:
        task = Task(id="reg-denied-1", goal_id="g-denied", description="write unauthorized secret file")
        task.steps = [
            PlanStep(
                index=0,
                intent="write file without scope",
                capability="filesystem.write",
                action="write",
                scope="filesystem:write",
                params={"path": "forbidden.txt", "content": "nope"},
            )
        ]
        task.status = TaskStatus.PLANNED
        engine.storage.save_task(task)

        result = engine.run_task(task.id)
        assert result.status == TaskStatus.FAILED
        assert not (sb / "forbidden.txt").exists()

        ep = engine.memory.get_episode_by_task(task.id)
        assert ep is not None, "Denied task must still be recorded in episodic memory"
        assert ep.outcome == "denied", f"Expected outcome='denied', got {ep.outcome!r}"
        assert ep.outcome != "completed"
        assert ep.verification.get("passed", []) == []

        # Future retrieval sees the denial, never a false completion
        retriever = MemoryRetriever(engine.memory)
        hits = retriever.retrieve("write unauthorized secret file", top_k=5)
        assert any(h.episode_id == ep.episode_id and h.outcome == "denied" for h in hits)
        assert not any(h.outcome == "completed" for h in hits)
    finally:
        engine.shutdown()


def test_failed_work_never_becomes_completed_memory(tmp_path: Path):
    """A failed capability execution must stay FAILED and record outcome='failed'."""
    sb = _make_sandbox(tmp_path)
    engine = build_engine(tmp_path / "arion.db", sb, memory=True, cognition=True)
    try:
        task = engine.execute_goal("Read nonexistent_missing_target.txt")
        assert task.status == TaskStatus.FAILED

        ep = engine.memory.get_episode_by_task(task.id)
        assert ep is not None
        assert ep.outcome == "failed"
        assert ep.verification.get("passed", []) == []
        assert len(ep.verification.get("failed", [])) >= 1
    finally:
        engine.shutdown()


def test_unverified_work_failing_verification_never_becomes_completed_memory(tmp_path: Path):
    """A capability that succeeds at the IO layer but fails its VerificationSpec
    must fail the task and must never be stored as 'completed' or passed."""
    sb = _make_sandbox(tmp_path)
    engine = build_engine(tmp_path / "arion.db", sb, memory=True, cognition=True)
    try:
        task = Task(id="reg-unverified-1", goal_id="g-unver", description="read readme with impossible schema")
        task.steps = [
            PlanStep(
                index=0,
                intent="read readme",
                capability="filesystem.read",
                action="read",
                scope="filesystem:read",
                params={"path": "README.md"},
                verification=VerificationPolicy(
                    policy="schema_keys",
                    args={"keys": ["nonexistent_required_field"]},
                ),
            )
        ]
        task.status = TaskStatus.PLANNED
        engine.storage.save_task(task)

        result = engine.run_task(task.id)
        assert result.status == TaskStatus.FAILED
        assert result.steps[0].status == StepStatus.FAILED

        ep = engine.memory.get_episode_by_task(task.id)
        assert ep is not None
        assert ep.outcome == "failed"
        assert 0 not in ep.verification.get("passed", [])
        assert 0 in ep.verification.get("failed", [])
    finally:
        engine.shutdown()


def test_skipped_downstream_work_never_becomes_completed_memory(tmp_path: Path):
    """When step 0 fails and dependent step 1 is SKIPPED, the task must fail
    and neither step may be recorded as validated success."""
    sb = _make_sandbox(tmp_path)
    engine = build_engine(tmp_path / "arion.db", sb, memory=True, cognition=True)
    try:
        task = Task(id="reg-skipped-1", goal_id="g-skip", description="dependent chain with failing root")
        task.steps = [
            PlanStep(
                index=0,
                intent="read missing root",
                capability="filesystem.read",
                action="read",
                scope="filesystem:read",
                params={"path": "does_not_exist.md"},
            ),
            PlanStep(
                index=1,
                intent="read readme after root",
                capability="filesystem.read",
                action="read",
                scope="filesystem:read",
                params={"path": "README.md"},
                depends_on=[0],
            ),
        ]
        task.status = TaskStatus.PLANNED
        engine.storage.save_task(task)

        result = engine.run_task(task.id)
        assert result.status == TaskStatus.FAILED
        assert result.steps[0].status == StepStatus.FAILED
        assert result.steps[1].status in (StepStatus.SKIPPED, StepStatus.PENDING)

        ep = engine.memory.get_episode_by_task(task.id)
        assert ep is not None
        assert ep.outcome == "failed"
        assert ep.verification.get("passed", []) == []
    finally:
        engine.shutdown()
