# Frozen-SHA gate-file inventory — 87 nodes (Issue #79)

**Frozen SHA:** `5c505a413de867d485a53ad8d66da5bd097cb9c2`  
**Manifest ref:** PR #38 `d635a517c8ec38233027859b257fa7b59c26a0f7`  
**Gate files present:** `tests/test_issue18_audit_regressions.py`, `tests/test_round21_outcome_truth.py`, `tests/test_round22_false_success_loop.py`, `tests/test_round3_coordination_gates.py`

**Gate files absent:** `tests/test_agent22_http_verification_authority.py`, `docs/coordination/agent-evidence/agent-19/test_agent19_autonomy_exclusion.py`, `tests/harness/test_subprocess_gate_integrity.py`, `tests/test_ci_reproducibility_contract.py`, `tests/harness/test_harness_integrity.py`

**Total nodes:** 87 · **named in manifest:** 40 · **unnamed:** 47

| # | source file | node ID | manifest gate | frozen outcome |
|---:|---|---|---|---|
| 1 | `tests/test_issue18_audit_regressions.py` | `tests/test_issue18_audit_regressions.py::test_audit_control_default_policy_still_denies_writes::` | **no** | passed |
| 2 | `tests/test_issue18_audit_regressions.py` | `tests/test_issue18_audit_regressions.py::test_hostile_boundary_negative_control[model_deep_nesting]::` | **no** | passed |
| 3 | `tests/test_issue18_audit_regressions.py` | `tests/test_issue18_audit_regressions.py::test_hostile_boundary_negative_control[model_extra_param]::` | **no** | passed |
| 4 | `tests/test_issue18_audit_regressions.py` | `tests/test_issue18_audit_regressions.py::test_hostile_boundary_negative_control[model_forbidden_authority_field]::` | **no** | passed |
| 5 | `tests/test_issue18_audit_regressions.py` | `tests/test_issue18_audit_regressions.py::test_hostile_boundary_negative_control[model_omitted_resource]::` | **no** | passed |
| 6 | `tests/test_issue18_audit_regressions.py` | `tests/test_issue18_audit_regressions.py::test_hostile_boundary_negative_control[model_oversized_param]::` | **no** | passed |
| 7 | `tests/test_issue18_audit_regressions.py` | `tests/test_issue18_audit_regressions.py::test_hostile_boundary_negative_control[tool_output_cyclic]::` | **no** | passed |
| 8 | `tests/test_issue18_audit_regressions.py` | `tests/test_issue18_audit_regressions.py::test_hostile_boundary_negative_control[tool_output_non_finite]::` | **no** | passed |
| 9 | `tests/test_issue18_audit_regressions.py` | `tests/test_issue18_audit_regressions.py::test_hostile_boundary_negative_control[tool_output_non_mapping]::` | **no** | passed |
| 10 | `tests/test_issue18_audit_regressions.py` | `tests/test_issue18_audit_regressions.py::test_hostile_boundary_negative_control[tool_output_non_string_key]::` | **no** | passed |
| 11 | `tests/test_issue18_audit_regressions.py` | `tests/test_issue18_audit_regressions.py::test_hostile_boundary_negative_control[tool_output_oversize]::` | **no** | passed |
| 12 | `tests/test_issue18_audit_regressions.py` | `tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant[NOTSET]::` | **no** | skipped |
| 13 | `tests/test_issue18_audit_regressions.py` | `tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F01-deterministic-rename]::` | yes | passed |
| 14 | `tests/test_issue18_audit_regressions.py` | `tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F02-model-rename]::` | yes | passed |
| 15 | `tests/test_issue18_audit_regressions.py` | `tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F03-memory-skip]::` | yes | passed |
| 16 | `tests/test_issue18_audit_regressions.py` | `tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F04-http-500]::` | yes | passed |
| 17 | `tests/test_issue18_audit_regressions.py` | `tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F05-git-dotgit-symlink]::` | yes | passed |
| 18 | `tests/test_issue18_audit_regressions.py` | `tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F06-write-temp-symlink]::` | yes | passed |
| 19 | `tests/test_issue18_audit_regressions.py` | `tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F07-approval-payload]::` | yes | passed |
| 20 | `tests/test_issue18_audit_regressions.py` | `tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F08-redirect-boundary]::` | yes | passed |
| 21 | `tests/test_issue18_audit_regressions.py` | `tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F09-provider-read-bound]::` | yes | passed |
| 22 | `tests/test_issue18_audit_regressions.py` | `tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F10-crash-append]::` | yes | passed |
| 23 | `tests/test_issue18_audit_regressions.py` | `tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F11-declaration-taxonomy]::` | yes | passed |
| 24 | `tests/test_issue18_audit_regressions.py` | `tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F12-finite-observation]::` | yes | passed |
| 25 | `tests/test_round21_outcome_truth.py` | `tests/test_round21_outcome_truth.py::test_c01_all_required_steps_skipped_memory_off::` | **no** | passed |
| 26 | `tests/test_round21_outcome_truth.py` | `tests/test_round21_outcome_truth.py::test_c01_all_required_steps_skipped_memory_on::` | yes | passed |
| 27 | `tests/test_round21_outcome_truth.py` | `tests/test_round21_outcome_truth.py::test_c01_all_required_steps_skipped_survives_restart::` | yes | passed |
| 28 | `tests/test_round21_outcome_truth.py` | `tests/test_round21_outcome_truth.py::test_c02_some_required_steps_skipped_blocks[False]::` | **no** | passed |
| 29 | `tests/test_round21_outcome_truth.py` | `tests/test_round21_outcome_truth.py::test_c02_some_required_steps_skipped_blocks[True]::` | yes | passed |
| 30 | `tests/test_round21_outcome_truth.py` | `tests/test_round21_outcome_truth.py::test_c03_optional_step_skipped_does_not_block_and_teaches_nothing::` | yes | passed |
| 31 | `tests/test_round21_outcome_truth.py` | `tests/test_round21_outcome_truth.py::test_c04_authorization_denied_is_not_success[False]::` | **no** | passed |
| 32 | `tests/test_round21_outcome_truth.py` | `tests/test_round21_outcome_truth.py::test_c04_authorization_denied_is_not_success[True]::` | **no** | passed |
| 33 | `tests/test_round21_outcome_truth.py` | `tests/test_round21_outcome_truth.py::test_c04_denied_memory_cannot_authorize_a_later_attempt::` | yes | passed |
| 34 | `tests/test_round21_outcome_truth.py` | `tests/test_round21_outcome_truth.py::test_c05_capability_failure_is_not_success[False]::` | **no** | passed |
| 35 | `tests/test_round21_outcome_truth.py` | `tests/test_round21_outcome_truth.py::test_c05_capability_failure_is_not_success[True]::` | **no** | passed |
| 36 | `tests/test_round21_outcome_truth.py` | `tests/test_round21_outcome_truth.py::test_c05_permission_belief_requires_an_authorization_decision::` | yes | passed |
| 37 | `tests/test_round21_outcome_truth.py` | `tests/test_round21_outcome_truth.py::test_c06_error_status_is_not_success[False]::` | **no** | passed |
| 38 | `tests/test_round21_outcome_truth.py` | `tests/test_round21_outcome_truth.py::test_c06_error_status_is_not_success[True]::` | **no** | passed |
| 39 | `tests/test_round21_outcome_truth.py` | `tests/test_round21_outcome_truth.py::test_c06_success_status_is_still_success::` | yes | passed |
| 40 | `tests/test_round21_outcome_truth.py` | `tests/test_round21_outcome_truth.py::test_c07_a_policy_that_checks_nothing_is_not_verified_success::` | yes | passed |
| 41 | `tests/test_round21_outcome_truth.py` | `tests/test_round21_outcome_truth.py::test_c07_engine_never_succeeds_without_a_verification_policy::` | yes | passed |
| 42 | `tests/test_round21_outcome_truth.py` | `tests/test_round21_outcome_truth.py::test_c07_structural_verification_is_not_verified_success_memory_off::` | yes | passed |
| 43 | `tests/test_round21_outcome_truth.py` | `tests/test_round21_outcome_truth.py::test_c07_structural_verification_is_not_verified_success_memory_on::` | yes | passed |
| 44 | `tests/test_round21_outcome_truth.py` | `tests/test_round21_outcome_truth.py::test_c08_interrupted_before_execution_is_not_success[False]::` | **no** | passed |
| 45 | `tests/test_round21_outcome_truth.py` | `tests/test_round21_outcome_truth.py::test_c08_interrupted_before_execution_is_not_success[True]::` | yes | passed |
| 46 | `tests/test_round21_outcome_truth.py` | `tests/test_round21_outcome_truth.py::test_c09_in_doubt_mutation_is_never_success[False]::` | **no** | passed |
| 47 | `tests/test_round21_outcome_truth.py` | `tests/test_round21_outcome_truth.py::test_c09_in_doubt_mutation_is_never_success[True]::` | yes | passed |
| 48 | `tests/test_round21_outcome_truth.py` | `tests/test_round21_outcome_truth.py::test_c10_conflicting_failed_attempts_never_become_success[False]::` | **no** | passed |
| 49 | `tests/test_round21_outcome_truth.py` | `tests/test_round21_outcome_truth.py::test_c10_conflicting_failed_attempts_never_become_success[True]::` | **no** | passed |
| 50 | `tests/test_round21_outcome_truth.py` | `tests/test_round21_outcome_truth.py::test_c10_last_attempt_decides_and_the_conflict_is_auditable::` | yes | passed |
| 51 | `tests/test_round21_outcome_truth.py` | `tests/test_round21_outcome_truth.py::test_c11_legacy_poisoned_episode_yields_no_positive_guidance::` | yes | passed |
| 52 | `tests/test_round21_outcome_truth.py` | `tests/test_round21_outcome_truth.py::test_c11_poisoned_belief_is_not_active_and_cannot_verify_a_strategy::` | yes | passed |
| 53 | `tests/test_round21_outcome_truth.py` | `tests/test_round21_outcome_truth.py::test_c12_later_genuine_success_is_recorded_as_positive_knowledge::` | **no** | passed |
| 54 | `tests/test_round21_outcome_truth.py` | `tests/test_round21_outcome_truth.py::test_c12_later_success_corrects_the_earlier_avoid::` | yes | passed |
| 55 | `tests/test_round21_outcome_truth.py` | `tests/test_round21_outcome_truth.py::test_c12_without_memory_the_corrected_world_completes::` | **no** | passed |
| 56 | `tests/test_round21_outcome_truth.py` | `tests/test_round21_outcome_truth.py::test_every_registered_gate_has_a_strict_xfail_test::` | **no** | passed |
| 57 | `tests/test_round22_false_success_loop.py` | `tests/test_round22_false_success_loop.py::test_c04_denial_then_replanning_never_completes[False]::` | **no** | passed |
| 58 | `tests/test_round22_false_success_loop.py` | `tests/test_round22_false_success_loop.py::test_c04_denial_then_replanning_never_completes[True]::` | **no** | passed |
| 59 | `tests/test_round22_false_success_loop.py` | `tests/test_round22_false_success_loop.py::test_c05_failure_then_replanning_skips_and_blocks[False]::` | **no** | passed |
| 60 | `tests/test_round22_false_success_loop.py` | `tests/test_round22_false_success_loop.py::test_c05_failure_then_replanning_skips_and_blocks[True]::` | **no** | passed |
| 61 | `tests/test_round22_false_success_loop.py` | `tests/test_round22_false_success_loop.py::test_c06_http_500_valid_body_proposer_policy_is_overridden[False]::` | **no** | passed |
| 62 | `tests/test_round22_false_success_loop.py` | `tests/test_round22_false_success_loop.py::test_c06_http_500_valid_body_proposer_policy_is_overridden[True]::` | **no** | passed |
| 63 | `tests/test_round22_false_success_loop.py` | `tests/test_round22_false_success_loop.py::test_c07_plan_schema_refuses_an_unknown_policy::` | **no** | passed |
| 64 | `tests/test_round22_false_success_loop.py` | `tests/test_round22_false_success_loop.py::test_c07_unknown_verification_policy_fails_closed[False]::` | **no** | passed |
| 65 | `tests/test_round22_false_success_loop.py` | `tests/test_round22_false_success_loop.py::test_c07_unknown_verification_policy_fails_closed[True]::` | **no** | passed |
| 66 | `tests/test_round22_false_success_loop.py` | `tests/test_round22_false_success_loop.py::test_c08_concurrent_crash_in_flight_step_is_not_success[run_task]::` | yes | passed |
| 67 | `tests/test_round22_false_success_loop.py` | `tests/test_round22_false_success_loop.py::test_c08_concurrent_crash_in_flight_step_is_not_success[run_tasks]::` | yes | passed |
| 68 | `tests/test_round22_false_success_loop.py` | `tests/test_round22_false_success_loop.py::test_c08_concurrent_crash_leaves_a_required_step_non_terminal::` | **no** | passed |
| 69 | `tests/test_round22_false_success_loop.py` | `tests/test_round22_false_success_loop.py::test_c08_sequential_crash_before_a_required_step_resumes_and_executes::` | **no** | passed |
| 70 | `tests/test_round22_false_success_loop.py` | `tests/test_round22_false_success_loop.py::test_c09_in_doubt_second_restart_stays_fenced[False]::` | **no** | passed |
| 71 | `tests/test_round22_false_success_loop.py` | `tests/test_round22_false_success_loop.py::test_c09_in_doubt_second_restart_stays_fenced[True]::` | yes | passed |
| 72 | `tests/test_round22_false_success_loop.py` | `tests/test_round22_false_success_loop.py::test_c10_conflicting_terminal_outcomes_are_both_retained::` | **no** | passed |
| 73 | `tests/test_round22_false_success_loop.py` | `tests/test_round22_false_success_loop.py::test_c11_poisoned_prefer_cannot_complete_unexecuted_work::` | yes | passed |
| 74 | `tests/test_round22_false_success_loop.py` | `tests/test_round22_false_success_loop.py::test_c12_later_success_does_not_erase_the_historical_failure::` | **no** | passed |
| 75 | `tests/test_round22_false_success_loop.py` | `tests/test_round22_false_success_loop.py::test_c13_memory_disabled_records_no_knowledge::` | **no** | passed |
| 76 | `tests/test_round22_false_success_loop.py` | `tests/test_round22_false_success_loop.py::test_c14_restart_after_a_skip_stays_blocked::` | yes | passed |
| 77 | `tests/test_round22_false_success_loop.py` | `tests/test_round22_false_success_loop.py::test_c15_multi_cycle_failure_skip_never_completes[False]::` | **no** | passed |
| 78 | `tests/test_round22_false_success_loop.py` | `tests/test_round22_false_success_loop.py::test_c15_multi_cycle_failure_skip_never_completes[True]::` | **no** | passed |
| 79 | `tests/test_round22_false_success_loop.py` | `tests/test_round22_false_success_loop.py::test_every_registered_gate_has_a_strict_xfail_test::` | **no** | passed |
| 80 | `tests/test_round22_false_success_loop.py` | `tests/test_round22_false_success_loop.py::test_every_required_case_has_a_permanent_test::` | **no** | passed |
| 81 | `tests/test_round3_coordination_gates.py` | `tests/test_round3_coordination_gates.py::test_every_registered_gate_has_a_strict_xfail_test::` | **no** | passed |
| 82 | `tests/test_round3_coordination_gates.py` | `tests/test_round3_coordination_gates.py::test_g01_skipped_required_step_is_not_a_completed_task::` | yes | passed |
| 83 | `tests/test_round3_coordination_gates.py` | `tests/test_round3_coordination_gates.py::test_g02_not_run_step_yields_no_capability_claim::` | yes | passed |
| 84 | `tests/test_round3_coordination_gates.py` | `tests/test_round3_coordination_gates.py::test_g03_error_text_is_not_authorization_evidence::` | yes | passed |
| 85 | `tests/test_round3_coordination_gates.py` | `tests/test_round3_coordination_gates.py::test_g04_skipped_required_work_reaches_a_terminal_goal_state::` | yes | passed |
| 86 | `tests/test_round3_coordination_gates.py` | `tests/test_round3_coordination_gates.py::test_g05_episode_denial_provenance_requires_a_denial_event::` | yes | passed |
| 87 | `tests/test_round3_coordination_gates.py` | `tests/test_round3_coordination_gates.py::test_g06_interrupted_step_is_not_replayed_without_an_explicit_retry_declaration::` | yes | passed |
