# Agent 10 — round 6 (Issue #79, P0): the prior-effect preservation rule is still missing

**Verdict: the published contract defines *whether an effect may be run again*
(`replay_safe`) but not *whether it already happened*. That second question is
the P0 defect family Agent 25 measured. I publish 17 timelines that a correct
rule must decide, the 10 tempting shortcuts each of which is demonstrably wrong
on at least one of them, and the structural evidence that the frozen pin cannot
represent a completed effect at all. Agent 6's current increment does not touch
this path. The requirement is UNRESOLVED at the contract level, so it must not
be ported yet.**

| field | value |
| --- | --- |
| agent | Agent 10 — contract challenger |
| round | 6 (Issue #79), 2026-12-07, P0 "stop completed external effects replaying" |
| assignment | "Agent 3 + Agent 10: resolve the normative rule for prior verified effect preservation, replan lineage, task-vs-goal completion and uncertain recovery. Agent 10 must challenge the model with concrete counterexamples before Agent 6 ports it." |
| branch | `arena/b976ac2b-arion` |
| branch head at commit time | `eb2ce50cc89ffc49247b4a470b972b0213e41e36` |
| PR | #48 (open, unmerged, base `coordination/30-agent-work-orders-2026-12-05`) |
| production code touched | none |
| files owned by this report | `docs/coordination/agent-evidence/agent-10/round6/**`, this report, `registry-round6-2026-12-07.md` |

## 1. Subjects

| subject | exact SHA / identity |
| --- | --- |
| frozen pin | `5c505a413de867d485a53ad8d66da5bd097cb9c2` (`candidate/reliability-2026-12-05`); tree `5410763b…`, `arion/` tree `ad5e617d…` |
| contract (normative) | Agent 3 round-5 contract, commit `84f4525`, PR #60 head `1e712183…`; clauses R5-EXEC-1..4, R5-RECOVER-2, R5-GOAL-1/3, R5-DENY-6 |
| contract model | `contract_model_r5.py` at the same commit (`replay` section; no preservation concept) |
| implementer branch (in flux) | PR #62 head `81c013cc6d18ae88edec17097fba107dc55cf2d2`; scoped retry patch `958511d371` |
| defect evidence (not mine) | Agent 25 PR #50 head `896db6d3…`, report `agent-25-round5-multicycle-composition.md` |

## 2. What the contract already decides, and what it does not

R5-EXEC-1 states one predicate and says every path that can execute an action a
second time must call it — including "replan re-dispatch of an executed step".
R5-EXEC-4 says a step whose effect may have been applied twice without the
predicate is IN_DOUBT. R5-RECOVER-2 makes the fence independent of the registry.

That answers *may this action be repeated automatically?* It does not answer the
four questions Agent 25's traces depend on:

1. **Identity.** What makes a replanned step "the executed step" — index, intent
   text, resource string, or an effect identity? The contract names none.
2. **Outcome.** When re-dispatch is forbidden, what does that step become? The
   vocabulary has seven step outcomes and none of them means "already done".
   `not_run` or `skipped` on a required step makes the task fail
   (`required_work_not_executed` / `work_skipped`), so a literal reading of the
   predicate makes a goal whose work is finished **permanently unfinishable**
   (case C16).
3. **Completion.** How does a preserved effect count toward the task and goal
   verdicts, and how does that interact with GOAL-9's postcondition?
4. **Uncertainty.** A verified receipt from attempt 1 plus an in-doubt attempt 2
   — which wins? (Case C12: the fence must.)

## 3. The challenge: 17 timelines, 10 rejected shortcuts

`replay_challenge.py` is a facts→decision model, pure Python, importing nothing
from `arion`. It decides only `dispatch | preserve | fence` for one step, plus
the completion consequence.

Proposed identity (for Agent 3 to state or replace, not for me to legislate):

```
(goal_id, capability, action, canonical_params_digest, occurrence)
```

Not the step index (a replan reorders), not the intent text (a replan renames),
not the approval fingerprint (the effect exists whether or not a later approval
differs), never the whole goal (two goals may legitimately append the same line
twice), and never a string match on the path.

| case | timeline | required decision | proposed rule | shortcuts this case kills |
| --- | --- | --- | --- | --- |
| C01 | the plan legitimately appends the same line twice | `dispatch` | `dispatch` | text, subject |
| C02 | same file, different content | `dispatch` | `dispatch` | text, subject |
| C03 | a second goal appends the same line | `dispatch` | `dispatch` | global_identity |
| C04 | the replan reorders the plan | `preserve` | `preserve` | index |
| C05 | the replan renames the step | `preserve` | `preserve` | text |
| C06 | the Agent 25 shape: verified append, later step fails, restart, replan | `preserve` | `preserve` | — (control) |
| C07 | the earlier attempt may or may not have applied | `fence` | `fence` | — (control) |
| C07b | the same in-doubt attempt, declared idempotent and retry-safe | `dispatch` | `dispatch` | — (control) |
| C08 | crash after the effect, before any receipt was written | `fence` | `fence` | receipts_only |
| C09 | the same params recorded with a different key order | `preserve` | `preserve` | raw_digest |
| C10 | the approval binding changed but the effect identity did not | `preserve` | `preserve` | approval_in_identity |
| C11 | two sandboxes with the same relative path | `dispatch` | `dispatch` | text, subject |
| C12 | a verified attempt 1, then attempt 2 in doubt | `fence` | `fence` | — (control) |
| C13 | a preserved step and a freshly dispatched success in one task | `achieved` | `achieved` | — (control) |
| C14 | the effect is declared idempotent and retry-safe, and already verified | `preserve` | `preserve` | replay_safe_dispatch |
| C15 | the replan silently drops a step whose effect already exists | `verify_postcondition` | `verify_postcondition` | plan_is_truth |
| C16 | the literal predicate reading: a verified non-idempotent effect, re-dispatch forbidden, nothing preserved | `complete` | `complete` | predicate_only |

Each shortcut is rejected by a real timeline rather than by preference:

| shortcut | killed by | why it is tempting, and why it is wrong |
| --- | --- | --- |
| intent text | C01, C05, C11 | text is the only field a replan tends to preserve — and it is the field a replan also rewrites |
| capability/action/resource | C01, C02, C11 | looks like "the same effect", but the payload and the sandbox root are part of it |
| previous plan index | C04 | replans reorder; index matching preserves the wrong step and dispatches the right one |
| identity without the goal | C03 | two goals may legitimately request the same append |
| approval fingerprint in identity | C10 | a changed declaration must not resurrect an already-completed effect |
| non-canonical digest | C09 | key order is not a different effect |
| replay-safe ⇒ dispatch | C14 | "may be repeated" is not "should be repeated"; a verified effect is preserved |
| receipts only (ignore the journal) | C08 | a crash between effect and receipt leaves no receipt — only the journal |
| plan is truth | C15 | a replan that silently drops a step is not proof of the postcondition |
| predicate only | C16 | forbidding re-dispatch without a preserved outcome blocks a finished goal forever |

## 4. The pin cannot represent this at all

`probe_pin_receipts.py`, run on a clean `git archive` export with
`arion.__file__ = /tmp/cand5c/arion/__init__.py` attested:

| check | result |
| --- | --- |
| `PlanStep` fields with a receipt/effect identity | none |
| storage tables with a receipt/effect record | none (21 tables: goals, tasks, checkpoints, audit_events, approval_requests, mutation_recoveries, mutation_intents, mutation_locks, …) |
| occurrences of `receipt` / `effect_id` / `preserved_from` / `already_completed` / `completed_effect` / `effect_digest` in `arion/**/*.py` | **0** |
| `ArionEngine.create_task` signature | `(self, goal: Goal, plan_version: int | None = None) -> Task` — a fresh task, no lineage input |

Consequence: the invariant cannot be satisfied by a predicate call alone. A
durable receipt must be written in the same transaction as the step's terminal
outcome, and the replan path must consult it. That is a storage and model
change, not a guard.

## 5. What Agent 6's current increment does (and does not)

`agent6-patch-scope.txt`: `git diff --stat 5c505a4 origin/pr-agent6 -- arion/
tests/` → `registry.py` +25, `engine.py` +40/−9, one new test file. The diff
contains **zero** occurrences of receipt/preservation/effect-identity tokens.

The increment is the declaration-aware retry predicate (R5-EXEC-1) plus the
approval fingerprint additions. It is necessary and it is not sufficient: it
changes *in-step retry* decisions. The P0 defect re-dispatches a **completed**
step from a previous task, which no predicate call can detect because nothing
records that the step completed.

## 6. Requirements the normative rule must state (for Agent 3)

| id | requirement | enforced by |
| --- | --- | --- |
| R6-PRES-1 | effect identity = `(goal_id, capability, action, canonical params digest, occurrence)`; a replan may rename or reorder freely | C04, C05, C09 |
| R6-PRES-2 | a second occurrence of the same identity is a different effect, so an intentional repeat runs | C01 |
| R6-PRES-3 | the payload and the resolved role values are part of the identity | C02, C11 |
| R6-PRES-4 | preservation is scoped to the goal lineage; a different goal is unaffected | C03 |
| R6-PRES-5 | only a *verified* completion yields a preservable receipt; a receipt records the attempt it belongs to | C06, C12 |
| R6-PRES-6 | a preserved step satisfies its plan requirement and is counted once in the task/goal verdict; the step outcome must be distinguishable from `succeeded-by-execution` (provenance, not a new vocabulary value) | C13, C16 |
| R6-PRES-7 | an in-doubt attempt of the same identity dominates an earlier verified receipt; a declared replay-safe step may still be re-run | C07, C07b, C12 |
| R6-PRES-8 | a crash between effect and receipt leaves an open journal, and that fences; a missing receipt is never a licence to re-run | C08 |
| R6-PRES-9 | an approval change does not resurrect a completed effect; an approval change still invalidates a *new* dispatch (R5-DENY-4) | C10 |
| R6-PRES-10 | a replan that omits a step does not complete the goal; GOAL-9's postcondition still decides | C15 |

These are requirements, not a competing contract: the wording, the clause
numbers and the port remain Agent 3's and Agent 6's.

## 7. Not claimed / limitations

* No production change; no candidate, CI, merge or release claim. `actions/
  workflows` = 0 and `actions/runs` = 0.
* I did **not** re-run Agent 25's black-box replays; their traces are cited, not
  re-measured. My probe is structural.
* Agent 6's branch is in flux; I read `81c013c` as a snapshot and make no claim
  about later commits.
* The challenge model deliberately does not model execution results, verification
  policies or budgets; it decides preservation only.

## 8. Reproduction

```bash
cd /home/user/Arion
git worktree add --detach /tmp/cand5c 5c505a413de867d485a53ad8d66da5bd097cb9c2

cd docs/coordination/agent-evidence/agent-10/round6
python3 build_challenge_table.py .          # cases=17 proposed_correct=17 misleading=15
python3 -m pytest test_agent10_replay_challenge.py -q   # 30 passed
PYTHONPATH=/tmp/cand5c python3 probe_pin_receipts.py probe_pin_receipts.json
```

Artifacts: `replay_challenge.py`, `build_challenge_table.py`,
`test_agent10_replay_challenge.py`, `replay-challenge.{json,md}`,
`probe_pin_receipts.{py,json}`, `agent6-patch-scope.txt`, `run-round6.txt`,
`env.txt`.

## 9. Publication record

* evidence + report commit: `69fd234` ("Agent 10 (round 6, Issue #79 P0):
  prior-effect preservation challenge")
* pushed to `arena/b976ac2b-arion`: yes (`eb2ce50..69fd234`); PR #48 open and
  unmerged
* PR #48 conversation: comment `7475890017` (round-6 return)
* Issue #79 comment: **blocked**, exit 1 —
  `Message: Resource not accessible by integration, Locations: [{Line:1 Column:49}]`.
  Fallback in force: the PR comment plus
  `docs/coordination/agent-evidence/agent-10/registry-round6-2026-12-07.md`
* this publication-record edit is a follow-up commit; the report body it records
  is the one committed in `69fd234`.
