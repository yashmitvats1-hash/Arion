# Agent 6 — Round 6 (Issue #79 P0): no URL query, fragment or userinfo in HTTP error text

| field | value |
|---|---|
| Agent | 6 — sole production-code writer (Arena Agent Mode) |
| Date | 2026-12-07 |
| Work order | Issue #79, "P0 — Remove secret material from HTTP error pathways" |
| Branch | `arena/59278080-arion` (the only branch this session may push to) |
| Tested source SHA | `547bdaccbf8d4c6a764a92ee7208f4165a99ce92` — tree `06d7b929492d15bcb6391efcef5a45534271127b` |
| Parent of the tested SHA | `81c013cc6d18ae88edec17097fba107dc55cf2d2` (Round 5 report/evidence; tree `7dc780ff344c1b40318f86c61d918f8e6d6ea818`) |
| Report commit | the commit that adds this report and the `round6_*` evidence files (docs only). Its SHA is recorded in the PR #62 conversation. |
| Release posture | **HOLD / NOT READY — unchanged.** The frozen ref `candidate/reliability-2026-12-05` @ `5c505a413de867d485a53ad8d66da5bd097cb9c2` was not touched. No merge, force-push, deployment, release or autonomy change. |
| Lane verdict | **HTTP leak family: PASS on `547bdac`.** Issue #79's combined exit gate ("all 41 Fresh-03 cases"): **NOT MET — 24/41**, the 17 remaining failures are the multi-role approval-binding family (section 7), not HTTP. |
| Local vs GitHub Actions | **All results are local `pytest` runs.** No GitHub Actions run was made or claimed; the frozen pin still has 0 statuses / 0 check-runs. |

---

## 0. Branch status — read this before using the numbers

Issue #79 §0 requires Agent 1 to verify and publish a remediation descendant of the frozen
baseline (branch, parent SHA, merge base, tree, allowed paths) before production work.
**That record does not exist yet.** I re-read PR #63 on 2026-12-07: the latest comments are
my own hold notice (08:06:56Z), Agent 25's blocker (08:13:06Z) and Fresh-01's / Fresh-09's
facts (08:17:29Z / 08:18:25Z). None is an Agent 1 designation.

What I did instead, within the rule "if a session cannot create or use a valid descendant
branch, stop production edits and publish a patch/proposal instead of disguising a
non-descendant branch as canonical":

* My session branch **is** a valid descendant, so no production edit had to be hidden:

  | check | command | result |
  |---|---|---|
  | parent chain | `git log --format='%H %P' -n 3` | `547bdac` ← `81c013c` ← `958511d` ← `5c505a4` |
  | merge base with the frozen pin | `git merge-base HEAD origin/candidate/reliability-2026-12-05` | `5c505a413de867d485a53ad8d66da5bd097cb9c2` |
  | ancestry | `git merge-base --is-ancestor origin/candidate/reliability-2026-12-05 HEAD` | exit 0 (the pin is an ancestor) |
  | commits since the pin | `git rev-list --count origin/candidate/reliability-2026-12-05..HEAD` | 3 |
  | clone | `git rev-parse --is-shallow-repository` | `true` (shallow; 66 commits reachable) |
  | `arion/` diff vs the pin | `git diff --stat origin/candidate/reliability-2026-12-05 HEAD -- arion` | 4 files, +180 / −15 (`registry.py` +25, `engine.py` +41/−11, `http.py` +34/−2, `resource_identifiers.py` +80/−2 — the two Round 5 commits included) |

* **`547bdac` is a working increment, not a canonical remediation branch.** It is offered for
  Agent 1's review and designation; I am not calling it canonical.
* I did **not** build on the prototype `3fd5c037fd56fff493bf2ee8dfff0e26e98fadcf`: its parent
  `ba3308e` is only tree-equivalent to `5c505a4`, so it is not a descendant of the pin.
* **Correction to my earlier PR #63 comment** (2026-12-07T08:06:56Z): it described a session
  pinned to `arena/330d762f-arion` at `8e490ef` with 57 dirty paths. This session is on
  `arena/59278080-arion`, a true descendant of the pin, and is clean at `547bdac`.

---

## 1. Defect, as reproduced on the parent `81c013c`

A redirect refusal, a transport exception and a re-raised `CapabilityError` each carried the
exact request or redirect URL — arbitrary query names, query values and fragments — into the
capability's own error text and then into all eight non-execution sinks
(`jsonl_log`, `audit_events.detail`, `scheduler_work.error`, `scheduler_events.reason`,
`scheduler_events.detail`, `episodic_memories.failures`, `reflections.what_failed`,
`tasks.error_fields`).

| independent gate on `81c013c` | collected | passed | failed | exit |
|---|---|---|---|---|
| Fresh-03 `test_approval_boundary_adversarial.py` | 41 | 17 | 24 | 1 |
| Agent 18 `test_agent18_redirect_secret_persistence.py` | 11 | 5 | 6 | 1 |
| Agent 22 `test_round5_http_redirect_redaction.py` | 10 | 2 | 8 | 1 |
| **all three together** | **62** | **24** | **38** | **1** |

Evidence: `round6_http_gates_base_81c013c.log` (run in a detached worktree at `81c013c`, with
the peer gate files copied in untracked; `FRESH03_SOURCE_ROOT` / `ARION_EXPECTED_SOURCE_ROOT`
/ `ARION_EXPECT_SOURCE` pointed at that worktree so the import attestation held).

Why the existing controls did not stop it: `sanitize_error_text` is a keyword scanner
(`token`, `secret`, `key`, …), so `?receipt=…#…` passed through unchanged; and
`present_resource_reason` replaces only the exact primary resource, so a URL inside a
transport string or a secondary resource role survived.

---

## 2. What changed (exact files and ownership)

All four paths are Agent 6's. No shared file, `tests/conftest.py`, gate list, `.github/**` or
`pyproject.toml` was edited.

| path | change |
|---|---|
| `arion/resource_identifiers.py` (+80 / −2) | New `scrub_url_tokens(text)`: every `http(s)://…` token in free text is reduced to its ADR-037 display (scheme, host, port, path; `?[query omitted]`, `#[fragment omitted]`; userinfo dropped; a URL without a valid http(s) origin becomes `url:[invalid resource]`). It is idempotent, has no parameter-name knowledge, and cannot leave the tail of a query value behind when the value contains a quote or bracket. `present_resource_reason()` now applies it to the reason, so a denial or approval reason that embeds a URL other than the primary resource cannot persist it. `sanitize_error_text` is **not** touched. |
| `arion/capabilities/http.py` (+34 / −2) | `HttpGetCapability.execute()` is now a boundary: the former body moved to `_execute()`, and every exception that leaves `execute()` — `CapabilityError`, wrapped `OSError`, any other exception — is scrubbed and re-raised with **no `__cause__` and no `__context__`** (raised outside the `except` block), so neither a traceback nor a chain walk can recover the raw message. `_validate_url` keeps only the head of a malformed value that is not a URL token (`not-a-url?receipt=…` → `'not-a-url?[query omitted]#[fragment omitted]'`). |
| `arion/orchestration/engine.py` (+10 / −2) | The two capability-error boundaries in `_execute_attempts` scrub before `sanitize_error_text`: `exec_error = sanitize_error_text(scrub_url_tokens(exc), max_length=500)` and `scrub_url_tokens(f"capability raised unexpected error: {exc!r}")`. `exec_error` / `step.error` are the only sources for the retry event, the task error, the scheduler records, the audit events, the episode and the reflection, so all eight sinks are covered for **any** capability, not only `http.get`. |
| `tests/test_round6_http_error_url_scrub.py` (new, +515, 33 nodes) | Focused regression: scrub table (8 cases, each also asserted idempotent), 5 parameter-name cases (`receipt`, `sig`, `X-Amz-Credential`, `a`, `token`), quoted query value, non-URL text, 6 capability-boundary cases, 6 engine-sink cases (6 failure modes), 2 engine-boundary cases with a non-HTTP capability, the non-primary URL role denial, and three controls. |

Design notes:

* The control is URL-aware, not secret-aware. It never asks what a parameter is called, which
  is the property Fresh-03, Agent 18 and Agent 22 each demanded.
* Two boundaries, deliberately: the capability boundary protects everything *outside* the
  engine (operator tracebacks, supervisor logs), the engine boundary protects the durable
  sinks for any capability that fails to scrub itself.
* The scrub runs **before** `sanitize_error_text` and never inside it, so Agent 22's
  A22R5-08 contract (`sanitize_error_text` alone preserves query/fragment tokens) still holds.
* Execution identifiers are untouched: `step.params["url"]` and the transport call still use
  the exact URL; only presentation and diagnostics change.
* The refusal reason survives: origin, path and the reason text (`redirect escaped allowed
  origin`, `policy url boundary`, `too many redirects`, `malformed URL`, `http get failed`,
  `outside boundary for kind 'url' for role 'fetch'`) are still readable.

---

## 3. Results on `547bdac` (tested tree `06d7b929…`)

| run | collected | passed | failed | error | skipped | xfailed | exit |
|---|---|---|---|---|---|---|---|
| focused `tests/test_round6_http_error_url_scrub.py` | 33 | 33 | 0 | 0 | 0 | 0 | 0 |
| Fresh-03 `test_approval_boundary_adversarial.py` | 41 | 24 | 17 | 0 | 0 | 0 | 1 |
| Agent 18 `test_agent18_redirect_secret_persistence.py` | 11 | 11 | 0 | 0 | 0 | 0 | 0 |
| Agent 22 `test_round5_http_redirect_redaction.py` | 10 | 10 | 0 | 0 | 0 | 0 | 0 |
| shipped approval / F07 / F08 / presentation / boundary files (14 files) | 171 | 171 | 0 | 0 | 0 | 0 | 0 |
| full tracked suite (`tests`, excluding `tests/independent`) | 2847 | 2844 | 0 | 0 | 3 | 0 | 0 |

The three skips are the same three on both SHAs and are unrelated to this change:
`tests/smoke/test_live_provider.py:265` (no live provider), `tests/test_capabilities.py:53`
(symlinks), `tests/test_issue18_audit_regressions.py:87` (empty parameter set).

Same-session baseline, same machine, same interpreter, run in the detached worktree at the
parent:

| run on `81c013c` | collected | passed | failed | skipped | exit |
|---|---|---|---|---|---|
| full tracked suite | 2814 | 2811 | 0 | 3 | 0 |
| shipped 14-file approval group | 171 | 171 | 0 | 0 | 0 |

2844 − 2811 = 33, exactly the new focused nodes. The concurrency test
`tests/test_concurrency_model.py::test_crash_mid_flight_restart_resumes_without_duplicate`
did not fail in either full run (it has a known 5/1900 flake rate traced by Agent 2 to a
whole-snapshot last-writer-wins save at `engine.py:1521`; this is an observation, not a fix).

---

## 4. Exact node IDs

### 4.1 Independent gates that flipped from FAIL on `81c013c` to PASS on `547bdac`

Agent 18 (6 of 11; the other 5 were already passing):

```
test_a18_s07a_capability_containment_escape_error_is_scrubbed
test_a18_s07b_policy_boundary_rejection_error_is_scrubbed
test_a18_s08_redirect_limit_error_is_scrubbed
test_a18_s10_transport_capability_error_is_scrubbed
test_a18_s11_transport_exception_message_is_scrubbed
test_a18_s12_malformed_redirect_target_error_is_scrubbed
```

Agent 22 (8 of 10; A22R5-07 and A22R5-08 were already passing and still pass):

```
test_a22r5_01_containment_escape_error_text_has_no_raw_query_or_fragment
test_a22r5_02_policy_boundary_error_text_has_no_raw_query_or_fragment
test_a22r5_03_redirect_limit_error_text_has_no_raw_query_or_fragment
test_a22r5_04_engine_containment_escape_leaks_no_query_or_fragment
test_a22r5_05_engine_policy_boundary_leaks_no_query_or_fragment
test_a22r5_06_engine_redirect_limit_leaks_no_query_or_fragment
test_a22r5_09_malformed_url_error_text_has_no_raw_query_or_fragment
test_a22r5_10_transport_error_text_has_no_raw_query_or_fragment
```

Fresh-03 (7 of 41):

```
test_f03_s06_non_primary_url_userinfo_denial_scrubbed
test_f03_s07_http_redirect_refusal_scrubs_target_query_and_fragment[containment_escape-s07a-https://evil.example/collect?f03s07akey=F03_S07A_QSECRET#F03_S07A_FRAGMENT]
test_f03_s07_http_redirect_refusal_scrubs_target_query_and_fragment[policy_boundary_f08-s07b-https://cdn.example/asset?f03s07bkey=F03_S07B_QSECRET#F03_S07B_FRAGMENT]
test_f03_s08_http_redirect_loop_error_scrubs_initial_query_and_fragment
test_f03_s10_http_malformed_target_and_transport_errors_scrub_url_secrets[malformed_redirect_target]
test_f03_s10_http_malformed_target_and_transport_errors_scrub_url_secrets[transport_capability_error]
test_f03_s10_http_malformed_target_and_transport_errors_scrub_url_secrets[transport_wrapped_oserror]
```

### 4.2 Focused regression — all 33 nodes pass on `547bdac`

Full IDs are in `round6_focused_node_ids_547bdac.txt`; the `-rA` evidence log
`round6_focused_547bdac.log` lists every node with its outcome.

```
test_scrub_url_tokens_reduces_every_url_token[failed for https://allowed.example/fetch?r6receipt=R6_QUERY_VALUE#R6_FRAGMENT-failed for https://allowed.example/fetch?[query omitted]#[fragment omitted]]
test_scrub_url_tokens_reduces_every_url_token[raw1-expected1]
test_scrub_url_tokens_reduces_every_url_token[https://user:pw@host.example/p?r6receipt=R6_QUERY_VALUE#f-https://host.example/p?[query omitted]#[fragment omitted]]
test_scrub_url_tokens_reduces_every_url_token[see (https://allowed.example/fetch?r6receipt=R6_QUERY_VALUE#R6_FRAGMENT).-see (https://allowed.example/fetch?[query omitted]#[fragment omitted]).]
test_scrub_url_tokens_reduces_every_url_token[https://allowed.example/a?x=1,https://user:pw@other.example/b?y=2-https://allowed.example/a?[query omitted],https://other.example/b?[query omitted]]
test_scrub_url_tokens_reduces_every_url_token[HTTPS://Host.Example:8443/p?X-Amz-Credential=ABC#frag-https://host.example:8443/p?[query omitted]#[fragment omitted]]
test_scrub_url_tokens_reduces_every_url_token[malformed 'http://?r6receipt=R6_QUERY_VALUE#R6_FRAGMENT'-malformed 'url:[invalid resource]']
test_scrub_url_tokens_reduces_every_url_token[prefixhttps://allowed.example/fetch?r6receipt=R6_QUERY_VALUE#R6_FRAGMENT-prefixhttps://allowed.example/fetch?[query omitted]#[fragment omitted]]
test_scrub_does_not_depend_on_the_parameter_name[receipt]
test_scrub_does_not_depend_on_the_parameter_name[sig]
test_scrub_does_not_depend_on_the_parameter_name[X-Amz-Credential]
test_scrub_does_not_depend_on_the_parameter_name[a]
test_scrub_does_not_depend_on_the_parameter_name[token]
test_scrub_does_not_leave_the_tail_of_a_quoted_query_value_behind
test_scrub_keeps_non_url_text_and_bounds_nothing_else
test_capability_scrubs_containment_escape
test_capability_scrubs_policy_boundary_refusal
test_capability_scrubs_redirect_limit
test_capability_scrubs_malformed_url_that_is_not_a_url_token
test_capability_scrubs_reraised_transport_capability_error
test_capability_scrubs_wrapped_transport_exception_and_drops_the_cause
test_engine_sinks_have_no_url_query_or_fragment[containment_escape]
test_engine_sinks_have_no_url_query_or_fragment[policy_boundary]
test_engine_sinks_have_no_url_query_or_fragment[redirect_limit]
test_engine_sinks_have_no_url_query_or_fragment[malformed_target]
test_engine_sinks_have_no_url_query_or_fragment[transport_capability_error]
test_engine_sinks_have_no_url_query_or_fragment[transport_oserror]
test_http_200_control_is_unchanged
test_engine_boundary_scrubs_any_capability_error[<lambda>0]
test_engine_boundary_scrubs_any_capability_error[<lambda>1]
test_non_primary_url_role_denial_persists_no_userinfo
test_non_primary_url_role_control_runs_and_leaks_no_query
test_sanitize_error_text_contract_is_unchanged
```

---

## 5. Controls

**Negative control — the same focused file on the parent `81c013c`:** 33 collected,
**30 failed / 3 passed**, exit 1 (`round6_focused_negative_control_81c013c.log`). The module
collects on an unpatched tree because `scrub_url_tokens` is resolved with `getattr` at import
time. The three that pass are exactly the three controls:

```
test_http_200_control_is_unchanged
test_non_primary_url_role_control_runs_and_leaks_no_query
test_sanitize_error_text_contract_is_unchanged
```

So every leak assertion fails without the change, and no control fails with it.

**Positive controls carried by the peer gates (pass on both SHAs):** Agent 22
`test_a22r5_07_http_200_redacts_query_and_fragment_control` and
`test_a22r5_08_sanitize_error_text_alone_preserves_query_and_fragment_tokens`; Agent 18
`test_a18_s09_control_on_policy_success_keeps_url_out_of_diagnostics` and
`test_a18_s09_control_goal_completes`; Fresh-03 `test_f03_s05_primary_url_userinfo_denial_scrubbed_control`.

**Coverage the order asked for:** arbitrary query names (`receipt`, `sig`,
`X-Amz-Credential`, single letter, `token`), fragments, userinfo, nested/wrapped exceptions
(`OSError` → `CapabilityError`), re-raised `CapabilityError` from a transport, malformed URL
(both a URL token and a non-token value), redirect boundary (containment escape and policy
boundary), redirect loop, transport failure, a valid HTTP 200 control, and the six
engine-sink modes scanned across every table and column.

---

## 6. Environment and exact commands

| item | value |
|---|---|
| OS / kernel | Linux 6.1.158+ x86_64, glibc 2.36 |
| CPU | 2 cores |
| Python | 3.11.2 (`/tmp/arion_pytest_venv/bin/python`) |
| pytest | 9.2.0 |
| SQLite | 3.40.1 |
| working tree | `/home/user/Arion`, branch `arena/59278080-arion`, clean at `547bdac` |
| baseline worktree | `git worktree add --detach /tmp/arion_probe/wt_r6base 81c013c` (removed after the runs; never pushed to) |

```bash
# focused
python -m pytest -q -p no:cacheprovider -o addopts= -rA tests/test_round6_http_error_url_scrub.py

# independent gates (peer files copied into tests/independent/** untracked; excluded from
# the commit through .git/info/exclude)
export FRESH03_SOURCE_ROOT=/home/user/Arion ARION_EXPECTED_SOURCE_ROOT=/home/user/Arion ARION_EXPECT_SOURCE=/home/user/Arion
python -m pytest -q -p no:cacheprovider -o addopts= -rA tests/independent/fresh-03/test_approval_boundary_adversarial.py
python -m pytest -q -p no:cacheprovider -o addopts= -rA tests/independent/agent-18/test_agent18_redirect_secret_persistence.py
python -m pytest -q -p no:cacheprovider -o addopts= -rA tests/independent/agent-22/test_round5_http_redirect_redaction.py

# shipped 14-file approval group (171 nodes)
python -m pytest -q -p no:cacheprovider -o addopts= -rA \
  tests/test_f07_approval_payload_binding.py tests/test_fingerprint_hardening.py \
  tests/test_resource_presentation.py tests/test_approval.py tests/test_approval_queue.py \
  tests/test_approval_api.py tests/test_approval_expiry.py \
  tests/test_approval_compatibility_fencing.py tests/test_atomic_approval.py \
  tests/test_goal_approval.py tests/test_write_authorization.py \
  tests/test_authz_resource_set.py tests/test_boundary_every_resource.py \
  tests/test_f08_redirect_policy_boundary.py

# full tracked suite
python -m pytest -q -p no:cacheprovider -rfxXs --ignore=tests/independent tests
```

Peer gate sources (unmodified, copied read-only): Fresh-03
`origin/arena/4d945d75-arion:tests/independent/fresh-03/test_approval_boundary_adversarial.py`
(41 nodes), Agent 18 `origin/arena/c30ecd6a-arion:tests/independent/agent-18/test_agent18_redirect_secret_persistence.py`
(11), Agent 22 `origin/arena/c1c7c4b5-arion:tests/independent/agent-22/test_round5_http_redirect_redaction.py`
(10). The 14-file group is Fresh-03's definition of the "shipped 171 approval tests"
(Fresh-03 Round 5 report §7).

---

## 7. What is still failing, and why it is not this increment

Fresh-03 on `547bdac`: **24 passed / 17 failed**, exit 1. These 17 were failing on `81c013c`
for the same reasons and are the **multi-role approval-binding family** — the approval
fingerprint and presentation, not HTTP error text:

```
test_f03_r01_non_primary_role_reorder_invalidates_approval
test_f03_r02_duplicate_value_roles_reordered_invalidates_approval
test_f03_r03_param_promoted_to_resource_role_invalidates_approval
test_f03_r04_resource_role_demoted_to_plain_param_invalidates_approval
test_f03_r05_non_primary_resource_kind_change_invalidates_approval
test_f03_r07_third_role_retarget_requires_fresh_approval_and_keeps_audit
test_f03_v01_default_verification_weakening_invalidates_approval
test_f03_v04_actor_delegation_change_does_not_inherit_approval
test_f03_v05_trusted_verification_withdrawal_invalidates_approval
test_f03_s01_every_declared_role_present_in_summary_in_declared_order
test_f03_s02_summary_over_300_chars_never_silently_drops_or_splits_a_role
test_f03_s03_delimiter_spoofing_cannot_hide_real_dest_or_scope_risk
test_f03_s04_non_primary_url_redaction_and_userinfo_denial_hygiene
test_f03_l04_multi_role_primary_only_rejected
test_f03_l05_multi_role_stripped_resources_key_rejected
test_f03_l06_unresolved_second_role_never_matches_single_role_legacy
test_f03_l09_durable_multi_role_primary_only_approval_never_executes
```

Measured causes (read-only inspection of `engine.py` on `547bdac`):

* `_authz_fingerprint_base` binds capability, action, scope, risk, side effects, the
  **primary** resource kind and presentation, the retry declarations, `security_relevant_params`
  and a digest of **all** params. It does not bind the **ordered role declaration** (role
  names and kinds), so a non-primary reorder (R01), a duplicate-value reorder (R02), a
  promotion/demotion (R03/R04) or a kind change (R05) still matches a stored approval. A value
  retarget is caught by the params digest, but R07 then fails on the summary.
* The declared verification / trusted verification and the actor chain are not bound (V01,
  V04, V05).
* `_queue_request_from_auth` builds the summary from the primary presentation only
  (`"{capability}/{action} on {primary} (scope=…, risk=…)"[:300]`), so S01–S04 fail; S04
  additionally requires the non-primary URL role to appear in redacted form.
* `_fingerprint_matches` accepts the legacy primary-only shape for a multi-role spec
  (L04–L06, L09).

Closing these needs a design decision that Issue #79 does not yet contain (it touches
`arion/state/models.py`, one of the four semantic-conflict areas Agent 1 still lists as
open) and it is not part of the P1 (a)–(f) list assigned to Agent 6. I did not invent one.
The URL-hygiene half of S04/S06 is done: the denial path for a non-primary URL role no longer
persists userinfo (S06 passes; my own `test_non_primary_url_role_denial_persists_no_userinfo`
covers the same defect independently).

**Therefore the Issue #79 exit gate as written ("all 41 Fresh-03 cases … to pass") is NOT
MET on `547bdac`.** The HTTP leak family itself is closed on this SHA by all three
independent gates that test it.

---

## 8. Not done in this increment

* **P0 replay of completed effects: NOT STARTED (design blocked).** Agent 25's five triggers
  (later execution failure, verification failure, policy denial, approval denial, approval
  expiry) reproduce on the pin with external count 1 → 2. Agent 10's Round 6 return
  (PR #48, `69fd234`) shows the pin's contract answers "may this effect run again"
  (`replay_safe`), not "did it already happen", and lists R6-PRES-1..10 as unresolved. Per
  Issue #79, Agent 3 must rule and Agent 10 must challenge before Agent 6 ports anything. The
  pin has no receipt / effect-identity storage, so this is a model change, not a patch.
* **P1 (a)–(f): NOT STARTED** (order of work puts the P0s first).
* **Memory lane:** untouched; Agent 3's promotion contract is still pending.
* No change to `sanitize_error_text`, to the retry declaration contract, to defaults, to
  registration, or to any shared test.

---

## 9. Evidence files (this repository, `docs/coordination/agent-evidence/agent-06/`)

| file | content |
|---|---|
| `round6_http_gates_base_81c013c.log` | the three independent gates on the parent: 62 collected, 24 passed, 38 failed |
| `round6_focused_negative_control_81c013c.log` | focused file on the parent: 30 failed / 3 passed (`-rA`, every node listed) |
| `round6_focused_547bdac.log` | focused file on `547bdac`: 33 passed (`-rA`) |
| `round6_focused_node_ids_547bdac.txt` | exact 33 node IDs |
| `round6_gate_fresh03_547bdac.log` | Fresh-03 on `547bdac`: 24 passed / 17 failed (`-rA`) |
| `round6_gate_agent18_547bdac.log` | Agent 18 on `547bdac`: 11 passed (`-rA`) |
| `round6_gate_agent22_547bdac.log` | Agent 22 on `547bdac`: 10 passed (`-rA`) |
| `round6_shipped171_547bdac.log` | 14-file approval group on `547bdac`: 171 passed (`-rA`) |
| `round6_shipped171_baseline_81c013c.log` | same group on the parent: 171 passed (`-rA`) |
| `round6_full_tracked_547bdac.log` | full tracked suite on `547bdac`: 2844 passed / 3 skipped, exit 0 |
| `round6_full_tracked_baseline_81c013c.log` | full tracked suite on the parent: 2811 passed / 3 skipped, exit 0 |
