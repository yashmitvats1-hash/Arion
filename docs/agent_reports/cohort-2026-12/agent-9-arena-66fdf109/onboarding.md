# Agent 9 — Product Capability & User-Workflow Evaluation: Onboarding Report

**Issue:** #81 (New 10-Agent Cohort — onboarding, operating charter and initial assignments)
**Role:** Agent 9 — Product capability & user-workflow evaluator
**Session / branch:** `arena/66fdf109-arion` (platform session branch, based on `main@77dad38`; not renamed)
**Source SHA inspected:** `77dad38ed05e4992a471f86c205a626e96ab81a0` (`main`)
**Frozen reliability baseline (not inspected for behaviour, cited for governance):** `candidate/reliability-2026-12-05` @ `5c505a413de867d485a53ad8d66da5bd097cb9c2`, tree `5410763bd0b46dab426bc28cceed0862cefd1d25`
**Coordination base (verified readable via `git ls-remote`):** `coordination/30-agent-work-orders-2026-12-05` @ `f32afa2071c35321d62768f81c99d7ce01073d94`
**Evidence type:** source inspection at `77dad38` + local CLI execution at `77dad38` (commands, exit codes and outputs in §5.3 and `evidence.md`). No GitHub Actions CI was run or claimed. No local run is reported as CI.
**Status:** report-only, read-only onboarding. No production code, tests, CI, ADRs or frozen refs were modified.

---

## 1. Identity and role

- **Role number/name:** Agent 9 — Product capability & user-workflow evaluator (Issue #81 §4).
- **Model/provider and session label:** Arena.ai Agent Mode session on branch `arena/66fdf109-arion`. I do not claim access or permissions I do not have: I have read-only inspection plus report-only write access to `docs/agent_reports/cohort-2026-12/agent-9-arena-66fdf109/` on this branch. I have no production-writer authority, no merge authority, and no authority over frozen refs.
- **Domain:** what a user can actually accomplish with current Arion; end-to-end workflow traces; usability blockers; missing practical capabilities; product priorities vs infrastructure work. I do not propose broad feature expansion before S1 findings are reviewed (Issue #81 §4, Agent 9).

---

## 2. Project comprehension

### 2.1 What Arion is intended to become

Arion is intended to become a dependable, increasingly autonomous personal AI agent (JARVIS/FRIDAY-class) with persistent memory, planning, execution, verification, learning from outcomes, safe self-improvement and sustained operation (`README.md`, `docs/architecture.md`). The long-term ambition is a personal computing system, not a chatbot with tools.

These are goals, not claims that the current implementation already achieves them. I keep demonstrated functionality, planned capability, prototype and research proposal separate throughout this report.

### 2.2 What the repository actually is at `77dad38`

A Python 3.11+ project (`pyproject.toml`: `requires-python = ">=3.11"`, zero runtime dependencies, `pytest>=8.0` dev-only) with a layered runtime and SQLite-backed state:

- `arion/orchestration`: goal/task execution, permissions, scheduling, retries, verification and recovery (`engine.py`, `authz.py`).
- `arion/intelligence`: deterministic and model-backed planning interfaces, validation and routing (`planner.py`, `model_planner.py`, `router.py`, `plan_validator.py`).
- `arion/capabilities`: registered actions — filesystem read/write/append/search, Git log, HTTP GET (`registry.py` + 6 capability modules).
- `arion/state`: task/goal persistence and coordination records (`store.py`, `models.py`).
- `arion/cognition`: goal lifecycle, plan history, progress, strategy and world-state structures.
- `arion/memory`: episodic memory, reflection, retrieval, consolidation and guidance.
- `arion/interfaces`: CLI (`cli.py`, 1,784 lines) plus approval API (`approval_api.py`), webhook admin API (`webhook_api.py`) and shared API authz (`api_authz.py`).
- `arion/observability`: events, audit and error boundaries.
- `arion/bootstrap.py`: composition root wiring all layers (236 lines).

The current `main` is a sophisticated agentic runtime / vertical slice, not a self-sustaining AGI. The deterministic spine runs and is tested with no model (ADR-005, ADR-008). Model-backed planning exists but is opt-in only (ADR-057, `docs/m9a-operator-guide.md`).

### 2.3 What is explicitly not yet achieved

- **No trustworthy completion signal.** Verification is shape-only (`non_empty`, `schema_keys`, `write_verified`, `append_verified` — `arion/capabilities/registry.py:384-387`, `arion/orchestration/engine.py:_verify`). None of the four policies checks that the user's goal was achieved. I reproduced false success live at `77dad38` (§5.3, J3/J4): `count the lines in README.md` and `rename README.md to ARCHIVE.md` both return `COMPLETED` after a single `filesystem.read/read` step. The rename did not happen; no file was created, moved or deleted.
- **No general-purpose action vocabulary.** The complete registered vocabulary is 8 actions across 6 capabilities (§5.1). There is no delete, move, copy, mkdir, shell/process execution, structured content search (grep), file edit/patch, HTTP POST/PUT/DELETE, email/message send, or scheduled trigger.
- **No autonomous operation.** `arion run` is one-shot and foreground. There is no daemon, no recurring/scheduled goals, no watches, no inbound trigger. The scheduler subsystem governs contention for work the vocabulary cannot generate.
- **No user-facing goal submission over HTTP.** The API surface approves/denies approvals and administers webhooks; it cannot submit a goal, run a task, or read a file. All productive work enters through the CLI.
- **No trustworthy autonomy or model planning by default.** The deterministic planner is keyword/regex templates (§5.2). The model planner requires explicit `ARION_LLM_*` environment configuration and has no CLI flag. Enabling either autonomy or model planning before the verification gap is closed would automate/plausibilise the false-success failure mode.
- **Release is HOLD / NOT READY** (§3). Reliability defects in Issue #79 remain open.

### 2.4 Project priority (as I understand it)

Stabilise and simplify before expanding autonomy. Make Arion understandable, reliable, testable and genuinely useful. Reliability is essential but is not the final product; once a safe adequate foundation is demonstrated, recommend the next bounded capability increment. I do not propose broad feature expansion in this report; §9 proposes the smallest useful next step for my domain.

---

## 3. Release and branch comprehension

- **Current release decision: HOLD / NOT READY** (Issues #79, #80, #81). No release, deployment or autonomy expansion is authorised.
- **Current inspected `main`:** `77dad38ed05e4992a471f86c205a626e96ab81a0` (verified: `git rev-parse HEAD` → `77dad38…`; `git ls-remote origin refs/heads/main` → `77dad38…`).
- **Frozen reliability baseline:** `candidate/reliability-2026-12-05` @ `5c505a413de867d485a53ad8d66da5bd097cb9c2` (verified via `git ls-remote`). Frozen candidate tree: `5410763bd0b46dab426bc28cceed0862cefd1d25`.
- **Coordination base:** `coordination/30-agent-work-orders-2026-12-05` @ `f32afa2071c35321d62768f81c99d7ce01073d94` (verified readable via `git ls-remote`). This report's PR targets that branch per Issue #81 §7.
- **Refs that must not be moved:** `candidate/reliability-2026-12-05`, the frozen candidate tree, and `main`. I have not moved, amended, force-pushed or rebased any of them. I have not created a new branch (the session branch `arena/66fdf109-arion` is fixed by the platform) and I have not edited `main` or the coordination branch directly.
- **SHA discipline:** every technical claim in this report is pinned to `77dad38` unless explicitly marked as a governance citation of the frozen baseline. I do not pool findings across SHAs or environments. Local execution evidence was produced in this sandbox (Python 3, local filesystem, disposable DBs under `/tmp`) and is labelled as local execution, never as CI.

---

## 4. Governance comprehension

### 4.1 Issue #79 — reliability remediation and release HOLD

Issue #79 ("December 7 work orders — stop replayed effects, close HTTP leaks and restore release-gate integrity") records the HOLD decision and ten evidence-backed defect families that block release:

1. Replayed external effects across replan/restart (one defect family, five triggers).
2. Permissive retry metadata (omitted `retry_safe` treated as safe).
3. HTTP URL redaction not closed (transport-exception leaks into durable sinks).
4. Task/goal/step terminal-state truth inconsistent.
5. Black-box goal checks failing (false success on tampered reads, wrong-row side effects, duplicate requests).
6. Memory integrity open (provenance, polarity, fail-open revalidation).
7. Test harness false-green and hang paths.
8. Full suite not reproducibly green (timing-dependent failure, snapshot save race).
9. CI and manifest not ready (frozen pin has no statuses/check-runs/Actions runs).
10. Integration and ADR decisions open (2 of 6 semantic conflicts resolved; ADR-070/071/072 not drafted).

Agent 6 is the sole production-code writer under #79. No merge, force-push, deployment, release or autonomy expansion is authorised. The frozen candidate ref must not be modified, amended or moved; remediation must be assembled on a new immutable descendant with verified parent chain.

**Relation to my domain:** items 1–5 are directly product-visible. A user who sees `COMPLETED` for work that replayed, leaked, or never happened cannot trust any workflow. My §6 Risk 1 (false success) is the product face of #79 items 1, 4 and 5. I do not fix these; I report their user impact and defer to the authorised reliability writer.

### 4.2 Issue #80 — Simplification and Stabilization Phase S1

Issue #80 freezes new feature development and architecture expansion (scope freeze, not code freeze). The first simplification pass is read-only: no production edits, test deletions, shared-fixture changes, ADR rewrites, merges, rebases, deployments or releases. It continues #79 reliability work; it does not cancel it.

S1 requires an evidence-first audit: runtime architecture, authority map, execution trace, persistence map, ADR map, test map, capability map and coordination map. Every simplification proposal must carry the evidence record (finding ID, SHA, paths/symbols/call sites, runtime use, protecting tests with positive/negative controls, overlap/defect demonstrated, compatibility/security/recovery/migration risks, KEEP/CONSOLIDATE/DEFER/REMOVE/UNRESOLVED, confidence, smallest reversible next step).

**Relation to my domain:** S1's capability map (output 7: "what a user can demonstrably make Arion do today, which path actually performs it, what is model-backed vs deterministic, and what is only planned/documented") is substantially my domain. My §5 is a draft contribution to that map at `77dad38`. My §7 hypotheses follow the S1 evidence record and make no deletion decision at onboarding.

### 4.3 Issue #81 — this cohort

Issue #81 replaces the previous 30-agent model with a hard limit of 10 active agents, one owner per domain, onboarding before implementation. Agent 1 is a tracking steward, not a second project lead; ChatGPT is coordinator and final decision owner. Onboarding (§5) requires the ten items in this report. Production-code work requires separate explicit coordinator authorisation naming writer, branch/SHA, allowed files and acceptance tests. A proposal is not permission; a recommendation is not an implementation assignment.

---

## 5. Domain map — what a user can actually accomplish

All paths and symbols below are at `77dad38`. Evidence types: **SI** = source inspection, **LE** = local execution (this sandbox, disposable DBs).

### 5.1 Capability map (complete registered vocabulary)

Composition root: `arion/bootstrap.py:build_engine` registers 6 capabilities. Verified live (LE): `arion capabilities` lists all 6; `build_engine` reports `DeterministicPlanner` / `DeterministicRouter` by default.

| Capability | Actions (ActionSpec) | Scope | Side effects | Reachable from `arion run`? |
|---|---|---|---|---|
| `filesystem.read` (`arion/capabilities/filesystem.py`) | `read`, `list` | `filesystem:read` | `read_only` | Yes — the only vocabulary the deterministic planner emits for file goals |
| `filesystem.search` (`arion/capabilities/search.py`) | `search` | `filesystem:read` | `read_only` | **No** — registered and authorizable, but the deterministic planner never emits it (§5.2). Reachable only via programmatic `PlanStep` construction / tests |
| `filesystem.write` (`arion/capabilities/write.py`) | `write` | `filesystem:write` | `mutating`, `retry_safe=False` | **No** — planner never emits it; also DENIED by the default policy (`allowed_scopes` has no `filesystem:write`, `bootstrap.py:126-127`) and `risk="high"` routes to approval when enabled |
| `filesystem.append` (`arion/capabilities/append.py`) | `append` | `filesystem:write` | `mutating`, `retry_safe=False` | **No** — same as write |
| `git.log` (`arion/capabilities/git.py`) | `log`, `branches` | `git:read` | `read_only` | Yes — keyword-triggered (`git`, `history`, `commit`, `branch`, `reflog`) |
| `http.get` (`arion/capabilities/http.py`) | `get` | `http:get` | `read_only` | Planned, but **DENIED by default** — no `url` boundary configured (`bootstrap.py:126-127`); LE confirms `scope 'http:get' not permitted by policy` |

Total: **8 actions**. The M7 capability audit (`docs/m7-capability-audit-2026-09-05.md`, baseline `6d8e477`, since updated post-M8) counted 7 actions / 78 CLI subcommands. At `77dad38` the CLI still has **78 parser nodes** (14 top-level commands; counted by walking `build_parser()` — LE) and the vocabulary is 8 actions (the `filesystem.search` action added in M9-B.1/M9-B.2). The governance-to-action ratio remains roughly **10:1**.

**What a user can demonstrably do today (LE-verified):**

1. Inspect a repository tree and read key files (`arion run "inspect the repository"` → `list` + `read` → `COMPLETED`).
2. Read git history and branches (`arion run "summarize the git history"` → `log` + `branches` → `COMPLETED`; note: this retrieves, it does not summarise — no step synthesises text).
3. Read a single named file (`arion run "count the lines in README.md"` → `read` → `COMPLETED` — but nothing is counted; see J3).
4. Introspect durable state: `tasks`, `status`, `events`, `capabilities`, `goals list|show|progress|diff|rollback|pause|resume|cancel|approve|deny`, `approvals list|show|approve|deny`, `recovery list|show|acknowledge`, `locks list|waiters|queue|show|reclaim`, `scheduler status|workers|queue|show|reclaim|weights|weight|reservations|reservation|ceilings|ceiling|watch`, `memory episodes|reflections|search|stats|consolidate|inspect|prune`, `cognition beliefs|preferences|environment|snapshot|world|goals|strategies|prune-superseded|prune-plans`, `resume`, `api` (approval server).
5. Approve/deny pending mutations via CLI or the approval API — but only if a mutation was ever planned, which the default planner never does (§5.2). The approval workflow is fully built and tested yet unreachable from natural-language goals.

**What a user cannot do today:**

- Write, append, delete, move, copy, mkdir, edit/patch a file via `arion run` (no planner template; write/append also policy-DENIED by default).
- Search file contents (grep) or search filenames via `arion run` (search capability exists but is unplanned).
- Fetch a URL via `arion run` without operator policy configuration (DENIED by default; LE-verified).
- Run shell commands, execute processes, POST/PUT/DELETE over HTTP, send email/messages, or receive any outbound user message except an optional webhook notification (disabled by default, `bootstrap.py` webhook block).
- Submit work over HTTP (no goal/task submission route), schedule/recurring goals, or run Arion as a daemon.
- Operate on any directory other than the Arion checkout itself: `cli.main` hardcodes `sandbox_root=str(root)` where `root` is the repository root (`arion/interfaces/cli.py:344`); there is no `--sandbox` / `ARION_SANDBOX` flag. (SI; also noted in the M7 audit §8.)
- Get a synthesis, summary, count, or any computed answer: no step computes anything; every "answer" is a raw file read or listing. The CLI prints task/step status, not result content.

### 5.2 Planning: deterministic by default, model opt-in only

- `arion/intelligence/planner.py:DeterministicPlanner` maps goal text to steps by keyword/regex: HTTP goals (contains `http://`, `https://`, `fetch`, `download`) → `http.get/get`; git goals → `git.log/log` + `branches`; `summarize`/`explore`/`inspect` → `filesystem.read/list` + `read` of a heuristic key file (`README.md` unless another candidate is named); otherwise a regex fallback `(\S+\.\w+)` → single `filesystem.read/read` of the first filename-like token; otherwise `ValueError("goal not decomposable…")`.
- Critically, the planner **never emits** `filesystem.write`, `filesystem.append` or `filesystem.search` steps. There is no template, no keyword branch and no fallback for them. `_ACTION_TEMPLATES` contains only `read` and `list`. `planner_requirements()` likewise only ever returns `http.get`, `git.log` or `filesystem.read`.
- `arion/intelligence/model_planner.py:RealModelPlanner` implements the full structured pipeline (Goal → `ModelRouter.plan_structured` → `PlanSchema` → `PlanValidator` → `PlanStep`s) with bounded semantic retry and deterministic fallback (ADR-057 D3/D5). It is selected **only** when `ARION_LLM_PROVIDER` (+ model, base URL, API key) is explicitly configured (`bootstrap.py` model-config resolution; `docs/m9a-operator-guide.md`, `docs/m9a-opt-in.md`). There is no CLI `--model` flag. Default LE confirms `DeterministicPlanner`.
- Consequence for the user: without an LLM configured, Arion understands roughly four sentence shapes. With an LLM configured, the model can propose write/append/search steps (subject to `PlanValidator` + policy + approval), but the verification gap (§6 Risk 1) means a plausible wrong plan still passes shape-only verification.

### 5.3 End-to-end workflow traces (local execution at `77dad38`)

All runs: `python3 -m arion.interfaces.cli --db <disposable>/t.db run "<goal>"`, sandbox = repo root (hardcoded). Exit codes are the CLI process exit codes. Full transcripts in `evidence.md`.

| ID | Goal | Result (LE) | Real effect | Verdict |
|---|---|---|---|---|
| J1 | `inspect the repository` | `COMPLETED`, 2 steps (`list`, `read`), exit 0 | Listed root, read key file | ✅ Works — the journey the spine was built for |
| J2 | `summarize the git history` | `COMPLETED`, 2 steps (`log`, `branches`), exit 0 | Retrieved history + branches; no summary produced | ✅ Works as retrieval; ⚠️ mislabelled as "summarize" |
| J3 | `count the lines in README.md` | `COMPLETED`, 1 step (`read`), exit 0 | Read the file; **nothing counted** | ❌ False success — completes without doing the task |
| J4 | `rename README.md to ARCHIVE.md` | `COMPLETED`, 1 step (`read`), exit 0 | Read `README.md`; **no rename, no `ARCHIVE.md`** (verified by `ls`) | ❌ False success — the most serious product finding |
| J5 | `fetch https://example.com` | Task `FAILED`, `scope 'http:get' not permitted by policy`, exit 0 (goal stays `active`) | No request made | ✅ Fails correctly by default (fail-closed), but the user gets no path to enable it |
| J6 | `write hello to notes.txt` | Task `FAILED`, `not a file: 'notes.txt'`, exit 0 | Attempted a **read** of a nonexistent file | ❌ Wrong verb — planner degraded a write request into a read |
| J7 | `search for README in .` | Task `FAILED` (no steps shown), exit 0 | Nothing searched | ❌ Search capability unreachable from `run` |
| J8 | `send me a summary by email` | Task `FAILED`, exit 0 | Nothing sent | ✅ Fails honestly (no filename token → "not decomposable") |

**Pattern (SI + LE):** goals outside the vocabulary that contain no filename fail loudly and correctly. Goals outside the vocabulary that mention a filename silently degrade into a `read` and report `COMPLETED`. The failure mode is not "can't do it" — it is "claims it did it." This reproduces the M7 audit J3/J4 findings at `77dad38` independently.

**Verification seam (SI):** `arion/orchestration/engine.py:_verify` implements exactly four policies: `non_empty` (result dict truthy), `schema_keys` (required keys present), `write_verified` (reported byte size equals planned content length), `append_verified` (prior + appended == reported size). All check shape or self-reported size; none checks that the user's goal was achieved (no post-condition such as "file no longer exists at old path", "line count equals N", or "summary contains X"). ADR-060 (`docs/adr/060-m7-verified-outcome-execution.md`) makes the registry's `default_verification` authoritative for mutations and refuses mutations under unknown/missing verification — a genuine safety improvement — but read-only steps still verify shape only, which is exactly why J3/J4 pass.

**Approval workflow (SI):** `filesystem.write`/`append` are `risk="high"` and route to `REQUIRE_APPROVAL` via `ResourcePolicy` (`arion/orchestration/authz.py`), pausing the task as `awaiting_approval` with a durable `ApprovalRequest` (`arion/state/approvals.py`, ADR-018/019/020). Resolution is via `arion approvals approve|deny`, `arion goals approve|deny`, or the M6-A HTTP API (`arion/interfaces/approval_api.py`: `GET /api/v1/approvals`, `GET /api/v1/approvals/<id>`, `POST /api/v1/approvals/<id>/resolve`, token-authenticated via `api_authz.py`). Correct and deliberate — but unreachable from `arion run` because the planner never proposes a mutation. The M6-B webhook surface (`webhook_api.py`, ADR-059) only announces approvals; it is disabled by default.

**API surface (SI):** there is no `POST /goals`, `POST /tasks`, or any route that submits work or returns file content. An HTTP user can only list/resolve approvals and administer webhook subscriptions. All productive work enters through the CLI.

**Memory/cognition/scheduler/locks/recovery CLI (SI):** ~60 of the 78 parser nodes are operator introspection and policy tuning (weights, reservations, ceilings, capacity plans, lock queues, recovery acknowledgements, memory pruning, belief pruning). All are read-only or explicitly operator-invoked, bounded and audited — well built, but they govern a workload the 8-action vocabulary cannot generate. The memory guidance loop is the exception: `build_guidance_for_episode` → `PlanningContext.guidance` → `apply_guidance_to_steps` genuinely closes (failure-driven resource/action substitution with provenance, consumed by both planners). It can learn *which resource to avoid*; it cannot learn *that the plan was the wrong shape*, because verification never establishes goal achievement — so in J3/J4 there is no failure to learn from.

### 5.4 Domain map — principal files, symbols, ADRs, tests

**Files (all at `77dad38`):**

- Interfaces: `arion/interfaces/cli.py` (`build_parser`, `main`, `_dispatch_command`, `_scheduler_command`, `_locks_command`, `_recovery_command`, `_approvals_command`, `_goals_command`, `_cognition_command`, `_memory_command`, `_api_command`, `_print_task`); `arion/interfaces/approval_api.py` (`ApprovalAPIHandler`, `load_api_tokens`); `arion/interfaces/webhook_api.py` (`WebhookAPI`, `WebhookAPIHandlerMixin`); `arion/interfaces/api_authz.py` (`TokenRegistry`, `authorize`, `Privilege`).
- Composition: `arion/bootstrap.py:build_engine` (capability registration, default `ResourcePolicy`, planner/router selection, webhook wiring).
- Capabilities: `arion/capabilities/registry.py` (`ActionSpec`, `CapabilityRegistry`, `KNOWN_VERIFICATION_POLICIES`, `resolve_verification_policy`, `is_mutating`); `filesystem.py` (`FilesystemReadCapability`); `write.py` (`FilesystemWriteCapability`); `append.py` (`FilesystemAppendCapability`); `search.py` (`FilesystemSearchCapability`); `git.py` (`GitLogCapability`); `http.py` (`HttpGetCapability`, `UrlBoundary`, `StdlibHttpTransport`, `FakeTransport`); `observations.py`.
- Intelligence: `arion/intelligence/planner.py` (`Planner`, `DeterministicPlanner`, `planner_requirements`); `model_planner.py` (`RealModelPlanner`); `router.py` (`DeterministicRouter`); `plan_schema.py`, `plan_validator.py`; `config.py` (`load_model_config`); `providers/` (OpenAI-compatible adapter).
- Orchestration (workflow-relevant seams): `arion/orchestration/engine.py` (`submit_goal`, `run_goal`, `run_task`, `_verify`, `_normalize_step_verification`); `authz.py` (`ResourcePolicy`, `ApprovalHandler`, `Actor`).

**ADRs directly relevant to Agent 9 (12 of 63; selected because each decides a user-visible behaviour, not by reading all 63 indiscriminately):**

- ADR-001 (architectural boundaries) — defines the five layers and the "CLI first" interface order; explains why the user only has a CLI.
- ADR-004 (explicit orchestration state machine) — the Goal→Task→Plan→Authorization→Capability→Observation→Verification→Checkpoint loop the user experiences as `run`/`resume`/`status`.
- ADR-005 (model router / provider abstraction) + ADR-011 (structured intelligence boundary) — why the default planner is deterministic and the model only proposes.
- ADR-006 (capability and permission model) + ADR-009 (resource-aware authorization) — why write/append/HTTP are DENIED by default and what an operator must configure.
- ADR-016 (durable goal management) + ADR-017 (approval and blocked goals) — the `goals` CLI and BLOCKED/awaiting-approval semantics the user sees.
- ADR-018 (approval queue and URL boundary) — the approval API and HTTP allowlist the user must configure.
- ADR-019 (write capability and approval expiry) + ADR-020 (append and mutation recovery) — the only two mutations and their approval/recovery workflows.
- ADR-057 (model-backed intelligence path) — opt-in model planning, fallback, and why there is no CLI flag.
- ADR-058 (M6-A authenticated approval API) + ADR-059 (M6-B durable webhook notifications) — the entire HTTP surface and its disabled-by-default notification path.
- ADR-060 (M7 verified-outcome execution) — registry-authoritative verification for mutations; the boundary of what "verified" means today.
- ADR-062 (capability declaration contract) — why `filesystem.search` became authorizable/plannable (M9-B.2) even though the planner still never emits it.

**Tests (workflow-relevant; all at `77dad38`, not run as a suite for this report):**

- `tests/test_cli.py` (73 lines: `test_cli_run_completes_goal`, `test_cli_tasks_and_status`, `test_cli_events_trail`, `test_cli_resume_completed_task_is_idempotent`, `test_cli_capabilities`) — the only tests that drive the user-facing `run` path end-to-end.
- `tests/test_cli_durable_goals.py`, `test_cli_approvals.py`, `test_cli_locks.py`, `test_cli_recovery.py`, `test_cli_scheduler*.py`, `test_cli_capacity_planning.py`, `test_cli_ceilings.py`, `test_cli_reservations.py` — operator-surface coverage.
- `tests/test_approval_api.py`, `test_api_authz_unification.py`, `test_webhook_api.py` — HTTP surface.
- `tests/test_write_capability.py`, `test_write_execution.py`, `test_write_authorization.py`, `test_append_capability.py`, `test_append_execution.py`, `test_append_authorization.py`, `test_search.py`, `test_gitlog_capability.py`, `test_http_engine_path.py`, `test_url_boundary.py` — capability-level coverage (programmatic, not via `run`).
- `tests/test_model_planner.py`, `test_model_config.py`, `test_m9a_model_integration.py`, `tests/smoke/test_live_provider.py` (gated) — model path.
- `tests/test_verification_authority.py`, `test_verification_engine_authority.py`, `test_semantics.py` — verification semantics.

**Gap note:** no test drives `arion run "rename …"` or `arion run "count …"` and asserts the goal is *not* reported `COMPLETED`. The false-success behaviour (J3/J4) is therefore unguarded by the suite. This is an observation for Agent 7 (test specialist), not a test change by me.

---

## 6. Risk assessment — three most important product risks

### Risk 1 — False success: Arion reports `COMPLETED` for work it did not perform (confidence: HIGH; evidence: LE J3/J4 + SI verification seam)

- **Evidence:** LE at `77dad38`: `count the lines in README.md` → `COMPLETED` after one `read`; `rename README.md to ARCHIVE.md` → `COMPLETED` after one `read`, `ls` confirms no `ARCHIVE.md`. SI: regex fallback in `DeterministicPlanner.plan` maps any filename-mentioning goal to `filesystem.read/read`; `_verify` checks `schema_keys: ["content"]` (present) and declares success. The planner never checks that the plan addresses the goal; verification never checks that the goal was achieved.
- **User impact:** the operator cannot trust `COMPLETED`, which undermines every other status the system reports (goals, tasks, events, memory). This is the product face of Issue #79 items 1, 4, 5. It also poisons the learning loop: a false success generates a positive episode and reflection, teaching the system that the wrong plan shape worked.
- **Why it is #1:** every other product improvement (more verbs, autonomy, model planning) multiplies this failure mode. Adding mutating verbs to a system that cannot tell success from failure produces confident, approved, destructive actions. The M7 audit reached the same conclusion (C1 before C2/C3/C4); I independently reproduce it at `77dad38`.

### Risk 2 — The productive vocabulary is unreachable from the user's only entry point (confidence: HIGH; evidence: SI planner + LE J5–J7)

- **Evidence:** SI: `DeterministicPlanner` never emits `write`/`append`/`search`; `_ACTION_TEMPLATES` has only `read`/`list`. LE: `write hello to notes.txt` degrades to a `read` and fails `not a file`; `search for README in .` fails without searching; `fetch https://…` fails `scope 'http:get' not permitted by policy` with no CLI path to configure the `url` boundary. The default policy (`bootstrap.py:126-127`) allows only `filesystem:read` + `git:read` with a `filesystem:path` boundary; there is no CLI flag for scopes, boundaries, sandbox root, or model configuration.
- **User impact:** the user must be a programmer who constructs `PlanStep`s in Python (or writes tests) to use half the registered vocabulary, and must edit code to enable the other half. The approval queue, mutation locks, recovery registry, scheduler policy suite and webhook system — the majority of the codebase — are unreachable from `arion run`. The product is an introspection tool with a read-only demo attached.
- **Note:** this is not a request to "just add write to the planner." Mutations are correctly gated behind policy + approval + locks + recovery. The risk is that the *only* user entry point cannot express them at all, so the safety infrastructure has no workload and the user has no path to legitimate writes.

### Risk 3 — Operator surface dwarfs user value; the user cannot tell what Arion is for (confidence: MEDIUM-HIGH; evidence: SI CLI count + docs)

- **Evidence:** SI: 78 CLI parser nodes vs 8 actions (~10:1 governance-to-action). `README.md` is 10 lines (quick start only); `docs/architecture.md` is thousands of lines of substrate documentation; the M9-A operator guide documents an opt-in model path with no CLI flag. There is no user-facing capability summary, no "what can I ask?" guide, and no result-content output (the CLI prints step status, never file content or answers). The sandbox is hardcoded to the Arion checkout, so even the read-only demo cannot be pointed at the user's own files.
- **User impact:** a new user cannot discover the four sentence shapes the planner understands, cannot learn that `fetch` requires operator configuration, and cannot get an answer back — only a status. Usability blockers compound: `--db` shadowing across subparsers (documented gotcha in `cli.py`), no `--sandbox`, no `--model`, no `--allow-write` / `--allow-url` operator flags, and exit code 0 even when the task `FAILED` (LE J5–J8 all exit 0; only `goal.status == "failed"` returns 1 in `_dispatch_command`).
- **Why MEDIUM-HIGH, not HIGH:** discoverability and CLI ergonomics are real but secondary to Risks 1–2. A perfectly discoverable false-success system is still untrustworthy. I flag this so S1 does not mistake "more CLI verbs" for "more product."

---

## 7. Simplification hypotheses (at most three; no deletion decision at onboarding)

Each hypothesis follows the S1 evidence record. **No deletion, consolidation or removal is decided here.** All three require further proof and coordinator review.

### H1 — DEFER: autonomous execution daemon / scheduled goals (do not build)

- **Evidence:** no daemon, scheduler, cron or recurring-goal code exists in `arion/interfaces/cli.py` or `arion/bootstrap.py` (SI: `grep schedule|daemon|cron|recurring` finds only the durable scheduler *registry* CLI). `arion run` is one-shot foreground; `run_goal` is a single cycle returning on failure/awaiting-approval.
- **Callers:** none (no caller exists). The scheduler policy suite (weights, reservations, ceilings, capacity planning — ~20 CLI nodes) currently governs no autonomous workload.
- **Tests:** `tests/test_cli_scheduler*.py`, `test_scheduler_*.py`, `test_multi_process_scheduler.py` protect the registry, not a daemon.
- **Safety implications:** unattended execution of a system with false success (Risk 1) automates the wrong thing. DEFER is the safe recommendation, not a deletion — the registry stays.
- **Further proof needed:** Risk 1 closed (semantic verification) + a bounded capability increment with post-conditions, then a single-goal daemon slice with approval gating. **Recommendation: DEFER.**

### H2 — KEEP: approval queue + mutation locks + recovery registry (safety boundaries, not complexity)

- **Evidence:** `filesystem.write`/`append` are `risk="high"`, `retry_safe=False`, routed through `ResourcePolicy` → `REQUIRE_APPROVAL` → durable `ApprovalRequest` → mutation lock → execution → `write_verified`/`append_verified` → recovery registry on uncertain outcomes (ADR-018/019/020/021). This is the only path by which Arion changes the world.
- **Callers:** engine execution path (`arion/orchestration/engine.py`), CLI `approvals`/`goals approve|deny`/`recovery`/`locks`, approval API.
- **Tests:** `test_approval*.py`, `test_write_authorization.py`, `test_append_authorization.py`, `test_mutation_lock_*.py`, `test_atomic_recovery_acknowledgement.py` (with positive/negative controls per Issue #79).
- **Safety implications:** removing or weakening any of these to "simplify" would remove the only safety boundary between a plan and a filesystem mutation. The fact that the planner never proposes mutations (Risk 2) is a *reach* problem, not a reason to weaken the boundary.
- **Further proof needed:** none for KEEP; any future consolidation must prove equivalence (S1 decision principle 2). **Recommendation: KEEP.**

### H3 — UNRESOLVED: `filesystem.search` — registered, authorizable, unplanned (consolidate or wire?)

- **Evidence:** `FilesystemSearchCapability` (`arion/capabilities/search.py`, M9-B.1/M9-B.2, ADR-062) declares a proper `ActionSpec` (`filesystem:read`, `read_only`, resource role `directory`) and is registered in `bootstrap.py`. Yet `DeterministicPlanner` never emits it and `planner_requirements()` never returns `filesystem.search`. LE J7 confirms `search for README in .` fails without searching. The capability is therefore dead *from the user's perspective* while live *from the registry's perspective*.
- **Callers:** registry discovery, `PlanValidator` (can validate it), tests (`tests/test_search.py`). No planner caller.
- **Tests:** `tests/test_search.py` covers execution; no test covers planner emission (because there is none).
- **Safety implications:** low either way (read-only, sandboxed, bounded). The question is product, not safety: is filename search a user need worth wiring into the planner, or is it premature vocabulary that should be DEFERRED until the planner can express it?
- **Further proof needed:** (a) Agent 2/5 evidence on whether any model-planner path emits `search` today; (b) a user-need signal (is filename search actually requested, or is content search/grep the real need — which does not exist at all?); (c) if wired, a planner template + `planner_requirements` entry + a `run`-level test. **Recommendation: UNRESOLVED** (do not remove; do not wire without proof).

---

## 8. Boundaries and dependencies

**What I will not edit:**

- `arion/**`, `tests/**`, `.github/**`, `pyproject.toml`, `docs/adr/**`, shared architecture documentation — prohibited during onboarding and S1-A (Issue #81 §6). I have not edited any of them.
- Frozen refs (`candidate/reliability-2026-12-05`, candidate tree, `main`) and the coordination branch directly.
- Another agent's report or branch; existing Agent 1–30 / Fresh-01–12 reports, PRs and branches (historical evidence, not to be erased or mass-merged).
- Production security changes, test deletions/weakening, permission relaxations, verification weakening, or persisted-data format changes.

**Where I need evidence from another role:**

- **Agent 3 (runtime/orchestration):** confirmation of the exact `run_goal`/`run_task` status semantics behind J5–J8 exit-code-0-on-failure, and whether goal `active` vs `failed` after task failure is intended user-visible behaviour.
- **Agent 5 (intelligence/cognition/learning):** whether the model planner (`RealModelPlanner`) can emit `write`/`append`/`search` steps today (H3 proof (a)), and how memory guidance interacts with false-success episodes.
- **Agent 6 (capabilities/authorization/security):** confirmation that the default-policy DENY for `filesystem:write`/`http:get` and the absence of CLI flags for scopes/boundaries/sandbox are intended fail-closed posture vs missing operator surface (Risk 2).
- **Agent 7 (test/CI/reproducibility):** whether the missing `run`-level false-success guard test (§5.4 gap note) is tracked, and the provenance of `tests/test_cli.py` coverage.
- **Agent 8 (ADR/documentation drift):** whether `docs/architecture.md` and `docs/m7-capability-audit-2026-09-05.md` claims about the 7-action vocabulary are now stale given the 8th (`search`) action, and whether `README.md`'s "summarize this repository" quick start overpromises (J2 retrieves, does not summarise).

**Where overlap might occur:**

- Agent 2 (architecture/dependency mapper) and Agent 10 (red-team) will also map the CLI/capability surface. My contribution is the *user-workflow* view (what the user can do, in what sentence shapes, with what trust), not the dependency graph or the falsification challenge. I will not duplicate their maps.
- Agent 1 (integration steward) owns the finding register; I report findings here for registration, I do not maintain a competing register.

---

## 9. Next bounded task (smallest useful next step for my domain)

**Task: S1-A product workflow evidence pack — a pinned, reproducible user-journey matrix.**

Produce a single evidence document (report-only, no production edits) that, at an exact SHA, runs a fixed set of ~12 `arion run` goals covering every registered capability and every planner branch (inspect, git, fetch, write, search, rename, count, email, plus one approval-required mutation via programmatic `PlanStep` with an explicit test policy), records for each: command, exit code, goal/task status, steps executed, real filesystem/network effect (verified independently, e.g. `ls` / file content / transport call log), and verdict (works / fails correctly / false success / unreachable). Include the positive controls (J1/J2) and negative controls (J5/J8) so the matrix distinguishes "can't do it" from "claims it did it."

**Acceptance criteria:**

1. Every row pinned to one exact SHA; no pooling across SHAs or environments.
2. Every "works" claim backed by an independent external oracle (filesystem state, transport log), not Arion's own status.
3. Every "false success" row includes the independent check that proves the work did not happen.
4. Commands, environment, runtime, exit codes and full outputs recorded verbatim (as in `evidence.md` of this report).
5. No production, test, CI or ADR edits; report-only PR targeting the coordination branch.
6. Findings registered with Agent 1; no duplicate ownership with Agents 2/3/5/6/7/8/10.

This task is deliberately read-only: it makes the product surface *measurable* before any S1-B decision about wiring, consolidating or deferring capabilities. It does not propose or implement any new capability.

---

## 10. Self-check

- I have **not** modified production code (`arion/**`), tests (`tests/**`), CI (`.github/**`), `pyproject.toml`, ADRs (`docs/adr/**`), or shared architecture documentation.
- I have **not** moved, amended, force-pushed, rebased or rewritten any frozen ref (`candidate/reliability-2026-12-05`, candidate tree, `main`) or the coordination branch.
- I have **not** merged any PR, deployed, released, or taken any irreversible external action through Arion.
- I have **not** added or spawned agents, subagents or reviewers. The 10-agent cap is respected.
- I have **not** deleted tests, removed safety mechanisms, relaxed permissions, weakened verification, disabled gates, or changed persisted-data formats.
- I have **not** introduced new subsystems, broad abstractions, identity/autonomy expansion, self-modification, or unrelated features. I propose no broad feature expansion before S1 findings are reviewed.
- All local execution evidence is labelled as local execution, never as CI. No skipped/xfail/missing test is reported as a pass. No results from different SHAs are pooled.
- Uncertain findings are marked **INCONCLUSIVE** where applicable (H3 is UNRESOLVED pending Agent 5 evidence; Risk 3 confidence is MEDIUM-HIGH, not HIGH).
- The only files written by this onboarding are under `docs/agent_reports/cohort-2026-12/agent-9-arena-66fdf109/` on branch `arena/66fdf109-arion`.

---

## Appendix A — Evidence index

- `onboarding.md` (this file) — the ten §5 onboarding items.
- `evidence.md` — verbatim local-execution transcripts (commands, exit codes, outputs) for J1–J8, capability listing, and planner/policy inspection. All at `77dad38`, disposable DBs, sandbox = repo root.

## Appendix B — Mandatory reading checklist (Issue #81 §3)

1. ✅ Issue #81 (full body read).
2. ✅ Issue #79 (title + body read; ten defect families summarised in §4.1).
3. ✅ Issue #80 (title + body read; S1 scope freeze + eight audit outputs summarised in §4.2).
4. ✅ `README.md` (read in full; 10 lines).
5. ✅ `docs/architecture.md` (read: five layers, loop, authorization, execution semantics, vertical slice, memory, cognition, goal management, plan-version fencing).
6. ✅ Package directories relevant to Agent 9: `arion/interfaces/`, `arion/capabilities/`, `arion/intelligence/` (planner/model planner), `arion/bootstrap.py`, plus workflow-relevant seams in `arion/orchestration/`.
7. ✅ ADRs directly relevant to Agent 9 (12 listed in §5.4, with reasons). I did not attempt to read all 63 ADRs indiscriminately.
