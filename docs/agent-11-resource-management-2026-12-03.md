# Agent-11 — Resource Management & Computational Efficiency

**Mission:** design a resource-aware autonomous agent that can work
continuously without wasting compute, storage, API budget, or system capacity.

**Date:** 2026-12-03 · **Branch:** `arena/9ec54f5d-arion` · **Baseline:** `8e490ef` (main)
**Companion documents:** [`ADR-064`](adr/ADR-064-resource-governor-budgeting.md) (design) ·
[benchmark results](agent-11-benchmark-results-2026-12-03.md) (measurements)

**Restriction compliance (absolute):** nothing in this change purchases
compute, acquires credentials, bypasses usage limits, or touches external
resources. The delivered `arion/resource/` package performs **zero I/O** —
no network, no subprocesses, no file writes, no credential reads. Benchmarks
run offline against simulated providers and local measurements only.

---

## 1. Audit of current resource management (task 1)

What already exists (evidence traced from source, not assumed):

| Subsystem | Mechanism | Bounded? | Evidence |
|---|---|---|---|
| In-process concurrency | `StepScheduler.max_concurrency`, bounded worker threads | yes (default 1) | `orchestration/scheduler.py` (ADR-024) |
| Cross-process work registry | durable QUEUED/RUNNING rows, leases, heartbeats, stale reclaim | yes | `state/scheduler_work.py` (ADR-025/026/042) |
| Fair shares / reservations / ceilings | per-goal weights, capacity reservations, concurrency ceilings | yes | ADR-027/029/031; `state/store.py` |
| Lock contention | bounded waiting, backoff, FIFO queues, lease ownership | yes | ADR-021/022/023/039 |
| Model transport retry | ≤ `max_retries` (default 2), deterministic backoff, 429 Retry-After honored | per call site | `intelligence/providers/openai_compat.py` (ADR-057 M1) |
| Semantic retry + fallback | ≤ 2 reprompts, then deterministic planner | per call site | `intelligence/model_planner.py` (ADR-057 M3) |
| Model output bounds | response bytes (256 KiB), JSON depth, plan steps (100), params, strings | yes | `intelligence/plan_schema.py` (ADR-057 M2) |
| Memory digest | `ContextBudget`: 5 episodes / 3 reflections / 4,000 chars | yes | `memory/models.py` (ADR-012) |
| Observations | 8 MB durable cap per observation | yes | `capabilities/observations.py` (ADR-035) |
| Checkpoints | bounded full-checkpoint retention | yes | `state/store.py:prune_checkpoints` (ADR-036) |
| Scheduler telemetry events | `prune_scheduler_events` (bounded batches) | yes | `state/store.py` (ADR-028) |
| Webhook deliveries | delivered/failed retention days | yes | `state/store.py:prune_webhook_deliveries` (ADR-059) |
| HTTP capability | 10 s timeout, 1 MB response cap, 5 redirects, no SSRF egress | per request | `capabilities/http.py` |
| **Cost / token accounting** | **none** — token metadata is emitted per call, never accumulated | **no** | grep: no accumulator anywhere in `arion/` |
| **Model choice** | **one** model for all cognitive work (`ARION_LLM_MODEL`) | **no tiering** | `intelligence/config.py` |
| **Caching** | **none** (planning, retrieval, reflection all recomputed) | **no** | no cache module exists |
| **Cumulative retry / experiment limits** | **none** (bounds are per call site only) | **no** | — |
| **Degradation under pressure** | **none** (fallback triggers on model *failure*, not resource *pressure*) | **no** | `model_planner.py` |
| **Audit event retention** | **none** — `events` table grows forever; no VACUUM | **no** | `state/store.py` (no `DELETE FROM events`) |

Measured baseline (this machine, 2 vCPU / 3.85 GiB):

- Full test suite (2,180 tests incl. 130 new): exit 0; wall ≈ 201 s,
  user ≈ 61 s, sys ≈ 30 s → the suite is **sleep-bound** (lock-contention
  tests), not CPU-bound; peak RSS ≈ 115 MiB.
- One full deterministic goal cycle (`summarize this repository`): wall
  median 0.25 s, peak child RSS 26.8 MB, **SQLite growth 425,984 bytes**.

## 2. Bottleneck analysis (task 2)

Ranked by impact on *continuous* operation:

| # | Bottleneck | Class | Evidence / magnitude | Severity |
|---|---|---|---|---|
| B-1 | Unbounded model spend: no cost accounting, single frontier-priced model for all work, per-task reflection, no caching | model cost | benchmark W1: $19.35 per 200 easy read-only tasks at frontier prices; $0 at LOCAL tier; 88% of planning calls are repeats | **High** |
| B-2 | Repeated experiments: monitoring loops re-run identical cognitive problems forever; per-call retry bounds never catch this | model cost + CPU | benchmark W4: 58/60 cycles were duplicates ($4.62 wasted per 60 cycles unguarded) | **High** |
| B-3 | Audit storage growth: ~0.42 MB SQLite per goal cycle, no retention on `events`, no VACUUM | storage | measured (benchmark §4); extrapolation: ~1 GB per 2,500 goal cycles | **Med-High** |
| B-4 | Retry storms under provider flakiness: per-call bounds (≤3 attempts) × many tasks = latency amplification | network + latency | benchmark W5: unguarded p95 54.4 s vs governed 32.9 s; 343 vs 182+ attempts | **Med** |
| B-5 | No aggregate network budget: `http.get` is bounded per request (1 MB/10 s) but nothing caps daily bandwidth/request counts | network | `capabilities/http.py` | **Med** |
| B-6 | CPU-bound local actions on 2 vCPU with GIL: `git.log` subprocess (~0.4 s), `filesystem.search` tree walks; threads don't parallelize CPU work | CPU | `capabilities/git.py`; profile figures in `resource/estimator.py` | **Med** |
| B-7 | SQLite single-writer serialization: all state + audit through one DB; lock heartbeats add write pressure | system capacity | ADR-041 WAL design; `state/store.py` | **Low-Med** |
| B-8 | Idle poll cadence: scheduler workers poll at 0.1 s; lock waiters back off bounded — minor idle CPU | CPU | `scheduler.py`, ADR-022 | **Low** |

Memory is *not* a current bottleneck at personal scale (engine peak RSS
26.8 MB; suite 113 MiB); the risk class is unbounded *accumulation* (B-3),
not working set.

## 3. Task-level resource estimates (task 3)

Design + reference implementation: `arion/resource/estimator.py` (ADR-064 D3).

- `estimate_plan(steps, goal, tier, ...)` → `ResourceEstimate`: model calls,
  tokens in/out, USD, CPU seconds, peak memory bytes, storage bytes, network
  requests/bytes, unknown-step count.
- Per-action cost profiles for the shipped capabilities; **unknown
  capabilities are conservatively penalized, never free** (fail closed).
- Mutating actions carry an expected-retry weight; token heuristics mirror
  the real prompt shapes (system prompt ≈450 tok, catalog ≈35 tok/capability,
  ≈110 tok/emitted step, reflection 1500/350, memory digest bounded by
  `ContextBudget`).
- `estimate_from_history(records)` blends **measured** step records
  (attempts/duration/storage/failures) into the statics with Bayesian
  shrinkage — the learning loop's feedback channel into estimation.
- `assess_difficulty(goal, steps)` → deterministic score in [0,1] + auditable
  factors (feeds model selection, §5).

## 4. Scheduling by task value and cost (task 4)

Design + reference implementation: `arion/resource/scheduling.py`
(ADR-064 D10.4). The ranking function:

```
priority(candidate, now) =
    (value + aging_per_second × waited) × weight
    ÷ (1 + cost_usd)^cost_alpha            # alpha default 0.5
```

- `value` ← ADR-027 goal weight × goal priority × recency of need (natural
  integration point; the weight registry already exists).
- `cost_usd` ← `monetize(estimate)`: model dollars + operator coefficients
  for CPU/network/storage (defaults 0: own hardware is free at the margin).
- **Starvation guard:** linear aging; an old medium-value item eventually
  outranks a stream of fresh cheap ones (tested).
- **Deterministic total order:** priority desc → enqueued asc → key asc;
  replayable and testable (ADR-008).
- `rank_with_budget(candidates, now, affordable)` greedily admits affordable
  candidates best-first; safe because each admission reserves atomically
  (ADR-064 D2) — skipping an unaffordable head never strands a reservation.
- This ranks work; the **durable** machinery (leases, locks, approvals,
  ceilings) still gates every dispatch. Ranking is advice, never authority.

## 5. Adaptive model selection (task 5)

`arion/resource/model_policy.py` (ADR-064 D5). Tiers LOCAL < SMALL < MEDIUM <
LARGE with a deterministic rule chain: degradation caps dominate →
difficulty-banded demand (hard ≥0.67 → LARGE; medium ≥0.34 → MEDIUM; easy →
cheapest plausible) → budget-pressure demotion (≥0.75: one tier per 0.25
excess) → downward walk over available profiles (never escalates cost) →
context-overflow flagging. Every decision carries bounded reason codes.
Benchmark effect: identical token volume, W1 cost $19.35 → $0.00 via LOCAL
routing; quality-sensitive work (W2/W3/W5) kept MEDIUM while healthy.

## 6. Local vs cloud allocation (task 6)

ADR-064 D6. `ModelProfile.placement` ∈ {local, cloud}; the OpenAI-compatible
adapter already reaches Ollama/vLLM/LM Studio, so local tiers are operationally
real today. `RoutingPolicy.local_only` (operator flag; future privacy
classifier sets it per resource) makes cloud profiles ineligible; when no
local model exists under the constraint the route degrades to **deterministic**
with reason `no_local_model_available` — graceful, and never a silent cloud
fallback (that would leak data past the constraint). With no catalog at all,
everything routes deterministic: the ADR-057 D8 floor is preserved.

## 7. Memory & cache management (task 7)

ADR-064 D8. Delivered: `BoundedTTLCache` (entry + byte ceilings, lazy TTL,
deterministic FIFO+expiry eviction, honest size hints, oversized values
skipped not thrashed) and `PlanningCache` (sha256 keys over
goal|catalog|estimator-version|tier — raw goals never appear in keys; a hit
skips the planning **call**, never validation or authorization). Measured:
88% hit rate and 88% planning-cost savings on a realistic repeat
distribution; ~13 µs per cache op.

Identified retention gaps (roadmap R-4/R-5, with precedents to copy):

- the audit `events` table has **no prune path** (~0.42 MB/goal cycle
  measured) — follow the bounded-batch pattern of `prune_scheduler_events`;
- SQLite never VACUUMs — schedule maintenance when the DB crosses a
  configured threshold;
- memory episode/reflection pruning exists (ADR-014) but is operator-driven;
  the learning scheduler (§10) should trigger it under storage pressure.

## 8. Limits for repeated experiments and retries (task 8)

`arion/resource/limits.py` (ADR-064 D7). Two brakes:

- `RetryGovernor`: sliding-window attempt bounds per scope **and** per work
  fingerprint (catches scope rotation); ADR-010 semantics enforced as
  policy — `retry_safe=False` is never retried, full stop.
- `ExperimentLimiter`: windowed per-fingerprint counters (default 2/24 h)
  over opaque goal+plan-shape hashes. Benchmark W4: 58/60 identical
  monitoring cycles refused for $0.00 vs $4.62 unguarded.

Both refuse to spend; neither can block or grant authorization. Deterministic
routes are never experiment-limited (free work must not be braked).

## 9. Graceful degradation (task 9)

`arion/resource/degradation.py` (ADR-064 D9). Five-level ladder with
hysteresis (demotion requires the score to fall 0.05 below the entry
threshold — no flapping), driven by budget fractions, optional CPU/memory
signals, and a refusal-rate signal:

| Level | Trigger | Behavior |
|---|---|---|
| FULL | <0.60 | normal operation |
| THROTTLED | ≥0.60 | concurrency ×0.5, model tier ≤ SMALL |
| REDUCED | ≥0.80 | tier ≤ LOCAL, reflection off, cache-preferred |
| ESSENTIAL | ≥0.95 | **no model spend** — deterministic planner; optional goals deferred |
| PAUSED | ≥1.05 or operator force | no new admissions; drain; notify operator |

Key safety property: **one** exhausted budget dimension tops out at
ESSENTIAL — automatic PAUSED requires *total* exhaustion (two+ dimensions at
cap) or an explicit operator `force()`. A single spent goal cap degrades that
admission only (pressure is read from a dedicated pressure scope). Benchmarks
show the ladder working: 9 tasks degraded-to-deterministic instead of failed;
zero hard failures under a $0.40 storm budget.

## 10. Budget-aware continuous learning scheduler (task 10)

ADR-064 D10 (integration plan; the pieces are implemented and tested):

1. **Gated reflection:** `ModelReflector` calls route through `admit()`;
   REDUCED+ disables model reflection; ESSENTIAL falls back to the
   deterministic reflector (free). Learning degrades *with* the system
   instead of competing against it.
2. **Budgeted catch-up:** consolidation/catch-up passes are ranked by
   `rank_with_budget` (value = recency × outstanding mass; cost = estimate);
   deterministic consolidation stays free and always runs.
3. **Measured feedback:** step records feed `estimate_from_history`, so
   future admissions price against measured reality (shrinkage keeps
   cold-start behavior identical to the static model).
4. **Storage-pressure triggers:** episode/reflection pruning (already
   implemented, operator-driven today) becomes controller-driven under
   storage pressure (roadmap R-7).

## 11. Benchmarks (task 11)

Full results, assumptions and caveats:
[`docs/agent-11-benchmark-results-2026-12-03.md`](agent-11-benchmark-results-2026-12-03.md).
Harness: `scripts/benchmark_agent11_resources.py` (offline, seeded,
reproducible). Headlines:

| Metric | Unguarded | Governed | Δ |
|---|---|---|---|
| Simulated API spend, 5 workloads (580 tasks) | $59.11 | $1.94 | **−96.7%** |
| Hard task failures | 0 | 0 | — |
| W4 repeated-experiment spend | $4.62 | $0.00 (58 refused) | −100% |
| W5 retry-storm p95 latency | 54.4 s | 32.9 s | −40% |
| Planning-cache savings (88% hit rate) | — | — | −88% on cached calls |
| Governor overhead | — | ~0.1 ms/admission (8k–12k ops/s) | negligible |
| Real engine run (no LLM) | — | 0.25 s wall, 26.8 MB RSS, 0.42 MB DB/goal | baseline |

Cost figures are **simulated** with the dated static price snapshot
(assumptions printed by the harness); overhead, engine-run, and suite numbers
are **real measurements** on this machine.

## 12. Resource optimization roadmap (task 12)

| ID | Phase | Item | Acceptance criteria |
|---|---|---|---|
| R-1 | P0 | Engine integration: planner seam admits/routes/settles via governor; per-step admission; replan re-fingerprinting (ADR-064 D11.1–2) | with a governor configured, tasks route by tier and caps bind end-to-end; with no governor, the deterministic spine is byte-for-byte unchanged (ADR-057 D8) |
| R-2 | P0 | Durable spend: persist settled totals + `day:` scopes; restart-safe accounting (recompute-from-events alternative accepted) | spend survives restart; daily caps reset on date rollover; no double-charge after crash mid-settle |
| R-3 | P1 | Multi-tier config surface (`ARION_LLM_TIERS`/local profiles) + `arion budget status|set|reset` CLI | operator can register a local+cloud catalog and see spend/levels/decisions read-only |
| R-4 | P1 | Audit-event retention: bounded-batch prune of `events` (copy `prune_scheduler_events` pattern) + operator CLI | `events` table bounded by config; recent-window audit replay intact |
| R-5 | P2 | SQLite maintenance: periodic VACUUM/WAL checkpoint when DB crosses threshold | DB size plateaus under sustained churn |
| R-6 | P2 | Estimator warm-up: feed measured step records from episodes into `estimate_from_history` | estimate error vs measured cost shrinks with sample count (benchmarked) |
| R-7 | P2 | System-pressure signals (CPU%/mem%) into the degradation controller; scheduler enforces `concurrency_scale` | pressure sample from /proc moves levels; scheduler honors caps |
| R-8 | P3 | Value model: derive goal `value` from cognitive state (horizon, world-state relevance) feeding `rank()` | ranking reflects goal importance without operator input |
| R-9 | P3 | Observability: additive event kinds (`resource.degraded`, `budget.refused`, `model.routed`) + `arion budget report` (spend by scope/tier/day) | spend report derivable from the audit trail alone |

Sequencing rationale: R-1/R-2 make the governor *operative* (it is currently
tested pure logic, deliberately not wired — engine rewiring deserves its own
reviewed milestone, matching this repo's design→implement cadence); R-4/R-5
close the storage leak; the rest compound.

---

## Deliverables index

| Mission deliverable | Where |
|---|---|
| Resource management architecture | ADR-064 (D1–D11) + `arion/resource/` package |
| Scheduling and budgeting algorithm | ADR-064 D2/D10 + `resource/budget.py`, `resource/scheduling.py` |
| Benchmark scenarios | `scripts/benchmark_agent11_resources.py` (W1–W5 + overhead + cache + real engine) |
| Cost/performance comparison | `docs/agent-11-benchmark-results-2026-12-03.md` |
| Bottleneck analysis | this document §2 (B-1…B-8) |
| Optimization recommendations | this document §12 (R-1…R-9) + ADR-064 D11 |
| Walkthrough (offline demo) | `scripts/demo_adr064_resource_governor.py` (scenarios A–G) |

**Test evidence:** 130 new deterministic tests (`tests/test_resource_*.py`:
budget 20, estimator 20, model policy 15, limits 13, cache 14, degradation
13, governor 20, scheduling 15 — incl. a concurrency test proving caps hold
under 8-thread contention). Full suite: 2,180 collected, exit 0.
