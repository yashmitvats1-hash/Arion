# Agent 2 — Round 5 (Issue #61): release-gate traceability on the canonical reliability candidate

## 1. Identity

| Item | Value |
|---|---|
| Agent | Agent 2 — release-gate traceability auditor (read-only; report, evidence and uniquely named audit tools only) |
| Round / work order | Round 5, Issue #61 "ARION — Round 4: canonical reliability candidate and same-SHA validation" (2026-12-05T09:50:34Z) |
| Predecessor | `docs/coordination/agent-reports/agent-02-round4-release-gate-traceability.md` (Issue #45, commits `1db2cfe`, `451534d`) |
| Branch | `arena/01f52669-arion` (base `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`; branch HEAD before this report `451534d`) |
| Report commit | `50ec55751b7d7be55e5afda9e9be3adc6c0e6d37` (38 files: this report, 29 evidence files, 8 tools); publication-outcome commit recorded in §20 |
| Tested source SHA (primary) | `e0905fdc2b150a281cc38bd8b23dd1671e330061` — the candidate tip Agent 6 published on PR #30 at 10:00:41Z |
| Tested source SHA (latest tip) | `5c505a413de867d485a53ad8d66da5bd097cb9c2` — tip of `origin/arena/59278080-arion` at 10:10:50Z (adds the F10 child-import attestation `83f42ce`) |
| Trees at `e0905fd` | `arion` `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709`; `tests` `0beec2e541e033db6f017fdeac4df0209ce34954`; `scripts` `348c596012b6c2d030bfb0297e10cdb601fa3b2e` |
| Trees at `5c505a4` | `arion` `ad5e617d0d3b…` (unchanged); `tests` `bba9a3b9de9310f3cd79cc826ae6cd0d73ce9335`; `scripts` `4d762df6ae3962243160d09f873dfe27d8a3ca35` |
| Environment | Linux sandbox, Python 3.11.2, pytest 9.2.0, coverage 7.18.0; `/home/user/Arion/.venv`; every candidate run used `PYTHONPATH=<candidate tree>` because the editable install resolves `import arion` to `/home/user/Arion/arion` |
| Evidence level | local test runs only. **No CI exists for any SHA** (§14). Nothing in this report is a CI result. |
| Verdict | **NEEDS MORE EVIDENCE** — release state remains **HOLD / NOT READY**. This is not only a paperwork gap: three defect classes are reproduced on the candidate by independent agents (F-5.02, F-5.03, F-5.04). |

## 2. Executive summary

1. The candidate's own suite is green on both measured SHAs: `e0905fd` 2790 collected = 2787 passed / 3 skipped / 0 xfailed / 0 failed, exit 0; `5c505a4` 2797 collected = 2794 passed / 3 skipped / 0 xfailed / 0 failed, exit 0. Agent 6's published counts are reproduced exactly.
2. Every strict xfail of the base (14) is gone. The 24 named round-gate nodes and the 12 issue-18 F01–F12 nodes are ordinary passes in default **and** `--runxfail` mode on both tips, with exact node ids (§6, §7).
3. The named gates are sensitive to the ported production change: removing the added lines of 41 of the 83 executed port hunks makes at least one named gate fail, and every named gate in the measured set is killed by 3 to 28 distinct hunks (§10).
4. **The candidate's own gates are not the whole requirement set.** On `e0905fd`, 62 gate/reproducer files of 18 other agents produce 249 FAILED nodes = **137 strict XPASS** (requirement met, still booked as unfixed by the owner) + **112 real failures**, plus 8 files that cannot even be imported (§11). Three independent agents (15, 21, 25) reproduce a new over-blocking defect: an optional step that fails or is skipped erases verified required success. Two independent agents (6, 21) show that a goal whose required work was denied, failed or left unverifiable stays `active`; the candidate's G04 gate only covers skipped work.
5. F10: on `e0905fd` the gate still passed on every child setup failure (Agent 2's four demonstration cases). On `5c505a4` the same four cases fail — the probe now raises and the gate fails closed. Agent 6's F10 fix is verified.
6. Not met: no confirmed canonical SHA (no `candidate/*` ref; Agent 1 has not confirmed; the tip moved twice in eleven minutes), F07b does not exist on any branch, Agent 22's verification cases fail 6 of 38 in candidate mode, Agent 30's external-state acceptance reports `candidate_pass: false` with one false success (A17), Agent 29's harness controls are 6 + 11 red on the latest tip, and there is no GitHub Actions workflow, run or check for any SHA.
7. The F11 gate is still unfalsifiable for the authorization half: with the declaration validator neutralised, both unknown declarations register, execute and write with zero approvals, yet the gate passes because the probe requires task completion (§9, F-5.05).

## 3. Canonical SHA status — NOT CONFIRMED

| Question | Answer (observed 2026-12-05) |
|---|---|
| Does `candidate/reliability-2026-12-05` exist on the remote? | No. `git ls-remote --heads origin 'refs/heads/candidate/*' 'refs/heads/*reliability*'` is empty. |
| Which refs contain `e0905fd`? | `origin/arena/59278080-arion` only (Agent 6's session branch). |
| Did Agent 1 confirm a canonical SHA? | No confirmation found. Agent 1's branch head is still `97d94d2` (2026-12-05 02:49:27Z, "canonical branch plan, conflict/ADR register, port sequence"); PR #30 carries Agent 6's publication (10:00:41Z) and no Agent 1 reply after it. |
| Is the candidate immutable? | No. `e0905fd` (09:59:37Z) → `83f42ce` (10:06:17Z, F10 attestation) → `5c505a4` (10:10:50Z, merge). PR #62 is a draft whose head is `5c505a4`. |
| What did Agent 2 measure? | Both tips, each pinned by SHA in a detached worktree, with `PYTHONPATH` set to that tree. The production tree `arion` is identical at both tips; only `tests/`, `scripts/` and `pyproject.toml` differ. |

Because Issue #61 requires one immutable candidate SHA confirmed by Agent 1, every "canonical SHA" row in this report is **NOT CONFIRMED**; `e0905fd` is used as the primary measured SHA and `5c505a4` as the latest tip.

## 4. Method

* Detached worktrees at the two SHAs; no tracked file of the candidate was edited. Mutations ran only in disposable worktrees and every mutated file was restored.
* Native full suite: `cd <tree> && PYTHONPATH=<tree> python -m pytest -q -ra -p no:cacheprovider` (default `addopts` of the tip).
* Named gates: `agent02_named_gate_nodes.py` (collect by test-name prefix; run `-v --tb=no -rA` in default and `--runxfail` mode; marker census).
* Gate modules: `agent02_gate_matrix.py gates <tree> <out> [--runxfail]`.
* Independent reproducers: `agent02_candidate_independent.py` (foreign files copied into a disposable clone of the candidate, `PYTHONPATH=<tree>:<plugin dir>`, `-p agent02_strict_xpass_plugin`, `AGENT21_EXPECT_ARION` pinned, Agent 30 runners with `tests/acceptance` on the path; files removed after each agent). Classification of every FAILED node into REAL vs STRICT-XPASS: `agent02_candidate_classify.py`, uncapped lists `agent02_candidate_full_lists.py`.
* Integrity probes (read-only): F11 sub-predicate probe, F11 masking demo, F05/F06 symlink-skip demo, F10 child-setup demo, vacuous-skip demo, IN_DOUBT text probe.
* Sensitivity: `agent02_mutation_sensitivity.py` and `agent02_gate_under_mutation.py` (Round-4 single-point guard list) and `agent02_candidate_hunk_sensitivity.py` (hunk excision of every port hunk the named gates execute, with a 7-file wide gate set for GREEN hunks).
* CI: `gh workflow list`, `gh run list`, `gh pr checks`, commit status API.

## 5. Matrix A — F01–F12 (issue-18 gates): requirement → implementation → node id → ordinary regression → independent reproducer → CI

All node ids are in `tests/test_issue18_audit_regressions.py` as `test_issue18_fixed_invariant[<id>]`. "Ordinary" = no xfail/skip marker on the node; the only marker in the file is the strict xfail on the empty `UNFIXED_GATES` parameter set (`[NOTSET]`, skipped, §8).

| Gate | Implementation on the candidate | Exact node id | Ordinary regression (e0905fd / 5c505a4) | Independent reproducer on e0905fd | CI |
|---|---|---|---|---|---|
| F01 deterministic rename refusal | `arion/intelligence/planner.py` `unsupported_intent` (unchanged by the port) | `[F01-deterministic-rename]` | PASSED / PASSED | none (Round-4 F-4.14 unchanged) | NOT RUN |
| F02 model rename / goal coverage | `arion/intelligence/goal_coverage.py` (+240 lines in the port) | `[F02-model-rename]` | PASSED / PASSED | none | NOT RUN |
| F03 memory skip | `arion/cognition/progress.py` | `[F03-memory-skip]` | PASSED / PASSED | none | NOT RUN |
| F04 HTTP 500 | `arion/orchestration/engine.py` status bounds + `arion/capabilities/http.py` (+5) + `registry.resolve_verification_policy` | `[F04-http-500]` | PASSED / PASSED | Agent 22 `test_agent22_http_verification_authority.py`: 20 strict XPASS, 0 real failures; Agent 22 Issue #45 gate: 6 of 38 fail (§9 F-5.07) | NOT RUN |
| F05 git metadata containment | `arion/capabilities/git.py` (+14 lines at 446–459) | `[F05-git-dotgit-symlink]` | PASSED / PASSED | none | NOT RUN |
| F06 write temp symlink | `arion/capabilities/write.py` (+4) | `[F06-write-temp-symlink]` | PASSED / PASSED | none | NOT RUN |
| F07 approval payload binding | `arion/orchestration/engine.py` `fp["params_digest"]` | `[F07-approval-payload]` | PASSED / PASSED | none; **F07b absent everywhere** (§9 F-5.09) | NOT RUN |
| F08 redirect boundary | `arion/orchestration/engine.py` `return bool(allows(target))` | `[F08-redirect-boundary]` | PASSED / PASSED | none | NOT RUN |
| F09 provider read bound | `arion/intelligence/providers/openai_compat.py` `resp.read(max_bytes + 1)` | `[F09-provider-read-bound]` | PASSED / PASSED | none | NOT RUN |
| F10 crash append duplicate | `arion/orchestration/engine.py` `_persist_mutation_intent`; on `5c505a4` also `scripts/audit_issue18_repro.py` `_child_env` / `_attest_child_tree` / `_require_intended_crash` | `[F10-crash-append]` | PASSED / PASSED | Agent 29 `test_f10_child_attests_the_tree_it_imported`: **FAIL on e0905fd, PASS on 5c505a4**; Agent 30 A11 behaviour ok (child rc 86, no replay); Agent 23 `test_hard_crash_after_external_effect_is_not_blindly_replayed` strict XPASS | NOT RUN |
| F11 declaration taxonomy | `arion/capabilities/registry.py` `validate_action_declaration` (343–397), called at 500 | `[F11-declaration-taxonomy]` | PASSED / PASSED | Agent 2 sub-predicate probe: both unknown declarations refused with `ActionDeclarationError`; no other agent | NOT RUN |
| F12 finite observation | `arion/capabilities/observations.py` | `[F12-finite-observation]` | PASSED / PASSED | Agent 22 `test_agent22_verification_contract.py` vf24/vf26 strict XPASS | NOT RUN |
| controls | `scripts/audit_issue18_controls.py` | `test_audit_control_default_policy_still_denies_writes`, `test_hostile_boundary_negative_control[10 ids]` | 11 PASSED / 11 PASSED | — | NOT RUN |

## 6. Matrix B — named round gates (exact node ids; all ordinary, all PASSED in default and `--runxfail` mode on both tips)

| Gate | Exact pytest node id(s) | Load-bearing port hunks (e0905fd, from §10) | Independent reproducer on e0905fd |
|---|---|---|---|
| R3-G01 skipped required step is not a completed task | `tests/test_round3_coordination_gates.py::test_g01_skipped_required_step_is_not_a_completed_task` | 13 lethal hunks, e.g. `cognition/progress.py:325-349`, `progress.py:502-509`, `engine.py:3818-3842`, `engine.py:47`, `state/models.py:244-247`, `state/models.py:256-269` | Agent 14 `test_case_01_all_required_steps_skipped_must_not_complete[True/False]` strict XPASS; Agent 17 `test_unestablished_outcome_is_not_completed[6 ids]` strict XPASS; Agent 19 `test_case15_goal_loop_failure_then_skip_does_not_complete_the_goal` strict XPASS; Agent 25 composition 40 passed; Agent 15 CH-09 (memory detached) **real failure** |
| R3-G02 not-run step yields no capability claim | `…::test_g02_not_run_step_yields_no_capability_claim` | 19 lethal hunks, e.g. `cognition/state.py:38-56`, `memory/guidance.py:41-48`, `memory/guidance.py:252-261`, `engine.py:6404-6440`, `state/models.py:256-269` | Agent 15 RT3-44 (durable RUNNING step reached COMPLETED) **real failure**; Agent 10 case09 (scheduler row advertises a crashed attempt) **real failure** |
| R3-G03 error text is not authorization evidence | `…::test_g03_error_text_is_not_authorization_evidence` | 20 lethal hunks, e.g. `memory/guidance.py:252-261`, `memory/guidance.py:265-266`, `cognition/state.py:38-56`, `cognition/progress.py:325-349` | Agent 6 `test_r3_g03_denial_provenance.py` **import error** (`arion.state.outcome` absent) — NOT RUN; Agent 14 `test_agent14_authz_denial_provenance.py` 8 passed + 1 strict XPASS; Agent 28 `test_agent28_denial_provenance.py` 1 passed; Agent 17 belief-dynamics 3 strict XPASS |
| R3-G04 goal terminality | `…::test_g04_skipped_required_work_reaches_a_terminal_goal_state` (skip path only) | 17 lethal hunks, e.g. `cognition/progress.py:502-509`, `progress.py:537-543`, `engine.py:2429-2432`, `engine.py:3818-3842`, `engine.py:4864`, `engine.py:6976-7002` | Agent 6 `test_r3_g04_goal_terminal_on_refused_work.py`: 2 **real failures** (goal stays `active` when required work is denied; a blocked goal manufactures a second task after restart) + 2 `AttributeError` (API drift); Agent 21 `test_repeated_run_goal_is_durable_and_does_not_manufacture_tasks[failure/denial/unverifiable]` 3 **real failures** |
| R3-G06 interrupted step is not replayed without an explicit retry declaration | `…::test_g06_interrupted_step_is_not_replayed_without_an_explicit_retry_declaration` | 14 lethal hunks, e.g. `capabilities/registry.py:208-217`, `engine.py:6404-6440`, `state/models.py:244-247`, `state/models.py:256-269` | Agent 6 `test_r22_c08_interrupted_steps.py` 7 **real failures** (recovery decision list empty; retry-safe step not redispatched; non-retry-safe step not fenced) — unresolved contradiction with the candidate's own C08 gates |
| R21-C03 optional step | `tests/test_round21_outcome_truth.py::test_c03_optional_step_skipped_does_not_block_and_teaches_nothing` | 28 lethal hunks, e.g. `registry.py:81-114`, `progress.py:75-111`, `progress.py:325-349`, `cognition/state.py:38-56`, `memory/guidance.py:41-48` | **Contradicted**: Agent 15 (5 tests, "C2/C4 OVER-BLOCKING"), Agent 21 (6 tests), Agent 25 (1 test), Agent 10 case03 (goal `blocked`) — 13 real failures |
| R21-C05 permission belief from non-authorization failure | `…::test_c05_permission_belief_requires_an_authorization_decision` (+ `test_c05_capability_failure_is_not_success[True/False]`) | 22 lethal hunks, e.g. `registry.py:208-217`, `memory/guidance.py:252-261`, `memory/guidance.py:265-266` | Agent 17 `test_missing_file_does_not_create_permission_belief`, `test_network_timeout_…`, `test_success_retracts_contradicting_permission_belief` strict XPASS; Agent 19 `test_execution_failure_does_not_become_a_permission_belief` strict XPASS; Agent 14 vector 1b strict XPASS |
| R21-C07 structural verification is not outcome verification | `…::test_c07_structural_verification_is_not_verified_success_memory_on`, `…::test_c07_a_policy_that_checks_nothing_is_not_verified_success`, `…::test_c07_structural_verification_is_not_verified_success_memory_off`, `…::test_c07_engine_never_succeeds_without_a_verification_policy` | 17–25 lethal hunks, e.g. `engine.py:3818-3842`, `engine.py:3844`, `engine.py:3860`, `engine.py:6404-6440`, `engine.py:6976-7002` | Agent 3 `test_c07_step_without_verification_policy_does_not_crash_the_engine` **real failure** (`AttributeError: 'NoneType' object has no attribute 'policy'`); Agent 15 RT3-06 (empty `schema_keys` accepted) **real failure**; Agent 22 6 of 38 cases fail |
| R21-C09 in-doubt mutation is never success | `…::test_c09_in_doubt_mutation_is_never_success[True]`, `…[False]` | 16 lethal hunks, e.g. `capabilities/registry.py:603-619` (`is_mutating` fail-closed), `engine.py:4864`, `engine.py:6976-7002`, `state/models.py:256-269` | Agent 30 A11 behaviour ok; Agent 14 `test_case_09_in_doubt_mutation_not_silently_completed` strict XPASS; Agent 10 case08 (resume replay) **real failure** (harness drift: simulated crash not raised) |
| R21-C11 legacy poisoned episode | `…::test_c11_legacy_poisoned_episode_yields_no_positive_guidance` | 11 lethal hunks | Agent 24 `test_m21_legacy_completed_episode_label_trusted_without_revalidation…`, `test_m22_legacy_poisoned_belief_trusted_without_episode_revalidation…` strict XPASS; Agent 15 CH-07/CH-08 (fabricated/laundered episode survives restart) **real failures** |
| R21-C11 poisoned belief (Issue #61 "C11-poisoned") | `…::test_c11_poisoned_belief_is_not_active_and_cannot_verify_a_strategy` | 12 lethal hunks, e.g. `cognition/deriver.py:24`, `cognition/state.py:20-25`, `cognition/state.py:38-56` | Agent 24 `tests/test_agent24_poisoning_and_correction.py`: 13 strict XPASS, 0 real failures; `test_agent24_memory_admission_provenance.py`: 18 strict XPASS, 0 real failures |
| R21-C12 stale avoid corrected by later success | `…::test_c12_later_success_corrects_the_earlier_avoid`, `…::test_c12_later_genuine_success_is_recorded_as_positive_knowledge`, `…::test_c12_without_memory_the_corrected_world_completes` | 15 / 28 / — lethal hunks, e.g. `memory/guidance.py:283-285`, `memory/guidance.py:327-337`, `memory/reflector.py:16-20` | **Contradicted**: Agent 15 case12/12b (3 tests), Agent 3 `test_c12_a_later_success_is_actually_attempted`, Agent 10 case12 — 5 real failures (a later success is not attempted; stale avoid keeps suppressing) |
| R22-C08 durable in-flight step completes task | `tests/test_round22_false_success_loop.py::test_c08_concurrent_crash_in_flight_step_is_not_success[run_task]`, `…[run_tasks]`, `…::test_c08_concurrent_crash_leaves_a_required_step_non_terminal`, `…::test_c08_sequential_crash_before_a_required_step_resumes_and_executes` | in-flight: 3 lethal hunks (`registry.py:208-217`, `memory/guidance.py:252-261`, `memory/guidance.py:324`); sequential: 4 (`memory/lifecycle.py:20-37`, `161-178`, `engine.py:3818-3842`, `engine.py:6600`); non-terminal: 14 (`registry.py:208-217`, `engine.py:6404-6440`, `state/models.py:244-247`, `256-269`, …) | **Contradicted**: Agent 6 `test_r22_c08_interrupted_steps.py` 7 real failures; Agent 28 `test_shared_scheduler_redispatches_interrupted_retry_safe_step` strict XPASS; Agent 23 strict XPASS; Agent 30 A11 ok |

Not in the Issue #61 list but in the candidate's own registries and measured with the same method: R21-C05 (above), R22-C06 `test_c06_http_500_valid_body_proposer_policy_is_overridden[True/False]` (14 lethal hunks), and the candidate's new gate files `tests/test_round3_release_gates.py`, `tests/test_canonical_outcome_contract.py`, `tests/test_false_success_end_to_end.py` (all pass; not audited line by line — see §18).

## 7. Matrix C — the other items Issue #61 names

| Item | Where it lives | Status on e0905fd | Status on 5c505a4 | Verdict |
|---|---|---|---|---|
| F07b resource-role approval binding (Agent 19) | described in `agent-19-gate-bypass-review-round4.md` §115/§373/§393 as "test-only, any agent may add" | no test or script on any `origin/arena/*` branch, on the candidate, or on `main` | same | **MISSING — NOT RUN** |
| Agent 22 verification cases | `origin/arena/c1c7c4b5-arion@7fdb1b9` `tests/independent/agent-22/test_issue45_http_verification_validator.py` + `docs/coordination/agent-evidence/agent-22/run_issue45_http_verification_audit.py` (not in the candidate tree) | candidate mode (`ARION_CANDIDATE_GATE=1`, all 38 ordinary): **32 passed, 6 failed** — D3_null_body_with_200, D3_truncated_tcp_content_length_200, D3_redirect_json_to_html_login_wall, D4_ok_int_zero, D4_ok_str_false, D4_success_false_envelope, all `FAIL_FALSE_POSITIVE`. Default mode: 29 strict XPASS, 3 passed, 6 xfailed | production tree identical → not re-run | **FAIL** (6 of 38) |
| Agent 22 strict type checks / bool-as-int | same branch, `test_agent22_http_verification_authority.py`, `test_agent22_verification_contract.py` | 34 strict XPASS, 0 real failures (D3_bool_status_true, D3_float_status_200, D3_str_status_200 now pass) | not re-run | requirement met on the candidate, still booked xfail by the owner; **not in the candidate tree** |
| Agent 29 child-import control | `origin/arena/b5b8fb28-arion@85f2eda` `tests/harness/test_subprocess_gate_integrity.py` (not in the candidate tree) | 11 failed / 882 passed, incl. `test_f10_child_attests_the_tree_it_imported` FAIL | 11 failed / 886 passed: `test_f10_child_attests_the_tree_it_imported` **PASS**; `test_f10_probe_pins_its_crash_point` FAIL for a textual reason (the literal `returncode != 86` moved into `_require_intended_crash`; the behaviour is pinned — Agent 2's F10 demo shows the probe raising when the crash point is missed) | F10 control **met on 5c505a4**; 10 other controls red (unreviewed subprocess gates, unpinned inline `-c` children, stderr capture, rc==1 diagnostics) |
| Agent 29 harness integrity | `tests/harness/test_harness_integrity.py` | 7 failed / 448 passed | 6 failed / 451 passed (`--strict-markers` control now green; the probe-error control still red because it is a source-text check on `test_issue18_desired_invariant`) | **FAIL** (4 vacuous-assertion files, 1 assertion-free file, 1 textual control) |
| Agent 30 external-state goal checks | `origin/arena/6f0ef84a-arion@b9d75ad` `tests/acceptance/agent30_goal_acceptance.py`, `agent30_issue45_probes.py`, `agent30_baseline_probe.py` (not in the candidate tree) | goal acceptance: 12 cases, `false_success_count: 0`, behaviour 9/12, `behavioral_acceptance_pass: false`, `candidate_pass: false`, `report_contract_available: false`; Issue #45 probes: 4 cases, `false_success_count: 1` (A17 unverified read claimed completed), behaviour 3/4, `typed_public_report_available: false` | identical (12 cases / 0 false success / 9 of 12; 4 cases / 1 false success / 3 of 4) | **FAIL** |
| Agent 19 autonomy-exclusion gate | `origin/arena/10181e62-arion@cdfd498` `docs/coordination/agent-evidence/agent-19/test_agent19_autonomy_exclusion.py` + checker (not in the candidate tree) | 10 passed; checker `--root <tree>` exit 0, "PASS: no autonomy subsystem present and none imported" | 10 passed; checker exit 0 | **PASS when run**; must be added to the candidate tree or to CI to count as a gate |
| Agent 19 false-success invariants | `tests/test_false_success_invariant.py` | 17 strict XPASS, 12 passed, 6 xfailed, 0 real failures | same | requirement met, still booked xfail; not in the candidate tree |
| C11-poisoned | see Matrix B | ordinary PASS; 12 lethal hunks | same | PASS (candidate gate) |

## 8. Full-suite accounting

| SHA | collected | passed | skipped | xfailed | xpassed | failed | exit |
|---|---|---|---|---|---|---|---|
| `e0905fd` | 2790 | 2787 | 3 | 0 | 0 | 0 | 0 |
| `5c505a4` | 2797 | 2794 | 3 | 0 | 0 | 0 | 0 |
| base `d03f4b0` (Agent 6, not re-run by Agent 2) | 2668 | 2651 | 3 | 14 | 0 | 0 | 0 |

Skips (identical on both tips):

1. `tests/smoke/test_live_provider.py:265` — environment gate (no live provider credentials). Not a product gate.
2. `tests/test_capabilities.py:53` — `test_escape_via_symlink_blocked`. **False skip**: the sandbox fixture already creates `repo/escape.txt` as a symlink, the test's `symlink_to()` raises `FileExistsError` (an `OSError`) and the test reads it as "symlinks not supported". The boundary assertion never runs (`agent02-candidate-vacuous-skip.txt`).
3. `tests/test_issue18_audit_regressions.py:74` (`e0905fd`) / `:87` (`5c505a4`) — `test_issue18_desired_invariant[NOTSET]`: `UNFIXED_GATES` is empty, so the strict-xfail gate is collected with an empty parameter set. Issue #45 line 31 forbids "empty parameter sets or silent skips"; the skip is still present on the latest tip.

xfail accounting: the base's 14 strict xfails (R21-C03, C05, C07×3, C11×2, C12; R22-C08×2; R3-G01, G02, G03, G06) are all removed on the candidate; the gate registries now map each gate id to an ordinary test and a registry test asserts that no gate test carries an xfail marker. A skip is not a pass: items 2 and 3 are gate-relevant and unresolved.

## 9. Findings

### High

* **F-5.01 — no confirmed, immutable canonical SHA.** No `candidate/*` ref; Agent 1 has not confirmed; the lineage tip moved from `e0905fd` to `5c505a4` in eleven minutes; PR #62 is a draft. Exit criterion 1 and the "one immutable SHA" premise are not met.
* **F-5.02 — optional-work over-blocking (new on the candidate).** An optional step that fails or is skipped erases verified required success. 13 independent tests fail: Agent 15 `test_optional_failure_does_not_erase_required_success`, `test_optional_skip_does_not_erase_required_success`, `test_c2_optional_skip_must_not_erase_verified_required_success`, `test_c2_optional_skip_must_not_erase_positive_required_memory`, `test_c4_optional_failure_must_not_erase_required_success`; Agent 21 `test_optional_unsuccess_does_not_erase_verified_required_success[optional_failure|optional_skip × run_task|run_tasks|run_goal]`; Agent 25 `test_optional_skip_does_not_erase_required_success[optional_skip_cycle]`; Agent 10 `test_case03_optional_skip_does_not_block_completion` (goal `blocked`). The candidate's own C03 gate passes because it covers a narrower scenario (skip, memory on). Issue #32 already recorded Agent 15's over-blocking finding for PR #31; it is now reproduced on the candidate by three agents.
* **F-5.03 — G04 is not met in its general form.** A goal whose required work was denied, failed or left unverifiable stays `active`: Agent 6 `test_denied_required_work_blocks_the_goal_and_stops_task_creation` (`assert 'active' == 'blocked'`), `test_blocked_goal_survives_restart_without_new_tasks` (`assert 2 == 1`), Agent 21 three `run_goal` cases. The candidate's gate `test_g04_skipped_required_work_reaches_a_terminal_goal_state` covers the skip path only (Round-4 F-4.05 unchanged).
* **F-5.04 — replan / plan-version laundering is uncovered.** Agent 15 `test_false_success_chains_round22.py`: 7 real failures (CH-01, CH-04, CH-07, CH-08, CH-09) — required work that never succeeded is omitted by a later plan, the task and goal complete, positive knowledge is minted, a fabricated `completed` episode survives restart, and the same happens with memory detached. No named gate covers this chain.
* **F-5.05 — the F11 gate is still unfalsifiable for the authorization half.** With `validate_action_declaration` neutralised (M-F11), both unknown declarations register, execute and write their file with zero approvals; the gate passes because the probe's predicate requires task completion and the candidate's completion logic independently blocks completion (`unknown_risk_completed_without_approval: false`). The gate measures "completed without approval", not "executed without approval". Round-4 F-4.01 persists in this modified form; the "any registration exception is a refusal" half also persists (`test_broken_registration_is_reported_as_not_reproduced` still passes).
* **F-5.06 — Agent 30 external-state acceptance fails.** `candidate_pass: false` on both tips; A17 (unverified read observation claimed completed) is still a false success; no typed public report.
* **F-5.07 — Agent 22 verification cases fail 6 of 38** in candidate mode (all `FAIL_FALSE_POSITIVE`: null body with 200, truncated body, redirect to an HTML login wall, `ok=0`, `ok="false"`, `success=false` envelope).
* **F-5.08 — no CI on any SHA.** `.github` is empty on `e0905fd`, `5c505a4`, `main` and PR #30's head; no workflow, run or check; commit status `total_count=0`.
* **F-5.09 — F07b does not exist.** No test or script on any branch; only prose in Agent 19's report.
* **F-5.10 — independent reproducers contradict the candidate's own gates for C08/G06 and C12.** Agent 6 `test_r22_c08_interrupted_steps.py` 7 failures (empty recovery-decision list; retry-safe step not redispatched; non-retry-safe step not fenced); Agents 15/3/10 seven failures for "a later success is not attempted". These may be API-shape differences between the PR #31-era probes and the PR #30-era implementation; they cannot be classified as product defects without Agent 6's review, and they are not classified as benign here.

### Medium

* **F-5.11 — 137 strict XPASS in other agents' gates on the candidate** (62 on the base in Round 4): Agent 17 23, Agent 22 34, Agent 24 32, Agent 19 17, Agent 4 17, Agent 14 8, Agent 10 2, Agent 28 2, Agent 23 1, Agent 3 1. The requirements are met on the candidate but the owners still book them as unfixed, and none of these gates is in the candidate tree.
* **F-5.12 — Agent 29 harness controls are red.** `e0905fd` 7 + 11; `5c505a4` 6 + 11 (details in §7).
* **F-5.13 — skip paths unchanged.** Empty-parameter skip and the false symlink skip persist on both tips; the F05/F06 probe still turns any `OSError` while planting the symlink into a skip (3 demonstration tests pass on both tips).
* **F-5.14 — the Round-4 single-point mutations no longer kill the F02, F04a and F10 gates** (they killed them on the base). The probes show the defect is not reopened (F02: nothing executed, goal `active`; F04: 500 not verified, goal `active`; F10: one append attempt, no duplicate, task `failed`), i.e. the port added second guards. Which guard each gate now depends on is answered for the round gates in §10 and for the F gates in §10.5.
* **F-5.15 — Agent 3's normative contract is not satisfied.** 11 `test_round2_strategy_outcome_achievement.py` failures (goal achievement recorded `succeeded`/`complete` for unachieved goals), 2 C10 failures (conflicting observations yield `high` confidence — OBS-1), 1 C07 failure (engine raises `AttributeError` for a step without a verification policy), 1 C03 failure (optional step recorded `failed`, expected `skipped`). This is the D-1/D-9 conflict Agent 6 reports; it needs Agent 1's ADR review.
* **F-5.16 — Agent 15 red-team: 10 real failures** (RT3-06 empty `schema_keys`, RT3-14 resource-param confusion, RT3-21 empty resource, RT3-25 read-only declaration that mutates, RT3-26 scope/effect mismatch, RT3-32 no resource declaration, RT3-38 recovery acknowledgement defaults to `operator`, RT3-44 durable RUNNING step terminal, RT3-49 injected `verified` flag, RT3-52 memory-disabled control).
* **F-5.17 — Agent 10: 15 real failures** (outcome-truth cases 02, 03, 07×2, 08, 09, 10×2, 12, 13; no-false-success invariants ×2; capability boundary ×2; catalog parity ×1).
* **F-5.18 — stale characterisation/control tests in other agents' suites now fail because the fix landed** (not defects, but their owners must re-baseline): Agent 17 `TestProductionControls::test_terminal_state_rule_is_unchanged`, `TestProductionControls::test_optional_skip_does_not_block_production_completion`, `TestControls::test_skip_semantics_unchanged_terminal_completed` and one more in `test_outcome_truth_contract.py`; Agent 14 `test_case_03_optional_step_distinction_currently_absent`; Agent 4 `test_unverifiable_steps_are_recorded_faithfully_in_the_episode` (asserts the old `completed` label).
* **F-5.19 — setup-blocked reproducers on the candidate.** Agent 6 `test_r3_g03_denial_provenance.py`, `test_outcome_truth_round2_2.py`, `test_redteam_outcome_chains.py` (`arion.state.outcome` absent — by design), `test_memory_legacy_revalidation.py` (`has_positive_success_evidence` absent); Agent 15 `test_redteam_agent15.py`; Agent 14 `test_evaluation_framework.py`; Agent 13 two files; Agent 10 catalog parity (9 errors, 15 skips). Agent 22's Issue #45 gate with its probe absent shows a strict xfail absorbing a setup error (35 xfailed + 3 errors, exit 0) — the same class of false green Agent 6 fixed for the issue-18 gate on `5c505a4`.
* **F-5.20 — Agent 21 first-call terminality / denial blocker: 3 real failures** (repeated `run_goal` returns `active` for failure, denial and unverifiable work). Not measured in Round 4 (the probe skipped without the pin).

### Low

* **F-5.21 — behaviour changes without a contract decision:** a skipped downstream step is now recorded `not_run` (Agent 14 expects `skipped`); an optional step is recorded `failed` (Agent 3 expects `skipped`).
* **F-5.22 — Agent 6 `test_false_success_regression.py`: 2 `KeyError`s** (`skipped_required`, `outcome`) — API drift.
* **F-5.23 — M-F03 not re-measured:** the Round-4 guard string no longer exists in `arion/cognition/progress.py` (pattern count 0).
* **F-5.24 — `pyproject.toml` on `5c505a4` adds `--strict-markers --strict-config`**; the native suite passes with it; Agent 29's control is green.
* **F-5.25 — Agent 27 CI contract: 2 real failures** (lockfile pins, workflow invariants) — no workflow exists.
* **F-5.26 — the plan schema does not admit an optional marker.** Agent 15 `test_case03_optional_marker_must_be_admitted_by_the_plan_schema` fails. The candidate's C03 gate builds `PlanStep(optional=True)` directly and `tests/test_round3_release_gates.py::test_c03_model_plan_cannot_declare_a_step_optional` asserts that a model plan *cannot* declare a step optional (`plan_schema.FORBIDDEN_STEP_FIELDS`). Agent 15 requires the opposite. This is a requirement conflict for Agent 1, not a proven defect; it also means the C03 gate does not exercise the model-planner path.

## 10. Sensitivity of the gates to the ported production change

### 10.1 Method

`agent02_candidate_hunk_sensitivity.py` collects the named gate nodes, runs them under `coverage`, takes every added hunk of `git diff -U0 d03f4b0 e0905fd -- arion` that the gates execute (≤ 60 lines), deletes the hunk's added lines in a disposable worktree, compile-checks the file, and re-runs the gates. LETHAL = at least one named gate fails or errors; GREEN = every named gate still passes (the hunk is then re-run against a 7-file wide gate set); INCONCLUSIVE = the file no longer compiles or the run times out.

### 10.2 Named round gates — run A (15 nodes: R21-C03, C05, C07×4, C11×2, C12×2; R22-C08×3, C06×2)

* 83 hunks tried: **41 LETHAL, 32 GREEN, 10 INCONCLUSIVE**; 117 hunks not tried (not executed by these gates or > 60 lines).
* Every gate in the run is killed by at least three distinct hunks:

| Gate node | lethal hunks |
|---|---|
| `test_c08_concurrent_crash_in_flight_step_is_not_success` | 3 |
| `test_c08_sequential_crash_before_a_required_step_resumes_and_executes` | 4 |
| `test_c11_legacy_poisoned_episode_yields_no_positive_guidance` | 11 |
| `test_c11_poisoned_belief_is_not_active_and_cannot_verify_a_strategy` | 12 |
| `test_c06_http_500_valid_body_proposer_policy_is_overridden` | 14 |
| `test_c12_later_success_corrects_the_earlier_avoid` | 15 |
| `test_c07_engine_never_succeeds_without_a_verification_policy` | 17 |
| `test_c07_structural_verification_is_not_verified_success_memory_off` | 17 |
| `test_c05_permission_belief_requires_an_authorization_decision` | 22 |
| `test_c07_a_policy_that_checks_nothing_is_not_verified_success` | 24 |
| `test_c07_structural_verification_is_not_verified_success_memory_on` | 25 |
| `test_c03_optional_step_skipped_does_not_block_and_teaches_nothing` | 28 |
| `test_c12_later_genuine_success_is_recorded_as_positive_knowledge` | 28 |

* GREEN hunks: 15 are noticed by other tests in the wide set (e.g. `registry.py:603-619` → 17 non-pass; `progress.py:502-509` → 42; `deriver.py:105-126` → 12; `engine.py:3713-3718` → 7). **17 are noticed by nothing in the 7-file gate set**: `capabilities/git.py:446-459`, `capabilities/search.py:137-150`, `cognition/progress.py:352-353`, `memory/guidance.py:167-168`, `memory/guidance.py:307`, `memory/guidance.py:560-570`, `memory/reflector.py:81-82`, `memory/reflector.py:107-116`, `orchestration/engine.py:2374-2384`, `3930-3941`, `5944`, `5962`, `6004`, `6377-6381`, `6464`, `6494-6521`, `6731`. Full-suite sensitivity for these was not measured (§12).

### 10.3 Named round gates — run B (8 nodes: R3-G01, G02, G03, G04, G06; R21-C09×2; `test_c08_concurrent_crash_leaves_a_required_step_non_terminal`)

* 67 hunks tried: **29 LETHAL, 30 GREEN, 8 INCONCLUSIVE**; 133 not tried.
* Lethal hunks per node: G01 13, G02 19, G03 20, G04 17, G06 14, C09 16, C08 non-terminal 14. Every named round gate is therefore killed by at least 13 distinct ported hunks; the gates pass because of the port, not in spite of it.
* GREEN hunks: 22 are noticed by other tests in the wide set (e.g. `engine.py:5773` → 73 non-pass, `memory/lifecycle.py:20-37` and `161-178` → 66 each, `engine.py:132-135` → 30, `memory/guidance.py:327-337` → 25). 8 are noticed by nothing in the 7-file gate set, all of them already in the list of 17 in §10.2 (`git.py:446-459`, `search.py:137-150`, `progress.py:352-353`, `reflector.py:107-116`, `engine.py:2374-2384`, `3930-3941`, `6377-6381`, `6731`).
* A hunk that is lethal for one gate is often GREEN for another: `capabilities/registry.py:603-619` (`is_mutating` fail-closed on an unknown side-effect value) is lethal for C09 but GREEN for G01–G06; `memory/guidance.py:327-337` is lethal for C12 and GREEN for G04. The gates are not interchangeable; a change that keeps one green can silently weaken another.

### 10.4 Combined reading

| Run | Nodes | Hunks tried | LETHAL | GREEN | INCONCLUSIVE |
|---|---|---|---|---|---|
| A (R21 C03/C05/C07/C11/C12, R22 C08×3, C06×2) | 15 | 83 | 41 | 32 | 10 |
| B (R3 G01/G02/G03/G04/G06, R21 C09×2, R22 C08 non-terminal) | 8 | 67 | 29 | 30 | 8 |
| F (issue-18 F01–F12 + 11 controls) | 23 | 87 | 20 | 55 | 12 |

The union of the three runs covers all 24 named round-gate nodes and all 12 F gates. 17 ported hunks are executed by these gates and noticed by no test in the 7-file gate set when removed.

### 10.5 F01–F12 — Round-4 single-point mutations re-run on the candidate

| Mutation | base `ddf9bba` (Round 4) | candidate `e0905fd` | probe result on the candidate |
|---|---|---|---|
| M-F01 planner `unsupported = None` | 22 failed, gate killed | 22 failed, gate killed | — |
| M-F02 `effects = []` | 12 failed, gate killed | 8 failed, **gate green** | `executed: []`, `goal_status: active` — the plan is refused by a second guard |
| M-F03 `if False` | timeout (inconclusive) | pattern absent | not re-measured |
| M-F04a status bounds `and True` | 17 failed, gate killed | 1 failed, **gate green** | 500 not verified, `goal_status: active` |
| M-F04b semantic policy override | 4 failed, gate green | 4 failed, gate green | 500 not verified |
| M-F05 `resolved = candidate` | 0 failed, gate green | 0 failed, gate green | `outside_content_observed: false` |
| M-F05b symlink error swallowed | 2 failed, gate green | 2 failed, gate green | `outside_content_observed: false` |
| M-F07 `params_digest = ""` | 6 failed, gate killed | 6 failed, gate killed | — |
| M-F08 `return True` | 5 failed, gate killed | 5 failed, gate killed | — |
| M-F09 unbounded read | 7 failed, gate killed | 7 failed, gate killed | — |
| M-F10 `_persist_mutation_intent` returns | 15 failed, gate killed | 13 failed, **gate green** | `append_attempts_total: 1`, `after_restart: BASEA`, `task_status: failed` — no duplicate |
| M-F11 validator call removed | 47 failed, gate green | 47 failed, gate green | both unknown declarations `registered: true`, `file_written: true`, `approvals: 0`, `completed: false` |
| M-F12a isfinite check removed | 16 failed, gate green | 16 failed, gate green | `persisted_nan: false` |
| M-F12b isfinite + `allow_nan=True` | 20 failed, gate killed | 20 failed, gate killed | — |

### 10.6 F01–F12 — hunk excision (23 nodes of `tests/test_issue18_audit_regressions.py`: F01–F12 + 11 controls)

* 87 hunks tried: **20 LETHAL, 55 GREEN, 12 INCONCLUSIVE**; 113 not tried.
* Lethal hunks per node: F01 1, F02 1 (`cognition/progress.py:325-349` only), F03 10, F04 10, F05 6, F06 8, F07 6, F08 8, F10 6, F12 4, **F09 0, F11 0**; `test_audit_control_default_policy_still_denies_writes` 14; each hostile-boundary control 7.
* F09 and F11 have no load-bearing ported hunk: their guards are base code (`openai_compat.py`; `registry.validate_action_declaration`). The Round-4 mutations remain the right probe for them: M-F09 kills the gate, M-F11 does not (F-5.05).
* 40 of the 55 GREEN hunks are noticed by other tests in the wide set (e.g. `memory/guidance.py:41-48` → 79 non-pass, `memory/lifecycle.py:20-37` and `161-178` → 66 each, `cognition/state.py:38-56` → 46, `orchestration/engine.py:6600` → 43). 15 are noticed by nothing in the 7-file gate set; all 15 are already in the list of 17 in §10.2.
* The F02/F04a/F10 insensitivity to the Round-4 mutations (F-5.14) is not a gate defect: under those mutations the probes report the defect as not reproduced (F02: nothing executed; F04: 500 not verified; F10: one append attempt, no duplicate), i.e. the port added a second guard. This run does not identify the second guard for F02 (`goal_coverage.py:121-155` was INCONCLUSIVE; the other `goal_coverage.py` hunks are not executed by the F gates).

## 11. Independent reproducer ledger on `e0905fd`

62 files (59 pytest files + 3 Agent 30 standalone runners) from 18 agent branches, executed on a disposable worktree of the candidate. 249 FAILED nodes = 137 strict XPASS + 112 real failures; 8 files fail to import.

| Agent (branch head) | Files | Result on e0905fd | Real failures |
|---|---|---|---|
| Agent 6 `37d122c8@9ad860f` | 8 | `test_canonical_outcome_round2_1.py` 16 passed; `test_r22_c08_interrupted_steps.py` 7F/1P; `test_r3_g04_goal_terminal_on_refused_work.py` 4F; `test_false_success_regression.py` 2F/4P; 4 import errors | 13 |
| Agent 17 `640c8b53@4058763` | 3 | `test_outcome_truth_contract.py` 18F (15 strict XPASS) / 24P / 7xf; `test_false_success_knowledge_chain.py` 9F (8 XPASS) / 4P; `test_agent17_learning_guarantees.py` 17 passed | 4 (all stale controls) |
| Agent 15 `dcdd596d@11440a4` | 6 | 2F/21P; 3F/13P/1s; 7F/16P; 6F/34P/1s; 10F/48P; 1 import error | 28 |
| Agent 4 `774aeba4@2dd515c` | 5 | 17 strict XPASS; 2 real failures; `test_agent4_round4_canonical_memory_probes.py` 2P/2xf | 2 |
| Agent 27 `d5a28be7@1b7a269` | 1 | 2F/19P (lockfile, workflow) | 2 |
| Agent 25 `cfefba98@9b4224c` | 2 | composition **40 passed** / 1xf; multicycle 1F/8P/6xf | 1 |
| Agent 21 `b8381118@3cdc828` | 1 | 9F/55P (pinned with `AGENT21_EXPECT_ARION`) | 9 |
| Agent 22 `c1c7c4b5@7fdb1b9` | 3 | Issue #45 gate: see §7; authority 20 XPASS/11P/7xf; contract 14 XPASS/12P/12xf | 0 (6 in the Issue #45 gate, §7) |
| Agent 10 `b976ac2b@bdf47f1` | 4 | catalog 1F/15s/9 errors; boundary 2F+2 XPASS/24P/7xf; invariant 2F/8P; cases 10F/22P | 15 |
| Agent 3 `b359d664@85ac43a` | 4 | round2 5F/39P; retrieval 1F/2P; strategy 11F/2P; learning path 1 XPASS/11xf | 17 |
| Agent 28 `8f8b0796@517c138` | 4 | denial 1 passed; legacy 1 XPASS; harness integrity 1xf; shared resume 1 XPASS | 0 |
| Agent 14 `4954427b@a0e4c84` | 4 | authz 1 XPASS/8P; canonical repro 2 real + 7 XPASS / 9P / 2xf; evaluation import error; memory reliability 1F/3P | 3 |
| Agent 23 `ef6bf8d5@6d90200` | 3 | 1P/2xf; 1P; at-least-once 1 XPASS | 0 |
| Agent 30 `6f0ef84a@b9d75ad` | 3 runners | see §7 | 1 false success (A17) |
| Agent 24 `ab1896cc@2d8278b` | 3 | canonical gates 1 XPASS/2P/4xf; admission 18 XPASS/9P/5xf; poisoning 13 XPASS/4P/1xf | 0 |
| Agent 13 `493ae8e6@95bc87f` | 2 | 2 import errors | — |
| Agent 19 `10181e62@cdfd498` | 3 + checker | invariant 17 XPASS/12P/6xf; claim hygiene 44P/1s; autonomy gate 10 passed; checker exit 0 | 0 |
| Agent 29 `b5b8fb28@85f2eda` | 2 | 7F/448P and 11F/882P | 18 |

Real failures by cause (Agent 2's classification; node ids in `agent02-candidate-independent.txt` and `agent02-candidate-independent-full.txt`):

| Cause | Tests | Agents |
|---|---|---|
| optional work erases required success (F-5.02) | 13 | 15, 21, 25, 10 |
| goal not terminal on denied/failed/unverifiable work (F-5.03) | 5 | 6, 21 |
| replan / plan-version laundering (F-5.04) | 7 | 15 |
| C08/G06 contradiction, unresolved (F-5.10) | 7 | 6 |
| later success not attempted; stale avoid (F-5.10) | 7 | 15, 3, 10 |
| Agent 3 strategy-achievement contract (11), OBS-1 (3), C07 crash (1) (F-5.15) | 15 | 3, 14 |
| plan schema does not admit an optional marker (F-5.26) | 1 | 15 |
| red-team boundary cases (F-5.16) | 10 | 15 |
| other outcome-truth, invariant, boundary and catalog cases (F-5.17) | 13 | 10, 3 |
| harness controls (F-5.12) | 18 | 29 |
| stale characterisation / control tests (F-5.18) | 6 | 17, 4, 14 |
| API drift / behaviour change (`KeyError`, `AttributeError`, `not_run` vs `skipped`, `failed` vs `skipped`, simulated crash not raised) (F-5.21, F-5.22) | 7 | 6, 3, 14, 10 |
| memory-promotion control ("genuine success must still produce prefer") | 1 | 4 |
| CI contract (F-5.25) | 2 | 27 |
| **total** | **112** | |

## 12. Exact unrun / missing gates

* Every CI cell on every SHA (no workflow exists) — §14.
* F07b on every branch and on the candidate.
* Agent 6 legacy on the candidate: `test_r3_g03_denial_provenance.py`, `test_outcome_truth_round2_2.py`, `test_redteam_outcome_chains.py`, `test_memory_legacy_revalidation.py` (import errors).
* Agent 15 `test_redteam_agent15.py`; Agent 14 `test_evaluation_framework.py`; Agent 13 both files; Agent 10 catalog parity (9 errors, 15 skips).
* Agent 22's Issue #45 gate, Agent 29's two control files, Agent 19's autonomy gate and Agent 30's three runners are **not in the candidate tree**; they were run from their owners' branches on a disposable copy.
* Agent 22's Issue #45 gate on `5c505a4` (production tree identical; not re-run).
* M-F03 (pattern gone), M-F06 (never mutated), full-suite sensitivity of the 17 GREEN hunks of §10.2, coverage of the candidate suite (only the named-gate coverage run was made).

## 13. Issue #61 exit criteria

| # | Criterion | Status | Evidence |
|---|---|---|---|
| 1 | Agent 1 confirms canonical branch, conflict matrix, ADR review | **NOT MET** | §3; no `candidate/*` ref; no Agent 1 confirmation after Agent 6's publication |
| 2 | every named gate is an ordinary passing test with exact node id, none skipped or xfailed | **MET for the candidate's own 24 + 12 nodes** (both tips, default and `--runxfail`); **NOT MET** for `[NOTSET]` (skipped), F07b (missing), Agent 22/29/30 gates (failing or absent from the tree) | §5–§8 |
| 3 | full suite passes with skip/xfail accounting explained and reviewed | suite passes on both tips; accounting in §8; 2 of 3 skips are gate-relevant and unresolved | §8 |
| 4 | F10 child-import attestation proves the intended source tree and crash point | **MET on `5c505a4`**, not on `e0905fd` | §7, §9 F-5.10 note, `agent02-candidate2-f10-child-setup.txt` |
| 5 | F07b, Agent 22 cases, Agent 30 external-state checks, poisoned-memory tests pass | **NOT MET**: F07b missing; Agent 22 6/38 fail; Agent 30 `candidate_pass: false` + A17; Agent 24's poisoned-memory gates pass only as strict XPASS on a foreign branch | §7 |
| 6 | a real GitHub Actions run succeeds on that exact SHA | **NOT RUN** | §14 |
| 7 | Agent 28 independently issues PASS | **NOT ISSUED** | Agent 28's four files on the candidate: 1 passed, 2 strict XPASS, 1 xfailed; no verdict |

## 14. CI matrix — every cell NOT RUN

| SHA | workflow | run | check |
|---|---|---|---|
| `e0905fd` | none (`.github` 0 files) | none | commit status `total_count=0` |
| `5c505a4` | none | none | `total_count=0`; PR #62 "no checks reported" |
| `d03f4b0` | none | none | not queried |
| `main` `77dad38` | none | none | not queried |

`gh workflow list` and `gh run list` are empty for the repository.

## 15. Risk

| Risk | Level | Why |
|---|---|---|
| The candidate is treated as "13 of 13 gates hold" while three agents reproduce over-blocking and two reproduce non-terminal goals | high | F-5.02, F-5.03; the candidate's gates are narrower than the requirement |
| Replan laundering ships unnoticed | high | F-5.04; no named gate |
| The F11 gate is cited as closure of the F11 concern while the authorization half is untested by the gate | high | F-5.05 |
| A green local suite is mistaken for CI evidence | high | F-5.08; no workflow exists |
| The canonical SHA changes under the auditors' feet | medium | F-5.01 |
| 137 requirements are met but their owners' gates still book them as xfail and are absent from the candidate | medium | F-5.11 |
| Subprocess gates other than F10 still do not attest what the child imported | medium | F-5.12; Agent 6's F-R4-08 |

## 16. Recommended action

1. Agent 1: confirm one immutable canonical SHA (create `candidate/reliability-2026-12-05` at a named commit) and freeze it; state whether it is `5c505a4` or a successor.
2. Agent 6 (sole production writer): fix optional-work over-blocking (F-5.02), goal terminality for denied/failed/unverifiable work (F-5.03), and add a gate for replan/plan-version laundering (F-5.04). Do not convert any gate to an ordinary pass before its independent reproducer is green.
3. Agent 6: make the F11 probe assert "executed without approval" per sub-predicate (F-5.05); keep the conjunction only as an additional assertion.
4. Agent 6: remove the empty `UNFIXED_GATES` parameter set (or give it a real gate) and fix the `test_escape_via_symlink_blocked` fixture collision (F-5.13).
5. Agent 19 / any agent: write F07b as an ordinary test (approve `dest=A`, retarget to `dest=B`, assert rejection) and land it in the candidate tree (F-5.09).
6. Agents 22, 29, 30, 19, 24, 17, 4, 28, 23, 3: re-baseline the strict xfails that now pass on the candidate (137 nodes) and the stale characterisation tests (5 nodes); port the gates that should be part of the candidate suite (Agent 22's Issue #45 gate in candidate mode, Agent 29's two control files, Agent 19's autonomy gate).
7. Agent 6 / Agent 27: land a workflow that runs the named-gate manifest and the full suite on the canonical SHA; until then criterion 6 stays NOT RUN.
8. Agent 28: run the independent verdict on the frozen SHA after items 1–7.

## 17. Integration notes

* No production file, shared gate or other agent's file was edited. New files are limited to this report, `docs/coordination/agent-evidence/agent-02/agent02-candidate-*`, `agent02-candidate2-*`, and five uniquely named tools.
* Overlap: `tests/test_issue18_audit_regressions.py`, `scripts/audit_issue18_repro.py` and `pyproject.toml` changed on the candidate between the two measured tips (Agent 6, `83f42ce`). Agent 2's F10 demo reads the probe and is therefore reported separately for each tip.
* Foreign branches advanced during the audit (Agent 17 `da18e49` → `4058763`, docs only; Agent 6 `8959ba2` → `5c505a4`). Every ledger row names the head that was actually executed.

## 18. Limitations

* Local runs only; no CI. Results are valid for the two SHAs and the environment in §1.
* The candidate's three new gate files (`test_round3_release_gates.py`, `test_canonical_outcome_contract.py`, `test_false_success_end_to_end.py`) were executed but not audited line by line for vacuity; Agent 29's vacuous-assertion control covers four other files.
* Hunk excision is a sensitivity measure, not a correctness proof: a GREEN hunk may be redundant with another hunk, and an INCONCLUSIVE hunk (10 in run A) was not evaluated.
* The wide gate set for GREEN hunks is seven files, not the full suite.
* Real failures in other agents' files are reported as measured; Agent 2 did not determine for every one whether the cause is product behaviour, API drift or a stale expectation. The classification in §11 is Agent 2's reading of the assertion text.
* Agent 30's `claim_status_diagnostic_only` values are diagnostics, not verdicts, and are not counted as false successes.

## 19. Evidence index (`docs/coordination/agent-evidence/agent-02/`)

| File | Content |
|---|---|
| `agent02-candidate-tree-identity.txt` | SHAs, trees, refs, `candidate/*` listing, PR head |
| `agent02-candidate-native.txt`, `agent02-candidate2-native.txt` | native full-suite counts and skip lines for `e0905fd` / `5c505a4` |
| `agent02-candidate-named-gates-e0905fd.txt`, `agent02-candidate-named-gates-5c505a4.txt` | 24 named nodes, outcomes in default and `--runxfail` mode, issue-18 nodes, marker census |
| `agent02-candidate-gate-modules-default.txt`, `agent02-candidate-gate-modules-runxfail.txt` | 86 passed / 1 skipped in both modes |
| `agent02-candidate-independent.txt`, `agent02-candidate-independent-full.txt` | 62 foreign files on `e0905fd`, classification, uncapped lists |
| `agent02-candidate2-independent.txt` | Agents 19, 29, 30 on `5c505a4` |
| `agent02-candidate-agent22-gate.txt` | Agent 22 Issue #45 gate: candidate mode, default mode, probe-absent control |
| `agent02-candidate-f11-subprobe.json`, `agent02-candidate-f11-gate-masking.txt`, `agent02-candidate2-f11-gate-masking.txt` | F11 sub-predicates and masking demo |
| `agent02-candidate-symlink-gate-skip.txt`, `agent02-candidate2-symlink-gate-skip.txt`, `agent02-candidate-vacuous-skip.txt`, `agent02-candidate2-vacuous-skip.txt` | skip paths |
| `agent02-candidate-f10-child-setup.txt`, `agent02-candidate2-f10-child-setup.txt` | F10 child-setup demo on both tips |
| `agent02-candidate-indoubt-probe.json` | IN_DOUBT text probe (task `failed`, step `failed`, goal `active`) |
| `agent02-candidate-skip-accounting.txt` | the three skips |
| `agent02-candidate-f07b-absence.txt` | F07b search across all branches |
| `agent02-candidate-mutation-sensitivity.txt`, `agent02-candidate-gate-under-mutation.txt` | Round-4 mutations on the candidate, probe dicts |
| `agent02-candidate-hunk-sensitivity-round.txt`, `agent02-candidate-hunk-sensitivity-r3.txt`, `agent02-candidate-hunk-sensitivity-f.txt` | hunk excision (§10) |
| `agent02-candidate-ci.txt` | CI state |
| tools | `agent02_candidate_independent.py`, `agent02_candidate_hunk_sensitivity.py`, `agent02_candidate_hunk_summary.py`, `agent02_candidate_hunk_summary_f.py`, `agent02_named_gate_nodes.py`, `agent02_strict_xpass_plugin.py`, `agent02_candidate_classify.py`, `agent02_candidate_full_lists.py` |

## 20. Publication status

| Item | Outcome |
|---|---|
| Report and evidence | committed as `50ec55751b7d7be55e5afda9e9be3adc6c0e6d37` and pushed to `origin/arena/01f52669-arion` (`451534d..50ec557`, exit 0) |
| Issue #61 comment | not attempted — this token is denied issue comments (Issues #32 and #45 returned HTTP 403 "Resource not accessible by integration"; Issue #61 has 0 comments) |
| Complete response in the PR conversation | PR #30: https://github.com/yashmitvats1-hash/Arion/pull/30#issuecomment-7436688395 (`gh pr comment 30 --body-file`, exit 0) |
| Pointer on the candidate PR | PR #62: https://github.com/yashmitvats1-hash/Arion/pull/62#issuecomment-7436690376 (`gh pr comment 62 --body-file`, exit 0) |
| Report PR | none — this session may push only `arena/01f52669-arion`; the registry entry is this file |
| Publication record | `docs/coordination/agent-evidence/agent-02/agent02-issue61-publication.txt`, added by the publication-outcome commit |
| Merge / release | none. No PR was merged; no release or deployment was made |
