# ADR-PENDING — Resource Governor: budgeting, estimation, adaptive model routing, graceful degradation

> **NUMBERING NOTE (Round 3, 2026-12-04).** This document was provisionally
> numbered **ADR-064** in Round 1. That number collides with
> `ADR-064-in-doubt-mutation-fencing.md` on the Agent-1 integration branch
> (PR #30), and the Round 3 directive requires ADR numbering to be resolved
> through a documented **central decision**, not independently invented
> numbers. The file is therefore renamed to `ADR-PENDING-…` and every
> in-code reference reads "ADR-PENDING Dx" until the central registry
> assigns the real number (mechanical renumber: one `sed` over
> `arion/resource/`, `tests/test_resource_*`, `docs/`, `scripts/` — see
> `docs/agent11-round3-resource-governor-validation.md` §Integration).
> Decision identifiers (D1…D11) are stable and unaffected by renumbering.
> Historical Agent-11 reports keep their original "ADR-064" mentions as
> evidence of what was written at the time.

- **Status:** Proposed — number pending central assignment; reference
  implementation landed with this ADR (`arion/resource/`, 199 tests across
  12 suites as of Round 3, `scripts/benchmark_agent11_resources.py`);
  engine/CLI/storage integration is the follow-on milestone (D11) and is
  explicitly NOT wired this round (Round 3 restriction).
- **Date:** 2026-12-03 (renumber-pending revision 2026-12-04)
- **Deciders:** Arena AI (engineering agent, Agent-11 mission:
  resource management and computational efficiency)
- **Baseline:** `8e490ef` (main). Full suite green: 2,180 collected
  (2,050 pre-existing + 130 Agent-11), exit 0.

---

## Context

Arion's correctness spine is mature: bounded concurrency (ADR-024/026),
weighted fair shares (ADR-027), reservations (ADR-029), ceilings (ADR-031),
bounded lock waiting (ADR-022/023), bounded outputs (ADR-057 M2), bounded
retry per call site (ADR-057 M1/M3), deterministic fallback (ADR-057 M3),
and bounded memory digests (ADR-012). What it does **not** have is any
notion of *spend*. The Agent-11 audit (full analysis in
`docs/agent-11-resource-management-2026-12-03.md`) found:

1. **No cost accounting anywhere.** The provider adapter emits token metadata
   (`model.response.received`) but nothing accumulates it; there is no dollar
   figure, no cap, no report. A continuously running agent can spend
   unbounded money.
2. **One model, no choice.** `ARION_LLM_MODEL` selects a single model for
   every cognitive call: easy read-only summarization and hard migration
   design pay the same frontier price, and there is no local/cloud placement
   policy even though the provider is OpenAI-compatible (Ollama/vLLM/LM
   Studio work today with zero policy).
3. **No caching.** Identical planning problems are re-solved (and re-paid)
   on every recurrence; measured cache effectiveness on a realistic repeat
   distribution is 88%.
4. **Retries bounded per call site, never cumulatively.** Transport retries
   (≤2) and semantic retries (≤2) are per invocation; nothing bounds repeated
   *experiments* (the same goal re-run forever by a monitoring loop) or
   cross-scope retry storms.
5. **No degradation ladder.** Model failure falls back to deterministic
   planning (good!), but resource *pressure* (budget nearly spent, disk
   filling, CPU saturated) changes nothing — Arion either runs full speed or
   fails.
6. **Unbounded audit growth.** ~0.42 MB of SQLite rows per goal cycle
   (measured); checkpoints/observations/scheduler events/webhook deliveries
   all have retention (ADR-035/036/059), the main `events` table has none.

The mission constraints are absolute and shape every decision below: Arion
must never autonomously purchase compute, acquire credentials, bypass usage
limits, or use external resources without authorization.

## Governing invariant

> **The governor coordinates and budgets spend. It never authorizes work.**

Exactly the scheduler's rule (ADR-024/026) extended to resources: the
governor decides *whether spend is allowed* and *which model does the
cognitive work*; it can never grant, deny, or bypass a permission, an
approval, or a mutation lock. Every admitted step still passes live
authorization end-to-end. The deterministic spine (ADR-057 D8) is the
zero-cost floor every degraded route lands on — degradation removes spend,
never safety.

Second invariant (mission restrictions, enforced structurally): the whole
package is **pure logic** — stdlib only, no network, no credentials, no
subprocesses, no purchases. Prices are a static, dated, operator-overridable
planning snapshot; the governor can only ever *refuse* spend, never acquire
anything.

---

## Decision

### D1 — One facade: `ResourceGovernor.admit()`

`arion/resource/governor.py` composes every mechanism into one decision per
candidate plan:

```
admit(goal, steps, scope, fingerprint) -> Admission
  1. pressure   = used-fractions of the PRESSURE scope's ledgers
  2. level      = DegradationController.evaluate(pressure sample)
  3. difficulty = assess_difficulty(goal, steps)          [D3]
  4. estimate   = estimate_plan(steps, ...)               [D3]
  5. route      = select_route(difficulty, level, pressure, catalog) [D5/D6]
  6. reserve    = worst-case model spend + local spend     [D2]
  7. experiments= ExperimentLimiter.note(fingerprint)     [D7]
  -> Admission(allowed, route, level, estimate, reservations, reason)
```

Settlement is explicit: `record_model_usage` / `record_local_usage` commit
ACTUALS against the worst-case reservations; `release_admission` cancels
deferred work. `status()` returns a bounded, JSON-safe snapshot (ids, counts,
fractions, levels, reason codes — never prompts, outputs, or credentials).

### D2 — Budgets are reserves, not meters

`BudgetLedger` (D2, `budget.py`) accumulates usage per `Dimension`
(tokens_in/out, model_calls, cost_usd, cpu_seconds, memory_bytes,
storage_bytes, network_requests/bytes) with **reserve → commit(actual) →
release** semantics:

- `reserve` is an atomic worst-case hold; exceeding a cap raises typed
  `BudgetExhaustedError` and changes nothing (no partial state).
- `commit` settles with the actual; an actual that would breach the cap is a
  typed refusal that leaves the reservation pending (the caller releases and
  hard-stops) — the ledger never silently absorbs an overshoot.
- Reservations are single-use state machines; double-settle and
  release-after-commit are typed errors.
- `BudgetRegistry` holds scoped ledgers (`global`, `goal:<id>`,
  `day:<date>`, ...), bounded by `max_scopes` with deterministic eviction
  that **never** evicts a ledger with usage or pending reservations (losing
  an in-flight ledger would resurrect overspending).

Pressure for degradation is read from a dedicated **pressure scope** (default
`global`), never from the admission's own scope: one goal exhausting its cap
degrades *that admission* (reservation refusal), it must not pause the whole
system.

### D3 — Estimates are heuristics with honest constants

`estimator.py` produces a `ResourceEstimate` (model_calls, tokens in/out,
cost_usd, cpu_seconds, peak memory, storage, network) from plan shape:

- Per-action `StepCostProfile`s for the shipped capabilities (filesystem
  read/list/write/append, search, git.log, http.get); unknown capabilities
  get a **conservative** profile plus a penalty — never a free pass.
- Mutating actions carry an expected-retry weight; `http.get` carries the
  only network bytes.
- Token heuristics mirror the real prompt shapes (system prompt ≈ 450 tokens,
  catalog ≈ 35 tokens/capability, memory digest bounded by `ContextBudget`,
  ≈110 tokens per emitted plan step, reflection pass 1500/350).
- `estimate_from_history` blends MEASURED step records (attempts, duration,
  storage, failures) into the statics with Bayesian shrinkage
  (`history_blend_weight`): cold start = static, warm system = measured. This
  is the estimator half of the learning loop (D10).
- `assess_difficulty` returns a deterministic score in [0,1] + auditable
  factor list (step count, mutating/network steps, hard/easy keyword class,
  goal length, dependency width). Determinism is a feature: routing is
  replayable and testable (ADR-008).

### D4 — Pricing: a static, dated, overridable snapshot

`pricing.py` ships `PriceTable.planning_snapshot()` — USD per 1M tokens per
tier (local $0 marginal / small / medium / large), `as_of` documented,
`register()` for operator overrides with real contract prices. Unknown tiers
fail closed (never default to $0). The table is a *planning* instrument: no
network, no billing APIs, no purchases (mission restriction).

### D5 — Adaptive model selection: difficulty-banded tier routing

`model_policy.py` routes each task to a `ModelTier` (LOCAL < SMALL < MEDIUM <
LARGE) with a deterministic, auditable rule chain:

1. Degradation caps dominate: THROTTLED → ≤SMALL, REDUCED → ≤LOCAL,
   ESSENTIAL/PAUSED → deterministic (no model spend).
2. Demand: hard difficulty (≥0.67) → LARGE; medium (≥0.34) → MEDIUM; easy →
   cheapest plausible (LOCAL when present, else SMALL). Easy work never pays
   frontier prices.
3. Budget pressure ≥0.75 demotes demand one tier per 0.25 excess.
4. Unavailable tiers are walked **downward** (toward cheaper/more-local);
   the safe fallback direction is never cost escalation.
5. `context_overflow_truncation_expected` is reported when the estimate
   exceeds the profile's context window — silent overflow is how token bills
   explode.

Every decision carries bounded reason codes. An empty catalog routes
deterministic (ADR-057 D8 preserved); an unresolvable demand with no
available profile under the constraints raises `ModelPolicyError` (fail
closed — an unroutable task must not look free).

### D6 — Local/cloud placement is a constraint, not a preference

`RoutingPolicy.local_only` (operator flag, or any future per-resource
sensitivity classification) makes cloud profiles ineligible. When no local
model exists under the constraint, the route degrades to **deterministic**
with reason `no_local_model_available` — graceful, never a hard failure, and
never a silent cloud fallback (that would leak data past the constraint).
Placement metadata (`local`/`cloud`) lives on `ModelProfile`, so a future
privacy classifier only needs to set the flag; the routing machinery does not
change.

### D7 — Two distinct brakes: retries and experiments

`limits.py`:

- `RetryGovernor`: sliding-window attempt bounds per scope AND per work
  fingerprint (catches scope rotation), with ADR-010 semantics enforced as
  policy: `retry_safe=False` actions are **never** retried, full stop.
- `ExperimentLimiter`: bounded per-fingerprint counters over a window
  (default 2 per 24 h). An "experiment" is one cognitive attempt at a goal
  fingerprint (goal + plan shape); re-running an identical experiment that
  produced no new information is the classic continuous-operation waste —
  W4 in the benchmark shows 58/60 cycles refused for $0. Fingerprints are
  opaque caller-supplied hashes; this module never sees prompts.

Limits bound *repeated* work; budgets (D2) bound *cumulative* spend. Both
are coordination: they refuse to spend; neither can block or grant
authorization.

### D8 — Memory & cache management: bounded everything

- `BoundedTTLCache`: entry-count AND byte ceilings, lazy TTL expiry,
  deterministic eviction (expired first, then oldest-inserted), honest
  caller-supplied size hints, oversized values skipped instead of thrashing.
  LRU rejected (R3): FIFO is predictable and the measured hit-rate
  difference on the benchmark distribution is second-order.
- `PlanningCache`: keys are `sha256(goal | catalog fingerprint | estimator
  version | tier hint)` — the raw goal never appears in a key (privacy,
  bounded size). A cache **hit skips the planning call, never validation or
  authorization**: the returned plan still passes `PlanValidator` against
  the LIVE registry before execution (ADR-011 unchanged).
- Retention gaps the design calls out for the integration milestone (not
  silently fixed here): the audit `events` table has no prune path
  (measured ~0.42 MB/goal cycle), and SQLite never VACUUMs. Both are
  roadmap items R-4/R-5 with the same bounded-batch pattern as
  `prune_scheduler_events` (ADR-028).

### D9 — Degradation ladder with hysteresis

`degradation.py` maps a pressure sample to five levels:

| Level | Trigger (score) | Actions |
|---|---|---|
| FULL | < 0.60 | none |
| THROTTLED | ≥ 0.60 | concurrency ×0.5, tier cap SMALL |
| REDUCED | ≥ 0.80 | tier cap LOCAL, reflection off, cache-preferred, concurrency ×0.25 |
| ESSENTIAL | ≥ 0.95 | no model spend (deterministic planner), optional goals deferred |
| PAUSED | ≥ 1.05 (total exhaustion) or operator force | no new admissions, drain in-flight, notify operator |

Score = max(budget fractions, cpu%, mem%, refusal signal), with each
*additionally* exhausted dimension adding +0.05 — **one** spent cap tops out
at ESSENTIAL (1.00); automatic PAUSED requires total exhaustion or an
operator. Hysteresis (demote only 0.05 below the entry threshold) prevents
level flapping on noisy signals. `force()` is the operator override and is
visible in snapshots (`forced` vs `automatic_level`).

### D10 — Budget-aware continuous learning

The learning loop (ADR-013/015) is the main *consumer* of steady-state
compute after task execution. Design (integration milestone wires it):

1. **Gated reflection:** `ModelReflector` calls go through
   `admit()`; at REDUCED+ reflection is off (`LEVEL_ACTIONS`), at ESSENTIAL
   the deterministic reflector runs (free). Learning degrades in step with
   everything else instead of competing with it.
2. **Budgeted catch-up:** consolidation/catch-up passes (`memory.learning.catchup`)
   are scheduled by `rank_with_budget` over candidate learning actions,
   value = recency × outstanding-mass, cost = estimate; the deterministic
   consolidation path stays free and always runs.
3. **Measured feedback:** step records (attempts/duration/storage/failures)
   feed `estimate_from_history`, so estimates — and therefore future
   admissions — converge toward measured reality (shrinkage keeps cold-start
   behavior identical to the static model).
4. **Value/cost scheduling (task 4):** `scheduling.py` ranks candidates by
   `value × weight / (1 + cost)^alpha` with linear aging (starvation guard)
   and deterministic tie-breaks; `value` takes ADR-027 goal weights and goal
   priority, `cost` comes from `monetize(estimate)` (model dollars +
   operator local-cost coefficients). `rank_with_budget` greedily admits
   affordable candidates best-first; deferred work keeps priority order and
   re-ranks next cycle.

### D11 — Integration plan (follow-on milestone, NOT in this change)

This ADR lands the governor as tested pure logic. Wiring is deliberately
sequenced after review:

1. **Planner seam:** `RealModelPlanner` consults an optional governor before
   each router call (admit → route → record usage); tier-specific routers are
   built from one `ModelCatalog` (env/config surface extension:
   `ARION_LLM_TIERS` / `ARION_RESOURCE_*`). Deterministic spine unchanged
   when no governor is configured (same rule as ADR-057 D8).
2. **Engine seams:** per-step `admit()` before dispatch; settlement from
   existing step telemetry; `run_goal` replans re-fingerprint to hit the
   experiment limiter.
3. **Storage:** persist spent totals + `day:` scopes across restarts
   (recompute-from-events is the durable alternative; ledger itself stays
   in-process); add `events` prune + periodic VACUUM (R-4/R-5).
4. **CLI:** `arion budget status|set|reset`, `arion resource degrade
   force|clear` (operator actions only — the governor never self-authorizes
   an override).
5. **Events:** additive vocabulary (`resource.degraded`,
   `budget.refused`, `model.routed`) via the ADR-033 contract process.

---

## Invariants (testable; grounded in `tests/test_resource_*.py`, 130 tests)

1. The governor never authorizes: no code path in `arion/resource/` calls
   policy, approval, or lock machinery (structurally true — the package
   imports only `arion.state.models` id/time helpers).
2. Spend is never silent: every refusal raises a typed error or produces a
   `reason` code on the Admission; overshoot commits are refused and
   reservations released, never absorbed.
3. Caps hold under concurrency: 8 threads × 200 reservations on a 500-unit
   cap never exceed the cap (tested).
4. Unknown means conservative: unknown capabilities are penalized, unknown
   tiers/prices fail closed, unknown budget scopes without a default fail
   closed — nothing defaults to free or unlimited.
5. Deterministic routing: same inputs ⇒ same route and same rank order
   (no wall-clock dependence in decisions; clocks are injected seams).
6. Bounded metadata only: decisions, snapshots, and cache keys carry ids,
   counts, tiers, fractions, hashes — never prompts, model outputs, file
   contents, or credentials.
7. Degradation removes spend, never safety: every degraded route still
   enters the same engine pipeline with the same authorization
   (deterministic planner is a first-class plan source, ADR-057 M3).
8. One exhausted budget dimension can never auto-PAUSE the system
   (PAUSED needs total exhaustion or operator force).
9. No external effects: the package performs no network I/O, no subprocesses,
   no file writes, no credential reads (mission restrictions, structurally
   enforced — the only imports are stdlib + `arion.state.models`).
10. Governor overhead stays negligible: ~0.1 ms/admission measured
    (benchmark section 2), so per-step gating is always affordable.

## Security & restriction compliance

- **No purchases/provisioning:** pricing is a static table; the package has
  no I/O at all.
- **No credentials:** nothing in `arion/resource/` reads or stores keys;
  `ModelProfile.name` is a model id, not an endpoint or secret.
- **No usage-limit bypass:** retry/experiment limits *add* bounds; the
  governor cannot raise an operator cap at runtime (caps come from config
  construction only; `BudgetLedger.reset` is an explicit operator action).
- **No unauthorized external resources:** deterministic fallback and cache
  hits reduce external dependence; `local_only` placement constrains data
  egress to model providers.

## Rejected alternatives

- **R1 — Token-bucket rate limiter instead of budgets.** Rate limits shape
  bursts; Arion's problem is cumulative spend and repeated experiments over
  days. Reservations + windows cover both; a rate limiter covers neither.
- **R2 — Hard-fail on budget exhaustion.** Violates the graceful-degradation
  mission and wastes completed work. Exhaustion degrades the route
  (deterministic) and refuses only local-spend caps, which are operator
  hard limits.
- **R3 — LRU cache.** Touch-order makes eviction history-dependent and
  harder to test; FIFO+TTL eviction is deterministic and the benchmarked
  hit-rate delta is second-order.
- **R4 (deferred) — Auto-PAUSE on first exhausted dimension.** A single
  goal-level cap should not stop the whole system; ESSENTIAL is the automatic
  end of the ladder, PAUSED is total exhaustion or operator intent.
- **R5 — Live price fetching from provider APIs.** Network dependency +
  credential surface for a planning figure; the static dated snapshot with
  `register()` overrides is honest and offline-safe.
- **R6 — Governor inside the authorization path.** Would invert ADR-009
  (policy is registry-declared, human-approvable); the governor sits
  strictly upstream as spend coordination.
- **R7 — Per-task subprocess isolation.** Real CPU/memory isolation, but it
  abandons the in-process engine, the durable lock authority, and the
  single-writer SQLite design for a problem (resource accounting) that is
  solved at the scheduling layer. Revisit only if untrusted capabilities
  arrive.

## Consequences

- Arion gains a single, testable answer to "may this run, on what model, at
  what level, and why" — with measured overhead (~100 µs) that makes
  per-step gating viable.
- Benchmarks (this branch): −96.7% simulated API spend across five workload
  patterns at zero hard failures; 88% planning-cache savings on repeated
  goals; retry-storm p95 latency −40%.
- The deterministic spine remains the floor: with no governor configured,
  nothing changes (ADR-057 D8 preserved byte-for-byte).
- Cost: one new package (~2,900 LOC incl. docstrings + 130 tests), a new config surface to
  design in the integration milestone, and the honest caveat that estimates
  are heuristics until history blending warms up.

## Related

- ADR-005/011 (ModelRouter abstraction — the governor routes *within* it)
- ADR-008 (deterministic testing — routing/ranking determinism)
- ADR-009 (authorization unchanged — governor is not an authority)
- ADR-010 (execution semantics — `retry_safe=False` never retried, D7)
- ADR-012/013 (memory digests, learning loop — D8/D10 consumers)
- ADR-024/026/027/029/031 (scheduler authority model — D10 ranking feeds it)
- ADR-033 (event contracts — D11 additive vocabulary)
- ADR-035/036/059 (retention precedents — D8 gaps R-4/R-5)
- ADR-057 (model path: retry/fallback/bounds the governor builds on)
- `docs/agent-11-resource-management-2026-12-03.md` (audit + roadmap)
- `docs/agent-11-benchmark-results-2026-12-03.md` (measurements)
