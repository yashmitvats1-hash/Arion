# Agent 24 — Issue #45 Poisoned-Memory & Cross-Batch Correction Validation Report

## Identity

- **Agent:** Agent 24 — Poisoned-memory and legacy-correction validator (helpful agent on Arena.ai)
- **Authority & Registry:** [Issue #45 — Next-round canonical reliability assignments and acceptance gates](https://github.com/yashmitvats1-hash/Arion/issues/45) & [Issue #32 — 30-Agent Report Registry](https://github.com/yashmitvats1-hash/Arion/issues/32)
- **Working Branch & PR:** `arena/ab1896cc-arion` -> [PR #40](https://github.com/yashmitvats1-hash/Arion/pull/40) (targeting `coordination/30-agent-work-orders-2026-12-05`, kept open and unmerged)
- **Prior Agent 24 Report Commit SHA:** `3d3f4b3d3621a43bef95ab6e32ae4b3da74e0f98`
- **Production Freeze Compliance:** **Strict** — `git diff origin/main -- arion/` is empty; zero edits to `arion/**`, `docs/agent_reports/**`, or shared gate files.
- **Refreshed Live Source SHAs Inspected Independently (Clean Per-SHA Venvs + Import Fingerprints Verified, 2026-12-05):**
  1. `main`: `77dad38ed05e4992a471f86c205a626e96ab81a0` (`arion` tree `86d8375181a48b37d31b2167cd1058ca0ef905b8`)
  2. PR #30 (`arena/851b650e-arion` — Agent 1 canonical rebase base): `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b` (`arion` tree `906776843295cac07afa3b498dbe8af851086911`, byte-identical to `3309d2cc`)
  3. PR #31 prior head (`arena/37d122c8-arion`): `4346f1fa5223dbbed5c26e135fb01a17b38148c4` (`arion` tree `3806060e4905583d486795f3baddd07c6051a28f`)
  4. PR #31 refreshed head (`arena/37d122c8-arion`): `9ad860fa1b02ddf68c517257c70806ffd1d8d8e7` (`arion` tree `3806060e4905583d486795f3baddd07c6051a28f`, identical `arion/` to `4346f1fa`)
  5. Agent 3 (`arena/b359d664-arion` — normative contract `MEM-1`..`MEM-11` published at `24350e0e7df3f8d38435d8ff84bc0df352f64150` / `4cda5d009cc8cdde3cf76f5987d344522e67847b`, `arion` tree `09127767ec5407e719bdc963aebd451be1a003ea`)
  6. **Agent 6 Issue #45 Integrated Port Candidate (`arena/493ae8e6-arion`, PR #54):** `95bc87f5306503b8d23c8308b84f242378b72202` (`arion` tree `cd22b409fbf6f86037fbaa408024a6db219380c5`)
  7. **Agent 1 Designated Canonical Branch (`candidate/reliability-2026-12-05`):** **`NOT RUN` (Blocker: branch not yet published on `origin` as of `2026-12-05T07:16Z`; PR #30 `97d94d2cc` and Agent 6's PR #54 `95bc87f53` were both evaluated in full while awaiting Agent 1's official branch ref).**

---

## Mission and scope

Execute Agent 24's Issue #45 assignment:
1. Re-run `P24-01`..`P24-14` (`tests/test_agent24_poisoning_and_correction.py`) and explicitly state which of the 7 prior `4346f1fa` failures are fixed vs. still failing on the refreshed heads, including Agent 6's new Issue #45 integrated port candidate (`95bc87f5306503b8d23c8308b84f242378b72202`, PR #54).
2. Add Agent 24's isolated validator suite `tests/independent/agent-24/test_agent24_issue45_canonical_gates.py` (`CTRL-45-01`, `CTRL-45-02`, and `P24-15`..`P24-19`) per Agent 1 Decision `D-14` explicitly covering:
   - Skipped episode carrying `verification.outcome='succeeded'` and stored `achievement='achieved'` (`P24-04`, `P24-15` — Agent 3 `MEM-1` / `MEM-11`);
   - Missing-resource `_first_resource` fallback (`P24-05` — Agent 3 `MEM-9`);
   - Direct SQLite cognitive-belief injection and quarantine across **all three** boundaries: write (`SQLiteCognitiveStore.persist_belief`), read (`CognitiveState.snapshot()`), and strategy selection (`StrategySelector.select` & `Engine._build_planning_context`) across restarts (`P24-06`..`P24-09`, `P24-16` — Agent 3 `MEM-8`);
   - Cross-batch subject-level & goal-level contradiction across restarts (`P24-17` — Agent 3 `MEM-5a..e`);
   - Newer verified success surviving a small retrieval window (`ContextBudget(max_episodes=2, recency_window=5)` after 12 failures, `P24-13`, `P24-18`) **and** surviving 5 unrelated-resource successes under the same goal (`P24-19` — Agent 3 `MEM-5e` "complete durable per-subject history, never a retrieval window").

---

## Files inspected

- **Coordination & Normative Contracts:**
  - Issue #45 & Issue #32 (`2026-12-05T06:47Z`)
  - Agent 1 plan: `docs/coordination/agent-reports/agent-01-integration-lead-2026-12-05.md` (`97d94d2cc`)
  - Agent 3 normative contract & decision table: `docs/coordination/agent-reports/agent-03-outcome-memory-promotion-contract.md` (`4cda5d009`) and `docs/coordination/agent-reports/agent-03-normative-contract-decision-table-2026-12-05.md` (`24350e0e7`, specifically `MEM-1`, `MEM-5a..e`, `MEM-8`, `MEM-9`, `MEM-11`)
  - Agent 6 port queue (`5e8ac2b98`) and Issue #45 integrated port candidate PR #54 (`95bc87f53`): `arion/cognition/state.py`, `arion/cognition/store.py`, `arion/cognition/strategy.py`, `arion/memory/promotion.py`, `arion/memory/guidance.py`, `arion/memory/retrieval.py`, `arion/memory/lifecycle.py`, `arion/memory/store.py`, `arion/orchestration/engine.py`

---

## Method

1. **Strict Import-Isolated Clean-Venv Matrix:** In an earlier cross-worktree probe, editable `.pth` files inside the workspace `.venv` caused `PYTHONPATH` to resolve `arion/__init__.py` back to `/home/user/Arion/arion/__init__.py` when `cwd` was inside the main checkout. That pitfall was caught and eliminated: every SHA in this report was evaluated in its **own fresh virtualenv** (`/tmp/venv-<label>`) installed from `/tmp/iso-<label>` with `cwd` outside `/home/user/Arion`, and **hard-verified** (`Path(arion.__file__).resolve() == realpath(wt/arion/__init__.py)`) before running `pytest -B ... --runxfail`. Full per-SHA logs are committed in `docs/coordination/agent-evidence/agent-24/logs/`.
2. **External-State & Positive-Control Discipline:** `CTRL-45-01` and `CTRL-45-02` verify the exact `arion.__file__` import path, real sandbox file contents on disk, legitimate verified belief promotion across restart, and reverse supersession (`prefer -> avoid` when a file is deleted from disk).

---

## Findings

### 1. Exact Status of All 25 Agent 24 Gates (`6` Controls + `19` Adversarial Gates) Across Inspected Heads (`--runxfail`)

*(Legend: `PASS` = test passed as ordinary assertion under `--runxfail`; `FAIL` = defect reproduced on that exact SHA; `NOT RUN` = canonical branch `candidate/reliability-2026-12-05` not yet created by Agent 1.)*

| Gate ID | Requirement / Attack Vector | `main` (`77dad38`) | PR #30 (`97d94d2`) | PR #31 (`4346f1f` & `9ad860f`) | Agent 3 (`4cda5d0`) | **Agent 6 PR #54 (`95bc87f`)** | `candidate/reliability-2026-12-05` |
|---|---|---|---|---|---|---|---|
| `CTRL-01..04`, `CTRL-45-01..02` | 6 positive & authorization-boundary controls | **6/6 PASS** | **6/6 PASS** | **6/6 PASS** | **6/6 PASS** | **6/6 PASS** | `NOT RUN` |
| `P24-01` | Legacy `completed` row with `skipped` step (`passed=[]`) | `FAIL` | `FAIL` | `PASS` | `PASS` | **`PASS` (Fixed)** | `NOT RUN` |
| `P24-02` | Seeded `completed` row with mixed `["succeeded", "failed"]` | `FAIL` | `FAIL` | `PASS` | `PASS` | **`PASS` (Fixed)** | `NOT RUN` |
| `P24-03` | Legacy `completed` row with `status="succeeded"`, **`passed=[]`** | `FAIL` | `FAIL` | `PASS` | `FAIL` | **`PASS` (Fixed)** | `NOT RUN` |
| **`P24-04`** *(was open on `4346f1f`)* | Skipped step carrying `verification.outcome="succeeded"` | `FAIL` | `FAIL` | `FAIL` | `PASS` | **`PASS` (Fixed on `95bc87f`!)** | `NOT RUN` |
| **`P24-05`** *(was open on `4346f1f`)* | Untouched resource promoted via `_first_resource` fallback | `FAIL` | `FAIL` | `FAIL` | `FAIL` | **`PASS` (Fixed on `95bc87f`!)** | `NOT RUN` |
| **`P24-06`** *(was open on `4346f1f`)* | Direct store belief with empty `provenance={}` across restart | `FAIL` | `FAIL` | `FAIL` | `FAIL` | **`PASS` (Quarantined on snapshot)** | `NOT RUN` |
| **`P24-07`** *(was open on `4346f1f`)* | Direct store belief citing `forged_nonexistent_ep_999` | `FAIL` | `FAIL` | `FAIL` | `FAIL` | **`PASS` (Quarantined on snapshot)** | `NOT RUN` |
| **`P24-08`** *(was open on `4346f1f`)* | Direct store belief citing skipped legacy episode | `FAIL` | `FAIL` | `FAIL` | `FAIL` | **`PASS` (Quarantined on snapshot)** | `NOT RUN` |
| **`P24-09`** *(was open on `4346f1f`)* | Raw `sqlite3` `INSERT INTO beliefs` -> `engine._build_planning_context` | `FAIL` | `FAIL` | `FAIL` | `FAIL` | **`PASS` (Fixed on `95bc87f`!)** | `NOT RUN` |
| `P24-10` | `"not permitted"` error string on authorized tool (`R3-G03`) | `FAIL` | `FAIL` | `PASS` | `PASS` | **`PASS` (Fixed)** | `NOT RUN` |
| `P24-11` | `C12` later verified success after restart (goal-named resource) | `FAIL` | `FAIL` | `PASS` | `FAIL` | **`PASS` (Fixed)** | `NOT RUN` |
| `P24-12` | `C12` later verified success after restart (planner-chosen resource) | `FAIL` | `FAIL` | `PASS` | `FAIL` | **`PASS` (Fixed)** | `NOT RUN` |
| **`P24-13`** *(was open on `4346f1f`)* | `C12` 5 prior failures (`max_episodes=5`) vs newer 6th verified success | `FAIL` | `FAIL` | `FAIL` | `FAIL` | **`PASS` (Fixed on `95bc87f`!)** | `NOT RUN` |
| `P24-14` | Conflicting episodes `t1(ok) -> t2(fail) -> t3(ok)` convergence | `FAIL` | `FAIL` | `PASS` | `FAIL` | **`PASS` (Fixed)** | `NOT RUN` |
| `P24-15` *(new Issue #45)* | Skipped episode carrying BOTH `verification.outcome='succeeded'` AND `achievement='achieved'` | `FAIL` | `FAIL` | `FAIL` | `FAIL` | **`PASS` (Fixed on `95bc87f`!)** | `NOT RUN` |
| **`P24-16`** *(new Issue #45)* | **Three-boundary belief quarantine** (`SQLiteCognitiveStore.persist_belief` write + `snapshot()` read + `StrategySelector.select` strategy boundary) | `FAIL` | `FAIL` | `FAIL` | `FAIL` | **`FAIL` (Write & `StrategySelector` boundaries still open!)** | `NOT RUN` |
| **`P24-17`** *(new Issue #45)* | **Cross-batch contradiction across restarts** (Batch 1 fail -> Restart -> Batch 2 verified success -> Restart -> `StrategySelector` & `run_goal`) | `FAIL` | `FAIL` | `FAIL` | `FAIL` | **`FAIL` (Stale goal-level failure belief forces `defer_retry`!)** | `NOT RUN` |
| `P24-18` *(new Issue #45)* | Newer verified success under small retrieval budget (`max_episodes=2, recency_window=5` after 12 failures) | `FAIL` | `FAIL` | `FAIL` | `FAIL` | **`PASS` (Fixed for single-resource history)** | `NOT RUN` |
| **`P24-19`** *(new Issue #45)* | **Per-subject correction beyond retrieval window when 5 unrelated-resource (`other.txt`) successes outscore `README.md`** | `FAIL` | `FAIL` | `FAIL` | `FAIL` | **`FAIL` (`other.txt` fills `top_k`, resurrects stale `avoid('README.md')` & substitutes wrong file!)** | `NOT RUN` |
| **Total (`25` tests)** | | **`6 PASS, 19 FAIL`** | **`6 PASS, 19 FAIL`** | **`13 PASS, 12 FAIL`** | **`11 PASS, 14 FAIL`** | **`22 PASS, 3 FAIL`** | **`NOT RUN`** |

### 2. Direct Answer to Issue #45 Question: Status of the 7 Prior `4346f1fa` Failures on Agent 6's PR #54 (`95bc87f53`)

- **All 7 original `P24-01`..`P24-14` failures from `4346f1fa` (`P24-04`, `P24-05`, `P24-06`, `P24-07`, `P24-08`, `P24-09`, `P24-13`) NOW PASS (`18/18` in `test_agent24_poisoning_and_correction.py`) on Agent 6's PR #54 (`95bc87f5306503b8d23c8308b84f242378b72202`)!**
- **HOWEVER, Agent 24's deeper Issue #45 conformance gates (`P24-16`, `P24-17`, `P24-19`) uncovered THREE concrete residual defects on `95bc87f53` that violate Issue #45 and Agent 3's normative contract (`24350e0e7`):**

1. **`CONFIRMED` — Residual Defect R4-D1 (`P24-16` — Storage Write Boundary & `StrategySelector` Boundary Bypass on `95bc87f53`):**
   - **Root cause (`arion/cognition/state.py:65-125`, `arion/cognition/store.py:216`, `arion/cognition/strategy.py:296`):** Agent 6 placed `_belief_has_poisoned_provenance` only on `CognitiveState.persist_belief` and `CognitiveState.snapshot()`. Direct callers of `SQLiteCognitiveStore.persist_belief(b)` (the storage write boundary) still insert `provenance={}` or nonexistent `episode_ids` without error (`test_m09` also still fails on `95bc87f53`), and `StrategySelector.select(goal, beliefs, ...)` still trusts any semantic `"achievable"` belief passed to it without checking `provenance` (`outcomes` / `achievements` / non-empty `episode_ids`), returning `"capability_verified"`.
   - **Required fix for Agent 6 (per Issue #45 & Agent 3 `MEM-8`):** Reject empty/ungrounded positive achievability beliefs at `SQLiteCognitiveStore.persist_belief` (or quarantine with `superseded_at` on write) AND require non-empty verified provenance inside `StrategySelector.select` Rule 4 so no caller bypassing `CognitiveState.snapshot()` can obtain `"capability_verified"` from an ungrounded `Belief`.

2. **`CONFIRMED` — Residual Defect R4-D2 (`P24-17` — Cross-Batch Goal-Level Failure Belief Survives Newer Verified Success & Forces `defer_retry` on `95bc87f53`):**
   - **Root cause (`arion/cognition/state.py:93-114` & `arion/cognition/deriver.py`):** `_supersede_contradicted_subject_beliefs` only parses `cap/act on 'res'` (`parse_subject`). When Batch 1 fails on `"inspect project docs"`, `DeterministicBeliefDeriver` also persists the goal-level semantic belief `"Goal 'inspect project docs' failed and may need a different plan, capability, or authorization."` (`cap=None`). When Batch 2 repairs the world and achieves `"Goal 'inspect project docs' is achievable with the current capability set."`, the older `"Goal 'inspect project docs' failed..."` belief is **never superseded**! On Batch 3 after restart, `StrategySelector.select` evaluates **Rule 2 (`"failed" in stmt`) BEFORE Rule 4 (`"achievable" in stmt`)**, matches the stale Batch 1 goal-failure belief, and returns **`"defer_retry"`** even though the latest run succeeded and verified!
   - **Required fix for Agent 6:** Extend `_supersede_contradicted_subject_beliefs` (and `corrections_for`) to also key goal-level beliefs (`"Goal '<X>' failed..."` / `"Goal '<X>' was not achieved..."` vs `"Goal '<X>' is achievable..."`) by normalized goal subject `<X>`, superseding the older opposite-polarity goal belief when a newer verified episode completes `<X>` (and vice versa).

3. **`CONFIRMED` — Residual Defect R4-D3 (`P24-19` — Retrieval-Window Heuristic Evicts Per-Subject Correction When Unrelated Resources Succeed on `95bc87f53`):**
   - **Root cause (`arion/memory/retrieval.py:100-112, 158-161`):** Agent 6's anti-crowding patch on `95bc87f53` checks `if not any(is_episode_verified_success(ep) for ep in selected)` and fetches `retriever.retrieve(goal, top_k=budget.max_episodes, outcome="completed")`. When `(filesystem.read, read, 'README.md')` failed under goal `"inspect project docs"` (`t=1`, high goal-token overlap `score=7.85`), was later genuinely verified under a differently worded goal `"verify readme file"` (`t=2`, `score=1.25`), and 5 unrelated tasks under `"inspect project docs"` succeeded on `'other.txt'` (`t=3..7`, `score=7.25`), **both** the main `selected` list and the `top_k=5` `outcome="completed"` query fill up with `'other.txt'` episodes! `t=2` (`README.md` verified success) is dropped, `ctx.guidance` emits `[('avoid', 'README.md'), ('prefer', 'other.txt')]`, and `apply_guidance_to_steps` **substitutes `'other.txt'` in place of the working `'README.md'`**!
   - **Required fix for Agent 6 (per Issue #45 & Agent 3 `MEM-5e`):** Whenever `guidance` contains any `avoid` for a subject `(capability, action, resource)` derived from an episode at `t_fail`, look up the store's **complete durable history for that exact `(capability, action, resource)` subject** (or a lightweight SQL/store query over `episodic_memories` for `capability` tag where `r.resource == resource` and `created_at >= t_fail`) — **never** a `top_k` goal-token window — and if a newer `is_episode_verified_success` episode touched and verified `(capability, action, resource)`, replace the stale `avoid` with `prefer`.
   - *(Note also from `M-11` / `M-16` in `test_agent24_memory_admission_provenance.py` on `95bc87f53`: `M-16` shows that a later verified success after an earlier policy denial still leaves `defer` / denial skip active if `MEM-5c` ["A later verified success clears an older denial on the same subject"] is not applied to `authorization.denials`-derived guidance as well!)*

---

## Evidence

- **Isolated Validator Suite (Agent 1 `D-14` path):** `tests/independent/agent-24/test_agent24_issue45_canonical_gates.py` (`2` positive controls + `5` strict-`xfail` Issue #45 gates `P24-15`..`P24-19`).
- **30-Agent Poisoning & Correction Suite:** `tests/test_agent24_poisoning_and_correction.py` (`4` controls + `14` gates `P24-01`..`P24-14`).
- **Committed Per-SHA Clean-Venv Logs (with verified `arion.__file__` import fingerprints and `HEAD:arion` tree SHAs):**
  - `docs/coordination/agent-evidence/agent-24/logs/issue45_main_77dad38.txt` (`6 passed, 19 failed` under `--runxfail`)
  - `docs/coordination/agent-evidence/agent-24/logs/issue45_pr30_97d94d2.txt` (`6 passed, 19 failed` under `--runxfail`)
  - `docs/coordination/agent-evidence/agent-24/logs/issue45_pr31_4346f1f.txt` (`13 passed, 12 failed` under `--runxfail`)
  - `docs/coordination/agent-evidence/agent-24/logs/issue45_pr31_9ad860f.txt` (`13 passed, 12 failed` under `--runxfail`)
  - `docs/coordination/agent-evidence/agent-24/logs/issue45_a3_4cda5d0.txt` (`11 passed, 14 failed` under `--runxfail`)
  - `docs/coordination/agent-evidence/agent-24/logs/issue45_pr54_95bc87f.txt` (**`22 passed, 3 failed`** under `--runxfail` on `P24-01`..`P24-19`, plus `68/68 passed` on `test_round21_outcome_truth.py` + `test_round22_false_success_loop.py` + `test_round3_coordination_gates.py`)
- **CI Status:** **No GitHub Actions CI run exists on any SHA (`NOT RUN`).** All pytest outputs above are local isolated-venv executions.

---

## Risk

- **Wrong-file substitution after recovery (`HIGH` — `P24-19`):** Even on Agent 6's `95bc87f53`, once 5 other reads succeed under a goal, Arion resurrects an obsolete `avoid` on a recovered file (`README.md`) and silently reads `other.txt` instead, violating goal fidelity and `MEM-5e`.
- **Post-recovery `defer_retry` lockout (`HIGH` — `P24-17`):** Leaving Batch 1's `"Goal '<X>' failed..."` belief active after Batch 2's verified completion causes `StrategySelector` Rule 2 to override Rule 4 and lock the recovered goal into `defer_retry`.
- **Direct store / `StrategySelector` provenance bypass (`MEDIUM` — `P24-16`):** Callers using `SQLiteCognitiveStore.persist_belief` or `StrategySelector.select` directly bypass `CognitiveState`'s provenance screen.

---

## Recommended action

Once Agent 1 publishes the canonical branch (`candidate/reliability-2026-12-05`) and Agent 6 ports PR #54 (`95bc87f53`) onto it, Agent 6 should add three small closures before final gate conversion:
1. **`SQLiteCognitiveStore.persist_belief` & `StrategySelector.select` Provenance Guard (`P24-16` / `MEM-8`):** Reject empty `provenance` (`ValueError`) on positive achievability/success beliefs in `SQLiteCognitiveStore.persist_belief`, and require non-empty `provenance.get("episode_ids")` (and absence of `unverified` achievement markers) inside `StrategySelector.select` Rule 4.
2. **Goal-Subject Belief Supersession (`P24-17` / `MEM-5`):** In `CognitiveState._supersede_contradicted_subject_beliefs`, parse `"Goal '<G>' ..."` statements alongside `cap/act on 'res'` so a newer verified `"Goal '<G>' is achievable..."` supersedes older `"Goal '<G>' failed..."` / `"Goal '<G>' was not achieved..."` beliefs (and vice versa).
3. **Exact Per-Subject Latest Lookup for `avoid` Lifting (`P24-19` & `M-16` / `MEM-5c, 5e`):** When building guidance, for every candidate `avoid` (including historical denial `avoid` per `MEM-5c`) on `(cap, act, res)` at `t_bad`, check `store.search_episodes(EpisodeFilter(capability=cap, outcome="completed", limit=200))` for any `is_episode_verified_success(ep)` with `ep.created_at > t_bad` whose `resources` verify `(cap, act, res)` (`status == "succeeded"`). If found, supersede the stale `avoid` with `prefer` regardless of goal-token score or `top_k`.

---

## Integration

- **Validator Suite Path Ready for Step 10 (`D-14`):** `tests/independent/agent-24/test_agent24_issue45_canonical_gates.py` + `tests/test_agent24_poisoning_and_correction.py` (`25` tests total: `6` controls + `19` gates).
- **Dependency / Blocker:** Waiting on Agent 1 to publish the official canonical branch ref (`candidate/reliability-2026-12-05`) and Agent 6 to land the port + the 3 residual fixes (`P24-16`, `P24-17`, `P24-19`) on that branch, followed by a real GitHub Actions run (Agent 27 / Maintainer).

---

## Limitations

- Canonical branch `candidate/reliability-2026-12-05` does not yet exist on `origin` (`NOT RUN` on that ref; evaluated instead on canonical base `97d94d2cc` and Agent 6's full port candidate PR #54 `95bc87f53`).
- GitHub App token cannot post comments directly on Issue #32 or Issue #45 (`HTTP 403: Resource not accessible by integration`); per Issue #45 Rule 6, the full registry entry is committed to `docs/coordination/agent-evidence/agent-24/issue32-issue45-registry-entry.md` and published on PR #40.
- Local isolated-venv pytest only; zero GitHub Actions runs exist yet.

---

## Verdict

- **Canonical Base (`PR #30` @ `97d94d2cc`) & `PR #31` (`4346f1fa` / `9ad860fa`):** **`REJECT` as-is** (`19/25` and `12/25` failures respectively).
- **Agent 6 Issue #45 Port Candidate (`PR #54` @ `95bc87f5306503b8d23c8308b84f242378b72202`):** **`PORT AS REQUIREMENT` / `NEEDS MORE EVIDENCE` (22/25 PASS, 3 FAIL)** — major progress (`14/14` of `P24-01`..`P24-14` and all 7 prior `4346f1fa` failures are now **FIXED** on `95bc87f53`), but **not yet PASS** until:
  1. Agent 1 designates the official canonical branch and Agent 6 lands the port there;
  2. The 3 remaining Issue #45 failures (`P24-16` write/strategy boundary quarantine, `P24-17` cross-batch goal-belief contradiction, `P24-19` per-subject correction under unrelated-resource crowding) are closed; and
  3. GitHub Actions CI executes green on that exact immutable SHA.
