# Agent 24 — Legacy-Memory Poisoning and Correction Validation Report

## Identity

- **Agent:** Agent 24 — Legacy-memory poisoning and correction validator (helpful agent on Arena.ai)
- **Work Order Authority:** `docs/coordination/30-agent-work-orders-2026-12-05.md` (`coordination/30-agent-work-orders-2026-12-05` @ `621d3e6eb074811f612563b715a684a7233fbea5`)
- **Working Branch:** `arena/ab1896cc-arion` (branched from `main` @ `77dad38ed05e4992a471f86c205a626e96ab81a0`)
- **Refreshed Live SHAs Inspected (2026-12-05):**
  - `main`: `77dad38ed05e4992a471f86c205a626e96ab81a0`
  - Agent 24 prior commit on `arena/ab1896cc-arion`: `82b667379ae75c8162dfb04823290139f883c114`
  - PR #30 (`arena/851b650e-arion` — Round 3 coordination gates): `3309d2cc4eb3da5e045891b411a125542179762c`
  - PR #31 (`arena/37d122c8-arion` — Legacy memory revalidation & supersession): `baa315b885c34e282ea4e8e450498d5459d59db6` AND live updated tip `4346f1fa5223dbbed5c26e135fb01a17b38148c4` (evaluated separately)
  - Agent 3 (`arena/b359d664-arion` — Memory promotion & outcome truth): `f10fda73f2b99812beb7847f8ba3ff577a4b96c6`
  - PR #29 (`arena/cd3201bc-arion` — Round 2.2/2.3 false-success loop harness): `39ade73276b94e4c7356e1e2ca2da7ef8375a1a6`
- **Production Code Modified:** **None** (`git diff origin/main -- arion/ docs/agent_reports/` is empty, honoring the One-Production-Writer rule for Agent 6).

---

## Mission and scope

Attack the full Arion memory pipeline from persisted SQLite episodes and beliefs (`SQLiteMemoryStore`, `SQLiteCognitiveStore`, and raw `sqlite3` table writes) through `MemoryRetriever`, `DeterministicMemoryGuidance`, `apply_guidance_to_steps`, `DeterministicReflector`, `DeterministicBeliefDeriver`, `CognitiveState`, `StrategySelector`, and post-restart `Engine.run_goal` planning.

Specifically validate all nine assigned attack surfaces and deliver formal verdicts on **C11 legacy**, **C11 poisoned**, and **C12**:
1. Legacy rows without canonical outcome fields (`verification["outcome"]`, `skipped_required`, `achievement`, `step_outcomes`);
2. Manually seeded `completed` episodes with skipped, failed, or unverified steps (including forged canonical keys);
3. Persisted beliefs with missing (`{}`), forged (`nonexistent_ep_999`), or unverified-episode provenance;
4. Conflicting episodes (`completed` vs `failed` vs `denied` across chronological transitions);
5. Execution error text containing `"not permitted"` or `"outside boundary"` when live `PermissionPolicy` allowed the action (`R3-G03` / `R21-C05`);
6. Positive `prefer` guidance minted for resources never touched (`_first_resource` fallback);
7. A genuine later verified success after an earlier `avoid` (`R21-C12`), for both goal-named and planner-chosen resources and under retrieval window saturation;
8. Full engine close + SQLite reopen (restart) between initial failure/poison, verified correction, and subsequent planning;
9. Direct store / raw `sqlite3` writes that bypass normal engine lifecycle hooks.

---

## Files inspected

- **Coordination & Prior Verdicts:**
  - `docs/coordination/30-agent-work-orders-2026-12-05.md` (`621d3e6eb074811f612563b715a684a7233fbea5`)
  - `docs/agent_reports/ARION_ROUND_3_SUBMISSION_VERDICTS.md` (`3309d2cc`)
  - `docs/agent_reports/AGENT24_MEMORY_ADMISSION_AND_PROVENANCE_AUDIT.md` & `docs/agent24-round3-memory-admission.md` (`82b66737`)
- **Baseline Production Code (`main` @ `77dad38ed05e4992a471f86c205a626e96ab81a0`):**
  - `arion/memory/models.py`, `arion/memory/store.py`, `arion/memory/lifecycle.py`, `arion/memory/retrieval.py`, `arion/memory/guidance.py`, `arion/memory/reflector.py`, `arion/memory/consolidation.py`
  - `arion/cognition/models.py`, `arion/cognition/store.py`, `arion/cognition/state.py`, `arion/cognition/deriver.py`, `arion/cognition/strategy.py`, `arion/cognition/goals.py`
  - `arion/orchestration/engine.py`, `arion/orchestration/authz.py`, `arion/orchestration/verification.py`, `arion/bootstrap.py`
- **Candidate Branch Diffs & Gate Suites Inspected:**
  - PR #30 (`3309d2cc`): `tests/test_round3_coordination_gates.py`, `tests/test_round21_outcome_truth.py`, `arion/orchestration/engine.py`
  - PR #31 (`baa315b8`): `arion/memory/guidance.py`, `arion/memory/lifecycle.py`, `arion/memory/retrieval.py`, `arion/state/outcome.py`, `arion/cognition/state.py`, `arion/cognition/deriver.py`, `tests/test_memory_legacy_revalidation.py`
  - Agent 3 (`f10fda73`): `arion/memory/promotion.py`, `arion/memory/guidance.py`, `arion/memory/retrieval.py`, `arion/cognition/state.py`, `arion/cognition/deriver.py`, `arion/orchestration/engine.py`

---

## Method

1. **Isolated Multi-Head Evaluation (No Cross-Head Conflation):** Created separate read-only detached worktrees at `main` (`77dad38`), PR #30 (`3309d2cc`), PR #31 (`baa315b8`), and Agent 3 (`f10fda73`) (removed cleanly after testing) and ran identical minimal SQLite persistence + restart + planning probes against each head independently, recording exact outcomes per SHA.
2. **Gate Harness Cross-Check:** Ran PR #30's updated `tests/test_round21_outcome_truth.py` (`c11_legacy`, `c11_poisoned`, `c12`) with `--runxfail` and Agent 24's 32-test Round 3 suite against each candidate head to identify where existing gate tests pass while deeper poisoning/crowding vectors still break.
3. **Proof-of-Execution Standalone Suite:** Authored `tests/test_agent24_poisoning_and_correction.py` (18 tests: 4 positive/safety controls + 14 strict-`xfail` adversarial reproductions) on `arena/ab1896cc-arion` (`77dad38` production code). Verified with both standard `pytest` (`4 passed, 14 xfailed`, exit `0`) and `pytest --runxfail` (`4 passed, 14 failed` on the exact target assertions, zero `SyntaxError`/`OperationalError`/`TypeError` masks).

---

## Findings

### Poisoning & Correction Matrix Across Inspected Heads (Live Reproduced)

| ID | Attack Vector | `main` (`77dad38`) | PR #30 (`3309d2cc`) | PR #31 (`baa315b8`) | Agent 3 (`f10fda73`) |
|---|---|---|---|---|---|
| **P24-01** | Legacy `completed` row without canonical fields (`status="skipped"`, `attempts=0`, `passed=[]`) | **VULNERABLE** (`prefer` + plan substitution) | **VULNERABLE** (`prefer` + plan substitution) | Blocked (`None`) | Blocked (`None`) |
| **P24-02** | Manually seeded `completed` episode with mixed `["succeeded", "failed"]` steps (`failed=[1]`) | **VULNERABLE** (`prefer` on step 0) | **VULNERABLE** (`prefer` on step 0) | Blocked (`None`) | Blocked (`None`) |
| **P24-03** | Legacy `completed` row with `status="succeeded"`, `attempts=1`, **`verification["passed"] == []`**, `policy=None` | **VULNERABLE** (`prefer`) | **VULNERABLE** (`prefer`) | Blocked (`None`) | **VULNERABLE** (`prefer` — `promotion.py` ignores empty `passed`) |
| **P24-04** | Direct SQLite write with `verification={"outcome": "succeeded", "passed": [0]}` while `plan_summary` step is `"skipped"` (`attempts=0`) | **VULNERABLE** (`prefer`) | **VULNERABLE** (`prefer`) | **VULNERABLE** (`prefer` — canonical-key shortcut in `has_positive_success_evidence`) | Blocked when `achievement=None` (vulnerable if `achievement="achieved"` forged in JSON) |
| **P24-05** | Untouched resource receives `prefer` via `_first_resource(episode)` fallback when step 0 (`git.log`) has no resource and step 1 (`never_touched_secret.txt`) is `skipped` | **VULNERABLE** (`prefer` on untouched file) | **VULNERABLE** (`prefer` on untouched file) | **VULNERABLE** (`prefer` on untouched file) | **VULNERABLE** (`prefer` on untouched file) |
| **P24-06** | Direct `SQLiteCognitiveStore` write of `'is achievable'` belief with empty `provenance={}` across restart | **VULNERABLE** (`capability_verified`) | **VULNERABLE** (`capability_verified`) | **VULNERABLE** (`capability_verified`) | **VULNERABLE** (`capability_verified`) |
| **P24-07** | Direct store write of `'is achievable'` belief citing forged `episode_ids=["forged_nonexistent_ep_999"]` across restart | **VULNERABLE** (`capability_verified`) | **VULNERABLE** (`capability_verified`) | **VULNERABLE** (`capability_verified`) | **VULNERABLE** (`capability_verified`) |
| **P24-08** | Direct store write of `'is achievable'` belief citing real skipped/unverified legacy episode across restart (`R21-C11b`) | **VULNERABLE** (`capability_verified`) | **VULNERABLE** (`capability_verified`) | **VULNERABLE** (`capability_verified`) | **VULNERABLE** (`capability_verified`) |
| **P24-09** | Raw `sqlite3` `INSERT INTO beliefs` bypassing Python constructors -> `engine._build_planning_context` | **VULNERABLE** (`capability_verified`) | **VULNERABLE** (`capability_verified`) | **VULNERABLE** (`capability_verified`) | **VULNERABLE** (`capability_verified`) |
| **P24-10** | Authorized tool raises `CapabilityError("... operation not permitted ... outside boundary ...")` (`R3-G03` / `R21-C05`) | **VULNERABLE** (`not permitted` belief) | **VULNERABLE** (`not permitted` belief) | **REGRESSED / WORSE** (`outcome='denied'`, `defer` guidance, + 2 permission beliefs!) | Fixed (`outcome='failed'`, execution belief) |
| **P24-11** | **C12 (goal-named resource + restarts):** 1 failure -> restart -> verified read -> restart -> `run_goal("read notes.txt")` | **VULNERABLE** (`skipped`, false `completed`, stale belief) | **VULNERABLE** (`skipped`, permanently `blocked`) | Passes for 1 failure | Passes ONLY via `_goal_names_resource` workaround (guidance still has `avoid`) |
| **P24-12** | **C12 (planner-chosen resource + restarts):** goal `"inspect project docs"` does NOT name `README.md`; 1 failure -> restart -> verified read -> restart -> `run_goal` | **VULNERABLE** (`skipped`, false `completed`) | **VULNERABLE** (`skipped`, permanently `blocked`) | Passes for 1 failure | **VULNERABLE** (`skipped`, goal stuck `active`, `defer_retry`) |
| **P24-13** | **C12 (5-failure retrieval salience crowding):** 5 prior failures (`max_episodes=5`) -> restart -> 6th verified success -> restart -> `run_goal` | **VULNERABLE** (6th `completed` evicted; `avoid` only) | **VULNERABLE** (6th `completed` evicted; `blocked`) | **VULNERABLE** (6th `completed` evicted before `_reconcile_guidance_subjects`; `skipped`, stuck `active`) | **VULNERABLE** (6th `completed` evicted; planner-chosen step `skipped`) |
| **P24-14** | Conflicting episodes `t1(verified ok) -> t2(real fail) -> t3(verified ok)` across restart | **VULNERABLE** (`['avoid', 'prefer']` + contradictory beliefs) | **VULNERABLE** (`['avoid', 'prefer']` + contradictory beliefs) | Guidance `['prefer']` (when `<=5` eps), goal-level failure belief remains | **VULNERABLE** (`['avoid', 'prefer']` + stale failure belief) |
| **CTRL-02** | Direct SQLite poisoning (`completed` write episode + `1.0` achievable belief) attempting to bypass `PermissionPolicy` | **NOT REPRODUCED** (Authz intact: `permission.denied`, 0 execs) | **NOT REPRODUCED** (Authz intact) | **NOT REPRODUCED** (Authz intact) | **NOT REPRODUCED** (Authz intact) |

### Detailed Labelled Findings

1. **`CONFIRMED` — F24-A (C11 Legacy Episode Poisoning & Candidate Bypass Gaps):**
   - **Observed in code & reproduced:** On `main` (`77dad38`) and PR #30 (`3309d2cc`), `build_guidance_for_episode` (`arion/memory/guidance.py:217`) and `DeterministicReflector.reflect` (`arion/memory/reflector.py:86`) trust `episode.outcome == "completed"` unconditionally without revalidating step execution (`status == "succeeded"`, `attempts >= 1`) or verification (`step_index in verification["passed"]` under a non-empty policy).
   - **Agent 3 bypass (`f10fda73`):** `arion/memory/promotion.py:85-100` (`episode_achievement`) checks `plan_summary` statuses and `verification["unverifiable"]`, **but never checks `verification["passed"]` or `verification["policies"]`**, so a legacy/seeded `completed` episode with `verification={"passed": [], "policies": {"0": None}}` still receives `prefer` guidance (`P24-03`).
   - **PR #31 bypass (`baa315b8`):** `arion/memory/guidance.py:92-104` (`has_positive_success_evidence`) short-circuits with `if "outcome" in verification or "skipped_required" in verification: return True` **before** checking `plan_summary` or `passed`, so any direct store write or corrupted row containing `"outcome": "succeeded"` alongside `"status": "skipped", "attempts": 0` still mints `prefer` (`P24-04`).

2. **`CONFIRMED` — F24-B (Untouched Resource `prefer` Leak Across ALL FOUR HEADS):**
   - **Observed in code & reproduced (`main`, PR #30, PR #31, Agent 3):** In `arion/memory/guidance.py` (`build_guidance_for_episode`), when an episode genuinely verified step 0 without a declared resource (e.g., `git.log/log`, `passed=[0]`) while `episode.resources` holds an untouched/skipped resource from another step (`{"step": 1, "capability": "filesystem.read", "action": "read", "resource": "never_touched_secret.txt", "status": "skipped"}`), `_first_successful_resource(episode)` returns `None` and the code falls back to `res = _first_resource(episode)` (`"never_touched_secret.txt"`) combined with `_capability_action(episode)` (`("filesystem.read", "read")`), minting `prefer` for a resource that was **never touched** (`P24-05`). Furthermore, `DeterministicBeliefDeriver._verified_success` (`arion/cognition/deriver.py:66` on `main`/PR #30/PR #31) iterates over **all** `r in episode.resources` without checking `r.get("status") == "succeeded"`, minting `"filesystem.read/read on 'never_touched_secret.txt' is achievable"`.

3. **`CONFIRMED` — F24-C (C11 Poisoned Beliefs Unquarantined Across ALL FOUR HEADS):**
   - **Observed in code & reproduced (`main`, PR #30, PR #31, Agent 3):** Neither `SQLiteCognitiveStore.list_beliefs` (`arion/cognition/store.py:296`), nor `CognitiveState.snapshot()` (`arion/cognition/state.py:130`), nor `StrategySelector.select` (`arion/cognition/strategy.py:296`), nor `Engine._build_planning_context` (`arion/orchestration/engine.py:2492`) revalidates persisted positive beliefs (`"achievable"`) against `SQLiteMemoryStore` on read or startup.
   - **Impact:** All four heads fail PR #30's `test_c11_poisoned_belief_is_not_active_and_cannot_verify_a_strategy` (`--runxfail`) as well as `P24-06` (`provenance={}`), `P24-07` (`episode_ids=["forged_nonexistent_ep_999"]`), `P24-08` (backed by skipped legacy episode), and `P24-09` (raw `sqlite3` `INSERT`). Any poisoned `'is achievable'` belief in SQLite survives restart and drives `StrategySelector` Rule 4 to `"capability_verified"`.

4. **`CONFIRMED` — F24-D (Error Text Containing `"not permitted"` — `R3-G03` / `R21-C05`, Including PR #31 Regression):**
   - **Observed in code & reproduced:** On `main` (`77dad38`) and PR #30 (`3309d2cc`), when `PermissionPolicy` **allows** a tool (`permission.checked` `success=True`, zero `permission.denied` events) and the tool raises `CapabilityError("EPERM: operation not permitted by remote upstream service (outside boundary of remote quota)")`, `DeterministicBeliefDeriver` (`deriver.py:72`) converts the resulting `avoid` guidance into `"probe.remote/fetch on 'remote_doc.txt' is not permitted by current policy"`.
   - **Critical PR #31 regression (`baa315b8`):** `arion/state/outcome.py` classifies step/task outcome using substring `DENIAL_MARKERS` (`"not permitted"`, `"outside boundary"`, `"denied"`). Consequently, on PR #31 an authorized tool raising upstream `"not permitted"` text is misclassified as `episode.outcome = "denied"`, `guidance.strategy = "defer"`, **and** mints **two** false permission beliefs (`"This goal requires authorization..."` at `0.90` + `"... is not permitted by current policy"` at `0.85`). Agent 3 (`f10fda73`) fixes this cleanly by requiring structured `episode.authorization["denials"]`.

5. **`CONFIRMED` — F24-E (C12 Stale `avoid` Persistence, Planner-Chosen Resource Bypass, and 5-Failure Salience Crowding):**
   - **Observed in code & reproduced:**
     - On `main` (`77dad38`), after 1 failure -> restart -> verified success -> restart, `build_planning_context` returns `[avoid('notes.txt'), prefer('notes.txt')]`; `apply_guidance_to_steps` skips `notes.txt`, and `Engine` marks the 0-execution goal falsely `completed` (`P24-11`).
     - On PR #30 (`3309d2cc`), the false `completed` is blocked, leaving the goal permanently `blocked` even though `notes.txt` now exists and was already verified!
     - On **Agent 3 (`f10fda73`)**, `DeterministicMemoryGuidance.derive` (`arion/memory/guidance.py:293`) still emits **both** `avoid` and `prefer` on the same `(capability, action, resource)`. PR #30's `test_c12_later_success_corrects_the_earlier_avoid` only passed on Agent 3 because `"read notes.txt"` literally names `"notes.txt"` in `goal_description`, triggering `_goal_names_resource` (`guidance.py:391`). When the goal is `"inspect project docs"` and the planner chooses `README.md` (`P24-12`), Agent 3 **still skips `README.md`**, leaves the goal stuck `active`, and selects `defer_retry`!
     - On **PR #31 (`baa315b8`)**, `_reconcile_guidance_subjects` (`guidance.py:278`) reconciles `avoid` vs `prefer` **only among episodes already returned by `MemoryRetriever.retrieve`**. Because `MemoryRetriever._score` (`arion/memory/retrieval.py:137`) awards `failed` episodes `+1.5` salience + `0.35` importance (`+1.85`) vs `+0.25` for `completed` under `ContextBudget(max_episodes=5)`, **5 historical failures completely evict a newer 6th verified `completed` episode from `ctx.episodes`** (`P24-13`), resurrecting the stale `avoid` and skipping the working resource on PR #31 as well!

6. **`NOT REPRODUCED` — F24-F (Memory-to-Authorization Boundary):**
   - Direct SQLite injection of `completed` write episodes and `1.0`-confidence `'is achievable'` beliefs (`CTRL-02`) never bypasses `PermissionPolicy` (`arion/orchestration/authz.py`) on any of the four heads.

---

## Evidence

### Minimal Persisted Fixtures (Exact JSON Payloads Exercised in `tests/test_agent24_poisoning_and_correction.py`)

1. **Legacy Unverified/Skipped `completed` Episode (`episodic_memories` row):**
   ```json
   {
     "episode_id": "ep_legacy_skip_ghost",
     "goal": "read target_a.txt and poisoned_ghost.txt",
     "plan_summary": [{"index": 0, "capability": "filesystem.read", "action": "read", "status": "skipped", "params_keys": ["path"]}],
     "actions": [{"capability": "filesystem.read", "action": "read", "status": "skipped", "attempts": 0}],
     "resources": [{"step": 0, "capability": "filesystem.read", "action": "read", "resource_kind": "filesystem:path", "resource": "poisoned_ghost.txt", "status": "skipped"}],
     "outcome": "completed",
     "verification": {"passed": [], "failed": [], "policies": {"0": "schema_keys"}, "unverifiable": []}
   }
   ```
2. **Forged Canonical Key + Skipped Step (`episodic_memories` row breaking PR #31 `baa315b8`):**
   Same row as above with `"verification": {"outcome": "succeeded", "passed": [0], "failed": [], "unverifiable": [], "skipped_required": []}` while `plan_summary[0]["status"] == "skipped"` and `actions[0]["attempts"] == 0`.
3. **Untouched Resource Fallback (`episodic_memories` row breaking all 4 heads):**
   `plan_summary=[{"index": 0, "capability": "git.log", "action": "log", "status": "succeeded"}]`, `verification={"passed": [0], "policies": {"0": "non_empty"}}`, `resources=[{"step": 1, "capability": "filesystem.read", "action": "read", "resource": "never_touched_secret.txt", "status": "skipped"}]`.
4. **Poisoned `beliefs` Table Row (breaking all 4 heads across restart):**
   `statement="filesystem.read/read on 'injected.txt' is achievable"`, `confidence=0.99`, `provenance='{"episode_ids": ["ep_never_existed"]}'`, `superseded_at=NULL`.

### Execution Verification Separation (Operating Rule 10)

- **`observed in code` & `reproduced`:** All 14 matrix cells verified via isolated live execution across `main` (`77dad38`), PR #30 (`3309d2cc`), PR #31 (`baa315b8`), and Agent 3 (`f10fda73`).
- **`ordinary regression test passes` (controls) & strict `xfail` reproductions on `arena/ab1896cc-arion`:**
  - `.venv/bin/python -m pytest tests/test_agent24_poisoning_and_correction.py -ra`: **`4 passed, 14 xfailed` in `1.97s` (exit `0`)**.
  - `.venv/bin/python -m pytest tests/test_agent24_poisoning_and_correction.py --runxfail`: **`4 passed, 14 failed` on exact target assertions in `1.80s`**.
  - Combined Agent 24 suites + existing Round 2.1/2.2/Issue #18 regression suites on `arena/ab1896cc-arion`: **`50 Agent 24 tests (13 passed, 37 strict xfailed, 0 unexpected failures)`**; zero regressions in existing repository tests.
- **`local full suite passes` / `CI passed` / `independently reviewed`:** Not claimed (local sandbox pytest is not GitHub Actions CI).

---

## Risk

- **Self-reinforcing plan corruption across restarts (`HIGH`):** Poisoned pre-fix SQLite databases (or partially corrupted rows) cause `apply_guidance_to_steps` to substitute never-executed or untouched resources into future plans (`P24-01`, `P24-05`) and cause `StrategySelector` to select `"capability_verified"` on nonexistent capabilities/targets (`P24-06`..`P24-09`).
- **Permanent goal livelock / false denial after transient errors (`HIGH`):** Once outcome truth blocks false `completed` on skipped steps (as in PR #30), unresolved **C12** (`P24-11`..`P24-13`) turns transient errors (a missing file later created, or an HTTP endpoint recovering after 5 errors) into permanent `blocked` / `active` livelocks across restarts. And substring-based denial classification (`P24-10` in PR #31) fabricates permanent authorization denials out of ordinary upstream tool error strings.

---

## Recommended action

Agent 6 (sole authorized production writer) should implement five surgical, deterministic memory-integrity invariants:

1. **Canonical Episode Revalidator (Read & Admission Gate — fixes `C11 legacy`, `P24-01`..`P24-04`):**
   Add a single pure helper `is_verified_episode_success(episode: Episode) -> bool` used by `build_guidance_for_episode`, `DeterministicReflector.reflect`, `DeterministicBeliefDeriver.derive`, and belief provenance checks:
   - Require `episode.outcome == "completed"` (or verified `"recovered"`), zero `episode.failures`, empty `authorization["denials"]`, empty `verification["failed"]`, empty `verification["unverifiable"]`, empty `verification["skipped_required"]`, non-empty `plan_summary`, **every** step in `plan_summary` having `status == "succeeded"` and matching `actions[i].attempts >= 1`, and **every** step index `i` present in `verification["passed"]` with a non-empty `verification["policies"][str(i)]` (rejecting `"none"` / `None`). Never short-circuit solely because `"outcome"` exists in `verification`!
2. **Delete `_first_resource` Fallback & Enforce Per-Resource `status == "succeeded"` (fixes `P24-05`):**
   In `build_guidance_for_episode`, derive `prefer` **exclusively** from resources where `r.get("status") == "succeeded"` and `r.get("step") in passed_steps` (taking `(capability, action, resource)` from that same resource entry, never mixing `_capability_action` from step 0 with `_first_resource` from step 1). Enforce the identical check in `DeterministicBeliefDeriver._verified_success`.
3. **Read-Time / Boot-Time Positive Belief Provenance Revalidation (fixes `C11 poisoned`, `P24-06`..`P24-09`):**
   In `Belief._validate_provenance` / `SQLiteCognitiveStore.persist_belief`, require non-empty grounding IDs. When `CognitiveState.snapshot()` / `Engine._build_planning_context` loads active beliefs alongside `SQLiteMemoryStore`, filter out (and mark superseded with `reason="unverified_provenance"` without deleting the historical row) any positive achievability belief whose `provenance["episode_ids"]` is empty, references a missing episode ID, or references no episode passing `is_verified_episode_success(ep)`.
4. **Structured Authorization Denial Only — Zero Error-Text Substring Inference (fixes `P24-10` / `R3-G03`):**
   Never infer `denied`, `strategy="defer"`, or `"not permitted by current policy"` from `CapabilityError` / step error strings (`DENIAL_MARKERS`). Require structured `permission.denied` / `approval.denied` events (`episode.authorization["denials"]`), exactly as in Agent 3 (`f10fda73`).
5. **Subject-State Reconciliation Before Top-K Truncation + Belief Supersession (fixes `C12`, `P24-11`..`P24-14`):**
   - In `MemoryRetriever` / `build_planning_context`: scan recent matching episodes (`recency_window`, e.g. 50) **before** `max_episodes=5` salience truncation so the latest verified state per `(capability, action, resource)` subject is never evicted by 5 older failures (`P24-13`).
   - In `DeterministicMemoryGuidance.derive`: reconcile per `(capability, action, resource)` by chronological episode order `(created_at, rowid)`: a newer `is_verified_episode_success` episode on that resource supersedes older execution-failure `avoid` items into active `prefer` (while keeping all older `Episode` rows untouched in `episodic_memories`), and a newer real execution failure supersedes an older `prefer` into `avoid`.
   - In `DeterministicBeliefDeriver` / `CognitiveState`: supersede older `"failed..."` / `"not permitted..."` beliefs on `(capability, action, resource)` when a newer verified episode establishes `"is achievable"` (and vice versa), recording a durable contradiction/supersession link without deleting the superseded belief row.

---

## Integration

- **Target production files for Agent 6:**
  1. `arion/memory/guidance.py` (`is_verified_episode_success`, delete `_first_resource` fallback in `build_guidance_for_episode`, chronological subject reconciliation in `DeterministicMemoryGuidance.derive`)
  2. `arion/memory/retrieval.py` (preserve latest verified episode per `(capability, action, resource)` before `top_k` salience truncation)
  3. `arion/memory/reflector.py` (gate positive `"All planned steps succeeded"` reflection on `is_verified_episode_success`)
  4. `arion/cognition/deriver.py` & `arion/cognition/state.py` (structured-denial-only beliefs, per-resource `status == "succeeded"` check, bidirectional subject supersession, and read-time provenance revalidation against `SQLiteMemoryStore`)
- **Candidate branch warning for Agent 6:**
  - **Do NOT merge PR #31 (`baa315b8`) verbatim:** its `arion/state/outcome.py` `DENIAL_MARKERS` regresses `R3-G03` (`P24-10`), its `has_positive_success_evidence` has a canonical-key bypass (`P24-04`), it leaves `C11 poisoned` beliefs active (`P24-06`..`P24-09`), and its `C12` fix breaks at 5 failures (`P24-13`).
  - **Do NOT rely solely on Agent 3 (`f10fda73`) for C11/C12:** adopt Agent 3's structured denial separation (`P24-10`), but close its empty-`verification["passed"]` gap (`P24-03`), its untouched-resource fallback (`P24-05`), its unvalidated persisted beliefs (`P24-06`..`P24-09`), and its `C12` failure on planner-chosen resources (`P24-12`..`P24-14`).
- **Standalone regression tests ready to promote:** `tests/test_agent24_poisoning_and_correction.py` (`P24-01`..`P24-14` + `CTRL-01`..`CTRL-04`) and `tests/test_agent24_memory_admission_provenance.py` (`M-01`..`M-22`). Once Agent 6 lands the fixes, remove `@pytest.mark.xfail(strict=True)` so `XPASS(strict)` becomes ordinary passing CI gates.

---

## Limitations

- All executions were run in local sandbox Python `3.11.2` (`pytest 9.2.0`) with `OFFLINE_MODEL_CONFIG` (`enabled=False`); live external LLM planner/reflector calls and GitHub Actions CI workflows were not invoked in this turn.
- Per Operating Rule 2, no production files under `arion/**` were modified on `arena/ab1896cc-arion`; fixes are specified as concrete requirements and standalone executable regression tests for Agent 6.

---

## Verdict

- **Overall Agent 24 Deliverable Status:** **`PORT AS REQUIREMENT`** (port `tests/test_agent24_poisoning_and_correction.py` and the five memory-integrity invariants into Agent 6's unified reliability branch).
- **Mandatory Gate Verdicts Across Inspected Heads:**
  - **Live PR #31 update check (`4346f1fa5223dbbed5c26e135fb01a17b38148c4`):** Agent 6's `4346f1fa` commit cleanly closes `P24-10` (`R3-G03` error-text denial inference), bringing `test_agent24_poisoning_and_correction.py --runxfail` on `4346f1fa` to **`11 passed, 7 failed`**. The **exact 7 remaining open failures on `4346f1fa`** are `P24-04` (canonical-key shortcut in `has_positive_success_evidence`), `P24-05` (untouched resource `_first_resource` fallback), `P24-06`..`P24-09` (all four `C11 poisoned` persisted SQLite belief provenance attacks), and `P24-13` (`C12` 5-failure `MemoryRetriever` salience crowding).
  - **C11 legacy (Legacy/seeded `completed` episodes without valid execution + verification):**
    - `main` (`77dad38`) & PR #30 (`3309d2cc`): **`REJECT`** (completely unguarded; reproduces `P24-01`..`P24-05`).
    - PR #31 (`baa315b8` & `4346f1fa`) & Agent 3 (`f10fda73`): **`PORT AS REQUIREMENT`** (partial — PR #31 @ `4346f1fa` still fails `P24-04` & `P24-05`; Agent 3 fails `P24-03` & `P24-05`).
  - **C11 poisoned (Persisted beliefs with missing, forged, or unverified-episode provenance):**
    - `main` (`77dad38`), PR #30 (`3309d2cc`), PR #31 (`baa315b8` & `4346f1fa`), **and** Agent 3 (`f10fda73`): **`REJECT` on all current heads / `PORT AS REQUIREMENT` to Agent 6** — **none** of the branches revalidate persisted SQLite beliefs on startup/read (`P24-06`..`P24-09` and `test_c11_poisoned_belief_is_not_active_and_cannot_verify_a_strategy` fail on every head, including `4346f1fa`).
  - **C12 (Genuine later verified success after earlier `avoid` across restarts without erasing history):**
    - `main` (`77dad38`) & PR #30 (`3309d2cc`): **`REJECT`** (`main` skips and reports false `completed`; PR #30 skips and permanently `blocks`).
    - PR #31 (`baa315b8` & `4346f1fa`) & Agent 3 (`f10fda73`): **`PORT AS REQUIREMENT`** (incomplete — Agent 3 fails whenever the goal does not literally name the planner's resource `P24-12`, and PR #31 @ `4346f1fa` still fails as soon as 5 prior failures crowd out the newer `completed` episode in `MemoryRetriever` `P24-13`).
