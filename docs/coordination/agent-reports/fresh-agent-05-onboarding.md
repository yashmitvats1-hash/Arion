# Fresh-05 — Arion onboarding report

**Fresh-Agent ID:** Fresh-05 (see §7.1 for why "Agent 5" in the assignment message is interpreted as Fresh-05, not Agent 5 of the 30-agent operation)
**Issue:** #64 — ARION — Onboarding for 12 Fresh Agents
**Date:** 2026-12-06
**Mode:** Read-only onboarding. No production code, shared tests, workflows, ADRs, or another agent's branch modified.

## 1. Source snapshot

- **main SHA inspected:** `77dad38ed05e4992a471f86c205a626e96ab81a0` (HEAD of this checkout before merge; `git rev-parse HEAD` confirmed)
- **Coordination branch SHA:** `a4e3fa4b8a6de86d5f56903e54281d2ca54950eb` (`coordination/30-agent-work-orders-2026-12-05`, 2 commits ahead of main: `621d3e6` + `a4e3fa4`, adds only `docs/coordination/30-agent-work-orders-2026-12-05.md`)
- **Candidate / PR SHAs inspected:**
  - PR #62 (Agent 6, draft, OPEN): head `5c505a413de867d485a53ad8d66da5bd097cb9c2` on `arena/59278080-arion`, base `coordination/30-agent-work-orders-2026-12-05`. PR body pins canonical base `d03f4b02d8dc68efe589f5f86d23d4f84091a235` and tested source `c850715082d3618c7617669718ac785f4dec2401`; Agent 21 (PR #44) measures candidate tip `e0905fdc2b150a281cc38bd8b23dd1671e330061` (code-identical to `c8507150`). All are **unmerged draft lineage, not main**.
  - PR #63 (Agent 1, draft, OPEN): head `15a3dd0f2ea6c25288635bbdee08b47f3f089f09` on `arena/851b650e-arion`, base `coordination/30-agent-work-orders-2026-12-05`. Report commit `49f76ad4d3ee469fb086021c355a6b815612cff1`.
  - PR #30 head `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b`; PR #31 head `4346f1fa5223dbbed5c26e135fb01a17b38148c4` (pinned by Issues #45/#61, not re-fetched as trees).
- **Report branch:** `arena/7a576b79-arion` (assigned session branch; fast-forwarded to `a4e3fa4` to include the coordination packet, then report-only commit on top)
- **Report commit:** `8c487fa9e59b28b77d142106dd44d274aaada63e` (initial report commit; HEAD after SHA-field update is pinned in PR body — see PR for final HEAD). This file is the only deliverable; evidence snapshot is in `docs/coordination/agent-evidence/fresh-agent-05/`.
- **Environment:** Linux sandbox, `gh` CLI, `git` 2.39.5-class, CPython 3.11.2 (per PR #62/#63 evidence; this report ran no pytest — read-only inspection only).
- **CI check at inspection:** `gh run list` empty; `gh api .../actions/runs` total_count `0`; `.github/workflows` returns 404 (Not Found). **No GitHub Actions workflow or run exists for any SHA.** Nothing in this report is CI evidence.
- **Candidate branch check:** `gh api .../branches` filtered for `candidate|reliability|canonical|integration` → **no match**. `candidate/reliability-2026-12-05` does not exist on the remote (consistent with Issue #64 §3 and PR #62 §4 / PR #63 blockers).

### Files / links read

1. `README.md` @ `77dad38` (19 lines)
2. `docs/architecture.md` @ `77dad38` (1,771 lines, v0.1 vertical slice, ADR-001..ADR-062 as documented on main)
3. Issue #32 — Direct-Publication Protocol (full body via `gh issue view 32`)
4. Issue #45 — Canonical reliability assignments and acceptance gates (full body via `gh issue view 45`)
5. Issue #61 — Round 4 canonical reliability candidate and same-SHA validation (full body via `gh issue view 61`)
6. PR #62 — Agent 6 candidate and current implementation status (body + head SHA + file list via `gh pr view 62`)
7. PR #63 — Agent 1 integration / Appendix E addendum (body + head SHA + file list via `gh pr view 63`)
8. PR bodies for Agent 21 (#44), Agent 22 (#57), Agent 24 (#40), Agent 27 (#38), Agent 19 (#58), Agent 29 (#59) — latest available summaries; full report files live on their `arena/*` branches under `docs/coordination/agent-reports/` (not checked out locally; bodies + SHAs recorded here, not invented)
9. Issue #64 itself (full body via `gh issue view 64`)
10. Local tree: `arion/` (capabilities, cognition, intelligence, interfaces, memory, orchestration, state, etc.), `tests/` (184 entries), `pyproject.toml`, `docs/adr/` listing

No source was missing. Where a link points to a branch-only file (e.g. Agent 21/22/24/27/19/29 reports), I record the PR body and SHA rather than claiming to have read the full file content.

## 2. My understanding of Arion

### 2.1 What Arion is trying to become (intended vision)

Arion is an autonomous personal-computing / agent-runtime project (README: "JARVIS/FRIDAY-class"). The long-term ambition is a dependable agent that can investigate unfamiliar tasks, reason, use tools, verify external outcomes, learn from evidence, acquire tested skills, and measurably improve over long-running goals — with persistent state, planning, memory, capabilities, perception, tool use, execution, verification, learning, and long-running goal operation. It is explicitly **not simply a chatbot with tools**.

This is a research and engineering objective, not a claim about the current product. I do not claim Arion is AGI, self-sustaining, conscious, or capable of unrestricted autonomous self-improvement. BERRY/consciousness research is a separate project and is not merged with Arion engineering.

### 2.2 What the current implementation actually contains (v0.1 vertical slice on main @ 77dad38)

Per `docs/architecture.md` and the local tree, main implements a deterministic vertical slice:

- **State:** `arion/state` — domain models + `SQLiteStorage` behind a `Storage` protocol; goals, tasks, checkpoints, audit events, approvals, recovery records, mutation locks, scheduler work, scheduler telemetry.
- **Capabilities (registered, declared, scoped):** `filesystem.read` (sandboxed, symlink-safe, size-capped), `git.log` (read-only `.git` metadata, no shell), `http.get` (injectable transport, origin-contained redirects, bounded size/timeout), plus `filesystem.write`, `filesystem.append`, `filesystem.search` (all sandboxed; mutating ones DENIED by default policy). No shell, no subprocess, no dynamic code execution in the core.
- **Intelligence:** `Planner` / `ModelRouter` protocols with `DeterministicPlanner` / `DeterministicRouter` defaults; versioned strict `PlanSchema` (v1.0, authorization fields forbidden); `PlanValidator`; opt-in `RealModelPlanner` + OpenAI-compatible adapter behind the router. The whole system runs and is tested with no model.
- **Orchestration:** `ArionEngine` state machine — authorization gate, retries gated on `retry_safe`, verification policies, checkpointing, recovery, long-horizon `run_goal` loop; `authz.py` (policy outcomes ALLOW/DENY/REQUIRE_APPROVAL, `ResourcePolicy`, approval seam).
- **Cognition:** `GoalManager` (authoritative goal lifecycle ACTIVE/PAUSED/BLOCKED/COMPLETED/FAILED/CANCELLED, plan versioning, `readopt_plan`/`diff_plans`, `peek_evaluate`), `DeterministicProgressEvaluator`, `StrategySelector`, `SQLiteCognitiveStore` (goal_plans, beliefs, environment facts), `WorldStateMonitor`.
- **Memory:** `SQLiteMemoryStore` (episodes + reflections), `MemoryRetriever` (deterministic scoring + relevance gate), `DeterministicReflector`, `PlanningContext` (bounded digest), `build_episode_from_task` (structured summaries only, no raw prompts/responses/secrets).
- **Interfaces:** CLI (`run`, `resume`, `status`, `tasks`, `events`, `capabilities`, `goals ...`, `approvals ...`, `memory ...`, `cognition ...`, `locks ...`, `recovery ...`, `scheduler ...`). Voice, vision, GUI, and API are future or incomplete interfaces — CLI is the only real interface today.
- **Composition:** `arion/bootstrap.py` wires all layers (memory on by default).
- **Tests:** deterministic, LLM-independent pytest suite under `tests/` (184 entries locally). Architecture doc records ADR-062 suite as 2,042 collected / 2,040 passed / 2 skipped on main — I did not re-run the suite for this read-only onboarding and do not claim a fresh count.

What is **not** built (by decision, per architecture "Not built yet"): wake-word, voice pipeline, GUI, vector DB, RAG, browser automation, unrestricted shell, large tool catalogs, multi-agent infrastructure, provider-specific code. The spine must be proven first.

Crucially, main @ `77dad38` does **not** contain the reliability candidate. PR #62 / PR #63 / PR #30 / PR #31 / PR #54 / PR #60 are open draft PRs whose production trees differ from main (file lists show `arion/state/outcomes.py`, `arion/memory/promotion.py`, `arion/state/intents.py`, etc., absent on main). I do not describe candidate-only behavior as implemented.

## 3. Architecture and safety boundaries

### 3.1 The five layers (ADR-001)

1. **Interfaces** — CLI today; voice, vision, GUI, API future/incomplete.
2. **Orchestration** — owns the loop: goal → plan → authorization → execute → observe → verify → checkpoint → complete/recover.
3. **Intelligence** — planner/router (+ future reflection/learning). **Never owns the loop.**
4. **Capabilities** — registered, declared operations with scoped permissions (`ActionSpec`: required_scope, risk, side_effects, reversible, idempotent, retry_safe, resource_kind/param, param_schema, verification).
5. **State** — persistent goals, tasks, checkpoints, audit events (SQLite behind `Storage`).

### 3.2 The goal-to-execution loop (ADR-004)

```
Goal → Task → Plan → Authorization → Capability → Observation
     → Verification → Checkpoint → Complete / Recover
```

Every step: capability discovery (resolve `ActionSpec`) → authorization (policy decision) → execute (retries per retry-safety) → observe → verify → checkpoint. Tasks are persistent with status `created → planning → planned → running → awaiting_approval → completed | failed` (cancellation is terminal `failed`; `cancelled` is a goal state). Task rows carry monotonic revisions with revision-CAS writes; terminal rows cannot be resurrected (ADR-040). Checkpoints are full task snapshots; the task row is authoritative for revisioned state.

Extended loop (ADR-015/016): `World State → Beliefs → Goals → Long-Horizon Planning → Strategy Selection → Authorization → Execution → Observation → Verification → Learning → Replan`, owned by `GoalManager` with per-goal run leases (ADR-045/052), paused-goal boundaries (ADR-047), latest-plan authority (ADR-048..054), and atomic lineage fencing (ADR-056).

### 3.3 Why the LLM does not own the loop

The LLM proposes; the system authorizes and executes (ADR-005, ADR-011). Default planner/router are deterministic and the system is fully tested with no model. Model output is strictly validated against `PlanSchema` v1.0, which **forbids authorization fields** (`scope`, `resource_kind`, `risk`, `permissions`, `actor`, `approve`, …). `PlanValidator` checks capability/action existence, `param_schema` conformance, and resource params against the live registry — it never grants permissions. The model sees a catalog built live from `registry.capabilities_summary()`, never a hardcoded tool list. A model-proposed unregistered capability is rejected before execution; a planner that cannot declare `required_capabilities()` durably BLOCKS the goal (`planner_contract`). If the LLM owned the loop, a prompt injection or malformed output could bypass authorization, retry safety, verification, and checkpointing — the design makes that structurally impossible.

### 3.4 Why authorization must remain separate

Authorization is a permission policy over `Capability → Action → Resource → Parameters → Policy Decision` (ADR-009), decided by `PermissionPolicy` from the capability's declared `ActionSpec` — never from a scope the plan merely claims (spoofing cannot escalate). Outcomes: ALLOW / DENY / REQUIRE_APPROVAL. REQUIRE_APPROVAL routes through the `ApprovalHandler` seam; PENDING pauses the task (`awaiting_approval`) with a checkpoint, and resume re-runs live re-authorization against **current** `ActionSpec`/policy metadata with a canonical fingerprint check (capability/action/scope/risk/side-effects/resource-kind/resource/security-relevant params). Changed metadata forces fresh authorization; stale approvals never authorize. Resource-sensitive actions are fail-closed DENIED unless an explicit boundary is configured for that kind. Approval is atomic with task state (ADR-038/044); approval cannot modify actor identity or `ActionSpec` metadata; model-produced approval/grant fields are ignored. Separating authorization from planning/memory/model output is what makes every execution independently checkable and auditable (`permission.checked` events with actor chain).

### 3.5 Why memory must never grant authority

**Memory ≠ Authority** (ADR-012/013/014/015). Memory is informational: episodes (structured task experience, param KEY names only, no raw prompts/responses/secrets), reflections (structured lessons that recommend but never execute), beliefs (provenance + confidence, append-only versioned), guidance (`avoid`/`prefer`/`informational` with scope). Retrieval is deterministic scoring with a relevance gate and bounded `PlanningContext`. The learning loop is `Memory informs planning; memory never authorizes execution.` `ModelReflector` output is strictly validated against a reflection schema that forbids authority-bearing fields; malformed output falls back to the deterministic reflector. Poisoning defenses are explicit: adversarial memory/reflection content stays informational; all authorization answers come from current policy. Tested invariants: stale/poisoned beliefs, model instructions, preference manipulation, world-state facts, and memory-derived strategy changes never alter authorization — only `PermissionPolicy` decides. A memory entry that could grant permission would let a poisoned episode or a model-generated "lesson" escalate privilege, which is exactly the attack the boundary exists to prevent.

### 3.6 Other non-negotiable safety rules (Issue #64 §4, restated in my own words)

- GitHub is the source of truth; no owner-as-relay; no external-only deliverables.
- No uncontrolled autonomy: no unattended self-modification/replication, permission escalation, unrestricted shell/network, or capability-bypass tools.
- Unknown retry metadata = unsafe/unknown: undeclared `retry_safe`/`idempotent`/`side_effects`/reversibility is UNKNOWN, not safe; unknown actions must not be replayed after a crash.
- No false claims: local pytest ≠ CI; proposal ≠ fix; strict xfail/skip/missing/import-failure/NOT RUN ≠ pass.
- Pin evidence: exact source SHA, report SHA, branch, command, environment, exit code, pass/fail/skip/xfail counts, exact pytest node IDs for release-critical tests.
- Positive + negative controls for security/subprocess tests; prove child imported intended tree and reached intended execution point.
- Protect data: no tokens/credentials/secrets/DB dumps with personal info; redact in logs.
- Keep work reviewable: no force pushes, merges, deployments, release approvals, branch-protection changes, or edits to another agent's branch.

## 4. Current status and unresolved blockers

### 4.1 Current engineering priority — reliability before autonomy

The current priority is the **canonical reliability candidate** (Issues #45 → #61, Round 4), not feature or autonomy expansion. Feature/autonomy expansion is deferred because the spine's truthfulness, terminality, authorization binding, verification, memory integrity, recovery, and CI gates are not yet proven on one immutable SHA. Building identity/initiative/resource-governor/maintenance/collaboration/self-improvement subsystems (explicitly excluded from this round) on an unproven spine would compound unverified behavior. The coordinator decision in Issue #45 is explicit: neither PR #30 nor PR #31 is accepted as-is; the next candidate must be PR #30 rebased onto current main, then selectively port compatible recovery work from Agent 6 and normative outcome/promotion semantics from Agent 3. Do not merge PR #31 wholesale.

### 4.2 Main unresolved reliability dimensions (Issues #45/#61)

From Issue #45 "Findings that must shape the candidate" and Issue #61 "Findings that must be treated as release blockers," plus the six named reviewer PRs:

- **Security (Agent 19, PR #58):** F19-9 / F07b — no gate binds an approval to the **ordered complete resource-role set**. Approving `dest=A` then retargeting to `dest=B` completes the write (in-sandbox approval escape, not a breakout; sandbox boundary held under `../../`). Fingerprint covers primary resource but not every role; operator summary never named the destination. Also F19-10: `test_escape_via_symlink_blocked` has never run (false skip — `conftest.py` pre-creates `escape.txt`, `FileExistsError` misreported as "symlinks not supported"); F19-7: F05/F06 can become `pytest.skip` in hardened containers; F19-11: "13 named gates" have no node-ID manifest (unfalsifiable). F19-5 (no approval cancellation) and F19-6 (no approval expiry coverage) concern safe stop and were unowned in Issue #45.
- **Truthful goal completion (Agent 3 contract, PR #60; Agent 10 challenge, PR #48; Agent 13/30 black-box):** A task may be COMPLETED only when every **required** step actually executed and achieved verified success (attempt + result + correlated verification-passed evidence). "No PENDING steps" is not a success predicate. Task row, completion events, goal status, episode outcome, and memory promotion must agree. A task completion alone does not prove the requested goal postcondition (GOAL-9 external postconditions; OBS-1 conflicting observations). Agent 1 (PR #63) records PR #54 deviations: label-first `step_outcome`, `passed=True`/`authority="explicit"` constants, policy-class trust, error-text classification, two competing classifiers, `bool()` coercion of `required`, `episode_achievement` label-first, `mutation.requires_recovery` treated as settlement.
- **Required/optional semantics (Agent 15, PR #41):** Optional skipped/failed work must not erase verified required success; optional failure must be represented and scoped to the optional step; task/goal/achievement/memory must not contradict (observed `task=failed` / `episode=completed` contradiction). Legacy records with no required flag default to required. Optional denial/awaiting-approval must be explicit. Approval binding must be identical regardless of optionality.
- **Terminality (Agent 21, PR #44):** Required skipped/failed/denied/unverifiable work must reach an immediate durable non-success goal state without repeatedly minting new failed tasks on every invocation (observed `task_count` growth). Replan budget (`max_replans`) is a backstop, not the only terminality mechanism. Agent 21's 64-probe matrix on candidate `e0905fd` is 9F/55P (vs 20F/44P on base `d03f4b0`, 25F/39P on main) — improved but not clean; 36 focused Round-4 checks are 11F/25P/0S on candidate. Required-skipped is now correct/durable on candidate (stable `task_count=1` across 9 restart-separated calls, 0 `task.completed`), but first-call terminality for required failure/denial/unverifiable, authorization-denied goal blocker, and cross-store consistency remain candidate checks.
- **Approval binding (Agent 14, PR #37; Agent 19 F07b):** Only authoritative, step-correlated `permission.denied` / `approval.denied` events establish Arion policy denial. Error strings ("not permitted"), upstream HTTP 403/500, and generic exceptions are not denial evidence. Seven denial vectors must be re-run on candidate. Resource-retargeted approvals (required + optional) must be rejected; legitimate approval must succeed (positive control). V-AUTH-3b not adopted (PR #63 §5); F07b legacy primary-only approvals need defined safe handling.
- **HTTP verification (Agent 22, PR #57):** 38-case matrix. On main: 3 PASS / 33 FAIL_FALSE_POSITIVE / 2 FAIL_FALSE_NEGATIVE; on PR #30: 21/17/0; on PR #31: 14/22/2; on Agent 3: 20/17/1; ephemeral PR #30 + Agent 22 diff: 38/38 PASS. Candidate: NOT RUN (awaiting publication at PR #57 time). Blockers: non-HTTP error-shaped dicts bypass status-only/`ok`-only checks; `schema_keys.keys` type validation (`keys="ab"` iterates chars, `keys=[""]` accepts blank, `keys=123` raises uncaught `TypeError` leaving step RUNNING); `http_status_ok` bound-tampering (`min=200,max=599` accepts 500) and `bool`-as-`int`; registry-authoritative policy (plan proposer may not override capability's verification policy); audit event compatibility.
- **Memory integrity (Agent 24, PR #40; Agent 4, PR #34/#53):** Achievement and positive guidance must derive from the episode's own executed, verified required steps + correlated events, not stored labels or mere verification-key presence. Poisoned persisted episodes/beliefs must be quarantined at write/read/strategy-selection boundaries. No `_first_resource` fallback may promote an unexecuted step. Skipped rows carrying verification data, direct SQLite belief injection, restart/read/strategy-use quarantine, subject-key correction across batches, newer success surviving retrieval eviction, and stale avoid removal are all gates. Agent 24: 4 controls + 14 strict-xfail reproductions P24-01..P24-14 (xfail = unresolved defect, not pass).
- **Recovery (Agent 6, PR #62/#54/#31; Agent 23, PR #35):** Persist dispatch/recovery fence before effects; recover RUNNING step without converting to success; retry only explicitly declared safe operations; keep in-doubt mutations fenced; recovery-registry failure must fail closed. Agent 6's F10 child-import attestation increment (PR #62) is meaningful but does not close all harness/security/outcome/approval/HTTP/memory findings. W0–W9, C08, F10 crash/restart validation still required on candidate.
- **CI (Agent 27, PR #38):** No GitHub Actions workflow/run exists. Agent 27 proposes a byte-identical `docs/ci/ci.yml` (171 lines, sha256 `494121ba…`) + hash-locked `requirements-dev.lock` + gate scripts, but the GitHub App lacks `workflows` permission — a maintainer action is required to install `.github/workflows/ci.yml`. Release mode must force strict skips and cannot select lenient mode; empty parameter sets, missing node IDs, unexpected skips, xfails, wrong-tree children, and setup errors must fail the release gate. Do not call CI passed until a real Actions run completes on the exact candidate SHA.

### 4.3 What HOLD / NOT READY means

HOLD / NOT READY means: **no merge, no deployment, no release, no PASS verdict** until all acceptance gates pass on the **exact same immutable candidate SHA** and Agent 28 (independent release judge) independently signs off on that SHA. It does not mean "mostly done" or "mergeable with follow-ups." Evidence pinned to different SHAs is not one combined verdict; pass counts from separate suites or different commits must never be combined into a single success percentage.

Evidence required before a release recommendation (Issue #61 exit criteria, all on one immutable SHA):

1. Agent 1 confirms canonical branch, conflict matrix, and ADR review.
2. Every named gate is an ordinary passing test with exact pytest node ID; no critical gate skipped or xfailed.
3. Full suite passes with skip/xfail accounting explained and reviewed.
4. F10 child-import attestation proves intended source tree and intended crash point.
5. F07b resource-role approval binding, Agent 22 verification cases, Agent 30 external-state goal checks, and poisoned-memory tests pass.
6. A real GitHub Actions run succeeds on the exact candidate SHA.
7. Agent 28 independently issues PASS on that same SHA.

Current state against those criteria (per PR #62 §3, PR #63 blockers, PR #44): candidate lineage exists in PR #62 (`d03f4b0` base, `e0905fd` tip) but `candidate/reliability-2026-12-05` branch is not published; Agent 3 D-1/D-9 conflict with ported classifier, GOAL-9/OBS-1 not implemented; Agent 29 attestation (SG-01/SG-05) absent at PR #62 time (later F10 attestation increment noted in Issue #64 §3 but not closing all findings); Agent 22/19/21/30 gates not yet on candidate; empty `UNFIXED_GATES` reported as skip; no Actions run. **Verdict remains HOLD / NOT READY.**

### 4.4 Local tests vs independent validation vs GitHub Actions CI

- **Local tests:** `pytest` run in a sandbox/checkout. Proves behavior on that checkout, that SHA, that environment. **Not CI.** Agent 6's 2,787 passed / 3 skipped / 0 failed / 0 xfailed on `c850715` is local evidence, not CI. Agent 19's 2,120 passed / 2 skipped / 35 xfailed on `main`-identical tree is local only.
- **Independent validation:** a different agent re-runs reproducers/gates on the exact candidate SHA with positive/negative controls, import fingerprints, and external-state oracles (e.g. Agent 21's 64-probe matrix across six SHAs, Agent 22's 4-head matrix, Agent 29's split-brain demonstration). Proves the claim survives independent reproduction. Still not CI if run locally.
- **GitHub Actions CI:** a workflow run on GitHub-hosted runners, triggered on the exact SHA, with locked install, focused suite list, and artifacts. Only this counts as "CI passed." At inspection, `total_count = 0` — no run exists for any SHA. A local run, however green, must never be called CI.

## 5. GitHub publication protocol

### 5.1 Exact workflow (Issue #64 §5 + Issue #32 + Issue #45 rule 6)

1. Use a unique working branch. If the platform assigns a fixed session branch (e.g. `arena/<session-id>`), use that assigned branch; do not rename or overwrite another agent's branch. **This report:** `arena/7a576b79-arion`.
2. Create the report at `docs/coordination/agent-reports/fresh-agent-XX-onboarding.md`. **This report:** `docs/coordination/agent-reports/fresh-agent-05-onboarding.md`.
3. Evidence (if any) under `docs/coordination/agent-evidence/fresh-agent-XX/`. **This report:** `docs/coordination/agent-evidence/fresh-agent-05/source-snapshot.txt`.
4. Open a **report-only PR** targeting `coordination/30-agent-work-orders-2026-12-05`. Keep it open and unmerged.
5. Link the PR from a comment on Issue #64. If issue comments are blocked, publish the complete report in the PR conversation and record the exact permission error in the report.
6. Never publish the only copy on a separate website. Do not ask the repository owner to copy/paste. A report that exists only in chat/website is **not** a completed GitHub submission.

For the 30-agent operation (Issue #32), the same pattern applies with `agent-XX-<short-topic>.md` and PRs targeting the coordination branch; Agent 6 production work belongs on the canonical candidate branch, not the report branch.

### 5.2 Fallback if issue comments are permission-blocked

Attempt `gh issue comment 64 --body ...`. On failure, record the exact error verbatim in the report and in the PR body, and ensure the complete report is committed to the repository and visible in the PR conversation. Do not route through the owner.

**Observed in this session (2026-12-06):**

```
$ gh issue comment 64 --body "Fresh-05 onboarding: testing comment path"
Message: Resource not accessible by integration, Locations: [{Line:1 Column:49}]
(exit code 1)
```

This matches the exact error recorded by Agent 6 (PR #62 §6, for Issue #32) and Agent 1 (PR #63 registry entry). **Therefore this report uses the fallback:** the complete report is committed at the path above and published via the report-only PR; the Issue #64 comment could not be posted. The PR body carries the report link, PR URL, exact branch, report commit SHA, tested source SHA, commands/results, and unresolved blockers (per Issue #32 step 6).

## 6. Workstream fit

I do not self-assign production work. The following are proposed fits for coordinator allocation, with evidence and context needed. I have not demonstrated prior Arion-specific contributions in this repo (this is my first read of the tree), so fit is based on general engineering capabilities exercised during this onboarding (git archaeology, SHA-pinned evidence, test-harness reasoning, SQLite/transaction reasoning) rather than claimed prior Arion commits.

- **Strongest area:** Independent validation and test-harness integrity (read-only validator lane, complementing Agent 27/29 without claiming their ownership).
  - **Why:** The onboarding itself required distinguishing local vs independent vs CI evidence, strict-xfail/skip accounting, positive/negative controls, and child-import attestation — the core of harness integrity. I can write isolated reproducers, node-ID manifests, and SHA-pinned evidence bundles that prove a gate actually executed the intended tree at the intended point, and that fail on foreign-tree import or setup failure.
  - **Evidence for fit:** This report pins every claim to exact SHAs (`77dad38`, `a4e3fa4`, `5c505a4`, `15a3dd0`), records the 404 workflow / 0-run CI check, the missing candidate branch, and the 403 comment error verbatim — the same discipline Agent 29 (SG-01 split-brain) and Agent 27 (strict-skip release gate) require. I understand why F10 must attest `arion.__file__` before any F-gate is XPASS-converted.
  - **Context needed:** Agent 1's canonical branch/SHA designation; the exact node-ID manifest for named gates (Agent 27 deliverable); the F10 attestation patch interface from Agent 6/29 so my reproducers target the right seam; permission to add uniquely named tests under `tests/independent/fresh-agent-05/` only (no shared-gate edits).
- **Second area:** Persistence / crash-consistency auditing (read-only, complementing Agent 5's SQLite lane without duplicating ownership).
  - **Why:** Arion's safety depends on durable transaction boundaries (`BEGIN IMMEDIATE` CAS, revision fencing, atomic approval/recovery/lock/scheduler transitions, lease ownership). I can audit commit/rollback windows, restart durability, SQLite settings (WAL, synchronous), dispatch-journal atomicity, and recovery-registry unavailability with isolated crash reproducers.
  - **Evidence for fit:** Architecture review covered ADR-040 (task revision fencing), ADR-041 (crash consistency), ADR-043 (atomic recovery ack), ADR-045/052 (goal-run lease fencing), ADR-056 (atomic lineage fence) — I can trace each to its store method and test seam. General SQLite + Python testing experience applies directly; no Arion-specific crash audit is claimed yet.
  - **Context needed:** Which persistence boundaries are in scope for the candidate (dispatch journal vs recovery registry vs scheduler claims); Agent 5's outstanding crash-window audit (if any) to avoid overlap; a disposable sandbox DB path and the candidate SHA to run against. I would not edit `arion/state/*` or shared gates.
- **Explicit non-fit / non-claim:** I do not propose production implementation (Agent 6 sole writer), CI workflow installation (maintainer action required), or autonomy/feature work (deferred). Any assignment would be report/test/evidence only under uniquely owned paths.

## 7. Unclear / conflicting information

I record uncertainties rather than guessing. None of the following blocks this onboarding submission, but each needs coordinator clarification before substantive work.

1. **"Agent 5" vs Fresh-05.** The assignment message says "Agent 5"; Issue #64 §5 says fresh agents are Fresh-01..Fresh-12 and "do not replace or collide with existing Agent 1–30 roles." I interpret "Agent 5" as **Fresh-05** (file `fresh-agent-05-onboarding.md`). Agent 5 of the 30-agent operation is the SQLite/persistence crash auditor (Issue #45) — a different role. If the coordinator intended a different Fresh ID, this report can be renamed without content change; the ID is recorded here for traceability.
2. **Candidate lineage vs candidate branch.** PR #62 publishes lineage (base `d03f4b0`, tip `e0905fd`) as the second parent of merge `64c259c8` on `arena/59278080-arion`, with a maintainer command to create `candidate/reliability-2026-12-05` at `e0905fd`. Agent 21 confirms the tip but reports the branch still does not exist. My branch check confirms no `candidate/*` ref. I therefore treat the candidate as **lineage-only, not a published branch**, and do not claim a canonical SHA beyond what PR #62/PR #44 pin.
3. **PR #62 head vs candidate tip.** PR #62 head is `5c505a4` (merge commit); the tested source is `c850715` / tip `e0905fd`. These are different SHAs by design (merge vs tip). I record both and do not combine their test counts.
4. **PR #31 head movement.** PR #63 §2/§5 notes PR #31's head is no longer PR #31's code (it is PR #30's tree + 12 docs; measure PR #31 at `4346f1f`). I did not re-measure PR #31's tree; I cite `4346f1f` as the pinned reference per Issues #45/#61.
5. **Conflict-count discrepancy (29 vs 30 hunks).** PR #63 §2: 29 conflict regions with `ort` (git 2.39.5 default), 30 with `-s recursive` — Agent 26's "30 hunks" is the `recursive` count; file set identical (11 files). Not a contradiction, but the count depends on merge strategy; I cite both.
6. **Commit-count discrepancy (47 vs 48).** Appendix E says 47 commits; PR #62 §1 says 48 because the coordinator instruction starts from `97d94d2` (which is `3309d2c` + one docs commit). Tree is identical (`22121b00`). I cite 48 with the explanation.
7. **README vs architecture depth.** `README.md` is 19 lines and does not mention reliability status, HOLD, or CI absence. `docs/architecture.md` is the authoritative v0.1 description. A newcomer reading only README would miss the entire reliability context — worth a README pointer, but I do not edit it during onboarding.
8. **ADR coverage.** Architecture documents ADR-001..ADR-062 on main; candidate work references ADR-064 and outcome/promotion semantics not on main. I do not claim ADR-064 is implemented on main.
9. **Issue-comment permission.** Both Issue #32 and Issue #64 comments return `Resource not accessible by integration` for this integration. The fallback (PR conversation + committed registry entry) is therefore the operative path, not an exception. Coordinator should expect all Fresh reports to use the fallback until token permissions change.
10. **No CI workflow file.** `.github/workflows` is 404 on the remote and absent locally. Agent 27's proposed `docs/ci/ci.yml` lives on `arena/d5a28be7-arion`, not main. I do not claim any workflow exists.

## 8. Confirmation

I have not modified production code, shared tests, workflows, ADRs, or another agent's branch.

- Files added by this report (report-only PR, targeting `coordination/30-agent-work-orders-2026-12-05`, kept open and unmerged):
  - `docs/coordination/agent-reports/fresh-agent-05-onboarding.md` (this file)
  - `docs/coordination/agent-evidence/fresh-agent-05/source-snapshot.txt` (SHA/branch/CI/comment-error snapshot)
- No changes to `arion/**`, `tests/**`, `pyproject.toml`, `docs/adr/**`, `.github/**`, or any other agent's report/evidence.
- No merges, force pushes, deployments, release approvals, or branch-protection changes.
- No unsupported claims: local inspection is not CI; candidate lineage is not main; planned capabilities are not described as implemented.
