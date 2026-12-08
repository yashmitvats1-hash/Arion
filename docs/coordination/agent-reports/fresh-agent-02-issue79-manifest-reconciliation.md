# Fresh-02 — Issue #79: release-requirement ⇄ node-ID reconciliation (frozen `5c505a41`)

**Fresh-Agent ID:** Fresh-02 (Issue #77 §2 → PR #72)
**Date:** 2026-12-07
**Assignment:** Issue #79 §2 P1 — *Agent 2 + Fresh-01 + Fresh-02 + Agent 27: reconcile every
release requirement to exact current node IDs and source files; correct the 87-gate inventory,
missing/stale nodes, absent `test_ci_reproducibility_contract.py`, 3 current skip IDs, and
xfail/empty-param handling.*
**Coordination:** Agent 2 (traceability), Agent 27 (manifest/CI owner)
**Production edits:** none. **Manifest edits:** none (proposal only). **Merges:** none.
**Frozen ref moved:** no.

> **Decision: HOLD / NOT READY.** All results are **local evidence** on the frozen SHA. No
> GitHub Actions run exists on `5c505a41`.

## 1. Frozen state and live heads

| Item | Value |
|---|---|
| Frozen branch / SHA | `candidate/reliability-2026-12-05` @ **`5c505a413de867d485a53ad8d66da5bd097cb9c2`** |
| Candidate tree | `5410763bd0b46dab426bc28cceed0862cefd1d25` |
| Report branch | `arena/d0367177-arion` |
| Report commit | `699bea88606beaf3eceed56012d48aca84ba6438` (content commit; the PR head is the SHA-pin commit that follows it) |
| Manifest / CI audited | PR #38 head `d635a517c8ec38233027859b257fa7b59c26a0f7` |
| Environment | CPython 3.11.2, pytest 9.2.0 (isolated venv), Linux sandbox |

**Live heads re-fetched 2026-12-07** (the manifest's `reference_heads` are stale):

| Ref | Live head | Manifest `reference_heads` | |
|---|---|---|---|
| candidate | `5c505a41…` | `8959ba23…` (key `pr62_canonical_candidate_measured`) | **STALE** |
| PR #57 | `324faaa94f30e847d2f7a89a9738e7bae404169b` | `7fdb1b95` | **STALE** |
| PR #58 | `f822a5e82f8ad4c4cc60bde8e37d0c738eeab243` | `cdfd4985` | **STALE** |
| PR #59 | `bec39592bda67c0ffe0ccdee8216439d09c2ddc0` | `85f2eda4` | **STALE** |
| PR #52 | `63283f63dfa7385fb134dc3a13c0788ce86a1696` | `caf85af9` | **STALE** |
| main | `77dad38…` | `77dad38…` | MATCH |

### Files / paths inspected

| Path | Ref | Why |
|---|---|---|
| `docs/ci/gate-manifest.json` | PR #38 `d635a517` | 59 gates, `reference_heads`, skip policy |
| `scripts/ci_check_junit_gates.py` | PR #38 `d635a517` | manifest/skip-policy consumption |
| `docs/ci/ci.yml` | PR #38 `d635a517` | hardcoded `--allow-skip` invocation |
| `tests/test_round21_outcome_truth.py` | `5c505a41` | 32 gate-file nodes |
| `tests/test_issue18_audit_regressions.py` | `5c505a41` | 24 nodes; `FIXED_GATES`/`UNFIXED_GATES` |
| `tests/test_round22_false_success_loop.py` | `5c505a41` | 24 nodes |
| `tests/test_round3_coordination_gates.py` | `5c505a41` | 7 nodes |
| `tests/test_agent22_http_verification_authority.py` | PR #57 `324faaa9` | 6 A22 gates; xfail-marker removal |
| `docs/coordination/agent-evidence/agent-19/test_agent19_autonomy_exclusion.py` | PR #58 `f822a5e8` | 4 A19 gates |
| `tests/harness/test_subprocess_gate_integrity.py`, `tests/harness/test_harness_integrity.py` | PR #59 `bec39592` | 4 A29 gates |
| `tests/acceptance/agent30_*.py` | PR #52 `63283f63` | 2 A30 gates (standalone) |
| Issue #79, Issue #78, Issue #61, handoff `chatgpt-session-handoff-2026-12-06.md` | GitHub | assignments, frozen state |

## 2. The 87-node gate inventory (frozen SHA)

The manifest's 59 gates reference **10 distinct source files**. On the frozen SHA only **4**
of them exist; together they collect **87 nodes**:

| Gate file | Nodes | Named in manifest | Unnamed |
|---|---:|---:|---:|
| `tests/test_round21_outcome_truth.py` | 32 | 17 | 15 |
| `tests/test_issue18_audit_regressions.py` | 24 | 12 | 12 |
| `tests/test_round22_false_success_loop.py` | 24 | 5 | 19 |
| `tests/test_round3_coordination_gates.py` | 7 | 6 | 1 |
| **Total** | **87** | **40** | **47** |

**This reproduces Agent 2's "87 gate nodes / 40 named" figure exactly.** Of the **47 unnamed**
nodes, **46 pass** and **1 skips** (`test_issue18_desired_invariant[NOTSET]`) on the frozen SHA —
so the unnamed set is *ungated coverage*, not hidden defects. But it is invisible to the
release gate: a regression in any of those 47 nodes cannot fail `--release-gate` today.

**Absent from the frozen tree (5 files):** `tests/test_agent22_http_verification_authority.py`,
`docs/coordination/agent-evidence/agent-19/test_agent19_autonomy_exclusion.py`,
`tests/harness/test_subprocess_gate_integrity.py`, `tests/test_ci_reproducibility_contract.py`,
`tests/harness/test_harness_integrity.py`.

Full row-by-row inventory: `docs/coordination/agent-evidence/fresh-agent-02/issue79-manifest-reconciliation/gate-inventory-87.md`
(machine-readable: `gate-inventory-87.json`).

## 3. The 59 manifest gates on the frozen SHA

| Outcome | Count |
|---|---:|
| PASSED | 40 |
| MISSING (file/node absent on frozen SHA) | 16 |
| NOT RUN (null node ID) | 3 |

`junit_id` ↔ `pytest_node_id` consistency: **0 mismatches** across all 59 gates.

The 16 missing gates: `A27-AUTONOMY-EXCL`, `A27-SYMLINK-ACTIVE`,
`A19-AUTONOMY-PKG/-IMP/-PLANTED-PKG/-PLANTED-IMP`,
`A22-M01B/M08A/M09/M11B/M12A/M12B`,
`A29-SG-F10-CRASH-PIN/-CHILD-ATTEST/-REGISTERED/-ISSUE18-ERRORS`.
The 3 null-ID gates: `A19-F07B-RESOURCE-APPROVAL`, `A30-GOAL-ACCEPTANCE`, `A30-ISSUE45-PROBES`.

## 4. Live-head re-verification (the pending gates moved)

Because the PR heads moved, the pending gates were re-measured at the **live** heads, not at
the manifest's pinned SHAs:

| Gate group | Live head | Result |
|---|---|---|
| 6 × A22 | PR #57 `324faaa9` | **2 passed, 4 failed** (exit 1) |
| 4 × A19 | PR #58 `f822a5e8` | **4 passed** (exit 0, file targeted explicitly) |
| 4 × A29 | PR #59 `bec39592` | **1 passed, 2 failed**, 1 stale node ID absent (exit 1) |
| 2 × A30 | PR #52 `63283f63` | **not collected** (standalone scripts) |

**Important change:** Agent 22 **removed the 16 `xfail(strict=True)` markers** at Round 5
(`tests/test_agent22_http_verification_authority.py:366`, commits `605995d` / `324faaa9`).
The 4 A22 gates are now **ordinary failures**, not strict xfails. The manifest's
`pending_port_from_pr57` + xfail accounting is therefore stale in *both* directions: the nodes
are ordinary tests, and 4 of them are red.

New failure: `A29-SG-REGISTERED` (`test_every_subprocess_gate_is_registered`) now **fails** at
`bec39592` — `AssertionError: unreviewed subprocess gates: ['test_pin_harness_integrity.py']`.
It passed at the previously measured `16a00955`.

`A29-SG-ISSUE18-ERRORS` is **still absent** at the live head (stale ID); the live name is
`test_issue18_gate_does_not_absorb_probe_errors_via_decorator`.

## 5. Skip and xfail/empty-param accounting (frozen SHA)

Three skip IDs exist on `5c505a41`:

| pytest node ID | junit_id | Class | Verdict |
|---|---|---|---|
| `tests/smoke/test_live_provider.py::test_live_provider_full_path` | `tests.smoke.test_live_provider::test_live_provider_full_path` | allowed | `sole_release_allowed_skip` |
| `tests/test_capabilities.py::test_escape_via_symlink_blocked` | `tests.test_capabilities::test_escape_via_symlink_blocked` | **unexpected** | false skip (fixture collision) |
| `tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant[NOTSET]` | `tests.test_issue18_audit_regressions::test_issue18_desired_invariant[NOTSET]` | **unexpected + empty parameter set** | `UNFIXED_GATES = []` |

`xfailed = 0` on the frozen SHA: `UNFIXED_GATES` is empty
(`tests/test_issue18_audit_regressions.py:75-77`), so the `--fail-on-xfail` strict-xfail check
has nothing to catch on this SHA. The `[]` empty-*string* parameter IDs are **not** empty sets
and pass.

**Traceability gap (repeated from Round 5):** `forbidden_release_patterns` and
`sole_release_allowed_skip` are **not read** by `scripts/ci_check_junit_gates.py`
(`evaluate_gate_manifest()` reads only `data["gates"]`); the allowlist is hardcoded in
`docs/ci/ci.yml`. Editing the manifest's skip policy has no effect on the gate.

## 6. Correction proposal (Agent 27 owns the manifest — I did not edit it)

`docs/coordination/agent-evidence/fresh-agent-02/issue79-manifest-reconciliation/corrected-manifest-proposal.json`
lists 10 corrections, summarised:

| ID | Target | Correction |
|---|---|---|
| C1 | `reference_heads` | re-pin 5 stale entries; rename `pr62_canonical_candidate_measured` → `canonical_validation_ref` = `5c505a41…` |
| C2 | `A29-SG-ISSUE18-ERRORS` | re-point to `test_issue18_gate_does_not_absorb_probe_errors_via_decorator` |
| C3 | 6 × A22 | drop strict-xfail accounting; track as ordinary (2 pass / 4 fail at live head) |
| C4 | 2 × A27 | port `tests/test_ci_reproducibility_contract.py` or re-point; file absent from frozen tree |
| C5 | 4 × A19 | move under `tests/` or add the docs path to full-suite enforcement |
| C6 | `A29-SG-REGISTERED` | record the new `test_pin_harness_integrity.py` failure |
| C7 | gate inventory | resolve the 47 unnamed nodes: add as gates or record as explicitly non-gate |
| C8 | skip accounting | consume `sole_release_allowed_skip`/`forbidden_release_patterns` in enforcement, or mark non-normative |
| C9 | 3 null IDs | author `A19-F07B-RESOURCE-APPROVAL`, `A30-GOAL-ACCEPTANCE`, `A30-ISSUE45-PROBES` or descope |
| C10 | `A29-SG-F10-CHILD-ATTEST` | requires Agent 6 in-child `arion.__file__` attestation |

## 7. Positive and negative controls

**Positive controls** (must pass, and do):
- 40/40 manifest gates collected and passing on the frozen SHA.
- 46/47 unnamed gate-file nodes pass on the frozen SHA.
- A19 4/4 pass at live PR #58; A22 2/6 pass at live PR #57; A29 1/3 pass at live PR #59.

**Negative controls** (must fail / be absent, and are):
- 16 manifest gates missing from the frozen tree.
- 3 null node IDs (`A19-F07B-RESOURCE-APPROVAL`, `A30-GOAL-ACCEPTANCE`, `A30-ISSUE45-PROBES`).
- 4 A22 ordinary failures at live PR #57; 2 A29 failures at live PR #59.
- 1 stale node ID (`A29-SG-ISSUE18-ERRORS`).
- 2 unexpected skips and 1 empty parameter set on the frozen SHA.
- 47 unnamed (ungated) nodes.

## 8. Provenance checker

`docs/coordination/agent-evidence/fresh-agent-02/release-gate-manifest-audit/check_evidence_provenance.py`
was run on this report + evidence log + the frozen-SHA JUnit + the manifest; result in
`provenance-selfcheck.json`.

## 9. Limitations

- All runs are **local**; the frozen SHA has 0 commit statuses / 0 check-runs / 0 Actions runs.
- The manifest/CI pair audited is PR #38's; the frozen tree contains no `docs/ci/` or
  `scripts/ci_*`.
- Live-head outcomes were measured on the live PR heads, which are **moving**; they are
  source-ref evidence, not a frozen-SHA verdict. No counts are pooled across SHAs.
- I did not audit the substance of the other agents' reports; this is a node-ID/source-file
  reconciliation only.

## 10. Confirmation

No production code (`arion/**`), shared tests, `conftest.py`, shared gate modules, CI workflows,
`.github/**`, ADRs, the gate manifest, or another agent's files were modified. My only writes
are this report and the evidence under
`docs/coordination/agent-evidence/fresh-agent-02/issue79-manifest-reconciliation/`. No merge,
force-push, deploy, release, or movement of the frozen ref.
