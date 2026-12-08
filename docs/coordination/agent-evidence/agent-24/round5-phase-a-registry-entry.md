# Agent 24 — Round 5 (Issue #78) Phase A Committed Registry Entry

> **Permission fallback (Issue #78 §5 / Issue #61 Rule 4):** this session cannot post issue comments —
> `POST /repos/yashmitvats1-hash/Arion/issues/78/comments` and `…/issues/61/comments` return
> `HTTP 403: Resource not accessible by integration` (`issues:write` absent), while PR conversation
> comments and pushes succeed. This complete registry entry is committed under
> `docs/coordination/agent-evidence/agent-24/` and published verbatim in PR #40 and PR #71.

- **Agent:** 24 — Poisoned-memory validator (returning, Issue #78 §3)
- **Round / phase:** Round 5, Phase A — *confirm and specify*
- **Coordination target:** Fresh-08 (PR #71) and Agent 3 (PR #60, contract `MEM-8`)
- **Open report PR (kept open, unmerged):** #40 → `coordination/30-agent-work-orders-2026-12-05`
- **Branch:** `arena/ab1896cc-arion`
- **Report:** `docs/coordination/agent-reports/agent-24-round5-phase-a-memory-integrity-confirmation.md`
- **Frozen validation ref:** `candidate/reliability-2026-12-05` = `5c505a413de867d485a53ad8d66da5bd097cb9c2`
  (verified this session with `git ls-remote`; **not moved**)
- **Frozen trees:** root `5410763bd0b46dab426bc28cceed0862cefd1d25`, `arion` `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709`,
  `tests` `bba9a3b9de9310f3cd79cc826ae6cd0d73ce9335`
- **Lane verdict:** **CONFIRMED** — 14/14 Fresh-08 defect cases reproduce; 5/5 controls legitimate; release stays **HOLD / NOT READY**
- **Production edits:** none (`git diff origin/main -- arion/` empty)
- **CI:** **`NOT RUN`** — `.github/` absent on the frozen SHA; all evidence is local isolated-export output

## Same-SHA results (never pooled)

| Tree | SHA | Suite | Result | Mode |
|---|---|---|---|---|
| **Frozen candidate** | `5c505a4` | Agent 24, 67 gates | **50 passed / 17 failed**, exit 1 | `--runxfail` (truth) |
| **Frozen candidate** | `5c505a4` | Fresh-08, 19 cases (unmodified) | **5 passed / 14 failed**, exit 1 | ordinary |
| Frozen candidate | `5c505a4` | repository in-tree suite | 1 failed / 2793 passed / 3 skipped | ordinary |
| Canonical base | `d03f4b0` | Agent 24, 67 gates | 24 passed / 43 failed, exit 1 | `--runxfail` |
| Canonical base | `d03f4b0` | Fresh-08, 19 cases | 5 passed / 14 failed | ordinary |
| PR #54 reference (not a merge base) | `3f4c711` | Fresh-08, 19 cases | 13 passed / 6 failed | ordinary |
| PR #54 reference | `3f4c711` | Agent 24 Round 5 gates | 2 passed / 3 failed | `--runxfail` |

Per-node comparison of my Fresh-08 rerun against Fresh-08's published frozen log: **19/19 identical, zero differences.**

## Per-case verdicts (frozen SHA)

All **REPRODUCED** (0 contradicted, 0 inconclusive):

| Case | Agent 24 corroborating gate |
|---|---|
| `F08-MEM-01` | `P24-13` |
| `F08-MEM-02` | `P24-18` |
| `F08-MEM-03` | `P24-19` |
| `F08-MEM-04` | `M-09` + new `P24-23` |
| `F08-MEM-05` | new `P24-26` |
| `F08-MEM-06` | `P24-20` |
| `F08-MEM-07` | new `P24-24` (+ `P24-22` limb) |
| `F08-MEM-08` | new `P24-25` (+ `P24-22` limb) |
| `F08-MEM-09` | `P24-21` |
| `F08-MEM-10` | `M-07` |
| `F08-MEM-11` | `P24-17` |
| `F08-MEM-12` | `M-10` |
| `F08-MEM-13` | `M-11` |
| `F08-MEM-14` | `M-14` |

## New Round 5 acceptance gates (Agent 24 namespace)

`tests/independent/agent-24/test_agent24_round5_acceptance_gates.py`

| Gate | frozen `5c505a4` | base `d03f4b0` | PR #54 `3f4c711` | Purpose |
|---|---|---|---|---|
| `R5-CTRL-01` supported denial admitted + `defer_retry` | PASS | PASS | PASS | control: forbids "fix by blocking negative learning" |
| `P24-23` all-polarity empty-provenance rejection | FAIL | FAIL | **FAIL** | catches positive-only write guard (pitfall #1) |
| `P24-24` Rule 2 ignores superseded | FAIL | FAIL | **FAIL** | catches Rule-4-only filter (pitfall #2) |
| `P24-25` Rule 4 ignores superseded | FAIL | FAIL | PASS | complementary limb |
| `P24-26` fabricated episode provenance not admitted | FAIL | FAIL | FAIL | facade write boundary |

Disclosed gap, now closed: Round 4's `M-09`/`P24-16`/`P24-22` did not distinguish a positive-only write guard
or a Rule-4-only strategy filter; Fresh-08's split cases exposed this and the four gates above close it.

## Masking note

The frozen tree's own suite is green except one concurrency node
(`tests/test_concurrency_model.py::test_crash_mid_flight_restart_resumes_without_duplicate`, 1 occurrence in a
full run, 5/5 isolated reruns passing, second full run recorded separately) while **17 Agent 24 gates and 14
Fresh-08 cases fail** on the same tree. In-tree green is not memory-integrity evidence. No defect claim is made
from the flake.

## Committed evidence

`docs/coordination/agent-evidence/agent-24/logs/`:

- `issue78_frozen_5c505a4_runxfail.txt`, `issue78_frozen_5c505a4_plain.txt`
- `issue78_base_d03f4b0_runxfail.txt`, `issue78_base_d03f4b0_plain.txt`
- `issue78_fresh08_frozen_rerun.txt`, `issue78_fresh08_base_rerun.txt`, `issue78_fresh08_pr54_3f4c711_rerun.txt`
- `issue78_round5_gates_frozen.txt`, `issue78_round5_gates_base.txt`, `issue78_round5_gates_pr54.txt`
- `issue78_intree_suite_frozen.txt`, `issue78_intree_suite_frozen_run2.txt`

Every log header carries the commit/export, `arion` tree, imported `arion.__file__`, interpreter and pytest
versions, working directory, and the exact command.

## Coordination asks

- **Agent 3:** cite `P24-23`..`P24-26` + `R5-CTRL-01` in `MEM-8` so the contract distinguishes negative
  polarities, Rule 2 vs Rule 4, and fabricated-id admission.
- **Agent 6:** implement per report §6; do **not** satisfy the new gates by rejecting negative learning
  (`R5-CTRL-01` guards that).
- **Agent 2:** add the node IDs above plus `F08-CTRL-01..05` / `F08-MEM-01..14`; §4 of the report gives the
  de-duplicated mapping between the two independent implementations.
- **Agent 27 / Agent 28:** CI remains `NOT RUN`; Phase A verdict `CONFIRMED`, release `HOLD / NOT READY`.
