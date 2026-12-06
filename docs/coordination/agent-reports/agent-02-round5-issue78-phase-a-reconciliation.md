# Agent 2 — Round 5, Phase A (Issue #78): release-requirement reconciliation on the frozen SHA `5c505a4`

## 0. Identity, assignment and boundary

| Field | Value |
| --- | --- |
| Agent | Agent 2 — release-gate traceability. Report and evidence only |
| Assignment | Issue #78 §3 — reconcile every release requirement with exact ordinary test node IDs, source paths, controls and manifest status, coordinating with Fresh-01/02 and Agent 27. **Phase A only** |
| Frozen validation ref | `candidate/reliability-2026-12-05` = `5c505a413de867d485a53ad8d66da5bd097cb9c2`; tree `5410763bd0b46dab426bc28cceed0862cefd1d25`; `arion/` `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709`; `tests/` `bba9a3b9de9310f3cd79cc826ae6cd0d73ce9335`; parents `2538aba9` + `8ba6320`. **Not moved** |
| `main` | `77dad38ed05e4992a471f86c205a626e96ab81a0` |
| Canonical base | `d03f4b02d8dc68efe589f5f86d23d4f84091a235` |
| Coordination base | `a4e3fa4b8a6de86d5f56903e54281d2ca54950eb` |
| Report branch / head before this report | `arena/01f52669-arion` @ `b2b3b63616e858cbdfbd2cb4e73b426eceb5b4f2` (pushed) |
| Report SHA | recorded in the PR comment that announces this report and in the follow-up commit. A document cannot contain the hash of the commit that contains it (Fresh-01 §7); Issue #78 §5 is read that way |
| Runtime | Linux 6.1.158+ x86-64, 2 vCPU; git 2.39.5; CPython 3.11.2; pytest 9.2.0; coverage 7.18.0; SQLite 3.40.1 (`agent02-issue78-environment.txt`) |
| CI | **none** for every SHA in this report: check-runs `0`, commit statuses `0` (`state: pending`), repository workflows `0`, `.github/` entries in the pin tree `0` (`agent02-issue78-ci-status.txt`). Every result below is **local** |
| Edits | this report and files under `docs/coordination/agent-evidence/agent-02/` only. No production code, no test, no shared gate, no manifest, no CI file, no other agent's file |
| Verdict | **HOLD / NOT READY** (unchanged; Agent 28 owns the release verdict) |

**Publication.** This session is pinned to `arena/01f52669-arion` (PR #30, base `main`). Issue #78 §5 asks each agent to publish through an open, unmerged PR against `coordination/30-agent-work-orders-2026-12-05`; a second branch cannot be created from a pinned session, so the report is published as a PR #30 comment with pointer comments on PR #62 (candidate), PR #63 (Agent 1), PR #72 (Fresh-02) and PR #73 (Fresh-01). Direct comments on Issues #32 and #45 (earlier rounds) and on Issue #78 (this phase; exit 1, `Message: Resource not accessible by integration, Locations: [{Line:1 Column:49}]`) were denied for this integration; Issue #61 was not attempted. The denial is recorded, not retried.

### 0.1 Counts of the primary claim, and files inspected

**C-01, full suite at the pin:** 2797 collected, 2794 passed, 0 failed, 3 skipped, 0 xfailed, 0 errors, exit code 0. Every other count in this report belongs to the claim that states it (§2) and is never added to this one.

**Files inspected** (paths read or executed; refs in §0):

| Ref | Paths |
| --- | --- |
| frozen `5c505a4` | `pyproject.toml`; `tests/conftest.py`; `tests/test_issue18_audit_regressions.py`; `tests/test_round21_outcome_truth.py`; `tests/test_round22_false_success_loop.py`; `tests/test_round3_coordination_gates.py`; `tests/test_round3_release_gates.py`; `tests/test_canonical_outcome_contract.py`; `tests/test_false_success_end_to_end.py`; `tests/test_f10_child_import_attestation.py`; `tests/test_f10_crash_recovery_verification.py`; `tests/test_capabilities.py`; `tests/test_concurrency_model.py`; `tests/test_git_meta_robustness.py`; `tests/test_scheduler_restart.py`; `scripts/audit_issue18_repro.py`; `arion/orchestration/engine.py`; `arion/state/approvals.py`; `arion/capabilities/{write,append,dirfs,http,registry}.py`; `arion/memory/*`; `arion/cognition/*`; `docs/architecture.md`; `docs/adr/*` |
| Agent 27 `d635a51` | `docs/ci/ci.yml`; `docs/ci/gate-manifest.json`; `scripts/ci_check_junit_gates.py`; `scripts/ci_run_focused_suites.py`; `tests/test_ci_reproducibility_contract.py` |
| Agent 19 `f822a5e` | `tests/test_agent19_approval_resource_binding.py`; `tests/test_capabilities.py`; `docs/coordination/agent-evidence/agent-19/{test_agent19_autonomy_exclusion.py,check_agent19_autonomy_exclusion.py}`; `docs/coordination/agent-reports/agent-19-round5-f07b-and-stop-controls.md` |
| Agent 22 `df20a7a`, `324faaa` | `tests/test_agent22_http_verification_authority.py` |
| Agent 29 `bec3959` | `tests/harness/{f10_child_attestation_contract.py,test_f10_child_attestation.py,test_harness_integrity.py,test_pin_harness_integrity.py,test_subprocess_gate_integrity.py}`; `docs/coordination/agent-reports/agent-29-round5-harness-false-green.md` |
| Agent 30 `b7445c9` | `tests/acceptance/agent30_{baseline_probe,goal_acceptance,issue45_probes}.py` |
| Agent 25 `896db6d` | `tests/independent/agent-25/test_agent25_round5_multicycle_replay.py`; `scripts/agent25_round5_composition.py`; `scripts/agent25_redteam_repro.py`; `docs/coordination/agent-reports/agent-25-round5-multicycle-composition.md` |
| Agent 6 PR #54 `3f4c711` | `tests/test_round4_reliability_regressions.py`; `arion/state/approvals.py`; `arion/orchestration/engine.py` |
| Agent 1 `87a985e`; Agent 11 `4ed5389` | `docs/coordination/agent-reports/agent-01-round5-canonical-integration-record-2026-12-06.md`; `docs/coordination/agent-reports/agent-11-round5-issue78-retry-declaration-audit.md` |
| Fresh-01 `d27b8c8`; Fresh-02 `ef48461` | `fresh-agent-01-round5-provenance.md`; `round5/audit-5c505a4.csv`; `fresh-agent-02-round5-manifest-reaudit.md`; `release-gate-manifest-audit/check_evidence_provenance.py` |
| Fresh-03 `c6468db`; Fresh-04 `ad36995`; Fresh-05 `2d2ea0d`; Fresh-06 `ad8de4a`; Fresh-07 `7f71aa0`; Fresh-08 `710b38a`; Fresh-09 `ef8389a`; Fresh-11 `f5cbba7`; Fresh-12 `c7ab16d` | their Round-5 reports under `docs/coordination/agent-reports/` and the suites named in §5 |

## 1. What is new since my Round-5 report, and two corrections of my own

1. **The sandbox was re-cloned; the local branch pointer was restored.** At the start of this phase the checkout was a fresh shallow clone with `arena/01f52669-arion` pointing at its base commit `8e490ef` and every Round-4/Round-5 file present but untracked. Before touching anything I verified that all 505 blobs tracked by the pushed head `b2b3b63` existed on disk and were byte-identical, then restored the local pointer with `git reset --mixed origin/arena/01f52669-arion`. No remote ref was moved; the branch now equals its pushed head again.
2. **My earlier local ancestry counts were shallow-clone artefacts — withdrawn.** Before `git fetch --unshallow` this clone returned `0 62` for `main...pin`, `159` for `main..pin` (first-parent `38`, no-merges `144`) and `111` for `d03f4b0..pin`. On the full clone the same commands return `0 61`, `61` (first-parent `6`, no-merges `59`, ancestry-path `59`) and `13` (first-parent `6`, no-merges `11`, ancestry-path `11`), which are the published GitHub-compare figures. This confirms Agent 1's PR #63 §1.3 and the corrections requested of Fresh-01 and Fresh-10; my Round-5 report did not publish the artefact numbers (`agent02-issue78-fullclone-counts.txt`).
3. **Agent 22 removed all 16 strict-xfail markers** on PR #57 (`605995d`, head `324faaa`). The manifest's A22 rows are therefore no longer "strict xfail pending": all six are ordinary passes on the frozen production code, and seven other nodes of the same file are ordinary failures (§4.1).
4. **Fresh-01's "unexplained" full-suite failure is reproduced and localised.** It is a real race in one test's concurrency assumption, not an environment artefact (§7). Fresh-01's INCONCLUSIVE can be upgraded to *reproduced flake, root cause identified*.

## 2. Method and claim register

Every foreign file was copied from its owner's branch into a disposable detached worktree of the frozen SHA, executed against the frozen production code, and removed again; each worktree was verified clean afterwards. Nothing was written to any branch or to the frozen ref.

| # | Claim | Source SHA | Command (abbreviated; exact text in the evidence file) | Exit | Counts | Controls | Verdict | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| C-01 | Full suite at the pin, clean import | `5c505a4` | `cd /tmp/wt-frozen && PYTHONPATH=/tmp/wt-frozen python -m pytest -q -ra -p no:cacheprovider --junitxml=…` (configured `addopts` **not** overridden) | 0 | 2797 collected; 2794 passed; 0 failed; 3 skipped; 0 xfailed | positive: `tests/test_f10_child_import_attestation.py` 7 passed | PASS (local) | `agent02-issue78-native-frozen.log`, `agent02-issue78-junit-frozen-full.xml` |
| C-02 | Agent 27 checker, audit mode, on C-01's JUnit | `5c505a4` + `d635a51` | `python ci_check_junit_gates.py junit.xml --repo-root /tmp/wt-frozen --gate-manifest … --allow-skip ×3` | 0 | required 59 / passed 40 / not passed 0 / missing 16 / pending node id 3; verdict NOT RELEASE-READY | — | PASS (checker runs) | `agent02-issue78-a27-audit.{txt,json}` |
| C-03 | Agent 27 checker, `--release-gate` | same | same with `--release-gate --allow-skip tests.smoke.test_live_provider::test_live_provider_full_path` | 1 | 2 unexpected skips | negative: the two forbidden skips occur | FAIL (by the project's own gate) | `agent02-issue78-a27-release.{txt,json}` |
| C-04 | Coverage attribution of 48 named gate nodes | `5c505a4` | `coverage run --context --source=arion --branch -m pytest -q -o addopts= -p no:cacheprovider <node>` per target | 0 | 48/48 passed | — | PASS | `agent02-issue78-gate-sources.{txt,log}` |
| C-05 | A27 manifest gates | `d635a51` | foreign-gate runner, manifest node ids | 4 | 2 nodes not collected (`ImportError: cannot import name 'ci_check_junit_gates' from 'scripts'`) | — | NOT PORTABLE | `agent02-issue78-foreign-gates.txt` |
| C-06 | A19 autonomy-exclusion gates | `f822a5e` | foreign-gate runner + owner checker | 0 | 4/4 passed; checker exit 0 | planted-package / planted-import negative controls pass | PASS (outside `testpaths`) | same |
| C-07 | A22 manifest gates at the Round-4 head | `df20a7a` | foreign-gate runner | 1 | 6 nodes: 2 PASSED, 4 XPASS-STRICT; whole file 38 nodes: 11 passed, 7 xfailed, 20 XPASS-STRICT | — | requirement met, markers stale | same |
| C-08 | A22 manifest gates at the Round-5 head | `324faaa` | foreign-gate runner | 0 / 1 | 6/6 PASSED; whole file 38 nodes: 31 passed, 7 failed | — | PASS (manifest rows) / FAIL (7 other nodes) | `agent02-issue78-foreign-gates-a22-324faaa.txt` |
| C-09 | A29 harness gates | `bec3959` | foreign-gate runner | 1 | 3 manifest nodes: 1 PASS, 2 FAIL; stale node id exit 4; whole `tests/harness` 1385 nodes: 1365 passed, 20 failed | — | FAIL | `agent02-issue78-foreign-gates.txt` |
| C-10 | A30 acceptance runners | `b7445c9` | `python tests/acceptance/agent30_goal_acceptance.py`; `…agent30_issue45_probes.py` | 1 / 1 | 12 cases, behaviour 9/12, `candidate_pass: false`; 4 cases, behaviour 3/4, `false_success_count: 1` | runner's own oracle matches 12/12 | FAIL | same |
| C-11 | Agent 6 Round-4 regression file | `3f4c711` | foreign-gate runner | 4 | 8 nodes not collected (`ImportError: cannot import name 'DeterministicPostconditionEvaluator' from 'arion.cognition.progress'`) | — | NOT PORTABLE | `agent02-issue78-foreign-gates-r4.txt` |
| C-12 | Agent 19 F07b gates and F19-10 symlink fix | `f822a5e` | foreign-gate runner, `--runxfail` | 1 / 0 | 4 nodes: 3 passed, 1 failed; `test_escape_via_symlink_blocked` (owner copy) passed | positive control `test_legitimate_approval_still_executes` passes | PARTIAL | same |
| C-13 | Agent 25 Round-5 replay compositions | `896db6d` | foreign-gate runner | 1 | 11 collected; 5 failed; 6 passed | 5 matched positive controls pass; source attestation passes | FAIL | `agent02-issue78-foreign-gates-a25.txt` |
| C-14 | Fresh-03 approval-boundary suite | `c6468db` | foreign-gate runner, `FRESH03_SOURCE_ROOT=<tree>` | 1 | 41 collected; 25 failed; 16 passed | suite's own attestation fixture | REPRODUCED | `agent02-issue78-fresh-gates.txt` |
| C-15 | Fresh-04 consistency matrix | `ad36995` | foreign-gate runner, `F04_EXPECTED_ROOT=<tree>` | 1 | 34 collected; 9 failed; 25 passed | `test_f04_00_source_attestation` passes | REPRODUCED | same |
| C-16 | Fresh-05 durability suites | `2d2ea0d` | foreign-gate runner in a worktree at `/tmp/arion-canonical` (the path its children hard-code) | 1 / 0 | 10 collected: 3 failed, 7 passed; 5 collected: 5 passed | `test_w_dur_01_positive_control_detection_mechanism` passes | REPRODUCED | `agent02-issue78-fresh-gates-f05.txt` |
| C-17 | Fresh-08 memory-integrity suite | `710b38a` | foreign-gate runner, `ARION_EXPECT_ROOT=<tree>` | 1 | 23 collected; 18 failed; 5 passed | 5 `F08-CTRL-*` controls pass | REPRODUCED | `agent02-issue78-fresh-gates.txt` |
| C-18 | Fresh-11 retry/declaration suites | `f5cbba7` | foreign-gate runner | 1 | 18 collected; 8 failed; 10 passed | — | REPRODUCED | same |
| C-19 | Fresh-12 operator-state suites | `c7ab16d` | foreign-gate runner | 1 | 14 collected; 8 failed; 6 passed | 6 controls pass | REPRODUCED | same |
| C-20 | Fresh-07 environment dependence | `5c505a4` | `agent02_issue78_f07_install_mode.sh` on a `git archive` export, clean venv, `env -u PYTHONPATH` | 0 → 1 | 7 collected: 7 passed (clean) → 1 failed, 6 passed (editable install) | same tree, interpreter, cwd, invocation | REPRODUCED | `agent02-issue78-f07-install-mode.txt` |
| C-21 | Full suite with children importing a foreign tree | `5c505a4` | export + venv holding an editable install of `main`'s `arion` (`86d83751…`), `PYTHONPATH` removed | 0 | 2797 collected; 2794 passed; 3 skipped | child attestation printed `/home/user/Arion/arion/__init__.py` | PASS (suite is blind to it) | `agent02-issue78-foreign-child-full.log`, `agent02-issue78-junit-foreign-child.xml` |
| C-22 | Fresh-06 C2, children-only foreign finder on `PYTHONPATH` | `5c505a4` + `77dad38` | Fresh-06's `sitecustomize_children_only.py` as `sitecustomize.py`; 29 spawning files | 1 | 362 collected; 350 passed; 12 failed | — | REPRODUCED in substance | `agent02-issue78-f06-c2.log`, `agent02-issue78-junit-f06-c2-pytestpath-finder.xml` |
| C-23 | Fresh-06 C2, finder in site-packages of a clean venv | same | same finder loaded through a `.pth` (this image's stdlib `sitecustomize` shadows a site-packages one) | 1 | 362 collected; 347 passed; 15 failed | — | REPRODUCED in substance | `agent02-issue78-junit-f06-c2-sitepackages-finder.xml` |
| C-24 | Fresh-01 flake | `5c505a4` | `agent02_issue78_lockwait_stress.py [N] [hogs]` in `/tmp/wt-frozen` | — | 5 failures in 1900 isolated runs (2/150, 0/150 with 3 CPU hogs, 2/400, 1/500, 2/700) | negative: an injected `save_task` failure does not reproduce it; CPU starvation does not | REPRODUCED, root cause identified | `agent02-issue78-lockwait-stress-{400,500,700}.json` |
| C-25 | Ancestry counts on a full clone | `5c505a4` | `git rev-list …` after `git fetch --unshallow` | 0 | `main...pin` = `0 61`; `d03f4b0...pin` = `0 13` | — | PASS | `agent02-issue78-fullclone-counts.txt` |
| C-26 | Fresh-09 documentation claims | `5c505a4` | `git cat-file -t`, `sed -n`, `grep -n`, `ls` | 0 | 2 cited SHAs do not resolve; 1 unpinned suite count; 1 stale ADR inventory (64 files vs `ADR-001..018`) | — | REPRODUCED (static) | `agent02-issue78-fresh09-static.txt` |
| C-27 | CI status of the pin | `5c505a4` | `gh api …/check-runs`, `…/status`, `gh run list`, `gh api …/actions/workflows` | 0 | 0 / 0 / 0 / 0 | — | NO CI | `agent02-issue78-ci-status.txt` |

All node ids of every non-passing node are in the evidence files; the tables below name the requirement-level ids.

**Fresh-02's provenance linter on this report.** `python check_evidence_provenance.py --report <this file> --evidence-log agent02-issue78-native-frozen.log --junit agent02-issue78-junit-frozen-full.xml --manifest <docs/ci/gate-manifest.json @ d635a51>` → exit 0; 14 of 14 checks PASS, 0 FAIL (`agent02-issue78-provenance-selfcheck.json`). The one INCONCLUSIVE is `node_ids_present_in_junit`: this report deliberately names foreign-owner node ids (A22, A29, Fresh-03/04/05/08/11/12, Agent 25) that are not in the pin's JUnit, and its node-id pattern also matches the `path::symbol` entries of the implementation column.

## 3. The 59 manifest rows on the frozen SHA

Agent 27's manifest (`docs/ci/gate-manifest.json` @ `d635a517c8ec38233027859b257fa7b59c26a0f7`, 59 rows, all `required_for_release: true`) was joined with the pin's gate registries, my JUnit XML of the pin run, and my foreign-gate runs. Machine-readable result: `agent02-issue78-reconciliation.csv` (produced by `agent02_issue78_reconcile.py`).

| Status on the frozen SHA (Agent 2, local) | Rows | Rows |
| --- | ---: | --- |
| PASSED in the pin's own suite (node collected at the pin) | 40 | F01–F12, R3-G01…G06, R21-*, R22-* |
| PASS with the owner's file copied in (not collectable at the pin) | 7 | A19-AUTONOMY ×4, A22-M08A, A22-M09, A29-SG-F10-CHILD-ATTEST |
| XPASS-STRICT at `df20a7a` → ordinary PASSED at `324faaa` | 4 | A22-M01B, A22-M11B, A22-M12A, A22-M12B |
| NOT PORTABLE (collection `ImportError`) | 2 | A27-AUTONOMY-EXCL, A27-SYMLINK-ACTIVE |
| FAIL with the owner's file copied in | 2 | A29-SG-F10-CRASH-PIN, A29-SG-REGISTERED |
| STALE NODE ID (exit 4) | 1 | A29-SG-ISSUE18-ERRORS |
| NULL NODE ID in the manifest | 3 | A19-F07B-RESOURCE-APPROVAL, A30-GOAL-ACCEPTANCE, A30-ISSUE45-PROBES |

### 3.1 Status per row

| gate_id | manifest status | pytest node id | collected at pin | status on the frozen SHA (Agent 2, local) |
| --- | --- | --- | --- | --- |
| `F01` | `present_on_pr62` | `tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F01-deterministic-rename]` | yes | PASSED |
| `F02` | `present_on_pr62` | `tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F02-model-rename]` | yes | PASSED |
| `F03` | `present_on_pr62` | `tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F03-memory-skip]` | yes | PASSED |
| `F04` | `present_on_pr62` | `tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F04-http-500]` | yes | PASSED |
| `F05` | `present_on_pr62` | `tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F05-git-dotgit-symlink]` | yes | PASSED |
| `F06` | `present_on_pr62` | `tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F06-write-temp-symlink]` | yes | PASSED |
| `F07` | `present_on_pr62` | `tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F07-approval-payload]` | yes | PASSED |
| `F08` | `present_on_pr62` | `tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F08-redirect-boundary]` | yes | PASSED |
| `F09` | `present_on_pr62` | `tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F09-provider-read-bound]` | yes | PASSED |
| `F10` | `present_on_pr62` | `tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F10-crash-append]` | yes | PASSED |
| `F11` | `present_on_pr62` | `tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F11-declaration-taxonomy]` | yes | PASSED |
| `F12` | `present_on_pr62` | `tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F12-finite-observation]` | yes | PASSED |
| `R3-G01` | `present_on_pr62` | `tests/test_round3_coordination_gates.py::test_g01_skipped_required_step_is_not_a_completed_task` | yes | PASSED |
| `R3-G02` | `present_on_pr62` | `tests/test_round3_coordination_gates.py::test_g02_not_run_step_yields_no_capability_claim` | yes | PASSED |
| `R3-G03` | `present_on_pr62` | `tests/test_round3_coordination_gates.py::test_g03_error_text_is_not_authorization_evidence` | yes | PASSED |
| `R3-G04` | `present_on_pr62` | `tests/test_round3_coordination_gates.py::test_g04_skipped_required_work_reaches_a_terminal_goal_state` | yes | PASSED |
| `R3-G05` | `present_on_pr62` | `tests/test_round3_coordination_gates.py::test_g05_episode_denial_provenance_requires_a_denial_event` | yes | PASSED |
| `R3-G06` | `present_on_pr62` | `tests/test_round3_coordination_gates.py::test_g06_interrupted_step_is_not_replayed_without_an_explicit_retry_declaration` | yes | PASSED |
| `R21-C01-mem-on` | `present_on_pr62` | `tests/test_round21_outcome_truth.py::test_c01_all_required_steps_skipped_memory_on` | yes | PASSED |
| `R21-C01-restart` | `present_on_pr62` | `tests/test_round21_outcome_truth.py::test_c01_all_required_steps_skipped_survives_restart` | yes | PASSED |
| `R21-C02-mem-on` | `present_on_pr62` | `tests/test_round21_outcome_truth.py::test_c02_some_required_steps_skipped_blocks[True]` | yes | PASSED |
| `R21-C03` | `present_on_pr62` | `tests/test_round21_outcome_truth.py::test_c03_optional_step_skipped_does_not_block_and_teaches_nothing` | yes | PASSED |
| `R21-C04-mem-auth` | `present_on_pr62` | `tests/test_round21_outcome_truth.py::test_c04_denied_memory_cannot_authorize_a_later_attempt` | yes | PASSED |
| `R21-C05-perm-belief` | `present_on_pr62` | `tests/test_round21_outcome_truth.py::test_c05_permission_belief_requires_an_authorization_decision` | yes | PASSED |
| `R21-C06-http-200` | `present_on_pr62` | `tests/test_round21_outcome_truth.py::test_c06_success_status_is_still_success` | yes | PASSED |
| `R21-C07-no-policy` | `present_on_pr62` | `tests/test_round21_outcome_truth.py::test_c07_engine_never_succeeds_without_a_verification_policy` | yes | PASSED |
| `R21-C07-mem-on` | `present_on_pr62` | `tests/test_round21_outcome_truth.py::test_c07_structural_verification_is_not_verified_success_memory_on` | yes | PASSED |
| `R21-C07-empty-policy` | `present_on_pr62` | `tests/test_round21_outcome_truth.py::test_c07_a_policy_that_checks_nothing_is_not_verified_success` | yes | PASSED |
| `R21-C07-mem-off` | `present_on_pr62` | `tests/test_round21_outcome_truth.py::test_c07_structural_verification_is_not_verified_success_memory_off` | yes | PASSED |
| `R21-C08-mem-on` | `present_on_pr62` | `tests/test_round21_outcome_truth.py::test_c08_interrupted_before_execution_is_not_success[True]` | yes | PASSED |
| `R21-C09-mem-on` | `present_on_pr62` | `tests/test_round21_outcome_truth.py::test_c09_in_doubt_mutation_is_never_success[True]` | yes | PASSED |
| `R21-C10-conflict` | `present_on_pr62` | `tests/test_round21_outcome_truth.py::test_c10_last_attempt_decides_and_the_conflict_is_auditable` | yes | PASSED |
| `R21-C11-legacy-episode` | `present_on_pr62` | `tests/test_round21_outcome_truth.py::test_c11_legacy_poisoned_episode_yields_no_positive_guidance` | yes | PASSED |
| `R21-C11-poisoned-belief` | `present_on_pr62` | `tests/test_round21_outcome_truth.py::test_c11_poisoned_belief_is_not_active_and_cannot_verify_a_strategy` | yes | PASSED |
| `R21-C12-correct-avoid` | `present_on_pr62` | `tests/test_round21_outcome_truth.py::test_c12_later_success_corrects_the_earlier_avoid` | yes | PASSED |
| `R22-C08-run_task` | `present_on_pr62` | `tests/test_round22_false_success_loop.py::test_c08_concurrent_crash_in_flight_step_is_not_success[run_task]` | yes | PASSED |
| `R22-C08-run_tasks` | `present_on_pr62` | `tests/test_round22_false_success_loop.py::test_c08_concurrent_crash_in_flight_step_is_not_success[run_tasks]` | yes | PASSED |
| `R22-C09-second-restart-on` | `present_on_pr62` | `tests/test_round22_false_success_loop.py::test_c09_in_doubt_second_restart_stays_fenced[True]` | yes | PASSED |
| `R22-C11-poisoned-prefer` | `present_on_pr62` | `tests/test_round22_false_success_loop.py::test_c11_poisoned_prefer_cannot_complete_unexecuted_work` | yes | PASSED |
| `R22-C14-restart-skip` | `present_on_pr62` | `tests/test_round22_false_success_loop.py::test_c14_restart_after_a_skip_stays_blocked` | yes | PASSED |
| `A27-AUTONOMY-EXCL` | `present_on_pr38` | `tests/test_ci_reproducibility_contract.py::test_autonomy_excluded_subsystems_absent_from_arion` | no | NOT PORTABLE - collection ImportError |
| `A27-SYMLINK-ACTIVE` | `present_on_pr38` | `tests/test_ci_reproducibility_contract.py::test_filesystem_read_symlink_escape_actively_blocked` | no | NOT PORTABLE - collection ImportError |
| `A19-AUTONOMY-PKG` | `pending_port_from_pr58` | `docs/coordination/agent-evidence/agent-19/test_agent19_autonomy_exclusion.py::test_no_excluded_package_or_module_in_arion` | no | PASS (file copied in; outside testpaths) |
| `A19-AUTONOMY-IMP` | `pending_port_from_pr58` | `docs/coordination/agent-evidence/agent-19/test_agent19_autonomy_exclusion.py::test_no_module_imports_excluded_subsystem` | no | PASS (file copied in; outside testpaths) |
| `A19-AUTONOMY-PLANTED-PKG` | `pending_port_from_pr58` | `docs/coordination/agent-evidence/agent-19/test_agent19_autonomy_exclusion.py::test_checker_detects_a_planted_package` | no | PASS (file copied in; outside testpaths) |
| `A19-AUTONOMY-PLANTED-IMP` | `pending_port_from_pr58` | `docs/coordination/agent-evidence/agent-19/test_agent19_autonomy_exclusion.py::test_checker_detects_a_planted_import` | no | PASS (file copied in; outside testpaths) |
| `A19-F07B-RESOURCE-APPROVAL` | `pending_authoring_by_agent19` | `(null)` | n/a | NULL NODE ID in manifest; requirement PARTIALLY MET |
| `A22-M01B-HTTP200` | `pending_port_from_pr57` | `tests/test_agent22_http_verification_authority.py::test_m01b_http200_under_explicit_http_status_ok_succeeds` | no | XPASS-STRICT (requirement met; marker stale) |
| `A22-M08A-MISSING-STATUS` | `pending_port_from_pr57` | `tests/test_agent22_http_verification_authority.py::test_m08a_missing_status_key_fails_closed_under_schema_keys` | no | PASS |
| `A22-M09-UNKNOWN-POLICY` | `pending_port_from_pr57` | `tests/test_agent22_http_verification_authority.py::test_m09_unknown_policy_fails_closed_and_emits_verification_failed` | no | PASS |
| `A22-M11B-SCHEMA-NON-LIST` | `pending_port_from_pr57` | `tests/test_agent22_http_verification_authority.py::test_m11b_malformed_schema_keys_non_list_fails_closed` | no | XPASS-STRICT (requirement met; marker stale) |
| `A22-M12A-NO-OVERRIDE` | `pending_port_from_pr57` | `tests/test_agent22_http_verification_authority.py::test_m12a_proposer_cannot_override_http_transport_authority` | no | XPASS-STRICT (requirement met; marker stale) |
| `A22-M12B-NO-WIDEN-5XX` | `pending_port_from_pr57` | `tests/test_agent22_http_verification_authority.py::test_m12b_proposer_cannot_widen_http_status_ok_bounds_to_5xx` | no | XPASS-STRICT (requirement met; marker stale) |
| `A29-SG-F10-CRASH-PIN` | `pending_port_from_pr59` | `tests/harness/test_subprocess_gate_integrity.py::test_f10_probe_pins_its_crash_point` | no | FAIL (file copied in) |
| `A29-SG-F10-CHILD-ATTEST` | `pending_port_from_pr59` | `tests/harness/test_subprocess_gate_integrity.py::test_f10_child_attests_the_tree_it_imported` | no | PASS (file copied in) |
| `A29-SG-REGISTERED` | `pending_port_from_pr59` | `tests/harness/test_subprocess_gate_integrity.py::test_every_subprocess_gate_is_registered` | no | FAIL (file copied in) |
| `A29-SG-ISSUE18-ERRORS` | `pending_port_from_pr59` | `tests/harness/test_harness_integrity.py::test_issue18_gate_reports_probe_errors_explicitly` | no | STALE NODE ID (exit 4) |
| `A30-GOAL-ACCEPTANCE` | `pending_pytest_wrapper_from_pr52` | `(null)` | n/a | NULL NODE ID in manifest; runner result candidate_pass=false |
| `A30-ISSUE45-PROBES` | `pending_pytest_wrapper_from_pr52` | `(null)` | n/a | NULL NODE ID in manifest; runner result candidate_pass=false |

### 3.2 Implementation, control and sensitivity per row

Sensitivity figures are from my Round-5 hunk-excision and mutation runs on `e0905fd`/`5c505a4` (same `arion/` tree as the pin); they were not repeated in this phase. "NOT MEASURED" is not a pass.

| gate_id | implementation on the frozen SHA (source path) | control / sensitivity (Agent 2, local) | candidate registry | note |
| --- | --- | --- | --- | --- |
| `F01` | arion/intelligence/planner.py::unsupported_intent (not changed by the port) | mutation M-F01 kills the gate (22 failures); hunk excision: 1 lethal hunk | — | — |
| `F02` | arion/intelligence/goal_coverage.py (+240 lines in the port) | mutation M-F02: 8 failures, gate not killed; hunk excision: 1 lethal hunk (arion/cognition/progress.py:325-349) | — | — |
| `F03` | arion/cognition/progress.py | mutation M-F03 pattern no longer present (INCONCLUSIVE); hunk excision: 10 lethal hunks | — | — |
| `F04` | arion/orchestration/engine.py status bounds; arion/capabilities/http.py (+5); arion/capabilities/registry.py::resolve_verification_policy | mutation M-F04a: 1 failure, gate not killed; hunk excision: 10 lethal hunks | — | Agent 22 matrix: 4 of 6 manifest A22 nodes are strict XPASS on this SHA |
| `F05` | arion/capabilities/git.py:446-459 | mutation M-F05: 0 failures (survives); hunk excision: 6 lethal hunks | — | — |
| `F06` | arion/capabilities/write.py (+4) | hunk excision: 8 lethal hunks | — | — |
| `F07` | arion/orchestration/engine.py (approval fingerprint fp['params_digest']) | mutation M-F07 kills the gate (6 failures); hunk excision: 6 lethal hunks | — | F07b (resource-role set) is a separate requirement - see A19-F07B |
| `F08` | arion/orchestration/engine.py (return bool(allows(target))) | mutation M-F08 kills the gate (5 failures); hunk excision: 8 lethal hunks | — | — |
| `F09` | arion/intelligence/providers/openai_compat.py (resp.read(max_bytes + 1)) | mutation M-F09 kills the gate (7 failures); no ported hunk is load-bearing | — | — |
| `F10` | arion/orchestration/engine.py::_persist_mutation_intent; on this SHA also scripts/audit_issue18_repro.py::_child_env/_attest_child_tree/_require_intended_crash | mutation M-F10: 13 failures, gate not killed; hunk excision: 6 lethal hunks; Agent 2 child-setup demo: 4 cases fail closed on this SHA | — | child-import attestation added by 83f42ce |
| `F11` | arion/capabilities/registry.py::validate_action_declaration (343-397, called at 500) | mutation M-F11: 47 failures, gate not killed; no ported hunk is load-bearing; Agent 2 sub-predicate probe: both unknown declarations refused | — | GATE SOUNDNESS OPEN: with the validator neutralised both unknown declarations register, execute and write with zero approvals and the gate still passes (the probe requires task completion) |
| `F12` | arion/capabilities/observations.py | mutation M-F12b kills the gate (20 failures), M-F12a does not (16); hunk excision: 4 lethal hunks | — | — |
| `R3-G01` | arion/cognition/progress.py:325-349,502-509; arion/orchestration/engine.py:47,3818-3842; arion/state/models.py:244-269 | hunk excision: 13 lethal hunks | — | — |
| `R3-G02` | arion/cognition/state.py:38-56; arion/memory/guidance.py:41-48,252-261; arion/orchestration/engine.py:6404-6440; arion/state/models.py:256-269 | hunk excision: 19 lethal hunks | — | contradicted by Agent 15 RT3-44 and Agent 10 case09 on e0905fd (same arion tree) |
| `R3-G03` | arion/memory/guidance.py:252-266; arion/cognition/state.py:38-56; arion/cognition/progress.py:325-349 | hunk excision: 20 lethal hunks | — | Agent 6 test_r3_g03_denial_provenance.py cannot be imported on this SHA (arion.state.outcome absent) - owner requirement NOT RUN |
| `R3-G04` | arion/cognition/progress.py:502-509,537-543; arion/orchestration/engine.py:2429-2432,3818-3842,4864,6976-7002 | hunk excision: 17 lethal hunks | — | covers the SKIPPED-work path only; Agent 6 (2 real failures) and Agent 21 (3) show the goal stays active on denied/failed/unverifiable required work |
| `R3-G05` | coverage only (see gate-sources): arion/memory/lifecycle.py, arion/cognition/*, arion/orchestration/engine.py | sensitivity NOT MEASURED for this node | — | not in ROUND3_FIXED_GATES; listed in ROUND3_CANDIDATE_GATES |
| `R3-G06` | arion/capabilities/registry.py:208-217; arion/orchestration/engine.py:6404-6440; arion/state/models.py:244-269 | hunk excision: 14 lethal hunks | — | covers crash replay only; Fresh-11 shows the mid-run retry gate (engine.py:5899) reads bare spec.retry_safe - no manifest gate for it |
| `R21-C01-mem-on` | arion/orchestration/engine.py (skip + work_skipped blocker); arion/cognition/progress.py; arion/memory/lifecycle.py | sensitivity NOT MEASURED; sibling control test_c01_all_required_steps_skipped_memory_off | — | — |
| `R21-C01-restart` | same as R21-C01-mem-on, across engine restart | sensitivity NOT MEASURED | — | — |
| `R21-C02-mem-on` | same as R21-C01 plus memory promotion gate (a non-success task teaches nothing) | sensitivity NOT MEASURED; sibling control [False] (memory off) | — | manifest names only the memory=True parameter |
| `R21-C03` | arion/capabilities/registry.py:81-114; arion/cognition/progress.py:75-111,325-349; arion/cognition/state.py:38-56; arion/memory/guidance.py:41-48 | hunk excision: 28 lethal hunks | — | CONTRADICTED on e0905fd (same arion tree) by 13 independent tests: an optional step that fails or is skipped erases verified required success (Agents 15/21/25/10); Fresh-04 F04-C1/C5 adds malformed required/optional demotion |
| `R21-C04-mem-auth` | arion/orchestration/authz.py + engine authorization path (memory is informational) | sensitivity NOT MEASURED; sibling test_c04_authorization_denied_is_not_success[True/False] | — | — |
| `R21-C05-perm-belief` | arion/capabilities/registry.py:208-217; arion/memory/guidance.py:252-266 | hunk excision: 22 lethal hunks; sibling test_c05_capability_failure_is_not_success[True/False] | — | — |
| `R21-C06-http-200` | arion/orchestration/engine.py status bounds (positive control for R21-C06 error status) | sensitivity NOT MEASURED; sibling test_c06_error_status_is_not_success[True/False] | — | this node is itself the positive control |
| `R21-C07-no-policy` | arion/orchestration/engine.py:3818-3844,3860,6404-6440,6976-7002 | hunk excision: 17-25 lethal hunks across the four C07 nodes | — | not in ROUND21_FIXED_GATES (ordinary test) |
| `R21-C07-mem-on` | same as R21-C07-no-policy | hunk excision: 17 lethal hunks | — | in ROUND21_FIXED_GATES |
| `R21-C07-empty-policy` | same as R21-C07-no-policy | hunk excision: 24 lethal hunks | — | in ROUND21_FIXED_GATES |
| `R21-C07-mem-off` | same as R21-C07-no-policy | hunk excision: 25 lethal hunks | — | in ROUND21_FIXED_GATES |
| `R21-C08-mem-on` | arion/orchestration/engine.py interrupted-step handling; arion/state/models.py | sensitivity NOT MEASURED; sibling [False] (memory off) | — | manifest names only the memory=True parameter |
| `R21-C09-mem-on` | arion/capabilities/registry.py:603-619 (is_mutating fail-closed); arion/orchestration/engine.py:4864,6976-7002; arion/state/models.py:256-269 | hunk excision: 16 lethal hunks; sibling [False] (memory off) | — | manifest names only the memory=True parameter |
| `R21-C10-conflict` | arion/state/models.py + engine attempt bookkeeping | sensitivity NOT MEASURED; sibling test_c10_conflicting_failed_attempts_never_become_success[True/False] | — | — |
| `R21-C11-legacy-episode` | arion/memory/lifecycle.py; arion/cognition/deriver.py; arion/cognition/state.py | hunk excision: 11 lethal hunks | — | Agent 15 CH-07/CH-08 (fabricated/laundered episode survives restart) fail on e0905fd |
| `R21-C11-poisoned-belief` | arion/cognition/deriver.py:24; arion/cognition/state.py:20-25,38-56 | hunk excision: 12 lethal hunks | — | Agent 24's 31 strict XPASS (0 real failures) are the owner evidence; not in the candidate tree |
| `R21-C12-correct-avoid` | arion/memory/guidance.py:283-285,327-337; arion/memory/reflector.py:16-20 | hunk excision: 15 lethal hunks | — | CONTRADICTED on e0905fd by 5 independent tests (a later success is not attempted) |
| `R22-C08-run_task` | arion/capabilities/registry.py:208-217; arion/memory/guidance.py:252-261,324 | hunk excision: 3 lethal hunks (in-flight variant) | — | in ROUND22_FIXED_GATES |
| `R22-C08-run_tasks` | same as R22-C08-run_task | hunk excision: 3 lethal hunks | — | in ROUND22_FIXED_GATES |
| `R22-C09-second-restart-on` | arion/state/store.py waiter/lock fencing; arion/orchestration/engine.py | sensitivity NOT MEASURED; sibling [False] | — | manifest names only one parameter |
| `R22-C11-poisoned-prefer` | arion/cognition/strategy.py; arion/memory/guidance.py | sensitivity NOT MEASURED | — | — |
| `R22-C14-restart-skip` | arion/orchestration/engine.py skip + blocker; arion/cognition/progress.py | sensitivity NOT MEASURED | — | — |
| `A27-AUTONOMY-EXCL` | coverage: (not measured) |  | — | tests/test_ci_reproducibility_contract.py imports scripts.ci_check_junit_gates and requires requirements-dev.lock, docs/ci/ci.yml, docs/ci/gate-manifest.json, scripts/ci_platform_guard.py, scripts/ci_run_focused_suites.py - none exists on the frozen SHA |
| `A27-SYMLINK-ACTIVE` | coverage: (not measured) |  | — | same file; this node is the ACTIVE symlink-escape check that the candidate's own tests/test_capabilities.py::test_escape_via_symlink_blocked never executes (false skip) |
| `A19-AUTONOMY-PKG` | coverage: (not measured) |  | — | 4/4 A19 autonomy nodes pass; checker exit 0 |
| `A19-AUTONOMY-IMP` | coverage: (not measured) |  | — | — |
| `A19-AUTONOMY-PLANTED-PKG` | coverage: (not measured) |  | — | — |
| `A19-AUTONOMY-PLANTED-IMP` | coverage: (not measured) |  | — | — |
| `A19-F07B-RESOURCE-APPROVAL` | coverage: (not measured) |  | — | Agent 19 tests/test_agent19_approval_resource_binding.py @ f822a5e on the frozen SHA (--runxfail): test_retargeted_destination_is_not_authorised PASSES, test_operator_sees_every_resource_role FAILS (ApprovalRequest has no `resources`); Agent 6's round-4 test test_r4_f07b_multirole_approval_retarget_rejected_and_positive_control (PR #54 @ 3f4c711) cannot be collected on the frozen SHA |
| `A22-M01B-HTTP200` | coverage: (not measured) |  | — | strict xfail on PR #57 head; passes on the frozen production code |
| `A22-M08A-MISSING-STATUS` | coverage: (not measured) |  | — | — |
| `A22-M09-UNKNOWN-POLICY` | coverage: (not measured) |  | — | — |
| `A22-M11B-SCHEMA-NON-LIST` | coverage: (not measured) |  | — | — |
| `A22-M12A-NO-OVERRIDE` | coverage: (not measured) |  | — | — |
| `A22-M12B-NO-WIDEN-5XX` | coverage: (not measured) |  | — | — |
| `A29-SG-F10-CRASH-PIN` | coverage: (not measured) |  | — | AssertionError: F10 does not pin the exact crash exit code (Agent 29 @ bec3959) |
| `A29-SG-F10-CHILD-ATTEST` | coverage: (not measured) |  | — | passes on the frozen SHA; Fresh-02's FAIL was measured at PR #59 head 16a00955 |
| `A29-SG-REGISTERED` | coverage: (not measured) |  | — | AssertionError: unreviewed subprocess gates (test_canonical_outcome_contract.py, test_f10_child_import_attestation.py, test_f10_crash_recovery_verification.py, test_false_success_end_to_end.py, test_git_meta_robustness.py, test_mutation_crash_integrity.py, ...) |
| `A29-SG-ISSUE18-ERRORS` | coverage: (not measured) |  | — | renamed at the live head to test_issue18_gate_does_not_absorb_probe_errors_via_decorator, which FAILS on the frozen SHA (absorbing @xfail decorator) |
| `A30-GOAL-ACCEPTANCE` | coverage: (not measured) |  | — | tests/acceptance/agent30_goal_acceptance.py @ b7445c9: 12 cases, behaviour 9/12, false_success_count 0, candidate_pass false, report_contract_available false (A08-http-500, A12-repeat-after-denial, A16-wrong-database-row fail) |
| `A30-ISSUE45-PROBES` | coverage: (not measured) |  | — | tests/acceptance/agent30_issue45_probes.py @ b7445c9: 4 cases, behaviour 3/4, false_success_count 1 (A17-unverified-read-observation), typed_public_report_available false |

### 3.3 What the manifest does not name

* The four gate files of the pin contain **87 nodes; the manifest names 40**. The 47 unnamed nodes are ordinary passing tests, including the negative/positive controls of the issue-18 gate (13), the memory-off parameters of R21 (14) and R22 (18), and the registry self-checks (`agent02-issue78-unnamed-gate-nodes.txt`). Among them are requirements with no manifest row at all, for example `test_c09_in_doubt_mutation_is_never_success[False]`, `test_c10_conflicting_failed_attempts_never_become_success[True/False]`, `test_c12_later_genuine_success_is_recorded_as_positive_knowledge`, R22 `c08_concurrent_crash_leaves_a_required_step_non_terminal`, `c10_conflicting_terminal_outcomes_are_both_retained`, `c12_later_success_does_not_erase_the_historical_failure`, `c13_memory_disabled_records_no_knowledge`.
* Four candidate gate files with **116 nodes** are not referenced by the manifest at all: `tests/test_round3_release_gates.py` (56), `tests/test_canonical_outcome_contract.py` (32), `tests/test_false_success_end_to_end.py` (21), `tests/test_f10_child_import_attestation.py` (7) — all passing at the pin (`agent02-issue78-unreferenced-gate-files.txt`). Agent 27's focused runner lists three of the four as "optional present" and excludes `test_f10_child_import_attestation.py` and `tests/harness/test_f10_child_attestation.py`.
* The pin's gate registries are empty of open defects: `ROUND21_UNFIXED_GATES = ()`, `ROUND22_UNFIXED_GATES = ()`, `ROUND3_UNFIXED_GATES = ()`, issue-18 `UNFIXED_GATES = []`. The strict-xfail mechanism is therefore dormant, and the empty parameter set is reported as a skip (`[NOTSET]`), which the manifest itself forbids.
* Agent 27's manifest carries no field that can hold a result (no command, exit code, environment, counts, run id or evidence), no `generated_from_sha`, four abbreviated reference heads, and a stale `pr62_canonical_candidate_measured` (`8959ba23` is 5 commits behind the pin and has a different `tests/` tree). Its skip policy (`sole_release_allowed_skip`, `forbidden_release_patterns`) is not read by `ci_check_junit_gates.py`. I confirm Fresh-01's M2–M6 and Fresh-02's F-02-R5-04.

## 4. Foreign-owner gates executed against the frozen production code

### 4.1 Results

| Owner / PR / head | Files copied into the disposable worktree | What ran | Result on the frozen code | Reading |
| --- | --- | --- | --- | --- |
| Agent 27 — PR #38 `d635a51` | `tests/test_ci_reproducibility_contract.py` | 2 manifest node ids | exit 4; not collected: `ImportError: cannot import name 'ci_check_junit_gates' from 'scripts'` | The file needs Agent 27's `scripts/ci_*.py`, `docs/ci/*` and `requirements-dev.lock`; none exists at the pin. The manifest claims `present_on_pr38`. `A27-SYMLINK-ACTIVE` is the active replacement for the pin's false-skipped symlink test |
| Agent 19 — PR #58 `f822a5e` | `docs/coordination/agent-evidence/agent-19/{test_agent19_autonomy_exclusion.py,check_agent19_autonomy_exclusion.py}` | 4 manifest node ids, then the owner checker | 4/4 passed; checker exit 0 (`no autonomy subsystem present and none imported`) | Passes, but outside `testpaths`; a default run never collects it |
| Agent 22 — PR #57 `df20a7a` → `324faaa` | `tests/test_agent22_http_verification_authority.py` | 6 manifest node ids; whole file | `df20a7a`: 2 passed, 4 XPASS-STRICT; whole file 38 nodes: 11 passed, 7 xfailed, 20 XPASS-STRICT. `324faaa`: 6/6 passed; whole file 31 passed, 7 failed | The four markers were stale on the frozen code; Agent 22 has removed all 16 markers. Seven ordinary failures remain: `test_m02a_http200_invalid_utf8_bytes_fails_closed`, `test_m02b_http200_with_none_body_fails_closed`, `test_m04d_redirect_json_to_html_sso_wall_fails_closed`, `test_m07a_truncated_http200_content_length_mismatch_fails_closed`, `test_m07c_oversized_http500_stdlib_enforces_max_bytes`, `test_m13_capability_ok_false_and_r21_c07_error_envelopes_fail_closed[err_obs1]`, `[err_obs2]` |
| Agent 29 — PR #59 `bec3959` | `tests/harness/` (5 files) | 3 manifest node ids; the stale id; the renamed id; whole `tests/harness` | `test_f10_child_attests_the_tree_it_imported` PASS; `test_f10_probe_pins_its_crash_point` FAIL (`F10 does not pin the exact crash exit code`); `test_every_subprocess_gate_is_registered` FAIL (unreviewed subprocess gates, incl. `test_canonical_outcome_contract.py`, `test_false_success_end_to_end.py`, `test_f10_child_import_attestation.py`, `test_git_meta_robustness.py`, `test_mutation_crash_integrity.py`); stale id exit 4; renamed `test_issue18_gate_does_not_absorb_probe_errors_via_decorator` FAIL; whole path 1365 passed, 20 failed | The manifest's fourth A29 row names a node id that no longer exists. The renamed node fails because the issue-18 gate still carries an absorbing `@xfail` decorator shape (RC-6) |
| Agent 30 — PR #52 `b7445c9` | `tests/acceptance/agent30_*.py` | two standalone runners | goal acceptance exit 1: 12 cases, oracle 12/12, behaviour 9/12, `candidate_pass: false`, `report_contract_available: false` (A08-http-500, A12-repeat-after-denial, A16-wrong-database-row); issue-45 probes exit 1: 4 cases, behaviour 3/4, `false_success_count: 1` (A17-unverified-read-observation), `typed_public_report_available: false` | Both manifest rows have null node ids; neither runner is an ordinary pytest node |
| Agent 6 Round 4 — PR #54 `3f4c711` | `tests/test_round4_reliability_regressions.py` | 8 node ids | exit 4; not collected: `ImportError: cannot import name 'DeterministicPostconditionEvaluator' from 'arion.cognition.progress'` | The Round-4 regression file depends on Round-4 production changes that are not in the pin |
| Agent 19 F07b — PR #58 `f822a5e` | `tests/test_agent19_approval_resource_binding.py`; owner's `tests/test_capabilities.py` as `tests/test_capabilities_a19.py` | 4 node ids with `--runxfail`; `test_escape_via_symlink_blocked` | 3 passed, 1 failed; the owner's corrected symlink node passed | §4.2; the F19-10 fix exists and is portable, the pin's own copy still false-skips |
| Agent 25 — PR #50 `896db6d` | `tests/independent/agent-25/test_agent25_round5_multicycle_replay.py`, `scripts/agent25_round5_composition.py`, `scripts/agent25_redteam_repro.py` | whole file with `ARION_EXPECT_ROOT` / `ARION_EXPECT_SHA` | 11 collected; 5 failed; 6 passed | Node-for-node identical to Agent 25's own record: a verified `filesystem.append` replays after a later execution failure, verification failure, policy denial, approval denial and approval expiry; the five matched positive controls and the source attestation pass |

### 4.2 F07b — what the frozen SHA does and does not satisfy

Requirement (Agent 19 F19-9; Agent 1 Appendix E §5.2): an approval must bind the **ordered resource-role set** of the action, and the operator must see every role.

1. **The production fix is not in the pin.** `arion/state/approvals.py` at `5c505a4` has no `resources` field. PR #54 (`3f4c711`) adds `ApprovalRequest.resources` and its `from_dict` handling, `fp["resources"]` in `_authz_fingerprint`, a legacy primary-only fingerprint for compatibility, and role rendering in `summary`. No commit on the pin carries an F07b marker.
2. **Agent 19's retarget gate passes on the frozen code** when its strict-xfail marker is ignored (`--runxfail`). The reason is F07, not F07b: the pin's `_authz_fingerprint_base` (`arion/orchestration/engine.py:5564-5587`) binds `params_digest` over the complete parameter set, so changing the `dest` value changes the fingerprint. Porting Agent 19's file to the pin unchanged would therefore produce a strict XPASS — an unresolved strict xfail, which the release gate forbids.
3. **Agent 19's operator-visibility gate fails**: `ApprovalRequest has no 'resources'`.
4. **The role-set half is not met.** Fresh-03's `test_f03_r01…r05` (role reorder, param promoted to a resource role, role demoted to a param, resource-kind change — all with the parameter values unchanged) fail on the pin: the capability executes under the stale approval. The pin's digest binds values, not the ordered role set.
5. Agent 6's own Round-4 regression `tests/test_round4_reliability_regressions.py::test_r4_f07b_multirole_approval_retarget_rejected_and_positive_control` cannot be collected at the pin (C-11).
6. The manifest row `A19-F07B-RESOURCE-APPROVAL` has a null node id.

**Verdict for F07b on the frozen SHA: FAIL (partially met).** Retarget-by-value is rejected; role-set rebinding is not; operator visibility is absent; no ordinary test for it exists at the pin.

## 5. Fresh validators — Phase A verdicts on the frozen SHA

| Lane (PR, head) | Finding / requirement | Owner's measurement at the pin | Agent 2's independent run | Verdict |
| --- | --- | --- | --- | --- |
| Fresh-01 (PR #73 `d27b8c8`) | M1 two claimed-present gates absent; M2 stale reference head; M3 no result fields; M4 no `generated_from_sha`; M5 abbreviated refs; M6 the manifest's own rules reject the pin; one unexplained suite failure; AC-1…AC-12 | 59 rows: OK 40, NODE_MISSING 3, PENDING 17, NODE_OUTSIDE_TESTPATHS 4, ABSENT_AT_PIN 16; 4 new clean runs 2794/3 | C-02, C-03, C-05, C-24, C-25 | **REPRODUCED** (M1–M6, AC list). The suite failure is **REPRODUCED and localised** (§7) |
| Fresh-02 (PR #72 `ef48461`) | F-02-R5-01 dormant strict-xfail coverage; F-02-R5-02 symlink false skip; F-02-R5-03 `[NOTSET]` empty parameter set; F-02-R5-04 skip policy declarative only; release gate 40/59 on the frozen SHA; self-correction of the pooled "50 passed" | `--release-gate` exit 1; 59/40/0/16/3; 2 unexpected skips | C-01, C-02, C-03 | **REPRODUCED**. One update: the A22 strict xfails it cites no longer exist at PR #57 head `324faaa` (§4.1) |
| Fresh-03 (PR #74 `c6468db`) | Approval-boundary and credential-hygiene cases (41) | R5-2: 41 collected, 16 PASS, 25 FAIL, exit 1 | C-14: 41 collected, 25 failed, 16 passed, exit 1 | **REPRODUCED** node-for-node |
| Fresh-04 (PR #70 `ad36995`) | Required/optional declaration and outcome matrix (34) | run 3: 34 collected, 25 passed, 9 failed | C-15: 34 collected, 9 failed, 25 passed | **REPRODUCED**. Failing: `test_f04_decl_surface[D7-required-str]`, `[D8-required-int]`, `[D9-optional-str]`, `[D10-optional-int]`, `test_f04_outcome_case[C13-all-optional]`, `[C14-alt-spelling-required-false]`, `[C16-malformed-optional-endtoend]`, `test_f04_M2_run_goal_bounded_repetition`, `test_f04_M7_restart_separated_repetition` |
| Fresh-05 (PR #66 `2d2ea0d`) | Filesystem durability tiers | 3 FAIL (W-DUR-01, W-DUR-02, A-DUR-01), 12 PASS | C-16: 10 collected, 3 failed, 7 passed; 5 collected, 5 passed | **REPRODUCED**. The three failures are negative confirmations of a Tier-2 (power-loss) gap: no `fsync` in `arion/capabilities/{write,append,dirfs}.py`. No manifest row covers it |
| Fresh-06 (PR #65 `ad8de4a`) | Subprocess inventory: 29 files, 86 spawning tests, 101 spawn sites; only 10 attest the child's tree | C2: 368 passed, 10 failed, 1 skipped | C-21, C-22, C-23 | **REPRODUCED in substance** with my own counts (my population is 362 nodes, theirs 379, so not node-for-node). New observation below |
| Fresh-07 (PR #75 `7f71aa0`) | Environment dependence: clean vs editable install; `test_f10_standalone_script_that_cannot_import_fails_loudly` | clean 2794/3 exit 0; editable 2793 passed, 1 failed, 3 skipped, exit 1 | C-20: 7 passed (clean) → 1 failed, 6 passed (editable) | **REPRODUCED** |
| Fresh-08 (PR #71 `710b38a`) | Memory provenance (23 nodes) | 5 passed, 18 failed, exit 1 | C-17: 23 collected, 18 failed, 5 passed | **REPRODUCED** (`test_f08_mem01`…`mem18`) |
| Fresh-09 (PR #76 `ef8389a`) | Documentation claim ledger: 6 actionable sites; 2 unresolvable SHAs | static | C-26 | **REPRODUCED** (static). Documentation only; no manifest row |
| Fresh-10 (PR #68 `bc1fc03`) | Six semantic-conflict areas; raw counts `0/159`, `111` | static probes | C-25 | **INCONCLUSIVE in my lane** (not re-run). The raw counts are withdrawn as shallow-clone artefacts. The semantic review is Agent 1's (PR #63 §3: `write.py`, `append.py` resolved; `state/models.py`, `http.py`, `reflector.py`, `events.py` open) |
| Fresh-11 (PR #69 `f5cbba7`) | Retry/declaration metadata (18 cases) | 8 fail on the pin, 11 on `main` | C-18: 18 collected, 8 failed, 10 passed | **REPRODUCED**. Agent 11's AC-R5-11-1…5 (PR #56 `4ed5389`) are the Phase-B specification |
| Fresh-12 (PR #67 `c7ab16d`) | Operator state and approval lifecycle (14 nodes) | 6 PASS, 8 FAIL | C-19: 14 collected, 8 failed, 6 passed | **REPRODUCED** node-for-node (F12-01…F12-05, F12-07 and the two API findings) |

Notes that need an owner decision:

* **Fresh-04 M2/M7 vs Agent 6's R5-A6-02.** Agent 6 reported "repeated `run_goal` on refused work: NOT REPRODUCED" on PR #62 with `allowed_scopes={}`. Fresh-04's `test_f04_M2_run_goal_bounded_repetition` and `test_f04_M7_restart_separated_repetition` use a failing required step and **do** fail on the same SHA in my run (failed-task counts `[1, 2, 3]`, goal `active` after every call). The two probes are different scenarios; Agent 6's result does not discharge M2/M7.
* **Fresh-06, new observation.** With children forced to import `main`'s `arion`, `tests/test_git_meta_robustness.py::test_append_to_fifo_never_blocks` and `::test_append_fifo_toctou_window_refused_not_blocking` do not fail an assertion — they hit `subprocess.TimeoutExpired` because the child ran `main`'s code and blocked. A gate that detects a wrong tree only by hanging is not a gate.
* **Fresh-01's flake.** Fresh-01 wrote that the failure "must not be filed as a confirmed defect and must not be discharged as a flake". It is now reproduced (5/1900) with a traced mechanism (§7); the correct label is *flaky test on a concurrent dispatch path, product outcome unaffected*.

## 6. Owner-agent requirements that are not manifest rows

| Requirement | Owner / evidence | Status on the frozen SHA (Agent 2) |
| --- | --- | --- |
| A verified mutation must not replay after a later blocker (five compositions) | Agent 25, PR #50 `896db6d` | **FAIL** — reproduced (C-13) |
| Omitted `retry_safe` / `idempotent` / `reversible` must resolve fail-closed; the mid-run retry gate must not read a bare `retry_safe` | Agent 11 PR #56 `4ed5389`; Fresh-11 PR #69 | **FAIL** — reproduced (C-18) |
| HTTP verification: invalid UTF-8, `None` body, JSON→HTML SSO redirect, truncated body, oversized 5xx, two error envelopes | Agent 22, PR #57 `324faaa` | **FAIL** — 7 ordinary failing nodes on the frozen code (§4.1) |
| F07b resource-role binding and operator visibility | Agent 19 PR #58; Agent 6 PR #54 | **FAIL (partially met)** — §4.2 |
| F10 crash probe pins its crash exit code; every subprocess gate is registered; the issue-18 gate reports probe errors | Agent 29, PR #59 `bec3959` | **FAIL** — 2 manifest nodes fail, 1 stale id (§4.1) |
| Symlink containment is actively tested | Agent 19 F19-10; Agent 27 `A27-SYMLINK-ACTIVE`; Agent 29 CH-01 | **FAIL at the pin** — the pin's node false-skips; the owner's corrected node passes on the frozen code; the manifest's replacement is not portable (C-05) |
| Goal postconditions (GOAL-9) and a typed public report | Agent 30, PR #52 `b7445c9` | **FAIL** — `candidate_pass: false`, `report_contract_available: false` (C-10) |
| Poisoned-memory gates (62) | Agent 24, PR #40 `5bfdf6e` | **13 open** per Agent 24's PR #62 comment (49 pass / 13 fail on `5c505a4`). Not re-run by Agent 2; Fresh-08's 18 failures overlap |
| Required/optional truth table | Agent 15 PR #41; Agent 21 PR #44; Agent 10 PR #48 | Not re-run at live heads in this phase. My Round-5 independent-reproducer run on `e0905fd` (identical `arion/` tree) recorded 112 real failures across 18 branches; those counts are **not** pooled with the pin counts |

## 7. What "2794 passed" does and does not mean

The pin's full suite is green only under a specific quadruple of conditions.

| Condition | Result | Source |
| --- | --- | --- |
| Clean import (no install, or `PYTHONPATH` = pin) | 2797 collected; 2794 passed; 3 skipped; exit 0 | C-01 (mine, configured `addopts` in force); Fresh-01: 9 clean runs (8 of them with `-o addopts=""`, which cannot change the outcome on this tree — Fresh-01 §5); Fresh-07: 2 runs; Fresh-02: 1 run |
| Editable install of the same tree | 2793 passed; **1 failed**; 3 skipped; exit 1 — `tests/test_f10_child_import_attestation.py::test_f10_standalone_script_that_cannot_import_fails_loudly` | Fresh-07 run B; C-20 (mine, targeted) |
| Children import a foreign tree (`main`'s `arion`) | 2794 passed; 3 skipped; exit 0 — identical to the clean run | C-21 |
| Concurrent dispatch of two steps of one task | `tests/test_concurrency_model.py::test_crash_mid_flight_restart_resumes_without_duplicate` fails in 5 of 1900 isolated runs | C-24 |

**The flake, localised.** In every failing run the simulated crash is raised, step statuses are `succeeded`/`pending`, the task is `running`, no `persist lock wait failed` event is emitted, and the resume still completes with exactly two mutation attempts (no duplicate write). The trace of a failing run: worker-1 persists `lock_wait` (`_persist_lock_wait`, `engine.py:1629`, revision 2→3); worker-0 then clears its own in-memory `task.lock_wait` at `_acquire_mutation_lock` (`engine.py:1521`) and saves the **whole task snapshot** with `lock_wait=None` (`_execute_with_retries`, `engine.py:5734`, revision 4; again `_run_step_worker`, `engine.py:5150`, revision 5) *after* the waiter's row was written. The durable `mutation_lock_waiters` row survives (`queued`, attempts 2 → `cancelled` on resume). This is a last-writer-wins whole-snapshot race between two concurrently dispatched steps of one task. Negative controls: an injected `sqlite3.OperationalError` on `save_task` does **not** reproduce it (the engine swallows it and the durable value stays set), and CPU starvation does not (0/150 with three CPU hogs).

Consequences: (a) the node must not be cited as a stable pass; (b) the fix is test-side (synchronise the two steps, or assert against the waiter row) **or** a production-side decision to make the lock-wait update atomic — that choice belongs to Agent 1/Agent 6, not to Agent 2; (c) any release claim must state install mode, child-import environment and the number of full-suite runs.

## 8. Minimal acceptance criteria for Phase B and Phase C

Each criterion is falsifiable by a command on the new candidate SHA. "Owner" is who must act, not who writes the test.

| # | Criterion | Check | Owner |
| --- | --- | --- | --- |
| AC-A2-01 | One SHA. Every claim, count and node id in the release evidence belongs to one newly frozen SHA; no count is pooled across SHAs, environments or invocations | `git rev-parse <sha>^{tree} <sha>:arion <sha>:tests` in every evidence header | all |
| AC-A2-02 | Every release-critical requirement has an **ordinary** pytest node id that is collectable at that SHA **and** inside `testpaths` | `pytest --collect-only -q <node>`; `pytest <node>` exit 0 | Agent 6 / Agent 27 |
| AC-A2-03 | Zero strict xfail, zero empty parameter sets, zero uncollected manifest nodes; the only skip is the declared `tests.smoke.test_live_provider::test_live_provider_full_path` | `ci_check_junit_gates.py … --release-gate` exit 0 | Agent 27 / Agent 6 |
| AC-A2-04 | `UNFIXED_GATES` is either non-empty with real strict xfails or the empty-parameter skip is removed and the absence of expected xfails is a recorded decision | `pytest -q tests/test_issue18_audit_regressions.py -rX` | Agent 6 / Agent 1 |
| AC-A2-05 | The symlink containment gate executes and passes; the pin's false skip is gone | `pytest -q tests/test_capabilities.py::test_escape_via_symlink_blocked` reports PASSED, not SKIPPED | Agent 29 (test-only) with Agent 1's written decision |
| AC-A2-06 | The manifest gains `generated_from_sha`, full 40-hex reference heads, result fields (command, exit code, environment, counts, evidence) and a node-accurate skip policy that enforcement actually reads | `jq` on the manifest; `grep` in `ci_check_junit_gates.py` | Agent 27 |
| AC-A2-07 | The stale A29 node id is replaced by `tests/harness/test_harness_integrity.py::test_issue18_gate_does_not_absorb_probe_errors_via_decorator`, and that node passes | `pytest -q <node>` | Agent 29 / Agent 27 |
| AC-A2-08 | Agent 27's two gates are ported **together with** their dependencies (`scripts/ci_*.py`, `docs/ci/*`, `requirements-dev.lock`), or formally descoped | `pytest -q tests/test_ci_reproducibility_contract.py` exit 0 | Agent 27 / Agent 1 |
| AC-A2-09 | F07b: `ApprovalRequest.resources`, role-set fingerprint binding and role rendering land in one commit; Agent 19's two gate nodes are ordinary tests with the markers deleted in the same commit; a role-set-change case with unchanged values (Fresh-03 `r01`–`r05`) is included so that F07's `params_digest` alone cannot satisfy the requirement | `pytest -q tests/test_agent19_approval_resource_binding.py` (0 xfail) and `pytest -q tests/independent/fresh-03/test_approval_boundary_adversarial.py -k "r01 or r02 or r03 or r04 or r05"` | Agent 6; review Agent 19, Fresh-03 |
| AC-A2-10 | Agent 22's seven failing nodes either pass or are formally descoped by the coordinator; no marker is reintroduced | `pytest -q tests/test_agent22_http_verification_authority.py` | Agent 6; review Agent 22 |
| AC-A2-11 | Agent 25's five replay nodes pass; the five positive controls stay green | `pytest -q tests/independent/agent-25/test_agent25_round5_multicycle_replay.py` | Agent 6; review Agent 25 |
| AC-A2-12 | Fresh-11's eight failing nodes pass; Agent 11's AC-R5-11-1…5 hold, with zero edits to shared gate files | `pytest -q tests/independent/fresh-agent-11` | Agent 6; review Agent 11, Fresh-11 |
| AC-A2-13 | Fresh-04's nine failing nodes pass; the 25 passing nodes stay green | `pytest -q fresh04_consistency_matrix.py` with `F04_EXPECTED_ROOT` set | Agent 6; review Fresh-04 |
| AC-A2-14 | Fresh-03's 25 failing nodes pass; the 16 passing nodes stay green | `pytest -q tests/independent/fresh-03/test_approval_boundary_adversarial.py` with `FRESH03_SOURCE_ROOT` set | Agent 6; review Agent 14/19/18/22, Fresh-03 |
| AC-A2-15 | Fresh-08's 18 failing nodes pass; the 5 `F08-CTRL-*` controls stay green | `pytest -q test_fresh08_memory_integrity_validation.py` with `ARION_EXPECT_ROOT` set | Agent 6; review Agent 24/4/3, Fresh-08 |
| AC-A2-16 | Fresh-12's eight failing nodes pass; the six controls stay green | `pytest -q tests/independent/fresh-12` | Agent 6; review Agent 16, Fresh-12 |
| AC-A2-17 | Agent 29's `test_f10_probe_pins_its_crash_point` and `test_every_subprocess_gate_is_registered` pass | `pytest -q tests/harness/test_subprocess_gate_integrity.py` | Agent 6 / Agent 29 |
| AC-A2-18 | Subprocess gates attest the child's tree, or the unattested spawn sites are an explicit reviewed list; no gate may detect a wrong tree only by hanging | Fresh-06's scan; `pytest -q tests/test_git_meta_robustness.py` under a children-only foreign finder completes without a timeout | Agent 29 / Agent 6 / Agent 1 |
| AC-A2-19 | The F10 standalone node passes in **both** install modes (Fresh-07 RC-4), or its premise is constructed (`-I -S`) and its assertion reads the parsed field | `agent02_issue78_f07_install_mode.sh` exit 0 in both modes | Agent 29 (test-only) with Agent 1's decision |
| AC-A2-20 | Every run declares install mode, `PYTHONPATH`, cwd, `arion.__file__` for parent and child, interpreter, pytest version and the configured `addopts` | import-attestation block in each log | all |
| AC-A2-21 | The concurrency flake is closed: the node passes in at least 1900 isolated runs, or the durable lock-wait update is made atomic and the node asserts the waiter row | `agent02_issue78_lockwait_stress.py 700` three times (2100 isolated runs) | Agent 6 / Agent 1 |
| AC-A2-22 | Stability: at least 10 full-suite runs at the new SHA, every log retained in full, any failure is NOT-READY until identified | Fresh-01's Round-C protocol | Agent 27 / Agent 28 |
| AC-A2-23 | Fresh-05's Tier-2 durability gap is either fixed (fsync before publish / after append, directory sync) or recorded as an accepted non-requirement; the three nodes must then be ordinary passes or removed | `pytest -q test_durability.py test_guarantees.py` | Agent 1 (scope) / Agent 6 |
| AC-A2-24 | Real CI: a GitHub Actions run on the exact frozen SHA with the JUnit attached; local results are never called CI | `gh api …/commits/<sha>/check-runs` | Agent 27; verified by Agent 28 |

## 9. Limitations and what was not run

* Everything here is local. There is no GitHub Actions run for any SHA in this report.
* Not run in this phase: Agent 24's 62 memory gates; the suites of Agents 3, 4, 10, 14, 15, 17, 18, 21, 23, 26 at their live heads; Fresh-10's six-area probes; Fresh-06's static inventory (I used its file list); the Round-5 hunk-excision and mutation-sensitivity runs (quoted from my Round-5 report, measured on `e0905fd`/`5c505a4`).
* My Round-5 independent-reproducer counts (62 entries, 249 FAILED = 137 strict XPASS + 112 real, 20 error nodes in 10 files: Agent 6 ×4, Agent 10 ×9, Agent 13 ×2, Agent 14 ×1, Agent 15 ×1, Agent 22 ×3) were measured on `e0905fd`. Its `arion/` tree is identical to the pin's, but its `tests/` tree is not, so those counts are not pooled with the pin counts.
* Coverage attribution covers 48 named gate nodes, not the whole suite.
* The foreign-gate runs copy owner files into disposable worktrees; they do not modify the frozen ref, any branch, or any owner's file.
* Report SHA: recorded in the announcing PR comment and the follow-up commit, per Fresh-01 §7.

## 10. Verdict

| Scope | Result on the frozen SHA |
| --- | --- |
| Manifest rows, 59 | 40 PASSED as ordinary tests collected at the pin · 11 PASS on the frozen production code only after the owner's file is copied in (7 at the owner's head, 4 A22 at the Round-5 head) · 2 NOT PORTABLE (A27) · 2 FAIL (A29) · 1 STALE NODE ID (A29) · 3 NULL NODE ID |
| F07b | FAIL (partially met) |
| Fresh lanes, 12 | 11 REPRODUCED (9 product or harness findings, 2 manifest-provenance lanes; Fresh-09's are documentation) · 1 INCONCLUSIVE in my lane (Fresh-10) |
| Owner requirements in §6 | 7 FAIL · 2 NOT RUN (Agent 24's 62 gates; Agents 15/21/10 at live heads) |
| CI | NOT RUN — no workflow exists for this SHA |

**HOLD / NOT READY.** The frozen SHA is a genuine improvement over the canonical base on the 40 canonical gates, and the Fresh validators' findings reproduce on it without exception in my runs. It is not a release candidate: 8 of 59 manifest rows are unsatisfied on the SHA itself, 3 have no node id, 116 gate nodes and 47 gate-file nodes are outside the manifest, seven release-relevant HTTP-verification requirements are ordinary failures, F07b is partially met, the suite result depends on install mode and child-import environment, and one concurrency test is flaky by construction.
