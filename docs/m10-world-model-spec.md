# M10 — Arion World Model: Research and Implementation Specification

**Agent 17 · Tasks 2–9 and 12 · Status: SPECIFICATION (design only).**
**Normative decisions:** [`coordination/agent-reports/agent-17-evidence/withdrawn-ADR-064-predictive-world-model.md`](coordination/agent-reports/agent-17-evidence/withdrawn-ADR-064-predictive-world-model.md) (PROPOSED).
**Audit this builds on:** [`m10-world-model-audit.md`](m10-world-model-audit.md).
**Benchmarks:** [`m10-world-model-benchmarks.md`](m10-world-model-benchmarks.md) · 30 cases, executable.
**Model comparison:** [`m10-world-model-comparison.md`](m10-world-model-comparison.md).
**Limits and risks:** [`m10-world-model-risks.md`](m10-world-model-risks.md).

No production source is changed by this document. A non-shipping reference
prototype lives in `benchmarks/world_model/adapters/reference_v1.py` so the
design's claims are measured (0.999 on the suite) rather than asserted.

---

## 0. Non-claims

This specification does **not** claim that a predictive world model yields
general intelligence, agency, or consciousness, and no part of the design
should be read as evidence for any of those. What is claimed is narrow and
testable: *recording falsifiable expectations before acting, scoring them
afterwards, and conditioning planning on the result* reduces repeated
avoidable failures and improves action selection on the benchmark families
listed in §11. Nothing here grants Arion a goal it did not already have, a
permission it was not granted, or an inner life.

## 1. What a world model means for a software agent (Task 2)

A robot's world model predicts sensor readings. A software agent's world is
different in five ways that change the design:

| Property | Physical world | Arion's world |
|---|---|---|
| Observability | partial, noisy sensors | mostly **exact but expensive**: a read returns the truth, yet costs an authorized action |
| Dynamics | continuous, autonomous | mostly **discrete and agent-caused**: the biggest source of change is Arion's own mutations |
| Exogenous change | weather, physics | other processes, operators, CI, remote services, lock holders, policy edits |
| Rules vs regularities | one physics | **two regimes**: a *deontic* layer (policy, boundaries, approvals) that is authoritative and can change instantly, and a *causal* layer (filesystem, network) that is empirical |
| Reversibility | often irreversible | declared per action (`reversible`, `idempotent`, `retry_safe`, `side_effects`) |

**Definition adopted.** A world model for Arion is a durable, provenance-carrying
structure that supports four operations:

1. **ESTIMATE** — maintain a typed, timestamped, confidence-weighted belief
   about the current state of entities it acts on, with `unknown` as a
   first-class value.
2. **PREDICT** — before executing an action, emit a falsifiable expectation
   over its outcome and its effects, with a probability distribution and an
   explicit abstention option.
3. **SCORE** — after execution, compare expectation to observation, record a
   typed prediction error, and update only the parameters that the error
   implicates.
4. **SIMULATE** — answer "what would happen if…" over actions, policies and
   preconditions *without executing anything*, to rank candidates and to
   decide whether an approval request is worth making.

Plus one cross-cutting duty: **DETECT** when the environment changed, whether
Arion caused it, and whether the change invalidates a live plan.

**What it is not.** It is not a transcript, not a vector store, not a
simulation of the whole machine, and not an authority. It is a bounded set of
scoped, falsifiable claims about the parts of the world Arion touches.

**Success criterion (operational).** Arion should be able to answer, with
provenance and a calibrated probability: *"If I run this step now, what will
happen, what will change, how sure am I, and what observation would change my
mind?"* — and be measurably wrong less often over time.

## 2. Three kinds of knowledge, kept apart (Task 3)

The audit's sharpest finding (D4) is that Arion collapses three different
kinds of claim into one `Belief.statement` string. The design separates them
into three namespaces with **different write rules and different lifecycles**.

| Kind | Question | Example | Admissible evidence | Lifecycle | May be revised by |
|---|---|---|---|---|---|
| **Descriptive** | what *is* | "`notes.txt.size` = 10 as of T" | capability observations, operator statements | expires (TTL + volatility decay) | a newer observation |
| **Causal** | what *would happen if* | "appending N bytes to an existing file increases its size by N" | action contracts, interventions, scoped outcome statistics | refutable, never expires by age alone | refutation, drift, scope change |
| **Deontic** | what is *permitted* | "`filesystem:write` is not in `allowed_scopes`" | authorization events **only** (`permission.checked`, `permission.denied`, `approval.*`) | invalidated instantly on policy change | a new authorization event |

**Write rules (fail closed):**

- A `failed` episode may write **descriptive** and **causal** records. It may
  **never** write a deontic record. (Fixes D4 / WM-10.)
- A `denied` episode may write a **deontic** record and a descriptive record
  about the denial. It may **not** write a causal record about the action's
  effect, because the action never ran — the effect is *censored*, not
  observed. (This is the selection effect behind WM-17.)
- A correlation between two observations may write an **association** record.
  It may not write a causal hypothesis without either (a) a declared
  mechanism from the action contract, or (b) interventional evidence. (§5.)
- Nothing in any of the three namespaces is read by `PermissionPolicy`.

**Procedural and preference knowledge stay where they are.** Reflections,
guidance and `Preference` are unchanged; the world model consumes them as
advice and cites them as provenance. The five-layer ADR-014 model is extended,
not replaced.

**Contradiction is explicit.** Two active claims of the same kind about the
same subject with incompatible content produce a `Contradiction` record naming
both, their evidence counts and their recency. Resolution is by evidence
weight and recency, never by rule order, and an unresolved contradiction
lowers confidence and raises abstention probability. (Fixes D5.)

## 3. Representation: entities, states, events, actions, outcomes (Task 4)

All schemas are JSON objects with string keys, bounded, and JSON-serializable
through the existing `normalize_observation` contract (ADR-035). Field names
reuse existing vocabulary (`resource_kind`, `capability`, `action`,
`side_effects`, `plan_version`) so the world model speaks the same language as
authorization and planning.

### 3.1 EntityRef

```jsonc
{
  "kind": "filesystem:path",     // ActionSpec.resource_kind vocabulary; extended with
                                 // "capability", "goal", "task", "service", "agent", "lock"
  "id": "docs/a.md",             // canonical identifier inside the kind
  "display": "docs/a.md",        // present_resource().display  (redaction-aware)
  "fingerprint": "sha256:…",     // present_resource().fingerprint
  "redacted": false              // a redacted entity is evidence, never a target
}
```

Entities are **never** minted from free text. They come from a declared
`ActionSpec.resources` role, a registry listing, a goal/task id, or an
operator statement. This reuses `resolve_resources` / `present_resource`
(ADR-061/063) rather than inventing a second identity axis.

### 3.2 StateAssertion (descriptive)

```jsonc
{
  "assertion_id": "asrt_…",
  "entity": {EntityRef},
  "var": "size",                 // exists | size | content_hash | reachable | status |
                                 // registered | permitted | lock_held | ready | …
  "value": 10,                   // JSON scalar/array/object, or null == UNKNOWN
  "status": "known",             // known | unknown | contradicted
  "observed_at": "2026-12-03T17:00:00Z",
  "age_seconds": 20,             // derived at read time, never stored as truth
  "ttl_seconds": 600,            // declared validity horizon; null = unspecified
  "volatility": "low",           // low | medium | high  → decay half-life
  "confidence": 0.99,            // 0..1, decayed on read
  "method": "capability_observation",  // capability_observation | operator | inference | policy_event
  "source": {"capability": "filesystem.read", "action": "list", "task_id": "task_…", "step": 0},
  "version": 3,
  "supersedes": "asrt_…"
}
```

Key = `entity.kind + ":" + entity.id + "." + var`, canonical and exact.
**Materiality and dependency matching use this key, never a substring.**

### 3.3 Event

```jsonc
{
  "event_id": "evt_…",
  "type": "action.executed",     // action.executed | observation.recorded | policy.decided
                                 // | approval.decided | external.change | plan.published
  "at": "…", "actor": {Actor}, "actor_chain": [...],
  "goal_id": "goal_…", "task_id": "task_…", "plan_version": 4, "step": 1, "attempt": 2,
  "action": {ActionRef},         // null for external.change
  "pre_state_fingerprint": "sha256:…",   // over the assertions the action depends on
  "post_state_fingerprint": "sha256:…",
  "outcome": {Outcome},
  "assignment": "chosen",        // chosen | randomized | forced   (see §5.3)
  "context": {"exists": true, "in_boundary": true, "fault_class": "transient"},
  "caused_by_us": true,          // false for external.change
  "provenance": {"audit_event_ids": [...], "episode_id": "ep_…"}
}
```

`attempt` and `plan_version` are load-bearing: execution is **at-least-once**
(ADR-010), so evidence must be deduplicated per attempt and never counted twice
for a resumed step.

### 3.4 ActionRef and ActionContract

```jsonc
// ActionRef — one concrete candidate
{"action_id": "a1", "capability": "filesystem.append", "action": "append",
 "params": {"path": "notes.txt", "content": "abc"},
 "resources": [{EntityRef}, …], "required_scope": "filesystem:write",
 "side_effects": "mutating", "reversible": false, "idempotent": false, "retry_safe": false}

// ActionContract — the declared, learnable mechanism (one per capability/action)
{"capability": "filesystem.append", "action": "append",
 "preconditions": [{"var": "exists", "op": "==", "value": true}],
 "effects": [{"var": "size", "op": "add", "operand": "len(params.content.bytes)"}],
 "frame": "unlisted vars unchanged",
 "knowledge_effects": ["content_known"],       // what the agent LEARNS, not what changes
 "verification": {"policy": "append_verified"},
 "failure_modes": ["missing_precondition", "lock_contention", "transient_fault"]}
```

Contracts are seeded from `ActionSpec` metadata that already exists
(`side_effects`, `reversible`, `idempotent`, `retry_safe`,
`default_verification`, `param_schema`) plus a small hand-written effect table
for the eight shipped actions. **A contract is a hypothesis about mechanism,
not a guarantee**: it is scored like any other prediction and can be refuted.

### 3.5 Outcome

```jsonc
{
  "status": "succeeded",   // succeeded | failed | denied | awaiting_approval
                           // | lock_timeout | unverifiable | unobserved
  "failure_class": null,   // policy_denial | missing_precondition | capability_absent
                           // | transient_fault | lock_contention | approval_pending
                           // | verification_gap | unknown
  "effects": [{"entity": {EntityRef}, "var": "size", "value": 13}],
  "verified": true, "verification_policy": "append_verified",
  "censored": false,       // true when the action never ran (denied/blocked)
  "attempts": 1
}
```

`unverifiable` and `unobserved` are distinct and both required:

- `unverifiable` — the capability returned, but no policy established the
  postcondition (already recorded by ADR-060 D9). It is **not** evidence of
  success for causal learning.
- `unobserved` — the process crashed or the step was interrupted before an
  outcome was recorded. It is **censored**: it must not be scored as failure,
  or the model will learn that crashing predicts failure of the *action*.

## 4. Architecture (Deliverable 1)

New package `arion/cognition/world_model/`, entirely inside the cognition
layer, entirely informational. Nothing in `orchestration/authz.py`,
`capabilities/registry.py` or the scheduler changes.

```
┌──────────────────────── INTERFACES ─────────────────────────┐
│ arion world model show|predictions|hypotheses|calibration   │  read-only CLI
├──────────────────────── ORCHESTRATION ──────────────────────┤
│ engine._plan ──► (advice)                                   │
│ engine step loop ──► commit prediction BEFORE execute       │
│ engine._verify / _record_memory ──► score AFTER observe     │
│ GoalManager.evaluate ──► materiality + drift advice         │
├──────────────────────── COGNITION ──────────────────────────┤
│  world_model/                                               │
│   ├─ schema.py        typed records (§3), validation        │
│   ├─ state.py         StateEstimator: assert/decay/rely     │
│   ├─ contracts.py     ActionContract table + effect algebra │
│   ├─ policy_model.py  deontic MIRROR (predicts, never grants)│
│   ├─ hypotheses.py    CausalHypothesis + evidence ledger    │
│   ├─ predictor.py     OutcomePredictor (structure + stats)  │
│   ├─ simulator.py     pure what-if over actions/policies    │
│   ├─ scoring.py       PredictionError + surprise + censoring│
│   ├─ calibration.py   reliability bins, ECE, abstention     │
│   ├─ change.py        transitions, net change, drift        │
│   ├─ advice.py        bounded PlanningContext contribution  │
│   └─ store.py         SQLite tables, CAS, bounded retention │
├──────────────────────── STATE ──────────────────────────────┤
│ wm_* tables in the SAME SQLite file (ADR-003)               │
└─────────────────────────────────────────────────────────────┘
```

### 4.1 Data flow for one step

```
plan step selected
  → dependencies = contracts.preconditions + plan state refs
  → StateEstimator.reliance(dep, action)         → rely | reobserve | abstain
      · reobserve → propose a read-only observation step (still authorized normally)
      · abstain   → advice "insufficient evidence"; planner may defer or ask operator
  → OutcomePredictor.predict(action, state)      → distribution + effects + confidence
  → PredictionCommit.record(...)                 DURABLE, IMMUTABLE, before execute
  → authorization (UNCHANGED)                    policy.decide is the only authority
  → capability.execute                           at-least-once
  → normalize_observation → verify
  → Scorer.score(prediction, outcome)            DURABLE prediction_error
  → Updater.apply(error)                         scoped stats, hypotheses, calibration
  → ChangeDetector.ingest(outcome.effects)       endogenous change, drift check
```

### 4.2 Wiring points (exact, additive)

| Site | Change | Risk |
|---|---|---|
| `bootstrap.build_engine` | construct `WorldModel` when `cognition=True`; pass to engine | construction only; failure closes via `ResourceLifecycle` (ADR-032) |
| `engine._plan` / `_build_planning_context` (`engine.py:5154`) | add a bounded `world_model` section to `PlanningContext.digest()` | informational; digest already bounded |
| engine step loop, immediately before `capability.execute` | `commit_prediction` | append-only write; failure is logged and skipped, never blocks execution |
| `engine._verify` (`engine.py:5070`) and `_record_memory` | `score_prediction` | idempotent per `(prediction_id, attempt)` |
| `GoalManager._relevant_world_changes` (`goals.py:874`) | delegate to `ChangeDetector.material_changes` | behaviour change gated behind W4; old filter retained until then |
| `DeterministicBeliefDeriver` (`deriver.py:72`) | split `avoid` by episode outcome into causal vs deontic statements | gated behind W2; statement templates are observable, so tests must be updated deliberately |
| `observability/events.py` | add 11 `world.*` event kinds | additive to `EVENT_KINDS` |
| `interfaces/cli.py` | `arion world model …` read-only subcommands | no authority |

**Composition rule:** the world model is optional. `build_engine(cognition=False)`
and every existing test path must behave byte-for-byte as today. W1 ships in
**shadow mode**: predictions are recorded and scored but contribute nothing to
planning until W3.

## 5. Causal hypotheses and the prediction framework (Task 5)

### 5.1 CausalHypothesis

```jsonc
{
  "hypothesis_id": "hyp_…",
  "kind": "mechanism",           // mechanism | precondition | failure_mode | association
  "scope": {"capability": "filesystem.append", "action": "append",
            "resource_kind": "filesystem:path", "resource_pattern": "*",
            "context": {"exists": true}},
  "cause": {"var": "params.content.length", "op": "increase"},
  "effect": {"var": "size", "op": "add", "operand": "cause"},
  "mechanism": "action_contract:filesystem.append/append",
  "falsifier": "an append whose reported size != prior_size + len(content)",
  "support": {"confirmations": 12, "refutations": 0,
              "interventional": 4, "observational": 8, "censored": 3},
  "confidence": 0.93,            // decayed Beta posterior over confirmations
  "status": "supported",         // candidate | supported | refuted | superseded
  "provenance": {"event_ids": [...], "episode_ids": [...], "contract_id": "…"},
  "created_at": "…", "updated_at": "…", "version": 2
}
```

Rules that make this causal rather than merely correlational:

- **A hypothesis must name a mechanism and a falsifier.** "Retries help" is
  not admissible; "retrying a `transient_fault` clears it because the fault is
  time-bounded" is, and it is refutable by a retry that fails again.
- **Scope is mandatory and narrow.** Generalization is a *separate, explicit
  hypothesis* with its own evidence, never an implicit widening. (Fixes D8.)
- **Interventional and observational support are counted separately.** A
  hypothesis supported only observationally is marked `assignment: chosen`
  and its confidence is capped (§5.3).
- **Censored evidence is counted, not scored.** Denials and crashes increment
  `censored` and never `refutations`.
- **Refutation is sticky.** One clean refutation moves `supported → refuted`
  and requires new interventional evidence to revive; it does not merely
  lower a number. (Contrast with D3's ratchet.)

### 5.2 Prediction

```jsonc
{
  "prediction_id": "pred_…",
  "issued_at": "…",                       // MUST precede step.started_at
  "goal_id": "…", "task_id": "…", "plan_version": 4, "step": 1, "attempt": 1,
  "action": {ActionRef},
  "pre_state_fingerprint": "sha256:…",
  "dependencies": ["filesystem:path:notes.txt.size"],
  "outcome_distribution": {"succeeded": 0.86, "failed": 0.12, "denied": 0.01, "unverifiable": 0.01},
  "predicted_effects": [{"entity": …, "var": "size", "value": 13, "interval": [13, 13]}],
  "abstained": false,
  "confidence": 0.86,
  "evidence": {"scoped_n": 12, "interventional_n": 4, "hypothesis_ids": ["hyp_…"],
               "assertion_ids": ["asrt_…"], "contract_id": "…"},
  "model_version": "wm-1.0.0",
  "immutable": true
}
```

**Commitment invariant.** A prediction is written *before* the capability
executes and is never updated afterwards. Scoring requires
`issued_at <= step.started_at` and a matching `pre_state_fingerprint`; a
prediction whose pre-state fingerprint no longer matches at execution time is
scored as `stale_prestate` and excluded from calibration. This is the
anti-hindsight guarantee, and it mirrors the plan-version fencing discipline
the repo already uses (ADR-048…056).

### 5.3 Observational vs interventional evidence

Every event carries `assignment`:

- `chosen` — the agent selected this action for reasons that may correlate
  with the outcome (the normal case).
- `randomized` — the action was selected by an explicit, logged exploration
  rule (e.g. "try the alternative action on 1 in N eligible steps", operator
  opt-in, bounded, never for irreversible actions).
- `forced` — an operator or a test fixed the action.

For a `do(X)` query the predictor uses back-door adjustment over the declared
`context` covariates:

```
P(success | do(X), target_context)
  = Σ_strata  P(success | X, strata) · P(strata | target_context)
```

with three guards:

1. If a **fail-closed structural layer** settles the target context (policy
   denies, boundary missing, precondition refuted), the answer comes from the
   structure and statistics cannot override it. Approval cannot fix a boundary
   violation (WM-17).
2. If a stratum has no evidence, the estimate widens toward the prior and the
   predictor abstains rather than extrapolating.
3. If `adjust_for` is empty **and** assignment is exogenous, observation and
   intervention coincide and must be reported as equal (WM-18) — reflexive
   causal scepticism is also an error.

Exploration is **opt-in, bounded, and never applied to mutating or
irreversible actions**. Without it, interventional evidence accrues only from
operator decisions and natural experiments, and the model must say so.

## 6. Prediction-error tracking (Task 6)

```jsonc
{
  "error_id": "perr_…",
  "prediction_id": "pred_…",
  "scored_at": "…",
  "observed": {Outcome},
  "outcome_correct": false,
  "brier": 0.74,
  "surprise": 2.04,                       // -ln P(observed status)
  "effect_errors": [{"key": "…size", "predicted": 13, "observed": 3, "abs_error": 10}],
  "error_type": "effect_mismatch",        // outcome_mismatch | effect_mismatch
                                          // | calibration | stale_prestate | censored
                                          // | unverifiable | attribution_conflict
  "attribution": "contract_wrong",        // state_stale | contract_wrong | policy_changed
                                          // | exogenous_change | transient | unknown
  "resolution": {"hypothesis_ids": ["hyp_…"], "action": "refute",
                 "assertion_ids": ["asrt_…"], "reobserve": ["…size"]},
  "provenance": {"audit_event_ids": [...], "episode_id": "ep_…"}
}
```

**Error taxonomy drives different repairs** — this is the core of "learning
from prediction errors", and it is what prevents a single number from being
blamed for everything:

| `error_type` | Likely cause | Repair |
|---|---|---|
| `outcome_mismatch`, predicted success, got `denied` | deontic model stale | invalidate deontic records for that scope; re-read policy events; **never** touch causal stats |
| `outcome_mismatch`, predicted success, got `failed` with `missing_precondition` | descriptive state stale | shorten TTL for that var; schedule re-observation; leave the mechanism hypothesis intact |
| `effect_mismatch` | contract wrong or exogenous interference | refute/refine the contract hypothesis; raise volatility |
| `outcome_mismatch` with `transient_fault` | noise | increment scoped failure count with low weight; do **not** create a permanent hypothesis (WM-12) |
| `censored` | denied / crashed / interrupted | count as censored; exclude from calibration |
| `unverifiable` | verification gap | propose a stronger verification policy; exclude from causal confirmations |
| `stale_prestate` | world changed between commit and execute | re-fingerprint; treat as a change-detection miss, not a model error |
| `calibration` | systematic over/under-confidence | adjust abstention threshold and interval width, not individual beliefs |

**Aggregates (bounded, durable):** per-scope Brier score, surprise EMA, ECE
over 5 reliability bins, coverage, abstention rate, and a drift signal (§8.3).
Retention follows the ADR-028/036 pattern: explicit cutoff, bounded
SELECT-then-DELETE batches, operator-invoked prune, never automatic deletion of
authority tables.

## 7. Counterfactual reasoning and simulated outcomes (Task 7)

`simulator.py` is a **pure function** over the model. It executes no
capability, performs no I/O, mutates nothing, and emits at most one
`world.simulation.evaluated` event. The precedent is ADR-030 Phase D's
`simulate_reservation_change`: "read-only dry-run … never persists anything".

Three query forms:

```
simulate_action(candidate, state, policy_mirror)      → outcome + effects + goal satisfaction
simulate_policy(change, action, state)                → would the operator's grant change the result?
simulate_substitution(original, alternative, state)   → would a different action achieve the goal?
```

Each returns `{outcome_distribution, post_state, goal_satisfied, assumptions,
unsupported_reasons}`. `goal_satisfied` is evaluated against the goal condition
over the **post-state**, which is what separates "the call succeeded" from
"the goal was achieved" (WM-15, ADR-060 D9).

**Bounds (fail closed):** ≤ 8 candidates per query, ≤ 4 effect-application
steps per candidate, ≤ 32 touched entities, no recursion into nested
simulations, deterministic ordering, and a hard wall-clock-free step budget.
Exceeding a bound returns `unsupported`, never a partial guess.

**The policy mirror is advisory.** `policy_model.py` predicts
ALLOW / DENY / REQUIRE_APPROVAL from observed authorization events and the
configured boundaries. It may be wrong; it is scored like any other
prediction. It never grants, never caches an authorization, and never replaces
the live gate — mutations still require live re-authorization (ADR-019) and
the durable mutation lock (ADR-021). A simulation that predicts ALLOW is
recorded as a *prediction*, and the real decision is still made at execution.

**Primary uses, in priority order:**

1. **Rank candidate actions** before planning (utility = P(success) ×
   goal-satisfaction, minus a risk penalty for irreversible effects).
2. **Decide whether to ask for approval** — "would this succeed if granted?"
   is the question the approval queue exists to answer, and today Arion
   cannot answer it.
3. **Explain a failure** — "the read failed because the file was absent; a
   search of the directory would have succeeded" (WM-14).
4. **Choose a verification policy** — simulate which postcondition would
   actually distinguish success from a silent no-op.

## 8. Detecting environmental change (Task 8)

### 8.1 Transitions, not overwrites

`wm_state_history` is append-only: every observation writes a row with
`(key, version, value, observed_at, method, source)`. `wm_state_assertions`
holds the current projection. This fixes D6 and makes `old_value` real.
Retention is bounded per key (newest N versions, operator-prunable), following
ADR-036's "bounded full snapshots" precedent.

### 8.2 Materiality = dependency graph + net change

```
material(change, plan) ⟺
      change.key ∈ dependencies(plan)                  # exact key membership
  AND change.current_value ≠ plan.assumed_value(key)   # NET difference
  AND (change affects a precondition OR a predicted effect OR a goal condition)
```

`dependencies(plan)` is built when a plan is published: every step's
precondition vars, every predicted-effect var, and every goal-condition var.
This replaces substring matching (D9 / WM-20) and version-bump counting
(D6 / WM-21). A round trip `A → B → A` is recorded as two transitions and
correctly reported as **not material**.

**Endogenous vs exogenous.** A change is endogenous when it matches a
predicted effect of an action Arion executed within the same fingerprint
window; otherwise it is exogenous. Exogenous changes to a dependency raise
volatility for that var and shorten its TTL — the model learns *which parts of
its world move on their own*.

### 8.3 Drift

Per scope `(capability, action, resource_kind, context_signature)`, maintain a
bounded window of scored predictions and run a deterministic Page-Hinkley test
on the surprise series:

```
m_t = m_{t-1} + (surprise_t - mean_surprise - δ)
if m_t - min(m) > λ:  emit world.drift.detected(scope, evidence)
```

Deterministic, no wall clock, bounded memory, and **advisory only**: drift
widens intervals, shortens TTLs and raises abstention; it never blocks a goal
or changes a permission. A drift signal on a deontic scope triggers re-reading
policy events, not a causal update.

## 9. Uncertainty and incomplete observation (Task 9)

1. **`unknown` is a value, not a default.** `value: null, status: "unknown"`
   propagates. A missing assertion is never coerced to `false`, `0`, or
   "absent" (WM-24). This is the cognition-layer analogue of ADR-061's
   "unresolved roles must refuse, never be treated as empty".
2. **Confidence is a decayed Beta posterior**, not a ratchet:
   `α = 1 + Σ wᵢ·successᵢ`, `β = 1 + Σ wᵢ·failureᵢ`, `wᵢ = 0.5^(ageᵢ/half_life)`,
   `confidence = α/(α+β)`, with a credible interval reported alongside. It
   falls under disconfirmation (WM-25) and relaxes toward 0.5 without evidence
   (WM-27). Half-lives by volatility: low 7 d, medium 1 d, high 1 h; overridable
   per var.
3. **Reliance is gated.** `rely` only if the assertion is known, inside its
   TTL, and its decayed confidence ≥ 0.5. Otherwise `reobserve`; and before an
   `irreversible` action with an unknown precondition, `abstain`. Fresh,
   stable facts are relied upon without re-observation (WM-23) — blanket
   distrust is a failure mode, not caution.
4. **Abstention is a first-class answer.** The predictor abstains when the
   precondition is unknown *and* scoped evidence is below `min_n`, or when an
   unresolved contradiction dominates. Abstention is scored: correct
   abstention earns credit, and abstaining on well-evidenced cases is penalized
   (WM-28/29 vs WM-30).
5. **Predictions are distributions with intervals**, never point claims.
   Numeric effects carry an interval that widens with staleness and drift.
6. **Calibration is measured and published.** ECE, Brier, coverage and
   abstention rate are durable and shown in the CLI. A miscalibrated model
   widens intervals and abstains more; it does not get to keep its confidence.
7. **Partial observability is declared.** Each entity carries an
   `observability` hint (`exact_on_read`, `expensive`, `unobservable`).
   Unobservable vars get prior-only predictions with explicit
   `unsupported_reasons`, so the planner can see *why* the model is silent.
8. **Untrusted observations cannot mint authority.** Values arriving from
   `http.get` bodies or file contents are `method: "inference"` with low
   confidence and are never promoted to `capability_observation` without an
   authorized observation. Redacted resources stay evidence-only (ADR-037).

## 10. Prediction and update pseudocode (Deliverable 3)

```python
# ---------------------------------------------------------------- PREDICT
def predict(step, plan, wm) -> Prediction | Abstention:
    action     = ActionRef.from_step(step, registry)          # declared metadata only
    contract   = wm.contracts.get(action.capability, action.action)
    deps       = contract.preconditions + plan.state_refs(step)
    state      = wm.state.snapshot(deps)                      # decayed confidences

    for dep in deps:
        decision = wm.state.reliance(dep, action)
        if decision == "abstain":
            return Abstention(reason="unknown_precondition_before_irreversible",
                              request_observation=dep)
        if decision == "reobserve":
            wm.advice.propose_observation(dep)                # read-only, still authorized

    mirror = wm.policy_mirror.decide(action)                  # ADVISORY prediction
    if mirror == "DENY":
        return Prediction(dist={"denied": 0.97, ...}, source="deontic",
                          evidence=wm.policy_mirror.evidence(action))
    if mirror == "REQUIRE_APPROVAL":
        return Prediction(dist={"awaiting_approval": 0.90, ...}, source="deontic")

    pre = contract.precondition_status(state)
    if pre == "refuted":
        return Prediction(dist={"failed": 0.95, ...}, source="descriptive",
                          evidence=state.refuting_assertions(contract))

    rows = wm.stats.scoped(action, state.context_signature())  # SAME action + resource class
    if pre == "unknown" and rows.n < MIN_N:
        return Abstention(reason="insufficient_scoped_evidence",
                          request_observation=deps)

    alpha, beta = wm.stats.decayed_counts(rows)                # w = 0.5**(age/half_life)
    empirical   = alpha / (alpha + beta)
    structural  = contract.success_prior                       # mechanism, weight k=2
    p_success   = (rows.n * empirical + 2 * structural) / (rows.n + 2)
    if pre == "unknown":
        p_success *= 0.6                                       # widen, do not fabricate

    effects = contract.apply(state, action.params)             # frame axiom: others unchanged
    dist    = {"succeeded": p_success, "failed": 1 - p_success}
    return Prediction(dist=dist, effects=effects,
                      interval=wm.calibration.interval_for(action.scope_key),
                      evidence={"scoped_n": rows.n, "interventional_n": rows.interventional,
                                "hypothesis_ids": contract.hypothesis_ids,
                                "assertion_ids": state.ids})

# ---------------------------------------------------------------- COMMIT (before execute)
def commit_prediction(pred, task, step, attempt, wm):
    pred.pre_state_fingerprint = fingerprint(wm.state.snapshot(pred.dependencies))
    pred.issued_at             = logical_now()
    pred.key                   = (task.id, step.index, attempt, task.plan_version)
    wm.store.insert_prediction_if_absent(pred)                 # immutable, idempotent per attempt
    emit("world.prediction.committed", bounded_detail(pred))
    # A commit failure is logged and skipped. It NEVER blocks execution.

# ---------------------------------------------------------------- SCORE (after observe)
def score_prediction(pred, outcome, wm):
    if wm.store.has_score(pred.id, outcome.attempt):
        return                                                 # idempotent, at-least-once safe
    if outcome.censored:                                       # denied / crashed / interrupted
        return wm.store.record_error(pred, "censored", weight=0)
    if pred.pre_state_fingerprint != fingerprint_at_execution:
        return wm.store.record_error(pred, "stale_prestate", weight=0)
    if outcome.status == "unverifiable":
        return wm.store.record_error(pred, "unverifiable", weight=0)

    brier    = sum((pred.dist[s] - (s == outcome.status)) ** 2 for s in OUTCOMES)
    surprise = -log(max(pred.dist.get(outcome.status, EPS), EPS))
    effects  = [diff(p, outcome.effect(p.key)) for p in pred.effects]
    kind     = classify(brier, effects, outcome)               # §6 taxonomy
    cause    = attribute(pred, outcome, wm)                    # state_stale | contract_wrong | …
    wm.store.record_error(pred, kind, brier, surprise, effects, cause)
    emit("world.prediction.scored", bounded_detail(...))
    update(pred, outcome, kind, cause, wm)

# ---------------------------------------------------------------- UPDATE
def update(pred, outcome, kind, cause, wm):
    scope = pred.action.scope_key(outcome.context)

    # 1. Descriptive: observations always win over inference.
    for effect in outcome.effects:
        wm.state.assert_observed(effect, method="capability_observation",
                                 source=pred.action, version_bump=True)   # append-only history

    # 2. Deontic: ONLY authorization events write here.
    if outcome.status == "denied":
        wm.policy_mirror.invalidate(pred.action.required_scope)
        wm.stats.record_censored(scope)                        # never a causal refutation
        return

    # 3. Statistical: decayed, scoped, attempt-deduplicated.
    wm.stats.add(scope, success=(outcome.status == "succeeded"),
                 weight=decay(outcome.age), assignment=pred.assignment,
                 dedup_key=(pred.task_id, pred.step, outcome.attempt))

    # 4. Causal: repair exactly what the error implicates.
    if kind == "effect_mismatch":
        wm.hypotheses.refute(pred.contract_hypothesis, evidence=outcome)
        wm.state.raise_volatility(pred.effects.keys())
    elif cause == "state_stale":
        wm.state.shorten_ttl(pred.dependencies)
        wm.advice.propose_observation(pred.dependencies)
    elif outcome.failure_class == "transient_fault":
        wm.stats.add(scope, success=False, weight=TRANSIENT_WEIGHT)   # low weight, no new law
    else:
        wm.hypotheses.confirm(pred.contract_hypothesis, evidence=outcome)

    # 5. Contradiction and calibration.
    wm.hypotheses.detect_contradictions(scope)
    wm.calibration.observe(scope, pred.dist, outcome.status)
    if wm.calibration.ece(scope) > ECE_LIMIT:
        wm.calibration.widen(scope)                            # more abstention, not more confidence
    wm.change.ingest(outcome.effects, caused_by_us=True)
    wm.change.drift_check(scope, surprise)
```

**Determinism.** `logical_now()` is the engine's monotonic logical clock
derived from event ordering, not `datetime.now()`, for every decision. Wall
clock is stored for display and TTL arithmetic only, and TTL comparisons use
the same injected clock the tests control. Two runs over the same event log
produce identical predictions, scores and updates (ADR-008).

## 11. Benchmarks (Task 10) and model comparison (Task 11)

Thirty cases in ten families, executable and scored:
[`m10-world-model-benchmarks.md`](m10-world-model-benchmarks.md). Measured:

| Adapter | Overall | Coverage | ECE |
|---|---|---|---|
| Arion today | 0.265 | 60% | 0.391 |
| constant predictor | 0.426 | 100% | 0.300 |
| proposed design (prototype) | 0.999 | 100% | 0.067 |

Design alternatives — symbolic, statistical, neural, hybrid — are compared
against Arion's hard constraints in
[`m10-world-model-comparison.md`](m10-world-model-comparison.md). The
recommendation is **hybrid: symbolic structure + Bayesian parameter learning**,
with an optional model-backed *proposer* behind the existing `ModelRouter`
seam, validated and advisory, exactly as `RealModelPlanner` and
`ModelReflector` are today. No neural component is required for any of the 30
cases, and none belongs in the deterministic core.

## 12. Implementation specification (Task 12)

### 12.1 Phases and gates

Each phase is independently shippable, tests-first, and gated on the benchmark
suite plus the authority-isolation matrix. **No phase changes authorization.**

| Phase | Scope | Behaviour change | Gate |
|---|---|---|---|
| **W0** | `schema.py`, `store.py`, `wm_*` tables, migrations, event kinds, read-only CLI | none | suite green; `cognition=False` byte-identical; migration idempotent across reopen |
| **W1** | `predictor.py`, `scoring.py`, commit/score wiring — **shadow mode** | none (advice not consumed) | ≥ 95% of executed steps carry a committed prediction; scoring idempotent across resume/retry/crash; `issued_at ≤ started_at` enforced |
| **W2** | `hypotheses.py`, attribution split in the deriver, contradiction records | belief statements change | WM-10/11/12/25 pass; D4/D5 gap tests updated deliberately; poisoning matrix still green |
| **W3** | `simulator.py`, `advice.py`, action ranking in `PlanningContext` | planner receives advice | WM-07/08/09/13/14/15 pass; simulation executes zero capabilities (asserted); advice cannot alter a policy answer |
| **W4** | `change.py`, state history, dependency graph, drift; replace substring filter | materiality changes | WM-19/20/21 pass; no spurious replan on round trips; drift bounded and advisory |
| **W5** | `calibration.py`, abstention thresholds, reliance gating, TTL/volatility learning | planner may defer / request observation | WM-22/23/24/28/29/30 pass; ECE ≤ 0.15 on the suite; abstention rate bounded (no paralysis) |

W1 is the highest-value, lowest-risk increment: it creates the missing
substrate (D1) and makes every later phase measurable, without changing a
single decision Arion makes today.

### 12.2 Tables (same SQLite file, ADR-003)

```
wm_entities            (entity_key PK, kind, id, display, fingerprint, redacted, observability, …)
wm_state_assertions    (assertion_id PK, entity_key, var, value_json, status, observed_at,
                        ttl_seconds, volatility, confidence, method, source_json, version,
                        UNIQUE(entity_key, var) WHERE status='known')      -- one active per key
wm_state_history       (history_id PK, entity_key, var, version, value_json, observed_at,
                        method, source_json)                               -- append-only, bounded/key
wm_events              (event_id PK, type, at, goal_id, task_id, plan_version, step, attempt,
                        action_json, pre_fp, post_fp, outcome_json, assignment, context_json,
                        caused_by_us, provenance_json,
                        UNIQUE(task_id, step, attempt, type))              -- at-least-once dedup
wm_contracts           (contract_id PK, capability, action, preconditions_json, effects_json,
                        failure_modes_json, verification_json, version, status)
wm_hypotheses          (hypothesis_id PK, kind, scope_json, cause_json, effect_json, mechanism,
                        falsifier, confidence, status, version, superseded_at, provenance_json)
wm_hypothesis_evidence (evidence_id PK, hypothesis_id, event_id, support, assignment, weight,
                        UNIQUE(hypothesis_id, event_id))
wm_action_stats        (scope_key PK, alpha, beta, n_interventional, n_observational,
                        n_censored, updated_at, half_life_seconds)
wm_predictions         (prediction_id PK, task_id, step, attempt, plan_version, issued_at,
                        pre_fp, action_json, dist_json, effects_json, abstained, confidence,
                        evidence_json, model_version,
                        UNIQUE(task_id, step, attempt, plan_version))      -- immutable after insert
wm_prediction_errors   (error_id PK, prediction_id, attempt, scored_at, outcome_json, brier,
                        surprise, error_type, attribution, effect_errors_json, resolution_json,
                        UNIQUE(prediction_id, attempt))                    -- idempotent scoring
wm_calibration_bins    (scope_key, bin, n, sum_confidence, sum_correct, PRIMARY KEY(scope_key, bin))
wm_dependencies        (goal_id, plan_version, entity_key, var, role, PRIMARY KEY(...))
wm_drift_signals       (signal_id PK, scope_key, detected_at, statistic, window_n, evidence_json)
wm_contradictions      (contradiction_id PK, subject_key, left_id, right_id, kind, status, detected_at)
```

Every write goes through one transactional claim with `BEGIN IMMEDIATE` and a
partial unique index as the cross-process backstop — the exact pattern already
proven for episodes, reflections, consolidations and beliefs (ADR-013/014).
Losers adopt the canonical row; nothing is check-then-act.

### 12.3 New event kinds (additive to `EVENT_KINDS`)

```
world.prediction.committed   world.prediction.scored      world.prediction.abstained
world.hypothesis.proposed    world.hypothesis.supported   world.hypothesis.refuted
world.state.asserted         world.state.invalidated      world.contradiction.detected
world.drift.detected         world.simulation.evaluated
```

All payloads bounded and redaction-aware; no raw content, no secrets, no
parameter values beyond declared resource presentations (ADR-012/034/037).

### 12.4 CLI (read-only)

```
arion world model show [--entity KEY]        current assertions + age + confidence + reliance
arion world model history <key>              bounded transition history
arion world model predictions [--task ID]    committed predictions and their scores
arion world model hypotheses [--status S]    scope, support, falsifier, provenance
arion world model calibration                Brier / ECE / coverage / abstention per scope
arion world model simulate <capability.action> [--params JSON]   dry-run, executes nothing
arion world model prune --older-than … --dry-run                 operator-invoked, bounded
```

### 12.5 Test plan

- **Authority isolation** (extend `test_cognition_authority.py`): predictions,
  hypotheses, simulations and drift signals cannot change any
  `PermissionPolicy` answer; poisoned `method:"inference"` assertions cannot
  promote themselves; a simulated ALLOW does not bypass live re-authorization.
- **Commitment**: a prediction cannot be edited after insert; scoring rejects
  `issued_at > started_at`; a stale pre-state fingerprint is excluded from
  calibration.
- **At-least-once**: resume, retry and crash interleavings produce exactly one
  prediction and one score per `(task, step, attempt)`; censored outcomes never
  count as failures.
- **Cross-process**: two engines sharing a DB cannot commit two predictions or
  two scores for the same attempt (unique-index backstop, real subprocess test).
- **Determinism**: replaying the same event log yields identical predictions,
  errors and posteriors; no wall-clock dependence in any decision.
- **Boundedness**: history, predictions, errors and drift windows are capped;
  prune is dry-run-able, idempotent and never touches authority tables.
- **Benchmarks**: the 30 cases run in CI; each phase's gate cases must pass; the
  `test_baseline_gap_*` tests are updated deliberately, never deleted.

### 12.6 Acceptance criteria for the whole milestone

1. Every executed step carries an immutable ex-ante prediction or an explicit
   abstention with a reason.
2. Every scored prediction produces a typed error with an attribution and a
   repair, and no error type is silently dropped.
3. Confidence can fall, old evidence decays, and contradictions are visible.
4. No execution failure ever produces a deontic claim.
5. Materiality is dependency-exact; round trips do not force replans.
6. Simulation executes zero capabilities and changes zero durable state.
7. ECE ≤ 0.15 on the suite; abstention is correct on WM-28/29 and absent on
   WM-30.
8. `cognition=False` and every pre-existing test path are unchanged.
9. Zero new dependencies; zero new scopes; zero authorization changes.

## 13. Invariants (numbered, testable)

1. **Informational only.** No world-model record is read by authorization.
2. **Commit before execute.** `issued_at ≤ step.started_at`, immutable after insert.
3. **Pre-state fenced.** A prediction is scored only against the state it was made in.
4. **One prediction, one score per attempt.** Storage-enforced, cross-process.
5. **Censored ≠ failed.** Denials, crashes and interruptions never refute a mechanism.
6. **Executed ≠ achieved.** `unverifiable` never confirms a causal hypothesis.
7. **Deontic writes come only from authorization events.**
8. **Scope is mandatory.** No implicit widening of a hypothesis.
9. **Unknown propagates.** Never coerced to a convenient default.
10. **Abstention is scored both ways.** Over-abstention is a failure.
11. **Simulation is pure.** No capability execution, no durable mutation, bounded.
12. **Materiality is exact-dependency plus net change.**
13. **Deterministic reference path.** No model provider required, ever.
14. **Bounded growth.** Every table has a retention rule and a dry-run prune.
15. **Provenance everywhere.** Every derived record names its sources.

## 14. Open questions and explicit deferrals

**Open (to be ruled before W2):**

- **Q1** Should exploration (`assignment: randomized`) be implemented at all in
  v1, or should the model rely on operator decisions and natural experiments
  and report its interventional evidence as scarce? *Recommendation: defer
  active exploration; log natural experiments only.*
- **Q2** Where does the goal condition come from? Today goals are free text.
  Options: (a) operator-declared postconditions, (b) planner-emitted
  postconditions validated against `ActionSpec`, (c) infer from verification
  policy. *Recommendation: (b), validated, with (c) as fallback and an explicit
  `unknown` when neither exists.*
- **Q3** Does the deontic mirror read the live policy object (read-only) or
  learn purely from events? *Recommendation: learn from events; a read-only
  policy snapshot may be consulted as an observation, never as authority.*
- **Q4** Retention limits per table. *Recommendation: follow ADR-036 — newest
  N per key, N=8 for state history, N=64 for predictions per task, operator
  prune for the rest.*

**Deferred by decision:** learned latent dynamics / neural world models;
vector embeddings and RAG over state; multi-agent shared world models;
continuous-time modelling; probabilistic programming or full SCM inference;
automatic policy repair; any world-model-driven capability registration; any
claim about general intelligence, agency or consciousness.
