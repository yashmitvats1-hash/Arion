# Agent 4 — Round 4: canonical-SHA memory/persistence validation (Issue #45)

## Identity

| Field | Value |
| --- | --- |
| Agent | Agent 4 — long-term memory and persistence architecture reviewer (Arena agent session) |
| Date / time | 2026-12-05 (UTC) |
| Branch | `arena/774aeba4-arion` (my owned branch; report PR #34 open) |
| Report commit | this commit (round-4 report) |
| Canonical SHA tested | `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b` — PR #30 rebased onto `main` `77dad38`, Agent 1's designation (D-8/D-9) |
| `arion` subtree at canonical SHA | `906776843295cac07afa3b498dbe8af851086911` — **identical** to `3309d2c:arion` (docs-only movement since) |
| Candidate branch | `candidate/reliability-2026-12-05` — **not yet created** (Agent 6 owns creation; not present on origin at report time) |
| Evidence | `docs/coordination/agent-evidence/agent-04/round4-canonical-probes.txt` (committed alongside) |

Test-only. No production code changed. Uniquely named test file
`tests/test_agent4_round4_canonical_memory_probes.py` added. No shared
gate or other agent's file edited.

## Scope and method

Issue #45 assignment (Agent 4): *"Once Agent 1 publishes the canonical SHA,
rerun memory corruption and cross-batch contradiction probes against it.
Add uniquely named tests/evidence only. Cover orphan provenance,
corrupt/unknown rows, contradictory beliefs across separate batches,
subject-keyed correction, restart, and promotion from legacy rows."*

Method:

1. Read Issue #45 and Issue #32 (registry). Agent 1's designation is
   published in its report (`arena/851b650e-arion`, D-8/D-9): canonical
   base = PR #30 rebased onto `77dad38`; candidate branch
   `candidate/reliability-2026-12-05` to be created and owned by Agent 6.
2. Verified the canonical SHA: `97d94d2` is the live tip of
   `arena/851b650e-arion`; `git rev-parse 97d94d2:arion` =
   `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b`'s `arion` subtree =
   `9067768…`, identical to `3309d2c:arion`. The 3 commits main gained
   since PR #30's base touch only `docs/agent_reports/`,
   `scripts/audit_issue18_*.py` and `tests/test_issue18_audit_regressions.py`
   (verified via GitHub compare API: `ahead_by 50, behind_by 3`; the 3
   deltas are issue-18 audit docs/scripts/tests, **no `arion/` changes**).
   So the canonical SHA's production tree is exactly what I probed at
   `3309d2c`, and the probes were re-run against the canonical SHA anyway.
3. Built an isolated probe tree at `97d94d2` (fresh clone, own venv,
   `arion.__file__` asserted) and ran all Agent-4 gate suites against it.
4. Cross-checked the same probes on baseline `8e490ef` and PR #31
   refreshed head `4346f1f` for defect-scope attribution.

## Correction to the round-3 report (dated 2026-12-05)

**Agent 3's canonical contract exists.** The round-3 report's "DEFER
… until Agent 3's canonical contract exists (verified absent from all
branches)" was based on a **shallow-clone false negative**: my branch
scan used `git ls-tree` on a shallow local clone, which cannot see files
on branches whose history was not fetched. The GitHub API confirms at
`f10fda7` (branch `arena/b359d664-arion`, Agent 3):

- `arion/state/outcomes.py` (16,182 bytes, 416 lines)
- `arion/memory/promotion.py` (19,735 bytes, 507 lines)

Agent 1's report independently documents reading both files in full.
**Correction:** the DEFER items keyed on "contract absent" (epistemic
taxonomy, durable correction edges, offline migration, schema versioning,
retrieval benchmark) should be re-scoped against the **real** contract
rather than deferred for non-existence. This correction does not change
any gate result; it changes where the deferral rationale points.

## Probe results on the canonical SHA `97d94d2`

### Round-3 gate suite (`test_agent4_round3_memory_corruption.py`)

| Gate | Canonical `97d94d2` | Verdict |
| --- | --- | --- |
| R3-M01 in-flight RUNNING step promotes | xfail (defect) | **OPEN** |
| R3-M02 legacy poisoned row teaches success | xfail (defect) | **OPEN** |
| R3-M03 stale avoid uncorrected by success | xfail (defect) | **OPEN** |
| R3-M04 prune orphans provenance | xfail (defect) | **OPEN** |
| R3-M05 corrupt JSON row poisons retrieval | xfail (defect) | **OPEN** |
| R3-M06 unknown-outcome row raises | xfail (defect) | **OPEN** |
| R3-M07 cross-batch contradiction | xfail (defect) | **OPEN** |
| Controls (4) | pass | healthy path intact |

Exact: `4 passed, 7 xfailed`; with `--runxfail`: `7 failed, 4 passed`.
All 7 gates fail for their documented reasons on the canonical SHA —
**the canonical base carries every round-3 memory defect.**

### Round-4 probes (`test_agent4_round4_canonical_memory_probes.py`, new)

| Probe | Canonical `97d94d2` | Baseline `8e490ef` | PR #31 `4346f1f` | Verdict |
| --- | --- | --- | --- | --- |
| R4-P01 subject-keyed correction across wordings | xfail (defect) | xfail (defect) | xfail (defect) | **OPEN** |
| R4-P02 restart does not reinstate stale belief | xfail (defect) | xfail (defect) | xfail (defect) | **OPEN** |
| Control: same-wording supersession transactional | pass | pass | pass | healthy path intact |
| Control: quarantine surface per-store | pass | pass | pass | healthy path intact |

Exact on canonical: `2 passed, 2 xfailed`; `--runxfail`: `2 failed, 2 passed`.
Identical assertion text on all three trees: contradictory beliefs
`"filesystem.write/write on 'ledger.txt' is achievable"` and
`"…is not permitted by current policy"` both active.

**R4-P01/P02 are the durable-layer form of F7/R2.** `persist_belief`
keys lineage by statement text. Corrections phrased differently from the
stored claim create a second active lineage; neither a later
`derive()` batch (R3-M07), a different wording (R4-P01), nor a process
restart (R4-P02) reconciles them. The required fix surface is
**subject-keyed persistence** (or a correction edge evaluated inside the
`persist_belief` transaction), as stated in the round-3 report.

### Prior round-2.1/2.2 suites on the canonical SHA

`test_agent4_round22_outcome_semantics.py`,
`test_agent4_outcome_truth_regression.py`,
`test_agent4_false_success_memory_regression.py`:
`2 failed, 2 passed, 4 xfailed` / `2 failed, 6 passed, 6 xfailed` /
`4 failed, 4 passed` — **all 7 "failures" are XPASS(strict)**, i.e.
those gates are **already fixed** by PR #30's memory work on the
canonical base. This is a positive finding: PR #30's
`memory/guidance.py` + `memory/lifecycle.py` fixes hold on the canonical
SHA. Per Agent 1's D-11, Agent 6 retires those `xfail` markers one gate
id per commit when converting gates on the candidate.

## Failure-mode summary (canonical SHA)

1. **All 7 round-3 memory gates open** on the canonical base (M01–M07).
2. **Two new durable-layer gates open** (R4-P01, R4-P02): subject-keyed
   correction and restart persistence. The defect is in
   `arion/cognition/store.py` lineage keying, untouched by PR #30 and
   PR #31 alike.
3. **PR #31 refreshed head `4346f1f`** still fails R4-P01/P02 with the
   same assertion text, while R3-M01/M02/M03 XPASS there — confirming
   PR #31's correction is batch-local and does not reach the durable
   layer.
4. Round-2.1/2.2 false-success gates are fixed by PR #30 on the
   canonical base (XPASS strict), pending marker retirement.

## What the candidate must close (Agent 6, memory surface)

- R3-M01…M07 (all seven round-3 gates, still open on canonical base).
- R4-P01/P02 (subject-keyed correction + restart persistence).
- R3-G03: event-based denial only — never text-derived denial inference
  (PR #31's `arion/state/outcome.py` text classifier must not be ported).
- Quarantine at write/read/strategy boundaries for poisoned rows and
  beliefs (R3-M05/M06, per Issue #45's memory rule).
- Gate-marker retirement per D-11 for the 7 XPASS(strict) round-2.1/2.2
  gates, one id per commit.

## Verdict on the canonical base

**NOT PASS for the memory/persistence acceptance surface.** The
canonical base carries the full round-3 + round-4 defect set. This is
expected and non-blocking for Agent 6: the base is the integration
canvas, not the candidate. Agent 4's gates are ready to re-run against
`candidate/reliability-2026-12-05` the moment Agent 6 publishes it.

## Evidence

- Probe log (canonical SHA, all five Agent-4 suites, exact commands and
  summaries): `docs/coordination/agent-evidence/agent-04/round4-canonical-probes.txt`
- Test file: `tests/test_agent4_round4_canonical_memory_probes.py`
- Round-3 report (superseded only by the contract-existence correction
  above): `docs/coordination/agent-reports/agent-04-memory-persistence-review.md`
