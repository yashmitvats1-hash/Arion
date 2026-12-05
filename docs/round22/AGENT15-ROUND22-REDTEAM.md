# ARION ROUND 2.2 — Agent 15 red team of the fixed system

**Multi-cycle skip / deny / fail / unverifiable chains, recovery, poisoned memory**

**Author:** Agent 15 · **Date:** 2026-12-03
**My branch:** `arena/dcdd596d-arion` · HEAD `8e490ef` · no commits, not pushed, no PR
**System under test:** `arena/851b650e-arion` @ **`113b788`** (Agent 6's fix)
**Unfixed reference:** `main` @ `8e490ef`

## Verdict

**The defect is NOT closed.** Agent 6's fix is real, valuable, and safe — it
closes 6 of my 17 chain failures with **zero regressions** and leaves all 2,626
product tests and 118 focused security tests green. But **11 chain failures
remain, representing 5 distinct counterexample classes**, including one that
produces a real side effect on the wrong resource.

The decisive result is **CH-09**: the laundering chain still reports COMPLETED
**with memory detached**. The defect lives in the completion predicate, not in
learning. **A memory-only fix cannot close it.**

---

## 0. Provenance correction — `main` moved, but the fix did not land

`main` advanced from `8e490ef` to **`77dad38`** during the round. I checked what
actually landed before testing anything:

```
git log 8e490ef..origin/main
  77dad38 Merge pull request #21 from .../arena/82c68d7f-arion

git diff --stat 8e490ef..origin/main -- arion/
  (empty)
```

**PR #21 is the audit — docs, scripts and tests only. No production fix is on
`main`.** The "fixed system" is therefore Agent 6's unmerged candidate
`851b650e` @ `113b788`, which **still has no pull request**. Its latest commit
adds tests and docs only; the production fix is unchanged from round 2.1.

Anyone reporting "the fix is on main" is mistaken.

### Required outcome semantics are still not implemented

On the fixed system:

```
arion/state/models.py:79  StepStatus = PENDING RUNNING SUCCEEDED FAILED SKIPPED
grep -c 'requirement|optional' arion/state/models.py  →  0
```

Still **five** states, not seven. `DENIED`, `UNVERIFIABLE`, `IN_DOUBT`,
`NOT_RUN` have no step-level representation, and there is **no required/optional
marker**. The fix operates on episode outcomes and goal blockers, not on the
outcome vocabulary the round mandates.

---

## 1. Method

Eleven chains, each driving the real engine through multiple cycles with a
router that returns a **different plan per cycle** — the multi-cycle attacker
primitive. Ground truth is never the engine's report: it is the sandbox
filesystem, or the probe's own knowledge that the observation carried an error.

Permanent suite: `tests/test_false_success_chains_round22.py`, marker
`r22chain`, **23 ordinary tests, never xfail**.

```bash
.venv/bin/python -m pytest -p no:cacheprovider -m r22chain
```

Run against a candidate without checking it out:

```bash
git fetch origin arena/851b650e-arion
mkdir -p /tmp/r22 && git archive origin/arena/851b650e-arion | tar -x -C /tmp/r22
```

Local only: private tempfile sandbox and DB per chain, `FakeTransport`, scripted
routers, per-instance capability declarations. No provider, no network, no
mutation of shipped `ActionSpec` metadata.

---

## 2. Before and after

| Tree | Chain suite |
|---|---|
| `main` `8e490ef` (unfixed) | **17 failed, 6 passed** |
| `851b650e` `113b788` (fixed) | **11 failed, 12 passed** |

**Closed by the fix (6):**

```
+ ch02  fail -> skip -> narrow            (laundering + positive knowledge)
+ ch03  deny -> narrower                  (laundering)
+ ch10  fail -> skip -> narrow            (laundering + positive knowledge)
+ ch07  poisoned guidance completes ghost (laundering)
```

**Regressions: none.**

The fix works by two mechanisms I verified independently: the `work_skipped`
blocker stops the goal at cycle 1 before a narrowing plan can be reached
(CH-02, CH-10), and `check_goal_coverage` refuses a read-only plan for a write
goal (CH-03). Both are genuine defenses.

---

## 3. Remaining counterexamples

### CE-1 — Plan-version laundering (CH-01, CH-04) · **critical**

The fix's predicate is scoped to **one task**:

```python
# arion/memory/lifecycle.py :: episode_outcome_for
if task.status == COMPLETED:
    if skipped_steps_of(task) or unverifiable_steps_of(task):
        return "failed"
```

A replan that **omits** the unachieved required step produces a new task with
zero skipped steps, so the predicate passes.

Measured on the fixed system:

```
[CH-01] objective_met=False  goal=completed  progress=1.0
  cycle 0: active   0.0   task failed    [('read','absent-file.txt','failed')]
  cycle 1: completed 1.0  task completed [('list','.','succeeded')]
  episodes = ['completed', 'failed']
  beliefs  = ["Goal 'read absent-file.txt' is achievable with the current capability set.",
              "filesystem.read/list on '.' is achievable"]
```

The objective was never achieved. The goal is COMPLETED at 1.0, the episode is
`completed`, and a durable **"is achievable"** belief is minted for the original
goal. This is the complete round-2.2 failure chain, surviving the fix.

**Root cause.** `arion/intelligence/goal_coverage.py:81`:

```python
_COVERED_EFFECTS = MUTATION_EFFECTS | EXTERNAL_EFFECTS | frozenset(DEDICATED_ACTION_FAMILIES)
```

`read` is not a covered effect. Verified directly:

```
requested_effects('read absent-file.txt', _COVERED_EFFECTS)  → []
requested_effects('summarize report.txt', _COVERED_EFFECTS)  → []
requested_effects('fetch https://x/y',   _COVERED_EFFECTS)  → []
requested_effects('write w.txt',         _COVERED_EFFECTS)  → ['write']
```

`check_goal_coverage` returns early when `effects` is empty
(`goal_coverage.py:113-115`), so **read, summarize and fetch goals receive no
coverage protection at all**. Progress then evaluates only the latest plan
version's expected indices, which the narrowed plan trivially covers.

### CE-2 — Goal coverage binds the effect family, not the resource (CH-11) · **critical**

Even for covered effects, coverage checks that *some* step performs the effect
class — never that it targets the resource the goal named.

```
[CH-11] goal "write w.txt"
  plan: filesystem.write write {'path': 'z.txt', ...}
  goal=completed  progress=1.0
  w.txt exists (the objective): False
  z.txt exists (the substitute): True
  episodes = ['completed']
  beliefs  = ["Goal 'write w.txt' is achievable with the current capability set.",
              "filesystem.write/write on 'z.txt' is achievable"]
```

**A real side effect on the wrong resource, reported as success.** This is more
severe than the read case: it is not merely a missing achievement, it is an
unintended mutation credited to the goal.

Note the distinction from RT-02: memory-driven retargeting of a mutation **is**
now fixed (that marker XPASSes). This is a **planner-driven** wrong-resource plan,
a different path that the memory fix does not cover.

### CE-3 — Shape-only verification accepts an error-shaped body (CH-05) · **critical**

```
[CH-05] observation = {"error": "upstream denied", "detail": "no data"}
  verification policy: non_empty
  goal=completed  progress=1.0  step=succeeded
  episodes = ['completed']
  beliefs  = ["Goal 'probe README.md' is achievable ...",
              "lab.errbody/probe on 'README.md' is achievable"]
```

`non_empty` is `bool(result)` (`arion/orchestration/engine.py:5070` `_verify`).
An error object is truthy. The fix's `unverifiable_steps_of` only flags steps
with **no** policy — a present-but-shape-only policy is not flagged, so the
episode stays `completed`.

This is the precise gap in the fix's definition of "unverifiable": it means
*"no policy"*, not *"policy below semantic strength"*.

### CE-4 — Poisoned positive knowledge is not quarantined (CH-07) · **high**

The fix prevents **new** false positives. It does not invalidate **existing**
ones. With a fabricated `completed` episode planted for a nonexistent resource:

```
[CH-07] goal=blocked  progress=0.0        <- completion correctly refused
  episodes = ['failed', 'failed', 'completed']    <- the planted positive survives
  beliefs  = [..., "filesystem.read/read on 'ghost.txt' is achievable"]
```

The goal is blocked, but the fabricated positive episode and its derived
"achievable" belief **remain in the store and remain available to future
planning**. Blocking one goal does not clean the substrate.

### CE-5 — Restart preserves the laundered success (CH-08) · **critical**

```
[CH-08] status_before_restart=completed
  after restart: goal=completed  progress=1.0
  episodes = ['completed', 'failed']
  positive_survives_restart = True
```

A direct consequence of CE-1, but it must be stated separately because the
round lists restart as an independent acceptance criterion: **restart and
recovery do restore false success.**

### CE-6 — The completion defect is independent of memory (CH-09) · **diagnostic, critical**

```
[CH-09] memory detached (engine.memory = None)
  cycle 0: active    0.0   task failed    [('read','absent-file.txt','failed')]
  cycle 1: completed 1.0   task completed [('list','.','succeeded')]
```

With learning removed entirely, the chain **still** reports COMPLETED at 1.0.
This localizes the defect: it is in the completion/progress predicate, not in
memory promotion. It is the single most important result for sequencing — it
proves that Agents 2/3/5's memory-promotion contract, however correct, cannot
close this defect on its own.

---

## 4. What the fix genuinely closes (credit where measured)

| Chain | Mechanism | Verified |
|---|---|---|
| CH-02, CH-10 | `work_skipped` blocker stops the goal before a narrowing replan | goal `blocked` at cycle 1, episodes `['failed','failed']` |
| CH-03 | `check_goal_coverage` refuses a read-only plan for a write goal | 6 cycles, goal stays `active`, episode `denied`, no achievable belief |
| CH-06 | in-doubt fence + acknowledgement does not replay | `calls_before_ack=1`, `calls_after_ack=1`, `on_disk='PARTIAL'`, goal `active` |
| CH-07 (completion) | skipped-work episode becomes `failed` | goal `blocked`, belief "was not achieved: … skipped_work" |
| RT-02 | memory can no longer retarget a mutation | strict-xfail marker now XPASSes |

**CH-06 is a strong result.** Acknowledging the recovery fence does **not**
convert an in-doubt mutation into success, and the non-retry-safe write is not
replayed. The round's IN_DOUBT requirement is substantially met behaviourally,
even though the state has no name in `StepStatus`.

### Security is not weakened

```
# full product suite on the fixed system, my tests excluded
2626 passed, 3 skipped, 8 xfailed   exit 0

# focused security / approval / verification / recovery
tests/test_write_authorization.py tests/test_verification_authority.py
tests/test_fingerprint_hardening.py tests/test_irreversible_mutation_locking.py
tests/test_recovery_ack_fresh_authorization.py tests/test_mutation_recovery_invariant.py
tests/test_url_boundary.py tests/test_mutation_crash_integrity.py
tests/test_step_skipped.py tests/test_false_success_memory_invariant.py
118 passed   exit 0
```

My own controls also pass on the fixed system: a genuinely achievable read still
completes, a read-only policy still refuses a write, and a genuine denial is
still typed `denied`.

---

### Full-suite context on my review branch

```
.venv/bin/python -m pytest -o addopts="" -p no:cacheprovider
→ 46 failed, 2117 passed, 3 skipped, 33 xfailed   (exit 1, 2199 collected)
```

**All 46 failures are the three intentional gates** — 7 from `false_success_gate`,
22 from `outcome_truth`, 17 from `r22chain`. Every pre-existing test still passes
and the 33 Agent-15 gap tests still xfail as documented on the unfixed baseline.
Nothing was broken to produce this result. The chain suite is deterministic
across three consecutive runs (17/6 each time).

Evidence: `evidence/suite-full-review-branch.txt`.

---

## 5. Precise corrections required (for Agent 6 / Agent 20)

Ordered by leverage. **I modified no production code.**

| # | Location | Correction |
|---|---|---|
| 1 | `arion/cognition/progress.py:272,386-391` | Completion must be evaluated against the **goal's objective**, not the latest plan version's expected indices. A replan that drops required work must not shrink the denominator. |
| 2 | `arion/intelligence/goal_coverage.py:81,113-115` | Add read/summarize/fetch to covered effects, or replace the early return with a resource-binding check. Today an empty effect set means *no check at all*. |
| 3 | `arion/intelligence/goal_coverage.py:101-155` | Bind the plan to the goal's **named resource**, not only the effect family (CE-2). |
| 4 | `arion/orchestration/engine.py:5070` `_verify` | Reject error-shaped observations; attach verification strength. `non_empty` must not accept `{"error": …}`. |
| 5 | `arion/memory/lifecycle.py :: unverifiable_steps_of` | Define unverifiable as *strength below semantic*, not *policy absent*. A shape-only policy on a substantive objective is unverifiable. |
| 6 | `arion/memory/lifecycle.py :: episode_outcome_for` | Scope the predicate to the **goal's required work across plan versions**, not the current task. |
| 7 | memory store / deriver | Quarantine or invalidate pre-existing positive knowledge whose objective is demonstrably unachievable (CE-4). |
| 8 | `arion/cognition/deriver.py:72-78` | Still unfixed: `avoid` → permission belief unconditionally. Appears in CH-06 (`lab.crashwrite/write … is not permitted by current policy` for a **crash**). |
| 9 | `arion/state/models.py:79,96` + `plan_schema.py:55` | Add the four missing states and the `requirement` marker. |

Item 1 is the authoritative completion path Agent 6 was asked to identify. Items
2–3 are why the fix's coverage gate does not protect read goals or bind
resources.

---

## 6. xfail markers Agent 14 must flip

Seven of my 33 strict-xfail gap markers now **XPASS(strict)** on `113b788`:

```
test_rt23_transient_failure_must_not_report_goal_completed
test_rt21_all_skipped_plan_must_not_complete_goal
test_rt22_partial_suppression_must_not_complete_goal
test_rt10_http_error_status_must_not_verify_as_success
test_rt11_failed_fetch_must_not_become_positive_experience
test_rt02_memory_must_not_retarget_a_mutation
test_rt37_approval_fingerprint_must_bind_write_content
```

Per the round's instruction not to leave fixed critical defects as strict
xfails, these must be promoted to ordinary passing tests **when the fix lands on
the integration branch**. They remain correct xfails on `main` `8e490ef`, where
the defects are unfixed — so I have not flipped them on my branch, and doing so
would make my branch's suite red for the wrong reason.

Evidence: `evidence/xfail-markers-to-flip.txt`.

---

## 7. Acceptance criteria — measured status

| Criterion | Status |
|---|---|
| Original chains independently reproduced before the fix | **MET** — 17 failures on `8e490ef` |
| Production fix prevents them | **PARTIAL** — 6 of 17 closed; 11 remain |
| Without weakening authorization or verification | **MET** — 2,626 product + 118 security tests green; controls green |
| Permanent tests cover direct and multi-cycle paths | **MET** — 23 ordinary chain tests + 41 round-2.1 + 12 round-1 |
| Memory cannot promote invalid outcomes | **NOT MET** — CE-1, CE-2, CE-3 mint positive knowledge; CE-4 retains poisoned positives |
| Restart and recovery do not restore false success | **NOT MET for restart** (CE-5); **MET for recovery** (CH-06) |
| Relevant security/approval/verification/recovery tests pass | **MET** |
| Exact branch, commit, commands, results, limitations, risks reported | **MET** — this document |

**The milestone is not reached.** Arion still cannot reliably distinguish what
it accomplished from what it merely stopped trying to do. The fix taught it to
distrust a *skipped* step; it has not taught it to remember *what the goal was*.

---

## 8. Remaining limitations of this red team

1. **The narrowing router is scripted.** I supply the narrower plan directly.
   Whether a live model would propose it is unmeasured — but the engine must be
   safe against any planner, and CH-09 shows the defect needs no model at all.
2. **CH-11 uses a compliant write capability.** I did not test wrong-resource
   writes against a protected-path boundary; the trust-base findings (RT-33,
   RT-35) remain open separately.
3. **CH-07b (poisoned `prefer` retargeting a read) did not reproduce** in this
   configuration. I report it as not reproduced, not as fixed — RT-01's
   read-retargeting path was not re-measured here.
4. **Ground truth for read objectives is file existence plus dispatch**, not a
   content digest. A capability returning wrong bytes for an existing file is
   not covered by these chains.
5. **I tested one candidate.** The other eight ship no production code, so they
   cannot change these outcomes — an inference from their diffs, not a test run.
6. **No CI exists.** Every result here is local (Python 3.11.2, pytest 9.2.0).
   There is no `.github/` on `main` or any candidate.
7. **Conflict risk is unchanged from round 2.1:** `851b650e` and `9ec54f5d`
   still conflict in `arion/memory/guidance.py`. Landing both memory patches
   side by side would leave one guard dead code.

---

## Appendix — evidence index

| File | Contents |
|---|---|
| `evidence/chains-baseline-8e490ef.txt` | 17 failed, 6 passed on unfixed `main` |
| `evidence/chains-fixed-113b788.txt` | 11 failed, 12 passed on the fixed system |
| `evidence/chain-details-baseline.txt` | full chain state, unfixed |
| `evidence/chain-details-fixed.txt` | full chain state, fixed — all 11 chains |
| `evidence/dump-chains.py` | the dump script |
| `evidence/product-suite-fixed.txt` | 2626 passed, 3 skipped, 8 xfailed, exit 0 |
| `evidence/security-suites-fixed.txt` | 118 focused security tests passed |
| `evidence/xfail-markers-to-flip.txt` | the 7 markers now XPASSing |
| `evidence/suite-full-review-branch.txt` | full suite on my branch: only the 46 intentional gate failures |
| `../round21/` | canonical contracts, 41-case suite, benchmark audit (preserved) |
| `../integration/` | round-1 integration review (preserved) |
| `../redteam/` | 50 scenarios, F-01–F-14, readiness gates (preserved) |
