# ARION central integration & validation review — 2026-12-03

Reviewer: Agent-11 (branch `arena/9ec54f5d-arion`), acting as the central
integration round requested by the maintainer.

Scope: the six open pull requests against `main`, the conflicting/overlapping
components between them, and the one central safety question:

> **Can Arion incorrectly believe it completed a task, retain that belief,
> and make future decisions based on it?**

Method: every claim below was re-derived independently against `origin/main`
or the PR branches themselves — file manifests via `gh pr view --json files`,
merge bases via `git merge-base`, audit claims via `git grep`/`git ls-tree`
against `origin/main`, the false-success question via a live engine probe and
a full test-suite reproduction, and PR #27's test claims via a clean-venv
worktree run at its exact head. No other agent's report was trusted for a
conclusion; several of their claims were confirmed and one (#27's title)
needed correction.

Ground rules honored for this round: no branches merged, no new autonomous
subsystems, no ADR numbers assigned, no other agent's subsystem rewritten,
all existing findings/benchmarks/regression tests preserved.

---

## 0. Executive summary

1. **The false-success question has a YES answer on `main` — and it is now
   fixed and regression-gated.** An all-skipped task (memory guidance found
   no safe alternative for every step) reaches terminal `COMPLETED` with zero
   executed steps; the learning layer then recorded a *high-confidence*
   "goal is achievable / reuse a similar plan" reflection, minted `prefer`
   guidance with reason "prior success" for a resource that **never
   executed**, and persisted durable beliefs ("`filesystem.read/read on
   'README.md' is achievable`", confidence 0.68; procedural lesson, 0.90)
   that future planning contexts consume. Full trace in §1. Two surgical
   guards (`arion/memory/guidance.py`, `arion/memory/reflector.py`) close the
   chain; nine permanent end-to-end regression tests
   (`tests/test_false_success_regression.py`) pin it. Denied,
   verification-failed, and verification-refused work was probed and found
   to fail closed correctly — those paths are now regression-gated too.
2. **The PR landscape is a stack, not six peers.** #27 ⊃ #25 ⊃ #21 (verified
   by exact file manifests and merge base): merging #27 merges all three.
   #29 (resource governor) and #16 (charter) are independent; #28 is
   design-only.
3. **ADR-064 is claimed three times** (#29 resource governor, #28 safe
   self-improvement, #25/#27 in-doubt mutation fencing). A central ADR
   registry must renumber before any of the three merges. Per instruction,
   no new numbers were self-assigned in this round.
4. **There is no CI in this repository — nowhere.** `.github/workflows` does
   not exist on `main`, `gh run list` is empty, and PR #27's "CI lane"
   title is aspirational: its workflow file was **rejected at push time**
   (the sandbox GitHub App token lacks `workflows` scope) and its complete
   content lives only in a PR comment. Every green test result in this repo
   is a *local* result. This is the single largest verification gap and it
   needs a human/maintainer action (§3, item 7 step 0).
5. **Independent reproduction of #27's code claims succeeded**: at its exact
   head `563f7f4` in a clean venv worktree, the full suite runs
   **2,210 tests, 1 skipped, exit 0** (vs 2,050 on `main`).
6. Post-fix, my branch runs **2,189 tests, 1 skipped, exit 0** (2,180 prior
   + 9 new regression tests).

---

## 1. Central question: the false-success investigation

### 1.1 The chain found on `main` (all line numbers verified against `origin/main` @ `8e490ef`)

| # | Link | Evidence |
|---|------|----------|
| 1 | An all-SKIPPED task reaches `TaskStatus.COMPLETED` | `arion/orchestration/engine.py:3002-3003` — when no step is pending, the task is set COMPLETED and `task.completed` is emitted with `skipped_steps` count. By design: skipped steps are terminal (ADR-016 directive #2; `tests/test_step_skipped.py` pins "always reaches a terminal state"). |
| 2 | The episode outcome becomes `"completed"` | `arion/memory/lifecycle.py:42-43` — `episode_outcome_for`: COMPLETED without denials/mid-execution resume → `"completed"`. |
| 3 | The reflection claims full success | `arion/memory/reflector.py` (pre-fix) completed branch: `why = "All planned steps succeeded and passed verification."`, lesson `"...is achievable with the current capability set."`, recommendation `"Reuse a similar plan for comparable goals."`, confidence **high** (no failures recorded). |
| 4 | `prefer` guidance is minted for a never-executed resource | `arion/memory/guidance.py:244-247` (pre-fix): `_first_successful_resource(episode)` returns `None` when no step succeeded; the fallback `_first_resource(episode)` returns the first **declared** resource — a SKIPPED step's — and the branch emits `category="prefer", reason="prior success"`. |
| 5 | The false lesson becomes durable belief | `engine.py:5502-5547` `_derive_beliefs` → `cognition/deriver.py:81-87`: `prefer` → semantic belief `"<cap>/<action> on <resource!r> is achievable"`; reflection lesson → procedural belief. Persisted through the ADR-014 transactional funnel (`CognitiveState.persist_belief`), emitted as `belief.derived`. |
| 6 | Future decisions consume the belief | `engine.py:3997` and `engine.py:5257`: planning contexts load `list_beliefs(limit=100)` and memory guidance; `apply_guidance_to_steps` acts on `prefer` entries when substituting away from avoided resources. |

Steps 1–2 are the *designed* terminal-state contract (fully audited:
`step.skipped` events + `skipped_steps` count). Steps 3–6 are the bug: the
**learning layer converted audited non-execution into durable,
high-confidence false success**, which is exactly "believe it completed →
retain the belief → decide on it".

### 1.2 Empirical probe (pre-fix)

Probe: live engine + real memory/reflection/belief pipeline, deterministic,
offline (no LLM, no network). All-skipped scenario output, truncated:

```text
task.status            = completed
step statuses          = ['skipped', 'skipped']
capability.executed    = 0
episode.outcome        = 'completed'
reflection.lesson        = "Goal '...' is achievable with the current capability set."
reflection.recommendation= 'Reuse a similar plan for comparable goals.'
reflection.confidence    = 'high'
GUIDANCE               = category='prefer' cap='filesystem.read' action='read'
                         resource='README.md' reason='prior success'
BELIEF stored          = [procedural] "Goal '...' is achievable ..." confidence=0.90
BELIEF stored          = [semantic] "filesystem.read/read on 'README.md' is achievable" confidence=0.68
```

`README.md` was never read. The probe script itself is ephemeral
(`/tmp/probe_false_success.py`); the permanent artifact is the regression
gate in §1.5.

### 1.3 Paths probed and found SAFE (fail-closed) on `main`

- **Authorization denied** (resource outside boundary): `permission.denied`
  emitted, step FAILED, task FAILED, `capability.executed` = 0, episode
  `"denied"`, guidance `avoid`/`defer` ("Do not attempt this action..."),
  belief "...is not permitted by current policy". No `prefer` anywhere.
- **Verification failed** (postcondition unmet): bounded retries
  (`max_attempts=2`), then step FAILED → task FAILED, episode `"failed"`,
  `avoid` guidance. No `prefer`.
- **Verification refused** (mutating action with no usable verification
  policy, ADR-060 D5): refused **before authorization and execution** —
  `verification.refused` emitted, `capability.executed` = 0, task FAILED,
  episode `"failed"`. Already gated by
  `tests/test_verification_engine_authority.py::test_mutation_with_no_usable_policy_is_refused_before_executing`.

A bonus security confirmation fell out of the probe: the authorization
request is built from the **live ActionSpec**, never the plan's claims
(`engine.py:1362-1390`, `scope=spec.required_scope`). A step that *declares*
a wider scope than its capability requires cannot widen authorization — the
policy evaluates the registered scope. (The probe's first deny scenario
accidentally demonstrated this: a step claiming `filesystem:write` under a
read-only allowlist executed as a read and failed naturally, proving the
claim is inert.)

### 1.4 The fix (two surgical guards, this branch)

1. `arion/memory/guidance.py` — completed branch: if the episode has **no
   succeeded step and no succeeded resource entry**, `build_guidance_for_episode`
   returns `None` ("no useful signal", mirroring the `recovered` handling).
   `prefer` is now derivable only from a step that actually SUCCEEDED.
2. `arion/memory/reflector.py` — completed branch: the zero-execution case
   (no succeeded steps, ≥1 skipped) now yields `why` "completed without
   executing any step: N of M step(s) were explicitly skipped per memory
   guidance", lesson "produced no executed, verified work", recommendation
   "Do not treat this as evidence of success; confirm the goal's
   postconditions before reusing any plan...", confidence **low**. The
   partial-skip case states the skip count instead of claiming "all planned
   steps succeeded".

Both are deterministic, offline, additive honesty guards. No authority
surface changed: authorization, approval, and mutation-lock paths are
untouched; the governor (#29) is unaffected. Post-fix probe trace:

```text
reflection.lesson        = "Goal '...' produced no executed, verified work."
reflection.recommendation= "Do not treat this as evidence of success; ..."
reflection.confidence    = 'low'
(no GUIDANCE line emitted — prefer is gone)
BELIEF stored            = [procedural] "Goal '...' produced no executed, verified work." confidence=0.40
(no semantic "is achievable" belief)
```

### 1.5 Permanent regression gate

`tests/test_false_success_regression.py` — 9 end-to-end tests, real engine +
real learning pipeline, deterministic/offline (ADR-008):

1. `test_all_skipped_completion_is_audited_not_hidden` — the designed
   contract still holds: terminal COMPLETED, 2× `step.skipped`,
   `task.completed.skipped_steps == 2`, zero `capability.executed`.
2. `test_all_skipped_never_mints_prefer_guidance` — no `prefer` for
   never-executed resources.
3. `test_all_skipped_reflection_never_claims_success` — lesson/recommendation
   are honest; confidence `low`.
4. `test_all_skipped_persists_no_achievable_belief` — durable cognitive
   state contains no "is achievable" belief.
5. `test_all_skipped_memory_informs_no_future_decision` — the "future
   decisions" leg: a planning context built from that memory carries no
   guidance acting on the unexecuted resource.
6. `test_partial_skip_prefer_names_only_the_executed_success` — real success
   still teaches preference, and never names the skipped resource.
7. `test_denied_task_fails_closed_and_learns_avoidance` — deny path:
   `permission.denied`, FAILED, episode `denied`, avoid/defer only.
8. `test_verification_failure_is_never_success` — FAILED, `verification.failed`,
   no `task.completed`, no `prefer`.
9. `test_verification_refused_never_executes_and_never_succeeds` —
   `verification.refused`, zero `capability.executed`, FAILED.

### 1.6 Residual design question (documented, NOT changed)

Whether an all-skipped task should remain `COMPLETED` at the *task* level is
a terminal-state semantics question (a distinct terminal state, or a goal-
level "unverified" marker, would ripple through `TASK_TERMINAL_STATUSES`,
the scheduler, replanning, and the CLI). The current contract is deliberate
and audited; the knowledge layer is now honest about it. Recommendation:
decide in a future ADR (number from the central registry), not in this
round. Non-blocking.

Minor honesty wart noted, not fixed (scope discipline): `deriver.py` words
every avoid-belief "...is not permitted by current policy", including
avoidance derived from *execution failures* (cause misattribution;
direction is safe — it teaches avoidance, never success).

---

## 2. Per-PR review

All six PRs: base `main`, state OPEN, `mergeable=MERGEABLE`,
`mergeStateStatus=CLEAN`, pushed to their branches. Common baseline
(merge-base with `main`): **`8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`**
(= current `origin/main` head). **No GitHub Actions exists**, so *every*
test result anywhere in this repo is local-only; §3 item 6 distinguishes
them.

### PR #29 — Agent-11: Resource governor (this branch)

- **Branch/head:** `arena/9ec54f5d-arion` @ `7c68303` (Agent-11 commit) +
  the integration-review commit(s) from this round (false-success fix,
  regression gate, this report). Baseline `8e490ef`.
- **Content:** 25 files, +6,260/−0 at `7c68303`: new `arion/resource/`
  package (10 modules + `__init__`, 2,930 LOC, pure logic — stdlib +
  `arion.state.models` only, zero I/O), `docs/adr/ADR-064-resource-governor-budgeting.md`,
  two reports, `docs/architecture.md` section, benchmark + demo scripts,
  130 tests (`tests/test_resource_{budget,estimator,model_policy,limits,cache,degradation,governor,scheduling}.py`).
- **Dependencies:** none on other PRs. **Overlaps:** ADR-064 number
  collision (see B-1); the *name* `resource` collides conceptually with
  `orchestration/resource_set.py` / `resource_identifiers.py` (action
  TARGET resources, not compute budgets) — vocabulary note in §3 item 4.
- **Authorization boundaries:** preserved by construction — the governor
  never grants, denies, or bypasses a permission, approval, or mutation
  lock (ADR-064 invariant; the package contains no policy/approval calls).
  It may only refuse to *spend* and pick a model tier.
- **Verification (local):** `7c68303`: full suite 2,180 collected, exit 0;
  this branch post-fix: **2,189, 1 skipped, exit 0**
  (`.venv/bin/python -m pytest tests -q --ignore=tests/smoke`). Benchmark
  `scripts/benchmark_agent11_resources.py` and demo
  `scripts/demo_adr064_resource_governor.py` re-run clean (simulated cost
  model, deterministic seeds — no live provider calls, per mission
  constraint).
- **Incomplete / unverified:** the governor is **not wired into the engine**
  (deliberate: wiring is a future integration step; the package is
  side-effect-free and tested standalone). ADR number pending registry.
  Benchmark dollar figures are simulated-pricing results, not real bills.
- **Recommendation:** RETAIN (renumber ADR; wire only behind a follow-up
  ADR + central review).

### PR #28 — Agent 9: Safe self-improvement (design only)

- **Branch/head:** `arena/39a8d010-arion` @ `89bfecf`. 9 files, +2,512/−0 —
  all Markdown: `docs/adr/ADR-064-safe-self-improvement-boundary.md` +
  `docs/self-improvement/01..07` + README.
- **Dependencies:** none (no code). **Overlaps:** ADR-064 collision; its
  experiment/evaluation/rollback concepts will eventually interface with
  #29's `ExperimentLimiter`/budget ledger and the engine's approval queue.
- **Authorization boundaries:** the design text explicitly extends ADR-057
  ("the model may propose; Arion decides") and ADR-013 ("memory informs,
  never authorizes"): "A proposal is data... never executed, never merged,
  never self-approved", "The improvement path never owns the authority
  path", and a T0-FROZEN domain covering authorization, approvals, and
  capability contracts. Verified by reading the ADR on the PR branch.
  Consistent — no conflict found.
- **Verification:** nothing to run (design only). Its claims are proposals,
  not implemented behavior — reviewers must not read it as such.
- **Incomplete:** ADR number pending; no alignment pass yet against #29's
  spend authority (who pays for self-improvement experiments?) or the
  false-success invariant (§1 — a self-improvement pipeline that learns
  from episodes MUST inherit the "no prefer from non-execution" guard).
- **Recommendation:** RETAIN as design (renumber; add the two alignment
  notes above before any implementation PR).

### PR #27 — "CI lane for F05/F06/F10" (stack head over #25/#21)

- **Branch/head:** `arena/54b03334-arion` @ `563f7f4`, author
  `yashmitvats79-del`. 41 files, +7,353/−50. 24 commits over `8e490ef`
  (merge-base verified). **Contains all of #25 and all of #21** plus
  `.gitignore` and `requirements-dev.lock` (deps pinned by version+sha256).
- **The title overclaims — corrected finding:** there is **no workflow
  file in the PR**. The author disclosed that `.github/workflows/ci.yml`
  was rejected at push (`refusing to allow a GitHub App to create or update
  workflow ... without 'workflows' permission`; same via Contents API), and
  the complete, locally-validated workflow content is posted in a PR
  comment for a human with `workflows` scope to land. `gh run list` is
  empty; `gh pr checks` shows no checks. So #27 delivers the lockfile and
  the *design* of the lane, not the lane.
- **Dependencies:** stacks on #25 (`7c3bce9`) which stacks on #21's audit
  import (`d812726`). **Overlaps:** ADR-064 collision (its
  `docs/adr/ADR-064-in-doubt-mutation-fencing.md`); touches
  `orchestration/engine.py`, `state/{store,intents}.py`,
  `capabilities/{append,dirfs,filesystem,git,search,write}.py`, ADR
  010/019/020/026 edits — none of which #29 touches (no code-level
  conflict with this branch; `docs/architecture.md` is the only shared
  surface across the stack and #29).
- **Authorization boundaries:** preserved — recovery acknowledgement does
  not re-authorize (`tests/test_recovery_ack_fresh_authorization.py`), and
  every dispatched step still runs the full pipeline (live authorization →
  approval → durable mutation lock → capability → verify; see the ADR-024
  comment at `engine.py:2966-2971`).
- **Verification (local, independently reproduced by this review):** clean
  venv worktree at exact head `563f7f4`: `pytest tests -q
  --ignore=tests/smoke` → **2,210 tests, 1 skipped, exit 0** (main alone:
  2,050). The author's "focused suites (23 files, 202 tests)" claim is
  consistent with the +160 net test delta.
- **Incomplete:** the CI lane itself (blocked on token scope — human
  action); ADR-064 number.
- **Recommendation:** RETAIN as the merge vehicle for the whole stack —
  land the workflow file first (§3 item 7 step 0), then merge #27 and
  close #25/#21 as subsumed. Do NOT merge #25 separately (it would be
  superseded within the same stack and force a rebase of #27).

### PR #25 — F05/F06/F10 containment (subsumed by #27)

- **Branch/head:** `arena/8f47cc1a-arion` @ `7c3bce9`. 39 files,
  +7,308/−50. Git-metadata containment (F05), secure exclusive staging for
  writes (F06), durable mutation-intent journal + in-doubt fencing (F10),
  `docs/adr/ADR-064-in-doubt-mutation-fencing.md`, ~20 new test files,
  imports #21's audit harness.
- **Verification:** its content is inside #27's head, which this review ran
  green (2,210, exit 0). Individual F05/F06/F10 claims were not re-probed
  beyond the suite (the stack verdict rests on #27's reproduction).
- **Recommendation:** RETAIN content via #27; close the PR as subsumed.

### PR #21 — Issue #18 adversarial audit (subsumed by #25)

- **Branch/head:** `arena/82c68d7f-arion` @ `1bbad35`. 7 files, +1,228/−0
  (audit report + evidence JSON/TXT + `scripts/audit_issue18_*.py`).
  Manifest verified fully contained in #25 (and therefore #27).
- **Recommendation:** RETAIN findings as evidence; close the PR as
  subsumed.

### PR #16 — Project charter

- **Branch/head:** `project/2026-10-31-charter-roadmap` @ `9909988`.
  4 files, +352/−5 (README, `docs/PROJECT_CHARTER.md`, `docs/ROADMAP.md`,
  `docs/AGENT_WORKSTREAMS.md`). No code, no ADR claims.
- **Recommendation:** RETAIN; merge early (governance context for the
  other five).

---

## 3. The eight required judgments

### (1) RETAIN

- #29 `arion/resource/` package + 130 tests + benchmark/demo scripts
  (additive, zero-I/O, fail-closed typed errors, deterministic).
- #25/#27 containment & crash-integrity work (via #27 as merge vehicle),
  independently reproduced green at `563f7f4`.
- #27's `requirements-dev.lock` (hash-pinned, Linux/CPython 3.11) and the
  *design* of the CI lane (least-privilege, fork-safe, platform-contract
  guard, no `|| true`).
- #28's design package, conditional on renumbering + the two alignment
  notes (§2 PR #28).
- #21's audit report + evidence (as the provenance for #25's findings).
- #16 charter/roadmap.
- This round's false-success fix + 9-test regression gate (§1).

### (2) REDESIGN

- **ADR numbering:** central registry; renumber the three ADR-064 files
  (and any future collision) — blocking.
- **False-success residual:** decide the task-level terminal semantics for
  all-skipped work (distinct terminal state vs. status quo + honest
  knowledge layer) in a future ADR (§1.6). Non-blocking after this round.
- **Belief wording:** `deriver.py` avoid-beliefs misattribute execution
  failures to policy denial; reword per failure category (safe direction,
  honesty gap).
- **"Policy" vocabulary:** `authz.ResourcePolicy` (authorization),
  #29's `RoutingPolicy` (model tier), `DegradationController` (pressure)
  are three different kinds of "policy" — standardize names/docs so
  reviewers never conflate an authorization decision with a routing one.
- **Three "schedulers":** `orchestration/scheduler.py` (step dispatch),
  `state/scheduler_work.py` (durable work queue), #29
  `resource/scheduling.py` (value-vs-cost ranking). Document composition
  order (rank → dispatch → durable lease) before #29 is ever wired in.

### (3) DO-NOT-INTEGRATE (as-is)

- **#27's title/claim of an existing CI lane** — the lane does not exist
  until a human lands `.github/workflows/ci.yml` from the PR comment.
  Do not merge #27 on the belief that CI will verify it.
- **#21 and #25 as separate merges** — fully subsumed by #27; merging
  them separately creates avoidable conflicts. Close as subsumed.
- **#28 as anything but documentation** — it has no runtime surface; any
  implementation PR built from it must pass fresh review against ADR-057/013
  and the §1 invariant.
- No component in any open PR was found to violate the authorization or
  approval model; nothing requires rejection on safety grounds.

### (4) OVERLAPPING COMPONENTS (independent implementations / name clashes)

| Domain | On `main` | In PRs | Conflict nature |
|---|---|---|---|
| Planners | `intelligence/planner.py`, `model_planner.py`, `router.py` | #29 routes (tier choice), does not plan; #28 proposes pipeline evolution (design) | none today; standardize before #28 implementation |
| Schedulers | `orchestration/scheduler.py`, `state/scheduler_work.py` | #29 `resource/scheduling.py` | vocabulary + composition order |
| "Resource" | `orchestration/resource_set.py`, `resource_identifiers.py` (action targets: paths/URLs) | #29 `arion/resource/` (compute budgets) | **name collision**, no code overlap |
| Memory/learning | `memory/{store,lifecycle,guidance,reflector,retrieval}.py`, `cognition/{state,store,deriver}.py` | #29 `resource/cache.py` (bounded plan cache); #28 learning boundary (design); **this round's §1 guards** | #29 cache must respect memory bounds; #28 must inherit §1 invariant |
| Policy engines | `orchestration/authz.py` | #29 `model_policy.py`, `degradation.py` | three "policy" kinds — see (2) |
| Persistent stores | one SQLite db: `SQLiteStorage`, `SQLiteMemoryStore`, `SQLiteCognitiveStore`, approval store, mutation locks, scheduler registry | #25/#27 extend `state/{store,intents}.py`; #29 adds no store | #25/#27 store changes are the only ones; no clash |
| ADR registry | `docs/adr/ADR-001..063` | **three** ADR-064s | hard collision — blocking |

### (5) INTERFACES TO STANDARDIZE

1. **ADR registry** (numbering + status) — blocks #29/#28/#25+#27.
2. **Cost accounting** — `cost_usd` appears nowhere on `main` (verified:
   `git grep cost_usd origin/main` → no match; `providers/openai_compat.py:282-285`
   parses provider usage tokens then discards them). #29's
   `Dimension.COST_USD`/`BudgetLedger` is the first spend interface;
   standardize it as THE ledger before any other agent adds a competing
   one; the provider-usage parse point is the natural real-cost feed.
3. **Error taxonomy** — `arion/resource/errors.py` categories vs
   `CapabilityError` vs `classify_error_source`: one taxonomy doc.
4. **Audit-event contracts** — kinds like `verification.refused`,
   `permission.denied`, `step.skipped`, `mutation.requires_recovery`;
   #29 is event-free (pure logic) and must follow the same contract when
   wired.
5. **Schema/cache versioning** — `PLAN_SCHEMA_VERSION="1.0"`
   (`plan_schema.py`) vs `PLAN_CACHE_SCHEMA_VERSION="agent11-v1"` (#29):
   align conventions.
6. **Terminal-state semantics** — codify the §1 invariant (skipped/
   denied/failed/unverified work never becomes validated success or
   reliable knowledge) in ADR language, with
   `tests/test_false_success_regression.py` as the executable spec.
7. **Retention** — the `events` table has no prune on `main` (verified: no
   `DELETE FROM events` path in `state/store.py`; measured growth
   **425,984 bytes per goal cycle ⇒ ~1 GB/day at 2,500 goals/day**). No
   open PR owns retention; needs an owner.

### (6) TESTS PROVIDING INDEPENDENT EVIDENCE

**CI status: none exists.** `.github/workflows` absent on `main`;
`gh run list` empty; #27's lane push-blocked. Everything below is LOCAL
(venv: Python 3.11.2, pytest 9.2.0, Linux x86-64, 2 vCPU / 3.85 GiB).

| Evidence | Command (all local) | Result |
|---|---|---|
| False-success chain (pre-fix) | engine probe (§1.2) | YES-chain reproduced, incl. persisted beliefs |
| Fix + gate | `pytest tests/test_false_success_regression.py -q` | 9/9 pass |
| Affected subsystems post-fix | `pytest tests/test_step_skipped.py tests/test_guidance_*.py tests/test_learning.py tests/test_memory_*.py tests/test_replanning.py tests/test_cognition*.py tests/test_belief_invariant.py tests/test_model_*_wiring.py tests/test_strategy_outcome_selection.py tests/test_resource_presentation.py tests/test_verification_*_authority.py -q` | 171 pass, exit 0 |
| My branch, post-fix full suite | `pytest tests -q --ignore=tests/smoke` | **2,189 run, 1 skipped, exit 0** |
| My branch, pre-fix full suite (repro of Agent-11 numbers) | same | **2,180 run, exit 0** |
| **#27 stack, clean-venv worktree at `563f7f4`** | same, in `/tmp/wt27` | **2,210 run, 1 skipped, exit 0** |
| #29 benchmarks/demos | `scripts/benchmark_agent11_resources.py`, `scripts/demo_adr064_resource_governor.py` | exit 0, deterministic (simulated costs) |
| Audit claims vs main | `git grep cost_usd origin/main`; `git ls-tree origin/main`; `grep DELETE FROM events` | all confirmed (§2, §3.5, §3.7) |

Main's own pre-existing independent evidence (unchanged by this round):
`test_step_skipped.py` (skip terminality + audit),
`test_verification_engine_authority.py` (refusal before execution),
`test_learning.py` (failure→avoid→success→prefer loop end-to-end),
`test_guidance_hardening.py` (ADR-016 race guards),
`test_belief_invariant.py` / `test_cognition_authority.py` (belief
durability + authority).

### (7) PROPOSED INTEGRATION SEQUENCE

- **Step 0 (HUMAN/maintainer — two actions, both blocking):**
  a. Land `.github/workflows/ci.yml` from PR #27's comment (or re-push the
  #27 branch with a token carrying `workflows` scope) → first independent
  CI lane; require it green on #27 before step 2.
  b. Stand up the central ADR registry and renumber the three ADR-064
  files (#29 resource governor, #28 self-improvement, #25/#27 mutation
  fencing).
- **Step 1:** merge **#16** (charter; docs-only, zero conflict) — gives
  the other merges governance context.
- **Step 2:** land the CI workflow (step 0a), then merge **#27** (the full
  #21+#25 stack, independently reproduced green); **close #21 and #25 as
  subsumed** (do not merge them individually).
- **Step 3:** merge the **false-success fix commit** from this branch
  (cherry-pick candidate — it touches only `arion/memory/{guidance,reflector}.py`,
  `tests/test_false_success_regression.py`, and this report; it is
  independent of the governor and safety-critical, so it should not wait
  behind #29 if the maintainer prefers splitting the branch).
- **Step 4:** merge **#29** (additive `arion/resource/`; no engine wiring
  yet — wiring is a future, separately-reviewed step behind its own ADR).
- **Step 5:** merge **#28** (design docs, post-renumbering, with the two
  alignment notes folded in).
- **Step 6 (follow-up work, new ADR numbers from the registry):** events
  retention owner; #29 engine wiring decision; all-skipped terminal-state
  decision (§1.6); deriver wording; "policy"/"scheduler" vocabulary doc.

Rationale: governance → verification infrastructure → safety fix →
additive subsystems → design. Every merge after step 1 is gated on a green
CI lane, which is the only way this repo's "tests pass" claims stop being
self-reported.

### (8) REMAINING SAFETY BLOCKERS

| ID | Severity | Blocker | Owner / resolution |
|----|----------|---------|---------------------|
| B-1 | **Blocking merges** | ADR-064 claimed 3× (#29, #28, #25/#27) | central registry renumber (step 0b) |
| B-2 | **Blocking "independent verification" claims** | No CI exists; #27's workflow push-blocked on token scope; every green result in this repo is local-only | human lands `ci.yml` (step 0a) |
| B-3 | Resolved this round | False-success chain (skipped work → "completed" belief → prefer guidance → durable beliefs → future planning) | fixed (§1.4) + gated (§1.5); residual terminal-state design question is non-blocking (§1.6) |
| B-4 | High risk until #29 merges | No cost/token accounting anywhere on `main`; continuous-operation spend is unbounded and unmeasured | merge #29; standardize the ledger interface (§3.5 item 2) |
| B-5 | High risk, unowned | `events` table never pruned; ~1 GB/day at 2,500 goals/day (measured) | assign retention work (no open PR owns it) |
| B-6 | Merge-order hazard | #21/#25/#27 are one stack; parallel or out-of-order merges will conflict | merge #27 only; close #21/#25 as subsumed |
| B-7 | Minor (safe direction) | Avoid-beliefs from execution failures are worded as policy denials | reword per category (follow-up) |
| B-8 | Doc hygiene | `docs/m9-architecture-sequencing-proposal.md:50` claims M3 runtime/reflection wiring "NOT complete" — contradicted by `arion/bootstrap.py:141-142` (ADR-057 M4/M5 reflector selection) and by `tests/test_model_reflection_wiring.py` / `test_model_runtime_wiring.py` existing and passing | correct the stale doc (follow-up; it misleads onboarding) |

---

## 4. Reproduction appendix (exact commands)

Environment: Linux x86-64, 2 vCPU, 3.85 GiB, Python 3.11.2, pytest 9.2.0,
venv per checkout (`.venv` recreated after any workspace reset;
`pip install -e ".[dev]"`).

```bash
# this branch (post-fix): 2,189 run, 1 skipped, exit 0
cd /home/user/Arion
.venv/bin/python -m pytest tests -q --ignore=tests/smoke

# new regression gate: 9/9
.venv/bin/python -m pytest tests/test_false_success_regression.py -q

# PR #27 stack, independent clean-venv reproduction at exact head:
git fetch origin pull/27/head
git worktree add --detach /tmp/wt27 FETCH_HEAD      # 563f7f4
cd /tmp/wt27 && python3 -m venv .venv && .venv/bin/pip install -q -e ".[dev]"
.venv/bin/python -m pytest tests -q --ignore=tests/smoke   # 2,210 run, exit 0
```

GitHub Actions: `gh run list` → empty (no workflow has ever run on this
repository). No result in this report comes from CI; that is the point of
B-2.

*Prepared 2026-12-03 on branch `arena/9ec54f5d-arion`. This document, the
two memory guards, and the regression gate are the deliverables of the
central integration round; no branches were merged, no ADR numbers were
assigned, and no other agent's subsystem was rewritten.*