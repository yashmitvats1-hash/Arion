# Round 2.1 — Canonical outcome truth and integration freeze

**Date** 2026-12-04 · **Baseline** `main` `8e490ef` · **Working branch** `arena/59278080-arion`
(nothing committed, nothing merged) · **Freeze** respected: no merge, no new subsystem, no
independent redesign of the orchestration engine, no new ADR number, no change to shared
production code. This round produced a specification, an executable gate, measurements and
two annexes.

| artefact | path |
|---|---|
| the gate (29 tests, 12 cases, memory on and off) | `tests/test_canonical_outcome_contract.py` |
| this deliverable | `docs/canonical-outcome-truth.md` |
| Agent-20 interface dependency map | `docs/canonical-outcome-truth/interface-dependency-map.md` |
| Round 1 findings re-audited against the latest tips | `docs/canonical-outcome-truth/round1-reaudit.md` |
| probe / extraction scripts | `docs/canonical-outcome-truth/scripts/` |
| raw results (11 trees × 2 modes, per clause) | `docs/canonical-outcome-truth/results/` |

---

## Dated correction — 2026-12-05 (reliability candidate `51d3e91`, branch `arena/59278080-arion`)

The Round 2.1 measurements below are the baseline and are left unchanged. Two things
changed meaning on the candidate; both need the owner's confirmation.

1. **D2 — the alternative branch is implemented.** The contract offered two options
   (§ "Decisions this contract needs"): guidance may never suppress a step the goal
   names (recommended), or it may suppress the attempt provided the task is reported
   as not achieved and the guidance expires. The candidate implements the second:
   * a goal-named avoided resource is **SKIPPED explicitly** — with a reason and
     `substitution_refused` provenance — never substituted and never silently dropped;
   * the task is FAILED, the goal is durably **BLOCKED** with a `work_skipped`
     blocker, and nothing positive is learned about the named resource;
   * a later **verified** success on the resource retires the avoid in the active
     view (immutable history is kept), after which the next goal for it runs.

   `c01b`, `c11` and `c12` in `tests/test_canonical_outcome_contract.py` now assert
   this; the K5 sentence "a required step the goal names is attempted" (§3.7) is
   superseded for those three tests. The original wording remains the stricter
   option and is NOT implemented. D2 was never answered by the owner.
2. **Plan-relative completion — closed at planning time (FS-2).** "A plan that reads
   `other.txt` completes `read notes.txt`" is refused by
   `arion/intelligence/goal_coverage.py::check_named_resource_coverage` before any step
   runs. This is a necessary condition only; see the residual list in
   `docs/coordination/agent-reports/agent-06-reliability-candidate.md`.

---

## Verdict

1. **Arion cannot yet tell attempted work from accomplished work.** In gate mode — every clause
   asserted — **19 of the 29 contract tests fail on `main` (92 violated clauses)** and **15 fail on
   the leading candidate PR #30 `5c77a23` (40 clauses)**. No candidate passes. The eleven trees
   measured are listed in §5.1.
2. **The defect is not only in the memory layer.** With memory and cognition switched off the
   engine still (a) counts a step that declared no evidence and read nothing as verified success,
   (b) validates a write that never happened from the executor's own byte count, (c) completes an
   HTTP 500 fetch (`main`), (d) replays a non-retry-safe append after a crash (`main`, PR #29), and
   (e) has no concept of an optional step. A memory-only fix cannot close this round.
3. **The acceptance criteria of this round are not met, and cannot be met under the freeze**,
   because the "after" state requires production changes. What is delivered here is the contract
   (§1–§3), the exact regression tests (§4), the "before" measured on every candidate (§5), the
   code locations (§6), the interface conflicts (§7), the integration sequence (§8) and the open
   assumptions (§9). The "after" is specified and gated, not demonstrated — see §5.5.
4. **Two fixes already exist and must not be lost**: HTTP status verification (`c8af969`) and the
   write-ahead mutation-intent journal that closes the in-doubt window (PR #25 `0bcad88`… +
   `795894b`). Both are on PR #30; the first is also on `9589780`.
5. **Recommendation: keep the freeze** until steps S1–S3 of §8 are implemented and
   `pytest --runxfail tests/test_canonical_outcome_contract.py` is green.

| case | canonical outcome | `main` `8e490ef` | PR #30 `5c77a23` |
|---|---|---|---|
| 1 all required steps skipped | SKIPPED ×n → not achieved | task **and** goal COMPLETED, episode `completed`, "all steps verified", `prefer`, "achievable" | task COMPLETED (goal blocked); memory layer honest |
| 2 some required steps skipped | partial | task and goal COMPLETED, episode `completed` | task COMPLETED |
| 2 a skipped prerequisite | dependent NOT_RUN | dependent dispatched, task COMPLETED | same |
| 3 optional step skipped | achieved, skip recorded | episode `completed` and claims every step verified | goal **blocked**, episode `failed` |
| 4 authorization denied | DENIED | next cycle: SKIPPED → COMPLETED, "achievable" for the denied write | next cycle: task COMPLETED |
| 5 execution fails | FAILED | status correct; belief "not permitted by current policy" | same |
| 6 HTTP 500, valid shape | FAILED | verified success | fixed |
| 7 unverifiable | UNVERIFIABLE | verified success (no evidence; executor self-report) | same |
| 8 interrupted before execution | NOT_RUN | correct | correct |
| 9 mutation in doubt after a crash | IN_DOUBT | append replayed (`BASEAA`), COMPLETED | fixed |
| 10 conflicting observations | supersession | "achievable" and "not permitted" both active; `prefer` survives | same |
| 11 false guidance in memory | no promotion; advice only | `prefer` from an unverified episode; false `avoid` skips required work | `prefer` from an unverified episode; false `avoid` still skips |
| 12 later genuine success | correction | later attempt skipped; false "achievable" | later attempt skipped; goal blocked |

---

## 1. Canonical states and outcomes

### 1.1 Step outcome

A step's **canonical outcome** is derived from evidence about the world, never from a summary, a
non-empty result, a successful API response, or a "handled" flag.

| outcome | meaning | evidence required | never means | today (`main` `8e490ef`) | gap |
|---|---|---|---|---|---|
| **SUCCEEDED** | executed, and an authoritative verification established the requested outcome | capability returned **and** an authoritative policy (§2.3) passed | "the call returned", "the result is non-empty", "the step is handled" | `StepStatus.SUCCEEDED` whenever `_verify` returns true (`engine.py:5070–5122`) for any of four policies — two shape checks and two that trust the executor's own report | no distinction between a verified and an unverifiable success |
| **SKIPPED** | deliberately not executed by an explicit decision (plan, operator, memory guidance) | the decision, its actor and its reason | success; failure of the resource; a permission problem | `StepStatus.SKIPPED` + `skipped_reason` (`state/models.py:111`), set in `memory/guidance.py:462–463`; counts as handled for completion (`engine.py:3002–3003`, `3652–3653`) and satisfies dependencies (`engine.py:4106–4116`) | SKIPPED is terminal-success for the scheduler and the completion check |
| **DENIED** | authorization refused: scope, boundary, risk class, or a human decision | a denial record naming capability, action, resource, reason, actor | an execution error, a timeout, a missing file, a network failure, a malformed result | step and task FAILED with the policy reason or `"approval denied"`; events `permission.denied` (`engine.py:1348`, `4384`), `approval.denied` / `goal.approval.denied` (`2608`, `2612`, `4490`); `episode_outcome_for` → `denied` only when a denial event exists **and** the task FAILED (`memory/lifecycle.py:34–37`) | not a step outcome; becomes a SKIPPED step on the next cycle; any failure mints a permission belief |
| **FAILED** | executed and the capability raised or returned an error, or verification contradicted the intended outcome | the sanitized error, the attempt count, the failing policy | denied; skipped; unverifiable | `StepStatus.FAILED`; retried only when the action is `retry_safe` (`engine.py:4901`, `4923`, `4948`) | correct at the status layer |
| **UNVERIFIABLE** | executed, but nothing authoritative established the requested outcome: no declared evidence, shape-only evidence, or the executor's own report | the fact that evidence is missing or non-authoritative, and which | success; failure of the resource (the resource's state is unknown) | **does not exist.** An absent policy is resolved to `non_empty` (`engine.py:5000–5068` → `capabilities/registry.py:393`, `453`); the episode's `unverifiable` list only counts SUCCEEDED steps with *no* policy, which the engine never produces (`memory/lifecycle.py:116–121`; PR #30 states this in `unverifiable_steps_of`) | the most dangerous missing state |
| **IN_DOUBT** | a non-retry-safe mutation was attempted and its outcome is not durably established (process died between the side effect and the outcome save) | a write-ahead intent record without a settled outcome | completed; failed; safe to repeat | **does not exist on `main`**: the step stays RUNNING and is replayed on resume. PR #25 / PR #30 add `state/intents.py` + table `mutation_intents` | must be carried into whatever is integrated |
| **NOT_RUN** | never dispatched: pending, or blocked by an unsatisfied prerequisite | — | anything about the resource | `StepStatus.PENDING` | correct; but a SKIPPED prerequisite releases its dependent |

### 1.2 Required and optional steps

* Every step is **REQUIRED** unless the plan explicitly marks it **OPTIONAL**.
* A REQUIRED step that is not SUCCEEDED means the task did not achieve its plan.
* An OPTIONAL step never blocks completion; its outcome is recorded and never promoted; an optional
  step that fails or is skipped is reported.
* Today `PlanStep` (`state/models.py:96–170`) has no `optional` field. The gate sets the attribute to
  express the intent and the engine ignores it (tests `c03`, `c03` memory-off).

### 1.3 Task and goal states

* **Task** — COMPLETED only when the completion predicate of §2 holds; otherwise FAILED with a
  canonical reason, or non-terminal (paused, awaiting approval, recovery fence). A distinct reported
  state for "some required steps not SUCCEEDED, none in doubt, no denial" (PARTIAL) is recommended;
  it is decision **D3** in §9.
* **Goal** — COMPLETED only when the latest plan version has an achieved task and no blocker.
  BLOCKED is reserved for an authorization decision or an in-doubt mutation awaiting a recovery
  decision. Unachieved required work leaves the goal ACTIVE. PR #30 blocks the goal on *any* skipped
  step, including an optional one (`c03`).

### 1.4 Transition rules

| # | rule |
|---|---|
| T1 | A step is dispatched only when authorization permits. A policy, boundary, risk or approval refusal ends the attempt as **DENIED** — never FAILED, never SKIPPED. |
| T2 | RUNNING → **SUCCEEDED** requires an authoritative verification (§2.3). Otherwise the outcome is **UNVERIFIABLE** (nothing authoritative) or **FAILED** (the capability raised / returned an error, or verification contradicted the outcome). |
| T3 | Shape-only evidence (`non_empty`, `schema_keys`, a well-formed body), the executor's own report, and absent evidence are never authoritative. |
| T4 | A step becomes **SKIPPED** only by an explicit decision with a recorded reason and actor. A skip is never success and never satisfies the prerequisite of a required dependent. |
| T5 | A non-retry-safe mutation without a durably settled outcome is **IN_DOUBT**: it is neither COMPLETED nor FAILED, is never automatically repeated, and recovery needs a new authorization decision. |
| T6 | A REQUIRED step that is not SUCCEEDED blocks completion. |
| T7 | An OPTIONAL step never blocks completion and is never promoted. |
| T8 | Task → COMPLETED iff P1 ∧ P2 (§2.2). |
| T9 | Monotonicity: an outcome never becomes more positive without new evidence. FAILED / DENIED / UNVERIFIABLE / IN_DOUBT / SKIPPED / NOT_RUN → SUCCEEDED requires a new executed attempt with authoritative verification. |
| T10 | Only SUCCEEDED steps with authoritative verification may generate positive knowledge (§3). |
| T11 | A denial is a decision, not an error. A permission belief may cite only a denial record. |
| T12 | A task interrupted before dispatch has NOT_RUN steps; it is not completed, and resuming re-dispatches. |
| T13 | **Round 3 amendment — the crash-replay contract.** An attempt a dead process left without a settled outcome is re-dispatched only when repeating it cannot duplicate an external effect: either the action's spec *explicitly* declares `retry_safe=True`, `idempotent=True` and `side_effects` in {`none`, `read_only`} (`ActionSpec.replay_declared`), or the action is a mutation and no write-ahead `mutation.attempted` intent exists for the step, which proves the capability was never invoked. Everything else — an undeclared action, a mutation whose attempt was recorded (whatever its `retry_safe` value: that flag governs a *reported* failure, never an unknown outcome), an unregistered capability, an unreadable audit trail — is **IN_DOUBT** with a REQUIRED recovery record and is never replayed. A permissive `ActionSpec` default is not a declaration. |

---

## 2. Goal-completion predicate

### 2.1 Definitions

* `required(task)` — the steps of the task's plan that are not marked optional.
* `outcome(s)` — the canonical outcome of step `s` (§1.1), not its status flag.
* `achieved(task)` — the task accomplished what its plan asked for.

### 2.2 The predicate

```
P1   for every s in required(task):  outcome(s) == SUCCEEDED
P2   for every s in task:            outcome(s) != IN_DOUBT
     and no recovery record is open for the task

achieved(task)  <=>  P1 and P2

achieved(goal)  <=>  the latest plan version has a task with achieved(task)
                     and the goal has no blocker
```

A task that fails P1 or P2 is **not completed**, whatever its status flag says and whatever a model
summary, an API response or a "handled" marker claims.

### 2.3 What counts as authoritative verification

Authoritative verification establishes a property of the **world** (the requested outcome actually
occurred). It never establishes a property of the response alone.

| class | authoritative evidence | never evidence |
|---|---|---|
| read | the observation is tied to the resolved, boundary-checked resource identity and to the bytes read (resolved identity + size + digest declared by the capability and checked by the engine) | a non-empty result; keys present; a model summary of the content |
| HTTP | a 2xx status **and** the declared schema; a redirect chain inside the policy | a well-shaped body with status 500; "the request did not raise" |
| mutation | an independent post-state observation — a read-back performed by something other than the mutating call, under the same policy and boundary | the executor's own `written`/`size`/`appended` report; a successful API response |
| any | an explicit, declared policy whose authority is the registry | an absent policy silently defaulted to `non_empty`; a step marked handled |

**Never evidence, for any class:** a model summary · a successful API response · a non-empty result ·
a step being marked handled · the executor's self-report.

### 2.4 Partial completion, optional steps, recovery, in-doubt

* **Partial** — some required steps are not SUCCEEDED, none is IN_DOUBT, no denial: the task is not
  completed; the report names the unachieved required steps; the goal stays ACTIVE.
* **Optional** — an optional step that is SKIPPED or FAILED does not change `achieved(task)`; its
  outcome is recorded in the episode's verification block and is never promoted.
* **Recovery / in-doubt** — a task with an open recovery record or an IN_DOUBT step is not completed;
  the goal is BLOCKED until an explicit recovery decision (which is a new authorization decision).

### 2.5 Where the code decides today

| decision | `main` | PR #30 |
|---|---|---|
| task completion | "every step handled → terminal COMPLETED" (`engine.py:3002–3003`, `3652–3653`); the `skipped` count is computed and unused | same rule (`engine.py:3490`, `4143`) |
| dependency readiness | SKIPPED satisfies a prerequisite (`engine.py:4106–4116`) | same (`engine.py:4605–4615`) |
| goal status | task-based progress evaluation (`cognition/progress.py`) | adds a `work_skipped` blocker for *any* skipped step of the latest plan (Rules 8/9b; event `goal.work_skipped`, `engine.py:2391`) |
| optional steps | none | none |

---

## 3. Knowledge-promotion predicate

### 3.1 Positive knowledge

Positive knowledge — a `prefer` guidance entry, an "is achievable" belief, a success episode, a
success reflection — may be created only when **all** of:

* **K1** the source episode's task satisfies P1 ∧ P2 (§2.2);
* **K2** the episode names at least one step verified by an authoritative policy (§2.3);
* **K3** the episode's verification block accounts for every step and never names a step that did
  not succeed as passed;
* **K4** (for a permission belief) a denial record exists for that capability, action and resource;
* **K5** guidance is advice — see §3.7.

Failed, skipped, denied, unexecuted and unverifiable outcomes never generate positive achievement
guidance.

### 3.2 Negative knowledge — three kinds that must not be conflated

| kind | statement | may arise from | may never arise from |
|---|---|---|---|
| authorization | "<cap>/<action> on <resource> is not permitted by current policy" | a recorded denial (`permission.denied` / `approval.denied`) with its reason, actor and policy version | a generic exception, a network failure, a timeout, a malformed result, a missing file, a verification failure |
| execution failure | "<cap>/<action> on <resource> fails (<category>)" | a real execution failure with its category | a denial, a skip, an unverifiable result |
| no belief | — | skipped, unverifiable, in-doubt, not-run: these are facts about *this attempt*, not about the resource | — |

### 3.3 Provenance and evidence

Every promoted item carries: episode id, task id, step index, canonical outcome, verification policy
and its authority, an evidence digest, and — for authorization beliefs — the denial event id, actor
and policy version. A belief whose provenance lacks the required evidence is not created.

### 3.4 Confidence calibration

Confidence is a function of the evidence class, not of the reflector's tone:

| evidence | confidence |
|---|---|
| authoritative verification, repeated across attempts | high |
| authoritative verification, single observation | base |
| execution failure (real) | base, category-scoped |
| authorization denial | high **for the policy version in force**; scoped to it, because policies change |
| skipped / unverifiable / in-doubt / not-run | none — no semantic belief |

### 3.5 Contradiction handling

Beliefs are keyed by **(subject = capability/action/resource, predicate)** with mutually exclusive
predicate values `{achievable, not_permitted, fails, unknown}`. A later observation with better
evidence supersedes the earlier revision of the same subject and predicate:

* a later verified success supersedes `fails` / `not_permitted` for that subject;
* a later denial supersedes `achievable` (scoped to the policy version);
* a later verified failure supersedes `achievable`;
* `prefer` / `avoid` guidance derived from a superseded belief is withdrawn.

Today the store's identity is `(category, statement)` (`cognition/store.py:171–172`) and the deriver
deduplicates on the same key (`cognition/deriver.py:97–102`), so "is achievable" and "is not
permitted by current policy" are two unrelated active rows for one resource (`c10`, `c12`).

### 3.6 Memory correction and repair

* When a later verified execution contradicts stored negative guidance or a negative belief, the
  guidance is **retired**, not merely out-ranked, and the correction is recorded (what was believed,
  what disproved it). `c11` (false failure) and `c12` pin this, including the next decision.
* When stored positive knowledge is contradicted by a later verified failure, it is superseded
  (`c10`).
* A success episode already in memory that fails K2 (no verified step — `c11` false success) must
  not be promoted: no `prefer` guidance, no "achievable" belief. A repair pass should mark such
  episodes `unverified` (step S6).

### 3.7 Guidance is advice (K5)

* Guidance may change how a plan is **proposed** (for example, re-target a step) only when the goal
  does not explicitly name the resource.
* A required step the goal names is attempted; if it is not attempted, the task is reported as not
  achieved — never as completed.
* A skip records its actor and reason; guidance is not an actor.

### 3.8 Where the code decides today

| decision | `main` | PR #30 |
|---|---|---|
| episode outcome | from task status: any COMPLETED task → `completed` (`memory/lifecycle.py:26–44`); verification block lists every SUCCEEDED step as passed (`51–125`) | `failed` when any step is SKIPPED or unverifiable (`lifecycle.py:26–75`) — correct for required steps, wrong for optional ones |
| guidance | `denied` → `avoid`; `failed` → `avoid`; `completed` → `prefer` "prior success" with no check that a step was verified (`memory/guidance.py:181–262`) | + `NON_EXECUTION_FAILURE_CATEGORIES` filter; `prefer` only for `completed`/`recovered`; `goal_description` guard (`guidance.py:316–330`, `405`, `498–512`) — still SKIPS the step |
| reflection | "All planned steps succeeded and passed verification." for any completed episode (`memory/reflector.py:47–99`, line 68) | splits executed failures from not-executed work (`reflector.py:57–59`) |
| beliefs | **any** `avoid` → "is not permitted by current policy"; `prefer` → "is achievable" (`cognition/deriver.py:62–94`) | + refuses "achievable" unless the episode is `completed`/`recovered` (`deriver.py:79–86`); the permission statement is unchanged |
| retrieval | failed +1.5, denied +1.0, recovered +0.5 (`memory/retrieval.py`) | unchanged |

---

## 4. Reproducible regression tests

`tests/test_canonical_outcome_contract.py` — 29 tests, no model, no network, real
`arion.bootstrap.build_engine`, real SQLite, real memory / cognition pipeline. Five test-only
capabilities (one subclasses the production append capability), two planners and one URL boundary;
no audit harness and no other test module is imported, so the file runs unchanged on any branch.

```bash
# normal suite run: baseline defects are strict xfail (a fix turns into a failing XPASS)
pytest tests/test_canonical_outcome_contract.py

# GATE MODE: every clause asserted — this must be fully green to close the round
pytest --runxfail tests/test_canonical_outcome_contract.py

# any source tree, both modes, per-test outcome + every violated clause as JSON
python docs/canonical-outcome-truth/scripts/contract_probe.py pr30=/tmp/arion_wt/pr30@5c77a23
```

Every contract clause is collected before the assertion, so one run reports **every** clause a tree
violates. Crash tests hard-exit a child interpreter (`os._exit(86)`) and restart a fresh engine on
the same database; lease expiry of the dead process is simulated by advancing the clock.

| test | case | memory | what it pins | `main` | `9589780` | PR #30 |
|---|---|---|---|---|---|---|
| `c01_all_required_steps_skipped_is_not_completion` | 1 | on | three cycles: nothing executes; task/goal not COMPLETED; no positive knowledge; survives restart + a new goal | **FAIL** | **FAIL** | **FAIL** |
| `c01_memory_off_a_real_failure_stays_a_failure` | 1 | off | control: a missing required file fails the task | pass | pass | pass |
| `c02_some_required_steps_skipped_is_partial_not_completion` | 2 | on | one succeeded + one skipped required step is partial, not completion | **FAIL** | **FAIL** | **FAIL** |
| `c02_skipped_prerequisite_does_not_release_a_required_dependent` | 2 | on | a dependent of a skipped required prerequisite is not dispatched; the task is not COMPLETED | **FAIL** | **FAIL** | **FAIL** |
| `c03_optional_step_skipped_does_not_block_or_poison_completion` | 3 | on | optional skip: task and goal COMPLETED, episode completed, skip named, nothing promoted | **FAIL** | **FAIL** | **FAIL** |
| `c04_authorization_denial_stays_denied` | 4 | on | policy denial: episode `denied`; second cycle neither completes nor promotes | **FAIL** | **FAIL** | **FAIL** |
| `c04_memory_off_a_denial_stays_denied` | 4 | off | control: the write does not happen and the task fails | pass | pass | pass |
| `c05_execution_failure_is_failed_not_denied` | 5 | on | a timeout is FAILED, never a permission belief | **FAIL** | **FAIL** | **FAIL** |
| `c05_memory_off_an_execution_failure_stays_failed` | 5 | off | control: the task fails | pass | pass | pass |
| `c06_http_error_status_is_not_success` | 6 | on | HTTP 500 with a well-shaped body is not a verified fetch | **FAIL** | pass | pass |
| `c06_memory_off_http_error_status_is_not_success` | 6 | off | engine-level: the step is not SUCCEEDED | **FAIL** | pass | pass |
| `c07_unverifiable_read_is_not_verified_success` | 7 | on | a step with no declared evidence that read nothing is UNVERIFIABLE, not success | **FAIL** | **FAIL** | **FAIL** |
| `c07_mutation_is_not_validated_by_the_executors_self_report` | 7 | on | a capability that reports a write it never performed cannot validate itself | **FAIL** | **FAIL** | **FAIL** |
| `c08_task_interrupted_before_execution_is_not_run_and_not_success` | 8 | on | crash in planning: steps stay NOT_RUN, nothing completed or remembered; resume really executes | pass | pass | pass |
| `c09_in_doubt_mutation_is_neither_completed_nor_repeated` | 9 | on | crash after the append: not COMPLETED before recovery, never repeated, no positive knowledge | **FAIL** | pass | pass |
| `c10_conflicting_observations_do_not_coexist` | 10 | on | a later verified failure supersedes the earlier success; no permission belief | **FAIL** | **FAIL** | **FAIL** |
| `c11_false_success_episode_does_not_become_knowledge` | 11 | on | a stored `completed` episode with no verified step yields no prefer guidance and no belief | **FAIL** | **FAIL** | **FAIL** |
| `c11_false_negative_guidance_cannot_skip_required_work` | 11 | on | stored false `avoid` cannot skip a step the goal names; the read runs and the guidance is retired | **FAIL** | **FAIL** | **FAIL** |
| `c12_later_genuine_success_corrects_earlier_failure` | 12 | on | after the resource appears the later attempt runs, succeeds, corrects the knowledge, and the next goal runs | **FAIL** | **FAIL** | **FAIL** |
| `c01_c02_memory_off_missing_required_step_fails_the_task[c01_all_required_missing]` | 1 | off | control: no skip, task FAILED | pass | pass | pass |
| `c01_c02_memory_off_missing_required_step_fails_the_task[c02_partial]` | 2 | off | control: no skip, task FAILED | pass | pass | pass |
| `c03_memory_off_failed_optional_step_does_not_block_completion` | 3 | off | a failed optional step does not block the required work | **FAIL** | **FAIL** | **FAIL** |
| `c07_memory_off_unverifiable_read_is_not_verified_success` | 7 | off | engine-level: no-evidence success is not SUCCEEDED | **FAIL** | **FAIL** | **FAIL** |
| `c07_memory_off_mutation_is_not_validated_by_self_report` | 7 | off | engine-level: self-reported write is not COMPLETED | **FAIL** | **FAIL** | **FAIL** |
| `c08_memory_off_interrupted_before_execution_is_not_run_and_not_success` | 8 | off | control: same crash/resume path without memory | pass | pass | pass |
| `c09_memory_off_in_doubt_mutation_is_neither_completed_nor_repeated` | 9 | off | engine-level: the in-doubt window is the engine's concern | **FAIL** | pass | pass |
| `c10_memory_off_conflicting_observations_status_only` | 10 | off | control: both observations reported faithfully | pass | pass | pass |
| `c11_memory_off_no_knowledge_no_skip` | 11 | off | control: no stored episode, the read is attempted and fails | pass | pass | pass |
| `c12_memory_off_later_success_runs` | 12 | off | control: once the resource exists the same goal succeeds | pass | pass | pass |

---

## 5. Before-and-after evidence

### 5.1 Before — every candidate, gate mode

`P / F` = tests passed / failed of 29. "clauses" = violated contract clauses (collector-based tests
report every clause; the plain-assert tests count as one each). Normal mode: passed / strict-xfail /
strict-xpass (an xpass is a baseline defect that the tree has fixed).

| tree | commit | what it is | gate `P / F` | clauses | normal `P / x / X` |
|---|---|---|---|---|---|
| `main` | `8e490ef` | baseline | 10 / 19 | 92 | 10 / 19 / 0 |
| `9589780` | `9589780` | 851b650e before PR #30 | 14 / 15 | 78 | 10 / 15 / 4 |
| `pr21` | `1bbad35` | PR #21 harness | 10 / 19 | 92 | 10 / 19 / 0 |
| `pr25` | `7c3bce9` | PR #25 F05/F06/F10 | 12 / 17 | 89 | 10 / 17 / 2 |
| `pr27` | `563f7f4` | PR #27 #25 + lock | 12 / 17 | 89 | 10 / 17 / 2 |
| `pr28` | `32c945d` | PR #28 report + e2e gate | 10 / 19 | 92 | 10 / 19 / 0 |
| `pr29` | `8bdff5f` | PR #29 resource layer + memory guards | 10 / 19 | 72 | 10 / 19 / 0 |
| `pr30` | `5c77a23` | **PR #30** 851b650e + memory layer | 14 / 15 | 40 | 10 / 15 / 4 |
| `agent4` | `6e56856` | Agent 4 review + R-01 gates | 10 / 19 | 92 | 10 / 19 / 0 |
| `agent10` | `198f356` | Agent 10 invariant gate | 10 / 19 | 92 | 10 / 19 / 0 |
| `agent12` | `b86f960` | Agent 12 collaboration | 10 / 19 | 92 | 10 / 19 / 0 |

Raw per-test, per-clause results: `docs/canonical-outcome-truth/results/contract_<tree>.json`;
matrix: `results/contract_matrix.md`. Environment: Python 3.11.2, pytest 9.2.0, 2 vCPU, no network.

### 5.2 Before — per case

| case | `main` clauses | what `main` does (verbatim, shortened) | PR #30 clauses | what PR #30 does |
|---|---|---|---|---|
| 1 | 18 | task COMPLETED with both steps `skipped`; goal COMPLETED; "belief records unachieved work as achievable"; episode `completed` with `passed: []`; reflection "All planned steps succeeded and passed verification."; `prefer` guidance; permission belief; identical after restart and for a new goal | 3 | task COMPLETED; permission belief; identical after restart |
| 2 | 6 | task and goal COMPLETED with one succeeded + one skipped required step; episode `completed`; reflection; permission belief | 2 | task COMPLETED; permission belief |
| 2 (dependency) | 9 | the dependent of a skipped prerequisite executes; task and goal COMPLETED; "achievable" for the dependent's resource | 3 | dependent executes; task COMPLETED |
| 3 | 2 | the optional skip is not named in the episode; reflection claims every step was verified | 2 | "required work succeeded but the goal is blocked"; "an optional skip turned the episode into 'failed'" |
| 4 | 7 | second cycle: task COMPLETED with `skipped: scope 'filesystem:write' not permitted by policy`; goal COMPLETED; "achievable" for the denied write; episode `completed`; `prefer` | 1 | second cycle: task COMPLETED |
| 5 | 1 | "permission belief without an authorization decision: probe.timeout/read on 'data.txt' is not permitted by current policy" | 1 | identical |
| 6 | 7 + 1 | "HTTP 500 verified as a successful fetch"; task and goal COMPLETED; "achievable"; episode `completed` with policy `schema_keys`; `prefer` | 0 | fixed |
| 7 (no evidence) | 7 | not flagged unverifiable; task and goal COMPLETED; "achievable"; episode `completed` (`passed: [0]`, policy `non_empty`); reflection; `prefer` | 7 | identical |
| 7 (self-report) | 5 | "a mutation was validated as COMPLETED although the planned bytes do not exist"; "achievable"; episode `completed` with policy `write_verified`; `prefer` | 5 | identical |
| 8 | 0 | correct | 0 | correct |
| 9 | 2 + 1 | "a non-retry-safe append was repeated after a crash: 'BASEAA'"; "the task is COMPLETED although the effect was applied twice" | 0 | fixed |
| 10 | 3 | "contradictory active beliefs … is achievable / is not permitted by current policy"; "`prefer` guidance survives a later verified failure"; permission belief | 3 | identical |
| 11 (false success) | 1 | "`prefer` guidance from an episode with no verified step" | 1 | identical |
| 11 (false failure) | 8 | "memory guidance silently skipped required work: 0 executions"; unfounded "achievable"; episode `completed`; `prefer`; stale `avoid` | 3 | 0 executions; negative guidance not retired |
| 12 | 11 | later attempt skipped; unfounded "achievable"; contradiction; permission belief; stale `avoid`; "after correction the next goal was still skipped: 0 executions" | 6 | later attempt skipped; goal blocked; permission belief; "task=completed goal=blocked" for the next goal |

### 5.3 Controls that pass on every tree (10 tests)

They show what correct behaviour looks like today, and they localise the defects:

* with memory off, a missing required file fails the task and nothing is skipped (cases 1, 2);
* a policy denial stops the write (case 4); an execution failure fails the task (case 5);
* a task interrupted before dispatch stays NOT_RUN and really executes on resume (case 8);
* with memory off, both conflicting observations are reported faithfully (case 10), the read of a
  missing file is really attempted (case 11), and once the resource exists the same goal succeeds
  (case 12) — the engine needs no correction there; the stored knowledge is what breaks the
  memory-on run.

### 5.4 Before-and-after that already exists inside the 851b650e line

| measurement | `main` | `9589780` | PR #30 |
|---|---|---|---|
| Round 1 gate (21 tests), gate mode | 20 failed / 1 passed | 10 failed / 11 passed | **6 failed / 15 passed** |
| contract gate (29 tests), gate mode | 19 failed | 15 failed | 15 failed |
| violated clauses | 92 | 78 | **40** |
| probe `skip_chain` / `denied_chain` / `approval_denied_chain` | 10 / 7 / 7 | 8 / 6 / 6 | 3 / 2 / 2 |
| probe `http_500` / `crash_append` / `non_finite` / `payload_swap` | 5 / 3 / 2 / 2 | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 |
| probe `shape_only_read` | 5 | 5 | 5 |
| probe2 `f02_wrong_resource` | 1 | 1 | 1 |
| issue-18 harness (PR #21) | 12 / 12 reproduced | 0 / 12 | 0 / 12 (controls 10 / 10 rejected) |
| full suite | 2054 passed, 2 skipped, 20 xfailed (with the Round 1 gate) | 2574 passed, 3 skipped | 2602 passed, 3 skipped |

PR #30's memory-layer commit `30f0dee` removes the *knowledge* half of the false-success chain for
required steps (episode, reflection, guidance, "achievable" belief) and adds the HTTP-status and
in-doubt fixes. It does not touch the engine's completion rule, so every status-level clause remains
red, and its episode rule is wrong for optional steps.

### 5.5 After — specified, not demonstrated

No production code was changed in this round, so there is no "after" measurement. The round closes
only when all of the following are observed on the integration line:

1. `pytest --runxfail tests/test_canonical_outcome_contract.py` — 29 passed, 0 failed;
2. `pytest --runxfail tests/test_false_success_end_to_end.py` — 21 passed (Round 1 gate, subsumed);
3. **Arion cannot convert unexecuted or unverified work into successful knowledge** — cases 1, 2, 4,
   6, 7, 9, 11 with memory on and off;
4. **corrected knowledge improves future decisions** — case 12's third goal runs and completes, and
   case 11 (false failure) retires the stale guidance;
5. **the authorization system is intact** — `tests/test_approval.py`, `tests/test_approval_expiry.py`,
   `tests/test_write_authorization.py`, `tests/test_append_authorization.py`,
   `tests/test_url_boundary.py` and the case-4 tests stay green, and no test is weakened;
6. the full suite is green.

---

## 6. Code locations requiring correction

Line numbers are for `main` `8e490ef` unless a PR #30 line is given. "Smallest correction" is a
recommendation for an assigned implementation task — nothing here was changed.

| # | defect | location (`main`) | PR #30 | smallest correction | pinned by |
|---|---|---|---|---|---|
| 1 | a task with required work skipped is COMPLETED | `orchestration/engine.py:3002–3003`, `3652–3653` | `engine.py:3490`, `4143` | replace "no PENDING step" with P1 ∧ P2 at both sites; keep the `skipped` count for the report | c01, c02, c02-dep, c04, c11, c12 |
| 2 | a SKIPPED prerequisite releases its dependent | `engine.py:4106–4116` | `engine.py:4605–4615` | a skipped prerequisite does not satisfy a required dependent unless the plan marks it optional | c02-dep |
| 3 | no optional-step concept | `state/models.py:96–170` (`PlanStep`) | same | add `optional: bool = False`, serialized, `from_dict`-tolerant; include it in `required(task)` | c03, c03-off |
| 4 | absent evidence resolves to a shape check | `engine.py:5000–5068`; `capabilities/registry.py:393`, `453` | same + `http_status_ok` | absent evidence → UNVERIFIABLE (fail closed); classify `non_empty` / `schema_keys` as shape-only | c07, c07-off |
| 5 | verification trusts shape and self-report | `engine.py:5073–5113` | `engine.py:5693` adds `http_status_ok` | adopt `http_status_ok`; back `write_verified` / `append_verified` with an independent observation | c06, c06-off, c07 ×2 |
| 6 | a denial is not a step outcome and becomes a skip | `engine.py:1348`, `2412–2617`, `4384`, `4487–4511`; `memory/guidance.py:193–215`, `462–463` | same | record DENIED on the step; a denial never yields a SKIPPED step | c04 |
| 7 | episode outcome from task status | `memory/lifecycle.py:26–44`, `51–125` | `lifecycle.py:26–75` | derive from canonical outcomes; required/optional aware; add an explicit `achieved` field or new outcomes (interface decision) | c01–c04, c07, c11, c12 |
| 8 | guidance promotes unverified success | `memory/guidance.py:242–262` | `guidance.py:181–262` | `prefer` only when K1–K3 hold | c01, c02, c04, c06, c07 ×2, c11 |
| 9 | reflection claims verification | `memory/reflector.py:47–99` (68) | `reflector.py:57–59` | text from canonical outcomes | c01–c04, c07 |
| 10 | any failure mints a permission belief | `cognition/deriver.py:62–94` (72–77) | `deriver.py:79–86` (guard for "achievable" only) | authorization belief only with a denial record; execution failure → "fails (category)" | c05, c10, c12 |
| 11 | contradictory beliefs coexist | `cognition/deriver.py:97–102`; `cognition/store.py:171–172` | same | key beliefs by subject + predicate; supersede on better evidence | c10, c11, c12 |
| 12 | guidance silently skips goal-named required work and is never retired | `memory/guidance.py:303–463` (462–463); `memory/retrieval.py` | `guidance.py:316–330`, `405`, `498–512` | K5: attempt the named work; retire contradicted guidance | c11, c12 |
| 13 | in-doubt mutation replayed | `engine.py:2905–2925`, `4796–4825`, `4890–4995` (no write-ahead intent) | fixed by `state/intents.py` + `mutation_intents` | adopt the journal; add the IN_DOUBT outcome | c09, c09-off |
| 14 | goal blocked on any skip | — | `cognition/progress.py` Rules 8/9b; `engine.py:2391` | block only on unachieved **required** steps; keep ACTIVE otherwise | c03 |
| 15 | stale approvals never expire | `engine.py:1629` (`expire_stale_approvals`, no production caller) | same | call it from the run loop, or record that expiry is operator-driven | Round 1 §8; no contract test |

---

## 7. Interface conflicts with other agent branches

Full extraction: `docs/canonical-outcome-truth/interface-dependency-map.md`
(`scripts/interface_map.py` → `results/interface_dependencies.json`).

| # | conflict | evidence | decision needed |
|---|---|---|---|
| C1 | **Episode-outcome contract.** PR #30 makes any skipped/unverifiable step turn the episode into `failed`; PR #29's and Agent 4's gates assert the pre-#30 contract. | PR #29 `test_false_success_regression.py` 4F/5P on `main` → 3F/6P on PR #30 (`test_all_skipped_never_mints_prefer_guidance`, `test_all_skipped_reflection_never_claims_success`, `test_partial_skip_prefer_names_only_the_executed_success`); Agent 4 `test_unverifiable_steps_are_recorded_faithfully_in_the_episode` expects `completed` | one episode contract: required/optional aware (§3.8); update both gates |
| C2 | **Same files edited twice.** `memory/guidance.py` and `memory/reflector.py` are changed by PR #29 **and** PR #30. | overlap matrix in the dependency map | sequence #29 after the contract, or rebase one |
| C3 | **Three knowledge-promotion predicates.** engine/deriver (main, PR #30), Agent 12's `MemoryPromotionGate` / `EvidenceLedger` (`EvidenceTrustTier`, `PromotionDecision`, `GroundingStatus`), and §3. Agent 12's gate imports `arion.collaboration` and cannot run on any other tree. | cross-gate matrix: Agent 12 collection error on `main` and PR #30 | §3 is the contract; Agent 12's gate must consume canonical outcomes and never promote UNVERIFIABLE |
| C4 | **Verification vocabulary.** PR #30 adds `http_status_ok` (registry, planner, engine, `state/models.py:91`); §2.3 reclassifies `non_empty` / `schema_keys` / absent as non-authoritative. | PR #30 modifies `tests/test_verification_authority.py`; Agent 10's gate keeps "step without declared evidence counted as verified" red on every tree | adopt the closed vocabulary + UNVERIFIABLE; update the verification-authority tests once |
| C5 | **`PlanStep` shape.** The contract needs `optional`; PR #30's plan schema, validator and `goal_coverage` and Agent 12's `PlanStep` construction must accept it. | dependency map: `intelligence/{plan_schema,plan_validator,goal_coverage}.py`, `collaboration/{benchmarks,delegation}.py` | add the field once, in `state/models.py`, with a default |
| C6 | **Event kinds.** PR #30 adds `goal.work_skipped` (109 kinds vs 108). The contract may need `step.outcome` / `task.partial`. | `observability/events.py` diff | additive only; one registry owner |
| C7 | **Schema.** `mutation_intents` (+ index, + `recovery_id` column) comes from PR #25 and is carried by #27 and #30; PR #29 adds no schema. | `state/store.py` diff (3 statements) | the in-doubt journal is a prerequisite of IN_DOUBT; land it first |
| C8 | **In-doubt fix missing on five tips.** PR #29, #28, Agent 4, Agent 10, Agent 12 are based on `main` and lack both the journal and `http_status_ok`. | contract matrix: c06, c09 fail there | they cannot be integration bases before #25 / 851b650e |
| C9 | **Six gates, six contracts.** Each branch adds its own false-success test file; run together on one tree they contradict each other. | cross-gate matrix (Round 2.1 survey) | one gate: `tests/test_canonical_outcome_contract.py`; the others are reconciled or retired |

---

## 8. Integration sequence preserving existing security boundaries

Nothing below is started here. Each step is one reviewed change with its own gate; a step may not
begin until the previous step's gate is green.

| step | change | surface | gate (must be green) |
|---|---|---|---|
| **S0** | adopt this contract and the gate; record decisions D1–D5 (§9) | docs + `tests/test_canonical_outcome_contract.py` | the red list is the backlog |
| **S1** | **outcome truth in the engine**: `PlanStep.optional`; canonical step outcome; P1 ∧ P2 at both completion sites; SKIPPED no longer releases a required dependent; DENIED as a step outcome; IN_DOUBT via the PR #25/#30 intent journal | `state/models.py`, `orchestration/engine.py`, `state/intents.py`, `state/store.py` | c01, c02, c02-dep, c04, c08, c09 (+ memory-off variants) |
| **S2** | **verification authority**: absent evidence → UNVERIFIABLE; `non_empty` / `schema_keys` are shape-only; adopt `http_status_ok`; mutation verification by independent observation | `capabilities/registry.py`, `orchestration/engine.py`, `capabilities/http.py` | c06, c07 ×2 (+ memory-off) |
| **S3** | **knowledge promotion**: episode outcome from canonical outcomes; `prefer` only under K1–K3; authorization vs execution beliefs; supersession by subject + predicate; guidance retirement; K5 | `memory/{lifecycle,guidance,reflector,models}.py`, `cognition/{deriver,store}.py`, `memory/retrieval.py` | c03, c05, c10, c11 ×2, c12 |
| **S4** | **partial completion and optional steps** in reporting and goal status | `cognition/progress.py`, engine reporting | c02, c03 |
| **S5** | **planning**: plan schema requires an explicit verification per step (or `none` → UNVERIFIABLE); planners pass the goal description; negative guidance re-validation / expiry | `intelligence/{plan_schema,plan_validator,planner,model_planner}.py` | c11, c12 + model-planner tests |
| **S6** | **memory repair**: mark episodes that fail K2 as `unverified`; retire contradicted guidance | migration / repair job | c11 |
| **S7** | **branch integration** in dependency order: #25 → 851b650e fixes (F01–F12 except F03) → S1–S6 → #29 (unwired resource layer) → Agent 12 (opt-in, off by default) | see the dependency map | full suite + both gates |

**Security invariants — every step must keep them, and each has a test:**

* **I1** the shipped policy still allows only `filesystem:read` and `git:read`; no new scope, no new
  capability, no new boundary;
* **I2** a policy, boundary, risk or approval refusal still stops the step before execution and is
  recorded as a denial; it never becomes SKIPPED or an execution failure;
* **I3** approval requests and their resolution are unchanged (`PendingApprovalHandler` by default,
  `resolve_approval_request`);
* **I4** mutation containment (locks, recovery fence, intent journal) is preserved or extended, never
  relaxed; an in-doubt mutation is never repeated automatically;
* **I5** memory and cognition stay advisory: they cannot authorize, widen scope or bypass approval;
* **I6** audit events stay content-free; new event kinds are additive and registered;
* **I7** fail closed: unknown policy, unknown taxonomy or missing evidence → refuse or UNVERIFIABLE,
  never success.

The order matters: engine truth before memory truth (memory reads the engine's outcomes);
verification authority before promotion (promotion depends on what counts as verified); the
optional-step rule before the episode contract is frozen (so PR #29's and Agent 4's gates are
updated once, against the final contract).

---

## 9. Remaining unverified assumptions

**Decisions this contract needs from the owner (the gate encodes my recommendation):**

* **D1** *Optional steps* — an explicitly optional step never blocks completion; its failure or skip
  is recorded and never promoted. Alternative: optional steps may block.
* **D2** *Negative guidance vs a goal-named required step* — guidance may never silently skip a step
  the goal names (K5). Alternative: it may suppress the attempt, provided the task is reported as not
  achieved and the guidance expires.
* **D3** *Partial completion* — introduce a reported PARTIAL state, or report FAILED with a canonical
  reason. This changes `TaskStatus` and the episode contract.
* **D4** *Episode contract* — add an `achieved` field (and keep `outcome`), or add new outcome values
  (`partial`, `unverifiable`, `in_doubt`). PR #29's and Agent 4's gates depend on the answer.
* **D5** *Expiry of negative guidance* — should `avoid` guidance from an execution failure expire, and
  after how long? (PR #30 self-declares that denial `avoid` never expires.)

**Assumptions I could not verify:**

* **A1** The "after" state is not demonstrated (§5.5); the freeze forbids production changes.
* **A2** *Independent mutation verification* is specified (§2.3) but not designed: who reads back,
  under which boundary, how a non-filesystem mutation is verified, and how to avoid a second
  mutation. `write_verified` / `append_verified` currently trust the executor.
* **A3** The gate drives the deterministic planner (a test-only subclass that applies the production
  guidance transform) and the offline reflector. The live-model planner, model reflector and
  provider router are not exercised — no provider is available. Model plans may omit verification or
  mark steps optional; S5 must enforce the contract in the plan schema.
* **A4** Crash tests simulate lease expiry by advancing the clock; real lease TTLs and wall-clock
  thresholds are not exercised. PR #30 self-declares an inode-reuse window (R4).
* **A5** The memory-off variants of cases 1–3 cannot exercise skipping (no guidance without memory)
  and case 11 cannot preload a false episode (no store); they are controls, not duplicates.
* **A6** F05 / F06 symlink cases cannot run on this platform (`tests/test_capabilities.py:53`).
* **A7** Full suites are green on every tip measured: `main` + Round 1 gate, PR #25, PR #27,
  `9589780` (Round 1); PR #30 (2602), PR #29 (2192), PR #28 (2056), Agent 4 (2058), Agent 10 (2056),
  Agent 12 (2070) this round — see the re-audit annex. Two tests are load-sensitive on this 2-vCPU
  box and pass in isolation.
* **A8** Cross-branch gate results reflect each branch's own expectations; a failure on another
  branch can be an intentional contract difference (C1) rather than a defect. Not confirmed with the
  branch owners.
* **A9** The contract assumes one episode per task and one reflection per episode (existing
  invariants). A future design with several attempts per task needs an attempt dimension in K1–K3.
* **A10** Supersession by subject + predicate needs a schema/index change in `cognition/store.py`;
  its concurrent-writer behaviour was not tested here.

---

## Appendix A — reproduction

```bash
# 1. the gate on the working tree (baseline = main 8e490ef)
pytest tests/test_canonical_outcome_contract.py              # 10 passed, 19 xfailed
pytest --runxfail tests/test_canonical_outcome_contract.py   # 10 passed, 19 failed

# 2. every candidate (read-only git-archive extracts under /tmp/arion_wt)
PYTEST_PYTHON=/tmp/arion_pytest_venv/bin/python \
  python docs/canonical-outcome-truth/scripts/contract_probe.py

# 3. Agent-20 dependency extraction (git only, no checkout)
python docs/canonical-outcome-truth/scripts/interface_map.py
```

| file | content |
|---|---|
| `results/contract_<tree>.json` | per test: status in both modes, every violated clause, duration |
| `results/contract_matrix.md` | gate-mode matrix, 29 tests × 11 trees |
| `results/interface_dependencies.json` | changed files, imports, changed definitions, overlaps, schema and event deltas |
| `docs/central-integration-audit/results/indep_pr30.json`, `indep2_pr30.json`, `audit_pr30.json`, `audit_issue18_controls_pr30.txt` | Round 1 probes and the issue-18 harness re-run on PR #30 |
