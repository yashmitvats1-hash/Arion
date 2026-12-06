# Fresh-06 — static-scan commands and counts (subprocess inventory)

**Tested source SHA:** `77dad38ed05e4992a471f86c205a626e96ab81a0` (`main`), working tree `/home/user/Arion`.
**Label:** baseline / interim / non-canonical (no canonical candidate ref existed).
**Method:** read-only source analysis (`grep`, `sed`, Python `ast` over `tests/**/*.py`). No test was executed for this
annex; executed cases are in `controls-and-experiments.md`.

| # | Command (run from repo root) | Exit | Count / result |
|---:|---|---:|---|
| 1 | `grep -rlE "^\s*(import subprocess\|from subprocess import\|import multiprocessing\|from multiprocessing import)" tests scripts` | 0 | **28 files**: 19 under `tests/`, 9 under `scripts/` |
| 2 | `grep -rl "subprocess" tests scripts` | 0 | 37 files (adds `tests/test_append_capability.py`, `tests/test_write_capability.py`, 4 demo scripts that only *mention* subprocess in prose, and 3 worker scripts) |
| 3 | `grep -rnE "os\.fork\(\|os\.system\(\|os\.popen\(\|ProcessPoolExecutor\|multiprocessing\.\|create_subprocess_(exec\|shell)" tests scripts arion` | 1 | **0 matches** — no fork/multiprocessing/asyncio-subprocess children anywhere |
| 4 | `grep -rnE "subprocess\|os\.fork\|os\.system\|os\.popen" arion` | 0 | **5 matches, all prose** in docstrings/comments (`arion/capabilities/append.py:9`, `arion/capabilities/git.py:13`, `arion/capabilities/write.py:9`, `arion/orchestration/engine.py:1180`, `arion/orchestration/scheduler.py:34`) — production code spawns nothing |
| 5 | `grep -rn "arion\.__file__" . --include=*.py` | **1** | **0 matches** — no test, script or probe on `main` reports the child's imported `arion.__file__` |
| 6 | `grep -rniE "attest" tests scripts` | 1 | 0 matches |
| 7 | `grep -rn "__file__" <19 subprocess test files>` | 0 | 22 matches, **all parent-side path derivation** (`Path(__file__).resolve().parent.parent` → `REPO` or worker-script path) |
| 8 | `grep -rn "os\._exit" tests scripts` | 0 | **8 code sites** (plus 4 docstring mentions in the two worker scripts): `tests/test_learning_restart.py:85`; `tests/test_prune_restart.py:191`; `scripts/_lock_demo_worker.py:264` (`os._exit(0)`); `scripts/_scheduler_multi_worker.py:108,168`; `scripts/_scheduler_restart_worker.py:60,130`; `scripts/audit_issue18_repro.py:327` (`os._exit(86)`, F10) |
| 9 | `grep -n "CRASHED" scripts/_scheduler_restart_worker.py` | 0 | 2 matches, **both in the docstring** (lines 14, 18). No `print("CRASHED")` exists — the documented stderr marker is not implemented |
| 10 | `grep -rn "crash-queued\|crash-running" tests scripts` | 0 | `crash-running` is invoked by exactly one test (`tests/test_scheduler_restart.py:332`); **`crash-queued` is invoked by no test** |
| 11 | Python `ast` scan: functions in subprocess-importing test files that call `subprocess.run`/`subprocess.Popen` directly or through a file-local helper that does | 0 | **54 test functions in 19 files** → `inventory-spawning-tests-main-77dad38.tsv` |
| 12 | Python `ast` scan: test names matching `subprocess\|cross_?process\|processes\|multi_process` that spawn no child | 0 | **6** → `name-vs-mechanism-mismatches-main-77dad38.tsv` (2 are correctly named "no_shell_subprocess" assertions) |
| 13 | `grep -rn "readline()" tests` | 0 | 14 sites; **4 are inside unbounded `while … is None:` loops** in `tests/test_lock_fairness_subprocess.py` (lines 77–78, 88–89, 131–132, 140–141). `_read_json` (line 40–41) is bounded by a 90 s deadline |
| 14 | `grep -n "timeout" pyproject.toml tests/conftest.py` | 1 | 0 matches — **no pytest timeout is configured**; `dev = ["pytest>=8.0"]` declares no `pytest-timeout` |
| 15 | `grep -rn "subprocess\|sys.executable\|os._exit" tests/conftest.py tests/smoke` | 1 | 0 matches — no fixture or smoke test spawns a child |
| 16 | `grep -rn "returncode == 1" tests` + per-site reading | 0 | **9 sites assert `returncode == 1`.** 7 carry **no diagnostic message**: `test_ceiling_cross_process.py:156`; `test_multi_process_scheduler.py:241,300`; `test_reservation_cross_process.py:232`; `test_reservation_restart.py:154,195`; `test_telemetry_restart.py:59`. 2 do carry one: `test_learning_restart.py:113` (`f"expected crash, got {proc.returncode}"`), `test_scheduler_restart.py:335` (shows the child's **stdout** tail, not stderr). 5 further sites assert `== 0` with no message: `test_lock_waiting_subprocess.py:52`; `test_plan_hardening.py:215`; `test_reservation_observability.py:155,168`; `test_strategy_outcome_crossprocess.py:255` |
| 16b | `grep -rn -A3 "subprocess.Popen(" tests` | 0 | **5 `Popen` sites do not capture stderr at all** (child inherits the parent's stderr): `test_lock_fairness_subprocess.py:25`; `test_lock_waiting_subprocess.py:33`; `test_multi_process_scheduler.py:234,294`; `test_telemetry_restart.py:52`. **1 sends it to `DEVNULL`**: `test_cli_scheduler_watch.py:125`. **4 pipe it and then discard it**: `test_ceiling_cross_process.py:155` (`out, _ =`); `test_reservation_cross_process.py:231` (`out, err =`, `err` unused); `test_reservation_restart.py:153,194` (`out, _ =`) |
| 17 | `pip show arion`; `python3 -c "import arion; print(arion.__file__)"`; `python3 -c "import pytest"` | 0/0/1 | arion **not installed**; import resolves to `/home/user/Arion/arion/__init__.py` via cwd; pytest absent until installed to `/tmp/fresh06/pylib` |

## Derived counts

- Test files that spawn ≥1 child process: **19**. Test functions that spawn ≥1 child: **54**.
- Children by kind: **7 files / 28 tests** use `scripts/_scheduler_multi_worker.py`; **1 file / 1 test** uses
  `scripts/_scheduler_restart_worker.py`; **2 files / 4 tests** use `scripts/_lock_demo_worker.py`;
  **7 files / 19 tests** use an inline `python -c` helper; **2 files / 2 tests** use `python -m arion.interfaces.cli`.
  (28 + 1 + 4 + 19 + 2 = 54.)
- Children that attest their imported `arion.__file__`: **0 / 54**.
- Children that compare their tree to an expected tree: **0 / 54**.
- Gates in which a child setup/import failure is pass-shaped: **1** (`test_cli_scheduler_watch.py::test_watch_follow_is_read_only`, demonstrated).
- Gates in which a child setup failure hangs instead of failing: **2** (`test_lock_fairness_subprocess.py`, both tests; one demonstrated).
