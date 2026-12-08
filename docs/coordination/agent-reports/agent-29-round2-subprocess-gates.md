# Agent 29 — Round 2: Release-Critical Subprocess Gate Integrity

## Identity

| Field | Value |
|---|---|
| Agent | 29 — test-harness integrity and false-green auditor |
| Date/time | 2026-12-05, ~03:15–04:10 UTC |
| Working branch | `arena/b5b8fb28-arion` |
| **Exact HEAD inspected** | `fc5954a58c4ce966b5000b579dd72311ef1c1df5` |
| Base SHA | `77dad38ed05e4992a471f86c205a626e96ab81a0` |
| Production tree | `arion/` byte-identical to base; only docs + new tests added by round 1 |
| Assignment source | Issue #45, Agent 29 row; acceptance gate §"F10 subprocess tests" |
| Environment | Python 3.11.2, pytest 9.2.0, Linux x86_64, offline, no `ARION_*` vars |

**Report commit SHA:** recorded in Issue #32 and in the PR conversation (see §Integration).
**Canonical candidate SHA:** not yet published by Agent 1 at the time of writing — every
finding below is against `fc5954a`. **No finding is claimed against a canonical candidate.**

Nothing on this branch moved during the audit. Agent 1 had not yet designated the canonical
integration branch, so I audited the current tree and kept all results independent of that choice.

## Mission and scope

Issue #45: *"Audit all release-critical subprocess gates for false-green import failures,
swallowed exit codes, vacuous xfails/skips, wrong-tree imports, and missing target execution
markers. Add isolated tests/scripts/evidence only."*

Constraints honoured: no production code changed, no shared gate or issue-18 script edited in
the repository, no merge, no force-push, reports and evidence only.

## Files inspected

**Spawn sites (all 19 test files + 3 worker scripts).** Every `subprocess.run` / `Popen` call site
in `tests/`, plus `scripts/_lock_demo_worker.py`, `scripts/_scheduler_multi_worker.py`,
`scripts/_scheduler_restart_worker.py`, and `scripts/audit_issue18_repro.py`.

**Key functions read:** `crash_append_duplicate` / `_crash_child` (F10),
`_HELPER` blocks in `test_belief_invariant.py`, `test_goal_transition_invariant.py`,
`test_plan_invariant.py`, `test_learning_restart.py`, `test_prune_restart.py`,
`test_plan_hardening.py`, `test_strategy_outcome_crossprocess.py`;
`test_subprocess_crash_claim_then_reclaim_with_event`, `test_subprocess_dies_running_stale_lease_reclaimed`,
`test_stale_reclaim_frees_ceiling_slot`, `test_subprocess_crash_running_reclaims_and_reruns_exactly_once`.

**Round-1 findings re-verified at this SHA:** all six vacuous assertions, the unprotected
issue-18 gate body, and the assertion-free `test_m9a_output_bounds.py` are unchanged.

## Method

1. **Register construction** — enumerated every spawn site and recorded: child tree pin, marker
   before crash, stderr capture, exit-code semantics, and post-condition.
2. **Wrong-tree experiment** — built a disposable copy (`git archive`), sabotaged
   `SQLiteStorage.reclaim_stale` to `return []`, and ran the crash/restart suites against it.
3. **Split-brain isolation** — reduced the question to parent-vs-child import resolution in a
   throw-away pytest root to find the actual divergence mechanism.
4. **False-positive hunting** — ran my own gates first, then investigated every failure. This
   removed five would-be findings that were my own coding errors (see §Corrections).
5. **Oracle test** — broke only the F10 child's import attestation and confirmed the new check
   fires with a precise diagnosis.
6. **Positive control** — pristine tree + patches + harness modules, full suite, to prove the
   gates go green when the defects are fixed and are not always-red theatre.

## Findings

### SG-01 — CONFIRMED (High): no gate attests which tree the subprocess imported

No test in the repository asserts the child's `arion.__file__`, and the F10 crash child does not
report it. Demonstrated split-brain:

```
$ PYTHONPATH=/tmp/wt python -m pytest /tmp/rt/tests/test_div.py
PARENT: /home/user/Arion/arion/__init__.py    CHILD: /tmp/wt/arion/__init__.py
```

Two different `arion` trees executed in one run. **All 30 crash/restart tests still passed.**

Mechanism: pytest inserts the rootdir into `sys.path` and an editable install adds a finder, while
children pin their own root via `sys.path.insert(0, <repo from __file__>)`. The resolutions are
independent and unverified, so a wrong-tree child produces evidence indistinguishable from a
correct one.

**End-state hazard (new in this round).** With a wrong-tree child, F10 returns
`reproduced: false`, and the gate reports `F [XPASS(strict)]`. The file's own instruction is then
to *convert it to an ordinary passing test*. Doing so yields a **permanently green F10 that never
exercised the candidate**. This is the same failure mode as round 1's FG-01 but reached through a
different door, which is why the attestation takes priority over the conversion.

### SG-02 — NOT REPRODUCED: target-execution markers are present

Measured, not assumed. All eight deliberate `os._exit` sites emit a JSON marker to stdout first
(`print(json.dumps({...}), flush=True)`), and the ninth
(`_scheduler_restart_worker.py:130`, `crash-queued`) leaves a durable scheduler row that the parent
asserts. No gate treats a bare exit code as the sole evidence of reaching the crash point.

I did **not** write a gate for this, because there is no defect to gate.
`tests/plan_prune_restart` and `test_strategy_outcome_crossprocess` are the best pattern in the
repo: an explicit `expect=` parameter plus `json.loads` of the child's last line.

### SG-03 — CONFIRMED (Medium): "exit code 1" cannot distinguish a crash from an import failure

A child that fails to import `arion` exits **1** — the exact code seven gates treat as evidence of
a deliberate crash. Verified directly:

```
$ python -c "import definitely_not_a_real_module_arion"  →  rc=1, ModuleNotFoundError
```

In all seven cases the surrounding harness *does* provide corroborating evidence (parsed JSON or
asserted durable state), so no current test is actually false-green. The gap is diagnostic, not
present-tense: if the corroborating line were ever removed, the test would silently start passing
on setup failure. Two of the seven also omit the child's output from the failure message, so a
setup error is reported as "expected crash, got 1"-shaped noise.

### SG-04 — CONFIRMED (Low): two gates discard or never capture child stderr

`test_cli_scheduler_watch.py` routes stderr to `DEVNULL`; `test_telemetry_restart.py` captures only
`stdout` and never reads stderr. A child that fails to start is undiagnosable in both.

### SG-05 — CONFIRMED (Low): the F10 child cannot attest its import, and the gate cannot either

`crash_append_duplicate` correctly pins exit 86, the crash marker, and the post-effect state
(`after_crash == "BASEA"`) — the strongest reproduction in the repository. It does not attest the
import. Issue #45's acceptance gate requires exactly this. Fixed by the patch in §Integration and
verified with the oracle test below.

## Evidence

**Split-brain (SG-01):**
```
PARENT: /home/user/Arion/arion/__init__.py    CHILD: /tmp/wt/arion/__init__.py
```
Reproduced twice, from two different roots; in both cases the crash/restart suites reported 30/30 pass.

**Recovery sabotage is caught (negative result, recorded deliberately):**
sabotaging `reclaim_stale` → `return []` in a disposable copy produced **11 failures** across
`test_multi_process_scheduler.py`, `test_scheduler_restart.py`. The crash-recovery suites are
genuinely sensitive to real recovery regressions. SG-01 is a narrower hole: an *environmental*
divergence, not a product regression.

**Oracle test for the F10 attestation:** forcing the child to report a foreign tree produced
```json
{"case":"crash_append_duplicate","child_imported_other_tree":"/some/other/checkout/arion/__init__.py",
 "parent_tree":"/tmp/oracle/arion/__init__.py","reproduced":false}
```
and the gate reported `F [XPASS(strict)]` — i.e. it does not silently pass.

**Positive control:** pristine `77dad38` + agent-29 patch (rounds 1+2) + both harness modules:
```
3195 passed, 2 skipped, 12 xfailed in 198.28s   exit 0
```
New subprocess gates alone on the fixed tree: all green. On the unfixed tree: 30 pass, 8 fail,
each naming a concrete file and line.

Annex: `docs/coordination/agent-evidence/agent-29/round2-subprocess-gate-register.md`
Patch: `docs/coordination/agent-evidence/agent-29/agent-29-test-only-fixes.patch`

## Corrections to my own work in this round

Recorded because an audit that hides its own misses is not an audit.

1. I initially reported SG-02 (missing markers) as five open findings. Investigation showed every
   crash site emits a marker. **Withdrawn — NOT REPRODUCED.**
2. My first `test_subprocess_failures_surface_stderr` produced three false positives by treating
   `stderr=subprocess.PIPE` as "not captured". Corrected to accept capture-then-`communicate()`.
3. My `test_inline_c_children_pin_the_repository` flagged `test_harness_integrity.py` for spawning
   un-pinned throw-away children. That is by design for probe files; the check now excludes
   `tests/harness/`.
4. Three of my inject-fix passes iterated because my gate's token check (`stderr`/`stdout` in the
   message) did not match my own fix wording. Fixed both sides rather than loosening the gate.

## Risk

| Finding | Severity | Reachability | Impact |
|---|---|---|---|
| SG-01 | High | any multi-checkout, CI cache, or stale editable install | crash/recovery evidence can come from code other than the candidate, undetectably; combined with XPASS-conversion it yields permanent false green |
| SG-03 | Medium | future edit removing one corroborating line | rc==1 assertions silently become import-failure passes |
| SG-04 | Low | present | undiagnosable child failures |
| SG-05 | Low | present | F10 does not meet Issue #45's stated acceptance requirement |

No product-behaviour defect is claimed. These are evidence-integrity defects.

## Recommended action

1. **SG-01 / SG-05 (highest):** have `_crash_child` write `arion.__file__` to the case directory and
   have `crash_append_duplicate` compare it to its own `arion.__file__`, returning an explicit
   `child_imported_other_tree` result on mismatch. **Land this before any F-gate is XPASS-converted.**
   Agent 6 owns `scripts/audit_issue18_repro.py`; the patch is provided for them.
2. **SG-03:** add the child's stdout to every `rc == 1` assertion message (7 sites).
3. **SG-04:** stop routing child stderr to `DEVNULL`; capture it and include it in failures.
4. Carry round-1 recommendations unchanged (FG-01 gate protection, FG-03 vacuous assertions,
   FG-04 positive control, FG-05 strict config, FG-08 explicit outcome field).

## Integration

**Files Agent 6 must touch** (test-only):

| File | Change |
|---|---|
| `scripts/audit_issue18_repro.py` | `_crash_child` writes `arion.__file__`; `crash_append_duplicate` asserts it |
| `tests/test_ceiling_cross_process.py` | rc==1 message carries child output |
| `tests/test_multi_process_scheduler.py` | 2 × rc==1 message; 1 × stderr capture |
| `tests/test_reservation_cross_process.py` | rc==1 message |
| `tests/test_reservation_restart.py` | 2 × rc==1 messages |
| `tests/test_telemetry_restart.py` | stderr capture + rc==1 message |
| `tests/test_cli_scheduler_watch.py` | stop discarding stderr |
| round-1 files | unchanged from my round-1 report |

`tests/harness/test_subprocess_gate_integrity.py` is **new** and isolated (86 cases at this SHA).
The combined patch applies cleanly with `patch -p1` to `77dad38`/`fc5954a`.

**Compatibility concern:** the F10 attestation changes the *shape* of a case result
(new `child_imported_other_tree` key, and the child writing one extra file into the case
directory). Any consumer that assumes a fixed result schema must tolerate the new key. I saw no
such consumer at this SHA; the gate reads only `reproduced`, `skipped`, and `child_returncode`.

**Canonical-SHA note:** when Agent 1 publishes the canonical branch, the subprocess register must
be re-run against it. The register is keyed by file name and function, so it transfers; the
`3195 passed` figure does **not** transfer and must not be quoted for a candidate SHA.

## Limitations

- No canonical candidate SHA existed when this ran. All results are `fc5954a`-scoped.
- I did not execute every subprocess gate on every platform. Symlink- and `fork`-dependent
  behaviour was not exercised on a non-Linux host.
- SG-01's demonstrated split-brain used an intentionally constructed divergent copy. I did not
  observe a real CI incident of this class; the claim is that the gates *cannot detect* one, which
  is proven, not that one occurred.
- The `--strict-markers` recommendation from round 1 is unrelated to this round's subject area and
  was not re-tested here.
- No GitHub Actions run exists on any branch, so nothing in this report is CI evidence.

## Verdict

**PORT AS REQUIREMENT** (SG-01/SG-05), **PORT PATCH** (SG-03/SG-04).

SG-01 is the only release-gating item in this round: without import attestation, Issue #45's F10
acceptance requirement ("demonstrate the intended child import") is unmet, and converting any
XPASS gate would create permanent false green. SG-03 and SG-04 are cheap diagnostic hardening.
SG-02 is explicitly **NOT REPRODUCED** and should not appear on anyone's defect list.

For Agent 28: when judging the candidate, require an explicit statement that the F-gates were
converted **after** the import attestation landed, and re-run the F10 gate with
`PYTHONPATH` pointed at a different checkout — it must fail, not pass.
