Round 2.2 evidence (Agent 3, outcome truth implementation)
==========================================================

Baseline  = commit 0967bcd (the Round 2.1 freeze commit), checked out UNMODIFIED in a
            detached worktree:  git worktree add --detach /tmp/arion_baseline 0967bcd
Fixed     = branch arena/b359d664-arion with the Round 2.2 working tree.

Runner    = CPython 3.11.2, pytest 8.4.2, no plugins, -p no:cacheprovider.
            All runs are offline: DeterministicPlanner, real SQLite in a tmp dir.

G0_baseline_full_suite.txt        baseline, full suite
G1_baseline_gate_default.txt      baseline, Round 2.1 gate with its defect markers
G2_baseline_gate_runxfail.txt     baseline, Round 2.1 gate with --runxfail
G3_baseline_round22_gate.txt      baseline production code + the Round 2.2 gate file
G4_baseline_round22_new_tests.txt baseline production code + the tests added in Round 2.2
G5_fixed_gate.txt                 fixed tree, gate (44 passed; 26 selected by -m fixed_defect)
G6_fixed_new_tests.txt            fixed tree, the tests added in Round 2.2 (16 passed)
G7_fixed_full_suite.txt           fixed tree, full suite
