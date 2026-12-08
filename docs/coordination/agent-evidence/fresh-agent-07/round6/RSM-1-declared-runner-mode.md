# RSM-1 — one declared clean runner mode (and the CI shape it must agree with)

**Owner:** Fresh-07 (Issue #79, P1 harness lane; PR #75 comment "publish one declared clean runner
mode … re-test F10 and subprocess controls under the exact mode Agent 27 will use in CI").
**Status:** declaration + enforcement tool from a validator. It authorises no gate change and is not a
fix; adopting it is Agent 27's (CI) and Agent 1's (ownership) decision.
**Measured on:** `5c505a413de867d485a53ad8d66da5bd097cb9c2` (frozen), tree `5410763bd0b46dab426bc28cceed0862cefd1d25`.
**Evidence class:** local sandbox. **Not CI** — the frozen SHA still has 0 check-runs.

## 1. The mode

**RSM-1 (supported, clean):** a fresh venv that contains **only pytest**; the project is **not
installed**; pytest is started **from the checkout root** with `PYTHONPATH` removed.

```bash
python3 -m venv /tmp/rsm1 && /tmp/rsm1/bin/pip install pytest
cd <checkout> && env -u PYTHONPATH /tmp/rsm1/bin/python -m pytest \
    -o addopts="" -q -p no:cacheprovider -rA --junitxml=<run>.xml [targets…]
```

Invariants that make a count attributable to the tree (checked by `runner_preflight.py --mode clean`,
which **refuses** the run when any of them is false):

| # | invariant | why it is load-bearing |
|---|---|---|
| I1 | `pip list` contains no `arion` | an install can satisfy an import the tree would fail |
| I2 | parent `import arion` → `<checkout>/arion/__init__.py` | the parent must execute the tree under test |
| I3 | `sys.path[0]` = `<checkout>` (set by `-m`) | otherwise the tree is not even on the path |
| I4 | `PYTHONPATH` removed, not empty | an inherited value silently re-points imports |
| I5 | a child script started **outside** the tree cannot import `arion` | this is the premise the F10 standalone control assumes — RSM-1 is the only mode where it is true by construction |
| I6 | no `-k`/`-x`/`--maxfail`/`--ignore`, JUnit emitted | counts reconcile node by node |

`runner_preflight.py` prints the eight-axis declaration (round 5 RC-1) and exits **1** on any violation;
a refused run must not be reported for that mode at all. Verified refusals are in
`preflight-refusals-2026-12-07.txt` (wrong mode claimed, foreign tree absent, wheel claimed while the
checkout shadows it, and an installed package claimed as clean).

## 2. Why RSM-1 alone is not enough — the CI shape

Agent 27's job installs the project; that is a **different mode**, and it is the one a release verdict
will actually be read from. Call it **RSM-CI**: `pip install <wheel>` into a fresh venv, pytest started
from the checkout root, `PYTHONPATH` removed.

Measured on the frozen SHA, RSM-CI has a property that is easy to state wrongly and important to state
correctly:

> With `cwd` = the checkout root, `sys.path[0]` **is** the checkout, so the checkout **shadows** the
> installed wheel in the parent process. The parent runs the tree; **only children started elsewhere
> run the installed copy.** "We install the package, therefore we test the installed package" is false
> in this shape.

Recorded attestation, unpatched full suite, RSM-CI:
`pip arion 0.1.0` · parent `arion.__file__ = /tmp/cand/arion/__init__.py` (tree, shadowing) ·
child outside the tree `= /tmp/wheel-venv/lib/python3.11/site-packages/arion/__init__.py`.

## 3. What each mode measured on the frozen SHA (focused control set, 39 tests)

Targets: `tests/test_f10_child_import_attestation.py`, `tests/test_cli_scheduler_watch.py`,
`tests/test_lock_fairness_subprocess.py`, `tests/test_capabilities.py::test_escape_via_symlink_blocked`,
`tests/test_issue18_audit_regressions.py`. Six skips in total are excluded from "passed"; the two
skip nodes are the known ones (symlink false skip, `[NOTSET]` empty parameter set).

| declared mode | parent imports | child (outside tree) imports | passed | failed | skipped | exit |
|---|---|---|---|---|---|---|
| RSM-1 clean (nothing installed) | tree | **cannot import** | 37 | 0 | 2 | 0 |
| foreign `PYTHONPATH=/tmp/evil` (marked copy) | tree | **foreign tree** | 37 | 0 | 2 | **0** |
| editable (`pip install -e`) | tree | **tree** | 36 | **1** | 2 | **1** |
| RSM-CI (wheel, from checkout) | tree (shadowed) | site-packages | 37 | 0 | 2 | 0 |

Full suite in RSM-CI, unpatched: **2794 passed, 3 skipped, exit 0** (264.99 s). Full suite in RSM-1,
unpatched: **2794 passed, 3 skipped, exit 0** (round-5 runs A0/A). Full suite in *editable*: **1 failed,
2793 passed, 3 skipped, exit 1** (round-5 run B). Three numbers, three modes, never pooled.

## 4. The consequence for Agent 27

1. **Declare the CI mode explicitly in the workflow**, because the two install shapes disagree today:
   `editable` is red, `wheel`/`none` are green, and the disagreement is one node.
2. **Do not read `2794 passed` as "the installed package passes".** In RSM-CI the parent executes the
   checkout; the installed copy is exercised only by children. If the intention is to test the wheel,
   pytest must run with `cwd` outside the checkout — a different mode with different failures (round 3,
   matrix case C6: fails closed with `crash child imported another tree`).
3. **Gate acceptance needs both modes** (round-5 RC-4): the same exit code and the same failed-node set
   in RSM-1 and RSM-CI, each with its own manifest. Today that check fails on `editable` only.
4. Whichever mode is chosen, emit the manifest: `runner_preflight.py` (declaration + refusal) and
   `check_environment_declaration.py` (D1–D8 verdict) already consume it.

## 5. Non-goals

RSM-1 says nothing about durability, replay or credentials; it fixes only *which tree a count is about*.
It does not choose the CI mode for Agent 27, and it does not excuse a red mode — a mode that disagrees
is a finding, not a preference.
