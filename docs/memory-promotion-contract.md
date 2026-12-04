# Memory-promotion contract (canonical)

**Status:** in force (implemented) as of round 2.2.
**Owners:** shared contract for the memory layer (Agents 2, 3, 5), the belief layer (Agent 17), and every subsystem that writes durable knowledge.
**Code:** `arion/state/outcome.py` (outcome truth), `arion/memory/lifecycle.py` (episode record), `arion/memory/reflector.py`, `arion/memory/guidance.py`, `arion/cognition/deriver.py`, `arion/cognition/state.py` (reconciliation).
**Tests:** `tests/test_outcome_truth_round2_2.py`, `tests/test_redteam_outcome_chains.py`, `tests/test_false_success_regression.py`.

---

## 1. The rule

> Experience becomes knowledge only when the experience is evidence for the claim.

Concretely, three separate gates — all of which must pass — sit between a
finished task and a durable belief:

| Gate | Question | Owner |
| --- | --- | --- |
| **G1 Outcome truth** | Did the required work execute, and did verification establish the outcome? | `arion/state/outcome.py` |
| **G2 Episode honesty** | Does the recorded episode carry that outcome, the verification status, and the required/optional split? | `arion/memory/lifecycle.py` |
| **G3 Promotion** | Does this outcome license *this specific* claim (success, permission, or failure)? | `reflector.py`, `guidance.py`, `deriver.py` |

No component may skip a gate, and no component may infer a gate's answer from
another layer's summary (a task status, a reflection sentence, a completion
event, or a nonempty response).

---

## 2. Gate G1 — outcome truth (the only source of "did this work")

Seven outcomes, one definition each (`StepOutcome` / `TaskOutcome`):

| Outcome | Meaning | Learned from it |
| --- | --- | --- |
| `SUCCEEDED` | executed **and** verification established the postcondition | success knowledge **allowed** |
| `SKIPPED` | deliberately not executed | nothing positive, nothing about permission |
| `DENIED` | authorization/approval refused it | **permission** belief allowed |
| `FAILED` | executed/attempted, postcondition not achieved | reliability belief allowed ("fails (category)") |
| `UNVERIFIABLE` | executed, nothing established the outcome | nothing positive |
| `IN_DOUBT` | mutation may have applied; recovery required | nothing until recovery resolves |
| `NOT_RUN` | never dispatched | nothing |

Task verdict precedence: `IN_DOUBT` (any step) > `DENIED` > `FAILED` >
`UNVERIFIABLE` > `SKIPPED` > `NOT_RUN` > `SUCCEEDED`, evaluated over
**required** steps only — except `IN_DOUBT`, which is checked over all steps
because it makes the *world* uncertain, not just the plan.

`PlanStep.required` defaults to `True`. Optional steps may fail or be skipped
without falsifying completion; they never *create* success on their own.

---

## 3. Gate G2 — what an episode must record

An episode is the durable evidence record, so it must make over-claiming
impossible downstream. Required fields:

- `outcome` — `completed` **only** for a verified success; `denied` only for
  authorization evidence; everything else `failed`.
- `verification.passed` — indexes of steps that both executed **and** verified.
- `verification.unverifiable` — executed-without-verification indexes.
- `verification.outcome` / `verification_status` — canonical verdicts.
- `verification.required` / `verification.skipped_required` / `denied` / `in_doubt`.
- `plan_summary[*].outcome` and `plan_summary[*].required` — per-step truth.
- `failures[*].category` — `not_executed` for required work that never ran,
  `authorization` for refusals, otherwise the capability/provider category.

A required step that was skipped is recorded as a failure of the **outcome**
(category `not_executed`) without ever being described as executed.

---

## 4. Gate G3 — promotion rules

### 4.1 Positive success knowledge (`prefer`, "is achievable")

May be derived **only** when *all* hold:

1. episode `outcome == "completed"`, and
2. `verification.outcome ∈ {None, "succeeded"}` (None = legacy rows), and
3. `verification.passed` is non-empty, and
4. `verification.unverifiable` is empty, and
5. `verification.skipped_required` is empty.

Otherwise `build_guidance_for_episode` returns `None` and the reflector emits an
explicitly uncertain lesson ("completed without verified success … do not treat
as proven achievable").

### 4.2 Permission knowledge ("is not permitted")

May be derived **only** from authorization evidence:

- episode `outcome == "denied"`, **and**
- guidance `strategy == "defer"` (the authorization-layer marker).

An ordinary execution error is never permission evidence, even when its text
contains words like "denied". `DENIED` at G1 likewise comes only from the
denial marker set written by the authz/approval layer
(`arion/state/outcome.py::DENIAL_MARKERS`).

### 4.3 Failure knowledge ("fails (category)")

Allowed for executed failures. Category is the recorded failure category, so a
missing file teaches "fails (execution)", never "not permitted".

### 4.4 Silence

Skipped, unexecuted, unverifiable and in-doubt outcomes produce **no claim at
all** — neither positive nor permission. "We never tried" is not evidence about
the world, and manufacturing `avoid` from it creates a
skip → avoid → skip feedback loop.

---

## 5. Reconciliation (contradiction and correction)

Knowledge is a **current view**, not an append-only pile of observations.

- Every derived belief carries a canonical `subject_keys` provenance entry:
  `"<capability>/<action>|<resource>"`.
- Guidance is reconciled per subject at build time: **one active claim per
  subject**, newest evidence wins, a verified `prefer` wins a same-timestamp
  tie.
- Beliefs are reconciled per subject at persistence time
  (`CognitiveState.persist_belief`): inserting a claim supersedes any other
  ACTIVE claim about the same subject. The store's existing lineage logic
  (append-only rows, `superseded_at`, version bumps) preserves the history.
- Episodes and reflections are never deleted or rewritten, so the correction
  trail (what was believed, on what evidence, and when it changed) survives.

A later genuine success therefore **replaces** a stale failure claim while the
earlier failure episode, reflection and superseded belief row remain queryable.

---

## 6. What this contract does **not** claim

- It does not make memory authoritative. `Memory ≠ Authority` (ADR-012/013)
  still holds: guidance can only change what the planner *proposes*.
- It does not verify that a *goal* was achieved. Goal postconditions are not
  modelled (see round 2.2 report §R-1: resource substitution can satisfy a
  replanned goal whose target differs from the original description).
- It does not repair pre-ADR-060 episodes that recorded `unverifiable` as
  empty. Those rows are indistinguishable from verified successes by
  inspection; the `passed == []` arm still blocks the all-skipped subset.
- It says nothing about consciousness, identity or experience. This is an
  engineering contract about recorded outcomes.

---

## 7. Checklist for any new writer of durable knowledge

1. Did you compute the outcome with `arion.state.outcome` rather than reading a
   task status?
2. Does your episode record `passed` / `unverifiable` / `skipped_required`?
3. Is your claim licensed by §4.1, §4.2, or §4.3 — and by nothing weaker?
4. Does your belief carry `subject_keys` so it can be reconciled?
5. Can a skipped, denied, failed, unverifiable, in-doubt or never-run outcome
   reach your claim path? If yes, the gate is missing.
6. Add a permanent test that fails on regression — not an `xfail`.
