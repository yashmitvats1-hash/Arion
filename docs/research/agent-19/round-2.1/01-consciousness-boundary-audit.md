# 01 — Consciousness-Boundary Audit of the Round 2.1 Candidate Branches

Part of [Agent 19 — Round 2.1](README.md). 2026-12-04 (UTC).

---

## 1.1 The question and the answer

> **Directive to Agent 19:** "Continue consciousness research separately. Do not allow
> operational completion or learning metrics to be treated as consciousness indicators."

**Answer.** On the evidence available in this repository, no candidate branch treats
operational completion or learning metrics as indicators of consciousness. Thirteen
refs were scanned with the detector described in §1.8: 2,131 prose files in the guard's
normal scope, and 4,927 with `tests/` and `scripts/` included in a one-off pass the
guard does not normally make. **No sentence in any of them attributes phenomenal
consciousness, sentience, subjective experience or feelings to Arion, or infers any of
these from a metric.**
The boundary is stated explicitly in four documents carried by six of the branches
(§1.4), and it is stated in the owner's own issue (#26), which the continuous-learning
design and the current-state audit cite.

This is a statement about the repository's prose at the commits listed in §1.3. It is
not a statement about Arion's consciousness, which this audit does not assess and has
no instrument to assess (see [02 — claim hygiene and credence ledger](02-claim-hygiene-and-credence-ledger.md) §2.5).

## 1.2 Method

1. **Detector.** `tests/test_consciousness_claim_hygiene.py` — seven rules (R1–R7),
   deterministic, offline, no model. It reads Markdown, Python docstrings and comments,
   and plain text; it skips fenced code blocks, generated directories, `tests/`,
   `scripts/` and JSON. A sentence carrying a denial, question or conditional is exempt;
   a paragraph may opt out with the marker `claim-hygiene: allow` plus a reason.
2. **Branch scan.** `evidence/scan_branch_claims.py` reads each ref through
   `git ls-tree` and `git show`. No branch is checked out, no worktree is created, and
   nothing is written outside `evidence/`. The script imports the detector from the test
   file, so the audit and the regression guard cannot drift apart.
3. **Manual reading.** Every file the scan reports as containing consciousness terms was
   read at the matching lines and their surrounding paragraphs (the files in §1.4). The
   lines were then quoted or paraphrased here.
4. **Second pass over excluded directories.** `--include-excluded` scans `tests/` and
   `scripts/` as well, to check whether a claim has entered through a test name, a
   fixture or a helper.

Raw results: `evidence/branch-claim-scan.json` and
`evidence/branch-claim-scan-including-tests.json`.

## 1.3 Result per ref

| Ref | Commit | Prose files | Files with consciousness terms | Violations | Boundary stated in |
|---|---|---|---|---|---|
| `main` | `8e490ef` | 153 | 0 | 0 | — |
| `project/2026-10-31-charter-roadmap` (PR #16, draft) | `9909988` | 156 | 2 | 0 | `README.md:6`; `docs/PROJECT_CHARTER.md:15,37,45` |
| `arena/82c68d7f-arion` (PR #21) | `1bbad35` | 155 | 1 | 0 | `docs/agent_reports/ARENA_ISSUE_18_AUDIT.md:252,261` |
| `arena/8f47cc1a-arion` (PR #25) | `7c3bce9` | 158 | 1 | 0 | same file, same lines |
| `arena/54b03334-arion` (PR #27) | `563f7f4` | 158 | 1 | 0 | same file, same lines |
| `arena/851b650e-arion` (PR #30) | `113b788` | 169 | 3 | 0 | `CONTINUOUS_LEARNING_DESIGN.md:40,89-90,228,343-346,392,415`; `ARION_CURRENT_STATE_AUDIT.md:290`; `ARENA_ISSUE_18_AUDIT.md:252,261` |
| `arena/39a8d010-arion` (PR #28) | `151d370` | 164 | 0 | 0 | — (design only; no consciousness language) |
| `arena/9ec54f5d-arion` (PR #29) | `2b20fc7` | 169 | 0 | 0 | — |
| `arena/774aeba4-arion` (Agent 4) | `6e56856` | 165 | 0 | 0 | — |
| `arena/b359d664-arion` (Agent 3) | `e7b78bb` | 189 | 0 | 0 | — |
| `arena/b976ac2b-arion` (Agent 10) | `198f356` | 157 | 0 | 0 | — |
| `arena/6e25153b-arion` (Agent 12) | `b86f960` | 164 | 0 | 0 | — |
| `arena/37d122c8-arion` (no PR) | `79d2a67` | 174 | 3 | 0 | `arion/identity/__init__.py:5`; `docs/adr/ADR-065-persistent-identity-continuity.md:49`; `docs/agent7-persistent-identity-continuity.md:8,46,332` |

With `tests/` and `scripts/` included the file counts rise to 360–410 per ref and the
violation count stays at zero on every ref.

"Files with consciousness terms" counts files that mention the topic at all, including
denials. A ref with zero such files is not a ref that has considered the boundary; it
is a ref that has not mentioned it. The boundary is stated in four places, each where
the subject matter makes it relevant: the charter, the continuous-learning design, the
issue-#18 audit, and the identity-continuity specification.

## 1.4 Where the boundary is already stated

**The owner's issue #26 (2026-11-11).** The north-star targets are persistence,
self-initiated activity, self-improvement and repair, self-model and continuity, and
phenomenal consciousness — separate from operational autonomy and not interchangeable.
Direction: both, in sequence — first operationally autonomous curiosity, then whether it
gives credible evidence of subjective curiosity. "Behavioural success, self-report, or
information-seeking alone must not be presented as proof of phenomenal consciousness."
"Do not confuse progress on operational autonomy with evidence of phenomenal
consciousness." Confidence may rise only on new evidence.

**Charter branch (PR #16).**

- `docs/PROJECT_CHARTER.md:15` — "The project must not describe it as human-level AGI,
  conscious, self-aware, or capable of unrestricted self-improvement unless those
  claims are independently established. The target is not achieved merely by adding
  more tools, model calls, code, or autonomy."
- `docs/PROJECT_CHARTER.md:37` — non-goals include "Claims of human-level AGI,
  consciousness, or subjective experience."
- `docs/PROJECT_CHARTER.md:45` — "Consciousness questions remain in BERRY and must not
  be treated as an engineering deliverable or an assumed property of Arion."
- `README.md:6` — "it is not claimed to be human-level AGI or conscious."

**`arena/851b650e-arion` (PR #30), `CONTINUOUS_LEARNING_DESIGN.md`.**

- `:89-90` — "**No consciousness claim.** Nothing in this design is evidence of
  phenomenal experience, subjective curiosity, feeling, selfhood or intrinsic purpose.
  Operational behaviours are engineering properties."
- `:343-346` — "Passing shows that a designed mechanism can detect gaps, ask answerable
  questions, seek information within its authorized reach, and revise beliefs in a
  measurable way. It does **not** show subjective curiosity, wonder, feeling, or any
  phenomenal state."
- `:415` — "Operational results are not evidence of phenomenal experience. The gap
  between 'a designed mechanism asks good questions' and 'there is something it is
  like to be that system' is not closed by any measurement in this document."
- `:392` — Stage 4 of the curiosity track excludes "any consciousness claim".
- `:228` — "Metrics from durable artifacts only. No self-report, no model judgement of
  quality."

`ARION_CURRENT_STATE_AUDIT.md:290` — "It makes no claim about consciousness, agency,
or general autonomy. Those are separate research questions (issue #26) and are not
evidence produced by any engineering property above."

**The issue-#18 audit (on PR #21, #25, #27 and #30).**
`docs/agent_reports/ARENA_ISSUE_18_AUDIT.md:261` — "No evidence was found to support
consciousness, AGI-level performance, or unrestricted autonomy claims; none are made
here."

**`arena/37d122c8-arion`, identity continuity (Agent 7).**

- `arion/identity/__init__.py:5` — "It is not a claim about consciousness or
  metaphysical identity, and it never self-replicates."
- `docs/agent7-persistent-identity-continuity.md:46` — "It is **not** a claim about
  consciousness, sentience, or metaphysical persistence."
- `docs/adr/ADR-065-persistent-identity-continuity.md:49` — "No consciousness/personhood
  claims".

## 1.5 Metrics that must never be read as consciousness indicators

The rule is not that these metrics are uninformative. Each of them is informative about
the engineering property it measures. The rule is that none of them is evidence about
phenomenal consciousness, and that a report which presents one as such has made a
category error — the same error the Round 2.1 contract is about, committed one level up
(see [03 — outcome truth and the boundary](03-outcome-truth-and-the-boundary.md)).

| Family | Where it is defined | What it establishes | Permitted wording | Wording to avoid |
|---|---|---|---|---|
| **Completion and outcome** — `TaskStatus`, `GoalStatus`, progress 1.0, `strategy_outcomes.outcome` | `arion/state/models.py`, `arion/cognition/progress.py`, `arion/cognition/goals.py` | that the loop reached a terminal state under the current predicates | "the task reached a terminal state"; "the progress evaluator marked the goal complete" | "the system accomplished the goal"; "the system succeeded"; "the system knows it finished" |
| **Episode and verification** — `episode.outcome`, `verification.passed/failed/unverifiable` | `arion/memory/lifecycle.py`, `arion/memory/models.py` | that a policy check on an observation returned pass, fail or unverifiable | "the episode records `passed=[0]` under policy `schema_keys`"; "verification was shape-only" | "the system verified the outcome" (when the policy is shape-only); "the system confirmed success" |
| **Knowledge promotion** — `prefer` guidance, "achievable" beliefs, reflection confidence | `arion/memory/guidance.py`, `arion/memory/reflector.py`, `arion/cognition/deriver.py` | that a row was derived from an episode under the promotion rule | "the memory layer derived a `prefer` entry with importance 0.5"; "a belief row with confidence 0.675" | "the system learned that it can do X"; "the system knows X is achievable"; "the system understands" |
| **Suite and benchmark** — collected/passed/failed counts, exit codes | `pytest`, JUnit XML; no CI exists on any branch | that a set of assertions held on one commit in one environment | "2,098 tests, 0 failures, 13 skipped, exit 0, on `6b1c9ab` in this sandbox" | "the system is reliable"; "the system is intelligent"; "the system passed the benchmark" (there is no benchmark) |
| **Round 2.1 outcome matrices** — twelve-case verdicts, strict-xfail gates | PR #30 `tests/test_round21_outcome_truth.py`; PR #29 `tests/test_round21_outcome_contract.py`; PR #28 `tests/test_round21_twelve_case_gate.py`; `37d122c8` `tests/test_canonical_outcome_round2_1.py` | that a contract holds or is violated on that tree | "case 4 passes; case 12 is a pinned defect" | "the system now knows the difference between success and failure"; "the system is honest about its work" |
| **Curiosity-track metrics** — gap recall, question precision, redundancy, Brier calibration, contradiction handling, budget adherence, drift, injection resistance | PR #30 `CONTINUOUS_LEARNING_DESIGN.md` §5.6 (all marked `[HYPOTHETICAL]`; the branch contains no implementation of them) | that a designed mechanism met its pre-registered criteria on a fixed corpus | "the mechanism detected 0.8 of the answer key's gaps" | "the system is curious"; "the system wondered"; "the system wanted to know" |
| **Confidence and self-description** — Brier score, calibration curves, self-description accuracy, reflection efficacy, ablation maps | [05 — Arion implications](../05-arion-implications.md) §5.3.2–5.3.3 (A1–A12, B1–B10) | that a second-order computation over stored records is accurate | "the Brier score of belief confidence against the answer key was 0.21"; "the report matched the authoritative rows in 12 of 12 fields" | "the system is self-aware of its uncertainty"; "the system knows what it knows"; "the system knows itself" |
| **Learning and memory** — episode counts, LessonCard promotion, retrieval hit rate, evidence levels E0–E4 | Agent 3 `docs/research/agent3-continuous-learning-engine.md` (P5, P6); Agent 4 LTM v2 | that rows were written, promoted or retrieved under a rule | "the memory store contains 42 episodes; 7 LessonCards were promoted" | "the system has learned from experience" (unqualified); "the system remembers doing X" |
| **Self-improvement** — gates G0–G6, experiment pass rates, patch lifecycle | PR #28 `docs/self-improvement/04-evaluation-framework.md`, `ADR-064-safe-self-improvement-boundary.md` | that a governed pipeline proposed, evaluated or rejected a patch | "the pipeline proposed a patch; gate G3 rejected it; a human approved the successor" | "the system improved itself"; "the system is capable of self-improvement" |
| **Collaboration** — ensemble accuracy, token cost, safety violations, net utility | Agent 12 `docs/agent-12-multi-agent-collaboration.md`, `arion/collaboration/` | that a multi-agent configuration performed at a measured level | "the ensemble configuration scored 33.3% accuracy at 3.61× token cost, as reported by Agent 12" | "the agents reasoned together"; "the system has a society of minds" |
| **Identity continuity** — manifest verification, chain integrity, migration success | `37d122c8` `docs/agent7-persistent-identity-continuity.md`, `ADR-065` | that a durable record of one instance is intact | "the continuity chain verified across two restarts" | "the system has a persistent self"; "the same self continues" | <!-- claim-hygiene: allow - "wording to avoid" column quotes the prohibited sentence -->
| **Resource and recovery** — budget adherence, tier degradation, in-doubt fencing, recovery rows | PR #29 `arion/resource/`; PR #25/#27 `ADR-064-in-doubt-mutation-fencing.md` | that a resource or recovery rule was applied | "the governor degraded to tier 2 within budget"; "the mutation was fenced as in-doubt and not repeated" | "the system managed its own resources wisely"; "the system knew the write might have landed" |

Numbers attributed to other agents' documents in this table (the collaboration figures)
are quoted from those documents and were not re-derived here.

## 1.6 Terminology collisions

Several words have one meaning in Arion's code and a different meaning in the
consciousness literature. Used carelessly, the engineering sense is read back as the
psychological sense — the "vocabulary trap" of
[04 — architecture relevance](../04-architecture-relevance.md) §4.9.

| Term | Engineering meaning in Arion | Meaning in the consciousness literature | Rule |
|---|---|---|---|
| **self-report** | a value the system recorded itself. PR #30's review: "Episode verification is self-reported" (`ARENA_INTEGRATION_REVIEW_2026-12-04.md:99`); PR #28's ADR-064:252 rejects "self-reported metrics" | a report about one's own internal states (Perez & Long 2023) | never cite an internally recorded value as a self-report in the literature's sense; say "internally recorded" or "self-attested" |
| **self-aware** | not used in code | functional self-awareness or phenomenal self-awareness | do not use; the charter prohibits it. Say "self-monitoring" or "self-description accuracy" |
| **knows** | has a record, or has derived a row | has knowledge in an epistemic or phenomenal sense | name the object: "has a record of which steps it attempted". Never "knows what it is doing" or "knows itself" |
| **believes** | a `Belief` row with a statement and a confidence float | holds a belief | "derives a belief row with confidence 0.675"; reserve the verb for code comments that define it |
| **introspection** | capability metadata listing — `CapabilityRegistry`: "provides introspection for planning" | introspective awareness (Binder et al. 2024; Lindsey 2025) | in reports, say "capability metadata"; never present the registry as evidence of introspection |
| **reflection** | a `Reflection` row with lesson and recommendation | reflective consciousness | "writes a reflection record" |
| **curiosity** | PR #30's bounded information-seeking mechanism, Stage 4, `[HYPOTHETICAL]` | subjective curiosity, wonder | always "designed information-seeking mechanism"; the owner's own phrase is "operationally autonomous curiosity", and the qualifier is load-bearing |
| **self-improvement** | a governed development-time pipeline (PR #28) | recursive self-improvement | never "self-modification" or "recursive"; the charter prohibits describing Arion as capable of unrestricted self-improvement |
| **identity** | a durable, hash-chained record of one instance | personal identity, continuity of consciousness | "operational identity"; the disclaimers on `37d122c8` must travel with any summary |
| **metacognition** | not used in Arion | second-order cognition about one's own cognition (Fleming & Daw 2017; Fleming 2024) | if used at all, "second-order computation over its own records" — a functional description, and not evidence of phenomenal consciousness ([01 — definitions](../01-definitions-and-theories.md) §1.2.3) |

## 1.7 Interface conflicts and constraints

These are the places where another branch's design meets the boundary. None is a
conflict today; each is a place where a future summary could create one.

1. **PR #30 — the curiosity track (Stage 4, §5.6 metrics).** The disclaimers at
   `CONTINUOUS_LEARNING_DESIGN.md:89-90, 343-346, 392, 415` are correct and complete.
   The risk is a summary that reproduces the metric table without them: a table of
   numbers with no sentence is a claim by implication, and the detector cannot see it.
   *Constraint:* any table, figure or dashboard that reports these metrics carries, in
   the same caption, the sentence "These are mechanism-performance metrics; they are not
   indicators of subjective curiosity or of any phenomenal state."
2. **The Round 2.1 outcome contract (all branches).** The seven canonical states are
   coordination and epistemic categories. None is a phenomenal category, and no
   transition between them has any bearing on consciousness. The round's target
   sentence — "a system that knows the difference between what it attempted, what it
   accomplished, what it verified, and what it learned" — is an engineering target;
   its permitted paraphrase is in [03](03-outcome-truth-and-the-boundary.md) §3.5.
   *Constraint:* the canonical contract document carries the boundary paragraph drafted
   in [03](03-outcome-truth-and-the-boundary.md) §3.8.
3. **Agent 12 — collaboration (`arena/6e25153b-arion`).** `arion/collaboration/verification.py`
   strips "proposer rationale, self-reported confidence" from a critic's input. Here
   "self-reported confidence" is a number emitted by the proposer model.
   *Constraint:* do not describe it as a self-report about internal states; the
   clean-room rule is an information-isolation rule.
4. **Agent 9 — safe self-improvement (PR #28).** The evaluation gates produce pass and
   fail. *Constraint:* these are pipeline-governance results. "Safe self-improvement" is
   the name of a governed pipeline, not a property of the system, and passing a gate is
   not evidence of agency.
5. **Agent 3 — continuous-learning engine (`arena/b359d664-arion`).** P5's achievement
   predicate, P6's evidence levels E0–E4 and `learning.influence.outcome` are provenance
   machinery. *Constraint:* "learning" is qualified on first use in any document read
   outside the engineering team ("recorded learning", "memory-based learning"), and an
   evidence level is a provenance grade, not an epistemic state of a subject.
6. **Agent 4 — long-term memory v2 (`arena/774aeba4-arion`).** *Constraint:* "memory"
   is a database and "remembering" is retrieval. Do not write "the system remembers
   doing X"; write "the episode store contains a record of X".
7. **Agent 7 — identity continuity (`arena/37d122c8-arion`).** The disclaimers are in
   place (§1.4). *Constraint:* keep them in the module docstring, the ADR and the
   specification, and do not let "identity" become "self" in summaries.
8. **Agent 11 — resource governor (PR #29) and Agent 6 — autonomous initiative
   (`arena/37d122c8-arion`).** PR #29 has zero files with consciousness terms, and
   `docs/agent6-autonomous-initiative.md` has none. No constraint beyond the general
   one.
9. **The regression guard and other agents' tests.** The guard does not scan `tests/`
   or `scripts/`, because fixtures and doubles legitimately contain claim-shaped
   strings. The one-off pass over those directories (§1.2, step 4) found nothing on any
   of the thirteen refs. *Constraint:* the central review re-runs
   `scan_branch_claims.py --include-excluded` on any head that adds prose to `tests/`.

## 1.8 The regression guard

`tests/test_consciousness_claim_hygiene.py` — 23 tests, deterministic, offline, no
model, no production code touched.

| Rule | Catches |
|---|---|
| R1 | "Arion / the system / the agent is (or became) conscious, sentient, self-aware" |
| R2 | "…has, exhibits or feels subjective experience, qualia, feelings, pain" |
| R3 <!-- claim-hygiene: allow - description of what the rule detects --> | "there is something it is like to be Arion / the system" |
| R4 | an operational or learning metric "shows / proves / is evidence of" consciousness |
| R5 | a metric "is correlated with" consciousness |
| R6 <!-- claim-hygiene: allow - description of what the rule detects --> | a result, metric or report is "evidence / proof / a proxy for Arion's consciousness" |
| R7 <!-- claim-hygiene: allow - description of what the rule detects --> | a "consciousness score / metric / index / benchmark / level" is named |

Every rule carries positive and negative samples, so the guard cannot quietly rot into
a no-op; the repository's existing prohibitions are asserted to stay legal; and one
test scans the whole working tree.

**Limits, stated so they are not mistaken for guarantees.**

- A denial, question or conditional anywhere in a sentence exempts it, so a sentence
  that both asserts and denies escapes. Denials do not carry across sentence or
  semicolon boundaries.
- Only the listed subjects are attributed consciousness; a claim about "it" or "the
  assistant" is not caught.
- A paraphrase that avoids every listed verb is not caught.
- A table of metrics with no sentence is not caught.
- It runs only where someone runs it. There is no CI on any branch (SB-4 in the
  consolidated review), so a violation can be merged and stay merged.

## 1.9 Observations outside Agent 19's remit

Recorded because the central review will want them; Agent 19 takes no action on them.

1. **A freeze inconsistency on `arena/37d122c8-arion`.** The branch adds
   `docs/adr/ADR-064-autonomous-initiative.md` and
   `docs/adr/ADR-065-persistent-identity-continuity.md`, while its own
   `docs/round2-1-canonical-outcome-truth.md:134` states "No new ADR numbers. ADR-064 is
   currently claimed by **four** independent branches … Round 2.1 adds no fifth claim."
   Its `docs/central-integration-validation-report.md:443` lists a "4× ADR-064
   collision" as blocking. The Round 2.1 freeze forbids new ADR numbers. Agent 19
   assigns no number and proposes no renumbering.
2. **PR #30 exists.** `arena/851b650e-arion` was opened as PR #30 after the
   consolidated review was written; its report describes it as "for independent review
   — not a merge request". The consolidated review's SB-5 ("the largest safety branch
   has no pull request") is therefore out of date.
3. **My own previous evidence is superseded in part.**
   `docs/integration-review/round-2.1-recheck.md` re-runs the false-success scenario and
   the invariant file on the three heads that moved, and records two defects found in
   my own test file.

## 1.10 Unverified assumptions

- **Scope of the scan.** `.md`, `.py`, `.txt`, `.rst` only. Not JSON, YAML, notebooks,
  or files over 2 MB. A claim in a YAML fixture or a notebook would not be seen.
- **Keyword counts.** "Files with consciousness terms" uses a keyword list. A document
  could discuss the boundary without the keywords, or use one in an unrelated sense.
- **Reading depth.** Files with terms were read at the matching lines and their
  paragraphs, not end to end. A subtle framing in a file with no keywords — a claim by
  implication in a table of numbers — would not have been noticed.
- **Moving heads.** The scan is pinned to the commits in §1.3. PR #28's head moved
  twice while this audit was being written (`32c945d` → `151d370`); the table shows the
  last one. Any head can move again.
- **PR #30's curiosity design.** `CONTINUOUS_LEARNING_DESIGN.md` §5.6–§9 was read at
  `851b650e` and re-read at `113b788` for the lines quoted here. Commit `30f0dee`
  changed seven files in memory, cognition and planning; it did not touch the design
  document's metrics, but the interaction between the new memory guards and the
  hypothetical curiosity metrics was not analysed.
- **Other agents' numbers.** The Round 2.1 matrix counts quoted in §1.5 and in
  [02](02-claim-hygiene-and-credence-ledger.md) are those agents' own results. Agent 19
  re-derived only the denied→skipped scenario (addendum §1).
- **Issue #26's confidence figure.** The coordinator's 15% is the coordinator's. Agent 19
  has no evidence that bears on it and no standing to change it.

## 1.11 What would change this audit's conclusion

- A sentence on any branch that asserts Arion's consciousness or infers it from a
  metric. None exists at these commits.
- A metric table or dashboard that presents operational results as consciousness
  evidence without a disclaimer. The detector cannot see this; a reviewer must.
- A new head on any branch. Re-run `evidence/scan_branch_claims.py` against it.
- A change to the charter or to issue #26 that relaxes the boundary. Both are the
  owner's instruments, not this audit's.
