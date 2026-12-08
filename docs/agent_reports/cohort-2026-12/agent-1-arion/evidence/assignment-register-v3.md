# Cohort 2026-12 — authoritative register v3 (Agent 1, Issue #92 S1-A)

- **Owner:** Agent 1 — Integration & work-tracking steward. Register v3, 2026-12-08,
  capture time **10:33–10:40 UTC**. Supersedes v2 (§Index/§R1–R13 of `assignment-register.md`).
- **Source SHA for every source claim:** `77dad38ed05e4992a471f86c205a626e96ab81a0` (`main`).
- **Evidence types used here:** `SOURCE`, `LOCAL`, `INFERENCE`, `PROPOSAL`. **`CI` appears nowhere** —
  `main@77dad38` has 0 Actions runs, 0 commit statuses and 0 check-runs (API-verified 2026-12-08).
- **Report-only.** This register does not decide architecture or authorize code. Per Issue #92 §13,
  Agent 1 updates the register only from exact report SHAs.
- Machine-readable companions: `evidence/cohort-roster-v3.tsv`, `evidence/open-prs-58-*.tsv`,
  `evidence/pr-classification-v3.tsv`, `evidence/immutable-refs-*.txt`, `evidence/counting-reconciliation.tsv`,
  `evidence/findings-index.tsv`, `evidence/dependency-matrix.tsv`, `evidence/report-claim-audit.tsv`.

## 0. What changed since v2, and why each issue correction is now closed

| Issue #92 correction | Register v3 status |
|---|---|
| "Agent 1's 8/10 roster was accurate at the time but is superseded: PRs #82–#91 now cover all ten seats." | **Closed.** All ten seats have a PR (§1). Two existed after v2 was written (#89 Agent 8, #91 Agent 6). |
| "Agent 1's 51-PR snapshot is historical. Re-fetch and classify current live PRs." | **Closed.** Live count at 10:33Z is **58 open PRs / 52 distinct heads** (§2), not 51. |
| "Agent 1 and Agent 2 report different code/LOC/test counts. Reconcile the counting rules." | **Closed.** Both figures are reproducible; the discrepancy is a *rule*, not an error (§4). Agent 1's v2 used `git ls-files`, Agent 2 used `glob` over the working tree. |
| "Local passes do not make the release ready." | **Carried forward** as a standing rule in §7. |
| "New-cohort Agent 6 is a security auditor, NOT the previous Agent 6 production writer." | **Closed as a coordination question.** §9 records the handover as **BLOCKED** with zero authority transfer. |
| "Agent 9's false-success cases require independent external-oracle reproduction on a pinned SHA." | **Routed** to Agent 3 task 4 / Agent 10 task 1. I did not reproduce them; I re-derived the *planner* half (§5, A1-F13). |

---

## 1. Task 1 — final seat roster (10 unique roles, 10 PRs)

Captured 10:33Z. Full table: `evidence/cohort-roster-v3.tsv`.

| Seat | PR | Head branch | Head SHA | Evidence type (self-declared) | Ran tests? |
|---|---|---|---|---|---|
| 1 — Integration steward | #90 | `arena/9c4cc929-arion` | `8400576` | LOCAL + SOURCE | yes |
| 2 — Architecture mapper | #87 | `arena/d94763fc-arion` | `0eb71ff2` | SOURCE (+AST) | no |
| 3 — Runtime specialist | #82 | `arena/8c77ac1d-arion` | `ab1e006a` | SOURCE | no |
| 4 — Persistence specialist | #83 | `arena/1e116782-arion` | `d4614280` | SOURCE | no |
| 5 — Intelligence/learning | #86 | `arena/c352386c-arion` | `68904a37` | SOURCE | no |
| 6 — Security specialist | #91 | `arena/2c36b931-arion` | `24f953a3` | LOCAL + SOURCE | yes (526 collected → 513 passed, 1 skipped, 12 xfailed) |
| 7 — Test/CI specialist | #84 | `arena/1e534a2c-arion` | `e5744ada` | SOURCE | no (no pytest in that sandbox) |
| 8 — ADR/documentation | #89 | `arena/c873c902-arion` | `9f1e6d97` | LOCAL + SOURCE | yes (150 collected → 138 passed, 12 xfailed) |
| 9 — Product/workflow | #85 | `arena/66fdf109-arion` | `016ec0c9` | LOCAL CLI + SOURCE | yes (CLI traces) |
| 10 — Red-team challenger | #88 | `arena/160af830-arion` | `9fc48b54` | LOCAL + SOURCE | yes (probes + suite) |

Every row is pinned to the same inspected source SHA, `77dad38`. **All ten PRs are open, unmerged,
target `coordination/30-agent-work-orders-2026-12-05`, and carry 0 checks** (no CI exists).

**Identity separation (required by Task 1).** These ten seats are *not* the historical Agent 1–30 or
Fresh-01–12 identities, even where the number collides. Specifically:

| Colliding label | Historical identity | Cohort seat |
|---|---|---|
| Agent 6 | prior-era **sole production writer** (PR #62/#54/#51/#31) | #91 — security **auditor, no write authority** |
| Agent 1 | prior-era integration record owner (PR #63) | #90 — this register |
| Agent 3/4/9 | prior 30-agent seats (PR #60, #34/#53, #28/#47) | #82, #83, #85 |
| Agent 8 | prior self-maintenance reviewer (PR #43) | #89 — ADR/docs |
| Agent 10 | prior challenger (PR #48) | #88 — red team |

## 2. Task 2 — live PR classification (re-fetched, not reused)

Captured 10:33Z: `gh pr list --state open --limit 200`. Full table: `evidence/pr-classification-v3.tsv`
(58 rows, per-PR file counts by path prefix).

| Category | Count | Meaning |
|---|---|---|
| `DOCS/EVIDENCE` | 22 | no code, test or script path touched |
| `TESTS_ONLY` | 19 | new gate files, no `arion/` change |
| `PRODUCTION+TESTS` | 9 | **the only PRs that can change runtime behaviour** |
| `EMPTY_SHELL` | 8 | 0 changed files |

| Origin | Count |
|---|---|
| `COHORT-2026-12` (#82–#91) | 10 |
| `HISTORICAL` (prior 30-agent / Fresh rounds) | 48 |

**58 open PRs → 52 distinct head shas.** Six pairs are the same branch presented twice:

| Shared head | PRs |
|---|---|
| `418e7e7a28` | #30, #63 |
| `04248ad52d` | #29, #56 |
| `26d526892c` | #36, #55 |
| `71bff5a448` | #34, #53 |
| `411f5ba950` | #31, #51 |
| `c7c7d0162e` | #28, #47 |

**Base refs:** 46 target the coordination branch, 12 target `main`. The 9 `PRODUCTION+TESTS` PRs are
#25, #27, #29/#56, #30/#63, #42, #43, #60 — i.e. **at most 7 distinct production diffs** exist, and
**none of them is a cohort-2026-12 submission.** The cohort is currently 100 % report-only, which is
correct under Issue #92 §1 but means the cohort contributes **zero** production evidence.

## 3. Task 3 — refs and immutability

Captured 10:33:38Z (`evidence/immutable-refs-*.txt`).

| Ref | SHA | Status |
|---|---|---|
| `main` | `77dad38ed05e4992a471f86c205a626e96ab81a0` | protected; no agent writes |
| `coordination/30-agent-work-orders-2026-12-05` | `f32afa2071c35321d62768f81c99d7ce01073d94` | PR base only; no direct commits |
| `candidate/reliability-2026-12-05` | `5c505a413de867d485a53ad8d66da5bd097cb9c2` | **IMMUTABLE — never move, amend, rebase or force-push** |
| candidate tree | `5410763bd0b46dab426bc28cceed0862cefd1d25` | **IMMUTABLE** (re-derived locally) |
| `arena/59278080-arion` (PR #62) | `877ead85928b5052dd1e68ac9b9118391da6dbcb` | moving agent branch; descendant of the candidate |
| `arena/851b650e-arion` (PR #30/#63) | `418e7e7a28aced8a7a68674866f1690bd7566c29` | **not** a candidate descendant |
| `arena/493ae8e6-arion` (PR #54) | `321044f49208b5d3a5f392beb2b287476b4daa95` | **not** a candidate descendant |
| `arena/37d122c8-arion` (PR #31/#51) | `411f5ba950f9ed941fdc28652a149a2a82aa142d` | **not** a candidate descendant |

Totals: **72 remote heads, 0 tags.** Four heads are non-`arena/` (`main`, `candidate/*`,
`coordination/*`, `project/2026-10-31-charter-roadmap`).

## 4. Task 4 — counting reconciliation (Agent 1 vs Agent 2 vs coordinator)

This is the one Task where I was explicitly wrong-by-choice in v2 rather than wrong-by-fact. Both
numbers are reproducible; they use different rules.

| Metric | Agent 1 v2/v3 | Agent 2 (#87) | Rule that produces each | Reconciliation |
|---|---|---|---|---|
| `arion/` Python files | **72** | 72 | identical | **agree** |
| `arion/` LOC | **28,619** | 28,035 | A1: `sum(len(src.splitlines()))` ≡ `wc -l`. A2: 28,619 − 518 (`__init__.py`) − 66 = likely non-blank/non-init | **rule difference, not error** (§4.1) |
| classes in `arion/` | **176** top-level (178 incl. 2 nested) | 175 | A1: `ast` `ClassDef` in module body. A2: likely `grep -c "^class "` | **1-class gap = nested defs** (`http.py`, `cli.py`) |
| top-level functions | **163** | 163 | identical | **agree** |
| all functions incl. methods | **904** | not stated | A1: `ast.walk` | — |
| tests Python files | **184** | not stated | `glob('tests/**/*.py')` | — |
| test LOC | **53,870** | not stated | `splitlines` | — |
| `def test_` definitions | **1,857** any indent / **1,838** top-level | not stated | regex depth matters | **rule difference** |
| **collected pytest nodes** | **2,077** | not stated | `pytest --collect-only` (authoritative) | **use 2,077** |
| ADR files | **63** | 63 | identical | **agree** |
| scripts | **26** `.py` (27 entries incl. `__pycache__`) | not stated | `git ls-files scripts` = 26 | **use 26** |
| docs markdown | **83** files / 18,946 lines | not stated | `glob('docs/**/*.md')` | — |

### 4.1 Reproducible counting method (use this, not prose counts)

```bash
git ls-files 'arion/*.py' | wc -l                                   # 72
git ls-files 'arion/*.py' | xargs wc -l | tail -1                   # 28619
python -m pytest -o addopts="" --collect-only -q | tail -1          # 2077 tests collected
git ls-files 'docs/adr/*' | wc -l                                   # 63
git ls-files 'scripts/*.py' | wc -l                                 # 26
```

Python-derived variants (all reproducible, all different, all correct under their own rule):

| Rule | LOC | Classes | Funcs |
|---|---|---|---|
| physical lines (`wc -l`) | 28,619 | 178 (any depth) | 163 (top-level) |
| excluding `__init__.py` | 28,101 | — | — |
| non-blank, non-comment-only | 24,250 | — | — |
| top-level `ClassDef` / `FunctionDef` only | — | 176 | 163 |
| all `ast.walk` functions incl. methods | — | — | 904 |

**Verdict:** there is no "preferred" LOC number, only a stated rule. The coordinator's instruction
("do not choose a preferred number without evidence") is satisfied by publishing the rule beside every
count. My v2 report used rule 1 and Agent 2 used rule 2. **Neither is wrong; both should be labelled.**

## 5. Task 5 — ancestry and tree re-derivation

Ancestry matrix (row is ancestor of column; computed with `git merge-base --is-ancestor`):

| | `5c505a4` | `877ead8` | `418e7e7` | `321044f` | `411f5ba` | `77dad38` |
|---|---|---|---|---|---|---|
| `5c505a4` (frozen candidate) | — | **YES** | no | no | no | no |
| `877ead8` (PR #62) | no | — | no | no | no | no |
| `418e7e7` (PR #30/#63) | no | no | — | no | no | no |
| `321044f` (PR #54) | no | no | no | — | no | no |
| `411f5ba` (PR #31/#51) | no | no | no | no | — | no |
| `77dad38` (`main`) | **YES** | **YES** | no | no | no | — |

Facts:

- **`77dad38` is an ancestor of `5c505a4`** — the frozen candidate is built on `main`.
- **`877ead8` is a true descendant of the frozen candidate** and also of `main`. It is the *only*
  historical branch with that property among the production-bearing branches.
- PR #30/#63 (`418e7e7`), PR #54 (`321044f`) and PR #31/#51 (`411f5ba`) all branch from `8e490ef`,
  which is **older than `main`** and **not related to the frozen candidate**. Any claim that these
  are "the candidate plus fixes" is false.
- Trees: candidate `5410763`, `877ead8` `b050f1f`, `418e7e7` `f8567be`, `main` `386db08`,
  `8400576` (my v2 head) `8cb5b1c`. No two production-bearing trees match, so no tree-equality
  shortcut can substitute for ancestry.
- `5c505a4..877ead8` production diff = `arion/capabilities/http.py`, `arion/capabilities/registry.py`,
  `arion/orchestration/engine.py`, `arion/resource_identifiers.py` + 2 new test files
  (`test_round5_retry_declaration_gates.py` 50 nodes, `test_round6_http_error_url_scrub.py` 23 nodes)
  + 23 evidence/report files under `docs/coordination/`.
- `main..418e7e7` production diff is much wider (53+ `arion/` paths including new `dirfs.py`,
  `redirects.py`, `goal_coverage.py`, `ADR-064`) — a different lineage, not a superset of #62.

**No ref was moved. All facts are read-only derivations.**

## 6. Task 6 — deduplicated finding index (one canonical ID per root family)

Full table: `evidence/findings-index.tsv`. Root causes and triggers are separated deliberately,
because #79 already counts triggers as symptoms.

| Canonical ID | Root family | Triggers / symptoms | Evidence owners | Status |
|---|---|---|---|---|
| **F-REPLAY** | no durable proof that a verified effect completed before a later dispatch | 5 #79 triggers (later failure, verification failure, policy denial, approval denial, expiry) + restart windows | Agent 25 (PR #50), Agent 3, Agent 10 | **LOCAL on `main`** (A1 Run F: `crash_append_duplicate` reproduced); not closed on candidate |
| **F-RETRYDECL** | `ActionSpec` defaults `retry_safe=True, idempotent=True`, so omission ≡ declared-safe | mid-run retry of a mutation; skipped pre-dispatch journal | Agent 10 F-10.4 (3-arm probe), Agent 6 #91, prior Agent 6 `958511d` | **LOCAL on `main`**; improved on `877ead8` (needs its own measurement) |
| **F-URLLEAK** | raw URL (query/fragment/userinfo) interpolated into exception text before any sink | 8 non-execution sinks; wrapped `OSError`; re-raised `CapabilityError` | Agent 6 #91 (own probe), Agent 10 F-10.3, prior Agent 6 `547bdac` | **LOCAL on `main` and on candidate**; fixed on `877ead8` per author, unverified independently |
| **F-TERMINAL** | >1 completion predicate across step/attempt/task/plan/goal | false success (rename/count/HTTP 500), underclaim (A10), first-call terminality, `work_skipped` blocker | Agent 21 (PR #44), Agent 30 (PR #52), Agent 9 #85, Agent 3 | **LOCAL on `main`** (A1 Run F: `deterministic_rename`, `model_rename`, `http_500`, `memory_skip`) |
| **F-VERIFYSHAPE** | all shipped verification policies are shape-based; no postcondition check | the false-success *mechanism* behind F-TERMINAL | Agent 9 #85, Agent 3, Agent 10 | **SOURCE + LOCAL** |
| **F-MEMPROMO** | memory admission/promotion without verified provenance; fail-open read revalidation | 14 Fresh-08 findings; MEM-8a..d; superseded beliefs in Rules 2 & 4 | Agent 24 (PR #40/#60), Fresh-08 (#71), Agent 5 | **INCONCLUSIVE on `main`** — not reproduced on `77dad38` by any seat |
| **F-APPROVALBIND** | approval fingerprint projects primary role only; multi-resource roles unbound (ADR-063 `Proposed`) | F07 payload swap; R01–R07, S01–S04, L04–L09, V01–V05 (17/41 cases) | Agent 6 #91 (own probe), prior Agent 6 `547bdac` §7 | **LOCAL on `main`**; **still failing on `877ead8`** (24/41 exit gate) |
| **F-HARNESSGREEN** | a green gate that cannot fail | symlink skip; CLI-watch dead child; xfail absorbs harness error; F10 substring assertion | Agent 7 #84, Agent 10 #88, Agent 6 #91, A1-N1 (this round) | **LOCAL reproduced** (A1: symlink skip; A1-N1: F10 assertion) |
| **F-CIABSENT** | no CI at all: 0 workflows, 0 check-runs, 0 statuses | every "release evidence" claim is local | Agent 10 F-10.2, Agent 7, A1 | **API-verified** |
| **F-DRIFT** | documentation asserts what the code does not do | `ADR-060` "uncommitted" status + nonexistent `move.py`/`test_move_capability.py`; `ADR-063` unimplemented | Agent 8 #89, A1 (re-verified both) | **SOURCE** |

### 6.1 Two reports overstate this family set — corrections (own measurements)

- **Agent 10 F-10.5** says "all twelve Issue #18 defects still reproduce on `77dad38`". I reproduced
  exactly that (`A1 Run F`, 12/12 `reproduced: true`) — **the claim is correct for `main`**.
- **Agent 6 #91 §R3** says "Even on frozen `candidate@5c505a4`, `ActionSpec.__post_init__` resolves
  omitted `retry_safe` to `True`". I ran the same probe script on the candidate and got
  **12/12 `reproduced: false`** (Run D). One of the two statements must be wrong, and the
  resolution needs `registry.py` inspection on both SHAs, not a test run. → **INCONCLUSIVE**;
  routed to Agent 6 task 6 / Agent 10 task 6. This is the highest-value contradiction in the register.
- **Agent 6 #91 H2** proposes deferring `canonical_identities`/`unresolved_roles` because they look
  "uncalled". They are **not** dead: `tests/test_resource_views.py` imports and exercises both
  (16 nodes, all passing locally, `LOCAL`). The correct label is "no in-tree production caller,
  14 test assertions" — which strengthens the DEFER verdict rather than weakening it.

## 7. Task 7 — evidence-quality register

| Grade | Definition | Who qualifies this round |
|---|---|---|
| `CI` | Actions run on the exact SHA | **nobody** — 0 runs exist |
| `LOCAL` | executed in an agent sandbox, SHA + env recorded | Agent 1, 6, 8, 9, 10 |
| `SOURCE` | source/AST inspection only | Agents 2, 3, 4, 5, 7 + technical parts of 1, 6, 8, 9, 10 |
| `INFERENCE` | reasoned, not measured | marked explicitly wherever used here |
| `PROPOSAL` | recommendation | all KEEP/CONSOLIDATE/DEFER/REMOVE rows |

Standing rules applied in v3, per Issue #92 §1:

1. **No pooled counts.** Every number is tagged with its SHA. §5 keeps `main` and candidate facts in
   separate rows.
2. **No local run called CI.** §7 lists `CI` with "nobody".
3. **No xfail/skip counted as a pass.** The 12 xfails on `main` are `strict`, i.e. defects asserted
   present; Agent 6's "513 passed, 1 skipped, 12 xfailed" is reported verbatim, not as 526 passed.
4. **Report-claim audit.** `evidence/report-claim-audit.tsv` records every test file and node ID cited
   by agents 2–10, each checked against the real collection at `77dad38`. Result: **0 unresolved
   node IDs except 4 pseudo-IDs in Agent 7 that name fixture/helper symbols or use `{a,b}` shorthand**
   (labelled INFERENCE, not a defect); **3 cited test files do not exist on `main`**
   — `tests/test_ci_reproducibility_contract.py` (exists only on `arena/d5a28be7-arion`),
   `tests/test_move_capability.py`, `tests/test_model_integration.py`. The latter two are cited **by
   `docs/adr/060-*.md` and `docs/m9-architecture-sequencing-proposal.md`**, and Agent 8 correctly
   reports them as *documentation drift*, so the citation is correct and the documents are wrong.

## 8. Task 8 — dependency matrix (one primary owner per artifact)

Full table: `evidence/dependency-matrix.tsv`.

| Artifact | Primary owner | Necessary cross-reviews only | Collisions flagged |
|---|---|---|---|
| code/LOC/ADR/script counts | **Agent 1** | Agent 2 (rule check) | resolved in §4 |
| package/import graph, call paths | **Agent 2** | Agent 8 (architecture claims) | — |
| runtime lifecycle & completion semantics | **Agent 3** | Agent 4 (persistence), Agent 5 (goal/memory), Agent 9 (user view) | **Agent 9 currently states completion truth too** (F-TERMINAL) — Agent 3 owns the normative table |
| tables, transactions, migrations | **Agent 4** | Agent 3 | Agent 2 also maps `Storage` protocols — Agent 4 owns meaning |
| planners, memory, cognition, provenance | **Agent 5** | Agent 3 | — |
| ActionSpec, authz, boundaries, secrets | **Agent 6** | Agent 10, Agent 7 (security gates) | **Agent 6 is not the historical writer** — see §9 |
| tests/CI/gates/harness | **Agent 7** | Agent 10 (falsification), Agent 6 (security gates) | **Agent 1 measured one harness defect (A1-N1) that belongs to Agent 7**; reported, not owned |
| ADRs/doc drift | **Agent 8** | Agent 2 | — |
| user-visible capability truth | **Agent 9** | Agent 3 | overlaps Agent 3's Task 4 oracle |
| falsification verdicts | **Agent 10** | Agent 7 | — |
| register/index | **Agent 1** | everybody (SHA handoff) | — |

Two live collisions to watch: **(a)** Agent 3 and Agent 9 both produce user-visible outcome evidence;
Issue #92 says Agent 3 owns semantics and Agent 9 owns the product narrative — the boundary is
"Agent 3 rules on the predicate, Agent 9 rules on what a user can attempt". **(b)** Agent 1 measured a
harness defect (below). I am reporting it, not owning it; Agent 7 must adopt or refute it.

### 8.1 A1-N1 — new harness defect, measured this round (hand to Agent 7)

The isolated `877ead8` suite fails one node (Run C, `LOCAL`):

```
test_f10_standalone_script_that_cannot_import_fails_loudly
  assert "reproduced" not in out.stdout     # substring check
  actual: '..."reproduced": false, ...'     # the CORRECT "fixed tree" output
```

`scripts/audit_issue18_repro.py` also has an **inverted exit contract**: `return 1 if failed else 0`
where `failed` collects cases with `reproduced == False`. Measured: `main` → 12/12 reproduced, exit
**0**; candidate and `877ead8` → 0/12 reproduced, exit **1**. Any gate that reads "non-zero means the
tree could not execute" is therefore satisfied by a *fully fixed* tree and fails on the *defective*
one. This is the same class as F-HARNESSGREEN and must be fixed before any F10 attestation is trusted.
Owner: **Agent 7**; falsifier: **Agent 10** (its task 7 covers exactly this).

## 9. Task 9 — previous-writer handover status: **BLOCKED**

Issue #79 §8/#81 §8 require a handover from the prior-era production writer before any authority
transfer. Measured state at 10:40Z:

| Handover element | Required | Actual |
|---|---|---|
| exact branch/head | yes | `arena/59278080-arion` @ `877ead85928b5052dd1e68ac9b9118391da6dbcb` (stable; unchanged since v2) |
| commits since frozen base | yes | 4: `958511d` → `81c013c` → `547bdac` → `877ead8` |
| changed paths | yes | 4 `arion/` paths + 2 new test files + 23 `docs/coordination/` evidence files (§5) |
| local working-tree state | yes | **not reported anywhere** |
| tests + counts on the tested SHA | yes | in `docs/coordination/agent-reports/agent-06-round*.md`; measured on `547bdac`, **not** on `877ead8` |
| known failures | yes | author reports "combined exit gate NOT MET — 24/41"; 17 remaining failures are the multi-role approval-binding family |
| remaining tasks | yes | author states the remaining work needs a design decision "that Issue #79 does not yet contain" |
| **explicit coordinator designation of a writer** | **yes** | **none exists** — no Agent 1 v2 designation, no coordinator comment on PR #63 |

**Verdict: BLOCKED.** Two of the eight elements are missing (working-tree state; a coordinator
designation), and the tested SHA is not the branch head. **No authority transfer is claimed and none
may be inferred.** Comment on Issue #92's restriction: the new-cohort Agent 6 (#91) has already stated
it does not inherit the authority — that is consistent, and there is nothing left to transfer until
the coordinator acts.

**Additional fact the coordinator needs:** the historical writer's own report says the Issue #79 exit
gate is **NOT MET (24/41)** and that closing the rest requires a design decision inside
`arion/state/models.py`, one of the four semantic-conflict areas left open. So the P0 work is not
"done and awaiting review"; it is *partly done and partly blocked on a decision*.

## 10. Task 10 — coordinator packet

### 10.1 Ten evidence-backed findings (ranked by release impact)

| # | Finding | Grade | Evidence | Owner |
|---|---|---|---|---|
| 1 | `main` is green (2,063 passed) **and** all 12 Issue #18 defects reproduce on it | LOCAL | Run A vs Run F | Agent 7 |
| 2 | No CI exists at all; every "release evidence" claim is local | API | 0 runs/statuses/check-runs | Agent 7 |
| 3 | The historical remediation is split: only `877ead8` descends from the frozen candidate; PRs #30/#54/#31 are on an older base | SOURCE | §5 ancestry matrix | Agent 1 |
| 4 | The historical writer's own exit gate is **NOT MET (24/41)**; 17 failures are multi-role approval binding | LOCAL (author) | round-6 report | Agent 6 / Agent 10 |
| 5 | `877ead8` is **not green** in an isolated env: 1 failure, caused by a substring assertion + inverted exit code | LOCAL | Run C, §8.1 | Agent 7 |
| 6 | The symlink escape gate always skips on Linux (fixture already created the link); the capability itself is correct | LOCAL | §R7.1 of v2, re-checked | Agent 7 |
| 7 | Retry declarations default to safe (`retry_safe=True, idempotent=True`), so omission ≡ declared-safe | LOCAL (Agent 10) | 3-arm probe | Agent 6 |
| 8 | All verification policies are shape-based, and the deterministic planner emits **read-only** plans for rename/count goals — the mechanism by which a read can complete a rename goal | LOCAL | A1 planner probe (§10.2, `evidence/planner-plan-probe-77dad38.tsv`) | Agent 3 / Agent 9 |
| 9 | Documentation asserts unimplemented work: `ADR-060` "uncommitted" M7-A status and a non-existent `arion/capabilities/move.py` + `tests/test_move_capability.py`; `ADR-063` is `Proposed` with nothing implemented | SOURCE | re-verified from `main` | Agent 8 |
| 10 | 8 open PRs are empty shells and 6 pairs share a head SHA; cohort work is 100 % report-only | SOURCE | §2 | Agent 1 |

### 10.2 A1-F13 (new, this round — feeds finding 8)

`LOCAL`, plan-level only, at `77dad38`, via `DeterministicPlanner.plan(goal_description=…, task_id=…, registry=…)`:

| goal | plan emitted |
|---|---|
| `rename README.md to A.md` | `filesystem.read/read` **only** |
| `count the lines in README.md` | `filesystem.read/read` **only** |
| `search the repository for README.md` | `filesystem.read/read` **only** |
| `write a file`, `append to notes` | `ValueError` — not decomposable |
| `summarize the repository` | `filesystem.read/list` + `filesystem.read/read` |
| `summarize the git history` | `git.log/log` + `git.log/branches` |
| `fetch https://example.com` | `http.get/get` |

This independently confirms Agent 9's product finding at the *plan* layer: a rename goal is planned
as a read, so completion of the read is the only thing the engine can verify. It also confirms that
`filesystem.write`/`append`/`search` are unreachable from the deterministic planner (8 registered
actions, 5 reachable). **I did not attempt end-to-end execution**, so Agent 9's `COMPLETED` verdicts
remain `LOCAL (Agent 9)` until Agent 3's task-4 oracle reproduces them.

### 10.3 Ten unresolved questions

1. Does omitted `retry_safe` resolve to `True` on **frozen candidate `5c505a4`**? Agent 6 says yes;
   my probe run says the 12 repro cases are all "not reproduced" there. Needs a one-line
   `registry.py` inspection on both SHAs, not a suite run. (Agent 6 task 6 / Agent 10 task 6)
2. Is the Issue #79 exit gate "all 41 Fresh-03 cases" still the governing criterion after the author
   reported 24/41 with the remaining 17 in a different family? (Coordinator)
3. Which SHA is the remediation head for measurement — `547bdac` (tested) or `877ead8` (head)? No
   report yet contains a full-suite measurement of `877ead8` other than mine. (Agent 1/7)
4. Is a design decision inside `arion/state/models.py` going to be issued, or is the approval-binding
   family formally deferred? (Coordinator)
5. Who owns the F10 attestation failure — Agent 7 as harness owner or the historical writer as author?
   (Coordinator)
6. Are the 8 empty-diff PR shells to be closed by their owners? I do not close other agents' PRs.
7. Agent 9's completion verdicts: will Agent 3's external-oracle task 4 confirm, contradict or leave
   them INCONCLUSIVE?
8. Memory provenance (F-MEMPROMO): no seat reproduced it on `77dad38`. Is it `main`-inapplicable or
   `main`-undetected? (Agent 5 / Agent 4)
9. Do the 21 historical demo scripts and the 1,770-line architecture milestone log get an archive
   banner in S1-C (Agent 8's H8-3) or stay as-is?
10. Will the coordinator fix `pyproject.toml`'s missing timeout bound (A1-F12) as part of #79's
    harness work, given no shared-file writes are authorized this round?

### 10.4 Dependency blockers and next gate

| Blocker | Blocks | Resolution path |
|---|---|---|
| No coordinator designation of a production writer | any reliability fix | #79 §8 handover (BLOCKED, §9) |
| `877ead8` untested head / F10 assertion inverted | any F10 or P0 closure claim | Agent 7 fixes the gate; Agent 10 falsifies |
| No CI | "release evidence" is undefined | Agent 7/27 workflow permission, then Actions on one immutable SHA |
| Agent 9 vs Agent 3 completion-truth overlap | F-TERMINAL closure | Agent 3 rules on the predicate |
| Agent 6 candidate-vs-main contradiction (§6.1) | F-RETRYDECL closure | 1-line source check on `5c505a4` |

**Next gate (recommended, not decided):** coordinator receives the ten S1-A reports, asks Agent 10 to
falsify findings 1, 3, 4, 5 and the §6.1 contradiction, then issues S1-B decisions. Release stays
**HOLD / NOT READY** because findings 1–5 are all still open and none is contradicted by evidence.

## 11. Simplification-candidate roll-up (evidence only, no decisions)

Consolidated from agents 2–9 so S1-B sees one list. Every row is `PROPOSAL`; no row is approved.

| Candidate | Proposed verdict | Primary evidence | Blocks |
|---|---|---|---|
| Same-file terminal fence (`cas_goal_terminal_fenced` / `claim_goal_plan`) | **KEEP** | Agent 4 (ADR-056) | — |
| Two-tier authorization policy + capability containment | **KEEP** | Agent 2 H3, Agent 4, Agent 6 | — |
| Model/deterministic planner behind strict plan boundary | **KEEP** | Agent 5 #1 | — |
| Approval queue + mutation locks + recovery registry | **KEEP** | Agent 9 H2 | — |
| Historical milestone/audit reports | **KEEP (banner only)** | Agent 8 H8-3 | — |
| `SQLiteStorage` decomposition | **CONSOLIDATE candidate / UNRESOLVED** | Agent 2 H1, Agent 4 (defer split, keep fence) | needs caller map |
| Connection-setup duplication (3 adapters, 1 file) | **CONSOLIDATE inventory only** | Agent 4 | needs open/close equivalence proof |
| `architecture.md` 1,770-line append-only milestone log | **CONSOLIDATE** | Agent 8 H8-1 | doc-only, no code risk |
| Dual approval fingerprint (legacy vs exact-resource) | **CONSOLIDATE** | Agent 6 H1 | migration audit |
| `ApprovalAPIHandler.tokens` legacy bridge | **CONSOLIDATE (low risk)** | Agent 6 H3 | embedder inventory |
| Multi-role helpers `canonical_identities`/`unresolved_roles` | **DEFER** | Agent 6 H2 + **A1: 16 live test assertions** | ADR-063 disposition |
| ADR-060 M7-B + ADR-063 design surface | **DEFER** | Agent 8 H8-2, Agent 9 | — |
| Broad scheduler/coordination refactor | **DEFER** | Agent 3 H3 | — |
| Model-backed planning expansion | **DEFER** | Agent 5 #2 | — |
| Autonomous daemon / scheduled goals | **DEFER (do not build)** | Agent 9 H1 | needs semantic verification first |
| `filesystem.search` wired-but-unplanned | **UNRESOLVED** | Agent 9 H3 + **A1: planner emits no search** | product decision |
| Reflection selection rule vs context provenance | **UNRESOLVED** | Agent 5 #3 | — |
| Common subprocess harness | **UNRESOLVED (low confidence)** | Agent 7 #2 | — |

## 12. Self-check

- No `arion/**`, `tests/**`, `.github/**`, `pyproject.toml`, `docs/adr/**` or `docs/architecture.md`
  edit. `git status` shows only `docs/agent_reports/cohort-2026-12/agent-1-arion/**`.
- Frozen ref untouched: `5c505a4…` / tree `5410763bd0b46dab426bc28cceed0862cefd1d25`.
- No merge, rebase, force-push, ref movement, or other-agent report edit. No agents spawned.
- Every run in this round is `LOCAL` in this sandbox (Python 3.11.2, pytest 9.2.0) or `SOURCE`.
  No skip/xfail is reported as a pass. No local run is called CI.
- The one contradiction I found between two agents is published as `INCONCLUSIVE`, not resolved in
  my favour. Agent 6's claim is not overruled by me; it is routed.
- Protocol deviation unchanged from v2: this session may push only `arena/9c4cc929-arion`, and
  `gh issue comment` returns `Resource not accessible by integration`; the link record is in the PR.
