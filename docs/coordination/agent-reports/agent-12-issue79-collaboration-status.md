# Agent 12 — Issue #79: parked collaboration lane

**Decision: HOLD / NOT RELEASE READY.** Issue #78 §3 parks Agent 12; the Issue #79 priority table does not assign this lane. Keep `collaboration/**` isolated and maintain a post-gate backlog only. Agent 6 is the sole production writer. This report authorizes no merge, release, branch move, integration or autonomy expansion.

## Frozen candidate and ancestry — Agent 1 verification still required

* Frozen candidate `5c505a413de867d485a53ad8d66da5bd097cb9c2`: root tree `5410763bd0b46dab426bc28cceed0862cefd1d25`, `arion/` tree `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709`, parents `2538aba9ff0f0fda1c30c2fd31fc0c2647beeee6` and `8ba63203e23cff5d7526536d614249ae5067d75b`.
* PR #62 head observed `81c013cc6d18ae88edec17097fba107dc55cf2d2`, parent `958511d37117dbfac5761b2165d9e03073e31ac6`: local `git merge-base --is-ancestor 5c505a4 81c013c` **exit 0**, merge-base `5c505a4`. Relative to frozen, changed production paths are `arion/capabilities/registry.py` and `arion/orchestration/engine.py`, plus `tests/test_round5_retry_declaration_gates.py`. This is ancestry evidence, not Agent 1's authorization or validation of the complete remediation.
* HTTP prototype `3fd5c037fd56fff493bf2ee8dfff0e26e98fadcf` has parent `ba3308ec8330b32e11da87ba2dfa44f3bbd49424`; the local ancestor check against frozen returns **exit 1**, and local merge-base is `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`. The checkout is **shallow**, so a negative ancestry result and exact merge-base must be independently verified by Agent 1 on complete history. Its parent has the same `arion/` tree as frozen (`ad5e617d...`), but a different root tree (`5f703f9b...` versus `5410763b...`); matching a subtree does not establish commit ancestry. The prototype's own `arion/` tree is **`3e0fd098840a4499d0517332589d7a70deddde88`**, not `ad5e617d`; its production diff against frozen is `arion/capabilities/http.py`. **Do not adopt it as a verified descendant.**

## Exclusion checks — local, exact archived trees

Agent 19 checker from `f822a5e82f8ad4c4cc60bde8e37d0c738eeab243:docs/coordination/agent-evidence/agent-19/check_agent19_autonomy_exclusion.py`, SHA-256 `632974c9c268d5a15bd76ffd6d006dd43ad04cb86ccf207f7af14cf00c1e101a`, was run with `python3 CHECKER --root DIR` against `git archive SHA arion` extracts. Each result is independent, not pooled:

| Exact SHA | Result | Meaning |
|---|---|---|
| `5c505a413de867d485a53ad8d66da5bd097cb9c2` | PASS, exit 0 | No excluded autonomy subsystem or imports found by checker |
| `81c013cc6d18ae88edec17097fba107dc55cf2d2` | PASS, exit 0 | Same limited exclusion check on PR #62 head |
| `3fd5c037fd56fff493bf2ee8dfff0e26e98fadcf` | PASS, exit 0 | Same limited exclusion check; not a descendant attestation |
| `0a4c9b42e16c496305424dbbc8a4417201f1d808` | expected FAIL, exit 1 | Negative control: 29 findings, collaboration package and imports |

Checker output, archive setup, tree hashes and ancestry evidence: [`../agent-evidence/agent-12/issue79-local-evidence.txt`](../agent-evidence/agent-12/issue79-local-evidence.txt). No test or check here proves replay, credential, terminality or release safety of the candidate.

## Issue #79 mapping to post-gate backlog

| Priority / workstream | Existing collaboration backlog | Post-gate action, not a current core fix |
|---|---|---|
| P0 completed effects and retry | `COL-REM-04`, `F-COL-01..04`; new `F-COL-15` | The isolated critic checks resolved `spec.retry_safe` and does not flag an omitted declaration in the local pre-declaration registry. Probe `X15` tests that narrow behavior, **not** actual external effect replay. When a design is authorized, align with the accepted core declaration rules and independently test durable effect identity/receipts, replan and restart, preserving legitimate new work; envelope deduplication alone is not an effect receipt. |
| P0 HTTP credential hygiene | `COL-REM-07`; new `F-COL-16` | The isolated in-memory evidence ledger retains synthetic URL userinfo/query/fragment in `source_uri` and observations (`X16`). This is a proposed post-gate data-boundary requirement, **not** a reproduction of the core wrapped-exception or durable-sink defect. Define exactly which operational fields must remain intact versus which presentation/evidence fields must be redacted; add wrapped exception, arbitrary key and eight-sink tests when integrated. |
| P1 terminal truth / approval lifecycle | `COL-REM-01`, `COL-REM-09`, `F-COL-12..14` | Preserve fail-closed non-vacuous verification and contradictory-evidence checks; bind complete resource roles in approval dossiers. First-call goal terminality, cancellation/expiry and optionality belong to their assigned core owners and remain NOT RUN here. |
| P1 memory provenance | `COL-REM-01`, `F-COL-11` | Preserve supported-denial and verified positive controls; require real episode/event provenance and reject failed-episode positive promotion. No finding here closes Fresh-08 or Agent 24's core matrix. |
| P1 harness / manifest / CI | Existing strict-xfail backlog | Keep ordinary positive controls separate from expected failures; expected failures are not passing defects. No shared test, CI manifest or workflow edits. CI status for this report's evidence: **NOT RUN**, not an assertion about other Actions runs. |
| P2 crash durability / integration | `COL-REM-04` and Agent 1/5/26 work | Distinguish process-crash from power-loss durability; no fsync, crash or integration verification performed here. |

## Local probe results and provenance

Linux x86_64, Python 3.11.2, pytest 9.2.0. Checkout `arena/6e25153b-arion` at tested source `c0b34c9e048ea698e7ddf41cae8bc77e867f0038`, shallow clone. `arion/` has no diff from collaboration source `0a4c9b42e16c496305424dbbc8a4417201f1d808`; tests execute the actual local checkout import, not candidate code. New test file was untracked at execution; SHA-256 `32dd3e87e4b8b978fa23c34377a27a8d80f4afdf3374b8feccc80c5dc89016b3` identifies its exact bytes. Report SHA is the commit containing this file, obtainable with `git log -1 --format=%H -- docs/coordination/agent-reports/agent-12-issue79-collaboration-status.md`.

* `python3 -m pytest -o addopts='' tests/test_agent12_issue79_backlog_probes.py -v -rxX`: **exit 0; collected 5; 3 passed, 0 failed, 0 errors, 0 skipped, 2 strict xfailed**. Ordinary controls are `::test_p12_no_live_collaboration_spine_references`, `::test_p13_explicitly_unsafe_mutation_is_flagged`, `::test_p14_ledger_preserves_benign_data`. P12 is a limited textual/export scan, not proof that no possible integration exists.
* Same command with `--runxfail` instead of `-rxX`: **exit 1; collected 5; 3 passed, 2 failed, 0 errors, 0 skipped, 0 xfailed**. Defect node IDs: `::test_x15_omitted_retry_declaration_must_be_flagged` and `::test_x16_ledger_should_not_retain_url_credentials`. Both failures are assertions; ordinary controls remain separate. `--runxfail` results must not be presented as a green run.
* Actual GitHub Actions, core replay/HTTP validation, first-call terminality, full-suite runs and power-loss tests on a new common remediation SHA: **NOT RUN**. No release conclusion can be inferred from collaboration-only tests.

## Ownership and next handoff

This update adds only the Agent 12 report, local evidence and private probe file. No `arion/` production file, shared gate or CI configuration was changed. Report PR #42 remains open and unmerged. Agent 1 must establish and verify the parent chain, source tree and exact changed paths of a single immutable remediation descendant before Agent 6 proceeds; then the assigned domain reviewers must run their gates and positive controls on that exact SHA. Continue HOLD if any P0 defect or verification gap remains.
