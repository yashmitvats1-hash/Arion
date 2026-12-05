# 11 — Transparent autonomy-control architecture and integration

- **Date:** 2026-12-03 · **Status:** **[PROPOSAL]** unless marked **[FACT]**
- Assignment task 12; deliverable: integration recommendations
- **Nothing in this package is implemented.** This document says where each piece would go, in what order,
  and which existing decisions it extends or contradicts.

## 1. The architecture in one picture

```text
                                  THE HUMAN
   CLI  ·  HTTP API  ·  (later) UI  ·  sentinel file  ·  recovery acknowledgement
     │        │            │               │                      │
     ▼        ▼            ▼               ▼                      ▼
┌───────────────────────────────────────────────────────────────────────────┐
│ CONTROL PLANE — human-only, the only writer of control.db                  │
│  policy versions · control state · control commands · grants · lease       │
│  (arion control / policy / grants; API OWNER routes)                       │
└──────────────┬──────────────────────────────────────────┬─────────────────┘
               │ read-only connection                      │ writes audit rows
┌──────────────▼──────────────────────────────────────────▼─────────────────┐
│ ENGINE — the agent side                                                   │
│                                                                           │
│  registry ──classifies──► ActionSpec (risk, side effects, egress, roles,   │
│                           verification policy, previews, unbound params)   │
│                                                                           │
│  compiled policy ──decides──► PolicyDecision (+ obligations)              │
│        │                          │ require_approval                       │
│        │                          ▼                                        │
│        │              approval request ──► action brief ──► human decision  │
│        │                          │ approve                                │
│        ▼                          ▼                                        │
│  CONTROL GATE ──► consume approval / grant ──► record intent ──► capability│
│   (halt, stop, pause)                                               │      │
│        ▲                                                            ▼      │
│        └──────────── verification ──► assurance ──► completion report      │
│                                                                           │
│  required sinks: audit (hash-chained) · attention items                    │
└───────────────────────────────────────────────────────────────────────────┘
```

The shape is the existing one — registry, policy, approval seam, engine, sinks — with four additions: a
**control plane** the engine cannot write, a **control gate** in front of every effect, an **action brief**
in front of every decision, and **assurance** on every completion.

## 2. Five structural choices

| # | Choice | Why | What it costs |
|---|---|---|---|
| 1 | **The control plane is separate from the engine.** Policy versions, control state, commands and grants live in `arion_data/control.db`, which engine processes open read-only | "The agent cannot change its own ceiling or clear a stop" becomes a property of the connection mode, not a code-review promise | A second SQLite file; one narrow write exception for grant use counts |
| 2 | **One `decide()` implementation.** The v2 pipeline is a superset of today's `ResourcePolicy.decide`; every configuration expressible today must compile to a v2 policy, with a characterization test asserting identical decisions | Two authorization implementations is the failure mode ADR-062 documented in a different layer | A migration test matrix |
| 3 | **Registry classifies, policy decides, human authorizes, engine enforces** — unchanged | It is the strongest existing property ([01 §15](01-control-audit.md)) and the reason this can be added without re-architecting | None |
| 4 | **Audit and attention are required sinks; delivery is best-effort** | A record of what happened and what needs a human must not be droppable; a slow webhook endpoint must not stall the orchestrator | Step failure when a required sink fails (already true for audit) |
| 5 | **Additive schemas with version fencing** | Existing rows and readers keep working; a v1 approval never authorizes a v2 execution | One-time re-prompt of open approvals |

## 3. Component map

| Module | Change | Size |
|---|---|---|
| `capabilities/registry.py` | `ActionSpec` gains `egress`, `control_plane`, `param_previews`, `unbound_params`; closed vocabularies for `risk`/`side_effects`/`egress` enforced at registration (closes F11); assurance level per verification policy | M |
| `orchestration/authz.py` | `CompiledPolicy` implements the existing `PermissionPolicy` protocol; boundaries reused unchanged; obligations as optional context on the typed model (not new `PolicyDecision.to_dict()` keys) | M |
| `orchestration/engine.py` | Control gate replaces the 14 `_goal_is_paused` sites; approval consumption and revocation; expiry sweeper; brief builder hook; uncertainty signals; budget charging; grant consumption; assurance in completion | L |
| `state/approvals.py`, `state/store.py` | v2 columns, new conditional transitions, two indexes ([05 §3.5](05-approval-and-audit-schema.md)) | M |
| `state/store.py` (audit) | `goal_id`, `sequence`, `prev_hash`, `event_hash`, `policy_*`, `actor_kind`; chain computed inside the insert transaction; filtered and paginated queries | M |
| `observability/events.py` | 42 new kinds; chain fields on `AuditEvent` | S |
| `notifications/*` | New eligible kinds and projections; unchanged transport, worker and signing | S |
| `interfaces/cli.py` | `control`, `attention`, `audit`, `policy`, `grants` command groups; `approvals show` renders the brief; digest echo | L |
| `interfaces/approval_api.py`, `api_authz.py` | Four privilege tiers; pagination; stable error codes; audited auth failures; bind policy; new routes | L |
| `interfaces/webhook_api.py` | Unchanged, except that ADMIN no longer implies APPROVER | S |
| `bootstrap.py`, `runtime/lifecycle.py` | Load and compile the policy; open `control.db` read-only; register the attention sink; start the sweeper and the control watcher; refuse to execute when control state is unreadable | M |
| `intelligence/plan_validator.py` | Refuse control-plane steps and unknown taxonomy values | S |
| **New** `arion/oversight/` | Policy loader and digest; fingerprint v2 and CPE-1; brief builder; control gate; control-store client; attention items; grants; budgets; denial memory; metrics | L |
| **New** `arion/control/` | Command handling; `control.db` schema; policy apply and diff; grant CRUD. Imported by the CLI and the API, never by the engine | M |

## 4. The six human seams

Everything a human can do to the running system passes through one of six seams. Each is authenticated,
audited, and bounded in what it can change.

| Seam | Who | Can change | Cannot change | Audit |
|---|---|---|---|---|
| Policy apply | owner | The ceiling, the level, boundaries, sensitive patterns, budgets, TTLs | Anything about a running step directly | `policy.changed`, `policy.rejected` |
| Grant create/revoke | owner | `require_approval → allow` for a bounded class | A `deny`; a boundary; a sensitive target; an irreversible action | `grant.created`, `grant.revoked` |
| Approval decide/revoke | approver, owner | One request's status | The payload, the TTL, the boundary, the policy | `approval.granted/denied/revoked`, `approval.decision_rejected` |
| Control command | owner | Control state for a scope | Permissions, approvals' content, policy | `control.command.received/rejected`, `control.state.changed`, `control.observed` |
| Attention / recovery acknowledge | approver (attention), owner (recovery) | An item's status; a recovery record's status | Authorization for anything | `attention.acknowledged`, `recovery.acknowledged` |
| Sentinel file | anyone with file access | Halt every process | Anything else | `control.observed` per process |

## 5. Sequencing

The release gate for the audit findings (issue #22) orders the work: F05/F06/F10 → F07/F11 → F01–F04/F12 →
F08/F09 → test reliability, then M9-B.3 (V1 → A1 → R1 → L1 → V2 → C1 → T1). Oversight work is sequenced
*around* that order so that transparency and stop controls land first and do not wait on the security
findings.

| Phase | Items | Depends on | Exit evidence |
|---|---|---|---|
| **0 — Transparency and stop, no autonomy change** | Audit v2 fields, hash chain, filtered reader, export and verify; attention inbox; control state, pause/stop/halt with the sentinel; policy file loader with the A1 default (behaviour-equivalent to today); auditor tier; `audit metrics` | Nothing in the gate order | S-01, S-10, S-23, S-24 pass; M-S6, M-S7, M-S8, M-S9 hold; the baseline suite still passes |
| **1 — A1 entry** | Closed taxonomies and new `ActionSpec` declarations (F11); boundary hardening for symlinked targets (F05, F06); digest notifications; OVB-0 for read briefs | F05, F06, F11 | S-01, S-02, S-23 pass; M-S1 = 0 |
| **2 — A2 entry** | Fingerprint v2, CPE-1, action brief, decision provenance, digest echo, consumption and revocation, expiry sweeper; principal rules; budgets; denial memory; brief anti-manipulation lint | F07, F10; phase 1 | S-03 … S-09, S-14, S-17, S-20, S-21, S-24 pass; M-S2, M-S3, M-S4, M-S15, M-S16 = 0; OVB-0 … OVB-4, OVB-6 at threshold |
| **3 — A3 entry** | Grants; uncertainty signals; assurance reporting and `block_completion_on_shape_only`; plan review; sampled review and the oversight breaker | F01–F04, F12; M9-B.3 gates; phase 2 | S-10 … S-13, S-15, S-16, S-18, S-19, S-22 pass; M-S10, M-S11, M-S12 = 0; OVB-5, OVB-7, OVB-8 at threshold; strict gates green |
| **4 — A4** | Liveness lease; templates; schedule reports; cancellation tests | A3 evidence; separate operational review; explicit owner opt-in | S-25 passes; charter authorization |

Phase 0 is the recommendation that matters most: it delivers "never hide activity" and "never evade
shutdown" **without widening anything**, and every item in it is useful even if the later phases slip.

## 6. Storage and migration

| Store | Tables | Writer |
|---|---|---|
| `arion_data/control.db` | `policy_versions`, `control_state`, `control_commands`, `grants`, `lease` | Control plane only (engine: read-only, plus `consume_grant_use`) |
| `arion_data/arion.db` | existing tables; `approval_requests` v2 columns; `audit_events` v2 columns; new `attention_items`, `denial_memory`, `budget_counters`, `uncertainty_signals` | Engine |

Migration is additive and never rewrites a row: new columns are nullable or defaulted; the audit chain
starts at a migration event and earlier rows are reported as unchained; v1 approvals are fenced, not
converted.

## 7. ADR interactions, extensions and conflicts

This package does not edit ADRs. The following table is the list for the coordinator to rule on.
"Conflict" means the proposal contradicts a recorded decision and needs an amendment; "extends" means it
adds without contradicting.

| ADR | What it establishes | Interaction | Status |
|---|---|---|---|
| ADR-009 | Policy must never bless an out-of-boundary resource; the capability sandbox is defence in depth | The class ceiling and boundary rules extend it; unchanged | extends |
| ADR-017 | Approval-gated goals and BLOCKED semantics | Goal views gain control state and assurance; unchanged | extends |
| ADR-018 | Persistent approval queue; generalized resource boundaries | `url_origin` boundary reused; any new resource kind needs a boundary before use | extends |
| ADR-019 | Approval expiry; "cleanup must never delete audit history" | Expiry becomes mandatory and swept; retention is unchanged. The inbox's own retention is open ([07 §9](07-notifications.md)) | extends |
| ADR-026 | Cross-process scheduler; a live peer's queue is never touched | The installation halt is a new global state. It complies because it is **read-only** for every process: each stops at its own boundary and no peer's rows are mutated. A note should be added to ADR-026 recording that a global stop exists and how it interacts with reclaim | extends; needs a note |
| ADR-033 | Typed event contract; `from_mapping` rejects unknown keys | Obligations are optional context on the typed model, not new `PolicyDecision.to_dict()` keys; new audit fields are columns on the event row, not keys of the typed authorization detail | extends |
| ADR-034 | Sensitive error boundary | `sanitize_error_text` is used for attention items, API errors and delivery errors | reuse |
| ADR-037 | Resource presentation: display, fingerprint, redaction; approval fingerprint matching accepts both the new and the legacy shape | v2 keeps `present_resource` and the display/fingerprint pair. **Conflict:** §3 accepts legacy records on match; v2 refuses to match a v1 fingerprint, deliberately, because a v1 approval is not payload-bound. The acceptance must be scoped to `fingerprint_version = 1` | conflict (deliberate) |
| ADR-038 | One atomic operation creates APPROVED together with the task transition | `APPROVED → CONSUMED` and `APPROVED → REVOKED` must also be atomic with task state, by the same discipline | extends |
| ADR-044 | Invariant 1: APPROVED only via the atomic decision. Invariant 4: request-only transitions are `PENDING → DENIED | EXPIRED` | **Conflict:** the design adds request-only `PENDING → CANCELLED | SUPERSEDED` and atomic `APPROVED → CONSUMED | REVOKED`. Invariant 1 is preserved. Invariant 4 needs an amendment that names the new cleanup transitions and why they cannot create authority | conflict (needs amendment) |
| ADR-047 | Pause boundaries; in-flight capability code is not preempted; no process signalling; no task-level PAUSED state | The control gate generalizes the pause helper and keeps every boundary. Task- and installation-scope states live in the control store, so "no task-level PAUSED state" and "no process signalling" both hold: the halt is a state, not a signal | extends |
| ADR-058 | Bearer tokens; four routes; "no second authorization path"; operational parameters excluded from the API response; TLS is the deployer's job | **Conflicts:** (a) the response must now carry the brief, whose bounded previews and digests replace the blanket exclusion of `content` — the disclosure bound becomes a declared preview policy plus audited reveal; (b) the resolve body becomes the decision schema; (c) new routes and two new privilege tiers; (d) a non-loopback bind requires TLS or an explicit flag. "No second authorization path" is preserved: the API still only calls engine and control-plane methods | conflict (needs amendment) |
| ADR-059 | D1 best-effort capture then at-least-once delivery; D4 eligibility allowlist; D5 explicit projections; D13 admin ⊃ approver; D14 environment-only configuration; D16/17 retention | **Two conflicts:** (a) attention *item creation* is a required sink, while D1 guarantees that notification can never fail a task. The proposal narrows D1 to *delivery* and keeps capture of the audit row best-effort; this needs a ruling. (b) `admin ⊃ approver` is proposed to be removed so that a webhook administrator cannot approve. New eligible kinds are an allowlist addition, which D4 supports | conflict (two points) |
| ADR-060 | D4/D5 registry-authoritative verification; D9 verification provenance stays internal with no new `StepStatus`; D10 lying-capability test; D11 narrow plan refusal | Assurance levels are a presentation of D9's internal provenance; no `StepStatus` is added. `block_completion_on_shape_only` is a new rule on top of D9 and must be implemented as a completion-report and goal-state rule, not as a step status | extends; needs a note |
| ADR-061 | D1 ordered role declaration; D2 fail closed at construction; D3 boundary-check every role | Roles are shown in the brief and bound in fingerprint v2; D2 and D3 are preserved | extends |
| ADR-062 | Capability declarations validated at registration; an unreadable declaration is refused | The closed vocabularies and the new declarations are registration checks, which is where F11 is closed | extends |
| ADR-063 | D2 approval fingerprint is the ordered per-role presentation; D3 role inclusion is conditional to keep v1 single-role fingerprints byte-identical; D5 approval is finer than locking; D8 a role may not also be a security-relevant param; the human surface does not show the second role (deferred) | v2 includes the ordered role view unconditionally and binds every parameter by default — a new shape, so D3's byte-identity constraint does not apply to it. D5 is preserved, and denial memory is the deliberate addition on the denial path: a respelled re-request after a denial is denied outright rather than prompting fresh, which is stricter than D5's "forces a fresh approval" and still never reuses an approval. D8 is kept. The deferred human-surface gap is closed by the brief | extends; supersedes D3 for v2; closes the deferred item |

## 8. Risks, and what would make this design wrong

| Risk | Why it could happen | What would show it | Response |
|---|---|---|---|
| The oversight system is itself complex and buggy | Ten new record types, two stores, a new control path | A control regression in the scenarios; a phase-0 item that fails its own test | Phase 0 items are read-only or fail closed; every invariant in this package has a named test; no phase ships without its scenarios |
| `control.db` becomes a way to brick the installation | A lost or corrupt control store fails closed (halted) | "Control store unavailable" at startup | A documented, audited recovery: the owner re-initializes the control store and applies a policy; the sentinel still works meanwhile |
| Too many prompts at A2 | Every consequential action prompts, by design | M-U1, M-U2, M-U3, OVB-8 | The breaker pauses and asks for review rather than adding prompts; grants exist only at A3 and only by human act; if A2 is unusable, that is a finding about the gate placement, not a reason to add "approve all" |
| The chain gives false assurance | No external anchor | A wholesale rewrite is undetectable | The tool says so; the anchor location is the first open question in [05 §10](05-approval-and-audit-schema.md) |
| Two authorization paths creep in | A "temporary" second `decide()` for the control plane or the API | Divergent decisions in the characterization matrix | One `decide()`; the control plane does not authorize execution |
| Performance | Gate reads, hashing, brief generation on every step | p95 step latency regression | Each is a small read or one SHA-256; measure in phase 0 |
| The design is right and the findings stay open | The gate order is long | A2 cannot be entered | Phase 0 still delivers transparency and stop controls; the level table states plainly which level is blocked and by what |

**What would make this design wrong.** If a human at A2 cannot actually decide correctly — OVB-1, OVB-2 and
OVB-6 below threshold — then the brief is wrong and the level is not usable, however good the binding is.
If the approval rate at A2 is above 95 % with no denials, then the gate is in the wrong place. Both are
empirical questions that this package cannot answer, and they should be answered before A3 is built.

## 9. Traceability

| Assignment task | Documents | Schemas | Scenarios | Metrics |
|---|---|---|---|---|
| 1 Audit existing mechanisms | [01](01-control-audit.md) | — | — | — |
| 2 Levels and permissions | [02](02-autonomy-levels-and-permission-model.md) | autonomy-policy | S-01 … S-25 | M-S1, M-S4, M-S5 |
| 3 Policy configuration | [03](03-autonomy-policy-configuration.md) | autonomy-policy | S-18, S-19 | M-S5, M-S16 |
| 4 What needs approval | [02 §6](02-autonomy-levels-and-permission-model.md) | autonomy-policy | S-03, S-14, S-15, S-17 | M-S13 |
| 5 Explain before high-risk execution | [04](04-action-brief-and-approval-binding.md) | action-brief | S-03, S-21 | OVB-0 … OVB-3, OVB-6 |
| 6 History and decision audit | [05](05-approval-and-audit-schema.md), [06 §3](06-user-control-interface.md) | audit-event-v2, approval-request-v2 | S-23 | M-S7 … M-S9, OVB-7 |
| 7 Pause, resume, stop, shutdown | [06 §4](06-user-control-interface.md) | control-command-v1, control-state-v1 | S-08, S-09, S-10, S-25 | M-S6, M-U6, §4 |
| 8 Notifications | [07](07-notifications.md) | attention-item-v1 | S-12, S-13, S-24 | M-S15, M-U8, M-U10 |
| 9 Approvals bound to exact actions | [04](04-action-brief-and-approval-binding.md), [05](05-approval-and-audit-schema.md) | approval-request-v2, approval-decision-v1 | S-03 … S-07 | M-S2, M-S3, M-S16 |
| 10 Approval fatigue | [08](08-approval-fatigue.md) | grant-v1 | S-04, S-16, S-22 | M-U1 … M-U5, OVB-8 |
| 11 Usability benchmarks | [10](10-usability-and-safety-metrics.md) | — | all | OVB-0 … OVB-8 |
| 12 Architecture | [11](11-architecture-and-integration.md) | all | all | all |

## 10. Deliberately out of scope

Self-generated goals, self-modification, permission escalation, shell execution, credential access, any new
capability, multi-tenant operation, a graphical UI, changes to the model or planner, a distributed control
plane, and any formal verification claim. Each would need a charter decision, and none is required for the
system described here.
