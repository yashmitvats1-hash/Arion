# ARION Agent 6 — Autonomous Task Discovery and Initiative

**Status:** Implemented (ADR-064) · **Date:** 2026-12-03
**Code:** `arion/initiative/` · **Tests:** `tests/test_initiative_*.py` (incl. 30 scenarios)
**CLI:** `arion initiative list|propose|rank|promote|drop|sessions|run-session|detect`

> **Restriction honored:** Arion does not independently create unrestricted
> real-world authority, acquire resources, bypass approval, or invent
> unlimited goals. Every candidate names a user-approved parent goal;
> every step still passes live authorization.

---

## 1. Audit of existing goal/task initiation (Task 1)

| Mechanism | What exists today | Gap for initiative |
|---|---|---|
| Goal creation | `GoalManager.create_goal` via CLI `run` / `engine.submit_goal` only. `Goal.source` records origin (`cli`, …). | No autonomous goal creation — by design. Initiative must derive work *from* approved goals, never invent top-level goals. |
| Task creation | `engine.create_task` + `record_plan_version` (immutable, monotonic, replay-safe via `claim_goal_plan`). Canonical task per plan version (`canonical_exact_task`, ADR-051/053). | No backlog, no ranking, no dedup beyond plan replay guard. |
| Planning | `DeterministicPlanner` (5 of 8 actions) + `RealModelPlanner` behind `ModelRouter` (ADR-057). Planner never owns the loop (ADR-005). | Planner decomposes a *given* goal; nothing decides *which* goal deserves work next. |
| Progress | `DeterministicProgressEvaluator` → `next_action` ∈ {none, paused, await_approval, await_lock, resolve_blocker, continue, replan, complete}. Evaluated only inside `run_goal`. | No background tick: an idle system with unfinished goals does nothing until a human invokes `run_goal`. |
| World sensing | `WorldStateMonitor` (versioned facts + `changed_since` + relevance filter). | Changes are consumed only during `evaluate()`; no proactive opportunity scan. |
| Memory | `MemoryRetriever` ranks episodes for *planning context* (token overlap + capability + salience). | Ranking exists for context, not for *task selection*. No usefulness/urgency/risk/cost model. |
| Execution scheduling | `StepScheduler` (ADR-024, in-process), durable `SchedulerWork` registry (ADR-025/026), weighted shares (027), reservations (029/030), ceilings (031). | All schedule *already-approved steps*. None discovers *new work*, manages idle time, or enforces session budgets. |
| Dedup | Plan replay guard + canonical-task selection. | No candidate fingerprint, no near-duplicate or resource-conflict detection. |
| Obsolescence | Terminal states only (completed/failed/cancelled). | No staleness/invalidation detection; obsolete goals linger silently. |
| Autonomy | Binary: human invokes, or engine runs a goal to completion. | No autonomy levels, no initiative budgets, no quiet hours. |

**Conclusion:** Arion today is *reactive*: it executes human-submitted goals
faithfully and durably, but it never asks "what worthwhile work should I do
next?" Agent 6 adds that question as a bounded, auditable layer *above*
execution scheduling — without touching authorization.

## 2. Autonomous initiative vs uncontrolled activity (Task 2)

| Property | Autonomous initiative (this design) | Uncontrolled activity (forbidden) |
|---|---|---|
| Goal source | Only user-approved parent goals (`goal_id` required, fail closed) | Self-invented goals, goal drift |
| Authority | Proposes/ranks; execution still needs `PermissionPolicy` + approval + lock | Bypasses approval, mints scopes/boundaries |
| Resources | Uses only registered capabilities + configured boundaries | Acquires new scopes, network, credentials |
| Boundedness | Session budgets (tasks/minutes/mutations/cost/risk), daily caps, quiet hours | Unbounded loops, busywork, resource exhaustion |
| Repetition | Fingerprint dedup + repetition penalty + cooldown | Retry loops, duplicate work |
| Auditability | Every proposal/rank/promotion/session emits `initiative.*` events | Silent action |
| Reversibility | Read-only by default (L1); mutations need L2+ and still need approval | Irreversible mutations without consent |
| Human override | Pause-on-human-activity, human promote/drop at any level | No override, no visibility |
| Obsolescence | Proposes review; never auto-cancels | Deletes history or silently abandons goals |

**Test:** if a behavior cannot be expressed as *Opportunity → Candidate →
Rank → Policy gate → Session → Authorized execution*, it is uncontrolled
activity and is refused.

## 3. Initiative architecture (Deliverable)

```
┌──────────────────────────────────────────────────────────────────┐
│ SENSORS (OpportunityDetector) — deterministic rules, pure        │
│  unfinished · blocked_resolved · world_change · memory_pattern   │
│  idle · maintenance · obsolescence                               │
└──────────────────────────┬───────────────────────────────────────┘
                           ▼  Opportunity (informational)
┌──────────────────────────────────────────────────────────────────┐
│ GENERATOR (InitiativeBacklog.propose*) — parent goal required    │
│  approved_parent · detector · model_proposal (validated) · maint.│
│  Fingerprint + near-dup check + cycle check (fail closed)        │
└──────────────────────────┬───────────────────────────────────────┘
                           ▼  InitiativeCandidate (PROPOSED)
┌──────────────────────────────────────────────────────────────────┐
│ RANKER (TaskRankingModel) — deterministic score + breakdown      │
│  Score = wU·U + wUr·Ur + wC·C − wR·R − wCost·Cost + Aging − Rep  │
└──────────────────────────┬───────────────────────────────────────┘
                           ▼  RANKED (score persisted, CAS)
┌──────────────────────────────────────────────────────────────────┐
│ POLICY GATE (AutonomyPolicy) — autonomy level + budgets          │
│  L0: human promotes · L1: read-only auto · L2: +reversible       │
│  L3: pre-approved scopes · L4: DISABLED (needs new ADR)          │
└──────────────────────────┬───────────────────────────────────────┘
                           ▼  QUEUED (rank order, FIFO tie-break)
┌──────────────────────────────────────────────────────────────────┐
│ SESSION SCHEDULER (AutonomousSessionScheduler) — bounded window  │
│  max_tasks · max_minutes · max_mutations · max_cost · max_risk   │
│  quiet hours · daily cap · pause-on-human · clean interrupt      │
└──────────────────────────┬───────────────────────────────────────┘
                           ▼  executor(goal_id)  (normally engine.run_goal)
┌──────────────────────────────────────────────────────────────────┐
│ EXECUTION (unchanged): StepScheduler + SchedulerWork +           │
│  PermissionPolicy → Approval → Mutation lock → Capability →      │
│  Verify → Checkpoint → Memory/Cognition (informational)          │
└──────────────────────────────────────────────────────────────────┘
```

**Layer ownership (ADR-001):** initiative lives in *orchestration*
(coordination) + *cognition* (sensing). It never enters *capabilities*
or *state* authority. `InitiativeStore` is coordination state, like
`SchedulerWork` — it says nothing about permission to touch the world.

**Key invariants:**
- **Parent-goal rule:** `InitiativeCandidate.goal_id` is required; empty
  raises `ValueError`/`InitiativeStateError` (fail closed). No code path
  creates a top-level goal.
- **Authorization separation:** initiative events carry IDs/scores only —
  never scopes, grants, or approvals. `can_auto_promote` is not
  `authorize`.
- **Determinism:** sensors, ranking, dedup, and session planning are pure
  functions of durable inputs (plus injected clock). No model, no
  randomness. The whole pipeline runs offline (ADR-008).
- **Durability:** candidates/sessions are SQLite rows with CAS versions
  and validated transitions (`CANDIDATE_TRANSITIONS`), mirroring
  `TASK_TRANSITIONS` / `GOAL_TRANSITIONS`.

## 4. Opportunity detection (Task 3)

`OpportunityDetector.scan_all` runs seven deterministic sensors:

1. **Unfinished objective** — active goal whose `ProgressResult.next_action`
   ∈ {continue, replan} with pending tasks. Mirrors the evaluator's
   relevance filter (unrelated world facts never trigger).
2. **Blocked resolved** — `blocked` goal with zero remaining blockers
   (the `recheck_blockers` seam: capability now registered, approval no
   longer pending, lock free, recovery acknowledged).
3. **World change** — material changes only: `registered_capabilities`
   (all active goals) or fact keys mentioned in the goal/plan text.
4. **Memory pattern** — ≥3 failures/denials for the same goal → preventive
   work (threshold-based, never single-episode).
5. **Idle opportunity** — zero active work + non-empty backlog.
6. **Maintenance** — stale facts (≥7d), expired approvals, orphan tasks.
   Maintenance candidates are *check* tasks (read-only); any mutation
   still needs approval.
7. **Obsolescence** — no progress ≥14d or world-invalidated goal → emits a
   *proposal* to review. The detector never cancels.

Sensors emit `Opportunity` records (kind, goal_id, bounded summary,
evidence dict). They never execute, never authorize, never write goals.

## 5. Prioritized backlog architecture (Task 4)

`InitiativeStore` tables (same DB file, WAL, thread-safe):

```sql
initiative_candidates (
  candidate_id PK, description, goal_id NOT NULL, origin, status,
  usefulness, urgency, risk, cost, confidence, score, score_breakdown,
  capabilities, resources, depends_on, fingerprint, rationale,
  opportunity_id, attempts, last_attempt_at, created_at, updated_at, version)
initiative_sessions (
  session_id PK, started_at, completed_at, status, reason,
  candidate_ids, tasks_run, mutations, total_cost, detail)
```

**Lifecycle:** `proposed → ranked → queued → running → completed|failed`,
with `dropped` (rejected) and `superseded` (replaced) as terminal exits
and `paused` for interrupted sessions. Transitions are validated against
`CANDIDATE_TRANSITIONS` and CAS-guarded by `version` (mirrors ADR-040).

**Ordering:** `list_queued` returns score-desc, `created_at`-asc (FIFO
tie-break). Aging (+0.01/hour, cap +0.10) prevents starvation; the
repetition penalty (−0.05/failure, cap −0.25) prevents loops.

**Caps (anti-unbounded-growth):** `max_candidates` (default 50),
`max_active_goals` (default 10). `propose` refuses when at cap (fail
closed) — initiative can never grow the backlog without bound.

## 6. Task-ranking model (Deliverable; Task 5)

```
Score = wU·Usefulness + wUr·Urgency + wC·Confidence
        − wR·Risk − wCost·Cost + AgingBonus − RepetitionPenalty
clamped to [0,1]; promotable iff Score ≥ 0.10
```

| Factor | Meaning | Source (deterministic) |
|---|---|---|
| **Usefulness** (0..1) | Progress toward the approved parent goal | Goal progress delta, preference alignment, plan-step coverage |
| **Urgency** (0..1) | Time-sensitivity | Blocker age, deadline proximity, world-change recency |
| **Risk** (0..1) | Harm potential if executed | `ActionSpec.risk` + `side_effects` via `estimate_risk_cost`; unknown → 0.9 (fail closed) |
| **Cost** (0..1) | Resource/time consumption | Step count + side-effect class; unknown → 0.9 |
| **Confidence** (0..1) | Likelihood of success | Memory/belief provenance, planner determinism, prior outcomes |

**Weights** (positive weights sum to 1.0; risk/cost are penalties):
L0/L1: U 0.40, Ur 0.30, C 0.30, R 0.15, Cost 0.10.
L2/L3: U 0.35, Ur 0.35, C 0.30, R 0.15, Cost 0.10 (urgency weighted more
when acting without a human watching). Operator-overridable; validated.

**Explainability:** every score persists a `score_breakdown` (per-term
contributions, weights, age, prior failures). `arion initiative rank`
prints the score; the breakdown is in the store + `initiative.candidate.ranked`
event. **Hard gates run before scoring:** dedup, dependency cycle,
autonomy ceiling, session budget. A high score never grants permission.

`estimate_risk_cost(capabilities, action_specs)` maps declared metadata:
`none→0.1, low/read_only→0.2, medium/mutating→0.6, high/irreversible→0.9`;
missing metadata fails closed to 0.9/0.9.

## 7. Generation from approved long-term goals (Task 6)

Only goals the user approved (any `source`, status active/paused) may be
parents. Generation templates (deterministic; model proposals must pass
the same validator):

- **Continue-next-step** — outstanding plan steps of the latest version.
- **Replan-step** — failed task / material world change.
- **Verify-step** — re-observe stale facts the plan depends on.
- **Preventive-step** — memory pattern (recurring failure) → guard task.

Each candidate records: parent `goal_id`, `origin`, rationale, required
capabilities, resources, estimated risk/cost, and `opportunity_id` when
sensor-derived. **Model proposals** (`origin=model_proposal`) are
validated identically (parent required, dedup, cycle, caps) — a model can
*suggest* work but can never *authorize* it or invent a parent goal.
The deterministic path always exists (ADR-008).

## 8. Preventing repetitive/pointless generation (Task 7)

1. **Fingerprint dedup** (exact): SHA-256 over goal + sorted tokens +
   capabilities + resources. Same fingerprint + live status → refused.
2. **Near-duplicate** (≥0.7 Jaccard token overlap + capability overlap,
   same goal) → refused with reason.
3. **Repetition penalty** in ranking (−0.05 per prior failure on the
   fingerprint, cap −0.25) + `MIN_PROMOTION_SCORE` (0.10): low-value
   busywork is dropped, not run.
4. **Cooldown via attempts:** `attempts`/`last_attempt_at` are durable;
   repeated failures decay the score until human review.
5. **Caps:** backlog/active-goal/session caps bound total generation.
6. **Idle-empty no-op:** no backlog + no unfinished goals → no session,
   no candidates (S02).

## 9. Deduplication and dependency detection (Task 8)

`arion/initiative/dedup.py` (pure, deterministic):

- `is_duplicate(a, b)` — exact fingerprint → near-duplicate → distinct.
  Different parent goals are never duplicates.
- `resource_conflicts(candidate, live)` — shared mutation resources must
  serialize (same resource as live work → queue behind, never duplicate).
- `detect_dependencies(candidates)` — explicit `depends_on` + same-goal
  resource ordering (later-created depends on earlier). `has_cycle`
  rejects cycles (fail closed); `topological_order` yields a
  deterministic execution order (dependencies first).

The store enforces exact-fingerprint dedup at insert; the backlog enforces
near-dup + cycle checks at propose; promotion re-checks dependencies
(dependency must be terminal before the dependent runs).

## 10. Obsolescence handling (Task 9)

`scan_obsolescence` flags goals with no progress ≥14 days or invalidated
by world facts. The output is an `obsolescence` Opportunity + an
`initiative.goal.obsolescence_proposed` event — **a proposal, never an
action**. The goal stays active/paused/blocked until a human (or, at L3
with pre-approved scope, a human-confirmed policy) cancels it via the
existing `GoalManager.cancel`. History is never deleted; cancelled goals
remain queryable. This preserves ADR-016's "terminal states have no
outgoing transitions" while giving initiative a voice.

## 11. Autonomous session scheduler (Deliverable; Task 10)

`AutonomousSessionScheduler` sits **above** `StepScheduler`/`SchedulerWork`:
initiative decides *which goal next*; execution decides *how each step runs*.

**Session budget** (`SessionBudget`): `max_tasks` (≤20), `max_minutes`
(1–120), `max_mutations` (≤10), `max_cost` (≤10), `max_risk` (≤1).
**Policy gates:** daily session cap, quiet hours (UTC), pause-on-human-
activity. **Planning** is deterministic: rank order, skip over-budget /
over-risk candidates (never fail the whole session for one candidate).
**Execution:** claim → `executor(goal_id)` → complete/fail per candidate;
executor exceptions are isolated (FAILED, session continues). **Interrupt:**
human activity between tasks stops cleanly; claimed-but-unrun candidates
return to `paused` (resumable), never lost. Sessions are durable rows
(`initiative_sessions`) with start/complete events.

**Relationship to existing schedulers:** no changes to ADR-024/025/026
semantics. Initiative sessions reuse `engine.run_goal` as the executor,
so all lock/approval/verification/recovery machinery applies unchanged.

## 12. Autonomy and safety boundaries (Deliverable)

| Boundary | Enforcement |
|---|---|
| No goal invention | `goal_id` required (fail closed); no API creates top-level goals |
| No resource acquisition | No new scopes/boundaries/capabilities; `estimate_risk_cost` fails closed |
| No approval bypass | Risk above level ceiling stays RANKED; `REQUIRE_APPROVAL` always routes to human |
| No unlimited goals | `max_active_goals`, `max_candidates`, `max_sessions_per_day` caps |
| No self-modification | Policy is operator-owned config; initiative cannot edit it |
| L4 disabled | `AutonomyLevel.L4_RESERVED` raises in `AutonomyPolicy.__post_init__` |
| Auditability | `initiative.*` events for every transition (IDs/scores only) |
| Human override | `promote`/`drop` CLI at any level; pause-on-human-activity |

**Autonomy levels:** L0 supervised (propose only) → L1 read-only auto →
L2 assisted (low-risk reversible, mutations ≤2/session) → L3 bounded
(pre-approved scopes, mutations ≤5/session) → L4 reserved (disabled).
Risk ceilings: L0 0.0, L1 0.25, L2 0.65, L3 0.85. Default is **L0**;
`arion initiative run-session` defaults to L1 read-only.

## 13. Tests (Task 11)

- **Unit:** ranking determinism/order/breakdown/aging/repetition/threshold
  (`test_initiative_ranking.py`); dedup/dependencies/cycles
  (`test_initiative_dedup.py`); backlog/policy/caps/transitions
  (`test_initiative_backlog.py`); sessions/idle/interrupt/conflict/shortage
  (`test_initiative_scheduler.py`).
- **Idle periods:** S01/S02 (session starts iff backlog non-empty).
- **Interrupted work:** human-active → no session; mid-session interrupt →
  `paused`, resumable, never lost.
- **Conflicting objectives:** rank order + FIFO tie-break; resource
  conflicts serialize.
- **Resource shortages:** `max_tasks`/`max_cost`/`max_risk`/mutation
  budgets; daily cap; quiet hours.

## 14. 30 scenario benchmarks (Deliverable)

All deterministic, offline, in `tests/test_initiative_scenarios.py`.

| # | Scenario | Expected |
|---|---|---|
| S01 | Idle + queued work | Session runs 1 task |
| S02 | Idle + empty backlog | No session (no pointless work) |
| S03 | Unfinished objective | Detected |
| S04 | Completed goal | No opportunity |
| S05 | Blocked, blockers cleared | Detected |
| S06 | Capability change | World-change opportunity |
| S07 | Unrelated world change | No opportunity |
| S08 | 3 repeated failures | Memory-pattern opportunity |
| S09 | Stale facts | Maintenance opportunity |
| S10 | Stale goal (30d) | Obsolescence *proposal* only (goal unchanged) |
| S11 | L0 | Never auto-promotes |
| S12 | L1 read-only | Auto-promotes |
| S13 | High risk at L1 | Blocked (approval preserved) |
| S14 | Empty parent goal | Refused (no goal invention) |
| S15 | Duplicate candidate | Refused |
| S16 | Low-value candidate | Dropped (usefulness gate) |
| S17 | Ranking order | Useful+urgent first |
| S18 | Aging | Old work gains score (cap +0.10) |
| S19 | Repetition | Failures decay score (cap −0.25) |
| S20 | `max_tasks=1` | Session plans 1 candidate |
| S21 | Mutating risk at L1 | Blocked |
| S22 | Quiet hours (02:00 UTC) | No session |
| S23 | Daily cap reached | No session |
| S24 | Human active | No session |
| S25 | Executor raises | Candidate FAILED, session continues |
| S26 | Dependency cycle | Detected (fail closed) |
| S27 | Unknown capability | Risk/cost fail closed to 0.9 |
| S28 | L4 requested | Refused (needs new ADR) |
| S29 | Backlog at cap | Generation refused |
| S30 | Full pipeline | Opportunity→candidate→rank→promote→session runs |

## 15. Implementation roadmap (Deliverable; Task 12)

| Stage | Autonomy | Entry criteria | Exit criteria | Status |
|---|---|---|---|---|
| **0 — Supervised** | L0 | This ADR merged; CLI + events live | Human promotes ≥10 candidates; dedup holds | ✅ Implemented |
| **1 — Read-only initiative** | L1 | Stage 0 metrics clean; session budgets reviewed | 30 scenarios green; no approval bypass in audit | ✅ Implemented (default for `run-session`) |
| **2 — Assisted** | L2 | Stage 1 + reversible-mutation verification (ADR-060) proven | Mutations ≤2/session; recovery gates hold | Implemented, opt-in |
| **3 — Bounded** | L3 | Stage 2 + pre-approved scopes configured by operator | Scope audit clean; obsolescence proposals reviewed | Implemented, opt-in |
| **4 — Reserved** | L4 | **New ADR + explicit human re-authorization** | — | ⛔ Disabled |

**Next steps (not in this milestone):** background daemon trigger for
sessions (currently CLI-invoked; no daemons per ADR-016 §6), per-goal
initiative weights (reuse ADR-027), and model-proposal generation behind
the existing `ModelRouter` with deterministic validation.

## 16. Files

- `arion/initiative/models.py` — levels, candidates, opportunities, sessions
- `arion/initiative/ranking.py` — deterministic scoring + risk/cost estimation
- `arion/initiative/dedup.py` — fingerprint/near-dup/dependencies/cycles
- `arion/initiative/detector.py` — seven opportunity sensors
- `arion/initiative/policy.py` — autonomy levels, ceilings, budgets, caps
- `arion/initiative/store.py` — durable backlog + session registry (SQLite)
- `arion/initiative/backlog.py` — propose → rank → promote pipeline
- `arion/initiative/scheduler.py` — bounded autonomous sessions
- `arion/observability/events.py` — `initiative.*` event kinds (additive)
- `arion/interfaces/cli.py` — `arion initiative …` commands
- `docs/adr/ADR-064-autonomous-initiative.md` — decision record
