# Agent 3 — Round 2.1 evidence (canonical outcome truth and integration freeze)

Everything here is reproducible from a clean checkout. Nothing in this
directory is production code; `outcome_contract.py` is a **reference
specification**, not an integrated module.

| file | what it is |
|---|---|
| `round2_cases.py` | The twelve mandated cases + a positive control, through `arion.bootstrap.build_engine`, each with memory enabled and disabled, with restart and subsequent-planning probes. `--json` writes the full observation record; `--case Cxx` runs one case. |
| `round2_main.json` | Observations on `main` (`8e490ef`) — all 13 cases × memory on/off. |
| `round2_851b.json` | Observations on `arena/851b650e-arion` @ `5c77a23`. |
| `round2_9ec5.json` | Observations on `arena/9ec54f5d-arion` @ `8bdff5f` (PR #29). |
| `round2_39a8.json` | Observations on `arena/39a8d010-arion` @ `32c945db` (PR #28). |
| `round2_6e25.json` | Observations on `arena/6e25153b-arion` @ `b86f960` (Agent 12). |
| `outcome_contract.py` | The canonical contract as pure predicates over normalized evidence: `step_outcome`, `task_achievement`, `goal_completed`, `promote`, `reconcile`, `calibrate`. No Arion imports. |
| `test_outcome_contract.py` | 28 unit tests of the predicates (no engine needed). |
| `contract_demo.py` | Before/after at the knowledge boundary: what each tree wrote into memory vs what the contract permits for the same evidence; plus the memory-on/off authorization parity check. |
| `contract_demo_all.txt` | Output of `contract_demo.py` for the five trees. |
| `contract_unit_tests.txt` | Output of `test_outcome_contract.py`. |
| `gate_matrix.tsv` | The six false-success gates of the other agents run on seven trees (default and `--runxfail`). |
| `G3_*_default.txt` / `G3_*_runxfail.txt` | Agent 3's gate `tests/test_round2_outcome_truth.py` on main, 851b, 9ec5, 39a8 and 6e25. |
| `heads.txt` | Branch heads reviewed. |

## Re-run

```bash
cd /home/user/Arion
python3 -m venv .venv && .venv/bin/pip install pytest        # pytest 9.2.0, CPython 3.11

# the twelve cases on a tree (JSON; the console dump is the same data, pretty-printed)
ARION_REPO=/home/user/Arion .venv/bin/python \
  docs/research/agent3-round2-evidence/round2_cases.py --json /tmp/round2_main.json
# another tree: export it first, e.g.
#   git fetch origin +refs/heads/arena/851b650e-arion:refs/remotes/origin/arena/851b650e-arion
#   mkdir /tmp/arion_851b && git archive origin/arena/851b650e-arion | tar -x -C /tmp/arion_851b
#   ARION_REPO=/tmp/arion_851b ... round2_cases.py --json /tmp/round2_851b.json
# case 9 needs scripts/audit_issue18_repro.py from the 851b tree:
#   SCRIPTS_REPO=/tmp/arion_851b (default)

# the contract: unit tests, then before/after on the captured evidence
.venv/bin/python -m pytest docs/research/agent3-round2-evidence/test_outcome_contract.py
.venv/bin/python docs/research/agent3-round2-evidence/contract_demo.py \
  /tmp/round2_main.json /tmp/round2_851b.json /tmp/round2_9ec5.json

# the permanent gate (lives in the suite)
.venv/bin/python -m pytest tests/test_round2_outcome_truth.py              # xfail = open defect
.venv/bin/python -m pytest tests/test_round2_outcome_truth.py --runxfail   # real state
```

## Reading the gate

`tests/test_round2_outcome_truth.py` states the contract. A test the tree
violates carries `@defect("R2-xx")` = `xfail(strict=True)`:

* default run: green on a tree that still has the defects; a strict **XPASS is
  a failure** on a tree that fixed one without deleting the marker;
* `--runxfail`: every violation is a real failure with its assertion;
* an unmarked test is a clause the contract requires and `main` already
  satisfies — it must stay green, and a tree that breaks it is simply red.

A gate from another branch must be copied into the target checkout's `tests/`
directory to run (it imports `arion` from the tree); `gate_matrix.tsv` was
produced that way and the copies were removed afterwards.
