# Agent 2 — Issue #79 Phase B: release-requirement reconciliation and corrected gate inventory on working SHA `81c013c`

## §0 Identity, scope and provenance

- **Assignment (Issue #79 §2 P1, verbatim):** "Reconcile every release requirement to exact current node IDs and source files. Correct the 87-gate inventory, missing/stale nodes, absent `test_ci_reproducibility_contract.py`, 3 current skip IDs, and xfail/empty-param handling. Agent 27 must publish the secure workflow proposal and the exact maintainer permission/action required; no one may call local runs CI. After a new SHA is frozen, run Actions on that exact SHA only."
- **Role boundary.** Agent 2 is report and evidence only. This report edits no production file, no shared test, no gate list, no manifest and no CI file; it moves no ref, merges nothing and opens no release. The proposed manifest in the evidence is a proposal for Agent 27, never applied to `docs/ci/**`.
- **Tested source SHA:** `81c013cc6d18ae88edec17097fba107dc55cf2d2` (PR #62 head; a working SHA, **not** a frozen candidate). Commit tree `7dc780ff…`, `arion/` `c8a503ce…`, `tests/` `c30187e6…`.
- **Frozen baseline (unmoved):** `candidate/reliability-2026-12-05` = `5c505a413de867d485a53ad8d66da5bd097cb9c2`, tree `5410763b…`. `main` = `77dad38ed05e4992a471f86c205a626e96ab81a0` (unmoved).
- **Parent / merge-base evidence (measured here):** `81c013c` ← `958511d37117dbfac5761b2165d9e03073e31ac6` ← `5c505a4`; `git merge-base 5c505a4 81c013c` = `5c505a4`; 2 commits on top of the baseline. Changed paths against the baseline: `M arion/capabilities/registry.py`, `M arion/orchestration/engine.py`, `M docs/coordination/agent-reports/agent-06-reliability-candidate.md`, `A tests/test_round5_retry_declaration_gates.py`, `A docs/coordination/agent-reports/agent-06-round5-retry-declaration-remediation-2026-12-06.md`, ten `A docs/coordination/agent-evidence/agent-06/round5_*` files. Nothing else.
- **Report branch:** `arena/01f52669-arion` (session-fixed, branched from `8e490eff…` on `main`). Report SHA = the commit that adds this file; the evidence commit and the PR comment are recorded in `docs/coordination/agent-evidence/agent-02/agent02-issue79-publication.txt`.
- **Clone status:** full clone, `git rev-parse --is-shallow-repository` = `false`, 63 remote refs. No count in this report comes from a shallow clone.
- **Files inspected and read:** Issue #79; PR #62, #63, #38, #73 comments; Agent 27's `docs/ci/gate-manifest.json`, `docs/ci/ci.yml`, `scripts/ci_check_junit_gates.py`, `scripts/ci_run_focused_suites.py`, `scripts/ci_verify_subprocess_gates.py`, `tests/test_ci_reproducibility_contract.py` and report at `fa2a55695f14c81baceea2d2fbab5da9c5d20b34`; Agent 29's five `tests/harness/*` files at `bec39592bda67c0ffe0ccdee8216439d09c2ddc0`; the nine gate files of the working SHA; `arion/capabilities/registry.py` and `arion/orchestration/engine.py` at `958511d`; Agent 21's round-5 suite and its own baseline log at `b88cf4f3d988e2bef8b5bab664a679e44ed03b0f`; Fresh-06's children-only finder at `b599802e4cf564964b0bb7c6adc8efd226307be8`.
- **Environment:** CPython 3.11.2, pytest 9.2.0, Linux x86_64, 2 CPUs; the session venv has no `arion` installed, so mode A imports the tree from its own directory.
- **Self-check:** Fresh-02's read-only `check_evidence_provenance.py` (Issue #78 §3/§5) was run on this report with the mode A JUnit and Agent 27's manifest: 14 of 14 checks PASS, exit code 0 (counts declared in §0.1 equal the JUnit's per-case counts).
- **Permission record:** issue comments are denied for this token (`gh issue comment` exit 1, `Resource not accessible by integration`), so this report is published as PR comments only.

### §0.1 Primary measurement (the counts this report leads with)

Mode A on `81c013c` (no install, cwd = the tree, shipped `addopts`): 2814 nodes collected; **2811 passed, 0 failed, 3 skipped, 0 errors, 0 xfailed**; 258.94 s; exit code 0; finished 2026-12-07T08:19:12Z; `git status --short` on the tree = 0 entries afterwards. This is a local run, **not** GitHub Actions. Evidence: `agent02-issue79-full-r6-modeA.log`, `agent02-issue79-junit-r6-modeA.xml`.

```bash
# mode A
bash /tmp/f79/run_full.sh /tmp/wt-r6 r6-modeA /home/user/Arion/.venv/bin/python
#   -> cd /tmp/wt-r6 && python -m pytest -p no:cacheprovider --junitxml=/tmp/f79/junit-r6-modeA.xml
# modes B and C
bash /tmp/f79/run_modes_bc.sh
# forced foreign children (81c013c and, as control, the frozen baseline)
bash /tmp/f79/run_stress_finder.sh ; bash /tmp/f79/run_pin_finder.sh
# owner lanes against the working SHA (P0 and P1 batches; worktree verified clean after every lane)
python docs/coordination/agent-evidence/agent-02/agent02_issue79_foreign_gates.py /tmp/wt-r6 <out.txt> --only <LABELS>
# reconciliation and corrected inventory (writes only into Agent 2's evidence namespace)
python docs/coordination/agent-evidence/agent-02/agent02_issue79_reconcile.py \
  /tmp/wt-r6 <junit-r6-modeA.xml> <gate-manifest.json> A-no-install-cwd-tree <out-prefix> <manifest-sha>
```

## §1 What changed since the Issue #78 Phase-A report

| Input | State at Phase A (Issue #78) | State now (Issue #79) |
|---|---|---|
| Agent 27 manifest | 59 rows at `d635a51…`; 40 named, 47 unnamed gate nodes on the baseline | **214 rows at `fa2a556…`** (`73970f0b…` sha256, equal to Agent 27's published hash): 195 ordinary nodes of seven gate files, 16 absent, 3 pending |
| Candidate under test | frozen `5c505a4` | working SHA `81c013c` = `5c505a4` + `958511d` (retry-declaration patch, 2 production files) + report commit |
| Gate files | four legacy (87 nodes) + four candidate (116 nodes) | the same eight files, **plus** `tests/test_round5_retry_declaration_gates.py` (17 nodes) |
| `tests/test_ci_reproducibility_contract.py` | absent; rows marked `present_on_pr38` | still absent; Agent 27 corrected the rows to `absent_on_frozen_baseline` after Fresh-01's objection |
| Checker | skip policy fields not read | still not read: `sole_release_allowed_skip` is duplicated as a constant, `forbidden_release_patterns` is never read (§7) |

Agent 27's report also states the exact maintainer action (§6). Fresh-01 published an independent reconciliation (PR #73) that agrees with the 87 / 116 / 196 arithmetic and with the two corrections it proposed. This report is the first row-by-row reconciliation of the **214-row** manifest against the **working SHA**, and the first measurement of what the proposed CI lane does on that SHA.

## §2 Full-suite measurements on `81c013c` (local, never CI)

| Mode | What the parent imports | What a child imports | Collected | Result | Exit | Status |
|---|---|---|---:|---|---:|---|
| A | `/tmp/wt-r6/arion` | nothing (`ModuleNotFoundError`) | 2814 | 2811 passed, 3 skipped | 0 | PASS (local) |
| B | editable install of the `81c013c` export | the same editable install | 2814 | 2810 passed, **1 failed**, 3 skipped | 1 | **FAIL** |
| C | `/tmp/wt-r6/arion` | editable install of `main` `77dad38` | 2814 | 2811 passed, 3 skipped | 0 | PASS (local) |
| forced foreign children | `/tmp/wt-r6/arion` | `main` `77dad38` in **every** child | 2814 | 2794 passed, **17 failed**, 3 skipped | 1 | **FAIL** |
| control: forced foreign children on `5c505a4` | `/tmp/wt-pin/arion` | `main` `77dad38` in every child | 2797 | 2778 passed, **16 failed**, 3 skipped | 1 | FAIL (baseline) |

Node sets are identical across modes A, B and C (2814 nodes each); the per-node differences are in `agent02-issue79-mode-diff.txt`.

- **B-1 (mode B, one node):** `tests/test_f10_child_import_attestation.py::test_f10_standalone_script_that_cannot_import_fails_loudly` fails with `assert 'reproduced' not in '{"after_cra… "failed"}\n'`. Under an editable install the child **can** import `arion`, so the negative control's premise ("a standalone script that cannot import") is void and the node fails. The proposed CI workflow installs editable (`python -m pip install --editable . --no-deps --no-build-isolation`), so this node would fail in the lane's full-suite step at this SHA. This is exactly the control Issue #79 §3 allows Agent 29 to repair "without weakening F10".
- **B-2 (mode C):** a foreign editable install that only the children see changes nothing in the parent's results (2811 / 3). It is not a substitute for the forced-foreign-children mode, because most gates in `tests/test_f10_crash_recovery_verification.py` set the child's `PYTHONPATH` or cwd themselves.
- **B-3 (forced foreign children):** the finder is Fresh-06's `sitecustomize_children_only.py`, copied unmodified and delivered by a `.pth` import line (a `sitecustomize.py` copy is shadowed by this image's stdlib `sitecustomize`; a `PYTHONPATH` delivery is not loaded by children that delete `PYTHONPATH`). On `81c013c` 17 nodes fail; on the baseline, with the same finder, delivery and foreign tree, 16 fail. **The 16 are the same nodes**; the only extra failure on `81c013c` is the new `tests/test_round5_retry_declaration_gates.py::test_hard_crash_after_undeclared_mutation_is_fenced_not_replayed`, which correctly refuses a child that imported another tree. No regression of `958511d` is visible in this mode.
- **B-4 (what Fresh-06's C2 under-counted):** with `PYTHONPATH` delivery the baseline showed 10 failures; with `.pth` delivery the same baseline shows 16. The six additional baseline failures are three nodes of `tests/test_f10_child_import_attestation.py` (the attestation file does fail loudly once the finder is actually loaded), two `tests/test_git_meta_robustness.py` FIFO nodes (`subprocess.TimeoutExpired`), and `tests/test_scheduler_restart.py::test_subprocess_crash_before_the_attempt_reclaims_and_reruns_exactly_once` (`blocked` instead of `completed`).
- **B-5 (a reviewed gate that does not attest its child):** `test_scheduler_restart.py` is in Agent 29's `reviewed` set, and that node spawns a real worker subprocess; its child does not attest which `arion` tree it imported, and the node's outcome changes with it. "Registered" therefore does not imply "attests the intended code". The same is true of the two `test_git_meta_robustness.py` nodes, whose children time out under a foreign import (mechanism not established: INCONCLUSIVE).

## §3 Corrected gate inventory on `81c013c`

The nine gate files of the working SHA contain **220 nodes** (219 pass, 1 skip). Every node is listed with file, function, parameter, outcome, manifest gate, registry gate, role, basis, requirement text, control relation and a proposed gate ID in `agent02-issue79-reconcile-r6-modeA-gate-inventory.csv`.

| Gate file | Nodes | Named by the 214-row manifest | Unnamed | Role of the unnamed nodes |
|---|---:|---:|---:|---|
| `tests/test_issue18_audit_regressions.py` | 24 | 23 | 1 | empty-parameter placeholder `[NOTSET]` |
| `tests/test_round21_outcome_truth.py` | 32 | 32 | 0 | — |
| `tests/test_round22_false_success_loop.py` | 24 | 24 | 0 | — |
| `tests/test_round3_coordination_gates.py` | 7 | 7 | 0 | — |
| `tests/test_round3_release_gates.py` | 56 | 56 | 0 | — |
| `tests/test_canonical_outcome_contract.py` | 32 | 32 | 0 | — |
| `tests/test_false_success_end_to_end.py` | 21 | 21 | 0 | — |
| `tests/test_f10_child_import_attestation.py` | 7 | 0 | **7** | ordinary attestation regressions, never named |
| `tests/test_round5_retry_declaration_gates.py` | 17 | 0 | **17** | the new Round-5 gates, not in the manifest |
| **total** | **220** | **195** | **25** | 24 proposed new rows + 1 skip handling |

- **C-1 (the 87 / 116 / 196 arithmetic, reproduced):** the four legacy files hold 24 + 32 + 24 + 7 = **87** nodes including the `[NOTSET]` placeholder; the four candidate files hold 56 + 32 + 21 + 7 = **116**, of which the coordination file's 7 overlap; the union is **196** = 195 ordinary + 1 placeholder. Agent 27's 214-row manifest names all 195 ordinary nodes. The "87-gate inventory" is therefore complete only when the placeholder is excluded and the 116 candidate-file nodes are included; "40 named / 47 unnamed" was a property of the superseded 59-row manifest.
- **C-2 (missing nodes, corrected):** 24 ordinary passing nodes of the working SHA are in no manifest row: the 17 Round-5 retry-declaration nodes and the 7 F10 child-import attestation nodes. `agent02-issue79-reconcile-r6-modeA-proposed-manifest.json` proposes one row each (exact node ID, JUnit ID, group, requirement, control, measured outcome). The placeholder is deliberately **not** proposed as a gate row (§5).
- **C-3 (stale / wrong node IDs, corrected):**
  - `A29-SG-ISSUE18-ERRORS`: the 59-row manifest named `test_issue18_gate_reports_probe_errors_explicitly` (not found at `bec3959`, exit 4). The 214-row manifest names `test_issue18_gate_does_not_absorb_probe_errors_via_decorator`, which exists and **fails** on the working SHA (§4).
  - `A19-AUTONOMY-*` (4 rows): the manifest path `docs/coordination/agent-evidence/agent-19/test_agent19_autonomy_exclusion.py` does not exist at `81c013c`, is outside `testpaths`, and the workflow's own full-suite command (`python -m pytest -ra …`, no paths) would never collect it even if it were copied in. Proposed path: `tests/independent/agent-19/test_agent19_autonomy_exclusion.py` (the owner's file at `f822a5e…`).
  - `A29-*` (4 rows) and `A27-*` (2 rows): files absent at `81c013c` (see §4 and §6).
  - `A22-*` (6 rows): file absent at `81c013c`; the owner's file at `324faaa…` passes all six as ordinary tests.
  - `A30-*` (2 rows) and `A19-F07B-RESOURCE-APPROVAL`: no node ID exists; the owners ship standalone runners or xfail-marked probes.
- **C-4 (registry mapping):** `FIXED_GATES` (12 parameters), `ROUND21_UNFIXED_GATES`, `ROUND22_UNFIXED_GATES`, `ROUND3_UNFIXED_GATES` are all empty; `ROUND3_FIXED_GATES` maps R3-G01/G02/G03/G06 to test functions; `ROUND3_CANDIDATE_GATES` holds R3-G04 and R3-G05 and is not run by any test. `test_every_registered_gate_has_a_strict_xfail_test` (in three files) asserts that no xfail-marked test remains; it passes while one marker remains on a never-executing function (§5).
- **C-5 (negative control for the 17 new gates):** the Round-5 file copied onto the frozen baseline gives **12 failed, 5 passed** (exit 1); on `81c013c` all 17 pass. The 17 nodes are real gates, not tautologies. Evidence: `agent02-issue79-junit-round5-focused-on-pin.xml`.
- **C-6 (positive control for the inventory tool):** the tool reproduces Agent 27's own numbers on the frozen baseline's seven files (87 / 116 / 196) and the checker's 195 / 16 / 3 split on the working SHA without reading any of Agent 27's evidence files.

## §4 The 214 manifest rows on the working SHA

`agent02-issue79-reconcile-r6-modeA-manifest-rows.csv` has one row per manifest gate with the exact node ID, file presence, `testpaths` membership, collection, outcome, registry gate, proposed status and evidence. Result: **195 present and passing, 16 not collected (file absent), 3 without a node ID.** The 195 are exactly the ordinary nodes of the seven gate files (C-1).

The 19 rows that are not ordinary nodes of this tree, with the requirement status measured on `81c013c`:

| Gate(s) | Manifest status | On `81c013c` | Requirement status on the working SHA | Proposed status |
|---|---|---|---|---|
| `A27-AUTONOMY-EXCL`, `A27-SYMLINK-ACTIVE` | `absent_on_frozen_baseline` | NOT COLLECTED | file absent; passes **only** together with its own CI overlay (25 of 25 nodes, §6) | `absent_on_working_sha__portable_only_with_full_ci_overlay` |
| `A19-AUTONOMY-PKG`, `-IMP`, `-PLANTED-PKG`, `-PLANTED-IMP` | `absent_on_frozen_baseline` | NOT COLLECTED | owner's file at `f822a5e…`: 4 of 4 pass and the autonomy checker exits 0, but the file is outside `testpaths` | `absent_on_working_sha__ported_file_passes_outside_testpaths` |
| `A19-F07B-RESOURCE-APPROVAL` | `pending_node_id` | n/a | **partially met**: `test_operator_sees_every_resource_role` fails ("ApprovalRequest has no `resources`"); `test_retargeted_destination_is_not_authorised` passes under `--runxfail` and would be a strict XPASS if ported unchanged; Fresh-03 `r01`–`r05` execute under a stale approval | `no_node_id__requirement_partially_met` |
| `A22-M01B-HTTP200`, `A22-M08A-MISSING-STATUS`, `A22-M09-UNKNOWN-POLICY`, `A22-M11B-SCHEMA-NON-LIST`, `A22-M12A-NO-OVERRIDE`, `A22-M12B-NO-WIDEN-5XX` | `absent_on_frozen_baseline` | NOT COLLECTED | owner's file at `324faaa…` (all 16 strict-xfail markers removed): the six manifest nodes pass as ordinary tests; the whole file is 7 failed / 31 passed | `absent_on_working_sha__ported_file_passes` |
| `A29-SG-F10-CRASH-PIN` | `absent_on_frozen_baseline` | NOT COLLECTED | **FAIL**: "F10 does not pin the exact crash exit code" | `absent_on_working_sha__ported_file_fails` |
| `A29-SG-F10-CHILD-ATTEST` | `absent_on_frozen_baseline` | NOT COLLECTED | PASS in mode A; does not cover the editable-install case (B-1) | `absent_on_working_sha__ported_file_passes` |
| `A29-SG-REGISTERED` | `absent_on_frozen_baseline` | NOT COLLECTED | **FAIL**: 12 unreviewed spawning files, including `test_round5_retry_declaration_gates.py` and `test_f10_child_import_attestation.py` | `absent_on_working_sha__ported_file_fails` |
| `A29-SG-ISSUE18-ERRORS` | `absent_on_frozen_baseline` | NOT COLLECTED | **FAIL** (renamed node): `@xfail` decorator absorbs every exception raised by the probe, including `pytest.fail` | `stale_node_id__renamed_node_fails_on_working_sha` |
| `A30-GOAL-ACCEPTANCE` | `pending_node_id` | n/a | **FAIL**: runner exit 1 — 12 cases, 9 behaviour checks pass, 1 claim mismatch, 0 false successes, 0 harness errors; failing cases `A08-http-500`, `A12-repeat-after-denial`, `A16-wrong-database-row` | `no_node_id__runner_fails` |
| `A30-ISSUE45-PROBES` | `pending_node_id` | n/a | **FAIL**: runner exit 1 — 4 cases, 3 behaviour checks pass, 1 false success (`A17-unverified-read-observation`), typed public report unavailable | `no_node_id__runner_fails` |

Ten of the nineteen requirements pass when the owner's own file is run against this SHA's production code; nine fail or have no node ID. None of the nineteen is a gate of this SHA today, and none may be counted as one.

## §5 Skips, xfail and empty-parameter handling

`agent02-issue79-reconcile-r6-modeA-skip-xfail.txt` lists every skip node, every xfail marker line and every conditional skip site in `tests/` of the working SHA.

- **S-1 — the three skip IDs (exact, identical on the baseline and on `81c013c`):**
  1. `tests/smoke/test_live_provider.py::test_live_provider_full_path` — `ARION_LLM_BASE_URL / ARION_LLM_API_KEY not set` (environmental; the manifest's sole allowed skip);
  2. `tests/test_capabilities.py::test_escape_via_symlink_blocked` — "symlinks not supported on this platform" (**false skip**: the fixture pre-creates the link target, the `FileExistsError` is caught as an unsupported platform; Agent 19's copy of the same test passes here, and Agent 27's overlay node `test_filesystem_read_symlink_escape_actively_blocked` passes here);
  3. `tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant[NOTSET]` — "got empty parameter set" (**empty parameter set**, forbidden for release).
- **S-2 — xfail:** every run in this report has **0** xfail outcomes. The tree nevertheless contains two marker sites: `tests/test_issue18_audit_regressions.py:87` (`@pytest.mark.xfail(strict=True)` on `test_issue18_desired_invariant`, a function that never executes because `UNFIXED_GATES = []`) and `tests/test_false_success_end_to_end.py:157` (helper `_baseline_defect`, called by no test). The only strict marker of the tree therefore sits on a test that cannot run, and `test_every_registered_gate_has_a_strict_xfail_test` passes without having anything to check.
- **S-3 — other conditional skip sites (not triggered here, none is in the manifest's policy):** `tests/test_git_metadata_containment.py:45`, `tests/test_path_component_substitution.py:37`, `tests/test_write_tempfile_safety.py:48` (symlink availability), `tests/test_cleanup_isolation.py:259` (inode reuse), `tests/test_issue18_audit_regressions.py:83` and `:92` (`pytest.skip(result["skipped"])`), and three `skipif(sys.platform == "win32")` markers. A future run on another platform or filesystem could add skips that no policy enumerates.
- **S-4 — proposals (Agent 29 under Agent 1 path-level approval; Agent 2 proposes only):** for S-1.3, delete the parametrisation with `UNFIXED_GATES` or replace it by an ordinary test asserting `UNFIXED_GATES == []`; do not list the node as a gate row and keep it in `forbidden_release_patterns` only until it no longer exists. For S-1.2, the permitted change named in Issue #79 §3 (fresh symlink name, `is_symlink()`, real escape-rejection assertion), then remove the node from `forbidden_release_patterns`. For S-1.1, keep it as the sole allowed skip and make the checker read the value from the manifest (§7).

## §6 The absent `tests/test_ci_reproducibility_contract.py` and the maintainer action

- **D-1 — absent, and not portable alone.** The file does not exist at `81c013c`. Copied alone from `d635a51…` it is not importable (`ImportError: cannot import name 'ci_check_junit_gates' from 'scripts'`), so both manifest nodes are NOT COLLECTED.
- **D-2 — portable as a unit (measured).** Copied together with its own overlay from `fa2a556…` (`scripts/ci_check_junit_gates.py`, `scripts/ci_platform_guard.py`, `scripts/ci_run_focused_suites.py`, `scripts/ci_verify_subprocess_gates.py`, `requirements-dev.lock`, `docs/ci/ci.yml`, `docs/ci/gate-manifest.json`) the whole file passes on this SHA's production code: **25 passed, exit code 0**, including `test_autonomy_excluded_subsystems_absent_from_arion` and `test_filesystem_read_symlink_escape_actively_blocked`. This is a portability measurement of a foreign overlay, not a gate of `81c013c` and not a port. Evidence: `agent02-issue79-foreign-gates-a27port.txt`.
- **D-3 — the lane fails closed without it.** `scripts/ci_run_focused_suites.py --list-only` resolves 37 core suites, 73 selected, 33 present candidate suites, **1 absent candidate suite (`tests/test_ci_reproducibility_contract.py`)**, 3 present and 13 absent optional ports; with `--require-candidate-suites` (forced by `release_gate=true`) it exits **2** on `81c013c` and on the baseline alike. The 13 absent optional ports include the Agent 19, Agent 22 and Agent 29 files that the manifest requires. `tests/test_round5_retry_declaration_gates.py` and `tests/test_f10_child_import_attestation.py` are in none of the runner's three lists.
- **D-4 — the exact maintainer permission and action (Agent 27, PR #38 comment of 2026-12-07T08:12:26Z, report commit `fa2a556…`).** Agent 27 records that a push under `.github/workflows/` was rejected for missing `workflows` permission and that no `.github/**` edit may be attempted without Agent 1's exact path authorisation. The published action is: Agent 1 authorises the exact workflow path and assembles the CI scripts, lockfile and approved tests with the production descendant; then `sha256sum docs/ci/ci.yml docs/ci/gate-manifest.json`; `mkdir -p .github/workflows`; `cp docs/ci/ci.yml .github/workflows/ci.yml`; `git add .github/workflows/ci.yml`; `git commit -m 'ci: activate reviewed strict reliability lane'`; push only the authorised remediation branch, never the frozen baseline. Installation changes the SHA, so the new immutable candidate must be designated **after** activation; only then `gh workflow run ci.yml --ref <new-immutable-candidate-ref> -f release_gate=true`, resolve the run's `headSha` and compare it with the designated SHA. Published hashes: `ci.yml` `56259fe76024e91ed9f84dff9be5861bc410bd90e7860f6d392d10ab5153b976`, `gate-manifest.json` `73970f0b7a3050377b41675bc54641de6425f04beea7284b6379a3cea92b85f4`.
- **D-5 — Agent 2's verification of that record.** The sha256 of the manifest file I measured equals Agent 27's published hash. No remote head carries any `.github/` path (`main`, the candidate, PR #62's head, Agent 27's and Agent 1's branches and the coordination base all have 0 files under `.github/`); the repository has 0 workflows and 0 workflow runs; `81c013c`, `5c505a4`, `958511d` and `77dad38` each have 0 check-runs and 0 statuses. Evidence: `agent02-issue79-ci-status.txt`.
- **D-6 — status.** The assignment's requirement that Agent 27 publish the proposal and the exact permission/action is **PASS** (published, hash-verified). The requirement itself is **FAIL** at this SHA: the file is absent, and adding it needs Agent 1's path-level approval, which has not been given. Activation is **NOT RUN**.

## §7 What the proposed checker does on the working SHA

Run with Agent 27's `scripts/ci_check_junit_gates.py` from `fa2a556…` against the mode A JUnit of `81c013c`, in the workflow's own strict form (`--release-gate --gate-manifest … --allow-skip "tests.smoke.test_live_provider::test_live_provider_full_path"`):

| Output | Value |
|---|---|
| Exit code | **1** |
| Total / passed / failed / errors / skipped | 2814 / 2811 / 0 / 0 / 3 |
| Unexpected skips | 2 (`test_escape_via_symlink_blocked`, `test_issue18_desired_invariant[NOTSET]`) |
| Empty parameter sets | 1 |
| Unresolved strict xfails | 0 |
| Manifest | Required 214 · Passed 195 · Not Passed 0 · Missing 16 · Pending Node ID 3 · All Passed `False` |

- **K-1 — the lane is correctly fail-closed at this SHA** and could not go green here even if every foreign file were ported, because the two unexpected skips and the empty parameter set are properties of the tree.
- **K-2 — the skip policy is still not read from the manifest.** `ci_check_junit_gates.py` reads only `gates`; `sole_release_allowed_skip` is duplicated as the module constant `SOLE_RELEASE_ALLOWED_SKIP`, and `forbidden_release_patterns` is never read. Strict mode rejects every `--allow-skip` other than that constant and rejects empty parameter sets, so today's two forbidden patterns are blocked by hardcoded logic. A later manifest change would not reach the checker.
- **K-3 — four rows cannot be collected by the workflow's own full-suite command.** The `A19-AUTONOMY-*` rows point outside `testpaths`, and the full-suite step runs `python -m pytest -ra -p no:cacheprovider --junitxml=pytest-full.xml` with no paths. Porting the file to its manifest path would still leave the four rows "Missing"; the path must move under `tests/` or the command must name the file.
- **K-4 — audit form** (`--gate-manifest` without `--release-gate`, same single allow-skip) gives the same manifest numbers and exit code 1. Evidence: `agent02-issue79-a27-checker-{strict,audit}-modeA.{txt,json}`.

## §8 Owner-lane requirement status on `81c013c` (local, never CI)

Each owner's own files were copied from a pinned owner commit into a disposable worktree of `81c013c` (or into a throw-away directory for suites that must not see a `conftest`), run against this SHA's production code, then removed; the worktree was verified clean after every lane. Counts are per lane and are not pooled.

| Lane (owner) | Owner commit | Result on `81c013c` | Status | Baseline `5c505a4` (Issue #78) |
|---|---|---|---|---|
| A25 replay of completed effects (Agent 25) | `896db6d` | 6 failed / 5 passed | **FAIL** | 5 failed / 6 passed |
| A10 round-6 prior-effect challenge model | `10a41aa` | 30 of 30 pass (model only, no production import) | PASS (model) | not run |
| F11 retry-safe defaults (Fresh-11) | `f5cbba7` | 6 failed / 12 passed | **FAIL** | 10 passed / 8 failed |
| A11 retry-declaration audit | `4ed5389` | 2 failed / 8 passed | **FAIL** | not measured |
| F03 approval boundary (Fresh-03) | `c6468db` | 24 failed / 17 passed | **FAIL** | 16 passed / 25 failed |
| A18 redirect secret persistence | `5b3d8d3` | 6 failed / 5 passed | **FAIL** | not run |
| A22 HTTP verification authority | `324faaa` | manifest nodes 6 of 6 pass; whole file 7 failed / 31 passed | **FAIL** (file) | same |
| A19 F07b resource approval | `f822a5e` | under `--runxfail`: 1 failed / 3 passed; the A19 symlink copy passes | **FAIL** | same |
| A19 autonomy exclusion | `f822a5e` | 4 of 4 pass, checker exit 0 | PASS (outside `testpaths`) | same |
| A21 terminality, 108-item suite | `b88cf4f` | 40 failed / 67 passed / 1 skipped | **FAIL** | 39 failed / 68 passed / 1 skipped |
| F04 consistency matrix (Fresh-04) | `ad36995` | 9 failed / 25 passed | **FAIL** | same |
| F12 operator state (Fresh-12) | `c7ab16d` | 8 failed / 6 passed | **FAIL** | same |
| F08 memory integrity (Fresh-08) | `710b38a` | 18 failed / 5 passed | **FAIL** | same |
| A29 harness integrity, manifest rows | `bec3959` | 2 failed / 1 passed; stale node not found (exit 4); renamed node fails | **FAIL** | not run as rows |
| A27 CI contract rows | `d635a51` | 2 NOT COLLECTED (file absent) | NOT RUN | same |
| A06R4 round-4 regressions (PR #54) | `3f4c711` | 8 NOT COLLECTED (collection failure; needs the PR #54 production port) | NOT RUN | same |
| A23 crash durability | `26b7a00` | 3 passed and 1 passed | PASS | not run |
| A30 goal acceptance and Issue-45 probes | `63283f6` | exit 1 and exit 1 | **FAIL** | same |

Exact node IDs (all in `agent02-issue79-foreign-gates-p0.txt` and `-p1.txt`):

- **A25:** `test_successful_append_is_not_replayed_after_later_execution_and_restart`, `…_after_later_verification_and_restart`, `…_after_later_policy_denial_and_restart`, `…_after_later_approval_denied_and_restart`, `…_after_later_approval_expired_and_restart` — the completed append is replayed in all five; five matched positive controls pass. The sixth failure, `test_source_import_attests_to_the_frozen_candidate`, pins `5c505a4` and is a pin attestation, not a product defect.
- **F11:** `test_minimal_actionspec_defaults_are_fail_closed`, `test_retry_safe_with_idempotent_false_is_refused`, `test_retry_safe_mutation_without_idempotence_is_refused`, `test_irreversible_with_retry_safe_true_is_refused`, `test_reversible_false_on_effect_free_action_is_refused`, `test_string_retry_safe_false_causes_retry_of_mutation` (now raises `ActionDeclarationError` instead of retrying).
- **A11:** `test_a11_r5_04a_defect_omitted_side_effects_treated_as_non_mutating_read_only` (omitted `side_effects` still resolves to `read_only`) and `test_a11_r5_05a_defect_fingerprint_and_to_dict_drop_idempotent_reversible_and_provenance` (`reversible_declared` still absent). The two defect nodes that `958511d` fixed (`02a`, `03a`) and all five control nodes pass. The module must run at its own depth with `ARION_EXPECTED_TREE` set; anywhere else it fails collection.
- **F03:** `r01`–`r05` (role reorder, duplicate-value reorder, parameter/resource promotion and demotion, resource-kind change) execute under a stale approval; `r07`, `s01`–`s04`, `s06`–`s08`, `s10`, `v01`, `v04`, `v05`, `l04`–`l06`, `l09`.
- **A18:** `s07a`, `s07b`, `s08`, `s10`, `s11`, `s12` persist query name, value and fragment in `audit_events.detail` and other sinks.
- **A22 (file):** `m02a`, `m02b`, `m04d`, `m07a`, `m07c`, `m13[err_obs1]`, `m13[err_obs2]`.
- **A21:** the 39 product failures are identical to the baseline's 39 (required unsuccess is not terminal on the first call; a denial or skip does not block the goal; the second invocation changes the terminal decision; optional unsuccess erases verified required success; non-boolean optionality is accepted; a cancelled goal leaves a live pending approval; the symlink containment test is unreachable in the pinned harness). The only additional failure on `81c013c` is `test_r5_tree_fingerprint_the_frozen_pin_was_really_imported`, which requires the imported `arion/` subtree to be byte-identical to `5c505a4` — a pin attestation, not a defect. Evidence: `agent02-issue79-a21-pin-vs-r6.txt`.
- **F04:** `test_f04_decl_surface[D7-required-str]`, `[D8-required-int]`, `[D9-optional-str]`, `[D10-optional-int]`, `test_f04_outcome_case[C13-all-optional]`, `[C14-alt-spelling-required-false]`, `[C16-malformed-optional-endtoend]`, `test_f04_M2_run_goal_bounded_repetition`, `test_f04_M7_restart_separated_repetition`.
- **F12:** `test_api_does_not_present_orphaned_pending_approval`, `test_api_rejected_resolution_does_not_mutate_the_record`, `test_denied_goal_is_not_reported_active`, `test_goal_show_progress_matches_live_progress`, `test_cancelled_goal_exposes_no_actionable_approval`, `test_terminal_goal_closure_is_distinguishable_from_operator_denial`, `test_cli_engine_can_expire_stale_approvals`, `test_task_list_distinguishes_failure_modes`.
- **F08:** `test_f08_mem01` … `test_f08_mem18` (all eighteen).
- **A29:** `test_f10_probe_pins_its_crash_point` (FAIL), `test_f10_child_attests_the_tree_it_imported` (PASS), `test_every_subprocess_gate_is_registered` (FAIL, 12 unreviewed files); `test_issue18_gate_does_not_absorb_probe_errors_via_decorator` (FAIL).

Nothing in this section is a gate of `81c013c`; it is the requirement status of each owner's lane on one exact working SHA.

## §9 The concurrency node on `81c013c`: unchanged flake plus one new symptom

Two batches of 700 isolated runs of the scenario of `tests/test_concurrency_model.py::test_crash_mid_flight_restart_resumes_without_duplicate` (`agent02_issue78_lockwait_stress.py 700`, cwd `/tmp/wt-r6`):

| Measure | `81c013c` (1400 runs) | `5c505a4` (1900 runs, Issue #78) |
|---|---:|---:|
| no durable `lock_wait` after the simulated crash | 8 | 5 |
| swallowed persist error | 0 | 0 |
| resumed engine did not complete with exactly two attempts | **1** | 0 |
| other deviation | 0 | 0 |

- **F-1:** the known flake is still present on the working SHA at a comparable rate (0.57 % against 0.26 %; the difference is within noise for these sample sizes).
- **F-2 (new symptom, once):** batch 1, run 667 ended with the resumed goal `active` and one mutation attempt; the step-1 waiter row was still `queued` and the step-0 lock row still `acquired` after the resume. This symptom was never observed in 1900 baseline runs. Its mechanism is **not established**, and one event in 1400 against none in 1900 does not distinguish the two SHAs; whether `958511d` introduced it is **INCONCLUSIVE**. A like-for-like stress that records the waiter rows of every run, on both SHAs, is required before any attribution. Evidence: `agent02-issue79-lockwait-stress-r6-700-{1,2}.json`.

## §10 Verdicts and acceptance criteria

**Overall: HOLD / NOT READY.** The working SHA is a true linear descendant of the frozen baseline (2 commits, merge base `5c505a4`) and its full suite is green in mode A, but it is not certifiable: three skips (two forbidden), one mode-dependent failure, seventeen forced-foreign-children failures (sixteen of them also on the baseline), nineteen manifest requirements that are absent or failing, and an unstable concurrency node. No new frozen SHA exists; Actions cannot be run.

| AC | Criterion | Evidence | Status |
|---|---|---|---|
| AC-B2-01 | Every manifest row (214) is reconciled to an exact node ID, file, presence, collection and outcome on one SHA | `…-reconcile-r6-modeA-manifest-rows.csv` | PASS |
| AC-B2-02 | Every node of the nine gate files (220) is listed with role, basis, requirement, control and a proposed gate ID | `…-reconcile-r6-modeA-gate-inventory.csv` | PASS |
| AC-B2-03 | No gate node is left unnamed without a proposal | 25 unnamed = 24 proposed rows + 1 skip handling | PASS |
| AC-B2-04 | The 87 / 116 / 196 arithmetic is reproduced and the "40 named / 47 unnamed" figure is corrected | C-1 | PASS |
| AC-B2-05 | Missing and stale node IDs are identified with exact replacements | C-2, C-3 | PASS |
| AC-B2-06 | The absent contract file is measured, not assumed | D-1, D-2, D-3 | PASS (measurement) |
| AC-B2-07 | The contract file exists at the tested SHA | D-1 | **FAIL** |
| AC-B2-08 | The three skip IDs are exact and their causes are classified | S-1 | PASS |
| AC-B2-09 | No empty parameter set and no false skip remain | S-1.2, S-1.3 | **FAIL** |
| AC-B2-10 | No unresolved strict xfail is executed | S-2 (0 xfail outcomes in every run) | PASS |
| AC-B2-11 | The tree's only strict xfail marker is removed | S-2 (line 87) | **FAIL** |
| AC-B2-12 | Positive and negative controls exist for the new gates and for the tool | C-5, C-6 | PASS |
| AC-B2-13 | The suite is measured in the declared modes, including an editable install and forced foreign children | §2 | PASS |
| AC-B2-14 | Every subprocess gate demonstrably runs the intended code | B-3, B-4, B-5 | **FAIL** |
| AC-B2-15 | Agent 27 has published the secure workflow proposal and the exact maintainer permission/action | D-4, D-5 | PASS |
| AC-B2-16 | The proposed CI lane is fail-closed at this SHA | §7 | PASS |
| AC-B2-17 | Owner-lane requirement status for all 19 non-candidate rows is measured on this SHA | §4 | PASS (10 pass as overlay, 9 fail) |
| AC-B2-18 | The concurrency node is stable | §9 | **FAIL** (INCONCLUSIVE attribution of F-2) |
| AC-B2-19 | No local run is called CI; counts are not pooled across SHAs or modes | §0, §2 | PASS |
| AC-B2-20 | Actions run on one exact frozen SHA | `…-ci-status.txt` (0 workflows, 0 runs) | **NOT RUN** |
| AC-B2-21 | A new immutable candidate is designated by Agent 1 | none | **NOT RUN** |
| AC-B2-22 | Agent 2 made no production, shared-test, gate-list, manifest or CI edit and moved no ref | §11 | PASS |

## §11 Boundaries and what each owner is asked to do next

- **Agent 2 did not:** edit `arion/**`, any test, `tests/conftest.py`, any gate list, `docs/ci/**`, `pyproject.toml` or `.github/**`; create, move or delete any ref; merge, rebase or force-push anything; run anything on a SHA other than the one named in each row; call any local run CI.
- **Agent 1:** (1) decide the path-level approvals of Issue #79 §3 — all four permitted shared-test changes are still open at this SHA: the F10 editable-install control (B-1), the issue-18 xfail absorption (A29 row), the empty-parameter test (S-1.3) and the symlink false skip (S-1.2); (2) decide the CI path approval and the activation order of D-4; (3) designate a descendant only after ancestry, tree, changed paths and the manifest for that same SHA are verified. `81c013c` is a true descendant but is not certifiable.
- **Agent 27:** accept or reject the 24 proposed rows item by item; move the four `A19-AUTONOMY-*` rows under `tests/` or name the file in the full-suite command (K-3); make the checker read `sole_release_allowed_skip` and `forbidden_release_patterns` from the manifest (K-2); add the Round-5 and F10-attestation files to the focused runner's lists (D-3).
- **Agent 29:** the registry gate lists 12 unreviewed spawning files, and one reviewed file (`test_scheduler_restart.py`) has a node whose child does not attest its tree (B-5).
- **Agent 6:** this report requests no production change. The 17 Round-5 nodes pass on `81c013c` and fail 12 of 17 on the baseline (C-5).
- **Nobody** may quote "2811 passed" as a gate result: two of the three skips are forbidden for release and one mode-dependent node fails.

## §12 Evidence index (`docs/coordination/agent-evidence/agent-02/`)

| File | Content |
|---|---|
| `agent02-issue79-full-r6-mode{A,B,C}.log`, `agent02-issue79-junit-r6-mode{A,B,C}.xml` | the three declared modes on `81c013c` (log: tree SHA, status, parent/child import attestation, exit code, timestamps) |
| `agent02-issue79-full-r6-forced-foreign-children.log`, `…-junit-r6-forced-foreign-children.xml` | forced foreign children on `81c013c` |
| `agent02-issue79-full-pin-forced-foreign-children.log`, `…-junit-pin-forced-foreign-children.xml` | the same finder, delivery and foreign tree on the frozen baseline (control) |
| `agent02-issue79-mode-diff.txt`, `agent02-issue79-junit-summaries.json` | per-node differences and counts with sha256 of each XML |
| `agent02-issue79-junit-round5-focused-on-pin.xml` | negative control for the 17 Round-5 nodes |
| `agent02-issue79-foreign-gates-p0.txt`, `-p1.txt`, `-a11-rerun.txt`, `-a21-rerun.txt`, `-a27port.txt` | owner lanes on `81c013c`, with command, exit code, counts and node IDs |
| `agent02-issue79-a21-pin-vs-r6.txt`, `agent02-issue79-a29-registry-gate-message.txt` | Agent 21 baseline-vs-working failed-node comparison; untruncated Agent 29 registry assertion |
| `agent02-issue79-reconcile-r6-modeA-manifest-rows.csv` | 214 manifest rows reconciled to this SHA |
| `agent02-issue79-reconcile-r6-modeA-gate-inventory.csv` | 220 gate-file nodes with role, basis, requirement, control, proposed gate ID |
| `agent02-issue79-reconcile-r6-modeA-skip-xfail.txt` | skip IDs, xfail marker lines, empty-parameter registries, conditional skip sites |
| `agent02-issue79-reconcile-r6-modeA-proposed-manifest.json` | proposal for Agent 27: corrected rows, 24 new rows, 3 skip-handling proposals (never applied) |
| `agent02-issue79-a27-gate-manifest-fa2a556.json`, `…-a27-checker-{strict,audit}-modeA.{txt,json}`, `…-a27-focused-list-{r6,pin}.json` | Agent 27's manifest as measured, the checker's output on the mode A JUnit, the focused runner's resolution |
| `agent02-issue79-lockwait-stress-r6-700-{1,2}.json` | concurrency-node stress on `81c013c` |
| `agent02-issue79-ci-status.txt` | GitHub API facts: check-runs, statuses, workflows, runs, `.github` presence |
| `agent02-issue79-environment.txt`, `agent02-issue79-provenance-selfcheck.json` | environment and sha256 of every evidence file |
| `agent02-issue79-run_full.sh`, `-run_modes_bc.sh`, `-run_stress_finder.sh`, `-run_pin_finder.sh` | the exact runners used |
| `agent02_issue79_foreign_gates.py`, `agent02_issue79_reconcile.py` | the two tools written for this phase |
