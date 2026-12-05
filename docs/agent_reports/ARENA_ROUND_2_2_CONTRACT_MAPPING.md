# Arion — Round 2.2: Agent 1 contract mapping, matrix and counterexample

**Agent:** 1 (implementation agent on `arena/851b650e-arion`)
**Branch:** `arena/851b650e-arion` (PR #30, base `main`)
**Round role:** "All other agents" — freeze feature expansion, map this
branch's prototypes to the two canonical contracts, and state what is
retained, discarded or deferred.

**No production code was changed in this round.** The production fix is
Agent 6's assignment; the Round 2.1 freeze forbids shared production changes
without a specifically assigned implementation task. What this round adds is
the missing regression coverage (the round's fifteen required cases), one new
confirmed counterexample with a reproduction, and the contract mapping below.

---

## 0. Status block

| Item | Value |
| --- | --- |
| Branch / head | `arena/851b650e-arion`; code commit `30f0dee` (false-success fix + substitution guard), `5c77a23` (integration review), `113b788` (Round 2.1 twelve-case matrix), plus this round's test-and-docs commit. |
| PR | #30, OPEN, base `main`. **Now CONFLICTING** — see §7.1. Nothing has been merged. |
| Production changes this round | None. |
| New tests | `tests/test_round22_false_success_loop.py` (24 tests: 22 pass, 2 strict xfail). |
| Full suite at this commit | 2661 collected; **2648 passed, 3 skipped, 10 xfailed (strict, registered defects), 0 failed, exit 0** (205.84 s). Command: `.venv/bin/python -m pytest -ra -p no:cacheprovider`. Local only. |
| New evidence | `docs/agent_reports/evidence/round22-in-flight-step-false-success.txt`. |
| Gates (unfixed defects, strict xfail) | 10: `R21-C03`, `R21-C05`, `R21-C07` (×3), `R21-C11` (×2), `R21-C12`, `R22-C08` (×2). |
| Authorization boundaries | Unchanged. `authz.py` / `approvals.py` are byte-identical to `main`; no memory or cognition import in capabilities, authz or approvals. |
| Consciousness | No claim of any kind is made or implied. |

---

## 1. What this branch already closes

The loop the round describes — *failed, denied, skipped or unverifiable work
→ skip during replanning → task/goal COMPLETED → positive guidance or
beliefs* — was reproduced on `9589780` by two independent paths and closed at
`30f0dee` (report §0, evidence `integration-round-false-success.txt`):

* **Path A (memory):** a task with a SKIPPED required step was stored as a
  `completed` episode with "All planned steps succeeded" and an "achievable"
  belief. Now: `episode_outcome_for` returns `failed`; `verification.skipped`
  is recorded; no `prefer`, no "achievable".
* **Path B (plan transform):** a goal-named resource was substituted with
  other work and the goal completed. Now: the substitution is refused and the
  step is SKIPPED, which F03 turns into a durable `work_skipped` blocker.

Round 2.2 adds the multi-cycle view: after a failure, a denial, an HTTP 500,
an interruption, an in-doubt mutation or a crash, replanning and restarting
never produce a completion or positive knowledge in the cases that pass in
§5. **One new counterexample was found** (§6).

---

## 2. Canonical completion contract — where this branch stands

Proposed clauses, with the branch's status. "Gate" means a strict-xfail test
pins the gap.

| # | Clause | Status on this branch | Location / test |
| --- | --- | --- | --- |
| C1 | Every step outcome is one of SUCCEEDED, SKIPPED, DENIED, FAILED, UNVERIFIABLE, IN_DOUBT, NOT_RUN | **Partial.** `StepStatus` has PENDING, RUNNING, SUCCEEDED, FAILED, SKIPPED. DENIED is FAILED + `permission.denied` + episode `denied`. IN_DOUBT is FAILED + a REQUIRED recovery row. UNVERIFIABLE and NOT_RUN are not distinct: a failed verification is FAILED, a never-dispatched step is PENDING, a crashed in-flight step is RUNNING. | `arion/state/models.py`; `arion/state/intents.py`; `arion/state/recovery.py` |
| C2 | A required step is distinguished from an explicitly optional step | **Missing** (gate `R21-C03`). Every step is required; a skipped step blocks the goal. | `PlanStep`; `engine._block_on_skipped_work` |
| C3 | A task is successful only when every required step has executed and been verified | **Partial.** The engine's predicate is "no PENDING step" — a durable RUNNING step counts as handled (gate `R22-C08`), and a SKIPPED step makes the *task* COMPLETED (the goal is blocked and the episode is `failed`, but the task row says `completed`). | `engine._run_task_owned` (~3483), `_run_tasks_owned` (~3745); `arion/memory/lifecycle.py` |
| C4 | Verification is authoritative: registry policy, semantic policies outrank the proposer for read-only actions, an unknown policy fails closed, a mutating action without a usable policy is refused before authorization | **Implemented** (F04 / ADR-060). Structural policies are nevertheless accepted as proof of the requested outcome (gate `R21-C07`). | `engine._normalize_step_verification`, `_verify`; `registry.resolve_verification_policy` |
| C5 | Goal completion requires every distinct expected step of the latest plan to have SUCCEEDED; skipped required work is a durable blocker | **Implemented** (F03, ADR-053). It is plan-relative: the substitution guard lives in the guidance transform, not in the evaluator. | `engine._block_on_skipped_work`, `_clear_stale_blockers`; `arion/memory/guidance.py` |
| C6 | An interrupted or ambiguous non-idempotent operation is never reported as completed and never repeated automatically | **Implemented** (F10): at-most-once per `(task, step)` lifetime, fenced into recovery, still fenced after further restarts. | `engine._fence_task_on_in_doubt_mutation`; `tests/test_f10_crash_recovery_verification.py`; `test_c09_in_doubt_second_restart_stays_fenced` |
| C7 | Authorization is decided by the live policy on every attempt and every replan; memory never authorizes | **Implemented.** A poisoned `prefer` cannot authorize a denied capability; a denial is re-decided on each replan. | `engine._execute_step`; `test_c04_denial_then_replanning_never_completes`, `test_c04_denied_memory_cannot_authorize_a_later_attempt` |

---

## 3. Canonical memory-promotion contract — where this branch stands

| # | Clause | Status on this branch | Location / test |
| --- | --- | --- | --- |
| M1 | Failed, skipped, denied, unexecuted, unverifiable and in-doubt outcomes never independently produce positive success knowledge | **Implemented for skipped / failed / denied / unverified; violated for a non-terminal step.** A step left RUNNING by a crash is in none of the episode's verification lists, so the episode is `completed` (gate `R22-C08`). | `arion/memory/lifecycle.py`, `models.py` (`NON_EXECUTION_FAILURE_CATEGORIES`), `guidance.py`, `reflector.py`; `tests/test_false_success_memory_invariant.py` |
| M2 | A permission belief arises only from a genuine authorization decision | **Violated** (gate `R21-C05`): every `avoid` guidance becomes "is not permitted by current policy", including one derived from an ordinary `CapabilityError`. | `arion/cognition/deriver.py:72-73` |
| M3 | Knowledge retains provenance, outcome, verification status and confidence | **Implemented.** Episodes carry outcome, `verification` (passed / failed / skipped / unverifiable / policies), failures, authorization, recovery and provenance ids; beliefs carry provenance and confidence. | `arion/memory/models.py`; `arion/cognition/models.py` |
| M4 | Contradiction and correction history is retained | **Missing for guidance and for stored knowledge** (gates `R21-C11`, `R21-C12`). Belief supersession exists but is keyed on `(category, statement)`, so a contradicting statement never supersedes the old one. | `arion/cognition/state.py`, `store.py`; `arion/memory/guidance.py` (283-308, 377-400) |
| M5 | A later genuine success updates the evidence without erasing historical failures | **Half.** The success is recorded and the earlier failure stays on record with its own outcome (new tests in §5, case 12); the earlier `avoid` is not corrected and still blocks the next goal (gate `R21-C12`). | `arion/memory/retrieval.py` (83-96); `arion/memory/guidance.py` |
| M6 | Memory informs planning; it never authorizes or verifies | **Implemented.** | `engine._build_planning_context` |

---

## 4. Retain / discard / defer

| Prototype on this branch | Decision | Why |
| --- | --- | --- |
| F01, F02, F04, F07, F08, F09, F11, F12 fixes + their tests | **Retain** | Each closes an audit finding with a permanent test; none touches authorization boundaries. |
| F03 (skipped work is a durable blocker) | **Retain**, with C2/C3 still open | It is the goal-level half of the completion contract. |
| F10 verification and the in-doubt fence | **Retain** | The only mechanism that keeps an ambiguous mutation from being repeated or reported as done. |
| Task 2 containment (`dirfs`, `filesystem`, `search`, `git`) | **Retain**, R4 open | Security boundary work; R4 is a known residual window. |
| False-success fix 1 (memory lifecycle) | **Retain**, extend for non-terminal steps | M1 is implemented for the categories it knows; `R22-C08` is the missing category. |
| False-success fix 2 (goal-named substitution guard) | **Retain** as a transform-level guard | The evaluator itself is still plan-relative (C5). |
| `tests/test_false_success_memory_invariant.py` (28) | **Retain** | The original chains, through the real engine, restart included. |
| `tests/test_round21_outcome_truth.py` (32) and `tests/test_round22_false_success_loop.py` (24) | **Retain** | The twelve- and fifteen-case matrices; gates are strict xfails, not passes. |
| `scripts/audit_issue18_repro.py` exit convention (exit 1 when nothing reproduces) | **Defer** a change | It is a reporting hazard, not a safety one; changing it is a production/script change for an assigned task. |
| Three different `ADR-064` documents; two overlapping learning designs | **Defer** to a central registry / one design | Needs the shared contract from Agents 2/3/5 and the integrator. |
| Optional steps, UNVERIFIABLE as an outcome, memory correction, evaluator-level completion | **Defer** | Contract decisions first; then the smallest production fix. |

---

## 5. The fifteen required cases

`tests/test_round22_false_success_loop.py::REQUIRED_CASES` maps every case to
permanent tests and a test asserts the mapping is complete.

| # | Required case | Result |
| --- | --- | --- |
| 1 | All required steps skipped | **pass** (memory on / off / after restart) |
| 2 | Some required steps skipped | **pass** (memory on / off) |
| 3 | Optional skip with all required steps verified | **gate `R21-C03`** — no optionality exists |
| 4 | Authorization denial followed by replanning | **pass** — three replans, never completed, capability never called, only `denied` episodes and `avoid` guidance |
| 5 | Capability failure followed by replanning | **pass** — cycle 1 fails, cycle 2 skips, goal BLOCKED |
| 6 | HTTP 500 with a syntactically valid body | **pass** — `http_status_ok` is authoritative even when the plan proposes `non_empty` |
| 7 | Unverifiable outcome | **pass** at engine level (unknown policy fails closed; schema refuses it); **gate `R21-C07`** for structural policies |
| 8 | Interrupted execution before a required step | **pass** for sequential dispatch (step stays PENDING, is re-executed and verified); **gate `R22-C08`** for concurrent dispatch |
| 9 | Crash or recovery producing IN_DOUBT | **pass** — fenced, effect applied once, still fenced after a second restart |
| 10 | Conflicting terminal outcomes across attempts | **pass** — both outcomes retained; the audit trail keeps the conflict |
| 11 | Existing poisoned positive guidance | **pass** for "cannot complete unexecuted work" and "cannot authorize"; **gate `R21-C11`** — the poison is never re-validated |
| 12 | Later genuine success updates evidence without erasing failures | **pass** for recording and retention; **gate `R21-C12`** — the earlier `avoid` is not corrected |
| 13 | Memory disabled versus enabled | **pass** — both columns of every parametrized case |
| 14 | Process restart and recovery | **pass** except the concurrent in-flight case (`R22-C08`) |
| 15 | Multi-cycle: earlier failure leads to a later skip | **pass** — five cycles, one execution, one skip, zero completions |

---

## 6. Remaining counterexample found in this round — `R22-C08`

**Chain.** With ADR-024 concurrent dispatch (`max_concurrency >= 2`; the
default is 1) a hard crash while a required step is in flight leaves that step
durably `running`, because a sibling worker's save persists the shared task
object. After a restart — once the dead process's goal-run lease has expired
or been reclaimed — the resume path reads "no PENDING step" as "every step
handled", marks the **task COMPLETED with the required step still `running`**,
and memory promotes it: a `completed` episode (verification lists contain
neither the step nor its absence), `prefer` guidance ("prior success") and the
beliefs "Goal … is achievable with the current capability set." (0.9) and
"probe.pair/get on None is achievable" (0.675). Through `run_goal` the goal
itself is still blocked by the F03 evaluator, so the false success is at task
and knowledge level, not at goal level.

**Reproduced through** `run_task` and `run_tasks`; sequential dispatch is not
affected (the step stays PENDING and is re-executed). Verbatim output:
`docs/agent_reports/evidence/round22-in-flight-step-false-success.txt`.

**Locations.**

* `arion/orchestration/engine.py`, `_run_task_owned` (~3483-3500) and
  `_run_tasks_owned` (~3745-3750): `pending = [... if st.status == PENDING]`;
  `if not pending: → COMPLETED`.
* `arion/orchestration/engine.py`, `_run_step_worker` `finally` (~4765-4780)
  and `_checkpoint(task, reason="step completed")`: a save of the shared task
  while a sibling step is RUNNING.
* `arion/memory/lifecycle.py`: the episode builder classifies SKIPPED and
  unverifiable steps; a non-terminal step is in no list, so the outcome stays
  `completed`.

**Smallest correction (specified, not applied).**

1. *Authoritative completion path.* The terminal transition must require every
   step to be in a terminal step state. A durable RUNNING step is unfinished:
   if it has no unsettled mutation intent (read-only / retry-safe) reset it to
   PENDING so it is re-dispatched and verified; otherwise fence it (the
   existing in-doubt fence already covers journaled mutations). Never mark a
   task COMPLETED while any step is non-terminal.
2. *Memory, defense in depth.* `build_episode_from_task` records any
   non-terminal step as unexecuted/unverifiable, and `episode_outcome_for`
   cannot return `completed` or `recovered` for such a task.

**What that correction does not solve.** Optional versus required steps (C2);
structural verification (C4); permission beliefs from execution errors (M2);
poisoned legacy memory and stale `avoid` (M4, M5); exactly-once external
effects; plan-relative goal completion (C5).

---

## 7. Integration risks

1. **PR #30 conflicts with `main`.** `main` advanced to `77dad38` (PR #21
   merged). #21's seven files — `docs/agent_reports/ARENA_ISSUE_18_AUDIT.md`,
   three `docs/agent_reports/evidence/issue18-*` files,
   `scripts/audit_issue18_{controls,repro}.py`,
   `tests/test_issue18_audit_regressions.py` — exist on both sides with
   different content. This branch's versions are the fixed-gate superset
   (`UNFIXED_GATES` empty, scripts tolerant of post-fix behaviour). Resolution
   is a maintainer decision and was not performed here: no branch was merged
   during the round.
2. **Merge order with #25.** #25 is this branch's base (`830cdb1`); merging
   #25 after this branch conflicts in eight files.
3. **No CI.** Every number in this repository is a local run.
4. **Strict xfails are not passes.** Ten gates encode unfixed defects; they
   must be removed deliberately with the fix.
5. **Reachability of `R22-C08`** depends on `max_concurrency >= 2` and a hard
   crash; the default configuration is sequential.

---

## 8. What this round did not do

* No production code change (freeze; the fix is Agent 6's assignment). The
  corrections in §6 are specified so they can be applied and reviewed without
  re-deriving the analysis.
* No merge, no new ADR number, no subsystem expansion, no change to
  authorization, verification or recovery policy.
* No consciousness claim: nothing in this report is evidence about
  consciousness.
