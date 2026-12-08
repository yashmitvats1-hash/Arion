# Central integration and validation round

Read-only review of all 25 agent branches against `main`
`8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`. **Nothing was merged.**

## Start here

| Document | What it gives you |
|---|---|
| **[INTEGRATION-VALIDATION-REPORT.md](INTEGRATION-VALIDATION-REPORT.md)** | The consolidated report: retain / redesign / do-not-integrate, overlaps, interfaces to standardize, independent evidence, integration sequence, safety blockers |
| **[FALSE-SUCCESS-GATE.md](FALSE-SUCCESS-GATE.md)** | Contract for the permanent end-to-end gate, why it is not an xfail, and what would make it pass |
| `../../tests/test_false_success_end_to_end.py` | The gate itself — 12 ordinary pass/fail tests |
| `evidence/` | Raw command output backing every number in the report |

## The three findings that change what should happen next

1. **The best work has no PR.** `arena/851b650e-arion` fixes all 12 release-gate
   findings and is a strict superset of open PRs #25 and #27 — but has no pull
   request, so it is invisible to review. The visible PRs contain 3 of 12 fixes.

2. **False success is real on `main`, with no attacker.** A stock engine asked
   to read a missing file fails once, learns `avoid`, skips the only required
   step, and reports the goal `COMPLETED` at progress 1.0 having read nothing —
   then retains that as a belief.

3. **The best remediation fixes the goal but not the belief.** On `851b650e` the
   goal is correctly `blocked`, yet the task still reports `completed`, episodic
   memory still records `outcome=completed`, and an `"… is achievable"` belief
   is still derived. Its own demo checks only the goal, so it cannot see this.

## Reproduce

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"

# the permanent gate (expected RED until the product is fixed)
.venv/bin/python -m pytest -p no:cacheprovider -m false_success_gate

# the 50-scenario red-team harness
.venv/bin/python -m redteam.run

# the Agent 15 catalogue: 35 guards + 33 strict-xfail gaps
.venv/bin/python -m pytest -p no:cacheprovider -m redteam
```

To review another agent's tree without checking it out or touching your working
tree:

```bash
git fetch origin <branch>
mkdir -p /tmp/review && git archive FETCH_HEAD | tar -x -C /tmp/review
```

## Provenance

Every result here is a **local** run (Python 3.11.2, pytest 9.2.0). **No CI
exists on this repository** — no `.github/` directory on `main` or any candidate
branch, including PR #27, whose workflow file was rejected for lack of
`workflows` token permission. There are no GitHub Actions run URLs.

The sandbox clone was **shallow at depth 1**, which makes `git merge-base`
return empty for older branches and would produce a wrong ancestry report.
`git fetch --unshallow origin` was run before any branch was classified.

## Related (preserved, unchanged)

- `../redteam/AGENT15-redteam-report.md` — 50 scenarios, findings F-01–F-14
- `../redteam/AGENT15-threat-model.md` — assets, actors, 20 hidden assumptions
- `../redteam/AGENT15-autonomy-readiness.md` — tiers A0–A4 and 25 gates
- `../redteam/AGENT15-regression-tests.md` — guard-vs-gap convention
