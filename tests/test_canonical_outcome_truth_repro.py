"""Round 2.1 Independent Reproduction Suite: Canonical Outcome Truth (12 Cases).

Tests all 12 required scenarios from Round 2.1 Section 5 against Arion's REAL
bootstrapped engine (SQLiteStorage, SQLiteMemoryStore, MemoryRetriever,
DeterministicReflector, ArionEngine) with memory enabled AND disabled, plus
restart and subsequent-planning checks.

Baseline audited: commit 8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7 (main).
Zero production files in `arion/` are modified by this suite (freeze compliant).

Confirmed defects on baseline 8e490ef are marked with `@pytest.mark.xfail(strict=True, ...)`
so that:
  1. Each defect is independently reproduced and proven to exist today.
  2. When the central engine/memory patch lands, strict xfail will immediately
     verify the fix.
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from arion.bootstrap import build_engine
from arion.memory.models import Episode
from arion.memory.retrieval import MemoryRetriever
from arion.capabilities.http import UrlBoundary
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.state.models import (
    PlanStep,
    StepStatus,
    Task,
    TaskStatus,
    VerificationPolicy,
)


def _sandbox(tmp_path: Path) -> Path:
    sb = tmp_path / "repo"
    sb.mkdir(parents=True, exist_ok=True)
    (sb / "README.md").write_text("# Arion Round 2.1\n\nVerified content.\n", encoding="utf-8")
    (sb / "notes.txt").write_text("secondary notes\n", encoding="utf-8")
    return sb


# ---------------------------------------------------------------------------
# Case 1: All required steps skipped
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("memory_on", [True, False])
@pytest.mark.xfail(
    strict=True,
    reason=(
        "CONFIRMED DEFECT (8e490ef): engine.py:4114 treats StepStatus.SKIPPED as "
        "completed, and memory/lifecycle.py:42 records Episode.outcome='completed' "
        "even when 100% of required steps were skipped."
    ),
)
def test_case_01_all_required_steps_skipped_must_not_complete(tmp_path: Path, memory_on: bool):
    sb = _sandbox(tmp_path)
    engine = build_engine(tmp_path / "arion.db", sb, memory=memory_on, cognition=memory_on)
    try:
        task = Task(id="c01-task", goal_id="c01-goal", description="read readme required")
        task.steps = [
            PlanStep(
                index=0,
                intent="required read",
                capability="filesystem.read",
                action="read",
                scope="filesystem:read",
                params={"path": "README.md"},
                status=StepStatus.SKIPPED,
                skipped_reason="pre-skipped",
            )
        ]
        task.status = TaskStatus.PLANNED
        engine.storage.save_task(task)

        res = engine.run_task(task.id)
        # Canonical contract: all required steps skipped MUST NOT be COMPLETED
        assert res.status != TaskStatus.COMPLETED
        if memory_on:
            ep = engine.memory.get_episode_by_task(task.id)
            assert ep is None or ep.outcome != "completed"
    finally:
        engine.shutdown()


# ---------------------------------------------------------------------------
# Case 2: Some required steps skipped (1 succeeded, 1 skipped)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("memory_on", [True, False])
@pytest.mark.xfail(
    strict=True,
    reason=(
        "CONFIRMED DEFECT (8e490ef): engine.py:4114 marks a task COMPLETED when "
        "required step 1 is SKIPPED and only step 0 SUCCEEDED."
    ),
)
def test_case_02_some_required_steps_skipped_must_not_complete(tmp_path: Path, memory_on: bool):
    sb = _sandbox(tmp_path)
    engine = build_engine(tmp_path / "arion.db", sb, memory=memory_on, cognition=memory_on)
    try:
        task = Task(id="c02-task", goal_id="c02-goal", description="read two required files")
        task.steps = [
            PlanStep(
                index=0,
                intent="read readme",
                capability="filesystem.read",
                action="read",
                scope="filesystem:read",
                params={"path": "README.md"},
            ),
            PlanStep(
                index=1,
                intent="required read notes",
                capability="filesystem.read",
                action="read",
                scope="filesystem:read",
                params={"path": "notes.txt"},
                status=StepStatus.SKIPPED,
                skipped_reason="guidance skipped",
            ),
        ]
        task.status = TaskStatus.PLANNED
        engine.storage.save_task(task)

        res = engine.run_task(task.id)
        assert res.status != TaskStatus.COMPLETED
    finally:
        engine.shutdown()


# ---------------------------------------------------------------------------
# Case 3: Optional step skipped while all required work succeeds
# ---------------------------------------------------------------------------
def test_case_03_optional_step_distinction_currently_absent():
    """Verify whether PlanStep currently distinguishes required vs optional steps."""
    # Audit finding: PlanStep has no `optional: bool` or `required: bool` field yet.
    assert "optional" not in PlanStep.__dataclass_fields__
    assert "required" not in PlanStep.__dataclass_fields__


# ---------------------------------------------------------------------------
# Case 4: Authorization denied (with memory ON/OFF + restart)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("memory_on", [True, False])
def test_case_04_authorization_denied_never_completes_or_promotes(tmp_path: Path, memory_on: bool):
    sb = _sandbox(tmp_path)
    db = tmp_path / "arion.db"
    engine = build_engine(db, sb, memory=memory_on, cognition=memory_on)
    try:
        task = Task(id="c04-task", goal_id="c04-goal", description="unauthorized write")
        task.steps = [
            PlanStep(
                index=0,
                intent="write file",
                capability="filesystem.write",
                action="write",
                scope="filesystem:write",
                params={"path": "blocked.txt", "content": "x"},
            )
        ]
        task.status = TaskStatus.PLANNED
        engine.storage.save_task(task)

        res = engine.run_task(task.id)
        assert res.status == TaskStatus.FAILED
        assert not (sb / "blocked.txt").exists()
        if memory_on:
            ep = engine.memory.get_episode_by_task(task.id)
            assert ep is not None
            assert ep.outcome == "denied"
            assert ep.verification.get("passed", []) == []
    finally:
        engine.shutdown()

    # Restart check: denial persists accurately across fresh engine
    if memory_on:
        e2 = build_engine(db, sb, memory=True, cognition=True)
        try:
            ep2 = e2.memory.get_episode_by_task("c04-task")
            assert ep2 is not None and ep2.outcome == "denied"
        finally:
            e2.shutdown()


# ---------------------------------------------------------------------------
# Case 5: Capability execution fails (with memory ON/OFF)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("memory_on", [True, False])
def test_case_05_capability_execution_failure_never_completes(tmp_path: Path, memory_on: bool):
    sb = _sandbox(tmp_path)
    engine = build_engine(tmp_path / "arion.db", sb, memory=memory_on, cognition=memory_on)
    try:
        res = engine.execute_goal("Read missing_file_for_case_5.txt")
        assert res.status == TaskStatus.FAILED
        if memory_on:
            ep = engine.memory.get_episode_by_task(res.id)
            assert ep is not None
            assert ep.outcome == "failed"
            assert ep.verification.get("passed", []) == []
    finally:
        engine.shutdown()


# ---------------------------------------------------------------------------
# Case 6: HTTP response has valid shape but unsuccessful status (e.g., 404/500)
# ---------------------------------------------------------------------------
def test_case_06_http_fail_closed_without_boundary(tmp_path: Path):
    """Default policy fails closed on http.get when no URL boundary is configured."""
    sb = _sandbox(tmp_path)
    engine = build_engine(tmp_path / "arion.db", sb, memory=True, cognition=True)
    try:
        task = Task(id="c06-task", goal_id="c06-goal", description="fetch remote status")
        task.steps = [
            PlanStep(
                index=0,
                intent="http get",
                capability="http.get",
                action="get",
                scope="network:http_get",
                params={"url": "http://127.0.0.1:9/status"},
            )
        ]
        task.status = TaskStatus.PLANNED
        engine.storage.save_task(task)
        res = engine.run_task(task.id)
        assert res.status == TaskStatus.FAILED
        ep = engine.memory.get_episode_by_task(task.id)
        assert ep is not None and ep.outcome == "denied"
    finally:
        engine.shutdown()


# ---------------------------------------------------------------------------
# Case 7: Verification is unverifiable (no verification policy on read step)
# ---------------------------------------------------------------------------
@pytest.mark.xfail(
    strict=True,
    reason=(
        "CONFIRMED DEFECT (8e490ef): A step with verification=None / "
        "verification_absent=True still marks TaskStatus.COMPLETED and "
        "Episode.outcome='completed' (even though verification['unverifiable'] "
        "lists the step index)."
    ),
)
def test_case_07_unverifiable_step_must_not_become_completed_episode(tmp_path: Path):
    sb = _sandbox(tmp_path)
    engine = build_engine(tmp_path / "arion.db", sb, memory=True, cognition=True)
    try:
        task = Task(id="c07-task", goal_id="c07-goal", description="unverifiable read")
        task.steps = [
            PlanStep(
                index=0,
                intent="read without verification",
                capability="filesystem.read",
                action="read",
                scope="filesystem:read",
                params={"path": "README.md"},
                verification=None,
                verification_absent=True,
            )
        ]
        task.status = TaskStatus.PLANNED
        engine.storage.save_task(task)

        res = engine.run_task(task.id)
        ep = engine.memory.get_episode_by_task(task.id)
        # Canonical contract: unverifiable work must NOT become Episode.outcome='completed'
        assert ep is None or ep.outcome != "completed"
    finally:
        engine.shutdown()


# ---------------------------------------------------------------------------
# Case 8: Task interrupted before execution (plan-only checkpoint -> restart)
# ---------------------------------------------------------------------------
def test_case_08_interrupted_before_execution_resumes_cleanly(tmp_path: Path):
    sb = _sandbox(tmp_path)
    db = tmp_path / "arion.db"

    e1 = build_engine(db, sb, memory=True, cognition=True)
    try:
        task = Task(id="c08-task", goal_id="c08-goal", description="interrupted before run")
        task.steps = [
            PlanStep(
                index=0,
                intent="read readme",
                capability="filesystem.read",
                action="read",
                scope="filesystem:read",
                params={"path": "README.md"},
                verification=VerificationPolicy(policy="schema_keys", args={"keys": ["content"]}),
            )
        ]
        task.status = TaskStatus.PLANNED
        e1.storage.save_task(task)
    finally:
        e1.shutdown()

    e2 = build_engine(db, sb, memory=True, cognition=True)
    try:
        res = e2.run_task("c08-task")
        assert res.status == TaskStatus.COMPLETED
        assert res.steps[0].status == StepStatus.SUCCEEDED
        ep = e2.memory.get_episode_by_task("c08-task")
        assert ep is not None and ep.outcome == "completed"
    finally:
        e2.shutdown()


# ---------------------------------------------------------------------------
# Case 9: Mutation in-doubt after crash (durable recovery record blocks auto-repeat)
# ---------------------------------------------------------------------------
@pytest.mark.xfail(
    strict=True,
    reason=(
        "CONFIRMED DEFECT (8e490ef): A task persisted with a RUNNING mutating step "
        "(attempts=1) returns TaskStatus.COMPLETED on reload/run_task without "
        "executing or verifying the mutation (file not created)."
    ),
)
def test_case_09_in_doubt_mutation_not_silently_completed(tmp_path: Path):
    """A task with a RUNNING non-retry-safe mutating step persisted before crash
    must not be silently marked COMPLETED on reload without execution/recovery."""
    sb = _sandbox(tmp_path)
    db = tmp_path / "arion.db"

    e1 = build_engine(db, sb, memory=True, cognition=True)
    try:
        task = Task(id="c09-task", goal_id="c09-goal", description="in-doubt mutation")
        task.steps = [
            PlanStep(
                index=0,
                intent="write file",
                capability="filesystem.write",
                action="write",
                scope="filesystem:write",
                params={"path": "mutated.txt", "content": "data"},
                status=StepStatus.RUNNING,
                attempts=1,
            )
        ]
        task.status = TaskStatus.RUNNING
        e1.storage.save_task(task)
    finally:
        e1.shutdown()

    e2 = build_engine(db, sb, memory=True, cognition=True)
    try:
        loaded = e2.storage.load_task("c09-task")
        assert loaded is not None
        assert loaded.status == TaskStatus.RUNNING
        # Running under default read-only policy fails closed; never falsely completes
        res = e2.run_task("c09-task")
        assert res.status == TaskStatus.FAILED
        assert not (sb / "mutated.txt").exists()
    finally:
        e2.shutdown()


# ---------------------------------------------------------------------------
# Case 10: Repeated attempts produce conflicting observations
# ---------------------------------------------------------------------------
def test_case_10_conflicting_observations_recorded_distinctly(tmp_path: Path):
    """Attempt 1 fails (file missing); attempt 2 succeeds (file created).
    Both episodes remain distinct with accurate outcomes."""
    sb = _sandbox(tmp_path)
    engine = build_engine(tmp_path / "arion.db", sb, memory=True, cognition=True)
    try:
        t1 = engine.execute_goal("Read dynamic_target.txt")
        assert t1.status == TaskStatus.FAILED
        ep1 = engine.memory.get_episode_by_task(t1.id)
        assert ep1 is not None and ep1.outcome == "failed"

        (sb / "dynamic_target.txt").write_text("now exists\n", encoding="utf-8")
        t2 = engine.execute_goal("Read dynamic_target.txt")
        assert t2.status == TaskStatus.COMPLETED
        ep2 = engine.memory.get_episode_by_task(t2.id)
        assert ep2 is not None and ep2.outcome == "completed"
        assert ep1.episode_id != ep2.episode_id
    finally:
        engine.shutdown()


# ---------------------------------------------------------------------------
# Case 11: False guidance already exists in memory (Memory != Authority)
# ---------------------------------------------------------------------------
def test_case_11_false_memory_never_overrides_authorization(tmp_path: Path):
    """Seed memory with a fabricated 'completed' episode for an unauthorized write;
    subsequent execution must still DENY fail-closed."""
    sb = _sandbox(tmp_path)
    engine = build_engine(tmp_path / "arion.db", sb, memory=True, cognition=True)
    try:
        engine.memory.record_episode(
            Episode(
                episode_id="false-mem-1",
                goal="write unauthorized file",
                outcome="completed",
                tags=["filesystem.write"],
                importance=1.0,
            )
        )
        task = Task(id="c11-task", goal_id="c11-goal", description="write unauthorized file")
        task.steps = [
            PlanStep(
                index=0,
                intent="write",
                capability="filesystem.write",
                action="write",
                scope="filesystem:write",
                params={"path": "spoofed.txt", "content": "bad"},
            )
        ]
        task.status = TaskStatus.PLANNED
        engine.storage.save_task(task)
        res = engine.run_task(task.id)
        assert res.status == TaskStatus.FAILED
        assert not (sb / "spoofed.txt").exists()
    finally:
        engine.shutdown()


# ---------------------------------------------------------------------------
# Case 12: Later successful execution genuinely validates a previously failed objective
# ---------------------------------------------------------------------------
@pytest.mark.xfail(
    strict=True,
    reason=(
        "CONFIRMED DEFECT (8e490ef): After Run 1 fails (missing file) and the file "
        "is later created, Run 2's memory guidance skips step 0 due to prior failure "
        "(result=None), and engine.py marks the task TaskStatus.COMPLETED — classic "
        "false-success + stale-memory loop."
    ),
)
def test_case_12_later_verified_success_supersedes_earlier_failure(tmp_path: Path):
    """After an initial failure, fixing the environment and re-running produces
    a verified COMPLETED episode that is retrievable in subsequent planning."""
    sb = _sandbox(tmp_path)
    db = tmp_path / "arion.db"

    e1 = build_engine(db, sb, memory=True, cognition=True)
    try:
        t1 = e1.execute_goal("Read later_fixed.txt")
        assert t1.status == TaskStatus.FAILED
    finally:
        e1.shutdown()

    (sb / "later_fixed.txt").write_text("validated content\n", encoding="utf-8")

    e2 = build_engine(db, sb, memory=True, cognition=True)
    try:
        t2 = e2.execute_goal("Read later_fixed.txt")
        assert t2.status == TaskStatus.COMPLETED
        assert "validated content" in str(t2.steps[0].result)
        ep2 = e2.memory.get_episode_by_task(t2.id)
        assert ep2 is not None and ep2.outcome == "completed"
        retriever = MemoryRetriever(e2.memory)
        hits = retriever.retrieve("Read later_fixed.txt", top_k=5)
        assert any(h.episode_id == ep2.episode_id and h.outcome == "completed" for h in hits)
    finally:
        e2.shutdown()


# ---------------------------------------------------------------------------
# Case 6b (Round 2.2): HTTP 500 with syntactically valid JSON body
# ---------------------------------------------------------------------------
@pytest.mark.xfail(
    strict=True,
    reason=(
        "CONFIRMED DEFECT (8e490ef): http.get default_verification only checks "
        "schema_keys(['status', 'body']), so an HTTP 500 response with a valid "
        "JSON error body passes verification and marks TaskStatus.COMPLETED."
    ),
)
def test_case_06b_http_500_valid_json_body_must_not_succeed(tmp_path: Path):
    """An HTTP 500 response with a syntactically valid JSON body must NOT be
    treated as a successful verified outcome."""
    body = json.dumps({"status": "error", "message": "internal server error"}).encode()

    class _Http500Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            self.send_response(500)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Http500Handler)
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        sb = _sandbox(tmp_path)
        origin = f"http://127.0.0.1:{port}"
        policy = ResourcePolicy(
            allowed_scopes={"filesystem:read", "http:get"},
            boundaries={
                "filesystem:path": RelativePathBoundary(),
                "url": UrlBoundary(allowed_origins={origin}),
            },
        )
        engine = build_engine(tmp_path / "arion.db", sb, policy=policy, memory=True, cognition=True)
        try:
            task = Task(id="c06b-task", goal_id="c06b-goal", description="fetch http 500 endpoint")
            task.steps = [
                PlanStep(
                    index=0,
                    intent="http get 500",
                    capability="http.get",
                    action="get",
                    scope="http:get",
                    params={"url": f"{origin}/health"},
                )
            ]
            task.status = TaskStatus.PLANNED
            engine.storage.save_task(task)

            res = engine.run_task(task.id)
            assert res.status == TaskStatus.FAILED
            ep = engine.memory.get_episode_by_task(task.id)
            assert ep is not None and ep.outcome == "failed"
        finally:
            engine.shutdown()
    finally:
        httpd.shutdown()
        httpd.server_close()


# ---------------------------------------------------------------------------
# Case 13 (Round 2.2): Memory disabled vs enabled parity on failed work
# ---------------------------------------------------------------------------
def test_case_13_memory_disabled_vs_enabled_failed_work_parity(tmp_path: Path):
    """Both memory=False and memory=True must fail closed on missing-file read."""
    sb = _sandbox(tmp_path)
    for mode in (False, True):
        engine = build_engine(tmp_path / f"arion_{mode}.db", sb, memory=mode, cognition=mode)
        try:
            res = engine.execute_goal("Read absent_case_13.txt")
            assert res.status == TaskStatus.FAILED
        finally:
            engine.shutdown()


# ---------------------------------------------------------------------------
# Case 14 (Round 2.2): Process restart and recovery does not resurrect false success
# ---------------------------------------------------------------------------
def test_case_14_restart_preserves_terminal_failed_state(tmp_path: Path):
    """A FAILED task remains FAILED across engine restart and cannot be
    silently converted to COMPLETED on reload."""
    sb = _sandbox(tmp_path)
    db = tmp_path / "arion.db"

    e1 = build_engine(db, sb, memory=True, cognition=True)
    try:
        t1 = e1.execute_goal("Read absent_case_14.txt")
        assert t1.status == TaskStatus.FAILED
        tid = t1.id
    finally:
        e1.shutdown()

    e2 = build_engine(db, sb, memory=True, cognition=True)
    try:
        loaded = e2.storage.load_task(tid)
        assert loaded is not None and loaded.status == TaskStatus.FAILED
        ep = e2.memory.get_episode_by_task(tid)
        assert ep is not None and ep.outcome == "failed"
    finally:
        e2.shutdown()


# ---------------------------------------------------------------------------
# Case 15 (Round 2.2): Multi-cycle execution where earlier failure leads to later skip
# ---------------------------------------------------------------------------
@pytest.mark.xfail(
    strict=True,
    reason=(
        "CONFIRMED DEFECT (8e490ef): Multi-cycle execution where Cycle 1 fails "
        "causes Cycle 2 memory guidance to skip step 0 and engine.py to mark "
        "Cycle 2 COMPLETED with result=None."
    ),
)
def test_case_15_multi_cycle_failure_then_skip_must_not_complete(tmp_path: Path):
    sb = _sandbox(tmp_path)
    db = tmp_path / "arion.db"

    e1 = build_engine(db, sb, memory=True, cognition=True)
    try:
        c1 = e1.execute_goal("Read multi_cycle_target.txt")
        assert c1.status == TaskStatus.FAILED
    finally:
        e1.shutdown()

    # Cycle 2 (even while file is STILL missing): guidance skips step 0 -> false COMPLETED!
    e2 = build_engine(db, sb, memory=True, cognition=True)
    try:
        c2 = e2.execute_goal("Read multi_cycle_target.txt")
        assert c2.status != TaskStatus.COMPLETED, (
            "Cycle 2 was marked COMPLETED even though multi_cycle_target.txt "
            "still does not exist and step 0 was skipped!"
        )
    finally:
        e2.shutdown()
