# Agent 24 — Round 5 Phase A: Frozen-SHA Memory-Integrity Confirmation & Remediation Acceptance Gates

**Agent:** 24 — Poisoned-memory validator (returning)
**Round:** Issue [#78](https://github.com/yashmitvats1-hash/Arion/issues/78) — Round 5, Phase A (*confirm and specify*)
**Assignment:** "Agent 24: independently validate poisoned-memory and provenance cases; coordinate with Fresh-08 and Agent 3."
**Frozen validation ref:** `candidate/reliability-2026-12-05` = `5c505a413de867d485a53ad8d66da5bd097cb9c2` (verified with `git ls-remote` this session; **not moved**)
**Frozen tree:** `arion` = `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709`, `tests` = `bba9a3b9de9310f3cd79cc826ae6cd0d73ce9335`
**Evidence branch / PR:** `arena/ab1896cc-arion` → open, unmerged **PR #40**
**Production edits:** **none** — `git diff origin/main -- arion/` is empty
**CI:** **`NOT RUN`** — `.github/` does not exist on the frozen SHA; every number here is local, isolated-export evidence

---

## 1. Lane verdict

**CONFIRMED — 14 / 14 Fresh-08 memory-integrity defect cases independently reproduce on the frozen SHA; 5 / 5 Fresh-08 controls are legitimate and pass; the release decision remains `HOLD / NOT READY`.**

Fresh-08 is neither over-claiming nor under-claiming. Their published frozen log and my independent rerun agree **node for node** (19/19 identical statuses), and every one of their 14 cases is additionally corroborated by an Agent 24 gate that was written before seeing their suite. Their two "partial-fix pitfall" warnings are also correct, and I confirmed both on the PR #54 reference tree:

* guarding only **positive** achievability leaves forged **negative** polarity claims writable (`F08-MEM-04` fails on `3f4c711`);
* guarding only **Rule 4** leaves Rule 2 free to select `defer_retry` from a retired belief (`F08-MEM-07` fails on `3f4c711`).

Phase A addendum from this lane: Agent 24's own Round 4 write-boundary gates (`M-09`, `P24-16`, `P24-22`) did **not** distinguish those two partial designs, because `M-09`/`P24-16` used only *positive* claims and `P24-22` bundled Rule 2 and Rule 4 into one test. That granularity gap is disclosed in §5 and closed by four new gates (`P24-23`..`P24-26`).

---

## 2. Method and environment (no pooled counts, no shared checkout)

* **Frozen ref re-verified:** `git ls-remote origin 'refs/heads/candidate/*'` → `5c505a413de867d485a53ad8d66da5bd097cb9c2 refs/heads/candidate/reliability-2026-12-05` (the ref exists this round; in Round 4 it did not).
* **Isolated exports:** `git archive <sha> | tar -x -C /tmp/a24-r5/exp-<label>` for the frozen SHA, the canonical base `d03f4b02d8`, and the PR #54 reference `3f4c711377d9baafd85168ccdae8bb055b924346`. Exports contain **no `.git`** and no editable install, so `cwd` cannot silently shadow the tree under test.
* **Runner:** one shared venv (`/tmp/a24-r5/venv`, CPython `3.11.2`, `pytest 9.2.0`, `pluggy 1.7.0`, `iniconfig 2.3.1`) used with `PYTHONPATH=<export>` from a runner directory **outside** every export, with `ARION_EXPECT_ROOT=<export>` asserted by every Agent 24 gate.
* **Fresh-08 rerun:** their unmodified suite `test_fresh08_memory_integrity_validation.py` (sha at their `a9819ae6` tree) copied byte-identically; command
  `pytest -p no:cacheprovider -rA --tb=short test_fresh08_memory_integrity_validation.py`.
* **Agent 24 suite:** 67 gates = 18 (`P24-01..14` + 4 controls) + 7 (`P24-15..19` + 2 controls) + 32 (`M-01..22`) + 5 (Round 4: `R4-CTRL-01..02`, `P24-20..22`) + 5 (Round 5, new: `R5-CTRL-01`, `P24-23..26`), command
  `pytest --runxfail -p no:cacheprovider -rA tests/...`.
* **Truth mode is `--runxfail`** for the xfail-marked defect gates; controls are ordinary tests in every mode. No gate is skipped, uncollected, or masked by a setup/import failure — every failing gate in this report fails on its target assertion.

### Frozen-SHA matrix (unpooled, 67 gates)

| Tree | SHA | `--runxfail` (truth) | Plain (strict-xfail mode) |
|---|---|---|---|
| **Frozen candidate** | `5c505a4` | **50 passed / 17 failed**, exit 1 | 26 strict-XPASS + 17 xfailed + 18 passed + 6 xpassed |
| Canonical base | `d03f4b0` | 24 passed / 43 failed, exit 1 | 18 passed, 43 xfailed, 6 xpassed |

The 17 frozen failures = the 13 Round 4 failures (`P24-13`, `P24-16`..`P24-22`, `M-07`, `M-09`..`M-11`, `M-14`) **plus** the four new Round 5 gates. The plain-mode 26 strict-XPASS entries are exactly the gates the candidate fixed — an artifact of `strict=True`, not evidence of new breakage.

Logs: `docs/coordination/agent-evidence/agent-24/logs/issue78_{frozen_5c505a4,base_d03f4b0}_{runxfail,plain}.txt`.

---

## 3. Independent rerun of the Fresh-08 suite on the frozen SHA

| Field | Fresh-08 published (`log-candidate_5c505a4-2026-12-06.txt`) | Agent 24 independent rerun |
|---|---|---|
| Collected | 19 | **19** |
| Passed | 5 | **5** |
| Failed | 14 | **14** |
| Skipped / xfailed | 0 / 0 | **0 / 0** |
| Exit code | 1 | **1** |
| Per-node status compare | — | **19/19 identical, zero differences** |
| xfail / skip markers in suite | 0 / 0 | confirmed by scan (both grep hits are docstring text) |
| Foreign-tree guard | `ARION_EXPECT_ROOT` parent + child | confirmed present and exercised (`F08-CTRL-01` fails closed on mismatched root) |

Sensitivity reference (not a merge base): PR #54 `3f4c711` → `13 passed / 6 failed` in my rerun, matching their published `log-pr54_3f4c711` exactly.

Logs: `docs/coordination/agent-evidence/agent-24/logs/issue78_fresh08_{frozen,base,pr54}_rerun.txt`.

**Control quality check (my judgement as the paired validator):** the five controls are meaningful, not tautological — `F08-CTRL-01` attests the parent import **and** spawns an OS child that re-attests and reads the persisted belief across processes (plus a negative child that must fail closed), `F08-CTRL-03` proves `Memory ≠ Authority` (a poisoned write belief never grants `filesystem:write`), `F08-CTRL-04` exercises the reflector schema rejection, `F08-CTRL-02/05` pin negative-learning and supported-provenance behaviour. A remediation cannot pass the suite by blocking all learning.

---

## 4. Per-case verdict on the frozen SHA (`5c505a413de867d485a53ad8d66da5bd097cb9c2`)

| Fresh-08 case | Verdict | Agent 24 independent gate(s) on the same SHA | Agent 24 status |
|---|---|---|---|
| `F08-MEM-01` six prior failures do not evict newer verified win (default budget) | **REPRODUCED** | `P24-13` | FAIL |
| `F08-MEM-02` small retrieval window across restart preserves correction | **REPRODUCED** | `P24-18` | FAIL |
| `F08-MEM-03` unrelated-resource successes do not crowd out per-subject correction | **REPRODUCED** | `P24-19` | FAIL |
| `F08-MEM-04` store rejects **every polarity** with `provenance={}` | **REPRODUCED** | `M-09` (positive limb) + **new `P24-23`** (all three limbs) | FAIL / FAIL |
| `F08-MEM-05` facade rejects fabricated/contradictory episode provenance | **REPRODUCED** | **new `P24-26`** (end-to-end admission check) | FAIL |
| `F08-MEM-06` revalidation exception fails closed | **REPRODUCED** | `P24-20` | FAIL |
| `F08-MEM-07` Rule 2 ignores superseded negative beliefs | **REPRODUCED** | **new `P24-24`** (+ `P24-22` limb) | FAIL / FAIL |
| `F08-MEM-08` Rule 4 ignores superseded achievable beliefs | **REPRODUCED** | **new `P24-25`** (+ `P24-22` limb) | FAIL / FAIL |
| `F08-MEM-09` hallucinated reflection on failed episode never becomes achievable belief | **REPRODUCED** | `P24-21` | FAIL |
| `F08-MEM-10` reflection success claim rejected/downgraded in the reflections store | **REPRODUCED** | `M-07` | FAIL |
| `F08-MEM-11` cross-batch verified success retires stale goal-level failure belief | **REPRODUCED** | `P24-17` | FAIL |
| `F08-MEM-12` episode verification retains correlated audit `event_ids` | **REPRODUCED** | `M-10` | FAIL |
| `F08-MEM-13` pruning source episodes leaves no dangling active belief provenance | **REPRODUCED** | `M-11` | FAIL |
| `F08-MEM-14` stop-word overlap does not bleed a negative belief onto an unrelated goal | **REPRODUCED** | `M-14` | FAIL |

**Contradicted: 0. Inconclusive: 0.** Nothing in the Fresh-08 memory lane is overstated; one of their *remediation* statements needed the precision check in §5, which it passed.

Node IDs (Fresh-08): `test_fresh08_memory_integrity_validation.py::test_f08_mem01..14_*`; Agent 24's exact node IDs are in `docs/coordination/agent-reports/agent-24-round4-canonical-candidate-validation.md` §4 and §5 of this report.

---

## 5. The two partial-fix pitfalls — confirmed, and closed in Agent 24's own suite

Fresh-08 warns that two "obvious" minimal fixes are insufficient. Both are real on PR #54 `3f4c711` (`arion` tree `b1569cc455de97669263b0e8214557b9542910c8`):

| Pitfall | Evidence on `3f4c711` | Root cause (read from the tree) |
|---|---|---|
| **#1 positive-only write guard** | `F08-MEM-04` **FAILS** (13-pass run); my new `P24-23` also **FAILS** there while my Round 4 `M-09`/`P24-16` **PASS** | `arion/cognition/store.py` guards only `is_positive_achievability(stmt) or lesson_claims_success(stmt)`; a forged `"… is not permitted by current policy"` or `"… failed before (execution)"` belief with `provenance={}` is accepted |
| **#2 Rule 4-only `superseded_at` filter** | `F08-MEM-07` **FAILS**, `F08-MEM-08` **PASSES**; my `P24-24` **FAILS**, `P24-25` **PASSES** | the 2-line guard sits only inside Rule 4; Rule 2 iterates all beliefs |

**Disclosed coverage gap in Agent 24's Round 4 gates (now fixed):** because `M-09`/`P24-16` only used positive achievability and `P24-22` bundled both strategy rules, a positive-only + Rule-4-only remediation would have shown **green** on my Round 4 write/strategy gates. Fresh-08's split cases exposed this. Round 5 adds four gates that are red on that design:

* `P24-23` — store write boundary must reject **all three** polarities with empty provenance.
* `P24-24` — Rule 2 must ignore `superseded_at` rows.
* `P24-25` — Rule 4 must ignore `superseded_at` rows.
* `P24-26` — `CognitiveState.persist_belief` must not durably admit a polarity claim citing a nonexistent episode id (raises, or returns not-created with nothing active).

Plus `R5-CTRL-01` (ordinary): a negative belief backed by a **real recorded denial** (engine-run `filesystem.write` denial, scope `filesystem:write`) must still be admitted and must still select `defer_retry`.

### New gates — measured matrix

| Gate | frozen `5c505a4` | base `d03f4b0` | PR #54 `3f4c711` |
|---|---|---|---|
| `R5-CTRL-01` supported denial admitted + `defer_retry` | **PASS** | PASS | PASS |
| `P24-23` all-polarity empty-provenance rejection | FAIL | FAIL | **FAIL** (pitfall #1) |
| `P24-24` Rule 2 ignores superseded | FAIL | FAIL | **FAIL** (pitfall #2) |
| `P24-25` Rule 4 ignores superseded | FAIL | FAIL | PASS |
| `P24-26` fabricated episode provenance not admitted | FAIL | FAIL | FAIL |

Log: `docs/coordination/agent-evidence/agent-24/logs/issue78_round5_gates_pr54.txt`.

---

## 6. Minimal acceptance criteria for Agent 6 (testable, per cluster)

Every line names an ordinary-execution gate that must pass on the **new** frozen SHA, with a control that must keep passing.

| Cluster | Acceptance criterion | Gate(s) that must pass | Control that must keep passing |
|---|---|---|---|
| **1. Retrieval** | Per-subject `(capability, action, resource_kind, resource)` correction is resolved over the authoritative store, and the newest verified success for a subject is never evicted by failure salience at `max_episodes` 5 or 2 | `P24-13`, `P24-18`, `P24-19`, `F08-MEM-01..03` | `CTRL-45-02` (newer real failure reinstates `avoid`), `F08-CTRL-02` |
| **2. Write boundary** | `SQLiteCognitiveStore.persist_belief` rejects polarity claims (`is achievable`, `is not permitted by current policy`, `failed before (…)`) with empty provenance **and** with provenance that does not resolve to a supporting episode; the facade does not report a durable admission for fabricated ids | `M-09`, `P24-16`, `P24-23`, `P24-26`, `F08-MEM-04..05` | `R5-CTRL-01`, `F08-CTRL-05`, `CTRL-02` |
| **3. Read boundary** | `CognitiveState._revalidate` never returns raw beliefs on exception; unsupported claims are excluded (fail closed) | `P24-20`, `F08-MEM-06` | `CTRL-45-01`, `F08-CTRL-01` |
| **4. Strategy boundary** | Both Rule 2 and Rule 4 ignore `superseded_at` rows | `P24-22`, `P24-24`, `P24-25`, `F08-MEM-07..08` | `R5-CTRL-01`, `F08-CTRL-05` |
| **5. Reflection/derivation** | A reflection-derived claim that contradicts `promotion_verdict(episode)` is never persisted as content in the reflections store and never becomes a procedural achievability belief | `P24-21`, `M-07`, `F08-MEM-09..10` | `CTRL-01`, `M-17` |
| **6. Goal-level correction** | A verified goal completion supersedes prior active goal-level negative beliefs | `P24-17`, `F08-MEM-11` | `CTRL-03` (history preserved) |
| **7. Provenance hygiene** | `verification.event_ids` retained; prune supersedes beliefs citing removed episodes; `_goal_related` ignores stop-words/punctuation | `M-10`, `M-11`, `M-14`, `F08-MEM-12..14` | `M-18`, `CTRL-03` |

**Do not accept** a remediation that satisfies `P24-23..26` by rejecting negative learning: `R5-CTRL-01` fails in that case, by construction.

---

## 7. Masking analysis — why an in-tree green suite is not evidence

On the frozen export, the repository's **own** suite reports:

```
1 failed, 2793 passed, 3 skipped in 218.02s
```

with the single failure at `tests/test_concurrency_model.py::test_crash_mid_flight_restart_resumes_without_duplicate`. In the same session, **17 independent Agent 24 gates fail** and **14 Fresh-08 gates fail** on the same tree. The in-tree suite does not cover the multi-episode retrieval, write/strategy-boundary, fail-open revalidation, reflection-laundering, goal-level, prune or stop-word defects — which is exactly the masking Fresh-08 identified.

On the concurrency failure: it occurred **once** (run 1: `1 failed, 2793 passed, 3 skipped`) and did not reproduce — the node passed **5/5** in isolation, and a second full-suite run on the same export produced `2794 passed, 3 skipped in 215.47s` (`logs/issue78_intree_suite_frozen_run2.txt`), matching Agent 2's count. This is consistent with Fresh-01's "unresolved flake, not a confirmed defect" classification; Agent 24 asserts **no** defect claim from it and does not pool it with the 17 gate failures.

---

## 8. Coordination

* **Fresh-08 (PR #71):** agreement in full — 19/19 node-identical rerun; both pitfalls confirmed. Revalidation of the remediation SHA should reuse their suite unchanged plus `P24-23..26` and `R5-CTRL-01`.
* **Agent 3 (PR #60, contract `MEM-8`):** the contract clauses already cover store/read/strategy quarantine and superseded-belief filtering, but §6 above supplies the missing testable split between **negative polarities** (`P24-23`), **Rule 2 vs Rule 4** (`P24-24`, `P24-25`) and **fabricated-id admission** (`P24-26`). Recommend Agent 3 cite those four node IDs verbatim in `MEM-8` to avoid a third partial-fix cycle.
* **Agent 2 (manifest):** add `P24-23..26` + `R5-CTRL-01` and `F08-CTRL-01..05` / `F08-MEM-01..14` as ordinary gates; the eight overlapping clusters in §4 give the de-duplicated mapping (Agent 24 and Fresh-08 are independent implementations, not copies).
* **Agent 27 (CI):** unchanged — `.github/` is absent on the frozen SHA; every result here is `NOT RUN` for CI.
* **Agent 28 (judge):** Phase A verdict is `CONFIRMED`; release status stays **HOLD / NOT READY** pending a new frozen SHA.

---

## 9. Compliance and reproduction

* Frozen ref verified and **not moved**; no force-push; PR #40 open and unmerged; PR #30/#31/#54/#60/#62/#65–#76 untouched.
* No production edits, no shared-test edits, no other agent's files touched. New files live only in Agent 24's paths: `tests/independent/agent-24/test_agent24_round5_acceptance_gates.py`, `docs/coordination/agent-reports/agent-24-round5-phase-a-memory-integrity-confirmation.md`, `docs/coordination/agent-evidence/agent-24/{round5-phase-a-registry-entry.md,logs/issue78_*}`.
* Issue-comment posting is permission-blocked in this session (`403 Resource not accessible by integration`); this registry entry is committed instead and the same content is published in PR #40 and PR #71 conversations (Issue #78 §5).

```bash
# frozen ref
git ls-remote origin 'refs/heads/candidate/*'      # 5c505a4… refs/heads/candidate/reliability-2026-12-05

# exports
for spec in "frozen 5c505a413de867d485a53ad8d66da5bd097cb9c2" "base d03f4b02d8dc68efe589f5f86d23d4f84091a235" \
            "pr54 3f4c711377d9baafd85168ccdae8bb055b924346"; do
  set -- $spec; mkdir -p /tmp/a24-r5/exp-$1
  git archive $2 | tar -x -C /tmp/a24-r5/exp-$1
done

# Agent 24 suite (67 gates), frozen SHA
cd /tmp/a24-r5/run-frozen && PYTHONPATH=/tmp/a24-r5/exp-frozen ARION_EXPECT_ROOT=/tmp/a24-r5/exp-frozen \
  /tmp/a24-r5/venv/bin/python -m pytest --runxfail -p no:cacheprovider -rA tests/

# Fresh-08 suite on the same export
cd /tmp/a24-r5/runner && PYTHONPATH=/tmp/a24-r5/exp-frozen ARION_EXPECT_ROOT=/tmp/a24-r5/exp-frozen \
  /tmp/a24-r5/venv/bin/python -m pytest -p no:cacheprovider -rA test_fresh08_memory_integrity_validation.py
```

Expected: Agent 24 `50 passed / 17 failed`; Fresh-08 `5 passed / 14 failed`; both exit 1 on the frozen SHA.
