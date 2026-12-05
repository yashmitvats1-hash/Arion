# Agent 22 — Round 4 Report: Standalone HTTP/Verification Patch Artifacts, 58-Gate Ordinary Pytest Suite, and Candidate Lineage (`d03f4b0` / `e0905fd`) Validation

- **Agent:** Agent 22 — HTTP Verification Validator
- **Work Orders:** [Issue #61](https://github.com/yashmitvats1-hash/Arion/issues/61) (Round 4), [Issue #45](https://github.com/yashmitvats1-hash/Arion/issues/45), [Issue #32](https://github.com/yashmitvats1-hash/Arion/issues/32), and PR #57 Coordinator Comments [`#issuecomment-7434005728`](https://github.com/yashmitvats1-hash/Arion/pull/57#issuecomment-7434005728) & [`#issuecomment-7436006609`](https://github.com/yashmitvats1-hash/Arion/pull/57#issuecomment-7436006609)
- **Session Branch:** `arena/c1c7c4b5-arion` (Open PR [#57](https://github.com/yashmitvats1-hash/Arion/pull/57) -> `coordination/30-agent-work-orders-2026-12-05`, kept open and unmerged)
- **Round 4 Report Commit & PR Update URL:** `86024b098bfc56343e56d115140481aea3657aa1` / [`#issuecomment-7436605127`](https://github.com/yashmitvats1-hash/Arion/pull/57#issuecomment-7436605127) (`POST issues/61/comments` returned `HTTP 403: Resource not accessible by integration`, recorded in `docs/coordination/agent-evidence/agent-22/registry-submission.md`)
- **Date (UTC):** `2026-12-05` (`2026-12-04` session local baseline; GitHub server timestamps `2026-12-05T10:*Z`)
- **Production Code Modified in This Branch:** **None (`0` files in `arion/**`, `0` edits to shared gates or `docs/agent_reports/**`).** Agent 6 remains the sole production-code writer.
- **GitHub Actions CI Status:** **`0` workflow runs exist** (`gh api repos/yashmitvats1-hash/Arion/actions/runs --jq '.total_count'` -> `0`). Every execution result in this report is **local sandbox evidence** (`Linux x86_64`, `CPython 3.11.2`, `pytest 9.2.0`), **not** CI.
- **Overall Round 4 Verdict:** **`HOLD` (`NOT RELEASE-READY`)** — awaiting (1) Agent 6 porting Agent 22's standalone two-file HTTP/verification patch onto the canonical candidate lineage, (2) Agent 1's canonical candidate SHA confirmation (`refs/heads/candidate/reliability-2026-12-05` is not yet pushed as a named remote ref due to single-branch Arena push restrictions), (3) real GitHub Actions CI execution (Agent 27), and (4) Agent 28's release verdict.

---

## 1. Executive Summary & Coordinator Follow-Up Closure

This Round 4 update directly closes every action item assigned to Agent 22 in **PR #57 Coordinator Comments `#7434005728` and `#7436006609`** and **Issue #61**:

1. **Standalone Minimal Two-File Patch Artifacts + Reproducible Applier Published (`docs/coordination/agent-evidence/agent-22/`):**
   - **`agent22-minimal-twofile-pr30-d03f4b0.patch`** — exact minimal two-file unified diff (`arion/capabilities/http.py` + `arion/orchestration/engine.py` **only**) verified with `git apply --check` against both `PR #30 @ 97d94d2cc78ebcb517dabb91442d4a4e9627dd5b` and Appendix E Step 1 canonical base `d03f4b02d8dc68efe589f5f86d23d4f84091a235` (identical `arion/` tree `906776843295cac07afa3b498dbe8af851086911`).
   - **`agent22-minimal-twofile-candidate-e0905fd.patch`** — exact minimal two-file unified diff (`arion/capabilities/http.py` + `arion/orchestration/engine.py` **only**) adapted cleanly onto Agent 6's published Round 4 candidate lineage tip `e0905fdc2b150a281cc38bd8b23dd1671e330061` (and PR #62 head `8959ba233e3599e70ecf3f85a27967a2dc8a36ce`, `arion/` tree `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709`), verified with `git apply --check` and zero regressions across all 22 existing HTTP/verification/outcome/release-gate test modules.
   - **`agent22-optional-schema-outcomes-companion-e0905fd.patch`** — optional separated defense-in-depth companion diff (`arion/intelligence/plan_schema.py`, `arion/capabilities/registry.py`, `arion/state/outcomes.py`) for plan-time schema validation, `policy_is_usable`, and rehydrated legacy row parity (`24/24` existing modules pass).
   - **`generate_and_verify_agent22_patches.py`** — deterministic Python 3.11 CLI (`--detect`, `--apply`, `--with-companion`) that detects target checkout lineage and applies the exact patch without touching unrelated files.
2. **Hardened 58-Test Ordinary Pytest Gate (`tests/independent/agent-22/test_issue45_http_verification_validator.py`) & Node-ID Manifest:**
   - Removed all `xfail` and `skip` paths: **every test is now a uniquely named, top-level, ordinary `def test_a22_...()` function (`58` collected, `0` parametrize expansions, `0` skips, `0` xfails)** per Issue #61 Rule 6.
   - Added explicit `arion.__file__` source-path verification (`test_a22_00_imported_arion_source_path_verified` + `autouse` fixture checking `ARION_EXPECTED_SOURCE_ROOT`) so editable `.pth` shadowing fails closed immediately.
   - Added uniquely named ordinary tests for **every remaining edge case** called out in Comment `#7434005728` and Issue #61: non-empty error envelopes with absent or string status, `ok=0`/`"false"`/`None`, `success=False`/`0`, invalid list/dict/tuple/int/blank/whitespace-only/unnormalized-padded `schema_keys.keys`, `bool`-as-`int` HTTP status and `min`/`max` bounds, widened (`200..399`, `100..599`), inverted (`250..200`), and extra-arg status ranges, null bodies, malformed `application/json` & `application/problem+json` bodies, invalid UTF-8 bytes, truncated `Content-Length`, oversized `500` error bodies, redirect-to-login HTML (plus a positive control for legitimate HTML redirects), registry-authoritative override on `trusted` plans, and `"verification.failed"` audit event emission preservation.
   - Published the exact 58-node manifest at `docs/coordination/agent-evidence/agent-22/agent22-pytest-node-ids.json` and `agent22-pytest-node-ids.txt` for Agent 2, Agent 6, and Agent 27.
3. **Same-SHA Evaluation of Agent 6's Published Round 4 Lineage (PR #62):**
   - Tested both Appendix E Step 1 canonical base **`d03f4b02d8dc68efe589f5f86d23d4f84091a235`** and Agent 6's candidate port tip **`e0905fdc2b150a281cc38bd8b23dd1671e330061`** (plus `main @ 77dad38ed05e`, `PR #30 @ 97d94d2cc78e`, and Agent 3's updated PR #60 `@ 85ac43aa51b0`).
   - **Progress on `e0905fdc2b15`:** Agent 6's initial port raises the 38-case Issue #45 audit from **`21/38` (`d03f4b0`) to `32/38` (`e0905fd`)** and the 58-test ordinary pytest suite from **`18/58` (`d03f4b0`) to `40/58` (`e0905fd`)**!
   - **Remaining unported gap on `e0905fdc2b15`:** Exactly **18/58 ordinary tests (`6/38` Issue #45 cases + 12 newly named Round 4 edge-case gates)** fail on unpatched `e0905fdc2b15` because Agent 22's HTTP/verification hardening is not yet applied on PR #62 (explicitly noted by Agent 6 in PR #62 §3).
   - **Strict Ephemeral Patch Proof Distinction:** Applying `agent22-minimal-twofile-candidate-e0905fd.patch` in an ephemeral `/tmp` copy of `e0905fdc2b15` yields **`38/38` (`run_issue45_http_verification_audit.py`) and `58/58 passed, 0 failed, 0 skipped, 0 xfailed` (`exit 0`)**, while preserving **`22/22` existing verification/HTTP/outcome/release-gate modules (`exit 0`)**. Per Issue #61 Rule 6 and Coordinator Comment `#7434005728`, this result is **strictly local ephemeral patch proof**, **not** a canonical-candidate pass.

---

## 2. Multi-SHA Validation Matrix (Local Sandbox Evidence; `0` CI Runs)

All runs executed on `Linux x86_64`, `CPython 3.11.2`, `pytest 9.2.0`, isolated per-SHA checkouts with `sys.path[0]` pinned to the target checkout and `ARION_EXPECTED_SOURCE_ROOT` enforced on every test.

| Target Label | Exact Source Commit SHA (`arion/` Tree) | Ephemeral Patch Proof? | 38-Case Audit (`run_issue45_http_verification_audit.py`) | 58-Gate Ordinary Pytest (`test_issue45_http_verification_validator.py`) | Exit Code | Verified `arion.__file__` | Candidate Verdict |
|---|---|---|---|---|---|---|---|
| `origin/main` | `77dad38ed05e4992a471f86c205a626e96ab81a0` | No | `3 PASS / 33 FP / 2 FN` | `24 passed, 34 failed, 0 skipped, 0 xfailed` | `1` | `/tmp/a22_r4_eval/main_77dad38/arion/__init__.py` | `FAIL` |
| `PR #30` head | `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b` (`906776843295`) | No | `21 PASS / 17 FP / 0 FN` | `18 passed, 40 failed, 0 skipped, 0 xfailed` | `1` | `/tmp/a22_r4_eval/pr30_97d94d2/arion/__init__.py` | `FAIL` |
| **Canonical Base (Appendix E Step 1, PR #62)** | `d03f4b02d8dc68efe589f5f86d23d4f84091a235` (`906776843295`) | No | `21 PASS / 17 FP / 0 FN` | `18 passed, 40 failed, 0 skipped, 0 xfailed` | `1` | `/tmp/a22_r4_eval/base_d03f4b0/arion/__init__.py` | `FAIL` (base) |
| **Agent 3 Contract (PR #60)** | `85ac43aa51b0c7ebdb06c231f6455580b858a141` | No | `20 PASS / 17 FP / 1 FN` | `26 passed, 32 failed, 0 skipped, 0 xfailed` | `1` | `/tmp/a22_r4_eval/agent3_85ac43a/arion/__init__.py` | `FAIL` (source branch) |
| **Agent 6 Candidate Lineage Tip (PR #62)** | `e0905fdc2b150a281cc38bd8b23dd1671e330061` (`ad5e617d0d3b`) | No | **`32 PASS / 6 FP / 0 FN`** | **`40 passed, 18 failed, 0 skipped, 0 xfailed`** | **`1`** | `/tmp/a22_r4_eval/cand_e0905fd/arion/__init__.py` | **`HOLD / FAIL` (Agent 22 patch not yet ported)** |
| *Local Patch Proof A (`d03f4b0 + 2-file patch`)* | `d03f4b02d8dc` + `agent22-minimal-twofile-pr30-d03f4b0.patch` | **Yes (local proof only)** | `38 PASS / 0 FP / 0 FN` | `58 passed, 0 failed, 0 skipped, 0 xfailed` | `0` | `/tmp/a22_r4_eval/patched_d03f4b0/arion/__init__.py` | *Ephemeral proof only — NOT canonical pass* |
| *Local Patch Proof B (`e0905fd + 2-file patch`)* | `e0905fdc2b15` + `agent22-minimal-twofile-candidate-e0905fd.patch` | **Yes (local proof only)** | `38 PASS / 0 FP / 0 FN` | `58 passed, 0 failed, 0 skipped, 0 xfailed` | `0` | `/tmp/a22_r4_eval/patched_e0905fd_twofile/arion/__init__.py` | *Ephemeral proof only — NOT canonical pass* |
| *Local Patch Proof C (`e0905fd + 2-file + companion`)* | `e0905fdc2b15` + `twofile` + `companion` patches | **Yes (local proof only)** | `38 PASS / 0 FP / 0 FN` | `58 passed, 0 failed, 0 skipped, 0 xfailed` | `0` | `/tmp/a22_r4_eval/patched_e0905fd_companion/arion/__init__.py` | *Ephemeral proof only — NOT canonical pass* |

---

## 3. Detailed Audit of Agent 6's Published Candidate Tip (`e0905fdc2b150a281cc38bd8b23dd1671e330061`)

### 3.1 Confirmed Closed on `e0905fdc2b15` (`40/58` Ordinary Gates Passing)
Compared against canonical base `d03f4b02d8dc` (`18/58`), Agent 6's port on `e0905fdc2b15` (`c850715082d3`) **genuinely closes**:
- **`R21-C07` HTTP non-2xx under shape policies (`D1`):** All 15 `D1` Status x Policy cases (`200`/`204` positive + `301`/`302`/`401`/`403`/`404`/`429`/`500`/`503` under `http_status_ok`, `schema_keys`, and `non_empty`) pass via Stage B `_outcome_contradiction` and Stage C `_read_evidence`.
- **Missing/non-integer HTTP status (`D2`):** All 6 `D2` cases (`missing`, `"200"`, `True`, `200.0`, `None`) fail closed, including `schema_keys(["body"])` without `status`.
- **Primary `error` & `ok: False` envelopes (`D4` partial):** `{"error": "not found", "status": 404}`, `{"error": "connection reset by peer"}` (absent status), `{"error": "bad gateway", "status": "502"}` (string status), and `{"ok": False, "status": 200, ...}` now fail closed.
- **Empty/blank/non-list `schema_keys.keys` (`D5` partial):** `{}`, `{"keys": []}`, `{"keys": [""]}`, `{"keys": "ab"}`, and `{"keys": 123}` fail closed as `UNVERIFIABLE` -> step failure.
- **`bool`-as-`int` HTTP bounds (`D6` partial):** `min=False` on `status=0` and `min=True` on `status=200` fail closed (`not isinstance(low, bool)`), `V-AUTH-3` `trusted_verification` tuple wiring is fixed (`outcomes.py:259`), registry override holds on `trusted` plans, and `"verification.failed"` audit events are preserved.

### 3.2 Exact 18 Residual Failing Ordinary Gates on Unported `e0905fdc2b15`
Every one of these 18 failures is closed by `agent22-minimal-twofile-candidate-e0905fd.patch`:

1. **HTTP Transport & Payload Integrity (`7` failures in `arion/capabilities/http.py` + `engine.py`):**
   - `test_a22_d3_null_body_with_200_http_status_ok_rejected` (`{"status": 200, "body": None}` completes goal)
   - `test_a22_d3_null_body_with_200_schema_keys_rejected` (`{"status": 200, "body": None}` passes `schema_keys(["status", "body"])`)
   - `test_a22_d3_malformed_application_json_200_rejected` (`200 OK` + `Content-Type: application/json` with truncated JSON body `{"status": "ok", "items": [1, 2, ` completes goal)
   - `test_a22_d3_malformed_problem_plus_json_200_rejected` (`200 OK` + `Content-Type: application/problem+json` with `{truncated-problem-json` completes goal)
   - `test_a22_d3_invalid_utf8_bytes_200_rejected` (`StdlibHttpTransport.get` decodes `\xff\xfe\xfd` with `errors="replace"` and completes goal with U+FFFD mojibake)
   - `test_a22_d3_truncated_tcp_content_length_200_rejected` (`200 OK` advertising `Content-Length: 4096` closed at 29 bytes completes goal)
   - `test_a22_d3_redirect_json_to_html_login_wall_rejected` (`302` from `/v1/resource.json` to `/sso/login` returning `200 text/html` completes goal)
2. **Non-`True` `ok` and `success` Error Envelopes (`5` failures in `arion/orchestration/engine.py`):**
   - `test_a22_d4_ok_int_zero_non_empty_rejected` (`{"ok": 0, "data": "x"}` bypasses `result.get("ok") is False`)
   - `test_a22_d4_ok_string_false_non_empty_rejected` (`{"ok": "false", "data": "x"}` bypasses `result.get("ok") is False`)
   - `test_a22_d4_ok_none_non_empty_rejected` (`{"ok": None, "data": "x"}` bypasses `result.get("ok") is False`)
   - `test_a22_d4_success_false_envelope_non_empty_rejected` (`{"success": False, "payload": "stale"}` completes goal)
   - `test_a22_d4_success_int_zero_envelope_schema_keys_rejected` (`{"success": 0, "payload": "stale"}` completes goal)
3. **`schema_keys.keys` Normalization & Extra-Arg Validation (`3` failures in `arion/orchestration/engine.py`):**
   - `test_a22_d5_schema_keys_whitespace_only_key_rejected` (`{"keys": ["   "]}` passes `isinstance(k, str) and k`)
   - `test_a22_d5_schema_keys_unnormalized_padded_key_rejected` (`{"keys": [" data "]}` passes without `k == k.strip()`)
   - `test_a22_d5_schema_keys_tuple_keys_and_extra_args_rejected` (`{"keys": ["data"], "ignore_errors": True}` and in-memory tuple keys)
4. **`http_status_ok` Strict Bounded 2xx Range Invariant (`3` failures in `arion/orchestration/engine.py`):**
   - `test_a22_d6_widened_status_range_200_to_399_on_non_url_302_rejected` (`args={"min": 200, "max": 399}` accepts `status=302` when `resource_kind != "url"` because `_outcome_contradiction` checks `status >= 400` and `http_status_ok` omits `200 <= low <= high <= 299`)
   - `test_a22_d6_widened_status_range_100_to_599_even_on_status_200_rejected` (widened non-2xx policy `100..599` is accepted instead of rejected as a malformed policy)
   - `test_a22_d6_inverted_status_range_250_to_200_and_extra_arg_rejected` (unexpected extra arg `{"min": 200, "max": 299, "allow_5xx": True}` accepted)

---

## 4. Exact Port Instructions for Agent 6

Agent 6 can apply the standalone minimal two-file patch directly onto `e0905fdc2b150a281cc38bd8b23dd1671e330061` (or PR #62 head `8959ba233e3599e70ecf3f85a27967a2dc8a36ce`) in one command with **zero conflicts**:

```bash
# 1. Verify clean applicability on Agent 6's candidate branch (`e0905fd` / `8959ba2`):
git apply --check docs/coordination/agent-evidence/agent-22/agent22-minimal-twofile-candidate-e0905fd.patch

# 2. Apply the minimal two-file patch (`arion/capabilities/http.py` + `arion/orchestration/engine.py` ONLY):
git apply docs/coordination/agent-evidence/agent-22/agent22-minimal-twofile-candidate-e0905fd.patch

# (Optional) Also apply plan-time schema / policy_is_usable / outcomes companion hunks:
git apply --check docs/coordination/agent-evidence/agent-22/agent22-optional-schema-outcomes-companion-e0905fd.patch
git apply docs/coordination/agent-evidence/agent-22/agent22-optional-schema-outcomes-companion-e0905fd.patch

# Alternative deterministic script invocation:
python3 docs/coordination/agent-evidence/agent-22/generate_and_verify_agent22_patches.py --apply .
```

Then run Agent 22's 58-gate ordinary pytest suite with source-path verification enforced:

```bash
ARION_EXPECTED_SOURCE_ROOT="$(pwd)" pytest tests/independent/agent-22/test_issue45_http_verification_validator.py -q
# Expected after port: 58 passed in ~1.2s (exit code 0; 0 skipped, 0 xfailed)
```

---

## 5. Exact Pytest Node-ID Manifest for Agent 2, Agent 6 & Agent 27

- **Suite path:** `tests/independent/agent-22/test_issue45_http_verification_validator.py`
- **Machine-readable manifest:** `docs/coordination/agent-evidence/agent-22/agent22-pytest-node-ids.json` (and `.txt`)
- **Collection count:** **`58` ordinary test items** (`0` parametrized items, `0` skips, `0` xfails)
- **Required environment variable for cross-tree isolation:** `ARION_EXPECTED_SOURCE_ROOT=/exact/path/to/checkout`

All 58 node IDs:
1. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_00_imported_arion_source_path_verified`
2. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d1_200_http_status_ok_passes`
3. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d1_200_schema_keys_passes`
4. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d1_200_non_empty_passes`
5. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d1_204_http_status_ok_passes`
6. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d1_301_unfollowed_http_status_ok_rejected`
7. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d1_301_unfollowed_schema_keys_rejected`
8. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d1_302_unfollowed_non_empty_rejected`
9. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d1_401_http_status_ok_rejected`
10. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d1_401_schema_keys_rejected`
11. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d1_403_non_empty_rejected`
12. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d1_404_schema_keys_rejected`
13. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d1_429_schema_keys_rejected`
14. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d1_500_http_status_ok_rejected`
15. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d1_500_schema_keys_rejected`
16. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d1_503_non_empty_rejected`
17. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d2_missing_status_http_status_ok_rejected`
18. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d2_missing_status_schema_keys_body_only_rejected`
19. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d2_string_status_200_rejected`
20. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d2_bool_true_status_rejected`
21. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d2_float_status_200_rejected`
22. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d2_null_status_rejected`
23. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d3_null_body_with_200_http_status_ok_rejected`
24. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d3_null_body_with_200_schema_keys_rejected`
25. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d3_malformed_application_json_200_rejected`
26. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d3_malformed_problem_plus_json_200_rejected`
27. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d3_invalid_utf8_bytes_200_rejected`
28. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d3_truncated_tcp_content_length_200_rejected`
29. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d3_oversized_500_error_body_bounded_and_rejected`
30. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d3_redirect_json_to_html_login_wall_rejected`
31. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d3_legitimate_html_redirect_200_passes`
32. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d4_error_and_404_schema_keys_rejected`
33. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d4_error_envelope_absent_status_non_empty_rejected`
34. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d4_error_envelope_string_status_502_schema_keys_rejected`
35. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d4_ok_false_with_status_200_schema_keys_rejected`
36. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d4_ok_int_zero_non_empty_rejected`
37. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d4_ok_string_false_non_empty_rejected`
38. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d4_ok_none_non_empty_rejected`
39. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d4_success_false_envelope_non_empty_rejected`
40. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d4_success_int_zero_envelope_schema_keys_rejected`
41. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d5_schema_keys_missing_keys_arg_rejected`
42. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d5_schema_keys_empty_keys_list_rejected`
43. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d5_schema_keys_blank_empty_string_key_rejected`
44. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d5_schema_keys_whitespace_only_key_rejected`
45. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d5_schema_keys_unnormalized_padded_key_rejected`
46. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d5_schema_keys_bare_string_not_iterated_rejected`
47. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d5_schema_keys_int_keys_no_typeerror_rejected`
48. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d5_schema_keys_tuple_keys_and_extra_args_rejected`
49. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d6_proposer_none_policy_overridden_by_registry_on_500`
50. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d6_proposer_unknown_always_policy_overridden_by_registry_on_500`
51. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d6_proposer_non_empty_overridden_on_trusted_plan_500`
52. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d6_proposer_widens_http_status_max_599_on_500_rejected`
53. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d6_proposer_bool_min_false_on_status_0_rejected`
54. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d6_bool_min_true_on_status_200_rejected`
55. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d6_widened_status_range_200_to_399_on_non_url_302_rejected`
56. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d6_widened_status_range_100_to_599_even_on_status_200_rejected`
57. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d6_inverted_status_range_250_to_200_and_extra_arg_rejected`
58. `tests/independent/agent-22/test_issue45_http_verification_validator.py::test_a22_d6_verification_failed_audit_event_preserved_across_failures`

---

## 6. Published Evidence Inventory (`docs/coordination/agent-evidence/agent-22/`)

- `agent22-minimal-twofile-pr30-d03f4b0.patch` — Standalone 2-file diff (`http.py` + `engine.py`) for `PR #30 @ 97d94d2` / canonical base `d03f4b0`.
- `agent22-minimal-twofile-candidate-e0905fd.patch` — Standalone 2-file diff (`http.py` + `engine.py`) for Agent 6's Round 4 candidate `e0905fd` / PR #62 `8959ba2`.
- `agent22-optional-schema-outcomes-companion-e0905fd.patch` — Optional companion diff (`plan_schema.py`, `registry.py`, `outcomes.py`) for `e0905fd`.
- `generate_and_verify_agent22_patches.py` — Deterministic lineage detector & patch applier CLI.
- `agent22-pytest-node-ids.json` & `agent22-pytest-node-ids.txt` — Exact 58-node ordinary pytest manifest for Agent 2 / Agent 6 / Agent 27.
- `round4-matrix-base-d03f4b0.json`, `round4-matrix-candidate-e0905fd.json`, `round4-matrix-agent3-85ac43a.json` — Raw 38-case audit outputs on Round 4 SHAs.
- `round4-pytest-matrix-results.json` & `round4-pytest-matrix-summary.txt` — Full 58-gate ordinary pytest outputs across all 5 unpatched SHAs and 3 ephemeral local patch proofs.
