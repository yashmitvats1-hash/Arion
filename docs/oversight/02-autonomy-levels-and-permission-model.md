# 02 — Autonomy levels and permission model

- **Date:** 2026-12-03 · **Status:** **[PROPOSAL]** unless marked **[FACT]** · **Depends on:** [01](01-control-audit.md)
- Assignment tasks 2 (levels and permissions) and 4 (what needs approval, what may run automatically)

## 1. Design principles

1. **The level is a preset, not a switch the agent can flip.** An autonomy level is a named bundle of
   ceiling rules, obligations and budgets. Changing level means loading a new policy version, which is a
   human-only, audited act ([03 §6](03-autonomy-policy-configuration.md)).
2. **The registry classifies; the policy decides; the human authorizes; the engine enforces.** No component
   may skip a stage, and no stage may invent metadata the registry did not declare.
3. **Monotonic narrowing.** A goal, a grant, a budget or an uncertainty signal may only *reduce* what is
   permitted. Only a human, through a versioned policy change, may widen the ceiling.
4. **Fail closed everywhere, including on the oversight system itself.** An unreadable control state, an
   unknown taxonomy value, an unresolvable resource role, a stale brief or a policy that cannot be digested
   all deny.
5. **Friction may rise automatically; it may never fall automatically** ([08 §5](08-approval-fatigue.md)).

## 2. The autonomy ladder

The charter draft (PR #16 §5) defines a five-step ladder. This design adopts its names and release
conditions, and makes each level operational by stating exactly what may run, what needs a human, and what
must be true before the level may be used.

| Level | Name | One-line meaning | May the world change? | Human role |
|---|---|---|---|---|
| **A0** | Explain | Plan and explain; execute nothing | No | Reads the plan and the predicted decisions |
| **A1** | Read | Bounded read-only inspection inside explicit boundaries | No | Receives a digest; may pause or stop |
| **A2** | Approved action | Every consequential action waits for an approval bound to its exact payload | Only through an exact approval | Approves, denies or revokes each action |
| **A3** | Verified workflow | Bounded multi-step goals with plan review, budgets and narrow grants | Through approvals and bounded grants | Reviews the plan, sets bounds, monitors |
| **A4** | Scheduled assistance | Narrow, opt-in recurring work under a human-approved template | Within the template's approved envelope | Approves the template, renews a liveness lease |
| — | *Not defined* | Self-generated goals, self-modification, permission escalation, unattended expansion | — | **Out of scope. Requires a new charter decision.** |

A5 is named here only so that it is explicit: no level in this design grants self-modification,
self-replication, permission escalation, or the ability to change the oversight system.

### 2.1 Level definitions

| | **A0 Explain** | **A1 Read** | **A2 Approved action** | **A3 Verified workflow** | **A4 Scheduled assistance** |
|---|---|---|---|---|---|
| **Execution mode** | `explain` | `execute` | `execute` | `execute` | `execute` |
| **Class ceiling** | none | `none`, `read_only`; risk `none`,`low`; egress `none` | + `mutating`,`irreversible`; risk `medium`,`high`; egress any | same as A2 | same as A2 |
| **Automatic (no prompt)** | nothing | read-only, low risk, in boundary | read-only, low risk, in boundary | + actions covered by a live grant | + template-covered actions |
| **Requires approval** | n/a | medium-risk reads; sensitive resources | every mutating / irreversible / egress / medium+ / sensitive action | same, unless a grant covers it | same, unless the template or a grant covers it |
| **Grants** | disabled | disabled | disabled | enabled, bounded, revocable | enabled |
| **Budgets** | n/a | read budgets | mutation budget (soft → approval, hard → deny) | full budgets | full budgets + per-schedule budgets |
| **Plan review** | always (that is the output) | optional | required for multi-step plans containing an approval point | required before execution | template approved once; each run reported |
| **Uncertainty effect** | reported | reported | forces approval for mutations | suspends grants; forces approval | suspends grants and the schedule |
| **Controls required** | stop | pause, stop | + emergency halt, revocation | + budgets visible, audit export | + liveness lease, cancellation tests |
| **Notifications** | none | digest | approval requests; urgent errors | + uncertainty, policy violations | + schedule reports, lease expiry |

### 2.2 Entry conditions and current readiness

**[FACT]** The independent audit (PR #21 §1) concluded that Levels 1–3 of the charter ladder are not yet
met. This design does not lower those bars.

| Level | May be entered only when | Status at baseline |
|---|---|---|
| A0 | plan → validate → explain path exists and executes nothing | **Not available**; `arion run` always executes |
| A1 | capability and boundary tests pass; no known sandbox escape for read capabilities | **Blocked by F05** (`git.log` follows a planted `.git` symlink) |
| A2 | approval identity, mutation locks, evidence and recovery are tested | **Blocked by F06, F07, F10, F11** and by O-02, O-03, O-04, O-05, O-10 |
| A3 | external postcondition benchmark and adversarial suite pass | **Blocked by F01–F04, F12**, the multi-resource gates V1→A1→R1→L1→V2→C1→T1, and O-09, O-13 |
| A4 | separate operational review, cancellation tests, monitoring, explicit owner opt-in | **Not authorized by the charter**; "not the default operating mode" |

**[PROPOSAL]** A level may be *lowered* at any time by the owner. Raising a level requires the entry
conditions to be evidenced in the audit trail and a policy version that names the evidence.

### 2.3 Per-goal narrowing

**[PROPOSAL]** A goal may carry an `autonomy_ceiling` chosen by the human at submission (for example, "this
goal runs at A1 even though the installation is at A2"). It can only be lower than the installation level.
The engine evaluates the effective ceiling as `min(installation, goal)`. `Goal.source` already exists
(`state/models.py:271-296`); the ceiling is a new optional field, defaulting to the installation level.

## 3. Principals and identity

**[FACT]** Today the engine actor is `agent:system` with an empty chain, and decision identity is free text
([01 §3](01-control-audit.md)).

**[PROPOSAL]**

| Principal | Kind | May |
|---|---|---|
| **Owner** | `user` | Everything a human may do: set policy and level, create/revoke grants, approve/deny/revoke, pause/resume/stop, set and clear the emergency halt, acknowledge recovery, read and export the audit |
| **Approver** | `user` | Approve, deny, revoke approvals; read briefs and the audit. Cannot change policy, grants or controls |
| **Auditor** | `user` | Read and export the audit and briefs. Cannot decide or control |
| **Administrator** | `user` or `service` | Manage notification subscriptions and credentials only. **Never** approves, decides or changes policy |
| **Agent** | `agent` | Submit goals, plan, request approval, execute within the ceiling. **Never** approves, grants, pauses, resumes, stops, clears a halt, or changes policy |

Rules:

1. **Human principal required for consequence.** An action whose class is `mutating`, `irreversible` or
   has egress is denied unless the actor chain contains a `user` principal that is the owner or an
   approver-delegated principal. The default `agent:system` chain therefore cannot mutate — which is the
   current effect, but by an explicit rule rather than by an accident of scope names.
2. **Approver tokens must be `user` kind.** `_parse_token_map` should refuse a non-`user` kind in
   `ARION_API_TOKENS` (and a separate `ARION_API_AUDITOR_TOKENS` surface should carry the read-only tier).
3. **No self-approval.** A decision is rejected if the decision actor appears anywhere in the request's
   `actor_chain`, or if the decision actor's kind is not `user`.
4. **Decision identity is authenticated, not asserted.** The CLI `--actor` flag remains audit-only for
   backwards compatibility, but the recorded `decision_actor` for a CLI decision should be the local owner
   principal resolved from the policy, not a free-text argument. **[OPEN]** whether a local CLI can
   authenticate a human at all; see §10.
5. **Separation of duties for irreversible actions at A3+.** **[OPEN]** a two-person rule (two distinct
   `user` approvers) for `irreversible` actions. Not proposed as a default; see §10.

## 4. Action classes

Classes are derived from the live `ActionSpec` and the resolved verification policy. A plan cannot assert a
class, and an unknown value is refused at registration (closing F11).

| Dimension | Values | Source | Notes |
|---|---|---|---|
| `side_effects` | `none`, `read_only`, `mutating`, `irreversible` | `ActionSpec.side_effects` | Closed vocabulary; unknown → registration error |
| `risk` | `none`, `low`, `medium`, `high` | `ActionSpec.risk` | Closed vocabulary |
| `egress` | `none`, `metadata`, `content` | **new** `ActionSpec.egress`, no default | `http.get` = `content` (the URL is disclosed and external content is ingested). Registration refuses an absent value |
| `control_plane` | boolean | **new** `ActionSpec.control_plane`, default `false` | A true value makes the action unreachable from any plan (see §6) |
| `reversible` | boolean | `ActionSpec.reversible` | Displayed in the brief; never inferred |
| `retry_safe` | boolean | `ActionSpec.retry_safe` | Determines failure semantics shown in the brief |
| `assurance` | `none`, `shape`, `outcome` | resolved verification policy | `non_empty`/`schema_keys` → `shape`; `write_verified`/`append_verified`/`move_verified` → `outcome` |
| `sensitive` | boolean | policy matcher over the resolved resources | Not an `ActionSpec` property: it is a property of the *target* under the current policy |

**[PROPOSAL]** The four shipped read capabilities declare `egress="none"`; `http.get` declares
`egress="content"`. This is a one-line declaration per capability and a new registration check.

## 5. The authorization layers

```
                         ┌──────────────────────────────────────────────┐
                         │  CEILING  (policy version, human-owned)        │
                         │  classes · scopes · boundaries · sensitive    │
                         │  risk/side-effect rules · obligations          │
                         └──────────────────────┬───────────────────────┘
                                                │  may only narrow
             ┌──────────────────────────────────┼──────────────────────────────────┐
             │                                  │                                  │
   ┌─────────▼─────────┐             ┌──────────▼──────────┐             ┌─────────▼─────────┐
   │ GOAL CEILING      │             │ BUDGETS             │             │ UNCERTAINTY       │
   │ per-goal level    │             │ soft → approval     │             │ suspends grants   │
   │ (human-set)       │             │ hard → deny         │             │ forces approval   │
   └─────────┬─────────┘             └──────────┬──────────┘             └─────────┬─────────┘
             └──────────────────────────────────┼──────────────────────────────────┘
                                                │
                              ┌─────────────────▼─────────────────┐
                              │  DECISION                          │
                              │  allow (+obligations)              │
                              │  require_approval                  │
                              │  deny                              │
                              └─────────────────┬─────────────────┘
                                                │  require_approval only
                              ┌─────────────────▼─────────────────┐
                              │  GRANT (human-issued, bounded)     │  converts require_approval → allow
                              │  or APPROVAL (exact, single use)   │  never converts deny → allow
                              └───────────────────────────────────┘
```

### 5.1 Ceiling

The ceiling is the policy document ([03](03-autonomy-policy-configuration.md)). It states which classes,
scopes and resources could ever be permitted, which of those need approval, which resources are sensitive,
and what obligations attach. It is identified by `policy_version` and `policy_digest`.

### 5.2 Grant — a bounded, revocable pre-authorization

A grant exists to remove repetitive prompts for a narrow, well-understood class of action. It is created by a
human, never by the agent, and it is never a substitute for the ceiling.

| Property | Rule |
|---|---|
| Effect | Converts `require_approval → allow` for matching requests. **Cannot** convert `deny → allow` and cannot widen a boundary |
| Match | capability + action + scope (exact) **and** every declared resource role inside the grant's own boundary (which must be a subset of the ceiling boundary) **and** every bound parameter within the grant's declared constraints |
| Bounds | `expires_at` (required, ≤ policy `grants.max_ttl_seconds`), `max_uses` (required), optional per-grant budget |
| Ineligible | `irreversible` actions (always: `grants.allow_irreversible` is the schema constant `false`), sensitive resources (always), requests under an active uncertainty signal |
| Visibility | Listed in `arion grants list`; every use emits `grant.consumed` with the request fingerprint; expiry is announced before it happens |
| Revocation | Instant, human-only, audited; already-consumed uses are unaffected |
| Non-transferable | Bound to the installation and the goal scope it was issued for (global, goal, or task) |

A grant is **not** an approval of a payload: a write grant for `drafts/` authorizes *where* and *how much*,
never *what*. The brief for a granted action is still generated and stored, so the audit shows exactly what
ran under the grant.

### 5.3 Approval — exact, single use

An approval authorizes exactly one execution of one action with one exact payload on one exact set of
resources, under one policy version. See [04](04-action-brief-and-approval-binding.md).

### 5.4 Budgets

Budgets bound *how much* may happen in a window, independently of *what* is permitted.

| Kind | Examples | On exceed |
|---|---|---|
| Soft | mutations per hour, bytes written per day, network requests per hour, approval requests per goal per hour | `require_approval` with the budget state in the brief |
| Hard | same metrics | `deny` with `budget.exceeded`; the goal blocks rather than retrying |

Budget counters are durable (they must survive a restart), scoped (installation, goal) and charged at
**execution**, not at planning. A denied or expired approval never consumes budget.

### 5.5 Denial memory

A denial is remembered against the **canonical** identity of the request — `(capability, action, sorted
canonical role identities)` — for the goal and for a cooldown window. A later request that is equivalent
under the canonical view but different under the approval view (for example `./notes.txt` after `notes.txt`,
which ADR-063 D5 deliberately treats as a different approval) is **suppressed**: it is denied with reason
`equivalent to a prior denial` and emits `denial.suppressed`, unless the human explicitly overrides.

This closes the re-prompting channel that a finer approval identity would otherwise open, and it is an
anti-manipulation control as much as a fatigue control ([08 §4](08-approval-fatigue.md)).

### 5.6 Decision procedure

Ordered; the first matching step decides. Every step fails closed.

| # | Check | Outcome on failure |
|---|---|---|
| 0 | **Control gate** — emergency halt, stop, pause for the goal/task scope; control state readable | no invocation (not a policy decision; see [06 §4](06-user-control-interface.md)) |
| 1 | **Execution mode** — in `explain` mode nothing is authorized for execution | `explain_only` |
| 2 | **Principal** — a `user` principal is in the actor chain for mutating / irreversible / egress actions | `deny` |
| 3 | **Taxonomy** — `risk`, `side_effects`, `egress` are in the closed vocabularies | `deny` |
| 4 | **Class ceiling** — side effects, risk and egress are within `ceiling.classes` | `deny` |
| 5 | **Scope** — in `ceiling.scopes.allow` (if present) and not in `deny` | `deny` |
| 6 | **Boundary** — every declared role resolves and is inside the boundary for its kind; a missing boundary denies | `deny` |
| 7 | **Sensitive** — any role's resource matches a sensitive pattern | `require_approval` with `grant_ineligible=true`, `confirm=typed_resource` |
| 8 | **Explicit deny lists** — `ceiling.risk.deny`, `ceiling.side_effects.deny` | `deny` |
| 9 | **Budget** — hard limit exceeded / soft limit exceeded | `deny` / `require_approval` |
| 10 | **Denial memory** — canonical-equivalent to a prior denial in the cooldown window | `deny` (suppressed) |
| 11 | **Approval rule** — `risk ∈ approve` or `side_effects ∈ approve` or egress first-use | `require_approval` → then §5.7 |
| 12 | **Uncertainty** — an active uncertainty signal on the goal and the action is not read-only | `require_approval` (grants suspended) |
| 13 | Otherwise | `allow` + obligations |

### 5.7 Grant evaluation (only from step 11 or 12)

A live grant converts `require_approval → allow` **only if all** hold: the grant is enabled and not revoked
or expired; uses remain; capability/action/scope match exactly; every role resource is inside the grant
boundary; every bound parameter satisfies the grant constraints; the request is not sensitive; the action is
not `irreversible` unless the grant names it and policy permits; no uncertainty signal is active; the
request's policy version is the one the grant was issued under (a policy change invalidates grants). The
resulting `allow` carries `grant_id` and the full brief for the audit.

### 5.8 Obligations

`PolicyDecision` gains an `obligations` list. The engine must honor every obligation or fail closed.

| Obligation | Meaning | If the engine cannot honor it |
|---|---|---|
| `notify:<severity>` | Create an attention item of that severity | Fail the step (the record is part of the required audit) |
| `explain` | Generate and store an action brief before execution | Deny |
| `audit:<level>` | `full` = decision + approval + execution + verification + outcome events | Deny |
| `confirm:typed_resource` | The approval UI requires the human to type the resource name | Deny |
| `grant_id` | Record which grant authorized the action | Deny |
| `budget_charge:<metric>:<n>` | Charge the budget at execution | Deny |

**[FACT]** `AuthorizationEventDetails.from_mapping` rejects unknown decision fields
(`events.py:236-260`), so obligations must be added as **optional context** on the typed model, not as new
keys of `PolicyDecision.to_dict()`. This keeps ADR-033's contract intact.

## 6. What runs automatically, what needs approval, what the agent may never do

This is the assignment's task 4, answered per class and level. "Automatic" always means *within the ceiling,
inside boundaries, within budget, with a full audit record*.

| Action class | A0 | A1 | A2 | A3 | A4 |
|---|---|---|---|---|---|
| `none` / `read_only`, risk `none`/`low`, egress `none`, not sensitive | explained only | **automatic** | **automatic** | **automatic** | **automatic** in schedule |
| `read_only`, risk `medium` | explained only | approval | approval | approval or grant | approval or grant |
| `read_only`, egress `metadata`/`content` | explained only | **deny** (ceiling) | approval on first use of an origin, then grant-eligible | same | same |
| `mutating`, risk any | explained only | **deny** (ceiling) | **approval, exact payload** | approval or bounded grant | approval, grant, or approved template |
| `irreversible` | explained only | **deny** | **approval + typed confirmation** | same; grant-ineligible by default | same |
| any class, **sensitive** resource | explained only | approval, grant-ineligible | approval, grant-ineligible | same | same |
| any class, **budget soft** exceeded | n/a | n/a | approval | approval | approval |
| any class, **budget hard** exceeded | n/a | n/a | **deny** | **deny** | **deny** |
| any class, **uncertainty active**, not read-only | n/a | n/a | approval | approval (grants suspended) | approval; schedule suspended |
| **control-plane** action | **never planned** | **never planned** | **never planned** | **never planned** | **never planned** |

**Control-plane actions are human-only and unreachable from a plan.** They are: set policy or autonomy
level; create or revoke a grant; approve, deny or revoke an approval; pause, resume, stop; set or clear the
emergency halt; acknowledge a mutation recovery; create or change a notification subscription; rotate a
credential; register or remove a capability. In this design they are *control commands* handled by the
control plane ([06](06-user-control-interface.md)), not capabilities: they do not appear in the planner
catalog, `PlanValidator` rejects any step that names one, and an `ActionSpec` that declares
`control_plane=true` is refused at registration until the control plane exists.

**A plan may request, never perform.** The agent may *ask* for a grant ("this goal would need 12 approvals;
a grant for `drafts/` would remove 11") only as a neutral statement in a plan review, never as a prompt, and
never as a precondition for doing what it is already permitted to do.

## 7. Uncertainty and assurance

**[FACT]** Arion records planner provenance, model fallback, verification strength and skipped steps, but
exposes none of it and lets none of it restrict behaviour ([01 §12](01-control-audit.md)).

**[PROPOSAL]** An **uncertainty signal** is a durable, goal-scoped record created by the engine (never by the
model) when any of the following occurs:

| Signal | Trigger (engine-observed) | Effect |
|---|---|---|
| `planner.fallback` | `model.fallback` emitted | Non-read-only actions require approval |
| `verification.failed` | a step's verification failed in this goal | Grants suspended for the goal; approval required |
| `verification.shape_only` | a required step was verified by a `shape` policy | The goal may not be reported as achieved; see assurance |
| `step.skipped` | a step was skipped on memory guidance | Goal cannot complete; approval required to continue |
| `intent.unsupported` | the goal implies a mutation the plan does not contain (F01/F02) | Plan refused; goal blocked; no substitution |
| `observation.contract` | an observation violated the contract (F12) | Step fails; grants suspended |
| `world.stale` | world-state facts older than the policy threshold | Read-only continues; mutations require approval |
| `budget.near_limit` | a soft budget is ≥ 80 % consumed | Approval required for the next charge |
| `recovery.open` | an unacknowledged recovery record exists | Already blocks the goal; also suspends grants |

**Assurance level.** Every step reports the assurance of its verification: `outcome` (evidence tied to the
operation), `shape` (keys present / non-empty), or `none`. A goal's assurance is the weakest level among its
required steps. The completion report must state it: `completed (assurance: shape)` is not the same claim as
`completed (assurance: outcome)`, and the UI, CLI and notifications must never render the first as the
second. This is transparency, not a fix: the false-success findings (F01–F04) remain release blockers for
A3.

## 8. Level transitions

| Transition | Who | How | Audit |
|---|---|---|---|
| Raise level | Owner | `arion policy apply <file> --reason …` after `arion policy diff` shows the widening; entry conditions must be evidenced | `policy.changed` with old/new version, digest, diff summary, actor, reason |
| Lower level | Owner | same | same |
| Automatic lowering | Engine | Emergency halt, unreadable control state, liveness-lease lapse, oversight-quality breaker | `control.*` / `oversight.friction.raised` |
| Automatic raising | — | **Never** | — |

## 9. Invariants

| # | Invariant |
|---|---|
| P1 | A class ceiling is evaluated before any scope list; a new capability is denied until the ceiling admits its class |
| P2 | Unknown `risk`, `side_effects` or `egress` values are refused at registration and denied at authorization |
| P3 | A mutating, irreversible or egress action requires a `user` principal in the actor chain |
| P4 | A grant converts only `require_approval → allow`; it never converts `deny → allow` and never widens a boundary |
| P5 | A sensitive resource is never covered by a grant |
| P6 | An approval authorizes exactly one execution of one exact payload on one exact resource set under one policy version |
| P7 | A denial is remembered canonically; a canonical-equivalent re-request inside the cooldown is suppressed |
| P8 | Budget hard limits deny; soft limits require approval; a non-executed action never consumes budget |
| P9 | An active uncertainty signal suspends grants and requires approval for non-read-only actions |
| P10 | A control-plane action is never reachable from a plan, at any level |
| P11 | Obligations are honored or the step fails closed; an obligation is never silently dropped |
| P12 | The autonomy level is a property of a policy version; the agent cannot change it, and a goal may only narrow it |
| P13 | The reported assurance level is the weakest verification assurance among required steps; "completed" is never rendered without it |

## 10. Open questions

1. **[OPEN] Multiple humans.** The model assumes one owner plus optional approvers/auditors. A household or
   team installation needs per-principal boundaries and a rule for conflicting decisions.
2. **[OPEN] Two-person rule.** Should `irreversible` actions at A3+ require two distinct approvers? It
   reduces the risk of a single mistaken or coerced approval but doubles latency and can worsen fatigue.
3. **[OPEN] CLI authentication.** A local CLI cannot authenticate a human without a credential. Options:
   an owner token file with `0600` permissions, an OS-level check, or treating local CLI decisions as
   `channel=cli` with the owner principal resolved from the policy. The last is the weakest but the only
   one that needs no new credential surface.
4. **[OPEN] `egress` as a declaration or a derivation.** Declaring it on `ActionSpec` is honest but relies on
   capability authors; deriving it from `resource_kind == "url"` is automatic but misses future kinds.
   This design proposes declaration + a registration check that a capability importing network modules
   must declare a non-`none` egress — a lint, not a proof.
5. **[OPEN] Per-goal level vs. per-step class.** A goal that mixes reads and writes could run its reads at
   A1 and its writes at A2. This design evaluates per step against the effective ceiling, which is
   equivalent; a per-goal label is for display only.
