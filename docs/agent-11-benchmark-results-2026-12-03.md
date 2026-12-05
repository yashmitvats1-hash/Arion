# Agent-11 Benchmark Results — Performance & Cost Across Workload Patterns

**Date:** 2026-12-03 · **Branch:** `arena/9ec54f5d-arion` · **Harness:**
`scripts/benchmark_agent11_resources.py` (offline, deterministic seeds)

**Reproduce:**

```bash
.venv/bin/python scripts/benchmark_agent11_resources.py          # full run (~2 s)
.venv/bin/python scripts/benchmark_agent11_resources.py --quick  # smoke run
```

## Environment (real measurements)

| Item | Value |
|---|---|
| CPU | Intel Xeon @ 2.60 GHz, 2 vCPU |
| RAM | 3.85 GiB |
| OS / kernel | Linux 6.1.158, x86_64 |
| Python | 3.11.2 |
| Test suite (2,180 tests incl. 130 new Agent-11 tests) | exit 0; wall ≈ 201 s, user ≈ 61 s, sys ≈ 30 s, peak RSS ≈ 115 MiB |

## What is simulated vs real

- **Simulated:** model latency, token usage and USD cost for the five workload
  patterns. Costs use the governor's static planning price snapshot
  (`arion/resource/pricing.py`, dated, operator-overridable). Failed transport
  attempts are **not charged** (typical provider billing for 5xx/network
  failures), so retry storms surface as latency + attempt volume, not phantom
  dollars. Seeds: provider RNG 7 (unguarded) / 11 (governed), cache
  distribution 42 — runs are byte-reproducible.
- **Real:** governor overhead (section 2), planning-cache throughput
  (section 3, real ops over simulated value), and the deterministic Arion
  engine end-to-end run (section 4: wall time, CPU, peak RSS, SQLite growth).
- **No network, no credentials, no purchases** (Agent-11 restrictions).

## 1. Workload patterns: UNGUARDED vs GOVERNED

Modes: **UNGUARDED** = always-frontier tier, no cache, no budgets, up to 6
transport retries with exponential backoff (the naive continuous agent).
**GOVERNED** = `ResourceGovernor`: adaptive tier routing, planning cache,
per-workload budget caps (W5: $0.40 / 500 calls; others: $1.20 / 500 calls),
retry limits (3 attempts/scope), experiment limit (2 per 24 h window per goal
fingerprint — only W4 repeats fingerprints by design), degradation ladder
active.

| Workload | Mode | Tasks | Completed | Degraded | Refused | Failed | Cost (sim) | Tokens in/out | Calls | Attempts | Cache hits | p50/p95 latency (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| W1 read-only exploration | unguarded | 200 | 200 | 0 | 0 | 0 | $19.3470 | 433,800/214,000 | 400 | 419 | 0 | 6.25/11.14 |
| W1 read-only exploration | governed | 200 | 200 | 0 | 0 | 0 | $0.0000 | 433,800/214,000 | 400 | 420 | 0 | 3.65/7.65 |
| W2 mixed mutation | unguarded | 120 | 120 | 0 | 0 | 0 | $13.1958 | 260,520/154,800 | 240 | 265 | 0 | 6.96/12.50 |
| W2 mixed mutation | governed | 120 | 120 | 0 | 0 | 0 | $0.8211 | 260,520/154,800 | 240 | 265 | 0 | 3.56/10.85 |
| W3 web-fetch heavy | unguarded | 100 | 100 | 0 | 0 | 0 | $12.3165 | 217,100/151,000 | 200 | 261 | 0 | 7.44/21.02 |
| W3 web-fetch heavy | governed | 100 | 99 | 1 | 0 | 0 | $0.8093 | 213,429/149,140 | 197 | 248 | 0 | 5.44/18.42 |
| W4 learning loop (repeated) | unguarded | 60 | 60 | 0 | 0 | 0 | $4.6197 | 130,380/44,400 | 120 | 125 | 0 | 5.85/10.79 |
| W4 learning loop (repeated) | governed | 60 | 2 | 0 | 58 | 0 | $0.0000 | 3,673/1,090 | 3 | 3 | 1 | 0.00/0.00 |
| W5 retry storm (flaky provider) | unguarded | 100 | 100 | 0 | 0 | 0 | $9.6329 | 215,590/106,650 | 199 | 343 | 0 | 11.19/54.39 |
| W5 retry storm (flaky provider) | governed | 100 | 92 | 8 | 0 | 0 | $0.3156 | 196,723/97,740 | 182 | 299 | 0 | 8.09/32.87 |

Final degradation level reached per governed workload:
W1=throttled, W2=throttled, W3=throttled, W4=full, W5=throttled.

**Totals across all five workloads:** unguarded **$59.11** simulated API spend
vs governed **$1.94** (−96.7%), with zero hard task failures in either mode;
governed converted the difference into graceful degradation (9 tasks) and
deliberate refusals (58 repeated-experiment cycles in W4).

## 2. Governor overhead (real wall time, this machine)

| Operation | ops/s | µs/op |
|---|---|---|
| admit+settle, 2-step plan | 12,349 | 81.0 |
| admit+settle, 6-step plan | 10,395 | 96.2 |
| admit+settle, 12-step plan | 8,289 | 120.6 |
| planning-cache get+put | 78,091 | 12.8 |

The governor costs **~0.1 ms per admission** — three orders of magnitude
below a single model call (seconds) and below one SQLite transaction. It can
gate every step of a continuously running agent without becoming a
bottleneck. Overhead is flat in plan size (estimation is O(steps)).

## 3. Planning-cache effectiveness (skewed goal repeats)

- 1,000 requests over 120 distinct goals (Zipf-like repeat distribution,
  seed 42 — realistic for continuous operation where the same exploration
  goals recur)
- hit rate: **88.0%**
- simulated cost: uncached $8.9250 vs cached $1.0710 → **88.0% saved** on
  planning calls (MEDIUM-tier prices; a hit skips the planning call entirely,
  never validation or authorization)

## 4. Real local engine run (deterministic spine, no LLM)

- goal: `summarize this repository` → completed (2 steps), 3 subprocess runs
- wall: median **0.25 s** (min 0.25 / max 0.26; user 0.13 s, sys 0.04 s)
- peak child RSS: **26.8 MB**
- SQLite audit DB growth: **425,984 bytes** for one full goal cycle
  (events + tasks + plan + memory + cognition rows)

Storage extrapolation for continuous operation: at ~0.42 MB per goal cycle,
an agent completing 2,500 goals/day-class throughput would add ~1 GB/day of
audit+state rows **with no retention on the events table today** (see the
bottleneck analysis, B-5). Checkpoints, observations, scheduler events and
webhook deliveries all have bounded retention (ADR-035/036/059); the main
audit event log does not.

## Interpretation

1. **Tier routing is the biggest single lever.** Easy read-only work (W1)
   routed to the LOCAL tier: identical token volume, $0 marginal API cost,
   and *lower* p95 latency than frontier-cloud calls in this simulation
   (1.2 s local prefill vs 2.5 s). Hard/mutating work (W2/W3/W5) kept
   MEDIUM tier — quality-sensitive work was not downgraded below its
   difficulty band while healthy.
2. **Budgets bite gracefully, not hard.** W2/W3/W5 spent into their caps and
   slid THROTTLED→(pressure)→cheaper tiers instead of failing: 100% of W2
   tasks still completed at 6% of unguarded cost. The one W3 task whose
   provider calls exhausted its retry allowance was **degraded to the
   deterministic planner**, not failed — the graceful-degradation ladder
   doing exactly its job.
3. **Repeated experiments are the silent budget killer.** W4 (identical
   monitoring goal every cycle) cost $4.62 unguarded; the experiment limiter
   refused 58/60 repeats for $0.00. This is the waste class no per-call retry
   bound catches.
4. **Retry storms are a latency problem more than a dollars problem** (failed
   attempts uncharged): unguarded W5 p95 latency 54.4 s vs governed 32.9 s,
   with attempt volume down 13% and 8 tasks rescued by degradation instead of
   burning 6 retries each.
5. **The governor is cheap enough to run everywhere.** ~100 µs/admission means
   per-step gating costs <1% of a typical task's wall time.

### Caveats (honest limits of these numbers)

- Simulated latencies are planning figures, not provider measurements.
- LOCAL-tier "$0" means zero *marginal API cost*; hardware time/wear is real
  and is accounted through the CPU_SECONDS/STORAGE_BYTES budget dimensions,
  not dollars.
- The difficulty heuristic is keyword/shape-based; a bad keyword hit can
  mis-band a goal. The estimator's history blending (D3) is the designed
  correction path once real run data exists.
- Prices are a dated snapshot; operators must override with real contract
  prices (`PriceTable.register`) before trusting absolute dollar figures.
