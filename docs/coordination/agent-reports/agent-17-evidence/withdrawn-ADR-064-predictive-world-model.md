# ADR-064 — A predictive world model: ex-ante expectations, scored errors, and three kinds of knowledge (M10)

> **WITHDRAWN — NUMBER NOT RESERVED (Agent 17, Round 3, 2026-12-04).**
> This document claims the number 064, which collides with three other claimants;
> the highest ratified ADR is 063. Per the central instruction, I withdraw the
> claim rather than defend it and **do not assign a replacement number** — the
> central ADR registry owns numbering. This file is retained unchanged below as
> a historical design record only.
>
> Its content is also **superseded in substance** by
> [`docs/agent17-round3-world-model-audit.md`](../../../agent17-round3-world-model-audit.md):
> the 14-table / 11-event `wm_*` schema proposed here is **over-built** for the
> four smallest useful steps (M1–M4) identified by the Round-3 held-out
> benchmark, and the Round-1 headline score this ADR cites was a **coverage
> artifact** (see §2 of that report). Nothing here was ever implemented.

- **Status:** **Proposed — awaiting review. Nothing in this ADR is implemented.** No production source, test of production behaviour, or schema change accompanies it. W0–W5 all remain unimplemented. What *is* committed: a read-only audit probe, a 30-case benchmark suite, four benchmark adapters (one wrapping the shipping runtime, one non-shipping reference prototype), and 42 new tests that exercise only those artifacts.
- **Deciders:** ChatGPT (architect/manager), Arena AI (engineering agent)
- **Branch / baseline:** `arena/640c8b53-arion`, branched from `8e490ef` (merge PR #15, `main`). Pre-existing suite: **2055 collected**. With the M10 artifacts: **2097 collected, 2095 passed, 2 skipped, 0 failed, exit 0** (212.9 s). `git diff -- arion/` is empty: no production source was touched.
- **Source of findings:** [`docs/m10-world-model-audit.md`](../../../m10-world-model-audit.md) — eight probes, each re-runnable via `scripts/audit_world_model_baseline.py` and pinned by `tests/test_world_model_audit.py`. Every property cited below was measured against the real code, not assumed.
- **Specification:** [`docs/m10-world-model-spec.md`](../../../m10-world-model-spec.md) (schemas, architecture, pseudocode, phases, invariants).
- **Benchmarks:** [`docs/m10-world-model-benchmarks.md`](../../../m10-world-model-benchmarks.md) · `benchmarks/world_model/`.
- **Comparison:** [`docs/m10-world-model-comparison.md`](../../../m10-world-model-comparison.md).
- **Risks:** [`docs/m10-world-model-risks.md`](../../../m10-world-model-risks.md).
- **Related:** ADR-003 (SQLite abstraction), ADR-005/008 (the LLM never owns the loop; offline determinism), ADR-007 (auditability), ADR-009 (authorization authoritative), ADR-010 (at-least-once execution), ADR-012/013 (memory and the learning lifecycle), ADR-014 (cognitive state / world model v1), ADR-015 (world state and long-horizon goals), ADR-016 (durable goals), ADR-019 (live re-authorization), ADR-021 (locks are coordination, never permission), ADR-028/036 (bounded retention), ADR-030 Phase D (read-only what-if dry runs), ADR-032 (runtime lifecycle), ADR-035 (durable observation contract), ADR-037 (resource presentation), ADR-060 D9 (executed ≠ achieved), ADR-061/062 (one declaration, fail closed).

---

## Context

ADR-014 named its milestone "Cognitive State / World Model v1" and ADR-015
added `WorldStateMonitor`. Both shipped and are tested. What they built is a
**descriptive** layer: what happened, what Arion believes, what the catalog
contains. Neither built a **predictive** layer, and the difference is not
cosmetic — it is the difference between reacting to the world and having a
falsifiable expectation of it.

Measured at the baseline (probe IDs from the audit):

| Probe | Measurement |
|---|---|
| P1 | 0 occurrences of `predict*`, `counterfactual*`, `calibrat*`, `causal*` in 72 runtime files; 0 prediction event kinds out of 108. The only `simulat*` hits are scheduler **capacity** dry-runs. |
| P2 | A real completed run leaves **one** environment fact (`registered_capabilities`) and **zero** facts about the two resources it touched. |
| P3 | Ten contradicting observations at confidence 0.1 against an active belief at 0.9 produce **0** new revisions; active confidence stays 0.9. Confidence cannot decrease. |
| P4 | An episode with `outcome="failed"`, `failure_category="execution"` and **no** denials derives the belief *"…is not permitted by current policy"*. |
| P5 | "is achievable" and "is not permitted" are simultaneously active for the same capability/action/resource; no contradiction check exists. |
| P6 | Three observations `up → degraded → down` leave one row, version 3, and `changed_since` returns `old_value: null`. **0 of 2** transitions reconstructable. |
| P7 | A 30-day-old catalog fact yields strategy `direct` where the truth yields `blocked_missing_capability`. `stale_facts()` has exactly one consumer: a CLI diagnostic. |
| P8 | One failed read of `docs/a.md` produces `avoid_known_failures` for `read docs/b.md` **and** for `fetch https://example.com/status`. |

Benchmarking the shipping runtime through its real components on 30 causal
cases: **0.265 overall, 60% coverage, ECE 0.391** — below a constant
"everything succeeds" predictor (0.426), because 12 of 30 questions have no
representation at all. On the questions it can express it is statistically
tied with that constant (0.441 vs 0.426).

The problem is therefore **not** that Arion predicts badly. It is that Arion
has no place to put a prediction, no way to be wrong on the record, and one
string field in which three different kinds of claim are indistinguishable.

## Decision

### D1 — Three kinds of knowledge, three namespaces, different write rules

Descriptive (what *is*), causal (what *would happen if*), and deontic (what is
*permitted*) become separate record kinds with separate admissible evidence:

- an execution failure may write descriptive and causal records, and **may
  never** write a deontic record (fixes P4);
- a denial may write a deontic record, and its missing effect data is
  **censored**, never a causal refutation;
- an association may not become a causal hypothesis without a declared
  mechanism or interventional evidence.

Procedural and preference knowledge stay in ADR-014's layers unchanged. This
extends the five-layer model; it does not replace it.

### D2 — Predictions are committed before execution and are immutable

A `Prediction` is durably inserted **before** the capability executes, keyed
`UNIQUE(task_id, step, attempt, plan_version)`, and never updated afterwards.
Scoring requires `issued_at ≤ step.started_at`. This is the anti-hindsight
guarantee and the direct analogue of the plan-version fencing discipline
(ADR-048…056).

### D3 — A prediction is scored against the state it was made in

`pre_state_fingerprint` covers the assertions the prediction depends on. A
mismatch at execution time yields `stale_prestate`, excluded from calibration.
A change-detection miss must not be laundered into a model error.

### D4 — Prediction errors are typed, attributed, and drive specific repairs

`PredictionError` carries `error_type` (`outcome_mismatch`, `effect_mismatch`,
`calibration`, `stale_prestate`, `censored`, `unverifiable`,
`attribution_conflict`), `surprise = -ln P(observed)`, per-variable effect
errors, an `attribution`, and a `resolution`. Each type repairs a different
component: a denial invalidates deontic records and touches no causal
statistics; a refuted precondition shortens a TTL and leaves the mechanism
intact; an effect mismatch refutes a contract hypothesis; a transient fault
adds low-weight evidence and creates no permanent law.

### D5 — Confidence is a decayed Beta posterior; refutation is sticky

`α = 1 + Σ wᵢ·successᵢ`, `β = 1 + Σ wᵢ·failure`, `wᵢ = 0.5^(ageᵢ/half_life)`.
Confidence can fall (fixes P3) and relaxes toward the prior without evidence.
A clean refutation moves a hypothesis to `refuted` and requires new
interventional evidence to revive — it does not merely lower a number.

The existing `persist_belief` monotone claim is **not** rewritten. It remains
the deduplication authority for ADR-014 belief statements. The posterior lives
in `wm_action_stats` / `wm_hypotheses`, and W2 makes the deriver's statements
reflect it. One authority per number (see D11).

### D6 — Causal hypotheses require mechanism, scope and falsifier

Every hypothesis names a mechanism, a narrow scope (capability, action,
resource kind, context signature), and the observation that would refute it.
Interventional, observational and censored support are counted **separately**.
Widening a scope is a new hypothesis with its own evidence, never an implicit
generalization (fixes P8).

### D7 — Simulation is pure, bounded, and advisory

`simulator.py` executes no capability, performs no I/O, mutates nothing, and
is bounded (≤8 candidates, ≤4 effect steps, ≤32 entities, no nested
simulation). It follows ADR-030 Phase D's precedent verbatim: *"read-only
dry-run … never persists anything"*. The policy mirror **predicts**
ALLOW/DENY/REQUIRE_APPROVAL and never grants; live re-authorization (ADR-019)
and the mutation lock (ADR-021) are unchanged.

### D8 — Materiality is exact dependency membership plus net change

`material ⟺ key ∈ dependencies(plan) AND current_value ≠ plan_assumed_value`.
Dependencies are published with the plan (precondition vars, predicted-effect
vars, goal-condition vars). This replaces substring matching against plan text
and goal description, and replaces version-bump counting. A round trip
`A → B → A` is two transitions and **not** material.

### D9 — Unknown is first-class; abstention is a scored answer

`value: null, status: "unknown"` propagates and is never coerced. Reliance is
gated by TTL, volatility decay and action risk: `rely` / `reobserve` /
`abstain`, with `abstain` mandatory for an unknown precondition before an
`irreversible` action. Abstention is scored in both directions: correct
refusal earns credit, refusing a well-evidenced case is a failure.

### D10 — Censored and unverifiable outcomes are never confirmations or refutations

`denied`, crashed and interrupted steps are `censored`. A capability that
returned without an establishing verification policy is `unverifiable`
(ADR-060 D9). Neither may confirm or refute a mechanism, and neither enters
calibration. This is the direct defence against learning that "crashing
predicts failure of the action".

### D11 — One authority per quantity, derived views, fail closed on ambiguity

Contracts are the only source of **structure**; `wm_action_stats` the only
source of **rates**; the predictor the only place they combine. A structural
block always dominates a statistical estimate; a statistical estimate never
edits a contract. This is ADR-061 D1's discipline applied to learning rather
than to resource declarations.

### D12 — Hybrid design; deterministic core; optional model-backed proposer

Symbolic structure + Bayesian parameter learning, stdlib only, with a
deterministic reference path (ADR-008). A neural or LLM component may exist
only as a **proposer** behind the existing `ModelRouter` seam — strictly
schema-validated, deterministic fallback, `source="model"` marked, no
authority — exactly the `RealModelPlanner` / `ModelReflector` pattern. No
neural component belongs in the core, and none is needed for any of the 30
cases.

### D13 — Phased delivery, shadow mode first

| Phase | Scope | Behaviour change |
|---|---|---|
| W0 | schema, tables, migrations, event kinds, read-only CLI | none |
| W1 | predict + commit + score, **shadow mode** | none (advice unconsumed) |
| W2 | hypotheses, attribution split, contradictions | belief statements change |
| W3 | simulation + ranking advice | planner receives advice |
| W4 | state history, dependency materiality, drift | materiality changes |
| W5 | calibration, abstention, reliance gating | planner may defer / request observation |

Each phase is tests-first and gated on its benchmark cases plus the
authority-isolation matrix. W1 is the highest-value, lowest-risk increment: it
creates the missing substrate without changing a single decision.

### D14 — The world model is informational, additive, and optional

No new capability, no new scope, no authorization change, no scheduler change.
`build_engine(cognition=False)` and every pre-existing test path behave
byte-for-byte as today. Every write uses the proven `BEGIN IMMEDIATE` +
partial-unique-index claim with loser adoption (ADR-013/014). Every table has a
bounded retention rule and an operator-invoked dry-run prune (ADR-028/036).

## Invariants (testable, numbered)

1. No world-model record is read by authorization.
2. `issued_at ≤ step.started_at`; predictions immutable after insert.
3. A prediction is scored only against its own pre-state fingerprint.
4. Exactly one prediction and one score per `(task, step, attempt, plan_version)`, cross-process.
5. Censored ≠ failed.
6. Executed ≠ achieved: `unverifiable` never confirms a hypothesis.
7. Deontic writes come only from authorization events.
8. Hypothesis scope is mandatory; no implicit widening.
9. Unknown propagates; never coerced to a convenient default.
10. Abstention is scored both ways.
11. Simulation is pure and bounded; zero capability executions.
12. Materiality is exact-dependency plus net change.
13. A deterministic reference path exists; no provider required.
14. Every table is bounded and dry-run prunable; authority tables untouched.
15. Every derived record names its provenance.

## Consequences

**Positive.** Arion can state a falsifiable expectation before acting, be wrong
on the record, and repair the specific component the error implicates. Three
measured defects (P4 attribution, P3 ratchet, P7 staleness) become testable
repairs rather than design debates. Action ranking and "is this approval worth
requesting?" become answerable. The benchmark suite makes every later claim
measurable, and the gap tests make today's behaviour impossible to misreport.

**Negative / costs.** Fourteen new tables and eleven event kinds; two update
paths that must not disagree (D11 exists to prevent that); contracts must be
written and maintained per action; declared confounders and goal conditions
are new human obligations; prediction commits add one short write per step;
the gap tests will fail when Arion improves and must be updated deliberately.

**Explicitly not claimed.** That a predictive world model yields general
intelligence, agency or consciousness. The M10 set claims only a narrow,
measured improvement in outcome prediction, causal attribution and action
selection. The reference prototype's 0.999 is a **co-designed
design-validation** figure, not a generalization measurement, and must always
be quoted with that caveat.

## Open questions to rule before implementation

- **Q1 — exploration.** Implement `assignment: randomized` in v1, or rely on
  operator decisions and natural experiments? *Recommendation: defer active
  exploration; log natural experiments only; never explore with mutating or
  irreversible actions.*
- **Q2 — goal conditions.** Operator-declared, planner-emitted-and-validated,
  or inferred from verification policy? *Recommendation: planner-emitted,
  validated against `ActionSpec`, verification policy as fallback, explicit
  `unknown` otherwise.* Blocks W3.
- **Q3 — policy mirror source.** Learn purely from authorization events, or
  also consult a read-only policy snapshot? *Recommendation: events
  authoritative for the mirror; a snapshot may be an observation, never an
  authority.*
- **Q4 — retention limits.** *Recommendation: ADR-036 pattern — 8 state-history
  versions per key, 64 predictions per task, operator prune for the rest.*

## Deferrals

Learned latent dynamics / neural world models in the core; vector embeddings
and RAG over state; multi-agent or federated world models; continuous-time
modelling; full SCM inference or probabilistic programming; automatic policy
repair; world-model-driven capability registration; active exploration.

## Verification performed for this proposal

```
.venv/bin/python scripts/audit_world_model_baseline.py --json      # 8 probes, all measured
.venv/bin/python benchmarks/world_model/harness.py --adapter all   # baseline 0.265 / reference 0.999 / null 0.426 / oracle 1.000
.venv/bin/python -m pytest tests/test_world_model_audit.py tests/test_world_model_benchmarks.py -q   # 42 passed
.venv/bin/python -m pytest -o addopts="" -q                       # 2095 passed, 2 skipped, exit 0 (212.9s)
```

(`-o addopts=""` is needed only to see the summary line: `pyproject.toml`
already sets `addopts = "-q"`, so a second `-q` suppresses it.)

No production behaviour was modified. The reference prototype is not imported
by `arion/` (asserted by test), and the three model adapters provably never
read the benchmark answer key (AST check).
