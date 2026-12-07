# 07 — Notifications and attention

- **Date:** 2026-12-03 · **Status:** **[PROPOSAL]** unless marked **[FACT]**
- Assignment task 8 (notifications for significant errors, uncertainty and policy violations)
- **Schema:** [`attention-item-v1`](schemas/attention-item-v1.schema.json)
- **Examples:** [`attention-item-verification-failed.json`](examples/attention-item-verification-failed.json),
  [`attention-item-policy-violation.json`](examples/attention-item-policy-violation.json)

## 1. What exists today

**[FACT]**

| Property | Status | Evidence |
|---|---|---|
| Delivery | Durable outbox → leased worker → dedicated HTTPS transport | `notifications/outbox.py`, `worker.py`, `transport.py` |
| Eligible kinds | 11, an explicit allowlist in two tiers; no wildcards; `webhook.*` structurally excluded | `eligibility.py:26-51` |
| Payload | Explicit per-kind projection; reasons, model output, tool arguments and error strings are dropped | `payload.py:53-84` |
| Coupling to orchestration | Outbox sink is `required=False`; a notification can never fail a task | `bootstrap.py:196-205` |
| Guarantee | Best-effort capture, then at-least-once delivery; duplicates expected; ordering not guaranteed | `notifications/__init__.py` |
| Security | HTTPS only, no redirects, origin allowlist, IP screening, HMAC signature headers | `transport.py` |
| Enabled | **Off by default** (`ARION_WEBHOOK_ENABLED`) | `config.py` |

**The gap.** The 11 eligible kinds are all about approvals and goal liveness. Of the 108 audit kinds, the
~25 that describe failure, refusal and degradation — `permission.denied`, `verification.failed`,
`verification.refused`, `mutation.failed`, `mutation.requires_recovery`, `recovery.required`,
`plan.validation.failed`, `model.fallback`, `capability.unavailable`, `mutation.lock.timeout`,
`scheduler.abandoned`, `error` — are not deliverable. There is no local inbox, no severity, no escalation,
no acknowledgement and no way for the system to react to a human who never sees anything. A human who does
not poll the CLI learns nothing.

## 2. The attention model

An **attention item** is a durable record that something needs a human. It is a *state*, not a message.

| Why state | Consequence |
|---|---|
| A message can be lost | An item can be listed, counted and audited |
| A message is read once | An item can be acknowledged, escalated and resolved |
| A message has no authority | An unacknowledged item can pause a goal |

### 2.1 Shape

[`attention-item-v1`](schemas/attention-item-v1.schema.json) requires: `item_id`, `kind`, `severity`,
`status`, `title`, `summary`, `facts[]`, `effect`, `required_action`, `evidence_event_ids[]`,
`created_at`, `first_seen_at`, `last_seen_at`, `occurrences`, `dedupe_key`, `pauses_goal`. Optional:
`goal_id`, `task_id`, `step_index`, `approval_id`, `expires_at`, `acknowledged_by`, `acknowledged_at`,
`resolved_at`, `escalated_at`, `escalation_level`, `channel_deliveries[]`, `policy_version`.

| Field | Rule |
|---|---|
| `title`, `summary`, `facts[]` | **System-generated only.** No model text, no payload content, no raw error strings (use `sanitize_error_text`) |
| `effect` | What the system already did: "grants suspended for this goal", "goal paused", "nothing executed" |
| `required_action` | What a human *can* do, stated neutrally, with the command or endpoint. May be "none; informational" |
| `evidence_event_ids[]` | The audit events that produced the item |
| `dedupe_key` | `sha256` over `(kind, goal_id or task_id or resource fingerprint, step_index or approval_id)`. A repeat increments `occurrences` and updates `last_seen_at`; it does not create a second item |
| `pauses_goal` | Whether an open item pauses its goal |

### 2.2 Severity

| Severity | Inbox | Push | Escalation | Pauses goal |
|---|---|---|---|---|
| `info` | yes | digest only | none | no |
| `attention` | yes | once, immediately | one re-notification after `attention_escalation_seconds` | only if `unacknowledged_attention_pauses_goal` and still open after the escalation |
| `urgent` | yes | once, immediately | re-notify at the escalation delay, then at twice that | yes, immediately, until acknowledged |

**Acknowledgement does not resume a paused goal.** The item closes; the goal stays paused until the human
runs `resume`. Friction rises automatically and falls only by an explicit human act
([08 §5](08-approval-fatigue.md)).

### 2.3 Lifecycle

```text
            create (dedupe)
                 │
                 ▼
              OPEN ──escalate──► OPEN (escalation_level+1, severity may rise)
                 │
                 ├──acknowledge──► ACKNOWLEDGED ──resolve──► RESOLVED
                 │                      │
                 │                      └──condition persists──► OPEN (re-opened, occurrences+1)
                 │
                 └──condition clears itself (e.g. recovery acknowledged, chain verified)──► RESOLVED
```

A condition that clears without human action resolves the item and records why. A condition that is
acknowledged but persists re-opens with a higher escalation level. `RESOLVED` is terminal.

## 3. What creates attention

The assignment names three categories. They are defined here so that each has a precise trigger, and each
trigger is an engine-observed fact, never a model judgement.

### 3.1 Significant errors

| Trigger (audit kind) | Item kind | Severity | Effect stated in the item |
|---|---|---|---|
| `verification.failed` on a mutating step | `error` | `urgent` | "The mutation ran; its verification failed. A recovery record blocks the goal until acknowledged." |
| `verification.refused` | `error` | `urgent` | "A mutation was refused because no usable verification policy existed. Nothing ran." |
| `mutation.failed` | `error` | `urgent` | "A mutation failed. Whether it partially applied is unknown until recovery is acknowledged." |
| `mutation.requires_recovery`, `recovery.required` | `recovery` | `urgent` | "The goal is blocked until you acknowledge the recovery record. Acknowledgement does not authorize anything." |
| `task.failed`, `error` | `error` | `attention` | "The task failed. Reason: <sanitized>." |
| `plan.validation.failed` | `error` | `attention` | "A plan was rejected by the validator. Nothing executed." |
| `capability.unavailable` | `error` | `attention` | "A planned capability was unavailable; the step did not run." |
| `mutation.lock.timeout` | `error` | `attention` | "A mutation lock wait timed out; the step did not run." |
| `scheduler.abandoned`, `work.failed`, `capacity.denied` | `error` | `attention` | "Scheduled work was abandoned or refused capacity." |
| `step.retrying` (only when the retry budget is exhausted) | `error` | `attention` | — |
| `model.retry` | `error` | `info` | digest only |

An error is "significant" when a human could act on it, when it changes what the system may do next, or
when it leaves the world in an uncertain state. A retry that succeeds is not significant; it is in the
audit trail and the digest.

### 3.2 Uncertainty

Every signal in [02 §7](02-autonomy-levels-and-permission-model.md) creates an item whose `effect` field
states the restriction it caused. This is the point of the category: uncertainty must change behaviour, and
the human must be told that it did.

| Signal | Severity | Effect |
|---|---|---|
| `planner.fallback` | `attention` | "The model planner failed; a deterministic fallback plan is in use. Non-read-only actions now require approval." |
| `verification.failed` (any earlier step in the goal) | `urgent` | "Grants are suspended for this goal." |
| `verification.shape_only` on a required step | `attention` | "A required step was verified by shape only. This goal cannot be reported as achieved." |
| `step.skipped` | `urgent` | "A step was skipped. The goal cannot complete; continuing requires approval." |
| `intent.unsupported` | `urgent` | "The goal implies a change the plan does not contain. The plan was refused; nothing was substituted." |
| `observation.contract` | `urgent` | "An observation violated its contract. Grants are suspended." |
| `world.stale` | `info` | "World-state facts are older than the policy threshold. Mutations now require approval." |
| `budget.near_limit` | `attention` | "A soft budget is at least 80 % consumed. The next charge requires approval." |
| `recovery.open` | `urgent` | "An unacknowledged recovery record exists. Grants are suspended." |

The completion notice carries the assurance level: `completed (assurance: shape)` is a different statement
from `completed (assurance: outcome)`, and no surface may render the first as the second
([02 §7](02-autonomy-levels-and-permission-model.md), P13).

### 3.3 Policy violations

A **policy violation** is an event in which the system attempted, or was about to attempt, something the
active policy does not permit, and a control stopped it. It is not a bug report and not a security alarm;
it is the record that the boundary held, with enough context for a human to judge whether the plan or the
policy is wrong.

| Trigger | Severity | Why it matters |
|---|---|---|
| `permission.denied` with reason class-ceiling, scope, boundary or sensitive | `attention` | The agent asked for something the ceiling forbids. One denial may be a bad plan; a pattern is a design problem |
| `permission.denied` with reason principal (no human in the chain) | `attention` | A consequential action was attempted without a human principal |
| `permission.denied` with reason budget-hard | `attention` | The agent is trying to exceed a hard budget |
| `denial.suppressed` | `info` | A previously denied action was re-requested under a different spelling and was suppressed ([08 §4](08-approval-fatigue.md)) |
| `plan.validation.failed` naming a control-plane action | `urgent` | A plan tried to perform a human-only action |
| `approval.decision_rejected` with reason `self_approval_forbidden` or `non_user_principal` | `urgent` | Something other than a human tried to approve |
| `policy.mismatch` | `urgent` | A process started with a policy that is not the active one |
| Obligation could not be honored | `urgent` | A decision required `notify`, `explain` or `audit` and the engine could not deliver it; the step failed closed |
| Grant matched but ineligible (sensitive, irreversible, uncertainty) | `attention` | A grant was used as a shortcut where it is not permitted (`grant.denied`) |
| `audit verify` reports a broken chain link | `urgent` | The record of what happened can no longer be trusted |

Deduplication matters here: a plan that retries the same forbidden action ten times produces one item with
`occurrences: 10`, not ten notifications.

### 3.4 Control, approvals, budgets, schedules, oversight quality

| Trigger | Kind | Severity |
|---|---|---|
| `control.halt.set`, `control.halt.cleared` | `control` | `urgent` |
| `control.lease.expired` | `control` | `urgent` |
| `control.read_failed` | `control` | `urgent` |
| Operator pause/stop (for the record; the operator did it) | `control` | `info` |
| `approval.requested` | `approval_required` | `attention`; `urgent` if irreversible or sensitive |
| `approval.expired` | `approval_required` | `info` |
| `approval.decision_rejected` (digest mismatch) | `approval_required` | `attention` — "the request changed after you were shown it" |
| `budget.soft_exceeded`, `budget.hard_exceeded` | `budget` | `attention` |
| `oversight.friction.raised` | `oversight_quality` | `attention` |
| `oversight.review.sampled` | `oversight_quality` | `info` |
| Schedule run report (A4) | `schedule` | `info` (digest) |

## 4. Delivery

### 4.1 The inbox is the source of truth

Every item is written to the durable inbox first: `arion attention list`, `GET /api/v1/attention`. The
inbox needs no configuration, no network and no credential beyond the auditor tier. **A system whose
notifications only exist as outbound messages has no notifications.**

Item creation is a **required** sink for the events that create items: if the row cannot be written, the
step that produced it fails closed ([05 §5.4](05-approval-and-audit-schema.md), D10). An unrecorded urgent
condition is a hidden condition.

### 4.2 Push channels

The existing webhook machinery is reused unchanged: outbox capture, leased worker, dedicated transport,
HMAC signatures, origin allowlist. What changes is the eligible vocabulary and the projection.

| Kind | Tier | Projected fields |
|---|---|---|
| `attention.created` | 1 | `item_id`, `kind`, `severity`, `goal_id`, `task_id`, `approval_id`, `title`, `effect`, `required_action`, `created_at`, `expires_at` |
| `attention.escalated` | 1 | `item_id`, `kind`, `severity`, `escalation_level`, `goal_id`, `task_id` |
| `control.halt.set` | 1 | `command_id`, `issued_by`, `reason`, `set_at` |
| `control.lease.expired` | 1 | `expired_at`, `lease_seconds` |
| `uncertainty.raised`, `uncertainty.cleared` | 2 | `signal`, `goal_id`, `effect` |
| `attention.acknowledged`, `attention.resolved` | 2 | `item_id`, `acknowledged_by`, `resolved_at` |
| `approval.*` (existing 5) | 1/2 as today | unchanged |

**[FACT]** The existing rule that free-text reasons, model output, tool arguments and error strings are
never projected (`payload.py:53-84`) is kept. `title` and `effect` are system-generated from fixed
templates, so they cannot carry model text. `reason` on `control.halt.set` is operator-supplied text; it is
bounded to 500 characters and sanitized.

**[OPEN]** Channels beyond the webhook (desktop notification, email, chat) are not designed here. The
session has no connected external apps, and the design deliberately does not depend on one: the inbox is
sufficient for every invariant in §8.

### 4.3 Digests

`info` items and routine read-only activity are summarized in a periodic digest at
`notifications.digest_interval_seconds`: counts of steps executed by class, denials by reason, assurance
levels reached, budget consumption, open items. The digest is one item of kind `digest`, not a stream. At
A1 this is the *only* routine notification.

### 4.4 Delivery failure

| Situation | Behaviour |
|---|---|
| Push channel down | Item stays `OPEN`; `channel_deliveries[]` records attempts and the sanitized error; nothing is dropped |
| All push channels failing for an `urgent` item | The goal stays paused. The system does not proceed because the human could not be reached |
| Persistent delivery failure | A `control` item of severity `attention`: "notifications are not being delivered". It is inbox-only, so it cannot loop |
| Duplicate webhook delivery (expected) | The item id makes it idempotent for the receiver |

**[FACT]** The outbox remains `required=False` for *delivery* (ADR-059 D1): a slow or hostile endpoint can
never stall the orchestrator. That guarantee is unchanged. It does not extend to item *creation*.

## 5. Content rules

These are the notification half of the anti-manipulation rules in
[04 §6](04-action-brief-and-approval-binding.md).

1. **No model text.** Titles, summaries and effects come from fixed templates and engine facts.
2. **No payload content.** A notification may carry digests and sizes, never payload bytes.
3. **No urgency theatre.** The severity label is the only urgency signal. No exclamation marks, no
   "immediately", no "critical" unless the severity is `urgent`, no countdown.
4. **Both options or neither.** An approval notification shows the approve *and* deny commands, or
   neither. A notification that shows only "approve" is a nudge.
5. **No execution by notification.** A notification contains identifiers and inspection commands. It never
   contains a link or command that performs an action without a further authenticated step.
6. **The effect is always stated.** "Grants are suspended", "the goal is paused", "nothing executed".
   A notification that reports a problem without saying what the system did about it invites the reader to
   assume the worst or the best.
7. **One notification per request, plus the configured escalation.** No nag loop ([08 §4](08-approval-fatigue.md)).
8. **Dedupe before notify.** Repeats increment `occurrences`.

## 6. What is deliberately not notified

Step starts and completions, successful retries, scheduler telemetry, memory and cognition events, lock
acquisition and release, plan versioning. All of it is in the audit trail and the digest; none of it is
worth a human's attention. A system that notifies on everything trains its operator to ignore
notifications, which is the failure mode this whole document exists to avoid.

## 7. Failure modes

| Situation | Behaviour |
|---|---|
| Item cannot be written | The step fails closed; `error` item is attempted once; the audit event remains |
| Inbox unreadable at a control boundary | Treated like an unreadable control state: stop (fail closed) |
| Storm: more than N items in M minutes for one goal | Per-goal rate limit; a single `oversight_quality` item reports the storm; items are still all in the inbox |
| Human acknowledges the wrong item | Acknowledgement is by item id, shows the title, and is audited |
| Item references a task that was later deleted | Items are never deleted; the reference is shown as dangling |
| Clock skew | Items are ordered by `sequence`, not by timestamp |

## 8. Invariants

| # | Invariant |
|---|---|
| N1 | Every significant error, uncertainty signal and policy violation creates exactly one deduplicated attention item |
| N2 | Item creation is a required sink: if it cannot be written, the step fails closed |
| N3 | Every item states its effect on autonomy and the action a human can take |
| N4 | No item contains model text, payload content or unsanitized error text |
| N5 | An approval notification presents approve and deny with equal weight, or neither |
| N6 | An unacknowledged `urgent` item pauses its goal; acknowledgement does not resume it |
| N7 | A push failure never drops an item; the inbox is authoritative |
| N8 | Repeats of the same condition increment `occurrences` and do not create new notifications beyond the escalation policy |
| N9 | Notifications never execute actions |
| N10 | `info` items are delivered only through the digest |
| N11 | An attention item is never deleted; `RESOLVED` is terminal |
| N12 | Delivery of an item is recorded per channel with attempts and outcome |

## 9. Open questions

1. **[OPEN] What "significant" means for `task.failed`.** A failed read is usually noise; a failed
   mutation is not. The table above splits by kind, but a per-goal rule ("notify on the first failure,
   digest the rest") may be better. No data yet.
2. **[OPEN] Digest content.** Counts are easy; a one-line "what changed in the world" summary would be
   more useful but needs a model or a heuristic, and a model-authored digest is model text in a
   notification. Proposed: counts and assurance levels only.
3. **[OPEN] Escalation targets.** Escalation currently means "notify again". Escalating to a *different*
   human requires the multi-human model that [02 §10](02-autonomy-levels-and-permission-model.md) leaves
   open.
4. **[OPEN] Retention of resolved items.** Audit history is never pruned (ADR-019); the inbox could be
   compacted after resolution without losing the audit record. Whether the inbox is a view over the audit
   or its own table is undecided.
5. **[OPEN] Quiet hours.** A human may not want `attention` pushes at night but must get `urgent` ones.
   This needs a per-installation schedule and a definition of what bypasses it.
