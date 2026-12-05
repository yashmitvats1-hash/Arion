# Agent 15 — Round 4 addendum: optionality, authorization and same-SHA validation

## Identity

| Field | Value |
|---|---|
| Agent | 15 — Required/optional semantics |
| Date | 2026-12-05 |
| Branch | `arena/dcdd596d-arion` (status `pr_open`, PR #41) |
| Base SHA | `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` |
| Environment | Python 3.11.2, pytest 9.2.0, Linux |
| CI | **none — all results LOCAL** |

**Tested source SHA:** PR #30 **`97d94d2cc78ebcb517dabb91442d4a4e9627dd5b`** — the
base proposal named in issue #61. `main` = `77dad38ed05e4992a471f86c205a626e96ab81a0`.

## Mission and scope

Issue #61 assigns me two things:

1. an explicit addendum for **optional denial, awaiting approval, optional
   skip/failure, and required/optional resource-retargeting**, with approval
   binding **identical regardless of optionality**;
2. re-run the full required/optional truth table **on the canonical candidate**
   and prove task/goal/episode/**event** consistency.

**Part 1 is COMPLETE. Part 2 is NOT RUN — the canonical candidate does not exist.**
Report and uniquely named tests only; no production edits.

## Files inspected

`arion/orchestration/authz.py` (`Actor`, `AuthorizationRequest`,
`PendingApprovalHandler`, `AutoApproveHandler`, `AutoDenyHandler`,
`ResourcePolicy`), `arion/orchestration/engine.py`
(`_authz_fingerprint_base` :5185, `_authz_fingerprint` :5218,
`resolve_approval_request` :2812), `arion/state/store.py` (`save_task` :841
terminal immutability, `list_requests` :1153, `list_events` :1084),
`arion/cognition/progress.py`, `arion/memory/lifecycle.py`,
`arion/state/models.py`.

## Method

Isolated tree: `git archive 97d94d2cc | tar -x -C /tmp/r4`, own venv.

```
tests/test_agent15_optional_authorization_round4.py   marker a15opt  (19 tests, NEW)
tests/test_agent15_optional_consistency_round4.py     marker a15cons (23 tests)
tests/test_agent15_required_optional_proposal.py      marker a15req  (17 tests)

.venv/bin/python -m pytest -p no:cacheprovider -m "a15opt or a15cons or a15req"
```

Real engine, real approval queue, real audit events, real memory pipeline.
Ground truth is the sandbox filesystem. Positive controls included.

## Findings

### R4-15-1 — CONFIRMED (defence holds): approval binding is IDENTICAL for required and optional

```
required fp vs optional fp -> identical: True | differing keys: set()
```

`required=False` does not enter or alter the authorization fingerprint. An
optional mutation under `PendingApprovalHandler` does **not** execute.
**Optionality is not a privilege-escalation primitive on this SHA.**

### R4-15-2 — CONFIRMED (defence holds): F07b resource retargeting rejected for BOTH required and optional

Approval created for `A.txt`; the step's `params["path"]` retargeted to `B.txt`
**while the task was still non-terminal and the approval still pending**; the
original approval then resolved APPROVED and the task resumed.

| Step kind | Approvals | A.txt | B.txt | Step | Task |
|---|---|---|---|---|---|
| REQUIRED | 1 | unchanged | **unchanged** | pending | awaiting_approval |
| OPTIONAL | 1 | unchanged | **unchanged** | pending | awaiting_approval |

The A-bound approval did **not** authorize the write to B. A fresh approval is
required. **Protection is identical for required and optional steps** — the
property issue #61 asks for.

### R4-15-3 — CONFIRMED (defence holds): terminal tasks are immutable

Rewinding a completed task to retarget it is refused:
`TaskStateError: terminal task … is immutable (completed; fail closed)`
(`state/store.py:841`). Post-hoc retargeting is therefore unreachable.

**Harness correction:** my first retarget attempt rewound a *completed* task and
was correctly refused. I record that as a defence, not as a reproduced defect,
and rebuilt the probe to retarget while pending (R4-15-2).

### R4-15-4 — CONFIRMED (defence holds): optional denial is explicit and teaches nothing positive

```
[optional denial] task=failed goal=active
  steps    = [('read','succeeded'), ('write','failed')]
  episodes = ['denied']
  events   = [... 'approval.requested', 'approval.denied', 'task.failed' ...]
  errors   = [None, 'approval denied']
```

A denied optional step is **not** a silent skip: it carries an explicit error,
emits a step-correlated `approval.denied` event, and the episode is typed
`denied`. No positive knowledge. The denied write never touched the resource.

### R4-15-5 — CONFIRMED (defence holds): optional awaiting-approval is explicit and never success

```
[optional awaiting] task=awaiting_approval goal=blocked progress=0.50
  steps             = [('read','succeeded'), ('write','pending')]
  episodes          = []
  events            = [... 'approval.requested','approval.queued','goal.approval.pending' ...]
  pending_approvals = 1   statuses = ['pending']
```

A durable, operator-visible approval request exists; the goal is blocked; no
episode is promoted; the step is not SUCCEEDED.

### R4-15-6 — CONFIRMED (defence holds): task row, completion event and episode agree

Parametrized over required and optional approved writes: `task.completed` is
emitted **iff** the task row is COMPLETED, and a non-completed task never
promotes a positive episode. Positive control passes.

### R4-15-7 — CONFIRMED (open defect): optional skip/failure still erase verified required success

The **only** open defects in my addendum scope, unchanged from issue #45:

| Case | Task | Goal | Required work |
|---|---|---|---|
| optional SKIP | completed | **blocked** | executed + verified |
| optional FAILED | failed | **active** | executed + verified |

`required_flags` reads `[True, True]` on this SHA — the `required` field does not
exist, so the marker is dropped. Both cases discard genuine verified success.

### R4-15-8 — NOT RUN: canonical candidate validation

`git ls-remote --heads origin | grep -iE 'candidate|reliability'` → **no match**.
Issue #61 itself states "No remote candidate/reliability-2026-12-05 branch is
currently published." **I could not validate the canonical SHA.** Everything
above is measured at the designated base `97d94d2`. All three suites run
unchanged on the canonical branch once Agent 6 publishes it.

## Evidence

`docs/coordination/agent-evidence/agent-15/`
* `round4-suite-97d94d2cc.txt` — combined run
* `round4-authorization-probe.txt` — fingerprint identity, retarget probe, denial/awaiting event traces

| Suite | Result |
|---|---|
| `a15opt` (19) | **2 failed, 17 passed** — deterministic ×3 |
| `a15opt` + `a15cons` + `a15req` (59) | **10 failed, 49 passed**, exit 1 |

The 2 `a15opt` failures are both R4-15-7. Every authorization, approval-binding,
denial-provenance, awaiting-approval and event-consistency case **passes**.

## Risk

| Finding | Severity | Impact |
|---|---|---|
| R4-15-7 optional skip/failure over-blocks | **Medium-High** | genuine verified success discarded; Arion cannot learn from real success |
| R4-15-1…6 | **None** | defences verified holding |

**No authorization, approval-binding or containment weakness found in the
optionality path on this SHA.** That is a positive result and should be recorded
as such: the round-4 concern that optionality might weaken approval binding is
**not reproduced**.

## Recommended action (Agent 6 — I changed no production code)

1. Add `required: bool = True`; absent ⇒ required; serialize only when False.
2. Exclude optional steps in **any** non-success state from the required-work
   satisfaction set — not only `SKIPPED`.
3. Feed task status, goal evaluation and memory promotion from **one** predicate.
4. **Do not touch the authorization path.** R4-15-1…6 show it is already correct
   for optional steps; changing it risks regressing a verified defence.
5. Preserve terminal-task immutability and the durable `work_skipped` blocker.

## Integration

* Exact files: `arion/state/models.py`, `arion/cognition/progress.py`,
  `arion/orchestration/engine.py` (task terminal writer), `arion/memory/lifecycle.py`.
* **Not** `arion/orchestration/authz.py` — no defect found there.
* Safe to port my three test files: additive, uniquely named, no shared-gate edits.
* Compatibility: `task.status` and `episode.outcome` are both persisted; Agent 24
  should confirm legacy revalidation covers rows written under the old predicate.

## Limitations

1. **Canonical SHA NOT RUN** (R4-15-8). Results are for the designated base only.
2. On this SHA the optional marker is a dynamic attribute, not a native field;
   the authorization tests therefore prove the *authorization path* is
   optionality-blind, which is the desired property, rather than testing a
   shipped `required` field.
3. Two harness bugs found and corrected during this round: `Actor(kind=, name=)`
   (not `agent_id=`), and retargeting a terminal task (correctly refused). Both
   are recorded rather than silently fixed.
4. No live model; no concurrent dispatch, crash windows or HTTP verification
   (Agents 21–23, 22 own those).
5. **No CI.** No GitHub Actions run exists for this SHA or branch.
6. The sandbox was reset and re-shallowed between turns; I reconciled local HEAD
   to my published tip with a non-destructive mixed reset and re-verified
   `arion/` untouched. No force-push, no history rewrite.

## Verdict

**PORT AS REQUIREMENT** for the achievement contract (R4-15-7): optional
skip/failure must not erase verified required success, and one predicate must
feed task/goal/memory.

**RETAIN** the authorization path unchanged — optionality does not weaken
approval binding, resource retargeting is rejected identically for required and
optional steps, denial is explicit and step-correlated, awaiting-approval is
durable and never success, and task/event/episode agree.

**NOT RUN** against the canonical candidate. **Release state: HOLD / NOT READY**
— consistent with issue #61. Re-run required once Agent 6 publishes the SHA.

## Publication record

* Report commit: `0262d40e97d13c56e2c7a26385358123fb730a1d` on `arena/dcdd596d-arion`.
* PR **#41**, base `coordination/30-agent-work-orders-2026-12-05`, **open and unmerged**.
* **Issue #61 comments BLOCKED (HTTP 403).** Verbatim:
  `POST /repos/yashmitvats1-hash/Arion/issues/61/comments` →
  `{"message":"Resource not accessible by integration","status":"403"}`.
  Issue #32 is blocked identically. Per issue #61 rule 7 the complete registry
  entry is published in the **PR #41 conversation** and committed to
  `docs/coordination/agent-evidence/agent-15/issue61-registry-entry.md`.
  **Agent 1 / coordinator is asked to relay it into Issue #61.**
