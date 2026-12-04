# Arion — Central Integration and Validation Round

**Consolidated review · Agent 19 · branch `arena/10181e62-arion` · baseline `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` (`main`)**

Prepared 2026-12-04 (sandbox clock, UTC). All test results in this document are **local**;
this repository has no continuous integration (verified in §6).

> **Update, 2026-12-04 (Round 2.1).** Three branch heads moved after this report was
> written: PR #29 `8bdff5f` → `2b20fc7`, `arena/851b650e-arion` `9589780` → `113b788`
> (now **PR #30**, with a new production-code commit `30f0dee`), and a new branch
> `arena/37d122c8-arion` at `79d2a67`. The scenario of §1.3 and the invariant file of
> §1.7 were re-run on those heads; the results are in
> [`round-2.1-recheck.md`](round-2.1-recheck.md) and **supersede §1.1's "neither closes
> it", the `851b650e` and PR #29 rows of §1.3 and §1.4, the "Closed by" cells of §1.5,
> and §3.2 item 1 / §3.7 step 3** to the extent stated there. Everything else in this
> report remains pinned to the commits named in it. Two defects in the invariant file
> itself were found and fixed during the re-check (a restart test that failed on a
> setup error, and a substring check that counted a negated mention as a claim); on
> `main` the totals are unchanged at 9 passed / 11 strict xfailed.

---

## 0. Scope, method, and what this document is

**Scope.** Every branch that shares the baseline commit `8e490ef` with `main` (ten
branches), the six open pull requests, and the round's priority question: *can Arion
incorrectly believe it completed a task, retain that belief, and act on it?*

**Method.** Nothing in another agent's report was taken on trust. Every load-bearing
claim below was re-derived in this sandbox from the code and from runs: branch
provenance from `git`/`gh`, the false-success chain from a live engine probe and a
permanent test file, each candidate fix by running the same test file against the tree
that carries it, and each branch's "the suite is green" claim by running the suite here.
Where I could not confirm something I say so (§4, §5).

**Constraints honoured.** No branch was merged. No new autonomous subsystem was created.
No ADR number was assigned. No other agent's subsystem was rewritten — this round adds
one test file and documents only. All existing findings, benchmark outputs and
regression tests are untouched.

**Two other "integration review" documents appeared while this round was running**, and
this one is independent of both:

| Document | Where it lives | Relationship |
|---|---|---|
| `docs/central-integration-review-2026-12-03.md` | pushed to **PR #29's** branch at `8bdff5f` | Same question, same answer for `main`. I confirm its core finding, reproduce its suite counts, and **disagree with its conclusion that the chain is closed** (§4). |
| `docs/agent_reports/AGENT4_INTEGRATION_REVIEW.md` | pushed to Agent 4's branch at `6e56856` | Same question from the memory side. Its three desired-invariant gates are still red on every tree I tested, including PR #29's (§1.4). |

**This review covers four branches those two documents do not**: `arena/851b650e-arion`
(no pull request; the largest body of safety work in the repository), and the three
design-only branches for Agents 3, 4 and 10 (none has a pull request).

---

## 1. The priority question

> Can Arion incorrectly believe it completed a task, retain that belief, and act on it?

### 1.1 Answer

**On `main`: yes — through one chain with six links, reproduced end to end.** A goal
whose only step is skipped by memory guidance reaches task `COMPLETED`, a `completed`
episode, a high-confidence "goal is achievable" reflection, `prefer` guidance ("prior
success") for a resource that never executed, durable "is achievable" beliefs, a goal
`COMPLETED` at progress 1.0, and a `strategy_outcomes` row that records the plan as
`succeeded`. The next planning context is built from those records.

**Two fixes exist on two different branches. Each closes part of the chain; neither
closes it.** PR #29 (`8bdff5f`) closes the knowledge layer for the all-skipped case.
`arena/851b650e-arion` (`4773ab3`, "F03") closes the goal layer. On either branch alone
the answer to the question is still "yes" through the links the other branch fixes, and
on both branches the task status, the episode outcome and the strategy-outcome record
still report success for work that never ran.

**Update (Round 2.1).** At `113b788` (PR #30) the branch closes the knowledge layer as
well: goal `blocked`, episode `failed` with `skipped: [0]`, an honest reflection, no
"achievable" belief, `avoid` guidance only, and no `succeeded` strategy row. The
sentence above is true at `9589780` and false at `113b788`. See
[`round-2.1-recheck.md`](round-2.1-recheck.md) §1.

### 1.2 The chain on `main` (file and line at `8e490ef`)

| # | Link | Where |
|---|---|---|
| 1 | A task with no `PENDING` step is `COMPLETED` whatever the mix of `SUCCEEDED`/`SKIPPED`; `task.completed` reports `skipped_steps` | `arion/orchestration/engine.py:3008` (in `_run_task_owned`, def 2827) and `:3658` (in `_complete_task_shared`, def 3638) |
| 2 | `episode_outcome_for` maps `COMPLETED` to `"completed"` without looking at the steps | `arion/memory/lifecycle.py:26` |
| 3 | The reflector's completed branch: "All planned steps succeeded and passed verification", lesson "…is achievable" (line 69), confidence `high` | `arion/memory/reflector.py:65-70` |
| 4 | `build_guidance_for_episode` completed branch: `_first_successful_resource` returns `None`, the fallback `_first_resource` returns the first **declared** resource regardless of status → `prefer`, reason "prior success" | `arion/memory/guidance.py:243-247` (helpers at 150–162) |
| 5 | `prefer` → semantic belief "`<cap>/<action>` on `<resource>` is achievable" (0.675); lesson → procedural belief (0.90); re-created after restart by `learn_from_terminal_tasks` | `arion/cognition/deriver.py:79`, `arion/orchestration/engine.py` (5453–5547) |
| 6 | Goal evaluator Rule 8 treats `SKIPPED` as handled → `complete`, progress 1.0; `GoalManager.transition` then writes `strategy_outcomes.outcome = "succeeded"` | `arion/cognition/progress.py` (Rule 8), `arion/cognition/goals.py:313-336` |

Link 6's strategy row is consumed by `StrategySelector._prefer_from_history`
(`arion/cognition/strategy.py:335-395`) as success evidence for similar goals.

### 1.3 One scenario, three trees

Scenario (`docs/integration-review/evidence/probe_false_success_chain.py`): a real
`build_engine`, policy `filesystem:read` only, a boundary that denies `README.md`;
`run_goal` is called twice on the same goal. Cycle 1 is denied; cycle 2 retrieves the
denial, finds no alternative and skips the only step. Raw output for each tree is in
`docs/integration-review/evidence/false-success-probe-*.json`.

| Observation after cycle 2 | `main` `8e490ef` | PR #29 `8bdff5f` | `851b650e` `9589780` |
|---|---|---|---|
| Goal status | **completed** (progress 1.0, `all_work_complete`) | **completed** (progress 1.0) | **blocked** (`skipped_work`) |
| Task status | **completed**, 1 step `skipped` | **completed**, 1 step `skipped` | **completed**, 1 step `skipped` |
| `task.completed` detail | `{steps: 1, skipped_steps: 1}` | same | same |
| Episode outcome | **completed** | **completed** | **completed** |
| Reflection | `high`, "Goal 'read README.md' is achievable…" | `low`, "…produced no executed, verified work." | `high`, "…is achievable…" |
| Beliefs | semantic "…on 'README.md' is achievable" 0.675; procedural lesson 0.90 | no "achievable" belief; procedural "no executed, verified work" 0.40 | as `main` |
| Next planning guidance | `avoid` **and** `prefer` README.md ("prior success") | `avoid` only | `avoid` **and** `prefer` README.md |
| `strategy_outcomes` | v2 `avoid_known_failures` **succeeded** | v2 `avoid_known_failures` **succeeded** | no row for v2 |

`README.md` is never read in any of the three runs.

*Superseded in part:* the PR #29 and `851b650e` columns describe `8bdff5f` and
`9589780`. For `2b20fc7` and `113b788` see [`round-2.1-recheck.md`](round-2.1-recheck.md) §1.

### 1.4 What each existing fix closes, measured with one test file

`tests/test_false_success_invariant.py` (this round, §1.7) was run unchanged against
each tree. "XPASS" means a strict-xfail desired-invariant test now passes — the signal
that the behaviour changed.

| Tree | Result of the 20 tests | Which gaps moved |
|---|---|---|
| `main` `8e490ef` | 9 passed, 11 xfailed, exit 0 | — |
| PR #29 `8bdff5f` | 9 passed, 9 xfailed, **2 XPASS** | all-skipped `prefer` guidance; all-skipped "achievable" knowledge |
| `851b650e` `9589780` | 9 passed, 9 xfailed, **2 XPASS** | goal completion (skipped-only and partially skipped) |

*Superseded in part:* with the corrected invariant file (addendum §3) PR #29 `8bdff5f`
shows **3** XPASS (the restart test was passing for the wrong reason) and
`851b650e` `113b788` shows **7**. See [`round-2.1-recheck.md`](round-2.1-recheck.md) §2.

Agent 4's independent file `tests/test_agent4_false_success_memory_regression.py`
(5 positive controls + 3 strict-xfail gates) was also run against both fixed trees:
**5 passed, 3 xfailed on each — unchanged from `main`.** PR #29's guard checks only
"did any step succeed?"; in Agent 4's partial-skip fixture one step succeeds without
declaring a resource and the skipped step's resource is still offered as "prior
success". My file carries the same case
(`test_partial_skip_prefers_nothing_when_only_the_skipped_step_declares_a_resource`),
and it is red on all three trees.

### 1.5 The gaps, stated precisely

| ID | Gap | Closed by |
|---|---|---|
| GAP-1 | An all-skipped plan reaches task `COMPLETED` | nothing |
| GAP-2 | That run yields a `completed` episode, `prefer` guidance for a never-executed resource, an "achievable" belief and lesson, retained across restart and visible to the next planning context. Partial variant: when no succeeded step declares a resource, `prefer` names the skipped step's resource | PR #29 closes the all-skipped `prefer`/belief half only; nothing closes episode outcome, restart retention of the `completed` label, or the partial variant. **Update:** at `113b788`, PR #30 closes all of these for the denied→skipped scenario, including the partial variant (addendum §2); `37d122c8` closes the same three as PR #29 |
| GAP-3 | A goal whose latest plan has skipped steps is `COMPLETED` at progress 1.0, and the plan is written to `strategy_outcomes` as `succeeded` | `851b650e` F03 closes both (a blocked goal writes no `succeeded` row) |
| GAP-4 | A read-only step that carried no policy of its own is verified by the historical `non_empty` default (`bool(result)` — an empty file passes) and is not recorded as `unverifiable` | nothing |
| GAP-5 | A custom **mutating** capability whose `ActionSpec` declares no `default_verification` executes a step that carried no policy of its own, under shape-only `non_empty` | nothing |

**GAP-5 mechanism.** `PlanStep.verification` defaults to `non_empty`; `PlanStep.to_dict`
always serialises a policy and deliberately omits `verification_absent`
(`arion/state/models.py:119-160`). The engine's refusal branch
(`_normalize_step_verification`, `engine.py:5000-5030` → `resolve_verification_policy`,
`registry.py:405-470`) therefore only fires for a stored plan that literally lacks the
`verification` key, or for an unknown policy name. `validate_capability_declaration`
(`registry.py:229-327`) does not require a mutating action to declare a default. The
existing test `test_verification_engine_authority.py::test_mutation_with_no_usable_policy_is_refused_before_executing`
covers the **unknown policy name** case, not this one.

**A second door into the same room (Agent 4's "Chain 1", which I confirm).** A step that
succeeds with `verification=None` is recorded as `unverifiable` in the episode
(`arion/memory/lifecycle.py:115`) — and nothing reads that marker: `grep -rn unverifiable arion/`
returns the writer and one comment. The knowledge layer treats `status == succeeded` as
verified evidence. This is the same defect as GAP-4 seen from the other side.

### 1.6 Independent corroboration

The same chain was reproduced, independently, by four parties: Agent 3 (defect D1 in
`docs/research/agent3-continuous-learning-engine.md`, with the same 0.675 / 0.90
confidences), Agent 4 (R-B2), the PR #29 review (§1), and this round. Three independent
test files now pin it (§3.4). The finding is robust; what is not yet settled is the
remedy.

### 1.7 The permanent regression test

`tests/test_false_success_invariant.py` — 20 tests, no production code and no existing
test changed, deterministic and offline (ADR-008).

* **9 tests pass today and must keep passing**: verified success is recorded as success;
  denied work → task `FAILED`, episode `denied`, `avoid` only; failed work → episode
  `failed`; verification failure → `verification.failed`, task `FAILED`; unknown policy
  fails closed; an unconfirmed mutation (a write that misreports its size) → step
  `FAILED`, `mutation.requires_recovery`, recovery required; the registry default
  outranks a shape-only policy the plan asked for; the resolver seam refuses a mutating
  action with no policy and no default; a partially skipped plan never prefers the
  skipped resource when a succeeded step declares one.
* **11 strict-xfail tests** encode GAP-1…GAP-5. Strict mode means each reports XPASS the
  moment the behaviour changes, forcing the marker to be removed in the same commit.
* Every scenario runs the real `build_engine`, real SQLite stores, the deterministic
  planner and the real memory/cognition loop. The skip is produced by memory guidance
  across two `execute_goal` calls — it is not injected.

How it differs from the other two files, and why the difference matters:

| File | Tests | Skip is | Covers |
|---|---|---|---|
| `tests/test_false_success_invariant.py` (this round) | 20 | produced by real memory guidance over two runs | task, episode, guidance, beliefs, restart, goal, strategy outcome, verification resolution |
| `tests/test_false_success_regression.py` (PR #29 `8bdff5f`) | 9 | injected (`step.status = SKIPPED`) | memory layer; asserts the all-skipped `COMPLETED` task is "by design" |
| `tests/test_agent4_false_success_memory_regression.py` (Agent 4 `6e56856`) | 8 | injected | memory layer, including the `unverifiable` door and the partial-skip variant |

---

## 2. Per-branch review

### 2.1 Provenance (verified 2026-12-04 02:4x–03:1x UTC)

All branches below have merge-base `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` with `main`
and are pushed to `origin`. "Ahead" is commits over that base.

| Branch | Head | Ahead | Diff vs `main` | PR | What it is | Verdict |
|---|---|---|---|---|---|---|
| `arena/82c68d7f-arion` | `1bbad35` | 2 | 7 files, +1,228 | **#21** open | Issue #18 adversarial audit: report, evidence, 2 scripts, 12 strict-xfail gates | retain as evidence; subsumed |
| `arena/8f47cc1a-arion` | `7c3bce9` | 23 | 39 files, +7,308/−50 | **#25** open | F05/F06/F10 containment and crash integrity + the audit harness; `ADR-064-in-doubt-mutation-fencing.md` | retain via #27; close as subsumed |
| `arena/54b03334-arion` | `563f7f4` | 24 | 41 files, +7,353/−50 | **#27** open | #25 + `requirements-dev.lock` + `.gitignore` | retain as the merge vehicle, retitled |
| `arena/39a8d010-arion` | `89bfecf` | 1 | 9 files, +2,512 | **#28** open | Agent 9: safe self-improvement design; `ADR-064-safe-self-improvement-boundary.md` | retain as design; scope conflict (§3.8 SB-8) |
| `arena/9ec54f5d-arion` | `8bdff5f` | 2 | 29 files, +7,161/−5 | **#29** open | `arion/resource/` (Agent 11, 130 tests) **+ a central-review commit** (2 memory guards, 9 tests, 525-line review); `ADR-064-resource-governor-budgeting.md` | split; retain parts, redesign the fix (§2.2) |
| `arena/774aeba4-arion` | `6e56856` | 2 | 13 files, +3,388 | none | Agent 4: LTM v2 design (11 docs) + review + 8-test memory gate | retain design and tests |
| `arena/b359d664-arion` | `c68132e` | 1 | 1 file, +4,041 | none | Agent 3: continuous-learning engine design | retain P5/P6 as the semantic core; do not build yet |
| `arena/b976ac2b-arion` | `5e87162` | 1 | 21 files, +5,797 | none | Agent 10: capability system design, 8 JSON Schemas, sandbox spec, benchmarks | retain as design; D2/D3 binding |
| `arena/851b650e-arion` | `9589780` | 44 | 80 files, +14,682/−137 | **none** | Issue #22 remediation F01–F12 + audit and design docs | retain; needs a PR and per-finding review |
| `arena/10181e62-arion` | this branch | — | — | none | Agent 19: Mission A research (9 docs) + this round | — |
| `arena/01a01a16-arion`, `arena/01a02e85-arion` | `4e2ab87`, `70d08a7` | — | — | none | **No merge base with `main`** (unrelated history, pre-squash) | not reviewed; archive |

Two branches are not independent of each other: #27 contains all of #25's 23 commits and
#25 contains the audit import of #21's content (`d812726`). `851b650e` contains all of
#25's commits and 23 of #27's 24 (it lacks `563f7f4`, the lockfile commit).

### 2.2 Notes on the code-bearing branches

**PR #29 — `arena/9ec54f5d-arion` @ `8bdff5f`.** Dependencies: none on other branches.
`arion/resource/` imports only the standard library, its own modules and
`arion.state.models` (`new_id`, `utcnow`) — verified by grepping its import lines — and
nothing outside the package imports it: it is not wired into the engine, which is
deliberate and stated in its ADR. Authorization and approval surfaces are untouched by
construction. Test evidence: full suite here **2,194 tests, 0 failures, 0 errors,
2 skipped, exit 0** (210 s); its 130 tests pass as part of that. Incomplete: engine/CLI
integration is deferred; its dollar figures come from a simulated price table.
*Recommendation:* **split the branch.** The two memory guards and the review belong in
their own pull request (they have nothing to do with the governor), and the guard in
`guidance.py` needs the partial-skip and `unverifiable` cases before it can be called a
fix (§1.4, §4).

**PR #27 — `arena/54b03334-arion` @ `563f7f4`.** Dependencies: stacks on #25 → #21.
Authorization boundaries: the suite includes `test_recovery_ack_fresh_authorization.py`
(recovery acknowledgement is not fresh authorization) and is green; I did not audit each
of F05/F06/F10 individually. Test evidence: full suite here **2,215 tests, 0 failures,
0 errors, 11 skipped (9 strict xfail + 2 environmental), exit 0** (214 s). Incomplete
and unverified: **there is no workflow file in the branch** — `git ls-tree` for
`.github` is empty — so the "CI lane" in the title does not exist; the lockfile does.
*Recommendation:* retain as the merge vehicle for #21+#25 after retitling; close #21 and
#25 as subsumed; do not merge #25 on its own.

**`arena/851b650e-arion` @ `9589780` (no PR).** Dependencies: built on #25's head
(`7c3bce9`), not on #27. Content: F01 `44e271a`, F02 `5e8203d`, F03 `4773ab3`,
F04 `c8af969`, F07 `eb00517`, F08 `e598888`, F09 `cc32f4c`, F11 `81ffe06`,
F12 `52c14a2`, F10 crash windows `795894b`, concurrency evidence `8e4fb5e`, demo
correction `8fa9ca2`; plus `ARION_CURRENT_STATE_AUDIT.md`,
`RESIDUAL_RISK_DISPOSITION.md`, `F10_CRASH_RECOVERY_VERIFICATION.md` and a
456-line continuous-learning design. Authorization and approval: F07 binds an approval
to one exact payload and F11 closes the declaration taxonomies — both strengthen the
boundary; the suite is green. Test evidence: full suite here **2,577 tests, 0 failures,
0 errors, 3 skipped, exit 0** (228 s), which reproduces the branch's own clean-environment
claim (2,577 collected / 2,574 passed / 3 skipped) exactly. I verified F03's behaviour
directly (§1.3, §1.4) and its 18-test file exists; I did **not** review F01, F02, F04,
F07–F12 individually, which is what issue #22's acceptance criteria ask of an independent
reviewer. Its own audit lists that review as outstanding, plus an open provenance
question about `Claude Code` co-author trailers on PR #25 commits (I can confirm the
trailers are present in the commit metadata of `7c3bce9`; I cannot say who operated the
tool). *Recommendation:* retain; open a PR rebased on #27; this branch is the goal-level
half of the false-success fix and the knowledge-layer half is missing from it.

**PR #28 — `arena/39a8d010-arion` @ `89bfecf`.** Design only; nothing to run. Its ADR
keeps authority out of the pipeline ("a proposal is data… never executed, never merged,
never self-approved"; a frozen T0 domain covering authorization, approvals and capability
contracts). Unverified by construction. *Recommendation:* retain as design; it conflicts
with Agent 10's decision D2 and with issue #22's acceptance criterion "no
self-modification … introduced" and needs a maintainer ruling before any implementation
(§3.8 SB-8).

**Design-only branches (Agents 3, 4, 10).** No code, no tests to run, no PR. Their
authorization claims are design statements: Agent 3's P1 (the learning engine may never
write policy, boundaries, `ActionSpec` metadata, approvals, locks, recovery, scheduler
weights or task/goal authority state) and its shadow-execution policy that "can only
narrow"; Agent 4's unchanged firewall ("memory is advice, never permission"); Agent 10's
one-way authority flow (`skill envelope ⊆ union(tool envelopes) ⊆ grants`) and "skills are
compositions, never code". I read these; I could not execute them.

### 2.3 Authorization and approval boundaries — what I verified myself

* On `main`: denied work never executes (`capability.executed` absent), the task fails,
  the episode is `denied`, guidance is `avoid` only; verification failure and unknown
  policy fail closed; an unconfirmed mutation requires recovery; the registry default
  outranks a plan's shape-only policy. All are passing tests in my file.
* The authorization request is built from the live `ActionSpec.required_scope`
  (`engine.py:1381`, `4359`), not from the step's declared `scope` — a plan cannot widen
  its own authorization by claiming a narrower scope.
* On #27 and `851b650e`: the full suites are green here, including the authorization,
  approval, boundary and recovery suites. That is evidence about the paths they exercise,
  not a proof for each fix.
* On #29: `arion/resource/` cannot affect authorization because nothing imports it.
* On every branch: no shell, subprocess or dynamic code execution was introduced
  (the suites that pin this are green on #27 and `851b650e`).

---

## 3. The eight judgments

### 3.1 Retain

1. **The issue #22 remediation on `851b650e`** (F01–F12), including F03's goal-level
   skipped-work blocking. Largest verified safety gain in the repository; reproduced
   green here; needs a PR and per-finding review.
2. **The #21 → #25 → #27 stack** as one merge (#27), with its lockfile. Reproduced green
   at `563f7f4`.
3. **PR #29's `arion/resource/` package and its 130 tests**, unwired, as the first spend
   ledger — plus the two memory guards, moved to their own PR and extended (§3.2).
4. **The three false-success test files** as findings; consolidate into one executable
   spec (§3.5 item 10).
5. **Agent 3's achievement predicate (P5) and evidence levels (P6)** as the semantic core
   of the ADR this round shows is missing. P5 already says what the code does not yet do:
   a positive learning signal requires every required step `SUCCEEDED`, none `SKIPPED`,
   a verification policy on every succeeded step, nothing `unverifiable`, and
   evidence-bound verification for mutations.
6. **Agent 4's LTM v2 design** (contradiction detection, provenance, correction,
   expiration) and its R-01 gates; **Agent 10's design**, with D2 ("skills are
   compositions, never code") and D3 (one-way authority flow) treated as binding
   constraints on any future capability expansion; **Agent 9's design** as a record of
   what a self-improvement pipeline would have to guarantee.
7. **PR #16** (charter, roadmap, agent workstreams): docs only, no conflicts.
8. **Mission A's research package** on this branch (`docs/research/agent-19/`), which
   answers the consciousness question in issue #26 without claiming Arion is conscious.

### 3.2 Redesign

1. **The false-success fix.** Combine F03's goal-level blocking with a knowledge-layer
   guard that (a) derives `prefer` only from a step that succeeded **and** declared the
   resource **and** was not `unverifiable`, (b) never labels a zero-execution or
   skipped-only run `completed` at the episode level, and (c) never writes
   `strategy_outcomes.outcome = "succeeded"` for a plan whose required steps did not
   succeed. Agent 4's §6.4 and Agent 3's §12.1 are the two existing fix proposals; they
   agree with each other and with this. **Update (Round 2.1):** a candidate
   implementation now exists — commit `30f0dee` on PR #30 (`memory/guidance.py`,
   `memory/lifecycle.py`, `memory/reflector.py`, `memory/models.py`,
   `cognition/deriver.py`, two planners; +150/−26). It closes the scenario of §1.3 at
   `113b788`. It has not been reviewed here; GAP-1, GAP-4 and GAP-5 remain open on it.
2. **Terminal-state semantics.** Decide once, in an ADR from the registry, whether an
   all-skipped task stays `COMPLETED`. PR #29's suite asserts it is "by design"; F03
   treats skipped-only work as "not performed" at the goal level. If the task status
   stays, the episode outcome and the strategy outcome must not say "completed"/"succeeded".
   Existing tests that lock the current semantics
   (`tests/test_step_skipped.py`, `tests/test_replanning.py::test_step_skipped_within_goal_plan`,
   `tests/test_progress_evaluator.py::test_all_work_complete` / `::test_skipped_steps_counted`)
   must be updated deliberately, in the same commit, by their owners.
3. **Verification-policy contract (GAP-5, GAP-4).** Require `default_verification` on
   every mutating `ActionSpec` at registration — a construction-time refusal in
   `validate_capability_declaration`, in the ADR-061 D2 spirit — or serialise
   `verification_absent` so the fail-closed branch is reachable. Separately, make
   `unverifiable` an input to the knowledge layer instead of a write-only marker.
4. **ADR numbering.** Three files claim ADR-064:
   `ADR-064-in-doubt-mutation-fencing.md` (#25/#27/`851b650e`),
   `ADR-064-resource-governor-budgeting.md` (#29),
   `ADR-064-safe-self-improvement-boundary.md` (#28). The registry decides; nothing here
   assigns a number.
5. **Belief wording.** `DeterministicBeliefDeriver` words every `avoid` belief "…is not
   permitted by current policy", including avoidance learned from execution failures, and
   its docstring lists an `avoid (failed)` rule the code does not implement (Agent 3's D2;
   I saw the same mismatch independently). Safe direction, dishonest cause.
6. **PR #27's title and PR #29's composition.** "CI lane" for a branch with no workflow;
   a central review inside the governor's pull request.

### 3.3 Do not integrate as-is

1. **PR #29's claim that the false-success chain is "fixed and regression-gated".** It is
   fixed for the all-skipped knowledge layer only (§1.4, §4).
2. **PR #21 or #25 as separate merges** — subsumed by #27.
3. **PR #27 on the belief that CI will verify it** — no workflow exists; every green
   result in this repository is a local result.
4. **Agent 3's `arion/learning/` nine-stage loop, Agent 4's LTM v2 schema, Agent 10's
   capability-expansion architecture, Agent 9's self-improvement pipeline** — none should
   be implemented before the achievement/verification ADR exists and the false-success
   invariant holds at every layer. The learning loop is also a new autonomous subsystem,
   which this round is told not to create.
5. **The two pre-squash branches** `arena/01a01a16-arion` and `arena/01a02e85-arion`
   (unrelated history).

### 3.4 Overlapping components

| Category | On `main` | Elsewhere | Nature of the overlap |
|---|---|---|---|
| **Planners** | `intelligence/planner.py`, `model_planner.py`, `router.py`, `plan_schema.py`, `plan_validator.py`; `851b650e` adds `goal_coverage.py` and F01/F02 | Agent 11 routes model tiers; Agent 10 proposes two-tier planning; Agent 3 proposes hypothesis generation | No code conflict today. Three different meanings of "planning" must be named before any is wired. |
| **Schedulers** | `orchestration/scheduler.py` (step dispatch), `state/scheduler_work.py` (durable queue), ADR-024…031 | Agent 11 `resource/scheduling.py` (value/cost ranking); Agent 3's learning tick; Agent 4's catch-up jobs | Four schedulers. Composition order (rank → admit → dispatch → durable lease) must be documented before Agent 11 is wired. |
| **Memory systems** | `memory/{store,lifecycle,guidance,reflector,retrieval,consolidation}.py`, `cognition/{state,store,deriver,strategy}.py` | PR #29's two guards; Agent 4's LTM v2; Agent 3's LessonCards; `851b650e`'s 456-line learning design; Agent 10's learned procedures | **Five independent learning/memory proposals.** Two continuous-learning designs exist (Agent 3, `851b650e`). One owner per table. |
| **Resource managers** | `orchestration/resource_set.py`, `resource_identifiers.py` (action **targets**) | Agent 11 `arion/resource/` (compute **budgets**); Agent 4 retention/tiering; events retention (unowned) | Name collision on "resource"; three different things bounded. |
| **Policy engines** | `orchestration/authz.py` `ResourcePolicy` (authorization) | Agent 11 `model_policy.py`, `degradation.py`; Agent 10 authority grants; Agent 9 approval policy | Three kinds of "policy". An authorization decision must never be confused with a routing or pressure decision. |
| **Persistent stores** | one SQLite file: `SQLiteStorage`, `SQLiteMemoryStore`, `SQLiteCognitiveStore`, approvals, locks, scheduler registry | #25/#27 and `851b650e` modify `state/{store,intents}.py`; Agent 4's migration assumes a repair-before-index init order; Agent 3 adds `learning_*` tables | Merge-order sensitive; additive DDL only; one owner of store-init ordering. |
| **ADR registry** | ADR-001…063 | three ADR-064 files | Hard collision. |
| **False-success regression suites** | — | this round (20 tests), PR #29 (9), Agent 4 (8) | Three executable specs, two of them asserting different task-level semantics. |

### 3.5 Interfaces to standardize

1. **ADR registry** — numbering and status. Blocks #27, #28, #29.
2. **The achievement predicate and evidence vocabulary** — one definition of "validated
   success" (Agent 3's P5/E0–E4 is the best candidate), consumed by the episode builder,
   reflector, guidance builder, belief deriver, progress evaluator, strategy-outcome
   writer and the CLI.
3. **Terminal-state vocabulary** — `SKIPPED`-only work: task status, episode outcome,
   strategy outcome. One decision (§3.2 item 2).
4. **Verification-policy contract** — mutating actions declare a default; "absent" is
   representable; `unverifiable` is consumed.
5. **Spend ledger** — Agent 11's `BudgetLedger` as the single ledger; the provider's
   usage tokens (`model.response.received`) as the real-cost feed.
6. **`PlanningContext` digest contract** — one budget partition. Agent 3 wants a
   `lessons` section, Agent 4 wants tier markers, Agent 11 wants cache keys; today it is
   5 episodes / 3 reflections / 4,000 characters.
7. **Audit-event contracts and retention** — new kinds follow the existing contract; the
   `events` table needs an owner for pruning (the PR #29 review measured ~1 GB/day at
   2,500 goals/day; I did not reproduce that).
8. **Naming** — `resource`, `policy`, `scheduler` (see §3.4).
9. **Store-init and migration ordering** — one owner; additive only.
10. **Test conventions** — strict-xfail desired-invariant gates (PR #21's convention) for
    every confirmed defect; one home for the false-success executable spec, with the
    other two files kept as provenance or removed by their owners.

### 3.6 Tests that give independent evidence

All local. Environment: Linux, 2 vCPU, 3.85 GiB, Python 3.11.2, pytest 9.2.0 in
`/home/user/Arion/.venv`. **No GitHub Actions exists**: `gh api …/actions/workflows`
returns `total_count: 0` and `gh run list` is empty. The console summary line is not
emitted in this sandbox, so counts are read from `--junitxml`.

| Evidence | Command (from the tree under test) | Result |
|---|---|---|
| `main` baseline | `pytest -q -p no:cacheprovider --ignore=tests/test_false_success_invariant.py --junitxml=…` | 2,055 tests, 0 failures, 0 errors, 2 skipped, exit 0 (239.7 s) |
| `main` + this round's file | `pytest -q -p no:cacheprovider --junitxml=…` | 2,075 tests, 0 failures, 0 errors, 13 skipped (2 environmental + 11 strict xfail), exit 0 (209.5 s) — see the note below |
| This round's file on `main` | `pytest tests/test_false_success_invariant.py -q -rxX` | 9 passed, 11 xfailed, exit 0 |
| Same file on PR #29 `8bdff5f` | same, in that tree | 9 passed, 9 xfailed, **2 XPASS(strict)** |
| Same file on `851b650e` `9589780` | same, in that tree | 9 passed, 9 xfailed, **2 XPASS(strict)** |
| Agent 4's R-01 file on PR #29 and on `851b650e` | `pytest tests/test_agent4_false_success_memory_regression.py -q -rxX` | 5 passed, 3 xfailed on each |
| PR #27 stack `563f7f4` | `pytest -q -p no:cacheprovider --junitxml=…` | 2,215 tests, 0 failures, 0 errors, 11 skipped, exit 0 (214.1 s) |
| `851b650e` `9589780` | same | 2,577 tests, 0 failures, 0 errors, 3 skipped, exit 0 (228.3 s) |
| PR #29 `8bdff5f` | same | 2,194 tests, 0 failures, 0 errors, 2 skipped, exit 0 (210.1 s) |
| Three-tree scenario | `PYTHONPATH=<tree> python docs/integration-review/evidence/probe_false_success_chain.py` | §1.3 |

The 5-test difference between these counts and the PR #29 review's (2,050 / 2,210 / 2,189)
is `tests/smoke/test_live_provider.py`: five tests, one of them skipped without provider
credentials. Both sets of numbers are correct for their commands.

**An intermittent failure in an existing test, disclosed.** The first full-suite run of
`main` + this round's file ended with **1 failure**:
`tests/test_concurrency_model.py::test_crash_mid_flight_restart_resumes_without_duplicate`
asserted that a step's durable `lock_wait` metadata had been written before a simulated
crash, and it was `None`. The re-run in the table above passed. Follow-up: the test
passes 6/6 alone, 3/3 with two CPU-bound loops running, and 3/3 when this round's file
runs before it in the same process; across all ten full-suite runs on this machine
(every tree in this report) it failed once. It is timing-dependent, it is not caused by
this round's file, and it is the same class of problem as issue #22's checklist item 6
("replace the observed wall-clock-only concurrency threshold with barrier/overlap
evidence"), which `851b650e` fixed for a different test (`8e4fb5e`). See SB-13.

### 3.7 Integration sequence

**Step 0 — maintainer decisions (all blocking).**
(a) Stand up the ADR registry and renumber the three ADR-064 files.
(b) Land a CI workflow with a token that has `workflows` scope; require it green from
    step 2 onward.
(c) Rule on the two semantic questions: the terminal state of all-skipped work, and
    whether self-modification is in scope at all (SB-8).

**Step 1.** Merge #16 (docs only).

**Step 2.** Merge #27 (the #21+#25 stack; reproduced green here). Close #21 and #25 as
subsumed. Do not merge #25 alone.

**Step 3.** One false-success pull request on top of #27, containing: F03's goal-level
blocking (from `851b650e`), the extended knowledge-layer guard (§3.2 item 1), the
episode- and strategy-outcome corrections, the mutating-`default_verification`
registration rule, and one consolidated executable spec. This is the round's priority and
should not wait behind any design package.

**Step 4.** Open the PR for `851b650e` (F01–F12) rebased on #27, with the per-finding
independent review that issue #22 requires. This review covers F03 only.
**Update (Round 2.1):** that pull request now exists as **PR #30** (head `113b788`,
opened for independent review, not as a merge request) and its head already carries a
candidate for step 3 (`30f0dee`). The two steps should be reviewed together, because
the false-success fix would otherwise be merged twice.

**Step 5.** Merge #29's `arion/resource/` unwired, after the central-review commit has
been split out (step 3).

**Step 6.** Design packages → ADRs from the registry, in dependency order: achievement
and verification semantics → memory (Agent 4) → capability expansion (Agent 10) →
learning engine (Agent 3) → self-improvement (Agent 9), the last only if step 0(c)
allows it.

**Step 7.** Follow-ups: events retention; belief wording; GAP-4 ruling; naming document;
archive the two pre-squash branches.

Rationale: governance → verification infrastructure → the safety fix → the remediation
stack → additive subsystems → design. Every merge after step 1 is gated on CI, because
until then "the tests pass" is a self-report.

### 3.8 Remaining safety blockers

| ID | Severity | Blocker | Evidence | Owner |
|---|---|---|---|---|
| SB-1 | **Critical** | On `main`, skipped work becomes task/episode/goal `COMPLETED`, `prefer` guidance, "achievable" beliefs and a `succeeded` strategy row | §1.2–1.4 | step 3 |
| SB-2 | High | Unverified success is treated as success knowledge: the `unverifiable` marker is written and never read; shape-only `non_empty` is a default for read-only steps | §1.5 (GAP-4, Agent 4 Chain 1) | step 3 |
| SB-3 | Medium–High | A custom mutating capability with no `default_verification` executes a step that carried no policy, under shape-only verification | §1.5 (GAP-5) | step 3 |
| SB-4 | High (process) | No CI anywhere; PR #27's "CI lane" has no workflow file | §3.6 | maintainer |
| SB-5 | High (process) | The largest safety branch (`851b650e`, F01–F12) has no pull request and no per-finding independent review | §2.2 | branch owner |
| SB-6 | Medium | Three false-success suites and two partial fixes encode conflicting semantics; one is inside the governor's PR | §1.4, §1.7, §3.4 | step 3 |
| SB-7 | Medium | `strategy_outcomes` records `succeeded` for a plan that executed nothing (on `main` and on PR #29) | §1.3 | step 3 |
| SB-8 | High (strategic) | Scope conflict: Agent 9 designs code evolution; Agent 10's D2 forbids synthesising or executing code; issue #22's acceptance criteria forbid introducing self-modification | §2.2, §3.1 | maintainer |
| SB-9 | Medium (process) | ADR-064 claimed three times | §3.2 item 4 | registry |
| SB-10 | Medium | `events` retention unowned (growth figure from the PR #29 review, not reproduced here) | §3.5 item 7 | unassigned |
| SB-11 | Low (governance) | Provenance question about `Claude Code` trailers on PR #25 commits, raised by `851b650e`'s audit | §2.2 | coordinator |
| SB-12 | Low (process) | Local commits are lost between rounds in this sandbox (observed by Agent 4 and by this round); only pushed branches survive | §6 | all agents |
| SB-13 | Low–Medium | `tests/test_concurrency_model.py::test_crash_mid_flight_restart_resumes_without_duplicate` is timing-dependent and failed once in ten full-suite runs here; a green suite is therefore not fully deterministic on a loaded 2-vCPU machine | §3.6 | test owner |

---

## 4. Where I disagree with, or could not confirm, other reports

1. **PR #29 review, §0 item 1: "The false-success question has a YES answer on `main` —
   and it is now fixed and regression-gated."** Agree on `main`. The fix closes the
   all-skipped knowledge layer — my GAP-2 `prefer` and "achievable" tests XPASS on
   `8bdff5f` — and nothing else. Still red on that tree: task `COMPLETED`, episode
   `completed`, restart retention of that label, goal `COMPLETED` at 1.0, the
   `succeeded` strategy row, the partial-skip variant, GAP-4 and GAP-5. Agent 4's three
   gates are unchanged there.
2. **PR #29 review, §1.3: "Verification refused (mutating action with no usable
   verification policy)… already gated."** True for an unknown policy name and for
   `verification=None` held in memory. Not true for a step that carried no policy and is
   persisted: `to_dict` writes `non_empty` and drops `verification_absent`, and the
   mutation executes (§1.5).
3. **PR #29 review, §1.6: the all-skipped `COMPLETED` task is "the designed contract…
   non-blocking."** It is the current contract, and it is pinned by existing tests. It is
   also the root of links 2, 3 and 6, and it is in tension with F03. I treat it as a
   decision for the registry (SB-1), not as settled.
4. **Counts.** The PR #29 review's 2,050 / 2,210 / 2,189 and my 2,055 / 2,215 / 2,194 are
   the same trees with and without `tests/smoke`. Not a discrepancy.
5. **PR #29 review: "#27's workflow file was rejected at push time… lives only in a PR
   comment."** I confirmed there is no workflow file and no run; I did not read the
   comment.
6. **Agent 4, Chain 1 (the `unverifiable` marker is ignored).** Confirmed by grep: the
   marker is written in `memory/lifecycle.py` and read nowhere.
7. **Agent 3, D1 and D2.** D1 reproduced here with the same confidences. D2 confirmed by
   reading `cognition/deriver.py`.
8. **`851b650e` audit: "Task-level SKIPPED semantics are unchanged."** Confirmed, and the
   knowledge layer is unchanged there too: my GAP-2 tests are red on that branch, so a
   blocked goal still leaves "achievable" beliefs and `prefer` guidance behind.
9. **Agent 11: "pure logic — no I/O, no network, no credentials."** Consistent with the
   import surface I grepped (standard library, its own modules, `arion.state.models`).
   I did not read all ten modules.

---

## 5. What this review does not establish

* That F01, F02, F04, F07, F08, F09, F11, F12 on `851b650e`, or F05/F06/F10 on #25/#27,
  are individually correct. The suites are green; issue #22 asks for a per-finding
  reproduction, and I did one (F03).
* Anything about the live model path: no provider was contacted.
* The performance, recall and cost figures in the design packages, or the events-growth
  figure in the PR #29 review.
* That the three design packages' safety claims hold — they are designs.
* Anything about consciousness. That is Mission A (`docs/research/agent-19/`), and its
  conclusion is that nothing in this repository is evidence of experience.

---

## 6. Reproduction appendix

```bash
# environment
python3 -m venv .venv && .venv/bin/python -m pip install "pytest>=8.0"   # 9.2.0
# branches (all heads, without touching the working branch)
git fetch origin '+refs/heads/*:refs/remotes/review/*'
git for-each-ref --format='%(refname:short) %(objectname:short)' refs/remotes/review

# a tree under test, extracted without a worktree
mkdir -p /tmp/tree && git archive review/<branch> | tar -x -C /tmp/tree

# counts (the console summary line is not emitted in this sandbox)
.venv/bin/python -m pytest -q -p no:cacheprovider --junitxml=/tmp/j.xml
# read tests/failures/errors/skipped/time from the <testsuite> element

# the scenario of §1.3
PYTHONPATH=/tmp/tree .venv/bin/python docs/integration-review/evidence/probe_false_success_chain.py

# the invariant file against any tree
cp tests/test_false_success_invariant.py /tmp/tree/tests/
cd /tmp/tree && /home/user/Arion/.venv/bin/python -m pytest tests/test_false_success_invariant.py -q -rxX
```

**A note on provenance (SB-12).** Mission A's commit `81caf1f` was created and confirmed
in an earlier round; when this round started, `HEAD` was back at `8e490ef` and
`docs/research/` was untracked again, with no reflog entry. Agent 4 reports the same
event for its own branch. The files survived; the local commit did not. Everything in
this round is therefore committed on `arena/10181e62-arion`; it has **not** been pushed.

---

## 7. Deliverables of this round

| Path | What |
|---|---|
| `tests/test_false_success_invariant.py` | 20-test permanent end-to-end invariant (9 pass, 11 strict xfail on `main`) |
| `docs/integration-review/central-integration-and-validation-report.md` | this document |
| `docs/integration-review/evidence/probe_false_success_chain.py` | the scenario of §1.3, runnable against any tree |
| `docs/integration-review/evidence/false-success-probe-main-8e490ef.json` | raw output, `main` |
| `docs/integration-review/evidence/false-success-probe-pr29-8bdff5f.json` | raw output, PR #29 head |
| `docs/integration-review/evidence/false-success-probe-851b650e-9589780.json` | raw output, `851b650e` head |
| `docs/integration-review/evidence/test-suite-counts.txt` | commands and JUnit counts for every run in §3.6 |
| `docs/integration-review/round-2.1-recheck.md` | Round 2.1 addendum: the scenario and the invariant file re-run on PR #29 `2b20fc7`, PR #30 `113b788` and `arena/37d122c8-arion` `79d2a67`; two corrections to the invariant file |
