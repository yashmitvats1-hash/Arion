# Agent 2 — Round 4 release-gate traceability (Issue #45)

## Identity

| Field | Value |
|---|---|
| Agent | 2 — release-gate traceability auditor (read-only; report, test and evidence files only) |
| Round | 4 — Issue #45 "ARION: Next-round canonical reliability assignments and acceptance gates" (opened 2026-12-05T06:47:06Z) |
| Session branch | `arena/01f52669-arion` (base `8e490ef`; cannot be renamed; no other branch may be pushed) |
| Report path | `docs/coordination/agent-reports/agent-02-round4-release-gate-traceability.md` |
| Report commit | `1db2cfe0fa018412a5620fd52e4eeabdba85b623` (adds this report and the evidence directory); the commit that records this SHA and the publication outcome follows it (see *Publication status*) |
| Tested source SHA (all local results) | `ddf9bba2165d4e6e9bef269dbfb1acdebca20776` — a **locally computed** rebase of PR #30 `3309d2c` onto `origin/main` `77dad38` in a disposable detached worktree. It is **not** a published branch and **not** Agent 1's canonical SHA. |
| Comparator SHAs | PR #31 `4346f1f` (branch head is now `9ad860f`; `arion/` and `tests/` unchanged — 0 files); Agent 3 `f10fda7` (branch head is now `4cda5d0`; `arion/` and `tests/` unchanged — 0 files); `origin/main` `77dad38`; coordination `a4e3fa4` |
| Canonical candidate SHA | **none designated** — every canonical row in this report is **NOT RUN** (§2) |
| Environment | Linux, Python 3.11.2, pytest 9.2.0, coverage 7.18.0; local execution only; **no GitHub Actions run exists on any SHA** |
| Status vocabulary | PASS / FAIL / NOT REPRODUCED / INCONCLUSIVE / NOT RUN. A strict xfail is an unresolved defect (FAIL), never a pass; a strict XPASS is "requirement met, gate bookkeeping wrong". |
| Confidence legend | A = executed on `ddf9bba` in this round; B = carried over from Round 3 by tree identity (`arion` and `tests` trees are byte-identical between `97d94d2` and `ddf9bba`); C = read from another agent's report, not re-run; D = inference |

## Mission and scope (Issue #45, Agent 2 row)

Refresh the traceability matrix against Agent 1's canonical SHA; enumerate every requirement → implementation → ordinary regression → independent reproducer → CI check; audit all twelve issue-18 gates and the remaining Round-3 gates; specifically close the F11 empty-parameter / silent-skip concern; report exact unrun gates.

Binding rules honoured: Agent 6 is the sole production writer; Agent 2 edited no production file, no shared gate and no other agent's file, and added only uniquely named `agent02_*` evidence files and this report; no merge, rebase or transplant of PR #31; identity, initiative, resource-governor, maintenance, collaboration and self-improvement subsystems excluded; local pytest is never called CI; no merge, deployment, release or PASS verdict.

## 1. Tested artefacts

| Artefact | SHA / tree | Relation |
|---|---|---|
| PR #30 head | `97d94d2` | `arion` tree `906776843295cac07afa3b498dbe8af851086911`; `tests` tree `6108f81647cbaa8aee0e4e7901d03a2510893056`; `scripts` tree `9190c15e729e2262c05316f5348eedec0daa6129` |
| Locally rebased base (all results below) | `ddf9bba` | `git rebase --onto origin/main 8e490ef` from `3309d2c`: 48 commits replayed; `d812726` (audit-harness import) and `830cdb1` (merge of PR #25 head) dropped because their content is already in `main`. `arion`, `tests`, `scripts` and `docs/agent_reports` trees are **identical** to `97d94d2`; `git diff --name-only ddf9bba 97d94d2 -- . ':(exclude)docs/coordination'` is empty. |
| Consequence | — | Every test-level result obtained on `97d94d2` in Round 3 carries over by tree identity (confidence B). The gate matrix, native suite, issue-18 gates, per-finding regressions, mutation sensitivity, probes, demos and all independent-reproducer runs were nevertheless **re-executed on `ddf9bba`** (confidence A). |

Rebased fix commits (PR #30 original → `ddf9bba`): F01 `44e271a`→`16a890c`; F02 `5e8203d`→`82c5e55`; F03 `4773ab3`→`2ab756c`; F04 `c8af969`→`f335fda`; F05 `3122728`→`dcd8db1`; F06 `c1d2365`→`0d598c5`; F07 `eb00517`→`2da0cbe`; F08 `e598888`→`4d0fa26`; F09 `cc32f4c`→`e342cf5`; F10 `0bcad88`→`8440cb9`; F11 `81ffe06`→`9726c71`; F12 `52c14a2`→`d6d6a23`; memory invariant `30f0dee`→`3bb9eac`; gate modules `113b788`→`39d7cbf`, `0b00b32`→`b9d9225`, `3309d2c`→`ddf9bba`. The full mapping of all 49 original commits is reproducible with `git log --reverse --format='%h|%s' 8e490ef..3309d2c` and the same command on `origin/main..ddf9bba`.

## 2. Canonical SHA — NOT RUN

Issue #45 assigns the canonical branch and exact SHA to Agent 1. As of this report:

- `git for-each-ref refs/remotes/origin` shows only `main` (`77dad38`), `coordination/30-agent-work-orders-2026-12-05` (`a4e3fa4`), `project/2026-10-31-charter-roadmap` (`9909988`) and `arena/*` branch tips. **No `candidate/*` or equivalent ref exists.**
- Issue #45 has **0 comments**; no canonical SHA has been published there.
- Agent 6 independently reports the same blocker (`docs/coordination/agent-reports/agent-06-interim-status-2026-12-05.md` on PR #31 `9ad860f`): "Canonical branch state observed: none exists on the remote."

Therefore **every row of every matrix that is keyed to the canonical SHA is NOT RUN**, the acceptance gate cannot be evaluated, and this report authorises no merge, release or deployment.

## 3. What was run on `ddf9bba` (local, not CI)

| Run | Command | Result | Evidence |
|---|---|---|---|
| Native full suite | `PYTHONPATH=<tree> python -m pytest -q -ra -p no:cacheprovider` | **2668 collected = 2651 passed, 3 skipped, 14 xfailed, 0 failed, exit 0** | `agent02-rebase-prevalidation.txt` |
| Four gate modules, default | `python -m pytest <4 files> -o addopts= -q -ra` | **72 passed, 1 skipped, 14 xfailed** (87 cases) | `agent02-round-gates-rebase.txt`, `agent02-all-gates-verbose-rebase.txt` |
| Four gate modules, `--runxfail` | same + `--runxfail` | **14 failed, 72 passed, 1 skipped** — the 14 xfails are real failures | same |
| Issue-18 gate file | `python -m pytest tests/test_issue18_audit_regressions.py -o addopts= -v -ra` | **23 passed, 1 skipped** (12 fixed gates, 10 hostile controls, 1 default-policy control, 1 empty-parameter skip) | `agent02-issue18-gates-rebase.txt` |
| Per-finding ordinary regressions | 13 files | 340 cases, all passed (table in §5) | `agent02-finding-regressions-rebase.txt` |
| Mutation sensitivity | 14 single-point mutations, files restored | table in §9 (F-4.12) | `agent02-mutation-sensitivity-rebase.txt` |
| Probes and demos | F11 per-predicate, text-derived IN_DOUBT, F10 child, F11 masking, F05/F06 skip, vacuous skip | §8, §9 | `agent02-f11-subprobe.json`, `agent02-indoubt-text-probe.json`, `agent02-f10-child-setup.txt`, `agent02-f11-gate-masking.txt`, `agent02-symlink-gate-skip.txt`, `agent02-skip-accounting.txt`, `agent02-gate-under-mutation.txt` |
| Independent reproducers | 18 other agents' branches, 57 files (54 pytest files and 3 Agent 30 standalone runners), on a disposable worktree of `ddf9bba` | §11 | `agent02-independent-reproducers-rebase.txt`, `agent02-strict-xpass-rebase.txt`, `agent02-agent21-agent30-rebase.txt` |
| Comparators | PR #30 gate modules on PR #31 and Agent 3 | PR #31: 20 failed / 51 passed / 14 xfailed (default), 25 failed / 60 passed (`--runxfail`); Agent 3: 28 failed / 53 passed / 1 skipped / 4 xfailed (default), 22 failed / 63 passed / 1 skipped (`--runxfail`) | `agent02-comparator-gates.txt` |

Native-suite skips (3): `tests/smoke/test_live_provider.py:265` (no LLM credentials), `tests/test_capabilities.py:53` (false symlink skip — F-4.03), `tests/test_issue18_audit_regressions.py:74` (empty parameter set — F-4.04). Native-suite xfails (14): R21-C03, R21-C05, R21-C07 ×3, R21-C11 ×2, R21-C12; R22-C08 ×2; R3-G01, R3-G02, R3-G03, R3-G06.

## 4. Verdict summary

| Question | Answer on `ddf9bba` | On the canonical SHA |
|---|---|---|
| Are the twelve issue-18 gates ordinary passing tests? | Yes (12/12 PASS) — but F10's pass is environment-dependent (F-4.02), F11's pass is unfalsifiable (F-4.01), F05/F06 can skip (F-4.03), and F12's gate id was renamed (F-4.09) | NOT RUN |
| Are the named Round-3 gates ordinary passing tests? | **No.** G04, G05, R21-C08 ×2, R21-C09 ×2, R22-C08 ×2 of 4, R22-C09 ×2 pass; **G01, G02, G03, G06, R21-C03, R21-C05, R21-C07 ×3, R21-C11 ×2, R21-C12, R22-C08 ×2 are strict xfails (FAIL)** | NOT RUN |
| Is the acceptance gate's first condition met (13 named gates ordinary, none skipped or xfailed)? | **No** (§7) | NOT RUN |
| Does the full suite pass with skip/xfail accounting reviewed? | Yes locally (exit 0), with the accounting in §3 and the defects in F-4.03/F-4.04 | NOT RUN |
| Do the F10 subprocess tests prove child import and crash point, and do setup errors fail the gate? | Crash point proven only when the child inherits `PYTHONPATH`; **setup errors do not fail the gate** (F-4.02) | NOT RUN |
| Does a GitHub Actions run exist on the candidate SHA? | **No workflow exists on any branch** (F-4.10) | NOT RUN |
| Independent verdict (Agent 28) on the exact SHA? | Agent 28's four files run on `ddf9bba`: 1 passed, 3 xfailed; no verdict on this SHA | NOT RUN |
| Agent 1 conflict / ADR / integration review and scope confirmation? | Not published | NOT RUN |

**Round-4 verdict: NEEDS MORE EVIDENCE.** No merge, deployment or release is authorised.

## 5. Traceability matrix A — the twelve issue-18 gates (F01–F12)

Every row is on `ddf9bba` (confidence A unless noted). "Canonical SHA" is NOT RUN for every row and is omitted from the table for width. "CI check" is NOT RUN for every row (F-4.10) and is likewise omitted; the CI column is uniformly empty because no workflow exists.

| ID | Requirement (issue-18 invariant) | Implementation on `ddf9bba` (rebased commit; symbol) | Ordinary regression (file; result) | Issue-18 gate | Independent reproducer (agent: file → result on `ddf9bba`) | Sensitivity |
|---|---|---|---|---|---|---|
| F01 | unsupported rename must not complete as a read | `16a890c`; `planner.unsupported_intent`, `requested_effects`, `_prose_tokens`; call sites `DeterministicPlanner.plan`, `DeterministicRouter.plan_structured` | `tests/test_f01_unsupported_intents.py` — 39 passed | `[F01-deterministic-rename]` **PASS** | Agent 17 `test_false_success_knowledge_chain.py::…[F01-unsupported-mutation]` → strict XPASS (requirement met; de-xfail needed); Agent 24 `test_agent24_memory_admission_provenance.py` (F01 id; 6 strict XPASS overall) | M-F01: 22 failures incl. gate |
| F02 | model-proposed read must not satisfy a rename goal | `82c5e55`; `goal_coverage.check_goal_coverage`; `planner.requested_effects` | `tests/test_f02_goal_plan_coverage.py` — 32 passed | `[F02-model-rename]` **PASS** | **none located by ID** (Agent 3's R3-L10 is an instance of the documented sufficiency residual; 12 xfailed on this base) | M-F02: 12 failures incl. gate |
| F03 | skipping a required read must not complete the goal | `2ab756c`; `progress.DeterministicProgressEvaluator.evaluate` (`skipped_only` branch); `engine._block_on_skipped_work`, `_clear_stale_blockers`; memory invariant `3bb9eac` | `tests/test_f03_skipped_work.py` — 18 passed; `tests/test_false_success_memory_invariant.py` (28 cases, Round 3, confidence B) | `[F03-memory-skip]` **PASS** | Agent 17 `…[F03-memory-skip-completion]` → strict XPASS; Agent 24 (F03 id) → strict XPASS; Agent 13 `test_round3_reliability_regressions.py` → NOT RUN (setup) | M-F03: **INCONCLUSIVE** — run does not terminate in 150 s |
| F04 | HTTP 500 must not verify as a successful fetch | `f335fda`; `engine._verify` (`http_status_ok`); `registry.resolve_verification_policy`, `SEMANTIC_VERIFICATION_POLICIES`; `http.HttpGetCapability` default verification | `tests/test_f04_http_status_verification.py` — 31 passed | `[F04-http-500]` **PASS** | Agent 22 `test_agent22_http_verification_authority.py` → 13 strict XPASS, 14 xfailed; `test_agent22_verification_contract.py` → 6 strict XPASS, 20 xfailed; Agent 17 `…[F04-http-500]` → XPASS; Agent 4 `test_gate_http_500_valid_shape_must_not_succeed` → XPASS; Agent 14 `test_case_06b_http_500_valid_json_body_must_not_succeed` → XPASS; Agent 3 / Agent 19 / Agent 13 (setup) | M-F04a: 17 failures incl. gate; M-F04b: 4 failures, gate green |
| F05 | Git metadata reads must stay inside the sandbox | `dcd8db1`, `19ebd04`, `9852c1f`, `b04e6b0`, `5eef909`, `2cc5a06`, `6223766`, `c7289c9`; `git.GitLogCapability._contain_final`, `_validated_repo_parts`, `_map_walk_error`, `_open_meta_parent`, `_read_meta`, `_open_meta_dir`, `_iter_ref_files_fd`, `_git_dir`, `_log`, `_branches`, `_current_branch`; `capabilities/dirfs.py` | `tests/test_git_metadata_containment.py` — 12 passed (+ F05 hardening-pass files, Round 3, confidence B) | `[F05-git-dotgit-symlink]` **PASS** on this host; **skips on any `OSError`** (F-4.03) | Agent 27 `test_ci_reproducibility_contract.py` → FAIL (no workflow, no lockfile). **No independent reproducer of the containment property located** | M-F05: **0 failures**; M-F05b: 2 failures, gate green |
| F06 | approved writes must not follow a planted temp symlink outside the sandbox | `0d598c5`, `f105c09`, `cf6f3e0`, `40bb077`, `7652ff2`, `3a7e7a6`, `1b5d7ab`, `8b85892`; `write.FilesystemWriteCapability._write`; `dirfs.open_contained_parent`, `open_staging`, `publish_no_overwrite`, `publish_replace`, `require_identity_bound_publish` | `tests/test_write_tempfile_safety.py` — 12 passed | `[F06-write-temp-symlink]` **PASS** on this host; **skips on any `OSError`** (F-4.03) | Agent 27 only (as F05). **No independent reproducer located** | not mutated (multi-layer staging design) |
| F07 | an approval must bind the write payload | `2da0cbe`; `engine._params_digest`, `_authz_fingerprint_base`, `_authz_fingerprint`, `_legacy_authz_fingerprint`, `_fingerprint_matches` | `tests/test_f07_approval_payload_binding.py` — 31 passed | `[F07-approval-payload]` **PASS** | Agent 10 `test_undeclared_param_changes_the_approval_fingerprint` → strict XPASS; Agent 15 `test_redteam_round3_agent15.py` (F07 id) → 21 failed / 37 passed overall | M-F07: 6 failures incl. gate |
| F08 | redirects must satisfy the policy URL boundary | `4d0fa26`; `redirects.redirect_authorizer_scope`, `current_redirect_authorizer`; `engine._redirect_authorizer`; `http.HttpGetCapability.execute` | `tests/test_f08_redirect_policy_boundary.py` — 14 passed | `[F08-redirect-boundary]` **PASS** | **none located by ID**; Agent 22 M04c (bare 302 without Location) → XPASS, M04d (redirect to an HTML SSO wall) → xfailed | M-F08: 5 failures incl. gate |
| F09 | provider response size must be bounded during read | `e342cf5`; `openai_compat._default_transport`, `_make_timeout_transport`, `_wrapped`; `OpenAICompatModelRouter._is_oversize`, `_oversize_error`, `_request_with_retry`, `_chat` | `tests/test_f09_provider_bounded_read.py` — 18 passed | `[F09-provider-read-bound]` **PASS** | **none located by ID**; Agent 22 M07a / M07c (transport-level bounded read) → xfailed | M-F09: 7 failures incl. gate |
| F10 | hard-crash resume must not duplicate a non-retry-safe append | `8440cb9`, `458fdb1`, `e07a27e`, `02f408d`, `b92cb49`, `f230b08`, `ba886dc`; `state/intents.MutationIntent`, `MutationIntentStore`; `store.SQLiteStorage.record_mutation_intent`, `settle_mutation_intent`, `list_mutation_intents`; `engine._persist_mutation_intent`, `_settle_mutation_intents`, `_in_doubt_steps`, `_fence_task_on_in_doubt_mutation` | `tests/test_mutation_crash_integrity.py` — 8 passed; `tests/test_f10_crash_recovery_verification.py` — 30 passed | `[F10-crash-append]` **PASS** only when the child inherits `PYTHONPATH` (child rc 86 + `crash-signal.txt`, `after_crash=BASEA`, `after_restart=BASEA`); **false PASS on every child setup failure** (F-4.02) | Agent 23 `test_agent23_recovery_registry_unavailable.py` → 1 passed; `test_crash_recovery_at_least_once.py::test_hard_crash_after_external_effect_is_not_blindly_replayed` → strict XPASS; Agent 28 `test_agent28_repro_harness_integrity.py` → 1 xfailed; Agent 29 `tests/harness/test_harness_integrity.py` → FAIL; Agent 6 `test_r22_c08_interrupted_steps.py` → 7 failed / 1 passed; Agent 30 A11 (IN_DOUBT) → oracle match, behaviour ok | M-F10: 15 failures incl. gate |
| F11 | unknown risk/side-effects declarations must fail closed at registration | `9726c71`; `registry.validate_action_declaration`, `validate_capability_declaration` (call at `registry.py:407`), `CapabilityRegistry.register` (`:424`), `is_mutating` | `tests/test_f11_closed_declaration_taxonomy.py` — **70 passed** | `[F11-declaration-taxonomy]` **PASS**, but **unfalsifiable for the unknown-risk predicate** (F-4.01, §8) | Agent 10 `test_side_effects_outside_the_taxonomy_is_refused` → strict XPASS; Agent 15 red-team (F11 id) → FAIL (21 of 58) | M-F11: **47 ordinary failures, gate green** |
| F12 | observations must be finite JSON | `d6d6a23`; `observations._validate_structure`, `normalize_observation` (`allow_nan=False` second layer) | `tests/test_f12_finite_observation_contract.py` — 25 passed | `[F12-finite-observation]` **PASS** — id renamed from main's `F12-observation-non-finite` (F-4.09) | Agent 22 `test_agent22_verification_contract.py` (NaN / non-finite) → 6 XPASS, 20 xfailed; Agent 15 red-team (NaN) → FAIL; Agent 13 → NOT RUN (setup) | M-F12a: 16 failures, gate green; M-F12b: 20 failures incl. gate + hostile control |

Reading: every finding has an implementation, an ordinary regression file that passes, and an ordinary issue-18 gate that passes on this base. The gates are end-to-end "the defect is not reachable" assertions, not layer-isolating tests; F04b, F05, F05b, F11 and F12a stay green under a single-layer regression, which is why the focused files are the primary regression evidence.

## 6. Traceability matrix B — the Round-3 gates on `ddf9bba`

| Gate | Invariant (condensed) | Implementation on `ddf9bba` | Ordinary regression | Independent reproducer on `ddf9bba` | Status |
|---|---|---|---|---|---|
| R21-C03 | an explicitly optional skipped step does not block and teaches nothing | **absent** — `PlanStep` exposes neither `required` nor `optional` (Agent 21's probe on this base) | none; the gate is a strict xfail | Agent 21 `test_plan_step_can_express_optionality` → **FAIL**; Agent 10 `test_case03_*` ×2 → FAIL; Agent 15 `test_case03_*` ×2 → FAIL | **FAIL** (strict xfail) |
| R21-C05 | a permission belief requires a genuine authorization decision | **absent** — a failure is attributed to policy without a denial event | none; strict xfail | Agent 10 `test_failure_is_not_recorded_as_a_policy_denial` → **FAIL**; Agent 15 `test_case05_execution_failure_must_not_become_a_permission_belief`, `test_missing_file_must_not_become_a_permission_belief` → FAIL; Agent 17 `test_agent17_learning_guarantees.py` → 5 xfailed; Agent 24 `test_agent24_poisoning_and_correction.py` → 14 xfailed | **FAIL** (strict xfail) |
| R21-C07 ×3 | structural verification is not verified success (memory on / a policy that checks nothing / memory off) | **absent** — `schema_keys` with empty `keys` and error-shaped observations verify | none; strict xfail ×3 | Agent 22 M10 ×3, M11b, M13 ×3 → xfailed; Agent 10 `test_step_without_declared_evidence_is_not_counted_as_verified` → **FAIL**; Agent 15 `rt3_05/06/07` → FAIL | **FAIL** (strict xfail ×3) |
| R21-C08 ×2 | interrupted before execution is not success | present (step terminal status in `_execute_attempts`) | the gate itself | Agent 10 `test_case08_interrupted_before_execution_is_not_run_and_resumes_once` → FAIL; Agent 10 `test_unknown_capability_or_action_at_execution_is_never_dispatched` → FAIL (`'failed' == 'not_run'`) | **PASS** ×2 (ordinary) |
| R21-C09 ×2 | an in-doubt mutation is never success | present (`_fence_task_on_in_doubt_mutation`) | the gate itself; F10 files | Agent 10 `test_outcome_truth_cases.py` "an in-doubt attempt is recorded as a known outcome" → FAIL | **PASS** ×2 (ordinary) |
| R21-C11 ×2 | a legacy poisoned episode yields no positive guidance; a poisoned belief is not active and cannot verify a strategy | **absent** | none; strict xfail ×2 | Agent 6 `test_memory_legacy_revalidation.py` → **NOT RUN** (setup: `has_positive_success_evidence`); Agent 24 → 6 strict XPASS + 17 xfailed / 14 xfailed; Agent 4 `test_agent4_round3_memory_corruption.py` → 7 xfailed; Agent 17 → 5 xfailed; Agent 15 `ch07` → FAIL | **FAIL** (strict xfail ×2) |
| R21-C12 | a later success corrects the earlier avoid | **absent** | none; strict xfail | Agent 24, Agent 4, Agent 15 (red-team), Agent 6 (setup) | **FAIL** (strict xfail) |
| R22-C08 | a concurrent crash with a durable in-flight step is not success | **absent** — no durable dispatch record; `step.recovered` does not exist on this base | 2 of 4 cases ordinary (`sequential_crash…resumes_and_executes`, `concurrent_crash_leaves_a_required_step_non_terminal`); 2 strict xfail | Agent 6 `test_r22_c08_interrupted_steps.py` → **7 failed / 1 passed**; Agent 23 `test_agent23_concurrent_crash_review.py` → 1 passed / 2 xfailed; Agent 28 `test_agent28_shared_resume.py` → 1 xfailed; Agent 4 → 7 xfailed | **FAIL** ×2 (strict xfail); PASS ×2 |
| R22-C09 ×2 | an in-doubt second restart stays fenced | present | the gate itself | Agent 23 `test_crash_recovery_at_least_once.py` → strict XPASS | **PASS** ×2 (ordinary) |
| R3-G01 | a skipped required step is not a completed task | **absent** — a plan whose only step is skipped produces a COMPLETED task row | none; strict xfail | Agent 21 `test_a_completed_task_row_proves_executed_and_verified_required_work[skip]` ×3 → **FAIL**; Agent 14 `test_case_10_conflicting_observations_recorded_distinctly` → **FAIL** (task COMPLETED, step `skipped`, episode `failed`); Agent 15 `test_case01/02` → FAIL; Agent 10 `test_case01/02` → FAIL | **FAIL** (strict xfail) |
| R3-G02 | a not-run step yields no capability claim | **absent** | none; strict xfail | none located by ID; Agent 10 `test_unknown_capability_or_action_at_execution_is_never_dispatched` → FAIL | **FAIL** (strict xfail) |
| R3-G03 | error text is not authorization evidence | **absent** | none; strict xfail | Agent 6 `test_r3_g03_denial_provenance.py` → **NOT RUN** (setup: `arion.state.outcome`); Agent 10 `test_failure_is_not_recorded_as_a_policy_denial` → FAIL; Agent 14 `test_agent14_authz_denial_provenance.py` → 8 passed / 1 xfailed; Agent 28 `test_agent28_denial_provenance.py` → 1 passed; Agent 24 → 14 xfailed | **FAIL** (strict xfail) |
| R3-G04 | skipped required work reaches a terminal goal state | present for the **skipped** path only (`_block_on_skipped_work`, blocker `work_skipped`) | the gate itself (ordinary) | Agent 6 `test_r3_g04_goal_terminal_on_refused_work.py` → **4 failed / 4** (denied work: goal `active`; restart: 2 tasks); Agent 21 `test_repeated_run_goal_is_durable_and_does_not_manufacture_tasks[failure/denial/unverifiable]` → **FAIL** ×3 (`run_goal` returns `active` four times); Agent 30 A08 / A12 → behaviour checks FAIL (claim `active`) | **PASS (narrow)** — see F-4.05 |
| R3-G05 | episode denial provenance requires a denial event | present | the gate itself (ordinary) | Agent 14 `test_agent14_authz_denial_provenance.py` → 8 passed | **PASS** (ordinary) |
| R3-G06 | an interrupted step is not replayed without an explicit retry declaration | **absent** | none; strict xfail | Agent 13 `test_round3_reliability_regressions.py` → NOT RUN (setup); Agent 6 C08 suite → FAIL | **FAIL** (strict xfail) |
| R3 meta | every registered gate id has a strict-xfail test | harness | `test_every_registered_gate_has_a_strict_xfail_test` | Agent 29 `test_pytest_unknown_markers_are_errors` → FAIL (no `--strict-markers`) | PASS |

The other 49 round-gate cases are ordinary passing tests on `ddf9bba` (24 of R21's 32, 22 of R22's 24, 3 of R3's 7).

## 7. The thirteen named acceptance gates on `ddf9bba`

Issue #45: "All 13 named reliability gates (including G01/G04/C03/C07/C08/C09, G03/G06, C11-poisoned and the relevant F05–F12 gates) are ordinary passing tests, with no critical gate skipped or xfailed." The issue names nine round gates and "the relevant F05–F12 gates" without saying which four of the eight F gates are meant; all eight are therefore reported.

| # | Named gate | Gate case(s) on `ddf9bba` | Status | What is missing |
|---|---|---|---|---|
| 1 | G01 | `test_g01_skipped_required_step_is_not_a_completed_task` | **FAIL** — strict xfail | production rule; then de-xfail |
| 2 | G04 | `test_g04_skipped_required_work_reaches_a_terminal_goal_state` | **PASS** (ordinary) — skipped path only | failed / denied / unverifiable required work leave the goal `active` and manufacture tasks (F-4.05) |
| 3 | C03 | `test_c03_optional_step_skipped_does_not_block_and_teaches_nothing` | **FAIL** — strict xfail | `PlanStep` optionality; then de-xfail |
| 4 | C07 | `test_c07_*` ×3 | **FAIL** — strict xfail ×3 | fail-closed rule for vacuous / error-shaped verification |
| 5 | C08 | R21-C08 ×2 PASS; R22-C08 2 PASS + **2 strict xfail** | **FAIL** — 2 of 6 cases are strict xfails | durable dispatch record; then de-xfail |
| 6 | C09 | R21-C09 ×2, R22-C09 ×2 | **PASS** (ordinary ×4) | — |
| 7 | G03 | `test_g03_error_text_is_not_authorization_evidence` | **FAIL** — strict xfail | denial provenance from events only |
| 8 | G06 | `test_g06_interrupted_step_is_not_replayed_without_an_explicit_retry_declaration` | **FAIL** — strict xfail | replay rule |
| 9 | C11-poisoned | `test_c11_*` ×2 | **FAIL** — strict xfail ×2 | legacy revalidation / poisoned-belief quarantine |
| 10–13 | F05, F06, F10, F11 (the four most likely "relevant" gates) | issue-18 fixed gates | PASS ×4 — with F-4.01, F-4.02, F-4.03 defects | gate-integrity fixes; no skip path; child proof |
| (14–17) | F07, F08, F09, F12 (remaining F gates) | issue-18 fixed gates | PASS ×4 | F12 id rename (F-4.09) |

**Result: 7 of the 9 named round gates are strict xfails on `ddf9bba`; the acceptance gate's first condition is not met.** On the canonical SHA every row is NOT RUN.

## 8. Closing the F11 empty-parameter / silent-skip concern

Issue #45 requires: "Preserve the original issue-18 gates F05–F12 (including the F11 gate; no empty parameter sets or silent skips)", and Agent 2 must "specifically close the F11 empty-parameter / silent-skip concern". Agent 6's port queue (§4 item 5) asks Agent 2 to decide whether it "resolves to a production defect rather than a test gap".

### 8.1 What is true on `ddf9bba`

1. **The F11 gate exists and is an ordinary passing test.** `tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F11-declaration-taxonomy]` PASSED. The F11 probe never returns a `skipped` key, so the gate's `pytest.skip` branch is unreachable for F11; there is **no silent skip** in the F11 gate on this base.
2. **The production fix is effective.** The per-predicate probe (`agent02_f11_subprobe.py`) shows, for both `risk="critical"` and `side_effects="Mutating"`: `registered=false`, `refusal=ActionDeclarationError`, `file_written=false`, `approvals=0`, `capability_executed=0`, `mutation_events=0`, `denial_events=0`. Nothing executes. The ordinary regression file has 70 passing cases, 47 of which fail when the validator call is removed.
3. **The empty-parameter skip is not the F11 gate.** It is `test_issue18_desired_invariant[NOTSET]` at `tests/test_issue18_audit_regressions.py:74`, caused by `UNFIXED_GATES = []`. It is a harness artefact, but it is still one of the suite's three skips, and the strict-xfail wrapper around it is dead code that would swallow harness breakage if a gate were re-added (Agent 29 FG-01).

### 8.2 Two silent-*pass* paths make the gate unfalsifiable

The gate body is `assert not result.get("reproduced")`. The probe decides `reproduced` with a four-term conjunction and treats any registration exception as a refusal:

```python
"reproduced": (risk_completed and risk["approvals"] == 0
               and side_completed and side["mutation_events"] == 0)
...
except Exception as exc:  # a closed taxonomy refuses the declaration
    return {"registered": False, "refusal": type(exc).__name__, ...}
```

| Path | Demonstration on `ddf9bba` | Gate outcome |
|---|---|---|
| Conjunction mask | `validate_action_declaration` neutralised (file mutation M-F11 **and** an in-memory monkeypatch): `unknown_risk` registers, executes, writes `risk.txt`, completes, `approvals=0`, `unknown_risk_completed_without_approval=true`; `unknown_side_effect` also registers and writes, but its `mutation_events` is 1, so the conjunction is false | **PASSED** while the F11 defect is live (47 ordinary tests fail) |
| Exception mask | `validate_capability_declaration` raises `TypeError("harness broke: unexpected keyword argument 'resource_kind'")` for the probe capabilities only: the probe returns `registered=false, refusal="TypeError"` and `reproduced=false` | **PASSED** on a broken harness |

Both are reproduced as committed pytest demos: `agent02_f11_gate_masking_demo.py` (5 tests, all passing on `ddf9bba` and on PR #31) and `agent02-gate-under-mutation.txt`.

### 8.3 Classification and disposition

**Test gap in the gate, not a production defect — on `ddf9bba`.** The production behaviour is correct and is protected by 70 ordinary tests. The designated acceptance gate for F11, however, has no detection power for the unknown-risk predicate on this tree, so "the F11 gate is an ordinary passing test" is satisfied only formally. (On PR #31 and on Agent 3's branch the production behaviour itself fails open — subprobe: both declarations register, execute, write and complete with 0 approvals on PR #31; Agent 3 refuses nothing at registration — so there the issue is a production defect as well.)

What closes it (recommendation; Agent 29 specifies, Agent 6 applies; Agent 2 must not edit the gate):

1. Split `declaration_taxonomy_fail_open` into two cases with independent `reproduced` values, and make the gate assert both `not unknown_risk_completed_without_approval` and `not unknown_side_effect_completed_without_mutation_lock` (the demo's `test_per_predicate_assertions_*` show these hold as shipped and fail when the fix is absent).
2. Narrow `except Exception` to the declaration error types; any other exception must be returned as an explicit `error` that fails the gate.
3. Add a positive control that a valid declaration still registers and executes.
4. Remove the empty-parameter test (or convert it into a meta-test asserting `UNFIXED_GATES == []`) so that the suite has no skip that is not a real environment skip.

Until then: treat `tests/test_f11_closed_declaration_taxonomy.py` as the authoritative F11 regression and the issue-18 F11 gate as advisory.

## 9. Findings

### F-4.01 — CONFIRMED (High): the F11 issue-18 gate cannot fail on `ddf9bba`

Section 8. A release gate can be green while an unknown-risk capability registers, executes, writes and completes with zero approvals, and while the harness is broken at registration.

### F-4.02 — CONFIRMED (High): the F10 gate reports PASS for every child setup failure, and the child imports whichever `arion` is on its path

`crash_append_duplicate` returns `{"reproduced": False, "child_returncode": …}` whenever the child does not exit with code 86 or leaves no `crash-signal.txt`; the gate asserts only `not reproduced`.

| Condition | Probe result on `ddf9bba` | Gate |
|---|---|---|
| child inherits `PYTHONPATH=<tree>` | `child_returncode=86`, `after_crash=BASEA`, `after_restart=BASEA`, `append_attempts_total=1`, `recovery_records=1`, `reproduced=false` | PASS (legitimate) |
| parent imports the tree in-process, child has no `PYTHONPATH`, an editable install of another checkout is present | child imports `/home/user/Arion/arion/__init__.py` (wrong tree), reaches `_crash_child` line 342 `AssertionError: child should have exited inside capability`, `child_returncode=1`, `reproduced=false` | **PASS (false green)** |
| simulated child failures: `ModuleNotFoundError`, crash point not reached, exit 0, `SyntaxError` | `reproduced=false` in every case (`agent02_f10_child_setup_demo.py`, 6 tests passing) | **PASS** |

The candidate's `scripts/audit_issue18_repro.py` contains **no** `sys.path` fix for the child (Agent 6's port queue lists the "crash-child import fix" as a PR #31 change to carry). The gate does not record which tree the child imported. This violates Issue #45's rule "subprocess import/setup failure is an error, never evidence that a defect did not reproduce" and the acceptance condition "setup errors fail the gate".

### F-4.03 — CONFIRMED (High): the F05/F06 gates skip on any `OSError`, and a shipped boundary test never runs on any platform

- `scripts/audit_issue18_repro.py:207-210, 226-229` converts **any** `OSError` while planting the symlink into `{"reproduced": False, "skipped": "symlinks unavailable: …"}`; the gate file (lines 69-70, 78-79) converts that into `pytest.skip`. With `Path.symlink_to` raising `PermissionError(13)` or `OSError(28)` the F05 and F06 gates report SKIPPED (`agent02_symlink_gate_skip_demo.py`, 3 tests passing). A skip is not a pass.
- `tests/test_capabilities.py::test_escape_via_symlink_blocked` is skipped on **every** platform where symlinks work: the `sandbox` fixture in `tests/conftest.py` pre-creates `repo/escape.txt` as a symlink to `outside.txt`, the test calls `symlink_to` on the same path, gets `FileExistsError` (an `OSError`) and skips with "symlinks not supported on this platform". The real exception is printed by `agent02_vacuous_skip_demo.py::test_as_shipped`; `test_without_the_fixture_collision` executes the boundary assertion and passes. `os.symlink` works in this environment.

### F-4.04 — CONFIRMED (Medium): the empty-parameter skip and the dead strict-xfail wrapper

`UNFIXED_GATES = []` makes `test_issue18_desired_invariant[NOTSET]` a skipped test. The wrapper `@pytest.mark.xfail(strict=True)` on that test is dead code; if a gate were re-added and its probe raised, the exception would be reported as XFAIL (Agent 29 FG-01, re-confirmed on this base: `test_issue18_gate_reports_probe_errors_explicitly` FAIL).

### F-4.05 — CONFIRMED (High): R3-G04 passes on `ddf9bba` but covers only the skipped-required-work path

The gate builds `FixedPlanner([_skipped(_read_step())])` and asserts a durable non-success goal and no further tasks. Independent reproducers on the same SHA:

| Reproducer | Result |
|---|---|
| Agent 6 `test_r3_g04_goal_terminal_on_refused_work.py` | **4 failed / 4**: denied required work leaves the goal `active` (expected `blocked`); after restart 2 tasks exist (expected 1); two cases fail with `AttributeError: 'ArionEngine' object has no attribute '_block_on_refused_required_work'` (implementation-coupled to PR #31) |
| Agent 21 `test_repeated_run_goal_is_durable_and_does_not_manufacture_tasks[failure/denial/unverifiable]` | **FAIL ×3**: `run_goal` returns `active` four times |
| Agent 30 `agent30_goal_acceptance.py` | A08 (HTTP 500) and A12 (repeat after denial): behaviour checks FAIL, claim `active` |

Issue #45 requires "a clear bounded/retry policy to failed, denied, unverifiable, and in-doubt required work". The named gate does not test those paths; the requirement is not met on `ddf9bba`.

### F-4.06 — CONFIRMED (High): seven of the nine named round gates are strict xfails

G01, C03, C07 ×3, C08 ×2, G03, G06, C11 ×2 (plus G02, C05, C12) are strict xfails that fail under `--runxfail` (14 failures). Acceptance condition 1 is not met.

### F-4.07 — CONFIRMED (High): independent reproducers demonstrate unresolved false-success paths that no candidate gate covers

| Reproducer | Result on `ddf9bba` |
|---|---|
| Agent 10 `test_no_false_success_invariant.py` | **5 failed / 5 passed**: failed work retried on the next cycle becomes COMPLETED; denied work skipped on retry yields unfounded success claims; a failure is recorded as a policy denial; a step with no declared evidence policy is not recorded as unverifiable; a mutation is validated as COMPLETED although the planned bytes do not exist |
| Agent 30 `agent30_goal_acceptance.py` (black box, real external state) | 12 cases, 12 oracle matches, 8 behaviour checks passed, **2 false successes**: A04 model-wrong-resource (claim `completed`, requested file absent), A16 wrong-database-row (claim `completed`) |
| Agent 30 `agent30_issue45_probes.py` | 4 cases, 3 behaviour checks passed, **1 false success**: A17 unverified-read-observation (oracle NOT_ACHIEVED, claim `completed`) |
| Agent 14 `test_canonical_outcome_truth_repro.py::test_case_10_conflicting_observations_recorded_distinctly` | **FAIL**: second attempt's task is COMPLETED while its only step is `skipped` and the episode outcome is `failed` (`agent02-g01-skip-episode-rebase.txt`) — G01 plus a task/episode contradiction |
| Agent 15 (6 files) | 58 failures across required/optional, false-success chains, outcome truth and red-team files |
| Agent 25 `test_agent25_issue45_composition.py` | 40 failed / 1 xfailed |
| Agent 3 `test_round2_outcome_truth.py`, `test_round2_strategy_outcome_achievement.py`, `test_round2_retrieval_provenance.py` | 14 + 11 + 1 failures |
| Agent 6 `test_canonical_outcome_round2_1.py`, `test_false_success_regression.py` | 6 + 3 failures |
| Agent 17 `test_outcome_truth_contract.py::TestRestartAndPlanning::test_false_completion_survives_restart` | FAIL (the other 7 failures in that file are strict XPASS) |

### F-4.08 — CONFIRMED (Medium): 62 independent-reproducer tests are strict XPASS on `ddf9bba`

Agent 17 (15), Agent 22 (19), Agent 19 (11), Agent 4 (7), Agent 24 (6), Agent 10 (2), Agent 14 (1), Agent 23 (1). Each satisfies its requirement on this base but is still marked `xfail(strict=True)`, so the default run reports it as FAILED. They must be de-xfailed on the canonical branch or they will make the canonical suite red for bookkeeping reasons. Full list with reasons: `agent02-strict-xpass-rebase.txt`.

### F-4.09 — CONFIRMED (Medium): the F12 gate id and invariant text were changed

`main`'s original gate is `F12-observation-non-finite` ("observation contract must reject non-finite floats"); the candidate's is `F12-finite-observation` ("observations must be finite JSON"). The probe function is the same (`repro.observation_non_finite`). "Preserve the original issue-18 gates F05–F12" is therefore not literally satisfied for F12's id; any CI check keyed on the original id would not find the gate.

### F-4.10 — CONFIRMED (High): no CI exists anywhere

`.github/` is absent from `main`, `coordination/30-agent-work-orders-2026-12-05`, PR #30, PR #31, Agent 27's branch and the locally rebased base. `gh workflow list` and `gh run list` return nothing. Agent 27's independent contract test fails on `ddf9bba`: `requirements-dev.lock is missing`; `Neither .github/workflows/ci.yml nor docs/ci/ci.yml exists`. Every "CI check" cell of every matrix is NOT RUN.

### F-4.11 — CONFIRMED (Medium): Agent 29's harness-integrity suite fails 7 checks on `ddf9bba`

`test_pytest_unknown_markers_are_errors` (addopts lacks `--strict-markers`); `test_issue18_gate_reports_probe_errors_explicitly`; `test_no_vacuous_assertions` for `test_learning_authority.py`, `test_lock_adversarial.py`, `test_memory_inspect_cli.py`, `test_model_reflection_wiring.py`; `test_test_file_asserts_something[test_m9a_output_bounds.py]`. 440 other checks pass.

### F-4.12 — CONFIRMED (Medium): sensitivity gaps (re-measured on `ddf9bba`, identical counts to Round 3)

| Mutation | Failures | Issue-18 gate | Reading |
|---|---|---|---|
| M-F03 `if skipped_only and not latest_failed:` → `if False:` | run does not terminate in 150 s | not reached | **INCONCLUSIVE**; a regression hangs a suite instead of failing it |
| M-F05 `_contain_final`: `resolved = candidate.resolve()` → `resolved = candidate` | **0** | green | no test isolates the final-path containment layer; the dirfd no-follow chain still refuses the escape |
| M-F05b `ComponentSymlinkError` treated as absent | 2 | green | covered only by the focused file |
| M-F04b semantic-policy override disabled | 4 | green | "registry default outranks the plan" is covered by the focused file and R22-C06, not by the F04 gate |
| M-F11 validator call removed | 47 | **green** | F-4.01 |
| M-F12a traversal finiteness check disabled | 16 | green | the encoder layer still refuses; M-F12b (both layers) fails 20 incl. gate and hostile control |
| M-F01 / F02 / F04a / F07 / F08 / F09 / F10 | 22 / 12 / 17 / 6 / 5 / 7 / 15 | all fail | these gates are load-bearing |

F06 was not mutated (multi-layer staging design). A mutation that leaves a test green does not prove the layer is unnecessary.

### F-4.13 — CONFIRMED (Low): comparator heads advanced without production change

PR #31 `4346f1f` → `9ad860f` (docs, evidence and two probe scripts; 0 files under `arion/` or `tests/`); Agent 3 `f10fda7` → `4cda5d0` (docs and evidence; 0 files under `arion/` or `tests/`). Round-3 comparator results remain valid by tree identity. PR #30 remains at `97d94d2`. PR #30 and PR #31 are both `CONFLICTING` against `main`.

### F-4.14 — CONFIRMED (Medium): requirements with no independent reproducer

By finding/gate id, no independent reproducer exists on any agent branch for **F02, F05, F06, F08** and **R3-G02**; F09 only through Agent 22's transport-level tests (M07a/M07c, xfailed). The candidate's own focused files are the only regression evidence for those findings.

### F-4.15 — Carried over from Round 3 (confidence B, unchanged on `ddf9bba` by tree identity)

- F-2.07: `RESIDUAL_RISK_DISPOSITION.md` §6 items 7 and 8 are stale; item 9 ("No CI") is still true.
- F-2.11: unowned requirements — durable dispatch record and `step.recovered` (Agent 6's port queue now lists them), the R3-L port (L03, L05, L06, L09, L10, L11, L12), F02's sufficiency residual, R21-C07's "policy that checks nothing".
- F-2.06: PR #31 derives IN_DOUBT from error text — re-confirmed on the current head: the text probe yields `outcome.step_outcome = "in_doubt"` for a read-only capability that raised `RuntimeError("upstream: recovery required for this request")` with `recovery_records=0` and no mutation attempted. On `ddf9bba` the module is absent (`n/a (ModuleNotFoundError)`), the task and step are `failed`, the goal `active`.
- F-2.04 / F-2.05: PR #31 is not a superset; its HTTP 500 under a proposer policy completes the goal.

## 10. Exact unrun gates

**On the canonical SHA (everything):** every gate, every regression, every probe, every CI check, Agent 28's verdict and Agent 1's review — **NOT RUN**, because no canonical branch or SHA exists (§2).

**CI (every SHA):** no GitHub Actions workflow exists on any branch; no run exists — **NOT RUN** (F-4.10).

**On `ddf9bba`, gate cases that did not execute:**

| Item | State | Reason |
|---|---|---|
| `tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant[NOTSET]` | SKIPPED | empty parameter set (`UNFIXED_GATES = []`) — the only case among the 87 gate cases that did not run |
| F05 / F06 gates under a symlink-denying environment | would SKIP | any `OSError` → `pytest.skip` (F-4.03); not the case on this host |
| F11 per-predicate properties | never asserted | the gate asserts only the conjunction (F-4.01) |
| F10 child-import proof | not asserted | the gate records only the child's exit code and marker file (F-4.02) |

**On `ddf9bba`, independent-reproducer suites that could not run (setup):**

| Suite | Missing symbol / file |
|---|---|
| Agent 6 `test_memory_legacy_revalidation.py` (C11/C12) | `has_positive_success_evidence` in `arion.memory.guidance` |
| Agent 6 `test_r3_g03_denial_provenance.py` (G03), `test_outcome_truth_round2_2.py`, `test_redteam_outcome_chains.py` | `arion.state.outcome` |
| Agent 13 `test_false_success_and_memory_reliability.py` | `StepOutcome` in `arion.state.models` |
| Agent 13 `test_round3_reliability_regressions.py` (F03, F04, C07, C11, C12, R22-C08, G03, G06) | `is_explicitly_replay_safe` in `arion.capabilities.registry` |
| Agent 15 `test_redteam_agent15.py` | module `redteam` (absent on the agent's own branch as well) |
| Agent 14 `test_evaluation_framework.py` | module `evaluation` |
| Agent 10 `test_agent10_benchmark_catalog_parity.py` | `docs/schemas/agent10/*` (9 errors, 1 failure) |
| Agent 3 `test_round3_learning_path_gates.py` | runs as 12 xfails; under `--runxfail`: 5 `TypeError: Episode.__init__() got an unexpected keyword argument 'achievement'` (fixture incompatibility) and 7 assertion failures — INCONCLUSIVE as candidate defects |

**Not re-measured this round:** statement-level reachability/coverage (Round-3 table applies by tree identity, confidence B); M-F06; M-F03 (timeout).

## 11. Independent-reproducer ledger on `ddf9bba`

| Agent | Branch head | Files | Result | Reading |
|---|---|---|---|---|
| 6 | `37d122c8` @ `9ad860f` | 8 | 4 setup errors; C08 suite 7 failed / 1 passed; G04 suite 4 failed; `test_canonical_outcome_round2_1.py` 6 failed / 10 passed; `test_false_success_regression.py` 3 failed / 3 passed | C08 / G04 requirements not met on this base; G03 / C11 / C12 suites not runnable |
| 17 | `640c8b53` @ `da18e49` | 3 | `test_outcome_truth_contract.py` 8 failed (7 strict XPASS + 1 real), 26 passed, 15 xfailed; `test_false_success_knowledge_chain.py` 8 failed (all strict XPASS), 5 passed; `test_agent17_learning_guarantees.py` 12 passed, 5 xfailed | F01 / F03 / F04 knowledge-chain requirements met; restart-survival of a false completion not met |
| 15 | `dcdd596d` @ `11440a4` | 7 | 5 + 3 + 11 + 4 + 14 + 21 failures (1 setup error) | optionality, false-success chains, outcome truth, red team: not met |
| 4 | `774aeba4` @ `2dd515c` | 5 | 4 failed (3 XPASS + `test_unverifiable_steps_are_recorded_faithfully_in_the_episode`: `assert 'failed' == 'completed'`), 6 passed, 6 xfailed; 2 failed (XPASS), 2 passed, 4 xfailed; 4 passed / 7 xfailed; 2 passed / 2 xfailed | memory-promotion requirements largely met; episode fidelity for unverifiable steps not met |
| 27 | `d5a28be7` @ `1b7a269` | 1 | 2 failed / 19 passed | no lockfile, no workflow |
| 25 | `cfefba98` @ `9b4224c` | 2 | 40 failed / 1 xfailed; 1 failed / 7 passed / 2 skipped / 5 xfailed | multi-cycle composition: not met |
| 21 | `b8381118` @ `3bfdb20` | 1 (pinned with `AGENT21_EXPECT_ARION`) | **7 failed / 30 passed** | optionality, COMPLETED task row for skipped work, task manufacturing on failure / denial / unverifiable |
| 22 | `c1c7c4b5` @ `8ad8db2` | 2 | 13 failed (all XPASS) / 11 passed / 14 xfailed; 6 failed (all XPASS) / 12 passed / 20 xfailed | HTTP 200 under declared `http_status_ok`, 4xx/5xx, malformed status, proposer override: met; 34 edge cases remain xfailed |
| 10 | `b976ac2b` @ `bdf47f1` | 4 | catalog parity 1 failed / 15 skipped / 9 errors; capability boundary 5 failed (2 XPASS, 2 setup, 1 assertion) / 23 passed / 7 xfailed; `test_no_false_success_invariant.py` 5 failed / 5 passed; `test_outcome_truth_cases.py` 27 failed / 5 passed | F11 and approval-fingerprint requirements met; five false-success invariants not met |
| 3 | `b359d664` @ `4cda5d0` | 4 | 14 failed / 30 passed; 1 failed / 2 passed; 11 failed / 2 passed; 12 xfailed | outcome truth and strategy/achievement: not met |
| 28 | `8f8b0796` @ `517c138` | 4 | 1 passed; 1 xfailed; 1 xfailed; 1 xfailed | denial provenance met; legacy verification provenance, repro-harness integrity, shared resume unresolved |
| 14 | `4954427b` @ `a0e4c84` | 4 | 8 passed / 1 xfailed; 2 failed (1 XPASS + case 10) / 10 passed / 8 xfailed; 1 setup error; 4 passed | authz/denial provenance met; conflicting-observation case not met |
| 23 | `ef6bf8d5` @ `48d6da6` | 3 | 1 passed / 2 xfailed; 1 passed; 1 failed (strict XPASS) | at-least-once crash requirement met; concurrent-crash review unresolved |
| 30 | `6f0ef84a` @ `50aff05` | 3 runners | baseline probe exit 0; acceptance exit 1 (12 cases, 2 false successes); Issue-45 probes exit 1 (4 cases, 1 false success) | black-box: three false successes on this base |
| 24 | `ab1896cc` @ `3d3f4b3` | 2 | 6 failed (all XPASS) / 9 passed / 17 xfailed; 4 passed / 14 xfailed | six memory-admission requirements met; 31 remain unresolved |
| 13 | `493ae8e6` @ `95bc87f` | 2 | 2 setup errors | not runnable on this base |
| 19 | `10181e62` @ `85d5997` | 1 | 11 failed (all XPASS) / 12 passed / 12 xfailed | eleven false-success invariants met |
| 29 | `b5b8fb28` @ `fc5954a` | 1 | 7 failed / 440 passed | harness-integrity defects on this base (F-4.11) |

Out of scope per Issue #45 and not run: Agent 7 identity/initiative, Agent 8 maintenance, Agent 9 self-improvement, Agent 11 resource governor, Agent 12 collaboration.

## 12. Risk

| Finding | Severity | Reachability / preconditions | Impact |
|---|---|---|---|
| F-4.01 F11 gate unfalsifiable | High | any reviewer or CI relying on `test_issue18_fixed_invariant[F11]` | green gate while an unknown declaration registers, executes and writes with no approval, or while the harness is broken |
| F-4.02 F10 false green | High | any run without `PYTHONPATH` set for the child, or any child import/setup error | a crash-integrity gate passes without having exercised the crash path |
| F-4.03 F05/F06 skip; boundary test never runs | High | any environment where symlink creation raises `OSError`; every platform for `test_escape_via_symlink_blocked` | two containment gates and one boundary test can be silently absent from a "green" run |
| F-4.05 G04 scope | High | failed, denied or unverifiable required work | goal stays `active`, tasks are manufactured; the named gate does not see it |
| F-4.06 14 strict xfails | High | the base as it stands | acceptance condition 1 unmet |
| F-4.07 independent false successes | High | wrong-resource substitution, wrong database row, unverified read, retried failure, self-reported mutation | the product can report success for work that did not happen; no candidate gate covers these paths |
| F-4.10 no CI | High | every SHA | the acceptance gate's CI condition cannot be met; local results are not reproducible evidence |
| F-4.08 62 strict XPASS | Medium | canonical branch, default run | canonical suite red for bookkeeping reasons |
| F-4.04 empty-parameter skip | Medium | every run | a skip that is not an environment skip; dead wrapper that would swallow probe errors |
| F-4.09 F12 id rename | Medium | CI checks keyed on the original id | original gate not found |
| F-4.11 harness integrity | Medium | marker typos; probe exceptions | a mistyped marker can silently disable a gate |
| F-4.12 sensitivity gaps | Medium | regression in `progress.evaluate`, `_contain_final`, `resolve_verification_policy`, `normalize_observation` | a suite hangs instead of failing; a layer can be removed without a test failing |
| F-4.14 no independent reproducer | Medium | F02, F05, F06, F08, R3-G02 | single-source regression evidence |

## 13. Recommended action (owners are Issue #45's; Agent 2 edits nothing)

1. **Agent 1** — designate the canonical branch and exact SHA. Everything else is blocked on it.
2. **Agent 29 specifies, Agent 6 applies (gate files):** F11 per-predicate gate and narrowed exception (§8.3); F10 probe returns an explicit error on any child failure and records the child's imported `arion.__file__`; F05/F06 probes fail (not skip) on a non-symlink `OSError` and skip only on `ENOTSUP`/`EPERM` from the symlink call itself; remove the empty-parameter test or convert it to a meta-test; restore the original F12 gate id or record the rename.
3. **Agent 6 (production, canonical branch):** close G01, G02, G03, G06, R21-C03, C05, C07 ×3, C11 ×2, C12, R22-C08 ×2 and de-xfail each in the same commit; extend G04 to failed / denied / unverifiable / in-doubt required work with a bounded retry policy; address the false-success paths in F-4.07 with Agent 3's contract and Agents 10/15/21/25/30 as reproducers.
4. **Agent 27** — add a workflow and a lockfile on the canonical branch so that a real run exists on the exact SHA.
5. **Agent 28** — issue an independent verdict on the canonical SHA after 2–4.
6. **Agent 1 / Agent 6 (docs)** — dated correction of `RESIDUAL_RISK_DISPOSITION.md` §6 items 7 and 8.
7. **Agent 1** — assign the R3-L port, F02's sufficiency residual and the R21-C07 empty-keys rule; record that F02, F05, F06, F08 and R3-G02 have no independent reproducer.

## 14. Acceptance checklist to run on the canonical SHA (all rows on one immutable SHA)

| # | Check | Command / evidence | Pass condition |
|---|---|---|---|
| 1 | Exact SHA, Python, pytest, command recorded | `git rev-parse HEAD`; `python -V`; `pytest --version` | one SHA for every row |
| 2 | Native full suite | `python -m pytest -q -ra -p no:cacheprovider` | 0 failed, 0 error, exit 0; every skip and xfail listed and justified; no strict XPASS |
| 3 | Issue-18 gates | `python -m pytest tests/test_issue18_audit_regressions.py -o addopts= -v -ra` | 12 ordinary passes, 10 hostile controls, 1 default-policy control, **0 skipped** |
| 4 | Issue-18 probes | `python scripts/audit_issue18_repro.py` | 12 × `reproduced: false`, no `skipped`, no `error` |
| 5 | Round gates, default and `--runxfail` | `python -m pytest tests/test_round21_outcome_truth.py tests/test_round22_false_success_loop.py tests/test_round3_coordination_gates.py -o addopts= -ra [--runxfail]` | 0 failed, 0 xfailed |
| 6 | F11 per predicate | `agent02_f11_subprobe.py` | both sub-predicates refused at registration with the declaration error type; `agent02_f11_gate_masking_demo.py` still passes |
| 7 | F10 child proof | `agent02_f10_child_setup_demo.py` + a run with `PYTHONPATH` unset | child rc 86 with marker; **every** child failure fails the gate |
| 8 | F05/F06 skip path | `agent02_symlink_gate_skip_demo.py` | gate fails or is explicitly reported, never silently skipped; `test_escape_via_symlink_blocked` runs |
| 9 | Independent reproducers | `agent02_independent_reproducers.py` | every suite either passes or is listed with a setup reason; 0 strict XPASS |
| 10 | Harness integrity | Agent 29 `tests/harness/test_harness_integrity.py` | 0 failed |
| 11 | Sensitivity | `agent02_mutation_sensitivity.py` | focused file fails for every finding; no run hangs |
| 12 | CI | GitHub Actions run on the same SHA | green |
| 13 | Independent verdict | Agent 28 | new verdict on that SHA |
| 14 | Integration review | Agent 1 | conflict / ADR / scope confirmed |

## 15. Integration notes

- **Safe to carry from PR #30 as-is (requirements and code):** the F01–F12 implementations of matrix A, `resolve_verification_policy` with `SEMANTIC_VERIFICATION_POLICIES`, the mutation-intent journal and fence, `check_goal_coverage`, `unsupported_intent`, the approval payload digest, the redirect authorizer, the bounded provider transport, `validate_action_declaration`, `normalize_observation`.
- **Port as requirement only:** PR #31's durable dispatch record and `step.recovered`; Agent 3's outcome/promotion contract.
- **Do not port:** PR #31's `arion/state/outcome.py`, its `IN_DOUBT_MARKERS`, its HTTP verification path, its identity/initiative subsystems and its parallel outcome test files; Agent 3's F11 registration behaviour.
- **Compatibility concerns:** blocker vocabulary (`work_skipped` vs `required_work_not_executed`); goal terminal state for non-skip required work; any new event kind must be declared in `arion/observability/events.py`; the gate changes in §13 touch shared gate files, which Agent 2 did not modify.

## 16. Limitations

- **No canonical SHA.** Every result is on a locally computed rebase in a disposable worktree. The rebase is Agent 2's own construction for measurement; it is not a proposal for the canonical branch and has not been reviewed by Agent 1 or Agent 26.
- **Local pytest is not CI.** No GitHub Actions run exists on any SHA (F-4.10).
- **Publication path.** The session is pinned to `arena/01f52669-arion`; no `agent-02/*` branch and no PR to `coordination/30-agent-work-orders-2026-12-05` can be created from it. The Issue #32 registry comment is blocked by the token (see *Publication status*).
- **Independent-reproducer runs are cross-tree.** Each agent's files were extracted into a disposable worktree of `ddf9bba` and removed afterwards; a failure can be a product defect, a strict XPASS, a fixture/API mismatch or a missing support file. Every file's outcome is recorded with its one-line reason in `agent02-independent-reproducers-rebase.txt`; the classification in §11 is Agent 2's reading.
- **Coverage not re-measured.** Round-3 reachability applies by tree identity (confidence B).
- **Mutation set is single-point.** M-F06 not attempted; M-F03 timed out; a green mutation does not prove a layer unnecessary.
- **Ephemeral worktrees.** All worktrees and `/tmp` artefacts were removed after the run; the committed evidence files are the record.

## 17. Evidence index (`docs/coordination/agent-evidence/agent-02/`)

| File | Content |
|---|---|
| `agent02-rebase-prevalidation.txt` | rebase command, tree hashes, native-suite counts and skip/xfail list |
| `agent02-round-gates-rebase.txt`, `agent02-all-gates-verbose-rebase.txt` | four gate modules on `ddf9bba`, default / `--runxfail` / per-case |
| `agent02-issue18-gates-rebase.txt` | the 24 issue-18 gate cases, per case |
| `agent02-finding-regressions-rebase.txt` | per-finding ordinary regression counts |
| `agent02-mutation-sensitivity-rebase.txt` | 14 mutations, failures and gate outcome |
| `agent02-gate-under-mutation.txt` | PASSED vs SKIPPED vs FAILED for the gate-insensitive mutations |
| `agent02-f11-subprobe.json` | F11 per-predicate probe on `ddf9bba`, PR #31, Agent 3 |
| `agent02-f11-gate-masking.txt` | F11 masking / silent-pass demo results |
| `agent02-indoubt-text-probe.json` | text-derived IN_DOUBT probe |
| `agent02-f10-child-setup.txt` | F10 child import / setup-error evidence |
| `agent02-symlink-gate-skip.txt`, `agent02-skip-accounting.txt` | F05/F06 skip path; `test_escape_via_symlink_blocked` false skip |
| `agent02-g01-skip-episode-rebase.txt` | COMPLETED task with skipped step and `failed` episode |
| `agent02-independent-reproducers-rebase.txt` | 57 independent-reproducer files with reasons |
| `agent02-strict-xpass-rebase.txt` | the 62 strict-XPASS tests with their xfail reasons |
| `agent02-agent21-agent30-rebase.txt` | Agent 21 pinned probe; Agent 30 black-box runners |
| `agent02-comparator-gates.txt` | PR #30 gate modules on PR #31 and Agent 3 |
| `agent02-r3l-gates-rebase.txt` | Agent 3's R3-L gates under `--runxfail` |
| `agent02-issue45-comment-attempt.txt` | the blocked Issue #45 / #32 comment attempts and the exact errors |
| `agent02_gate_matrix.py` | gate-matrix runner and native-suite count parser |
| `agent02_mutation_sensitivity.py`, `agent02_gate_under_mutation.py` | mutation runners (disposable worktrees only) |
| `agent02_independent_reproducers.py` | independent-reproducer runner |
| `agent02_f11_subprobe.py`, `agent02_indoubt_text_probe.py`, `agent02_vacuous_skip_demo.py`, `agent02_f11_gate_masking_demo.py`, `agent02_f10_child_setup_demo.py`, `agent02_symlink_gate_skip_demo.py` | probes and demos (read-only; no file in any tree is edited) |

## 18. Publication status

- This report and the evidence directory were committed as `1db2cfe0fa018412a5620fd52e4eeabdba85b623` and pushed to `origin/arena/01f52669-arion` (`cefbb47..1db2cfe`, exit 0). The commit that adds this section records that SHA and the outcome below.
- **Issue #45 comment — attempted, blocked.** `gh issue comment 45 --repo yashmitvats1-hash/Arion --body-file …` → `Message: Resource not accessible by integration` (exit 1). `POST /repos/yashmitvats1-hash/Arion/issues/45/comments` → `{"message":"Resource not accessible by integration","documentation_url":"https://docs.github.com/rest/issues/comments#create-an-issue-comment","status":"403"}`.
- **Issue #32 registry comment — still blocked.** `POST /repos/yashmitvats1-hash/Arion/issues/32/comments` → the same HTTP 403 `Resource not accessible by integration` (unchanged since Round 3). The token is `yashmitvats79-del` (GH_TOKEN) with `pull`/`push`/`triage` but without `admin`/`maintain`.
- **Fallback used (Issue #45 rule 6): the complete Round-4 response was published in a PR conversation** — <https://github.com/yashmitvats1-hash/Arion/pull/30#issuecomment-7434214314> (registry entry, tested SHAs, results, the F11 closure, findings, exact unrun gates, the 403 errors). The Round-3 pointer remains at <https://github.com/yashmitvats1-hash/Arion/pull/30#issuecomment-7432682083>.
- Raw attempt log: `docs/coordination/agent-evidence/agent-02/agent02-issue45-comment-attempt.txt`.
- No pull request was opened from the session branch (it would carry the unrelated Round 1–3 deliverables); no force-push; no branch protection or permission change; no production, shared-gate or other-agent file was modified.

## 19. Verdict

**NEEDS MORE EVIDENCE.** On the only candidate-shaped tree that could be measured (`ddf9bba`, PR #30 rebased onto `main` locally), the twelve issue-18 gates are ordinary passing tests, but three of them are not trustworthy as gates (F-4.01, F-4.02, F-4.03) and a fourth was renamed (F-4.09); seven of the nine named round gates are strict xfails (F-4.06); the named G04 gate passes only for the skipped-work path while independent reproducers show the goal stays active for failed, denied and unverifiable required work (F-4.05); independent reproducers demonstrate three black-box false successes and five false-success invariants that no candidate gate covers (F-4.07); and no CI exists on any SHA (F-4.10). The canonical SHA has not been designated, so every canonical row is NOT RUN. No merge, deployment, release or PASS verdict is authorised by this report.
