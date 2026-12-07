| measure | value |
|---|---:|
| spawn sites | 101 |
| spawning tests | 86 |
| files with a spawning test (Round-5 predicate) | 29 |
| files containing any subprocess spawn call (any function or fixture) | 29 |
| tests whose child can import `arion` | 79 |
| tests whose child cannot import `arion` (static) | 0 |
| tests whose child loads a module by path (arion import transitive) | 7 |
| tests whose child body could not be resolved statically | 0 |
| unresolved spawn sites | 0 |
| tests with tree proof `guarded` | 8 |
| tests with tree proof `attested` | 0 |
| tests with tree proof `child_self_attests` | 2 |
| tests with tree proof `none` | 76 |
| tests with any tree proof | 10 |
| files with any tree proof | 2 |
| tests asserting an absence (structural) | 54 |
| tests with an unbounded child read (heuristic) | 7 |
| tests that never assert the child's exit status or output | 1 |
| tests named in the gate manifest | 16 |
| files named in the gate manifest | 6 |
| tests ranked HIGH | 41 |
| tests ranked MEDIUM | 35 |
| tests ranked LOW | 10 |

Rank rule (static only): child cannot import `arion` -> LOW; child loads a module by path -> MEDIUM. Tree proof present -> LOW (MEDIUM if the read is unbounded or the child's exit/output is never asserted). No tree proof -> HIGH if the gate asserts an absence or never asserts the child's exit status/output, otherwise MEDIUM. Any unbounded child read lifts LOW to MEDIUM.

| file | tests | sites | tree proof | unbounded read | in manifest |
|---|---:|---:|---|---|---|
| `tests/test_belief_invariant.py` | 1 | 2 | no | no | no |
| `tests/test_canonical_outcome_contract.py` | 4 | 4 | no | no | yes |
| `tests/test_capacity_planning_cross_process.py` | 3 | 3 | no | no | no |
| `tests/test_ceiling_cross_process.py` | 6 | 7 | no | no | no |
| `tests/test_cli_scheduler_watch.py` | 1 | 1 | no | no | no |
| `tests/test_f10_child_import_attestation.py` | 2 | 2 | yes | no | no |
| `tests/test_f10_crash_recovery_verification.py` | 8 | 8 | yes | no | no |
| `tests/test_false_success_end_to_end.py` | 1 | 1 | no | no | yes |
| `tests/test_git_meta_robustness.py` | 3 | 3 | no | no | no |
| `tests/test_goal_transition_invariant.py` | 1 | 2 | no | no | no |
| `tests/test_learning_restart.py` | 5 | 7 | no | no | no |
| `tests/test_lock_fairness_subprocess.py` | 2 | 2 | no | yes | no |
| `tests/test_lock_waiting_subprocess.py` | 2 | 4 | no | yes | no |
| `tests/test_multi_process_scheduler.py` | 5 | 6 | no | yes | no |
| `tests/test_mutation_crash_integrity.py` | 2 | 2 | no | no | no |
| `tests/test_plan_hardening.py` | 2 | 2 | no | no | no |
| `tests/test_plan_invariant.py` | 1 | 2 | no | no | no |
| `tests/test_prune_restart.py` | 6 | 6 | no | no | no |
| `tests/test_reservation_cross_process.py` | 7 | 10 | no | no | no |
| `tests/test_reservation_observability.py` | 1 | 2 | no | no | no |
| `tests/test_reservation_restart.py` | 2 | 2 | no | no | no |
| `tests/test_round21_outcome_truth.py` | 1 | 1 | no | no | yes |
| `tests/test_round22_false_success_loop.py` | 4 | 4 | no | no | yes |
| `tests/test_round3_coordination_gates.py` | 1 | 1 | no | no | yes |
| `tests/test_round3_release_gates.py` | 5 | 5 | no | no | yes |
| `tests/test_scheduler_restart.py` | 2 | 2 | no | no | no |
| `tests/test_strategy_outcome_crossprocess.py` | 3 | 5 | no | no | no |
| `tests/test_telemetry_restart.py` | 1 | 1 | no | yes | no |
| `tests/test_weighted_cross_process.py` | 4 | 4 | no | no | no |
