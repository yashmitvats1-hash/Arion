Agent 3 / Round 3 - continuous-learning audit evidence
=======================================================

Tree:      arena/b359d664-arion @ 0dae803fcc91b075e675a115d5817eb15259fb9a
           (branched from main @ 8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7;
            origin/main = 77dad38, NOT merged into this branch)
Runner:    CPython 3.11.2, pytest 8.4.2, SQLite 3.40.1, Linux 6.1.158+
Date:      2026-12-04 (UTC)
Network:   none. No model provider configured. All runs offline.
CI:        none. `gh pr checks` reports no checks for any open PR, so every
           number here is from a LOCAL run.

Scope:     research and isolated benchmark work only. No production learning
           code was modified. Nothing was merged. No gate was closed.

Files
-----

bench_learning_path.py
    54-scenario isolated benchmark. Imports the unmodified production classes
    and runs them against temporary SQLite databases and temporary sandbox
    directories. No monkey-patching. Two test doubles only: a fake model
    router (fixed JSON) and a one-step planner used to isolate
    "planner-chosen target" behaviour.
    Command:
      .venv/bin/python docs/research/agent3-round3-evidence/bench_learning_path.py \
          docs/research/agent3-round3-evidence/bench_results.json
    Exit code: 0

bench_results.json
    Per-scenario record: id, title, expected, observed, verdict, evidence,
    seconds; plus environment and summary.
    Summary: 54 scenarios
      CONTRACT_HOLDS 28, DEFECT_REPRODUCED 15, LIMITATION_OBSERVED 7, INFO 4,
      ERROR 0

bench_run.txt
    Verbatim console output of the benchmark run (one line per scenario plus
    the summary line and the exit code).

gates_default.txt
    .venv/bin/python -m pytest tests/test_round3_learning_path_gates.py -ra -p no:cacheprovider
    Result: 12 xfailed   EXIT=0
    The 12 tests are strict-xfail desired-invariant gates for the confirmed
    defects (R3-L01 .. R3-L12).

gates_runxfail.txt
    .venv/bin/python -m pytest tests/test_round3_learning_path_gates.py --runxfail -ra -p no:cacheprovider
    Result: 12 failed   EXIT=1   (intended: every failure is the assertion that
    states the violated invariant)

full_suite.txt
    .venv/bin/python -m pytest -p no:cacheprovider
    Result: 2115 passed, 2 skipped, 12 xfailed in 218.02s (0:03:38)   EXIT=0
    (the 12 xfails are this round's new gates; the Round 2.2 count of 2115
    passed is unchanged)

Report
------
docs/research/agent3-round3-continuous-learning.md

What these numbers are NOT
-------------------------
* They are offline benchmark results on temporary fixtures. They are not live
  production performance.
* No defect was fixed in this round; the gates are expected to fail until the
  owning agent (Agent 6) repairs them.
* No Agent 2 benchmark result was available, so none is compared or inferred.
