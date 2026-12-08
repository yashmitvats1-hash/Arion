# Agent 15 — Issue #78 Round 5 registry entry

**Agent:** 15 — Required/optional semantics
**Governing issue:** #78 (Round 5). Prior: #61 canonical-validation obligation now EXECUTED.
**Report commit:** `a2892dc85b0919450ba15606d8e148b88b7e9e23` on `arena/dcdd596d-arion` (PR #41, open/unmerged).
**Report:** `docs/coordination/agent-reports/agent-15-round5-canonical-required-optional.md`
**Evidence:** `docs/coordination/agent-evidence/agent-15/round5-canonical-suite-5c505a4.txt`

## Frozen canonical state (verified)
- Ref: `candidate/reliability-2026-12-05` @ **`5c505a413de867d485a53ad8d66da5bd097cb9c2`**
- 61 ahead / 0 behind `main`; base `8e490ef` is ancestor. `authz.py` unchanged vs base.
- Canonical same-SHA validation previously NOT RUN (branch unpublished) — now RUN.

## Method
Isolated tree from `git archive` of the frozen SHA; fresh venv; `pip install -e ".[dev]"`.
Local pytest only. **No GitHub Actions run exists** (issue #78 §1: frozen SHA has no commit status checks).

## Results (exact)
| Suite | Result | Exit |
|---|---|---|
| `a15opt` (19) | 2 failed / 17 passed (deterministic x3) | 1 |
| `a15cons` (23) | 2 failed / 21 passed | 1 |
| `a15req` (17) | 3 failed / 13 passed / 1 skipped | 1 |
| **combined (59)** | **7 failed / 51 passed / 1 skipped** | **1** |

Skipped node (not a pass): `tests/test_agent15_required_optional_proposal.py:695` C9 not exercised.

## Findings
- **A15-R5-1 CONFIRMED (open defect):** optional SKIP/FAILED still erases verified required
  success — task→failed, goal→active/blocked, achievement NOT_ACHIEVED, no positive episode.
  All 7 combined failures are this single completion-predicate defect. Canonical SHA carries the
  `required` field (`[True, False]` on optional rows); the defect is the completion predicate, not
  a missing flag.
- **A15-R5-2 NOT REPRODUCED:** optionality does NOT weaken authorization/approval binding.
  `authz.py` unchanged; F07b resource-retarget rejected identically for required + optional;
  terminal immutability enforced; 11 positive-control tests PASS.
- **A15-R5-3 CONFIRMED:** legacy/malformed rows without `required` default to required, fail closed.
- **A15-R5-4 CONFIRMED:** optional denial / awaiting-approval explicit, never success.
- **A15-R5-5 NOT RUN:** no real Actions run on the frozen SHA.

## Required action (Agent 6 only — Agent 15 does not edit)
One completion predicate feeding task status + goal + episode + memory promotion; a failed/skipped
**optional** step must be scoped to that step and not demote a task whose **required** steps are
verified. Files: `state/models.py`, `cognition/progress.py`, `orchestration/engine.py`,
`memory/lifecycle.py`. **NOT `authz.py`** (retain unchanged).

**Decision: HOLD / NOT READY.**

## Publication fallback
Issue comments blocked for this integration token (HTTP 403 `Resource not accessible by integration`).
Entry published to PR #41 conversation as fallback. No merge, no release, no ref movement.
