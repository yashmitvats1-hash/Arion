# Agent 10 — round 4: the 27-row challenge re-run against the normative contract

**Verdict: the round-2 challenge is answered for 27 of 27 rows. The contract is
internally consistent and reproduces its own tables byte-for-byte; 9 rows
remain UNRESOLVED because the contract's fact set has no field for them. No
PASS verdict is claimed for any release gate — the canonical candidate does not
exist yet, so no candidate was tested.**

| field | value |
| --- | --- |
| agent | Agent 10 — contract challenger |
| issue | #61 (round 4 of the 30-agent reliability operation), 2026-12-05 |
| assignment | re-run the 27-row challenge against the *normative* contract at PR #60, re-test C1–C9, add the six counterexample families, publish resolved/unresolved table + independent tests only |
| branch | `arena/b976ac2b-arion` |
| branch head at time of writing | `bdf47f150f96762bd515564255e28c064eaaadd1` |
| base | `main` `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` (main tip `77dad38ed05e4992a471f86c205a626e96ab81a0`) |
| pull request | #48 (open, unmerged, base `coordination/30-agent-work-orders-2026-12-05`) |
| production code touched | none |
| files owned by this report | `docs/coordination/agent-evidence/agent-10/round4/**`, this report |

## 1. Subject under test

| item | value |
| --- | --- |
| Agent 3 report commit | `e8aefe4af5189c13c68242447e12accab02fde33` |
| PR #60 head at time of writing | `85ac43aa51b0c7ebdb06c231f6455580b858a141` |
| `contract_model.py` sha256 | `55acc7295a4949cc7047df42876843d90ac9d862217217eb04a892ad7b2b853a` |
| model identical at report commit and PR head? | yes — `git diff --stat e8aefe4 85ac43a -- docs/coordination/agent-evidence/agent-03` lists three files, none of them `contract_model.py` |
| documents read | `agent-03-outcome-memory-promotion-contract.md` (V-AUTH/EXEC/R-REQ/DENY/POL/DISPATCH/IN-DOUBT/TASK/GOAL/MEM/EVT), `agent-03-normative-contract-decision-table-2026-12-05.md` (§3–§17) |

The subject is the *contract*, not an implementation. Nothing in this round
imports `arion`; `test_agent10_r4_model_imports_nothing_from_arion` asserts it.

## 2. Independent reproduction of Agent 3's own claims

All three claims below were re-executed by me from a fresh `git archive` of
`e8aefe4`; raw output is committed as `agent3-selfcheck.txt` and
`agent3-conformance.txt`.

| claim (Agent 3, PR #60) | my command | result | reproduced? |
| --- | --- | --- | --- |
| `test_contract_model.py` → 27 passed | `python -m pytest test_contract_model.py -q` | `27 passed in 0.02s`, exit 0 | yes |
| `contract_model.py` → `decision=112 step=11 bounded=12 postcondition=6 correction=9` | `python3 contract_model.py /tmp/a3r4/out` | exact same line, exit 0 | yes |
| regenerated decision table = committed table | `diff /tmp/a3r4/out/decision_table.{md,json}` | `decision_table.md: identical`, `decision_table.json: identical` | yes |
| `conformance_reference.py` → exit 0, `step 14/32`, `task 99/112`, `fence 3/4`, `memory 2/6` | worktree `f10fda7`, `python …/conformance_reference.py` | `step 14/32 agree, 18 gaps, 2 n/a \| task 99/112 \| fence 3/4 \| memory 2/6 agree, 4 gaps, 1 n/a`, exit 0 | yes |

The last row is a conformance run of the *contract model* against Agent 3's own
round-2 reference implementation at `f10fda7` — it is not a candidate test and I
do not read it as one.

## 3. Method

`build_round4_table.py` maps each timeline onto `contract_model.StepFacts` and
reads the decision surface a caller consumes: `step_outcome`, `task_verdict`,
`task_terminal`, `goal_decision`, `episode_label`, `memory_decisions`,
`subject_claims`, `active_view`. 48 rows:

* **R01–R27** — the round-2 rows, unchanged in identity and in the state they
  require. They are judged against the Issue #61 release blockers, not against
  Agent 3's own decision table, so a row cannot pass merely by agreeing with the
  subject.
* **N01–N21** — the six new counterexample families requested by Issue #61
  (external goal postconditions, stale attempts, optional denial,
  resource-retargeted approvals, conflicting observations, recovery fencing)
  plus controls for V-AUTH-3/4 and MEM-5.
* **P01–P06** — indistinguishability probes: two different timelines that
  produce the *same* `StepFacts`. A probe reports whether the decisions are
  identical at the step level and at the downstream level
  (task/goal/episode/memory/claims).

Verdicts: `RESOLVED` = the contract decides as the requirement demands;
`UNRESOLVED` = the requirement cannot be expressed in the contract's fact set
(or two defensible labels collide). No row is scored `NOT EVALUABLE`; the
canonical-candidate question is separate and is addressed in §9.

## 4. Result

| bucket | count |
| --- | --- |
| rows | 48 |
| RESOLVED | 39 |
| UNRESOLVED | 9 |
| contradictions between contract and requirement | **0** |
| round-2 rows resolved | **27 / 27** (round 2: 15 PASS / 12 FAIL) |
| probes whose downstream decisions collapse | 6 / 6 |
| tests | `43 passed, 9 xfailed, 0 failed, 0 skipped` (52 collected), exit 0 |

The 9 xfailed rows are the unresolved gaps and are **not** passes; each is a
strict xfail, so the suite turns red the day the contract is fixed and the row
must be re-classified. The 12 round-2 failures (R10–R15, R20–R22, R25–R27) are
all resolved by clauses EXEC-1..3, V-AUTH-5, OBS-1, GOAL-9 and IN-DOUBT-1.

## 5. The 27-row re-run

| row | timeline | focus | verdict |
| --- | --- | --- | --- |
| R01 | required step executed and verified | task/goal truth | RESOLVED |
| R02 | required verified success + optional failure | optional work | RESOLVED |
| R03 | required verified success + optional skip | optional work | RESOLVED |
| R04 | required skipped | goal terminality | RESOLVED |
| R05 | required failed | task/goal truth | RESOLVED |
| R06 | required denied (step-correlated refusal) | denial provenance | RESOLVED |
| R07 | error text 'not permitted', no decision event | denial provenance | RESOLVED |
| R08 | success row with no verification policy | verification authority | RESOLVED |
| R09 | FAILED row, mutation attempted, never settled | stale attempts | RESOLVED |
| R10 | RUNNING row, mutation attempted, never settled | stale attempts | RESOLVED |
| R11 | RUNNING row, mutation applied but nothing settled it | stale attempts | RESOLVED |
| R12 | SKIPPED required row carrying a stale outcome='succeeded' | stale attempts | RESOLVED |
| R13 | FAILED row carrying a stale outcome='succeeded' | stale attempts | RESOLVED |
| R14 | SUCCEEDED label with zero attempts and no execution record | task/goal truth | RESOLVED |
| R15 | two verified reads of one resource disagree | conflicting observations | RESOLVED |
| R26 | SUCCEEDED label, zero attempts, result present | task/goal truth | RESOLVED |
| R27 | SUCCEEDED label with NO result and no verification evidence | task/goal truth | RESOLVED |
| R16 | attempt 1 fails verification, attempt 2 verifies | retries | RESOLVED |
| R17 | attempt 1 verifies, attempt 2 fails | retries | RESOLVED |
| R18 | one required succeeded, another required failed | partial achievement | RESOLVED |
| R19 | plan declares no required work | partial achievement | RESOLVED |
| R20 | legacy episode: statuses succeeded, no verification data | memory truth | RESOLVED |
| R21 | poisoned episode: outcome failed, stored achievement 'achieved' | memory truth | RESOLVED |
| R22 | goal 'read notes.txt'; the verified step targeted other.txt | external goal postcondition | RESOLVED |
| R23 | http.get 200 with declared http_status_ok | http verification | RESOLVED |
| R24 | http.get 500 under a plan-requested shape policy | http verification | RESOLVED |
| R25 | recovery: mutation attempted, capability no longer registered | recovery fencing | RESOLVED |
| N01 | achieved task, external postcondition unsatisfied | external goal postcondition | RESOLVED |
| N02 | postcondition satisfied but required work failed | external goal postcondition | RESOLVED |
| N03 | attempt 2 produced no verification; attempt 1's verdict is reused | stale attempts | UNRESOLVED |
| N04 | attempt 2 produced no result; attempt 1's result is reused | stale attempts | UNRESOLVED |
| N05 | required verified success + optional DENIED step | optional denial | UNRESOLVED |
| N06 | approval granted for resource A, step retargeted to B | resource-retargeted approval | UNRESOLVED |
| N07 | required verified success + optional step with conflicting observations | conflicting observations | UNRESOLVED |
| N08 | running step, capability explicitly declared replay-safe | recovery fencing | RESOLVED |
| N09 | required in-doubt step and a required denied step in one task | recovery fencing | UNRESOLVED |
| N10 | persisted label 'denied' on a step that was never authorized away | denial provenance | RESOLVED |
| N11 | schema_keys policy with an empty keys list, and an unknown policy | verification authority | RESOLVED |
| N12 | http_status_ok observation whose status is the bool true | http verification | UNRESOLVED |
| N13 | repeated run_goal after required failure, budget exhausted | goal terminality | RESOLVED |
| N14 | task with an open recovery fence is published as failed | recovery fencing | UNRESOLVED |
| N15 | optional step waiting for an approval that was never granted | optional denial | UNRESOLVED |
| N16 | older avoid, newer verified success | memory truth | RESOLVED |
| N17 | denial after a verified success | memory truth | RESOLVED |
| N18 | equal timestamps, avoid then prefer | memory truth | RESOLVED |
| N19 | achieved task, postcondition still unknown on every repeat | external goal postcondition | RESOLVED |
| N20 | mutating step whose verification policy is not author-declared | verification authority | RESOLVED |
| N21 | verification authority taken from a historical default | verification authority | RESOLVED |

Every row of the round-2 table is now decided as the requirement demands. The
three rows worth naming:

* **R12/R13/R14** (stale `PlanStep.outcome`): the label is a cache that can only
  take away (V-AUTH-5). `skipped`+`succeeded` stays `skipped`, `failed`+`succeeded`
  stays `failed`, `succeeded` with zero attempts is `not_run`. `label_conflict`
  is raised in all three, which is the integrity signal round 2 asked for.
* **R20/R21** (legacy and poisoned episodes): the model never reads
  `Episode.achievement` or `PlanStep.outcome` as evidence, so no positive claim
  is made from unverified history.
* **R25** (recovery with an unregistered capability): `explicitly_replay_safe=None`
  yields `in_doubt` + `recovery_required` + no positive or negative claim. The
  fail-closed direction round 2 asked for is present.

## 6. C1–C9 disposition

| challenge | contract clause | evidence rows | verdict | residual |
| --- | --- | --- | --- | --- |
| C1 persisted label creates success | V-AUTH-5, V-AUTH-5b/c/d | R12, R13, R14, N10 | **RESOLVED** | label integrity is reported (`label_conflicts`) but nothing enforces a repair; that is an implementation duty |
| C2 success without an execution record / result | EXEC-1, EXEC-2, EXEC-3 | R14, R26, R27, R20 | **RESOLVED** | the facts have no attempt identity (see C2-residual below) |
| C3 labels are not evidence for memory | MEM-1, MEM-2 | R20, R21, N16–N18 | **RESOLVED** | legacy episodes still need a producer that supplies `None` rather than a label |
| C4 goal judged by task status | GOAL-9 | R22, N01, N02, N19 | **RESOLVED (interface)** | the postcondition producer is a deliverable of Agent 30 / Agent 6; `unknown` keeps the goal active indefinitely, which is honest but unbounded |
| C5 conflicting observations | OBS-1…OBS-4 | R15, N07, P05 | **UNRESOLVED (partial)** | required conflict → `unverifiable`; an *optional* conflict disappears downstream |
| C6 in-doubt mutation not fenced | IN-DOUBT-1, IN-DOUBT-3, DISPATCH-2 | R09, R10, R11, N08, N09, N14 | **UNRESOLVED (partial)** | fencing holds for decisions and claims; it does not hold for the durable labels (§7.6) |
| C7 unknown capability treated as replay-safe | DISPATCH-3, DISPATCH-4 | R25, N08 | **RESOLVED** | "persist the fence before effects" is an ordering property the fact set cannot express |
| C8 memory promotion from labels | MEM-3/4/5/6/10 | R19, R20, R21, N16, N17, N18 | **RESOLVED** | `active_view` keeps two slots and lets a later verified success clear a denial; equal timestamps resolve deterministically |
| C9 CI/gate truth | — | — | **NOT EVALUABLE** | no GitHub Actions run exists for any candidate; no CI claim is made |

**C2 residual (new this round).** EXEC-1..3 require a "step- and
attempt-correlated" verification verdict, but `StepFacts` carries a single
`verification_passed` bool and a single `result_present` bool with no attempt
identity. Two different timelines — *attempt 1 verified, attempt 2 verified
nothing* and *attempt 1 failed, attempt 2 verified* — are the same fact object
and receive the same `succeeded` decision (probes P01, P02; rows N03, N04). The
contract is only as strong as its producer here; the fix is a fact, not a rule:
`result_attempt` / `verification_attempt` (or one `last_attempt_settled` fact)
must be added and EXEC-1..3 restated over it.

## 7. The six counterexample families

### 7.1 External goal postconditions — resolved as an interface, producer outstanding

`goal_decision(..., postcondition=...)` never completes a goal because a task
completed. Achieved + `unsatisfied` → `postcondition_unsatisfied`, replan then
`blocked` at the budget (N01); a satisfied postcondition cannot rescue failed
required work (N02); achieved + `unknown` → `verify_postcondition`/`active` with
`new_task_on_repeat=False` at any budget (N19). `R22` (goal says `notes.txt`,
verified step touched `other.txt`) is not completable once the producer reports
`unsatisfied`.

Residual: the three-valued verdict is an *input*. Until Agent 30's oracle and
Agent 6's producer exist, the model cannot distinguish "postcondition satisfied"
from "nobody asked". `unknown` is the safe default, and it is unbounded in time —
an operator sees an active goal forever. That is a liveness/UX question for
Agents 16 and 30, not a truth violation.

### 7.2 Stale attempts — unresolved (fact-set gap)

Beyond the resolved label rules (R12–R14), the attempt-correlation gap of §6 is
the one remaining stale-attempt hole. It is reported as a fact-set requirement
rather than a rule defect because no rule over the current fields can separate
the two timelines.

### 7.3 Optional denial — unresolved (explicitness)

Issue #61 line 35: *"optional denial/awaiting approval must be explicit."*

* required denial → `denied` outcome, `denied` episode, `authorization_denied`
  goal blocker, `denied` permission claim (R06) — correct;
* optional denial → step outcome `denied`, but `memory_permission == []`,
  `subject_claims == "none"`, episode `completed`, goal `complete`. Downstream
  it is indistinguishable from an optional step that was never dispatched
  (N05, P03);
* optional *awaiting approval* does not exist as a state at all: a pending step
  is `not_run`, claims `"none"`, and the task completes (N15).

No field carries "attempted-and-refused" or "waiting for approval". The remedy
is a fact (`authorization_state`, or a denial/awaiting marker on the step) plus a
MEM-3 rule that optional denials produce a permission claim; the required/optional
addendum is Agent 15's deliverable (Issue #61 line 69).

### 7.4 Resource-retargeted approvals (F07b) — unresolved (not representable)

`StepFacts` has no approval fingerprint and no resource-role set, so *approved
A, executed A* and *approved A, retargeted to B* are the same object and the
same `prefer` claim (N06, P04). Optionality cannot weaken binding because there
is no binding to weaken. F07b therefore cannot be decided by this contract; it
needs `approved_resource_roles` and `attempted_resource_roles` facts (ordered,
complete), a comparison rule (`approval_valid = approved == attempted`, required
and optional alike), and the legacy rule for primary-only approvals. This is the
same gap Agent 19 and Agent 14 were assigned; the contract should carry the
facts so their tests can be expressed against it.

### 7.5 Conflicting observations — resolved for required work, unresolved for optional

Authoritative conflict → `unverifiable`, no positive claim (R15). But an
optional conflict is invisible downstream: step `unverifiable`, everything else
identical to an optional skip (N07, P05), and no `conflict` marker is exposed for
any step — `task_verdict` reports `label_conflicts` only. A caller cannot tell
"one observation" from "two observations that disagreed". OBS-1..4 need the
conflict to be a first-class output (e.g. `conflicts: [index]`), not only a
derived outcome.

### 7.6 Recovery fencing — resolved for decisions, unresolved for durable labels

Fencing is correct where it matters most: an unsettled mutation is `in_doubt`,
the goal is `blocked`/`recovery_required`, no positive or negative claim is made
about the subject, and an undeclared capability is fenced while an explicitly
replay-safe one is `not_run` (R09, R10, R11, R25, N08). `N09`/`N14` are the
residue — the *labels* do not follow the fence:

* task not achieved + open fence → `task_status=failed` and an episode is
  published (N14), also for a failed required step plus an in-doubt optional
  step (Agent 3's own R2+O6 row);
* in-doubt required step + denied required step → goal blocker `recovery_required`
  but episode `denied` (N09).

Both are single-source-of-truth problems, not arithmetic errors: `episode_label`
consults the fence only through `status == "fenced"`, which requires
`achieved`. The contract must state the precedence between *open recovery* and
the other terminal labels, and either withhold the episode or add an explicit
`recovered`/`in_doubt`-bearing pending state. Until then the episode label can
assert a reason that the goal contradicts.

## 8. Required changes to the contract (for Agent 3, ranked)

1. **Attempt identity** — `result_attempt`, `verification_attempt` (or
   `last_attempt_settled`), EXEC-1..3 restated over them (N03, N04, P01, P02).
2. **Approval facts** — `approved_resource_roles`, `attempted_resource_roles`,
   F07b comparison rule, legacy primary-only rule (N06, P04).
3. **Authorization state** — an explicit `awaiting_approval` / optional-denial
   marker that survives into memory claims (N05, N15).
4. **Conflict output** — a per-step conflict list, not only a derived outcome
   (N07).
5. **Label precedence under an open fence** — withhold the episode or define
   which blocker owns the label (N09, N14).
6. **Malformed HTTP status** — a non-integer `status_code` under
   `http_status_ok` must be `unverifiable`, not ignored: `status_code=True` with
   a verified observation reaches `succeeded` today (N12, P06), which is exactly
   the bool-as-int case Issue #61 line 37 names.

Items 1–4 are fact-set additions and do not change the seven `StepOutcome`
values, the five `Achievement` values or the four `Episode.outcome` values.
Item 6 is a rule fix inside the existing field.

## 9. Canonical candidate — NOT EVALUABLE

`git ls-remote --heads origin | grep -iE 'candidate|reliability'` returns no
branch. The closest published artifact is PR #62 (head `8959ba23`, Agent 6's
canonical base `d03f4b0`). No GitHub Actions run exists for any candidate
branch, so C9 stays NOT EVALUABLE and this report makes no CI, gate or release
claim. When Agent 1/6 publish one canonical SHA I will re-run
`build_round4_table.py` and this test module against that tree and publish the
delta.

## 10. Limitations of this round

* The subject is a facts→decision model. Producer obligations (who writes
  `conflicting_observation`, who supplies `postcondition`) are named here but
  not tested; they belong to the canonical candidate.
* `persist the fence before effects` and crash-ordering are not expressible in
  `StepFacts`; they are candidate-level tests (Agent 14/22 territory).
* I did not read Agent 3's implementation, only the contract documents and the
  model; conformance against implementations stays with the implementers.
* The 27-row table is unchanged from round 2 and remains the yardstick; I did
  not retune any row to fit the new contract.

## 11. Reproduction

Environment (`env.txt`): Python 3.11.2, pytest 9.2.0 (`/tmp/arion-venv`),
workspace `/home/user/Arion`, branch head `bdf47f1`.

```bash
# subject
cd /home/user/Arion
git archive e8aefe4 docs/coordination/agent-evidence/agent-03 | tar -x -C /tmp/a3r4

# Agent 3's own claims (reproduced: see agent3-selfcheck.txt)
cd /tmp/a3r4/docs/coordination/agent-evidence/agent-03
python3 contract_model.py /tmp/a3r4/out          # decision=112 step=...+correction=9
/tmp/arion-venv/bin/python -m pytest test_contract_model.py -q   # 27 passed
diff /tmp/a3r4/out/decision_table.md decision_table.md           # identical

# my table + tests (see run-round4.txt)
cd /home/user/Arion
AGENT3_MODEL_DIR=/tmp/a3r4/docs/coordination/agent-evidence/agent-03 \
  python3 docs/coordination/agent-evidence/agent-10/round4/build_round4_table.py \
  docs/coordination/agent-evidence/agent-10/round4
# rows=48 resolved=39 fail=0 unresolved=9 ; probes=6 indistinguishable=6 ; exit 0
AGENT3_MODEL_DIR=/tmp/a3r4/docs/coordination/agent-evidence/agent-03 \
  /tmp/arion-venv/bin/python -m pytest \
  docs/coordination/agent-evidence/agent-10/round4/test_agent10_round4_contract.py \
  -q -p no:cacheprovider -o addopts=""
# 43 passed, 9 xfailed in 0.05s ; exit 0
```

Artifacts: `round4-table.json` (machine), `round4-table.md` (same table),
`agent3-selfcheck.txt`, `agent3-conformance.txt`, `run-round4.txt`, `env.txt`.

## 12. Publication record

* evidence + report commit: `3a9ff79928628fc553b606b2d17a8cba00e73557`
  ("Agent 10 (round 4): 27-row challenge vs normative contract e8aefe4")
* pushed to `arena/b976ac2b-arion`: yes (`bdf47f1..3a9ff79`)
* PR #48 (open, unmerged): <https://github.com/yashmitvats1-hash/Arion/pull/48>
* PR #48 conversation: comment `7436198539` (round-4 return, posted after the
  commit above)
* Issue #61 comment: blocked for this token (`Resource not accessible by
  integration`, graphql column 49); fallback is the PR conversation plus
  `docs/coordination/agent-evidence/agent-10/registry-round4-2026-12-05.md`
* this publication-record edit is a follow-up commit on the same branch; the
  report body it records is the one committed in `3a9ff79`.
