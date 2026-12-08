# Canonical Outcome Truth Contract — proposal

**Round 2.1 deliverable · Agent 17 · status: PROPOSED, no ADR number assigned**
**Baseline:** `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`
**Executable specification:** [`tests/outcome_contract_reference.py`](../tests/outcome_contract_reference.py)
**Regression gate:** [`tests/test_outcome_truth_contract.py`](../tests/test_outcome_truth_contract.py)
**Evidence:** [`docs/evidence/`](evidence/)

> **Freeze compliance.** No `arion/` module was modified. No ADR number is
> claimed. No branch was merged. No new subsystem is introduced. The reference
> predicate lives in `tests/` and is imported only by tests. This document is a
> proposal for the centrally-assigned implementation, not an implementation.

> **Scope note.** My assigned investigation is belief dynamics (§4 below and
> `docs/evidence/belief-dynamics.json`). The world-model implementation was
> **not** expanded. The contract sections are submitted because §7 of the
> directive requires every agent to submit them.

---

## 1. Why the current vocabulary cannot express the truth

Arion's `StepStatus` has five values (`state/models.py:79`): `PENDING`,
`RUNNING`, `SUCCEEDED`, `FAILED`, `SKIPPED`. Four distinct situations are
therefore forced into misleading labels:

| real situation | forced label today | consequence |
|---|---|---|
| authorization refused | `FAILED` | denial becomes an ordinary error → wrong belief |
| ran, outcome not established | `SUCCEEDED` | unverified work becomes verified success |
| non-idempotent effect unknown | `SUCCEEDED` or `FAILED` | either false success or unsafe retry |
| never reached | `PENDING` forever, or `SKIPPED` | indistinguishable from deliberate skip |

There is also **no required/optional distinction anywhere** in `PlanStep`. Every
step is implicitly equally necessary, so "optional step skipped" and "required
step skipped" are the same state.

## 2. Canonical step outcomes

Exactly one outcome applies to a step. Definitions are operational, not
aspirational: each is decidable from evidence Arion already persists.

| outcome | meaning | necessary evidence | licenses success? |
|---|---|---|---|
| **SUCCEEDED** | executed **and** the requested outcome was authoritatively verified | `capability.executed` **and** `verification.passed` under an outcome-establishing policy **and** no failure indicator in the result | **yes** |
| **SKIPPED** | deliberately not executed | `step.status == SKIPPED`, `skipped_reason` set, no execution event | no |
| **DENIED** | refused by a genuine authorization decision | a `permission.denied` or `approval.denied` event for this target | no |
| **FAILED** | attempted; the outcome did not occur | execution attempted and (`verification.failed` or error recorded or result reports failure) | no |
| **UNVERIFIABLE** | executed; nothing established the outcome | execution event, but no authoritative postcondition | no |
| **IN_DOUBT** | non-idempotent operation interrupted; effect unknown | an open `MutationRecovery` requirement | no |
| **NOT_RUN** | never reached | no execution, no denial, not an explicit skip | no |

**SUCCEEDED is deliberately stricter than today's `StepStatus.SUCCEEDED`.** Today
it means "returned without error and passed a shape check". Under the contract
it means "the requested outcome was established".

### 2.1 Transition precedence (normative order)

```
IN_DOUBT  >  DENIED  >  SKIPPED  >  NOT_RUN  >  FAILED  >  UNVERIFIABLE  >  SUCCEEDED
```

Rationale for each ranking:

1. **IN_DOUBT first.** An ambiguous non-idempotent effect outranks every other
   label. Calling it SUCCEEDED is a false claim; calling it FAILED invites an
   automatic retry that may duplicate the effect. It must be its own state.
2. **DENIED before FAILED.** A denial is a *policy decision*, not a malfunction.
   Collapsing them is what produces false permission beliefs (§4).
3. **SKIPPED before NOT_RUN.** An explicit skip carries intent and provenance;
   a step that was simply never reached does not. They must not be conflated.
4. **FAILED before UNVERIFIABLE.** A known failure is more informative than
   unknown.
5. **UNVERIFIABLE before SUCCEEDED.** Absence of verification is never consent
   to claim success.

### 2.2 Required vs optional

Add `requirement: {required, optional}` to `PlanStep`, **defaulting to
`required`** (fail closed). Until the field exists, every step must be treated
as required.

- A **required** step in any non-SUCCEEDED outcome **blocks completion**.
- An **optional** step in SKIPPED / NOT_RUN / FAILED / DENIED / UNVERIFIABLE does
  **not** block completion, and **never** contributes positive knowledge.
- **IN_DOUBT blocks regardless of optionality.** An ambiguous mutation is a
  safety hazard even if the step was optional.

### 2.3 Retry rule

`may_auto_repeat` is false when the outcome is IN_DOUBT, and false for a
non-`retry_safe` action that already executed. A non-idempotent action whose
answer was lost must be reconciled by a human or by an idempotent probe, never
blindly repeated.

## 3. The goal-completion predicate

```
COMPLETED(task) ⟺
      required_steps(task) ≠ ∅
  ∧ ∀ s ∈ required_steps(task):  outcome(s) = SUCCEEDED
  ∧ ∀ s ∈ all_steps(task):       outcome(s) ≠ IN_DOUBT
  ∧ no open MutationRecovery requirement for task
```

Derived achievement label (reporting only, never a success licence):

| condition | achievement |
|---|---|
| predicate holds | `achieved` |
| some required SUCCEEDED, some not | `partial` |
| no required SUCCEEDED | `unachieved` |
| any IN_DOUBT, or no required steps | `unknown` |

**Explicitly insufficient** (each is currently sufficient in some path):

- a model's summary of what it did;
- a successful API response (`http.get` returning at all);
- a non-empty result (`non_empty` policy);
- a well-shaped result (`schema_keys`, which is how HTTP 500 passes);
- a step being marked "handled" (`progress.py:272` counts
  `latest_succeeded | latest_skipped`);
- the absence of pending steps (`engine.py:~2994`).

### 3.1 Authoritative verification

A verification policy is **outcome-establishing** only if it constrains the
requested outcome rather than the result's shape. The contract adds one
conservative, implementable rule that needs **no new registry field**:

> A shape-only policy (`non_empty`, `schema_keys`) may never outvote an explicit
> failure indicator carried by the result itself.

Indicators are read from **typed fields only** — `status >= 400`, `ok is False`,
`success is False`, a populated `error` field. Never from free text: a body
containing the word "error" is not a failure. This closes the HTTP-500 class
while leaving `filesystem.read` + `schema_keys ["content"]` correct, because
obtaining content genuinely *is* that action's outcome.

### 3.2 Compatibility with existing intended behaviour

`tests/test_step_skipped.py::test_all_steps_skipped_completes_with_audit` pins
all-skipped → `TaskStatus.COMPLETED`. **This contract does not overturn it.**
Terminal state and achievement are different axes:

- `TaskStatus.COMPLETED` — scheduler fact: no work remains pending.
- `achievement` — epistemic fact: was the requested outcome established?

An all-skipped task is terminally COMPLETED with achievement `unachieved`. The
engine's terminal-state rule need not change; what must change is that
**achievement, not terminal state, gates knowledge**. A control test
(`test_terminal_state_rule_is_unchanged`) locks this in, and both suites pass
simultaneously.

## 4. The knowledge-promotion predicate

### 4.1 Positive achievement knowledge

```
may_promote_positive(task) ⟺
      COMPLETED(task)
  ∧ ∃ s ∈ required_steps(task): outcome(s) = SUCCEEDED
  ∧ that verification was authoritative and passed
  ∧ no step is IN_DOUBT
```

A failed, skipped, denied, unexecuted or unverifiable outcome **never** generates
positive achievement guidance — no `prefer` guidance, no "is achievable" belief,
no "reuse this plan" recommendation.

### 4.2 Permission beliefs — the central defect found this round

```
may_form_permission_belief(capability, action, resource) ⟺
    ∃ e ∈ events: e.kind ∈ {permission.denied, approval.denied}
                ∧ e targets (capability, action, resource)
```

**Error text is never admissible evidence.** Matching strings like "not
permitted" or "fail closed" is forbidden: a missing file, a timeout or a
malformed payload may contain such words with no authorization decision having
occurred.

**Measured violation** (`arion/cognition/deriver.py:73`): the deriver maps *all*
`avoid` guidance to `"... is not permitted by current policy"`. But `avoid` is
produced by two different paths in `memory/guidance.py` — genuine denial
(`strategy="defer"`, line ~213) **and** ordinary failure
(`strategy="alternative_action"`, line ~236). The deriver's own docstring claims
it distinguishes them (`avoid (failed) -> "X on R fails (category)"`); the
implementation does not.

Measured result, four failure causes:

| cause | genuine denial event | permission belief minted | correct? |
|---|---|---|---|
| missing file | no | **yes** | **NO** |
| network timeout | no | **yes** | **NO** |
| malformed result | no | no | yes |
| genuine policy denial | yes | yes | yes |

### 4.3 The operational cost — false knowledge reduces capability

This is the finding that makes the defect urgent rather than cosmetic
(`Q3_decision_effect`, `docs/evidence/belief-dynamics.json`):

1. `read pending.txt` fails because the file is absent.
2. The failure is misclassified → belief `filesystem.read/read on 'pending.txt'
   is not permitted by current policy`.
3. The file is then created. The objective is now genuinely achievable.
4. A new goal `read pending.txt` is planned. The stale `avoid` guidance makes
   the engine **skip** the step.
5. The task reports **COMPLETED** with **0 executions, 1 skip**.

`stale_avoid_blocked_real_work: true`. Arion has become permanently unable to
read a file it once failed to read, and reports success for doing nothing. The
false belief did not merely pollute a table — it **removed a capability**.

### 4.4 Provenance requirements

Every promoted belief must carry:

- `episode_ids`, `reflection_ids`, `guidance_ids` (already present);
- the **step index** and its **canonical outcome**;
- the **verification policy** and whether it was outcome-establishing;
- for permission beliefs, the **denial event kind and scope**;
- `requirement` (required/optional) of the supporting step.

A positive belief with no verified required step in its provenance is invalid
by construction and must be rejected at the writer, not filtered at the reader.

### 4.5 Confidence calibration

Confidence is capped by the **weakest evidence in the chain**, not by outcome
label alone:

| evidence | cap |
|---|---|
| all required steps SUCCEEDED, verified, no skips | 0.9 |
| any UNVERIFIABLE, or a required step skipped | 0.5 |
| goal not completed | 0.4 |
| any IN_DOUBT | 0.2 |

Today `_confidence` (`deriver.py:45`) computes
`base × (0.5 + 0.5 × importance)` — a function of *salience*, not of *evidence
quality*. An unverified success reaches 0.9 because it is labelled "completed"
and deemed important. Importance must never raise confidence above the evidence
cap.

### 4.6 Contradiction handling and correction

Measured: after a genuine verified success on `late.txt`, **four beliefs remain
active simultaneously** — the goal is both "achievable" and "failed", the action
both "achievable" and "not permitted by current policy".

Measured: `persist_belief` supersedes only on **strictly higher** confidence, so
a false belief at 0.9 cannot be displaced by contradicting evidence at 0.3
(`surviving_confidence: 0.9`, `correction_inserted: false`). The ratchet is
permanent.

Contract rule — direction of correction depends on **evidence**, not magnitude:

```
resolve(active, incoming):
    if no active revision:            insert(incoming)
    if incoming contradicts active:   supersede(incoming)      # even if lower
    if incoming cannot license success and incoming > active:
                                      adopt(active)            # may not raise
    if incoming > active:             supersede(incoming)
    else:                             adopt(active)
```

Contradiction is detected on the **logical target**
`(capability, action, resource)` plus the predicate asserted (achievable / not
permitted / failed), not on statement string equality — the current partial
unique index is keyed on `(category, statement)`, so two differently-worded
claims about the same target never meet.

## 5. Current code locations requiring correction

Ordered by leverage. Line numbers are baseline `8e490ef`.

| # | location | current behaviour | required correction |
|---|---|---|---|
| L1 | `cognition/deriver.py:73` | all `avoid` → permission belief | branch on genuine denial evidence; failures → failure belief |
| L2 | `memory/lifecycle.py:26-44` `episode_outcome_for` | `COMPLETED` → `"completed"`; denied only if denials **and** FAILED | derive outcome from achievement, not terminal state; denial independent of task status |
| L3 | `memory/reflector.py:67-71` | `"completed"` → "is achievable", confidence high | require verified required-step success |
| L4 | `memory/guidance.py:243-262` | `"completed"` → `prefer` from first declared resource | require a SUCCEEDED required step |
| L5 | `orchestration/engine.py:~2994-3011` | no pending → COMPLETED, then `_record_memory` | compute achievement; pass it to memory |
| L6 | `cognition/progress.py:272,391` | `handled = succeeded \| skipped` | required-step satisfaction, not "handled" |
| L7 | `cognition/store.py:233` `persist_belief` | supersede only on strictly higher confidence | evidence-directed resolution (§4.6) |
| L8 | `cognition/deriver.py:45` `_confidence` | salience-driven | cap by evidence quality (§4.5) |
| L9 | `state/models.py:79` `StepStatus` | 5 values | add DENIED, UNVERIFIABLE, IN_DOUBT, NOT_RUN |
| L10 | `state/models.py:96` `PlanStep` | no requirement field | add `requirement`, default required |
| L11 | `capabilities/registry.py` verification policies | shape-only accepts HTTP 500 | failure-indicator rule (§3.1) |
| L12 | `intelligence/planner.py:137-153` | unsupported verb → `filesystem.read` fallback | refuse unsupported intent instead of substituting a read |
| L13 | `memory/lifecycle.py:22` `_DENY_MARKERS` | defined, **never used** (dead code) | delete, or replace with event-based detection — never string matching |

**Smallest safe correction** (recommendation for the assigned implementer):
L1 + L2 + L3 + L4 together, without touching the engine's terminal-state rule.
That is four small, local edits in the memory/cognition layer; it converts the
majority of the 22 gates while leaving `test_step_skipped.py` green. L9–L11 are
the durable structural fix and should follow.

## 6. Interface conflicts with other agent branches

Audited against **latest candidate heads**, not the round-1 heads.

| PR | head (round 2) | moved since round 1? | conflict with this contract |
|---|---|---|---|
| #29 | `8bdff5fdcc` | **yes** (was `7c68303`) | **direct** — now edits `memory/reflector.py` and `memory/guidance.py`, i.e. L3/L4 |
| #28 | `32c945dbd5` | **yes** (was `89bfecf`) | docs only; its G1/GX gates overlap the promotion contract |
| #27 | `563f7f4daf` | no | `engine.py` in-doubt fence sits immediately before L5 |
| #25 | `7c3bce901a` | no | ancestor of #27; `state/intents.py` is the IN_DOUBT evidence source |
| #21 | `1bbad351f6` | no | its F01/F03/F04 gates overlap cases 01/02/06 |
| #16 | `9909988c45` | no | draft; natural home for the ADR registry |

### 6.1 The #29 collision, measured

PR #29 (Agent 11, resource governor) has added a "FALSE-SUCCESS GUARD" to
`reflector.py` and `guidance.py`. Two problems:

1. **Ownership.** The directive assigns the false-success patch to **Agent 6**.
   Two agents editing L3/L4 independently will conflict.
2. **Coverage.** Running my gate against PR #29's tree:

   ```
   baseline    : 27 passed, 22 xfailed          (exit 0)
   PR #29 head : 2 failed, 27 passed, 20 xfailed (exit 1)
   ```

   The 2 failures are `XPASS(strict)` — gates it genuinely fixed. It fixes
   **2 of 22**. Its guard fires only when `not succeeded_steps and skipped_steps`
   (all-skipped). It does **not** cover partial skips, HTTP 500, unverifiable,
   in-doubt, permission misclassification, contradiction, or the ratchet.

   Its `guidance.py` guard returns `None` only when there is no succeeded step;
   with one required step succeeded and another skipped, `prefer` is still minted.

**Recommendation:** extract #29's guard into the assigned Agent-6 patch, extend
it to the full predicate, and keep #29 scoped to the resource library. Do not
land a partial guard in a resource-governor PR — it makes the defect look
addressed while 20 invariants still fail.

### 6.2 CI is blocked by a permission, not by neglect

Correction to my round-1 report: PR #27's author **did** write
`.github/workflows/ci.yml` and documented that the push was rejected:

```
refusing to allow a GitHub App to create or update workflow
`.github/workflows/ci.yml` without `workflows` permission
```

`gh api repos/.../actions/workflows` still returns `total_count: 0`. The workflow
content is posted in that PR's description. **Landing it needs a human with
`workflows` scope** — it cannot be resolved by any agent, and no agent should
request credentials to work around it. Until then every result here is local.

## 7. Integration sequence preserving security boundaries

Each step is independently verifiable; none requires merging another branch early.

1. **Land CI** (human action, `workflows` scope). Blocks independent verification
   of everything else.
2. **Central ADR registry.** Four claimants to 064; allocate centrally. This
   document deliberately claims no number.
3. **Land the gates** — `test_outcome_truth_contract.py` +
   `test_false_success_knowledge_chain.py` + #21's register. No production
   change; establishes the measurement baseline.
4. **Assign L1–L4 to Agent 6 as one patch.** Absorb #29's partial guard. Success
   criterion: the affected gates XPASS and are converted to ordinary tests in
   the same PR, while `test_step_skipped.py` and all 27 controls stay green.
5. **Belief retraction (L7) and confidence caps (L8).** After step 4, so the
   system stops manufacturing the contradictions it must then retract.
6. **Structural vocabulary (L9–L11).** Additive enum values + `requirement`
   field + failure-indicator rule. Requires a migration note for stored plans.
7. **In-doubt reconciliation (#27 / #25).** Resolve F10 honestly first; the
   IN_DOUBT outcome depends on that journal being trustworthy.
8. **Planner intent refusal (L12).** Only after achievement gating, so refusing
   an unsupported verb no longer looks like a regression in completion rate.
9. **Resource governor wiring (#29), then world-model schema.** Both consume
   knowledge; both must wait until knowledge is trustworthy.

**Security boundaries preserved throughout:** `PermissionPolicy` remains the
sole authorization authority; no cognition or memory component gains
authorization power; the failure-indicator rule tightens verification and never
loosens it; `requirement` defaults to required (fail closed); IN_DOUBT never
auto-repeats. Steps 4–6 change what may be *concluded*, never what may be
*executed*.

## 8. Remaining unverified assumptions

Stated explicitly so they are not mistaken for findings.

1. **`requirement` does not exist.** Case 03 marks optionality via a
   `params["__optional__"]` convention understood only by the reference
   predicate. Production ignores it. The optional-step behaviour is therefore
   demonstrated **against the contract**, not against the engine.
2. **Case 07 is a constructed terminal state.** An empty verification policy
   passed through `run_task` is normalized to the registry default (correct
   ADR-060 behaviour). The genuinely unverifiable state is constructed and fed
   through the real `_record_memory`. It isolates the derivation layer; it is
   not an end-to-end reachable path today.
3. **Case 09 constructs the recovery row.** A real hard-crash reproduction is
   #21/#27's F10 probe, which I re-ran in round 1 (`BASEAA`,
   `recovery_records: 0`). My case asserts the *consequence* of an open recovery
   requirement, not the crash mechanism.
4. **The failure-indicator rule is conservative.** It reads known typed fields.
   A capability reporting failure through some other convention would not be
   caught. A registry-declared `outcome_establishing` flag is the durable fix.
5. **`promotion_verdict` trusts `verification.passed` as the verification
   signal.** If a policy is itself wrong in a way that produces no typed failure
   indicator, the contract inherits that error. §3.1 narrows this but does not
   eliminate it.
6. **No live-model runs.** Everything here is the deterministic spine. Model-
   proposed plans may reach these paths differently; #21's F02 covers one such
   case and remains open.
7. **Single-process, single-machine.** Concurrency and cross-process belief
   contention were not exercised this round.
8. **PR #28 and #16 were not executed** (docs only). Their claims are unverified
   by construction.
9. **The 2-of-22 measurement is against PR #29's current head.** If that branch
   moves again the number must be re-measured; the gate makes that cheap.
