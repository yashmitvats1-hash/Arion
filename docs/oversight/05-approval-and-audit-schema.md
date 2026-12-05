# 05 — Approval and audit schema

- **Date:** 2026-12-03 · **Status:** **[PROPOSAL]** unless marked **[FACT]**
- Assignment tasks 6 (task history and decision audit interface) and 9 (approvals bound to exact actions)
- **Schemas:** [`approval-request-v2`](schemas/approval-request-v2.schema.json),
  [`approval-decision-v1`](schemas/approval-decision-v1.schema.json),
  [`action-brief`](schemas/action-brief.schema.json),
  [`grant-v1`](schemas/grant-v1.schema.json),
  [`audit-event-v2`](schemas/audit-event-v2.schema.json)
- **Examples:** [`approval-request-v2-write.json`](examples/approval-request-v2-write.json),
  [`approval-decision-approve.json`](examples/approval-decision-approve.json),
  [`approval-decision-deny.json`](examples/approval-decision-deny.json),
  [`action-brief-write.json`](examples/action-brief-write.json),
  [`grant-drafts-write.json`](examples/grant-drafts-write.json),
  [`audit-event-01-permission-checked.json`](examples/audit-event-01-permission-checked.json) …
  [`audit-event-04-approval-consumed.json`](examples/audit-event-04-approval-consumed.json),
  [`audit-event-permission-denied.json`](examples/audit-event-permission-denied.json)

## 1. What exists, and what this adds

| Concern | Today **[FACT]** | Proposed here |
|---|---|---|
| Approval record | 22 columns; names of parameters, a v1 fingerprint, decision actor and time (`state/approvals.py:38-96`; `store.py:112-135`) | Additive v2 fields: digests, payload manifest, ordered role view, stored brief, policy version, expiry, provenance, consumption, revocation, supersession |
| Expiry | `approval_ttl_seconds` defaults to `None`; `expire_stale_approvals()` has no production caller (`engine.py:159,1629`) | TTL always set from policy; a sweeper runs in-process and at startup; the clock stops while the scope is paused |
| Decision provenance | actor and time only | channel, reason, echoed digest, brief digest, rejection record |
| Grant | does not exist | `grant-v1`: bounded, revocable, policy-version-bound, use-counted |
| Audit event | 8 columns; `task_id`/`step_id` but no `goal_id`; no sequence, no chain (`store.py:101-111`) | `goal_id`, monotonic `sequence`, `prev_hash`/`event_hash`, `policy_version`/`policy_digest` |
| Audit vocabulary | 108 kinds, none for policy, control, grants, budgets, uncertainty or attention (`events.py:24-137`) | 42 new kinds in ten namespaces |
| Audit reader | `list_events(task_id)` loads everything; the CLI truncates each detail to 120 characters (`store.py:1027-1039`; `cli.py:394-397`) | filtered, paginated, goal-linked decision chain with export and verification |
| Integrity | none; rows are mutable in the same SQLite file as the state they describe | hash chain + external head anchor; `arion audit verify` |

Nothing in this document changes the meaning of an existing field. Every v2 field is additive with a
default, so a v1 row rehydrates unchanged.

## 2. Entity model

```text
policy version ──1:N──► grant ──────────────► grant.consumed
      │                  (human-issued)
      │
      └──1:N──► approval request ──1:1──► action brief
                     │   │
                     │   └──1:N──► decision (approve | deny | revoke) ──► consumed (exactly once)
                     │
                     └──1:N──► audit events (request, brief, decision, rejection, consumption)

control command ──► control state ──► audit events (received, rejected, state.changed, observed)
attention item   ──► audit events (created, escalated, acknowledged, resolved)
uncertainty signal ──► audit events (raised, cleared) ──► attention item
audit event ──prev_hash──► audit event ──► head anchor
```

| Entity | Identity | Owner | Durable in |
|---|---|---|---|
| Policy version | `(policy_id, policy_version, policy_digest)` | owner | control store |
| Grant | `grant_id` | owner/approver (create: owner only) | control store |
| Approval request | `approval_id` | engine (created), human (decided) | `approval_requests` |
| Action brief | `approval_id` + `brief_digest` | engine | `approval_requests.brief` |
| Decision | `(approval_id, outcome, decided_at)` | human | `approval_requests` + audit |
| Control command | `command_id` | human | control store |
| Control state | scope + generation | control plane | control store |
| Attention item | `item_id` (+ `dedupe_key`) | engine | control store |
| Audit event | `id` + `sequence` | engine | `audit_events` (+ JSONL mirror) |

## 3. Approval record v2

### 3.1 Field groups

The full shape is [`approval-request-v2.schema.json`](schemas/approval-request-v2.schema.json).

| Group | Fields | Why |
|---|---|---|
| Identity (v1) | `approval_id`, `task_id`, `step_index`, `goal_id` | unchanged |
| Action (v1) | `capability`, `action`, `scope`, `risk`, `side_effects`, `resource_kind`, `resource`, `summary` | unchanged; `summary` stays system-generated |
| Requester (v1) | `requester_actor`, `actor_chain`, `params_keys` | unchanged; `params_keys` is retained but superseded by the manifest |
| Status (v1 + new) | `status`, `created_at`, `updated_at`, `decision_actor`, `decided_at`, `expired_at` | new statuses `revoked`, `cancelled`, `superseded`, `consumed` |
| Binding | `fingerprint_version`, `fingerprint_digest`, `payload_digest`, `payload_manifest[]`, `resources[]` | what the approval binds ([04 §3](04-action-brief-and-approval-binding.md)) |
| Explanation | `brief`, `brief_digest` | exactly what the human was shown; `brief_digest = sha256("arion-brief-v1\0" + canonical_json(brief))`, so "what was shown" is provable |
| Policy | `policy_version`, `policy_digest` | the approval was granted under this policy; a change supersedes it |
| Queue rules | `expires_at`, `suspended_by_control`, `grant_ineligible`, `confirm` | expiry, pause interaction, and the two facts that change how a human should decide |
| Decision provenance | `decision_channel`, `decision_reason`, `decision_fingerprint_digest` | who decided, how, why, and what they saw (O-16) |
| Consumption | `consumed_at`, `consumed_fingerprint_digest` | single use; proves that what executed is what was approved |
| Revocation | `revoked_at`, `revoked_by`, `revoke_reason` | an approved, unconsumed approval can be withdrawn |
| Closure | `superseded_by`, `close_reason` | why a request ended without a decision |

`payload_manifest[]` carries, per parameter: `name`, `type`, `bytes`, `digest`, `bound`, `preview_mode` and
an optional bounded `preview`. **The raw payload is never stored in the approval record.** It already
exists in the task snapshot; duplicating it would create a second copy of potentially sensitive content
with no benefit.

### 3.2 Statuses

`pending | approved | denied | expired | revoked | cancelled | superseded | consumed`. The transition
table and its atomicity rules are in [04 §4](04-action-brief-and-approval-binding.md). Two schema-level
rules matter for readers:

1. A status in the terminal set (`denied`, `expired`, `revoked`, `cancelled`, `superseded`, `consumed`) is
   never rewritten. A later decision attempt on a terminal request is rejected, not applied.
2. `consumed` is the only status that proves execution was authorized. `approved` means "authorized, not
   yet used".

### 3.3 Expiry and grace (O-06)

**[FACT]** Expiry is implemented but inert: the TTL defaults to `None` (`engine.py:159,208`) and the only
caller of `expire_stale_approvals()` in the repository is a demo script. An approval can therefore wait
forever, and a human who forgets a prompt has left a standing authorization in the queue.

**[PROPOSAL]**

| Rule | Detail |
|---|---|
| TTL is mandatory | `expires_at = created_at + approvals.ttl_seconds`; the policy schema bounds it to 60 s … 24 h |
| Sweeper | Runs on a timer inside every engine process (every `control_poll_interval_ms`, the same tick that re-reads control state) **and** once at startup, so a request that expired while the process was down is closed before anything can consume it |
| Grace for approved | `approved_grace_seconds` bounds how long an APPROVED, unconsumed request stays valid; on expiry → `EXPIRED` with `close_reason="grace_expired"` |
| Pause stops the clock | While the request's scope is paused, the remaining TTL is preserved; `suspended_by_control` names the command. Expiry resumes on resume |
| Expiry never executes | Expiry is a terminal, non-decision state; the task fails durably and a new request is required. Timeout is not consent |
| Audit | `approval.expired` (existing kind) plus `close_reason` in the record |

### 3.4 Decision provenance (O-16)

**[FACT]** The record says who decided and when. It does not say through which channel, why, or what the
human was shown.

**[PROPOSAL]** A decision stores `decision_channel ∈ {cli, api, ui}`, the bounded `decision_reason`
(never interpreted), and `decision_fingerprint_digest` — the digest the human echoed. The brief that was
rendered is stored with `brief_digest`. Together these answer four audit questions:

| Question | Field |
|---|---|
| Who decided? | `decision_actor` (authenticated principal) |
| How? | `decision_channel` |
| Why? | `decision_reason` |
| What were they shown? | `brief` + `brief_digest`; `decision_fingerprint_digest` proves the brief matched the request |
| Did what they saw match what ran? | `decision_fingerprint_digest == fingerprint_digest == consumed_fingerprint_digest` |

A rejected decision (digest mismatch, self-approval, wrong state, expired, paused, halted) is recorded as
an `approval.decision_rejected` audit event with the reason code; the request is unchanged.

### 3.5 Storage

New columns on `approval_requests`, all nullable or defaulted so the existing table and its readers keep
working:

```sql
ALTER TABLE approval_requests ADD COLUMN fingerprint_version   INTEGER NOT NULL DEFAULT 1;
ALTER TABLE approval_requests ADD COLUMN fingerprint_digest    TEXT;
ALTER TABLE approval_requests ADD COLUMN payload_digest        TEXT;
ALTER TABLE approval_requests ADD COLUMN payload_manifest      TEXT NOT NULL DEFAULT '[]';
ALTER TABLE approval_requests ADD COLUMN resources             TEXT NOT NULL DEFAULT '[]';
ALTER TABLE approval_requests ADD COLUMN brief                 TEXT;
ALTER TABLE approval_requests ADD COLUMN brief_digest          TEXT;
ALTER TABLE approval_requests ADD COLUMN expires_at            TEXT;
ALTER TABLE approval_requests ADD COLUMN policy_version        INTEGER;
ALTER TABLE approval_requests ADD COLUMN policy_digest         TEXT;
ALTER TABLE approval_requests ADD COLUMN grant_ineligible      INTEGER NOT NULL DEFAULT 0;
ALTER TABLE approval_requests ADD COLUMN confirm               TEXT NOT NULL DEFAULT 'none';
ALTER TABLE approval_requests ADD COLUMN decision_channel      TEXT;
ALTER TABLE approval_requests ADD COLUMN decision_reason       TEXT;
ALTER TABLE approval_requests ADD COLUMN decision_fingerprint_digest TEXT;
ALTER TABLE approval_requests ADD COLUMN consumed_at           TEXT;
ALTER TABLE approval_requests ADD COLUMN consumed_fingerprint_digest TEXT;
ALTER TABLE approval_requests ADD COLUMN revoked_at            TEXT;
ALTER TABLE approval_requests ADD COLUMN revoked_by            TEXT;
ALTER TABLE approval_requests ADD COLUMN revoke_reason         TEXT;
ALTER TABLE approval_requests ADD COLUMN superseded_by         TEXT;
ALTER TABLE approval_requests ADD COLUMN suspended_by_control  TEXT;
ALTER TABLE approval_requests ADD COLUMN close_reason          TEXT;
CREATE INDEX IF NOT EXISTS idx_approvals_status ON approval_requests(status, expires_at);
CREATE INDEX IF NOT EXISTS idx_approvals_goal   ON approval_requests(goal_id, created_at);
```

`idx_approvals_status(status, expires_at)` is what makes the sweeper and the "what is pending?" query
cheap; `idx_approvals_goal` is what makes the goal view possible. The store's conditional-transition
helpers (ADR-038/ADR-044) are reused unchanged: every new transition is a compare-and-set on the expected
status.

## 4. Grant record

A grant is a bounded, revocable pre-authorization that converts `require_approval → allow` and nothing else
([02 §5.2](02-autonomy-levels-and-permission-model.md)). Schema:
[`grant-v1.schema.json`](schemas/grant-v1.schema.json); example:
[`grant-drafts-write.json`](examples/grant-drafts-write.json).

| Field | Rule |
|---|---|
| `grant_id`, `created_at`, `created_by`, `reason` | created by a `user` principal; `reason` required |
| `policy_version`, `policy_digest` | a grant is valid only under the policy version it was issued under; any policy change invalidates every grant |
| `scope` | `global`, `goal` (with `goal_id`) or `task` (with `task_id`) |
| `capability`, `action`, `required_scope` | exact match |
| `boundary` | one per resource kind; must be a **subset** of the ceiling boundary for that kind |
| `param_constraints[]` | per bound parameter: `max_bytes`, `prefix`, `in`, `exact`, `bool`. A grant that constrains every bound parameter with `exact` is a standing approval, not a grant, and is refused |
| `max_uses`, `uses` | required; charged at execution |
| `expires_at` | required; ≤ `grants.max_ttl_seconds` |
| `allow_irreversible` | `const false` |
| `suspend_on_uncertainty` | `const true` |
| `status` | `active`, `suspended`, `expired`, `revoked`, `exhausted`, `invalidated` |
| `grant_digest` | `sha256("arion-grant-v1\0" + canonical_json(grant without grant_digest))` — what the human saw when they created it |

A grant does not carry a payload. `content` can only be constrained by `max_bytes` (and optionally a
`prefix`), which is the mechanical form of "a grant authorizes *where* and *how much*, never *what*".

Every use emits `grant.consumed` with the request's `fingerprint_digest`, and the brief for the granted
action is still generated and stored (as `approval.brief.generated` with `grant_id` in the detail), so the
audit shows exactly what ran under the grant.

## 5. Audit event v2

### 5.1 Additive fields

Schema: [`audit-event-v2.schema.json`](schemas/audit-event-v2.schema.json).

| Field | Today | v2 | Why |
|---|---|---|---|
| `id`, `ts`, `kind`, `actor`, `success`, `detail`, `task_id`, `step_id`, `work_id` | yes | unchanged | — |
| `goal_id` | only inside `detail` for goal kinds | first-class column | "what happened to this goal?" is the most common oversight query and today needs a full scan with JSON parsing |
| `sequence` | none | monotonic integer per installation | detects deletion and reordering; gives every event a stable citation |
| `prev_hash` | none | 64 hex (zeros for the first event) | chain link |
| `event_hash` | none | 64 hex | tamper evidence |
| `policy_version`, `policy_digest` | none | nullable | which ceiling was in force when the event was written |
| `actor_kind` | none | `user`, `agent`, `service`, `system` | distinguishes a human decision from a system-side transition without parsing actor strings |

`AuditEvent.__post_init__` validates `kind` against `EVENT_KINDS` (`events.py:331-337`); the new kinds are
added to that tuple, so an unknown kind still fails closed at construction.

### 5.2 New event kinds

**[FACT]** The current vocabulary has no `policy.*`, `control.*`, `grant.*`, `budget.*`, `uncertainty.*`,
`attention.*` or `api.*` kind. The following 42 kinds in ten namespaces are proposed. Names follow the existing
`<domain>.<noun>.<verb>` convention.

| Namespace | Kinds | Count |
|---|---|---|
| `policy.*` | `policy.loaded`, `policy.changed`, `policy.rejected`, `policy.mismatch` | 4 |
| `control.*` | `control.command.received`, `control.command.rejected`, `control.state.changed`, `control.observed`, `control.read_failed`, `control.halt.set`, `control.halt.cleared`, `control.lease.renewed`, `control.lease.expired` | 9 |
| `approval.*` (new) | `approval.revoked`, `approval.consumed`, `approval.cancelled`, `approval.superseded`, `approval.brief.generated`, `approval.payload_revealed`, `approval.decision_rejected` | 7 |
| `grant.*` | `grant.created`, `grant.consumed`, `grant.revoked`, `grant.expired`, `grant.suspended`, `grant.denied` | 6 |
| `budget.*` | `budget.charged`, `budget.soft_exceeded`, `budget.hard_exceeded` | 3 |
| `uncertainty.*` | `uncertainty.raised`, `uncertainty.cleared` | 2 |
| `denial.*` | `denial.recorded`, `denial.suppressed` | 2 |
| `attention.*` | `attention.created`, `attention.escalated`, `attention.acknowledged`, `attention.resolved` | 4 |
| `oversight.*` | `oversight.friction.raised`, `oversight.friction.lowered`, `oversight.review.sampled`, `oversight.review.completed` | 4 |
| `api.*` | `api.auth.failed` | 1 |

Rules that keep the vocabulary honest:

1. **A kind is emitted where the fact is established, not where it is noticed.** `control.observed` is
   emitted by the process that stops at a boundary, not by the command issuer — this is exactly the gap
   O-12 describes.
2. **No kind is named for a UI surface.** `attention.*` describes a durable item, not a delivery attempt;
   delivery state lives on the item.
3. **A kind is never reused for a different fact.** `approval.expired` keeps its meaning; the new
   `close_reason` distinguishes TTL from grace.
4. **New kinds are not webhook-eligible by default.** Eligibility remains an explicit allowlist
   (`notifications/eligibility.py:26-51`); [07](07-notifications.md) says which of these become eligible.

### 5.3 Integrity chain

```text
event_hash = sha256(b"arion-audit-v1\0" + canonical_json(event without event_hash))
```

where the hashed object includes `prev_hash`. `canonical_json` is the encoding defined in
[04 §3.3](04-action-brief-and-approval-binding.md). The first event has `prev_hash = "0" * 64`.

| Property | What it detects | What it does not detect |
|---|---|---|
| Modification of any field | recomputed hash differs | — |
| Deletion of an event in the middle | the next event's `prev_hash` no longer matches, and `sequence` has a gap | — |
| Insertion or reordering | `prev_hash`/`sequence` mismatch | — |
| Truncation of the tail | nothing, without an anchor | **tail truncation** — only an external head anchor detects it |
| Rewrite of the whole chain | nothing, without an anchor | a wholesale rewrite by someone who can recompute every hash |

**Head anchor.** Every N events (N = 100 by default) and on every clean shutdown, the control plane writes
a head record `{sequence, event_hash, ts, policy_digest}` and `head_hash = sha256("arion-audit-head-v1\0"
+ canonical_json(head))`. **[OPEN]** Where the anchor lives is the one decision that determines whether
the chain is worth anything: a file the agent's process can write proves nothing; a git commit, a
remote append-only log, or a file on a different trust boundary does. Until that is decided, the chain is
tamper-*evident against accident and casual edit*, not against a capable adversary with file access.

**Verification.** `arion audit verify [--from-sequence N] [--anchor <file>]` recomputes every hash, checks
`sequence` continuity and `prev_hash` linkage, and compares the final head with the anchor. Output names
the first broken link and the kind of break. Verification is read-only and never repairs.

**Cost.** One SHA-256 over a small JSON object per event. The engine already does more work per event than
that (a SQLite insert in WAL mode).

### 5.4 Sinks

**[FACT]** SQLite is a required sink and JSONL is a best-effort mirror (`bootstrap.py:88-93`); the
`EventLogger` isolates best-effort failures and fails closed on required ones (`events.py:407-461`).

**[PROPOSAL]** The chain is computed in the required sink's transaction, so `sequence` and `prev_hash`
cannot interleave across processes (a single `BEGIN IMMEDIATE` around "read head, insert event").
Best-effort mirrors copy the already-chained event; they never compute hashes. The new
`attention` sink is **required** for the kinds that create attention items: if an `attention.created` row
cannot be written, the step that produced it fails closed — an unrecorded urgent condition is a hidden
condition.

### 5.5 Retention

**[FACT]** ADR-019 forbids pruning audit history. That rule stands. Two consequences are accepted:

1. `audit_events` grows without bound; operators need disk monitoring. That is a deployment concern, not a
   reason to prune.
2. The chain must remain verifiable across the whole history, so the anchor cadence and the verification
   start point must be recorded with the first event.

Approval briefs contain bounded previews, which may include sensitive text. **[OPEN]** Whether a brief may
be redacted after the fact (and how that interacts with `brief_digest`) is unresolved; see
[04 §9](04-action-brief-and-approval-binding.md).

## 6. The decision chain

### 6.1 The question

The oversight system exists to answer, for any effect on the world: **what happened, why was it allowed,
who allowed it, what were they shown, and how sure are we that it worked?** Today none of those five is
answerable without reading raw rows.

### 6.2 The join

For a step, the chain is assembled from six sources:

| # | Source | Gives |
|---|---|---|
| 1 | `permission.checked` / `permission.denied` | the decision, the rule that fired, the policy version |
| 2 | `approval.requested` + `approval_requests` row | the request, the binding, the brief |
| 3 | `approval.granted` / `denied` / `revoked` / `decision_rejected` | the human decision and its provenance |
| 4 | `approval.consumed` | the single-use claim, with the digest that was executed |
| 5 | `step.started`, `capability.executed`, `mutation.*`, `verification.*`, `step.completed` | what ran and what evidence supports "done" |
| 6 | `grant.consumed`, `budget.charged`, `uncertainty.*`, `control.observed` | the context that changed the decision |

### 6.3 Rendered example

```text
$ arion audit explain task_dbce6327f5d4 --step 0

STEP 0  filesystem.write/write  →  notes/todo.md
  outcome      succeeded        assurance: outcome        2026-12-03T16:57:31Z

  WHY ALLOWED
    policy      owner-writing v1  sha256:9a523266…   level A2
    decision    require_approval  (rule 11: side_effects "mutating", risk "high")
    approval    approval_ef6ab926b21b  APPROVED → CONSUMED
    decided by  user:owner via cli at 16:57:29Z   reason: —
    shown       brief sha256:…  echo sha256:e2b6db26…  == bound sha256:e2b6db26…  ✓
    grant       none            budget: mutations_per_hour 1/10 (soft 10, hard 30)

  WHAT RAN
    payload     sha256:18823700…  (content 16 B, overwrite false, path 13 B)
    consumed    sha256:e2b6db26…  == approved sha256:e2b6db26…  ✓
    events      step.started → capability.executed → mutation.succeeded → verification.passed
    evidence    write_verified: reported size 16 == UTF-8 length of payload

  CONTEXT
    uncertainty none       control: running       prior denials: none

  EVIDENCE
    events 4  (sequence 412–415, chain verified to head 415)
```

### 6.4 Filters

The reader must support, at minimum: `--goal`, `--task`, `--step`, `--kind` (glob), `--actor`,
`--since`/`--until`, `--success`, `--approval`, `--resource` (by fingerprint), `--policy-version`,
`--sequence-range`, `--limit`/`--cursor`. **[FACT]** `list_events(task_id=None)` has exactly one filter and
no limit (`store.py:1027-1039`); the CLI prints every row. A paginated query with an index on
`(goal_id, sequence)` and `(kind, ts)` is a contained change in the store layer.

## 7. Export and verification

```text
arion audit export --goal <id> --format jsonl > goal.jsonl
arion audit export --since 2026-12-01 --format jsonl | arion audit verify --stdin
```

The export is newline-delimited `audit-event-v2` objects in sequence order, each carrying its chain
fields, plus a final head record. The export contains no payload bodies and no secrets; `detail` is the
same bounded, sanitized projection the audit already uses (`error_boundary.sanitize_error_text`).

An export is self-verifying only up to its own head: it proves internal consistency, not completeness.
Completeness requires the external anchor (§5.3).

## 8. Migration and compatibility

| Step | Effect |
|---|---|
| 1. Add columns with defaults; ship the reader with filters and pagination | v1 rows rehydrate; `fingerprint_version = 1`; no behavior change |
| 2. Add chain fields; start a new chain segment at the migration event | historical rows have `sequence`/`event_hash` null and are reported as "unchained" by `verify` |
| 3. Add new event kinds | emitters opt in one at a time; `EVENT_KINDS` grows; webhook eligibility unchanged |
| 4. Fence v1 approvals | PENDING v1 → EXPIRED, APPROVED-unconsumed v1 → REVOKED, `close_reason="fingerprint_version_upgrade"` ([04 §3.4](04-action-brief-and-approval-binding.md)) |
| 5. Enable TTL | requires a policy; with no policy there is no TTL, and `arion policy show` says so |

There is no step at which an approval, a grant or an audit row is rewritten in place.

## 9. Invariants

| # | Invariant |
|---|---|
| D1 | Every `require_approval` decision produces exactly one request, one brief and one `approval.requested` event |
| D2 | A terminal approval status is never rewritten |
| D3 | `consumed` implies `consumed_fingerprint_digest == fingerprint_digest == decision_fingerprint_digest`, or the step is covered by a grant whose bounds contain the executed request |
| D4 | Every request has a non-null `expires_at` under a v2 policy; expiry never authorizes |
| D5 | The stored brief is the brief that was rendered; `brief_digest` matches it |
| D6 | A rejected decision changes no state and is audited |
| D7 | A grant is valid only under its issuing policy version; a policy change invalidates every grant |
| D8 | Every audit event has a monotonic `sequence` and a `prev_hash`; `event_hash` is recomputable |
| D9 | A broken chain link is reported, never repaired |
| D10 | An attention item that cannot be written fails the step that produced it |
| D11 | No raw payload is stored in the approval record, the brief, the audit detail or the export |
| D12 | Audit history is never pruned (ADR-019) |

## 10. Open questions

1. **[OPEN] Anchor location.** The chain's value depends on where the head anchor lives (§5.3). Options:
   a file outside the data directory with restrictive permissions, a git repository the agent cannot push
   to, or a remote append-only log. The first is cheap and weak; the third is strong and adds a dependency
   this project does not currently have.
2. **[OPEN] Chain across processes.** SQLite's `BEGIN IMMEDIATE` serializes writers, so a single database
   gives a single chain. A deployment with separate databases per process needs a different design, and
   this document does not provide one.
3. **[OPEN] `detail` size bound.** Details are JSON blobs with no size limit today. A per-kind bound would
   make the chain cheap and the export predictable, but could drop evidence that matters for an
   investigation.
4. **[OPEN] Brief retention vs privacy.** See [04 §9](04-action-brief-and-approval-binding.md); a brief may
   contain a payload preview that the owner would not want retained indefinitely.
5. **[OPEN] Should `permission.checked` carry the full request?** It already carries a typed projection
   (`events.py:207-328`). Adding the fingerprint digest would make the decision directly joinable to the
   approval without a lookup, at the cost of one more field in a high-volume event.
