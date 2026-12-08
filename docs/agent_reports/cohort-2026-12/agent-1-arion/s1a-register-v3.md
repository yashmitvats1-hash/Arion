# Agent 1 — S1-A fixed work orders (Issue #92, 10 tasks)

**Role:** Agent 1 — Integration & work-tracking steward.
**Round:** S1-A, Issue #92 §2 (ten fixed tasks, completed in order).
**Session:** Arena.ai Agent Mode, branch `arena/9c4cc929-arion` (single-branch session).
**Source SHA for every source claim:** `77dad38ed05e4992a471f86c205a626e96ab81a0` (`main`).
**Capture window:** 2026-12-08, 10:33–10:45 UTC.
**Release:** **HOLD / NOT READY** (Issue #79) — unchanged by this report.
**Deliverable:** `evidence/assignment-register-v3.md` (authoritative register v3) plus the
machine-readable companions listed in §12.

**Evidence grading used throughout:** `SOURCE` / `LOCAL` / `INFERENCE` / `PROPOSAL` / `CI`.
**`CI` is assigned to nobody in this cohort** — `main@77dad38` has 0 Actions runs, 0 commit statuses
and 0 check-runs (API-verified at capture time). Every executed result below is `LOCAL` in this
sandbox (Python 3.11.2, pytest 9.2.0).

---

## Task 1 — Finalise all ten seats

| Seat | PR | Head branch | Head SHA | Report path | Inspected source | Evidence | Status |
|---|---|---|---|---|---|---|---|
| 1 Integration | #90 | `arena/9c4cc929-arion` | `8400576` | `…/agent-1-arion/onboarding.md` | `77dad38` | LOCAL+SOURCE | submitted |
| 2 Architecture | #87 | `arena/d94763fc-arion` | `0eb71ff2` | `…/agent-2-arion/onboarding.md` | `77dad38` | SOURCE (+AST) | no tests run |
| 3 Runtime | #82 | `arena/8c77ac1d-arion` | `ab1e006a` | `…/agent-3-arion/onboarding.md` | `77dad38` | SOURCE | no tests run |
| 4 Persistence | #83 | `arena/1e116782-arion` | `d4614280` | `…/agent-4-1e116782/onboarding.md` | `77dad38` | SOURCE | no tests run |
| 5 Intelligence | #86 | `arena/c352386c-arion` | `68904a37` | `…/agent-5-arion-session/onboarding.md` | `77dad38` | SOURCE | no tests run |
| 6 Security | #91 | `arena/2c36b931-arion` | `24f953a3` | `…/agent-6-2c36b931/onboarding.md` | `77dad38` | LOCAL+SOURCE | 526 collected → 513 passed, 1 skipped, 12 xfailed |
| 7 Test/CI | #84 | `arena/1e534a2c-arion` | `e5744ada` | `…/agent-7-arena-1e534a2c/onboarding.md` | `77dad38` | SOURCE | no tests run (pytest unavailable) |
| 8 ADR/docs | #89 | `arena/c873c902-arion` | `9f1e6d97` | `…/agent-8-c873c902/onboarding.md` | `77dad38` | LOCAL+SOURCE | 150 collected → 138 passed, 12 xfailed |
| 9 Product | #85 | `arena/66fdf109-arion` | `016ec0c9` | `…/agent-9-arena-66fdf109/onboarding.md` | `77dad38` | LOCAL CLI+SOURCE | CLI traces |
| 10 Red team | #88 | `arena/160af830-arion` | `9fc48b54` | `…/agent-10-redteam/onboarding.md` | `77dad38` | LOCAL+SOURCE | probes + suite |

**Acceptance: met.** Ten unique role rows, ten open unmerged PRs, all pinned to the same inspected
SHA, zero checks on each (no CI exists). The two seats missing when register v2 was written
(Agent 6 → #91, Agent 8 → #89) are now present, so Issue #92 §0's correction is closed.

**Historical identities are not confused with this cohort.** Where a number collides it is recorded
separately in register v3 §1: prior-era Agent 6 = the sole production writer on PR #62/#54/#51/#31;
prior Agent 8 = PR #43; prior Agent 1 = PR #63; prior Agent 3/4/9/10 = PR #60, #34/#53, #28/#47, #48.
None of those is a cohort seat, and none of their work is attributed to a cohort seat.

## Task 2 — Re-fetch and classify all open PRs

Re-fetched at 10:33Z; **not** reused from v2. Full table: `evidence/pr-classification-v3.tsv`
(58 rows with per-PR file counts by path prefix); raw capture: `evidence/open-prs-58-*.tsv`.

- **58 open PRs → 52 distinct head SHAs.** Six pairs are one branch presented twice:
  `418e7e7a` (#30/#63), `04248ad5` (#29/#56), `26d52689` (#36/#55), `71bff5a4` (#34/#53),
  `411f5ba9` (#31/#51), `c7c7d016` (#28/#47).
- **By category:** 22 `DOCS/EVIDENCE`, 19 `TESTS_ONLY`, 9 `PRODUCTION+TESTS`, 8 `EMPTY_SHELL`
  (#31, #41, #48, #49, #51, #54, #57, #62 — 0 changed files).
- **By origin:** 10 `COHORT-2026-12` (#82–#91), 48 `HISTORICAL`.
- **By base:** 46 target `coordination/…`, 12 target `main`.
- **Consequence:** at most **7 distinct production diffs** exist (#25, #27, #29/#56, #30/#63, #42,
  #43, #60) and **none is a cohort submission**. The cohort is 100 % report-only — correct under
  Issue #92 §1, but it means this round contributes zero production evidence.

## Task 3 — Re-fetch branches and refs

`evidence/immutable-refs-2026-12-08T1033Z.txt`. 72 remote heads, 0 tags.

| Ref | SHA | Marking |
|---|---|---|
| `main` | `77dad38ed05e4992a471f86c205a626e96ab81a0` | protected, not agent-writable |
| `coordination/30-agent-work-orders-2026-12-05` | `f32afa2071c35321d62768f81c99d7ce01073d94` | PR base only |
| `candidate/reliability-2026-12-05` | `5c505a413de867d485a53ad8d66da5bd097cb9c2` | **IMMUTABLE** |
| candidate tree | `5410763bd0b46dab426bc28cceed0862cefd1d25` | **IMMUTABLE** (re-derived) |
| `arena/59278080-arion` (PR #62) | `877ead85928b5052dd1e68ac9b9118391da6dbcb` | candidate descendant |
| `arena/851b650e-arion` (#30/#63) | `418e7e7a28aced8a7a68674866f1690bd7566c29` | **not** a candidate descendant |
| `arena/493ae8e6-arion` (#54) | `321044f49208b5d3a5f392beb2b287476b4daa95` | **not** a candidate descendant |
| `arena/37d122c8-arion` (#31/#51) | `411f5ba950f9ed941fdc28652a149a2a82aa142d` | **not** a candidate descendant |

No ref was moved. All values are read-only `git ls-remote` / `rev-parse` derivations.

## Task 4 — Recompute counts and reconcile Agent 1 / Agent 2 / coordinator

`evidence/counting-reconciliation.tsv`. Both my figure and Agent 2's are **reproducible**; the gap is
a counting *rule*, not an error.

| Metric | Agent 1 | Agent 2 (#87) | Verdict |
|---|---|---|---|
| `arion/` Python files | 72 | 72 | agree |
| `arion/` LOC | 28,619 | 28,035 | rule difference (below) |
| classes | 176 top-level (178 incl. nested) | 175 | 1 class = nested `ClassDef`s in `http.py`/`cli.py` |
| top-level functions | 163 | 163 | agree |
| ADRs | 63 | 63 | agree |
| scripts (`*.py`) | 26 | not stated | matches Issue #80 |
| collected pytest nodes | **2,077** | not stated | use this — `pytest --collect-only` is authoritative |

Reproducible variants for `arion/` LOC (all correct under their own rule):

| Rule | LOC |
|---|---|
| physical lines (`wc -l`) — **my rule** | **28,619** |
| excluding `__init__.py` | 28,101 |
| non-blank, non-comment-only — **close to Agent 2's 28,035** | 24,250 |

The 28,035 figure sits between rules 2 and 3, so Agent 2 is using a third rule that I could not
exactly reproduce. **That is stated as unresolved rather than resolved in my favour.** The
recommendation for S1-B is to publish the rule beside every count and to treat
`pytest --collect-only` as the only authoritative test count.

## Task 5 — Re-derive ancestry and trees

Register v3 §5 contains the full ancestry matrix. Key facts:

- `77dad38` **is an ancestor of** `5c505a4`; the frozen candidate is built on `main`.
- `877ead8` (PR #62) is **the only** production-bearing branch that descends from the frozen
  candidate — chain `5c505a4 → 958511d → 81c013c → 547bdac → 877ead8`.
- `418e7e7` (#30/#63), `321044f` (#54), `411f5ba` (#31/#51) all branch from `8e490ef`, which predates
  `main`. Calling them "candidate plus fixes" is false.
- No two production-bearing trees match (`5410763`, `b050f1f`, `f8567be`, `386db08`), so tree
  equality cannot substitute for ancestry.
- `5c505a4..877ead8` changes exactly 4 `arion/` paths, 2 new test files (73 nodes), 23 evidence/docs.

## Task 6 — Deduplicate findings

`evidence/findings-index.tsv` — ten canonical families, root causes separated from triggers:

`F-REPLAY`, `F-RETRYDECL`, `F-URLLEAK`, `F-TERMINAL`, `F-VERIFYSHAPE`, `F-MEMPROMO`,
`F-APPROVALBIND`, `F-HARNESSGREEN`, `F-CIABSENT`, `F-DRIFT`.

Each row carries triggers/symptoms, evidence owners (historical and cohort) and a status. Two
by-products worth the coordinator's time:

1. **A genuine contradiction between two seats.** Agent 6 (#91 §R3) says omitted `retry_safe`
   resolves to `True` **on the frozen candidate**. I ran the same probe script on `5c505a4` and got
   12/12 `reproduced: false` (`LOCAL`). I have **not** resolved this in my favour — it is published
   as `INCONCLUSIVE` and routed to Agent 6 task 6 / Agent 10 task 6, where a one-line `registry.py`
   inspection on both SHAs settles it.
2. **`canonical_identities` / `unresolved_roles` are not dead code.** Agent 6's H2 calls them
   "apparently uncalled". `tests/test_resource_views.py` imports and exercises both — 16 nodes, all
   passing locally. The accurate label is "no in-tree *production* caller, 14 live test assertions",
   which strengthens the DEFER verdict rather than weakening it.

## Task 7 — Evidence-quality register

| Grade | Who this round |
|---|---|
| `CI` | **nobody** (0 runs exist) |
| `LOCAL` | Agents 1, 6, 8, 9, 10 |
| `SOURCE` | Agents 2, 3, 4, 5, 7 (+ the technical sections of 1, 6, 8, 9, 10) |
| `INFERENCE` | marked inline wherever used |
| `PROPOSAL` | every KEEP/CONSOLIDATE/DEFER/REMOVE row |

Rules applied: no pooled counts across SHAs; no local run described as CI; no skip or xfail counted
as a pass; every executed number carries SHA + environment + exit code.

**Report-claim audit** (`evidence/report-claim-audit.tsv`): every `tests/…py` file and node ID cited
by agents 2–10 was checked against the real collection at `77dad38` —
**79 file citations exist, 34 node citations resolve, 4 are pseudo-IDs (fixtures/helpers or `{a,b}`
shorthand, graded INFERENCE), and 3 files do not exist on `main`**:
`tests/test_ci_reproducibility_contract.py` (exists only on `arena/d5a28be7-arion`),
`tests/test_move_capability.py`, `tests/test_model_integration.py`. The last two are cited **by
`docs/adr/060-*.md` and `docs/m9-architecture-sequencing-proposal.md`** — so Agent 8's citation is
correct and the *documents* are wrong. That is F-DRIFT, not a report defect.

## Task 8 — Dependency matrix

`evidence/dependency-matrix.tsv`. One primary owner per artifact; only these cross-reviews are
necessary: Agent 3↔4, 3↔5, 3↔9 (completion semantics), 6↔10, 6↔7, 7↔10, 2↔8.

Two collisions flagged:

- **Agent 3 vs Agent 9 on completion truth.** Both produce user-visible outcome evidence. Boundary:
  Agent 3 rules on the predicate, Agent 9 rules on what a user can attempt.
- **Agent 1 measured a harness defect that belongs to Agent 7** (A1-N1 below). Reported, not owned.

### A1-N1 — new `LOCAL` finding to hand to Agent 7

The isolated `877ead8` suite fails one node:

```
tests/test_f10_child_import_attestation.py::test_f10_standalone_script_that_cannot_import_fails_loudly
  assert "reproduced" not in out.stdout      # substring check
  actual: '..."reproduced": false, ...'      # the CORRECT fixed-tree output
```

`scripts/audit_issue18_repro.py` also has an **inverted exit contract** (`return 1 if failed else 0`,
where `failed` collects `reproduced == False`). Measured: `main` = 12/12 reproduced, exit **0**;
frozen candidate and `877ead8` = 0/12 reproduced, exit **1**. So any gate reading "non-zero ⇒ tree
could not execute" is satisfied by a *fully fixed* tree and fails on the *defective* one. This
belongs to Agent 7 (task list) and Agent 10 task 7 (which targets exactly this script).

## Task 9 — Previous-writer handover status: **BLOCKED**

| Required element | Actual |
|---|---|
| branch/head | `arena/59278080-arion` @ `877ead85928b5052dd1e68ac9b9118391da6dbcb` (stable since v2) |
| commits | 4 (`958511d`, `81c013c`, `547bdac`, `877ead8`) |
| changed paths | 4 `arion/` + 2 new test files + 23 evidence/docs |
| local working-tree state | **not reported anywhere** |
| tests on the reported SHA | measured on `547bdac`, **not** on the head `877ead8` |
| known failures | author: "combined exit gate **NOT MET — 24/41**"; 17 are the multi-role approval-binding family |
| remaining tasks | author: needs a design decision "that Issue #79 does not yet contain" |
| coordinator designation of a writer | **none exists** |

**BLOCKED**, with no authority transfer claimed or implied. The cohort Agent 6 (#91) has already
stated it does not inherit the authority, which is consistent.

The material fact for the coordinator: the P0 work is **partly done and partly blocked on a design
decision inside `arion/state/models.py`** (one of four semantic-conflict areas still open), not
"finished and awaiting review".

## Task 10 — Coordinator packet

Ten findings, ten questions, blockers and the next gate: **register v3 §10**. Summary:

**Top five findings (all still open, none contradicted):**

1. `main` is green (2,063 passed) **and** all 12 Issue #18 defects reproduce on it (`LOCAL`).
2. No CI exists at all; every "release evidence" claim is local (`API`).
3. Only `877ead8` descends from the frozen candidate; the other production branches do not (`SOURCE`).
4. The historical writer's own exit gate is **NOT MET (24/41)** (`LOCAL`, author-reported).
5. `877ead8` is **not green** in an isolated environment — one failure, caused by a substring
   assertion plus inverted exit code (`LOCAL`, A1-N1).

**New `LOCAL` evidence I contributed (A1-F13, plan level only):** at `77dad38`, the deterministic
planner emits **read-only** plans for `rename README.md to A.md`, `count the lines in README.md` and
`search the repository for README.md` — one `filesystem.read/read` step each — and raises
`ValueError` for `write`/`append` goals. 8 registered actions, **5 reachable** from the deterministic
planner. This confirms Agent 9's product finding at the plan layer; I did **not** run end-to-end
execution, so its `COMPLETED` verdicts stay `LOCAL (Agent 9)` until Agent 3's task-4 external oracle
reproduces them.

**Next gate (recommended, not decided):** the coordinator takes the ten S1-A reports, asks Agent 10 to
falsify findings 1, 3, 4, 5 and the §6.1 contradiction, then issues S1-B. Release stays **HOLD**.

## 11. Simplification-candidate roll-up (18 candidates, all PROPOSAL)

One consolidated list is in register v3 §11 so S1-B sees a single table. Votes are **not** evidence,
so it is recorded as a table of candidates with their primary evidence, not as a tally:
5 KEEP (terminal fence, two-tier authz/containment, planner boundary, approval+locks+recovery,
historical reports with banner), 5 CONSOLIDATE candidates (storage decomposition, connection-setup
duplication, architecture milestone log, dual approval fingerprint, legacy token bridge), 6 DEFER
(multi-role helpers, ADR-060 M7-B/ADR-063 surface, scheduler refactor, model-backed expansion,
autonomous daemon, and the common subprocess harness marked low-confidence), 3 UNRESOLVED
(`filesystem.search` wiring, reflection-selection vs provenance, subprocess harness).

## 12. Evidence index for this report

| File | Contents |
|---|---|
| `evidence/assignment-register-v3.md` | the authoritative register (this round's deliverable) |
| `evidence/cohort-roster-v3.tsv` | Task 1 roster |
| `evidence/open-prs-58-captured-2026-12-08T1033Z.tsv` | Task 2 raw capture |
| `evidence/pr-classification-v3.tsv` | Task 2 classification with per-PR path counts |
| `evidence/immutable-refs-2026-12-08T1033Z.txt` | Task 3 refs |
| `evidence/counting-reconciliation.tsv` | Task 4 reconciliation |
| `evidence/findings-index.tsv` | Task 6 canonical families |
| `evidence/report-claim-audit.tsv` | Task 7 citation audit |
| `evidence/dependency-matrix.tsv` | Task 8 |
| `evidence/planner-plan-probe-77dad38.tsv` | A1-F13 planner evidence |
| `evidence/issue18-repro-*.ndjson.json` | per-SHA repro captures (`main`, candidate, `877ead8`) |
| `evidence/local-suite-77dad38.log`, `local-suite-877ead8.log` | the two suite runs |
| `evidence/pr-classification.tsv`, `assignment-register.md` | v2 artefacts kept for traceability |

## 13. Self-check

- No `arion/**`, `tests/**`, `.github/**`, `pyproject.toml`, `docs/adr/**` or `docs/architecture.md`
  edit; `git status` shows only `docs/agent_reports/cohort-2026-12/agent-1-arion/**`.
- Frozen `candidate/reliability-2026-12-05` untouched (`5c505a4…` / tree `5410763…`).
- One report update for this role (this file + register v3), not one PR per micro-task (Issue #92 §13).
- No merge, rebase, force-push, ref movement, or other-agent report edit. No agents spawned.
- No skip or xfail reported as a pass. No local run called CI. No results pooled across SHAs.
- A contradiction between two agents is published as `INCONCLUSIVE`, not resolved in my favour.
- Protocol deviation (unchanged): single-branch session; `gh issue comment` returns
  `Resource not accessible by integration`, so the Issue link is recorded in the PR.
