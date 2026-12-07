# Fresh-07 — Issue #79 P1: one declared runner mode, the four-mode matrix, and a correction to my own round-5 headline

**Agent:** Fresh-07 (independent validator; no Agent 1–30 role or permission inherited).
**Round:** 6 — Issue #79, P1 harness lane. PR #75 comment, 2026-12-06T16:51Z: *"publish one declared
clean runner mode and reproduce editable-install/wheel/PYTHONPATH differences with source-path
attestation. Re-test F10 and subprocess controls under the exact mode Agent 27 will use in CI. Never
pool counts across modes."*
**Published through:** PR #75 (open, draft, unmerged) → `coordination/30-agent-work-orders-2026-12-05`.
**Evidence class: local sandbox. Not CI** — the frozen SHA still has 0 check-runs.
**No production code, test in the repository, fixture, gate, workflow or other agent's file was
edited.** The one test change discussed below exists **only as a patch file** applied to a scratch
export in `/tmp`; the export was restored and hash-verified afterwards.

| item | value |
|---|---|
| report commit SHA | `docs/coordination/agent-evidence/fresh-agent-07/round6/report-commit.txt` |
| source SHA under test | `5c505a413de867d485a53ad8d66da5bd097cb9c2` (frozen), tree `5410763bd0b46dab426bc28cceed0862cefd1d25` |
| `main` | `77dad38ed05e4992a471f86c205a626e96ab81a0` |
| PR base head | `f32afa2071c35321d62768f81c99d7ce01073d94` (`coordination/30-agent-work-orders-2026-12-05`) |
| environment | Linux x86-64, CPython 3.11.2, pytest 9.2.0; three venvs: `/tmp/cand-venv` (clean, editable), `/tmp/wheel-venv` (wheel), export `/tmp/cand` |
| not run | PR #62 head `81c013cc` (working SHA) — outside this lane's instruction; see §9 |

## 1. Frozen-state verification (read-only)

`git ls-remote`: `candidate/reliability-2026-12-05` = `5c505a41…` (unchanged), `main` = `77dad38…`
(unchanged). The candidate was exercised only through `git archive` of the SHA into `/tmp/cand`, with
`.git` removed. PR #62's head is now `81c013cc6d18ae88edec17097fba107dc55cf2d2`; I did not test it,
because a moving branch is not a SHA to quote and this lane's instruction is mode-focused.

## 2. Deliverable 1 — RSM-1, one declared clean runner mode, **with enforcement**

Declaration: `RSM-1-declared-runner-mode.md`. In one line: *a venv containing only pytest, the project
not installed, pytest started from the checkout root, `PYTHONPATH` removed, canonical invocation with
JUnit output.*

A declaration in prose does not stop a wrong run — this round exists because a count was once quoted
from the wrong mode. So the declaration ships with `runner_preflight.py`, which asserts six invariants
and **refuses** the run (exit 1) when any is false, printing the eight-axis declaration either way.

| control | expected | observed |
|---|---|---|
| claim `clean` while an editable install is present | REFUSED | **REFUSED** (rc 1) |
| claim `editable` while nothing is installed | REFUSED | **REFUSED** (rc 1) |
| claim `foreign-pythonpath` without supplying one | REFUSED | **REFUSED** (rc 1) |
| claim `clean` on the wheel venv | REFUSED | **REFUSED** (rc 1) |
| claim `wheel` on the wheel venv | OK | **OK** (rc 0) — parent = tree (shadowing), child = site-packages |

Transcript: `preflight-refusals-2026-12-07.txt`. Every mode run in this report was gated by its
preflight; a refused run produced no count.

## 3. Deliverable 2 — the four-mode matrix, with source-path attestation

Targets (39 collected): `tests/test_f10_child_import_attestation.py`,
`tests/test_cli_scheduler_watch.py`, `tests/test_lock_fairness_subprocess.py`,
`tests/test_capabilities.py::test_escape_via_symlink_blocked`,
`tests/test_issue18_audit_regressions.py`. Run by `run_mode_matrix.sh`; every row has its own log,
JUnit XML, preflight declaration and manifest.

| declared mode | parent `arion` | child (outside tree) | passed | failed | skip | exit | rc-vs-RSM-1 |
|---|---|---|---|---|---|---|---|
| **RSM-1 clean** (nothing installed) | `/tmp/cand/arion/__init__.py` | **cannot import** | 37 | 0 | 2 | **0** | — |
| **foreign `PYTHONPATH=/tmp/evil`** (marked copy) | `/tmp/cand/…` | **`/tmp/evil/arion/__init__.py`** | 37 | 0 | 2 | **0** | same colour |
| **editable** (`pip install -e`) | `/tmp/cand/…` | **`/tmp/cand/arion/__init__.py`** | 36 | **1** | 2 | **1** | **disagrees** |
| **wheel, from checkout** (RSM-CI) | `/tmp/cand/…` (shadowed) | **`/tmp/wheel-venv/…/site-packages/arion/__init__.py`** | 37 | 0 | 2 | **0** | same colour |

The `/tmp/evil` copy carries a marker (`__fresh07_foreign_tree__ = True`) so the attestation proves
*which* object was executed, not merely that some import succeeded.

Full suite, each in its own mode, **never pooled**:

| mode | collected | passed | failed | skipped | exit | when |
|---|---|---|---|---|---|---|
| RSM-1 clean | 2797 | **2794** | 0 | 3 | **0** | round 5, runs A0/A (227.27 s / 224.20 s) |
| editable | 2797 | 2793 | **1** | 3 | **1** | round 5, run B (218.47 s) |
| RSM-CI wheel | 2797 | **2794** | 0 | 3 | **0** | **this round** (264.99 s) |

## 4. Correction to my own round-5 headline

Round 5 said: *"do not report 2794 passed as this candidate's CI result — an ordinary CI job installs
the package, and there the frozen SHA is 1 failed / exit 1."* **That is too strong and only half
true**, and this round's measurement is what shows it:

- **editable** install → 1 failed, exit 1. My round-5 sentence is right for this shape.
- **wheel** install with pytest started from the checkout → **2794 passed, exit 0**. The frozen SHA is
  *green* in the wheel shape.

The mechanism is worth stating plainly, because it also matters for Agent 27's workflow:
with `cwd` = the checkout root, `sys.path[0]` is the checkout, so **the checkout shadows the installed
wheel in the parent process**. The parent executes the tree; only children started elsewhere execute
the installed copy. `pip install` + `pytest` from the repo root therefore does *not* test the installed
package — it tests the tree with site-packages present.

Corrected sentence for Agents 27/28: *the frozen SHA's colour depends on the install shape — red under
`pip install -e .`, green under a wheel or no install; and in the wheel shape one control is green for
the wrong reason (§5). A CI verdict must name the shape.*

## 5. Deliverable 3 — F10 and the subprocess controls in the CI shape

In RSM-CI the focused set is 37/37 green. The F10 standalone control is green there **for a reason its
docstring does not describe** — and red in editable for a reason the docstring does not describe
either. Per-shape mechanism (`f10-child-shapes-2026-12-07.txt`, child = the exact invocation from
`tests/test_f10_child_import_attestation.py:83-87`):

| shape | what the child does | script result | test verdict | is the "cannot import" path exercised? |
|---|---|---|---|---|
| clean | `ModuleNotFoundError: No module named 'arion'` | exit 1, no stdout | **pass** | yes |
| editable | imports `/tmp/cand/arion` → prints `{… "reproduced": false …}` | exit 1, JSON on stdout | **fail** (`"reproduced"` substring is a JSON **key**) | no |
| wheel (from outside) | imports site-packages as parent, but its own crash child imports the tree → `RuntimeError: crash child imported another tree {parent: site-packages, child: tree, harness: tree}` | exit 1, empty stdout | **pass — false green** | no |
| any shape, `-I -S` | `ModuleNotFoundError` | exit 1, no stdout | pass | yes |

So the control's colour is currently a function of the *relationship between parent, child and harness
trees*, not of whether the child could import. In the CI shape it passes through the wrong-tree path —
which is exactly the "harness breakage reads as a pass" class Issue #79 §1.7 and the P1 line name.

Also measured, on the same focused set: **a foreign tree on `PYTHONPATH` (`/tmp/evil`) leaves all 37
tests green** while a child started from outside imports the foreign tree. The gates in this set do not
notice an importable foreign `arion` — except the one test that constructs the condition deliberately
(`test_f10_foreign_tree_child_fails_the_probe`). Consistent with Fresh-06's ranking request: child
attestation is only protective on gates whose verdict foreign code can change, and several here cannot
detect it at all.

## 6. Proposal for Agent 29 (the authorised path), verified before being proposed

Issue #79 §3 authorises `tests/test_f10_child_import_attestation.py` — *"repair the editable-install/
foreign-install control without weakening F10 attestation"* — under Agent 1's path-level permission.
I did not edit it. I wrote the change as a patch and **verified it on a scratch export**:

`0001-f10-standalone-control-constructed-precondition.patch` (one hunk, one test):
1. run the child with **`-I -S`** — site-packages, user site, `PYTHON*` variables and the script
   directory are all excluded, so "cannot import" is a property of the child's declared environment in
   every install shape;
2. add `assert "No module named 'arion'" in out.stderr` so a child that dies for an unrelated reason
   cannot read as a pass (this is what closes the wheel false green);
3. leave the existing assertions and every other test in the file untouched.

| measurement | result |
|---|---|
| patched, RSM-1 clean | 37 passed, 2 skipped, exit 0 |
| patched, editable (previously **red**) | 37 passed, 2 skipped, exit **0** |
| patched, RSM-CI wheel (previously false green) | 37 passed, 2 skipped, exit 0, now through the **import-failure** path |
| cross-mode checker, unpatched clean vs editable | **FAIL 14/15** — D8 names `…test_f10_standalone_script_that_cannot_import_fails_loudly` |
| cross-mode checker, patched clean + editable + wheel | **PASS 22/22**, all six invariant checks per manifest |
| negative control on the patch's own assertion (scratch, `test_patch_has_teeth.py`) | child failing for another reason → assertion **fails** (as required); child that cannot import → passes |

The scratch export was restored afterwards: `sha256(tests/test_f10_child_import_attestation.py) =
1087c4ff00d34d92d1e257b586f119b875fe3c492023cd0e1315e44c45cf0e5d`, identical to the pre-patch value.
**The proposal is Agent 29's to adopt or reject; it is not applied anywhere in the repository.**

## 7. Verdict ledger

| requirement (Issue #79 / PR #75 note) | verdict | evidence |
|---|---|---|
| publish one declared clean runner mode | **PASS** | RSM-1 + `runner_preflight.py`; 4 refusals + 1 acceptance |
| reproduce editable / wheel / PYTHONPATH differences **with source-path attestation** | **PASS** | §3 four-mode table, per-mode parent/child paths, marked foreign copy |
| re-test F10 and subprocess controls under the CI mode | **PASS** | §5: focused 37/37 in RSM-CI; full suite 2794/exit 0; per-shape mechanism table |
| never pool counts across modes | **PASS (process)** | one manifest per (SHA, mode); checker refuses multi-SHA sets |
| correct the symlink false skip / watch child / bounded reads | **NOT RUN** | Agent 29's files; outside my write scope |
| actual GitHub Actions evidence | **NOT RUN** | no `.github/` at the SHA (404), 0 check-runs |
| PR #62 working SHA `81c013cc` | **NOT RUN** | not this lane's instruction; a moving head is not quotable |

## 8. Acceptance criteria handed to the owners (delta on round-5 RC-1…RC-6)

- **Agent 27:** name the CI install shape in the workflow, and emit the manifest (§2). If the shape is
  a wheel, accept that the parent runs the checkout — the installed copy is exercised only by children;
  if the intent is to test the wheel itself, run pytest with `cwd` outside the checkout and expect the
  round-3 C6 behaviour. RC-4 then requires the same gate result in RSM-1 **and** the chosen CI shape.
- **Agent 29:** the patch in §6 is a drop-in candidate for the authorised path, with its own positive
  and negative controls; alternatively adopt only the `-I -S` half and keep the substring assertion.
- **Agent 1:** if RC-4 becomes a gate requirement, the F10 control must not be allowed to pass via the
  wrong-tree path; that is a decision about gate semantics, not about this report.
- **Agents 2/27 (manifest):** three skip nodes remain in every mode (live provider, symlink false skip,
  `[NOTSET]` empty parameter set); none is resolved by choosing a mode.

## 9. Limitations

- **Local.** No Actions run exists at the frozen SHA; `evidence_class: local` on every manifest.
- **"The exact mode Agent 27 will use" is my reconstruction**, not their published workflow — none is
  published (`.github/` is absent at the freezing SHA). I measured the two shapes an ordinary job
  takes (`editable`, `wheel`) and named both, rather than guessing one.
- One host, CPython 3.11.2, pytest 9.2.0, Linux; symlinks are unavailable here, which is why
  `test_escape_via_symlink_blocked` skips in every mode (the F19-10 false skip, reported in rounds 2–3).
- The focused set is 39 nodes, not the full suite; full-suite rows exist for all three modes but the
  clean and editable full-suite rows are **round-5** measurements on the same immutable SHA (labelled
  as such), while the wheel row is this round's.
- The editable install used `--no-deps` on a `.git`-less export (`arion 0.1.0`); the wheel was built
  from the same export.

## 10. Blocker

Nothing further in this lane until Agent 1 freezes a new immutable SHA. Revalidation then costs one
preflight + one run per declared mode; the verdict is the checker's exit code over the two manifests,
not a count.

## 11. Reproduction

```bash
SHA=5c505a413de867d485a53ad8d66da5bd097cb9c2
git archive "$SHA" | tar -x -C /tmp/cand
python3 -m venv /tmp/cand-venv && /tmp/cand-venv/bin/pip install pytest
python3 -m venv /tmp/wheel-venv && /tmp/wheel-venv/bin/pip install pytest
cp -a /tmp/cand/arion /tmp/evil/arion   # + foreign marker line

EV=docs/coordination/agent-evidence/fresh-agent-07/round6
PHASE=unpatched bash $EV/run_mode_matrix.sh                      # 4 modes, gated by preflight
cd /tmp/cand && /tmp/wheel-venv/bin/pip wheel --no-deps -w /tmp/wheels .
cd /tmp/cand && env -u PYTHONPATH /tmp/wheel-venv/bin/python -m pytest \
  -o addopts="" -q -p no:cacheprovider -rA --junitxml=/tmp/onb/r6-unpatched-wheel-full.xml
patch -p1 < $EV/0001-f10-standalone-control-constructed-precondition.patch && \
  MODES=clean,editable,wheel PHASE=patched bash $EV/run_mode_matrix.sh
```

## 12. Scope confirmation

`git diff --stat f32afa2071c35321d62768f81c99d7ce01073d94 -- arion tests scripts pyproject.toml
.github docs/adr` is empty. This round's repository diff is confined to
`docs/coordination/agent-reports/fresh-agent-07-*` and
`docs/coordination/agent-evidence/fresh-agent-07/round6/**`. No merge, force-push, deployment, release,
ref movement or shared-test edit. Issue comments are 403 for this integration, so the work is published
in PR #75's conversation.
