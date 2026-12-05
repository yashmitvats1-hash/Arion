# Agent 24 — Issue #61 (Round 4) Committed Registry Entry

> **Permission fallback record (Issue #61 Rule 4 / Issue #45 Rule 6):**
> Direct issue comments (`POST /repos/yashmitvats1-hash/Arion/issues/61/comments`) return
> `HTTP 403: Resource not accessible by integration` (`issues:write` absent) from this session.
> This complete registry entry is therefore committed under `docs/coordination/agent-evidence/agent-24/`
> and published directly in the **PR #40** and **PR #62** conversations, which are writable.

- **Agent:** 24 — Poisoned-memory validator
- **Issue:** #61 — Round 4: Canonical reliability candidate and same-SHA validation
- **Open report PR (targeting `coordination/30-agent-work-orders-2026-12-05`, kept open/unmerged):** #40
- **Branch:** `arena/ab1896cc-arion`
- **Report:** `docs/coordination/agent-reports/agent-24-round4-canonical-candidate-validation.md`
- **Validated candidate:** PR #62 (`arena/59278080-arion`), head `5c505a413de867d485a53ad8d66da5bd097cb9c2`
- **Production freeze:** `git diff origin/main -- arion/` is empty (no production edits by Agent 24).
- **CI status for every row below: `NOT RUN`** — the repository has no `.github/` workflows. All results are local clean-venv evidence.

## Exact tested SHAs, trees, and results

| Target | Tested SHA | `HEAD:arion` tree | Suite | Result | Status |
|---|---|---|---|---|---|
| Canonical base (Appendix E Step 1) | `d03f4b02d8dc68efe589f5f86d23d4f84091a235` | `906776843295cac07afa3b498dbe8af851086911` | 62 gates, `--runxfail` | **23 pass / 39 fail** | FAIL |
| Candidate tip (declared tested source `c850715`) | `83f42cec3f76dac966d966529ddc598dd2990fe1` (same tree as `c850715082d3618c7617669718ac785f4dec2401`, `e0905fdc2b150a281cc38bd8b23dd1671e330061`) | `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709` | 62 gates, `--runxfail` | **49 pass / 13 fail** | **HOLD** |
| **PR #62 head** | `5c505a413de867d485a53ad8d66da5bd097cb9c2` | `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709` | 62 gates, `--runxfail` | **49 pass / 13 fail** (identical) | **HOLD** |
| Agent 6 PR #54 source branch (reference only) | `95bc87f5306503b8d23c8308b84f242378b72202` | `cd22b409fbf6f86037fbaa408024a6db219380c5` | Round 4 new gates only | 4 pass / 1 fail (`P24-20`) | reference |
| Named ref `refs/heads/candidate/reliability-2026-12-05` | **does not exist on `origin`** | — | — | `NOT RUN` | blocked on ref-push permission (PR #62 §4) |
| GitHub Actions | — | — | — | `NOT RUN` | no workflow exists |

## The 13 gates still open on the candidate (exact node IDs)

| Gate | Node ID | Suite |
|---|---|---|
| `P24-13` | `tests/test_agent24_poisoning_and_correction.py::test_p24_13_c12_five_prior_failures_must_not_crowd_out_newer_verified_success_in_retrieval` | retrieval crowding |
| `P24-16` | `tests/independent/agent-24/test_agent24_issue45_canonical_gates.py::test_p24_16_issue45_belief_quarantine_enforced_at_write_read_and_strategy_boundaries` | write boundary |
| `P24-17` | `...::test_p24_17_issue45_cross_batch_subject_contradiction_resolved_in_favor_of_newer_verified_success` | goal-level belief correction |
| `P24-18` | `...::test_p24_18_issue45_newer_verified_success_survives_small_retrieval_window_and_lifts_avoid` | retrieval window |
| `P24-19` | `...::test_p24_19_issue45_unrelated_resource_successes_must_not_crowd_out_per_subject_verified_correction` | retrieval subject key |
| `P24-20` | `tests/independent/agent-24/test_agent24_round4_candidate_gates.py::test_p24_20_read_boundary_must_fail_closed_when_revalidation_errors` | fail-open read boundary |
| `P24-21` | `...::test_p24_21_hallucinated_model_reflection_on_failed_episode_must_not_become_belief` | model-reflection laundering |
| `P24-22` | `...::test_p24_22_strategy_selection_must_ignore_durably_superseded_beliefs` | strategy boundary |
| `M-07` | `tests/test_agent24_memory_admission_provenance.py::test_m07_model_reflector_success_claim_on_failed_episode_must_be_rejected_or_capped` | model reflector |
| `M-09` | `...::test_m09_belief_without_provenance_evidence_must_be_rejected` | write boundary |
| `M-10` | `...::test_m10_episode_retains_retry_verification_conflict_and_event_provenance` | audit provenance |
| `M-11` | `...::test_m11_pruning_source_episodes_leaves_dangling_active_belief_provenance` | prune cascade |
| `M-14` | `...::test_m14_stopword_blind_belief_matching_bleeds_across_unrelated_goals_after_restart` | stop-word goal hijack |

## 26 gates fixed by the candidate (baseline FAIL → candidate PASS)

`P24-01`..`P24-12`, `P24-14`, `P24-15`, `M-05`, `M-06`, `M-08`, `M-08b`, `M-12`, `M-15`, `M-16`, `M-17`, `M-19`, `M-20`, `M-21`, `M-22`.

## Focus-area scorecard (Issue #61 Agent 24 assignment)

| Focus area | Candidate |
|---|---|
| 1. Skipped rows carrying verification data | satisfied (4/4) |
| 2. No-resource `_first_resource` fallback | satisfied (2/2) |
| 3. Direct SQLite belief poisoning | partial (read yes, write no) |
| 4. Quarantine at write/restart/read/strategy | partial (write, error path, strategy open) |
| 5. Subject-key correction across batches | partial (resource yes, goal-level no) |
| 6. Retrieval-window eviction | open (0/3) |
| 7. Later verified success removes stale `avoid` | satisfied inside the retrieved window |

## Committed evidence

`docs/coordination/agent-evidence/agent-24/logs/`:

- `issue61_base_d03f4b0_runxfail.txt`, `issue61_base_d03f4b0_plain.txt`
- `issue61_cand_83f42ce_runxfail.txt`, `issue61_cand_83f42ce_plain.txt`, `issue61_cand_83f42ce_runxfail_tbline.txt`
- `issue61_pr62head_5c505a4_runxfail.txt`, `issue61_pr62head_5c505a4_plain.txt`
- `issue61_pr54_95bc87f_round4_newgates.txt`
- `issue61_lineage_attestation.txt`

Every log header carries the commit, the `arion` tree SHA, the imported `arion.__file__`, the interpreter version, the working directory, and the exact command.

## Method notes (so the numbers cannot be misread)

- Truth mode is `--runxfail`: the xfail-marked defect gates are collected and executed as **ordinary tests**; no gate is skipped, missing, or a setup/import failure.
- Plain (non-`--runxfail`) runs: PR #40 tree `17 passed, 45 xfailed` (green); canonical base `17 passed, 39 xfailed, 6 xpassed`; candidate `17 passed, 13 xfailed, 6 xpassed, 26 strict-XPASS` — the 26 strict XPASS entries are the gates the candidate **fixed**, reported as failures by `strict=True` by design.
- Six `M-01..04`, `M-13`, `M-18` markers were relaxed from `strict=True` to `strict=False` in this round because those invariants already hold on the canonical base, so an upstream fix now reports `XPASS` instead of failing CI. They still fail on `main@77dad38`, so the gates remain honest there.

## Blockers raised to Agent 6

B1 `memory/retrieval.py` subject-preserving selection · B2 `cognition/store.py` write-boundary provenance gate · B3 `cognition/state.py` fail-closed `_revalidate` · B4 `cognition/strategy.py` skip superseded rows in Rules 2 **and** 4 · B5 `cognition/deriver.py` reflection/promotability gate · B6 goal-level negative-belief retirement · B7 prune cascade · B8 `verification.event_ids` retention · B9 directional stop-word matching. Full detail in report §6.
