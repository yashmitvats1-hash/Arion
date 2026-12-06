# Agent 10 — round 5: revision 3 challenge, and independent checks of Fresh-04 on the frozen candidate

**Verdict: Agent 3's revision 3 closes 8 of the 9 rows Agent 10 left unresolved in
round 4, with no regression on the 27-row challenge. Seven new counterexamples
remain, and two of them are contradictions rather than gaps: an optional
approval request blocks verified required success, and a malformed success
envelope becomes a definite failure with a durable "avoid" claim. Fresh-04's
C1, C2 and C4 reproduce on `5c505a4`; C3 does not reproduce through
`run_task`, so it is INCONCLUSIVE and needs the exact path pinned. No release
or CI claim is made.**

| field | value |
| --- | --- |
| agent | Agent 10 — contract challenger |
| round | 5 (Issue #78), 2026-12-06 |
| assignment | "independently challenge Agent 3's contract using timelines and counterexamples; do not create a competing production model", plus the Phase A duty to record whether Fresh findings reproduce on the frozen SHA |
| branch | `arena/b976ac2b-arion` |
| branch head at commit time | `8863b4e4890c84d208c108e0409c8b40f9809564` |
| PR | #48 (open, unmerged, base `coordination/30-agent-work-orders-2026-12-05`) |
| production code touched | none |
| files owned by this report | `docs/coordination/agent-evidence/agent-10/round5/**`, this report, `registry-round5-2026-12-06.md` |

## 1. Subjects under test

### 1.1 Contract revision 3 (the challenge target)

| item | value |
| --- | --- |
| source commit | `8f1879fba37b85b909993ef9e2c86afc38d10ffd` (PR #60 head) |
| `contract_model_rev3.py` sha256 | `8eb1a4045d2805dae834a58bbf280c4fba73eb0eba2a1e55331acef0334e4425` |
| `contract_model.py` (revision 2) sha256 | `55acc7295a4949cc7047df42876843d90ac9d862217217eb04a892ad7b2b853a` — **unchanged** from `e8aefe4`, so my round-4 reproduction of revision 2 still holds |
| new normative text | `agent-03-issue61-addendum-truth-tables-2026-12-05.md` (390 lines), `decision_table_rev3.{md,json}` |

### 1.2 Frozen validation candidate (Fresh-04 cross-check)

| item | value |
| --- | --- |
| ref / SHA | `candidate/reliability-2026-12-05` = `5c505a413de867d485a53ad8d66da5bd097cb9c2` |
| `arion/` tree | `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709` |
| `tests/` tree | `bba9a3b9de9310f3cd79cc826ae6cd0d73ce9335` |
| ancestry (my measurement) | `git rev-list --count origin/main..origin/candidate` = **62**, `origin/candidate..origin/main` = **0**, main is an ancestor; `--ancestry-path d03f4b0..candidate` = **11** |
| Issue #78's stated count | "61 commits ahead / 13 after `d03f4b0`" — does not match either of my two commands; the count depends on the method (Fresh-04 §1 reached the same conclusion). Agent 1 should state the exact command in the integration record. |
| import attestation | both probe JSONs record `arion.__file__ = /tmp/cand5c/arion/__init__.py` from a clean `git archive 5c505a4` export |

## 2. Revision 3 reproduces its own claims (re-executed, not trusted)

| claim | command | result |
| --- | --- | --- |
| `test_contract_model_rev3.py` | `pytest -q` | **61 passed**, exit 0 |
| decision table | `python3 contract_model_rev3.py OUT` | `decision=140 step=39 approval=9 authorization=11 bounded=12 postcondition=6 correction=9`, `disagreements: 0 []`, exit 0 |
| committed table = regenerated | `diff` | `decision_table_rev3.md` and `.json` **byte-identical** |
| revision 2 unchanged | sha256 | `55acc729…b2b853a` (same as round 4) |

Log: `agent3-rev3-selfcheck.txt`.

## 3. Contract result: 44 rows

| bucket | count |
| --- | --- |
| rows | 44 (27 ported round-2 rows + 9 round-4 residuals + 8 new) |
| RESOLVED | 36 |
| UNRESOLVED | 6 |
| contradicting a requirement (FAIL) | **2** (V03, V04) |
| round-2 rows still resolved | **27 / 27** — no regression |
| round-4 residuals closed | **8 of 9** (N03, N04, N05, N06, N07, N09, N12, N15) |
| tests | `40 passed, 2 failed, 6 xfailed` (48 collected); the 2 failures are the defects, the 6 xfails are the gaps |

Full table: `round5-table.md` / `round5-table.json`. The xfails are strict and
are **not** passes.

### 3.1 What revision 3 fixed from round 4

| round-4 row | gap then | revision 3 rule | now |
| --- | --- | --- | --- |
| N03/N04 | stale result/verification reused | `current_attempt` + `result_attempt` + `verification_attempt` (EXEC-3); mismatch → `unverifiable` | RESOLVED |
| N05 | optional denial invisible | `memory_decisions` grants a permission claim to any denied step, required or optional | RESOLVED |
| N06 | retargeted approval not representable | `approval_valid` compares the ordered role tuples; optionality is not an input | RESOLVED (roles only — see V01/V02) |
| N07 | optional conflict invisible | `conflicts` is a first-class field on the verdict | RESOLVED |
| N09 | denial label beat the fence | `episode_label` returns `failed` when a required step is in doubt, `denied` only otherwise | RESOLVED |
| N12 | `status_code=True` ignored | `status_code_present` + non-integer status → `unverifiable` | RESOLVED |
| N15 | optional awaiting invisible | `awaiting_approval` is a field on the verdict | RESOLVED (but see V03) |

### 3.2 The open nine

| row | what revision 3 still cannot do | verdict |
| --- | --- | --- |
| N14 | a task with an open recovery fence is terminal `failed` **and** publishes an episode | UNRESOLVED — revision 3 documents this as deliberate (TASK-9); I still hold that the fence should own the label or withhold the episode. Recorded as an open design disagreement, not a defect. |
| V01 | approval bound to ordered resource roles only: an approval for `filesystem.write|A` authorises `filesystem.append|A` (identical role tuples) | UNRESOLVED |
| V02 | no `params_digest`: approval for content X authorises content Y on the same resource | UNRESOLVED |
| V03 | **all required steps succeeded + one optional step awaiting approval → achievement `unverified`, task `awaiting_approval`, goal `approval_pending`/blocked** | **FAIL** (contradicts Issue #61 line 35 and Agent 15's table) |
| V04 | **`declared_ok="other"` → `failed` → negative memory claim `avoid`** | **FAIL** (a malformed envelope is not a definite failure) |
| V05 | terminality depends on caller-supplied `prior_unsuccessful`: the same facts replan on the 100th call if the caller passes 0 | UNRESOLVED |
| V06 | no approval expiry: an unanswered approval is `approval_pending` forever, even at `prior_unsuccessful=99`; `AUTHORIZATION_STATES` has no `expired` | UNRESOLVED |
| V07 | `approved=()` + `attempted=()` passes `approval_valid` (vacuous authorisation) | UNRESOLVED |
| V08 | positive control: a terminal task does close pending approvals (`expire_approvals=[100]`) | RESOLVED |

## 4. The two contradictions in detail

### V03 — optional approval request erases required success

Revision 3's own table row `R1 all required succeeded | O8 optional awaiting approval`
decides: `achievement=unverified`, `task=awaiting_approval`, `goal=approval_pending`,
`blocked`. My row reproduces it through the API: one required step succeeded, one
optional step merely **pending an approval** — nothing failed, nothing was
skipped, no required work is missing — and the goal can never complete while
that optional request is open.

Issue #61 line 35 says optional work "must not erase verified required success".
An optional request that has not even been dispatched erases it. The same row
shows the terminality consequence: the goal is durably `blocked` on
*optional* work, and with V06 (no expiry) nothing can unblock it without an
external decision.

Fix: provisional/awaiting must be a verdict only for **required** steps. An
optional step awaiting approval should be recorded (`awaiting_approval` list)
and reported, but achievement must stay `achieved` and the task `completed`.

### V04 — a malformed envelope becomes a durable negative

`_derive3` maps `declared_ok` in `("false", "other")` and `declared_success` in
`("false", "other")` to `failed` (V-AUTH-2/2e). `ok="other"` means the envelope
carried an `ok`-like field whose value is neither `true` nor `false` — an
unrecognised shape, not a refusal. Two consequences:

1. the step is labelled `failed`, i.e. the contract asserts a definite failure
   it cannot establish;
2. `memory_decisions` puts that subject in `negative`, so the episode teaches
   `avoid` for a resource whose operation may have succeeded.

This is the mirror image of Fresh-08's "failed episodes producing positive
guidance" family: here a *malformed* episode produces negative guidance.
Malformed envelopes should be `unverifiable`.

## 5. Fresh-04 on the frozen candidate — reproduced / contradicted / inconclusive

Fresh-04 (PR #70, head `62bcd2eee30b18d4e6d10f731267ccc7edf4813c`) reported
`7 failed / 25 passed (1 recorded inconclusive)` on `5c505a4`. I re-implemented
the checks from the public API only (no imports of their matrix), on a clean
`git archive` of the pin, with `arion.__file__` attested.

| Fresh-04 claim | my verdict | my evidence |
| --- | --- | --- |
| **C1** non-boolean declarations coerced; `optional="false"` reads as optional | **REPRODUCED** | D9 `optional="false"` → `is_required False`; D10 `optional=1` → optional; D12 the same through `from_dict`; D7 `required="true"` → required (silent but safe); D8 `required=1` → required; D13 `required=1` through `from_dict` → required |
| **C1 consequence**: false completion | **REPRODUCED and extended** | C14d: required success + failure spelled `optional="false"` → `achievement=achieved`. An author who writes `optional="false"` (i.e. "not optional") gets a task that completes over a failed step. |
| **C2** `required=False` ≠ `optional=True` at engine completion | **REPRODUCED, and localised** | Scenario B: identical plan, only the spelling differs — `optional=True` → task `completed`; `required=False` → task `failed`. My verdict-layer probe C14c shows `evaluate_completion` **does** honour `required=False` on a persisted row, so the defect is in the engine's task-status path, not in `state.outcomes`. |
| **D5** `required=True, optional=True` silently resolves to optional | **REPRODUCED** | D5 (predicate) and D14 (`from_dict`) → optional. The contract has no rule for the conflict. |
| **C3** all-optional plan drops planned steps | **NOT REPRODUCED (path-dependent)** | Scenario C via `run_task` on a persisted 2-step all-optional task: `persisted_steps=2`, task `failed`, both step outcomes recorded. The 0-step claim must be specific to the `run_goal` plan→task construction path; Fresh-04's C13 does not state the path precisely enough to reproduce from the API. Classified INCONCLUSIVE and returned to Fresh-04/Agent 6 for an exact reproducer. |
| **C4** repeated `run_goal` after a required failure mints tasks and leaves the goal active | **REPRODUCED exactly** | Scenario A: calls 1–3 → goal `active`, blockers `[]` on every call, tasks v1, v2, v3 all `failed` (3 distinct task ids). |
| lineage count "61 ahead" | **NOT REPRODUCED as stated** | 62 by `rev-list --count origin/main..origin/candidate`; 0 behind; 11 on the ancestry path from `d03f4b0`. Same discrepancy Fresh-04 flagged; only the counting command can settle it. |

Raw output: `probe_declaration_semantics.json`, `probe_engine_truth.json`,
`run-round5.txt`.

## 6. Recommendations (ranked, contract owner = Agent 3)

1. **V03** — restrict the provisional/awaiting verdict to required steps; an
   optional approval request must not change achievement or block the goal.
2. **V04** — malformed `ok`/`success` envelopes → `unverifiable`, never `failed`
   and never a negative memory claim.
3. **V01/V02/V07** — the approval fingerprint must include `(capability, action,
   ordered resource roles, params digest)`; reject empty or `None` role sets;
   legacy primary-only stays limited to single-role actions with an equal digest.
4. **V05** — add a durable terminality fact (persisted non-success state or
   attempt count) so `blocked` is reachable without trusting a caller argument;
   `prior_unsuccessful` should not be the only source of truth.
5. **V06** — add approval deadline/expiry facts and a terminal `expired`
   outcome, so an unanswered request cannot block a goal forever.
6. **N14** — state the fence-versus-episode precedence in the normative text.
   Revision 3's choice (terminal failed + episode) is recorded, but the
   disagreement stays open until the decision is stated as a rule rather than a
   docstring.

Implementation-side (Agent 6, not my lane to change):
`optional="false"` must be rejected or read as required; the engine completion
path must use `step_is_required` (C2); required-failure terminality must be
durable (C4); the all-optional plan row must preserve planned steps — verify the
`run_goal` construction path Fresh-04 used (C3).

## 7. Not claimed / limitations

* No CI: `gh api .../actions/runs` is empty; nothing here is CI evidence.
* No release verdict; Agent 28's HOLD is untouched.
* The frozen ref was not modified, force-pushed or moved; all candidate work was
  read from a detached worktree `/tmp/cand5c`.
* The contract is a facts→decision model; producer obligations are named, not
  tested.
* Fresh-04's C3 is reported as INCONCLUSIVE by me, not as a refutation: their
  reproducer may well be right about the `run_goal` path, which I did not
  reproduce.

## 8. Reproduction

```bash
cd /home/user/Arion
git archive 8f1879f docs/coordination/agent-evidence/agent-03 | tar -x -C /tmp/a3r5
git worktree add --detach /tmp/cand5c 5c505a413de867d485a53ad8d66da5bd097cb9c2

# revision 3 self-check
cd /tmp/a3r5/docs/coordination/agent-evidence/agent-03
python3 contract_model_rev3.py /tmp/a3r5/out    # decision=140 ... disagreements: 0 []
python -m pytest test_contract_model_rev3.py -q # 61 passed

# my table + tests
cd /home/user/Arion
AGENT3_MODEL_DIR=/tmp/a3r5/docs/coordination/agent-evidence/agent-03 \
  python3 docs/coordination/agent-evidence/agent-10/round5/build_round5_table.py \
  docs/coordination/agent-evidence/agent-10/round5
# rows=44 resolved=36 unresolved=6 fail=2
AGENT3_MODEL_DIR=/tmp/a3r5/docs/coordination/agent-evidence/agent-03 \
  python -m pytest docs/coordination/agent-evidence/agent-10/round5/\
test_agent10_round5_contract.py -q
# 2 failed, 40 passed, 6 xfailed

# candidate probes (clean export, attested import)
cd docs/coordination/agent-evidence/agent-10/round5
PYTHONPATH=/tmp/cand5c python3 probe_declaration_semantics.py probe_declaration_semantics.json
PYTHONPATH=/tmp/cand5c python3 probe_engine_truth.py probe_engine_truth.json
```

## 9. Publication record

* evidence + report commit: `ea5ab63` ("Agent 10 (round 5): revision 3
  challenge + Fresh-04 checks on 5c505a4")
* pushed to `arena/b976ac2b-arion`: yes (`8863b4e..ea5ab63`); PR #48 stays open
  and unmerged
* PR #48 conversation: comment `7455491485` (round-5 return)
* Issue #78 comment: **blocked**, exit 1 —
  `Message: Resource not accessible by integration, Locations: [{Line:1 Column:49}]`
  (same permission as #32/#61). Fallback in force: the PR comment above plus
  `docs/coordination/agent-evidence/agent-10/registry-round5-2026-12-06.md`
* this publication-record edit is a follow-up commit; the report body it records
  is the one committed in `ea5ab63`.
