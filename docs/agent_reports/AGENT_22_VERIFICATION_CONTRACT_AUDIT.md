# Agent 22 — Verification Contract Audit Report

- **Agent:** Agent 22 — Verification Contract Auditor (Round 2.3)
- **Date:** 2026-12-04 (UTC)
- **Isolated Working Branch:** `arena/c1c7c4b5-arion`
- **Baseline `main` Commit:** `77dad38ed05e4992a471f86c205a626e96ab81a0`
- **Candidate Comparison Commit (Read-Only Evaluation):** `arena/851b650e-arion` @ `113b788ff6edb4a64d45cff3b113311a730c575a` (PR #30, Agent 6)
- **Production Code Modified (`arion/`):** **None (`0` files, `0` lines changed)**
- **Deliverables in Branch:**
  - `docs/agent_reports/AGENT_22_VERIFICATION_CONTRACT_AUDIT.md` (this report + Verification Failure Matrix)
  - `tests/test_agent22_verification_contract.py` (18 strict-`xfail` desired-invariant gates + 10 enforced passing boundary controls)
  - `scripts/audit_agent22_verification_matrix.py` (standalone offline JSON reproduction runner for `VF-01`–`VF-18`)
  - `docs/agent_reports/evidence/agent22-verification-matrix.json` & `docs/agent_reports/evidence/agent22-test-summary.txt`

---

## 1. Executive Verdict

**Arion does not verify actual outcomes; it checks narrow structural shapes and capability-echoed arithmetic.**

Across all four mandated audit areas on `main` (`77dad38ed05e4992a471f86c205a626e96ab81a0`), **18 distinct verification-contract defects (`VF-01`–`VF-18`) were reproduced end-to-end** through the real `ArionEngine`, `CapabilityRegistry`, `PlanSchema`/`PlanValidator`, `GoalManager`, and `Memory` pipeline:

1. **HTTP Status & Transport Contract (`VF-01`–`VF-04`):** `http.get` verifies via `schema_keys(["status", "body"])`. An **HTTP 500 response carrying a valid JSON body** (`VF-01`), a transient **HTTP 503** that short-circuits `retry_safe` retry (`VF-02`), a **bare HTTP 302 without `Location`** (`VF-02`), and a **same-origin 302 redirect from a JSON API endpoint to an HTML `/sso/login` page returning HTTP 200** (`VF-03`) all emit `verification.passed` and promote the Step, Task, Goal, and Episode to `SUCCEEDED`/`COMPLETED` with high-confidence reflections. Additionally, `StdlibHttpTransport.get` omits the `> max_bytes` overflow check on `urllib.error.HTTPError` responses (returning `max_bytes + 1` bytes) and silently replaces invalid UTF-8 bytes with `U+FFFD` (`VF-04`).
2. **Timeouts, Malformed Responses, Missing Evidence & Unverifiable Results (`VF-05`–`VF-11`):**
   - A timeout (`CapabilityError`) on Attempt 1 followed by HTTP 504 on Attempt 2 verifies `SUCCEEDED`, and a dual-attempt timeout on Cycle 1 followed by memory-guided `SKIPPED` on Cycle 2 completes the Goal with zero capability executions (`VF-05`).
   - `ArionEngine._execute_attempts` leaks `verify_failed` and `exec_error` across retry attempts, overwriting an Attempt-2 socket timeout with Attempt-1's `"verification failed"` error and emitting stale `capability.executed(success=False)` events out of order (`VF-06`).
   - `normalize_observation` accepts `NaN` and `±Infinity` (`VF-07`); `schema_keys` accepts `None` and internally contradictory values (`VF-08`); `PlanSchema` accepts `schema_keys(keys=[])` which passes `_verify()` on an empty `{}` observation (`VF-09`).
   - **ADR-060 D5's `PlanStep.verification_absent` guard self-destructs on SQLite persistence (`VF-10`):** `PlanStep.to_dict()` drops `verification_absent` and writes `"non_empty"`, so stored mutating plans without a `"verification"` field execute under shape-only `"non_empty"` after `claim_task_for_plan` -> `load_task`.
   - `episode.verification["unverifiable"]` is unreachable in engine runs, `episode.verification["failed"]` conflates authorization denials and pre-verification timeouts with verification failures, and a mutating `ActionSpec` with an unknown `default_verification` **executes its external side effect before failing** (`VF-11`).
3. **Verification Reporting Success After Capability Failure (`VF-12`–`VF-14`):** Error-shaped observations (`{"ok": False, "error": "..."}`) pass `"non_empty"` even on undeclared mutations (`VF-12`); missing `.git/HEAD` and corrupted reflogs silently return `commits=[]` and pass `schema_keys(["commits"])` (`VF-13`); and a `CapabilityError` on `"read missing_audit.txt"` triggers Cycle-2 guidance substitution to `filesystem.read/list(".")` with downgraded `non_empty` verification, emitting `verification.passed` and completing the failed goal (`VF-14`).
4. **Evidence Not Bound to Exact Action or Expected Result (`VF-15`–`VF-18`):** Contrary to ADR-060 D6 and Invariant 7, **neither `write_verified` nor `append_verified` binds `result["path"]` to `step.params["path"]`** (`VF-15`), both accept Python `bool` values (`False == 0`, `True == 1`) for integer byte counts and negative `prior_size` (`VF-16`), both compare `len(content.encode("utf-8"))` against capability-computed in-memory `len(data)` without post-mutation `stat()`, read-only policies ignore mismatched `path`/`action`/`capability` (`VF-17`), and unsupported `delete`/`rename` goals complete when only a `read` step is verified (`VF-18`).

**Cross-check against Agent 6's candidate branch (`arena/851b650e-arion` @ `113b788ff6edb4a64d45cff3b113311a730c575a`, PR #30):** Running the identical 18-probe harness in an ephemeral out-of-tree evaluation confirmed that **6 of 18 (`VF-01`, `VF-02`, `VF-05`, `VF-07`, `VF-14` [exact token], `VF-18`) are closed on PR #30**, whereas **12 of 18 (`VF-03`, `VF-04`, `VF-06`, `VF-08`, `VF-09`, `VF-10`, `VF-11`, `VF-12`, `VF-13`, `VF-15`, `VF-16`, `VF-17`) still reproduce on PR #30**.

---

## 2. Environment & Reproducible Commands

- **Repository:** `yashmitvats1-hash/Arion` (`/home/user/Arion`)
- **Branch:** `arena/c1c7c4b5-arion` (branched from `main` @ `77dad38ed05e4992a471f86c205a626e96ab81a0`)
- **Runtime:** Python `3.11.2`, Linux x86_64; `pytest 9.2.0`, `pluggy 1.7.0`, `iniconfig 2.3.1`, `packaging 26.4`
- **External Network / Live Provider:** None used (`FakeTransport`, monkeypatched `urllib.request.build_opener`, and scripted deterministic `ModelRouter` only)

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'

# 1. Standalone JSON verification failure matrix (18 probes; exit 0 = all 18 defects reproduced on baseline)
.venv/bin/python scripts/audit_agent22_verification_matrix.py

# 2. Focused regression suite (10 enforced controls PASS, 18 strict-xfail desired-invariant gates XFAIL; exit 0)
.venv/bin/python -m pytest tests/test_agent22_verification_contract.py -ra -p no:cacheprovider

# 3. Prove every strict-xfail gate genuinely fails on baseline defects (--runxfail: 18 failed, 10 passed; exit 1)
.venv/bin/python -m pytest tests/test_agent22_verification_contract.py --runxfail -ra -p no:cacheprovider

# 4. Full repository test suite with Agent 22 regression file present
.venv/bin/python -m pytest -ra -p no:cacheprovider
```

| Suite | Collected | Passed | Skipped | XFailed (strict) | Failed | Errors | Duration | Exit |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Standalone matrix (`scripts/audit_agent22_verification_matrix.py`) | 18 probes | 18 reproduced | 0 | — | 0 | 0 | 2.70s | 0 |
| Focused suite (`tests/test_agent22_verification_contract.py`) | 28 | 10 | 0 | 18 | 0 | 0 | 3.46s | 0 |
| Focused suite with `--runxfail` | 28 | 10 | 0 | 0 | 18 | 0 | 3.34s | 1 |
| Existing verification + Issue #18 suites | 59 | 47 | 0 | 12 | 0 | 0 | 2.79s | 0 |
| Full repository suite (`pytest -ra -p no:cacheprovider`) | 2105 | 2073 | 2 | 30 | 0 | 0 | 201.29s | 0 |

---

## 3. End-to-End Verification Pipeline Map

Every step outcome in Arion traverses eight code boundaries:

1. **Model Plan Schema (`arion/intelligence/plan_schema.py:51, 84-94, 245-256`):** Restricts model-proposed `verification.policy` to `("non_empty", "schema_keys")`; permits `schema_keys` with empty `keys: []`.
2. **Model Plan Validator (`arion/intelligence/plan_validator.py:128-184`):** Secondary early pass calling `resolve_verification_policy(spec, s.verification)` for model plans only (`DeterministicPlanner` and stored plans bypass `PlanValidator`). Misrecords `"capability": spec.name` instead of `s.capability` in `verification_normalized` provenance (`plan_validator.py:178`).
3. **PlanStep Serialization (`arion/state/models.py:103, 119, 129, 145-161`):** `PlanStep.from_dict` substitutes `"non_empty"` when `"verification"` is missing and sets transient `verification_absent=True`, which `PlanStep.to_dict()` **omits**.
4. **Registry Policy Resolution (`arion/capabilities/registry.py:384-471`):** `KNOWN_VERIFICATION_POLICIES = {"non_empty", "schema_keys", "write_verified", "append_verified"}`. `resolve_verification_policy` enforces `spec.default_verification` on mutating actions if present (without checking `default_policy in KNOWN_VERIFICATION_POLICIES` at line 456), allows `"non_empty"`/`"schema_keys"` on mutating actions when `default_verification` is `None` (line 458), and honours any explicit policy on read-only actions (line 452).
5. **Engine Step Normalization (`arion/orchestration/engine.py:4352, 5000-5068`):** `_normalize_step_verification` runs before authorization and capability execution.
6. **Observation Normalization (`arion/capabilities/observations.py:39-81`, called at `engine.py:4864`):** `normalize_observation` checks `Mapping`, string keys, acyclicity, and `MAX_DURABLE_OBSERVATION_BYTES` (`8_000_000`), but calls `json.dumps(dict(value))` **without `allow_nan=False`** (line 64).
7. **Step Verification Chokepoint (`arion/orchestration/engine.py:4917-4940, 5070-5126`):** `_verify(task, step)` is the sole promoter to `StepStatus.SUCCEEDED`, implementing four branches (`non_empty`, `schema_keys`, `write_verified`, `append_verified`) plus fail-closed `else`.
8. **Task, Goal & Memory Propagation (`arion/orchestration/engine.py:3003-3013`, `arion/cognition/progress.py:386-396`, `arion/memory/lifecycle.py:24-44, 106-120`, `arion/memory/reflector.py:67-71`):** Engine completes a Task when no `PENDING` steps remain (`SUCCEEDED` and `SKIPPED` treated alike); `DeterministicProgressEvaluator` completes the Goal when `expected_indices.issubset(latest_succeeded | latest_skipped)`; `build_episode_from_task` derives `episode.outcome` and `episode.verification` from `TaskStatus` and `StepStatus`; `DeterministicReflector` stamps `"All planned steps succeeded and passed verification."` (`confidence="high"`) on every `outcome == "completed"` episode.

---

## 4. Verification Failure Matrix (`VF-01` – `VF-18`)

All 18 entries below are **empirically reproduced defects** on `main` (`77dad38ed05e4992a471f86c205a626e96ab81a0`). Column **PR #30 (`113b788`)** records the empirical result of running `scripts/audit_agent22_verification_matrix.py` against Agent 6's candidate branch.

| ID | Audit Area | Sev | Exact Source Locations (`main@77dad38`) | Failure Mode & Falsified Verification Contract | Reachability / Preconditions | `main` (`77dad38`) | PR #30 (`113b788`) | Prior ID / Novelty | Regression Gate |
|---|---|---|---|---|---|---|---|---|---|
| `VF-01` | Area 1: HTTP 500 + valid body | High | `http.py:107-109, 208`; `planner.py:85`; `engine.py:5076-5080` | `StdlibHttpTransport` converts `HTTPError(500)` into `HttpResponse(500, body=...)`; `schema_keys(["status","body"])` checks key presence only, promoting HTTP 500 with valid JSON body (`{"status":"ok","orders":[...]}`) to `SUCCEEDED`, Goal `COMPLETED`, and high-confidence reflection. | `http:get` scope + `UrlBoundary` opt-in | **REPRODUCED** | Fixed (`http_status_ok`) | Extends Issue #18 `F04` to valid-JSON 500 | `test_vf01_*` |
| `VF-02` | Area 1: HTTP non-2xx & retry | High | `http.py:246-256`; `engine.py:4917-4940, 5076-5080` | Transient HTTP 503 passes `_verify` on Attempt 1, **short-circuiting `retry_safe=True` Attempt 2** (which would return 200) and locking in 503 as `COMPLETED`; HTTP 302 with missing `Location` header breaks redirect loop and completes with `status=302, body=""`. | `http:get` opt-in | **REPRODUCED** | Fixed (`http_status_ok`) | **New** (retry short-circuit + bare 302) | `test_vf02_*` |
| `VF-03` | Area 1 & 4: HTTP redirect semantics | Med | `http.py:246-270, 281-289`; `engine.py:5076-5080` | Same-origin `302` redirect from `/api/v1/financials.json` to `/sso/login` returning `200 OK` HTML (`text/html`) passes verification (`schema_keys` on `main`, `http_status_ok` on PR #30) with mismatched `result["url"]` and HTML login body. | `http:get` opt-in; same-origin SSO/error redirect | **REPRODUCED** | **STILL REPRODUCED** | **New** | `test_vf03_*` |
| `VF-04` | Area 1 & 2: HTTP transport bounds/UTF-8 | Med | `http.py:99-104` vs `107-109` | `StdlibHttpTransport.get` enforces `if len(data) > max_bytes: raise CapabilityError` on 2xx but **omits the check on `HTTPError`**, returning `max_bytes + 1` bytes; both paths use `decode("utf-8", errors="replace")`, silently corrupting binary/truncated UTF-8 into `U+FFFD`. | Direct `StdlibHttpTransport` / `http:get` opt-in | **REPRODUCED** | **STILL REPRODUCED** | **New** | `test_vf04_*` |
| `VF-05` | Area 2: Timeouts | High | `http.py:112-113`; `engine.py:4875-4930, 3003-3011`; `guidance.py:446-462` | (a) Timeout (`CapabilityError`) on Attempt 1 + HTTP 504 on Attempt 2 passes `schema_keys` and clears `step.error`; (b) dual-attempt timeout on Cycle 1 creates `avoid` guidance that skips the step on Cycle 2 and marks Goal/Episode `COMPLETED` (`0` executions on Cycle 2). | `http:get` opt-in + timeout | **REPRODUCED** | Fixed (`http_status_ok` + `work_skipped`) | Combines `F03`+`F04` on timeouts | `test_vf05_*` |
| `VF-06` | Area 2: Retry timeout/verify leakage | Med | `engine.py:4825-4982` (`verify_failed`, `exec_error`, `step.error`) | `verify_failed` and `exec_error` are never reset per retry attempt: (A) Attempt-1 verify fail + Attempt-2 timeout overwrites timeout with `"verification failed"` and emits bogus `verification.failed` on Attempt 2; (B) Attempt-1 timeout + Attempt-2 verify fail emits stale `capability.executed(success=False)` after Attempt 2's `capability.executed(success=True)`. | Any `retry_safe=True` action (`max_attempts>=2`) | **REPRODUCED** | **STILL REPRODUCED** | **New** | `test_vf06_*` |
| `VF-07` | Area 2: Malformed non-finite floats | Med | `observations.py:64` (`json.dumps` without `allow_nan=False`) | `NaN`, `Infinity`, and `-Infinity` pass `normalize_observation`, pass `_verify()`, and persist into SQLite `tasks`/`checkpoints`. | Buggy/extension capability returning non-finite float | **REPRODUCED** | Fixed (`allow_nan=False`) | Issue #18 `F12` | `test_vf07_*` |
| `VF-08` | Area 2: Malformed/null values | High | `engine.py:5076-5080` | `schema_keys` checks `k in result` only: `{"content": None, "results": "not_a_list", "count": -999}` passes `_verify()` despite null payload, wrong container type, and contradictory count. (In PR #30, `http_status_ok` even passes `{"status": 200}` when `"body"` is absent or `None`.) | Any capability or extension under `schema_keys` | **REPRODUCED** | **STILL REPRODUCED** | Extends `R21-C07` | `test_vf08_*` |
| `VF-09` | Area 2: Missing evidence (`keys=[]`) | High | `plan_schema.py:88-91`; `engine.py:5076-5080` | `PlanSchema` accepts `{"policy": "schema_keys", "args": {"keys": []}}`; `_verify()` computes `missing = []` and returns `True` on an **empty `{}` observation** (`0` evidence fields). | Model-backed planning or stored plan | **REPRODUCED** | **STILL REPRODUCED** | Aligns with `R21-C07` | `test_vf09_*` |
| `VF-10` | Area 2: Missing verification on stored mutation | High | `models.py:119, 129, 159-160`; `engine.py:2758-2791, 2841, 5019`; `registry.py:458` | Stored mutating plan omitting `"verification"` sets `verification_absent=True` in `from_dict`, then immediately saves `to_dict()` (`"non_empty"`, omitting `verification_absent`) via `claim_task_for_plan` and reloads via `load_task` (`verification_absent=False`), **executing the mutation under `"non_empty"`** instead of refusing per ADR-060 D5. | Stored plan in `goal_plans` + custom mutating capability (`default_verification=None`) | **REPRODUCED** | **STILL REPRODUCED** | **New** (breaks ADR-060 D5) | `test_vf10_*` |
| `VF-11` | Area 2: Unverifiable results & pre-exec refusal | Med | `memory/lifecycle.py:106-119`; `registry.py:456` | (a) `episode.verification["unverifiable"]` is unreachable (`[]` even for `{}` under `keys=[]`); (b) permission-denied steps (`_verify` never called) are recorded in `episode.verification["failed"]`; (c) mutating `ActionSpec` with unknown `default_verification={"policy": "move_verified"}` **executes external side effect before failing** instead of firing `verification.refused`. | Default engine (b); model/stored plan (a); extension capability (c) | **REPRODUCED** | **STILL REPRODUCED** | **New** | `test_vf11_*` |
| `VF-12` | Area 3: Error-shaped dict & mutation `non_empty` | High | `engine.py:5073-5080`; `registry.py:384-389, 458` | `{"ok": False, "error": "disk write failed: EIO"}` passes `non_empty`, including on mutating capabilities with `default_verification=None` because `"non_empty" in KNOWN_VERIFICATION_POLICIES`. | Any `non_empty` step (`filesystem.read/list` or custom capability) | **REPRODUCED** | **STILL REPRODUCED** | Extends `R21-C07` to mutations | `test_vf12_*` |
| `VF-13` | Area 3: Silent git/fs degradation | Med | `git.py:110-139, 180-188`; `filesystem.py:115-119` | `GitLogCapability._log` silently skips corrupted reflog lines and missing `.git/HEAD`/`.git/logs/HEAD`, returning `{"commits": [], "current_branch": None}` which passes `schema_keys(["commits"])` and completes git-history goals. | Default `git:read` on incomplete/corrupt `.git` | **REPRODUCED** | **STILL REPRODUCED** | **New** | `test_vf13_*` |
| `VF-14` | Area 3 & 4: Capability failure -> substituted verify | High | `memory/guidance.py:386-438`; `engine.py:3003-3011`; `progress.py:386-396` | After `CapabilityError` on `"read missing_audit.txt"` in Cycle 1, Cycle 2 substitutes `filesystem.read/list(".")` and downgrades verification to `non_empty`, emitting `verification.passed` and completing `"read missing_audit.txt"` while target file does not exist. | Default read-only + prior `list "."` episode | **REPRODUCED** | Partial (`_goal_names_resource` token heuristic; see §7.6) | Related to PR #30 Path B | `test_vf14_*` |
| `VF-15` | Area 4: Unbound `write_verified` & `append_verified` | High | `engine.py:5081-5113`; `write.py:122-127`; `append.py:120-127` | Neither `write_verified` nor `append_verified` checks `result.get("path") == step.params.get("path")`: reporting `"path": "wrong_target.txt"` (or omitting `"path"`) passes verification for `"intended.txt"`, directly violating ADR-060 D6 & Invariant 7. | Custom/buggy write/append capability or altered observation | **REPRODUCED** | **STILL REPRODUCED** | **New** (violates ADR-060 D6) | `test_vf15_*` |
| `VF-16` | Area 4 & 2: Bool-as-int & negative size | Med | `engine.py:5088, 5104-5106` | `bool(result.get("written"))` accepts `"false"` (non-empty string); `isinstance(size, int)` accepts `True` (`== 1`) and `False` (`== 0`); `append_verified` accepts negative `prior_size=-5, appended_bytes=True, size=-4`. | Buggy capability / malformed observation | **REPRODUCED** | **STILL REPRODUCED** | **New** | `test_vf16_*` |
| `VF-17` | Area 4: Unbound read verification & validator provenance | Med | `engine.py:5073-5080`; `plan_validator.py:178` | `schema_keys` ignores `result["path"] != step.params["path"]`, `result["action"] != step.action`, and `result["capability"] != step.capability`; `PlanValidator._normalize_verification` records `spec.name` (`"write"`) instead of `"filesystem.write"` in `guidance[0]["capability"]`. | Model planning (`PlanValidator`) / buggy read capability | **REPRODUCED** | **STILL REPRODUCED** | **New** | `test_vf17_*` |
| `VF-18` | Area 4: Missing goal-level outcome check | High | `planner.py:138-153`; `model_planner.py`; `plan_validator.py:109-148`; `progress.py:386-396` | Deterministic `"delete secret.txt"` and model-planned `"rename source.txt to archived.txt"` execute `filesystem.read/read`, pass `schema_keys(["content"])`, and mark Goal `COMPLETED` while `secret.txt` remains and `archived.txt` is absent. | Default read-only (`delete`/`rename`) or model planner | **REPRODUCED** | Fixed for regex verbs (`check_goal_coverage`; narrow verb list) | Issue #18 `F01`/`F02` + `delete` | `test_vf18_*` |

### Enforced Baseline Controls (`VC-01` – `VC-10`)

The following verification invariants **do** hold on `main@77dad38` and are pinned as ordinary passing tests in `tests/test_agent22_verification_contract.py` so future fixes cannot weaken them:

| ID | Enforced Invariant | Code Reference | Status on `main@77dad38` |
|---|---|---|---|
| `VC-01` | Unknown policy name on a read-only step fails closed in `_verify()` (`verification.failed`, `TaskStatus.FAILED`). | `engine.py:5117-5119` | **PASS** |
| `VC-02` | In-memory planned mutating step with `default_verification=None` and unknown policy is refused pre-execution (`verification.refused`, `0` capability calls). | `registry.py:461-471`; `engine.py:5020-5048` | **PASS** |
| `VC-03` | Registry `default_verification` (`write_verified`) upgrades a weak planner policy (`non_empty`) and survives `PendingApprovalHandler` human approval + `run_goal` resume. | `registry.py:456`; `engine.py:4352, 5051` | **PASS** |
| `VC-04` | `write_verified` rejects integer byte-count mismatch (`size != expected`) and records `mutation.requires_recovery` for `retry_safe=False`. | `engine.py:5088-5089, 4969-4978` | **PASS** |
| `VC-05` | `append_verified` rejects broken byte arithmetic (`size != prior_size + appended_bytes`) and records `mutation.requires_recovery`. | `engine.py:5103-5110, 4969-4978` | **PASS** |
| `VC-06` | `normalize_observation` rejects non-mappings, non-string nested keys, cyclic references, and payloads exceeding `max_bytes` before `_verify()`. | `observations.py:49-79` | **PASS** |
| `VC-07` | `HttpGetCapability` raises `CapabilityError` on `> max_bytes` 200 responses, cross-origin redirects outside allowlist, `> 5` redirect loops, and URL credentials. | `http.py:239-260, 273-289` | **PASS** |
| `VC-08` | Dual-attempt HTTP transport timeout fails the Cycle-1 task (`TaskStatus.FAILED`, `attempts == 2`, zero `verification.passed` events). | `engine.py:4875-4895` | **PASS** |
| `VC-09` | Verification failure on a `retry_safe=False` action never retries (`attempts == 1`). | `engine.py:4934` | **PASS** |
| `VC-10` | `FilesystemReadCapability._read` fails closed with `CapabilityError` on invalid UTF-8 binary files before verification. | `filesystem.py:95-98` | **PASS** |

---

## 5. Detailed Findings Across Mandated Investigation Areas

### 5.1 HTTP Success and Failure Status Handling (`VF-01` – `VF-04`)

1. **Swallowed `HTTPError` + Shape-Only Verification (`VF-01`):**
   - `StdlibHttpTransport.get` (`arion/capabilities/http.py:107-109`) catches `urllib.error.HTTPError` for every 4xx/5xx status code and returns `HttpResponse(status=exc.code, headers=..., body=...)` instead of raising `CapabilityError`.
   - `HttpGetCapability` (`http.py:208`) and `DeterministicPlanner` (`planner.py:85`) specify `schema_keys` with `keys=["status", "body"]`.
   - When an endpoint returns **HTTP 500 with a valid JSON payload** (e.g., `{"status": "ok", "orders": [{"id": "ord_1", "total": 42}]}` or RFC 7807 problem details), `_verify()` (`engine.py:5076-5080`) checks only `"status" in result and "body" in result` -> `True`. The engine emits `verification.passed`, marks the Task and Goal `COMPLETED`, and records `Episode(outcome="completed")` with `Reflection(confidence="high", why="All planned steps succeeded and passed verification.")`.
2. **Retry Short-Circuit on Transient 503 & Bare 302 Completion (`VF-02`):**
   - Although `http.get` declares `retry_safe=True` (`http.py:204`) and `PlanStep.max_attempts=2` (`models.py:106`), retry on verification failure at `engine.py:4934` only triggers when `_verify()` returns `False`. Because HTTP 503 passes `schema_keys` on Attempt 1, **Attempt 2 is never called**, locking in the transient 503 error instead of recovering on Attempt 2.
   - In `HttpGetCapability.execute` (`http.py:246`), `if resp.status in (301, 302, 303, 307, 308) and location:` breaks out of the redirect loop whenever `Location` is absent or empty, returning `status=302, body=""` which also verifies as `SUCCEEDED`.
3. **Same-Origin Redirect to HTML Login Wall (`VF-03`):**
   - `_redirect_allowed` (`http.py:281-289`) permits any same-origin redirect. When `GET /api/v1/financials.json` redirects (`302`) to `/sso/login` returning `200 OK` with `Content-Type: text/html`, `result["url"]` becomes `https://api.example.test/sso/login` and `result["body"]` contains HTML login markup. Both `main` (`schema_keys`) and PR #30 (`http_status_ok`) verify this as `SUCCEEDED`.
4. **Transport `HTTPError` Byte-Bound Omission & UTF-8 Corruption (`VF-04`):**
   - On 2xx responses (`http.py:99-101`), `StdlibHttpTransport.get` reads `max_bytes + 1` and raises `CapabilityError("response exceeded max_bytes")` if `len(data) > max_bytes`. On `HTTPError` (`http.py:107-109`), it reads `exc.read(max_bytes + 1)` and returns all `max_bytes + 1` bytes without raising. Both branches decode with `errors="replace"`, silently turning binary or truncated multibyte UTF-8 streams into `U+FFFD` replacement characters.

### 5.2 Timeouts, Malformed Responses, Missing Evidence & Unverifiable Results (`VF-05` – `VF-11`)

1. **Timeouts Turning Into Completion (`VF-05`) & Retry State Leakage (`VF-06`):**
   - Transport timeouts raise `CapabilityError("http get failed: timed out")` (`http.py:112-113`). While two consecutive timeouts fail Cycle 1 (`VC-08`), (a) Timeout on Attempt 1 + HTTP 504 on Attempt 2 completes as `SUCCEEDED`, and (b) Cycle-1 dual timeout generates `avoid` guidance that skips the step on Cycle 2 and marks the Goal `COMPLETED` (`VF-05`).
   - In `ArionEngine._execute_attempts` (`engine.py:4724-4725, 4825-4982`), `verify_failed` and `exec_error` are initialized once before the `while step.attempts < step.max_attempts:` loop and never cleared per attempt (`VF-06`):
     - If Attempt 1 fails `_verify()` (`verify_failed=True`, `step.error="verification failed"`) and Attempt 2 raises a timeout `CapabilityError` (`exec_error="socket timed out"`), line 4954 (`step.error = step.error or exec_error`) **discards `exec_error`** because `step.error` is already truthy, and line 4963 emits `verification.failed` for Attempt 2.
     - Conversely, if Attempt 1 raises a timeout `CapabilityError` and Attempt 2 returns an observation that fails `_verify()`, line 4955 (`if exec_error is not None:`) emits a stale `capability.executed(success=False, error="socket timed out")` *after* Attempt 2's `capability.executed(success=True)`.
2. **Malformed Responses (`VF-07`, `VF-08`, `VF-16`):**
   - `normalize_observation` (`observations.py:64`) calls `json.dumps(dict(value))` with Python's default `allow_nan=True`, admitting `NaN` and `±Infinity` into `_verify()` and SQLite (`VF-07`).
   - `schema_keys` (`engine.py:5076-5080`) checks `k not in result` only; `{"content": None, "results": "not_a_list", "count": -999}` passes (`VF-08`).
   - `write_verified` and `append_verified` (`engine.py:5088, 5104-5106`) test `isinstance(..., int)` without `not isinstance(..., bool)` and test `bool(result.get("written"))` instead of `is True`, accepting `{"written": "false", "size": True}` for 1-byte writes, `{"written": "error", "size": False}` for 0-byte writes, and negative `prior_size=-5, size=-4` for appends (`VF-16`).
3. **Missing Evidence (`VF-09`, `VF-10`):**
   - `PlanSchema.validate_verification_spec` (`plan_schema.py:88-91`) accepts `{"policy": "schema_keys", "args": {"keys": []}}`, which passes `_verify()` on `{}` (`VF-09`).
   - `PlanStep.verification_absent` (`models.py:119, 159-160`) is lost whenever a task is persisted to SQLite (`claim_task_for_plan` at `engine.py:2791` or `AWAITING_APPROVAL` at `engine.py:3099`) and reloaded (`load_task` at `engine.py:2841`), converting missing verification on a stored mutating plan into an explicit `"non_empty"` request that `resolve_verification_policy` (`registry.py:458`) honours (`VF-10`).
4. **Unverifiable Results & Pre-Execution Refusal (`VF-11`):**
   - `build_episode_from_task` (`memory/lifecycle.py:113-119`) populates `verification["unverifiable"]` only when `s.status == StepStatus.SUCCEEDED and (s.verification is None or not s.verification.policy)`. Because `_verify()` returns `False` for empty/unknown policies, `unverifiable` is always `[]` for engine-executed tasks — even when `schema_keys(keys=[])` passed on `{}`.
   - `verification["failed"]` (`lifecycle.py:108`) includes every `StepStatus.FAILED` step, falsely classifying `permission.denied`, `approval.denied`, `verification.refused`, and `CapabilityError` exceptions as verification failures.
   - `resolve_verification_policy` (`registry.py:456`) returns `default_policy` for mutating actions without checking `default_policy in KNOWN_VERIFICATION_POLICIES`. A mutating capability declaring an unimplemented policy (e.g. `move_verified`) **executes its side effect first** and fails only afterward in `_verify()`.

### 5.3 Verification Reporting Success After Capability Failure (`VF-12` – `VF-14`)

Beyond HTTP 4xx/5xx (`VF-01`/`VF-02`) and timeout recovery/skip paths (`VF-05`), three additional mechanisms produce `verification.passed` after capability failure:

1. **In-Band Error Payloads (`VF-12`):** Capabilities returning structured failure dicts (`{"ok": False, "error": "disk write failed: EIO"}`) instead of raising `CapabilityError` satisfy `non_empty` (`bool(result) is True`) — including mutating capabilities with `default_verification=None` because `"non_empty"` is in `KNOWN_VERIFICATION_POLICIES`.
2. **Silent Metadata/Directory Degradation (`VF-13`):** `GitLogCapability._log` (`git.py:110-139`) returns `{"commits": [], "current_branch": None}` when `.git/HEAD` is missing and all `.git/logs/HEAD` lines are corrupted (`< 5` whitespace fields), passing `schema_keys(["commits"])`. Similarly, `FilesystemReadCapability._list` (`filesystem.py:115-119`) catches `OSError` per entry and returns `{"entries": []}`, passing `non_empty`.
3. **Post-Failure Guidance Action Substitution + Verification Downgrade (`VF-14`):** When `filesystem.read/read("missing_audit.txt")` fails with `CapabilityError`, Cycle 2 `apply_guidance_to_steps` (`memory/guidance.py:406-438`) substitutes a previously successful `filesystem.read/list(".")` action and overwrites `step.verification` from `schema_keys(["content"])` to `non_empty`. `_verify()` then legitimately emits `verification.passed` on the directory listing, and Arion marks `"read missing_audit.txt"` `COMPLETED`.

### 5.4 Evidence Binding to Exact Action and Expected Result (`VF-15` – `VF-18`)

1. **Unbound `write_verified` and `append_verified` (`VF-15`) & Tautological Size Echo:**
   - `_verify()` (`engine.py:5081-5113`) never checks `result.get("path") == step.params.get("path")`. An observation reporting `"path": "wrong_target.txt"` (or omitting `"path"` altogether) passes verification for `"intended.txt"`.
   - Furthermore, `FilesystemWriteCapability._write` (`write.py:98, 125`) computes `"size": len(data)` from `content.encode("utf-8")` in memory without `stat()`ing `target` after `tmp.replace(target)`, and `FilesystemAppendCapability._append` (`append.py:114, 126`) computes `"size": prior_size + len(data)` arithmetically without post-write `stat()` or `fsync()`. Thus `_verify()` compares `len(content.encode("utf-8"))` against the identical expression computed in memory by the capability.
2. **Unbound Read-Only Verification & Provenance Mismatch (`VF-17`):**
   - `schema_keys` and `non_empty` never verify `result.get("path")`, `result.get("repo")`, `result.get("directory")`, `result.get("url")`, `result.get("capability")`, or `result.get("action")`.
   - `PlanValidator._normalize_verification` (`plan_validator.py:178`) writes `"capability": spec.name` (e.g., `"write"`) instead of the capability name (`"filesystem.write"`), diverging from `ArionEngine._normalize_step_verification` (`engine.py:5055`).
3. **Absence of Goal-Level Outcome Verification (`VF-18`):**
   - Unsupported `"delete secret.txt"` (`DeterministicPlanner` fallback regex) and model-planned `"rename source.txt to archived.txt"` (`RealModelPlanner`) execute `filesystem.read/read`, pass `schema_keys(["content"])`, and complete the Goal while `secret.txt` still exists and `archived.txt` does not exist.

---

## 6. Epistemic Classification & Limitations (Rules 3 & 4)

### 6.1 Reproduced Defects
- **On baseline `main` (`77dad38ed05e4992a471f86c205a626e96ab81a0`):** All **18 defects (`VF-01`–`VF-18`)** are deterministically reproduced by `scripts/audit_agent22_verification_matrix.py` and `tests/test_agent22_verification_contract.py --runxfail`.
- **On Agent 6 candidate `arena/851b650e-arion` (`113b788ff6edb4a64d45cff3b113311a730c575a`):** **12 defects (`VF-03`, `VF-04`, `VF-06`, `VF-08`, `VF-09`, `VF-10`, `VF-11`, `VF-12`, `VF-13`, `VF-15`, `VF-16`, `VF-17`)** remain reproduced; **6 (`VF-01`, `VF-02`, `VF-05`, `VF-07`, `VF-14` [exact token], `VF-18` [matched verb])** do not reproduce in their baseline form (with residual gaps noted in §7).

### 6.2 Suspected Defects (Design-Level / Live-Environment Vulnerabilities)
- **`SD-01` — Lack of Post-Mutation Kernel `stat()` / `fsync()` in `write.py` and `append.py`:** Because `write.py:125` and `append.py:126` return arithmetic byte counts from the in-memory `bytes` buffer rather than `os.fstat()`/`Path.stat()` after flush/replace, a silent short write or post-replace truncation on a network/quota-constrained filesystem would still satisfy `write_verified`/`append_verified`. (Classified as *suspected* for shipped capabilities because Python's `write_bytes`/`fh.write` normally raises `OSError` on local POSIX filesystems; reproduced via stubbed observations in `VF-15`/`VF-16`.)
- **`SD-02` — `ModelReflector` Outcome Contradiction (`arion/memory/model_reflector.py:82`, `reflection_schema.py`):** `validate_reflection_dict` validates JSON shape and forbidden keys only; a live or compromised LLM reflector can emit `"why": "All steps passed verification"` with `confidence="high"` for an episode whose `outcome == "failed"` and `verification["passed"] == []`.

### 6.3 Untested Assumptions & Simulation Caveats (Rule 3)
- All HTTP probes (`VF-01`–`VF-05`, `VC-07`, `VC-08`) use `FakeTransport`, `SequenceHttpTransport`, or monkeypatched `urllib.request.build_opener`. They prove **engine and transport-wrapper contract behavior**, **not** live TLS certificate validation, DNS rebinding resistance, chunked-transfer encoding edge cases, or socket-level OS timeout behavior against real servers.
- Model-planner probes (`VF-09`, `VF-17`, `VF-18`) use `PlanSchema.from_dict` or a scripted `ModelRouter`, **not** a live LLM endpoint (`tests/smoke/test_live_provider.py` remains skipped without `ARION_LLM_*` credentials).
- Custom capability probes (`VF-06`–`VF-12`, `VF-15`–`VF-17`) register minimal `ActionSpec`-compliant capabilities in disposable test registries to isolate verification-boundary invariants that shipped capabilities do not trigger on happy paths.

---

## 7. Evidence-Backed Disagreements with Prior Reports & Candidate Fixes (Rule 8)

1. **Disagreement with ADR-060 §3/D5 and `tests/test_verification_authority.py:139-158` (`VF-10`):**
   - *Prior claim:* ADR-060 §3 concluded that keeping `PlanStep.verification_absent` unserialized in `PlanStep.to_dict()` safely closes missing-verification rehydration for mutating actions with zero schema changes.
   - *Counter-evidence (`VF-10`):* `test_verification_authority.py` tested `PlanStep.from_dict()` only in memory. In real engine execution (`engine.py:2758-2791` -> `2841`), `_ensure_task_for_goal` saves the rehydrated `Task` via `claim_task_for_plan` (writing `"verification": {"policy": "non_empty"}` and dropping `verification_absent`), and `_run_task_owned` reloads it via `storage.load_task` with `verification_absent=False` *before* `_execute_step` runs. The undeclared mutation then executes and completes under `"non_empty"`.
2. **Disagreement with ADR-060 D5 & `tests/test_verification_engine_authority.py:254-269` (`VF-12`, `VF-09`):**
   - *Prior claim:* `registry.py:469` states *"refusing to execute a mutation under shape-only verification (ADR-060 D5, fail closed)"*, while `test_custom_mutation_with_explicit_known_policy_still_executes` asserts that a mutation with `default_verification=None` and `VerificationPolicy("non_empty")` **should** execute and succeed.
   - *Counter-evidence:* Placing `"non_empty"` and `"schema_keys"` inside `KNOWN_VERIFICATION_POLICIES` without separating **mutation-grade semantic policies** from **shape-only policies** directly contradicts ADR-060 Invariant 10 and lets `{"ok": False, "error": "EIO"}` (`VF-12`) or `schema_keys(keys=[])` on `{}` (`VF-09`) complete a mutation as `SUCCEEDED`.
3. **Disagreement with ADR-060 §10.1 ("D1–D6 shipped in M7-A") (`VF-15`, `VF-16`):**
   - *Prior claim:* ADR-060 §10.1 states D6 (*"Evidence must bind to the declared parameters"*) shipped in M7-A.
   - *Counter-evidence (`VF-15`, `VF-16`):* `write_verified` and `append_verified` (`engine.py:5081-5113`) check **zero** resource parameters (`result["path"]` is ignored) and accept `bool` values (`True`/`False`) as integer byte sizes plus negative `prior_size`.
4. **Disagreement with ADR-060 D9 & PR #30 `arion/memory/lifecycle.py:31-43` (`VF-11`):**
   - *Prior claim:* `episode.verification["unverifiable"]` captures steps where *"a capability returned successfully and nothing established that the intended outcome occurred"*.
   - *Counter-evidence (`VF-11`):* Because `_verify()` fails closed when `policy` is empty, `unverifiable` is permanently `[]` on every engine-run task (even `schema_keys(keys=[])` on `{}` lands in `verification["passed"]`), while `episode.verification["failed"]` falsely includes permission-denied and timed-out steps that never reached `_verify()`. Also, `resolve_verification_policy` (`registry.py:456`) fails to check `default_policy in KNOWN_VERIFICATION_POLICIES`, allowing mutations with unknown registry defaults to execute side effects before failing.
5. **Disagreement with PR #30's `http_status_ok` Implementation (`PR #30 engine.py:5693-5705`) (`VF-03`, `VF-04`, `VF-08`):**
   - *Prior claim:* PR #30 marks F04 closed via `http_status_ok`.
   - *Counter-evidence:* While `http_status_ok` closes `VF-01` and `VF-02`, its implementation checks **only** `low <= status <= high`: (a) it drops even `"body" in result` so `{"status": 200}` with missing or `None` body passes; (b) `isinstance(low, int) and isinstance(high, int)` omits `not isinstance(..., bool)`; (c) same-origin redirects from JSON endpoints to `200 OK` HTML login walls still pass (`VF-03`); and (d) `StdlibHttpTransport.get`'s missing `> max_bytes` check on `HTTPError` remains untouched (`VF-04`).
6. **Disagreement with PR #30's `_goal_names_resource` Substitution Guard (`PR #30 guidance.py:316-328`) (`VF-14`):**
   - *Prior claim:* PR #30 closes Path B (guidance substituting `list .` for a failed `read`) via exact whitespace-token matching in `_goal_names_resource`.
   - *Counter-evidence:* Token splitting with `.strip(".,;:!?\"'()[]{}")` misses markdown backticks (``read `notes.txt` ``), relative path normalization (`"read ./notes.txt"` when a model planner normalizes `params["path"] = "notes.txt"`), uppercase URL hosts, and indirect goal descriptions (`"read the changelog in docs"` -> `docs/CHANGELOG.md`). Verification and goal-completion evaluation — not string tokenization inside `guidance.py` — must bind the executed step to the required outcome.

---

## 8. Recommended Verification Contract Invariants (For Remediation & Release Gate)

Without modifying production code or shared architecture in this audit branch, any candidate fix evaluated by Agent 6, Agent 26, and Agent 28 should satisfy:

1. **Strict Type & Non-Null Predicates:** Never use `isinstance(x, int)` without `not isinstance(x, bool)` (`_is_non_neg_int(x)` helper); require `result.get("written") is True` and `result.get("appended") is True`; forbid `schema_keys` with empty `keys` (`len(keys) >= 1`) and reject `None` values for required keys; enforce `json.dumps(..., allow_nan=False)` in `normalize_observation`.
2. **Parameter & Identity Binding (ADR-060 D6):** Every verification policy must bind `result` back to `step.capability`, `step.action`, and all declared `ActionSpec.resources` (`result.get("path") == step.params.get("path")` for `write_verified`, `append_verified`, and `filesystem.read`; post-write `target.stat().st_size` in `write.py`/`append.py`; URL/content-type/redirect provenance checks for `http.get`).
3. **Closed Mutation Policy Set & Durable Absent-Policy Marker (ADR-060 D4/D5):** Separate `MUTATION_VERIFICATION_POLICIES` (`write_verified`, `append_verified`, ...) from shape-only policies (`non_empty`, `schema_keys`); refuse mutating steps before execution whenever the resolved policy is not in `MUTATION_VERIFICATION_POLICIES` (including unknown `ActionSpec.default_verification`); persist `"verification": None` (or explicit `"verification_absent": True`) in `PlanStep.to_dict()` so SQLite round-trips cannot launder missing verification into `"non_empty"`.
4. **Per-Attempt State Isolation in `_execute_attempts`:** Reset per-attempt `attempt_verify_failed` and `attempt_exec_error` at the start of every loop iteration so final `step.error` and emitted audit events accurately reflect the terminal attempt while preserving per-attempt retry history.
5. **Truthful Episode Verification Provenance:** Populate `episode.verification["passed"]` and `episode.verification["failed"]` strictly from actual `_verify()` outcomes (`verification.passed` / `verification.failed`), classify shape-only or unverified observations separately from semantic postcondition verification, and never emit `"All planned steps succeeded and passed verification"` when any required step was skipped, substituted away, or unverified.
