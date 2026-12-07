# Fresh-03 approval-boundary verdict matrix (aligned per-SHA and per-module; counts NEVER pooled)

## Scope & module pins (read before comparing columns)

- **Columns 1–4 (HISTORICAL, non-canonical, Round 2):** 34-case module blob `b9f3aea75ede490159b919ab1023607a291032c7`. LOCAL pytest, NOT CI.
- **Column 5 (Round 3 canonical record):** `candidate/reliability-2026-12-05` @ `5c505a413de867d485a53ad8d66da5bd097cb9c2`, 38-case module blob `312cccb0ecf49046698537ee0a8cc7b1405dd07d`. LOCAL pytest, pre-CI.
- **Column 6 (Round 5 Phase-A gate, SAME frozen `5c505a41`):** 41-case module blob `ed333d7f46a1d1355c27a7d549588a7f22b658d6`. LOCAL pytest, pre-CI. Adds `s10[malformed_redirect_target]`, `s10[transport_wrapped_oserror]`, `s10[transport_capability_error]` — adopted from Agent 18 A18-R5-01 (`s10/s11/s12`) and Agent 22 `A22R5-09/10` so a fix limited to the three redirect raise sites cannot clear Fresh-03's gate.
- **Strict-superset chain:** 34 → 38 → 41. AST comparison proves **0 test functions changed** across all three modules; `_run_http_scenario` gained only a default `transport_override=None` parameter in Round 5. All 38 prior node verdicts are identical between Column 5 and Column 6 (`diffs = {}`).
- `—` = **not present in that column's module** (never counted as PASS, FAIL or skip).
- **Columns 7–9 (Round 6 / Issue #79 pre-freeze checks, 2026-12-07):** 43-case module blob `c29175833cd006d317cd1d51603395b592f60e55`. Strict superset 41 → 43: all 41 prior test functions unchanged (`diffs = {}`); adds `s11[nested_wrapped_userinfo_multi_url]` and `s11[uppercase_ipv6_query_fragment]` covering nested `URLError`→`OSError`→`CapabilityError` chains, userinfo, multi-URL text, uppercase scheme, bracketed IPv6 + port, arbitrary keys (`receipt`, `X-Amz-Credential`, `sig`, `token`), fragments, AND diagnostic preservation (refusal reason + safe scheme/host[:port]/path must survive). LOCAL pytest, NOT CI.
  - Col 7: PR #62 head `81c013cc6d18ae88edec17097fba107dc55cf2d2` — **true descendant** of `5c505a41` (`merge-base = 5c505a41`), `arion/` `c8a503ce…`, carries `958511d` retry-declaration binding only.
  - Col 8: Agent 6 P0 `eebcb07bcc24b9a4c4b9e2d4c7f2f6c9dc1ad31c` — **DIVERGED** from `5c505a41` (`merge-base = 8e490eff`, sits on `3fd5c037`→`ba3308ec`), `arion/` `6e6cfc3d…`, carries effect receipts + `scrub_urls` inside `sanitize_error_text` and `http.py`; lacks `958511d`.
  - Col 9: **EPHEMERAL `/tmp` proposal evaluation** = `81c013cc` + Agent 22 `agent22-round5-redirect-redaction-5c505a41.patch` (blob `592d351042805fab4ed548113b03820cd458e67f`). Never committed or pushed; NOT a candidate SHA.
- Runner (all columns): `run_isolated_validation.py` blob `f3ad47db8a2f7389912f0704ea6daf9539c0bf05`.

## Aligned per-node verdicts

| Node ID suffix (after `::`) | `main` `77dad38` (hist 34) | PR #30 `97d94d2` (hist 34) | PR #62 `8ba6320` (hist 34) | PR #54 `3f4c711` (hist 34) | `5c505a41` R3 (38) | `5c505a41` R5-A (41) | `81c013cc` R6 desc (43) | `eebcb07` R6 diverged (43) | `81c013cc`+A22 patch † (43) |
|---|---|---|---|---|---|---|---|---|---|
| `test_f03_p01_unchanged_three_role_approval_resumes_once_across_restart` | PASS | PASS | PASS | PASS | PASS | **PASS** | **PASS** | **PASS** | **PASS** |
| `test_f03_p02_param_key_order_and_srp_order_do_not_invalidate` | PASS | PASS | PASS | PASS | PASS | **PASS** | **PASS** | **PASS** | **PASS** |
| `test_f03_r01_non_primary_role_reorder_invalidates_approval` | FAIL | FAIL | FAIL | PASS | FAIL | **FAIL** | **FAIL** | **FAIL** | **FAIL** |
| `test_f03_r02_duplicate_value_roles_reordered_invalidates_approval` | FAIL | FAIL | FAIL | PASS | FAIL | **FAIL** | **FAIL** | **FAIL** | **FAIL** |
| `test_f03_r03_param_promoted_to_resource_role_invalidates_approval` | FAIL | FAIL | FAIL | PASS | FAIL | **FAIL** | **FAIL** | **FAIL** | **FAIL** |
| `test_f03_r04_resource_role_demoted_to_plain_param_invalidates_approval` | FAIL | FAIL | FAIL | PASS | FAIL | **FAIL** | **FAIL** | **FAIL** | **FAIL** |
| `test_f03_r05_non_primary_resource_kind_change_invalidates_approval` | FAIL | FAIL | FAIL | PASS | FAIL | **FAIL** | **FAIL** | **FAIL** | **FAIL** |
| `test_f03_r06_source_dest_value_exchange_requires_fresh_approval` | PASS | PASS | PASS | PASS | PASS | **PASS** | **PASS** | **PASS** | **PASS** |
| `test_f03_r07_third_role_retarget_requires_fresh_approval_and_keeps_audit` | FAIL | FAIL | FAIL | PASS | FAIL | **FAIL** | **FAIL** | **FAIL** | **FAIL** |
| `test_f03_c01_multi_role_content_swap_requires_fresh_approval_without_leaking` | FAIL | PASS | PASS | PASS | PASS | **PASS** | **PASS** | **PASS** | **PASS** |
| `test_f03_c02_non_primary_as_declared_spelling_change_invalidates_approval` | FAIL | PASS | PASS | PASS | PASS | **PASS** | **PASS** | **PASS** | **PASS** |
| `test_f03_c03_non_primary_redacted_url_mutation_invalidates_without_leaking` | FAIL | PASS | PASS | PASS | PASS | **PASS** | **PASS** | **PASS** | **PASS** |
| `test_f03_v01_default_verification_weakening_invalidates_approval` | FAIL | FAIL | FAIL | FAIL | FAIL | **FAIL** | **FAIL** | **FAIL** | **FAIL** |
| `test_f03_v02_retry_safety_and_idempotence_withdrawal_invalidates_approval` | FAIL | FAIL | FAIL | FAIL | FAIL | **FAIL** | **PASS** | **FAIL** | **PASS** |
| `test_f03_v03_srp_declaration_set_expansion_invalidates_approval` | PASS | PASS | PASS | PASS | PASS | **PASS** | **PASS** | **PASS** | **PASS** |
| `test_f03_v05_trusted_verification_withdrawal_invalidates_approval` | FAIL | FAIL | FAIL | FAIL | FAIL | **FAIL** | **FAIL** | **FAIL** | **FAIL** |
| `test_f03_v04_actor_delegation_change_does_not_inherit_approval` | FAIL | FAIL | FAIL | FAIL | FAIL | **FAIL** | **FAIL** | **FAIL** | **FAIL** |
| `test_f03_s01_every_declared_role_present_in_summary_in_declared_order` | FAIL | FAIL | FAIL | PASS | FAIL | **FAIL** | **FAIL** | **FAIL** | **FAIL** |
| `test_f03_s02_summary_over_300_chars_never_silently_drops_or_splits_a_role` | FAIL | FAIL | FAIL | FAIL | FAIL | **FAIL** | **FAIL** | **FAIL** | **FAIL** |
| `test_f03_s03_delimiter_spoofing_cannot_hide_real_dest_or_scope_risk` | FAIL | FAIL | FAIL | FAIL | FAIL | **FAIL** | **FAIL** | **FAIL** | **FAIL** |
| `test_f03_s04_non_primary_url_redaction_and_userinfo_denial_hygiene` | FAIL | FAIL | FAIL | FAIL | FAIL | **FAIL** | **FAIL** | **FAIL** | **FAIL** |
| `test_f03_s05_primary_url_userinfo_denial_scrubbed_control` | PASS | PASS | PASS | PASS | PASS | **PASS** | **PASS** | **PASS** | **PASS** |
| `test_f03_s06_non_primary_url_userinfo_denial_scrubbed` | FAIL | FAIL | FAIL | FAIL | FAIL | **FAIL** | **FAIL** | **FAIL** | **FAIL** |
| `test_f03_s07_http_redirect_refusal_scrubs_target_query_and_fragment[containment_escape-…]` | — | — | — | — | FAIL | **FAIL** | **FAIL** | **PASS** | **PASS** |
| `test_f03_s07_http_redirect_refusal_scrubs_target_query_and_fragment[policy_boundary_f08-…]` | — | — | — | — | FAIL | **FAIL** | **FAIL** | **PASS** | **PASS** |
| `test_f03_s08_http_redirect_loop_error_scrubs_initial_query_and_fragment` | — | — | — | — | FAIL | **FAIL** | **FAIL** | **PASS** | **PASS** |
| `test_f03_s09_http_200_with_query_secret_scrubbed_control` | — | — | — | — | PASS | **PASS** | **PASS** | **PASS** | **PASS** |
| `test_f03_s10_http_malformed_target_and_transport_errors_scrub_url_secrets[malformed_redirect_target]` | — | — | — | — | — | **FAIL** | **FAIL** | **PASS** | **PASS** |
| `test_f03_s10_http_malformed_target_and_transport_errors_scrub_url_secrets[transport_wrapped_oserror]` | — | — | — | — | — | **FAIL** | **FAIL** | **PASS** | **PASS** |
| `test_f03_s10_http_malformed_target_and_transport_errors_scrub_url_secrets[transport_capability_error]` | — | — | — | — | — | **FAIL** | **FAIL** | **PASS** | **PASS** |
| `test_f03_s11_nested_wrapped_exception_userinfo_scrubbed_and_context_kept[nested_wrapped_userinfo_multi_url]` | — | — | — | — | — | — | **FAIL** | **PASS** | **PASS** |
| `test_f03_s11_nested_wrapped_exception_userinfo_scrubbed_and_context_kept[uppercase_ipv6_query_fragment]` | — | — | — | — | — | — | **FAIL** | **PASS** | **PASS** |
| `test_f03_o01_step_optionality_is_not_an_authorization_fingerprint_input` | PASS | PASS | PASS | PASS | PASS | **PASS** | **PASS** | **PASS** | **PASS** |
| `test_f03_o02_persisted_optional_multi_role_retarget_requires_fresh_approval` | FAIL | FAIL | PASS | PASS | PASS | **PASS** | **PASS** | **PASS** | **PASS** |
| `test_f03_l01_single_role_pre_f07b_presented_accepted` | PASS | PASS | PASS | PASS | PASS | **PASS** | **PASS** | **PASS** | **PASS** |
| `test_f03_l02_single_role_pre_adr037_exact_resource_accepted` | PASS | PASS | PASS | PASS | PASS | **PASS** | **PASS** | **PASS** | **PASS** |
| `test_f03_l03_pre_f07_without_params_digest_rejected_even_single_role` | FAIL | PASS | PASS | PASS | PASS | **PASS** | **PASS** | **PASS** | **PASS** |
| `test_f03_l04_multi_role_primary_only_rejected` | FAIL | FAIL | FAIL | PASS | FAIL | **FAIL** | **FAIL** | **FAIL** | **FAIL** |
| `test_f03_l05_multi_role_stripped_resources_key_rejected` | FAIL | FAIL | FAIL | PASS | FAIL | **FAIL** | **FAIL** | **FAIL** | **FAIL** |
| `test_f03_l06_unresolved_second_role_never_matches_single_role_legacy` | FAIL | FAIL | FAIL | PASS | FAIL | **FAIL** | **FAIL** | **FAIL** | **FAIL** |
| `test_f03_l07_resourceless_legacy_check_fails_closed_on_any_difference` | PASS | PASS | PASS | PASS | PASS | **PASS** | **PASS** | **PASS** | **PASS** |
| `test_f03_l08_durable_single_role_primary_only_approval_resumes_without_reprompt` | PASS | PASS | PASS | PASS | PASS | **PASS** | **PASS** | **PASS** | **PASS** |
| `test_f03_l09_durable_multi_role_primary_only_approval_never_executes` | FAIL | FAIL | FAIL | PASS | FAIL | **FAIL** | **FAIL** | **FAIL** | **FAIL** |

† Col 9 is an **ephemeral `/tmp` export evaluation**, not a Git commit SHA; see §C below.

## A. Historical per-SHA metadata (Round 2, 34-case blob `b9f3aea7…`; NOT canonical)

| Label | Source SHA | `arion/` tree OID | Exit | Collected | Pass | Fail | Err | Skip | XFail | Runner s |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `main-baseline` | `77dad38ed05e4992a471f86c205a626e96ab81a0` | `86d8375181a48b37d31b2167cd1058ca0ef905b8` | 1 | 34 | 10 | 24 | 0 | 0 | 0 | 4.309 |
| `pr30-base-content` | `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b` | `906776843295cac07afa3b498dbe8af851086911` | 1 | 34 | 14 | 20 | 0 | 0 | 0 | 4.335 |
| `pr62-agent6-tip` | `8ba63203e23cff5d7526536d614249ae5067d75b` | `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709` | 1 | 34 | 15 | 19 | 0 | 0 | 0 | 4.46 |
| `pr54-f07b-shim` | `3f4c711377d9baafd85168ccdae8bb055b924346` | `b1569cc455de97669263b0e8214557b9542910c8` | 1 | 34 | 26 | 8 | 0 | 0 | 0 | 4.207 |

## B. Frozen canonical `5c505a41` runs (LOCAL pytest, pre-CI — separate rows, never pooled)

| Run | Module blob / scope | Exit | Collected | Pass | Fail | Err | Skip | XFail | Wall (s) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| R3 canonical record (`312cccb0…`) | 38 cases | 1 | 38 | 16 | 22 | 0 | 0 | 0 | 5.602 (pytest 5.19) |
| R3 shipped control (unmodified) | 14 shipped files, **0 overlay** | 0 | 171 | 171 | 0 | 0 | 0 | 0 | 14.11 |
| R5-A clean-venv reproduction (`312cccb0…`) | 38 cases, brand-new uninstalled venv | 1 | 38 | 16 | 22 | 0 | 0 | 0 | 5.427 |
| **R5-A Phase-A gate (`ed333d7f…`)** | **41 cases** (38 unchanged + `s10`×3) | **1** | **41** | **16** | **25** | **0** | **0** | **0** | **5.487 (pytest 5.09)** |

### Unfrozen Phase-B implementer feedback — EXCLUDED from candidate counts above

On Agent 6's **unfrozen** increment commit `3fd5c037fd56fff493bf2ee8dfff0e26e98fadcf` (`arena/37d122c8-arion`, NOT designated as a candidate by Agent 1), Fresh-03 ran **only** the 7 HTTP-hygiene cases (`s07`–`s10`) on an isolated export (`arion/` tree `3e0fd098840a4499d0517332589d7a70deddde88`): **5 passed / 2 failed / 34 deselected, exit 1, 0.91s**. `s07a`, `s07b`, `s08`, `s09`, `s10[malformed_redirect_target]` PASS; **`s10[transport_wrapped_oserror]` and `s10[transport_capability_error]` still FAIL** (all 8 sinks) because `engine.py:5893` still lacks a URL-aware scrub. Evidence: `phase-b-feedback-3fd5c037-http-hygiene.{log,junit.xml}`. This is Phase-B feedback only — **not** a candidate revalidation.

**Frozen `5c505a41` R5-A PASS node IDs (16):** `p01, p02, r06, c01, c02, c03, v03, s05, s09, o01, o02, l01, l02, l03, l07, l08`.

**Frozen `5c505a41` R5-A FAIL node IDs (25):** `r01, r02, r03, r04, r05, r07, v01, v02, v05, v04, s01, s02, s03, s04, s06, s07[containment_escape], s07[policy_boundary_f08], s08, s10[malformed_redirect_target], s10[transport_wrapped_oserror], s10[transport_capability_error], l04, l05, l06, l09`.

> Release verdict: **HOLD / NOT READY** (Agent 19 independently recommends **REJECT** on the frozen SHA under F19-15/16/17).

---

## C. Issue #79 / Round 6 (2026-12-07) — pre-freeze working-SHA & cross-suite HTTP checks (LOCAL pytest, NOT CI)

All four Fresh-03 columns below use the **43-case** module blob `c29175833cd006d317cd1d51603395b592f60e55` (41 prior test functions unchanged; `diffs = {}` vs the 41-case runs on both `5c505a41` and `81c013cc`). Peer modules are copied **byte-for-byte unmodified** from their branch heads into isolated `git archive` exports:
- Agent 18: `tests/independent/agent-18/test_agent18_redirect_secret_persistence.py` blob `b8bac96ceb42c7c94be61091fd5b8aad554552ac` (`origin/arena/c30ecd6a-arion` @ `6dff21a7fc4f9c666d8532fb828ac74af1912e1e`) — 15 nodes.
- Agent 22 R5: `tests/independent/agent-22/test_round5_http_redirect_redaction.py` blob `513cb0f916ec3c19cd8cd3405bf197b5b2143aed` (`origin/arena/c1c7c4b5-arion` @ `eef05c3a281cf314a7d62a493a19c3a78fd12585`) — 10 nodes.
- Agent 22 R6: `tests/independent/agent-22/test_round6_http_secret_matrix.py` blob `45d763a2dff3ffe1b0e22345b994a415e01ea4e0` (same branch head) — 12 nodes.
- "Combined HTTP gates" = Fresh-03's 9 HTTP nodes (`s07`×2, `s08`, `s09`, `s10`×3, `s11`×2) + Agent 18 (15) + Agent 22 R5 (10) + Agent 22 R6 (12) = **46 nodes**.

| Measured tree (never pooled) | Relation to frozen `5c505a41` | `arion/` tree | Fresh-03 43 (P/F) | A18 15 (P/F) | A22-R5 10 (P/F) | A22-R6 12 (P/F) | Combined 46 HTTP gates (P/F) | Shipped approval + consumers (P/F) | GitHub Actions check-runs |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| `5c505a413de867d485a53ad8d66da5bd097cb9c2` | FROZEN baseline | `ad5e617d…` | 16 / 27 | 6 / 9 | 2 / 8 | 5 / 7 | **14 / 32** (F03-HTTP 1/8) | 171 / 0 (R3); not re-run R6 | 0 |
| `81c013cc6d18ae88edec17097fba107dc55cf2d2` | **true descendant** (`mb=5c505a41`) | `c8a503ce…` | 17 / 26 | 6 / 9 | 2 / 8 | 5 / 7 | **14 / 32** (F03-HTTP 1/8) | **188 / 0** (171 + 17 retry gates) | 0 |
| `eebcb07bcc24b9a4c4b9e2d4c7f2f6c9dc1ad31c` | **DIVERGED** (`mb=8e490eff`) | `6e6cfc3d…` | 24 / 19 | 15 / 0 | 9 / 1 | 12 / 0 | **45 / 1** (`a22r5_08`) | **490 / 0** (171 + A6 R5/R6 + consumers) | 0 |
| `81c013cc` + A22 patch `592d3510…` † | **ephemeral `/tmp` export, no SHA** | n/a (uncommitted) | 25 / 18 | 15 / 0 | 10 / 0 | 12 / 0 | **46 / 0** | **495 / 0** (188 + all consumers) | n/a (no SHA) |

Every Fresh-03 and peer run above: **0 errors, 0 skips, 0 xfails**. Exit code `0` iff Fail = 0, else `1`.
- On `81c013cc` vs `5c505a41`: **only** `v02` flips `FAIL → PASS` (`958511d` binds `idempotent`/`retry_safe`/`reversible`). All 16 controls stay green.
- On `eebcb07` vs `81c013cc`: all **8 remaining Fresh-03 HTTP failures flip `FAIL → PASS`** (`s07a/b`, `s08`, `s10×3`, `s11×2`), but **`v02` flips `PASS → FAIL`** because `eebcb07` sits on the diverged `3fd5c037`/`ba3308ec` lineage without `958511d`.
- On `eebcb07`, the **only** failing HTTP gate out of 46 is Agent 22's `test_a22r5_08_sanitize_error_text_alone_preserves_query_and_fragment_tokens` — a Round-5 baseline characterization control asserting `sanitize_error_text` alone does NOT scrub arbitrary query keys. Moving `scrub_urls` inside `sanitize_error_text` invalidates that assumption. Composing `scrub_urls(sanitize_error_text(...))` at the engine error boundary (Agent 22's patch `592d3510…`) keeps `sanitize_error_text`'s lexical contract intact and passes **46/46**.
