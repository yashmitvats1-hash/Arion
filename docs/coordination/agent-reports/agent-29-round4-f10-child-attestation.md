# Agent 29 — Round 4: F10 Child-Tree Attestation (fail-hard contract + controls)

## Identity

| Field | Value |
|---|---|
| Agent | 29 — test-harness integrity |
| Date/time | 2026-12-05, ~04:15–05:20 UTC |
| Working branch | `arena/b5b8fb28-arion` |
| **Exact HEAD inspected** | `85f2eda42afc0b487872603c1863691a6eafbfd7` |
| Base SHA | `77dad38ed05e4992a471f86c205a626e96ab81a0` |
| Production tree | `arion/` byte-identical to base — **no production edits** |
| Assignment | Issue #61, Agent 29 row + exit criterion 4 |
| Environment | Python 3.11.2, pytest 9.2.0, Linux x86_64, offline |

**Canonical candidate SHA: NOT PUBLISHED.** `git ls-remote --heads origin | grep candidate/reliability`
returned nothing at audit time. Agent 6 had not created the branch. Every result here is
`85f2eda`-scoped and **must not be quoted for the candidate**.

This round's deliverable does not depend on the candidate: it is a contract plus controls that
Agent 6 ports into the candidate and that then become candidate-verifiable.

## Mission and scope

Issue #61, Agent 29:

> "Coordinate with Agent 6 to implement child-tree attestation: child records actual
> `arion.__file__`, parent compares it to expected candidate tree, foreign-tree import fails, and
> intended crash marker/exit code/durable external-state checks still prove the target ran.
> Provide a positive and foreign-tree negative control; verify no swallowed exit code or
> setup/import false-green. Test-only; no production edits."

Exit criterion 4: *"F10 child import attestation proves the intended source tree and intended
crash point."* Finding: *"A foreign-tree import or setup failure must fail the gate."*

Constraints honoured: test-only; no production code; no shared gate edited in the repository; no
merge; no force-push.

## Files inspected

`scripts/audit_issue18_repro.py` (`_crash_child`, `crash_append_duplicate`, `CrashAfterAppend`,
`main`), `tests/test_issue18_audit_regressions.py` (gate body, `DEFECT_GATES`),
`tests/harness/*` (mine), and every subprocess spawn site re-checked from round 2.

## Method

1. **Read the exact defect**: the probe returns `{"reproduced": False, ...}` when the child
   misbehaves; the gate asserts `not result["reproduced"]`. Setup failure is therefore
   **pass-shaped**.
2. **Built the contract as executable code** (`tests/harness/f10_child_attestation_contract.py`)
   with a four-part proof: attestation → same-tree compare → crash marker → durable external state.
3. **Built 12 controls** (`tests/harness/test_f10_child_attestation.py`): 1 positive, 5
   single-cause negatives, plus checks on the real gate.
4. **Validated against the real probe** on a disposable copy: applied the fail-hard contract to
   `scripts/audit_issue18_repro.py` and ran foreign-tree and setup-failure sabotages.
5. **Discovered a defect in my own round-1 fix** (below) with a 2×2 control, and corrected it.
6. **Full-suite positive control** on a pristine tree + all round-1/2/4 fixes.

## Findings

### RC-1 — CONFIRMED (High, **correction to my own round-1 report**): a try/except inside an `xfail` test does not protect the gate

My round-1 report (FG-01) recommended:

```python
try:
    result = probe(_root(tmp_path))
except Exception as exc:
    pytest.fail(...)
```

**That fix does not work.** `pytest.fail()` raises `Failed`, which is an exception, and the
`@pytest.mark.xfail` decorator absorbs *any* exception. I re-ran the round-1 patch in round 4 and
the gate still reported **XFAIL** for a foreign-tree child.

Proven with a 2×2 control (`/tmp/sem`, 4 tests):

| Shape | Result |
|---|---|
| A: `@xfail` + try/except + `pytest.fail` | **XFAIL** (absorbed) |
| B: `@xfail` + try/except + `raise AssertionError` | **XFAIL** (absorbed) |
| C: no decorator + `pytest.fail` on harness error | **FAILED** ✔ |
| D: no decorator + `pytest.xfail()` on reproduction | **XFAIL** ✔ |

The only shape that distinguishes "harness broke" from "defect observed" is **no decorator plus an
imperative `pytest.xfail()` on the branch that saw the defect**.

I have corrected `tests/harness/test_harness_integrity.py` so it no longer accepts a try/except as
sufficient evidence, and supplied the working gate rewrite.

### RC-2 — CONFIRMED (High): F10 does not attest its child's source tree

`_crash_child` does not report `arion.__file__`; `crash_append_duplicate` does not compare one.
Round 2 (SG-01) proved parent and child can execute different trees undetected. Exit criterion 4
is therefore unmet at this SHA.

### RC-3 — CONFIRMED (High): F10 setup failure is pass-shaped, not fail-hard

```python
if child.returncode != 86 or not (root / "crash-signal.txt").exists():
    return {"reproduced": False, ...}          # gate reads this as PASS
```

Issue #61 requires this to *fail*. Returning a negative result is the defect.

### RC-4 — CONFIRMED (Low): the gate interprets only two result keys

`test_issue18_desired_invariant` reads `reproduced` and `skipped`. Any provenance evidence the
probe reports (`child_imported_other_tree`, `child_returncode`, stderr) is silently discarded, so a
richer result cannot rescue the gate — the probe must raise.

### RC-5 — NOT REPRODUCED: swallowed exit codes and missing target-execution markers

Re-verified from round 2 with no change: every deliberate `os._exit` emits a JSON marker first or
leaves asserted durable state. F10 pins exit 86 **and** a marker file **and** `after_crash ==
"BASEA"`. No gate treats a bare exit code as the sole evidence. No new gate written for a
non-defect.

## Evidence

### The contract's four-state behaviour (validated against the real probe)

Applied to a disposable copy of `scripts/audit_issue18_repro.py`:

| Scenario | Result |
|---|---|
| **Positive control** — honest child | `reproduced: true` — defect still reproduced, exit 86, `BASEA`, 0 recovery records |
| **Foreign tree** — child reports `/some/other/checkout` | `FAILED` — `HarnessIntegrityError: F10 crash child imported a foreign source tree: child=/some/other/... parent=/tmp/final/...` |
| **Setup failure** — child cannot import | `FAILED` — `HarnessIntegrityError: F10 crash child produced no attestation ... rc=1 stderr=Traceback...` |
| **Honest baseline** — all gates | `12 xfailed` with descriptive reasons (`F10: baseline defect observed (...)`) |

The honest case still xfails because the baseline defect is genuinely present; only a *fixed*
defect produces a pass, and only a *broken harness* produces a failure. That is the required
distinction.

### Controls module

```
tests/harness/test_f10_child_attestation.py ..........F.
11 passed, 1 failed
```
The single failure is the reality check for RC-3
(`test_current_f10_returns_pass_shaped_result_on_setup_failure`), which goes green when Agent 6
lands the fix. It is a plain assert, not a strict xfail, so it cannot silently disappear.

### Full-suite positive control

Pristine `77dad38` + rounds 1/2/4 patches + harness modules:

```
3212 passed, 2 skipped, 12 xfailed in 181.51s   exit 0
```

With the R4 patch alone (F10 contract + gate rewrite), 3199 passed and the remaining 13 failures are
the untouched round-1/2 findings — confirming the R4 change is independently mergeable.

### Artifacts

- `docs/coordination/agent-evidence/agent-29/agent-29-f10-failhard-contract.patch` (91 lines, R4 only)
- `docs/coordination/agent-evidence/agent-29/agent-29-combined-fixes-r1-r2-r4.patch` (15 files)
- `tests/harness/f10_child_attestation_contract.py` — reference implementation
- `tests/harness/test_f10_child_attestation.py` — 12 controls

## Risk

| Finding | Severity | Reachability | Impact |
|---|---|---|---|
| RC-1 | High | my round-1 recommendation was adopted | a "protected" gate that still reports XFAIL for harness breakage; false assurance |
| RC-2 | High | any multi-checkout / stale install | F10 evidence may describe code other than the candidate |
| RC-3 | High | present | a child that never started is recorded as "defect not reproduced" |
| RC-4 | Low | present | richer provenance is ignored |

## Recommended action (exact port instructions for Agent 6)

**Order matters.** Do RC-1 and RC-3 before converting any gate.

1. **`scripts/audit_issue18_repro.py`**
   a. Add `HarnessIntegrityError(AssertionError)`.
   b. In `_crash_child`, first statement: import `arion`, write
      `child-attestation.json` = `{"arion_file": arion.__file__, "pid": os.getpid()}`.
   c. In `crash_append_duplicate`, replace the `return {"reproduced": False, ...}` branch with
      **three raises**: no attestation → `HarnessIntegrityError`; `realpath` mismatch →
      `HarnessIntegrityError` "imported a foreign source tree"; wrong exit code / missing marker /
      `after_crash != "BASEA"` → `HarnessIntegrityError` "did not reach the intended crash point".
2. **`tests/test_issue18_audit_regressions.py`**
   d. Remove `@pytest.mark.xfail(...)` from `test_issue18_desired_invariant`.
   e. Wrap the probe call: `except Exception as exc: pytest.fail(f"{finding}: harness integrity
      error: {type(exc).__name__}: {exc}")`.
   f. Replace `assert not result.get("reproduced")` with
      `if result.get("reproduced"): pytest.xfail(f"{finding}: baseline defect observed")`.
3. **Do not convert any F-gate to an ordinary pass until (a)–(f) are in place** and the F10 gate
   has been observed to fail under a foreign-tree child.

The reference patch applies with `patch -p1` and is validated by the controls module.

## Integration

**Agent 6 owns both files.** My changes are reference patches plus isolated tests; I did not edit
`scripts/audit_issue18_repro.py` or the shared gate in the repository.

**Compatibility concern:** the gate rewrite changes the F-xfail *reason strings* (now
`"F10: baseline defect observed (...)"` instead of the generic decorator reason). Agent 2's
traceability matrix keys on node IDs, which are unchanged. Agent 27's CI manifest must not
require the old reason text.

**For Agent 23:** the attestation is the shared artifact you asked to coordinate on. The contract
returns `CrashEvidence` with `attestation.arion_file`, `marker_present`, `external_state`,
`returncode`; use `verify_crash()` rather than re-implementing the comparison.

**For Agent 27:** the release-gate manifest should assert that a deliberate foreign-tree sabotage
makes F10 fail. A gate that has never been observed to fail is not evidence.

## Limitations

- No canonical candidate SHA existed. All results are `85f2eda`-scoped; the patch has **not** been
  run against the candidate and must be re-validated there.
- I validated the contract against the **real** probe on a disposable copy, not by editing the
  repository (`Agent 6` is the sole production writer). The sabotage runs therefore used
  `/tmp` trees.
- `realpath` comparison assumes the parent and child resolve the same filesystem view. A container
  where the candidate is bind-mounted at a different path would need the expected path supplied
  explicitly rather than derived from `arion.__file__`.
- Symlink semantics in `assert_same_tree` were tested on Linux only.
- No GitHub Actions run exists; **nothing here is CI evidence**.

## Verdict

**PORT AS REQUIREMENT** (RC-1, RC-2, RC-3) · **PORT PATCH** (RC-4).

RC-1 is the most important item in this report because it is a **correction to my own round-1
deliverable**: the fix I recommended does not work, and had Agent 6 applied it, the gate would
still have reported XFAIL for harness breakage while appearing protected. The corrected shape is
proven by a 2×2 control.

For Agent 28: exit criterion 4 should not be marked satisfied on the strength of an attestation
that merely *exists*. Require the observable — a foreign-tree sabotage must make the F10 gate fail,
and the honest case must still xfail. Both runs are in this report and take under a second.
