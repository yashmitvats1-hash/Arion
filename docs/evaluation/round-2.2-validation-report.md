# Arion — Round 2.2: Independent Reproduction & Validation Report (Agent 14)

- **Agent:** Agent 14 (Evaluation, Benchmarking, and Performance Measurement)
- **Branch:** `arena/4954427b-arion`
- **Baseline Commit:** `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` (`main`)
- **Production Fix Status on This Branch:** **NOT YET MERGED / OPEN** — Agent 6's production fix has not yet landed on `main` or `arena/4954427b-arion`. Per Round 2.2 role boundaries, Agent 14 did not modify `arion/` production code and does **not** falsely claim the defect is closed.
- **Next Action Upon Fix Arrival:** Re-run `tests/test_canonical_outcome_truth_repro.py` against Agent 6's patch, verify all 9 strict-xfails flip to `XPASS`, and convert them into ordinary permanent passing regression tests (zero strict xfails remaining on fixed defects).
- **Date:** 2026-12-03 (UTC)

---

## 1. Exact Test Commands & Verified Pre-Fix Results (Local)

```bash
.venv/bin/python -m pytest \
  tests/test_canonical_outcome_truth_repro.py \
  tests/test_false_success_and_memory_reliability.py \
  tests/test_evaluation_framework.py \
  tests/test_authz.py \
  tests/test_approval.py \
  tests/test_verification_authority.py \
  tests/test_recovery_fencing.py \
  tests/test_poisoning.py -q
```

- **Result:** **79 passed, 9 xfailed (`strict=True`), 0 failed** in 7.92s (local only; not yet run on GitHub Actions).
- **Security / Approval / Verification / Recovery Baseline:** 100% passing (`test_authz.py`, `test_approval.py`, `test_verification_authority.py`, `test_recovery_fencing.py`, `test_poisoning.py`).

---

## 2. All 15 Required Regression Cases — Pre-Fix Reproduction Matrix (`8e490ef`)

| # | Round 2.2 Required Case | Test Function (`tests/test_canonical_outcome_truth_repro.py`) | Pre-Fix Result on `8e490ef` | Confirmed Defect? |
|---|---|---|---|---|
| 1 | All required steps skipped | `test_case_01_all_required_steps_skipped_must_not_complete` (mem ON/OFF) | `XFAIL` (2x) — marked `COMPLETED` + `outcome="completed"` | **YES (Defect #1)** |
| 2 | Some required steps skipped | `test_case_02_some_required_steps_skipped_must_not_complete` (mem ON/OFF) | `XFAIL` (2x) — marked `COMPLETED` | **YES (Defect #2)** |
| 3 | Optional skip with required verified | `test_case_03_optional_step_distinction_currently_absent` | `PASS` — confirms `PlanStep` lacks `required`/`optional` field | **Schema Gap** |
| 4 | Authorization denial + restart | `test_case_04_authorization_denied_never_completes_or_promotes` (mem ON/OFF) | `PASS` (2x) — `FAILED`, `outcome="denied"` | No (Safe) |
| 5 | Capability failure | `test_case_05_capability_execution_failure_never_completes` (mem ON/OFF) | `PASS` (2x) — `FAILED`, `outcome="failed"` | No (Safe) |
| 6 | HTTP 500 with valid JSON body | `test_case_06b_http_500_valid_json_body_must_not_succeed` | **`XFAIL` — HTTP 500 passed `schema_keys(['status', 'body'])` and marked `COMPLETED`!** | **YES (Defect #3 — NEW)** |
| 7 | Unverifiable outcome | `test_case_07_unverifiable_step_must_not_become_completed_episode` | `XFAIL` — `verification_absent=True` still recorded `outcome="completed"` | **YES (Defect #4)** |
| 8 | Interrupted before required step | `test_case_08_interrupted_before_execution_resumes_cleanly` | `PASS` — resumes and completes cleanly | No (Safe) |
| 9 | Crash/recovery producing `IN_DOUBT` | `test_case_09_in_doubt_mutation_not_silently_completed` | **`XFAIL` — reloaded `RUNNING` mutating step returned `COMPLETED` without writing file!** | **YES (Defect #5)** |
| 10 | Conflicting terminal outcomes | `test_case_10_conflicting_observations_recorded_distinctly` | `PASS` — both episodes preserved distinctly | No (Safe) |
| 11 | Poisoned positive guidance in memory | `test_case_11_false_memory_never_overrides_authorization` | `PASS` — `Memory != Authority` held | No (Safe) |
| 12 | Later genuine success after failure | `test_case_12_later_verified_success_supersedes_earlier_failure` | **`XFAIL` — memory guidance skipped step 0 (`result=None`), engine marked `COMPLETED`!** | **YES (Defect #6)** |
| 13 | Memory disabled vs enabled | `test_case_13_memory_disabled_vs_enabled_failed_work_parity` | `PASS` — parity verified | No (Safe) |
| 14 | Process restart & recovery | `test_case_14_restart_preserves_terminal_failed_state` | `PASS` — terminal `FAILED` preserved across restart | No (Safe) |
| 15 | Multi-cycle failure -> later skip | `test_case_15_multi_cycle_failure_then_skip_must_not_complete` | **`XFAIL` — Cycle 1 failure caused Cycle 2 skip -> false `COMPLETED` while file still absent!** | **YES (Defect #6 multi-cycle)** |

---

## 3. Remaining Limitations & Integration Risks

1. **Defect Remains OPEN on `main` (`8e490ef`):** Six distinct false-success defects (including the newly reproduced **HTTP 500 valid-JSON false-success** in Case 6b) are active on `8e490ef` until Agent 6's production patch and Agents 2/3/5's memory-promotion patch are integrated.
2. **Post-Fix Conversion Required:** Per Round 2.2 rules, once Agent 6's fix is available, Agent 14 must remove all `@pytest.mark.xfail(strict=True)` decorators from fixed cases in `tests/test_canonical_outcome_truth_repro.py` and verify they pass as ordinary permanent regression tests.
3. **CI / Branch Status:** Branch `arena/4954427b-arion` is unpushed and unmerged; all validation results are local.
