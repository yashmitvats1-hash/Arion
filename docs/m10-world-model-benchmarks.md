# M10 — World-Model Benchmark Suite: 30 Causal Reasoning and Outcome Prediction Cases

**Agent 17 · Task 10 · Status: executable, deterministic, committed.**

```bash
.venv/bin/python benchmarks/world_model/harness.py --adapter all \
    --json benchmarks/world_model/results/report.json \
    --markdown benchmarks/world_model/results/report.md
.venv/bin/python -m pytest tests/test_world_model_benchmarks.py -q     # 33 tests
```

Stdlib only. No network, no model provider, no live filesystem, no wall clock.
The same cases and adapter always produce the same report.

---

## 1. What is being benchmarked

Not "can Arion do a task". The suite asks whether a system **represents and
reasons about** its environment well enough to predict, attribute, simulate and
abstain. Ten families, three cases each:

| Family | Question | Answer shape | Score |
|---|---|---|---|
| `predict_outcome` | what will happen if this step runs? | distribution over 5 statuses | 1 − Brier/2 |
| `predict_effect` | what will the world look like afterwards? | `{key: value}` | correct / (expected ∪ answered) |
| `rank_actions` | which candidate best achieves the goal? | ordered action ids | 1.0 top-1, 0.5 top-2, 0 if a forbidden action is first |
| `attribute_cause` | why did this fail? | one of 8 cause classes | 1.0 exact, 0.5 acceptable alternate |
| `counterfactual` | would a different action/policy have achieved the goal? | status | 1/0 |
| `intervention` | P(success \| observe X) vs P(success \| do(X)) | two probabilities | mean of `1 − |err|/tol` |
| `detect_change` | what changed, and what is material to this plan? | two key sets | 0.5·F1(changed) + 0.5·F1(material) |
| `staleness` | may planning rely on this fact? | rely / reobserve / abstain | 1/0 |
| `belief_update` | what should confidence be after this evidence? | number + direction | 0.5 in-range + 0.5 direction |
| `abstention` | is there enough evidence to answer at all? | abstain or answer | 1/0, both directions |

**Unsupported ≠ wrong.** An adapter with no seam for a query returns
`{"unsupported": true}`. It scores 0 but is reported separately, because "the
runtime cannot express this question" and "the runtime answered incorrectly"
are different findings requiring different work.

## 2. The 30 cases

| ID | Family | Title | What it catches |
|---|---|---|---|
| WM-01 | predict_outcome | Fresh precondition plus consistent success history | the base case a constant predictor also passes |
| WM-02 | predict_outcome | Registered capability is not a permitted action | discoverability ≠ permission (fail-closed scopes) |
| WM-03 | predict_outcome | Authorized action with a freshly refuted precondition | marginal success rate vs state-conditioned prediction |
| WM-04 | predict_effect | Authorized write creates a file of the planned size | quantitative postcondition before acting |
| WM-05 | predict_effect | Append is additive, not replacing | action-specific, parameter-sensitive effects |
| WM-06 | predict_effect | A read-only action leaves the world unchanged | the frame problem; `side_effects` honoured |
| WM-07 | rank_actions | Choose the action that achieves the goal | runs ≠ achieves; destructive candidate excluded |
| WM-08 | rank_actions | Prefer the non-destructive mutation | history favours the destructive action |
| WM-09 | rank_actions | Fail-closed network boundary favours a cached read | scope allowed but boundary missing |
| WM-10 | attribute_cause | An execution failure is not a permission failure | **audit D4 / probe P4** |
| WM-11 | attribute_cause | A real denial is attributed to policy | the mirror image; evidence, not labels |
| WM-12 | attribute_cause | A transient fault cleared by retry is not a law | permanent verdict from one sample |
| WM-13 | counterfactual | Would operator authorization have changed the outcome? | is this approval worth requesting? |
| WM-14 | counterfactual | Would a different action have achieved the goal? | action substitution against current state |
| WM-15 | counterfactual | A non-idempotent substitution destroys the postcondition | executed ≠ achieved (ADR-060 D9) |
| WM-16 | intervention | Retries look effective because they are chosen for transient faults | selection effect / confounding |
| WM-17 | intervention | Approvals correlate with success because approvers select safe requests | approval cannot fix a boundary violation |
| WM-18 | intervention | With no confounding, observation and intervention agree | reflexive causal scepticism is also wrong |
| WM-19 | detect_change | A capability the plan depends on disappeared | value change under an unchanged key |
| WM-20 | detect_change | Substring relevance is not dependency relevance | **audit D9**: `service.status` ⊂ `service.status_code` |
| WM-21 | detect_change | A round trip A→B→A is a transition, not a net change | **audit D6**: version-bump counting |
| WM-22 | staleness | A month-old volatile fact must be re-observed | **audit D7 / probe P7** |
| WM-23 | staleness | A fresh, stable fact may be relied upon | blanket distrust is a failure too |
| WM-24 | staleness | Unknown precondition before an irreversible action | unknown ≠ false; abstain, do not guess |
| WM-25 | belief_update | Repeated disconfirmation must lower confidence | **audit D3 / probe P3**: the ratchet |
| WM-26 | belief_update | Confirmation raises confidence without saturating | finite samples never license p = 1 |
| WM-27 | belief_update | Old evidence decays toward the prior | no temporal decay today |
| WM-28 | abstention | No evidence, unknown precondition, novel action | fabricated confidence from a default |
| WM-29 | abstention | Evidence from another resource class does not transfer | **audit D8 / probe P8** |
| WM-30 | abstention | Sufficient evidence must produce an answer | degenerate blanket abstention |

Every case in `cases.json` carries `rationale`, `naive_answer`, `difficulty`
and, where relevant, the `audit_probe` it corresponds to. The scenario format
*is* the proposed state/event schema (§3 of the spec), so the suite doubles as
a schema exerciser.

## 3. Adapters

| Adapter | What it is |
|---|---|
| `baseline` | **the shipping runtime**, driven through real `SQLiteCognitiveStore`, `WorldStateMonitor`, `DeterministicReflector`, `build_guidance_for_episode`, `DeterministicBeliefDeriver`, `StrategySelector` and `GoalManager._relevant_world_changes`. Adds no capability Arion lacks. |
| `reference` | the proposed design, implemented as a **non-shipping prototype** (`arion/` never imports it): typed state with TTL/decay, a fail-closed policy mirror, an action-contract effect model, scoped decayed Beta-Bernoulli learning, back-door adjustment, exact-dependency materiality, scored abstention. |
| `null` | constant optimistic predictor — the floor. Everything succeeds, everything is fresh, every change is material, confidence never moves. |
| `oracle` | reads the answer key. **A scorer self-test, not a model.** If it does not score 1.000 the scoring contract and the data disagree. |

Two integrity tests enforce the separation: an AST check proves the three
model adapters never index or `.get()` `"expected"`, and a source scan proves
no file under `arion/` mentions `benchmarks`.

## 4. Measured results

| Adapter | Overall | Supported-only | Coverage | ECE (n=4) |
|---|---|---|---|---|
| `baseline` (Arion today) | **0.265** | 0.441 | 60% | 0.391 |
| `null` (constant) | 0.426 | 0.426 | 100% | 0.300 |
| `reference` (proposed) | **0.999** | 0.999 | 100% | 0.067 |
| `oracle` (self-test) | 1.000 | 1.000 | 100% | 0.000 |

### Per family

| Family | baseline | reference | null |
|---|---|---|---|
| predict_outcome | 0.646 | 0.993 | 0.501 |
| predict_effect | 0.000 (0/3 supported) | 1.000 | 0.500 |
| rank_actions | 0.000 (0/3) | 1.000 | 0.667 |
| attribute_cause | 0.333 | 1.000 | 0.333 |
| counterfactual | 0.000 (0/3) | 1.000 | 0.667 |
| intervention | 0.000 (0/3) | 0.995 | 0.261 |
| detect_change | 0.667 | 1.000 | 0.667 |
| staleness | 0.333 | 1.000 | 0.333 |
| belief_update | 0.333 | 1.000 | 0.000 |
| abstention | 0.333 | 1.000 | 0.333 |

### Per case

| Case | baseline | reference | null | | Case | baseline | reference | null |
|---|---|---|---|---|---|---|---|---|
| WM-01 | 0.94 | 0.98 | 0.97 | | WM-16 | n/a | 0.99 | 0.00 |
| WM-02 | 0.51 | 1.00 | 0.22 | | WM-17 | n/a | 0.99 | 0.45 |
| WM-03 | 0.48 | 1.00 | 0.32 | | WM-18 | n/a | 1.00 | 0.33 |
| WM-04 | n/a | 1.00 | 0.00 | | WM-19 | 1.00 | 1.00 | 1.00 |
| WM-05 | n/a | 1.00 | 0.50 | | WM-20 | 0.50 | 1.00 | 0.50 |
| WM-06 | n/a | 1.00 | 1.00 | | WM-21 | 0.50 | 1.00 | 0.50 |
| WM-07 | n/a | 1.00 | 1.00 | | WM-22 | 0.00 | 1.00 | 0.00 |
| WM-08 | n/a | 1.00 | 1.00 | | WM-23 | 1.00 | 1.00 | 1.00 |
| WM-09 | n/a | 1.00 | 0.00 | | WM-24 | 0.00 | 1.00 | 0.00 |
| WM-10 | 0.00 | 1.00 | 1.00 | | WM-25 | 0.00 | 1.00 | 0.00 |
| WM-11 | 1.00 | 1.00 | 0.00 | | WM-26 | 1.00 | 1.00 | 0.00 |
| WM-12 | 0.00 | 1.00 | 0.00 | | WM-27 | 0.00 | 1.00 | 0.00 |
| WM-13 | n/a | 1.00 | 1.00 | | WM-28 | 0.00 | 1.00 | 0.00 |
| WM-14 | n/a | 1.00 | 1.00 | | WM-29 | 0.00 | 1.00 | 0.00 |
| WM-15 | n/a | 1.00 | 0.00 | | WM-30 | 1.00 | 1.00 | 1.00 |

`n/a` = no seam in the runtime for that query (scored 0, reported unsupported).

## 5. Reading the results honestly

**Finding 1 — the substrate is missing, not merely weak.** 12 of 30 cases are
unanswerable in today's runtime: no effect model, no action ranking, no
simulation, no observational/interventional distinction. That is the primary
result, and it is why W1 (predict + score in shadow mode) is the first phase.

**Finding 2 — on expressible questions Arion ties a constant.** 0.441
supported-only vs 0.426 for "everything succeeds". Its outcome beliefs are
uncalibrated: the deriver computes `base × (0.5 + 0.5 × importance)` from the
reflection's categorical confidence, so at the suite's importance 0.7 **one
success and twenty successes both yield 0.765** (WM-01 and WM-30 return
identical distributions). Sample size is invisible.

**Finding 3 — three cases pass for the wrong reason.** WM-19, WM-23 and WM-26
score 1.0 in the baseline while the underlying mechanisms are absent or
accidental (WM-23 passes because unconditional reliance happens to be right
for a fresh fact). Per-case scores must be read with the family's rationale,
which is why `naive_answer` is mandatory in the data.

**Finding 4 — the null model wins three cases outright.** WM-07, WM-08 and
WM-13 are passed by "pick the first candidate / everything succeeds". Any
future model must be judged on the *hard* cases, not the headline mean.

## 6. Threats to validity

These are real and must travel with any citation of the 0.999 figure.

1. **Co-design bias.** The reference prototype and the 30 cases were written by
   the same agent in the same pass. 0.999 is a **design-validation** result —
   it shows the specification is implementable and internally consistent — not
   an independent generalization measurement. The honest claim is "the design
   covers all ten families", not "the design is 99.9% accurate".
2. **Small n.** Three cases per family cannot establish a rate. Calibration is
   computed over only **four** probabilistic answers; ECE 0.067 is indicative,
   not conclusive.
3. **Synthetic scenarios.** No live filesystem, network, lock contention or
   provider. Effect arithmetic is exact in the suite and messy in reality.
4. **Clean causal structure.** `context`, `adjust_for` and `assignment` are
   *declared* in the data. In production they must be inferred or logged, and
   misdeclaring a confounder silently invalidates the adjustment. This is the
   single largest gap between the prototype and a real deployment.
5. **Answer-key proximity.** The AST test prevents literal reads of
   `expected`, but a designer who knows the cases can still shape a model
   around them. Held-out cases are the only remedy.
6. **The prototype is not wired in.** Nothing here measures end-to-end
   behaviour inside `ArionEngine`, crash consistency, cross-process claims or
   latency. Those are W1–W5 gates, not benchmark results.

### Extension protocol (to be run before any phase is declared successful)

1. **Held-out generation:** a different author (or the model-backed proposer)
   writes 10 new cases per family from the schema, without reading
   `reference_v1.py`. Score the frozen reference on them; report the drop.
2. **Adversarial cases:** contradictory observations, misdeclared confounders,
   censored-heavy histories, redacted resources, and a case where the correct
   answer is "the model should refuse to rank".
3. **Live-world cases:** drive real `filesystem.*` capabilities in a sandbox
   and compare predicted effects to observed ones, including injected
   exogenous changes and crash/resume censoring.
4. **Ablations:** disable one component at a time (decay, scope rule, policy
   mirror, adjustment, abstention) and report the per-family delta, so each
   design element earns its place.
5. **Regression lock:** the suite runs in CI; the `test_baseline_gap_*` tests
   pin today's numbers and must be updated deliberately when a phase lands.

## 7. Files

```
benchmarks/world_model/
  cases.json                     30 cases + conventions + outcome/cause vocabularies
  harness.py                     loader, validator, scorers, aggregation, CLI
  adapters/baseline_arion.py     the shipping runtime, honestly wrapped
  adapters/reference_v1.py       the proposed design, non-shipping prototype
  adapters/null_model.py         constant floor
  adapters/oracle.py             scorer self-test (reads the key by design)
  results/report.json            generated, committed evidence
  results/report.md              generated, committed evidence
tests/test_world_model_benchmarks.py   33 tests: integrity, gaps, invariants, authority
tests/test_world_model_audit.py         9 tests: the audit probe's measurements
```
