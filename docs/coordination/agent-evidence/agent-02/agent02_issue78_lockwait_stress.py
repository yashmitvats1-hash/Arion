#!/usr/bin/env python3
"""Agent 2 (Issue #78, Phase A) - stress the suspected flake node's scenario.

Runs the exact scenario of
tests/test_concurrency_model.py::test_crash_mid_flight_restart_resumes_without_duplicate
N times in one process, optionally with CPU-hog processes competing for the machine, and counts

  * runs where the reloaded task row has no lock_wait (the assertion at line 722 would fail),
  * runs where the engine emitted an "error" event "persist lock wait failed" (a swallowed
    save_task failure inside arion/orchestration/engine.py::_persist_lock_wait),
  * runs where the resumed engine did not complete with exactly two mutation attempts.

Nothing in the repository is modified; the test module is imported for its helpers only.
Run:  cd <frozen tree> && PYTHONPATH=<frozen tree> python <this file> [N] [hogs]
"""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import tempfile
import threading
import time

sys.path.insert(0, str(pathlib.Path.cwd() / "tests"))
import test_concurrency_model as m  # noqa: E402


def one() -> dict:
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="a02-lws-"))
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
                                 "filesystem.write", "write", "proc-holder", 3600.0, now=None)
    planner = m.TwoStepPlanner([
        ("write a", "filesystem.write", "write", "filesystem:write",
         {"path": "a.txt", "content": "x", "overwrite": True},
         m.VerificationPolicy("write_verified")),
        ("write b", "filesystem.write", "write", "filesystem:write",
         {"path": "b.txt", "content": "y", "overwrite": True},
         m.VerificationPolicy("write_verified")),
    ])
    engine, gm, storage, _ = m._engine(db, sb, planner,
                                       write_cap=m.SlowWriteCapability(sb, sleep=0.05),
                                       max_concurrency=2, sleeper=CrashSleeper(),
                                       approve_required=False)
    engine.lock_wait_max_seconds = 30.0
    engine.lock_wait_backoff_base = 0.01
    engine.lock_wait_backoff_max = 0.02
    # read-only tracing of the durable task-row writers (no behaviour change)
    trace: list[str] = []
    orig_save = engine.storage.save_task
    orig_load = engine.storage.load_task

    def traced_save(task, *a, **k):
        fr = sys._getframe(1)
        trace.append(f"save rev={task.revision} lock_wait={'set' if task.lock_wait else 'None'} "
                     f"steps={[st.status.value for st in task.steps]} "
                     f"by={threading.current_thread().name} caller={fr.f_code.co_name}:{fr.f_lineno}")
        return orig_save(task, *a, **k)

    def traced_load(task_id, *a, **k):
        row = orig_load(task_id, *a, **k)
        fr = sys._getframe(1)
        trace.append(f"load rev={getattr(row, 'revision', None)} "
                     f"lock_wait={'set' if getattr(row, 'lock_wait', None) else 'None'} "
                     f"by={threading.current_thread().name} caller={fr.f_code.co_name}:{fr.f_lineno}")
        return row

    engine.storage.save_task = traced_save
    engine.storage.load_task = traced_load
    gid = engine.submit_goal("write a and b").id
    from arion.state.models import Task as task_cls
    orig_setattr = task_cls.__setattr__

    def traced_setattr(self, name, value):
        if name == "lock_wait" and value is None:
            fr = sys._getframe(1)
            trace.append(f"in-memory lock_wait=None by={threading.current_thread().name} "
                         f"caller={fr.f_code.co_name}:{fr.f_lineno}")
        orig_setattr(self, name, value)

    task_cls.__setattr__ = traced_setattr
    raised = None
    try:
        engine.run_goal(gid)
    except RuntimeError as exc:
        raised = str(exc)
    task = gm.task_history(gid)[-1]
    persist_errors = [str(e.detail)[:160] for e in engine.storage.list_events()
                      if e.kind == "error" and "persist lock wait failed" in str(e.detail)]
    out = {
        "raised": raised,
        "task_status": task.status.value,
        "steps": [s.status.value for s in task.steps],
        "lock_wait": task.lock_wait,
        "persist_errors": persist_errors,
        "trace": trace,
    }
    task_cls.__setattr__ = orig_setattr
    import sqlite3

    def waiter_rows() -> list[list]:
        try:
            conn = sqlite3.connect(db)
            rows = [list(r) for r in conn.execute(
                "SELECT waiter_id, status, attempts, seq, deadline FROM mutation_lock_waiters "
                "ORDER BY rowid").fetchall()]
            conn.close()
            return rows
        except Exception as exc:  # pragma: no cover
            return [[f"query failed: {exc}"]]

    out["waiter_rows_before_resume"] = waiter_rows()
    engine.storage.close()
    holder.release(holder_lock.lock_id, "proc-holder")
    holder.close()
    engine2, gm2, storage2, _ = m._engine(db, sb, planner,
                                          write_cap=m.SlowWriteCapability(sb, sleep=0.05),
                                          max_concurrency=2, approve_required=False)
    final = engine2.run_goal(gid)
    out["resume"] = final.status.value
    out["waiter_rows_after_resume"] = waiter_rows()
    out["attempts"] = len([e for e in storage2.list_events() if e.kind == "mutation.attempted"])
    engine2.storage.close()
    return out


def main() -> int:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    hogs = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    procs = [subprocess.Popen([sys.executable, "-c", "while True: pass"]) for _ in range(hogs)]
    bad_lock_wait, persist_err, bad_resume, other = [], [], [], []
    control_trace: list[str] | None = None
    t0 = time.time()
    try:
        for i in range(n):
            try:
                r = one()
            except Exception as exc:  # a scenario-level exception is itself a result
                other.append({"run": i, "exception": repr(exc)[:300]})
                continue
            if r["lock_wait"] is None:
                bad_lock_wait.append({"run": i, **r})
            elif control_trace is None:
                control_trace = r["trace"]
            if r["persist_errors"]:
                persist_err.append({"run": i, **r})
            if r["resume"] != "completed" or r["attempts"] != 2:
                bad_resume.append({"run": i, **r})
            if r["raised"] is None or r["steps"] != ["succeeded", "pending"]:
                other.append({"run": i, **r})
    finally:
        for p in procs:
            p.kill()
    print(json.dumps({
        "runs": n, "cpu_hogs": hogs, "elapsed_s": round(time.time() - t0, 1),
        "runs_with_no_durable_lock_wait": len(bad_lock_wait),
        "runs_with_swallowed_persist_error": len(persist_err),
        "runs_with_bad_resume": len(bad_resume),
        "runs_with_other_deviation": len(other),
        "details_no_lock_wait": [{**d, "trace": d["trace"][-22:]} for d in bad_lock_wait[:3]],
        "control_trace_last_saves": (control_trace[-8:] if control_trace else None),
        "details_persist_error": persist_err[:5],
        "details_bad_resume": bad_resume[:5],
        "details_other": other[:5],
    }, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
