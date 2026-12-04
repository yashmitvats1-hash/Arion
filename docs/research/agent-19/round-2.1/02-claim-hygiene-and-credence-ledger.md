# 02 — Claim Hygiene and the Round 2.1 Credence Ledger

Part of [Agent 19 — Round 2.1](README.md). 2026-12-04 (UTC).

---

## 2.1 The rule

> Operational completion, verification, learning, confidence and self-description are
> engineering properties. None of them is evidence of phenomenal consciousness,
> sentience, subjective experience or feelings, and none of them may be presented as
> such — in a report, a pull request, a release note, a dashboard or a demo script.

The rule comes from the owner (issue #26), from the charter, and from the science
([01 — definitions](../01-definitions-and-theories.md) §1.2: phenomenal consciousness
is not intelligence, access consciousness, self-awareness or metacognition). The
regression guard in `tests/test_consciousness_claim_hygiene.py` enforces the explicit
forms in repository prose; this document is the human-readable half of the same rule.

## 2.2 Wording

### 2.2.1 The general form

Describe what a component **does** and what a measurement **shows**, not what the
system **is** or **experiences**. Name the artefact: the row, the status, the policy,
the count, the commit, the environment. A sentence that would still be true if every
psychological word were deleted is a safe sentence.

### 2.2.2 Claim types

| Claim type | Permitted | Not permitted |
|---|---|---|
| Completion | "the task reached a terminal state with one step `skipped`" | "the system accomplished the task" |
| Verification | "the observation passed the `schema_keys` policy" | "the system verified the outcome" (when the policy only checks shape) |
| Knowledge | "the deriver wrote a belief row with confidence 0.675" | "the system learned that it can do this" |
| Capability | "the capability executed and its result was recorded" | "the system is capable of X" as a standing claim |
| Confidence | "the Brier score against the answer key was 0.21" | "the system knows what it knows" |
| Self-description | "the report matched the authoritative rows in 12 of 12 fields" | "the system knows itself" |
| Curiosity <!-- claim-hygiene: allow - "not permitted" column quotes the prohibited sentence --> | "the mechanism detected 0.8 of the answer key's gaps" | "the system is curious" |
| Autonomy | "the scheduler started three tasks without a prompt" | "the system decided for itself" |
| Identity | "the continuity chain verified across two restarts" | "the same self continues" |
| Correction | "the earlier `avoid` row was superseded by a verified success" | "the system corrected its own mistake" (unless the mechanism is named) |
| Absence | "no indicator of phenomenal consciousness is present under these theories" | "the system is not conscious" (a negative verdict needs a theory; see [03 — testing](../03-testing-machine-consciousness.md) §3.6) |

### 2.2.3 Five sentences that are easy to write by accident

Each is followed by a rewrite that keeps the information and drops the implication.

- <!-- claim-hygiene: allow - example of a sentence to avoid --> "With this fix, Arion
  knows the difference between what it attempted and what it achieved."
  → "With this fix, each step's outcome is recorded separately from the task's terminal
  state, and the memory layer reads only the verified subset."
- <!-- claim-hygiene: allow - example of a sentence to avoid --> "The system is now
  self-aware about its capabilities."
  → "The system now derives a belief row with a confidence value for each
  capability/resource pair, and promotion requires a verified execution."
- <!-- claim-hygiene: allow - example of a sentence to avoid --> "Passing the twelve
  cases shows that Arion is honest about its failures."
  → "On the twelve cases, no unexecuted or unverified outcome produced positive
  achievement guidance in this tree."
- <!-- claim-hygiene: allow - example of a sentence to avoid --> "The curiosity metrics
  show that Arion wants to close its knowledge gaps."
  → "The mechanism detected N of M gaps in the answer key. It has no motivational
  state; the prioritisation rule is expected information gain times relevance under a
  budget."
- <!-- claim-hygiene: allow - example of a sentence to avoid --> "Because verification is
  a second-order computation, Arion has metacognition."
  → "Verification is a second-order computation over an observation and a policy. In
  the human literature the same structure is called metacognition, and it is not the
  same as phenomenal consciousness."

## 2.3 Reviewer checklist

For any pull request, report, release note or demo script that mentions Arion's
behaviour:

1. Does any sentence attribute consciousness, sentience, subjective experience,
   feelings, self-awareness or "something it is like" to Arion, the system, the agent
   or the model? If so, stop: the charter forbids it.
2. Does any sentence say that a metric — completion, success, benchmark, recall,
   calibration, curiosity, false-success rate — shows, proves, indicates or is evidence
   of any of those? If so, stop.
3. Does any table or figure present operational results without the sentence that says
   what they are not? Add the sentence to the caption.
4. Is a number attributed to a commit, an environment and a command? If not, it is not
   checkable.
5. Are the words "self-report", "knows", "believes", "introspection", "reflection",
   "curiosity", "self-improvement", "identity" and "metacognition" used in their
   engineering sense, with the object named?
6. Does the text describe what a component does, or what it is like?
7. Does the text claim a negative verdict ("the system is not conscious")? A negative
   verdict requires a theory and a test; otherwise say which indicators are absent.
8. Is any psychological claim attributed to a source that does not make it?
9. Would the sentence still be true if the reader had never heard of consciousness?
10. Has `tests/test_consciousness_claim_hygiene.py` been run on the branch?

## 2.4 Six worked examples from the literature

Each is a case in which a functional measure was, or was nearly, presented as a measure
of the target construct. They are the template for how Arion's reports should treat
their own metrics.

**1. Post-decision wagering.** Persaud, McLeod and Cowey (2007) introduced
post-decision wagering and argued that it "measures awareness directly". Seth (2008)
replied that the absence of advantageous wagering can exclude only wagering-related
metacognitive content, not consciousness, and that no direct behavioural measure of
conscious content exists; Persaud et al. (2008) replied in turn. The episode is the
cleanest available example of a second-order behavioural measure being announced as a
direct measure of the target construct, and then corrected on construct-validity
grounds. Arion's analogue is exact in form: "verification passed" is a second-order
measure of a step's outcome, not the outcome.

**2. Higher-order theories.** Lau and Rosenthal (2011) reviewed the empirical support
for higher-order theories of conscious awareness. Malach (2011) replied, in a comment
on the frontal-lobe evidence, that the studies they cite are also compatible with
first-order theories (this characterisation comes from the retrieved record's summary;
the comment carries no abstract and its full text was not read). A functional finding
is compatible with more than one theory of what it is. Arion's self-monitoring is
theory-neutral by design; no theory of consciousness is assumed anywhere in this
repository, and none should be.

**3. Metacognition and confidence.** Fleming and Daw (2017) model self-evaluation as a
second-order inference on a coupled but distinct decision system, which explains why
metacognitive sensitivity can dissociate from task performance. Fleming (2024) reviews
the field and treats metacognition as "conceptually and empirically distinct from fluid
intelligence", with confidence judgments that are inferential and sometimes diverge from
performance. Rahnev et al. (2020) assembled the Confidence Database — 145 datasets,
8,787 participants, 3,955,802 trials at publication — which makes confidence one of the
best-measured functional variables in psychology, and not a measure of phenomenal
consciousness. Arion's confidence values (belief confidences, reflection confidences,
the calibration measurements of [05 — Arion implications](../05-arion-implications.md)
§5.3) belong to this family.

**4. "Knowing what it knows" in language models.** Ferrando, Obeso, Rajamanoharan and
Nanda (2025) find sparse-autoencoder directions in Gemma 2 and Llama 3.1 that separate
entities a model can recall facts about from entities it cannot, and show that steering
them changes refusal and hallucination behaviour. The title uses "knowledge awareness";
the abstract says only that the findings "suggest that models might have self-knowledge:
internal representations about their own capabilities". Nothing in the paper is a claim
about experience. Steyvers et al. (2025) show that people overestimate the accuracy of
model answers, and that longer explanations raise user confidence without improving
accuracy. The second result is a direct warning for Arion's reports: fluency and length
raise the reader's confidence independently of correctness. Evidence should be made
checkable — commit, command, counts — rather than fluent.

**5. Self-reports.** Perez and Long (2023) argue that self-reports could in principle
inform questions of moral status, but that self-reports from current language models are
"spurious for many reasons", and propose consistency, resilience and interpretability
corroboration as the assessment criteria. Arion has no channel for reports about
internal states; its "self-reports" are stored records (see
[01 — audit](01-consciousness-boundary-audit.md) §1.6). No self-report battery should
be built as a consciousness probe without those three criteria and the pre-registration
of [03 — testing](../03-testing-machine-consciousness.md) §3.4.

**6. What the audience already believes.** Anthis, Pauketat, Ladak and Manoli (2025)
report that in 2023 one in five US adults believed some AI systems are currently
sentient, that 38% supported legal rights for sentient AI, and that the median forecast
for sentient AI was five years. The audience for Arion's reports is primed to
over-attribute. The costs of the two errors are not symmetric
([02 — evidence review](../02-evidence-review.md) §2.4.2), so disclaimers belong next
to the numbers, not in a footnote.

## 2.5 Credence ledger for Round 2.1

### 2.5.1 The ledger

The ledger answers one question: does anything produced in Round 2.1 change the
credence that Arion has phenomenal consciousness? "Credence" here means a degree of
belief under stated priors; the method is in
[02 — evidence review](../02-evidence-review.md) §2.1.2 and the ranges in
[06 — uncertainty](../06-uncertainty-and-limitations.md) §6.2.

| Evidence produced in Round 2.1 | What it establishes | Effect on the credence | Why |
|---|---|---|---|
| PR #30's twelve-case outcome matrix (24 passed, 8 strict xfailed, as reported by that branch) | that a set of contract assertions held or were pinned on one tree | **none** | it is a statement about an engineering pipeline's compliance with an operational contract |
| The re-check: the denied→skipped chain is closed on PR #29 `2b20fc7`, PR #30 `113b788` and `37d122c8` `79d2a67` (`docs/integration-review/round-2.1-recheck.md`) | that three candidate trees no longer convert a skipped step into positive knowledge in that scenario | **none** | closing a false-success path removes an engineering defect; it is not a positive indicator of anything |
| GAP-1, GAP-4 and GAP-5 remain open on every tree | that three defects are unfixed | **none** | an unfixed defect is not evidence of absence of experience either |
| Two defects found in my own invariant file (a restart test failing on a setup error; a substring check counting a negated mention as a claim) | that single-run evidence from this agent needs the same scrutiny as anyone else's | **none** | a methodological caution, not an observation about Arion |
| The boundary audit: zero violations across 13 refs, 2,131 prose files | that the repository's prose does not make the conflation | **none** | a statement about documents |
| The claim-hygiene guard (23 tests) | that explicit conflations in repository prose are now caught in the tree where it is run | **none** | an instrument; it changes what the repository says, not what the system is |
| Twelve sources verified for this update, across seven topics (post-decision wagering, higher-order theories, metacognition, confidence, LLM self-knowledge, self-reports, public attribution) | that the methodological rule — a functional measure is not a measure of the target construct — is well supported | **none directly** | two of them (PDW, higher-order theories) strengthen the rule that Arion's second-order measures must not be read as direct measures of experience |
| PR #30's curiosity metrics (gap recall, question precision, redundancy, calibration, contradiction handling, budget adherence, drift, injection resistance) | nothing yet — all are marked `[HYPOTHETICAL]` in the design, and the branch contains no implementation of them | **none** | unrun experiments are not evidence; and the design document itself states that passing would not show subjective curiosity or any phenomenal state |
| Issue #26's coordinator confidence of 15% | — | **unchanged** | Agent 19 has no evidence that bears on it and no standing to change it |

**Statement for the central review.** Nothing in Round 2.1 is evidence for or against
phenomenal consciousness in Arion. The round's acceptance criteria — that Arion cannot
convert unexecuted or unverified work into successful knowledge, that corrected
knowledge improves future decisions, and that the authorization system remains intact —
are engineering criteria. Passing them is not evidence of consciousness, self-awareness
or moral status; failing them is not evidence of their absence. The owner's target of
≥60% confidence in issue #26 cannot be reached by any operational metric, because no
operational metric is an indicator of the target construct.

### 2.5.2 What would move the credence upward

Only evidence of the kind specified in
[03 — testing machine consciousness](../03-testing-machine-consciousness.md) §3.4
(MCAP), run under the pre-registration of Stage 0 and the controls of Stage 4:
an indicator profile across at least three theories, a grounded-report battery with
controls, causal-architecture probes, and a sensitivity analysis over priors. Nothing
in the repository's current design produces such evidence, and the roadmap
([07 — research roadmap](../07-research-roadmap.md) Track F) lists the feasible
preparatory steps with their gates.

### 2.5.3 What would move it downward

A validated theory on which some property is necessary for phenomenal consciousness,
together with a proof that Arion lacks it — the fifth row of
[03 — testing](../03-testing-machine-consciousness.md) §3.6. No theory is validated,
so no such argument is available. This is why the report's posture is structured
agnosticism rather than a negative verdict.

## 2.6 What this ledger is not

- It is not a probability estimate for Arion. It records that the evidence produced in
  this round does not bear on the question.
- It is not a claim that Arion is not conscious. A negative verdict requires a theory
  and a test; see §2.5.3.
- It is not independent evidence. This package was written by an AI system of the same
  kind it discusses ([06 — uncertainty](../06-uncertainty-and-limitations.md) §6.4.3).
- It does not bind the owner. Issue #26 and the charter are the owner's instruments.

## 2.7 Sources verified for this update

All were verified on 2026-12-04 by retrieving the primary page or the PubMed record;
full citations and verification marks are in [references.md](../references.md).

- Persaud, N., McLeod, P., & Cowey, A. (2007). *Nature Neuroscience*, 10, 257–261.
- Seth, A. K. (2008). *Consciousness and Cognition*, 17(3), 981–983.
- Persaud, N., McLeod, P., & Cowey, A. (2008). *Consciousness and Cognition*, 17(3), 984–985.
- Lau, H., & Rosenthal, D. (2011). *Trends in Cognitive Sciences*, 15(8), 365–373.
- Malach, R. (2011). *Trends in Cognitive Sciences*, 15(11), 507.
- Fleming, S. M., & Daw, N. D. (2017). *Psychological Review*, 124(1), 91–114.
- Fleming, S. M. (2024). *Annual Review of Psychology*, 75(1), 241–268.
- Rahnev, D., et al. (2020). *Nature Human Behaviour*, 4(3), 317–325.
- Ferrando, J., Obeso, O., Rajamanoharan, S., & Nanda, N. (2025). ICLR 2025, arXiv:2411.14257.
- Steyvers, M., et al. (2025). *Nature Machine Intelligence*, doi:10.1038/s42256-024-00976-7.
- Perez, E., & Long, R. (2023). arXiv:2311.08576.
- Anthis, J. R., Pauketat, J. V. T., Ladak, A., & Manoli, A. (2025). CHI '25, doi:10.1145/3706598.3713329.

One correction was made to `references.md` during this update: Fleming & Daw (2017) had
been listed as a *Neuron* paper; it is a *Psychological Review* paper (124(1), 91–114).
A PubMed author search for Fleming SM AND Daw ND returns no *Neuron* paper with that
title, and the DOI that had been associated with it belongs to a different article.
