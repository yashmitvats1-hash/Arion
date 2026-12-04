# Central integration and validation round — Agent 19

This directory holds the consolidated review for the central integration round
(baseline `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`, branch
`arena/10181e62-arion`).

| File | What it is |
|---|---|
| [`central-integration-and-validation-report.md`](central-integration-and-validation-report.md) | The consolidated report: the false-success answer, the per-branch review, the eight required judgments, disagreements with other reports, and the reproduction appendix. |
| [`evidence/probe_false_success_chain.py`](evidence/probe_false_success_chain.py) | The two-cycle scenario (denied, then skipped by memory guidance) that §1.3 of the report runs against `main`, PR #29's head and `arena/851b650e-arion`. |
| [`evidence/false-success-probe-main-8e490ef.json`](evidence/false-success-probe-main-8e490ef.json) | Raw output on `main`. |
| [`evidence/false-success-probe-pr29-8bdff5f.json`](evidence/false-success-probe-pr29-8bdff5f.json) | Raw output on PR #29's head `8bdff5f`. |
| [`evidence/false-success-probe-851b650e-9589780.json`](evidence/false-success-probe-851b650e-9589780.json) | Raw output on `arena/851b650e-arion` head `9589780`. |
| [`evidence/test-suite-counts.txt`](evidence/test-suite-counts.txt) | Exact commands and JUnit counts for every suite run cited in the report. |
| [`round-2.1-recheck.md`](round-2.1-recheck.md) | **Round 2.1 addendum.** The same scenario and the same invariant file re-run on the three heads that moved after the report was written (PR #29 `2b20fc7`, PR #30 `113b788`, `arena/37d122c8-arion` `79d2a67`), with two corrections to the invariant file and a table of what the addendum supersedes in the report. |
| [`evidence/false-success-probe-pr30-113b788.json`](evidence/false-success-probe-pr30-113b788.json), [`evidence/false-success-probe-pr29-2b20fc7.json`](evidence/false-success-probe-pr29-2b20fc7.json), [`evidence/false-success-probe-r21-79d2a67.json`](evidence/false-success-probe-r21-79d2a67.json) | Probe output on the three new heads. |
| [`evidence/invariant-pr30-851b650e-113b788.txt`](evidence/invariant-pr30-851b650e-113b788.txt), [`evidence/invariant-pr29-9ec54f5d-2b20fc7.txt`](evidence/invariant-pr29-9ec54f5d-2b20fc7.txt), [`evidence/invariant-r21-37d122c8-79d2a67.txt`](evidence/invariant-r21-37d122c8-79d2a67.txt) | Invariant-file output on the three new heads (corrected version of the file). |

The permanent regression test that accompanies this review is
[`../../tests/test_false_success_invariant.py`](../../tests/test_false_success_invariant.py).

## Round 2.2 — fix, reproduce, and close the false-success loop

Baseline for this round: `main@77dad38` (PR #21 merged). Nothing was merged and
no production code was changed on this branch.

| File | What it is |
|---|---|
| [`round-2.2-reproduction.md`](round-2.2-reproduction.md) | Independent reproduction of the fifteen required cases on `main@77dad38`; the 35-test oracle on five candidate trees; two harness findings; and (§6) validation of the first production fix candidate `37d122c8@0ba6b8e`, including the seven gates it leaves open. |
| [`round-2.2-canonical-contract-map.md`](round-2.2-canonical-contract-map.md) | Branch landscape; where the completion and memory-promotion proposals agree and conflict; the nine decisions the centre has to take (D1–D9); keep / revise / defer / discard for every prototype; overlap, conflicts and duplicate interfaces; oracle map; call-path inventory; release blockers SB-2.2-1…11; and (§11) the five branches that moved after 05:12 UTC. |
| [`evidence/round-2.2-probe-chains.py`](evidence/round-2.2-probe-chains.py), [`.txt`](evidence/round-2.2-probe-chains.txt) | Portable probe: failure→replan, success→failure, failure→success, HTTP 500 with a valid body, memory disabled. |
| [`evidence/round-2.2-probe-crash.py`](evidence/round-2.2-probe-crash.py), [`.txt`](evidence/round-2.2-probe-crash.txt) | Portable probe: legacy poisoned episode, a real `os._exit` crash and resume, interruption before a required step. |
| [`evidence/round-2.2-baseline-run.txt`](evidence/round-2.2-baseline-run.txt) | The oracle on `main@77dad38`, with and without `--runxfail`. |
| [`evidence/round-2.2-invariant-matrix.json`](evidence/round-2.2-invariant-matrix.json) | Per-test status of the oracle on five trees. |
| [`evidence/round-2.2-fix-candidate-oracle.json`](evidence/round-2.2-fix-candidate-oracle.json) | Per-test status of the oracle on the fix candidate `0ba6b8e`. |
| [`evidence/round-2.2-port-per-file-counts.txt`](evidence/round-2.2-port-per-file-counts.txt) | Per-file counts, and the 18 strict XPASSes, on `main` plus the extracted fix (scratch tree). |
| [`evidence/round-2.2-oracle-map.json`](evidence/round-2.2-oracle-map.json) | Seventeen suites with counts and test names on their own trees. |
| [`evidence/round-2.2-overlap.json`](evidence/round-2.2-overlap.json) | Pairwise file overlap and `merge-tree` conflicts. |
| [`evidence/round-2.2-call-paths.txt`](evidence/round-2.2-call-paths.txt) | The completion-path call-path inventory with excerpts (sections A–I). |
| [`evidence/round-2.2-f10-gate-harness.txt`](evidence/round-2.2-f10-gate-harness.txt) | The environment-sensitive F10 gate on `main`. |
| [`evidence/test-suite-counts.txt`](evidence/test-suite-counts.txt) | Full-suite runs, with the Round 2.2 addendum (R2.2-1 … R2.2-5) at the end. |

Mission A's consciousness research (issue #26) is a separate package in
[`../research/agent-19/`](../research/agent-19/) and is not part of this review.
Round 2.2 added no consciousness research; see
[`../research/agent-19/round-2.2/README.md`](../research/agent-19/round-2.2/README.md).
