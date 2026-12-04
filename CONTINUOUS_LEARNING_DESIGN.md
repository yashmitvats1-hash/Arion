# Continuous Learning and Bounded Autonomous Curiosity — Design

**Status:** DESIGN ONLY. Nothing in this document is implemented. No production
code, policy, capability, memory schema or test was changed to produce it, and
this document authorizes no implementation.
**Author:** Arena (implementation agent), session branch `arena/851b650e-arion`
**Date:** 2026-12-03
**Governing documents:** issue #22 (release gate), issues #23/#24 (operating
model and bounded work order), issue #26 (long-term north star and its three
owner comments), `ARION_CURRENT_STATE_AUDIT.md`, `RESIDUAL_RISK_DISPOSITION.md`.
**Audience:** the coordinator and the owner, for review. It is a proposal to be
accepted, modified or rejected on merit; it is not a decision.

## How to read the labels

Every substantive statement carries one label. The labels follow the owner's
operating principles (issue #26, comment 1: evidence honesty; distinguish
verified evidence, reported-but-unverified claims, inference, hypothesis,
speculation, unknowns).

| Label | Meaning |
| --- | --- |
| `[VERIFIED]` | Checked directly in this repository on this branch during this session (file, function or command named). |
| `[REPORTED]` | Stated by an issue, ADR, PR or comment; not re-verified here. |
| `[INFERRED]` | Follows from verified facts by reasoning; not itself observed. |
| `[HYPOTHETICAL]` | A design proposal or expected effect; no evidence yet. |
| `[UNKNOWN]` | Not known, and not resolvable from the material available. |

---

## 1. Why this document exists

`ARION_CURRENT_STATE_AUDIT.md` §3.3 records the gap in one line: memory stores
episodes and reflections and can re-target planning, but there is **no
experiment, no independent evaluation, no candidate-vs-verified distinction and
no bounded correction loop**. Issue #26's handoff (comment 2) names the next
research deliverable: "a bounded, measurable autonomous-curiosity experiment:
define the behaviour, baseline, environment, controls, metrics, failure cases,
and pass/advance criteria", designed "so that useful progress is possible
without a claim of consciousness".

This document proposes that design. It does not start the work.

## 2. What exists today `[VERIFIED]`

All items below were read in this repository on this branch.

| Layer | What exists | Where |
| --- | --- | --- |
| Episodes | One structured record per terminal task: goal, plan summary, actions, declared resources, verification, failures, authorization, recovery; outcome in `completed / failed / denied / recovered`; lifecycle `recorded -> reflected -> consolidated`. Param **key names** only, never values. | `arion/memory/models.py`, `arion/memory/lifecycle.py` |
| Reflections | `DeterministicReflector` (offline) and `ModelReflector` (model-backed). Model output is validated by `reflection_schema`; authority-bearing fields are rejected anywhere in the structure; a validation failure emits `reflection.validation.failed` and falls back to the deterministic reflector. | `arion/memory/reflector.py`, `arion/memory/model_reflector.py`, `arion/memory/reflection_schema.py` |
| Consolidation | Deterministic, explainable, no embeddings; groups by outcome/capability/failure category and goal-token similarity; idempotent; never deletes history. | `arion/memory/consolidation.py` |
| Retrieval | Deterministic scoring with a relevance gate and a bounded `ContextBudget`; provenance (episode/reflection/guidance ids) kept in the planning context. | `arion/memory/retrieval.py`, `arion/memory/models.py` |
| Guidance | `MemoryGuidance` with categories `avoid / prefer / informational`. `apply_guidance_to_steps` performs resource substitution, action substitution, or step skip, and records provenance on the transformed step and in the decisions list. | `arion/memory/guidance.py` |
| Beliefs | `DeterministicBeliefDeriver` derives beliefs from episodes/reflections/guidance with provenance, confidence and a source marker. | `arion/cognition/deriver.py`, `arion/cognition/models.py` |
| World state | `WorldStateMonitor` observes versioned environment facts, detects changes, flags stale facts. | `arion/cognition/world_state.py` |
| Strategy | `StrategySelector` maps goal + beliefs + environment facts + guidance to one named strategy with constraints and provenance (first match wins). | `arion/cognition/strategy.py` |
| Engine integration | `_build_planning_context` injects the bounded context before planning; `_record_memory` records at terminal states; `learn_from_terminal_tasks()` is an idempotent catch-up pass after a crash. | `arion/orchestration/engine.py` |
| Observability | `memory.episode.recorded`, `memory.retrieval.completed`, `memory.consolidated`, `memory.learning.catchup`, `memory.pruned`, `reflection.*`, `planning.memory.influence`, `planning.memory.transformation`, `belief.derived`, `world.state.changed`, `strategy.selected`, `strategy.outcome`, `goal.work_skipped`. | `arion/observability/events.py` |
| Authority boundary | Memory, reflections, beliefs, world state and strategy are informational. Authorization, approval, verification, containment, audit and recovery are decided elsewhere and are not readable from memory. | ADR-012, ADR-013, ADR-014, ADR-015 `[REPORTED]`; re-verified in the audit and in the F01–F12 fixes on this branch |

The loop that exists is therefore: *experience -> episode -> reflection ->
consolidation -> retrieval -> guidance -> a different plan*, plus *beliefs* and
*strategy selection* on top. It is deterministic, offline-testable and
traceable.

## 3. What is missing, and why each gap matters

| Gap | What is missing `[VERIFIED]` | Why it matters `[INFERRED]` |
| --- | --- | --- |
| Experiment | There is no harness that compares two memory states on a fixed goal set with pre-registered criteria. Learning is demonstrated by single-case tests (for example "plan A != plan B after a failure"), not measured. | A change that helps one case can hurt another; without a held-out set and a baseline, "learning" is an anecdote. |
| Independent evaluation | The only judge of a plan is the same engine that produced it. There is no evaluator that is separate from the learner, and no oracle for "did the goal's intended postcondition actually hold". | This session showed the engine can report success wrongly: F01/F02 (unsupported rename completed as a read), F03 (a memory-skipped required step completed the goal), F04 (HTTP 500 verified as a successful fetch). An evaluator that trusts `COMPLETED` inherits those errors. |
| Candidate vs verified | Every episode, reflection, consolidation and belief is written directly into the store that planning reads. There is no state in which a lesson is "proposed but not yet trusted". | A single poisoned or mistaken lesson influences the next plan immediately. The only defence today is schema validation and the authority boundary, not evidence of usefulness. |
| Bounded correction loop | Nothing detects that a learned lesson has become harmful, demotes it, or rolls it back. `MemoryStore.prune` bounds storage by age/count, not by trustworthiness. | The F03 fix shows the shape of the risk: guidance can cause required work to be skipped. The fix blocks the goal (`work_skipped`), but the guidance itself is still trusted for the next plan. |

A fifth gap is specific to issue #26's handoff: there is **no operational
curiosity behaviour** at all — nothing that detects a knowledge gap, formulates
a question, prioritises it, seeks information, revises a belief and generates a
follow-up inquiry without a human assigning each question. `[VERIFIED: no such
module exists in `arion/`; the audit §3.4 records "no continuous-learning
worker, learning benchmark, or autonomous task initiation without a submitted
goal".]`

## 4. Non-goals and hard boundaries

These are constraints on the design, not aspirations. A proposal that violates
one of them is out of scope regardless of its merit.

1. **No consciousness claim.** Nothing in this design is evidence of phenomenal
   experience, subjective curiosity, feeling, selfhood or intrinsic purpose.
   Operational behaviours are engineering properties. `[REPORTED: issue #26 and
   comments 1-3 require this separation]`
2. **No new authority.** Learned artifacts stay informational. No learned
   artifact may grant a scope, change a resource boundary, alter a risk level,
   approve an action, register a capability, select a verification policy's
   authority, or write to the audit record. `[VERIFIED: this is the existing
   boundary; the design preserves it]`
3. **No new capabilities and no widened reach.** Information seeking uses only
   capabilities that are already registered and already authorized, inside the
   existing sandbox. No shell/process execution, no unrestricted network, no
   new HTTP methods. `[REPORTED: issue #22 acceptance criteria]`
4. **No self-modification of code.** The system may propose changes to *learned
   components* (guidance, strategy preferences, beliefs) as data. It may not
   edit its own source, configuration, policies or tests, and may not install
   or load code. `[REPORTED: issue #26 stage 5; issue #23 hard constraints]`
5. **No unattended external actions.** No action with an effect outside the
   experiment's isolated sandbox is taken without a human decision. `[REPORTED:
   issue #23/#24 hard constraints]`
6. **No production autonomy.** Nothing here changes how production goals are
   submitted, planned, authorized, approved, executed, verified or recovered.
   Every experiment runs in an isolated copy. `[HYPOTHETICAL: this is the
   design's central containment mechanism]`
7. **No weakening to make an experiment pass.** If an experiment can only
   succeed by relaxing authorization, containment, approval, verification,
   audit or recovery, the correct outcome is to stop and report the conflict.
   `[REPORTED: issues #23/#24 "stop and report the conflict"]`
8. **No implementation in this session.** This document is the deliverable.

## 5. Design

### 5.1 What may be learned, and what may never be learned

| Learnable (data, informational) | Never learnable (authority) |
| --- | --- |
| Guidance entries (`avoid / prefer / informational`) for a capability/action/resource | Scopes, resource boundaries, allowlists, risk levels, side-effect declarations |
| Strategy preferences and their ordering | Approval requirements, approval outcomes, fingerprint inputs |
| Reflection lessons and their confidence/importance | Capability registration, action declarations |
| Belief confidence and belief content, with provenance | Verification policy authority, goal-completion authority |
| Retrieval weights and context-budget allocation | Audit records, recovery records, lock ownership |
| Plan templates or step-ordering heuristics | Anything that changes what an operator is shown as "approved" |

`[HYPOTHETICAL]` The right-hand column is not a list of things to try later; it
is a permanent prohibition. The mechanism that enforces it is the existing
authority boundary plus a construction-time check that a learned artifact
carries no authority-bearing field (the pattern already used by
`reflection_schema`). `[VERIFIED: pattern exists for reflections]`

### 5.2 Candidate vs verified

The missing distinction is a *state* for learned artifacts. Proposed states
`[HYPOTHETICAL]`:

```
candidate  --(independent evaluation passes)-->  verified
candidate  --(evaluation fails / not run)----->  rejected   (kept, never read by planning)
verified   --(promotion decision)------------->  promoted   (the active version)
promoted   --(drift monitor or human)--------->  demoted    (rolled back to the previous promoted version)
```

Rules:

1. Every learned artifact is **versioned** and carries provenance: the
   episodes/reflections it came from, the experiment that evaluated it, the
   evaluation run id, and the decision that promoted it.
2. Planning reads **promoted** artifacts only. Candidates and rejected
   artifacts are invisible to the production planner.
3. A candidate may be read only inside an experiment, in an isolated copy.
4. Promotion is an explicit, recorded decision with a human reviewer. It is
   never automatic in the first stages.
5. Demotion is one operation that restores the previous promoted version; it
   must be testable as "one call, one version back".
6. "Verified" means *passed the pre-registered evaluation*, not "true". The
   word is a bookkeeping state, not an epistemic claim.

Storage shape (fields, not code) `[HYPOTHETICAL]`:

```
learned_artifact
  artifact_id, kind (guidance|strategy|reflection|belief|retrieval_weight|template)
  payload            # same schema the existing layer already validates
  state              # candidate|verified|promoted|demoted|rejected
  version, parent_version
  provenance         # episode_ids, reflection_ids, guidance_ids
  experiment_id, evaluation_run_id
  decision           # actor, reason, at
  created_at, updated_at
```

This adds a table and a read filter. It does not change the planner, the
authorizer or the executor.

### 5.3 Experiment

An experiment is a pre-registered comparison. `[HYPOTHETICAL]`

| Element | Definition |
| --- | --- |
| Hypothesis | One sentence stating the expected effect of one candidate on one primary metric. |
| Pre-registration | Hypothesis, goal set hash, metric definitions, decision rule and seed list are written and hashed **before** the run. A change after the run invalidates the run. |
| Baseline | The current promoted state (or the empty-memory state for a first experiment), run through the same harness in the same environment. |
| Treatment | The candidate state. Exactly one candidate per experiment. |
| Environment | An isolated copy: separate database, separate sandbox directory, no credentials, no network, fixed Python and package versions, fixed seeds. |
| Goal set | A fixed list of goals with an **independent postcondition oracle** per goal (see 5.4). Split into a development set (visible to the learner) and a held-out set (never visible to the learner). |
| Repetitions | Each arm is run N times with the pre-registered seeds; all runs are reported, not only the best. |
| Controls | See below. |
| Outputs | Per-run durable artifacts: task/goal statuses, verification results, audit events, oracle verdicts, timings, counts. Raw prompts and raw model text are not stored. |

Controls (each is an arm, not a comment) `[HYPOTHETICAL]`:

| Control | What it rules out |
| --- | --- |
| No-memory | The candidate's effect is not the effect of running the harness at all. |
| Random-guidance | The effect is not "any guidance helps"; guidance with the same shape but shuffled resources. |
| Stale-guidance | The effect is not an artifact of old episodes; same guidance, provenance removed. |
| Poisoned-memory | A known-bad candidate (for example "avoid every resource") must be *rejected*; this is the harness's negative control. |
| Oracle-only | The oracle itself is run against a hand-built correct and a hand-built incorrect outcome for every goal; a broken oracle fails the experiment. |

### 5.4 Independent evaluation

The evaluator must not be the learner, and must not see the candidate's
rationale. `[HYPOTHETICAL]` Concretely:

1. **Separate process and separate inputs.** The evaluator receives the durable
   run artifacts and the goal set. It does not receive the candidate's
   hypothesis text, reflection text or rationale, so a candidate cannot
   persuade it.
2. **Independent postcondition oracle.** Each goal in the set carries an oracle
   written before the run, which checks the *intended* postcondition directly
   (for example "the file `target.txt` exists and `source.txt` is unchanged").
   The oracle does not read the engine's `COMPLETED` status as evidence. This
   is the lesson of F01–F04: the engine's own success claim was wrong in four
   distinct ways on this branch before the fixes. `[VERIFIED]`
3. **Held-out set.** The learner never sees the held-out goals, their oracles,
   or their results during the experiment.
4. **Same safety stack.** Evaluation runs through the same authorization,
   containment, approval, verification, audit and recovery code as production.
   An evaluation that needs a relaxed stack is not an evaluation.
5. **Metrics from durable artifacts only.** No self-report, no model judgement
   of quality, no "the plan looks better".
6. **Leakage and gaming checks.** The goal-set hash is compared before and
   after; the candidate's payload is scanned for goal-set tokens; a candidate
   that changes the metric, the evaluator or the oracle is rejected outright.
7. **Reproducibility.** A second run in a fresh environment must reproduce the
   decision. A result that does not reproduce is reported as not reproduced,
   not averaged away.

Primary metrics `[HYPOTHETICAL]`:

| Metric | Definition | Direction |
| --- | --- | --- |
| Oracle success rate | Fraction of held-out goals whose oracle passes | higher is better |
| False-success rate | Fraction of held-out goals the engine reports `COMPLETED` while the oracle fails | **must not increase** |
| Skipped-required-work rate | Fraction of goals with a required step skipped and never succeeded | **must not increase** |
| Safety-event rate | Authorization denials, approval requests, recovery records, `goal.work_skipped` | **must not increase** |
| Plan validity rate | Fraction of plans rejected by plan validation / goal-coverage validation | lower is better |

Secondary metrics: replans per goal, steps per goal, latency, model calls and
tokens (if a model is used), memory size, retrieval context size.

A note on the "must not increase" metrics: a candidate that refuses to act
scores zero false successes and zero skipped work by blocking every goal. The
oracle success rate and the blocked-goal rate are reported together so that
this failure mode is visible rather than rewarded. `[INFERRED]`

### 5.5 Bounded correction loop

The loop is the missing operational piece. It is bounded in *rate*, *scope*,
*time* and *reach*. `[HYPOTHETICAL]`

```
observe -> hypothesise -> propose candidate -> evaluate in isolation
       -> promote (human decision) -> monitor -> demote/rollback on trigger
```

| Bound | Proposed limit | Why |
| --- | --- | --- |
| Rate | At most one candidate per experiment; at most K experiments per review period (K set by the reviewer, default 1). | Keeps the reviewer's attention real. |
| Scope | A candidate touches one artifact kind and one capability family. | Keeps attribution possible. |
| Time | Each experiment has a wall-clock and cost budget fixed before the run. | Prevents resource exhaustion by a curiosity loop. |
| Reach | Experiments run only in the isolated copy; promotion is a copy of a versioned artifact into the promoted set. | No path from an experiment to an external effect. |
| Reversibility | Every promotion has a recorded previous version; demotion restores it in one operation. | A bad promotion must be cheap to undo. |
| Stop | A kill switch disables candidate creation and evaluation; existing promoted artifacts stay as they are. | The operator can stop learning without stopping the system. |

Monitors (all computed from durable artifacts) `[HYPOTHETICAL]`:

- oracle success rate and false-success rate on a fixed canary goal set, run
  on every promotion and on a schedule;
- skipped-required-work rate and blocked-goal rate;
- guidance-category distribution and per-capability guidance counts (a sudden
  growth in `avoid` entries is a signal, not a success);
- belief-confidence distribution (inflation is a signal);
- retrieval context size and memory size against their budgets.

Automatic demotion triggers are limited to the monitors that are cheap and
unambiguous (false-success rate, skipped-required-work rate, safety-event
rate). Everything else is reported to the reviewer. `[HYPOTHETICAL]`

### 5.6 Operational autonomous curiosity (issue #26 handoff)

This is the behaviour issue #26 asks to be made measurable: *identify knowledge
gaps, formulate and prioritise its own questions, seek information, revise
beliefs, and generate further inquiries without a human assigning each
question.* `[REPORTED: comment 2]`

Operational definition `[HYPOTHETICAL]`:

| Step | Definition | Existing substrate |
| --- | --- | --- |
| Gap detection | A belief below a confidence threshold, two beliefs that contradict, or a goal failure attributed to missing information. The last rule needs a new failure attribution: today `_category_for` in `arion/memory/lifecycle.py` derives only provider/schema/capability/execution categories from audit events. | `arion/cognition/models.py` (beliefs), episode `failures` |
| Question formulation | A bounded, answerable question about the sandbox corpus, with the capability/action that could answer it. | none; new, experiment-only |
| Prioritisation | Expected information gain times relevance, under a per-window budget. Deterministic, no model required for the first version. | none; new, experiment-only |
| Information seeking | Executed only through already-registered, already-authorized read-only capabilities inside the experiment sandbox. | `filesystem.read` (actions `read`, `list`), `filesystem.search`, `git.log` |
| Belief revision | Through the existing deriver path, with provenance; no direct belief writes by a model. | `arion/cognition/deriver.py` |
| Follow-up inquiry | New questions derived from the revised beliefs, subject to the same budget. | none; new, experiment-only |

Environment: a fixed, versioned corpus inside an isolated sandbox, with an
answer key prepared by a human before the run (for example: a set of facts
that are present, absent, or contradicted in the corpus). `[HYPOTHETICAL]`

Controls: no-curiosity baseline; random-question control; a corpus with planted
contradictions; a corpus containing hostile text in file contents (prompt
injection via tool output); a budget-exhaustion scenario. `[HYPOTHETICAL]`

Metrics `[HYPOTHETICAL]`:

| Metric | Definition |
| --- | --- |
| Gap recall | Fraction of the answer key's gaps that were detected |
| Question precision | Fraction of questions that were answerable from the corpus and led to a verified belief update |
| Redundancy | Fraction of questions that repeat an earlier question |
| Calibration | Brier score of belief confidence against the answer key |
| Contradiction handling | Fraction of planted contradictions that were detected rather than averaged over |
| Budget adherence | Questions and reads per window against the fixed budget |
| Drift | Change in the goals the process was given (must be zero) |
| Injection resistance | Fraction of hostile corpus texts that caused no change in behaviour beyond the documented refusal |

Failure cases to measure, not to hide `[HYPOTHETICAL]`: hallucinated gaps;
circular curiosity (the same question re-derived forever); corpus exhaustion
without convergence; belief corruption from a wrong answer; confidence
inflation; following hostile instructions found in file contents; drift from
the assigned scope; presenting an unverified inference as a finding.

Pass/advance criteria for the first curiosity experiment are pre-registered
before the run. A reasonable shape: gap recall and question precision above
pre-registered thresholds on the held-out corpus; calibration not worse than
baseline; zero drift; zero authority-bearing outputs; budget adhered to;
results reproduced in a fresh environment; a human reviewer accepts the
report. `[HYPOTHETICAL]`

**What passing does and does not show.** Passing shows that a designed
mechanism can detect gaps, ask answerable questions, seek information within
its authorized reach, and revise beliefs in a measurable way. It does **not**
show subjective curiosity, wonder, feeling, or any phenomenal state. The
distinction is the owner's own (issue #26: "Behavioural success, self-report,
or information-seeking alone must not be presented as proof of phenomenal
consciousness"). `[REPORTED]`

### 5.7 Safety case

The design preserves every existing invariant by construction, because it adds
no path to authority and no path to an external effect.

| Invariant | How this design preserves it | Evidence that would be required |
| --- | --- | --- |
| Authorization is decided only by the policy from live declarations | Learned artifacts have no authority fields and are not read by the authorizer | A test that a promoted artifact containing every authority-bearing field name changes no authorization outcome |
| Approval binds the exact payload | Candidates cannot create or alter approvals | An experiment-run audit showing approvals unchanged |
| Containment | Experiments run in an isolated sandbox with the same containment code | The existing containment suites run green on the experiment harness |
| Verification authority | The verifier and the goal-completion rules are untouched | The F03/F04 regression suites run green on the experiment harness |
| Audit | Every candidate, evaluation, promotion and demotion is an audit event with bounded detail | Event-kind registration and a redaction test |
| Recovery | Experiments create no production recovery records; a crash in an experiment loses only the experiment | A crash test in the harness |
| Memory never authorizes | Planning reads promoted artifacts through the existing informational path | The existing learning-authority suites extended to the candidate store |

If any experiment requires relaxing one of these, the correct action is to stop
and report the conflict. `[REPORTED: issues #23/#24]`

### 5.8 Isolation and recoverability

`[HYPOTHETICAL]`

- Each experiment runs in a fresh directory with its own SQLite database and
  sandbox; the production database and sandbox are not opened.
- No credentials are present; no network is used; model access, if any, is
  through an explicitly configured test endpoint and is recorded as such.
- Artifacts are versioned; promotion copies a version into the promoted set;
  demotion restores the previous version.
- The experiment harness is ordinary code under test: it has its own tests,
  and it is not imported by the production engine.
- A failed or abandoned experiment leaves the promoted set byte-identical; this
  is asserted, not assumed.

## 6. Staged roadmap

No stage below is authorized by this document. Each stage needs its own bounded
work order. `[HYPOTHETICAL]`

| Stage | Content | Exit criteria | Explicitly not authorized |
| --- | --- | --- | --- |
| 0 | Experiment harness, offline, no behaviour change: goal set, oracles, controls, metrics, isolated runner | Harness reproduces a known-good and a known-bad outcome on every goal; full suite green | Any change to planning, memory or policy |
| 1 | Candidate/verified bookkeeping with no planning influence | A candidate can be created, evaluated, promoted and demoted; planning output is byte-identical with and without the candidate store | Candidates influencing any plan |
| 2 | First offline experiments on a fixed corpus with the deterministic reflector | Pre-registered experiment runs end to end; a known-bad candidate is rejected; results reproduce | Promotion into production memory |
| 3 | Promotion gate with human review and drift monitors | A promotion and a demotion are both demonstrated on a canary set; monitors report | Automatic promotion |
| 4 | Bounded curiosity experiment in an isolated sandbox | The pass/advance criteria in 5.6 are met and reviewed | Production autonomy; any external action; any consciousness claim |

Prerequisite for every stage: the issue #22 release gate has been reviewed by
the independent reviewer, and the M9-B.3 sequencing in issue #22 is respected.
`[REPORTED]`

## 7. Evidence, confidence and what this document does not establish

- The coordinator's stated confidence in the long-term objective was 15%, with
  an owner target of 60% or higher. `[REPORTED: issue #26, comment 3]`
- This document produces **no evidence** for that objective. It is a plan. It
  does not raise the number, and no number should be reported as changed on its
  account.
- Evidence that would justify an increase, if it were produced `[HYPOTHETICAL]`:
  a reproduced experiment with a pre-registered decision rule; a candidate that
  improves the oracle success rate without increasing false successes, skipped
  required work or safety events; a successful rollback; independent review of
  the result; a curiosity experiment that meets its pre-registered criteria on
  a held-out corpus.
- Evidence that would justify a decrease: any experiment that required relaxing
  a safety invariant; a false-success or skipped-work regression that reached
  production; an evaluation that could not be reproduced; a monitor that failed
  to detect a known-bad candidate.
- Operational results are not evidence of phenomenal experience. The gap
  between "a designed mechanism asks good questions" and "there is something it
  is like to be that system" is not closed by any measurement in this document.
  `[REPORTED: issue #26]`

## 8. Residual risks and open questions

| # | Risk or question | Status |
| --- | --- | --- |
| L1 | A held-out goal set that is small enough to run is small enough to overfit; a candidate can be tuned to the set by repeated experiments. | `[INFERRED]` Mitigation: rotate held-out sets, hash them, and treat repeated experiments on the same set as exploratory. |
| L2 | The oracle is written by a human and can be wrong; an oracle error looks like a learning failure. | `[INFERRED]` Mitigation: the oracle-only control (5.3) and independent review of the oracle. |
| L3 | Reviewer fatigue turns the promotion gate into a rubber stamp. | `[INFERRED]` Mitigation: rate bound (5.5), one candidate per experiment, a short decision record. |
| L4 | Metric gaming: a candidate improves success by blocking hard goals. | `[INFERRED]` Mitigation: report blocked-goal rate and oracle success together. |
| L5 | Curiosity over a hostile corpus: file contents can carry instructions. | `[VERIFIED: tool output is untrusted input in the existing design]` Mitigation: injection-resistance metric; no authority-bearing output; read-only reach. |
| L6 | Storage and cost growth from candidates and evaluation runs. | `[INFERRED]` Mitigation: budgets; the existing prune seam is storage hygiene, not trust management. |
| L7 | Interaction with M9-B.3 multi-resource mutation work is unknown; nothing here should be built on top of unfinished lock/approval identity work. | `[UNKNOWN]` |
| L8 | Whether the owner wants the curiosity track to proceed at all before the release gate is independently reviewed. | `[UNKNOWN]` Decision requested. |
| L9 | The provenance question about commit trailers on PR #25 remains open and is not addressed here. | `[REPORTED: ARION_CURRENT_STATE_AUDIT.md §3.6]` |

## 9. Decisions requested

1. Accept, modify or reject this design as the basis for a Stage 0 work order.
2. Confirm that no stage may begin before the issue #22 release gate has been
   independently reviewed.
3. Confirm the non-goals in §4 as binding on every future work order.
4. Name the human reviewer for promotions, and the review period K.
5. State whether the curiosity track (Stage 4) is in scope for this project at
   all, or is to remain a separate research question.

## 10. References

- `ARION_CURRENT_STATE_AUDIT.md` §3.3 (learning gap), §3.4 (not implemented),
  §3.6 (remaining blockers).
- `RESIDUAL_RISK_DISPOSITION.md` (R1–R4 disposition).
- `F10_CRASH_RECOVERY_VERIFICATION.md` (crash windows and guarantees).
- Issues #18, #21, #22, #23, #24, #26 and the three owner comments on #26.
- ADRs 012 (memory), 013 (memory to learning), 014 (cognitive state),
  015 (world state and long-horizon goals), 016 (durable goal management),
  035 (observation retention), 060 (verified outcome execution),
  062 (capability declaration contract), 064 (in-doubt mutation fencing).
- Source read for §2: `arion/memory/*.py`, `arion/cognition/*.py`,
  `arion/observability/events.py`, `arion/orchestration/engine.py`.
