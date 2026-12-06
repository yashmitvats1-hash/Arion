# Fresh-03 approval-boundary verdict matrix (aligned per-SHA; counts NEVER pooled)

Test module: `tests/independent/fresh-03/test_approval_boundary_adversarial.py` (git blob `b9f3aea75ede490159b919ab1023607a291032c7`)
Classification of ALL four columns: **baseline / interim / non-canonical** (LOCAL pytest, NOT GitHub Actions CI). Canonical candidate column: **NOT RUN (blocked — no canonical remote ref published)**.

| Exact pytest node ID (suffix) | `main` `77dad38ed05e` | PR #30 base content `97d94d2cc78e` | PR #62 tip `8ba63203e23c` | PR #54 F07b shim `3f4c711377d9` | Canonical candidate |
|---|---|---|---|---|---|
| `test_f03_p01_unchanged_three_role_approval_resumes_once_across_restart` | PASS | PASS | PASS | PASS | NOT RUN |
| `test_f03_p02_param_key_order_and_srp_order_do_not_invalidate` | PASS | PASS | PASS | PASS | NOT RUN |
| `test_f03_r01_non_primary_role_reorder_invalidates_approval` | FAIL | FAIL | FAIL | PASS | NOT RUN |
| `test_f03_r02_duplicate_value_roles_reordered_invalidates_approval` | FAIL | FAIL | FAIL | PASS | NOT RUN |
| `test_f03_r03_param_promoted_to_resource_role_invalidates_approval` | FAIL | FAIL | FAIL | PASS | NOT RUN |
| `test_f03_r04_resource_role_demoted_to_plain_param_invalidates_approval` | FAIL | FAIL | FAIL | PASS | NOT RUN |
| `test_f03_r05_non_primary_resource_kind_change_invalidates_approval` | FAIL | FAIL | FAIL | PASS | NOT RUN |
| `test_f03_r06_source_dest_value_exchange_requires_fresh_approval` | PASS | PASS | PASS | PASS | NOT RUN |
| `test_f03_r07_third_role_retarget_requires_fresh_approval_and_keeps_audit` | FAIL | FAIL | FAIL | PASS | NOT RUN |
| `test_f03_c01_multi_role_content_swap_requires_fresh_approval_without_leaking` | FAIL | PASS | PASS | PASS | NOT RUN |
| `test_f03_c02_non_primary_as_declared_spelling_change_invalidates_approval` | FAIL | PASS | PASS | PASS | NOT RUN |
| `test_f03_c03_non_primary_redacted_url_mutation_invalidates_without_leaking` | FAIL | PASS | PASS | PASS | NOT RUN |
| `test_f03_v01_default_verification_weakening_invalidates_approval` | FAIL | FAIL | FAIL | FAIL | NOT RUN |
| `test_f03_v02_retry_safety_and_idempotence_withdrawal_invalidates_approval` | FAIL | FAIL | FAIL | FAIL | NOT RUN |
| `test_f03_v03_srp_declaration_set_expansion_invalidates_approval` | PASS | PASS | PASS | PASS | NOT RUN |
| `test_f03_v05_trusted_verification_withdrawal_invalidates_approval` | FAIL | FAIL | FAIL | FAIL | NOT RUN |
| `test_f03_v04_actor_delegation_change_does_not_inherit_approval` | FAIL | FAIL | FAIL | FAIL | NOT RUN |
| `test_f03_s01_every_declared_role_present_in_summary_in_declared_order` | FAIL | FAIL | FAIL | PASS | NOT RUN |
| `test_f03_s02_summary_over_300_chars_never_silently_drops_or_splits_a_role` | FAIL | FAIL | FAIL | FAIL | NOT RUN |
| `test_f03_s03_delimiter_spoofing_cannot_hide_real_dest_or_scope_risk` | FAIL | FAIL | FAIL | FAIL | NOT RUN |
| `test_f03_s04_non_primary_url_redaction_and_userinfo_denial_hygiene` | FAIL | FAIL | FAIL | FAIL | NOT RUN |
| `test_f03_s05_primary_url_userinfo_denial_scrubbed_control` | PASS | PASS | PASS | PASS | NOT RUN |
| `test_f03_s06_non_primary_url_userinfo_denial_scrubbed` | FAIL | FAIL | FAIL | FAIL | NOT RUN |
| `test_f03_o01_step_optionality_is_not_an_authorization_fingerprint_input` | PASS | PASS | PASS | PASS | NOT RUN |
| `test_f03_o02_persisted_optional_multi_role_retarget_requires_fresh_approval` | FAIL | FAIL | PASS | PASS | NOT RUN |
| `test_f03_l01_single_role_pre_f07b_presented_accepted` | PASS | PASS | PASS | PASS | NOT RUN |
| `test_f03_l02_single_role_pre_adr037_exact_resource_accepted` | PASS | PASS | PASS | PASS | NOT RUN |
| `test_f03_l03_pre_f07_without_params_digest_rejected_even_single_role` | FAIL | PASS | PASS | PASS | NOT RUN |
| `test_f03_l04_multi_role_primary_only_rejected` | FAIL | FAIL | FAIL | PASS | NOT RUN |
| `test_f03_l05_multi_role_stripped_resources_key_rejected` | FAIL | FAIL | FAIL | PASS | NOT RUN |
| `test_f03_l06_unresolved_second_role_never_matches_single_role_legacy` | FAIL | FAIL | FAIL | PASS | NOT RUN |
| `test_f03_l07_resourceless_legacy_check_fails_closed_on_any_difference` | PASS | PASS | PASS | PASS | NOT RUN |
| `test_f03_l08_durable_single_role_primary_only_approval_resumes_without_reprompt` | PASS | PASS | PASS | PASS | NOT RUN |
| `test_f03_l09_durable_multi_role_primary_only_approval_never_executes` | FAIL | FAIL | FAIL | PASS | NOT RUN |

## Per-SHA run metadata (never aggregate across rows)

| Label | Source SHA | `arion/` tree OID | Exit | Collected | Passed | Failed | Errors | Skipped | XFailed | Pytest wall (s) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `main-baseline` | `77dad38ed05e4992a471f86c205a626e96ab81a0` | `86d8375181a48b37d31b2167cd1058ca0ef905b8` | 1 | 34 | 10 | 24 | 0 | 0 | 0 | 4.309 |
| `pr30-base-content` | `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b` | `906776843295cac07afa3b498dbe8af851086911` | 1 | 34 | 14 | 20 | 0 | 0 | 0 | 4.335 |
| `pr62-agent6-tip` | `8ba63203e23cff5d7526536d614249ae5067d75b` | `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709` | 1 | 34 | 15 | 19 | 0 | 0 | 0 | 4.46 |
| `pr54-f07b-shim` | `3f4c711377d9baafd85168ccdae8bb055b924346` | `b1569cc455de97669263b0e8214557b9542910c8` | 1 | 34 | 26 | 8 | 0 | 0 | 0 | 4.207 |
