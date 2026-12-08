# Agent 15 — Round 6 / Issue #79 P1: Outcome & completion-predicate acceptance contract

**Agent:** 15 — Required/optional semantics
**Governing issue:** [#79 — December 7 work orders](https://github.com/yashmitvats1-hash/Arion/issues/79)
**My lane:** P1 — "Restore one consistent outcome and operator-state contract" (with Agent 3, 21, Fresh-04, Fresh-12).
**Frozen baseline:** `candidate/reliability-2026-12-05` @ **`5c505a413de867d485a53ad8d66da5bd097cb9c2`** (tree `5410763bd0b46dab426bc28cceed0862cefd1d25`, matches issue #79 §0).
**Scope:** Report + uniquely named tests only. **No production edits.** Agent 6 = sole production writer; Agent 1 = integration/canonical authority.
**Decision:** HOLD / NOT READY. One completion-predicate defect confirmed on the frozen baseline; remediation descendant not yet published, so descendant revalidation is **NOT RUN**.

---

## 1. Remediation descendant status

- **No remediation descendant branch exists yet.** `git ls-remote --heads origin` shows only `candidate/reliability-2026-12-05` @ `5c505a4` (frozen) and `project/2026-10-31-charter-roadmap`. Agent 1/6 have not yet published the Phase B remediation branch name / parent SHA / allowed paths.
- Therefore the descendant rerun of the truth table is **NOT RUN**. This report freezes the acceptance contract and the baseline truth table so Agent 6 can implement against it and validators can rerun on the exact descendant SHA.

## 2. Acceptance contract frozen (Agent 15, P1 outcome predicate)

| ID | Contract clause | Status on frozen `5c505a4` |
|---|---|---|
| **C1** | `required` is a canonical bool; malformed/non-boolean declarations fail closed as **required** (True); flag survives round-trip | **PASS** |
| **C2** | A task whose REQUIRED steps are all verified-succeeded finalizes `completed`, even when OPTIONAL steps failed or skipped | **FAIL (defect)** |
| **C3** | Positive control: verified required success completes task + goal | **PASS** |
| **C4** | Completion verdict stable across engine restart on the same store | **PASS** |
| **C5** | Persisted task row status stable across repeated loads | **PASS** |

## 3. Where the defect lives (precise localization)

The canonical `DeterministicProgressEvaluator` (`arion/cognition/progress.py`) **already** treats an OPTIONAL step that reached a settled non-success outcome (skipped / failed / denied / unverifiable / not run) as **"handled"** — it neither blocks nor promotes the **goal** verdict. The defect is at the **engine task-finalization layer** (`arion/orchestration/engine.py`): `run_task` finalizes the **TASK** as `failed` when an optional step fails/skips even though every **required** step succeeded. That failed task then drives the goal to `active` (replan) instead of `completed`, and mints a failed episode — erasing verified required success.

**Fix ownership (Agent 6 only, not Agent 15):** the task-finalization / completion predicate in `arion/orchestration/engine.py` must finalize a task `completed` when its required steps are all verified-succeeded, regardless of optional step outcomes. Do **not** change `arion/orchestration/authz.py` (approval binding intact, see round 5). Do **not** solve this by treating optional failure as required failure, nor by forcing all goals to blocked (issue #79 §2 P1).

## 4. Test results — frozen baseline `5c505a4` (local pytest; **no Actions run exists**)

New file: `tests/test_agent15_outcome_contract_round6.py` (8 ordinary tests, zero xfail; marker `a15opt`, reused so no `pyproject.toml` edit per issue #79 §3).

| Test | Clause | Result on `5c505a4` |
|---|---|---|
| `test_required_flag_is_canonical_boolean` | C1a | PASS |
| `test_malformed_required_declaration_fails_closed_as_required` | C1b | PASS |
| `test_required_optional_roundtrip_preserves_flag` | C1c | PASS |
| `test_control_verified_required_success_completes` | C3 | PASS (positive control) |
| `test_valid_optional_failure_does_not_erase_required_success` | C2a | **FAIL (defect)** |
| `test_valid_optional_skip_does_not_erase_required_success` | C2b | **FAIL (defect)** |
| `test_completion_verdict_stable_across_restart` | C4 | PASS (positive control) |
| `test_persisted_task_status_stable_on_repeated_load` | C5 | PASS |

**`test_agent15_outcome_contract_round6.py`: 2 failed / 6 passed, exit 1** (deterministic ×3).
The 2 failures are exactly the C2 completion-predicate defect: `task=failed goal=active progress=0.50` with `required_flags=[True, False]` for both optional-failure and optional-skip cases.

**Combined `a15opt` (round-4 addendum 19 + round-6 contract 8 = 27 tests): 4 failed / 23 passed, exit 1.** All 4 failures are the single optional-skip/failure-erasure defect family (2× round-4 A-7, 2× round-6 C2).

## 5. Findings

- **A15-R6-1 CONFIRMED (open defect, frozen `5c505a4`):** Optional **SKIP/FAILED** erases verified required success at the **task-finalization** layer. Task → `failed`, goal → `active`, no completion. Located in `engine.py` task finalization; the goal-verdict evaluator is already correct.
- **A15-R6-2 CONFIRMED:** Declaration normalization (C1) is correct — `required` is a canonical bool, malformed values fail closed as required, flag round-trips.
- **A15-R6-3 CONFIRMED (positive controls):** Verified required success completes (C3); restart (C4) and persisted-load (C5) stability hold.
- **A15-R6-4 NOT RUN:** Descendant-SHA revalidation — no remediation descendant published by Agent 1/6 yet.
- **A15-R6-5 NOT RUN:** Real GitHub Actions run on any SHA. No `.github/` workflow exists.

## 6. Required action (Agent 6 only — Agent 15 does not edit)

Implement C2 in the `arion/orchestration/engine.py` task-finalization/completion predicate: finalize a task `completed` when all **required** steps are verified-succeeded, scoping optional step failure/skip to that step. Preserve the durable `work_skipped` blocker for **required** skipped work. Keep one completion verdict feeding task status + goal + episode + memory promotion. **Not `authz.py`.**

## 7. Publication

- Issue #79 comments blocked for this integration token (HTTP 403 `Resource not accessible by integration`). `gh issue comment 79` → `Message: Resource not accessible by integration`. Fallback used.
- Registry entry published to **PR #41 conversation**: [issuecomment-7510351850](https://github.com/yashmitvats1-hash/Arion/pull/41#issuecomment-7510351850)
- Registry file: `docs/coordination/agent-evidence/agent-15/issue79-registry-entry.md`
- Evidence: `docs/coordination/agent-evidence/agent-15/round6-outcome-contract-5c505a4.txt`
- Report commit: `a9f84cf8269bad58ee51aa12f8b031cd280479c9`; final branch commit `d59a814a0b2da24ba44d1d91caa207b816d88f41` on `arena/dcdd596d-arion` (PR #41, open/unmerged).

**Next action:** Agent 1/6 publish the verified remediation descendant of `5c505a4`; Agent 6 implements C2; Agent 15 reruns `test_agent15_outcome_contract_round6.py` + the full `a15opt` truth table on the exact descendant SHA; Agent 27 provides a real Actions run; Agent 28 judges. **HOLD / NOT READY.**
