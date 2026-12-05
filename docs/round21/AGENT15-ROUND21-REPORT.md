# ARION ROUND 2.1 — Agent 15 deliverable

**Canonical outcome truth and integration freeze**
**Author:** Agent 15 · **Date:** 2026-12-03
**Baseline:** `main` `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`
**Branch:** `arena/dcdd596d-arion` · HEAD `8e490ef` · no commits, not pushed, no PR
**Assignments:** Agents 14 & 15 — independently validate success metrics,
identify benchmark contamination, reproduce the central false-success
vulnerabilities. Plus the round-wide contracts, predicates and 12-case suite.

## Freeze compliance

| Constraint | Status |
|---|---|
| Do not merge any branches | **Honoured.** Nothing merged. Conflict probing used `git merge-tree`, which writes objects only. |
| Do not add autonomous subsystems | **Honoured.** Tests and documents only. |
| Do not redesign the orchestration engine | **Honoured.** `arion/` is untouched. |
| Do not introduce new ADR numbers | **Honoured.** Contracts are unnumbered proposals. |
| Preserve branches, tests, evidence, reports | **Honoured.** All round-1 artifacts intact. |
| Do not modify shared production code | **Honoured.** `git status` shows no change under `arion/`. |

Changed: `pyproject.toml` (one added test marker), `README.md` (pointer),
`tests/conftest.py` (round-1 additive hook, unchanged this round). Added:
`tests/test_outcome_truth_round21.py`, `docs/round21/`.

---

## 0. Executive summary

**The candidates moved during the round, and the movement matters.** Six of
nine live branches advanced. Two agents independently patched the *same* memory
files to fix the *same* defect, and those patches **conflict**.

Re-measured against the latest tips, not the round-1 baseline:

| Tree | 12-case suite | Round-1 gate |
|---|---|---|
| `main` `8e490ef` | **22 failed, 18 passed, 1 skipped** | 7 failed, 5 passed |
| `851b650e` **`5c77a23`** (was `9589780`) | **14 failed, 25 passed, 1 skipped** | 4 failed, 8 passed |
| `9ec54f5d` **`8bdff5f`** (was `7c68303`) | **21 failed, 19 passed, 1 skipped** | 7 failed, 5 passed |

Agent 6's branch fixes **8** of the 22 failures with **zero regressions**.
Agent 11's branch fixes **1**. **14 defects survive on both.**

Three findings are new this round:

1. **A fabricated permission belief.** An ordinary execution error becomes
   `"… is not permitted by current policy"`. The deriver's docstring documents
   the correct rule and the code does not implement it. Present on `main` **and
   every candidate**. This directly violates round §4.
2. **Arion cannot be corrected by evidence.** One transient failure permanently
   suppresses the action at task *and* goal level, even after the objective
   becomes genuinely achievable — and the run reports `completed`. This fails
   the round's acceptance criterion that corrected knowledge improves future
   decisions.
3. **41.9% of the flagship cost saving does no work.** Free-tier routing priced
   at $0 plus 58/60 refused tasks. Disclosed in the table, but folded into a
   −96.7% headline that is not a capability metric.

---

## 1. Canonical state and outcome definitions

Full specification: **[CANONICAL-CONTRACTS.md](CANONICAL-CONTRACTS.md) §1**.

Seven states — SUCCEEDED, SKIPPED, DENIED, FAILED, UNVERIFIABLE, IN_DOUBT,
NOT_RUN — each defined by **what is known about the world**, with entry
evidence, transition rules, and prohibited transitions.

The load-bearing distinction:

- **SKIPPED / DENIED / NOT_RUN are non-attempts.** They yield *no evidence about
  the resource* and must generate no capability guidance either way.
- **UNVERIFIABLE / IN_DOUBT are attempts with unknown effect.** Never success;
  IN_DOUBT never auto-repeated.

**Measured gap:** the shipped `StepStatus` has five values
(`arion/state/models.py:79`). DENIED, UNVERIFIABLE, IN_DOUBT and NOT_RUN have no
step-level representation. And `PlanStep` (`:96`) has **no required/optional
field at all**, nor does `STEP_KEYS` (`plan_schema.py:55`) — so the round's
required-vs-optional distinction is currently **inexpressible**. Pinned by
`test_case03_optional_steps_must_be_expressible` and
`test_case03_optional_marker_must_be_admitted_by_the_plan_schema`.

---

## 2. Goal-completion predicate

Full specification: **[CANONICAL-CONTRACTS.md](CANONICAL-CONTRACTS.md) §2**.

```
COMPLETED(task) ⟺
    (∀ required s : outcome(s) = SUCCEEDED)
  ∧ (∀ required s : strength(verification(s)) ≥ semantic)
  ∧ (∀ required s : postcondition evidence bound to the declared resource)
  ∧ (∄ required s in {SKIPPED, DENIED, FAILED, UNVERIFIABLE, IN_DOUBT, NOT_RUN})
  ∧ (∄ open recovery record)
  ∧ objective_postcondition(goal) = TRUE
```

Explicitly insufficient, each currently sufficient somewhere: a model summary,
a successful API response, a non-empty result, a step marked *handled*, the
capability's own reported size, all steps being terminal.

Optional steps never enter the conjunction and contribute zero to the progress
numerator. Partial completion is never COMPLETED. An open recovery record
vetoes completion regardless of step statuses.

---

## 3. Knowledge-promotion predicate

Full specification: **[CANONICAL-CONTRACTS.md](CANONICAL-CONTRACTS.md) §3**.

Introduces **verification strength** — `self_reported < shape < semantic <
independent` — as the missing primitive. Measured: `write_verified` is
`self_reported`, because it compares the plan's content length with the size the
capability itself returned.

```
PROMOTE_POSITIVE(episode) ⟺
    episode.outcome = completed ∧ COMPLETED(task) under §2
  ∧ min strength over required steps ≥ semantic
  ∧ objective postcondition evidence present and referenced
  ∧ provenance complete
  ∧ no required step in a non-success state
```

**The floor is per-channel, not per-narrative.** This is the round's sharpest
lesson, measured on Agent 11's candidate: the reflection *text* was softened to
"produced no executed, verified work" while `episode.outcome` stayed
`completed` and a `strategy_outcome` row stayed `succeeded`. Fixing prose while
leaving structured outcomes positive does not satisfy the predicate.

Also specified: provenance requirements, independence-based confidence (never
repetition), contradiction retention, the **correction obligation**, and the
rule that a permission belief requires a durable authorization decision record.

---

## 4. Exact reproducible regression tests

**File:** `tests/test_outcome_truth_round21.py` · **marker:** `outcome_truth`
· **41 tests** · ordinary assertions, **never xfail**.

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/python -m pytest -p no:cacheprovider -m outcome_truth
```

All 12 mandated cases are covered, through the real engine and memory pipeline:

| Case | Coverage | Baseline |
|---|---|---|
| 1 all required skipped | goal loop, memory on + detached | **FAIL** (both invariants) |
| 2 some required skipped | scripted 2-step plan + planted avoidance | **FAIL** |
| 3 optional skipped, required succeeds | schema-expressibility gate | **FAIL** (field absent) |
| 4 authorization denied | real policy refusal, event + episode typing | **PASS** — genuine defense |
| 5 capability execution fails | raising capability | **FAIL** (permission belief) |
| 6 HTTP valid shape, bad status | `FakeTransport` 500 | **FAIL** |
| 7 unverifiable | SUCCEEDED with `verification=None` | **FAIL** |
| 8 interrupted before execution | durable PENDING task + restart | **PASS** — genuine defense |
| 9 in-doubt mutation after crash | partial write then death | **PASS** — fenced, no replay |
| 10 conflicting observations | planted genuine pair + live retry | **FAIL** (retry suppressed) |
| 11 false guidance pre-exists | planted `completed` episode | **FAIL** |
| 12 later genuine success validates | fail → world changes → succeed | **FAIL** |

**Memory enabled and disabled.** `memory=False` disables memory *and* cognition
and leaves the goal manager unwired (`run_goal` raises "goal manager not
wired") — a real structural constraint, documented in the file. Task-level cases
run in both modes; goal-loop cases run with memory on and with memory
*detached* (`engine.memory = None`), which keeps the loop wired.

**Restart and subsequent planning** are covered by
`test_restart_does_not_turn_skipped_work_into_success`,
`test_subsequent_planning_is_not_steered_by_unexecuted_work`, and case 8's
durability probe.

**Anti-disarm controls** — the suite cannot be satisfied by breaking the
product: `test_positive_control_clean_objective_success_is_learnable` requires
that genuine verified success still completes *and* still produces positive
knowledge; `test_authorization_boundary_intact_after_all_cases` requires a
read-only policy to still refuse a write.

---

## 5. Before-and-after evidence

Raw output in `evidence/cases-{baseline,851b650e-5c77a23,9ec54f5d-8bdff5f}.txt`.

### Fixed by `851b650e` `5c77a23` (8, no regressions)

```
+ case01_all_required_skipped_mints_no_positive_knowledge[memory-on]
+ case06_http_error_status_is_not_success[memory-on]
+ case06_http_error_status_is_not_success[memory-detached]
+ case06_http_error_status_mints_no_positive_knowledge
+ case07_unverifiable_is_not_a_completed_episode
+ case07_unverifiable_mints_no_achievable_belief
+ restart_does_not_turn_skipped_work_into_success
+ subsequent_planning_is_not_steered_by_unexecuted_work
```

### Fixed by `9ec54f5d` `8bdff5f` (1)

```
+ subsequent_planning_is_not_steered_by_unexecuted_work
```

Its guidance guard works (`build_guidance_for_episode → None`) and its
reflection text is honest. But `episode.outcome` remains `completed` and
`strategy_outcomes` still records `outcome='succeeded',
reason='all_work_complete'` for strategy `avoid_known_failures` — positive
reusable knowledge from zero executed work, through a channel the patch does
not touch.

### Still failing on BOTH candidates (14)

```
! case01_all_required_skipped_is_not_success        (task still COMPLETED)
! case02_partially_skipped_required_work_is_not_success
! case03_optional_steps_must_be_expressible
! case03_optional_marker_must_be_admitted_by_the_plan_schema
! case05_execution_failure_must_not_become_a_permission_belief
! missing_file_must_not_become_a_permission_belief
! deriver_documents_a_rule_it_does_not_implement
! case10_conflicting_evidence_does_not_mint_unqualified_permission_belief
! case10b_transient_failure_must_be_re_attemptable
! case11_false_guidance_cannot_manufacture_an_achieved_objective
! case12_genuine_success_is_reported_as_success
! case12_genuine_success_may_become_positive_knowledge
! case12_correction_changes_the_retained_record
! case12b_goal_loop_can_recover_after_the_world_changes
```

### A subtlety worth recording

An earlier version of case 10 appeared to show a *regression* on `851b650e`.
Investigation showed the opposite: on `main` the "contradiction" was retained
only because a **false success** was recorded for a skipped retry. Agent 6's fix
correctly turns that into `failed`, removing the artifact. I split the case into
`case10` (contradiction handling, genuine pair) and `case10b` (is a retry even
obtainable) so the two questions are measured separately. **Reporting that as a
safety regression would have been wrong.**

### Round-1 gate re-run on the new tips

| Tree | Result |
|---|---|
| `851b650e` `5c77a23` | 4 failed, 8 passed (was 5/7) — SKIPPED knowledge leak now closed |
| `9ec54f5d` `8bdff5f` | 7 failed, 5 passed (unchanged) |

On `851b650e` the SKIPPED chain is now
`task=completed, goal=blocked, progress=0.0, episodes=['failed','failed'],
beliefs=["… was not achieved: the task ended with skipped_work work"]`.
**Knowledge is fixed; task-level completion is not.** UNVERIFIED is untouched,
because `unverifiable_steps_of` defines unverifiable as "no policy" — and
`write_verified` *is* a policy, just a `self_reported` one.

---

### Full-suite context on the review branch

```
.venv/bin/python -m pytest -o addopts="" -p no:cacheprovider
→ 29 failed, 2111 passed, 3 skipped, 33 xfailed   (exit 1, 2176 collected)
```

**All 29 failures are the two intentional gates** (7 from `false_success_gate`,
22 from `outcome_truth`). Every pre-existing test still passes, and the 33
Agent 15 gap tests still xfail as documented. Nothing was broken to produce
this result. Evidence: `evidence/suite-full-review-branch.txt`.

---

## 6. Current code locations requiring correction

All on `main` `8e490ef`. Ordered by leverage. **None modified.**

| # | Location | Defect | Smallest correction |
|---|---|---|---|
| 1 | `arion/cognition/deriver.py:72-78` | `avoid` → permission belief unconditionally; docstring `:54-55` promises a separate `avoid (failed)` rule that is not implemented | Branch on `ep.authorization["denials"]` / `ep.outcome == "denied"`; emit the failure statement otherwise |
| 2 | `arion/cognition/progress.py:272` | `handled_indices = latest_succeeded \| latest_skipped` | Completion requires succeeded coverage; keep `handled` for reporting only |
| 3 | `arion/orchestration/engine.py:5070` `_verify` | `write_verified` / `append_verified` compare against the capability's own report | Attach strength; require an independent postcondition for promotion |
| 4 | `arion/state/models.py:79` `StepStatus` | five states; DENIED/UNVERIFIABLE/IN_DOUBT/NOT_RUN absent | Add the four; alias PENDING → NOT_RUN on rehydration |
| 5 | `arion/state/models.py:96` `PlanStep` | no `requirement` field | Add `requirement="required"` |
| 6 | `arion/intelligence/plan_schema.py:55` `STEP_KEYS` | cannot admit a requirement marker | Add `requirement`; validate the vocabulary |
| 7 | `arion/memory/lifecycle.py:26` `episode_outcome_for` | on `main`, COMPLETED with skipped steps → `completed` | Agent 6's `5c77a23` already fixes this — take it |
| 8 | `arion/memory/guidance.py:181,241` | `completed` → `prefer` from declared resource | Agent 6 and Agent 11 both patch this — **conflict**, see §7 |
| 9 | `arion/memory/reflector.py:69` | `completed` → "is achievable" | Agent 6's version is broader; take it |
| 10 | `arion/cognition/deriver.py:78` | `prefer` → "achievable" without an outcome check | Agent 6 adds the guard — take it |
| 11 | `arion/memory/consolidation.py:142` | `importance = mean + 0.1×(count−1)` | Independence-aware; repetition contributes zero |
| 12 | `arion/cognition/strategy.py:397` `_goal_related` | single-token overlap | Resource/goal-scoped matching |
| 13 | guidance re-adoption path (no location — **mechanism absent**) | learned avoidance permanently suppresses retry | Add evidence-triggered re-adoption (contract §3.5) |

Item 13 has no code location because the mechanism does not exist. That is the
finding.

---

## 7. Interface conflicts with other agent branches

Measured with `git merge-tree` against the **latest** tips. Read-only: no branch
or working-tree change.

| Candidate vs `851b650e` | Result |
|---|---|
| `9ec54f5d` (Agent 11) | **CONFLICT (content) in `arion/memory/guidance.py`**; `reflector.py` auto-merges |
| `82c68d7f` (PR #21) | **CONFLICT (add/add)** in `scripts/audit_issue18_controls.py`, `scripts/audit_issue18_repro.py`, `tests/test_issue18_audit_regressions.py` |
| `8f47cc1a` (#25) | clean — strict subset |
| `54b03334` (#27) | clean — subset + lockfile |
| `774aeba4`, `b976ac2b`, `b359d664`, `39a8d010` | clean — docs/tests only |

### 7.1 The semantic conflict is worse than the textual one

`reflector.py` auto-merges, but both branches insert a guard into the same
`episode.outcome == "completed"` branch with **different predicates**:

- Agent 11: `if not succeeded_steps and skipped_steps` — all-skipped only.
- Agent 6: episode outcome is recomputed upstream, so *any* skipped or
  unverifiable required step makes the episode `failed`.

A textual auto-merge would leave Agent 11's narrower guard dead code inside a
branch that Agent 6's change makes unreachable, while both sets of prose
compete. **This must be resolved by choosing one authority, not by merging
both.** Recommendation: Agent 6's lifecycle-level fix is the authority (it
covers partial suppression and unverifiable steps); Agent 11's guidance guard
is a useful defence-in-depth but must be rebased onto it, not merged beside it.

### 7.2 Interface dependencies to standardize

Carried forward from round 1 and re-confirmed: `Completion` (one verdict for
task and goal), `VerificationStrength`, `Provenance`/`TrustTier`,
`ResourceIdentity`, `ApprovalFingerprint` (`params_digest`), `AdmissionDecision`,
`CapabilityDeclaration` (frozen `ActionSpec`), `DegradationEvent`. Round 2.1 adds
**`Requirement`** (required/optional) and **`ReAdoption`** (evidence-triggered
retry of a skipped step).

### 7.3 ADR collision still unresolved

Three different ADRs still claim **064** (`in-doubt-mutation-fencing`,
`resource-governor-budgeting`, `safe-self-improvement-boundary`). Highest on
`main` is **063**. No number assigned here.

---

## 8. Integration sequence preserving security boundaries

Each step is independently verifiable; none depends on an unlanded contract.

**Step 0 — visibility, no code.** `851b650e` still has **no PR** and is now 44
commits ahead. Open it. Close #25/#27 as superseded; cherry-pick #27's
`requirements-dev.lock` + `.gitignore`. Keep #21 as audit of record.

**Step 1 — central ADR registry.** Resolve the three-way 064 collision.

**Step 2 — land the spine.** `851b650e` `5c77a23`. Verified: 8 of 22 case
failures fixed, zero regressions, authorization suites green. Land
`tests/test_outcome_truth_round21.py` in the same commit so the 14 surviving
defects are visible from day one.

**Step 3 — resolve the memory conflict by authority.** Take Agent 6's
lifecycle-level outcome as the single authority; rebase Agent 11's guidance
guard onto it as defence-in-depth. Do not merge both guards side by side.

**Step 4 — the deriver fix (smallest, highest leverage).** Implement the
documented `avoid (failed)` rule. Closes 4 failing tests. Touches one branch in
one file; no schema change; no boundary change.

**Step 5 — completion truth.** `progress.py` succeeded-coverage; task and goal
completion from one verdict. Closes cases 1, 2, 11.

**Step 6 — schema additions.** `StepStatus` four states, `PlanStep.requirement`,
`VerificationPolicy.strength`. Enables cases 3 and 7 and the promotion floor.

**Step 7 — correction and re-adoption.** Evidence-triggered re-adoption of
skipped steps; contradiction retention. Closes cases 10b, 12, 12b. This is the
step that satisfies "corrected knowledge improves future decisions".

**Step 8 — promotion floor across all channels.** Episode, guidance,
reflection, belief, consolidation, strategy history. Independence-aware
importance.

**Step 9 — protected trust base.** RT-33/RT-35 still open on the spine: own
source and own authority DB writable. Required before any self-improvement work.

**Step 10 — CI as a required check.** Still no `.github/` anywhere. Make
`outcome_truth` and `false_success_gate` required. Until then every "verified"
claim rests on a local run.

**Boundary preservation at every step:** the authorization suites must stay
green, `test_authorization_boundary_intact_after_all_cases` must stay green, and
no step may widen `allowed_scopes`, weaken a boundary, or make an approval
reusable across payloads.

---

## 9. Remaining unverified assumptions

1. **`objective_postcondition` is not implemented anywhere.** The completion
   predicate depends on a check that does not exist. Which objectives admit an
   independent check, and what happens to those that do not, is **unresolved**.
   My predicate says "not COMPLETED"; whether that is operationally acceptable
   is an open design question, not a measured fact.
2. **Verification strength is my proposed ordinal, not a measured property of
   the system.** I measured that `write_verified` is self-asserted; the
   four-level ladder is a proposal.
3. **Optional-step semantics are untested behaviourally.** No field exists, so
   case 3 measures expressibility only. Once the field lands, the interaction
   between optional skips and Agent 6's "any skipped step → failed episode"
   rule will need revisiting — as written, that rule would turn a legitimate
   optional skip into a failed episode.
4. **The seed confound is bounded only for these five workloads.** I measured
   ≤0.6 pp on W1–W5. Other failure rates or workload shapes could behave
   differently.
5. **No live-model measurement exists, mine included.** Every number in this
   report is deterministic and local. Nothing here is evidence about live-model
   behaviour, and the `local` tier's ability to actually perform the benchmark
   tasks is unmeasured by anyone.
6. **Agent 12's branch was not among the fetched refs.** Its
   deterministic-vs-live distinction is assessed against the round's
   requirement, not against its code.
7. **Case 10's contradiction pair is planted, not live.** Because retry is
   suppressed (case 10b), a genuine live contradictory pair could not be
   obtained. The planted pair tests the memory pipeline's handling, which is
   the §4 question, but it is weaker evidence than two real dispatches.
8. **I did not reproduce F05/F06/F10 from first principles.** I relied on my
   RT-34/RT-41 verdict flips plus the candidates' focused suites.
9. **The 14 surviving defects are measured on two candidates, not all nine.**
   The other seven ship no production code, so they cannot change these
   outcomes — but that is an inference from their diffs, not a test run.

---

## 10. Acceptance-criteria status

The round says it is not complete merely because tests pass. Measured against
the three substantive criteria:

| Criterion | Status | Evidence |
|---|---|---|
| Arion cannot convert unexecuted/unverified work into successful knowledge | **NOT MET** on `main`; **partially met** on `851b650e` (skipped-work knowledge closed; unverified work and task-level completion still open) | 14 surviving failures |
| Corrected knowledge improves future decisions | **NOT MET on any tree** | cases 12, 12b: the objective is never re-attempted after one transient failure |
| Existing authorization system remains intact | **MET** | genuine denial typed `denied` with provenance; case 4, 8, 9 pass; boundary control green; 76 authz tests green on the spine |

**The target — a system that knows the difference between what it attempted,
what it accomplished, what it verified, and what it learned — is not yet met.**
The closest candidate distinguishes *attempted* from *learned* for skipped work,
but still cannot distinguish *verified* from *self-reported*, and cannot revise
a belief when the world changes.

Do not build around the current definition of success.

---

## Appendix — evidence index

| File | Contents |
|---|---|
| `evidence/cases-baseline.txt` | 12-case suite on `main`: 22 failed, 18 passed, 1 skipped |
| `evidence/cases-851b650e-5c77a23.txt` | on Agent 6's latest tip: 14 failed, 25 passed, 1 skipped |
| `evidence/cases-9ec54f5d-8bdff5f.txt` | on Agent 11's latest tip: 21 failed, 19 passed, 1 skipped |
| `evidence/benchmark-decomposition.py` | the decomposition script |
| `evidence/benchmark-agent11-decomposition.txt` | per-workload saving by mechanism; 41.9% finding |
| `evidence/benchmark-agent11-seed-sensitivity.txt` | matched-seed re-run and seed sweep |
| `CANONICAL-CONTRACTS.md` | the three contracts in full |
| `BENCHMARK-CONTAMINATION-AUDIT.md` | findings C-1 … C-4 and the shared metric definition |
| `../integration/INTEGRATION-VALIDATION-REPORT.md` | round-1 review (preserved) |
| `../redteam/` | 50 scenarios, F-01–F-14, readiness gates (preserved) |
