"""Deterministic reproduction of the lock_wait slot race.

step1 (b.txt) waits on a foreign lock; step0 (a.txt) is slowed down just
before its own lock acquisition so that its SUCCESS lands after step1's
second persisted wait.  The unguarded engine clears the task-level
lock_wait slot on step0's success, erasing step1's durable wait budget.
"""
import pathlib
import sys
import tempfile
import time

sys.path.insert(0, ".")

import arion.orchestration.engine as eng

_orig = eng.ArionEngine._build_authz_request


def _slow_for_a(self, task, step, spec):
    if (step.params or {}).get("path") == "a.txt":
        time.sleep(0.05)  # let step1 persist its second wait first
    return _orig(self, task, step, spec)


eng.ArionEngine._build_authz_request = _slow_for_a

import tests.test_concurrency_model as t  # noqa: E402

with tempfile.TemporaryDirectory() as d:
    try:
        t.test_crash_mid_flight_restart_resumes_without_duplicate(pathlib.Path(d))
    except BaseException as exc:
        print("FAIL:", type(exc).__name__, repr(str(exc))[:200])
        raise SystemExit(1)
print("PASS")
