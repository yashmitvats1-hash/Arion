# Runner-environment contract — minimal acceptance criteria (Fresh-07, Round 5 Phase A)

**Owner:** Fresh-07 (independent validator). **Issue:** #78, §2.7 and §4 Phase A ("publish minimal
acceptance criteria"), §3 (`Fresh-06/07: … hermetic environment matrix with Agents 27/29`).
**Frozen baseline:** `candidate/reliability-2026-12-05` = `5c505a413de867d485a53ad8d66da5bd097cb9c2`;
`main` = `77dad38ed05e4992a471f86c205a626e96ab81a0`. **Status:** proposal from a validator — *not* a fix,
*not* an approved gate change, *not* CI. Normative for nobody until Agent 1 records ownership
(shared gates) and Agent 27 adopts it for the CI lane.

## Why a contract rather than a command

Round 2 and round 3 measured the same tree, the same node IDs and the same command producing two
different verdicts:

| environment | F10 child-import control | full suite at `5c505a41` |
|---|---|---|
| `arion` not installed, cwd = tree | 1 passed, exit 0 | 0 failed (Fresh-01: `2794 passed, 3 skipped`) |
| `arion` installed editable, cwd = tree | **1 failed**, exit 1 | **1 failed, 2793 passed, 3 skipped**, exit 1 |

Nothing about the source differs between those rows. So a bare count ("2794 passed") is not a
statement about the tree; it is a statement about *the runner that measured it*. The fix is to make
the runner part of the measurement, and to require the gate to survive both runners.

## RC-1 — A count is only evidence with its environment declaration

Every recorded count must carry all eight axes, verbatim, in the same artefact:

| axis | allowed values | why it changes the verdict |
|---|---|---|
| `source_sha` | 40-hex | the only identity that matters downstream |
| `install` | `none` \| `editable` \| `wheel` | determines whether `import arion` reaches the tree or site-packages |
| `pythonpath` | `unset` \| literal value | a foreign tree on `PYTHONPATH` silently wins over cwd |
| `cwd` | absolute path | with `-m`, cwd is `sys.path[0]`, so it decides which tree is imported |
| `sys_path0` | absolute path | must equal the tree under test, or the run is about another tree |
| `invocation` | full argv string | `addopts`, `-k`, `-qq` change what is counted |
| `python_version`, `pytest_version` | exact | collection semantics change between majors |
| `arion_file` (+ child attestation) | absolute path(s) | the only proof that the run touched the tree it claims |

`PYTHONPATH=""` is *not* `unset` for record-keeping purposes, even though CPython treats it alike:
record `unset` only when the variable was removed (`env -u PYTHONPATH`).

## RC-2 — One canonical invocation

```
<python> -m pytest -o addopts="" -q -p no:cacheprovider -rA \
         --junitxml=<run>.xml [targets…]
```

- `-o addopts=""` — the project's own addopts must not contribute flags to a release count.
- `-p no:cacheprovider` — no verdict may depend on a `.pytest_cache` from a previous run.
- `-rA` — the counts line and the short summary are part of the artefact.
- `--junitxml` — the **only** way to get node-ID-grade identities for skips and xfails. `-rA` reports
  `SKIPPED [1] tests/test_capabilities.py:53: …` (a file:line locator); a JUnit `testcase` element
  carries the paramaterised node ID. Release counts must be reconcilable node by node.
- `-qq` is forbidden: it suppresses the counts line. `-q` is required.

## RC-3 — Counts must reconcile, and the exit code must agree with them

`collected == passed + failed + skipped + xfailed + xpassed + errors`, and `exit 0 ⇔ failed = errors =
xpassed = 0`. An exit code of 4 with "no tests ran", or exit 0 with zero passed tests, is a **FAIL**,
not a vacuous pass — this is how the pre-candidate F10 node ID behaved (round 3, `no tests ran`).

## RC-4 — Environment invariance is a gate property (the central criterion)

> A release-critical gate must return the same verdict — same exit code and the same set of failed
> node IDs — in **at least two declared environments that differ only in install mode**: `none` and
> `editable` (add `wheel` where a wheel is produced).

Disagreement is a **FAIL of the gate**, not a choice of the friendlier environment, and must not be
resolved by recording the green row. The F10 child-import control currently violates RC-4 by
construction: it asserts that a standalone child *cannot import `arion`*, which is true only when
nothing is installed. In CI (where the package is installed) the assertion is false and the test
fails. Two conforming remedies, both test-only and both Agent 29's lane:

1. **Assert the precondition instead of inheriting it** — build the child environment explicitly
   (`-S`, `PYTHONNOUSERSITE=1`, empty `PYTHONPATH`, cwd outside the tree) so "cannot import" is a
   property of the child's declared environment; or
2. **Assert on the child's own attestation** — have the child write the tree it imported and assert
   on that artefact, which is true in every install mode.

Fresh-07 does **not** implement either; changing `tests/**` gates needs Agent 1's written ownership
decision (Issue #78 §3, Agent 29) and Agent 6 owns production code.

## RC-5 — Zero-tolerance accounting

A release manifest FAILs if any of: a skip or xfail lacks a node ID; a skip or xfail is not on the
declared allowlist; a parameter set is empty (`got empty parameter set` — the `UNFIXED_GATES = []`
case); an `xpass` occurs under strict mode; a test is uncollected or a setup error occurs. Local
results carry `evidence_class: local` and may never be described as CI; only a manifest produced by a
real Actions run on the same immutable SHA carries `evidence_class: ci`.

## RC-6 — Separate manifests, never pooled counts

One manifest per `(source_sha, environment, invocation)`. Counts from different SHAs or different
environment rows are never added, averaged or compared as if they were replicates.

## Enforcement (shipped with this note, test-only)

| artefact | role |
|---|---|
| `log_to_manifest.py` | turns a pytest log + JUnit XML into a declared manifest (RC-1, RC-2, RC-3) |
| `check_environment_declaration.py` | executes checks D1–D8, i.e. RC-1…RC-6, over any set of manifests |
| `manifests/*.json` | the measured frozen-SHA rows used as positive/negative controls |
| `controls-2026-12-06.txt` | control run output: the checker must reject the real disagreement and accept agreement |

`D8 env-invariance` is the mechanical form of RC-4: given the two real frozen-SHA manifests it must
exit 1 and name `tests/test_f10_child_import_attestation.py::test_f10_standalone_script_that_cannot_import_fails_loudly`;
given two agreeing manifests it must exit 0.

## Who owns what (no overlap)

- **Agent 29** — harness false-green audit; owns the test-only corrections to the F10/symlink/hang
  tests. This note defines the criterion those corrections must satisfy.
- **Agent 27** — CI lane; owns the workflow and any release-mode runner flags. This note defines the
  manifest the workflow must emit and the two-environment shape it must run.
- **Fresh-06** — subprocess inventory and child attestation coverage. RC-1's `child_attestation` axis
  is the intersection; they count which tests attest, I require the attestation for a count to count.
- **Fresh-07 (me)** — the declaration, the checker and the frozen-SHA measurements. No `arion/**`,
  no `tests/**`, no shared gate, no workflow, no `.github/**` edit in this lane.
