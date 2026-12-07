| tier | tests | meaning | named in the 214-row manifest |
|---|---:|---|---:|
| A1 | 1 | passes although every child failed to import `arion` | 0 |
| A2 | 64 | passes although the child imported the `main` tree | 10 |
| B | 19 | fails under both hooks and a child reached the hook | 6 |
| U | 1 | no child imported `arion` in any hook run: the hook verdicts carry no information | 0 |
| X | 1 | the hook cannot apply by design | 0 |
| total | 86 | | 16 |

Tier A1 node IDs:

- `tests/test_cli_scheduler_watch.py::test_watch_follow_is_read_only` (P poison=PASS, P foreign=PASS, reached=2; R poison=RED, R foreign=PASS, reached=2)

Tier A2 node IDs:

- `tests/test_belief_invariant.py::test_cross_process_concurrent_persist` (P poison=RED, P foreign=PASS, reached=4; R poison=RED, R foreign=PASS, reached=4)
- `tests/test_canonical_outcome_contract.py::test_c08_memory_off_interrupted_before_execution_is_not_run_and_not_success` (P poison=RED, P foreign=PASS, reached=2; R poison=RED, R foreign=PASS, reached=2)
- `tests/test_canonical_outcome_contract.py::test_c08_task_interrupted_before_execution_is_not_run_and_not_success` (P poison=RED, P foreign=PASS, reached=2; R poison=RED, R foreign=PASS, reached=2)
- `tests/test_capacity_planning_cross_process.py::test_dwrr_credit_changes_during_observation` (P poison=RED, P foreign=PASS, reached=8; R poison=RED, R foreign=PASS, reached=8)
- `tests/test_capacity_planning_cross_process.py::test_planning_read_only_while_workers_claim` (P poison=RED, P foreign=PASS, reached=4; R poison=RED, R foreign=PASS, reached=4)
- `tests/test_capacity_planning_cross_process.py::test_planning_while_multiple_schedulers_active` (P poison=RED, P foreign=PASS, reached=16; R poison=RED, R foreign=PASS, reached=16)
- `tests/test_ceiling_cross_process.py::test_global_cap_and_floors_stay_authoritative` (P poison=RED, P foreign=PASS, reached=16; R poison=RED, R foreign=PASS, reached=16)
- `tests/test_ceiling_cross_process.py::test_race_for_final_ceiling_slot_exactly_one_owner` (P poison=RED, P foreign=PASS, reached=4; R poison=RED, R foreign=PASS, reached=4)
- `tests/test_ceiling_cross_process.py::test_restart_preserves_ceiling_and_disable_permits_immediately` (P poison=RED, P foreign=PASS, reached=5; R poison=RED, R foreign=PASS, reached=5)
- `tests/test_ceiling_cross_process.py::test_stale_reclaim_frees_ceiling_slot` (P poison=RED, P foreign=PASS, reached=5; R poison=RED, R foreign=PASS, reached=5)
- `tests/test_ceiling_cross_process.py::test_three_processes_cannot_exceed_ceiling` (P poison=RED, P foreign=PASS, reached=18; R poison=RED, R foreign=PASS, reached=18)
- `tests/test_ceiling_cross_process.py::test_two_processes_cannot_exceed_ceiling` (P poison=RED, P foreign=PASS, reached=12; R poison=RED, R foreign=PASS, reached=12)
- `tests/test_git_meta_robustness.py::test_fifo_git_metadata_never_blocks` (P poison=RED, P foreign=PASS, reached=6; R poison=RED, R foreign=PASS, reached=6)
- `tests/test_goal_transition_invariant.py::test_subprocess_pause_vs_blocked` (P poison=RED, P foreign=PASS, reached=4; R poison=RED, R foreign=PASS, reached=4)
- `tests/test_learning_restart.py::test_concurrent_learning_workers_do_not_double_apply` (P poison=RED, P foreign=PASS, reached=4; R poison=RED, R foreign=PASS, reached=4)
- `tests/test_learning_restart.py::test_crash_after_episode_persistence_is_recoverable` (P poison=RED, P foreign=PASS, reached=5; R poison=RED, R foreign=PASS, reached=5)
- `tests/test_learning_restart.py::test_crash_before_episode_persistence_is_recovered_by_catch_up` (P poison=RED, P foreign=PASS, reached=3; R poison=RED, R foreign=PASS, reached=3)
- `tests/test_learning_restart.py::test_episode_survives_process_restart` (P poison=RED, P foreign=PASS, reached=2; R poison=RED, R foreign=PASS, reached=2)
- `tests/test_learning_restart.py::test_learning_recovery_leaves_scheduler_authority_untouched` (P poison=RED, P foreign=PASS, reached=3; R poison=RED, R foreign=PASS, reached=3)
- `tests/test_lock_fairness_subprocess.py::test_restart_preserves_queue_position` (P poison=RED, P foreign=PASS, reached=5; R poison=RED, R foreign=PASS, reached=5)
- `tests/test_lock_fairness_subprocess.py::test_three_subprocesses_fifo_order` (P poison=RED, P foreign=PASS, reached=4; R poison=RED, R foreign=PASS, reached=4)
- `tests/test_lock_waiting_subprocess.py::test_two_subprocesses_contention_bounded_wait_then_success` (P poison=RED, P foreign=PASS, reached=3; R poison=RED, R foreign=PASS, reached=3)
- `tests/test_lock_waiting_subprocess.py::test_two_subprocesses_timeout_no_mutation_no_recovery` (P poison=RED, P foreign=PASS, reached=3; R poison=RED, R foreign=PASS, reached=3)
- `tests/test_multi_process_scheduler.py::test_claimed_row_never_run_twice` (P poison=RED, P foreign=PASS, reached=2; R poison=RED, R foreign=PASS, reached=2)
- `tests/test_multi_process_scheduler.py::test_subprocess_dies_holding_mutation_lock_recovery_no_duplicate` (P poison=RED, P foreign=PASS, reached=2; R poison=RED, R foreign=PASS, reached=2)
- `tests/test_multi_process_scheduler.py::test_subprocess_dies_running_stale_lease_reclaimed` (P poison=RED, P foreign=PASS, reached=3; R poison=RED, R foreign=PASS, reached=3)
- `tests/test_multi_process_scheduler.py::test_subprocess_stops_heartbeating_then_reclaimed` (P poison=RED, P foreign=PASS, reached=2; R poison=RED, R foreign=PASS, reached=2)
- `tests/test_multi_process_scheduler.py::test_two_processes_race_one_queued_item_exactly_one_owner` (P poison=RED, P foreign=PASS, reached=3; R poison=RED, R foreign=PASS, reached=3)
- `tests/test_plan_hardening.py::test_cross_process_rollback_single_version_single_event` (P poison=RED, P foreign=PASS, reached=4; R poison=RED, R foreign=PASS, reached=4)
- `tests/test_plan_hardening.py::test_rollback_lost_race_replay_returns_existing` (P poison=RED, P foreign=PASS, reached=3; R poison=RED, R foreign=PASS, reached=3)
- `tests/test_plan_invariant.py::test_subprocess_divergent_concurrent_claims` (P poison=RED, P foreign=PASS, reached=4; R poison=RED, R foreign=PASS, reached=4)
- `tests/test_prune_restart.py::test_cognitive_prunes_survive_restart` (P poison=RED, P foreign=PASS, reached=5; R poison=RED, R foreign=PASS, reached=5)
- `tests/test_prune_restart.py::test_consolidation_belief_consistency_after_restart` (P poison=RED, P foreign=PASS, reached=5; R poison=RED, R foreign=PASS, reached=5)
- `tests/test_prune_restart.py::test_crash_during_bounded_prune_recovers` (P poison=RED, P foreign=PASS, reached=7; R poison=RED, R foreign=PASS, reached=7)
- `tests/test_prune_restart.py::test_prune_survives_restart_reopen_consistent` (P poison=RED, P foreign=PASS, reached=4; R poison=RED, R foreign=PASS, reached=4)
- `tests/test_prune_restart.py::test_repeated_prune_after_recovery_idempotent` (P poison=RED, P foreign=PASS, reached=6; R poison=RED, R foreign=PASS, reached=6)
- `tests/test_prune_restart.py::test_scheduler_state_byte_identical_after_restart_prune` (P poison=RED, P foreign=PASS, reached=7; R poison=RED, R foreign=PASS, reached=7)
- `tests/test_reservation_cross_process.py::test_crashed_worker_does_not_permanently_consume_floor` (P poison=RED, P foreign=PASS, reached=11; R poison=RED, R foreign=PASS, reached=11)
- `tests/test_reservation_cross_process.py::test_fair_share_binds_before_floor_across_processes` (P poison=RED, P foreign=PASS, reached=11; R poison=RED, R foreign=PASS, reached=11)
- `tests/test_reservation_cross_process.py::test_parallel_hot_goal_cannot_consume_reserved_capacity` (P poison=RED, P foreign=PASS, reached=20; R poison=RED, R foreign=PASS, reached=20)
- `tests/test_reservation_cross_process.py::test_racing_processes_both_denied_protected_slot` (P poison=RED, P foreign=PASS, reached=6; R poison=RED, R foreign=PASS, reached=6)
- `tests/test_reservation_cross_process.py::test_rapid_sequential_claims_cannot_bypass_floor` (P poison=RED, P foreign=PASS, reached=9; R poison=RED, R foreign=PASS, reached=9)
- `tests/test_reservation_cross_process.py::test_reservations_never_exceed_cap_across_processes` (P poison=RED, P foreign=PASS, reached=20; R poison=RED, R foreign=PASS, reached=20)
- `tests/test_reservation_cross_process.py::test_two_processes_share_registry_and_reservations` (P poison=RED, P foreign=PASS, reached=11; R poison=RED, R foreign=PASS, reached=11)
- `tests/test_reservation_observability.py::test_cli_watch_shows_reservation_kinds` (P poison=RED, P foreign=PASS, reached=3; R poison=RED, R foreign=PASS, reached=3)
- `tests/test_reservation_restart.py::test_crashed_scheduler_cannot_permanently_consume_other_goals_floor` (P poison=RED, P foreign=PASS, reached=2; R poison=RED, R foreign=PASS, reached=2)
- `tests/test_reservation_restart.py::test_mutation_lock_recovery_unchanged_by_reservations` (P poison=RED, P foreign=PASS, reached=2; R poison=RED, R foreign=PASS, reached=2)
- `tests/test_round21_outcome_truth.py::test_c09_in_doubt_mutation_is_never_success` (P poison=RED, P foreign=PASS, reached=4; R poison=RED, R foreign=PASS, reached=4)
- `tests/test_round22_false_success_loop.py::test_c08_concurrent_crash_in_flight_step_is_not_success` (P poison=RED, P foreign=PASS, reached=4; R poison=RED, R foreign=PASS, reached=4)
- `tests/test_round22_false_success_loop.py::test_c08_concurrent_crash_leaves_a_required_step_non_terminal` (P poison=RED, P foreign=PASS, reached=2; R poison=RED, R foreign=PASS, reached=2)
- `tests/test_round22_false_success_loop.py::test_c08_sequential_crash_before_a_required_step_resumes_and_executes` (P poison=RED, P foreign=PASS, reached=2; R poison=RED, R foreign=PASS, reached=2)
- `tests/test_round22_false_success_loop.py::test_c09_in_doubt_second_restart_stays_fenced` (P poison=RED, P foreign=PASS, reached=4; R poison=RED, R foreign=PASS, reached=4)
- `tests/test_round3_coordination_gates.py::test_g06_interrupted_step_is_not_replayed_without_an_explicit_retry_declaration` (P poison=RED, P foreign=PASS, reached=2; R poison=RED, R foreign=PASS, reached=2)
- `tests/test_round3_release_gates.py::test_c08_real_crash_inside_an_undeclared_action_is_never_replayed` (P poison=RED, P foreign=PASS, reached=2; R poison=RED, R foreign=PASS, reached=2)
- `tests/test_round3_release_gates.py::test_c08_run_tasks_never_replays_an_interrupted_mutation` (P poison=RED, P foreign=PASS, reached=2; R poison=RED, R foreign=PASS, reached=2)
- `tests/test_scheduler_restart.py::test_subprocess_crash_inside_a_mutation_is_fenced_and_never_replayed` (P poison=RED, P foreign=PASS, reached=2; R poison=RED, R foreign=PASS, reached=2)
- `tests/test_strategy_outcome_crossprocess.py::test_concurrent_repair_no_authority_mutation` (P poison=RED, P foreign=PASS, reached=8; R poison=RED, R foreign=PASS, reached=8)
- `tests/test_strategy_outcome_crossprocess.py::test_concurrent_repair_workers_no_duplicates_deterministic` (P poison=RED, P foreign=PASS, reached=6; R poison=RED, R foreign=PASS, reached=6)
- `tests/test_strategy_outcome_crossprocess.py::test_created_at_stable_across_repeated_repair` (P poison=RED, P foreign=PASS, reached=7; R poison=RED, R foreign=PASS, reached=7)
- `tests/test_telemetry_restart.py::test_subprocess_crash_claim_then_reclaim_with_event` (P poison=RED, P foreign=PASS, reached=2; R poison=RED, R foreign=PASS, reached=2)
- `tests/test_weighted_cross_process.py::test_racing_claims_cannot_bypass_weights` (P poison=RED, P foreign=PASS, reached=3; R poison=RED, R foreign=PASS, reached=3)
- `tests/test_weighted_cross_process.py::test_rapid_claimant_cannot_starve_low_weight_goal` (P poison=RED, P foreign=PASS, reached=48; R poison=RED, R foreign=PASS, reached=48)
- `tests/test_weighted_cross_process.py::test_three_processes_respect_2_1_1_weights` (P poison=RED, P foreign=PASS, reached=27; R poison=RED, R foreign=PASS, reached=27)
- `tests/test_weighted_cross_process.py::test_two_processes_respect_2_to_1_weights` (P poison=RED, P foreign=PASS, reached=38; R poison=RED, R foreign=PASS, reached=38)

Per file:

| file | H | A1 | A2 | B | U | X | ? |
|---|---:|---:|---:|---:|---:|---:|---:|
| `tests/test_belief_invariant.py` | 0 | 0 | 1 | 0 | 0 | 0 | 0 |
| `tests/test_canonical_outcome_contract.py` | 0 | 0 | 2 | 2 | 0 | 0 | 0 |
| `tests/test_capacity_planning_cross_process.py` | 0 | 0 | 3 | 0 | 0 | 0 | 0 |
| `tests/test_ceiling_cross_process.py` | 0 | 0 | 6 | 0 | 0 | 0 | 0 |
| `tests/test_cli_scheduler_watch.py` | 0 | 1 | 0 | 0 | 0 | 0 | 0 |
| `tests/test_f10_child_import_attestation.py` | 0 | 0 | 0 | 0 | 1 | 1 | 0 |
| `tests/test_f10_crash_recovery_verification.py` | 0 | 0 | 0 | 8 | 0 | 0 | 0 |
| `tests/test_false_success_end_to_end.py` | 0 | 0 | 0 | 1 | 0 | 0 | 0 |
| `tests/test_git_meta_robustness.py` | 0 | 0 | 1 | 2 | 0 | 0 | 0 |
| `tests/test_goal_transition_invariant.py` | 0 | 0 | 1 | 0 | 0 | 0 | 0 |
| `tests/test_learning_restart.py` | 0 | 0 | 5 | 0 | 0 | 0 | 0 |
| `tests/test_lock_fairness_subprocess.py` | 0 | 0 | 2 | 0 | 0 | 0 | 0 |
| `tests/test_lock_waiting_subprocess.py` | 0 | 0 | 2 | 0 | 0 | 0 | 0 |
| `tests/test_multi_process_scheduler.py` | 0 | 0 | 5 | 0 | 0 | 0 | 0 |
| `tests/test_mutation_crash_integrity.py` | 0 | 0 | 0 | 2 | 0 | 0 | 0 |
| `tests/test_plan_hardening.py` | 0 | 0 | 2 | 0 | 0 | 0 | 0 |
| `tests/test_plan_invariant.py` | 0 | 0 | 1 | 0 | 0 | 0 | 0 |
| `tests/test_prune_restart.py` | 0 | 0 | 6 | 0 | 0 | 0 | 0 |
| `tests/test_reservation_cross_process.py` | 0 | 0 | 7 | 0 | 0 | 0 | 0 |
| `tests/test_reservation_observability.py` | 0 | 0 | 1 | 0 | 0 | 0 | 0 |
| `tests/test_reservation_restart.py` | 0 | 0 | 2 | 0 | 0 | 0 | 0 |
| `tests/test_round21_outcome_truth.py` | 0 | 0 | 1 | 0 | 0 | 0 | 0 |
| `tests/test_round22_false_success_loop.py` | 0 | 0 | 4 | 0 | 0 | 0 | 0 |
| `tests/test_round3_coordination_gates.py` | 0 | 0 | 1 | 0 | 0 | 0 | 0 |
| `tests/test_round3_release_gates.py` | 0 | 0 | 2 | 3 | 0 | 0 | 0 |
| `tests/test_scheduler_restart.py` | 0 | 0 | 1 | 1 | 0 | 0 | 0 |
| `tests/test_strategy_outcome_crossprocess.py` | 0 | 0 | 3 | 0 | 0 | 0 | 0 |
| `tests/test_telemetry_restart.py` | 0 | 0 | 1 | 0 | 0 | 0 | 0 |
| `tests/test_weighted_cross_process.py` | 0 | 0 | 4 | 0 | 0 | 0 | 0 |

Tests whose hook outcome changes between the pin and pin + Agent 29's patches: 1
- `tests/test_cli_scheduler_watch.py::test_watch_follow_is_read_only`: P poison=PASS foreign=PASS -> R poison=RED foreign=PASS
