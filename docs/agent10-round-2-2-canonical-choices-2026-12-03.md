# Agent 10 — Round 2.2: canonical choices, implementation and evidence

**Round:** 2.2 — implementation of the canonical outcome contract
**Author:** Agent 10 (capability system / integration review)
**Date:** 2026-12-03
**Branch:** `arena/b976ac2b-arion` (base `main` @ `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`)
**Specification implemented:** `docs/agent10-canonical-outcome-contract-2026-12-03.md` (Round 2.1)
**Executable oracles:** `tests/test_outcome_truth_cases.py` (32 tests) and `tests/test_no_false_success_invariant.py` (10 tests)
**Status of this document:** record of the canonical choices this round made, where each one lives in the code, which test pins it, and what was measured. It assigns no ADR number and merges no branch.

---

## 0. Verdict

Every strict `xfail` marker in both oracles is gone: the defects the Round-2.1 contract named are fixed in production code, and the oracles now pass on this branch.

| Measurement | Baseline `8e490ef` | This branch |
|---|---|---|
| `test_outcome_truth_cases.py` + `test_no_false_success_invariant.py` (same files on both trees) | 42 tests, **6 passed, 36 failed** | 42 tests, **42 passed** |
| Full suite `tests/` | — | 2102 collected, **2100 passed, 2 skipped, 0 failed, 0 xfailed** |

The central chain reproduced at the baseline — *read fails → avoid guidance → step SKIPPED → task COMPLETED → episode "completed" → "achievable" reflection → prefer guidance → "is achievable" / "is not permitted" beliefs → strategy "succeeded"* — is broken at three independent points: the completion predicate (§1.1), the guidance skip rule (§1.5) and the knowledge-promotion predicate (§1.4).

---

## 1. Canonical choices

Each choice states the rule, why it is the canonical one, where it lives, and the test that pins it.

### 1.1 A task completes only on required work that was attempted and succeeded

**Rule.** `completion_shortfall(task)` in `arion/state/models.py` is the single completion predicate. A task may reach `COMPLETED` only when the plan declares at least one REQUIRED step and every required step is `SUCCEEDED` with at least one dispatched attempt behind it. Optional steps (`PlanStep.required is False`) may end in any state; they never satisfy the predicate and never block it. A plan with no required work cannot complete.

**Why.** "Every step is handled" is not success. A skipped, denied, never-run, in-doubt or failed required step is unsatisfied work whatever the other steps did.

**Where.** `arion/state/models.py` (`PlanStep.required`, `step_earned_success`, `completion_shortfall`); both completion paths in `arion/orchestration/engine.py` (`_run_task_owned`, `_complete_task_shared`); the mirror in `arion/cognition/progress.py` (rule 8, which now counts only `step_earned_success` steps).

**Gate.** `test_case01_all_required_steps_skipped_never_become_success`, `test_case02_some_required_steps_skipped_never_become_success`, `test_case03_optional_skip_does_not_block_completion`, `test_required_step_skipped_is_not_success`.

### 1.2 A step's outcome vocabulary separates "never dispatched", "failed", "skipped", "denied" and "in doubt"

**Rule.** `StepStatus` gains `NOT_RUN` (never dispatched: terminal goal, missing capability, unusable evidence policy, lock wait, scheduler failure) and `IN_DOUBT` (dispatched, no terminal outcome ever recorded). `FAILED` now means *dispatched and unsuccessful*; `SKIPPED` means *deliberately not executed*. Every one of the engine's `FAILED` assignments that can be reached without a dispatch was changed to `NOT_RUN`.

**Why.** Only an attempt can fail. Recording a never-dispatched step as `FAILED` produced negative knowledge ("X on R fails") about work that was never tried.

**Where.** `arion/state/models.py`; `arion/orchestration/engine.py` (20 `NOT_RUN` sites); `arion/memory/lifecycle.py` (`verification` keys `passed / failed / skipped / not_run / in_doubt / denied / required / policies / unverifiable / conflicted / readback`).

**Gate.** `test_case08_interrupted_required_step_is_not_recorded_as_failed`, `test_step_without_declared_evidence_is_not_counted_as_verified`, oracle rule N1.

### 1.3 Evidence must be declared, non-vacuous and not the executor's own report

**Rule.**
* A step with no declared verification policy is refused before dispatch (`NOT_RUN`, reason recorded).
* A `schema_keys` policy with an empty key list checks nothing: verification fails.
* The historical `non_empty` fallback (`authority = historical_default`) is refused for a mutating action.
* `write_verified` / `append_verified` are *self-report* policies. After such a policy passes, the engine confirms the postcondition through an **independent read-back**: a different registered read-only capability for the same resource kind reads the resource back and the planned bytes must be there (exact for a write, the file's tail for an append). No observer, an observer error or a mismatch fails closed; a non-retry-safe mutation then goes to recovery.

**Why.** A capability's return value is a claim, not evidence. The invariant test stands in for a buggy or hostile writer that reports success without writing.

**Where.** `ArionEngine._normalize_step_verification`, `_verify`, `_verify_step`, `_independent_readback`, `_readback_observer`; `arion/memory/models.py` (`verified_success_steps` requires a passed read-back for a self-report policy).

**Gate.** `test_case07_vacuous_schema_keys_is_unverifiable`, `test_mutation_is_not_validated_by_the_executors_self_report`, `test_step_without_declared_evidence_is_not_counted_as_verified`.

### 1.4 Knowledge is promoted only from established success, real denials and attempted failures

**Rule.**
* `prefer` guidance, "X on R is achievable" beliefs and "Goal G is achievable" lessons derive only from steps whose success is established (attempted, declared non-vacuous policy, not unverifiable/conflicted, not the executor's report alone).
* A permission belief ("is not permitted by current policy") derives only from an episode with a real authorization denial for that target.
* A failure belief ("X on R fails (category)") derives only from a step that was actually attempted.
* A newer claim about one target supersedes the older active claim; a newer goal lesson about the same goal text supersedes the older one. The superseded rows are kept as history; the new row records `supersedes` / `correction` provenance.

**Why.** Stale or unfounded positive knowledge is self-perpetuating: it drives the next plan and is re-confirmed by it.

**Where.** `arion/memory/models.py`, `arion/memory/guidance.py`, `arion/memory/reflector.py`, `arion/cognition/deriver.py` (`_BELIEF_RE` now matches both `is <predicate>` and `fails (<category>)`, so a later failure supersedes an earlier "achievable"), `arion/cognition/models.py` (`PROVENANCE_KEYS`), `ArionEngine._derive_beliefs`, new event kind `belief.superseded`.

**Gate.** `test_case10_later_failure_supersedes_the_earlier_success`, `test_failure_is_not_recorded_as_a_policy_denial`, oracle rules K1/K2/K3/K5/K7/K9.

### 1.5 Memory may change how required work is attempted, never what it targets

**Rule.**
* A step whose target the goal text NAMES is never re-targeted by guidance, whatever its `required` flag. A REQUIRED step is re-targeted only when the goal text is known and does not name its target — i.e. the planner itself chose that target as a means ("README.md" for "inspect this repository"). With no goal text the transform fails closed and re-targets optional steps only.
* A failure-derived `avoid` (any strategy other than `defer`) never skips REQUIRED work: the step stays pending with provenance `retry_required` and is attempted again. Only a denial-derived `avoid` (`strategy == "defer"`) or an OPTIONAL step is skipped, explicitly, with provenance.

**Why.** Re-targeting let "read beta.txt" be reported complete after reading alpha.txt; skipping on a past failure made a goal permanently unachievable and, at the baseline, completed it with zero executions.

**Where.** `arion/memory/guidance.py` (`_goal_names_resource`, `apply_guidance_to_steps(..., goal_description=...)`, Strategy 3); both planners pass the goal text.

**Gate.** `test_case11_false_guidance_substitutes_the_requested_resource`, `test_case11_false_guidance_in_memory_cannot_manufacture_success`, `test_failed_work_retried_on_the_next_cycle_never_becomes_success`, `test_required_step_is_never_retargeted_by_a_prefer`, `test_failure_derived_avoid_never_skips_required_work`, `test_repeated_failure_changes_execution_strategy` (planner-level strategy change still works).

### 1.6 A non-idempotent mutation whose attempt never reached an outcome is IN DOUBT

**Rule.** `mutation.attempted` is emitted and persisted before the capability runs. If a non-idempotent mutating action has a dispatched attempt with no terminal mutation event (`mutation.succeeded` / `mutation.failed` / `mutation.requires_recovery`), the step is `IN_DOUBT`: it is never dispatched again, a durable recovery record is created, the task fails with the reason, and the episode's outcome is `in_doubt` (neither `completed` nor `failed`, and no guidance or belief is derived from it). The scheduler work row of a crashed attempt is `failed`, never `completed`.

**Why.** After a crash inside a non-idempotent mutation the world may already have changed. Replaying it can duplicate the effect; reporting it as success or failure would record a known outcome for an unknown one.

**Where.** `ArionEngine._in_doubt_sensitive`, `_has_in_doubt_attempt`, `_fence_in_doubt_step`, `_record_recovery_required`, `_run_step_worker` (`attempt_crashed`); `arion/memory/lifecycle.py`, `guidance.py`, `reflector.py`.

**Gate.** `test_case09_in_doubt_mutation_is_neither_completed_nor_repeated`, `test_case09_in_doubt_attempt_is_never_recorded_as_a_failure`, `test_case09_scheduler_row_does_not_advertise_a_crashed_attempt_as_complete`, oracle rules R1/S1/T2.

### 1.7 Every attempt's observation is retained; contradictions are flagged, not promoted

**Rule.** `PlanStep.attempt_results` keeps every attempt that returned an observation (attempt number, observation, verification verdict). If two attempts of one step returned different observations, or two steps of one task OBSERVED the same target (capability, action, resource) with different results, the involved steps are marked `conflicted`, an `observation.conflict` event is emitted, the result is not established (`step_earned_success` is false, the task cannot complete) and the episode files the step under `unverifiable`. Mutating steps are excluded from the cross-step rule: the results of two mutations on one target are expected to differ.

**Why.** Only the last observation used to survive, so a task could be promoted on evidence that disagreed with itself.

**Where.** `arion/state/models.py`; `ArionEngine._execute_attempts`, `_flag_conflicting_observations`.

**Gate.** `test_case10_conflicting_attempts_are_retained_and_not_promoted`, `test_case10_conflicting_observations_of_one_resource_are_flagged`, oracle rules C1/C2/C3.

### 1.8 An action's own definition of a successful observation always applies

**Rule.** `ActionSpec.observation_contract` is a predicate over the observation that the engine applies in addition to the declared verification policy. `http.get` declares it: only a 2xx/3xx status is a successful fetch. A plan cannot opt out by declaring `schema_keys[status, body]`.

**Why.** A well-shaped error response (HTTP 500 with a body) passed shape-only verification and was recorded as a successful fetch.

**Where.** `arion/capabilities/registry.py` (`ActionSpec.observation_contract`), `arion/capabilities/http.py` (`_http_success`), `ArionEngine._verify`.

**Gate.** `test_case06_http_error_status_never_becomes_success`, `test_http_error_status_never_becomes_success`.

### 1.9 The deterministic planner decomposes only what a read can satisfy

**Rule.** The read fallback of `DeterministicPlanner` applies only to goals whose intent is to read (a read verb in request position, or a question word). "rename source.txt to target.txt", "move a.txt to b.txt", "write report.txt", "delete notes.txt" raise "goal not decomposable" instead of planning a read that would complete the goal without doing the work.

**Why.** The goal was reported `COMPLETED` although its postcondition (target.txt) was unmet.

**Where.** `arion/intelligence/planner.py` (`_is_read_intent`, fallback branch).

**Gate.** `test_unsupported_intent_never_completes_without_its_postcondition`.

### 1.10 Disabling episodic memory does not disable the goal lifecycle

**Rule.** `build_engine(memory=False)` still wires the cognitive store, world monitor, strategy selector and `GoalManager`. Only the `CognitiveState` facade, which derives beliefs from episodes, needs a memory store.

**Why.** With memory disabled there was no goal state machine at all, so the completion predicate could not be evaluated.

**Where.** `arion/bootstrap.py`.

**Gate.** `test_case13_memory_disabled_still_evaluates_the_goal_lifecycle`.

### 1.11 A failure says which required step did not succeed and why

**Rule.** The task error for a completion shortfall names every unsatisfied required step, its status and its reason (`skipped_reason` or `error`).

**Where.** `completion_shortfall` + both completion paths.

---

## 2. Test-contract changes

Legacy tests that encoded the old contract were rewritten to the new one; none was weakened to make a gate pass.

| File | Change |
|---|---|
| `tests/test_atomic_approval.py`, `tests/test_latest_plan_execution_authority.py`, `tests/test_verification_engine_authority.py` | a never-dispatched step is `NOT_RUN` |
| `tests/test_task_lifecycle_fencing.py` | seeded successes carry `attempts = 1`; recovery fence asserts `NOT_RUN`; split-crash double crashes the snapshot save that follows the recovery commit |
| `tests/test_step_skipped.py`, `tests/test_replanning.py` | skips mark optional steps; an all-skipped or required-skipped task is `FAILED`; failure-driven replans keep the goal `ACTIVE` and record `retry_required` |
| `tests/test_guidance_hardening.py` | substitution tests use optional steps; three new tests pin that required / goal-named work is never re-targeted |
| `tests/test_progress_evaluator.py`, `tests/test_latest_plan_completion_authority.py` | seeded successes carry `attempts = 1` (a recorded success with no attempt is not progress) |
| `tests/test_memory_reflection.py` | completed-episode fixtures declare `policies` / `unverifiable` |
| `tests/test_checkpoint_retention.py` | a crashed non-idempotent attempt is fenced as `IN_DOUBT`, not replayed |
| `tests/test_scheduler_restart.py` | a subprocess that dies inside a non-idempotent mutation is fenced; the goal waits on the recovery record |
| `tests/test_concurrency_model.py` | the slow reader really reads (it is the independent observer for mutations) |
| `tests/test_outcome_truth_cases.py` | oracle: `required` kwarg, real-denial cases 01/02, conflict flagging, case 11 re-framed around guidance that no longer holds, markers removed |
| `tests/test_no_false_success_invariant.py` | markers removed; expectations updated to `NOT_RUN` / honest retry |

---

## 3. Measurements

```
# baseline (production code at 8e490ef, oracle files from this branch)
42 tests: 6 passed, 36 failed        # /tmp/arion-r22/baseline-oracles.log

# this branch
42 tests: 42 passed
tests/: 2102 collected, 2100 passed, 2 skipped, 0 failed, 0 xfailed
```

The baseline run uses the same two oracle files, so each of the 36 failures is a gate that the baseline code does not satisfy.

---

## 4. Residual risks and limits

1. **The read-back observer is chosen implicitly** — any registered read-only capability for the same resource kind and parameter that is not the executor. A read capability that lies would defeat it; an external authority (evidence grade E4) does not exist.
2. **Read-back covers the self-report policies only.** A mutating step that declares another policy is verified at that policy's grade.
   The read-back runs inside the authorization already granted for the mutation (same resource, same boundary); it is not a separately authorized step and is recorded as `verification.readback`.
   The observer's own limits apply: a file that has grown past the read cap (1 MB) cannot be read back and the mutation fails closed.
3. **In-doubt detection is conservative.** `mutation.attempted` precedes the capability call, so a crash *before* any effect is also fenced. That is the price of not being able to tell the two cases apart.
4. **Conflict detection on observations can be strict.** Two reads of one target that legitimately straddle a world change are flagged as conflicting and not established.
5. **"Named by the goal" is a token match** on the resource or its final path segment. A goal that refers to a resource only indirectly is protected by the plan's `required` flag, not by the name check.
6. **The scheduler row of an in-doubt attempt is `failed`.** It means "the unit of work did not complete", not "the mutation failed".

---

## 5. Files changed in this round

Production: `arion/bootstrap.py`, `arion/capabilities/http.py`, `arion/capabilities/registry.py`, `arion/cognition/deriver.py`, `arion/cognition/models.py`, `arion/cognition/progress.py`, `arion/intelligence/model_planner.py`, `arion/intelligence/planner.py`, `arion/memory/guidance.py`, `arion/memory/lifecycle.py`, `arion/memory/models.py`, `arion/memory/reflector.py`, `arion/observability/events.py`, `arion/orchestration/engine.py`, `arion/state/models.py`.

Tests: the eleven files in §2.
