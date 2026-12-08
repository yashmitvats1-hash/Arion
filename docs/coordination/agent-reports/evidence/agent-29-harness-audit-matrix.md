# Agent 29 — Harness audit inventory (evidence annex)

Exact SHA inspected: `77dad38ed05e4992a471f86c205a626e96ab81a0` (branch `arena/b5b8fb28-arion`).
Environment: Python 3.11.2, pytest 9.2.0, Linux x86_64, no `ARION_*` env vars, offline.

## A. Release-critical harness inventory and proof-of-execution status

| # | Harness | Type | Exact-exit check | Proves target executed | Precondition asserted | Positive control | Negative control | Verdict |
|---|---|---|---|---|---|---|---|---|
| 1 | `tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant` (F01–F12) | strict xfail over probe fn | n/a | **NO** | partial | NO | **NO** | **FAIL (FG-01)** |
| 2 | `scripts/audit_issue18_repro.py::crash_append_duplicate` | subprocess child | **YES** (`rc==86`) | **YES** (`crash-signal.txt` + `BASEA`) | YES (`journal.txt=="BASE"`) | YES (main suite path) | implicit | **PASS** |
| 3 | `scripts/audit_issue18_repro.py` (standalone runner) | script | n/a | YES (12/12 reproduced) | YES | NO | partial | **PASS** |
| 4 | `scripts/audit_issue18_controls.py` | script + 9 pytest controls | n/a | YES (9/9 rejected) | YES | NO | YES (9) | **PASS** |
| 5 | `tests/test_learning_restart.py::_run_helper_crash` | subprocess `-c` | rc==1 + JSON | YES (`json.loads(stdout)`) | YES | NO | NO | PASS (weak) |
| 6 | `tests/test_multi_process_scheduler.py` crash tests | subprocess worker | rc==1 + JSON | YES (`json.loads` of stdout) | YES | YES | NO | PASS |
| 7 | `tests/test_telemetry_restart.py` | subprocess worker | rc==1 + JSON | YES (`json.loads`) | YES | NO | NO | PASS |
| 8 | `tests/test_scheduler_restart.py` | subprocess worker | rc==1 | YES (durable lock + RUNNING row) | YES | NO | NO | PASS |
| 9 | `tests/test_ceiling_cross_process.py` | worker + stdin | rc==1 + JSON | YES | YES | NO | NO | PASS |
| 10 | `tests/test_reservation_{cross_process,restart}.py` | worker | rc==1 + JSON | YES | YES | NO | NO | PASS |
| 11 | `tests/test_prune_restart.py` / `test_strategy_outcome_crossprocess.py` | `-c` helper | **`expect` param** | YES (`json.loads`) | YES | YES | NO | PASS |
| 12 | `tests/test_m9a_output_bounds.py` | unit | n/a | NO | **NO** | **NO** | **NO** | **FAIL (FG-05)** |
| 13 | `tests/test_memory_inspect_cli.py` (bounded-output claim) | unit | n/a | yes | NO | NO | **NO** | **FAIL (FG-03)** |
| 14 | `tests/test_lock_adversarial.py:122`, `test_model_reflection_wiring.py:416`, `test_strategy_outcome_final.py:619`, `test_learning_authority.py:289` | unit | n/a | yes | n/a | NO | **NO** | **FAIL (FG-03)** |
| 15 | `tests/test_concurrency_model.py:461`, `:217`, `test_cross_goal_concurrency.py:232` | unit | n/a | yes | n/a | n/a | n/a | **FAIL (FG-07) wall-clock** |

## B. Mutation adequacy results (production mutants against this tree)

| Mutant | Production change | Live (behavioural proof) | Suites run | Result |
|---|---|---|---|---|
| MUT-01 | `_lock_canonical` renamed away | import-level | 2 | **KILLED** |
| MUT-02 | `is_mutating()` → `False` | `is_mutating(mutating)=False` | 4 | **KILLED** |
| R2-MUT-01 | write/append containment removed | escape succeeded (`victim=PWNED`) | 2 | **KILLED** |
| R2-MUT-03 | git containment removed | `OUTSIDE_SECRET` observed | 1 | **KILLED** |
| R2-MUT-04 | `write_verified` size-equality dropped | source-verified | 2 | **KILLED** |
| R2-MUT-02 | declared `security_relevant_params` ignored | n/a (suite-first) | 7 (incl. fingerprint suites) | **KILLED** |
| MUT-V | `_verify()` → `return True` | source-verified | **full suite** | **KILLED: 22 failures / 18 files** |

Note: an earlier round-2 run reported R2-MUT-02 as "SURVIVED" because the operator (Agent 29)
selected the wrong suites. Re-run against the dedicated fingerprint suites
(`test_fingerprint_hardening`, `test_write_authorization`, `test_append_authorization`) it is
**KILLED**. The earlier claim is withdrawn; this record supersedes it.

## C. Vacuous-assertion proof

Each expression below evaluates `True` for **every** input, so it can never detect a regression.

```
all(l.owner_id.startswith("proc:") for l in [])                                  -> True
all("filesystem.read" in ... or True for e in executed)                          -> True
all(e["plan_version"] != 1 or e["outcome"] != "succeeded" for e in events) or True -> True
"params:" not in out or True        (out = "params: SECRET")                     -> True
"README.md" not in out or True      (out = "README.md")                          -> True
"authoritative at claim time" not in x or True                                   -> True
```

## D. Evidence of the F10 gate false-green pair

1. Harness breakage only (crash child raises ImportError):
   `FAILED [XPASS(strict)] Issue #18 confirmed baseline defect...`
2. Convert the gate as the file itself instructs ("must XPASS ... and then be converted to an
   ordinary passing regression test"), harness still broken:
   `.  [100%]` — **passes**.

The two states are indistinguishable to a reader of the result, and the second is a permanent green
test that verifies nothing.
