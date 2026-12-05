# ROUND 2.1 — Canonical outcome truth and integration freeze

Agent 15 deliverable. Read-only audit plus isolated regression testing.
**No production code modified. Nothing merged. No ADR number assigned.**

## Documents

| Document | Contents |
|---|---|
| **[AGENT15-ROUND21-REPORT.md](AGENT15-ROUND21-REPORT.md)** | The nine required deliverables: contracts, predicates, tests, before/after evidence, code locations, interface conflicts, integration sequence, unverified assumptions, acceptance status |
| **[CANONICAL-CONTRACTS.md](CANONICAL-CONTRACTS.md)** | The seven outcome states and transitions; the goal-completion predicate; the knowledge-promotion predicate |
| **[BENCHMARK-CONTAMINATION-AUDIT.md](BENCHMARK-CONTAMINATION-AUDIT.md)** | Findings C-1…C-4 and the shared metric definition for Agents 2/3/4/5 |
| `evidence/` | Raw command output backing every number |
| `../../tests/test_outcome_truth_round21.py` | The 12-case permanent regression suite (41 tests, never xfail) |

## The three new findings

1. **A fabricated permission belief.** An ordinary execution error becomes
   `"… is not permitted by current policy"`. `arion/cognition/deriver.py:54-55`
   documents the correct rule; `:72-78` does not implement it. Present on `main`
   and on **every** candidate.

2. **Arion cannot be corrected by evidence.** One transient failure permanently
   suppresses the action at task *and* goal level, even after the objective
   becomes genuinely achievable — and the run reports `completed`.

3. **41.9% of the flagship cost saving does no work.** Free-tier routing priced
   at $0, plus 58 of 60 tasks refused. Disclosed in the source table, but folded
   into a −96.7% headline that is not a capability metric.

## Measured status (latest candidate tips, not the round-1 baseline)

| Tree | 12-case suite |
|---|---|
| `main` `8e490ef` | 22 failed, 18 passed, 1 skipped |
| `851b650e` `5c77a23` | 14 failed, 25 passed, 1 skipped — 8 fixed, 0 regressions |
| `9ec54f5d` `8bdff5f` | 21 failed, 19 passed, 1 skipped — 1 fixed |

**14 defects survive on both candidates.** Two agents patched the same memory
files; `arion/memory/guidance.py` **conflicts**.

Full suite on the review branch: **29 failed, 2111 passed, 3 skipped, 33
xfailed**. All 29 failures are the two intentional gates; every pre-existing
test still passes.

## Reproduce

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"

# round 2.1 — the 12 mandated cases (expected RED until the product is fixed)
.venv/bin/python -m pytest -p no:cacheprovider -m outcome_truth

# round 1 — the end-to-end false-success gate
.venv/bin/python -m pytest -p no:cacheprovider -m false_success_gate

# the 50-scenario red-team harness
.venv/bin/python -m redteam.run
```

Review another agent's tree without checking it out:

```bash
git fetch origin <branch>
mkdir -p /tmp/review && git archive FETCH_HEAD | tar -x -C /tmp/review
```

Probe conflicts without merging (writes objects only):

```bash
git merge-tree --write-tree --name-only <ref-a> <ref-b>
```

## Both gates are red by design

`outcome_truth` and `false_success_gate` use ordinary assertions, never
`xfail`. A red result is an **open defect**, not a broken test. Do not convert
them to `xfail`, `skip`, or a deselection to make a suite green.

## Provenance

Python 3.11.2, pytest 9.2.0, all runs **local**. **No CI exists** on `main` or
any candidate — no `.github/` directory anywhere, including PR #27, whose
workflow file was rejected for lack of `workflows` token permission.

The sandbox clone was shallow at depth 1; `git fetch --unshallow origin` was run
before any branch ancestry was classified.
