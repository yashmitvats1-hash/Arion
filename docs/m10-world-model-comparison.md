# M10 — World-Model Design Comparison: Symbolic, Statistical, Neural, Hybrid

**Agent 17 · Task 11 · Status: analysis and recommendation (design only).**
**Recommendation:** hybrid — typed symbolic structure with Bayesian parameter
learning; an optional model-backed *proposer* behind the existing `ModelRouter`
seam, never in the deterministic core.

---

## 1. The constraints that decide this

Arion's architecture is not a blank sheet. Six existing commitments eliminate
most of the design space before any accuracy argument is made:

| Constraint | Source | Consequence |
|---|---|---|
| Stdlib-only core, no new dependency | `pyproject.toml` (`dependencies = []`), ADR-002 | no torch/jax/numpy/scipy/pgmpy in the runtime |
| Whole system runs and is tested with **no model** | ADR-005/008 | a deterministic reference path is mandatory, not optional |
| Every derived artefact carries provenance and is auditable | ADR-007/012/014 | opaque latent vectors are not an acceptable belief |
| Informational only; authorization is separate | ADR-009/014 | the model may predict a denial, never grant a permission |
| SQLite durability, cross-process claims, bounded growth | ADR-003/013/028/036 | parameters must be small, serializable and CAS-writable |
| Tiny, non-stationary, self-generated data | measured: one fact key, ~1 episode per task | n is 0–100 per scope, and the agent's own choices generate it |

The last row is the deepest one. Arion does not have a dataset; it has a
trickle of experience that it *chose* to collect. That is a small-sample,
confounded, censored, drifting regime — which is precisely where symbolic
structure earns its keep and where high-capacity learners overfit.

## 2. The four candidates

### A. Symbolic

**Form.** Typed state predicates; action operators with preconditions and
effects (STRIPS/PDDL-style); event calculus or situation calculus for time;
rules for failure attribution; a planner that searches the operator graph.

**Strengths.** Exact postconditions from declared contracts; the frame axiom
is free; explanations are the derivation itself; zero training data; trivially
auditable; deterministic; a natural fit for `ActionSpec`, which *already*
declares `side_effects`, `reversible`, `idempotent`, `retry_safe` and
`default_verification`.

**Weaknesses.** Brittle under noise and unmodelled interference; no graded
confidence; cannot express "this usually works"; a wrong rule is wrong
forever until a human edits it; combinatorial blowup if asked to model the
whole machine; cannot learn a precondition nobody wrote down.

**Fit to Arion.** Excellent for the deontic layer (policy is *literally* a rule
system) and for effect arithmetic (`append_verified` already encodes
`size = prior + appended`). Insufficient alone: WM-12 (transient fault),
WM-16/17 (selection effects) and WM-25/27 (graded, decaying confidence) are not
symbolic questions.

### B. Statistical

**Form.** Beta-Bernoulli / Dirichlet-multinomial posteriors per scope;
logistic regression or naive Bayes over context features; discrete Bayesian
networks or a small structural causal model for adjustment; HMM/Kalman-style
filters for latent status; bandit-style action selection; Page-Hinkley or
CUSUM for drift.

**Strengths.** Calibrated uncertainty from few samples; confidence rises *and
falls*; explicit sample counts; temporal decay is one line; interventional vs
observational evidence can be represented and adjusted for; stdlib-implementable
(closed-form conjugate updates, no autodiff); parameters are a handful of
floats per scope, ideal for SQLite and CAS.

**Weaknesses.** Needs the structure handed to it — which variables, which
scopes, which confounders; a misdeclared confounder silently biases the
adjustment; cannot invent a mechanism; feature engineering is human work;
full SCM inference is out of reach in stdlib.

**Fit to Arion.** Very good. The data regime is exactly conjugate-prior
territory, and the audit's D3 (monotone confidence), D8 (unscoped
generalization) and D13 (no abstention) are all statistical defects with
statistical repairs.

### C. Neural

**Form.** Latent dynamics models (recurrent state-space models of the
Dreamer/RSSM family), learned simulators for planning of the MuZero family,
sequence models over event logs, or an LLM prompted to predict outcomes.

**Strengths.** Can discover structure nobody declared; handles high-dimensional
observations; amortizes complex dynamics; an LLM brings broad prior knowledge
about software ("appending to a file does not truncate it") with zero
task-specific data.

**Weaknesses against Arion's constraints.** Requires dependencies the core
forbids; needs orders of magnitude more data than exists; non-deterministic
and hard to reproduce offline; latent state has no provenance and cannot be
audited; calibration is unreliable without explicit post-hoc correction;
hallucinated postconditions are indistinguishable from derived ones; latency
and cost per step; and a model that "predicts" a permission is one prompt
injection away from asserting one.

**Fit to Arion.** Not as the core. **Admissible as an optional proposer**: the
runtime already has the exact seam for this — `RealModelPlanner` and
`ModelReflector` are model-backed components behind `ModelRouter`, strictly
schema-validated, with deterministic fallback and a `source` marker. A
`ModelHypothesisProposer` could suggest candidate hypotheses or goal
postconditions, which the deterministic path then validates and scores. It
would never own a belief, a parameter, or a decision.

### D. Hybrid (recommended)

**Form.** Symbolic skeleton + statistical parameters:

- **Symbolic:** entity/state/event/action/outcome types; action contracts with
  preconditions, effects and the frame axiom; a fail-closed policy mirror;
  hypothesis scope, mechanism and falsifier; dependency graph for materiality.
- **Statistical:** decayed Beta-Bernoulli per scope; separate interventional,
  observational and censored counts; back-door adjustment over declared
  covariates; reliability bins and ECE; Page-Hinkley drift; abstention
  thresholds.
- **Optional neural:** hypothesis/postcondition *proposals* behind
  `ModelRouter`, validated, advisory, deterministic fallback.

**Why this split.** Structure is what Arion can *declare* and audit; numbers
are what it must *learn*. Contracts give exact answers where the world is
deterministic (WM-04/05/06); statistics give graded answers where it is not
(WM-12/25/26/27); the policy mirror gives fail-closed answers where the world
is deontic (WM-02/09/17); adjustment separates correlation from causation
(WM-16/18); abstention handles the rest (WM-24/28/29).

## 3. Decision matrix

Scores 0–5 against Arion's constraints, not against generic ML benchmarks.

| Criterion | Symbolic | Statistical | Neural | Hybrid |
|---|---|---|---|---|
| Stdlib-only implementability | 5 | 5 | 0 | 5 |
| Deterministic offline testing (ADR-008) | 5 | 5 | 1 | 5 |
| Provenance / auditability (ADR-007) | 5 | 4 | 1 | 5 |
| Authority isolation safety | 5 | 5 | 2 | 5 |
| Works at n = 0–10 per scope | 4 | 5 | 0 | 5 |
| Graded, calibrated uncertainty | 0 | 5 | 2 | 5 |
| Confidence can fall / decay | 1 | 5 | 3 | 5 |
| Exact postconditions & frame axiom | 5 | 2 | 2 | 5 |
| Causal vs correlational distinction | 2 | 4 | 1 | 5 |
| Handles unmodelled interference | 1 | 3 | 4 | 3 |
| Discovers undeclared structure | 0 | 2 | 5 | 3 |
| SQLite / CAS / bounded storage | 5 | 5 | 1 | 5 |
| Per-step latency and cost | 5 | 5 | 1 | 5 |
| Effort to first useful increment | 4 | 4 | 1 | 4 |
| **Total (max 70)** | **47** | **59** | **24** | **65** |

The matrix is a judgement, not a measurement; the measured evidence is §4.

## 4. Capability coverage against the 30 cases

Which families each design can address *in principle*, and what the two
implemented adapters actually scored (from `results/report.json`):

| Family | Symbolic alone | Statistical alone | Neural alone | Hybrid | baseline (measured) | reference (measured) |
|---|---|---|---|---|---|---|
| predict_outcome | partial (no grades) | yes | yes | yes | 0.646 | 0.993 |
| predict_effect | yes | weak | yes | yes | 0.000 (no seam) | 1.000 |
| rank_actions | yes | yes | yes | yes | 0.000 (no seam) | 1.000 |
| attribute_cause | yes (rules) | weak | weak | yes | 0.333 | 1.000 |
| counterfactual | yes | weak | yes | yes | 0.000 (no seam) | 1.000 |
| intervention | no | yes | weak | yes | 0.000 (no seam) | 0.995 |
| detect_change | yes | yes | yes | yes | 0.667 | 1.000 |
| staleness | partial | yes | weak | yes | 0.333 | 1.000 |
| belief_update | no | yes | partial | yes | 0.333 | 1.000 |
| abstention | no | yes | weak | yes | 0.333 | 1.000 |

**Ablation reading of the reference prototype.** Each scored family is carried
by a specific component, which is how each element earns its place:

| Component | Families it carries | If removed |
|---|---|---|
| Policy mirror | WM-02, WM-09, WM-17 | outcome prediction collapses on every fail-closed case |
| Action contracts + frame axiom | WM-04/05/06, WM-08, WM-15 | effect prediction and goal-satisfaction ranking fail |
| Scoped evidence rule | WM-29, WM-03 | one failure poisons unrelated goals (today's D8) |
| Decayed Beta posterior | WM-25/26/27 | confidence becomes a ratchet (today's D3) |
| Back-door adjustment | WM-16/17/18 | retry/approval folklore becomes "causal" knowledge |
| Exact dependency materiality | WM-20/21 | spurious replans (today's D9) |
| TTL + volatility reliance gate | WM-22/23/24 | stale state misleads planning (today's D7) |
| Scored abstention | WM-28/29/30 | fabricated confidence, or paralysis |

These ablations are specified but **not yet run**; running them is item 4 of
the benchmark extension protocol.

## 5. Cost, effort and risk

| Design | First useful increment | Ongoing cost | Dominant risk |
|---|---|---|---|
| Symbolic | contracts for 8 actions + effect algebra (W0–W1) | rule maintenance | silent brittleness; a wrong rule never self-corrects |
| Statistical | scope key + decayed counts + scoring (W1) | scope design, calibration monitoring | misdeclared confounders; scope explosion |
| Neural | provider integration + validation + fallback | tokens/latency per step, eval harness | unauditable claims; injection; non-reproducibility |
| Hybrid | W0 schema → W1 shadow predict/score | both of the above, bounded | complexity; two update paths must not disagree |

The hybrid's specific risk is **two authorities for one number**. The design
forecloses it the way the repo already does elsewhere (ADR-061 D1, ADR-062):
one authoritative declaration, derived views, fail closed on ambiguity. Here:
contracts are the only source of *structure*, `wm_action_stats` the only source
of *rates*, and the predictor is the only place they combine. A structural
block always dominates a statistical estimate; a statistical estimate never
edits a contract.

## 6. Recommendation

**Adopt the hybrid.** Concretely:

1. **W0–W1:** symbolic schema + contracts + immutable prediction commit +
   typed scoring, in shadow mode. Deterministic, stdlib, no behaviour change.
2. **W2:** statistical layer — scoped decayed posteriors, censored counts,
   attribution split, contradiction records.
3. **W3:** symbolic simulation + statistical ranking, exposed as advice.
4. **W4:** dependency-exact change detection + drift.
5. **W5:** calibration-driven abstention and reliance gating.
6. **Later, optional:** `ModelHypothesisProposer` behind `ModelRouter`, with
   strict schema validation, deterministic fallback, `source="model"` marking,
   and no authority — the `RealModelPlanner` pattern applied to hypotheses.

**What would change this recommendation.** If Arion later accumulates large,
logged, *randomized* interaction histories (e.g. a fleet of agents with
exploration enabled), a learned dynamics model becomes worth its dependencies
and should be evaluated as a *challenger* against this suite plus held-out
cases — still behind a seam, still advisory, still required to beat the hybrid
on calibration as well as accuracy. Until that data exists, a neural core
would be capacity without evidence.

**What this recommendation does not claim.** That a hybrid world model
produces general intelligence, agency or consciousness. It claims only that
this combination is the one that fits Arion's constraints and covers the ten
benchmark families with auditable, deterministic, small-sample machinery.
