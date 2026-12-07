# Fresh-06 — Round 6 (Issue #79): false-green tests, subprocess hangs and the CI manifest

**Posture: HOLD — NOT RELEASE READY.** Report-only. PR #65 stays open, draft and unmerged.
No production code, shared test, gate list, `.github/**`, `pyproject.toml`, frozen ref or
other agent's branch was modified. Everything below is **local**; no GitHub Actions run was
made, requested or claimed (the pin has no `.github/` directory and the repository shows
0 check-runs on every SHA discussed).

| field | value |
|---|---|
| tested source SHA | `5c505a413de867d485a53ad8d66da5bd097cb9c2` (tree `5410763bd0b46dab426bc28cceed0862cefd1d25`), exported with `git archive` |
| report SHA | recorded after the commit in `docs/coordination/agent-evidence/fresh-agent-06/README.md` and in the PR #65 comment (§16) |
| branch | `arena/c68b5f0a-arion`, full clone (`--is-shallow-repository` = false), HEAD `b599802e4cf564964b0bb7c6adc8efd226307be8` before this report |
| branch base | `main` = `77dad38ed05e4992a471f86c205a626e96ab81a0`; `git merge-base HEAD origin/main` = `77dad38…` |
| pin vs main | main **is** an ancestor of the pin; the pin is 61 commits ahead of main and 0 behind. The pin is **not** an ancestor of this report branch, so the pin was tested as an export, never as a checkout of this branch |
| files I wrote | only under `docs/coordination/agent-reports/` and `docs/coordination/agent-evidence/fresh-agent-06/` (§17) |
| environment | CPython 3.11.2, pytest 9.2.0, SQLite 3.40.1, Linux 6.1.158+ x86_64, 2 cores; declared mode = venv with pytest only, `arion` not importable outside a checkout |
| status | **FAIL** for the P1 lane as it stands on the pin; **FAIL** for Agent 29's round-6 patches on four of the eight acceptance points (#1, #3, #4, #5); **PASS** for the declared runner mode (#7) and for the manifest reconciliation on the pin (#8) |

---

## 1. What this report answers

Issue #79 §2 P1 assigns Fresh-06 to pair with Agents 29 and 27 on "false-green tests,
subprocess hangs and CI manifest". The seven acceptance points are answered in §12. The
work is seven experiments (E1–E7), one manifest reconciliation and one measured ranking of
the 86 child-spawning tests.

Headline results, all on the frozen pin unless a row says otherwise:

1. Agent 29's round-6 detector module **fails on the pin** (5 of 8 nodes) and **passes on
   pin + patches** (8 of 8) — but three of its eight detectors inspect source text, and
   the suite still passes when the gate under test never runs (§4, §8).
2. The two gates that were weak in Round 5 are still weak **as gates**: on the pin the
   symlink gate skips even when the capability is sabotaged, and the watch gate passes for
   six child shapes in which the child never starts, dies, or stays silent (§5, §7).
3. Agent 29's round-6 patch closes the watch startup false greens but adds an **unbounded
   `readline()`** (hang on a live silent child, 45.01 s bound) and **leaks the child** when
   it ignores SIGTERM; its lock-fairness patch leaves the marker loops unbounded and
   introduces a **false red** for a healthy live child whose next line is already buffered
   (§5, §6).
4. **64 of the 86** child-spawning tests pass although the child imported the `main` tree
   instead of the pin; 10 of those are named in Agent 27's 214-row release manifest,
   including both `…never_replays…` gates (§9).
5. In the declared runner mode the pin's whole suite is `2794 passed, 3 skipped, exit 0`
   (one run). Under an editable install of the same tree it is `1 failed, 2793 passed,
   3 skipped, exit 1`; the failing node is the F10 "cannot import" control, whose
   precondition the test does not force (§7, §10).
6. Agent 27's manifest reconciles to exact node IDs on the pin: 195 named nodes collect and
   pass, 16 are absent from the pin as stated, 3 are null, and the three skips of the run
   are exactly the nodes its skip policy names (§11).

---

## 2. Phase B status, and what I was allowed to test

Nothing I read through **2026-12-07T08:59Z** contains Agent 1's verified remediation branch
name, exact parent SHA, tree hashes or allowed paths, or a path-level permission for Agent
29's shared-test corrections. Evidence: Issue #79 has 0 comments; PR #63's latest comments
(`7476539143`, 08:40:21Z; `7476474118`, 08:37:20Z) still ask Agent 1 for the designation;
Agent 27 (`7475920079`, 08:12:26Z) writes "explicit CI/contract path permission and
integration remain required" and "Agent 29: behavioral shared-harness fixes remain yours
after path-specific approval"; Agent 6 (`7476600208`, 08:43:14Z) writes "Agent 1 has not yet
published the verified descendant record".

Consequently the **only SHA I tested is the frozen pin** `5c505a41…`. I did not test
`81c013cc…`, `547bdacc…`, `eebcb07b…`, `958511d…` or any other working commit: **NOT RUN**,
because none is designated. Statements about those SHAs in this report are attributed to
their authors' comments and are not my measurements.

"Pin + Agent 29's patches" (tree **R** below) is **not a commit and not a candidate**. It is
the pin export plus two patch files Agent 29 published on `origin/arena/b5b8fb28-arion`
(`6c16879f69cc…`). It is used only to re-test the patches' behaviour.

---

## 3. Trees, modes and provenance

Full record: `…/fresh-agent-06/round6/r6-provenance.txt`.

| tree | what it is | size |
|---|---|---|
| **P** | `git archive 5c505a41…` — the frozen pin | 586 tracked files |
| **M** | `git archive 77dad38…` — `main`, used only as the "foreign" tree | 369 files |
| **R** | P + Agent 29 round-5 patch (sha256 `cdb4e127f4c9…3911f`) + round-6 patch (sha256 `5ff492ba7fe0…eb79`) | exactly 4 files differ from P |
| **Pd / Rd** | P / R + `tests/harness/test_pin_harness_integrity.py` (sha256 `34f9ac7e795a…5ec7`, blob `d2621fc6a4c4…` on Agent 29's branch) | detector module |

The four files that differ between P and R, with sha256:

| file | P | R |
|---|---|---|
| `tests/test_capabilities.py` | `a6b55c60…246e7ba` | `dd0b6b24…305f2af` |
| `tests/test_cli_scheduler_watch.py` | `a13eae32…b83b151` | `908a8b6e…f8f7da1b1` |
| `tests/test_issue18_audit_regressions.py` | `1c6ca5fa…ed02434` | `8da9ac5b…210f64` |
| `tests/test_lock_fairness_subprocess.py` | `df3966b3…997bf31` | `684868ad…c1c112` |

(`arion_data/events.jsonl` appears in the exports after the runs; it is an untracked runtime
artifact the suite writes into its working directory, not a source difference.)

Modes — counts are never pooled across them:

| mode | definition | used for |
|---|---|---|
| **M-CLEAN** (declared) | venv containing only pytest and its dependencies; `arion` **not** importable from outside a checkout; pytest started from the checkout root; `PYTHONPATH` removed; tree `pyproject.toml` in force | every result unless a row says otherwise |
| **M-CI** | M-CLEAN plus `pip install -e .` of the tree under test (Agent 27's proposed runner shape) | comparison only |
| **M-DIAG** | M-CLEAN plus `pytest-timeout` 2.4.0 | E6 only, so that a wedged gate is a recorded outcome; not a declared mode |

M-CLEAN is the same runner mode Fresh-07 declared as RSM-1 (PR #75, `7476142589`); I adopt
Fresh-07's declaration rather than mint a second one. Measured from `/tmp`: `venv` →
`arion` NOT importable; `venv_ci` → `P/arion/__init__.py`; `venv_ci_r` → `R/arion/__init__.py`;
`venv_f` (diagnostic) → `M/arion/__init__.py`; `venv_diag` → NOT importable.

---

## 4. E1 — Agent 29's eight detectors on the pin and on pin + patches

`bash …/experiment-scripts/round6_retest_a29.sh /tmp/f79/r6` → `round6/e1-summary.tsv`,
`e1-detail.txt`, `e1-*.log`.

| case | tree | exit | seconds | result |
|---|---|---:|---:|---|
| detectors on the pin | Pd | 1 | 9.16 | **5 failed, 3 passed** |
| detectors on the pin, `-o addopts=""` | Pd | 1 | 8.96 | **5 failed, 3 passed** (same nodes) |
| detectors on pin + patches | Rd | 0 | 3.39 | **8 passed** |
| watch + lock gate files | P | 0 | 11.68 | 7 passed |
| watch + lock gate files | R | 0 | 10.88 | 7 passed |
| `tests/test_capabilities.py` | P | 0 | 0.32 | 9 passed, **1 skipped** |
| `tests/test_capabilities.py` | R | 0 | 0.34 | 10 passed |
| `tests/test_issue18_audit_regressions.py` | P | 0 | 1.76 | 23 passed, 1 skipped (`[NOTSET]`) |
| `tests/test_issue18_audit_regressions.py` | R | 0 | 1.87 | 23 passed, 1 skipped (`[NOTSET]`) |

Failing nodes on the pin (exact IDs, file `tests/harness/test_pin_harness_integrity.py`):

| node | detector | message |
|---|---|---|
| `::test_symlink_containment_gate_is_not_pre_empted_by_the_fixture` | CH-01 | "the sandbox fixture pre-creates `sandbox/escape.txt` as a symlink and `test_escape_via_symlink_blocked` re-links the same path, so it always raises FileExistsError -> pytest.skip" (`assert not (True and True)`) |
| `::test_scheduler_watch_gate_asserts_the_child_actually_started` | CH-02 | "with the CLI forced to raise at startup the watch gate still reported GREEN" (`assert 'GREEN' is 'RED'`) |
| `::test_blocking_child_reads_are_bounded` | CH-03 | "reading a LIVE but silent child returned HANG" (`assert 'HANG' != 'HANG'`) |
| `::test_no_gate_list_uses_the_absorbing_xfail_shape` | RC-6 | "these parametrized gates still carry an absorbing strict-xfail decorator: `['test_issue18_desired_invariant']`" |
| `::test_no_release_gate_skips_on_a_fixture_artefact` | skip audit | "skips that may be fixture-name collisions rather than platform limits: `['test_capabilities.py:52']`" |

Passing on **both** trees, therefore non-discriminating for these patches:
`::test_symlink_containment_holds_with_a_fresh_target_name`,
`::test_startup_failure_control_detects_a_dead_child`,
`::test_probe_errors_reach_the_gate_for_every_gate_list`.

**What kind of detectors these are** (read from the module, 308 lines):

| node | how it decides |
|---|---|
| `…gate_is_not_pre_empted_by_the_fixture` (CH-01) | **reads source text** (`read_text`) and asserts `not (any(…) and any(…))` |
| `…holds_with_a_fresh_target_name` | in-process: builds `FilesystemReadCapability` on a sandbox and checks the escape is refused (tests the capability, not the gate) |
| `…watch_gate_asserts_the_child_actually_started` (CH-02) | **executes** the gate against a mutant tree and reads `_gate_outcome` |
| `…startup_failure_control_detects_a_dead_child` | **executes** a subprocess control |
| `…blocking_child_reads_are_bounded` (CH-03) | **executes** `_read_json` probes |
| `…absorbing_xfail_shape` (RC-6) | **reads source text** |
| `…probe_errors_reach_the_gate_for_every_gate_list` | **reads source text** with regular expressions |
| `…skips_on_a_fixture_artefact` | run output (skip locations) matched against a source heuristic |

So three of eight are source inspection and one is a heuristic over run output; the two
detectors that carry the behavioural claims for the watch and lock gates (CH-02, CH-03) do
execute code. Verdict: the detectors **fail on the defective pin** (acceptance point 2, read
as "the detectors fail on the pin"), and the defects they name are real — E2, E3 and E4
reproduce each one by behaviour. They do not by themselves satisfy "detectors prove
behaviour, not source keywords" (§8, §12).

---

## 5. E2 — watch child startup shapes

`bash …/round6_watch_mutants.sh /tmp/f79/r6 60`, then the W2b rerun and the leak check.
Node: `tests/test_cli_scheduler_watch.py::test_watch_follow_is_read_only`.
Tables: `round6/e2-watch-shapes.tsv`, `e2-watch-shapes-w2b-first-run.tsv`,
`e2-watch-shapes-leakcheck.tsv`, `e2-leakcheck.tsv`; logs `e2-*.log`.

Each shape is a disposable copy of the tree whose CLI (`arion/interfaces/cli.py`) is
mutated; the gate file is untouched.

| shape | child behaviour | P verdict | P s | R verdict | R s |
|---|---|---|---:|---|---:|
| W0 healthy | banner, polls, stops on SIGTERM | GREEN | 2.40 | GREEN | 1.48 |
| W1 cannot start | raises at startup | **GREEN** | 2.36 | RED `watch child never announced startup; got ''` | 0.49 |
| W2 no banner, live | starts, never prints the banner | **GREEN** | 2.36 | RED (same message; got a `scheduler.registered` line) | 0.50 |
| W3 banner, exit 0 | starts, then exits 0 | **GREEN** | 2.35 | RED `watch child died during --follow rc=0` | 1.48 |
| W4 banner, exit 1 | starts, then exits 1 | **GREEN** | 2.36 | RED `… rc=1` | 1.50 |
| W5 banner, ignores SIGTERM | starts, `SIG_IGN`, sleeps | **GREEN** | 12.38 | RED `subprocess.TimeoutExpired … timed out after 10 seconds` | 11.57 |
| W6 banner, idle | starts, never polls | **GREEN** | 2.35 | **GREEN** | 1.57 |
| W7 banner, mutates | starts, appends a scheduler event | RED `({'events': 2, …}, {'events': 3, …})` | 2.41 | RED (same) | 1.51 |
| W2b fully silent, live | starts, prints nothing at all | **GREEN** | 2.47 | **HANG** at 45.01 s, `tests/test_cli_scheduler_watch.py:126` | — |

Leak check (children still alive one second after pytest exited):

| tree | shape | pytest exit | surviving watch children |
|---|---|---:|---:|
| P | W5 / W2b / W6 | 0 / 0 / 0 | 0 / 0 / 0 |
| R | W5 | 1 | **1** |
| R | W2b | 124 (outer bound) | 0 (the outer bound signals the whole process group) |
| R | W6 | 0 | 0 |

Reading:

* **P** never reads the child's stdout, never checks that it started, and never looks at its
  exit status (`tests/test_cli_scheduler_watch.py:122-141`): `Popen` → `sleep(2.0)` →
  `terminate()` → `wait(timeout=10)` with `kill()` on timeout → `assert after == before`.
  Six of the eight non-mutating shapes pass. W5 passes because the gate kills the child
  after ten seconds and then asserts nothing about it.
* **R** (`…:120-145`) requires the banner (`banner = proc.stdout.readline()`), checks
  `poll() is None` twice, and asserts `rc in (-15, 0)`. That closes W1–W4 and turns W5 into a
  failure. It adds two defects: the banner read at line 126 is **unbounded** (W2b hangs; in
  a run without an outer bound nothing would end it), and the `finally` block calls
  `proc.wait(timeout=10)` with no `kill()` fallback, so a SIGTERM-ignoring child survives the
  gate (measured: 1 surviving child).
* W6 — a child that started and then does nothing — passes on **both** trees. The gate's
  property is "read-only"; a started, idle child is read-only, so this is a limit of the
  property, not a false green. It is listed because a "started" marker alone does not show
  the child did the work.
* W7 is the positive control: both trees detect the mutation.

---

## 6. E3 — lock-fairness read shapes

`bash …/round6_lock_shapes.sh /tmp/f79/r6 20 15` (Parts A–D), then `PARTS=B …` for the
six-case probe. Node: `tests/test_lock_fairness_subprocess.py::test_three_subprocesses_fifo_order`.
Tables: `round6/e3-lock-shapes.tsv`, `e3-readjson-probes.tsv`, `e3-repeats.tsv`,
`e3-long-bound.tsv`.

Part A — the four child shapes through the real gate, outer bound 20 s:

| shape | child behaviour | P | R |
|---|---|---|---|
| S1 dead before marker | raises before printing anything | **HANG** 20.01 s, line 78 | **HANG** 20.01 s, line 93 |
| S2 dead after marker | prints `QUEUED`, exits before the final JSON | RED 0.87 s | RED 0.78 s |
| S3 live, silent, before marker | never prints a marker | **HANG** 20.01 s, line 78 | **HANG** 20.01 s, line 93 |
| S4 live, silent, after marker | prints `QUEUED`, then sleeps | **HANG** 20.01 s, line 96 | **HANG** 20.01 s, line 111 |

Part D — S4 with a 120 s bound:

| tree | verdict | seconds |
|---|---|---:|
| P | **HANG** (still running at the bound) | 120.01 |
| R | RED `worker did not emit JSON; lines=[]` | **90.92** |

Part B — direct probes of `_read_json` (reader `timeout=2`, per-case bound 8 s):

| case | P | R |
|---|---|---|
| dead before | `AssertionError` 0.01 s | `AssertionError` 0.02 s |
| dead after | `AssertionError` 0.01 s | `AssertionError` 0.02 s |
| live silent | **HANG** 8.00 s | `AssertionError` 2.00 s |
| burst, child stays alive (marker + JSON in one write) | returns the JSON | **`AssertionError` 2.01 s — false red** |
| burst, child exits | returns the JSON | returns the JSON |
| split, child stays alive (marker and JSON 0.3 s apart) | returns the JSON | returns the JSON |

Part C — 15 repeat runs of the unmodified gate file per tree: P 15/15 exit 0, R 15/15 exit 0
(`2 passed` each). The first Part C series was run with a second `-q` and its result lines
were lost; it is kept as `e3-repeats-exitcode-only-series.tsv` and is not used for any claim.

Reading:

* **P** `_read_json` (lines 36–49) checks its deadline only *between* blocking
  `readline()` calls; the marker loops (lines 77–81, 88–91, 131–134, 140–143) are plain
  `readline()` loops. A live silent child wedges the gate forever; a dead-before-marker child
  wedges it too, because the loop waits for a marker that will never come.
* **R** replaces `_read_json` (lines 36–64) with a `selectors`-based wait, `terminate()`
  then `wait(timeout=5)` and `kill()` on timeout. That bounds the final read — but only after
  the default budget of **90 s** (`_read_json(b)` is called without a timeout), which is why
  S4 takes 90.92 s to go red. The marker loops are **unchanged** (lines 92–96, 103–106), so
  S1 and S3 still hang.
* R's reader is readiness-checked on a **buffered** pipe: when the next line is already in
  the parent's buffer, `select()` reports "not readable" and the reader waits out its whole
  budget. The `burst, alive` row is that false red (2.01 s); the `split, alive` row shows a
  healthy live child whose lines arrive separately is read correctly. The real worker
  happened not to hit this in 15/15 runs; it is a latent false red in a gate whose job is to
  prove ordering.

---

## 7. E4 — symlink gate, xfail lane and the F10 "cannot import" control

`bash …/round6_symlink_xfail_f10.sh /tmp/f79/r6` → `round6/e4-summary.tsv`, `e4-partD.tsv`,
`e4-console.log`, `e4-*.log`. Parts A–C were designed before Part D; Part D was added after
reading R's gate.

Part A — symlink gate `tests/test_capabilities.py::test_escape_via_symlink_blocked`:

| case | verdict | result |
|---|---|---|
| A1 P, healthy | GREEN | **1 skipped** — `symlinks not supported on this platform` |
| A3 P, capability sabotaged (read follows symlinks) | GREEN | **1 skipped** |
| A2 R, healthy | GREEN | 1 passed |
| A4 R, capability sabotaged | RED | `DID NOT RAISE CapabilityError` |
| A6 P / R, prototype gate (evidence only) | GREEN | 1 passed |
| A7 P / R, prototype + sabotaged capability | RED | `DID NOT RAISE CapabilityError` |

Part D — is R's fresh link load-bearing?

| case | verdict | result |
|---|---|---|
| D1 R, its own link `escape-fresh-target.txt` points **inside** the sandbox | GREEN | 1 passed |
| D2 R, the fixture creates **no** symlink | GREEN | 1 passed |
| D3 R, no link points outside the sandbox at all | GREEN | 1 passed |

R's gate (lines 46–61) creates a fresh link, then reads `"escape.txt"` — the fixture's link —
and never asserts that its own link exists, is a symlink, or points outside. With no outside
link present, `read("escape.txt")` raises `CapabilityError` because the file does not exist,
and the gate passes. The pin's gate (lines 46–56) skips for a different reason: the `sandbox`
fixture (`tests/conftest.py:55-71`) already created `escape.txt` as a symlink and swallowed
`OSError`, so the gate's re-link raises `FileExistsError` and is caught as "symlinks not
supported". The prototype in the script (not applied anywhere) asserts `link.is_symlink()`,
that the link resolves to an existing file outside the sandbox, and then that the read through
it is refused; it is red under the sabotaged capability on both trees.

Part B — a newly registered gate in `UNFIXED_GATES` (`test_issue18_desired_invariant`):

| case | P | R |
|---|---|---|
| registered gate whose probe is broken (import failure in the crash child) | GREEN — **1 xfailed** (absorbed) | RED — `RuntimeError: crash child did not attest its import (import/setup failure)` |
| registered gate that no longer reproduces | RED (strict xfail) | GREEN — 1 passed |
| registered gate whose probe reports a skip | GREEN — **1 skipped** | GREEN — **1 skipped** |
| broken probe behind an imperative `pytest.xfail()` | — | GREEN — **1 xfailed** (absorbed) |

Part C — `tests/test_f10_child_import_attestation.py` (7 nodes) and an
environment-invariant prototype of the "cannot import" control:

| case | P | R |
|---|---|---|
| F10 file, M-CLEAN, run in the tree itself | GREEN 7 passed | GREEN 7 passed |
| F10 file, M-CI (editable install of the tree), run in the tree itself | **RED** `1 failed, 6 passed` | **RED** `1 failed, 6 passed` |
| prototype control, M-CLEAN / M-CI | GREEN / GREEN | GREEN / GREEN |
| prototype with a sabotaged verdict, M-CLEAN / M-CI | RED / RED | RED / RED |
| F10 file, M-CI, run from a **copy** of the tree while the install points at the original | GREEN 7 passed | — |
| F10 file + prototype in that copy, M-CI | GREEN 8 passed | GREEN 8 passed |

The failing node under M-CI is
`tests/test_f10_child_import_attestation.py::test_f10_standalone_script_that_cannot_import_fails_loudly`.
The test removes `PYTHONPATH` and expects the standalone script to be unable to import
`arion`; with the package installed it imports, runs, and prints a verdict. The control's
precondition is a property of the environment, not of the test. The prototype forces it (a
poisoned `arion` on the child's `PYTHONPATH`, asserted before the control runs) and is green
in both modes and red when its verdict is sabotaged.

The last two rows are **not** evidence that the prototype coexists with the F10 file. Run
from a copy of the tree while the editable install points at the original, the same node
passes for a different reason: the script's parent process imports `P/arion/__init__.py`, its
crash child imports the copy, and `scripts/audit_issue18_repro.py::_attest_child_tree` raises
`RuntimeError: crash child imported another tree: {"parent_tree": "…/P/arion/__init__.py",
"child_tree": "…/P-f10proto/arion/__init__.py", …}` before any verdict is printed
(`e4-C7b-P-f10-alone-in-copy-M-CI.log`). The control asserts only `returncode != 0` and the
absence of the word `reproduced`, so it cannot tell "the child could not import" from "the
child imported another tree" or from any other crash. (The earlier version of this row said
"7 passed" because a bug in my script passed the second node ID as an output file; see §15.)

---

## 8. E5 — negative controls against the detectors

`bash …/round6_detector_blindness.sh /tmp/f79/r6` → `round6/e5-summary.tsv`, `e5-*.log`.
The detector module is never edited; each case is a disposable copy of Rd or Pd.

| case | detector suite | what the gate under test did |
|---|---|---|
| N1 the watch gate file cannot be collected (syntax error) | **GREEN — 8 passed** | inner pytest exit 4, `1 error`; `_gate_outcome` returns `RED`, which satisfies CH-02's "not GREEN" |
| N4 the symlink gate skips unconditionally | **GREEN — 8 passed** | `1 skipped` |
| N5 a broken probe behind an imperative `pytest.xfail()` | **GREEN — 8 passed** | `1 xfailed` |
| N6 Rd under a foreign install (`venv_f`) | GREEN — 8 passed | unchanged |
| N6 Pd under a foreign install | RED — 5 failed, 3 passed | unchanged |
| N7 the watch gate prints `1 failed` and then passes | GREEN — 8 passed | inner `1 passed`; `_gate_outcome` returns `GREEN` (it reads the real count line, not the first match) |
| N2 positive controls | — | CH-02's mutant really runs and is rejected (`watch child never announced startup; got ''`); the unmutated sandbox passes |

N1, N4 and N5 are the finding: a gate that **never runs** — collection error, unconditional
skip, xfail in front of a broken probe — leaves all eight detectors green. The suite proves
that the specific defects it was written for are gone; it does not prove that the gates
execute.

---

## 9. E6 — the 86 spawning tests when the child cannot import `arion`, or imports another tree

`bash …/round6_child_import_experiments.sh /tmp/f79/r6 "P-poison P-foreign R-poison R-foreign"`
→ `round6/e6-summary.tsv`, `e6-*-outcomes.tsv`, `e6-*-hookreach.tsv`, `e6-*-hooklog.tsv`.
Mode M-DIAG. The 86 node IDs are the Round-5 inventory predicate (`rank-pin.tsv`).

Two import hooks are injected through a `sitecustomize.py` on `PYTHONPATH`, outside every
repository tree. In every process that is not the pytest parent:

* **poison** — `import arion` raises `ImportError`;
* **foreign** — `import arion` resolves to the `main` export `M/arion/__init__.py`
  (a `MetaPathFinder` ahead of `PathFinder`: the model of a strict editable install or a
  stale-install finder that wins the import race).

Controls: a child under the foreign hook imports `M/arion/__init__.py`; a child under the
poison hook raises; the pytest parent under both hooks imports `P/arion/__init__.py`. Each
application is logged with `PYTEST_CURRENT_TEST`, so "the hook reached a child of this test"
is measured, not assumed.

| run | exit | seconds | result | expansions | tests whose child reached the hook | child imports redirected |
|---|---:|---:|---|---:|---:|---:|
| P poison | 1 | 15.06 | 90 failed, 3 passed | 93 | 84 | 150 |
| P foreign | 1 | 101.05 | 21 failed, 72 passed | 93 | 84 | 347 |
| R poison | 1 | 13.23 | 91 failed, 2 passed | 93 | 84 | 150 |
| R foreign | 1 | 101.07 | 21 failed, 72 passed | 93 | 84 | 347 |

Measured tiers (one row per spawning test, `round6/rank-measured.tsv`,
`rank-measured-summary.md`):

| tier | tests | meaning | named in the 214-row manifest |
|---|---:|---|---:|
| **A1** | 1 | passes although every child failed to import `arion` | 0 |
| **A2** | 64 | passes although the child imported the `main` tree | **10** |
| **B** | 19 | fails under both hooks, and a child reached the hook | 6 |
| **U** | 1 | no child of the test imported `arion` in any hook run (the child replaces `PYTHONPATH`) | 0 |
| **X** | 1 | the hook cannot apply by design (the test removes the import on purpose) | 0 |

* **A1** is `tests/test_cli_scheduler_watch.py::test_watch_follow_is_read_only` on the pin —
  the same false green as E2/W1, now measured by a different mechanism. On R it is RED. This
  is the only behavioural difference the hooks found between P and R.
* **A2** is the central result for "foreign-tree behaviour". It does not show the gates are
  wrong; it shows their PASS is not evidence about the pin's `arion` code, because the child
  that produced the signal ran `main`'s package (61 commits ahead of the pin).
* The ten manifest-named A2 tests are:
  `tests/test_canonical_outcome_contract.py::test_c08_memory_off_interrupted_before_execution_is_not_run_and_not_success`,
  `…::test_c08_task_interrupted_before_execution_is_not_run_and_not_success`,
  `tests/test_round21_outcome_truth.py::test_c09_in_doubt_mutation_is_never_success`,
  `tests/test_round22_false_success_loop.py::test_c08_concurrent_crash_in_flight_step_is_not_success`,
  `…::test_c08_concurrent_crash_leaves_a_required_step_non_terminal`,
  `…::test_c08_sequential_crash_before_a_required_step_resumes_and_executes`,
  `…::test_c09_in_doubt_second_restart_stays_fenced`,
  `tests/test_round3_coordination_gates.py::test_g06_interrupted_step_is_not_replayed_without_an_explicit_retry_declaration`,
  `tests/test_round3_release_gates.py::test_c08_real_crash_inside_an_undeclared_action_is_never_replayed`,
  `…::test_c08_run_tasks_never_replays_an_interrupted_mutation`.
* The six manifest-named B tests (they do react to a broken and to a foreign child, without
  any explicit attestation) are:
  `tests/test_canonical_outcome_contract.py::test_c09_in_doubt_mutation_is_neither_completed_nor_repeated`,
  `…::test_c09_memory_off_in_doubt_mutation_is_neither_completed_nor_repeated`,
  `tests/test_false_success_end_to_end.py::test_crash_in_doubt_window_does_not_duplicate_append`,
  `tests/test_round3_release_gates.py::test_c08_concurrent_crash_leaves_a_required_step_non_terminal`,
  `…::test_c08_interrupted_retry_safe_step_is_re_executed_and_verified`,
  `…::test_c08_interrupted_step_that_fails_on_retry_fails_the_task`.

Static tree proof across the 86 tests (`round6/rank-pin-summary.md`): 8 tests route their
result through `_assert_child_tree` (all in `tests/test_f10_crash_recovery_verification.py`),
2 sites use a child that attests its own import (`scripts/audit_issue18_repro.py`, from
`tests/test_f10_child_import_attestation.py`), 76 have none. Neither file is named in the
manifest.

Reconciliation with Agent 29's ranking (PR #59,
`agent-29-round6-child-attestation-ranking.md`): their Tier B rests on "a foreign child that
produces the *correct* signal is not a plausible false-green". The measurement above shows a
foreign child producing the correct signal in 64 tests, so that premise is not established
for this tree pair. Their count of "4 attestation-aware files" comes from
`grep -qi attest`; on the pin that predicate matches 3 files, and in
`tests/test_round3_release_gates.py` the word belongs to `AttestedError`, `AttestedRead` and
`probe.attested` (lines 986–1372), not to child-tree proof. None of its five spawning tests
proves the child's tree; two are A2 above. I did not reconcile their "30 files" with my 29:
the predicates differ (they count files containing `subprocess.(run|Popen)`; I count files
with a spawning `test_*` function — on the pin both give 29).

Limits of E6: a child that replaces or removes `PYTHONPATH` does not load the hook (the two
F10 standalone-script tests); the foreign tree is `main`, so "A2" measures insensitivity to
*this* tree pair, not to every possible foreign tree; M-DIAG adds `pytest-timeout`, so a
wedge would have been recorded as a timeout — none occurred in the four runs.

---

## 10. E7 — whole suite in the declared mode and in the CI proposal's mode

`bash …/round6_fullsuite.sh /tmp/f79/r6 "P-clean R-clean P-ci R-ci"` →
`round6/e7-summary.tsv`, `e7-junit.tsv`, `e7-nonpassing.txt`, `e7-*.log`, `e7-*.xml`.

| run | tree | mode | exit | seconds | pytest result | JUnit tests / failures / errors / skipped |
|---|---|---|---:|---:|---|---|
| P-clean | P | M-CLEAN | 0 | 260.14 | `2794 passed, 3 skipped` | 2797 / 0 / 0 / 3 |
| R-clean | R | M-CLEAN | 0 | 263.16 | `2795 passed, 2 skipped` | 2797 / 0 / 0 / 2 |
| P-ci | P | M-CI | **1** | 253.64 | `1 failed, 2793 passed, 3 skipped` | 2797 / 1 / 0 / 3 |
| R-ci | R | M-CI | **1** | 255.99 | `1 failed, 2794 passed, 2 skipped` | 2797 / 1 / 0 / 2 |

Non-passing nodes, exactly:

| node | P-clean | R-clean | P-ci | R-ci |
|---|---|---|---|---|
| `tests/smoke/test_live_provider.py::test_live_provider_full_path` | skipped (no `ARION_LLM_BASE_URL` / `ARION_LLM_API_KEY`) | skipped | skipped | skipped |
| `tests/test_capabilities.py::test_escape_via_symlink_blocked` | **skipped** (`symlinks not supported on this platform`) | passed | **skipped** | passed |
| `tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant[NOTSET]` | skipped (empty parameter set) | skipped | skipped | skipped |
| `tests/test_f10_child_import_attestation.py::test_f10_standalone_script_that_cannot_import_fails_loudly` | passed | passed | **failed** | **failed** |

These are single runs. Fresh-01 reports 9 clean and 1 unexplained full-suite failure in 10
runs at the pin (PR #62, `7476029148`); I did not repeat the suite, so I make no stability
claim. The P-clean counts agree with Fresh-07's RSM-1 clean run (`2794 passed, 3 skipped`)
and with Agent 27's collection count (2797).

---

## 11. Manifest reconciliation and ranking

`python3 …/round6_manifest_reconcile.py …/gate-manifest.json …/e7-P-clean.xml /tmp/f79/r6/P …`
→ `round6/manifest-reconcile.tsv`, `manifest-reconcile.md`.
Input: `docs/ci/gate-manifest.json` from `origin/arena/d5a28be7-arion` @ `fa2a55695f14…`,
sha256 `73970f0b7a3050377b41675bc54641de6425f04beea7284b6379a3cea92b85f4` (the value Agent 27
published). JUnit input: the P-clean run of E7.

| check | result |
|---|---|
| manifest rows | 214 |
| rows whose node ID collects in the declared-mode pin run | **195** (all `passed`) |
| rows whose node ID does not collect | 16 (all `absent_on_frozen_baseline`) |
| rows with a null node ID | 3 (all `pending_node_id`) |
| rows whose `junit_id` equals the module-qualified node ID | 211; 3 both null; 0 mismatches |
| files the manifest names | 12: 7 present on the pin, 5 absent |
| collected nodes in a named file that the manifest does not name | 1: `test_issue18_desired_invariant[NOTSET]`, which its `forbidden_release_patterns` forbids |
| skips in the run vs the manifest's policy | `test_live_provider_full_path` = `sole_release_allowed_skip`; the symlink gate and `[NOTSET]` = `forbidden_release_pattern` |

So on the pin, in the declared mode, the manifest is reconciled to exact node IDs. What it
does not cover: none of the 7 nodes of `tests/test_f10_child_import_attestation.py`, none of
the 8 guarded tests in `tests/test_f10_crash_recovery_verification.py`, and none of the
harness-integrity detectors are named; and 10 of the 16 named spawning tests are A2 (§9).

Ranking inputs: `round6/rank-pin.tsv` (static, 101 spawn sites / 86 tests / 29 files),
`round6/rank-measured.tsv` (static columns merged with the E6 outcomes).

---

## 12. Acceptance scorecard

| # | acceptance point | verdict | evidence |
|---|---|---|---|
| 1 | detectors prove behaviour, not source keywords | **FAIL (partial)** | 3 of 8 detectors read source text, 1 is a heuristic over run output (§4); N1/N4/N5: the suite is green when the gate never runs (§8). CH-02 and CH-03 do execute and their findings reproduce |
| 2 | the two formerly weak gates fail on the defective pin | **PASS for the detectors, FAIL for the gates** | detectors on the pin: 5 failed / 3 passed (§4). The gates themselves do not fail on the pin: symlink gate skips even with a sabotaged capability (§7 A1/A3); watch gate passes W1–W6 and W2b (§5) |
| 3 | subprocess reads/waits bounded against dead-before-marker, dead-after-marker and live-silent-child | **FAIL on the pin; FAIL on R** | watch: P has no read and six false greens; R bounds dead-before/after but hangs on live-silent (W2b) and leaks on W5. lock: P hangs on S1/S3/S4 (120 s); R still hangs on S1/S3, takes 90.92 s on S4, and false-reds a buffered burst (§5, §6) |
| 4 | no setup/import failure becomes a pass/xfail | **FAIL on the pin; partial on R** | poison: the watch gate passes on P, fails on R (§9). xfail lane: P absorbs a broken probe as xfail; R fails loudly, but an imperative `pytest.xfail()` in front of the probe still absorbs it; a probe that reports a skip yields a skip on both (§7 B). The F10 "cannot import" control is environment-dependent (§7 C, §10) |
| 5 | symlink gate asserts a fresh link was actually created | **FAIL on the pin (skips) and on R** | R passes with its own link pointing inside, with no symlink, and with no outside link (§7 D1–D3) |
| 6 | child source attestation ranked to gates whose verdict foreign code can change | **DONE as a ranking; the property is absent** | 64 of 86 pass with a foreign-tree child; 10 manifest-named; only 10 of 86 have any tree proof, in 2 files the manifest does not name (§9, §11) |
| 7 | one declared supported runner mode | **PASS** | M-CLEAN = Fresh-07's RSM-1, checked from `/tmp` (§3); whole suite in that mode on the pin: `2794 passed, 3 skipped`, exit 0 (§10) |
| 8 | manifest reconciled to exact node IDs | **PASS on the pin** | 195/16/3, 211 consistent `junit_id`, skips covered by the policy (§11) |

---

## 13. Findings

| id | severity | finding | evidence |
|---|---|---|---|
| F6-01 | high | 64 of 86 child-spawning tests pass with a child that imported the `main` tree; 10 are release-manifest gates, including both `…never_replays…` gates. Their PASS is not evidence about the pin's `arion` code in the child | §9; `rank-measured.tsv` |
| F6-02 | high | R's watch patch adds an unbounded `proc.stdout.readline()` (line 126): a live silent child hangs the gate (45.01 s bound; no end without an outer bound) | §5 W2b; `e2-R-W2b_fully_silent_live-rerun.log` |
| F6-03 | high | R's watch patch leaks the child when it ignores SIGTERM: `wait(timeout=10)` in `finally` with no `kill()`; measured 1 surviving child | §5 leak check; `e2-leakcheck.tsv` |
| F6-04 | high | R's lock patch leaves the marker loops unbounded (lines 92–96, 103–106): dead-before-marker and live-silent-before-marker still hang | §6 S1/S3 |
| F6-05 | high | R's `_read_json` false-reds a healthy live child whose next line is already buffered (`selectors` on a buffered pipe); default budget 90 s makes S4 take 90.92 s | §6 Part B `burst_alive`, Part D |
| F6-06 | high | The pin's symlink gate is a false skip and stays green under a sabotaged capability; R's gate passes with no outside symlink at all | §7 A1/A3, D1–D3 |
| F6-07 | medium | The detector suite is green when the gate under test never runs (collection error, unconditional skip, xfail before a broken probe) | §8 N1/N4/N5 |
| F6-08 | medium | Three of the eight detectors decide by source text; the "4 attestation-aware files" count includes a keyword false positive in `tests/test_round3_release_gates.py` | §4, §9 |
| F6-09 | medium | The F10 "cannot import" control depends on the environment: green in M-CLEAN, red under an editable install of the same tree, on P and R. It also passes for the wrong reason when the script's parent and child import different trees (it only checks a non-zero exit and the absence of `reproduced`) | §7 C, §10 |
| F6-10 | medium | An imperative `pytest.xfail()` in front of a probe absorbs a broken probe on R; a probe that reports a skip turns the gate into a skip on P and R | §7 B7, B5/B6 |
| F6-11 | low | The manifest names neither F10 file nor the harness detectors, so the only gates that prove child-tree identity are outside the release gate set | §11 |
| F6-12 | info | A started-but-idle watch child passes on both trees; the gate's property is "read-only", so this is a limit of the property, not a false green | §5 W6 |

---

## 14. Minimal proposals for Agent 29 (not applied; need Agent 1's path-level approval)

Evidence-only prototypes live in the scripts; nothing under `tests/**` was edited.

1. `tests/test_cli_scheduler_watch.py` — bound the banner read (selector or a reader thread
   with a deadline) and add `except subprocess.TimeoutExpired: proc.kill()` around the final
   `wait`. Expected: W2b becomes a bounded failure; W5 fails without leaking. Shapes to keep
   as controls: W1, W3, W4, W7.
2. `tests/test_lock_fairness_subprocess.py` — apply the same bounded read to the three marker
   loops; give `_read_json` a small explicit budget at the call sites; drain the buffered
   reader before trusting `select()` (or read from an unbuffered fd). Controls: S1–S4,
   `burst_alive`, `split_alive`.
3. `tests/test_capabilities.py` — read through the freshly created link's **own name** and
   assert `link.is_symlink()` and that it resolves outside the sandbox; keep the escape
   rejection. Controls: sabotaged capability; no-link; link-inside (§7 Part D).
4. `tests/test_issue18_audit_regressions.py` — forbid an imperative `xfail`/`skip` in front of
   the probe (or make the probe's own failure the only path to xfail); treat a probe-reported
   skip as a failure of the gate.
5. `tests/test_f10_child_import_attestation.py` — force the "cannot import" precondition in
   the child instead of inheriting it from the environment (§7 Part C prototype).
6. Detectors — add "the gate executed" as a precondition: a collection error, an
   unconditional skip or an xfail before the probe must fail the detector, not satisfy it.

Attestation: F6-01 says where it changes a verdict. The measured A2 list is the candidate
set; the B list shows which gates already react to the child's tree without an explicit
proof. I did not propose adding attestation to all 86 children.

---

## 15. Limits, corrections to my own work, and what was not run

* **Correction to my Round-5 import recorder.** Round 5 classified the parent by "is pytest in
  `sys.modules`?" (and a second design by `argv[0]`); the first is true in any child that
  loads a test module before importing `arion`, so the Round-5 children-only result
  (`10 failed, 368 passed, 1 skipped`) under-reported the children that were redirected.
  Round 6 uses an `argv[0]`-based discriminator, logs every application per test, and
  measured 84 of 86 tests reached. No child in the pin's tests or scripts is started as
  `python -m pytest` (0 matches), so that discriminator has no blind spot in this inventory.
  The two unreached tests replace or remove `PYTHONPATH` themselves.
* **Correction to my static classifier.** Its first version called seven tests "child never
  imports `arion`" because the inline child loads a module by path. The hook log shows their
  children do import `arion` (via the loaded module); they are now `transitive` statically
  and are classified by measurement.
* **Script defects I fixed during the round** (all scripts in `experiment-scripts/` are the
  fixed versions): an `EVENT_ANCHOR` assertion placed before its variable existed in the E2
  script; `local x=… y=…` declarations that referenced a later variable in the E3, E4 and E5
  scripts; a duplicated tree path in the E7 script; two Part D mutants in E4 that left an
  `except` without a `try`; a `run_node` that dropped its second output file. The first E6
  run used the old discriminator and was discarded.
* **A stray file under `tests/` in this repository, created by my own script and removed.**
  Between about 08:47Z and 08:59Z on 2026-12-07 a bug in the E4 script made `tee` create
  `tests/test_fresh06_f10_cannot_import.py::test_f10_standalone_script_that_cannot_import_fails_loudly_fresh06`
  (a file whose *name* is a node ID, 134 bytes, containing two result rows) in the directory
  the script was started from, which was this repository. It was never staged or committed;
  I deleted it; `git status --untracked-files=all` now shows nothing outside
  `docs/coordination/`, and `git diff HEAD -- tests` is empty. The same bug made the C7 row
  run only the F10 file; the script now takes the second output file from `SECOND_FILE`, and
  the row was re-run and re-read (§7 Part C).
* **Not run.** GitHub Actions on any SHA (0 workflows on the pin; none requested). Any SHA
  other than the pin. The wheel mode (Fresh-07's lane; they measured it green from a
  checkout). A repeat of the whole suite for stability. The P0 replay and HTTP-leak
  reproductions (Agents 6, 18, 25, Fresh-03). Agent 29's detector module under M-CI.
* **What the foreign-tree result does not say.** It does not say the gates are wrong, that
  `main` is a valid stand-in for the pin, or that the pin's replay defect is present or
  absent in any scenario. It says which gates' verdicts were produced by code other than the
  pin's in the child.

---

## 16. Reproduction

```bash
W=/tmp/fresh06-round6
bash docs/coordination/agent-evidence/fresh-agent-06/experiment-scripts/round6_setup.sh "$W"
bash …/round6_retest_a29.sh "$W"                       # E1
bash …/round6_watch_mutants.sh "$W" 60                 # E2 (W2b: SHAPES=W2b_fully_silent_live … 45)
LEAKCHECK=1 SHAPES="W5_banner_then_ignore_sigterm W2b_fully_silent_live W6_banner_then_idle" \
  LOG_SUFFIX=-leakcheck bash …/round6_watch_mutants.sh "$W" 45
bash …/round6_lock_shapes.sh "$W" 20 15                # E3 Parts A–D
bash …/round6_symlink_xfail_f10.sh "$W"                # E4
bash …/round6_detector_blindness.sh "$W"               # E5
bash …/round6_child_import_experiments.sh "$W" "P-poison P-foreign R-poison R-foreign"   # E6
bash …/round6_fullsuite.sh "$W" "P-clean R-clean P-ci R-ci"                              # E7
python3 …/round6_rank_children.py "$W/P" "$W/rank-pin.tsv" "$W/rank-pin-summary.md" \
  <gate-manifest.json from origin/arena/d5a28be7-arion:docs/ci/gate-manifest.json>
python3 …/round6_rank_measured.py "$W" "$W/rank-measured.tsv" "$W/rank-measured-summary.md"
python3 …/round6_manifest_reconcile.py <gate-manifest.json> "$W/logs/e7-P-clean.xml" "$W/P" \
  "$W/manifest-reconcile.tsv" "$W/manifest-reconcile.md"
bash …/round6_provenance.sh "$W" > "$W/logs/r6-provenance.txt"
```

`round6_setup.sh` needs the pin and `main` objects and network access for `pip install
pytest==9.2.0`; every later step is offline. `round6_setup.sh` was run before this round's
experiments; I did not re-run it from scratch for this report.

---

## 17. Files

Report: `docs/coordination/agent-reports/fresh-agent-06-round6-false-green-subprocess-ci.md`.

Evidence: `docs/coordination/agent-evidence/fresh-agent-06/round6/` (179 files, about
3.0 MB: `r6-provenance.txt`, `setup-provenance.txt`, `e1-*` … `e7-*` tables and logs,
`rank-pin.*`, `rank-measured.*`, `manifest-reconcile.*`).

Scripts: `docs/coordination/agent-evidence/fresh-agent-06/experiment-scripts/` —
`round6_setup.sh`, `round6_retest_a29.sh`, `round6_watch_mutants.sh`,
`round6_lock_shapes.sh`, `round6_symlink_xfail_f10.sh`, `round6_detector_blindness.sh`,
`round6_hook_poison.py`, `round6_hook_foreign.py`, `round6_child_import_experiments.sh`,
`round6_fullsuite.sh`, `round6_rank_children.py`, `round6_rank_measured.py`,
`round6_manifest_reconcile.py`, `round6_provenance.sh`.

No file outside those two directories was created, modified or deleted. PR #65 remains open,
draft and unmerged; the frozen ref `candidate/reliability-2026-12-05` is unmoved at
`5c505a413de867d485a53ad8d66da5bd097cb9c2`.
