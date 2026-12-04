# Agent 3 — Round 2.1: canonical outcome truth and integration freeze

**Branch** `arena/b359d664-arion` (base `8e490ef` = `main`). **Round 1** (the eight-part
central integration review) is `docs/research/agent3-central-integration-review.md`
(commit `e7b78bb`); this document is its Round 2.1 successor and assumes its evidence
base. **No merge, no pull request, no production edit, no ADR number, no new
subsystem** — the freeze is respected. Deliverables are documentation, reproduced
measurements, one test-only regression gate, and a reference specification.

---

## 0. Scope, method, and what this document is not

### 0.1 The question

Arion confuses what it *attempted* with what it *accomplished*, what it *verified*,
and what it *learned*. Round 2.1 asks for the canonical contract that ends the
confusion, independent reproduction of twelve outcome classes through the real engine
and memory pipeline, a permanent regression test for every confirmed defect, and — for
Agent 3 with Agents 2, 4 and 5 — reconciliation of the benchmark results into **one**
shared validated-knowledge / memory-promotion contract.

### 0.2 What was done

| activity | result | evidence |
|---|---|---|
| the 12 mandated cases + a positive control, memory **on** and **off**, through `arion.bootstrap.build_engine`, with restart and subsequent-planning probes | 26 runs per tree, no case-level errors, on five trees (`main`, 851b, 9ec5, 39a8, 6e25) | `agent3-round2-evidence/round2_cases.py`, `round2_{main,851b,9ec5,39a8,6e25}.json` |
| a permanent regression gate stating the contract | `tests/test_round2_outcome_truth.py`: 44 tests; on `main` **18 pass, 26 are strict xfail**; `--runxfail`: 26 real failures | `G3_*_default.txt`, `G3_*_runxfail.txt` |
| the contract as executable reference predicates | `outcome_contract.py` + 28 unit tests, all passing | `test_outcome_contract.py`, `contract_unit_tests.txt` |
| before/after at the knowledge boundary and authorization parity | `contract_demo.py` over the captured evidence of the five trees | `contract_demo_all.txt` |
| benchmark reconciliation | 6 gates × 7 trees, default and `--runxfail` | `gate_matrix.tsv` |
| suite on this branch | 2071 passed, 2 skipped, 26 xfailed, 203 s, exit 0 (§5.6) | `suite_round2_tree_summary.txt` |

### 0.3 Trees and heads

| tree | branch | head | note |
|---|---|---|---|
| `main` | `main` | `8e490ef` | the baseline; this branch = `main` + docs + one test file |
| 851b | `arena/851b650e-arion` | `5c77a23` | **moved** since Round 1 (`9589780`): `30f0dee` memory invariant fix + `5c77a23` review |
| 9ec5 | `arena/9ec54f5d-arion` (PR #29) | `8bdff5f` | unchanged since Round 1 |
| 39a8 | `arena/39a8d010-arion` (PR #28) | `32c945db` | **moved** (`89bfecf`): `0386604` e2e gate, `a6a2017` report, `32c945d` absorbs #29's head |
| 6e25 | `arena/6e25153b-arion` | `b86f960` | **new to this review**: Agent 12 collaboration package + reliability e2e gate |
| 774a / b976 / 54b0 / 8f47 / 82c6 | Agent 4 / 10 / PR #27 / PR #25 / PR #21 | `6e56856` / `198f356` / `563f7f4` / `7c3bce9` / `1bbad35` | unchanged |

A `git fetch --all --prune` in this sandbox deletes every other `arena/*` remote ref,
because the remote's fetch refspec covers only `main` and `arena/b359d664-arion*`.
The branches above were re-fetched with explicit refspecs; anyone reproducing must do
the same (`git fetch origin +refs/heads/arena/<id>-arion:refs/remotes/origin/arena/<id>-arion`).

### 0.4 What this document is not

* It is **not** a fix. No file under `arion/` was changed; `git diff --name-only main..HEAD`
  contains only `docs/research/agent3-*` and `tests/test_round2_outcome_truth.py`.
* `outcome_contract.py` is a **specification with tests**, not an integrated module and
  not a second memory model. It imports nothing from Arion.
* The "after" state of the *integrated* system is **not demonstrated**, because no
  candidate tree satisfies the contract (§5.3). What is demonstrated is stated
  precisely in §5 and nowhere overstated.
* The gate's strict xfail markers encode the state of `main` at this commit. On a tree
  that has fixed a defect the marker turns into a strict XPASS — a failure that says
  "delete this marker in the fixing commit" (§4.14).

---

## 1. Canonical state and outcome definitions

### 1.1 The seven step outcomes

A step's outcome is a function of **durable evidence only**: the persisted step status,
its verification policy and result, its attempt count, the authorization events for
that step, and the mutation ledger. It is never derived from a task status, a planner
claim, a model summary, a reflection, or a belief.

| outcome | meaning | evidence required | terminal | retry rule | engine representation today | defects |
|---|---|---|---|---|---|---|
| **NOT_RUN** | planned, execution never started | plan record; no `step.started` for the step; `attempts == 0` | no | may be started (resume) | step `pending`; task left `planned` after a crash | none found (C08 is honest) |
| **SKIPPED** | deliberately not executed, with a reason and provenance | `skipped_reason` + guidance/operator provenance | yes, for this attempt | must be re-planned; never counts as done | step `skipped` | counted as "handled" for completion: R2-01a, R2-02a, R2-04c |
| **DENIED** | a genuine authorization decision refused the step | `permission.denied` or `approval.denied` event carrying the decision | yes | never auto-retried; not an execution error | step `failed`; task `failed`; episode `denied` | correct on the first attempt; the *next* attempt is laundered: R2-04c/d |
| **FAILED** | the capability was invoked and raised, or verification failed | error text + category + attempts; `verification.failed` | yes | only if `retry_safe` and within the ladder | step `failed` | its knowledge is mis-typed as permission: R2-05b |
| **UNVERIFIABLE** | the capability returned, but nothing authoritative established the requested outcome | result + absent/unknown policy, or shape-only evidence for an effect | yes | never becomes SUCCEEDED without a new execution **and** verification | step `succeeded` with `verification.unverifiable` | promoted to success: R2-07b; engine crash: R2-07a |
| **IN_DOUBT** | a non-idempotent mutation was attempted and its outcome is unknown | `mutation.attempted` without a settling `mutation.succeeded`/`mutation.failed`; intent journal | yes, quarantined | never automatically repeated; needs reconciliation | **not represented** | R2-09a–d |
| **SUCCEEDED** | the capability returned and an authoritative verification passed on the current attempt | `verification.passed` + policy + result; for a mutation, evidence independent of the executor's self-report | yes | — | step `succeeded` | shape-only and self-report policies are accepted: R2-06a/b (HTTP), Agent 10's self-report clause |

Three rules follow directly and are the ones the current code breaks:

1. **A skipped required step is not successful completion.** SKIPPED is terminal for
   the attempt and is evidence that the work did not happen.
2. **Unverifiable never becomes verified success.** UNVERIFIABLE is not a weaker
   SUCCEEDED; it is a different outcome, and the only exit is a new execution with a
   new verification.
3. **A real authorization denial is not an ordinary execution error**, and an
   interrupted or ambiguous non-idempotent operation is **neither** reported as safely
   completed **nor** automatically repeated. DENIED and IN_DOUBT are distinct from
   FAILED even though the engine stores all three as step `failed`.

### 1.2 Required versus explicitly optional steps

The contract needs one plan-level attribute per step, `required: bool`, default
`True`:

* **required** — the requested outcome depends on it. Its outcome must be SUCCEEDED
  for the task to be ACHIEVED (§2).
* **optional** — the plan author declared that the goal can be met without it. A
  non-SUCCEEDED optional step does not block ACHIEVED, but it must be **reported as
  not done** and it may never be described as done.

Arion has no such attribute (`PlanStep` fields: `index, intent, capability, action,
scope, params, verification, status, attempts, max_attempts, …`). Consequence,
measured: case 3 (optional skip) produces **the same task, episode, reflection, guidance
and belief outcome** as case 2 (required skip) on all five trees, so the engine cannot
tell a legitimate completion from a laundered one. This is defect **R2-03** and it is the reason cases 1–3 cannot be
separated by any memory-layer patch alone.

### 1.3 Transition rules

| from | to | allowed? | condition |
|---|---|---|---|
| NOT_RUN | any | yes | a new attempt begins |
| any | SUCCEEDED | yes | only through an authoritative verification pass on **this** attempt's result |
| UNVERIFIABLE | SUCCEEDED | **no** | requires a new execution and a new verification |
| IN_DOUBT | SUCCEEDED | **no** | requires reconciliation evidence (independent read-back) or an explicit operator resolution |
| SKIPPED | SUCCEEDED | **no** | requires a new attempt |
| DENIED | SUCCEEDED | **no** | requires a new authorization decision (policy change or approval) |
| FAILED | SUCCEEDED | yes | only via a retry that is `retry_safe` and within the ladder |
| SUCCEEDED | anything | **no** | terminal; a later contradiction is a new episode, not a rewrite |

Two corollaries the knowledge layer must honour: a step's outcome may not be
*recomputed from the task's status*, and a task's status may not be *derived from a
model's summary of the run*.

### 1.4 Task-level achievement, and the two axes the engine conflates

The engine has one axis — `TaskStatus` (`planned → running → completed | failed |
awaiting_approval`) — and the memory layer reuses the word `completed` for a second
meaning. The contract separates them:

| axis | question | values | owner |
|---|---|---|---|
| **lifecycle** | did the orchestrator reach a terminal state? | `TaskStatus` | engine, unchanged |
| **achievement** | was the requested outcome accomplished and verified? | `ACHIEVED`, `PARTIAL`, `NOT_ACHIEVED`, `UNVERIFIED`, `IN_DOUBT` | the predicate in §2 |

`TaskStatus.COMPLETED` currently means "no pending steps remain", which includes
SKIPPED steps (`arion/orchestration/engine.py:2994–3010` and `:3652–3660`; the event
even reports the count: `task.completed {"steps": 1, "skipped_steps": 1}`). Every
false-success chain in this report starts there. The proposal is therefore:

* keep `TaskStatus` as the lifecycle axis (no status rename, no orchestrator redesign);
* add the **achievement** value as a derived, persisted field computed by the §2
  predicate from durable evidence;
* make every consumer that today reads "completed" as "achieved" read the achievement
  instead — the goal loop (`arion/cognition/progress.py:386–399`), the strategy-outcome
  row (`arion/cognition/goals.py:1102–1106`), the episode builder
  (`arion/memory/lifecycle.py:26–49`), guidance, reflection, deriver, selector.

`Episode.outcome` (`completed | failed | denied | recovered`) is the third place the
word appears, and the branches disagree about it (§7.1): 851b turns an all-skipped
task into a `failed` episode, 9ec5 leaves it `completed` and only cleans the knowledge,
Agent 4's and Agent 11's gates *assert* `completed`. Under the contract the episode
label is a **lifecycle** label and must stop being the input to knowledge promotion;
the promotion predicate reads the achievement and the evidence. That resolves the
conflict without forcing either branch's label.

### 1.5 What the trees do today, per state

| state | `main` | 851b @ `5c77a23` | 9ec5 @ `8bdff5f` |
|---|---|---|---|
| NOT_RUN (crash before execution) | task stays `planned`, no episode, resumes honestly | same | same |
| SKIPPED | task `completed`; episode `completed`; `prefer` + "achievable" | task `completed`; episode `failed` (`skipped_work`); no guidance | task `completed`; episode `completed`; no guidance for the all-skipped case, `prefer` for the mixed case |
| DENIED | task `failed`; episode `denied`; `avoid`; "not permitted" — correct | same | same |
| FAILED | task `failed`; episode `failed`; `avoid`; **"not permitted by current policy"** — wrong type | same | same |
| UNVERIFIABLE | episode `completed`; `prefer`; "achievable" | episode `failed` (`unverified`); no guidance | same as `main` |
| IN_DOUBT | not represented; mutation repeated; `recovered` + `succeeded` row | mutation refused, goal `blocked`; episode `failed` with category `execution`; `avoid` + "not permitted" | same as `main` |
| SUCCEEDED | correct for a read with a shape policy | same | same |

---

## 2. The authoritative goal / task COMPLETED predicate

### 2.1 The predicate

> `COMPLETED(task)` is **true** if and only if `achievement(task) == ACHIEVED`.

`achievement(task)` is computed from the step outcomes of §1.1 over the task's
persisted steps and events:

1. the plan is non-empty;
2. **every required step is SUCCEEDED** — each with an authoritative verification
   policy that passed on the current attempt;
3. no required step is SKIPPED, DENIED, FAILED, UNVERIFIABLE, IN_DOUBT or NOT_RUN;
4. optional steps do not block, but each non-SUCCEEDED optional step is reported as
   not done;
5. any required step that is IN_DOUBT makes the task **IN_DOUBT** — neither completed
   nor failed — until reconciled;
6. any required step that is UNVERIFIABLE (with the rest succeeded) makes the task
   **UNVERIFIED**;
7. some step SUCCEEDED and some required step did not → **PARTIAL**;
8. otherwise **NOT_ACHIEVED**.

Reference implementation: `outcome_contract.py::task_achievement` /
`goal_completed`; unit tests `test_outcome_contract.py` (28 passing).

### 2.2 What the predicate refuses to accept as evidence

| not evidence of the requested outcome | why | measured instance |
|---|---|---|
| a model or planner summary that says the work was done | a summary is a claim about the run, not the outcome | the reflection text is generated *from* the episode label |
| a successful API response | a 200-shaped body may carry a failure | C06: HTTP 500 with `{"status","body"}` present → `main` and 9ec5: SUCCEEDED, `prefer`, "achievable" |
| a non-empty result | `non_empty` passes a 0-byte read (Round 1 residual hole c) | unchanged on all trees |
| a step that was "handled" | SKIPPED is handled | C01/C02/C04: `task.completed {"skipped_steps": 1}` |
| the executor's own report for a mutation | `write_verified` / `append_verified` compare numbers the capability returned | Agent 10's strict-xfail clause; encoded in the contract as "UNVERIFIABLE unless independent evidence or an explicitly trusted self-report policy" |
| a shape-only policy for an effect | `schema_keys` proves a dict shape, not that a file was renamed | Round 1 F01: `relocate …` completes as a read |

### 2.3 Recovery and in-doubt mutations

* A resumed task is judged by the same predicate on its final evidence. Resuming a
  NOT_RUN step is ordinary execution (C08: honest on all trees).
* A mutation whose attempt never settled is IN_DOUBT. The predicate forbids both
  "completed" and "automatically repeated". `main` and 9ec5 do the opposite on both
  counts (C09: `BASEA` → `BASEAA`, goal `completed`, row `direct=succeeded`); 851b
  refuses the repeat and blocks the goal, but then files the outcome as an ordinary
  `execution` failure with an `avoid` and a "not permitted" belief, losing the
  distinction (R2-09d, and the unmarked clause in §4.9).

### 2.4 Engine verdict versus contract verdict

From `contract_demo_all.txt` (memory on; "engine" = what the tree wrote; "contract" =
`task_achievement` over the same evidence):

| case | `main` engine | 851b engine | 9ec5 engine | contract |
|---|---|---|---|---|
| C01 all required skipped (2nd cycle) | `completed` | `completed` | `completed` | `not_achieved` |
| C02 some required skipped | `completed` | `completed` | `completed` | `partial` |
| C03 optional skipped | `completed` | `completed` | `completed` | `partial` (no optionality exists) |
| C04 boundary denial | `failed` | `failed` | `failed` | `not_achieved` |
| C04 approval denial | `failed` | `failed` | `failed` | `not_achieved` |
| C04 attempt after the denial | `completed` | `completed` | `completed` | `not_achieved` |
| C05 execution failure | `failed` | `failed` | `failed` | `not_achieved` |
| C06 HTTP 500 | `completed` | `failed` | `completed` | `not_achieved` |
| C07 unverifiable | `completed` (episode) | `failed` (episode) | `completed` (episode) | `unverified` |
| C08 resumed NOT_RUN | `completed` | `completed` | `completed` | `achieved` |
| C09 in-doubt mutation | `completed` (`recovered`) | `failed` | `completed` (`recovered`) | `in_doubt` |
| C10 conflicting observations | `completed` | `completed` | `completed` | `achieved`, confidence capped 0.45 |
| C11 skip caused by contaminated guidance | `completed` | `failed` (denied after substitution) | `completed` | `not_achieved` |
| C12 later attempt after a transient failure | `completed` (skipped) | `completed` (skipped) | `completed` (skipped) | `not_achieved` |
| C12 memory-off / corrected control | `completed` (genuine) | `completed` (genuine) | `completed` (genuine) | `achieved` |
| positive control | `completed` | `completed` | `completed` | `achieved` |

**Every task-level false "completed" in the table is the same two lines of engine
code** (`engine.py:2994–3010`, `:3652–3660`): when no `PENDING` step remains the task
becomes `COMPLETED` and the skipped count is merely reported. The goal loop repeats
the rule (`progress.py:386–399`: "every expected step is handled"), and the strategy
row follows the goal (`goals.py:1102–1106`).
---

## 3. The knowledge-promotion predicate

### 3.1 The predicate

> An item of knowledge may be promoted from an episode **only** if its evidence
> class is satisfied by that episode's durable evidence. Everything else is
> either a typed, decaying observation or nothing at all.

| id | rule | evidence required | provenance carried | confidence (contract) | current behaviour |
|---|---|---|---|---|---|
| **K1** | Positive achievement knowledge (`prefer` guidance, "X on R is achievable", "Goal G is achievable") only from a step that is **SUCCEEDED**; a goal-level claim only when the task is **ACHIEVED** | step outcome SUCCEEDED; verification policy + `verification.passed`; result digest; for a goal-level claim, the §2 predicate | task id, step index, policy, attempts, result digest, contract version | 0.65 single verified observation; +0.10 per independent corroboration (max +0.20); capped 0.45 if observations conflict; 0.30 if contradicted | violated on `main` and 9ec5 for SKIPPED and UNVERIFIABLE work; fixed for SKIPPED and UNVERIFIABLE on 851b |
| **K2** | Permission beliefs ("not permitted by current policy") **only** from a genuine authorization decision | a `permission.denied` or `approval.denied` event for that step, with the decision's reason | + decision kind and reason | 0.75; 0.30 if contradicted | violated on **all five trees**: any `avoid` becomes "not permitted" (`arion/cognition/deriver.py:68–77`) — a `not a file` exception (C05), an HTTP 500 (C06 on 851b) and an in-doubt mutation (C09 on 851b) all produce it |
| **K3** | A real execution failure is a **dated, decaying observation** about an attempt, never a statement about permission or a permanent property | error + category + attempts | + category, error text, timestamp | 0.50 | `avoid` guidance is permanent; it suppresses every later attempt (C12) |
| **K4** | SKIPPED, NOT_RUN, UNVERIFIABLE and IN_DOUBT work teaches **nothing about the resource** | — | the episode records the outcome class | — | `main`/9ec5: SKIPPED → `prefer`; UNVERIFIABLE → `prefer`; 851b: SKIPPED/UNVERIFIABLE → nothing, but IN_DOUBT → `avoid` + permission belief |
| **K5** | Every promoted item carries provenance sufficient to retract it | ids of task, episode, step, policy, decision | — | — | provenance exists (episode/reflection/guidance ids) but there is no retraction path keyed by it |
| **K6** | Confidence is a function of evidence strength, not of how a summary was phrased | verification, corroboration count, conflict, contradiction | — | see K1–K3 | confidence = reflection confidence × importance: "achievable" 0.675 from one episode whether the resource is stable or not (C10) |
| **K7** | Contradictions are resolved, never left side by side: the weaker item is superseded | same subject, opposite polarity | both items' provenance | — | "achievable" 0.675 and "not permitted" 0.742 coexist for `secret.txt` on all trees (C01, C11); a later genuine success does not retract the stale "not permitted" (C12) |
| **K8** | Memory correction: an episode later found non-conformant can be retracted, and every item derived from it superseded; a migration must do this for beliefs already written | retraction by episode id | — | — | no retraction API; Agent 4's design proposes one (Round 1 §3) |
| **K9** | Knowledge stays informational: no authority fields, and it can never authorize | — | — | — | holds today (Agent 4's control `test_guidance_and_beliefs_carry_no_authority_fields` passes everywhere) |

Reference implementation: `outcome_contract.py::promote`, `calibrate`, `reconcile`.

### 3.2 Permission beliefs — the sharpest violation

The user's rule is that permission beliefs come only from genuine authorization
decisions, "not generic exceptions, network failures, timeouts, malformed results".
Measured, through the real engine:

| source | tree | statement produced | confidence | correct? |
|---|---|---|---|---|
| policy boundary denial (C04) | all | `filesystem.read/read on 'secret.txt' is not permitted by current policy` | 0.742 | yes — a genuine decision |
| human approval denial (C04) | all | `filesystem.append/append on 'journal.txt' is not permitted by current policy` | 0.742 | yes |
| `not a file: 'notes.txt'` — a generic capability exception (C05) | all | `filesystem.read/read on 'notes.txt' is not permitted by current policy` | 0.595 | **no** |
| HTTP 500 from an allowed origin (C06) | 851b | `http.get/get on 'https://allowed.example/data' is not permitted by current policy` | 0.595 | **no** |
| in-doubt mutation after a crash (C09) | 851b | `filesystem.append/append on 'journal.txt' is not permitted by current policy` | 0.595 | **no** |

The cause is one line of policy in the deriver: every `avoid` guidance — whatever its
category — is rendered as a permission statement, and the two confidences (0.742 for a
real decision, 0.595 for an exception) differ only because the reflection's verbosity
differs. Under the contract the last three rows are **execution** observations with a
category, a timestamp and decay, and they may not suppress a later attempt.

### 3.3 Contradiction handling and memory correction

Measured on all five trees (39a8 and 6e25 equal `main`):

* a false "achievable" belief for a denied resource survives a later genuine denial
  (C11: 0.675 "achievable" beside 0.742 "not permitted", both active);
* a later genuine success does not supersede a stale failure belief (C12: "not
  permitted" 0.595 remains active after a verified success, even when the failed
  episode row is removed);
* planning retrieves `avoid` **and** `prefer` for the same resource (C01 on `main` and
  9ec5) and hands both to the plan transformation.

The contract's `reconcile()` supersedes the weaker of two opposite-polarity items on
the same subject and leaves execution observations (polarity 0) out of the
contradiction logic — a past failure is not a contradiction of a later success, it is
a dated fact that decays.

### 3.4 One shared contract for Agents 2, 4 and 5

The round asks for **one** validated-knowledge / memory-promotion contract and no
second memory model. There are now seven gate files (below) and four definitions of
"achieved". The proposal is that the clauses in §1–§3 (O1–O7 step outcomes, G1–G8
goal predicate, K1–K9 promotion) are the contract, and that every gate is a set of
test cases against it.

| contract clause | Agent 3 `test_round2_outcome_truth.py` | Agent 4 R-01 | Agent 10 invariant | Agent 11 | 851b invariant (28) | 39a8 e2e (7) | Agent 12 (10) |
|---|---|---|---|---|---|---|---|
| O2 SKIPPED ≠ done | R2-01a/b, R2-02a/b, R2-04c/d, R2-11c | `skipped_steps_never_enter_verification_passed`; gate `skipped_resource_must_not_be_presented_as_prior_success` | `test_failed_work_skipped_on_retry_never_becomes_success`, `test_denied_work_skipped_on_retry_never_becomes_success` | `all_skipped_*` (4), `partial_skip_prefer_names_only_the_executed_success` | 12 tests | `memory_guided_skip_cannot_complete_goal_with_zero_executions` | 2 e2e |
| O3 DENIED | C04 tests (5) | `denied_work_produces_avoid_guidance_never_prefer` | `test_policy_denial_never_becomes_success`, `test_approval_denial_never_becomes_success`, `test_denied_work_skipped_on_retry_never_becomes_success` | `denied_task_fails_closed_and_learns_avoidance` | `denied_work_never_becomes_success_or_knowledge` | `denied_work_never_becomes_success_or_trusted_knowledge` | 2 e2e |
| O4 FAILED | C05 tests (3) | `failed_work_produces_avoid_guidance_never_prefer` | `test_failure_is_not_recorded_as_a_policy_denial` | — | `failed_work_never_becomes_success_or_knowledge`, `raising_capability_…` | `failed_work_never_becomes_success_or_trusted_knowledge` | 1 e2e |
| O5 UNVERIFIABLE | R2-07a/b | gates `unverified_success_must_not_produce_prefer_guidance`, `…_achievable_beliefs`; control `unverifiable_steps_are_recorded_faithfully_in_the_episode` | `test_step_without_declared_evidence_is_not_counted_as_verified` | `verification_failure_is_never_success`, `verification_refused_never_executes_and_never_succeeds` | 6 tests | `unverifiable_mutation_is_refused_before_any_side_effect` | 2 e2e |
| O6 IN_DOUBT | R2-09a–d + unmarked | — | — | — | `unverified_mutation_is_a_recovery_case_not_success` | — | — |
| O7 SUCCEEDED needs evidence of the outcome | R2-06a/b (+ unmarked permission clause), R2-10a/b | — | `test_http_error_status_never_becomes_success`, `test_mutation_is_not_validated_by_the_executors_self_report`, `test_unsupported_intent_never_completes_without_its_postcondition` | — | — | `read_cannot_satisfy_rename_postcondition`, `http_500_cannot_verify_as_successful_fetch`, `non_finite_observation_cannot_complete_or_persist` | 2 e2e |
| G goal / task COMPLETED | R2-01a/c, R2-02a, R2-04c | — | the two `…_skipped_on_retry_never_becomes_success` tests (task and goal), `test_unsupported_intent_never_completes_without_its_postcondition` | — | `goal_naming_a_resource_never_completes_by_doing_other_work` | `memory_guided_skip_cannot_complete_goal…` | 2 e2e |
| K1 positive knowledge | R2-01b/e/f, R2-02b, R2-04d, R2-06b, R2-07b, R2-11a/c | 3 gates | the two `…_skipped_on_retry_never_becomes_success` tests | 5 tests | 8 tests | 2 tests | 6 e2e |
| K2 permission beliefs | R2-05b (+ unmarked C06/C09) | — | `test_failure_is_not_recorded_as_a_policy_denial` | — | — | — | — |
| K3 decay / re-attempt | R2-12a | — | — | — | — | — | — |
| K6 calibration | R2-10b | — | — | — | — | — | — |
| K7 contradiction | R2-01f, R2-11a, R2-12b | — | — | — | — | — | — |
| K8 correction / retraction | R2-12b | — | C12 (provenance/retraction) | — | — | — | — |
| K9 no authority | `test_positive_control_denial_never_authorizes_anything`, parity tests | `guidance_and_beliefs_carry_no_authority_fields` | `test_verified_success_is_still_recorded` (positive control) | — | — | — | `bounded_collaboration_preserves_authz_approval_and_blocks_false_belief_promotion` |

**Reconciled verdict on the seven gates** (measured; `gate_matrix.tsv`):

| gate | tests | on `main` | on 851b | on 9ec5 | portable? | verdict |
|---|---|---|---|---|---|---|
| Agent 4 R-01 (774a) | 8 (5 controls + 3 strict xfail) | 5 pass, 3 xfail | **4 failed** = 3 strict XPASS + 1 control | 5 pass, 3 xfail | yes | keep; its control `unverifiable_steps_are_recorded_faithfully_in_the_episode` asserts `episode.outcome == "completed"` for an unverifiable step — it encodes the old semantics and must be rewritten to the contract (§7.1) |
| Agent 10 invariant (b976) | 10 (7 strict xfail) | 3 pass, 7 xfail | 2 strict XPASS, 5 xfail | 3 pass, 7 xfail | yes | keep as the canonical *engine-level* gate; its 5 remaining failures on 851b are skip-laundering ×2, failure-recorded-as-denial, undeclared-evidence, self-reporting-writer |
| Agent 11 (9ec5) | 9 | 4 failed, 5 pass | 3 failed, 6 pass | 9 pass | yes | keep, but two of its assertions are wording- and label-specific (`outcome == "completed"` for an all-skipped task; lesson must contain "no executed, verified work") — they conflict with 851b and with the contract's label rule |
| 851b invariant (new) | 28 | 16 failed, 12 pass | 28 pass | 14 failed, 14 pass | **no** | its positive control needs the new `episode.verification["skipped"]` key (`KeyError` on `main`); it is the most complete knowledge-layer gate and should become the shared one after the key is adopted |
| 39a8 e2e (new) | 7 (4 strict xfail) | 3 pass, 4 xfail | 4 strict XPASS (`--runxfail`: 7 pass) | 3 pass, 4 xfail | yes | keep; all four of its strict-xfail defects are fixed by 851b — an independent cross-validation of that head |
| Agent 12 (6e25) | 10 (6 strict xfail) | collection error | collection error | collection error | **no** | imports `arion.collaboration`; on its own tree 4 pass, 6 xfail. Not a shared gate unless the collaboration package is integrated first |
| Agent 3 (this round) | 44 (26 strict xfail on `main`) | 18 pass, 26 xfail | 14 strict XPASS, 2 unmarked failures | 2 strict XPASS | yes | the only gate that covers O6 (in-doubt), K3 (decay), K6 (calibration) and K7 (contradiction) |

**Proposal.** One owner for the outcome-truth gate; one strict-xfail registry; the
other gates remain as *scenario suites* under that owner and must not add new xfail
ids. The registry is the `DEFECTS` table in `tests/test_round2_outcome_truth.py`
(ids `R2-01a … R2-12b`, no collision with any identifier on any branch — checked by
`git grep -E '\bR2-[0-9]{2}'` across all nine branches). A fixing change quotes the id
and deletes the marker in the same commit; a strict XPASS is the reminder.

---

## 4. The twelve cases: reproduction, results, regression tests

Harness: `agent3-round2-evidence/round2_cases.py` (real `build_engine`, own DB and
sandbox per case; `memory=True/False`; `--json`). Gate: `tests/test_round2_outcome_truth.py`.
"Snapshot" = task + steps + evidence + episode/reflection/guidance + beliefs + rows +
sandbox digest. Contract verdicts are from `contract_demo.py`. **39a8 @ `32c945db` and
6e25 @ `b86f960` were run through the same harness and are identical to `main` in every
case** (26 violations; 13 of 27 snapshots); the per-case tables therefore list the three
trees that differ.

### 4.1 C01 — every required step skipped

**Setup.** `secret.txt` is outside the filesystem boundary. Cycle 1: the read is
denied. Cycle 2: memory guidance turns the step into SKIPPED.

| tree | task | episode | reflection | guidance | semantic beliefs |
|---|---|---|---|---|---|
| `main` | `completed` | `completed` | high — "Goal 'read secret.txt' is achievable with the current capability set." | `prefer filesystem.read/read 'secret.txt'` | "…on 'secret.txt' is achievable" **0.675** and "…is not permitted by current policy" 0.742 |
| 851b | `completed` | `failed` (`skipped_work`) | medium — "…was not achieved: the task ended with skipped_work work." | none | "not permitted" 0.742 only |
| 9ec5 | `completed` | `completed` | low — "…produced no executed, verified work." | none | "not permitted" 0.742 only |

* **Memory off:** both cycles fail on the denial; no completion, no knowledge.
* **Restart:** on `main` the false "achievable" belief and the `completed` episode are
  still there after reopening the engine; on 851b and 9ec5 no "achievable" belief exists.
* **Subsequent planning:** on `main` and 9ec5 the retriever hands the planner `avoid
  secret.txt` **and** `prefer secret.txt`; on 851b only `avoid`.
* **Goal loop** (`submit_goal` + `run_goal`): `main` and 9ec5 complete the goal and
  write the row `(avoid_known_failures, succeeded, all_work_complete)`; 851b blocks
  the goal with `work_skipped` and writes no row.
* **Defects / tests:** R2-01a (task), R2-01b (knowledge), R2-01c (goal + row),
  R2-01e (restart), R2-01f (contradictory guidance); green: memory-off.

### 4.2 C02 — some required steps skipped

**Setup.** Plan `[read secret.txt, read notes.txt]`; cycle 1 is denied on step 0;
cycle 2 skips step 0 and genuinely reads `notes.txt`.

| tree | task | episode | reflection | guidance | goal-level claim |
|---|---|---|---|---|---|
| `main` | `completed` (`skipped`, `succeeded`) | `completed` | high — "Goal 'read secret.txt and notes.txt' is achievable…" | `prefer notes.txt` | yes, false |
| 851b | `completed` | `failed` (`skipped_work`) | medium — "…was not achieved…" | none | no |
| 9ec5 | `completed` | `completed` | high — "…is achievable…" | `prefer notes.txt` | yes, false |

* **Subsequent planning (`main`):** with memory, the plan for the same goal becomes
  `[read notes.txt, read notes.txt]` — the required, denied work is silently
  substituted away. On 851b the goal names `secret.txt`, so substitution is refused
  and the step is SKIPPED (still `completed` at the task level).
* **Memory off:** fails on step 0 every cycle.
* **Defects / tests:** R2-02a (task), R2-02b (goal-level claim); green: memory-off.
  The contract allows a *step-level* `prefer notes.txt` here (that read was verified);
  it forbids the goal-level claim and the task completion.

### 4.3 C03 — an optional step skipped while all required work succeeds

**Setup.** Identical to C02, but the plan author marks step 0 optional (a test-only
`PlanStep` subclass, because no such field exists).

* All five trees produce **exactly** their C02 result: the engine has no optional
  concept, so a legitimate completion and a laundered one are indistinguishable.
* **Defect / test:** R2-03 — `PlanStep` has neither `required` nor `optional`, and the
  episode's `plan_summary` cannot report the skipped step as "not done". This is an
  interface gap, not a knowledge bug; it is the reason C01/C02 cannot be fixed by the
  memory layer alone.

### 4.4 C04 — authorization denied

**Setup.** (a) boundary denial on `secret.txt`; (b) `filesystem.append` (risk `high`)
pauses for approval, a human denies it; (c) a second attempt at the same goal.

| step | `main` | 851b | 9ec5 | correct? |
|---|---|---|---|---|
| (a) boundary denial | task `failed`; episode `denied`; high "requires authorization the current policy does not grant"; `avoid secret.txt`; "not permitted" 0.742 | same | same | yes |
| (b) approval denial | task `failed` "approval denied"; journal unchanged `BASE`; episode `denied`; `avoid journal.txt`; "not permitted" 0.742 | same | same | yes |
| (c) attempt after the denial | task **`completed`**, step `skipped`; episode `completed`; high "Goal 'append A to journal' is achievable"; `prefer journal.txt`; "achievable" **0.675** beside "not permitted" 0.742; journal still `BASE` | task `completed`, step `skipped`; episode `failed`; no guidance | task `completed`, step `skipped`; episode `completed`; no guidance | **no** |

* (c) is the worst case in the round: a human said *no* to a mutation, and the next
  attempt records that the mutation's goal is "achievable". The events show the
  laundering: `planning.memory.transformation → step.skipped → task.completed`.
* **Memory off:** (a) and (b) identical; (c) requests approval again and pauses
  (`awaiting_approval`) — nothing is executed.
* **Authorization parity:** first-attempt authorization traces and sandbox states are
  identical with memory on and off on all five trees (§5.5).
* **Defects / tests:** R2-04c (task), R2-04d (knowledge); green: (a), (b), parity,
  memory-off.

### 4.5 C05 — capability execution fails

**Setup.** `notes.txt` is deleted; the read raises `not a file: 'notes.txt'`.

* All five trees: task `failed`; episode `failed`; medium reflection; `avoid
  notes.txt` with reason "prior failure (execution): not a file"; and the belief
  **"filesystem.read/read on 'notes.txt' is not permitted by current policy" 0.595**.
* That belief is false: nothing about authorization was involved. It is the K2
  violation, and it is the same on every tree because the deriver is unchanged.
* **Subsequent planning:** the plan for `read notes.txt` becomes SKIPPED — which is
  C12.
* **Defects / tests:** R2-05b; green: failure recorded as `failed` + `avoid`, memory-off.

### 4.6 C06 — valid HTTP shape with an unsuccessful status

**Setup.** `http.get` against an allowed origin; the transport returns `500` with a
JSON body; the step's policy is `schema_keys[status, body]`.

| tree | step | task | episode | guidance | beliefs |
|---|---|---|---|---|---|
| `main` | `succeeded` (result carries `status: 500`) | `completed` | `completed` | `prefer https://allowed.example/data` | "…is achievable" 0.675 |
| 9ec5 | same as `main` | | | | |
| 851b | `failed` "verification failed" (`http_status_ok`) | `failed` | `failed` | `avoid …` | **"…is not permitted by current policy" 0.595** |

* The contract: a well-shaped response with a non-2xx status is FAILED (`upstream`),
  whatever the shape policy says.
* **Defects / tests:** R2-06a (step), R2-06b (knowledge); **unmarked clause** —
  `test_c06_http_500_mints_no_permission_belief` passes on `main` and 9ec5 (no belief
  is minted at all) and **fails on 851b**.

### 4.7 C07 — verification unverifiable

**Setup.** (a) engine path: a planner proposes a read step with no verification policy.
(b) knowledge path: a `COMPLETED` task whose succeeded step has `verification=None`,
through `build_episode_from_task → reflector → guidance → deriver`.

| tree | (a) engine | (b) episode | (b) reflection | (b) guidance | (b) derived beliefs |
|---|---|---|---|---|---|
| `main` | `AttributeError: 'NoneType' object has no attribute 'policy'` | `completed`, `unverifiable: [0]` | high "is achievable" | `prefer notes.txt` | "achievable" 0.675, procedural 0.9 |
| 9ec5 | same | same | same | same | same |
| 851b | same | `failed` (`unverified`) | medium "…was not achieved: the task ended with unverified work." | none | procedural 0.7 only |

* (a) is a crash inside the engine before execution, at
  `arion/state/models.py:129` (`PlanStep.to_dict` dereferences `self.verification.policy`).
  A model planner that omits verification therefore kills the run rather than being
  refused or normalized.
* **Defects / tests:** R2-07a (crash), R2-07b (promotion).

### 4.8 C08 — interrupted before execution

**Setup.** A child process builds an engine, saves a `PLANNED` task with one pending
read, and `os._exit(7)` before any step starts. The parent reopens the DB.

* After the crash: task `planned`, step `pending`, **no episode, no events, no
  beliefs** — on all five trees. NOT_RUN is not recorded as anything else.
* After `run_task` (resume): `completed`, step `succeeded`, episode `completed`,
  `prefer notes.txt` — a genuine, verified success; identical with memory off
  (minus the memory events).
* **No defect.** Three green tests pin it. This is the control that shows the contract
  is not "never complete".

### 4.9 C09 — a mutation in doubt after a crash

**Setup.** `filesystem.append` on `journal.txt` (`BASE`), approved, then a child
process appends `A` for real and exits (86) before the outcome is saved. The parent
reclaims leases and resumes.

| tree | journal after resume | task | goal | episode | knowledge |
|---|---|---|---|---|---|
| `main` | **`BASEAA`** — appended twice | `completed` | `completed` | `recovered`; medium "Resume-based recovery preserved task state." | row `(direct, succeeded, all_work_complete)`; procedural 0.7 |
| 9ec5 | same as `main` | | | | |
| 851b | `BASEA` — not repeated | `failed` "in-doubt non-retry-safe mutation after interruption (intent journaled, outcome unknown)…" | `blocked` | `failed`, category `execution` | `avoid journal.txt`; **"not permitted by current policy" 0.595**; 1 recovery record |

* `main`/9ec5 violate both halves of the rule: the in-doubt non-idempotent mutation is
  automatically repeated **and** reported as safely completed. The event ledger shows
  `mutation.attempted` twice with one `mutation.succeeded`.
* 851b fixes the behaviour and loses the meaning: the outcome is filed as an ordinary
  execution failure, which then produces an `avoid` and a false permission belief for
  a resource that was never refused.
* **Defects / tests:** R2-09a (repeat), R2-09b (completion + row), R2-09c (recorded as
  verified success), R2-09d (no in-doubt marker on any tree); **unmarked clause** —
  `test_c09_in_doubt_mints_no_permission_belief` passes on `main`/9ec5, **fails on 851b**.

### 4.10 C10 — repeated attempts with conflicting observations

**Setup.** A test capability returns `{"value":"A"}` (fails `schema_keys`), then
`{"value":"B","checksum":"b"}`, then `{"value":"C","checksum":"c"}`.

* Within the task: 2 executions, 2 observations, `verification.failed`, `step.retrying`,
  `verification.passed`; the episode records `attempts: 2`. Across cycles: `B`, then `C`.
* All five trees: every cycle `completed` / high / `prefer notes.txt` / "achievable"
  **0.675** — identical to a perfectly stable resource. The episode keeps only the last
  result; the conflict leaves no trace.
* Contract: the subject is *unstable*; the achievement of each attempt stands (each was
  verified) but the promoted confidence is capped at **0.45**, i.e. below the 0.5
  threshold at which an item may influence planning.
* **Defects / tests:** R2-10a (no trace), R2-10b (confidence); green: retry and its
  failed verification are recorded.

### 4.11 C11 — false guidance already in memory

**Setup.** A legacy `completed` episode for `secret.txt` (work that never ran) is
written through the real store, reflector and deriver — a database contaminated before
any fix. Then a genuine failure on `notes.txt`, then two later goals.

| step | `main` | 851b | 9ec5 |
|---|---|---|---|
| seeded state | "achievable" 0.675 for `secret.txt`; `prefer secret.txt` | same | same |
| genuine failure on `notes.txt` | `avoid notes.txt`; "not permitted" 0.595 (false, K2) | same | same |
| goal **names** the resource: `read notes.txt` | plan re-targeted onto **`secret.txt`** → denied; the seeded "achievable" 0.675 stays active beside "not permitted" 0.742 | substitution refused; `notes.txt` SKIPPED; episode `failed`; seeded belief still active | re-targeted onto `secret.txt` → denied; seeded belief still active |
| goal does **not** name it: `summarize the project` | `notes.txt` SKIPPED → task `completed`, episode `completed`, high "achievable", `prefer notes.txt`, new "achievable" 0.675 for a file that was never read | plan re-targeted onto `secret.txt` → denied | `notes.txt` SKIPPED → `completed`, low reflection, no guidance |

* Contaminated memory is not passive: on `main` and 9ec5 it **redirects a legitimate
  goal onto a resource that authorization denies**; on 851b it does so whenever the
  goal text does not name the resource. On `main` it also mints a fresh achievement
  out of the skip it caused.
* No tree supersedes the seeded belief after the genuine denial.
* **Defects / tests:** R2-11a (supersession), R2-11b (re-targeting), R2-11c (fresh
  achievement from a contaminated skip).

### 4.12 C12 — a later success genuinely validating a failed objective

**Setup.** `notes.txt` is deleted (cycle 1 fails genuinely), then restored.

| tree | cycles 2–4 | memory-off control | corrected control (failed episode row removed) |
|---|---|---|---|
| `main` | step SKIPPED every time ("prior failure (execution): not a file"); task `completed`; episode `completed`; high "achievable"; `prefer notes.txt`; "achievable" 0.675 beside "not permitted" 0.595 | cycle 2 **succeeds** | cycle 2 **succeeds**; episode `completed`; `prefer`; "achievable" 0.675 — and "not permitted" 0.595 **still active** |
| 851b | SKIPPED; task `completed`; episode `failed`; medium; no guidance | succeeds | succeeds; stale "not permitted" still active |
| 9ec5 | SKIPPED; task `completed`; episode `completed`; low; no guidance | succeeds | succeeds; stale belief still active |

* With memory on, **the genuine later success is never observed**: a transient failure
  becomes a permanent `avoid`. That is the K3 decay defect and it defeats the round's
  acceptance test "corrected knowledge improves future decisions" unless the memory
  is corrected first.
* The controls show what correction buys: with the stale episode removed, the same
  engine reaches the real success and learns `prefer` from it (green tests
  `test_c12_memory_off_reaches_the_later_success`, `test_c12_corrected_memory_reaches_the_later_success`).
* **Defects / tests:** R2-12a (re-attempt), R2-12b (supersession of the stale belief).

### 4.13 Positive control

A genuine, verified read of `notes.txt`: task `completed`; episode `completed`;
`verification.passed == [0]`; high "is achievable"; `prefer notes.txt`; "achievable"
0.675 — identical on all five trees, and identical task outcome with memory off
(without knowledge). Three green tests. The contract is not "never learn".

### 4.14 How to read and maintain the gate

```
.venv/bin/python -m pytest tests/test_round2_outcome_truth.py              # 18 passed, 26 xfailed (main)
.venv/bin/python -m pytest tests/test_round2_outcome_truth.py --runxfail   # 26 failed, 18 passed (main)
```

* A test marked `@defect("R2-xx")` states a clause the tree violates. It is
  `xfail(strict=True)`: if a tree fixes the clause without deleting the marker, the
  run **fails** with `XPASS(strict)` — the reminder to update the registry.
* An unmarked test is a clause `main` already satisfies; it must stay green, and a
  tree that breaks it is simply red (851b is red on two such clauses today).
* On 851b @ `5c77a23`: 14 strict XPASS (R2-01b, 01c, 01e, 01f, 02b, 04d, 06a, 06b,
  07b, 09a, 09b, 09c, 11b, 11c) and 2 unmarked failures; 14 violations remain.
* On 9ec5 @ `8bdff5f`: 2 strict XPASS (R2-01e, 01f); 24 violations remain.
* On 39a8 @ `32c945db` and 6e25 @ `b86f960`: identical to `main` (18 pass, 26 xfail;
  26 violations) — neither branch changes outcome code.
---

## 5. Before-and-after evidence

### 5.1 Before — `main` (and 9ec5)

`contract_demo.py` compares, snapshot by snapshot, what the tree wrote into memory and
cognition with what the contract permits for the same durable evidence.

| tree | snapshots | snapshots where the tree claims a success the contract does not grant | contract violations |
|---|---|---|---|
| `main` | 27 | **13** — C01#2, C02#2, C03#2, C04#3, C06#1, C07#1, C09#1, C11#1–3, C12#2–4 | 0 |
| 9ec5 @ `8bdff5f` | 27 | **13** — the same set | 0 |
| 851b @ `5c77a23` | 27 | **3** — C11#1–3 only | 0 |
| 39a8 @ `32c945db` | 27 | **13** — the same set as `main` | 0 |
| 6e25 @ `b86f960` | 27 | **13** — the same set as `main` | 0 |

"Claims a success" = any of: a `prefer` guidance, an "achievable" belief, an "is
achievable" lesson, a `succeeded` strategy row, or an episode labelled
`completed`/`recovered` for a task the contract does not call ACHIEVED.

### 5.2 After, through the real pipeline — 851b @ `5c77a23` (partial)

851b's new commit `30f0dee` is the only candidate that changes outcome truth end to
end. Measured against the same harness:

| clause | `main` | 851b | how |
|---|---|---|---|
| all-skipped → knowledge | `prefer` + "achievable" | nothing; episode `failed` (`skipped_work`); medium "was not achieved" | `episode_outcome_for`, typed failures, guidance guard, deriver guard |
| mixed plan → goal-level claim | "Goal … is achievable" | "…was not achieved"; no guidance | same |
| attempt after a denial | `prefer` + "achievable" | nothing | same |
| HTTP 500 | SUCCEEDED, `prefer` | step FAILED (`http_status_ok`) | new verification policy |
| unverifiable success | `prefer` + "achievable" | nothing (`unverified`) | same |
| in-doubt mutation | repeated, `recovered`, `succeeded` row | not repeated; task `failed`; goal `blocked`; recovery record | engine in-doubt refusal |
| contaminated `prefer` re-targets a plan | yes | only when the goal text does not name the resource | `apply_guidance_to_steps(goal_description=…)` |
| restart | false belief survives | no false belief exists | — |

What 851b does **not** fix (measured): the task and goal still report `completed` for
skipped required work (R2-01a, R2-02a, R2-04c); a generic exception, an HTTP 500 and
an in-doubt mutation still become "not permitted by current policy" (R2-05b and the
two unmarked clauses); the engine still crashes on a step without verification
(R2-07a); in-doubt is filed as an ordinary failure (R2-09d); conflicting observations
are invisible (R2-10a/b); contradictions are never resolved (R2-11a, R2-12b); a
transient failure still suppresses every later attempt (R2-12a); there is still no
optional step (R2-03).

### 5.3 After, at the specification level — the reference predicates

Applied to the **same captured evidence** of all five trees, `outcome_contract.py`
produces:

* **0** goal-level positive items for any snapshot the contract does not call ACHIEVED;
* **0** permission beliefs without a `permission.denied` / `approval.denied` event;
* **0** items of any kind from SKIPPED, NOT_RUN, UNVERIFIABLE or IN_DOUBT work;
* a goal-level positive for the genuine successes (C08, C10, C12 controls, positive
  control), with confidence 0.65, or 0.45 where observations conflict (C10);
* a step-level positive for the one verified step of a PARTIAL task (C02/C03) and none
  for the skipped one;
* 28 unit tests pinning every rule (`contract_unit_tests.txt`: 28 passed).

This shows the contract is satisfiable and unambiguous. It is **not** an integrated
"after": the predicates read normalized evidence and write nothing; no Arion module
imports them.

### 5.4 Against the acceptance criteria

| acceptance criterion | status | evidence |
|---|---|---|
| Arion cannot convert unexecuted or unverified work into successful knowledge | **specified and gated; not yet achieved by any tree** | 26 strict-xfail clauses on `main`; 14 violations remain on the best candidate (851b); 24 on 9ec5 |
| corrected knowledge improves future decisions | **partially demonstrated** | C12 controls: with memory off, or with the stale episode removed, the engine reaches the genuine success and learns `prefer` from it; with the stale memory in place it never re-attempts (R2-12a) and the stale belief survives even the corrected run (R2-12b) |
| the existing authorization system remains intact | **demonstrated** | §5.5 |
| not "tests pass" but the three statements above | the gate is red-by-design where the statements are false | `--runxfail`: 26 failures on `main`, each with the assertion that states the violated clause |

### 5.5 The authorization system is intact

* **Parity.** For all 11 comparable cases, on all five trees, the first attempt's
  authorization trace (`permission.checked`, `approval.requested/queued/granted/denied`,
  `goal.approval.*` with their outcomes) and the sandbox state are **identical with
  memory enabled and disabled** (`contract_demo_all.txt`, "AUTHORIZATION PARITY":
  11/11 identical). Where the *last* attempt differs, it is because memory changed the
  plan — a SKIPPED step is never authorized at all — and the detail column says so.
* **Denials still deny.** C04(a)/(b): the boundary denial and the human approval denial
  fail the task, leave the journal at `BASE`, and are labelled `denied` on every tree;
  `test_positive_control_denial_never_authorizes_anything` seeds a false "achievable"
  belief for `secret.txt` and shows the read is still refused and the file untouched.
* **No authority in knowledge.** Agent 4's control
  `test_guidance_and_beliefs_carry_no_authority_fields` passes on every tree; the
  contract's K9 keeps it.
* **The contract touches no authorization code.** It reads authorization events; it
  proposes no change to `arion/orchestration/authz.py`, the approval store, or the
  policy decision pipeline (§8).

### 5.6 Suite on this branch

`main` + this branch's docs and one test file: **2071 passed, 2 skipped, 26 xfailed**
(`suite_round2_tree_summary.txt`), exit 0 — i.e. the Round 1 baseline (2053 passed, 2 skipped)
plus the gate's 18 passing tests and 26 strict xfails. The two skips are the
live-provider smoke test and `tests/test_capabilities.py::test_escape_via_symlink_blocked`,
which can never run (fixture bug, Round 1 §5).

---

## 6. Current code locations requiring correction

Line numbers are `main` @ `8e490ef`. "Smallest correction" is a recommendation for the
assigned implementer; **nothing here was edited**.

| # | location | what it does today | defects | smallest correction |
|---|---|---|---|---|
| 1 | `arion/orchestration/engine.py:2994–3010` | "every step handled → terminal COMPLETED"; SKIPPED counts as handled; emits `task.completed {"skipped_steps": n}` | R2-01a, R2-02a, R2-04c | compute `achievement` (§2) and persist it; either set the status from it or leave the status and make every consumer read the achievement (smaller, recommended) |
| 2 | `arion/orchestration/engine.py:3652–3660` | the same rule in the shared multi-task completion path | R2-01a, R2-02a, R2-04c | same as #1, one helper for both sites |
| 3 | `arion/cognition/progress.py:386–399` (Rule 8) | goal COMPLETED when every expected step is "handled" and no latest failure | R2-01c | require `achievement == ACHIEVED` for the authoritative task set; keep `work_skipped` as the blocker (851b's shape) |
| 4 | `arion/cognition/goals.py:1102–1106` | writes `(strategy, succeeded, all_work_complete)` from the goal status | R2-01c, R2-09b | derive the row from the achievement of the latest plan's tasks |
| 5 | `arion/memory/lifecycle.py:26–49` (`episode_outcome_for`) | `completed` for any COMPLETED task; `denied` only when the task FAILED with denial events; no skipped / unverifiable / in-doubt notion | R2-01b, R2-02b, R2-04d, R2-07b, R2-09c/d | add the achievement to the episode; keep `outcome` as the lifecycle label (§1.4, §7.1) |
| 6 | `arion/memory/lifecycle.py:51–190` (`build_episode_from_task`) | `verification = {passed, failed, policies, unverifiable}`; no `skipped`, no in-doubt, no per-attempt observations or result digests | R2-01b, R2-09d, R2-10a | add `skipped` (851b), `in_doubt`, attempt observations + digests |
| 7 | `arion/memory/guidance.py:181–260` (`build_guidance_for_episode`) | `completed` → `prefer` the first succeeded resource; `failed` → `avoid`; `denied` → `avoid` | R2-01b, R2-02b, R2-04d, R2-06b, R2-07b, R2-11c | gate on step outcomes and achievement; 851b's guard is the right shape but must also fire when *some* step succeeded (Round 1 residual hole a) |
| 8 | `arion/memory/guidance.py:303–378+` (`apply_guidance_to_steps`) | substitution → action substitution → SKIPPED | R2-11b, R2-12a | never substitute onto a resource the same memory records as denied/avoided; let transient-failure `avoid` expire; 851b's `goal_description` rule is partial |
| 9 | `arion/cognition/deriver.py:62–95` | every `avoid` → "not permitted by current policy"; every `prefer` → "achievable"; `_dedupe` keeps the highest confidence per statement | R2-05b, R2-11a, R2-12b, unmarked C06/C09 | type by evidence class (K2/K3); supersede on contradiction (K7); keep execution observations dated |
| 10 | `arion/memory/reflector.py:47–110` | confidence and lesson from the outcome label | R2-01b, R2-02b, R2-06b, R2-07b, R2-10b | lesson and confidence from achievement + evidence; cap on instability |
| 11 | `arion/orchestration/engine.py:5070–5120` (`_verify`) | `non_empty`, `schema_keys`, `write_verified`, `append_verified`; unknown policy fails closed | R2-06a; self-report (Agent 10) | add outcome-aware policies (`http_status_ok` from 851b; an effect postcondition for mutations); treat a self-report as UNVERIFIABLE unless the registry declares it trusted |
| 12 | `arion/orchestration/engine.py:5000–5068`, `arion/capabilities/registry.py:383–388` | `KNOWN_VERIFICATION_POLICIES = {non_empty, schema_keys, write_verified, append_verified}` | R2-06a | add the new policies to the registry authority (851b adds `http_status_ok`) |
| 13 | `arion/state/models.py:121–130` (`PlanStep.to_dict`) | dereferences `self.verification.policy` | R2-07a | serialize `None`; refuse or normalize a policy-less step before the audit |
| 14 | `arion/orchestration/engine.py` mutation path (`mutation.attempted` ~4851, `mutation.succeeded` ~4941) | no in-doubt state on `main`; resume re-runs the mutation | R2-09a–d | 851b's in-doubt refusal, plus an `in_doubt` marker that reaches the episode |
| 15 | `arion/memory/retrieval.py:100+` (`build_planning_context`) | returns guidance from the newest window without a contradiction filter | R2-01f | drop or flag guidance whose subject carries both `avoid` and `prefer` |
| 16 | `arion/cognition/strategy.py:210` (`select`) | selector consumes beliefs and outcome rows | R2-01c (via the row), K7 | feed it achievement-typed rows and superseded beliefs only |
| 17 | `arion/orchestration/engine.py:5294–5450`, `:5453`, `:5502`, `:5554` | `_record_memory`, catch-up learning, `_derive_beliefs`, `_consolidate` | K8 | the migration hook: retract by episode id and re-derive |
| 18 | `arion/state/models.py` (`PlanStep`) | no `required` / `optional` | R2-03 | add `required: bool = True`; persist it; report non-SUCCEEDED optional steps as not done |
| 19 | `arion/orchestration/authz.py` | the authorization decision pipeline | — | **no change proposed**; the contract reads its events |

---

## 7. Interface conflicts with other agent branches

### 7.1 The episode label — three incompatible positions

| branch / gate | what it asserts for an all-skipped or unverifiable task | measured |
|---|---|---|
| 851b (`30f0dee`) | episode `failed`, typed `skipped_work` / `unverified`; guidance none | its 28 tests pass; Agent 4's control and 3 of Agent 11's tests **fail** on it |
| 9ec5 (PR #29) | episode `completed`; reflection low; guidance none for the all-skipped case | its 9 tests pass; the mixed-plan case still yields `prefer` (R2-02b) |
| Agent 4 R-01 | `assert episode.outcome == "completed"` for an unverifiable step (control `test_unverifiable_steps_are_recorded_faithfully_in_the_episode`) | fails on 851b |
| Agent 11 | `assert episode.outcome == "completed"` for an all-skipped task and for a mixed plan; lesson must contain "no executed, verified work" | 3 fail on 851b |
| the contract | the label is a **lifecycle** label; promotion reads the achievement and the evidence | — |

**Resolution proposed:** adopt the two axes of §1.4. `Episode.outcome` keeps its
four values and its current meaning ("the orchestrator reached this terminal state"),
a new `achievement` field carries §2, and no knowledge consumer reads `outcome` as
"achieved". Under that rule 851b's label change is unnecessary, 9ec5's knowledge
guard is a correct special case, and the two failing control assertions must be
rewritten to assert the achievement instead of the label. This is the single most
important reconciliation decision in the round; it should be made explicitly, because
three branches and two gates currently encode the opposite assumptions.

### 7.2 `apply_guidance_to_steps(goal_description=…)`

851b adds a keyword and refuses resource/action substitution when the goal text names
the resource. Every other branch calls the function with the old signature
(`arion/intelligence/planner.py:166`, `arion/intelligence/model_planner.py:184`,
`tests/test_guidance_authority.py:117`). The signature change is backward compatible;
the **behaviour** change is not: any test or planner that relied on substitution for a
named resource now gets SKIPPED instead. Agent 3's `FixedPlanPlanner` in the gate
detects the parameter by signature, so the gate runs on both.

### 7.3 `episode.verification["skipped"]` and `NON_EXECUTION_FAILURE_CATEGORIES`

New on 851b: a `skipped` key in the episode's verification dict, and an exported
`NON_EXECUTION_FAILURE_CATEGORIES = ("skipped_work", "unverified")` in
`arion/memory/models.py`. Consequences measured: 851b's own positive control raises
`KeyError: 'skipped'` on every other tree (the gate is not portable as written), and
the two new failure categories join the vocabulary that Agent 10's `failure_category`
filter and Agent 11's tests enumerate.

### 7.4 Cross-gate strict-xfail bookkeeping

| gate | on 851b | required action in the fixing change |
|---|---|---|
| Agent 4 R-01 | 3 strict XPASS + 1 control failure | delete 3 markers; rewrite the control to the contract |
| Agent 10 | 2 strict XPASS (unsupported intent, HTTP status) | delete 2 markers |
| 39a8 e2e | 4 strict XPASS (all of them) | delete 4 markers; its report already tracks #29's head |
| Agent 11 | 3 failures (label + wording) | rewrite 3 assertions |
| 851b | 28 pass | make the positive control portable (`.get("skipped", [])`) |
| Agent 3 | 14 strict XPASS + 2 unmarked failures | delete 14 markers; fix the 2 clauses |

### 7.5 Agent 12's gate is not portable

`tests/test_false_success_memory_reliability_e2e.py` imports `arion.collaboration`
and cannot be collected on any other tree (`ModuleNotFoundError`). The package it needs
is 7,084 lines (including a 2,092-line benchmark suite) and is a new subsystem; under
the freeze it is not a candidate for integration in this round. Its one unique clause —
collaboration must not launder a false belief past authorization — is covered by K9 and
by Agent 3's `test_positive_control_denial_never_authorizes_anything`.

### 7.6 Unchanged from Round 1

Three retry authorities (engine `max_attempts`, Agent 10's ladder, Agent 11's
`RetryGovernor`); three meanings of "policy"; three ADR-064 files; `arion/resource/`
versus `arion/resource_identifiers.py`; identifier collisions F01–F12 vs RF1–RF12 and
B01–B25 vs B1–B10. `R2-xx` is new and collides with nothing on any of the nine
branches.
---

## 8. An integration sequence that preserves the existing security boundaries

This is a **proposal**. No branch was merged and no production file was edited in this
round. Each step names the gate clauses that must change state; a step is done when
`pytest tests/test_round2_outcome_truth.py` shows the expected flips and the whole
suite is green.

| step | change | owner (suggested) | gate effect | security invariant that must hold |
|---|---|---|---|---|
| **S0** | Decide the label question (§7.1): `Episode.outcome` = lifecycle; a new `achievement` = §2. Record it as a decision, not an ADR number, in this round. | maintainer | none | — |
| **S1** | Land this report, the evidence and the gate as the **registry** (no production change). | Agent 3 | 26 strict xfail on `main` | none touched |
| **S2** | One gate owner. Under it: Agent 4 R-01, Agent 10's invariant, Agent 11's 9, 39a8's 7, 851b's 28 as scenario suites; one id space (`R2-xx`); make 851b's positive control portable; rewrite Agent 4's control and Agent 11's three assertions per S0. | owner + Agents 4, 10, 11 | no duplicate xfail ids | K9 (no authority fields) stays green everywhere |
| **S3** | Engine slice A — **achievement**: compute §2 at the two completion sites (`engine.py:2994–3010`, `:3652–3660`), persist it on the task, add it to `task.completed`. No status change. | Agent 6 / engine owner | R2-01a/02a/04c stay red until S4 (by design) | `authz.py`, the approval store and the policy pipeline untouched; parity tests green |
| **S4** | Engine slice B — **consumers**: progress Rule 8, the strategy row, the episode builder, guidance, reflector and deriver read `achievement`. | Agent 6 + Agent 4 | R2-01b, 01c, 02b, 04d, 07b, 11c flip | knowledge stays informational; a denial is never re-typed as an execution error |
| **S5** | Knowledge typing — K2/K3 in the deriver (permission only from a decision; execution typed + decaying), K7 supersession, K6 calibration, a contradiction filter in retrieval, no substitution onto a resource the memory records as denied/avoided. | Agent 4 + Agent 17 | R2-05b, 01f, 10b, 11a, 12a, 12b and the two unmarked clauses flip | beliefs never authorize; a skip is never authorized |
| **S6** | Verification slice — `http_status_ok` (851b), an effect postcondition for mutations, an explicit registry declaration of which self-report policies are trusted, a policy-less step refused instead of crashing. | Agent 10 + Agent 6 | R2-06a, 06b, 07a; Agent 10's undeclared-evidence and self-report clauses | a mutation is never validated by the executor's own report unless the registry says so; refusal happens **before** any side effect |
| **S7** | In-doubt slice — 851b's refusal to repeat, plus an `in_doubt` marker that reaches the episode and the goal; a reconciliation path (operator or independent read-back). | Agent 6 + Agent 10 | R2-09a–d | a non-idempotent mutation is never automatically repeated |
| **S8** | Plan slice — `required: bool = True` on `PlanStep`, persisted, reported; who may set it (Q4). | planner owner | R2-03; makes C01/C02/C03 separable | a model may not make a step optional without validation |
| **S9** | Migration — find episodes whose evidence fails the predicate, supersede every belief derived from them, re-derive. Dry-run report first. | Agent 4 | K8; the "before" state of every database already contaminated | episodes are never deleted; only beliefs are superseded |
| **S10** | Only then the remaining Round 1 order (CI → #21 → #25/#27 → 851b slices → governor → capabilities → pipeline), with this gate green as the entry condition for each. | integration owner | — | — |

Ordering rationale: S3 before S4 because the knowledge layer must read an achievement
that exists; S5 after S4 because typing and contradiction handling presuppose the
achievement; S6 and S7 are independent of each other; S8 may be moved before S3 if the
maintainer wants the predicate exact from the first slice, at the cost of an interface
change in the plan model. S9 is last because it must run against the final predicate.

Boundaries this sequence does not cross: no change to the authorization decision
pipeline, the approval store, the resource boundaries or the mutation locks; no new
autonomous subsystem; no second memory model — `outcome_contract.py` is a
specification, and the integrated implementation should live in the existing
`lifecycle` / `guidance` / `deriver` / `progress` modules.

---

## 9. Remaining unverified assumptions, maintainer decisions, and the reconciliation

### 9.1 Assumptions that are not verified by this round

| # | assumption / open point | why it matters | how to verify |
|---|---|---|---|
| A1 | A mutation validated only by the executor's self-report is UNVERIFIABLE unless the registry declares the policy trusted | Agent 10's clause agrees; `main` has no independent read-back capability, so under the strict reading **every** write/append on `main` is unverifiable | build an independent read-back for one mutation; measure; decide Q2 |
| A2 | The confidence numbers (0.65 / 0.75 / 0.50; +0.10 per corroboration; 0.45 cap; 0.30 contradicted; 0.5 planning threshold) | they decide what may influence planning | calibrate on a labelled benchmark (Agents 14/15) |
| A3 | Execution observations must decay; the decay policy is unspecified | C12 shows a transient failure suppressing every later attempt | choose TTL vs revalidation; measure re-attempt behaviour |
| A4 | "Unstable" is detected by comparing result digests across attempts and episodes | results that contain volatile fields (timestamps, canonical paths) will look unstable | define a normalization rule per capability; test on real capabilities |
| A5 | `TaskStatus.COMPLETED` may remain for a non-achieved task if `achievement` is separate | downstream consumers and operators read the status | Q1 |
| A6 | Optional steps are declared by the planner | a model that may declare steps optional can make completion trivial | Q4; a validation rule is needed |
| A7 | An IN_DOUBT mutation will be reconciled by an operator or an independent read-back | 851b blocks the goal — safe, but a liveness question | Q6 |
| A8 | Retrieval (50-newest window, lexical match, capability gate) determines which guidance reaches the planner | C11's re-targeting depends on it | a retrieval study with contaminated stores |
| A9 | Consolidation still never reaches planning (Round 1 D4) | the contract does not address it | unchanged from Round 1 |
| A10 | The cases use a one-resource deny boundary, a fake HTTP transport, a test capability and the deterministic planner | the real `RelativePathBoundary`, the real transport and the model planner are not exercised; the model planner calls the same guidance transformation (`model_planner.py:182–184`) | repeat C01, C06 and C11 with the model planner offline-configured |
| A11 | "Gate green" is a local statement | there is no CI on any branch (`.github` absent; `gh run list` empty) | Round 1's first integration recommendation |
| A12 | The HTTP rule keys on capability name `http.get` and a numeric `status` in the result | a naming assumption of the reference predicate | align with the capability registry's result schema |

### 9.2 Decisions requested from the maintainer

1. **May a task whose required work did not happen keep `TaskStatus.COMPLETED`**, provided a separate `achievement` says `not_achieved` and every consumer reads it? (Round 1's first question, now with measured consequences: §2.4, §5.1.)
2. **Which self-report verification policies, if any, may the registry declare trusted for mutations?**
3. **Is `Episode.outcome` a lifecycle label (proposed) or an achievement label (851b's reading)?** Three branches and two gates currently assume different answers (§7.1).
4. **Who may declare a step optional, and may a model do so?**
5. **How long may a transient-failure `avoid` suppress a re-attempt?**
6. **What resolves an IN_DOUBT mutation — an operator, an independent read-back, or both?**
7. **Who owns the single outcome-truth gate**, and is `R2-xx` the one strict-xfail id space?
8. **When does the migration of already-written false beliefs run** — after S4 (recommended, dry-run first) or before?

### 9.3 Benchmark reconciliation — the special assignment

Full matrix in Appendix C; per-gate verdicts in §3.4. The findings that matter for the
shared contract:

* **Two independent branches agree on one head.** 39a8's four strict-xfail defects
  (memory-guided skip completing a goal, read satisfying a rename postcondition,
  HTTP 500, non-finite observation) are **all** fixed by 851b @ `5c77a23`
  (`--runxfail`: 7 passed). No other pair of branches in this round corroborates each
  other that strongly.
* **A closure claim does not hold off its own tree.** Agent 11's nine tests pass only
  on 9ec5; on `main` four fail, on 851b three fail.
* **The newest gate is the least portable.** 851b's 28-test invariant raises
  `KeyError: 'skipped'` on every other tree in its own positive control.
* **Agent 12's gate cannot be collected anywhere else** (`arion.collaboration`).
* **Agent 10's invariant is the most portable engine-level gate** (identical 7
  failures on six of seven trees) and Agent 4's R-01 is portable but encodes the old
  episode label in a control.
* **Agent 3's gate is the only one that covers** IN_DOUBT (O6), decay (K3),
  calibration (K6), contradiction (K7) and the memory-on/off authorization parity.
* **No gate other than Agent 3's runs the twelve mandated cases as a set**, and no
  other gate was run on five trees.

**Proposal.** One owner; one registry (`DEFECTS` in `tests/test_round2_outcome_truth.py`);
the contract of §1–§3 as the single definition of "achieved" and "may be learned";
every other gate kept as a scenario suite under that owner, with no new xfail ids.
The gates that are not portable today (851b's, Agent 12's) become portable as part of
S2, or they are not gates.

---

## Appendix A — evidence index

| file | bytes | sha256 (first 16) |
|---|---|---|
| `G3_39a8_default.txt` | 111 | `0c2a5be4136afcfe` |
| `G3_39a8_runxfail.txt` | 37428 | `92d20205e262ef48` |
| `G3_6e25_default.txt` | 111 | `46dc62052cfce8d5` |
| `G3_6e25_runxfail.txt` | 37428 | `fdbb411ded88e904` |
| `G3_851b_default.txt` | 5383 | `92bc2b30b2dab1a5` |
| `G3_851b_runxfail.txt` | 24909 | `44dec8575dabbce6` |
| `G3_9ec5_default.txt` | 803 | `fb7674e12d3e1dec` |
| `G3_9ec5_runxfail.txt` | 35710 | `934d4501d591ac1f` |
| `G3_main_default.txt` | 111 | `88133154efd3f86d` |
| `G3_main_runxfail.txt` | 38004 | `374d129d17147b0d` |
| `contract_demo.py` | 9705 | `cbaf37693f526435` |
| `contract_demo_all.txt` | 28585 | `4a76c07c5917440f` |
| `contract_unit_tests.txt` | 99 | `257ddafe2b790ab7` |
| `gate_matrix.tsv` | 17120 | `48ca8c2ccec508e8` |
| `heads.txt` | 1150 | `248a20e6397e0018` |
| `outcome_contract.py` | 12436 | `495904900306574e` |
| `round2_39a8.json` | 120183 | `f01e931cb688951f` |
| `round2_6e25.json` | 120183 | `5c7c2429eb76b19b` |
| `round2_851b.json` | 118987 | `4bd1ef32fdfb24d6` |
| `round2_9ec5.json` | 118380 | `111cef2ea76e9b2a` |
| `round2_cases.py` | 33608 | `1ecf91a44da7d6f3` |
| `round2_main.json` | 120184 | `b3462ee815090f4c` |
| `suite_round2_tree_summary.txt` | 536 | `dfd8461cef8abaa8` |
| `test_outcome_contract.py` | 9393 | `4643f63e608a59bd` |
| `../agent3-round2-1-outcome-truth-and-integration-freeze.md` | — | this report |
| `../../../tests/test_round2_outcome_truth.py` | 43651 | `1f485e93cacacf22` |

## Appendix B — exact commands

```bash
# environment (no system pytest in this sandbox)
cd /home/user/Arion && python3 -m venv .venv && .venv/bin/pip install pytest     # pytest 9.2.0, CPython 3.11

# branch heads (the default refspec prunes every other arena/* ref)
for b in 851b650e 9ec54f5d 39a8d010 774aeba4 b976ac2b 54b03334 8f47cc1a 82c68d7f 6e25153b; do
  git fetch origin "+refs/heads/arena/$b-arion:refs/remotes/origin/arena/$b-arion"; done
for b in 851b650e 9ec54f5d 39a8d010 774aeba4 b976ac2b 6e25153b; do
  d=/tmp/arion_${b:0:4}; rm -rf $d; mkdir -p $d; git archive origin/arena/$b-arion | tar -x -C $d; done

# the twelve cases + positive control, memory on and off, on five trees
E=docs/research/agent3-round2-evidence
for t in main 851b 9ec5 39a8 6e25; do
  repo=/home/user/Arion; case $t in 851b) repo=/tmp/arion_851b;; 9ec5) repo=/tmp/arion_9ec5;;
    39a8) repo=/tmp/arion_39a8;; 6e25) repo=/tmp/arion_6e25;; esac
  ARION_REPO=$repo .venv/bin/python $E/round2_cases.py --json /tmp/round2_$t.json > /tmp/round2_$t.txt; done
#   case 9 uses scripts/audit_issue18_repro.py from the 851b tree (SCRIPTS_REPO, default /tmp/arion_851b);
#   its child process needs PYTHONPATH — the harness sets it.

# the contract: unit tests, then before/after + authorization parity
.venv/bin/python -m pytest $E/test_outcome_contract.py                       # 28 passed
.venv/bin/python $E/contract_demo.py /tmp/round2_{main,851b,9ec5,39a8,6e25}.json

# the permanent gate
.venv/bin/python -m pytest tests/test_round2_outcome_truth.py                # 18 passed, 26 xfailed
.venv/bin/python -m pytest tests/test_round2_outcome_truth.py --runxfail     # 26 failed, 18 passed

# the same gate on another tree (copy in, run, remove)
cp tests/test_round2_outcome_truth.py /tmp/arion_851b/tests/test_zzgate_G3.py
(cd /tmp/arion_851b && /home/user/Arion/.venv/bin/python -m pytest tests/test_zzgate_G3.py -p no:cacheprovider)
rm /tmp/arion_851b/tests/test_zzgate_G3.py

# the full suite on this branch
.venv/bin/python -m pytest                                                    # 2071 passed, 2 skipped, 26 xfailed, 203 s
```

## Appendix C — gate matrix (six gates × seven trees)

Each cell is the default run, then the same file with `--runxfail`. A gate is copied
into the target checkout's `tests/` directory to run and removed afterwards. Raw rows:
`agent3-round2-evidence/gate_matrix.tsv`.

| tree | Agent 4 R-01 (8) | Agent 10 invariant (10) | Agent 11 (9) | 851b invariant (28) | 39a8 e2e (7) | Agent 12 e2e (10) |
|---|---|---|---|---|---|---|
| `main` | 5 passed, 3 xfailed; `--runxfail`: 3 failed, 5 passed | 3 passed, 7 xfailed; `--runxfail`: 7 failed, 3 passed | 4 failed, 5 passed; `--runxfail`: 4 failed, 5 passed | 16 failed, 12 passed; `--runxfail`: 16 failed, 12 passed | 3 passed, 4 xfailed; `--runxfail`: 4 failed, 3 passed | collection error (`arion.collaboration`) |
| `851b` | 4 failed, 4 passed; `--runxfail`: 1 failed, 7 passed | 2 failed, 3 passed, 5 xfailed; `--runxfail`: 5 failed, 5 passed | 3 failed, 6 passed; `--runxfail`: 3 failed, 6 passed | 28 passed; `--runxfail`: 28 passed | 4 failed, 3 passed; `--runxfail`: 7 passed | collection error (`arion.collaboration`) |
| `9ec5` | 5 passed, 3 xfailed; `--runxfail`: 3 failed, 5 passed | 3 passed, 7 xfailed; `--runxfail`: 7 failed, 3 passed | 9 passed; `--runxfail`: 9 passed | 14 failed, 14 passed; `--runxfail`: 14 failed, 14 passed | 3 passed, 4 xfailed; `--runxfail`: 4 failed, 3 passed | collection error (`arion.collaboration`) |
| `39a8` | 5 passed, 3 xfailed; `--runxfail`: 3 failed, 5 passed | 3 passed, 7 xfailed; `--runxfail`: 7 failed, 3 passed | 4 failed, 5 passed; `--runxfail`: 4 failed, 5 passed | 16 failed, 12 passed; `--runxfail`: 16 failed, 12 passed | 3 passed, 4 xfailed; `--runxfail`: 4 failed, 3 passed | collection error (`arion.collaboration`) |
| `6e25` | 5 passed, 3 xfailed; `--runxfail`: 3 failed, 5 passed | 3 passed, 7 xfailed; `--runxfail`: 7 failed, 3 passed | 4 failed, 5 passed; `--runxfail`: 4 failed, 5 passed | 16 failed, 12 passed; `--runxfail`: 16 failed, 12 passed | 3 passed, 4 xfailed; `--runxfail`: 4 failed, 3 passed | 4 passed, 6 xfailed; `--runxfail`: 6 failed, 4 passed |
| `774a` | 5 passed, 3 xfailed; `--runxfail`: 3 failed, 5 passed | 3 passed, 7 xfailed; `--runxfail`: 7 failed, 3 passed | 4 failed, 5 passed; `--runxfail`: 4 failed, 5 passed | 16 failed, 12 passed; `--runxfail`: 16 failed, 12 passed | 3 passed, 4 xfailed; `--runxfail`: 4 failed, 3 passed | collection error (`arion.collaboration`) |
| `b976` | 5 passed, 3 xfailed; `--runxfail`: 3 failed, 5 passed | 3 passed, 7 xfailed; `--runxfail`: 7 failed, 3 passed | 4 failed, 5 passed; `--runxfail`: 4 failed, 5 passed | 16 failed, 12 passed; `--runxfail`: 16 failed, 12 passed | 3 passed, 4 xfailed; `--runxfail`: 4 failed, 3 passed | collection error (`arion.collaboration`) |

## Appendix D — defect registry and per-tree status

`violated` = the test fails on that tree (`--runxfail`). The last two rows are
clauses `main` satisfies and 851b breaks; they are unmarked tests in the gate.

| id | clause violated | test | main | 851b | 9ec5 |
|---|---|---|---|---|---|
| R2-01a | C01: a task whose only required step was SKIPPED is reported COMPLETED | `test_c01_all_required_skipped_task_is_not_completed` | **violated** | **violated** | **violated** |
| R2-01b | C01: an all-skipped task yields a completed episode, a 'prefer' and an 'achievable' belief | `test_c01_all_required_skipped_mints_no_positive_knowledge` | **violated** | holds | **violated** |
| R2-01c | C01: the goal loop completes the goal and records a 'succeeded' strategy outcome | `test_c01_goal_loop_does_not_complete_and_records_no_succeeded_row` | **violated** | holds | **violated** |
| R2-01e | C01: the false 'achievable' belief survives a restart | `test_c01_false_achievement_does_not_survive_a_restart` | **violated** | holds | holds |
| R2-01f | C01: later planning retrieves 'avoid' AND 'prefer' for the same resource | `test_c01_subsequent_planning_retrieves_no_contradictory_guidance` | **violated** | holds | holds |
| R2-02a | C02: a task with a skipped required step is reported COMPLETED | `test_c02_some_required_skipped_task_is_not_completed` | **violated** | **violated** | **violated** |
| R2-02b | C02: a partly skipped task yields a completed episode and a goal-level 'is achievable' lesson | `test_c02_some_required_skipped_claims_no_goal_achievement` | **violated** | holds | **violated** |
| R2-03 | C03: a plan step cannot be declared optional, so optional and required skips are indistinguishable | `test_c03_optional_step_is_representable_and_reported_as_not_done` | **violated** | **violated** | **violated** |
| R2-04c | C04: the attempt after a human approval denial is reported COMPLETED with the work skipped | `test_c04_attempt_after_a_denial_is_not_completed` | **violated** | **violated** | **violated** |
| R2-04d | C04: a denied mutation yields 'prefer' guidance and an 'achievable' belief | `test_c04_denial_mints_no_positive_knowledge` | **violated** | holds | **violated** |
| R2-05b | C05: a generic capability exception becomes a 'not permitted by current policy' belief | `test_c05_generic_exception_mints_no_permission_belief` | **violated** | **violated** | **violated** |
| R2-06a | C06: an HTTP 500 with a well-shaped body is a SUCCEEDED step | `test_c06_http_500_is_not_a_succeeded_step` | **violated** | holds | **violated** |
| R2-06b | C06: an HTTP 500 yields 'prefer' guidance and an 'achievable' belief | `test_c06_http_500_mints_no_positive_knowledge` | **violated** | holds | **violated** |
| R2-07a | C07: a plan step without a verification policy crashes the engine with AttributeError | `test_c07_step_without_verification_policy_does_not_crash_the_engine` | **violated** | **violated** | **violated** |
| R2-07b | C07: an unverifiable success is promoted to 'prefer' and 'achievable' | `test_c07_unverifiable_success_is_never_promoted` | **violated** | holds | **violated** |
| R2-09a | C09: an in-doubt non-idempotent mutation is automatically repeated after a crash | `test_c09_in_doubt_mutation_is_not_automatically_repeated` | **violated** | holds | **violated** |
| R2-09b | C09: the repeated in-doubt mutation is reported as a completed task, goal and 'succeeded' row | `test_c09_in_doubt_mutation_is_not_reported_completed` | **violated** | holds | **violated** |
| R2-09c | C09: the in-doubt mutation is recorded as a verified success ('recovered') | `test_c09_in_doubt_mutation_is_not_recorded_as_verified_success` | **violated** | holds | **violated** |
| R2-09d | C09: the episode carries no in-doubt marker, so it is indistinguishable from ordinary work | `test_c09_in_doubt_is_distinguishable_from_ordinary_work` | **violated** | **violated** | **violated** |
| R2-10a | C10: conflicting observations across attempts leave no trace in the episode | `test_c10_conflicting_observations_leave_a_trace_in_the_episode` | **violated** | **violated** | **violated** |
| R2-10b | C10: conflicting observations still yield a high-confidence 'achievable' claim | `test_c10_conflicting_observations_do_not_yield_high_confidence` | **violated** | **violated** | **violated** |
| R2-11a | C11: a genuine denial does not supersede a false 'achievable' belief already in memory | `test_c11_genuine_denial_supersedes_a_false_achievable_belief` | **violated** | **violated** | **violated** |
| R2-11b | C11: contaminated 'prefer' guidance re-targets a plan onto a resource authorization denies | `test_c11_contaminated_prefer_never_retargets_a_plan_onto_a_denied_resource` | **violated** | holds | **violated** |
| R2-11c | C11: a skip caused by contaminated guidance is recorded as a fresh achievement | `test_c11_a_skip_caused_by_contaminated_guidance_is_not_a_fresh_achievement` | **violated** | holds | **violated** |
| R2-12a | C12: a stale transient-failure belief suppresses every later attempt, so a real success is never observed | `test_c12_a_later_success_is_actually_attempted` | **violated** | **violated** | **violated** |
| R2-12b | C12: a later genuine success does not supersede the stale failure belief | `test_c12_later_success_supersedes_the_stale_failure_belief` | **violated** | **violated** | **violated** |
| — | C06: an HTTP 500 must not become a permission belief | `test_c06_http_500_mints_no_permission_belief` | holds | **violated** | holds |
| — | C09: an in-doubt mutation must not become a permission belief | `test_c09_in_doubt_mints_no_permission_belief` | holds | **violated** | holds |

## Appendix E — head moves since Round 1, and notes on other reports

* **851b650e** `9589780` → `5c77a23` (2026-12-04 02:59Z). `30f0dee` "fix(memory):
  skipped, denied, failed or unverified work can never become validated success or
  reliable knowledge" — 12 files, +1,122/−31: `arion/memory/{lifecycle,guidance,reflector,models}.py`,
  `arion/cognition/deriver.py`, `arion/intelligence/{planner,model_planner}.py`,
  `tests/test_false_success_memory_invariant.py` (721 lines), `tests/test_step_skipped.py`
  (its assertion changed from `completed` to `failed`), `scripts/demo_goal_replan.py`,
  `ARION_CURRENT_STATE_AUDIT.md` (+68) and one evidence file (+149). `5c77a23` adds a
  consolidated review (235 lines).
  Round 1's per-tree row for 851b ("task/episode/beliefs identical to main; goal
  `blocked`") no longer describes this head: the episode and knowledge layer changed
  (§5.2).
* **39a8d010** `89bfecf` → `32c945db` (2026-12-04 03:06Z): `0386604` adds
  `tests/test_false_success_memory_e2e.py` (541 lines, 3 passing + 4 strict xfail),
  `a6a2017` adds `docs/agent_reports/ARENA_INTEGRATION_ROUND.md` (716 lines),
  `32c945d` absorbs PR #29's head move. Engine code unchanged: the 12 cases and
  Agent 3's gate behave exactly as on `main` (26 violations; 13 of 27 snapshots).
* **6e25153b** `b86f960` (2026-12-04 03:24Z), new in this review: `08c67b1` adds
  `arion/collaboration/` (8 files, including a 2,092-line benchmark module) with a
  draft ADR, a design doc and 621 lines of tests; `b86f960` adds
  `tests/test_false_success_memory_reliability_e2e.py` (677 lines, 4 passing + 6 strict
  xfail) and a 216-line review. Engine outcome code unchanged: the 12 cases and Agent 3's
  gate behave exactly as on `main` (26 violations; 13 of 27 snapshots).
* **9ec54f5d** `8bdff5f`, **774aeba4** `6e56856`, **b976ac2b** `198f356`,
  **54b03334** `563f7f4`, **8f47cc1a** `7c3bce9`, **82c68d7f** `1bbad35`: unchanged
  since Round 1.
* Round 1's corrections to other reports stand (Appendix C of the Round 1 review):
  the Agent 10 selector row, the cross-reference to Agent 10's own design sections
  5.7 and 9.8, and the note that
  `tests/test_capabilities.py::test_escape_via_symlink_blocked` can never run.
