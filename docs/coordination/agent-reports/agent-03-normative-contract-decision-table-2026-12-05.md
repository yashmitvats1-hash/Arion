# Agent 3 — Normative outcome / memory-promotion contract and decision table (implementation-independent)

## Identity

| Field | Value |
| --- | --- |
| Agent | 3 — outcome and memory-promotion contract authority |
| Date | 2026-12-05 |
| Branch | `arena/b359d664-arion` (base `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`) |
| This document | `docs/coordination/agent-reports/agent-03-normative-contract-decision-table-2026-12-05.md` |
| Report commit | `e8aefe4` (adds this file and everything under `docs/coordination/agent-evidence/agent-03/`); this line is committed on top of it as a child commit |
| Main report | `docs/coordination/agent-reports/agent-03-outcome-memory-promotion-contract.md` (605 lines; implementation-specific) |
| Assignment | Issue #45, Agent 3: "Publish a normative, implementation-independent contract and decision table for task/goal/achievement/memory across required/optional success, skip, failure, denial, unverifiable, RUNNING, and IN_DOUBT. Resolve optional-failure semantics, stored-label trust, C07 verification, C11 poisoned beliefs, and later-success correction (C12/C13/C14). No competing production branch or production edits; Agent 6 implements." |
| Reference implementation measured | `arion/state/outcomes.py` blob `16ff6457a38ff291fa07372e6e9eb77d90c4db0c`, `arion/memory/promotion.py` blob `9909b9ffee7ade9c4ad13583d8f2891d62259099` — both introduced at `0dae803` and unchanged at `4cda5d0` |
| Live refs read | `main` `77dad38`; PR #30 `97d94d2`; PR #31 `4346f1f`; Agent 10 `bdf47f1`; Agent 4 `8625b6d`; Agent 18 `6295643`; Agent 15 `11440a4`; Agent 23 `0534968`; coordination `a4e3fa4` |
| Environment | CPython 3.11.2, pytest 8.4.2, Linux sandbox |
| CI | none. `gh run list` is empty; every number below is a local run and is not CI evidence. |
| Production edits | none |

## 0. Status, and what changed since the main report

This document is the normative contract. It is **implementation-independent**: it fixes the decisions and the facts they may read, not the module layout. It supersedes §1–11 of the main report wherever the two differ. The main report remains the implementation-specific companion (port map, pseudo-diff, incompatible hunks, PR #31 hunk classification, legacy-row rules).

| # | Change | Why | Clause |
| --- | --- | --- | --- |
| D-1 | The persisted `PlanStep.outcome` is no longer read first; it is a cache that may only take away | Agent 10's C1 (critical) is a counterexample to the main report's V-AUTH-5; Issue #45 "not stored labels"; Agent 1's C-13 | V-AUTH-5 |
| D-2 | SUCCEEDED requires an execution record: an attempt, a result, and a step- and attempt-correlated verification verdict | Agent 10's C2; Issue #45 "each required step must have succeeded, have an execution attempt, a result, and correlated verification-passed evidence" | EXEC-1…4 |
| D-3 | A mutating action's policy must be in `ActionSpec.trusted_verification`; the registry-default alternative is recorded but not adopted | Agent 1's C-3 is binding for the port and is narrower than the main report's V-AUTH-3 | V-AUTH-3, V-AUTH-3b |
| D-4 | Conflicting verified observations of one subject are representable and fail closed | Agent 10's C5; Issue #45 lists conflicting observations among this agent's focus areas | OBS-1…4 |
| D-5 | A goal is never completed because a task completed: the goal layer must supply an independent postcondition verdict, whose default is `unknown` | Agent 10's C4; Issue #45 "Persisted task status, completion events, goal status, episode outcome, and memory promotion must agree" | GOAL-9 |
| D-6 | The active view keeps two slots per subject (achievability, permission) and one effective claim; inconclusive newest evidence suspends the claim | Agent 4's R4-P01 (contradictory beliefs both active); Agent 10's recommendation 4 | MEM-5a…e |
| D-7 | A recovery fence never depends on the capability still being registered; an absent spec is unknown, never safe | Agent 10's C7; Issue #45 "Recovery-registry failure must fail closed" | DISPATCH-3, DISPATCH-4 |
| D-8 | A later `run_goal` never starts a task after a non-achieved verdict; the replan budget is in-loop only and is persisted | Agent 1's C-11; Issue #45 "repeated invocations must not manufacture new failed tasks indefinitely" | GOAL-6, GOAL-10 |
| D-9 | An unsettled mutation cannot make an explicitly replay-safe action in doubt | Agent 1's C-7 scopes in-doubt to non-retry-safe work | IN-DOUBT-3 |

The executable form is `docs/coordination/agent-evidence/agent-03/`:

| File | What it is |
| --- | --- |
| `contract_model.py` | pure-Python model: facts in, decisions out; no `arion` import, no I/O; generates the tables |
| `test_contract_model.py` | 27 tests pinning the model's decisions |
| `conformance_reference.py` / `.txt` | the same facts expressed against the reference implementation (`0dae803`); 32 step cases, 112 task rows, 4 fence cases, 7 memory cases |
| `decision_table.md` / `.json` | generated tables (sections 14.1–14.5) |
| `../agent-reports/agent-03-evidence/test_proposal_outcome_contract.py` | the main report's acceptance spec, amended for D-1, D-2, D-3 and D-7 (50 tests) |

## 1. Vocabulary

`StepOutcome ∈ {SUCCEEDED, FAILED, SKIPPED, NOT_RUN, DENIED, UNVERIFIABLE, IN_DOUBT}`

`Achievement ∈ {ACHIEVED, PARTIAL, NOT_ACHIEVED, UNVERIFIED, IN_DOUBT}`

`Episode.outcome ∈ {completed, failed, denied, recovered}` (legacy label; written, never read as authority)

`StepStatus` and `TaskStatus` are lifecycle / coordination labels. `postcondition ∈ {satisfied, unknown, unsatisfied}` is a goal-layer input, not a new `Achievement`. `claim ∈ {prefer, avoid, denied, none}` is a memory-layer value, not a `StepOutcome`.

There is exactly one classifier for steps and tasks and exactly one for memory promotion (Agent 1's C-1). No second module may define these enums or re-derive them.

## 2. Facts the contract may read

| Fact | Durable source |
| --- | --- |
| lifecycle status | `PlanStep.status` |
| attempt count | `PlanStep.attempts` |
| result | `PlanStep.result` (presence, `ok`, integer `status`, top-level `error`) |
| required flag | `PlanStep.required` |
| persisted outcome (cache) | `PlanStep.outcome` |
| verification policy and arguments | `PlanStep.verification` |
| policy authority | the resolver's `(policy, args, authority)`; the registry's `ActionSpec` |
| verification verdict | `verification.passed` / `verification.failed` correlated to the step and the current attempt |
| execution evidence | `capability.executed`, `observation.recorded`, `mutation.*`, `verification.passed/failed` correlated to the step |
| mutation ledger | last `mutation.*` entry for the step; open mutation-intent journal rows |
| denial | `permission.denied`, `approval.denied`, `goal.approval.denied` correlated to the step |
| recovery | `step.recovered` (`decision`), the recovery record |
| replay safety | `ActionSpec` explicit declaration (DISPATCH-2) |
| observation conflict | two verified observations of the same subject that disagree (OBS-3) |
| goal postcondition | the goal layer's independent verdict (GOAL-9) |

What the contract may **not** read as authority: error text, provider text, HTTP body, plan-proposed policy for a mutation, any stored label (`PlanStep.outcome`, `Episode.achievement`, `Episode.outcome`, `verification.outcome`), a retrieval window, or the presence of a verification key without its verdict.

## 3. R-REQ — required work

- **R-REQ-1** `required` is a boolean. Only an explicit `False` makes a step optional. Absent, `null`, `0`, `"false"`, `[]`, `{}` and `1` are all REQUIRED. Never `bool(...)`.
- **R-REQ-2** Write `required` only when it is `False`, so existing required-step snapshots stay byte-identical; read fail-closed; one accessor (`step_is_required`).
- **R-REQ-3** The goal's plan record carries `required` per step; absent means required.
- **R-REQ-4** An external planner's `optional=True` is honoured at the boundary and canonicalized to `required=False` on ingest.

## 4. EXEC — the execution record

- **EXEC-1 (attempt)** An execution attempt is `attempts >= 1` or a correlated execution event for the step.
- **EXEC-2 (result)** The step has a non-null `result`.
- **EXEC-3 (verification verdict)** A durable `verification.passed` or `verification.failed` exists for the step **and the current attempt**. Absent → UNVERIFIABLE. `verification.failed` → FAILED. The classifier must read this fact; it may not assume `passed = True` because the row says SUCCEEDED.
- **EXEC-4** `status == SUCCEEDED` is a lifecycle label, not evidence. Without EXEC-1…3 the outcome is NOT_RUN (no attempt, no result, no event: nothing ran) or UNVERIFIABLE (something ran; success is not established).
- **EXEC-5** A FAILED row needs no execution record to be FAILED; it needs one to be anything else (S-OUT-4).

## 5. V-AUTH — when a step is SUCCEEDED

All of the following hold:

1. **V-AUTH-1 — Known policy.** `policy ∈ {non_empty, schema_keys, write_verified, append_verified, http_status_ok}`. Unknown → UNVERIFIABLE.
2. **V-AUTH-1b — A structural policy that checks nothing fails closed.** `schema_keys` with a missing or empty `keys` list → UNVERIFIABLE, and the plan schema refuses it (Agent 1's C-5).
3. **V-AUTH-2 — No declared failure.** `result` has no `ok` key, or `ok is True`. `ok is False` → FAILED before any shape check, for every capability. Any other `ok` value → UNVERIFIABLE.
4. **V-AUTH-2b — Status guard for any capability.** An integer `status` in the observation outside 200–299 → FAILED under any policy, for any capability (Agent 1's C-4). 200–299 passes this guard; the policy still decides. PR #30's registry precedence is retained: a semantic registry default cannot be weakened or replaced by a plan.
5. **V-AUTH-2c — Error-shaped observation.** A truthy top-level `error` with no `ok is True` → FAILED.
6. **V-AUTH-3 — Author-declared for mutations.** If the action is mutating, the applied policy is listed in `ActionSpec.trusted_verification` (Agent 1's C-3, binding). Read-only actions are not subject to this clause. Check the spec directly: PR #30 writes its `verification_normalized` provenance entry only when the applied policy differs from the requested one.
   - **V-AUTH-3b (not adopted; Agent 1's decision).** The main report's V-AUTH-3 also accepted the policy of `ActionSpec.default_verification`. The two readings agree on every built-in mutating capability (`write.py` declares `("write_verified",)`, `append.py` declares `("append_verified",)`). They differ only for a mutating capability that declares `default_verification` without `trusted_verification`: C-3 → UNVERIFIABLE, V-AUTH-3b → SUCCEEDED when the resolver applied the registry default. This document follows C-3. Adopting V-AUTH-3b later changes no vocabulary and no other clause.
7. **V-AUTH-4 — Authoritative resolution.** The policy's authority is `explicit` or `registry`. `historical_default` → UNVERIFIABLE.
8. **V-AUTH-5 — The persisted label may only take away.**
   - **5a** The outcome is re-derived from the row's own facts. The persisted `PlanStep.outcome` is a cache written by the same classifier.
   - **5b** IN_DOUBT is a floor: if the derivation or the label says IN_DOUBT, the outcome is IN_DOUBT.
   - **5c** If the derivation is SUCCEEDED and the label is any other known value, the outcome is UNVERIFIABLE — the label removes the positive claim and adds no other claim.
   - **5d** A label that would raise a non-success, or re-describe one non-success as another, is ignored.
   - **5e** Every ignored or unknown label is counted in the `task.outcome` detail under `label_conflicts`. A conflict is an integrity violation, not a verdict.
   - **5f** Rationale: a label alone cannot support a specific claim. `denied` needs a denial event (DENY-1), `failed` needs execution evidence (MEM-3), `skipped` and `not_run` assert that nothing ran.
9. **V-AUTH-6 — The last attempt decides.** Earlier attempts stay in the ledger and in the episode; they do not vote.

Evaluation order for a row: IN-DOUBT-3 → EXEC-1/2 → V-AUTH-2 → V-AUTH-2b → V-AUTH-2c → OBS-1 → V-AUTH-1/1b → EXEC-3 → V-AUTH-4 → V-AUTH-3 → SUCCEEDED; then V-AUTH-5.

## 6. DENY — denial authority

- **DENY-1** DENIED only from an audit event of kind `permission.denied`, `approval.denied`, or `goal.approval.denied` correlated to that step (`event.step_id == "step_<i>"` or `detail["step_index"] == i`).
- **DENY-2** Error text is never evidence in either direction: an upstream error containing "not permitted" is FAILED; a real denial with no error text is DENIED.
- **DENY-3** A denial for step *i* never classifies step *j*.
- **DENY-4** Expired approvals (`approval.expired`, `goal.approval.expired`) are NOT_RUN or FAILED, never DENIED.
- **DENY-5** The episode label is `denied` only when a denial is why the task failed.

## 7. S-OUT and IN-DOUBT — the step decision procedure

```
PENDING                                             -> NOT_RUN
RUNNING (at a terminal boundary, or after a crash)
    explicitly replay-safe (DISPATCH-2)             -> NOT_RUN   (re-dispatchable)
    no attempt, no event, no mutation entry         -> NOT_RUN   (never dispatched)
    otherwise                                       -> IN_DOUBT
SKIPPED                                             -> SKIPPED
SUCCEEDED
    ledger unsettled (IN-DOUBT-3)                   -> IN_DOUBT
    no attempt and no result                        -> NOT_RUN       (EXEC-4)
    no attempt record, or no result                 -> UNVERIFIABLE  (EXEC-4)
    ok is False / status outside 200-299 /
      error-shaped                                  -> FAILED        (V-AUTH-2/2b/2c)
    conflicting observations                        -> UNVERIFIABLE  (OBS-1)
    unknown policy, or a policy that checks nothing -> UNVERIFIABLE  (V-AUTH-1/1b)
    verification.failed                             -> FAILED        (EXEC-3)
    no verification verdict                         -> UNVERIFIABLE  (EXEC-3)
    authority not in {explicit, registry}           -> UNVERIFIABLE  (V-AUTH-4)
    mutating and policy not author-declared         -> UNVERIFIABLE  (V-AUTH-3)
    otherwise                                       -> SUCCEEDED
FAILED
    denial event correlated to this step            -> DENIED        (DENY-1)
    ledger unsettled (IN-DOUBT-3)                   -> IN_DOUBT
    step.recovered with decision == in_doubt        -> IN_DOUBT
    no execution evidence, no attempt, no result    -> NOT_RUN       (S-OUT-4)
    otherwise                                       -> FAILED
then apply V-AUTH-5 to the persisted label
```

- **S-OUT-4** Execution evidence is `capability.executed`, `observation.recorded`, `mutation.*`, `verification.passed/failed`, `attempts > 0`, or `result is not None`. A legacy FAILED row with `attempts >= 1` or a stored result stays FAILED.
- **S-OUT-5** A caller that cannot supply the ledger gets status-only classification; it may never be used by the memory layer, and its verdict detail says `evidence: "status_only"`.
- **IN-DOUBT-1** A RUNNING step at a terminal boundary that was dispatched and is not explicitly replay-safe → IN_DOUBT. A RUNNING row behind a settled ledger (the effect is recorded as applied, the row never became terminal) is still IN_DOUBT.
- **IN-DOUBT-2** A RUNNING step that is explicitly replay-safe → NOT_RUN until it runs again.
- **IN-DOUBT-3** The ledger's last entry for the step is `mutation.attempted`, `mutation.requires_recovery` or `mutation.in_doubt`, and the action is not explicitly replay-safe → IN_DOUBT, for any status. `mutation.requires_recovery` is a recovery obligation, not a settlement.
- **IN-DOUBT-4** An in-doubt step yields no memory claim of either polarity and keeps the task non-terminal (TASK-9).

## 8. OBS — conflicting observations

- **OBS-1** When two verified observations of the same subject `capability/action|resource` within a task disagree, the subject is not established: every step whose observation takes part in the conflict has outcome UNVERIFIABLE.
- **OBS-2** A conflicting subject yields no claim of either polarity. It is not a failure and not a denial.
- **OBS-3 (producer)** The port must compare normalized verified observations per subject within the task and supply the fact. If no producer exists, the port's report must say "OBS-1 NOT IMPLEMENTED"; a silent omission is a contract violation. Text is never evidence of a conflict.
- **OBS-4** The fact is per subject, not per task: an unrelated subject's conflict never demotes a step.

## 9. TASK — task verdict and terminal state

- **TASK-1** A plan with no required step is NOT_ACHIEVED.
- **TASK-2** The verdict is computed over REQUIRED steps only: ACHIEVED iff every required step is SUCCEEDED.
- **TASK-3** A skipped, failed, denied, unverified, not-run or in-doubt REQUIRED step is never ACHIEVED, whatever the optional steps did.
- **TASK-4** Precedence when not achieved: any required IN_DOUBT → IN_DOUBT; else any required UNVERIFIABLE → UNVERIFIED; else any **required** step SUCCEEDED → PARTIAL; else NOT_ACHIEVED. An optional success never lifts NOT_ACHIEVED to PARTIAL.
- **TASK-5** Optional steps never change the verdict. They are listed in `optional_not_done`; an optional in-doubt step is also listed in `optional_in_doubt` and keeps its recovery obligation.
- **TASK-6** Exactly one `task.outcome` event per task carries the verdict detail (`achievement`, `achieved`, `reason`, `required_steps`, `outcomes`, `blocking_steps`, `optional_not_done`, `optional_in_doubt`, `label_conflicts`). `task.completed` / `task.failed` carry the same detail. Gates assert semantics, never wording.
- **TASK-7** One predicate site; every completion and failure path routes through it, and every path persists `step.outcome` for every step before memory is recorded.
- **TASK-8** `TaskStatus.COMPLETED` ⟺ ACHIEVED. Every other terminal verdict is `TaskStatus.FAILED` with `task.error = "task not achieved: <reason>"`.
- **TASK-9** A task with an open recovery obligation is not terminal: it stays RUNNING, emits neither `task.completed` nor `task.failed`, and writes no episode. When the obligation is resolved the verdict is recomputed. An optional in-doubt step therefore fences the task and the goal without changing the achievement (F-16).

## 10. GOAL — goal decision

- **GOAL-1 (completion)** A goal is COMPLETED only when every required expected index of the latest plan version is SUCCEEDED in the authoritative task set, no required step has an executed failure, no recovery obligation is open, **and the goal postcondition is satisfied (GOAL-9)**.
- **GOAL-2 (skipped required work)** A required index whose outcome is SKIPPED and never SUCCEEDED puts the goal into a durable BLOCKED state with PR #30's `work_skipped` blocker, regardless of the task row being FAILED.
- **GOAL-3 (replan)** Replan is permitted only for an executed-and-unsuccessful required step (FAILED, UNVERIFIABLE, NOT_RUN), or an unsatisfied postcondition, and only while the budget remains (GOAL-10).
- **GOAL-4 (authorization-denied required work)** A required step refused by an authorization decision blocks the goal durably with `authorization_denied`. Keep `work_skipped` and `authorization_denied` distinct.
- **GOAL-5 (in doubt)** No replan while a recovery obligation is open; blocker `recovery_required`.
- **GOAL-6 (no livelock)** A later `run_goal` after a non-achieved verdict starts no task (Agent 1's C-11; R3-G04). An in-loop replan is not a later `run_goal`.
- **GOAL-7** Expired approvals are not blockers; replan is allowed.
- **GOAL-8** The goal evaluator reads canonical outcomes through the single accessor; it never calls the registry or the ledger, and it never reads a label as authority.
- **GOAL-9 (postcondition)** The goal layer must supply an independent verdict on the goal's expected postcondition, evaluated against observed external state, not against the task's own verdict.
  - `satisfied` → the goal may complete.
  - `unknown` (the default) → `next_action = verify_postcondition`; the goal stays active and does not complete.
  - `unsatisfied` → the task's achievement stands, the goal does not complete; the goal is replanned within the budget and then blocked with `postcondition_unsatisfied`.
  - The producer is Agent 30's independent evaluator (Issue #45). A candidate that completes goals on task completion alone violates this clause and Agent 10's C4.
- **GOAL-10 (bounded replan)** At most `REQUIRED_WORK_BUDGET = 2` consecutive non-success tasks per required index; the count is persisted with the goal so a restart cannot reset it. The budget is a backstop: skipped, denied and in-doubt required work block immediately and never consume it.

## 11. MEM — memory promotion

- **MEM-1 (re-derive)** Achievement is re-derived from the episode's own record for every episode: the recorded plan's `required` flags plus per-step outcomes from the recorded step outcomes and verification verdicts. Stored labels (`achievement`, `outcome`, `verification.outcome`) are never read. A disagreement is recorded as `legacy_revalidation` evidence.
- **MEM-2 (legacy rows)** A row without canonical keys is positive evidence only if all hold: plan non-empty; every required row's status is `succeeded`; `verification.passed` contains every required index; `verification.failed`, `verification.unverifiable`, `failures` and `authorization.denials` are empty; no unknown status string. Otherwise UNVERIFIED.
- **MEM-3 (no execution evidence, no claim)** A negative observation requires a step whose outcome is FAILED. SKIPPED, NOT_RUN, UNVERIFIABLE and IN_DOUBT produce no claim of either polarity.
- **MEM-4 (permission)** A "not permitted" belief requires a denial decision (DENY-1). An approval that was requested, an execution failure, an unreachable target, a skip, a conflicting observation or an in-doubt mutation is an execution fact.
- **MEM-5 (one effective claim per subject, nothing erased)**
  - **5a** Two slots per subject `capability/action|resource`: achievability (`prefer` / `avoid` / `none`) and permission (`denied`). A denial never speaks to achievability; an achievability claim never speaks to permission.
  - **5b** The effective claim is `denied` when the permission slot is set, otherwise the achievability claim. The planner reads one effective claim per subject, so "achievable" and "not permitted" can never be active together.
  - **5c** A later verified success clears an older denial on the same subject: the same subject was just permitted and executed.
  - **5d** The newest evidence decides. Inconclusive newest evidence (`none`) suspends the claim: there is no active claim until a later conclusive observation.
  - **5e** The active view is computed over the complete durable per-subject history or a durable per-subject latest index — never a retrieval window. A tie on `created_at` resolves to the verified `prefer`. A superseded entry leaves the active list only; the episode, its reflection and its outcome stay.
- **MEM-6 (positive)** Positive guidance and achievability beliefs require an ACHIEVED episode.
- **MEM-7 (provenance)** Every promoted belief records outcomes, achievements, verification status and denial episode ids; existing provenance keys are extended, never rewritten.
- **MEM-8 (quarantine)** `guard_beliefs` runs at derivation, at `persist_belief` (write) and at snapshot / strategy selection (read). A belief that fails the guard is quarantined — kept in history, marked superseded/inactive — never deleted (Agent 1's C-14).
- **MEM-9 (no fallback promotion)** No resource fallback may promote an unexecuted step. A step whose outcome is NOT_RUN teaches nothing, whatever resource was substituted.
- **MEM-10 (scope of a positive lesson)** A positive lesson must name the required work it is evidence for. An optional failure is recorded in the episode's failures and in `optional_not_done`, and the lesson must not read as an unqualified "the goal is achievable" (Agent 10's C8 wording caveat).
- **MEM-11 (legacy revalidation is an input)** A legacy-row revalidation helper may be ported as an input to MEM-1. Its "canonical episodes are trusted" short-circuit must be removed (Agent 1's C-15).

## 12. DISPATCH and RECOVER — interrupted steps

- **DISPATCH-1 (durable dispatch record)** Before `capability.execute`, persist the task row with `step.status = RUNNING` for every action that is not explicitly replay-safe. If the save fails, do not execute.
- **DISPATCH-2 (explicit declaration)** `explicitly_replay_safe(spec) = declared ∧ retry_safe is True ∧ idempotent is True ∧ side_effects ∈ {none, read_only}`. Undeclared is unknown, and unknown is fenced.
- **DISPATCH-3 (the fence does not depend on the registry)** The set of steps a resume must never dispatch again is derived from the ledger, the journal and the recovery records alone. An absent, unreadable or unregistered `ActionSpec` is UNKNOWN and therefore fenced; the fence may not be computed by looking the capability up.
- **DISPATCH-4 (recovery-registry failure fails closed)** If the recovery registry or the journal cannot be read, recovery refuses to dispatch anything and records the failure. A read error is never evidence that nothing is in doubt.
- **RECOVER-1** On resume, every durably RUNNING step is resolved: explicitly replay-safe → PENDING, attempt refunded, `step.recovered(decision=retry)`; anything else, including an unknown capability → durable failure with `outcome = in_doubt`, `step.recovered(decision=in_doubt)` and a recovery record. Recovery executes nothing and never advances a task to success.
- **RECOVER-2** `step.recovered(decision=in_doubt)` is itself durable evidence of IN_DOUBT (IN-DOUBT-3, V-AUTH-5b), so a caller that does not persist the label still classifies the step as in doubt.

## 13. EVT — audit events

`task.outcome`, `step.recovered`, `verification.unverifiable`, `mutation.in_doubt`, `planning.guidance.refused` and `belief.superseded` are added to the closed `EVENT_KINDS` tuple before anything emits them (Agent 1's C-17). `goal.work_skipped` and `goal.blocked` stay. Gates assert the semantics of an event's detail, never its name or wording.

## 14. Decision tables

Generated by `contract_model.py`; the copy below is the output of the command in section 19 at the blobs named in the Identity table. `label_conflicts` is empty for every nominal row.

### 14.1 Task / goal / achievement / memory

Goal columns assume the goal postcondition is `satisfied`; see section 4.

| required | optional | step outcomes | achievement | task status | completion event | goal next_action | goal state | blocker | episode label | memory + / - / permission |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| R1 all required succeeded | O0 no optional step | 0:succeeded | achieved | completed | task.completed | complete | completed | - | completed | +1 / -0 / p0 |
| R1 all required succeeded | O1 optional succeeded | 0:succeeded, 100:succeeded | achieved | completed | task.completed | complete | completed | - | completed | +1 / -0 / p0 |
| R1 all required succeeded | O2 optional skipped | 0:succeeded, 100:skipped | achieved | completed | task.completed | complete | completed | - | completed | +1 / -0 / p0 |
| R1 all required succeeded | O3 optional failed | 0:succeeded, 100:failed | achieved | completed | task.completed | complete | completed | - | completed | +1 / -1 / p0 |
| R1 all required succeeded | O4 optional denied | 0:succeeded, 100:denied | achieved | completed | task.completed | complete | completed | - | completed | +1 / -0 / p0 |
| R1 all required succeeded | O5 optional unverifiable | 0:succeeded, 100:unverifiable | achieved | completed | task.completed | complete | completed | - | completed | +1 / -0 / p0 |
| R1 all required succeeded | O6 optional in doubt | 0:succeeded, 100:in_doubt | achieved | fenced | - | recovery_required | blocked | recovery_required | - | +0 / -0 / p0 |
| R1 all required succeeded | O7 optional running (undeclared) | 0:succeeded, 100:in_doubt | achieved | fenced | - | recovery_required | blocked | recovery_required | - | +0 / -0 / p0 |
| R2 required succeeded + failed | O0 no optional step | 0:succeeded, 1:failed | partial | failed | task.failed | replan | active | - | failed | +0 / -1 / p0 |
| R2 required succeeded + failed | O1 optional succeeded | 0:succeeded, 1:failed, 100:succeeded | partial | failed | task.failed | replan | active | - | failed | +0 / -1 / p0 |
| R2 required succeeded + failed | O2 optional skipped | 0:succeeded, 1:failed, 100:skipped | partial | failed | task.failed | replan | active | - | failed | +0 / -1 / p0 |
| R2 required succeeded + failed | O3 optional failed | 0:succeeded, 1:failed, 100:failed | partial | failed | task.failed | replan | active | - | failed | +0 / -2 / p0 |
| R2 required succeeded + failed | O4 optional denied | 0:succeeded, 1:failed, 100:denied | partial | failed | task.failed | replan | active | - | failed | +0 / -1 / p0 |
| R2 required succeeded + failed | O5 optional unverifiable | 0:succeeded, 1:failed, 100:unverifiable | partial | failed | task.failed | replan | active | - | failed | +0 / -1 / p0 |
| R2 required succeeded + failed | O6 optional in doubt | 0:succeeded, 1:failed, 100:in_doubt | partial | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -1 / p0 |
| R2 required succeeded + failed | O7 optional running (undeclared) | 0:succeeded, 1:failed, 100:in_doubt | partial | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -1 / p0 |
| R3 required succeeded + skipped | O0 no optional step | 0:succeeded, 1:skipped | partial | failed | task.failed | skipped_work | blocked | work_skipped | failed | +0 / -0 / p0 |
| R3 required succeeded + skipped | O1 optional succeeded | 0:succeeded, 1:skipped, 100:succeeded | partial | failed | task.failed | skipped_work | blocked | work_skipped | failed | +0 / -0 / p0 |
| R3 required succeeded + skipped | O2 optional skipped | 0:succeeded, 1:skipped, 100:skipped | partial | failed | task.failed | skipped_work | blocked | work_skipped | failed | +0 / -0 / p0 |
| R3 required succeeded + skipped | O3 optional failed | 0:succeeded, 1:skipped, 100:failed | partial | failed | task.failed | skipped_work | blocked | work_skipped | failed | +0 / -1 / p0 |
| R3 required succeeded + skipped | O4 optional denied | 0:succeeded, 1:skipped, 100:denied | partial | failed | task.failed | skipped_work | blocked | work_skipped | failed | +0 / -0 / p0 |
| R3 required succeeded + skipped | O5 optional unverifiable | 0:succeeded, 1:skipped, 100:unverifiable | partial | failed | task.failed | skipped_work | blocked | work_skipped | failed | +0 / -0 / p0 |
| R3 required succeeded + skipped | O6 optional in doubt | 0:succeeded, 1:skipped, 100:in_doubt | partial | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -0 / p0 |
| R3 required succeeded + skipped | O7 optional running (undeclared) | 0:succeeded, 1:skipped, 100:in_doubt | partial | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -0 / p0 |
| R4 required failed | O0 no optional step | 0:failed | not_achieved | failed | task.failed | replan | active | - | failed | +0 / -1 / p0 |
| R4 required failed | O1 optional succeeded | 0:failed, 100:succeeded | not_achieved | failed | task.failed | replan | active | - | failed | +0 / -1 / p0 |
| R4 required failed | O2 optional skipped | 0:failed, 100:skipped | not_achieved | failed | task.failed | replan | active | - | failed | +0 / -1 / p0 |
| R4 required failed | O3 optional failed | 0:failed, 100:failed | not_achieved | failed | task.failed | replan | active | - | failed | +0 / -2 / p0 |
| R4 required failed | O4 optional denied | 0:failed, 100:denied | not_achieved | failed | task.failed | replan | active | - | failed | +0 / -1 / p0 |
| R4 required failed | O5 optional unverifiable | 0:failed, 100:unverifiable | not_achieved | failed | task.failed | replan | active | - | failed | +0 / -1 / p0 |
| R4 required failed | O6 optional in doubt | 0:failed, 100:in_doubt | not_achieved | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -1 / p0 |
| R4 required failed | O7 optional running (undeclared) | 0:failed, 100:in_doubt | not_achieved | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -1 / p0 |
| R5 required skipped | O0 no optional step | 0:skipped | not_achieved | failed | task.failed | skipped_work | blocked | work_skipped | failed | +0 / -0 / p0 |
| R5 required skipped | O1 optional succeeded | 0:skipped, 100:succeeded | not_achieved | failed | task.failed | skipped_work | blocked | work_skipped | failed | +0 / -0 / p0 |
| R5 required skipped | O2 optional skipped | 0:skipped, 100:skipped | not_achieved | failed | task.failed | skipped_work | blocked | work_skipped | failed | +0 / -0 / p0 |
| R5 required skipped | O3 optional failed | 0:skipped, 100:failed | not_achieved | failed | task.failed | skipped_work | blocked | work_skipped | failed | +0 / -1 / p0 |
| R5 required skipped | O4 optional denied | 0:skipped, 100:denied | not_achieved | failed | task.failed | skipped_work | blocked | work_skipped | failed | +0 / -0 / p0 |
| R5 required skipped | O5 optional unverifiable | 0:skipped, 100:unverifiable | not_achieved | failed | task.failed | skipped_work | blocked | work_skipped | failed | +0 / -0 / p0 |
| R5 required skipped | O6 optional in doubt | 0:skipped, 100:in_doubt | not_achieved | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -0 / p0 |
| R5 required skipped | O7 optional running (undeclared) | 0:skipped, 100:in_doubt | not_achieved | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -0 / p0 |
| R6 required denied | O0 no optional step | 0:denied | not_achieved | failed | task.failed | authorization_denied | blocked | authorization_denied | denied | +0 / -0 / p1 |
| R6 required denied | O1 optional succeeded | 0:denied, 100:succeeded | not_achieved | failed | task.failed | authorization_denied | blocked | authorization_denied | denied | +0 / -0 / p1 |
| R6 required denied | O2 optional skipped | 0:denied, 100:skipped | not_achieved | failed | task.failed | authorization_denied | blocked | authorization_denied | denied | +0 / -0 / p1 |
| R6 required denied | O3 optional failed | 0:denied, 100:failed | not_achieved | failed | task.failed | authorization_denied | blocked | authorization_denied | denied | +0 / -1 / p1 |
| R6 required denied | O4 optional denied | 0:denied, 100:denied | not_achieved | failed | task.failed | authorization_denied | blocked | authorization_denied | denied | +0 / -0 / p1 |
| R6 required denied | O5 optional unverifiable | 0:denied, 100:unverifiable | not_achieved | failed | task.failed | authorization_denied | blocked | authorization_denied | denied | +0 / -0 / p1 |
| R6 required denied | O6 optional in doubt | 0:denied, 100:in_doubt | not_achieved | failed | task.failed | recovery_required | blocked | recovery_required | denied | +0 / -0 / p1 |
| R6 required denied | O7 optional running (undeclared) | 0:denied, 100:in_doubt | not_achieved | failed | task.failed | recovery_required | blocked | recovery_required | denied | +0 / -0 / p1 |
| R7 required succeeded + unverifiable | O0 no optional step | 0:succeeded, 1:unverifiable | unverified | failed | task.failed | replan | active | - | failed | +0 / -0 / p0 |
| R7 required succeeded + unverifiable | O1 optional succeeded | 0:succeeded, 1:unverifiable, 100:succeeded | unverified | failed | task.failed | replan | active | - | failed | +0 / -0 / p0 |
| R7 required succeeded + unverifiable | O2 optional skipped | 0:succeeded, 1:unverifiable, 100:skipped | unverified | failed | task.failed | replan | active | - | failed | +0 / -0 / p0 |
| R7 required succeeded + unverifiable | O3 optional failed | 0:succeeded, 1:unverifiable, 100:failed | unverified | failed | task.failed | replan | active | - | failed | +0 / -1 / p0 |
| R7 required succeeded + unverifiable | O4 optional denied | 0:succeeded, 1:unverifiable, 100:denied | unverified | failed | task.failed | replan | active | - | failed | +0 / -0 / p0 |
| R7 required succeeded + unverifiable | O5 optional unverifiable | 0:succeeded, 1:unverifiable, 100:unverifiable | unverified | failed | task.failed | replan | active | - | failed | +0 / -0 / p0 |
| R7 required succeeded + unverifiable | O6 optional in doubt | 0:succeeded, 1:unverifiable, 100:in_doubt | unverified | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -0 / p0 |
| R7 required succeeded + unverifiable | O7 optional running (undeclared) | 0:succeeded, 1:unverifiable, 100:in_doubt | unverified | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -0 / p0 |
| R8 required not run | O0 no optional step | 0:not_run | not_achieved | failed | task.failed | replan | active | - | failed | +0 / -0 / p0 |
| R8 required not run | O1 optional succeeded | 0:not_run, 100:succeeded | not_achieved | failed | task.failed | replan | active | - | failed | +0 / -0 / p0 |
| R8 required not run | O2 optional skipped | 0:not_run, 100:skipped | not_achieved | failed | task.failed | replan | active | - | failed | +0 / -0 / p0 |
| R8 required not run | O3 optional failed | 0:not_run, 100:failed | not_achieved | failed | task.failed | replan | active | - | failed | +0 / -1 / p0 |
| R8 required not run | O4 optional denied | 0:not_run, 100:denied | not_achieved | failed | task.failed | replan | active | - | failed | +0 / -0 / p0 |
| R8 required not run | O5 optional unverifiable | 0:not_run, 100:unverifiable | not_achieved | failed | task.failed | replan | active | - | failed | +0 / -0 / p0 |
| R8 required not run | O6 optional in doubt | 0:not_run, 100:in_doubt | not_achieved | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -0 / p0 |
| R8 required not run | O7 optional running (undeclared) | 0:not_run, 100:in_doubt | not_achieved | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -0 / p0 |
| R9 required in doubt | O0 no optional step | 0:in_doubt | in_doubt | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -0 / p0 |
| R9 required in doubt | O1 optional succeeded | 0:in_doubt, 100:succeeded | in_doubt | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -0 / p0 |
| R9 required in doubt | O2 optional skipped | 0:in_doubt, 100:skipped | in_doubt | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -0 / p0 |
| R9 required in doubt | O3 optional failed | 0:in_doubt, 100:failed | in_doubt | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -1 / p0 |
| R9 required in doubt | O4 optional denied | 0:in_doubt, 100:denied | in_doubt | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -0 / p0 |
| R9 required in doubt | O5 optional unverifiable | 0:in_doubt, 100:unverifiable | in_doubt | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -0 / p0 |
| R9 required in doubt | O6 optional in doubt | 0:in_doubt, 100:in_doubt | in_doubt | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -0 / p0 |
| R9 required in doubt | O7 optional running (undeclared) | 0:in_doubt, 100:in_doubt | in_doubt | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -0 / p0 |
| R10 required running (undeclared) | O0 no optional step | 0:in_doubt | in_doubt | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -0 / p0 |
| R10 required running (undeclared) | O1 optional succeeded | 0:in_doubt, 100:succeeded | in_doubt | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -0 / p0 |
| R10 required running (undeclared) | O2 optional skipped | 0:in_doubt, 100:skipped | in_doubt | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -0 / p0 |
| R10 required running (undeclared) | O3 optional failed | 0:in_doubt, 100:failed | in_doubt | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -1 / p0 |
| R10 required running (undeclared) | O4 optional denied | 0:in_doubt, 100:denied | in_doubt | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -0 / p0 |
| R10 required running (undeclared) | O5 optional unverifiable | 0:in_doubt, 100:unverifiable | in_doubt | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -0 / p0 |
| R10 required running (undeclared) | O6 optional in doubt | 0:in_doubt, 100:in_doubt | in_doubt | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -0 / p0 |
| R10 required running (undeclared) | O7 optional running (undeclared) | 0:in_doubt, 100:in_doubt | in_doubt | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -0 / p0 |
| R11 required running (declared replay-safe) | O0 no optional step | 0:not_run | not_achieved | failed | task.failed | replan | active | - | failed | +0 / -0 / p0 |
| R11 required running (declared replay-safe) | O1 optional succeeded | 0:not_run, 100:succeeded | not_achieved | failed | task.failed | replan | active | - | failed | +0 / -0 / p0 |
| R11 required running (declared replay-safe) | O2 optional skipped | 0:not_run, 100:skipped | not_achieved | failed | task.failed | replan | active | - | failed | +0 / -0 / p0 |
| R11 required running (declared replay-safe) | O3 optional failed | 0:not_run, 100:failed | not_achieved | failed | task.failed | replan | active | - | failed | +0 / -1 / p0 |
| R11 required running (declared replay-safe) | O4 optional denied | 0:not_run, 100:denied | not_achieved | failed | task.failed | replan | active | - | failed | +0 / -0 / p0 |
| R11 required running (declared replay-safe) | O5 optional unverifiable | 0:not_run, 100:unverifiable | not_achieved | failed | task.failed | replan | active | - | failed | +0 / -0 / p0 |
| R11 required running (declared replay-safe) | O6 optional in doubt | 0:not_run, 100:in_doubt | not_achieved | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -0 / p0 |
| R11 required running (declared replay-safe) | O7 optional running (undeclared) | 0:not_run, 100:in_doubt | not_achieved | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -0 / p0 |
| R12 no required step | O0 no optional step | - | not_achieved | failed | task.failed | replan | active | - | failed | +0 / -0 / p0 |
| R12 no required step | O1 optional succeeded | 100:succeeded | not_achieved | failed | task.failed | replan | active | - | failed | +0 / -0 / p0 |
| R12 no required step | O2 optional skipped | 100:skipped | not_achieved | failed | task.failed | replan | active | - | failed | +0 / -0 / p0 |
| R12 no required step | O3 optional failed | 100:failed | not_achieved | failed | task.failed | replan | active | - | failed | +0 / -1 / p0 |
| R12 no required step | O4 optional denied | 100:denied | not_achieved | failed | task.failed | replan | active | - | failed | +0 / -0 / p0 |
| R12 no required step | O5 optional unverifiable | 100:unverifiable | not_achieved | failed | task.failed | replan | active | - | failed | +0 / -0 / p0 |
| R12 no required step | O6 optional in doubt | 100:in_doubt | not_achieved | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -0 / p0 |
| R12 no required step | O7 optional running (undeclared) | 100:in_doubt | not_achieved | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -0 / p0 |
| R13 required failed + unverifiable | O0 no optional step | 0:failed, 1:unverifiable | unverified | failed | task.failed | replan | active | - | failed | +0 / -1 / p0 |
| R13 required failed + unverifiable | O1 optional succeeded | 0:failed, 1:unverifiable, 100:succeeded | unverified | failed | task.failed | replan | active | - | failed | +0 / -1 / p0 |
| R13 required failed + unverifiable | O2 optional skipped | 0:failed, 1:unverifiable, 100:skipped | unverified | failed | task.failed | replan | active | - | failed | +0 / -1 / p0 |
| R13 required failed + unverifiable | O3 optional failed | 0:failed, 1:unverifiable, 100:failed | unverified | failed | task.failed | replan | active | - | failed | +0 / -2 / p0 |
| R13 required failed + unverifiable | O4 optional denied | 0:failed, 1:unverifiable, 100:denied | unverified | failed | task.failed | replan | active | - | failed | +0 / -1 / p0 |
| R13 required failed + unverifiable | O5 optional unverifiable | 0:failed, 1:unverifiable, 100:unverifiable | unverified | failed | task.failed | replan | active | - | failed | +0 / -1 / p0 |
| R13 required failed + unverifiable | O6 optional in doubt | 0:failed, 1:unverifiable, 100:in_doubt | unverified | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -1 / p0 |
| R13 required failed + unverifiable | O7 optional running (undeclared) | 0:failed, 1:unverifiable, 100:in_doubt | unverified | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -1 / p0 |
| R14 required succeeded + in doubt | O0 no optional step | 0:succeeded, 1:in_doubt | in_doubt | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -0 / p0 |
| R14 required succeeded + in doubt | O1 optional succeeded | 0:succeeded, 1:in_doubt, 100:succeeded | in_doubt | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -0 / p0 |
| R14 required succeeded + in doubt | O2 optional skipped | 0:succeeded, 1:in_doubt, 100:skipped | in_doubt | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -0 / p0 |
| R14 required succeeded + in doubt | O3 optional failed | 0:succeeded, 1:in_doubt, 100:failed | in_doubt | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -1 / p0 |
| R14 required succeeded + in doubt | O4 optional denied | 0:succeeded, 1:in_doubt, 100:denied | in_doubt | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -0 / p0 |
| R14 required succeeded + in doubt | O5 optional unverifiable | 0:succeeded, 1:in_doubt, 100:unverifiable | in_doubt | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -0 / p0 |
| R14 required succeeded + in doubt | O6 optional in doubt | 0:succeeded, 1:in_doubt, 100:in_doubt | in_doubt | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -0 / p0 |
| R14 required succeeded + in doubt | O7 optional running (undeclared) | 0:succeeded, 1:in_doubt, 100:in_doubt | in_doubt | failed | task.failed | recovery_required | blocked | recovery_required | failed | +0 / -0 / p0 |

### 14.2 Step shapes

| shape | status | attempts | result | execution evidence | verification | last mutation | replay-safe | conflict | outcome |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| succeeded | succeeded | 1 | True | True | True | - | None | False | succeeded |
| failed | failed | 1 | False | True | None | - | None | False | failed |
| skipped | skipped | 0 | False | False | None | - | None | False | skipped |
| not_run | failed | 0 | False | False | None | - | None | False | not_run |
| denied | failed | 0 | False | False | None | - | None | False | denied |
| unverifiable | succeeded | 1 | True | True | True | - | None | False | unverifiable |
| in_doubt | failed | 1 | False | True | None | attempted | None | False | in_doubt |
| running_undeclared | running | 1 | False | False | None | - | None | False | in_doubt |
| running_declared | running | 1 | False | False | None | - | True | False | not_run |
| running_undispatched | running | 0 | False | False | None | - | None | False | not_run |
| conflict | succeeded | 1 | True | True | True | - | None | True | unverifiable |

### 14.3 Bounded policy for unsuccessful required work

| blocking outcome | prior unsuccessful tasks | next_action | goal state | blocker | replan allowed | new task on a later run_goal |
| --- | --- | --- | --- | --- | --- | --- |
| failed | 0 | replan | active | - | True | False |
| failed | 1 | blocked | blocked | required_work_failed | False | False |
| failed | 2 | blocked | blocked | required_work_failed | False | False |
| unverifiable | 0 | replan | active | - | True | False |
| unverifiable | 1 | blocked | blocked | required_work_unverified | False | False |
| unverifiable | 2 | blocked | blocked | required_work_unverified | False | False |
| not_run | 0 | replan | active | - | True | False |
| not_run | 1 | blocked | blocked | required_work_not_executed | False | False |
| not_run | 2 | blocked | blocked | required_work_not_executed | False | False |
| postcondition_unsatisfied | 0 | replan | active | - | True | False |
| postcondition_unsatisfied | 1 | blocked | blocked | postcondition_unsatisfied | False | False |
| postcondition_unsatisfied | 2 | blocked | blocked | postcondition_unsatisfied | False | False |

### 14.4 Goal postcondition (task achieved)

| postcondition | prior unsuccessful tasks | next_action | goal state | blocker | replan allowed | new task on a later run_goal |
| --- | --- | --- | --- | --- | --- | --- |
| satisfied | 0 | complete | completed | - | False | False |
| satisfied | 1 | complete | completed | - | False | False |
| unknown | 0 | verify_postcondition | active | - | False | False |
| unknown | 1 | verify_postcondition | active | - | False | False |
| unsatisfied | 0 | replan | active | - | True | False |
| unsatisfied | 1 | blocked | blocked | postcondition_unsatisfied | False | False |

### 14.5 Later-success correction (active view per subject)

| case | episodes | active claims |
| --- | --- | --- |
| older failure, newer verified success | 2 | filesystem.read/read\|notes.txt -> prefer (achievability=prefer, permission=None, e2) |
| older success, newer failure | 2 | filesystem.read/read\|notes.txt -> avoid (achievability=avoid, permission=None, e2) |
| five newer failures after a success | 6 | filesystem.read/read\|notes.txt -> avoid (achievability=avoid, permission=None, f5) |
| five older failures before a success | 6 | filesystem.read/read\|notes.txt -> prefer (achievability=prefer, permission=None, e6) |
| equal timestamps | 2 | filesystem.read/read\|notes.txt -> prefer (achievability=prefer, permission=None, b) |
| newest evidence inconclusive | 2 | filesystem.read/read\|notes.txt -> no claim (achievability=none, permission=None, e2) |
| denial after a success (permission slot governs) | 2 | filesystem.read/read\|notes.txt -> denied (achievability=prefer, permission=denied, e2) |
| verified success after a denial clears it | 2 | filesystem.read/read\|notes.txt -> prefer (achievability=prefer, permission=None, e2) |
| different subjects do not interact | 2 | filesystem.read/read\|a.txt -> avoid (achievability=avoid, permission=None, e1); filesystem.read/read\|b.txt -> prefer (achievability=prefer, permission=None, e2) |

## 15. Conformance of the reference implementation (`0dae803`)

`conformance_reference.py` expresses every case twice — once as model facts, once as `PlanStep` + events + `ActionSpec` — and compares the verdicts. Full output: `docs/coordination/agent-evidence/agent-03/conformance_reference.txt`.

| Level | Agree | Gaps | Not expressible |
| --- | --- | --- | --- |
| step outcome (32 cases) | 14 | 18 | 2 |
| task verdict (112 rows) | 99 | 13 | 0 |
| verdict aggregation alone (model over the reference's own step outcomes) | 106 | 6 | 0 |
| recovery fence (4 cases) | 3 | 1 | 0 |
| memory promotion (7 cases) | 2 | 4 | 1 |

The reference implementation is **not** the semantic reference. The contract and the model are. This is a correction to the main report's "semantic reference" framing and agrees with Agent 10's verdict.

The port must close:

| # | Gap | Clause |
| --- | --- | --- |
| 1 | `step_outcome` returns the persisted label before looking at the row (3 cases: skipped, failed, no-attempt rows all become SUCCEEDED) | V-AUTH-5 |
| 2 | `step_outcome` assumes `passed = True` for a SUCCEEDED row (5 cases: no attempt, no result, no verification event, `verification.failed`) | EXEC-1…3 |
| 3 | `ok is False`, a non-boolean `ok`, an integer status outside 200–299 and an error-shaped observation are not failure rules outside `http.get` (4 cases) | V-AUTH-2/2b/2c |
| 4 | `schema_keys` with empty `keys` passes | V-AUTH-1b |
| 5 | A RUNNING row is NOT_RUN before the ledger is consulted | IN-DOUBT-1 |
| 6 | `mutation.requires_recovery` is treated as a settlement | IN-DOUBT-3 |
| 7 | `step.recovered(in_doubt)` is not read | RECOVER-2 |
| 8 | A step refused before execution is FAILED, not NOT_RUN | S-OUT-4 |
| 9 | A persisted `failed` label on a succeeded row is honoured as FAILED instead of UNVERIFIABLE | V-AUTH-5c |
| 10 | `evaluate_completion` computes PARTIAL over `outcomes.values()`, so an optional success lifts NOT_ACHIEVED to PARTIAL (6 rows) | TASK-4 |
| 11 | `unsettled_mutations` skips a step whose `ActionSpec` is absent | DISPATCH-3 |
| 12 | `episode_achievement` returns the stored `achievement` label (4 cases) | MEM-1 |
| 13 | No input exists for the resolution authority or for conflicting observations | V-AUTH-4, OBS-3 |
| 14 | No input exists for the goal postcondition | GOAL-9 |

## 16. Mapping to Agent 1's rules C-1…C-17

| Rule | Where | Status |
| --- | --- | --- |
| C-1 one classifier | §1 | confirmed; `arion/state/outcome.py` is not ported |
| C-2 vocabulary | §1 | confirmed, unchanged |
| C-3 SUCCEEDED only with authoritative verification | V-AUTH-1…4, EXEC-1…3 | confirmed and strengthened by EXEC; V-AUTH-3 follows C-3 literally (D-3) |
| C-4 integer status outside 200–299 → FAILED for any capability | V-AUTH-2b | confirmed |
| C-5 `schema_keys` missing/empty → UNVERIFIABLE, plan schema refuses | V-AUTH-1b | confirmed |
| C-6 DENIED only from step-correlated denial events | DENY-1…3 | confirmed |
| C-7 IN_DOUBT only from durable evidence | IN-DOUBT-1…3, RECOVER-2 | confirmed; scoped to non-replay-safe work (D-9) |
| C-8 re-dispatch only on explicit declaration; dispatch record; `step.recovered` | DISPATCH-1, DISPATCH-2, RECOVER-1 | confirmed |
| C-9 COMPLETED only when `evaluate_completion(...).achieved` | TASK-2, TASK-7, TASK-8 | confirmed |
| C-10 `required: bool = True`, legacy row required | R-REQ-1…4 | confirmed |
| C-11 non-achieved task never completes the goal; durable non-success; later `run_goal` creates no task | GOAL-1, GOAL-6, GOAL-10 | confirmed (D-8) |
| C-12 NOT_RUN yields no claim | MEM-3, MEM-9 | confirmed |
| C-13 re-derive for every episode; labels never authority | MEM-1, V-AUTH-5 | confirmed and extended to the step level (D-1) |
| C-14 `guard_beliefs` at derivation, write and read; quarantine | MEM-8 | confirmed |
| C-15 legacy revalidation as input only | MEM-11 | confirmed |
| C-16 later success adds a revision, superseded belief kept | MEM-5c, MEM-5e | confirmed |
| C-17 new `EVENT_KINDS` | §13 | confirmed |

## 17. Agent 10's challenge (PR #48, `bdf47f1`) — disposition

Agent 10 tested the implementation at `f10fda7` because no normative document existed in the repository at the time; its "contract absent" premise is answered by this file. Its 27-row truth table was evaluated against `f10fda7`; the 12 failing rows are the same defects the conformance run reports against the unchanged blobs.

| Agent 10 | Severity | Disposition | Clause |
| --- | --- | --- | --- |
| C1 persisted `PlanStep.outcome` overrides the row | critical | **ACCEPTED** — the main report's V-AUTH-5 was wrong; a label may only take away | V-AUTH-5 |
| C2 success accepted with no attempt, result or verification evidence | high | **ACCEPTED** | EXEC-1…4 |
| C3 poisoned / legacy episode mints positive guidance from a stored label | high | **ACCEPTED** — already strengthened in the Issue #45 addendum; now demonstrated on the reference | MEM-1, MEM-2 |
| C4 goal postconditions are not an input | high | **ACCEPTED as an interface requirement** — the decision rule is normative here; the evaluator is Agent 30's deliverable | GOAL-9 |
| C5 conflicting observations have no representation | high | **ACCEPTED** | OBS-1…4 |
| C6 a stale RUNNING row loses in-doubt | high | **ACCEPTED** — the model already returned IN_DOUBT; the reference is wrong (gap 5) | IN-DOUBT-1 |
| C7 recovery does not fence when the capability is unregistered | high | **ACCEPTED** | DISPATCH-3, DISPATCH-4 |
| C8 optional failure / skip correct at task level (wording caveat) | pass | **CONFIRMED**; the caveat is adopted | MEM-10 |
| C9 retries, partial, denial, unknown policy, HTTP policy | pass | **CONFIRMED**; pinned by `test_contract_model.py` | — |

Agent 10's recommendation 1 ("a persisted label may never elevate a row; it may only lower it") is adopted with one refinement: a label that lowers a success yields UNVERIFIABLE rather than the specific label, because the specific labels each carry a claim the label alone cannot support (V-AUTH-5f).

## 18. Vocabulary confirmation (answer to Agent 1's question)

Agent 1 asked Agent 3 to confirm that the C-4 / C-5 additions and the C-13 / C-14 strengthenings do not change the vocabulary. **Confirmed.** `StepOutcome` keeps its seven values, `Achievement` its five, `Episode.outcome` its four. Nothing in this document adds, removes or renames an enum value. The additions are facts (`conflicting_observation`, `postcondition`, `claim`) and clauses (EXEC, OBS, GOAL-9, GOAL-10, DISPATCH-3/4, MEM-9…11). One rule is narrowed by adopting C-3 (D-3), and one is reversed by adopting Agent 10's C1 (D-1); neither touches the vocabulary.

## 19. Evidence and reproduction

```bash
D=docs/coordination/agent-evidence/agent-03
.venv/bin/python $D/contract_model.py $D
.venv/bin/python -m pytest $D/test_contract_model.py -p no:cacheprovider -o addopts="" -q
.venv/bin/python $D/conformance_reference.py
```

Recorded results at the blobs named in the Identity table:

- `contract_model.py`: `rows: decision=112 step=11 bounded=12 postcondition=6 correction=9`
- `test_contract_model.py`: `27 passed`
- `conformance_reference.py`: exit 0; `step 14/32 agree, 18 gaps, 2 n/a | task 99/112 | fence 3/4 | memory 2/6 agree, 4 gaps, 1 n/a`
- `agent-reports/agent-03-evidence/test_proposal_outcome_contract.py`: `18 failed, 32 passed` (50 tests) — by design; the failures are the acceptance list for the port

None of these is a CI run. There are no GitHub Actions runs for any SHA in this document.

## 20. Limitations

- The model is a specification, not an implementation. It proves what the contract decides for stated facts; it does not prove that the engine produces those facts. The producers for OBS-1 and GOAL-9 are outside this agent's write scope.
- The conformance run exercises pure classifiers on constructed rows. It does not run the engine, the database or the network, and it does not measure the regression delta on PR #30's tests (F-18, F-13 remain INCONCLUSIVE).
- `REQUIRED_WORK_BUDGET = 2` is a contract constant chosen for terminality, not a measured optimum.
- The goal postcondition rule changes goal completion for every achieved task until an evaluator is wired. That is the intended fail-closed behaviour; it is also the largest integration risk in this document and is flagged for Agent 1 and Agent 6.
- This document was written after Agent 10's challenge and before Agent 6's candidate exists. It has not been reviewed by Agent 6, Agent 15, Agent 21 or Agent 28.
