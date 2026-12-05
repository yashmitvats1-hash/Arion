# Agent 6 — port queue for the canonical branch

Prepared while waiting for Agent 1's canonical branch/SHA. This is the exact,
file-level list of what I will do on the canonical branch, so Agent 1 can
sequence it and Agent 26 can check the conflict matrix against it.

Source candidate: `arena/37d122c8-arion` @ `4346f1f` (PR #31).
Target base (per issue #45): PR #30 @ `97d94d2` rebased onto current `main`
`77dad38`, with `main`'s versions of the three conflicting audit assets
preserved.

## 1. Carry verbatim (compatible, self-contained)

| Change | Files | Why it is portable |
| --- | --- | --- |
| Durable dispatch record before a non-retry-safe effect | `arion/orchestration/engine.py` (`_execute_attempts`) | Writes the step's RUNNING state durably before invoking the capability and fails closed if that write fails. Does not depend on my outcome module. |
| Interrupted-step recovery | `arion/orchestration/engine.py` (`_recover_interrupted_steps`), `arion/observability/events.py` (`step.recovered`) | Resolves durably RUNNING steps by declared action semantics only. PR #30's journal is a superset; if kept, this becomes the *fallback* when no journal row exists. |
| Retry-attempt refund on interrupted retry | same function | A crash must not consume the retry budget of a retry-safe action. |
| Crash-child import fix | `scripts/audit_issue18_repro.py` | The F10 child lacked the repo root on `sys.path` and the harness read `ModuleNotFoundError` as "did not reproduce". `main`'s copy lacks this fix. |
| F03/F04/F10 gates converted from strict xfail to ordinary tests | `tests/test_issue18_audit_regressions.py` | `main`'s copy still marks them xfail. |
| Legacy-memory revalidation as *input to re-derivation* | `arion/memory/guidance.py` (`has_positive_success_evidence`) | Pure predicate over an episode's own plan; no dependence on my outcome module. Must be reconciled with Agent 3's promotion module rather than duplicated. |
| Regression suites | `tests/test_r22_c08_interrupted_steps.py`, `tests/test_memory_legacy_revalidation.py`, `tests/test_r3_g04_goal_terminal_on_refused_work.py` | Ordinary tests, no coupling to my classifiers except `task_outcome` imports, which are re-pointed in §2. |

## 2. Re-express in Agent 3's vocabulary (do NOT copy my module)

| Behaviour | Where it lives in PR #31 | Canonical form |
| --- | --- | --- |
| Denial only from step-correlated `permission.denied` / `approval.denied` / `goal.approval.denied` evidence (R3-G03) | `arion/state/outcome.py:denial_evidence`, `step_outcome(step, denied=...)` | Agent 3's `StepOutcome`/achievement predicate plus an event-correlation helper. The *behaviour* is the deliverable: wording can never yield DENIED; a step-scoped event is required. |
| Canonical task verdict + precedence | `arion/state/outcome.py` | Agent 3's contract module. |
| Memory-promotion gate | scattered in `guidance.py` | Agent 3's `promotion.py`. |
| Refused-work goal blocking (R3-G04) | `engine._block_on_refused_required_work` | Same behaviour, but the blocker vocabulary must match PR #30's `work_skipped` rule — Agent 1 decides which name survives. |

`arion/state/outcome.py` itself is **dropped** per issue #45. Its test call
sites (`tests/test_outcome_truth_round2_2.py`, `tests/test_redteam_outcome_chains.py`)
must be re-pointed to the canonical module, or the suites carried as
behaviour-equivalent replacements.

## 3. Drop entirely (never ported)

* `arion/identity/**`, `arion/initiative/**`, their tests, docs and ADR-064/065
  drafts (Agent 7 / Agent 9 scope, explicitly out of the reliability candidate).
* Any permissive `ActionSpec` retry/idempotency defaults.
* PR #29's memory hunks and its duplicate `tests/test_false_success_regression.py`.
* My `ARION_ROUND_3_MASTER_STATUS.md` ownership table, which Agent 1 supersedes.

## 4. Still to implement on the canonical branch (not yet done anywhere)

1. Task / goal / event / memory agreement on one terminal state (the previously
   observed `task=failed` + `episode=completed` contradiction) — Agents 15/21
   report, Agent 3 defines, I implement.
2. Optional-failed-step semantics: optional failure must not erase verified
   required success, and must not fabricate success either.
3. Poisoned-belief correction across batches and restarts (C12/C13/C14), on top
   of Agent 3's promotion contract.
4. Whatever PR #30's `work_skipped` rule demands that my G04 blocker does not
   already cover.
5. F11 empty-parameter / silent-skip concern (Agent 2) if it resolves to a
   production defect rather than a test gap.

## 5. Acceptance for my port

* Every carried behaviour has an ordinary test that fails on the pre-port
  baseline and passes after, with a positive control.
* Probes for G03/G04/F10 prove the target path executed (child import, crash
  marker, exit codes recorded).
* Full suite + the twelve issue-#18 gates + PR #30's regression set on the
  exact canonical SHA, with logs committed under
  `docs/coordination/agent-evidence/agent-06/`.
* No claim of CI or release readiness until Agent 27's workflow runs on that
  SHA and Agent 28 issues a verdict.
