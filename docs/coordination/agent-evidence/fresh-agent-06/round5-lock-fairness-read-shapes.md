# Fresh-06 — Round 5: bounded-read shapes for the lock-fairness gate (frozen pin)

**Source SHA:** `5c505a413de867d485a53ad8d66da5bd097cb9c2`, exported with `git archive` (586 files) to a disposable
directory. **Node:** `tests/test_lock_fairness_subprocess.py::test_three_subprocesses_fifo_order`.
**Environment:** CPython 3.11.2, pytest 9.2.0 from `WORKDIR/pylib` (`PYTHONPATH=<pylib>`), `arion` imported from the tree through the
working directory, no install. **Not CI.**
**Command (each shape):** `cd <tree> && PYTHONPATH=<pylib> PYTHONFAULTHANDLER=1 timeout -s ABRT 20 python3 -m pytest -p no:cacheprovider -rs <node>`
— the pin's own `addopts` already contains `-q`; a second `-q` suppresses pytest's final count line and was not used.
**Script:** `experiment-scripts/lock_read_shapes.sh`. The test file is never edited; each shape changes only what the `wait-write`
child of `scripts/_lock_demo_worker.py` does, through count-asserted anchors.

## 1. Shapes and results

| Shape | What the `wait-write` child does | Exit | Seconds | pytest final line | Stack at the 20 s bound |
|---|---|---:|---:|---|---|
| `S1_dead_before_marker` | raises `ImportError` before printing anything | **124** | 20.01 | none — still running | `test_lock_fairness_subprocess.py`, line 78, in `test_three_subprocesses_fifo_order` |
| `S2_dead_after_marker` | prints `QUEUED`, then `os._exit(1)` | 1 | 0.93 | `1 failed in 0.54s` | — |
| `S3_live_silent_before_marker` | `time.sleep(600)` before printing anything | **124** | 20.01 | none — still running | line 78, in `test_three_subprocesses_fifo_order` |
| `S4_live_silent_after_marker` | prints `QUEUED`, then `time.sleep(600)` | **124** | 20.01 | none — still running | line 41, in `_read_json` (called from line 96) |

`S2` fails with `AssertionError: worker did not emit JSON; lines=[]` at `tests/test_lock_fairness_subprocess.py:49`.
Exit 124 is `timeout`'s code for "still running at the bound"; the SIGABRT exists only so `faulthandler` prints the stack.

CPU over a 5 s bound (same trees, same command without the stack dump): `S1` `real=5.005 user=4.173 sys=0.584` — a **busy loop**;
`S3` `real=5.004 user=0.197 sys=0.028` and `S4` `real=5.004 user=0.210 sys=0.016` — **blocked** in `readline()`.

## 2. What each shape shows (code at the pin)

| Lines | Code | Behaviour |
|---|---|---|
| 77–81, 88–91, 131–134, 140–143 | `while b_queued is None: line = b.stdout.readline().strip()` | No deadline and no end-of-file check. A child that died before its marker makes `readline()` return `''` at once, so the loop never ends and burns CPU (`S1`). A live child that prints nothing blocks the loop in `readline()` (`S3`). |
| 40–48 (`_read_json`) | `while time.time() < deadline: line = proc.stdout.readline()` … `proc.wait(timeout=5)` | The deadline is tested only **between** reads. A child that has exited gives end-of-file, the loop breaks and the gate fails in under a second (`S2`). A live child that stops writing blocks the read past the 90 s deadline (`S4`). |
| 70, 126, 155 | `assert a.stdout.readline().strip() == "HOLDING"` / `"RELEASED"` | Single blocking reads with no timeout. |

At the pin `_read_json` contains no `terminate()` and its only wait is `proc.wait(timeout=5)`; the
`terminate()` → `wait(timeout=10)` → `kill()` sequence is in `tests/test_cli_scheduler_watch.py:128–132`, which is bounded.

## 3. Every blocking read of a child's stdout in the pin's tests

| Kind | Sites |
|---|---|
| Marker loop, no deadline, no EOF check | `tests/test_lock_fairness_subprocess.py:77–81, 88–91, 131–134, 140–143` |
| Deadline loop around a blocking read | `tests/test_lock_fairness_subprocess.py:40–48` |
| Single read, no timeout | `tests/test_lock_fairness_subprocess.py:70, 126, 155`; `tests/test_lock_waiting_subprocess.py:45, 75`; `tests/test_multi_process_scheduler.py:239, 299`; `tests/test_telemetry_restart.py:56` |
| Same patterns in scripts (not tests) | `scripts/demo_adr022_lock_wait.py:164, 185`; `scripts/demo_adr023_lock_fairness.py:97, 106, 140, 178, 197, 218` |

## 4. Reading

A child that dies **after** its marker fails the gate quickly; a child that dies **before** its marker, or a live child that
stops writing, does not. The two round-5 statements about this file are therefore both true of different loops: Fresh-06's
CSHI-04 / SHI-03 (hang reproduced, `S1`) and Agent 29's CH-03 ("a dead child fails fast", `S2`). `S4` shows that
`_read_json`'s deadline does not bound a live silent child.
