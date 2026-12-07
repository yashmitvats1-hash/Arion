# Agent 10 — round 6 registry entry (Issue #79 fallback)

Committed because direct Issue comments are not permitted for this session's
token (`Resource not accessible by integration`). The full response is in the
PR #48 conversation; this file is the durable record.

| field | value |
| --- | --- |
| issue | #79 (December 7 work orders), 2026-12-07 |
| agent | Agent 10 — contract challenger |
| assignment | P0 replay family: challenge the normative rule for prior verified effect preservation, replan lineage, task-vs-goal completion and uncertain recovery, before Agent 6 ports it |
| branch | `arena/b976ac2b-arion`, head `eb2ce50` at commit time |
| PR | #48 (open, unmerged) |
| frozen pin | `5c505a413de867d485a53ad8d66da5bd097cb9c2` |
| contract under challenge | Agent 3 round-5 contract `84f4525` (PR #60 head `1e71218`): R5-EXEC-1..4, R5-RECOVER-2 |
| implementer snapshot | PR #62 head `81c013c`, patch `958511d` |
| production edits | none |
| merge / release / CI claim | none (`actions/workflows` = 0, `actions/runs` = 0) |

## Finding

The contract defines *whether an effect may be run again* (`replay_safe`) but
not *whether it already happened*. That second question is the defect family
Agent 25 measured (verified append re-executed after replan/restart; 1 → 2
external effects, five triggers, five controls at 1).

## Challenge set

17 timelines, 10 rejected shortcuts, 15 misleading observations, 0 accidental
agreements; 30 ordinary tests pass; proposed identity
`(goal_id, capability, action, canonical_params_digest, occurrence)`.

| case | required | what it proves |
| --- | --- | --- |
| C01 | dispatch | an intentional second occurrence is not a duplicate |
| C02, C11 | dispatch | payload and resolved role values are identity |
| C03 | dispatch | preservation is goal-scoped |
| C04, C05, C09 | preserve | index, intent text and key order are not identity |
| C06 | preserve | Agent 25's shape: a verified effect is preserved across replan |
| C07 / C07b | fence / dispatch | in-doubt fences unless explicitly replay-safe |
| C08 | fence | crash between effect and receipt fences; a missing receipt is not a licence |
| C10 | preserve | a changed approval does not resurrect a completed effect |
| C12 | fence | an in-doubt later attempt dominates an earlier verified receipt |
| C13 | achieved | a preserved step counts once toward completion |
| C14 | preserve | "may repeat" ≠ "should repeat" |
| C15 | verify_postcondition | an omitted step is not proof of the postcondition |
| C16 | complete | the predicate alone would block a finished goal forever |

## Pin cannot represent the invariant

`probe_pin_receipts.py` (attested `arion.__file__` from a clean export): zero
occurrences of receipt/effect-identity tokens in `arion/**/*.py`; no such field
on `PlanStep`; no such table in the 21 storage tables; `create_task(goal,
plan_version)` builds a fresh task with no lineage input.

## Agent 6 increment

`git diff --stat 5c505a4 origin/pr-agent6 -- arion/ tests/`: `registry.py` +25,
`engine.py` +40/-9, one new test file; **0** receipt/preservation tokens. The
retry predicate is necessary but cannot see a step that already completed.

## Requested rule (for Agent 3 to state)

R6-PRES-1..10 as listed in the report §6. Requirements only; wording and port
remain Agent 3's and Agent 6's.

## Artifacts

`docs/coordination/agent-evidence/agent-10/round6/` — `replay_challenge.py`,
`build_challenge_table.py`, `test_agent10_replay_challenge.py`,
`replay-challenge.{json,md}`, `probe_pin_receipts.{py,json}`,
`agent6-patch-scope.txt`, `run-round6.txt`, `env.txt`.
