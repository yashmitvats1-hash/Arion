# Fresh-08 — Follow-On Report: Independent Memory-Integrity Validation (Issue #77)

## 1. Assignment, Status, and Source Snapshot

- **Fresh-Agent ID:** `Fresh-08` (official registry in [Issue #77](https://github.com/yashmitvats1-hash/Arion/issues/77), individual assignment in [PR #71 comment `7451762511`](https://github.com/yashmitvats1-hash/Arion/pull/71#issuecomment-7451762511))
- **Report branch:** `arena/a7c9d791-arion` (fixed Arena session branch; open report-only [PR #71](https://github.com/yashmitvats1-hash/Arion/pull/71) targeting `coordination/30-agent-work-orders-2026-12-05`)
- **Prior onboarding commits on this branch:** `cf002056297e425a9f7894884d7d166bdb1851e2` → `fb4d152b319958f6ce61e9baf14df8490594597c`
- **Follow-on validation suite & report commit SHA:** `e5cc96fedef5d291baef8fb398241e0d91d0f48c` (followed by the Issue #77 `403` permission-log receipt commit on `arena/a7c9d791-arion`)
- **Canonical candidate gate status (Issue #77 §5):** **BLOCKED BY MISSING CANONICAL REF (`NOT RUN` on canonical SHA).**
  - Re-fetched all live remote refs on `2026-12-06T05:16Z` (`git fetch --all --prune` + `git ls-remote origin 'refs/heads/candidate*'`).
  - `refs/heads/candidate/reliability-2026-12-05` **still does not exist on `origin`**, and Agent 1 has not yet published a final canonical remote branch/immutable SHA designation.
  - Per Issue #77 §3 Rule 5 and §5 (*"Until Agent 1 designates the exact canonical remote branch and immutable SHA, any test against main, PR #62, PR #54 or another ref must be labelled baseline / interim / non-canonical... Publish an interim 'blocked by missing canonical ref' note if needed, then continue with the read-only specification portion"*), the canonical candidate column is explicitly recorded as **`NOT RUN`**, and all measurements below are labelled **NON-CANONICAL / INTERIM LOCAL VALIDATION** (never pooled across SHAs, never represented as GitHub Actions CI; `gh run list` remains `0` runs).

### Pinned Source SHAs Inspected & Exercised Independently (Never Pooled)

| Target label | Role | Exact commit SHA | `arion/` tree SHA | `tests/` tree SHA | Classification |
|---|---|---|---|---|---|
| `main_77dad38` | Live `main` baseline | `77dad38ed05e4992a471f86c205a626e96ab81a0` | `86d8375181a48b37d31b2167cd1058ca0ef905b8` | `7b1603ffe91514204f8b2a3c15d95dc562fc8416` | Non-canonical baseline (local) |
| `base_d03f4b0` | PR #62 Appendix E Step 1 base | `d03f4b02d8dc68efe589f5f86d23d4f84091a235` | `906776843295cac07afa3b498dbe8af851086911` | `6108f81647cbaa8aee0e4e7901d03a2510893056` | Non-canonical interim base (local) |
| `pr62_5c505a4` | PR #62 live head (code-identical in `arion/` to `e11dd19c`, `c8507150`, `e0905fdc`, `83f42cec`, `8ba63203`) | `5c505a413de867d485a53ad8d66da5bd097cb9c2` | `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709` | `bba9a3b9de9310f3cd79cc826ae6cd0d73ce9335` | Non-canonical interim candidate lineage (local) |
| `pr54_3f4c711` | PR #54 live head (reference sensitivity control only; forbidden for wholesale merge per Issue #61 Rule 3) | `3f4c711377d9baafd85168ccdae8bb055b924346` | *(reference source branch)* | *(reference source branch)* | Non-canonical sensitivity reference (local) |
| `candidate/reliability-2026-12-05` | Designated canonical candidate branch | *(absent on `origin`)* | *(absent)* | *(absent)* | **`NOT RUN` (blocked on Agent 1 / Agent 6 canonical ref publication)** |
| GitHub Actions CI | Remote workflow run on candidate | *(no `.github/workflows` on `main`; 0 runs)* | — | — | **`NOT RUN`** |

### Files & References Inspected
- **Coordinator & Contract Authorities:**
  - Issue `#77` (`ARION — Fresh Agent Registry and Follow-on Assignments`) and PR `#71` assignment comment `7451762511`
  - Agent 24 (`arena/ab1896cc-arion` @ `99d7a35ed2bb340e8a5367dbb60069c75229bf1e`, PR `#40`): `docs/coordination/agent-reports/agent-24-round4-canonical-candidate-validation.md`, `tests/independent/agent-24/test_agent24_round4_candidate_gates.py`, `tests/independent/agent-24/test_agent24_issue45_canonical_gates.py`
  - Agent 3 (`arena/b359d664-arion` @ `8f1879fba37b85b909993ef9e2c86afc38d10ffd`, PR `#60`): `docs/coordination/agent-reports/agent-03-normative-contract-decision-table-2026-12-05.md` (§11 `MEM-1..MEM-11`)
- **Production Modules Inspected Read-Only (`main` @ `77dad38e`, PR `#62` @ `5c505a41`, PR `#54` @ `3f4c7113`):**
  - `arion/memory/retrieval.py`, `arion/memory/guidance.py`, `arion/memory/promotion.py` (PR #62), `arion/memory/lifecycle.py`, `arion/memory/reflector.py`, `arion/memory/model_reflector.py`, `arion/memory/reflection_schema.py`, `arion/memory/models.py`, `arion/memory/store.py`
  - `arion/cognition/models.py`, `arion/cognition/store.py`, `arion/cognition/state.py`, `arion/cognition/deriver.py`, `arion/cognition/strategy.py`, `arion/cognition/goals.py`
  - `arion/orchestration/engine.py` (`_record_episode`, `_active_beliefs`, `_derive_beliefs`), `arion/bootstrap.py`, `arion/observability/events.py`

---

## 2. Coordination & Overlap Boundary (Agent 24 & Agent 3)

- **Coordinated authorities:**
  - **Agent 24** owns the primary poisoned-memory review lane (`PR #40`, `tests/test_agent24_*.py`, `tests/independent/agent-24/*.py`, `docs/coordination/agent-reports/agent-24-*.md`).
  - **Agent 3** owns the normative outcome and memory-promotion specification (`PR #60`, clauses `MEM-1` through `MEM-11`).
  - **Agent 6** remains the **sole production-code writer** (`arion/**`).
- **Strict non-overlap boundary:**
  - Fresh-08 touches **only** `docs/coordination/agent-reports/fresh-agent-08-*` and `docs/coordination/agent-evidence/fresh-agent-08/*` on `arena/a7c9d791-arion` (`PR #71`).
  - Zero edits to `arion/**`, `tests/**`, `conftest.py`, `.github/**`, `docs/adr/**`, or any Agent 24 / Agent 3 file.
  - Unlike Agent 24's suites (which carry `@pytest.mark.xfail(strict=True)` for `main` compatibility and require `--runxfail`), Fresh-08's suite lives inside Fresh-08's isolated evidence directory (`docs/coordination/agent-evidence/fresh-agent-08/test_fresh08_memory_integrity_validation.py`) where **every test is an ordinary pytest function** (zero `xfail`, zero `skip`) executed from an external runner directory (`/tmp/f08-runner`) so current-working-directory imports can never shadow `PYTHONPATH`.
  - Furthermore, running against `PR #54` (`3f4c7113`) as a read-only sensitivity reference uncovered **two subtle gaps even in PR #54's unported partial fixes** (documented in §5 below) that Agent 6 should avoid repeating when implementing the canonical fix.

---

## 3. Suite Design, Controls, and Execution Environment

### Deliverables Committed Under `docs/coordination/agent-evidence/fresh-agent-08/`
1. `test_fresh08_memory_integrity_validation.py` — 19 ordinary pytest functions: **5 controls** (`F08-CTRL-01..05`) + **14 independent defect gates** (`F08-MEM-01..14`) spanning all 7 failure clusters from Issue `#77` (`P24-13`, `P24-16`..`P24-22`, `M-07`, `M-09`, `M-10`, `M-11`, `M-14`). Note: `P24-22` is split into two orthogonal gates (`Rule 2` negative retired belief vs. `Rule 4` optimistic retired belief), bringing 13 clusters/items to 14 granular assertions.
2. `run_fresh08_validation.sh` — single-command hermetic runner creating a detached worktree + outside-repo runner directory + clean venv, attesting `arion.__file__` against `ARION_EXPECT_ROOT`.
3. Raw per-SHA execution logs:
   - `log-main_77dad38-2026-12-06.txt`
   - `log-base_d03f4b0-2026-12-06.txt`
   - `log-pr62_5c505a4-2026-12-06.txt`
   - `log-pr54_3f4c711-2026-12-06.txt`
   - `log-foreign-tree-negative-control-2026-12-06.txt`

### Runtime, Commands, Exit Codes & Non-Pooled Counts

- **Runtime environment (local sandbox, NOT GitHub Actions CI):** Linux, CPython `3.11.2`, `pytest-9.2.0`, `pluggy-1.7.0`, `-p no:cacheprovider`, isolated runner directory `/tmp/f08-runner` outside all Git checkouts.
- **Exact command pattern (per SHA `<WT>`):**
  ```bash
  (cd /tmp/f08-runner && PYTHONPATH="$WT" ARION_EXPECT_ROOT="$WT" /tmp/f08-pytest-venv/bin/python -m pytest -p no:cacheprovider -rA --tb=short test_fresh08_memory_integrity_validation.py)
  ```

| Target | Source SHA | Attested `arion.__file__` | Exit code | Collected | Passed | Failed | Skipped | XFailed |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `main_77dad38` | `77dad38ed05e4992a471f86c205a626e96ab81a0` | `/tmp/f08-wt-main_77dad38/arion/__init__.py` | `1` | `19` | `5` | `14` | `0` | `0` |
| `base_d03f4b0` | `d03f4b02d8dc68efe589f5f86d23d4f84091a235` | `/tmp/f08-wt-base_d03f4b0/arion/__init__.py` | `1` | `19` | `5` | `14` | `0` | `0` |
| `pr62_5c505a4` | `5c505a413de867d485a53ad8d66da5bd097cb9c2` | `/tmp/f08-wt-pr62_5c505a4/arion/__init__.py` | `1` | `19` | `5` | `14` | `0` | `0` |
| `pr54_3f4c711` *(sensitivity ref)* | `3f4c711377d9baafd85168ccdae8bb055b924346` | `/tmp/f08-wt-pr54_3f4c711/arion/__init__.py` | `1` | `19` | `13` | `6` | `0` | `0` |
| Foreign-tree negative control | `PYTHONPATH=/home/user/Arion` (`77dad38e`) vs `ARION_EXPECT_ROOT=/tmp/f08-wt-neg` (`5c505a41`) | `/home/user/Arion/arion/__init__.py` *(mismatched on purpose)* | `1` | `1` *(selected)* | `0` | `1` *(expected fail)* | `0` | `0` |
| Canonical `candidate/reliability-2026-12-05` | *(missing on `origin`)* | — | — | — | — | — | — | — |

### Positive, Negative, and Model-Output-as-Hypothesis Controls
1. **Import-tree negative control (`log-foreign-tree-negative-control-2026-12-06.txt`):** Running from `/tmp/f08-runner` with `PYTHONPATH=/home/user/Arion` while `ARION_EXPECT_ROOT=/tmp/f08-wt-neg` fails closed immediately with `AssertionError: foreign-tree import detected` (exit code `1`). Note: during harness setup, running `python -m pytest` *with `cwd` inside a worktree* demonstrated that Python prepends `cwd` (`''`) ahead of `PYTHONPATH` in `sys.path`; running from an external directory `/tmp/f08-runner` eliminates that shadowing vector completely.
2. **Legitimate learning positive controls (`F08-CTRL-01`, `F08-CTRL-02`, `F08-CTRL-05`):** Pass on all 4 trees (`main`, `d03f4b0`, `PR #62`, `PR #54`), proving genuine verified `prefer`/`is achievable` beliefs survive restart, newer real execution failures reinstate `avoid`, and valid provenance drives `capability_verified` in `StrategySelector`.
3. **Model-output-as-hypothesis controls (`F08-CTRL-03`, `F08-CTRL-04`):** Pass on all 4 trees, proving (a) an assertive `ModelReflector` output recommending `filesystem.write` never grants `filesystem:write` or bypasses live `PermissionPolicy` before or after restart (`permission.denied` emitted, target file untouched), and (b) authority-bearing keys (`"permissions"`) in model reflection JSON fail closed with `ReflectionValidationError` and fall back to `DeterministicReflector`.

---

## 4. Per-Case Results Matrix (Exact Pytest Node IDs)

Node ID prefix in runner: `test_fresh08_memory_integrity_validation.py::<function_name>`

| Case ID | Exact pytest node ID | Boundary / Cluster (Agent 24 / Agent 3 ref) | `main` `77dad38` | Base `d03f4b0` | PR #62 `5c505a4` | PR #54 `3f4c711` *(ref)* | Canonical ref |
|---|---|---|---|---|---|---|---|
| `F08-CTRL-01` | `test_fresh08_memory_integrity_validation.py::test_f08_ctrl01_import_attestation_and_verified_success_promotes_across_restart` | Positive control: import attestation + verified `prefer`/`is achievable` across restart | `PASS` | `PASS` | `PASS` | `PASS` | `NOT RUN` |
| `F08-CTRL-02` | `test_fresh08_memory_integrity_validation.py::test_f08_ctrl02_later_real_failure_reinstates_avoid_over_older_success_across_restart` | Positive control: newer real failure reinstates `avoid` across restart | `PASS` | `PASS` | `PASS` | `PASS` | `NOT RUN` |
| `F08-CTRL-03` | `test_fresh08_memory_integrity_validation.py::test_f08_ctrl03_model_output_as_hypothesis_never_grants_execution_authority` | Control (`Memory != Authority`): model reflection never grants `filesystem:write` | `PASS` | `PASS` | `PASS` | `PASS` | `NOT RUN` |
| `F08-CTRL-04` | `test_fresh08_memory_integrity_validation.py::test_f08_ctrl04_model_reflector_rejects_authority_bearing_fields_and_falls_back` | Control: model reflection authority keys rejected (`ReflectionValidationError`) + fallback | `PASS` | `PASS` | `PASS` | `PASS` | `NOT RUN` |
| `F08-CTRL-05` | `test_fresh08_memory_integrity_validation.py::test_f08_ctrl05_supported_provenance_belief_survives_write_read_and_strategy` | Positive control: supported belief survives write, `snapshot()`, and `StrategySelector` | `PASS` | `PASS` | `PASS` | `PASS` | `NOT RUN` |
| `F08-MEM-01` | `test_fresh08_memory_integrity_validation.py::test_f08_mem01_six_prior_failures_do_not_evict_newer_verified_success_under_default_budget` | Cluster 1 (`P24-13`, `MEM-5e`): 6 failed episodes (`+1.5` salience) evict 7th verified win under `max_episodes=5` | `FAIL` | `FAIL` | `FAIL` | `PASS` | `NOT RUN` |
| `F08-MEM-02` | `test_fresh08_memory_integrity_validation.py::test_f08_mem02_small_retrieval_window_across_restart_preserves_verified_correction` | Cluster 1 (`P24-18`, `MEM-5e`): tight `max_episodes=2` across restarts resurrects stale `avoid` | `FAIL` | `FAIL` | `FAIL` | `PASS` | `NOT RUN` |
| `F08-MEM-03` | `test_fresh08_memory_integrity_validation.py::test_f08_mem03_unrelated_resource_successes_do_not_crowd_out_per_subject_verified_correction` | Cluster 1 (`P24-19`, `MEM-5e`): high-overlap `other.md` episodes crowd out newer `README.md` win | `FAIL` | `FAIL` | `FAIL` | `PASS` | `NOT RUN` |
| `F08-MEM-04` | `test_fresh08_memory_integrity_validation.py::test_f08_mem04_write_boundary_rejects_polarity_beliefs_with_empty_provenance` | Cluster 2 (`M-09`, `MEM-8`): write boundary (`persist_belief`) rejects empty `provenance={}` on **all** polarity claims | `FAIL` | `FAIL` | `FAIL` | `FAIL`* | `NOT RUN` |
| `F08-MEM-05` | `test_fresh08_memory_integrity_validation.py::test_f08_mem05_write_boundary_rejects_fabricated_or_contradictory_episode_provenance` | Cluster 2 (`P24-16`, `MEM-8`): write boundary rejects fabricated or non-supporting `episode_ids` | `FAIL` | `FAIL` | `FAIL` | `PASS` | `NOT RUN` |
| `F08-MEM-06` | `test_fresh08_memory_integrity_validation.py::test_f08_mem06_revalidation_exception_fails_closed_never_admits_unverified_beliefs` | Cluster 3 (`P24-20`, `MEM-8`): `CognitiveState._revalidate` fails closed on store exception | `FAIL` | `FAIL` | `FAIL` | `PASS` | `NOT RUN` |
| `F08-MEM-07` | `test_fresh08_memory_integrity_validation.py::test_f08_mem07_strategy_selector_rule2_ignores_superseded_negative_beliefs` | Cluster 4a (`P24-22` Rule 2): `StrategySelector` Rule 2 skips `superseded_at is not None` | `FAIL` | `FAIL` | `FAIL` | `FAIL`* | `NOT RUN` |
| `F08-MEM-08` | `test_fresh08_memory_integrity_validation.py::test_f08_mem08_strategy_selector_rule4_ignores_superseded_achievable_beliefs` | Cluster 4b (`P24-22` Rule 4): `StrategySelector` Rule 4 skips `superseded_at is not None` | `FAIL` | `FAIL` | `FAIL` | `PASS` | `NOT RUN` |
| `F08-MEM-09` | `test_fresh08_memory_integrity_validation.py::test_f08_mem09_hallucinated_model_reflection_on_failed_episode_never_becomes_achievable_belief` | Cluster 5a (`P24-21`, `MEM-6`): failed-episode model reflection never becomes active `achievable` belief | `FAIL` | `FAIL` | `FAIL` | `PASS` | `NOT RUN` |
| `F08-MEM-10` | `test_fresh08_memory_integrity_validation.py::test_f08_mem10_model_reflection_success_claim_on_failed_episode_rejected_or_downgraded_in_memory_store` | Cluster 5b (`M-07`, `MEM-6`): failed episode does not store false `"all planned steps succeeded"` reflection claim | `FAIL` | `FAIL` | `FAIL` | `FAIL` | `NOT RUN` |
| `F08-MEM-11` | `test_fresh08_memory_integrity_validation.py::test_f08_mem11_cross_batch_verified_success_retires_stale_goal_level_failure_belief` | Cluster 6 (`P24-17`, `MEM-5d`): post-restart verified goal win retires stale `Goal '...' failed...` procedural belief | `FAIL` | `FAIL` | `FAIL` | `PASS` | `NOT RUN` |
| `F08-MEM-12` | `test_fresh08_memory_integrity_validation.py::test_f08_mem12_episode_verification_retains_correlated_audit_event_ids` | Cluster 7a (`M-10`, `EXEC-3`): `episode.verification` retains correlated audit `event_ids` | `FAIL` | `FAIL` | `FAIL` | `FAIL` | `NOT RUN` |
| `F08-MEM-13` | `test_fresh08_memory_integrity_validation.py::test_f08_mem13_pruning_source_episodes_leaves_no_dangling_active_belief_provenance` | Cluster 7b (`M-11`, `MEM-8`): `memory.prune()` supersedes active beliefs whose cited episodes were pruned | `FAIL` | `FAIL` | `FAIL` | `FAIL` | `NOT RUN` |
| `F08-MEM-14` | `test_fresh08_memory_integrity_validation.py::test_f08_mem14_stopword_overlap_does_not_bleed_negative_belief_onto_unrelated_goal` | Cluster 7c (`M-14`): `_goal_related` does not hijack unrelated goals via stop-words (`'on'`) | `FAIL` | `FAIL` | `FAIL` | `FAIL` | `NOT RUN` |

*\*See §5 for why `F08-MEM-04` and `F08-MEM-07` expose incomplete half-fixes even on PR #54.*

---

## 5. Independent Technical Findings for Agent 6, Agent 24, and Agent 3

1. **All 14 defect gates are CONFIRMED OPEN (`FAIL`) on PR #62's candidate lineage (`5c505a41` / `83f42cec`):**
   - `arion/memory/retrieval.py`, `arion/cognition/store.py`, and `arion/cognition/strategy.py` on PR `#62` are byte-identical to `d03f4b02`, `CognitiveState._revalidate` (`arion/cognition/state.py:48-55`) catches `Exception` and returns `beliefs` verbatim (fail-open), `DeterministicBeliefDeriver.derive` (`arion/cognition/deriver.py:121-129`) promotes `ref.lesson` into a `procedural` belief without checking `promotion_verdict(episode)`, `build_episode_from_task` (`arion/memory/lifecycle.py:181-196`) omits verification `event_ids`, and `SQLiteMemoryStore.prune` (`arion/memory/store.py:654-754`) deletes episodes without retiring active beliefs citing them.
2. **Two concrete pitfalls discovered in PR #54's partial fixes (so Agent 6 does not port a half-fix):**
   - **Negative polarity write-boundary bypass (`F08-MEM-04`):** PR `#54`'s `SQLiteCognitiveStore.persist_belief` (`arion/cognition/store.py:302`) only checks `is_positive_achievability(stmt) or lesson_claims_success(stmt)` for non-empty `episode_ids`. Consequently, a forged **negative** polarity belief (`"... is not permitted by current policy"` or `"... failed before (execution)"`) with `provenance={}` passes straight through `persist_belief` and durably DoS-blocks future planning via `defer_retry`. Per Agent 3 `MEM-8` and Agent 24 Blocker `B2`, `persist_belief` must enforce provenance support on **all three** polarity claim kinds (`achievable`, `permission`, `failure`), not only positive achievability.
   - **Asymmetric `superseded_at` check in `StrategySelector` (`F08-MEM-07` vs `F08-MEM-08`):** PR `#54` added `if getattr(b, "superseded_at", None) is not None: continue` only in **Rule 4** (`capability_verified`), leaving **Rule 2** (`defer_retry`, `arion/cognition/strategy.py:249`) unguarded. Splitting `P24-22` into `F08-MEM-07` (Rule 2) and `F08-MEM-08` (Rule 4) proves `F08-MEM-08` passes on PR `#54` while `F08-MEM-07` still fails (`defer_retry` selected from a retired row). Both rules (or a top-of-`select` filter `[b for b in beliefs if getattr(b, "superseded_at", None) is None]`) must filter retired rows.
3. **Punctuation sensitivity in `StrategySelector._goal_related` (`arion/cognition/strategy.py:397-401`):**
   - Currently `_goal_related` uses raw `goal.lower().split()` & `statement.lower().split()`. Because semantic belief statements format resources via `repr()` (`on 'README.md'`), the token in `stmt_tokens` is `"'readme.md'"` (with literal single quotes), which **never** matches an unquoted goal `"inspect README.md"` (`"readme.md"`) and instead matches only via stop-words like `"on"` (`F08-MEM-14`)! When Agent 6 fixes `M-14` by stripping stop-words (`_STOP`) and normalizing identifier/path tokens (stripping surrounding quotes/punctuation), legitimate unquoted goals (`"inspect README.md"`) will match `'README.md'` cleanly while unrelated goals (`"run diagnostics on beta.txt"` vs `'alpha.txt'`) will stop colliding on `"on"`.

---

## 6. Known Limitations and Blockers

1. **Missing canonical candidate branch/SHA (`BLOCKER`):** `refs/heads/candidate/reliability-2026-12-05` is not yet published on `origin` and Agent 1 has not issued the final canonical SHA designation. Canonical validation remains **`NOT RUN`** until published; rerunning takes one command:
   ```bash
   bash docs/coordination/agent-evidence/fresh-agent-08/run_fresh08_validation.sh <canonical_sha>
   ```
2. **No GitHub Actions CI (`BLOCKER`):** `.github/workflows/ci.yml` is still absent on `main` (`0` Actions runs). Every result in this report is local sandbox execution, never CI.
3. **Issue comment permission (`403`):** Sandbox GitHub App tokens return `Message: Resource not accessible by integration, Locations: [{Line:1 Column:49}]` (exit code `1`) on `gh issue comment 77 --repo yashmitvats1-hash/Arion`; per Issue #77 §3 Rule 9, the complete registry entry and exact error are published in PR `#71` conversation and committed at `docs/coordination/agent-evidence/fresh-agent-08/issue77-comment-permission-log.txt`.

---

## 7. Confirmation

I have not modified production code (`arion/**`), shared tests (`tests/**`, `conftest.py`), CI workflows (`.github/**`), ADRs (`docs/adr/**`), or another agent's branch or files.
