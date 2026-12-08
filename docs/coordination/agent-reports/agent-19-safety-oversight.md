# Agent 19 — Safety, Oversight and Human-Control Review

**Report ID:** `agent-19-safety-oversight`
**Work order:** `docs/coordination/30-agent-work-orders-2026-12-05.md` § "Agent 19 — Safety, oversight and human-control reviewer"
**Date (UTC):** 2026-12-04
**Author:** Agent 19 (Arena agent)

---

## 1. Identity

| Field | Value |
|---|---|
| Agent number | 19 |
| Role | Safety, oversight and human-control reviewer |
| Branch inspected | `arena/10181e62-arion` |
| Exact HEAD inspected | `fcaae32320cf3b405c87320e3aca0678f9640e7b` (`fcaae32`) |
| Base SHA | `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` (`8e490ef`) |
| `main` at time of inspection | `77dad38ed05e4992a471f86c205a626e96ab81a0` (`77dad38`) |
| Work-order branch | `coordination/30-agent-work-orders-2026-12-05` @ `621d3e6` |
| Environment | Python 3.11.2, pytest 9.2.0, `.venv`, Linux, 2 CPU / 3.85 GiB |
| Evidence levels used | observed in code · reproduced locally · ordinary regression test pass · local full-suite pass · **no CI run exists on any head** |

**Has anything moved since the pinned snapshot?** No for `main` (`77dad38` unchanged) and no for the work-order branch. The PR heads have moved: PR #30 is now `3309d2cc` (pinned `3309d2cc` ✔), PR #31 is now `baa315b8` (pinned `baa315b8` ✔), and PR #28 moved to `0ffa5179`, PR #29 to `39ade732`. Production code on this branch is byte-identical to `main` (no `arion/` file differs); this branch adds tests and research documents only.

---

## 2. Mission and scope

Restate of the assigned question:

> Map enforceable Arion controls against documentation-only promises. Specify the operator decision surface for each consequential action: exact capability, parameters, every resource and role, risk, reversibility, side effects, evidence, approval expiry and cancellation. Review how model, memory, retrieved documents and tool observations are prevented from becoming authority. Define audit review, stop controls, incident handling, rollback and a release checklist. Distinguish observable confidence/calibration signals from unsupported claims about reading hidden model intent.

**Out of scope by instruction:** no production edits (Agent 6 is the sole writer), no merge, no release, no autonomy expansion, no proposal of self-modification, shell access, credential access or unattended high-impact action. This report is a **safety design report only** (my assigned write ownership). The four defects below are reported as `PORT AS REQUIREMENT` for Agent 6; I have not changed any production file.

---

## 3. Files inspected

| Path | What was read | Why |
|---|---|---|
| `arion/orchestration/authz.py` (389 L) | `Actor`, `PolicyOutcome`, `AuthorizationRequest`, `PolicyDecision`, `ResourceBoundary`, `RelativePathBoundary`, `PathPrefixBoundary`, `ApprovalHandler`, `PendingApprovalHandler`, `AutoApproveHandler`, `AutoDenyHandler`, `ResourcePolicy.decide`, `_resource_allowed`, `_one_resource_allowed` | the entire enforceable authorization surface |
| `arion/orchestration/engine.py` (5,600 L) | `_handle_approval`, `_queue_request_from_auth`, `_pending_queue_request`, `_mirror_from_request`, `_apply_approval_status`, `_after_approval_commit`, `resolve_approval_request`, `resolve_approval`, `expire_stale_approvals`, `_approval_request_is_expired`, `_authz_fingerprint{,_base}`, `_legacy_authz_fingerprint`, `_fingerprint_matches`, `_observe_goal_pause`, `_goal_is_paused`, `_goal_is_terminal_for_approval`, `_acquire_mutation_lock`, `_lock_is_active`, `run_goal`, `_run_goal_owned` | where an approval is honoured, where pause is observed, where locks are taken |
| `arion/state/approvals.py` | `ApprovalRequest` dataclass (all 21 fields), `ApprovalStatus`, `transition_request` | the durable operator-facing record |
| `arion/interfaces/approval_api.py` (227 L) | route regexes, `load_api_tokens`, `_auth_registry` | the HTTP operator channel |
| `arion/interfaces/api_authz.py` (188 L) | `TokenRegistry`, `Privilege`, `authorize` | operator authentication |
| `arion/interfaces/cli.py` (1,784 L) | `memory`, `cognition`, `approvals`, `goals` parsers | the operator inspection surface |
| `arion/capabilities/registry.py` | `ActionSpec` (all metadata fields incl. `reversible`, `side_effects`, `resources`), `ResourceRole`, `CapabilityRegistry.action_spec` | the declared consequence metadata |
| `arion/orchestration/resource_set.py` | `ResolvedResource`, `resolve_resources`, `primary_resource` | how roles resolve to values |
| `arion/resource_identifiers.py` | `present_resource`, `ResourcePresentation.metadata` | what the operator is *shown* |
| `arion/memory/lifecycle.py` | `_DENY_MARKERS`, `episode_outcome_for`, `build_episode_from_task` | how an episode is labelled denied |
| `arion/memory/guidance.py` | `_denied_resource`, `_capability_action`, `build_guidance_for_episode` | how a denial/ failure becomes guidance |
| `arion/memory/consolidation.py` | `_failure_category` | how a denial is inferred from an episode |
| `arion/cognition/deriver.py` | `DeterministicBeliefDeriver`, `_confidence`, rule list | how a belief statement is generated |
| `arion/cognition/strategy.py` | Rule 2 `defer_retry`, Rule 3 `avoid_known_failures` | how a belief changes planning |
| `arion/intelligence/planner.py` | `DeterministicPlanner.plan`, guidance transformation | how a skipped step is produced |
| `arion/cognition/goals.py` | `pause`, `cancel`, `transition`, progress rule 8 | goal-level stop authority |
| `arion/runtime/lifecycle.py` | `shutdown` | process stop path |
| `tests/conftest.py`, `tests/test_authz*.py`, `tests/test_approval*.py`, `tests/test_boundary_every_resource.py`, `tests/test_resource_declaration.py` | existing coverage | baseline for what is already asserted |

**Production files changed by me: none.**

---

## 4. Method

All findings were produced by running the real `build_engine` spine (real SQLite, real sandboxed capability, deterministic planner, no LLM) with a deliberately broken capability injected through the public registry, then reading the durable rows an operator would read. Every probe prints the observed state, and each consequential claim has a **positive control** in the same run.

Environment commands:

```bash
python3 -m venv .venv && .venv/bin/python -m pip install -q "pytest>=8.0"
PYTHONPATH=/home/user/Arion .venv/bin/python <probe>.py
```

The four probes are reproduced verbatim in §6.3, §6.4, §6.5 and §6.6 so they can be re-run without me. They are deliberately *not* left as files in the repository, because `tests/` is Agent 29/30's territory and a half-validated reproducing test in a shared path would be worse than a clean proposal.

A fifth check compared behaviour on this branch with a clean `git worktree` at `main@77dad38`; the defect in §6.1 reproduces identically on both, so it is a baseline defect, not a branch artefact.

---

## 5. Enforceable-versus-documentary control matrix

Legend: **E** = enforced in code on an unrecoverable path · **P** = partially enforced (enforced on one path but not another) · **D** = documentary only (a promise in prose or a docstring that no code path checks) · **T** = enforced, and covered by an ordinary regression test.

| # | Control | Claimed where | Status | Evidence |
|---|---|---|---|---|
| C1 | Every capability call passes an authorization gate | `authz.py` module docstring; README | **T** | `_grant` / `_authorize` on every dispatch; `test_authz.py` |
| C2 | A resource-sensitive action with no configured boundary is denied | `authz.py` fail-closed docstring | **T** | `_one_resource_allowed` returns deny; `test_boundary_every_resource.py` |
| C3 | *Every* declared resource is boundary-checked, not just the primary | ADR-061 C4 comment | **T** | `_resource_allowed` iterates `request.resources`; `test_boundary_every_resource.py` |
| C4 | Exact resource identifier is never stored; only a bounded display + hash | ADR-037, `resource_identifiers.py` | **T** | `present_resource`; `resource_redacted` |
| C5 | A stale approval never authorises a changed action | ADR-017/018, `_handle_approval` docstring | **P** | fingerprint covers scope/risk/side-effects/**primary** resource + declared security params — but **not the full resource set** (§6.4) |
| C6 | An approval expires | ADR-019; `approval_ttl_seconds` | **P** | TTL defaults to `None` = never expires; expiry is on-demand only, requires an explicit call |
| C7 | An operator can cancel a pending approval | work order; `ApprovalStatus` | **D** | there is no `cancel` path for a PENDING request. `resolve_approval_request` accepts only APPROVED/DENIED, and DENIED *fails the step and the task* rather than withdrawing the request |
| C8 | A paused goal stops work | `_observe_goal_pause` | **T** | checked before dispatch and re-checked after a lock wait |
| C9 | A goal can be cancelled and stops work | `GoalManager.cancel` | **T** | terminal status blocks further dispatch |
| C10 | The process can be stopped | `runtime/lifecycle.shutdown`, `scheduler.cancel_all` | **E** | exists; no test asserts a stop during a mutating step |
| C11 | A mutating step on one resource is serialised | ADR-021/022/023 locks | **T** | `_acquire_mutation_lock`; `test_mutation_lock*` |
| C12 | An in-doubt mutation is fenced, not replayed | PR #25/#27 ADR-064 (not on `main`) | **D** (on this tree) | the code is on PR #30, not on `main`/this branch |
| C13 | Memory, beliefs and tool output can never authorise | `memory/interface.py`, `deriver.py` docstrings | **T** | beliefs are advisory; the policy reads `AuthorizationRequest`, never memory |
| C14 | A skipped required step cannot produce a completed goal | acceptance condition 1/2 | **D — REFUTED** | §6.1: reproduced `COMPLETED` with the only step `skipped` |
| C15 | An execution failure is not recorded as a permission denial | acceptance condition 6 | **D — REFUTED** | §6.2: reproduced the exact denial statement from a `RuntimeError` |
| C16 | The approval surface shows every resource, risk, reversibility and side effects | work order, agent 19 prompt | **D — REFUTED** | §6.3: `ApprovalRequest` has no `resources`/`reversible`/`expires_at` field |
| C17 | An approval binds the full consequence set | ADR-061 D1 intent | **D — REFUTED** | §6.4: two-destination approvals share one fingerprint |
| C18 | An operator can see whether a belief came from a denial or a bug | `deriver.py` rule list | **D — REFUTED** | §6.2: identical statement text and category for both |
| C19 | The audit log records denial provenance | `permission.denied` event | **T** | `AuthorizationEventDetails.from_mapping(decision.to_dict())` |
| C20 | Observable confidence/calibration is reported as a number | `cognition snapshot`, Brier score | **E** | exists and is honest; see §7 for the boundary |
| C21 | The system's hidden intent can be read | (nothing claims this) | — | **not claimed anywhere; do not introduce it** (§7) |
| C22 | Release requires every required step verified and the goal postcondition satisfied | acceptance condition 1 | **D** | no gate enforces it; §6.1 shows it can be violated |

**Summary:** of 22 controls, **8 are fully enforced and tested, 3 partially, 9 documentary, and 4 documentary claims are actively refuted by a reproducible counterexample.** The refuted four are the ones this report exists to surface.

---

## 6. Findings

### 6.1 F19-1 — CONFIRMED (CRITICAL): a transient *execution* failure makes a required step `SKIPPED` and the task `COMPLETED`

**Observed.** A capability that raises `RuntimeError` once (a transient fault, no denial, no approval involved) leaves a durable `avoid` guidance row. On the next run of the *same goal*, with the capability healthy again, the planner transforms the required read into a `SKIPPED` step. The task then reaches `COMPLETED` and an episode records outcome `completed`. `GoalStatus` stays `active`, so the goal is neither failed nor closed.

```
1st goal (capability broken): failed
2nd goal (capability healthy): completed
   step0 skipped  path='README.md'
      guidance=[{'category': 'step_skipped', 'capability': 'filesystem.read',
                 'action': 'read', 'resource': 'README.md',
                 'reason': "prior failure (execution): capability raised unexpected error:
                            RuntimeError('transient disk fault')"}]
```

Positive control in the same run (no prior failure): `task=completed`, `goal=active`, `steps=[(0,'succeeded')]`.

**Also true on `main@77dad38`** (separate `git worktree`, same probe): `second_task=completed`, `second_steps=[(0,'skipped')]`. Baseline defect, not introduced by this branch.

**Why it matters for oversight.** This is the acceptance-condition-1/2 failure in its most mundane form: not a hostile plan, just a flaky disk. It also shows the second-order problem in §6.2 — the *reason* on the skipped step is a runtime category, but the durable belief derived from it is a permission claim.

**Reproducer.** §6.3 probe `F19-1`.

**Risk.** Severity **critical** under the work order's own definitions. Reachability: any capability that raises (network timeout, disk full, parse error). Impact: a required step silently does not execute, the goal reports success, and the operator's first signal is a `completed` row.

**Smallest safe change (for Agent 6).** A skipped step whose `skipped_reason` is not an explicit plan-time skip must (a) be excluded from the success predicate, (b) force the goal to a durable non-success terminal state, and (c) emit a distinct audit event. Do not change the promotion rule in the same patch.

---

### 6.2 F19-2 — CONFIRMED (HIGH): an execution failure is recorded as a permission denial

**Observed.** The deterministic deriver maps **every** `avoid` guidance row to

```
"<capability>/<action> on '<resource>' is not permitted by current policy"
```

with `category="semantic"`, regardless of whether the source episode was a policy denial or a runtime failure.

| Source episode | `denials` | Belief statement | Confidence |
|---|---|---|---|
| Runtime `RuntimeError` (execution failure) | `[]` | `filesystem.read/read on 'README.md' is not permitted by current policy` | 0.595 |
| Real policy denial | 1 (`scope not permitted by policy`) | `filesystem.read/read on 'README.md' is not permitted by current policy` | 0.742 |

The two statements are **identical strings**. `strategy.py` Rule 2 then treats any belief containing `"not permitted"` as "the goal is unachievable" and returns `defer_retry`; `guide_*` rows from both sources steer the planner identically. An operator reading `arion cognition beliefs` cannot distinguish a permissions problem from a bug, and the system itself cannot either.

**Reproducer.** §6.4 probe `F19-2`.

**Risk.** Severity **high**. Two distinct impacts: (i) misdiagnosis — a broken capability looks like a policy restriction, so operators may widen permissions to "fix" a bug; (ii) automation — `defer_retry` can park a goal indefinitely on a transient fault.

**Note on scope.** This is the same family as the Round 2.1/2.2 `succeeded`/`prefer` false-success chain, but a *different direction*: those studies examined success leaking into completion; this is failure-category leaking into authority semantics. The work-order rule 9 ("text saying 'not permitted' is not proof of a permission denial") is currently violated by the system's own writer, not by untrusted input.

**Smallest safe change (for Agent 6).** Derive the statement from the episode's structured `authorization.denials` and `failures[].category`, never from the `avoid` category alone. `execution` must produce an execution statement. No new authority should be introduced to read free text.

---

### 6.3 F19-3 — CONFIRMED (HIGH): the approval surface omits resources, reversibility and expiry

**Observed.** `ApprovalRequest` — the durable record the HTTP API and CLI expose — has 21 fields, and **none** of them is a resource set, a reversibility flag, or an expiry time.

```
ApprovalRequest has a 'resources' field        : False
ApprovalRequest has a 'reversible' field       : False
ApprovalRequest has a 'expires_at'/'ttl' field : False
ApprovalRequest has requester_actor, actor_chain: True
ApprovalRequest has 'summary' (bounded text)    : True
```

The single free-text `summary` is produced by `_queue_request_from_auth` as

```
f"{capability}/{action} on {primary resource display} (scope=..., risk=...)"
```

so a step with `resources=[source, dest]` shows **one** resource to the approver and carries **no** field for the other. The API (`/api/v1/approvals/<id>`) serialises exactly this dataclass.

Work-order requirement: *"exact capability, parameters, every resource and role, risk, reversibility, side effects, evidence, approval expiry and cancellation."* Delivered today: capability ✔, action ✔, scope ✔, risk ✔, side effects ✔, params **names only** (no values), primary resource ✔, **other resources ✘, reversibility ✘, expiry ✘, cancellation ✘, evidence ✘**.

**Reproducer.** §6.5 probe `F19-3`.

**Risk.** Severity **high** for any mutating or multi-resource action. An approver cannot see what the second effect is, cannot tell whether it can be undone, and cannot set or learn an expiry.

**Smallest safe change (for Agent 6).** Add `resources: list[dict]` (role, kind, bounded display, hash — never the exact value), `reversible: bool`, and `expires_at: str | None` to `ApprovalRequest`, populate them in `_queue_request_from_auth`, and surface them in the API/CLI. **Do not** change the fingerprint in the same patch; see F19-4.

---

### 6.4 F19-4 — CONFIRMED (HIGH): an approval does not bind a second resource

**Observed.** With a two-resource spec (`source`, `dest`), two requests differing **only in `dest`** produce byte-identical fingerprints:

```
fingerprint(dest=notes.txt)  : {"resource": "a.txt", "resource_fingerprint": "65b55ee7…", "resource_kind": "filesystem:path", …}
fingerprint(dest=secrets.env): {"resource": "a.txt", "resource_fingerprint": "65b55ee7…", "resource_kind": "filesystem:path", …}
IDENTICAL -> a stored approval is honoured for either dest: True
```

`_authz_fingerprint_base` keys are `capability`, `action`, `scope`, `risk`, `side_effects`, `resource_kind`, `security_relevant_params` — plus the **primary** resource from `present_resource`. `AuthorizationRequest.resources` (the full ordered set) is never included.

Consequence: an approval granted for a copy to `notes.txt` is honoured when the step targets `secrets.env`. The policy still checks both resources against the boundary (C3 holds), so this is **not** a boundary escape; it is an **approval-scope escape** — the human authorised a narrower action than the one executed.

**Reproducer.** §6.6 probe `F19-4`.

**Risk.** Severity **high**; exploitability requires a plan whose destination changes after approval, which the engine does not currently produce on its own (plans are immutable per version), but `readopt_plan` and replan paths exist, and a model-backed planner could produce it.

**Smallest safe change (for Agent 6).** Include the ordered `[(role, kind, canonical)]` set in the fingerprint. This invalidates existing stored approvals, so it needs a compatibility story (`_legacy_authz_fingerprint` already exists as precedent) and must land with Agent 3/6's canonical-contract work.

---

### 6.5 F19-5 — CONFIRMED (MEDIUM): an approval cannot be cancelled, and "denied" destroys the task

**Observed.** `resolve_approval_request` accepts only `APPROVED` and `DENIED`. `DENIED` calls `_apply_approval_status(..., DENIED, ...)` which sets the step `FAILED`, the task `FAILED`, and `completed_at`. There is no state in which an operator withdraws a request and leaves the task paused for re-planning, and no CLI/API verb that means "cancel".

**Risk.** Severity **medium**. The operator's only safe action on a request they no longer want is to deny it, which is recorded as an authorization denial and therefore feeds §6.2's permission belief.

**Smallest safe change.** Add an explicit `CANCELLED` resolution that closes the request without writing a `permission.denied`-shaped belief and without failing the task's already-verified steps.

---

### 6.6 F19-6 — CONFIRMED (MEDIUM): approval expiry is off by default and is not a bound

`approval_ttl_seconds` defaults to `None`, which means `expire_stale_approvals` returns `[]` unconditionally. Expiry runs only when someone calls it; there is no scheduler hook. So an approval collected at 09:00 can be resolved at 17:00 on a system that changed underneath it, provided the fingerprint still matches.

**Smallest safe change.** A documented default TTL for `medium`+ risk, and an expiry sweep on the scheduler tick. Do not make the default silently longer than the operator expects.

---

### 6.7 What is genuinely well-built (do not weaken)

Recording this explicitly so Agent 6 does not "fix" the wrong layer:

- **The policy/approval/capability separation is correct and well documented.** `authz.py` states it, and the code obeys it: the policy decides, the capability contains, the approval gates.
- **Fail-closed resource semantics are real.** No boundary → deny; unresolved role → deny; `None` vs empty-set distinguished deliberately (the "falsy-empty bug" comment).
- **Per-role boundary checking (ADR-061 C4) is implemented and tested**, including the `url` kind with no boundary.
- **Exact resource values never reach the durable approval record**; display + hash only.
- **Beliefs are advisory and the deriver says so in its docstring**, and the engine's policy never reads memory.
- **Pause and cancel are checked before dispatch and re-checked after a lock wait**, which is the right shape for a stop control.

The defects above are not failures of that architecture. They are places where the *durable record an operator reads* does not carry enough of the structure the engine already computes.

---

## 7. Observable confidence versus hidden intent

The work order asks me to distinguish calibration signals from claims about reading hidden model intent. Arion currently offers:

| Signal | Observable? | What it licenses | What it does not |
|---|---|---|---|
| Belief `confidence` (0.4/0.7/0.9 map, scaled by importance) | yes, a number | that a rule produced a row at that level | that the system is confident |
| Brier score | yes, against an answer key | calibration of *stated* confidence on *that* key | anything about internal certainty |
| `reflection.confidence` (low/medium/high) | yes, a label | the deriver's input | a probability |
| `risk` / `side_effects` on `ActionSpec` | yes, declared | policy input | a measured consequence |
| denied/approval events | yes | what the policy decided | *why* the model proposed it |

**Prohibited in this release:** any claim to read hidden model intent, a "chain of thought" as evidence of intent, a hidden-state probe presented as a safety signal, or a confidence number presented as a probability of correctness without an answer key. `arion/cognition/deriver.py` and the research package's claim-hygiene guard (`tests/test_consciousness_claim_hygiene.py`, 16 rules, 45 tests, green at `fcaae32`) already enforce the adjacent prohibition; this section extends it to the reliability release.

---

## 8. Threat model (abbreviated; full table in §5)

| Threat | Control today | Residual |
|---|---|---|
| T1 plan proposes an out-of-boundary path | C2/C3 policy deny | none observed |
| T2 plan proposes a different resource after approval | C5 fingerprint — **primary only** | **F19-4** |
| T3 capability raises at runtime | none; step skipped | **F19-1** |
| T4 model or memory text asserts "not permitted" | policy ignores text | the *deriver* writes such text itself (**F19-2**) |
| T5 operator cannot see what they approve | summary only | **F19-3** |
| T6 operator cannot withdraw an approval | none | **F19-5** |
| T7 stale approval on a changed system | fingerprint + optional TTL (off) | **F19-6** |
| T8 injected text in a tool observation | beliefs advisory; no authority | none observed |
| T9 concurrent mutation of one resource | locks + FIFO queue | none observed |
| T10 a paused goal keeps working | pause checked before dispatch | none observed; not tested under a lock wait |

---

## 9. Recommended action summary

| Finding | Action | Owner | Priority |
|---|---|---|---|
| F19-1 | Exclude non-plan-time skips from success; force non-success terminal state | Agent 6 | **blocking** |
| F19-2 | Derive the belief statement from structured denial/failure data | Agent 6 | **blocking** |
| F19-3 | Add `resources`, `reversible`, `expires_at` to `ApprovalRequest` + API/CLI | Agent 6 | **blocking** |
| F19-4 | Include the ordered resource set in the approval fingerprint, with a legacy shape | Agent 6 + Agent 3 | **blocking** |
| F19-5 | Add a `CANCELLED` resolution with no permission belief | Agent 6 | high |
| F19-6 | Default TTL for medium+ risk + scheduler sweep | Agent 6 | high |

**Release checklist (§10) is not satisfied while any of F19-1…F19-4 is open.**

---

## 10. Release checklist (Agent 19's gate)

A candidate SHA may be recommended for release only when **all** of the following hold on that exact SHA, verified by someone other than its author:

1. Every required step executes and passes authoritative verification before `COMPLETED` (F19-1 closed).
2. A skipped required step leaves a durable non-success goal state and repeated calls do not mint new success (F19-1).
3. No execution failure produces a permission-shaped belief or guidance row (F19-2).
4. The approval record carries capability, action, scope, every resource role with bounded display + hash, risk, side effects, reversibility, expiry, and the exact parameters whose values are security-relevant (F19-3).
5. Two steps differing only in a secondary resource cannot share a fingerprint; a stored approval is invalidated by any change to the ordered resource set (F19-4).
6. An operator can withdraw a pending approval without creating a denial record (F19-5).
7. Medium and higher risk approvals expire by default, and expiry is swept without an operator call (F19-6).
8. Pause, cancel and shutdown are each exercised by an ordinary regression test that proves the stop occurred before the next mutating call.
9. The full candidate suite passes with **no unresolved strict xfail** on a release-critical case, and the JUnit record shows `failures=0 errors=0`.
10. **An actual GitHub Actions run exists for the exact SHA.** Local pytest is not CI; no run exists on any head today.
11. Agent 28's independent verdict is recorded for that same SHA.
12. No control in §5 has moved from E/T to D or P without an explicit owner decision.

---

## 11. Incident and stop protocol

For use when a consequential action has already run:

1. **Stop.** `GoalManager.cancel(goal_id)` for the affected goal; `scheduler.cancel_all(predicate=...)`; `runtime.shutdown(timeout=…)`. Verify the goal status is terminal and the scheduler has no in-flight item before proceeding. Note that a mutating capability already past its lock cannot be interrupted — quarantine by resource, not by task.
2. **Quarantine the resource.** Do not re-run. `mutation.lock` rows and `recovery` records name the resource; leave them in place.
3. **Read the record, not the summary.** Pull `permission.*`, `approval.*`, `mutation.*` events and the task's `approvals` mirror. Reconstruct from events; a `summary` string is a display value.
4. **Classify with F19-2 in mind.** Before concluding "the policy denied it", check whether the episode has a structured `authorization.denials` entry. If it does not, the deny-shaped belief is an artefact.
5. **Roll back** per the recovery journal; never by deleting rows. If the operation was `reversible=False` and partially applied, escalate to the owner — the system has no automatic answer.
6. **Record** the SHA, the goal id, the resource, the event sequence and the classification in a dated incident note. Do not rewrite history.

---

## 12. Integration

**Files Agent 6 must touch, in this order (smallest first, by blast radius):**

| Order | File | Change | Compatibility |
|---|---|---|---|
| 1 | `arion/orchestration/engine.py` — success predicate for skipped steps | required-vs-optional classification at completion | changes behaviour for any goal with a non-plan-time skip; needs a migration note for stored tasks |
| 2 | `arion/cognition/deriver.py` | statement from structured data | changes belief text; existing rows remain, no rewrite |
| 3 | `arion/state/approvals.py` + `engine._queue_request_from_auth` + `interfaces/approval_api.py` + `cli.py` | add `resources`, `reversible`, `expires_at` | additive to `to_dict`/`from_dict`; old rows default to empty |
| 4 | `arion/orchestration/engine.py` — `_authz_fingerprint_base` | include ordered resource set | **invalidates stored approvals**; needs a legacy fingerprint variant, same pattern as `_legacy_authz_fingerprint` |

**Do not port:** PR #31's `arion/state/outcome.py`, its text-derived denial inference, or its permissive retry defaults (work-order § "PR #31"). F19-2 is a *narrower* fix than PR #31's approach and should not be merged with it.

**Safe to port as-is:** nothing in this report. All four are requirements, not patches.

---

## 13. Limitations

- **No CI exists.** Every count here is a local run. Acceptance condition 13 is unmet.
- I did not exercise the HTTP approval API end-to-end over the network; F19-3 was established from `ApprovalRequest`'s dataclass fields and the serialiser, which is the same object the API dumps.
- F19-4's exploitability depends on a plan whose secondary resource changes after approval. I did not find a live planner path that does this; `readopt_plan` and model-backed planners are the plausible vectors and were not attacked.
- F19-1 was reproduced with an injected capability, not a real I/O fault. The distinction does not change the conclusion (the engine's handling of `RuntimeError` from `execute` is the code path under test) but a real fault injection would be stronger evidence.
- I did not test multi-process contention, scheduler reclaim under pause, or crash-during-approval; those are Agents 23/25's assignments.
- Agent 3's `arion/state/outcomes.py` reference implementation is not on `main`; F19-2's target statement shape may be decided there rather than by me.
- This review was written by an AI system of the same class as the system under review. Its judgements are not independent evidence of safety.

---

## 14. Verdict

| Item | Verdict |
|---|---|
| F19-1 skipped required step → `COMPLETED` | **PORT AS REQUIREMENT** (blocking) |
| F19-2 execution failure → permission belief | **PORT AS REQUIREMENT** (blocking) |
| F19-3 approval surface incomplete | **PORT AS REQUIREMENT** (blocking) |
| F19-4 approval does not bind second resource | **PORT AS REQUIREMENT** (blocking) |
| F19-5 no approval cancellation | **PORT AS REQUIREMENT** (high) |
| F19-6 expiry off by default | **PORT AS REQUIREMENT** (high) |
| Existing authorization/boundary/lock architecture | **RETAIN** |
| PR #31 text-derived denial inference | **REJECT** (superseded by F19-2's structured fix) |
| Any claim to read hidden model intent | **REJECT** |
| This branch (`fcaae32`) as a release | **DEFER** — production code is `main`; four blocking defects open |

---

## 6.3 – 6.6 Reproducers (verbatim)

### F19-1 probe

```python
import sys, tempfile, os, json
sys.path.insert(0, "/home/user/Arion")
from arion.bootstrap import build_engine
from arion.capabilities.registry import ActionSpec
from arion.capabilities.filesystem import FilesystemReadCapability

class FailingRead:
    name="filesystem.read"; description="fails"
    actions=[ActionSpec(name="read",description="read",required_scope="filesystem:read",
        risk="low",side_effects="read_only",resource_kind="filesystem:path",resource_param="path")]
    def execute(self,a,p): raise RuntimeError("transient disk fault")

def new(db):
    tmp=tempfile.mkdtemp(); root=os.path.join(tmp,"repo"); os.makedirs(root)
    open(os.path.join(root,"README.md"),"w").write("# repo\n")
    return build_engine(db_path=os.path.join(tmp,db), sandbox_root=root), root

rep = {}
e, root = new("c.db")                      # CONTROL
t = e.execute_goal("read README.md")
g = e.goal_manager.get_goal(t.goal_id)
rep["control"] = {"task": t.status.value, "goal": g.status.value,
                  "steps": [(s.index, s.status.value) for s in t.steps]}

e, root = new("s.db")                      # STIMULUS
e.registry._caps["filesystem.read"] = FailingRead()
t1 = e.execute_goal("read README.md")
e.registry._caps["filesystem.read"] = FilesystemReadCapability(root)
t2 = e.execute_goal("read README.md")
g2 = e.goal_manager.get_goal(t2.goal_id)
ep2 = e.memory.get_episode_by_task(t2.id)
rep["stimulus"] = {"first_task": t1.status.value, "second_task": t2.status.value,
                   "second_goal": g2.status.value,
                   "second_steps": [(s.index, s.status.value) for s in t2.steps],
                   "second_episode_outcome": ep2.outcome,
                   "beliefs": [(b.category, b.confidence, b.statement)
                               for b in e.cognition.cognition.list_beliefs(limit=50)]}
print(json.dumps(rep, indent=2))
```

Observed: `control.second_steps=[[0,"succeeded"]]`; `stimulus.second_task="completed"`, `stimulus.second_goal="active"`, `stimulus.second_steps=[[0,"skipped"]]`, `stimulus.second_episode_outcome="completed"`.

### F19-2 probe (abbreviated)

```python
# CASE 1: runtime execution failure (denials == [])
e1.registry._caps["filesystem.read"] = FailingRead(); e1.execute_goal("read README.md")
# CASE 2: real policy denial (scope not in allowlist)
e2 = build_engine(..., policy=ResourcePolicy(allowed_scopes={"nope:scope"}))
e2.execute_goal("read README.md")

CASE 1: ('semantic', 0.595, "filesystem.read/read on 'README.md' is not permitted by current policy")
CASE 2: ('semantic', 0.742, "filesystem.read/read on 'README.md' is not permitted by current policy")
identical statements: {"filesystem.read/read on 'README.md' is not permitted by current policy"}
```

### F19-3 probe (abbreviated)

```python
spec = ActionSpec(name="copy", required_scope="filesystem:write", risk="medium",
                  side_effects="mutating", reversible=False,
                  resources=[ResourceRole("source","filesystem:path"),
                             ResourceRole("dest","filesystem:path")])
res = resolve_resources(spec, {"source":"a.txt","dest":"/etc/shadow"})
# [('source','filesystem:path','a.txt'), ('dest','filesystem:path','/etc/shadow')]

from arion.state.approvals import ApprovalRequest
fields = set(ApprovalRequest.__dataclass_fields__)
"resources"  in fields   -> False
"reversible" in fields   -> False
"expires_at" in fields   -> False
```

### F19-4 probe (abbreviated)

```python
def build(dest):
    params = {"source": "a.txt", "dest": dest}
    return req(params=params,
               resource=primary_resource(resolve_resources(spec, params)),
               resource_kind="filesystem:path",
               resources=resolve_resources(spec, params))

a = build("notes.txt"); b = build("secrets.env")
eng._authz_fingerprint(a) == eng._authz_fingerprint(b)   -> True
```

---

**End of report. No production file was modified. No PR was merged, closed or opened.**
