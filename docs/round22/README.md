# ROUND 2.2 — Agent 15 red team of the fixed system

Multi-cycle skip / deny / fail / unverifiable chains, recovery, and poisoned
memory, run against Agent 6's production fix.

**No production code modified. Nothing merged. No ADR number assigned.**

## Start here

**[AGENT15-ROUND22-REDTEAM.md](AGENT15-ROUND22-REDTEAM.md)** — verdict,
before/after evidence, the remaining counterexamples, exact code locations, and
measured acceptance status.

Suite: `tests/test_false_success_chains_round22.py` · marker `r22chain` ·
23 ordinary tests, never xfail.

```bash
.venv/bin/python -m pytest -p no:cacheprovider -m r22chain
```

## Verdict

**The defect is not closed.** The fix is real and safe — 6 of 17 chain failures
closed, **zero regressions**, 2,626 product tests and 118 focused security tests
green. **11 failures remain, in 5 counterexample classes.**

| Tree | Chain suite |
|---|---|
| `main` `8e490ef` (unfixed) | 17 failed, 6 passed |
| `851b650e` `113b788` (fixed) | 11 failed, 12 passed |

## The remaining counterexamples

| ID | Class | Severity |
|---|---|---|
| CE-1 | **Plan-version laundering** — a replan drops the unachieved required step; goal COMPLETED at 1.0 with an "is achievable" belief | critical |
| CE-2 | **Wrong-resource write** — goal `write w.txt` completes by writing `z.txt`; a real side effect on the wrong target | critical |
| CE-3 | **Shape-only verification** — `{"error": …}` passes `non_empty` and completes | critical |
| CE-4 | **Poisoned positives not quarantined** — the goal is blocked but the fabricated `completed` episode and belief remain usable | high |
| CE-5 | **Restart restores the laundered success** | critical |
| CE-6 | **Diagnostic:** the chain still completes with memory detached — the defect is in completion, not learning | critical |

CE-6 is the sequencing result: **a memory-only fix cannot close this defect.**

## Provenance correction

`main` moved to `77dad38` during the round, but that is **PR #21 — the audit
only**. `git diff 8e490ef..origin/main -- arion/` is empty. **No production fix
is on `main`.** The fixed system is the unmerged candidate `851b650e` @
`113b788`, which still has no pull request.

The mandated seven-state vocabulary and the required/optional marker are still
**not implemented**: `StepStatus` has five values and `PlanStep` has no
`requirement` field.

## For Agent 14

Seven Agent-15 strict-xfail markers now XPASS on the fixed system and must be
promoted to ordinary tests when the fix lands — see
`evidence/xfail-markers-to-flip.txt`. They remain correct xfails on `main`,
so they are not flipped on this branch.

## Provenance

Python 3.11.2, pytest 9.2.0, all runs **local**. No CI exists on `main` or any
candidate. Candidates were exported with `git archive` into `/tmp` with their
own venvs; no branch was checked out and no working tree was contaminated.
