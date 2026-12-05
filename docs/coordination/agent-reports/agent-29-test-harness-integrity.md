# Agent 29 — Test-Harness Integrity and False-Green Audit

## Identity

| Field | Value |
|---|---|
| Agent | 29 — test-harness integrity and false-green auditor |
| Date/time | 2026-12-05, ~02:30–03:10 UTC |
| Working branch | `arena/b5b8fb28-arion` |
| **Exact HEAD inspected** | `77dad38ed05e4992a471f86c205a626e96ab81a0` |
| Base SHA | `77dad38ed05e4992a471f86c205a626e96ab81a0` (branched from `main`) |
| Work-order source | `coordination/30-agent-work-orders-2026-12-05` @ `621d3e6` |
| Environment | Python 3.11.2, pytest 9.2.0, pluggy 1.7.0, Linux x86_64, offline, no `ARION_*` vars |
| Install mode | `pip install -e .` (as documented in `ARENA_ISSUE_18_AUDIT.md` §2) |

Nothing moved on this branch during the audit. **PR heads did move** and are recorded in §Integration.

## Mission and scope

Determine whether Arion's release-critical tests prove what they claim to prove. Specifically:
audit the F10 subprocess reproductions and `scripts/audit_issue18_repro.py`; search for false-green
patterns (child fails before target code, broad catches converting setup errors into expected
failures, strict-xfail passing on import/setup errors, exit-code-only assertions, fixtures that do
not prove preconditions, monkeypatches bypassing real code, skipped tests counted as passes,
internal-only assertions, cleanup masking side effects, missing negative controls); define a
proof-of-execution contract per critical test; deliberately break setup in a clean environment to
confirm the harness turns red; propose test-only corrections.

**Constraints honoured:** no production code changed; no shared gate or issue-18 script edited;
no PR merged or released; all work confined to `docs/coordination/agent-reports/**` and a new,
isolated `tests/harness/` directory.

## Files inspected

Harness / gate:
`tests/test_issue18_audit_regressions.py`, `scripts/audit_issue18_repro.py` (all 534 lines),
`scripts/audit_issue18_controls.py`, `tests/conftest.py`, `pyproject.toml`, `tests/smoke/`,
`docs/agent_reports/ARENA_ISSUE_18_AUDIT.md` (§2 environment, §4 findings, §5 F10, §7 controls).

Subprocess / crash harnesses:
`tests/test_learning_restart.py`, `tests/test_multi_process_scheduler.py`,
`tests/test_telemetry_restart.py`, `tests/test_scheduler_restart.py`,
`tests/test_ceiling_cross_process.py`, `tests/test_reservation_cross_process.py`,
`tests/test_reservation_restart.py`, `tests/test_prune_restart.py`,
`tests/test_strategy_outcome_crossprocess.py`, `tests/test_append_capability.py`,
`tests/test_belief_invariant.py`, `tests/test_goal_transition_invariant.py`,
`tests/test_plan_invariant.py`, `tests/test_plan_hardening.py`, `tests/test_capacity_planning_cross_process.py`,
`scripts/_scheduler_multi_worker.py`.

Vacuous / weak assertions:
`tests/test_lock_adversarial.py`, `tests/test_model_reflection_wiring.py`,
`tests/test_strategy_outcome_final.py`, `tests/test_memory_inspect_cli.py`,
`tests/test_learning_authority.py`, `tests/test_m9a_output_bounds.py`,
`tests/test_concurrency_model.py`, `tests/test_cross_goal_concurrency.py`,
`tests/test_plan_hardening.py`, `tests/test_cli_scheduler_watch.py`.

Production code read for mutation design (read-only):
`arion/orchestration/engine.py` (`_verify` @5070, `_authz_fingerprint_base` @4646),
`arion/capabilities/registry.py` (`is_mutating` @396), `arion/capabilities/write.py`,
`arion/capabilities/git.py`.

## Method

1. **Baseline reproduction** in a clean venv: full suite, focused gate, both standalone scripts.
2. **pytest-semantics probes** in disposable directories (not in the repo) to establish what
   `strict=True` xfail actually swallows in pytest 9.2.0.
3. **Adversarial harness breakage**: on a disposable copy of the tree (`git archive HEAD`), broke
   only the F10 crash child, then inspected the gate's result; then applied the file's own
   documented remediation ("convert to ordinary passing regression test") with the harness still
   broken.
4. **Production mutation adequacy**: 7 mutants applied one at a time to a disposable copy. Each
   was compile-checked, given a behavioural liveness proof, then run against targeted suites (one
   against the **full** suite).
5. **Vacuous-assertion proof**: every flagged expression evaluated directly to show it is `True`
   for all inputs.
6. **Flake probe**: wall-clock assertion run repeatedly, isolated and under 8× CPU load.
7. **Positive control for my own deliverable**: built `tests/harness/`, applied all proposed fixes
   to a pristine tree, and re-ran the layout to prove the new gates go green (no
   always-red theatre) — `2444 passed, 2 skipped, 12 xfailed, exit 0`.

Environment note: a `conftest.py` at the repo root was **absent**; the harness relies on
`tests/conftest.py` only. Several early runs failed purely because I had not yet performed the
documented editable install — recorded here because it is itself a harness-usability defect
(see FG-06).

## Findings

### FG-01 — CONFIRMED (High): the strict-xfail gate swallows harness breakage; breakage is indistinguishable from a fix

`tests/test_issue18_audit_regressions.py:46-52` wraps **all twelve** F01–F12 probes in one
`@pytest.mark.xfail(..., strict=True)` with no exception handling. In pytest 9.2.0 an exception
raised inside an `xfail(strict=True)` test is reported **XFAIL and exit 0** — the exception text is
never surfaced.

*Probe (real gate, not a synthetic example):* deleting `SQLiteStorage.list_events` (a production
API rename) and `FilesystemCapability` — both reported `XFAIL`, suite green.

*Breakage-only run:* making the F10 crash child raise `ImportError` produces
`FAILED [XPASS(strict)]`. That is **the same token** the project defines as "the defect is now
fixed."

*End state:* converting the gate exactly as the file instructs ("must XPASS ... and then be
converted to an ordinary passing regression test"), with the crash child still broken, yields
`. [100%]` — **passes**. A permanent green test that verifies nothing.

Consequence: A1 cannot use this gate as evidence; C10 ("every release-critical regression is an
ordinary test") is not satisfied by converting it before the probe-error contract is added.

### FG-02 — CONFIRMED (High): F10 only asserts "not reproduced", so a non-reproducing broken child is a pass

`crash_append_duplicate` correctly asserts `rc == 86` **and** `crash-signal.txt` **and**
`after_crash == "BASEA"` — the strongest harness in the repository. But it returns
`{"reproduced": False, ...}` when the child fails, and the gate only asserts
`not result.get("reproduced")`. On its own line that is correct; through the gate it means a child
that never started is indistinguishable from a fixed defect (FG-01 mechanism).

### FG-03 — CONFIRMED (Medium): six assertions are vacuously true and can never fail

| Location | Expression | Note |
|---|---|---|
| `tests/test_lock_adversarial.py:122` | `assert all(... for l in [])` | always True over empty literal |
| `tests/test_model_reflection_wiring.py:416` | `all(... or True for e in executed)` | "nothing invented was executed" **asserts nothing** |
| `tests/test_strategy_outcome_final.py:619` | `all(... for e in events) or True` | "no forged claims" **asserts nothing** |
| `tests/test_memory_inspect_cli.py:63` | `"params:" not in out or True` | **privacy claim** asserts nothing |
| `tests/test_memory_inspect_cli.py:64` | `"README.md" not in out or True` | **"param VALUES never stored"** asserts nothing |
| `tests/test_learning_authority.py:289` | `"authoritative at claim time" not in ref.lesson or True` | authority claim asserts nothing |

Two of these are security/privacy claims. Verified **unchanged at PR #30 head
`97d94d2c` and PR #31 head `4346f1f`.**

### FG-04 — CONFIRMED (Medium): a 14-line "model-output bounds" test has zero assertions and no positive control

`tests/test_m9a_output_bounds.py` asserts only that oversize input raises *any* `Exception`
(`pytest.raises(Exception)` ×2), with no `assert` statements at all and no at-limit acceptance
check. It would pass on `ImportError`, `AttributeError` or any unrelated bug. Verified that
current *real* behaviour is correct (at-limit accepted), so this is a test-quality gap, not a
product defect — but the gate cannot detect the regression it exists to detect.

### FG-05 — CONFIRMED (Low): pytest configuration is not strict

`pyproject.toml` sets `addopts = "-q"` with no `--strict-markers` / `--strict-config`. A mistyped
marker silently becomes a no-op. No masking options were present (`-x`, `--lf`,
`--continue-on-collection-errors` all absent) — recorded as a negative finding. Two dead
`if False` expressions exist (`test_plan_hardening.py:288`, `test_cli_scheduler_watch.py:119`);
harmless residue that should be removed.

### FG-06 — CONFIRMED (Low): documented standalone invocation fails without an editable install

`ARENA_ISSUE_18_AUDIT.md` §2 documents a bare `python scripts/audit_issue18_repro.py`, but
`scripts/` is not a package and repository-root is not on `sys.path`. Without `pip install -e .`
both scripts exit non-zero with `ModuleNotFoundError: No module named 'arion'`. This is a
documentation/harness-usability defect that wasted a full run during this audit.

### FG-07 — CONFIRMED (Medium): wall-clock assertions are flaky under load

`tests/test_concurrency_model.py:461` (`assert elapsed < 0.6`) failed **in two independent runs**
(`0.734 s` under load; deterministically in the first unloaded two-file run), then passed 12/12
isolated and 10/10 under a lighter load. The audit report (§2) already recorded a sibling flake
(`test_cross_goal_concurrency.py::test_two_goals_execute_concurrently`, `< 0.45 s`). Six such
bounds exist (`test_concurrency_model.py:217,298,430,461`, `test_cross_goal_concurrency.py:232,435`).
Intermittent red is an evidence-quality problem: it teaches maintainers to re-run, and it can hide
a genuine failure among retries.

### FG-08 — CONFIRMED (Low): "couldn't reproduce" and "fixed" share one return channel

`scripts/audit_issue18_repro.py` returns `reproduced: False` both when a case is genuinely fixed
and when the environment could not run the case (`symlinks unavailable`, lines 210/229) or when
the child misbehaved (line 357). The CLI distinguishes these (`skipped`/`child_returncode` keys
are present) and the gates call `pytest.skip` for the symlink case, so the consequence is bounded
— but any future consumer that reads only `reproduced` will silently count an unrunnable case as a
fix. Recommend an explicit `outcome: reproduced | fixed | skipped | harness_error` field.

### NOT REPRODUCED — things I expected to be false-green and were not

Recorded deliberately, because a red-team report that only lists hits is not a measurement.

| Suspected false green | Test result |
|---|---|
| A vacuous/absent `_verify` (verification authority removed) escapes the suite | **REFUTED.** `_verify → return True` (full suite): **22 failures across 18 files.** Verification is well covered. |
| Approval stops binding declared `security_relevant_params` and no suite notices | **REFUTED.** Mutant **KILLED** by `test_fingerprint_hardening`, `test_write_authorization`, `test_append_authorization`. **My first round-2 run reported "SURVIVED" — that was my own suite-selection error and is withdrawn.** |
| Write/append containment removed | **REFUTED.** KILLED (escape demonstrated live, then caught). |
| Git `.git` containment removed | **REFUTED.** KILLED. |
| `write_verified` size-equality removed | **REFUTED.** KILLED. |
| Mutation locking disabled / `is_mutating()` blinded | **REFUTED.** KILLED by 2 and 4 suites respectively. |
| `pytest` skipping large test classes without collection | **REFUTED.** 1857 `def test_` ≈ 2077 collected; difference is parametrisation. |
| Crash-helper `rc==1` assertions are all just import failures | **MOSTLY REFUTED.** 8 of 9 helpers parse a JSON line from the child first (`json.loads(proc.stdout…)`) and assert durable state; only `test_scheduler_restart.py` relies on `rc==1` plus durable post-state, which is adequate. |

## Evidence

All commands run at `77dad38e` unless stated. Logs referenced are reproducible from the report.

**Baseline (clean venv, editable install)** — matches `ARENA_ISSUE_18_AUDIT.md` §2 exactly:
```
2063 passed, 2 skipped, 12 xfailed in 195.33s   exit 0
scripts/audit_issue18_controls.py : 9/9 rejected                 exit 0
scripts/audit_issue18_repro.py    : 12/12 reproduced             exit 0
```

**FG-01 (real gate, production drift simulated), pytest 9.2.0:**
```
XFAIL tests/test_issue18_audit_regressions.py … [F03-memory-skip] - Issue #18 confirmed baseline defect
XFAIL tests/test_issue18_audit_regressions.py … [F10-crash-append] - Issue #18 confirmed baseline defect
2 xfailed in 0.49s          <- suite green although the probe never ran
```

**FG-01 (breakage-only, then "converted"):**
```
# crash child raises ImportError
F  [XPASS(strict)] Issue #18 confirmed baseline defect; strict gate must be removed by the fix PR

# same tree, gate converted per its own instructions
.  [100%]        <- passes with the harness still broken
```

**FG-03:** all six expressions evaluate `True` for every input (table in Annex C).
**FG-07:** `assert 0.7340957320000143 < 0.6` — `tests/test_concurrency_model.py:461`.
**Mutation round 2 (targeted suites):** R2-MUT-01 KILLED, R2-MUT-02 KILLED, R2-MUT-03 KILLED,
R2-MUT-04 KILLED.
**Mutation MUT-V (full suite):** `22 failed` / `18 files`.

**Positive control for this report's deliverables** (see §Integration):
```
# pristine tree + agent-29 patch + tests/harness/
2444 passed, 2 skipped, 12 xfailed in 193.61s   exit 0
```

Annexes: `evidence/agent-29-harness-audit-matrix.md`,
`evidence/agent-29-test-only-fixes.patch` (120 lines, applies cleanly with `patch -p1`).

## Risk

| Finding | Severity | Reachability | Impact |
|---|---|---|---|
| FG-01/FG-02 | High | any future production refactor, rename, or fixture change | "Green" stops being evidence; a fixed-looking XPASS can be a broken child; a converted gate becomes permanently vacuous |
| FG-03 | Medium | permanent | two security/privacy claims and two authority claims are unfalsifiable; a future regression passes |
| FG-04 | Medium | permanent | model-output bound gate cannot detect its own regression |
| FG-07 | Medium | any loaded/slow CI runner | intermittent red trains re-runs; genuine failures get retried away |
| FG-05/FG-06/FG-08 | Low | operator error | silent marker typos; wasted runs; a skipped case counted as a fix |

The defect is **process-level, not product-level**: no FG finding lets a hostile actor bypass
authorization. The risk is that A1/A28 accept a candidate whose evidence is weaker than it looks.

## Recommended action (smallest safe changes; all test-only)

1. **FG-01/FG-02 (highest priority).** In `test_issue18_audit_regressions.py`, wrap the probe call:
   ```python
   try:
       result = probe(_root(tmp_path))
   except Exception as exc:          # harness breakage is NOT an expected failure
       pytest.fail(f"{finding}: probe did not execute to completion: "
                   f"{type(exc).__name__}: {exc}")
   ```
   Do this **before** any gate is XPASS-converted to an ordinary test. Additionally consider
   `pytest.xfail(...)` calls inside the probe (explicit, conditional) instead of a decorator, so
   that only the "defect observed" branch is an expected failure.
2. **FG-03.** Delete the four `or True` / empty-literal clauses; replace with the real predicate
   (patch provided). For `test_memory_inspect_cli.py` this *restores* two privacy checks.
3. **FG-04.** Replace `pytest.raises(Exception)` with `PlanSchemaValidationError` and add an
   at-limit positive control (patch provided).
4. **FG-05.** `addopts = "-q --strict-markers --strict-config"`; delete the two `if False` residues.
5. **FG-06.** Either add `sys.path` bootstrapping to `scripts/audit_issue18_*.py` or change the
   documented command to `python -m scripts.audit_issue18_repro` with an empty `scripts/__init__.py`.
6. **FG-07.** Replace wall-clock thresholds with barrier/overlap evidence (as the audit report
   already recommends for `test_two_goals_execute_concurrently`).
7. **FG-08.** Add an explicit `outcome` field to each case result.

## Integration

**Files Agent 6 must touch** (test-only; no production file is implicated by any FG finding):

| File | Change | Source |
|---|---|---|
| `tests/test_issue18_audit_regressions.py` | try/except → `pytest.fail` around the probe call | patch hunks 7 |
| `tests/test_lock_adversarial.py` | delete vacuous `all(... for l in [])` | patch hunk 1 |
| `tests/test_model_reflection_wiring.py` | real executed-capability predicate | patch hunk 2 |
| `tests/test_strategy_outcome_final.py` | drop `or True` | patch hunk 5 |
| `tests/test_memory_inspect_cli.py` | restore two privacy assertions | patch hunk 3 |
| `tests/test_learning_authority.py` | drop `or True` | patch hunk 4 |
| `tests/test_m9a_output_bounds.py` | specific exception + positive control | patch hunk 6 |
| `pyproject.toml` | `--strict-markers --strict-config` | patch hunk 8 |
| `tests/harness/test_harness_integrity.py` | **new** isolated gate (381 parametrised cases) | this report |

`docs/coordination/agent-reports/evidence/agent-29-test-only-fixes.patch` applies with
`patch -p1` to `77dad38e` and the result is fully green (2444 passed). The new
`tests/harness/` directory is isolated: it imports only `arion` and the standard library,
touches no shared gate, and its gates are ordinary passes on the fixed tree.

**Compatibility concern:** the patch's `test_issue18_audit_regressions.py` hunk must be applied
**before** any F-gate is converted from strict-xfail to an ordinary test, otherwise a broken
probe becomes a permanent green test (FG-01 end state). On PR #30 (`97d94d2c`) the gate file still
has the identical unprotected body and all six vacuous assertions, so nothing there conflicts —
but nothing there fixes it either. **Port as requirement, not as a done item.**

**PR head drift (recorded, not acted on):** the work order pins PR #30 `3309d2cc` and PR #31
`baa315b8`; live heads at audit time were **PR #30 `97d94d2c`** and **PR #31 `4346f1f`**. Neither
branch has GitHub Actions status (`no checks reported`) — local pytest only, consistent with the
work order's warning. The vacuous assertions and the unprotected gate body are present at both live
heads.

## Limitations

- I did not run mutation testing across the whole repository; 7 mutants is a sample, tuned to the
  acceptance conditions, not a coverage figure.
- FG-07's flake was reproduced twice (one unloaded two-file run, one 8×-load run) but then passed
  22/22 subsequent attempts. It is a *demonstrated intermittent*, not a stable rate. I did not
  model victim CPU or CI hardware.
- The `strict xfail` swallowing behaviour is pinned to **pytest 9.2.0**; a future pytest could
  surface the exception. The new `test_xfail_absorbs_probe_crashes_pytest_semantics` gate fails
  loudly if that changes.
- The symlink cases (`F05`, `F06`) skip on platforms without symlink support, which means on such
  a platform two of the twelve gates silently become skips. I did not add an explicit
  "symlink-capable environment required" assertion; FG-08's `outcome` field would cover it.
- No GitHub Actions run exists on any candidate branch, so **nothing here is CI evidence** — these
  are local, reproducible results at the stated SHA.
- I did not audit `tests/smoke/test_live_provider.py` beyond noting it is skipped without
  credentials (one of the two baseline skips).

## Verdict

**PORT AS REQUIREMENT.**

No production defect is claimed by this report. The release-blocking consequence is documentary:
at `77dad38e` the repository's own "green" cannot be used as evidence for C10/C11 (ordinary
release-critical regressions with proof of execution). FG-01/FG-02 must land before any F-gate is
converted; FG-03/FG-04 must land before the corresponding claims (including two privacy claims)
are cited as verified. The remaining findings are hygiene and should not block a reliability
candidate on their own.

Until then, I recommend that A1 and A28 treat every strict-xfail F-gate result as **"not
evidence"**, and that A28's verdict record explicitly state whether the findings above were fixed
on the SHA it judges.
