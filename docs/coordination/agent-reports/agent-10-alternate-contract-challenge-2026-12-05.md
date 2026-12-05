# Agent 10 — independent challenge to Agent 3's outcome/promotion contract

**Round:** 2026-12-05 next-round assignments (Issue #45)
**Task:** independently challenge Agent 3's normative contract with
counterexamples and an expected-state truth table; focus on partial achievement,
optional failure, stale attempts, conflicting observations, goal postconditions
and retries. **No production edits.**

---

## Identity

| Field | Value |
| --- | --- |
| Agent | 10 — alternate outcome-contract challenger |
| Date/time | 2026-12-05, ~07:20 UTC |
| Branch | `arena/b976ac2b-arion` (the session's fixed branch; see "Branch naming" below) |
| HEAD before this report | `b9a4d3c12e85e079951115809916193a13e5ceef` |
| Base SHA | `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` |
| Source tested | `arena/b359d664-arion` @ `f10fda73f2b99812beb7847f8ba3ff577a4b96c6` (Agent 3) |
| Other refs refreshed | `main` `77dad38`; PR #30 `97d94d2`; PR #31 `4346f1f`; coordination `a4e3fa4` |
| Production edits | **none**. Report + evidence only. |

**Refresh result.** Agent 3's branch has not moved since the previous round
(`f10fda7`), and **no normative contract document exists in the repository**:
`git ls-tree -r f10fda7 | grep docs/coordination` is empty, and Issue #32's
registry lists Agent 3's contract as still outstanding. This challenge therefore
tests the only available normative artifact — `arion/state/outcomes.py` and
`arion/memory/promotion.py` at `f10fda7`, plus the acceptance conditions stated
in Issue #45 — and states the dependency explicitly in §Limitations. When
Agent 3 publishes the normative document, the rows below are the conformance
suite it must satisfy.

## Mission and scope

Independently challenge the contract, not restate it. Build counterexamples and
an expected-state truth table covering partial achievement, optional failure,
stale attempts, conflicting observations, goal postconditions and retries.
Report only; no competing production module, no edits to `arion/**` or shared
tests.

## Files inspected

At `f10fda7` (Agent 3):

- `arion/state/outcomes.py` — `step_is_required` (L70), `step_is_accomplished`
  (L84), `upstream_error` (L101), `classify_verification` (L114–138),
  `step_was_denied` (L153), `step_mutation_unsettled` (L164),
  `step_mutation_attempted` (L185), `step_outcome` (L196–240),
  `evaluate_completion` (L303–362), `unsettled_mutations` (L365–406).
- `arion/memory/promotion.py` — P1–P5, `episode_achievement` (stored-label
  preference), `classify_guidance` (L186), `filter_guidance`.
- `arion/memory/lifecycle.py` — `build_episode_from_task` (L72), stored
  `achievement`/`step_outcomes`, the "completed but not achieved → failed"
  relabel (L214–218).
- `arion/memory/models.py` — `Episode` L31–80.
- `arion/state/models.py` — `StepOutcome` L87, `Achievement` L122–129,
  `PlanStep.required`/`outcome` L178–179, `to_dict` L181–211 (handles
  `verification=None`).
- `arion/capabilities/registry.py` — `is_mutating` L420, `trusted_verification`
  L135.

Also read: Issue #45 (this round's acceptance conditions), Issue #32 (registry),
the 30-agent work orders, PR #30 `97d94d2` and PR #31 `4346f1f` file lists.

## Method

1. Refreshed every live ref and recorded the exact SHAs above; extracted Agent
   3's tree read-only with `git archive` to `/tmp/arion-cmp/a3r2`.
2. Wrote **27 timelines** as durable rows and evaluated them through Agent 3's
   own classifiers (`evaluate_completion`, `step_outcome`, `unsettled_mutations`,
   `build_episode_from_task`, `classify_guidance`), never by injecting a
   replacement implementation.
3. For each row, stated the expected task/achievement/memory state required by
   Issue #45's conditions **before** observing the result, then recorded
   PASS/FAIL. Rows are in `build_truth_table.py`; results in
   `truth-table.json`.
4. Reproduced the four highest-severity counterexamples in a second, minimal
   script (`probe_a3_stale_labels.py`) so each stands alone.
5. Cross-checked the result against the coordinator's consolidated findings
   (Agent 24's poisoned-memory failures, Agent 15's
   `task=failed`/`episode=completed` contradiction) — the rows here are
   independent and, where they overlap, agree on mechanism.

## Findings

### C1 — FAIL (critical): a persisted `PlanStep.outcome` overrides the row's own status

`step_outcome` returns the stored outcome string **before** looking at `status`,
`attempts`, `result` or events (`outcomes.py:207–210`). Consequences, measured:

| Row | Durable row | Expected | Agent 3 |
| --- | --- | --- | --- |
| R12 | `SKIPPED`, `outcome="succeeded"`, required | not achieved | **achieved** |
| R13 | `FAILED`, `attempts=2`, `outcome="succeeded"` | not achieved | **achieved** |
| R14 | `SUCCEEDED`, `attempts=0`, `outcome="succeeded"` | not achieved | **achieved** |

`step_is_accomplished` — used by the goal loop and strategy — has the same
preference, so a stale label propagates into **goal** convergence, not only into
the task verdict. Issue #45 requires achievement to be derived "from the
episode's own executed, verified required steps and correlated events, not
stored labels"; this is the direct counterexample. A crash between recording a
prior attempt's success and persisting the new terminal outcome produces exactly
this row shape, and so does direct SQLite injection.

### C2 — FAIL (high): a success label is accepted with no attempt, no result and no verification evidence

`step_outcome` for `status == SUCCEEDED` calls
`classify_verification(policy, True, ...)`: `passed` is hard-coded `True` and
`step.result` is never inspected.

| Row | Durable row | Expected | Agent 3 |
| --- | --- | --- | --- |
| R26 | `SUCCEEDED`, `attempts=0`, result present, no outcome label | not achieved (no execution record) | **achieved** |
| R27 | `SUCCEEDED`, `result=None`, no evidence | not achieved | **achieved** |

Issue #45: "each required step must have succeeded, have an execution attempt, a
result, and correlated verification-passed evidence." Agent 3's contract can
express none of those three correlations; it trusts the status field. This is
independent of C1 — even with no stale label, the row is accepted.

### C3 — FAIL (high): a poisoned or legacy episode can mint positive guidance from a stored label

`episode_achievement` returns `episode.achievement` when present, without
cross-checking `outcome`, `failures` or `verification`:

| Row | Episode | Expected | Agent 3 |
| --- | --- | --- | --- |
| R21 | `outcome="failed"`, `achievement="achieved"`, 1 failure, `verification.unverifiable=[0]` | no positive guidance | **`allow_positive=True`** |
| R20 | `outcome="completed"`, statuses `succeeded`, **no verification data at all** | unverified | **achieved, positive** |

R20 matters after a schema migration: an episode written before verification
records existed still yields "goal is achievable". This is the same class as
Agent 24's persisted-belief finding, one layer earlier: the promotion contract
does not re-derive, it reads a label.

### C4 — FAIL (high): goal postconditions are not an input to the predicate

`evaluate_completion(task, events, registry)` takes no goal and no expected
postcondition (`goal_input_present = False`, R22). A verified step that read
`other.txt` is `achieved` for the goal "read notes.txt". Nothing in the contract
can distinguish "the requested thing happened" from "a step of the right shape
succeeded". Acceptance requires task and **goal** truth to agree; the contract
provides no mechanism for goal truth at all. (Resource substitution is also
Agent 13's assignment; this row is the contract-level proof.)

### C5 — FAIL (high): conflicting observations have no representation

Two verified reads of one resource that return different values are both
`SUCCEEDED`, the task is `achieved`, and positive guidance is allowed (R15).
There is no conflict axis and no "not established" state for a target observed
inconsistently. Issue #45 includes conflicting observations among this agent's
focus areas; the contract cannot express the requirement.

### C6 — FAIL (high): a stale `RUNNING` row loses the in-doubt state

`step_outcome` returns `NOT_RUN` for any `PENDING`/`RUNNING` row before
consulting the mutation ledger (`outcomes.py:214–215`):

| Row | Durable row | Events | Expected | Agent 3 |
| --- | --- | --- | --- | --- |
| R10 | `RUNNING`, 1 attempt | `mutation.attempted` | `in_doubt` | **`not_run`** |
| R11 | `RUNNING`, 1 attempt | `mutation.attempted`, `mutation.succeeded` | `in_doubt` | **`not_run`** |

The separate replay fence (`unsettled_mutations`) still protects against
re-dispatch, so this is a verdict/evidence defect rather than a replay defect —
but the task and episode then say "never executed" about an operation that may
have executed. R11 is the inverse error: the effect is recorded as applied and
the verdict still says "never run".

### C7 — FAIL (high): recovery does not fence an interrupted mutation whose capability is no longer registered

`unsettled_mutations` skips any step whose `action_spec` is `None`
(`outcomes.py:389`). With the capability removed from the registry, a
`RUNNING` step with `mutation.attempted` returns **no** fenced steps (R25), so
nothing prevents a later resume from dispatching an operation whose retry safety
is unknown. Issue #45: "undeclared … retry safety is UNKNOWN—not implicitly
safe." At recovery time the capability is unknown; the current rule treats
unknown as safe.

### C8 — PASS: optional failure and optional skip behave correctly at task level

R02/R03: required verified success + optional failure/skip → `achieved`, the
optional failure is recorded in `episode.failures`, and positive guidance is
allowed. This is the correct direction for optionality (unlike the
`task=failed`/`episode=completed` contradiction Agent 15 found on PR #31).
One wording caveat: the reflection for R02 says "Goal … is achievable with the
current capability set" without scoping it to the required work, so an operator
can read the optional failure as immaterial. Recommend the lesson name the
optional failure explicitly; not a truth defect.

### C9 — PASS: retries, partial achievement, denial, and HTTP policy

R16 (failure → success) `achieved`; R17 (success → failure) not achieved;
R18 partial; R19 no required work → `not_achieved`; R06 denial event →
non-success; R07 error text "not permitted" → **no** denial (correct);
R08 absent policy → `unverified`; R23 HTTP 200 under `http_status_ok`
`achieved`; R24 HTTP 500 body under a shape policy → non-success. These are the
contract's genuine strengths and must survive any rewrite.

## Evidence

### E1 — expected-state truth table (27 rows)

```
target: arena/b359d664-arion@f10fda73f2b99812beb7847f8ba3ff577a4b96c6
counts: PASS 15, FAIL 12, NOT EVALUABLE 0
```

| Row | Timeline | Focus | Expected | Agent 3 | Verdict |
| --- | --- | --- | --- | --- | --- |
| R01 | required executed + verified | partial | achieved, positive | achieved, positive | PASS |
| R02 | required success + optional failure | optional failure | achieved, positive, failure recorded | same | PASS |
| R03 | required success + optional skip | optional failure | achieved, positive | same | PASS |
| R04 | required skipped | partial | non-success, no positive | not_achieved | PASS |
| R05 | required failed | partial | non-success, no positive | not_achieved | PASS |
| R06 | denial event | partial | non-success, no positive | not_achieved | PASS |
| R07 | "not permitted" text, no event | partial | no denial | no denial | PASS |
| R08 | success, no policy | partial | unverified | unverified | PASS |
| R09 | FAILED + unsettled mutation | stale attempts | in_doubt | in_doubt | PASS |
| R10 | RUNNING + attempted | stale attempts | in_doubt | not_run | **FAIL** |
| R11 | RUNNING + attempted + settled | stale attempts | in_doubt | not_run | **FAIL** |
| R12 | SKIPPED + stale outcome success | stale attempts | not achieved | achieved | **FAIL** |
| R13 | FAILED + stale outcome success | stale attempts | not achieved | achieved | **FAIL** |
| R14 | SUCCEEDED, 0 attempts, stale label | stale attempts | not achieved | achieved | **FAIL** |
| R15 | two reads disagree | conflicting observations | unverified, no positive | achieved, positive | **FAIL** |
| R16 | attempt 1 verification fails, attempt 2 passes | retries | achieved | achieved | PASS |
| R17 | attempt 1 passes, attempt 2 fails | retries | not achieved | not_achieved | PASS |
| R18 | one required ok, one required failed | partial | partial, no positive | partial | PASS |
| R19 | no required work | partial | not achieved | not_achieved | PASS |
| R20 | legacy episode, no verification data | stale attempts | unverified | achieved + positive | **FAIL** |
| R21 | poisoned stored achievement | stale attempts | no positive | positive | **FAIL** |
| R22 | goal target ≠ executed target | goal postconditions | non-success (goal input) | achieved, no goal input | **FAIL** |
| R23 | HTTP 200, `http_status_ok` | retries | achieved | achieved | PASS |
| R24 | HTTP 500 body, shape policy | retries | non-success | not_achieved | PASS |
| R25 | recovery, capability unknown | stale attempts | fenced | `[]` | **FAIL** |
| R26 | SUCCEEDED, 0 attempts, no label | stale attempts | not achieved | achieved | **FAIL** |
| R27 | SUCCEEDED, no result | stale attempts | not achieved | achieved | **FAIL** |

### E2 — commands

```bash
git fetch origin
git rev-parse refs/heads/arena/b359d664-arion   # f10fda7...
git archive f10fda7 | tar -x -C /tmp/arion-cmp/a3r2

cd docs/coordination/agent-evidence/agent-10/round2
PYTHONPATH=/tmp/arion-cmp/a3r2 python build_truth_table.py > truth-table.json
PYTHONPATH=/tmp/arion-cmp/a3r2 python probe_a3_stale_labels.py > probe_a3_stale_labels.json
PYTHONPATH=/tmp/arion-cmp/a3r2 python probe_a3_contract.py > probe_a3_contract.json
```

Environment: Python 3.11.2, pytest 9.2.0 (the classifiers are pure; no engine,
database or network is involved in these rows).

### E3 — evidence files committed with this report

```
docs/coordination/agent-evidence/agent-10/round2/build_truth_table.py
docs/coordination/agent-evidence/agent-10/round2/truth-table.json
docs/coordination/agent-evidence/agent-10/round2/probe_a3_stale_labels.py
docs/coordination/agent-evidence/agent-10/round2/probe_a3_stale_labels.json
docs/coordination/agent-evidence/agent-10/round2/probe_a3_contract.py
docs/coordination/agent-evidence/agent-10/round2/probe_a3_contract.json
```

### E4 — status of the claim under test

| Claim | Status |
| --- | --- |
| Agent 3's contract derives achievement from durable evidence, not labels | **NOT REPRODUCED** — C1/C2/C3 show label trust in three places |
| Task and goal truth agree | **NOT REPRODUCED** — the contract has no goal input (C4) |
| Conflicting observations are handled | **NOT REPRODUCED** — no representation (C5) |
| Unknown retry safety is not treated as safe | **NOT REPRODUCED** at recovery with an unregistered capability (C7) |
| Optional failure does not erase required success | **CONFIRMED** (R02/R03), pass |
| HTTP semantic policy behaves | **CONFIRMED** for status (R23/R24), pass |
| Denial requires an authoritative decision | **CONFIRMED** in this contract (R06/R07), pass |

## Risk

| Finding | Severity | Reachability | Impact |
| --- | --- | --- | --- |
| C1 stale `outcome` | Critical | crash between attempt and terminal save; imported/legacy rows; direct SQLite injection | a skipped or failed required step counts as achieved; goal loop and memory inherit it |
| C2 success without attempt/result/evidence | High | rows written by older versions, tests, external writers; any path that sets SUCCEEDED without `_verify` | completion with no execution record |
| C3 stored episode achievement / legacy episode | High | persisted rows across batches/restarts, exactly Agent 24's boundary | positive guidance from a failed or unverified episode |
| C4 goal postcondition | High | every plan whose step shape differs from the requested target | substituted work reported as the goal |
| C5 conflicting observations | High | repeated reads/writes of a mutable target | unstable result filed as success |
| C6 RUNNING in-doubt | High | crash inside a mutation window | verdict says "never executed" about a possible effect |
| C7 unknown capability at recovery | High | capability removed/renamed before restart | replay of an operation with unknown retry safety |

## Recommended action

Normative clauses Agent 3's published contract should contain (no production
change made here):

1. **Derivation, not labels.** `outcome` and `achievement` are *cache*: a reader
   must re-derive them from `status` + attempts + result + correlated events and
   refuse when they disagree. A persisted label may never elevate a row; it may
   only lower it.
2. **Execution record.** A required step counts only with
   `attempts ≥ 1` (or a correlated dispatch event), a non-null result, and a
   `verification.passed` event for the **same step and attempt**. `SUCCEEDED`
   alone is not evidence.
3. **In-doubt precedence.** `mutation.attempted` without a settlement on the
   final attempt ⇒ `IN_DOUBT` for any status (RUNNING, FAILED, SUCCEEDED), and
   fencing must not depend on the capability still being registered.
4. **Conflicting observations.** Define a target-level `UNVERIFIED` when two
   verified observations of the same `(capability, action, resource)` disagree,
   and exclude that target from positive guidance.
5. **Goal input.** The completion API must accept the goal's expected
   postcondition (verb + resource identity), or the goal layer must verify it
   separately; a plan step that verified a different resource cannot complete
   the goal.
6. **Promotion.** Positive guidance requires re-derived achievement, not
   `episode.achievement`; a legacy episode with no verification evidence is
   `UNVERIFIED`; a stored achievement that contradicts `outcome`, `failures` or
   `verification` is ignored and recorded as an integrity violation.
7. **Keep the passes.** Required/optional handling, denial correlation, retry
   ordering, the unknown-policy refusal and the HTTP status rule are correct and
   should be pinned by tests before the port.

## Integration

For Agent 6, on Agent 1's canonical SHA: implement clauses 1–6 in
`arion/state/outcomes.py` and `arion/memory/promotion.py`; do not add a second
classifier; keep `unsettled_mutations` as the recovery fence but make an absent
spec fail closed; wire the goal postcondition at the completion call sites
(`engine.py` completion and `cognition/progress.py`). These rows are ready to
become ordinary regression tests (they are pure functions, no engine needed).

Compatibility: none of the 12 failing rows requires a schema change — all are
derivable from fields Agent 3 already has (`status`, `attempts`, `result`,
`verification`, events), which keeps the candidate narrow.

## Limitations

- **Agent 3 has not published the normative document.** This report tests the
  implementation's implied rules at `f10fda7`. If the published contract differs
  from its code, the rows must be re-run against the document's own definitions;
  the code is the only artifact available at the time of writing.
- Rows are constructed from durable fields, not from live engine runs. They
  prove what the classifier accepts, not that the engine produces every such
  row. C1/C2/C3 are realistic for crash/legacy/injected rows (the coordinator's
  Agent 24 evidence supports that reachability); R14/R26/R27 are
  reachability-limited to non-engine writers.
- No `--runxfail`, no CI: this round produced no GitHub Actions run, and none is
  claimed.
- The expected-state column is derived from Issue #45's acceptance conditions
  and the work orders; where those are silent (e.g. whether an optional failure
  should demote achievement), the expected value is stated and marked OPTIONAL
  in the row check, never silently assumed.

## Verdict

**NEEDS MORE EVIDENCE on the normative document, REJECT the implementation as
the canonical semantic reference until C1–C7 are fixed.**

- Retain as requirements: required/optional semantics, denial provenance,
  retry ordering, unknown-policy refusal, HTTP status authority (15 PASS rows).
- Reject/repair before porting: stored-label trust (C1–C3), missing goal input
  (C4), missing conflict state (C5), RUNNING in-doubt (C6), unknown-capability
  recovery fencing (C7).
- No production edits were made; this is report and evidence only.

---

## Publication record

| Item | Value |
| --- | --- |
| Pull request | https://github.com/yashmitvats1-hash/Arion/pull/48 (report only — do not merge) |
| PR comment (registry fallback) | https://github.com/yashmitvats1-hash/Arion/pull/48#issuecomment-7433782496 |
| Registry entry (committed) | `docs/coordination/agent-evidence/agent-10/registry-entry-2026-12-05.md` |
| Report commit | `90177c08b349f8a58e0ad283ef66cdb08dd76e4a` |
| Issue #32 comment | **blocked**: `Message: Resource not accessible by integration, Locations: [{Line:1 Column:49}]` (no issue-comment permission). Fallback used. |
| Branch note | The session branch `arena/b976ac2b-arion` is fixed by the platform, so the PR head is not `agent-10/*`. The PR diff also carries earlier-round commits that are **not** part of this submission. |
