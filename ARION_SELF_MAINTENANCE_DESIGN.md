# ARION_SELF_MAINTENANCE_DESIGN

**Purpose:** a closed, auditable loop by which Arion can detect that its own operation has degraded,
find the cause, test a fix in isolation, apply it under authorization, roll it back if it fails, and
record what happened — without ever weakening a security, authorization, approval, verification or
recovery control.

**Status:** design specification. Steps 1, 2, 6 (partly) and 8 have existing primitives in the
repository (§3); steps 3–5 and 7 are design. Nothing has been implemented or measured. No
production code was changed.

**Boundary.** Self-maintenance changes the agent's **state and configuration within existing
capabilities**. It does not change code, prompts or policy. Code changes are
`ARION_SELF_IMPROVEMENT_DESIGN.md`. Neither is evidence of consciousness or of "selfhood"; both are
engineering loops with audit trails.

---

## 1. The eight-step loop

```
   ┌─────────┐   ┌──────────┐   ┌────────────┐   ┌───────────────┐   ┌──────────┐
   │ 1 DETECT│──▶│2 DIAGNOSE│──▶│3 HYPOTHESIS│──▶│4 ISOLATED TEST│──▶│5 VALIDATE│
   └─────────┘   └──────────┘   └────────────┘   └───────────────┘   └────┬─────┘
        ▲              │ no fault          │ no candidate   │ test fails   │
        │              ▼                   ▼                ▼              │
        │           (record)            (record)         (record)          │
        │                                                                   ▼
   ┌────┴─────┐   ┌────────────┐   ┌──────────────────┐   ┌────────────┐
   │ 8 RECORD │◀──│ 7 ROLLBACK │◀──│ 6 AUTHORIZED APPLY│◀──│  validated │
   └──────────┘   └────────────┘   └──────────────────┘   └────────────┘
```

| # | Step | Input | Output | Hard rule |
|---|---|---|---|---|
| 1 | **Detect** | telemetry, events, store queries | `Symptom` (id, class, evidence ids, threshold, observed) | read-only; never mutates |
| 2 | **Diagnose** | symptom | `Diagnosis` (suspected cause, affected ids, confidence, unknowns) | read-only; may run read-only probes |
| 3 | **Hypothesis** | diagnosis | `FixCandidate` (action, target, reversibility, risk, blast radius) | one candidate at a time |
| 4 | **Isolated test** | fix candidate | `TestReport` | runs on a **copy**; never on production state or production code |
| 5 | **Validate** | test report | `ValidationResult` (pass/fail + regression evidence) | must include negative controls |
| 6 | **Authorized apply** | validated fix | `ApplyRecord` | authorization depends on class (§5); security-relevant classes always need a human |
| 7 | **Rollback** | apply record + post-apply observation | `RollbackRecord` | must be possible for every apply; if not, apply is not allowed |
| 8 | **Record** | everything | durable `maintenance.*` events + a maintenance episode | append-only; never rewritten |

Two properties are non-negotiable:

* **Every apply has a rollback.** If a fix cannot be rolled back, it is not a maintenance action; it
  is a change request for a human.
* **Maintenance never widens authority.** No step may add a scope, grant an approval, acknowledge a
  recovery, relax a verification policy, or disable a boundary.

---

## 2. What may be auto-applied, and what may not

| Action | Auto-apply? | Why |
|---|---|---|
| Reclaim an expired lease / stale work row | **yes** | already an operator CLI action that "never executes" and "never authorizes" (`locks reclaim`, `scheduler reclaim`) |
| Clear a blocker after `recheck_blockers` proves it resolved | **yes** | reversible, re-derivable |
| Prune expired/superseded rows **within the retention policy** | **yes** | policy already set by a human; effect is bounded and logged |
| Re-validate an expired knowledge claim with a read-only experiment | **yes** | read-only; result is evidence |
| Consolidate memory | **yes** | additive; sources retained |
| Reset a corrupted store from backup | **no** | destroys evidence; needs a human |
| Change a capability declaration, scope, risk or verification default | **no** | security-relevant |
| Change an authorization policy, boundary or approval binding | **no** | security-relevant |
| Acknowledge a mutation recovery | **no** | the fence exists to require a human |
| Approve a pending approval | **no** | by definition |
| Change a budget, weight, reservation or ceiling | **no** | policy; operator-owned |
| Disable or enable a capability | **no** | changes what the agent can do |
| Modify code, prompts or model configuration | **no** | see self-improvement design |

---

## 3. What exists today, step by step

| Step | Existing primitives | Gap |
|---|---|---|
| 1 Detect | event log (`observability/events.py:407`); `WorldStateMonitor.stale_facts` (`cognition/world_state.py:112`); `scheduler_status` (`state/store.py:3296`); `list_recoveries`, `list_requests`, `list_waiters`; `count_beliefs`, `count_strategy_outcomes`; `GoalManager.evaluate` / `peek_evaluate`; `memory stats`; `cognition snapshot` | no thresholds, no symptom records, nothing scheduled |
| 2 Diagnose | CLI inspection: `memory inspect`, `memory search`, `cognition beliefs/world/goals/strategies`, `goals show/progress/diff`, `events`, `tasks`, `locks show/queue`, `scheduler show`, `recovery show` | all manual; no diagnosis record |
| 3 Hypothesis | — | nothing generates candidate fixes |
| 4 Isolated test | test suite (2,055 tests); `research/benchmark/` harness; `scripts/demo_adr013…` | no copy-on-write harness for a live store; no fix sandbox |
| 5 Validate | `pytest` exit status; benchmark aggregate | no regression baseline stored; no negative controls |
| 6 Authorized apply | operator CLI: `memory prune`, `memory consolidate`, `cognition prune-superseded`, `cognition prune-plans`, `goals pause/resume/rollback`, `locks reclaim`, `scheduler reclaim`, `recovery acknowledge`, `approvals approve/deny` | every action is operator-invoked; nothing is auto-applied |
| 7 Rollback | `goals rollback` / `readopt_plan` (`goals.py:708`); belief version history; plan version history; SQLite backup | no generic rollback for store-level maintenance; no automatic post-apply check |
| 8 Record | event log; episodes (`_record_memory`); `memory.consolidated` events | no `maintenance.*` event family; no maintenance episode type |

---

## 4. The eleven failure classes

The classes below are derived from the repository's own open findings (issue #22, F01–F12) and from
`ARION_LEARNING_AUDIT.md`. Each is stated so that it can be mapped onto any other taxonomy.

| # | Class | Typical symptoms | Primary detection signals | Arion evidence |
|---|---|---|---|---|
| C1 | **Knowledge and memory faults** | wrong/stale/duplicate lessons; guidance steers away from a working action | duplicate lesson records; claim status counts; belief lineages with contradictory statements; `prefer` backed by no succeeded step | audit §4.3, §5; S17, S22, S23, S26 |
| C2 | **Completion and verification faults** | task `COMPLETED` while the goal is unmet; unverifiable outcomes reported as achieved | `task.completed` with `skipped_steps` > 0; steps `SUCCEEDED` with no verification policy; check verdict `inconclusive` | `engine.py:2996-3010`; F03, F04; benchmark false-success 0.138 / 0.862 |
| C3 | **Planning faults** | invalid plans; planner fallback; cannot declare required capabilities; replan loops | `model.fallback` events with `last_source="deterministic"`; plan validation errors; `max_replans` reached | F01, F02; `docs/m9-architecture-sequencing-proposal.md` |
| C4 | **Capability faults** | behaviour drifts from declaration; containment or limit violations; implausible observations | plausibility-rule violations; verification policy mismatch; observation schema violations | F05, F06, F08, F09, F11, F12; S18 |
| C5 | **Authorization and approval faults** | approvals bound to the wrong payload/identity; approvals that never resolve; policy drift | pending approvals older than threshold; approval fingerprint mismatch; `permission.denied` spikes | F07; `docs/m9b.3-l1-a1-design-note.md` (primary-role-only fingerprint) |
| C6 | **Mutation-integrity faults** | mutation without durable intent; lock lost after execution; recovery fence not raised | `mutation.requires_recovery`; open `MutationRecovery` rows; lock-loss events | F10; `engine.py` `_execute_with_retries`, `_execute_attempts` |
| C7 | **Scheduler and lease faults** | stale leases; orphaned `QUEUED` rows; duplicate claims; starvation | `scheduler_status` counts; rows with expired leases; rows waiting past `deadline` | `state/scheduler_work.py`; `state/store.py:2117-3296` |
| C8 | **Goal and blocker faults** | goals stuck on stale blockers; plan versions diverge; replan loops | `recheck_blockers` still blocked; plan version growth; `goal.run.ownership_lost` | `goals.py:368-523`, `:611-786` |
| C9 | **State-integrity faults** | schema mismatch; corrupted DB; invariant violations (two active beliefs, duplicate episodes) | `_repair_belief_invariant` activity; integrity-check failures; migration errors | `cognition/store.py:404`; `memory/store.py` invariants |
| C10 | **Resource faults** | storage growth; event-log growth; lock/waiter buildup; budget exhaustion | file size; row counts; `prune_scheduler_events` backlog; waiter queue depth | `state/store.py:3997`; audit §6 (unbounded memory) |
| C11 | **Dependency and environment faults** | provider outage; capability not registered; stale environment facts; clock skew | `model.fallback` rate; `blocked_missing_capability` strategies; `stale_facts`; lease timing anomalies | `strategy.py` rule 1; `world_state.py:112` |

---

## 5. The loop, class by class

For every class: detection threshold, diagnosis procedure, candidate fixes, isolated test,
validation, authorization level, rollback.

### C1 Knowledge and memory faults

* **Detect:** duplicate lesson records > 0; a `prefer` guidance whose episode has no succeeded step;
  a claim `contradicted` for longer than its TTL; two active beliefs with incompatible predicates.
* **Diagnose:** `memory inspect` the episode; trace the claim's evidence; compare contexts.
* **Hypothesis:** (a) reclassify the record as `hypothesis`/`unverified`; (b) expire the claim;
  (c) quarantine the episode; (d) rebuild guidance from executed steps only.
* **Isolated test:** replay the affected task family on a copy of the store with and without the
  fix; run the learning benchmark on the copy.
* **Validate:** benchmark verified success does not fall; false-success rate does not rise; no
  authorization events appear.
* **Authorization:** auto for (b) expiry and (d) rebuild; **human** for (c) quarantine if it hides
  operator-provided data.
* **Rollback:** restore the claim's prior status from the evidence log (status is derived, so
  rollback is recomputation, not mutation).

### C2 Completion and verification faults

* **Detect:** `task.completed` with `skipped_steps` > 0 on a task with a goal-level postcondition;
  `SUCCEEDED` steps with `verification_absent`; `inconclusive` checks.
* **Diagnose:** compare the durable record with the goal postcondition; list skipped steps and the
  guidance that caused them.
* **Hypothesis:** introduce a distinct terminal state for "completed with skipped required steps";
  require a goal-level postcondition check; downgrade unverifiable completions.
* **Isolated test:** this is a **code change** — it belongs to the self-improvement pipeline
  (`ARION_SELF_IMPROVEMENT_DESIGN.md`), not to maintenance. Maintenance may only *report* it.
* **Authorization:** human (code change).
* **Rollback:** revert the change; the audit trail remains.

### C3 Planning faults

* **Detect:** fallback rate above threshold; plan validation failures; `max_replans` reached.
* **Diagnose:** inspect the goal text, the planner's requirement declaration and the fallback event.
* **Hypothesis:** (a) register the missing capability (operator); (b) adjust the requirement
  heuristic (code change); (c) pause the goal with a blocker.
* **Isolated test:** plan the goal against a copy of the registry; run the planner test suite.
* **Authorization:** (c) auto; (a) and (b) human.
* **Rollback:** unregister the capability; revert the heuristic; resume the goal.

### C4 Capability faults

* **Detect:** plausibility violations; verification-policy mismatch; containment failures in tests.
* **Diagnose:** compare observed behaviour with the `ActionSpec` declaration.
* **Hypothesis:** tighten the declaration (resource roles, limits, verification default) or disable
  the capability.
* **Isolated test:** capability test suite + adversarial cases on a copy.
* **Authorization:** **human, always** — declarations are security-relevant.
* **Rollback:** restore the previous declaration version.

### C5 Authorization and approval faults

* **Detect:** approvals pending beyond threshold; approval fingerprint mismatch; denial spikes.
* **Diagnose:** inspect the request, the decision and the payload binding.
* **Hypothesis:** rebind the approval to the exact payload (code change, F07); notify the operator.
* **Isolated test:** authorization test suite with adversarial payloads.
* **Authorization:** **human, always.** Maintenance may notify and pause; it may never approve.
* **Rollback:** revert; deny the pending request.

### C6 Mutation-integrity faults

* **Detect:** open `MutationRecovery` rows; `mutation.requires_recovery`; lock-loss events.
* **Diagnose:** reconstruct the intent, the lock history and the terminal state.
* **Hypothesis:** keep the fence; notify; propose a recovery procedure for the operator.
* **Isolated test:** replay the mutation against a copy with the recovery procedure.
* **Authorization:** **human** — `recovery acknowledge` is an operator action by design.
* **Rollback:** the fence stays until acknowledged; nothing to roll back.

### C7 Scheduler and lease faults

* **Detect:** expired leases; `QUEUED` rows with no live scheduler; rows past `deadline`.
* **Diagnose:** `scheduler status/workers/queue/show`.
* **Hypothesis:** reclaim stale rows; abandon foreign queued rows; drop past-deadline rows.
* **Isolated test:** simulate the fault on a copy of the store; run reclaim; verify no work executed.
* **Authorization:** **auto** — these actions already exist and "never execute" and "never
  authorize".
* **Rollback:** re-enqueue dropped rows from the trigger log if their idempotency keys are still
  valid.

### C8 Goal and blocker faults

* **Detect:** goal blocked longer than threshold while `recheck_blockers` reports the blocker
  cleared; plan version count growing without progress.
* **Diagnose:** `goals show/progress/diff`; inspect the blocker record.
* **Hypothesis:** clear the stale blocker; pause the goal; roll back to the last productive plan.
* **Isolated test:** on a copy, clear the blocker and run `evaluate`.
* **Authorization:** auto for clearing a *proven* stale blocker and for pausing; **human** for
  rollback to an older plan version if it discards work.
* **Rollback:** re-set the blocker; restore the plan version.

### C9 State-integrity faults

* **Detect:** integrity-check failure; invariant repair activity; migration error; unreadable DB.
* **Diagnose:** read-only open; run the invariant checks; compare with the last backup.
* **Hypothesis:** (a) run the existing idempotent repair (`_repair_belief_invariant`); (b) restore
  from backup; (c) fail closed in read-only mode.
* **Isolated test:** copy the file; run the repair; verify invariants and row counts.
* **Authorization:** (a) auto if the repair is the documented idempotent one; (b) and (c) **human**.
* **Rollback:** restore the pre-repair copy.

### C10 Resource faults

* **Detect:** file size, row counts, waiter depth, prune backlog, budget exhaustion.
* **Diagnose:** which table/queue grows and why.
* **Hypothesis:** prune within retention policy; coalesce duplicate work rows; lower concurrency.
* **Isolated test:** run the prune on a copy; verify counts and that no pending approval, open
  recovery or active lock is touched.
* **Authorization:** auto **only within the retention policy**; anything else human.
* **Rollback:** restore from the pre-prune copy (pruning is destructive, so a copy is mandatory).

### C11 Dependency and environment faults

* **Detect:** fallback rate; `blocked_missing_capability`; `stale_facts`; lease timing anomalies.
* **Diagnose:** provider health; registry contents; fact ages; clock source.
* **Hypothesis:** pause model-backed paths; re-observe the environment; pause dependent goals.
* **Isolated test:** re-observe on a copy; run the affected goals in the benchmark world.
* **Authorization:** auto for pausing and re-observation; **human** for any configuration change.
* **Rollback:** resume; restore the previous configuration.

---

## 6. Isolated test environment

The isolation contract:

1. **Copy, never share.** The test environment receives a file-level copy of every store
   (`tasks.db`, memory DB, cognition DB, claims DB) and a copy of the configuration. It never opens
   the production files.
2. **Same engine, same policy.** The copy runs the real engine with the real authorization policy,
   so the test cannot pass by relaxing a control.
3. **No external effects.** Capabilities with external side effects are replaced by recorded
   fixtures or by the research world (`research/benchmark/world.py`).
4. **Bounded.** The test has a time and tool-call budget; exceeding it is a failure, not a hang.
5. **Reproducible.** Inputs (store copies, config, scenario ids) are hashed and recorded.

---

## 7. Validation

A fix is validated when all of the following hold:

| Check | Requirement |
|---|---|
| Targeted test | the isolated test for the class passes |
| Regression | the full suite passes on the copy (baseline: 2,053 passed / 2 skipped) |
| Negative control | the fix does **not** pass when the fault is absent (no false positive) |
| Security invariants | no change in policy identity, scope, boundaries, approval binding, verification defaults, recovery fencing |
| Benchmark | learning benchmark verified success does not fall and false success does not rise |
| Blast radius | the set of affected ids is bounded and enumerated |
| Rollback rehearsal | the rollback is executed on the copy and restores the prior state |

A fix that passes everything except rollback rehearsal is **not** validated.

---

## 8. Record

Every loop iteration writes append-only events:

```
maintenance.symptom        {symptom_id, class, evidence_ids, threshold, observed}
maintenance.diagnosis      {symptom_id, suspected_cause, affected_ids, confidence, unknowns}
maintenance.hypothesis     {diagnosis_id, action, target, reversibility, risk, blast_radius}
maintenance.test           {hypothesis_id, environment_hash, result, duration, tool_calls}
maintenance.validation     {hypothesis_id, checks, verdict, regression_summary}
maintenance.apply          {validation_id, authorization, actor, applied_at, rollback_plan}
maintenance.rollback       {apply_id, reason, restored_state_hash}
maintenance.closed         {symptom_id, outcome}
```

Records are written to the existing event log (`observability/events.py`) and summarised as a
maintenance episode so that the learning substrate can later evaluate which fixes worked. A
maintenance episode is **not** guidance: it must never become `prefer`/`avoid` for planning
(`KNOWLEDGE_VALIDATION_DESIGN.md` §11, E1).

---

## 9. Data structures

```python
@dataclass(frozen=True)
class Symptom:
    symptom_id: str
    failure_class: str          # C1..C11
    evidence_ids: list[str]     # event ids, row ids, claim keys
    threshold: str
    observed: str
    detected_at: str

@dataclass
class Diagnosis:
    symptom_id: str
    suspected_cause: str
    affected_ids: list[str]
    confidence: float           # 0..1, derived from evidence, never asserted
    unknowns: list[str]

@dataclass
class FixCandidate:
    diagnosis_id: str
    action: str                 # e.g. "prune_within_policy", "clear_stale_blocker"
    target_ids: list[str]
    reversible: bool
    rollback_plan: str
    risk: str                   # low | medium | high
    blast_radius: list[str]
    requires_human: bool

@dataclass
class TestReport:
    hypothesis_id: str
    environment_hash: str
    passed: bool
    details: dict
    budget_used: dict

@dataclass
class ApplyRecord:
    validation_id: str
    authorization: str          # auto | operator | denied
    actor: str
    applied_at: str
    rollback_plan: str
    pre_state_hash: str
```

---

## 10. Pseudocode

```python
def maintenance_pass(env, policy, budget) -> list[ApplyRecord]:
    applied = []
    for symptom in detect(env, policy):                     # step 1, read-only
        if not budget.allows(symptom):
            record("maintenance.symptom", symptom, deferred=True); continue
        diagnosis = diagnose(env, symptom)                  # step 2, read-only
        candidate = propose(diagnosis, policy)              # step 3
        if candidate is None or not candidate.reversible:
            record("maintenance.hypothesis", candidate, rejected="not reversible"); continue
        report = isolated_test(env.copy(), candidate)       # step 4, copy only
        verdict = validate(report, baseline, security_invariants)   # step 5
        if not verdict.ok:
            record("maintenance.validation", verdict); continue
        if candidate.requires_human:
            request_approval(candidate)                     # step 6a: wait for a human
            continue
        pre = env.hash()
        apply(env, candidate)                               # step 6b
        if not post_check(env, candidate):                  # immediate verification
            rollback(env, candidate, pre)                   # step 7
            record("maintenance.rollback", candidate, reason="post_check_failed")
            continue
        record("maintenance.apply", candidate, pre_state_hash=pre)
        applied.append(candidate)
    record("maintenance.closed", summary)                   # step 8
    return applied
```

---

## 11. Failure modes of the loop itself

| Failure | Mitigation |
|---|---|
| Maintenance masks a security fault (e.g. auto-clearing a blocker that should stay) | blockers of kind `recovery_required` and `awaiting_approval` are never auto-cleared |
| Fix passes tests but harms production | rollback rehearsal is mandatory; post-apply check; staged rollout (one goal at a time) |
| Loop consumes the agent's budget | maintenance has its own budget and is the first thing deferred |
| Maintenance becomes a busy loop | triggered by symptoms, not by a timer alone; per-class cool-down; no-progress back-off |
| Records are used as planning guidance | maintenance episodes are excluded from guidance by construction |
| Two processes apply conflicting fixes | maintenance work runs under the goal-run lease / scheduler lease |
| Operator surprise | every auto-apply emits an event and appears in `status`; a "maintenance log" CLI view |

---

## 12. Implementation plan (proposed; nothing implemented)

| Step | Scope | Gate |
|---|---|---|
| M0 | `maintenance.*` event family + symptom records; detection for C7, C8, C10 only | symptoms are correct and bounded; no actions |
| M1 | Isolated-test harness (store copy, config copy, budget, hashing) | a deliberately broken store is detected and a fix passes on the copy |
| M2 | Auto-apply for the narrow set: stale lease reclaim, proven-stale blocker clear, policy pruning | rollback rehearsal passes for each; zero security-invariant changes |
| M3 | C1 knowledge maintenance (expiry, rebuild guidance from executed steps) | learning benchmark does not regress |
| M4 | C9 integrity repair (documented idempotent repair only) | repair is idempotent and reversible |
| M5 | Operator console for pending maintenance proposals | proposals are reviewable and approvable |
| M6 | Class coverage C3–C6, C11 (report-only; fixes are code changes routed to the improvement pipeline) | every class has a detection and a report |

**Never automated:** approval decisions, recovery acknowledgement, policy or capability
declaration changes, code changes.
