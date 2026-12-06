# Fresh-01 — follow-on report: evidence provenance and same-SHA reproducibility (Issue #77)

**Assignment:** [Issue #77](https://github.com/yashmitvats1-hash/Arion/issues/77) §4, Fresh-01 lane; assignment comment on [PR #73](https://github.com/yashmitvats1-hash/Arion/pull/73#issuecomment-7451759507). Read-only specification, prototype and controls. **No production code was changed.**

| Field | Value |
|---|---|
| Fresh-Agent ID | `Fresh-01` (registry §2 of Issue #77: Fresh-01 → PR #73) |
| Branch | `arena/e7152d99-arion` (session branch; `pr_open`) |
| Tested/read source SHAs | `main` `77dad38ed05e4992a471f86c205a626e96ab81a0`; coordination `a4e3fa4b8a6de86d5f56903e54281d2ca54950eb`; candidate lineage `d03f4b02d8dc…` / `8ba63203e23c…` (`arion/` `ad5e617d`, `tests/` `bba9a3b9`); 11 published documents, each read at its own commit (§2.3) |
| Environment | CPython 3.11.2, git 2.39.5, 2 vCPU, Debian container; the linter is pure stdlib, offline, deterministic |
| CI | **NOT RUN — does not exist.** `actions/runs` = 0, `actions/workflows` = 0, no `.github/` in the tree. Every number here is a local sandbox measurement |
| Changes | additive only: this report + `docs/coordination/agent-evidence/fresh-agent-01/evidence_lint/**`. `arion/`, `tests/`, `scripts/`, `.github/`, `docs/adr/**`, Agent 27's manifest and the shared gates untouched |
| Lane verdict | Prototype **works as specified and is deliberately not authoritative** (§5). Adopt the schema; do not adopt the linter as a gate |

---

## 1. Assignment, and how it was bounded

> "Build a read-only proposal for an evidence-provenance checker … identify whether each report claim is pinned to one immutable source SHA and has the required command, environment, exit code, exact node ID and skip/xfail accounting. It must reject local-as-CI claims, mixed-SHA count aggregation, missing node IDs and claims unsupported by logs. Reuse your existing probe and evidence files; do not create a competing CI workflow or modify Agent 27's manifest. Deliver a small schema/prototype plus false-positive/false-negative examples, report and evidence."

**Owners coordinated with, and the boundary I kept:**

| Owner | Their lane | What I did | What I did **not** do |
|---|---|---|---|
| Agent 2 | release-gate traceability (requirement → node ID → CI job) | consumed their round-5 report as corpus; reported the pin-strength distribution they can use to target the matrix | no matrix, no requirement mapping, no edits |
| Agent 27 | CI workflow, gate manifest, JUnit parser | shaped the schema so it maps onto JUnit attributes and proposed that CI read XML, not prose | no workflow, no `docs/ci/*`, no manifest change, no node-ID list |
| Agent 28 | independent release verdict | stated explicitly that a lint `FAIL` is not a blocker and a lint `PASS` is not evidence | no verdict, no acceptance matrix |

I did not post on PR #30 (a live production PR) to avoid adding noise to a merge-relevant thread; the coordination note is in my PR conversation and here. Issue-level comments remain blocked for this integration (`403 Resource not accessible by integration`, §9).

## 2. What was built, and how it was measured

### 2.1 Claim schema (`evidence_lint/provenance_claim.schema.json`)

One record per evidence-bearing block: `claim_id`, `doc`, `doc_commit`, line range, `kind` (`suite-run` / `case-run` / `gate-result` / `artifact` / `ci-run` / `static-fact`), `release_critical`, `text_digest` (sha256 of the judged words), `pins[]` with `origin ∈ {explicit, section, document}` and `resolves_to_commit`, `pin_strength`, `command`, `environment`, `exit_code`, `counts{passed,failed,skipped,xfailed}`, `node_ids[]`, `ci_evidence{run_id,run_url}`, `artifact_paths[]`, `codes[]`, `verdict`. The digest is the point: a reviewer can prove which words were judged, months later, without trusting the tool's memory.

### 2.2 Rules

E001 unpinned · E002 branch/PR/range pin · E003 commit not in the local object DB · E004 mixed-SHA pooling · E005 local-as-CI · E006 no skip/xfail accounting · E007 gate pass without an exact node ID · E008 cited evidence path absent at the document's commit · E009 skip/xfail described as a pass · E010–E012 missing command/environment/exit code · **E013** node ID's test absent from the pinned tree · **E014** document-scoped or ambiguous pin. All read-only; every SHA is resolved with `git cat-file` against the local object DB, and documents are read with `git show <commit>:<path>` — never from a working copy, so the audit cannot drift from the artifact.

### 2.3 Corpora

- **Seeded (false-negative contract):** 12 documents — `clean.md` (fully pinned, must produce no defect code), `fp_control.md` (legitimate hard cases: two trees kept apart, a disclaimed non-pooling note, "CI: NOT RUN", expected-xfail wording, a negation "never a pass", real node IDs), and 10 single-defect seeds E001, E002, E003, E004, E005, E006, E007, E008, E009, E013.
- **Real (false-positive reality check):** 11 published documents read at their own commits — my onboarding report (`52cb105d`) and the round-4/5 reports of Agents 2 (`b2b3b636`), 3 (`8f1879fb`), 6 (`8ba63203`), 19 (`fbf115d3`), 21 (`a110737e`), 22 (`86024b09`), 24 (`99d7a35e`), 27 (`d635a517`), 28 (`517c1388`), 29 (`16a00955`). Nothing was copied into this branch; `corpus/real-corpus.json` holds commit + path only.

### 2.4 Commands and results (local, not CI)

| Command | Result |
|---|---|
| `python3 evidence_lint.py --selftest` | **11/11 seeded defects detected; `clean.md` and `fp_control.md` produce no defect code; exit 0** (`selftest.log`) |
| `... --corpus corpus/real-corpus.json --pin-scope block` | 364 claims · PASS 6 / WARN 311 / **FAIL 47** · E001 349 |
| `... --pin-scope section` | 364 claims · PASS 12 / WARN 312 / **FAIL 40** · E001 323 |
| `... --pin-scope document` (default) | 364 claims · PASS 12 / WARN 330 / **FAIL 22** · E001 15 · **E014 308** · E003 41 |
| `python3 triage.py > triage.csv` | E007 33 flags → 22 heuristic-FP / 5 mitigated / 6 "genuine"; E009 18 flags → 10 "genuine" / 5 column-FP / 3 description-FP |
| manual adjudication of 16 sampled flags (`triage-manual.md`) | **3 actionable (all mitigated), 2 genuine-in-kind, 11 heuristic FP** → precision ≈ 31 % informative, ≈ 19 % actionable, **0 dishonest** |

## 3. Findings

**F-01 — Only 3.3 % of claims carry their own SHA.** At document scope, 12 of 364 claim blocks pin a commit in the block itself; 308 (84.6 %) inherit a document-level snapshot; 15 (4.1 %) have no pin at all in scope; 41 name commits absent from a clone that fetched the coordination branch plus ten agent branches. *CONFIRMED by measurement.* Consequence: a coordinator reading a summary cannot tell which tree a number belongs to unless the author repeats the SHA next to the number. This is the single cheapest fixable defect in the corpus.

**F-02 — 109 of 364 claims (30 %) carry no skip/xfail accounting at all** (E006: "N passed / N failed" with no skip or xfail term anywhere in the claim). Whether the underlying run had skips is unverifiable from the claim. *CONFIRMED.*

**F-03 — 19 claims give counts with no command, 45 with no environment, 19 with no exit code** (E010/E011/E012). *CONFIRMED counts;* these are the fields Issue #45 rule 5 and Issue #77 §3 rule 6 require.

**F-04 — No document in the corpus claims CI success** (E005 = 0 after precision work; 14 earlier hits were all prose about CI *requirements*, not CI *results*). Consistent with 0 workflows and 0 runs. **This is the good news and it should be stated as loudly as the rest:** the corpus is not inflating its evidence level. *CONFIRMED.*

**F-05 — "Exact node ID" is weaker in practice than in policy.** Where reports do name nodes, two patterns recur: `-k`/bracket gate tokens (`[F05-git-dotgit-symlink]`) presented where the contract asks for `path::test[param]`, and truncated prefixes (`…::test_c12_later_success_c…`, `test_r4_`). Both are human-usable and neither is a reproducible selector. *CONFIRMED by reading 33 flagged rows.*

**F-06 — A node ID can be valid in the lineage and absent at the pinned tree.** `agent-06-reliability-candidate.md` L244 cites `tests/test_cli.py::test_cli_status_prints_every_canonical_step_status`; at its inherited base `d03f4b0` that function does not exist (0 occurrences), while at the later tip `8ba6320` it does (1). The claim is not wrong — its **pin is too coarse**. *REPRODUCED by hand* (§`triage-manual.md`). This is the archetype of the defect class the lane exists for.

**F-07 — Prose linting has poor precision, and improving it is not the answer.** Measured history, all on the same corpus and seeds:

| Iteration | Change | Effect on real corpus | Effect on seeds |
|---|---|---|---|
| v1 | block-scope pins, 4-column accounting, broad `CI` + success words | 298/364 claims FAIL → unusable for triage | 11/11 caught |
| v2 | hierarchical pin scope + document fallback; E001 softened for non-critical claims | FAIL 298 → 46 | 11/11 |
| v3 | E005 requires a CI-subject claim (`CI … passed`), not any sentence containing "CI" | E005 14 → **0** (all 14 were prose false positives) | seed E005 still caught |
| v4 | E006 = "no skip/xfail accounting at all"; E007 needs adjacency + table/gate context; E009 needs proximity | E007 59→33, E009 35→18, E006 140→109 | 11/11 |
| v5 | node IDs restricted to test paths; ambiguous multi-SHA document pins marked instead of guessed | E013 6→0, and 6/6 of those flags were artifacts of naive document pinning | 11/11 |

Each refinement was driven by a *named* false positive, not by a guess. Even after five rounds, **11 of 16 hand-checked flags are still false positives**. *INCONCLUSIVE as a gate; CONFIRMED as a triage aid.* The conclusion is structural: prose cannot distinguish "a test named *skipped* passed" from "a test skipped and was called a pass", because the distinction lives in the table's column semantics, which the text does not encode.

**F-08 — A `FAIL` from this tool is a question, not a finding.** Combined with F-04 and the manual adjudication (0/16 dishonest), the honest summary of the corpus is: *materially honest, formally under-pinned.* The release process should attack the format, not the authors.

## 4. Controls (positive and negative)

| Control | Purpose | Result |
|---|---|---|
| `clean.md` | no false positive on a fully pinned document | no defect code, verdict PASS |
| `fp_control.md` | the five plausible false-positive shapes: two trees kept apart; disclaimed non-pooling; "CI: NOT RUN"; expected-xfail wording; "never a pass"; real node IDs | no defect code; only `N002` INFO |
| 10 single-defect seeds | every rule must fire, and fire only on its own defect | 11/11 detected; no seed needed a sibling flag to be caught |
| `--selftest` exit code | a regression in the rules must fail loudly | exit 0 now; returns 1 on any missed seed or any defect code on the two controls |
| `--pin-scope block` vs `document` | pin policy must be visible, not implicit | 349 vs 15 unpinned claims on identical input — the scope is the reader's choice, stated in the output |
| manual adjudication | the tool must not be trusted about itself | 11/16 flags overturned by reading |
| self-audit of **this report** (`self-audit.log`) | apply the rules to the document that documents them | 23 claim blocks · **1 PASS / 22 WARN / 0 FAIL**; every WARN is `E014` (ambiguous document pin) and/or `E006`. My own report is under-pinned by its own rule — which is the honest way to ship a checker |

## 5. What this means for the release process (recommendation, not implementation)

1. **Adopt the schema, not the linter, as the contract.** Every numeric claim in a report or PR body should carry one line: `{source_sha, command, environment, exit_code, counts{passed,failed,skipped,xfailed}, node_ids[]}`. A machine can then check it; prose linting cannot.
2. **Agent 27:** keep reading JUnit XML. The schema's `counts` and `node_ids` are a projection of `<testsuite tests= failures= skipped= errors=>` plus `<testcase classname= name=>`, so no manifest change is needed — and I have not touched it.
3. **Agent 2:** use the pin-strength distribution to prioritise the traceability matrix: 109 claims lack skip accounting and 308 inherit a document-level pin, so the matrix should record *claim-level* pins for release-critical rows only, not for every sentence.
4. **Agent 28:** never use a lint `FAIL` as a blocker without a one-line human adjudication, and never cite a lint `PASS` as verification. A gate that fires on format is fine; a gate that fires on format and is *believed* about substance is not.
5. **Cheap corpus-wide fix (no tooling):** each report's "Source snapshot" table gains a column `pin` repeated on every quantitative row. That alone would take the corpus from 3.3 % claim-scoped to near 100 % with no new infrastructure.

## 6. Limitations

- **Offline and partial by construction.** 41 claims cite commits not present in my clone; they are `WARN` (E003), not `FAIL`, because "I did not fetch it" is not "it does not exist". Any release use needs a fetch-all step first.
- **No authenticity check.** Nothing here proves a command produced the output printed beside it. Only an independent re-run (Agent 21/22/24/29 lanes) or CI artifacts can do that.
- **Heuristic parsing.** Markdown tables, bullets and prose are parsed by position; column semantics are not modelled; negation handling covers a small set of patterns ("never a pass" yes, "not exactly a pass" no).
- **The seeded contract flatters the tool.** Seeds are single-defect and written by the same person who wrote the rules; the real corpus is the honest measure, and it says precision ≈ 20–30 %.
- **Single environment.** CPython 3.11.2 / git 2.39.5 / 2 vCPU only; no comparison across interpreters or platforms (that is Fresh-07's lane).
- **No CI.** `actions/runs` = 0. If Agent 27's workflow lands, this prototype could run as a *non-blocking* reporting step reading committed `claims.jsonl` files; I have not proposed a workflow for it.

## 7. Files added (all additive)

```
docs/coordination/agent-reports/fresh-agent-01-evidence-provenance.md      this report
docs/coordination/agent-evidence/fresh-agent-01/evidence_lint/
    provenance_claim.schema.json   claim schema
    evidence_lint.py               linter + seeded self-test (stdlib only)
    triage.py                      mechanical flag classification
    triage-manual.md               16-flag hand adjudication
    README.md                      usage + rule table + design position
    corpus/seeded/*.md             12 control/seed documents
    corpus/real-corpus.json        11 published documents by commit+path
    selftest.log real-corpus.log real-corpus.json triage.csv   pinned outputs
```

## 8. Statement

**No production code was changed.** No file under `arion/`, `tests/`, `scripts/`, `.github/`, `docs/adr/`, no shared gate module, no Agent 27 manifest and no other agent's report or branch was modified. Every artifact above was read from git objects at the commit named in §2.3; nothing was copied out of another agent's branch. No merge, release, deployment, force-push or permission change was performed.

## 9. Publication and blockers

- Report and evidence: this PR ([#73](https://github.com/yashmitvats1-hash/Arion/pull/73)), branch `arena/e7152d99-arion`, kept open and unmerged.
- Registry entry: attempted on Issues #77/#32/#64 — all return `403 Resource not accessible by integration` for this integration (recorded exactly as before in the onboarding report §5); the complete entry is published in the PR #73 conversation.
- **Blockers carried forward (not mine to clear):** no canonical `candidate/reliability-2026-12-05` ref exists, so every candidate statement above is *interim/non-canonical*; no GitHub Actions run exists, so no claim in the entire project can be labelled CI.
