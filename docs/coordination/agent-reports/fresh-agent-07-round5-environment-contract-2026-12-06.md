# Fresh-07 — Round 5, Phase A: environment dependence confirmed at the frozen SHA, and a runner-environment contract with an executable checker

**Agent:** Fresh-07 (independent validator; new identity — no Agent 1–30 role, permission or branch
ownership is inherited). **Round:** Issue #78, Phase A ("confirm and specify"); assignment line
`Fresh-06/07: subprocess inventory, import attestation and hermetic environment matrix with Agents
27/29`.
**Published through:** PR #75 (open, draft, unmerged) → `coordination/30-agent-work-orders-2026-12-05`.
**Evidence class:** **local sandbox measurements. Not CI.** The frozen SHA has no CI (re-verified this
round: `check-runs = 0`, combined status `pending` with `total_count = 0`, `.github/` absent → HTTP 404).
**No production code, test, fixture, gate, workflow, ADR or other agent's file was edited.**

| item | value |
|---|---|
| report commit SHA | recorded in `evidence/fresh-agent-07/round5/report-commit.txt` (a file cannot contain its own commit) |
| source SHA under test | `5c505a413de867d485a53ad8d66da5bd097cb9c2` (`candidate/reliability-2026-12-05`, frozen) |
| `main` at time of work | `77dad38ed05e4992a471f86c205a626e96ab81a0` (matches Issue #78 §1) |
| PR base branch head | `a4e3fa4b8a6de86d5f56903e54281d2ca54950eb` (`coordination/30-agent-work-orders-2026-12-05`) |
| test environment | Linux x86-64 sandbox, CPython **3.11.2**, pytest **9.2.0**, isolated export at `/tmp/cand`, venv `/tmp/cand-venv` |
| prior rounds of this lane | round 2 (report `…-hermetic-environment-2026-12-06.md`), round 3 (report `…-candidate-5c505a4-hermeticity-2026-12-06.md`) |

## 1. Frozen-state verification (read-only)

`git ls-remote` immediately before the work: `candidate/reliability-2026-12-05` =
`5c505a41…`, `main` = `77dad38…`, coordination branch = `a4e3fa4b…`. Nothing was moved, force-pushed or
created; the candidate was exercised only through a `git archive` export of the SHA into `/tmp/cand`
(`.git` removed, so no repository object can be reached from the run).

`arion.__file__` was attested in the parent process for every run below, and a standalone child script
executed from outside the tree was used to attest what a child imports
(`logs/…`, section 4 of `f10-mechanism-2026-12-06.txt`).

## 2. Phase A verdict on Issue #78 §2.7 — **REPRODUCED**

§2.7 states two things. Both were re-measured from scratch this round on the frozen SHA.

| # | claim as written in Issue #78 | verdict | evidence |
|---|---|---|---|
| 2.7-a | "clean/uninstalled and editable-install executions disagree" | **REPRODUCED** | same tree, same interpreter, same cwd, same invocation; only the install mode differs → exit 0 vs exit 1 (§3) |
| 2.7-b | "an editable-install child-import expectation failed" | **REPRODUCED** | `tests/test_f10_child_import_attestation.py::test_f10_standalone_script_that_cannot_import_fails_loudly` fails in that mode only (§3, §4) |
| 2.7-c | "the runner environment must be explicit and reproducible" | **SPECIFIED** | RC-1…RC-6 below, with an executable checker and positive/negative controls (§5, §6) |

No third reading was found: the disagreement is not flaky, it is deterministic in each mode, and it is
confined to exactly one node out of 2 797 collected.

## 3. The measurements (frozen SHA, isolated export, one command)

Canonical invocation — the one this lane proposes and the checker enforces:

```
<py> -m pytest -o addopts="" -q -p no:cacheprovider -rA --junitxml=<run>.xml [targets…]
```

| run | install mode | collected | passed | failed | skipped | xfailed | exit | wall |
|---|---|---|---|---|---|---|---|---|
| A0 `run-A0-clean-uninstalled-nojunit.log` | **none** | 2 797 | **2 794** | 0 | 3 | 0 | **0** | 227.27 s |
| A `run-A-clean-uninstalled-junit.log` (+`.xml`) | **none** | 2 797 | **2 794** | 0 | 3 | 0 | **0** | 224.20 s |
| B `run-B-editable-installed-junit.log` (+`.xml`) | **editable** (`pip install --no-deps -e /tmp/cand`) | 2 797 | 2 793 | **1** | 3 | 0 | **1** | 218.47 s |
| F-clean `f_issue18_clean.log` | none, `tests/test_issue18_audit_regressions.py` only | 24 | 23 | 0 | 1 | 0 | 0 | 1.41 s |
| F-editable `f_issue18_editable.log` | editable, same target | 24 | 23 | 0 | 1 | 0 | 0 | 1.17 s |

All rows: `PYTHONPATH` **removed** (`env -u PYTHONPATH`), cwd = `/tmp/cand` = `sys.path[0]`,
`arion.__file__ = /tmp/cand/arion/__init__.py`, no deselection, no `-k`, no xfail, no error.

Exact node identities (JUnit `testcase` elements of run B — file:line from the log is only a locator):

| node ID | outcome |
|---|---|
| `tests/test_f10_child_import_attestation.py::test_f10_standalone_script_that_cannot_import_fails_loudly` | **FAILED** (installed only) |
| `tests/smoke/test_live_provider.py::test_live_provider_full_path` | skipped — `ARION_LLM_BASE_URL/ARION_LLM_API_KEY not set` (legitimate, environment-gated) |
| `tests/test_capabilities.py::test_escape_via_symlink_blocked` | skipped — `symlinks not supported on this platform` (**false skip**, Fresh-02/Fresh-07 round 2) |
| `tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant[NOTSET]` | skipped — `got empty parameter set for (probe, finding, invariant)` (`UNFIXED_GATES = []`; must be a FAIL in release mode) |

**Cross-check against Fresh-01** (PR #73 note, 2026-12-06T06:35Z, independent harness: detached
worktree, forced import, five runs of 236–246 s): `2797 collected → 2794 passed, 3 skipped, exit 0`.
My two clean runs (A0, A) reproduce that triple **exactly**, on a different export and a different
venv. The clean row is therefore independently reproduced by two agents; the red row is the same tree
measured with the package installed. **Neither row may be pooled with the other** (RC-6); together
they are the entire finding.

## 4. Why the red row exists — mechanism, and a second defect inside the same assertion

`tests/test_f10_child_import_attestation.py:80-89` at the frozen SHA:

```python
def test_f10_standalone_script_that_cannot_import_fails_loudly(tmp_path):
    """A standalone run that cannot import the candidate must not print a verdict."""
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    out = subprocess.run(
        [sys.executable, str(REPO / "scripts" / "audit_issue18_repro.py"),
         "--case", "crash_append_duplicate"],
        capture_output=True, text=True, timeout=180, cwd=str(tmp_path), env=env,
    )
    assert out.returncode != 0
    assert "reproduced" not in out.stdout          # ← the only assertion that fails
```

Two independent problems, both demonstrated in `f10-mechanism-2026-12-06.txt` without touching the test:

1. **The premise is inherited, not constructed.** Deleting `PYTHONPATH` does not make the child unable
   to import the candidate: an editable (or wheel) install makes `import arion` succeed from *any*
   cwd. Measured: child script run from `/tmp/outside` → `child_arion=/tmp/cand/arion/__init__.py`,
   exit 0. So the docstring's premise is false in the mode CI uses, and the test can only be green
   where the package is absent.
2. **The assertion tests a JSON *key*, not a verdict.** When the script does run, it emits
   `{… "reproduced": false, …}` — so the literal substring `reproduced` is present even when the case
   was **not** reproduced, and `assert "reproduced" not in out.stdout` fails on a correct run. The
   assertion can only pass when the script prints nothing at all, i.e. when it crashed on import.

Minimal test-only remedies (proposals; **not implemented**, `tests/**` is Agent 29's lane with Agent
1's written ownership decision):

- **force the precondition**: run the child with `-I -S`. Demonstrated on the same installed tree:
  `python -I -S scripts/audit_issue18_repro.py` → `ModuleNotFoundError: No module named 'arion'`,
  exit 1, no `reproduced` in stdout → both assertions hold in **every** install mode; or
- **assert the parsed field** (`json.loads(out.stdout).get("reproduced") is not True`) so a correct
  negative run is not failed by a dictionary key; or
- assert on the child's own attestation file (the round-3 mechanism already written for the other F10
  tests), which is install-mode independent by construction.

Either single change makes the gate satisfy RC-4.

## 5. What does **not** follow from this — scope protection for Phase B

- **This is not a production regression and must not consume Agent 6's remediation budget.** In the
  clean mode the same 2 797 collected tests are green including every other F10 attestation test, and
  the property "a crash child imports the tree under test" passes in both modes (round 3 matrix
  `matrix-candidate-5c505a4.txt`, cases C1–C5/C9/A1/A2). Only the "cannot import" control changes
  colour.
- **The candidate is not green in the mode a normal CI job would use.** Installing the package is the
  ordinary CI prerequisite, so today's CI-shaped verdict for `5c505a41` is `1 failed / exit 1`. This
  is the one sentence Agent 27 and Agent 28 need from this lane: *do not report 2 794 passed as the
  candidate's CI result.*
- **The skip set is not a skip set.** Two of the three skips are not legitimate environment gates; a
  release-mode run must fail on them (RC-5), independent of the install question.

## 6. Proposed minimal acceptance criteria (Normative text in `RUNNER-ENVIRONMENT-CONTRACT.md`)

| id | criterion | one-line test |
|---|---|---|
| **RC-1** | A count is evidence only with its eight-axis environment declaration (SHA, install mode, `PYTHONPATH`, cwd, `sys.path[0]`, invocation, python/pytest versions, attested `arion` path + child attestation) | every manifest carries all axes, non-empty |
| **RC-2** | One canonical invocation (`-o addopts="" -q -p no:cacheprovider -rA --junitxml=…`); `-qq`, filters, `-x`, `--maxfail`, `--ignore` forbidden in release runs | checker D5 |
| **RC-3** | `collected == passed+failed+skipped+xfailed+xpassed+errors`, reconciled against JUnit totals, `exit 0 ⇔ failed=errors=xpassed=0`; exit 4 / zero passed is a FAIL | checker D2, D4 |
| **RC-4** | **Environment invariance:** a release-critical gate must return the same exit code *and the same failed-node set* in ≥ 2 declared environments differing only in install mode (`none`, `editable`). Disagreement is a FAIL of the gate, not a choice of the friendlier row | checker D8 |
| **RC-5** | Zero-tolerance accounting: every skip/xfail has a node ID and is allowlisted; empty parameter set, xpass under strict, uncollected node or setup error = FAIL; `evidence_class: local ≠ ci` | checker D6, D1 |
| **RC-6** | One manifest per `(SHA, environment, invocation)`; counts are never pooled across SHAs or environment rows | checker D8 (refuses multi-SHA sets) |

These are **proposals from a validator**. They become binding only if Agent 1 records ownership and
Agent 27 adopts them; nothing here edits a shared gate, and RC-4/RC-5 deliberately describe what a
*gate* must satisfy rather than changing any existing gate.

## 7. The checker and its controls

`check_environment_declaration.py` executes D1–D8 (RC-1…RC-6) over any set of manifests;
`log_to_manifest.py` produces the manifests from a pytest log + JUnit XML. Both are stdlib-only and
narrowly scoped to this lane's evidence directory.

**Synthetic controls** (`controls-2026-12-06.txt`, manifests in `controls-manifests/`, built by
`make_controls.py`; every synthetic row is `synthetic: true`, `evidence_class: local`):

| control | expected | observed |
|---|---|---|
| `pos-1` — two declared environments, identical counts, exit 0 | PASS, rc 0 | **PASS 15/15, rc 0** |
| `neg-1` — install mode flips one node (the real shape) | FAIL D8 | **FAIL D8**, names `…test_f10_standalone_script_that_cannot_import_fails_loudly` |
| `neg-2` — counts pooled across two SHAs | FAIL | **FAIL D8** "manifests span 2 SHAs" |
| `neg-3` — `-qq`, missing `-rA`/`--junitxml`, extra skip | FAIL D5/D6 | **FAIL D5 + D6** |
| `neg-4` — exit 0 while one test failed | FAIL D4 | **FAIL D4** |
| `neg-5` — `install=none` but `arion` from site-packages | FAIL D3 | **FAIL D3** |
| `neg-6` — exit 4, nothing collected | FAIL D4 | **FAIL D4** |
| `neg-7` — log summary contradicts JUnit totals | FAIL D2 | **FAIL D2** |
| `neg-3` with a narrow allowlist | FAIL D6 | **FAIL D6** "skip not allowlisted" |

**On the real frozen-SHA data** (`real-frozen-5c505a4-check-2026-12-06.txt`):

| input | verdict |
|---|---|
| pair (none, editable), strict allowlist (only the live-provider skip) | **FAIL 12/15** — D6 flags both non-environmental skips; D8 flags F10 |
| pair (none, editable), triage allowlist (all three skips declared) | **FAIL 14/15** — **D8 alone**: "environment-dependent verdict: clean-uninstalled exit 0 vs editable-installed exit 1", naming the exact node |
| focused issue-18 module in both modes (23 passed / 1 skipped each) | **PASS 15/15, rc 0** — real-data positive control: agreement across install modes |

The checker also found a defect in its own first version while being run on real node IDs: `fnmatch`
reads `[NOTSET]` in a parameterised node ID as a bracket class, so an exact allowlist entry silently
did not match. Fixed (exact match takes precedence, glob only when the pattern contains `*`/`?`) and
re-verified against all nine controls. Recorded because it is the same class of error the contract is
meant to catch: an identity that is not compared as an identity.

## 8. Coordination and overlap boundaries

| owner | what I need from them | what I did **not** do |
|---|---|---|
| **Agent 27 (CI)** | run the release suite in **both** declared environments on the new SHA and emit the manifest pair; adopt or reject RC-1…RC-6 | no workflow, `.github/**`, runner flag or CI claim |
| **Agent 29 (harness)** | choose one of the three RC-4-conforming remedies for the F10 control; it is a test-only change under Agent 1's ownership decision | no edit to `tests/**`, conftest or any shared gate |
| **Fresh-06 (PR #65)** | their inventory of 86 child-spawning tests / 10 attesting children is the population RC-1's `child_attestation` axis applies to; I did not re-count it | no overlap with their inventory |
| **Agent 1** | decide whether RC-4 becomes a gate requirement; record the new candidate SHA | no integration record, no lineage claim |
| **Agent 28** | the only externally usable sentences from this lane are §5's three bullets | no release verdict, no PASS claim |

## 9. Limitations and what was not run

- **Local only, no CI.** 0 check-runs and no `.github/` at the frozen SHA. Every number here is
  `evidence_class: local`.
- **One host, one interpreter** (CPython 3.11.2, pytest 9.2.0). A wheel install was not re-exercised
  this round (round 3 covers it: cwd outside the checkout fails closed).
- **The 18-case environment matrix was not re-run** this round: the SHA is immutable and round 3's
  `matrix-candidate-5c505a4.{json,txt}` remains the record. It is *not* re-asserted as fresh evidence.
- The editable install was made into a `.git`-less export with `--no-deps`; a setuptools-scm-derived
  version string is therefore whatever the export produced (`arion 0.1.0`), which does not affect any
  test outcome but is part of the declared environment.
- JUnit XML for the two release runs is committed (`logs/*.xml`); it is regenerable from the
  documented invocation.
- Concurrency flake: Fresh-01 reported one unexplained full-suite failure in six runs. My three
  full-suite runs this round all behaved deterministically (0 / 0 / 1 failures), so I neither confirm
  nor clear it; it is their evidence, not mine.

## 10. Blocker for Phase C

Nothing in this lane can advance until Agent 1 designates a **new immutable SHA** carrying the agreed
production and test-only changes. When that exists, the revalidation is mechanical and cheap:

1. export the new SHA; run the pair at `install=none` and `install=editable` with the canonical
   invocation (~4 min each, overlapping evidence directories, never in parallel on one tree);
2. regenerate the two manifests with `log_to_manifest.py`;
3. `check_environment_declaration.py <clean> <installed> --allow-skip …` must exit **0** — that single
   exit code is the RC-4 verdict;
4. publish round 6 with both rows, both exit codes and the checker output.

Until then my verdict for the frozen SHA is unchanged: **HOLD** — environment-dependent gate (RC-4
violation, D8), two non-environmental skips that release mode must reject (RC-5, D6), and no CI.

## 11. Verbatim reproduction

```bash
SHA=5c505a413de867d485a53ad8d66da5bd097cb9c2
git archive "$SHA" | tar -x -C /tmp/cand          # export; no .git inside
python3 -m venv /tmp/cand-venv && /tmp/cand-venv/bin/pip install -q pytest

# environment 1: none
cd /tmp/cand && env -u PYTHONPATH /tmp/cand-venv/bin/python -m pytest \
  -o addopts="" -q -p no:cacheprovider -rA --junitxml=/tmp/onb/r5_clean.xml

# environment 2: editable
/tmp/cand-venv/bin/pip install -q --no-deps -e /tmp/cand
cd /tmp/cand && env -u PYTHONPATH /tmp/cand-venv/bin/python -m pytest \
  -o addopts="" -q -p no:cacheprovider -rA --junitxml=/tmp/onb/r5_installed.xml

# manifests + contract check
EV=docs/coordination/agent-evidence/fresh-agent-07/round5
python3 $EV/check_environment_declaration.py \
  $EV/manifests/frozen-5c505a4/clean-uninstalled-release.json \
  $EV/manifests/frozen-5c505a4/editable-installed-release.json \
  --allow-skip 'tests/smoke/**' \
  --allow-skip 'tests/test_capabilities.py::test_escape_via_symlink_blocked' \
  --allow-skip 'tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant[NOTSET]'
```

## 12. Scope confirmation

`git diff --stat a4e3fa4b8a6de86d5f56903e54281d2ca54950eb -- arion tests scripts pyproject.toml .github
docs/adr` is empty. This round's diff is confined to
`docs/coordination/agent-reports/fresh-agent-07-*` and
`docs/coordination/agent-evidence/fresh-agent-07/round5/**`. No merge, force-push, deployment,
release, candidate branch or ref movement was performed; Issue comments are 403 for this integration,
so this work is published in PR #75's conversation.
