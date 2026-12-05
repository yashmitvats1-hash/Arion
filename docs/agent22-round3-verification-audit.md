# Agent 22 — Round 3 Verification Contract Audit & Independent Candidate Verification Report

- **Agent:** Agent 22 — Verification Contract Auditor
- **Date:** 2026-12-04 (UTC)
- **Working Branch (test & audit only):** `arena/c1c7c4b5-arion` (branched from `main` @ `77dad38ed05e4992a471f86c205a626e96ab81a0`)
- **Production Diff (`arion/`):** `0` files changed (`git diff 77dad38ed05e4992a471f86c205a626e96ab81a0 -- arion/` is empty, per Global Rule 4)
- **Evaluated Baseline:** `main` @ `77dad38ed05e4992a471f86c205a626e96ab81a0`
- **Independently Evaluated Candidates (read-only scratch evaluation):**
  - **PR #31 (Agent 6 Round 3 candidate):** `arena/37d122c8-arion` @ `baa315b885c34e282ea4e8e450498d5459d59db6`
  - **PR #30 (Agent 1 integration candidate):** `arena/851b650e-arion` @ `0b00b323a61fd9b60dd497566b11b2f56b3c4ca6`
  - **Agent 3 Round 2.2/3 prototype:** `arena/b359d664-arion` @ `f10fda73f2b99812beb7847f8ba3ff577a4b96c6`
  - **Agent 10 Round 2.2 prototype:** `arena/b976ac2b-arion` @ `f52539d1449229741787b65462caa9be8a99835a`
- **CI / GitHub Actions Status:** `0` GitHub Actions runs exist on `yashmitvats1-hash/Arion` (`gh api repos/yashmitvats1-hash/Arion/actions/runs` -> `total_count: 0`). Every test count in this report is a **local Linux sandbox run** (`Python 3.11.2`, `pytest 9.2.0`), never a GitHub Actions run (Global Rule 8).

---

## 1. Executive Verdict

**Arion does not yet verify what actually happened in the world; on `main@77dad38` and across all current candidates, verification predominantly checks structural response plausibility or capability-echoed byte arithmetic.**

1. **Baseline (`main@77dad38`):** **26 / 26** deterministic verification failure probes (`VF-01`–`VF-26`) are **confirmed and reproduced** (`scripts/audit_agent22_verification_matrix.py`, exit `0`). In our 38-test regression suite (`tests/test_agent22_verification_contract.py`), **12 positive/boundary controls pass** (`VC-01`–`VC-12`) and **26 strict-xfail defect gates fail under `--runxfail`** (`26 failed, 12 passed`, exit `1`).
2. **Independent Assessment of Agent 6's Round 3 Candidate (`PR #31`, `arena/37d122c8-arion @ baa315b885c34e282ea4e8e450498d5459d59db6`):**
   - **HOLD / INCOMPLETE FOR PHASE 4 (`R21-C07` & Verification Contract).**
   - PR #31 closes **5 of 26** verification defects (`VF-01`, `VF-02`, `VF-05`, `VF-11` partial, `VF-12`), leaving **21 of 26** reproduced (`22 failed, 16 passed` under `pytest --runxfail`).
   - Specifically, Agent 6's Round 3 report (`docs/agent6-round3-implementation-report.md` §2.2) claims `R21-C07` is addressed via `http.py` (`"ok": 200 <= status < 300`) and `engine._verify()` (`if result.get("ok") is False: return False`). **Our independent test run falsifies that claim:**
     - The exact `R21-C07` `ErrorShaped` payload `{"error": "upstream: not found", "status": 404}` (which omits `"ok"`) **still passes `non_empty` and `schema_keys` on PR #31 (`VF-19`)**, completing the Goal and generating `prefer` guidance + `"is achievable"` beliefs.
     - Empty `schema_keys(keys=[])` (`R21-C07` Variant B) **still passes `{}` on PR #31 (`VF-09`)**.
     - Non-boolean/domain error envelopes (`{"ok": 0}`, `{"ok": "false"}`, `{"success": False}`, `{"status": "error"}`) **bypass `declared is False` (`0 is False` is `False`) on PR #31 (`VF-20`)**.
     - Unexpected verification parameters in `verification.args` are **silently ignored (`VF-21`)**, and malformed stored `schema_keys` `args={"keys": 123}` on a non-retry-safe mutation **mutates disk, crashes `_verify()` with `TypeError`, releases the mutation lock without recording `RecoveryStatus.REQUIRED`, and double-applies the non-idempotent mutation on retry (`VF-22`)**.
     - Mutating executors still **verify their own claims without touching disk (`VF-24`)**, pass with **equal-length corrupted bytes (`VF-26`)**, and **ignore mismatched `path` targets (`VF-15`)**.
     - Real TCP loopback HTTP streams interrupted mid-body (`Content-Length: 4096`, socket closed after `29` bytes) **still pass verification with `ok: True` (`VF-25`)**.
     - Furthermore, PR #31 did not integrate PR #30 (`0b00b323a6`), leaving `F01`/`F02` (`VF-18`) and `F12` (`VF-07`, `NaN`/`Infinity`) open while retaining Round 1's `arion/initiative/` and `arion/identity/` packages.
3. **Independent Assessment of PR #30 (`arena/851b650e-arion @ 0b00b323a6`):**
   - Closes **6 of 26** defects (`VF-01`, `VF-02`, `VF-05`, `VF-07`, `VF-14`, `VF-18`), with **20 of 26** still reproduced (`20 failed, 18 passed` under `--runxfail`).

---

## 2. Complete End-to-End Verification Pipeline Trace (`main@77dad38`)

Tracing every stage from capability declaration to memory/belief promotion reveals eight distinct seams where verification guarantees are weakened or lost:

| Stage | Exact Source Location (`main@77dad38`) | Actual Mechanism | Contract Gap Identified |
|---|---|---|---|
| **1. Action Declaration** | `arion/capabilities/registry.py:92-215, 384-389` (`ActionSpec`, `KNOWN_VERIFICATION_POLICIES`) | Capabilities declare `side_effects`, `retry_safe`, `idempotent`, `resource_kind`, `resource_param`, and `default_verification`. Built-ins declare `schema_keys` (`filesystem.read`, `search`, `git.log`, `http.get`), `non_empty` (`filesystem.read/list`), `write_verified` (`write.py:52`), `append_verified` (`append.py:53`). | `ActionSpec.__post_init__` does not validate `default_verification` against `KNOWN_VERIFICATION_POLICIES` (`VF-11c`). `http.get` (`http.py:208`) declares `schema_keys(["status", "body"])` with zero HTTP status check (`VF-01`, `VF-02`). |
| **2. Plan Construction & Schema Validation** | `arion/intelligence/planner.py:55-90, 138-153`; `plan_schema.py:29, 82-92`; `plan_validator.py:139-229` | `DeterministicPlanner` emits hardcoded steps (falling back to `filesystem.read` on unknown verbs like `"delete"`). `validate_verification_spec` checks `policy in VERIFICATION_POLICIES` and `isinstance(args, dict)`. `PlanValidator._normalize_verification` enforces registry defaults. | `validate_verification_spec` allows `keys=[]` (`VF-09`) and silently preserves arbitrary unexpected constraint keys in `args` (`VF-21`). `PlanValidator` (`plan_validator.py:178`) logs `spec.name` instead of `capability` (`VF-17`). Unsupported mutation verbs plan `read` (`VF-18`). |
| **3. Memory Guidance Plan Transform** | `arion/memory/guidance.py:406-462` (`apply_guidance_to_steps`) | Rewrites failed `PlanStep` action/target to a `prefer` alternative (downgrading `verification` to `non_empty`) or marks the step `StepStatus.SKIPPED` on `avoid`. | Substitutes `list "."` (`non_empty`) for `"read missing_audit.txt"`, allowing `verification.passed` on the wrong target (`VF-14`); skipped steps bypass `_verify()` altogether (`VF-05b`). |
| **4. Task Serialization & Rehydration** | `arion/state/models.py:118-167` (`PlanStep.to_dict`, `PlanStep.from_dict`) | `from_dict` substitutes `"non_empty"` when `"verification"` is missing and sets transient `verification_absent=True`, which `to_dict()` deliberately omits. | `claim_task_for_plan` (`engine.py:2791`) calls `save_task` (`to_dict()`) before `_run_task_owned` reloads via `load_task` (`engine.py:2841`), erasing `verification_absent` and laundering missing verification on stored mutations into `"non_empty"` (`VF-10`). `from_dict` performs zero validation on `args` (`VF-22`). |
| **5. Pre-Execution Policy Resolution** | `arion/orchestration/engine.py:4463-4467, 5034-5068`; `registry.py:429-470` | `_normalize_step_verification` calls `resolve_verification_policy(spec, requested)` before authorization, approvals, and locks. | If `spec.default_verification` is `None` on a mutating extension, `resolve_verification_policy` (`registry.py:458`) honours explicit `"non_empty"` or `"schema_keys"` (`VF-09`, `VF-10`, `VF-12`, `VF-22`). If `spec.default_verification` names an unknown policy (`registry.py:456`), it returns that unknown policy without raising `VerificationResolutionError`, so side effects execute *before* `_verify()` fails (`VF-11c`). |
| **6. Execution, Retries & Observation Normalization** | `arion/orchestration/engine.py:4791-4982`; `observations.py:34-81` (`normalize_observation`) | Executes `capability.execute`, normalizes JSON snapshot (`max_bytes=65536`, `max_depth=16`), and retries when `spec.retry_safe` and `attempts < max_attempts`. | `observations.py:64` omits `allow_nan=False`, admitting `NaN`/`±Infinity` (`VF-07`). `_execute_attempts` never resets `verify_failed` or `exec_error` per attempt (`VF-06`) and fails to clear `step.result` in `except Exception` (`engine.py:4916`, `VF-23a`). `_verify()` runs outside `try...except`, so a `TypeError` inside `_verify()` leaves `step.status == RUNNING`, causing `_execute_step`'s `finally:` (`engine.py:4799-4822`) to release the mutation lock **without recording recovery** (`VF-22b`). |
| **7. Engine `_verify()` Gate** | `arion/orchestration/engine.py:5070-5126` | Evaluates `non_empty`, `schema_keys`, `write_verified`, `append_verified`, else fails closed. | `non_empty` accepts any truthy `dict`, including error payloads (`VF-12`, `VF-19`, `VF-20`). `schema_keys` checks `k in result` only — accepting `keys=[]` (`VF-09`), `None`/wrong types (`VF-08`), HTTP 500 (`VF-01`), string `keys="ab"` (`VF-22a`), and ignoring unexpected `args` (`VF-21`) and target mismatches (`VF-17`). `write_verified` / `append_verified` omit `path` binding (`VF-15`), accept `bool` as `int` and negative `prior_size` (`VF-16`), and trust executor self-reports without disk/content verification (`VF-24`, `VF-26`). |
| **8. Task, Goal & Memory Promotion** | `engine.py:3003-3011, 3260-3274, 3649-3661`; `progress.py:346-378`; `memory/lifecycle.py:55-186`; `reflector.py`; `deriver.py` | Marks Task `COMPLETED` when no `PENDING` steps remain; marks Goal `COMPLETED` when `expected <= succeeded | skipped`; builds `Episode`, `Reflection`, `MemoryGuidance`, and `Belief`. | Every false `verification.passed` (or `SKIPPED` step) cascades directly into `TaskStatus.COMPLETED`, `GoalStatus.COMPLETED`, `episode.outcome = "completed"`, `prefer` guidance, and `"is achievable"` beliefs (`VF-01`, `VF-05`, `VF-12`, `VF-14`, `VF-19`). `episode.verification["unverifiable"]` is unreachable dead code (`VF-11a`). |

---

## 3. Deep-Dive Analysis of Mandated Investigation Areas (Requirements 2–8)

### 3.1 Investigation of `R21-C07` & Error-Shaped Structural Responses (Req 2 & Req 3)

In `tests/test_round21_outcome_truth.py:85, 586-668` (`arena/851b650e-arion @ 0b00b323a6`), `R21-C07` (`R21-C07-structural-verification-is-not-outcome-verification`) pins three strict-xfail cases:
1. `test_c07_structural_verification_is_not_verified_success_memory_on`: `ErrorShaped` capability returns `{"error": "upstream: not found", "status": 404}` under `VerificationPolicy("non_empty")` with memory enabled -> Goal completes and writes `prefer` guidance + `"is achievable"` beliefs.
2. `test_c07_structural_verification_is_not_verified_success_memory_off`: identical false completion with memory disabled.
3. `test_c07_a_policy_that_checks_nothing_is_not_verified_success`: `VerificationPolicy("schema_keys", {})` (`keys=[]`) computes `missing = []` and verifies `SUCCEEDED` on an error-shaped or `{}` observation.

**Why structural policies fail across the board (`VF-08`, `VF-09`, `VF-12`, `VF-13`, `VF-19`, `VF-20`):**
- `non_empty` (`engine.py:5073-5075`) computes `ok = bool(result)`, which is `True` for **every non-empty Python dictionary**, regardless of whether its keys report failure (`{"ok": False, "error": "EIO"}` in `VF-12`; `{"error": "upstream: not found", "status": 404}` in `VF-19`; `{"ok": 0}`, `{"ok": "false"}`, `{"success": False}`, `{"status": "error"}` in `VF-20`).
- `schema_keys` (`engine.py:5076-5080`) checks key membership (`[k for k in keys if k not in result]`) without checking:
  1. non-emptiness of `keys` (`VF-09`),
  2. non-null / value-type validity (`{"content": None, "count": -999}` in `VF-08`),
  3. absence of error-envelope fields (`{"status": 404, "error": "..."}` passes `schema_keys(["status"])` in `VF-19`; `{"ok": 0, "content": ""}` passes `schema_keys(["content"])` in `VF-20`), or
  4. degraded silent fallback in built-in capabilities (`GitLogCapability._log` at `git.py:110-139` returning `{"commits": [], "current_branch": None}` when `.git/HEAD` is missing and reflog lines are corrupt in `VF-13`).
- **Why Agent 6's PR #31 (`baa315b885`) fails `R21-C07`:** PR #31 only added `if result.get("ok") is False: return False` (`engine.py:5129`). Any error-shaped observation that omits `"ok"` (`VF-19` — including `R21-C07`'s own `ErrorShaped` class!) or uses `ok=0` / `ok="false"` / `success=False` (`VF-20`) or `schema_keys(keys=[])` (`VF-09`) sails straight past PR #31's check.

### 3.2 Empty, Malformed, Missing & Unexpected Verification Parameters (Req 4)

- **Empty `keys=[]` (`VF-09`):** `validate_verification_spec` (`plan_schema.py:88-91`) checks `isinstance(keys, list)` and `all(isinstance(k, str) for k in keys)` without requiring `len(keys) >= 1` or `len(k.strip()) >= 1`.
- **Unexpected verification `args` silently ignored (`VF-21`):** Both `validate_verification_spec` (`plan_schema.py:82-92`) and `engine._verify` (`engine.py:5070-5126`) accept arbitrary extra constraint keys in `verification.args` (e.g., `{"keys": ["body"], "status": 200, "contains": "ALL_SYSTEMS_HEALTHY", "expected_sha256": "..."}`), persist them into `step.verification.args`, and **ignore them during `_verify()`**, emitting `verification.passed` on `{"status": 500, "body": "CRITICAL_DATABASE_OUTAGE"}`.
- **Missing `"verification"` on stored mutating plans (`VF-10`):** `PlanStep.from_dict` (`models.py:159-160`) sets `verification_absent=True`, which `PlanStep.to_dict()` (`models.py:129`) drops. Because `claim_task_for_plan` (`engine.py:2791`) saves the task before `_run_task_owned` reloads it via `load_task` (`engine.py:2841`), `verification_absent` becomes `False` and `resolve_verification_policy` honours `"non_empty"` on mutating actions lacking a `default_verification`.
- **Malformed stored `schema_keys` `args` & Unfenced Double-Mutation Crash (`VF-22`):**
  - When a stored `PlanStep` carries `args={"keys": "ab"}`, `[k for k in keys if k not in result]` iterates characters `'a'`, `'b'` and passes `_verify()` on `{"a": 1, "b": 2}`.
  - **Critical mutation-safety finding (`VF-22b`):** When a non-retry-safe, non-idempotent mutating step carries `args={"keys": 123}` (or `{"keys": None}`), `resolve_verification_policy` accepts `"schema_keys"` pre-execution, `capability.execute` **commits the mutation on disk**, and `_verify()` (called outside `try...except` at `engine.py:4940`) raises an uncaught `TypeError`. In `_execute_step`'s `finally:` block (`engine.py:4799-4822`), `step.status` is still `StepStatus.RUNNING`, so `save_task` is skipped, **no `RecoveryStatus.REQUIRED` fence is recorded**, the mutation lock is released, and calling `run_task` again **executes the non-idempotent mutation a second time** (`apply#1`, `apply#2`).
- **Type confusion & non-finite numbers (`VF-07`, `VF-16`):** `normalize_observation` (`observations.py:64`) permits `NaN` and `±Infinity`. In `_verify()`, `isinstance(True, int)` evaluates `True` in Python (`bool` subclasses `int`), so `{"written": "false", "size": True}` passes `write_verified` for a 1-byte write, and `{"appended": "false", "prior_size": -5, "appended_bytes": True, "size": -4}` passes `append_verified`!

### 3.3 HTTP Success/Error Statuses, Timeouts & Interrupted Reads (Req 5 & Req 6)

- **HTTP 4xx/5xx with valid JSON bodies (`VF-01`, `VF-02`, `VF-05a`):** On `main@77dad38`, `StdlibHttpTransport.get` (`http.py:107-109`) converts `urllib.error.HTTPError` into `HttpResponse(status=exc.code, body=...)`, and `HttpGetCapability` (`http.py:208`) verifies via `schema_keys(["status", "body"])`. Consequently, HTTP 500 (`VF-01`), HTTP 503 on Attempt 1 (`VF-02a`, which **prevents `retry_safe=True` Attempt 2 from ever running**), bare HTTP 302 without `Location` (`VF-02b`), and HTTP 504 after an Attempt-1 timeout (`VF-05a`) all emit `verification.passed` and complete the Goal.
- **Same-origin redirect to `200 OK` HTML login wall (`VF-03`):** Redirecting `https://api.example.test/api/v1/financials.json` (`302`) to `https://api.example.test/sso/login` (`200 OK`, `Content-Type: text/html`) passes `UrlBoundary` and `http_status_ok` / `ok: True` on **every branch tested** (`main`, PR #30, PR #31, Agent 3, Agent 10), even though the final URL and MIME type contradict the requested JSON resource.
- **`HTTPError` `max_bytes` bypass & silent UTF-8 corruption (`VF-04`):** `StdlibHttpTransport.get` enforces `if len(data) > max_bytes: raise CapabilityError(...)` on 2xx (`http.py:100-101`) but **omits that check in `except urllib.error.HTTPError`** (`http.py:107-109`), returning `max_bytes + 1` bytes on HTTP 500; both branches decode with `errors="replace"`, silently turning invalid UTF-8 / binary streams into `U+FFFD`.
- **Real TCP Loopback Interrupted HTTP Read (`VF-25`):** In `StdlibHttpTransport.get` (`http.py:99`), calling `resp.read(max_bytes + 1)` with an explicit byte count disables Python `http.client.HTTPResponse.read()`'s built-in `_safe_read` / `IncompleteRead` check! Tested against a live `127.0.0.1` loopback TCP socket serving `HTTP/1.1 200 OK\r\nContent-Length: 4096\r\n\r\n{"status":"ok","items":[1,2,3` and closing the socket after `29` bytes: `StdlibHttpTransport.get` returns `status=200` with the truncated 29-byte body, `HttpGetCapability` ignores `Content-Length`, and **every branch (`main`, PR #30, PR #31, Agent 3, Agent 10)** marks the truncated read `SUCCEEDED` and completes the Goal!
- **Timeout retry leakage (`VF-06`):** `_execute_attempts` (`engine.py:4825-4982`) never resets `verify_failed` or `exec_error` at the start of each attempt iteration, causing Attempt 1's `"verification failed"` to overwrite Attempt 2's timeout error (and vice versa, emitting a duplicate stale `capability.executed(success=False)` event after Attempt 2's observation).

### 3.4 Stale Observations, Wrong-Target Observations & Executor Self-Verification (Req 7 & Req 8)

- **Stale observation retained on failed retry (`VF-23a`):** When Attempt 1 returns `{"stale_attempt": 1, "payload": "OUTDATED_SNAPSHOT"}` (failing `_verify()`), `step.result` is populated (`engine.py:4931`). When Attempt 2 raises an unexpected exception (`RuntimeError("socket reset")`), `except Exception` (`engine.py:4916-4929`) sets `step.status = FAILED` **without clearing `step.result = None`**, persisting Attempt 1's stale observation inside SQLite on the failed step.
- **Observations belonging to a different target (`VF-15`, `VF-17`):**
  - `write_verified` (`engine.py:5081-5093`) and `append_verified` (`engine.py:5094-5113`) **never compare `result.get("path")` against `step.params.get("path")`** (directly violating ADR-060 D6 / Invariant 7). Writing to `"wrong_target.txt"` when `step.params["path"] == "intended.txt"` passes verification while `"intended.txt"` never exists (`VF-15`).
  - Read-only `schema_keys` (`engine.py:5076-5080`) ignores `result["path"] != step.params["path"]`, `result["action"] != step.action`, and `result["capability"] != step.capability` (`VF-17`).
- **Executor verifying its own claim without independent evidence (`VF-24`, `VF-26`):**
  - Even on built-in `FilesystemWriteCapability` (`write.py:120-126`) and `FilesystemAppendCapability` (`append.py:120-126`), `size` and `appended_bytes` are computed in-memory from `len(data)` (`data = content.encode("utf-8")`), which is the **exact same expression** `engine._verify` computes (`len(content.encode("utf-8"))`).
  - In `VF-24`, a `PhantomMutator` returns `{"written": True, "path": "phantom_write.txt", "size": 11}` without touching disk; `write_verified` and `append_verified` pass on `main`, PR #30, and Agent 6's PR #31 while neither file exists!
  - In `VF-26`, a `CorruptingDiskMutator` writes `"XXXXXXXXXXX"` (11 bytes) instead of `"VERIFIED_OK"` (11 bytes) to disk; `write_verified` and `append_verified` pass on `main`, PR #30, and Agent 6's PR #31 because content/SHA-256 is never checked!

---

## 4. Canonical Verification Contract & Evidence Hierarchy (Requirements 9 & 10)

### 4.1 Five-Level Verification Evidence Hierarchy (`E0` – `E4`)

| Grade | Name | Definition | Admissible Scope in Arion |
|---|---|---|---|
| **`E0`** | **Vacuous / Shape-Only** | Absent policy, `non_empty`, `schema_keys(keys=[])`, or untyped key-presence without domain error check or target binding. | **Never sufficient for `SUCCEEDED`** on any mutating, network, or error-envelope capability. Must map to `UNVERIFIABLE` (or pre-execution `verification.refused` for mutations). |
| **`E1`** | **Domain-Status + Typed Target-Bound Observation** | Observation is finite JSON (`allow_nan=False`), free of error-envelope markers (`ok=False/0`, `error`, `status >= 400`), matches typed non-null required keys, enforces transport completeness (`len(raw_bytes) == Content-Length`, strict UTF-8 when text), and binds `obs[target_key] == canonical(step.params[resource_param])`. | Minimum grade for **`read_only` local and HTTP GET observations** (`filesystem.read`, `filesystem.search`, `git.log`, `http.get`). |
| **`E2`** | **Executor Self-Reported Postcondition** | Executor echoes domain postcondition numbers (`written is True`, `size == expected_bytes`, `prior_size >= 0`, `size == prior_size + appended_bytes`, strict `not isinstance(..., bool)`, exact canonical target match). | **Necessary sanity check, NOT independent verification.** Alone, `E2` justifies at most `Executed (Self-Reported)` — never `Independently Verified` for mutations. |
| **`E3`** | **Engine-Owned Independent Read-Back / Descriptor Corroboration** | After `E2` passes, the **engine's own verification authority** inspects the mutated resource via a side-effect-free kernel/sandbox handle (e.g., `dirfs` `fstat` size + SHA-256 digest of full file for `write` or `[prior_size : prior_size + expected_bytes]` slice for `append`) within the already-authorized sandbox boundary (without invoking unauthorized user-level capabilities). | **Required minimum grade for local `mutating` capabilities** (`filesystem.write`, `filesystem.append`) to reach `Independently Verified` (`StepOutcome.SUCCEEDED`). |
| **`E4`** | **External Receipt / Cross-Channel Corroboration** | Cryptographic delivery receipt, remote state query over an independent read channel, or explicit human operator reconciliation of an `IN_DOUBT` record. | Required for **`irreversible` / external-network mutations** before promoting positive procedural/semantic memory. |

### 4.2 Exact Action–Parameter–Target–Postcondition Binding Specification

Every step verification decision MUST evaluate the deterministic 6-tuple predicate $\mathcal{V}(step, spec, obs, env)$:

1. **Policy & Parameter Closedness:**
   - `step.verification` must be persisted explicitly (`{"policy": ..., "args": ..., "absent": bool}` — never silently defaulted to `"non_empty"` in `to_dict()`/`from_dict()`).
   - `spec.default_verification` must be validated at `CapabilityRegistry.register()` time against `KNOWN_VERIFICATION_POLICIES` and per-policy allowed `args` schemas.
   - Any unknown policy name, missing/empty `schema_keys.args.keys`, non-list/non-string `keys`, or **any unexpected key in `verification.args`** MUST fail closed (`PlanSchemaValidationError` at plan boundary; `VerificationResolutionError` -> `verification.refused` pre-execution for stored plans; `verification.failed` inside `_verify()` wrapped in `try...except` so `_verify()` **never** raises uncaught `TypeError` after a mutation!).
2. **Action & Capability Provenance Binding:**
   - If `"capability"` is present in `obs`, require `obs["capability"] == step.capability`.
   - If `"action"` is present in `obs`, require `obs["action"] == step.action`.
   - `PlanValidator` provenance must record `step.capability` (e.g. `"filesystem.write"`), never `spec.name` (`"write"`).
3. **Canonical Target & Parameter Binding:**
   - For every `ResourceRole` declared on `spec` (primary `spec.resource_param` and multi-resource roles):
     $$\text{canonical\_resource}(spec.\text{resource\_kind}, obs[\text{target\_key}]) == \text{canonical\_resource}(spec.\text{resource\_kind}, step.\text{params}[spec.\text{resource\_param}])$$
   - For `http.get`: if redirect hops occurred, `obs["final_url"]` and `obs["requested_url"]` must both be recorded; if the goal/step targets a specific path/extension or `Accept` type (e.g. `.json` / `application/json`), a redirect changing content class to `text/html` fails verification unless `allow_html_redirect=True` is explicitly declared.
4. **Universal Domain Error-Envelope Rejection (fixes `R21-C07`):**
   - Before any structural key check, reject `obs` if:
     - `"ok" in obs` and `obs["ok"] is not True` (rejects `False`, `0`, `"false"`, `None`), OR
     - `"success" in obs` and `obs["success"] is not True`, OR
     - `isinstance(obs.get("error"), str) and bool(obs["error"].strip())` or `obs.get("error") is not None and obs.get("error") is not False`, OR
     - `obs.get("status") in ("error", "failed", "denied", "timeout")`, OR
     - for HTTP observations (or integer `"status"` in `[100, 599]` without explicit `allow_error_status`), `not (isinstance(obs["status"], int) and not isinstance(obs["status"], bool) and 200 <= obs["status"] < 300)`.
5. **Transport & Type Integrity:**
   - `normalize_observation` MUST serialize with `allow_nan=False`.
   - `StdlibHttpTransport.get` MUST enforce `max_bytes` on both 2xx and `HTTPError` responses, MUST verify `len(raw_bytes) == int(Content-Length)` when `Content-Length` header is present (detecting mid-stream TCP disconnects, `VF-25`), and MUST fail closed on invalid UTF-8 when decoding text responses unless binary mode is declared (`VF-04`).
   - All integer postcondition checks MUST use `_is_strict_nonneg_int(x) := isinstance(x, int) and not isinstance(x, bool) and x >= 0`.
6. **Independent Postcondition Corroboration (`E3` for local mutations) & Retry Hygiene:**
   - For `write_verified`: require `obs["written"] is True`, `_is_strict_nonneg_int(obs["size"])`, `obs["size"] == len(expected_bytes)`, canonical `path` match, **AND** engine-level sandbox descriptor read-back confirming `st_size == len(expected_bytes)` and `sha256(disk_bytes) == sha256(expected_bytes)` (bounded by `max_write_bytes`).
   - For `append_verified`: require `obs["appended"] is True`, strict non-negative `prior_size`, `appended_bytes == len(expected_bytes)`, `size == prior_size + appended_bytes`, canonical `path` match, **AND** engine-level sandbox descriptor read-back confirming `st_size == obs["size"]` and `sha256(disk_slice[prior_size : obs["size"]]) == sha256(expected_bytes)`.
   - At the start of every retry attempt in `_execute_attempts`, reset `step.result = None`, `verify_failed = False`, and `exec_error = None`; clear `step.result = None` in `except Exception` as well as `except CapabilityError`.

### 4.3 Mapping onto the 14 Shared Acceptance Contract States

| Shared Contract State | Exact Verification & Execution Criterion Required |
|---|---|
| **Intended** | User `Goal` submitted (`GoalStatus.ACTIVE`), target resources & intent verbs extracted. |
| **Planned** | `PlanStep` sequence validated by `PlanSchema` + `PlanValidator` with explicit `required: bool` and closed `VerificationPolicy`. |
| **Authorized** | Live `PermissionPolicy` + `ResourceBoundary` + exact-payload `Approval` granted on the current attempt. |
| **Attempted** | `step.attempts` incremented and durable dispatch intent persisted before capability invocation. |
| **Executed** | `capability.execute()` returned a finite normalized observation (`observation.recorded`), prior to `_verify()`. |
| **Succeeded** | Capability executed without domain/transport error (`E1`/`E2` satisfied). |
| **Independently verified** | Engine verification gate satisfied at required evidence grade (`E1` for `read_only`, `E3` for local `mutating`, `E4` for external) with target & postcondition bound. **Only this state satisfies required work for `Task` / `Goal` completion and positive memory promotion.** |
| **Skipped** | Deliberately not dispatched (`StepStatus.SKIPPED`); `_verify()` not run; `episode.verification["skipped"]` populated; blocks Goal if `step.required is True`. |
| **Denied** | Refused by `PermissionPolicy` or `ApprovalHandler` (`permission.denied` / `approval.denied` event provenance — **never** inferred by substring-matching `step.error`). |
| **Failed** | Capability raised `CapabilityError`/unexpected exception, or `_verify()` failed deterministically on a `read_only` / corroborated-unchanged resource. |
| **Unverifiable** | Refused pre-execution by `VerificationResolutionError` (`verification.refused`) OR executed under a degraded/insufficient evidence grade (`E0`, or `E2` without `E3` observer). Recorded in `episode.verification["unverifiable"]`. |
| **In doubt** | Non-retry-safe mutation started and either crashed, lost lock ownership, threw post-dispatch exception, or failed `E2`/`E3` verification -> fenced with `RecoveryStatus.REQUIRED`. |
| **Interrupted** | Process crashed or halted while `StepStatus.RUNNING`; recovered to `PENDING` iff `read_only and idempotent and retry_safe`, else fenced `In doubt`. |
| **Not run** | `StepStatus.PENDING` with `attempts == 0` when task halts/terminates early. |

---

## 5. Complete 26-Defect Verification Failure Matrix (`VF-01` – `VF-26`)

Every row below is **Confirmed and Reproduced** on `main` @ `77dad38ed05e4992a471f86c205a626e96ab81a0` via `scripts/audit_agent22_verification_matrix.py` and gated by a permanent deterministic test in `tests/test_agent22_verification_contract.py`. Candidate columns show **independent empirical test results** from running our exact probes against each candidate SHA:

| ID | Sev | Defect Summary & Source Locations (`main@77dad38`) | `main` `77dad38` | PR #31 (Agent 6) `baa315b` | PR #30 (Agent 1) `0b00b32` | Agent 3 Proto `f10fda7` | Agent 10 Proto `f52539d` |
|---|---|---|---|---|---|---|---|
| **`VF-01`** | High | HTTP 500 with valid JSON body (`{"status":"ok","orders":[...]}`) passes `schema_keys(["status","body"])` (`http.py:107-109, 208`, `engine.py:5076-5080`) -> Goal `COMPLETED`, `high`-confidence reflection. | **Repro** | Fixed (`ok: False`) | Fixed (`http_status_ok`) | Fixed | Fixed |
| **`VF-02`** | High | Transient HTTP 503 passes `_verify()` on Attempt 1 (suppressing `retry_safe` Attempt 2); bare HTTP 302 without `Location` exits loop (`http.py:246-256`) and completes. | **Repro** | Fixed | Fixed | Fixed | Fixed |
| **`VF-03`** | Med | Same-origin `302` redirect from `/api/v1/financials.json` to `/sso/login` (`200 OK` `text/html`) passes verification (`http.py:246-289`) despite URL & MIME mismatch. | **Repro** | **OPEN** | **OPEN** | **OPEN** | **OPEN** |
| **`VF-04`** | Med | `StdlibHttpTransport.get` (`http.py:107-109`) omits `> max_bytes` check on `HTTPError(500)` (`17 > 16` bytes returned) and replaces invalid UTF-8 with `U+FFFD`. | **Repro** | **OPEN** | **OPEN** | **OPEN** | **OPEN** |
| **`VF-05`** | High | (a) Timeout on Attempt 1 + HTTP 504 on Attempt 2 verifies `SUCCEEDED`; (b) dual timeout on Cycle 1 + `avoid` skip on Cycle 2 completes Goal (`engine.py:3003-3011`). | **Repro** | Fixed | Fixed | Fixed | Fixed |
| **`VF-06`** | Med | `_execute_attempts` (`engine.py:4724-4725, 4825-4982`) leaks `verify_failed` and `exec_error` across retry iterations, mislabeling timeout vs. verify failure. | **Repro** | **OPEN** | **OPEN** | **OPEN** | **OPEN** |
| **`VF-07`** | Med | `normalize_observation` (`observations.py:64`) allows non-finite `NaN` / `±Infinity` floats through `_verify()` into SQLite (`F12`). | **Repro** | **OPEN** | Fixed (`allow_nan=False`) | **OPEN** | **OPEN** |
| **`VF-08`** | High | `schema_keys` (`engine.py:5076-5080`) checks key membership only; `{"content": None, "results": "not_a_list", "count": -999}` verifies `SUCCEEDED`. | **Repro** | **OPEN** | **OPEN** | **OPEN** | **OPEN** |
| **`VF-09`** | High | `PlanSchema` (`plan_schema.py:88-91`) and `_verify()` accept `schema_keys(keys=[])`, verifying `SUCCEEDED` on empty `{}` (`R21-C07` Variant B). | **Repro** | **OPEN** | **OPEN** | **OPEN** | Fixed |
| **`VF-10`** | High | `PlanStep.to_dict()` (`models.py:129`) drops `verification_absent`, laundering missing verification on stored mutations into `"non_empty"` across `save_task`/`load_task`. | **Repro** | **OPEN** | **OPEN** | Fixed | **OPEN** |
| **`VF-11`** | Med | (a) `episode.verification["unverifiable"]` (`lifecycle.py:113`) dead on `main`; (b) denied steps in `verification["failed"]`; (c) unknown `default_verification` on mutating `ActionSpec` (`registry.py:456`) executes side effects before failing. | **Repro** | **Partial** (`11c` **OPEN**) | **OPEN** | **OPEN** | **Partial** |
| **`VF-12`** | High | `{"ok": False, "error": "disk write failed: EIO"}` passes `"non_empty"` (`engine.py:5073-5075`) on read-only and undeclared mutating actions. | **Repro** | Fixed | **OPEN** | Fixed | **OPEN** |
| **`VF-13`** | Med | `GitLogCapability._log` (`git.py:110-139`) swallows missing `.git/HEAD` + corrupt reflogs, returning `commits=[]` which passes `schema_keys(["commits"])`. | **Repro** | **OPEN** | **OPEN** | **OPEN** | **OPEN** |
| **`VF-14`** | High | Cycle-1 `CapabilityError` on `"read missing_audit.txt"` triggers Cycle-2 guidance substitution (`guidance.py:406-438`) to `list "."` (`non_empty`), completing Goal. | **Repro** | **OPEN** | Fixed (token match) | Fixed | Fixed |
| **`VF-15`** | High | `write_verified` & `append_verified` (`engine.py:5081-5113`) never check `result["path"] == step.params["path"]` (violates ADR-060 D6); wrong file mutated, Goal completes. | **Repro** | **OPEN** | **OPEN** | Fixed | Fixed |
| **`VF-16`** | Med | `write_verified` & `append_verified` (`engine.py:5088, 5104-5106`) accept `bool` as `int` (`True == 1`, `False == 0`), `"written": "false"`, and `prior_size=-5`. | **Repro** | **OPEN** | **OPEN** | Fixed | Fixed |
| **`VF-17`** | Med | Read `schema_keys` ignores wrong `path`/`action`/`capability`; `PlanValidator._normalize_verification` (`plan_validator.py:178`) records `spec.name` instead of `capability`. | **Repro** | **OPEN** | **OPEN** | **OPEN** | **OPEN** |
| **`VF-18`** | High | Unsupported `"delete secret.txt"` (`planner.py:138-153`) and model-planned `"rename source.txt to archived.txt"` verify `filesystem.read` and complete Goal without effect. | **Repro** | **OPEN** | Fixed (`F01`/`F02`) | **OPEN** | Fixed |
| **`VF-19`** | High | **`R21-C07` Canonical `ErrorShaped`:** `{"error": "upstream: not found", "status": 404}` (no `"ok"` key) passes `non_empty` (memory on & off) and `schema_keys(["status"])`, promoting `prefer` + `"achievable"` belief. | **Repro** | **OPEN** | **OPEN** | **OPEN** | **OPEN** |
| **`VF-20`** | High | Error envelopes with `ok=0`, `ok="false"`, `success=False`, or `status="error"` satisfy `schema_keys(["content"])` and bypass `result.get("ok") is False`. | **Repro** | **OPEN** | **OPEN** | **OPEN** | **OPEN** |
| **`VF-21`** | Med | `validate_verification_spec` (`plan_schema.py:82-92`) and `_verify()` silently accept & ignore unexpected constraints in `verification.args` (`status=200`, `contains=...`). | **Repro** | **OPEN** | **OPEN** | **OPEN** | **OPEN** |
| **`VF-22`** | Crit | Stored `schema_keys` with `args={"keys": "ab"}` iterates chars and passes; `args={"keys": 123}` on non-retry-safe mutation **mutates disk, crashes `_verify()` (`TypeError`), releases lock with `0` recovery rows, and double-mutates on retry**. | **Repro** | **OPEN** | **OPEN** | Fixed | Fixed |
| **`VF-23`** | Med | `except Exception` (`engine.py:4916`) fails to clear `step.result` after Attempt-1 verify failure, persisting stale Attempt-1 observation on failed step; stale cached reads pass `schema_keys`. | **Repro** | **OPEN** | **OPEN** | **OPEN** | **OPEN** |
| **`VF-24`** | High | Executor self-reporting `written=True` / `appended=True` with matching byte count passes `write_verified` / `append_verified` when **no file exists on disk**. | **Repro** | **OPEN** | **OPEN** | Fixed (`trusted_verification`) | Fixed (`_independent_readback`) |
| **`VF-25`** | High | Real loopback TCP HTTP `200 OK` with `Content-Length: 4096` closing socket after `29` bytes bypasses `IncompleteRead` in `StdlibHttpTransport.get(resp.read(max_bytes+1))` (`http.py:99`) and verifies `SUCCEEDED`. | **Repro** | **OPEN** | **OPEN** | **OPEN** | **OPEN** |
| **`VF-26`** | High | Writing equal-length corrupted bytes (`"XXXXXXXXXXX"` vs `"VERIFIED_OK"`) on disk passes `write_verified` and `append_verified` because content/digest is never checked. | **Repro** | **OPEN** | **OPEN** | Fixed (`trusted_verification`) | Fixed (`_independent_readback`) |

### Enforced Positive & Negative Boundary Controls (`VC-01` – `VC-12`)

All 12 controls **PASS** on `main@77dad38`, `PR #31 @ baa315b885`, `PR #30 @ 0b00b323a6`, and `Agent 10 @ f52539d144`. **Note:** `VC-01` (`test_vc01_unknown_verification_policy_on_read_step_fails_closed`) **FAILS on `Agent 3 @ f10fda73f2`**, catching a real regression in that prototype:

| Control | Enforced Property Verified | Baseline `main@77dad38` |
|---|---|---|
| `VC-01` | Unknown policy name on read-only step fails closed (`verification.failed`, no `verification.passed`). | **PASS** *(Regressed on `f10fda7`)* |
| `VC-02` | In-memory mutating step with `default_verification=None` and unknown policy is refused pre-execution (`verification.refused`, `0` calls). | **PASS** |
| `VC-03` | `filesystem.write` downgraded to `non_empty` normalizes back to `write_verified`, including across `AWAITING_APPROVAL` -> `approve` -> resume. | **PASS** |
| `VC-04` | `write_verified` rejects byte-count mismatch (`size=2` vs `10`) and records `RecoveryStatus.REQUIRED`. | **PASS** |
| `VC-05` | `append_verified` rejects broken arithmetic (`10 + 4 != 12`) and records `RecoveryStatus.REQUIRED`. | **PASS** |
| `VC-06` | `normalize_observation` rejects non-dicts, non-string keys, circular references, and payloads `> max_bytes`. | **PASS** |
| `VC-07` | `HttpGetCapability` fails closed with `CapabilityError` on oversize 200 body, cross-origin redirect escape, redirect loops, and URL credentials. | **PASS** |
| `VC-08` | Dual HTTP transport timeout fails single-cycle task without emitting `verification.passed`. | **PASS** |
| `VC-09` | Non-retry-safe mutation failing `_verify()` executes once (`attempts == 1`) and never retries. | **PASS** |
| `VC-10` | `FilesystemReadCapability._read` rejects invalid UTF-8 binary files with `CapabilityError` before `_verify()`. | **PASS** |
| `VC-11` | Valid `filesystem.write` + `filesystem.append` chain passes `write_verified` and `append_verified` and persists exact UTF-8 bytes. | **PASS** |
| `VC-12` | `validate_verification_spec` rejects unknown policy names, non-string policies, non-dict `args`, and non-list/non-string `schema_keys.args.keys`. | **PASS** |

---

## 6. Independent Candidate Verification Report (Requirement 12)

### 6.1 Agent 6 Round 3 Candidate — PR #31 (`arena/37d122c8-arion @ baa315b885c34e282ea4e8e450498d5459d59db6`)

We personally inspected Agent 6's commits `0ba6b8e5bb`, `6e4e50cce7`, `5374eb9cc0`, `98a75d997b`, `29500e05bc`, and `baa315b885` and executed `scripts/audit_agent22_verification_matrix.py` and `pytest tests/test_agent22_verification_contract.py --runxfail` against tarball `baa315b885c34e282ea4e8e450498d5459d59db6`:

1. **Confirmed Repairs on PR #31 (`5 / 26` probes closed):**
   - `VF-01`, `VF-02`, `VF-05`: `arion/capabilities/http.py` adds `"ok": 200 <= resp.status < 300`, and `engine._verify()` fails closed when `result.get("ok") is False`; `_finalize_task_outcome` + `arion/state/outcome.py` prevents all-skipped tasks from reporting `TaskStatus.COMPLETED`.
   - `VF-12`: Error observations that explicitly include `"ok": False` now fail `_verify()` before `"non_empty"`.
2. **Confirmed Unresolved Defects & New Hazards on PR #31 (`21 / 26` probes still reproduced; `22 failed, 16 passed` under `--runxfail`):**
   - **Phase 4 (`R21-C07`) is NOT fixed:**
     - `VF-19`: `{"error": "upstream: not found", "status": 404}` (exact `R21-C07` payload) still completes Task & Goal and produces `prefer` guidance + `"is achievable"` beliefs.
     - `VF-09`: `schema_keys(keys=[])` (`R21-C07` Variant B) still passes `{}`.
     - `VF-20`: `{"ok": 0}`, `{"ok": "false"}`, `{"success": False}`, `{"status": "error"}` all bypass `declared is False`.
     - `VF-21`, `VF-22`: Unexpected `verification.args` are ignored, and `args={"keys": 123}` on a mutating action still crashes `_verify()` with `TypeError` **without recording `RecoveryStatus.REQUIRED`**, causing duplicate non-idempotent execution on retry!
     - `VF-15`, `VF-16`, `VF-17`, `VF-24`, `VF-26`: Target `path` binding, `bool`-as-`int` guards, and independent post-write/append read-back/stat corroboration are completely absent.
     - `VF-03`, `VF-04`, `VF-25`: Redirect-to-HTML login wall, `HTTPError` `max_bytes + 1`, and truncated `Content-Length` TCP streams all remain open.
   - **Additional architectural defects found in PR #31's `arion/state/outcome.py`:**
     - **Substring-based `DENIED` misclassification (`outcome.py:44-52, 98-100`):** `is_denial(step.error)` infers `StepOutcome.DENIED` from substring matching (`"not permitted"`, `"fail closed"`). An ordinary `CapabilityError("POSIX EPERM: operation not permitted")` or transport error `"TLS fail closed"` is falsely classified as an authorization `DENIED` outcome, violating Phase 5 (`R21-C05`: permission outcomes must come from actual authorization provenance, not error strings).
     - **Unreachable `StepOutcome.UNVERIFIABLE` (`outcome.py:108-119`):** `step_outcome` marks a `SUCCEEDED` step `UNVERIFIABLE` only when `step.verification` is `None`/empty — which never occurs in engine runs because `PlanStep` defaults to `VerificationPolicy("non_empty")`.
   - **Missing PR #30 baseline & scope contamination:** PR #31 did not integrate PR #30's working fixes (`F01`, `F02`, `F05`, `F06`, `F07`, `F08`, `F09`, `F11`, `F12` — leaving `VF-07`, `VF-14`, `VF-18` open) and still contains Round 1's `arion/initiative/` and `arion/identity/` packages (`Global Rule 10`).

### 6.2 Warning on Agent 10 Prototype's `_independent_readback` (`arena/b976ac2b-arion @ f52539d144`)

Agent 10's prototype (`f52539d144`) closes `VF-24` and `VF-26` via `engine._independent_readback`, which locates a registered `filesystem.read` capability and calls `capability.execute("read", {"path": resource})` directly inside `_verify_step`. **Agent 6 must NOT copy that pattern verbatim:** calling `capability.execute` directly from the engine bypasses `PermissionPolicy` (`filesystem:read` scope) if the actor only holds `filesystem:write`, or fails closed if `filesystem.read` is not registered. Instead, post-mutation verification (`E3`) should be performed inside the sandbox containment boundary on the **already-authorized target descriptor** (e.g., `fstat` + bounded SHA-256 read-back on the written/appended file via `dirfs`, or an engine-internal verifier helper bound to the authorized write handle).

### 6.3 Actionable Phase 4 Checklist for Agent 6

1. **Unify PR #30 (`0b00b323a6`) + clean Round 3 branch (without `arion/initiative/` or `arion/identity/`):** Retain PR #30's `http_status_ok`, `allow_nan=False` (`VF-07`), `F01`/`F02` goal coverage (`VF-18`), and `F05`/`F06`/`F10`/`F11` hardening.
2. **Close `R21-C07` & Error Envelopes (`VF-08`, `VF-09`, `VF-12`, `VF-19`, `VF-20`):**
   - Reject error envelopes universally in `_verify()` (`"ok" in obs and obs["ok"] is not True`, `"success" in obs and obs["success"] is not True`, non-empty `"error"` field, `status in {"error", "failed"}`, or HTTP `status` outside `200..299`).
   - Require `schema_keys.args.keys` to be a **non-empty `list` of non-empty `str`**, and require values for declared keys to be non-`None` (`http_status_ok` must also require `"body" in result and isinstance(result["body"], str)`).
   - Disallow shape-only policies (`non_empty`, `schema_keys`) on mutating actions in `resolve_verification_policy`, and validate `spec.default_verification` at registration/resolution so unknown defaults fire `verification.refused` *before* execution (`VF-11c`).
3. **Close Parameter Validation, Serialization & Unfenced Crash (`VF-10`, `VF-21`, `VF-22`):**
   - Reject unexpected keys in `verification.args` in both `validate_verification_spec` and `_verify()`.
   - Persist `"verification_absent": True` (or serialize `verification: None`) in `PlanStep.to_dict()` so `claim_task_for_plan` -> `load_task` never launders missing verification into `"non_empty"`.
   - Wrap `self._verify(task, step)` inside `try...except Exception` in `_execute_attempts` so malformed stored verification args fail closed as `verification.failed` and **always trigger `_record_recovery_required` on non-retry-safe mutations**.
4. **Bind Target, Content & Transport Completeness (`VF-03`, `VF-04`, `VF-06`, `VF-15`, `VF-16`, `VF-17`, `VF-23`, `VF-24`, `VF-25`, `VF-26`):**
   - Enforce strict non-bool non-negative integer checks (`not isinstance(x, bool) and x >= 0`) and canonical `result["path"] == step.params["path"]` binding in `write_verified`, `append_verified`, and resource-bearing read policies.
   - Add bounded descriptor-level `fstat` + SHA-256 content/tail corroboration (`E3`) for `filesystem.write` and `filesystem.append`.
   - In `StdlibHttpTransport.get`, enforce `max_bytes` on `HTTPError`, verify `len(data) >= int(Content-Length)` when `Content-Length` is declared (`VF-25`), and reject invalid UTF-8 on text responses (`VF-04`).
   - Reset `verify_failed = False`, `exec_error = None`, and `step.result = None` at the top of each retry attempt and in `except Exception` (`VF-06`, `VF-23`).

---

## 7. Status Separation (Global Rule 7)

- **Confirmed and reproduced (on `main@77dad38`):** All **26** defects `VF-01`–`VF-26` (`scripts/audit_agent22_verification_matrix.py` -> `26/26 reproduced=True`; `pytest --runxfail` -> `26 failed, 12 passed`). Also confirmed **21/26 still reproduced** on Agent 6 PR #31 (`baa315b885`) and **20/26 still reproduced** on PR #30 (`0b00b323a6`).
- **Fixed and regression-tested:**
  - On baseline `main@77dad38`: **12** boundary controls `VC-01`–`VC-12` (`12/12 passed`).
  - On Agent 6 PR #31 (`baa315b885`): **5** verification defects (`VF-01`, `VF-02`, `VF-05`, `VF-11a`, `VF-12`).
  - On Agent 1 PR #30 (`0b00b323a6`): **6** verification defects (`VF-01`, `VF-02`, `VF-05`, `VF-07`, `VF-14`, `VF-18`).
- **Proposed but not implemented:** The canonical `E0`–`E4` evidence hierarchy, universal error-envelope rejection, strict `verification.args` closedness, `try...except` fencing around `_verify()`, `Content-Length` short-read detection, and descriptor-bound `E3` SHA-256 read-back specified in §4 and §6.3 (production implementation belongs solely to Agent 6 per Global Rule 4).
- **Not tested:** Live external HTTPS/TLS endpoints, live third-party LLM API responses (`ARION_LLM_BASE_URL` unset), kernel-level power-loss / disk-full (`ENOSPC`/`EIO`) fault injection via FUSE/dm-flakey, and GitHub Actions workflow execution (no workflow exists on `main`).
- **Blocked:** Converting `VF-01`–`VF-26` from `xfail(strict=True)` gates to unconditional passing tests on `main` is blocked on Agent 6 landing the Phase 4 production repairs and Agent 1 / maintainer integration onto `main`.

---

## 8. Reproducible Commands, Test Results & Evidence Artifacts

### Environment
- **OS / Runtime:** Linux x86_64, `Python 3.11.2`, `pytest 9.2.0` (local `.venv`, offline + `127.0.0.1` ephemeral socket for `VF-25`)
- **GitHub Actions:** `0` runs on repository (all results below are **local runs**)

### Exact Commands & Exit Codes

```bash
# 1. Standalone 26-probe verification failure matrix (all 26 reproduce on main@77dad38)
.venv/bin/python scripts/audit_agent22_verification_matrix.py
# -> 26 JSON records, 26/26 reproduced=True, exit code 0

# 2. Focused 38-test verification contract suite (normal mode: strict xfail gates + controls)
.venv/bin/python -m pytest tests/test_agent22_verification_contract.py -ra -p no:cacheprovider
# -> 12 passed, 26 xfailed in 5.19s, exit code 0

# 3. Focused 38-test suite with --runxfail (proves all 26 gates fail on vulnerable baseline)
.venv/bin/python -m pytest tests/test_agent22_verification_contract.py --runxfail -ra -p no:cacheprovider --tb=no
# -> 26 failed, 12 passed in 5.18s, exit code 1

# 4. Full repository test suite on arena/c1c7c4b5-arion (zero production changes)
.venv/bin/python -m pytest -ra -p no:cacheprovider
# -> 2075 passed, 2 skipped, 38 xfailed in 208.06s, exit code 0
```

### Evidence Files in Workspace
- `docs/agent22-round3-verification-audit.md` — This Round 3 verification contract & candidate audit report
- `tests/test_agent22_verification_contract.py` — 38 focused deterministic regression tests (`VF-01`–`VF-26` + `VC-01`–`VC-12`)
- `scripts/audit_agent22_verification_matrix.py` — Standalone 26-probe JSON reproduction runner
- `docs/agent_reports/evidence/agent22-verification-matrix.json` — Verbatim 26-probe JSON output on `main@77dad38`
- `docs/agent_reports/evidence/agent22-round3-candidate-comparison.json` — Verbatim cross-candidate verification results (`main@77dad38`, `PR #31 @ baa315b885`, `PR #30 @ 0b00b323a6`, `Agent 3 @ f10fda73f2`, `Agent 10 @ f52539d144`)
- `docs/agent_reports/evidence/agent22-test-summary.txt` — Verbatim local pytest transcripts (focused normal, focused `--runxfail`, and full repository suite)
