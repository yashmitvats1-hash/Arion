# Fresh-04 — follow-on report: goal/task/episode/event consistency matrix

- **Fresh-Agent ID:** Fresh-04 (registered, Issue #77 §2 → PR #70)
- **Assignment:** Issue #77 §4 Fresh-04 (PR #70 comment 2026-12-06): uniquely owned black-box test matrix for
  required/optional declarations × outcomes × modes; cross-store consistency; coordinate with Agents 21/3/30.
- **Report branch:** `arena/45eee1b0-arion` (session-assigned; updates PR #70, kept open and unmerged)
- **Report commit:** published in the PR description / PR conversation comment (a commit cannot embed its own SHA)
- **Production code changed:** **none.** `git diff main -- arion/ tests/` is empty; `arion/` tree
  `86d8375181a48b37d31b2167cd1058ca0ef905b8` equals `main`'s. All new files are under my uniquely owned
  report/evidence namespace.

## 1. Tested source and environment

| Field | Value |
|---|---|
| Tested source SHA | `77dad38ed05e4992a471f86c205a626e96ab81a0` (= `main`; my branch's `arion/` tree is byte-identical) |
| `arion/` tree | `86d8375181a48b37d31b2167cd1058ca0ef905b8` (identical on `main` and my branch) |
| Label (Issue #77 rule 5) | **baseline / interim / non-canonical** — no canonical candidate ref exists |
| Environment | Linux x86_64, CPython 3.11.2, pytest 9.2.0, editable install in fresh `.venv`; `arion.__file__` = `/home/user/Arion/arion/__init__.py` (attested by `test_f04_00_source_attestation`, `F04_EXPECTED_ROOT` enforced) |
| Command | `.venv/bin/python -m pytest docs/coordination/agent-evidence/fresh-agent-04/matrix/fresh04_consistency_matrix.py -v` (via `matrix/run.sh`) |
| Run time (UTC) | 2026-12-06T05:17:02Z |
| Result | **32 collected → 11 passed, 2 failed, 19 skipped, exit code 1** |
| CI | **NOT CI.** `gh api actions/workflows`/`runs` = 0/0 at 2026-12-06. Local sandbox evidence only. |

Evidence: `docs/coordination/agent-evidence/fresh-agent-04/matrix/` — `baseline-main-77dad38-log.txt`,
`baseline-main-77dad38-results.json` (machine-readable per-case observations/checks/verdicts), `node-ids.txt`
(32 exact pytest node IDs), `README.md` (scope/overlap/design), `run.sh` (pinned runner);
`../baseline-seam-probe-2026-12-06.txt` (driver-grounding seam probe).

## 2. Files/paths inspected

`arion/state/models.py` (PlanStep/Task/Goal), `arion/state/outcomes.py` + `arion/state/models.py` on PR #62 head
`5c505a413de867d485a53ad8d66da5bd097cb9c2` (candidate `step_is_required`/`evaluate_completion` semantics, read
only), `arion/orchestration/engine.py` (`run_task`/`run_goal`/`execute_goal`/`_handle_approval`),
`arion/orchestration/authz.py` (ApprovalHandler protocol, ResourcePolicy), `arion/memory/lifecycle.py` +
`arion/memory/models.py` (episode mapping/fields), `arion/bootstrap.py` (`build_engine`),
`tests/test_capability_boundary_transit.py` (driving pattern, read only). Issues #77/#64/#45/#61; PRs
#70/#62/#63/#44/#41/#40 (Agent 21/15/24 surfaces, read only).

## 3. Coordination and overlap boundary

Scope note published in `matrix/README.md` §1: I do not duplicate Agent 21's 64-probe matrix, Agent 15's
truth table, Agent 3's decision tables, or Agent 30's external-state oracle. My unique additions:
malformed/conflicting declaration values at construction + persistence boundaries, restart-separated
repetitions, per-combination memory-promotion checks, and a machine-readable case registry. Cases whose
verdict belongs to Agent 3's tables (optional+denial, optional+approval, conflict precedence) assert only
internal consistency + explicit representation and are recorded as INCONCLUSIVE/review, never as passes.

## 4. Per-case verdicts (baseline `main@77dad38`, non-canonical)

Node-ID prefix: `docs/coordination/agent-evidence/fresh-agent-04/matrix/fresh04_consistency_matrix.py::`

| Case (node suffix) | Verdict | Detail |
|---|---|---|
| `test_f04_00_source_attestation` | PASS | arion at `/home/user/Arion/arion/__init__.py`, expected root enforced |
| `test_f04_decl_surface[D1..D5, D7..D10]` (9 nodes) | **NOT RUN** | `PlanStep` on this tree rejects `required=`/`optional=` entirely (TypeError) and `arion.state.outcomes` is absent — the tree cannot express optionality. Skips are NOT counted as passes. |
| `test_f04_decl_legacy_absent_is_required` (D6) | PASS | behavioral check: an unflagged step's failure blocks completion → legacy-absent defaults to required |
| `test_f04_decl_roundtrip` (D11) | **NOT RUN** | flag surface absent |
| `test_f04_outcome_case[C01-required-success]` | PASS | **positive control**: I1–I5 + effect-present |
| `test_f04_outcome_case[C02-required-execfail]` | PASS | task=failed, episode=failed agree; failed step not promoted |
| `test_f04_outcome_case[C03-required-verifyfail]` | PASS | `verification.failed` events preserved; stores agree |
| `test_f04_outcome_case[C04-required-denial]` | PASS | **negative+positive controls**: denied write absent; denial correlated to `step_1`; read succeeded; episode=denied |
| `test_f04_outcome_case[C05-required-approval-pending]` | PASS | task=awaiting_approval; no terminal event; no episode for non-terminal |
| `test_f04_outcome_case[C06-required-skip]` | **FAIL** | **Finding F04-B1 (E1):** guidance-skipped step (legacy → required) did not block completion — task=**completed**, episode=completed with `plan_summary=[succeeded, skipped]`. Diverges from Issue #45 "required skipped work must reach an immediate durable non-success goal state". Flagged for Agent 3/21 confirmation of guidance-skip semantics. |
| `test_f04_outcome_case[C07..C15]` (9 nodes) | **NOT RUN** | all require the required/optional declaration surface (absent at baseline) |
| `test_f04_M2_run_goal_bounded_repetition` | **FAIL** | **Finding F04-B2 (E5):** 3× `run_goal` after required failure minted failed tasks **[1, 2, 3]** and the goal stayed `active` with **no blocker**. Reproduces the coordinator-documented terminality defect (2026-12-05 directive item 2) independently at baseline. |
| `test_f04_M3_run_goal_success_repeat_idempotent` | PASS | **positive control**: repeat after success creates no new tasks |
| `test_f04_M4_terminal_task_no_resurrection` | PASS | terminal task re-run leaves row/tasks unchanged (ADR-040) |
| `test_f04_M5_restart_separated_awaiting` | PASS | awaiting survives restart; resume emits `task.resumed`, **no duplicate `approval.requested`**; still no episode (I8) |
| `test_f04_M6_run_task_run_goal_agreement` | PASS | both entry points agree on non-success |

Totals: **11 PASS · 2 FAIL · 19 NOT RUN (surface absent) · 0 INCONCLUSIVE** (D5 is inside the NOT RUN set here).
Historical `task=failed` / `episode=completed` contradiction (Agent 15): **NOT REPRODUCED** at baseline —
I3 agreement held in every executed case.

## 5. Positive and negative controls

- Positive: C01 (legitimate read completes, effect present), M3 (success repeat idempotent), C05/M5
  (approval path pauses correctly and safely).
- Negative: C04 (denied write leaves no `out.txt`; denial event correlated to the exact step; read side of the
  same task succeeded — the two questions stay separable), M4 (no resurrection), C02/C03 (failed work is never
  promoted to `verification.passed`).

## 6. Known limitations and blockers

1. **Candidate-specific validation NOT RUN — blocked by missing canonical ref.** Re-checked 2026-12-06:
   61 remote heads, no `candidate|reliability` match; PR #63 head unchanged. Per Issue #77 §5 the full matrix
   (32 nodes) is candidate-ready; the only command change for the canonical run is
   `F04_REF_LABEL=candidate-<sha> F04_EXPECTED_ROOT=<candidate checkout> ./run.sh`. I will not invent a SHA.
2. 19/32 cases cannot execute on `main` (declaration surface absent) — reported as NOT RUN, never as passes.
3. The matrix lives in my evidence namespace, not `tests/` (Issue #77 §6 PR-path rule); it is not collected by
   the shared suite. Move on request.
4. Verdicts for C11/C12/C13/C15 task-level outcomes are deferred to Agent 3's decision tables (recorded only).
5. Local sandbox evidence only; not independently reproduced by another agent yet; not CI.

## 7. Confirmation

No production code, shared tests, shared fixtures/conftest, CI workflows, `.github/**`, ADRs, branch
protection, or another agent's branch/files were modified. All claims above are pinned to
`77dad38ed05e4992a471f86c205a626e96ab81a0` and my report/evidence commits on `arena/45eee1b0-arion`; nothing is
called CI; skips are not passes; the two FAILs are recorded findings, not fixes.
