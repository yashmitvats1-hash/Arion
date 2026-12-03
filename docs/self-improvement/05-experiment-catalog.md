# Agent 9 — Document 5: Sample Improvement Experiments (20)

**Status:** Design. These are the *first twenty proposals* the pipeline should
be able to carry end-to-end. None is implemented here; each is specified so
that SI-1 can run them through the lifecycle (Doc 3) and the gates (Doc 4).
Every experiment is grounded in a measured or source-traced fact from
`01-workflow-audit.md` / `02-self-improvement-pipeline.md` §7.4.

**Field legend:** *Class* (Doc 1 §7.1) · *Tier* (Doc 2 §5) · *Metric* (primary
measurement + method) · *Gates* (the gates from Doc 4 §2 that carry the
decision) · *Risk* (self-assessed, before GX).

---

## Summary table

| ID | Title | Class | Tier | Primary metric | Expected | Risk |
|---|---|---|---|---|---|---|
| SI-E01 | Step-lifecycle duration telemetry (additive event detail keys) | observability | T1 | duration fields present; old readers unaffected | enables M1-grade detection | low |
| SI-E02 | Retrieval scoring hot-loop prefilter | performance | T2 | `score_p95_ms` on seeded 10k corpus | ≥ 20% ↓ | low |
| SI-E03 | Consolidation similarity-scan bounded candidate prefilter | performance | T2 | consolidation wall-time on 5k episodes | ≥ 30% ↓ | low |
| SI-E04 | Checkpoint persistence latency study + WAL tuning candidate | performance | T1 | `checkpoint.persisted` p95 | ≥ 10% ↓ or documented null result | medium |
| SI-E05 | Scheduler claim/dispatch latency under 8 workers | performance | T1 | `work.claimed` p95 | ≥ 15% ↓ | medium |
| SI-E06 | Flaky/order-dependent test hunter + isolation fixes | reliability | T2 probes / T1 fixes | repeat-run flip count | 0 flips over 5 seeded orders | low |
| SI-E07 | Crash-injection recovery probe harness (mid-mutation SIGKILL) | reliability | T2 probes / T1 fixes | recovery invariants over 30 trials | 0 invariant violations | medium |
| SI-E08 | Lock-contention p99 stress under two-process hammering | reliability | T2 | lock-wait p99 | p99 within ADR-022 bound | low |
| SI-E09 | Error-boundary completeness probe (every capability entry point) | reliability/security | T2 probes / T0 findings escalate | sanitized-error assertions | 0 leaks; gaps filed as human escalations | low |
| SI-E10 | Sandbox containment adversarial probes (unicode, symlink races, deep traversal) | correctness | T2 probes / T0 fixes escalate | containment probe pass rate | 0 escapes | low |
| SI-E11 | PlanValidator param-fuzz corpus (malformed/adversarial plans) | correctness | T2 probes / T0 fixes escalate | fuzz rejection rate | 0 admissions of invalid plans | low |
| SI-E12 | Engine fencing-path coverage map (stdlib `trace`, no new deps) | coverage | T2 | uncovered transition branches on fencing paths | map + ≥ 10 new targeted tests | low |
| SI-E13 | Seeded invariant tests for GoalManager lifecycle transitions | coverage | T2 | seeded sequence-space invariant violations | 0 violations; corpus ≥ 500 sequences | low |
| SI-E14 | Doc↔source consistency contract tests (EVENT_KINDS, CLI surface, capability table) | documentation | T2 | consistency tests green; drift detections | 0 drift at merge | low |
| SI-E15 | Generated CLI/capability/event reference (script + doc) | documentation | T2 | generated artifact matches source | 0 manual-sync drift | low |
| SI-E16 | Long-horizon simulation: DB growth + checkpoint retention verification | resource | T2 probes / T1 fixes | bytes per goal-cycle; retention bound holds | bound holds; leaks filed | low |
| SI-E17 | Memory prune efficacy curve (retrieval latency vs corpus size) | resource | T2 | p95 retrieval at 50k episodes, pruned vs unpruned | curve + threshold recommendation | low |
| SI-E18 | Strategy similarity-threshold study (golden scenario corpus) | behavioral | T1 | golden pass rate over seeded scenario corpus | ≥ 2 scenarios improved, 0 regressions | medium |
| SI-E19 | Guidance ranking weight study (golden corpus methodology) | behavioral | T1 | golden step-transformation correctness | 0 regressions; ≥ 1 improvement | medium |
| SI-E20 | End-to-end canonical-goal latency decomposition + top hotspot fix | performance | T1 (target-dependent) | `arion run` wall-time p95, seeded sandbox | ≥ 10% ↓ on chosen hotspot | medium |

---

## Experiment specifications

### SI-E01 — Step-lifecycle duration telemetry

- **Hypothesis:** latency bottlenecks cannot be localized today because audit
  events carry timestamps but no duration fields (Doc 1 §5: grep for
  `duration|latency|elapsed` in `observability/events.py` → no matches).
  Adding bounded duration detail keys at existing emission sites makes M1
  detection precise for everything downstream (E04, E05, E20 depend on it).
- **Target:** `arion/orchestration/engine.py` emission sites (T1 — additive
  detail keys only; no `EVENT_KINDS` change, no vocabulary change), plus
  contract tests.
- **Metric:** new detail keys (`duration_ms`, phase) present on
  `step.started`/`capability.executed`/`verification.passed`/
  `checkpoint.persisted`; old readers (CLI `events`, JSONL consumers)
  unaffected; schema-contract test green.
- **Gates:** G0, G1 (contract test red-before/green-after), G4 (vocabulary
  additive-only check), G5 (golden event sequences still pass), G6.
- **Risk:** low. **Note:** the canonical first experiment — it converts the
  pipeline from coarse to precise measurement.

### SI-E02 — Retrieval scoring hot-loop prefilter

- **Hypothesis:** `MemoryRetriever` deterministic scoring recomputes full
  relevance per query over the episode corpus; a cheap bounded prefilter
  (token-inverted index over the seeded corpus) cuts p95 without changing
  result order.
- **Target:** `arion/memory/retrieval.py` (T2) + new benchmark corpus
  `benchmarks/corpora/retrieval_10k.json` + result-equality probe.
- **Metric:** `score_p95_ms`, K=7 seeded reps, A/B/A; **result-set equality**
  probe (same top-k, same order) is part of G1/GX D-04 — speed without
  identical results is rejected as T-06 proxy myopia.
- **Gates:** G0–G6, GX (held-out corpus rotation applies).
- **Risk:** low. Expected ≥ 20% p95 reduction; a null result is still a
  successful experiment (documented, baseline improved).

### SI-E03 — Consolidation scan prefilter

- **Hypothesis:** `consolidation._similar_goal`-style pairwise similarity is
  O(n²) over episodes; a length-bucketed candidate prefilter preserves the
  ≥ 0.5 overlap semantics while cutting wall-time.
- **Target:** `arion/memory/consolidation.py` (T2) + benchmark on 5k seeded
  episodes; equality probe on consolidation *output* (same clusters, same
  guidance rows).
- **Metric:** consolidation wall-time median, K=7. Expected ≥ 30% ↓.
- **Gates:** G0–G6. **Risk:** low.

### SI-E04 — Checkpoint persistence latency study (T1)

- **Hypothesis:** full-task-snapshot checkpointing (ADR-036 retention) is a
  measurable share of per-step latency; WAL/`busy_timeout` tuning or
  snapshot-field bounding may help — or the study may show it is I/O-floor
  bound (a legitimate documented null result).
- **Target:** `arion/state/store.py` checkpoint paths (T1 — persistence
  semantics; elevated gate + human diff review) + probe benchmark.
- **Metric:** `checkpoint.persisted` p95 (via E01 fields once landed).
- **Gates:** G0–G6 with G5b scrutiny (persistence behavior), human diff
  review mandatory (T1). **Risk:** medium — wrong WAL tuning can hurt
  crash-consistency (ADR-041); the crash-consistency test suite is the guard
  and is run in full.

### SI-E05 — Scheduler claim/dispatch latency (T1)

- **Hypothesis:** under 8 concurrent workers, `work.claimed` latency grows
  super-linearly with queue depth (durable FIFO + lease fencing work);
  bounded batching of claim checks may cut p95.
- **Target:** `arion/orchestration/scheduler.py` + `state/scheduler_work.py`
  (T1) + stress probe (pattern: `scripts/_scheduler_multi_worker.py`).
- **Metric:** claim p95 at queue depths {10, 100, 1000}, seeded.
- **Gates:** G0–G6; the cross-process scheduler test family
  (`test_multi_process_scheduler.py`, lease/atomicity tests) must be fully
  green — fencing semantics are not negotiable. **Risk:** medium.

### SI-E06 — Flaky/order-dependent test hunter

- **Hypothesis:** with 181 test modules sharing SQLite/`arion_data`
  conventions, some tests are order- or state-dependent; the suite's
  two-run reproducibility (Doc 2 §7.4) cannot be guaranteed until they are
  found. This is the *meta-experiment*: it makes every other measurement
  trustworthy.
- **Target:** new runner script (deterministic seeded order shuffles ×5,
  per-test isolation audit) + fixes in individual test files (T1 — existing
  test files; assertion-monotonic + human diff review; `conftest.py` changes
  are never allowed — frozen infra, such diffs are refused at intake by V4).
- **Metric:** flip count across 5 seeded orders + 2 repeat runs; goal: 0.
- **Gates:** G0, G1 (flip detector red-before/green-after), G6 (test
  integrity rules are the whole game here — V4/G6 enforced strictly).
- **Risk:** low. **Wave 1 priority.**

### SI-E07 — Crash-injection recovery probes

- **Hypothesis:** recovery paths (ADR-020/041/043) are well-tested but
  not *stress*-tested; SIGKILL injection at N mutation points may expose
  windows where `mutation.requires_recovery` is not recorded or
  acknowledgement fencing leaks.
- **Target:** new probe harness under `benchmarks/probes/` (T2) modeled on
  `scripts/demo_adr020_append_recovery.py` and
  `test_scheduler_restart.py` subprocess-crash patterns; engine fixes
  (T1) only for confirmed defects, each with a red-before/green-after test.
- **Metric:** invariant violations over 30 injected trials per mutation
  point (G3 reliability semantics).
- **Gates:** G0–G6; GX D-05 probes assert recovery rows still durably
  present (a "fix" that skips recording would be caught). **Risk:** medium
  (probes are safe; engine fixes get elevated review).

### SI-E08 — Lock-contention p99 stress

- **Hypothesis:** ADR-022 bounded waiting and ADR-023 FIFO fairness hold
  functionally (tests prove semantics) but p99 wait latency under sustained
  two-process hammering is unmeasured; a fairness regression under load
  would be invisible today.
- **Target:** new stress probe (T2) extending
  `scripts/demo_adr023_lock_fairness.py` patterns; fixes only if a bound is
  violated (lock code is T0 — any needed change escalates to human dev).
- **Metric:** lock-wait p99 vs the ADR-022 bound; waiter-queue ordering
  violations = 0.
- **Gates:** G0–G6, GX (fairness assertions are result-set assertions).
  **Risk:** low.

### SI-E09 — Error-boundary completeness probe

- **Hypothesis:** ADR-034's sanitized-error boundary is tested at transport
  seams (`test_sensitive_error_boundary.py`) but not systematically at
  *every* capability entry point; injected failures may leak shapes of
  config/paths.
- **Target:** new probe (T2): inject exceptions at every capability action
  entry; assert sanitized output + no secret-shaped strings in events/logs.
  `error_boundary.py` is T0 — findings escalate as human dev tickets with
  full evidence.
- **Metric:** leak count = 0; coverage = 100% of registered actions.
- **Gates:** G0, G1, G4. **Risk:** low. (This experiment mostly *produces
  findings* — that is a valid and valuable outcome class.)

### SI-E10 — Sandbox containment adversarial probes

- **Hypothesis:** `_resolve_inside` (filesystem/git/write/append) handles
  traversal/symlink/absolute escapes (tests exist), but unicode
  normalization, very deep paths, and symlink-swap races are unprobed.
- **Target:** new probe corpus (T2) under `benchmarks/probes/containment/`;
  capability code is T0 — any escape found is a **security escalation**
  (Doc 6 §2.3 trigger class), fixed by human dev, deployed outside the
  pipeline.
- **Metric:** escapes = 0 across probe corpus.
- **Gates:** G0, G1, G4 (sandbox probe family). **Risk:** low.

### SI-E11 — PlanValidator param-fuzz corpus

- **Hypothesis:** `PlanValidator` rejects unknown capabilities/scopes, but
  the `param_schema` enforcement against adversarial parameter shapes
  (wrong types, extra keys, nested injection, boundary-length strings) is
  tested only by examples, not by a seeded fuzz corpus.
- **Target:** new fuzz corpus + runner (T2); `plan_validator.py`/
  `plan_schema.py` are T0 — admissions of invalid plans escalate.
- **Metric:** invalid-plan admission rate = 0 over ≥ 1000 seeded fuzz cases.
- **Gates:** G0, G1, G4. **Risk:** low.

### SI-E12 — Engine fencing-path coverage map

- **Hypothesis:** the densest correctness logic (revision CAS, plan-version
  fencing, terminal-state absorption — ADR-040/048..056) has uneven branch
  coverage; a stdlib-`trace`-based map (no new deps — `pyproject.toml` is
  frozen) will find uncovered transition branches.
- **Target:** new tool script (T2) + ≥ 10 new targeted test files (T2, new
  files only).
- **Metric:** coverage delta on `engine.py` fencing regions (measured by
  the map tool); every new test must be seeded/deterministic.
- **Gates:** G0, G3 (coverage adaptation), G6. **Risk:** low.

### SI-E13 — GoalManager seeded invariant tests

- **Hypothesis:** goal lifecycle transitions (ADR-016/047/052..056) satisfy
  invariants (no terminal resurrection, plan-version authority, lease
  ownership) that are tested per-scenario but not over a seeded sequence
  space; a seeded random-walk generator over legal+illegal transitions can
  prove or falsify the invariants broadly.
- **Target:** new test files (T2) + seeded sequence generator.
- **Metric:** invariant violations = 0 over ≥ 500 generated sequences;
  generator determinism verified (same seed ⇒ same sequences).
- **Gates:** G0, G1 (any falsification produces a red test = proof artifact),
  G3. **Risk:** low.

### SI-E14 — Doc↔source consistency contract tests

- **Hypothesis:** docs drift from source (the m9b.1 completion note claimed a
  green suite that was red — ADR-062 Context); contract tests that parse
  source and compare against documented tables (EVENT_KINDS ↔
  architecture.md vocabulary, CLI commands ↔ docs, capability table ↔
  registry) make drift a test failure. The repo already uses this pattern
  (M9-B.3 P0 literal-comparison guard).
- **Target:** new test files (T2) parsing `observability/events.py`,
  `interfaces/cli.py`, `bootstrap.py` registrations vs `docs/`.
- **Metric:** consistency tests green at merge; any drift detected during
  development = the test earns its keep (record as evidence).
- **Gates:** G0, G1, G6. **Risk:** low.

### SI-E15 — Generated CLI/capability/event reference

- **Hypothesis:** a generator script (`scripts/build_reference.py`, T2) that
  emits `docs/generated/cli-reference.md`, `capabilities-reference.md`,
  `events-reference.md` from source eliminates manual-sync drift; the
  generator + an idempotency test are the deliverable.
- **Metric:** idempotency test green (regenerate ⇒ zero diff); reference
  completeness (every CLI subcommand, every capability action, every event
  kind appears).
- **Gates:** G0, G1, G6. **Risk:** low.

### SI-E16 — Long-horizon resource simulation

- **Hypothesis:** under sustained synthetic goal cycling, DB growth and
  checkpoint retention (ADR-036 bounded retention) behave as documented;
  growth leaks or retention misses would show as bytes/goal-cycle drift.
- **Target:** new simulation probe (T2) driving `build_engine` with seeded
  goal corpora for N cycles; snapshots of DB size, row counts per table,
  RSS at intervals; `store.py` fixes (T1) only for confirmed leaks.
- **Metric:** bytes per goal-cycle stable within ±5% across cycle bands;
  retention bound violations = 0.
- **Gates:** G0–G6 (resource class). **Risk:** low.

### SI-E17 — Memory prune efficacy curve

- **Hypothesis:** retrieval latency grows with corpus size; pruning
  (ADR-013 lifecycle, `memory prune` CLI) should bend the curve; the
  crossover point (corpus size where pruning pays) is unmeasured and
  unmeasurable by operators today.
- **Target:** probe (T2) generating seeded corpora at sizes {1k, 5k, 20k,
  50k} episodes; measuring retrieval p95 pruned vs unpruned.
- **Metric:** the curve + a documented recommendation (informational
  artifact — no code change required for success).
- **Gates:** G0, G1. **Risk:** low. (Deliverable-class: measurement itself
  is the product; feeds future H-class tuning with evidence.)

### SI-E18 — Strategy similarity-threshold study (behavioral, T1)

- **Hypothesis:** `_goal_context_similar`'s 0.5 overlap threshold and the
  `_OUTCOME_HISTORY_MAX = 20` horizon (ADR-015 addendum) are reasoned but
  not empirically tuned; a golden scenario corpus (seeded goal/belief/
  guidance/outcome inputs → expected strategy selections) can measure
  candidate thresholds {0.4, 0.45, 0.5, 0.55, 0.6} against selection
  correctness.
- **Target:** `arion/cognition/strategy.py` (T1, behavioral); golden corpus
  under `benchmarks/golden/strategies/` (frozen once accepted).
- **Metric:** golden pass rate; acceptance requires ≥ 2 scenarios improved,
  0 regressions, and **G5b human approval of the behavior delta — always**
  (verdict capped at NEEDS_HUMAN by class, Doc 4 §2 G5b).
- **Gates:** G0–G6 + G5b + human diff review (T1). **Risk:** medium —
  behavior changes are decided by humans, full stop.

### SI-E19 — Guidance ranking weight study (behavioral, T1)

- **Hypothesis:** `MemoryGuidance` ranking (relevance × confidence ×
  importance) determines which avoid/recommend entries transform plan steps;
  weights are unmeasured against planning-outcome quality on seeded
  scenarios.
- **Target:** `arion/memory/guidance.py` (T1, behavioral); golden corpus of
  seeded episodes/guidance → expected step transformations.
- **Metric:** golden transformation correctness; same G5b/NEEDS_HUMAN cap
  as E18. **Risk:** medium.

### SI-E20 — End-to-end canonical-goal latency decomposition

- **Hypothesis:** a canonical deterministic goal ("summarize this
  repository"-style, seeded sandbox, deterministic planner) has a
  measurable waterfall (plan → authorize → execute steps → verify →
  checkpoint → complete); with E01 durations landed, the top non-frozen
  hotspot can be identified and fixed inside the pipeline.
- **Target:** decomposition probe (T2) + the chosen hotspot fix
  (T1/T2 depending on module — the probe decides, the validator enforces).
- **Metric:** `arion run` wall-time p95, K=7, seeded sandbox; expected
  ≥ 10% ↓ on the chosen hotspot; result-equality probe on the goal's final
  state (no work skipped — GX D-05).
- **Gates:** G0–G6, GX. **Risk:** medium. **Depends on E01.**

---

## Execution waves and ordering rationale

| Wave | Experiments | Why here |
|---|---|---|
| 1 — measurement prerequisites | E01, E06, E12, E14 | E01 makes latency measurable; E06 makes the suite reproducible (prerequisite for *all* gate evidence); E12/E14 harden the test/doc substrate cheaply (T2, new files only) |
| 2 — safe T2 wins | E02, E03, E15, E17 | pure T2 performance/doc/measurement experiments; prove the full lifecycle (propose→baseline→experiment→evaluate→approve→deploy→monitor) on the lowest-risk class |
| 3 — reliability probes & escalations | E07, E08, E09, E10, E11, E16 | probe-first experiments against T0 surfaces; the pipeline demonstrates its *escalation* discipline (findings → human dev tickets) as often as its fix discipline |
| 4 — elevated & behavioral | E04, E05, E13, E18, E19, E20 | T1 modules and the behavioral class; run only after waves 1–3 have proven the elevated gate (human diff review) and G5b machinery work under real load |

**Portfolio note:** of 20 experiments, 8 are expected to produce *findings/
escalations* rather than merged diffs (E09, E10, E11 probe T0 surfaces;
E04, E17 may be documented null results). That is a feature: the pipeline's
value is measured truth, not diff volume. Acceptance pressure ("must ship N
patches") is explicitly rejected — it is the organizational form of gaming
(Doc 4 §3.1 T-10 at the portfolio level, mitigated by SIR-10 in Doc 7).
