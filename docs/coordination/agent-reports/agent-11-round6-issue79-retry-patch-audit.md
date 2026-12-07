# Agent 11 — Round 6 / Issue #79 Retry-Safety Patch & Replay-Boundary Audit (`2026-12-07`)

- **Tracking Issue:** `#79` (*December 7 Work Orders: Remediate P0 Replay/Falsification Blockers and Re-Verify on One Candidate Branch*, Round 6 / Issue `#78` Phase B continuation)
- **Workstream:** **P0 — Stop completed external effects replaying after restart or replan** (Agents `6, 3, 10, 11, 23, 25`)
- **Reporting Agent / PR / Branch:** Agent 11 (`Resource Governor & Retry-Safety Declaration Auditor`) — PR `#56`, branch `arena/9ec54f5d-arion` (branched from `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`)
- **Overall Release Posture:** **`HOLD — NOT RELEASE READY`**
- **Canonical Round 6 Remediation Ref Verdict:** **`NOT RUN`** — `origin/candidate/reliability-2026-12-05` remains frozen at `5c505a413de867d485a53ad8d66da5bd097cb9c2` (`tree 5410763bd0b46dab426bc28cceed0862cefd1d25`); Agent 1 has not yet published a verified Round 6 remediation descendant ref.
- **Agent 6 Scoped Proposal (`958511d37117dbfac5761b2165d9e03073e31ac6`, `PROPOSAL ONLY`) Verdict:** **`FAIL` (partial remediation — `4` intra-step/journal/fencing/fingerprint defects `R6-A11-01 .. R6-A11-04` remain open, plus cross-task replan replay boundary `R6-A11-05`)**
- **Resource Governor (`arion/resource/**`) Verdict:** **`DEFER` preserved (`0` `arion/resource/**` files in `5c505a4` and `958511d`; `172/172` isolated compatibility tests `PASS` when overlaid onto `958511d`)**
- **Execution Environment:** **Local sandbox only** (`Linux x86_64`, `.venv/bin/python` `Python 3.11.2`, `pytest 9.2.0`, `pluggy 1.7.0`) — **NOT GitHub Actions**. Every pytest invocation below ran in a separate `/tmp` `git archive` extraction per source SHA with `ARION_EXPECT_ROOT` / `ARION_EXPECT_SHA` import attestation; no results are pooled across SHAs.

---

## 1. Lineage, Clone Completeness & Permitted Ownership (`Issue #79 §§4, 5`)

| Field | Value |
|---|---|
| `git rev-parse --is-shallow-repository` | `false` (full clone; reachability counts verified after `git fetch --unshallow`) |
| `origin/main` | `77dad38ed05e4992a471f86c205a626e96ab81a0` |
| Frozen baseline `origin/candidate/reliability-2026-12-05` | `5c505a413de867d485a53ad8d66da5bd097cb9c2` (`tree 5410763bd0b46dab426bc28cceed0862cefd1d25`, `arion/` `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709`, `tests/` `bba9a3b9de9310f3cd79cc826ae6cd0d73ce9335`, `61` ahead / `13` behind `origin/main`) |
| Agent 6 scoped patch proposal (PR `#62` branch `arena/a1e3859d-arion`) | `958511d37117dbfac5761b2165d9e03073e31ac6` (`tree f4d65477b36204362df01b11101303a3cfd1886e`, `arion/` `c8a503ce6be44bc1a4603026fb60a22c73d4a4c0`, `tests/` `c30187e6a89daa30387f33fcf58b60ad53a8e13f`) |
| `958511d` parent / merge-base with `5c505a4` | Direct single-parent child of `5c505a413de867d485a53ad8d66da5bd097cb9c2` (`merge-base == 5c505a413de867d485a53ad8d66da5bd097cb9c2`, `0 behind / 1 ahead`; `merge-base` with `origin/main` `== 77dad38ed05e4992a471f86c205a626e96ab81a0`) |
| Files changed in `5c505a4..958511d` (`3` files) | `arion/capabilities/registry.py`, `arion/orchestration/engine.py`, `tests/test_round5_retry_declaration_gates.py` (`0` files in `arion/resource/**`, `0` edits to existing shared gate files) |
| Cross-verified independent suites | Fresh-11 PR `#69` @ `26df9db369e6f14897f662ef304e3b5e6c62c668` (`tests/independent/fresh-agent-11`, `18` nodes); Agent 11 R5 (`round5-2026-12-06/test_agent11_round5_retry_declaration_audit.py`, `10` nodes); Agent 11 R6 (`round6-2026-12-07/test_agent11_round6_issue79_retry_patch_audit.py`, `10` nodes); Agent 25 PR `#50` (`arena/cfefba98-arion`) & Agent 23 PR `#35` replay boundary |
| Agent 11 ownership & non-interference check | **Strictly honored:** `0` edits to `arion/**`, `0` edits to `tests/**`, `0` edits to `arion/resource/**`. All committed Round 6 files on `arena/9ec54f5d-arion` live under `docs/coordination/agent-reports/` and `docs/coordination/agent-evidence/agent-11/`. |

---

## 2. Site-by-Site Audit of Declaration & Engine Retry Decisions on `958511d37117dbfac5761b2165d9e03073e31ac6` (`Issue #79 §2`)

| Decision Surface | Behavior on Frozen `5c505a4` | Behavior on Proposal `958511d` | Round 6 Verdict & Exact Code Location |
|---|---|---|---|
| **1. Shipped built-in capability catalog (`8` `ActionSpec`s)** | `filesystem.read:read`, `http.get:get`, `shell.exec:exec`, `sqlite.query:query` omitted `idempotent`/`retry_safe` (`4/8` implicit). | All `8/8` built-in `ActionSpec`s explicitly declare `side_effects`, `reversible`, `idempotent`, and `retry_safe`; `shell.exec:exec` declares `idempotent=False, retry_safe=False`. | **`PASS`** (`arion/capabilities/{filesystem,http,shell,sqlite}.py` + `registry.py:is_declared_retry_safe`). |
| **2. Bare `ActionSpec(name, description, required_scope)` & non-mutating reads** | `side_effects="read_only"`, `reversible=True`, `idempotent=True`, `retry_safe=True`; retried in `_execute_attempts`. | `ActionSpec` dataclass defaults remain `idempotent=True, retry_safe=True, reversible=True` (via `_UNSET` sentinel); `engine.py:5793` sets `retry_ok = spec.retry_safe if not mutating else is_declared_retry_safe(spec)`, so **both bare/undeclared reads AND explicitly non-idempotent reads (`idempotent=False, retry_safe=True`) still retry (`2x`)**! | **`FAIL` (`R6-A11-03`)** — `engine.py:5793` ignores `spec.idempotent` on non-mutating actions and `validate_action_declaration` (`registry.py:342`) still accepts `(idempotent=False, retry_safe=True)` and `(side_effects='read_only', reversible=False)`. Note also `test_round5_retry_declaration_gates.py:393` currently pins undeclared read retry, directly contradicting Fresh-11 `test_minimal_actionspec_defaults_are_fail_closed` (`AC-R5-11-1`). |
| **3. Intra-step `CapabilityError`, `TimeoutError`, unexpected `Exception`, and verification-failure retries** | `retry_ok = spec.retry_safe` (`True` when omitted) retried undeclared mutations across all `8` sites (`:5793..6052`), including post-effect verification failure (`:6052`). | `retry_ok` at `:5793` uses `is_declared_retry_safe(spec)` for `mutating=True`, gating all `8` sites (`:5802, :5889, :5912, :5935, :5957, :5995, :6019, :6052`), **including verification-failure retry (`:6052`)**. | **`PASS` for mutating actions; `FAIL` for non-mutating `idempotent=False` (`R6-A11-03`)** — if a `read_only` capability consumes a one-time token/cursor (`idempotent=False, retry_safe=True`) or fails verification, `:5793`/`:6052` still executes a second attempt (`2x`). |
| **4. Journal-before-effect (`_persist_mutation_intent`)** | `engine.py:5802` checked `if mutating and not retry_ok:`, skipping `MutationIntent` journaling whenever `retry_safe` was omitted (`retry_ok=True`)! | Because `retry_ok` at `:5793` is now `False` for undeclared or `(retry_safe=True, idempotent=False)` mutating actions, `:5802-5810` **does** persist an `INTENT_IN_FLIGHT` row before `capability.execute(...)`. | **Write-side `PASS`, read-side `FAIL` (`R6-A11-01`)** — `:5810` writes the `INTENT_IN_FLIGHT` row, **but `:888` refuses to read it back on crash/restart!** |
| **5. In-doubt / crash / restart recovery (`_replay_unsafe_unfinished`, `_in_doubt_steps`, `_fence_task_on_in_doubt_mutation`, and post-mutation `save_task` `finally:`)** | Read raw `getattr(spec, "retry_safe", False)` at `:888` and `:5747`. | **UNFIXED AT BOTH `:888` AND `:5747`!** `engine.py:888` (`_replay_unsafe_unfinished`) still executes `if getattr(spec, "retry_safe", False): continue` (`True` when `retry_safe` is omitted or `retry_safe=True, idempotent=False`!). Thus `_in_doubt_steps(task)` (`:904`) returns `[]` even when an open `INTENT_IN_FLIGHT` row exists in `mutation_intents`, and unreadable-journal fail-closed fencing (`:965`) is bypassed. Likewise `engine.py:5747` (`_execute_step` `finally:`) still checks `if not getattr(spec, "retry_safe", False):`, recording **`0` `RecoveryRecord`s** if `storage.save_task(task)` fails after the external mutation already ran! | **`FAIL` (`R6-A11-01` at `engine.py:888`; `R6-A11-02` at `engine.py:5747`)**. *Why Agent 6's `:463` test missed `:888`:* `test_crash_after_intent_fences_undeclared_mutation_on_restart` injected its crash on `mutation.attempted`, and `_in_doubt_steps` settled that via the audit-event scan **before** needing `_replay_unsafe_unfinished`; crashing between `_persist_mutation_intent` (`:5810`) and `mutation.attempted` (`:5816`) exposes `:888` immediately (`test_r6_a11_01a`). |
| **6. Approval-fingerprint binding (`_authz_fingerprint_base` & `AuthorizationRequest`)** | Hashed `risk` + `side_effects` only; omitted `idempotent`, `retry_safe`, `reversible`, and declaration provenance. | `engine.py:5576-5589` adds resolved `idempotent`, `retry_safe`, and `reversible`, **but omits `idempotent_declared`, `retry_safe_declared`, `reversible_declared`, and `is_declared_retry_safe(spec)`**! Because omitted fields resolve to `True`, a mutating action with omitted `retry_safe`/`idempotent` (`is_declared_retry_safe=False`, at-most-once + fenced) hashes to the **exact same fingerprint** as explicit `idempotent=True, retry_safe=True` (`is_declared_retry_safe=True`, unjournaled multi-attempt retry), allowing a **stale approval to authorize execution across a runtime retry-semantics upgrade**! Also `AuthorizationRequest` (`authz.py:112-113`) still defaults `idempotent=True, retry_safe=True` and lacks `reversible`, and `ActionSpec`/`to_dict()` lack `reversible_declared` and `replay_declared`. | **`FAIL` (`R6-A11-04`)** — reproduced end-to-end in `test_r6_a11_04a_defect_omitted_to_explicit_true_reuses_stale_approval` (`cap.calls == 1` instead of `0`). |
| **7. Explicit `retry_safe=True, idempotent=True` mutation controls (`ADR-064`) & non-mutating registration controls (`R3-G06`)** | Passed (`test_round3_release_gates.py`, `test_mutation_crash_integrity.py`). | Explicit `ActionSpec(..., side_effects="mutating", reversible=True, idempotent=True, retry_safe=True)` retries transient failure once (`calls == 2`) and succeeds (`test_r6_a11_03b`); minimal `ActionSpec(name, description, required_scope)` registers cleanly (`R3-G06`). | **`PASS`** — preserved both in `958511d` and under the surgical fix in §5 below. |
| **8. Cross-task replan replay boundary (Agent 25 PR `#50` / Agent 23 PR `#35`)** | Completed Step 0 (`filesystem.append`) replayed in Task #2 when Step 1 failed and replanned. | **Still replays (`notes.txt == 'hello world world'`, `2` external appends)** even with `FilesystemAppendCapability` explicitly declaring `side_effects='mutating', reversible=False, idempotent=False, retry_safe=False` (`test_r6_a11_05a`). | **`FAIL` / EXPECTED ARCHITECTURAL BOUNDARY (`R6-A11-05`)** — `958511d` is an intra-step retry/declaration patch only; closing cross-task replan replay requires Agent 6's goal-level completed-mutation ledger / replan step-skip or fence remediation audited with Agents `23` and `25`. |

---

## 3. Explicit Evaluation of `AC-R5-11-1 .. AC-R5-11-5` (`Issue #79 §2`)

| Criterion | Requirement Summary | Status on Frozen `5c505a4` | Status on Proposal `958511d` | Remaining Gap on `958511d` |
|---|---|---|---|---|
| **`AC-R5-11-1`** | Omitted `ActionSpec` retry fields (`idempotent`, `retry_safe`, `reversible`) fail closed (`False` / undeclared-not-retry-safe) without breaking `R3-G06` minimal registration; provenance (`idempotent_declared`, `retry_safe_declared`, `reversible_declared`) preserved on `ActionSpec` and `to_dict()`. | `FAIL` | **`FAIL` (partial)** | `idempotent_declared` and `retry_safe_declared` were added, **but** `ActionSpec(...)` omitted defaults still materialize as `True`, `reversible_declared` / `replay_declared` are missing from `ActionSpec` and `to_dict()`, and `engine.py:5793` still retries undeclared `read_only` actions. |
| **`AC-R5-11-2`** | Reject contradictory declarations (`retry_safe=True` + `idempotent=False`; `side_effects='irreversible'` + `reversible=True`; `side_effects in ('none','read_only')` + `reversible=False`) at `validate_action_declaration`, without overbroad registration bans on minimal `ActionSpec`s. | `FAIL` | **`FAIL`** | `validate_action_declaration` (`registry.py:342`) still enforces only enum membership (`RISK_LEVELS`, `SIDE_EFFECTS`) and `isinstance(..., bool)`; all explicit contradictions above still register and execute (`test_r6_a11_03a` + `4` Fresh-11 audit tests). |
| **`AC-R5-11-3`** | Every engine retry, mutation-intent journal, crash/in-doubt scan, unreadable-journal fence, and post-mutation persistence-loss recovery gate must consult one fail-closed helper (`is_declared_retry_safe(spec)`), while keeping explicit `idempotent=True, retry_safe=True` controls green. | `FAIL` | **`FAIL` (partial)** | `_execute_attempts` (`:5793..6052`) was updated for `mutating=True`, **but `engine.py:888` (`_replay_unsafe_unfinished`), `engine.py:5747` (`_execute_step` `finally:`), and `engine.py:5793` (`not mutating` branch) were missed** (`R6-A11-01`, `R6-A11-02`, `R6-A11-03`). |
| **`AC-R5-11-4`** | All `8` shipped built-in `ActionSpec`s explicitly declare `side_effects`, `reversible`, `idempotent`, and `retry_safe`; `arion/resource/**` remains `DEFER` (`0` files / `0` runtime hooks). | `FAIL` (`4/8` implicit) | **`PASS`** | All `8/8` built-in `ActionSpec`s are explicit and `arion/resource/**` remains completely absent (`0` files). |
| **`AC-R5-11-5`** | `_authz_fingerprint_base` and `AuthorizationRequest` bind `risk`, `side_effects`, `reversible`, `idempotent`, `retry_safe`, **and** declaration provenance (`*_declared` / `is_declared_retry_safe`) so no stored approval survives any retry-posture transition. | `FAIL` | **`FAIL` (partial)** | Resolved booleans were added to `_authz_fingerprint_base`, **but provenance (`*_declared` / `is_declared_retry_safe`) is omitted**, causing an `omitted -> explicit True` collision (`R6-A11-04`), and `AuthorizationRequest` still lacks `reversible` and defaults `idempotent=True, retry_safe=True`. |

---

## 4. Exact Three Non-Shared Test Compatibility Updates & Surgical Remediation Diff for Agent 6 (`Issue #79 §2`)

### 4.1 Why Over-Broad Validation Fails `58` Tests vs Why Explicit-Contradiction + Fail-Closed Defaults Touch Only `3` Non-Shared Test Files

During `/tmp` root-cause isolation on `958511d`, we verified why naive registration bans cause collateral test breakage and how to eliminate it completely:
1. If `ActionSpec` defaults flip `reversible=False` **and** `validate_action_declaration` rejects *undeclared* `(side_effects='read_only', reversible=False)`, then every minimal `ActionSpec(name=..., description=..., required_scope=...)` in `R3-G06` (`test_round3_release_gates.py:424`), `test_capabilities.py`, and 10 other suites fails at registration (`58` failed nodes across `12` test files).
2. Instead, tracking `reversible_declared` alongside `idempotent_declared` and `retry_safe_declared` allows:
   - **Fail-closed defaults (`AC-R5-11-1`):** `idempotent` -> `False` when omitted; `retry_safe` -> `False` when omitted; `reversible` -> `False` when omitted (all `*_declared == False`, so minimal `ActionSpec(name, description, required_scope)` still registers cleanly for `R3-G06`!).
   - **Explicit-contradiction validation (`AC-R5-11-2`):** reject at `validate_action_declaration` iff:
     - `spec.retry_safe and not spec.idempotent` (catches both `(idempotent=False, retry_safe=True)` and `(retry_safe=True)` with omitted `idempotent`, plus Fresh-11's `(side_effects='irreversible', reversible=False, idempotent=False, retry_safe=True)`, while preserving `test_irreversible_mutation_locking.py:138`'s explicit `idempotent=True, retry_safe=True` synthetic probe!);
     - `spec.side_effects == "irreversible" and spec.reversible_declared and spec.reversible is True`;
     - `spec.side_effects in ("none", "read_only") and spec.reversible_declared and spec.reversible is False`.
   - **Unified engine predicate (`AC-R5-11-3` & `AC-R5-11-5`):**
     - `is_declared_retry_safe(spec)` requires `isinstance(..., bool)` + `spec.retry_safe_declared and spec.idempotent_declared and spec.retry_safe and spec.idempotent`;
     - `engine.py:888` (`_replay_unsafe_unfinished`): `if is_declared_retry_safe(spec): continue`;
     - `engine.py:5747` (`_execute_step` `finally:`): `if not is_declared_retry_safe(spec):`;
     - `engine.py:5793` (`_execute_attempts`): `retry_ok = is_declared_retry_safe(spec)` (applies uniformly to both mutating and non-mutating actions — Note: Agent 6 will also update its own proposal-only test `test_round5_retry_declaration_gates.py:393` `test_undeclared_read_remains_retry_safe` if `AC-R5-11-1` fail-closed defaults are adopted);
     - `engine.py:5576-5589` (`_authz_fingerprint_base`): include `"idempotent_declared"`, `"retry_safe_declared"`, `"reversible_declared"`, and `"declared_retry_safe": is_declared_retry_safe(action_spec)`.

### 4.2 Exact Three Non-Shared Test Files Requiring Compatibility Updates (`0` Shared Gate Edits)

With the surgical remediation above applied in an isolated `/tmp` copy of `958511d` (**never** in the workspace), **zero shared release/coordination gate files (`Issue #78 §6.3`) require any edit**, and **only these exact three non-shared test files (`13` test nodes total)** require explicit declaration updates because their synthetic test helpers previously relied on omitted `idempotent=True` / `retry_safe=True`:

1. **`tests/test_irreversible_mutation_locking.py:80`** (`9` impacted nodes in `_spec()` helper):
   - Change `_spec(name, *, side_effects="irreversible", retry_safe=False, ...)` to pass explicit `reversible=(side_effects in ("none", "read_only")), idempotent=bool(retry_safe), retry_safe=retry_safe`.
2. **`tests/test_round21_outcome_truth.py:914`** (`3` impacted nodes in `Flaky` capability `probe.flaky`):
   - Add explicit `reversible=True, idempotent=True, retry_safe=True` to `ActionSpec("run", "flaky", "probe:read", ...)`, since those 3 tests specifically exercise multi-attempt `probe.flaky` retry outcome accounting.
3. **`tests/test_semantics.py:44,130`** (`1` impacted node `test_retry_respects_retry_safe_false` + positive `FlakyCapability` pair):
   - Add explicit `reversible=True, idempotent=retry_safe, retry_safe=retry_safe` to `FlakyCapability`'s `ActionSpec` (lines `44` and `130`).

**Isolated `/tmp` compatibility proof (recorded in `round6_issue79_summary.json`):**
- Command: `.venv/bin/pytest -q tests/test_irreversible_mutation_locking.py tests/test_round21_outcome_truth.py tests/test_semantics.py tests/test_capabilities.py tests/test_round3_coordination_gates.py tests/test_round3_release_gates.py tests/test_mutation_crash_integrity.py tests/test_mutation_recovery_invariant.py tests/test_verification_engine_authority.py`
- Shared gate files modified: **`0` (`[]`)**
- Result: **`142 passed, 1 skipped in 16.27s` (`exit_code=0`)**

---

## 5. Separate Per-SHA Local Verification Matrix & Exact Node IDs (`Issue #79 §5`)

> **Environment & Non-Pooling Attestation:** Every row below is a **separate local sandbox `pytest` invocation** (`Python 3.11.2`, `pytest 9.2.0`, `Linux x86_64`) against an isolated `/tmp` `git archive` extraction of that single `source_sha`. **No GitHub Actions runs are claimed, and no counts are pooled across SHAs.** Raw logs are committed in `docs/coordination/agent-evidence/agent-11/round6-2026-12-07/`.

### 5.1 Frozen Baseline `5c505a413de867d485a53ad8d66da5bd097cb9c2` (`candidate/reliability-2026-12-05`)

| Suite (overlaid into `/tmp` of `5c505a4`) | Command | Exit | Collected | Pass | Fail | Error | Skip | XFail | Suite Verdict on `5c505a4` | Raw Log |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| Agent 6 gates (`958511d:tests/test_round5_retry_declaration_gates.py`) | `.venv/bin/pytest -v --tb=short tests/test_round5_retry_declaration_gates.py` | `1` | `17` | `5` | `12` | `0` | `0` | `0` | `FAIL` (baseline defect reproduction) | `pytest-5c505a4-agent6-17gates.txt` |
| Fresh-11 audit (`26df9db:tests/independent/fresh-agent-11`) | `.venv/bin/pytest -v --tb=short tests/independent/fresh-agent-11` | `1` | `18` | `10` | `8` | `0` | `0` | `0` | `FAIL` (baseline defect reproduction) | `pytest-5c505a4-fresh11-18cases.txt` |
| Agent 11 Round 5 suite (`test_agent11_round5_retry_declaration_audit.py`) | `.venv/bin/pytest -v --tb=short tests/independent/agent-11/test_agent11_round5_retry_declaration_audit.py` | `1` | `10` | `6` | `4` | `0` | `0` | `0` | `FAIL` (baseline defect reproduction) | `pytest-5c505a4-agent11-r5-10cases.txt` |
| Agent 11 Round 6 suite (`test_agent11_round6_issue79_retry_patch_audit.py`) | `.venv/bin/pytest -v --tb=short tests/independent/agent-11/test_agent11_round6_issue79_retry_patch_audit.py` | `1` | `10` | `4` | `6` | `0` | `0` | `0` | `FAIL` (`01a,02a,03a,04b,04a,05a` fail; `01b,02b,03b,05b` pass) | `pytest-5c505a4-agent11-r6-10cases.txt` |

### 5.2 Agent 6 Scoped Proposal `958511d37117dbfac5761b2165d9e03073e31ac6` (`PROPOSAL ONLY — NOT CANONICAL REMEDIATION REF`)

| Suite (overlaid into `/tmp` of `958511d`) | Command | Exit | Collected | Pass | Fail | Error | Skip | XFail | Suite Verdict on `958511d` | Raw Log |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| Agent 6 gates (`tests/test_round5_retry_declaration_gates.py`) | `.venv/bin/pytest -v --tb=short tests/test_round5_retry_declaration_gates.py` | `0` | `17` | `17` | `0` | `0` | `0` | `0` | `PASS` (all `17` Agent 6 gates green) | `pytest-958511d-agent6-17gates.txt` |
| Fresh-11 audit (`26df9db:tests/independent/fresh-agent-11`) | `.venv/bin/pytest -v --tb=short tests/independent/fresh-agent-11` | `1` | `18` | `12` | `6` | `0` | `0` | `0` | `FAIL` (`+2` newly passing vs `5c505a4`; `5` declaration defects + `1` test-harness uncaught `ActionDeclarationError` remain) | `pytest-958511d-fresh11-18cases.txt` |
| Agent 11 Round 5 suite (`test_agent11_round5_retry_declaration_audit.py`) | `.venv/bin/pytest -v --tb=short tests/independent/agent-11/test_agent11_round5_retry_declaration_audit.py` | `1` | `10` | `8` | `2` | `0` | `0` | `0` | `FAIL` (`02a` & `03a` now `PASS`; `04a` & `05a` still `FAIL` on missing `reversible_declared` / `replay_declared` / `AuthorizationRequest.reversible`) | `pytest-958511d-agent11-r5-10cases.txt` |
| Agent 11 Round 6 suite (`test_agent11_round6_issue79_retry_patch_audit.py`) | `.venv/bin/pytest -v --tb=short tests/independent/agent-11/test_agent11_round6_issue79_retry_patch_audit.py` | `1` | `10` | `5` | `5` | `0` | `0` | `0` | **`FAIL` (all `5` positive controls `01b..05b` `PASS`; all `5` defect/boundary probes `01a..05a` `FAIL`)** | `pytest-958511d-agent11-r6-10cases.txt` |
| Resource-governor isolation overlay (`fd3af58:arion/resource` + `10` `test_resource_*.py` files onto `958511d`) | `.venv/bin/pytest -q tests/test_resource_{budget,cache,degradation,estimator,governor,isolation_readiness,limits,model_policy,round3_validation,scheduling}.py` | `0` | `172` | `172` | `0` | `0` | `0` | `0` | `PASS` (`0.67s`; `DEFER` preserved) | `round6_issue79_summary.json` |

### 5.3 Exact Node IDs & Paired Control Classification for Agent 11 Round 6 Suite (`test_agent11_round6_issue79_retry_patch_audit.py`)

| Node ID (`tests/independent/agent-11/test_agent11_round6_issue79_retry_patch_audit.py::...`) | Role | `5c505a4` | `958511d` | Defect / Control Proven |
|---|---|---|---|---|
| `test_r6_a11_01b_control_explicit_retry_false_fenced_by_in_doubt_steps` | Positive control | `PASSED` | `PASSED` | Explicit `retry_safe=False` open `MutationIntent` is detected by `_in_doubt_steps` and fenced (`1` `RecoveryRecord`, `0` capability calls). |
| `test_r6_a11_01a_defect_omitted_retry_safe_skipped_by_replay_unsafe_unfinished` | Negative / defect probe (`R6-A11-01`) | `FAILED` | **`FAILED`** | `engine.py:888` checks `getattr(spec, "retry_safe", False)` (`True` when omitted) so `_in_doubt_steps` returns `[]` despite an open `INTENT_IN_FLIGHT` row written by `:5810`. |
| `test_r6_a11_02b_control_explicit_retry_false_records_recovery_on_save_task_loss` | Positive control | `PASSED` | `PASSED` | Explicit `retry_safe=False` records `1` `RecoveryRecord` in `_execute_step` `finally:` (`:5747`) when `save_task` fails after external write. |
| `test_r6_a11_02a_defect_omitted_retry_safe_skips_recovery_on_save_task_loss` | Negative / defect probe (`R6-A11-02`) | `FAILED` | **`FAILED`** | `engine.py:5747` checks `not getattr(spec, "retry_safe", False)` (`False` when omitted), recording `0` `RecoveryRecord`s after external write + `save_task` failure. |
| `test_r6_a11_03b_control_explicit_idempotent_retry_safe_mutation_retries_and_succeeds` | Positive control (`ADR-064`) | `PASSED` | `PASSED` | Explicit `side_effects="mutating", reversible=True, idempotent=True, retry_safe=True` retries transient failure once (`calls == 2`) and completes. |
| `test_r6_a11_03a_defect_non_mutating_explicit_idempotent_false_still_retries` | Negative / defect probe (`R6-A11-03`) | `FAILED` | **`FAILED`** | `side_effects="read_only", idempotent=False, retry_safe=True` is accepted at registration (`registry.py:342`) and retried `2x` at `engine.py:5793`. |
| `test_r6_a11_04b_control_explicit_false_to_true_invalidates_stored_approval` | Positive control | `FAILED` | `PASSED` | `958511d` invalidates stored approval when explicit `retry_safe=False, idempotent=False` changes to explicit `retry_safe=True, idempotent=True`. |
| `test_r6_a11_04a_defect_omitted_to_explicit_true_reuses_stale_approval` | Negative / defect probe (`R6-A11-04`) | `FAILED` | **`FAILED`** | `958511d` `engine.py:5576` hashes resolved booleans without `*_declared` / `is_declared_retry_safe`, so flipping `omitted` (`is_declared_retry_safe=False`) -> `explicit True` (`is_declared_retry_safe=True`) reuses the stale approval (`cap.calls == 1`). |
| `test_r6_a11_05b_control_two_step_plan_when_step1_succeeds_appends_once` | Positive control | `PASSED` | `PASSED` | Two-step `filesystem.append` + `filesystem.read` plan appends once (`notes.txt == 'hello world'`) when Step 1 succeeds. |
| `test_r6_a11_05a_boundary_completed_append_still_replays_across_replan` | Boundary defect probe (`R6-A11-05`) | `FAILED` | **`FAILED`** | Even on `958511d` with explicit `retry_safe=False, idempotent=False`, Step 0 (`filesystem.append`) replays in Cycle 2 after Step 1 fails and restarts (`notes.txt == 'hello world world'`). |

### 5.4 Note on Fresh-11 (`26df9db`) Failures on `958511d` (`12 passed, 6 failed`)

- **`2` tests flipped `FAILED -> PASSED` on `958511d`:** `test_shipped_catalog_all_explicit_and_valid` and `test_omitted_retry_safe_on_mutation_causes_retry`.
- **`5` genuine declaration-model failures remain on `958511d`:** `test_minimal_actionspec_defaults_are_fail_closed`, `test_retry_safe_with_idempotent_false_is_refused`, `test_retry_safe_mutation_without_idempotence_is_refused`, `test_irreversible_with_retry_safe_true_is_refused`, and `test_reversible_false_on_effect_free_action_is_refused`.
- **`1` test-harness note for Fresh-11 (PR `#69`):** `test_retry_safety_runtime.py::test_string_retry_safe_false_causes_retry_of_mutation` fails at `registry.register(cap)` because `validate_action_declaration` (`registry.py:397`) **already refuses** `retry_safe="false"` with `ActionDeclarationError` (which Fresh-11's own `test_string_retry_safe_false_is_refused` in `test_retry_safety_declaration_audit.py` asserts as `PASSED`), but `test_retry_safety_runtime.py:146` does not catch `ActionDeclarationError` at registration.

---

## 6. Coordination & Next Action for Round 6 Gate Re-Run

1. **For Agent 6 (PR `#62` — sole `arion/**` writer):** Fold the 4 surgical fixes (`R6-A11-01` `engine.py:888`, `R6-A11-02` `engine.py:5747`, `R6-A11-03` `registry.py:342` + `engine.py:5793`, `R6-A11-04` `engine.py:5576-5589` + `authz.py:112` + `reversible_declared`) together with the cross-task replan completed-effect guard (`R6-A11-05`) and the exact 3 non-shared test compatibility updates (`tests/test_irreversible_mutation_locking.py`, `tests/test_round21_outcome_truth.py`, `tests/test_semantics.py`) onto Agent 1's canonical remediation branch descending from `5c505a413de867d485a53ad8d66da5bd097cb9c2`.
2. **For Agent 1 (Release Coordinator):** Keep `HOLD — NOT RELEASE READY`. Once Agent 1 locks and publishes the canonical Round 6 remediation SHA descending from `5c505a413de867d485a53ad8d66da5bd097cb9c2`, Agent 11 is ready to execute `run_round6_issue79_audit.py` immediately against that single SHA without pooling.
