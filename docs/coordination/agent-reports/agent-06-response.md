# Agent 6 — published response (30-agent reliability operation)

**Agent:** 6 — sole production reliability implementation owner
**Published:** 2026-12-03 (sandbox clock) on branch `arena/37d122c8-arion`
**HEAD at publication:** `5c01e94` (previous published head `baa315b`)
**Main at publication:** `77dad38ed05e4992a471f86c205a626e96ab81a0` (unchanged)
**Full report:** `docs/coordination/agent-reports/agent-06-reliability-implementation.md`

This file is the GitHub-published form of the Agent 6 reply: the initial
synchronized return, the investigation results, and the blockers. It is
appended to, never rewritten — corrections go in new dated sections.

---

## 1. Repository / HEAD confirmation

| Item | Value |
| --- | --- |
| Branch | `arena/37d122c8-arion` (PR #31, draft, `pr_open`) |
| HEAD at start of round | `baa315b` |
| HEAD now | `5c01e94` |
| `origin/main` | `77dad38` (unchanged) |
| Work-order file read | `coordination/30-agent-work-orders-2026-12-05` @ `621d3e6`, `docs/coordination/30-agent-work-orders-2026-12-05.md` |
| Environment | CPython 3.11.2, pytest 9.2.0, Linux sandbox |
| CI | **none exists** for any SHA (`gh run list` empty) — every result below is local |

**Checkout repair (recorded, not hidden).** The sandbox working tree arrived
stale: HEAD `8e490ef` with 47 dirty files. I verified the dirty tree was a
strict subset of the published branch (no deleted or modified-unique paths),
kept it as stash `ddd93d8` for safety, and reset to
`origin/arena/37d122c8-arion`. No work was discarded.

**SHAs moved since the work-order pin:** PR #30 head is `0b00b32` (pin says
`3309d2c`); PR #29 head is `39ade73`; PR #31 was `baa315b`.

**Code paths confirmed present at the inspected SHA:** `arion/state/outcome.py`,
`arion/memory/lifecycle.py`, `arion/orchestration/engine.py`,
`arion/cognition/goals.py`, the issue-#18 gate harness
(`scripts/audit_issue18_repro.py`, `tests/test_issue18_audit_regressions.py`),
and the round-3 regression suites.

## 2. Files/PRs/issues actually read

`arion/state/outcome.py`, `arion/memory/lifecycle.py`, `arion/memory/guidance.py`,
`arion/orchestration/engine.py` (`_finalize_task_outcome`, `_verify`,
`_execute_attempts`, `_recover_interrupted_steps`, `_run_goal_owned`,
`_block_on_*`), `arion/cognition/goals.py` (`recheck_blockers`, `set_blocked`),
`arion/state/store.py` (recovery/terminal-immutability), `scripts/audit_issue18_repro.py`,
`tests/test_issue18_audit_regressions.py`, `tests/test_outcome_truth_round2_2.py`,
`tests/test_redteam_outcome_chains.py`, `tests/test_r22_c08_interrupted_steps.py`,
`tests/test_memory_legacy_revalidation.py`.

PRs inspected read-only via `gh pr view` / `gh pr diff`: #30, #29, #28, #27, #25,
#16, #31. Issues: #18, #22–#26. No branch other than mine was checked out,
modified, merged or force-pushed.

## 3. First three investigation targets (all executed)

1. **R3-G03 — is denial provable?** Confirmed broken: DENIED was inferred from
   `step.error` wording. Reproduced at `baa315b` with
   `scripts/probe_r3_g03_denial_provenance.py` → exit 1, `outcome=denied`,
   `episode=denied`, `denied=[0]`, category `authorization`, **zero**
   authorization events. Fixed: denial requires a step-correlated
   `permission.denied`/`approval.denied`/`goal.approval.denied` event; the text
   heuristic is deleted. Same probe now exit 0 (`failed`, `denied=[]`,
   `execution`).
2. **R3-G04 — does refused work terminate?** Confirmed broken: a refused goal
   stayed `active` and 5 `run_goal` calls created 5 failed tasks. Fixed: a
   DENIED or SKIPPED-required task blocks the goal durably
   (`authorization_denied` / `required_work_not_executed`); 5 calls → 1 task,
   survives restart. Ordinary FAILED tasks still replan (positive control).
3. **R3-G06 / R22-C08 — crash replay.** Already closed at `5374eb9`; while
   auditing it I found the F10 gate XPASSing for the wrong reason (crash child
   died on `ModuleNotFoundError`), fixed the harness, then the defect
   reproduced and was fixed: `BASEA` once, task `failed`, 1 recovery record.

## 4. Results on the published SHA

```
python3 -m pytest
2268 passed, 2 skipped, 9 xfailed in 217.44s   (exit 0)
```

New permanent ordinary tests: `tests/test_r3_g03_denial_provenance.py` (5),
`tests/test_r3_g04_goal_terminal_on_refused_work.py` (4);
`scripts/probe_r3_g03_denial_provenance.py` reproduces before/after.
Two existing tests updated for the new durable `blocked` terminal state with
their authorization invariants unchanged.

## 5. Blockers (reported, not worked around)

1. **Canonical base not established.** My order requires building on PR #30
   rebased onto current main and porting Agent 3's `outcomes.py`/`promotion.py`.
   PR #30 is `CONFLICTING` (94 files, 48 commits) and was not rebased or
   executed here. PR #31 remains a self-contained candidate; Agent 1 owns the
   sequencing decision.
2. **Vocabulary collision with PR #30**: its `work_skipped` goal rule versus my
   two evidence-keyed blockers — same intent, not identical. One must be chosen
   before both land.
3. **Two intentional protocol breaks need reviewer sign-off**: the text-denial
   heuristic is gone, and refused work now leaves a goal `blocked` instead of
   `active` (callers that looped on `run_goal` will now stop).
4. **No CI and no independent review.** Nothing here is PASS or release-ready;
   Agent 28 must judge an exact SHA that has actually run in CI.

## 6. Verdict

**PORT AS REQUIREMENT** — R3-G03, R3-G04, R22-C08/R3-G06, R21-C07, R21-C11/C12.
**NEEDS MORE EVIDENCE** — the final canonical base SHA, which cannot be
produced without Agent 1's integration decision and a real CI run.

## 7. Round 2 on the canonical candidate (2026-12-05)

A rebased candidate now exists: PR #30 (`97d94d2`, `CONFLICTING`) replayed onto
main `77dad38` with `git rebase --onto 77dad38 8e490ef` → **49 commits, 1
dropped, 0 conflicts**, commit `293b9b7`, tree `22121b0`. It is published on
this branch as `0464924` / `37effda`; the branch name
`candidate/reliability-2026-12-05` still does not exist on origin — see §1 of
`agent-evidence/agent-06/candidate-validation-round2.md`.

Validating it changed two of my earlier statements:

* **R3-G03 is not reproduced on the candidate** (no denial event, no wording
  heuristic) — the arena fix was needed, the candidate does not carry the
  defect.
* **R3-G04 IS reproduced on the candidate** and the fix is now in the tree, in
  the candidate's own vocabulary (`work_skipped` + `goal.work_skipped`), with
  bounded terminality (one retry, then the goal blocks). R3-G01's strict xfail
  is now an ordinary passing gate.

Suite: 2663 passed, 2 skipped, 13 xfailed, exit 0. Nine tests changed
expectation; every change moves away from "success" (table in §5 of the
evidence file). Still blocked on: the canonical branch name, CI, Agent 28, and
a real `required` flag on `PlanStep` before optional work can be modelled.
