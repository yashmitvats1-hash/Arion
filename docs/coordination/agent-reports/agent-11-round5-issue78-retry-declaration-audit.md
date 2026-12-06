# Agent 11 — Round 5 Phase A (Issue #78): Read-Only Retry & Capability-Declaration Metadata Audit, Fresh-11 Reconciliation, and Phase B/C Acceptance Criteria

## 1. Identity & Scope Boundary

| Field | Value |
| --- | --- |
| **Agent** | Agent 11 (`Resource Governor & Retry/Declaration Metadata Reviewer`) |
| **Round / Phase** | Round 5 — **Phase A (`confirm and specify`)** (`https://github.com/yashmitvats1-hash/Arion/issues/78`) |
| **Date** | `2026-12-06` (UTC) |
| **Assigned Working Branch** | `arena/9ec54f5d-arion` (branched from `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`) |
| **Coordination PR** | `https://github.com/yashmitvats1-hash/Arion/pull/56` (`base: coordination/30-agent-work-orders-2026-12-05`, **OPEN / DO NOT MERGE**) |
| **Deferred Feature PR** | `https://github.com/yashmitvats1-hash/Arion/pull/29` (`base: main`, **OPEN / DEFERRED / DO NOT MERGE**) |
| **Frozen Validation Ref** | `candidate/reliability-2026-12-05` @ **`5c505a413de867d485a53ad8d66da5bd097cb9c2`** (tree `5410763bd0b46dab426bc28cceed0862cefd1d25`) |
| **Frozen `main` Ref** | `main` @ **`77dad38ed05e4992a471f86c205a626e96ab81a0`** |
| **Step-1 Canonical Base** | **`d03f4b02d8dc68efe589f5f86d23d4f84091a235`** (PR #30 code tree `22121b00ed3ad173716c789ac7ab2dfbba47abb5`) |
| **Fresh-11 Refs Inspected** | PR #69 (`arena/5cbf3b71-arion`) @ `7bc4f8f438c88ae3fdf03ee8938d0c8c667c4691` (13-case canonical rerun), `e74875ce0c31ee186d20e6f46b1df84fd6671307`, `26df9db369e6f14897f662ef304e3b5e6c62c668` (18-case Phase A suite), `f5cbba7971dc0ece2f586be5584384a5865e6b52` (PR #69 head) |
| **Agent 1 Canonical Record** | PR #63 (`arena/851b650e-arion`) @ `0be70db81e152c9bfdf7fdec91496a40039c8a21` / head `87a985e353e7c7d1a3859d760ab79b5b9f93c782` (`docs/coordination/agent-reports/agent-01-round5-canonical-integration-record-2026-12-06.md`) |
| **Runtime & Clone State** | Linux x86_64 · CPython `3.11.2` · `pytest 9.2.0` · `pluggy 1.7.0` · **full clone** (`git rev-parse --is-shallow-repository == false`) · clean `git archive` extraction into `/tmp` (`PYTHONPATH=<extract_root>`, `arion.__file__` attested, uninstalled) |
| **CI Status on `5c505a4`** | **`0` GitHub Actions workflow runs, `0` commit status checks, `0` check-runs, `0` `.github/` files.** All pytest runs below are **local sandbox executions**, NOT CI. |
| **Production / Shared-Gate Edits** | **`0`**. Agent 11 modified **only** `docs/coordination/agent-reports/` and `docs/coordination/agent-evidence/agent-11/`. `arion/resource/**` (`c677dea132e3f0180a9fe16822999f6c346c16ca`) is untouched on `arena/9ec54f5d-arion` and absent (`0` files) on `5c505a4`. |
| **Release Posture** | **`HOLD / NOT READY`** (`arion/resource` remains **`DEFER`**; reserved central ADR: `ADR-065`). |

---

## 2. Frozen Ref & Lineage Verification (Full Clone)

Measured on a **full clone** (`git fetch --unshallow origin`; `git rev-parse --is-shallow-repository` → `false`) via `docs/coordination/agent-evidence/agent-11/round5-2026-12-06/run_round5_phase_a_audit.py`:

| Check | Exact Command | Measured Output | Verdict |
| --- | --- | --- | --- |
| Remote candidate pin | `git ls-remote origin refs/heads/candidate/reliability-2026-12-05` | `5c505a413de867d485a53ad8d66da5bd097cb9c2` | **PASS** |
| Remote `main` | `git ls-remote origin refs/heads/main` | `77dad38ed05e4992a471f86c205a626e96ab81a0` | **PASS** |
| Frozen tree / subtrees | `git rev-parse 5c505a4^{tree} 5c505a4:arion 5c505a4:tests` | tree `5410763bd0b46dab426bc28cceed0862cefd1d25`; `arion/` `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709`; `tests/` `bba9a3b9de9310f3cd79cc826ae6cd0d73ce9335` | **PASS** |
| Ahead / behind `main` | `git rev-list --left-right --count 77dad38...5c505a4` | `0  61` (`61` ahead, `0` behind; `--first-parent`: `6`; candidate second-parent `8ba6320`: `55`) | **PASS** |
| Commits after `d03f4b0` | `git rev-list --left-right --count d03f4b02...5c505a4` | `0  13` (`13` ahead, `0` behind; `--first-parent`: `6`; `d03f4b02..8ba6320`: `7`) | **PASS** |
| Resource governor exclusion | `git ls-tree -r --name-only 5c505a4 -- arion/resource` | `0` files (`arion/resource` completely absent from candidate) | **PASS** |
| Workflow / CI inventory | `git ls-tree -r --name-only 5c505a4 -- .github` | `0` files (`0` CI checks) | **CONFIRMED (NO CI)** |

*Lineage note for Fresh-11 §1.1:* Before `git fetch --unshallow`, a shallow sandbox boundary inflates `main..5c505a4` and `d03f4b02..5c505a4` (e.g., `62`/`14` at depth-cut `main` or `159`/`111` at partial history, as documented in Agent 1 PR #63 §1.3). On a full clone, standard `git rev-list --count` reproduces **`61`** and **`13`** identically.

---

## 3. Files Inspected on Frozen `5c505a413de867d485a53ad8d66da5bd097cb9c2` & PR #69 / PR #63

- **Frozen source (`5c505a413de867d485a53ad8d66da5bd097cb9c2`):**
  - `arion/capabilities/registry.py` (`ActionSpec`, `UNDECLARED`, `__post_init__` `:205-252`, `replay_declared` `:280-292`, `to_dict` `:294-318`, `validate_action_declaration` `:342-400`, `is_mutating` `:591-601`)
  - `arion/orchestration/engine.py` (`_unfinished_mutating_dispatches` `:878-895`, `_build_authz_request` `:1788-1816`, `_settle_interrupted_mutations` `:3358-3415`, `_authz_fingerprint_base` / `_authz_fingerprint` `:5564-5606`, recovery-mechanism gate `:5735-5755`, pre-dispatch `MutationIntent` `:5782-5795`, mid-run `CapabilityError` retry `:5899-5935`, mid-run verification-failure retry `:5964-5985`, post-step `IN_DOUBT` & recovery creation `:6005-6045`, `append_verified` `:6495-6520`)
  - `arion/orchestration/authz.py` (`AuthorizationRequest` `:98-130`)
  - `arion/capabilities/{filesystem.py,append.py,write.py,git.py,http.py,search.py}` (all `8` shipped `ActionSpec` declarations)
  - `docs/adr/{ADR-006-capability-and-permission-model.md,ADR-010-execution-semantics.md,ADR-062-capability-declaration-contract.md,ADR-064-in-doubt-mutation-fencing.md}`
  - `tests/{test_semantics.py,test_round21_outcome_truth.py,test_round3_coordination_gates.py,test_round3_release_gates.py,test_mutation_crash_integrity.py,test_mutation_recovery_invariant.py,test_verification_engine_authority.py}`
- **Fresh-11 (`PR #69`, `arena/5cbf3b71-arion`):**
  - `docs/coordination/agent-reports/{fresh-agent-11-retry-safety-catalog-audit.md,fresh-agent-11-canonical-pin-rerun.md,fresh-agent-11-round5-phase-a-triage.md}`
  - `tests/independent/fresh-agent-11/{test_retry_safety_declaration_audit.py,test_retry_safety_runtime.py}` at both `7bc4f8f438c88ae3fdf03ee8938d0c8c667c4691` (`13` cases) and `26df9db369e6f14897f662ef304e3b5e6c62c668` (`18` cases)
- **Agent 1 (`PR #63`, `arena/851b650e-arion`):**
  - `docs/coordination/agent-reports/agent-01-round5-canonical-integration-record-2026-12-06.md` (`0be70db81e152c9bfdf7fdec91496a40039c8a21`, specifically §4 `D-7 / DISPATCH-2`, §5 `ADR-064 vs the code`, and §6 ownership/shared-gate rules)

---

## 4. Phase A Confirmation Matrix on Frozen `5c505a413de867d485a53ad8d66da5bd097cb9c2`

### 4.1 Item-by-Item Disposition of Fresh-11 Findings & Agent-11 Extensions

| Item | Subject & Code Location on `5c505a4` | Disposition on Frozen `5c505a4` | Evidence & Domain-Owner Assessment |
| --- | --- | --- | --- |
| **`F11-1` (`R-03`)** | Mid-run `CapabilityError` retry loop (`engine.py:5899`) reads bare `spec.retry_safe` while omitted `retry_safe` resolved to `True` (`registry.py:214`), duplicating external append (`notes.txt == 'hello world world'`) | **REPRODUCED** (and **wider than `:5899`**) | Independently reproduced in `test_omitted_retry_safe_on_mutation_causes_retry`. **Critical extension (`A11-R5-02a`, `A11-R5-03a`):** patching `engine.py:5899` alone is **insufficient** — `engine.py:5964` (verification-failure retry) ALSO duplicates the mutation, and even with `max_attempts=1` (`:5899` never entered), `:5782` skips F10 `MutationIntent` journaling and `:5912/:5927/:5978/:6005/:6034` skip `IN_DOUBT` + `mutation.requires_recovery`, leaving `recoveries == 0` so replanning duplicates the mutation across tasks. |
| **`F11-2a` (`T-02` / `AC-4`)** | Omitted `ActionSpec` fields resolve permissively (`idempotent=True`, `retry_safe=True`, `reversible=True`, `side_effects='read_only'`) at `registry.py:190-214` | **REPRODUCED** | Independently reproduced in `test_minimal_actionspec_defaults_are_fail_closed` (`T-02`). **Measured repository blast radius (`§5.2`):** resolving omitted `idempotent -> False`, `retry_safe -> False`, `reversible -> False` (with `reversible_declared: bool`) passes **`972 / 976` tests** across all `64` `ActionSpec`-bearing test files (`0` Agent-1 §6.3 shared gate failures; only `2` non-shared fixtures in `tests/test_semantics.py:44,130` and `tests/test_round21_outcome_truth.py:914` need explicit kwargs, and both already require edits under `AC-1 + AC-2`). **Do NOT defer `AC-4`.** |
| **`F11-2b` (`R-02*` + sound `AC-2` clauses)** | `validate_action_declaration` (`registry.py:342-400`) checks types/taxonomies only, admitting contradictory pairs: `(retry_safe=True, idempotent=False)`, `(side_effects='irreversible', retry_safe=True)`, `(side_effects='irreversible', reversible=True)`, and explicit `(side_effects in {'none','read_only'}, reversible=False)` | **REPRODUCED** | All four contradictions are admitted today on `5c505a4`. Refusing them in `validate_action_declaration` is sound **provided** the effect-free `reversible=False` check is gated on `spec.reversible_declared and spec.side_effects_declared` (otherwise `AC-4` + `AC-2` would self-contradict and reject `R3-G06` + `67` read-only `ActionSpec`s that omit `reversible`). |
| **`F11-2c` (Fresh-11 `L-18`: overbroad `AC-2` / `AC-1` clauses)** | Fresh-11's proposed blanket bans: (i) `retry_safe=True => side_effects in {'none', 'read_only'}` (and `AC-1` substituting `spec.replay_declared` at `engine.py:5899`), and (ii) `side_effects == 'mutating' => reversible is False` | **CONTRADICTED** by shipped `ADR-010` / `ADR-064` & `11` gate sites on `5c505a4` | Resolving Fresh-11's explicit `L-18` question: (i) `ADR-010 §3`, `ADR-064`, `engine.py:3369`, and **`5` shipped gate definitions** (`tests/test_round3_release_gates.py:788, 1258`, `tests/test_mutation_crash_integrity.py:121`, `tests/test_mutation_recovery_invariant.py:72`, `tests/test_verification_engine_authority.py:68`) explicitly allow `side_effects='mutating'` with **explicit** `idempotent=True, retry_safe=True` for *reported* failures (`replay_declared` is strictly for *unreported interrupted-crash* replay of effect-free actions); (ii) `ADR-010 §2` defines `reversible=True` for undoable `mutating` actions (as distinct from `side_effects='irreversible'`), used by **`11` shipped gate definitions across `9` files** including protected shared gate `tests/test_round3_release_gates.py`. |
| **`F11-3` (`T-06` / `AC-3`)** | `_authz_fingerprint_base` (`engine.py:5564-5587`) omits `retry_safe`, `idempotent`, and `reversible`; `AuthorizationRequest` (`authz.py:112-113`) defaults `idempotent=True, retry_safe=True` | **REPRODUCED** | Independently reproduced in `T-06` and `A11-R5-05a`. Changing an action from `(idempotent=False, retry_safe=False)` or `(idempotent=True, retry_safe=True)` after approval leaves `_authz_fingerprint` identical, allowing stale approval reuse across an execution-semantics change. **Include in Phase B (`0` blast radius on legitimate unchanged specs).** |
| **`F11-4` (`AC-5`)** | `ActionSpec.to_dict()` / `CapabilityRegistry.capabilities_summary()` (`registry.py:294-318, 542-550`) serializes resolved booleans without `*_declared` or `replay_declared` provenance | **REPRODUCED** | Independently reproduced in `A11-R5-05a`. Adding additive boolean keys `side_effects_declared`, `idempotent_declared`, `retry_safe_declared`, `reversible_declared`, and `replay_declared` to `ActionSpec.to_dict()` is backward-compatible (`ADR-061 D9` pattern). |
| **`A11-EXT-1` (`A11-R5-04a`)** | Omitted `side_effects` (`side_effects is UNDECLARED`) resolves to `'read_only'` (`registry.py:209-210`), making `is_mutating(spec) == False` while `side_effects_declared == False` | **REPRODUCED** (registration refusal deferred; retry/replay closed by `AC-R5-11-1`) | AST scan found `31` minimal `ActionSpec(...)` calls in `tests/` that omit `side_effects`. Under `AC-R5-11-1`, omitted `retry_safe` and `idempotent` resolve to `False` and `replay_declared` already requires `side_effects_declared`, so omitted-`side_effects` actions are never retried or crash-replayed. Hard registration refusal of omitted `side_effects` is deferred to avoid churning `31` unit-test stubs during frozen reliability remediation. |

---

### 4.2 Exact Test Execution Accounting on Frozen `5c505a413de867d485a53ad8d66da5bd097cb9c2`

Per Issue #78 §5 and Agent 1 §6.6, counts are reported **separately per suite and test SHA**, never pooled across SHAs. All three runs imported `arion` exclusively from a clean `/tmp` `git archive` of `5c505a413de867d485a53ad8d66da5bd097cb9c2` (`arion.__file__` prefix-attested).

#### Run 1 — Fresh-11 Canonical 13-Case Suite (`tests/independent/fresh-agent-11` @ `7bc4f8f438c88ae3fdf03ee8938d0c8c667c4691`)
- **Command:** `PYTHONPATH=/tmp/<archive_5c505a4> .venv/bin/python -m pytest tests/independent/fresh-agent-11 -p no:cacheprovider -o addopts= -v`
- **Source SHA:** `5c505a413de867d485a53ad8d66da5bd097cb9c2` · **Test SHA:** `7bc4f8f438c88ae3fdf03ee8938d0c8c667c4691`
- **Exit code:** `1` · **Collected:** `13` · **Passed:** `9` · **Failed:** `4` · **Skipped:** `0` · **XFailed:** `0`
- **Raw log:** `docs/coordination/agent-evidence/agent-11/round5-2026-12-06/pytest-frozen-5c505a4-fresh11-13cases.txt`
- **Exact failing node IDs (`4`, matching Fresh-11's report 1-for-1):**
  1. `tests/independent/fresh-agent-11/test_retry_safety_declaration_audit.py::test_minimal_actionspec_defaults_are_fail_closed` → **`FAIL`**
  2. `tests/independent/fresh-agent-11/test_retry_safety_declaration_audit.py::test_authz_fingerprint_sensitive_to_retry_safe` → **`FAIL`**
  3. `tests/independent/fresh-agent-11/test_retry_safety_runtime.py::test_string_retry_safe_false_causes_retry_of_mutation` → **`FAIL`**
  4. `tests/independent/fresh-agent-11/test_retry_safety_runtime.py::test_omitted_retry_safe_on_mutation_causes_retry` → **`FAIL`**
- **Exact passing node IDs (`9` controls):** `test_shipped_catalog_all_explicit_and_valid`, `test_string_retry_safe_false_is_refused`, `test_none_retry_safe_is_refused`, `test_case_mismatched_side_effects_is_refused`, `test_authz_fingerprint_sensitive_to_side_effects`, `test_capabilities_summary_exposes_retry_fields`, `test_plan_schema_forbids_model_setting_retry_fields`, `test_planstep_max_attempts_bounded`, `test_control_well_declared_mutation_is_attempted_once_with_recovery` → **`PASS`**.

#### Run 2 — Fresh-11 Phase A 18-Case Suite (`tests/independent/fresh-agent-11` @ `26df9db369e6f14897f662ef304e3b5e6c62c668`)
- **Command:** `PYTHONPATH=/tmp/<archive_5c505a4> .venv/bin/python -m pytest tests/independent/fresh-agent-11 -p no:cacheprovider -o addopts= -v`
- **Source SHA:** `5c505a413de867d485a53ad8d66da5bd097cb9c2` · **Test SHA:** `26df9db369e6f14897f662ef304e3b5e6c62c668`
- **Exit code:** `1` · **Collected:** `18` · **Passed:** `10` · **Failed:** `8` · **Skipped:** `0` · **XFailed:** `0`
- **Raw log:** `docs/coordination/agent-evidence/agent-11/round5-2026-12-06/pytest-frozen-5c505a4-fresh11-18cases.txt`
- **5 added Phase-A node IDs (`1` pass, `4` fail on `5c505a4`):**
  - `...::test_every_shipped_spec_is_internally_consistent` (positive control) → **`PASS`**
  - `...::test_retry_safe_with_idempotent_false_is_refused` → **`FAIL`** (valid defect: `idempotent=False, retry_safe=True` admitted)
  - `...::test_irreversible_with_retry_safe_true_is_refused` → **`FAIL`** (valid defect: `side_effects='irreversible', retry_safe=True` admitted)
  - `...::test_reversible_false_on_effect_free_action_is_refused` → **`FAIL`** (valid defect when `reversible=False` is **explicitly** declared)
  - `...::test_retry_safe_mutation_without_idempotence_is_refused` → **`FAIL`** (**NOTE (`L-18` bug in test body):** docstring says *"without idempotence"*, but line `198` passes `idempotent=True, retry_safe=True, side_effects='mutating'`, which is a **valid** ADR-010/ADR-064 declaration used by 5 shipped gates; Fresh-11 should change `idempotent=True` → `idempotent=False` or omit `idempotent` in Phase C!).

#### Run 3 — Agent 11 Round 5 Extended Audit Suite (`test_agent11_round5_retry_declaration_audit.py`)
- **Command:** `PYTHONPATH=/tmp/<archive_5c505a4> ARION_EXPECTED_TREE=/tmp/<archive_5c505a4> .venv/bin/python -m pytest tests/independent/agent-11/test_agent11_round5_retry_declaration_audit.py -p no:cacheprovider -o addopts= -v`
- **Source SHA:** `5c505a413de867d485a53ad8d66da5bd097cb9c2`
- **Exit code:** `1` · **Collected:** `10` · **Passed:** `6` (all positive controls) · **Failed:** `4` (all open-defect probes) · **Skipped:** `0` · **XFailed:** `0`
- **Raw log:** `docs/coordination/agent-evidence/agent-11/round5-2026-12-06/pytest-frozen-5c505a4-agent11-round5.txt`

| Pytest Node ID | Role | Result on `5c505a4` | What It Proves |
| --- | --- | --- | --- |
| `test_a11_r5_01_control_shipped_catalog_provenance_and_resource_exclusion` | Positive control | **`PASS`** | All `8` built-in `ActionSpec`s have `side_effects_declared=True`, `idempotent_declared=True`, `retry_safe_declared=True`; `arion/resource` is absent (`0` files). |
| `test_a11_r5_02b_control_explicit_retry_false_blocks_verification_retry` | Positive control | **`PASS`** | Explicit `retry_safe=False` stops after `1` attempt when `append_verified` fails, sets `step.outcome == 'in_doubt'`, and creates `1` recovery record. |
| `test_a11_r5_02a_defect_omitted_retry_safe_retries_on_verification_failure` | Defect probe (`engine.py:5964`) | **`FAIL`** (defect reproduced) | With omitted `retry_safe`, verification-failure loop (`:5964`, distinct from `:5899`) executes append **`2x`** (`notes.txt == 'hello world world'`). |
| `test_a11_r5_03b_control_explicit_retry_false_max_attempts_1_fences_goal` | Positive control | **`PASS`** | With `max_attempts=1` and explicit `retry_safe=False`, failure sets `outcome == 'in_doubt'`, writes `1` recovery record, and fences subsequent `run_goal()`. |
| `test_a11_r5_03a_defect_omitted_retry_safe_max_attempts_1_skips_recovery_and_replans` | Defect probe (`engine.py:5782, 6005, 6034`) | **`FAIL`** (defect reproduced) | Even with `max_attempts=1` (`:5899` never reached), omitted `retry_safe` yields `outcome == 'failed'` and `0` recovery records instead of `in_doubt`. |
| `test_a11_r5_04b_control_explicit_mutating_is_classified_mutating` | Positive control | **`PASS`** | Explicit `side_effects='mutating'` sets `side_effects_declared=True` and `is_mutating(spec) == True`. |
| `test_a11_r5_04a_defect_omitted_side_effects_treated_as_non_mutating_read_only` | Defect probe (`registry.py:210`) | **`FAIL`** (defect reproduced) | Omitted `side_effects` leaves `side_effects_declared=False` yet resolves `spec.side_effects == 'read_only'` (`is_mutating(spec) == False`). |
| `test_a11_r5_05b_control_fingerprint_binds_risk_and_side_effects` | Positive control | **`PASS`** | `_authz_fingerprint` changes when `risk` (`low -> high`) changes. |
| `test_a11_r5_05a_defect_fingerprint_and_to_dict_drop_idempotent_reversible_and_provenance` | Defect probe (`engine.py:5564`, `registry.py:294`) | **`FAIL`** (defect reproduced) | `_authz_fingerprint` is invariant across `(idempotent=True, retry_safe=True)` → `(False, False)`; `to_dict()` omits `retry_safe_declared`; `reversible_declared` absent. |
| `test_a11_r5_06_control_adr064_idempotent_mutation_and_r3_g06_registration` | Positive control (`ADR-064` + `R3-G06`) | **`PASS`** | Confirms `5c505a4` registers `(side_effects='mutating', reversible=True, idempotent=True, retry_safe=True)` (`replay_declared=False`) AND registers `R3-G06`-style partial read-only specs (`replay_declared=False`). |

---

## 5. Complete Engine Call-Site & Repository Blast-Radius Audit on `5c505a4`

### 5.1 All `retry_safe` Consumers in `5c505a4:arion/orchestration/engine.py`

Why patching `engine.py:5899` alone (`Fresh-11 AC-1`) is **architecturally incomplete**:

| `engine.py` Line | Current Code on `5c505a4` | Failure When `ActionSpec` Resolves Omitted `retry_safe -> True` | Fixed Automatically If `ActionSpec` Resolves Omitted `retry_safe -> False` (`AC-R5-11-1`)? |
| --- | --- | --- | --- |
| `:887` | `if getattr(spec, "retry_safe", False): continue` | `_unfinished_mutating_dispatches` skips mutating step with omitted `retry_safe` | **YES** (`spec.retry_safe` is `False`) |
| `:1814` | `retry_safe=spec.retry_safe` (`_build_authz_request`) | Sends `retry_safe=True` into `AuthorizationRequest` for undeclared action | **YES** (`False`) |
| `:5737` | `if not getattr(spec, "retry_safe", False):` | Skips pre-execution recovery-store availability check (`ADR-064`) | **YES** (`not False` is `True`) |
| `:5782` | `if mutating and not spec.retry_safe:` | Skips durable F10 pre-dispatch `MutationIntent` journal row | **YES** |
| `:5899` | `if step.attempts >= step.max_attempts or not spec.retry_safe:` | Retries mid-run `CapabilityError` and duplicates external mutation (`R-03`) | **YES** |
| `:5912, :5927` | `in_doubt = mutating and not spec.retry_safe` / `if not spec.retry_safe:` | Marks failed mutation `FAILED` instead of `IN_DOUBT` | **YES** |
| `:5964` | `if step.attempts < step.max_attempts and spec.retry_safe:` | Retries mid-run verification failure and duplicates external mutation (`A11-R5-02a`) | **YES** |
| `:5978` | `in_doubt = mutating and not spec.retry_safe` | Marks verification-failed mutation `FAILED` instead of `IN_DOUBT` | **YES** |
| `:6005, :6034` | `recovery_needed = mutating and not spec.retry_safe and ...` | Emits `0` `mutation.requires_recovery` / `RecoveryRecord` rows (`A11-R5-03a`), enabling replan duplication | **YES** |

### 5.2 Empirical Blast-Radius Scan Across All `116` `ActionSpec(...)` Calls on `5c505a4`

AST scan (`round5-phase-a-summary.json`) + disposable `/tmp` pytest verification across all **`64` test files (`976` tests)** mentioning `ActionSpec`:

1. **Built-in capabilities (`arion/**`):** `8` `ActionSpec` calls (`0` omit `side_effects`, `0` omit `idempotent`, `0` omit `retry_safe`; `2` omit `reversible` on `git.log` and `git.branches`, which are `read_only`).
2. **Test suite (`tests/**`):** `108` `ActionSpec` calls (`60` omit `retry_safe`, `73` omit `idempotent`, `74` omit `reversible`, `31` omit `side_effects`, `67` are `read_only` omitting `reversible`).
3. **Measured blast radius of `AC-R5-11-1` (omitted `idempotent/retry_safe/reversible -> False`):**
   - **`972 / 976` tests PASS untouched**, including **`100%` of Agent 1 §6.3 protected shared gate files** (`tests/test_round3_coordination_gates.py`, `tests/test_round3_release_gates.py`, `tests/test_canonical_outcome_contract.py`, `tests/test_issue18_audit_regressions.py`, `tests/test_f10_crash_recovery_verification.py`, `tests/test_f10_child_import_attestation.py`).
   - **Only `2` non-shared test fixtures (`4` test cases) fail**, both because those fixtures explicitly test retry/default behavior while omitting kwargs:
     1. `tests/test_semantics.py:44, 130` (`FlakyCapability` omits `idempotent` & `reversible`, and `test_capability_metadata_available_to_engine` asserts the old permissive `True` defaults).
     2. `tests/test_round21_outcome_truth.py:914` (`class Flaky` `probe.flaky` omits `retry_safe=True, idempotent=True` while `test_c10_*` asserts `2` retry attempts).
4. **Measured blast radius of Fresh-11's rejected `L-18` clauses (DO NOT ADOPT):**
   - Refusing `(side_effects='mutating', idempotent=True, retry_safe=True)` breaks **`5` shipped gate definitions** (`tests/test_round3_release_gates.py:788, 1258` **[Agent 1 §6.3 protected shared gate]**, `tests/test_mutation_crash_integrity.py:121`, `tests/test_mutation_recovery_invariant.py:72`, `tests/test_verification_engine_authority.py:68`).
   - Refusing `(side_effects='mutating', reversible=True)` breaks **`11` shipped gate definitions across `9` files** (`tests/test_approval.py:38`, `tests/test_authz_resource_set.py:24`, `tests/test_boundary_every_resource.py:34, 145`, `tests/test_mutation_crash_integrity.py:121`, `tests/test_mutation_recovery_invariant.py:72`, `tests/test_resource_views.py:22`, `tests/test_round3_release_gates.py:788, 1258`, `tests/test_task_lifecycle_fencing.py:96`, `tests/test_verification_engine_authority.py:68`).

---

## 6. Minimal, Unambiguous Phase B Acceptance Criteria for Agent 6 (and Phase C Revalidation Criteria)

In accordance with Issue #78 §3–§4 and Agent 1's canonical ownership record (`PR #63 §6`), **Agent 6 is the sole production writer** on a new remediation branch from `5c505a413de867d485a53ad8d66da5bd097cb9c2`. Agent 11 specifies the following **5 minimal Phase B acceptance criteria (`AC-R5-11-1` .. `AC-R5-11-5`)**:

### Phase B Acceptance Criteria (for Agent 6)

- **`AC-R5-11-1` — Fail-closed resolution of omitted `ActionSpec` execution-semantics booleans (`arion/capabilities/registry.py`, `DISPATCH-2`):**
  1. Change `ActionSpec.reversible` default from `True` to `UNDECLARED` (`# type: ignore[assignment]`) and add `reversible_declared: bool = field(init=False, default=False, compare=False, repr=False)`.
  2. In `ActionSpec.__post_init__`, set `self.reversible_declared = self.reversible is not UNDECLARED`, and resolve omitted booleans **fail-closed**:
     - `if self.idempotent is UNDECLARED: self.idempotent = False`
     - `if self.retry_safe is UNDECLARED: self.retry_safe = False`
     - `if self.reversible is UNDECLARED: self.reversible = False`
     *(Keep `if self.side_effects is UNDECLARED: self.side_effects = "read_only"` with `self.side_effects_declared == False` so `R3-G06` and minimal read-only unit stubs continue to register while `replay_declared`, `retry_safe`, and `idempotent` are all `False`; built-in `git.log` and `git.branches` in `arion/capabilities/git.py` may explicitly set `reversible=True` for catalog clarity.)*
  3. **Effect across `engine.py`:** Every `spec.retry_safe` consumer (`engine.py:887, 1814, 5737, 5782, 5899, 5912, 5927, 5964, 5978, 6005, 6034`) now treats an omitted `retry_safe` as `False` (at-most-once execution, F10 `MutationIntent` journaled, `IN_DOUBT` + `RecoveryRecord` created on failure), while preserving `ADR-010 §3` / `engine.py:3369` reported-failure retries when **both** `retry_safe=True` and `idempotent=True` were explicitly declared (`test_round3_release_gates.py:788`). Additionally, at `engine.py:5899` and `engine.py:5964`, guard retry on explicit declaration (`can_retry = bool(spec.retry_safe_declared and spec.idempotent_declared and spec.retry_safe and spec.idempotent)`) as defense-in-depth against any `ActionSpec` mutated post-init.

- **`AC-R5-11-2` — Cross-field consistency validation at registration (`arion/capabilities/registry.py::validate_action_declaration`):**
  Enforce the following 4 ADR-006 / ADR-010 / ADR-064 invariants (raising `ActionDeclarationError` before registry insertion):
  1. `if spec.retry_safe and not spec.idempotent:` → raise `ActionDeclarationError` (an action that is not idempotent cannot be automatically retried).
  2. `if spec.side_effects == "irreversible" and spec.retry_safe:` → raise `ActionDeclarationError`.
  3. `if spec.side_effects == "irreversible" and spec.reversible:` → raise `ActionDeclarationError`.
  4. `if spec.side_effects_declared and spec.side_effects in ("none", "read_only") and spec.reversible_declared and not spec.reversible:` → raise `ActionDeclarationError` (**must** check `spec.reversible_declared` so omitting `reversible` on a `read_only` action — e.g. `R3-G06` — remains valid!).
  *(Explicitly **do NOT** reject `(side_effects="mutating", idempotent=True, retry_safe=True)` or `(side_effects="mutating", reversible=True)` — both are normative ADR-010/ADR-064 contracts required by shipped release gates.)*

- **`AC-R5-11-3` — Bind execution-semantics metadata into approval fingerprints & fail-closed `AuthorizationRequest` defaults (`arion/orchestration/authz.py`, `arion/orchestration/engine.py`):**
  1. In `AuthorizationRequest` (`arion/orchestration/authz.py:112-113`), add `reversible: bool = False` and change defaults of `idempotent` and `retry_safe` from `True` to `False`.
  2. In `ArionEngine._build_authz_request` (`arion/orchestration/engine.py:1801`), pass `reversible=spec.reversible` alongside `idempotent=spec.idempotent` and `retry_safe=spec.retry_safe`.
  3. In `ArionEngine._authz_fingerprint_base` (`arion/orchestration/engine.py:5564`), include `"reversible": bool(getattr(request, "reversible", False))`, `"idempotent": bool(request.idempotent)`, and `"retry_safe": bool(request.retry_safe)` (plus `"retry_safe_declared": bool(spec.retry_safe_declared)` when `spec` is resolved at `:5575`) so any post-approval change to retry/idempotency/reversibility invalidates stale approvals and forces fresh authorization (`T-06`).

- **`AC-R5-11-4` — Preserve declaration provenance in `ActionSpec.to_dict()` / `capabilities_summary()` (`arion/capabilities/registry.py:294`):**
  Add additive boolean keys `"side_effects_declared"`, `"idempotent_declared"`, `"retry_safe_declared"`, `"reversible_declared"`, and `"replay_declared"` to `ActionSpec.to_dict()` so planner/CLI consumers never conflate defaulted values with explicit author declarations.

- **`AC-R5-11-5` — Exact non-shared test updates (`0` Agent 1 §6.3 shared-gate edits required):**
  Update only the two non-shared test fixtures identified in §5.2 (coordinated with Agent 29 per Issue #78 §2):
  1. `tests/test_semantics.py:44, 130` (`FlakyCapability`: pass `idempotent=retry_safe, reversible=True`, and add an assertion in `test_capability_metadata_available_to_engine` verifying minimal `ActionSpec` defaults are fail-closed `False`).
  2. `tests/test_round21_outcome_truth.py:914` (`Flaky`: pass explicit `idempotent=True, retry_safe=True` on `probe.flaky`, which specifically tests 2-attempt flaky retry).

### Phase C Revalidation Criteria (for Fresh-11 & Agent 11 on the Next Designated Candidate SHA)

Once Agent 6 lands `AC-R5-11-1 .. AC-R5-11-5` and Agent 1 designates a single new immutable candidate SHA for Phase C:
1. **Fresh-11 suite (`PR #69`):**
   - Update `test_retry_safety_declaration_audit.py::test_retry_safe_mutation_without_idempotence_is_refused` (`line 198`) from `idempotent=True` to `idempotent=False` (or omitted `idempotent`) so the test body matches its own name/docstring (`L-18` resolution), and update `test_retry_safety_runtime.py::test_string_retry_safe_false_causes_retry_of_mutation` per Fresh-11 `L-20` to accept `ActionDeclarationError` at `registry.register(cap)` as valid pre-execution refusal (`cap.calls == 0`).
   - All **18 / 18** Fresh-11 tests must **`PASS`** (`0` failed, `0` skipped, `0` xfailed) on a clean `/tmp` archive of the new immutable candidate SHA.
2. **Agent 11 Round 5 suite (`test_agent11_round5_retry_declaration_audit.py`):**
   - All positive controls (`01`, `02b`, `03b`, `04b`, `05b`, `06`) and all remediated defect assertions (`02a` verification-failure no-retry + `in_doubt`, `03a` `max_attempts=1` `in_doubt` + recovery record, `05a` fingerprint sensitivity + `to_dict()` provenance) must **`PASS`** on the new immutable candidate SHA (`04a` remains a documented observation unless omitted `side_effects` is also changed).
3. **Protected shared gates (`Agent 1 §6.3`) & shipped catalog:**
   - `tests/test_round3_coordination_gates.py` (`R3-G06`), `tests/test_round3_release_gates.py`, `tests/test_mutation_crash_integrity.py`, `tests/test_f10_crash_recovery_verification.py`, `tests/test_semantics.py`, and `tests/test_round21_outcome_truth.py` must **`PASS`** (`0` failures) on the new SHA, and `arion/resource` must remain **`0` files** on the reliability candidate.

---

## 7. Evidence Artifacts Committed in This Turn

All artifacts are committed on `arena/9ec54f5d-arion` (published via open, unmerged PR #56):
- Report: `docs/coordination/agent-reports/agent-11-round5-issue78-retry-declaration-audit.md`
- Runner: `docs/coordination/agent-evidence/agent-11/round5-2026-12-06/run_round5_phase_a_audit.py`
- Pytest suite: `docs/coordination/agent-evidence/agent-11/round5-2026-12-06/test_agent11_round5_retry_declaration_audit.py`
- Structured JSON summary: `docs/coordination/agent-evidence/agent-11/round5-2026-12-06/round5-phase-a-summary.json`
- Verbatim pytest outputs on frozen `5c505a413de867d485a53ad8d66da5bd097cb9c2`:
  - `docs/coordination/agent-evidence/agent-11/round5-2026-12-06/pytest-frozen-5c505a4-fresh11-13cases.txt`
  - `docs/coordination/agent-evidence/agent-11/round5-2026-12-06/pytest-frozen-5c505a4-fresh11-18cases.txt`
  - `docs/coordination/agent-evidence/agent-11/round5-2026-12-06/pytest-frozen-5c505a4-agent11-round5.txt`
- Registry addendum: `docs/coordination/agent-evidence/agent-11/registry-entry-issue32.md`
