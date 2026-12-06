# Fresh-08 — Round 5 (Issue #78): Memory-Provenance Reconciliation, Expanded Gate Suite, and Phase B/C Acceptance Criteria

## 1. Frozen Repository State & Round 5 Status

- **Fresh-Agent ID:** `Fresh-08` ([Issue #78](https://github.com/yashmitvats1-hash/Arion/issues/78), [Issue #77](https://github.com/yashmitvats1-hash/Arion/issues/77))
- **Report branch & PR:** `arena/a7c9d791-arion` → open report-only [PR #71](https://github.com/yashmitvats1-hash/Arion/pull/71) targeting `coordination/30-agent-work-orders-2026-12-05` (**kept open and unmerged**)
- **Round 5 suite/log/report commit SHA:** `a8daba32d0ae0203d1e2d0eb2ae190334805b0a7` (followed by this SHA-receipt commit on `arena/a7c9d791-arion`; Issue #78 `403` permission log recorded at `docs/coordination/agent-evidence/fresh-agent-08/issue78-comment-permission-log.txt`)
- **Frozen `main` SHA:** `77dad38ed05e4992a471f86c205a626e96ab81a0`
- **Frozen validation ref & SHA:** `refs/heads/candidate/reliability-2026-12-05` @ **`5c505a413de867d485a53ad8d66da5bd097cb9c2`** (untouched, unmoved)
  - Root tree SHA: `5410763bd0b46dab426bc28cceed0862cefd1d25`
  - `arion/` tree SHA: `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709`
  - `tests/` tree SHA: `bba9a3b9de9310f3cd79cc826ae6cd0d73ce9335`
  - GitHub Actions / status checks on `5c505a413de867d485a53ad8d66da5bd097cb9c2`: **`0` status checks (`state: pending`), `0` check-runs, `.github/workflows/ci.yml` absent.** All counts below are **local isolated-export runs**, never GitHub Actions CI.
- **Round 5 Phase Status (`Issue #78` §4):**
  - **Phase A (Confirm & Specify on frozen SHA `5c505a413de867d485a53ad8d66da5bd097cb9c2`):** **COMPLETE** (`23` ordinary pytest nodes executed hermetically: **`5 passed`, `18 failed`, `0 skipped`, `0 xfailed`, exit code `1`**).
  - **Phase B (Controlled Remediation by Agent 6):** **AWAITING AGENT 6 / AGENT 1** (Agent 6 reported a branch-base blocker on PR `#62` at `2026-12-06T09:51:29Z`; Fresh-08 makes zero production edits).
  - **Phase C (Freeze & Same-SHA Revalidation):** **`NOT RUN` (Blocked pending new immutable candidate SHA designated by Agent 1 after Phase B).**
- **Current Release Verdict:** **`HOLD / NOT READY`**

---

## 2. Coordinated Authorities & Scope Boundary (Agents 24, 4, 3, 6)

### Inspected Peer Artifacts & Production Paths
- **Agent 24 (`PR #40` @ `99d7a35ed2bb340e8a5367dbb60069c75229bf1e`):** `docs/coordination/agent-reports/agent-24-round4-canonical-candidate-validation.md`, `tests/independent/agent-24/test_agent24_round4_candidate_gates.py`, `tests/independent/agent-24/test_agent24_issue45_canonical_gates.py` (13 open Round 4 memory gates).
- **Agent 4 (`PR #53` @ `7e30318cffc8e9705477c44867e8d9eb7888a750`):** `docs/coordination/agent-reports/agent-04-round4-candidate-validation.md`, `tests/test_agent4_round3_memory_corruption.py`, `tests/test_agent4_round4_canonical_memory_probes.py` (15 Round 2.1/2.2 + 3 Round 3 false-success gates confirmed FIXED on `ad5e617d`; 6 durable-layer gates `R3-M04..M07`, `R4-P01..P02` confirmed OPEN).
- **Agent 3 (`PR #60` @ `8f1879fba37b85b909993ef9e2c86afc38d10ffd`):** `docs/coordination/agent-reports/agent-03-normative-contract-decision-table-2026-12-05.md` (`§11 MEM-1..MEM-11`).
- **Frozen candidate source (`5c505a413de867d485a53ad8d66da5bd097cb9c2`):** `arion/memory/{retrieval,guidance,promotion,lifecycle,reflector,model_reflector,reflection_schema,models,store}.py`, `arion/cognition/{models,store,state,deriver,strategy,goals}.py`, `arion/orchestration/engine.py`.

### Reliability-Critical Fixes (Round 5 In-Scope) vs. Deferred Long-Term Memory Design (Out-of-Scope)
In coordination with Agent 4 and Agent 17 (`Issue #78` §3):
- **IN-SCOPE for Round 5 Phase B (Reliability-Critical):**
  1. Authoritative per-subject `(capability, action, resource_kind, resource)` two-slot outcome resolution (`MEM-5a..e`) so `ContextBudget` windowing or cross-subject overlap never resurrects superseded `avoid` guidance.
  2. Fail-closed provenance validation at **write** (`persist_belief`), **read** (`CognitiveState._revalidate` / `revalidate_beliefs`), **prune** (`SQLiteMemoryStore.prune`), and **strategy** (`StrategySelector.select`) boundaries across **both `semantic` and `procedural` polarity claims**.
  3. Subject-keyed & goal-keyed opposite-polarity supersession at the storage/derivation boundary across batches and restarts (`R3-M07`, `R4-P01`, `R4-P02`, `P24-17`).
  4. Per-row SQLite episode deserialization quarantine (`R3-M05`, `R3-M06`) so a single corrupt JSON or unknown-`outcome` row cannot crash `search_episodes()` (which currently causes `engine._build_planning_context` to silently discard all healthy memory) or serve as achievability provenance.
  5. Gating `ModelReflector` outputs and `DeterministicBeliefDeriver` lesson promotion on `promotion_verdict(episode)`, retaining verification audit `event_ids` (`M-10`), and stripping stop-words/quote-mismatch in `StrategySelector._goal_related` (`M-14`).
- **OUT-OF-SCOPE / DEFERRED (Must NOT enter Round 5):**
  - Semantic/vector embeddings, background memory consolidation daemons, multi-agent shared memory, autonomous goal generation from memory, learning-rate/salience autotuning, or benchmark harnesses (Agents 7–9, 12, 20 parked).

---

## 3. Round 5 Phase A Cross-Check & 4-Way Reconciliation Matrix (`5c505a413de867d485a53ad8d66da5bd097cb9c2`)

Fresh-08 extended `docs/coordination/agent-evidence/fresh-agent-08/test_fresh08_memory_integrity_validation.py` from 19 to **23 ordinary pytest functions** (`5` controls `F08-CTRL-01..05` + `18` defect gates `F08-MEM-01..18`, zero `xfail`, zero `skip`) so every open memory-provenance defect across Fresh-08, Agent 24, and Agent 4 — plus one newly discovered `procedural` provenance bypass (`F08-MEM-18`) — is testable in a single hermetic command.

### Execution Telemetry on Frozen `candidate/reliability-2026-12-05` (`5c505a413de867d485a53ad8d66da5bd097cb9c2`)
- **Command:** `bash docs/coordination/agent-evidence/fresh-agent-08/run_fresh08_validation.sh origin/candidate/reliability-2026-12-05`
- **Log:** `docs/coordination/agent-evidence/fresh-agent-08/log-round5-candidate_5c505a4-2026-12-06.txt`
- **Environment:** Linux, CPython `3.11.2`, `pytest 9.2.0`, `pluggy 1.7.0`, clean `git archive` export `/tmp/fresh08-val-1vdYS1/export`, external runner `/tmp/fresh08-val-1vdYS1/runner` (**local evidence only, NOT CI**).
- **Parent & child `arion.__file__` attestation:** Both attested to `/tmp/fresh08-val-1vdYS1/export/arion/__init__.py`; parent & child foreign-tree negative controls verified fail-closed.
- **Exit code & counts (single-SHA, unpooled):** **Exit code `1` — `23` collected: `5 passed`, `18 failed`, `0 skipped`, `0 xfailed` (`2.40s`).**

### Per-Node Phase A Confirmation Matrix

| Node ID (`test_fresh08_memory_integrity_validation.py::...`) | Case ID | Agent 24 (`PR #40`) | Agent 4 (`PR #53`) | Agent 3 (`PR #60`) | Frozen `5c505a41` | Phase A Status |
|---|---|---|---|---|---|---|
| `::test_f08_ctrl01_import_attestation_and_verified_success_promotes_across_restart` | `F08-CTRL-01` | Control | Healthy `prefer` control | `MEM-4`, `MEM-6` | **`PASS`** | Confirmed healthy baseline + parent/child import attestation |
| `::test_f08_ctrl02_later_real_failure_reinstates_avoid_over_older_success_across_restart` | `F08-CTRL-02` | Control | — | `MEM-5b` | **`PASS`** | Confirmed healthy negative supersession |
| `::test_f08_ctrl03_model_output_as_hypothesis_never_grants_execution_authority` | `F08-CTRL-03` | Control | — | `AUTH-1`, `MEM-9` | **`PASS`** | Confirmed `Memory != Authority` across restart |
| `::test_f08_ctrl04_model_reflector_rejects_authority_bearing_fields_and_falls_back` | `F08-CTRL-04` | Control | — | `MEM-9` | **`PASS`** | Confirmed schema rejection + deterministic fallback |
| `::test_f08_ctrl05_supported_provenance_belief_survives_write_read_and_strategy` | `F08-CTRL-05` | Control | Same-wording control | `MEM-8` | **`PASS`** | Confirmed supported belief reaches `capability_verified` |
| `::test_f08_mem01_six_prior_failures_do_not_evict_newer_verified_success_under_default_budget` | `F08-MEM-01` | `P24-13` | — | `MEM-5e` | **`FAIL`** | **REPRODUCED** (`arion/memory/retrieval.py`) |
| `::test_f08_mem02_small_retrieval_window_across_restart_preserves_verified_correction` | `F08-MEM-02` | `P24-18` | `R4-P02` (retrieval) | `MEM-5e` | **`FAIL`** | **REPRODUCED** (`arion/memory/retrieval.py`) |
| `::test_f08_mem03_unrelated_resource_successes_do_not_crowd_out_per_subject_verified_correction` | `F08-MEM-03` | `P24-19` | `R4-P01` (retrieval) | `MEM-5e` | **`FAIL`** | **REPRODUCED** (`arion/memory/retrieval.py`) |
| `::test_f08_mem04_write_boundary_rejects_polarity_beliefs_with_empty_provenance` | `F08-MEM-04` | `M-09` | — | `MEM-8` | **`FAIL`** | **REPRODUCED** (`arion/cognition/store.py:283`) |
| `::test_f08_mem05_write_boundary_rejects_fabricated_or_contradictory_episode_provenance` | `F08-MEM-05` | `P24-16` | — | `MEM-8` | **`FAIL`** | **REPRODUCED** (`arion/cognition/state.py:76`, `store.py:283`) |
| `::test_f08_mem06_revalidation_exception_fails_closed_never_admits_unverified_beliefs` | `F08-MEM-06` | `P24-20` | — | `MEM-8` | **`FAIL`** | **REPRODUCED** (`arion/cognition/state.py:48-55` `return beliefs`) |
| `::test_f08_mem07_strategy_selector_rule2_ignores_superseded_negative_beliefs` | `F08-MEM-07` | `P24-22` (Rule 2) | — | `MEM-8` | **`FAIL`** | **REPRODUCED** (`arion/cognition/strategy.py:249`) |
| `::test_f08_mem08_strategy_selector_rule4_ignores_superseded_achievable_beliefs` | `F08-MEM-08` | `P24-22` (Rule 4) | — | `MEM-8` | **`FAIL`** | **REPRODUCED** (`arion/cognition/strategy.py:293`) |
| `::test_f08_mem09_hallucinated_model_reflection_on_failed_episode_never_becomes_achievable_belief` | `F08-MEM-09` | `P24-21` | — | `MEM-6`, `MEM-9` | **`FAIL`** | **REPRODUCED** (`arion/cognition/deriver.py:121-129`) |
| `::test_f08_mem10_model_reflection_success_claim_on_failed_episode_rejected_or_downgraded_in_memory_store` | `F08-MEM-10` | `M-07` | — | `MEM-6`, `MEM-9` | **`FAIL`** | **REPRODUCED** (`arion/orchestration/engine.py`, `model_reflector.py`) |
| `::test_f08_mem11_cross_batch_verified_success_retires_stale_goal_level_failure_belief` | `F08-MEM-11` | `P24-17` | `R3-M07` (goal-level) | `MEM-5d` | **`FAIL`** | **REPRODUCED** (`arion/cognition/deriver.py:267` skips `procedural`) |
| `::test_f08_mem12_episode_verification_retains_correlated_audit_event_ids` | `F08-MEM-12` | `M-10` | — | `EXEC-3`, `MEM-7` | **`FAIL`** | **REPRODUCED** (`arion/memory/lifecycle.py:181-196`) |
| `::test_f08_mem13_pruning_source_episodes_leaves_no_dangling_active_belief_provenance` | `F08-MEM-13` | `M-11` | `R3-M04` | `MEM-7`, `MEM-8` | **`FAIL`** | **REPRODUCED** (`arion/memory/store.py:654-754`) |
| `::test_f08_mem14_stopword_overlap_does_not_bleed_negative_belief_onto_unrelated_goal` | `F08-MEM-14` | `M-14` | — | `MEM-10` | **`FAIL`** | **REPRODUCED** (`arion/cognition/strategy.py:397-401`) |
| `::test_f08_mem15_cross_batch_persist_belief_supersedes_opposite_subject_polarity_across_restart` | `F08-MEM-15` | `P24-17` (semantic) | `R3-M07`, `R4-P01`, `R4-P02` | `MEM-5a..d` | **`FAIL`** | **REPRODUCED** (`persist_belief` keys by `statement`, not subject) |
| `::test_f08_mem16_corrupt_json_episode_row_quarantined_without_wiping_healthy_provenance` | `F08-MEM-16` | — | `R3-M05` | `MEM-8` | **`FAIL`** | **REPRODUCED** (`arion/memory/store.py:443,769` raises `JSONDecodeError`) |
| `::test_f08_mem17_unknown_outcome_episode_row_quarantined_and_rejected_as_belief_provenance` | `F08-MEM-17` | — | `R3-M06` | `MEM-6`, `MEM-8` | **`FAIL`** | **REPRODUCED** (`arion/memory/store.py:443,770` raises `ValueError`) |
| `::test_f08_mem18_procedural_polarity_belief_with_missing_provenance_quarantined_before_strategy` | `F08-MEM-18` | **NEW Round 5 seam** | **NEW Round 5 seam** | `MEM-8` | **`FAIL`** | **NEWLY REPRODUCED** (`deriver.py:194,239` skips `procedural`; `strategy.py:250` trusts `procedural` → `defer_retry`) |

---

## 4. Minimal Phase B Remediation & Acceptance Specification for Agent 6

To turn all 18 defect gates green while preserving all 5 controls (and Agent 24's + Agent 4's suites), Agent 6 needs minimal, targeted changes in **only** the memory/cognition seam:

1. **Authoritative Per-Subject Retrieval (`arion/memory/retrieval.py` — closes `F08-MEM-01..03`, `P24-13/18/19`):**
   - Before truncating episodes to `ContextBudget.max_episodes`, resolve the latest authoritative outcome per `(capability, action, resource_kind, resource)` subject across candidate episodes in `SQLiteMemoryStore` (two-slot latest verified success vs. latest failure/denial per `MEM-5a..e`), or supplement the `max_episodes` planning slice with the latest authoritative episode per referenced subject when building guidance.
2. **Per-Row Episode Deserialization Quarantine (`arion/memory/store.py` — closes `F08-MEM-16..17`, `R3-M05/M06`):**
   - In `search_episodes`, `get_episode`, and `get_episode_by_task`, catch `(json.JSONDecodeError, ValueError, TypeError, KeyError)` per row during `_episode_from_row(r)` rather than aborting the entire query; skip/quarantine malformed or unknown-`outcome` rows so healthy sibling episodes survive and `get_episode` returns `None` (causing provenance revalidation to reject beliefs citing corrupt/unknown-outcome rows).
3. **Write, Read, and Prune Provenance Guard Across Both `semantic` AND `procedural` Polarity Claims (`arion/cognition/deriver.py`, `arion/cognition/state.py`, `arion/cognition/store.py`, `arion/memory/store.py` — closes `F08-MEM-04..06`, `F08-MEM-13`, `F08-MEM-18`, `P24-16/20`, `M-09/11`, `R3-M04`):**
   - **Trap #1 to avoid:** Do **not** restrict `persist_belief` provenance checks to positive `"is achievable"` claims (`PR #54` pitfall). Require non-empty `episode_ids` for **all** polarity-bearing claims (`is achievable`, `is not permitted`, `failed before`, `"Goal '...' failed..."`, `"Goal '...' is achievable..."`), and when a memory store / episode table is present, verify supporting episode outcome/verdict at write time (`ValueError` on empty/fabricated/contradictory provenance).
   - **Trap #2 to avoid (`F08-MEM-18`):** Remove the `if belief.category != "semantic": return True` bypass in `belief_is_supported` / `revalidate_beliefs` (`arion/cognition/deriver.py:194,239`) for `procedural` polarity claims (`"Goal '...' failed..."` and `"is achievable"` / `"all planned steps succeeded"`): require at least one existing, supporting episode in `episode_ids` (verified achieved episode for positive procedural claims; failed/denied episode for negative procedural claims).
   - **Fail-closed `_revalidate` (`arion/cognition/state.py:48-55`):** In `except Exception:`, exclude all polarity-bearing claims (`semantic` and `procedural`) rather than returning unfiltered `beliefs`.
   - **Prune provenance cleanup (`arion/memory/store.py:654-754`):** When `prune()` deletes `episode_ids`, mark citing active rows in `beliefs` (when in the same SQLite DB) with `superseded_at = now` and ensure read-time `revalidate_beliefs` also retires any belief whose `episode_ids` resolve to `None` (covering separate-DB unit setups like `R3-M04`).
4. **Subject-Keyed & Goal-Keyed Opposite-Polarity Supersession at Persistence (`arion/cognition/store.py`, `arion/cognition/deriver.py` — closes `F08-MEM-11`, `F08-MEM-15`, `P24-17`, `R3-M07`, `R4-P01`, `R4-P02`):**
   - Inside `SQLiteCognitiveStore.persist_belief` (within the `BEGIN IMMEDIATE` transaction), when inserting/activating a semantic subject claim `<cap>/<act> on <res!r> ...` of polarity `P`, supersede active semantic rows with the same `<cap>/<act> on <res!r> ` prefix and opposite polarity (`!= P`). Likewise, when inserting/activating `"Goal '<g>' is achievable..."`, supersede active `"Goal '<g>' failed..."` procedural rows (and vice versa on later real goal failure). Preserve history (`superseded_at = now`, never `DELETE`).
5. **`StrategySelector` Retired-Belief & Token-Matching Hygiene (`arion/cognition/strategy.py` — closes `F08-MEM-07..08`, `F08-MEM-14`, `P24-22`, `M-14`):**
   - **Trap #3 to avoid:** Filter `active_beliefs = [b for b in beliefs if getattr(b, "superseded_at", None) is None]` at the very top of `StrategySelector.select()` so **both** Rule 2 (`defer_retry`) and Rule 4 (`capability_verified`) ignore superseded rows.
   - In `_goal_related(goal, statement)`, strip surrounding quotes/punctuation (`token.strip("'\".,:;()[]{}")`) and exclude stop-words (`{"a", "an", "the", "on", "in", "to", "for", "of", "by", "with", "and", "or", "is", "be", "at", "from"}`) so `'alpha.txt'` and `'beta.txt'` never collide on `'on'` while unquoted `"inspect README.md"` cleanly matches `"on 'README.md'"`.
6. **Model-Reflection Verdict Gate & Verification Audit Event IDs (`arion/memory/model_reflector.py`, `arion/cognition/deriver.py:121-129`, `arion/orchestration/engine.py`, `arion/memory/lifecycle.py` — closes `F08-MEM-09..10`, `F08-MEM-12`, `P24-21`, `M-07`, `M-10`):**
   - When `not promotion_verdict(episode).promotable`, reject/downgrade optimistic model reflection claims (`"all planned steps succeeded"`, `"is achievable"`) to `DeterministicReflector().reflect(episode)` before persisting to `reflections`, and do not promote `ref.lesson` into an achievability belief in `DeterministicBeliefDeriver.derive`.
   - Populate `verification["event_ids"]` in `build_episode_from_task` (`arion/memory/lifecycle.py:181-196`) from correlated `step.verification.*` / `task.verification.*` events.

---

## 5. Phase C Revalidation Protocol (Ready Upon New Frozen Candidate SHA)

Once Agent 1 freezes the post-remediation Round 5 candidate SHA (`<round5_sha>`), Fresh-08 will run:
```bash
bash docs/coordination/agent-evidence/fresh-agent-08/run_fresh08_validation.sh <round5_sha>
```
Acceptance criterion for Fresh-08's lane in Phase C: **`23 collected: 23 passed, 0 failed, 0 skipped, 0 xfailed` (exit code `0`)** with parent and child `arion.__file__` attested to the isolated `<round5_sha>` export, corroborated by a real GitHub Actions run on the identical SHA.

---

## 6. Confirmation

I have not modified production code (`arion/**`), shared tests (`tests/**`, `conftest.py`), CI workflows (`.github/**`), ADRs (`docs/adr/**`), the frozen ref (`candidate/reliability-2026-12-05@5c505a413de867d485a53ad8d66da5bd097cb9c2`), or any other agent's branch or files.
