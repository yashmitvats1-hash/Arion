# Arion — Central Integration Review (2026-12-04)

**Author:** Arena (implementation agent), branch `arena/851b650e-arion`
**Scope:** integration and validation round. No branch was merged, no PR was
opened or closed, no ADR number was assigned, no other agent's subsystem was
rewritten. Every existing finding, benchmark output and regression test was
preserved; one existing assertion was corrected on purpose and is named below.

---

## 0. Status block (required per-agent report)

| Item | Value |
| --- | --- |
| Baseline commit | `main` = `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` (branch point). Working base inside the branch: PR #25 head `7c3bce9` merged as `830cdb1`. |
| Branch / latest commit | `arena/851b650e-arion` / code commit `30f0dee0d4d5b3a13e0875a5851d2dcc0b10389b` (this report is a docs-only commit on top). |
| Pushed / PR state | Pushed, local == origin. **No PR exists for this branch.** Issue #22 is still OPEN. Open PRs: #16 (draft), #21, #25, #27, #28, #29 — none merged. |
| Dependencies on other agents | PR #25 (23 commits: F05/F06/F10 + audit harness) is the working base. PR #21's audit (12 findings) and repro harness are the specification. PR #27's CI design is referenced, not depended on. No dependency on #28 or #29. |
| Overlapping / conflicting interfaces | See §4 and §5. File-level: all 7 files of #21 and all 39 files of #25/#27 overlap this branch; 8 of #25's files were changed further here. #16, #28, #29 have zero file overlap. Three different `ADR-064` documents exist. |
| Authorization / approval boundaries | Preserved. `arion/orchestration/authz.py` and `arion/state/approvals.py` are byte-identical to `main`. No capability, verification or authz module imports memory or cognition. This round's change is confined to memory/cognition (informational) plus a planner guidance parameter. Evidence: §6, "boundary" row. |
| Test results | Local only; **no GitHub Actions exist** (no `.github` directory, `gh run list` empty). See §6 for exact commands and counts. |
| Incomplete work / unverified claims | See §8 and the list at the end of §6. |
| Recommendation | **Retain** this branch (with #25 as its base) as the single remediation candidate, subject to independent review. **Redesign** the items in §2. **Do not integrate** the items in §3 as they stand. |

### What this round changed (`30f0dee`)

The round's special priority was: *can Arion incorrectly believe it completed a
task, retain that belief, and base future decisions on it?* On `9589780` the
answer was **yes, by two independent paths**; both are now closed and pinned by
a permanent end-to-end invariant test.

* **Path A — memory recorded skipped work as success.** A task whose required
  read was skipped by memory guidance still reaches terminal COMPLETED, and the
  memory layer derives its outcome from the task. It produced a `completed`
  episode, the reflection "All planned steps succeeded and passed verification."
  / "Goal … is achievable", `prefer` guidance ("prior success") and the semantic
  belief "filesystem.read/read on 'notes.txt' is achievable" (confidence 0.675)
  for a file that was never read. The belief survives restart.
* **Path B — a goal completed by doing other work.** `apply_guidance_to_steps`
  substituted a step whose resource the goal explicitly named ("read
  notes.txt") with a `prefer` from memory (another resource, or another action
  such as `list .`), and the plan-relative progress evaluator then reported the
  goal COMPLETED. This happened even with legitimate memory: the goal "read
  notes.txt" completed with only a directory listing executed. The same path is
  why `scripts/demo_goal_replan.py` Phase 5 asserted COMPLETED.

Fix: `arion/memory/{lifecycle,guidance,reflector,models}.py`,
`arion/cognition/deriver.py`, `arion/intelligence/{planner,model_planner}.py`,
`tests/test_false_success_memory_invariant.py` (28 tests),
`tests/test_step_skipped.py` (one assertion corrected),
`scripts/demo_goal_replan.py` (Phase 5 now asserts the honest outcome),
evidence in `docs/agent_reports/evidence/integration-round-false-success.txt`,
audit record in `ARION_CURRENT_STATE_AUDIT.md` ("Update 2").

---

## 1. What to retain

| Component | Where | Why |
| --- | --- | --- |
| F01–F04, F07–F09, F11, F12 fixes + their suites (39/32/18/31/31/14/18/70/25 tests) | this branch | Each was red on the pre-fix tree and is an ordinary passing test now; `UNFIXED_GATES` is empty. |
| F03 durable-BLOCKED semantics | `arion/cognition/progress.py`, `engine.py` | Skipped required work never completes a goal and never loops. |
| The false-success invariant (28 tests) | `tests/test_false_success_memory_invariant.py` | Permanent end-to-end proof for skipped / denied / failed / unverified work, incl. restart retention, catch-up learning, a positive control and the substitution guard. |
| F05/F06 containment (descriptor-relative, no-follow, identity-bound publish) | PR #25 + this branch | Independently exercised by PR #27's focused list (202 tests, all pass here). |
| F10 at-most-once fencing + crash-window verification | PR #25 + `F10_CRASH_RECOVERY_VERIFICATION.md` | 30 tests; windows W0–W9 verified with child-process crashes. |
| Audit harness (12 repro cases, 10 controls) | this branch (supersedes #21's copy) | The only mechanical gate that re-derives the original counterexamples. |
| PR #29 `arion/resource/*` as a **library** | PR #29 | Pure logic, zero I/O, 130 tests; independently verified (§6). Not wired, and must not be wired before §7 step 6. |
| PR #27 `requirements-dev.lock` + workflow design | PR #27 (`563f7f4`, comment) | Hash-pinned, least-privilege, no `pull_request_target`; lock verified (§6). Needs a maintainer to add the workflow file. |
| PR #28 design package, PR #16 charter | PR #28, PR #16 | Useful input / no overlap. #28 must be consolidated with `CONTINUOUS_LEARNING_DESIGN.md` first. |

## 2. What to redesign

1. **Goal completion is plan-relative.** The progress evaluator checks that the
   latest plan's steps succeeded, not that the goal's intent was satisfied.
   The guard added here lives only in `apply_guidance_to_steps`. Any other
   plan transformation (model planner fallback, a future planner) can
   reintroduce "completed by doing other work". Redesign: an intent-coverage
   check on the **final** plan, owned by the planner/evaluator boundary.
2. **Belief deriver mislabels failures.** Every `avoid` becomes "X on Y is not
   permitted by current policy", including real execution failures (e.g. "not a
   file"). The strategy selector treats "not permitted" and "failed" the same,
   so behaviour is unchanged, but the stored knowledge is false.
3. **`_goal_related` in the strategy selector** is a stop-word-blind
   whitespace-token overlap: "summarize what is achievable" selects
   `capability_verified` from a belief about a different goal.
4. **Denial-derived `avoid` never expires.** A transient policy or metadata
   denial is remembered as a property of the resource; after the policy is
   restored the goal blocks forever on `work_skipped` (availability, not false
   success). Redesign: record denials as policy-state facts with a policy
   fingerprint and re-evaluate guidance when the policy changes.
5. **Model reflections are validated structurally only.** A `ModelReflector`
   (selected when a provider is configured and `reflection_enabled`) can write
   an "achievable" lesson for a failed or skipped episode; the deriver turns
   every lesson into a procedural belief. Redesign: a typed claim in the
   reflection schema, checked against the episode outcome.
6. **Episode verification is self-reported.** `verification.passed` is derived
   from step status only; it is not cross-checked against `capability.executed`
   audit events.
7. **Three `ADR-064` documents** (in-doubt mutation fencing — implemented;
   safe self-improvement — proposed; resource governor — proposed). A central
   registry must assign numbers.
8. **Two overlapping design packages** for learning/self-improvement:
   `CONTINUOUS_LEARNING_DESIGN.md` (root) and PR #28's `docs/self-improvement/`.
   Consolidate into one with a single decision list.
9. **Repro harness exit convention** (exit 1 when nothing reproduces) is easy to
   misread in CI; add an explicit `--expect-none` / `--expect-all` mode.
10. **PR #29's integration** needs its own design before wiring (planner seam,
    per-step admission, durable spend, CLI, event vocabulary); its cost
    headlines are simulated, not measured.

## 3. What not to integrate (as they stand)

| Item | Reason |
| --- | --- |
| PR #21 **after** this branch | All 7 files are superseded; merging it later would revert the fixed gates (`FIXED_GATES` / empty `UNFIXED_GATES`) and the corrected repro cases. Close as superseded or rebase onto this branch. |
| PR #25 **after** this branch | 8 of its files were changed further here (`dirfs.py`, `filesystem.py`, `git.py`, `search.py`, `engine.py`, both audit scripts, the audit regression test). Merge order must be #25 → this branch, or this branch alone (it already contains `7c3bce9` as a merge parent). |
| PR #27 as a merge | It contains **no workflow file** (the App token lacks `workflows` permission); its diff is all of #25 plus two files; its prose ("2 skips and 9 strict-xfail gates") is stale for this branch. Take the lock file and the workflow text as a proposal. |
| PR #29's wiring into engine / scheduler / router | Not wired by design; would touch the same hot files as this branch; no integration ADR; `scripts/demo_adr064_resource_governor.py` collides with the existing ADR-064 number. |
| PR #28's ADR number | Content is a reasonable proposal; the number `064` is taken. |
| Any merge or deploy | Not authorized (issues #22/#23/#24/#26). |

## 4. Overlapping components

| Area | This branch | Other work | Nature |
| --- | --- | --- | --- |
| Audit harness and gates | fixed versions | #21 (original), carried by #25/#27 | Same files; this branch is newer. |
| F05/F06/F10 code | merged #25 head, then 8 files changed | #25, #27 | This branch is a superset. |
| ADR-064 | in-doubt mutation fencing (from #25) | #28, #29 | Number collision. |
| Learning / self-improvement design | `CONTINUOUS_LEARNING_DESIGN.md` | #28 `docs/self-improvement/` | Same problem space, two packages. |
| Resource governance | none | #29 `arion/resource/{scheduling,model_policy}.py` vs `arion/orchestration/scheduler.py`, `arion/intelligence/router.py` | No overlap today; D11 seams overlap `engine.py`, `model_planner.py`, `router.py`, `events.py` tomorrow. |
| Memory guidance → planner | new `goal_description` parameter | any other planner calling `apply_guidance_to_steps` | Signature change; callers must pass the goal. |
| Demo scripts | 21 `scripts/demo_*.py` | #29 adds `demo_adr064_resource_governor.py` | Naming collision. |
| Root-level reports | 4 markdown reports at repo root | `docs/agent_reports/` | Location inconsistency. |

## 5. Interfaces to standardize

1. **Episode outcome contract** (done here): `completed` requires no skipped and
   no unverifiable step; non-execution failure categories are `skipped_work`
   and `unverified`. Consumers: guidance, reflector, deriver, consolidation,
   retrieval scoring, model-reflector prompt, tests.
2. **`apply_guidance_to_steps(..., goal_description=...)`**: mandatory for any
   planner that applies memory guidance.
3. **Reflection schema**: add a typed outcome claim (proposed, §2.5).
4. **`ActionSpec` closed taxonomy** (F11): `risk`, `side_effects`, boolean
   flags; `is_mutating` fails closed. New capabilities must comply.
5. **Verification policies** (F04): registry-authoritative; `KNOWN_VERIFICATION_POLICIES`
   must match `_verify`; new capabilities declare `default_verification`.
6. **Audit event kinds** are a closed vocabulary; additive kinds
   (`resource.degraded`, `budget.refused`, `model.routed`) go through the
   ADR-033 contract process.
7. **Approval binding** (F07 `params_digest`) and **redirect authorizer** (F08)
   for every new mutating or HTTP-capable path.
8. **Governor seam** (proposed): `admit()` is advisory to authorization, never
   authorizes, never caches authorization or validation results, and must not
   bypass the F09 bounded provider read.
9. **ADR registry**: one number per decision, with an index and status.

## 6. Tests that provide independent evidence

All results are **local**. There are no GitHub Actions workflows or runs.

| What | Command | Result |
| --- | --- | --- |
| Full suite, in repo at `30f0dee` | `.venv/bin/python -m pytest -ra -p no:cacheprovider` | 2605 collected; **2602 passed, 3 skipped, 0 failed, 0 errors, 0 xfailed; exit 0** (227.51 s) |
| Full suite, clean environment at `30f0dee` (fresh clone of the pushed branch, fresh venv, Python 3.11.2, pytest 9.2.0) | same | **2602 passed, 3 skipped, 0 failed, 0 errors, 0 xfailed; exit 0** (233.06 s); tree clean |
| False-success invariant, red/green | `.venv/bin/python -m pytest tests/test_false_success_memory_invariant.py -p no:cacheprovider` | `9589780`: **16 failed / 12 passed**; this branch: **28 passed** |
| Repro harness | `.venv/bin/python scripts/audit_issue18_repro.py` | 12 cases, **0 reproduced** (exit 1 by the script's convention) |
| Controls | `.venv/bin/python scripts/audit_issue18_controls.py` | 10 controls, **10 rejected** (exit 0) |
| Demos | `for f in scripts/demo_*.py; do python "$f"; done` (180 s timeout each) | **21 / 21 exit 0** |
| Boundary selection (verification authority, F04, F07, F08, authz, boundary, guidance/cognition/learning authority, F03, invariant) | `pytest <those files> -p no:cacheprovider` | **218 passed** |
| PR #27's focused F05/F06/F10 list (23 files) | `pytest <list> -p no:cacheprovider` | **202 passed** (matches #27's claim) |
| PR #29, independent | `git archive origin/pr29` → scratch; `pytest tests/test_resource_{budget,cache,degradation,estimator,governor,limits,model_policy,scheduling}.py` | **130 passed** (0.25 s) — matches its claim |
| PR #29, independent full suite | `pytest -ra -p no:cacheprovider` in the scratch copy | 2185 collected; **2183 passed, 2 skipped; exit 0** (205.11 s). Its report says "2,180 collected"; the difference is 5 tests. |
| PR #27 lock file | `pip download --require-hashes --no-deps -r requirements-dev.lock` | all 7 hash-pinned wheels resolve and verify |
| PR #28 baseline count | `pytest --collect-only` on `main` | 2055 collected — matches its claim |
| Prior red checks (pre-fix failed / passed) | per finding | F02 13/14, F03 12/6, F04 22/9, F07 26/5, F08 11/3, F09 8/10, F10 9/21, F11 54/16, F12 18/7; F01's test does not import on the baseline (repro case `deterministic_rename` is the evidence) |

Unverified claims: the clean-environment run above is mine and is not
independently reviewed; PR #29's cost/latency headlines are simulated or
harness-measured, not production measurements; PR #27's workflow has never
run; PR #28's design has not been reviewed against this branch's changes.

## 7. Proposed integration sequence

0. **Coordinator decisions first:** create the ADR registry and assign numbers
   to the two proposed ADR-064s; decide whether `CONTINUOUS_LEARNING_DESIGN.md`
   and PR #28 are merged into one package; assign an independent reviewer.
1. **Independent review** of #25 + this branch against issue #22: reproduce the
   original counterexamples (repro harness) and the invariant red check
   (16 failed on `9589780`).
2. **Land #25, then this branch** (or this branch alone, since it contains
   `7c3bce9`). Close #21 as superseded. Never merge #21 afterwards.
3. **CI:** a maintainer with `workflows` permission adds
   `.github/workflows/ci.yml` from #27's comment; take `requirements-dev.lock`
   from `563f7f4`; re-run and record the first Actions result. Do not merge
   #27 itself.
4. **Clean-environment + CI run** at the merged SHA; record SHA, Python,
   command, counts and exit code.
5. **Design consolidation** for learning / self-improvement; no implementation
   until the decision list is answered.
6. **Resource governor integration** behind its own (centrally numbered) ADR:
   planner and engine seams, additive event kinds, tests proving "no governor
   configured = unchanged behaviour" and "the governor never authorizes".
7. **Remaining safety items** from §2 and §8: R4, reflection claim typing,
   deriver labels, `_goal_related`, denial-derived avoid invalidation,
   intent-coverage in the evaluator.
8. **Only then** M9-B.3, per issue #22's sequencing.

## 8. Remaining safety blockers

1. **No independent review** of #25 or this branch; issue #22 is OPEN; no
   merge/deploy authorization exists.
2. **No CI.** Every result above is a local run.
3. **R4** — `dirfs.publish_replace` captures the previous destination's identity
   by name and unlinks without a held descriptor (inode-reuse window). Fix:
   hold an `O_RDONLY|O_NOFOLLOW` descriptor on the old destination through
   cleanup.
4. **Plan-relative completion** (§2.1): the substitution guard is not yet a
   property of the evaluator.
5. **Model reflections can claim success** for non-success episodes (§2.5).
6. **Denial-derived `avoid` never expires** (§2.4): goals can block forever
   after a transient denial.
7. **False knowledge labels** (§2.2, §2.3).
8. **Wall-clock thresholds** remain in `tests/test_concurrency_model.py`
   (assertions at lines 217, 298, 430, 461), `tests/test_webhook_transport.py`
   (147, 152, 173, 203, 222, 317) and `tests/test_cross_goal_concurrency.py`
   (439 — the same pattern issue #22 item 6 replaced in
   `test_two_goals_execute_concurrently`; its primary evidence is already
   `max_active >= 2`). None has been observed to flake.
9. **PR #25 provenance** (Claude co-author trailers) is unresolved.
10. **Memory is best-effort**: a memory failure never changes the task outcome,
    so "no episode" is not evidence of anything; conversely there is no
    independent cross-check of episode verification against audit events.
11. **`recovered` episodes yield no guidance** — a recovered success teaches
    nothing (capability gap, not a safety issue).
