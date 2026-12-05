# Agent 29 round 2 — release-critical subprocess gate register

Tested source SHA: `fc5954a58c4ce966b5000b579dd72311ef1c1df5`
(branch `arena/b5b8fb28-arion`, tree identical to base `77dad38` for `arion/`)
Environment: Python 3.11.2, pytest 9.2.0, Linux x86_64, offline.

## A. Gate register

| Gate | Spawns | Child tree pinned | Target-execution marker | stderr captured | rc semantics | Verdict |
|---|---|---|---|---|---|---|
| `test_belief_invariant.py::test_cross_process_concurrent_persist` | 2× `-c` | YES (`sys.path.insert(0, REPO)`) | YES (`json.loads`) | YES | `==0` | PASS |
| `test_capacity_planning_cross_process.py` | worker | YES (`__file__`) | YES | YES | `==0` | PASS |
| `test_ceiling_cross_process.py` | worker | YES | YES | YES | `==0`, `==1` **no message** | **SG-03** |
| `test_cli_scheduler_watch.py` | `-m` | n/a | YES | **NO** (`DEVNULL`) | none | **SG-04** |
| `test_goal_transition_invariant.py` | 2× `-c` | YES | YES | YES | `==0` | PASS |
| `test_learning_restart.py::_run_helper_crash` | `-c` | YES | YES (`json.loads`) | YES | `==1` | PASS |
| `test_lock_fairness_subprocess.py` | worker | YES | YES | YES | `==0` | PASS |
| `test_lock_waiting_subprocess.py` | worker | YES | YES | YES | `==0`, bare `==0` | minor |
| `test_multi_process_scheduler.py` | worker ×3 | YES | YES | YES | `==1` **no message** ×2 | **SG-03** |
| `test_plan_hardening.py` | `-c` | YES | YES | YES | `==0` | PASS |
| `test_plan_invariant.py` | 2× `-c` | YES | YES | YES | `==0` | PASS |
| `test_prune_restart.py` | `-c` | YES | YES | YES | `expect=` param | PASS (exemplary) |
| `test_reservation_cross_process.py` | worker | YES | YES | YES | `==1` **no message** | **SG-03** |
| `test_reservation_observability.py` | script | YES | YES | n/a | `==0` | PASS |
| `test_reservation_restart.py` | worker ×2 | YES | YES | YES | `==1` **no message** ×2 | **SG-03** |
| `test_scheduler_restart.py` | worker | YES | YES (durable lock + RUNNING row) | YES | `==1` | PASS |
| `test_strategy_outcome_crossprocess.py` | `-c` | YES | YES | YES | `expect=` param | PASS (exemplary) |
| `test_telemetry_restart.py` | worker | YES | YES (`json.loads`) | **NO** | `==1` **no message** | **SG-03+04** |
| `test_weighted_cross_process.py` | worker | YES | YES | YES | `==0` | PASS |
| `scripts/audit_issue18_repro.py::crash_append_duplicate` (F10) | child | YES (script path / `__file__`) | YES (rc 86 + marker + `BASEA`) | YES | `!=86` | PASS, **import unattested (SG-01)** |
| `scripts/_*.py` (3 workers) | n/a | YES (`sys.path.insert(0, dirname(dirname(__file__)))`) | YES (print JSON before `os._exit`) | n/a | n/a | PASS |

## B. Categories, measured

| Category | Verdict | Evidence |
|---|---|---|
| **False-green import failures** | **OPEN (SG-03)** | child import failure exits 1; 7 gates assert `returncode == 1` |
| **Swallowed exit codes** | **OPEN (SG-03)** | 7 `rc==1` asserts carry no diagnostic message; 2 children do not capture stderr at all |
| **Vacuous xfails** | **OPEN** (round 1, FG-01) | one decorator absorbs all twelve probes; a crash is reported XFAIL |
| **Vacuous skips** | **OPEN** (round 1, FG-08) | F05/F06 skip on `symlinks unavailable`; skip is indistinguishable from "fixed" |
| **Wrong-tree imports** | **OPEN (SG-01)** | no gate attests the child's imported tree; F10 not excluded |
| **Missing target-execution markers** | **NOT REPRODUCED (SG-02)** | every `os._exit` site prints a JSON marker or leaves asserted durable state |

SG-02 was tested, not assumed: 8 of 8 deliberate crash sites emit a marker
(`print(json.dumps(...), flush=True)`) before `os._exit`, and the ninth
(`_scheduler_restart_worker.py:130`) leaves a durable scheduler row the parent asserts.

## C. SG-01 — wrong-tree split-brain, demonstrated

```
$ PYTHONPATH=/tmp/wt python -m pytest /tmp/rt/tests/test_div.py
PARENT: /home/user/Arion/arion/__init__.py    CHILD: /tmp/wt/arion/__init__.py
```

Parent and child executed **different `arion` trees in the same pytest run**.
All 30 crash/restart tests still passed. Nothing in the suite detected it.

Mechanism: pytest inserts the rootdir into `sys.path` (and an editable install
adds a finder), while children pin `sys.path.insert(0, <repo from __file__>)`.
The two resolutions are independent and unchecked.

Why it matters for this round: Issue #45 requires F10 to "demonstrate the
intended child import". Without attestation, a child that ran a different
checkout produces **byte-identical evidence** to a child that ran the candidate.

## D. SG-01 end-state hazard (new — supersedes the round-1 warning)

With a wrong-tree child, `crash_append_duplicate` returns `reproduced: false`.
The gate then reports:

```
F  [XPASS(strict)] Issue #18 confirmed baseline defect
```

The file instructs: "When a fix lands, the corresponding case must XPASS ...
and then be converted to an ordinary passing regression test." Following that
instruction on this evidence produces a **permanently green test that verifies
nothing**, while the candidate's F10 behaviour was never exercised.

**Therefore: the import attestation must land before any F-gate is converted.**

## E. Positive control for this round

Pristine `77dad38` + agent-29 patches (round 1 + round 2) + both harness modules:

```
3195 passed, 2 skipped, 12 xfailed in 198.28s   exit 0
```

F10 attestation fires correctly when a child reports a foreign tree:

```json
{"case":"crash_append_duplicate","child_imported_other_tree":"/some/other/checkout/arion/__init__.py",
 "parent_tree":"/tmp/oracle/arion/__init__.py","reproduced":false}
```
