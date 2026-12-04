# Agent 24 — Memory Admission and Provenance Audit & Canonical Contract

- **Role:** Agent 24 — Memory Admission and Provenance Auditor (Round 2.3)
- **Date:** 2026-12-04 (UTC)
- **Working Branch:** `arena/ab1896cc-arion`
- **Baseline `main` Commit:** `77dad38ed05e4992a471f86c205a626e96ab81a0` (includes merged PR #21 audit harness on top of `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`)
- **Cross-Evaluated Candidate Branch:** PR #30 (`arena/851b650e-arion` @ `113b788ff6edb4a64d45cff3b113311a730c575a`, evaluated read-only in a disposable detached worktree)
- **Scope Compliance:** **Zero production files modified** (`git diff 77dad38 -- arion/` is empty). Memory architecture was not rewritten; authorization, verification, and approval controls remain untouched. Deliverables consist solely of isolated regression tests (`tests/test_agent24_memory_admission_provenance.py`) and this audit report + formal Memory-Admission Contract.

---

## 1. Executive Summary

Arion's memory and cognitive layers sit outside the authorization chain (`arion/orchestration/authz.py` and `arion/state/approvals.py` never read memory or beliefs), so **memory poisoning cannot directly grant permissions**. However, memory and beliefs **do** directly drive future planning (`apply_guidance_to_steps` in `arion/memory/guidance.py`) and high-level strategy selection (`StrategySelector.select` in `arion/cognition/strategy.py`).

Auditing the full learning pipeline (`Task` $\to$ `Episode` $\to$ `Reflection` $\to$ `MemoryGuidance` $\to$ `Belief` / `ConsolidationRecord` / `strategy_outcomes`) on `main` (`77dad38`) and cross-testing against the in-flight remediation candidate PR #30 (`113b788`) establishes five core findings:

1. **False Positive Knowledge Admission (`M-01`–`M-07`, `M-18`):**
   - **Reproduced on `main` (`77dad38`):** Tasks whose required steps were `SKIPPED` (`M-01`, `M-02`), steps with `verification=None` (`M-03`), HTTP 500 responses passing key-presence checks (`M-04`), vacuous `schema_keys(keys=[])` policies accepting error payloads (`M-05`), legacy zero-success episodes falling back to `_first_resource` (`M-06`), and hallucinated `ModelReflector` outputs (`M-07`) all promote into positive knowledge (`prefer` guidance, `"is achievable"` semantic/procedural beliefs, `"succeeded"` `strategy_outcomes`, and permanent `ConsolidationRecord` entries `M-18` that survive `SQLiteMemoryStore.prune`).
   - **Verified on PR #30 (`113b788`):** `M-01`, `M-02`, `M-03`, `M-04`, `M-13`, and `M-18` are closed at the memory layer (**XPASS** on PR #30). However, **`M-05`, `M-06`, and `M-07` remain REPRODUCED on PR #30**.
2. **Execution Errors Mislabeled as Permission Beliefs (`M-08`, `M-08b`):**
   - **Reproduced on BOTH `main` and PR #30:** `DeterministicBeliefDeriver.derive` (`arion/cognition/deriver.py:71-76`) unconditionally converts every `avoid` guidance—including ordinary `CapabilityError` file-not-found, timeouts, and post-execution verification failures where `PermissionPolicy` explicitly **allowed** the action—into the semantic belief `"<cap>/<act> on '<res>' is not permitted by current policy"`. The docstring at `deriver.py:54-55` claims separate `(denied)` vs `(failed)` branches, but the failed branch was never implemented.
3. **Provenance, Verification Evidence, Confidence & Contradiction Gaps (`M-09`–`M-12`):**
   - **Reproduced on BOTH `main` and PR #30:**
     - `Belief._validate_provenance` (`arion/cognition/models.py:32-39`) accepts empty `provenance={}`, allowing ungrounded beliefs with `confidence=0.95` to persist across restarts (`M-09`).
     - `Episode.verification` (`arion/memory/lifecycle.py:114-125`) stores only step index lists and policy names—discarding `verification.passed`/`verification.failed` audit event IDs, evidence digests, and per-attempt conflict history when a step fails verification on attempt 1 and passes on attempt 2 (`M-10`).
     - `SQLiteMemoryStore.prune` (`arion/memory/store.py:725-736`) deletes `episodic_memories` and `reflections` without reconciling `SQLiteCognitiveStore`, leaving active beliefs with dangling `episode_ids` / `reflection_ids` (`M-11`).
     - `SQLiteCognitiveStore.persist_belief` (`arion/cognition/store.py:232-355`) keys uniqueness and supersession strictly on exact `(category, statement)` text. Consequently, `"X on 'notes.txt' is not permitted by current policy"` and `"X on 'notes.txt' is achievable"` coexist simultaneously as `ACTIVE` (`superseded_at IS NULL`) with zero contradiction records, and `supersede_belief` (`cognition/store.py:221`) has **zero production callers** (`M-12`).
4. **Post-Restart Planning Corruption (`M-13`, `M-14`):**
   - **Reproduced on `main` (`M-13`, `M-14`) and partially on PR #30 (`M-14`):** False positive knowledge persisted in SQLite survives engine restarts and corrupts future plans (`M-13`). Furthermore, `StrategySelector._goal_related` (`arion/cognition/strategy.py:398-402`) uses stop-word-blind `set(goal.lower().split()) & set(statement.lower().split())`, so any active belief containing `"on"` or `"is"` bleeds across unrelated goals containing `"on"` or `"is"` after a restart (`M-14`).
5. **Failure to Supersede Earlier Negative Beliefs After Genuine Success (`M-15`, `M-16`, `M-17`):**
   - **Reproduced on BOTH `main` and PR #30:**
     - When a previously failing resource is fixed and a subsequent execution genuinely succeeds and verifies, the earlier `failed` episode (`importance=0.7` + `+1.5` salience boost in `MemoryRetriever.retrieve`, `arion/memory/retrieval.py:88-93`) outranks the newer `completed` episode (`importance=0.5`), and `apply_guidance_to_steps` (`arion/memory/guidance.py:377-382`) checks `avoid` unconditionally before `prefer`. The next goal cycle skips the working resource (`M-15`), while the old negative belief (`confidence=0.742`) remains active alongside the newer positive belief (`confidence=0.675`).
     - Denial-derived `avoid` guidance and `"not permitted"` beliefs carry no policy digest/fingerprint and never expire or retire even after the operator updates `ResourcePolicy` to grant access and a verified execution succeeds (`M-16`).
     - Conversely, genuine mid-execution recovery successes (`episode.outcome == "recovered"`, all steps executed and verified) return `None` in `build_guidance_for_episode` (`arion/memory/guidance.py:278`), failing to admit positive guidance (`M-17`).

---

## 2. Prior-Work Check & Cross-Agent Disagreements (Rules 6 & 8)

Before writing tests or contract clauses, existing Round 1 / Round 2.1 / Round 2.2 reports across the repository and remote branches were audited (`docs/agent_reports/ARENA_ISSUE_18_AUDIT.md`, PR #30's `ARENA_INTEGRATION_REVIEW_2026-12-04.md`, Agent 3 on `arena/b359d664-arion`, Agent 4 on `arena/774aeba4-arion`, Agent 10 on `arena/b976ac2b-arion`, Agent 11 on `arena/9ec54f5d-arion`, Agent 12 on `arena/6e25153b-arion`).

To avoid duplicate general engine-state work (owned by Agents 21–23, 25), this report focuses **exclusively** on memory admission, provenance, belief derivation, consolidation, pruning, and post-restart belief/guidance influence, and records three **evidence-backed disagreements** with prior agent claims:

1. **Disagreement 1 — Against Agent 4 (`11-outcome-truth-contract.md` §1.3) and PR #30 (`arion/memory/lifecycle.py:46`):**
   - *Prior claim:* Agent 4 recommends adopting PR #30's `episode_outcome_for` mapping *"verbatim as the canonical task→episode mapping"*, which maps any task with a skipped step to `episode.outcome = "failed"` (with `importance = 0.7`), and drops all positive learning for every step in that task.
   - *Agent 24 objection & evidence:* Mapping a skipped step to `outcome = "failed"` conflates **unattempted work (`SKIPPED`)** with **attempted failed work (`FAILED`)** in `EpisodeFilter(outcome="failed")`, inflates episode `importance` to `0.7`, and grants the `+1.5` failure salience boost in `MemoryRetriever.retrieve` (`arion/memory/retrieval.py:89`). Moreover, in a multi-step task where step 0 genuinely executed and verified (`SUCCEEDED`) and step 1 was `SKIPPED` (or optional), collapsing task-level episode outcome to `"failed"` either erases valid step-level evidence or requires downstream consumers to reverse-engineer `NON_EXECUTION_FAILURE_CATEGORIES`. Step-level admission must be evaluated **per step** with an explicit non-executed episode outcome (`"incomplete"` / `"blocked"`), rather than overloading `"failed"`.
2. **Disagreement 2 — Against PR #30's completed-episode defence-in-depth claim (`arion/memory/guidance.py:257-263`):**
   - *Prior claim:* PR #30 states its guard in `build_guidance_for_episode` prevents `"completed"` episodes built outside `build_episode_from_task` (or legacy episodes) from minting `prefer` guidance for skipped/unverifiable work.
   - *Agent 24 objection & evidence:* Reproduced defect **`M-06`** (`XFAIL` on both `main` and PR #30 `113b788`): PR #30 checks `if v.get("skipped") or v.get("unverifiable"): return None`, which misses pre-fix persisted episodes whose `verification` dict is `{}` (or lacks `"skipped"`), and then executes `resource = entry.get("resource") if entry else _first_resource(episode)`, minting `prefer` for a resource whose status in `episode.resources` is `"skipped"` or `"failed"`. `_first_resource(episode)` must **never** be used as a fallback for `prefer` guidance; positive guidance requires positive step-level proof (`entry["status"] == "succeeded"` and non-vacuous verification).
3. **Disagreement 3 — Consolidation & Prune Provenance Blind Spot (missed in prior Round 2.1 matrices):**
   - Prior 12-case matrices focused on `Episode`, `MemoryGuidance`, and `Belief`, overlooking two durable persistence paths reproduced here:
     - **`M-18` (`MemoryConsolidator`):** Repeated false-completed episodes merge via `MemoryConsolidator.consolidate` (`arion/memory/consolidation.py:98-149`) into `consolidations` rows (`merged_lesson = "Goal '...' is achievable..."`), which `SQLiteMemoryStore.prune` **explicitly never deletes** (`arion/memory/store.py:669`) and `CognitiveState.refresh_from_memory(include_consolidations=True)` (`arion/cognition/state.py:114-141`) promotes into high-confidence procedural beliefs.
     - **`M-11` (`SQLiteMemoryStore.prune` $\to$ dangling `Belief.provenance`):** Pruning old episodes deletes rows in `episodic_memories` and `reflections` while leaving derived active `beliefs` intact with broken `episode_ids` / `reflection_ids` pointers.

---

## 3. Detailed Investigation Findings & Defect Matrix

Status key (Rule 4):
- **REPRODUCED (`main`):** Deterministically reproduced via pytest on `77dad38`.
- **FIXED IN CANDIDATE (`PR #30`):** Strict xfail gate **XPASSes** on `arena/851b650e-arion` @ `113b788` (not yet merged to `main`).
- **STILL REPRODUCED (`PR #30`):** Defect remains active even on `113b788`.
- **VERIFIED CONTROL:** Desired safety/admission invariant holds on both `main` and `PR #30`.

| ID | Category | Code Reference (`main` @ `77dad38`) | Status on `main` (`77dad38`) | Status on PR #30 (`113b788`) | Summary of Finding |
|---|---|---|---|---|---|
| **M-01** | False positive admission (all-skipped) | `engine.py:3001-3010`, `memory/lifecycle.py:39-40`, `memory/guidance.py:257-276`, `cognition/goals.py:325` | **REPRODUCED** | FIXED IN CANDIDATE (memory/goal layers; `task.status` still `completed`) | All-skipped required step marks task `COMPLETED`, creating `completed` episode, `high` confidence `"achievable"` reflection, `prefer` guidance, `"achievable"` belief (`0.675`), and `"succeeded"` `strategy_outcome` with 0 executions. |
| **M-02** | False positive admission (partial skip) | `engine.py:3001-3010`, `memory/reflector.py:66-70`, `cognition/deriver.py:83-91` | **REPRODUCED** | FIXED IN CANDIDATE | Mixed task (`step 0 SUCCEEDED` + `step 1 SKIPPED`) mints `"Goal '...' is achievable"` procedural belief (`0.90`) even though required step 1 never ran. |
| **M-03** | False positive admission (unverifiable) | `memory/lifecycle.py:39-40, 114-125`, `memory/guidance.py:257-276` | **REPRODUCED** | FIXED IN CANDIDATE | `Episode` records `verification["unverifiable"] = [0]` when `step.verification is None`, yet `episode_outcome_for` still returns `"completed"`, minting `prefer` and `"achievable"`. |
| **M-04** | False positive admission (HTTP 500) | `capabilities/http.py:208`, `engine.py:5076-5080`, `memory/lifecycle.py:39` | **REPRODUCED** | FIXED IN CANDIDATE | HTTP 500 with body passes `schema_keys(["status", "body"])`, admitting `"completed"` episode, `prefer` guidance, and `"achievable"` belief for a failing endpoint. |
| **M-05** | False positive admission (vacuous verification) | `engine.py:5076-5080` (`_verify`), `capabilities/registry.py` | **REPRODUCED** | **STILL REPRODUCED** | `schema_keys` with `keys=[]` computes `missing=[]` (`ok=True`) and `non_empty` accepts `{"error": "...", "ok": False}`, promoting error payloads into positive `"achievable"` knowledge. |
| **M-06** | False positive admission (fallback resource) | `memory/guidance.py:157-162, 259-260` | **REPRODUCED** | **STILL REPRODUCED** | `build_guidance_for_episode` falls back to `_first_resource(episode)` when `_first_successful_resource` returns `None`, minting `prefer` for a resource whose step status was `"skipped"` when `verification={}`. |
| **M-07** | False positive admission (model reflection) | `memory/model_reflector.py:60-85`, `memory/reflection_schema.py:56-118`, `cognition/deriver.py:83-91` | **REPRODUCED** | **STILL REPRODUCED** | `validate_reflection_dict` validates JSON keys/types only, not semantic consistency with `episode.outcome`. A hallucinated `"is achievable"` model reflection (`confidence="high"`) on a `failed` episode becomes an active procedural belief (`confidence=0.9`). |
| **M-08** | Execution error $\to$ permission belief | `cognition/deriver.py:71-76` | **REPRODUCED** | **STILL REPRODUCED** | Ordinary `CapabilityError` (e.g., missing file) when `permission.checked` succeeded is converted into `"<cap>/<act> on '<res>' is not permitted by current policy"`. |
| **M-08b** | Verification error $\to$ permission belief | `cognition/deriver.py:71-76`, `memory/guidance.py:217-240` | **REPRODUCED** | **STILL REPRODUCED** | Post-execution verification failure (`non_empty` on `{}`) emits `avoid` guidance that `DeterministicBeliefDeriver` mislabels as `"not permitted by current policy"`. |
| **M-09** | Missing provenance admission | `cognition/models.py:32-39`, `cognition/store.py:232` | **REPRODUCED** | **STILL REPRODUCED** | `_validate_provenance({})` passes when `provenance` is empty or all ID lists are empty, persisting ungrounded `0.95`-confidence beliefs across restarts. |
| **M-10** | Verification evidence & conflict loss | `memory/lifecycle.py:114-125`, `engine.py:5069-5119` | **REPRODUCED** | **STILL REPRODUCED** | `Episode.verification` drops `verification.passed`/`failed` audit event IDs, evidence digests, and retry conflict history (attempt 1 failed verification $\to$ attempt 2 passed). |
| **M-11** | Dangling provenance after prune | `memory/store.py:725-736`, `cognition/store.py:880-954` | **REPRODUCED** | **STILL REPRODUCED** | `SQLiteMemoryStore.prune` deletes episodes and reflections without marking or superseding active `beliefs` that cite them, leaving broken provenance links after restart. |
| **M-12** | Unresolved active belief contradiction | `cognition/store.py:143-145, 221, 281-295` | **REPRODUCED** | **STILL REPRODUCED** | Uniqueness is keyed on `(category, statement)` rather than `(subject, predicate)`. `"not permitted"` and `"is achievable"` for `'notes.txt'` stay simultaneously `ACTIVE`; `supersede_belief` has 0 production callers. |
| **M-13** | Post-restart false-belief influence | `engine.py:5246-5268`, `cognition/strategy.py:293-301`, `intelligence/planner.py:138-153` | **REPRODUCED** | FIXED IN CANDIDATE | False `"achievable"` beliefs from skipped reads (`F03`) and unsupported renames (`F01`) survive SQLite restart and drive `StrategySelector` to `"capability_verified"`. |
| **M-14** | Stop-word belief bleed across goals | `cognition/strategy.py:270-279, 293-301, 398-402` | **REPRODUCED** | **STILL REPRODUCED** | `_goal_related` splits on whitespace with zero stop-word filtering; any belief containing `"on"` or `"is"` matches unrelated goals like `"summarize report on quarterly metrics"` after restart. |
| **M-15** | Stale failure blocks genuine success | `memory/lifecycle.py:44`, `memory/retrieval.py:88-95`, `memory/guidance.py:283-308, 377-382` | **REPRODUCED** | **STILL REPRODUCED** | After `notes.txt` is created and genuinely read + verified (`importance=0.5`, belief `0.675`), the older failure (`importance=0.7`, retrieval `+1.5`, belief `0.742`) still dominates: `avoid` is applied unconditionally and skips `notes.txt` on the next goal. |
| **M-16** | Unexpiring policy-denial belief/avoid | `memory/lifecycle.py:137-150`, `memory/guidance.py:189-215`, `cognition/deriver.py:71-76` | **REPRODUCED** | **STILL REPRODUCED** | Denial episodes record no `policy_fingerprint`. After operator grants policy access and a direct read succeeds, planned goals still skip `notes.txt` due to the obsolete denial `avoid`. |
| **M-17** | Recovered verified success ignored | `memory/guidance.py:278` | **REPRODUCED** | **STILL REPRODUCED** | Genuine mid-execution resumed tasks (`outcome == "recovered"`, all steps executed and verified) return `None` from `build_guidance_for_episode`, discarding valid positive experience. |
| **M-18** | Permanent false consolidation | `memory/consolidation.py:98-149`, `memory/store.py:669`, `cognition/state.py:114-141` | **REPRODUCED** | FIXED IN CANDIDATE | Repeated false-completed episodes consolidate into an unprunable `ConsolidationRecord` (`category="completed"`), lifting into a permanent procedural belief. |
| **C-01..C-07** | Positive & negative safety controls | `authz.py`, `engine.py`, `cognition/store.py` | **VERIFIED CONTROL** | **VERIFIED CONTROL** | Authorization denials (`C-01`), execution errors (`C-02`), unexecuted/`AWAITING_APPROVAL` tasks (`C-03`), interrupted non-retry-safe mutations (`C-04`), genuine verified reads (`C-05`), higher-confidence same-statement supersession (`C-06`), and the post-restart memory-to-authz firewall (`C-07`) all behave safely. |

---

## 4. Precise Memory-Admission and Provenance Contract

This contract specifies **exact invariants** over Arion's existing data structures (`Episode`, `Reflection`, `MemoryGuidance`, `Belief`, `ConsolidationRecord`, `strategy_outcomes`) **without rewriting the five-layer memory/cognition architecture** (ADR-012 / ADR-013 / ADR-014 / ADR-015).

### 4.1 Epistemic Warrant Levels

Every execution artifact must be classified into one of five epistemic warrant tiers before entering memory or cognition:

- **Tier `W0` (Unexecuted / Pre-Execution):** Task `CREATED`, `PLANNING`, `PLANNED`, `AWAITING_APPROVAL`, or step `PENDING` / `NOT_RUN` / `SKIPPED`. **Zero empirical evidence about external resource behavior.**
- **Tier `W1` (Policy/Approval Denied):** `permission.denied` or `approval.denied` emitted before capability dispatch (`attempts == 0`). **Evidence about policy state under a specific `policy_fingerprint`, never about capability/resource runtime health.**
- **Tier `W2` (In-Doubt / Interrupted Mutation):** `mutation.attempted` (or durable pre-mutation intent) without terminal `mutation.succeeded` / `mutation.failed`, or non-retry-safe mutation exception gated by `MutationRecovery(REQUIRED)`. **Quarantined uncertainty: proves neither success nor clean no-op.**
- **Tier `W3` (Executed Failure or Unverifiable Execution):** Capability invoked (`attempts >= 1`) and raised `CapabilityError` / unexpected error, failed verification (`verification.failed`), or returned with vacuous/absent verification (`UNVERIFIABLE`: `verification is None`, `policy == "none"`, `schema_keys` with `keys == []`, or protocol error status). **Negative or inconclusive runtime evidence only.**
- **Tier `W4` (Authoritatively Verified Execution):** Capability authorized (`permission.checked` passed), invoked (`attempts >= 1`), `capability.executed(success=True)` emitted, AND a **non-vacuous** verification policy passed (`verification.passed` emitted for the final attempt). **The sole tier eligible to generate positive knowledge.**

---

### 4.2 Clause MA-1 — Episode Admission Gate (`arion/memory/lifecycle.py`, `engine.py`)

1. **No Episode for Unexecuted Tasks:** `_record_memory` and `learn_from_terminal_tasks` MUST NOT record an `Episode` for tasks in `CREATED`, `PLANNING`, `PLANNED`, `RUNNING`, or `AWAITING_APPROVAL`, or tasks interrupted before any step reached terminal execution/denial/skip.
2. **Closed Episode Outcome Mapping:**
   - `outcome = "completed"` **iff** `len(task.steps) > 0`, every **required** step (`step.required is True`, defaulting to `True`) has `W4` warrant (`StepStatus.SUCCEEDED` with non-vacuous verification and matching `capability.executed` + `verification.passed` events), zero steps are `IN_DOUBT`, and `mid_execution_resume is False`.
   - `outcome = "recovered"` **iff** all conditions for `"completed"` hold AND `mid_execution_resume is True`.
   - `outcome = "denied"` **iff** at least one step was refused by `permission.denied` or `approval.denied` (`W1`) and no `IN_DOUBT` mutation occurred.
   - `outcome = "failed"` (or additive `"incomplete"` if `EPISODE_OUTCOMES` is extended centrally) when any required step ended in `FAILED`, `SKIPPED`, `UNVERIFIABLE`, or `IN_DOUBT`. When failure is due solely to `SKIPPED` or `UNVERIFIABLE` work, `failures[i]["category"]` MUST be typed (`"skipped_work"` or `"unverified"`), and episode `importance` MUST NOT receive the `0.7` execution-failure salience boost (cap at `<= 0.4` so unexecuted skips never outrank real executions in retrieval).
3. **Mandatory Verification & Conflict Metadata (`Episode.verification`):**
   `Episode.verification` MUST retain:
   - `"passed"`: step indices with `W4` warrant;
   - `"failed"`: step indices failing verification;
   - `"skipped"`: step indices with `StepStatus.SKIPPED`;
   - `"unverifiable"`: step indices that returned an observation without a non-vacuous verification pass;
   - `"policies"`: `{str(step.index): policy_name}`;
   - `"event_ids"`: list of `AuditEvent.id` values for `verification.passed` / `verification.failed` / `verification.refused` on `task.id`;
   - `"attempt_history"`: per-step list of attempt outcomes `[{"step": idx, "attempt": n, "verified": bool, "error": str | None}]` whenever `step.attempts > 1`, preserving intra-task retry conflicts (`M-10`).
4. **Policy Fingerprint on Denials (`Episode.authorization`):**
   Every entry in `Episode.authorization["denials"]` MUST include `"policy_fingerprint"` (canonical SHA-256 digest of `allowed_scopes`, `denied_scopes`, `risk_deny`, `risk_approve`, and boundary configuration) so downstream guidance can detect policy changes (`M-16`).

---

### 4.3 Clause MA-2 — Reflection Admission & Semantic Consistency Gate (`arion/memory/reflector.py`, `model_reflector.py`, `reflection_schema.py`)

1. **Outcome-Bound Reflection Polarity:** If `episode.outcome not in ("completed", "recovered")`, neither `DeterministicReflector` nor `ModelReflector` may emit positive achievement claims (`"is achievable"`, `"all planned steps succeeded"`, `"reuse a similar plan"`, or `confidence == "high"` for capability achievement).
2. **ModelReflector Post-Validation (`M-07`):** `validate_reflection_dict(d, episode_id=..., episode_outcome=episode.outcome)` MUST enforce semantic alignment with `episode.outcome`. If `episode.outcome in ("failed", "denied")` and the model output claims achievement or omits failure acknowledgement, `ReflectionValidationError` MUST be raised so the engine falls back deterministically to `DeterministicReflector`.
3. **Partial-Skip Honesty (`M-02`):** Even if optional steps are introduced later, `DeterministicReflector` MUST list skipped optional steps separately from succeeded required steps and MUST NOT claim `"All planned steps succeeded"` when any step was `SKIPPED`.

---

### 4.4 Clause MA-3 — Guidance Admission & Stale-Avoid Supersession (`arion/memory/guidance.py`, `retrieval.py`)

1. **Positive Guidance (`category = "prefer"`) Gate (`M-01`, `M-03`, `M-04`, `M-05`, `M-06`, `M-17`):**
   `build_guidance_for_episode` MAY emit `MemoryGuidance(category="prefer", capability=c, action=a, resource=r)` **iff**:
   - `episode.outcome in ("completed", "recovered")` (admitting genuine `W4` recovered runs, fixing `M-17`);
   - `not episode.verification.get("skipped")` and `not episode.verification.get("unverifiable")`;
   - `entry` in `episode.resources` has `entry["status"] == "succeeded"`, `entry["step"] in episode.verification.get("passed", [])`, and `not entry.get("resource_redacted")`.
   - **Hard prohibition (`M-06`):** `_first_resource(episode)` MUST NEVER be used in the `"completed"` / `"recovered"` branch. If no resource entry explicitly has `status == "succeeded"` and passed verification, return `None`.
2. **Negative Guidance (`category = "avoid"`) Gate:**
   - `skipped_work` and `unverified` categories (`W0` / `W3-unverifiable`) MUST emit **neither** `prefer` **nor** `avoid` (`return None`), because skipping or failing to verify does not prove the resource is broken.
   - `denied` episodes (`W1`) emit `avoid` with `strategy="defer"` and `policy_fingerprint`. During future planning, if the live engine's `policy_fingerprint` differs from the denial's `policy_fingerprint`, the denial `avoid` is **downgraded to `informational`** (re-probe permitted under the new policy; fixes `M-16`).
   - Execution/verification failures (`W3-failed`) emit `avoid` with `failure_kind="execution_failed" | "verification_failed"` (distinct from `"policy_denied"`).
3. **Temporal & Evidentiary Supersession on `(capability, action, resource)` (`M-15`):**
   In `DeterministicMemoryGuidance.build(episodes, reflections)`:
   - After building per-episode guidance items with `episode.created_at` attached, group conflicting `avoid` and `prefer` items sharing `(capability, action, resource)`.
   - If a **strictly newer** (`created_at` / monotonic episode sequence) `W4`-backed `prefer` exists for `(capability, action, resource)`, it **supersedes** older `execution_failed` / `verification_failed` (and obsolete-policy `denied`) `avoid` entries for that exact `(capability, action, resource)`. The superseded `avoid` is excluded from active plan transformation (and recorded in `PlanTransformation.decisions` as `"stale_avoid_superseded_by_verified_success"`).
   - Conversely, if a **strictly newer** execution failure or live-policy denial occurs after an earlier `prefer`, the newer `avoid` supersedes the older `prefer`.

---

### 4.5 Clause MA-4 — Belief Admission, Firewall, Provenance & Contradiction Contract (`arion/cognition/`)

1. **Permission-Belief Firewall (`M-08`, `M-08b`):**
   `DeterministicBeliefDeriver` (`arion/cognition/deriver.py:71-76`) MUST branch on the authoritative source of `avoid`:
   - **Only** when `ep.outcome == "denied"` AND `ep.authorization.get("denials")` is non-empty may it emit:
     `"<cap>/<act> on <res!r> is not permitted by policy (fingerprint <fp[:12]>)"`.
   - When `ep.outcome == "failed"` (execution or verification failure), it MUST emit:
     `"<cap>/<act> on <res!r> failed during execution (<category>)"` — **never** `"is not permitted by current policy"`.
2. **Positive Semantic & Procedural Belief Gate (`M-01`–`M-07`):**
   - Semantic `"<cap>/<act> on <res!r> is achievable"` requires `ep.outcome in ("completed", "recovered")` AND step-level `W4` verification evidence for `<res>`.
   - Procedural beliefs derived from `Reflection.lesson` MUST NOT be promoted to active status with positive polarity when the source `ep.outcome not in ("completed", "recovered")`.
3. **Non-Empty Grounded Provenance (`M-09`):**
   - Every `Belief` persisted via `CognitiveState.persist_belief` / `SQLiteCognitiveStore.persist_belief` MUST satisfy `bool(provenance.get("episode_ids") or provenance.get("consolidation_ids"))`. Empty `provenance={}` MUST raise `ValueError` at admission.
   - Store-read defence-in-depth: if a legacy row loaded from SQLite has empty provenance or references exclusively non-existent/pruned episodes without a surviving `ConsolidationRecord` (`M-11`), its effective planning confidence is clamped to `0.0` (quarantined from `StrategySelector`).
4. **Subject-Predicate Contradiction Resolution & Supersession (`M-12`, `M-15`, `M-16`):**
   - Logical subject identity for resource beliefs is `(capability, action, resource)`. Polarity `achievable` and polarity `failed` / `not_permitted` on the **same** `(capability, action, resource)` are **mutually contradictory**.
   - When `persist_belief` admits a new `W4`-verified `"is achievable"` belief on `(c, a, r)` from an episode newer than an active `"failed during execution"` (or superseded-policy `"not permitted"`) belief on `(c, a, r)`, it MUST atomically call `supersede_belief` on the contradicted prior active row inside the same `BEGIN IMMEDIATE` transaction and record the superseded `belief_id` in `BeliefPersistResult.superseded_ids` (giving `supersede_belief` its missing production caller while keeping history append-only).
   - If two observations conflict within the same window without a clear causal resolution, both are marked conflicted/quarantined (`confidence *= 0.3`) and excluded from `StrategySelector` until a fresh `W4` execution resolves them.
5. **Prune Referential Integrity (`M-11`) & Consolidation Gate (`M-18`):**
   - `MemoryConsolidator.consolidate` MUST exclude any episode whose `verification.get("skipped")` or `verification.get("unverifiable")` is non-empty from `"completed"` consolidation groups (`M-18`).
   - `SQLiteMemoryStore.prune` (or the coordinated prune CLI/service) MUST either refuse to delete an episode still cited as the sole live evidence of an `ACTIVE` belief unless `consolidations` preserves it, or supersede/downgrade orphaned beliefs so dangling `episode_ids` never silently drive active strategy selection (`M-11`).
6. **Stop-Word-Safe Goal-Belief Matching (`M-14`) & Strategy Outcome Truth (`M-01`):**
   - `StrategySelector._goal_related` (`arion/cognition/strategy.py:398-402`) MUST strip function/stop words (`_CTX_STOP` plus boilerplate belief template tokens `{"is", "not", "permitted", "by", "current", "policy", "achievable", "on", "with", "capability", "set", "goal"}`) and require overlap on a **domain/resource/capability token**, preventing stop-word bleed across unrelated goals.
   - `strategy_outcomes` MAY record `outcome = "succeeded"` **iff** the goal reached `GoalStatus.COMPLETED` with `W4` verified execution of all required steps.
7. **Immutable Authorization Firewall (Invariant Preserved):**
   Memory, reflections, guidance, consolidations, beliefs, and `strategy_outcomes` remain **strictly informational**. No clause in this contract permits any memory or cognitive record to grant a scope, widen a `RelativePathBoundary` or `UrlBoundary`, bypass `ApprovalStore`, or override `PermissionPolicy.decide`.

---

## 5. Reproducible Commands, Environment & Test Results (Rule 5)

### Environment
- **OS / Platform:** Linux x86_64
- **Python:** `Python 3.11.2` (`.venv`)
- **Test Runner:** `pytest 9.2.0` (`iniconfig 2.3.1`, `packaging 26.4`, `pluggy 1.7.0`, `pygments 2.21.0`)
- **Live Network / Credentials:** **None used.** All HTTP and model-reflection tests use deterministic offline `FakeTransport` and `ScriptedModelRouter` stubs through the real `build_engine`, `SQLiteStorage`, `SQLiteMemoryStore`, and `SQLiteCognitiveStore` implementations. Per Rule 3, these prove deterministic code-path behavior, **not** live LLM provider reliability.

### Exact Commands & Observed Results

1. **Agent 24 Isolated Suite on Baseline `main` (`arena/ab1896cc-arion` branched from `77dad38ed05e4992a471f86c205a626e96ab81a0`):**
   ```bash
   .venv/bin/python -m pytest tests/test_agent24_memory_admission_provenance.py -ra
   ```
   - **Result:** `26 collected: 7 passed, 19 xfailed (strict), 0 failed` (exit code `0`).

2. **Agent 24 Direct Defect Proof (`--runxfail`) on Baseline `main` (`77dad38`):**
   ```bash
   .venv/bin/python -m pytest tests/test_agent24_memory_admission_provenance.py --runxfail -ra --tb=line
   ```
   - **Result:** `26 collected: 19 failed, 7 passed` (exit code `1`). Every single `xfail(strict=True)` gate fails directly on its asserted memory-admission or provenance defect.

3. **Cross-Check of Agent 24 Suite Against Candidate Fix PR #30 (`arena/851b650e-arion` @ `113b788ff6edb4a64d45cff3b113311a730c575a` in temporary detached worktree):**
   ```bash
   .venv/bin/python -m pytest /tmp/arion-pr30/tests/test_agent24_memory_admission_provenance.py -ra -p no:cacheprovider
   ```
   - **Result:** `7 passed, 13 xfailed (strict), 6 XPASS(strict)`:
     - **6 defects confirmed fixed in PR #30:** `M-01`, `M-02`, `M-03`, `M-04`, `M-13`, `M-18`.
     - **13 defects confirmed STILL OPEN in PR #30:** `M-05`, `M-06`, `M-07`, `M-08`, `M-08b`, `M-09`, `M-10`, `M-11`, `M-12`, `M-14`, `M-15`, `M-16`, `M-17`.

4. **Existing Memory, Learning & Cognition Regression Suites on `arena/ab1896cc-arion`:**
   ```bash
   .venv/bin/python -m pytest tests/test_memory.py tests/test_memory_lifecycle.py tests/test_memory_reflection.py tests/test_memory_security.py tests/test_memory_prune.py tests/test_learning.py tests/test_learning_authority.py tests/test_learning_lifecycle.py tests/test_learning_restart.py tests/test_cognition.py tests/test_cognition_authority.py tests/test_cognitive_prune.py tests/test_belief_invariant.py tests/test_consolidation.py tests/test_consolidation_invariant.py tests/test_guidance_authority.py tests/test_guidance_hardening.py tests/test_poisoning.py tests/test_agent24_memory_admission_provenance.py -ra -p no:cacheprovider
   ```
   - **Result:** `195 collected: 176 passed, 19 xfailed (strict), 0 failed` (exit code `0`, `12.39s`).

---

## 6. Untested Assumptions & Limitations (Rules 3 & 4)

1. **No Live LLM Quality Claims:** `test_m07` exercises `ModelReflector` and `validate_reflection_dict` using a deterministic `ScriptedModelRouter`. Live model hallucination rates under `OpenAICompatibleProvider` are **untested** in this offline sandbox.
2. **No GitHub Actions CI Verification:** There is no `.github/workflows` CI run confirming these results remotely; all test counts above are local executions in Linux x86_64 Python 3.11.2.
3. **Optional vs Required Step Schema Absent:** Because `PlanStep` (`arion/state/models.py`) currently lacks `required: bool = True`, optional-step skip admission (`W0` optional skip alongside `W4` required success) is specified in Contract §4.2–4.3 as fail-closed (every step treated as required until `PlanStep.required` lands).
4. **Hard-Crash OS Signal Windows:** Real `os._exit` / `SIGKILL` crash windows between capability mutation and SQLite commit (`F10`) are audited by Agent 23; Agent 24's `C-04` control tests the in-process `CapabilityError` + `MutationRecovery(REQUIRED)` memory boundary.
