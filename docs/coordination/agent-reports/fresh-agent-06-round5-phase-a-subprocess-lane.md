# Fresh-06 — Round 5 Phase A: subprocess lane on the frozen pin — reproducer, environment matrix, cross-checks, acceptance criteria (Issue #78)

## 1. Identity, assignment and boundaries

| Field | Value |
|---|---|
| Fresh-Agent ID | **Fresh-06** (PR #65). A Fresh identity: **not** Agent 6; no production-write authority. |
| Round 5 assignment | Issue #78 §3: "Fresh-06/07: subprocess inventory, import attestation and hermetic environment matrix with Agents 27/29." Phase A (§4): confirm and specify on the frozen SHA; nobody changes the frozen SHA. |
| Phase status | **Phase A only.** Agent 6 reported BLOCKED at 2026-12-06T09:51:29Z (comment on PR #62): its session branch is not based on the frozen SHA, so no remediation branch exists. No new candidate SHA has been designated, Phase B has not started, and nothing here is a Phase C revalidation. |
| Returning owners | **Agent 29** (harness false-green audit; minimal test-only corrections), **Agent 27** (CI), **Agent 1** (integration, lineage, ownership decisions). **Fresh-07** shares the hermetic-environment lane. |
| Read this round (read-only) | Issue #78; Agent 6's blocker comment on PR #62; Agent 1's Round-5 canonical integration and ownership record (PR #63 at `87a985e3`); Agent 29's Round-5 report, its 43-line test-only patch and `tests/harness/test_pin_harness_integrity.py` (PR #59 at `bec39592`); Fresh-07's Round-3 and Round-5 reports, runner-environment contract and matrix (PR #75 at `7b0d0f15` and `7f71aa06`). PR #38 (Agent 27, head `d635a517`) was not re-read this round. |
| Overlap boundary | I wrote nothing outside `docs/coordination/agent-reports/` and `docs/coordination/agent-evidence/fresh-agent-06/`. No file under `tests/`, `arion/**`, `scripts/**`, `pyproject.toml`, `.github/**`; no shared fixture or gate; no ADR; no other agent's file. No probe was added under `tests/` — the three proposed in the phase-1 report still await approval. Agent 29's module and patch were run only on disposable exports under `/tmp`. |
| Publication | Report-only PR #65 (open, draft, unmerged; base `coordination/30-agent-work-orders-2026-12-05`). Issue comments are permission-blocked for this integration, so the registry entry is published in PR #65's conversation with the exact error. |
| Release state | **HOLD / NOT READY.** Agent 28 decides; this report is not a release judgement. |

## 2. Source SHAs, artifacts and environment

| Item | Value |
|---|---|
| **Frozen validation SHA** | `5c505a413de867d485a53ad8d66da5bd097cb9c2` (`candidate/reliability-2026-12-05`), tree `5410763bd0b46dab426bc28cceed0862cefd1d25`. |
| Live ref check (2026-12-06, before this round's commits) | `git ls-remote`: `main` `77dad38ed05e…`, candidate `5c505a413de8…`, coordination `a4e3fa4b8a6d…`, my branch `ad8de4a1ab2d…`. PR heads: #62 `5c505a41` (OPEN, draft) — the pin; #65 `ad8de4a1` (OPEN, draft); #75 `7f71aa06`; #59 `bec39592`; #63 `87a985e3`; #38 `d635a517`. After this round PR #65's head is `0126dc60…` plus the follow-up commit that adds this line; the frozen ref was not moved. |
| **Test SHA** | The pin. No Fresh-06 test module was overlaid; the only Fresh-06 artifacts are evidence scripts under `docs/`. |
| **Report SHA** | The commit that adds this report; recorded in `docs/coordination/agent-evidence/fresh-agent-06/README.md` and in the PR #65 registry comment. |
| Lineage recount (full clone) | `main..pin` = **61** (first-parent 6, merges 2, no-merges 59); `d03f4b02..pin` = **13** (first-parent 6); `e0905fd..pin` = **9** (first-parent 6); `main..d03f4b02` = 48; `main` is an ancestor; merge base = `main`; compare API `ahead_by 61, behind_by 0`; `arion/` files changed 31 / 20 / 0. Evidence: `round5-lineage-recount.txt`. Agent 1's Round-5 record §1.3 reaches the same 61 / 13 on a full clone and withdraws the larger figures of Fresh-01 and Fresh-10 as shallow-clone artifacts. |
| Environment | CPython 3.11.2, Linux x86_64; pytest 9.2.0, pluggy 1.7.0. Harness A (reproducer, lock shapes): pytest in `WORKDIR/pylib`, `arion` imported from the tree through the working directory, nothing installed. Harness B (matrix): one disposable virtualenv per run with real `pip install` modes. |
| CI | **None on the pin** — `check-runs` 0; combined status `pending` with 0 statuses; no `.github/` at the SHA. Local pytest is not GitHub Actions. |

## 3. Phase A status of the reported items (all on the frozen SHA)

| # | Statement | Status | Evidence |
|---|---|---|---|
| 1 | Issue #78 §2.6: 86 child-spawning tests were inventoried; only 10 attest the child import | **REPRODUCED** | Phase-2 census: 86 spawning tests in 29 files; 10 have a child that writes its imported `arion.__file__` (8 in `tests/test_f10_crash_recovery_verification.py`, 2 in `tests/test_f10_child_import_attestation.py`), plus the indirect gate `tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F10-crash-append]`; 76 have no child-side attestation. The recorder counted 356 child processes in one 29-file run (M1). |
| 2 | Issue #78 §2.6: wrong-tree sabotage leaves the other 76 green | **REPRODUCED, mechanism narrowed** | C2 (children-only finder): `10 failed, 368 passed, 1 skipped`; all 10 failures are F10-attested nodes (9 nodes of the 8 attesting functions in `test_f10_crash_recovery_verification.py`, plus the Issue #18 F10 gate). I1 (all-process finder, 19 legacy files): `2 failed, 133 passed`. M5b (real wheel of `main` plus an early import): `2 failed, 134 passed` with the parent on `main` and all 312 children on the pin. Real editable / wheel installs of another checkout do **not** shadow the tree when pytest runs inside the checkout (M2, M3, M4) — §5. |
| 3 | Issue #78 §2.6 / Agent 29 CH-02: the scheduler-watch gate passes when the child cannot start | **REPRODUCED** | D1: exit 0, `1 passed`, with the child dying at startup; the sibling control D2 on the same tree fails. The gate reads no exit code (`tests/test_cli_scheduler_watch.py:122–140`; `stderr=subprocess.DEVNULL` at line 125). |
| 4 | Issue #78 §2.6 / CSHI-04: an unbounded lock-fairness read can hang. Agent 29 CH-03: a dead child fails fast and the hazard is narrower | **BOTH REPRODUCED — different loops** | H1 (reproducer): exit 124 at 30 s, no pytest result. Shapes on the pin (`round5-lock-fairness-read-shapes.md`): **S1** child dies *before* its marker → still running at 20 s, busy loop at `test_lock_fairness_subprocess.py:78`; **S2** child dies *after* its marker → exit 1 in 0.93 s, `1 failed in 0.54s`, `AssertionError: worker did not emit JSON` at line 49; **S3** live silent child before the marker → blocked in `readline()` at line 78; **S4** live silent child after the marker → blocked in `readline()` at line 41 inside `_read_json`. `_read_json`'s 90 s deadline is tested only between reads. |
| 5 | Fresh-07 F07-3.2: the F10 "cannot import" control is environment-dependent | **REPRODUCED and extended** | M1 (editable install of the pin): `1 failed, 384 passed, 1 skipped`; the failing node is `tests/test_f10_child_import_attestation.py::test_f10_standalone_script_that_cannot_import_fails_loudly`, assertion at line 89. M0 (nothing installed): passes. With a **foreign** tree installed the control passes **vacuously** (M2, M3, M4): its script imports the other tree and dies before printing a verdict. Fresh-07's full-suite rows agree (clean `2,794 passed, 3 skipped`, exit 0; editable `2,793 passed, 1 failed, 3 skipped`, exit 1). |
| 6 | Fresh-07 F07-3.4 / C6: wheel install plus pytest started outside the checkout leaves the parent on site-packages and the child on the checkout | **NOT REPRODUCED under a plain invocation; reproduced with an early import** | M5 (plain): `136 passed`; the parent imported the pin — `tests/conftest.py:15` inserts the checkout before the first `arion` import — and so did all 312 children. M5b (a `-p` plugin that imports `arion` at plugin-import time, the shape of Fresh-07's parent-attestation plugin): parent on the wheel, children on the pin, the F10 node fails closed. I did not run Fresh-07's script. |
| 7 | Cross-cutting / Agent 29 CH-01: the symlink-containment gate false-skips because its target already exists | **REPRODUCED (mechanism identified)** | `tests/test_capabilities.py::test_escape_via_symlink_blocked` → skipped, exit 0, reason "symlinks not supported on this platform". The `sandbox` fixture already creates `repo/escape.txt` (`tests/conftest.py:68`), so the test's own `link.symlink_to(outside)` (line 51) raises `FileExistsError` and reaches `pytest.skip` at line 53. Fresh-07's four controls show the containment property itself holds and that this platform supports symlinks. Correction: Agent 29 (patch); finding: Agent 19 / F19-10. |
| 8 | Agent 29 round 5: the pin's skip accounting is "2 skipped" | **CONTRADICTED for this SHA** | On the pin the full suite reports **3** skips: `tests/smoke/test_live_provider.py::test_live_provider_full_path` (environment-gated), `tests/test_capabilities.py::test_escape_via_symlink_blocked` (false skip), `tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant[NOTSET]` (empty parameter set). Sources: my J1/J2 (`2,794 passed, 3 skipped`) and Fresh-07's A0/A (`2,797 collected`). A manifest for this SHA must list three skip node IDs. |
| 9 | Agent 29 RC-6 / my CSHI-06: the strict-xfail decorator over `UNFIXED_GATES` absorbs harness breakage | **REPRODUCED** | G1 (desired gate, broken dependency): exit 0, `1 xfailed`. G2 (fixed gate, same break): exit 1, `1 failed, 11 passed`. Dormant on the pin because `UNFIXED_GATES` is empty (`tests/test_issue18_audit_regressions.py:75`, decorator at line 87). |
| 10 | Agent 29 RC-7: the F10 child-import attestation is sound on the pin | **CONSISTENT within two limits** | M5b: with the parent on a foreign wheel and the child on the pin, the F10 node fails closed and names `parent_tree`, `child_tree` and `harness_tree`. Limits: it covers the F10 gates only (row 2), and the F10 control's own validity is environment-dependent (row 5). |
| 11 | Agent 29's CSHI-07 correction: a bare `PYTHONPATH` does not trip the pin's F10 gate | **REPRODUCED** | A1 (foreign first) and A2 (foreign last): exit 0, `1 passed` each; A3 (console-script form, phase 2) also passed. |
| 12 | Fresh-07 lineage note: the 13- and 9-commit counts "do not reproduce"; 159 by `rev-list`; 38 first-parent | **CONTRADICTED as a lineage defect; explained as a shallow-clone artefact** | The full-clone recount reproduces 61 / 13 / 9 and first-parent 6 (`round5-lineage-recount.txt`). Agent 1's Round-5 record §1.3 says the same and withdraws the larger figures. Lineage stays in Agent 1's lane. |
| 13 | Issue #78 §2.9: Fresh-01's unresolved flake | **INCONCLUSIVE in this lane** | Not seen: two full-suite runs on the pin (J1, J2) and every reproducer and matrix run were deterministic. Not attempted: a repeated full-suite campaign to provoke a flake. Fresh-07 reports the same position. |
| 14 | Agent 29's round-5 gates `tests/harness/test_pin_harness_integrity.py` (PR #59, not on the pin) | **REPRODUCED as published; two of the eight gates do not detect their defect** | Run unmodified on a disposable export of the pin: `3 failed, 5 passed`, exit 1 — the failures are the CH-01, RC-6 and false-skip gates, exactly as Agent 29 reports; with Agent 29's patch applied, `8 passed`. The CH-02 gate passes on the defective pin because its detector matches the token `running` in `st.list_work(status="running")`; the CH-03 gate passes because the words `deadline` and `timeout` occur in the file. Both defects are real (rows 3 and 4), so those two gates are true on the defective and on the corrected shape alike. Evidence: `round5-agent29-gate-crosscheck.md`. |
| 15 | Agent 1 §6.3: shared test and gate paths need Agent 1's written decision before any edit | **RECORDED — no edit made** | Agent 29's 43-line test-only patch applies cleanly to a pristine pin export; there `tests/test_capabilities.py` goes from `9 passed, 1 skipped` to `10 passed`, and `tests/test_issue18_audit_regressions.py` stays `23 passed, 1 skipped`. I evaluated nothing beyond those runs; the decision is Agent 1's. |

## 4. R5-1 — One-command reproducer for the phase-2 cases

`experiment-scripts/reproduce.sh [REPO] [SHA] [WORKDIR]` exports the SHA and `main` with `git archive`, builds the five sabotaged
copies with count-asserted patches, installs pytest into `WORKDIR/pylib`, derives the file lists from the `ast` scan (no hard-coded
lists), runs 20 cases and writes one log per case plus `WORKDIR/summary.tsv`. It never writes to the repository. It is not a test
module and not one of the proposed probes.

**Reproducibility result:** every phase-2 number reproduces on a fresh workspace. Full table:
`round5-reproducer-summary.tsv`; C2's ten failing node IDs: `round5-reproducer-c2-failures.tsv`.

| Case | Exit | Seconds | pytest final line |
|---|---:|---:|---|
| C1 baseline, 29 spawning files + Issue #18 gate | 0 | 86.11 | 385 passed, 1 skipped |
| C2 children-only wrong tree | 1 | 85.38 | 10 failed, 368 passed, 1 skipped |
| P1 probe, finder on | 0 | 0.42 | 1 passed (parent = pin, 4 child shapes = foreign copy) |
| P2 probe, control | 0 | 0.41 | 1 passed (parent and children = pin) |
| D0 / D1 / D2 CLI-watch pristine / dead child / sibling | 0 / 0 / 1 | 2.32 / 2.52 / 0.57 | 1 passed / **1 passed** / 1 failed |
| E0 / E1 F10 pristine / child setup failure | 0 / 1 | 0.61 / 0.69 | 1 passed / 1 failed |
| F0 / F1 mutation-crash pristine / child setup failure | 0 / 1 | 0.59 / 0.73 | 1 passed / 1 failed |
| G1 / G2 RC-1 shape, desired gate / fixed gate | 0 / 1 | 0.69 / 1.53 | **1 xfailed** / 1 failed, 11 passed |
| H0 / H1 lock-fairness pristine / dead worker | 0 / **124** | 3.53 / 30.01 | 1 passed / no pytest result |
| A1 / A2 PYTHONPATH oracle, foreign first / last | 0 / 0 | 0.59 / 0.62 | 1 passed / 1 passed |
| I1 whole-run wrong tree, 19 legacy files | 1 | 56.89 | 2 failed, 133 passed |
| I2c whole-run wrong tree, 10 candidate-only files | 1 | 50.92 | 131 failed, 58 passed, 2 errors |
| P3 probe, all-process finder | 0 | 0.18 | 1 passed (parent = `main`) |

**Honest note on the first invocation.** The first run of the script passed two environment assignments as one argument, so the five
wrong-tree cases (C2, P1, I1, I2c, P3) started without `PYTHONPATH` and exited in 0.03 s with `No module named pytest`. The bug was
fixed in the committed script (separate array elements) and those five cases were re-run; the table above is the fixed script's
output. The five invalid rows are not in the committed TSV.

A second script, `experiment-scripts/lock_read_shapes.sh`, reproduces the four lock-fairness shapes of §3 row 4 on a fresh export.

## 5. R5-2 — Environment matrix for the subprocess lane

**Design.** One disposable virtualenv. Install modes: nothing; `pip install -e` of the pin; `pip install -e` of a `main` export
(default and `--config-settings editable_mode=strict`); `pip install` (wheel) of the `main` export. Working directory: inside the
checkout or outside it. A measurement hook (`import_recorder.py`, installed through a one-line `.pth`) records what **every** process
resolved `arion` to, without changing resolution; a probe prints what each child shape resolves to. Full record:
`round5-environment-matrix.md`.

| Case | Install | cwd | Exit | pytest final line | Parent | Children (process counts) |
|---|---|---|---:|---|---|---|
| M0 | none | tree | 0 | 8 passed (7 tests of the attestation file + the F10 node) | tree | tree 4, tmp-foreign 2, import-failed 1 |
| M1 | editable, pin | tree | 1 | **1 failed, 384 passed, 1 skipped** (29 files + Issue #18) | tree | tree 354, tmp-foreign 2 |
| M2 | editable, `main` | tree | 0 | 385 passed, 1 skipped | tree | tree 353, **foreign-main 1**, tmp-foreign 2 |
| M3 | editable, `main`, strict | tree | 0 | 8 passed | tree | tree 5, **foreign-main 1**, tmp-foreign 2 |
| M4 | wheel, `main` | tree | 0 | 8 passed | tree | tree 5, **venv-site-packages 1**, tmp-foreign 2 |
| M5 | wheel, `main` | outside | 0 | 136 passed (F10 node + 19 legacy files) | tree | tree 312 |
| M5b | wheel, `main` + early-import plugin | outside | 1 | **2 failed, 134 passed** | **venv-site-packages** | tree 312 |
| M6 | none + children-only finder | tree | 0 | 17 passed | tree | foreign-copy 11 (recorder validation) |

`tmp-foreign` = the F10 attestation suite's own foreign-checkout control, which copies `arion` into a pytest `tmp_path` on purpose.

**R5-2a — Real installs of another checkout do not shadow the tree under test when pytest runs inside the checkout.** In M2, M3 and
M4 every pinning child and the parent resolved `arion` to the pin: the four child shapes the probe models on the pin's spawn patterns
(`sys.path.insert(0, tree)`, worker-script pattern, `-m` with `cwd=tree`, F10 `PYTHONPATH=tree`) all sit ahead of anything pip
installs, and `tests/conftest.py:15` inserts the checkout before the parent's first `arion` import. The only process that picked up
the foreign package in each of those runs is the one child that is *designed* not to pin the tree — the standalone script of
`test_f10_standalone_script_that_cannot_import_fails_loudly`.

**R5-2b — The wrong-tree failure mode needs a finder ahead of `PathFinder`, a child that does not pin the tree, or an early import.**
The phase-2 controls model the first (C2, I1). M5b is a real-install instance of the third: a `-p` plugin that imports `arion` at
plugin-import time — the shape of Fresh-07's parent-attestation plugin — makes the parent import the `main` wheel while all 312
children import the pin. Result: **134 of 136 tests pass**. The F10 node fails closed
(`parent_tree = …/site-packages/arion/__init__.py`, `child_tree = harness_tree = …/cand/arion/__init__.py`). The only other failure is
`tests/test_scheduler_restart.py::test_subprocess_crash_inside_a_mutation_is_fenced_and_never_replayed`, which is one of the two
legacy nodes that fail in I1 when the legacy file runs against `main`'s tree (`:378`, `:398`) — the `main`-versus-candidate
behavioural difference, not tree detection.

**R5-2c — Fresh-07's F07-3.2 reproduced, and the control is weaker than "environment-dependent".** M1: with the pin installed
editable, `test_f10_standalone_script_that_cannot_import_fails_loudly` fails at line 89 (`assert "reproduced" not in out.stdout`;
the script printed `"reproduced": false`), and the 29-file lane is `1 failed, 384 passed, 1 skipped`. M0: nothing installed → passes
(the recorder shows the script's import failing). M2 / M3 / M4: a **foreign** tree installed → the control passes again, but
vacuously: its script imports the other tree and dies before printing a verdict. So the control's result is a function of *which*
tree is installed, not of the candidate. This also bounds my phase-2 full-suite number: J2 (`2794 passed, 3 skipped`) is valid for
the uninstalled, working-directory-import mode only.

**R5-2d — Fresh-07's C6 does not occur in a plain invocation.** M5: pytest started outside the checkout with a `main` wheel
installed → 136 passed; the parent imported the pin (the conftest insert precedes the first `arion` import) and so did all 312
children. The split appears only when something imports `arion` before `tests/conftest.py` runs (M5b). Fresh-07's matrix loads a
`-p` plugin whose module-level code imports `arion` (`run_environment_matrix.py`, `PROBE_PLUGIN`), and in my matrix that plugin is
exactly what produces the split. I did not run their script, so this is the mechanism their reading is consistent with, not a
re-measurement of C6. The gate's refusal in that state is the correct fail-closed behaviour.

**R5-2e — Recorder validation (M6).** With the children-only finder active, the recorder shows the parent on the pin and all 11
children on the foreign copy, so the hook observes finders that are inserted ahead of it — the property an earlier design lacked.

## 6. Acceptance criteria for the subprocess lane (to be checked at the new frozen SHA in Phase C)

These are validator criteria. They do not prescribe edits to shared gates: Agent 1's written ownership decision is required
(Agent 1's Round-5 record §6.3), Agent 29 proposes the test-only corrections, Agent 6 is the sole production writer. Where a
criterion overlaps Fresh-07's proposed runner-environment contract (RC-1…RC-6), the RC id is given; those ids are Fresh-07's
proposals and become binding only if Agent 1 records ownership and Agent 27 adopts them.

| ID | Criterion | How it is checked |
|---|---|---|
| R5-SUB-1 | **A child whose `arion` can change the gate's verdict attests the tree under test.** The comparison is against the tree under test (derived from the test file's location or passed explicitly), not only against the parent's `arion.__file__`. Scope is ranked, not uniform — Agent 29's round-5 recommendation, which I support: mandatory for the F10 gates, for every gate whose child performs a mutation or writes durable state, and for every gate whose verdict depends on the child's `arion` behaviour; the remainder are covered by R5-SUB-7. I did not classify the 76 unattested tests by that ranking. | Children-only wrong-tree control: every in-scope spawning test fails; the recorder shows every child on the foreign tree. Today only `scripts/audit_issue18_repro.py::_attest_child_tree` (lines 70–106) also compares with the harness tree; the two test-file assertions (`test_f10_child_import_attestation.py:47`, `test_f10_crash_recovery_verification.py:394`) compare with the parent only. |
| R5-SUB-2 | **Setup/import failure is a failure, with the cause.** A child that cannot attest fails the gate with a message naming the import/setup failure. | One sabotage control per spawning helper (E1, F1 and equivalents). |
| R5-SUB-3 | **The child must reach its marker, within a bound.** A gate must not pass, skip or xfail when the child never reached its crash/effect marker; every read of a child's stdout is bounded as a whole (the bound covers the blocking read, and end-of-file ends the loop). | D1 must fail. The four lock shapes must all end in a failure within the bound: S1 (dead before marker), S2 (dead after marker), S3 and S4 (live silent child). |
| R5-SUB-4 | **Controls force their preconditions and are environment-invariant.** A control that depends on "the child cannot import the package" must force that condition and assert the specific failure surface, and must return the same exit code and the same failed-node set in every declared install mode (RC-4). A strict-xfail gate must not absorb harness breakage. | The attestation control gives the same result with nothing installed, with the tree installed and with a foreign tree installed; the RC-1 shape fails, it does not xfail. |
| R5-SUB-5 | **No false skips in this lane.** A skip whose reason is false is removed (fresh target name plus a positive control) or classified as a failure in release mode (RC-5). | The full-suite run reports no skip with a false reason; the containment property is re-verified by a positive control. |
| R5-SUB-6 | **Release accounting.** Skipped, xfailed, uncollected, setup-failed and wrong-tree nodes are not passes; an empty parameter set must not be reported as a pass or a silent skip in release mode; an uncollected node ID fails the run; allowlists and manifests use the node IDs the designated SHA actually collects (RC-3, RC-5). | Counts per node ID with skip/xfail reasons; the three pin skip node IDs of §3 row 8 are the worked example. |
| R5-SUB-7 | **Declared environment, no pooling.** Each run declares interpreter, install mode, `PYTHONPATH`, working directory and the tree hash; results from different modes are never pooled; the lane's baseline holds in the declared CI mode (RC-1, RC-6). | The matrix of §5 re-run at the new SHA; the declared mode is one of "editable install of the tree" or "`PYTHONPATH=<checkout>` with pytest started inside the checkout". |

## 7. Limitations and what was not done

1. **Phase A only.** No remediation exists (Agent 6 is blocked), so nothing here validates a fix, and no Phase C rerun was possible.
2. **Local pytest, not CI.** No GitHub Actions run exists on the pin.
3. **The matrix covers the 29 spawning files, the F10 node and the attestation file** — not the full suite in each mode. The full
   suite was run once per phase-2 mode (uninstalled: J1, J2) and by Fresh-07 in both modes; I did not repeat the full suite in the
   venv modes.
4. **The recorder observes `__import__` and `importlib.import_module`.** An import performed by other means (manual `find_spec` plus
   `module_from_spec`) would not be recorded; none was seen.
5. **M5b's early-import plugin is my own mechanism control**, modelled on Fresh-07's parent-attestation plugin; I did not run their
   script (see R5-2d).
6. **The lock shapes change only the `wait-write` child** of `scripts/_lock_demo_worker.py`; the second test in the file
   (`test_restart_preserves_queue_position`) was not run in the shapes.
7. **Agent 29's module and patch** were run only on exports of the pin and of the pin plus that patch, for the eight gates and the
   two files the patch touches. This is a measurement of the published artifacts, not a judgement on the patch's design, and not a
   substitute for Agent 29's own verification.
8. **The symlink false-skip was confirmed, not fixed** (Agent 29's correction; Agent 19's finding).
9. **Lineage was recounted as a cross-check only**; Agent 1 owns the canonical lineage record.
10. **Fresh-01's flake was not pursued** (§3 row 13).
11. **Raw logs are not committed.** `/tmp` is ephemeral; the committed files condense them.

## 8. Statement of no production change

No file under `arion/**`, `tests/**`, `scripts/**`, `pyproject.toml` or `.github/**` was modified; no shared fixture, `conftest.py`,
gate module, ADR, branch-protection setting or other agent's file was touched; no probe was added under `tests/`; the pinned ref was
not moved; no merge, force-push, deployment, release or permission grant was performed. All sabotage, all installs and every run of
another agent's artifact existed only in disposable directories under `/tmp`. The files added by this round are under
`docs/coordination/agent-reports/` and `docs/coordination/agent-evidence/fresh-agent-06/`.

## 9. Files inspected and evidence index

Read on the pin (read-only), with the lines this round relies on: `tests/conftest.py` (whole file; 15, 55–71),
`tests/test_capabilities.py` (46–56), `tests/test_f10_child_import_attestation.py` (whole file, 167 lines),
`tests/test_issue18_audit_regressions.py` (whole file, 119 lines), `tests/test_f10_crash_recovery_verification.py` (368–404, phase 2),
`tests/test_cli_scheduler_watch.py` (104–140), `tests/test_lock_fairness_subprocess.py` (whole file, 173 lines),
`tests/test_lock_waiting_subprocess.py` (38–50, 70–94), `tests/test_multi_process_scheduler.py` (232–242, 292–302),
`tests/test_telemetry_restart.py` (48–60), `scripts/audit_issue18_repro.py` (53–66, 70–106, 401–413),
`scripts/_lock_demo_worker.py` (1–60, 185–262), `pyproject.toml`.
Read on other branches (read-only): the files listed in §1 under "Read this round".

Evidence added by this round (`docs/coordination/agent-evidence/fresh-agent-06/`):

| File | Content |
|---|---|
| `round5-reproducer-summary.tsv` | The 20 reproduced cases: run, label, tree, exit, elapsed, pytest final line |
| `round5-reproducer-c2-failures.tsv` | The 10 node IDs that fail under the children-only wrong-tree control, with messages |
| `round5-environment-matrix.md` | Matrix table, install evidence, probe output, every non-tree import record, recorder validation |
| `round5-lock-fairness-read-shapes.md` | The four bounded-read shapes (S1–S4) with stacks, CPU, and the census of blocking reads |
| `round5-agent29-gate-crosscheck.md` | Agent 29's eight gates on the pin and on the pin plus Agent 29's patch; the two non-detecting gates |
| `round5-lineage-recount.txt` | Full-clone lineage commands and results, with the shallow-clone caveat |
| `experiment-scripts/reproduce.sh` | One-command reproducer for the phase-2 cases |
| `experiment-scripts/env_matrix.sh` | Environment matrix driver (venv, install modes, recorder, probe) |
| `experiment-scripts/lock_read_shapes.sh` | The four lock-fairness shapes on a fresh export |
| `experiment-scripts/import_recorder.py` | Measurement hook: records what each process resolved `arion` to; never changes resolution |
| `experiment-scripts/probe_report.py` | Prints what each child shape resolves `arion` to |
| `experiment-scripts/condense_env_matrix.py` | Condenses a matrix run into `round5-environment-matrix.md` |

## 10. Publication record (Issue #78 §5)

| Field | Value |
|---|---|
| Source SHA | `5c505a413de867d485a53ad8d66da5bd097cb9c2`, tree `5410763bd0b46dab426bc28cceed0862cefd1d25` |
| Report SHA | the commit that adds this report; see the evidence README and the PR #65 registry comment |
| Files inspected | §9 |
| Commands | `reproduce.sh /home/user/Arion 5c505a41… /tmp/f6r5/repro`, then `FRESH06_ONLY='C2 P1 I1 I2c P3' reproduce.sh …` for the five wrong-tree cases after the fix; `env_matrix.sh /home/user/Arion 5c505a41… /tmp/f6r5/envm3`; `python3 condense_env_matrix.py /tmp/f6r5/envm3 <OUT.md> /home/user/Arion 5c505a41… 77dad38…`; `lock_read_shapes.sh /home/user/Arion 5c505a41… /tmp/f6r5/lock2 /tmp/f6r5/repro/pylib`; `python3 -m pytest -p no:cacheprovider -rs tests/test_capabilities.py` (pristine and patched exports); the Agent 29 gate commands in `round5-agent29-gate-crosscheck.md` |
| Environment / runtime | CPython 3.11.2, Linux x86_64, pytest 9.2.0, pluggy 1.7.0; Harness A and Harness B as declared in §2 |
| Exit codes and counts | C1 `0 / 385 passed, 1 skipped`; C2 `1 / 10 failed, 368 passed, 1 skipped`; I1 `1 / 2 failed, 133 passed`; I2c `1 / 131 failed, 58 passed, 2 errors`; M0, M3, M4 `0 / 8 passed`; M1 `1 / 1 failed, 384 passed, 1 skipped`; M2 `0 / 385 passed, 1 skipped`; M5 `0 / 136 passed`; M5b `1 / 2 failed, 134 passed`; M6 `0 / 17 passed`; S1, S3, S4 `124 / no result at the 20 s bound`; S2 `1 / 1 failed`; J2 `0 / 2,794 passed, 3 skipped` (phase 2, uninstalled mode) |
| Exact node IDs | C2's ten: `round5-reproducer-c2-failures.tsv`. M1: `tests/test_f10_child_import_attestation.py::test_f10_standalone_script_that_cannot_import_fails_loudly`. M5b: `tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F10-crash-append]`, `tests/test_scheduler_restart.py::test_subprocess_crash_inside_a_mutation_is_fenced_and_never_replayed`. S2: `tests/test_lock_fairness_subprocess.py::test_three_subprocesses_fifo_order`. Skips on the pin: §3 row 8 |
| Positive / negative controls | P2 vs P1 and P3; D0 vs D1 and D2; E0 vs E1; F0 vs F1; G2 vs G1; H0 vs H1 and S2 vs S1, S3, S4; A2 vs A1; M0 vs M1; M6 (recorder sees the children-only finder); Agent 29's module on the pin vs on the pin plus patch |
| Verdicts | §3, one status word per row |
| Permission errors | `gh issue comment` is refused for this integration with `Message: Resource not accessible by integration, Locations: [{Line:1 Column:49}]`, exit 1; the registry entry is therefore posted with `gh pr comment 65` |
