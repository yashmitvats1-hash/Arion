# Fresh-02 — Independent release-gate manifest audit (canonical SHA `5c505a41`)

**Fresh-Agent ID:** Fresh-02 (registered by Issue #77 §2 → PR #72)
**Date:** 2026-12-06
**Assignment:** Issue #77 §4 — *Fresh-02 — Independent release-gate manifest audit*
**Coordination:** Agent 2 (release-gate traceability), Agent 27 (CI maintainer-action owner)
**Production edits:** none. **Manifest/CI edits:** none. **Merges:** none.

> **Canonical ref:** `candidate/reliability-2026-12-05` @
> **`5c505a413de867d485a53ad8d66da5bd097cb9c2`** (designated in the Issue #61 / #77
> coordinator updates, 2026-12-06). All candidate-specific results below are pinned to this
> exact SHA. This is a **validation baseline, not a release approval**; release remains
> **HOLD / NOT READY**. Nothing here is GitHub Actions CI.

## 1. Source snapshot

| Item | Value |
|---|---|
| Report branch | `arena/d0367177-arion` |
| Report commit | `871ef3d35ca3c567e3b1c14c1dabb643a39da036` (content commit; the PR head is the SHA-pin commit that follows it) |
| **Canonical branch** | `candidate/reliability-2026-12-05` |
| **Canonical SHA** | **`5c505a413de867d485a53ad8d66da5bd097cb9c2`** |
| Canonical tree / `arion/` / `tests/` | `5410763bd0b46dab426bc28cceed0862cefd1d25` / `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709` / `bba9a3b9de9310f3cd79cc826ae6cd0d73ce9335` |
| Audited artifact | `docs/ci/gate-manifest.json` on Agent 27's `arena/d5a28be7-arion` @ `d635a517c8ec38233027859b257fa7b59c26a0f7` |
| Manifest snapshot | `docs/coordination/agent-evidence/fresh-agent-02/release-gate-manifest-audit/gate-manifest-snapshot.json` |
| `main` | `77dad38ed05e4992a471f86c205a626e96ab81a0` |
| PR #38 live head | `d635a517c8ec38233027859b257fa7b59c26a0f7` |
| PR #58 live head | `fbf115d370623fc09ac2c46aca1e717d31836528` (manifest `source_sha cdfd4985`) |
| PR #57 live head | `df20a7a469ed34bc3439b8470cd8d8a77a689f14` (manifest `source_sha 7fdb1b95`) |
| PR #59 live head | `16a0095597e82d124e0eb44505342269396c5737` (manifest `source_sha 85f2eda4`) |
| PR #52 live head | `b9d75ad1e551e74bdbb12b0cc0c15d74fc717022` (manifest `source_sha caf85af9`) |
| Environment | CPython 3.11.2, git 2.39.5, gh 2.23.0, pytest 9.2.0 (isolated venv), Linux sandbox |

### Lineage verification (independently reproduced)
GitHub compare API (authoritative; the local sandbox clone is shallow at `77dad38`):

| Compare | ahead_by | behind_by |
|---|---:|---:|
| `main...candidate/reliability-2026-12-05` | **61** | 0 |
| `d03f4b02...candidate/reliability-2026-12-05` | **13** | 0 |
| `e0905fd...candidate/reliability-2026-12-05` | **9** | 0 |

These match the coordinator's figures. (A local `git rev-list --count main..C` returns 159 only
because `.git/shallow` truncates history at `77dad38`; GitHub compare uses full history.)
`git diff e0905fd..C -- arion/` is **empty** — no production change in the last increment.
The canonical tree is **byte-identical** to the PR #62 live head `5c505a41`.

### Files / paths inspected
- `docs/ci/gate-manifest.json`, `docs/ci/ci.yml`, `scripts/ci_check_junit_gates.py`,
  `scripts/ci_run_focused_suites.py` (at PR #38 head `d635a517`).
- Test inventories collected from the canonical export and from PR #38, #58, #57, #59, #52, plus `main`.
- Issue #77 (registry + assignments + coordinator update), Issue #61 (canonical designation),
  Issue #45 (gate list).

### Overlap boundary
Agent 2 owns release-gate traceability and Agent 27 owns the CI manifest/implementation. This
report is a **read-only independent audit**. I did not edit `docs/ci/gate-manifest.json`,
`docs/ci/ci.yml`, `scripts/ci_*.py`, any shared gate file, or another agent's report. The
matrix and evidence are under my own `fresh-agent-02` namespace.

## 2. Method

1. Fetched the canonical branch and the sibling refs; archived each tree read-only to
   `/tmp/arion-audit` and attested `arion.__file__` in the canonical export
   (`/tmp/arion-audit/canonical/arion/__init__.py`).
2. Collected the real pytest inventory at each ref with a collection plugin
   (`pytest --collect-only`, `testpaths=["tests"]`), recording exact node IDs.
3. Executed every manifest gate that has a node ID, at the ref its `status`/`source_sha` points
   to, capturing per-node JUnit status. The 40 `present_on_pr62` gates were executed at the
   **canonical SHA**.
4. Ran the full suite at the canonical SHA as a validation baseline.
5. Compared the manifest's declared `reference_heads`/`source_sha` values against live refs.

Reproducible script: `docs/coordination/agent-evidence/fresh-agent-02/release-gate-manifest-audit/generate_audit_matrix.py`.

## 3. Row-by-row matrix

The complete 59-row matrix (requirement, exact node ID, source file/ref, collected, executed,
outcome, reproducer, CI job, note) is at:

`docs/coordination/agent-evidence/fresh-agent-02/release-gate-manifest-audit/audit-matrix.md`
(machine-readable: `audit-matrix.json`).

**Summary of outcomes (59 gates):**

| Outcome | Count | Gates |
|---|---:|---|
| passed | 50 | 40 canonical (`present_on_pr62`) + 2 `present_on_pr38` + 2 A22 + 2 A29 + 4 A19 |
| xfail (strict) | 4 | `A22-M01B-HTTP200`, `A22-M11B-SCHEMA-NON-LIST`, `A22-M12A-NO-OVERRIDE`, `A22-M12B-NO-WIDEN-5XX` |
| failed | 1 | `A29-SG-F10-CHILD-ATTEST` |
| missing (stale node ID) | 1 | `A29-SG-ISSUE18-ERRORS` |
| NOT RUN (null node ID) | 3 | `A19-F07B-RESOURCE-APPROVAL`, `A30-GOAL-ACCEPTANCE`, `A30-ISSUE45-PROBES` |

### Non-passing gates (exact node IDs)

| Gate | Exact node ID | Observed at | Verdict |
|---|---|---|---|
| `A22-M01B-HTTP200` | `tests/test_agent22_http_verification_authority.py::test_m01b_http200_under_explicit_http_status_ok_succeeds` | PR #57 `df20a7a4` | **FAIL** as a release gate — `xfail(strict=True)` |
| `A22-M11B-SCHEMA-NON-LIST` | `...::test_m11b_malformed_schema_keys_non_list_fails_closed` | PR #57 `df20a7a4` | **FAIL** — `xfail(strict=True)` |
| `A22-M12A-NO-OVERRIDE` | `...::test_m12a_proposer_cannot_override_http_transport_authority` | PR #57 `df20a7a4` | **FAIL** — `xfail(strict=True)` |
| `A22-M12B-NO-WIDEN-5XX` | `...::test_m12b_proposer_cannot_widen_http_status_ok_bounds_to_5xx` | PR #57 `df20a7a4` | **FAIL** — `xfail(strict=True)` |
| `A29-SG-F10-CHILD-ATTEST` | `tests/harness/test_subprocess_gate_integrity.py::test_f10_child_attests_the_tree_it_imported` | PR #59 `16a00955` | **FAIL** — ordinary failure, no xfail marker |
| `A29-SG-ISSUE18-ERRORS` | `tests/harness/test_harness_integrity.py::test_issue18_gate_reports_probe_errors_explicitly` | PR #59 `16a00955` | **MISSING** — stale node ID (see F-02-02) |
| `A19-F07B-RESOURCE-APPROVAL` | `null` | — | **NOT RUN** — pending authoring |
| `A30-GOAL-ACCEPTANCE` | `null` | — | **NOT RUN** — pending wrapper |
| `A30-ISSUE45-PROBES` | `null` | — | **NOT RUN** — pending wrapper |

## 4. Findings

### F-02-01 — The 3 pending (null) node IDs — `CONFIRMED`
Exactly three manifest entries have `pytest_node_id: null`, matching the assignment:
`A19-F07B-RESOURCE-APPROVAL` (pending authoring by Agent 19), `A30-GOAL-ACCEPTANCE` and
`A30-ISSUE45-PROBES` (pending a pytest wrapper; on PR #52 they are standalone
`tests/acceptance/agent30_*.py` scripts, not `test_*.py`). All three are marked
`required_for_release: true`, so `--release-gate` correctly fails closed until they are authored.

### F-02-02 — One stale/incorrect node ID — `CONFIRMED`
`A29-SG-ISSUE18-ERRORS` names
`tests/harness/test_harness_integrity.py::test_issue18_gate_reports_probe_errors_explicitly`.
That test **exists at the manifest's `source_sha` `85f2eda4`** but **does not exist at the live
PR #59 head `16a00955`**, where it was renamed to
`test_issue18_gate_does_not_absorb_probe_errors_via_decorator`. Running the manifest node ID at
the live head gives `ERROR: not found` (exit 4). This is a moving-head drift defect: the manifest
is pinned to an older SHA than the branch it claims to describe. **Recommended:** re-pin the node
ID to the live head (or record both the source SHA and the exact node ID valid at that SHA).

### F-02-03 — Four A22 gates are strict xfails, not passes — `CONFIRMED`
On PR #57 `df20a7a4`, 4 of the 6 A22 gates are `@pytest.mark.xfail(strict=True)`. A strict xfail
is an unresolved defect, **not a pass** (Issue #45 rule 5; Issue #77 rule 7). The manifest marks
them `required_for_release: true` / `pending_port_from_pr57`; they are expected to become
ordinary passes only after Agent 6's production fix is ported. The manifest is honest that they
are pending, but the audit confirms they are **not currently passing** on their source PR.

### F-02-04 — One A29 gate fails at its own source PR head — `CONFIRMED`
`tests/harness/test_subprocess_gate_integrity.py::test_f10_child_attests_the_tree_it_imported`
**FAILS** at PR #59 `16a00955` (no xfail marker). This is the SG-01/SG-05 child-attestation
requirement; the test is a reproducer that passes only once Agent 6 adds the in-child
`arion.__file__` attestation. The manifest marks it `pending_port_from_pr59`; the audit confirms
it is not yet a pass.

### F-02-05 — Four A19 gates are outside `testpaths` and will be reported missing by the release gate — `CONFIRMED`
The four A19 node IDs live in
`docs/coordination/agent-evidence/agent-19/test_agent19_autonomy_exclusion.py`. They are **not**
collected by the default `pytest` run (`testpaths = ["tests"]`), but the manifest is enforced
against the **full-suite** JUnit (`pytest-full.xml`, produced by a plain `pytest -ra`). So even
though `scripts/ci_run_focused_suites.py` lists that docs file in `OPTIONAL_PORT_SUITES` and runs
it into `pytest-focused.xml`, the release gate's `--gate-manifest` check against `pytest-full.xml`
will report all four as **missing**. The manifest note ("Port to tests/ on canonical candidate and
update node ID if moved") acknowledges this, but the current manifest + CI combination is
inconsistent. **Recommended:** either move the file under `tests/` during the port, or add the
docs path to the full-suite invocation / manifest enforcement input.

### F-02-06 — Manifest `reference_heads` are 6/7 stale — `CONFIRMED`
Only `main` matches live. `pr30_base_proposal`, `pr62_canonical_candidate_measured`,
`pr58_agent19`, `pr57_agent22`, `pr59_agent29`, `pr52_agent30` all point at older SHAs than the
live PR heads. Also, the key `pr62_canonical_candidate_measured` is now **misleading**: the
canonical ref is `candidate/reliability-2026-12-05` @ `5c505a41`, not the PR #62 head key name.
**Recommended:** rename the key to `canonical_validation_ref` and re-pin to `5c505a41`.

### F-02-07 — Empty-parameter-set accounting — `CONFIRMED` (no manifest gap, with a clarification)
The real empty-parameter-set skip is
`tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant[NOTSET]`, and it **is**
covered by the manifest's `forbidden_release_patterns` (`*[NOTSET]*`). The many `[]` node IDs
(e.g. `test_invalid_weights_rejected[]`) are **empty-string parameter ids** from
`@pytest.mark.parametrize` values like `""`; they **pass** and are not empty parameter sets.
No additional `[]` forbidden pattern is needed, but the distinction should be recorded so the
`[]` IDs are not mistaken for empty parameter sets.

### F-02-08 — Positive control: the 40 canonical gates are real and passing — `CONFIRMED`
All 40 manifest node IDs are collected and **pass** at the canonical SHA `5c505a41`
(40 passed, exit 0), with the child import attested as
`/tmp/arion-audit/canonical/arion/__init__.py`. This is a genuine positive control for the
manifest's core.

### F-02-09 — Canonical full-suite baseline — `CONFIRMED` (baseline only)
At the canonical SHA `5c505a41`: `2794 passed, 3 skipped, 0 xfailed, 0 failed`, exit 0
(213.51 s). The 3 skips are exactly the manifest's `sole_release_allowed_skip`
(`test_live_provider_full_path`) and its two `forbidden_release_patterns`
(`test_escape_via_symlink_blocked`, `[NOTSET]`). This is a **local baseline, not CI**, and does
not by itself establish reliability.

## 5. Requirement coverage vs the named gates (Issues #45 / #61)

| Named requirement | Manifest coverage | Audit result |
|---|---|---|
| F05–F12 (issue-18) | `F01`–`F12` (12) | all collected; all pass at canonical SHA |
| G01/G04, G03/G06 | `R3-G01`..`R3-G06` | all pass at canonical SHA |
| C03/C07/C08/C09 | `R21-C03`, `R21-C07`×4, `R21-C08`, `R21-C09` | all pass at canonical SHA |
| C11-poisoned | `R21-C11-poisoned-belief` (+ `R22-C11-poisoned-prefer`) | pass at canonical SHA |
| F07b resource-set approval | `A19-F07B-RESOURCE-APPROVAL` | **null node ID — NOT RUN** |
| Agent 22 verification cases | 6 `A22-*` | 2 pass, **4 strict xfail** on PR #57 |
| Agent 29 child-import control | `A29-SG-F10-CHILD-ATTEST` + 3 others | **1 fail**, 1 stale/missing, 2 pass |
| Agent 30 external-state cases | 2 `A30-*` | **null node IDs — NOT RUN** |
| Agent 19 autonomy-exclusion | 4 `A19-*` + `A27-AUTONOMY-EXCL` | pass, but 4 are outside `testpaths` (F-02-05) |

No named requirement is wholly absent from the manifest; the gaps are **unauthored/null IDs
(F07b, A30)**, **strict xfails (A22)**, **a failing reproducer (A29)**, **a stale node ID
(A29)**, and a **collection-path mismatch (A19)**.

## 6. Positive and negative controls

- **Positive control:** 40/40 canonical gates collected and passing; 2/2 `present_on_pr38`
  passing; A19 file's 10 cases passing when targeted explicitly.
- **Negative controls:** the 4 strict-xfail A22 gates, the failing A29 child-attestation
  reproducer, the not-found A29 node ID (exit 4), and the 3 null IDs.
- **Empty-set control:** `[NOTSET]` skip is caught by the manifest's forbidden pattern; `[]`
  IDs verified to be passing empty-string params, not empty sets.

## 7. Commands, runtime and exit codes (abridged; full log in `evidence-log.txt`)

| Ref | Command | Result | Exit |
|---|---|---|---:|
| canonical | `python -c "import arion; ..."` | `arion.__file__ = /tmp/arion-audit/canonical/arion/__init__.py` | 0 |
| canonical | `pytest --collect-only` | 2797 collected | 0 |
| canonical | `pytest <40 manifest node IDs> --junitxml=...` | 40 passed | 0 |
| canonical | `pytest -ra --junitxml=junit-canonical-full.xml` | 2794 passed, 3 skipped, 0 xfailed, 0 failed | 0 |
| pr38 | `pytest <2 node IDs>` | 2 passed | 0 |
| pr57 | `pytest <6 node IDs>` | 2 passed, 4 xfailed | 0 |
| pr59 | `pytest <3 valid node IDs>` | 2 passed, 1 failed | 1 |
| pr59 | `pytest <stale node ID>` | not found | 4 |
| pr58 | `pytest docs/.../test_agent19_autonomy_exclusion.py` | 10 passed | 0 |

All runs: CPython 3.11.2, pytest 9.2.0, Linux sandbox. **None is GitHub Actions CI.**

## 8. Limitations and blockers

1. **Blocker — no GitHub Actions run.** `.github/workflows/ci.yml` is absent and the canonical
   commit has no reported status checks. All results here are local evidence on the exact SHA;
   they are not CI and do not lift the HOLD.
2. The manifest's own `reference_heads`/`source_sha` values are stale (F-02-06), so "pending"
   gates were audited at live PR heads, not at the manifest's pinned SHAs. Both are recorded.
3. A30's two gates could not be executed (null node IDs; standalone scripts). I did not convert
   them or invent node IDs.
4. The A19 gates were executed by targeting the docs file explicitly; the default full-suite
   collection does not include them (F-02-05).
5. The release gate's strictness (empty sets, forbidden skips, fail-on-xfail, wrong-tree
   children) is only as good as the manifest's node-ID accuracy; F-02-02 and F-02-05 are concrete
   ways a gate can be silently missing.

## 9. Confirmation

I have not modified production code (`arion/**`), shared tests, `conftest.py`, shared gate
modules, CI workflows, `.github/**`, ADRs, the gate manifest, or another agent's files. My only
writes are this report and the evidence under
`docs/coordination/agent-evidence/fresh-agent-02/release-gate-manifest-audit/` on my own session
branch `arena/d0367177-arion`. I have not merged, force-pushed, deployed, released, or moved the
pinned canonical ref.
