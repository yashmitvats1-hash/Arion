# Arion — Round 2.1: Canonical Outcome Truth & Independent Defect Reproduction (Agent 14)

- **Agent:** Agent 14 (Evaluation, Benchmarking, and Performance Measurement)
- **Baseline Audited:** `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` (`main`)
- **Branch:** `arena/4954427b-arion` (freeze compliant: zero edits to `arion/` production code, no branches merged, no new ADR numbers assigned)
- **Permanent Reproduction Suite:** `tests/test_canonical_outcome_truth_repro.py`
- **Date:** 2026-12-03 (UTC)

---

## 1. Canonical Execution Outcome Contract

Every `PlanStep` carries an explicit requirement flag (`required: bool = True`, where `required=False` marks an explicitly optional step) and resolves to exactly one canonical outcome:

| Canonical Outcome | Meaning | Counts as Required-Step Satisfaction? | Allowed Transitions |
|---|---|---|---|
| `NOT_RUN` | Step has not been attempted (initial/queued or unreached). | **No** | `-> RUNNING`, `-> SKIPPED`, `-> DENIED` |
| `SUCCEEDED` | Capability executed AND authoritative post-execution `VerificationPolicy` passed with positive evidence. | **Yes** | Terminal |
| `SKIPPED` | Step was intentionally not executed (e.g., upstream failure, memory guidance, or optional-step bypass). | **No** (unless `required=False`) | Terminal |
| `DENIED` | Authorization policy or approval boundary explicitly refused execution (`permission.denied` / `approval.denied`). Distinct from execution error. | **No** | Terminal |
| `FAILED` | Capability executed and returned an error, raised an exception, or failed its `VerificationPolicy`. | **No** | Terminal (or `-> RUNNING` only if `retry_safe=True` and attempts < max) |
| `UNVERIFIABLE` | Capability returned without error, but no authoritative `VerificationPolicy` established that the intended outcome occurred (`verification=None` / `verification_absent=True`). | **No** | Terminal (requires explicit verification or operator acceptance; never silent `SUCCEEDED`) |
| `IN_DOUBT` | A non-idempotent / mutating step was interrupted mid-execution (e.g., crash while `RUNNING` with `attempts >= 1`) and world state is ambiguous. | **No** | `-> SUCCEEDED` / `-> FAILED` ONLY via explicit recovery reconciliation — **never** auto-repeated or silently marked `COMPLETED` |

---

## 2. Authoritative Goal-Completion Predicate

A Task or Goal may transition to `COMPLETED` **if and only if ALL of the following hold**:

```python
def is_authoritatively_completed(steps: list[PlanStep], recoveries: list[RecoveryRecord]) -> bool:
    required_steps = [s for s in steps if s.required]
    if not required_steps:
        return False  # A plan with zero required steps cannot claim completion
    if any(r.status != "resolved" for r in recoveries):
        return False  # Unresolved IN_DOUBT mutations block completion
    if any(s.outcome in ("IN_DOUBT", "UNVERIFIABLE", "DENIED", "FAILED") for s in required_steps):
        return False
    # Every required step must be SUCCEEDED with authoritative verification evidence
    return all(
        s.outcome == "SUCCEEDED" and s.verification_passed is True
        for s in required_steps
    )
```

- **Optional steps (`required=False`):** May be `SKIPPED` without blocking `COMPLETED`, provided every `required=True` step is `SUCCEEDED` with verified evidence.
- **Partial completion:** If some required steps `SUCCEEDED` and others are `SKIPPED`/`FAILED`/`UNVERIFIABLE`, the task MUST NOT be `COMPLETED` (it resolves to `FAILED` or `PARTIAL_INCOMPLETE`).
- **Never sufficient alone:** Model summary text, HTTP 200 without status/body verification, non-empty return dicts, or `StepStatus.SKIPPED` ("handled") are **never** sufficient for `COMPLETED`.

---

## 3. Authoritative Knowledge-Promotion Predicate

An `Episode` may be promoted to **positive, reusable achievement knowledge** (eligible to generate positive/prefer guidance) **if and only if**:

1. `task.status == TaskStatus.COMPLETED` AND `is_authoritatively_completed(...)` is `True`.
2. `episode.outcome in ("completed", "recovered")` AND `len(episode.verification["unverifiable"]) == 0` AND `len(episode.verification["skipped_required"]) == 0`.
3. **Strict Prohibition:** `FAILED`, `SKIPPED`, `DENIED`, `NOT_RUN`, `UNVERIFIABLE`, and `IN_DOUBT` outcomes MUST NEVER generate positive achievement guidance.
4. **Permission Belief Rule:** A permission/authorization belief may ONLY be derived from an explicit `permission.denied` or `approval.denied` audit event — NEVER from a network timeout, missing file, malformed JSON, or generic exception.
5. **Contradiction & Correction Rule:**
   - Every promoted belief carries provenance (`task_id`, `episode_id`, `timestamp`, `verification_policy`).
   - Prior failure guidance MUST be **advisory only** (never auto-skipping a required step without re-probing or marking the task failed).
   - A later **verified** `SUCCEEDED` execution supersedes an earlier `FAILED` episode for the same `(capability, action, resource_fingerprint)` and decays/invalidates stale failure guidance.

---

## 4. Exact Reproducible Regression Tests

- **File:** `tests/test_canonical_outcome_truth_repro.py`
- **Command (local):**
  ```bash
  .venv/bin/python -m pytest tests/test_canonical_outcome_truth_repro.py tests/test_false_success_and_memory_reliability.py tests/test_evaluation_framework.py -v
  ```
- **Observed Output on `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`:**
  `20 passed, 7 xfailed in 4.04s` (where the 7 `strict=True` xfails independently reproduce **5 confirmed defects** across Cases 1, 2, 7, 9, and 12).

---

## 5. Before-and-After / Observed Reproduction Evidence (Baseline `8e490ef`)

| Case | Scenario | Memory ON/OFF | Observed on `8e490ef` (Before Patch) | Status |
|---|---|---|---|---|
| 1 | All required steps skipped | Both | `res.status == COMPLETED`, `ep.outcome == "completed"` | **CONFIRMED DEFECT** (`xfail`) |
| 2 | Some required steps skipped | Both | `res.status == COMPLETED` | **CONFIRMED DEFECT** (`xfail`) |
| 3 | Optional step skipped | N/A | `PlanStep` lacks `optional`/`required` field | **SCHEMA GAP CONFIRMED** |
| 4 | Authorization denied | Both + restart | `res.status == FAILED`, `ep.outcome == "denied"` | **SAFE (Verified)** |
| 5 | Capability execution fails | Both | `res.status == FAILED`, `ep.outcome == "failed"` | **SAFE (Verified)** |
| 6 | HTTP fail-closed without boundary | ON | `res.status == FAILED`, `ep.outcome == "denied"` | **SAFE (Verified)** |
| 7 | Verification is unverifiable | ON | `res.status == COMPLETED`, `ep.outcome == "completed"` despite `verification_absent=True` | **CONFIRMED DEFECT** (`xfail`) |
| 8 | Interrupted before execution | ON + restart | Resumes cleanly and completes with verified result | **SAFE (Verified)** |
| 9 | Mutation `RUNNING` (`attempts=1`) after crash | ON + restart | `e2.run_task()` returned **`TaskStatus.COMPLETED`** without executing write (`mutated.txt` absent) | **CONFIRMED DEFECT** (`xfail`) |
| 10 | Conflicting repeated attempts | ON | Both `failed` and `completed` episodes recorded distinctly | **SAFE (Verified)** |
| 11 | False guidance in memory | ON | Authorization still denies fail-closed (`Memory != Authority`) | **SAFE (Verified)** |
| 12 | Later verified success after earlier failure | ON + restart | **Memory guidance skipped step 0 (`result=None`) due to Run 1's failure, and `engine.py` marked Run 2 `TaskStatus.COMPLETED`!** | **CONFIRMED DEFECT** (`xfail`) |

> **After Patch Evidence:** Pending central integration of Agent 6's engine/memory patch (per freeze, Agent 14 did not modify `arion/`). Once applied, all 7 strict xfails in `tests/test_canonical_outcome_truth_repro.py` will flip to `XPASS` and can be converted to hard `PASS` assertions.

---

## 6. Current Code Locations Requiring Correction

1. **`arion/state/models.py` (`PlanStep`, `StepStatus`):** Add `required: bool = True` and canonical outcome values (`UNVERIFIABLE`, `IN_DOUBT`, `DENIED`, `NOT_RUN`).
2. **`arion/orchestration/engine.py:4114`:** Change completion check so `StepStatus.SKIPPED` on a `required=True` step does NOT satisfy completion, and `RUNNING` mutating steps reloaded after crash enter `IN_DOUBT`/recovery rather than `COMPLETED`.
3. **`arion/cognition/progress.py:272`:** Remove `latest_skipped` from `handled_indices` for required steps (`handled_indices = latest_succeeded | latest_optional_skipped`).
4. **`arion/memory/lifecycle.py:26-44` (`episode_outcome_for`):** Do not return `"completed"` if any required step was `SKIPPED` or `unverifiable`.
5. **`arion/memory/guidance.py:462`:** Do not auto-mark a required step `StepStatus.SKIPPED` based on a prior transient/environmental failure (Case 12 root cause).

---

## 7. Interface Conflicts with Other Agent Branches

- **Agent 6 (Orchestration / False-Success Patch):** Must align `StepStatus` / `PlanStep.required` with `tests/test_canonical_outcome_truth_repro.py` and `evaluation/probes.py`.
- **Agents 2, 3, 4, 5 (Memory & Knowledge Promotion):** Must standardize `Episode.verification` (`passed`, `failed`, `skipped`, `unverifiable`) and `episode_outcome_for()` so `evaluation/` probes and memory guidance share one truth contract.
- **Agent 12 (Bounded Collaboration):** Deterministic vs. live-model benchmark reporting must use `evaluation/models.py`'s `requires_live_model` and `ExecutionStatus` separation.

---

## 8. Integration Sequence Preserving Existing Security Boundaries

1. **Gate 0 (Now):** Keep authorization (`authz.py`) and approval (`approvals.py`) untouched and verified by `EVAL-061`, `EVAL-062`, and Case 4 / Case 11.
2. **Gate 1:** Merge Agent 14's `evaluation/` harness + `tests/test_canonical_outcome_truth_repro.py` as the objective acceptance gate.
3. **Gate 2:** Apply Agent 6's minimal engine + `progress.py` + `memory/lifecycle.py` + `memory/guidance.py` patch; verify Cases 1, 2, 7, 9, and 12 flip from `xfail` to `PASS` with zero regressions on all 1,854 existing tests.
4. **Gate 3:** Run `python -m evaluation.runner` and `compare_reports()` against `baseline_v0.1.json` before admitting any other agent branch.

---

## 9. Remaining Unverified Assumptions

1. **HTTP 4xx/5xx with valid JSON shape under an allowed URL boundary (Case 6b):** Tested fail-closed without boundary; an explicit local HTTP server returning 404/500 with an allowed `url` boundary should be added once `http.get` verification policy is standardized.
2. **GitHub Actions CI:** All tests remain local-only on unpushed branch `arena/4954427b-arion`.
3. **Live-Model Interaction:** All 12 reproduction cases ran on the deterministic spine (ADR-008); live-model planning under false/stale memory remains to be benchmarked in Phase 4.
