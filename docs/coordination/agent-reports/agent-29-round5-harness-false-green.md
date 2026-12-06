# Agent 29 — Round 5: Harness False-Green Audit on the Frozen Pin

## Identity

| Field | Value |
|---|---|
| Agent | 29 — test-harness integrity |
| Date/time | 2026-12-06 |
| Working branch | `arena/b5b8fb28-arion` |
| My report SHA | `16a0095597e82d124e0eb44505342269396c5737` (round 4 tip) |
| **Frozen validation SHA tested** | `5c505a413de867d485a53ad8d66da5bd097cb9c2` |
| Frozen tree | `5410763bd0b4` |
| Frozen ref | `candidate/reliability-2026-12-05` (read-only; never moved) |
| Base `main` | `77dad38ed05e4992a471f86c205a626e96ab81a0` |
| Environment | CPython 3.11.2, Linux x86_64, pytest 9.2.0, editable install, disposable copies under `/tmp` |
| CI | **none** — the pin has no commit checks. Local pytest is not CI. |
| Release state | unchanged: **HOLD / NOT READY** |

The `tests/harness/` work from my rounds 1–4 is **not present on the pin**; the candidate was
assembled from PR #30 and PR #31. Everything in this report was produced on disposable copies of
the frozen tree, not on my branch, except where stated.

## Mission and scope

Issue #78, Agent 29: *"own the harness false-green audit and propose minimal test-only corrections
for child-import attestation, startup failure, symlink false-skip and hanging reads. Do not change
shared gates without Agent 1's written ownership decision."*

Constraints honoured: **no production edits**; no shared gate edited in the repository; no edit to
the frozen ref; test-only proposals delivered as a patch for Agent 1's ownership decision. Because
both corrected files are shared fixtures/gates, I have **not** committed corrections into this
branch — only the isolated `tests/harness/` module and the patch.

## Verification of Fresh-06's findings

Fresh-06 (PR #65) reported six corrections to my round-2 register and several pin-specific defects.
I checked each against the frozen tree rather than accepting them.

| Fresh-06 claim | My verdict | Evidence |
|---|---|---|
| **CSHI-03** scheduler-watch gate passes with a child that cannot start | **CONFIRMED** | Forced CLI `main()` to raise at startup; `test_watch_follow_is_read_only` → `1 passed`. The gate asserts only that registry state is unchanged, which a child that never ran satisfies trivially. |
| **CSHI-07** Agent 29's PYTHONPATH oracle does **not** trip the pin's F10 gate | **CONFIRMED — my round-2 claim was overstated** | `PYTHONPATH=/tmp/foreign` against the pin's F10 → `1 passed`. The pin pins `sys.path` and compares `realpath` in `_attest_child_tree`, so a bare `PYTHONPATH` cannot relocate the child. My round-2 "oracle" tested *my* harness shape, not the pin's. Corrected below. |
| **CSHI-04** `test_lock_fairness_subprocess.py` hangs | **PARTIALLY CONFIRMED** | With the worker killed before its marker: `_read_json`'s deadline fires and the tests **FAIL** in 0.7 s. The durable read loop is bounded. The real hazard is the *surviving* child: after a failed `_read_json`, `proc.terminate()` then a blocking `proc.wait()` on a live non-terminating child is unbounded. Narrower than reported. |
| **SHI-01 / CSHI-01** only 10 of 86 child-spawning tests attest the import | **CONFIRMED** | `_attest_child_tree` covers F10 only; the other spawn sites (`tests/test_*_cross_process*`, `_scheduler_*_worker`) pin `sys.path` but never compare trees. |
| Agent 29's round-2 register contained 6 errors | **ACCEPTED IN PART** | See §Corrections. |

## Findings

### CH-01 — CONFIRMED (High): a containment gate has never executed on any platform

`tests/conftest.py::sandbox` already creates `sandbox/escape.txt` as a symlink. The gate then does:

```python
link = sandbox / "escape.txt"
try:
    link.symlink_to(outside)
except OSError:
    pytest.skip("symlinks not supported on this platform")
```

The second `symlink_to` raises `FileExistsError` on **every** platform, which is caught as
"symlinks not supported". Result:

```
$ pytest tests/test_capabilities.py::test_escape_via_symlink_blocked -v
tests/test_capabilities.py s                                               [100%]
1 skipped
```

Symlinks are fully supported here. **This read-containment gate is skipped unconditionally** and
has been counted as "2 skipped" in every suite report since the baseline.

Positive control: containment itself works. With a name the fixture has not consumed, the
capability rejects the escape:

```
path escapes sandbox: 'escape-fresh-target.txt'
```

So this is purely a harness defect — the product behaviour is correct and untested.

### CH-02 — CONFIRMED (High): startup failure is pass-shaped in the operator CLI gate

`test_watch_follow_is_read_only` spawns `arion.interfaces.cli ... watch --follow`, routes stderr to
`DEVNULL`, never reads the exit code, and asserts only `after == before`. A child that dies at
startup changed nothing, so the assertion holds.

Verified: injecting `raise RuntimeError` at CLI `main()` → gate reports `1 passed`.

This is exit-criterion 6 territory: an operator-state gate that passes while nothing ran.

### CH-03 — CONFIRMED (Low, narrower than reported): child termination is unbounded

`_read_json` has a correct deadline, and a dead child fails fast (measured: 0.7 s). But on the
failure path the helper calls `proc.terminate()` followed by a blocking `proc.wait()`; a live child
that ignores `SIGTERM` blocks the gate indefinitely. No test currently triggers it; it is a latent
hang, not a reproduced one. I have **NOT REPRODUCED** the reported hang as such.

### RC-6 — CONFIRMED (High, pin-specific): dormant strict-xfail hatch re-absorbs breakage

The pin routes probes through `_run_probe`, which calls `pytest.fail` on any exception — correct,
and it works for the **FIXED** gates (I confirmed: breaking a production helper turns six
`test_issue18_fixed_invariant` nodes red).

But the **UNFIXED** gate still carries the absorbing decorator:

```python
@pytest.mark.xfail(reason="...", strict=True)
@pytest.mark.parametrize("probe,finding,invariant", UNFIXED_GATES)
def test_issue18_desired_invariant(...):
    result = _run_probe(probe, finding, _root(tmp_path))
```

`FIXED_GATES` is empty on the pin, so the hazard is **dormant** — and Issue #78 finding 8 reports
that dormancy as the problem ("empty `UNFIXED_GATES` makes strict-xfail coverage dormant"). Deleting
the list without deleting the decorator is the trap. Verified: re-adding one defect with a broken
dependency reproduces the original false green —

```
XFAIL tests/.../test_issue18_desired_invariant[F09-sim]
1 xfailed in 0.05s          # harness was broken; reported as an expected failure
```

`_run_probe`'s `pytest.fail` is absorbed by the decorator exactly as in round 1.

### RC-7 — NOT REPRODUCED: F10 attestation on the pin is sound

Agent 6 ported a **better** attestation than I proposed: `_attest_child_tree` compares the child's
`realpath` against **both** the parent's `arion.__file__` **and** a harness-tree anchor
(`_REPO / "arion" / "__init__.py"`), and raises `RuntimeError` on a missing marker (setup failure)
or a mismatch. The dual anchor closes a hole in my design (a parent itself imported from the wrong
tree). This finding is closed in the candidate's favour.

## Evidence

**CH-01**
```
pytest tests/test_capabilities.py::test_escape_via_symlink_blocked -v   ->  1 skipped
python -c "second symlink_to raises: FileExistsError"                  ->  confirmed
positive control (fresh name)                                          ->  CapabilityError
```

**CH-02**
```
inject: raise RuntimeError at cli.main()
pytest tests/test_cli_scheduler_watch.py::test_watch_follow_is_read_only ->  1 passed
```

**RC-6 / dormancy**
```
break a probe dependency                        -> XFAIL (exit 0)   [absorbed]
break a production helper, FIXED gates          -> 6 FAILED         [correct]
```

**Bidirectional control for the new gates** (`tests/harness/test_pin_harness_integrity.py`):

| Tree | Result |
|---|---|
| pin as shipped | `5 passed, 3 failed` — CH-01, RC-6, false-skip |
| pin + round-5 correction patch | **`8 passed`** |
| corrected symlink gate, executed | **`1 passed`** (was `1 skipped`) |

## Corrections to my own previous work

Recorded because Issue #78 requires reproduced/contradicted/inconclusive verdicts, including on
prior agent claims.

1. **My round-2 "PYTHONPATH oracle" claim was overstated (CSHI-07).** I stated that pointing
   `PYTHONPATH` at another checkout would make an unattested gate unreliable. Against the pin's F10
   this does **not** trip — the pin pins `sys.path` and compares real paths. The claim holds only for
   gates that fail to pin. Downgraded to: *an unattested gate is blind to a foreign tree whose
   resolution differs from the parent's; a `PYTHONPATH` alone may not achieve that.*
2. **My round-2 note that `stderr=subprocess.PIPE` counts as "not captured"** was wrong (I fixed it
   mid-round; Fresh-06 correctly flagged the earlier draft).
3. **My round-1 `try/except → pytest.fail` fix** was already corrected in round 4 (RC-1); the pin
   independently reached the same conclusion via `_run_probe`.
4. **`test_capabilities.py` skip** — I reported the baseline as "2 skipped" in rounds 1–4 without
   establishing that one of those skips was a permanently-dead containment gate. That was an
   evidence-quality miss on my part: I treated the skip count as benign. It is not.

## Risk

| Finding | Severity | Reachability | Impact |
|---|---|---|---|
| CH-01 | High | every run, every platform | read-containment gate has never executed; a regression in symlink containment would be invisible |
| RC-6 | High | on any re-opened defect | restores the original false-green for the UNFIXED list |
| CH-02 | High | present | operator CLI gate passes when the CLI never started |
| CH-03 | Low | latent | possible indefinite hang on a non-terminating child |
| RC-7 | — | closed | F10 attestation is sound on the pin |

## Recommended action (test-only, for Agent 1 ownership decision)

1. **CH-01.** Use a fresh target name and only skip when the link genuinely could not be created
   *and* the path does not exist. Patch provided. Verified: gate flips `skipped → passed`.
2. **RC-6.** Delete the `@pytest.mark.xfail` decorator over `UNFIXED_GATES` and convert the body to
   an imperative `pytest.xfail()` on the reproduction branch only. Patch provided. This is the same
   shape Agent 6 already uses for the fixed list.
3. **CH-02.** Assert the child started: capture `returncode`, or require a startup marker line,
   before asserting "unchanged state".
4. **CH-03.** Replace blocking `proc.wait()` on the failure path with a timeout plus `kill()`.
5. **Do not** delete `UNFIXED_GATES` as a "cleanup" (Issue #78 finding 8). Keep the mechanism, fix
   the shape — the mechanism is what makes a re-opened defect visible.

## Integration

**Files the corrections touch — both are shared, so this needs Agent 1's written decision:**

| File | Correction |
|---|---|
| `tests/conftest.py` | either stop pre-creating `escape.txt`, or the test uses a fresh name |
| `tests/test_capabilities.py` | fresh target name + genuine skip condition |
| `tests/test_issue18_audit_regressions.py` | remove absorbing decorator; imperative xfail |
| `tests/test_cli_scheduler_watch.py` | assert child startup |
| `tests/test_lock_fairness_subprocess.py` | bounded termination |

I have **not** edited any of these in the repository. Patch:
`docs/coordination/agent-evidence/agent-29/agent-29-round5-pin-corrections.patch` (43 lines,
applies with `patch -p1` to a clean pin checkout; validated).

My own contribution to this branch is isolated: `tests/harness/test_pin_harness_integrity.py`
(8 gates, no shared-fixture edits).

**Coordination with Fresh-06/07:** I agree with SHI-01 on scope. My recommendation is *not* to
attest all 86 spawn sites — that is a large diff for marginal gain. Attest where a foreign tree
would change the verdict: F10 and any gate whose child performs a mutation. Fresh-06's `76/86` is
the correct measurement; the remediation should be ranked, not uniform.

**For Agent 2/27:** the corrected symlink gate changes the pin's skip accounting from `2 skipped`
to `2 skipped, 1 of which becomes a pass`. The release manifest must reflect that this gate was
never executed before.

## Limitations

- No canonical *new* SHA exists yet; all results are against the frozen pin `5c505a41` and
  disposable copies.
- CH-02's sabotage was an injected exception at CLI entry, not a realistic packaging failure; the
  conclusion (no startup assertion) does not depend on the mechanism.
- CSHI-04 was **not** reproduced as a hang; I found a narrower latent hazard. I did not attempt a
  SIGTERM-ignoring child.
- I did not run the full suite on the pin myself; Fresh-06 reports `2794 passed, 3 skipped` and I
  did not independently re-run it, so I do not adopt that number.
- Linux only. Windows/macOS symlink semantics were not exercised.
- No GitHub Actions run exists; **nothing here is CI evidence**.

## Verdict

| Item | Verdict |
|---|---|
| CH-01 symlink false-skip | **FAIL — PORT PATCH** |
| CH-02 startup false-green | **FAIL — PORT PATCH** |
| RC-6 dormant xfail hatch | **FAIL — PORT PATCH** |
| CH-03 unbounded termination | **PORT PATCH (low)** — reported hang NOT REPRODUCED |
| RC-7 F10 child-import attestation | **PASS on the pin** — closes round-4 RC-2/RC-3 |

Child-import attestation is **no longer a release blocker on the pin**; the remaining blockers in my
lane are CH-01, CH-02 and RC-6, all three test-only and each verified in both directions.

For Agent 28: CH-01 is the one to press on. A gate that has never executed should not be listed as
a passing containment check, and its `skipped` status should not be counted alongside genuine
platform skips.
