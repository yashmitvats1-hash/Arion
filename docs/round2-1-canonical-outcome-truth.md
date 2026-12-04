# Round 2.1 — Canonical Outcome Truth

**Status:** contract definition + reproduction record.
**Update (round 2.2):** all five defects pinned here (`§1` required/optional,
`§2` goal completion, `§4` contradiction/supersession, `§6` HTTP status) are now
**FIXED** and the `xfail` markers were removed. The executable contract lives in
`arion/state/outcome.py` and `tests/test_outcome_truth_round2_2.py`; see
`docs/round2-2-canonical-outcome-fix.md` for the fix, the before/after
reproduction, and the one remaining counterexample (§R-1: resource substitution
can satisfy a replanned goal). The prose below is kept as the round-2.1 record.
**Baseline:** `main` @ `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`
**Branch:** `arena/37d122c8-arion`
**Evidence:** `tests/test_canonical_outcome_round2_1.py` (16 tests: 11 pass, 5 `xfail(strict=True)` pinning confirmed defects)
**Predecessor:** `docs/central-integration-validation-report.md` (round 1: knowledge-layer false-success guards in `arion/memory/reflector.py` + `arion/memory/guidance.py`)

---

## 0. The question and the answer

> Can Arion believe it completed a task, retain that belief, and decide from it?

Answer after round 1 + round 2.1: **the knowledge layer no longer converts skipped/denied/failed/unverifiable work into `prefer` guidance or "is achievable" beliefs.** That path is closed and permanently gated.

What remains open is the layer *above* it: **the outcome classifier itself is still too permissive.** Two of the four inputs to the memory pipeline can be wrong before memory ever runs — an all-skipped **goal** is scored `complete` (progress 1.0), and an HTTP 404 **step** is scored `SUCCEEDED`. Both are pinned here as defects, not fixed.

So the precise position is:

| Layer | Status |
| --- | --- |
| Step outcome (`StepStatus`) | Mostly sound. Denied/failed/interrupted/in-doubt are all correct. **One defect: unsuccessful transport status ≠ failure (§6).** |
| Task outcome (`TaskStatus`) | Coordination-only and deliberately permissive: "every step reached a terminal state" ⇒ `COMPLETED`. This is **not** a success claim and must never be read as one. |
| Goal outcome (`GoalStatus` / `next_action`) | **Defect: skipped counts as handled ⇒ goal `complete` at progress 1.0 with zero executions (§2).** |
| Episode → reflection → guidance → beliefs | **Fixed in round 1.** Structurally cannot claim verified success without verified steps. |
| Belief reconciliation (contradiction / supersession) | **Defect: mutually exclusive beliefs coexist; later success does not retire earlier failure (§4).** |

The contract below is what the system *must* satisfy. The suite is the executable form of it.

---

## 1. Steps must be required or optional

**Contract.** A `PlanStep` must carry an explicit required/optional marker, defaulting to **required**. "Required" means the task's postcondition is not satisfied while that step has not executed and verified. "Optional" means failure or skipping degrades the plan but does not, by itself, falsify completion.

**Why it is load-bearing.** Without the distinction, "we handled every step" and "we achieved the goal" are the same predicate. Skipping is a *coordination* action (the engine must keep moving); completion is an *epistemic* claim (the goal's postcondition holds). Collapsing them is the root cause of the all-skipped false success. No amount of knowledge-layer guarding fixes a classifier that has no vocabulary for "this step mattered."

**Current state (defect).** `arion/state/models.py::PlanStep` has no `required` / `optional` field. `tests/test_canonical_outcome_round2_1.py::test_case03_optional_step_distinguishable` asserts the presence of such a field and is `xfail(strict=True)`.

**Redesign direction (not done this round).** Add `required: bool = True` to `PlanStep`, persist it in the state store, surface it in `plan_summary`, and have completion logic and `ProgressEvaluator` consult it. Default-required is the fail-closed choice: an unknown step counts against completion.

---

## 2. A goal with unexecuted required work must not complete

**Contract.** `GoalManager.evaluate()` may return `next_action == "complete"` and progress `1.0` only when every **required** step of the governing plan version has a verified execution. A goal whose required steps are all `SKIPPED` must **not** complete. Acceptable outcomes are `continue`, `replan`, or an explicit terminal `blocked`/`abandoned` state with a recorded reason — never `complete`.

**Why it is load-bearing.** Goal status is the highest-leverage belief in the system: it feeds planning, initiative ranking, and operator reporting. A goal that reports `complete` at 1.0 after executing nothing is the strongest possible form of the false-success belief, and it sits *upstream* of every memory guard.

**Current state (defect).** `arion/cognition/progress.py` treats `SKIPPED` as handled (rule 8), so an all-skipped task yields progress `1.0` and `next_action == "complete"`. Reproduced end to end through `GoalManager` + `DeterministicProgressEvaluator` + `SQLiteCognitiveStore`; pinned by `test_case01_all_skipped_goal_must_not_complete` (`xfail(strict=True)`).

**Note on scope preservation.** `test_step_skipped_within_goal_plan` in the existing suite asserts the *coordination* behaviour (a skipped step does not wedge a plan). That behaviour is legitimate and is preserved. The contract above constrains only the **completion** predicate, not the skip mechanism.

**Redesign direction (not done this round).** Completion predicate becomes `all(required ⇒ verified_executed for step in plan)`. Skip remains a legal transition; it simply cannot satisfy a required step.

---

## 3. Knowledge derived from an outcome must be earned by that outcome

**Contract.** An episode may produce success knowledge (`prefer` guidance, "is achievable" beliefs, high-confidence reflections) **only if** it contains at least one executed step that passed verification **and** no required step was skipped **and** no step is in `verification.unverifiable`. Executed ≠ achieved (ADR-060 D9).

**Current state (fixed, round 1).** Enforced in `arion/memory/reflector.py` and `arion/memory/guidance.py`. `build_guidance_for_episode` returns `None` when `passed` is empty or `unverifiable` is non-empty; the reflector emits an explicitly uncertain lesson instead of "is achievable". Proven by `tests/test_false_success_regression.py` (6/6 pass) and by Cases 1, 2, 4, 5, 7 in the round 2.1 suite.

**Residual (documented, not fixable retroactively).** Pre-D9 episodes written before the guard, which recorded `unverifiable` as empty and `passed` as `[0]`, are indistinguishable from genuine verified successes. Case 11 covers the recoverable subset (old-format all-skipped episodes, blocked via the `passed == []` arm). The `passed`-only subset cannot be repaired by inspection and is accepted as historical data debt.

---

## 4. Beliefs must be reconciled, not accumulated

**Contract.** The belief set is a *current* view, not an append-only log of every observation:

1. **Contradiction:** two active beliefs that assert mutually exclusive facts about the same capability/resource pair must not coexist. At most one is active; the other is superseded, with the supersession recorded.
2. **Supersession:** later validated success on a resource retires earlier failure guidance for that same resource (and vice versa). Recency is not sufficient by itself — the newer observation must carry verification.
3. **Provenance:** every superseded belief remains queryable for audit; "superseded" is a status, not a delete.

**Why it is load-bearing.** Unreconciled beliefs make planning non-deterministic in the worst way: the same context yields different decisions depending on episode retrieval order. Contradictory active beliefs also mean the system can assert both "this works" and "this is forbidden" and act on whichever the router happens to surface.

**Current state (defect).** `DeterministicBeliefDeriver` produces both an "is achievable" and a "not permitted" belief for the same resource from two different episodes, and both stay active (Case 10). A failure followed by a validated success leaves the `avoid` guidance in force, so `avoid` wins future planning over the newer `prefer` (Case 12). Both are pinned `xfail(strict=True)`.

**Redesign direction (not done this round).** Add a reconciliation pass keyed on `(capability, action, resource)` in the deriver, with a total order: verified-success > verified-denial > failure > unverified. Supersession must be a state transition in the cognitive store, reusing the existing immutable-version mechanics rather than mutating rows in place.

---

## 5. Coordination outcomes must never be re-read as epistemic ones

**Contract.** `TaskStatus.COMPLETED`, `StepStatus.SKIPPED`, and "no open recovery" are **coordination** facts. They assert that the loop advanced, not that the world changed. No component may infer success, permission, or capability from them. Only `episode.verification.passed` and the guards in §3 authorize success knowledge.

**Current state (held).** The engine's `_complete_task_shared` correctly records COMPLETED for all-terminal-state tasks, and the round-1 guards prevent that from becoming success. Case 1 (`test_case01_all_skipped_knowledge_safe`) asserts both halves at once: task is `COMPLETED`, knowledge is empty. This is intentional, tested, and must not be "tidied" into failing the task.

**Consequence for reviewers.** Any future change that makes `COMPLETED` mean "verified" is a contract violation and will fail this suite.

---

## 6. Verification must judge content, not shape

**Contract.** A step's verification policy must be able to fail the step on the basis of *what the capability returned*, not merely that it returned something of the expected shape. For HTTP, a response whose status is 4xx/5xx must fail a `schema_keys` check unless the policy explicitly opts into error-status bodies.

**Why it is load-bearing.** A shape-only policy turns every error page into a success. The step is `SUCCEEDED`, the task completes, and — until round 1 — the whole knowledge chain minted `prefer` guidance from a 404. Round 1 stopped the knowledge leak; it did not stop the wrong step outcome.

**Current state (defect).** `arion/capabilities/http.py`'s `schema_keys` verification inspects key presence only. An HTTP 404 with body `{"error": "not found"}` passes a policy of `schema_keys ["status","body"]`, the step is `SUCCEEDED`, and the task reaches `COMPLETED`. Reproduced through the real engine with `HttpGetCapability` + `FakeTransport`; pinned by `test_case06_http_unsuccessful_status_must_not_succeed` (`xfail(strict=True)`).

**Redesign direction (not done this round).** Add an outcome-aware layer to verification: transport status is checked before payload shape, and `schema_keys` gains an explicit `allow_error_status` opt-in (default false). This is a capability-layer change, deliberately out of scope for a freeze round.

---

## 7. Case ledger

Twelve reproduction cases, each run through the real engine and memory pipeline (memory enabled and disabled, across restart, and through subsequent planning). `PASS` = current behaviour satisfies the contract. `DEFECT` = contract violated; pinned `xfail(strict=True)`.

| # | Scenario | Verdict | What it proves |
| --- | --- | --- | --- |
| 1 | All steps skipped, then knowledge | PASS | Task completes (coordination), knowledge is empty — the round-1 guard holds end To end. |
| 1b | All steps skipped, then goal evaluation | DEFECT (§2) | Goal reports `complete` / progress 1.0 with zero executions. |
| 2 | Some steps skipped, some verified | PASS | Reflection is honest; any `prefer` names only the executed, verified resource, never the skipped one. |
| 3 | Optional vs required step | DEFECT (§1) | `PlanStep` cannot express the distinction at all. |
| 4 | Authorization denied | PASS | `avoid` guidance and "not permitted" belief; never `prefer`/`achievable`. Fail-closed authorization preserved. |
| 5 | Step failed | PASS | `avoid` guidance, honest failure belief. |
| 6 | HTTP 404 with well-shaped body | DEFECT (§6) | Step is `SUCCEEDED` and task `COMPLETED` on an unsuccessful status. Knowledge leak already closed by §3. |
| 7 | Verification unverifiable | PASS | `unverifiable == [0]`, no success knowledge (ADR-060 D9 honoured). |
| 8 | Interrupted before execution (memory on/off) | PASS | Task is resumable, no episode is written, so nothing is learned from a non-outcome. |
| 9 | In-doubt mutation | PASS | Fenced to `FAILED` with no episode — unrecoverable mutation cannot become knowledge. |
| 10 | Success then failure on the same resource | DEFECT (§4) | "is achievable" and "not permitted" are both active simultaneously. |
| 11 | Pre-patch all-skipped guidance in memory | PASS | Old-format rows are still blocked by the `passed == []` arm. |
| 12 | Failure then validated success | DEFECT (§4) | `avoid` is not retired; it outranks the newer `prefer` in planning. |

Cross-cutting: knowledge stays blocked across restart, and a genuinely verified `prefer` does improve subsequent planning. Both PASS.

---

## 8. What round 2.1 deliberately did not do

- **No production code changes.** The five defects are recorded, not repaired. This is a freeze round; each defect is a design decision that needs the owning subsystem's agreement and, for §1 and §4, the ADR registry.
- **No new ADR numbers.** ADR-064 is currently claimed by **four** independent branches (`resource-governor-budgeting`, `safe-self-improvement-boundary`, `in-doubt-mutation-fencing` ×2). Round 2.1 adds no fifth claim. §1, §2, §4, and §6 will need registry-assigned numbers before they are implemented.
- **No subsystem rewrites.** `progress.py`, `http.py`, `models.py`, and `deriver.py` are audited and pinned, not modified.
- **No new autonomy surface.** Nothing here grants authority, creates goals, or bypasses approval.

---

## 9. Promotion rule for the pinned defects

Each `xfail(strict=True)` is a contract obligation with an expiry condition. When a defect is fixed, the marker must be removed in the same change and the assertion promoted to an unconditional pass. Because the markers are `strict`, an unaccompanied fix produces `XPASS(strict)` — a hard failure — so the suite cannot silently drift from this document.

Fixing without updating this ledger is itself a contract violation: the case-by-case verdicts in §7 are the record of what was true at baseline.
