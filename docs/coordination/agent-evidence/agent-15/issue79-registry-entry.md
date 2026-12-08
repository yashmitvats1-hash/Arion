# Agent 15 — Issue #79 Round 6 / P1 registry entry

**Agent:** 15 — Required/optional semantics
**Governing issue:** #79 (December 7 work orders). Lane: P1 — outcome & operator-state contract.
**Report commit:** `a9f84cf8269bad58ee51aa12f8b031cd280479c9` on `arena/dcdd596d-arion` (PR #41, open/unmerged).
**Report:** `docs/coordination/agent-reports/agent-15-round6-outcome-contract.md`
**Evidence:** `docs/coordination/agent-evidence/agent-15/round6-outcome-contract-5c505a4.txt`
**Test:** `tests/test_agent15_outcome_contract_round6.py`

## Frozen baseline (verified)
- `candidate/reliability-2026-12-05` @ **`5c505a413de867d485a53ad8d66da5bd097cb9c2`**
- tree `5410763bd0b46dab426bc28cceed0862cefd1d25` (matches issue #79 §0)
- **No remediation descendant branch published yet** -> descendant revalidation NOT RUN.

## Acceptance contract frozen (Agent 15 P1)
- C1 declaration normalization (canonical bool, malformed fails closed): PASS
- C2 optional failure/skip must not erase verified required success: **FAIL (defect)**
- C3 positive control verified required success completes: PASS
- C4 restart stability: PASS
- C5 persisted-load stability: PASS

## Defect localization
Engine task-finalization (`arion/orchestration/engine.py`): optional fail/skip
finalizes task=failed despite all required steps verified-succeeded; goal-verdict
evaluator (`cognition/progress.py`) already handles optional correctly. Fix = Agent 6
only, in engine task-finalization completion predicate. NOT authz.py.

## Results (exact, local pytest; NO Actions run exists)
- `test_agent15_outcome_contract_round6.py` (8 tests): **2 failed / 6 passed**, exit 1 (deterministic x3)
- combined `a15opt` (round4 + round6 = 27): **4 failed / 23 passed**, exit 1
- All failures = single optional-skip/failure-erasure defect family.

## Findings
- A15-R6-1 CONFIRMED: optional SKIP/FAILED erases verified required success (task-finalization layer).
- A15-R6-2 CONFIRMED: declaration normalization correct.
- A15-R6-3 CONFIRMED: positive controls + restart/persisted stability hold.
- A15-R6-4 NOT RUN: descendant-SHA revalidation (no descendant published).
- A15-R6-5 NOT RUN: real Actions run.

**Decision: HOLD / NOT READY.** No merge, no release, no ref movement.

## Publication fallback
Issue #79 comment blocked for this integration token (HTTP 403 `Resource not accessible
by integration`). Entry published to PR #41 conversation as fallback.
