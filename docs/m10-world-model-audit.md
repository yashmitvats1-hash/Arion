# M10 — World-Model Audit: Reasoning and State Representation in Arion Today

**Agent 17 · Task 1 · Status: read-only audit, no production source changed.**
**Branch:** `arena/640c8b53-arion`, branched from `8e490ef` (`main`).
**Method:** every claim below is either a source citation or a measured probe
output. The probe is committed and re-runnable:

```bash
.venv/bin/python scripts/audit_world_model_baseline.py          # human report
.venv/bin/python scripts/audit_world_model_baseline.py --json   # machine report
.venv/bin/python -m pytest tests/test_world_model_audit.py -q   # 9 pinned measurements
```

Nothing in this document is an aspiration. Where Arion already does something
well, that is recorded too — the design in
[`m10-world-model-spec.md`](m10-world-model-spec.md) is built on those parts.

---

## 1. What Arion actually has

Arion is not starting from zero. Five layers already exist and are tested
(ADR-012 … ADR-016):

| Layer | Question it answers | Implementation | Durable? |
|---|---|---|---|
| Episodic | what happened | `arion/memory` — `Episode`, `Reflection`, `ConsolidationRecord` | yes, SQLite |
| Semantic | what Arion believes | `arion/cognition/models.py` — `Belief` | yes, append-only + versioned |
| Procedural | how to do things | reflections → guidance → procedural beliefs | yes |
| Preference | what the user wants | `Preference` | yes |
| Environment | what the world looks like | `EnvironmentFact` + `WorldStateMonitor` | yes, latest value per key |

Around them: `StrategySelector` (5 deterministic strategies with provenance),
`GoalManager` (authoritative goal state machine, immutable plan versions),
`DeterministicProgressEvaluator` (10 ordered rules), and a verification layer
that already distinguishes *executed* from *achieved* (ADR-060 D9).

**The strongest existing foundation** is the provenance discipline: every
belief carries `provenance`, `confidence`, `importance`, `source`, `version`,
`superseded_at`; every write goes through one transactional claim; and the
informational-only invariant (`Memory ≠ Authority`) is regression-tested
against a poisoning matrix. A world model should inherit all of that rather
than invent a parallel substrate.

Two further precedents matter for the design:

- **A read-only what-if seam already exists** — `SQLiteStorage.simulate_reservation_change`
  (`arion/state/store.py:3735`), `simulate_ceiling_change` (`:3803`),
  `simulate_goal_policy` (`:3868`). ADR-030 Phase D describes them as
  "read-only dry-run … never persists anything". This is exactly the shape a
  counterfactual action simulator should take.
- **Outcome observability is already typed** — `build_episode_from_task`
  records `verification.passed`, `verification.failed`, `verification.policies`
  and `verification.unverifiable` (`arion/memory/lifecycle.py:108-121`), so
  "the capability returned successfully but nothing established the outcome"
  is a first-class recorded state, not a silent success.

## 2. What is missing, measured

### P1 — There is no prediction machinery at all

Scanning all 72 Python files under `arion/` for
`predict* | counterfactual* | calibrat* | causal* | simulat*`:

```
prediction_vocabulary_hits: {"simulate": 3, "simulate_ceiling_change": 3,
                             "simulate_goal_policy": 1,
                             "simulate_reservation_change": 3,
                             "simulate_reservation_config": 1, "simulator": 1}
prediction_event_kinds: []          (out of 108 EVENT_KINDS)
```

Every hit is scheduler **capacity** dry-running. There is no ex-ante outcome
expectation, no prediction record, no error score, no calibration, and no
causal vocabulary anywhere in the runtime. Arion reasons *reactively*: it
observes, verifies after the fact, and re-plans.

### P2 — A real run puts exactly one fact into the "world model"

`build_engine(...)` + `execute_goal("inspect this repository")` in a temp sandbox:

```
task_status: completed          steps_executed: 2
environment_fact_keys: ["registered_capabilities"]     environment_fact_count: 1
resources_touched: [".", "README.md"]
resources_with_a_world_state_fact: []
ex_ante_expectation_events: []
belief_statements: ["Goal 'inspect this repository' is achievable with the current capability set.",
                    "filesystem.read/list on '.' is achievable"]
```

`WorldStateMonitor.observe` is called from exactly one production site,
`arion/bootstrap.py:173`, once per process start, with one key. **No resource
Arion touches is ever represented in world state.** The "world model" is a
capability catalog snapshot. Change detection therefore cannot fire during a
run unless the registry itself changes between process starts.

### P3 — Belief confidence can never decrease

`SQLiteCognitiveStore.persist_belief` (`arion/cognition/store.py:233`) adopts
the canonical active revision whenever its confidence is **equal or higher**
than the incoming observation. Ten consecutive contradicting observations at
confidence 0.1 against an active belief at 0.9:

```
contradicting_observations: 10      new_revisions_written: 0
active_confidence_after: 0.9        active_version_after: 1
confidence_can_decrease: false
```

This is a deliberate, documented anti-flapping rule and it is correct for
*deduplication*. But it means the belief layer has **no disconfirmation
channel**: a belief is a ratchet. There is also no temporal decay, so a
sixty-day-old success carries the same weight as one from a minute ago.

### P4 — An execution failure is recorded as a permission belief

`build_guidance_for_episode` maps **both** `denied` (`guidance.py:193`) and
`failed` (`guidance.py:216`) to category `avoid`. `DeterministicBeliefDeriver`
then maps **every** `avoid` to one statement template (`deriver.py:72-77`):

```
episode_outcome: "failed"          failure_category: "execution"
authorization_denials: []          guidance_reason: "prior failure (execution): file not found: docs/a.md"
derived_belief_statements: ["filesystem.read/read on 'docs/a.md' is not permitted by current policy"]
attributes_execution_failure_to_policy: true
```

A missing file becomes a claim about the authorization policy. The guidance
layer *does* keep the distinction (`strategy="defer"` vs
`"alternative_action"`, and a typed `reason`), and the deriver throws it away.
This is the single clearest descriptive/causal conflation in the codebase, and
it is the defect benchmark WM-10 targets.

### P5 — Contradictory beliefs coexist with no detection

One success and one failure on the same capability/action/resource:

```
active_achievable_beliefs:     ["filesystem.read/read on 'docs/a.md' is achievable"]
active_not_permitted_beliefs:  ["filesystem.read/read on 'docs/a.md' is not permitted by current policy"]
both_active_simultaneously: true       store_exposes_contradiction_check: false
```

Because identity is `(category, statement)`, two incompatible claims are two
independent lineages. Nothing marks the conflict, and `StrategySelector`
resolves it by rule order (rule 2 beats rule 4), not by evidence.

### P6 — Change history is not reconstructable

`environment_facts` has a unique index on `key` (`store.py:94-104`): one row
per key, overwritten in place. Three observations `up → degraded → down`:

```
observations: 3        true_transitions: 2
stored_fact_rows_for_key: 1     stored_version: 3     stored_value: "down"
changed_since_rows: [{"key": "service.status", "old_value": null, "new_value": "down", "version": 3, ...}]
reconstructable_transitions: 0
```

`changed_since` (`world_state.py:99`) documents this honestly — "reconstructed
from version bumps is not possible without history" — and returns
`old_value=None`. So Arion can see *that* something changed, never *from what
to what*, and cannot tell a net change from a round trip `A → B → A`.

### P7 — Staleness is diagnosed but never gates reliance

A `registered_capabilities` fact observed 30 days ago claiming `email.send`:

```
current_state_entry: {"value": ["filesystem.read", "email.send"], "version": 1,
                      "observed_at": "<30 days ago>", "source": "system"}
current_state_carries_staleness_marker: false
stale_facts_detected_by_diagnostics: ["registered_capabilities"]
strategy_using_stale_state: "direct"
strategy_using_true_state:  "blocked_missing_capability"
stale_state_misleads_planning: true
```

`stale_facts()` exists (`world_state.py:112`) and has exactly one consumer: the
CLI diagnostic at `arion/interfaces/cli.py:1417`. No planning, strategy or
execution path consults it. `current_state()` returns a 30-day-old value
indistinguishably from a fresh one, and the strategy layer plans against a
capability that is not there.

### P8 — One failure generalizes to unrelated goals

`StrategySelector` rule 3 (`strategy.py:266`) collects **all** `avoid` guidance
without checking whether it is about this goal, this capability, or this
resource. One failed read of `docs/a.md`:

```
evidence_episodes: 1
strategy_same_resource:              "avoid_known_failures"
strategy_different_resource:         "avoid_known_failures"     (goal: read docs/b.md)
strategy_unrelated_capability_goal:  "avoid_known_failures"     (goal: fetch https://example.com/status)
```

Related: `_goal_related` (`strategy.py:397`) is bare token intersection, so any
shared word links a belief to a goal. There is no scope, no resource class, and
no minimum evidence count.

## 3. Reasoning paths that exist, and what they can conclude

| Path | Source | Input | Output | Can it predict? |
|---|---|---|---|---|
| Belief derivation | `cognition/deriver.py` | episodes + reflections + guidance | 4 statement templates | no — describes the past |
| Guidance → plan transform | `memory/guidance.py` | avoid/prefer entries | resource/action substitution, or drop | no — reacts to a prior failure |
| Strategy selection | `cognition/strategy.py` | goal text + beliefs + env + guidance + outcome history | one of 5 strategy names | no — `defer_retry` is a guess, not a forecast |
| Progress evaluation | `cognition/progress.py` | tasks + latest plan + world changes | `next_action` ∈ 8 values | no — rule 6 fires on *any* relevant change |
| Verification | `orchestration/engine.py:5070` | step result + policy | pass/fail | post-hoc only |
| Strategy outcome history | `cognition/strategy.py:335` | ≤20 prior outcome rows | success-count preference | correlational, unadjusted |

The strategy-outcome preference layer is the closest thing to statistical
learning: it prefers a strategy that succeeded most often for a
token-similar goal. It has no notion of *why* it succeeded, no adjustment for
the fact that strategies are chosen non-randomly, and no counterfactual
comparison — the exact selection effect benchmark WM-16/WM-17 formalize.

## 4. Defect register

| ID | Defect | Evidence | Severity | Benchmark |
|---|---|---|---|---|
| D1 | No ex-ante prediction or prediction-error record | P1, P2 | structural | all |
| D2 | World state covers only the capability catalog | P2 | high | WM-19..21 |
| D3 | Confidence is monotone; no disconfirmation, no decay | P3 | high | WM-25, WM-27 |
| D4 | Execution failures attributed to policy | P4 | high | WM-10, WM-12 |
| D5 | Contradictions undetected | P5 | medium | WM-10, WM-25 |
| D6 | No fact history; `old_value` always null | P6 | medium | WM-21 |
| D7 | Staleness never gates reliance | P7 | high | WM-22, WM-24 |
| D8 | Unscoped generalization from n=1 | P8 | high | WM-29 |
| D9 | Materiality by substring, not dependency | WM-20 run | medium | WM-20 |
| D10 | No effect model: `side_effects` declared, never used to derive a post-state | source scan | structural | WM-04..06 |
| D11 | No action-ranking or counterfactual seam | source scan | structural | WM-07..09, WM-13..15 |
| D12 | Observational and interventional evidence indistinguishable | source scan | structural | WM-16..18 |
| D13 | No abstention: a belief is always emitted | P8, WM-28/29 | medium | WM-28..30 |

D9's mechanism, precisely: `_relevant_world_changes` (`goals.py:874-897`)
accepts a change when `key == "registered_capabilities"` **or**
`key.lower() in plan_text` **or** `key in goal.description.lower()`. With a
plan that reads `service.status_code`, a change to `service.status` matches as
a substring and forces a replan. Measured in WM-20: baseline material =
`["service.status"]`, correct answer `[]`.

## 5. Quantified baseline

Running the 30-case suite ([`m10-world-model-benchmarks.md`](m10-world-model-benchmarks.md))
against an adapter that drives the **real** components above:

| Adapter | Overall | Supported-only | Coverage | ECE |
|---|---|---|---|---|
| `baseline` (Arion today) | **0.265** | 0.441 | 60% | 0.391 |
| `null` (constant "everything succeeds") | 0.426 | 0.426 | 100% | 0.300 |
| `reference` (proposed design, prototype) | 0.999 | 0.999 | 100% | 0.067 |
| `oracle` (scorer self-test) | 1.000 | 1.000 | 100% | 0.000 |

Two honest readings of that table:

1. **Arion today scores below a constant predictor.** Not because its
   execution is bad — it completes tasks reliably — but because 12 of 30
   questions have no representation in the runtime at all
   (`predict_effect`, `rank_actions`, `counterfactual`, `intervention`).
2. **On the questions it can express, it is roughly tied with a constant**
   (0.441 vs 0.426). Its outcome beliefs are uncalibrated (ECE 0.391): the
   deriver computes `confidence = base × (0.5 + 0.5 × importance)` where `base`
   comes from the reflection's categorical confidence — so the ceiling is 0.5
   with no reflection and 0.765 for a "high" reflection at importance 0.7,
   **independent of sample size**. One success and twenty successes produce
   the same number (WM-01 and WM-30 both return 0.765).

## 6. What must be preserved

Any world-model work inherits these non-negotiables, all already enforced by
tests:

- **Informational only.** Beliefs, predictions and simulations never
  participate in authorization; `PermissionPolicy` is the sole authority
  (ADR-009/014). `tests/test_cognition_authority.py` and the new
  `test_prediction_shaped_beliefs_cannot_change_a_policy_decision` pin it.
- **Deterministic and offline.** The whole system runs and is tested with no
  model provider (ADR-008). A world model must have a deterministic reference
  path.
- **Stdlib-only core, SQLite durability, bounded everything.** No new
  dependency, no unbounded table, no wall-clock-dependent decision.
- **Provenance and auditability.** Every derived artefact names its sources
  (ADR-007/012/014).
- **Fail closed.** Unknown is never silently coerced to a convenient default
  (ADR-061/062).

## 7. Reproduction

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/python scripts/audit_world_model_baseline.py --json
.venv/bin/python benchmarks/world_model/harness.py --adapter all \
    --json benchmarks/world_model/results/report.json \
    --markdown benchmarks/world_model/results/report.md
.venv/bin/python -m pytest tests/test_world_model_audit.py tests/test_world_model_benchmarks.py -q
```

Both the probe and the harness write only inside temporary directories; no
`arion_data/` state is touched, and no network or model provider is used.

**Suite status with the M10 artifacts added:** 2097 collected, **2095 passed,
2 skipped, 0 failed, exit 0** (212.9 s). `git diff -- arion/` is empty — the
audit, the specification, the benchmark suite and the reference prototype
change no production behaviour.
