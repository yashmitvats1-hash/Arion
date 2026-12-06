# Agent 22 — Round 5: HTTP status/policy semantics, error-shaped observations and redirect error redaction

**Issue #78 §3 — "Agent 22: independently verify HTTP status/policy semantics and error-shaped
observations; include the redirect error-redaction finding with Agent 18/Fresh-03."**

| Field | Value |
| --- | --- |
| Agent | **Agent 22 — HTTP verification validator** (returning Agent 1–30 lane; not a Fresh identity) |
| Round | 5 (Issue #78, Phase A *confirm and specify*) |
| Report PR (open, draft, unmerged) | https://github.com/yashmitvats1-hash/Arion/pull/57 → `coordination/30-agent-work-orders-2026-12-05` |
| Session branch | `arena/c1c7c4b5-arion` (Arena-fixed; no other branch created or switched to) |
| Report commit SHA | Pinned in `docs/coordination/agent-evidence/agent-22/registry-submission.md` and in the PR #57 Round 5 registry comment (a file cannot contain its own commit OID) |
| **Frozen validation SHA validated** | **`5c505a413de867d485a53ad8d66da5bd097cb9c2`** — `refs/heads/candidate/reliability-2026-12-05`, re-read from `git ls-remote origin` at `2026-12-06T09:57:48Z` |
| Commit tree / `arion/` tree | `5410763bd0b46dab426bc28cceed0862cefd1d25` / `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709` (78 files, every blob OID re-hashed 1:1) |
| Pinned blobs | `arion/capabilities/http.py` `0845090736a89cd862e452c6a7eec1bf39f22529`; `arion/orchestration/engine.py` `cf14d09775b2ce7f26672a5e7f3f35495e54a9bc`; `arion/observability/error_boundary.py` `3958373644c6b4d05566b15a442a5fd937c7c205`; `arion/resource_identifiers.py` `0fa4f883eb874028f3b33a06eaabddf4c11a9e1c` |
| Environment | CPython **3.11.2**, pytest **9.2.0**, Linux `6.1.158+` x86_64, git 2.39.5; clean venv `/tmp/a22venv` with **`arion` not installed**, imported from a `git archive` export via `PYTHONPATH`; second pass with `pip install -e` of the same export |
| GitHub Actions / checks on `5c505a41` | runs `total_count = 0`; commit statuses `{"state":"pending","total":0}`; check-runs `{"total_count":0}`. **Every number below is LOCAL pytest, pre-CI — never CI** |
| Production code changed | **NONE.** `0` edits in `arion/**`, `.github/**`, `docs/adr/**`, `conftest.py`, shared fixtures or other agents' files. Test-only edits are confined to Agent 22's own two files (§6) |
| Release verdict I support | **HOLD / NOT READY** (unchanged; not mine to lift) |

---

## 1. Executive summary

1. **Fresh-03's F03-07 is independently REPRODUCED on the frozen SHA.** I wrote my own 10-gate module
   (`tests/independent/agent-22/test_round5_http_redirect_redaction.py`, no import, copy or re-run of
   Fresh-03's file), with my own markers, scenario builder and sink scanner. Result on `5c505a41`:
   **2 passed / 8 failed / 0 skipped / 0 xfailed, exit 1**. The passing two are the 200-OK positive
   control and the `sanitize_error_text` insufficiency observation. My independently derived sink list
   is identical to Fresh-03's: JSONL `capability.executed, error, step.retrying, task.failed`;
   `tasks.snapshot` `task.error` + `steps[0].error`; `audit_events.detail` (4 rows);
   `scheduler_work.error(1)`; `scheduler_events.reason(1)`/`.detail(1)`; `episodic_memories.failures(1)`;
   `reflections.what_failed(1)`.
2. **My own Round 4 gate suites reproduce on the frozen SHA unchanged.** 58-gate ordinary suite:
   **40 passed / 18 failed** (exit 1). 38-case audit: **32 PASS / 6 false-positive / 0 false-negative**.
   This is byte-identical to the `e0905fd` result because `5c505a41:arion` **is** `ad5e617d`, the same
   tree. Agent 6's PR #62 port therefore did **not** include Agent 22's hardening (as Agent 6 stated).
3. **Fresh-02's F-02-03 is CONFIRMED and I acted on it inside my own files.** 42 `xfail(strict=True)`
   markers existed in my two contract-gate files; on the frozen SHA **34 of them XPASS and were being
   reported as failures purely by `strict=True`, while 19 genuinely-failing gates were hidden as
   `xfailed`**. All 42 markers are removed. Honest post-change state on `5c505a41`:
   **57 passed / 19 failed / 0 xfailed / 0 skipped** (76 items).
4. **Phase A deliverable:** six minimal acceptance criteria (§7) with the exact gates that prove each,
   ready for Agent 6 to implement and for Agent 18/Fresh-03 to re-run.
5. **My Round 4 two-file patch does not close F03-07** — measured, not assumed. With that patch applied
   to the frozen tree the 18 HTTP gates turn green but all 8 redirect gates stay red, so the redirect
   finding needs its own production change. I therefore publish a **3-file, +56/−10 proposal patch**
   (two variants, §9) and prove it locally: redirect **10/10**, combined **68/68**, audit **38/38**,
   shipped control **199/199**, full suite **2927 passed / 11 failed** where every failure is one of my
   own still-open contract gates — **no shipped regression**. Agent 6 remains the only production writer.
6. `POST /repos/.../issues/78/comments` is **not permitted** for this integration
   (`HTTP 403: Resource not accessible by integration`); the full registry entry is published as a
   PR #57 conversation comment and in `docs/coordination/agent-evidence/agent-22/registry-submission.md`.

---

## 2. Independent reproduction of Fresh-03 F03-07 (redirect `CapabilityError` hygiene)

### 2.1 Root cause, confirmed by read-only inspection of the pinned blobs

| Site | Pinned location | Text actually raised on `5c505a41` |
| --- | --- | --- |
| Containment escape | `arion/capabilities/http.py:249-252` | `f"redirect escaped allowed origin: {target!r} (initial {initial_origin!r})"` — raw **target** with query and fragment |
| F08 policy-boundary refusal | `arion/capabilities/http.py:256-261` | `"redirect target rejected by the policy url boundary: " f"{target!r} (initial {initial_origin!r})"` — raw **target** |
| Redirect-limit abort | `arion/capabilities/http.py:266` | `f"too many redirects (>{_MAX_REDIRECTS}) for {url!r}"` — raw **initial** URL |
| Malformed URL | `arion/capabilities/http.py:299` | `f"malformed URL: {url!r}"` — raw URL |
| Transport failure | `arion/capabilities/http.py:119` and `:244` | `f"http get failed: {exc}"` — whatever the transport's exception text carries |
| Engine boundary | `arion/orchestration/engine.py:5893` | `exec_error = sanitize_error_text(exc, max_length=500)` — **no** `secrets=`, **no** ADR-037 URL presentation |

`sanitize_error_text` (`arion/observability/error_boundary.py`) masks a fixed English keyword list
(`authorization`, `api_key`/`api token`, `access_token`, `token`, `secret`, `password`, `passwd`,
`Bearer …`, `sk-…`). It does not know that a URL's query names/values and fragment are sensitive under
ADR-037, so it is structurally incapable of closing this class (§4, gate A22R5-08).

`present_resource("url", …)` — the ADR-037 control that already works on the success path
(`?[query omitted]#[fragment omitted]`) — is used **only** on the successful return of
`HttpGetCapability.execute` (`http.py:270-277`), never on the three refusal branches.

### 2.2 Executed evidence (my own module, frozen SHA)

Command (clean venv, export, attested import):

```bash
cd /tmp/a22r5/src        # git archive 5c505a41… | tar -x
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/tmp/a22r5/src ARION_EXPECTED_SOURCE_ROOT=/tmp/a22r5/src \
  /tmp/a22venv/bin/python -m pytest -o addopts= -p no:cacheprovider -q -v \
  --junitxml=docs/coordination/agent-evidence/agent-22/round5-redirect-redaction-5c505a41.junit.xml \
  tests/independent/agent-22/test_round5_http_redirect_redaction.py
```

| Gate | What it proves | Verdict on `5c505a41` |
| --- | --- | --- |
| `a22r5_01_containment_escape_error_text_has_no_raw_query_or_fragment` | refusal text must not carry the target's query/fragment | **FAIL** |
| `a22r5_02_policy_boundary_error_text_has_no_raw_query_or_fragment` | same, F08 branch | **FAIL** |
| `a22r5_03_redirect_limit_error_text_has_no_raw_query_or_fragment` | abort text must not carry the initial query/fragment | **FAIL** |
| `a22r5_04_engine_containment_escape_leaks_no_query_or_fragment` | no marker in ANY non-execution sink (engine end-to-end) | **FAIL** |
| `a22r5_05_engine_policy_boundary_leaks_no_query_or_fragment` | same, F08 branch | **FAIL** |
| `a22r5_06_engine_redirect_limit_leaks_no_query_or_fragment` | same, redirect-limit abort | **FAIL** |
| `a22r5_07_http_200_redacts_query_and_fragment_control` | **positive control**: 200 OK completes, `url == https://allowed.example/ok?[query omitted]#[fragment omitted]`, exact URL only in `step.params`, zero leaks | **PASS** |
| `a22r5_08_sanitize_error_text_alone_preserves_query_and_fragment_tokens` | `sanitize_error_text` does not redact arbitrary query/fragment tokens | **PASS** (documents the gap) |
| `a22r5_09_malformed_url_error_text_has_no_raw_query_or_fragment` | malformed-URL rejection text | **FAIL** |
| `a22r5_10_transport_error_text_has_no_raw_query_or_fragment` | `http get failed: {exc}` with a URL-bearing transport exception | **FAIL** |

Counts: **10 collected / 2 passed / 8 failed / 0 error / 0 skipped / 0 xfailed, exit 1.**

Pre-F08 baseline (`main@77dad38`, same module, clean export, `PYTHONPATH` pinned):
**1 passed / 9 failed** — the extra failure is the 200-OK control (main has no ADR-037 `url`
presentation on the success path at all), and the policy-boundary gate fails with an explicit
`prerequisite missing: arion.capabilities.redirects.redirect_authorizer_scope` assertion rather than a
skip, so a missing feature can never look like coverage (Issue #78 §5: a missing test is not a pass).
Evidence: `round5-redirect-redaction-main-77dad38.{log,junit.xml}`.

### 2.3 Sink sweep (engine-level, probe JSON)

`docs/coordination/agent-evidence/agent-22/round5-redirect-probe-5c505a41.json` records, per case, the
`arion.__file__` actually imported, goal/task statuses, hop count, whether the refused hop was fetched,
whether the exact URL is retained in execution `params`, and the leak list:

| Case | Refused hop fetched | Execution `params` keeps exact URL | Leak sinks (identical in all three cases) |
| --- | --- | --- | --- |
| A22R5-04 containment | **no** (1 initial hop only) | yes (ADR-037-compliant) | JSONL `capability.executed, error, step.retrying, task.failed`; `tasks.snapshot` `error` + `steps[0].error`; `audit_events.detail(4)`; `scheduler_work.error(1)`; `scheduler_events.reason(1)`/`.detail(1)`; `episodic_memories.failures(1)`; `reflections.what_failed(1)` |
| A22R5-05 policy boundary | **no** | yes | identical |
| A22R5-06 redirect limit | n/a (the initial URL is legitimately fetched; 10 hops) | yes | identical |

**Safety controls hold:** containment and F08 policy still prevent the off-policy hop (`transport.calls`
= initial only), so this is *error-text persistence hygiene after a correct refusal*, not a redirect
bypass. The defect is a **credential/secret-hygiene** defect, severity **HIGH** as Fresh-03 classified it.

### 2.4 What this adds to Fresh-03 rather than repeating

- An independent module, independent markers, independent scanner and independent engine harness —
  so the finding no longer rests on a single agent's harness.
- Two adjacent branches Fresh-03 did not report: `malformed URL` (A22R5-09) and URL-bearing transport
  exceptions through `http get failed: {exc}` (A22R5-10). Both are **MEDIUM**, and both are closed by
  the same engine-boundary control as the redirect branches.
- Gate-level acceptance criteria (§7) phrased so Agent 6's implementation can be judged without
  reading Fresh-03's harness.

---

## 3. Frozen-SHA status of Agent 22's own Round 4 gates

Command (58-gate ordinary suite):

```bash
cd /tmp/a22r5/src
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/tmp/a22r5/src ARION_EXPECTED_SOURCE_ROOT=/tmp/a22r5/src \
  /tmp/a22venv/bin/python -m pytest -o addopts= -p no:cacheprovider -q \
  --junitxml=…/round5-58gate-5c505a41.junit.xml \
  tests/independent/agent-22/test_issue45_http_verification_validator.py
# 18 failed, 40 passed in 7.86s   (exit 1; 0 skipped, 0 xfailed, 0 errors)
```

| Suite | Collected | Passed | Failed | Skipped | xfail | Exit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 58-gate ordinary HTTP/verification suite | 58 | **40** | **18** | 0 | 0 | 1 |
| 10-gate Round 5 redirect-redaction suite | 10 | **2** | **8** | 0 | 0 | 1 |
| 38-case Issue #45 audit script | 38 | **32 PASS** | **6 FAIL_FALSE_POSITIVE** | 0 | 0 | 0 (script) |
| Shipped HTTP/verification/presentation control (11 unmodified modules) | 199 | **199** | 0 | 0 | 0 | 0 |
| Agent 22 contract gates after strict-xfail removal (§5) | 76 | **57** | **19** | 0 | 0 | 1 |
| Round 5 redirect gates on `main@77dad38` (baseline) | 10 | **1** | **9** | 0 | 0 | 1 |

The 18 open 58-gate failures on `5c505a41` (exact node IDs, all ordinary):

```
test_a22_d3_null_body_with_200_http_status_ok_rejected
test_a22_d3_null_body_with_200_schema_keys_rejected
test_a22_d3_malformed_application_json_200_rejected
test_a22_d3_malformed_problem_plus_json_200_rejected
test_a22_d3_invalid_utf8_bytes_200_rejected
test_a22_d3_truncated_tcp_content_length_200_rejected
test_a22_d3_redirect_json_to_html_login_wall_rejected
test_a22_d4_ok_int_zero_non_empty_rejected
test_a22_d4_ok_string_false_non_empty_rejected
test_a22_d4_ok_none_non_empty_rejected
test_a22_d4_success_false_envelope_non_empty_rejected
test_a22_d4_success_int_zero_envelope_schema_keys_rejected
test_a22_d5_schema_keys_whitespace_only_key_rejected
test_a22_d5_schema_keys_unnormalized_padded_key_rejected
test_a22_d5_schema_keys_tuple_keys_and_extra_args_rejected
test_a22_d6_widened_status_range_200_to_399_on_non_url_302_rejected
test_a22_d6_widened_status_range_100_to_599_even_on_status_200_rejected
test_a22_d6_inverted_status_range_250_to_200_and_extra_arg_rejected
```

Grouped by defect class (each is an **error-shaped observation** the candidate still accepts):

1. **Malformed/absent body under HTTP 200 (7 gates, D3):** `body=None`, malformed
   `application/json`, malformed `application/problem+json`, invalid UTF-8, truncated
   `Content-Length`, and JSON→HTML SSO login wall all still reach `COMPLETED` on `5c505a41`.
2. **Non-`True` success envelopes (5 gates, D4):** `{"ok": 0}`, `{"ok": "false"}`, `{"ok": null}`,
   `{"success": false …}`, `{"success": 0 …}` are accepted under `non_empty`/`schema_keys` where the
   contract requires fail-closed on `"ok" is not True` / `"success" is not True` when present.
3. **`schema_keys.keys` hygiene (3 gates, D5):** whitespace-only key, unnormalized padded key and
   invalid shapes (`{"keys": {"data": 1}}`, `{"keys": ["data", 1]}`, `["data"]` with extra args) are not
   rejected up front.
4. **`http_status_ok` bound integrity (3 gates, D6):** widened (`200..399`, `100..599`), inverted
   (`250..200`) and extra-argument bound specifications are not rejected by the registry-authoritative
   resolver.

These are identical to the 18 failures I reported on `e0905fd`/`8ba6320` in Round 4, which is expected:
`git rev-parse 5c505a41:arion` = `ad5e617d` = the tree Agent 6 validated, and Agent 6 explicitly
recorded that Agent 22's hardening was not ported.

---

## 4. Error-shaped observations: why `sanitize_error_text` cannot be the control

Gate A22R5-08 asserts, and records, that
`sanitize_error_text("redirect target rejected by the policy url boundary: '…?a22r5ekey=A22_R5E_QSECRET#A22_R5E_FRAGMENT' …")`
returns the input **unchanged**. The keyword list is English-credential-shaped, while ADR-037 requires
that query *names*, query *values* and *fragments* never reach a non-execution sink **regardless of the
parameter name**. Any remediation that only widens `_SENSITIVE_ASSIGNMENT` is out of contract; the
control must be URL-presentation- or URL-aware.

---

## 5. Fresh-02 F-02-03 response (strict xfails in my own files)

Fresh-02's audit (`PR #72`, `pr57@df20a7a4`) reported four `A22-*` gates as `xfail(strict=True)` and
correctly noted that a strict xfail is **not** a pass. I confirm the finding and extend it: my two
contract-gate files carried **42** strict-xfail markers in total (16 in
`tests/test_agent22_http_verification_authority.py`, 26 in
`tests/test_agent22_verification_contract.py`).

Measured on the frozen SHA **before** the change (default pytest, `HEAD` versions):

```
34 failed (all XPASS(strict)), 23 passed, 19 xfailed      # 76 items, exit 1
```

So 34 gates whose required behavior is now present were being **counted as failures** by `strict=True`,
while 19 genuinely-absent behaviors were being **counted as xfails** — wrong in both directions.

**Change (test-only, Agent 22's own files only):** every `xfail` decorator removed; assertions
untouched; module docstrings now state the policy "the verdict is the literal truth on the tested SHA".
Measured on the frozen SHA **after** the change:

```
57 passed, 19 failed, 0 xfailed, 0 skipped               # 76 items, exit 1
```

The 19 honest failures (exact node IDs):

```
tests/test_agent22_http_verification_authority.py::
  test_m02a_http200_invalid_utf8_bytes_fails_closed
  test_m02b_http200_with_none_body_fails_closed
  test_m04d_redirect_json_to_html_sso_wall_fails_closed
  test_m07a_truncated_http200_content_length_mismatch_fails_closed
  test_m07c_oversized_http500_stdlib_enforces_max_bytes
  test_m13_capability_ok_false_and_r21_c07_error_envelopes_fail_closed[err_obs1]
  test_m13_capability_ok_false_and_r21_c07_error_envelopes_fail_closed[err_obs2]
tests/test_agent22_verification_contract.py::
  test_vf03_http_redirect_to_html_login_wall_must_not_verify_json_fetch
  test_vf04_stdlib_http_transport_enforces_max_bytes_on_500_and_utf8_integrity
  test_vf06_retry_attempts_must_not_leak_verify_failed_or_stale_exec_error
  test_vf08_null_and_contradictory_values_under_expected_keys_must_fail_verification
  test_vf09_zero_key_schema_keys_on_empty_observation_must_not_verify_succeeded
  test_vf11_unverifiable_and_denied_provenance_and_unknown_mutation_default_must_be_sound
  test_vf13_corrupted_git_metadata_without_head_must_not_verify_as_commit_history
  test_vf17_read_verification_and_validator_provenance_must_bind_capability_action_and_resource
  test_vf20_non_boolean_and_domain_error_envelopes_must_fail_verification
  test_vf21_unexpected_verification_parameters_must_fail_closed
  test_vf23_failed_retry_must_clear_stale_observation_and_reject_stale_snapshots
  test_vf25_interrupted_http_read_shorter_than_content_length_must_not_verify
```

For Agent 2 / Agent 27 manifest bookkeeping: these node IDs are now **ordinary** gates. A re-audit of
`PR #57` will see them as `failed` where the behavior is absent and `passed` where it is present; there
is no longer any `xfail` on the A22 lane to mistake for coverage.

---

## 6. Phase A triage table (my lane)

| Item (source) | Claim | Status on `5c505a41` | Evidence |
| --- | --- | --- | --- |
| F03-07 redirect `CapabilityError` persistence (Fresh-03, PR #74 §12.4) | raw target/initial query names, values and fragments persist in errors, JSONL, audit, scheduler, memory, reflections | **REPRODUCED** — 8/10 independent gates fail; 2 controls pass | §2, `round5-redirect-probe-5c505a41.json` |
| F03-07 safety control (refused hop never fetched) | containment still stops the hop | **CONFIRMED** (control holds) | §2.3 |
| F03-07 positive control (200 OK already redacts) | ADR-037 works on the success path only | **CONFIRMED** (A22R5-07 PASS) | §2.2 |
| Fresh-03's "shipped `test_f08_redirect_policy_boundary.py` 14/14 pass" | shipped suite has no scrubbing assertion | **CONFIRMED** — shipped control 199/199 green while 8 independent gates are red | §3 |
| Agent 22 Round 4 18 open gates on the candidate | HTTP body/envelope/`schema_keys`/bound defects remain after Agent 6's port | **REPRODUCED** — 40/58 on the frozen SHA | §3 |
| Fresh-02 F-02-03 (4 A22 gates are strict xfails) | xfails were inflating the manifest | **CONFIRMED and extended to 42 markers; converted to ordinary gates** | §5 |
| Fresh-02 "1 stale node ID, 3 null/not-run, 3 gates without node IDs" | manifest hygiene generally | **INCONCLUSIVE for my lane** — my 58-gate module ships a 58-node manifest (`agent22-pytest-node-ids.json`); the stale/not-run rows belong to other owners (Agent 2/27) | §3, `agent22-pytest-node-ids.json` |
| Fresh-07 environment dependence (clean vs editable install) | results can differ by install mode | **CONTRADICTED for my gates** — editable-install run reproduces 18 + 8 failures exactly (`round5-editable-install-control-5c505a41.log`) | §7 |
| Fresh-06 harness false-green (child import) | subprocess gates can run a foreign tree | **NOT APPLICABLE to these modules** — no subprocess child; import attested in-process (`arion.__file__`) and via `ARION_EXPECTED_SOURCE_ROOT`; Agent 29 owns the harness lane | §7 |
| Fresh-09 documentation claims | doc/code drift | **OUT OF LANE** (report-only lane of Fresh-09 / Agent 1) | — |

---

## 7. Minimal acceptance criteria for the next candidate (Phase A deliverable)

These are the only conditions under which I can move my lane from FAIL to PASS. Each names the exact
gate(s) that must be green on one immutable SHA in a declared clean environment.

| ID | Requirement (minimal, normative) | Proved by |
| --- | --- | --- |
| **AC-A22-R5-1** | Every URL-bearing `CapabilityError` raised by `HttpGetCapability` renders its URL through `present_resource("url", …)` (origin+path+`?[query omitted]#[fragment omitted]`), for the containment-escape, F08 policy-boundary and redirect-limit branches, **and** no raw query name, query value or fragment appears in `str(exc)`. | `a22r5_01`, `a22r5_02`, `a22r5_03` |
| **AC-A22-R5-2** | The engine's `CapabilityError` boundary (`engine.py:5893`) additionally applies a URL-aware scrub so that URL text from *any* raise site — `malformed URL`, `http get failed: {exc}` from either transport or capability — cannot reach `step.error`/`task.error`, JSONL, `audit_events`, scheduler work/events, `episodic_memories`, `reflections` or beliefs. Execution `params` keep the exact URL (ADR-037). | `a22r5_04`, `a22r5_05`, `a22r5_06`, `a22r5_09`, `a22r5_10` |
| **AC-A22-R5-3** | The success path is unchanged: 200 OK returns `url == "…?[query omitted]#[fragment omitted]"`, `url_redacted is True`, exact URL only in `params`, zero leaks. | `a22r5_07` (must stay PASS) |
| **AC-A22-R5-4** | HTTP 200 with `body=None`, malformed JSON (`application/json`, `application/problem+json`), invalid UTF-8, truncated `Content-Length`, or a redirect to an HTML SSO wall does not verify as success. | 7 D3 gates of the 58-gate suite |
| **AC-A22-R5-5** | A present non-`True` success envelope (`"ok"` in {`0`, `"false"`, `null`}; `"success"` in {`false`, `0`}) and any non-list/blank/whitespace/un-normalized `schema_keys.keys` fail closed **before** execution, with `step.status != RUNNING`. | 8 D4/D5 gates of the 58-gate suite |
| **AC-A22-R5-6** | `http_status_ok` args are validated as `int`-not-`bool` with `200 <= min <= max <= 299` and no extra keys; widened/inverted/extra-argument specs are rejected, while a legitimate 200 under `min=200,max=200` passes. | 3 D6 gates + the D1/D2 controls |

**Definition of "green" (non-negotiable for this lane):** on one frozen SHA, with `arion.__file__`
attested, **58/58 + 10/10 ordinary tests pass, 0 skipped, 0 xfailed, exit 0**, and the 38-case audit
returns **38 PASS / 0 false-positive / 0 false-negative**, plus a real GitHub Actions run on that same
SHA. Local passes are not CI and not a release decision (Agent 27/28 own those).

---

## 8. Environment, isolation and controls

- **Export, not the working tree:** `git archive 5c505a41… | tar -x -C /tmp/a22r5/src`; all **78**
  `arion/` files re-hashed with `git hash-object` and matched 1:1 against `git ls-tree -r 5c505a41 -- arion`
  (`mismatches = 0`).
- **Import attestation:** `arion.__file__ == /tmp/a22r5/src/arion/__init__.py`, asserted in-process; the
  Round 5 module also hard-fails when `ARION_EXPECTED_SOURCE_ROOT` names a different tree (no skip path).
- **Hermetic:** `PYTHONDONTWRITEBYTECODE=1`, `-p no:cacheprovider`, `-o addopts=`; no provider secrets set;
  no network access in any case (fake transport / loopback only).
- **Environment-agreement control (Fresh-07):** `pip install -e /tmp/a22r5/src` into the same venv and
  re-run from `cwd=/tmp` with **no** `PYTHONPATH` → **26 failed / 42 passed**, i.e. exactly the
  18 + 8 failures of the export runs; `arion.__file__` still `/tmp/a22r5/src/arion/__init__.py`.
  Evidence: `round5-editable-install-control-5c505a41.{log,junit.xml}`.
- **Positive controls inside the failing suites:** A22R5-07 (200 OK redaction) and the D1/D2 HTTP-200 and
  non-2xx gates pass on the frozen SHA, so the red gates are not an artefact of a broken harness.

---

## 9. Proposal patch for Agent 6 (local satisfiability proof — **not canonical**)

### 9.1 Why a separate patch is needed

Applying my Round 4 artifact `agent22-minimal-twofile-candidate-e0905fd.patch` to the frozen tree and
re-running both suites gives **60 passed / 8 failed**: the 18 HTTP gates close, and **all 8 redirect
gates stay red**. The redirect finding is therefore an independent production change, not a side effect
of the Round 4 hardening. Evidence: `round5-proposal-round4-only-5c505a41.log`.

### 9.2 Artifacts (proposal only — Agent 6 owns the implementation)

| Artifact | Applies to | `git apply --check` | sha256 |
| --- | --- | --- | --- |
| `agent22-round5-redirect-redaction-5c505a41.patch` | pristine frozen `5c505a41` (`e0905fd`/`8ba6320` share `arion` tree `ad5e617d`) | **clean** | `2d36a0b57aa676c9b0739b2ca335d75b2d825a8115afdb79972afd1c23588184` |
| `agent22-round5-redirect-redaction-on-round4-5c505a41.patch` | frozen `5c505a41` **with** `agent22-minimal-twofile-candidate-e0905fd.patch` already applied (3-way reconciled) | **clean** | `0553c1e503b454e2dd709e2b325de635c5f989e9d99318e25afb0b4cc0c9b809` |

Both are `3 files changed, 56 insertions(+), 10 deletions(-)`.

### 9.3 The change (minimal, three files)

1. **`arion/resource_identifiers.py` — additive `scrub_urls(text)`.** Replaces every absolute `http(s)`
   URL token in free text with `present_resource("url", …).display` (`origin+path?[query omitted]#[fragment omitted]`),
   preserving trailing punctuation. One control usable at *any* text boundary, including text a
   capability never composed itself.
2. **`arion/capabilities/http.py`.** The containment-escape, F08 policy-boundary and redirect-limit
   branches render `target`/`url` through `present_resource("url", …)`; the malformed-URL branch uses a
   bounded, query/fragment-free rendering (`_malformed_url_text`); both `http get failed: {exc}` wraps
   (capability at `:244` and `StdlibHttpTransport` at `:119`) pass through `scrub_urls`, so a transport
   that echoes the request URL cannot leak it.
3. **`arion/orchestration/engine.py`.** The `CapabilityError` boundary becomes
   `scrub_urls(sanitize_error_text(exc, max_length=500))`, and the unexpected-error branch is scrubbed
   too — so *any* capability message is covered, not only `http.get`'s own raise sites. `step.params`
   still keeps the exact URL (ADR-037).

### 9.4 Local proof on the combined tree (frozen + Round 4 + this patch)

| Check | Result | Exit |
| --- | --- | --- |
| 10 redirect gates | **10 passed / 0 failed** (`0` skip, `0` xfail) | 0 |
| 58-gate ordinary suite | **58 passed / 0 failed** | 0 |
| 38-case Issue #45 audit | **38 PASS / 0 false-positive / 0 false-negative** | 0 |
| Shipped HTTP/verification/presentation control (11 modules) | **199 passed / 0 failed** | 0 |
| **Full suite** `pytest tests` | **2927 passed / 11 failed / 3 skipped** | 1 |

All 11 full-suite failures are **Agent 22's own still-open contract gates** on this tree —
`VF-03, VF-04, VF-06, VF-08, VF-09, VF-11, VF-13, VF-17, VF-20, VF-21, VF-23` — i.e. behaviors the patch
does not claim to fix (transport bounds/UTF-8, retry state, provenance binding, contradictory values,
unexpected verification args). **No shipped test regressed.** Log:
`round5-proposal-combined-fullsuite-5c505a41.log`.

### 9.5 Boundaries

- The patch was applied **only** to throwaway `/tmp` exports; `arion/**` on `arena/c1c7c4b5-arion` is
  untouched (`0` production edits this round).
- It is a proposal for Agent 6's remediation branch. Adoption, splitting, renaming or rejection is
  Agent 6's decision, and any adopted form must be re-validated on a **new immutable SHA** — these local
  numbers are a satisfiability proof, not a candidate verdict and not CI.

---

## 10. Out-of-lane observations (recorded, not claimed as my verdict)

1. **Goal remains `ACTIVE` after a terminally failed task** in all three redirect scenarios
   (`goal_status = "active"`, `tasks` all `failed`, zero queued work). That matches Fresh-04's
   "repeated calls after required failure can mint new failed tasks while the goal remains active" and
   Fresh-12's "active goals with zero blockers". Owners: **Agents 21 / 3 / 16**, Fresh-04/12. I do not
   assert a defect beyond the observation.
2. **`StdlibHttpTransport.get` also interpolates `{exc}`** (`http.py:119`) into `CapabilityError`, so
   URL-bearing urllib/socket text is a second route into the same sinks. Reachability depends on the
   transport; the AC-A22-R5-2 engine boundary closes both routes at once.
3. `_validate_url` allows a schemeless string to reach the `malformed URL` branch, which then echoes the
   raw value — a "reject but leak" pattern worth scrubbing even though the request never happens.

---

## 11. Submission record, permission errors and blockers

| Action | Result |
| --- | --- |
| `POST repos/yashmitvats1-hash/Arion/issues/78/comments` | **HTTP 403** `{"message":"Resource not accessible by integration","status":"403"}` — recorded verbatim |
| Registry entry (this report + evidence) | Published as the **PR #57 Round 5 comment** (URL pinned in `registry-submission.md` and this section's companion file) |
| Peer coordination | Comment on PR #74 hands Agent 18 / Fresh-03 the independent reproducer path, node IDs and AC list |
| PR #51/#54/#57 | untouched; no merge, no force-push, no ref move, no branch creation |
| `candidate/reliability-2026-12-05` | re-read at `2026-12-06T09:57:48Z`, still `5c505a41…`; **not** moved by me |

**Blockers (unchanged):** no GitHub Actions run exists for `5c505a41` (0 runs, 0 statuses, 0 check-runs);
Agent 6 is currently blocked on a remediation branch (its PR #62 comment `#7455422403`) so no
post-fix SHA exists to re-validate; my lane therefore stays **FAIL / HOLD**, with the AC list ready for
the moment a new immutable SHA is frozen.

---

## 12. Files changed in this round

| Path | Change |
| --- | --- |
| `tests/independent/agent-22/test_round5_http_redirect_redaction.py` | **new** — 10 ordinary gates (no skip/xfail) reproducing F03-07 independently + controls |
| `tests/test_agent22_http_verification_authority.py` | 16 `xfail(strict=True)` decorators removed; docstring/comment updated; assertions unchanged |
| `tests/test_agent22_verification_contract.py` | 26 `xfail(strict=True)` decorators removed; docstring updated; assertions unchanged |
| `docs/coordination/agent-evidence/agent-22/round5_summarize.py` | **new** — deterministic JUnit/audit → gate-matrix summarizer |
| `docs/coordination/agent-evidence/agent-22/round5_redirect_probe.py` | **new** — independent redirect probe (sink list per case, masked text) |
| `docs/coordination/agent-evidence/agent-22/round5-gate-matrix.json` | **new** — machine-readable counts, node IDs, failure messages |
| `docs/coordination/agent-evidence/agent-22/agent22-round5-redirect-redaction-5c505a41.patch` | **new** — proposal patch (frozen tree), 3 files +56/−10 |
| `docs/coordination/agent-evidence/agent-22/agent22-round5-redirect-redaction-on-round4-5c505a41.patch` | **new** — same change reconciled on top of the Round 4 two-file patch |
| `docs/coordination/agent-evidence/agent-22/round5-*.{log,junit.xml,json}` | **new** — raw runs (§3, §8) and `round5-audit-5c505a41.json` |
| `docs/coordination/agent-evidence/agent-22/README.md`, `registry-submission.md` | Round 5 entries and exact permission-error text |
| `docs/coordination/agent-reports/agent-22-round5-http-semantics-and-redirect-redaction.md` | this report |

No production code, no shared gate, no other agent's file, no CI workflow and no ADR was touched. No
merge, deployment, release or branch movement was performed.
