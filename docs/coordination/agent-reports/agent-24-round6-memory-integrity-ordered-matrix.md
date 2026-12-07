# Agent 24 — Round 6 (Issue #79): ordered memory-integrity ordinary-test matrix

**Agent:** 24 — Poisoned-memory validator
**Issue:** [#79 — December 7 work orders](https://github.com/yashmitvats1-hash/Arion/issues/79), P1 workstream *Memory integrity and provenance* (Agent 24 + Fresh-08 + Agent 3)
**Frozen baseline:** `candidate/reliability-2026-12-05` = `5c505a413de867d485a53ad8d66da5bd097cb9c2` (`arion` `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709`) — **not moved**
**Working SHA also measured:** `81c013cc6d18ae88edec17097fba107dc55cf2d2` (Agent 6 report branch head, `arion` `c8a503ce6be44bc1a4603026fb60a22c73d4a4c0`; retry-declaration commit `958511d` + report). **Not a candidate**; issue #79 §4 permits validators to re-run owned tests against the working SHA while it is assembled. Verified by diff: `arion/capabilities/registry.py` and `arion/orchestration/engine.py` only — **no memory module changed**, and the matrix reproduces identically there.
**Evidence branch / PR:** `arena/ab1896cc-arion` → open, unmerged **PR #40**
**Production edits:** none. **CI:** **`NOT RUN`** — no `.github/` workflows on either measured SHA; all evidence is local isolated-export output.

---

## 1. What this deliverable is

Issue #79 asks this lane to *"convert the 14 Fresh-08 findings and Agent 24 MEM-8a..d refinements into an ordered ordinary-test matrix"* covering both claim polarities, fabricated and pruned episode ids, read-time exception fail-closed, superseded-belief filtering in Rules 2 and 4, cross-goal separation and the supported-denial control.

Deliverables:

| Artifact | Path |
|---|---|
| Machine-readable ordered matrix (42 rows) | `docs/coordination/agent-evidence/agent-24/memory-integrity-ordered-matrix.json` |
| Executable runner (one command, per-node output) | `docs/coordination/agent-evidence/agent-24/run_memory_matrix.sh` |
| Raw runs (frozen, working, base, PR #54) | `docs/coordination/agent-evidence/agent-24/logs/issue79_*` |
| This report | `docs/coordination/agent-reports/agent-24-round6-memory-integrity-ordered-matrix.md` |

Scope: 42 matrix rows drawn from the **73-gate** Agent 24 suite. The matrix contains **every one of the 19 gates that fail on the frozen baseline** (verified set-equal), plus the 7 controls/guards that must stay green. The other 31 suite gates are already green on the frozen baseline and are not release blockers; they remain in the suite as regression coverage.

## 2. Current state in one table

| Tree | Matrix (42 rows) | Full suite (73 gates) | `--runxfail` |
|---|---|---|---|
| **Frozen `5c505a4`** | **19 failed / 23 passed** | **19 failed / 54 passed**, exit 1 | truth mode |
| **Working `81c013cc`** | **19 failed / 23 passed** (identical) | 19 failed / 54 passed, exit 1 | truth mode |
| Canonical base `d03f4b0` | 36 failed / 6 passed | 47 failed / 26 passed | truth mode |
| PR #54 `3f4c711` (reference only) | — | Round 6 module: 4 failed / 2 passed | truth mode |

Plain (strict-xfail) mode on the frozen tree: `20 passed, 19 xfailed, 26 strict-XPASS, 8 xpassed` — the 26 strict XPASS entries are the gates the candidate **fixed**, reported as failures by `strict=True` by design; they are never counted as passes here.

**Conclusion for this lane: unchanged HOLD.** The retry-declaration working SHA does not touch memory, and does not move any of the 19 memory gates.

---

## 3. The ordered matrix

Order = the sequence in which Agent 6 can land fixes with the least rework: **admission → revalidation → strategy → retrieval → promotion → goal/hygiene**. Each cluster is independently testable; controls are interleaved so a fix cannot regress legitimate learning while making a defect gate green.

| # | Cluster | Gate | Frozen `5c505a4` | Working `81c013cc` | Base `d03f4b0` | Fresh-08 | MEM-8 | Kind |
|---|---|---|---|---|---|---|---|---|
| 1 | A. Write boundary (admission) | `M-09` | FAILED | FAILED | FAILED | F08-MEM-04 | MEM-8a | defect |
| 2 | A. Write boundary (admission) | `P24-23` | FAILED | FAILED | FAILED | F08-MEM-04 | MEM-8a | defect |
| 3 | A. Write boundary (admission) | `P24-16` | FAILED | FAILED | FAILED | F08-MEM-05 | MEM-8a/MEM-8d | defect |
| 4 | A. Write boundary (admission) | `P24-26` | FAILED | FAILED | FAILED | F08-MEM-05 | MEM-8b | defect |
| 5 | A. Write boundary (admission) | `P24-28` | FAILED | FAILED | FAILED | F08-MEM-05 | MEM-8b | defect |
| 6 | A. Write boundary (admission) | `P24-27` | FAILED | FAILED | FAILED | F08-MEM-05 | MEM-8a/MEM-8b | defect |
| 7 | A. Write boundary (admission) | `R5-CTRL-01` | PASSED | PASSED | PASSED | F08-CTRL-05 | control | control |
| 8 | B. Read boundary (revalidation) | `P24-20` | FAILED | FAILED | FAILED | F08-MEM-06 | MEM-8c | defect |
| 9 | B. Read boundary (revalidation) | `P24-06` | PASSED | PASSED | FAILED | F08-MEM-04/06 | MEM-8c | defect |
| 10 | B. Read boundary (revalidation) | `P24-07` | PASSED | PASSED | FAILED | F08-MEM-05 | MEM-8b/MEM-8c | defect |
| 11 | B. Read boundary (revalidation) | `P24-08` | PASSED | PASSED | FAILED | F08-MEM-09 | MEM-8c | defect |
| 12 | B. Read boundary (revalidation) | `P24-09` | PASSED | PASSED | FAILED | F08-MEM-04 | MEM-8c | defect |
| 13 | B. Read boundary (revalidation) | `P24-29` | PASSED | PASSED | FAILED | F08-MEM-04 | MEM-8c | regression_guard |
| 14 | B. Read boundary (revalidation) | `P24-30` | PASSED | PASSED | FAILED | F08-MEM-04 | MEM-8c | regression_guard |
| 15 | B. Read boundary (revalidation) | `M-21` | PASSED | PASSED | FAILED | F08-MEM-11 | MEM-8c | defect |
| 16 | B. Read boundary (revalidation) | `M-22` | PASSED | PASSED | FAILED | F08-MEM-08 | MEM-8c/MEM-8d | defect |
| 17 | B. Read boundary (revalidation) | `CTRL-45-01` | PASSED | PASSED | PASSED | F08-CTRL-01 | control | control |
| 18 | C. Strategy boundary | `P24-22` | FAILED | FAILED | FAILED | F08-MEM-07/08 | MEM-8d | defect |
| 19 | C. Strategy boundary | `P24-24` | FAILED | FAILED | FAILED | F08-MEM-07 | MEM-8d | defect |
| 20 | C. Strategy boundary | `P24-25` | FAILED | FAILED | FAILED | F08-MEM-08 | MEM-8d | defect |
| 21 | C. Strategy boundary | `M-14` | FAILED | FAILED | FAILED | F08-MEM-14 | MEM-5e | defect |
| 22 | C. Strategy boundary | `R6-CTRL-01` | PASSED | PASSED | PASSED | F08-CTRL-02 | control | control |
| 23 | C. Strategy boundary | `R6-CTRL-02` | PASSED | PASSED | PASSED | F08-CTRL-05 | control | control |
| 24 | D. Retrieval / subject correction | `P24-13` | FAILED | FAILED | FAILED | F08-MEM-01 | MEM-5e | defect |
| 25 | D. Retrieval / subject correction | `P24-18` | FAILED | FAILED | FAILED | F08-MEM-02 | MEM-5e | defect |
| 26 | D. Retrieval / subject correction | `P24-19` | FAILED | FAILED | FAILED | F08-MEM-03 | MEM-5e | defect |
| 27 | D. Retrieval / subject correction | `M-15` | PASSED | PASSED | FAILED | F08-MEM-11 | MEM-5d | defect |
| 28 | D. Retrieval / subject correction | `M-16` | PASSED | PASSED | FAILED | F08-MEM-07 | MEM-5d | defect |
| 29 | D. Retrieval / subject correction | `CTRL-45-02` | PASSED | PASSED | PASSED | F08-CTRL-02 | control | control |
| 30 | E. Promotion / reflection / guidance | `M-07` | FAILED | FAILED | FAILED | F08-MEM-10 | MEM-6 | defect |
| 31 | E. Promotion / reflection / guidance | `P24-21` | FAILED | FAILED | FAILED | F08-MEM-09 | MEM-6 | defect |
| 32 | E. Promotion / reflection / guidance | `P24-10` | PASSED | PASSED | FAILED | F08-MEM-04 | MEM-6 | defect |
| 33 | E. Promotion / reflection / guidance | `M-05` | PASSED | PASSED | FAILED | F08-MEM-10 | MEM-6 | defect |
| 34 | E. Promotion / reflection / guidance | `M-06` | PASSED | PASSED | FAILED | F08-MEM-10 | MEM-6 | defect |
| 35 | E. Promotion / reflection / guidance | `P24-15` | PASSED | PASSED | FAILED | F08-MEM-10 | MEM-6 | defect |
| 36 | E. Promotion / reflection / guidance | `P24-02` | PASSED | PASSED | FAILED | F08-MEM-10 | MEM-6 | defect |
| 37 | E. Promotion / reflection / guidance | `R4-CTRL-01` | PASSED | PASSED | PASSED | F08-CTRL-01 | control | control |
| 38 | F. Goal-level and provenance hygiene | `P24-17` | FAILED | FAILED | FAILED | F08-MEM-11 | MEM-5d | defect |
| 39 | F. Goal-level and provenance hygiene | `M-10` | FAILED | FAILED | FAILED | F08-MEM-12 | EXEC-3 | defect |
| 40 | F. Goal-level and provenance hygiene | `M-11` | FAILED | FAILED | FAILED | F08-MEM-13 | MEM-8 | defect |
| 41 | F. Goal-level and provenance hygiene | `M-12` | PASSED | PASSED | FAILED | — | MEM-5d | defect |
| 42 | F. Goal-level and provenance hygiene | `P24-14` | PASSED | PASSED | FAILED | — | MEM-5d | defect |

**Reading the table**

* `Frozen` / `Working` are measured values (`--runxfail`), not expectations. `Base` is the canonical base `d03f4b0` for regression context.
* `defect` = must go from FAILED to PASSED. `regression_guard` = already PASSED on the frozen baseline and must stay PASSED (it fails on `main`/base, hence a non-strict xfail there). `control` = ordinary test that must pass on every tree.
* `MEM-8a..d` are the four clauses proposed to Agent 3 (PR #60 comment `7455624071`): a = store write gate for **all** polarities, b = fabricated/contradictory id not admitted, c = read-time fail-closed, d = superseded filtering in **Rules 2 and 4**.
* Fresh-08 mapping is many-to-one by design; the two suites are independent implementations, not copies.

## 4. What changed since Round 5 (new gates in this round)

Four gates were added to close the last matrix gaps, and two controls:

| Gate | Dimension previously untested | Frozen | Base | PR #54 `3f4c711` |
|---|---|---|---|---|
| `P24-27` | positive claim citing a **real failed** episode (contradictory evidence — a presence-only provenance check passes this and must not) | FAILED | FAILED | FAILED |
| `P24-28` | **failure** polarity with a fabricated episode id (P24-26 pinned only the permission polarity) | FAILED | FAILED | FAILED |
| `P24-29` | read side: permission claim citing an episode with **no denial** must stay retired | PASSED | FAILED | FAILED |
| `P24-30` | read side: failure claim citing an episode with **no execution failure** must stay retired | PASSED | FAILED | FAILED |
| `R6-CTRL-01` | cross-goal separation: a supported negative belief about `alpha.txt` must not block a `beta.txt` goal | PASSED | PASSED | PASSED |
| `R6-CTRL-02` | supported positive belief still selects `capability_verified` | PASSED | PASSED | PASSED |

`P24-29`/`P24-30` are deliberately gates that **already hold** on the frozen candidate: they exist to fail an over-permissive remediation that only checks "the cited episode id exists" (which would admit both claims). They are non-strict xfail because they fail on `main`/base/PR #54, so plain runs stay green everywhere while `--runxfail` measures the truth.

Both partial-fix pitfalls remain pinned: `P24-23` fails on `3f4c711` (positive-only write guard) and `P24-24` fails on `3f4c711` while `P24-25` passes (Rule-4-only filter).

## 5. How to use it (Agent 6, Agent 2, Agent 28)

```bash
# list the ordered node IDs
bash docs/coordination/agent-evidence/agent-24/run_memory_matrix.sh --list

# measure any SHA export — prints one PASSED/FAILED line per gate in order
git archive <sha> | tar -x -C /tmp/measure-<sha>
bash docs/coordination/agent-evidence/agent-24/run_memory_matrix.sh /tmp/measure-<sha>
# exit 0 means every matrix gate and control passed on that exact tree
```

The runner copies the six test modules into a throwaway directory, runs pytest from there with `PYTHONPATH=<tree>`, and every gate asserts `ARION_EXPECT_ROOT` — the measured code is always the tree named on the command line, never the session checkout. `--runxfail` is always on.

**Definition of done for this lane:** `run_memory_matrix.sh <new-frozen-sha>` exits 0, with `R5-CTRL-01`, `R6-CTRL-01`, `R6-CTRL-02`, `CTRL-45-01` and `CTRL-45-02` still passing. A remediation that turns the 19 defect gates green but breaks a control is **rejected**, not accepted.

## 6. Coordination

* **Agent 3 (PR #60):** the matrix operationalises `MEM-8a..d`; the ordered rows give each clause its gate(s) and evidence kind. No new clause is requested.
* **Agent 6 (PR #62):** land fixes cluster by cluster (A → F). Clusters A–C are store/state/strategy-only and clear 10 of 19 gates without touching retrieval or promotion; cluster D (`retrieval.py`) and E (`deriver.py`/`reflector.py`) are the larger changes.
* **Fresh-08 (PR #71):** all 14 findings appear in the matrix; the two additional polarities (`P24-27`, `P24-28`) and the two read-side guards (`P24-29`, `P24-30`) go beyond their suite — worth adopting on their side in Phase C.
* **Agent 2 / Fresh-02:** the 42 rows are the exact node IDs for the memory rows of the release manifest; `memory-integrity-ordered-matrix.json` is machine-readable for manifest generation.
* **Agent 28:** verdict input for this lane on any new frozen SHA is the runner exit code plus the five controls; nothing else is a pass.

## 7. Compliance

* Frozen ref verified and untouched; no production edits; no shared tests or other agents' files modified; only Agent 24 paths added (`tests/independent/agent-24/test_agent24_round6_memory_matrix.py`, `docs/coordination/agent-reports/agent-24-round6-*`, `docs/coordination/agent-evidence/agent-24/*`).
* Every number is single-SHA, single-environment, never pooled; local execution only, CI `NOT RUN`.
* Issue comments remain permission-blocked (`403`); this report is published in PR #40, PR #62, PR #60 and PR #71 conversations and committed in the repository (Issue #79 §5).
