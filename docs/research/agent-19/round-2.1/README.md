# Agent 19 — Round 2.1: Consciousness Boundary Audit, Claim Hygiene and Credence Ledger

**Date:** 2026-12-04 (UTC)
**Status:** Audit, wording rules, credence ledger and one regression guard. Not an ADR.
No production code was modified.
**Round:** 2.1 — "Canonical outcome truth and integration freeze".
**Branch:** `arena/10181e62-arion` (baseline `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`).

## Assignment

> "Agent 19: continue consciousness research separately. Do not allow operational
> completion or learning metrics to be treated as consciousness indicators."

## Freeze compliance

- No branch merged; no pull request opened or closed; no ADR number assigned; no new
  subsystem; no engine redesign; no other agent's test, evidence or report altered.
- No shared production code changed. This package adds documents under this directory,
  one new test file, and two corrections to the test file this agent added in the
  previous round.
- The boundary audit read other branches through `git ls-tree` and `git show` only.

## The answer

No candidate branch treats operational completion or learning metrics as consciousness
indicators. Thirteen refs — 2,131 prose files, plus a one-off pass over `tests/` and
`scripts/` — were scanned with a deterministic detector; there were no violations. The
boundary is stated explicitly on four branches and in the owner's issue #26. Nothing
produced in Round 2.1 changes the credence that Arion has phenomenal consciousness, in
either direction.

## Deliverables

| File | What it is |
|---|---|
| [01 — Consciousness-boundary audit](01-consciousness-boundary-audit.md) | Per-branch result with commits; where the boundary is already stated; the metric families that must never be read as indicators, with permitted and forbidden wording; terminology collisions; interface constraints for nine other workstreams; limits; unverified assumptions. |
| [02 — Claim hygiene and credence ledger](02-claim-hygiene-and-credence-ledger.md) | The wording rule, a claim-type table, five sentences that are easy to write by accident, a ten-item reviewer checklist, six worked examples from the literature, and the Round 2.1 credence ledger. |
| [03 — Outcome truth and the boundary](03-outcome-truth-and-the-boundary.md) | The three levels (coordination, epistemic, phenomenal); the boundary for the seven canonical states; why the two predicates are second-order computations; the acceptance criteria read against the boundary; the target sentence and its permitted paraphrase; a draft boundary paragraph for the canonical contract. |
| `evidence/scan_branch_claims.py` | Reads any ref through git and applies the detector; no checkout, no worktree. |
| `evidence/branch-claim-scan.json` | Scan of the thirteen refs as the guard sees them. |
| `evidence/branch-claim-scan-including-tests.json` | The same refs with `tests/` and `scripts/` included. |
| `evidence/guard-run.txt` | Output of the regression guard on this tree. |
| `../../tests/test_consciousness_claim_hygiene.py` | The regression guard: seven rules, 23 tests, deterministic and offline. |

## What changed since the 2026-12-03 package

1. **Research.** Twelve sources were verified against primary pages or PubMed records
   and added to [references.md](../references.md): post-decision wagering and its
   critique, higher-order theories and their critique, a metacognitive-computation
   model, a review of metacognition and confidence, the Confidence Database, two papers
   on what language models "know", a paper on self-reports and moral status, and a
   survey of what the public already believes about AI sentience. One citation was
   corrected (Fleming & Daw 2017 is a *Psychological Review* paper, not a *Neuron*
   paper).
2. **Boundary audit.** New: thirteen refs scanned, zero violations, and the first
   explicit list of metric families that must never be read as indicators.
3. **Guard.** New: the first mechanical enforcement of the boundary in this repository.
4. **False-success evidence.** The three branch heads moved after the consolidated
   review was written. The scenario and the invariant file were re-run on them, and two
   defects in the invariant file were found and fixed. See
   [`docs/integration-review/round-2.1-recheck.md`](../../../integration-review/round-2.1-recheck.md).

## How to run

```bash
# the regression guard on this tree (23 tests)
.venv/bin/python -m pytest tests/test_consciousness_claim_hygiene.py -q

# the boundary audit against any refs, without checking them out
.venv/bin/python docs/research/agent-19/round-2.1/evidence/scan_branch_claims.py \
  review/main review/arena/851b650e-arion review/arena/9ec54f5d-arion

# the same, including tests/ and scripts/
.venv/bin/python docs/research/agent-19/round-2.1/evidence/scan_branch_claims.py \
  review/main --include-excluded
```

The virtual environment is `.venv` (pytest 9.2.0); recreate it with
`python3 -m venv .venv && .venv/bin/python -m pip install "pytest>=8.0"`.

## Limits

- The guard catches explicit, quotable conflations in repository prose. It does not
  catch a table of metrics presented without a disclaimer, a pronoun subject, or a
  paraphrase that avoids its verbs. Its limits are listed in
  [01 §1.8](01-consciousness-boundary-audit.md) and are tested, not assumed.
- It runs only where someone runs it. No branch in this repository has continuous
  integration.
- The audit is pinned to the commits in [01 §1.3](01-consciousness-boundary-audit.md).
  Heads moved twice during the writing of this package.
- This package was written by an AI system of the same kind it discusses. Its
  statements about AI consciousness are not independent evidence.

## Related files outside this directory

| Path | What |
|---|---|
| [`../README.md`](../README.md) | The 2026-12-03 research package (documents 01–07). Unchanged in substance; five lines in documents 01, 03, 04 and 05 were annotated with the guard's opt-out marker or reworded so that a definition or a quoted example is not read as a claim. |
| [`../references.md`](../references.md) | Full citations; twelve added and verified, one corrected. |
| [`../../../integration-review/round-2.1-recheck.md`](../../../integration-review/round-2.1-recheck.md) | Re-check of the false-success chain on PR #29 `2b20fc7`, PR #30 `113b788` and `arena/37d122c8-arion` `79d2a67`. |
| [`../../../../tests/test_false_success_invariant.py`](../../../../tests/test_false_success_invariant.py) | The 20-test invariant file, with the two corrections. |

## Superseded in part by Round 3

[Round 3](../round-3/README.md) extends the guard from 7 rules and 23 tests to 16 rules
and 45 tests, and replaces the Round 2.1 wording tables with the stricter register in
§6 of that report. The boundary audit, the credence ledger and the three documents here
remain current; the rule list in `01` §1.8 and the claim-type table in `02` §2.2 are the
superseded parts.
