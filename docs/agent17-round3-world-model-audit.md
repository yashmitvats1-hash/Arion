# Agent 17 — Round 3 World Model, Causal Reasoning and Prediction Audit

**Branch:** `arena/640c8b53-arion`
**HEAD:** `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` (work uncommitted, not pushed, no PR)
**Live `main` at inspection:** `77dad38ed05e4992a471f86c205a626e96ab81a0`
**Candidate inspected:** PR #30 head `0b00b323a61f` (advanced from `113b788f` during Round 2.2)
**Environment:** Python 3.11.2, pytest 9.2.0, editable `arion[dev]`, zero runtime deps
**Date:** 2026-12-04

**Status legend:** CONFIRMED = reproduced by me · FIXED = verified repaired ·
PROPOSED = designed, not implemented · NOT TESTED · BLOCKED

---

## 0. Headline results

1. **The Round-1 headline "baseline loses to a constant predictor" was a scoring
   artifact, not a capability finding.** On the cases it answers, the baseline
   is *more* accurate than the constant predictor. CONFIRMED, §2.
2. **The Round-1 reference score of 0.999 was co-designed and is not a
   generalization result.** I rebuilt the benchmark to remove co-design and
   found **two leakage defects in my own new work**, fixed both, and report the
   lower honest number. CONFIRMED, §3–§4.
3. **The hybrid architecture's principle does transfer to held-out cases** —
   0.885 vs 0.577 (frequency learner) vs 0.500 (constant), on 26 unseen cases
   with a *derived* answer key. CONFIRMED, §4.
4. **Production has no world model at all** — no prediction, intervention,
   counterfactual or confounding vocabulary anywhere in `arion/`. CONFIRMED, §1.
5. **Ordinary execution errors still become permission-denial beliefs** at
   PR #30's current head. CONFIRMED, still open, §6.

---

## 1. Audit of the current implementation (item 1) — CONFIRMED

```bash
grep -n "^class \|^def \|    def " arion/cognition/world_state.py
grep -rniE "predict|counterfactual|intervention|confound" arion/ --include=*.py
```

`arion/cognition/world_state.py` contains exactly one class,
`WorldStateMonitor`, with five methods: `observe`, `current_state`,
`changed_since`, `stale_facts`, `_emit`. It is a **key-value change detector
with staleness reporting**, not a predictive model.

The second grep returns **nothing**. There is no prediction, causal,
interventional or counterfactual code in production. The only production
`observe()` call is `bootstrap.py:173`, recording `registered_capabilities`.

**Conclusion:** "world model" currently means "a table of facts with
timestamps". Every predictive capability discussed below is PROPOSED, not
implemented. Neither `main` nor PR #30 adds any.

## 2. Why the baseline loses to a constant predictor (items 2, 3) — CONFIRMED

Reproduced the Round-1 benchmark:

```bash
.venv/bin/python benchmarks/world_model/harness.py
```

| adapter | overall | supported-only | coverage | ECE |
|---|---|---|---|---|
| baseline | 0.2646 | 0.4411 | 60% | 0.3912 |
| null (constant) | 0.4262 | 0.4262 | 100% | 0.3000 |
| reference | 0.9988 | 0.9988 | 100% | 0.0665 |
| oracle | 1.0000 | 1.0000 | 100% | 0.0000 |

**The identity:** `0.4411 × 0.60 = 0.2647 ≈ 0.2646`. The blended score is
exactly `supported_mean × coverage`.

**The decomposition** (`docs/evidence/round1-coverage-artifact.json`):

| subset | baseline | null |
|---|---|---|
| the 18 cases **both** attempt | **0.4411** | 0.3612 |
| head-to-head on those 18 | **4 wins** | 2 wins (12 ties) |
| the 12 cases baseline declines | 0.0 (by rule) | **0.5236** |

**Diagnosis:** the baseline is *better* where it answers. It loses the blended
number because `harness.py:127-128` scores a declared `unsupported` as **0.0**,
while the constant model collects partial credit for hedged guesses on those
same 12 cases. The benchmark **penalizes honest incapability and rewards
guessing**.

This is the same error the whole project is fighting, reproduced in my own
measurement instrument: a confident unsupported claim scored better than an
honest "I cannot answer this". The Round-1 report's framing was wrong and is
withdrawn.

## 3. Challenging the reference prototype (item 4) — CONFIRMED

**Direct answer-key leakage: none found.** The AST guard passes, and the one
`case["expected"]` occurrence in `reference_v1.py` is inside the module
docstring (line 22), correctly ignored:

```bash
.venv/bin/python -m pytest tests/test_world_model_benchmarks.py::test_model_adapters_never_read_the_answer_key -o addopts="" -q
# 1 passed
```

**But the guard is weaker than it looks.** It only inspects the field name
`"expected"`. The Round-1 cases also carry `rationale` (a prose explanation of
the answer) and `naive_answer`. Neither is checked. I verified by grep that the
reference adapter reads none of them — so no actual leak — but the *guard* would
not have caught one.

**The real problem is co-design, which no lint can detect.** The 30 cases and
the adapter's rules were authored together. A 0.999 score cannot separate a
sound architecture from rules fitted to those cases. The only honest test is a
corpus the adapter has never seen, with an answer key nobody authored.

## 4. The frozen Round-3 causal benchmark (items 5, 6, 10, 11) — CONFIRMED

New: `benchmarks/causal_v2/` — generator, frozen corpus, withholding harness,
four adapters.

### Design corrections

| Round-1 problem | Round-3 fix |
|---|---|
| answer key hand-authored alongside the rules | key **derived** from an explicit structural causal model, seeded (`SEED=20261204`) |
| adapter receives the whole case incl. the key | harness passes **only `case["payload"]`**; the key is absent by construction |
| abstention scored 0, guessing rewarded | justified abstention earns full credit; `unsupported` is a **coverage** metric, never averaged into accuracy |
| one blended headline number | `decision_quality` and `coverage` reported **separately**; blending across differing coverage is refused |
| Brier against a hard label punishes calibration | added `dist_L1` (0 iff the distribution is exactly right); hard-label Brier retained but renamed `brier_vs_modal` |

### Causal structure

`C` (environment regime) is a **confounder**: it drives both the historical
decision to act and the outcome. Observational history is therefore
selection-biased toward favourable regimes. An interventional query (`do(A)`)
removes that bias, so the correct answer differs from the observational
frequency. A model conflating "how often it worked when we chose to try" with
"how often it works when forced" fails the interventional family.

**40 cases, 14 dev / 26 holdout**, six families: observational (8),
intervention (8), confounded (6), missing_observation (6),
environment_change (6), authorization (6).
Frozen: `sha256=0f0efbbafa41a112970e7ed5763ac49ae27c7d07e43ce6bf56d234693830a046`.

### Two defects I found in my own new benchmark and fixed

**(a) The answer key was not entailed by the evidence.** For an unauthorized
*read*, the payload still listed `filesystem:read` as allowed, so the key said
`denied` while the evidence showed permission. This scored a *correct* model
wrong on CV-007 and CV-027. Found by inspecting the hybrid's only two failures
rather than accepting them as model error. Fixed in `scm.py::_payload`; pinned
by `test_denied_cases_actually_withhold_the_required_scope`.

**(b) Parameter leakage in my own hybrid adapter.** It hard-coded
`_REGIME_RATE = {"stable": 1.0, "degraded": 0.4}` — the SCM's *true generating
constants*. That is not inference. With it, holdout scored a flattering 1.000.
I removed the table and replaced it with estimation from observed attempts in
that regime, hedging when a regime has fewer than 3 samples. **The score fell
from 1.000 to 0.885, and that lower number is the real one.** Pinned by
`test_adapters_never_reference_the_scm_generating_constants`.

### Results after both fixes

```bash
.venv/bin/python -m benchmarks.causal_v2.harness --split holdout
.venv/bin/python -m benchmarks.causal_v2.harness --split dev
```

**HOLDOUT (26 unseen cases) — the generalization test:**

| adapter | decision_quality | coverage | dist_L1 | ECE | abstain (just/unjust) |
|---|---|---|---|---|---|
| null | 0.5000 | 100% | 0.9245 | 0.5000 | 0/0 |
| frequency | 0.5769 | 100% | 0.7181 | 0.2841 | 0/0 |
| **hybrid** | **0.8846** | 100% | **0.2092** | **0.0773** | 1/0 |
| oracle | 1.0000 | 100% | 0.0000 | 0.1469 | 0/0 |

**DEV (14 cases):** hybrid 0.9286, frequency 0.4286, null 0.4286.

**No co-design signature:** holdout (0.885) is within 0.05 of dev (0.929). A
fitted model would collapse on unseen cases.

Per-family holdout, hybrid: authorization 1.000 (n=4), confounded 0.500 (n=4),
environment_change 0.800 (n=5), intervention 1.000 (n=5),
missing_observation 1.000 (n=4), observational 1.000 (n=4).

### Honest calibration reporting (item 11)

- The **oracle's ECE is 0.1469, not 0** — because ECE here is computed against
  the *modal outcome as a hard label*, which penalizes a correct hedge. Its
  `dist_L1` is exactly 0.0, which is the metric that does not punish calibrated
  uncertainty. Reporting only ECE would make a perfect model look miscalibrated.
- The hybrid's ECE (0.0773) is *lower* than the oracle's on that metric. That is
  an artifact of the hard-label formulation, **not** evidence the hybrid is
  better calibrated than truth. Stated explicitly to prevent misreading.
- Per-family n is 4–6. **Per-family numbers are noisy and must not be quoted as
  precise capability estimates.** Only the aggregate holdout comparison
  (26 cases) is claimed.
- The confidence values in the epistemics module are labelled
  `uncalibrated_pseudo_count_mean`. They are **not** probabilities.

### What this does and does not show

**Shows:** separating policy (deontic), state (descriptive), effect
(mechanistic) and outcome (statistical) reasoning, and preferring interventional
over observational evidence, beats outcome-frequency learning by **+0.308** on
held-out cases with a derived key and no parameter leakage.

**Does not show:** general intelligence, agency, consciousness, or live
production performance. This is a synthetic, deterministic, offline benchmark
of 40 cases against a model I wrote. It is a design-validation signal, not a
capability measurement of Arion.

## 5. Epistemic typing and belief revision (items 7, 9) — PROPOSED, executable

New: `benchmarks/causal_v2/epistemics.py` + `tests/test_epistemics_reference.py`
(**25 tests, all passing**). Research code; not imported by `arion/`.

**Item 9 — four kinds with different admission rules and rights:**

| kind | admission requirement | rights |
|---|---|---|
| OBSERVED | all supporting evidence verified | inform planning, support inference |
| INFERRED | explicit derivation rule + ≥1 verified observation | inform planning, support inference |
| HYPOTHESIS | none | **propose experiment only** |
| PREDICTION | a basis to extrapolate from | inform planning |

**No kind can grant authorization.** Tested for all four.

**Item 7 — contradiction always lowers confidence.** Decayed-Beta pseudo-counts
(half-life 3600 s). Verified properties:

- contradicting verified evidence **strictly decreases** confidence;
- a lower-confidence correction is **not blocked** (production's
  strictly-higher-only ratchet refuses exactly this);
- the prior claim is returned **SUPERSEDED, never deleted**, with full evidence
  and history intact and `supersedes` pointing back;
- strong contradiction → **RETRACTED but retained**, and loses planning rights;
- **unverified evidence moves nothing** — absence of verification is not evidence;
- stale contradiction counts less than fresh;
- conflict detection is on the **logical target** `(about, predicate)`, not
  statement text — production's partial unique index is keyed on
  `(category, statement)`, so two differently-worded claims about one target
  never meet.

## 6. Execution errors must not become permission beliefs (item 8) — CONFIRMED OPEN

Re-ran my Round-2.2 guarantee gates against PR #30's **current** head:

```bash
git archive origin/arena/851b650e-arion | tar -x -C /tmp/v3/pr30
cp tests/test_agent17_learning_guarantees.py /tmp/v3/pr30/tests/
cd /tmp/v3/pr30 && /home/user/Arion/.venv/bin/python -m pytest tests/test_agent17_learning_guarantees.py -o addopts="" -q
# 12 passed, 5 xfailed
```

Unchanged from Round 2.2. `arion/cognition/deriver.py` at `0b00b323` still guards
only the `prefer` branch; the `avoid` branch still maps every failure to
`"... is not permitted by current policy"`.

| cause | genuine denial event | permission belief | correct |
|---|---|---|---|
| missing file | no | **yes** | **NO** |
| network timeout | no | **yes** | **NO** |
| malformed result | no | no | yes |
| genuine denial | yes | yes | yes |

The five remaining xfails are exactly PR #30's own admitted `R21-C05` (2) and
`R21-C11` (3). My independent measurement agrees with its self-assessment.

The **rule** that would fix it is specified and executable in `epistemics.py`:
a `not_permitted` predicate may only be `OBSERVED`, only from a verified
`permission.denied`/`approval.denied` event, and must carry the exact scope.
Six tests pin it. **PROPOSED — production change belongs to Agent 6.**

## 7. Smallest practical integratable model (item 12) — PROPOSED

Ordered by value per unit of risk. **Nothing here should be built before the
reliability gate passes** — a predictor trained on memory that manufactures
false success will learn the defect and amplify it.

**M1 — Epistemic typing (smallest, highest value).** Add a `kind` field to
beliefs and gate promotion on it. No new subsystem, no scheduler, no
experiment loop. Directly implements §5 and closes the
observed/inferred/hypothesis/prediction conflation. Depends on Agent 6's
outcome contract.

**M2 — Contradiction-driven revision.** Replace the strictly-higher-confidence
ratchet with the evidence-directed rule in §5. Requires M1 so a retracted claim
can lose rights without being deleted.

**M3 — Observational vs interventional tagging on history records.** One field
(`assignment`) on the existing history rows. This is what makes the +0.308
holdout gain available at all; without it no causal correction is possible.
Cheap, additive, no new authority.

**M4 — Scoped, decayed outcome rates.** Replace "how often did this work"
with "how often did this work *under these preconditions, recently, when
forced*". Pure function over existing records.

**Explicitly deferred:** counterfactual simulation, hypothesis generation,
experiment scheduling, neural components. Each adds an autonomy surface, and
none is needed for the measured gain. The Round-1 `wm_*` schema (14 tables,
11 event kinds) is **over-built for M1–M4** and should be reduced, not
implemented as specified.

## 8. Test evidence — all LOCAL

| command | result | exit |
|---|---|---|
| `.venv/bin/python -m pytest -o addopts="" -q` | **2180 passed, 2 skipped, 40 xfailed**, 219.24 s | 0 |
| `... tests/test_causal_v2_benchmark.py -o addopts="" -q` | **21 passed** | 0 |
| `... tests/test_epistemics_reference.py -o addopts="" -q` | **25 passed** | 0 |
| `... tests/test_agent17_learning_guarantees.py -o addopts="" -q` (baseline) | 7 passed, 10 xfailed | 0 |
| same file on PR #30 `0b00b323` | 12 passed, 5 xfailed | 0 |
| `.venv/bin/python benchmarks/world_model/harness.py` | Round-1 numbers reproduced exactly | 0 |
| `.venv/bin/python -m benchmarks.causal_v2.harness --split holdout` | table in §4 | 0 |

**GitHub Actions: NOT TESTED — none exists.** No `.github/workflows` on `main`
or any candidate branch. PR #27 documents that the push is rejected because the
GitHub App token lacks `workflows` scope. Landing it requires a human with that
scope (Agent 27 + repo owner). Every number above is local.

## 9. Limitations and unverified assumptions

1. **40 synthetic cases against a model I wrote.** The holdout split removes
   co-design with the *old* corpus, but I authored both the SCM and the hybrid
   adapter in this session. A truly independent test needs a third party's
   generator. This is the strongest remaining threat to the §4 claim.
2. **Deterministic ground truth given the regime.** Uncertainty is the agent's
   ignorance of the regime, not stochastic outcomes. Real environments have
   irreducible noise this corpus does not model.
3. **Per-family n = 4–6.** Only the 26-case aggregate is claimed.
4. **Two leakage defects were found and fixed by me, in my own work.** I cannot
   rule out a third that I did not think to look for.
5. **`epistemics.py` is a reference spec, not production.** Its 25 passing tests
   prove the *spec* is coherent, not that Arion behaves this way.
6. **No live-model runs.** Deterministic spine only.
7. **Shallow clone.** Ancestry checks against `main` are unreliable here; I make
   no claim about whether PR #30 is rebased.
8. **Round-1 `wm_*` schema remains PROPOSED and over-built.** Not implemented,
   not validated, and now recommended for reduction.

## 10. Boundary statement

Nothing in this report is evidence about consciousness, agency, or general
intelligence. The benchmark measures whether a small deterministic model can
separate observation from intervention on 40 synthetic cases. Operational
prediction accuracy is not an indicator of phenomenal experience, and no
result here should be cited as one.
