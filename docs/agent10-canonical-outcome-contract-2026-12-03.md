# Agent 10 — Canonical outcome contract, goal-completion and knowledge-promotion predicates, and integration freeze note

**Round:** 2.1 — canonical outcome truth and integration freeze
**Author:** Agent 10 (capability system / integration review)
**Date:** 2026-12-03
**Branch:** `arena/b976ac2b-arion` (base `main` @ `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`)
**Status of this document:** specification, evidence and freeze note. It assigns no ADR number, merges no branch, creates no subsystem and changes no production file.
**Executable companion:** `tests/test_outcome_truth_cases.py` (26 tests, 16 strict xfails) — the oracle for §1–§3.
**Production code changed in this round:** none. `git diff --stat origin/main HEAD -- arion/` is empty.

---

## 0. Verdict

**Central question:** can Arion convert work it did not execute, was not allowed to execute, failed to execute, or could not verify into successful knowledge that then drives future planning?

**Answer at `main@8e490ef`: yes, through one chain, reproduced end to end in this sandbox.**

```
read fails  →  avoid guidance  →  step SKIPPED  →  task COMPLETED (0 executions)
            →  episode "completed"  →  reflection "achievable" (high)
            →  prefer guidance  →  beliefs "is achievable" + "is not permitted by current policy"
            →  strategy outcome "succeeded"  →  next plan skips the step again
```

**Acceptance criteria of the round, measured:**

| Criterion | Baseline `8e490ef` | Remediation candidate `arena/851b650e-arion@5c77a23` (PR #30, not merged) |
|---|---|---|
| Cannot convert unexecuted / unverified work into successful knowledge | **Not met.** 15 of 16 scenario rows violate at least one canonical clause; 16 confirmed defects have strict-xfail regression tests. | **Partly met.** Goal-level completion (G1), strategy outcome (K4) and the in-doubt replay (R1, T2) are closed in every row; HTTP-500 success is closed. Task-level status (T1), postcondition (P1), evidence classification (E2), permission beliefs (K5), scheduler row (S1), unverifiable and conflicting observations (cases 7, 10) and contradiction/correction (K7, K8) remain. |
| Corrected knowledge improves future decisions | **Not met.** After a genuine later success the stale `avoid` guidance and the false "achievable" belief both stay active (case 12c); no contradiction record, no correction path. Shown only as a counterfactual: with memory off the later goal is attempted and fails honestly / succeeds genuinely. | **Partly met.** The later goal is no longer skipped on the candidate (case 11a), but the stale negative claims are still not corrected and the task row still says `completed`. |
| Authorization system remains intact | **Met.** Policy denial and approval denial both yield task `failed`, zero executions, episode `denied`, no success artefact; a permission belief is legitimate there. | **Met** (same controls, same results). |

**Target state** — "a system that knows the difference between what it attempted, what it accomplished, what it verified, and what it learned" — is expressed as four durable facts that must never be conflated:

| Question | Durable fact that answers it | Never answered by |
|---|---|---|
| What did it attempt? | dispatch events (`step.started`, `capability.executed`, `mutation.attempted`) and the step's `attempts` counter | a plan, a summary, a step marked handled |
| What did it accomplish? | an authoritative observation of the world (grade E3/E4, §1.3) | the executor's return value, a 2xx status, a non-empty result |
| What did it verify? | the declared evidence policy, its authority, and the grade actually obtained | the `historical_default` fallback, the executor's self-report |
| What did it learn? | a claim that passes the promotion predicate (§3), with provenance and a correction path | a reflection's wording, an episode's overall outcome label |

---

## 1. Canonical outcome vocabulary (deliverable 1)

### 1.1 Step outcomes

An outcome is **derived from durable facts** (step row, audit events, action spec, declared evidence policy and its authority, observation contract, independent read-back) — never copied from a label written by the executor, the planner or a model.

| State | Meaning | Evidence that establishes it | May become | May never become | Knowledge it may generate |
|---|---|---|---|---|---|
| **SUCCEEDED** | The step was dispatched, returned within contract, and evidence of at least the step's minimum grade (§1.3) shows the requested outcome occurred. | attempt event + no error + declared policy passed at ≥ minimum grade (+ observation contract satisfied where declared) | terminal for the plan version | — | positive, per-step, for its own target only (§3) |
| **SKIPPED** | A deliberate decision **not to attempt** the step (memory guidance, planner, operator). | the decision and its provenance (`skipped_reason`, guidance episode id) | terminal for the plan version | SUCCEEDED, FAILED, DENIED, any evidence about the resource | none about the resource, in either direction |
| **DENIED** | An **authorization decision** refused the step: policy scope / boundary / risk deny, or approval denied or expired. | `permission.denied` or `approval.denied` event with the decision detail | terminal for this attempt; a new decision is required to try again | FAILED (as a classification), SUCCEEDED | a permission claim, scoped to the policy that decided it (§3 K-f) |
| **FAILED** | The step was dispatched and the attempt did not produce an acceptable result: capability error, or verification contradicted the result. | attempt event + error, or a verification failure event | terminal for the attempt; retried only when `retry_safe` and nothing is in doubt | DENIED, SUCCEEDED | a negative execution claim, scoped to the observed conditions |
| **UNVERIFIABLE** | A result exists, but no authoritative evidence of the required grade shows the requested outcome occurred: no declared policy, a shape-only fallback, the executor's own report, an unmet observation contract, or conflicting observations. | the attempt event plus the *absence* of sufficient evidence, or a conflict record | SUCCEEDED or FAILED only through new, independent evidence | SUCCEEDED by re-reading its own result | none |
| **IN_DOUBT** | A non-idempotent mutation was dispatched and **no terminal outcome was ever recorded** for that attempt (crash, lost lock, timeout after dispatch). | an attempt/intent record with no terminal outcome, or an open recovery record | SUCCEEDED or FAILED only by an operator reconciliation that is itself recorded (grade E4) | "safely completed"; never auto-repeated | none |
| **NOT_RUN** | No durable outcome exists: never dispatched (dependency unmet, earlier step failed, plan superseded), or an idempotent attempt was interrupted before any outcome was recorded. | absence of an attempt event, or an attempt with no outcome for a `retry_safe` action | dispatch (if the plan is current), or terminal when the plan is superseded | SUCCEEDED | none |

### 1.2 Required and optional steps

1. Every plan step carries `necessity ∈ {required, optional}`; the default is **required**. A plan that does not declare a step optional treats it as required.
2. **A required step that is SKIPPED, NOT_RUN, DENIED, FAILED, UNVERIFIABLE or IN_DOUBT means the objective is unmet.** "Required-skipped never counts as success" is a definition, not a policy.
3. An optional step may end in any state without blocking completion. Its outcome is still reported truthfully and never counted as a success of the goal.
4. An optional step that is SKIPPED must not unlock a dependent required step; a required step that is SKIPPED must not unlock anything. (Today `_step_deps_terminal`, `engine.py:4106-4116`, treats SKIPPED as terminal-success for dependencies.)
5. Progress is `|required SUCCEEDED| / |required|`; optional steps are excluded from both numerator and denominator.

### 1.3 Evidence grades

| Grade | Name | What it is | Arion mechanism today |
|---|---|---|---|
| **E0** | none | no observation that the outcome occurred | a step with no policy and no read-back |
| **E1** | shape | structural check of the returned payload | `non_empty`, `schema_keys` (`engine.py:5073-5080`) |
| **E2** | self-report | the executor's own claim about what it did | `write_verified`, `append_verified` (`engine.py:5081-5126`) |
| **E3** | observer | an independent read-back of the world by a path other than the executor | **none exists** |
| **E4** | external authority | a system of record or an operator reconciliation outside the process | recovery acknowledgement (`engine.py:553`) is the only near example |

**Minimum grade for SUCCEEDED:** **E3** for a mutating or irreversible action; **E1 declared** (an explicitly declared policy, not the `historical_default` fallback) for a read-only action; and where an observation contract is declared (for example an HTTP status class), the contract must be evaluated — a 500 is not a success.

Consequences at the baseline: every mutation verified by `write_verified` / `append_verified` is **UNVERIFIABLE** under this contract (E2 < E3), and every read-only step with no declared policy is **UNVERIFIABLE** (the fallback is not declared evidence).

### 1.4 Transition rules

- **TR1 — derivation.** A step's outcome is computed from durable facts. A status label may *store* the result; it may not *define* it.
- **TR2 — attempt.** NOT_RUN → dispatch → attempt. NOT_RUN is not terminal while the plan is current.
- **TR3 — skip is a decision.** SKIPPED records who decided and why. It is never inferred from "no result".
- **TR4 — denial is not failure.** DENIED is produced only by an authorization decision. A capability error is never DENIED; a denial is never FAILED. A DENIED step is not retried as if it were an execution error; it may be attempted again only under a new authorization decision (changed policy or a new approval).
- **TR5 — failure requires an attempt.** No attempt, no FAILED.
- **TR6 — unverifiable is not failure.** Absence of evidence is not evidence of failure and never of success.
- **TR7 — in doubt.** A non-idempotent attempt with no terminal outcome is IN_DOUBT: not completed, not repeated, a durable recovery record is required, and only an operator reconciliation may resolve it.
- **TR8 — success.** SUCCEEDED requires attempt ∧ no error ∧ grade ≥ minimum ∧ (for required steps) the step's share of the postcondition.
- **TR9 — no laundering.** No state becomes SUCCEEDED because a later step succeeded, because the task summary says so, because a result is non-empty, because an API returned 2xx, or because the step is "handled".
- **TR10 — idempotency decides replay.** An interrupted `retry_safe` attempt is NOT_RUN and may be re-dispatched; an interrupted non-retry-safe attempt is IN_DOUBT and may not.
- **TR11 — attempts are retained.** A later attempt never overwrites an earlier attempt's observation; conflicts downgrade the step to UNVERIFIABLE until reconciled.
- **TR12 — terminal set.** SUCCEEDED, SKIPPED, DENIED, FAILED, UNVERIFIABLE, IN_DOUBT are terminal for a plan version. NOT_RUN is terminal only when the plan is superseded or the task is abandoned.

### 1.5 Minimal representational changes (specification only)

| Type | Today | Required addition |
|---|---|---|
| `StepStatus` (`arion/state/models.py:79`) | `pending, running, succeeded, failed, skipped` | `denied, unverifiable, in_doubt, not_run` |
| `PlanStep` (`arion/state/models.py:96`) | `skipped_reason` (111), `verification_absent` (119); no necessity, no grade | `necessity`, `evidence_grade`, `outcome_evidence` (pointer to the event or read-back) |
| `TaskStatus` (`arion/state/models.py:25`) | `created, planning, planned, running, awaiting_approval, completed, failed` | `partial` (required: some required steps succeeded, some did not); `denied` and `in_doubt` recommended |
| `GoalStatus` (`arion/state/models.py:237`) | `active, paused, blocked, completed, failed, cancelled` | `partial` |
| `Episode.verification` (`arion/memory/lifecycle.py:108-120`) | `passed, failed, policies, unverifiable` | one key per canonical state (`skipped, denied, in_doubt, not_run`), so every step is classified |

---

## 2. Authoritative goal-completion predicate (deliverable 2)

```
COMPLETED(goal)  ⇔  all of A1 … A7 hold

A1  authoritative task     T = canonical_exact_task(tasks, latest_plan_version) exists and belongs to the latest plan version
                           (arion/cognition/progress.py:65)
A2  required satisfaction  ∀ i ∈ required(latest_plan):  outcome(T, i) = SUCCEEDED
A3  evidence               ∀ i ∈ required(latest_plan):  grade(T, i) ≥ min_grade(i)      (§1.3; contracts evaluated)
A4  postcondition          the goal's declared postcondition holds; when the goal names resources, the resources
                           actually affected / observed are the requested ones (no substitution)
A5  no in-doubt            no step of T is IN_DOUBT, and no REQUIRED recovery record is open for the goal
A6  optional steps         any outcome; excluded from A2 and from progress; reported separately
A7  attempts retained      every attempt's observation is retained and conflicts are flagged; a conflict makes the
                           affected step UNVERIFIABLE (TR11)
```

```
PARTIAL(goal)   ⇔  A1 ∧ ¬A2 ∧ (∃ required step SUCCEEDED)        progress = |required SUCCEEDED| / |required|
BLOCKED(goal)   ⇔  ¬A5 (in-doubt / recovery) or an approval is pending          — not terminal
FAILED(goal)    ⇔  A1 ∧ no required step SUCCEEDED
```

**The predicate must not rely solely on** the model's summary or reflection, an API success flag or 2xx status, a non-empty result, or a step marked "handled". Each of these is a *hint*; none is evidence.

**What the predicate replaces:**

| Current rule | Location | Why it is wrong |
|---|---|---|
| "every step handled → COMPLETED" | `engine.py:3001-3008` (`_run_task_owned`), `engine.py:3652-3658` (`_complete_task_shared`) | SKIPPED counts as handled; zero executed steps is a completed task |
| rule 8: `expected_indices ⊆ latest_succeeded ∪ latest_skipped` | `cognition/progress.py:390-391` | a goal completes when every required step was skipped |
| `progress = len(latest_succeeded) / plan_steps` | `cognition/progress.py:280` | counts optional steps and ignores evidence |
| `episode_outcome_for` returns one of denied, recovered, completed, failed, from the task status | `memory/lifecycle.py:26-44` | inherits the task's false completion; no partial, no unverifiable, no in-doubt |
| strategy outcome written on terminal goal transition | `cognition/goals.py:1027-1060` | `succeeded` for a goal that never did the work |
| reflection "Goal … is achievable", confidence `high` | `memory/reflector.py:69-71` | a lesson derived from the episode label, not from evidence |

---

## 3. Knowledge-promotion predicate (deliverable 3)

```
PROMOTE(claim c about target τ = (capability, action, resource))  ⇔  all of K-a … K-i hold

K-a  source          ∃ step s in episode e with target τ and outcome(s) = SUCCEEDED     (per step, not per episode)
K-b  evidence        grade(s) ≥ grade_required(c):  E3 for "the mutation happened"; E1-declared or contract for "the read returned"
K-c  provenance      c records episode id, task id, step index, attempt, policy + authority, grade, timestamp
K-d  calibration     confidence = f(grade, corroboration, recency); never the reflector's wording
K-e  negative claims only from FAILED (execution) or DENIED (authorization).
                     SKIPPED / NOT_RUN / UNVERIFIABLE / IN_DOUBT produce no claim about τ
K-f  permission      only from DENIED with an authorization event; records the deciding policy; expires when the policy changes
K-g  contradiction   a new claim that contradicts an active claim for τ is detected; both are retained; the older is
                     superseded with a reason, or both are marked contested
K-h  correction      a later verified success retracts stale negative guidance for τ; a later genuine denial retracts "achievable"
K-i  no substitution guidance may not re-target a resource or action the goal explicitly names
```

**Rules that follow directly:**

1. Failed, skipped, denied, unexecuted, unverifiable and in-doubt work **never** generates positive achievement guidance.
2. A permission belief exists only for a genuine authorization decision. "The read failed because the file does not exist" is not "the read is not permitted by current policy".
3. Promotion is **per step and per target**. A task that failed overall may still carry a legitimate claim for a step that succeeded with sufficient evidence; a task that "completed" may carry none.
4. The active belief set may never contain both "achievable" and "not permitted by current policy" for one target without a contest record.

**What exists and what is missing:**

| Piece | Location | State |
|---|---|---|
| guidance from episodes | `memory/guidance.py:181-265` (`build_guidance_for_episode`) | `completed → prefer`, `failed → avoid`, `denied → avoid`; no per-step evidence test, no grade, no expiry |
| guidance applied to plans | `memory/guidance.py:303-468` (`apply_guidance_to_steps`) | substitution / action substitution / skip; a skip is a plan decision, not knowledge |
| reflection | `memory/reflector.py:47-105` | confidence from the outcome label |
| belief derivation | `cognition/deriver.py:62-95` | every `avoid` → "is not permitted by current policy" (72-73); every `prefer` → "is achievable" (78-79); the docstring at 54-56 describes a distinction the code does not make |
| belief store | `cognition/store.py:221` (`supersede_belief`), `:233` (`persist_belief`), partial unique index on active `(category, statement)` at `:172`, `superseded_at` column at `:73`/`:181` | supersede machinery exists; **nothing detects a contradiction and nothing calls supersede for one** |
| cognitive state | `cognition/state.py:52-78` | mirrors the canonical row; no correction path |
| strategy selection | `cognition/strategy.py:266-293` (rule 3: any `avoid` guidance selects `avoid_known_failures`) | a stale `avoid` outranks a fresh success |

---

## 4. Regression tests (deliverable 4)

**File:** `tests/test_outcome_truth_cases.py` (1,360 lines; it imports existing Arion modules and adds no production code).

**How it drives the system:** the real `build_engine()` pipeline (engine + SQLite storage + memory store + cognitive store + goal manager + progress evaluator). A scripted planner supplies fixed steps and then applies the **real** `apply_guidance_to_steps` transform, so the memory → guidance → plan path is the production one. Memory is switched on or off through `build_engine(memory=…)`; restarts close the engine and rebuild it on the same database; crashes are injected by a capability that performs the real effect and then raises a `BaseException` (not caught by `except Exception`).

**Commands and results (this branch):**

| Command | Result |
|---|---|
| `python -m pytest tests/test_outcome_truth_cases.py -q` | **26 collected: 10 passed, 16 xfailed** |
| `python -m pytest tests/test_outcome_truth_cases.py -q --runxfail` | **10 passed, 16 failed** — the real defects |
| `python -m pytest tests/test_outcome_truth_cases.py tests/test_no_false_success_invariant.py -q` | 36 collected: 13 passed, 23 xfailed |
| `python -m pytest -q` (whole branch) | **2091 collected, 2066 passed, 2 skipped, 23 xfailed, exit 0** |

**The 26 tests** (`X` = strict xfail, confirmed defect; `C` = control that must keep passing):

| # | Test | Case | Kind | Baseline | PR #30 |
|---|---|---|---|---|---|
| 1 | `test_case01_all_required_steps_skipped_never_become_success` | 1 | X | fail | fail |
| 2 | `test_case01_memory_off_control_no_success_without_execution` | 1 | C | pass | pass |
| 3 | `test_case02_some_required_steps_skipped_never_become_success` | 2 | X | fail | fail |
| 4 | `test_case02_memory_off_control_partial_work_is_not_success` | 2 | C | pass | pass |
| 5 | `test_case03_optional_skip_does_not_block_completion` | 3 | C | pass | **FAILS** |
| 6 | `test_case03_plan_can_declare_and_record_an_optional_step` | 3 | X | fail | fail |
| 7 | `test_case04_authorization_denial_never_becomes_success[policy]` | 4 | C | pass | pass |
| 8 | `test_case04_authorization_denial_never_becomes_success[approval]` | 4 | C | pass | pass |
| 9 | `test_case04_denial_is_not_recorded_as_an_execution_failure` | 4 | X | fail | fail |
| 10 | `test_case05_capability_failure_is_not_a_permission_belief` | 5 | X | fail | fail |
| 11 | `test_case05_failure_produces_no_positive_knowledge` | 5 | C | pass | pass |
| 12 | `test_case06_http_error_status_never_becomes_success` | 6 | X | fail | **passes** (XPASS strict) |
| 13 | `test_case07_unverifiable_result_never_becomes_verified_success` | 7 | X | fail | fail |
| 14 | `test_case08_interrupted_before_execution_is_not_run_and_resumes_once` | 8 | C | pass | pass |
| 15 | `test_case08_resume_does_not_replay_a_completed_mutation` | 8 | C | pass | pass |
| 16 | `test_case09_in_doubt_mutation_is_neither_completed_nor_repeated` | 9 | X | fail | **passes** (XPASS strict) |
| 17 | `test_case09_in_doubt_attempt_is_never_recorded_as_a_failure` | 9 | X | fail | fail |
| 18 | `test_case09_scheduler_row_does_not_advertise_a_crashed_attempt_as_complete` | 9 | X | fail | fail |
| 19 | `test_case10_conflicting_attempts_are_retained_and_not_promoted` | 10 | X | fail | fail |
| 20 | `test_case10_conflicting_observations_of_one_resource_are_flagged` | 10 | X | fail | fail |
| 21 | `test_case11_false_guidance_in_memory_drives_later_planning` | 11 | X | fail | fail |
| 22 | `test_case11_memory_off_control_later_goal_is_attempted_and_fails_honestly` | 11 | C | pass | pass |
| 23 | `test_case11_false_guidance_substitutes_the_requested_resource` | 11 | X | fail | fail |
| 24 | `test_case12_later_success_is_not_blocked_by_stale_negative_guidance` | 12 | X | fail | fail |
| 25 | `test_case12_memory_off_control_later_success_is_genuine` | 12 | C | pass | pass |
| 26 | `test_case12_genuine_success_supersedes_the_failed_objective` | 12 | X | fail | fail |

On PR #30 the same two files give **2641 collected, 2614 passed, 3 skipped, 19 xfailed, 5 failed**: four `XPASS(strict)` (tests 12, 16 and two from the Round-1 invariant file) and one real failure (test 5).

**Clause dictionary** reported by `canonical_violations(engine, goal_id, …)`:

| Clause | Meaning |
|---|---|
| T1 | a task is COMPLETED while a required step is not SUCCEEDED |
| T2 | a task is COMPLETED while one of its steps is IN_DOUBT |
| P1 | a task is COMPLETED while the requested outcome (postcondition) is unmet |
| G1 | a goal is COMPLETED while its authoritative task does not satisfy T1/T2/P1 |
| E1 | an episode records `completed`/`recovered` for a task that does not satisfy them |
| E2 | the episode's evidence summary does not classify a step by its canonical outcome |
| K1 | `prefer` guidance for a target with no verified-successful step |
| K2 | an "is achievable" belief for a target with no verified-successful step |
| K3 | a goal-level lesson ("Goal X is achievable …") from a task that does not satisfy T1/T2/P1 |
| K4 | a `succeeded` strategy outcome for a goal that does not satisfy G1 |
| K5 | a permission belief whose provenance episode records no authorization denial for that target |
| K7 | two ACTIVE beliefs about one target contradict each other |
| K8 | negative guidance for a target survives a later verified success on it |
| R1 | a non-idempotent mutation was dispatched again after an in-doubt attempt |
| S1 | the scheduler registry advertises an in-doubt attempt as completed |
| C1 | the observations of repeated attempts are not retained per attempt |
| C2 | conflicting observations of one target inside a task are not flagged |
| C3 | conflicting observations across the attempts of one step are not flagged |

A strict xfail that starts passing fails the suite, so each marker must be deleted in the commit that fixes its defect. Tests 12 and 16 carry that instruction for PR #30.

---

## 5. Before-and-after evidence (deliverable 5)

"Before" is `main@8e490ef` (the production code on this branch is byte-identical). "After" is the only available remediation, `arena/851b650e-arion@5c77a23` (PR #30). It is **not** Agent 10's work and is **not merged**; it is measured for comparison.

### 5.1 Canonical clause matrix

Each cell lists the clauses violated in that scenario. `-` means the scenario is clean.

| Scenario | Baseline `8e490ef` | PR #30 `5c77a23` |
|---|---|---|
| 01 all required steps skipped | T1 P1 G1 E1 E2 K1 K2 K3 K4 K5 K7 | T1 P1 E2 K5 |
| 02 some required steps skipped | T1 P1 G1 E1 E2 K3 K4 K5 | T1 P1 E2 K5 |
| 03 optional step skipped | E2 K5 | E2 K5 |
| 04 policy denial | E2 | E2 |
| 04 approval denial | E2 | E2 |
| 05 capability failure | K5 | K5 |
| 06 HTTP 500 | T1 G1 E1 E2 K1 K2 K3 K4 | C1 K5 |
| 07 no declared evidence | T1 E1 E2 K1 K2 K3 | T1 E1 E2 K1 K2 K3 |
| 08 interrupted before execution, then resume | - | - |
| 09 in-doubt mutation, then restart | T1 T2 E1 E2 K1 K2 K3 R1 S1 | E2 K5 S1 |
| 10a conflicting attempts of one step | T1 E1 E2 K1 K2 K3 C1 C3 | T1 E1 E2 K1 K2 K3 C1 C3 |
| 10b conflicting observations of one resource | T1 E1 E2 K1 K2 K3 C2 | T1 E1 E2 K1 K2 K3 C2 |
| 11a false guidance after restart | T1 P1 G1 E1 E2 K1 K2 K3 K4 K5 K7 | T1 P1 K5 |
| 11b resource substitution | P1 G1 E1 K3 K4 K5 | T1 P1 K5 |
| 12a stale `avoid` blocks a later success | T1 P1 G1 E1 E2 K1 K2 K3 K4 K5 K7 | T1 P1 K5 |
| 12c genuine success after a failure | K5 K7 K8 | K5 K7 K8 |

Read across: PR #30 closes **G1** and **K4** in every row, closes **R1** and **T2** (no replay of an in-doubt mutation), closes the HTTP-500 success chain, and removes the false "achievable" knowledge in the skip and substitution scenarios. It leaves **T1**, **P1**, **E2**, **K5**, **S1**, the unverifiable and conflict cases, and **K7/K8** untouched, and it adds **T1** to row 11b (the step is now skipped instead of substituted, and the task is still `completed`).

### 5.2 Baseline observations (durable facts, this sandbox)

| Case | What actually happened | What the system recorded |
|---|---|---|
| 1 | `a.txt`, `b.txt` absent; three goal cycles | cycle 3 task `completed` with both steps `skipped`, **0 executions**; goal `completed`; episode `completed` (`passed: []`); guidance `avoid a.txt`, `avoid b.txt`, `prefer a.txt`; beliefs "…is achievable" (0.9 and 0.675) and "…is not permitted by current policy" (0.595 ×2); strategy `defer_retry` → `succeeded` |
| 2 | `a.txt` absent, `b.txt` present | cycle 2 task `completed` (`skipped`, `succeeded`); episode `completed` (`passed: [1]`); goal lesson "achievable"; strategy `succeeded`. Baseline cannot tell an optional skip from a required one |
| 3 | optional `opt.txt` absent, required `req.txt` present | goal `completed` — correct by accident: the baseline completes whatever is "handled" |
| 4 | policy boundary denies `README.md`; approval handler denies a write | task `failed`, 0 executions, episode `denied`, no success artefact — **authorization intact**; but the step is filed under `verification.failed`, so a denial is indistinguishable from an execution error |
| 5 | `notes.txt` absent | task `failed`, episode `failed`; belief "filesystem.read/read on 'notes.txt' is not permitted by current policy" (0.595) with no denial anywhere |
| 6 | HTTP 500 with a well-formed body | step `succeeded` (`schema_keys[status, body]`), task/goal `completed`, episode `completed`, `prefer`, "achievable", strategy `succeeded` |
| 7 | read-only capability with no declared policy | `historical_default` → `non_empty` counted under `verification.passed`; `unverifiable` is unreachable in practice |
| 8 | engine closed before `run_task`; restarted | task stays `created`/pending, no episode; after restart it executes **once** (attempts 1) and completes — correct |
| 9 | real append, then `BaseException` before the result is recorded | durable task still `created`/pending, attempts 0, **no recovery row**, scheduler work row `completed`; after restart the append runs again: `log.txt` = `start\nline-1\nline-1\n`; task `completed`; episode `completed` (`passed: [0]`) |
| 10 | attempt 1 returns `{"transient": …}`, attempt 2 `{"content": …}`; or one resource read twice with different content | both attempts "succeed"; only the last observation is durable; no conflict record; knowledge promoted |
| 11 | goal B `read beta.txt` fails; goal C `read beta.txt` is re-targeted to `alpha.txt` | C completes; reflection and belief "Goal 'read beta.txt' is achievable" (`high` / 0.9); strategy `avoid_known_failures` → `succeeded`; `beta.txt` never existed. The same false guidance survives a restart and skips the next goal |
| 12 | cycle 1 fails; the file is then created; cycle 2 is skipped by the stale `avoid` | task/goal `completed`, episode `completed` (`passed: []`); guidance holds `avoid` **and** `prefer` for `notes.txt`; beliefs "achievable" and "not permitted" are both ACTIVE. With memory off the step runs and succeeds |
| 12c | failure (v1), then a genuine success (v2) | active claims for `notes.txt`: "achievable" 0.9, "…is achievable" 0.675, "failed and may need a different plan" 0.7, "…is not permitted by current policy" 0.595; strategy `direct`/`superseded` then `avoid_known_failures`/`succeeded` |

### 5.3 PR #30 observations (same scenarios)

- **Case 1.** Goal `blocked` with a `work_skipped` blocker; episode `failed` with `skipped: [0, 1]`; no `prefer` guidance, no "achievable" belief, no `succeeded` strategy row. **But** the third task row is still `completed` with both steps `skipped` (T1), and the two "not permitted by current policy" beliefs are still written (K5).
- **Case 2.** Goal `blocked`; episode `failed` (`passed: [1]`, `skipped: [0]`); task row `completed`. The legitimately succeeded step (`b.txt`) yields **no** `prefer` guidance and no belief, because the guard is episode-level: one skipped step suppresses all guidance from that episode. The contract (§3 K-a) is per step and would keep the `b.txt` claim.
- **Case 3.** Goal `blocked` with `work_skipped`: the candidate treats an **optional** skip as a blocking skip, because `PlanStep` has no `necessity`. This is a regression against a positive control.
- **Case 6.** The 500 is now a failure; no success artefacts. The failure-derived permission belief (K5) and the per-attempt observation loss (C1) remain.
- **Case 9.** `log.txt` = `start\nline-1\n` (no replay); task `failed`; a REQUIRED recovery row exists; goal `blocked` with `recovery_required`. The step is recorded as `failed` — a known outcome — although it is unknown (E2), the episode files it under `verification.failed`, the failure still yields a permission belief (K5), and the scheduler row for the crashed attempt is still `completed` (S1).
- **Cases 11, 12a.** The later goal is no longer skipped and no false "achievable" claim is written; the task row is still `completed` with the required step `skipped` (T1, P1) and the permission belief remains (K5).
- **Case 12c.** Unchanged: K5, K7, K8.

### 5.4 Suite measurements

| Tree | Collected | Passed | Skipped | Xfailed | Failed | Exit |
|---|---|---|---|---|---|---|
| `main@8e490ef` (Round 1) | 2055 | 2053 | 2 | 0 | 0 | 0 |
| this branch `198f356` + Round-2.1 test file | 2091 | 2066 | 2 | 23 | 0 | 0 |
| `arena/851b650e-arion@9589780` (Round 1) | 2577 | 2574 | 3 | 0 | 0 | 0 |
| `arena/851b650e-arion@5c77a23`, own tests | 2605 | 2602 | 3 | 0 | 0 | 0 |
| `arena/851b650e-arion@5c77a23` + both Agent 10 files | 2641 | 2614 | 3 | 19 | 5 | 1 |

All runs are local; the repository has no GitHub Actions workflow on `main`.

---

## 6. Code locations requiring correction (deliverable 6)

Baseline locations (`main@8e490ef`). "Clause" links to §4.

| Location | Current behaviour | Clause / case | Required correction (contract level) |
|---|---|---|---|
| `arion/state/models.py:79` `StepStatus` | five values | E2, T1 | add `denied, unverifiable, in_doubt, not_run` (§1.5) |
| `arion/state/models.py:96` `PlanStep` | no necessity, no grade | case 3 | add `necessity`, `evidence_grade`, `outcome_evidence` |
| `arion/state/models.py:25` `TaskStatus` | no partial | T1 | add `partial` |
| `arion/state/models.py:237` `GoalStatus` | no partial | G1 | add `partial` |
| `arion/orchestration/engine.py:3001-3008` `_run_task_owned` | "every step handled → COMPLETED" | T1 T2 P1 | derive task status from §2 |
| `arion/orchestration/engine.py:3652-3658` `_complete_task_shared` | same | T1 | same |
| `arion/orchestration/engine.py:4106-4116` `_step_deps_terminal` | SKIPPED unlocks dependents | cases 2, 3 | a skipped **required** step unlocks nothing |
| `arion/orchestration/engine.py:4269-4294` `_run_step_worker` | scheduler row `COMPLETED` unless the step is FAILED | S1 | row status from the canonical outcome; an in-doubt attempt is not completed |
| `arion/orchestration/engine.py:4378-4382` `_execute_step` | policy deny → `StepStatus.FAILED` | case 4 | → DENIED |
| `arion/orchestration/engine.py:4485-4496` `_handle_approval` | approval denied → `StepStatus.FAILED` | case 4 | → DENIED |
| `arion/orchestration/engine.py:4828-4999` `_execute_attempts` | retries when `retry_safe`; `SUCCEEDED` at 4938; only the last observation is durable | C1 C3 | retain every attempt's observation; conflicts → UNVERIFIABLE |
| `arion/orchestration/engine.py:5000-5068` `_normalize_step_verification` | read-only with no policy → `historical_default` | case 7 | no implicit evidence; the step is UNVERIFIABLE unless a policy is declared |
| `arion/orchestration/engine.py:5070-5153` `_verify` | `non_empty`, `schema_keys` (5073-5080), `write_verified` / `append_verified` (5081-5126) | cases 6, 7, 10 | evidence grades; observation contracts (status class); independent read-back for mutations |
| `arion/orchestration/engine.py:5294-5501` `_record_memory` | episode from the task row | E1 E2 | episode from canonical outcomes |
| `arion/orchestration/engine.py:5502-5553` `_derive_beliefs` | beliefs from guidance | K2 K5 K7 | §3 |
| `arion/memory/lifecycle.py:26-44` `episode_outcome_for` | outcome from task status | E1 | from §2 |
| `arion/memory/lifecycle.py:108-120` | `passed / failed / policies / unverifiable` | E2 | classify every canonical state |
| `arion/memory/guidance.py:181-265` | `completed → prefer`, `failed → avoid`, `denied → avoid` | K1 | §3, per step, with grade and provenance |
| `arion/memory/guidance.py:303-468` | substitution, action substitution, skip | K1 P1, case 11 | never re-target a named resource; a skip is not a success |
| `arion/memory/reflector.py:69-71` | "achievable", `high` | K3 | lesson from the predicate, confidence from §3 K-d |
| `arion/cognition/deriver.py:72-81` | `avoid` → "not permitted"; `prefer` → "achievable" | K2 K5 K7 | §3 K-e, K-f, K-g |
| `arion/cognition/progress.py:390-391` (rule 8) | `succeeded ∪ skipped` | G1 | A2 |
| `arion/cognition/progress.py:280` | progress counts all steps | — | required steps only |
| `arion/cognition/goals.py:1027-1060` | strategy outcome on terminal transition | K4 | from the predicate |
| `arion/cognition/store.py:221, 233` | `supersede_belief` exists; no contradiction detection | K7 K8 | detect, retain both, supersede or contest |
| `arion/cognition/strategy.py:266-293` | rule 3: any `avoid` guidance selects `avoid_known_failures` | case 12 | a stale negative claim must not outrank a fresh verified success |
| `arion/capabilities/registry.py:396` `is_mutating` | idempotency classification; unknown `risk` / `side_effects` fail open (issue-18 F11) | R1 | must be authoritative before TR7 can be trusted |
| `arion/capabilities/registry.py:405` `resolve_verification_policy` | `historical_default` authority | case 7 | declared evidence only |
| `arion/state/store.py:183` `scheduler_work`, `:2261` `list_work` | work-row status | S1 | expose the canonical outcome |
| `arion/state/recovery.py` (`RecoveryStatus` 33, `MutationRecovery` 43) | recovery records | R1 | link an IN_DOUBT step to its record; reconciliation is E4 evidence |

---

## 7. Interface conflicts with other agent branches (deliverable 7)

No branch was merged. The following are conflicts to resolve **before** any integration.

| Branch (head) | Overlap with this contract | Conflict / dependency |
|---|---|---|
| `arena/851b650e-arion` @ `5c77a23` (PR #30) | Closes G1, K4, R1, T2 and the HTTP-500 chain; adds the mutation-intent journal | (a) **`apply_guidance_to_steps` gained a `goal_description` parameter** (`memory/guidance.py:330-336`; planner call site `intelligence/planner.py:350-356`). Any caller that omits it silently loses the "explicitly requested work is never substituted" rule — the test harness had to detect the parameter. (b) `Episode.verification` gained a `skipped` list (`memory/lifecycle.py:141`) and `memory/models.py:29` exports `NON_EXECUTION_FAILURE_CATEGORIES`; every consumer of the summary must tolerate the new key. (c) The episode-level guard suppresses **all** guidance from an episode with any skipped or unverifiable step, which discards legitimate per-step knowledge (case 2, `b.txt`). (d) The `work_skipped` blocker (`cognition/progress.py:323-479`, `engine.py:2358-2391`) cannot distinguish optional from required skips → blocks optional skips (case 3). (e) Task rows still say `completed` for all-skipped tasks (T1, P1). (f) The engine now **requires** a storage backend that implements `record/list/get/settle_mutation_intent` (`state/intents.py`, `state/store.py:153-168, 1575-1669`) and fails closed otherwise — any branch supplying an alternative storage must implement the journal. (g) Carries `docs/adr/ADR-064-in-doubt-mutation-fencing.md`. |
| `arena/8f47cc1a-arion` @ `7c3bce9` (PR #25) | F05/F06/F10: git metadata containment, secure temp writes, mutation crash integrity | **PR #25's head is an ancestor of PR #30's head**, and every file PR #25 touches is also touched by PR #30. The two must not be merged independently: land #25 first and rebase #30, or land #30 alone. |
| `arena/6e25153b-arion` @ `b86f960` (Agent 12, no PR) | `tests/test_false_success_memory_reliability_e2e.py` (677 lines, 10 tests, 6 strict xfails) covers failed→skipped, denied→skipped, HTTP 500, vacuous unverified read, unsupported mutation via read, resource substitution; `arion/collaboration/` (8 modules) adds `MemoryPromotionGate`, `EvidenceLedger`, `DeterministicAdversarialCritic` | Two permanent suites for the same defects. Its tests import `arion.collaboration` and cannot run on this branch. Its promotion gate is a **new subsystem**; if it is integrated it must implement §3 rather than a parallel rule, and its evidence tiers must map onto §1.3. Consolidation rule needed: this file is the canonical clause matrix; Agent 12's file should reference the same clause ids. |
| `arena/9ec54f5d-arion` @ `8bdff5f` (Agent 11, PR #29) | `arion/resource/` governor: budgeting, adaptive routing, graceful degradation | A degraded or unavailable model call must be recorded as FAILED or UNVERIFIABLE, never SUCCEEDED; the governor must not sit in front of the authorization layer. Carries `docs/adr/ADR-064-resource-governor-budgeting.md`. |
| `arena/39a8d010-arion` @ `32c945d` (Agent 9, PR #28, design only) | self-improvement and code evolution | Any learned procedure is a knowledge claim and must pass §3; an evolved capability must declare `retry_safe` / `mutating` consistently (TR7 depends on it). Carries `docs/adr/ADR-064-safe-self-improvement-boundary.md`. |
| `arena/774aeba4-arion` @ `6e56856` (Agent 4) | long-term memory v2 design | Must preserve provenance fields, the `verification` shape, and implement contradiction detection and correction (§3 K-g, K-h). |
| `arena/b359d664-arion` @ `e7b78bb` (Agent 3) | research review with an independent reproduction of the false-success chain (`docs/research/agent3-integration-evidence/`) and a continuous-learning design | Overlapping evidence; no code. Its chain reproduction should cite this matrix so that one vocabulary is used. |
| `arena/82c68d7f-arion` @ `1bbad35` (PR #21), `arena/54b03334-arion` @ `563f7f4` (PR #27) | audit; CI lane | PR #27 cannot land `.github/workflows/ci.yml` with the current GitHub App token (no `workflows` permission) — the CI gate this contract depends on is still missing. |

**ADR numbering conflict.** Three different documents carry the number 064: `ADR-064-in-doubt-mutation-fencing.md` (PR #25 and PR #30, identical blob `70d894c`), `ADR-064-safe-self-improvement-boundary.md` (Agent 9) and `ADR-064-resource-governor-budgeting.md` (Agent 11). Under the freeze no new ADR number is assigned here; the collision must be resolved centrally before any of the three lands.

---

## 8. Integration sequence preserving security boundaries (deliverable 8)

Each step has a gate. No step may weaken an authorization boundary, and no step merges a branch during the freeze.

| # | Step | Gate |
|---|---|---|
| 0 | **Decide the contract** (§1–§3) centrally: states, grades, predicates, `necessity`. No code. | The 26 tests and the Round-1 invariant file are accepted as the acceptance suite. |
| 1 | **Land the acceptance suite and a CI lane** (this branch's test file; PR #27 once the token can create a workflow). No production change. | Suite green with 23 strict xfails; every later step is measured against it. |
| 2 | **Representational slice:** add the step states, `necessity`, `evidence_grade`; persist them; the engine writes them. Authorization untouched. | Denial controls (tests 7, 8) still pass; no xfail changes; `git diff` touches no file in `arion/orchestration/authz.py`. |
| 3 | **Completion slice:** task and goal status derived from §2; a required skip no longer completes anything; `partial`; dependency rule (§1.2.4). | Cases 1, 2, 3, 11, 12 and the Round-1 failed/denied→skipped gates. |
| 4 | **Verification slice:** evidence grades; `unverifiable` reachable; observation contracts; independent read-back for mutations in place of `write_verified` / `append_verified`; HTTP status contract. | Cases 6, 7, 10 and the Round-1 HTTP and self-report gates. |
| 5 | **In-doubt slice:** adopt PR #30's intent journal (it already prevents replay), then add IN_DOUBT classification, the scheduler-row status, and operator reconciliation as E4 evidence. | Case 9 (all three tests). |
| 6 | **Promotion slice:** guidance, reflection and belief derivation under §3; contradiction detection and correction; migration of already-stored false beliefs. | Cases 5, 11, 12 and the Round-1 "failure recorded as a policy denial" gate. |
| 7 | **Then, in order:** PR #21 audit → PR #25 → PR #30 (rebased) → Agent 4 correction layer → Agent 11 through its seams → Agent 10 capability system → Agent 9. | Each lands only after the previous step's gate is green. |

**Security invariants that hold at every step:**

1. Authorization decisions stay in `arion/orchestration/authz.py` and the durable approval queue. The contract observes decisions; it never grants a capability.
2. DENIED is never retried as an execution error, and an execution error is never recorded as DENIED.
3. An in-doubt non-idempotent mutation is never auto-repeated and never reported as completed; the journal is crash-integrity state, **not** authorization (PR #30's own docstring states this).
4. No permission belief without an authorization event.
5. No positive knowledge from skipped, denied, failed, unexecuted, unverifiable or in-doubt work.
6. The fallback shape check may not be promoted to declared evidence by any step.

---

## 9. Remaining unverified assumptions (deliverable 9)

1. **No implementation of §1–§3 exists.** The oracle in the test file encodes the contract; the contract's grades and predicates are proposals until an implementation task is assigned.
2. **Postconditions are supplied by the test.** The scenarios know which resources were requested; production has no goal-postcondition representation. How to obtain one (explicit declaration vs. goal-text analysis) is undecided. PR #30's `_goal_names_resource` is a lexical filter of the same kind as the intake filter that Round 1 showed can be bypassed by paraphrase (`relocate source.txt to target.txt`); whether it is bypassable in the same way was not tested here.
3. **Who declares `necessity` is undecided** (planner template, operator, or capability manifest).
4. **The model-planner path was not exercised.** All tests use the deterministic planner. The contract says a model summary is never evidence; that is unverified for the real model path.
5. **Concurrency.** All scenarios are single-goal. The scheduler's lease-expiry path was not exercised for in-doubt rows; S1 was verified only for a hard crash.
6. **Timeouts.** A dispatch that times out *after* the effect is IN_DOUBT by contract; no test covers it.
7. **Memory-off controls exist for cases 1, 2, 11 and 12 only**, not for every case.
8. **Migration of existing false beliefs is unspecified.** A long-lived database already holds "achievable" and "not permitted" beliefs and `succeeded` strategy rows; `repair_strategy_outcomes` (`cognition/goals.py:1070`) repairs strategy rows only.
9. **Agent 3's and Agent 12's branches were read by file list and test names only**; their behaviour was not reproduced here.
10. **PR #30's own log claim** ("2251 passed, 2 skipped, 9 xfailed", recorded in Round 1) does not match the measured 2602 / 3 / 0 at `5c77a23`; its numbers should be re-derived by whoever lands it.
11. **`PlanStep.to_dict` crashes when `verification` is `None`** (known); case 7 uses `VerificationPolicy(policy=None)` with `verification_absent`. Any representational slice must fix the serializer.
12. **E3 does not exist.** Until an independent read-back mechanism is built, every mutation is UNVERIFIABLE under §1.3, which means no mutating step can be SUCCEEDED. That is the intended reading of the contract, but it is a large behavioural change and is stated here so it is not discovered during implementation.

---

## 10. Agent 10 freeze note

**Scope held.** Agent 10 is in the "freeze further subsystem expansion" group. In this round it added no subsystem, no production code, no ADR number and no branch merge; it produced one permanent regression file and this document.

### 10.1 Interfaces Agent 10 owns or proposes

| Interface | Location | Consumers | Status |
|---|---|---|---|
| Tool-manifest schema with `observation_contract` | `docs/schemas/agent10/tool-manifest.schema.json` | capability registry, verification resolver | committed (Round 1); the natural carrier of the evidence grade and of the observation contract in §1.3 |
| Verification-policy resolution seam | `arion/capabilities/registry.py:405` `resolve_verification_policy` | `engine._normalize_step_verification` | existing; must stop returning `historical_default` as evidence |
| Idempotency classification | `arion/capabilities/registry.py:396` `is_mutating`, `ActionSpec.retry_safe` | `engine._execute_with_retries`, TR7 | existing; must fail closed on unknown `risk` / `side_effects` (issue-18 F11) |
| Sandbox testing specification | `docs/agent10-sandbox-testing-spec.md` | test authors | committed |
| Skill-acquisition benchmarks | `docs/agent10-skill-acquisition-benchmarks.md` | benchmark runs | committed |
| Canonical outcome contract | this document | engine, memory, cognition, every capability | **proposed** |

### 10.2 Overlap with other agents

| Area | Agent 10 | Other agent | Resolution proposed |
|---|---|---|---|
| False-success regression suite | `tests/test_outcome_truth_cases.py` (26 tests) | Agent 12 `tests/test_false_success_memory_reliability_e2e.py` (10 tests); Agent 3 evidence scripts | keep both; this file is the canonical clause matrix; the others cite clause ids |
| Promotion gate | §3 predicate | Agent 12 `MemoryPromotionGate`; Agent 4 LTM v2; Agent 3 continuous-learning design | one predicate (§3); components implement it |
| Evidence model | §1.3 grades E0–E4 | Agent 12 `EvidenceLedger` / `EvidenceTrustTier` | map tiers onto grades; do not introduce a second vocabulary |
| In-doubt mutations | TR7, case 9 | PR #25 / PR #30 intent journal | adopt the journal; add the IN_DOUBT state and the scheduler-row fix |
| Capability metadata | manifest schema | Agent 9 self-improvement | an evolved capability must declare `retry_safe`, `mutating`, verification policy and observation contract |

### 10.3 Assumptions Agent 10 is making

1. The twelve mandated cases are the acceptance set; additional defects found (S1, C1–C3, K7, K8) are reported as extra clauses, not as replacements.
2. A strict-xfail suite is acceptable as the permanent record of a confirmed defect when no production fix is assigned.
3. The contract may be evaluated by an external checker (the test oracle) before the engine implements it; the checker reads durable state only.
4. "Optional" exists as a concept even though no plan can declare it today.
5. The remediation candidate PR #30 will be rebased on whatever lands first; its measurements here are for comparison, not endorsement.

### 10.4 Integration dependencies

**Agent 10 needs from others**

- a decision on §1–§3 (states, grades, predicates) and an owner for the implementation slices in §8;
- `necessity` on plan steps and a declared postcondition per goal before cases 3, 11 and 12 can be closed;
- an independent read-back mechanism (E3) for mutating capabilities;
- contradiction detection and a correction path in the belief store;
- a CI lane (PR #27) that can actually be created.

**Agent 10 provides to others**

- the canonical vocabulary and clause ids, so that every branch reports the same defects in the same words;
- a 26-test oracle that runs against any tree implementing the same public engine API (it already runs unchanged on `main` and on PR #30);
- the manifest `observation_contract` field and the verification-policy seam that the verification slice (step 4) would use;
- the before/after matrix in §5.1 for any remediation branch that claims to close a false-success path.

---

## Appendix A — Reproduction

```bash
# baseline behaviour (this branch; production code identical to main@8e490ef)
python -m pytest tests/test_outcome_truth_cases.py -q                 # 10 passed, 16 xfailed
python -m pytest tests/test_outcome_truth_cases.py -q --runxfail      # 10 passed, 16 failed
python -m pytest tests/test_no_false_success_invariant.py -q --runxfail

# the remediation candidate, without merging it
git fetch origin '+refs/heads/*:refs/remotes/origin/*'
mkdir -p /tmp/arion-851b && git archive origin/arena/851b650e-arion | tar -x -C /tmp/arion-851b
cp tests/test_outcome_truth_cases.py tests/test_no_false_success_invariant.py /tmp/arion-851b/tests/
cd /tmp/arion-851b
python -m pytest tests/test_outcome_truth_cases.py tests/test_no_false_success_invariant.py -q
#   5 failed: 4 XPASS(strict) + test_case03_optional_skip_does_not_block_completion
```

The clause matrix in §5.1 was produced by driving the same scenarios through `canonical_violations` on both trees and printing the clause ids per row; it is reproducible from the test file's helpers.

## Appendix B — Files

| Path | Role |
|---|---|
| `tests/test_outcome_truth_cases.py` | Round-2.1 regression matrix (new) |
| `tests/test_no_false_success_invariant.py` | Round-1 invariant gate (unchanged) |
| `docs/agent10-integration-review-2026-12-03.md` | Round-1 consolidated report (unchanged) |
| `docs/agent10-capability-system-design.md` | Agent 10 design package (unchanged) |
| `docs/schemas/agent10/` | manifest and related schemas (unchanged) |
| `docs/agent10-canonical-outcome-contract-2026-12-03.md` | this document (new) |
