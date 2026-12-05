# Candidate validation, round 2 — Agent 6

Date: 2026-12-05 (local). Tree validated: **2663 passed, 2 skipped, 13 xfailed, exit 0**.
No CI exists for any of these SHAs; nothing below is a release PASS.

## 1. Canonical candidate — what was produced, and what is still missing

| artifact | value |
| --- | --- |
| baseline main | `77dad38` |
| PR #30 head (mergeable=CONFLICTING) | `97d94d2` |
| dedupe base (merge-base with main) | `8e490ef` |
| rebase command | `git rebase --onto 77dad38 8e490ef` (detached worktree at `97d94d2`) |
| result | **49 commits replayed, 1 dropped (`d812726`, audit-harness import already upstream), 0 conflicts** |
| candidate commit (local, worktree) | `293b9b7` |
| candidate tree | `22121b00ed3ad173716c789ac7ab2dfbba47abb5` |
| published as (this branch) | `0464924`, then `37effda` after this round's fixes |

**Blocker, stated plainly:** the branch `candidate/reliability-2026-12-05` does
**not** exist on `origin`, and this session may only push
`arena/37d122c8-arion` (`git ls-remote` checked; two push attempts refused).
What is published is the *tree-equivalent* content: candidate tree + this
branch's `docs/coordination/**`, with the provenance recorded in the commit
message. Creating the canonical branch name requires Agent 1 / the coordinator
to push it from `293b9b7`, or to authorise a rename.

## 2. Gate matrix on the candidate

| gate | base `293b9b7` | now (`37effda`) | evidence |
| --- | --- | --- | --- |
| F10 crash/duplicate read | not reproduced | not reproduced, harness hardened | `pytest-candidate-after-fix.txt` |
| R3-G03 denial from wording | not reproduced (exit 0) | not reproduced (exit 0) | `scripts/probe_candidate_gates.py --case g03` |
| R3-G04 goal terminality | **reproduced** (exit 1) | **not reproduced** (exit 0) | `r3-g04-candidate-after-fix.txt` |

Suite progression: base `293b9b7` 2651 passed / 3 skipped / 14 xfailed →
`37effda` 2663 passed / 2 skipped / 13 xfailed (G01 promoted from strict xfail).

## 3. R3-G04 — reproduced on the candidate, then fixed

Five `run_goal` calls on a goal whose required `filesystem.read` is refused by
policy (`allowed_scopes=set()`):

```
base:  call0 active 1 task  [failed]
       call1 active 2 tasks [failed, completed]   <-- only step SKIPPED, required
       call2..4 active 3,4,5 tasks                <-- one failed task per call
now:   call0 blocked 1 task [failed]
       call1..4 blocked 2 tasks [failed, failed]  <-- stable
```

The false success on the base: the second task's single step is `skipped`
(memory guidance), `required=True`, and the engine reported `task.completed`
followed by `goal.blocked` — a manufactured success on a policy that grants
nothing.

Fix (`arion/orchestration/engine.py`, `arion/cognition/progress.py`):

* `_required_work_blocker` / `_fail_task_on_skipped_required` — a task with any
  REQUIRED step skipped is terminally FAILED (`outcome="skipped_required"`,
  `task.failed` event), guarded at **both** completion sites.
* `_refusal_cause` / `_block_on_refused_required_work` — a failing task whose
  required work was DENIED (step-correlated `permission.denied`/`approval.denied`
  event) or SKIPPED blocks its goal durably. The skipped case reuses the
  candidate's existing `work_skipped` blocker and `goal.work_skipped` event
  instead of introducing a second vocabulary.
* Bounded terminality: one authorization refusal may still replan (a fresh
  approval can arrive); the **second consecutive** refusal blocks.
* `progress.py`: skipped-required evidence outranks `replan` when skipped work
  is the whole story (no executed step failed); genuine failures keep replan
  (`latest_plan_unexplained_failures`).

## 4. F10 — false green removed

`scripts/audit_issue18_repro.py` treated a bare child returncode as "not
reproduced", so a child that died on `ModuleNotFoundError` (wrong tree) read as
a pass. The crash child now prints `ARION_ATTEST {arion_file,python,cwd}`, the
parent injects `PYTHONPATH=<repo root>`, and a missing / foreign-tree /
no-crash-point attestation yields `harness_error` (never `reproduced=False`).
`tests/test_f10_child_attestation.py` covers this with a real subprocess
positive control.

## 5. Tests that changed expectation — contract changes, not loosening

Every changed assertion moves *away* from success, never toward it:

| test | was | now |
| --- | --- | --- |
| `test_step_skipped::test_all_steps_skipped_completes_with_audit` | `COMPLETED` | `FAILED` + `skipped_required` audit |
| `test_step_skipped` (3 others) | `COMPLETED` | `FAILED`, same skip/audit/dependency invariants |
| `test_f03_skipped_work::test_memory_skip_...` | `["failed","completed"]` | `["failed","failed"]` |
| `test_f03_skipped_work::test_clearing_the_blocker_...` | 2 tasks | 2 tasks, documented bound |
| `test_f03_skipped_work::test_failed_authoritative_...` | `replan` | `skipped_work`; new executed-failure precedence test |
| `test_replanning::test_replan_after_failure_cycle` | "a later task succeeded" | "the replanned task is not a success" |
| `test_false_success_memory_invariant` | `["failed","completed"]` | `["failed","failed"]` |
| `test_round22_false_success_loop::test_c04` | 3 tasks for 3 calls | 2 tasks, stable |
| `test_round3_coordination_gates` G01 | `xfail(strict)` | ordinary passing gate |

New permanent ordinary tests: `tests/test_candidate_required_work_truth.py`
(5, incl. restart durability and a wording positive control),
`tests/test_f10_child_attestation.py` (5).

## 6. What is still open

1. `candidate/reliability-2026-12-05` must be created on origin by someone with
   branch rights (see §1).
2. Optional work is still unmodelled: `PlanStep` has **no `required` field**, so
   the "legacy missing flag = required" rule is currently expressed as
   `getattr(step, "required", True)`. Declaring work optional (rather than
   silently treating every skip as a failure) needs the field before this
   contract can distinguish optional skips from required ones.
3. F07b resource-role approval binding and Agent 22's HTTP verification are
   untouched.
4. Exit criteria still require a real Actions run on the exact SHA and Agent 28's
   PASS.
