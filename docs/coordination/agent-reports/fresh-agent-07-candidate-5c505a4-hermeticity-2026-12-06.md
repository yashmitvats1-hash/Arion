# Fresh-07 — Round 3: candidate `5c505a4` hermeticity, node-ID drift and harness-control validity

**Fresh-Agent ID:** `Fresh-07` (PR #75) · **Assignment:** Issue #77 §4 Fresh-07 (hermetic environment / false-skip reproducibility), candidate-specific phase authorised by the Issue #61 and Issue #77 coordinator updates of 2026-12-06T05:59Z.
**Priority row:** "Critical — Subprocess and test-harness integrity (27, 29, Fresh-06, Fresh-07)".
**Date:** 6 December 2026 (UTC) · **Branch:** `arena/ee8993ae-arion` · **Report-only. No production code changed.**

| Field | Value |
|---|---|
| **Candidate (source) SHA tested** | `5c505a413de867d485a53ad8d66da5bd097cb9c2` (`candidate/reliability-2026-12-05`) |
| Candidate tree / `arion` / `tests` | `5410763bd0b46dab426bc28cceed0862cefd1d25` / `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709` / `bba9a3b9de9310f3cd79cc826ae6cd0d73ce9335` |
| Report commit | recorded in `agent-evidence/fresh-agent-07/candidate-5c505a4/report-commit.txt` and the PR #75 description |
| Isolation | `git archive <sha> \| tar -x` into `/tmp/cand`; the source repo was never written; **only my own scripts/tests were overlaid** (none in `tests/`) |
| Environment | Linux x86_64, 2 CPUs, CPython **3.11.2**, pytest **9.2.0**, git 2.39.5 |
| CI on this SHA | **none** — `check-runs = 0`, combined status `pending` with **`total_count = 0`** (that is GitHub's "no statuses", not a queued run), **0** workflow files at the SHA |
| Release state | **HOLD / NOT READY** — and see F07-3.2: the candidate is **red** in the normal installed mode |

---

## 1. Pin verification and lineage (independent)

Evidence: `candidate-5c505a4/lineage-and-status-2026-12-06.txt`.

- Ref exists and points at the pinned SHA: `5c505a413de867d485a53ad8d66da5bd097cb9c2 refs/heads/candidate/reliability-2026-12-05`. ✅
- Behind `main`: **0**. `d03f4b02` and `e0905fd` are both ancestors. ✅
- **Commit counts do not all reproduce:**

| Coordinator statement | Measured here |
|---|---|
| 61 commits ahead of `main` | GitHub compare `ahead_by = 61` ✅ **but** `git rev-list --count main..C = 159`; `--first-parent = 38` |
| 0 commits behind `main` | 0 ✅ |
| 13 commits after `d03f4b02` | `rev-list = 111`; `--first-parent = 38` ❌ not reproducible |
| 9 commits after `e0905fd` | `rev-list = 107`; `--first-parent = 38` ❌ not reproducible |
| "no further `arion/**` changes after `e0905fd`" | **0 files** changed in `arion/`; 3 test files changed ✅ **substance confirmed** |

So the *substantive* claim (the last increment is evidence/test/config only) is true, while two of the four counts are not reproducible by any method I tried. The branch also carries **15 merge commits not in `main`**, which is why "ahead" differs between counting methods. **Recommendation for Agent 1:** state the counting basis explicitly (`--first-parent` vs full DAG) and publish the tree hashes above as the identity of what everyone is testing.

---

## 2. Full suite on the pinned SHA — the headline result

Invocation (the one proposed in round 2, counts always printed):

```
python -m pytest -o addopts="" -q -p no:cacheprovider -rA
```

**Result on an isolated export of `5c505a4` with an editable install:**

```
1 failed, 2793 passed, 3 skipped in 230.00s
exit 1
```

- Failing node: `tests/test_f10_child_import_attestation.py::test_f10_standalone_script_that_cannot_import_fails_loudly`
- 3 skips: `tests/smoke/test_live_provider.py:265` (legitimate, no credentials) · `tests/test_capabilities.py:53` (F19-10 **false** skip — §5) · `tests/test_issue18_audit_regressions.py:87` (**"got empty parameter set"** — empty `UNFIXED_GATES`); 0 xfail, 0 xpass.
- Log: `candidate-5c505a4/suite-candidate-5c505a4-editable.log`.

**Reconciliation with the published figure.** Agent 2's local `2,794 passed, 3 skipped, 0 xfailed` is exactly this run with that one test passing (2793 + 1 = 2794). The difference is the install mode: the control fails when `arion` is importable from anywhere outside the checkout, and passes when nothing is installed (§3). Both numbers are local, neither is CI, and **they are not interchangeable** — which is precisely the pooling hazard Issue #77 §3 rule 6 forbids. In the mode a CI job would normally use (installed package), the candidate's suite is **red**.

---

## 3. F07-3.2 — **CONFIRMED**: a release-critical harness control is environment-dependent

`tests/test_f10_child_import_attestation.py::test_f10_standalone_script_that_cannot_import_fails_loudly` asserts
`"reproduced" not in out.stdout` after running `scripts/audit_issue18_repro.py` **without** `PYTHONPATH`. Its premise is
that the standalone script *cannot import the candidate*.

| condition (same tree, same command, same cwd) | observed |
|---|---|
| editable install present (`pip install -e . --no-deps`) | **1 failed**, exit 1 — the script imported `arion`, printed a verdict, and the assertion fired |
| `pip uninstall arion`, nothing else changed | **1 passed**, exit 0 |

Evidence: `candidate-5c505a4/attestation-control-two-condition-2026-12-06.txt`.

The intent of the control is right (an import failure must not print a verdict), but it **assumes** rather than
**forces** the no-import condition, so it encodes the runner's install state into the gate. Consequences:

- on this SHA the gate result is a function of the environment, not of the candidate;
- the published "green" suite was produced in the uninstalled mode;
- a CI job that installs the package — the normal, and the *only* reproducible, mode — goes red here.

**Minimal remediation (test-only, Agent 6/29 to own):** force the precondition instead of assuming it — e.g. run the
child with a scrubbed interpreter (`-S`, no site-packages on `PYTHONPATH`, `PYTHONNOUSERSITE=1`, empty `PYTHONPATH`,
cwd outside the checkout) and assert the *specific* failure surface (non-zero exit **and** no `reproduced` key), or
assert on the child's own attestation file rather than on importability. I have not implemented it; it is outside my
write scope.

## 4. Environment matrix at the pinned SHA vs `main`

`hermetic/matrix-candidate-5c505a4.txt` (18 cases; the candidate's F10 node is now
`tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F10-crash-append]`, an **ordinary** test).

| case | environment | `main@77dad38` | `candidate@5c505a4` |
|---|---|---|---|
| C1 | editable, no `PYTHONPATH` | `1 xfailed`, child = tree | `1 passed`, child = tree |
| C2 | no install, no `PYTHONPATH` | **`1 failed`, child IMPORT-FAILED** | **`1 passed`, child = tree** ✅ environment dependence **fixed** |
| C3 | no install, `PYTHONPATH=tree` | `1 xfailed` | `1 passed` |
| C4 | no install, `PYTHONPATH=` same-SHA foreign copy | `1 xfailed`, **child = foreign** | `1 passed`, **child = tree** ✅ shadowing defeated |
| C5 | editable, `PYTHONPATH=` same-SHA foreign copy | `1 xfailed`, **child = foreign** | `1 passed`, **child = tree** |
| C6 | wheel install, cwd **outside** the checkout | `1 xfailed` (false green) | **`1 failed`** — fails closed, see below |
| C7 | wheel install, checkout mutated after install | `1 xfailed`, parent ≠ child | `1 passed`, parent = child = mutated checkout ✅ |
| C9 | no install, `PYTHONPATH=` PR #30 tree | `1 failed` (verdict flipped) | `1 passed`, child = tree ✅ |
| A1/A2 | foreign same-SHA / PR #30 on `PYTHONPATH`, F10 node | — | `1 passed`, child = tree |
| A3/A4 | attestation controls file, editable / no install | — | **`1 failed, 6 passed`** / `7 passed` (§3) |
| X1 | **pre-candidate** node ID `…test_issue18_desired_invariant[F10-crash-append]` | exists | **exit 4, "no tests ran"** (§6) |
| X2 | candidate node ID `…test_issue18_fixed_invariant[F10-crash-append]` | — | `1 passed` |

Interpretation. Agent 6's `_child_env()` pins the checkout into the child's `PYTHONPATH`, and `_attest_child_tree()`
compares child / parent / harness trees. Measured effect: **the environment dependence I reported in round 2 for the
F10 path is gone** — the child now imports the tree under test in every environment I could construct, including the
no-install and foreign-`PYTHONPATH` cases that produced a false green on `main`. That is a real improvement and I
state it as such.

**F07-3.4 — residual split, failing closed (C6).** With a non-editable wheel installed and pytest started from
*outside* the checkout, the parent imports `site-packages` while the child imports the checkout, and the probe raises:

```
RuntimeError: crash child imported another tree:
  {"parent_tree": ".../site-packages/arion/__init__.py",
   "child_tree":  ".../tree-main/arion/__init__.py",
   "harness_tree":".../tree-main/arion/__init__.py"}
```

Two observations: (a) **failing closed is correct** — no false green, which is the property Agent 29 demanded;
(b) the wording names the child as the offender when here the *parent* is the outlier, and the situation is legal
(`pip install .` + run pytest elsewhere). Recommendation: keep the refusal, name which import disagrees, and route
CI to the documented invocation (editable install, or `PYTHONPATH=<checkout>`, pytest started inside the checkout).

## 5. F07-3.5 — **CONFIRMED**: the F19-10 false skip still exists on the pinned candidate

Full-suite skip #2 is `tests/test_capabilities.py:53: symlinks not supported on this platform`. Re-ran my four
controls against the candidate tree (`candidate-5c505a4/symlink-controls-candidate-2026-12-06.txt`), all PASS:

| control | observed |
|---|---|
| positive — containment denies the escape | `CapabilityError: path escapes sandbox: 'escape.txt'` |
| positive — legitimate in-sandbox read still works | read of `notes.txt` succeeds |
| negative — second `symlink_to` raises `OSError` | `FileExistsError` → the skip branch is taken |
| negative — platform does support symlinks | `link.is_symlink() = True` |

So the security property holds at this SHA and the skip message is false. It remains a *release-accounting* defect:
a security gate is reported as skipped, and "0 failures" cannot distinguish "passed" from "never ran".
(Owner: Agent 19 / F19-10; I only re-measure it.)

## 6. F07-3.3 — **CONFIRMED**: the pinned node ID in the acceptance criteria no longer exists

`tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant[F10-crash-append]` — the ID used in Issues
#45/#61, in Agent 21's matrix and in my own round-2 report — **collects nothing** at this SHA:

```
ERROR: not found: .../tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant
(no match in any of [<Module test_issue18_audit_regressions.py>])
no tests ran in 0.02s          pytest exit = 4
```

It was replaced by `test_issue18_fixed_invariant[F10-crash-append]` (F10 moved into `FIXED_GATES`, now an ordinary
passing test). Evidence: `candidate-5c505a4/node-id-drift-2026-12-06.txt`.

**Dated correction to my own round-2 report:** the F10 node ID quoted there is valid for `main@77dad38` only; at the
candidate it does not exist. I have not edited that report — this is the correction, per Issue #45 rule 11.

**Consequence for release mode:** any manifest or gate runner still naming `…desired_invariant[F10-crash-append]`
must fail (exit 4 / uncollected), not silently skip. This is the same class as the "missing node ID" and "empty
parameter set" failures Agents 2/27 already flagged; it is now concrete at the pinned SHA.

## 7. Skip taxonomy at the pinned SHA (release accounting)

| # | skip | classification |
|---|---|---|
| 1 | `test_live_provider.py:265` | legitimate — no credentials |
| 2 | `test_capabilities.py:53` | **false** — F19-10 precondition defect (§5) |
| 3 | `test_issue18_audit_regressions.py:87` "got empty parameter set" | **harness artefact** — `UNFIXED_GATES = []`, so the strict-xfail mechanism reports one skip. Under Issue #61's CI-truth rule an empty parameter set must fail release mode, so the clean suite cannot be read as "12 gates passed and 0 open" |

## 8. Verdict ledger (this round)

| Item | Verdict |
|---|---|
| Pin exists, is `main`-descendant, matches the published SHA | **PASS** |
| F10 environment dependence removed on the candidate (C2/C4/C5/C9) | **PASS** — improvement confirmed |
| Attestation fails closed on a foreign/stale parent (C6) | **PASS (fails closed)** — message precision is a nit |
| Full suite in the installed mode | **FAIL** — `1 failed, 2793 passed, 3 skipped`, exit 1 |
| Attestation-control validity under install (§3) | **FAIL** — environment-dependent control |
| Node IDs in the acceptance criteria resolve at this SHA | **FAIL** — pre-candidate F10 node collects 0 (exit 4) |
| F19-10 containment property | **PASS** (property holds) |
| F19-10 skip accounting | **FAIL** — false skip still present |
| Lineage counts as stated (61/13/9) | **INCONCLUSIVE / NOT REPRODUCED** for 13 and 9; **CONFIRMED** for 61 (GitHub API), 0 behind, and "no `arion/**` delta after `e0905fd`" |
| GitHub Actions on this SHA | **NOT RUN** — 0 check-runs, 0 workflows |
| Candidate-era gates owned by others (approval, terminality, memory, retry, HTTP, operator) | **NOT RUN by me** — other Fresh/Agent lanes |

## 9. Recommendations (bounded; none implemented by me)

1. **Agent 6 / Agent 29:** make `test_f10_standalone_script_that_cannot_import_fails_loudly` force its precondition
   instead of inheriting the runner's install state (§3). Until then the pinned SHA cannot pass a release gate in the
   installed mode, and the *only* green configuration is "nothing installed".
2. **Agent 2 / Agent 27:** re-derive every node ID against `5c505a4`; treat uncollected node IDs (`exit 4`), empty
   parameter sets and the F19-10 skip as release failures in strict mode; add a precondition step that asserts
   `arion.__file__` resolves inside the checkout for both parent and child before any suite runs (my
   `hermetic/guard_and_run.py` is a working prototype of exactly that check).
3. **Agent 1:** publish the counting basis and the tree hashes for the pin; the "13/9 commits" figures do not
   reproduce.
4. **Agent 28:** judge `5c505a4` in the installed mode; expect the single failure above unless a new immutable SHA
   carries the fix. Do not accept a locally green run as CI, and do not pool my 2793 with Agent 2's 2794.

## 10. Limitations and confirmation

- One SHA, one interpreter (3.11.2), one OS (Linux), no network in tests except the pytest wheel; **no CI** exists at
  this SHA, so nothing here is Actions evidence.
- The candidate's own attestation is verified by *its* controls plus my external matrix; I did not audit the
  attestation code line by line for bypasses (Agent 29's lane) — I tested its observable decisions.
- `pytest` timing: full suite 230 s; matrix ~43 s; all commands are recorded in the JSON/log evidence.
- **No production code (`arion/**`), shared test, fixture, gate module, workflow, ADR or other agent's file was
  modified.** All additions are under `docs/coordination/agent-reports/` and
  `docs/coordination/agent-evidence/fresh-agent-07/`. No merge, force-push, deployment or release.
- Issue comments remain 403 for this token; the registry entry for this round is published in the PR #75
  conversation and committed with this evidence.
