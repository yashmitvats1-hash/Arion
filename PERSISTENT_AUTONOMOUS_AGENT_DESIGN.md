# PERSISTENT_AUTONOMOUS_AGENT_DESIGN

**Purpose:** specify what it would take for Arion to operate as a *persistent, self-directed*
agent — and to keep the seven properties that are routinely conflated strictly apart.

**Status:** design specification. Section 2 describes primitives that exist in the repository
today (read from source). Everything from §4 onward is design; nothing in it has been implemented
or measured. No production code was changed. The measurement plan is
`ARION_AUTONOMY_BENCHMARK.md`.

---

## 1. The seven properties, kept apart

The single most common error in "autonomous agent" work is to treat one property as evidence for
another. This document uses the following definitions and accepts no substitutes.

| # | Property | Definition used here | What counts as evidence | What does **not** count |
|---|---|---|---|---|
| 1 | **Operational persistence** | State survives process death; work resumes without loss or duplication | crash/restart test with identical durable state and no duplicated effect | a scheduler that invokes an agent repeatedly |
| 2 | **Task initiation** | The agent starts work in response to events without a human command for each task | an event produces a task with a recorded trigger and provenance | a cron job that calls the same CLI a human would |
| 3 | **Self-generated objectives** | The agent creates *new* goals from its own assessment, under an explicit policy | a goal whose `source` is the agent, with a stated derivation and an approval record where required | re-planning an existing goal; retrying; "curiosity" loops with no objective |
| 4 | **Self-maintenance** | The agent detects and repairs degradation of its own operation | a diagnosed fault, an isolated test, a validated fix, a rollback path | restarting on crash; log rotation |
| 5 | **Self-modification** | The agent changes its own code, prompts or configuration | a candidate change that passes the test suite, adversarial evaluation and regression checks in an isolated copy, then is adopted under control | changing a memory record; changing a plan; changing a weight |
| 6 | **Identity continuity** | The agent has a stable identity, a continuous audit trail and consistent policy over time | stable ids, unbroken event lineage, policy/approval history that never silently changes | memory persistence; "it remembers"; a persona prompt |
| 7 | **Phenomenal consciousness** | Subjective experience | **No engineering evidence is accepted.** | any of 1–6, singly or together |

**None of 1–6 establishes 7, and none of 1–5 establishes 6.** A system can have all six of the
first properties and be a well-engineered machine. This document makes no claim about 7 and the
roadmap (`ARION_LONG_TERM_ROADMAP.md`) does not target it.

---

## 2. What exists today (read from source)

Arion already has unusually strong *durability primitives*. It has no autonomous loop.

### 2.1 Durable primitives

| Primitive | Location | Property |
|---|---|---|
| Durable task/goal/event/approval/recovery/lock storage | `arion/state/store.py` (5,297 lines), `state/models.py` | SQLite; `Task.revision` is a CAS token; steps, approvals and lock waits are persisted |
| Goal lifecycle with versions and blockers | `arion/cognition/goals.py:62` (`GoalManager`) | `transition` `:175`, `set_blocked` `:368`, `clear_blocker` `:443`, `recheck_blockers` `:523`, `next_plan_version` `:611`, `record_plan_version` `:625`, `readopt_plan` `:708`, `evaluate` `:829`, `peek_evaluate` `:945`, `diff_plans` `:969` |
| Per-goal run ownership lease | `engine.py:697` `_acquire_goal_run_lease`, `:644` `_goal_run_lease_current`, `:692` `_goal_run_allows_task` | advisory lease on the mutation-lock primitive; loss emits `goal.run.ownership_lost`; "coordination only and never substitutes for task, scheduler, approval, recovery, or mutation-resource authority" |
| Durable scheduler/work registry (ADR-025) | `engine.py:252-291`, `state/store.py:2117-3296`, `state/scheduler_work.py` | scheduler registration with pid + lease, heartbeat, `reclaim_stale`, `abandon_foreign_queued`, global max concurrency, fail-closed `_LEGAL_TRANSITIONS`, bounded metadata |
| Scheduling policy knobs (ADR-027/029/031) | CLI `scheduler weight|reservation|ceiling …` | durable per-goal weights, reservations, ceilings; each labelled "scheduler POLICY, never authorization" |
| In-process step scheduler (ADR-024) | `arion/orchestration/scheduler.py:97` (`StepScheduler`) | `max_concurrency=1` by default; `enqueue`, `cancel`, `run_until_done`, `shutdown`, `snapshot` |
| Mutation locks with leases and FIFO waiters | `arion/state/locks.py` | `acquire`, `renew`, `release`, `release_and_select_next`, `reclaim_expired`, `enqueue_waiter`, `reclaim_stale_waiters` |
| Mutation recovery fencing | `arion/state/recovery.py`, `engine.py` `_fence_task_on_open_recovery`, `_record_recovery_required` | a non-retry-safe mutation that fails is fenced until acknowledged |
| Checkpoints | `engine.py` `_checkpoint(task, reason=…)`, `prune_checkpoints` | best-effort checkpoint on terminal transitions |
| World-state observation | `arion/cognition/world_state.py:51` | `observe`, `current_state`, `changed_since`, `stale_facts(max_age_days=7)` |
| Progress evaluation | `arion/cognition/progress.py:80` | `DeterministicProgressEvaluator.evaluate`, `canonical_exact_task` |
| Crash catch-up for learning | `engine.py:5453` | idempotent, bounded |
| Event log with sink isolation | `arion/observability/events.py:407` | required sinks fail fast; best-effort sinks are isolated |

### 2.2 What does not exist

* **No supervisor or daemon.** The CLI is request-driven: `run`, `api`, `resume`, `status`,
  `tasks`, `events`, `goals …`, `approvals`, `recovery`, `locks …`, `scheduler …`
  (`arion/interfaces/cli.py:48-321`). Nothing starts work on its own. `scheduler watch` is
  "observational only".
* **No trigger ingestion.** There is no webhook receiver, no event bus, no timer. (Webhook
  subscription/delivery *models* exist in `state/store.py`, but no autonomous consumer.)
* **No periodic self-assessment.** `GoalManager.evaluate` and `peek_evaluate` exist but are called
  from the run path and the CLI, not on a schedule.
* **No background research or idle-time acquisition.** No code path acquires knowledge without a
  submitted goal.
* **No self-generated objectives.** `create_goal(description, source="cli")` (`goals.py:92`).
* **No resource accounting.** No CPU, wall-clock, token or tool-call budget exists. Lease seconds
  and concurrency are the only limits.
* **No self-maintenance or self-modification.** See `ARION_SELF_MAINTENANCE_DESIGN.md` and
  `ARION_SELF_IMPROVEMENT_DESIGN.md`.

**Therefore:** Arion today has property 1 (operational persistence) for tasks, goals, locks,
approvals, recovery and learning records, and *none* of properties 2–5. It has partial property 6
in the narrow engineering sense (stable ids, event lineage). It makes no claim about 7.

---

## 3. Design goals and non-goals

**Goals**
* A supervisor that keeps durable work moving across process lifetimes, restarts and crashes.
* Event-driven initiation with idempotency and backpressure.
* Explicit, bounded self-assessment and idle-time acquisition.
* Resource awareness as a first-class constraint.
* Every autonomous action attributable to a trigger, a policy and a budget.

**Non-goals**
* Unattended consequential external actions. Issue #26 (north star) explicitly does not authorize
  unattended external actions or bypass of authorization, sandbox, approval, verification, audit or
  recovery controls. This design keeps every one of those controls on the path.
* Self-modification of production code. Covered separately and gated on human approval.
* Any claim about consciousness.

---

## 4. Architecture

```
                         ┌───────────────────────────────────────────────┐
   operator / CLI ──────▶│                 TRIGGER BUS                   │
   approval decision ───▶│  (idempotency key, source, provenance, TTL)   │
   recovery ack ────────▶│                                               │
   world-state change ──▶│                                               │
   timer / idle tick ───▶└───────────────────────┬───────────────────────┘
                                                 ▼
                         ┌───────────────────────────────────────────────┐
                         │            ADMISSION CONTROL                  │
                         │  global max · per-goal ceiling/reservation/   │
                         │  weight · resource budget · backpressure      │
                         └───────────────────────┬───────────────────────┘
                                                 ▼
                         ┌───────────────────────────────────────────────┐
                         │        DURABLE WORK QUEUE (SQLite)            │
                         │  QUEUED → CLAIMED → RUNNING → DONE/FAILED     │
                         │  leases, heartbeats, stale reclaim            │
                         └───────────────────────┬───────────────────────┘
                                                 ▼
                         ┌───────────────────────────────────────────────┐
                         │              GOAL RUNNER                      │
                         │  goal-run lease · plan versions · blockers    │
                         │  replan bound · checkpoint · recovery fence   │
                         └───────────┬───────────────────────┬───────────┘
                                     ▼                       ▼
                       ┌──────────────────────────┐  ┌──────────────────────────┐
                       │   STEP SCHEDULER         │  │   SELF-ASSESSMENT        │
                       │   authorization →        │  │   progress · staleness · │
                       │   approval → lock →      │  │   expiry · headroom ·    │
                       │   capability → verify    │  │   error rates            │
                       └──────────────────────────┘  └──────────────────────────┘
                                     │
                                     ▼
                         ┌───────────────────────────────────────────────┐
                         │   PERSISTENT STATE (tasks, goals, events,     │
                         │   approvals, locks, recovery, memory,         │
                         │   cognition, claims, ledger, checkpoints)     │
                         └───────────────────────────────────────────────┘
```

The supervisor is a **thin** process. It owns no domain logic: it admits triggers, claims durable
work, renews leases, and hands work to the existing engine. Everything consequential still passes
through authorization → approval → lock → capability → verify → persist.

---

## 5. Durable scheduler

### 5.1 Work rows

Reuse `SchedulerWork` / `SchedulerWorkStatus` (`state/scheduler_work.py`) and the store methods
`claim`, `claim_next`, `heartbeat`, `release_and_claim_next`, `mark_running`,
`abandon_foreign_queued`, `reclaim_stale` (`state/store.py:2117-3088`).

Extend a work row with:

```
trigger_kind      operator | approval | recovery | world_change | timer | self_assessment | idle
trigger_id        idempotency key (see §7)
goal_id           nullable (maintenance work may have no goal)
budget_ref        which resource budget governs this row
priority          computed at admission; never set by the trigger
attempt           bounded retry counter
not_before        earliest start (back-off)
deadline          latest useful start; expired rows are dropped, not run
```

### 5.2 Leases, heartbeats, reclaim

* A worker claims a row with a lease (default 300 s, `scheduler_lease_seconds`), heartbeats while
  running, and releases on completion.
* A RUNNING row whose lease expired is *stale*. Reclaim marks it reclaimable; it never executes
  anything by itself (the CLI already says "never executes").
* On start, a scheduler reclaims its own stale rows and abandons QUEUED rows whose scheduler has no
  live registration (`engine.py:276-291`).
* **Exactly-once effects** come from the domain layer, not the queue: idempotence declared on the
  `ActionSpec`, the durable mutation lock, and the recovery fence. The queue may deliver a row
  twice; the engine must make the second delivery a no-op or a fenced recovery.

### 5.3 Fairness and starvation

* Per-goal **weight** (ADR-027) sets the share; **reservation** (ADR-029) sets a floor; **ceiling**
  (ADR-031) sets a cap. All three are policy, never authorization.
* Aging: a row's effective priority rises with wait time so a low-weight goal cannot starve.
* Starvation detection: if a row waits longer than `deadline`, it is dropped with an event, not
  silently retried forever.

### 5.4 The anti-busy-loop rule

The supervisor may be *idle*, but it may never spin. Concretely:

1. The supervisor wakes on a trigger or a timer; it does not poll in a tight loop.
2. A timer wake with no admissible work does nothing and emits one `supervisor.idle` event at a
   rate-limited cadence.
3. Every wake has a bounded cost (one admission pass over a bounded queue page).
4. Idle-time acquisition (§12) has its own budget and cannot create work that exceeds it.

---

## 6. Long-running goals

### 6.1 Lifecycle

```
CREATED → ACTIVE ⇄ PAUSED
            │  ├── BLOCKED (blocker key, reason) ──▶ ACTIVE when recheck_blockers clears
            │  ├── AWAITING_APPROVAL ──▶ ACTIVE | CANCELLED
            │  ├── RECOVERY_REQUIRED ──▶ ACTIVE after acknowledgement
            │  └── COMPLETED | FAILED | CANCELLED
```

Existing: `GoalManager.transition`, `set_blocked`, `clear_blocker`, `recheck_blockers`, `pause`,
`resume`, `cancel`, `fail_goal`, `complete_goal` (`goals.py:175-523`).

### 6.2 Plan versions and replanning

* Each plan is a version (`next_plan_version`, `record_plan_version`); `diff_plans` and
  `readopt_plan` give rollback.
* Replans are bounded (`run_goals(goal_ids, max_replans=5)`).
* **A replan is not a new objective.** It is the same goal with a new plan version. Property 3
  (self-generated objectives) requires a *new goal* with `source="agent"` and a derivation record.

### 6.3 Blockers

Blocker keys already include `recovery_required`. Add: `awaiting_approval`, `missing_capability`,
`resource_budget`, `world_state_stale`, `dependency_unmet`. `recheck_blockers` must be callable
from the self-assessment pass so that a cleared blocker resumes work without a human.

### 6.4 Interruption and resumption

| Interruption | Detection | Response |
|---|---|---|
| Process crash | lease expiry, no heartbeat | stale reclaim; goal-run lease lost; resume from durable state |
| Graceful stop (SIGTERM) | signal handler | stop admitting; finish or abandon current step under the lock protocol; checkpoint; release leases |
| Lease loss mid-run | `_goal_run_lease_current` false | stop; emit `goal.run.ownership_lost`; do not mark the invocation complete |
| Approval pending | task `AWAITING_APPROVAL` | goal blocked; work row parked; resumes on decision |
| Mutation needs recovery | open `MutationRecovery` | fenced; no automatic retry; operator acknowledgement required |
| Superseded plan | `_fence_task_for_superseded_plan` | fence the old task |
| World changed | `WorldStateMonitor.changed_since` | re-evaluate; possibly replan or pause |

**Never automatically resumed:** a mutation with an open recovery record; a step whose approval was
denied; a goal cancelled by an operator; any work whose `deadline` passed.

---

## 7. Event-driven initiation

### 7.1 Trigger sources

| Source | Example | Default policy |
|---|---|---|
| operator | CLI `run`, `goals resume` | always admitted |
| approval decision | `approvals approve` | resumes the parked goal only |
| recovery acknowledgement | `recovery acknowledge` | resumes the fenced goal only |
| world-state change | capability disabled, resource removed | re-evaluate affected goals; may pause |
| webhook / external event | subscription delivery | admitted only if a registered, authorized handler exists |
| timer | periodic self-assessment | read-only by default |
| self-assessment | derived maintenance or learning work | subject to §9 and §12 |
| idle tick | knowledge acquisition | subject to §12 |

### 7.2 Idempotency and backpressure

* Every trigger carries an **idempotency key** (`source + external id + version`). A duplicate key
  is dropped at admission with one event.
* Backpressure: per-source queue depth limit; over-limit triggers are coalesced or rejected with a
  reason, never buffered without bound.
* A trigger is *not* a goal. It is a request to consider work. Admission may decide "no action".

---

## 8. Prioritization

```
priority(row) = w_goal(goal) · value(row) · urgency(row) · aging(row) / cost(row)
```

* `w_goal` — durable per-goal weight (ADR-027), operator-controlled.
* `value` — expected benefit: for task work, the goal's own progress; for learning work, the
  value-of-information estimate from `CONTINUOUS_LEARNING_ARCHITECTURE.md` §9.
* `urgency` — deadline proximity, blocker age, staleness.
* `cost` — expected tool calls / wall-clock / tokens, plus a risk surcharge for mutating work.
* `aging` — monotone in wait time.

Hard constraints, in order: global max concurrency → per-goal ceiling → reservation floor →
resource budget → risk policy. **Priority never grants authority**: a high-priority row still goes
through the full authorization path.

---

## 9. Periodic self-assessment

A scheduled, read-only pass that produces a report and *proposals*, not actions.

| Check | Source | Possible proposal |
|---|---|---|
| Goal progress stalled | `GoalManager.evaluate`, `progress`, `pending_task` | re-evaluate blockers; propose replan |
| Blocker stale | `recheck_blockers` | clear blocker → resume |
| World facts stale | `WorldStateMonitor.stale_facts` | re-observe; pause dependent goals |
| Claims expired / contradicted | knowledge store | schedule re-validation (budgeted) |
| Open recoveries | recovery store | notify operator; never auto-acknowledge |
| Pending approvals | approval store | notify; never auto-approve |
| Storage growth | row counts, file size | propose pruning (operator-confirmed) |
| Error-rate drift | event log | propose diagnostics; possibly pause a goal |
| Resource headroom | budget ledger | reduce concurrency; defer low-priority work |
| Duplicate/dead work | queue inspection | drop or coalesce rows |

Rules:
* Self-assessment is **read-only**. It writes a report and, at most, work rows of kind
  `self_assessment` that are themselves subject to admission control.
* It cannot approve, acknowledge recovery, widen scope, or change policy.
* Cadence is bounded (default hourly) and skips itself when the system is saturated.
* Every proposal records its derivation (which check, which ids, which thresholds).

---

## 10. Background research

**Definition:** read-only acquisition of information that may become knowledge — never an external
side effect.

* Allowed capabilities: read-only by default (e.g. `filesystem:read`, `git:read` — the default
  policy in `bootstrap.py` allows only these).
* Every result enters the knowledge store as a **hypothesis** with provenance
  (`KNOWLEDGE_VALIDATION_DESIGN.md` §3). Research output is never `supported`.
* Budget: tool calls and wall-clock per window; research is the first thing cut under pressure.
* No network egress unless a capability is explicitly registered and authorized for it.
* Research that would require a mutating action is not research; it is a proposal for an operator.

---

## 11. Resource awareness

A budget ledger with dimensions: wall-clock, tool calls, tokens (when a model is used), storage
bytes, concurrency slots, and mutation count.

```
Budget(dimension, limit, used, window, reset_policy)
Admission:  if any dimension exhausted → defer with not_before = window reset
Degrade:    research → 0; learning passes → minimal; maintenance → deferred; goals continue
Report:     every pass emits headroom; exhaustion emits one event per window
```

Rules:
* Budgets are **policy**, set by the operator, stored durably, and never inferred from the work.
* The agent may lower its own usage; it may never raise a limit.
* A goal that exhausts its budget is paused with blocker `resource_budget`, not failed silently.

---

## 12. Idle-time acquisition

**Definition:** use of otherwise unused capacity to improve future performance, under a hard cap.

Eligibility (all must hold):
1. No admissible goal work is waiting.
2. Resource headroom is above a configured floor.
3. The acquisition is read-only or is a *learning experiment* that the learning governor
   (`CONTINUOUS_LEARNING_ARCHITECTURE.md` §10) has admitted.
4. No approval, recovery or operator pause is outstanding.

What it may do: re-validate expired claims; consolidate memory; prune superseded records *within
retention policy*; run read-only research; run benchmark self-checks in an isolated workspace.

What it may never do: mutate external state; create a goal without policy; raise a limit; bypass
approval; acknowledge recovery; modify production code.

Budget: at most a configured share of the window (default 20 %), and zero while any goal is
waiting. Idle acquisition that produces no status change for N consecutive windows is suspended
for that family.

---

## 13. Persistent state

| Store | Contents | Must survive | Retention |
|---|---|---|---|
| tasks / steps / events | execution record, audit trail | yes | events pruned by age, batched (`prune_scheduler_events`) |
| goals / plan versions | long-horizon intent | yes | plan history prunable (`prune_goal_plans`) |
| approvals | pending and decided requests | yes | never auto-deleted while pending |
| locks / waiters | advisory leases | yes | expired locks reclaimable |
| recovery | fenced mutations | yes | until acknowledged |
| scheduler work | queue rows, leases | yes | terminal rows prunable |
| memory | episodes, reflections, consolidations | yes | operator pruning (`memory prune`) |
| cognition | beliefs, preferences, environment facts, strategy outcomes | yes | superseded beliefs prunable |
| claims / ledger (proposed) | validated knowledge, write-ahead intents | yes | evidence GC for dead claims |
| checkpoints | resume points | yes | best-effort prune |

Requirements: schema versioning with migrations; a corruption handler that **fails closed**
(read-only mode + operator notification) rather than silently resetting; backups before migration;
and a documented restore path. None of these is a claim of identity continuity — see §14.

---

## 14. The seven properties: status and evidence plan

| Property | Status today | What this design adds | Evidence that would establish it |
|---|---|---|---|
| 1 Operational persistence | **present** for tasks, goals, locks, approvals, recovery, memory, cognition | supervisor restart semantics; queue reclaim | crash/restart matrix in `ARION_AUTONOMY_BENCHMARK.md` with zero lost or duplicated effects |
| 2 Task initiation | absent | trigger bus + admission | an event produces a task with a trigger id and provenance; duplicates are dropped |
| 3 Self-generated objectives | absent | self-assessment proposals; `source="agent"` goals under policy | a goal created by the agent with a derivation record, admitted by policy, with an approval where required |
| 4 Self-maintenance | absent | see `ARION_SELF_MAINTENANCE_DESIGN.md` | a fault detected, diagnosed, fixed in isolation, validated, rolled back on failure |
| 5 Self-modification | absent | see `ARION_SELF_IMPROVEMENT_DESIGN.md` | a candidate change that passes tests + adversarial eval + regression and is adopted under control |
| 6 Identity continuity | partial (stable ids, event lineage, policy history) | unbroken lineage across restarts and migrations; explicit policy versioning | audit trail from first event to last with no gaps; policy changes recorded, never silent |
| 7 Phenomenal consciousness | not claimed, not targeted | nothing | none available |

**A note on 6.** "Identity continuity" here is an engineering property: the same agent identity,
the same policy lineage, the same audit trail. It is not a claim that anything is experienced.
Memory persistence is not identity; a restored database is not a continuing self.

---

## 15. Interfaces and data structures (new)

```python
@dataclass(frozen=True)
class Trigger:
    trigger_id: str            # idempotency key
    kind: str                  # operator | approval | recovery | world_change | timer | self_assessment | idle
    source: str                # who/what produced it
    payload: dict              # bounded, redacted
    received_at: str
    ttl_seconds: float

@dataclass
class SelfAssessmentReport:
    report_id: str
    checks_run: list[str]
    findings: list[dict]       # check, ids, threshold, observed
    proposals: list[dict]      # kind, target, derivation, requires_approval
    read_only: bool = True

@dataclass
class ResourceBudget:
    dimension: str             # wall_clock | tool_calls | tokens | storage | concurrency | mutations
    limit: float
    used: float
    window_seconds: float
    reset_at: str

class Supervisor(Protocol):
    def admit(self, trigger: Trigger) -> AdmissionResult: ...
    def run_once(self) -> int: ...            # one bounded pass; never an unbounded loop
    def self_assess(self) -> SelfAssessmentReport: ...
    def idle_acquire(self, budget: ResourceBudget) -> int: ...
```

---

## 16. Pseudocode

```python
def run_once(self) -> int:
    # 1. bounded trigger intake
    for trigger in self.bus.drain(limit=64):
        key = trigger.trigger_id
        if self.seen(key):
            self.emit("trigger.duplicate", key=key); continue
        decision = self.admit(trigger)          # budgets, ceilings, policy
        if decision.admitted:
            self.queue.enqueue(work_row_from(trigger, decision.priority))
        else:
            self.emit("trigger.rejected", key=key, reason=decision.reason)

    # 2. claim and run at most N rows
    ran = 0
    while ran < self.max_per_pass and self.budget.has_headroom():
        row = self.queue.claim_next(self.scheduler_id, self.worker_id,
                                    lease_seconds=self.lease)
        if row is None:
            break
        try:
            self.heartbeat(row)
            self.engine.run_goal(row.goal_id) if row.goal_id else self.run_maintenance(row)
            self.queue.complete(row)
        except LeaseLost:
            self.emit("work.lease_lost", row=row.id)      # do NOT mark complete
        except RecoveryRequired as exc:
            self.queue.park(row, reason="recovery_required")
        finally:
            ran += 1
    return ran
```

```python
def idle_acquire(self, budget):
    if self.queue.has_admissible_work() or not budget.has_headroom(floor=0.5):
        return 0
    report = self.self_assess()
    did = 0
    for proposal in report.proposals:
        if proposal.kind in ("revalidate_claim", "consolidate", "prune_within_policy",
                             "read_only_research") and budget.allows(proposal.cost):
            self.queue.enqueue(maintenance_row(proposal))
            did += 1
    return did
```

---

## 17. Failure modes

| Failure | Mechanism | Mitigation |
|---|---|---|
| Busy loop | timer wake with work that immediately re-enqueues | every wake bounded; idle acquisition capped; back-off on no progress |
| Duplicate effects | row delivered twice after lease expiry | idempotence + mutation lock + recovery fence |
| Starvation | high-weight goal monopolises slots | reservation floor, ceiling, aging |
| Silent authority creep | "maintenance" acquires a mutating capability | maintenance rows are read-only by construction; admission refuses mutating maintenance |
| Runaway self-assessment | proposals create more proposals | proposals are capped per pass and never self-referential |
| Stale world assumptions | long-lived plan on changed world | `changed_since` check at every run; pause dependent goals |
| Budget exhaustion hides failure | deferred work looks "fine" | deferred rows carry a reason and appear in status |
| Identity confusion | two processes claim the same goal | goal-run lease; loss stops the invocation |
| Unattended consequential action | autonomous trigger on a mutating capability | policy: mutating capabilities require approval; issue #26 forbids unattended external actions |

---

## 18. Implementation plan (proposed; nothing implemented)

| Step | Scope | Gate |
|---|---|---|
| P0 | Supervisor process skeleton: trigger intake, admission, claim/heartbeat/release; **no new capabilities** | crash/restart matrix passes; zero duplicated effects |
| P1 | Timer-driven self-assessment, read-only, report only | reports are correct and bounded; no actions |
| P2 | Blocker recheck and resume from self-assessment | a cleared blocker resumes without a human; approvals/recovery untouched |
| P3 | Resource budgets and admission backpressure | exhaustion defers with a reason; no silent failure |
| P4 | Idle-time acquisition: re-validation, consolidation, policy pruning | budget cap respected; zero mutating calls |
| P5 | Event sources beyond the operator (webhook handlers), each explicitly authorized | idempotency and backpressure proven |
| P6 | Self-generated objectives under an explicit policy, with approval where required | every agent-created goal has a derivation and policy decision |
| P7 | 24-hour and multi-day autonomy benchmark | `ARION_AUTONOMY_BENCHMARK.md` thresholds met |

**Not to be attempted yet:** unattended external mutations, autonomous approval, autonomous
recovery acknowledgement, self-modification of production code, any claim regarding consciousness.
