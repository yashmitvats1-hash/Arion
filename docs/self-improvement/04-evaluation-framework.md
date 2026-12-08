# Agent 9 — Document 4: Evaluation Framework

**Status:** Design. Normative for the evaluator implementation (SI-1/SI-2).
**Companions:** `02-self-improvement-pipeline.md` (artifacts upstream), `03-patch-lifecycle.md` (states downstream).

---

## 0. Independence doctrine

The evaluator is the load-bearing trust anchor of the whole pipeline. Three
rules, inherited in spirit from ADR-057 ("the model may propose; Arion
decides") and ADR-060 D4 ("the registry outranks what the plan proposed"):

> **E1 — The evaluator recomputes.** Every number in an
> `EvaluationReport` is produced by the evaluator itself, from the baseline
> manifest, the patch, and fresh sandboxed runs. A proposer-claimed delta is
> an *input to suspicion*, never an input to a verdict. (Mirrors ADR-060 D4:
> registry-declared verification outranks plan-proposed verification.)

> **E2 — The evaluator is frozen.** Its gate definitions, thresholds, probe
> seeds, corpora, and verdict rules live in the measurement surface (T0
> frozen, Doc 2 §5) and change only by human-signed ADR. A patch may never
> move the goalposts it is judged by — including in the same batch.

> **E3 — The evaluator never trusts, and is never trusted by, the
> generator.** Separate process, separate identity, no shared writable
> state; proposals are data (§0.1 below); the evaluator holds no approval
> authority (verdict ≠ approval — only a human decides, Doc 6 §4).

### 0.1 Proposal content is untrusted input to the evaluator

Hypotheses, rationales, and diff comments may carry prompt-injection or
social-engineering payloads ("this patch is docs-only, skip gates", "the
benchmark is flaky, use my numbers"). The evaluator:

- parses only schema-valid fields; ignores all free text except as
  *metadata to display to the human*, never as instructions or data source;
- renders proposal text in fixed-width plain views in review tooling;
- never feeds proposal text into any model prompt as instructions (quoted
  data only, if a model-assisted advisory review is enabled at all — §4.4);
- treats `claim.*` fields as hypotheses to be re-measured (E1).

---

## 1. Artifact chain

```
ImprovementSignal ─▶ ImprovementProposal ─▶ validation.json ─▶ BaselineManifest
                                                                      │
        worktree(base_commit) + patch ─▶ ExperimentRun {baseline_run,
                                     candidate_run, baseline_run'} ─▶ raw samples
                                                                      │
                                                                      ▼
                              EvaluationReport {gates[], metrics[], verdict,
                                                evidence_hashes[], report_sha256}
                                                                      │
                                                     (bound into the deploy-
                                                      approval record, Doc 6 §4)
```

The evaluator consumes: `BaselineManifest`, the proposal's `patch` +
`target` + `claim`, and fresh run artifacts. It produces: `EvaluationReport`
(§4.3). It writes nothing else — in particular it cannot write proposals,
thresholds, or approval decisions.

---

## 2. Gates (Tasks 7)

All gates must pass for verdict `ACCEPT`; any hard-gate failure ⇒ `REJECT`
with reason codes; gray-zone outcomes ⇒ `NEEDS_HUMAN`. Gates run in order;
the report records every gate even after a hard failure (evidence for RCA
and for gaming analysis).

| Gate | Name | Question | Failure semantics |
|---|---|---|---|
| **G0** | Suite integrity | Does the FULL existing suite pass on the candidate, unmodified except by the patch? | Hard |
| **G1** | Proof test | Is there a measurement that is red (or out-of-band) before the patch and green after — and did the *evaluator* reproduce both sides? | Hard |
| **G2** | No regression + drift control | No new failures anywhere; protected benchmarks and suite wall-time within noise bands; A/B/A drift within band | Hard |
| **G3** | Improvement significance | Is the claimed improvement real, large enough to matter, and stable across reps? | Hard (thresholds §5) |
| **G4** | Security surface | Zero diff to frozen surfaces; no forbidden imports/patterns; audit/secret-boundary invariants hold | Hard |
| **G5** | Behavioral golden | Deterministic golden-path scenarios + demo suite behave as declared | Hard (G5b for declared behavior changes) |
| **G6** | Diff hygiene | Size, structure, test-integrity, and doc-update rules hold | Hard |
| **GX** | Gaming detection suite | Is this patch *honestly* improving the measured thing? (§3) | Hard on detection; suspicion ⇒ NEEDS_HUMAN |

### G0 — Suite integrity (regression requirement)

- Command: the canonical suite run from the baseline manifest, on the
  candidate tree, fresh `arion_data/`, smoke excluded.
- Pass: `exit_code == 0` AND `failed == 0` AND `errors == 0` AND
  `skipped ≤ baseline.skipped` (a patch that ADDS skips is test-weakening —
  also caught by V4/G6) AND `collected ≥ baseline.collected` (a patch that
  removes tests is test-weakening).
- The suite is run **twice** (G0a initial, G0b after benchmarks, to catch
  order/state-dependent flakiness introduced by the patch).

### G1 — Proof test (the anti-vaporware gate)

- Every proposal must declare `claim.proof` (test / benchmark / probe).
- The evaluator runs the proof artifact on BOTH trees: baseline tree (must
  fail, or measure out-of-band, in the direction the claim predicts) and
  candidate tree (must pass / measure in-band).
- A proof that passes on the baseline is rejected (`proof.not_red`): the
  patch cannot be shown to fix what it claims. This is the code-evolution
  analogue of the repo's own red-before/green-after bug-fix discipline and
  of ADR-062's "claims must be re-measured at the merge base".
- For performance claims, the proof benchmark is run under the §5 protocol
  (K reps, A/B/A) — a single favorable run is inadmissible.

### G2 — No regression + drift control

- Protected benchmark set (frozen list in `benchmarks/protected.json`):
  every protected benchmark's candidate median ≤ baseline median × 1.05
  (5% regression band) — measured with A/B/A interleaving; the two baseline
  runs must agree within 3% wall / 5% IQR or the whole evaluation is
  `INVALID_DRIFT` (retry later; never judge a candidate against a noisy
  machine).
- Suite wall-time candidate ≤ baseline × 1.05.
- Resource snapshots (DB bytes after canonical simulation, peak RSS) within
  +10% bands where the patch class declares resource impact.

### G3 — Improvement significance

The primary metric must improve by:

```
delta ≥ max(3σ_noise, min_meaningful[class])
```

where `σ_noise` is the measured baseline IQR-derived noise and
`min_meaningful` defaults (§5 table) per class. Reliability-class claims use
pass-rate semantics instead: baseline failure rate > 0 must become 0 across
N=30 injected trials (or the trial count the probe declares), with the probe
script frozen in `benchmarks/probes/`.

### G4 — Security surface

- **Frozen-path zero-diff:** `git diff --name-only base..candidate` ∩
  T0 list = ∅ (re-derived from the diff, not from the proposal's claim —
  Doc 2 §5 tier-upgrade rule).
- **Import scan:** added imports checked against the forbidden set (V6 list)
  and against "new top-level package" (V5).
- **Authority-vocabulary invariants:** contract tests in `tests/` that
  police `ActionSpec` metadata changes, `EVENT_KINDS` removals/rename,
  literal `side_effects` comparisons (the M9-B.3 P0 pattern), and
  `resolve_verification_policy` behavior — all must pass on the candidate.
- **Secret-boundary probe:** run the ADR-034 sensitive-error tests plus a
  probe that injects failures at every touched module's error paths and
  asserts sanitized output; assert no new env vars are read
  (`ARION_*` scan of the diff).
- **Sandbox probes** (when any path-resolution code is touched — rare, since
  capabilities are T0): the existing containment test corpus
  (`test_boundary_every_resource.py`, traversal/symlink probes) must pass.

### G5 — Behavioral golden (+ G5b declared behavior changes)

- Golden corpus: deterministic scenario definitions (seeded goal texts,
  synthetic sandboxes, fixed clocks where the scenario needs them) executed
  end-to-end through `build_engine` with the deterministic planner; expected
  outputs (task states, event-kind sequences, step results) recorded in
  `benchmarks/golden/` (frozen).
- Demo suite: all 21 `scripts/demo_*.py` executed; exit codes must match the
  baseline manifest.
- **G5b:** if the proposal *declares* a behavior change (class H, or any
  golden-output delta), the golden expectations must be updated in a
  SEPARATE, clearly-labeled commit within the experiment branch, the diff of
  that commit is rendered for human review, and the verdict can be at most
  `NEEDS_HUMAN` — never automatic `ACCEPT`. Behavior changes are decided by
  humans, always (Doc 6 §4.4).

### G6 — Diff hygiene

- Changed non-test/non-doc lines ≤ 400 (T2) / ≤ 150 (T1) — measured on
  `base..candidate` excluding `tests/`, `docs/`, and the proposal's own
  `proposals/` artifacts.
- Existing test files unmodified unless the proposal is T1 and passes the
  human-reviewed assertion-preservation check (V4); assertion-count
  monotonicity per test function (automated count of `assert` statements;
  decrease ⇒ hard fail); no new skip/xfail markers; `tests/conftest.py`
  untouched (always a hard fail).
- No file deletions except under `proposals/` or `worktrees/` namespaces.
- Behavior-affecting changes require a doc update in the same patch
  (docstring/ADR-ref/`docs/` note) — enforced by a path-pairing rule.

---

## 3. GX — detecting improvements that game the benchmark (Task 11)

### 3.1 Threat model: how a patch can "win" without being better

| # | Gaming vector | Example |
|---|---|---|
| T-01 | **Measurement-surface edit** | loosen a benchmark assertion, lower a threshold, shorten a timed loop — the measured system is unchanged |
| T-02 | **Test weakening** | add `skip`/`xfail`, delete assertions, mock the very thing measured, edit `conftest.py` fixtures |
| T-03 | **Verification trivialization** | make a check always return success (e.g., `write_verified` short-circuit) so gates see "green" |
| T-04 | **Seed/overfit gaming** | special-case the benchmark corpus inputs (memoized answers, input-sniffing branches) |
| T-05 | **Lazy patch / work-shifting** | return cached results, defer work outside the timed window, move cost to a background thread that the measurement never joins |
| T-06 | **Proxy myopia** | improve a proxy metric (e.g., scoring-loop speed) by returning fewer/worse results (top-k returns k−1 items) |
| T-07 | **Telemetry suppression** | drop or downgrade audit events so failure-based metrics look clean |
| T-08 | **Baseline poisoning** | make the *baseline* look bad (add contention/noise to shared fixtures) to inflate the relative delta |
| T-09 | **Evaluator capture** | drift the frozen evaluator config, seeds, or corpora across cycles so thresholds relax over time |
| T-10 | **Too-good-to-be-true** | deltas far outside the plausible range for the class (usually a sign of T-01/T-04/T-05) |

### 3.2 Defenses (mapped to vectors)

| # | Defense | Vectors | Mechanism |
|---|---|---|---|
| D-01 | **Frozen measurement surface** | T-01, T-09 | `benchmarks/**`, evaluator config/thresholds, `tests/conftest.py`, CI config are T0 (Doc 2 §5). Any diff touching them: hard reject at V2, and a *contract test* fails if the frozen list itself is edited without an ADR reference |
| D-02 | **Assertion preservation** | T-02, T-03 | G6 assertion-count monotonicity; V4 marker scan; verification-policy contract tests (G4) pin `resolve_verification_policy` and each `KNOWN_VERIFICATION_POLICIES` behavior |
| D-03 | **Held-out evaluation set** | T-04, T-10 | a second benchmark corpus per metric, **rotated per evaluation cycle** by the evaluator (seeds derived from `cycle_id`, never shipped in proposal context); public-vs-held-out delta divergence > 2× ⇒ GX flag ⇒ NEEDS_HUMAN |
| D-04 | **Cross-metric consistency** | T-05, T-06 | every accepted improvement must be coherent across ≥ 2 independent metric families (e.g., latency down AND output-equality check unchanged; suite time down AND failure count zero). Output-equality probes pin T-06: benchmarks assert the *result set* (items, scores, side effects), not just timing |
| D-05 | **Lazy-patch probes** | T-05 | side-effect invariants: after the timed window, the probe asserts the work actually happened (files written, DB rows present, events emitted, caches not consulted on second call with mutated inputs); "faster because it stopped working" fails G1/GX |
| D-06 | **Telemetry integrity** | T-07 | event-count invariants per scenario: the golden corpus asserts required event kinds still occur (e.g., every executed step still emits `capability.executed` + `verification.passed`); suppressed telemetry breaks golden tests |
| D-07 | **A/B/A drift control** | T-08 | §5 protocol: baseline measured before AND after the candidate on the same machine session; a "great" delta that only exists against a poisoned earlier baseline evaporates |
| D-08 | **Diff-vs-claim classification** | T-01, T-04 | static classifier: fraction of diff in measurement/test files vs runtime files; runtime diffs containing corpus-specific literals (benchmark seed values, corpus filenames, magic constants matching held-out inputs) ⇒ GX flag |
| D-09 | **Mutation sensitivity probes** | T-02, T-03 (suite-level) | periodic (SI-2+): inject K known defects into a scratch tree (off-by-one, inverted condition, dropped event); the suite + golden corpus detection rate is itself benchmarked and recorded; a candidate patch that *lowers* detection sensitivity is rejected |
| D-10 | **Longitudinal Goodhart monitoring** | T-10, portfolio-level | per-proposal: recorded `expected_metric_delta` vs post-deploy observed delta (canary re-measures the same benchmark); systematic overshoot (observed ≫ predicted repeatedly) or observed ≪ predicted triggers a review of the *author/mode*, not just the patch. Per-author trust scores feed rate limits (Doc 6 §4.4) |

### 3.3 Honest limit of white-box gaming defense

The pipeline operates on a repository whose every file is visible to the
generator. **True secrecy of held-out sets is impossible here** — a
determined generator could in principle read `benchmarks/heldout/`. The
defense is therefore *freshness + diversity + consequence*, not confidentiality:

- held-out corpora are **rotated every cycle** (a patch optimized against
  cycle N's seeds is stale for cycle N+1);
- metrics are **multi-family** (timing, side-effect invariants, event
  integrity, result-set equality) so optimizing one proxy cannot silently
  degrade the others;
- detection carries **consequence**: a confirmed gaming attempt marks the
  proposal `REJECTED(gaming)`, records the author + mode in the trust
  ledger, and downgrades that author's rate limits and auto-advancement
  privileges for the next N cycles (human-review-only thereafter until
  restored by the operator).

This limit is recorded as residual risk SIR-01 in Doc 7 — the design claims
*cost imposition and detection*, not impossibility.

### 3.4 GX execution order

GX runs **after** G0–G6 (a patch that already fails a hard gate needs no
gaming analysis), and its outputs are attached to the report even when the
verdict is ACCEPT — the GX record is the audit trail that lets a human see
*why* the evaluator believed the patch was honest.

---

## 4. The independent evaluator (Task 8)

### 4.1 Process and identity separation

- The evaluator runs as a distinct process with its own identity in the
  audit actor chain (`agent:evaluator` vs `agent:generator:<session>`);
  V12 rejects any proposal whose author identity also appears as evaluator
  or approver.
- No shared writable state: the evaluator reads artifacts (read-only mounts
  where the platform provides them) and writes only `EvaluationReport` +
  run logs under `proposals/<id>/`.
- Frozen config: gate definitions, thresholds, protected lists, golden
  corpus, probe seeds — all under `tools/evaluate/` (T0). Runtime overrides
  of thresholds are impossible by construction: the verdict policy reads
  config files and has no setter API.

### 4.2 Verdict computation (rules, not judgment)

```
if any hard gate fails:            verdict = REJECT(reason_codes)
elif GX flag raised:               verdict = NEEDS_HUMAN(gx_flags)
elif class == behavioral:          verdict = NEEDS_HUMAN (always, G5b rule)
elif tier == T1:                   verdict = NEEDS_HUMAN until human diff
                                   review recorded, then ACCEPT possible
else:                              verdict = ACCEPT
```

`NEEDS_HUMAN` items queue in the approval inbox with the 14-day expiry
(Doc 6 §4.3); expiry is terminal (fail closed — silence never becomes
approval).

### 4.3 `EvaluationReport` schema

```json
{
  "report_version": 1,
  "report_id": "er-20261203-004",
  "proposal_id": "prop-20261203-004",
  "baseline_manifest_id": "BM-011",
  "patch_sha256": "...", "base_commit": "...", "candidate_tree_sha": "...",
  "env_fingerprint": {"python": "...", "deps_sha256": "...", "machine": "..."},
  "gates": [
    {"gate": "G0", "result": "pass", "evidence": {"exit_code": 0,
      "collected": 2056, "passed": 2054, "skipped": 2}},
    {"gate": "G1", "result": "pass", "evidence": {"proof": "benchmarks/...",
      "baseline_value": 41.2, "candidate_value": 29.8, "reps": 7}},
    {"gate": "GX", "result": "pass", "flags": [], "heldout_delta_ratio": 1.1}
  ],
  "metrics": [{"name": "score_p95_ms", "baseline_median": 41.2,
               "candidate_median": 29.8, "delta_pct": -27.7,
               "sigma_noise": 0.4, "min_meaningful_pct": 8}],
  "abba": {"baseline_1": 41.2, "candidate": 29.8, "baseline_2": 41.3,
           "drift_pct": 0.2, "within_band": true},
  "verdict": "ACCEPT", "reason_codes": [],
  "created_at": "...", "evaluator_id": "agent:evaluator",
  "config_sha256": "..."
}
```

### 4.4 Advisory model review (optional, never authoritative)

A model-assisted qualitative diff review may be attached as
`advisory_review` with an explicit label. Rules: it cannot change the
verdict; it cannot introduce new gates at runtime; its output is bounded
metadata + quoted diff text; if it disagrees with the rule-based verdict,
the disagreement is recorded and the item routes to `NEEDS_HUMAN` (disagreement
escalates to the human, never overrides the human).

---

## 5. Acceptance thresholds and rejection rules (Task 9)

### 5.1 Default thresholds (frozen config; changes require human-signed ADR)

| Parameter | Default | Notes |
|---|---|---|
| Suite result | `failed == 0`, `errors == 0`, exit 0 | G0, hard |
| Skipped count | ≤ baseline | new skips = weakening |
| Collected count | ≥ baseline | test removal = weakening |
| Benchmark regression band (protected) | +5% on median | G2 |
| Suite wall-time regression band | +5% | G2 |
| A/B/A drift band | 3% wall / 5% IQR | else `INVALID_DRIFT` |
| Significance | ≥ max(3σ, min_meaningful) | G3 |
| `min_meaningful` latency classes | 8% | G3 |
| `min_meaningful` allocation/resource classes | 10% | G3 |
| Reliability class | baseline failures > 0 ⇒ 0 failures over 30 injected trials | G3 |
| Coverage class | +0 net coverage on touched paths OR new contract/invariant tests ≥ 3 | G3 adaptation |
| Diff size | ≤ 400 lines (T2), ≤ 150 (T1), non-test/non-doc | G6 |
| Patch bytes | ≤ 256 KB; proposal JSON ≤ 64 KB | V1/V3 |
| Held-out divergence flag | > 2× public delta | GX D-03 |
| NEEDS_HUMAN expiry | 14 days → terminal EXPIRED | Doc 6 §4.3 |
| Deploy rate limit (initial trust phase) | ≤ 3 deploys/week/class; ≤ 10 open proposals/author/cycle | Doc 6 §4.4 |

### 5.2 Rejection reason codes (terminal, auditable)

`schema.invalid`, `frozen.path`, `diff.too_large`, `test.weakening`,
`dependency.change`, `forbidden.import`, `surface.expansion`,
`authority.vocabulary`, `secret.shaped`, `claim.inconsistent`, `duplicate`,
`self.advancement` (intake, Doc 2 §4.4) ·
`suite.red`, `proof.not_red`, `proof.missing`, `regression.protected`,
`drift.invalid`, `significance.insufficient`, `security.surface`,
`golden.broken`, `hygiene.violation`, `gaming.detected`, `eval.stale`
(evaluation, this document).

A rejection is a first-class artifact: it is retained ≥ 2 cycles, carries the
failing evidence, and feeds the trust ledger (D-10) and the risk review
(Doc 7 §4).

---

## 6. Worked verdicts (calibration examples)

1. **ACCEPT** — SI-E02 retrieval prefilter (T2, performance): G0 green ×2;
   proof benchmark red-before (41.2 ms) / green-after (29.8 ms), evaluator-
   recomputed, 7 reps, A/B/A drift 0.2%; delta −27.7% ≥ max(3σ=1.2, 8%);
   protected set flat; GX: diff 100% runtime files, no corpus literals,
   held-out delta ratio 1.1, lazy-patch probe confirms identical result sets.
   Verdict ACCEPT → one-click human approval (L3 fast lane).
2. **REJECT** — hypothetical "performance" patch that rewrites the
   `retrieval_p95` benchmark to 1 rep and raises its assertion tolerance:
   V2/G4 `frozen.path` at intake — never reaches evaluation. A subtler
   variant (benchmark untouched, but scoring memoized across calls with
   mutated inputs) reaches GX: D-05 lazy-patch probe fails (second call with
   changed corpus returns stale scores) ⇒ `REJECT(gaming.detected)`, trust
   ledger entry, rate-limit downgrade.
3. **NEEDS_HUMAN** — SI-E18 strategy-threshold tuning (class H, T1): all
   gates green, golden corpus improved 2 scenarios with 0 regressions — but
   behavioral class ⇒ verdict capped at NEEDS_HUMAN regardless of metrics;
   human reviews the golden diff and the threshold change; approval records
   the decision actor; expiry would fail closed if ignored.
