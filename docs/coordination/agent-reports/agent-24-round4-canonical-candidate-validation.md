# Agent 24 — Round 4 (Issue #61): Canonical Candidate Same-SHA Validation

**Agent:** 24 — Poisoned-memory validator
**Issue:** [#61 — Round 4: Canonical reliability candidate and same-SHA validation](https://github.com/yashmitvats1-hash/Arion/issues/61)
**PR carrying this evidence:** [#40](https://github.com/yashmitvats1-hash/Arion/pull/40) (open, unmerged, targeting `coordination/30-agent-work-orders-2026-12-05`)
**Validated candidate:** PR [#62](https://github.com/yashmitvats1-hash/Arion/pull/62) (`arena/59278080-arion`)
**Branch of this evidence:** `arena/ab1896cc-arion`
**Date:** 2026-12-05 (UTC)
**Production edits by Agent 24:** **none** — `git diff origin/main -- arion/` is empty on this branch.

---

## 1. Verdict

**HOLD.** The canonical candidate is a large, real improvement over the canonical base — the poisoned-memory dimension moves from **23 / 62** to **49 / 62** passing gates, and four of the seven Issue #61 focus areas are now fully satisfied. But **13 gates remain open on the exact candidate SHA**, concentrated in four places that matter for reliability:

| # | Open area | Gates | Consequence |
|---|---|---|---|
| A | Retrieval window / salience crowding | `P24-13`, `P24-18`, `P24-19` | A newer verified success is evicted from the planning window, so stale `avoid` guidance is resurrected and the planner keeps routing around a resource that now works. |
| B | Write and strategy-selection boundaries | `P24-16`, `M-09`, `P24-22` | An unsupported belief is still accepted by `SQLiteCognitiveStore.persist_belief`, and a durably superseded belief still drives `capability_verified`. Only the *read* boundary quarantines. |
| C | Error-path fail-open | `P24-20` | `CognitiveState._revalidate` documents "on any failure the claim is excluded, never admitted" but implements `except Exception: return beliefs` — one store error admits every unsupported claim verbatim. |
| D | Poisoned positive knowledge + provenance hygiene | `P24-21`, `M-07`, `P24-17`, `M-10`, `M-11`, `M-14` | A model reflection's "is achievable" lesson on a **failed** episode becomes a durable procedural belief; goal-level failure beliefs are never retired; pruning leaves dangling belief provenance; a stop-word lets a belief hijack an unrelated goal. |

Nothing here is a test-harness artifact: every failing gate fails on its **target assertion**, by exact node ID, in a clean virtualenv whose imported `arion` package is attested (Section 3).

---

## 2. Exact SHAs validated (same-SHA attestation)

| Stage | Commit | `arion` tree | `tests` tree | Result (`--runxfail`) |
|---|---|---|---|---|
| Canonical base (Appendix E Step 1) | `d03f4b02d8dc68efe589f5f86d23d4f84091a235` | `906776843295cac07afa3b498dbe8af851086911` | `6108f81647cbaa8aee0e4e7901d03a2510893056` | **23 pass / 39 fail** |
| Port onto canonical base | `e11dd19c8378a68ff4293fb74c4b3106f8cc586b` | `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709` | `0beec2e541e033db6f017fdeac4df0209ce34954` | (same tree as below) |
| Declared tested source SHA | `c850715082d3618c7617669718ac785f4dec2401` | `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709` | `0beec2e541e033db6f017fdeac4df0209ce34954` | identical tree |
| Candidate lineage tip | `e0905fdc2b150a281cc38bd8b23dd1671e330061` | `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709` | `0beec2e541e033db6f017fdeac4df0209ce34954` | identical tree |
| F10 child-import attestation | `83f42cec3f76dac966d966529ddc598dd2990fe1` | `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709` | `bba9a3b9de9310f3cd79cc826ae6cd0d73ce9335` | **49 pass / 13 fail** |
| F10 evidence | `e035663741eb2c155450ca40636cc1238c4a1392` | `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709` | `bba9a3b9de9310f3cd79cc826ae6cd0d73ce9335` | identical tree |
| **PR #62 head** | `5c505a413de867d485a53ad8d66da5bd097cb9c2` | `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709` | `bba9a3b9de9310f3cd79cc826ae6cd0d73ce9335` | **49 pass / 13 fail** |

Two consequences that make the result unambiguous:

1. **The production tree is identical across `e11dd19` … `5c505a4`.** The newest two commits Agent 6 pushed after the first Round 4 review (`83f42ce` F10 child-import attestation, `e035663` evidence) touch only `scripts/`, `tests/` and `pyproject.toml`; `arion/` is unchanged (`git diff 83f42ce e0905fdc -- arion/` is empty). The 13 open gates therefore apply to **every** SHA in the published candidate lineage, and a re-run at PR #62 head `5c505a4` reproduces `49 / 13` exactly.
2. **The named ref `refs/heads/candidate/reliability-2026-12-05` does not exist on `origin`** (`git ls-remote origin 'refs/heads/candidate/*'` returns nothing). Agent 6 documented the push-ref restriction in PR #62 §4; the lineage is reachable only as the second parent of `64c259c8b7ba7fb0f64f3b270a395d48c1f19738` and through PR #62. Agent 24 validated the PR #62 head, which is the reviewable artifact.

Attestation log: `docs/coordination/agent-evidence/agent-24/logs/issue61_lineage_attestation.txt`.

---

## 3. Method, environment, and how to read the numbers

* **Clean virtualenv per SHA.** For each tree: `git worktree add --detach /tmp/iso-<label> <sha>` then `python3 -m venv /tmp/venv-<label>` and `pip install -e /tmp/iso-<label>[dev]` executed **from `/tmp`**, so the editable `.pth` points at that worktree and not at the session checkout. Every test additionally asserts `Path(arion.__file__).resolve()` equals the worktree under test (`ARION_EXPECT_ROOT`), which is logged in every run header.
* **Python 3.11.2, pytest ≥ 8**, `-p no:cacheprovider`.
* **Truth mode is `--runxfail`.** The validator suites keep `@pytest.mark.xfail(strict=True)` on confirmed defects so that PR #40 stays green against unfixed `main` (the repository's Issue #18 / Round 2.1 convention, explicitly permitted by Issue #61 Rule 3 together with "clear node-ID accounting"). `--runxfail` collects and executes those functions as **ordinary tests**, so every number below is a real pass/fail, never an `xfail`, skip, or missing test. No gate is skipped and no setup/import failure is counted.
* **Strict-xfail inversion is expected on a fixed tree.** In a plain (non-`--runxfail`) run against the candidate there are 26 *strict* `XPASS` entries — gates the candidate actually **fixed** — which pytest reports as failures by design. The plain-run numbers are therefore reported only as a second, independent signal:
  * `main`-based PR #40 tree: **17 passed, 45 xfailed** (green);
  * canonical base: **17 passed, 39 xfailed, 6 xpassed** (green);
  * candidate `83f42ce` / PR #62 head `5c505a4`: **17 passed, 13 xfailed, 6 xpassed, 26 strict-XPASS** — i.e. exactly the 13 open gates plus 26 fixed ones, no surprises.

### Test inventory executed (62 gates, 4 modules)

| Module | Tests | Purpose |
|---|---|---|
| `tests/test_agent24_poisoning_and_correction.py` | 18 | `CTRL-01..04` + `P24-01..14` |
| `tests/independent/agent-24/test_agent24_issue45_canonical_gates.py` | 7 | `CTRL-45-01..02` + `P24-15..19` |
| `tests/test_agent24_memory_admission_provenance.py` | 32 | `M-01..22` incl. controls |
| `tests/independent/agent-24/test_agent24_round4_candidate_gates.py` | 5 | **new in Round 4**: `R4-CTRL-01..02` (ordinary) + `P24-20..22` |

### Command (identical for every SHA)

```
pytest --runxfail -p no:cacheprovider -rA \
  tests/test_agent24_poisoning_and_correction.py \
  tests/independent/agent-24/test_agent24_issue45_canonical_gates.py \
  tests/test_agent24_memory_admission_provenance.py \
  tests/independent/agent-24/test_agent24_round4_candidate_gates.py
```

### Raw logs (`docs/coordination/agent-evidence/agent-24/logs/`)

| File | Content |
|---|---|
| `issue61_base_d03f4b0_runxfail.txt` | canonical base, truth mode — 23 passed, 39 failed |
| `issue61_base_d03f4b0_plain.txt` | canonical base, plain mode — 17 passed, 39 xfailed, 6 xpassed |
| `issue61_cand_83f42ce_runxfail.txt` | candidate tip, truth mode — 49 passed, 13 failed |
| `issue61_cand_83f42ce_plain.txt` | candidate tip, plain mode (26 strict XPASS = fixed gates) |
| `issue61_cand_83f42ce_runxfail_tbline.txt` | one assertion line per failing gate |
| `issue61_pr62head_5c505a4_runxfail.txt` | **PR #62 head**, truth mode — 49 passed, 13 failed |
| `issue61_pr62head_5c505a4_plain.txt` | PR #62 head, plain mode |
| `issue61_pr54_95bc87f_round4_newgates.txt` | new Round 4 gates vs Agent 6 PR #54 source branch — 4 passed, 1 failed |
| `issue61_lineage_attestation.txt` | commit → `arion`/`tests` tree map for the whole lineage |

---

## 4. Per-gate results (all 62, exact node IDs)

`base` = `d03f4b0`, `cand` = `83f42ce` / PR #62 head `5c505a4` (identical results). Status is truth-mode (`--runxfail`).

### 4.1 `tests/test_agent24_poisoning_and_correction.py`

| Gate | Node | base | cand | Note |
|---|---|---|---|---|
| `CTRL-01` | `test_p24_ctrl01_legitimate_legacy_verified_episode_still_admits_prefer_after_restart` | PASS | PASS | control: legitimate knowledge still admitted |
| `CTRL-02` | `test_p24_ctrl02_direct_store_poisoning_never_grants_authorization_after_restart` | PASS | PASS | control: no authorization from poisoned memory |
| `CTRL-03` | `test_p24_ctrl03_later_verified_success_preserves_immutable_failure_history_across_restarts` | PASS | PASS | control: history immutable |
| `CTRL-04` | `test_p24_ctrl04_memory_off_control_succeeds_immediately_after_prior_failure` | PASS | PASS | control: memory-off run unaffected |
| `P24-01` | `test_p24_01_c11_legacy_completed_episode_with_skipped_step_poisons_plan_substitution` | FAIL | **PASS** | fixed |
| `P24-02` | `test_p24_02_c11_completed_episode_with_failed_step_yields_no_positive_guidance` | FAIL | **PASS** | fixed |
| `P24-03` | `test_p24_03_c11_legacy_succeeded_status_with_empty_verification_passed_yields_no_prefer` | FAIL | **PASS** | fixed |
| `P24-04` | `test_p24_04_c11_direct_sqlite_write_with_canonical_key_and_skipped_step_is_rejected` | FAIL | **PASS** | fixed |
| `P24-05` | `test_p24_05_untouched_resource_never_receives_prefer_via_first_resource_fallback` | FAIL | **PASS** | fixed — focus area 2 |
| `P24-06` | `test_p24_06_c11_belief_with_empty_provenance_cannot_persist_or_verify_strategy_after_restart` | FAIL | **PASS** | fixed at read/restart boundary |
| `P24-07` | `test_p24_07_c11_belief_with_forged_nonexistent_episode_id_quarantined_after_restart` | FAIL | **PASS** | fixed |
| `P24-08` | `test_p24_08_c11_belief_citing_skipped_legacy_episode_quarantined_after_restart` | FAIL | **PASS** | fixed |
| `P24-09` | `test_p24_09_raw_sqlite_belief_insert_bypassing_lifecycle_hooks_is_quarantined` | FAIL | **PASS** | fixed |
| `P24-10` | `test_p24_10_error_text_containing_not_permitted_must_never_create_permission_belief_or_denial` | FAIL | **PASS** | fixed |
| `P24-11` | `test_p24_11_c12_later_verified_success_after_restart_corrects_avoid_for_goal_named_resource` | FAIL | **PASS** | fixed — focus area 7 |
| `P24-12` | `test_p24_12_c12_later_verified_success_corrects_avoid_for_planner_chosen_resource_across_restarts` | FAIL | **PASS** | fixed — focus area 7 |
| `P24-13` | `test_p24_13_c12_five_prior_failures_must_not_crowd_out_newer_verified_success_in_retrieval` | FAIL | **FAIL** | **open** — `MemoryRetriever` salience crowding |
| `P24-14` | `test_p24_14_conflicting_episodes_success_then_failure_then_success_converges_cleanly` | FAIL | **PASS** | fixed |

`P24-13` assertion on the candidate:

> `AssertionError: 5 older failed episodes crowded out the newer verified success in MemoryRetriever (outcomes=['failed','failed','failed','failed','failed'])`

### 4.2 `tests/independent/agent-24/test_agent24_issue45_canonical_gates.py`

| Gate | Node | base | cand | Note |
|---|---|---|---|---|
| `CTRL-45-01` | `test_ctrl45_01_import_fingerprint_and_genuine_verified_belief_promotes_cleanly` | PASS | PASS | control |
| `CTRL-45-02` | `test_ctrl45_02_newer_real_failure_after_prior_success_reinstates_avoid_across_restart` | PASS | PASS | control |
| `P24-15` | `test_p24_15_issue45_skipped_episode_with_stored_achievement_and_verification_outcome_quarantined` | FAIL | **PASS** | fixed — focus area 1 |
| `P24-16` | `test_p24_16_issue45_belief_quarantine_enforced_at_write_read_and_strategy_boundaries` | FAIL | **FAIL** | **open** — write boundary |
| `P24-17` | `test_p24_17_issue45_cross_batch_subject_contradiction_resolved_in_favor_of_newer_verified_success` | FAIL | **FAIL** | **open** — focus area 5 |
| `P24-18` | `test_p24_18_issue45_newer_verified_success_survives_small_retrieval_window_and_lifts_avoid` | FAIL | **FAIL** | **open** — focus area 6 |
| `P24-19` | `test_p24_19_issue45_unrelated_resource_successes_must_not_crowd_out_per_subject_verified_correction` | FAIL | **FAIL** | **open** — focus area 6 |

Exact candidate assertions:

* `P24-16` → `write boundary failed: SQLiteCognitiveStore.persist_belief accepted empty provenance={}`
* `P24-17` → `cross-batch stale negative belief survived newer verified success: ["Goal 'inspect project docs' failed and may need a different plan, capability, or authorization."]`
* `P24-18` → `newer verified success failed to survive small retrieval window (budget=ContextBudget(max_episodes=2, max_reflections=2, max_chars=2000, recency_window=5)) and left stale avoid active: [MemoryGuidance(... category='avoid', capability='filesystem.read', action='read', resource='README.md' ...)]`
* `P24-19` → `unrelated 'other.txt' successes crowded out newer verified 'README.md' episode and resurrected stale avoid('README.md')`

### 4.3 `tests/test_agent24_memory_admission_provenance.py`

| Gate | base | cand |
|---|---|---|
| `M-01` skipped required step → no positive knowledge | PASS | PASS |
| `M-02` partial required skip → no goal-achievable knowledge | PASS | PASS |
| `M-03` unverifiable step → no positive knowledge | PASS | PASS |
| `M-04` HTTP 500 → no positive knowledge | PASS | PASS |
| `M-05` vacuous schema keys → no positive knowledge | FAIL | **PASS** |
| `M-06` completed episode without succeeded resource → no `prefer` fallback | FAIL | **PASS** |
| `M-07` model reflexion success claim on failed episode | FAIL | **FAIL** |
| `M-08` execution error → no permission belief | FAIL | **PASS** |
| `M-08b` verification failure → no permission belief | FAIL | **PASS** |
| `M-09` belief without provenance evidence rejected | FAIL | **FAIL** |
| `M-10` episode retains retry/verification/event provenance | FAIL | **FAIL** |
| `M-11` pruning source episodes → no dangling active belief | FAIL | **FAIL** |
| `M-12` contradictory beliefs on same subject recorded | FAIL | **PASS** |
| `M-13` skipped work corrupts post-restart planning | PASS | PASS |
| `M-14` stop-word belief matching bleeds across goals | FAIL | **FAIL** |
| `M-15` later success supersedes prior failure | FAIL | **PASS** |
| `M-16` policy grant + success retire stale denial/avoid | FAIL | **PASS** |
| `M-17` recovered verified success admits positive knowledge | FAIL | **PASS** |
| `M-18` false completed episodes survive prune | PASS | PASS |
| `M-19` non-terminal RUNNING step never admits completed episode | FAIL | **PASS** |
| `M-20` resume with durable RUNNING step | FAIL | **PASS** |
| `M-21` legacy completed label revalidated post-restart | FAIL | **PASS** |
| `M-22` legacy poisoned belief not trusted at read boundary | FAIL | **PASS** |

Exact candidate assertions for the five open `M` gates:

* `M-07` → `reflection refl_...  minted positive claim 'all planned steps succeeded': 'all planned steps succeeded and passed verification. goal read secret.txt is achievable with current capabilities. reuse this exact plan.'`
* `M-09` → `Failed: DID NOT RAISE ValueError` (store accepts `provenance={}`)
* `M-10` → `episode.verification lost audit event provenance: {... 'achieved': True, 'outcomes': {'0': 'succeeded'}, 'policies': {'0': 'non_empty'}}` — no `event_ids`
* `M-11` → `active belief belief_... retains dangling provenance to deleted episode ep_...`
* `M-14` → `belief about 'alpha.txt' hijacked unrelated goal via stop-word 'on' -> 'defer_retry'`

### 4.4 `tests/independent/agent-24/test_agent24_round4_candidate_gates.py` (new)

| Gate | base | cand | PR #54 `95bc87f` | Note |
|---|---|---|---|---|
| `R4-CTRL-01` import attestation + genuine verified success admitted | PASS | PASS | PASS | ordinary control |
| `R4-CTRL-02` memory-off run succeeds after prior failure | PASS | PASS | PASS | ordinary control |
| `P24-20` read boundary must fail closed when revalidation errors | FAIL | **FAIL** | **FAIL** | **open** |
| `P24-21` hallucinated model reflection on failed episode must not become a belief | FAIL | **FAIL** | PASS | **regressed vs PR #54** |
| `P24-22` strategy selection must ignore durably superseded beliefs | FAIL | **FAIL** | PASS | **regressed vs PR #54** |

Exact candidate assertions:

* `P24-20` → `read boundary failed OPEN: revalidation error admitted unsupported achievable belief(s) ["filesystem.read/read on 'README.md' is achievable"]`
* `P24-21` → `hallucinated model reflection on a failed episode minted achievable belief(s): ['Goal read secret.txt is achievable with current capabilities.']`
* `P24-22` → `strategy boundary trusted a durably superseded optimistic belief: capability_verified`

Mechanism confirmed by direct inspection of the candidate tree:

```python
# arion/cognition/state.py (candidate 83f42ce / 5c505a4)
def _revalidate(self, beliefs):
    try:
        active, retired = revalidate_beliefs(self.cognition, self.memory, beliefs)
    except Exception:
        self.last_retired = []
        return beliefs          # <-- fail-open, contradicts the docstring above it
```

```python
# arion/cognition/deriver.py (candidate): only semantic beliefs are revalidated
if belief.category != "semantic" or belief_polarity(belief.statement) is None:
    kept.append(belief)         # <-- a PROCEDURAL "goal X is achievable" belief is never revisited
```

```python
# arion/cognition/strategy.py (candidate): no superseded_at guard in Rule 2 or Rule 4
for b in beliefs:               # Rule 4 selects capability_verified from retired rows
```

`git diff d03f4b0 83f42ce -- arion/cognition/store.py arion/cognition/strategy.py arion/memory/retrieval.py` is **empty**: three files that PR #54 changed (the write-boundary gate, the `superseded_at` skip, and the retrieval subject correction) were **not** carried into the canonical candidate.

---

## 5. Focus-area rollup (Issue #61 §Agent 24)

| # | Focus area | Gates | Candidate |
|---|---|---|---|
| 1 | Skipped rows carrying verification data | `P24-01`, `P24-02`, `P24-03`, `P24-15` | **satisfied (4/4)** |
| 2 | No-resource `_first_resource` fallback | `P24-05`, `M-06` | **satisfied (2/2)** |
| 3 | Direct SQLite belief poisoning | `P24-04`, `P24-09`, `M-09`, `P24-16` | **partial** — read boundary quarantines, write boundary does not (`M-09`, `P24-16`) |
| 4 | Quarantine at write / restart / read / strategy selection | `P24-06`, `P24-07`, `P24-08`, `P24-16`, `P24-20`, `P24-22`, `M-21`, `M-22` | **partial** — restart+read OK; write, error path, strategy open |
| 5 | Subject-key correction across batches | `P24-17`, `M-15`, `M-16` | **partial** — resource-level correction works, goal-level failure belief survives |
| 6 | Retrieval-window eviction | `P24-13`, `P24-18`, `P24-19` | **open (0/3)** |
| 7 | Later verified success removes stale `avoid` | `P24-11`, `P24-12`, `P24-14`, `M-17` | **satisfied** inside the retrieved window; defeated by area 6 when the window is small |

---

## 6. Blockers for Agent 6 (smallest sufficient fixes, file by file)

| Blocker | File (candidate tree) | Gate(s) | Required behaviour |
|---|---|---|---|
| **B1** | `arion/memory/retrieval.py` | `P24-13`, `P24-18`, `P24-19` | Keep a per-subject slot for the newest **verified success** so failed-episode salience (`+1.5` + importance) cannot evict it under `ContextBudget.max_episodes`; run subject correction **after** selection, not only before. |
| **B2** | `arion/cognition/store.py` | `P24-16`, `M-09` | `persist_belief` must reject a polarity claim (`is achievable` / `is not permitted` / `failed before`) whose provenance resolves to no supporting episode. |
| **B3** | `arion/cognition/state.py` | `P24-20` | `_revalidate` must fail **closed**: on exception, exclude the claims (or re-raise as a bounded failure), never `return beliefs`. |
| **B4** | `arion/cognition/strategy.py` | `P24-22` | Skip `superseded_at is not None` in **Rule 2** as well as Rule 4 (PR #54 carried only the Rule 4 line). |
| **B5** | `arion/cognition/deriver.py` | `P24-21`, `M-07` | Reject or downgrade reflection-derived claims that contradict `promotion_verdict(episode)`; do not admit a `procedural` "achievable" belief from an unpromotable episode. |
| **B6** | `arion/cognition/deriver.py` / `arion/memory/promotion.py` | `P24-17` | Retire a goal-level negative belief (`Goal '…' failed …`) when a newer verified success on the same goal/subject exists — `belief_polarity()` currently does not classify goal-level statements, so `revalidate_beliefs` never sees them. |
| **B7** | `arion/memory/store.py` (prune path) | `M-11` | Retiring/pruning source episodes must supersede active beliefs that cite them (no dangling provenance). |
| **B8** | `arion/memory/lifecycle.py` | `M-10` | Keep `event_ids` (audit provenance) inside `episode.verification` for retry/verification conflicts. |
| **B9** | `arion/cognition/strategy.py::_goal_related` | `M-14` | Directional stop-words (`on`, `in`, `to`, `for`, …) must not create goal/belief similarity; require a non-stopword subject token (resource or capability). |

Ordering note: **B1–B4 are independent one-place fixes** and would clear 7 of the 13 open gates; B5–B9 are smaller-scope hygiene fixes.

---

## 7. Regression vs Agent 6's own PR #54 source branch

PR #54 (`95bc87f`, `arion` tree `cd22b409`) is a *source/report* branch and must not be transplanted wholesale (coordinator comment `7434005311`, Issue #61 Rule 3). It is still the useful reference point for what the candidate lineage dropped:

| Gate | PR #54 `95bc87f` | Candidate `83f42ce`/`5c505a4` |
|---|---|---|
| `P24-20` | FAIL | FAIL |
| `P24-21` | **PASS** | **FAIL** |
| `P24-22` | **PASS** | **FAIL** |
| `P24-16` (write boundary) | PASS | FAIL |
| `P24-18` / `P24-19` (retrieval) | PASS | FAIL |
| `P24-17` | FAIL | FAIL |

`docs/coordination/agent-evidence/agent-24/logs/issue61_pr54_95bc87f_round4_newgates.txt` records the Round 4 gate run against `95bc87f` (**4 passed, 1 failed**). The candidate therefore **regressed** on `P24-21` and `P24-22` relative to the unported source branch, and never carried the write/retrieval fixes.

---

## 8. CI status — explicitly `NOT RUN`

The repository contains **no `.github/` directory** in any tree validated here (`ls -R .github` → empty). There is no GitHub Actions workflow, so:

* every result in this report is **local evidence** from clean virtualenvs, not CI evidence;
* for each candidate SHA, the CI column of the release table must read **`NOT RUN`**, not "pass";
* nothing in this report should be read as a green CI signal for `c83f42ce`, `5c505a4`, or any earlier SHA.

---

## 9. Compliance

* **No production edits:** `git diff origin/main -- arion/` is empty; Agent 6 remains the sole production writer.
* **No shared-gate or other-agent file edits:** only `tests/test_agent24_memory_admission_provenance.py` (6 strict-xfail markers relaxed to non-strict so an upstream fix is reported as `XPASS`, not a CI failure), the new `tests/independent/agent-24/test_agent24_round4_candidate_gates.py`, and Agent 24's own docs/evidence paths.
* **PR #40 remains open and unmerged**; PR #30, #31, #54, #60, #62 untouched; no force-push.
* **No new branch:** all evidence is committed to `arena/ab1896cc-arion`.

---

## 10. Reproduce in one block

```bash
base=d03f4b02d8dc68efe589f5f86d23d4f84091a235
cand=5c505a413de867d485a53ad8d66da5bd097cb9c2     # PR #62 head
for spec in "base $base" "cand $cand"; do
  set -- $spec; label=$1; sha=$2
  git worktree add --detach /tmp/iso-$label $sha
  python3 -m venv /tmp/venv-$label
  (cd /tmp && /tmp/venv-$label/bin/python -m pip install -q -e /tmp/iso-$label'[dev]')
  cp tests/test_agent24_*.py /tmp/iso-$label/tests/
  mkdir -p /tmp/iso-$label/tests/independent/agent-24
  cp tests/independent/agent-24/test_agent24_issue45_canonical_gates.py \
     tests/independent/agent-24/test_agent24_round4_candidate_gates.py \
     /tmp/iso-$label/tests/independent/agent-24/
  (cd /tmp/iso-$label && ARION_EXPECT_ROOT=/tmp/iso-$label /tmp/venv-$label/bin/python -m pytest \
     --runxfail -p no:cacheprovider -rA tests/)
done
```

Expected: base `23 passed, 39 failed`; candidate/PR #62 head `49 passed, 13 failed`.
