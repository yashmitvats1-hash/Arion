# Agent 29 round 6 — child-import attestation ranking

**Source SHA under test:** `5c505a413de867d485a53ad8d66da5bd097cb9c2`
(tree `5410763bd0b46dab426bc28cceed0862cefd1d25`, `candidate/reliability-2026-12-05`)
**Branch:** `arena/b5b8fb28-arion` · **Report commit:** see round-6 report header
**Environment:** Linux, Python `/tmp/venv` (`pytest 9.2.0`), `arion` editable-installed
**Status:** PASS (ranking produced) — this is an analysis artifact, not a release gate

Issue #79 P1 row: *"Rank child source attestation to gates whose outcome can be
changed by foreign code. Do not blindly add it to all 86 children."*

## Why not "add attestation everywhere"

Attestation is a **provenance** assertion: *the child process that produced this
result imported the tree I am testing.* It only changes a gate's verdict when the
gate's verdict **depends on what the child imported**. Adding it to a child that
cannot influence a verdict is dead weight that inflates runtime and, worse,
manufactures the impression of coverage (`Issue #78`/`#79`: no false-green).

## Measured facts (my own count, pin `5c505a4`)

| Measure | Value | Command |
|---|---|---|
| Test files spawning a child | **30** | `grep -rlE "subprocess\.(run\|Popen)" --include="test_*.py" tests/ \| wc -l` |
| Of those, attestation-aware | **4** | same loop, `grep -qi attest` |
| Non-attesting child spawners | **26** | 30 − 4 |

The 4 attestation-aware files: `test_f10_child_import_attestation.py`,
`test_f10_crash_recovery_verification.py`, `test_round3_release_gates.py`,
`harness/test_pin_harness_integrity.py` (mine, round 6).

*(Fresh-06/PR #65 counts 86 **nodes across 29 files** with a different spawn
predicate. I do not pool that count with mine; the two are different
measurements on the same SHA and the difference is predicate, not disagreement.)*

## Ranking — attestation is mandatory only where foreign code can flip the verdict

**Tier A — attestation REQUIRED (child's import determines pass/fail).**
A wrong-tree child can make the gate pass when the tested tree is broken.

1. `tests/test_issue18_audit_regressions.py` — `_run_probe` child verdict *is* the gate.
2. `tests/test_f10_child_import_attestation.py` — the subject is provenance itself.
3. `tests/test_f10_crash_recovery_verification.py` — crash-point reached only if the child imported.
4. `tests/test_round3_release_gates.py` — release verdicts sourced from child output.
5. Any gate asserting **absence** of a durable effect after a child runs
   (e.g. the watch read-only gate): a child that never started produces the
   asserted-for absence. **This is CH-02, and it is why CH-02 also needs a
   startup marker, not only attestation.**

**Tier B — attestation OPTIONAL, startup/exit proof REQUIRED.**
Child produces a positive signal the gate asserts on (FIFO order, JSON payload,
exit status). A foreign child that produces the *correct* signal is not a
plausible false-green; a child that never started is.
6. `tests/test_lock_fairness_subprocess.py` — asserts on emitted ordering tokens.
7. `tests/test_cli_scheduler_watch.py` — asserts on unchanged state (→ Tier A
   in its *absence* direction; handled by startup marker).

**Tier C — attestation NOT JUSTIFIED (no verdict dependence).**
8. Child used only to create fixture state, or the gate asserts on
   parent-side observations only. Adding attestation here changes no verdict.
   The remaining non-attesting spawners fall here unless a reviewer shows a
   concrete foreign-code path to a false pass.

## Rule adopted

> Attest child import **iff** a child process imports `arion` **and** the gate's
> PASS could be produced by a child that imported a different tree. Otherwise
> require startup + exit-status proof instead.

This keeps the 26 non-attesting spawners unchanged, which is what Issue #79 asks
for, while naming the exact predicate a reviewer can re-apply.
