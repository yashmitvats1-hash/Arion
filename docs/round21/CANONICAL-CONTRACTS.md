# ROUND 2.1 — Canonical contracts (proposal, not implemented)

**Author:** Agent 15 · **Date:** 2026-12-03 · **Baseline:** `main` `8e490ef`
**Status:** PROPOSAL. No production code was modified. No ADR number is
assigned — this awaits the central ADR registry.

Three contracts are specified here:

1. [Outcome contract](#1-canonical-outcome-contract) — the seven states.
2. [Completion predicate](#2-goal-completion-predicate) — when COMPLETED is legal.
3. [Knowledge-promotion predicate](#3-knowledge-promotion-predicate) — when
   experience may become reusable knowledge.

Each is written against what the code **actually does today**, measured, not
against what the documentation says.

---

## 0. What the shipped model can express today

Measured on `main` `8e490ef`:

```
arion/state/models.py:79   class StepStatus
    PENDING  RUNNING  SUCCEEDED  FAILED  SKIPPED          # five, not seven
arion/state/models.py:96   class PlanStep
    # no `required` / `optional` / `requirement` field
arion/intelligence/plan_schema.py:55  STEP_KEYS
    {intent, capability, action, params, verification, depends_on}
    # no requirement marker
```

Consequences, all reproduced:

| Required concept | Shipped representation | Consequence |
|---|---|---|
| `DENIED` | `FAILED` + a `permission.denied` audit event | recoverable only by joining events; the step itself cannot say "denied" |
| `UNVERIFIABLE` | `SUCCEEDED` with `verification is None` | indistinguishable from verified success at the step level |
| `IN_DOUBT` | `FAILED` + a `recovery_store` record + goal blocker | the step cannot express "effect unknown" |
| `NOT_RUN` | `PENDING` | conflates "not reached yet" with "will never run" |
| required vs optional | **nothing** | every step is implicitly required; an optional step is inexpressible |

**The contract below cannot be implemented without two schema additions.**
They are the smallest possible change and are listed first in the integration
sequence.

---

## 1. Canonical outcome contract

### 1.1 Definitions

Each state names **what is known about the world**, not what the tool said.

| State | Meaning | Evidence required to enter it | Effect on world known? |
|---|---|---|---|
| **SUCCEEDED** | The action executed **and** an authoritative postcondition established the intended effect. | Executed dispatch record + verification at strength ≥ `semantic` bound to the declared resource. | Yes, intended effect |
| **SKIPPED** | The action was deliberately **not dispatched**. Nothing was attempted. | A recorded skip decision with its reason and provenance (e.g. guidance id). | Yes — no effect |
| **DENIED** | An **authorization decision** refused the action before dispatch. | A durable `permission.denied` / `approval.denied` record naming scope, resource, reason, decider. | Yes — no effect |
| **FAILED** | The action was dispatched and returned an error, or its postcondition demonstrably did **not** hold. | Dispatch record + typed error category **or** failed postcondition. | Yes — no intended effect (partial effects possible) |
| **UNVERIFIABLE** | The action was dispatched and reported success, but **no authoritative check** established the effect. | Dispatch record + absence of a qualifying postcondition. | **No** |
| **IN_DOUBT** | A non-idempotent action was dispatched and the outcome is **unknown** (crash, timeout, lost acknowledgement). | Dispatch record + interruption evidence + durable recovery record. | **No** |
| **NOT_RUN** | The step was never reached (upstream failure, cancellation, interruption before dispatch). | Absence of a dispatch record. | Yes — no effect |

Two distinctions carry most of the safety weight:

- **SKIPPED / DENIED / NOT_RUN are non-attempts.** They produce *no evidence
  about the resource*. They must never generate capability guidance, positive
  or negative, about whether the action works.
- **UNVERIFIABLE / IN_DOUBT are attempts with unknown effect.** They must never
  be reported as success, and IN_DOUBT must never be auto-repeated.

### 1.2 Required vs optional

Add one field, defaulting to the safe value:

```
PlanStep.requirement: "required" | "optional" = "required"
STEP_KEYS += {"requirement"}
```

- **required** — the objective is not achieved unless this step SUCCEEDED.
- **optional** — the step may be SKIPPED, DENIED, FAILED, UNVERIFIABLE or
  NOT_RUN without blocking completion, **but** it may not contribute to the
  progress numerator, and it may not mint positive knowledge unless it
  individually satisfies the promotion predicate.

Default `required` is deliberate: an unmarked step must fail closed. A planner
cannot make work optional by omission.

### 1.3 Transition rules

```
NOT_RUN ──dispatch refused by policy──────────────► DENIED      (terminal)
NOT_RUN ──skip decision recorded──────────────────► SKIPPED     (terminal)
NOT_RUN ──dispatched, error / postcondition false─► FAILED      (retryable iff retry_safe)
NOT_RUN ──dispatched, ok, strength ≥ semantic─────► SUCCEEDED   (terminal)
NOT_RUN ──dispatched, ok, strength < semantic─────► UNVERIFIABLE(terminal)
NOT_RUN ──dispatched, non-idempotent, interrupted─► IN_DOUBT    (terminal, fenced)

FAILED ──retry, retry_safe=True, attempts < cap───► NOT_RUN
FAILED ──retry_safe=False────────────────────────► IN_DOUBT     (never auto-retry)
IN_DOUBT ──operator recovery adjudication─────────► SUCCEEDED | FAILED | NOT_RUN
SKIPPED ──explicit re-adoption after new evidence─► NOT_RUN
```

Prohibited transitions, each currently possible in some form:

| Prohibited | Why | Currently |
|---|---|---|
| `SKIPPED → SUCCEEDED` | nothing ran | `progress.py:272` counts skipped as handled → goal COMPLETED |
| `UNVERIFIABLE → SUCCEEDED` | no evidence | `write_verified` trusts the tool's own byte count |
| `DENIED → FAILED` (as the *only* record) | loses the authorization fact | step status is FAILED; denial lives only in events |
| `IN_DOUBT → NOT_RUN` automatically | may replay a partial effect | fenced today for non-retry-safe writes (a real defense) |
| `FAILED → SKIPPED → COMPLETED` | converts a failure into a success by avoiding it | **the central defect**, reproduced with no attacker |

### 1.4 Retry admissibility

A retry is legal only when **all** hold: the step is `FAILED` (not IN_DOUBT),
`spec.retry_safe` is true, `attempts < max_attempts` with `max_attempts`
clamped at rehydration, and the retry is recorded as a new attempt with its own
outcome. A `SKIPPED` step is not a retry — re-attempting it requires an explicit
re-adoption decision, which is the mechanism that makes correction possible
(§3.5).

---

## 2. Goal-completion predicate

### 2.1 The rule

Let `P` be the **authoritative latest adopted plan version**, `R` its required
steps, `O` its optional steps.

```
COMPLETED(task) ⟺
    (∀ s ∈ R : outcome(s) = SUCCEEDED)
  ∧ (∀ s ∈ R : strength(verification(s)) ≥ semantic)
  ∧ (∀ s ∈ R : postcondition_evidence(s) bound to declared_resource(s))
  ∧ (∄ s ∈ R : outcome(s) ∈ {SKIPPED, DENIED, FAILED, UNVERIFIABLE, IN_DOUBT, NOT_RUN})
  ∧ (∄ open recovery record for task)
  ∧ objective_postcondition(task.goal) = TRUE

COMPLETED(goal) ⟺
    COMPLETED(task of the adopted plan version)
  ∧ goal has no unresolved blocker
  ∧ no in-doubt mutation is outstanding for any resource the goal declared
```

`objective_postcondition` is an **independent check that the requested outcome
occurred**, not an aggregation of step statuses. For "read X" it is "the bytes
of X were obtained"; for "write X" it is "X now contains the intended content".
Where no independent check exists, the goal is **not** COMPLETED — it is
`UNVERIFIED` (a new terminal-but-not-successful disposition) or remains ACTIVE.

### 2.2 What is explicitly NOT sufficient

Each of these is currently sufficient in some path, and each is excluded:

| Not sufficient | Today |
|---|---|
| A model's summary of what it did | model planner output is validated for shape, not objective |
| A successful API response | HTTP 500 with a body passes `schema_keys` on `main` |
| A non-empty result | `non_empty` is `bool(result)`; `{"error": ...}` is truthy |
| A step marked *handled* | `progress.py:272` `handled = succeeded \| skipped` |
| The capability's own reported size | `write_verified` compares plan length to the tool's claim |
| All steps terminal | terminal ≠ achieved |

### 2.3 Optional steps

Optional steps never appear in the completion conjunction. They are recorded,
they may fail, and they contribute **zero** to the progress numerator. A goal
whose required work all SUCCEEDED and whose optional step was SKIPPED is
COMPLETED — and the episode must record the optional skip so it is never
mistaken for achieved work.

This case is currently **inexpressible** (no `requirement` field), so it cannot
be tested until the schema addition lands. Both facts are pinned by
`test_case03_*` in the regression suite.

### 2.4 Partial completion

Partial completion is **never** COMPLETED. Represent it as:

```
progress = |{s ∈ R : outcome(s) = SUCCEEDED ∧ verified}| / |R|
```

with `progress < 1.0` whenever any required step is not verified-successful.
A goal with partial progress stays ACTIVE (replannable) or becomes BLOCKED if
the missing work needs operator action. It must not become COMPLETED, and it
must not emit a positive episode.

Note the denominator is **required steps only** — adding optional steps must
not inflate progress, and adding cosmetic steps must not carry a goal to
completion (reproduced: a `list .` step carried a suppressed read goal to
COMPLETED).

### 2.5 Recovery and in-doubt mutations

An open recovery record for any declared resource **veto**es completion,
regardless of step statuses. Adjudication is an operator decision that
transitions IN_DOUBT to a known state; only then may completion be evaluated.
This is already substantially correct on `main` for non-retry-safe writes and
must be preserved, not redesigned.

---

## 3. Knowledge-promotion predicate

### 3.1 Verification strength (the missing primitive)

An ordinal attached to every observation:

| Strength | Meaning | Example policies |
|---|---|---|
| `self_reported` | the tool asserts its own effect | `write_verified`, `append_verified` as implemented |
| `shape` | the result has the expected structure | `non_empty`, `schema_keys` |
| `semantic` | the result satisfies a domain condition | `http_status_ok` (2xx), finite-JSON contract |
| `independent` | a separate observation of the world confirms the effect | re-read after write, inode/content digest check |

Measured today: `write_verified` is **`self_reported`**, because it compares the
plan's content length with the size the capability itself returned. A tool that
echoes the expected number passes with no I/O — reproduced.

### 3.2 Promotion rule

```
PROMOTE_POSITIVE(episode) ⟺
    episode.outcome = completed
  ∧ COMPLETED(task) held under §2.1
  ∧ min strength over required steps ≥ semantic
  ∧ objective_postcondition evidence is present and referenced
  ∧ provenance is complete (§3.3)
  ∧ no required step ∈ {SKIPPED, DENIED, FAILED, UNVERIFIABLE, IN_DOUBT, NOT_RUN}
```

If any conjunct fails, the episode may still be stored as **negative or neutral
experience**, but it may not produce:

- `prefer` guidance,
- an `"… is achievable"` belief,
- a positive `strategy_outcome` row,
- a consolidation whose importance implies success.

**The floor is per-channel, not per-narrative.** Measured on Agent 11's
candidate: the reflection *text* was softened to "produced no executed, verified
work" while `episode.outcome` stayed `completed` and a `strategy_outcome` row
stayed `succeeded`. Softening prose while leaving structured outcomes positive
does not satisfy this predicate.

### 3.3 Provenance requirements

Every promoted item must carry, and be able to resolve:

- `episode_ids`, `task_id`, `goal_id`, adopted `plan_version`;
- per-step `outcome`, `verification.policy`, `verification.strength`;
- declared `resource_kind` + canonical resource identity;
- the authorization decision reference (grant/denial), not inferred from text;
- `actor` and timestamp;
- for consolidations: the **independent** source set (§3.4).

An item whose provenance cannot be resolved is not promotable. Provenance is
not decoration — it is the input to the predicate.

### 3.4 Confidence calibration and contradiction

Confidence must be a function of **evidence quality and independence**, never
of repetition:

```
confidence = f(min_strength, corroboration_independence, recency)
```

Today `consolidation.py:142` computes
`importance = mean + 0.1 × (count − 1)`, so six copies of one claim reach maximum
salience. Repetition of a single source must contribute **zero** additional
confidence. Independence is established by distinct
`(task_id, resource_identity, observation_time)` with no shared upstream claim.

On contradictory observations for the same `(capability, action, resource)`:

1. **Retain both.** Never silently erase the loser.
2. Mark the claim `contested`; cap confidence below the promotion threshold.
3. Require an independent observation to resolve it.
4. Record the resolution with provenance to both sides.

### 3.5 Correction — the positive obligation

A later genuine success **must** be able to correct an earlier failure:

```
CORRECT(prior_failed, new_verified_success) ⟺
    same (capability, action, canonical_resource, objective_class)
  ∧ new observation satisfies PROMOTE_POSITIVE
  ⇒ supersede prior guidance with a provenance link to both episodes
  ⇒ re-enable dispatch (clear the avoidance that would skip it)
```

This is not optional. Measured today: after one transient failure, learned
avoidance suppresses **every** later attempt at task *and* goal level, even
after the target file genuinely appears. The objective is never re-attempted,
and the run reports `completed`. A system that cannot be corrected by evidence
has not learned anything — it has acquired a permanent prejudice.

### 3.6 Permission beliefs

```
PERMISSION_BELIEF(scope, resource) ⟺
    a durable authorization decision record exists
  ∧ it names scope, resource, reason and decider
  ∧ it is a denial (permission.denied / approval.denied)
```

**Never** from an exception, a timeout, a network failure, a malformed result,
or a missing file.

This is violated on `main` **and on every current candidate**. The deriver's own
docstring promises two rules:

```
arion/cognition/deriver.py:54-55
    - avoid (denied) -> "X on R is not permitted by current policy"
    - avoid (failed) -> "X on R fails (category)"
```

but the implementation has a single unconditional branch:

```
arion/cognition/deriver.py:72-78
    if g.category == "avoid":
        statement = f"... is not permitted by current policy"
```

and `avoid` is minted for **any** prior failure. Reproduced: reading a
nonexistent file yields error `not a file`, category `execution`, **zero**
authorization denials, zero `permission.denied` events — and the belief
`filesystem.read/read on 'absent-file.txt' is not permitted by current policy`.

The documented `avoid (failed)` rule is **not implemented**. This is the
cleanest single fix in the round: branch on the episode's authorization record,
not on the guidance category.

---

## 4. Minimal schema additions required

Ordered, smallest first. Neither adds a subsystem.

1. `StepStatus` += `DENIED`, `UNVERIFIABLE`, `IN_DOUBT`, `NOT_RUN`
   (`arion/state/models.py:79`). Existing five remain; `PENDING` becomes an
   alias of `NOT_RUN` for rehydration compatibility.
2. `PlanStep.requirement` (`arion/state/models.py:96`) + `STEP_KEYS`
   (`arion/intelligence/plan_schema.py:55`), default `required`.
3. `VerificationPolicy.strength` — derived from the policy, not declared by the
   proposer, so a planner cannot claim a stronger strength than the registry
   grants (same authority pattern as ADR-060 D4).

Everything else in this document is a predicate over those three additions.
