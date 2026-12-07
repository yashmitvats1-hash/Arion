# Fresh-06 — executed candidate runs: commands, environment, exit codes, counts

**Tested source SHA (every case):** `5c505a413de867d485a53ad8d66da5bd097cb9c2` (`candidate/reliability-2026-12-05`; tree
`5410763bd0b46dab426bc28cceed0862cefd1d25`). Trees are disposable `git archive` exports under `/tmp/f6c/`; the repository was not modified.
**Environment (every case):** CPython 3.11.2 (`/usr/bin/python3`), Linux x86_64; pytest 9.2.0, pluggy 1.7.0 (installed with
`pip install --target /tmp/f6c/pylib`, not into the repository or system site-packages); `arion` is **not** pip-installed, so the parent
imports the tree named in the `tree` column through the current directory. Working directory = `tree`.
**Wrapper:** `experiment-scripts/run.sh <tree> <label> <node-or-file>…` runs `cd <tree>; PYTHONPATH=… python3 -m pytest -p no:cacheprovider -rs …`,
writes the pytest output to `/tmp/f6c/logs/<label>.log`, and prints `exit=` and `elapsed=`.
**Exit codes / elapsed:** taken from the wrapper's stdout in the session; the pytest-reported duration is the final line of each log.
**Not CI:** no GitHub Actions workflow exists on this SHA (`check-runs` total 0; combined status `pending`, 0 statuses).
**Not pooled:** every row below was run on the pin only. No result from `main`, PR #54 or an earlier PR #62 commit is mixed in.

## Summary table

| Case | Group | Tree | Exit | Wrapper elapsed (s) | pytest final line |
|---|---|---|---:|---:|---|
| `C1_baseline_29files` | Baseline | `/tmp/f6c/cand` | 0 | 85.70 | `385 passed, 1 skipped in 85.70s (0:01:25)` |
| `C2_splitbrain_28files` | Wrong-tree control (children only) | `/tmp/f6c/cand` | 1 | 83.31 | `10 failed, 368 passed, 1 skipped in 83.31s (0:01:23)` |
| `C3_f10_attestation_under_splitbrain` | Wrong-tree control (children only) | `/tmp/f6c/cand` | 0 | 1.69 | `7 passed in 1.43s` |
| `P1_probe_splitbrain_on` | Wrong-tree control (children only) | `/tmp/f6c/cand` | 0 | 0.42 | `============================== 1 passed in 0.25s ===============================` |
| `P2_probe_splitbrain_control` | Wrong-tree control (children only) | `/tmp/f6c/cand` | 0 | 0.42 | `============================== 1 passed in 0.25s ===============================` |
| `D0_SHI02_pristine` | SHI-02 | `/tmp/f6c/cand` | 0 | — | `1 passed in 2.14s` |
| `D1_SHI02_sabotaged_child` | SHI-02 | `/tmp/f6c/cand_sab` | 0 | — | `1 passed in 2.09s` |
| `D2_SHI02_sibling_negative` | SHI-02 | `/tmp/f6c/cand_sab` | 1 | — | `1 failed in 0.26s` |
| `E0_F10_pristine` | F10 setup-failure control | `/tmp/f6c/cand` | 0 | — | `1 passed in 0.32s` |
| `E1_F10_setup_failure` | F10 setup-failure control | `/tmp/f6c/cand_f10sab` | 1 | — | `1 failed in 0.31s` |
| `F0_mutcrash_pristine` | Mutation-crash setup-failure control | `/tmp/f6c/cand` | 0 | — | `1 passed in 0.35s` |
| `F1_mutcrash_setup_failure` | Mutation-crash setup-failure control | `/tmp/f6c/cand_mutsab` | 1 | — | `1 failed in 0.34s` |
| `G1_RC1_unfixed_gate_absorbs` | RC-1 latent shape | `/tmp/f6c/cand_rc1` | 0 | — | `1 xfailed in 0.33s` |
| `G2_RC1_fixed_gate_control` | RC-1 latent shape | `/tmp/f6c/cand_rc1` | 1 | — | `1 failed, 11 passed in 1.33s` |
| `H0_SHI03_pristine` | SHI-03 | `/tmp/f6c/cand` | 0 | — | `1 passed in 3.31s` |
| `H0b_SHI03_pristine` | SHI-03 | `/tmp/f6c/cand` | 0 | 3.90 | `1 passed in 3.64s` |
| `H1_SHI03_sabotaged` | SHI-03 | `/tmp/f6c/cand_sab2` | 124 | 30.01 | `(empty log — no pytest result)` |
| `H1b_SHI03_sabotaged` | SHI-03 | `/tmp/f6c/cand_sab2` | 124 | — | `(empty log — no pytest result)` |
| `A1_oracle_foreign_first` | Agent 29 PYTHONPATH oracle | `/tmp/f6c/cand` | 0 | 0.87 | `1 passed in 0.62s` |
| `A2_oracle_foreign_last` | Agent 29 PYTHONPATH oracle | `/tmp/f6c/cand` | 0 | 0.62 | `1 passed in 0.36s` |
| `A3_oracle_foreign_first_console_script` | Agent 29 PYTHONPATH oracle | `/tmp/f6c/cand` | 0 | 0.56 | `1 passed in 0.31s` |
| `I1_wholerun_foreign_main_legacy19` | Wrong-tree control (every process) | `/tmp/f6c/cand` | 1 | 60.19 | `2 failed, 133 passed in 59.81s` |
| `I2_wholerun_foreign_main_new10` | Wrong-tree control (every process) | `/tmp/f6c/cand` | 2 | 0.61 | `2 errors in 0.33s` |
| `I2b_wholerun_foreign_main_new10_continue` | Wrong-tree control (every process) | `/tmp/f6c/cand` | 1 | 55.39 | `131 failed, 58 passed, 2 errors in 55.10s` |
| `I2c_wholerun_foreign_main_new10_rf` | Wrong-tree control (every process) | `/tmp/f6c/cand` | 1 | 52.23 | `131 failed, 58 passed, 2 errors in 51.93s` |
| `P3_probe_wholerun` | Wrong-tree control (every process) | `/tmp/f6c/cand` | 0 | 0.18 | `============================== 1 passed in 0.01s ===============================` |
| `J1_full_suite_candidate` | Full-suite reference | `/tmp/f6c/cand` | not captured | — | `2794 passed, 3 skipped in 246.86s (0:04:06)` |
| `J2_full_suite_candidate_wrapped` | Full-suite reference | `/tmp/f6c/cand` | 0 | 239.99 | `2794 passed, 3 skipped in 239.40s (0:03:59)` |

## Case details

### `C1_baseline_29files` — Baseline

- tree: `/tmp/f6c/cand`; environment: `PYTHONPATH=/tmp/f6c/pylib`
- command: `python3 -m pytest -p no:cacheprovider -rs tests/test_belief_invariant.py tests/test_canonical_outcome_contract.py tests/test_capacity_planning_cross_process.py tests/test_ceiling_cross_process.py tests/test_cli_scheduler_watch.py tests/test_f10_child_import_attestation.py tests/test_f10_crash_recovery_verification.py tests/test_false_success_end_to_end.py tests/test_git_meta_robustness.py tests/test_goal_transition_invariant.py tests/test_learning_restart.py tests/test_lock_fairness_subprocess.py tests/test_lock_waiting_subprocess.py tests/test_multi_process_scheduler.py tests/test_mutation_crash_integrity.py tests/test_plan_hardening.py tests/test_plan_invariant.py tests/test_prune_restart.py tests/test_reservation_cross_process.py tests/test_reservation_observability.py tests/test_reservation_restart.py tests/test_round21_outcome_truth.py tests/test_round22_false_success_loop.py tests/test_round3_coordination_gates.py tests/test_round3_release_gates.py tests/test_scheduler_restart.py tests/test_strategy_outcome_crossprocess.py tests/test_telemetry_restart.py tests/test_weighted_cross_process.py tests/test_issue18_audit_regressions.py`
- exit code: **0**; wrapper elapsed: 85.70 s; note: pristine export of the pin
- pytest final line: `385 passed, 1 skipped in 85.70s (0:01:25)`
- skip: `SKIPPED [1] tests/test_issue18_audit_regressions.py:87: got empty parameter set for (probe, finding, invariant)`

```text
........................................................................ [ 18%]
........................................................................ [ 37%]
........................................................................ [ 55%]
........................................................................ [ 74%]
........................................................................ [ 93%]
..............s...........                                               [100%]
=========================== short test summary info ============================
SKIPPED [1] tests/test_issue18_audit_regressions.py:87: got empty parameter set for (probe, finding, invariant)
385 passed, 1 skipped in 85.70s (0:01:25)
```

### `C2_splitbrain_28files` — Wrong-tree control (children only)

- tree: `/tmp/f6c/cand`; environment: `PYTHONPATH=/tmp/f6c/site:/tmp/f6c/pylib FRESH06_FOREIGN_ARION=/tmp/f6c/cand_foreign`
- command: `python3 -m pytest -p no:cacheprovider -rs tests/test_belief_invariant.py tests/test_canonical_outcome_contract.py tests/test_capacity_planning_cross_process.py tests/test_ceiling_cross_process.py tests/test_cli_scheduler_watch.py tests/test_f10_crash_recovery_verification.py tests/test_false_success_end_to_end.py tests/test_git_meta_robustness.py tests/test_goal_transition_invariant.py tests/test_learning_restart.py tests/test_lock_fairness_subprocess.py tests/test_lock_waiting_subprocess.py tests/test_multi_process_scheduler.py tests/test_mutation_crash_integrity.py tests/test_plan_hardening.py tests/test_plan_invariant.py tests/test_prune_restart.py tests/test_reservation_cross_process.py tests/test_reservation_observability.py tests/test_reservation_restart.py tests/test_round21_outcome_truth.py tests/test_round22_false_success_loop.py tests/test_round3_coordination_gates.py tests/test_round3_release_gates.py tests/test_scheduler_restart.py tests/test_strategy_outcome_crossprocess.py tests/test_telemetry_restart.py tests/test_weighted_cross_process.py tests/test_issue18_audit_regressions.py`
- exit code: **1**; wrapper elapsed: 83.31 s; note: meta-path finder redirects `arion` in every child that inherits PYTHONPATH; parent keeps the pin
- pytest final line: `10 failed, 368 passed, 1 skipped in 83.31s (0:01:23)`
- skip: `SKIPPED [1] tests/test_issue18_audit_regressions.py:87: got empty parameter set for (probe, finding, invariant)`
- failure headers (30):
  - per file: `tests/test_f10_crash_recovery_verification.py` ×26; `tests/test_issue18_audit_regressions.py` ×3; `?` ×1
  - `test_w0_crash_before_the_journal_row_replays_exactly_once` at `tests/test_f10_crash_recovery_verification.py:522` — ``
  - `_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _` at `tests/test_f10_crash_recovery_verification.py:486` — ``
  - `_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _` at `tests/test_f10_crash_recovery_verification.py:402` — `AssertionError: mode 'record_before': child imported another tree: /tmp/f6c/cand_foreign/arion/__init__.py != /tmp/f6c/cand/arion/__init__.py`
  - `test_w1_w2_w3_crash_around_the_side_effect_fences[W1/W2-before-effect]` at `tests/test_f10_crash_recovery_verification.py:550` — ``
  - `_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _` at `tests/test_f10_crash_recovery_verification.py:486` — ``
  - `_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _` at `tests/test_f10_crash_recovery_verification.py:402` — `AssertionError: mode 'cap_before': child imported another tree: /tmp/f6c/cand_foreign/arion/__init__.py != /tmp/f6c/cand/arion/__init__.py`
  - `test_w1_w2_w3_crash_around_the_side_effect_fences[W3-after-effect]` at `tests/test_f10_crash_recovery_verification.py:550` — ``
  - `_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _` at `tests/test_f10_crash_recovery_verification.py:486` — ``
  - `_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _` at `tests/test_f10_crash_recovery_verification.py:402` — `AssertionError: mode 'cap_after': child imported another tree: /tmp/f6c/cand_foreign/arion/__init__.py != /tmp/f6c/cand/arion/__init__.py`
  - `test_w4_crash_after_the_capability_before_the_settle_fences` at `tests/test_f10_crash_recovery_verification.py:576` — ``
  - … 20 more; the complete node-ID list is in `wholerun-foreign-main-failed-nodeids-candidate-5c505a41.tsv` (case I2c)

<details><summary>first 40 lines and last 12 lines of the log</summary>

```text
........................................................................ [ 18%]
FFFFFFFF........F....................................................... [ 37%]
........................................................................ [ 56%]
........................................................................ [ 75%]
.....................................................................F.. [ 94%]
.......s...........                                                      [100%]
=================================== FAILURES ===================================
__________ test_w0_crash_before_the_journal_row_replays_exactly_once ___________

tmp_path = PosixPath('/tmp/pytest-of-user/pytest-1/test_w0_crash_before_the_journ0')

    def test_w0_crash_before_the_journal_row_replays_exactly_once(tmp_path):
        """W0: the process dies before the journal row commits.  Nothing was
        dispatched, so no side effect exists and a resume legitimately
        dispatches - exactly one effect, no recovery record."""
        _submit(tmp_path, [_external_step()], {"probe.external"})
>       task_id, row, _ = _crash(tmp_path, "record_before")
                          ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests/test_f10_crash_recovery_verification.py:522: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 
tests/test_f10_crash_recovery_verification.py:486: in _crash
    _assert_child_tree(root, child, f"mode {mode!r}")
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

root = PosixPath('/tmp/pytest-of-user/pytest-1/test_w0_crash_before_the_journ0')
child = CompletedProcess(args=['/usr/bin/python3', '-c', '\nimport sys\nfrom pathlib import Path\nsys.path.insert(0, \'/tmp/f6...ytest-of-user/pytest-1/test_w0_crash_before_the_journ0\'), \'record_before\')\n'], returncode=86, stdout='', stderr='')
label = "mode 'record_before'"

    def _assert_child_tree(root: Path, child, label: str) -> None:
        """Fail closed unless the child proves it imported this tree.
    
        A missing attestation file is an import/setup failure; a different path
        is a foreign checkout.  Neither may pass a crash gate (Agent 29
        SG-01/SG-05; Issue #61 exit criterion 4).
        """
        import arion as _arion
    
        expected = Path(_arion.__file__).resolve()
        marker = root / "child-import.txt"
…
        by a strict xfail or reported as "not reproduced".
        """
        try:
            return probe(root)
        except Exception as exc:  # noqa: BLE001 - deliberate: any breakage fails the gate
>           pytest.fail(f"{finding}: probe did not execute to completion: {type(exc).__name__}: {exc}")
E           Failed: F10: probe did not execute to completion: RuntimeError: crash child imported another tree: {"child_returncode": 86, "child_stdout": "", "child_stderr": "", "parent_tree": "/tmp/f6c/cand/arion/__init__.py", "child_tree": "/tmp/f6c/cand_foreign/arion/__init__.py", "harness_tree": "/tmp/f6c/cand/arion/__init__.py"}

tests/test_issue18_audit_regressions.py:44: Failed
=========================== short test summary info ============================
SKIPPED [1] tests/test_issue18_audit_regressions.py:87: got empty parameter set for (probe, finding, invariant)
10 failed, 368 passed, 1 skipped in 83.31s (0:01:23)
```

</details>

### `C3_f10_attestation_under_splitbrain` — Wrong-tree control (children only)

- tree: `/tmp/f6c/cand`; environment: `PYTHONPATH=/tmp/f6c/site:/tmp/f6c/pylib FRESH06_FOREIGN_ARION=/tmp/f6c/cand_foreign`
- command: `python3 -m pytest -p no:cacheprovider -rs tests/test_f10_child_import_attestation.py`
- exit code: **0**; wrapper elapsed: 1.69 s; note: see C3b: this suite's real children delete or replace PYTHONPATH, so the finder is not installed in them
- pytest final line: `7 passed in 1.43s`

```text
.......                                                                  [100%]
7 passed in 1.43s
```

### `P1_probe_splitbrain_on` — Wrong-tree control (children only)

- tree: `/tmp/f6c/cand`; environment: `PYTHONPATH=/tmp/f6c/site:/tmp/f6c/pylib FRESH06_FOREIGN_ARION=/tmp/f6c/cand_foreign`
- command: `python3 -m pytest -p no:cacheprovider -rs -s /tmp/f6c/probe_splitbrain.py`
- exit code: **0**; wrapper elapsed: 0.42 s; note: parent/child `arion.__file__` attestation
- pytest final line: `============================== 1 passed in 0.25s ===============================`

```text
============================= test session starts ==============================
platform linux -- Python 3.11.2, pytest-9.2.0, pluggy-1.7.0
rootdir: /tmp/f6c
collected 1 item

../probe_splitbrain.py PARENT (pytest)                 : /tmp/f6c/cand/arion/__init__.py
CHILD inline -c (insert cand)   : /tmp/f6c/cand_foreign/arion/__init__.py
CHILD worker-script pattern     : /tmp/f6c/cand_foreign/arion/__init__.py
CHILD -m style (cwd=cand)       : /tmp/f6c/cand_foreign/arion/__init__.py
CHILD F10 pattern (PYTHONPATH)  : /tmp/f6c/cand_foreign/arion/__init__.py
.

============================== 1 passed in 0.25s ===============================
```

### `P2_probe_splitbrain_control` — Wrong-tree control (children only)

- tree: `/tmp/f6c/cand`; environment: `PYTHONPATH=/tmp/f6c/site:/tmp/f6c/pylib`
- command: `python3 -m pytest -p no:cacheprovider -rs -s /tmp/f6c/probe_splitbrain.py`
- exit code: **0**; wrapper elapsed: 0.42 s; note: same finder, `FRESH06_FOREIGN_ARION` unset
- pytest final line: `============================== 1 passed in 0.25s ===============================`

```text
============================= test session starts ==============================
platform linux -- Python 3.11.2, pytest-9.2.0, pluggy-1.7.0
rootdir: /tmp/f6c
collected 1 item

../probe_splitbrain.py PARENT (pytest)                 : /tmp/f6c/cand/arion/__init__.py
CHILD inline -c (insert cand)   : /tmp/f6c/cand/arion/__init__.py
CHILD worker-script pattern     : /tmp/f6c/cand/arion/__init__.py
CHILD -m style (cwd=cand)       : /tmp/f6c/cand/arion/__init__.py
CHILD F10 pattern (PYTHONPATH)  : /tmp/f6c/cand/arion/__init__.py
.

============================== 1 passed in 0.25s ===============================
```

### `D0_SHI02_pristine` — SHI-02

- tree: `/tmp/f6c/cand`; environment: `PYTHONPATH=/tmp/f6c/pylib`
- command: `python3 -m pytest -p no:cacheprovider -rs tests/test_cli_scheduler_watch.py::test_watch_follow_is_read_only`
- exit code: **0**; wrapper elapsed: not retained; note: positive control
- pytest final line: `1 passed in 2.14s`

```text
.                                                                        [100%]
1 passed in 2.14s
```

### `D1_SHI02_sabotaged_child` — SHI-02

- tree: `/tmp/f6c/cand_sab`; environment: `PYTHONPATH=/tmp/f6c/pylib`
- command: `python3 -m pytest -p no:cacheprovider -rs tests/test_cli_scheduler_watch.py::test_watch_follow_is_read_only`
- exit code: **0**; wrapper elapsed: not retained; note: `arion/interfaces/cli.py` `__main__` raises ImportError
- pytest final line: `1 passed in 2.09s`

```text
.                                                                        [100%]
1 passed in 2.09s
```

### `D2_SHI02_sibling_negative` — SHI-02

- tree: `/tmp/f6c/cand_sab`; environment: `PYTHONPATH=/tmp/f6c/pylib`
- command: `python3 -m pytest -p no:cacheprovider -rs tests/test_reservation_observability.py::test_cli_watch_shows_reservation_kinds`
- exit code: **1**; wrapper elapsed: not retained; note: same sabotaged tree, sibling test that asserts the child's rc
- pytest final line: `1 failed in 0.26s`
- failure headers (1):
  - `test_cli_watch_shows_reservation_kinds` at `tests/test_reservation_observability.py:155` — `assert 1 == 0`

```text
F                                                                        [100%]
=================================== FAILURES ===================================
____________________ test_cli_watch_shows_reservation_kinds ____________________

tmp_path = PosixPath('/tmp/pytest-of-user/pytest-4/test_cli_watch_shows_reservati0')

    def test_cli_watch_shows_reservation_kinds(tmp_path):
        db = str(tmp_path / "watch.db")
        reg = SQLiteStorage(db)
        reg.set_scheduler_global_max(6)
        reg.set_goal_reservation("goal-b", 2)
        _rows(reg, "goal-b", 2)
        _fill(reg, "goal-b")
        reg.close()
    
        proc = subprocess.run(
            [sys.executable, "-m", "arion.interfaces.cli", "scheduler", "watch",
             "--json", "--db", str(db)],
            capture_output=True, text=True, timeout=60, cwd=str(REPO))
>       assert proc.returncode == 0
E       assert 1 == 0
E        +  where 1 = CompletedProcess(args=['/usr/bin/python3', '-m', 'arion.interfaces.cli', 'scheduler', 'watch', '--json', '--db', '/tmp...otage: simulated child setup/import failure")\nImportError: fresh-06 sabotage: simulated child setup/import failure\n').returncode

tests/test_reservation_observability.py:155: AssertionError
1 failed in 0.26s
```

### `E0_F10_pristine` — F10 setup-failure control

- tree: `/tmp/f6c/cand`; environment: `PYTHONPATH=/tmp/f6c/pylib`
- command: `python3 -m pytest -p no:cacheprovider -rs tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F10-crash-append]`
- exit code: **0**; wrapper elapsed: not retained; note: positive control
- pytest final line: `1 passed in 0.32s`

```text
.                                                                        [100%]
1 passed in 0.32s
```

### `E1_F10_setup_failure` — F10 setup-failure control

- tree: `/tmp/f6c/cand_f10sab`; environment: `PYTHONPATH=/tmp/f6c/pylib`
- command: `python3 -m pytest -p no:cacheprovider -rs tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F10-crash-append]`
- exit code: **1**; wrapper elapsed: not retained; note: `scripts/audit_issue18_repro.py::_crash_child` raises ImportError before attesting
- pytest final line: `1 failed in 0.31s`
- failure headers (4):
  - `test_issue18_fixed_invariant[F10-crash-append]` at `tests/test_issue18_audit_regressions.py:42` — ``
  - `_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _` at `?` — ``
  - `_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _` at `tests/test_issue18_audit_regressions.py:81` — `RuntimeError: crash child did not attest its import (import/setup failure): {"child_returncode": 1, "child_stdout": "", "child_stderr": "Traceback (mo`
  - `_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _` at `tests/test_issue18_audit_regressions.py:44` — `Failed: F10: probe did not execute to completion: RuntimeError: crash child did not attest its import (import/setup failure): {"child_returncode": 1, `

```text
F                                                                        [100%]
=================================== FAILURES ===================================
________________ test_issue18_fixed_invariant[F10-crash-append] ________________

probe = <function crash_append_duplicate at 0x7f5994f7cb80>, finding = 'F10'
root = PosixPath('/tmp/pytest-of-user/pytest-5/test_issue18_fixed_invariant_F0')

    def _run_probe(probe, finding, root):
        """Harness breakage is NOT an expected failure (Agent 29 round 2).
    
        A probe that raises (for example because a crash child imported a
        foreign tree or failed to start) must fail the gate, never be absorbed
        by a strict xfail or reported as "not reproduced".
        """
        try:
>           return probe(root)
                   ^^^^^^^^^^^

tests/test_issue18_audit_regressions.py:42: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 
scripts/audit_issue18_repro.py:432: in crash_append_duplicate
    _attest_child_tree(root, child)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

root = PosixPath('/tmp/pytest-of-user/pytest-5/test_issue18_fixed_invariant_F0')
child = CompletedProcess(args=['/usr/bin/python3', '/tmp/f6c/cand_f10sab/scripts/audit_issue18_repro.py', '--case', '_crash_ch...up failure in the F10 crash child")\nImportError: fresh-06 sabotage: simulated setup failure in the F10 crash child\n')

    def _attest_child_tree(root, child):
        """Fail closed unless the child proves it imported the tree under test.
    
        A missing attestation file means the child died before it could import
        ``arion`` (import/setup failure); a different path means it imported
        another checkout.  Neither is a product result, so neither may be
        reported as ``reproduced: false`` (Agent 29 SG-01/SG-05).
        """
        import arion as _arion
    
        parent_tree = Path(_arion.__file__).resolve()
        harness_tree = (_REPO / "arion" / "__init__.py").resolve()
        marker = root / "child-import.txt"
        diagnostic = {
            "child_returncode": child.returncode,
            "child_stdout": child.stdout[-1000:],
            "child_stderr": child.stderr[-1000:],
            "parent_tree": str(parent_tree),
        }
        if not marker.exists():
>           raise RuntimeError(
                "crash child did not attest its import (import/setup failure): "
                + json.dumps(diagnostic)
            )
E           RuntimeError: crash child did not attest its import (import/setup failure): {"child_returncode": 1, "child_stdout": "", "child_stderr": "Traceback (most recent call last):\n  File \"/tmp/f6c/cand_f10sab/scripts/audit_issue18_repro.py\", line 630, in <module>\n    raise SystemExit(main())\n                     ^^^^^^\n  File \"/tmp/f6c/cand_f10sab/scripts/audit_issue18_repro.py\", line 610, in main\n    _crash_child(args.workdir)\n  File \"/tmp/f6c/cand_f10sab/scripts/audit_issue18_repro.py\", line 402, in _crash_child\n    raise ImportError(\"fresh-06 sabotage: simulated setup failure in the F10 crash child\")\nImportError: fresh-06 sabotage: simulated setup failure in the F10 crash child\n", "parent_tree": "/tmp/f6c/cand_f10sab/arion/__init__.py"}

scripts/audit_issue18_repro.py:90: RuntimeError

During handling of the above exception, another exception occurred:

probe = <function crash_append_duplicate at 0x7f5994f7cb80>, finding = 'F10'
invariant = 'hard-crash resume must not duplicate a non-retry-safe append'
tmp_path = PosixPath('/tmp/pytest-of-user/pytest-5/test_issue18_fixed_invariant_F0')

    @pytest.mark.parametrize("probe,finding,invariant", FIXED_GATES)
    def test_issue18_fixed_invariant(probe, finding, invariant, tmp_path):
>       result = _run_probe(probe, finding, _root(tmp_path))
                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests/test_issue18_audit_regressions.py:81: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

probe = <function crash_append_duplicate at 0x7f5994f7cb80>, finding = 'F10'
root = PosixPath('/tmp/pytest-of-user/pytest-5/test_issue18_fixed_invariant_F0')

    def _run_probe(probe, finding, root):
        """Harness breakage is NOT an expected failure (Agent 29 round 2).
    
        A probe that raises (for example because a crash child imported a
        foreign tree or failed to start) must fail the gate, never be absorbed
        by a strict xfail or reported as "not reproduced".
        """
        try:
            return probe(root)
        except Exception as exc:  # noqa: BLE001 - deliberate: any breakage fails the gate
>           pytest.fail(f"{finding}: probe did not execute to completion: {type(exc).__name__}: {exc}")
E           Failed: F10: probe did not execute to completion: RuntimeError: crash child did not attest its import (import/setup failure): {"child_returncode": 1, "child_stdout": "", "child_stderr": "Traceback (most recent call last):\n  File \"/tmp/f6c/cand_f10sab/scripts/audit_issue18_repro.py\", line 630, in <module>\n    raise SystemExit(main())\n                     ^^^^^^\n  File \"/tmp/f6c/cand_f10sab/scripts/audit_issue18_repro.py\", line 610, in main\n    _crash_child(args.workdir)\n  File \"/tmp/f6c/cand_f10sab/scripts/audit_issue18_repro.py\", line 402, in _crash_child\n    raise ImportError(\"fresh-06 sabotage: simulated setup failure in the F10 crash child\")\nImportError: fresh-06 sabotage: simulated setup failure in the F10 crash child\n", "parent_tree": "/tmp/f6c/cand_f10sab/arion/__init__.py"}

tests/test_issue18_audit_regressions.py:44: Failed
1 failed in 0.31s
```

### `F0_mutcrash_pristine` — Mutation-crash setup-failure control

- tree: `/tmp/f6c/cand`; environment: `PYTHONPATH=/tmp/f6c/pylib`
- command: `python3 -m pytest -p no:cacheprovider -rs tests/test_mutation_crash_integrity.py::test_crash_window_no_blind_replay_and_recovery_fences`
- exit code: **0**; wrapper elapsed: not retained; note: positive control
- pytest final line: `1 passed in 0.35s`

```text
.                                                                        [100%]
1 passed in 0.35s
```

### `F1_mutcrash_setup_failure` — Mutation-crash setup-failure control

- tree: `/tmp/f6c/cand_mutsab`; environment: `PYTHONPATH=/tmp/f6c/pylib`
- command: `python3 -m pytest -p no:cacheprovider -rs tests/test_mutation_crash_integrity.py::test_crash_window_no_blind_replay_and_recovery_fences`
- exit code: **1**; wrapper elapsed: not retained; note: `tests/test_mutation_crash_integrity.py::_crash_append_child` raises ImportError
- pytest final line: `1 failed in 0.34s`
- failure headers (1):
  - `test_crash_window_no_blind_replay_and_recovery_fences` at `tests/test_mutation_crash_integrity.py:321` — `AssertionError: Traceback (most recent call last):`

```text
F                                                                        [100%]
=================================== FAILURES ===================================
____________ test_crash_window_no_blind_replay_and_recovery_fences _____________

tmp_path = PosixPath('/tmp/pytest-of-user/pytest-7/test_crash_window_no_blind_rep0')

    def test_crash_window_no_blind_replay_and_recovery_fences(tmp_path):
        sandbox = tmp_path / "sandbox"
        sandbox.mkdir()
        (sandbox / "journal.txt").write_text("BASE", encoding="utf-8")
        engine = _build(tmp_path)
        try:
            goal = engine.submit_goal("append A once")
            (tmp_path / "goal-id.txt").write_text(goal.id, encoding="utf-8")
        finally:
            engine.close()
    
        child = _run_worker("tests.test_mutation_crash_integrity", "_crash_append_child",
                            tmp_path, Path(__file__).resolve().parent.parent)
>       assert child.returncode == 86, child.stdout[-2000:] + child.stderr[-2000:]
E       AssertionError: Traceback (most recent call last):
E           File "<string>", line 7, in <module>
E           File "/tmp/f6c/cand_mutsab/tests/test_mutation_crash_integrity.py", line 178, in _crash_append_child
E             raise ImportError("fresh-06 sabotage: simulated setup failure in the mutation-crash child")
E         ImportError: fresh-06 sabotage: simulated setup failure in the mutation-crash child
E         
E       assert 1 == 86
E        +  where 1 = CompletedProcess(args=['/usr/bin/python3', '-c', "\nimport sys\nfrom pathlib import Path\nsys.path.insert(0, '/tmp/f6c... in the mutation-crash child")\nImportError: fresh-06 sabotage: simulated setup failure in the mutation-crash child\n').returncode

tests/test_mutation_crash_integrity.py:321: AssertionError
1 failed in 0.34s
```

### `G1_RC1_unfixed_gate_absorbs` — RC-1 latent shape

- tree: `/tmp/f6c/cand_rc1`; environment: `PYTHONPATH=/tmp/f6c/pylib`
- command: `python3 -m pytest -p no:cacheprovider -rs tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant`
- exit code: **0**; wrapper elapsed: not retained; note: broken `_crash_child` + F10 added to `UNFIXED_GATES`
- pytest final line: `1 xfailed in 0.33s`

```text
x                                                                        [100%]
1 xfailed in 0.33s
```

### `G2_RC1_fixed_gate_control` — RC-1 latent shape

- tree: `/tmp/f6c/cand_rc1`; environment: `PYTHONPATH=/tmp/f6c/pylib`
- command: `python3 -m pytest -p no:cacheprovider -rs tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant`
- exit code: **1**; wrapper elapsed: not retained; note: same tree, fixed gate
- pytest final line: `1 failed, 11 passed in 1.33s`
- failure headers (4):
  - `test_issue18_fixed_invariant[F10-crash-append]` at `tests/test_issue18_audit_regressions.py:42` — ``
  - `_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _` at `?` — ``
  - `_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _` at `tests/test_issue18_audit_regressions.py:82` — `RuntimeError: crash child did not attest its import (import/setup failure): {"child_returncode": 1, "child_stdout": "", "child_stderr": "Traceback (mo`
  - `_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _` at `tests/test_issue18_audit_regressions.py:44` — `Failed: F10: probe did not execute to completion: RuntimeError: crash child did not attest its import (import/setup failure): {"child_returncode": 1, `

```text
..F.........                                                             [100%]
=================================== FAILURES ===================================
________________ test_issue18_fixed_invariant[F10-crash-append] ________________

probe = <function crash_append_duplicate at 0x7f4ee35cc5e0>, finding = 'F10'
root = PosixPath('/tmp/pytest-of-user/pytest-10/test_issue18_fixed_invariant_F2')

    def _run_probe(probe, finding, root):
        """Harness breakage is NOT an expected failure (Agent 29 round 2).
    
        A probe that raises (for example because a crash child imported a
        foreign tree or failed to start) must fail the gate, never be absorbed
        by a strict xfail or reported as "not reproduced".
        """
        try:
>           return probe(root)
                   ^^^^^^^^^^^

tests/test_issue18_audit_regressions.py:42: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 
scripts/audit_issue18_repro.py:432: in crash_append_duplicate
    _attest_child_tree(root, child)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

root = PosixPath('/tmp/pytest-of-user/pytest-10/test_issue18_fixed_invariant_F2')
child = CompletedProcess(args=['/usr/bin/python3', '/tmp/f6c/cand_rc1/scripts/audit_issue18_repro.py', '--case', '_crash_child...up failure in the F10 crash child")\nImportError: fresh-06 sabotage: simulated setup failure in the F10 crash child\n')

    def _attest_child_tree(root, child):
        """Fail closed unless the child proves it imported the tree under test.
    
        A missing attestation file means the child died before it could import
        ``arion`` (import/setup failure); a different path means it imported
        another checkout.  Neither is a product result, so neither may be
        reported as ``reproduced: false`` (Agent 29 SG-01/SG-05).
        """
        import arion as _arion
    
        parent_tree = Path(_arion.__file__).resolve()
        harness_tree = (_REPO / "arion" / "__init__.py").resolve()
        marker = root / "child-import.txt"
        diagnostic = {
            "child_returncode": child.returncode,
            "child_stdout": child.stdout[-1000:],
            "child_stderr": child.stderr[-1000:],
            "parent_tree": str(parent_tree),
        }
        if not marker.exists():
>           raise RuntimeError(
                "crash child did not attest its import (import/setup failure): "
                + json.dumps(diagnostic)
            )
E           RuntimeError: crash child did not attest its import (import/setup failure): {"child_returncode": 1, "child_stdout": "", "child_stderr": "Traceback (most recent call last):\n  File \"/tmp/f6c/cand_rc1/scripts/audit_issue18_repro.py\", line 630, in <module>\n    raise SystemExit(main())\n                     ^^^^^^\n  File \"/tmp/f6c/cand_rc1/scripts/audit_issue18_repro.py\", line 610, in main\n    _crash_child(args.workdir)\n  File \"/tmp/f6c/cand_rc1/scripts/audit_issue18_repro.py\", line 402, in _crash_child\n    raise ImportError(\"fresh-06 sabotage: simulated setup failure in the F10 crash child\")\nImportError: fresh-06 sabotage: simulated setup failure in the F10 crash child\n", "parent_tree": "/tmp/f6c/cand_rc1/arion/__init__.py"}

scripts/audit_issue18_repro.py:90: RuntimeError

During handling of the above exception, another exception occurred:

probe = <function crash_append_duplicate at 0x7f4ee35cc5e0>, finding = 'F10'
invariant = 'hard-crash resume must not duplicate a non-retry-safe append'
tmp_path = PosixPath('/tmp/pytest-of-user/pytest-10/test_issue18_fixed_invariant_F2')

    @pytest.mark.parametrize("probe,finding,invariant", FIXED_GATES)
    def test_issue18_fixed_invariant(probe, finding, invariant, tmp_path):
>       result = _run_probe(probe, finding, _root(tmp_path))
                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests/test_issue18_audit_regressions.py:82: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

probe = <function crash_append_duplicate at 0x7f4ee35cc5e0>, finding = 'F10'
root = PosixPath('/tmp/pytest-of-user/pytest-10/test_issue18_fixed_invariant_F2')

    def _run_probe(probe, finding, root):
        """Harness breakage is NOT an expected failure (Agent 29 round 2).
    
        A probe that raises (for example because a crash child imported a
        foreign tree or failed to start) must fail the gate, never be absorbed
        by a strict xfail or reported as "not reproduced".
        """
        try:
            return probe(root)
        except Exception as exc:  # noqa: BLE001 - deliberate: any breakage fails the gate
>           pytest.fail(f"{finding}: probe did not execute to completion: {type(exc).__name__}: {exc}")
E           Failed: F10: probe did not execute to completion: RuntimeError: crash child did not attest its import (import/setup failure): {"child_returncode": 1, "child_stdout": "", "child_stderr": "Traceback (most recent call last):\n  File \"/tmp/f6c/cand_rc1/scripts/audit_issue18_repro.py\", line 630, in <module>\n    raise SystemExit(main())\n                     ^^^^^^\n  File \"/tmp/f6c/cand_rc1/scripts/audit_issue18_repro.py\", line 610, in main\n    _crash_child(args.workdir)\n  File \"/tmp/f6c/cand_rc1/scripts/audit_issue18_repro.py\", line 402, in _crash_child\n    raise ImportError(\"fresh-06 sabotage: simulated setup failure in the F10 crash child\")\nImportError: fresh-06 sabotage: simulated setup failure in the F10 crash child\n", "parent_tree": "/tmp/f6c/cand_rc1/arion/__init__.py"}

tests/test_issue18_audit_regressions.py:44: Failed
1 failed, 11 passed in 1.33s
```

### `H0_SHI03_pristine` — SHI-03

- tree: `/tmp/f6c/cand`; environment: `PYTHONPATH=/tmp/f6c/pylib`
- command: `python3 -m pytest -p no:cacheprovider -rs tests/test_lock_fairness_subprocess.py::test_three_subprocesses_fifo_order`
- exit code: **0**; wrapper elapsed: not retained; note: positive control
- pytest final line: `1 passed in 3.31s`

```text
.                                                                        [100%]
1 passed in 3.31s
```

### `H0b_SHI03_pristine` — SHI-03

- tree: `/tmp/f6c/cand`; environment: `PYTHONPATH=/tmp/f6c/pylib`
- command: `python3 -m pytest -p no:cacheprovider -rs tests/test_lock_fairness_subprocess.py::test_three_subprocesses_fifo_order`
- exit code: **0**; wrapper elapsed: 3.90 s; note: positive control, repeated with the wrapper output retained
- pytest final line: `1 passed in 3.64s`

```text
.                                                                        [100%]
1 passed in 3.64s
```

### `H1_SHI03_sabotaged` — SHI-03

- tree: `/tmp/f6c/cand_sab2`; environment: `PYTHONPATH=/tmp/f6c/pylib`
- command: `python3 -m pytest -p no:cacheprovider -rs tests/test_lock_fairness_subprocess.py::test_three_subprocesses_fifo_order`
- exit code: **124**; wrapper elapsed: 30.01 s; note: `timeout 30` killed the run; no pytest result line; log is empty
- pytest final line: `(empty log — no pytest result)`

Log file is empty (0 bytes): the run was killed by `timeout 30` before pytest printed a result.

### `H1b_SHI03_sabotaged` — SHI-03

- tree: `/tmp/f6c/cand_sab2`; environment: `PYTHONPATH=/tmp/f6c/pylib`
- command: `python3 -m pytest -p no:cacheprovider -rs tests/test_lock_fairness_subprocess.py::test_three_subprocesses_fifo_order`
- exit code: **124**; wrapper elapsed: not retained; note: repeat; `timeout-exit=124`, wrapper output in `H1b_wrapper.txt`
- pytest final line: `(empty log — no pytest result)`

Log file is empty (0 bytes): the run was killed by `timeout 30` before pytest printed a result.

### `A1_oracle_foreign_first` — Agent 29 PYTHONPATH oracle

- tree: `/tmp/f6c/cand`; environment: `PYTHONPATH=/tmp/f6c/cand_foreign:/tmp/f6c/pylib`
- command: `python3 -m pytest -p no:cacheprovider -rs tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F10-crash-append]`
- exit code: **0**; wrapper elapsed: 0.87 s; note: foreign checkout first on PYTHONPATH, `python3 -m pytest`
- pytest final line: `1 passed in 0.62s`

```text
.                                                                        [100%]
1 passed in 0.62s
```

### `A2_oracle_foreign_last` — Agent 29 PYTHONPATH oracle

- tree: `/tmp/f6c/cand`; environment: `PYTHONPATH=/tmp/f6c/pylib:/tmp/f6c/cand_foreign`
- command: `python3 -m pytest -p no:cacheprovider -rs tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F10-crash-append]`
- exit code: **0**; wrapper elapsed: 0.62 s; note: foreign checkout last on PYTHONPATH
- pytest final line: `1 passed in 0.36s`

```text
.                                                                        [100%]
1 passed in 0.36s
```

### `A3_oracle_foreign_first_console_script` — Agent 29 PYTHONPATH oracle

- tree: `/tmp/f6c/cand`; environment: `PYTHONPATH=/tmp/f6c/cand_foreign:/tmp/f6c/pylib`
- command: `(console script) /tmp/f6c/pylib/bin/pytest -p no:cacheprovider -rs tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F10-crash-append]`
- exit code: **0**; wrapper elapsed: 0.56 s; note: foreign first, pytest console script instead of `-m`
- pytest final line: `1 passed in 0.31s`

```text
.                                                                        [100%]
1 passed in 0.31s
```

### `I1_wholerun_foreign_main_legacy19` — Wrong-tree control (every process)

- tree: `/tmp/f6c/cand`; environment: `PYTHONPATH=/tmp/f6c/site_all:/tmp/f6c/pylib FRESH06_FOREIGN_ARION=/tmp/f6c/main_copy`
- command: `python3 -m pytest -p no:cacheprovider -rs tests/test_belief_invariant.py tests/test_capacity_planning_cross_process.py tests/test_ceiling_cross_process.py tests/test_cli_scheduler_watch.py tests/test_goal_transition_invariant.py tests/test_learning_restart.py tests/test_lock_fairness_subprocess.py tests/test_lock_waiting_subprocess.py tests/test_multi_process_scheduler.py tests/test_plan_hardening.py tests/test_plan_invariant.py tests/test_prune_restart.py tests/test_reservation_cross_process.py tests/test_reservation_observability.py tests/test_reservation_restart.py tests/test_scheduler_restart.py tests/test_strategy_outcome_crossprocess.py tests/test_telemetry_restart.py tests/test_weighted_cross_process.py`
- exit code: **1**; wrapper elapsed: 60.19 s; note: candidate tests + `main`'s `arion` in the parent and in every child
- pytest final line: `2 failed, 133 passed in 59.81s`
- failure headers (2):
  - `test_subprocess_crash_before_the_attempt_reclaims_and_reruns_exactly_once` at `tests/test_scheduler_restart.py:378` — `AssertionError: assert 2 == 1`
  - `test_subprocess_crash_inside_a_mutation_is_fenced_and_never_replayed` at `tests/test_scheduler_restart.py:398` — `AssertionError: assert <GoalStatus.C...: 'completed'> == <GoalStatus.B...ED: 'blocked'>`

```text
........................................................................ [ 53%]
.............................................FF................          [100%]
=================================== FAILURES ===================================
__ test_subprocess_crash_before_the_attempt_reclaims_and_reruns_exactly_once ___

tmp_path = PosixPath('/tmp/pytest-of-user/pytest-16/test_subprocess_crash_before_t0')

    def test_subprocess_crash_before_the_attempt_reclaims_and_reruns_exactly_once(tmp_path):
        # the parent engine's sandbox lives at tmp_path/"wsandbox" (see _env);
        # the child uses the SAME directory so the rerun mutates the same file
        sb = tmp_path / "wsandbox"
        sb.mkdir()
        (sb / "a.txt").write_text("a", encoding="utf-8")
        db = str(tmp_path / "sub.db")
    
        # the child acquires the mutation lock, marks its work RUNNING, then
        # dies immediately BEFORE the write-ahead mutation intent is recorded,
        # so the capability was provably never invoked
        _crash_worker("crash-before-attempt", tmp_path, db, sb)
    
        # fresh engine: run the goal to completion - exactly one mutation.
        env, goal_id = _fresh_env(tmp_path)
        results = env.engine.run_goals([goal_id])
        assert results[goal_id].status == GoalStatus.COMPLETED
        assert (sb / "a.txt").read_text(encoding="utf-8") == "x"
        # the child never reached the capability; the rerun is the only attempt
        # and the only SUCCEEDED mutation - no duplicate
        attempted = [e for e in env.storage.list_events() if e.kind == "mutation.attempted"]
        succeeded = [e for e in env.storage.list_events() if e.kind == "mutation.succeeded"]
>       assert len(attempted) == 1
E       AssertionError: assert 2 == 1
E        +  where 2 = len([AuditEvent(kind='mutation.attempted', task_id='task_64cee111fcce', step_id='step_0', success=True, detail={'capabilit...': 'a.txt', 'attempt': 1}, actor='system', ts='2026-12-06T06:20:55.745452+00:00', id='evt_550079529c6b', work_id=None)])

tests/test_scheduler_restart.py:378: AssertionError
_____ test_subprocess_crash_inside_a_mutation_is_fenced_and_never_replayed _____

tmp_path = PosixPath('/tmp/pytest-of-user/pytest-16/test_subprocess_crash_inside_a0')

    def test_subprocess_crash_inside_a_mutation_is_fenced_and_never_replayed(tmp_path):
        """A crash INSIDE a mutation leaves the outcome unknown. The shipped
        write action is mutating and non-retry-safe, so the restarted engine
        fences the step IN_DOUBT with a REQUIRED recovery record and never
        dispatches it again - across a real process boundary."""
        sb = tmp_path / "wsandbox"
        sb.mkdir()
        (sb / "a.txt").write_text("a", encoding="utf-8")
        db = str(tmp_path / "sub.db")
    
        # the child dies inside the capability, after the write-ahead intent
        _crash_worker("crash-running", tmp_path, db, sb)
    
        env, goal_id = _fresh_env(tmp_path)
        results = env.engine.run_goals([goal_id])
>       assert results[goal_id].status == GoalStatus.BLOCKED
E       AssertionError: assert <GoalStatus.C...: 'completed'> == <GoalStatus.B...ED: 'blocked'>
E         
E         - blocked
E         + completed

tests/test_scheduler_restart.py:398: AssertionError
2 failed, 133 passed in 59.81s
```

### `I2_wholerun_foreign_main_new10` — Wrong-tree control (every process)

- tree: `/tmp/f6c/cand`; environment: `PYTHONPATH=/tmp/f6c/site_all:/tmp/f6c/pylib FRESH06_FOREIGN_ARION=/tmp/f6c/main_copy`
- command: `python3 -m pytest -p no:cacheprovider -rs tests/test_canonical_outcome_contract.py tests/test_f10_child_import_attestation.py tests/test_f10_crash_recovery_verification.py tests/test_false_success_end_to_end.py tests/test_git_meta_robustness.py tests/test_mutation_crash_integrity.py tests/test_round21_outcome_truth.py tests/test_round22_false_success_loop.py tests/test_round3_coordination_gates.py tests/test_round3_release_gates.py`
- exit code: **2**; wrapper elapsed: 0.61 s; note: collection interrupted by 2 import errors
- pytest final line: `2 errors in 0.33s`
- failure headers (2):
  - `ERROR collecting tests/test_f10_crash_recovery_verification.py` at `tests/test_f10_crash_recovery_verification.py:55` — `ModuleNotFoundError: No module named 'arion.state.intents'`
  - `ERROR collecting tests/test_mutation_crash_integrity.py` at `tests/test_mutation_crash_integrity.py:38` — `ModuleNotFoundError: No module named 'arion.state.intents'`

```text

==================================== ERRORS ====================================
________ ERROR collecting tests/test_f10_crash_recovery_verification.py ________
ImportError while importing test module '/tmp/f6c/cand/tests/test_f10_crash_recovery_verification.py'.
Hint: make sure your test modules/packages have valid Python names.
Traceback:
/usr/lib/python3.11/importlib/__init__.py:126: in import_module
    return _bootstrap._gcd_import(name[level:], package, level)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
tests/test_f10_crash_recovery_verification.py:55: in <module>
    from arion.state.intents import (
E   ModuleNotFoundError: No module named 'arion.state.intents'
___________ ERROR collecting tests/test_mutation_crash_integrity.py ____________
ImportError while importing test module '/tmp/f6c/cand/tests/test_mutation_crash_integrity.py'.
Hint: make sure your test modules/packages have valid Python names.
Traceback:
/usr/lib/python3.11/importlib/__init__.py:126: in import_module
    return _bootstrap._gcd_import(name[level:], package, level)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
tests/test_mutation_crash_integrity.py:38: in <module>
    from arion.state.intents import INTENT_IN_FLIGHT, INTENT_SETTLED, MutationIntent, MutationIntentError
E   ModuleNotFoundError: No module named 'arion.state.intents'
!!!!!!!!!!!!!!!!!!! Interrupted: 2 errors during collection !!!!!!!!!!!!!!!!!!!!
2 errors in 0.33s
```

### `I2b_wholerun_foreign_main_new10_continue` — Wrong-tree control (every process)

- tree: `/tmp/f6c/cand`; environment: `PYTHONPATH=/tmp/f6c/site_all:/tmp/f6c/pylib FRESH06_FOREIGN_ARION=/tmp/f6c/main_copy`
- command: `python3 -m pytest -p no:cacheprovider -rs tests/test_canonical_outcome_contract.py tests/test_f10_child_import_attestation.py tests/test_f10_crash_recovery_verification.py tests/test_false_success_end_to_end.py tests/test_git_meta_robustness.py tests/test_mutation_crash_integrity.py tests/test_round21_outcome_truth.py tests/test_round22_false_success_loop.py tests/test_round3_coordination_gates.py tests/test_round3_release_gates.py --continue-on-collection-errors`
- exit code: **1**; wrapper elapsed: 55.39 s; note: full tracebacks
- pytest final line: `131 failed, 58 passed, 2 errors in 55.10s`
- failure headers (161):
  - per file: `tests/test_round3_release_gates.py` ×67; `tests/test_canonical_outcome_contract.py` ×22; `tests/test_false_success_end_to_end.py` ×22; `tests/test_round21_outcome_truth.py` ×18; `tests/test_git_meta_robustness.py` ×9; `tests/test_round22_false_success_loop.py` ×9; `?` ×5; `tests/test_round3_coordination_gates.py` ×5; `tests/test_f10_child_import_attestation.py` ×2; `tests/test_f10_crash_recovery_verification.py` ×1; `tests/test_mutation_crash_integrity.py` ×1
  - `ERROR collecting tests/test_f10_crash_recovery_verification.py` at `tests/test_f10_crash_recovery_verification.py:55` — `ModuleNotFoundError: No module named 'arion.state.intents'`
  - `ERROR collecting tests/test_mutation_crash_integrity.py` at `tests/test_mutation_crash_integrity.py:38` — `ModuleNotFoundError: No module named 'arion.state.intents'`
  - `test_c01_all_required_steps_skipped_is_not_completion` at `tests/test_canonical_outcome_contract.py:433` — `AssertionError: case 1: canonical outcome contract violated:`
  - `test_c01b_goal_named_required_work_is_skipped_explicitly_and_blocks` at `tests/test_canonical_outcome_contract.py:484` — `AssertionError: case 1 (goal-named guard): canonical outcome contract violated:`
  - `test_c02_some_required_steps_skipped_is_partial_not_completion` at `tests/test_canonical_outcome_contract.py:516` — `AssertionError: case 2: canonical outcome contract violated:`
  - `test_c02_skipped_prerequisite_does_not_release_a_required_dependent` at `tests/test_canonical_outcome_contract.py:532` — ``
  - `_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _` at `?` — `AttributeError: NOT_RUN`
  - `test_c03_optional_step_skipped_does_not_block_or_poison_completion` at `tests/test_canonical_outcome_contract.py:600` — `AssertionError: case 3: canonical outcome contract violated:`
  - `test_c04_authorization_denial_stays_denied` at `tests/test_canonical_outcome_contract.py:626` — `AssertionError: case 4: canonical outcome contract violated:`
  - `test_c05_execution_failure_is_failed_not_denied` at `tests/test_canonical_outcome_contract.py:677` — `AssertionError: case 5: canonical outcome contract violated:`
  - … 151 more; the complete node-ID list is in `wholerun-foreign-main-failed-nodeids-candidate-5c505a41.tsv` (case I2c)

<details><summary>first 40 lines and last 12 lines of the log</summary>

```text
FF.FFFF.F.FFFFF.FFFFF..FFFF.F...F.....FFFFFFFF.FFFFFFFFFFFFF...FFFFFFFFF [ 38%]
FFFF.....F..F.FFF..FF...FF.F....F.F.FF.....FFFF....F..FFFF.F.FFF.FFFFFFF [ 76%]
FFFFFFFF.F.FFFFFF.FF.FFFFFFFFFFFFFFFFFFF.FFFF                            [100%]
==================================== ERRORS ====================================
________ ERROR collecting tests/test_f10_crash_recovery_verification.py ________
ImportError while importing test module '/tmp/f6c/cand/tests/test_f10_crash_recovery_verification.py'.
Hint: make sure your test modules/packages have valid Python names.
Traceback:
/usr/lib/python3.11/importlib/__init__.py:126: in import_module
    return _bootstrap._gcd_import(name[level:], package, level)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
tests/test_f10_crash_recovery_verification.py:55: in <module>
    from arion.state.intents import (
E   ModuleNotFoundError: No module named 'arion.state.intents'
___________ ERROR collecting tests/test_mutation_crash_integrity.py ____________
ImportError while importing test module '/tmp/f6c/cand/tests/test_mutation_crash_integrity.py'.
Hint: make sure your test modules/packages have valid Python names.
Traceback:
/usr/lib/python3.11/importlib/__init__.py:126: in import_module
    return _bootstrap._gcd_import(name[level:], package, level)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
tests/test_mutation_crash_integrity.py:38: in <module>
    from arion.state.intents import INTENT_IN_FLIGHT, INTENT_SETTLED, MutationIntent, MutationIntentError
E   ModuleNotFoundError: No module named 'arion.state.intents'
=================================== FAILURES ===================================
____________ test_c01_all_required_steps_skipped_is_not_completion _____________

root = PosixPath('/tmp/pytest-of-user/pytest-17/test_c01_all_required_steps_sk0')

    def test_c01_all_required_steps_skipped_is_not_completion(root):
        planner = FixedPlanPlanner([_read_step("alpha.txt", 0), _read_step("beta.txt", 1)],
                                   {"filesystem.read"})
        violations: list[str] = []
        with closing(_engine(root, planner=planner)) as engine:
            # Cycle 1: alpha fails (the task stops at the first failure).
            # Cycle 2: alpha is skipped, beta runs and fails.
            # Cycle 3: both are skipped - nothing executes.
            goal, after, task = _run_cycles(engine, "read the two input files", 3)
            assert not (root / "sandbox" / "alpha.txt").exists()
            assert not (root / "sandbox" / "beta.txt").exists()
…
                   optional=False):
>       return PlanStep(
            index=index, intent=f"read {path}", capability="filesystem.read",
            action="read", scope="filesystem:read", params={"path": path},
            status=StepStatus(status),
            verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
            max_attempts=max_attempts, optional=optional,
        )
E       TypeError: PlanStep.__init__() got an unexpected keyword argument 'optional'

tests/test_round3_release_gates.py:119: TypeError
131 failed, 58 passed, 2 errors in 55.10s
```

</details>

### `I2c_wholerun_foreign_main_new10_rf` — Wrong-tree control (every process)

- tree: `/tmp/f6c/cand`; environment: `PYTHONPATH=/tmp/f6c/site_all:/tmp/f6c/pylib FRESH06_FOREIGN_ARION=/tmp/f6c/main_copy`
- command: `python3 -m pytest -p no:cacheprovider -rs tests/test_canonical_outcome_contract.py tests/test_f10_child_import_attestation.py tests/test_f10_crash_recovery_verification.py tests/test_false_success_end_to_end.py tests/test_git_meta_robustness.py tests/test_mutation_crash_integrity.py tests/test_round21_outcome_truth.py tests/test_round22_false_success_loop.py tests/test_round3_coordination_gates.py tests/test_round3_release_gates.py --continue-on-collection-errors --tb=no -rf`
- exit code: **1**; wrapper elapsed: 52.23 s; note: same condition, reporting-only change; node-ID list in the TSV
- pytest final line: `131 failed, 58 passed, 2 errors in 51.93s`

<details><summary>first 40 lines and last 12 lines of the log</summary>

```text
FF.FFFF.F.FFFFF.FFFFF..FFFF.F...F.....FFFFFFFF.FFFFFFFFFFFFF...FFFFFFFFF [ 38%]
FFFF.....F..F.FFF..FF...FF.F....F.F.FF.....FFFF....F..FFFF.F.FFF.FFFFFFF [ 76%]
FFFFFFFF.F.FFFFFF.FF.FFFFFFFFFFFFFFFFFFF.FFFF                            [100%]
=========================== short test summary info ============================
FAILED tests/test_canonical_outcome_contract.py::test_c01_all_required_steps_skipped_is_not_completion
FAILED tests/test_canonical_outcome_contract.py::test_c01b_goal_named_required_work_is_skipped_explicitly_and_blocks
FAILED tests/test_canonical_outcome_contract.py::test_c02_some_required_steps_skipped_is_partial_not_completion
FAILED tests/test_canonical_outcome_contract.py::test_c02_skipped_prerequisite_does_not_release_a_required_dependent
FAILED tests/test_canonical_outcome_contract.py::test_c03_optional_step_skipped_does_not_block_or_poison_completion
FAILED tests/test_canonical_outcome_contract.py::test_c04_authorization_denial_stays_denied
FAILED tests/test_canonical_outcome_contract.py::test_c05_execution_failure_is_failed_not_denied
FAILED tests/test_canonical_outcome_contract.py::test_c06_http_error_status_is_not_success
FAILED tests/test_canonical_outcome_contract.py::test_c06_memory_off_http_error_status_is_not_success
FAILED tests/test_canonical_outcome_contract.py::test_c07_unverifiable_read_is_not_verified_success
FAILED tests/test_canonical_outcome_contract.py::test_c07_fabricated_read_is_not_verified_success
FAILED tests/test_canonical_outcome_contract.py::test_c07_mutation_is_not_validated_by_the_executors_self_report
FAILED tests/test_canonical_outcome_contract.py::test_c09_in_doubt_mutation_is_neither_completed_nor_repeated
FAILED tests/test_canonical_outcome_contract.py::test_c10_conflicting_observations_do_not_coexist
FAILED tests/test_canonical_outcome_contract.py::test_c11_false_success_episode_does_not_become_knowledge
FAILED tests/test_canonical_outcome_contract.py::test_c11_false_negative_guidance_blocks_until_later_evidence_corrects_it
FAILED tests/test_canonical_outcome_contract.py::test_c12_later_verified_success_corrects_earlier_failure
FAILED tests/test_canonical_outcome_contract.py::test_c03_memory_off_failed_optional_step_does_not_block_completion
FAILED tests/test_canonical_outcome_contract.py::test_c07_memory_off_unverifiable_read_is_not_verified_success
FAILED tests/test_canonical_outcome_contract.py::test_c07_memory_off_mutation_is_not_validated_by_self_report
FAILED tests/test_canonical_outcome_contract.py::test_c07_memory_off_fabricated_read_is_not_verified_success
FAILED tests/test_canonical_outcome_contract.py::test_c09_memory_off_in_doubt_mutation_is_neither_completed_nor_repeated
FAILED tests/test_f10_child_import_attestation.py::test_f10_child_attests_the_intended_tree_and_reaches_the_crash_point
FAILED tests/test_f10_child_import_attestation.py::test_f10_child_that_misses_the_crash_point_fails_the_probe
FAILED tests/test_false_success_end_to_end.py::test_skipped_required_work_does_not_complete_task_or_goal
FAILED tests/test_false_success_end_to_end.py::test_skipped_required_work_is_not_recorded_as_completed_knowledge
FAILED tests/test_false_success_end_to_end.py::test_false_success_knowledge_does_not_survive_restart
FAILED tests/test_false_success_end_to_end.py::test_episode_verification_names_steps_that_were_not_established
FAILED tests/test_false_success_end_to_end.py::test_beliefs_about_one_resource_do_not_contradict
FAILED tests/test_false_success_end_to_end.py::test_policy_denial_does_not_become_completion_or_achievable_knowledge
FAILED tests/test_false_success_end_to_end.py::test_human_denial_does_not_become_completion_or_achievable_knowledge
FAILED tests/test_false_success_end_to_end.py::test_retargeted_step_does_not_complete_the_goal
FAILED tests/test_false_success_end_to_end.py::test_false_prefer_does_not_redirect_work
FAILED tests/test_false_success_end_to_end.py::test_http_error_status_is_not_a_successful_fetch
FAILED tests/test_false_success_end_to_end.py::test_unsupported_goal_is_not_completed_by_a_read
FAILED tests/test_false_success_end_to_end.py::test_non_finite_observation_is_not_accepted
…
FAILED tests/test_round3_release_gates.py::test_goal_blocks_on_skipped_required_work
FAILED tests/test_round3_release_gates.py::test_blocked_goal_does_not_replan_in_a_loop
FAILED tests/test_round3_release_gates.py::test_newer_plan_version_clears_the_stale_blocker_and_completes
FAILED tests/test_round3_release_gates.py::test_shared_goal_loop_blocks_on_skipped_work
FAILED tests/test_round3_release_gates.py::test_goal_named_avoided_resource_is_skipped_and_never_substituted
FAILED tests/test_round3_release_gates.py::test_evaluator_blocks_on_skipped_required_steps
FAILED tests/test_round3_release_gates.py::test_evaluator_skip_only_failure_is_skipped_work_not_a_replan_trigger
FAILED tests/test_round3_release_gates.py::test_evaluator_optional_skip_does_not_block_and_duplicate_cannot_rescue
FAILED tests/test_round3_release_gates.py::test_evaluator_work_skipped_blocker_is_a_mirror
FAILED tests/test_round3_release_gates.py::test_skipped_work_is_a_typed_failure_record_not_success
FAILED tests/test_round3_release_gates.py::test_success_without_a_verification_policy_is_unverified_not_passed
131 failed, 58 passed, 2 errors in 51.93s
```

</details>

### `P3_probe_wholerun` — Wrong-tree control (every process)

- tree: `/tmp/f6c/cand`; environment: `PYTHONPATH=/tmp/f6c/site_all:/tmp/f6c/pylib FRESH06_FOREIGN_ARION=/tmp/f6c/main_copy`
- command: `python3 -m pytest -p no:cacheprovider -rs -s /tmp/f6c/probe_wholerun.py`
- exit code: **0**; wrapper elapsed: 0.18 s; note: parent attestation under the all-process finder
- pytest final line: `============================== 1 passed in 0.01s ===============================`

```text
============================= test session starts ==============================
platform linux -- Python 3.11.2, pytest-9.2.0, pluggy-1.7.0
rootdir: /tmp/f6c
collected 1 item

../probe_wholerun.py PARENT (pytest) arion.__file__ = /tmp/f6c/main_copy/arion/__init__.py
.

============================== 1 passed in 0.01s ===============================
```

### `J1_full_suite_candidate` — Full-suite reference

- tree: `/tmp/f6c/cand`; environment: `PYTHONPATH=/tmp/f6c/pylib`
- command: `python3 -m pytest -p no:cacheprovider -rs (no arguments: testpaths = tests)`
- exit code: **not captured**; wrapper elapsed: not retained; note: first run; the shell call was interrupted by the platform after 136 s while pytest continued
- pytest final line: `2794 passed, 3 skipped in 246.86s (0:04:06)`
- skip: `SKIPPED [1] tests/smoke/test_live_provider.py:265: ARION_LLM_BASE_URL / ARION_LLM_API_KEY not set - live-provider smoke test skipped. Set ARION_LLM_BASE_URL (e.g. to a local OpenAI-compatible endpoint) to run it.`
- skip: `SKIPPED [1] tests/test_capabilities.py:53: symlinks not supported on this platform`
- skip: `SKIPPED [1] tests/test_issue18_audit_regressions.py:87: got empty parameter set for (probe, finding, invariant)`

```text
....s................................................................... [  2%]
........................................................................ [  5%]
........................................................................ [  7%]
.................................s...................................... [ 10%]
........................................................................ [ 12%]
........................................................................ [ 15%]
........................................................................ [ 18%]
........................................................................ [ 20%]
........................................................................ [ 23%]
........................................................................ [ 25%]
........................................................................ [ 28%]
........................................................................ [ 30%]
........................................................................ [ 33%]
........................................................................ [ 36%]
........................................................................ [ 38%]
........................................................................ [ 41%]
......................................................s................. [ 43%]
........................................................................ [ 46%]
........................................................................ [ 48%]
........................................................................ [ 51%]
........................................................................ [ 54%]
........................................................................ [ 56%]
........................................................................ [ 59%]
........................................................................ [ 61%]
........................................................................ [ 64%]
........................................................................ [ 66%]
........................................................................ [ 69%]
........................................................................ [ 72%]
........................................................................ [ 74%]
........................................................................ [ 77%]
........................................................................ [ 79%]
........................................................................ [ 82%]
........................................................................ [ 84%]
........................................................................ [ 87%]
........................................................................ [ 90%]
........................................................................ [ 92%]
........................................................................ [ 95%]
........................................................................ [ 97%]
.............................................................            [100%]
=========================== short test summary info ============================
SKIPPED [1] tests/smoke/test_live_provider.py:265: ARION_LLM_BASE_URL / ARION_LLM_API_KEY not set - live-provider smoke test skipped. Set ARION_LLM_BASE_URL (e.g. to a local OpenAI-compatible endpoint) to run it.
SKIPPED [1] tests/test_capabilities.py:53: symlinks not supported on this platform
SKIPPED [1] tests/test_issue18_audit_regressions.py:87: got empty parameter set for (probe, finding, invariant)
2794 passed, 3 skipped in 246.86s (0:04:06)
```

### `J2_full_suite_candidate_wrapped` — Full-suite reference

- tree: `/tmp/f6c/cand`; environment: `PYTHONPATH=/tmp/f6c/pylib`
- command: `python3 -m pytest -p no:cacheprovider -rs (no arguments: testpaths = tests)`
- exit code: **0**; wrapper elapsed: 239.99 s; note: repeat with the wrapper; identical counts
- pytest final line: `2794 passed, 3 skipped in 239.40s (0:03:59)`
- skip: `SKIPPED [1] tests/smoke/test_live_provider.py:265: ARION_LLM_BASE_URL / ARION_LLM_API_KEY not set - live-provider smoke test skipped. Set ARION_LLM_BASE_URL (e.g. to a local OpenAI-compatible endpoint) to run it.`
- skip: `SKIPPED [1] tests/test_capabilities.py:53: symlinks not supported on this platform`
- skip: `SKIPPED [1] tests/test_issue18_audit_regressions.py:87: got empty parameter set for (probe, finding, invariant)`

```text
....s................................................................... [  2%]
........................................................................ [  5%]
........................................................................ [  7%]
.................................s...................................... [ 10%]
........................................................................ [ 12%]
........................................................................ [ 15%]
........................................................................ [ 18%]
........................................................................ [ 20%]
........................................................................ [ 23%]
........................................................................ [ 25%]
........................................................................ [ 28%]
........................................................................ [ 30%]
........................................................................ [ 33%]
........................................................................ [ 36%]
........................................................................ [ 38%]
........................................................................ [ 41%]
......................................................s................. [ 43%]
........................................................................ [ 46%]
........................................................................ [ 48%]
........................................................................ [ 51%]
........................................................................ [ 54%]
........................................................................ [ 56%]
........................................................................ [ 59%]
........................................................................ [ 61%]
........................................................................ [ 64%]
........................................................................ [ 66%]
........................................................................ [ 69%]
........................................................................ [ 72%]
........................................................................ [ 74%]
........................................................................ [ 77%]
........................................................................ [ 79%]
........................................................................ [ 82%]
........................................................................ [ 84%]
........................................................................ [ 87%]
........................................................................ [ 90%]
........................................................................ [ 92%]
........................................................................ [ 95%]
........................................................................ [ 97%]
.............................................................            [100%]
=========================== short test summary info ============================
SKIPPED [1] tests/smoke/test_live_provider.py:265: ARION_LLM_BASE_URL / ARION_LLM_API_KEY not set - live-provider smoke test skipped. Set ARION_LLM_BASE_URL (e.g. to a local OpenAI-compatible endpoint) to run it.
SKIPPED [1] tests/test_capabilities.py:53: symlinks not supported on this platform
SKIPPED [1] tests/test_issue18_audit_regressions.py:87: got empty parameter set for (probe, finding, invariant)
2794 passed, 3 skipped in 239.40s (0:03:59)
```

## Sabotage definitions (disposable copies only — never in the repository)

Each sabotaged tree is a `cp -a` copy of the pristine export `/tmp/f6c/cand` with exactly the hunk below applied
(`diff -ru` against the pristine export; timestamps and the runtime `arion_data/` directory that test runs created
inside the pristine export are omitted).


### cand_sab

```diff
@@ -1797,4 +1797,4 @@
 
 
 if __name__ == "__main__":
-    sys.exit(main())
+    raise ImportError("fresh-06 sabotage: simulated child setup/import failure")


```

### cand_sab2

```diff
@@ -191,6 +191,7 @@
         return 0
 
     if args.mode == "wait-write":
+        raise ImportError("fresh-06 sabotage: simulated setup failure in wait-write child")
         # ADR-022/023: full pipeline with bounded lock-contention waiting
         # (durable FIFO queue); the engine waits in-process until the holder
         # releases (or the deadline). With --mark-queued, prints a QUEUED


```

### cand_f10sab

```diff
@@ -399,6 +399,7 @@
 
 
 def _crash_child(root):
+    raise ImportError("fresh-06 sabotage: simulated setup failure in the F10 crash child")
     import arion  # attest the tree this child actually imported
 
     (root / "child-import.txt").write_text(


```

### cand_mutsab

```diff
@@ -175,6 +175,7 @@
 
 def _crash_append_child(root: Path):
     """Runs the approved append and dies inside the capability (exit 86)."""
+    raise ImportError("fresh-06 sabotage: simulated setup failure in the mutation-crash child")
     engine = _build(root)
     engine.registry.register(
         CrashAfterSideEffect(root / "sandbox", root / "crash-signal.txt"))


```

### cand_rc1

```diff
@@ -399,6 +399,7 @@
 
 
 def _crash_child(root):
+    raise ImportError("fresh-06 sabotage: simulated setup failure in the F10 crash child")
     import arion  # attest the tree this child actually imported
 
     (root / "child-import.txt").write_text(
@@ -73,6 +73,7 @@
 # set").  That skip is a harness artefact, not a product skip: the mechanism is
 # kept so a newly confirmed defect is a one-line addition here.
 UNFIXED_GATES = [
+    pytest.param(repro.crash_append_duplicate, "F10", "constructed: harness breakage in a newly registered unfixed gate", id="F10-crash-append"),
 ]
 
 

```

