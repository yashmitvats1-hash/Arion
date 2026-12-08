# Fresh-02 — Round 5: release-manifest re-audit + evidence-provenance checker

**Fresh-Agent ID:** Fresh-02 (Issue #77 §2 → PR #72)
**Date:** 2026-12-06
**Assignment:** Issue #78 §3 — *Fresh-01/02: evidence-provenance checker and row-by-row
release-manifest audit with Agents 2/27* (Phase A — confirm and specify)
**Coordination:** Agent 2 (release-gate traceability), Agent 27 (CI owner)
**Production edits:** none. **Manifest/CI edits:** none. **Merges:** none. **Frozen ref moved:** no.

> **Decision state: HOLD / NOT READY.** All results below are **local evidence** on the frozen
> SHA. Nothing here is GitHub Actions CI, and nothing here is a release approval.

## 1. Frozen state (unchanged)

| Item | Value |
|---|---|
| Frozen branch | `candidate/reliability-2026-12-05` |
| **Frozen SHA** | **`5c505a413de867d485a53ad8d66da5bd097cb9c2`** |
| Report branch | `arena/d0367177-arion` |
| Report commit | `e1a13da073bcd894b3ac05a2c8bc80f9eeae7d9b` (content commit; the PR head is the SHA-pin commit that follows it) |
| Audited artifact | `docs/ci/gate-manifest.json` @ Agent 27 `arena/d5a28be7-arion` `d635a517c8ec38233027859b257fa7b59c26a0f7` |
| Enforcement script | `scripts/ci_check_junit_gates.py` @ same PR #38 head |
| Environment | CPython 3.11.2, pytest 9.2.0 (isolated venv), Linux sandbox |

### Files / paths inspected

| Path | Ref | Why |
|---|---|---|
| `tests/test_issue18_audit_regressions.py` | `5c505a41` | `FIXED_GATES` / `UNFIXED_GATES` registries |
| `tests/test_capabilities.py` | `5c505a41` | `test_escape_via_symlink_blocked` false-skip |
| `tests/conftest.py` | `5c505a41` | `sandbox` fixture that pre-creates `escape.txt` |
| `docs/ci/gate-manifest.json` | PR #38 `d635a517` | 59 gates; `sole_release_allowed_skip`; `forbidden_release_patterns` |
| `scripts/ci_check_junit_gates.py` | PR #38 `d635a517` | release-gate enforcement; manifest/skip-policy consumption |
| `docs/ci/ci.yml` | PR #38 `d635a517` | hardcoded `--allow-skip` invocation |
| `tests/test_ci_reproducibility_contract.py` | PR #38 `d635a517` | `A27-SYMLINK-ACTIVE` / `A27-AUTONOMY-EXCL` gates |
| Issue #78, Issue #77, Issue #61 | GitHub | assignments, frozen state, gate list |

## 2. Headline result — the release gate on the frozen SHA

I ran the **actual** release-gate enforcement (`ci_check_junit_gates.py --release-gate
--gate-manifest docs/ci/gate-manifest.json`) against a JUnit produced by a full-suite run of the
**frozen SHA**:

```
pytest -ra -p no:cacheprovider --junitxml=junit-canonical-full-r5.xml
  -> 2794 passed, 3 skipped, 0 xfailed, 0 failed, exit 0 (233.04s)

ci_check_junit_gates.py junit-canonical-full-r5.xml --release-gate
  --gate-manifest gate-manifest-pr38.json
  --allow-skip tests.smoke.test_live_provider::test_live_provider_full_path
  -> EXIT 1 — NOT RELEASE-READY
```

| Metric | Value |
|---|---:|
| Total / Passed / Failed / Errors | 2797 / 2794 / 0 / 0 |
| Skipped (`pytest.skip`) | 3 |
| **Unexpected skips** | **2** |
| Unresolved strict xfails (`pytest.xfail`) | **0** |
| Empty parameter sets (`[NOTSET]`) | 1 |
| **Manifest: required / passed / not-passed / missing / pending-node-ID** | **59 / 40 / 0 / 16 / 3** |
| `all_required_passed` | **False** |

**Verdict on the frozen SHA: NOT RELEASE-READY (exit 1).** 19 of 59 required gates are
unsatisfied on this SHA: **16 missing** (test not in the frozen tree) + **3 pending node ID**.

### 2.1 Self-correction to the PR #72 baseline (cross-SHA pooling)

My PR #72 baseline reported "**50 passed**" for the 59-gate manifest. That figure **pooled
results from five different refs** (40 at `5c505a41`, 2 at PR #38, 2 at PR #57, 2 at PR #59,
4 at PR #58). Issue #78 §2 explicitly forbids pooling counts across SHAs. **Corrected
statement:** on the frozen SHA alone the release gate passes **40/59**; the remaining 19 gates
are not satisfied on this SHA. The per-ref detail in PR #72 remains valid as *source-ref*
evidence, but it is **not** a release verdict for `5c505a41`.

### 2.2 The 16 missing gates on the frozen SHA

| Gate | junit_id | Why missing on `5c505a41` |
|---|---|---|
| `A27-AUTONOMY-EXCL` | `tests.test_ci_reproducibility_contract::test_autonomy_excluded_subsystems_absent_from_arion` | file absent from frozen tree |
| `A27-SYMLINK-ACTIVE` | `tests.test_ci_reproducibility_contract::test_filesystem_read_symlink_escape_actively_blocked` | file absent from frozen tree |
| `A19-AUTONOMY-PKG` | `docs.coordination.agent-evidence.agent-19.test_agent19_autonomy_exclusion::test_no_excluded_package_or_module_in_arion` | outside `testpaths` |
| `A19-AUTONOMY-IMP` | `...::test_no_module_imports_excluded_subsystem` | outside `testpaths` |
| `A19-AUTONOMY-PLANTED-PKG` | `...::test_checker_detects_a_planted_package` | outside `testpaths` |
| `A19-AUTONOMY-PLANTED-IMP` | `...::test_checker_detects_a_planted_import` | outside `testpaths` |
| `A22-M01B-HTTP200` | `tests.test_agent22_http_verification_authority::test_m01b_...` | file absent from frozen tree |
| `A22-M08A-MISSING-STATUS` | `...::test_m08a_missing_status_key_fails_closed_under_schema_keys` | file absent |
| `A22-M09-UNKNOWN-POLICY` | `...::test_m09_unknown_policy_fails_closed_and_emits_verification_failed` | file absent |
| `A22-M11B-SCHEMA-NON-LIST` | `...::test_m11b_malformed_schema_keys_non_list_fails_closed` | file absent |
| `A22-M12A-NO-OVERRIDE` | `...::test_m12a_proposer_cannot_override_http_transport_authority` | file absent |
| `A22-M12B-NO-WIDEN-5XX` | `...::test_m12b_proposer_cannot_widen_http_status_ok_bounds_to_5xx` | file absent |
| `A29-SG-F10-CRASH-PIN` | `tests.harness.test_subprocess_gate_integrity::test_f10_probe_pins_its_crash_point` | `tests/harness/` absent |
| `A29-SG-F10-CHILD-ATTEST` | `...::test_f10_child_attests_the_tree_it_imported` | `tests/harness/` absent |
| `A29-SG-REGISTERED` | `...::test_every_subprocess_gate_is_registered` | `tests/harness/` absent |
| `A29-SG-ISSUE18-ERRORS` | `tests.harness.test_harness_integrity::test_issue18_gate_reports_probe_errors_explicitly` | `tests/harness/` absent (+ stale ID) |

Verified absent from the frozen tree: `tests/test_ci_reproducibility_contract.py`,
`tests/test_agent22_http_verification_authority.py`, `tests/harness/`, `tests/independent/`.
The 3 pending-node-ID gates are `A19-F07B-RESOURCE-APPROVAL`, `A30-GOAL-ACCEPTANCE`,
`A30-ISSUE45-PROBES` (unchanged from PR #72).

## 3. Confirmation of the Round 5 inputs that touch the manifest

### F-02-R5-01 — empty `UNFIXED_GATES` makes strict-xfail coverage dormant — **CONFIRMED**
`tests/test_issue18_audit_regressions.py` @ `5c505a41` declares `UNFIXED_GATES = []` (lines
75–77). The strict-xfail mechanism is retained but has no members, so pytest reports the
parametrized test as one *skip* ("got empty parameter set"), not an xfail. The frozen full-suite
run has **`xfailed = 0`**, so the release gate's `--fail-on-xfail` check has nothing to catch on
this SHA. The 4 A22 strict xfails named in the manifest live only on PR #57
(`df20a7a4`) and are **not** in the frozen tree. Net: on `5c505a41` the strict-xfail coverage is
**dormant** — the gate can only fire on xfails that appear, and none do.
Evidence: `23 passed, 1 skipped`, exit 0; `xfailed=0` in the gate summary.

### F-02-R5-02 — symlink-containment test false-skips — **CONFIRMED**
`tests/test_capabilities.py::test_escape_via_symlink_blocked` @ `5c505a41` skips with
**"symlinks not supported on this platform"** even though symlinks work. Root cause: the
`sandbox` fixture (`tests/conftest.py:67-70`) already creates `sandbox/escape.txt`; the test's
`link.symlink_to(outside)` then raises `FileExistsError` (a subclass of `OSError`), which the
`except OSError` handler misreads as platform unsupported.

**Positive controls** (run on the frozen export, scratch file, not committed to the candidate):
- `test_control_existing_link_name_raises_file_exists` — **PASS** (proves the trigger).
- `test_control_fresh_link_name_is_blocked` — **PASS** (proves the boundary assertion is valid
  with a fresh link name).

**Negative controls** (each must fail / be absent, and each is):
- `test_escape_via_symlink_blocked` skip message "symlinks not supported on this platform"
  while symlinks are demonstrably supported — **FAIL** (false skip).
- `test_issue18_desired_invariant[NOTSET]` empty parameter set — **FAIL** (gate failure).
- The 16 manifest gates whose files are absent from the frozen tree — **MISSING**.
- PR #72's pooled "50 passed" — **FAIL** as a frozen-SHA verdict (cross-SHA pooling).

Agent 27 has already authored the active replacement
`tests/test_ci_reproducibility_contract.py::test_filesystem_read_symlink_escape_actively_blocked`
(PR #38, required gate `A27-SYMLINK-ACTIVE`), which uses a dedicated root and does not swallow
`FileExistsError`. **It passes at PR #38 (`2 passed`, exit 0) but is missing from the frozen
candidate** because the file is absent. So the fix exists and is simply not integrated.

### F-02-R5-03 — `[NOTSET]` empty parameter set is a gate failure — **CONFIRMED**
`tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant[NOTSET]` is reported by
the release gate both as an **unexpected skip** and as an **empty parameter set**; both are
release-gate failures (exit 1). It is distinct from the `[]` empty-*string* parameter IDs, which
pass.

### F-02-R5-04 — manifest skip policy is declarative-only (traceability gap) — **CONFIRMED**
`docs/ci/gate-manifest.json` declares `sole_release_allowed_skip` and
`forbidden_release_patterns`, but `scripts/ci_check_junit_gates.py` **does not read either
field**: `evaluate_gate_manifest()` only reads `gates`. The release-gate allowlist is hardcoded
(`SOLE_RELEASE_ALLOWED_SKIP`) and repeated in `docs/ci/ci.yml`. `sole_release_allowed_skip` is
referenced only by a contract test asserting it equals the hardcoded constant;
`forbidden_release_patterns` is referenced nowhere in enforcement. Consequence: editing the
manifest's skip policy has **no effect** on the gate — the two can silently diverge.
**Recommended:** have enforcement read the manifest's skip policy, or mark both fields
explicitly non-normative.

## 4. Evidence-provenance checker (deliverable)

`docs/coordination/agent-evidence/fresh-agent-02/release-gate-manifest-audit/check_evidence_provenance.py`
is a read-only linter that validates a report + evidence log against the Issue #78 §5 mandatory
fields and, when given a JUnit XML, cross-checks that the **declared counts match the JUnit
actually produced** and that claimed node IDs appear in it.

Checks: `source_sha_declared`, `report_sha_declared`, `files_inspected`, `commands_recorded`,
`environment_runtime`, `exit_code_recorded`, `counts_declared`, `exact_node_ids`,
`positive_negative_controls`, `verdict_vocabulary`, `permission_errors_recorded`,
`counts_match_junit`, `node_ids_present_in_junit`, `manifest_readable`.

Self-check on this Round 5 report + evidence log + frozen JUnit + manifest:
**14 checks — 13 PASS, 1 INCONCLUSIVE, 0 FAIL** (exit 0; see `provenance-selfcheck.json`).
The one INCONCLUSIVE is `node_ids_present_in_junit`: the two PR #38 node IDs
(`A27-AUTONOMY-EXCL`, `A27-SYMLINK-ACTIVE`) are intentionally absent from the frozen JUnit
because their file is not in the frozen tree — exactly the gap this report documents. The
checker is reusable for any agent's report.

## 5. Minimal acceptance criteria for Phase C (for Agents 2 / 6 / 27 / 28)

1. **One SHA.** All 59 required gates collected, executed and PASSED on a single newly frozen
   candidate SHA; no cross-SHA pooling.
2. **Zero unexpected skips, zero empty parameter sets, zero strict xfails** on that SHA
   (`--release-gate` exit 0), or every exception explicitly allow-listed in the manifest *and*
   consumed by enforcement.
3. **No dormant strict-xfail coverage.** Either `UNFIXED_GATES` is non-empty with real strict
   xfails, or the empty-parameter skip is eliminated and the absence of expected xfails is
   recorded as an explicit, reviewed decision.
4. **Symlink containment is active.** `A27-SYMLINK-ACTIVE` is present and passing on the frozen
   SHA, and `test_escape_via_symlink_blocked` no longer false-skips (fresh target name + positive
   control, or removal).
5. **Manifest ⇄ enforcement consistency.** `sole_release_allowed_skip` /
   `forbidden_release_patterns` are either consumed by `ci_check_junit_gates.py` or documented
   as non-normative.
6. **Real CI.** A GitHub Actions run on the exact frozen SHA, with the JUnit attached; local
   results are not CI.
7. **Pending IDs closed.** `A19-F07B-RESOURCE-APPROVAL`, `A30-GOAL-ACCEPTANCE`,
   `A30-ISSUE45-PROBES` authored with exact node IDs, or formally descoped by the coordinator.

## 6. Limitations

- All runs are **local** (CPython 3.11.2, pytest 9.2.0, Linux sandbox). No GitHub Actions run
  exists on `5c505a41`; the frozen SHA has no commit status checks.
- The release-gate run used the PR #38 manifest/enforcement pair, which is the only
  implementation available; the frozen candidate tree contains no `docs/ci/` or `scripts/ci_*`.
- Positive controls were run from a scratch copy of the frozen export; the candidate tree was
  not modified.
- I did not audit the other Fresh reports' substance; the provenance checker is provided for
  that purpose and self-applied here.

## 7. Confirmation

No production code (`arion/**`), shared tests, `conftest.py`, shared gate modules, CI workflows,
`.github/**`, ADRs, the gate manifest, or another agent's files were modified. My only writes
are this report and the evidence under
`docs/coordination/agent-evidence/fresh-agent-02/` on my own session branch. No merge,
force-push, deploy, release, or movement of the frozen ref.
