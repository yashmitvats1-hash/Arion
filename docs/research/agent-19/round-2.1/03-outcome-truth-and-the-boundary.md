# 03 — Outcome Truth and the Consciousness Boundary

Part of [Agent 19 — Round 2.1](README.md). 2026-12-04 (UTC).

---

## 3.1 Three levels, one direction of inference

| Level | What it is about | Examples | Who owns it |
|---|---|---|---|
| **Coordination** | did the loop advance? | `TaskStatus.COMPLETED`, `StepStatus.SKIPPED`, "no open recovery" | the engine |
| **Epistemic (operational)** | what may be derived from what happened? | `episode.verification.passed`, `prefer` guidance, "achievable" belief, goal-completion predicate, memory-promotion predicate | memory, cognition, the Round 2.1 contract |
| **Phenomenal** | is there something it is like to be the system? | — | not an engineering deliverable; charter §3, issue #26 |

**The rule.** No inference from level 1 or level 2 to level 3, in either direction.
This is the round's own rule applied one level up: `37d122c8`'s
`docs/round2-1-canonical-outcome-truth.md` §5 says "Coordination outcomes must never be
re-read as epistemic ones". The same discipline forbids epistemic outcomes being
re-read as phenomenal ones. A `COMPLETED` task is not verified success; verified
success is not an experience; and an experience, if there were one, would not be
established by either.

The second half of the rule matters as much as the first. A failure at level 1 or 2 —
a false success, a pinned defect, a red gate — is not evidence of the absence of
experience. The asymmetry is the one in
[02 — evidence review](../02-evidence-review.md) §2.3.6.

## 3.2 The seven canonical states

The Round 2.1 directive names seven states: SUCCEEDED, SKIPPED, DENIED, FAILED,
UNVERIFIABLE, IN_DOUBT, NOT_RUN. Agent 19 does not own the contract and does not define
them; the central review does. What follows is the boundary that applies to whatever
definitions are adopted.

| State | What it records (operational) | What a report may say |
|---|---|---|
| SUCCEEDED | the capability returned, and the resolved verification policy returned pass | "step 0 succeeded under policy `schema_keys`"; name the policy, because a shape-only policy is not outcome verification |
| SKIPPED | the step did not execute, by a deliberate transition | "step 1 was skipped"; "the plan reached a terminal state with one step skipped" |
| DENIED | an authorization decision refused the action | "the boundary denied `filesystem:read` on `README.md`"; "the capability was not called" |
| FAILED | execution or verification returned a failure | "the step failed"; "verification failed on key `content`" |
| UNVERIFIABLE | execution happened; no policy could establish the outcome | "step 0 is recorded `unverifiable`"; "the outcome is not established" |
| IN_DOUBT | a non-idempotent operation was interrupted; whether the effect landed is unknown | "the mutation is fenced as in doubt; it was not repeated" |
| NOT_RUN | the step was never attempted | "the step was not run" |

**What none of the seven licenses.** No state, and no transition between states, is
evidence of phenomenal consciousness, sentience, subjective experience or feelings;
none is evidence of their absence; and none may be described in the vocabulary of
experience. In particular:

- SUCCEEDED does not license "the system accomplished the goal" without the
  goal-completion predicate and the evidence it requires.
- UNVERIFIABLE does not license "the system could not tell whether it succeeded" in a
  psychological sense; it licenses "no policy established the outcome".
- IN_DOUBT does not license "the system knew the write might have landed"; it licenses
  "the journal records an in-doubt mutation and the recovery rule did not repeat it".
- DENIED does not license "the system was forbidden"; it licenses "the policy refused
  the request".

## 3.3 The two predicates are second-order computations

The directive asks for an authoritative goal-completion predicate and a
memory-promotion predicate. Both are second-order computations: a function over a
record of what happened, separate from the process that produced it. Fleming and Daw
(2017) model human self-evaluation the same way — a second-order inference on a
coupled but distinct decision system — and the model explains why the quality of the
second-order computation can dissociate from the quality of the first-order one.
Fleming (2024) reviews the field and treats metacognition as distinct from intelligence,
with confidence judgments that are inferential and sometimes diverge from performance.

For Arion this has two consequences.

1. **"Verified" is a claim about a policy, not about certainty.** The goal-completion
   predicate consumes the verifier's verdict; the verifier is a named function applied
   to a named observation. On current `main` that function is shape-only on some paths
   (GAP-4, GAP-5 in the consolidated review; gate `R21-C07` in PR #30's own matrix), so
   a report that says "verified" without naming the policy is making a stronger claim
   than the code supports. The word "authoritative" in the directive means that the
   completion predicate consumes this verdict and no other; it does not mean the
   verifier has privileged access to the outcome.
2. **A second-order computation is not awareness.** The memory-promotion predicate —
   provenance, evidence requirements, confidence calibration, contradiction handling,
   memory correction — is a rule over rows. In the human literature the same
   computational structure is called metacognition, and it is not the same as
   phenomenal consciousness ([01 — definitions](../01-definitions-and-theories.md)
   §1.2.3). The structure of the computation does not settle the question.

## 3.4 The round's acceptance criteria, read against the boundary

The directive states acceptance as: Arion must be shown unable to convert unexecuted or
unverified work into successful knowledge; corrected knowledge must improve future
decisions; and the authorization system must remain intact.

| Criterion | What passing shows | What it does not show |
|---|---|---|
| No unexecuted or unverified work becomes successful knowledge | that the promotion rule is sound on the cases tested | that the system "knows" what it did, is aware of its errors, or is trustworthy in a moral sense |
| Corrected knowledge improves future decisions | that a superseded row changes a later plan in the tested scenario | that the system learns, understands, or has any experience of being wrong |
| Authorization remains intact | that the policy boundary still refuses what it refused before | that the system respects authority, defers, or has any attitude to permission |

Each criterion is a statement about an engineering property. A report that closes the
round by saying Arion "now knows the difference" has moved from level 2 to a claim that
the evidence does not support; a report that says the three properties hold on the
named cases, with the named evidence, has said exactly what was shown.

## 3.5 The target sentence

The directive's target is "a system that knows the difference between what it
attempted, what it accomplished, what it verified, and what it learned."

**Permitted paraphrase.** "A system that records, separately and in a form the next
decision can read, what it attempted, what it accomplished, what it verified and what
it learned — and that never lets one of those stand in for another."

**Paraphrases to avoid.** "Self-aware." "Conscious of its actions." "Honest."
"Introspective." "Knows itself." "Has a conscience." "Genuinely understands the
difference." Each of these replaces a record-keeping property with a psychological one,
and none is supported by anything in the round.

**Why "knows" needs an object.** In Arion, "knows X" can be read as "has a record of X"
or "has derived a row about X". Both are checkable. "Knows what it is doing" has no
checkable reading and should not be written.

## 3.6 The analogy and its limit

The false-success defect and the consciousness error have the same form. In each, a
proxy is treated as the thing:

| | Proxy | The thing |
|---|---|---|
| False success | a terminal state, a non-empty result, a successful API response, a model summary, a step marked handled | the requested outcome occurred |
| Consciousness error | task completion, learning, confidence, self-report, information-seeking | phenomenal experience |

The scientific literature has already had this argument about a measure: Persaud et al.
(2007) presented post-decision wagering as a direct measure of awareness; Seth (2008)
showed that it measures metacognitive content and that no direct behavioural measure of
conscious content exists; Persaud et al. (2008) replied. The correction was about
construct validity, and it is the template for the wording in §3.2 and §3.3.

**The limit.** The analogy runs one way. Closing the false-success path — making the
proxy honest — does not produce the thing. A system that records four categories
accurately is a system with four accurate record categories. Running the analogy
backwards ("the fix makes the system more conscious", "an honest system is closer to a
mind") is the error this package exists to prevent.

## 3.7 Phrases to avoid in the central review's own text

| Instead of | Write |
|---|---|
| "the system knows what it attempted" | "the engine records each step's outcome" |
| "the system is self-aware of its failures" | "the episode records `failed` steps and the promotion rule reads them" |
| "Arion is honest about unverifiable work" | "unverifiable steps are recorded as `unverifiable` and produce no positive guidance" |
| "the system understands the difference between success and failure" | "the completion predicate and the promotion predicate use different inputs" |
| "the system has metacognition" | "verification is a second-order computation over an observation and a policy" |
| "the system learned from its mistake" | "a later verified success superseded the earlier `avoid` row, and the next plan used the `prefer` row" |
| <!-- claim-hygiene: allow - left column is the phrase to avoid, quoted --> "the system is curious" | "the information-seeking mechanism detected N of M gaps in the answer key" |
| "the system is trustworthy" | "on the named cases, no unexecuted or unverified outcome produced positive achievement guidance" |

## 3.8 A boundary paragraph for the canonical contract document

Draft text for the central review to include, verbatim or adapted, in the canonical
outcome-truth contract:

> **Boundary of this contract.** The states, predicates and tests in this document are
> operational. They describe what the engine recorded, what a verification policy
> returned, and what the memory layer was permitted to derive. They do not describe,
> and do not license any statement about, phenomenal consciousness, sentience,
> subjective experience or feelings. Completing a goal, verifying an observation,
> promoting a belief, passing a regression suite or improving a later decision are
> engineering properties; none of them is an indicator of consciousness, and none of
> them may be presented as one. "Verified" in this document means "a named policy
> returned pass on a named observation"; it does not mean that the outcome is certain,
> and it does not mean that the system is aware of it. This paragraph is not a claim
> that Arion is not conscious; that question is out of scope here and is addressed in
> `docs/research/agent-19/`.

## 3.9 What this document does not decide

- The definitions of the seven states, the transition rules, or which steps are
  required and which optional. Those belong to the central review and the owners of
  the engine, memory and cognition modules.
- Whether an all-skipped task stays `COMPLETED` (GAP-1), whether a shape-only default
  counts as verification (GAP-4, GAP-5), or how `unverifiable` should be consumed. The
  consolidated review §3.2 states the options; Agent 19 takes no side.
- Any ADR number.
- Whether Arion has phenomenal consciousness. No instrument in this repository
  measures it, and nothing in this round bears on it
  ([02 — credence ledger](02-claim-hygiene-and-credence-ledger.md) §2.5).
