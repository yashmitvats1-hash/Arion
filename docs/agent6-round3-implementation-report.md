# Agent 6 — Round 3 implementation report (production reliability)

Status: **local candidate, not a release gate.** Every number below is from a
local `pytest` run in this sandbox. No GitHub Actions workflow exists in this
repository, so nothing here is, or may be reported as, a CI run.

## 1. Identity and evidence

| Field | Value |
| --- | --- |
| Role | Agent 6 — sole owner of production reliability paths this round |
| Branch | `arena/37d122c8-arion` |
| Pushed base of this round | `0ba6b8e` (round 2.2, already published) |
| Upstream baseline compared against | `origin/main` @ `77dad38` (PR #21 merge) |
| Commits | `6e4e50c` (adopt main's issue-18 audit assets), `5374eb9` (R22-C08), `98a75d9` (R21-C11), plus this report's commit |
| Environment | CPython 3.11.2, pytest 9.2.0, Linux sandbox |
| Command | `python3 -m pytest` (repo root; `pyproject.toml` sets `addopts = "-q"`, run plain to keep counts) |
| Result at the candidate tip | `2259 passed, 2 skipped, 9 xfailed` in 224.55s, exit code 0 |
| Result at the pre-round-3 baseline (`ab95aff`) | `2241 passed, 2 skipped, 9 xfailed, 3 failed` (3 × `XPASS(strict)`) |

History note: the round-2.1/2.2 commits were rebased onto `origin/main` locally
(`ab95aff`) but that rewrite had never been pushed. Rather than force-push a
published branch, the round-3 commits were replayed onto the published tip
`0ba6b8e`, preceded by one commit that adopts PR #21's audit assets exactly as
main has them. The resulting tree is byte-identical to the rebased tree; the
only difference is history shape, and the push is a fast-forward.

The 2 skips are platform/external-capability skips that predate this round; the
9 remaining xfails are the other issue-#18 audit gates (`F01`, `F02`, `F05`,
`F06`, `F07`, `F08`, `F09`, `F11`, `F12`), each still a strict gate whose
defect has **not** been repaired here.

## 2. What this round changed (implemented and regression-tested)

### 2.1 R22-C08 — interrupted-step recovery instead of blind replay

Confirmed defect (issue #18 **F10**): a hard crash inside a non-idempotent
capability left the durable task row still describing the step as not started,
so restart re-dispatched it. Reproduced before the fix at `77dad38`:

```
child_returncode 86, after_crash "BASEA", after_restart "BASEAA",
goal_status "completed", task_status "completed",
append_attempts_total 2, recovery_records 0
```

The append was applied **twice**, the goal was reported **completed**, and no
recovery record existed. After the fix (`5374eb9`):

```
child_returncode 86, after_crash "BASEA", after_restart "BASEA",
goal_status "blocked", task_status "failed",
append_attempts_total 1, recovery_records 1
```

Source locations:

* `arion/orchestration/engine.py` — `_recover_interrupted_steps()` (called from
  `_run_task_owned` right after `_fence_task_on_open_recovery`) resolves each
  durably `RUNNING` step by the action's **own declared semantics**:
  `retry_safe ∧ idempotent ∧ side_effects ∈ {none, read_only}` → `PENDING`
  (with the interrupted attempt refunded so a crash cannot burn a retry
  budget), everything else — including an unknown capability or action — →
  `IN_DOUBT`: step `FAILED`, recovery record committed, task finalized as
  non-success, no further step dispatched. Recovery executes nothing and
  authorizes nothing.
* `arion/orchestration/engine.py` — `_execute_attempts()` persists the dispatch
  record (`step.status = RUNNING`) **before** invoking a non-retry-safe
  capability, and refuses to execute if that write fails (fail closed). This is
  what makes at-most-once dispatch knowable after a crash; retry-safe actions
  skip the extra write because repeating them is harmless by definition.
* `arion/observability/events.py` — new audit kind `step.recovered` with
  `decision: retry | in_doubt`, so recovery decisions are auditable rather than
  implicit.

Regression tests — `tests/test_r22_c08_interrupted_steps.py` (8 tests):
retry-safe redispatch and completion; non-retry-safe fence with **zero**
re-executions; unknown capability fails closed; repeated restarts keep one
terminal outcome and one recovery record; the dispatch record is durable before
the effect; subprocess hard crash (F10) keeps a single append; recovery
decision follows declared action semantics.

### 2.2 R21-C07 — verification authority

* HTTP status is authoritative: `arion/capabilities/http.py` reports `ok` only
  for 2xx, and `ArionEngine._verify()` fails closed on a declared
  `ok is False` *before* any shape check, so a 500 with a well-formed JSON body
  cannot verify as a successful fetch (issue #18 **F04**, now an ordinary
  passing regression test).
* Unknown verification policy already fails closed in `_verify()`
  (`ok = False`, `detail.error = "unknown verification policy"`), pinned by
  `tests/test_verification_authority.py`. Verified this round, not changed.

### 2.3 R21-C05 — a capability error is never an authorization belief

Implemented in round 2.2 (`arion/state/outcome.py:is_denial`, promotion
contract in `arion/memory/guidance.py`): permission beliefs require a recorded
`outcome == "denied"` **and** `strategy == "defer"`. A `CapabilityError`,
transport failure, or 500 is `failed`/`unverifiable`, so it cannot become a
"denied" belief. Pinned by `tests/test_outcome_truth_round2_2.py` and
`tests/test_redteam_outcome_chains.py`.

### 2.4 R21-C11 / R21-C12 — legacy memory revalidation and correction

Implemented this round (`98a75d9`), `arion/memory/guidance.py`:

* `has_positive_success_evidence()` re-derives positive evidence for **legacy**
  episodes (rows without canonical `verification["outcome"]` /
  `skipped_required`) from their own recorded plan: every step `SUCCEEDED`, no
  recorded failure, at least one verified pass. Anything ambiguous yields no
  positive knowledge — memory may under-claim, never over-claim.
* `_reconcile_guidance_subjects()` (round 2.2, verified here) keeps at most one
  active claim per `capability/action|resource`, newest evidence wins, a
  verified `prefer` wins a same-timestamp tie, and the superseded entry is
  removed from the *active view only*; episode, reflection and recorded outcome
  remain durable history.

Regression tests — `tests/test_memory_legacy_revalidation.py` (7):
legacy skip / fail / no-plan produce no `prefer`; legacy verified success still
does; canonical rows unchanged; canonical `skipped_required` still refused; a
later verified success supersedes an earlier `avoid` for the same subject.

## 3. A false green found and fixed in the audit harness

`scripts/audit_issue18_repro.py::crash_append_duplicate` launches its crash
child as a subprocess. Run outside pytest the child inherited no `sys.path`
entry for the repo root and died with `ModuleNotFoundError: No module named
'arion'`; the harness then reported `reproduced: false`, because it only
checked `returncode != 86`. Under pytest the strict xfail therefore **XPASSed
for the wrong reason** — the crash never happened.

That is exactly the failure mode this round is supposed to eliminate, so it is
recorded rather than quietly converted: the child now receives an explicit
`PYTHONPATH`. With the harness fixed the defect reproduced immediately, and
only then was it repaired and converted into a permanent test.

## 4. Test-suite changes that need reviewer attention

Three crash-injection tests asserted that a crashed non-retry-safe step is
still `PENDING` in the durable row:

* `tests/test_persistence_crash_consistency.py::test_task_update_abort_retains_recovery_and_prevents_replay`
* `tests/test_task_lifecycle_fencing.py::test_required_recovery_fences_task_after_split_crash`

Their real invariants — one mutation, terminal fence, no replay — are unchanged
and still asserted; only the durable step status is now `RUNNING`, because the
dispatch record exists before the effect. The assertion accepts either status
so it does not re-encode a specific crash window.

`tests/test_checkpoint_retention.py::test_retained_latest_snapshot_does_not_replay_completed_mutations`
used a double that raises its simulated crash **before** applying the effect,
yet declared `retry_safe=False`. Under the new contract that combination is
fenced as in doubt. The double's declaration was corrected to `retry_safe=True`
(it is replay-safe by construction); the test keeps its original purpose and
assertions.

No authorization, verification or safety policy was weakened to make any test
pass. F03/F04/F10 moved from `xfail(strict=True)` to ordinary tests in the same
file; the other nine gates stay strict.

## 5. Claim ledger

| Item | State |
| --- | --- |
| R22-C08 interrupted-step recovery | **Fixed + regression-tested** (`5374eb9`, 8 tests) |
| F10 hard-crash duplicate append | **Reproduced, then fixed + regression-tested** (`5374eb9`) |
| Durable dispatch record for non-retry-safe actions | **Implemented + tested** (`5374eb9`) |
| F03 skipped required read completes goal | **Fixed in round 2.2**, now an ordinary test |
| F04 HTTP 500 verifies as success | **Fixed in round 2.2**, now an ordinary test |
| R21-C07 HTTP status authoritative / unknown policy fails closed | **Verified** (existing code + tests) |
| R21-C05 capability error ≠ denial belief | **Implemented in round 2.2**, pinned by tests |
| R21-C11 legacy episode revalidation | **Fixed + regression-tested** (`98a75d9`) |
| R21-C12 correction / supersession | **Implemented in round 2.2**, pinned by tests |
| F01, F02, F05–F09, F11, F12 | **Open**, still strict xfail gates; not repaired here |
| R-1 resource substitution can satisfy a replanned goal whose target differs from its description | **Open counterexample**, pinned by a test and exposed as `evidence["substituted_required_steps"]`; not fixed |
| Competing completion contract on `arena/851b650e-arion` (8 shared files) | **Blocked / coordinator decision**; not touched |
| Duplicate `tests/test_false_success_regression.py` on PR #29 | **Blocked / coordinator decision** |
| ADR-064 four-way collision | **Blocked**; no new ADR numbers assigned by this agent |
| CI evidence | **Not available**: no GitHub Actions workflow exists in the repo |

## 6. Acceptance milestones (this candidate)

| Milestone | Evidence |
| --- | --- |
| Skipped required work ≠ success | `tests/test_outcome_truth_round2_2.py`, F03 gate now ordinary |
| Crash ≠ completed | `tests/test_r22_c08_interrupted_steps.py`, F10 gate now ordinary |
| Error-shaped response ≠ verified | F04 gate, `tests/test_verification_authority.py` |
| Failure ≠ denial belief | round-2.2 promotion contract tests |
| Poisoned legacy memory ≠ positive guidance | `tests/test_memory_legacy_revalidation.py` |
| Verified later evidence corrects beliefs | supersession test in the same file |
| Restart preserves real outcome | repeated-restart test in `test_r22_c08_interrupted_steps.py` |
| Memory never grants authorization | unchanged: guidance is a plan transform, never a permission source |
| Every release-critical behavior has a reproducible test | probes in `scripts/audit_issue18_repro.py` + the tests above |

This candidate has **not** been independently reviewed and its exact SHA has
**not** passed any CI run. Under this round's rules that means no agent,
including this one, may call it PASS.
