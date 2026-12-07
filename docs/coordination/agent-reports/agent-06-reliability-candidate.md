# Agent 6 — reliability candidate: per-gate report

> **Round 5 addendum (2026-12-06, Issue #78):** `docs/coordination/agent-reports/agent-06-round5-retry-declaration-remediation-2026-12-06.md` — Fresh-11 Phase A verdicts and the scoped retry-declaration remediation on `958511d` (one commit on top of `5c505a4` on `arena/59278080-arion`). The Round 4 text below is unchanged. Release decision unchanged: HOLD / NOT READY.

> **Round 6 increment (2026-12-07, Issue #79 P0):** `docs/coordination/agent-reports/agent-06-round6-http-error-url-redaction-2026-12-07.md` — tested SHA `547bdaccbf8d4c6a764a92ee7208f4165a99ce92`; HTTP error-path URL redaction (Agent 18 11/11, Agent 22 10/10, Fresh-03 24/41, shipped approval group 171/171, full tracked suite 2844 passed / 3 skipped, exit 0). Release posture unchanged: HOLD / NOT READY.

## Identity

| field | value |
|---|---|
| Agent | 6 — sole reliability implementation owner (Arena Agent Mode) |
| Date | 2026-12-05 (Round 4 addendum; the Round 3 text below is kept unchanged as the dated record) |
| Branch | `arena/59278080-arion` (the only branch this session may push to — see "Branch-name blocker" in Limitations) |
| Canonical base, Appendix E step 1 | `d03f4b02d8dc68efe589f5f86d23d4f84091a235` — PR #30 head `97d94d2` rebased onto `main` `77dad38` with `git rebase --onto origin/main 8e490ef` |
| Candidate lineage | `main` `77dad38` → … → `d03f4b0` (base) → `e11dd19` (Agent 6 production + tests) → `c850715` (Agent 6 docs) → `83f42ce` (F10 child-import attestation, test/harness only) → evidence/docs commits |
| Tested source SHA | `83f42cec3f76dac966d966529ddc598dd2990fe1` (production `arion/` unchanged from `c850715`: `ad5e617d`); the earlier tested SHA `c850715082d3618c7617669718ac785f4dec2401` is the same production code without the attestation |
| Pre-reset Agent 6 tree | `3f8957a2c66e5d0d438542149410292b950860ef` (first-parent lineage of this branch; tree `40ad776b`) |
| Base | `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` (first parent of this branch) and `main` `77dad38ed05e4992a471f86c205a626e96ab81a0` (candidate base) |
| Report commit | the commit that adds this Round 4 addendum; docs only. Its SHA is recorded in the PR conversation and in the registry entry |
| Publication | Round 3: not published. Round 4: published on `arena/59278080-arion` with a PR into `coordination/30-agent-work-orders-2026-12-05` (kept open, unmerged) |

**History note (evidence level: observed).** Three sandbox resets on 2026-12-05 destroyed
local commit objects; the working tree survived each time. The last reset (after the Issue
#45 intake) removed `68a0320`, `8870e84`, `d55084e`, `daf7ed1`, `51d3e91` and `6293faf`
(`git cat-file -t 6293faf` → "not a valid object name") and returned the branch to
`8e490ef`. The surviving tree was re-committed as `3f8957a`; the Round 3 results below were
measured on that tree, which is byte-identical to the port tip for `arion/`, `scripts/` and
`tests/` (proof in Evidence). The earlier resets removed `adf2686`, `797b6a9`, `4bdfcbe`,
`0cbf684`, `b60b9b8`, `3e4ca32`.

**Remote state (observed, 2026-12-05).** `origin/main` is the orphan `77dad38`; the base
`8e490ef` is not its ancestor, so only two-dot diffs are meaningful. PR #30 = `97d94d2`
(CONFLICTING), PR #31 = `9ad860f` (draft, CONFLICTING; registry cites `4346f1f`), PR #54 =
`95bc87f` (draft, CONFLICTING), Agent 3 PR #60 = `85ac43a`, coordination = `a4e3fa4`. No
remote `candidate/*` branch existed before this session (`git ls-remote --heads origin`:
48 heads). Nothing was merged or closed.

## Mission and scope

Continue from the reliable source material in PR #30 and PR #31 without merging either
branch wholesale; establish the canonical reliability candidate on the current base; close
R3-G01/G02/G03/G04/G05/G06, R21-C03/C05/C07/C11/C12 and R22-C08 with permanent ordinary
regression tests; keep the F05–F12 protections and audit controls intact; deliver a per-gate
report, focused and full local test logs, the exact list of carried/discarded PR #31 changes
and a residual-risk statement. Write ownership: canonical production reliability files and
their dedicated regression tests only.

**Round 4 (Issue #61, 2026-12-05).** Execute Appendix E step 1 (canonical base creation and
rebase) and publish the exact candidate SHA and tree hashes; port the Agent 3 normative
contract, only the compatible PR #31 dispatch/recovery changes and the independently
justified Agent 22/29/19 hardening; implement the missing GOAL-9 postcondition producer and
OBS-1 conflict handling; close Agent 21's residual first-call terminality and denial-blocker
defects; publish incremental implementation commits with focused evidence. No merge, no
release, no F-gate treated as an ordinary pass before Agent 29's child-import attestation.

## Files inspected and changed

**Production code changed on the candidate** (`git diff --stat 8e490ef..51d3e91 -- arion`):

| file | change | what it does |
|---|---|---|
| `arion/state/outcomes.py` | new, 445 lines | `StepOutcome`, `Achievement`, `classify_verification(policy, passed, *, mutating, authority, trusted)`, `evaluate_completion` (fail closed without required steps), `unsettled_mutations` |
| `arion/state/intents.py` | new, 143 lines | `MutationIntent` journal rows (intent persisted before dispatch) |
| `arion/state/store.py` | +190 | `mutation_intents` table, `record/settle/get/list_mutation_intent` |
| `arion/state/models.py` | +173 | `PlanStep.outcome`, `PlanStep.required = True`, compatibility accessors |
| `arion/orchestration/engine.py` | +1813 / −155 | `_execute_attempts` (journal before dispatch), `_in_doubt_steps`, `_fence_task_on_in_doubt_mutation`, `_settle_interrupted_mutations`, `_recover_interrupted_steps`, `_verify` (`ok is False` pre-check, read-back, `observe_effect`/`observe_read`, `trusted_verification`), `_directory_readback` (git-metadata exclusion), denial sites → `FAILED` + `outcome="denied"` |
| `arion/capabilities/registry.py` | +265 | `UNDECLARED` sentinel, `*_declared` provenance, `trusted_verification`, `replay_declared` |
| `arion/capabilities/{write,append}.py` | +126 / +75 | trusted policies `write_verified` / `append_verified` |
| `arion/capabilities/{dirfs,redirects}.py` | new | git-metadata containment helpers, redirect policy boundary |
| `arion/memory/{promotion,guidance,lifecycle,reflector,models}.py` | new + edits | promotion contract P1–P5, `episode_achievement`, `guard_beliefs`, explicit skip provenance (`substitution_refused`) |
| `arion/cognition/{deriver,progress,state}.py` | edits | evidence-derived beliefs, `belief.retired`, progress rules 8/9/9b |
| `arion/intelligence/goal_coverage.py` | new, 401 lines | effect coverage + **named-resource coverage (FS-2)** |
| `arion/intelligence/{model_planner,planner,plan_schema,router}.py`, `providers/openai_compat.py` | edits | coverage call, unknown-policy refusal, bounded provider read |
| `arion/interfaces/cli.py` | +18 / −1 | module-level total `_STEP_MARKS` (see overlap) |
| `arion/observability/events.py` | +6 | `goal.work_skipped`, `belief.retired` |
| `arion/capabilities/{filesystem,git,http,search,observations}.py` | edits | containment, status semantics, finite observations |

**Carried verbatim from PR #30 (not my authorship):** 27 test files (F01/F04/F05/F06/F07/F08/
F09/F11/F12 gate modules, git-metadata containment, staging/publish, journal adapters, …),
`docs/agent_reports/**` (byte-identical to `origin/pr30`), `docs/adr/ADR-064-…`, four ADR
edits, `scripts/audit_issue18_{controls,repro}.py` after step 0, `scripts/demo_*.py`.

**Files inspected, not changed:** `origin/pr30` (`validate_action_declaration`,
`resolve_verification_policy`, F03 blocking, `_block_on_skipped_work`), `origin/pr31`
(`engine.py`, `arion/state/outcome.py`), Agent 3's `f10fda7` (`outcomes.py`, `guidance.py`),
the work-order packet and Agent 1's Round 3 plan.

## Method

- Environment: Python 3.11.2, pytest 9.2.0 in `/tmp/arion_pytest_venv` (outside the repo),
  always `-p no:cacheprovider`; no network; 2-core sandbox.
- Full suite: `/tmp/arion_pytest_venv/bin/python -m pytest -q -p no:cacheprovider -rs tests`.
- Gate mode: `--runxfail` on the strict-xfail gate files.
- Pre-fix reproductions were run in throw-away `git worktree` checkouts
  (`/tmp/arion_probe/wt_*`, removed afterwards) so the candidate tree was never mutated.
- Standalone probes for the CLI printer and for the flaky concurrency test
  (`docs/coordination/agent-evidence/agent-06/repro_cli_status_keyerror.py`).

## Findings

### Round 4 (Issue #61, 2026-12-05) — canonical base published, Agent 6 port transplanted

**F-R4-01 — Appendix E step 1 is DONE and matches Agent 1's acceptance exactly (evidence
level: observed + local suite run).** `git rebase --onto origin/main 8e490ef` of PR #30 head
`97d94d2` finished with exit 0 and no conflict. The candidate base is
**`d03f4b02d8dc68efe589f5f86d23d4f84091a235`** (tree `22121b00ed3ad173716c789ac7ab2dfbba47abb5`,
`arion/` `906776843295cac07afa3b498dbe8af851086911` — the value Appendix E predicts),
`git diff --stat 3309d2c..HEAD -- . ':(exclude)docs/coordination'` is empty, and the full
suite on that SHA is **2651 passed, 3 skipped, 14 xfailed, exit 0** with the 14 xfails exactly
in the three gate modules. The only deviation from Appendix E is the commit count: **48**
commits on top of `main`, not 47, because the coordinator's instruction is to start from
`97d94d2` (which is `3309d2c` plus one Agent 1 coordination-docs commit) rather than from
`3309d2c`.

**F-R4-02 — the Agent 6 round-3 work is transplanted onto the canonical base as `e11dd19`
(production + tests) and `c850715` (docs).** The round-3 commit history no longer exists as
objects, so the port is a tree-level transplant of the tested tree `3f8957a` restricted to
`arion/`, `scripts/`, `tests/` and `docs/`, **excluding** the deletion of Agent 1's ten
report/evidence files. `git diff --name-status 3f8957a c850715` lists exactly those ten
files, unchanged. Nothing from PR #31 is ported: no `arion/state/outcome.py`, no
text-derived classifiers, no permissive `ActionSpec` defaults, no `identity/**`, no
`initiative/**`.

**F-R4-03 — the port tip is green locally (evidence level: local test run; not CI).** On
`c850715`: R3 gates 7 passed, R21 gates 32 passed, R22 gates 24 passed, issue-18 23 passed +
1 skipped, PR #30's F-fix regression set 346 passed, audit controls 10/10 rejected, audit
repro 0/12 reproduced, full suite **2787 passed, 3 skipped, 0 failed, 0 xfailed, exit 0**.
The pre-existing flaky concurrency test passed in this run; its root cause (R3) is unchanged
and still reproduces deterministically on base and candidate.

**F-R4-04 — the candidate is NOT release-ready; the Round 4 queue is open.** Measured against
Issue #61 and Agent 3's normative contract (`e8aefe4`, PR #60):

| item | state on the port tip | required action |
|---|---|---|
| Agent 3 D-1 (persisted `PlanStep.outcome` is a cache that may only take away) | **conflicts**: `step_is_accomplished` treats the persisted outcome as authoritative | re-derive from the row's facts; label may only remove a positive claim |
| Agent 3 D-2 / EXEC-1…4 (SUCCEEDED needs attempt + result + step- and attempt-correlated verdict) | partially present (engine persists verification per attempt); the pure classifier does not read a correlated verdict | add the execution record to the classifier and its tests |
| Agent 3 D-3 / C-3 (mutation policy must be in `trusted_verification`) | implemented (`write_verified`, `append_verified`) | none; V-AUTH-3b stays not adopted |
| Agent 3 D-4 / OBS-1…4 (conflicting verified observations of one subject) | **not implemented** | implement the per-subject producer or state "OBS-1 NOT IMPLEMENTED" |
| Agent 3 D-5 / GOAL-9 (goal needs an independent postcondition verdict; default `unknown`) | **not implemented**: goal completion derives from task completion | implement the postcondition producer (Issue #61 assigns this to Agent 6) |
| Agent 3 D-6 / MEM-5a…e (two slots per subject; inconclusive newest evidence suspends the claim) | not implemented as specified (C12 correction and quarantine exist) | reconcile with Agent 4 / Agent 24 probes |
| Agent 3 D-7 / DISPATCH-3…4 (absent spec is unknown, never safe) | to verify in `_recover_interrupted_steps` | fail closed when the capability is unregistered |
| Agent 3 D-8 / GOAL-6, GOAL-10 (no new task after a non-achieved verdict; persisted in-loop replan budget) | to verify; overlaps Agent 21's first-call terminality defect | close with Agent 21's probes |
| Agent 3 D-9 / IN-DOUBT-3 (an unsettled mutation cannot make an explicitly replay-safe action in doubt) | **conflicts**: this tree fences every mutation with a recorded attempt | narrow to non-explicitly-replay-safe work (Agent 1's C-7 is binding) and re-run R3-G06 / R22-C08 |
| Agent 22 (PR #57): error-shaped observations for any capability; `schema_keys.keys` non-empty list of non-empty strings; bounded 2xx `http_status_ok` rejecting bool-as-int; verification-failure audit events | error-shaped and empty-`schema_keys` fail closed; strict type validation and bool-as-int rejection not measured | port the isolated patch and run the 38-case matrix |
| Agent 29 (PR #59): child-import attestation, harness breakage is not an expected failure | **not present** | port the attestation (test-only) before any F-gate is treated as an ordinary pass |
| Agent 19 F07b: approval binds the complete ordered resource-role set; retarget rejected; every role shown | **not present** | implement after Agent 1's legacy-approval ruling |
| Agent 21: first-call terminality, authorization-denied goal blocker, cross-store consistency | not measured on the port tip | run the 64-probe matrix |
| Agent 30: external-state false successes A04/A16/A17, A08 replan bound, A12 planner after denial | not measured on the port tip | run after GOAL-9 |
| empty `UNFIXED_GATES` parameter set (issue-18 skip) | present: pytest reports one skip for an empty registry | make the empty registry an executed assertion (Agent 2 accounting; D-13 approval) |

**F-R4-05 — branch-name blocker (evidence level: observed).** Issue #61 and the coordinator's
PR #30 comment ask for a branch named `candidate/reliability-2026-12-05`. This session is
pinned to `arena/59278080-arion` and may not create or push any other branch. The candidate
lineage is therefore published as the **second parent** of a merge commit on
`arena/59278080-arion`; `d03f4b0` is reachable from the remote branch, and the named branch
must be created by the maintainer or Agent 1 at that exact SHA (see Integration).

**F-R4-06 — the F10 issue-18 gate was a false green on the canonical base and on the port
tip; fixed in `83f42ce` (evidence level: reproduced pre-fix, regression pass post-fix, local
suite pass).** Under a plain `pytest` run with `PYTHONPATH` unset, the crash child in
`scripts/audit_issue18_repro.py` could not import `arion` at all (it runs the harness as a
script, so `sys.path[0]` is `scripts/`), exited 1, and the probe returned
`{"reproduced": false, "child_returncode": 1, … "ModuleNotFoundError: No module named 'arion'"}`.
The ordinary gate `test_issue18_fixed_invariant[F10-crash-append]` asserts only
`not reproduced`, so it passed. Measured on `d03f4b0` (12 passed, exit 0) and on `c850715`.
The Round 3 statement that "all twelve issue-18 probes hold as ordinary regression tests" is
therefore corrected: it was true for the standalone run with `PYTHONPATH=.`, but under
pytest the F10 probe never executed the candidate's crash path.

`83f42ce` (test/harness only, no production code) closes it: the child records its actual
`arion.__file__`; the parent pins the child's import environment (repository root on
`PYTHONPATH`, `cwd` = repository), compares the attestation with its own tree and with the
harness tree, and raises when the attestation is missing, names another tree, or the child
did not reach the injected crash point; the issue-18 gate turns a raising probe into a
failure (Agent 29's round-2 hunk, adapted from `DEFECT_GATES` to `UNFIXED_GATES`); the W0–W9
and hard-exit children of `tests/test_f10_crash_recovery_verification.py` attest too;
`tests/test_f10_child_import_attestation.py` adds the intended-tree positive control with
`PYTHONPATH` unset, a standalone-script control, a foreign-tree negative control at probe and
gate level, and import-failure / missed-crash-point controls. Pre-fix: 5 of the 7 new
controls fail on `d03f4b0`. Post-fix on `83f42ce`: 60 passed + 1 skipped across the three
files; full suite 2794 passed, 3 skipped, 0 failed, 0 xfailed, exit 0. `pyproject.toml` now
sets `--strict-markers --strict-config` (Agent 29).

**F-R4-07 — dated correction.** `scripts/audit_issue18_repro.py` exits **1**, not 0, on the
candidate: its `main()` returns 1 when a case no longer reproduces the baseline defect. The
"exit 0" in the Round 4 evidence row belongs to `scripts/audit_issue18_controls.py`. Counts
are unchanged (0 of 12 reproduced; 10 of 10 controls rejected).

**F-R4-08 — attestation coverage is partial.** Only the F10 gates attest the child's tree.
`tests/test_mutation_crash_integrity.py`, `tests/test_scheduler_restart.py` with
`scripts/_scheduler_restart_worker.py`, `tests/test_multi_process_scheduler.py`,
`tests/test_reservation_*.py`, `tests/test_telemetry_restart.py`,
`tests/test_ceiling_cross_process.py` and `tests/test_cli_scheduler_watch.py` still pin the
child's `sys.path` without attesting what it imported. Agent 29's remaining test-only fixes
(SG-03 diagnostic messages, SG-04 stderr capture, vacuous `or True` assertions, specific
exception types) are not ported.

### Per-gate status on `51d3e91` (evidence level: local test run; not CI, not independently reviewed)

| gate | status | ordinary regression test(s) |
|---|---|---|
| R3-G01 | **HOLDS** | `tests/test_round3_coordination_gates.py::test_g01_skipped_required_step_is_not_a_completed_task` |
| R3-G02 | **HOLDS** | `…::test_g02_not_run_step_yields_no_capability_claim` |
| R3-G03 | **HOLDS** | `…::test_g03_error_text_is_not_authorization_evidence` |
| R3-G04 | **HOLDS** | `…::test_g04_skipped_required_work_reaches_a_terminal_goal_state` |
| R3-G05 | **HOLDS** | `…::test_g05_episode_denial_provenance_requires_a_denial_event` |
| R3-G06 | **HOLDS** | `…::test_g06_interrupted_step_is_not_replayed_without_an_explicit_retry_declaration` |
| R21-C03 | **HOLDS** | `tests/test_round21_outcome_truth.py::test_c03_optional_step_skipped_does_not_block_and_teaches_nothing` |
| R21-C05 | **HOLDS** | `…::test_c05_permission_belief_requires_an_authorization_decision` |
| R21-C07 | **HOLDS** | `…::test_c07_structural_verification_is_not_verified_success_memory_on`, `…_a_policy_that_checks_nothing_is_not_verified_success`, `…_memory_off` |
| R21-C11 (legacy episode) | **HOLDS** | `…::test_c11_legacy_poisoned_episode_yields_no_positive_guidance` |
| R21-C11 (poisoned belief) | **HOLDS** | `…::test_c11_poisoned_belief_is_not_active_and_cannot_verify_a_strategy` |
| R21-C12 | **HOLDS** | `…::test_c12_later_success_corrects_the_earlier_avoid` |
| R22-C08 | **HOLDS** | `tests/test_round22_false_success_loop.py::test_c08_concurrent_crash_in_flight_step_is_not_success[run_task]`, `[run_tasks]` |
| Issue #18 F01–F12 | **all 12 report the baseline behaviour unreachable** | `tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F01…F12]` |

13 of 13 gates hold. Agent 1's Round 3 plan predicted 12 of 13 with `R21-C11-poisoned` open
("a prediction, not a result"); on this candidate it passes. That single result should be
re-measured by an independent validator before it is relied on.

### What closes each gate (observed in code)

- **R3-G01 / R3-G02 / R21-C03** — `evaluate_completion` is the only completion predicate: a
  task is COMPLETED only when the plan declares required work and every REQUIRED step
  SUCCEEDED; optional steps never block and are never promoted; NOT_RUN steps produce no
  capability claim.
- **R3-G03 / R21-C05 / R3-G05** — DENIED only from a step-correlated `permission.denied` /
  `approval.denied` event; a permission belief requires an authorization decision; an
  execution failure yields an execution fact.
- **R3-G04** — skipped required work ⇒ goal durably BLOCKED with a `work_skipped` blocker; a
  later `run_goal` adds no task.
- **R3-G06 / R22-C08** — an interrupted step is re-dispatched only on an explicit replay
  declaration (`retry_safe ∧ idempotent ∧ effect-free`, `ActionSpec.replay_declared`) or when
  a mutating step provably never ran (no durable `mutation.attempted`, no journal row).
  Everything else is IN_DOUBT with a REQUIRED recovery record and a failed task. The dispatch
  record is persisted before the capability is invoked.
- **R21-C07** — a capability-declared `ok is False` fails closed before any shape check; a
  shape-only policy proves parsing, not outcome; HTTP 4xx/5xx fail; an unknown policy fails
  closed; a mutation passes only on `trusted_verification` or independent evidence.
- **R21-C11 / R21-C12** — positive guidance and beliefs require a verified SUCCEEDED step;
  a poisoned legacy episode or belief yields no positive guidance (`guard_beliefs`,
  `belief.retired`); a later verified success retires the earlier avoid in the active view
  while the episode/event history stays immutable.

### Fixed this session (all CONFIRMED by a pre-fix reproduction)

1. **CLI status crash (CONFIRMED).** `_print_task` looked up a four-label dict; five
   canonical statuses raised `KeyError`. Pre-fix: `repro_cli_status_keyerror.py` on the base
   `cli.py` → `KeyError('skipped')`, exit 1. Post-fix: exit 0, all nine statuses printed, an
   unknown label degrades to `?`. Regression test:
   `tests/test_cli.py::test_cli_status_prints_every_canonical_step_status`.
2. **Directory read-back refuted honest repository listings (CONFIRMED).** The engine's
   `_directory_readback` enumerated `.git` while the filesystem listing contract never does,
   so `run "summarize this repository"` failed step 0 with `verification.failed
   {'readback': 'mismatch'}`. After the fix the same CLI run reports goal `completed`, both
   steps `ok`. (`arion/capabilities/dirfs.py::has_git_metadata_component`.)
3. **FS-2 — a plan for other resources completed the goal (CONFIRMED).** Pre-fix on
   `8870e84`: `pytest --runxfail …::test_plan_for_another_resource_does_not_complete_the_goal`
   → `AssertionError: the goal's own resource was never read`, task `COMPLETED`, exit 1
   (`evidence/prefix_fs2_8870e84.log`). Post-fix: exit 0; the plan is refused at planning
   time, the task is not completed and no success knowledge is recorded. The last
   `_baseline_defect` marker is gone; gate mode is green (21 passed).
4. **Issue-18 gates F07/F08/F11/F12 (CONFIRMED as probe artefacts, not open defects).** With
   main's verbatim probes these four still xfailed because the probes read a result/file a
   fixed engine no longer produces. With PR #30's probe deltas re-applied (Round 3 step 0)
   all twelve probes report `reproduced: false`; the registry is split into `FIXED_GATES`
   (ordinary tests) and an empty `UNFIXED_GATES` (one "empty parameter set" skip).
5. **Round 21/22/3 gate conversion (CONFIRMED).** R21-C03, C05, C07×3, C11×2, C12; R22-C08;
   R3-G01/G02/G03/G06 were strict-xfail and XPASSed on the candidate. They are now ordinary
   tests with a gate → test-name registry; 63 passed.
6. **D2 reconciliation (DESIGN DECISION — needs the owner).** `c01b`, `c11`, `c12` of
   `tests/test_canonical_outcome_contract.py` were rewritten to the *alternative* branch of
   D2 (guidance may suppress an attempt at a goal-named resource, provided the skip is
   explicit with `substitution_refused` provenance, the task is reported not achieved, the
   goal is BLOCKED with `work_skipped`, nothing positive is learned, and a later verified
   success retires the avoid). The stricter K5 wording is not implemented. 32 passed.
7. **Duplicate `goal.work_skipped` in `EVENT_KINDS` (CONFIRMED).** Removed; 110 kinds, 110
   unique.

### Carried from PR #31 / discarded

| PR #31 change | decision |
|---|---|
| `_recover_interrupted_steps`: retry only on the explicit triple, refund one attempt, mark recovered | **carried** — the candidate emits `task.recovered` with `step_id` where #31 emits `step.recovered` (same semantics, different event name) |
| durable dispatch record before a non-retry-safe call | **carried** (`_persist_mutation_intent` before `_emit("mutation.attempted")` before `capability.execute`) |
| `_verify`: capability-declared `ok is False` fails closed first | **carried** (before `classify_verification`, as Agent 1's §2.4 requires) |
| `arion/state/outcome.py` (second outcome classifier) | **discarded** — absent from the candidate; `arion/state/outcomes.py` is the only classifier |
| `_finalize_task_outcome` | **discarded** — 0 occurrences in the candidate's engine, 4 in #31 |
| a10 `attempt_results` / `conflicted`; PR #29 memory hunks and `tests/test_false_success_regression.py` | **not ported** (per Agent 1's step 5) |

## Evidence

| run | command | result | log |
|---|---|---|---|
| **Round 4** rebase of PR #30 head onto `main` | `git rebase --onto origin/main 8e490ef` in a detached worktree | exit 0, no conflict, 1 commit dropped as already upstream; result `d03f4b0` | `evidence/step1_rebase_d03f4b0.log` |
| **Round 4** full suite, `d03f4b0` | `pytest -q -p no:cacheprovider -rxX tests` | 2651 passed, 3 skipped, 14 xfailed, **exit 0** | `evidence/step1_full_d03f4b0.log` |
| **Round 4** focused gates, `c850715` | `pytest -q -p no:cacheprovider -rxX` on the three gate modules, issue-18 and the F-fix set | 7 + 32 + 24 + 23(+1 skipped) + 346 passed, exit 0 | `evidence/port_focused_gates_c850715.log` |
| **Round 4** audit scripts, `c850715` | `PYTHONPATH=. python scripts/audit_issue18_{controls,repro}.py` | controls 10/10 rejected, exit 0; repro 0/12 reproduced, **exit 1** (the script returns 1 when a case no longer reproduces — see F-R4-07) | `evidence/port_audit_issue18_controls_c850715.log`, `evidence/port_audit_issue18_repro_c850715.log` |
| **Round 4** full suite, `c850715` | `pytest -q -p no:cacheprovider -rxX tests` | 2787 passed, 3 skipped, 0 failed, 0 xfailed, **exit 0** | `evidence/port_full_c850715.log` |
| **Round 4** skip accounting, `c850715` | `pytest -q -rs` on the three files that skip | live-provider env; symlink platform; empty `UNFIXED_GATES` | `evidence/port_skip_reasons_c850715.log` |
| **Round 4** tree identity | `git diff --name-status 3f8957a c850715` | only Agent 1's 10 report/evidence files (kept) | `evidence/port_tree_identity_3f8957a_vs_c850715.txt` |
| **Round 4** F10 gate on the canonical base (pre-fix) | `pytest tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant`, `PYTHONPATH` unset | 12 passed, exit 0 — while the child exits 1 with `ModuleNotFoundError` (false green) | `evidence/prefix_f10_base_d03f4b0_gate.log`, `evidence/prefix_f10_base_d03f4b0_probe.log` |
| **Round 4** attestation controls on `d03f4b0` (pre-fix) | `pytest tests/test_f10_child_import_attestation.py` copied onto the base | 5 of 7 failed, exit 1 | `evidence/prefix_f10_controls_on_d03f4b0.log` |
| **Round 4** attestation, `83f42ce` | `pytest tests/test_f10_child_import_attestation.py tests/test_issue18_audit_regressions.py tests/test_f10_crash_recovery_verification.py` | 60 passed, 1 skipped, exit 0 | `evidence/attestation_83f42ce_focused.log` |
| **Round 4** full suite, `83f42ce` | `pytest -q -p no:cacheprovider -rxX tests` | 2794 passed, 3 skipped, 0 failed, 0 xfailed, **exit 0** | `evidence/attestation_83f42ce_full.log` |
| full suite, `daf7ed1` | `pytest -q -p no:cacheprovider -rfE tests` | 2790 collected, **exit 0**, 3 skips | `evidence/full_daf7ed1.log` |
| full suite, `daf7ed1` (repeat, `-rs`) | `pytest -q -p no:cacheprovider -rs tests` | **exit 0**, 3 skips | `evidence/full_daf7ed1_rs.log` |
| full suite, `51d3e91` (run A, 3 other pytest processes on the same 2 cores) | `pytest -q -p no:cacheprovider -rs tests` | exit 1 — **one** failure: the flaky concurrency test below; the other 2789 passed | `evidence/full_51d3e91.log` |
| full suite, `51d3e91` (run B, isolated) | same | exit 1 — the same single test | `evidence/full_51d3e91_clean.log` |
| full suite, `51d3e91` (run C, isolated, `_lock_is_active` probe plugin) | same | **exit 0**, no swallowed lock-store read errors | `evidence/full_51d3e91_probe.log` |
| canonical contract | `pytest tests/test_canonical_outcome_contract.py` | 3 failed (c01b, c11, c12) after the D6 revert → rewritten → 32 passed | `evidence/t_canon.log` (passing run; the failing output was overwritten) |
| round 21/22/3 gates | `pytest tests/test_round21_outcome_truth.py tests/test_round22_false_success_loop.py tests/test_round3_coordination_gates.py` | 63 passed | `evidence/t_r21r22r3.log` |
| false-success end to end | `pytest tests/test_false_success_end_to_end.py` | 21 passed | `evidence/t_fs2.log` |
| false-success gate mode | `pytest --runxfail tests/test_false_success_end_to_end.py` | 21 passed | `evidence/t_fs2_gate.log` |
| issue-18 audit | `pytest tests/test_issue18_audit_regressions.py` | 23 passed, 1 skipped (empty `UNFIXED_GATES`) | `evidence/t_i18.log` |
| model-planner files | 12 files using `RealModelPlanner` | 181 passed | `evidence/t_model.log` |
| F02 coverage + end to end | `pytest tests/test_f02_goal_plan_coverage.py tests/test_false_success_end_to_end.py` | 62 passed | `evidence/t_fs2.log` |
| pre-fix FS-2 | worktree `8870e84`, `--runxfail`, one test | exit 1, goal COMPLETED with `other.txt` read | `evidence/prefix_fs2_8870e84.log` |
| pre-fix CLI printer | worktree `51d3e91` + base `cli.py` | `KeyError('skipped')`, exit 1 | `evidence/prefix_cli_keyerror.log` |
| lock-wait slot race, deterministic | `evidence/probe_lockwait_slot_race.py` on base `8e490ef` and on `51d3e91` | both fail at `tests/test_concurrency_model.py:722` | `evidence/probe_lockwait_base.log`, `evidence/probe_lockwait_candidate.log` |
| flaky test under load | 60 consecutive runs, 6 CPU hogs, `_lock_is_active` instrumented | 0 failures, 0 read errors | `evidence/probe_flaky_concurrency_test.py` |

Skips in the full suite: live-provider smoke test (no `ARION_LLM_BASE_URL`), symlink test
(platform), empty `UNFIXED_GATES` parameter set.

**How the Round 3 rows relate to the port tip.** The Round 3 rows name commits that no longer
exist as objects. They were measured on the working tree that is now `3f8957a`, and
`git diff --name-status 3f8957a c850715` shows that the port tip differs from that tree only
by Agent 1's ten report/evidence files, so the same `arion/`, `scripts/` and `tests/` bytes
were exercised. The Round 4 rows are fresh runs on the port tip. Environment for the Round 4
runs: git 2.39.5, CPython 3.11.2, pytest 9.2.0 in a throw-away venv, Linux 6.1, 2 CPUs; no
GitHub Actions run exists on any SHA.

### Flaky test — root cause CONFIRMED, pre-existing, not a false-success risk

`tests/test_concurrency_model.py::test_crash_mid_flight_restart_resumes_without_duplicate`
failed in 2 of 3 full-suite runs on `51d3e91` (and once in an earlier session); it passed in
every other run, including 60 consecutive runs under artificial CPU load. The event logs of
both failing runs show the same sequence, and a deterministic probe reproduces it on the
**base `8e490ef` exactly as on the candidate**:

1. step1 (`b.txt`, held by a foreign owner) queues and persists its wait twice; the test's
   sleeper raises on the second back-off — the simulated crash.
2. step0 (`a.txt`, held by nobody) then acquires its own lock successfully. On success the
   engine clears the **single, task-level** `lock_wait` slot and the goal's
   `lock_contention` blocker unconditionally — although both now describe step1's wait for
   `b.txt`. step0's own task save persists the erasure.
3. The test asserts `task.lock_wait["resource"] == "b.txt"` and fails.

The run's outcome is correct in every case: each write happens exactly once, nothing is
duplicated, nothing is reported as success. What is lost is step1's durable wait budget
(deadline / attempts / next_retry), which the code's own comment says must "survive
restarts without resetting the retry budget". The FIFO waiter row in the store is
unaffected.

**Why it was not changed here.** A one-line guard (clear the slot only for the acquiring
step) was implemented and tested; it fixes the assertion but exposes the other half of the
single-slot design: with `task.lock_wait` set and the goal blocker erased, `run_goal`
evaluates `await_lock`, `recheck_blockers` finds no blocker to resolve, and the waiting
step is **never resumed** (goal stays ACTIVE, step PENDING). The unguarded code avoids that
dead end only by erasing the metadata. A correct fix therefore has to make the slot *and*
the goal blocker step-aware together (success, timeout and cancel paths) and is a
coordination-design change outside the assigned gates; the guard was reverted rather than
shipped as a partial fix that trades durability for liveness. Neither `_lock_is_active`
(fail-closed) nor any fencing was weakened. Evidence:
`evidence/probe_lockwait_slot_race.py` (deterministic, fails on base and candidate),
`evidence/full_51d3e91.log`, `evidence/full_51d3e91_clean.log`.

## Risk

| # | residual risk | severity | note |
|---|---|---|---|
| R1 | D1/D2/D4/D5 never answered; D2's alternative branch is implemented | high (semantic) | a goal-named resource can be skipped by stored `avoid` guidance; it is explicit, blocking and correctable, but it is not "guidance is advice" |
| R2 | named-resource coverage is a necessary condition only | medium | conservative naming (known extension, explicit root, directory token); negated names excluded; a plan containing an action that declares no resource of that kind is left undecided; a directory listing of a containing directory counts as acting on the named path |
| R3 | `task.lock_wait` and the goal's `lock_contention` blocker are single-valued while several steps of one task can wait concurrently; a sibling step's successful acquisition erases another step's durable wait budget | low | confirmed on base and candidate; loses a retry budget (never a duplicate effect, never a false success); a partial guard trades it for a liveness dead end, so it needs a coordinated fix (see "Flaky test") |
| R4 | `dirfs.publish_replace` inode reuse | unknown | not addressed on this candidate |
| R5 | Agent 3's P4 (a lower-confidence correction vs the store's "strictly higher confidence supersedes") | medium | to verify with Agent 3 |
| R6 | decisions still open: denial/unverifiable labels, registry default vs proposer, goal `active` after success, re-executed read `UNVERIFIABLE` vs `succeeded`, second COMPLETED task, partial completion FAILED, open `mutation.requires_recovery` blocks completion | medium | behaviour is deterministic and tested, but not owner-approved |
| R7 | no CI, no independent review | high (process) | all evidence is local |
| R8 | the canonical branch name `candidate/reliability-2026-12-05` does not exist on the remote; the candidate lineage is published as the second parent of a merge on `arena/59278080-arion` | medium (process) | the SHA `d03f4b0` is published and reachable; the named branch must be created by the maintainer or Agent 1 at that SHA |
| R9 | the ported classifier conflicts with Agent 3's normative contract on D-1 (persisted label is a cache) and D-9 (explicitly replay-safe mutations), and GOAL-9 / OBS-1 are not implemented | high (semantic) | the port came from Agent 3's Round 3 implementation `f10fda7`, not from the Round 4 contract `e8aefe4`; see F-R4-04 |
| R10 | child-import attestation covers the F10 gates only (`83f42ce`); the other subprocess gates still pin `sys.path` without attesting what the child imported | medium (process) | F-R4-06, F-R4-08; Issue #61 exit criterion 4 names F10 |
| R12 | `--strict-markers --strict-config` (Agent 29) will fail collection of any future test file that uses an unregistered marker | low | intended fail-closed behaviour; collection is clean on `83f42ce` |
| R11 | the empty `UNFIXED_GATES` registry is reported by pytest as one skip | medium (accounting) | harness artefact, not a product skip, but Issue #61 rule 6 says a skip is not a pass |

## Recommended action

Round 4 queue, in this order (each item is one or more commits on the candidate lineage, each
with its own ordinary regression test; no item may be reported as PASS before it runs on the
candidate SHA):

1. **Create the named branch at the published SHA.** A maintainer or Agent 1 runs
   `git fetch origin arena/59278080-arion && git push origin <candidate tip>:refs/heads/candidate/reliability-2026-12-05`
   (or creates it at `d03f4b0` and cherry-picks `e11dd19`, `c850715` and the docs commits).
   This session cannot create or push that branch (F-R4-05).
2. **DONE for F10 — `83f42ce`:** Agent 29's child-import attestation is ported (F-R4-06).
   **Still open:** extend the attestation to the remaining subprocess gates (F-R4-08) and
   port Agent 29's SG-03/SG-04 and vacuous-assertion fixes after Agent 1's D-13 sign-off.
3. **Reconcile the classifier with Agent 3's normative contract** (`e8aefe4`): D-1, D-2,
   D-9, then D-7 and D-8; keep C-3 (V-AUTH-3b not adopted). Re-run R3-G06, R22-C08, R21-C07
   and the contract tests after each change.
4. **Implement GOAL-9 and OBS-1** (Issue #61 assigns both to Agent 6): an independent
   goal-postcondition producer whose default is `unknown`, and per-subject conflict
   detection that demotes only the steps taking part in the conflict.
5. **Port Agent 22's verification hardening** (PR #57) and run the 38-case matrix on the
   candidate.
6. **Implement F07b** (approval binds the complete ordered resource-role set; retarget
   rejected for required and optional steps; every role shown to the operator) once Agent 1
   rules on legacy primary-only approvals.
7. **Close Agent 21's first-call terminality / denial-blocker defects** and run the 64-probe
   matrix; then Agent 30's external-state probes.
8. **Empty-parameter accounting**: make an empty `UNFIXED_GATES` registry an executed
   assertion instead of a skip (Agent 2 owns the accounting; D-13 approval required before
   the shared gate module is edited).
9. **Answer D2 (and D1/D4/D5).** If the stricter K5 wording is chosen, `c01b`/`c11`/`c12` and
   `arion/memory/guidance.py` must change together; the current tests pin the alternative.
10. **Lock-wait slot (R3)** as its own work item: make `task.lock_wait` and the goal's
    `lock_contention` blocker step-aware **together** on the success, timeout and cancel
    paths, with `evidence/probe_lockwait_slot_race.py` as its regression test. Do not ship
    the one-line guard alone (it dead-ends `await_lock`), and do not relax the fail-closed
    `_lock_is_active` branch.
11. Only then: Agent 27's CI lane, the maintainer's `.github/workflows/ci.yml`, a real
    Actions run on the exact SHA, independent validation and Agent 28's verdict. No merge,
    no release.

## Integration (overlap list for Agent 1)

### Candidate lineage as published (2026-12-05)

```
main 77dad38 ── … ── d03f4b0   canonical base: PR #30 head 97d94d2 rebased onto main (Appendix E step 1)
                        │
                        ├── e11dd19   Agent 6 round-3 production + tests (tree-level transplant)
                        ├── c850715   Agent 6 report, evidence, dated corrections
                        └── docs/evidence commits (this addendum)
arena/59278080-arion:  8e490ef ── 3f8957a ── merge ── …      (the candidate lineage is the merge's second parent)
```

- Exact canonical base SHA: `d03f4b02d8dc68efe589f5f86d23d4f84091a235`
  (tree `22121b00ed3ad173716c789ac7ab2dfbba47abb5`, `arion/` `906776843295cac07afa3b498dbe8af851086911`).
- Port tip: `c850715082d3618c7617669718ac785f4dec2401` plus docs-only commits
  (tree `4551aad4e73cf8b0d2bde22666c7010e74f8989c`, `arion/` `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709`,
  `tests/` `0beec2e541e033db6f017fdeac4df0209ce34954`).
- **Branch-name blocker.** The session may push only `arena/59278080-arion`. The candidate
  lineage is therefore recorded as the second parent of a merge commit on that branch; the
  merge tree equals the candidate tip tree. Creating
  `candidate/reliability-2026-12-05` at these SHAs is a maintainer/Agent 1 action.
- Agent 1's report and evidence files that live on the canonical base are carried
  unchanged; none of them was edited or deleted.

### Overlap list

| path | other owner / rule | my change | risk |
|---|---|---|---|
| `arion/interfaces/cli.py` | Agent 8 — read-only audit during the port | +18/−1: module-level `_STEP_MARKS` + `.get(..., "?")` | low; one hunk |
| `arion/state/store.py` | Agent 8 | +190: `mutation_intents` table + 4 methods | medium if Agent 8 rewrites the store |
| `arion/observability/events.py` | Agent 8 | +6: `goal.work_skipped`, `belief.retired` | low |
| `tests/test_issue18_audit_regressions.py`, `scripts/audit_issue18_{controls,repro}.py` | Agent 2 is report-only; Round 3 step 0 assigns the rebase to Agent 6 | PR #30's deltas applied on main's versions | do not apply twice |
| `arion/memory/guidance.py`, `arion/memory/reflector.py` | PR #29 (Agent 11) wants these dropped; Agent 4 is report-only | edited | merge order must follow Agent 1's plan (drop #29's memory hunks) |
| `arion/memory/promotion.py`, `arion/state/outcomes.py` | Agent 3 is the semantic reference | ported from `f10fda7` | Agent 3 review needed |
| `docs/agent_reports/**`, `docs/adr/ADR-064-…`, 27 test files | carried verbatim from `origin/pr30` | none of my authorship | take from PR #30 or from here — identical |
| `tests/test_concurrency_model.py` | base test | flaky under load (see above) | pre-existing |

## Limitations

- **Branch-name blocker.** This session may push only `arena/59278080-arion`; it may not
  create or push `candidate/reliability-2026-12-05`. The candidate lineage is published as
  the second parent of a merge on the session branch, so the exact SHA exists on the remote
  but the named branch does not. No force-push, no history rewrite, no merge into `main` or
  into the coordination branch, no branch-protection or permission change.
- No CI run; no independent review; all results are local test runs on a 2-core sandbox.
  Issue #32 commenting is attempted and the exact permission error, if any, is recorded in
  the PR conversation and in the registry entry.
- The Round 3 full suite on the pre-reset candidate was green in 1 of 3 runs; the other 2
  failed only on the pre-existing flaky concurrency test (root cause confirmed above,
  reproduced on the base). The Round 4 run on the port tip was green.
- The round-3 commit history is lost; the port is a tree-level transplant in two commits
  instead of one commit per gate id (Appendix E step 7's granularity cannot be
  reconstructed from the surviving tree).
- The partial lock-wait guard was implemented, tested and reverted; it is not in the
  candidate.
- `origin/main` is an orphan; the base and `main` cannot be compared with a merge-base.
- D1/D2/D4/D5 and the R6 list remain unanswered; the Agent 3 Round 4 contract items in
  F-R4-04 are open.

## Verdict

**HOLD — candidate base published, port transplanted, F10 attestation landed, not
release-ready.** Appendix E step 1 is complete and matches Agent 1's acceptance (`d03f4b0`;
2651 passed, 3 skipped, 14 xfailed, exit 0). The Agent 6 round-3 work is transplanted onto it
(`e11dd19`, `c850715`; 2787 passed, 3 skipped, exit 0) and the F10 child-import attestation
is in `83f42ce` (2794 passed, 3 skipped, 0 failed, 0 xfailed, exit 0; 13 of 13 named gates
ordinary passing; the F10 gate now actually executes the crash child under pytest —
F-R4-06). This is **not** a PASS verdict and **not** CI: the named canonical branch does not
exist on the remote (F-R4-05), the classifier conflicts with Agent 3's normative contract on
D-1 and D-9 and lacks GOAL-9 and OBS-1 (R9, F-R4-04), the attestation does not yet cover the
other subprocess gates (R10, F-R4-08), the empty-parameter skip is unresolved (R11), and no
GitHub Actions run, independent validation or Agent 28 verdict exists. The Round 3 verdict
for the pre-reset candidate remains **PORT PATCH** with the conditions listed under
Recommended action.
