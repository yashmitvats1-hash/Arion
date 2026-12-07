# Fresh-06 — static-scan commands and counts on the canonical pin (subprocess census)

**Tested source SHA:** `5c505a413de867d485a53ad8d66da5bd097cb9c2` (`candidate/reliability-2026-12-05`; tree
`5410763bd0b46dab426bc28cceed0862cefd1d25`). Read from an isolated export at `/tmp/f6c/cand`
(`git archive 5c505a41… | tar -x`); the repository working tree was not used and not modified.
**Method:** read-only source analysis (`grep`, `sed`, Python `ast`). No test was executed for this annex; executed cases are in
`candidate-run-log-summaries.md`.
**Scope label:** candidate-specific, **local evidence only** — no GitHub Actions workflow exists on this SHA.

| # | Command (run from `/tmp/f6c/cand`) | Exit | Count / result |
|---:|---|---:|---|
| C1 | `grep -rlE "^\s*(import subprocess\|from subprocess import\|import multiprocessing\|from multiprocessing import)" tests scripts --include=*.py` | 0 | **38 files**: 29 under `tests/`, 9 under `scripts/` (main: 28 = 19 + 9) |
| C2 | `grep -rl "subprocess" tests scripts --include=*.py` | 0 | 47 files |
| C3 | `grep -rnE "os\.fork\(\|os\.system\(\|os\.popen\(\|ProcessPoolExecutor\|multiprocessing\.\|create_subprocess_(exec\|shell)" tests scripts arion --include=*.py` | 1 | **0 matches** — no fork / multiprocessing / asyncio-subprocess children anywhere (unchanged from main) |
| C4 | `grep -rnE "subprocess\|os\.fork\|os\.system\|os\.popen" arion --include=*.py` | 0 | **5 matches, all prose** (`arion/capabilities/append.py:9`, `arion/capabilities/git.py:28`, `arion/capabilities/write.py:9`, `arion/orchestration/engine.py:1602`, `arion/orchestration/scheduler.py:34`) — production code spawns nothing |
| C5 | `grep -rn "arion\.__file__" scripts tests --include=*.py` | 0 | **7 sites in 3 files** (main: 0): `scripts/audit_issue18_repro.py:80,405`; `tests/test_f10_child_import_attestation.py:47,160`; `tests/test_f10_crash_recovery_verification.py:378,394,965` |
| C6 | `grep -rniE "attest" tests scripts --include=*.py` | 0 | 39 lines in 5 files (main: 0): `scripts/audit_issue18_repro.py`, `tests/test_f10_child_import_attestation.py`, `tests/test_f10_crash_recovery_verification.py`, `tests/test_round3_release_gates.py`, `tests/test_task_lifecycle_fencing.py` |
| C7 | `grep -rn "child-import.txt" tests scripts --include=*.py` | 0 | 8 sites in 3 files — the only child-side attestation artifact on the pin |
| C8 | `grep -rn "__file__" <the 29 spawning test files> --include=*.py` | 0 | 48 matches (parent-side path derivation plus the C5/C7 child-side writes; **not** classified line by line in this phase) |
| C9 | `grep -rn "os\._exit" tests scripts --include=*.py` | 0 | 35 matches in 14 files (docstring/prose mentions included; main: 8 code sites) |
| C10 | `grep -n "CRASHED" scripts/_scheduler_restart_worker.py` | 0 | 3 matches, **all in the docstring** (lines 16, 21, 25). No `print("CRASHED")` exists — the documented stderr marker is still not implemented (SHI-05 persists) |
| C11 | `grep -rn '"crash-queued"\|"crash-running"\|"crash-before-attempt"' tests --include=*.py` | 0 | `crash-before-attempt` → `tests/test_scheduler_restart.py:367`; `crash-running` → `tests/test_scheduler_restart.py:394`; **`crash-queued` is invoked by no test** (worker-only mode; SHI-05 persists) |
| C12 | Python `ast` scan (`experiment-scripts/scan_candidate.py`): test functions that call `subprocess.run`/`Popen` directly or through a file-local helper | 0 | **86 test functions in 29 files, 101 spawn sites** → `inventory-spawning-tests-candidate-5c505a41.tsv` (one row per test) |
| C13 | Same scan: test names matching `subprocess\|cross_?process\|processes\|multi_process` that spawn no child | 0 | **6** → `name-vs-mechanism-mismatches-candidate-5c505a41.tsv` (identical set to main; 2 are correctly named `…_no_shell_subprocess` assertions) |
| C14 | `grep -n "readline()" tests/test_lock_fairness_subprocess.py` | 0 | 8 sites. `_read_json` (line 41) is bounded by a 90 s deadline; **4 are inside unbounded `while … is None:` loops** (lines 78, 89, 132, 141) — SHI-03 static basis persists |
| C15 | `grep -n "timeout\|addopts\|testpaths\|pytest" pyproject.toml` | 0 | `dev = ["pytest>=8.0"]`, `testpaths = ["tests"]`, `addopts = "-q --strict-markers --strict-config"`. **No pytest timeout is configured** and `pytest-timeout` is not declared |
| C16 | `grep -rn "subprocess\|sys.executable\|os._exit" tests/conftest.py` | 1 | 0 matches — no fixture spawns a child |
| C17 | `grep -rn "returncode == 1" tests --include=*.py` | 0 | **10 sites.** 7 carry **no diagnostic message**: `test_ceiling_cross_process.py:156`; `test_multi_process_scheduler.py:242,301`; `test_reservation_cross_process.py:232`; `test_reservation_restart.py:154,195`; `test_telemetry_restart.py:59`. 3 carry one: `test_f10_child_import_attestation.py:77`, `test_learning_restart.py:113`, `test_scheduler_restart.py:330` (SHI-04 persists) |
| C18 | `grep -rn "subprocess.Popen(" <the 29 spawning test files> --include=*.py` | 0 | 22 `Popen(` sites in 15 files. `tests/test_cli_scheduler_watch.py:125` still sends the child's stderr to `DEVNULL` (read at lines 118–128) |
| C19 | `git ls-tree -r 5c505a41… -- .github` | 0 | 0 files — the pin carries no CI workflow |
| C20 | `gh api repos/yashmitvats1-hash/Arion/commits/5c505a41…/check-runs`; `…/status` | 0 | `total_count: 0`; combined status `pending` with 0 statuses — **no GitHub Actions run exists on the pin** |

## Derived counts (candidate pin)

- Test files that spawn ≥1 child process: **29**. Test functions that spawn ≥1 child: **86** (main: 19 / 54).
- Spawning tests whose child writes its imported `arion.__file__` to an attestation file: **10 of 86** — the 8 tests in
  `tests/test_f10_crash_recovery_verification.py` and the 2 real-child tests in `tests/test_f10_child_import_attestation.py`.
  A further gate, `tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F10-crash-append]`, spawns the F10 crash
  child *indirectly* through `scripts/audit_issue18_repro.py` (so the `ast` scan over `tests/` does not list it) and that child attests.
- Spawning tests with **no** child-side tree attestation: **76 of 86** (main: 54 of 54).
- Children that compare their tree with an expected tree: **1 of the 3 attestation sites** — `scripts/audit_issue18_repro.py::_attest_child_tree`
  (lines 70–100) requires `child_tree == parent_tree` **and** `child_tree == harness_tree` (`_REPO/arion/__init__.py`). The two test-file
  assertions compare the child's attested path with the **parent's** `arion.__file__` only
  (`tests/test_f10_child_import_attestation.py:47`; `tests/test_f10_crash_recovery_verification.py:394`), i.e. child == parent.
- Name/mechanism mismatches: **6** (unchanged from main).
