# Agent 3 — integration-review evidence

Research artifacts for `docs/research/agent3-central-integration-review.md`.
They are **not** production code and **not** part of the test suite: the
permanent regression gate they support is specified in §1.6 of the report and
belongs in `tests/` under a central owner. Nothing here modifies the
repository's runtime.

## Environment

Linux, CPython 3.11.2, `pytest 9.2.0` in `/home/user/Arion/.venv`.
`pyproject.toml` already sets `addopts = "-q"`; passing another `-q` yields
`-qq` and hides the summary line, so the suite commands below use
`-p no:cacheprovider` only.

Trees under test are `git archive` exports, selected with `ARION_REPO`:

```bash
cd /home/user/Arion
for b in 851b650e 9ec54f5d 54b03334 8f47cc1a; do
  mkdir -p /tmp/arion_${b:0:4}
  git archive origin/arena/$b-arion | tar -x -C /tmp/arion_${b:0:4}
done
# /tmp/arion_851b  = 851b650e @ 9589780   (F01–F12; no PR)
# /tmp/arion_9ec5b = 9ec54f5d @ 8bdff5f    (PR #29 + integration-review commit)
# /tmp/arion_54b0  = 54b03334 @ 563f7f4    (PR #27)
# /tmp/arion_8f47  = 8f47cc1a @ 7c3bce9    (PR #25)
```

## Scripts

| Script | Purpose | `ARION_REPO` default |
|---|---|---|
| `false_success_chain.py` | The central question, sections A–H: four cycles of one denied goal, restart durability, strategy effect, a skip with no prior denial, the goal loop, cross-goal contamination, outcome-driven selection, `_goal_related` | `/home/user/Arion` |
| `verify_claims.py` | D4 (do consolidations reach planning?), D9 (planning-stage failures), D10 (does `verification.unverifiable` change anything?) + source greps | `/home/user/Arion` |
| `run_issue18_probes.py` | Runs the twelve issue-#18 probes from the PR #21/#25 harness against a chosen `arion` package. Needs `SCRIPTS_REPO` (a tree that contains `scripts/audit_issue18_repro.py`) and, for the F10 crash child, `PYTHONPATH=<tree>` | required |
| `probe_cases2.py` | `non_empty` on a 0-byte file; `schema_keys`; an unknown policy name | `/home/user/Arion` |
| `probe_residual.py` | R1 mixed plan through the goal path, R2 zero-step task, R3 empty plan | `/home/user/Arion` |
| `probe_guard_unit.py` | The real `build_episode_from_task` → `DeterministicReflector` → `build_guidance_for_episode` chain on a terminal task with one skipped resource step and one succeeded resource-less step | `/home/user/Arion` |
| `probe_paraphrase.py` | The F01 goal-coverage gate against paraphrased intents | `/home/user/Arion` |
| `shadow_feasibility.py` | A second engine with a disjoint DB and sandbox, a narrowed policy and an approval handler; asserts production DB/WAL/rows/sandbox/JSONL are unchanged | `/home/user/Arion` |
| `probe_events_growth.py` | Durable SQLite growth per goal cycle, measured after `PRAGMA wal_checkpoint(TRUNCATE)` | `/home/user/Arion` |

## Captured outputs

| Output | Tree | Result |
|---|---|---|
| `chain_main.txt` | `main@8e490ef` | full chain: skip → `completed` → `prefer` → "achievable" → restart → goal `completed` → `succeeded` outcome → selector flips |
| `chain_8f47.txt`, `chain_54b0.txt` | PR #25, PR #27 | identical to `main` |
| `chain_851b.txt` | `851b650e@9589780` | task/episode/beliefs identical to `main`; goal `blocked` with `work_skipped`; no outcome row |
| `chain_9ec5b.txt` | `9ec54f5d@8bdff5f` | knowledge layer honest for the all-skipped case; goal `completed`, `succeeded` outcome row, selector flips |
| `claims_main.txt`, `claims_9ec5b.txt` | `main`, `8bdff5f` | D4: consolidations never reach planning. D9: missing capability → no episode; planner exception → `failed` episode. D10: `unverifiable` is ignored — identical on both trees |
| `probes_main.txt`, `probes_851b.txt` | `main`, `851b650e` | 11 probes reproduce at `main` immediately, F10 reproduces with `PYTHONPATH` set; none reproduces on `851b650e` |
| `probe_cases2_*.txt` | `main`, `8bdff5f` | `non_empty` passes on a 0-byte read; `schema_keys` and an unknown policy fail closed |
| `residual_*.txt` | `main`, `8bdff5f` | R2 (zero-step task) and R3 (empty plan) end `failed`; R1 needs a planner that applies guidance, so it is covered by `probe_guard_unit.py` |
| `guard_unit_*.txt` | `main`, `8bdff5f` | a skipped resource is still named as `prefer … 'prior success'` on both trees |
| `paraphrase_*.txt` | `main`, `851b650e` | `rename`/`move`/`delete` refused on `851b650e`; `relocate`/`turn … into`/`wipe`/`trash` complete as reads |
| `shadow_main.txt` | `main` | shadow read, denied write, approval-gated write; "ALL PRODUCTION STATE IDENTICAL: True" |
| `suite_main_summary.txt` | `c68132e` | 2053 passed, 2 skipped, exit 0 |
| `suite_final_tree.txt` | the tree that adds this report and this directory (docs only) | 2053 passed, 2 skipped, exit 0 |
| `suite_851b_summary.txt` | `9589780` | 2574 passed, 3 skipped, exit 0 |
| `suite_54b0_summary.txt` | `563f7f4` | 2204 passed, 2 skipped, 9 xfailed, exit 0 |
| `suite_9ec5b_isolated.txt` | `8bdff5f` | 2192 passed, 2 skipped, exit 0 |
| `suite_9ec5b_summary.txt` | `8bdff5f` | two concurrent runs in one file: one 2192 passed / exit 0, one 1 failed (`test_reservation_cross_process.py::test_parallel_hot_goal_cannot_consume_reserved_capacity`) / exit 1. The isolated run is authoritative; the failure is load-induced and passes 5/5 in isolation on `main` and on `8bdff5f` |

## Re-running

```bash
cd /home/user/Arion/docs/research/agent3-integration-evidence
ARION_REPO=/home/user/Arion /home/user/Arion/.venv/bin/python false_success_chain.py
ARION_REPO=/tmp/arion_851b  /home/user/Arion/.venv/bin/python false_success_chain.py
ARION_REPO=/tmp/arion_9ec5b /home/user/Arion/.venv/bin/python false_success_chain.py

ARION_REPO=/home/user/Arion SCRIPTS_REPO=/tmp/arion_851b PYTHONPATH=/home/user/Arion \
  /home/user/Arion/.venv/bin/python run_issue18_probes.py
ARION_REPO=/tmp/arion_851b SCRIPTS_REPO=/tmp/arion_851b PYTHONPATH=/tmp/arion_851b \
  /home/user/Arion/.venv/bin/python run_issue18_probes.py

for t in /home/user/Arion /tmp/arion_9ec5b; do
  for s in probe_cases2 probe_residual probe_guard_unit probe_paraphrase shadow_feasibility verify_claims; do
    ARION_REPO=$t /home/user/Arion/.venv/bin/python $s.py
  done
done
```

There is no GitHub Actions workflow in this repository; every result above is
a local run.
