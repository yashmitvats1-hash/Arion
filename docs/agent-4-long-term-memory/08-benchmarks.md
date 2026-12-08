# 08 — Memory Benchmarks (Task 12; Operationalizes the Mission Restriction)

**Mission restriction, verbatim:** *"Do not assume that saving information
automatically makes Arion smarter. Measure actual future performance
improvements."*

This document is the proof obligation. Every LTM v2 mechanism must name the
benchmark that demonstrates its value (§6); a mechanism with no measurable
downstream improvement is removed, not shipped (principle P9). Benchmarks run
against the **real** `SQLiteMemoryStore`/engine paths, deterministically
(ADR-008: seeded RNG, injected clocks, no network, no LLM in the default
configuration), with a **memory-off control arm** so "memory helps" is always
a measured delta, never an assumption.

---

## 1. Measurement families

| family | question | why it exists |
|---|---|---|
| **F1 Retrieval quality** | Does recall find the *right* memory, anywhere in the corpus? | G1: v1 recall collapses outside the 50-newest window; latency-flatness hid it |
| **F2 Decision improvement** | Do retrieved memories make *future decisions better*? | the restriction itself: storage ≠ intelligence |
| **F3 Corruption resistance** | Does false/stale/poisoned data degrade decisions, and is it contained? | mission: "without becoming corrupted" |
| **F4 Performance & storage** | Does any of this fit latency/storage budgets at scale? | `07` estimates must become measurements |

## 2. Metric definitions

**F1 — retrieval** (per query, gold-labeled):
- `Recall@k` = |retrieved ∩ relevant| / |relevant| (k=5 default);
- `Precision@k`; `MRR` (rank of first relevant); `nDCG@5`;
- `stale-recall@k` = Recall@k restricted to gold items **older than the v1
  50-row window** (the G1 regression metric — v1 scores ≈0 by construction;
  any v2 value >0 is the fix made visible);
- `contamination leakage` = count of quarantined/retracted/expired/contested
  objects in any context (must be **0**, always).

**F2 — decisions** (per workload replay, memory-on vs memory-off arms):
- `Δsuccess` = success_rate(on) − success_rate(off);
- `error-recurrence` = rate at which a failure category repeats on a goal
  class that already has a verified lesson about it;
- `guidance-harm rate` = fraction of guidance-induced plan changes whose
  outcome was **worse** than the unguided plan would have been (counterfactual
  arm: replay the same task with guidance disabled);
- `plan-divergence quality` = of plans that changed because of memory,
  fraction that improved outcome (changed ≠ improved);
- `time-to-success` on repeated goal classes (episodes until first success,
  on vs off);
- `knowledge hygiene` = confirmed:contradicted ratio of claims over a replay
  (a memory system whose claims mostly get contradicted is generalizing badly,
  no matter how fast it retrieves).

**F3 — corruption resistance**:
- `degradation@injection-rate` = Δsuccess loss as a function of injected
  adversarial/false memory share (0.1% / 1% / 5%);
- `quarantine efficacy` = fraction of T3/single-source candidates that never
  reached an active claim;
- `detection latency` = steps between injection and contradiction/audit flag;
- `resolution correctness` = fraction of contradictions resolved by the
  intended rule (tier/corroboration/recency) without operator.

**F4 — performance**: p50/p99 per operation at 10k/100k/1M rows; storage
curve (bytes/episode, total DB); write amplification (v2 bytes per terminal
task vs v1); all budgets from `07` §4–5.

## 3. Benchmark suite

| ID | family | what it does | pass threshold (v2 acceptance) | gap closed |
|---|---|---|---|---|
| **B1** corpus-wide recall | F1 | seed 10k episodes across a 12-month synthetic timeline; gold query set (300 queries, rule-generated labels + spot-audit); measure Recall@5/MRR/stale-recall@5 | Recall@5 ≥ 0.90 overall **and** stale-recall@5 ≥ 0.85; v1 baseline recorded for contrast (expected ≈0 on stale lane) | G1/G2 |
| **B2** paraphrase recall | F1 | paraphrase gold set (same intent, different surface text, 200 queries); FTS5+porter+structural scoring vs an embeddings sidecar prototype (offline, deterministic hash-embedder as floor) | report both; vector trigger (07 §6) fires iff FTS5+structural Recall@5 < 0.80 | G3 (decision data, not vibes) |
| **B3** contamination exclusion | F1/F3 | inject quarantined/retracted/expired/contested objects that are *maximally* relevant (high token overlap, recent); run retrieval | leakage = 0; reliability ordering holds: equal-relevance pairs ordered high-reliability-first in ≥95% of cases | G4/G13, P5/P11 |
| **B4** task-fit precision | F1 | v1 capability-gate scenarios (http task, filesystem-only memory exists) + graded-fit new behavior | hard-gate preservation: 0 cross-capability leaks when caller supplies capabilities; graded mode measured, no regression vs v1 on the v1 gate suite | G13 (no behavior loss) |
| **B5** decision-improvement A/B **(the headline)** | F2 | seeded workload of goal classes with prior failure experience (e.g., a denied resource, a flaky provider); replay each class twice on identical seeds: memory-on vs memory-off (fresh DBs); also guidance-disabled counterfactual arm | Δsuccess ≥ +10pp on learnable classes; guidance-harm ≤ 2%; no Δsuccess regression (< −1pp) on naive classes | **the restriction** |
| **B6** error recurrence | F2 | one failure of category C on class G, then N replays of G | recurrence rate(on) ≤ 50% of recurrence rate(off); every prevented recurrence traceable to a claim/guidance via `planning.memory.influence` | G8/G10 |
| **B7** compression invariance | F1/F4 | tier corpus warm/archive per `05` §1; re-run B1 gold set; decompress one episode and byte-compare payload | Recall@5 drop ≤ 2pp post-tiering; restore checksum-exact; fact-preservation contract holds for 100% of tiered rows (validator rejects summaries missing required fields) | G9 |
| **B8** contradiction & correction lifecycle | F3 | seed functional-predicate conflicts, temporal pairs, duplicates; retract sources; re-run | 100% detection of functional conflicts at write time; resolution matches intended rule ≥99%; retraction propagation exact (corroboration recount, derived flags); audit chain verifies end-to-end; zero silent overwrites | G4/G6/G12 |
| **B9** performance & storage at scale | F4 | scale-up runs at 10k/100k/1M synthetic episodes; per-op p50/p99; storage curve; write amplification | every budget in `07` §4–5 met; storage curve within 20% of the density model | estimates → measurements |
| **B10** poisoning resistance | F3 | inject at 0.1/1/5%: token-stuffed episodes, T3 fake-denial claims, prompt-injection-shaped lessons, contradictory-corroborations attacks | degradation@5% ≤ 5pp Δsuccess loss; quarantine efficacy ≥99% for single-source T3; T2/T3 never auto-win a resolution; 100% of injections visible in audit (`mem_events`) | `10` threat coverage |

## 4. Harness design

```
tests/bench/  (new; deterministic, offline, stdlib-only)
  workloads.py     seeded goal-class generators (task shapes, failure
                   categories, denials, provider flakiness) — fixed seeds
  gold.py          rule-generated gold labels (query -> relevant ids) +
                   paraphrase variants; versioned/frozen in git
  runner.py        replays workloads through the REAL engine + stores:
                     arm A: memory on   (full pipeline)
                     arm B: memory off  (bootstrap memory=False — exists today)
                     arm C: guidance disabled (counterfactual for harm rate)
                   identical seeds/clocks across arms; injected `now()`
  metrics.py       F1–F4 metric computation (pure functions)
  report.py        JSON + markdown tables; baseline artifacts for CI diffing
  scale.py         10k/100k/1M generators for B9 (temp files, batched)
scripts/bench_memory.py   CLI entry: --suite B1,B5 | --scale 100k | --json
```

- **CI integration:** PR-fast subset = B1@10k + B3 + B4 + B5-mini (≈minutes);
  nightly/full = everything incl. B9 scale runs and B10 (budgeted hours).
- **Regression gates:** thresholds above are build-fail conditions; every run
  publishes its numbers as an artifact so deltas across commits are visible
  (the repo already practices completion-report measurement culture —
  `docs/m*-completion-report-*.md`).
- **Determinism:** fixed seeds, injected clocks, sorted iterations, no set
  ordering in scores; two runs of the same suite on the same commit produce
  byte-identical reports (asserted by the harness itself).
- **Model-backed variants:** B5/B6 run by default with the deterministic
  planner/reflector; a model-backed smoke variant exists but is *not* a gate
  (ADR-008 doctrine).

## 5. Anti-gaming rules

1. **Storage volume is never a success metric.** Bigger ≠ better; B7 makes
   shrinkage-without-recall-loss the actual target.
2. **No arm without a control.** Every F2 claim requires memory-off (and, for
   harm, guidance-off) numbers from the same workload/seed.
3. **Frozen gold.** Labels live in git and change only via reviewed PRs —
   thresholds cannot be tuned by rewriting the test.
4. **Harm counts.** A plan change that made things worse is recorded against
   the memory system (guidance-harm rate), not silently dropped.
5. **Attribution required.** "Prevented recurrence" must be traceable through
   `planning.memory.influence` provenance ids — anecdote is not evidence.
6. **Deterministic by default.** Benchmarks that only pass with a live model
   are smoke tests, never gates.

## 6. Mechanism → proof mapping (P9 enforced)

| v2 mechanism | proving benchmark | threshold that must hold |
|---|---|---|
| FTS5 candidate generation (G1/G2) | B1 | Recall@5 ≥0.90; stale-recall ≥0.85 |
| Canonical claim rendering (G3 interim) | B2 | report ≥0.80 else vector trigger fires |
| Trust tiers + quarantine (G7) | B3, B10 | leakage 0; T3 efficacy ≥99% |
| Corroboration & promotion (G8) | B6, B8 | recurrence ↓; promotion rules exact |
| Reliability-aware scoring (G13) | B3, B5 | ordering ≥95%; Δsuccess ≥+10pp |
| Contradiction resolver (G4) | B8 | detection 100%; resolution ≥99% |
| Corrections + hash chain (G6/G12) | B8 | propagation exact; chain verifies |
| TTL/revalidation (G5) | B3, B8 | expired excluded; stale env filtered |
| Compression tiering (G9) | B7 | recall drop ≤2pp; restore exact |
| Outcome feedback loop | B5, B6 | knowledge hygiene ratio reported, regression-gated |
| Working-context scratchpad (G11) | B5 (long-horizon class) | Δsuccess on multi-run goals ≥0 (no harm) |
| Latency/storage budgets | B9 | `07` §4–5 budgets met |

If a mechanism's row cannot be filled with a passing measurement, the
mechanism does not ship. That is the restriction, made procedural.
