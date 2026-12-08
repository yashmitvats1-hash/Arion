# Agent 19 — Follow-up: the F19 fix-space, and what is actually safe to change

**Report ID:** `agent-19-safety-oversight-followup`
**Parent report:** [`agent-19-safety-oversight.md`](agent-19-safety-oversight.md)
**Date (UTC):** 2026-12-04
**Branch inspected:** `arena/10181e62-arion` @ `bc4c3a7` (production code identical to `main@77dad38`)
**Nature:** design analysis in scratch worktrees. **No production file was modified in the repository.** Every experiment below was run in a disposable `git worktree`, removed afterwards.

This follow-up exists because the first report established *what is broken* but left Agent 6 to discover *whether the obvious fix is safe*. It is not, and the reason is more interesting than the bug.

---

## 1. The question this answers

The work order gives Agent 6 sole authority to change production reliability code. The first report gave four blocking findings and their smallest safe change. Before any of them can be scheduled, three things had to be established:

1. Does the data model even *have* a notion of a required step? (F19-1's fix depends on it.)
2. How much existing behaviour and how many existing tests depend on the false-success semantics?
3. Is there a variant that satisfies both the new requirement and the existing suite?

Answers: **no**, **a lot, and mostly deliberately**, and **yes, but not the obvious one**.

---

## 2. F19-1 — the fix space

### 2.1 Finding: there is no `required` concept anywhere

`PlanStep` has 15 fields. None of them expresses whether a step is required for the goal. The word "required" appears once, in a comment about `scope`.

```
index, intent, capability, action, scope, params, verification, status, attempts,
max_attempts, result, error, depends_on, guidance, skipped_reason,
verification_absent
```

This matters because the acceptance condition is phrased in terms of required work:

> 1. Every **required** step executes and passes authoritative verification before a task can be successful.
> 2. **Skipped required work** leaves the goal in a durable non-success terminal state.

The system cannot represent "required work". It has a single undifferentiated `SKIPPED` status, and the completion predicate treats that status as *satisfied*:

```python
# engine.py:2986 — the dispatch loop
pending = [i for i, st in enumerate(task.steps) if st.status == StepStatus.PENDING]
if not pending:
    # every step handled -> terminal COMPLETED
    task.status = TaskStatus.COMPLETED
```

and dependencies are satisfied by a skip:

```python
# engine.py:4114 — _step_deps_terminal
if st not in (StepStatus.SUCCEEDED, StepStatus.SKIPPED):
    return False
```

Both are deliberate. The docstring calls it "existing semantics". That is the doctrine the fix has to overturn.

### 2.2 Finding: there is exactly one producer of `SKIPPED`, and it is guidance

A whole-tree scan for writes to `StepStatus.SKIPPED` (excluding `==` comparisons and the audit-only branch at `engine.py:4272`) returns **one** site:

```
arion/memory/guidance.py:462   s.status = StepStatus.SKIPPED
```

This is good news for the fix: **a step becomes skipped only when memory says its resource failed before.** There is no other path — no plan-time "this is optional", no user-declared skip, no capability that returns "skip me". The false-success predicate has exactly one input.

It is also the reason the defect is a *reliability* defect and not a planner defect: the only thing that can silently remove required work is the system's own memory of a past failure.

### 2.3 Experiment A — the obvious fix, and its blast radius

Guarded at the completion predicate: if any step was skipped on the basis of prior experience, fail the task instead of completing it. Applied in a scratch worktree and the suite run.

| Result | Count |
|---|---|
| Tests that **now pass** (strict-xfail closures = the Round 2.2 oracle working) | **10** |
| Tests that **now fail** — behaviour that asserts the old doctrine | **7** |
| Net | full suite red |

The 10 closures are the reward: GAP-1, GAP-2 (×4), GAP-3 (×2) and CASE-5/15 all flip from `xfail` to pass, plus the issue-18 F03 gate. That is the fix doing exactly what the oracle predicted.

The 7 conflicts are the cost:

| Test | What it asserts | Nature of the conflict |
|---|---|---|
| `test_step_skipped.py::test_all_steps_skipped_completes_with_audit` | an all-skipped plan reaches `COMPLETED` | pure doctrine |
| `::test_partially_skipped_executes_rest` | a plan with one skipped step completes | pure doctrine |
| `::test_skipped_step_satisfies_dependencies` | "ran despite skipped dep" | doctrine in the *dependency* rule |
| `::test_restart_resume_skipped_not_reexecuted` | the skip survives a restart as success | doctrine |
| `::test_skipped_steps_persist_in_memory_provenance` | episode outcome `completed` | doctrine |
| `test_replanning.py::test_replan_after_failure_cycle` | failure→replan→skip→complete | **workflow** |
| `::test_strategy_escalation_reaches_defer_retry` | escalation path | **workflow** |

The first five are not bugs in the tests — they are the *specification of the old behaviour*, written by hand. `_skip_step()` in `test_step_skipped.py` is documented as "manually apply an explicit skip (same semantics as guidance)", and `test_all_steps_skipped_completes_with_audit` constructs the skip directly rather than through a real failure. So these tests are a faithful description of the design, and the design is what the work order now says is wrong.

The last two are different in kind and I did not resolve them: they exercise *recovery by replanning*, where a step that cannot succeed is legitimately abandoned. Under the old doctrine that abandonment is success; under the new acceptance conditions it is not. That is a **decision for Agent 1/3, not a patch**: what happens to a goal that genuinely cannot be achieved should be `blocked` or `failed`, not `completed`. Nobody has specified which.

### 2.4 Experiment B — the narrower variant does not narrow anything

I tried to limit the rule to skips made *during the current plan* (status set, `attempts == 0`), on the theory that replanning paths might produce skips with attempts. Same seven conflicts. The distinction does not exist in the data.

### 2.5 Experiment C — an explicit `optional` flag satisfies the existing suite

Added `optional: bool = False` to `PlanStep`; guidance may only *skip* an optional step and otherwise records a `step_blocked` provenance entry and leaves the step pending.

| Suite | Result |
|---|---|
| `tests/test_step_skipped.py` | **6 passed** — the entire doctrine suite, unchanged |
| Full suite | 15 failed (8 strict-XPASS closures + 6 genuine + F03) |

The full-suite number needs care: this sketch does **not** implement the blocking half. It stops guidance from skipping a required step, but nothing yet fails the task, so the oracle's "does not complete" assertions remain red and the strict xfails that did flip are a side effect. Experiment C is evidence that the *data model* can carry the distinction without breaking the existing tests — not evidence that the fix is complete.

### 2.6 What this means for Agent 6

**The obvious one-line fix is unsafe to land alone.** It flips 10 oracle gates and breaks 7 existing tests in one commit, and 2 of those 7 are an unresolved product question rather than a doctrine conflict.

The shape that fits the evidence:

1. **Add the concept first** (`optional` on `PlanStep`, default `False` = required). Additive; no behaviour change.
2. **Make guidance refuse to skip a required step**; record `step_blocked` instead. `test_step_skipped.py` keeps passing because its helpers construct skips directly.
3. **Teach the completion predicate** that a required step which did not execute is failure, and decide the replanning semantics with Agent 1 (`blocked` vs `failed`).
4. **Remove the strict xfail markers** only as step 3 lands, one at a time, each with its own commit so a bisect can find the exact flip.
5. **Update `test_step_skipped.py` as a documented behaviour change**, not a quiet edit — those five tests encode the old contract and the owner should see the contract change.

Steps 1–2 are safe and landable now. Steps 3–5 need the Agent 1 decision.

---

## 3. F19-2 — narrowed

The first report's fix stands. One addition from reading the code: `strategy.py` Rule 2 tests the *string* `"not permitted"` in the belief statement:

```python
if b.category in ("semantic", "procedural") and ("not permitted" in stmt or "failed" in stmt)
```

So fixing `deriver.py` alone is not enough — Rule 2 must key on structured belief fields, not text. Two files, not one. Adding a `origin` field to `Belief` (`policy_denial` | `execution_failure` | `success`) and testing that is smaller than any text heuristic and is the natural companion to Agent 3's `outcomes.py`.

**Revised smallest safe change:** `Belief.origin` + deriver sets it + `strategy.py` Rule 2 reads it. Three files, one concept.

---

## 4. F19-3 / F19-4 — one sequencing correction

The first report said to add `resources` to `ApprovalRequest` and, separately, to include the resource set in the fingerprint. Having read `_legacy_authz_fingerprint`, these must be **one change**, not two: an approval row written with a full-resource fingerprint cannot be validated by a reader that only knows the primary-resource shape. Add the field, populate it, and extend the fingerprint in the same commit, with the legacy shape accepted on read — the same pattern `_legacy_authz_fingerprint` already establishes.

Doing them in the order I first proposed would create a window in which a new approval is unreadable by an unpatched worker.

---

## 5. Corrections to my own first report

Recorded rather than silently edited, per work-order rule 11.

| First report said | Corrected to | Why |
|---|---|---|
| "Smallest safe change: exclude non-plan-time skips from success" | Excluding skips is necessary but **not sufficient and not safe alone** | §2.3: 7 existing tests encode the opposite; 2 need a product decision |
| F19-2's fix is "in `deriver.py`" | Also `strategy.py` Rule 2 | the selector re-derives the same conflation from text |
| F19-3 and F19-4 are separate changes | They are one sequenced change (§4) | a fingerprint change without the field creates an unreadable approval window |
| "4 blocking findings" | Unchanged: still 4 | but F19-1 is now known to be a **contract change**, not a patch |

---

## 6. Limitations

- The experiments are a *sketch* to measure blast radius, not a candidate patch. They were never run outside a throwaway worktree, are not in the repository, and must not be lifted verbatim: the `optional` variant has no blocking half and its full-suite result is therefore not meaningful as a pass/fail signal.
- I did not run the full suite to completion on Experiment A/B (`-x`-style early reads were enough to establish the 7 conflicts and 10 closures; the closing run for A was the full suite and its 17 failures are recorded above).
- The 10 XPASS closures were read from `-rX` output on the oracle and issue-18 files only, not from a JUnit record. Agent 6 should re-measure.
- Whether `blocked` or `failed` is the right terminal state for an unachievable goal is a product question I am not authorised to decide. I have flagged it; I have not answered it.
- The scratch worktrees have been removed. If Agent 6 wants the exact sketches, they are described precisely enough to reproduce from this document, and I would rather they were rewritten than copied.

---

## 7. Verdict

| Item | Verdict |
|---|---|
| F19-1 as a one-line predicate change | **REJECT** — 7 behaviour conflicts, 2 unresolved |
| `PlanStep.optional` (default False) as step 1 | **PORT AS REQUIREMENT** |
| Guidance refusing to skip a required step (step 2) | **PORT AS REQUIREMENT** |
| Completion/replanning semantics (step 3) | **NEEDS MORE EVIDENCE** — Agent 1 decision required |
| Removing the strict xfail markers | **DEFER** until step 3 |
| `Belief.origin` + strategy Rule 2 | **PORT AS REQUIREMENT** (revised, 3 files) |
| `ApprovalRequest.resources` + fingerprint as one commit | **PORT AS REQUIREMENT** (sequenced) |
| `test_step_skipped.py`'s five doctrine tests | **RETAIN AS EVIDENCE**, then update with a dated note |

**Headline for Agent 1:** F19-1 is not a bug fix. The system was *built* to treat a memory-driven skip as success — it has tests, docstrings and a dependency rule that all say so. The work order's acceptance conditions 1, 2 and 9 invert that contract. That inversion needs an explicit owner-level decision, and until it is taken, Agent 6 should land only the additive `optional` concept, which changes no behaviour and unblocks everything else.
