# Identity

- **Agent:** Agent 22 — Verification authority and HTTP-response validator
- **Operation:** ARION — 30-Agent Reliability Operation (`2026-12-05`)
- **Work-order packet:** `docs/coordination/30-agent-work-orders-2026-12-05.md` on `coordination/30-agent-work-orders-2026-12-05` @ `621d3e6eb074811f612563b715a684a7233fbea5`
- **Working branch:** `arena/c1c7c4b5-arion` (branched from `main` @ `77dad38ed05e4992a471f86c205a626e96ab81a0`; prior Round 3 commit `5a2714b6a62e4db4fd3076ed108719086449b555`)
- **Exact SHAs refreshed & inspected (`2026-12-05`):**
  - `main`: `77dad38ed05e4992a471f86c205a626e96ab81a0` (unchanged)
  - `PR #30` (`arena/851b650e-arion`): **`3309d2cc4eb3da5e045891b411a125542179762c`** (**moved** from `0b00b323a61fd9b60dd497566b11b2f56b3c4ca6`; commit `3309d2cc4e` adds Round 3 gates/docs/harness updates only and modifies `0` production files under `arion/`)
  - `PR #31` (`arena/37d122c8-arion`, Agent 6): `baa315b885c34e282ea4e8e450498d5459d59db6` (unchanged)
  - `Agent 3 reference` (`arena/b359d664-arion`): `f10fda73f2b99812beb7847f8ba3ff577a4b96c6` (unchanged)
  - `GitHub Actions runs`: `0` (`total_count: 0`; all verification results below are **local pytest / local script runs**, not CI)
- **Production files modified on `arena/c1c7c4b5-arion`:** `0` (`git diff main -- arion/` is empty; `docs/agent_reports/**` untouched per Rule 12).

---

# Mission and scope

Test every verification policy (`non_empty`, `schema_keys`, `http_status_ok`, `write_verified`, `append_verified`, and unknown/malformed policies) and the end-to-end relationship between HTTP transport status, structured observation body, schema/shape checks, proposer-supplied overrides, and final task/goal completion across `main@77dad38`, `PR #30@3309d2c`, `PR #31@baa315b`, and `Agent 3@f10fda7`.

**Invariants verified:**
1. A legitimate HTTP `200` (and `204` where `2xx` is accepted) under the declared policy **must succeed** (zero false negatives).
2. HTTP error statuses (`400`, `403`, `404`, `500`), malformed/truncated/oversized responses, missing/non-integer statuses, `capability ok=False` / error-shaped envelopes (`R21-C07`), and empty/malformed/unknown structural policies **must fail closed** (zero false positives).
3. A proposer (model output, deterministic fallback, or rehydrated stored task) **cannot override transport or semantic verification authority** — neither by substituting a shape-only policy (`non_empty` / `schema_keys`) nor by widening `http_status_ok` bounds (`max=599`).

**Write-ownership boundary:** Report (`docs/coordination/agent-reports/agent-22-verification-authority-http-validator.md`), standalone probe runner (`scripts/probe_agent22_status_policy_matrix.py`), and standalone pytest proposal (`tests/test_agent22_http_verification_authority.py`) only. No production edits in `arion/**`, no edits to `docs/agent_reports/**`, and no edits to shared gate modules.

---

# Files inspected

| Tree / Ref | Exact SHA | Files Read / Executed | Path Exists at SHA? |
| --- | --- | --- | --- |
| `coordination/30-agent-work-orders-2026-12-05` | `621d3e6eb0` | `docs/coordination/30-agent-work-orders-2026-12-05.md` (lines 1–378) | Yes |
| `main` | `77dad38ed0` | `arion/capabilities/http.py`, `arion/capabilities/registry.py`, `arion/intelligence/plan_schema.py`, `arion/intelligence/plan_validator.py`, `arion/orchestration/engine.py`, `arion/state/models.py`, `tests/test_http_engine_path.py`, `tests/test_verification_authority.py`, `tests/test_verification_engine_authority.py` | Yes (`tests/test_f04_http_status_verification.py` and `tests/test_round21_outcome_truth.py` do **not** exist on `main@77dad38`) |
| `PR #30` (`arena/851b650e-arion`) | `3309d2cc4e` | `arion/capabilities/http.py`, `arion/capabilities/registry.py`, `arion/orchestration/engine.py` (`_normalize_step_verification`, `_verify` lines 5682–5755), `arion/state/models.py`, `tests/test_f04_http_status_verification.py`, `tests/test_issue18_audit_regressions.py`, `tests/test_round21_outcome_truth.py` (`R21-C06`, `R21-C07`), `tests/test_round3_coordination_gates.py`, `docs/agent_reports/ARION_ROUND_3_SUBMISSION_VERDICTS.md`, `docs/agent_reports/evidence/round3-probes/{probe_c06.py,probe_c06_success.py,probe_c07_unknown.py}` | Yes (all paths exist at `3309d2cc4e`) |
| `PR #31` (`arena/37d122c8-arion`) | `baa315b885` | `arion/capabilities/http.py`, `arion/capabilities/registry.py`, `arion/orchestration/engine.py` | Yes (`http_status_ok` and `tests/test_f04_http_status_verification.py` do **not** exist at `baa315b885`) |
| `Agent 3` (`arena/b359d664-arion`) | `f10fda73f2` | `arion/state/outcomes.py`, `arion/capabilities/http.py`, `arion/capabilities/registry.py`, `arion/orchestration/engine.py` | Yes (`SEMANTIC_VERIFICATION_POLICIES` does **not** exist at `f10fda73f2`) |
| GitHub Issues / PRs | Live API | Issue `#18`, Issue `#22` (`F04`), PR `#30`, PR `#31` | Yes |

---

# Method

1. **Ref synchronization & delta isolation:** Refreshed all live refs via GitHub API and `git fetch`; compared `0b00b323a6...3309d2cc4e` on PR `#30` to confirm that `3309d2cc4e` changed only tests/docs (`tests/test_round21_outcome_truth.py`, `tests/test_round22_false_success_loop.py`, `tests/test_round3_coordination_gates.py`, `docs/agent_reports/**`) and zero files in `arion/`.
2. **Direct source & gate audit on exact SHAs:** Read `F04` (`c8af9692f5`, `tests/test_f04_http_status_verification.py`) and `R21-C07` (`tests/test_round21_outcome_truth.py`) directly on `3309d2cc4e`, alongside `baa315b885` and `f10fda73f2`.
3. **Import-path-verified 4-tree empirical execution (Rule 6 & Rule 7):** Built `scripts/probe_agent22_status_policy_matrix.py` (`29` deterministic scenarios across `M01`–`M13`) and executed it against isolated checkouts of `main@77dad38`, `PR #30@3309d2c`, `PR #31@baa315b`, and `Agent 3@f10fda7`, explicitly asserting `arion.__file__` on each run so `.venv` editable `.pth` hooks could never shadow `PYTHONPATH` (avoiding the child-`PYTHONPATH` false-green hazard). Every scenario asserted `transport_calls >= 1` or `capability_calls == 1` (`NOT_EXEC = 0` on all four trees).
4. **Ephemeral `/tmp` verification of Agent 6 target diff:** Applied our exact proposed two-file diff (`arion/capabilities/http.py`, `arion/orchestration/engine.py`) to an ephemeral `/tmp` copy of `PR #30@3309d2cc4e` (subsequently deleted) and executed `probe_agent22_status_policy_matrix.py` (`29/29 MATCH`) plus `111` pytest cases (`--runxfail`) across `test_agent22_http_verification_authority.py`, `test_f04_http_status_verification.py`, `test_http_engine_path.py`, `test_verification_authority.py`, `test_verification_engine_authority.py`, and `R21-C06`/`R21-C07` (`111/111 passed`), leaving `arena/c1c7c4b5-arion` with `0` production edits.

---

# Findings

### Finding A22-F1 — **`CONFIRMED`**: Misattribution of `ok=False` vs `http_status_ok` between PR #30 (`3309d2cc4e`) and PR #31 (`baa315b885`) causes complementary false positives and false negatives
- **Observed & reproduced:**
  - **Work-order stale assumption correction (Rule 11 / Rule 15):** Agent 6's work order (line 117) refers to *"retaining PR #30's `ok=False` verification authority"*. Direct inspection of `arion/orchestration/engine.py:5682-5755` on **PR #30 (`3309d2cc4eb3da5e045891b411a125542179762c`)** proves **PR #30 has NO `ok=False` check at all** (`M13a` is a **FALSE POSITIVE** on PR #30: `{"ok": False, "status": 200, "body": "..."}` completes the goal!).
  - Conversely, **PR #31 (`baa315b885`)** checks `if declared is False: return False` (`engine.py:5129`) and sets `"ok": 200 <= resp.status < 300` in `http.py`, **but omits `http_status_ok` from `KNOWN_VERIFICATION_POLICIES` and `_verify()`**! Consequently, on PR #31 a **legitimate HTTP 200** under explicit `http_status_ok` (`M01b` / `probe_c06_success.py` / `test_c06_success_status_is_still_success`) fails closed with `"unknown verification policy"` — a **FALSE NEGATIVE** breaking legitimate fetches.

### Finding A22-F2 — **`CONFIRMED`**: `R21-C07` fails on ALL FOUR inspected heads (`main@77dad38`, `PR #30@3309d2c`, `PR #31@baa315b`, `Agent 3@f10fda7`)
- **Observed & reproduced:** All three `R21-C07` tests in `tests/test_round21_outcome_truth.py` fail under `--runxfail` on every candidate head:
  1. `test_c07_structural_verification_is_not_verified_success_memory_on` & `_memory_off`: `ErrorShaped` (`probe.errshape`) returns `{"error": "upstream: not found", "status": 404}` (**no `"ok"` key**) under `VerificationPolicy("non_empty")`. PR #30 lacks error-envelope checks; PR #31 only checks `result.get("ok") is False` (missing `"error"` without `"ok"`); Agent 3's `upstream_error(step)` checks `if step.capability != "http.get": return False` (missing `probe.errshape`). In all four trees, the step succeeds, the goal `COMPLETES`, and when `memory=True` contaminated `prefer` guidance and `"achievable"` beliefs are promoted.
  2. `test_c07_a_policy_that_checks_nothing_is_not_verified_success`: `VerificationPolicy("schema_keys", {})` sets `keys = []`, computes `missing = []`, and vacuously passes `ok = True` on `{}` across all four trees (`M10`).

### Finding A22-F3 — **`CONFIRMED`**: PR #30's `F04` (`c8af9692f5`) closes `http.get` 4xx/5xx & model-plan weakening, but leaves four bypass/malformed-response false positives (`M12b`, `M02b`, `M07a/c`, `M02a`, `M04d`)
- **Observed & reproduced on `PR #30@3309d2cc4e`:**
  1. **Proposer bound-widening (`M12b`):** `engine._verify` (`engine.py:5697-5704`) honours arbitrary `step.verification.args["min"]` / `["max"]` without capping `max <= 299` (and forgets `not isinstance(low, bool) and not isinstance(high, bool)`). For any step not normalized by `http.get`'s registry default (e.g., custom HTTP capability or injected `PlanStep`), `VerificationPolicy("http_status_ok", {"min": 200, "max": 599})` turns **HTTP 500 into `GoalStatus.COMPLETED`**.
  2. **Null/non-string body (`M02b`):** `http_status_ok` checks only `status`, so `{"status": 200, "body": None}` passes verification (whereas HTTP 204 legitimately uses `body=""`, a `str`).
  3. **Truncated TCP body (`M07a`), invalid UTF-8 (`M02a`), and `HTTPError` `max_bytes` (`M07c`):** In `arion/capabilities/http.py:98-112`, `StdlibHttpTransport.get()` performs one `resp.read(max_bytes + 1)` without comparing `len(data)` against `Content-Length` (silently accepting a `200 OK` truncated mid-JSON from `4096` bytes to `29` bytes as `GoalStatus.COMPLETED`), decodes invalid UTF-8 with `errors="replace"` (`\ufffd`), and in `except urllib.error.HTTPError` reads `exc.read(max_bytes + 1)` without raising `CapabilityError` when `len(data) > max_bytes`.
  4. **JSON-to-HTML SSO login wall (`M04d`):** Same-origin `302` redirect from `/v1/data.json` to `/sso/login` (`200 OK`, `Content-Type: text/html`) passes `http_status_ok` and completes the goal with HTML login markup stored as the fetched JSON payload.

### Finding A22-F4 — **`CONFIRMED`**: Agent 3 (`f10fda73f2`) introduces 5 verification compatibility regressions against PR #30's `F04` & `VC-01` if ported verbatim
- **Observed & reproduced on `Agent 3@f10fda73f2`:**
  1. Emits `"verification.unverifiable"` **instead of `"verification.failed"`** when an unknown policy fails closed (`M09` / `VC-01` regression).
  2. Hardcodes `200 <= status < 300` in `http_status_ok`, ignoring narrowed `args={"min": 200, "max": 200}` (`M03b` / `test_bounds_are_honoured` fails).
  3. Leaves `HttpGetCapability` `default_verification` at `schema_keys(["status", "body"])` instead of `http_status_ok` (`test_http_get_declares_a_semantic_default` and `test_http_500_does_not_complete_the_goal` fail).
  4. Lacks `SEMANTIC_VERIFICATION_POLICIES` in `registry.py`, allowing `PlanValidator` to keep `schema_keys` on `http.get` (`test_model_plan_cannot_weaken_the_status_condition` fails).
  5. Still fails all 3 `R21-C07` gates (`M10`, `M13a`, `M13b`).

### Finding A22-F5 — **`DESIGN PROPOSAL`**: Minimal reconciled verification guard closes 29/29 Status × Policy cells and 111/111 `F04` + `R21-C06` + `R21-C07` + authority tests with zero regressions
- Verified empirically in an isolated `/tmp` copy of `PR #30@3309d2cc4e` (see `# Evidence` and `# Recommended action`).

---

# Evidence

## 1. Status × Policy Truth Table (`29` scenarios across `4` exact SHAs + patched PR #30 verification)

Command executed (`arion.__file__` asserted on each tree; `NOT_EXEC = 0` across all `29` rows):
```bash
.venv/bin/python scripts/probe_agent22_status_policy_matrix.py
```

| Case ID | Scenario & Policy Under Test | Required Contract | `main` (`77dad38`) | `PR #30` (`3309d2c`) | `PR #31` (`baa315b`) | `Agent 3` (`f10fda7`) | PR #30 + A22 Diff (`/tmp`) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `M01a` | HTTP `200` + valid JSON body (registry default) | `SUCCEED` | `MATCH` | `MATCH` | `MATCH` | `MATCH` | `MATCH` |
| `M01b` | HTTP `200` + valid JSON body (`http_status_ok` explicit) | `SUCCEED` | **`FALSE_NEGATIVE`** | `MATCH` | **`FALSE_NEGATIVE`** | `MATCH` | `MATCH` |
| `M02a` | HTTP `200` + invalid UTF-8 bytes (`StdlibHttpTransport`) | `FAIL_CLOSED` | **`FALSE_POSITIVE`** | **`FALSE_POSITIVE`** | **`FALSE_POSITIVE`** | **`FALSE_POSITIVE`** | `MATCH` |
| `M02b` | HTTP `200` + `body=None` (`http_status_ok` / `schema_keys`) | `FAIL_CLOSED` | **`FALSE_POSITIVE`** | **`FALSE_POSITIVE`** | **`FALSE_POSITIVE`** | **`FALSE_POSITIVE`** | `MATCH` |
| `M03a` | HTTP `204` + `body=""` (registry default `200..299`) | `SUCCEED` | `MATCH` | `MATCH` | `MATCH` | `MATCH` | `MATCH` |
| `M03b` | HTTP `204` under narrowed `http_status_ok(min=200, max=200)` | `FAIL_CLOSED` | **`FALSE_POSITIVE`**\* | `MATCH` | **`FALSE_POSITIVE`**\* | **`FALSE_POSITIVE`** | `MATCH` |
| `M04a` | Redirect `302` -> same-origin `200` JSON | `SUCCEED` | `MATCH` | `MATCH` | `MATCH` | `MATCH` | `MATCH` |
| `M04b` | Redirect `302` -> cross-origin `https://evil...` | `FAIL_CLOSED` | `MATCH` | `MATCH` | `MATCH` | `MATCH` | `MATCH` |
| `M04c` | Bare `302` without `Location` header | `FAIL_CLOSED` | **`FALSE_POSITIVE`** | `MATCH` | `MATCH` | `MATCH` | `MATCH` |
| `M04d` | Redirect `302` from `.json` API -> `200` HTML `/sso/login` | `FAIL_CLOSED` | **`FALSE_POSITIVE`** | **`FALSE_POSITIVE`** | **`FALSE_POSITIVE`** | **`FALSE_POSITIVE`** | `MATCH` |
| `M04e` | Self-redirect loop exceeding `_MAX_REDIRECTS` | `FAIL_CLOSED` | `MATCH` | `MATCH` | `MATCH` | `MATCH` | `MATCH` |
| `M05_400` | HTTP `400` + valid-looking JSON `{"status":"ok",...}` | `FAIL_CLOSED` | **`FALSE_POSITIVE`** | `MATCH` | `MATCH` | `MATCH` | `MATCH` |
| `M05_403` | HTTP `403` + valid-looking JSON `{"status":"ok",...}` | `FAIL_CLOSED` | **`FALSE_POSITIVE`** | `MATCH` | `MATCH` | `MATCH` | `MATCH` |
| `M05_404` | HTTP `404` + valid-looking JSON `{"status":"ok",...}` | `FAIL_CLOSED` | **`FALSE_POSITIVE`** | `MATCH` | `MATCH` | `MATCH` | `MATCH` |
| `M05_500` | HTTP `500` + valid-looking JSON `{"status":"ok",...}` | `FAIL_CLOSED` | **`FALSE_POSITIVE`** | `MATCH` | `MATCH` | `MATCH` | `MATCH` |
| `M06a` | Persistent transport timeout across all attempts | `FAIL_CLOSED` | `MATCH` | `MATCH` | `MATCH` | `MATCH` | `MATCH` |
| `M06b` | Transient timeout (Attempt 1) -> HTTP `200` (Attempt 2) | `SUCCEED` | `MATCH` | `MATCH` | `MATCH` | `MATCH` | `MATCH` |
| `M06c` | Timeout (Attempt 1) -> HTTP `500` JSON (Attempt 2) | `FAIL_CLOSED` | **`FALSE_POSITIVE`** | `MATCH` | `MATCH` | `MATCH` | `MATCH` |
| `M07a` | Real TCP `200 OK` (`Content-Length: 4096`) truncated at `29` B | `FAIL_CLOSED` | **`FALSE_POSITIVE`** | **`FALSE_POSITIVE`** | **`FALSE_POSITIVE`** | **`FALSE_POSITIVE`** | `MATCH` |
| `M07b` | Oversized HTTP `200` (`128` B > `max_bytes=32`) | `FAIL_CLOSED` | `MATCH` | `MATCH` | `MATCH` | `MATCH` | `MATCH` |
| `M07c` | Oversized HTTP `500` `HTTPError` (`64` B > `max_bytes=16`) | `FAIL_CLOSED` | **`FALSE_POSITIVE`** | **`FALSE_POSITIVE`** | **`FALSE_POSITIVE`** | **`FALSE_POSITIVE`** | `MATCH` |
| `M08` | Missing `status` or `status=True` (`bool` subclass of `int`) | `FAIL_CLOSED` | **`FALSE_POSITIVE`** | `MATCH` | **`FALSE_POSITIVE`** | `MATCH` | `MATCH` |
| `M09` | Unknown policy (`unknown_oracle_policy`) + `verification.failed` | `FAIL_CLOSED` | `MATCH` | `MATCH` | `MATCH` | **`FALSE_POSITIVE`**\*\* | `MATCH` |
| `M10` | Empty `schema_keys` (`keys=[]` / `{}`) — `R21-C07` Variant B | `FAIL_CLOSED` | **`FALSE_POSITIVE`** | **`FALSE_POSITIVE`** | **`FALSE_POSITIVE`** | **`FALSE_POSITIVE`** | `MATCH` |
| `M11` | Missing required key `"signature"` in `schema_keys` | `FAIL_CLOSED` | `MATCH` | `MATCH` | `MATCH` | `MATCH` | `MATCH` |
| `M12a` | Proposer supplies `non_empty` on `http.get` HTTP `500` | `FAIL_CLOSED` | **`FALSE_POSITIVE`** | `MATCH` | `MATCH` | `MATCH` | `MATCH` |
| `M12b` | Proposer widens `http_status_ok` bounds (`min=200, max=599`) on `500` | `FAIL_CLOSED` | `MATCH`\* | **`FALSE_POSITIVE`** | `MATCH`\* | `MATCH` | `MATCH` |
| `M13a` | Capability returns `{"ok": False, "status": 200, "body": "..."}` | `FAIL_CLOSED` | **`FALSE_POSITIVE`** | **`FALSE_POSITIVE`** | `MATCH` | **`FALSE_POSITIVE`** | `MATCH` |
| `M13b` | `R21-C07` `{"error": "upstream: not found", "status": 404}` (`non_empty`) | `FAIL_CLOSED` | **`FALSE_POSITIVE`** | **`FALSE_POSITIVE`** | **`FALSE_POSITIVE`** | **`FALSE_POSITIVE`** | `MATCH` |
| **Totals** | **29 executed scenarios (`NOT_EXEC = 0`)** | **29/29** | **11 MATCH / 17 FP / 1 FN** | **20 MATCH / 9 FP / 0 FN** | **19 MATCH / 9 FP / 1 FN** | **19 MATCH / 10 FP / 0 FN** | **29/29 MATCH (`0` FP, `0` FN)** |

\*On `main` and `PR #31`, `http_status_ok` is unregistered (`unknown verification policy`), so `M03b` fails for the wrong reason rather than status bounds and `M12b` fails only because `http_status_ok` is unknown.  
\*\*On `Agent 3`, `M09` fails verification (`StepStatus.FAILED`) but omits the required `"verification.failed"` audit event (`verification.unverifiable` emitted instead).

## 2. Direct `F04` + `R21-C06` + `R21-C07` Execution Across All Four Exact SHAs (`36` pytest cases, `--runxfail`)

| Tree | Exact SHA | `F04` (`32` cases) | `R21-C06` (`1` HTTP 200 positive control) | `R21-C07` (`3` structural/error-envelope gates) | Combined (`36` cases) |
| --- | --- | --- | --- | --- | --- |
| `main` | `77dad38ed0` | `11 passed, 21 failed` | `0 passed, 1 failed` (`http_status_ok` unknown) | `0 passed, 3 failed` | `11 passed, 25 failed` |
| `PR #30` | `3309d2cc4e` | **`32 passed, 0 failed`** | **`1 passed, 0 failed`** | **`0 passed, 3 failed`** | `33 passed, 3 failed` |
| `PR #31` | `baa315b885` | `12 passed, 20 failed` | **`0 passed, 1 failed` (FALSE NEGATIVE)** | **`0 passed, 3 failed`** | `12 passed, 24 failed` |
| `Agent 3` | `f10fda73f2` | `28 passed, 4 failed` | **`1 passed, 0 failed`** | **`0 passed, 3 failed`** | `29 passed, 7 failed` |
| `PR #30 + A22 Diff` (`/tmp`) | `3309d2cc4e` + diff | **`32 passed, 0 failed`** | **`1 passed, 0 failed`** | **`3 passed, 0 failed`** | **`36 passed, 0 failed`** |

## 3. Standalone Agent 22 Pytest Suite (`tests/test_agent22_http_verification_authority.py`)

- On `arena/c1c7c4b5-arion` (branched from `main@77dad38`):
  - `.venv/bin/pytest -q tests/test_agent22_http_verification_authority.py` -> **`11 passed, 27 xfailed`** (`exit 0`).
  - `.venv/bin/pytest -q --runxfail tests/test_agent22_http_verification_authority.py` -> **`11 passed, 27 failed`** (every strict xfail reproduces on the exact semantic assertion; zero coincidental unknown-policy passes).
- On ephemeral `/tmp` `PR #30@3309d2cc4e` + Agent 22 diff:
  - `.venv/bin/pytest -q --runxfail tests/test_agent22_http_verification_authority.py` -> **`38 passed, 0 failed`**.

---

# Risk

1. **False-success memory contamination (`CRITICAL`, `R21-C07` / `M10` / `M13a` / `M13b`):** On PR #30 (`3309d2cc4e`), any capability returning `{"ok": False, ...}` or `{"error": "...", "status": 404}` under `non_empty` / `schema_keys` — or any step verified with `schema_keys({})` — marks the step `SUCCEEDED`, completes the goal, and promotes positive `prefer` guidance plus `"achievable"` beliefs into persistent memory.
2. **False-negative regression risk during Agent 6 integration (`HIGH`, `M01b` / `M03b`):** If Agent 6 ports PR #31's `_verify` (missing `http_status_ok`) or Agent 3's `http_status_ok` (ignoring narrowed `min`/`max` bounds and omitting `SEMANTIC_VERIFICATION_POLICIES`), legitimate HTTP `200` fetches under `http_status_ok` or PR #30's `F04` regression tests break immediately.
3. **Silent truncation & SSO login-wall poisoning (`HIGH`, `M07a` / `M04d`):** `StdlibHttpTransport` accepts partial TCP payloads shorter than `Content-Length` and `HttpGetCapability` accepts `200 OK` `text/html` login walls on `.json` URLs as verified task completions.

---

# Recommended action

### Exact production diff for Agent 6 (on top of PR #30 `3309d2cc4eb3da5e045891b411a125542179762c`)

1. **`arion/capabilities/http.py` (`StdlibHttpTransport.get` & `HttpGetCapability.execute`):**
   - Validate `Content-Length` when present (`expected_len < 0 or len(data) < expected_len` -> raise `CapabilityError`).
   - Decode `2xx` responses with `data.decode("utf-8", errors="strict")` (raise `CapabilityError` on `UnicodeDecodeError`).
   - Enforce `if len(data) > max_bytes: raise CapabilityError("response exceeded max_bytes")` inside `except urllib.error.HTTPError` as well.
   - In `HttpGetCapability.execute`, include `"ok": 200 <= resp.status < 300` in the returned observation dict, and when `urlsplit(url).path.lower().endswith(".json")` receives a `2xx` response whose `Content-Type` contains `"html"`, raise `CapabilityError`.

```diff
--- a/arion/capabilities/http.py
+++ b/arion/capabilities/http.py
@@ -98,14 +98,29 @@ class StdlibHttpTransport:
                 data = resp.read(max_bytes + 1)
                 if len(data) > max_bytes:
                     raise CapabilityError("response exceeded max_bytes")
+                headers = {k: v for k, v in resp.headers.items()}
+                cl_raw = next((v for k, v in headers.items() if k.lower() == "content-length"), None)
+                if cl_raw is not None:
+                    try:
+                        expected_len = int(str(cl_raw).strip())
+                    except ValueError as exc:
+                        raise CapabilityError(f"invalid Content-Length header: {cl_raw!r}") from exc
+                    if expected_len < 0 or len(data) < expected_len:
+                        raise CapabilityError(
+                            f"truncated HTTP response: got {len(data)} of {expected_len} bytes"
+                        )
+                try:
+                    text = data.decode("utf-8", errors="strict")
+                except UnicodeDecodeError as exc:
+                    raise CapabilityError(f"response body is not valid UTF-8: {exc}") from exc
                 return HttpResponse(
                     status=resp.status,
-                    headers={k: v for k, v in resp.headers.items()},
-                    body=data.decode("utf-8", errors="replace"),
+                    headers=headers,
+                    body=text,
                 )
         except urllib.error.HTTPError as exc:
-            data = exc.read(max_bytes + 1)
-            return HttpResponse(status=exc.code, headers={k: v for k, v in exc.headers.items()},
+            data = exc.read(max_bytes + 1) if exc.fp else b""
+            if len(data) > max_bytes:
+                raise CapabilityError("response exceeded max_bytes") from exc
+            hdrs = {k: v for k, v in (exc.headers.items() if exc.headers else [])}
+            return HttpResponse(status=exc.code, headers=hdrs,
                                 body=data.decode("utf-8", errors="replace"))
@@ -249,6 +264,14 @@ class HttpGetCapability:
         if len((resp.body or "").encode("utf-8")) > self.max_bytes:
             raise CapabilityError("response exceeded max_bytes")
+        req_path = (urlsplit(url).path or "").lower()
+        ctype = next(
+            (str(v).lower() for k, v in (resp.headers or {}).items() if k.lower() == "content-type"),
+            "",
+        )
+        if 200 <= resp.status < 300 and req_path.endswith(".json") and "html" in ctype:
+            raise CapabilityError(
+                f"expected JSON response for {url!r}, got Content-Type {ctype!r}"
+            )
         url_presentation = present_resource("url", current)
         return {
             "action": "get",
@@ -259,6 +282,7 @@ class HttpGetCapability:
             "status": resp.status,
             "headers": _retained_response_headers(resp.headers),
             "body": resp.body,
+            "ok": 200 <= resp.status < 300,
         }
```

2. **`arion/orchestration/engine.py` (`Engine._verify`):**
   - Preceding all structural/semantic branches, fail closed (`return False` + emit `"verification.failed"`) when `step.result` is not a `dict`, when `"ok" in result and result["ok"] is not True`, when `"success" in result and result["success"] is not True`, or when `"error" in result and result["error"] not in (None, False, "")`.
   - In `schema_keys`, require `isinstance(keys, list) and len(keys) > 0 and all(isinstance(k, str) and k for k in keys)` and reject `"body" in keys and result.get("body") is None`.
   - In `http_status_ok`, enforce `isinstance(low, int) and not isinstance(low, bool) and isinstance(high, int) and not isinstance(high, bool) and 200 <= low <= high <= 299` (allowing proposers/callers to *narrow* `2xx` bounds like `200..200` in `test_bounds_are_honoured`, never widen into `4xx`/`5xx`) and `("body" not in result) or isinstance(result.get("body"), str)` (permitting HTTP `204` `body=""` while rejecting `body=None`).
   - **Critical reconciliation rule when porting Agent 3's `outcomes.py`:** Always emit `"verification.failed"` (never rename the event kind to `"verification.unverifiable"`) when `_verify()` returns `False`; record `"outcome": outcome.value` inside `event.detail` and on `step.outcome` instead. Keep PR #30's `SEMANTIC_VERIFICATION_POLICIES` in `arion/capabilities/registry.py` and `default_verification={"policy": "http_status_ok", "args": {"min": 200, "max": 299}}` on `HttpGetCapability`.

3. **Focused test requirements for Agent 6:**
   - Remove `@pytest.mark.xfail(strict=True, reason="R21-C07-...")` from the three `R21-C07` tests in `tests/test_round21_outcome_truth.py` (and remove `"R21-C07-structural-verification-is-not-outcome-verification"` from `ROUND21_OPEN_DEFECTS`) **only together with** landing the `_verify` fix above.
   - Adopt `tests/test_agent22_http_verification_authority.py` (removing its `@pytest.mark.xfail` markers once the diff lands — verified `38/38 passed` on `/tmp` PR #30 + diff).

---

# Integration

- **Files added on `arena/c1c7c4b5-arion` in this round:**
  - `docs/coordination/agent-reports/agent-22-verification-authority-http-validator.md`
  - `scripts/probe_agent22_status_policy_matrix.py`
  - `tests/test_agent22_http_verification_authority.py`
- **Conflict footprint:** Zero overlap with `arion/**`, `docs/agent_reports/**`, `tests/test_round21_outcome_truth.py`, `tests/test_round22_false_success_loop.py`, `tests/test_round3_coordination_gates.py`, or `tests/test_f04_http_status_verification.py`. Note from Round 3 (`5a2714b6a6`) that `docs/agent_reports/AGENT_22_VERIFICATION_CONTRACT_AUDIT.md` already exists on this branch from prior rounds and was left untouched per Rule 5 ("Preserve existing work and evidence") and Rule 12 ("Do not edit `docs/agent_reports/**`").
- **Consumers:** Agent 6 (sole production writer), Agent 1 (integration lead), Agent 7 (`PlanValidator` parameter bounds), Agent 28 (regression sweep).

---

# Limitations

1. **No GitHub Actions / remote CI execution:** `gh api repos/yashmitvats1-hash/Arion/actions/runs` reports `total_count: 0`. All results reported here are **local pytest and local Python probe runs** inside `/home/user/Arion`, not CI runs (Rule 6).
2. **Loopback socket vs external TLS:** Truncated `Content-Length` (`M07a`) was reproduced over a real `127.0.0.1` TCP loopback socket with `StdlibHttpTransport`; outbound sandbox network access is restricted to allowlisted GitHub/PyPI/npm hosts and is not required or used by deterministic tests.
3. **Chunked transfer-encoding truncation:** `M07a` covers `Content-Length` truncation; `http.client` raises `IncompleteRead` on truncated `Transfer-Encoding: chunked` streams (already caught by `StdlibHttpTransport`'s `except Exception as exc: raise CapabilityError(...)`).

---

# Verdict

- **PR #30 `F04` (`c8af9692f5` on `3309d2cc4eb3da5e045891b411a125542179762c`):** **`RETAIN`** as base + **`PORT AS REQUIREMENT`** for the Agent 22 `_verify` & `http.py` hardening diff (`M02a`, `M02b`, `M04d`, `M07a`, `M07c`, `M10`, `M12b`, `M13a`, `M13b`).
- **PR #31 (`baa315b885c34e282ea4e8e450498d5459d59db6`) verification hunks:** **`REJECT`** standalone replacement (causes `M01b` / `R21-C06` HTTP 200 false negative because `http_status_ok` is absent); **`PORT AS REQUIREMENT`** its `ok=False` rule upgraded to strict `result["ok"] is True` + non-empty `error` rejection on top of PR #30.
- **Agent 3 (`f10fda73f2b99812beb7847f8ba3ff577a4b96c6`) verification hunks:** **`PORT AS REQUIREMENT`** `outcomes.py` classification only after reconciling the 5 compatibility gaps (`keep "verification.failed" event kind`, `keep 200 <= low <= high <= 299 bounds`, `keep SEMANTIC_VERIFICATION_POLICIES`, `keep http.get default_verification = http_status_ok`, and `add R21-C07 error-envelope + non-empty schema_keys guards`).
- **Exact `R21-C07` Verdict:** **`CONFIRMED` OPEN DEFECT ON ALL FOUR HEADS (`main@77dad38`, `PR #30@3309d2c`, `PR #31@baa315b`, `Agent 3@f10fda7`) — `PORT AS REQUIREMENT` TO AGENT 6.** All three `R21-C07` gates (`test_c07_structural_verification_is_not_verified_success_memory_on`, `test_c07_structural_verification_is_not_verified_success_memory_off`, `test_c07_a_policy_that_checks_nothing_is_not_verified_success`) fail under `--runxfail` on `3309d2cc4e`, `baa315b885`, and `f10fda73f2`, and all three pass (`3/3`) with zero `F04` / `R21-C06` regressions when the Agent 22 `_verify` diff above is applied to `PR #30@3309d2cc4e`.
