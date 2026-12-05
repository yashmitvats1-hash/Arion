# Round 2.1 re-check — the false-success chain on the heads that moved

**Addendum to [`central-integration-and-validation-report.md`](central-integration-and-validation-report.md) · Agent 19 · branch `arena/10181e62-arion` · 2026-12-04 (UTC)**

---

## 0. Why this addendum exists

The consolidated report pins its per-branch evidence to three commits: `main`
`8e490ef`, PR #29 `8bdff5f` and `arena/851b650e-arion` `9589780`. Three heads moved
after it was written:

| Branch | Head then | Head now | What changed |
|---|---|---|---|
| `arena/9ec54f5d-arion` (PR #29) | `8bdff5f` | `2b20fc7` | tests and docs only (`tests/test_round21_outcome_contract.py`, `docs/agent-11-round-2-1-freeze-and-interface-map.md`) |
| `arena/851b650e-arion` (now **PR #30**) | `9589780` | `113b788` | a **production-code** commit `30f0dee` ("skipped, denied, failed or unverified work can never become validated success or reliable knowledge": `memory/guidance.py`, `memory/lifecycle.py`, `memory/reflector.py`, `memory/models.py`, `cognition/deriver.py`, `intelligence/planner.py`, `intelligence/model_planner.py`; +150/−26), then two docs/tests commits |
| `arena/37d122c8-arion` (no PR) | — | `79d2a67` | new branch: round-1 knowledge-layer guards in `memory/reflector.py` and `observability/events.py`, Agents 6/7 design documents with `ADR-064`/`ADR-065`, `docs/round2-1-canonical-outcome-truth.md`, `docs/central-integration-validation-report.md`, and five new test files |

This addendum re-runs **the same two instruments** on those heads: the two-cycle
probe of report §1.3 and the 20-test invariant file of report §1.7. Nothing else in
the report was re-tested. Every other row in the report remains pinned to the commit
named in it.

**Method.** Each head was extracted with `git archive` into a scratch directory (no
worktree, no checkout, no branch touched). The probe was run with
`PYTHONPATH=<tree>`; the invariant file was copied into the tree's `tests/`, run with
pytest, and removed. Raw output is in `evidence/`.

---

## 1. The scenario, on the new heads

Same scenario as report §1.3: a real `build_engine`, policy `filesystem:read` only, a
boundary that denies `README.md`; the goal is run twice. Cycle 1 is denied; cycle 2
retrieves the denial, finds no alternative and skips the only step. `README.md` is
never read in any run.

| Observation after cycle 2 | `main` `8e490ef` | PR #29 `2b20fc7` | PR #30 `113b788` | `37d122c8` `79d2a67` |
|---|---|---|---|---|
| Goal status | **completed** | **completed** | **blocked** | **completed** |
| Task status | completed, 1 step `skipped` | completed, 1 step `skipped` | completed, 1 step `skipped` | completed, 1 step `skipped` |
| Episode outcome | **completed** | **completed** | **failed**, `skipped: [0]` | **completed** |
| Reflection | `high`, "…is achievable…" | `low`, "…produced no executed, verified work." | `medium`, "…was not achieved: the task ended with skipped_work work." | `low`, "…completed without verified success on all steps; do not treat as proven achievable." |
| "Achievable" belief | 0.675 semantic + 0.90 procedural | none | none | none |
| Next planning guidance | `avoid` **and** `prefer` | `avoid` only | `avoid` only | `avoid` only |
| `strategy_outcomes` for the second plan | **succeeded** | **succeeded** | no row | **succeeded** |

For reference, `851b650e` at `9589780` (the head the report tested) was: goal
**blocked**, episode **completed**, reflection `high` "achievable", beliefs 0.675 /
0.90, guidance `avoid` **and** `prefer`, no strategy row.

**Reading.** At its current head, PR #30 is the only candidate that closes the whole
chain for this scenario: goal, episode label, reflection, beliefs, guidance and the
strategy-outcome row. PR #29 and `37d122c8` close the knowledge layer (reflection,
beliefs, guidance) and leave the goal `completed`, the episode `completed` and the
`succeeded` strategy row — which is what `docs/round2-1-canonical-outcome-truth.md`
§2 and §5 on `37d122c8` say about themselves.

---

## 2. The invariant file, on every head

`tests/test_false_success_invariant.py`, run unchanged against each tree. "XPASS"
means a strict-xfail desired-invariant test now passes: the behaviour changed and the
marker has to be removed in the same commit that changed it.

| Tree | Passed | Xfailed | XPASS (strict) | Which gaps moved |
|---|---|---|---|---|
| `main` `8e490ef` | 9 | 11 | 0 | — |
| PR #29 `8bdff5f` | 9 | 8 | **3** | all-skipped `prefer`; all-skipped "achievable"; restart retention |
| PR #29 `2b20fc7` | 9 | 8 | **3** | same three — the new head is behaviourally identical for this file |
| `851b650e` `9589780` | 9 | 9 | **2** | goal completion (skipped-only and partially skipped) |
| **PR #30 `113b788`** | 9 | 4 | **7** | + `completed` episode label, `prefer`, "achievable", restart retention, partial-skip `prefer` |
| `37d122c8` `79d2a67` | 9 | 8 | **3** | same three as PR #29 |

**What is still red on PR #30 `113b788`** (4 strict xfails): GAP-1 (an all-skipped
plan still reaches task `COMPLETED` — a coordination fact that PR #30, like
`37d122c8` §5, treats as legitimate), GAP-4 (a read-only step with no policy of its
own is verified by the shape-only `non_empty` default and is not recorded as
`unverifiable`), and both GAP-5 tests (a mutating capability with no
`default_verification` executes under `non_empty`; `verification_absent` does not
survive the storage round trip).

**On PR #29 and `37d122c8`** the eight remaining xfails are GAP-1, GAP-4, GAP-5 ×2,
the `completed` episode label, both goal tests, and the partial-skip `prefer` variant.
The restart test passes on these heads (§3); what remains is the episode label itself
and the goal and strategy records that follow from it.

---

## 3. Two corrections to the invariant file

Both were found while running it against `37d122c8`; both are defects in the test,
not in any tree. They are fixed in `tests/test_false_success_invariant.py` on this
branch.

1. **The restart test was failing for the wrong reason.** `_sandbox()` called
   `root.mkdir()` without `exist_ok=True`, so the second engine in
   `test_skipped_work_is_not_retained_or_reused_after_restart` raised
   `FileExistsError` before it reached its assertion. On every tree — including
   `main` — that test was an xfail because of a setup error, not because the false
   knowledge survived a restart. With `exist_ok=True` it fails on `main` for the
   intended reason (`prefer guidance for never-executed resource 'README.md'`) and
   **passes on all three candidate heads**. The numbers in §2 and in report §1.4 for
   PR #29 and `851b650e` `9589780` were produced with the defective version; the
   table above supersedes them. On `main` the totals are unchanged (9 passed, 11
   xfailed), and every one of the 11 now fails on its intended assertion
   (verified with `--runxfail`).
2. **A negated mention was counted as a claim.** `_assert_no_success_knowledge()`
   tested for the substring `achievable`. On `37d122c8` the honest lesson "…do not
   treat as proven achievable" contains it, so a tree that had closed the gap was
   reported as still open. The check is now the regular expression
   `ACHIEVABLE_CLAIM` (`is/are/was/were [proven|still|now|already] achievable`).

---

## 4. What this changes in the consolidated report

| Report location | Statement | Status |
|---|---|---|
| §1.3, §1.4, §1.5 (GAP-2, "Closed by") | "`851b650e` blocks the goal but still mints high-confidence 'achievable' reflection, 0.675 belief and `prefer` guidance" | **True at `9589780`; false at `113b788`.** The knowledge layer for skipped work is closed on the current head |
| §1.4 | PR #29: 2 XPASS | **3 XPASS** with the corrected file (the restart test was passing for the wrong reason) |
| §1.5, GAP-2 | "retained across restart" was listed as an open part of the gap | On `main` it is real (verified with the corrected test). On all three candidate heads it is closed |
| §1.5, GAP-3 | "`851b650e` F03 closes both" | Still true at `113b788` |
| §1.1 | "Two fixes exist on two different branches. Each closes part of the chain; neither closes it." | **Superseded.** PR #30's head closes it for the denied→skipped scenario |
| §3.2 item 1, §3.7 step 3 | the redesign recommendation for a combined false-success fix, and the plan to build it as one pull request | **Superseded in part.** A candidate implementation now exists (commit `30f0dee` on PR #30) and has to be reviewed rather than commissioned. The report's own annotations say the same |

The report's other findings are unaffected by this addendum: the chain on `main`
(§1.2), GAP-1, GAP-4 and GAP-5 (open on every tree), the authorization-boundary
verification (§2.3, not re-run here), the suite counts (§3.6, measured at the old
heads), and the safety blockers (§3.8).

---

## 5. What this addendum does not establish

* **Only one scenario was re-run.** The denied→skipped chain and the 20 invariant
  tests. Not the round's twelve cases, not the partial-skip-with-success variants
  beyond those in the file, not the in-doubt mutation path, not any suite count on
  the new heads. PR #30's own §9 matrix (24 passed, 8 strict xfailed) and
  `37d122c8`'s case ledger are the other agents' evidence and were not re-derived
  here.
* **PR #30's new production code was not reviewed.** Commit `30f0dee` touches seven
  files in memory, cognition and planning. This addendum shows what it does to the
  scenario; it does not say whether the change is correct, complete, or safe. That is
  Agent 20's assignment ("audit findings against the latest candidate commits") and
  the central review's.
* **A green scenario is not a green system.** PR #30's own matrix lists open gates
  (`R21-C03` optional steps, `R21-C05` permission belief from a non-authorization
  failure, `R21-C07` structural verification, `R21-C11` legacy poisoned memory,
  `R21-C12` stale `avoid`). Three of them correspond to GAP-4, GAP-5 and the
  restart/legacy half of GAP-2 as this report states them.
* **No CI exists** on any branch (report §3.8, SB-4), so none of these results is
  enforced anywhere but in the run that produced it.

---

## 6. Evidence

| File | What |
|---|---|
| `evidence/false-success-probe-pr30-113b788.json` | probe output, PR #30 head `113b788` |
| `evidence/false-success-probe-pr29-2b20fc7.json` | probe output, PR #29 head `2b20fc7` |
| `evidence/false-success-probe-r21-79d2a67.json` | probe output, `arena/37d122c8-arion` head `79d2a67` |
| `evidence/invariant-pr30-851b650e-113b788.txt` | invariant file on PR #30 `113b788` (corrected version) |
| `evidence/invariant-pr29-9ec54f5d-2b20fc7.txt` | invariant file on PR #29 `2b20fc7` (corrected version) |
| `evidence/invariant-r21-37d122c8-79d2a67.txt` | invariant file on `37d122c8` `79d2a67` (corrected version) |
| `evidence/probe_false_success_chain.py` | the scenario (unchanged) |
| `evidence/false-success-probe-*.json` (three older files) | probe output at `main` `8e490ef`, PR #29 `8bdff5f`, `851b650e` `9589780` (unchanged) |

Commands:

```bash
# a tree under test, extracted without a worktree
git archive <ref> | tar -x -C /tmp/tree
# the scenario (from any directory; the tree supplies the package)
(cd /tmp && PYTHONPATH=/tmp/tree python3 \
  /home/user/Arion/docs/integration-review/evidence/probe_false_success_chain.py)
# the invariant file against that tree
cp tests/test_false_success_invariant.py /tmp/tree/tests/
(cd /tmp/tree && /home/user/Arion/.venv/bin/python -m pytest \
  tests/test_false_success_invariant.py -q -p no:cacheprovider -rX)
rm /tmp/tree/tests/test_false_success_invariant.py
```
