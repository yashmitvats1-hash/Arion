# Agent 10 — S1-A adversarial falsification report (Issue #92, ten fixed tasks)

- **Role:** Agent 10 — Independent red-team & synthesis challenger.
- **Phase:** S1-A (read-only evidence). No production code, test, CI, ADR, schema or frozen-ref edit.
- **Source SHA examined:** `77dad38ed05e4992a471f86c205a626e96ab81a0` (`main`), plus explicitly named
  comparison refs: frozen candidate `5c505a413de867d485a53ad8d66da5bd097cb9c2` and PR #62 head
  `877ead85928b5052dd1e68ac9b9118391da6dbcb`. **No evidence is pooled across those SHAs**; every
  row below names its own.
- **Report type:** local execution + source inspection. `main` has no `.github/`, so nothing in this
  report is CI.
- **Submission:** this file plus `evidence/s1a_*` on the pinned session branch
  `arena/160af830-arion`, PR #88 (open, unmerged). Issue comments remain unavailable to this
  session (`Resource not accessible by integration`), so the link record lives on PR #88.
- **Environment:** Linux x86_64 container, Python 3.11.2, pytest 9.2.0 installed outside the tree,
  no `ARION_*` variables, no network, no provider credentials, synthetic transports only.

## 0. Status of the ten fixed tasks

| # | Task | Status | Where |
|---|---|---|---|
| 1 | Two new goal/action mismatch cases + genuine-success control | **PASS** (2/2 mismatches = false success; control postcondition true) | §1, N-01 |
| 2 | Symlink false-skip + deliberately vulnerable control | **PASS** (skip reproduced; vulnerable control fails the intended assertion) | §2, N-07 |
| 3 | CLI-watch never-starts / early-exit false green with markers | **PASS** (2 non-functional children pass the shipped assertion) | §3, N-07 |
| 4 | Xfail wrapper: harness exception vs assertion failure vs skip vs fix | **PASS** (A/B indistinguishable; C skip; D xpass-fail) | §4, N-07 |
| 5 | Arbitrary query name / fragment / userinfo / wrapped errors into durable sinks | **PASS** (6 presentation sinks leak; userinfo arm clean; new crash path found) | §5, N-08, N-02 |
| 6 | Omitted / unknown / malformed retry declarations on mid-run and recovery paths | **PASS** (omission ⇒ 2 effects, 0 recovery; non-bool accepted on main) | §6, N-03, N-04 |
| 7 | `audit_issue18_repro.py` exit-code semantics on defective and fixed trees | **PASS** (exit 0 on defective tree; exit 1 on fixed copy *and* on crash — ambiguous) | §7, N-05 |
| 8 | PR #62 retry metadata vs `main` and frozen candidate at exact heads | **PASS** (provenance corrected; improvements and residuals separated) | §8, N-09 |
| 9 | Challenge the top three simplification proposals (Agents 2–9) | **PASS** (1 counterexample, 1 no-counterexample + residual risk, 1 counterexample) | §9, N-10 |
| 10 | Red-team verdict packet | **PASS** | §10 |

Nothing was blocked. All ten tasks are report-only.

## 1. Task 1 — new goal/action mismatch cases (`main`)

Agent 9's J3/J4 both degrade to `filesystem.read` when the verb is unknown, so a reader can dismiss
them as "unknown verb" cases. The two cases here are different: a well-formed, authorized action is
executed on a real resource, and only the **binding to the goal** is wrong.

| Case | Goal text | Plan executed | Arion | External oracle | Verdict |
|---|---|---|---|---|---|
| N1 | "read the contents of config.json" | `filesystem.read` on **notes.txt** | goal `completed`, task `completed`, step `succeeded` | config.json never opened; oracle compares the two files | **false success** |
| N2 | "append the line ALPHA to journal.txt" | `filesystem.append` with content **BETA** | goal `completed`, task `completed`, step `succeeded` | journal.txt = `BASE\nBETA\n`; ALPHA absent | **false success** |
| C | "append the line ALPHA to journal.txt" | `filesystem.append` with content **ALPHA** | goal `completed` | journal.txt = `BASE\nALPHA\n` | **genuine success (control)** |

Evidence `evidence/s1a_probe_goal_action_mismatch.out.json`. Method note: the goal object returned
by `submit_goal` is a snapshot; the probe re-reads the durable goal before recording status — reading
the stale object would have understated what the user is shown (the first draft of the probe did
exactly that and was corrected; the corrected run is what is published).

**N-01 (new, CONFIRMED).** Completion is decided by plan shape, step status and shape-only
verification (`non_empty` / `schema_keys` / `write_verified` / `append_verified`). Nothing compares
the executed `(capability, action, resource, params)` with the goal. A plan that binds the wrong
file or the wrong payload is reported `COMPLETED` with the user's postcondition unmet.
*Invariant at risk:* completion truth. *Status:* PASS (defect reproduced with control).

## 2. Task 2 — symlink false skip, with a vulnerable control

| Arm | Setup | Shipped verdict |
|---|---|---|
| shipped gate | `tests/conftest.py:68` already created `escape.txt`; the test's own `symlink_to` raises `FileExistsError` (an `OSError`) | **SKIPPED** ("symlinks not supported on this platform") |
| intended assertion vs deliberately vulnerable capability (no containment, follows the link) | — | **FAIL (escaped the sandbox)** |
| intended assertion vs shipped capability | — | **PASS (containment raised)** |

So the gate is meaningful (it would catch a containment regression) and vacuous (it never runs on
Linux). Evidence `evidence/s1a_probe_harness_gates.out.json`; the same skip appears in the full
suite: `SKIPPED [1] tests/test_capabilities.py:53` (2077-node run, §11).

## 3. Task 3 — CLI-watch false green with explicit markers

Each child was started, then an event carrying a unique marker (`marker-<label>-sw-1`) was appended
**after** startup; the marker must appear on the child's stdout for the child to count as functional.
The shipped invariant ("registry unchanged") is measured after that write.

| Child | returncode | marker seen | functional | shipped verdict | correct verdict | false green |
|---|---:|---|---|---|---|---|
| A real CLI | −15 (terminated) | yes | yes | PASS | PASS | no |
| B exits immediately (`sys.exit(7)`) | 7 | no | no | **PASS** | **FAIL** | **yes** |
| C module does not import | 1 | no (`No module named …`) | no | **PASS** | **FAIL** | **yes** |

**N-07 (CONFIRMED).** `test_watch_follow_is_read_only` asserts only "nothing changed", which a dead
child satisfies trivially; it discards stdout and sends stderr to `DEVNULL`, so a never-starting
child is indistinguishable from a working one.

## 4. Task 4 — the strict-xfail wrapper, four arms

Same marker the shipped Issue #18 gates use (`strict=True`), four bodies:

| Arm | Body | pytest verdict | Distinguishable from a live defect? |
|---|---|---|---|
| A genuine defect | probe reproduces → assertion fails | **XFAIL** | — (baseline) |
| B harness exception | probe raises `TypeError` | **XFAIL** | **no** |
| C skip | `pytest.skip(...)` | **SKIPPED** | yes |
| D genuine fix | body passes | **XPASS(strict) → FAILED** | yes |

`3 passed, 0 failed` is impossible to state for this file: the run is `xxsF` with one failure by
design (arm D). Evidence `evidence/s1a_xfail_arms.out.txt`.

**Interpretation.** The wrapper protects the "defect fixed" edge and the "cannot run" edge but not
the "harness broke" edge: a broken probe is counted as an expected failure, which is exactly the
number the cohort quotes as "12 defects acknowledged". Arm B must therefore be excluded by an
independent assertion (e.g. the probe's own preconditions), not by the marker.

## 5. Task 5 — URL material through every durable sink (`main`)

Six arms, synthetic markers, full scan of all TEXT-affinity columns of all tables in the task DB.

| Arm | Refusal / outcome | Presentation sinks reached | Exact-authority sinks |
|---|---|---|---|
| L1 transport `OSError` embedding the URL | task failed | `audit_events.detail`, `scheduler_work.error`, `scheduler_events.reason`, `scheduler_events.detail`, `episodic_memories.failures`, `reflections.what_failed` | tasks/checkpoints/goal_plans |
| L2 redirect refusal embedding an off-policy target | task failed | same six | same three |
| L3 HTTP 200 control | goal completed | **none** (observation shows `?[query omitted]#[fragment omitted]`) | tasks/checkpoints/goal_plans |
| L4 URL with userinfo | policy DENY, no echo of credentials | **none** | tasks/checkpoints/goal_plans |
| L5 malformed port (`:99999`) | **`ValueError` escapes `run_goal`** | none | tasks/checkpoints/goal_plans |
| L6 wrapped `CapabilityError` (cause chain) | task failed | same six | same three |

Findings:

- **N-08 (CONFIRMED, extends my onboarding F-10.3).** Arbitrary query names (`receipt`) and fragments
  reach six presentation sinks on every refusal path, including a wrapped/re-raised
  `CapabilityError`. The success control shows the observation-level redaction is correct, which is
  why the failure is specifically the *error text* path (`sanitize_error_text` keyword regexes).
  L4 is an important positive result: the credential refusal does **not** echo userinfo, and no
  presentation sink receives it.
- **N-02 (NEW, CONFIRMED).** `UrlBoundary.allows` → `_origin_of` wraps only `urlsplit`, not
  `parts.port`; a URL whose port is out of range raises `ValueError: Port out of range 0-65535` out
  of the **policy decision**, up through `run_goal`, leaving the durable task at `planned` and the
  goal `active`. No capability executes (fail-closed in effect) but the operator gets a crash and a
  stranded, non-terminal record with no blocker explaining why. Not a credential leak; a
  reliability/terminal-state defect in the authorization path, and a new counterexample to "policy
  decisions always return a decision".

## 6. Task 6 — retry declarations on mid-run and recovery paths (`main`)

External effect counter = invocations of a synthetic mutating capability; recovery counter =
`storage.list_recoveries()` after the run.

| Arm | Declaration | Mid-run error | Verification | Effects | Recovery records | Goal |
|---|---|---|---:|---:|---:|---|
| A | omitted | yes | passes | **2** | **0** | completed |
| B | `retry_safe=False` | yes | passes | 1 | 1 | blocked |
| C | `retry_safe=True` | yes | passes | 2 | 0 | completed |
| D | omitted | no | never satisfied | **2** | **0** | **active** |
| E | `retry_safe=False` | no | never satisfied | 1 | 1 | blocked |
| F | `retry_safe="yes"` (truthy string) | yes | passes | **2** | 0 | completed |
| G | `retry_safe=None` (falsy) | yes | passes | 1 | 1 | blocked |
| H | `retry_safe=1` (truthy int) | yes | passes | **2** | 0 | completed |

- **N-03 (CONFIRMED).** `validate_capability_declaration` checks `name`, `description`, `execute`,
  `actions` and `required_scope` shape but **never that `retry_safe`/`idempotent` are booleans**;
  the engine reads them by truthiness. `"yes"` and `1` are accepted at registration and treated as
  safe declarations (2 effects, 0 recovery records). Unknown ≠ declared, but main cannot tell.
- **N-04 (CONFIRMED).** The recovery path is weaker than the mid-run path: a mutation whose
  verification never passes is retried (2 external effects) and then ends with **0 recovery records
  and a goal that is neither terminal nor blocked** (`active`). E (declared unsafe) does produce the
  recovery fence, so the fence exists and is simply not reached when the declaration is omitted.
- N-03/N-04 are the same root family as the roster's "permissive retry metadata", but measured at
  `main` with an external counter and with the declared-safe/declared-unsafe controls the roster asks
  for.

## 7. Task 7 — `audit_issue18_repro.py` exit-code semantics

Source (unchanged): `main` returns `1 if failed else 0`, where `failed` collects cases whose
`reproduced` is false.

| Arm | Tree | Cases printed | `reproduced: true` | Exit |
|---|---|---:|---:|---:|
| A defective | `main @ 77dad38` | 12 | 12 | **0** |
| B one defect "fixed" | disposable copy (`git archive`), `http.get` refuses `status >= 400` | 3 | 3, then traceback | **1** |
| C environment failure | `--workdir /proc/…` (unwritable) | 0 | 0, traceback | **1** |

**N-05 (CONFIRMED).** The exit code is the **inverse** of a release gate (0 = all twelve defects
present) and is **ambiguous in the failure direction**: a "fixed" tree and a broken harness both
return 1. Worse, arm B shows the harness *aborts* when a defect is repaired — `http_500` does
`task.steps[0].result["status"]` and `result` is `None` once the capability raises — so a partially
fixed tree yields three lines of evidence and a traceback. Any S1-D revalidation that consumes this
script must read per-case JSON and treat a traceback as "no evidence", never as "fixed". The script
was not edited.

## 8. Task 8 — PR #62 retry metadata vs `main` and the frozen candidate

Provenance markers, read from the three exact blobs (`evidence/s1a_task8_compare_heads.out.json`):

| Marker | `main` 77dad38 | candidate 5c505a4 | PR #62 877ead8 |
|---|---|---|---|
| `UNDECLARED` sentinel in `registry.py` | no | **yes** | yes |
| `retry_safe_declared` flag | no | **yes** | yes |
| non-bool declaration refused at registration | no | **yes** | yes |
| `is_declared_retry_safe()` helper | no | no | **yes** |
| journal-before-dispatch (`_persist_mutation_intent`) | **no** | **yes** | yes |
| engine retry decision consults explicitness (`retry_ok`) | no | no | **yes** |
| raw `not spec.retry_safe` decision sites | 5 | 8 | **1** |

**N-09 (CONFIRMED — and it corrects a claim, including my own).**

- The declaration-tracking work (`UNDECLARED`, `*_declared`, bool validation) and the crash journal
  are **already in the frozen candidate**. My onboarding finding F-10.6 credited the sentinel to
  PR #62; that was wrong and is corrected here. Anything measured "PR #62 vs `main`" double-counts
  frozen-baseline work; the correct comparison is "PR #62 vs candidate".
- Genuinely new on PR #62: `is_declared_retry_safe()` (requires explicit `retry_safe=True` **and**
  `idempotent=True`), the centralized `retry_ok`, and the use of that predicate to gate the journal
  and the retry decisions.
- **Independent measurement on the PR head** (my task-6 probe run on a scratch export of
  `877ead8`, `evidence/s1a_task8_retry_probe_on_pr62_head.out.json`): arms A and D flip from
  2 effects/0 recovery records → **1 effect/1 recovery record, goal blocked**; arms F/G/H are
  **refused at registration** (`ActionDeclarationError`); arm B/E are unchanged (compatible).
  Local focused run on the same export: `tests/test_round5_retry_declaration_gates.py`
  **17/17 passed** and `tests/test_f11_closed_declaration_taxonomy.py` **70/70 passed** — i.e. the
  reported focused count reproduces, on that tree, not on `main`.
- **N-06 (INCONCLUSIVE, new):** on the PR head, arm C (explicitly declared retry-safe + idempotent,
  fails once then succeeds) ends `step failed` / `task failed` / **goal `active`**, with 2 effects
  applied, **0 recovery records**, no journal rows, and error text "outcome unverifiable: no
  authoritative evidence established the requested outcome". On `main` the same case completes. This
  may be intended attempt-correlated verification, but an applied effect with no recovery record and
  a non-terminal goal is a reconciliation gap. No shipped capability declares a retry-safe mutation,
  so the compatibility surface is synthetic; needs an explicit contract decision, not a code change
  by me.
- Residual: one raw `not spec.retry_safe` decision site remains on PR #62 (down from 5 on `main`,
  8 on the candidate). Reachability not demonstrated → INCONCLUSIVE (unchanged from my onboarding).

## 9. Task 9 — challenge to the top three simplification proposals

### 9.1 Agent 2 H1 — "decompose `SQLiteStorage` into cohesive domain stores" → **counterexample found**

Invariant at risk: **crash consistency of cross-domain writes**.

- `arion/state/store.py` contains **61** `BEGIN IMMEDIATE` transactions; parsing the blocks shows
  **16** of them touch **two or more tables**, e.g. line 1210/1259 `approval_requests` + `tasks`
  (atomic approval decision, ADR-038), 1364 `mutation_recoveries` + `tasks` (ADR-020/043),
  1573/2016 `mutation_lock_waiters` + `mutation_locks` (ADR-023), 2387 `scheduler_instances` +
  `scheduler_work` (ADR-042), 4152 `scheduler_goal_ceilings` + `scheduler_goal_reservations`.
- The proposed "cohesive domain" boundaries cut directly through those transactions: any split that
  gives each domain its own write path either duplicates the coordination or adds a commit between
  coupled writes.
- Guards that must stay green (local run, `main`): `test_atomic_approval.py`,
  `test_atomic_recovery_acknowledgement.py`, `test_atomic_scheduler_reclaim.py` → **25 passed**.

Conclusion: CONSOLIDATE is not disproven as a direction, but the proposal must be restated as
"one connection, one transaction manager, domain *facades*" — a physical split with independent
transactions is contradicted by 16 coupled transactions.

### 9.2 Agent 8 H8-1 — "replace `architecture.md`'s append-only log with a compact reference" → **no counterexample found, with a residual risk**

Invariant at risk: **attribution of quantitative claims**.

- I looked for a fact that exists *only* in the 1,770-line log. My candidate was the M9-B.3
  "two authorities, one word" narrative and the `2042 collected, 2040 passed` suite claim
  (`docs/architecture.md:1704`). Both are **duplicated**: the narrative in
  `docs/adr/ADR-062-capability-declaration-contract.md`, the numbers at ADR-062:286 and :438. So I
  could not produce a fact-loss counterexample for those items.
- Residual risk, evidence-backed: (a) **no test or tool references `docs/architecture.md`**
  (`grep` over `tests/*.py` returns nothing), so a rewrite has no automated guard; (b) the doc
  already carries a **stale** quantitative claim — 2042/2040/2/0 at line 1704 versus **2077/2063/2/12**
  measured on `main` in this session (§11) — which is precisely the kind of unattributed number a
  compaction can accidentally make look current. Compact only with a `measured at <SHA>` field per
  number, and do not treat the rewrite as validated without one.

### 9.3 Agent 3 H2 — "consolidate repeated terminal/outcome predicates" → **counterexample found**

Invariant at risk: **task-vs-goal terminal truth** (the open #79 item).

- The predicates named by Agent 3 all exist on `main`: `_terminal_goal_status` (engine:2066),
  `_task_matches_latest_plan` (2108), `_task_implements_latest_plan` (2125),
  `_reconcile_superseded_coordination` (2209), `_complete_task_shared` (3638). They are not cosmetic
  duplicates: each answers a *different* question about which row is authoritative.
- Counterexample (independent oracle, `main`): the Issue #18 `memory_skip` case ends with
  `task_statuses = ["failed", "completed"]` for **one** goal while the goal reports `completed` and
  zero capability executions (`evidence/issue18_repro_on_77dad38.out.json`). Two durable rows
  disagree today. Consolidating the predicates *before* the authority decision lands would make the
  disagreement invisible instead of resolving it — and could flip the user-visible verdict in either
  direction. My task-6 arm D shows the same class: task `failed`, goal `active`, effect applied.
- Conclusion: sequence constraint — the authority table (Agent 3 + #79 P1) must precede the
  consolidation, and the consolidated predicate must be able to express "blocked", "failed" and
  "active-with-open-work" as distinct durable states, not as one boolean.

## 10. Task 10 — red-team verdict packet

### 10.1 Confirmed (I re-ran it on a pinned SHA, with controls)

| ID | Finding | SHA | Oracle | Control | Status |
|---|---|---|---|---|---|
| N-01 | Goal/action **binding** mismatch completes with postcondition unmet | 77dad38 | external file contents vs goal text | aligned plan completes correctly | **PASS (defect)** |
| N-02 | Out-of-range port ⇒ `ValueError` escapes `run_goal` from the policy path; task stranded `planned`, goal `active` | 77dad38 | exception + durable rows | valid URL arms deny/refuse normally | **PASS (defect)** |
| N-03 | Unknown/malformed retry declarations accepted at registration and treated as safe (2 effects) | 77dad38 | external effect counter | `retry_safe=False` ⇒ 1 effect + recovery | **PASS (defect)** |
| N-04 | Verification-failure retry of an undeclared mutation: 2 effects, 0 recovery records, goal non-terminal | 77dad38 | effect + recovery counters | declared-unsafe arm fences | **PASS (defect)** |
| N-05 | `audit_issue18_repro.py` exit 0 = all defects present; exit 1 = fixed **or** crashed; probe aborts on a repaired defect | 77dad38 + disposable copy | exit code + per-case JSON | environment-failure arm returns the same code | **PASS (ambiguity)** |
| N-07 | Three gates cannot fail: symlink skip (vulnerable control fails the intended assertion), CLI-watch (2 dead children pass), xfail arm B | 77dad38 | child markers / assertion outcome | functional child and working capability pass | **PASS (defect)** |
| N-08 | Arbitrary query names, fragments and wrapped `CapabilityError` reach 6 presentation sinks; userinfo refusal is clean; success path leaks only into exact-authority columns | 77dad38 | full-column DB scan | L3 success + L4 userinfo | **PASS (defect, scoped)** |
| — | All 12 Issue #18 defects still reproduce; suite green on 12 strict xfails | 77dad38 | `audit_issue18_repro.py` | `audit_issue18_controls.py` all rejected | **PASS (defect)** |
| N-09 | Candidate already contains declaration tracking + journal; PR #62 adds the helper/centralization; measured improvement 2→1 effects and 1→0 recovery on the PR head | 5c505a4 / 877ead8 | my probe + focused tests 17/17 | arms B/E unchanged | **PASS (improvement, provenance corrected)** |

### 10.2 Reported, not re-run by me (do not cite as verified)

Agent 21's 108-item terminal-state matrix (39 failed); Agent 30's A16/A17/A08/A10 oracles; Fresh-08
and Agent 24 memory-provenance findings; Agent 4's migration-concurrency hypothesis; Agent 5's
reflection-relevance hypothesis; Agent 2's 5/1900 flake and its last-writer-wins diagnosis; Agent 1
vs Agent 2 metric reconciliation; Agent 7's gate inventory and Agent 8's ADR-status matrix. Each is
plausible and none is contradicted here — they are simply outside what this seat re-ran.

### 10.3 Corrected / contradicted

| Claim | Correction | Basis |
|---|---|---|
| "PR #62 introduces retry-declaration tracking and crash journaling" | Contradicted: both are in the frozen candidate `5c505a4`; PR #62 adds `is_declared_retry_safe` + `retry_ok` + bool validation on top | blob comparison, §8 |
| My own onboarding F-10.6 credited `UNDECLARED` to PR #62 | Withdrawn and corrected | §8 |
| "The suite is green" used as evidence the gates execute | Contradicted: 1 permanent false skip + 2 vacuous/absorbing gates, with controls | §2–4, §11 |
| "Exit 1 from the audit harness means the defect is fixed" | Contradicted: exit 1 also covers harness crash and environment failure; the harness aborts on a repair | §7 |

### 10.4 Inconclusive

- Reachability of the last raw `spec.retry_safe` decision site on PR #62 (1 remaining; crash-window
  counterexample required).
- N-06: explicit retry-safe mutation ends non-terminal with no recovery record on PR #62 — intended
  in-doubt semantics or regression? Needs a written contract, not a probe.
- Repeatability: 2/2 local full-suite runs green on `77dad38`; the documented
  `test_crash_mid_flight_restart_resumes_without_duplicate` flake did not reproduce. Not closed.
- Whether any `blocked`/`failed` distinction survives a consolidated terminal predicate (design).

## 11. Full local suite on `main` (this session)

`PYTHONPATH=. python -m pytest -p no:cacheprovider -q --junit-xml=/tmp/junit-s1a.xml`
→ **2077 collected, 2063 passed, 0 failed, 0 errors, 2 skipped, 12 xfailed, 0 xpassed, exit 0,
202.36 s.** Skips: live-provider smoke test and the false symlink skip. The 12 xfails are the open
Issue #18 defects, not passes. This is a **local** run: `main` has 0 commit statuses, 0 check-runs
and 0 Actions runs, and no `.github/` directory. Evidence `evidence/s1a_full_suite_77dad38.txt`.

## 12. Boundaries, dependencies and self-check

- No edits to `arion/**`, `tests/**`, `.github/**`, `pyproject.toml`, `docs/adr/**`,
  `docs/architecture.md`; no merges, rebases, deployments or releases; frozen refs not moved.
  The one disposable "fixed tree" (task 7, arm B) is a `git archive` export under `/tmp`, never the
  repository, and the shipped script was not modified.
- Working tree at submission: only `docs/agent_reports/cohort-2026-12/agent-10-redteam/**` added.
- Handoffs I still need: Agent 3 (authority table before predicate consolidation), Agent 4 (which
  multi-table transactions are load-bearing), Agent 7 (gate-injection acceptance for the repaired
  gates), Agent 6 (sink classification for URL material), Agent 1 (register entry for N-01…N-09),
  Agent 8 (`measured at <SHA>` field for doc claims), Agent 9 (whether N-01/N-02 appear in user
  workflows beyond the programmatic path).
- No secrets, personal data or live network were used; every URL, credential and marker in the
  evidence is synthetic (`RTQUERY*`, `RTPASSWORD4`, `marker-*`).
