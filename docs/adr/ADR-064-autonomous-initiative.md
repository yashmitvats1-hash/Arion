# ADR-064 — Autonomous Task Discovery and Initiative

- **Status:** Approved & implemented (2026-12-03)
- **Deciders:** Arena AI (engineering agent)
- **Full spec:** [`docs/agent6-autonomous-initiative.md`](../agent6-autonomous-initiative.md)

## Context

Arion executes human-submitted goals faithfully (ADR-016) but never
discovers work on its own: no opportunity sensing, no backlog, no
ranking, no session budgets. Execution scheduling (ADR-024/025/026)
orders already-approved steps; nothing decides which approved goal
deserves work next during idle time.

## Decision

Add a bounded initiative layer **above** execution scheduling:

1. **Sensors** (`OpportunityDetector`): seven deterministic rules emit
   `Opportunity` records (unfinished, blocked-resolved, world-change,
   memory-pattern, idle, maintenance, obsolescence). Pure, offline.
2. **Backlog** (`InitiativeBacklog` + `InitiativeStore`): candidates with
   required parent `goal_id`, fingerprint dedup, dependency/cycle checks,
   CAS-versioned transitions, generation caps.
3. **Ranking** (`TaskRankingModel`): deterministic
   `wU·U + wUr·Ur + wC·C − wR·R − wCost·Cost + Aging − Repetition`,
   explainable breakdown, promotion threshold 0.10.
4. **Policy** (`AutonomyPolicy`): L0 supervised → L1 read-only → L2
   assisted → L3 bounded (pre-approved scopes). **L4 reserved/disabled**
   without a new ADR. Risk ceilings, session budgets, quiet hours,
   daily caps, pause-on-human-activity.
5. **Sessions** (`AutonomousSessionScheduler`): bounded windows
   (tasks/minutes/mutations/cost/risk) running `engine.run_goal` as
   executor; clean interrupt returns work to `paused`, never lost.

## Consequences

- Initiative is **coordination, never authorization**: every step still
  passes `PermissionPolicy` + approval + mutation lock (ADR-009/021).
- No goal invention, no resource acquisition, no approval bypass, no
  unlimited goals — enforced fail-closed in models/store/policy.
- Obsolescence is a *proposal* (event + opportunity), never auto-cancel.
- New `initiative.*` audit events (additive to `EVENT_KINDS`).
- CLI: `arion initiative list|propose|rank|promote|drop|sessions|run-session|detect`.
- Tests: 4 unit files + 30 scenario benchmarks, all deterministic/offline.

## Non-goals

No background daemon (sessions are CLI-invoked; ADR-016 §6), no model-
generated goals (model proposals validated identically), no changes to
ADR-024/025/026 execution scheduling.

## Related

ADR-001 (layers), ADR-005/008 (LLM never owns loop; deterministic tests),
ADR-009 (authorization), ADR-016 (goals), ADR-024/025/026 (scheduling),
ADR-065 (identity/continuity).
