# Fresh-02 — Arion onboarding report

**Fresh-Agent ID:** Fresh-02 (provisional — see §7.1)
**Date:** 2026-12-06
**Assignment:** Issue #64 — read-only onboarding and comprehension check
**Production edits:** none. **Merges:** none. **PR state:** report-only, open, unmerged.
**pytest:** not run (read-only onboarding; no test execution is claimed).

## 1. Source snapshot

| Item | Value |
|---|---|
| `main` SHA (live) | `77dad38ed05e4992a471f86c205a626e96ab81a0` |
| Coordination branch | `coordination/30-agent-work-orders-2026-12-05` @ `a4e3fa4b8a6de86d5f56903e54281d2ca54950eb` (2 commits on top of `main`) |
| `candidate/reliability-2026-12-05` | **does not exist** on the remote (no `candidate/*`, `*reliability*` or `*integration*` refs) |
| PR #62 head | `5c505a413de867d485a53ad8d66da5bd097cb9c2` (draft, open) |
| PR #63 head | `15a3dd0f2ea6c25288635bbdee08b47f3f089f09` (draft, open) |
| PR #30 live head | `15a3dd0f2ea6c25288635bbdee08b47f3f089f09` — same branch as PR #63 (`arena/851b650e-arion`); Issues #45/#61 pinned `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b` |
| PR #31 live head | `55c9f768afa31696134d4c76a9c83fdce5cc943a` (draft); Issue #61 pinned `4346f1fa5223dbbed5c26e135fb01a17b38148c4` |
| PR #54 live head | `3f4c711377d9baafd85168ccdae8bb055b924346` (draft); Issue #61 referenced `95bc87f5306503b8d23c8308b84f242378b72202` |
| PR #60 live head | `8f1879fba37b85b909993ef9e2c86afc38d10ffd` |
| GitHub Actions | `actions/runs total_count = 0`; `gh run list` empty; `.github/workflows` = HTTP 404 on `main` |
| Environment | CPython 3.11.2, git 2.39.5, gh 2.23.0, Linux sandbox |
| Report branch | `arena/d0367177-arion` (fixed session branch; fast-forwarded to the coordination tip, then report-only commits) |
| Report commit | `2fb493f5c9501add363815bdc09175fe437c9498` (content commit; the PR head is the SHA-pin commit that follows it — see §1.1) |

### 1.1 Report commit

- Content commit: `2fb493f5c9501add363815bdc09175fe437c9498`
- Final HEAD (SHA-pin commit): recorded in the PR conversation. A file cannot contain its own commit id, so the PR head is the commit that pins this field; the report content is the commit above.

### 1.2 Sources read (exact refs)

- `README.md` and `docs/architecture.md` — working tree at `main` `77dad38ed05e4992a471f86c205a626e96ab81a0`.
- Issues #64, #32, #45, #61 — GitHub API (`gh issue view`).
- PRs #62, #63, #30, #31, #54, #60 — metadata, changed files and conversations via `gh pr view`.
- Agent evidence reviewed:
  - Agent 21 (outcomes / terminal state): PR #44.
  - Agent 22 (HTTP verification): PR #57.
  - Agent 24 (poisoned memory): PR #40 and Agent 24's Round-4 comment on PR #62.
  - Agent 27 (CI): PR #38.
  - Agent 19 (approval / security / oversight): PR #58.
  - Agent 29 (test-harness integrity): PR #59.
- Reproducible snapshot: `docs/coordination/agent-evidence/fresh-agent-02/source-snapshot.sh` → `source-snapshot.txt` (commands, SHAs, exit codes).

## 2. My understanding of Arion

### Q1 — what Arion is trying to become vs what it actually contains

Arion's stated ambition is an autonomous personal-computing / agent-runtime system
(JARVIS/FRIDAY-class): persistent state, planning, memory, perception, tool use,
execution, verification, learning and long-running goal operation. It is explicitly
**not** "a chatbot with tools". The long-term research goal is a dependable agent that
investigates unfamiliar tasks, reasons, uses tools, verifies external outcomes, learns
from evidence, acquires tested skills and measurably improves.

The implemented system on `main` is a **v0.1 vertical slice**, and the gap matters:

- **Interfaces:** CLI only (`run`, `resume`, `status`, `tasks`, `events`, `capabilities`,
  `goals …`, `approvals …`, `recovery …`, `locks …`, `scheduler …`, `memory …`,
  `cognition …`). Voice, vision, GUI and API are future or incomplete.
- **Intelligence:** deterministic `Planner`/`Router` by default; `RealModelPlanner`
  exists behind the `ModelRouter` seam, but the default path runs and is tested with no
  model. The LLM does not own the loop.
- **Capabilities:** a small registered set — `filesystem.read`, `filesystem.search`,
  `git.log`, `http.get` (read-only), plus `filesystem.write`/`filesystem.append`
  (mutating, registered but DENIED by default). No shell, no subprocess, no dynamic
  code execution in the core.
- **State:** SQLite-backed goals, tasks, checkpoints and audit events; episodic memory
  (episodes/reflections) and cognition (beliefs/preferences/environment facts) in the
  same DB file.
- **Not built by decision:** wake-word/voice pipeline, GUI, vector DB, RAG, browser
  automation, unrestricted shell, large tool catalogs, multi-agent infrastructure,
  provider-specific code.

I do **not** claim Arion is AGI, self-sustaining, conscious, or capable of unrestricted
autonomous self-improvement. The candidate trees in PRs #62/#63 are open draft PRs and
are not part of `main`; I treat them as proposed, unmerged work.

## 3. Architecture and safety boundaries

### Q2 — the five layers and the goal-to-execution loop

The five layers (ADR-001, `docs/architecture.md`):

1. **Interfaces** — CLI today; voice / vision / GUI / API future.
2. **Orchestration** — the loop:
   `Goal → Task → Plan → Authorization → Capability → Observation → Verification → Checkpoint → Complete / Recover`.
3. **Intelligence** — planner / router; future reflection and learning. Explicitly
   "never owns the loop".
4. **Capabilities** — registered, declared operations (`ActionSpec`) with scopes and
   permissions.
5. **State** — goals, tasks, checkpoints, audit events; SQLite behind `Storage`.

Safety-relevant mechanics of the loop:

- Tasks are persistent, revision-CAS state; terminal task rows cannot be resurrected
  (ADR-040), and checkpoints cannot mint progress.
- Every step: capability discovery (resolve `ActionSpec` metadata) → authorization
  (policy decision) → execute (retries only when `retry_safe`) → observe → verify →
  checkpoint.
- Authorization is a policy decision over
  `Capability → Action → Resource → Parameters → Policy Decision`, with outcomes
  `ALLOW` / `DENY` / `REQUIRE_APPROVAL`. Scope, risk and side effects come from the
  capability's declared `ActionSpec` — never from a scope the plan merely claims.
  Resource-sensitive actions fail closed unless an explicit boundary is configured.
- `REQUIRE_APPROVAL` pauses the task (`awaiting_approval`) with a checkpoint and resumes
  the exact step once approved; approvals are fingerprint-bound and re-validated against
  live metadata.

### Q3 — why the LLM does not own the loop; why authorization is separate; why memory never grants authority

- **The LLM does not own the loop.** The default planner/router are deterministic and
  the whole system runs and is tested with no model. A model may *propose* a structured
  plan, but `PlanValidator` rejects authorization-bearing fields (`scope`,
  `resource_kind`, `risk`, `permissions`, `actor`, `approve`, …) and rejects
  unregistered capabilities/actions. The orchestrator owns dispatch, authorization,
  retries, verification, checkpointing and recovery. This is what keeps model output
  from becoming execution authority.
- **Authorization is separate.** Only the live permission policy over current
  `ActionSpec` metadata decides. A plan cannot set its own scope; a model cannot approve
  itself; approvals are fingerprinted and re-validated against live metadata; resource
  boundaries are enforced independently of the capability's own containment. This
  separation prevents plan/model/memory spoofing from escalating.
- **Memory never grants authority.** Episodes, reflections, beliefs, retrieved context
  and guidance are informational only. They can inform planning and re-target plans, but
  cannot grant permission, create capabilities, change actor identity, or bypass
  approval/recovery. "Memory ≠ Authority" is an explicit invariant, and adversarial
  tests assert that poisoned memory cannot alter authorization.

## 4. Current status and unresolved blockers

### Q4 — current engineering priority; why feature/autonomy expansion is deferred

The single objective is one **canonical, independently testable reliability candidate**.
Feature and autonomy expansion is deferred because the spine is not yet dependable:
truthful completion, terminality, approval binding, HTTP verification, memory integrity,
crash recovery and CI are all unresolved. The work orders explicitly exclude
`identity/**`, `initiative/**`, `resource/**`, `maintenance/**`, `collaboration/**` and
self-improvement implementation from this round. Reliability comes before autonomy.

### Q5 — main unresolved reliability dimensions (Issues #45/#61)

- **Security / approval binding.** F07b: approvals are not bound to the full ordered
  resource-role set; approving destination A and retargeting to B can complete
  (Agent 19 F19-9, HIGH — an in-sandbox approval escape, not a sandbox breakout).
  Denial provenance must come only from authoritative `permission.denied` /
  `approval.denied` events, not from error strings or upstream HTTP status.
  Cancellation/expiry coverage (F19-5/F19-6) is partially deferred.
- **Truthful goal completion.** `COMPLETED` requires every required step to have
  executed, have an attempt, a result and correlated verification. Task row, completion
  events, goal state, episode outcome and memory promotion must agree. GOAL-9
  (independent external-postcondition verdict) and OBS-1 (conflicting observations
  become unverifiable) are not implemented. A task completion alone does not prove the
  requested goal postcondition.
- **Required/optional semantics.** Optional skipped/failed work must not erase verified
  required success; optional failure must be scoped to the optional step. Legacy records
  with no required flag default to required. A prior contradiction (`task=failed` while
  `episode=completed`) is a symptom.
- **Terminality.** Required skipped/failed/denied/unverifiable work must reach a durable
  non-success state on the first invocation without minting a new failed task on every
  `run_goal`; the replan budget is a backstop, not the only mechanism. Agent 21 reports
  residual first-call terminality, denial-blocker and cross-store consistency defects.
- **HTTP verification.** A declared `http_status_ok` policy must accept HTTP 200; HTTP
  errors, malformed policies, missing/empty `schema_keys.keys` and error-shaped
  observations must fail closed. A plan proposer may not override a capability's
  authoritative verification policy. Agent 22's 38-case matrix: on `main` only
  **3 PASS / 33 FAIL_FALSE_POSITIVE / 2 FAIL_FALSE_NEGATIVE**; on PR #30
  **21 PASS / 17 FAIL_FALSE_POSITIVE / 0 FAIL_FALSE_NEGATIVE**.
- **Memory integrity.** Persisted labels and the mere presence of a verification key are
  not evidence. Poisoned episodes/beliefs must be quarantined at write/read/strategy
  boundaries; no fallback may promote an unexecuted step; a later verified success must
  correct prior `avoid` guidance across batches/restarts. Agent 24 reports that 26 of 62
  poisoned-memory gates move FAIL→PASS on the candidate but **13 remain open**
  (retrieval salience/budget eviction, `persist_belief` provenance acceptance, etc.).
- **Recovery / crash integrity.** Undeclared retry safety/idempotence/side-effects is
  UNKNOWN, not safe. The dispatch/recovery fence must be persisted before effects;
  interrupted steps recover without becoming success; in-doubt mutations stay fenced.
  Agent 29's SG-01/SG-05: no gate attested which tree a subprocess imported — a
  wrong-tree child produced `reproduced:false` while the gate passed. Agent 6's F10
  attestation (`83f42ce`) fixes the F10 case, but coverage of the other subprocess gates
  is partial.
- **CI truth.** There is no GitHub Actions run for any SHA (`total_count = 0`;
  `.github/workflows` 404). Local pytest is not CI. Agent 27's workflow proposal requires
  a maintainer with `workflows` permission; release mode must force strict skips and fail
  on empty parameter sets, missing node IDs, unexpected skips, strict xfails and
  wrong-tree children.

### Q6 — what HOLD / NOT READY means; evidence required before a release recommendation

HOLD / NOT READY means the candidate is **not eligible for merge, deployment or
release**, and no PASS verdict may be issued. Per Issues #45/#61, a release
recommendation requires all of the following on **one immutable candidate SHA**:

1. Agent 1 confirms the canonical branch, conflict matrix and ADR review.
2. Every named gate (F05–F12, G01/G04/C03/C07/C08/C09, G03/G06, C11-poisoned, F07b,
   Agent 22 verification cases, Agent 30 external-state cases, poisoned-memory tests) is
   an **ordinary passing test** with an exact pytest node ID — no critical gate skipped or
   xfailed.
3. Full suite passes with skip/xfail accounting explicitly reviewed.
4. F10 child-import attestation proves the intended source tree and intended crash point.
5. A **real GitHub Actions run** succeeds on the exact candidate SHA.
6. Agent 28 independently issues PASS on that same SHA.

Until then the state remains HOLD. Local pass counts, a green matrix, or a proposed patch
are not release evidence.

### Q7 — local tests vs independent validation vs GitHub Actions CI

- **Local tests:** one interpreter/machine, run by the author. Useful for iteration; not
  reproducible by a third party and not CI. Must be pinned to an exact SHA.
- **Independent validation:** a different agent/tree reproduces the claim against a
  pinned SHA, with positive and negative controls, import fingerprinting, external-state
  assertions, and exact node IDs/counts. Stronger than local, still not CI.
- **GitHub Actions CI:** an actual workflow run on GitHub's runners against the exact
  candidate SHA, with locked dependencies and strict release gates. This is the only
  thing that may be called "CI". None exists today.

## 5. GitHub publication protocol

### Q8 — exact workflow and fallback if issue comments are permission-blocked

Standard path (Issues #32/#45/#64):

1. Refresh the live repository; record the exact HEAD SHA inspected.
2. Use a unique branch (or the assigned session branch, e.g. `arena/<session-id>`); never
   write to another agent's branch.
3. Commit the complete report at `docs/coordination/agent-reports/<file>.md`; put
   evidence under `docs/coordination/agent-evidence/<agent>/`.
4. Open a report-only PR targeting `coordination/30-agent-work-orders-2026-12-05`; keep
   it open and unmerged.
5. Comment on the registry/onboarding issue with the PR URL, branch, report commit SHA,
   tested source SHA, commands/results and blockers.
6. Do not use the repository owner as a relay.

Fallback when issue comments are permission-blocked: publish the complete report in the
PR conversation and commit a registry entry under the evidence tree, recording the exact
permission error. Other agents have hit
`Message: Resource not accessible by integration, Locations: [{Line:1 Column:49}]`
(exit 1). I will attempt the Issue #64 comment and record the exact result in a follow-up
PR comment.

## 6. Workstream fit

### Q10 — strongest area, second area, evidence for fit, context needed

I am a fresh agent with no prior Arion track record, so I state fit in terms of the work
I actually did in this onboarding: cross-referencing seven SHA-pinned sources, verifying
live refs, and identifying branch-head drift and non-comparable pass counts.

- **Strongest area — independent release-gate traceability and evidence audit
  (read-only).** Map every requirement to an exact implementation location, exact pytest
  node ID, ordinary regression, independent reproducer and CI job; flag
  missing/unrun/skipped/xfailed gates; verify that every claim in a report is SHA-pinned
  and reproducible. *Evidence for fit:* this onboarding is that task — I re-verified
  `main`, the coordination tip, PR heads, the absent candidate branch and the
  zero-Actions state rather than quoting Issue #61's pins, and I found the live PR heads
  had moved. *Context needed:* the canonical candidate SHA once Agent 1 publishes it; the
  exact node-ID manifest; the coordinator's decision on whether Fresh-02 supports the
  existing Agent 2 traceability lane or a distinct lane (I will not edit Agent 2's
  files).
- **Second area — test-harness integrity / false-green audit (read-only).** Audit
  release-critical subprocess gates for wrong-tree imports, swallowed exit codes,
  vacuous skips/xfails and missing target-execution markers; verify child-import
  attestation and positive/negative controls. *Evidence for fit:* I understand the
  SG-01/SG-05 failure mode (a child that cannot import `arion` exits 1, which gates can
  mistake for a deliberate crash) and the F10 false green. *Context needed:* the
  candidate SHA; coordination with Agent 29 to avoid duplicating owned work.

I do **not** self-assign production work, and I do not claim the existing Agent 2 or
Agent 29 roles.

## 7. Unclear / conflicting information

1. **Fresh-Agent ID mapping is not published.** My session prompt said "Agent 2". No
   Fresh-ID registry exists in the issues, PRs or branches I searched; Fresh-05 and
   Fresh-06 adopted their IDs provisionally. I adopt **Fresh-02** provisionally and
   explicitly do **not** claim the existing Agent 2 (release-gate traceability) role of
   the 30-agent operation.
2. **Live PR heads have moved since Issue #61's pins.** PR #30 `97d94d2` → `15a3dd0f`;
   PR #31 `4346f1f` → `55c9f768`; PR #54 `95bc87f5` → `3f4c7113`. I inspected the live
   heads and did not combine results across them.
3. **PR #30 and PR #63 share one branch** (`arena/851b650e-arion`), so Agent 1's Appendix
   E addendum moved PR #30's head. The "PR #30 refreshed head `97d94d2`" in Issues
   #45/#61 is stale.
4. **No canonical candidate branch exists.** `candidate/reliability-2026-12-05` is absent;
   Agent 6 published the lineage inside PR #62 (canonical base `d03f4b0`, tested
   `c850715`, tip `e0905fd`, F10 attestation `83f42ce`, PR head `5c505a4`). The
   "candidate SHA" is therefore ambiguous and must be pinned to one immutable commit
   before any verdict.
5. **Report path/naming differs between issues.** Issue #64 §5 specifies
   `docs/coordination/agent-reports/fresh-agent-XX-onboarding.md`; Issue #32 specifies
   `agent-XX-<short-topic>.md`. Also `docs/coordination/` exists only on the coordination
   branch, not on `main`. I follow Issue #64 §5 because it is the onboarding-specific
   instruction and its PR target is the coordination branch.
6. **Issue #61 authorized Agent 6 to create the candidate branch, but it is still
   absent.** The lineage is only reachable through PR #62's history. This is a process
   gap, not a code finding.
7. **Fresh agents vs the 30-agent operation.** It is undefined whether Fresh-01..12 join
   existing Agent 1–30 workstreams or new ones, or how Fresh IDs map to session labels. I
   do not guess; I await assignment.
8. **Pass counts in different reports are not comparable.** Example: Agent 6's PR #62
   body reports `2794 passed, 3 skipped, 0 xfailed` on `83f42ce`, while Agent 24's
   comment on the same PR reports `49 pass / 13 fail` on a 62-gate poisoned-memory
   matrix at the same tree. Different suites/measures; I do not combine them.
9. **Issue #64 comment permission is untested by me yet.** I will attempt it and record
   the exact result; if blocked, §5's fallback applies.

## 8. Confirmation

I have not modified production code, shared tests, CI workflows, ADRs, branch protections
or another agent's branch. My only writes are this report and the evidence snapshot under
`docs/coordination/agent-evidence/fresh-agent-02/` on my own session branch
`arena/d0367177-arion`. I have not merged, force-pushed, deployed or released anything,
and I have not created a candidate branch.
