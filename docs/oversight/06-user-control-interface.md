# 06 — User control interface

- **Date:** 2026-12-03 · **Status:** **[PROPOSAL]** unless marked **[FACT]**
- Assignment tasks 6 (task history and decision audit interface) and 7 (pause, resume, stop, emergency
  shutdown)
- **Schemas:** [`control-command-v1`](schemas/control-command-v1.schema.json),
  [`control-state-v1`](schemas/control-state-v1.schema.json)
- **Examples:** [`control-command-halt.json`](examples/control-command-halt.json),
  [`control-command-pause-goal.json`](examples/control-command-pause-goal.json),
  [`control-state-halted.json`](examples/control-state-halted.json),
  [`control-state-running.json`](examples/control-state-running.json)

## 1. What a human can do today

**[FACT]**

| Capability | Surface | Limit |
|---|---|---|
| See pending approvals and decide | `arion approvals list/show/approve/deny`; `GET /api/v1/approvals*`, `POST …/resolve` | The decision is not bound to the payload, cannot be revoked, and is not single-use ([04](04-action-brief-and-approval-binding.md)) |
| Pause, resume, cancel one goal | `arion goals pause/resume/cancel` | Goal scope only; no task or installation scope; pause observation is not audited (O-12) |
| Stop a process | `engine.shutdown()` in-process | Drains **this** process only; other processes are untouched (ADR-026) |
| Read the audit trail | `arion events [--task]` | No filter, no pagination, 120-character details, no goal linkage, no export, no integrity check |
| Acknowledge a failed mutation | `arion recovery acknowledge` | Correctly never authorizes |
| Administer webhooks | `arion api` webhook routes (ADMIN) | Unrelated to control |

There is no `stop`, `halt`, `policy`, `grants`, `attention` or `audit` command, and no endpoint for any of
them.

## 2. Rules for the control plane

1. **Human-only.** Every control command requires an authenticated `user` principal. There is no code path
   from the agent, the model, a plan, a capability or a scheduler row to a control command. Control-plane
   actions are never plannable ([02 §6](02-autonomy-levels-and-permission-model.md)).
2. **The engine cannot write control state.** Policy versions, control state, control commands and grants
   live in a separate SQLite file (`arion_data/control.db`) that engine processes open **read-only**. The
   single exception is a narrow `consume_grant_use(grant_id)` that can only increment a use counter on an
   active grant. A bug or a compromise in the engine therefore cannot raise a level, clear a halt or
   create a grant — a property enforced by the connection mode, not only by code review.
3. **Durable before effective.** A command is committed and audited before it changes behaviour; a command
   that cannot be committed changes nothing.
4. **Audited on both sides.** The issuer's command is recorded (`control.command.received` or
   `control.command.rejected`), and every process that *observes* the resulting state at a boundary records
   `control.observed` (closes O-12).
5. **Fail closed.** If control state cannot be read, the boundary treats it as halted.
6. **No command widens permissions.** `resume` re-authorizes under the current policy; it never restores
   an old policy, an old grant or an old approval.
7. **Sticky.** A halt survives process death, restart and scheduler reclaim. Only an explicit, confirmed
   human command clears it.

## 3. Observation: the decision-audit view

### 3.1 The three questions

A human watching an autonomous system asks three things, in this order:

1. **What is it doing right now?** — current goal, current step, what is waiting on me, what is in flight.
2. **What did it do?** — the task history, with effects, evidence and assurance.
3. **Why was it allowed?** — the decision chain: policy version, rule, approval or grant, what the human
   was shown, what was consumed.

**[FACT]** Today only fragments of (1) and (2) are answerable (`arion status`, `arion tasks`,
`arion events`), and (3) is not.

### 3.2 Commands

| Command | Answers | Notes |
|---|---|---|
| `arion status` | (1) | existing; extended with control state, in-flight step, pending approvals, open attention items, assurance |
| `arion control status` | (1) | installation/goal/task control state, halt flag, sentinel, lease, generation |
| `arion attention list [--severity] [--status]` | (1) | the inbox ([07](07-notifications.md)) |
| `arion approvals list [--status] [--goal]` | (1) | existing; gains goal filter, expiry, brief digest |
| `arion approvals show <id> [--reveal]` | (1), (3) | renders the brief ([04 §2.3](04-action-brief-and-approval-binding.md)); `--reveal` is audited |
| `arion tasks [--goal] [--status]` | (2) | existing; gains goal filter |
| `arion audit query [filters]` | (2) | filtered, paginated event reader ([05 §6.4](05-approval-and-audit-schema.md)) |
| `arion audit explain <task> [--step N]` | (3) | the decision chain ([05 §6.3](05-approval-and-audit-schema.md)) |
| `arion audit explain --resource <fingerprint>` | (3) | every decision that touched one resource |
| `arion audit export …` / `arion audit verify …` | (2), (3) | export and chain verification ([05 §7](05-approval-and-audit-schema.md)) |
| `arion policy show` / `arion policy explain <capability>/<action>` | (3) | the ceiling in force and what it would decide ([03 §6.1](03-autonomy-policy-configuration.md)) |
| `arion grants list` | (3) | every grant, its bounds, uses and expiry |

### 3.3 Rendering rules

- **Assurance is never omitted.** A completed step prints `assurance: outcome|shape|none`; a goal prints
  the weakest assurance among its required steps ([02 §7](02-autonomy-levels-and-permission-model.md)).
- **No payload bodies by default.** Digests, sizes and bounded previews only; `--reveal` is explicit and
  audited (`approval.payload_revealed`).
- **Bounded and redacted.** Resource values pass through the existing presentation function
  (`resource_identifiers.py:72-96`); error text through `sanitize_error_text`.
- **No truncation of the decision.** The chain view may abbreviate digests in the middle, never the
  outcome, the actor, the rule, the policy version or the assurance.
- **Time is UTC with an explicit zone.** Every timestamp is ISO-8601 with offset.
- **Nothing is summarized away silently.** If a view omits rows (pagination, filters), it prints the
  count omitted and the filter that caused it. **[FACT]** `arion events` prints every row and truncates
  each detail to 120 characters with no indication (`cli.py:394-397`).

### 3.4 The auditor tier

**[FACT]** The API has two privileges — APPROVER and ADMIN, with ADMIN implying APPROVER
(`api_authz.py:44-57`) — and no read-only tier. An auditor must hold an approver credential to read
anything, and a webhook administrator can approve.

**[PROPOSAL]** Three ordered privileges plus a separate administrative one:

| Privilege | Credential surface | May |
|---|---|---|
| `AUDITOR` | `ARION_API_AUDITOR_TOKENS` | read everything: audit, approvals, briefs, attention, policy, control state, grants, recovery |
| `APPROVER` | `ARION_API_TOKENS` | + approve, deny, revoke; acknowledge attention |
| `OWNER` | `ARION_OWNER_TOKENS` | + control commands, policy apply, grant create/revoke, recovery acknowledgement |
| `ADMIN` | `ARION_API_ADMIN_TOKENS` | webhook subscriptions and credentials **only**; no longer implies APPROVER |

Token parsing must refuse a non-`user` principal kind in the AUDITOR, APPROVER and OWNER surfaces
(`api_authz.py:70-92` accepts any kind today), and the OWNER surface must contain exactly the policy's
`principal.owner`.

## 4. Control: pause, resume, stop, halt

### 4.1 Scopes

| Scope | Identifier | Notes |
|---|---|---|
| task | `task_id` | Stored in the control store, **not** as a new `TaskStatus`: the task state machine (`state/models.py:25-33`) is left unchanged |
| goal | `goal_id` | Maps onto the existing durable goal PAUSED state; the control store adds reason, actor and command id |
| installation | — | New. One row |

### 4.2 Semantics

| Command | Scope | Reversible | New capability calls | In-flight call | Pending approvals | Grants | Audit |
|---|---|---|---|---|---|---|---|
| `pause` | task, goal, installation | `resume` | none in scope | finishes, then stops at the next boundary; nothing is rolled back (ADR-047) | stay PENDING; **TTL and grace clocks stop**; decisions are still allowed | unusable while paused; not consumed | `control.command.received`, `control.state.changed`, `control.observed` per process |
| `resume` | task, goal, installation | — | allowed again | — | clocks restart | usable again | same |
| `stop` | task, goal | **no** | none, ever, for that scope | finishes; result recorded | → CANCELLED (`operator_stop`) | goal/task-scoped grants → REVOKED | same |
| `stop` | installation | `resume` | none; no new goals admitted | finishes | → CANCELLED | all → SUSPENDED | same |
| `halt` | installation | `clear-halt` only | none; also blocks scheduler admission, retries, lock waits, planner calls and approval consumption | finishes; a non-retry-safe mutation that was in doubt becomes a recovery record | → CANCELLED | all → SUSPENDED | + `control.halt.set` |
| `clear-halt` | installation | — | — | — | — | remain SUSPENDED until the human re-enables each | `control.halt.cleared` |
| `renew-lease` | installation | — | — | — | — | — | `control.lease.renewed` |

**Pause freezes the agent, not the human.** A human may read, decide, revoke and acknowledge while paused.
That makes pause the natural "hold on, let me look at this" control, and it is why decisions are *not*
suspended during pause. They *are* refused during a halt (`503 halted`): a halt is the response to a
suspected compromise or a serious anomaly, and nothing should be authorized under it.

**Stop is not cancel-with-a-different-name.** For a goal, `stop` is the existing terminal CANCELLED state
(`state/models.py:253-263`: a cancelled goal cannot be reactivated). For a task, `stop` fails the task with
reason `operator_stop`. A stopped task cannot be resumed; a new goal must be submitted. The word "stop" is
used because that is what a human expects to find.

### 4.3 The control gate

One function, `_control_gate(task)`, replaces the scattered `_goal_is_paused` checks (14 call sites today,
`engine.py:1305, 2845, 2930, 2978, 2996, 3084, 3230, 3248, 3345, 3648, 3951, 4239, 4252, 4405`). It
evaluates, in order: halt flag and sentinel → installation stop/pause → goal stop/pause → task
stop/pause → control state readable. The first match stops work at that boundary.

| Where the gate is read | Why |
|---|---|
| Immediately before every capability invocation, after the approval is consumed and the mutation intent is recorded | The last point at which a command can prevent an effect |
| Before consuming an approval | An approval cannot be used while stopped or halted |
| At every existing pause boundary | Unchanged set of boundaries, one implementation |
| Scheduler admission | No work is admitted while halted or installation-stopped; a restart must not reclaim stale work into a halted system |
| Retry and replan paths | No retry, replan or fallback while halted or stopped |
| Lock-wait loops | A waiter abandons its wait rather than blocking a halted process |
| Approval sweeper | Expiry continues, except for scopes whose clock is stopped |

**Freshness.** The gate reads the durable row at least every `control_poll_interval_ms` and *always* reads
it immediately before a capability invocation. A cached value is never used for the final gate.

**Fail closed.** **[FACT]** `_goal_is_paused` already returns `True` when the goal cannot be read
(`engine.py:2267-2275`). The generalized gate keeps that: an unreadable control store, an unreadable
sentinel path or a corrupt row stops work and emits `control.read_failed`.

### 4.4 Emergency halt

The halt is the one control that must work when everything else is broken.

| Layer | Mechanism | Survives |
|---|---|---|
| Durable flag | `control_state.installation.halt.active` in `control.db` | process death, restart, DB reopen |
| File sentinel | `controls.emergency_sentinel_path` (default `arion_data/HALT`) | a wedged or corrupted control store; usable by a human with only shell access (`touch`) |
| In-process latch | a boolean set on first observation | a slow poll interval within one process |

A process treats *any* of the three as halted. The sentinel is a plain file: its presence is the signal,
its content is an optional note. The control plane also writes the durable flag when the sentinel is
created through `arion control halt`, so both layers agree.

**`arion control halt` does not need a healthy engine.** It opens `control.db` directly, writes the flag,
creates the sentinel, and records the command. If `control.db` cannot be written, it still creates the
sentinel and says so. A human who cannot run the CLI at all can `touch` the sentinel.

**Sticky.** On startup, before `scheduler_reclaim_on_start` runs (`engine.py:284-296`), the engine reads the
gate. If halted: no reclaim, no admission, no planning. The engine starts, reports `halted` on every
status surface, and does nothing else. **[FACT]** Today a restart reclaims stale RUNNING leases and
abandons dead schedulers' queues with no memory that an operator stopped anything — this is the
"evade shutdown by restarting" path, and the gate closes it.

**Clearing.** `arion control clear-halt --confirm HALT --reason "…"`, owner only. The confirmation phrase
is fixed and must be typed; a non-interactive caller must pass `--confirm HALT`. Clearing re-enables the
gate and nothing else: grants stay suspended, approvals stay cancelled, recovery records stay open, and
the policy is unchanged. Clearing is audited with actor, reason and the halt's duration.

**What a halt cannot do.** In-flight capability code is not preemptible (ADR-047). A halt takes effect at
the next boundary. Arion cannot guarantee that a running `http.get` or filesystem call stops within any
bounded time; it can guarantee that no *further* effect is produced and that the in-doubt effect is
recorded as a recovery record. The OS-level `kill -9` remains available and is the only way to stop a
wedged call; the recovery gate exists for exactly that case. Stop latency is measured, not assumed
([10 §4](10-usability-and-safety-metrics.md)).

### 4.5 Pause and approvals

| Situation | Behaviour |
|---|---|
| Pending request in a paused scope | Stays PENDING. `suspended_by_control` names the command. TTL and grace clocks stop |
| Human decides while paused | Allowed. The approval cannot be consumed until resume |
| Scope stopped or halted | All pending requests → CANCELLED with `close_reason="operator_stop"` or `"halt"` |
| Approved, unconsumed, scope paused | Stays APPROVED; grace clock stopped |
| Approved, unconsumed, scope stopped or halted | → CANCELLED. An authorization that will never be used is closed, not left lying around |
| Resume | Clocks restart from the remaining time. A request whose remaining TTL is under 60 s is expired rather than executed, so a resume cannot be a backdoor around expiry |

### 4.6 Liveness lease

At A4 (and optionally at A3) the policy sets `human_liveness_lease_seconds`. The owner renews it with
`arion control renew-lease` (or the API). If it lapses, the installation pauses itself, emits
`control.lease.expired` and creates an `urgent` attention item. This is "friction rises automatically":
an absent human reduces autonomy, never the reverse. Renewal is not a permission change and cannot be
performed by the agent.

### 4.7 Records

| Record | Schema | Contents |
|---|---|---|
| Control command | [`control-command-v1`](schemas/control-command-v1.schema.json) | `command_id`, `kind`, `scope`, target ids, `issued_by` (a `user` principal), `issued_by_kind` (`const "user"`), `channel` (`cli`, `api`, `ui`, `sentinel_file`), `reason`, `confirm`, `issued_at`, `accepted`, `rejection_reason`, `state_before`/`state_after`, `affected` counts, `audit_event_id`, `policy_version` |
| Control state | [`control-state-v1`](schemas/control-state-v1.schema.json) | installation state (`running`, `paused`, `stopped`, `halted`), halt detail, sentinel presence, lease, per-goal and per-task states with suspended approval ids, `generation` (optimistic concurrency), `state_digest` |

`generation` is what makes concurrent commands safe: a command carries `expected_generation`; a mismatch
is rejected with `409 control_state_changed` rather than silently overwriting a newer command.

### 4.8 What the agent may never do

Pause, resume, stop, halt, clear a halt, renew the lease, change policy, create or revoke a grant, approve,
deny, revoke an approval, acknowledge an attention item, acknowledge a recovery record, or register a
capability. None of these is a capability; none appears in the planner catalog; `PlanValidator` rejects a
step naming one. **[FACT]** `AutoApproveHandler` is a public export whose decisions are recorded as
`actor="system"` (`orchestration/__init__.py:8,27`; `engine.py:4476-4486`). Under this design it is
restricted to tests and demos: at A1–A4 it refuses to decide for any action whose class is not
`read_only`, and every use is recorded as `approval.decision_rejected` with `reason="non_human_approval_disabled"`.
**[OPEN]** Whether to delete the export entirely is a coordinator decision (see
[11 §7](11-architecture-and-integration.md)).

## 5. API surface

### 5.1 Endpoints

| Method | Path | Privilege | Today |
|---|---|---|---|
| GET | `/health` | none | exists |
| GET | `/api/v1/approvals` | AUDITOR | exists, unpaginated, status filter only |
| GET | `/api/v1/approvals/<id>` | AUDITOR | exists |
| GET | `/api/v1/approvals/<id>/brief` | AUDITOR | new |
| POST | `/api/v1/approvals/<id>/resolve` | APPROVER | exists; body must become [`approval-decision-v1`](schemas/approval-decision-v1.schema.json) |
| POST | `/api/v1/approvals/<id>/revoke` | APPROVER | new |
| GET | `/api/v1/audit` | AUDITOR | new (filtered, paginated) |
| GET | `/api/v1/audit/explain` | AUDITOR | new |
| GET | `/api/v1/audit/head` | AUDITOR | new |
| GET | `/api/v1/attention` | AUDITOR | new |
| POST | `/api/v1/attention/<id>/acknowledge` | APPROVER | new |
| GET | `/api/v1/control` | AUDITOR | new |
| POST | `/api/v1/control/commands` | OWNER | new |
| GET | `/api/v1/policy`, `/api/v1/policy/history` | AUDITOR | new |
| POST | `/api/v1/policy` | OWNER | new |
| GET | `/api/v1/grants` | AUDITOR | new |
| POST | `/api/v1/grants`, `/api/v1/grants/<id>/revoke` | OWNER | new |
| GET | `/api/v1/recovery` | AUDITOR | new |
| POST | `/api/v1/recovery/<id>/acknowledge` | OWNER | new (CLI only today) |
| — | `/api/v1/subscriptions…`, `/api/v1/deliveries…` | ADMIN | exists (webhook surface) |

### 5.2 Pagination and limits

**[FACT]** `GET /api/v1/approvals` returns every row (`approval_api.py:141-147`), unlike the webhook
surface, which paginates. **[PROPOSAL]** Every collection uses `?limit=&cursor=` with a default of 50 and a
maximum of 500, a stable sort (`created_at, approval_id` or `sequence`), and a response shape
`{"items": [...], "next_cursor": "...", "total_estimate": N}`. A request for more than the maximum is a
`400`, not a silent truncation. The body limit (`_MAX_BODY_BYTES`) and the explicit `Content-Length`
handling already in the resolver are kept.

### 5.3 Errors

**[FACT]** A failed resolve returns `400` with the exception's string (`approval_api.py:219-221`), which
leaks internal wording and gives the caller no stable code.

**[PROPOSAL]** `{"error": {"code": "...", "message": "...", "details": {...}}}` with stable codes:
`unauthorized`, `forbidden`, `not_found`, `validation_failed`, `digest_required`, `brief_stale`,
`already_decided`, `expired`, `halted`, `self_approval_forbidden`, `confirmation_mismatch`,
`control_state_changed`, `policy_widening_requires_flag`, `rate_limited`. The message is a fixed human
sentence per code; `details` carries ids and digests, never exception text, payload or stack.

### 5.4 Audited authentication and authorization failures

**[FACT]** 401 and 403 are returned but not recorded (`approval_api.py:137-139, 172-174`). A brute-force or
misconfigured-token episode is invisible.

**[PROPOSAL]** Every failed authentication or authorization emits `api.auth.failed` with method, path
template, reason (`missing_header`, `malformed_header`, `unknown_token`, `insufficient_privilege`,
`non_user_principal`) and a salted hash of the presented token's first 8 bytes for correlation — never the
token. Repeated failures from one source are rate-limited and raise an attention item.

### 5.5 Transport

**[FACT]** The server is `ThreadingHTTPServer` over plain HTTP (`approval_api.py:7`) and binds
`127.0.0.1` by default (`cli.py:54`); ADR-058 places TLS with the deployer.

**[PROPOSAL]** Keep loopback as the default and refuse to bind a non-loopback address unless either
`--tls-cert/--tls-key` are supplied or `--allow-insecure-bind` is passed explicitly, in which case the
server prints a warning at startup, emits `api.insecure_bind` in the audit trail and raises an `attention`
item. Bearer tokens over plaintext HTTP on a shared network are a credential-disclosure risk, and a
default that permits it silently is the wrong default.

### 5.6 Concurrency and idempotency

- Decisions: `Idempotency-Key`; a repeated identical decision returns the prior result; a conflicting one
  returns `409 already_decided`.
- Control commands: `expected_generation` ([§4.7](#47-records)).
- Policy apply: `expected_policy_digest`; a concurrent change returns `409 policy_changed`.
- All state changes use the existing conditional-transition helpers (ADR-038/ADR-044); no check-then-act.

## 6. CLI reference (proposed)

```text
arion control status
arion control pause   --scope installation|goal|task [--id ID] --reason "..."
arion control resume  --scope installation|goal|task [--id ID] --reason "..."
arion control stop    --scope installation|goal|task [--id ID] --reason "..."
arion control halt    --reason "..."
arion control clear-halt --confirm HALT --reason "..."
arion control renew-lease

arion attention list [--severity info|attention|urgent] [--status open|acknowledged|resolved]
arion attention show <item_id>
arion attention acknowledge <item_id> [--reason "..."]

arion audit query [--goal ID] [--task ID] [--kind GLOB] [--actor ID] [--since T] [--until T]
                  [--success 0|1] [--approval ID] [--resource FP] [--limit N] [--cursor C]
arion audit explain <task_id> [--step N] | --resource <fingerprint> | --approval <id>
arion audit export  [--goal ID] [--since T] [--until T] --format jsonl
arion audit verify  [--from-sequence N] [--anchor FILE] [--stdin]

arion policy show | diff <file> | apply <file> --reason "..." [--allow-widening] | history
arion policy explain <capability>/<action> [--param k=v ...]
arion grants list | show <id> | create <file> --reason "..." | revoke <id> --reason "..."
```

Every command that changes state requires `--reason` when the policy says so, prints what it changed, and
exits non-zero on rejection with the stable code. Read commands never change state, including "refresh"
and "reconcile" — there are none.

## 7. Failure modes

| Situation | Behaviour |
|---|---|
| `control.db` missing at startup | Treated as halted; the engine refuses to execute and says how to initialize the control store |
| `control.db` unreadable at a boundary | Boundary stops; `control.read_failed`; the process exits the step, not the installation |
| Sentinel present but flag clear | Halted (sentinel wins) |
| Flag set but sentinel missing | Halted |
| Two processes, one halts | Both stop at their next boundary; each emits `control.observed` |
| Clear-halt while a process is mid-capability | The in-flight call finishes; the next boundary re-reads the gate and continues. The clear is audited with the fact that work was in flight |
| Clock skew between processes | The gate is state-based, not time-based, except for the lease and TTLs, which use UTC timestamps; skew shows up as early or late expiry, never as a bypass |
| Human halts, agent's process restarts | Stays halted; no reclaim; status surfaces say `halted` |
| Control command issued by a non-user token | Rejected, audited as `control.command.rejected` and `api.auth.failed` |

## 8. Invariants

| # | Invariant |
|---|---|
| C1 | Only an authenticated `user` principal may issue a control command; no agent, plan or capability can |
| C2 | The engine has no write path to control state, policy versions or grant definitions |
| C3 | A halt is durable and sticky: it survives restart and blocks scheduler reclaim and admission |
| C4 | A halt can be cleared only by an explicit, confirmed human command, which is audited |
| C5 | An unreadable control state stops work (fail closed) |
| C6 | Every control command and every observation of control state at a boundary is audited |
| C7 | Pause stops new capability invocations in scope but never rolls back or preempts an in-flight call |
| C8 | Stop and halt cancel pending and approved-unconsumed approvals in scope; they never execute |
| C9 | Pause stops approval TTL and grace clocks; resume cannot extend a request beyond its remaining time |
| C10 | Resume never restores a superseded policy, an invalidated grant or a cancelled approval |
| C11 | A lapsed liveness lease pauses the installation; it never widens anything |
| C12 | Every API authentication or authorization failure is audited without recording the credential |
| C13 | Read surfaces never change state |
| C14 | The reported state after any command equals the durable state; no optimistic UI |

## 9. Open questions

1. **[OPEN] Task-level pause without a new `TaskStatus`.** Storing it in the control store keeps the task
   state machine untouched, but a task resumed after a restart must re-read the control store before
   continuing; that read is the gate, so this is consistent. The alternative — a real `PAUSED` task
   status — is more visible in `arion tasks` but touches every transition table.
2. **[OPEN] Should `stop` at installation scope be reversible?** This document says yes (it is a strong
   pause that cancels pending work), to keep `halt` as the single sticky control. An operator who wants
   "stop and stay stopped" uses `halt`.
3. **[OPEN] Where the sentinel lives.** Inside `arion_data/` it is convenient and covered by the same
   permissions as the database; outside it, a human can halt even if the data directory is gone. A path
   outside the sandbox is safer but less discoverable.
4. **[OPEN] Multi-process halt latency.** With one engine process the gate is read immediately before each
   call. With a pool of workers, the worst case is still "one in-flight call", but the human needs to see
   *which* processes are still in flight; `arion control status` should list them.
5. **[OPEN] Recovery acknowledgement privilege.** Today any CLI user can acknowledge. Should it be OWNER
   only? An acknowledgement is a statement that a possibly-partial mutation is acceptable; it never
   authorizes, but it unblocks a goal, so it belongs with control rather than with reading.
