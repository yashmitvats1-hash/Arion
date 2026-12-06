#!/usr/bin/env python3
"""Agent 2 (Issue #78, Phase A) - probe for the one unexplained full-suite failure.

Fresh-01 (PR #73) lost the header of its one failing full-suite run; the surviving assertion
context points at tests/test_concurrency_model.py::test_crash_mid_flight_restart_resumes_without_duplicate
line 722:  assert task.lock_wait is not None and task.lock_wait["resource"] == "b.txt"
with step0 SUCCEEDED, step1 PENDING and task status RUNNING. 25 isolated repetitions pass.

This probe does NOT edit the test or the product. It imports the test module's own helpers in a
disposable tree of the frozen SHA and runs the same scenario twice:

  V0 control      - exactly the test's scenario; lock_wait must be durable.
  V1 persistence  - the engine's storage.save_task raises sqlite3.OperationalError("database is
                    locked") for the FIRST call made while task.lock_wait is set, i.e. exactly the
                    write that arion/orchestration/engine.py::_persist_lock_wait performs inside a
                    try/except that only emits an "error" event.

It then reports what the durable rows and the event log contain, and what a resumed engine does.
Run:  cd <frozen tree> && PYTHONPATH=<frozen tree> python <this file>
"""
from __future__ import annotations

import json
import pathlib
import sqlite3
import sys
import tempfile
import time

sys.path.insert(0, str(pathlib.Path.cwd() / "tests"))
import test_concurrency_model as m  # noqa: E402  (the candidate's own helpers, read-only)


def scenario(fail_lock_wait_save: bool) -> dict:
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="a02-lw-"))
    sb = m._sandbox(tmp)
    db = tmp / "q.db"

    class CrashSleeper:
        def __init__(self):
            self.n = 0

        def __call__(self, seconds):
            self.n += 1
            if self.n > 1:
                raise RuntimeError("simulated crash while waiting for mutation lock")
            time.sleep(seconds)

    holder = m.SQLiteStorage(db)
    holder_lock = holder.acquire(m.FS, m.canonical_resource(m.FS, "b.txt"),
                                 "filesystem.write", "write", "proc-holder",
                                 3600.0, now=None)
    planner = m.TwoStepPlanner([
        ("write a", "filesystem.write", "write", "filesystem:write",
         {"path": "a.txt", "content": "x", "overwrite": True},
         m.VerificationPolicy("write_verified")),
        ("write b", "filesystem.write", "write", "filesystem:write",
         {"path": "b.txt", "content": "y", "overwrite": True},
         m.VerificationPolicy("write_verified")),
    ])
    write_cap = m.SlowWriteCapability(sb, sleep=0.05)
    engine, gm, storage, _ = m._engine(db, sb, planner, write_cap=write_cap,
                                       max_concurrency=2, sleeper=CrashSleeper(),
                                       approve_required=False)
    engine.lock_wait_max_seconds = 30.0
    engine.lock_wait_backoff_base = 0.01
    engine.lock_wait_backoff_max = 0.02
    state = {"failed": False}
    if fail_lock_wait_save:
        orig = engine.storage.save_task

        def patched(task, *a, **k):
            if getattr(task, "lock_wait", None) is not None and not state["failed"]:
                state["failed"] = True
                raise sqlite3.OperationalError("database is locked")
            return orig(task, *a, **k)

        engine.storage.save_task = patched
    gid = engine.submit_goal("write a and b").id
    raised = None
    try:
        engine.run_goal(gid)
    except RuntimeError as exc:
        raised = str(exc)
    task = gm.task_history(gid)[-1]
    events = engine.storage.list_events()
    errors = [e.detail for e in events if e.kind == "error"]
    waiter_rows = []
    try:
        conn = sqlite3.connect(db)
        waiter_rows = conn.execute(
            "SELECT waiter_id, status, attempts, seq FROM mutation_lock_waiters").fetchall()
        conn.close()
    except Exception as exc:  # pragma: no cover
        waiter_rows = [f"query failed: {exc}"]
    out = {
        "variant": "V1 persistence failure injected" if fail_lock_wait_save else "V0 control",
        "save_task_failure_injected": state["failed"],
        "run_goal_raised": raised,
        "task_status": task.status.value,
        "step_statuses": [s.status.value for s in task.steps],
        "durable_task_lock_wait": task.lock_wait,
        "in_memory_lock_wait": None,
        "error_events": [str(d)[:200] for d in errors],
        "waiter_rows": [list(r) if not isinstance(r, str) else r for r in waiter_rows],
        "assertion_line_722_would_pass": task.lock_wait is not None,
    }
    engine.storage.close()
    holder.release(holder_lock.lock_id, "proc-holder")
    holder.close()

    # resume with a fresh engine, as the test does
    engine2, gm2, storage2, _ = m._engine(db, sb, planner,
                                          write_cap=m.SlowWriteCapability(sb, sleep=0.05),
                                          max_concurrency=2, approve_required=False)
    final = engine2.run_goal(gid)
    attempts = [e for e in storage2.list_events() if e.kind == "mutation.attempted"]
    try:
        conn = sqlite3.connect(db)
        out["waiter_rows_after_resume"] = [list(r) for r in conn.execute(
            "SELECT waiter_id, status, attempts, seq FROM mutation_lock_waiters").fetchall()]
        conn.close()
    except Exception as exc:  # pragma: no cover
        out["waiter_rows_after_resume"] = f"query failed: {exc}"
    out["resume_goal_status"] = final.status.value
    out["resume_mutation_attempts"] = len(attempts)
    out["a_txt"] = (sb / "a.txt").read_text(encoding="utf-8") if (sb / "a.txt").exists() else None
    out["b_txt"] = (sb / "b.txt").read_text(encoding="utf-8") if (sb / "b.txt").exists() else None
    engine2.storage.close()
    return out


def main() -> int:
    import arion
    print(f"# arion.__file__ = {arion.__file__}")
    for fail in (False, True):
        result = scenario(fail)
        print(json.dumps(result, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
