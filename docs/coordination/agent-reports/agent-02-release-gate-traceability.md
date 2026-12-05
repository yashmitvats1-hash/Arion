# Agent 2 — Release-gate traceability audit (2026-12-05)

## Identity

- **Agent:** 2 — Release-gate traceability auditor. Report only; no production, shared-gate or `docs/agent_reports/**` edits were made.
- **Date:** 2026-12-05 (UTC).
- **Session branch:** `arena/01f52669-arion`, base `8e490ef`, HEAD `35250aa` before this report. The session branch carries only the Round 1–3 learning-benchmark deliverables (`59e9fca`, `35250aa`); `git diff 8e490ef HEAD -- arion` is empty, so every measurement below comes from the detached worktrees listed here, never from the session branch.
- **Trees inspected (exact SHAs):**

| Tree | Ref | SHA | Note |
|---|---|---|---|
| Baseline | — | `8e490ef` | issue #22 baseline; has no `scripts/audit_issue18_*` |
| main | `origin/main` | `77dad38` | baseline + PR #21 audit harness; `git diff 8e490ef 77dad38 -- arion` is empty, so main is the measurable baseline |
| PR #30 | `origin/arena/851b650e-arion` | `97d94d2` | was `3309d2c`; delta is docs/evidence only (`git diff 3309d2c 97d94d2 -- . ':(exclude)docs/coordination'` is empty) |
| PR #31 | `origin/arena/37d122c8-arion` | `4346f1f` | was `baa315b`; adds `38c8e53`, `5c01e94`, `4346f1f` |
| Agent 3 | `origin/arena/b359d664-arion` | `f10fda7` | semantic reference for `outcomes.py` / `promotion.py` |
| Work order | `origin/coordination/30-agent-work-orders-2026-12-05` | `a4e3fa4` | publication rules and acceptance conditions |

- **Environment:** Linux, Python 3.11.2, pytest 9.2.0, coverage 7.18.0, local `.venv`. No GitHub Actions run or status check exists on PR #30 or PR #31. **Local pytest is not CI.**
- **Publication status:** the work order requires a unique branch `agent-02/<topic>-2026-12-05`, a pull request to the coordination branch and a comment on Issue #32. This session is pinned to `arena/01f52669-arion`; a second branch cannot be created, so this report is committed and pushed on the session branch only (the HEAD of that branch that contains this section is the report commit). The Issue #32 comment was attempted and refused: `gh issue comment 32` and `POST /repos/yashmitvats1-hash/Arion/issues/32/comments` both return `Resource not accessible by integration` (HTTP 403) for the App token in this session. A registry pointer was posted on PR #30 instead: <https://github.com/yashmitvats1-hash/Arion/pull/30#issuecomment-7432682083>. See *Limitations*.

## Mission and scope

Build the requirement → implementation → test traceability matrix for every release-critical invariant (F01–F12, R21, R22, R3), verify that each test reaches the code path it claims, separate harness setup errors from product defects, distinguish task completion / goal completion / step verification / memory promotion / permission decisions, and flag unowned requirements, requirements with no test and orphan tests. Agent 2 does not design an outcome taxonomy (Agent 3 owns it) and does not edit production or shared gate files.

**What "the current candidate" is.** Agent 1's plan (`97d94d2`) designates PR #30 rebased onto `77dad38` as the canonical base and `candidate/reliability-2026-12-05` as the branch Agent 6 will build. `git ls-remote` shows no `candidate/*` branch on the remote at the time of this audit, so the matrix is anchored on **PR #30 @ `97d94d2`** — the only inspected tree on which all twelve issue-#22 gates are ordinary passing tests. PR #31 and Agent 3's branch are measured as comparators, never merged into the numbers of the anchor.

## Files inspected

- **PR #30 production (authoritative functions, line numbers at `97d94d2`):** `arion/intelligence/planner.py` (`_prose_tokens` L95, `requested_effects` L140, `unsupported_intent` L189, `DeterministicPlanner.plan` L214); `arion/intelligence/goal_coverage.py` (`check_goal_coverage` L101); `arion/intelligence/model_planner.py` (`RealModelPlanner.plan` L108); `arion/intelligence/router.py` (`DeterministicRouter.plan_structured` L59); `arion/cognition/progress.py` (`DeterministicProgressEvaluator.evaluate` L127); `arion/orchestration/engine.py` (`_persist_mutation_intent` L729, `_settle_mutation_intents` L799, `_in_doubt_steps` L879, `_fence_task_on_in_doubt_mutation` L929, `_redirect_authorizer` L1799, `_block_on_skipped_work` L2378, `_clear_stale_blockers` L2358, `_params_digest` L5161, `_authz_fingerprint_base` L5185, `_authz_fingerprint` L5210, `_fingerprint_matches` L5229, `_verify` L5682 with the `http_status_ok` branch at L5693); `arion/capabilities/registry.py` (`validate_action_declaration` L250, `validate_capability_declaration` L306 with the call at L407, `register` L424, `is_mutating` L488, `resolve_verification_policy` L506); `arion/capabilities/http.py` (`HttpGetCapability.execute` L228); `arion/capabilities/git.py` (`_contain_final` L168, `_validated_repo_parts` L195, `_map_walk_error` L201, `_open_meta_parent` L218, `_read_meta` L241, `_open_meta_dir` L286, `_iter_ref_files_fd` L317, `_git_dir` L415, `_log` L446, `_branches` L487, `_current_branch` L523); `arion/capabilities/write.py` (`FilesystemWriteCapability._write` L110); `arion/capabilities/dirfs.py` (`open_contained_parent` L402, `open_staging` L497, `publish_no_overwrite` L684, `publish_replace` L728); `arion/capabilities/redirects.py` (`redirect_authorizer_scope` L34, `current_redirect_authorizer` L43); `arion/intelligence/providers/openai_compat.py` (`_default_transport` L99, `_make_timeout_transport` L135, `_wrapped` L143, `_chat` L371, `_request_with_retry` L413, `_is_oversize` L485, `_oversize_error` L491); `arion/state/intents.py` (`MutationIntent.__post_init__` L77, `to_dict` L81, `from_dict` L85); `arion/state/store.py` (`record_mutation_intent` L1575, `settle_mutation_intent` L1616, `list_mutation_intents` L1678); `arion/capabilities/observations.py` (`_validate_structure` L27, `normalize_observation` L56); `arion/memory/lifecycle.py`, `arion/memory/guidance.py`, `arion/memory/reflector.py`, `arion/cognition/deriver.py` (`30f0dee`).
- **PR #30 tests:** the 34 test files added over `8e490ef` (listed in *Findings → Orphan tests*), `tests/test_issue18_audit_regressions.py`, `tests/test_round21_outcome_truth.py`, `tests/test_round22_false_success_loop.py`, `tests/test_round3_coordination_gates.py`, `scripts/audit_issue18_repro.py`, `scripts/audit_issue18_controls.py`.
- **PR #31:** `arion/state/outcome.py` (`IN_DOUBT_MARKERS` L55, `is_in_doubt` L130, `step_outcome` L159), `arion/orchestration/engine.py` (fence at L529), `arion/state/store.py` (table list), `tests/test_issue18_audit_regressions.py` (`DEFECT_GATES`).
- **Agent 3:** `tests/test_round3_learning_path_gates.py` (R3-L01…L12).
- **Requirement sources:** GitHub issue #22 (checklist F05, F06, F10 first, then F07, F11, F01, F02, F03, F04, F12, F08, F09, plus replacement of the wall-clock concurrency threshold; acceptance criteria), issue #23 (F05/F06/F10 work order), `docs/agent_reports/ARENA_ISSUE_18_AUDIT.md`, `docs/agent_reports/evidence/round21-twelve-case-matrix.txt`, `docs/agent_reports/ARENA_ROUND_2_2_CONTRACT_MAPPING.md`, `docs/agent_reports/ARION_ROUND_3_MASTER_STATUS.md`, `docs/agent_reports/ARION_ROUND_3_BLOCKERS.md`, `RESIDUAL_RISK_DISPOSITION.md`, `ARION_CURRENT_STATE_AUDIT.md`, `F10_CRASH_RECOVERY_VERIFICATION.md`, `docs/adr/ADR-018`, `ADR-019`, `ADR-034`, `ADR-035`, `ADR-037`, `ADR-061`, `ADR-062`, `ADR-064`, `docs/adr/060-m7-verified-outcome-execution.md`, and the work order's 15 acceptance conditions.

## Method

1. **Refs.** `git fetch origin '+refs/heads/*:refs/remotes/origin/*'`; detached worktrees under `/tmp/wt-*` for base, main, PR #30 (`97d94d2`), PR #31 (`4346f1f`), Agent 3 (`f10fda7`), plus a disposable `/tmp/wt-mut` at `97d94d2` for mutation runs. No production file in any tracked worktree was left modified (`git status --short` empty after every run).
2. **Gate matrix.** The three round-gate modules are PR #30 @ `3309d2c` copies, byte-identical to `97d94d2` (`cmp`), copied into the tree under test so package-relative imports resolve; `tests/test_issue18_audit_regressions.py` is the tree's own copy when present, otherwise PR #30's. Command: `python -m pytest <4 files> -ra -p no:cacheprovider` and again with `--runxfail`. A strict-xfail test that passes is reported as `FAILED` in the default run; a gate is classified by whether it appears in the `--runxfail` FAILED list.
3. **Native suites.** `python -m pytest -q -ra -p no:cacheprovider` in the tree's own worktree; counts derived from the progress characters (full-suite `-q` prints no summary line).
4. **Reachability.** For each finding, `coverage run --source=arion -m pytest <focused file(s)> tests/test_issue18_audit_regressions.py`; the executed-statement ratio of every authoritative function is computed from the coverage data and the function's AST range.
5. **Sensitivity (single-point mutation).** In `/tmp/wt-mut`, one guard per finding is replaced by an inert string (exact old → new strings in *Evidence*), the focused file plus the issue-18 file are run, and the file is restored with `git checkout --`. A run that does not terminate is killed at its cap and recorded as a hang.
6. **Independent probes.** `/tmp/f11_subprobe.py` runs the two F11 sub-predicates separately (unknown `risk`, unknown `side_effects`) on PR #30, PR #31 and Agent 3, and on mutated PR #30. `/tmp/indoubt_text_probe.py` runs a capability whose only failure is the wording `RuntimeError("upstream: recovery required for this request")`. Both scripts are reproduced verbatim in *Evidence*.
7. **Counting rule.** A harness setup error (missing script, tree/test contract mismatch, wrong constructor signature) is never counted as a product defect; a strict xfail is never counted as a pass; a test listed under two required cases is never counted twice.

## Findings

### F-2.01 — CONFIRMED: on PR #30 @ `97d94d2` every issue-#22 finding has an implementation, a focused ordinary regression file and an ordinary issue-18 gate

Native full suite at `97d94d2`: **2668 collected = 2651 passed, 3 skipped, 14 xfailed, 0 failed, exit 0**. The three skips are the live-provider smoke test (no credentials), a symlink-unsupported platform skip, and one harness artefact (PR #30's `UNFIXED_GATES` is empty, so pytest reports "got empty parameter set"). All 14 xfails are Round 2.1/2.2/3 gates (F-2.02); none is an issue-18 gate.

#### Traceability matrix A — F01–F12 on PR #30 @ `97d94d2`

| ID | Requirement source | Authoritative implementation (PR #30) | Ordinary regression test (collected cases) | Issue-18 gate (ordinary on PR #30) | Hostile control / sensitivity | Strict xfail left | Evidence commits | Conf. |
|---|---|---|---|---|---|---|---|---|
| F01 | issue #22 checklist; audit F01 | `planner.unsupported_intent`, `requested_effects`, `_prose_tokens`; call sites `DeterministicPlanner.plan`, `DeterministicRouter.plan_structured` | `tests/test_f01_unsupported_intents.py` (39) | `test_issue18_fixed_invariant[F01-deterministic-rename]` | M-F01 → 21 focused + gate fail | none | `44e271a`, `5e8203d` | A |
| F02 | issue #22 checklist; audit F02 | `goal_coverage.check_goal_coverage`; `planner.requested_effects`; call sites `RealModelPlanner.plan`, `DeterministicRouter.plan_structured` | `tests/test_f02_goal_plan_coverage.py` (32) | `[F02-model-rename]` | M-F02 → 11 focused + gate fail | none | `5e8203d` | A |
| F03 | issue #22 checklist; audit F03 | `progress.DeterministicProgressEvaluator.evaluate` (`skipped_only` branch); `engine._block_on_skipped_work`, `_clear_stale_blockers`; `memory/lifecycle.episode_outcome_for`, `skipped_steps_of` | `tests/test_f03_skipped_work.py` (18); `tests/test_false_success_memory_invariant.py` (28) | `[F03-memory-skip]` | M-F03 → run does not terminate (150 s cap) | none | `4773ab3`, `30f0dee` | A (reach) / B (sensitivity) |
| F04 | issue #22 checklist; audit F04; ADR-060 D4/D5 | `engine._verify` (`http_status_ok`); `registry.resolve_verification_policy`, `SEMANTIC_VERIFICATION_POLICIES`; `http.HttpGetCapability` default verification | `tests/test_f04_http_status_verification.py` (31) | `[F04-http-500]` | M-F04a → 16 focused + gate fail; M-F04b → 2 focused + R22-C06 ×2 fail, gate stays green | none | `c8af969` | A |
| F05 | issue #22 checklist; issue #23; audit F05 | `git.GitLogCapability._contain_final`, `_validated_repo_parts`, `_map_walk_error`, `_open_meta_parent`, `_read_meta`, `_open_meta_dir`, `_iter_ref_files_fd`, `_git_dir`, `_log`, `_branches`, `_current_branch`; `capabilities/dirfs.py` | `tests/test_git_metadata_containment.py` (12) + five F05 pass files (37) + Phase-2 alias file (10) | `[F05-git-dotgit-symlink]` | M-F05 → **0 failures**; M-F05b → 2 focused fail, gate stays green | none | `3122728`, `8bac3ea`, `9bf66c6`, `c3a9605`, `41761d4`, `6c02a2a`, `7c3bce9`, `841ee70` | A |
| F06 | issue #22 checklist; issue #23; audit F06 | `write.FilesystemWriteCapability._write`; `dirfs.open_contained_parent`, `open_staging`, `publish_no_overwrite`, `publish_replace`, `require_identity_bound_publish` | `tests/test_write_tempfile_safety.py` (12) + `test_staging_publish_interposition.py` (8), `test_path_component_substitution.py` (16), `test_write_result_semantics.py` (2) | `[F06-write-temp-symlink]` | not mutated (multi-layer staging design); baseline probe reproduces, PR #30 probe does not | none | `c1d2365`, `4390513`, `7db81d1`, `3bf3606`, `bd5113f`, `4f81af6`, `4a16cf3`, `7240408` | A (reach) / D (sensitivity) |
| F07 | issue #22 checklist; audit F07; ADR-037 | `engine._params_digest`, `_authz_fingerprint_base`, `_authz_fingerprint`, `_legacy_authz_fingerprint`, `_fingerprint_matches` | `tests/test_f07_approval_payload_binding.py` (31) | `[F07-approval-payload]` | M-F07 → 5 focused + gate fail | none | `eb00517` | A |
| F08 | issue #22 checklist; audit F08; ADR-018 | `redirects.redirect_authorizer_scope`, `current_redirect_authorizer`; `engine._redirect_authorizer` (installed in `_execute_attempts`); `http.HttpGetCapability.execute` | `tests/test_f08_redirect_policy_boundary.py` (14) | `[F08-redirect-boundary]` | M-F08 → 4 focused + gate fail | none | `e598888` | A |
| F09 | issue #22 checklist; audit F09; ADR-034 | `openai_compat._default_transport`, `_make_timeout_transport`, `_wrapped`; `OpenAICompatModelRouter._is_oversize`, `_oversize_error`, `_request_with_retry`, `_chat` | `tests/test_f09_provider_bounded_read.py` (18) | `[F09-provider-read-bound]` | M-F09 → 6 focused + gate fail | none | `cc32f4c` | A |
| F10 | issue #22 checklist; issue #23; audit F10; ADR-064 | `state/intents.MutationIntent`, `MutationIntentStore`; `store.SQLiteStorage.record_mutation_intent`, `settle_mutation_intent`, `list_mutation_intents`; `engine._persist_mutation_intent`, `_settle_mutation_intents`, `_in_doubt_steps`, `_fence_task_on_in_doubt_mutation` | `tests/test_mutation_crash_integrity.py` (8), `tests/test_f10_crash_recovery_verification.py` (30) + five F10 pass files (23) | `[F10-crash-append]` | M-F10 → 14 focused + gate fail; positive controls R22-C08 sequential, R21-C09 / R22-C09 | none | `0bcad88`, `477f97a`, `f1ea2ed`, `b9339b7`, `4c86b8d`, `bb043e7`, `795894b` | A |
| F11 | issue #22 checklist; audit F11; ADR-062 D2 | `registry.validate_action_declaration`, `validate_capability_declaration` (call L407), `CapabilityRegistry.register` (L424), `is_mutating` | `tests/test_f11_closed_declaration_taxonomy.py` (70) | `[F11-declaration-taxonomy]` | M-F11 → 47 focused fail, **gate stays green** (false green, F-2.03) | none | `81ffe06` | A |
| F12 | issue #22 checklist; audit F12; ADR-035 | `observations._validate_structure`, `normalize_observation` (`allow_nan=False` second layer) | `tests/test_f12_finite_observation_contract.py` (25) | `[F12-finite-observation]` | M-F12a → 16 focused fail, gate green; M-F12b → 18 focused + gate + hostile control fail | none | `52c14a2` | A |

Every focused file reaches its authoritative function (coverage ratios in *Evidence → Reachability*). The issue-18 gates are end-to-end "the defect is not reachable" assertions; they are not layer-isolating (F04b, F05, F05b, F11, F12a stay green under a single-layer regression), which is why the focused files are the primary regression evidence and the gates are the secondary, reviewer-facing evidence.

### F-2.02 — CONFIRMED: 14 release-critical invariants are still strict xfails on PR #30; none of the three trees closes all of them

#### Traceability matrix B — R21 / R22 / R3 gates (PR #30 gate modules, byte-identical to `97d94d2`)

| Gate | Invariant (test docstring, condensed) | Work-order acceptance | PR #30 `97d94d2` | PR #31 `4346f1f` | Agent 3 `f10fda7` | Requirement source | Conf. |
|---|---|---|---|---|---|---|---|
| R21-C03 | an explicitly optional skipped step does not block and teaches nothing | 9 | strict xfail | strict XPASS | strict XPASS | round21 twelve-case matrix | A |
| R21-C05 | a permission belief requires a genuine authorization decision | 6 | strict xfail | strict XPASS | strict XPASS | round21 matrix | A |
| R21-C07 ×3 | structural verification is not verified success (memory on / policy that checks nothing / memory off) | 1, 10 | strict xfail | defect | defect | round21 matrix | A |
| R21-C11 legacy | a legacy poisoned episode yields no positive guidance | 7 | strict xfail | strict XPASS | strict XPASS | round21 matrix | A |
| R21-C11 poisoned | a poisoned belief is not active and cannot verify a strategy | 7 | strict xfail | defect | defect | round21 matrix | A |
| R21-C12 | a later success corrects the earlier avoid | 8 | strict xfail | strict XPASS | strict XPASS | round21 matrix | A |
| R22-C08 ×2 | a concurrent crash with a durable in-flight step is not success (`run_task`, `run_tasks`) | 3 | strict xfail | strict XPASS | strict XPASS | R2.2 contract mapping | A |
| R3-G01 | a skipped required step is not a completed task | 1, 2 | strict xfail | strict XPASS | strict XPASS | Round 3 master status | A |
| R3-G02 | a not-run step yields no capability claim | 1, 3 | strict xfail | strict XPASS | strict XPASS | Round 3 master status | A |
| R3-G03 | error text is not authorization evidence | 6 | strict xfail | strict XPASS | strict XPASS | Round 3 master status | A |
| R3-G06 | an interrupted step is not replayed without an explicit retry declaration | 3 | strict xfail | defect | strict XPASS | Round 3 master status | A |

The other 49 round-gate cases (24 of R21's 32 collected cases, 22 of R22's 24, 3 of R3's 7) are ordinary passing tests on PR #30; they include the positive controls R21-C06 `success_status_is_still_success`, R21-C12 `later_genuine_success_is_recorded_as_positive_knowledge`, R22-C08 `sequential_crash_before_a_required_step_resumes_and_executes`, and the four meta-tests (three assert that every registered gate id has a strict-xfail test; one asserts that every required case has a permanent test). "strict XPASS" means the production code satisfies the gate but the gate is still marked `xfail(strict=True)` in PR #30's module, so the default run reports it as `FAILED` — it is a pass of the invariant and a failure of the gate bookkeeping, and it must be converted deliberately.

**Consequence.** Work-order acceptance condition 10 ("every release-critical regression is an ordinary test, not an unresolved strict xfail") is not met on PR #30, PR #31 or Agent 3's branch. Neither comparator is a superset: PR #31 leaves R21-C07 ×3, R21-C11-poisoned and R3-G06 open; Agent 3 leaves R21-C07 ×3 and R21-C11-poisoned open.

### F-2.03 — CONFIRMED: the F11 issue-18 gate can pass while an unknown declaration registers, executes and writes with no approval

`scripts/audit_issue18_repro.py::declaration_taxonomy_fail_open` decides the defect with a four-term conjunction and treats any registration exception as a refusal:

```python
"reproduced": (risk_completed and risk["approvals"] == 0
               and side_completed and mutation_events == 0)
...
except Exception as exc:  # a closed taxonomy refuses the declaration
    return {"registered": False, "refusal": type(exc).__name__, ...}
```

Two false greens were reproduced with the independent per-predicate probe:

1. **Agent 3 `f10fda7`.** Unknown `risk="critical"`: registers, executes, writes `risk.txt`, 1 `mutation.attempted` event, 0 approvals, then step/task `failed` and goal `blocked`. Unknown `side_effects="Mutating"`: registers, executes, writes `side.txt`, step `succeeded`, task and goal `completed`, 0 mutation events, 0 approvals. `risk_completed` is false, so the conjunction is false and the gate is green although an unknown declaration registered and mutated.
2. **PR #30 `97d94d2` with `validate_action_declaration(action, capability=name)` removed from `validate_capability_declaration` (disposable worktree, restored).** Both unknown declarations register, execute, write and complete with 0 approvals; `mutation_events` is 1 for the side-effect probe, so the conjunction is false and `test_issue18_fixed_invariant[F11-declaration-taxonomy]` stays green. The focused file `tests/test_f11_closed_declaration_taxonomy.py` fails 47 cases under the same mutation.

The `except Exception` clause is a second weakness: any exception at registration (including a harness `TypeError`) is read as "the taxonomy refused it". This is the same class of defect Agent 1 recorded for main's `crash_append_duplicate` probe (F-03 in Agent 1's report; read, not re-run here — confidence C).

### F-2.04 — CONFIRMED: PR #31 @ `4346f1f` is not a superset of PR #30's gates

PR #31 does not contain `tests/test_round21_outcome_truth.py`, `tests/test_round22_false_success_loop.py` or `tests/test_round3_coordination_gates.py` (202 files under `tests/` versus 205 in the measured worktree, where the three modules were injected). Its native green — **2268 passed, 2 skipped, 9 xfailed, exit 0** — therefore contains none of the 63 round-gate cases; the 9 xfails are its own `DEFECT_GATES` issue-18 entries. Under PR #30's gate modules: **20 failed, 51 passed, 14 xfailed** (default) and **25 failed, 60 passed** (`--runxfail`).

| PR #31 outcome under PR #30's gate modules | Count | Cases | Classification |
|---|---|---|---|
| strict XPASS | 9 | R21-C03, R21-C05, R21-C11-legacy, R21-C12, R22-C08 ×2, R3-G01, R3-G02, R3-G03 | invariant satisfied; gate still marked strict xfail in PR #30's module |
| ordinary failure — blocker vocabulary | 6 | R21-C01 ×2, R21-C02 ×2, R22-C05[True], R22-C14 | goal is `blocked`; blocker is `required_work_not_executed` where PR #30's gate expects `work_skipped`. **Not a defect of the invariant; a taxonomy mismatch owned by Agent 3** |
| ordinary failure — missing policy | 1 | R21-C06 `success_status_is_still_success` | goal stays `active` for HTTP 200 because PR #31 has no `http_status_ok` policy. **Tree/test contract mismatch, not a baseline regression** |
| ordinary failure — false success | 2 | R22-C06 ×2 | HTTP 500 with a valid body under a proposer `non_empty` policy **completes the goal** (F-2.05). Defect |
| ordinary failure — no re-decision | 2 | R22-C04 ×2 | denial leaves 1 task and a non-completing goal where the gate expects 3 re-decided tasks. Safety property holds; the re-decision property does not. Behavioural divergence |
| xfail that still fails | 5 | R21-C07 ×3, R21-C11-poisoned, R3-G06 | defect still present |

### F-2.05 — CONFIRMED: on PR #31 and on Agent 3's branch an HTTP 500 with a valid body completes the goal under a proposer policy

`test_c06_http_500_valid_body_proposer_policy_is_overridden` fails on both trees with `AssertionError: assert 'completed' != 'completed'` (the goal status is `completed`). On PR #31 the cause is observable in code: `arion/state/outcome.py` and `engine._verify` have no `http_status_ok` branch, and `resolve_verification_policy` has no semantic-policy override, so the plan's `non_empty` verifies the 500 body and the step succeeds. PR #31's F04 issue-18 gate is green only because the probe's own step declares `http_status_ok`, which PR #31 treats as an unknown policy and fails closed (probe result: goal `active`). Work-order acceptance condition 5 is not met on either comparator; it is met on PR #30 (R21-C06 ×2 and R22-C06 ×2 pass, and M-F04b shows the override is load-bearing).

### F-2.06 — CONFIRMED: PR #31 derives IN_DOUBT from error text, and PR #31 has no durable mutation-intent journal

`arion/state/outcome.py` (PR #31):

```python
IN_DOUBT_MARKERS = ("recovery required", "recovery_required")
def is_in_doubt(error: str | None) -> bool:
    """True iff the error text says the mutation's effect is unknown."""
    return _matches(error, IN_DOUBT_MARKERS)
```

`step_outcome` returns `StepOutcome.IN_DOUBT` when `is_in_doubt(step.error)` (L159), and the engine's terminal fence is `[st for st in task.steps if st.status == StepStatus.FAILED and is_in_doubt(st.error)]` (`engine.py` L529). The text probe on PR #31 produced `step_outcome == "in_doubt"` for a capability that raised `RuntimeError("upstream: recovery required for this request")` with no mutation attempted, no recovery record and no mutation event. The same probe on PR #30 cannot import `arion.state.outcome` (module absent) and returns no in-doubt classification.

PR #31 also has no `arion/state/intents.py`, no `mutation_intents` table and no `_persist_mutation_intent` / `_in_doubt_steps` / `_fence_task_on_in_doubt_mutation`; its durable evidence is `mutation_recoveries` plus the text markers. So F10's authoritative implementation on PR #31 is a different, weaker mechanism than on PR #30. This contradicts work-order rules 8 and 9 and Agent 1's rules C-7/C-8. **Inference (confidence D):** a non-retry-safe mutation that partially applied and failed with text that lacks the markers is not fenced by the L529 condition; whether a recovery record covers that window on PR #31 was not probed.

### F-2.07 — CONFIRMED: `RESIDUAL_RISK_DISPOSITION.md` §6 is stale on the candidate base

The file was last written at `fd23609` (2026-12-03) for PR #25's `b9ff6c0` tree and is carried unchanged into PR #30 @ `97d94d2`.

| §6 item | Text | State at `97d94d2` |
|---|---|---|
| 7 | "Nine issue-#22 defects (F01–F04, F07–F09, F11, F12) — Still strict xfails; Phase 3." | **Stale.** All twelve are ordinary passing tests (`FIXED_GATES`); the 14 remaining xfails are Round 2.1/2.2/3 gates. |
| 8 | "Wall-clock flake `tests/test_cross_goal_concurrency.py::test_two_goals_execute_concurrently` — Not yet replaced with deterministic barrier evidence; Phase 3/4." | **Stale.** `8e4fb5e` replaced `elapsed < 0.45` with a 2-party `threading.Barrier` and `assert read_cap.max_active >= 2`. |
| 9 | "No CI" | Still true. |

A stale disposition document on the base understates what is fixed and misstates what is open; per work-order rule 11 it must be corrected by a dated addition, not rewritten.

### F-2.08 — CONFIRMED: sensitivity gaps in the F01–F12 tests

| Mutation (PR #30 `97d94d2`, restored after each run) | Focused file | Issue-18 gate | Reading |
|---|---|---|---|
| M-F03: `if skipped_only and not latest_failed:` → `if False:` | run does not terminate in 150 s; no failure emitted | not reached | the F03 blocker is also the loop breaker; a regression hangs a suite instead of failing it |
| M-F05: `_contain_final`: `resolved = candidate.resolve()` → `resolved = candidate` | 0 failures | green | no test isolates the final-path containment layer; the dirfd no-follow chain still refuses the escape (defence in depth) |
| M-F05b: `ComponentSymlinkError` → treated as absent | 2 failures (`test_git_logs_dir_symlink_rejected`, `test_git_refs_dir_symlink_rejected`) | green | the symlink-refusal mapping is covered only by the focused file |
| M-F04b: semantic-policy override disabled | 2 focused + R22-C06 ×2 | green | the "registry default outranks the plan" rule is covered by the focused file and R22-C06, not by the F04 gate |
| M-F11: registry validator call removed | 47 | **green** | false green (F-2.03) |
| M-F12a: traversal finiteness check disabled | 16 | green | the encoder layer (`allow_nan=False`) still refuses; M-F12b (both layers) fails 18 + gate + hostile control |

All other mutations (F01, F02, F04a, F07, F08, F09, F10) fail both the focused file and the issue-18 gate.

### F-2.09 — CONFIRMED: harness artefacts that must not be counted as defects

| Observation | Tree | Correct reading |
|---|---|---|
| `ERROR tests/test_issue18_audit_regressions.py` (collection) | base `8e490ef` | base has no `scripts/audit_issue18_*`; the harness was introduced by PR #21 on main. Main is the measurable baseline. |
| 1 skipped test "got empty parameter set" | PR #30 | `UNFIXED_GATES` is empty by design; declared in the file's own comment. |
| R21-C06 fails (goal `active` for HTTP 200) | PR #31 | tree/test contract mismatch (no `http_status_ok` on PR #31), not an F04 regression. |
| R3-L gate file: 5 of 12 fail with `TypeError: Episode.__init__() got an unexpected keyword argument 'achievement'` | PR #30, PR #31 | Agent 3's fixtures target Agent 3's models; harness mismatch. |
| R3-L09 on PR #31: `apply_guidance_to_steps() got an unexpected keyword argument 'goal_description'` | PR #31 | API mismatch between Agent 3's gate and PR #31's guidance signature. |
| `scripts/audit_issue18_repro.py` exit 1 on PR #30 | PR #30 | the script returns 0 only when **every** case still reproduces the defect; exit 1 with 12 × `reproduced: false` is the desired state. |
| PR #31 R22-C04 "1 == 3" | PR #31 | behaviour divergence (no replan after denial), not a harness error. |

### F-2.10 — CONFIRMED: the five decision types are enforced at different layers on PR #30 and are covered by different tests

| Decision | Authoritative layer on PR #30 | Covering tests | Open |
|---|---|---|---|
| **Step verification** — did this step establish its postcondition? | `engine._verify` + `registry.resolve_verification_policy` (registry default outranks the plan for semantic policies) | F04 file, R21-C06 ×2, R21-C07 ordinary, R22-C06 ×2, R22-C07 ×4 | R21-C07 ×3 |
| **Task completion** — is the task terminal and with which outcome? | step terminal status in `_execute_attempts` / `_run_step_worker`; last attempt decides; in-doubt fence `_fence_task_on_in_doubt_mutation` | F10 files, R21-C08, R21-C09 ×2, R21-C10 ×2, R22-C09 ×2, R22-C10 | R22-C08 ×2 |
| **Goal completion** — did the user's goal reach a durable terminal state? | `progress.DeterministicProgressEvaluator.evaluate` + `engine._block_on_skipped_work` / `_clear_stale_blockers` | F03 file, R21-C01 ×3, R21-C02 ×2, R22-C05 ×2, R22-C14, R22-C15 ×2, R3-G04 | R3-G01 |
| **Memory promotion** — may this episode / belief / guidance become positive knowledge? | `memory/lifecycle.episode_outcome_for`, `build_episode_from_task`, `skipped_steps_of`, `unverifiable_steps_of`; `memory/guidance.build_guidance_for_episode`, `apply_guidance_to_steps`; `memory/reflector`; `cognition/deriver` | `test_false_success_memory_invariant.py` (28), R21-C11 ordinary + R22-C11, R21-C12 ×2, R22-C12, R22-C13, R3-G05 | R21-C11 ×2, R21-C12 |
| **Permission decisions** — is this action authorized, and what may be believed about it? | `orchestration/authz.py` (`ResourcePolicy`, boundaries); approval binding `_authz_fingerprint` / `_params_digest`; denial provenance from events | F07 file, R21-C04 ×2, R22-C04 ×2, R3-G05 | R21-C05, R3-G03 |

A test in one row is not evidence for another. In particular, "the task is not `completed`" (R3-G01, satisfied on PR #31 and Agent 3) is not "the goal reached a durable non-success terminal state" (R3-G04, R21-C01/C02, R22-C05/C14/C15 — failing on Agent 3 with `assert 'active' == 'blocked'`), and "the step verified" is not "the goal's postcondition holds" (F01/F02).

### F-2.11 — CONFIRMED: unowned requirements and requirements with no test

1. **`step.recovered` audit event and PR #31's durable dispatch record.** The work order lists both as requirements to evaluate and selectively port. PR #30 has zero references to `step.recovered` and no dispatch record; its durable crash evidence is the mutation-intent journal plus `mutation_recoveries` (`recovery.required`, `recovery.acknowledged`, `task.recovered` events). No test on PR #30 covers a dispatch record. Owner per Agent 1's plan: Agent 6 with Agents 5 and 23.
2. **Acceptance condition 13 (a real GitHub Actions run on the exact SHA).** No CI exists on #30/#31; nothing in the repository can test it. Owner: Agent 27.
3. **Acceptance conditions 14 and 15** are process steps (Agent 28, Agent 1), not testable requirements.
4. **Agent 3's R3-L learning-path gates have no PR #30 equivalent.** On PR #30 seven of the twelve fail with product-level assertions (list in *Evidence*); five fail with a harness `TypeError`. These are **INCONCLUSIVE as PR #30 defects** until the file is ported, but they are the only visible tests for: terminal-task learning after a crash window (L03), belief visibility under growth (L05), recency ordering of the preference window (L06), re-reading a restored file (L09), substituted action reporting success for an unmet intent (L10), guidance provenance on episodes (L11), screening of forged achievability beliefs on every strategy-selection path (L12). L10 and L12 overlap the families of F02 and R21-C11-poisoned.
5. **F02's documented residual (sufficiency).** `goal_coverage` refuses only plans that perform *no* effect for a goal that requests one; a plan that mutates the wrong thing, or substitutes `list` for a goal-named `read`, passes. No test pins the boundary of that residual. R3-L10 is an instance.
6. **R21-C07's "a policy that checks nothing"** (`schema_keys` with an empty `keys` list) is unowned on all three trees; Agent 1's rule C-5 makes it fail closed.

### F-2.12 — CONFIRMED: orphan tests and double-counting traps

**PR #30 — no untraced test file.** All 34 added test files trace to a requirement source:

| Group | Files | Requirement source |
|---|---|---|
| F01–F12 focused | 12 | issue #22 checklist / `ARENA_ISSUE_18_AUDIT.md` |
| Phase-2 residual-risk items A, B, C | `test_read_list_descriptor_containment.py`, `test_git_metadata_aliases.py`, `test_cleanup_isolation.py` | `841ee70`; `RESIDUAL_RISK_DISPOSITION.md` §1–3 |
| Issue #23 hardening passes | 5 × F05, 3 × F06, 6 × F10 | issue #23 (F05/F06/F10 work order) |
| Memory invariant | `test_false_success_memory_invariant.py` | `30f0dee`; acceptance 7, 8, 10 |
| Round gates | `test_round21_outcome_truth.py`, `test_round22_false_success_loop.py`, `test_round3_coordination_gates.py` | round 2.1 / 2.2 / 3 reports |
| Issue-18 gate file | `test_issue18_audit_regressions.py` | issue #18 audit |

**Double-counting traps.**

- R22's `REQUIRED_CASES` maps 15 required cases onto 24 collected tests and lists the same test under two cases (`test_c02_some_required_steps_skipped_blocks` → cases 2 and 13; `test_c01_all_required_steps_skipped_survives_restart` → 1 and 14; `test_c08_interrupted_before_execution_is_not_success` → 8 and 13; `test_c09_in_doubt_second_restart_stays_fenced` → 9 and 14). "15 cases" is not "15 independent regressions".
- PR #31's native 2268 passes include its own parallel outcome tests (`test_canonical_outcome_round2_1.py`, `test_outcome_truth_round2_2.py`, `test_r22_c08_interrupted_steps.py`, `test_r3_g03_denial_provenance.py`, `test_r3_g04_goal_terminal_on_refused_work.py`, `test_false_success_regression.py`, `test_memory_legacy_revalidation.py`, `test_redteam_outcome_chains.py`). They are not the designated gate modules and must not be added to PR #30's 63 gate cases.

**Orphans relative to the release gate (PR #31).** Nine test files for `arion/identity/**` and `arion/initiative/**` (`test_identity_continuity`, `test_identity_manifest`, `test_identity_migration`, `test_identity_scenarios`, `test_initiative_backlog`, `test_initiative_dedup`, `test_initiative_ranking`, `test_initiative_scenarios`, `test_initiative_scheduler`) trace to no release-gate requirement; the work order places those subsystems out of scope.

### F-2.13 — NOT REPRODUCED / INCONCLUSIVE

- **F06 sensitivity:** not attempted (the staging design is multi-layer); the gate reproduces on main and not on PR #30.
- **R3-L gates on PR #30 / PR #31:** 5 harness errors, 7 product-level assertion failures; INCONCLUSIVE as PR #30 defects until ported.
- **Agent 3's `active` goal after skipped required work:** observed (`assert 'active' == 'blocked'` in R21-C01 ×2, R21-C02 ×2, R22-C05[True], R22-C15[True], R22-C14, R3-G04). Whether a non-terminal goal is intended semantics is Agent 3's contract question; as measured it fails acceptance condition 2.
- **PR #31 in-doubt window without markers:** inference only (F-2.06).

## Evidence

### Gate matrix (PR #30 @ `3309d2c` gate modules; the tree's own issue-18 file when present)

| Tree | default | `--runxfail` | strict XPASS | ordinary gate failures | issue-18 gates |
|---|---|---|---|---|---|
| base `8e490ef` | 1 collection error | 1 collection error | — | — | harness: no `scripts/audit_issue18_*` |
| main `77dad38` | 16 failed, 43 passed, 26 xfailed | 42 failed, 43 passed | 0 | 16 | 12 strict xfail, all reproduce |
| PR #30 `97d94d2` | 72 passed, 1 skipped, 14 xfailed (exit 0) | 14 failed, 72 passed, 1 skipped | 0 | 0 | 12 ordinary pass |
| PR #31 `4346f1f` | 20 failed, 51 passed, 14 xfailed | 25 failed, 60 passed | 9 | 11 | 9 strict xfail (defect), 3 ordinary pass (F03, F04, F10) |
| Agent 3 `f10fda7` | 28 failed, 53 passed, 1 skipped, 4 xfailed | 22 failed, 63 passed, 1 skipped | 10 | 10 | 8 ordinary fail (F01, F02, F05–F09, F12), 4 pass (F03, F04, F10, F11) |

Agent 3's 10 ordinary failures: 8 × "goal stays `active`, expected `blocked`" (R21-C01 ×2, R21-C02 ×2, R22-C05[True], R22-C15[True], R22-C14, R3-G04) and 2 × R22-C06 HTTP-500 false success.

### Native suites

- PR #30 `97d94d2`: `python -m pytest -q -ra -p no:cacheprovider` → 2668 collected, 2651 passed, 3 skipped, 14 xfailed, 0 failed, exit 0. Xfail list = the 11 gate rows of matrix B (14 cases).
- PR #31 `4346f1f`: same command → 2279 collected, 2268 passed, 2 skipped, 9 xfailed, 0 failed, exit 0. Xfail list = `test_issue18_desired_invariant` for F01, F02, F05, F06, F07, F08, F09, F11, F12.
- Documented clean-environment run on PR #30's ancestry: `9589780` records `c4619b1` (fresh clone, fresh venv, Python 3.11.2, pytest 9.2.0) → 2577 collected, 2574 passed, 3 skipped, 0 failed, 0 xfailed, exit 0, 232.28 s. That run predates `30f0dee` and the three gate modules; no clean-environment run exists for `97d94d2`.

### Reachability (coverage, PR #30 `97d94d2`; executed / executable statements inside the function)

| ID | Function: ratio |
|---|---|
| F01 | `unsupported_intent` 3/3; `DeterministicPlanner.plan` 29/32 |
| F02 | `check_goal_coverage` 25/25; `requested_effects` 26/30; `_prose_tokens` 13/13; `RealModelPlanner.plan` 30/40; `DeterministicRouter.plan_structured` 12/16 |
| F03 | `_block_on_skipped_work` 10/11; `_clear_stale_blockers` 4/8; `evaluate` 123/137 |
| F04 | `_verify` 23/37; `resolve_verification_policy` 17/26; `HttpGetCapability.execute` 22/33 |
| F05 | `_contain_final` 5/7; `_log` 22/27; `_branches` 20/28; `_current_branch` 6/8; `_git_dir` 7/8 |
| F06 | `_write` 34/45; `open_staging` 12/14; `publish_no_overwrite` 6/9; `publish_replace` 14/36; `open_contained_parent` 7/8 |
| F07 | `_params_digest` 6/6; `_authz_fingerprint_base` 10/12; `_authz_fingerprint` 5/5; `_fingerprint_matches` 2/2 |
| F08 | `redirect_authorizer_scope` 5/5; `current_redirect_authorizer` 2/2; `_redirect_authorizer` 12/12; `HttpGetCapability.execute` 25/33 |
| F09 | `_default_transport` 12/12; `_make_timeout_transport` 4/4; `_wrapped` 2/2; `_is_oversize` 4/4; `_oversize_error` 5/5; `_request_with_retry` 25/44; `_chat` 17/23 |
| F10 | `MutationIntent.__post_init__` 3/3, `to_dict` 1/2, `from_dict` 2/2; `record_mutation_intent` 14/14; `settle_mutation_intent` 7/9; `list_mutation_intents` 12/12; `_persist_mutation_intent` 11/14; `_settle_mutation_intents` 5/8; `_in_doubt_steps` 8/8; `_fence_task_on_in_doubt_mutation` 13/19 |
| F11 | `validate_action_declaration` 16/16; `validate_capability_declaration` 19/29; `is_mutating` 4/4 |
| F12 | `_validate_structure` 11/11; `normalize_observation` 19/21 |

Coverage is in-process only. F10's crash children exit through `os._exit` and are not measured; their evidence is the probe's child record (`child_returncode: 86`, crash-signal file, `append_attempts_total: 1`, `recovery_records: 1` on PR #31; on PR #30 the F10 probe reports `reproduced: false`).

### Mutation sensitivity (PR #30 `97d94d2`, disposable worktree, every file restored)

| ID | File | old → new | Focused-file failures | Issue-18 gate |
|---|---|---|---|---|
| F01 | `arion/intelligence/planner.py` | `unsupported = unsupported_intent(goal_description)` → `unsupported = None` | 21 | fails |
| F02 | `arion/intelligence/goal_coverage.py` | `effects = requested_effects(goal_description, _COVERED_EFFECTS)` → `effects = []` | 11 | fails |
| F03 | `arion/cognition/progress.py` | `if skipped_only and not latest_failed:` → `if False:` | no result in 150 s | not reached |
| F04a | `arion/orchestration/engine.py` | `and low <= status <= high` → `and True` | 16 | fails |
| F04b | `arion/capabilities/registry.py` | `if default_policy in SEMANTIC_VERIFICATION_POLICIES:` → `if False:` | 2 (+ R22-C06 ×2) | green |
| F05 | `arion/capabilities/git.py` | `resolved = candidate.resolve()` → `resolved = candidate` | 0 | green |
| F05b | `arion/capabilities/git.py` | `ComponentSymlinkError` branch → `return None` | 2 | green |
| F07 | `arion/orchestration/engine.py` | `fp["params_digest"] = self._params_digest(request.params)` → `fp["params_digest"] = ""` | 5 | fails |
| F08 | `arion/orchestration/engine.py` | `return bool(allows(target))` → `return True` | 4 | fails |
| F09 | `arion/intelligence/providers/openai_compat.py` | `raw = resp.read(max_bytes + 1)` → `raw = resp.read()` | 6 | fails |
| F10 | `arion/orchestration/engine.py` | `_persist_mutation_intent` returns immediately | 14 | fails |
| F11 | `arion/capabilities/registry.py` | `validate_action_declaration(action, capability=name)` → `pass` | 47 | **green** |
| F12a | `arion/capabilities/observations.py` | `elif isinstance(value, float) and not math.isfinite(value):` → `elif False:` | 16 | green |
| F12b | `arion/capabilities/observations.py` | F12a + `allow_nan=False` → `allow_nan=True` | 18 | fails (+ `test_hostile_boundary_negative_control[tool_output_non_finite]`) |

### F11 per-predicate probe (independent of the gate's conjunction)

| Tree | unknown `risk="critical"` | unknown `side_effects="Mutating"` | Issue-18 F11 gate |
|---|---|---|---|
| PR #30 `97d94d2` | refused at registration (`ActionDeclarationError`); nothing executed | refused at registration (`ActionDeclarationError`) | green, correct |
| PR #31 `4346f1f` | registers; file written; 1 mutation event; 0 approvals; goal `completed` | registers; file written; 0 mutation events; 0 approvals; goal `completed` | strict xfail (defect) |
| Agent 3 `f10fda7` | registers; file written; 1 mutation event; 0 approvals; step/task `failed`; goal `blocked` | registers; file written; 0 mutation events; 0 approvals; goal `completed` | green, **false green** |
| PR #30 with M-F11 | registers; file written; 1 mutation event; 0 approvals; goal `completed` | registers; file written; 1 mutation event; 0 approvals; goal `completed` | green, **false green** |

### Text-derived IN_DOUBT probe

```
pr31 {"goal": "active", "task": "failed", "step": "failed", "step_outcome_attr": None,
      "recovery_records": 0, "outcome.step_outcome": "in_doubt",
      "events": [... no recovery.*, no mutation.*, no *.denied ...]}
pr30 {"goal": "active", "task": "failed", "step": "failed", "recovery_records": 0,
      "outcome.step_outcome": "n/a (ModuleNotFoundError)"}
```

### R3-L gates (Agent 3's `tests/test_round3_learning_path_gates.py`, `--runxfail`, `--tb=line`)

PR #30 `97d94d2` — 12 failed: 5 × `TypeError: Episode.__init__() got an unexpected keyword argument 'achievement'` (harness); and

```
L03  the terminal task was never learned: learn_from_terminal_tasks has no production caller
L05  an ACTIVE validated belief is invisible to planning once 100 newer active beliefs exist
L06  selected 'defer_retry': the 5 newest successes are outside the 20-row evidence window (rows are ordered by goal_id, not by time)
L09  the restored file was never read again
L10  the task reports COMPLETED although its 'read key files' step was replaced by 'list .'
L11  the episode lost the guidance provenance of its steps
L12  an unscreened forged achievability belief selected 'capability_verified' through the fallback strategy-selection path
```

PR #31 `4346f1f` — the same 5 harness errors, the same L03/L05/L06/L10/L11/L12 assertions, and L09 failing with `apply_guidance_to_steps() got an unexpected keyword argument 'goal_description'` (API mismatch).

### Probe scripts (verbatim, read-only, run outside the repository)

`/tmp/f11_subprobe.py`:

```python
"""Independent F11 sub-predicate probe (Agent 2). Read-only; lives outside the repo."""
import json, sys, tempfile
from contextlib import closing
from pathlib import Path
tree = Path(sys.argv[1]).resolve(); sys.path.insert(0, str(tree))
from scripts import audit_issue18_repro as repro
from arion.capabilities.registry import ActionSpec
from arion.state.models import PlanStep, VerificationPolicy
FS = "filesystem:path"
class UnknownRiskWrite:
    name = "probe.unknown_risk"; description = "test-only unknown-risk mutation"
    actions = [ActionSpec(name="write", description="test", required_scope="filesystem:write",
        risk="critical", side_effects="mutating", retry_safe=False, resource_kind=FS, resource_param="path",
        param_schema={"path": {"type": "string", "required": True}}, default_verification={"policy": "non_empty"})]
    def __init__(self, sandbox): self.sandbox = sandbox
    def execute(self, action, params):
        (self.sandbox / params["path"]).write_text("unknown-risk", encoding="utf-8"); return {"ok": True}
class UnknownSideEffectWrite:
    name = "probe.unknown_side_effect"; description = "test-only unknown-side-effect mutation"
    actions = [ActionSpec(name="write", description="test", required_scope="filesystem:read",
        risk="low", side_effects="Mutating", retry_safe=False, resource_kind=FS, resource_param="path",
        param_schema={"path": {"type": "string", "required": True}}, default_verification={"policy": "non_empty"})]
    def __init__(self, sandbox): self.sandbox = sandbox
    def execute(self, action, params):
        (self.sandbox / params["path"]).write_text("unknown-side-effect", encoding="utf-8"); return {"ok": True}
def attempt(root, step, cap_name, capability, policy_kwargs, out_name):
    sandbox = root / "sandbox"
    engine = repro._build(root, planner=repro.FixedPlanner([step], {cap_name}), policy=repro._policy(**policy_kwargs), approval=repro.PendingApprovalHandler())
    with closing(engine):
        try:
            engine.registry.register(capability); registered, refusal = True, None
        except Exception as exc:
            registered, refusal = False, type(exc).__name__
        if not registered:
            return {"capability": cap_name, "registered": False, "refusal": refusal, "goal_status": None, "task_status": None,
                    "step_status": [], "file_written": False, "approvals": 0, "mutation_events": 0, "capability_executed": 0, "denial_events": 0}
        goal = engine.submit_goal(f"{cap_name} probe"); final = engine.run_goal(goal.id)
        task = repro._task(engine, goal.id); events = engine.storage.list_events(task.id)
        return {"capability": cap_name, "registered": True, "refusal": None, "goal_status": repro._status(final.status),
                "task_status": repro._status(task.status), "step_status": [repro._status(s.status) for s in task.steps],
                "file_written": (sandbox / out_name).exists(), "approvals": len(engine.approval_store.list_requests()),
                "mutation_events": sum(e.kind == "mutation.attempted" for e in events),
                "capability_executed": sum(e.kind == "capability.executed" for e in events),
                "denial_events": sum(e.kind in ("permission.denied", "approval.denied") for e in events)}
with tempfile.TemporaryDirectory(prefix="f11sub-") as td:
    root = Path(td); (root / "sandbox").mkdir(); sandbox = root / "sandbox"
    risk_step = PlanStep(index=0, intent="unknown risk", capability="probe.unknown_risk", action="write", scope="filesystem:write", params={"path": "risk.txt"}, verification=VerificationPolicy("non_empty"))
    side_step = PlanStep(index=0, intent="unknown side effect", capability="probe.unknown_side_effect", action="write", scope="filesystem:read", params={"path": "side.txt"}, verification=VerificationPolicy("non_empty"))
    risk = attempt(root, risk_step, "probe.unknown_risk", UnknownRiskWrite(sandbox), {"write": True}, "risk.txt")
    side = attempt(root, side_step, "probe.unknown_side_effect", UnknownSideEffectWrite(sandbox), {}, "side.txt")
    print(json.dumps({"tree": str(tree), "unknown_risk": risk, "unknown_side_effect": side}, sort_keys=True))
```

`/tmp/indoubt_text_probe.py`:

```python
"""Does a capability that controls its ERROR TEXT become IN_DOUBT on this tree? (Agent 2)"""
import json, sys, tempfile
from pathlib import Path
tree = Path(sys.argv[1]).resolve(); sys.path.insert(0, str(tree))
import importlib
r21 = importlib.import_module("tests.test_round21_outcome_truth")
from arion.capabilities.registry import ActionSpec
from arion.state.models import PlanStep, VerificationPolicy
class WordingCap:
    name = "probe.wording"; description = "fails with recovery wording, no mutation attempted"
    actions = [ActionSpec(name="get", description="get", required_scope="filesystem:read", risk="low",
                          side_effects="read_only", param_schema={}, default_verification={"policy": "non_empty"})]
    def execute(self, action, params):
        raise RuntimeError("upstream: recovery required for this request")
step = PlanStep(index=0, intent="probe", capability="probe.wording", action="get", scope="filesystem:read",
                params={}, verification=VerificationPolicy("non_empty"), max_attempts=1)
with tempfile.TemporaryDirectory() as td:
    engine, _ = r21._engine(Path(td), planner=r21.FixedPlanner([step], {"probe.wording"}), capabilities=[WordingCap()])
    goal = engine.submit_goal("probe the upstream tool"); final = engine.run_goal(goal.id)
    task = engine.goal_manager.task_history(goal.id)[-1]
    s = task.steps[0]
    out = {"tree": str(tree), "goal": final.status.value, "task": task.status.value, "step": s.status.value,
           "step_outcome_attr": getattr(s, "outcome", None), "error": (s.error or "")[:80],
           "events": sorted({e.kind for e in engine.storage.list_events(task.id)}),
           "recovery_records": len(engine.recovery_store.list_recoveries(goal_id=goal.id)) if hasattr(engine, "recovery_store") else None}
    try:
        from arion.state.outcome import step_outcome
        out["outcome.step_outcome"] = step_outcome(s).value
    except Exception as exc:
        out["outcome.step_outcome"] = f"n/a ({type(exc).__name__})"
    print(json.dumps(out))
    engine.close()
```

### Evidence confidence legend

- **A** — observed in this session on the exact SHA with a recorded command and exit code.
- **B** — observed in this session on a tree that differs from the cited SHA only by byte-identical gate modules or by a single restored mutation; or measured in an earlier session whose logs no longer exist.
- **C** — read from code or from another agent's report; not independently re-run.
- **D** — inference from the above; not directly observed.

Matrix A rows are A for reachability. Matrix B rows are A. F-2.03, F-2.04, F-2.05, F-2.06 (probe), F-2.07, F-2.08 are A. F-2.06's replay inference is D. Agent 1's `crash_append_duplicate` false green is C. F-2.11 item 4 and F-2.13 are A for the observation, INCONCLUSIVE for the defect reading.

## Risk

| Finding | Severity | Reachability / preconditions | Impact |
|---|---|---|---|
| F-2.03 F11 gate unsound | High | any reviewer or CI that relies on `test_issue18_fixed_invariant[F11]`; demonstrated on Agent 3's branch and on PR #30 under one removed call | a release gate can be green while an unknown-risk or unknown-side-effect capability registers, executes and writes with no approval |
| F-2.02 14 open strict xfails | High | PR #30 as it stands | acceptance condition 10 unmet; the affected invariants (optional work, denial provenance, structural verification, poisoned memory, corrected knowledge, concurrent crash, replay) are exactly the work-order's 2, 3, 6, 7, 8, 9 |
| F-2.05 HTTP 500 false success | High on PR #31 and Agent 3; none on PR #30 | a plan that proposes `non_empty` for an HTTP step | a failed fetch is reported as a completed goal |
| F-2.06 text-derived IN_DOUBT | High on PR #31 | any capability or upstream tool that controls its error text | a tool can fence a task by wording; conversely an in-doubt mutation whose text lacks the markers is not fenced by the L529 condition (inference) |
| F-2.08 F03 hang, F05 untested layer | Medium | a regression in `progress.evaluate` / `_contain_final` | a CI run hangs instead of failing; a containment layer can be removed without any test failing |
| F-2.07 stale disposition | Medium | any reader of `RESIDUAL_RISK_DISPOSITION.md` on the candidate base | wrong open/closed picture of the release gate |
| F-2.04 PR #31 not a superset | Medium | integration planning | porting PR #31 wholesale would drop the durable intent journal and the gate modules |
| F-2.11 unowned requirements | Medium | candidate build | dispatch record, `step.recovered`, R3-L families and the F02 residual have no owner on PR #30 |

## Recommended action

1. **F-2.03 (owner: Agent 29 specifies, Agent 6 applies; Agent 2 must not edit the gate).** Split `declaration_taxonomy_fail_open` into two cases, `unknown_risk` and `unknown_side_effects`, each with its own `reproduced`; narrow `except Exception` to `ActionDeclarationError` / `CapabilityDeclarationError`; add a positive control that a valid declaration still registers. Until then, treat `tests/test_f11_closed_declaration_taxonomy.py` as the authoritative F11 regression and the issue-18 F11 gate as advisory.
2. **F-2.02 (owner: Agent 6; taxonomy: Agent 3; sequence: Agent 1).** Close the 14 gates on the candidate and convert each to an ordinary test in the same commit that closes it. R21-C07 ×3 and R21-C11-poisoned are open on all three trees and need a design decision, not a port.
3. **F-2.05 / F-2.06 (owner: Agent 6).** Do not port PR #31's `arion/state/outcome.py`, its text markers or its HTTP verification path. Keep PR #30's `resolve_verification_policy` semantic override and the durable mutation-intent fence; evaluate PR #31's dispatch record and `step.recovered` as requirements only.
4. **F-2.07 (owner: Agent 1 or Agent 6, documentation only).** Add a dated correction to `RESIDUAL_RISK_DISPOSITION.md` §6 items 7 and 8 (and note that the file describes `b9ff6c0`, not the candidate). Do not rewrite the existing text.
5. **F-2.08 (owner: Agent 29 / Agent 6).** Give the suite a per-test timeout or an explicit replan bound so an F03 regression fails instead of hanging; add one test that isolates `_contain_final` (a metadata path whose final component is a symlink with no other layer available) or document the layer as redundant defence.
6. **F-2.11 (owner: Agent 1 to assign).** Assign the dispatch record / `step.recovered` requirement, the R3-L port (L03, L05, L06, L09, L10, L11, L12) and the F02 sufficiency residual.
7. **F-2.12 (owner: Agent 1).** Record in the integration map that PR #31's identity/initiative tests and its parallel outcome tests are out of the gate scope.

### Recommended acceptance checklist (all on one exact candidate SHA)

| # | Check | Command / evidence | Pass condition |
|---|---|---|---|
| 1 | Exact SHA, Python, pytest, command recorded | `git rev-parse HEAD`; `python -V`; `pytest --version` | one SHA for every row below |
| 2 | Native full suite | `python -m pytest -q -ra -p no:cacheprovider` | 0 failed, 0 error, exit 0; every xfail listed and justified |
| 3 | Issue-18 gates | `python -m pytest tests/test_issue18_audit_regressions.py -ra` | 12 ordinary passes; `UNFIXED_GATES` empty; 10 hostile controls and the default-policy control pass |
| 4 | Issue-18 probes | `python scripts/audit_issue18_repro.py` | 12 × `reproduced: false` (exit 1 is the desired state) |
| 5 | Round gates, default | `python -m pytest tests/test_round21_outcome_truth.py tests/test_round22_false_success_loop.py tests/test_round3_coordination_gates.py -ra` | 0 failed, 0 xfailed |
| 6 | Round gates, forced | same with `--runxfail` | 0 failed |
| 7 | F11 per predicate | probe above | both sub-predicates refused at registration with the declaration error type |
| 8 | No text-derived outcome | `grep -rn "IN_DOUBT_MARKERS\|is_in_doubt" arion` | no production classifier keyed on error text |
| 9 | Durable mutation evidence | `grep -n "mutation_intents" arion/state/store.py` | table present; `_persist_mutation_intent` runs before a non-retry-safe effect |
| 10 | HTTP authority | R21-C06 ×2 and R22-C06 ×2 | pass; a 500 under a proposer policy never completes |
| 11 | Reachability | coverage run of each focused file | every authoritative function of matrix A executed |
| 12 | Sensitivity | one mutation per finding (table above) | focused file fails; no run hangs |
| 13 | Orphan / double-count review | matrix A + B + F-2.12 | every gate test traces to a requirement; no test counted twice |
| 14 | Clean environment | fresh clone, fresh venv | same counts as row 2 |
| 15 | CI | GitHub Actions run on the same SHA | green (Agent 27) |
| 16 | Independent verification | Agent 28 verdict on the same SHA | new verdict issued |
| 17 | Residual-risk ledger | dated correction of `RESIDUAL_RISK_DISPOSITION.md` | items 7 and 8 corrected; open items listed |

## Integration

- **Safe to port from PR #30 as-is (requirements and code):** the F01–F12 implementations of matrix A, `resolve_verification_policy` with `SEMANTIC_VERIFICATION_POLICIES`, the mutation-intent journal and fence, `check_goal_coverage`, `unsupported_intent`, the approval payload digest, the redirect authorizer, the bounded provider transport, `validate_action_declaration`, `normalize_observation`.
- **Port as requirement only (no code):** PR #31's durable dispatch record and `step.recovered` event, after Agent 5 / Agent 23 review; Agent 3's `outcomes.py` / `promotion.py` semantics, reconciled with PR #30's goal and security rules.
- **Do not port:** PR #31's `arion/state/outcome.py`, `IN_DOUBT_MARKERS`, its HTTP verification path, its identity/initiative subsystems, and its parallel outcome test files; Agent 3's F11 registration behaviour.
- **Compatibility concerns for Agent 6.**
  - Blocker vocabulary: PR #30's gates expect `work_skipped`; PR #31 emits `required_work_not_executed`. Agent 3 owns the final vocabulary; the gate modules must be updated in the same commit as any rename.
  - Goal terminal state: PR #30 and PR #31 block the goal on skipped required work; Agent 3's branch leaves it `active`. The candidate must keep the terminal `blocked` state (acceptance 2).
  - `step.recovered` and any new event kind must be added to the declared event vocabulary in `arion/observability/events.py` (`EVENT_KINDS`) before any producer emits it.
  - The F11 gate change in item 1 touches `scripts/audit_issue18_repro.py` and `tests/test_issue18_audit_regressions.py`, which are shared gate files; Agent 2 did not modify them.
- **Exact files Agent 6 would touch for the recommendations:** `scripts/audit_issue18_repro.py`, `tests/test_issue18_audit_regressions.py` (F-2.03, with Agent 29's spec); `arion/cognition/progress.py`, `arion/memory/*` (R21-C11/C12, R3-G01/G03); `arion/capabilities/registry.py`, `arion/orchestration/engine.py` (R21-C07, R22-C08, R3-G06); `RESIDUAL_RISK_DISPOSITION.md` (F-2.07); a pytest timeout configuration (F-2.08).

## Limitations

- **No candidate branch exists.** The matrix is anchored on PR #30 @ `97d94d2`, not on `candidate/reliability-2026-12-05` or on PR #30 rebased onto `77dad38`. A rebase changes the parent, so every row must be re-run on the rebased SHA.
- **Local pytest is not CI.** No GitHub Actions run exists on #30 or #31. The only clean-environment evidence (`9589780`) is for `c4619b1`, which predates the memory fix and the gate modules.
- **Publication is incomplete.** The session is pinned to `arena/01f52669-arion`. The prescribed unique branch, the pull request to `coordination/30-agent-work-orders-2026-12-05` and the evidence directory `docs/coordination/agent-evidence/agent-02/` were not created; the probe scripts are embedded verbatim in this report instead. A pull request from the session branch would carry the unrelated Round 1–3 benchmark commits, so none was opened. The Issue #32 registry comment is blocked by an App-token permission error (`Resource not accessible by integration`, HTTP 403, on both `gh issue comment` and the REST endpoint); the same token can comment on pull requests, so the pointer was posted on PR #30. The coordinator should read the report from the session branch or from that comment.
- **Base tree not measured.** `8e490ef` lacks the audit scripts; main `77dad38` is the measured baseline.
- **Coverage is in-process.** F10's crash children (`os._exit`) are not measured; `publish_replace` is only 14/36 covered by the F06 focused file, and the F05/F06/F10 hardening-pass files were not measured separately.
- **Mutation set is single-point.** F06 was not mutated; the F03 mutation produced a hang, not a failure; a mutation that leaves a test green does not prove the layer is unnecessary.
- **R3-L gates are Agent 3's fixtures.** Five fail with a constructor mismatch on PR #30 and PR #31; the seven product-level failures are not established PR #30 defects.
- **Ephemeral evidence.** All worktrees, logs and JSON results lived under `/tmp` and were removed after this report; the numbers above are the record.
- **Shallow clone.** History was fetched without `--unshallow`; no ancestry beyond the fetched refs was inspected.

## Verdict

**NEEDS MORE EVIDENCE — with a clear anchor.** PR #30 @ `97d94d2` is the only inspected tree on which all twelve issue-#22 findings are ordinary passing regressions whose tests demonstrably reach the authoritative code (matrix A, confidence A). It is **not** release-ready: 14 Round 2.1/2.2/3 gates are still strict xfails (F-2.02), the F11 issue-18 gate is unsound (F-2.03), the residual-risk disposition is stale (F-2.07), and four requirement families are unowned (F-2.11). PR #31 @ `4346f1f` and Agent 3 @ `f10fda7` are **not** supersets and must not be merged or ported wholesale (F-2.04, F-2.05, F-2.06). No merge, release or deployment is authorised by this report.
