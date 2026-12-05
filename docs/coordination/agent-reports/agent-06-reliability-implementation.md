# Agent 6 — sole reliability implementation owner

## Identity

| Field | Value |
| --- | --- |
| Agent | 6 (sole production reliability implementation owner) |
| Date/time | 2026-12-03 (sandbox clock; work orders dated 2026-12-05) |
| Branch | `arena/37d122c8-arion` (PR #31, draft) |
| HEAD inspected at start | `baa315b885c34e282ea4e8e450498d5459d59db6` |
| HEAD after this round's work | `38c8e53` |
| Base | `origin/main` = `77dad38ed05e4992a471f86c205a626e96ab81a0` (unchanged) |
| Work-order branch inspected | `coordination/30-agent-work-orders-2026-12-05` @ `621d3e6` |
| Environment | CPython 3.11.2, pytest 9.2.0, Linux sandbox |

Live refresh at start: `origin/main` still `77dad38`; PR #30 head `0b00b32`
(work order pins `3309d2c` — **moved**), PR #29 head `39ade73`, PR #31 head
`baa315b`. No GitHub Actions runs exist for any of them (`gh run list` empty),
so **no CI evidence exists** for any SHA quoted here.

## Mission and scope

Own the single production reliability candidate. Close, at minimum, R3-G03,
R3-G04, R3-G06/R22-C08, R21-C07, R21-C11, R21-C12, and the required/optional
truth semantics (R3-G01/G02/G05, R21-C03/C05), each with a permanent ordinary
regression test, reproduced before the fix.

## Files inspected

* `arion/state/outcome.py` — `step_outcome`, `task_outcome`, `is_denial`,
  `is_in_doubt`, `unsatisfied_required`, `describe_unsatisfied`.
* `arion/memory/lifecycle.py` — `build_episode_from_task`,
  `episode_outcome_for`, `_category_for`.
* `arion/orchestration/engine.py` — `_finalize_task_outcome`, `_verify`,
  `_execute_attempts`, `_recover_interrupted_steps`, `_run_goal_owned`,
  `_block_on_open_recovery`, `_block_on_missing_capability`, `_record_memory`.
* `arion/cognition/goals.py` — `recheck_blockers`, `set_blocked`.
* `arion/state/intents.py`, `arion/capabilities/*` — read only, as PR #30
  material (see Integration).
* Work orders, PR #30 and PR #29 file lists and memory hunks (read-only).

## Method

`python3 -m pytest` at repo root (plain, because `addopts = "-q"`), probe
scripts run with an explicit `PYTHONPATH` (a child/subprocess without it dies
on import — the exact false-green trap the packet warns about), git worktree at
the baseline SHA for before/after comparison, `gh pr diff` for other branches.

## Findings

### F1 — CONFIRMED and FIXED: denial manufactured from error wording (R3-G03)

Baseline `baa315b`, probe `scripts/probe_r3_g03_denial_provenance.py`
(`PYTHONPATH=/tmp/wt-baa315b python3 scripts/probe_...py`, exit code **1**):

```json
{"authoritative_denial_events": [], "canonical_task_outcome": "denied",
 "episode_outcome": "denied", "failure_categories": ["authorization"],
 "verification_denied_steps": [0]}
```

A capability raising `CapabilityError("permission denied: …")` became a
*denial* with a durable `avoid`/`defer` belief, with no authorization event of
any kind. Fixed at `38c8e53`: same probe, exit code **0**,
`canonical_task_outcome=failed`, `episode_outcome=failed`, `denied=[]`,
`failure_categories=["execution"]`.

### F2 — CONFIRMED and FIXED: refused required work created endless failed tasks (R3-G04)

Baseline `baa315b`: a goal whose required read was refused stayed `active`;
5 `run_goal` calls produced **5 failed tasks** (probe output in this report's
commit message and in the test). Fixed: the first DENIED or SKIPPED-required
task blocks the goal durably (`authorization_denied` /
`required_work_not_executed`); 5 calls now produce **1 task** and a stable
`blocked` goal, which survives restart.

### F3 — CONFIRMED and FIXED earlier on this branch: hard-crash duplicate mutation (R3-G06 / R22-C08 / issue #18 F10)

Reproduced at `77dad38`: crash inside `filesystem.append` → `BASEA`, restart →
`BASEAA`, goal `completed`, 2 attempts, 0 recovery records. Fixed at `5374eb9`:
`BASEA`, task `failed`, 1 attempt, 1 recovery record, goal `blocked`. The
durable dispatch record is written **before** a non-retry-safe effect; recovery
returns steps to `PENDING` only when the action declares
retry-safe **and** idempotent **and** no side effect, otherwise fences IN_DOUBT.

### F4 — CONFIRMED (harness defect, fixed): the F10 gate was XPASSing for the wrong reason

The crash child was launched without the repo root on `sys.path` and died with
`ModuleNotFoundError`; the harness read `returncode != 86` as "not reproduced".
A strict xfail therefore passed without ever executing the crash. Fixed by
passing an explicit `PYTHONPATH`; only then did the defect reproduce and get
fixed.

### F5 — CONFIRMED and FIXED earlier: legacy episodes laundered poisoning (R21-C11)

`has_positive_success_evidence` re-derives positive evidence for pre-2.2
episodes from their own recorded plan; ambiguous history yields no `prefer`.

### F6 — VERIFIED UNCHANGED: unknown verification policy fails closed, HTTP status is authoritative (R21-C07)

`_verify` returns False for an unrecognised policy (`"unknown verification
policy"`), and a declared `ok=False` (HTTP 4xx/5xx) fails before any shape
check. Pinned by `tests/test_verification_authority.py` and the F04 gate.

### F7 — NOT REPRODUCED in this round: optional-step erasure (R3-G01/G02/G05)

`task_outcome` evaluates optional steps only for IN_DOUBT, so an optional
failure or skip cannot erase required success. Existing round-2.2 tests cover
it; no counterexample found here. Not re-validated by an independent agent.

### F8 — INCONCLUSIVE: PR #30's `work_skipped` goal rule vs my blocker design

PR #30 blocks on a `work_skipped` condition; I implemented two distinct
blockers keyed to outcome evidence. They are semantically close but not
identical; Agent 1 must pick one vocabulary before both land.

## Evidence

| Check | Command | Result |
| --- | --- | --- |
| Baseline R3-G03 probe | `PYTHONPATH=/tmp/wt-baa315b python3 scripts/probe_r3_g03_denial_provenance.py` | exit 1, outcome `denied` |
| Fixed R3-G03 probe | `PYTHONPATH=. python3 scripts/probe_r3_g03_denial_provenance.py` | exit 0, outcome `failed` |
| R3-G04 probe | `run_goal` ×5 on a refused goal | baseline 5 tasks/active → fixed 1 task/blocked |
| Targeted suites | `pytest tests/test_r3_g03_denial_provenance.py tests/test_r3_g04_goal_terminal_on_refused_work.py tests/test_r22_c08_interrupted_steps.py tests/test_memory_legacy_revalidation.py tests/test_issue18_audit_regressions.py` | all pass; 9 gates still xfail |
| Full suite at `38c8e53` | `python3 -m pytest` | **2268 passed, 2 skipped, 9 xfailed**, exit 0, 217.44s |

## Risk

* F1: high — a fabricated denial becomes durable guidance and steers future
  plans away from permitted resources; reachable by any capability or transport
  that controls its error text.
* F2: medium — unbounded task creation and a goal that never converges;
  reachable by any policy denial or guidance skip.
* F3: high — duplicate non-idempotent side effects after a crash.
* F4: high for the audit trail itself — a gate that cannot fail is worse than
  no gate.

## Recommended action

Keep the two fixes. Two protocol changes need reviewer sign-off: (a) the
`is_denial` text heuristic is **deleted**, so any external caller relying on
it breaks loudly; (b) a refused/skipped task now leaves the goal durably
`blocked` instead of `active`, so callers that looped on `run_goal` will stop
instead of accumulating failures.

## Integration

* Files I changed (Agent 6 ownership): `arion/state/outcome.py`,
  `arion/memory/lifecycle.py`, `arion/orchestration/engine.py`,
  `tests/test_r3_g03_denial_provenance.py`,
  `tests/test_r3_g04_goal_terminal_on_refused_work.py`,
  `scripts/probe_r3_g03_denial_provenance.py`, plus assertion updates in
  `tests/test_write_authorization.py` and `tests/test_goal_blocked_capability.py`.
* Carried from PR #31: durable dispatch record, `step.recovered` event,
  legacy-memory revalidation, R22-C08 recovery, F03/F04/F10 gates converted.
* Discarded (per work order, still present in my history but **not** to be
  merged forward as-is): `arion/state/outcome.py` as a competing classifier
  (Agent 3's `outcomes.py` is the semantic reference), text-based denial
  inference (**now deleted here**), permissive retry defaults, and the
  identity/initiative packages (never part of the reliability candidate).
* Not done here: rebasing PR #30 onto current main and porting Agent 3's
  `arion/state/outcomes.py` / `arion/memory/promotion.py`. That remains the
  coordinator-sequenced step I could not complete inside this round; PR #31 is
  a self-contained candidate on my own branch, not the merged base.

## Limitations

* No CI run exists for any SHA; everything above is local evidence.
* F7 (optional-step semantics) was not independently re-derived.
* PR #30 was inspected via `gh pr diff` only, not executed; its 48 commits were
  never rebased or run in this sandbox.
* The `blocked` goal state has no automatic unblock when a policy later grants
  the scope; an operator must clear the blocker. Flagged as follow-up, not
  implemented.

## Verdict

**PORT AS REQUIREMENT** for R3-G03 and R3-G04 (both reproduced, fixed, and
pinned by permanent ordinary tests), together with the previously delivered
R22-C08/R21-C11 work. **NEEDS MORE EVIDENCE** for the final canonical base:
Agent 1 must decide the #30-vs-#31 seam, then the exact merged SHA must run the
full suite and an actual CI workflow before Agent 28 judges anything.
