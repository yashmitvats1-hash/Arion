# Agent 17 — Round 3: smallest practical world-model integration specification

**Status: PROPOSED — NOT IMPLEMENTED.** No production change is made or
requested by this document. Production reliability changes belong to **Agent 6**.
No ADR number is assigned; the central registry owns numbering.

**Branch:** `arena/640c8b53-arion` · **HEAD:** `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`
**Evidence:** [`agent17-round3-world-model-audit.md`](agent17-round3-world-model-audit.md)

---

## 0. Precondition — this must not be built yet

The shared milestone gate is not reached. Two defects I re-confirmed this round
are still open at PR #30 head `0b00b323a61f`:

- **R21-C05** — an ordinary execution error (missing file, network timeout)
  produces a "not permitted by current policy" belief.
- **R21-C11** — a legacy episode with `outcome="completed"` and a skipped step
  still mints high-confidence "is achievable" guidance through the real
  planning path.

**A predictor trained on memory that manufactures false success learns the
defect and amplifies it.** Building M1–M4 first would convert a bounded
bookkeeping bug into confident, self-reinforcing false beliefs about the world.
**Order: reliability remediation → independent gate + CI → then M1.**

## 1. Scope discipline

The measured holdout gain (+0.308 decision quality over an outcome-frequency
learner, 26 unseen cases) comes from **four separations**, not from a new
subsystem:

1. observed vs inferred vs hypothesis vs prediction;
2. observational vs interventional evidence;
3. policy authority vs descriptive state;
4. recent vs stale evidence.

Each is a **field plus a rule on records that already exist**. None requires a
planner, scheduler, experiment loop, or model server. The Round-1 proposal of
14 `wm_*` tables and 11 event kinds is withdrawn as over-built.

**Explicitly out of scope, permanently deferred under the no-autonomy rule:**
counterfactual simulation engines, autonomous hypothesis generation, experiment
scheduling, unattended self-modification, neural components, any path by which a
belief grants permission.

## 2. M1 — epistemic typing

**Owner:** Agent 6 (production belief layer). **Depends on:** outcome contract.

Add one field to the existing belief record:

```
kind ∈ {observed, inferred, hypothesis, prediction}
```

Admission rules (executable reference: `benchmarks/causal_v2/epistemics.py`):

| kind | requirement | rights |
|---|---|---|
| `observed` | every supporting item verified | inform planning; support inference |
| `inferred` | explicit derivation rule **and** ≥1 verified observation | inform planning; support inference |
| `hypothesis` | none | **propose an experiment only — never steers planning** |
| `prediction` | a stated basis to extrapolate from | inform planning |

**Invariant, non-negotiable:** *no kind, at any confidence, grants
authorization.* `PermissionPolicy` remains the sole authority. A belief may
never be an input to an authorization decision.

**Migration:** existing rows default to `inferred` — never to `observed`. A
legacy row has no verification provenance, so it must not be promoted to the
strongest kind by default.

**Acceptance tests** (already written against the reference, to be re-pointed at
production by Agent 6): `tests/test_epistemics_reference.py::TestEpistemicKinds`
— 7 tests, including `test_no_kind_can_grant_authorization` over all four kinds.

## 3. M2 — contradiction-directed revision

**Owner:** Agent 6. **Depends on:** M1.

Replace the strictly-higher-confidence ratchet in
`arion/cognition/store.py::persist_belief` with an evidence-directed rule:

- verified contradicting evidence **strictly lowers** confidence, always;
- unverified evidence changes **nothing** — absence of verification is not
  evidence, in either direction;
- older evidence is discounted (half-life 3600 s in the reference);
- the prior record is retained as `superseded`, **never deleted**; the new
  record carries `supersedes` and an appended history entry;
- strong contradiction retracts the claim but keeps it, and a retracted claim
  loses planning rights;
- conflict is detected on the **logical target** `(about, predicate)`, not on
  statement text. The current partial unique index on `(category, statement)`
  lets two differently-worded claims about one target coexist forever.

**Acceptance tests:** `TestContradictionRevision` (8) and
`TestConflictDetection` (3).

## 4. M3 — observational vs interventional tagging

**Owner:** Agent 6. **Depends on:** outcome contract.

Add one field to existing outcome/history records:

```
assignment ∈ {observational, interventional, unknown}
```

- `interventional` — the action was forced by a plan regardless of expected
  success (the ordinary execution path).
- `observational` — the action was chosen *because* success was expected
  (retries after a favourable belief, operator-selected runs).
- `unknown` — legacy rows. **Must never be silently treated as interventional.**

This single field is what makes the measured gain available. Without it, no
distinction between "how often it worked when we chose to try" and "how often it
works when forced" is computable, and the confounded family (hybrid holdout
0.500 — the weakest family) cannot improve at all.

**Acceptance:** a confounded scenario where observational frequency and
interventional rate differ must yield the interventional answer; the
observational-only model must fail it. Reference cases: the `confounded` and
`intervention` families in `benchmarks/causal_v2/corpus.json`.

## 5. M4 — scoped, decayed outcome rates

**Owner:** Agent 6. **Depends on:** M3.

Replace the global "how often did this work" statistic with a pure function over
existing records, conditioned on **preconditions + regime + recency + assignment**.

Rules that the held-out benchmark showed to matter:

- **Abstain rather than guess** when a regime has fewer than 3 relevant samples.
  The reference returns an even hedge, not a confident number.
- **Discount stale evidence** (>3600 s) instead of treating it as current.
- **Never emit a rate as a permission.** A low success rate is a prediction
  about outcomes, not a denial.

**Acceptance:** `tests/test_causal_v2_benchmark.py` — in particular the
abstention-semantics and hedge-not-penalized gates.

## 6. What must be true before any of this ships

Every item below is from the shared milestone contract and is **currently
unmet**:

| requirement | state |
|---|---|
| skipped required work ≠ success | PR #30 strengthens `outcome`; **C11 legacy path still open** |
| ordinary failure ≠ permission denial | **OPEN (C05)**, re-confirmed at `0b00b323` |
| legacy poisoned memory yields no positive guidance | **OPEN (C11)** |
| later verified evidence corrects stale beliefs | **PROPOSED (M2)** |
| no memory record grants authorization | holds today; **must be re-tested after M1** |
| every release-critical behaviour has a regression test | partial |
| exact candidate passes independent gate **and CI** | **BLOCKED — no CI exists** |

**CI blocker, precisely:** no `.github/workflows` on `main` or any candidate
branch. Pushing a workflow is rejected because the GitHub App token lacks
`workflows` scope. This needs a human with that scope (Agent 27 + repo owner).
Until it is resolved, *every* test result in this work — mine included — is
local-only and cannot satisfy the release gate.

## 7. Measurement rules for any future evaluation

Carried forward from the two scoring defects found this round:

1. **Never blend coverage into accuracy.** Report `decision_quality` and
   `coverage` separately. Blending charges honest abstention as failure and
   rewards guessing — exactly the Round-1 artifact.
2. **Justified abstention earns credit; unjustified abstention does not.**
3. **Score distributions against distributions** (`dist_L1`), not against a hard
   modal label. Hard-label Brier and ECE punish correct hedging: the oracle in
   this corpus scores ECE 0.1469 while its `dist_L1` is exactly 0.0.
4. **Withhold the answer key structurally**, not by lint. Pass the adapter only
   a payload that does not contain the key. An AST check on one field name is
   not a leak barrier.
5. **Never let an adapter reference the generator's constants.** I made this
   mistake myself; it inflated holdout from 0.885 to 1.000.
6. **Report per-family n.** With n = 4–6, per-family numbers are noise.

## 8. Honest limits of this specification

The evidence base is **40 synthetic cases against a model I authored in the same
session as the generator**. The held-out split removes co-design with the old
corpus but does not remove author bias. A third-party generator is the next
required validation step before any of M1–M4 is treated as de-risked.

Nothing here is a claim about agency, general intelligence, or consciousness.
