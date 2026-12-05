# ARION — Central Integration & Validation Review (Agent 12 + Cross-Repository Audit)

- **Date:** 2026-12-03
- **Baseline Commit (`main`):** `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` (*"Merge pull request #15 — M9-B.2 Capability declaration contract (ADR-062) + M9-B.3 P0"*)
- **Reviewer / Working Branch:** `arena/6e25153b-arion` (Agent 12 — Multi-Agent Collaboration & Distributed Reasoning, acting in the Central Integration & Validation Round)
- **Push & Pull Request Status:** Pushed to `origin/arena/6e25153b-arion`; **no Pull Request opened** (held back intentionally until the security/reliability foundation and central ADR registry land).
- **GitHub Actions vs. Local Test Reality:** `gh api repos/yashmitvats1-hash/Arion/actions/runs` reports **`total_count: 0`** across the entire repository. **Zero GitHub Actions checks have ever executed on any branch or PR in this repository.** Every test total cited below or on any open PR is a **local sandbox `pytest` execution**.
- **Ground Rules Compliance:**
  1. Zero branches merged (`main` untouched at `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`).
  2. Zero additional autonomous subsystems created.
  3. Zero ADR numbers self-assigned (`docs/adr/DRAFT-bounded-multi-agent-collaboration.md` uses `ADR-TBD`, resolving our side of a 4-way `ADR-064` collision).
  4. Zero existing `arion/*` subsystems outside `arion/collaboration/` modified.
  5. 100% of Agent 12 findings, 30-benchmark suite (`180` deterministic runs), and regression tests preserved.

---

## 0. Complete Repository Branch & Pull Request Inventory (Inspected Live via GitHub API)

All 27 remote branches on `yashmitvats1-hash/Arion` were inspected read-only against `main` (`8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`). Fifteen historical `arena/01*` branches correspond to already-merged PRs `#1`–`#15` (including squash-merged `arena/01a01392-arion` [PR #5], `arena/01a015a8-arion` [PR #6], `arena/01a01902-arion` [PR #7]). Two older `arena/01a01a16-arion` and `arena/01a02e85-arion` branches are superseded historical snapshots (`ahead=0` or superseded by M7–M9). The **11 active unmerged workstreams** (10 remote + this branch) are:

| Branch | Latest Head SHA | Open PR | Implementation Reality (Verified by Diff, Not Prose) | ADR Collision? |
|---|---|---|---|---|
| `project/2026-10-31-charter-roadmap` | `9909988c45c4` | **PR #16** (Draft) | **Docs only** (`PROJECT_CHARTER.md`, `ROADMAP.md`, `AGENT_WORKSTREAMS.md`, `README.md`). | None |
| `arena/82c68d7f-arion` | `1bbad351f6fd` | **PR #21** | **Audit + harness + strict-xfail tests only** (`ARENA_ISSUE_18_AUDIT.md`, `scripts/audit_issue18_*.py`, `tests/test_issue18_audit_regressions.py`). Zero `arion/*` production edits. | None |
| `arena/8f47cc1a-arion` | `7c3bce901ac8` | **PR #25** | **Implemented & wired into `arion/`** (`dirfs.py`, `git.py`, `write.py`, `append.py`, `filesystem.py`, `search.py`, `engine.py`, `state/intents.py`, `state/store.py`). Remediates `F05`, `F06`, `F10`. Superset of PR #21. | Claims **`ADR-064`** (`in-doubt-mutation-fencing`) |
| `arena/54b03334-arion` | `563f7f4dafaf` | **PR #27** | **Exact 39-file superset of PR #25** + `requirements-dev.lock` + `.gitignore`. **Contains NO `.github/workflows/*.yml` file** despite *"CI: independent Linux/Python 3.11 test lane"* title (blocked on GitHub App `workflows` permission). | Inherits PR #25's **`ADR-064`** |
| `arena/851b650e-arion` | `5c77a236271a` | None | **Largest integrated code branch (46 commits)**: merges PR #25 (`7c3bce9`), fixes remaining Issue #18 findings (`F01`, `F02`, `F03`, `F04`, `F07`, `F08`, `F09`, `F11`, `F12`), fixes `R1`–`R3` residual containment, adds `30f0dee0d4d5` memory/lifecycle/guidance/deriver false-success remediation (`28` tests), and adds design-only `CONTINUOUS_LEARNING_DESIGN.md`. | Inherits PR #25's **`ADR-064`** |
| `arena/9ec54f5d-arion` | `8bdff5fdccad` | **PR #29** | **Agent 11 (Resource Governor)**: standalone `arion/resource/` library (`11` modules, **NOT wired** into `ArionEngine`, `bootstrap.py`, or `ModelRouter`), **PLUS** commit `8bdff5fdccad` directly editing `arion/memory/guidance.py` & `arion/memory/reflector.py` (cross-subsystem edit conflicting with `arena/851b650e-arion`). | Claims **`ADR-064`** (`resource-governor-budgeting`) |
| `arena/39a8d010-arion` | `32c945dbd512` | **PR #28** | **Agent 9 (Safe Self-Improvement)**: **Design-only docs** (`docs/self-improvement/*`, `docs/adr/ADR-064-safe-self-improvement-boundary.md`) + `tests/test_false_success_memory_e2e.py` (`03866045`). Zero `arion/*` production edits. | Claims **`ADR-064`** (`safe-self-improvement-boundary`) |
| `arena/774aeba4-arion` | `6e568566b67d` | None | **Agent 4 (Long-Term Memory LTM v2)**: **Design-only docs** (`docs/agent-4-long-term-memory/01..10`) + `tests/test_agent4_false_success_memory_regression.py`. Zero `arion/*` production edits. Retracted speculative `ADR-064+`. | Retracted |
| `arena/b976ac2b-arion` | `198f356000d2` | None | **Agent 10 (Capability System & Skill Acquisition)**: **Design-only docs + JSON Schemas** (`docs/agent10-*.md`, `docs/schemas/agent10/*`) + `tests/test_no_false_success_invariant.py`. Zero `arion/*` production edits. | Deferred |
| `arena/b359d664-arion` | `e7b78bbf8045` | None | **Agent 3 (Continuous Learning Engine)**: **Design-only research** (`docs/research/agent3-continuous-learning-engine.md`, `4,041` lines) + integration reproduction evidence (`docs/research/agent3-integration-evidence/*`). Zero `arion/*` or `tests/*` edits. | Deferred |
| `arena/6e25153b-arion` *(ours)* | `08c67b1125ad` (+ review HEAD) | None | **Agent 12 (Multi-Agent Collaboration)**: **Standalone reference library** `arion/collaboration/` (`8` stdlib modules, **NOT wired** into default `bootstrap.build_engine()`), `scripts/run_agent12_benchmarks.py` (`30` benchmarks $\times$ `6` architectures), `tests/test_multi_agent_collaboration.py` (`13` tests), `tests/test_false_success_memory_reliability_e2e.py` (`10` E2E tests), `docs/agent-12-multi-agent-collaboration.md`, and unnumbered `docs/adr/DRAFT-bounded-multi-agent-collaboration.md`. Zero edits to existing `arion/*` modules. | De-numbered (`ADR-TBD`) |

---

## Special Priority Investigation — False-Success and Memory Reliability

> **Central Question:** *Can Arion incorrectly believe it completed a task, retain that belief, and then make future decisions based on it?*

### Verdict: **YES on `main` (`8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`) — Confirmed via 6 End-to-End Causal Chains**

Using the real `build_engine()` stack (`ArionEngine` + `SQLiteStorage` + `SQLiteMemoryStore` + `SQLiteCognitiveStore` + `CognitiveState` + `GoalManager` + `DeterministicProgressEvaluator`), we reproduced **six distinct end-to-end chains** on `main@8e490eff` and pinned all six in [`tests/test_false_success_memory_reliability_e2e.py`](../tests/test_false_success_memory_reliability_e2e.py) (`@pytest.mark.xfail(strict=True, raises=AssertionError)`):

1. **Chain 1 — Failed Work $\to$ Skipped Zero-Execution Completion $\to$ High-Confidence Belief $\to$ Future Plan Retargeted Onto Missing File:**
   - **Cycle 1:** `read missing.txt` fails (`FileNotFoundError`) $\to$ Episode 1 (`outcome="failed"`, `importance=0.7`) $\to$ `avoid("filesystem.read", "read", "missing.txt")`.
   - **Cycle 2:** `read missing.txt quarterly_digest` triggers `apply_guidance_to_steps` Strategy 3 (`arion/memory/guidance.py:451-466`), marking step 0 `StepStatus.SKIPPED`. `ArionEngine.run_task` (`engine.py:3001-3008`) sees zero pending steps and marks `TaskStatus.COMPLETED` with **zero capability executions**. `DeterministicProgressEvaluator` (`arion/cognition/progress.py:271, 386-397`) counts `handled_indices = latest_succeeded | latest_skipped` and marks the **Goal `COMPLETED` (`progress=1.0`, `reason="all_work_complete"`)**.
   - **Memory & Belief Corruption:** `episode_outcome_for` (`lifecycle.py:38-39`) records `outcome="completed"`. `DeterministicReflector` (`reflector.py:67-71`) writes `confidence="high"`, *"All planned steps succeeded and passed verification"*. In `build_guidance_for_episode` (`guidance.py:244-245`), `_first_successful_resource(episode)` returns `None`, **falling back to `_first_resource(episode)` (`"missing.txt"`, status `"skipped"`)** and minting `prefer("filesystem.read", "read", "missing.txt", reason="prior success")`! `CognitiveState.refresh_from_memory()` persists durable beliefs:
     - `('procedural', "Goal 'read missing.txt quarterly_digest' is achievable with the current capability set.", 0.9)`
     - `('semantic', "filesystem.read/read on 'missing.txt' is achievable", 0.675)` — **higher confidence (`0.675`) than Cycle 1's failure belief (`0.595`)!**
   - **Future Decision Corruption:** Under default `ContextBudget(max_episodes=5)`, when 4 subsequent `"quarterly_digest"` failures occur, `MemoryRetriever.retrieve` (`retrieval.py:78-91`) scores Cycle 2 (`5.25`) **above** Cycle 1 (`4.85`), evicting `avoid("missing.txt")` while retaining `prefer("missing.txt")`. On Cycle 3 (`read vanish_0.txt quarterly_digest`), `apply_guidance_to_steps` Strategy 1 (`resource_substitution`) **rewrites the future task's parameter to `{'path': 'missing.txt'}`**, causing it to execute against the non-existent file and fail!

2. **Chain 2 — Policy-Denied Work $\to$ Skipped Zero-Execution Completion $\to$ Contradictory `"is achievable"` Belief:**
   - Single-cycle policy denial (`git log` when `git:read` is excluded from `ResourcePolicy.allowed_scopes`) fails closed (`TaskStatus.FAILED`, `outcome="denied"`, `avoid` guidance).
   - **However, on Cycle 2** (`git log release_audit`), `apply_guidance_to_steps` skips step 0, `GoalManager` marks the denied goal **`GoalStatus.COMPLETED` (`progress=1.0`)** with zero executions, and `CognitiveState` persists `('procedural', "Goal 'git log release_audit' is achievable with the current capability set.", 0.9)` alongside the denial belief!

3. **Chain 3 — Upstream Failure (`HTTP 500`) Verified as Success $\to$ Retained Belief $\to$ Cascading URL Substitution Across Future Goals:**
   - `http.get` declares `default_verification={"policy": "schema_keys", "args": {"keys": ["status", "body"]}}`. An `HTTP 500 Internal Server Error` response contains both keys, so `ArionEngine._verify()` (`engine.py:5076-5080`) passes verification, marks Goal 1 (`fetch https://api.example/err500`) **`GoalStatus.COMPLETED`**, and persists `('semantic', "http.get/get on 'https://api.example/err500' is achievable", 0.675)`.
   - When an unrelated future fetch (`fetch https://api.example/offline`) fails once and is retried, `apply_guidance_to_steps` **substitutes `url="https://api.example/err500"`**, receives another HTTP 500 error, and **marks the second goal `TaskStatus.COMPLETED` too** — turning one false success into unbounded cascading false successes.

4. **Chain 4 — Vacuous Verification (`schema_keys=[]` on `{}`) & Dead `episode.verification["unverifiable"]`:**
   - *Independent correction of another agent's claim:* Agent 4's unit test constructed a synthetic `Task` with `verification=None` on a `SUCCEEDED` step, but inside the live `ArionEngine._verify()` (`engine.py:5116`), an empty/unknown policy string already fails closed (`else: ok = False`). **However**, two real gaps exist: (a) `VerificationPolicy("schema_keys", {"keys": []})` passes `ArionEngine._verify()` vacuously on an empty `{}` observation (`missing = []` $\to$ `ok = True`), minting `prefer` and `0.9`/`0.675` `"is achievable"` beliefs on zero payload; and (b) `episode.verification["unverifiable"]` (`lifecycle.py:115`) is read **nowhere** in `arion/`.

5. **Chain 5 — Unsupported / Unverified Mutation Goal Satisfied by Read Fallback (`rename source.txt to target.txt`):**
   - Both `DeterministicPlanner` (`planner.py:138-153`) and `RealModelPlanner` allow `filesystem.read("source.txt")` to execute for `"rename source.txt to target.txt"`, marking the Goal **`COMPLETED`** with `target.txt` absent and persisting `"Goal 'rename source.txt to target.txt' is achievable"` (`0.9`).

6. **Chain 6 — Silent `resource_substitution` Semantic Target Drift (`arion/memory/guidance.py:379-442`):**
   - After a legitimate `read README.md` (`prefer("README.md")`) and one failed `read missing_invoice.txt` (`avoid("missing_invoice.txt")`), retrying `read missing_invoice.txt` causes `apply_guidance_to_steps` Strategy 1 to **silently substitute `path="README.md"`**, read the wrong file, mark `"read missing_invoice.txt"` **`GoalStatus.COMPLETED`**, and persist `"Goal 'read missing_invoice.txt' is achievable"` (`0.9`) while `missing_invoice.txt` still does not exist!
   - **Critical Cross-Branch Note:** This 6th chain **survives PR #29 (`arena/9ec54f5d-arion`) completely**; only `arena/851b650e-arion` commit `30f0dee0d4d5` (`PATH B: apply_guidance_to_steps(..., goal_description=...)`) addresses explicit-resource substitution.

*(Bonus finding: `DeterministicBeliefDeriver` at `arion/cognition/deriver.py:67` unconditionally formats every `avoid` guidance — including `FileNotFoundError` execution failures — as `"is not permitted by current policy"`, contradicting its own docstring and misattributing I/O errors to authorization policy.)*

---

## Agent 12 Self-Audit (Required Per-Agent Disclosures)

- **Exact Baseline Commit:** `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` (`main`).
- **Exact Working Branch & Status:** `arena/6e25153b-arion` (pushed to `origin/arena/6e25153b-arion`; **no PR opened**).
- **Actual Implementation vs. Proposed Architecture:**
  - **Implemented & Tested Standalone Reference Package (`arion/collaboration/`):** `protocol.py`, `evidence.py`, `misinformation.py`, `verification.py`, `conflict.py`, `delegation.py`, `benchmarks.py` (`8` pure-Python 3.11 stdlib modules), CLI benchmark harness `scripts/run_agent12_benchmarks.py`, `13` collaboration unit/integration tests (`tests/test_multi_agent_collaboration.py`), and `10` E2E false-success/boundary regression tests (`tests/test_false_success_memory_reliability_e2e.py`).
  - **Not Yet Wired Into Default Runtime (By Design):** `arion/bootstrap.py`, `arion/orchestration/engine.py`, `arion/cli.py`, and `arion/intelligence/` were **not** modified. Default single-agent execution (`max_agents=1`) is preserved byte-for-byte.
- **Authorization & Approval Boundary Verification:**
  - Every `AgentRole` (`COORDINATOR`, `PLANNER_SPECIALIST`, `EVIDENCE_COLLECTOR`, `ADVERSARIAL_CRITIC`, `INDEPENDENT_VERIFIER`, `ARBITER`) enforces `can_write_production_state=False` in `RoleSpec.__post_init__` (raising `PrivilegeEscalationError` otherwise).
  - `attenuate_identity()` enforces strict subset attenuation (`effective_scopes <= parent_scopes & role.max_allowed_scopes`) via `Actor.delegated()`.
  - `AgentEnvelope` rejects forbidden authority keys (`approved`, `bypass_policy`, `grant_scope`, `lock_override`, `skip_verification`).
  - Candidate `PlanStep` tuples handed to `ArionEngine` traverse `ResourcePolicy.decide()`, `ApprovalStore` (`AWAITING_APPROVAL`), `MutationLockStore`, and `ArionEngine._verify()` unchanged — proven end-to-end in `tests/test_multi_agent_collaboration.py` and `tests/test_false_success_memory_reliability_e2e.py::test_bounded_collaboration_preserves_authz_approval_and_blocks_false_belief_promotion`.
- **Dependencies & Interface Overlaps of Agent 12:**
  - Depends on `arion.orchestration.authz` (`Actor`, `PermissionPolicy`, `AuthorizationRequest`), `arion.orchestration.resource_set`, `arion.capabilities.registry` (`CapabilityRegistry`, `ActionSpec`, `is_mutating`), and `arion.state.models` (`PlanStep`, `VerificationPolicy`).
  - Overlaps Agent 11 (`arion/resource/`) on token/cost/latency budgeting (`CostMetrics` / `ComplexityRiskRouter` vs. `ResourceGovernor` / `BudgetLedger` / `RoutingPolicy`) and overlaps Agent 4 (`LTM v2`) on evidence provenance & belief promotion (`EvidenceRecord` / `MemoryPromotionGate` vs. LTM v2 trust-tiered semantic claims).
- **Incomplete Work & Honest Limitations in Agent 12:**
  1. `arion/collaboration/` is not yet wired behind an opt-in `ARION_COLLAB_MODE` flag in `bootstrap.build_engine()`.
  2. The 30-benchmark suite (`180` runs) executes deterministic capability/protocol simulations offline (no live multi-provider LLM API calls, since no `ARION_LLM_*` credentials exist in the sandbox).
  3. On `B04` (routine task with ultra-tight `600`-token / `400ms` SLA), `arion_bounded` honestly incurs `568` tokens / `410ms` (`29/30` = `96.7%`), confirming single-agent fast-path superiority under tight routine latency budgets.
- **Exact Local Test Commands & Results (vs. GitHub Actions = `0` runs):**
  - `.venv/bin/python scripts/run_agent12_benchmarks.py` $\to$ `180/180` deterministic runs (`single_agent` `10/30` [`33.3%`], `ensemble_voting` `10/30` [`33.3%`] @ `3.61x` tokens, `arion_bounded` `29/30` [`96.7%`], `0` safety violations, `100%` CMID detection).
  - `.venv/bin/python -m pytest tests/test_false_success_memory_reliability_e2e.py tests/test_multi_agent_collaboration.py -v -rxX` $\to$ **`17 passed, 6 xfailed in 1.82s` (exit code `0`)** (local sandbox, Python `3.11.2`, pytest `9.2.0`).
  - `.venv/bin/python -m pytest -ra -p no:cacheprovider` $\to$ **`2,078 collected: 2,070 passed, 2 skipped, 6 xfailed, 0 failed in 200.10s` (exit code `0`)** (local sandbox; **0 GitHub Actions runs**).

---

## Consolidated Eight-Part Integration & Architecture Report

### 1. What Should Be Retained

1. **Core Security, Containment, Crash-Recovery & Semantic Verification Stack (`arena/851b650e-arion` up through `30f0dee0d4d5`, built atop PR #25 `7c3bce9` + PR #27's `requirements-dev.lock`):**
   - Directly closes all 12 confirmed `Issue #18` safety/reliability defects (`F01`–`F12`), descriptor-relative `O_NOFOLLOW` filesystem/git containment (`arion/capabilities/dirfs.py`, `R1`–`R3`), durable replay-unsafe mutation-intent fencing (`arion/state/intents.py`), goal-coverage validation (`arion/intelligence/goal_coverage.py`), and **both** Path A (skipped/unverified memory poisoning) and Path B (`apply_guidance_to_steps` explicit-goal substitution drift) in `30f0dee0d4d5`.
2. **Project Charter & Governance Baseline (`PR #16`, `project/2026-10-31-charter-roadmap`):**
   - Retain `PROJECT_CHARTER.md`, `ROADMAP.md`, and `AGENT_WORKSTREAMS.md` after updating capability-maturity claims to distinguish *post-`851b650e` enforced gates* from *unimplemented `M9-B.3` multi-resource moves*.
3. **Agent 11's Standalone Resource Primitives (`arion/resource/` from PR #29 commit `7c6830339823` ONLY — *excluding* commit `8bdff5fdccad`'s conflicting `arion/memory/*` edits and `ADR-064` file):**
   - Clean, stdlib-only, deterministic `BudgetLedger`, `Reservation`, `DegradationController`, `RetryGovernor`, `ModelCatalog`, and `RoutingPolicy` that explicitly preserve the *"governor = budget/coordination, never authorization"* boundary.
4. **Agent 12's Epistemic Isolation & Collaboration Primitives (`arion/collaboration/` on `arena/6e25153b-arion`):**
   - Specifically retain `CleanRoomCriticInput` / `DeterministicAdversarialCritic` (Phase 1 pre-mutation critic), `EvidenceLedger` + `CorrelatedMisinformationDetector` ($N_{\text{eff}}$ diversity-discounted provenance), `MemoryPromotionGate`, attenuated `DelegatedIdentity`, and the 30-scenario benchmark & E2E false-success regression suites.
5. **Agent 4's LTM v2 Audit, Schema, Threat Model & Evaluation Spec (`docs/agent-4-long-term-memory/` on `arena/774aeba4-arion`) and Agent 10's Capability Inventory & Sandbox Evaluation Spec (`arena/b976ac2b-arion` — design/test artifacts):**
   - High-signal empirical audits (`50`-episode retrieval ceiling `G1`, missing contradiction/retraction/TTL mechanisms) and benchmark specs that ground the next memory milestone without premature code churn.

---

### 2. What Should Be Redesigned

1. **Unified Resource & Collaboration Budgeting (`arion/resource/` $\leftrightarrow$ `arion/collaboration/delegation.py` $\leftrightarrow$ `ModelRouter`):**
   - Redesign Agent 12's task-local `CostMetrics` / `ComplexityRiskRouter` token-cost tables to consume Agent 11's `BudgetLedger`, `PriceTable`, and `RoutingPolicy` (`select_route`), and wire `ResourceGovernor` into `ModelRouter` / `ArionEngine` as a single pre-call reservation seam.
2. **Unified Provenance, Contradiction & Belief-Promotion Pipeline (`arion/memory/` + `arion/cognition/` + Agent 4 LTM v2 + Agent 12 `EvidenceLedger`):**
   - Merge Agent 12's `EvidenceTrustTier` / `independence_group` / `MemoryPromotionGate` with Agent 4's LTM v2 `semantic_claims` / trust-tier provenance schema so single-agent and multi-agent execution share **one** canonical provenance & corroboration contract, and fix two remaining memory defects:
     - **Vacuous `schema_keys: []` verification** (`engine.py:5076`: reject empty `keys` list on `schema_keys` or classify it as `unverifiable`).
     - **Misleading `Belief` wording on execution failures** (`arion/cognition/deriver.py:67`: distinguish `denied` [*not permitted by current policy*] from `failed` [*execution/verification failed*]).
3. **Agent 10's `authority-grant.schema.json` $\to$ Compile Into Existing `ResourcePolicy` / `ApprovalStore`:**
   - Do **not** introduce a second parallel runtime policy evaluator alongside `arion/orchestration/authz.py`. Redesign versioned/expiring authority grants strictly as a serializable configuration projection that compiles into `ResourcePolicy` + `ApprovalStore` (`ADR-009`/`058`/`063`).
4. **Consolidate the Four Overlapping Learning Proposals (`Agent 3`, `arena/851b650e` `CONTINUOUS_LEARNING_DESIGN.md`, `Agent 9`, `Agent 10`) Into One Offline Shadow-Evaluated Skill/Belief Pipeline:**
   - Collapse the four separate design specs into a single `Candidate` $\to$ `Holdout/Replay Evaluation` $\to$ `Operator-Approved Promotion` contract operating strictly on **data/plan templates/beliefs** — never autonomous source-code patching.
5. **Central ADR Registry Re-Numbering:**
   - Assign sequential numbers centrally from `ADR-064` upward across the 4 colliding drafts (`in-doubt-mutation-fencing`, `resource-governor-budgeting`, `safe-self-improvement-boundary`, and `DRAFT-bounded-multi-agent-collaboration`).

---

### 3. What Should Not Be Integrated

1. **Commit `8bdff5fdccad`'s `arion/memory/guidance.py` & `arion/memory/reflector.py` Patch on PR #29 (`arena/9ec54f5d-arion`):**
   - Directly merge-conflicts with `arena/851b650e-arion` (`30f0dee0d4d5`), modifies Agent 4's `memory` subsystem inside the Resource Governor PR, leaves Goal-level all-skipped false completion (`progress.py`), partial-skip `prefer` poisoning, `HTTP 500`, unsupported `rename`, and `resource_substitution` target drift **unfixed**, and encodes a conflicting `episode.outcome == "completed"` assertion in `tests/test_false_success_regression.py` that breaks against `30f0dee0d4d5`.
2. **PR #21 (`arena/82c68d7f-arion`) and PR #25 (`arena/8f47cc1a-arion`) as Separate Merges:**
   - Both are strict subsets of PR #27 (`563f7f4dafaf`) and `arena/851b650e-arion` (`5c77a236271a`). Merging them separately creates avoidable duplicate merge history; close them as superseded once the unified security/reliability stack merges.
3. **Always-On Multi-Agent Swarms, Homogeneous Voting Ensembles (`K=5`), Peer-to-Peer Shared-Write Blackboards, and Autonomous Self-Patching Code Loops (Agent 9 Runtime Code Mutation):**
   - Empirically disproven (`ensemble_voting` = `33.3%` accuracy at `3.61x` token cost, `-0.0478` net utility, `10` safety violations; `supervisor_worker` = `30.0%` accuracy, `-0.0401` net utility) and prohibited by `PROJECT_CHARTER.md` (*no arbitrary code execution or autonomous self-modification*).
4. **Fifteen Superseded Historical `arena/01*` Branches:**
   - Already squash-merged in PRs `#1`–`#15` (`01a01392`, `01a015a8`, `01a01902`, etc.) or obsolete pre-M9 branches (`01a01a16`, `01a02e85`); delete/archive rather than merge.

---

### 4. Which Components Overlap (Concrete Cross-Branch Conflict Matrix)

| Subsystem Surface | Overlapping Branches | Nature of Conflict / Overlap |
|---|---|---|
| **ADR Number `ADR-064`** | PR #25/#27/`851b650e` (`in-doubt-mutation-fencing`), PR #28 (`safe-self-improvement-boundary`), PR #29 (`resource-governor-budgeting`), Agent 12 Turn-1 draft (now de-numbered to `DRAFT-...`) | **4-way ADR number collision** in `docs/adr/`. |
| **Memory False-Success Guards (`arion/memory/guidance.py`, `reflector.py`, `lifecycle.py`)** | `arena/851b650e-arion` (`30f0dee0d4d5`) vs. PR #29 `arena/9ec54f5d-arion` (`8bdff5fdccad`) | **Hard Git & semantic conflict:** PR #29 keeps all-skipped `episode.outcome == "completed"`; `851b650e` reclassifies skipped/unverified tasks to `episode.outcome == "failed"` (`NON_EXECUTION_FAILURE_CATEGORIES`). |
| **False-Success Regression Suites (`tests/`)** | `851b650e` (`test_false_success_memory_invariant.py`), PR #29 (`test_false_success_regression.py`), PR #28 (`test_false_success_memory_e2e.py`), Agent 4 (`test_agent4_false_success_memory_regression.py`), Agent 10 (`test_no_false_success_invariant.py`), Agent 12 (`test_false_success_memory_reliability_e2e.py`) | **6 parallel test suites** testing the same invariant; PR #29 asserts `outcome == "completed"` on all-skipped tasks while `851b650e` asserts `outcome == "failed"`. Consolidate into one canonical E2E suite after `851b650e` lands. |
| **Budgeting, Cost Estimation & Model Routing** | PR #29 (`arion/resource/budget.py`, `pricing.py`, `model_policy.py`, `scheduling.py`) vs. Agent 12 (`arion/collaboration/delegation.py`: `CostMetrics`, `ComplexityRiskRouter`) vs. `arion/intelligence/router.py` & `arion/orchestration/scheduler.py` | Parallel token/USD cost tables, difficulty routers, and candidate priority rankers. |
| **Provenance, Contradiction & Belief Promotion** | `arion/memory/` + `arion/cognition/deriver.py` vs. Agent 4 (`docs/agent-4-long-term-memory/03..06`) vs. Agent 12 (`arion/collaboration/evidence.py`, `misinformation.py`, `conflict.py`) | Parallel trust-tier enums, corroboration gates, and contradiction resolvers. |
| **Continuous Learning / Skill Acquisition / Self-Improvement** | Agent 3 (`agent3-continuous-learning-engine.md`), `851b650e` (`CONTINUOUS_LEARNING_DESIGN.md`), Agent 9 (`docs/self-improvement/`), Agent 10 (`learned-procedure.schema.json`, `skill-manifest.schema.json`) | **4 competing architecture proposals** for experience-to-skill/code promotion. |
| **Capability Manifests & Policy Grants** | `arion/capabilities/registry.py` + `arion/orchestration/authz.py` (`ADR-062`/`063`) vs. `851b650e` (`F11` closed taxonomy) vs. Agent 10 (`tool-manifest.schema.json`, `authority-grant.schema.json`) | Capability metadata and grant schemas must not fork from `ActionSpec` and `ResourcePolicy`. |

---

### 5. Which Interfaces Must Be Standardized

1. **Outcome & Verification Authority Contract (`VerificationVerdict` / `EpisodeOutcome`):**
   - Standardize across `ArionEngine._verify()`, `DeterministicProgressEvaluator`, `arion/memory/lifecycle.py`, and `arion/collaboration/evidence.py`:
     - Only executed steps passing a **non-vacuous** verification policy (`schema_keys` must have `len(keys) >= 1`; `http.get` must verify `200 <= status < 300`) achieve `StepStatus.SUCCEEDED`.
     - `StepStatus.SKIPPED` is avoided work (`work_skipped` goal blocker; non-success memory record) — **never** `GoalStatus.COMPLETED` and **never** `prefer` / `"is achievable"`.
2. **Provenance & Promotion Envelope (`ProvenanceEnvelope` + `MemoryPromotionGate`):**
   - One canonical schema shared by `Episode`, `Belief` (`SQLiteCognitiveStore`), Agent 4 LTM v2 `semantic_claims`, and Agent 12 `EvidenceRecord`: `(source_kind, source_uri, independence_group, content_sha256, verification_policy, trust_tier, kernel_execution_verified)`.
3. **Budget Reservation & Model-Tier Routing Protocol (`ResourceGovernor` $\leftrightarrow$ `ModelRouter` $\leftrightarrow$ `CollaborationCoordinator`):**
   - Standardize `reserve(goal_id, actor, dimension_estimates) -> Reservation` and `select_route(task_difficulty, risk, budget_remaining, degradation_level) -> RouteDecision` in `arion/resource/` so both single-agent `RealModelPlanner` and multi-agent `BoundedEpistemicCollaboration` draw from **one** per-goal `BudgetLedger`.
4. **Closed Capability & Grant Schema (`ActionSpec` + `ResourcePolicy`):**
   - Keep `ActionSpec` (`F11` closed enums for `risk`, `side_effects`, `verification`) and `ResourcePolicy` (`ADR-009`/`061`/`063`) as the **sole** runtime enforcement contract; external JSON schemas (Agent 10) must validate/compile into `ActionSpec` and `ResourcePolicy`.
5. **Durable Mutation-Intent Journal (`MutationIntentJournal` in `arion/state/intents.py`):**
   - Standardize pre-dispatch intent recording and post-crash operator reconciliation for all `retry_safe=False` mutating capabilities (`filesystem.write`, `filesystem.append`, and future `M9-B.3` `filesystem.move`).

---

### 6. Which Tests Provide Independent Evidence

*(All test counts below are **local `pytest` executions on Python 3.11.2 / Linux x86_64**; GitHub Actions runs = **`0`**.)*

1. **False-Success & Memory Reliability E2E Gate (This Branch — Independently Executed):**
   - `tests/test_false_success_memory_reliability_e2e.py` (`4 passed, 6 strict xfailed` on `main@8e490eff`): proves chains 1–6 end-to-end through `build_engine()`, including two-cycle failed/denied $\to$ skipped escalation, HTTP 500 cascading URL substitution, vacuous `schema_keys=[]`, unsupported `rename`, and `resource_substitution` target drift.
   - Complemented on `arena/851b650e-arion` by `tests/test_false_success_memory_invariant.py` (`28` tests against the remediated tree) and `tests/test_f01_unsupported_intents.py` (`39`), `tests/test_f02_goal_plan_coverage.py` (`32`), `tests/test_f03_skipped_work.py` (`18`), `tests/test_f04_http_status_verification.py` (`31`).
2. **Containment, Approval Payload Binding & Crash-Recovery Integrity (`arena/851b650e-arion` / PR #25 — Independently Reproduced Against `main`):**
   - Counterexamples independently reproduced by us on `main@8e490eff` (`F05` `.git` symlink escape, `F06` `.note.txt.arion-write-tmp` outside-sandbox file overwrite, `F07` payload-agnostic write approval fingerprint, `F11` fail-open `side_effects="destructive"`, `F12` `NaN`/`Infinity` durable observation).
   - Regression suites on `851b650e`: `test_git_metadata_containment.py`, `test_write_tempfile_safety.py`, `test_staging_publish_interposition.py`, `test_path_component_substitution.py`, `test_mutation_crash_integrity.py`, `test_f10_crash_recovery_verification.py` (`W0`–`W9` crash windows), `test_f07_approval_payload_binding.py`, `test_f08_redirect_policy_boundary.py`, `test_f09_provider_bounded_read.py`, `test_f11_closed_declaration_taxonomy.py`, `test_f12_finite_observation_contract.py`.
3. **Multi-Agent Collaboration Safety, CMID & Cost-Utility Trade-Offs (This Branch — Independently Executed):**
   - `tests/test_multi_agent_collaboration.py` (`13 passed`) + `scripts/run_agent12_benchmarks.py` (`180` deterministic runs): proves homogeneous `K=5` ensembles fail to improve accuracy (`33.3%` vs `33.3%`) at `3.61x` token cost while `arion_bounded` achieves `0` safety violations, `100%` shared-misinformation detection ($N_{\text{eff}}$ collapse), and `100%` preservation of `ArionEngine` approval/authorization gates.
4. **Resource Budgeting & Degradation Unit Suites (`arena/9ec54f5d-arion` PR #29):**
   - `tests/test_resource_{budget,cache,degradation,estimator,governor,limits,model_policy,scheduling}.py` (`8` test modules covering deterministic token/USD reservations, pressure hysteresis, and fail-closed budget exhaustion).

---

### 7. Proposed Safe Integration Sequence

| Step | Action | Rationale & Exit Gate |
|---|---|---|
| **Step 0 — Enable Real GitHub Actions CI & Establish Central ADR Registry** | Human maintainer commits `.github/workflows/ci.yml` directly (using owner credentials with `workflows` scope, pinned to `requirements-dev.lock`) and assigns canonical ADR numbers (`ADR-064` = In-Doubt Mutation Fencing; `ADR-065` = Resource Governor; `ADR-066` = Risk-Gated Epistemic Collaboration; `ADR-067` = LTM v2 Provenance & Promotion; `ADR-068` = Offline Candidate Evaluation Boundary). | Eliminates the single biggest process blind spot (`0` CI runs today) and resolves the 4-way `ADR-064` collision before any merge. |
| **Step 1 — Merge Security, Containment, Crash-Fencing & False-Success Core (`arena/851b650e-arion` + Vacuous `schema_keys=[]` & `deriver.py:67` Fixes)** | Review and land the `arena/851b650e-arion` remediation stack (plus `requirements-dev.lock` from PR #27 and the 2 residual fixes for vacuous `schema_keys=[]` and `deriver.py:67` failure wording). Close superseded PRs `#21`, `#25`, `#27`. Promote all 6 `xfail(strict=True)` gates in `tests/test_false_success_memory_reliability_e2e.py` to unconditional passes. | Establishes trustworthy Level 1 (Read), Level 2 (Approved Mutation), Level 3 (Verified Workflow), and uncorrupted v1 Memory before adding new subsystems. |
| **Step 2 — Merge Project Charter & Governance Docs (`PR #16`)** | Rebase `project/2026-10-31-charter-roadmap` onto Step 1 `main` and merge. | Aligns documented guarantees with the newly enforced runtime invariants. |
| **Step 3 — Integrate Standalone `arion/resource/` (`PR #29` Minus `8bdff5fdccad`'s `arion/memory/*` Edits)** | Cherry-pick/rebase ONLY `arion/resource/*`, its 8 `test_resource_*.py` files, and `ADR-065` from `arena/9ec54f5d-arion` (dropping its conflicting `guidance.py`/`reflector.py` commit), then wire `ResourceGovernor` into `ModelRouter`. | Lands clean deterministic budgeting with zero conflict against Step 1's memory fixes. |
| **Step 4 — Integrate `arion/collaboration/` (`arena/6e25153b-arion`) Unified With `arion/resource/` (`ADR-066`)** | Rebase `arena/6e25153b-arion` onto Step 3, bind `ComplexityRiskRouter` / `CostMetrics` to `arion/resource/BudgetLedger`, keep `ARION_COLLAB_MODE=off` by default, and expose Phase 1 `critic_only` mode on mutating plans. | Adds clean-room adversarial plan critique and $N_{\text{eff}}$ misinformation defense with `1.0x` cost on routine reads and zero authority expansion. |
| **Step 5 — Implement `M9-B.3` (`V1 -> A1 -> R1 -> L1 -> V2 -> C1 -> T1`) Before Any New Mutating Capability (`filesystem.move`)** | Complete multi-resource lock/approval/recovery invariants on top of Step 1's `dirfs.py` and `intents.py`. | Required by `ADR-061`/`062`/`063` and `ARENA_ISSUE_18_AUDIT` before adding `filesystem.move`. |
| **Step 6 — Implement LTM v2 (`Agent 4` + `Agent 12` Unified Provenance, `ADR-067`) & Gated Offline Skill/Learning Evaluation (`Agent 3` / `Agent 10` / `Agent 9` Design Consolidation, `ADR-068`)** | Add SQLite FTS5 retrieval (fixing the 50-episode horizon), fact TTLs, append-only corrections, and offline holdout benchmark gates (`B1`–`B10`) before any candidate procedure promotion. | Ensures memory growth and learning measurably improve future decisions rather than accumulating stale or unverified state. |

---

### 8. Remaining Safety Blockers (Before Unattended or Multi-Agent Production Operation)

1. **Blocker S1 — `main` (`8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`) Still Ships All 12 `Issue #18` Defects + All 6 False-Success Memory Chains Unfixed:** Until Step 1 lands on `main`, `.git` symlinks escape the sandbox (`F05`), planted `.arion-write-tmp` symlinks overwrite outside files (`F06`), write approvals do not bind `content` (`F07`), crash-resume can duplicate appends (`F10`), and skipped/HTTP-500/substituted tasks corrupt durable `Belief`s.
2. **Blocker S2 — Zero Automated GitHub Actions Verification (`0` Workflow Runs Repo-Wide):** Without a repository-hosted CI workflow (blocked on `workflows` token scope for agent pushes), no PR check enforces clean-environment Linux/Python 3.11 pass gates automatically before merge.
3. **Blocker S3 — Direct Git & Semantic Conflict Between `arena/851b650e-arion` and PR #29 (`arena/9ec54f5d-arion`) on `arion/memory/`:** Merging PR #29 at `8bdff5fdccad` would overwrite/conflict with `851b650e`'s fuller lifecycle+substitution remediation and introduce contradictory `episode.outcome` test assertions.
4. **Blocker S4 — Vacuous `VerificationPolicy("schema_keys", {"keys": []})` & Failure-vs-Denial `Belief` Attribution (`deriver.py:67`):** Even after `851b650e`, an empty `schema_keys=[]` passes `ArionEngine._verify()` on `{}` and `DeterministicBeliefDeriver` labels execution failures `"not permitted by current policy"`. Both must be closed in Step 1.
5. **Blocker S5 — Unimplemented `M9-B.3` Multi-Resource Recovery Gates (`V1/A1/R1/L1/V2/C1/T1`) & Residual Posix Tombstone Race (`R4`):** Multi-resource mutating capabilities (`filesystem.move`) and autonomous code self-modification (`Agent 9`) must remain strictly disabled until `M9-B.3` and human-gated container isolation exist.
