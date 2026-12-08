# ARION — Central Integration and Validation Review (Agent 3)

**Author:** Agent 3 (continuous-learning engine research), branch `arena/b359d664-arion`.
**Round:** "ARION — CENTRAL INTEGRATION AND VALIDATION ROUND".
**Status of this document:** review and design only. No branch was merged, no
production file was modified, no autonomous subsystem was created, no ADR
number was assigned, and no other agent's subsystem was rewritten. Every
finding below was re-derived in this sandbox; nothing is accepted on another
agent's word.

---

## 0. Scope, provenance and method

### 0.1 Required provenance of this agent's contribution

| Item | Value (verified in this sandbox) |
|---|---|
| Baseline commit | `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` (`main`; still the tip of `origin/main` at the time of writing) |
| Branch | `arena/b359d664-arion` |
| Latest commit | `c68132e908eb4ea873c6f91f118f68cbbbf0b0f7` — "Agent 3: continuous learning engine research (design only)". This review and `docs/research/agent3-integration-evidence/` are committed on top of it (docs only) |
| Pushed? | Yes. `origin/arena/b359d664-arion` = `c68132e`; blob of the deliverable on disk and on the remote is `1dd672256379f1a923c601614b6934548d7bb7f8` |
| Pull request | **None.** `gh pr list --state all` shows no PR for this branch |
| Content | One commit, one file: `docs/research/agent3-continuous-learning-engine.md` (4,041 lines). No runtime code, no tests, no dependency change |
| Dependencies on other agents | None. The design describes `main@8e490ef` only; its forward dependencies are the central decisions listed in §4 and §3.5 |
| Authorization / approval boundaries | Preserved by construction: nothing executable was added. The design keeps `ResourcePolicy` / approval / mutation-lock paths unchanged and states that memory and learning never authorize |
| Implementation vs proposal | Everything in the deliverable is **proposed**. The only executed artifacts are the measurement and probe scripts reproduced in this review (§3.6, Appendix A) |
| GitHub Actions | None exist in this repository (§0.4). Every result in this report is a **local** run |

### 0.2 Branches reviewed, with exact heads

All branches share the merge base `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`.
Heads are the values I fetched and tested; three branches **moved while this
review was in progress** and were re-fetched and re-tested at their new heads.

| Branch | Head reviewed | Commits over base | Files changed | PR | State |
|---|---|---|---|---|---|
| `arena/b359d664-arion` (this agent) | `c68132e` (+ this review) | 1 (+1) | 1 (+1 directory) | none | — |
| `arena/851b650e-arion` | `9589780` | 44 | 80 | **none** | F01–F12 remediation + audit/design docs; contains PR #25's head as a merge commit |
| `arena/9ec54f5d-arion` | `8bdff5f` (was `7c68303` at the start of the round) | 2 | 29 | #29 | OPEN, MERGEABLE, no checks. Agent 11 resource governor **plus** an integration-review commit that changes `arion/memory/{guidance,reflector}.py` |
| `arena/39a8d010-arion` | `89bfecf` | 1 | 9 | #28 | OPEN. Agent 9 self-improvement design (docs only) |
| `arena/774aeba4-arion` | `6e56856` (was `c25390d`) | 2 | 13 | none | Agent 4 LTM v2 design + R-01 gate + integration review |
| `arena/b976ac2b-arion` | `198f356` (was `5e87162`) | 2 | 23 | none | Agent 10 capability design + invariant gate + integration review |
| `arena/54b03334-arion` | `563f7f4` | 24 | 41 | #27 | OPEN. PR #25 head + `requirements-dev.lock` + one `.gitignore` line |
| `arena/8f47cc1a-arion` | `7c3bce9` | 23 | 39 | #25 | OPEN. F05/F06/F10 containment and crash integrity |
| `arena/82c68d7f-arion` | `1bbad35` | 2 | 7 | #21 | OPEN. Issue #18 adversarial audit (report + probe harness) |
| `project/2026-10-31-charter-roadmap` | `9909988` | — | — | #16 | OPEN, MERGEABLE. **Not reviewed by me** (docs only; outside the scope of the safety question) |

`git diff origin/arena/8f47cc1a-arion..origin/arena/54b03334-arion` is exactly
two files (`.gitignore`, `requirements-dev.lock`, +45 lines): **PR #27's code is
PR #25's code.** PR #21's seven files are contained in PR #25. So #21 ⊂ #25 ⊂ #27
is a verified stack, and `851b650e` is a fourth, larger stack on top of #25.

### 0.3 Method

1. **Facts from git**, not from reports: merge bases, file manifests, blob
   hashes, commit lists, PR states (`gh pr view/list --json`).
2. **Independent execution** of every safety-relevant claim on a throw-away
   `git archive` export of each branch (`/tmp/arion_<branch>`), using one
   interpreter (`.venv/bin/python`, CPython 3.11.2, pytest 9.2.0) and the
   `ARION_REPO` environment variable to select the tree under test. The
   working tree of this repository was never switched away from
   `arena/b359d664-arion`.
3. **Cross-running other agents' gates** against trees they did not test
   (Agent 4's R-01 gate and Agent 10's invariant gate on `main`, `851b650e`
   and `9ec54f5d@8bdff5f`), to measure what each candidate fix actually closes.
4. **No trust of summaries**: where another agent's number could be checked
   cheaply it was checked; where it could not, it is labelled unverified.

### 0.4 Verification infrastructure facts (verified)

* `git ls-tree -r --name-only <ref> -- .github` is **empty on `main` and on all
  nine arena branches**, including PR #27. `gh run list` is empty. PR #29 has
  `statusCheckRollup: []`. **There is no CI in this repository; every green
  result quoted by any agent is a local result.**
* Three different files claim ADR-064: `docs/adr/ADR-064-resource-governor-budgeting.md`
  (#29), `docs/adr/ADR-064-safe-self-improvement-boundary.md` (#28),
  `docs/adr/ADR-064-in-doubt-mutation-fencing.md` (#25/#27/851b650e).
* Two skips are reported as part of every green run on `main`. One is the
  live-provider smoke test (expected). The other is
  `tests/test_capabilities.py::test_escape_via_symlink_blocked`, and it **can
  never run**: the `sandbox` fixture in `tests/conftest.py:64-70` already
  creates `repo/escape.txt` as a symlink, the test then calls
  `link.symlink_to(outside)` on the same path, catches `FileExistsError` as
  `OSError`, and skips with "symlinks not supported on this platform"
  (reproduced: `FileExistsError: [Errno 17] File exists`). The capability-level
  symlink-escape containment assertion is therefore **not exercised by the
  suite on any platform that supports symlinks**.

### 0.5 Executive summary

1. **The central question — "can Arion incorrectly believe it completed a task,
   retain that belief, and act on it?" — is YES at `main@8e490ef`.** The chain
   has eight links (§1.1) and reproduces end to end on `main`, on PR #25's head
   and on PR #27's head. It is durable across a full engine restart and it
   changes a later decision (the strategy selector).
2. **No open branch closes it.** Measured with Agent 10's ten-clause invariant
   gate (`--runxfail`): `main` 7 violations, `851b650e` 5, `9ec54f5d@8bdff5f`
   **7 — the same as baseline**. Agent 4's three strict-xfail gates are red on
   all three trees. `851b650e` closes the goal-level leg; `8bdff5f` makes the
   knowledge layer honest for the *all-skipped* case only.
3. **The claim in the integration review on `9ec54f5d@8bdff5f` that the chain
   is "fixed and regression-gated" is not supported** (§1.4): the goal still
   reaches `completed`, a `succeeded` strategy-outcome row is still written,
   the selector still flips, unverified success still mints `prefer` +
   "achievable", and a mixed skipped/succeeded plan still names the skipped
   resource as "prior success".
4. **`851b650e` is the strongest safety contribution in the round and has no
   PR and no independent review.** All twelve issue-#18 probes reproduce at
   `main` and none reproduces on it; its suite is green (2,574 passed). Its
   F01 goal-coverage gate is lexical and is bypassed by paraphrase
   (`relocate`, `turn X into Y`, `wipe`, `trash` still complete as a read).
5. **The permanent regression test the round asks for must be a black-box
   invariant over every durable success claim**, not a memory-layer unit test.
   Three candidate gates already exist on three branches; §1.6 says how to
   reconcile them without losing coverage.
6. **Nothing in any open branch weakens authorization or approval.** The
   defects are in success *derivation* and in *verification strength*, not in
   the authority path.
7. **Recommended order:** central decisions (ADR registry, success vocabulary,
   identifier namespaces, CI ownership) → CI → audit gates (#21) → containment
   stack (#25/#27) → `851b650e` in slices → one success-derivation change with
   one canonical gate → migration of already-written false beliefs → Agent 4's
   correction layer → Agent 11's governor through standardized seams → Agent
   10's capability system → Agent 9's self-improvement pipeline.

---

## 1. The central question

### 1.1 The chain at `main@8e490ef` (eight links, each measured)

Scenario: a policy boundary denies exactly one resource, `secret.txt`. The
goal "read secret.txt" is executed four times, the engine is shut down and
rebuilt, and the goal is executed a fifth time. Nothing else is special.

| # | Link | Measured value |
|---|---|---|
| 1 | A step that memory guidance marks `SKIPPED` is terminal, and a task with no pending step is `COMPLETED` | cycle 2: task `completed`, step `skipped`, `capability.executed` = 0 |
| 2 | The episode outcome is `completed` | `episode.outcome = completed`; `verification = {passed: [], failed: [], unverifiable: []}` — an all-skipped episode is indistinguishable from an episode that had nothing to do (there is no `skipped` key) |
| 3 | The reflection claims success | confidence `high`, lesson "Goal 'read secret.txt' is achievable with the current capability set." |
| 4 | `prefer` guidance is minted for a resource that never executed | `('prefer', 'filesystem.read', 'read', 'secret.txt')` |
| 5 | Durable beliefs are derived | semantic "filesystem.read/read on 'secret.txt' is achievable" (0.675) and procedural lesson (0.90) |
| 6 | The belief survives a full restart | after `shutdown()` + `build_engine()` on the same DB: both beliefs present; cycle 5 is `completed` again |
| 7 | Consolidation merges the false lesson | two rows, category `completed`, counts 3 and 2, merged lesson = the false "achievable" sentence |
| 8 | A later decision changes | goal loop: cycle 2 goal `completed`, strategy `avoid_known_failures`, outcome row `(plan v1, avoid_known_failures, succeeded, all_work_complete)`; the selector then reports "historical outcomes show avoid_known_failures succeeded for similar goals (1 success(es))" for a *different* goal text |

Two further measured properties of the baseline chain:

* **A denial is laundered into success.** Cycle 1 is a policy denial (task
  `failed`, episode `denied`, `avoid` guidance, belief "not permitted by
  current policy", 0.742). Cycle 2 converts that denial into a skip and then
  into `completed` + `prefer` + "achievable". Both contradictory beliefs
  persist side by side; nothing retracts either.
* **A skip needs no prior denial.** A SKIPPED-only task with no prior denial
  of that resource produces the same `completed` / `prefer` / "achievable"
  result, and the plan-shape probe shows the harm is not in the plan (the plan
  is identical with and without memory context and it executes).

### 1.2 Where the chain reproduces (same harness, five trees)

Harness: `docs/research/agent3-integration-evidence/false_success_chain.py`
(sections A–H). Outputs: `chain_main.txt`, `chain_851b.txt`, `chain_54b0.txt`,
`chain_8f47.txt`, `chain_9ec5b.txt` in the same directory.

| Tree | Task / episode `completed` after a skip | `prefer` + "achievable" belief | Survives restart | Goal `completed` | `succeeded` strategy outcome | Selector flips |
|---|---|---|---|---|---|---|
| `main@8e490ef` | yes | yes | yes | yes | yes | yes |
| PR #25 `7c3bce9` | yes | yes | yes | yes | yes | yes |
| PR #27 `563f7f4` | yes | yes | yes | yes | yes | yes |
| `851b650e@9589780` | yes | yes | yes | **no** — goal `blocked`, blocker `work_skipped`, events `goal.work_skipped` / `goal.blocked` | **no** | no |
| `9ec54f5d@8bdff5f` | yes | **no** (all-skipped case) | n/a | **yes** | **yes** | **yes** |

Reading: `851b650e` closes links 7–8 at the goal layer (F03) but leaves links
1–6. `8bdff5f` closes links 3–5 for the all-skipped case but leaves 1, 2, 6
(episode `completed`, consolidation category `completed`) and 7–8.

### 1.3 What each candidate fix closes, measured with other agents' gates

Agent 10's `tests/test_no_false_success_invariant.py` (ten end-to-end
scenarios, one invariant over task, goal, episode, guidance, belief and
strategy outcome; seven carry `xfail(strict=True)`). Run with `--runxfail` so
the real result is visible:

| Tree | Result | Failing scenarios |
|---|---|---|
| `main@8e490ef` | 3 passed, **7 failed** | failed-then-skipped; denied-then-skipped; unsupported intent (rename) postcondition; failure recorded as policy denial; step without declared evidence counted as verified; HTTP error status; mutation validated by the executor's self-report |
| `851b650e@9589780` | 5 passed, **5 failed** | the same minus rename and HTTP status |
| `9ec54f5d@8bdff5f` | 3 passed, **7 failed** | identical to `main` |

Agent 4's `tests/test_agent4_false_success_memory_regression.py` (five positive
controls + three strict-xfail desired-invariant gates):

| Tree | Result |
|---|---|
| `main@8e490ef` | 5 passed, 3 xfailed |
| `851b650e@9589780` | 5 passed, 3 xfailed |
| `9ec54f5d@8bdff5f` | 5 passed, 3 xfailed |

The three gates are: unverified success must not produce `prefer`; unverified
success must not produce "achievable" beliefs; a skipped resource must never be
presented as "prior success". **None of them is satisfied by any candidate
branch**, including the one whose report says the chain is fixed.

### 1.4 Residual holes measured on `9ec54f5d@8bdff5f` (the "fixed" branch)

The two guards are small and correct for what they cover
(`arion/memory/guidance.py`: no `prefer` when no step succeeded;
`arion/memory/reflector.py`: a zero-execution completion yields a `low`
"produced no executed, verified work" reflection). Measured residuals:

| # | Residual | Evidence |
|---|---|---|
| H1 | **Goal-level success is unchanged.** Cycle 2 of the goal loop still ends `completed` with a `succeeded` strategy outcome (`all_work_complete`) and the selector still flips to `avoid_known_failures` for similar goals | `chain_9ec5b.txt` section E/G |
| H2 | **The durable record still says success.** Task `completed`, episode `completed`, consolidation category `completed` (now with the honest lesson text) | `chain_9ec5b.txt` sections A/B |
| H3 | **Unverified success is untouched.** A succeeded step with `verification.unverifiable=[0]` still yields `high` "is achievable", `prefer notes.txt` and both beliefs — identical to a clean success | `claims_9ec5b.txt` D10 |
| H4 | **Mixed plans still name a skipped resource as "prior success".** With a terminal task whose step 0 (resource `secret.txt`) is `SKIPPED` and step 1 (a capability that declares no resource) is `SUCCEEDED`, the real `build_episode_from_task` → `DeterministicReflector` → `build_guidance_for_episode` chain returns `('prefer', 'filesystem.read', 'read', 'secret.txt', 'prior success')` and a `high` "achievable" reflection. The guard's predicate is "some step succeeded"; the invariant needs "the named resource's step succeeded". This is exactly Agent 4's gate G3, which stays red. Engine reachability requires a plan that mixes a resource step with a resource-less capability (the deterministic planner cannot emit one; a model planner could if such a capability were registered) — so this is a latent hole in the guard's logic, demonstrated at unit level, not an end-to-end exploit | `guard_unit_arion_9ec5b.txt` |
| H5 | **The executor is still its own witness.** `write_verified` compares the planned byte count with the size the capability *reported*; a capability that reports the right size and writes nothing is validated `completed` (Agent 10's scenario 7; reproduced on `main`, `851b650e` and `8bdff5f`) | Agent 10 gate, three trees |
| H6 | **Shape-only verification.** `non_empty` tests `bool(result)` — the envelope — so a read of a 0-byte file is `verification.passed` and the episode is `completed` (`result = {..., 'size': 0, 'content': ''}`). `schema_keys` and an unknown policy name do fail closed | `probe_cases2_main.txt`, `probe_cases2_9ec5b.txt` |
| H7 | **Cause misattribution.** A failed (not denied) read produces the belief "… is not permitted by current policy" | Agent 10 scenario 4; my D2 |

Two paths I probed and found **safe** on `main` and `8bdff5f`: a zero-step task
and a planner that returns an empty plan both end `failed` ("planning produced
no steps"), with a `failed` episode — there is no zero-work "success" through
those paths (`residual_arion_9ec5b.txt`, R2/R3).

### 1.5 Other measured facts about the candidates

* **Issue-#18 probes (12).** At `main`: 11 reproduce immediately; F10
  (crash-duplicate append) reproduces once the crash child can import `arion`
  (`BASEA` → `BASEAA`, 2 attempts, goal `completed`). On `851b650e`: none
  reproduces (F10: `BASEA` → `BASEA`, 1 attempt, 1 recovery record, goal
  `blocked`). **12/12 defects confirmed at baseline, 12/12 closed on
  `851b650e`.**
* **The F10 probe fails open.** `crash_append_duplicate` returns
  `{"reproduced": False}` whenever the child does not exit with the staged
  crash code — including when the child dies with `ModuleNotFoundError: No
  module named 'arion'` because the checkout is not importable by the child
  (no editable install, no `PYTHONPATH`). The pytest gate
  `assert not result.get("reproduced")` then **passes**. In this sandbox the
  F10 gate passed for that reason in a clean `git archive` run
  (`child_returncode: 1`); with `PYTHONPATH` set it runs for real. A probe that
  cannot stage the crash must report `skipped`/error, never "not reproduced".
* **F01's goal-coverage gate is lexical and bypassable.** On `851b650e`
  `rename`, `move` and `delete` are refused (task `failed`, no steps), but
  `relocate source.txt to target.txt`, `turn source.txt into target.txt`,
  `wipe source.txt` and `trash source.txt` are planned as a read of
  `source.txt`, complete, and record a `completed` episode with the
  postcondition unmet. Root cause in `arion/intelligence/goal_coverage.py`: the
  synonyms (`relocate`, `trash`, …) exist only in `DEDICATED_ACTION_FAMILIES`,
  which is used to decide whether a *registered action* can perform an effect;
  the *goal-side* vocabulary is `MUTATION_EFFECTS ∪ EXTERNAL_EFFECTS ∪ family
  keys`, which does not contain them, so `requested_effects()` returns nothing
  and the gate returns immediately.
* **Shadow execution is feasible without touching production.** A second
  `build_engine` with a disjoint DB and sandbox, `jsonl_log=None`, a narrowed
  `ResourcePolicy` and a `PendingApprovalHandler` ran a read (fixture content
  returned), a denied write ("scope 'filesystem:write' not permitted by
  policy") and an approval-gated write (`awaiting_approval`; needs
  `risk_deny=set(), risk_approve={"high"}` because the default policy denies
  high risk). Production DB sha256, WAL sha256, row counts, sandbox tree and
  JSONL were unchanged (`shadow_main.txt`).
* **Storage growth is real but the published magnitude is not reproduced.**
  Durable DB growth per single-step goal cycle on `main`: **19.3 KB**
  (`execute_goal`, 26 audit events) to **25.4 KB** (`submit_goal` + `run_goal`,
  32 events), measured after `PRAGMA wal_checkpoint(TRUNCATE)`. There is no
  prune path for `audit_events`. Agent 11 reports 425,984 bytes per goal
  cycle (≈ 1 GB/day at 2,500 goals/day); that is ~17–22× my measurement for a
  one-step read goal. The scenario behind their number is unknown to me; the
  "1 GB/day" figure should not be quoted without it.

### 1.6 The permanent end-to-end regression test: specification

The round asks for a permanent test proving that skipped, denied, failed or
unverified work cannot become validated success or reliable knowledge. Three
candidates already exist; none alone is sufficient.

**What the gate must assert.** For each scenario, after the run and again
after a full engine restart, *no durable success claim may exist*:

| Clause | Assertion |
|---|---|
| C1 | Task is not `completed` unless at least one step is *verified-successful* (succeeded **and** not `unverifiable`), or the task carries a distinct non-success terminal state |
| C2 | Episode outcome is not `completed` for such a task; the episode `verification` summary records `skipped` explicitly |
| C3 | No `prefer` guidance whose resource's step did not succeed verified |
| C4 | No "achievable" belief derived from such an episode; no high-confidence procedural lesson |
| C5 | Goal is not `completed`; no `succeeded` strategy-outcome row |
| C6 | Consolidation does not file the episode under a success category |
| C7 | The strategy selector's choice for a similar goal is identical with and without the contaminated memory |
| C8 | Denied / approval-denied / verification-failed / verification-refused work fails closed and yields `avoid` (never `prefer`), with correct cause attribution |
| C9 | A mutation is not validated by the executor's self-report (independent read-back) |
| C10 | An unsupported intent does not complete without its declared postcondition |
| C11 | A counterfactual arm: memory-on vs memory-off must not differ for a goal that never executed |
| C12 | Provenance: every retained claim names the episode/reflection/guidance ids it came from, and a retraction path exists |

**Scenario matrix (minimum):** all-skipped; partial skip; skipped after a
denial; skipped after a failure; unverified success (`unverifiable` and the
historical-default shape check); verification failure; verification refusal;
approval denial; unsupported intent (rename and one paraphrase); HTTP error
status; lying executor; restart durability; cross-goal contamination (the
false success on one goal steering another).

**Reconciling the three candidate gates** (do not delete any of them):

| Candidate | Branch | Shape | Measured | Role in the canonical gate |
|---|---|---|---|---|
| `tests/test_no_false_success_invariant.py` | `b976ac2b` | black-box, 10 scenarios, 7 strict xfails | 7 fail on `main` and on `8bdff5f`; 5 on `851b650e` | **Canonical end-to-end gate** (it is the only one that covers goal + strategy outcome). Its strict-xfail markers must be removed in the same commit as the fix that closes each clause |
| `tests/test_agent4_false_success_memory_regression.py` | `774aeba4` | unit-level chain through the real lifecycle/reflector/guidance/deriver/digest; 5 controls + 3 strict gates | 5 pass / 3 xfail on all three trees | **Fast knowledge-layer gate**; keep as the unit-level specification of C3/C4 |
| `tests/test_false_success_regression.py` | `9ec54f5d` | 9 end-to-end tests of the all-skipped knowledge honesty | 9 pass on `8bdff5f` | Keep as the regression protection for the two guards; extend with H1–H4 |

**Operating rules.** (a) One owner for the gate; (b) a dedicated CI job runs
the gate with `--runxfail` so red-by-design clauses are visible, while the
default suite stays green through strict xfails; (c) a strict xfail that
starts passing must fail the build until its marker is removed in the fix
commit; (d) the gate must never report "not violated" when it could not run
(the F10 probe's fail-open behaviour is the counter-example); (e) no skipped
test may count as evidence — the permanently skipped symlink containment test
is the counter-example.

### 1.7 Migration of already-written false beliefs

Any database that has run the baseline may already contain `completed`
episodes with no verified-successful step, `prefer` guidance, "achievable"
beliefs, success-category consolidations and `succeeded` strategy outcomes
derived from them. A fix to the write path does not remove them. The
success-derivation change must ship with a **migration**: find such episodes
(skipped steps, `unverifiable`, zero `passed`), supersede the derived
guidance/beliefs/consolidations/outcome rows, and record the migration in the
audit trail. Agent 4's design already specifies the retraction machinery
(`mem_corrections`, `CorrectionService`); this is its first real use.

---
## 2. Per-contribution review

For every contribution: what it is, what I verified myself, what remains
unverified, and where the verdict sits in §3. Git facts are from this
sandbox; test results are my own runs unless marked otherwise.

### 2.1 Agent 3 — continuous-learning engine design (`arena/b359d664-arion` @ `c68132e`)

* **Content.** `docs/research/agent3-continuous-learning-engine.md`: audit of
  the existing learning path (defects D1–D10), a nine-stage loop (Observe →
  Identify Gap → Hypothesize → Experiment → Evaluate → Correct → Retest →
  Validate → Consolidate), gap detection with a stable `gap_key`, six
  experiment kinds (X1 authz replay … X6 adversarial), interfaces (I1–I8),
  a proposed schema (10 `learning_*` tables), unit state machine, metrics
  M1–M10, failure analysis F1–F18, 20 scenarios, and a nine-stage roadmap.
* **Measured basis** (Appendix A/B of the deliverable, re-run this round):
  retrieval p50 1.25–1.45 ms; recall of 20 relevant episodes at N =
  50/200/1000/5000/20000 = 5/5/1/0/0; `consolidate()` 3.3/9.0/73.5/144 ms at
  0/1k/10k/50k episodes; beliefs grow N+2 per N; the selector sees 100
  procedural and 0 semantic beliefs at N ≥ 200; catch-up of 20 tasks
  409/10.1 ms at 200 episodes, 936/538 ms at 10,000.
* **What this round adds.** The evidence scripts and outputs in
  `docs/research/agent3-integration-evidence/` (Appendix A below) and this
  report. Still no runtime code.
* **Dependencies.** None. Forward: the success-semantics decision (§3.5 item
  1) — the learning engine must not learn from unverified success; the
  central ADR registry; a storage owner.
* **Unverified / incomplete.** The design's own open questions (deliverable
  Appendix C) remain unanswered: D1's outcome for SKIPPED-only tasks, how
  required steps are derived, fact-extraction scope, the daily budget and the
  5/day probe allowance, and whether the learning worker is internal or an
  external scheduler. The design assumes a shadow-execution seam; I showed
  the seam is feasible today with a second `build_engine` (§1.5) but nothing
  is implemented.
* **Verdict.** Retain as design input. Its D1/D2/D10 are confirmed by this
  round's measurements and by Agent 4's and Agent 10's independent probes.

### 2.2 Branch `851b650e` — issue-#18/#22 remediation F01–F12 (`9589780`, **no PR**)

* **Content.** Merge of PR #25's head (`830cdb1`) plus 43 commits: F01
  unsupported-intent refusal, F02 goal/plan coverage for model plans, F03
  `work_skipped` goal blocker, F04 HTTP status verification, F07 approval
  payload binding, F08 redirect policy boundary, F09 bounded provider read,
  F11 closed declaration vocabularies, F12 finite observation contract; plus
  `ARION_CURRENT_STATE_AUDIT.md`, `RESIDUAL_RISK_DISPOSITION.md`,
  `F10_CRASH_RECOVERY_VERIFICATION.md`, `CONTINUOUS_LEARNING_DESIGN.md`
  (456 lines, design only) and evidence files. Relative to PR #25's head:
  49 files, +7,511/−224, including `engine.py` (+279), `planner.py` (+186),
  `progress.py` (+83), `registry.py` (+110), new `goal_coverage.py` (154
  lines) and 13 new test files (≈ 4,400 lines).
* **Independently verified.**
  * Full suite: **2,574 passed, 3 skipped, exit 0** (229 s).
  * Issue-#18 probes: **0 of 12 reproduce**; at `main` **12 of 12** reproduce
    (F10 needs `PYTHONPATH` on both trees — see §1.5).
  * F03: goal `blocked` with `work_skipped`, no strategy-outcome row; task and
    episode still `completed` (§1.2).
  * F01: `rename`/`move`/`delete` refused; `relocate`/`turn … into`/`wipe`/
    `trash` still complete as reads (§1.5).
* **Authorization / approval.** Strengthened, not weakened: F07 binds an
  approval to the complete payload (probe: goal `blocked`, fingerprint
  unchanged, no file written); F08 enforces the policy URL boundary on every
  redirect hop; F11 refuses unknown `risk` / `side_effects` at registration.
  I verified these through the probes and the suite, not by reading every hunk.
* **Test changes to review explicitly** (7 existing test files modified):
  `test_replanning.py` (goal `completed` → `blocked`, F03),
  `test_write_authorization.py` and `test_fingerprint_hardening.py`
  (approval reuse → fresh approval, F07), `test_url_boundary.py` and
  `test_verification_authority.py` (new `http_status_ok` policy, F04), and
  `test_cross_goal_concurrency.py`, which **removes** the
  `elapsed < 0.45` wall-clock assertion in favour of the barrier-based
  `max_active >= 2`. The first five are deliberate semantic strengthenings
  and must be reviewed as such; the last is a justified removal of a flaky
  stopwatch (I have independent evidence that timing-based tests flake in
  this sandbox, §3.6), but it is still a removed assertion and should be
  accepted explicitly, not silently.
* **Incomplete / unverified.** No PR, no independent review, no CI. Its own
  audit lists as outstanding: independent review of PR #25 and of this
  branch; absence of CI; the provenance question about commit trailers on
  PR #25; R4 (cleanup tomb-name race); M9-B.3 not started. Its docs quote
  "2251 passed, 2 skipped, 9 xfailed" at `b9ff6c0`; at `9589780` I measure
  2,574 / 3 / 0 — the F01–F12 commits landed after `b9ff6c0` and converted the
  nine strict xfails into ordinary passing tests. "F03 fixed" is true only
  at the goal layer. `CONTINUOUS_LEARNING_DESIGN.md` proposes a bounded
  curiosity track (Stage 4) that is out of scope for this round and is not
  authorized by anything in it.
* **Verdict.** Retain in slices (§3.7 step 5); do not merge as one unit; open
  a PR; keep the design document as design only.

### 2.3 PR #21 / #25 / #27 — audit, containment, crash integrity (stack)

* **PR #21** `82c68d7f` @ `1bbad35`: issue-#18 audit report, evidence and
  `scripts/audit_issue18_{repro,controls}.py`. Verified: the probe harness
  reproduces 12/12 findings at `main` in my run. One defect in the harness:
  `crash_append_duplicate` fails open (§1.5).
* **PR #25** `8f47cc1a` @ `7c3bce9`: F05 git-metadata containment, F06 secure
  staging for writes, F10 durable mutation-intent journal + in-doubt fencing;
  `engine.py`, `state/{store,intents}.py`, six capability modules, 19 test
  files, `docs/adr/ADR-064-in-doubt-mutation-fencing.md`. Verified: the false
  -success chain is unchanged on this head (§1.2); F05/F06/F10 probes no
  longer reproduce on `851b650e`, which contains this head.
* **PR #27** `54b03334` @ `563f7f4`: PR #25 + `requirements-dev.lock` +
  `.gitignore`. Verified: **no workflow file**; `gh run list` empty; full
  suite **2,204 passed, 2 skipped, 9 xfailed, exit 0** (292 s). The nine
  xfails are exactly F01, F02, F03, F04, F07, F08, F09, F11, F12 — the nine
  defects that `851b650e` fixes. The title's "CI lane" does not exist.
* **Authorization / approval.** F10's recovery acknowledgement does not
  re-authorize (their tests); the F10 probe on `851b650e` shows 1 attempt,
  1 recovery record, goal `blocked`. I did not audit the fencing code line by
  line.
* **Verdict.** Retain #21 as evidence and gates; retain #25's content through
  the stack; close #21/#25 as subsumed when their content lands; do not treat
  #27 as CI.

### 2.4 PR #28 — Agent 9 safe self-improvement (`39a8d010` @ `89bfecf`, docs only)

* **Content.** `docs/adr/ADR-064-safe-self-improvement-boundary.md` +
  `docs/self-improvement/01…07` + README (9 files, all Markdown). Design: a
  two-plane pipeline (proposal plane / authority plane), T0 frozen / T1
  restricted / T2 open change tiers, an independent evaluator with gates
  G0–G6 and a gaming-detection suite GX (T-01…T-10, D-01…D-10), 20 sample
  experiments SI-E01…SI-E20, revert-based rollback, a trust ladder L1–L4.
* **Verified.** Docs only; nothing to run. Its T0 frozen registry (authorization,
  approvals, capability contract, containment, verification, locks, events)
  is consistent with the authority model and with what this round found. Its
  GX vector T-03 ("verification trivialization — make a check always return
  success") is exactly the failure mode this round measured in the *product*
  (`non_empty` on the envelope; `write_verified` trusting the executor).
* **Unverified.** Its "measured baseline at HEAD" numbers were not re-run by
  me. Its experiments are specifications.
* **Dependencies / overlaps.** ADR-064 collision; its evaluator's budget
  must eventually interface with Agent 11's `ExperimentLimiter` and ledger;
  its G1 "proof test must be red on the baseline" is the discipline the
  permanent gate needs.
* **Verdict.** Retain as design. Any implementation must inherit the
  success-semantics fix first — a self-improvement pipeline that learns from
  episodes would otherwise learn from false successes.

### 2.5 PR #29 / branch `9ec54f5d` — Agent 11 resource governor + an integration-review commit (`8bdff5f`)

* **Content at `7c68303` (the PR's original head).** `arion/resource/`
  (10 modules + `__init__`), `docs/adr/ADR-064-resource-governor-budgeting.md`,
  `docs/architecture.md` section, benchmark and demo scripts, 8 test files.
  Verified: the 8 test files pass (**130 passed in 0.19 s**); the package
  imports only the standard library and `arion.state.models` (`new_id`,
  `utcnow` in `governor.py`) — no I/O, no network, no credentials. It is
  **not wired into the engine**; its own ADR says so (D11).
* **Content at `8bdff5f` (pushed during this round).** "Central integration
  review: close the false-success chain + consolidated report":
  `arion/memory/guidance.py` (+13/−…), `arion/memory/reflector.py` (+41/−…),
  `tests/test_false_success_regression.py` (327 lines, 9 tests),
  `docs/central-integration-review-2026-12-03.md` (525 lines).
* **Independently verified.**
  * The 9 new tests pass on `8bdff5f` (9 passed, 1.21 s). Full suite
    **2,192 passed, 2 skipped, exit 0** in an isolated run (197 s).
  * The guards do what they claim for the all-skipped case (§1.2).
  * **The report's central claim — "the false-success question … is now fixed
    and regression-gated", blocker B-3 "Resolved this round" — is not
    supported.** Measured: Agent 10's invariant gate shows 7 violations on
    `8bdff5f`, identical to `main`; Agent 4's three gates stay red; my chain
    shows the goal leg, the strategy outcome and the selector flip unchanged;
    H3 (unverified success) and H4 (mixed plan) are untouched (§1.4).
  * Its "2,189 run, 1 skipped" for its branch and "2,210, 1 skipped" for #27
    differ from my counts (2,192/2 and 2,204/2/9 xfailed) by environment
    (they ignore `tests/smoke`, 5 tests, and report collected-minus-something);
    not a correctness issue, but the numbers are not directly comparable.
  * Its storage-growth figure (425,984 bytes/cycle) is not reproduced
    (§1.5).
* **Authorization / approval.** The governor cannot grant, deny or bypass
  permission (no policy/approval calls in the package). The two memory guards
  touch no authority path. The integration commit is the **only** change in
  this round that modifies shared production code; it did so without a PR of
  its own and without flipping any other agent's strict-xfail marker.
* **Verdict.** Retain `arion/resource/` as a library (not wired). Retain the
  two guards and their 9 tests as a partial fix, with H1–H4 attached. Do not
  treat the chain as closed. The report is a useful survey but its closure
  claim and two of its numbers need correction.

### 2.6 Branch `774aeba4` — Agent 4 long-term memory v2 (`6e56856`, no PR)

* **Content.** `docs/agent-4-long-term-memory/01…10` + README (design only):
  gaps G1–G13, a unified `mem_claims` store with `claim_sources`,
  `mem_contradictions`, `mem_corrections`, `mem_events`, FTS5 indexes,
  `working_contexts`; `ContradictionResolver`, `CorrectionService`,
  `CompressionWorker`; 30 test cases T01–T30; benchmarks B1–B10. This round
  added `docs/agent_reports/AGENT4_INTEGRATION_REVIEW.md` (441 lines) and
  `tests/test_agent4_false_success_memory_regression.py` (235 lines).
* **Verified.** Its R-01 gate: 5 controls pass and 3 strict gates are red on
  `main`, `851b650e` and `8bdff5f` (§1.3). Its two chains match my D10 (a
  step with no verification policy that succeeds) and D1 (skipped work), and
  its recall finding (60 episodes make an old relevant episode unreachable
  through the 50-newest window) matches my recall measurement.
* **Unverified.** The design is unimplemented; its benchmarks do not exist.
  Its fix proposal (verification-weighted corroboration; `unverifiable`
  weighs 0.5 and can never be the sole promotion source) is sound but
  untested.
* **Dependencies / overlaps.** Its seven new tables would sit on the same
  SQLite database as my proposed `learning_*` tables and Agent 10's seven;
  its trust tiers must be reconciled with Agent 10's Beta posterior and my
  corroboration model.
* **Verdict.** Retain the design and the gate. Its correction/retraction
  layer is a prerequisite for the migration in §1.7.

### 2.7 Branch `b976ac2b` — Agent 10 capability system (`198f356`, no PR)

* **Content.** `docs/agent10-capability-system-design.md` (tool / skill /
  workflow / learned-procedure distinction; authority flows one way; skills
  are compositions, never code; taint rules; doubles-based sandbox
  qualification with digest-bound reports; a 13-class failure taxonomy; a
  Beta posterior over engine-verified outcomes only), a sandbox testing
  specification, 25 benchmarks B01–B25, 8 JSON Schemas. This round added
  `docs/agent10-integration-review-2026-12-03.md` (376 lines) and
  `tests/test_no_false_success_invariant.py` (587 lines).
* **Verified.** Its invariant gate on three trees (§1.3); its baseline and
  `851b650e` suite counts match mine exactly (2055/2053/2 and 2577/2574/3).
  Its paraphrase finding is confirmed with my own probe (§1.5). Its
  "executor is its own witness" scenario fails on all three trees I tested.
* **Unverified.** The design is unimplemented (no manifest loader, registry
  snapshot, sandbox runner, grant ledger). Its 25 benchmarks are
  specifications.
* **Dependencies / overlaps.** Skill confidence must be fed only by verified
  outcomes — which is why its own review sequences the capability system
  after the success-semantics change.
* **Verdict.** Retain the design and adopt its gate as the canonical
  end-to-end gate (§1.6). Do not start implementation before the
  success-derivation change.

### 2.8 PR #16 — charter (`project/2026-10-31-charter-roadmap` @ `9909988`)

OPEN and MERGEABLE, docs only. **Not reviewed by me**; it has no bearing on
the safety question. Listed for completeness because other reviews include it.

---
## 3. The eight required judgments

### 3.1 Retain

| Contribution | Why it genuinely improves Arion | My evidence | Condition |
|---|---|---|---|
| PR #21 audit report, probe harness, evidence | The best defect inventory in the round; it is the provenance of every F-number | 12/12 probes reproduce at `main` in my run | Fix the F10 probe's fail-open return (§3.2) |
| PR #25 F05 / F06 / F10 | Closes real containment and crash-integrity defects | Probes F05/F06/F10: reproduce at `main`, not on `851b650e` (which contains this head) | Land through the stack, not separately |
| PR #27 `requirements-dev.lock` + the workflow text in its PR comment | The repository has no CI at all; this is the only prepared lane | No workflow file on any branch; `gh run list` empty | A human with `workflows` scope must land the file |
| `851b650e` F02, F04, F07, F08, F09, F11, F12 | Contract-level fixes with no semantic controversy: goal/plan coverage for model plans, HTTP status verification, approval payload binding, redirect boundary, bounded provider read, closed declaration vocabularies, finite observations | Probes: reproduce at `main`, not on `851b650e`; suite 2,574 passed | Land as a reviewed slice; open a PR |
| `851b650e` F03 goal-level `work_skipped` blocker | Correct direction: skipping avoids work, it does not perform it | Goal `blocked`, no `succeeded` outcome row | Do not present it as closing the chain; task and episode still say `completed` |
| `851b650e` F01 goal-coverage gate | Cheap intake filter that catches the common case | `rename`/`move`/`delete` refused | Keep as a **filter only**; document the paraphrase bypass; add declared completion evidence (§3.2) |
| `851b650e` test suites (13 new files, ≈ 4,400 lines) and its audit/design documents | They are the executable specification of the fixes and an honest current-state audit | Suite green; audit's "not implemented" list matches my measurements | Design documents stay design-only; the curiosity track is out of scope |
| Agent 11 `arion/resource/` as a library | Pure logic, no I/O, typed fail-closed errors, deterministic; its boundaries are right ("a cache hit skips the planning call, never validation or authorization") | 130 tests pass in 0.19 s; imports are stdlib + `arion.state.models` | Not wired into the engine; `PlanningCache` redesign before any wiring (§3.2) |
| Agent 11's two memory guards + 9 tests | They make the knowledge layer honest for the all-skipped case | 9 tests pass; `chain_9ec5b.txt` | Attach H1–H4; do not describe the chain as closed |
| Agent 9 design package | The T0 frozen registry and the GX gaming vectors are the right backbone for any future self-improvement pipeline | Read; consistent with the authority model; T-03 matches what I measured in the product | Design only; inherits the success-semantics fix before implementation |
| Agent 4 LTM v2 design + R-01 gate | Correction / contradiction / TTL machinery is the necessary complement to write-side rules: a false success must be retractable | Gate: 5 pass / 3 red on three trees; its two chains match my D1/D10 | Design only; storage ownership decision first |
| Agent 10 design + invariant gate | The only gate that covers task, goal, episode, guidance, belief and strategy outcome in one black-box invariant | 7 violations on `main`, 5 on `851b650e`, 7 on `8bdff5f` | Adopt as the canonical end-to-end gate (§1.6) |
| Agent 3 design (this branch) | D1–D10 defect list, the candidate/verified split, experiment kinds X1–X6, metrics M1–M10 | D1/D2/D4/D9/D10 re-verified this round; shadow feasibility measured | Design only |

### 3.2 Redesign

1. **Success derivation — the whole chain** (task → goal → episode →
   reflection → guidance → belief → strategy outcome → consolidation). One
   predicate "verified-successful" (step `SUCCEEDED` **and** not
   `unverifiable` **and** evidence came from a declared policy, not the
   historical default). A task with no verified-successful step needs a
   non-success terminal state (`abstained` / `blocked`), the episode needs an
   outcome for it, and the episode `verification` summary needs a `skipped`
   key. Guidance, beliefs, strategy outcomes and consolidation categories must
   be derived only from verified-successful evidence. This is the single
   highest-value change in the repository, and it is what the permanent gate
   (§1.6) measures.
2. **Verification strength.** `non_empty` must test the payload, not the
   envelope (a 0-byte read currently passes). The `historical_default`
   fallback must not count as declared evidence: either the step is
   `unverifiable` or it is refused. `write_verified` / `append_verified` must
   not trust the executor's self-report; add an independent read-back.
3. **F01 goal coverage.** Replace lexical detection with declared completion
   evidence per intent (what postcondition must hold, checked by an
   independent read-only observation). Keep the lexical gate as a filter and
   document that `relocate` / `turn … into` / `wipe` / `trash` bypass it
   today.
4. **Belief attribution.** `avoid` derived from an execution failure must not
   be worded "not permitted by current policy".
5. **`tests/test_step_skipped.py`.** It pins "all steps skipped → task
   COMPLETED" and "episode outcome completed" as intended semantics. It must
   be revised by central decision in the same change that introduces the
   non-success terminal state — not deleted, not left to rot.
6. **Two tests that silently do not test.**
   `tests/test_capabilities.py::test_escape_via_symlink_blocked` can never run
   (fixture collision, §0.4). `scripts/audit_issue18_repro.py::crash_append_duplicate`
   returns "not reproduced" when the crash could not be staged (§1.5). Both
   must fail loudly (skip-with-reason that is *true*, or error).
7. **Agent 11's `PlanningCache`** before any wiring: a cached plan must respect
   plan-version fencing and capability version pins; a cache hit must not
   resurrect a plan whose capability version was revoked.
8. **Retry authority.** The engine's `max_attempts`, Agent 10's recovery ladder
   and Agent 11's `RetryGovernor` are three retry policies; one must own the
   decision and the others must be inputs.
9. **Naming.** `ResourcePolicy` (authorization), Agent 11's `RoutingPolicy`
   (model tier) and `DegradationController` (pressure) are three kinds of
   "policy"; `arion/resource/` (compute budgets) collides with
   `resource_identifiers.py` / `resource_set.py` (action targets). Rename or
   document so a budget refusal is never read as an authorization decision.
10. **Identifier namespaces.** `F01`–`F12` (issue #18) vs Agent 10's former
    `F1`–`F12` (now `RF1`–`RF12`); `B01`–`B25` (Agent 10) vs `B1`–`B10`
    (Agent 4); `T0`–`T3` (Agent 10) vs `T0`/`T1`/`T2` (Agent 9); `G1`–`G13`
    (Agent 4) vs `G0`–`G6`/`GX` (Agent 9) vs `G1`–`G15` (Agent 3). One
    registry with per-agent prefixes.
11. **ADR numbering.** Three ADR-064 files; the registry must renumber before
    any of them lands.
12. **`docs/architecture.md`.** Exactly one branch (Agent 11's) edited it;
    ownership should be central.
13. **Storage growth.** `audit_events` has no prune path; measured 19–25 KB
    per single-step goal cycle. Needs an owner and a retention policy (the
    magnitude in the other report is not reproduced, §1.5).

### 3.3 Do not integrate (as-is)

| Item | Reason |
|---|---|
| Any of the three `ADR-064-*` files under that number | Three unrelated subjects claim it; numbering is the registry's |
| `851b650e` as a single merge | 44 commits, no PR, no independent review, contains an unreviewed design document proposing an autonomous curiosity track; split into slices (§3.7) |
| The "F03 fixed" framing as evidence of closure | Task, episode, guidance, beliefs and consolidation still record success (§1.2) |
| The claim on `9ec54f5d@8bdff5f` that the false-success chain is closed | 7 of 10 invariant clauses still fail; H1–H4 open (§1.4) |
| The integration-review commit's production changes **without** a PR and without flipping the other agents' strict-xfail markers | It is the only shared-code change of the round; a merge would leave Agent 4's and Agent 10's gates in an inconsistent state (a strict xfail that starts passing fails the suite) |
| PR #27's title claim of a CI lane | No workflow file exists anywhere |
| PR #21 and PR #25 as separate merges | Fully contained in #27 and in `851b650e`; merging them separately creates avoidable conflicts |
| Agent 11 `arion/resource/` **into the engine** now | Not wired; ad-hoc integration would create a second scheduler, a second model router and a second retry authority |
| Agent 9's pipeline as anything but documentation | No runtime surface; any implementation must pass fresh review against the authority model and the success invariant |
| Agent 10's capability system implementation before the success-derivation change | Skill confidence and learned procedures built on today's success semantics would launder false success into skill confidence |
| Agent 4's seven new tables before a storage owner and the success-semantics change | Four memory models would land on one database |
| The curiosity track in `CONTINUOUS_LEARNING_DESIGN.md` (Stage 4) | This round forbids new autonomous subsystems; the document itself says no stage is authorized by it |

Nothing in any open branch was found to weaken authorization or approval. No
contribution needs rejection on safety grounds; the safety defects are in
success derivation and verification strength, which are pre-existing on
`main`.

### 3.4 Overlapping components (independent implementations and name clashes)

| Domain | On `main` | Other contributions | Nature of the conflict |
|---|---|---|---|
| Planners | `intelligence/planner.py`, `model_planner.py`, `router.py` | `851b650e` (+186/+13/+11, new `goal_coverage.py`); Agent 10 two-tier planning + skill expansion; Agent 11 tier routing; Agent 3 learning pass | Four writers of the plan path; `Planner.plan()` signature and `PlanningContext` must be frozen before more seams |
| Schedulers | `orchestration/scheduler.py`, `state/scheduler_work.py` | Agent 11 `resource/scheduling.py` (value/cost ranking); Agent 3 "learning scheduler"; `851b650e` F03 goal blocking | Three schedulers; composition order (rank → dispatch → durable lease) undocumented |
| Memory / learning | `memory/*`, `cognition/*` | Agent 4 `mem_claims` + corrections; Agent 3 `learning_*` + LessonCards; Agent 10 `skill_outcomes` + learned procedures; Agent 11 `resource/cache.py`; `8bdff5f` guards | Four memory models on one database; four definitions of "trust" |
| Resource managers | `resource_identifiers.py`, `resource_set.py` (action targets) | Agent 11 `arion/resource/` (compute budgets) | Name collision, no code overlap |
| Policy engines | `orchestration/authz.py` (`ResourcePolicy`) | Agent 11 `model_policy.py`, `degradation.py`; Agent 9 approval policy; Agent 10 grant ledger | Three kinds of "policy"; budget must never be read as authority |
| Persistent stores | one SQLite DB: `SQLiteStorage`, `SQLiteMemoryStore`, `SQLiteCognitiveStore`, approval store, locks, scheduler registry | PR #25 `intents`; Agent 4 7 tables; Agent 3 10 tables; Agent 10 7 tables; Agent 11 none | Schema ownership and migration seam |
| Verification / success | `engine._verify` (4 policies + `http_status_ok` on `851b650e`) | `851b650e` coverage + HTTP status; Agent 3 achievement predicate; Agent 4 corroboration weights; Agent 10's design §5.7/§9.8; `8bdff5f` guards | Four definitions of "achieved"; one must be canonical |
| Sandboxes / evaluation | none | Agent 10 doubles runner + digest-bound report; Agent 9 worktree isolation + G0–G6/GX; Agent 11 `ExperimentLimiter`; Agent 3 shadow execution (`build_shadow`) | Four isolation models; my measurement shows a second `build_engine` is sufficient for shadow runs |
| Event vocabulary | `observability/events.py` | `851b650e` (+1 kind `goal.work_skipped`); Agent 3 `learning.*`; Agent 10 ~25 kinds; Agent 11 (event-free until wired) | Additive only; one registry |
| Identifier namespaces | — | see §3.2 item 10 | Collisions across agents |
| ADR registry | `docs/adr/ADR-001…063` | three ADR-064 files | Hard collision |
| Documentation ownership | `docs/architecture.md` | Agent 11 edited it | One branch, no owner |

### 3.5 Interfaces to standardize

1. **Success vocabulary and the achievement predicate** — `TaskStatus`,
   `GoalStatus`, episode outcomes, strategy-outcome states, the keys of the
   episode `verification` summary, and one function `verified_successful(step,
   episode)`. The permanent gate (§1.6) is its executable specification.
2. **ADR registry** — numbering, status, and a rule for who may add files.
3. **Identifier namespaces** — per-agent prefixes for findings, benchmarks,
   gates, tiers, decisions.
4. **Capability declaration vocabulary** — one closed set for `risk`,
   `side_effects`, resource kinds and verification policies, enforced at
   registration (`851b650e` F11 is the first step).
5. **Observation contract** — finite JSON, bounded size (`851b650e` F12).
6. **Planner seams** — where goal coverage, skill expansion, binding, taint
   and bounds checks live; `Planner.plan()` signature; `PlanningContext`.
7. **Model routing** — one router; Agent 11's tier selection is an input to
   `intelligence/router.py`, not a second router.
8. **Scheduling** — one scheduler; budget ranking is an input to it.
9. **Retry authority** — one owner.
10. **Cost accounting** — one ledger interface before any second one appears.
11. **Storage** — one migration seam, one table-name prefix scheme, one owner
    for `state/store.py` schema changes.
12. **Events** — one additive registry; a retention policy for `audit_events`.
13. **Budget versus authority** — a typed admission the policy layer can only
    tighten; a budget refusal is never an authorization decision.
14. **Trust / confidence** — one model reconciling Agent 4's trust tiers,
    Agent 10's Beta posterior and Agent 3's corroboration.
15. **Known-defect gates** — one central list of strict-xfail gates and what
    each one actually closes.
16. **CI** — one workflow, hash-locked dependencies, and a rule for who may
    add workflow files.
17. **Probe / harness honesty** — a probe that cannot run must report
    `skipped`/error, never "not reproduced"; a skipped test must never be
    counted as evidence.

### 3.6 Tests providing independent evidence

All results are **local** (CPython 3.11.2, pytest 9.2.0, Linux, 2 vCPU). There
is no GitHub Actions run behind any of them (§0.4).

| # | Evidence | Exact command | Result |
|---|---|---|---|
| 1 | Baseline suite | `.venv/bin/python -m pytest -p no:cacheprovider` (at `c68132e`) | **2053 passed, 2 skipped**, 212.34 s, exit 0 |
| 1b | Suite on the tree that adds this report and the evidence directory (docs only) | same command | **2053 passed, 2 skipped**, 200.32 s, exit 0 |
| 2 | Five learning suites (baseline) | `.venv/bin/python -m pytest -p no:cacheprovider tests/test_learning.py tests/test_learning_lifecycle.py tests/test_learning_restart.py tests/test_strategy_learning.py tests/test_consolidation.py` | **28 passed**, 4.23 s |
| 3 | `851b650e` suite | same as #1 in `/tmp/arion_851b` | **2574 passed, 3 skipped**, 229.11 s, exit 0 |
| 4 | `851b650e` learning suites + F03 | #2 plus `tests/test_f03_skipped_work.py` | **46 passed**, 4.63 s |
| 5 | PR #27 suite | same as #1 in `/tmp/arion_54b0` | **2204 passed, 2 skipped, 9 xfailed**, 291.97 s, exit 0 |
| 6 | `9ec54f5d@8bdff5f` suite | same as #1 in `/tmp/arion_9ec5b`, isolated | **2192 passed, 2 skipped**, 197.36 s, exit 0 |
| 7 | Load sensitivity of the suite | #6 run twice, each time sharing the 2-vCPU sandbox with the PR #27 suite | one run exited 0 (2,192 passed); the other exited 1 with `test_reservation_cross_process.py::test_parallel_hot_goal_cannot_consume_reserved_capacity` (`assert 7 == 6`), 2,191 passed. The test passes 5/5 in isolation on `main` and on `8bdff5f` |
| 8 | Agent 11 resource governor tests | `.venv/bin/python -m pytest -p no:cacheprovider tests/test_resource_{budget,cache,degradation,estimator,governor,limits,model_policy,scheduling}.py` in `/tmp/arion_9ec5b` | **130 passed**, 0.19 s |
| 9 | Agent 11 false-success tests | `.venv/bin/python -m pytest -p no:cacheprovider tests/test_false_success_regression.py` in `/tmp/arion_9ec5b` | **9 passed**, 1.21 s |
| 10 | Agent 4 R-01 gate on three trees | `.venv/bin/python -m pytest -p no:cacheprovider -rxX tests/test_agent4_false_success_memory_regression.py` (file copied from `origin/arena/774aeba4-arion` into each export) | 5 passed, 3 xfailed on `main`, `851b650e`, `8bdff5f` |
| 11 | Agent 10 invariant gate on three trees | `.venv/bin/python -m pytest -p no:cacheprovider -q --runxfail tests/test_no_false_success_invariant.py` (file copied from `origin/arena/b976ac2b-arion`) | `main` 3 passed / **7 failed**; `851b650e` 5 / **5**; `8bdff5f` 3 / **7** |
| 12 | False-success chain, five trees | `ARION_REPO=<tree> .venv/bin/python false_success_chain.py` | §1.2 |
| 13 | Issue-#18 probes, two trees | `ARION_REPO=<tree> SCRIPTS_REPO=/tmp/arion_851b .venv/bin/python run_issue18_probes.py` (add `PYTHONPATH=<tree>` for F10) | `main` 12/12 reproduce; `851b650e` 0/12 |
| 14 | D4 / D9 / D10 | `ARION_REPO=<tree> .venv/bin/python verify_claims.py` | D4: consolidations never reach planning; D9: a missing capability yields no episode, a planner exception yields a `failed` episode; D10: `unverifiable` is ignored by the knowledge layer — on `main` and on `8bdff5f` |
| 15 | Verification policies | `ARION_REPO=<tree> .venv/bin/python probe_cases2.py` | `non_empty` passes on a 0-byte file; `schema_keys` and an unknown policy fail closed |
| 16 | Guard residuals | `probe_residual.py`, `probe_guard_unit.py` | R2/R3 safe; mixed-plan `prefer` on the skipped resource (unit level) |
| 17 | F01 paraphrase | `ARION_REPO=<tree> .venv/bin/python probe_paraphrase.py` | §1.5 |
| 18 | Shadow feasibility | `ARION_REPO=/home/user/Arion .venv/bin/python shadow_feasibility.py` | shadow read/denied write/approval-gated write; **all production state identical** |
| 19 | Storage growth | `ARION_REPO=/home/user/Arion .venv/bin/python probe_events_growth.py` | 19.3 KB/cycle (`execute_goal`), 25.4 KB/cycle (`submit_goal`+`run_goal`) |

What the green suite does **not** cover, measured: the symlink-escape
containment assertion (permanently skipped, §0.4); the live-provider path (no
credentials); and, on `main`, any of the twelve issue-#18 defects (they are
not in `main`'s suite at all — the harness arrives with PR #21).

### 3.7 Integration sequence

Every step after step 2 is gated on a green CI lane. No step merges a branch
that this round has not independently reproduced.

| Step | Action | Gate / exit criterion |
|---|---|---|
| 0 | **Central decisions (human).** ADR registry; success vocabulary (§3.5 item 1); identifier namespaces; CI ownership; storage ownership; the maintainer's answer to §4 | Written decisions; no code |
| 1 | **Land CI.** A human with `workflows` scope adds `.github/workflows/ci.yml` from PR #27's comment; hash-locked dependencies from `requirements-dev.lock` | The lane runs on a no-op PR; the two broken tests (§3.2 item 6) are fixed in the same step so the lane is honest |
| 2 | **Land PR #21** (audit report + probe harness + strict-xfail gates) | Suite green in CI; probes reproduce the findings in CI |
| 3 | **Land the containment stack** (PR #25 content; PR #27's lockfile). Close #21/#25 as subsumed | Suite green; F05/F06/F10 probes no longer reproduce; nine strict xfails remain visible |
| 4 | **Open a PR for `851b650e` and land it in two slices:** (a) F02, F04, F07, F08, F09, F11, F12 + the F03 goal blocker + their tests; (b) the F01 coverage gate as a filter, with its limits documented | Suite green; 12/12 probes no longer reproduce; the two Agent 10 xfail markers that now pass are removed in the same commit; the seven modified test files (§2.2) are reviewed explicitly |
| 5 | **Land one success-derivation change** (the §3.2 item 1 redesign) together with the canonical gate (§1.6): non-success terminal state, episode outcome, `skipped` key, write rules for guidance / beliefs / strategy outcomes / consolidation, verification strength, independent read-back, belief attribution, and the revision of `tests/test_step_skipped.py`. The two memory guards from `8bdff5f` are folded in (or kept) with H1–H4 fixed | Agent 10's gate: 10/10 with `--runxfail`; Agent 4's three gates green with markers removed; my chain harness shows no durable success claim after a skip, a denial, a failure or an unverifiable success, before and after restart |
| 6 | **Migrate existing databases** (§1.7): supersede false beliefs, guidance, consolidations and outcome rows; record the migration | A migration test on a database seeded by the baseline harness leaves no success claim derived from unverified evidence |
| 7 | **Land Agent 4's correction / contradiction layer** (retraction), which step 6 needs and future incidents will need | Correction propagation tests; provenance chain queryable |
| 8 | **Integrate Agent 11's governor through the standardized seams** (one router, one scheduler, one retry authority, one ledger), with the `PlanningCache` redesign | Budget refusal is never an authorization decision (test); a cache hit never bypasses validation or authorization (test) |
| 9 | **Start Agent 10's capability system** (M10-A…F) | Skill confidence is fed only by verified outcomes |
| 10 | **Agent 9's self-improvement pipeline last**, with its T0 frozen registry covering everything steps 1–9 produced | G0–G6 + GX on a real proposal |

Rationale: governance → verification infrastructure → defect evidence →
containment → contract fixes → the success semantics that everything else
depends on → data cleanup → retraction → resource governance → new
capabilities → self-improvement. A learning engine, a skill system or a
self-improvement pipeline built before step 5 would learn from false
successes; that is the one ordering constraint that is not negotiable.

### 3.8 Remaining safety blockers

| ID | Severity | Blocker | Evidence | Owner / resolution |
|---|---|---|---|---|
| B1 | **Critical** | False success at baseline: skipped, denied and unverified work become durable success knowledge and steer later decisions | §1.1–§1.2; Agent 10 gate 7/10 | Step 5 |
| B2 | **Critical** | No candidate closes it; the branch that claims to has 7/10 violations | §1.3–§1.4 | Step 5; correct the closure claim on `9ec54f5d` |
| B3 | **High** | `851b650e` — the only branch that fixes 12/12 issue-#18 defects — has no PR and no independent review | §2.2 | Step 4 |
| B4 | **High** | Mutation verification trusts the executor's self-report | Agent 10 scenario 7, three trees | Step 5 |
| B5 | **High** | `verification.unverifiable` is written and never read; shape-only `non_empty` passes a 0-byte read | `claims_*.txt` D10; `probe_cases2_*.txt` | Step 5 |
| B6 | **High** | F01's lexical gate is bypassed by paraphrase | `paraphrase_851b.txt` | Step 4b / step 5 |
| B7 | **High** | No CI; every green result in the round is local and self-reported | §0.4 | Step 1 (human) |
| B8 | **High** | Two tests that silently do not test (symlink containment; F10 probe fail-open) | §0.4, §1.5 | Step 1 |
| B9 | **Medium** | Three ADR-064 files | §0.4 | Step 0 |
| B10 | **Medium** | Existing test pins the false-success semantics (`tests/test_step_skipped.py`) | §2.2, §3.2 item 5 | Step 5, by decision |
| B11 | **Medium** | No migration for false beliefs already written to existing databases | §1.7 | Step 6 |
| B12 | **Medium** | A strict-xfail marker that starts passing fails the suite; three gate files on three branches will collide on merge | §1.6 | Step 0 (one gate owner) |
| B13 | **Medium** | Load-sensitive test (`test_reservation_cross_process.py`) observed failing in one of two concurrent runs | §3.6 row 7 | Step 1 (stabilize or quarantine with a reason) |
| B14 | **Low** | Belief cause misattribution (failure worded as policy denial) | §1.4 H7 | Step 5 |
| B15 | **Low** | `audit_events` never pruned; 19–25 KB per single-step goal cycle | §1.5 | Step 8 or earlier |
| B16 | **Low** | Identifier-namespace and documentation-ownership collisions | §3.2 items 10–12 | Step 0 |

---
## 4. Open questions for the maintainer (decisions this review cannot make)

1. **Task-level semantics for work that did no verified work.** Should an
   all-skipped (or partially skipped) task remain `COMPLETED`, or does the
   engine gain a non-success terminal state? This is the hinge of the whole
   chain (§1.1 links 1–2). Every downstream rule (episode outcome, guidance,
   beliefs, goal completion, strategy outcome) follows from it. My
   recommendation: a distinct terminal state, because "completed" is read as
   success by every consumer I measured.
2. **Ownership of the success-derivation change and the canonical gate.** It
   touches `orchestration/engine.py`, `memory/*`, `cognition/*` and
   `tests/test_step_skipped.py`. Agent 4 proposed the memory-side fix; Agent
   10 proposed the gate; Agent 11 implemented a partial fix. One owner must be
   named; three parallel fixes would collide on the strict-xfail markers.
3. **May the two memory guards on `9ec54f5d@8bdff5f` land before step 5?**
   They are a strict improvement for the all-skipped case. My recommendation:
   land them only together with (a) H1–H4 recorded as open, (b) the other
   agents' gate markers coordinated, (c) a correction to the "fixed" claim.
   Otherwise hold them for the single step-5 change.
4. **The removed wall-clock assertion** in `tests/test_cross_goal_concurrency.py`
   (§2.2). Accept the barrier-based replacement, or restore a timing bound
   with a tolerance? I recommend accepting it and recording the rationale.
5. **Agent 3's own open design questions** (deliverable Appendix C), which
   become relevant only after step 5: how "required steps" are derived for a
   goal; the scope of fact extraction from episodes; the daily learning budget
   and the 5/day probe allowance; whether the learning worker is an internal
   loop or an external scheduler.
6. **Is the curiosity track in scope at all?** `CONTINUOUS_LEARNING_DESIGN.md`
   Stage 4 proposes a bounded autonomous curiosity experiment. This round
   forbids new autonomous subsystems; the document itself requests a decision.
7. **Governance questions I cannot resolve:** the provenance question about
   commit trailers on PR #25 raised by `851b650e`'s own audit; and who may
   add workflow files (PR #27's author could not).
8. **PR #16 (charter)** was not reviewed by me; other reviews recommend
   merging it early as governance context.

## 5. What I could not verify

* The internal correctness of the F05/F06/F10 fencing code, the F02 model-plan
  coverage, F08/F09 transport bounds and F12 observation contract beyond what
  the probes and the suite exercise.
* Agent 9's "measured baseline at HEAD" numbers (docs only; not re-run).
* Agent 4's LTM v2 benchmarks and Agent 10's 25 benchmarks (specifications).
* Agent 11's benchmark dollar figures (simulated pricing; I ran its 130 tests
  but not `scripts/benchmark_agent11_resources.py`).
* Whether any of the three "integration review" documents' narrative claims
  about other branches are complete; I verified the claims that bear on the
  safety question and the numbers that were cheap to check.
* Anything about the live model path: no provider was contacted.
* Behaviour on filesystems or platforms other than this sandbox (Linux,
  2 vCPU); the one timing-sensitive failure I saw (§3.6 row 7) shows the
  suite's sensitivity to load.
* The 425,984 bytes/cycle storage figure: not reproduced; scenario unknown.

---

## Appendix A — Evidence index

All scripts and captured outputs are committed under
`docs/research/agent3-integration-evidence/`. They are research artifacts, not
production code and not part of the test suite; the permanent gate they
support is specified in §1.6 and belongs in `tests/`.

| File | What it is | Output(s) |
|---|---|---|
| `false_success_chain.py` | The central-question harness, sections A–H: four cycles, restart, strategy effect, skip without prior denial, goal loop, cross-goal contamination, outcome-driven selection, `_goal_related` probe | `chain_main.txt`, `chain_851b.txt`, `chain_54b0.txt` (PR #27), `chain_8f47.txt` (PR #25), `chain_9ec5b.txt` (`8bdff5f`) |
| `verify_claims.py` | D4 (do consolidations reach planning?), D9 (planning-stage failures), D10 (does `unverifiable` change anything?) + source greps | `claims_main.txt`, `claims_9ec5b.txt` |
| `run_issue18_probes.py` | Runs the twelve issue-#18 probes from the PR #21/#25 harness against a chosen `arion` package | `probes_main.txt`, `probes_851b.txt` |
| `probe_cases2.py` | `non_empty` on a 0-byte file; `schema_keys`; unknown policy | `probe_cases2_main.txt`, `probe_cases2_9ec5b.txt` |
| `probe_residual.py` | R1 mixed plan through the goal path, R2 zero-step task, R3 empty plan | `residual_Arion.txt`, `residual_arion_9ec5b.txt` |
| `probe_guard_unit.py` | The real lifecycle → reflector → guidance chain on a mixed terminal task (the guard's latent hole) | `guard_unit_Arion.txt`, `guard_unit_arion_9ec5b.txt` |
| `probe_paraphrase.py` | F01 goal-coverage gate vs paraphrase | `paraphrase_main.txt`, `paraphrase_851b.txt` |
| `shadow_feasibility.py` | A second engine (disjoint DB + sandbox, narrowed policy, approval handler) leaves production state byte-identical | `shadow_main.txt` |
| `probe_events_growth.py` | Durable DB growth per goal cycle | (result quoted in §1.5; re-run to regenerate) |
| `suite_*.txt` | Full-suite summaries | `suite_main_summary.txt`, `suite_final_tree.txt` (the tree that adds this report), `suite_851b_summary.txt`, `suite_54b0_summary.txt`, `suite_9ec5b_isolated.txt`, `suite_9ec5b_summary.txt` (two concurrent runs, one with a load-induced failure) |
| `README.md` | How to re-run everything | — |

The earlier learning-engine measurements (retrieval latency, recall,
consolidation cost, belief growth, catch-up cost) are in the deliverable's
Appendices A and B and were re-run this round with identical results.

## Appendix B — Exact commands

Environment: Linux, CPython 3.11.2, `pytest 9.2.0` in `/home/user/Arion/.venv`
(`python3 -m venv .venv && .venv/bin/pip install pytest`). `pyproject.toml`
already sets `addopts = "-q"`, so an extra `-q` on the command line yields
`-qq` and suppresses the summary line — use `-p no:cacheprovider` alone to
keep it. Trees under test are `git archive` exports:

```bash
cd /home/user/Arion
for b in 851b650e 9ec54f5d 54b03334 8f47cc1a; do
  mkdir -p /tmp/arion_${b:0:4}
  git archive origin/arena/$b-arion | tar -x -C /tmp/arion_${b:0:4}
done

# full suites (§3.6 rows 1, 3, 5, 6)
cd /home/user/Arion      && .venv/bin/python -m pytest -p no:cacheprovider
cd /tmp/arion_851b       && /home/user/Arion/.venv/bin/python -m pytest -p no:cacheprovider
cd /tmp/arion_54b0       && /home/user/Arion/.venv/bin/python -m pytest -p no:cacheprovider
cd /tmp/arion_9ec5b      && /home/user/Arion/.venv/bin/python -m pytest -p no:cacheprovider

# central question, per tree (§3.6 row 12)
cd docs/research/agent3-integration-evidence
for t in /home/user/Arion /tmp/arion_851b /tmp/arion_54b0 /tmp/arion_8f47 /tmp/arion_9ec5b; do
  ARION_REPO=$t /home/user/Arion/.venv/bin/python false_success_chain.py
done

# issue-#18 probes (§3.6 row 13); PYTHONPATH is required for the F10 crash child
ARION_REPO=/home/user/Arion SCRIPTS_REPO=/tmp/arion_851b PYTHONPATH=/home/user/Arion \
  /home/user/Arion/.venv/bin/python run_issue18_probes.py
ARION_REPO=/tmp/arion_851b SCRIPTS_REPO=/tmp/arion_851b PYTHONPATH=/tmp/arion_851b \
  /home/user/Arion/.venv/bin/python run_issue18_probes.py

# other agents' gates on any tree (§3.6 rows 10, 11)
git show origin/arena/774aeba4-arion:tests/test_agent4_false_success_memory_regression.py \
  > /tmp/arion_851b/tests/ && cd /tmp/arion_851b && \
  /home/user/Arion/.venv/bin/python -m pytest -p no:cacheprovider -rxX \
  tests/test_agent4_false_success_memory_regression.py
git show origin/arena/b976ac2b-arion:tests/test_no_false_success_invariant.py \
  > /tmp/arion_851b/tests/ && cd /tmp/arion_851b && \
  /home/user/Arion/.venv/bin/python -m pytest -p no:cacheprovider -q --runxfail \
  tests/test_no_false_success_invariant.py
```

GitHub Actions: `gh run list` is empty; `.github` does not exist on `main` or
on any reviewed branch. **No result in this report comes from CI.**

## Appendix C — Corrections to other reports

| Report | Claim | What I measured | Correction |
|---|---|---|---|
| `9ec54f5d@8bdff5f` central integration review | "The false-success question has a YES answer on `main` — and it is now fixed and regression-gated"; blocker B-3 "Resolved this round" | Agent 10's gate: 7 violations on `8bdff5f`, identical to `main`; Agent 4's three gates red; goal `completed` + `succeeded` outcome row + selector flip unchanged; H3/H4 open | "Partially fixed (knowledge layer, all-skipped case). Goal layer, unverified success and mixed plans remain open." |
| same | Storage growth "425,984 bytes per goal cycle ⇒ ~1 GB/day at 2,500 goals/day" | 19.3–25.4 KB per single-step goal cycle | Quote the scenario with the number; the order of magnitude differs by ~20× |
| same | "My branch, post-fix full suite: 2,189 run, 1 skipped"; "#27: 2,210 tests, 1 skipped" | 2,192 / 2 and 2,204 / 2 / 9 xfailed (mine includes `tests/smoke`, 5 tests) | State the command and whether `tests/smoke` is included |
| same | "Denied, verification-failed, and verification-refused work was probed and found to fail closed correctly" | True for the first cycle; a denial becomes a skip and then `completed` on the next cycle (task/episode level) | Add the second-cycle behaviour |
| `851b650e` audit / residual-risk docs | "2251 passed, 2 skipped, 9 xfailed" | At `9589780`: 2,574 passed, 3 skipped, 0 xfailed | The figure is for `b9ff6c0`, before F01–F12; label it |
| `851b650e` `tests/test_issue18_audit_regressions.py` | F03 listed among "fixed gates" | Goal layer fixed; task, episode, guidance, beliefs unchanged | Split the claim |
| `851b650e` F10 probe | `reproduced: False` when the child cannot import `arion` | Reproduced: child exit 1, `ModuleNotFoundError`, gate passes | Return `skipped`/error instead |
| Agent 10 review | Baseline 2055/2053/2 and `851b650e` 2577/2574/3 | Identical to my runs | Confirmed |
| Agent 10 review | "I did not find a scenario in which the false `prefer` guidance or the 'achievable' belief alone changes the selected strategy name" | Consistent with my section H for the literal goal: `_goal_related("read secret.txt", "…on 'secret.txt' is achievable")` is `False`. Two qualifications: `_goal_related("is the current policy file readable", same statement)` is `True`, so a paraphrased goal does put the false belief in front of Rules 2/4 (I did not demonstrate an end-to-end strategy change from the belief alone); and the false `succeeded` strategy-outcome row does flip the selector for similar goals | Add the two qualifications |
| Agent 4 review | "5 passed, 3 xfailed" for R-01 on its branch; 2058 passed / 2 skipped / 3 xfailed full suite | Gate result reproduced on three trees | Confirmed; note that its gate G3 is the mixed-plan case the `8bdff5f` guard misses |
| PR #27 | Title: "CI lane for F05/F06/F10" | No workflow file on any branch | The lane does not exist |
| `main` test suite | "2 skipped" reported as a green run | One skip is a containment test that can never run (fixture collision) | Fix or report it as uncovered |

---

*Prepared 2026-12-04 (UTC) on branch `arena/b359d664-arion`, on top of `c68132e`.
This document and the evidence directory are the deliverables of this agent's
participation in the central integration round. No branch was merged, no
production file was modified, no ADR number was assigned, and no other
agent's subsystem was rewritten. Branches `9ec54f5d`, `774aeba4` and
`b976ac2b` advanced during the review; all statements about them refer to
the heads listed in §0.2.*
