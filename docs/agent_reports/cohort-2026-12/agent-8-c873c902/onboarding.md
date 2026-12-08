# Agent 8 Onboarding Report — ADR, Documentation & Implementation-Drift Specialist

**Cohort Charter:** [Issue #81](https://github.com/yashmitvats1-hash/Arion/issues/81)  
**Date:** 2026-12-08  
**Status:** Onboarding / S1-A read-only inventory (`PASS` on static + local focused controls; overall release decision remains **HOLD / NOT READY** per Issue #79)

---

## 1. Identity and Role

- **Role:** Agent 8 — ADR, documentation & implementation-drift specialist (New 10-Agent Cohort, Issue #81 §4).
- **Provider / Platform:** Arena.ai Agent Mode (helpful coding agent on Arena.ai; underlying model identity/family is intentionally not disclosed per platform policy).
- **Session & Branch Label:** `arena/c873c902-arion` (unique report-only branch fast-forwarded cleanly onto `coordination/30-agent-work-orders-2026-12-05` @ `f32afa2071c35321d62768f81c99d7ce01073d94`).
- **Permissions & Access Verified:** Local Git repository checkout, read/write on session branch `arena/c873c902-arion`, and GitHub API/CLI (`gh`) read and pull-request write access to `yashmitvats1-hash/Arion` (PR [#89](https://github.com/yashmitvats1-hash/Arion/pull/89) opened directly targeting `coordination/30-agent-work-orders-2026-12-05`). Note: posting comments on issues via `POST /repos/.../issues/81/comments` returns `HTTP 403: Resource not accessible by integration` for this GitHub App token (recorded in `evidence/issue81-comment-permission-403.txt`); PR #89 cross-links `#81` directly on the issue timeline without asking the user to relay anything. I do **not** have coordinator authority, production-writer authorization, merge/release authority, or GitHub Actions CI execution authority (0 workflows / 0 runs exist on the repository).
- **Note on Historical Identity:** I am an incoming member of the December 8, 2026 10-agent cohort, distinct from former `Agent 8` (PR #43, self-maintenance/diagnostics) and former `Fresh-09` (PR #76, documentation claim ledger), whose reports are treated strictly as historical evidence.

---

## 2. Project Comprehension

### Objective
Arion's long-term goal is to become a dependable, increasingly autonomous personal computing agent with persistent state, episodic/semantic memory, structured planning, governed capability execution, deterministic postcondition verification, learning from outcomes, and long-running goal management—explicitly **not** an unconstrained prompt-in/text-out chatbot.

### Current Actual State (`main` @ `77dad38ed05e4992a471f86c205a626e96ab81a0`)
By direct source inspection of `main@77dad38ed05e4992a471f86c205a626e96ab81a0`, Arion is a zero-runtime-dependency Python 3.11+ layered vertical slice backed by SQLite (`72` Python files across 10 subpackages under `arion/`, `184` test files under `tests/`, `63` ADR files under `docs/adr/`, and `26` scripts under `scripts/`):
- **Orchestration & State:** `ArionEngine` (`arion/orchestration/engine.py`) and `SQLiteStorage` (`arion/state/store.py`) implement goal/task lifecycles, revision-CAS persistence, `ResourcePolicy` authorization, durable approval queues (`ApprovalStore`), advisory mutation locks + FIFO wait queues, a cross-process lease-based scheduler with weights/reservations/ceilings, and mutation recovery records (`RecoveryStore`).
- **Capabilities (6 registered, 8 actions in `arion/bootstrap.py:72-84`):** `filesystem.read` (`read`, `list`), `filesystem.write` (`write`), `filesystem.append` (`append`), `filesystem.search` (`search`), `git.log` (`log`, `branches`), and `http.get` (`get`). Mutations and `http.get` are fail-closed/denied under the default bootstrap policy (`arion/bootstrap.py:118-124`).
- **Intelligence, Memory & Cognition:** Deterministic spine by default (`DeterministicPlanner`, `DeterministicRouter`, `DeterministicReflector`, `DeterministicBeliefDeriver`, `GoalManager`), with opt-in OpenAI-compatible model-backed planning and reflection behind strict schema and registry validators (`ADR-057`). Note that `DeterministicPlanner` can emit only **5 of the 8** registered actions (`filesystem.write`, `filesystem.append`, and `filesystem.search` require an explicit or model-produced plan).
- **Interfaces & Notifications:** 78 CLI subcommand paths (`arion/interfaces/cli.py`), an stdlib HTTP approval API (`arion/interfaces/approval_api.py`, `ADR-058`), and an opt-in durable HMAC-signed webhook outbox/worker (`arion/notifications/*`, `ADR-059`).

### Explicitly Not Yet Achieved
- **Not a self-sustaining AGI or autonomous self-improving system:** Safe self-improvement, autonomous code evolution, resource governors, voice/wake-word, vision, GUI, RAG/vector DB, browser automation, and unrestricted shell execution are **not** implemented.
- **Multi-resource mutations (`filesystem.move`, M7-B / M9-B.3):** Withheld (`ADR-060 §10`) and design-only (`ADR-063` is `Proposed — awaiting review. Nothing in this ADR is implemented`).
- **Production reliability closure:** On `main@77dad38`, 12 confirmed security/reliability defects (`F01`–`F12`) remain active and are marked `strict=True` `xfail` in `tests/test_issue18_audit_regressions.py`. Even on the frozen reliability candidate (`5c505a4`), Issue #79 documents open replay-across-replan defects, HTTP exception URL leaks, task/goal terminal-state inconsistencies, memory provenance gaps, test-harness false greens/flakes, and zero GitHub Actions CI runs.

---

## 3. Release and Branch Comprehension

- **Current Release Status:** **HOLD / NOT READY** (governed by Issue #79; preserved unchanged by Issues #80 and #81).
- **Current Inspected `main` SHA:** `77dad38ed05e4992a471f86c205a626e96ab81a0` (root tree `386db08da5b612c44089e5772030783464f86ba9`; `arion/`+`tests/`+`docs/adr/` on `arena/c873c902-arion` are byte-identical to `main@77dad38`).
- **Frozen Reliability Validation Baseline Ref & SHA:** `candidate/reliability-2026-12-05` @ `5c505a413de867d485a53ad8d66da5bd097cb9c2`.
- **Frozen Candidate Tree SHA:** `5410763bd0b46dab426bc28cceed0862cefd1d25`.
- **Coordination PR Base Ref & SHA:** `coordination/30-agent-work-orders-2026-12-05` @ `f32afa2071c35321d62768f81c99d7ce01073d94` (verified readable via `git fetch` and `git rev-parse`; merge-base with `main` is `77dad38ed05e4992a471f86c205a626e96ab81a0`).
- **Immutable / Protected Refs That Must Never Be Moved, Amended, Rebased, or Force-Pushed:**
  1. `candidate/reliability-2026-12-05` (`5c505a413de867d485a53ad8d66da5bd097cb9c2` / tree `5410763bd0b46dab426bc28cceed0862cefd1d25`);
  2. `main` (`77dad38ed05e4992a471f86c205a626e96ab81a0`);
  3. `coordination/30-agent-work-orders-2026-12-05` (target via open, unmerged PR only—never commit directly);
  4. All existing historical `Agent 1–30` and `Fresh-01–12` branches and open PRs (must not be deleted, overwritten, or mass-merged/closed).

---

## 4. Governance Comprehension (Issues #79, #80, and #81)

- **Issue #79 (Reliability Remediation & Release HOLD):** Tracks the concrete P0/P1/P2 release blockers against frozen candidate `5c505a4`: (P0) stopping duplicate external effects across replan/restart and scrubbing URL userinfo/query/fragment from wrapped HTTP/transport exceptions across all 8 non-execution sinks; (P1) unifying task/goal/step outcome truth, enforcing memory admission/read-time provenance, and repairing test-harness false skips/hangs and CI/manifest gaps; (P2) crash vs power-loss durability clarity and resolving the 6 semantic-conflict blobs (`models.py`, `write.py`, `append.py`, `http.py`, `reflector.py`, `events.py`) plus open ADR obligations (`ADR-064` vs `ADR-070..072`). Under #81 §8, prior writer work (`Agent 6`) must pause at a clean handover before the coordinator explicitly designates a single production writer.
- **Issue #80 (Simplification & Stabilization Phase S1):** Imposes an immediate **scope/feature freeze** (no new subsystems, autonomy expansion, or unnecessary ADRs) and launches a **read-only inventory phase (S1-A)** pinned to `main@77dad38` to map runtime architecture, authority boundaries, execution traces, persistence, ADRs, tests, capabilities, and coordination refs. Simplification proceeds strictly via `S1-A (read-only inventory) → S1-B (ranked consolidation decisions) → S1-C (separately authorized, single-writer file-level plan) → S1-D (revalidation on one immutable SHA)`.
- **How #79 and #80 Relate:** Issue #80 **complements and does not cancel or supersede** Issue #79. Reliability remediation under #79 remains mandatory for lifting the release HOLD, while #80 freezes feature creep and prevents speculative refactoring from destabilizing safety boundaries. For Agent 8 specifically, documentation and ADR drift tracking remains **strictly report-only** during onboarding and S1-A so that broad doc/ADR rewrites do not create merge conflicts or moving targets during reliability remediation.

---

## 5. Domain Map (Pinned to `main` @ `77dad38ed05e4992a471f86c205a626e96ab81a0`)

*Evidence type: Direct source and Git tree inspection at `77dad38ed05e4992a471f86c205a626e96ab81a0` (plus cross-ref comparison of `candidate/reliability-2026-12-05` @ `5c505a413de867d485a53ad8d66da5bd097cb9c2`). Full machine-readable ADR inventory attached in `evidence/adr-doc-inventory-77dad38.json`.*

### 5.1 Principal Documentation Corpus (`82` non-coordination Markdown files on `main@77dad38`)
- **Top-level & Architecture:** `README.md` (19 lines), `docs/architecture.md` (1,770 lines).
- **ADR Corpus (`docs/adr/`, 63 files on `main@77dad38`; 64 files on `candidate@5c505a4`):**
  - Standard naming (`ADR-001-*.md` .. `ADR-056-*.md`, `ADR-061-*.md` .. `ADR-063-*.md`): 59 files.
  - Non-standard bare-numeric naming (`057-model-backed-intelligence-path.md`, `058-m6a-authenticated-approval-api.md`, `059-m6b-durable-webhook-notifications.md`, `060-m7-verified-outcome-execution.md`): 4 files.
  - Candidate-only ADR on `candidate/reliability-2026-12-05@5c505a4`: `docs/adr/ADR-064-in-doubt-mutation-fencing.md` (present on `5c505a4` and PR #30/#31, **absent** on `main@77dad38` and dropped on PR #54 head `321044f4`).
  - Missing artifact: `docs/adr/` has **no index/README** mapping supersessions or amendments.
- **Milestone, Audit & Design Notes (`docs/*.md` & `docs/agent_reports/`, 18 files):**
  - Completion reports: `docs/m0-completion-report-2026-08-29.md` through `docs/m5-completion-report-2026-08-30.md`, `docs/m8-completion-note-2026-09-06.md`, `docs/m9b.1-completion.md`, `docs/m9b.2-completion.md`.
  - Proposals, guides & audits: `docs/phase-transition-audit-2026-08-29.md`, `docs/m7-capability-audit-2026-09-05.md`, `docs/m9-architecture-sequencing-proposal.md`, `docs/m9a-operator-guide.md`, `docs/m9a-opt-in.md`, `docs/m9b.2-architecture-proposal.md`, `docs/m9b.3-l1-a1-design-note.md`, `docs/agent_reports/ARENA_ISSUE_18_AUDIT.md`.

### 5.2 Targeted Applicable ADR Subset Selected for Onboarding (and Why)
Per Issue #81 §3.7 (*"Do not attempt to read all 63 ADRs indiscriminately; identify the applicable ones and explain why"*), I ran a lightweight header/metadata scan across all 63 filenames (`evidence/adr-doc-inventory-77dad38.json`) and read in full the **12 structural/boundary ADRs** where documentation-to-code drift, supersession chains, and active reliability conflicts concentrate:
1. **`ADR-001`, `ADR-004`, `ADR-010`, `ADR-020`:** Define the foundational 5-layer architecture, task state machine, at-least-once execution semantics, and mutation recovery fencing—essential because `ADR-064` (on `5c505a4`) explicitly reconciles/supersedes clauses of `ADR-010` and `ADR-020` for replay-unsafe mutations.
2. **`ADR-030`:** Inspected because header scanning flagged it as the **only ADR missing a `- **Status:**` metadata bullet** (`docs/adr/ADR-030-reservation-aware-capacity-planning.md:1-5` uses bare `Status: Approved & implemented...`).
3. **`ADR-057`, `ADR-058`, `ADR-059`:** Use non-standard `057-..059-` filenames and introduce major runtime subsystems (`arion/intelligence/config.py`, `arion/interfaces/approval_api.py`, `arion/notifications/*`) that are **completely omitted** from `docs/architecture.md`.
4. **`ADR-060`, `ADR-061`, `ADR-062`, `ADR-063`:** Govern the verification authority, multi-resource role/canonical views, registration contract, and explicit self-correction chain (`ADR-063` corrects `ADR-061 D1` and `arion/orchestration/resource_set.py` docstrings while remaining unimplemented).
5. **`ADR-064` (inspected on `5c505a4`):** Central to Issue #79 §1.10 (`candidate@5c505a4` implements broader in-doubt fencing than `ADR-064`'s narrower wording, while `ADR-070..072` remain undrafted).

### 5.3 Principal Code Symbols & Tests Used to Validate Documentation Claims
- **Code Symbols Inspected (read-only):**
  - `arion/bootstrap.py`: `build_engine` (verifies registered capabilities, default `ResourcePolicy`, opt-in `WebhookOutboxSink`/`WebhookDeliveryWorker`, `ResourceLifecycle` ownership).
  - `arion/capabilities/registry.py`: `ActionSpec`, `ResourceRole`, `CapabilityRegistry.register`, `validate_capability_declaration`, `is_mutating` (verifies `ADR-061`, `ADR-062`, `ADR-063 D8`).
  - `arion/orchestration/resource_set.py`: `ResolvedResource`, `resolve_resources`, `canonical_identities`, `unresolved_roles`, `primary_resource` (verifies `ADR-061` vs `ADR-063` docstring/consumer drift).
  - `arion/interfaces/cli.py`: `build_parser`, `_api_command`, `main` (verifies 78 CLI subcommands and `ARION_SANDBOX` non-wiring).
- **Contract & Drift Gate Tests Executed Locally on `main@77dad38` (`150` items across 8 files):**
  - `tests/test_resource_declaration.py` (15), `tests/test_resource_views.py` (16), `tests/test_authz_resource_set.py` (15), `tests/test_boundary_every_resource.py` (19), `tests/test_capability_declaration_contract.py` (40), `tests/test_capability_boundary_transit.py` (15), `tests/test_bootstrap_registry_invariant.py` (8), `tests/test_issue18_audit_regressions.py` (22: 12 strict `xfail` + 10 passed controls).

---

## 6. Risk Assessment (Top 3 Domain Risks)

### Risk 1 — Canonical Architecture Document (`docs/architecture.md`) Misrepresents Active Subsystems, ADR Coverage, and Defect/Suite Status
- **Confidence:** **HIGH** (proven by direct source inspection + local pytest execution on `main@77dad38ed05e4992a471f86c205a626e96ab81a0`).
- **Evidence:**
  1. **False-green unpinned suite claim:** `docs/architecture.md:1704` (and `docs/adr/ADR-062-capability-declaration-contract.md:286,438`) claims `Suite: 2042 collected, 2040 passed, 2 skipped, 0 failed, exit 0`. Actual collection on `main@77dad38` is **2,077 collected** across 183 active test files, including **12 `strict=True` `xfail` confirmed security/reliability defects** (`F01`–`F12` in `tests/test_issue18_audit_regressions.py:30-43`). Presenting `main` as a clean 2040-pass baseline hides 12 acknowledged safety/reliability failures from incoming engineers and reviewers.
  2. **Omitted production packages & ADRs:** `docs/architecture.md` references 55 ADRs (`1, 4–6, 9–56, 60–62`) and completely omits `ADR-002`, `ADR-003`, `ADR-007`, `ADR-008`, `ADR-057`, `ADR-058`, `ADR-059`, and `ADR-063`. Consequently, two entire production subpackages—`arion/notifications/` (7 modules implementing `ADR-059` durable webhooks) and `arion/runtime/` (`lifecycle.py`)—as well as the HTTP Approval/Webhook API (`arion/interfaces/approval_api.py`, `webhook_api.py`, `api_authz.py`) never appear in `docs/architecture.md`'s layer or package inventory (`docs/architecture.md:10-23,108-146`).
  3. **Internal layer-by-layer self-contradictions:** Because `docs/architecture.md` grew by appending milestone narratives without updating earlier sections, `docs/architecture.md:145` states `docs/adr/ADR-001..018 — approved architecture decisions` (actual: 63 files), `docs/architecture.md:20` says `filesystem.read (today)` (actual: 6 capabilities / 8 actions), and `docs/architecture.md:735` calls `filesystem.write` *"the ONLY mutating capability"* 29 lines before `docs/architecture.md:764` introduces `filesystem.append` as the *"second mutating capability"*.
- **Impact:** Agents, reviewers, and operators relying on `docs/architecture.md` overlook live attack/coordination surfaces (`approval_api`, `webhook_api`, `notifications`) or misjudge baseline health.

### Risk 2 — Unresolved Contradictions Between Approved ADRs, Proposed Correction ADRs, Candidate ADRs, and Live Source Docstrings
- **Confidence:** **HIGH** (proven by source inspection of `main@77dad38` and `candidate/reliability-2026-12-05@5c505a4`).
- **Evidence:**
  1. **`ADR-061` vs `ADR-063` vs `resource_set.py`:** `ADR-061` (`Approved — implemented`, `docs/adr/ADR-061-resource-role-declaration-boundary-check.md:27-31`) and live code docstrings in `arion/orchestration/resource_set.py:10-15,36-38` state that `canonical_identities` is used for *"fingerprinting, lock acquisition ordering"* and that *"a caller can never approve one resource while locking another."* `ADR-063` (`Proposed — awaiting review. Nothing in this ADR is implemented`, `docs/adr/ADR-063-approval-and-lock-identity-projections.md:3,65-145`) proves that using `canonical_identities` for approval fingerprinting creates a security bug (`move a→b` and `move b→a` collide to identical canonical identities), yet `ADR-061` and `resource_set.py` still instruct future implementers to use the defective assignment. Meanwhile, `canonical_identities` (`resource_set.py:88`) has **zero production callers** in `arion/` on `main@77dad38`, and `ActionSpec` on `main@77dad38` still permits naming a resource role in `security_relevant_params` (`ADR-063 D8` negative control verified in `evidence/adr-doc-inventory-77dad38.json`).
  2. **Stale uncommitted status in `ADR-060`:** `docs/adr/060-m7-verified-outcome-execution.md:3-4` still declares `Status: M7-A implemented (uncommitted)` even though M7-A is committed on `main@77dad38`, while its §7 change table (`lines 427, 435`) lists non-existent files `arion/capabilities/move.py` and `tests/test_move_capability.py`.
  3. **Cross-branch `ADR-064` & `ADR-010`/`ADR-020` divergence:** On `main@77dad38`, `ADR-010:15-20` mandates blind at-least-once step re-execution after crash, and `ADR-064` does not exist. On `candidate@5c505a4`, `docs/adr/ADR-064-in-doubt-mutation-fencing.md` supersedes `ADR-010` for replay-unsafe mutations, yet Issue #79 §1.10 notes that candidate code implements broader in-doubt fencing than `ADR-064`'s narrower wording, PR #54 (`321044f4`) dropped `ADR-064` altogether, and `ADR-070..072` remain undrafted.
- **Impact:** Without an authoritative ADR status/supersession map, production writers or reviewers can enforce conflicting contracts (e.g., `ADR-010` vs `ADR-064`, or `ADR-061 D1` vs `ADR-063 D1`).

### Risk 3 — Unpinned Quantitative Claims, Unresolvable Commit Pins, and Non-Existent CLI/Path References Erode Audit Provenance
- **Confidence:** **HIGH** (proven by repository-wide automated verification against `main@77dad38ed05e4992a471f86c205a626e96ab81a0`).
- **Evidence:**
  1. **Non-existent CLI commands in ADRs:** Comparing all documented `arion ...` invocations against `arion.interfaces.cli.build_parser()` (`78` actual subcommand paths) reveals two fabricated commands in ADRs: `docs/adr/058-m6a-authenticated-approval-api.md:8` cites `arion approvals resolve` (actual commands: `arion approvals approve|deny|list|show`), and `docs/adr/ADR-053-latest-plan-coordination-authority.md:27` cites `arion goal rollback` (actual command: `arion goals rollback`—plural `goals`).
  2. **Unresolvable commit pins in shipped docs:** Scanning all backticked commit hashes across `README.md` and `docs/**` (excluding `docs/coordination/**`) via `git cat-file -t` found 43 resolvable commits and **3 unreachable/unresolvable commit SHAs** on `main`: `6d8e477` (`docs/adr/060-m7-verified-outcome-execution.md:6` and `docs/m7-capability-audit-2026-09-05.md:10`), `7f3fd7f` (`docs/adr/ADR-056-atomic-terminal-transition-lineage-fence.md:51,206`), and `9909988c45c4603d7543e4eaa3aa427d5e837ef1` (`docs/agent_reports/ARENA_ISSUE_18_AUDIT.md:252`, reachable only on unmerged PR #16 ref).
  3. **Dangling file references & unpinned test/demo counts:** `docs/m9-architecture-sequencing-proposal.md:233,356` references 4 non-existent paths (`tests/test_model_integration.py`, `docs/ADR-009-...`, `docs/ADR-057-...`, `docs/ADR-060-...` missing `/adr/`), and historical completion reports (`docs/m1..m5-completion-report-*.md`) cite suite and demo counts without same-line commit SHAs (also corroborated by historical `Fresh-09` PR #76 finding 125/161 claim lines unpinned).
- **Impact:** Violates Arion's exact-SHA reproducibility discipline; auditors cannot distinguish historical point-in-time pass counts from current `main@77dad38` behavior.

---

## 7. Simplification Hypotheses (S1-A Candidates — No Deletion Decisions Made at Onboarding)

Per Issue #80 §5 and Issue #81 §5.7, below are **three bounded S1 hypotheses** in Agent 8's domain. None authorizes edits during onboarding or S1-A.

### Hypothesis H8-1 — `CONSOLIDATE`: Replace `docs/architecture.md`'s 1,770-line Append-Only Milestone Log with a Compact Current-State Reference + Explicit ADR Index
- **Finding ID & Source SHA:** `H8-1` @ `77dad38ed05e4992a471f86c205a626e96ab81a0`.
- **Exact Paths, Symbols & ADRs:** `docs/architecture.md` (lines 1–1770), `docs/adr/` (all 63 ADR files, `ADR-001`..`ADR-063`).
- **Current Responsibility & Runtime Use:** Documentation-only reference; zero runtime Python imports in `arion/` or `tests/`. Currently duplicates prose from 55 individual ADRs (~107 KB) while omitting 8 ADRs (`002, 003, 007, 008, 057, 058, 059, 063`) and 2 subpackages (`arion/notifications`, `arion/runtime`).
- **Tests / Gates Protecting It:** None today (positive control: `tests/test_bootstrap_registry_invariant.py` checks runtime catalog, not doc claims; negative control: `architecture.md:145,735,1704` currently contain stale claims with 0 test failures).
- **Safety / Compatibility Implications:** Zero runtime, persisted-data, or security-boundary impact if historical rationale stays intact inside `docs/adr/ADR-*.md` and `docs/architecture.md` links to an authoritative `docs/adr/INDEX.md`. Premature editing during #79 remediation could cause doc merge conflicts on `ADR-064`, so edits must wait until S1-C.
- **Further Proof Needed:** Complete S1-A `ADR-001..064` status/supersession matrix (Agent 8) cross-checked against Agent 2's package map and Agent 3/4/5/6's authority maps so the consolidated architecture view has zero factual gaps.

### Hypothesis H8-2 — `DEFER`: Unimplemented Multi-Resource Lock/Recovery/Move Design Surface (`ADR-060` M7-B + `ADR-063` L1/A1/R1/V1/V2/C1/T1 + Unused `canonical_identities`)
- **Finding ID & Source SHA:** `H8-2` @ `77dad38ed05e4992a471f86c205a626e96ab81a0`.
- **Exact Paths, Symbols & ADRs:**
  - Docs/ADRs: `docs/adr/060-m7-verified-outcome-execution.md` (§7, §10), `docs/adr/ADR-061-resource-role-declaration-boundary-check.md` (D1), `docs/adr/ADR-063-approval-and-lock-identity-projections.md`, `docs/m9b.3-l1-a1-design-note.md`.
  - Code symbols: `arion/orchestration/resource_set.py:88` (`canonical_identities` — **0 callers in `arion/`**, called only in `tests/test_resource_views.py`), `arion/orchestration/resource_set.py:1-25,33-40` (docstrings contradicting `ADR-063`).
- **Current Responsibility & Runtime Use:** `resolve_resources` (`engine.py:1369,4715`), `primary_resource` (`engine.py:4715`), and `ActionSpec.resources` boundary checks (`authz.py`, `ADR-061 C4`) **are actively used in production** and must be **KEPT**. However, `canonical_identities()` and the multi-resource `filesystem.move` / multi-lock / multi-role-recovery stack (`ADR-063`) have **zero production consumers** because all 8 shipped actions are single-resource.
- **Tests / Gates Protecting It:**
  - Positive controls (must remain green): `tests/test_resource_declaration.py` (15), `tests/test_resource_views.py` (16), `tests/test_authz_resource_set.py` (15), `tests/test_boundary_every_resource.py` (19).
  - Negative control: `ActionSpec` currently accepts `resources=[source, dest]` + `security_relevant_params=["dest"]` (`ADR-063 D8` unimplemented).
- **Safety / Compatibility Implications:** Deleting `resource_set.py` or `ADR-061 C4` would **break a real security boundary** (`PermissionPolicy._resource_allowed` checking every declared resource). Conversely, implementing `ADR-063` / `filesystem.move` now would violate Issue #80 §1's feature freeze and collide with Issue #79's engine/lock/approval remediation. Therefore: **KEEP** `ADR-061 C1–C4` + `resolve_resources`, and explicitly **DEFER** `ADR-063` / M7-B implementation (with a narrow S1-C docstring/status note later so `resource_set.py` stops advertising `canonical_identities` for approval fingerprinting).
- **Further Proof Needed:** Confirmation from Agent 6 (Capabilities/Authz) and Agent 3 (Orchestration) that no Issue #79 reliability fix requires multi-resource locking.

### Hypothesis H8-3 — `KEEP` (Archive Banner Only, Never Delete): Point-in-Time Milestone & Audit Reports (`docs/m0..m9*.md`, `docs/phase-transition-audit-2026-08-29.md`)
- **Finding ID & Source SHA:** `H8-3` @ `77dad38ed05e4992a471f86c205a626e96ab81a0`.
- **Exact Paths, Symbols & ADRs:** `docs/m0-completion-report-2026-08-29.md` .. `docs/m5-completion-report-2026-08-30.md`, `docs/m7-capability-audit-2026-09-05.md`, `docs/m8-completion-note-2026-09-06.md`, `docs/m9-architecture-sequencing-proposal.md`, `docs/m9a-operator-guide.md`, `docs/m9a-opt-in.md`, `docs/m9b.1-completion.md`, `docs/m9b.2-architecture-proposal.md`, `docs/m9b.2-completion.md`, `docs/m9b.3-l1-a1-design-note.md`, `docs/phase-transition-audit-2026-08-29.md`.
- **Current Responsibility & Runtime Use:** Historical engineering records (zero runtime callers; zero test dependencies).
- **Tests / Gates Protecting It:** None in `tests/`.
- **Safety / Compatibility Implications:** Deleting historical milestone/audit notes (`REMOVE`) would destroy provenance explaining *why* defects like M9-B.1's raw-dict capability regression happened (`docs/m9b.1-completion.md` correction block, `ADR-062`). Leaving them unmarked alongside `docs/architecture.md`, however, causes readers to confuse historical snapshots (e.g., `1,478 passed` in M0, `1,953 passed` in M8) with current `main` state. Recommendation: **KEEP** as immutable historical records (potentially grouped or bannered as historical in S1-C, never rewritten retroactively).
- **Further Proof Needed:** Coordinator ruling in S1-B on whether historical milestone notes stay in `docs/` with a header/index classification or move under `docs/history/` in S1-C (checking external PR/ADR links first so no relative links break).

---

## 8. Boundaries and Dependencies

### What Agent 8 Will NOT Edit
- During onboarding and S1-A, I will **not** edit `arion/**`, `tests/**`, `scripts/**`, `.github/**`, `pyproject.toml`, `README.md`, `docs/architecture.md`, `docs/adr/**`, or any other agent's branch/report namespace.
- I will **not** merge, close, rebase, or modify any PR, move any frozen or shared ref, or spawn subagents.

### Evidence Needed From Other Cohort Roles
- **Agent 1 (Integration & work-tracking steward):** Canonical register of historical vs active PRs/branches and open ADR numbers (`ADR-064` on candidate vs `ADR-065..073` proposed on historical branches) so Agent 8's ADR map aligns with the integration register.
- **Agent 2 (Architecture & dependency mapper):** Verified module/call-graph inventory across all 72 `arion/` files to cross-check `docs/architecture.md` layer/dependency claims (e.g., whether orchestration or interfaces violate `ADR-001` boundaries).
- **Agent 3 (Runtime, orchestration & execution) & Agent 4 (State, storage & persistence):** Exact runtime truth on `ADR-010`/`ADR-020`/`ADR-040`/`ADR-041`/`ADR-064` (replay, crash consistency, SQLite tables/pragmas) to validate execution and persistence ADR claims.
- **Agent 5 (Intelligence, cognition & learning) & Agent 6 (Capabilities, authz & security):** Exact code-vs-ADR verification for `ADR-012..016`, `ADR-057` (memory/cognition/model routing) and `ADR-009`, `ADR-018`, `ADR-034`, `ADR-037`, `ADR-058..063` (capabilities, redaction, API/webhooks, resource projections).
- **Agent 7 (Test, CI & reproducibility) & Agent 9 (Product capability & user-workflow evaluator):** Exact current test/skip/xfail manifest and end-to-end CLI/API workflow reachability to cross-check `README.md` and `docs/architecture.md` user-facing claims.
- **Agent 10 (Independent red-team & synthesis challenger):** Counterexample review of Agent 8's drift classifications to ensure no legitimate defence-in-depth layer is mislabeled as contradictory drift.

### Potential Overlap & Deconfliction
- **With Agent 1:** Agent 8 maps factual ADR/doc-to-code status and contradictions; Agent 1 tracks cross-team assignments and integration decisions. Agent 8 does not arbitrate normative policy changes.
- **With Agent 2 & Agent 9:** Agent 2 maps actual code dependencies and Agent 9 evaluates actual user workflows; Agent 8 compares *documented* architecture/workflow claims against their code/workflow findings without duplicating full call-graph or UX evaluations.

---

## 9. Next Bounded Task (S1-A Proposal for Agent 8)

**Proposed Task:** Produce the complete, deterministic **S1-A ADR-to-Code & Architecture Claim Matrix (`ADR-001` through `ADR-063` on `main@77dad38`, plus `ADR-064` delta on `candidate@5c505a4`)** under `docs/agent_reports/cohort-2026-12/agent-8-c873c902/`.

**Scope & Deliverables (Read-Only):**
1. **`adr-matrix-77dad38.md` + `.json`:** One structured record for each of the 63 ADRs on `main@77dad38` (plus `ADR-064` on `5c505a4`), recording: exact file path, naming/header hygiene, declared status vs verified status (`ACTIVE-VERIFIED`, `PARTIALLY-IMPLEMENTED`, `SUPERSEDED/AMENDED-BY`, `CONTRADICTED-BY-CODE`, `PROPOSED-UNIMPLEMENTED`, `CANDIDATE-ONLY`), implementing `arion/` symbols, enforcing `tests/` files, and unresolved Issue #79/#80 links.
2. **`architecture-drift-ledger-77dad38.md`:** Section-by-section claim audit of `README.md` and `docs/architecture.md` (every layer box, package bullet, CLI command, security/durability invariant, and suite figure) pinned to exact `path:line` and verified against `main@77dad38`, building cleanly on historical `Fresh-09` evidence without re-editing any shipped doc.
3. **Reproducible offline verifier script** (stored strictly inside `docs/agent_reports/cohort-2026-12/agent-8-c873c902/evidence/`) with positive and negative controls so Agent 10 can falsify or reproduce every row in <5 seconds.

**Acceptance Criteria:**
- 100% of `docs/adr/*.md` files (63 on `main@77dad38` + `ADR-064` on `5c505a4`) classified with zero unverified guesses (`INCONCLUSIVE` used wherever runtime behavior requires another domain agent's execution proof).
- Every `SUPERSEDED`, `CONTRADICTED`, or `MISMATCH` claim cites exact `file:line`, symbol, and commit SHA, with at least one positive control and one negative control.
- Zero modifications outside `docs/agent_reports/cohort-2026-12/agent-8-c873c902/`.

---

## 10. Local Evidence & Test Execution Summary (Not CI)

*All executions below are **LOCAL sandbox runs** (never GitHub Actions CI; repository Actions workflows = `0`, runs = `0`).*

| Check | Source SHA | Command | Environment | Runtime | Exit Code | Counts | Status |
|---|---|---|---|---|---|---|---|
| Focused ADR/Contract Pytest Run | `77dad38ed05e4992a471f86c205a626e96ab81a0` | `PYTHONPATH=/home/user/Arion /tmp/arion-agent8-venv/bin/python -m pytest tests/test_resource_declaration.py tests/test_resource_views.py tests/test_authz_resource_set.py tests/test_boundary_every_resource.py tests/test_capability_declaration_contract.py tests/test_capability_boundary_transit.py tests/test_bootstrap_registry_invariant.py tests/test_issue18_audit_regressions.py -vv -ra --tb=no` | Linux 6.1.158+ x86_64, CPython 3.11.2, pytest 9.2.0 (isolated `/tmp` venv; repo untouched) | `4.09s` | `0` | `150` collected: `138` passed, `0` failed, `0` errors, `0` skipped, `12` xfailed (`strict=True` `F01`–`F12`) | **PASS** (confirms ADR-061/062 gates pass & F01–F12 remain open xfails on `main`) |
| Full Suite Collection Census | `77dad38ed05e4992a471f86c205a626e96ab81a0` | `PYTHONPATH=/home/user/Arion /tmp/arion-agent8-venv/bin/python -m pytest --collect-only -q` | Same as above | `0.93s` | `0` | `2,077` collected across `183` active test files (184 `.py` files in `tests/` incl. `conftest.py`) | **PASS** (proves `architecture.md:1704` `2042` count is stale) |
| Static ADR/CLI/SHA/Control Audit | `77dad38ed05e4992a471f86c205a626e96ab81a0` | Python AST/argparse/git audit producing `evidence/adr-doc-inventory-77dad38.json` | CPython 3.11.2, git 2.39.5 | `0.31s` | `0` | Positive control (`build_engine` 6 caps / 8 actions = `True`); Negative control (`ADR-063 D8` role-in-`security_relevant_params` still allowed on `main` = `True`) | **PASS** |

Exact node IDs and full output for the 150-item local pytest run are recorded in `docs/agent_reports/cohort-2026-12/agent-8-c873c902/evidence/local-focused-pytest-77dad38.log`.

---

## 11. Explicit Self-Check

I explicitly confirm and attest that:
1. I have **not** modified any production code (`arion/**`), tests (`tests/**`), scripts (`scripts/**`), packaging (`pyproject.toml`), CI/workflows (`.github/**`), ADRs (`docs/adr/**`), `README.md`, `docs/architecture.md`, or any other agent's report/evidence files.
2. Verified via `git diff --stat 77dad38ed05e4992a471f86c205a626e96ab81a0 HEAD -- arion tests scripts pyproject.toml docs/adr docs/architecture.md README.md` (empty).
3. I have **not** moved, amended, rebased, or force-pushed `main`, `candidate/reliability-2026-12-05` (`5c505a413de867d485a53ad8d66da5bd097cb9c2`), `coordination/30-agent-work-orders-2026-12-05` (`f32afa2071c35321d62768f81c99d7ce01073d94`), or any other branch, nor merged/closed any PR, nor spawned any subagents.
