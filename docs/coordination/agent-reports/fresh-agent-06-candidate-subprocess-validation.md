# Fresh-06 — Candidate-specific subprocess validation on the canonical pin (Issue #77 follow-on, phase 2)

## 1. Identity, assignment and boundaries

| Field | Value |
|---|---|
| Fresh-Agent ID | **Fresh-06** (PR #65). A new Fresh identity: **not** Agent 6, no production-write authority (Issue #77 §2, §7). |
| Assignment | Issue #77 follow-on for Fresh-06, coordinator update 2026-12-06T05:59:29Z: validate the subprocess / hermeticity lane against the canonical pin in a **test-only lane**. |
| Phase 1 (complete) | Read-only inventory on `main` @ `77dad38…`: `fresh-agent-06-subprocess-harness-inventory.md` (commit `c4de0019ca6922032b6b90ab6903248d96add072`). Its results are **baseline / interim / non-canonical** and are **not pooled** with anything in this report. |
| Owners I coordinate with | **Agent 29** (test-harness integrity, PR #59) and **Agent 27** (CI, PR #38). |
| Overlap boundary | Read-only with respect to everyone else. Not touched: Agent 29's `tests/harness/*` (exists only on PR #59, **not present on the pin**), `tests/conftest.py`, shared fixtures, shared gate modules, `scripts/audit_issue18_repro.py`, `tests/test_issue18_audit_regressions.py`, `pyproject.toml`, `.github/**`, ADRs, any other agent's branch, the pinned ref. **No probe or test module was added to the repository**: the assignment permits uniquely owned probes "where approved", and no approval exists — §10. |
| Coordination status | Asynchronous only. Direct issue comments are permission-blocked for this integration (exact error recorded in the PR #65 conversation), so the registry entry is published in PR #65's conversation. I do **not** claim Agent 29's or Agent 27's agreement with anything here. |
| Report type | Candidate-specific test evidence. **Not** a release judgement. Release remains **HOLD / NOT READY**; Agent 28 decides. |

## 2. Tested source SHAs, artifacts and environment

| Item | Value |
|---|---|
| **Tested source SHA (every case)** | `5c505a413de867d485a53ad8d66da5bd097cb9c2` — `candidate/reliability-2026-12-05`, tree `5410763bd0b46dab426bc28cceed0862cefd1d25`. Identical to PR #62 head (OPEN, draft). |
| Pin verification | `gh api …/git/refs/heads/{main,candidate/reliability-2026-12-05,coordination/30-agent-work-orders-2026-12-05}` → `77dad38…` / `5c505a41…` / `a4e3fa4b…`; `git fetch --unshallow --no-tags origin` then `git merge-base --is-ancestor 77dad38… 5c505a41…` → yes; `gh api …/compare/77dad38…...5c505a41…` → `ahead_by 61, behind_by 0`; 13 commits after `d03f4b02…`, 9 after `e0905fd…`; 31 files under `arion/` differ from `main`, 0 from `e0905fd…`; `git ls-tree -r 5c505a41… -- .github` → 0 files. |
| **Test SHA** | The pin itself. Fresh-06 authored **no** test module, so the overlay is empty and every test executed is the candidate's own test at the candidate SHA. |
| **Report SHA** | The commit that adds this report on `arena/c68b5f0a-arion`; recorded in the PR #65 registry comment and in `docs/coordination/agent-evidence/fresh-agent-06/README.md`. |
| Report branch | `arena/c68b5f0a-arion` (fixed session branch). Report-only PR #65 stays open / draft / unmerged. |
| Isolation | `git archive 5c505a41… \| tar -x -C /tmp/f6c/cand` (586 files; `git hash-object` spot-checks against the tree blobs matched). Sabotaged variants are `cp -a` copies of that export. Nothing was executed from the repository working tree. |
| Environment | CPython 3.11.2 (`/usr/bin/python3`), Linux x86_64; pytest 9.2.0, pluggy 1.7.0 via `pip install --target /tmp/f6c/pylib` (not into the repository, not into system site-packages); `arion` **not** pip-installed — the parent imports the tree under test through the current directory. |
| CI | **none on the pin** — `gh api …/commits/5c505a41…/check-runs` → `total_count: 0`; `…/status` → `pending`, 0 statuses; the pin has no `.github/` directory. **Local pytest is not GitHub Actions.** |

Evidence (all under `docs/coordination/agent-evidence/fresh-agent-06/`):

| File | Content |
|---|---|
| `candidate-run-log-summaries.md` | Every executed case: tree, environment, exact command, exit code, elapsed, pytest final line, skip lines, failure headers, log excerpts, sabotage diffs. |
| `candidate-static-scan-commands.md` | Static-scan commands on the pin with exit codes and counts (C1–C20) and derived counts. |
| `inventory-spawning-tests-candidate-5c505a41.tsv` | The 86 child-spawning tests in 29 files on the pin (node ID, line, spawn site). |
| `name-vs-mechanism-mismatches-candidate-5c505a41.tsv` | The 6 tests whose names suggest a child process but which spawn none. |
| `wholerun-foreign-main-failed-nodeids-candidate-5c505a41.tsv` | All 135 failing / erroring entries of the whole-run wrong-tree control (case I1: 2 failures; case I2c: 131 failures + 2 collection errors). |
| `experiment-scripts/` | The evidence-only helper scripts used (two `sitecustomize` finders, two probes, the run wrapper, the `ast` scanner). They live under `docs/`, are **not** under `tests/`, are not collected by `testpaths = ["tests"]`, and are **not** the proposed probes of §10. |

## 3. Lane rules applied

1. **Isolated export of the pin only.** No run used `main`, PR #54, an earlier PR #62 commit or any other candidate tree.
2. **No overlay.** Fresh-06 wrote no test module; the tests are the candidate's.
3. **Attestation of the imported tree.** For every wrong-tree case the parent's and the children's `arion.__file__` were observed (cases P1, P2, P3) and the sabotage cases print the parent's tree in the failure text.
4. **Setup/import failures are failures.** Each sabotage makes a child raise `ImportError` before it can do its work; a run that passes, skips, xfails or hangs on such a tree is reported as a defect, not a pass.
5. **No pooling.** Counts are per case, per SHA, per environment. A skipped, xfailed, uncollected, setup-failed or wrong-tree test is **not** a PASS.
6. **No production or shared-gate edits.** Sabotage existed only in disposable copies under `/tmp/f6c/`; the pinned ref was not moved or force-pushed.
7. **Re-fetched live refs** before this phase (`gh api` refs above); no candidate SHA was invented.

## 4. Candidate census — child-spawning tests on the pin

Totals: **29 files, 86 tests, 101 spawn sites** spawn ≥1 child (`main`: 19 files, 54 tests).

| Measure | `main` @ `77dad38…` (phase 1) | Pin `5c505a41…` (this phase) |
|---|---:|---:|
| Child-spawning test functions / files | 54 / 19 | **86 / 29** |
| Spawning tests whose child writes its imported `arion.__file__` | 0 | **10** (8 in `tests/test_f10_crash_recovery_verification.py`, 2 in `tests/test_f10_child_import_attestation.py`) |
| Spawning tests with **no** child-side tree attestation | 54 | **76** |
| Children that compare their tree with an expected tree | 0 | **1 of the 3 attestation sites** — `scripts/audit_issue18_repro.py::_attest_child_tree` requires child == parent `arion.__file__` **and** child == `_REPO/arion/__init__.py`; the two test-file assertions (`tests/test_f10_child_import_attestation.py:47`, `tests/test_f10_crash_recovery_verification.py:394`) compare with the parent's `arion.__file__` only |
| Name/mechanism mismatches | 6 | 6 (same set) |
| `os.fork` / `multiprocessing` / `os.system` / `os.popen` / asyncio subprocess in `tests`, `scripts`, `arion` | 0 | 0 |
| Production `arion/` spawn sites | 0 (5 prose mentions) | 0 (5 prose mentions) |

A further gate, `tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F10-crash-append]`, spawns the F10 crash child **indirectly** through `scripts/audit_issue18_repro.py`, so the `ast` scan over `tests/` does not list it; that child attests.

Static rows on the pin that keep the phase-1 findings alive (details: `candidate-static-scan-commands.md`):
`CRASHED` still exists only in the `_scheduler_restart_worker.py` docstring (C10) and `crash-queued` is still invoked by no test (C11) → **SHI-05 persists**;
the four unbounded `readline()` loops in `tests/test_lock_fairness_subprocess.py` are still there (C14) and no pytest timeout is configured (C15) → **SHI-03 basis persists**;
7 of 10 `returncode == 1` asserts still carry no diagnostic message (C17) → **SHI-04 persists**;
`tests/test_cli_scheduler_watch.py:125` still sends the child's stderr to `DEVNULL` (C18).

## 5. Executed cases

Full commands, environments, exit codes, elapsed times, counts, failure headers and log excerpts: `candidate-run-log-summaries.md`.

| Case | What was run | Exit | Elapsed | Counts |
|---|---|---:|---:|---|
| C1 | Pristine pin: the 29 spawning files + `tests/test_issue18_audit_regressions.py` | 0 | 85.70 s | **385 passed, 1 skipped** |
| C2 | Same 28 files + Issue #18 gate, children forced to a foreign copy of the pin | 1 | 83.31 s | **10 failed, 368 passed, 1 skipped** |
| C3 | `tests/test_f10_child_import_attestation.py` under the same children-only finder | 0 | 1.69 s | 7 passed (see CSHI-07) |
| P1 / P2 | Parent/child `arion.__file__` probe, finder on / control | 0 / 0 | 0.42 / 0.42 s | 1 passed each |
| D0 / D1 / D2 | `test_watch_follow_is_read_only`: pristine / child cannot start / sibling test on the same sabotaged tree | 0 / 0 / 1 | 2.14 / 2.09 / 0.26 s | 1 passed / **1 passed** / 1 failed |
| E0 / E1 | `test_issue18_fixed_invariant[F10-crash-append]`: pristine / `_crash_child` raises `ImportError` | 0 / 1 | 0.32 / 0.31 s | 1 passed / **1 failed** |
| F0 / F1 | `test_mutation_crash_integrity.py::test_crash_window_no_blind_replay_and_recovery_fences`: pristine / child raises `ImportError` | 0 / 1 | 0.35 / 0.34 s | 1 passed / **1 failed** |
| G1 / G2 | RC-1 shape on the pin: broken `_crash_child` + F10 registered in `UNFIXED_GATES`; desired gate / fixed gate | 0 / 1 | 0.33 / 1.33 s | **1 xfailed** / 1 failed, 11 passed |
| H0 / H0b | `test_lock_fairness_subprocess.py::test_three_subprocesses_fifo_order`, pristine | 0 / 0 | 3.31 / 3.90 s | 1 passed / 1 passed |
| H1 / H1b | Same test, worker `wait-write` raises `ImportError`, under `timeout 30` | **124 / 124** | 30.01 s / — | **no pytest result** (log empty) |
| A1 / A2 / A3 | Agent 29's PYTHONPATH oracle on the F10 gate (foreign first / foreign last / foreign first + console script) | 0 / 0 / 0 | 0.87 / 0.62 / 0.56 s | **1 passed** each |
| I1 | Pin's 19 legacy spawning files, parent **and** children importing `main`'s `arion` | 1 | 60.19 s | **2 failed, 133 passed** |
| I2 | Pin's 10 candidate-only spawning files, same whole-run wrong tree | 2 | 0.61 s | 2 collection errors |
| I2b / I2c | Same, `--continue-on-collection-errors` (I2c adds `--tb=no -rf`) | 1 / 1 | 55.39 / 52.23 s | **131 failed, 58 passed, 2 errors** |
| P3 | Parent attestation under the all-process finder | 0 | 0.18 s | 1 passed (parent = `main`'s `arion`) |
| J1 / J2 | Full suite on the pristine pin (`testpaths = ["tests"]`), unwrapped / wrapped | — / 0 | 246.86 / 239.99 s | **2794 passed, 3 skipped** / **2794 passed, 3 skipped** |

## 6. Findings on the pin

### CSHI-01 — CONFIRMED (High): 76 of 86 spawning tests still cannot tell which tree their child imported

Children-only wrong-tree control (C2): a `MetaPathFinder` installed ahead of `PathFinder` through `sitecustomize` redirects `arion` in every
child that inherits `PYTHONPATH`; the pytest parent keeps the pin. Probe P1: parent `arion.__file__` = `/tmp/f6c/cand/arion/__init__.py`;
all four child shapes modelled on the pin's spawn patterns (inline `-c` with `sys.path.insert(0, <repo>)`, worker-script pattern, `-m`
style, F10 `PYTHONPATH` pattern) resolved to `/tmp/f6c/cand_foreign/arion/__init__.py`. Control P2 (`FRESH06_FOREIGN_ARION` unset): parent and all
children = the pin.

C2 result: **368 passed, 10 failed, 1 skipped**. The 10 failures are exactly the tests whose child attests:
`tests/test_f10_crash_recovery_verification.py::test_w0_crash_before_the_journal_row_replays_exactly_once`,
`…::test_w1_w2_w3_crash_around_the_side_effect_fences[W1/W2-before-effect]`, `…[W3-after-effect]`,
`…::test_w4_crash_after_the_capability_before_the_settle_fences`,
`…::test_w6_settled_before_the_durable_outcome_fences_instead_of_replanning`,
`…::test_w5_lockable_durable_outcome_before_the_settle_leaves_an_orphan_row`,
`…::test_w5_non_lockable_crash_before_the_second_settle_is_harmless`,
`…::test_w9_after_everything_is_durable_nothing_is_in_doubt`,
`…::test_journal_row_survives_a_hard_process_exit`,
and `tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F10-crash-append]` — each with
`child imported another tree: /tmp/f6c/cand_foreign/arion/__init__.py != /tmp/f6c/cand/arion/__init__.py`.

So the F10 lane **fails closed** on a wrong-tree child, and **every other spawning suite in C2 passed while its children resolved `arion`
to a different checkout** (P1 shows this for each of the four spawn patterns used on the pin). The improvement over `main` (0 of 54 → 10
of 86 attesting) is real but leaves 76 tests blind. Path pinning (`sys.path.insert(0, <repo>)`, `PYTHONPATH=<repo>`, `cwd=<repo>`) does
not survive a finder that precedes `PathFinder`.

### CSHI-02 — CONFIRMED (High): with the wrong tree in every process, 133 of 135 legacy subprocess tests still pass

Whole-run wrong-tree control: the same finder, without the "parent keeps the pin" exemption, pointing at an export of `main`
(`77dad38…`), while the tests come from the pin (P3: parent `arion.__file__` = `/tmp/f6c/main_copy/arion/__init__.py`).

- I1 (the 19 legacy spawning files, 135 tests): **133 passed, 2 failed**. The only failures are behavioural differences between the two
  trees, not tree detection: `tests/test_scheduler_restart.py::test_subprocess_crash_before_the_attempt_reclaims_and_reruns_exactly_once`
  (`assert 2 == 1` on `mutation.attempted`) and `…::test_subprocess_crash_inside_a_mutation_is_fenced_and_never_replayed`
  (`GoalStatus.COMPLETED == GoalStatus.BLOCKED`).
- I2c (the 10 candidate-only spawning files): **131 failed, 58 passed, 2 collection errors** — these fail loudly because they exercise
  candidate-only APIs (`ModuleNotFoundError: No module named 'arion.state.intents'` in `tests/test_f10_crash_recovery_verification.py`
  and `tests/test_mutation_crash_integrity.py`; `TypeError: PlanStep.__init__() got an unexpected keyword argument 'optional'`), and the two
  F10 attestation tests that compare child vs parent fail. Per file: `test_round3_release_gates.py` 50, `test_canonical_outcome_contract.py`
  22, `test_false_success_end_to_end.py` 20, `test_round21_outcome_truth.py` 16, `test_round22_false_success_loop.py` 9,
  `test_git_meta_robustness.py` 7, `test_round3_coordination_gates.py` 5, `test_f10_child_import_attestation.py` 2.
  Node IDs: `wholerun-foreign-main-failed-nodeids-candidate-5c505a41.tsv`.

Consequence for gate design: a gate set limited to the legacy suites cannot distinguish "the candidate is good" from "the candidate was
never imported". The candidate-only suites do distinguish it — by failing, not by attestation.

### CSHI-03 — CONFIRMED (High): `test_cli_scheduler_watch.py::test_watch_follow_is_read_only` is still pass-shaped on a dead child

D1 (`arion/interfaces/cli.py` `__main__` raises `ImportError`): `tests/test_cli_scheduler_watch.py::test_watch_follow_is_read_only` →
**1 passed**, exit 0, 2.09 s; pristine D0 → 1 passed, 2.14 s. The test terminates the child after `time.sleep(2.0)` and asserts only on
parent-side state; the child's stderr goes to `DEVNULL` (C18). Negative control D2 on the same tree:
`tests/test_reservation_observability.py::test_cli_watch_shows_reservation_kinds` → 1 failed, exit 1 (`assert 1 == 0`), which shows the
sabotage was effective. Phase-1 SHI-02 is unchanged on the pin.

### CSHI-04 — CONFIRMED (Medium): `test_lock_fairness_subprocess.py` still hangs instead of failing

H1 / H1b (`scripts/_lock_demo_worker.py` `wait-write` raises `ImportError`): `tests/test_lock_fairness_subprocess.py::test_three_subprocesses_fifo_order`
→ **no pytest result**; killed by `timeout 30`, exit **124**, log empty. Pristine H0 / H0b → 1 passed (3.31 s / 3.64 s). Cause (static, C14/C15):
four unbounded `while … is None: proc.stdout.readline()` loops at lines 78, 89, 132, 141 and no pytest timeout. Phase-1 SHI-03 is unchanged.

### CSHI-05 — CONFIRMED (Medium): setup/import failures fail, with different diagnostic quality

- F10 lane (E1): `tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F10-crash-append]` → **1 failed**, exit 1, with
  `Failed: F10: probe did not execute to completion: RuntimeError: crash child did not attest its import (import/setup failure)` and the
  child's traceback plus `parent_tree` in the message. Pristine E0 → 1 passed. **Fails closed, with the cause named.**
- Mutation-crash lane (F1): `tests/test_mutation_crash_integrity.py::test_crash_window_no_blind_replay_and_recovery_fences` → **1 failed**,
  exit 1. The failure comes only from the return-code assert (`assert child.returncode == 86, child.stdout[-2000:] + child.stderr[-2000:]`
  → `assert 1 == 86`); the message does carry the child's traceback, so the cause is visible, but the suite has **no tree attestation** and
  no distinction between "wrong tree" and "right tree, setup failed". Pristine F0 → 1 passed.

### CSHI-06 — CONFIRMED (Medium): the RC-1 xfail shape is present on the pin, masked by a skip

G1: on a copy with a broken `_crash_child` **and** F10 registered in `UNFIXED_GATES`, `tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant`
→ **1 xfailed**, exit 0: harness breakage is absorbed as an expected failure. The test is
`@pytest.mark.xfail(reason="Issue #18 confirmed baseline defect; strict gate must be removed by the fix PR", strict=True)`; `strict=True`
turns an unexpected *pass* into a failure but an exception — including the `Failed` that `_run_probe` raises for a broken probe — is an
expected failure. G2 on the same tree: `test_issue18_fixed_invariant` → 1 failed, 11 passed, exit 1. On the pristine pin
`test_issue18_desired_invariant` is **skipped** in C1, J1 and J2 (`got empty parameter set for (probe, finding, invariant)`; the source
comment at lines 68–74 says so), so the absorption is invisible today and would surface the moment a gate is registered. This re-confirms the
phase-1 correction to Agent 29's round-1 recommendation (a `pytest.fail` inside an `@xfail` is absorbed; only the imperative `pytest.xfail()`
on the defect-observed branch is sound).

### CSHI-07 — NOT REPRODUCED (Medium): Agent 29's PYTHONPATH oracle does not trip the pin's F10 gate

A1 (foreign checkout first on `PYTHONPATH`, `python3 -m pytest`), A2 (foreign last), A3 (foreign first, pytest console script):
`tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F10-crash-append]` → **1 passed**, exit 0 in all three. Static
reason: the parent pins the repository through `-m`/conftest and `_child_env` prepends the repository root to the child's `PYTHONPATH`, so
the child imports the pin and the attestation compares against the parent's `arion.__file__`, which is also the pin.

The pin's F10 attestation therefore detects (a) a finder ahead of `PathFinder` in the child (C2, P1) and (b) a foreign `sitecustomize`
reached through `PYTHONPATH` (the suite's own negative controls), but **not** (c) a foreign-first `PYTHONPATH` inherited by the parent.

Precision about what is compared with what (read on the pin): `scripts/audit_issue18_repro.py::_attest_child_tree` (lines 70–100) is the
strongest site — it requires the marker to exist and then `child_tree == parent_tree` **and** `child_tree == harness_tree`, where
`harness_tree = (_REPO / "arion" / "__init__.py").resolve()`. The test files' own assertions are weaker:
`tests/test_f10_child_import_attestation.py:47` and `tests/test_f10_crash_recovery_verification.py::_assert_child_tree` (line 394) compare
the child's attested path with the **parent's** `arion.__file__` only, i.e. child == parent. Under the whole-run control (I2c) those two
tests fail, which is the expected detection; under the children-only control they cannot fire because their children scrub `PYTHONPATH`.

C3 note: `tests/test_f10_child_import_attestation.py` → 7 passed under the children-only finder. This is **not** evidence that the suite
tolerates a wrong tree: its real children delete `PYTHONPATH` or replace it with the repository root, so the finder is never installed in
them (C3b, measured: inherited → foreign tree; replaced by repo root → pin; deleted → pin). The suite was excluded from C2 for the same
reason.

### CSHI-08 — Informational: full-suite reference run on the pin

J2 (wrapped): **2794 passed, 3 skipped**, 0 failed, 0 xfailed, 0 errors, exit 0, 239.99 s; J1 (unwrapped, identical counts, 246.86 s, exit
code not captured). Skips: `tests/smoke/test_live_provider.py:265` (provider env unset), `tests/test_capabilities.py:53` (symlinks not
supported on this platform), `tests/test_issue18_audit_regressions.py:87` (empty parameter set → `test_issue18_desired_invariant`).
The counts match the figure Agent 2 published (2,794 passed, 3 skipped, 0 xfailed); I did not verify which SHA or environment Agent 2
used. This run is local pytest, not GitHub Actions; the three skips are not passes; and a green suite is not a statement about the
findings above (CSHI-01…CSHI-06 were all produced by suites that pass).

## 7. Positive and negative controls

| Claim under test | Positive control (must pass) | Negative control (must fail) | Result |
|---|---|---|---|
| F10 child attests its tree | C1 (385 passed), E0 (1 passed) | C2 (10 failures, "child imported another tree"), P1 | negative control fires → claim holds for the F10 lane |
| F10 child setup failure is a failure | E0 | E1 (`_crash_child` raises `ImportError`) | fires, cause named |
| Non-F10 children attest their tree | C1 | C2 (368 passed with foreign children), I1 (133 of 135 passed on `main`'s `arion`) | negative control does **not** fire → CSHI-01 / CSHI-02 |
| CLI-watch gate needs a live child | D0 | D1 (dead child) + D2 (sibling on the same tree fails) | D1 passes → CSHI-03 |
| Lock-fairness gate fails boundedly | H0 / H0b | H1 / H1b (worker dies before its marker) | hangs, exit 124 → CSHI-04 |
| Mutation-crash child setup failure is a failure | F0 | F1 | fires via the rc assert only → CSHI-05 |
| `UNFIXED_GATES` cannot absorb harness breakage | G2 (fixed gate fails) | G1 (desired gate) | G1 xfails, exit 0 → CSHI-06 |
| PYTHONPATH oracle trips the F10 gate | E0 | A1 / A2 / A3 | does **not** fire → CSHI-07 (NOT REPRODUCED) |
| Finder is effective / inert | P1 (children → foreign) | P2 (all → pin), P3 (parent → `main`) | both behave as designed |

## 8. Verdicts per case

| # | Hypothesis | Verdict | Basis |
|---:|---|---|---|
| H1 | On the pin, the F10 lane's child attests the imported tree and the gate fails closed on a wrong-tree child | **PASS** | C2, P1, E0, E1 |
| H2 | On the pin, a child setup/import failure in the F10 lane is reported as a failure with the cause | **PASS** | E1 |
| H3 | The pin's F10 lane detects a foreign-first `PYTHONPATH` inherited by the parent (Agent 29's oracle) | **NOT REPRODUCED** | A1, A2, A3 (1 passed each) |
| H4 | The pin's non-F10 spawning suites attest the tree their child imported | **FAIL** | C2 (368 passed), I1 (133 of 135 passed) |
| H5 | `test_watch_follow_is_read_only` fails when its child cannot start | **FAIL** | D1 (1 passed), D2 (sibling fails) |
| H6 | `test_lock_fairness_subprocess.py` fails within a bound when a child dies before its marker | **FAIL** | H1, H1b (exit 124, no result) |
| H7 | The mutation-crash suite fails on a child setup failure | **PASS (narrow)** — it fails, and the assertion message shows the child's traceback | F1 |
| H8 | The mutation-crash suite distinguishes a wrong tree from a setup failure | **FAIL** | F1 (rc assert only; no attestation) |
| H9 | The `UNFIXED_GATES` xfail shape cannot absorb harness breakage | **FAIL (latent)** | G1 (1 xfailed, exit 0); masked today by the skip in C1/J1/J2 |
| H10 | The pin's full suite is green in this environment | **PASS as a local observation only** — not CI, skips are not passes, not a reliability claim | J2 (exit 0, 2794 passed, 3 skipped) |
| H11 | Phase-1 SHI-03 / SHI-04 / SHI-05 static bases persist on the pin | **PASS (static)** | C10, C11, C14, C15, C17, C18 |
| H12 | Phase-1 SHI-06 (corrections to Agent 29's round-2 register) applies to the pin | **NOT RUN** | the register lives on PR #59; not present on the pin |
| H13 | `tests/harness/f10_child_attestation_contract.py::verify_crash` (Agent 29) satisfies the lane on the pin | **NOT RUN** | file not on the pin; not read, not edited |

## 9. Cross-lane notes

**Agent 29 (PR #59, head `16a0095597e82d124e0eb44505342269396c5737`).** The F10 child attestation is real on the pin and fails closed
for the shapes it models (CSHI-01, CSHI-05). Three precision points for the register, offered as observations, not as edits:
(1) only `scripts/audit_issue18_repro.py::_attest_child_tree` also requires child == `_REPO/arion/__init__.py`; the two test-file
assertions compare child vs **parent** `arion.__file__` only (CSHI-07);
(2) the foreign-first `PYTHONPATH` oracle does not trip it (CSHI-07);
(3) the `UNFIXED_GATES` xfail shape remains able to absorb harness breakage (CSHI-06).
I did not read or edit `tests/harness/*`.

**Agent 27 (PR #38, head `d635a517c8ec38233027859b257fa7b59c26a0f7`).** Phase-1 notes still stand and the gap is larger on the pin:
`CANDIDATE_SUITES` does not include `tests/test_f10_child_import_attestation.py`; `OPTIONAL_PORT_SUITES` does not include
`tests/harness/test_f10_child_attestation.py`; `CORE_REQUIRED` excluded 18 of the 19 spawning suites inventoried on `main`, and the pin
has 29 spawning files. Not re-read in this phase. Consequence from CSHI-01/02: a focused-suite run is only as tree-honest as the
attestation of the suites it selects.

## 10. Proposed uniquely owned probes — NOT added, awaiting approval

Unchanged from phase 1; none exists in the repository:

1. `tests/fresh06/test_child_tree_attestation_contract.py` — a contract every child-spawning helper can adopt: the child writes its
   `arion.__file__`, the parent compares it with the tree under test (not with its own import), and a mismatch or a missing attestation is
   a failure. Would cover the 76 unattested spawning tests.
2. `tests/fresh06/test_cli_watch_follow_requires_child_execution.py` — negative control for CSHI-03.
3. `tests/fresh06/test_lock_fairness_bounded_read.py` — negative control for CSHI-04 (child dies before its marker; the gate must fail
   within a bound).

The evidence-only scripts under `experiment-scripts/` are documentation of the method used here; they are not these probes and are not
collected by pytest.

## 11. Limitations and blockers

1. **Local pytest, not CI.** No GitHub Actions workflow exists on the pin (`check-runs` 0; status `pending`, 0 statuses). Everything here
   is local evidence until a real workflow runs on the same immutable SHA.
2. **Wrong-tree controls model one mechanism.** The finder is installed through `PYTHONPATH`; children that delete or replace `PYTHONPATH`
   are not reached (C3b), and an editable install realised as a `.pth` file in site-packages was not modelled. The all-process variant
   (I1, I2c) does move the parent as well.
3. **C2 excludes `tests/test_f10_child_import_attestation.py`** (it builds its own foreign-checkout control); it was run separately as C3.
4. **Raw logs are not committed.** `/tmp/f6c/` is ephemeral; `candidate-run-log-summaries.md` holds the commands, exit codes, counts,
   failure headers, log excerpts and sabotage diffs. Exit codes and wrapper elapsed times for D–H were transcribed from the wrapper's
   stdout in the session.
5. **Exit code of J1 was not captured** (the shell call was interrupted by the platform after 136 s while pytest continued); J2 repeats the
   run under the wrapper with exit 0 and identical counts.
6. **The full suite was not run under any wrong-tree control**, not run with random order or a parallel runner, and not run on any other
   interpreter or platform.
7. **Three skips on the pin** (provider env, symlinks, empty parameter set) are not passes.
8. **Not verified on the pin:** Agent 29's round-2 register and `tests/harness/*` (PR #59 only), Agent 27's manifest (PR #38), and the
   phase-1 SHI-06 corrections.
9. **Not a release judgement.** Release remains HOLD / NOT READY; Agent 28 decides. I make no claim that Arion is reliable, complete or
   ready.

## 12. Statement of no production change

No file under `arion/**` was modified. No shared fixture, `conftest.py`, shared gate module, other agent's file, `.github/**`, CI workflow,
ADR or branch-protection setting was modified. No test or probe was added under `tests/`. No merge, release, deploy, force-push, candidate
branch creation or permission grant was performed, and the pinned ref was not moved. The only files added by this phase are under
`docs/coordination/agent-reports/` and `docs/coordination/agent-evidence/fresh-agent-06/`. All sabotage existed only in disposable copies
under `/tmp/f6c/`.

## 13. Files inspected (read-only)

- Pin `5c505a41…` (export `/tmp/f6c/cand`): `tests/test_f10_child_import_attestation.py` (read in full),
  `tests/test_issue18_audit_regressions.py` (lines 60–112: `UNFIXED_GATES`, both parametrized gates, the `strict=True` xfail),
  `tests/test_f10_crash_recovery_verification.py` (lines 368–384 child template, 386–404 `_assert_child_tree`, 958–990 hard-exit child),
  `tests/test_mutation_crash_integrity.py` (lines 175–178 via the sabotage diff; rc assert at the failure site),
  `tests/test_cli_scheduler_watch.py` (lines 118–128), `tests/test_lock_fairness_subprocess.py` (lines 30–48, 74–92),
  `tests/test_reservation_observability.py` (line 155 via the D2 log), `tests/test_scheduler_restart.py` (lines 330–398 via logs and grep),
  `scripts/audit_issue18_repro.py` (lines 53–66 `_child_env`, 70–104 `_attest_child_tree`, 399–405 `_crash_child`),
  `scripts/_lock_demo_worker.py` (lines 191–195), `scripts/_scheduler_restart_worker.py` (docstring, mode list), `pyproject.toml`.
- Static scans over all of `tests/`, `scripts/`, `arion/` on the pin: `candidate-static-scan-commands.md`.
- This phase did **not** re-read Agent 29's or Agent 27's files; the cross-lane notes in §9 rest on the phase-1 reads at the SHAs named there.
