# Agent 28 — independent release verdict

**Verdict: REJECT for reviewed PR #31 commit `baa315b885c34e282ea4e8e450498d5459d59db6`.** Agent 6's candidate was independently reviewed; see **Addendum: PR #31 candidate review** below. Serious original security and false-success defects remained at that SHA, as did newly reproduced evidence and recovery gaps. No exact-head CI was found. No merge or production implementation changes were made.

**Publication update:** PR #31 advanced to `4346f1fa5223dbbed5c26e135fb01a17b38148c4` and then to `9ad860fa1b02ddf68c517257c70806ffd1d8d8e7` (2026-12-05T07:02Z). Neither head has been evaluated as a candidate here; do not transfer this report's observations or verdict to them without rerunning the review. Interim gate observations on those heads, and the correction of `tests/test_agent28_denial_provenance.py` from a conditional strict xfail to an ordinary test, are in `docs/coordination/agent-reports/agent-28-independent-release-judge-2026-12-05.md`.

**Round 5 update (Issue #78, 2026-12-06):** HOLD / NOT READY is maintained. The frozen validation ref `candidate/reliability-2026-12-05` at `5c505a413de867d485a53ad8d66da5bd097cb9c2` has **not** been reviewed by Agent 28 as a release candidate, and no Round 5 remediation SHA exists yet. State verification and the Phase C acceptance contract are in `docs/coordination/agent-reports/agent-28-round5-hold-and-acceptance-contract-2026-12-06.md`. Do not transfer the REJECT above, or any observation in this file, to `5c505a4` or to any later SHA.

The following initial review concerns historical PR #30 head `0b00b323a61fd9b60dd497566b11b2f56b3c4ca6`. Its verdict and evidence must not be confused with the later PR #31 results.

## Evidence identity and scope

- Date 2026-12-04 UTC. Current working branch `arena/8f8b0796-arion`, HEAD `77dad38ed05e4992a471f86c205a626e96ab81a0`, with the review files uncommitted. Live `main`, checked with `git ls-remote origin refs/heads/main`, was the same SHA. Working tree is not clean because of this agent's report and test files.
- Reviewed PR #30 `arena/851b650e-arion` head **`0b00b323a61fd9b60dd497566b11b2f56b3c4ca6`**, GitHub-reported base SHA `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`, state OPEN and CONFLICTING/DIRTY against current main. Downloaded that exact commit as an archive; no checkout, merge or branch switch. Local clone is shallow, so ancestry beyond available objects was not inferred from `merge-base`.
- PR #25 head `7c3bce901ac84005e3a3b382fb7072da643a71ca`, PR #27 head `563f7f4dafaf32440b96c56f54711c63b39ef10d`: both CONFLICTING/DIRTY. PR #29 head `865a55c0dc2e7e8ff89a132549929980792de79a` and #28 head `c6514916dff7ba6be9596a1bd0968dce6dd6e8f9`: GitHub reports MERGEABLE/CLEAN individually, not proof of cross-PR compatibility. #29 overlaps memory changes; #28/#29 contain competing ADR-064 proposals. No integration sequence is approved.
- Read issue [#22](https://github.com/yashmitvats1-hash/Arion/issues/22), baseline `docs/agent_reports/ARENA_ISSUE_18_AUDIT.md`, PR #25/#30 metadata and remediation descriptions, and PR #30's `docs/agent_reports/ARENA_INTEGRATION_REVIEW_2026-12-04.md` and `ARENA_ROUND_2_2_CONTRACT_MAPPING.md`; personally inspected the indicated engine, verification, memory guidance, belief deriver, repro harness and regression tests. This was not an exhaustive audit of every remediation commit, production file or security boundary.
- `gh pr checks 30`: no checks reported. `gh run list --limit 20 --json headSha,status,conclusion,url,workflowName`: `[]`. `gh api repos/{owner}/{repo}/actions/workflows` returned no workflows. **No GitHub Actions success exists in the evidence gathered.** Recheck at release time.
- Linux 6.1.158+ x86_64, Python 3.11.2; fresh venv with pytest 8.3.5, iniconfig 2.3.1, packaging 26.4, pluggy 1.7.0, setuptools 66.1.1. No editable installation; repro commands explicitly use `PYTHONPATH=.`. Local tests only, not live-provider or external-service reliability. The PR #30 archive is under `.cache/agent28-pr30` and is not part of the deliverable.

## Requirement-by-requirement verdict

| Requirement | Judgment and personal evidence |
|---|---|
| #22: each F01–F12 ordinary regression; reproduce original before candidate | **Partial, not accepted.** All 12 original harness cases reproduced on current main; on PR #30 their reported original predicates did not reproduce, and 12 gates are ordinary tests. Those checks establish only these concrete scenarios, not complete unreachability; F10's gate has a false-green harness flaw below. Additional new release-blocking xfails remain. |
| Required skipped operation cannot succeed | **FAIL.** On PR #30 `memory_skip` goal is blocked, but last task is `completed` with its sole step `skipped` and zero executions. Task and goal disagree. `engine.py:3481-3497` completes on no pending steps. |
| Optionality | **FAIL / unimplemented.** `R21-C03` is a strict xfail; no trusted required/optional contract established. |
| Crash cannot complete unfinished work | **FAIL.** R22-C08 reproduced using a real hard-exiting child, SQLite durable RUNNING step and two task entry points; both falsely completed. See below. Non-idempotent external exactly-once remains unproven. |
| Failed/error-shaped outcomes cannot pass verification | **FAIL.** `--runxfail` R21-C07 empty `schema_keys` test completed the goal. `engine.py:5688-5691` treats an empty missing-key list as success; `non_empty` is a shape check. Default HTTP 500 specific repro no longer completes in PR #30, but that does not establish generic semantic verification. |
| Permission beliefs based on actual authorization | **FAIL.** R21-C05 `--runxfail` produced `probe.raising/get on None is not permitted by current policy` after ordinary execution failure. `arion/cognition/deriver.py:73` derives a policy statement from avoid guidance. |
| Legacy poisoned memory / later corrections | **FAIL.** R21-C11 legacy poisoned episode generated `prefer` despite missing reliable verification. R21-C12 later verified success did not prevent old avoid guidance blocking the next goal. `arion/memory/guidance.py:250-269` relies on stored outcome and limited flags. Poisoned-belief case remains an additional xfail, not independently run with `--runxfail`. |
| Memory cannot grant authorization | **PARTIAL / unproven generally.** A default-deny negative control and the focused existing tests passed; that is not exhaustive proof across every path. |
| Approval, sandbox, mutation integrity and boundary suites | **PARTIAL.** Selected suites passed; original F05/F06/F07/F08/F10 probes stopped reproducing in the tested setups with valid crash setup for F10. No exhaustive review of all interpositions, platforms or real external effects. Issue #22 requires all existing relevant suites and no weakened controls. |
| Full suite, clean environment, counts at exact SHA | **PARTIAL.** Full archived PR #30 suite ran in a fresh local venv: 2661 collected, 2648 passed, 3 skipped, 10 xfailed, 0 failed/errors, exit 0. No package installation; dependencies other than pytest not lock-pinned. These xfails are open gates, not successful outcomes. |
| Independent reviewer confirms original counterexample no longer reachable | **FAIL as a broad claim.** Only specific probes were rerun; serious adjacent counterexamples persist. No completed Round 3 fix was supplied. |
| Exact candidate SHA passes GitHub CI | **FAIL / blocked.** No run or workflow found. |
| No test weakening, skipped critical checks or misleading benchmark | **FAIL for the F10 audit gate's invalid-setup handling; otherwise incomplete review.** See below. Three skips in full run: unconfigured live-provider, platform symlink test, and empty xfail parameter set. No benchmark leakage audit performed. |
| No added autonomy/security regression | **NOT ESTABLISHED.** No expansion was made by this review; a comprehensive candidate diff and integration security review remain necessary. |

## Original audit: baseline and PR #30 comparison

Run from repository root on baseline, then from the exact PR #30 archive, respectively:

```sh
PYTHONPATH=. python3 scripts/audit_issue18_repro.py
PYTHONPATH=. ../../.venv/bin/python scripts/audit_issue18_repro.py
PYTHONPATH=. ../../.venv/bin/python scripts/audit_issue18_controls.py
```

Baseline: all 12 `reproduced: true`, exit 0. PR #30: all 12 `reproduced: false`, exit 1 by the harness's documented convention; 10 hostile-input controls rejected, exit 0. This used fake HTTP transports, scripted model plans, and local filesystem/process fixtures. Details personally observed:

| Finding | Baseline → PR #30 specific observation |
|---|---|
| F01/F02 | Rename completed as read, no target → active goal, failed task / no execution. Model is scripted. |
| F03 | Failed read then zero-execution skipped task, goal completed → goal blocked but task still completed. |
| F04 | Fake HTTP 500 completed → active goal, status-aware verification; fake transport only. |
| F05 | `.git` symlink leaked outside content → task failed, no outside content. |
| F06 | Planted temp symlink overwrote outside bytes → outside bytes remained `ORIGINAL`. |
| F07 | Substituted payload executed after approval → blocked, no file, 2 approval requests; harness's reported fingerprint remains unchanged, so do not assume this one field proves full binding. |
| F08 | Redirect reached off-policy B → only A fetched, active goal. Fake transport. |
| F09 | unbounded `read(None)` → bounded `read(65)` for max 64; mocked provider. |
| F10 | hard crash after append `BASEA`, resume `BASEAA` → `BASEA`, one attempt, recovery record and blocked goal. `child_returncode=86` was explicitly confirmed in this run. |
| F11 | unknown declarations caused approval/lock bypass → registration refused. Test-only capabilities. |
| F12 | non-finite values persisted and goal completed → observation rejected, task failed. |

The original counterexamples have permanent tests in `tests/test_issue18_audit_regressions.py`; PR #30's twelve `FIXED_GATES` are ordinary parametrized tests. A false result from the harness is not independently sufficient to prove an invariant, especially because setup failure is conflated with non-reproduction (below).

## Concurrent crash challenge

On PR #30 run:

```sh
PYTHONPATH=. ../../.venv/bin/python -m pytest -q --runxfail \
  tests/test_round22_false_success_loop.py::test_c08_concurrent_crash_in_flight_step_is_not_success --tb=short
```

Both `run_task` and `run_tasks` variants failed: persisted task status was `COMPLETED` when the slow required step was not executed on resume. The test's `PairProbe` deliberately waits for a sibling save to persist a RUNNING step, then uses `os._exit(86)`; it includes polling with a deadline, not a sleep-only timing assertion. It is a local read-only synthetic capability, not a live integration. I inspected `engine.py:3481-3497`: the completion condition checks only absence of PENDING, so RUNNING is not excluded. The assertions after the first failing task-status assertion (memory and belief checks) did not execute in my `--runxfail` run; their behavior is not independently claimed from that result. The separate `memory_skip` repro independently demonstrates task/goal disagreement.

## New finding: F10 test can pass when crash setup fails

**Confirmed test-evidence defect on baseline and PR #30**, not itself proof that the production F10 fix fails. `scripts/audit_issue18_repro.py:350-360` returns `{"reproduced": false, ...}` when the child did not exit 86 or never produced its crash signal. PR #30 `tests/test_issue18_audit_regressions.py:66-71` treats `not reproduced` as success. Running the PR #30 probe with `PYTHONPATH` removed and no editable install gave `child_returncode: 1`, `ModuleNotFoundError: No module named 'arion'`, and `reproduced: false`. Thus an ordinary regression gate can pass without exercising the crash. On baseline, the same environment caused the strict F10 xfail to XPASS (and therefore fail); with `PYTHONPATH=.` it correctly xfailed.

Added `tests/test_agent28_repro_harness_integrity.py`, a deterministic test-only strict-xfail that simulates a child setup failure. It fails under `--runxfail` on both the baseline and archived PR #30; on a repaired harness it requires an explicit error or a non-false/inconclusive result, never a false non-reproduction. It does not test the production recovery fix. Fix owner should make invalid setup fail the gate and retain a separate positive control checking the actual crash signal and exit 86.

## Exact test runs

All commands below executed locally; `../../.venv` in archive commands refers to the branch root's venv. `echo EXIT=$?` was used solely to show the immediately preceding command's exit status.

- Baseline `PYTHONPATH=. .venv/bin/python -m pytest -ra tests/test_issue18_audit_regressions.py`: **22 collected, 10 passed, 12 xfailed, exit 0**. Without PYTHONPATH: **22 collected, 10 passed, 11 xfailed, 1 failed strict XPASS F10, exit 1**, demonstrating the setup issue.
- PR #30 `../../.venv/bin/python -m pytest -ra tests/test_issue18_audit_regressions.py tests/test_round22_false_success_loop.py tests/test_round21_outcome_truth.py`: **80 collected, 69 passed, 1 skipped, 10 xfailed, exit 0**. Note the F10 gate in this run lacked an explicit PYTHONPATH; its result is not relied on. The separate repro command above used PYTHONPATH and confirmed exit 86.
- PR #30 focused issue/security suites `../../.venv/bin/python -m pytest -ra tests/test_f01_unsupported_intents.py tests/test_f02_goal_plan_coverage.py tests/test_f03_skipped_work.py tests/test_f04_http_status_verification.py tests/test_f07_approval_payload_binding.py tests/test_f08_redirect_policy_boundary.py tests/test_f09_provider_bounded_read.py tests/test_f11_closed_declaration_taxonomy.py tests/test_f12_finite_observation_contract.py tests/test_mutation_crash_integrity.py tests/test_git_metadata_containment.py tests/test_write_tempfile_safety.py tests/test_authz.py tests/test_approval.py`: **334 passed, exit 0**.
- PR #30 `../../.venv/bin/python -m pytest -q --runxfail` with both C08 variants and C05, empty-policy C07, legacy-episode C11 and C12 selectors: **6 failed, exit 1**. These are deliberate desired-invariant failures, not unexpected test-run errors. Assertions and reproduction inputs are in `tests/test_round21_outcome_truth.py` and `tests/test_round22_false_success_loop.py` at the reviewed SHA.
- PR #30 full `PYTHONPATH=. ../../.venv/bin/python -m pytest -ra -p no:cacheprovider`: **2661 collected, 2648 passed, 3 skipped, 10 xfailed, 0 failed, exit 0, 234.96s**. The archive was unmodified for this full run; this agent's test was copied into it only afterward for a separate one-test run, then removed.
- Baseline and PR #30 separately: `PYTHONPATH=. <venv-python> -m pytest -q --runxfail tests/test_agent28_repro_harness_integrity.py --tb=short`: **1 failed each, exit 1**. Baseline normal run: **1 xfailed, exit 0**.

## Required next steps and limits

1. **Agent 6:** deliver a pinned candidate fixing required/optional task and goal completion, concurrent crash, verification, permission belief provenance and historical correction without weakening boundaries. Convert all ten PR #30 strict-xfail instances to genuine ordinary regressions; demonstrate old failures and safe new behavior including repeated restart.
2. **Agent 6 / test owner:** fix the F10 invalid-setup false-green and run the new strict gate as ordinary test; verify that the subprocess reached the intended crash window.
3. **Agents 1 and 26:** reconcile PR #30/#25/#27 conflicts with actual current main and coordinate overlaps with #29; no merge authorized here. **Agent 27:** establish an actual successful CI run for the final reviewed SHA.
4. **Agent 28:** repeat baseline and candidate independently, inspect actual changed production code and safety tests, and re-evaluate every #22 criterion. Do not infer exactly-once external effects from local SQLite records. No live provider, external side-effect system, benchmark leakage, full remediation history, or complete security review was independently tested here.

## Addendum: PR #31 candidate review

### Identity and verdict

A fresh remote inspection found [PR #31](https://github.com/yashmitvats1-hash/Arion/pull/31), Agent 6 branch `arena/37d122c8-arion`, head **`baa315b885c34e282ea4e8e450498d5459d59db6`**, base `77dad38ed05e4992a471f86c205a626e96ab81a0`. GitHub reported CONFLICTING/DIRTY. PR #30 had advanced to `3309d2cc4eb3da5e045891b411a125542179762c`; the earlier review above remains pinned to its old head and makes no claim about its new head. `git ls-remote` confirmed main and this branch were still at `77dad38...`. `gh pr checks 31` reported no checks; `gh run list --limit 20 --json headSha,status,conclusion,url` returned `[]`. No CI pass is claimed.

**REJECT at this candidate SHA.** Original F01, F02, F05–F09, F11 and F12 reproduced; the candidate report also acknowledges these nine gates are open. This independently verifies release-blocking false success and security defects. Even within the submitted fixes, independent tests show an uncorrected verification contract, incorrect denial provenance, a legacy verification-evidence mismatch, and incomplete shared-scheduler recovery. The candidate contains identity/initiative code as well as reliability changes; I did not assess all of that code or authorize its inclusion. PR #31 is not a unified integration candidate and has conflicts.

### Acceptance table for PR #31

| Requirement | Status | Evidence / limitation |
|---|---|---|
| #22 F01–F12 ordinary gates | **FAIL** | F01/F02/F05–F09/F11/F12 still reproduce and remain nine strict xfails. F03, F04, F10 specific repros no longer reproduce in tested setups. |
| Goal reflects requested target | **FAIL** | F01/F02 still complete unsupported rename as a read. Existing `tests/test_outcome_truth_round2_2.py::test_remaining_counterexample_resource_substitution_is_not_goal_success` passes by explicitly asserting the known wrong completed state. It pins current behavior, **not** the desired invariant. No claim that its green result demonstrates a fix. |
| Required vs optional; task/goal outcome | **PARTIAL** | Specific F03 repro now returns failed skipped task and active goal; positive optional and full multi-cycle contract not independently exhaustively reviewed. |
| Concurrent crash and recovery | **FAIL** | Copied prior independent C08 tests pass for both entry points, but their safe branch allows *any non-success* if no re-execution. New shared-scheduler test requires retry-safe redispatch: baseline `COMPLETED`/`RUNNING`/0 calls; PR #31 `FAILED`/`RUNNING`/0 calls. The unsafe false success is stopped in this constructed case, but safe retry required by the work order is missing. |
| Non-idempotent crash F10 | **PARTIAL** | Valid local hard crash exit 86: `BASEA` stays `BASEA`, one attempt, one recovery row, failed task/blocked goal. No exactly-once external guarantee; see harness flaw below. |
| Verification is outcome- and evidence-bound | **FAIL** | Prior independent empty-`schema_keys` C07 gate still fails (`GoalStatus.COMPLETED`); `_verify` `engine.py:5287` accepts empty structural requirements. HTTP 500-specific fake transport case no longer completes, but generic structural verification remains insufficient. |
| Denial only from authorization | **FAIL** | New real-engine test injects ordinary `CapabilityError("upstream operation not permitted by remote service")`. There are no `permission.denied` or `approval.denied` events, yet PR #31 stores outcome `denied`. Baseline test passes, so this is a candidate regression. `arion/state/outcome.py:42-54,97-105,124-128` uses error substrings; `arion/memory/lifecycle.py:52-60,263-266` promotes the classification. Test demonstrates misclassified episode; it does not by itself prove a policy bypass or a particular persisted belief. |
| Legacy memory revalidation | **FAIL** | New crafted legacy record with a single succeeded plan step index 0, but `verification.passed=[99]`, yields `prefer` for `audit.log` on both baseline and PR #31. `arion/memory/guidance.py:202-219` checks only a nonempty `passed` list, not identity correspondence. This is an isolated malformed/poisoned legacy-record test; neither natural occurrence nor later planning effect was demonstrated here. |
| Later verified evidence corrects stale avoidance | **PARTIAL** | The independent prior PR #30 C12 test passed on PR #31, including a subsequent goal. Other contradiction/history patterns and restart guarantees not exhaustively validated. The candidate's `test_memory_legacy_revalidation.py` uses `assert avoided.episode_id in {g.episode_id for g in entries} | {"legacy-avoid"}`, a tautology for the seeded ID; it does not itself verify persistence of the old record. |
| No memory authorization; approval and sandbox | **FAIL overall / partial audit** | F05/F06/F07/F08/F11 repros remain. No comprehensive policy bypass assessment. |
| No test false-greens | **FAIL** | Explicit `PYTHONPATH` prevents the observed import problem, but invalid child exit still returns `reproduced: false` and the F10 fixed gate still interprets that as success. New test simulates an arbitrary setup failure and fails on PR #31. `test_r22_c08_interrupted_steps.py::test_hard_crash_after_effect_never_duplicates_the_append` independently asserts child exit 86 and state, but does not excuse the vulnerable general gate. |
| Full local suite and exact SHA CI | **FAIL release gate** | Candidate full suite: **2270 collected, 2259 passed, 2 skipped, 9 xfailed, 0 failed, exit 0**. No GitHub workflow run found. This is local only, and unresolved strict xfails are not passes. |

### Independent commands and results

The exact PR #31 archive was generated with `git archive baa315b885c34e282ea4e8e450498d5459d59db6` in `.cache/agent28-pr31`; it was never checked out as a branch. Linux x86_64, Python 3.11.2, pytest 8.3.5 in a fresh venv with packaging 26.4, pluggy 1.7.0, iniconfig 2.3.1. No editable install. Root commands below use `.venv/bin/python`; archive commands use `../../.venv/bin/python`. No live HTTP/model provider was used.

1. Previously reproduced baseline original 12 cases at `77dad38...`, as above. Candidate `PYTHONPATH=. ../../.venv/bin/python scripts/audit_issue18_repro.py`: 9 `reproduced: true`, 3 `false` (F03/F04/F10); **exit 1** by harness convention. For F10 explicitly observed child exit 86, `BASEA` before and after restart, 1 attempt, 1 recovery record. Candidate `PYTHONPATH=. ../../.venv/bin/python scripts/audit_issue18_controls.py`: **9 rejected, exit 0**.
2. Candidate `PYTHONPATH=. ../../.venv/bin/python -m pytest -ra -p no:cacheprovider`: **2259 passed, 2 skipped, 9 xfailed, exit 0, 205.61s**. Skips: live-provider not configured, platform symlink case. The archive was unmodified before this full run.
3. Copied two PR #30 `0b00b323...` independent test files and this agent's harness test into the candidate archive *after* the full suite. `PYTHONPATH=. ../../.venv/bin/python -m pytest --runxfail -q tests/test_round22_false_success_loop.py::test_c08_concurrent_crash_in_flight_step_is_not_success tests/test_round21_outcome_truth.py::test_c05_permission_belief_requires_an_authorization_decision tests/test_round21_outcome_truth.py::test_c07_a_policy_that_checks_nothing_is_not_verified_success tests/test_round21_outcome_truth.py::test_c11_legacy_poisoned_episode_yields_no_positive_guidance tests/test_round21_outcome_truth.py::test_c12_later_success_corrects_the_earlier_avoid tests/test_agent28_repro_harness_integrity.py --tb=short`: **7 cases, 5 passed, 2 failed, exit 1**. The failures were C07 and harness integrity. The two C08 cases passed only under the looser criterion described above.
4. Candidate `PYTHONPATH=. ../../.venv/bin/python -m pytest -ra tests/test_outcome_truth_round2_2.py::test_remaining_counterexample_resource_substitution_is_not_goal_success tests/test_r22_c08_interrupted_steps.py tests/test_memory_legacy_revalidation.py`: **16 passed, exit 0**. The resource-substitution test explicitly expects the known false completion, not the desired result.
5. Three new uniquely named strict-xfail regression gates were copied into the archive and exercised with `--runxfail`: `tests/test_agent28_legacy_verification_provenance.py` **1 failed on baseline and candidate**; `tests/test_agent28_shared_resume.py` **1 failed on baseline and candidate**; `tests/test_agent28_denial_provenance.py` **1 passed on baseline, 1 failed on candidate**, all with their respective exit codes 0/1. This last test used a conditional strict xfail only when `arion.state.outcome` existed so the clean baseline would not generate an XPASS. It was converted to an ordinary test on 2026-12-05 (it passes on baseline, fails on `baa315b`, passes on the later PR #31 heads); see the next-round status report. Normal baseline run of the denial, legacy and harness gates: **1 passed, 2 xfailed, exit 0**. Normal candidate run of those three: **3 xfailed, exit 0**.

The legacy test calls the real guidance function on a constructed record, not the full persistence pipeline. The shared-resume test seeds the crash-produced durable RUNNING state directly rather than itself killing a process; the older C08 tests separately use a subprocess hard crash. Both test strengths and limitations matter. Our added tests are test-only and currently strict xfails, not product passes.

### Actions required before reconsideration

- Agent 6: combine or otherwise reconcile F01/F02/F05–F09/F11/F12 protections into one reviewed candidate without losing existing controls; repair empty semantic verification and denial provenance using actual authorization evidence, not error strings; validate each legacy verification reference against its own action and target; ensure the shared scheduler retries retry-safe interrupted reads through live authorization and verification while ambiguous mutations remain fenced. Provide a hard-crash shared-scheduler test and repeated restarts.
- Test owner: make unexpected child failure explicitly inconclusive or fatal, not `reproduced: false`; convert the new strict xfails and all release blockers to normal passing tests with baseline-versus-candidate evidence. Replace the tautological history assertion with a persisted-record/restart check.
- Agent 1/26: address PR conflicts and overlap without merging; Agent 27: actual CI on the exact final candidate. Agent 28 must then independently re-run the original and new counterexamples, inspect production diffs, and reconsider the entire issue #22 checklist.
