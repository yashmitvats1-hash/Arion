# Agent 11 — Round 4 (Issue #61) Compatibility Note & Retry `UNKNOWN`/Default Behavior Audit

## 1. Identity, Scope & Exact Tested SHAs

| Field | Value |
| --- | --- |
| **Agent** | **Agent 11 — Resource Governor (`arion/resource/**`) — Deferred Subsystem Lane** |
| **Directive** | Issue #61 (*"Agent 11: Keep `resource/**` isolated; publish compatibility notes only. In particular, document retry UNKNOWN/default behavior and do not integrate."*) |
| **Session Branch** | `arena/9ec54f5d-arion` (branched from `main` @ `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`; open PRs: **PR #56** targeting `coordination/30-agent-work-orders-2026-12-05` and **PR #29** targeting `main` — both **DO NOT MERGE**) |
| **Isolated `arion/resource/**` Source SHA** | `fd3af58206869c1648d871aaacb11a41eef462af` (hardened code/tests at `6c66ccb3e9b1ae065aa23e6dc2c149441f304c50`; `arion/resource` subtree `c677dea132e3f0180a9fe16822999f6c346c16ca`; prior Issue #45 note at `80894f33184516fda9ac7d4d7215cb406cf3ae14`) |
| **Round 4 Candidate Lineage Inspected & Tested (PR #62, `arena/59278080-arion`)** | **1.** Appendix E Step 1 canonical rebased base: **`d03f4b02d8dc68efe589f5f86d23d4f84091a235`** (`arion/` tree `906776843295cac07afa3b498dbe8af851086911`, `tests/` tree `6108f81647cbaa8aee0e4e7901d03a2510893056`)<br>**2.** Candidate port source SHA: **`c850715082d3618c7617669718ac785f4dec2401`** (`arion/` tree `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709`)<br>**3.** Candidate F10 child-attestation SHA / PR #62 HEAD: **`83f42cec3f76dac966d966529ddc598dd2990fe1`** / **`5c505a413de867d485a53ad8d66da5bd097cb9c2`** (`arion/` tree `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709`, `tests/` tree `bba9a3b9de9310f3cd79cc826ae6cd0d73ce9335`)<br>*(Note: no literal `refs/heads/candidate/reliability-2026-12-05` remote ref exists yet on `origin`; Agent 6 published the exact candidate lineage on PR #62 awaiting maintainer/Agent 1 branch ref push.)* |
| **Companion Round 4 Refs Inspected** | `main` @ `77dad38ed05e4992a471f86c205a626e96ab81a0`; PR #30 (Agent 1) @ `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b`; PR #60 (Agent 3 normative contract `e8aefe4`) @ `85ac43aa51b0c7ebdb06c231f6455580b858a141`; PR #58 (Agent 19 autonomy-exclusion checker) @ `cdfd4985cb623743391db431599612355d5e8e79` |
| **Write-Boundary Compliance** | **0** production edits, **0** memory edits, **0** shared-gate or test edits, **0** rebases/merges, **0** force-pushes. Only uniquely owned report/evidence files under `docs/coordination/agent-reports/` and `docs/coordination/agent-evidence/agent-11/` are added/updated. |
| **Execution Environment** | Local Linux sandbox (`CPython 3.11.2`, `pytest 9.2.0`). **LOCAL EXECUTION ONLY — NOT GITHUB ACTIONS CI.** Zero GitHub Actions runs exist on the candidate (`statusCheckRollup: []`). |

---

## 2. Same-SHA Candidate Exclusion & Non-Interference Verification

Executed via `docs/coordination/agent-evidence/agent-11/verify_round4_candidate_compatibility.py` (full JSON artifact committed at `docs/coordination/agent-evidence/agent-11/round4-candidate-compatibility-2026-12-05.json`):

| Target Commit | `arion/` Tree SHA | `arion/resource/` Files Present in Target | Path Overlap with Pure 28-File Resource Manifest | Child `arion.__file__` Import Attestation | Isolated `/tmp` Overlay `pytest` (`10` Agent-11 Suites) | Status |
| --- | --- | --- | --- | --- | --- | --- |
| `d03f4b02d8dc68efe589f5f86d23d4f84091a235` (Step 1 canonical base) | `906776843295cac07afa3b498dbe8af851086911` | **0** | **0 files** | Verified (`exit 0`) | **172 passed in 0.42s** (`exit 0`, `0` skipped, `0` xfailed) | **PASS** (local) |
| `c850715082d3618c7617669718ac785f4dec2401` (Candidate port) | `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709` | **0** | **0 files** | Verified (`exit 0`) | **172 passed in 0.43s** (`exit 0`, `0` skipped, `0` xfailed) | **PASS** (local) |
| `5c505a413de867d485a53ad8d66da5bd097cb9c2` (PR #62 latest / `83f42ce`) | `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709` | **0** | **0 files** | Verified (`exit 0`) | **172 passed in 0.44s** (`exit 0`, `0` skipped, `0` xfailed) | **PASS** (local) |

Local verification on `arena/9ec54f5d-arion` (`tests/test_resource_*.py`): **210 passed in 0.90s** (`exit 0`, `0` skipped, `0` xfailed; local sandbox, not CI).

---

## 3. Retry `UNKNOWN` / Default Behavior Audit (Mandated Focus Area)

Issue #61 establishes the release-blocking retry/recovery rule:
> *"undeclared `retry_safe`, `idempotent`, `side_effects`, or reversibility is UNKNOWN, not safe. Persist the dispatch/recovery fence before effects; do not replay unknown/non-idempotent work after a crash; keep in-doubt mutations fenced."*

We audited and executed live probes across **both** sides of the boundary — (A) the isolated, unintegrated `arion/resource/**` package (`@ fd3af58`, subtree `c677dea`) and (B) the live Round 4 candidate (`@ 5c505a4` / `83f42ce` / `c850715`, `arion/` tree `ad5e617d`).

### 3.1 Isolated `arion/resource/**` Retry `UNKNOWN` / Default Behavior (`DO NOT INTEGRATE` in Round 4)

| Surface in `arion/resource/**` (`@ fd3af58`) | Current Default / `UNKNOWN` Behavior | Measured Probe Result (`round4-candidate-compatibility-2026-12-05.json`) | Required Post-Gate `D11` Remediation Before Any Engine Wiring |
| --- | --- | --- | --- |
| `RetryGovernor.request(scope, fingerprint="", *, retry_safe: bool = True, now=None)` (`arion/resource/limits.py:98-137`) | **Fail-open default on omission:** `retry_safe` defaults to `True`. Passing `None`, `"unknown"`, or an `_Undeclared` sentinel raises `ValueError("retry_safe must be a bool")`. Inspects neither `idempotent`, `side_effects`, `reversible`, nor `*_declared` provenance. | Omitted `retry_safe` → `RetryDecision(allowed=True, reason="allowed", attempts_used=1)`.<br>`None` / `"unknown"` / `object()` → `ValueError: retry_safe must be a bool`. | Change signature so omitted/`None`/`UNDECLARED` retry metadata resolves **fail-closed** to `RetryDecision(allowed=False, reason="unknown_retry_semantics", attempts_used=0, limit=0)` without raising; require an explicit 4-tuple check (`retry_safe_declared and retry_safe is True and idempotent_declared and idempotent is True and side_effects_declared and side_effects in {"none", "read_only"}`). |
| `ResourceGovernor.allow_retry(scope, fingerprint="", *, retry_safe: bool = True)` (`arion/resource/governor.py:493-522`) | Checks `DegradationLevel.PAUSED` (`reason="degradation_paused"`), then forwards `retry_safe=True` by default to `RetryGovernor.request()`. Has no `ActionSpec | None` entry point; if a caller naively passed `retry_safe=spec.retry_safe` from candidate `5c505a4`, an `UNDECLARED` spec would pass `True`! | Omitted `retry_safe` → `allowed=True, reason="allowed"`.<br>Positive control `retry_safe=False` → `allowed=False, reason="not_retry_safe"`. | Replace boolean default with `spec: ActionSpec | None = None, *, retry_safe: bool | None = None`: if `spec is None` and `retry_safe is not True`, fail closed (`reason="unknown_action_spec"` / `"unknown_retry_semantics"`); when `spec` is supplied, require `getattr(spec, "replay_declared", False)` (plus explicit `retry_safe_declared`). Never govern post-crash `RUNNING` steps via `RetryGovernor` (crash recovery belongs exclusively to engine `IN_DOUBT` fencing). |
| `DegradationManager` / `LEVEL_ACTIONS` (`arion/resource/degradation.py:60-87`) | Defines `concurrency_scale`, `model_tier_cap`, `reflection_enabled`, `planning_cache_preferred`, `defer_optional_goals`, and `PAUSED` (`new_admissions=False, drain_inflight=True`). Does **not** override `PlanStep.max_attempts`. | Verified across `DegradationLevel` `0..4`. | Keep degradation strictly a **ceiling / admission damper**, never an attempt-count floor: resource policy may reduce concurrency or block new admissions, never grant retries to `UNKNOWN` or mutating actions. |
| `PlanningCache.catalog_fingerprint` (`cache.py:206`) & `estimate_from_history` (`estimator.py:403`) | `catalog_fingerprint()` omits `default_verification`, `trusted_verification`, `side_effects`, `idempotent`, `retry_safe`, `reversible`, and `*_declared`. `estimate_from_history()` miscounts canonical `"status": "succeeded"` as failure and missing `"status"` as `"completed"`. | `C-RG-2` & `C-RG-3` reproduced in `compatibility-probe-2026-12-05.txt`. | Include full execution-semantics + verification declarations (with `*_declared` flags) in `catalog_fingerprint()`, and update `estimate_from_history()` to read verified canonical `StepOutcome.SUCCEEDED` before `D11`. |

### 3.2 Candidate `5c505a4` (`83f42ce` / `c850715`, `arion/` tree `ad5e617d`) Findings on Retry `UNKNOWN` / Default Semantics & Exclusion Gate

While auditing how `arion/resource/**` would read `ActionSpec` on the Round 4 candidate (`PR #62`), our live probe reproduced **four concrete findings on candidate `5c505a4` (`c850715`)** directly relevant to Agents 1, 6, 19, 23, and 27:

| ID | Candidate Location (`@ 5c505a4`, `arion/` `ad5e617d`) | Reproduced Behavior on Candidate `5c505a4` vs Positive Control | Impact & Minimal Fix Guidance for Agent 6 / Agent 19 |
| --- | --- | --- | --- |
| **`R4-RG-U1`** | `arion/capabilities/registry.py:206-215` & `arion/orchestration/engine.py:5899, 5964` | `ActionSpec.__post_init__` records `*_declared = False` for omitted `side_effects`, `idempotent`, and `retry_safe`, **then overwrites `self.side_effects = "read_only"`, `self.idempotent = True`, `self.retry_safe = True` in place**. Crash resume (`engine.py:3498`) checks `spec.replay_declared` (`False` → fenced), **but in-process retry (`engine.py:5899, 5964`) checks `spec.retry_safe` (`True`)**. In our live engine run with `max_attempts=2` and all 4 fields omitted (`all_undeclared`), `ProbeCap.execute()` was invoked **2 times** (`step_attempts=2`, `retrying_events=1`) — identical to explicit `read_only + retry_safe=True`! | **In-process retry treats `UNKNOWN` as `retry_safe=True`.** Gate in-process automatic retries in `_execute_attempts` (`engine.py:5899, 5964`) on explicit declaration (`spec.retry_safe_declared and spec.retry_safe`, or `spec.replay_declared`), never on a defaulted `True`. |
| **`R4-RG-U2`** | `arion/capabilities/registry.py:213-214` & `arion/orchestration/engine.py:887, 5737, 5782, 5899, 5912, 5978, 6005, 6034` | When an action declares `side_effects="mutating"` **but omits `retry_safe`** (`mutating_retry_undeclared`: `side_effects_declared=True`, `retry_safe_declared=False`, `replay_declared=False`), `spec.retry_safe` resolves to **`True`**. Live engine run (`max_attempts=2` raising `CapabilityError`):<br>• **`mutating_retry_undeclared`:** `invocations_count=2`, `retrying_events=1`, `mutation_attempted_events=2`, **`mutation_requires_recovery_events=0`**, **`step_outcome="failed"`** (skips `_persist_mutation_intent` at line `5782`, retries the mutation twice, and omits `IN_DOUBT` recovery fencing!).<br>• **Positive control (`side_effects="mutating", retry_safe=False`):** `invocations_count=1`, `retrying_events=0`, `mutation_attempted_events=1`, `mutation_requires_recovery_events=1`, `step_outcome="in_doubt"`. | **High-consequence candidate gap:** for a mutating action, undeclared `retry_safe` is `UNKNOWN`, **not** `retry_safe=True`. Either resolve `UNDECLARED` `retry_safe` to `False` whenever `side_effects != "none" and side_effects != "read_only"` (or unconditionally default `UNDECLARED` `retry_safe` / `idempotent` to `False` on `ActionSpec`), or check `(spec.retry_safe_declared and spec.retry_safe)` at every `spec.retry_safe` call site in `engine.py` (`887, 5737, 5782, 5899, 5912, 5964, 5978, 6005, 6034`). |
| **`R4-RG-U3`** | `arion/capabilities/registry.py:168, 293-314` | (a) `ActionSpec.reversible: bool = True` has **no** `UNDECLARED` sentinel or `reversible_declared` attribute (`has_reversible_declared_attr=False`), whereas Issue #61 specifies *"undeclared `retry_safe`, `idempotent`, `side_effects`, **or reversibility** is UNKNOWN, not safe."*(b) `ActionSpec.to_dict()` emits `{"side_effects": "read_only", "idempotent": True, "retry_safe": True, "reversible": True}` for an all-omitted action and omits `*_declared` / `replay_declared` (`to_dict_exposes_declared_flags=False`), erasing `UNKNOWN` provenance in `capabilities_summary()`. | Track `reversible: Any = UNDECLARED` (`reversible_declared: bool`, resolving undeclared `reversible` conservatively to `False` or exposing `reversible_declared`), and include `side_effects_declared`, `idempotent_declared`, `retry_safe_declared`, `reversible_declared`, and `replay_declared` in `ActionSpec.to_dict()`. |
| **`R4-RG-U4`** | PR #58 (`cdfd498`) `docs/coordination/agent-evidence/agent-19/check_agent19_autonomy_exclusion.py:32-41` | `EXCLUDED_PACKAGES` checks `("initiative", "identity", "maintenance", "collaboration", "self_improve", "self_improvement", "governor", "resource_governor")` — **omitting `"resource"`**. Overlaying `arion/resource/` (`11` modules) onto candidate `5c505a4` yields **`0` violations (`[]`, false green)** under the unmodified checker, whereas adding `"resource"` immediately catches **26 violations** (`arion/resource/` package + 25 `arion.resource.*` imports) while producing `0` false positives on `arion/orchestration/resource_set.py` or `arion/resource_identifiers.py`. | **For Agent 19 / Agent 27:** add `"resource"` to `EXCLUDED_PACKAGES` in `check_agent19_autonomy_exclusion.py` before wiring the autonomy-exclusion gate into CI / release verification. |

---

## 4. Compatibility Disposition on Remaining Issue #61 Release Blockers

- **F07b resource-bound approval (`arion/orchestration/resource_set.py` / `authz.py`):** `arion/resource/**` (`BudgetLedger`, `ResourceGovernor`, `PlanningCache`) is completely separate from `arion/orchestration/resource_set.py` (`ResourceRole` / `ResourcePolicy`). `arion/resource/**` never constructs, caches, or approves `ApprovalRequest` fingerprints; at future `D11` integration, `PlanningCache` hits must always re-enter `ExecutionEngine`'s full `ResourcePolicy` + multi-role approval binding pipeline per step (including optional steps).
- **Task/goal truth, GOAL-9 external postconditions & OBS-1 conflicting observations:** `ResourceGovernor` never sets `TaskStatus`, `GoalStatus`, `StepOutcome`, `Achievement`, or goal postconditions. Pre-dispatch budget/pause refusals at `D11` map strictly to `StepOutcome.NOT_RUN` (`allow_negative_observation=False`, never `COMPLETED`, never `DENIED`) and a dedicated non-looping goal blocker (`resource_budget_exhausted`).
- **Memory truth (`MEM-1..MEM-11`):** Zero memory imports or writes exist in `arion/resource/**`. Neither deterministic routing fallback (`route=None`), `PlanningCache`, nor `DegradationLevel` transitions may ever promote an unexecuted step.
- **ADR-065 central allocation (`D-5`):** Retained as `ADR-PENDING-resource-governor-budgeting.md` during the Round 4 production freeze; mechanical rename to `ADR-065` is queued with `C-RG-1..3` for the post-release-gate resource branch pass.

---

## 5. Commands Executed & Verdict

1. `.venv/bin/python docs/coordination/agent-evidence/agent-11/verify_round4_candidate_compatibility.py` → **`exit 0`** (`172/172 PASS` on `d03f4b0`, `c850715`, and `5c505a4`; `R4-RG-U1..U4` and isolated `RetryGovernor` `UNKNOWN` matrix reproduced with positive controls; **local sandbox, NOT CI**).
2. `.venv/bin/python -m pytest -o addopts= tests/test_resource_*.py` on `arena/9ec54f5d-arion` → **`210 passed in 0.90s`** (`exit 0`, `0` skipped, `0` xfailed; **local sandbox, NOT CI**).

- **Agent 11 Subsystem Verdict:** **`DEFER` — Keep `arion/resource/**` isolated and out of the Round 4 candidate (0 files in candidate `5c505a4`, 0 integration changes).**
- **Cross-Review Escalation for Candidate `5c505a4` (`HOLD`):** Recommend **Agent 6 / Agent 1 / Agent 23** close `R4-RG-U1`..`R4-RG-U3` (`ActionSpec` in-place `UNDECLARED -> True` resolution causing in-process retries and skipped `IN_DOUBT` fencing on mutating actions with omitted `retry_safe`) and **Agent 19 / Agent 27** add `"resource"` to `EXCLUDED_PACKAGES` (`R4-RG-U4`).

---

## 6. Direct GitHub Publication Record (Issue #61 Rule 7)

- **Attempted:** `gh issue comment 61 --body ...` → `Message: Resource not accessible by integration, Locations: [{Line:1 Column:49}]` (`exit 1`).
- **Published Directly via Open PRs & Committed Registry:**
  - Coordination Report / Registry PR (open, `base: coordination/30-agent-work-orders-2026-12-05`, **DO NOT MERGE**): https://github.com/yashmitvats1-hash/Arion/pull/56
  - Deferred Subsystem PR (open, `base: main`, **DO NOT MERGE**): https://github.com/yashmitvats1-hash/Arion/pull/29
  - Report Commit SHA: `25850b4b6ed9cbff9a8863187dfa1cd884f4ebf1` (+ this publication-record commit)
  - Registry File: `docs/coordination/agent-evidence/agent-11/registry-entry-issue32.md`
