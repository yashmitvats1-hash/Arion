# Agent 11 — Issue #45 Resource Governor Compatibility Note & Registry Package

## 1. Identity, Scope & Compliance Summary

| Field | Value |
| --- | --- |
| **Agent** | **Agent 11 — Resource Governor: Budgeting, Estimation, Model Routing, Graceful Degradation** |
| **Directive** | Issue #45 (*"Keep `resource/**` isolated and out of this reliability change. Publish a compatibility note only; no rebasing/merging and no memory changes."*) + Issue #32 central registry |
| **Session Branch** | `arena/9ec54f5d-arion` (PR #29, branched from `main` @ `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`) |
| **Tested Source / Prior Report SHA** | `fd3af58206869c1648d871aaacb11a41eef462af` (Round-30 report commit; `arion/resource` code+tests hardened at parent `6c66ccb3e9b1ae065aa23e6dc2c149441f304c50`; `arion/resource` subtree SHA `c677dea132e3f0180a9fe16822999f6c346c16ca`) |
| **Prior Round-30 Report** | `docs/coordination/agent-reports/agent-11-resource-governor-isolation.md` (committed at `fd3af58`, **COMPLETE**, preserved untouched) |
| **Evidence Bundle** | `docs/coordination/agent-evidence/agent-11/verify_resource_compatibility.py`, `docs/coordination/agent-evidence/agent-11/compatibility-probe-2026-12-05.txt`, `docs/coordination/agent-evidence/agent-11/registry-entry-issue32.md` |
| **Production / Memory / Gate Edits in This Round** | **0** (`arion/**`, `arion/memory/**`, `tests/**`, `scripts/**`, `docs/adr/**`, `docs/agent_reports/**`, and shared gates are completely untouched; **0** rebases, **0** merges, **0** force-pushes) |
| **Execution Environment** | Local Linux sandbox (`CPython 3.11.2`, `pytest 9.2.0`). **LOCAL EXECUTION ONLY — NOT CI.** Zero GitHub Actions workflow runs exist on `main` or any open PR (`statusCheckRollup: []`). |

### Live Repository Baseline Inspected (`2026-12-05T07:05Z`)

| Ref / PR | Inspected Commit SHA | `arion/` Subtree SHA | Relevance to Agent 11 Compatibility |
| --- | --- | --- | --- |
| `origin/main` | `77dad38ed05e4992a471f86c205a626e96ab81a0` | `86d8375181a48b37d31b2167cd1058ca0ef905b8` | Current `main` tip (47 commits ahead of `8e490ef`). |
| PR #30 (`arena/851b650e-arion`, Agent 1) | `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b` | `906776843295cac07afa3b498dbe8af851086911` | Designated base for canonical candidate (rebase onto `77dad38`); Appendix C (`D-5`) allocates **`ADR-065`** to Agent 11; Appendix D/E defer `arion/resource/**`. Production tree is identical to `3309d2c`. |
| Agent 3 (`arena/b359d664-arion`) | `4cda5d009cc8cdde3cf76f5987d344522e67847b` | `09127767ec5407e719bdc963aebd451be1a003ea` | Round-4 normative `StepOutcome` / `Achievement` / `PlanStep.required` / memory-promotion contract (`V-AUTH`, `S-OUT`, `R-REQ`, `DENY`, `DISPATCH/IN-DOUBT`, `TASK`, `GOAL`, `MEM`). |
| PR #31 (`arena/37d122c8-arion`, Agent 6) | `4346f1fa5223dbbed5c26e135fb01a17b38148c4` | `3806060e4905583d486795f3baddd07c6051a28f` | Source for selective crash-recovery / denial-provenance (`R3-G03`) / refused-work termination (`R3-G04`) hunks (`38c8e53`); never merged wholesale. |
| PR #39 (`arena/f7f9c14c-arion`, Agent 26) | `49b86a93734a98fdc3216a439dbbdace9806b056` | `8e490ef` base | Independent conflict & ADR audit confirming `0` file overlaps when `arion/resource/**` is isolated from PR #29's Round-1 memory/doc edits. |
| PR #38 (`arena/d5a28be7-arion`, Agent 27) | `7fb619f26d16` | `86d8375` (`main`) | Isolated Linux/Python 3.11 CI lane (`docs/ci/ci.yml`, `scripts/ci_*.py`). |
| PR #33 (`coordination/30-agent-work-orders-2026-12-05`) | `a4e3fa4b8a6de86d5f56903e54281d2ca54950eb` | `86d8375` (`main`) | Central coordination branch for review/evidence PRs. |

---

## 2. Initial Round-30 Submission Status (for Issue #32 Registry Completeness)

- **Status:** **COMPLETE** (code/tests committed at `6c66ccb3e9b1ae065aa23e6dc2c149441f304c50`, full 11-section report committed at `fd3af58206869c1648d871aaacb11a41eef462af`, posted on PR #29 at `issuecomment-7430724645`).
- **Subsystem isolation verified:** Zero production modules outside `arion/resource/` (`arion/orchestration/`, `arion/memory/`, `arion/cognition/`, `arion/state/`, `arion/capabilities/`) import `arion.resource`. Live runtime coupling = **0**.
- **Defects closed inside `arion/resource/**` at `6c66ccb` (`RG-F01`..`RG-F08`):**
  1. `RG-F01` (`governor.py`): Materialized single-pass `steps` iterables once before `assess_difficulty()` + `estimate_plan()` (closed silent 0-step cost under-estimation / local-cap bypass).
  2. `RG-F02` (`degradation.py`): Fail-closed validation rejecting `NaN`/`Inf`/negative/`bool` in `PressureSample` and `DegradationConfig` (closed `PAUSED -> FULL` silent demotion on `NaN` pressure) + multi-dimension exhaustion escalation to `PAUSED` when `system_thresholds=False`.
  3. `RG-F03` (`limits.py`): Bounded `RetryGovernor` state maps (`max_entries=4096`), accepted `RetryDecision.attempts_used` in `enforce_limit()`, and rejected `NaN`/`Inf`/`bool` clocks.
  4. `RG-F04` (`governor.py`): Redacted raw `goal[:80]` prompt text from `status()["decisions"]` (`goal_sha256` + `goal_chars` only).
  5. `RG-F05`–`RG-F08`: Fail-closed validation across `estimator`, `pricing`, `cache`, `model_policy`, and `scheduling`; deterministic `clock`/`id_factory`/`timestamp_factory` injection seams; `cost_usd=0.0` on deterministic fallbacks and `PAUSED` refusals; `used_fraction == 1.0` on `0.0` caps; strict FIFO eviction on `BoundedTTLCache`.
- **Local test ledger on `fd3af58` (LOCAL ONLY, NOT CI):**
  - `tests/test_resource_isolation_readiness.py`: **11/11 PASS** (`0.13s`).
  - All 10 Agent-11 resource suites: **172/172 PASS** (`0.72s`).
  - All 13 `tests/test_resource_*.py` files (including 3 `main` orchestration resource-view suites): **210/210 PASS** (`1.27s`, re-verified this turn).
  - Full repo local `pytest` at `6c66ccb`: **2,249 collected → 2,245 PASS, 2 SKIPPED, 2 XFAILED** (`205.30s`; per Issue #45 Rule 5, the 2 pre-existing `xfail` gates on this pre-candidate branch are counted as **unresolved pre-candidate defects**, not passes).

---

## 3. Cross-Tree Isolation & Overlay Verification Matrix

Executed via `docs/coordination/agent-evidence/agent-11/verify_resource_compatibility.py` (output captured verbatim in `docs/coordination/agent-evidence/agent-11/compatibility-probe-2026-12-05.txt`). Each target commit was extracted into an isolated `/tmp` directory via `git archive`, overlaid with **only** `fd3af58:arion/resource/**` (subtree `c677dea132e3f0180a9fe16822999f6c346c16ca`) and the 10 unique Agent-11 `tests/test_resource_*.py` files, verified via `__file__` import fingerprinting (`ARION_LLM_API_KEY` / `ARION_LLM_BASE_URL` unset), and tested with local `pytest`:

| Target Tree | Target Commit SHA | Path Overlap with Pure 28-File Resource Manifest | Import Fingerprint Verified | Local `pytest` (`10` Agent-11 Resource Suites) | Canonical `PlanStep(required, outcome)` Live Probe | Result |
| --- | --- | --- | --- | --- | --- | --- |
| `main` | `77dad38ed05e4992a471f86c205a626e96ab81a0` | **0 files** | Yes (`arion` `86d8375`) | **172 passed in 0.61s** (`exit 0`) | `NOT APPLICABLE` (no `StepOutcome` on `main`) | **PASS** (local) |
| PR #30 (Agent 1 canonical base) | `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b` | **0 files** | Yes (`arion` `9067768`) | **172 passed in 0.63s** (`exit 0`) | `NOT APPLICABLE` (pending Step 3 port) | **PASS** (local) |
| Agent 3 normative contract | `4cda5d009cc8cdde3cf76f5987d344522e67847b` | **0 files** | Yes (`arion` `0912776`) | **172 passed in 0.70s** (`exit 0`) | `allowed=True, tier="local", tokens_out=630, cpu_seconds=0.2728` | **PASS** (local) |
| PR #31 (Agent 6 Round 3) | `4346f1fa5223dbbed5c26e135fb01a17b38148c4` | **0 files** | Yes (`arion` `3806060`) | **172 passed in 0.65s** (`exit 0`) | `NOT APPLICABLE` | **PASS** (local) |

**Conclusion on candidate isolation:** Keeping `arion/resource/**` out of the canonical reliability candidate introduces **zero** file, import, schema, event, or test interference with Agent 6's assembly on `PR #30` rebased onto `main`.

---

## 4. Compatibility Matrix Against Issue #45 Candidate Invariants & Normative Contracts

`arion/resource/**` is currently unwired from `ExecutionEngine` (`D11` deferred). When post-reliability integration is evaluated after the canonical candidate passes Agent 28's release gate, the following compatibility invariants and **three reproduced adapter prerequisites (`C-RG-1`..`C-RG-3`)** govern how `arion/resource/**` may interact with the reliability core:

| Issue #45 Invariant / Contract | Current `arion/resource/**` State (`@ fd3af58`) | Post-Reliability Integration Requirement (`D11`) | Measured Status |
| --- | --- | --- | --- |
| **1. Task truth** (`COMPLETED` requires every required step executed with verified success; skipped/refused/unverifiable/in-doubt work is never `COMPLETED`) | `ResourceGovernor.admit()` returns `Admission(allowed=False, reason=...)` on `budget_exhausted:*`, `experiment_limit`, or `degradation_paused` **before** capability execution (`attempts == 0`). | Any step or task halted pre-dispatch by `Admission(allowed=False)` MUST record `StepOutcome.NOT_RUN` (`category="not_executed"`), **never** `TaskStatus.COMPLETED` and **never** `StepStatus.SKIPPED` treated as success. Per Agent 3 `F-09`, pre-execution resource refusal must also keep `allow_negative_observation == False` so a budget/rate cap never fabricates a negative capability-failure claim. | **COMPATIBLE BY ISOLATION** (enforce at `D11` engine call site) |
| **2. Goal convergence** (no endless failed-task retry loops on unrunnable work, `R3-G04`) | `BudgetScheduler.select()` defers unaffordable items with explicit `DeferredItem(reason="budget_exhausted:*")` or `"priority_cutoff_paused"`; `DegradationManager` escalates deterministically (`FULL -> REDUCED -> ESSENTIAL -> PAUSED`). | When required goal work is refused by exhausted goal/global budget or `PAUSED` pressure, `GoalProgressEvaluator` must transition the goal to a durable blocked/paused non-success state (`resource_budget_exhausted`) rather than replanning in an infinite failed-task loop. | **COMPATIBLE BY ISOLATION** (enforce at `D11` progress rule) |
| **3. Optionality** (optional skipped/failed work scoped to optional step; missing/non-bool `required` defaults fail-closed to `True`) | `estimator._step_field()` duck-types `capability`, `action`, `params`, and `depends_on`; verified compatible with Agent 3's `PlanStep(required=True/False, outcome=StepOutcome.*)` at `4cda5d0`. `LEVEL_ACTIONS[ESSENTIAL]["defer_optional_goals"]` is advisory metadata only. | Under `DegradationLevel.ESSENTIAL`, optional deferral may skip **only** items where `step.required is False` (strict boolean check matching Agent 3 `F-05`: `required if isinstance(required, bool) else True`). Deferring any required step blocks task/goal achievement. | **PASS** on `PlanStep` model (`4cda5d0`); strict bool guard required at `D11` |
| **4. Authorization provenance** (`DENIED` strictly reserved for step-correlated `permission.denied` / `approval.denied` events, `R3-G03`) | `BudgetLedger` (`refusals`), `RetryGovernor` (`denials`), and `ResourceGovernor` (`Admission.reason`) emit **zero** `ObservabilityBus` events and never construct `permission.denied` or `approval.denied` payloads. | Future `D11` observability hooks must use dedicated resource event kinds (e.g., `resource.admission.refused`, `resource.budget.exhausted`) strictly disjoint from `_DENIAL_KINDS`, and `ResourcePolicy.decide()` continues to run unconditionally before execution regardless of `Admission.allowed`. | **PASS** (zero denial-provenance collision) |
| **5. Memory & `"No resource fallback may promote an unexecuted step"`** (`C-13..C-16`, `MEM-1..MEM-8`) | (a) `arion/resource/**` never writes episodes, lessons, guidance, or beliefs; deterministic fallback (`route=None`) and `PAUSED` mode only select/refuse model routing and never mark steps executed. (b) **Gap `C-RG-2` in `estimator.py:403`:** `estimate_from_history()` checks `str(r.get("status", "completed")).lower() not in ("completed", "success")`. | (a) Neither `arion/memory/` resource-key fallback nor `arion/resource/` deterministic/cache/degradation fallback may ever mark an unexecuted step `SUCCEEDED` or promote positive memory. (b) **Before `D11` wires canonical step history into `estimate_from_history()`**, update status classification to accept verified canonical `StepOutcome.SUCCEEDED` (`"succeeded"`) and treat missing/`None`/`skipped`/`not_run`/`in_doubt`/`unverifiable` statuses as non-success. | **`C-RG-2` REPRODUCED** (offline estimator mismatch; harmless while unwired, mandatory fix before `D11`) |
| **6. Verification & `PlanningCache` authority** (registry outranks proposer for mutations; HTTP/upstream errors & empty `schema_keys` & unknown policies fail closed, `C-4`/`C-5`/`V-AUTH`) | `PlanningCache` (`cache.py:243`) caches candidate plan structures keyed by `(goal, catalog_fingerprint, estimator_version, tier_hint)`. **Gap `C-RG-3` in `cache.py:206`:** `catalog_fingerprint()` hashes capability `name`, action `name`, and `param_schema` keys, omitting `default_verification`, `trusted_verification`, `retry_safe`, `idempotent`, and `side_effects`. | (a) Cached plans are untrusted proposer outputs and MUST pass `PlanValidator` + `resolve_verification_policy` + live `ResourcePolicy` authorization on every cache hit. (b) **Before `D11` enables `PlanningCache`**, include `default_verification`, `trusted_verification`, `retry_safe`, `idempotent`, and `side_effects` in `catalog_fingerprint()`. | **`C-RG-3` REPRODUCED** (fingerprint insensitive to declaration changes; mandatory fix before `D11`) |
| **7. Retry safety** (`Unknown means unknown`: undeclared `retry_safe`, `idempotent`, `side_effects`, or reversibility is `UNKNOWN`, never implicitly safe; `D-12` / `R3-G06`) | **Gap `C-RG-1` in `limits.py:113` & `governor.py:513`:** `RetryGovernor.request(..., *, retry_safe: bool = True)` and `ResourceGovernor.allow_retry(..., *, retry_safe: bool = True)` default `retry_safe` to `True` when omitted and raise `ValueError("retry_safe must be a bool")` on `None`. | **Before `D11` wires `allow_retry()` into `ExecutionEngine`**, remove the permissive `retry_safe=True` default: require explicit `retry_safe is True and idempotent is True and side_effects in {"none", "read_only"}`, and treat omitted/`None`/`"undeclared"` declarations fail-closed as `RetryDecision(allowed=False, reason="not_retry_safe")`; crash-interrupted steps remain governed exclusively by engine recovery (`IN_DOUBT`), never `RetryGovernor`. | **`C-RG-1` REPRODUCED** (permissive default in isolated module; harmless while unwired, mandatory fix before `D11`) |

### Exact Measurements for Reproduced D11 Adapter Prerequisites (`compatibility-probe-2026-12-05.txt`)

1. **`C-RG-1` (`RetryGovernor` permissive default vs `D-12`):**
   - `RetryGovernor(max_attempts_per_scope=2).request("task:1:step:0", now=10.0)` (omitted `retry_safe`) → `allowed=True` (unsafe if called without explicit `ActionSpec` check).
   - Positive control `request("task:1:step:1", retry_safe=False, now=10.0)` → `allowed=False, reason="not_retry_safe"`.
   - `request("task:1:step:2", retry_safe=None, now=10.0)` → raises `ValueError("retry_safe must be a bool")`.
2. **`C-RG-2` (`estimate_from_history` canonical `"succeeded"` mismatch):**
   - Static `http.get` profile `cpu_seconds = 0.1`.
   - 20 historical rows with `"status": "completed"` → blended `cpu_seconds = 0.102609` (`0%` failure inflation).
   - 20 historical rows with canonical `"status": "succeeded"` (`StepOutcome.SUCCEEDED`) → blended `cpu_seconds = 0.189565` (`+84.7%` inflation because `"succeeded"` is miscounted as `100%` failure).
   - 20 historical rows with missing `"status"` → blended `cpu_seconds = 0.102609` (silently treated as `"completed"`).
3. **`C-RG-3` (`catalog_fingerprint` declaration insensitivity):**
   - `catalog_fingerprint` with `default_verification="non_empty", retry_safe=True` → `a6657f5326138a9353de750d7ad968ec`.
   - `catalog_fingerprint` with `default_verification="http_status_ok", retry_safe=False` → `a6657f5326138a9353de750d7ad968ec` (identical hash despite verification and retry-safety changes).

*(Per Issue #45 Rule 1 and Agent 11's assignment — "Keep `resource/**` isolated and out of this reliability change. Publish a compatibility note only; no rebasing/merging and no memory changes" — `arion/resource/**` was intentionally NOT modified in this round; `C-RG-1`..`C-RG-3` are pinned above for the post-reliability D11 branch pass.)*

---

## 5. Branch Hygiene, ADR-065 Allocation (`D-5`), & Contested-File Disposition

1. **Central ADR Allocation Acknowledged (`ADR-065`):**
   - Agent 1's Appendix C (`97d94d2`, Decision `D-5`) centrally allocates **`ADR-065`** (*"Resource governor: budgeting, estimation, adaptive model routing, graceful degradation"*, status *Proposed, implementation landed, In candidate: no*) to Agent 11 / PR #29.
   - Because Issue #45 restricts Agent 11 in this round to *"Publish a compatibility note only; no rebasing/merging and no memory changes"* and designates Agent 6 as sole production writer during candidate assembly, `docs/adr/ADR-PENDING-resource-governor-budgeting.md`, `arion/resource/*.py`, and `tests/test_resource_*.py` remain untouched in this commit. Mechanical replacement of `ADR-PENDING` → `ADR-065` is queued as item 1 of the post-reliability resource-branch cleanup.
2. **Historical Contested Files on `arena/9ec54f5d-arion` (PR #29 — DO NOT MERGE AS-IS):**
   - As documented in `agent-11-resource-governor-isolation.md` §3 and confirmed by Agent 1 (`97d94d2`) and Agent 26 (`49b86a9`), branch `arena/9ec54f5d-arion` still carries historical Round-1/2.1 commits (`8bdff5f`, `2b20fc7`) touching:
     - `arion/memory/guidance.py` and `arion/memory/reflector.py` (**superseded** by Agent 3 / Agent 6 canonical outcome & promotion contract — must **never** enter the reliability candidate);
     - `tests/test_false_success_regression.py` (**add/add collision** with PR #31 + retired `all-skipped -> COMPLETED` assertion at line 88 — must **never** enter the reliability candidate);
     - `tests/test_round21_outcome_contract.py` (Round-2.1 historical test);
     - `docs/architecture.md` (+41 EOF lines colliding 1 hunk with Agent 8's deferred `cbd98b0`).
   - None of those files were modified in Round-30 (`6c66ccb`, `fd3af58`) or in this Issue #45 commit. Post-reliability re-proposal of `arion/resource/**` will cherry-pick or extract **only** the pure 28-file resource manifest onto the accepted post-gate `main` baseline alongside `C-RG-1`..`C-RG-3` and the `ADR-065` rename.

---

## 6. Limitations, Blockers & Final Verdict

- **Limitations:**
  - All test and probe results in this note are **local sandbox executions (`CPython 3.11.2`, `pytest 9.2.0`), NOT GitHub Actions CI**.
  - The canonical reliability candidate branch (`candidate/reliability-2026-12-05`) has not yet been published on `origin` at inspection time (`2026-12-05T07:05Z`), so cross-tree compatibility was measured directly against its exact designated inputs: `main` (`77dad38`), `PR #30` (`97d94d2`), `Agent 3` (`4cda5d0`), and `PR #31` (`4346f1f`).
- **Blockers for the reliability candidate:** **NONE** from Agent 11 — `arion/resource/**` is 100% isolated and excluded from the candidate.
- **Verdict for Issue #45:** **`DEFER` (Keep Isolated & Out of Candidate)** — `arion/resource/**` (`@ fd3af58`, subtree `c677dea`) has zero path or runtime overlap with the canonical reliability candidate, passes `172/172` isolated resource tests across `main`, `PR #30`, `Agent 3`, and `PR #31`, and has three concrete adapter prerequisites (`C-RG-1`, `C-RG-2`, `C-RG-3`) plus mechanical `ADR-065` numbering documented for post-gate `D11` integration.

---

## 7. Registry Entry (Issue #32) & Direct GitHub Publication Record

- **Attempted:** `gh issue comment 32 --body ...`
- **Exact GitHub API Error:** `Message: Resource not accessible by integration, Locations: [{Line:1 Column:49}]` (`exit 1` — integration token cannot post comments on Issue #32).
- **Fallback Executed per Issue #45 Rule 6:**
  1. Opened review/registry PR targeting `coordination/30-agent-work-orders-2026-12-05`: **https://github.com/yashmitvats1-hash/Arion/pull/56** (open, unmerged, explicitly marked `DO NOT MERGE`).
  2. Preserved subsystem PR open and unmerged: **https://github.com/yashmitvats1-hash/Arion/pull/29** (`#issuecomment-7430724645` + Issue #45 registry update comment).
  3. Committed complete registry record and probe artifacts at `d58d4cf58abc4dd89225241a7b1cec28043f5e55` (+ this publication-record commit) under `docs/coordination/agent-evidence/agent-11/registry-entry-issue32.md`.
