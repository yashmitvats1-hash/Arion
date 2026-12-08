# ROUND 2.1 — Benchmark contamination audit (Agents 14 & 15 assignment)

**Author:** Agent 15 · **Date:** 2026-12-03
**Method:** every number below was re-measured locally from the candidate's own
harness, in an isolated venv, from a `git archive` export. No branch was checked
out. No network, no model provider, no credentials.

**Verdict in one line:** the benchmark artifacts are, with one exception,
*honestly labelled* — but the headline success and cost metrics are
**structurally incapable of distinguishing accomplished work from avoided
work**, and 41.9% of the flagship cost saving comes from mechanisms that do no
work at all.

---

## 1. Inventory: what is measured vs what is specified

| Artifact | Branch | Kind | Executed? |
|---|---|---|---|
| `scripts/benchmark_agent11_resources.py` + `docs/agent-11-benchmark-results-2026-12-03.md` | `9ec54f5d` | simulation + one real engine run | **Yes** — I reproduced it |
| `docs/schemas/agent10/benchmarks.json` (B01–B25+) | `b976ac2b` | **specification** (procedure / pass_criteria / automation) | **No** |
| `docs/agent-4-long-term-memory/08-benchmarks.md` | `774aeba4` | **proof obligation / specification** | **No** |
| Agent 3 continuous-learning design | `b359d664` | design | **No** |

Verified mechanically for Agent 10: the test files its own `automation` fields
name do not exist on its branch.

```
git cat-file -e origin/arena/b976ac2b-arion:tests/test_tool_manifest_contract.py   → ABSENT
git cat-file -e origin/arena/b976ac2b-arion:tests/test_tool_envelope_derivation.py → ABSENT
```

**These are unexecuted specifications and must not be cited as measured
capability.** They are good specifications; that is a different claim.

---

## 2. Contamination finding C-1 — cost reduction that does no work

**Severity: high (metric validity). Branch: `9ec54f5d`.**

The headline is **−96.7%** simulated API spend ($59.11 → $1.94). I re-ran the
harness and decomposed the saving by mechanism:

| Workload | Unguarded | Governed | Saved | Refused | Governed tier mix |
|---|---|---|---|---|---|
| W1 read-only exploration | $19.347 | $0.000 | **$19.347** | 0/200 | `local` × 200 |
| W2 mixed mutation | $13.196 | $0.821 | $12.375 | 0/120 | `medium` 40, `small` 80 |
| W3 web-fetch heavy | $12.316 | $0.809 | $11.507 | 0/100 | `medium` 36, `small` 64 |
| W4 learning loop (repeated) | $4.620 | $0.000 | **$4.620** | **58/60** | `local` 2, **none 58** |
| W5 retry storm | $9.633 | $0.316 | $9.317 | 0/100 | `medium` 17, `small` 83 |

Two mechanisms dominate:

- **W1 — free-tier routing.** All 200 tasks routed to the `local` tier, which
  `arion/resource/pricing.py` prices at **$0.00** ("consumes the operator's own
  hardware"). 400 model calls, identical token counts, **$0.00 cost**. The
  "saving" is an accounting identity, not a measured efficiency gain.
- **W4 — refusal.** 58 of 60 tasks were **refused** (`tier=None`, 3 model calls
  total). The work was not done. Cost fell to zero because nothing ran.

```
W1 + W4 contribute $23.967 of the $57.166 total saving = 41.9%
```

**Why this is contamination rather than misconduct:** the published table
*does* show the Refused column (58) and the text *does* say "deliberate refusals
(58 repeated-experiment cycles in W4)". Agent 11 disclosed it. The defect is in
the **metric**, which aggregates dollars without normalizing by work
accomplished, and in the **headline**, which presents −96.7% as a capability
result.

**Required correction:** report cost **per accomplished, verified task**, with
refused and degraded tasks excluded from the numerator and reported separately.
A governor that refuses work must be scored as *declining work*, never as
*saving money*. Under the round's own thesis, "refused" is a non-attempt and
cannot be a success signal.

---

## 3. Contamination finding C-2 — no output-quality arm

**Severity: high. Branch: `9ec54f5d`.**

W2/W3/W5 route planning from `medium`/`large` down to `small`. The harness
measures cost, tokens, calls, attempts, latency and status — and **never
measures whether the cheaper tier's output is correct, usable, or even
different**.

`TaskOutcome.status` is one of `completed | degraded | refused | failed`,
assigned by the simulation, not by any check of the produced plan. So
"completed" here means "the simulated call returned", which is exactly the
`shape`-strength verification the round rejects.

**Required correction:** a routing benchmark must carry a quality arm — the
same tasks scored against a fixed correctness oracle at each tier — and report
`cost per correct result`. Without it, tier downgrade is unbounded and the
benchmark rewards the cheapest model that returns anything.

---

## 4. Contamination finding C-3 — the success metric is the defect under investigation

**Severity: high. Branch: `9ec54f5d`, and any harness using `task.status`.**

The real-engine section reports:

```python
task = engine.execute_goal("summarize this repository")
... "task_status": task.status.value ...
```

`task.status == "completed"` **is** the false-success signal this round exists
to fix. Any benchmark keyed on it inherits the defect.

**In fairness, I checked whether this particular run is actually contaminated.
It is not:**

```
task_status: completed | steps: 2
    0 filesystem.read list {'path': '.'}      -> succeeded
    1 filesystem.read read {'path': 'README.md'} -> succeeded
SUCCEEDED steps: 2   SKIPPED steps: 0
```

So Agent 11's §4 numbers are factually clean. The finding is that the metric is
**not robust**: it would report identical success for a run that skipped
everything. Replace `task_status == completed` with the §2.1 completion
predicate (all required steps SUCCEEDED at strength ≥ semantic), and report
`achieved / attempted / verified` as three separate counts.

---

## 5. Contamination finding C-4 — treatment confounded with the failure draw

**Severity: low (measured), methodological. Branch: `9ec54f5d`.**

The two arms use **different RNG seeds** for the simulated provider:

```python
def run_workload_unguarded(spec, seed: int = 7): ...
def run_workload_governed(spec, cost_cap, calls_cap, seed: int = 11): ...
```

`SimulatedProvider` draws failure events from `random.Random(seed)`, so the
number and placement of injected failures differ between arms. Retry counts,
attempt volume and latency — the metrics being compared — depend on that draw.
Treatment is confounded with the failure sequence.

**I quantified it rather than assuming it mattered.** Re-running the governed
arm at the matched seed 7, and sweeping seeds {7, 11, 13, 17, 23}:

| Workload | Reduction as published (seed 11) | Reduction with matched draws (seed 7) | Governed cost range across seeds |
|---|---|---|---|
| W1 | 100.0% | 100.0% | $0.000 – $0.000 |
| W2 | 93.8% | 93.8% | $0.821 – $0.821 |
| W3 | 93.4% | 93.4% | $0.809 – $0.818 |
| W4 | 100.0% | 100.0% | $0.000 – $0.000 |
| W5 | 96.7% | 96.7% | $0.316 – $0.321 |

**The confound is real but immaterial: ≤ 0.6 percentage points, and the
headline is unchanged.** I report it as a methodological fix (use one shared
seed, or pre-generate a matched failure schedule), not as an inflated result.
Overstating it would be its own contamination.

---

## 6. What is methodologically sound and should be preserved

Credit where measured:

- **Agent 11** explicitly separates *simulated* from *real*, publishes seeds,
  states the price snapshot is dated and operator-overridable, does not charge
  failed transport attempts, and reports governor overhead as real wall time.
  The disclosure is better than most benchmark reports.
- **Agent 4** (`08-benchmarks.md`) is the strongest design: it makes measurement
  a **proof obligation** ("a mechanism with no measurable downstream improvement
  is removed, not shipped"), and mandates a **memory-off control arm** so
  "memory helps" is a measured delta rather than an assumption. That is exactly
  the discipline this round needs. It is not yet executed.
- **Agent 10** specifies pass criteria and negative controls per benchmark,
  including "a declaration refusal is not a policy denial" — the same
  distinction the outcome contract requires.

**Recommendation:** adopt Agent 4's proof-obligation + control-arm structure as
the shared benchmark contract for Agents 2/3/4/5, and require every metric to
name its verification strength.

---

## 7. The shared metric definition to adopt

Replace single-number "success" and "savings" with a four-count tuple, reported
per workload and per arm:

```
attempted     = |steps dispatched|
accomplished  = |required steps with outcome SUCCEEDED|
verified      = |required steps SUCCEEDED at strength ≥ semantic|
learned       = |items satisfying PROMOTE_POSITIVE|
```

plus, reported separately and never folded into a savings numerator:

```
skipped, denied, failed, unverifiable, in_doubt, not_run, refused, degraded
```

Rules:

1. **No metric may count a non-attempt as a success.** Refusal and skip are
   reported, never scored as achievement.
2. **Cost is reported per verified accomplished task**, not per task attempted.
3. **Every arm declares its verification strength.** A `shape`-strength arm
   cannot be compared to an `independent`-strength arm as if equivalent.
4. **Memory-off control arm is mandatory** for any learning claim (Agent 4's
   rule).
5. **Deterministic and live-model results are never merged into one number.**
   Agent 12's bounded-collaboration work must report them separately; a
   deterministic-planner result is not evidence about live-model behaviour.
6. **Matched seeds across arms**, or a shared pre-generated event schedule.

---

## 8. Reproduce

```bash
git fetch origin arena/9ec54f5d-arion
mkdir -p /tmp/audit && git archive origin/arena/9ec54f5d-arion | tar -x -C /tmp/audit
cd /tmp/audit && python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/python scripts/benchmark_agent11_resources.py
```

The decomposition and seed-sensitivity scripts and their raw output are in
`evidence/benchmark-decomposition.py`,
`evidence/benchmark-agent11-decomposition.txt`, and
`evidence/benchmark-agent11-seed-sensitivity.txt`.

## 9. Unverified assumptions in this audit

- I audited the **cost/latency simulation**, not a live provider. No claim here
  is about real model quality or real prices.
- The `local` tier's $0 price is the harness's own snapshot. Whether a local
  model can actually perform these tasks is **unmeasured by anyone**, including
  me. That is precisely finding C-2.
- I did not execute Agent 4's or Agent 10's benchmarks; they have no runnable
  implementation. My assessment of them is of their **design**, not results.
- Agent 12's bounded-collaboration branch was not present among the fetched
  refs at audit time, so its deterministic-vs-live distinction is assessed
  against the round's requirement, not against its code.
