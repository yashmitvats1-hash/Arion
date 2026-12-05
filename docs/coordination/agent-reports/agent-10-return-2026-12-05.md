# Agent 10 — return to the coordinator (published response)

This is the agent's **response** for the 30-agent reliability operation,
published to the repository as required. The full adversarial review is
`docs/coordination/agent-reports/agent-10-outcome-contract-challenge.md`
(610 lines) in the same commit range on this branch.

---

## Identity

| Field | Value |
| --- | --- |
| Agent | 10 — independent outcome-contract challenger |
| Date/time | 2026-12-05 02:45 UTC |
| Branch | `arena/b976ac2b-arion` (status `active`, branched from `8e490ef`) |
| HEAD inspected | `1b1f69132bab1e97c041af22a7e88120a153a0ea` |
| Base SHA | `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` |
| Report commit | `2a1a9503054d3a486caca7da22773448cc704209` (review) + this file |
| Other trees | Agent 3 `f10fda7`; PR #30 `3309d2cc`; PR #31 `baa315b`; `main` `77dad38` |
| Production changes | **none** — review report only, per "no edits to `arion/state/**` or shared tests" |

## First synchronized return (the five items, restated)

1. **HEAD and branch inspected:** `1b1f69132bab1e97c041af22a7e88120a153a0ea` on
   `arena/b976ac2b-arion`; `main` `77dad38`; PR #30 `3309d2cc`; PR #31
   `baa315b`; Agent 3 `f10fda7`.
2. **Files/PRs/issues actually read:** `arion/state/models.py`,
   `arion/orchestration/engine.py`, `arion/memory/lifecycle.py`,
   `arion/cognition/progress.py`, `arion/capabilities/{registry,http}.py`,
   `tests/test_outcome_truth_cases.py`; Agent 3 `arion/state/outcomes.py`,
   `arion/memory/promotion.py`, `arion/state/models.py`; PR #30
   `arion/orchestration/engine.py`, `arion/cognition/progress.py`,
   `arion/capabilities/registry.py`, `tests/test_f03_skipped_work.py`,
   `docs/agent_reports/ARION_ROUND_3_MASTER_STATUS.md`; PR #31
   `arion/state/outcome.py`, `arion/capabilities/http.py`; issues #17–#20,
   #22–#24, #26 (titles) and PR heads #16, #25, #27–#31.
3. **Does the path exist at that SHA?** Yes — both completion call sites and
   the `completion_shortfall`/`step_earned_success`/`attempt_results`/
   `conflicted` contract are present at `1b1f691`. Agent 3's modules are **not**
   on `main`; they exist only at `f10fda7`. PR #30's head moved from `0b00b32`
   to the coordinator commit `3309d2cc`.
4. **First three probes:** (a) retry after a transient verification failure;
   (b) two verified reads of a changing resource; (c) skipped required work
   across two `run_goal` calls. All three were executed on the real engine, and
   a 17-timeline matrix was run against both contracts.
5. **Blockers:** none for this assignment. No CI exists (`0` workflows, `0`
   runs), so no CI evidence is claimed. The sandbox's token cannot push
   workflow files (pre-existing, Agent 27's issue), which does not affect this
   report.

## Findings (summary; severity in brackets)

| ID | Finding | State |
| --- | --- | --- |
| F1 | A retry whose second attempt passed verification is marked `conflicted`, so the step says `succeeded` and the task says "required work did not succeed" [high] | CONFIRMED on `1b1f691` |
| F2 | Two verified reads of a changing resource fail the task and are filed `unverifiable` [high] | CONFIRMED |
| F3 | `episode.verification.denied` lists every step named by any event, without a denial decision [medium] | CONFIRMED |
| F4 | `verification.readback` is emitted `success=True` when no read-back happened [medium] | CONFIRMED |
| F5 | Skipped required work leaves the goal `active`; each call creates another failed task [high] | CONFIRMED |
| F6 | PR #30 still marks a skipped-required task `COMPLETED` (its own test asserts it) [high] | CONFIRMED at `3309d2cc` |
| F7 | PR #31 infers `DENIED` from error wording ("not permitted") [high] | CONFIRMED at `baa315b` |
| F8 | A mutation with no declared verification is "verified" by shape alone (both trees) [medium] | CONFIRMED |
| F9 | Legacy `succeeded` rows with an absent `attempts` key are refused; absence and zero are indistinguishable [medium] | DESIGN |
| F10 | Agent 3's model cannot derive `IN_DOUBT` from a stale `RUNNING` row [medium] | DESIGN |
| F11 | Retained attempt evidence says `verified` for a result the contract calls unestablished [low] | CONFIRMED |
| F12 | A semantic registry default loses to an explicit shape-only policy: a 500 body completes a task [high] | CONFIRMED |
| F13 | `PlanStep(verification=None)` crashes plan persistence on both trees [medium] | CONFIRMED |
| F14 | `http_status_ok` is registry-accepted but unevaluable: a 200 response fails [high] | CONFIRMED |

## Evidence

- 17-timeline matrix, engine probes, and the exact command lines are in the
  full report, §Evidence (E1–E7). Probe scripts ran from `/tmp` against
  `git archive` extractions; no repository file was modified to obtain them.
- Full suite at `1b1f691`: **2162 collected = 2151 passed, 2 skipped,
  9 xfailed, 0 failed, exit 0** — green while F1–F5 and F12–F14 reproduce.
- PR #30 `tests/test_f03_skipped_work.py`: 18 passed (its line 244 asserts
  task statuses `["failed", "completed"]` for the skipped-work run).
- Independent re-measurement of two coordinator claims: R3-G04 (a10) and
  R3-G05 (a10) reproduce; the "PR #30 `ok=False`" rule does not exist at either
  PR #30 SHA — it is in PR #31.

## Risk

The two highest-impact items are F1/F2 (false failures that also suppress
positive memory for genuine success) and F5 (unbounded re-planning with no
terminal goal state). F12 is an F04-class false success and must not be lost
when the canonical base is assembled. None of these is a permission bypass;
F3 is an evidence-integrity defect, not a false permission belief today.

## Recommended action

Port Agent 3's `outcomes.py`/`promotion.py` semantics **with** the F10 patches;
keep the required-only, fail-closed, dispatch-required completion meaning;
restrict conflict detection to observations that passed verification and stop
treating a changing resource's two reads as a contradiction; filter denial
provenance by event kind; emit a read-back event only when one happened; make
registry semantic defaults outrank plan shape requests and make
`KNOWN_VERIFICATION_POLICIES` equal to what `_verify` evaluates; add PR #30's
goal-level `work_skipped` blocker while rejecting its task-level
"every step handled = COMPLETED"; do not port PR #31's classifier.

## Integration (for Agent 6)

Order: `arion/state/outcomes.py` + `arion/memory/promotion.py` →
`arion/state/models.py` → `arion/orchestration/engine.py` (both completion
sites, conflict logic, `ok` gate, read-back) → `arion/cognition/progress.py`
(`work_skipped` + stale clearing) → `arion/memory/lifecycle.py` (denial filter,
achievement/step outcomes) → `arion/capabilities/{registry,http}.py`.
PR #30's 13 regression files (367 tests) must run unchanged after the port;
this report does not waive them.

## Limitations

Row-level-only timelines: T8, T11/T12, T14. No new crash probe (the replay
claim rests on `unsettled_mutations` plus G06 evidence). Agent 3's full suite
was not run. PR #30 evaluated at `3309d2cc`; `0b00b32` was checked only for the
`ok`-gate claim. No CI; every number is a local run (Python 3.11.2,
pytest 9.2.0).

## Verdict

**NEEDS MORE EVIDENCE** on one point only — whether any stored row predates
`attempts` (F9). Everything else is decided: retain the completion predicate's
meaning, patch the conflict and read-back rules, reject the episode `denied`
bucket, retire this branch's contract as an implementation, retain Agent 3's
modules as the semantic reference with patches, port PR #30's goal rule and
semantic-default precedence, reject PR #30's task rule and PR #31's classifier.
