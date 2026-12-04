# Agent 3 — Round 2.2: outcome truth, implemented

**Branch** `arena/b359d664-arion` (base `0967bcd`, the Round 2.1 freeze commit)
**Scope** implement the contract Round 2.1 specified: the twelve outcome classes, the
`COMPLETED` predicate, the verification-authority rules, the in-doubt fence, and the
knowledge-promotion contract — and turn the Round 2.1 gate from a defect registry into a
live regression gate.
**Result** all 26 Round 2.1 defects are fixed; the gate runs 44/44 with no expected
failures; the full suite is green (2115 passed, 2 skipped); the baseline reproduces
exactly as Round 2.1 recorded it.

Round 2.1 is the specification: `docs/research/agent3-round2-1-outcome-truth-and-integration-freeze.md`
(§2 the authoritative predicate, §2.2 the "not evidence" table, §6 the remediation
inventory, §7 the interface conflicts). The canonical reference predicates are
`docs/research/agent3-round2-evidence/outcome_contract.py`. This report describes what
was built against that specification, what was decided where the specification left a
choice, and what the change costs.

---

## 0. Result

| # | run | tree | result | evidence |
|---|---|---|---|---|
| G0 | full suite | baseline `0967bcd` | `2071 passed, 2 skipped, 26 xfailed` | `G0_baseline_full_suite.txt` |
| G1 | Round 2.1 gate, default (markers active) | baseline | `18 passed, 26 xfailed` | `G1_baseline_gate_default.txt` |
| G2 | Round 2.1 gate, `--runxfail` | baseline | `26 failed, 18 passed` | `G2_baseline_gate_runxfail.txt` |
| G3 | Round 2.2 gate (markers removed), production code = baseline | baseline | `26 failed, 18 passed` | `G3_baseline_round22_gate.txt` |
| G4 | the tests added in this round | baseline | `12 failed, 4 passed` | `G4_baseline_round22_new_tests.txt` |
| G5 | Round 2.2 gate | this branch | `44 passed` (26 of them `-m fixed_defect`) | `G5_fixed_gate.txt` |
| G6 | the tests added in this round | this branch | `16 passed` | `G6_fixed_new_tests.txt` |
| G7 | full suite | this branch | `2115 passed, 2 skipped` | `G7_fixed_full_suite.txt` |

Evidence lives in `docs/research/agent3-round2-2-evidence/`. The baseline runs used a
detached worktree at `0967bcd` (`git worktree add --detach /tmp/arion_baseline 0967bcd`);
no other branch was merged, and the six reference branches compared during Round 2.2
were read only.

G3 is the important control: the *same* gate file that passes on this branch fails 26
tests when pointed at the unmodified baseline. The gate is not vacuous, and the fixes
are in the production code rather than in the tests.

---

## 1. The contract as implemented

### 1.1 Two axes, not one

`StepStatus` stays the persisted lifecycle label. Round 2.2 adds the evidence-derived
axis next to it (`arion/state/models.py`):

* `StepOutcome` — `NOT_RUN`, `SKIPPED`, `DENIED`, `FAILED`, `UNVERIFIABLE`, `IN_DOUBT`,
  `SUCCEEDED`; persisted on `PlanStep.outcome` by the engine at every terminal site.
* `Achievement` — `ACHIEVED`, `PARTIAL`, `NOT_ACHIEVED`, `UNVERIFIED`, `IN_DOUBT`.
* `PlanStep.required: bool = True` — the plan author's explicit declaration. An external
  planner that expresses optionality as `optional=True` is honoured at the boundary and
  canonicalized in `_plan`; anything not explicitly optional is REQUIRED (fail closed).

The canonical predicates are one pure module, `arion/state/outcomes.py` (416 lines, no
engine imports): `step_is_required`, `step_is_accomplished`, `step_outcome`,
`step_outcomes`, `classify_verification`, `upstream_error`, `step_was_denied`,
`step_mutation_attempted`, `step_mutation_unsettled`, `unsettled_mutations`,
`evaluate_completion`. Nothing in it authorizes, executes or learns; it only answers
"what became of this step / this task" from durable evidence.

`evaluate_completion` is the `COMPLETED` predicate:

* ACHIEVED — every required step SUCCEEDED;
* a plan with **no required step** is `NOT_ACHIEVED` ("nothing was required" is not
  evidence that anything was accomplished);
* IN_DOUBT dominates, then UNVERIFIED, then PARTIAL (any step SUCCEEDED, across all
  outcomes), else NOT_ACHIEVED;
* optional steps never block completion but are reported in `optional_not_done`.

`arion/state/outcomes.py` lives under `state/` rather than `orchestration/` because
`engine → memory.lifecycle → orchestration.outcomes → orchestration.__init__ → engine`
was a cycle; do not reintroduce an `arion.orchestration.outcomes` import.

### 1.2 One terminal transition

`ArionEngine._finalize_task` is the single authoritative terminal transition, reached
once no step is PENDING. It evaluates the verdict, backfills `step.outcome` for every
terminal step that has none (so the durable row says what became of steps that never
ran), and then:

* ACHIEVED → `TaskStatus.COMPLETED`, `task.completed` with the full verdict detail;
* anything else → `TaskStatus.FAILED`, `task.error = "task not achieved: <reason>"`,
  `task.outcome` (the verdict) and `task.failed` carrying the **same** detail as
  `task.completed` plus the error and the first blocking step index.

The pre-Round-2.2 completion rule ("no PENDING step remains") and its second copy in
`_run_tasks_owned` are gone. A non-achieved task is never reported as completed, and the
audit trail for a failure is now as complete as for a success.

### 1.3 Verification authority and trust

`registry.KNOWN_VERIFICATION_POLICIES` is `non_empty`, `schema_keys`, `write_verified`,
`append_verified`, `http_status_ok`. `arion/state/outcomes.py` splits them into
shape-only (`non_empty`, `schema_keys`), effect (`write_verified`, `append_verified`)
and outcome (`http_status_ok`) policies. `classify_verification` returns:

* UNVERIFIABLE for an unknown or absent policy — nothing in this build can evaluate it;
* FAILED when the policy contradicts the outcome;
* UNVERIFIABLE when a **mutating** step passed with a policy its own `ActionSpec` does
  not declare in `trusted_verification` — a shape-only policy proves the response was
  parsed, and a self-report the author has not vouched for is the executor grading its
  own work;
* UNVERIFIABLE when the authority is `historical_default` (the engine's fallback for a
  plan that carried no verification at all);
* SUCCEEDED otherwise.

`ActionSpec.trusted_verification: tuple[str, ...] = ()` is capability metadata — trusted
code, never settable by a plan or a model. `filesystem.write` declares
`("write_verified",)`; `filesystem.append` declares `("append_verified",)`.

Resolution of the policy for a step is unchanged from the baseline for read-only work
(missing → `non_empty`, flagged `verification_absent`). For a mutation with no registry
default and no explicit known policy the step is refused **before authorization**:
`VerificationResolutionError` → step FAILED / NOT_RUN, `verification.refused`, no
`capability.executed`, no `mutation.*`. A normalized policy leaves
`verification_normalized` guidance on the step and a `verification.normalized` event.
`_verify` emits `verification.passed` / `verification.failed` /
`verification.unverifiable` and leaves the derived outcome on the step.

**HTTP.** `http.get` keeps its baseline default (`schema_keys` on `status`, `body`). A
fetch whose `result["status"]` is an integer outside 200–299 is FAILED regardless of the
shape policy, via `upstream_error()` — applied in `_verify` (detail
`upstream_status`) and again in `step_outcome`. `http_status_ok` exists as an explicit,
outcome-aware policy and passes only for an integer 200–299.

**Decision recorded.** An earlier attempt made the registry's semantic default
outrank the proposer's policy (`SEMANTIC_VERIFICATION_POLICIES`). It was reverted: it
contradicted the canonical contract's explicit-trust mechanism and it silently changed
the verification of read-only actions too (it broke
`test_url_boundary.py::test_http_get_action_spec_metadata`). Trust is declared, never
inferred.

### 1.4 In-doubt mutations

`mutation.attempted` is durable before the capability is invoked. On resume,
`_fence_in_doubt_mutations` finds every non-terminal step whose non-retry-safe mutation
the ledger already attempted (`unsettled_mutations`, deliberately stricter than "the last
entry is an attempt": a crash between the settling event and the task save leaves a
settled ledger beside a stale row, and replaying there would apply a non-idempotent
effect twice). Each such step becomes FAILED with outcome `in_doubt`, emits
`mutation.in_doubt`, records the existing ADR-020 recovery obligation through
`_record_recovery_required`, and fails the task closed. Nothing is replayed. A retry-safe
(idempotent) mutation is not fenced.

The scheduler-restart contract changes accordingly: a process that dies **inside** a
mutation is no longer reclaimed-and-rerun. The dead process's locks and work rows are
still reclaimable; the mutation is not.

### 1.5 What may be learned

`arion/memory/promotion.py` (507 lines) is the promotion contract. Every consumer that
used to read "completed" as "achieved" now reads the achievement:

* **Episodes** carry `achievement` and `step_outcomes` (additive columns on
  `episodic_memories`, with an additive migration; legacy rows keep NULL/[] and are read
  as UNVERIFIED — never as success). `build_episode_from_task` writes the verdict into
  `verification`, tags `achievement:*` / `step_outcome:*`, and downgrades
  `completed`/`recovered` to `failed` when the verdict is not achieved.
  `episode_achievement` derives the legacy value: denial → NOT_ACHIEVED; recovery →
  IN_DOUBT; execution failure, `verification.unverifiable`, any non-succeeded
  plan/action/step status, or no step evidence → UNVERIFIED; all succeeded → ACHIEVED.
* **Guidance**: `prefer` and achievability only from ACHIEVED episodes. `avoid` only
  from a step-level execution failure with a declared resource whose canonical outcome
  is `failed`; skipped, not-run, unverifiable and in-doubt work teach nothing (for
  legacy episodes the error text is screened for "in doubt", "unverifiable", "recovery
  required", "never executed"). Strategy is always `alternative_action`. A goal-named
  target is never substituted (advisory avoid leaves the step untransformed with
  `avoid_overridden_by_goal` provenance; hard defer skips it).
  `_screen_guidance_for_policy` probes `policy.decide` for each `prefer` and refuses a
  `PolicyOutcome.DENY` with `planning.guidance.refused`; execution-time authorization
  still decides.
* **Reflections**: "Goal … is achievable with the current capability set." only for
  completed **and** ACHIEVED; otherwise "Goal … is NOT established as achievable:
  required work was skipped, failed, or unverifiable." Observation instability (>1
  distinct digest within one step, or ≥2 distinct prior digests for the same
  (capability, action, resource) in the last `OBSERVATION_HISTORY_WINDOW = 5` episodes
  plus a new one) forces confidence `low` and the lesson "treat any success as
  unconfirmed". Digests are stored per step in attempt order under
  `verification.observation_digests` with `unstable_steps` and tag `observation:unstable`.
* **Beliefs**: "not permitted" only from a genuine authorization denial; an execution
  failure without a denial becomes a bounded negative `avoid` ("execution fact, not a
  permission decision"). A contradiction produces a corrected, lower-confidence revision
  and supersedes the stale positive (`belief.superseded`, history kept). `_derive_beliefs`
  consults the promotion contract; `_promotable_beliefs` screens ACTIVE "achievable"
  beliefs at planning time so a legacy poisoned belief cannot steer strategy selection
  without its evidence.
* **Planning context**: `build_planning_context` guidance derives only from retrieved
  episodes; the unpaired-reflections path (reflections whose episode was not retrieved)
  is now pinned by tests (§5).

### 1.6 Goal loop and the strategy-outcome row

`DeterministicProgressEvaluator` gained `latest_required_unmet_steps`. Rule 8 completes a
goal only when every expected index of the latest plan is handled, no authoritative task
FAILED, and no required step is unmet — where "unmet" now means
`not step_is_accomplished(step)`: the persisted canonical outcome is authoritative when
present, so a legacy row with status SUCCEEDED but outcome `unverifiable` cannot complete
a goal. Rule 9 replans on `latest_failed or latest_required_unmet` with `required_unmet`
evidence.

`GoalManager.transition` no longer derives the terminal strategy-outcome row from the
goal status alone. `_record_terminal_outcome` → `_achievement_for_plan` evaluates the
canonical verdict of the authoritative task set for that plan version (the ADR-051/053
canonical exact-version task, or the legacy unversioned set when no exact task exists;
every authoritative task must be achieved) and records:

* `succeeded` — only when canonically ACHIEVED;
* `failed` — otherwise, with the verdict in the reason (`"<reason> (not achieved: …)"`).

`repair_strategy_outcomes` applies the same gate, so a repaired row cannot manufacture a
success. The state machine is unchanged (`complete_goal` still validates and commits);
what changed is the claim the row makes, and therefore what
`StrategySelector._prefer_from_history` can learn from.

The row's vocabulary stays `(superseded, succeeded, failed)`: an unachieved completion
maps to `failed` rather than introducing a fourth state, which keeps the ADR-015
lifecycle contract and its idempotency/repair tests intact.

---

## 2. The gate

`tests/test_round2_outcome_truth.py` keeps all 44 tests and the `DEFECTS` registry, but
the 26 `xfail(strict=True)` markers are gone: every test now runs for real. The ids are
kept as `@fixed("R2-xx")` → `pytest.mark.fixed_defect` (registered in `pyproject.toml`),
so the guards are selectable with `pytest -m fixed_defect` and traceable to the registry.
`pytest tests/test_round2_outcome_truth.py` is now an ordinary regression gate: green
here, red on any tree that reintroduces a defect (G3).

---

## 3. Legacy-suite triage

With the contract implemented, the suite outside the gate reported 40 `FAILED` lines
(captured by name; the summary line was not captured). None was a production regression:
each was either a test double that no longer declared what its observation means, or a
test that asserted the old contract. All were resolved on the test side, and the suite
is green.

| tests | cause | resolution |
|---|---|---|
| `test_step_skipped.py` (5) | old contract: a task with a skipped REQUIRED step was COMPLETED, episode `completed` | contract tests rewritten: task FAILED with `task.outcome` (`not_achieved` / `partial`), episode `failed`, `achievement`/`step_outcomes` asserted; skip mechanics (audit, dependencies, restart) unchanged |
| `test_replanning.py` (3) | old contract: a replanned plan that skips the required read completed the goal | goal stays `active`; both cycles FAILED; no `task.completed`; `test_step_skipped_within_goal_plan` asserts `next_action == "replan"` with `latest_required_unmet_steps == 2` |
| `test_checkpoint_retention.py` (1) | crash **inside** a non-retry-safe mutation is now IN_DOUBT and never replayed | renamed `test_unsettled_mutation_is_in_doubt_and_never_replayed` (no replay, outcome `in_doubt`, recovery `required`); at-least-once resume preserved by a new test whose crash point is a read-only step |
| `test_scheduler_restart.py` (1) | same contract across a real subprocess | renamed `test_subprocess_crash_inside_a_mutation_is_in_doubt_and_never_rerun`: locks and work rows reclaimed, file untouched, `mutation.in_doubt`, no `mutation.succeeded` |
| `test_verification_engine_authority.py` (1) | an explicit known policy on an undeclared mutation is no longer SUCCEEDED | the step still EXECUTES, but shape-only evidence for an effect is `unverifiable`; new companion test proves the trusted declaration succeeds |
| `test_verification_authority.py` (1) | registry set gained `http_status_ok` | registry assertion updated (the policy is evaluated in `_verify`) |
| `test_goal_run_lease.py` (3) and its six importers — `test_plan_publication_ordering.py` (4), `test_goal_run_ownership_fencing.py` (3), `test_goal_pause_execution_boundary.py` (3), `test_task_resume_goal_lease.py` (3), `test_exact_plan_task_claim.py` (2), `test_latest_plan_completion_authority.py` (1), `test_latest_plan_execution_authority.py` (1) | the shared `_AppendOnce` double verifies its mutation with `non_empty` | the double declares `trusted_verification=("non_empty",)` — a test-side statement of what its observation means |
| `test_irreversible_mutation_locking.py` (4) | `TouchCapability` verifies a mutating/irreversible spec with `schema_keys` | declares `trusted_verification=("schema_keys",)` |
| `test_approval.py` (2), `test_mutation_lock_lease_renewal.py` (1) | doubles verify a `side_effects="mutating"` action with `non_empty` | declare `trusted_verification=("non_empty",)` |
| `test_url_boundary.py` | (was failing under the reverted semantic-default override) | no change needed once the override was reverted |

`test_strategy_outcome_*.py`, `test_strategy_outcomes.py`, `test_goal_lifecycle.py`,
`test_goal_transition_invariant.py`, `test_plan_cli.py`,
`test_plan_version_completion_fencing.py`, `test_readopt_plan.py` — lifecycle tests that
complete a goal directly through the state machine — now seed the achieved work their
completed goal claims, via two helpers in `tests/conftest.py`
(`seed_achieved_task`, `complete_goal_achieved`). `scripts/demo_adr015_strategy_learning.py`
was updated the same way and still passes its 33 checks.

---

## 4. Decisions

1. **Trust is declared, not inferred.** A mutation is verified only by a policy its own
   `ActionSpec` vouches for. The alternative (a registry-level semantic default that
   outranks the proposer) was tried and reverted — see §1.3.
2. **A `succeeded` strategy-outcome row requires achievement evidence.** No task, no
   required work, or any required step that did not succeed fails closed to `failed`.
   The alternative (keep the row goal-state-derived and add an `achievement` column for
   the selector) would have left a durable "succeeded" claim beside
   `achievement=not_achieved`; Round 2.1's inventory item 4 prescribes deriving the row
   from the achievement, and that is what was built.
3. **The gate's defect markers were deleted rather than relaxed.** The Round 2.1 gate
   documents that "the fixing change must delete the marker in the same commit".
4. **The state machine was not changed.** `complete_goal` still commits the transition;
   the row and the goal loop are what refuse to treat an unachieved completion as
   success.
5. **No branch was merged.** The six reference branches were read for comparison only.

---

## 5. Tests added in this round

`tests/test_round2_strategy_outcome_achievement.py` (13) — a terminal goal transition
records `succeeded` only with canonically achieved work (parametrized over skipped,
failed, denied, unverifiable, in-doubt and not-run required steps), no task, no required
work, the achieved case, a failed goal, the repair gate, the selector's success
preference, and the goal loop on a non-succeeded required outcome.

`tests/test_round2_retrieval_provenance.py` (3) — the unpaired-reflections path of
`build_planning_context`: guidance derives only from retrieved episodes; a legacy
false-success episode's reflection never claims "achievable"; an achieved episode's
reflection is provenance-traced.

Both files assign the Round 2.2 fields after construction so that they also **run** on
the pre-Round-2.2 baseline and fail there on their assertions (G4: 12 failed, 4 passed),
not on an import or constructor error.

---

## 6. Limitations and open items

* **Effect verification is still the capability's self-report.** `write_verified` and
  `append_verified` check the byte counts the capability reports; there is no independent
  read-back. Round 2.2 makes the trust explicit (`trusted_verification`) but does not
  make it independent. This is Round 2.1's Q2/A1 limitation, unchanged.
* **A model planner cannot declare a step optional.** `required` exists on `PlanStep`;
  the model planner's schema has no such field, so only deterministic / hand-built plans
  can. Anything else is REQUIRED (fail closed).
* **`PlanStep.to_dict()` always emits `"required"`.** A stored plan written before
  Round 2.2 rehydrates with `required=True`, which is the correct fail-closed default;
  exact-dict consumers see one new key.
* **In-doubt reconciliation is still an operator obligation.** The fence records the
  ADR-020 recovery row and fails the task closed; nothing replays or auto-reconciles.
* **The strategy-outcome vocabulary has no `unverified` state.** An unachieved completion
  and a genuine failure are both `failed` rows; the reason text carries the verdict.
* **The triage list was captured by name, not by summary line.** 40 `FAILED` lines were
  reported; the table in §3 accounts for the names captured at the time. The suite is
  green, which is the operative fact.
* **Not in scope.** The central integration review's F01–F12 items, the cross-branch
  audit, and the other agents' branches. No change was made to the authorization
  decision pipeline (`arion/orchestration/authz.py`), as Round 2.1 required.

---

## 7. Files

**Production (19 modified, 2 new)**

`arion/state/models.py` · `arion/state/outcomes.py` (new) · `arion/orchestration/engine.py` ·
`arion/capabilities/registry.py` · `arion/capabilities/write.py` · `arion/capabilities/append.py` ·
`arion/observability/events.py` · `arion/memory/promotion.py` (new) · `arion/memory/store.py` ·
`arion/memory/models.py` · `arion/memory/lifecycle.py` · `arion/memory/guidance.py` ·
`arion/memory/reflector.py` · `arion/cognition/deriver.py` · `arion/cognition/state.py` ·
`arion/cognition/models.py` · `arion/cognition/progress.py` · `arion/cognition/goals.py` ·
`arion/intelligence/planner.py` · `pyproject.toml` · `scripts/demo_adr015_strategy_learning.py`

**Tests (23 modified, 2 new)** — the gate, the triage set in §3, the strategy-outcome
lifecycle files, `tests/conftest.py`, and the two new files in §5.

New event kinds: `verification.unverifiable`, `mutation.in_doubt`, `task.outcome`,
`planning.guidance.refused`, `belief.superseded`.
