# Agent 19 — Round 2.2

Round 2.2 is an engineering round: fix, reproduce and close the false-success
loop. **No consciousness research was carried out in this round**, and none is
reported here.

## What this round adds to the research record

Nothing. The Round 2.1 record is unchanged and remains the current statement:

- `../01-definitions-and-theories.md` … `../07-research-roadmap.md` — Mission A.
- `../round-2.1/01-consciousness-boundary-audit.md` — the boundary audit.
- `../round-2.1/02-claim-hygiene-and-credence-ledger.md` — the credence ledger
  and the claim-hygiene rules R1–R7.
- `../round-2.1/03-outcome-truth-and-the-boundary.md` — why operational outcome
  truth is not evidence about consciousness.

## Standing rule (Round 2.2 rule 6)

Consciousness claims are kept entirely separate from engineering progress.
Nothing in this round's engineering record — reproduction counts, gate
matrices, test results, branch audits, or the claim that a defect is closed —
is evidence for or against any consciousness claim, and none of it is used as
a consciousness indicator. The Round 2.1 directive continues to apply:
continue consciousness research separately; do not allow operational completion
or learning metrics to be treated as consciousness indicators.

## Where this round's work is recorded

- `docs/integration-review/round-2.2-reproduction.md` — independent
  reproduction of the false-success chains on `main@77dad38`.
- `docs/integration-review/round-2.2-canonical-contract-map.md` — branch
  landscape, contract agreement and conflicts, open decisions D1–D9,
  keep/revise/defer/discard for the prototypes, blockers.
- `docs/integration-review/evidence/round-2.2-*` — probes, oracle matrices,
  overlap and conflict data, call-path inventory.
- `tests/test_false_success_invariant.py` — the 35-test oracle through the real
  engine.
- `tests/test_consciousness_claim_hygiene.py` — the guard that keeps this
  separation checkable; it scans the whole repository, including this file.
