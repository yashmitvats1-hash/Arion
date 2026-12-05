# 01 — Audit of existing user authorization and control mechanisms

- **Date:** 2026-12-03 · **Baseline:** `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` · **Status:** audit only
- Labels: **[FACT]** observed in code (cited) or measured by a probe · **[PROPOSAL]** · **[OPEN]**

## 1. Scope and method

This audit covers every mechanism by which a human currently authorizes, observes, limits or stops Arion:
identity, policy, capability declarations, the approval queue and its interfaces, notifications, pause /
cancel / shutdown, and the audit trail. It reads the code at the baseline commit and reports three
read-only probe results. It does not re-run the independent security audit (PR #21) and does not dispute it;
where a confirmed defect from that audit matters to oversight, it is cited by finding ID.

Three probes were run (throwaway scripts, temporary directories, no repository change):

```bash
# Probe 1 — what does the shipped policy decide for every registered action?
python3 - <<'PY'
import sys, tempfile, os; sys.path.insert(0, ".")
from arion.bootstrap import build_engine
from arion.orchestration.authz import AuthorizationRequest
from arion.orchestration.resource_set import resolve_resources
tmp = tempfile.mkdtemp()
eng = build_engine(db_path=os.path.join(tmp, "a.db"), sandbox_root=tmp, memory=False, cognition=False)
for cap in eng.registry.capabilities_summary():
    for a in cap["actions"]:
        spec = eng.registry.action_spec(cap["name"], a["name"])
        params = {k: ("notes.txt" if k == spec.resource_param and spec.resource_kind != "url"
                      else "https://example.com/x" if k == spec.resource_param else "x")
                  for k in (spec.param_schema or {})}
        req = AuthorizationRequest(actor=eng.actor, task_id="t", step_index=0, capability=cap["name"],
                                   action=a["name"], scope=spec.required_scope, params=params,
                                   resource=params.get(spec.resource_param), resource_kind=spec.resource_kind,
                                   risk=spec.risk, side_effects=spec.side_effects,
                                   resources=resolve_resources(spec, params))
        d = eng.policy.decide(req)
        print(f"{cap['name']}/{a['name']:<9} {d.outcome.value:<17} {d.reason}")
eng.shutdown()
PY
```

Probes 2 and 3 are the same shape as `scripts/demo_adr019_write_approval.py` (real engine, real queue,
write-enabled policy) and print `ApprovalRequest.to_dict()` and two fingerprints.

## 2. The shipped configuration, measured

**[FACT]** `arion` CLI commands build the engine through `build_engine()` with no policy argument
(`cli.py:341-351`), so the shipped policy is the bootstrap default (`bootstrap.py:126-131`):
`allowed_scopes={"filesystem:read","git:read"}`, `risk_deny={"high"}`, `risk_approve={"medium"}`, one
boundary (`filesystem:path` → `RelativePathBoundary`). Probe 1 result:

| Action | Scope | Risk | Side effects | Reversible | Retry-safe | Shipped decision | Reason |
|---|---|---|---|---|---|---|---|
| `filesystem.read/read` | `filesystem:read` | low | read_only | yes | yes | **allow** | allowed |
| `filesystem.read/list` | `filesystem:read` | low | read_only | yes | yes | **allow** | allowed |
| `filesystem.search/search` | `filesystem:read` | low | read_only | yes | yes | **allow** | allowed |
| `git.log/log` | `git:read` | low | read_only | yes | yes | **allow** | allowed |
| `git.log/branches` | `git:read` | low | read_only | yes | yes | **allow** | allowed |
| `http.get/get` | `http:get` | low | read_only | yes | yes | **deny** | scope not permitted (no `url` boundary) |
| `filesystem.write/write` | `filesystem:write` | high | mutating | no | no | **deny** | scope not permitted |
| `filesystem.append/append` | `filesystem:write` | high | mutating | no | no | **deny** | scope not permitted |

**Consequences for oversight**

1. **[FACT]** In the shipped CLI, **no action can ever produce `require_approval`**. No registered action is
   medium risk; the only high-risk actions are denied by scope before the risk rules are reached
   (`authz.py:290-326`). The approval queue, the approval API, the approval CLI and the approval webhooks are
   therefore exercised only by tests, demo scripts and custom-policy embeddings. This is a correct fail-closed
   default, and it also means the human-approval path has never been operated by a human in the shipped
   product.
2. **[FACT]** A write-enabled deployment is a *custom policy object* constructed in application code
   (`scripts/demo_adr019_write_approval.py:88-95` is the reference). There is no policy file, no policy
   version, no policy-change record and no way for an operator to see which rules are in force.

## 3. Identity and delegation

| Mechanism | Status | Evidence |
|---|---|---|
| Delegation chain (`user → agent → sub-agent`), matchable by policy | **Implemented** | `Actor` with `hierarchy`/`chain`/`delegated()` (`authz.py:44-88`); `ResourcePolicy` matches any chain element (`authz.py:300-307`) |
| Human principal in the shipped engine | **Absent** | `self.actor = actor or Actor.agent("system")` (`engine.py:193`); probe 1 printed `Actor(kind='agent', name='system', hierarchy=())`, chain `('agent:system',)` |
| Identity of the human who decides | **Free text** | CLI `--actor` is documented "audit only; never changes authorization identity" (`cli.py:204,208,222,226,240`); the API records `actor.id` from the token (`approval_api.py:111-127`) |
| Approver authentication | **Implemented, bearer only** | `TokenRegistry` with constant-time comparison over two env surfaces (`api_authz.py:36-152`); single enforcement point `authorize()` (`api_authz.py:167-189`) |
| Approver privilege separation | **Partial** | `APPROVER` vs `ADMIN`, admin implies approver, empty admin map fails closed (`api_authz.py:44-57,167-189`). **No read-only/auditor tier.** |
| Approver must be a human | **Not enforced** | `_parse_token_map` accepts any `kind` (`api_authz.py:70-92`), so `ARION_API_TOKENS=secret:agent:arion` is a valid approver credential |
| Self-approval prevention | **Absent** | `resolve_approval_request(approval_id, outcome, actor)` accepts any `actor` string and never compares it with `req.actor_chain` (`engine.py:2334-2404`) |
| Transport security | **Not provided** | `ThreadingHTTPServer` is plain HTTP (`approval_api.py:7`); ADR-058 records that TLS is the deployer's responsibility |

## 4. Policy layer

**[FACT]** `ResourcePolicy.decide()` is a deterministic, fail-closed, first-match pipeline
(`authz.py:290-326`): identity → scope allowlist → scope denylist → resource boundary (every declared role,
`authz.py:328-388`) → risk deny → risk approve → allow. A resource-sensitive action with no configured
boundary is denied. The `PolicyOutcome` vocabulary is exactly `{allow, deny, require_approval}`
(`authz.py:91-95`) and `PolicyDecision` carries seven fields (`authz.py:130-150`).

What the layer cannot express today, and therefore what an oversight design has to add:

- **No class ceiling.** Permission is granted per *scope string*, so a new capability is denied until an
  operator remembers to add its scope. A class ceiling ("only `read_only` actions at this level") would deny
  a new mutating capability automatically.
- **No obligations.** An `allow` decision cannot carry "notify", "explain", "audit at level X" or "charge
  against budget Y". Notification and explanation are hard-coded downstream of specific outcomes.
- **No budgets, grants, expiry or denial memory.** Every decision is a pure function of one request.
- **No version or provenance.** The policy is a constructor argument. `EVENT_KINDS` (108 kinds,
  `events.py:24-137`) contains no `policy.*` kind, so a policy swap is invisible in the audit trail, and
  `permission.checked` records the rule's *reason string* but not which policy version produced it
  (`events.py:207-328`).
- **Open taxonomies.** `ActionSpec.risk` and `side_effects` are free strings; `validate_capability_declaration`
  checks presence, not vocabulary (`registry.py:229-328`). An unknown value fails open (F11).

## 5. Capability declarations

**[FACT]** `ActionSpec` (`registry.py:69-215`) is the authoritative metadata source and already carries
almost everything an oversight system needs: `required_scope`, `risk`, `side_effects`, `reversible`,
`idempotent`, `retry_safe`, ordered `resources` roles, `param_schema`, `default_verification` and
`security_relevant_params`. `resolve_verification_policy` makes the registry, not the plan, authoritative for
mutation verification (`registry.py:405-471`). ADR-062 refuses an unreadable declaration at registration.

Gaps that matter for control:

- **[FACT]** `security_relevant_params` is an **opt-in** binding list. `filesystem.write` declares only
  `overwrite` (`write.py:56`), so `content` is unbound (F07, re-measured in §8).
- **[FACT]** There is no declaration of **payload preview policy**, **egress class** (does the action send
  anything to a third party?), **sensitivity** of a resource, or **assurance level** of the verification
  policy. `KNOWN_VERIFICATION_POLICIES` (`registry.py:383-391`) mixes shape checks (`non_empty`,
  `schema_keys`) with outcome checks (`write_verified`, `append_verified`) in one flat set.
- **[FACT]** No capability declares `irreversible`; `filesystem.move` does not exist.

## 6. Approval: queue, decision, expiry

**[FACT]** The approval machinery is the strongest part of the existing control surface.

| Property | Status | Evidence |
|---|---|---|
| Seam between policy and human decision | Implemented | `ApprovalHandler` protocol; `PendingApprovalHandler` default (`authz.py:221-236`; `engine.py:192`) |
| Durable, restart-safe queue | Implemented | `ApprovalRequest` (`state/approvals.py:38-96`); table `approval_requests` (`store.py:112-135`); one request per task/step/fingerprint (`engine.py:2635-2675, 4414-4576`) |
| Atomic decision with task state | Implemented | `commit_approval_decision` (`store.py:1187`; ADR-038) via `_apply_approval_status` (`engine.py:2427-2530`) |
| Fail-closed resolution | Implemented | unknown id, conflicting state, superseded plan, terminal goal, step mismatch all raise or deny (`engine.py:2334-2404`) |
| Live re-authorization at resume | Implemented | approved record honoured only if the *current* fingerprint matches (`engine.py:4414-4457`); repeated after a lock wait (`engine.py:1286-1360`) |
| Expiry | Implemented but **off by default** | `approval_ttl_seconds` default `None` (`engine.py:159,208`); `expire_stale_approvals()` has **no production caller** (only `scripts/demo_adr019_write_approval.py:261`) |
| Revocation of a granted approval | **Absent** | a second decision that conflicts with a committed one raises (`engine.py:2356-2362`); nothing transitions `APPROVED` to anything else |
| Single-use consumption | **Implicit** | nothing marks an approval as consumed; there is no atomic "claim" between the approval check and the capability call (`engine.py:4456-4470` → `4719-4790`) |
| Decision provenance | Partial | `decision_actor`, `decided_at`, `expired_at` (`state/approvals.py:55-58`); no channel, no reason, no record of what the human was shown |
| Non-human approval | Possible, unmarked | `AutoApproveHandler` is a public export (`orchestration/__init__.py:8,27`); its decisions are recorded with `actor="system"` (`engine.py:4476-4486`) and are indistinguishable from a system-side grant |
| Separation of approval record fidelity | Known defect | `_mirror_from_request` (scalar) vs `_append_approval_record` (full role view) — recorded and deferred in ADR-063 |

## 7. What the operator is shown today

Probe 2 queued a real `filesystem.write` approval (`path=notes.txt`, `content="ORIGINAL-PAYLOAD"`,
`overwrite=false`) through the real engine. This is the complete durable record, and it is byte-for-byte what
`GET /api/v1/approvals/<id>` returns (`approval_api.py:129-167`):

```json
{
  "approval_id": "approval_ef6ab926b21b",
  "task_id": "task_dbce6327f5d4", "step_index": 0, "goal_id": "goal_07640f04f471",
  "capability": "filesystem.write", "action": "write",
  "scope": "filesystem:write", "risk": "high", "side_effects": "mutating",
  "resource_kind": "filesystem:path", "resource": "notes.txt",
  "summary": "filesystem.write/write on notes.txt (scope=filesystem:write, risk=high)",
  "status": "pending",
  "requester_actor": "agent:system", "actor_chain": ["agent:system"],
  "params_keys": ["content", "overwrite", "path"],
  "fingerprint": {
    "capability": "filesystem.write", "action": "write", "scope": "filesystem:write",
    "risk": "high", "side_effects": "mutating", "resource_kind": "filesystem:path",
    "security_relevant_params": {"overwrite": false},
    "resource": "notes.txt",
    "resource_fingerprint": "ba1adc02bdfca66c5ae41532874ac612b4e9cf1b92a09fdef59d8c64b887a3d2",
    "resource_redacted": false
  },
  "decision_actor": null, "decided_at": null, "expired_at": null,
  "created_at": "2026-12-03T16:57:24.350062+00:00", "updated_at": "2026-12-03T16:57:24.350068+00:00"
}
```

`arion approvals show` renders exactly this minus the fingerprint (`cli.py:1131-1148`):

```text
approval approval_ef6ab926b21b: pending
  filesystem.write/write on notes.txt
  scope=filesystem:write risk=high side_effects=mutating
  resource_kind=filesystem:path
  task=task_dbce6327f5d4 step=0 goal=goal_07640f04f471
  summary: filesystem.write/write on notes.txt (scope=filesystem:write, risk=high)
  requester=agent:system chain=['agent:system']
  created_at=2026-12-03T16:57:24.350062+00:00
```

**What a human cannot learn from this record** — every one of which is needed for an informed decision:

| Missing | Why it matters |
|---|---|
| The payload (`content`), its size, or any digest of it | The decision is "write *something* to notes.txt" |
| That the action is **not reversible** and **not retry-safe** | These are declared (`write.py:46-47`) and are the two most decision-relevant facts |
| The verification rule that will judge success, and what evidence it uses | The human cannot know what "done" means |
| What happens on approve / deny / timeout / failure | No consequence is stated; timeout behaviour is invisible (and TTL is `None`) |
| Why approval is required (which rule fired, under which policy) | Only `risk=high` is shown |
| The goal text, the plan, and the other steps | No way to judge whether this step serves the goal |
| Whether the resource already exists, or is sensitive | No context about the target |
| Prior decisions on this goal, or a diff against a previous approval | A changed request looks identical to a new one |
| Uncertainty signals (planner fallback, earlier verification failure) | The human cannot calibrate trust |
| Which roles exist (multi-resource) | ADR-063 records this as deferred: the operator is shown the primary role only |

## 8. What an approval binds today

**[FACT]** Probe 3 recomputed the canonical fingerprint for the same request with
`content="ORIGINAL-PAYLOAD"` and with `content="SUBSTITUTED-PAYLOAD"`:

```text
fingerprint(original) == fingerprint(substituted): True
```

The fingerprint is `{capability, action, scope, risk, side_effects, resource_kind,
security_relevant_params (declared names only), resource, resource_fingerprint, resource_redacted}`
(`engine.py:4646-4677`). `_fingerprint_matches` accepts the current shape **or** the pre-ADR-037 legacy shape
that stores the exact resource (`engine.py:4679-4694`).

Three binding gaps follow, in increasing severity:

1. **Payload** — content is unbound (F07). An approval survives a payload substitution, including across a
   restart, because the task snapshot holds the params and the fingerprint does not cover them.
2. **Roles** — for a multi-resource action the fingerprint covers the primary role only, so `a→b` and `a→c`
   collide (ADR-063 D2; design note §1). The normative fix (ordered per-role presentation, included only
   when `len(resolved) > 1`) is designed but not implemented.
3. **Policy** — the fingerprint does not include the policy version or digest. A boundary can be narrowed
   after approval; the live re-authorization at resume will then deny (good), but the record cannot show that
   the approval was granted under a different policy.

## 9. Notifications

**[FACT]** Webhook notifications are disabled by default, require an HTTPS origin allowlist, and deliver a
curated allowlist of **11** event kinds: Tier 1 `approval.requested|queued|expired`,
`goal.approval.pending|expired`; Tier 2 `approval.granted|denied`, `goal.approval.granted|denied`,
`goal.blocked|unblocked` (`eligibility.py:26-51`). Each kind has an explicit detail projection that omits
reasons, model output, tool arguments and error strings (`payload.py:53-84`). The outbox sink is registered
`required=False` so notification can never fail a task (`bootstrap.py:196-205`).

**Gap:** of the 108 audit kinds, the 25 that describe failures, refusals and degradation —
`permission.denied`, `verification.failed`, `verification.refused`, `mutation.failed`,
`mutation.requires_recovery`, `recovery.required`, `plan.validation.failed`, `model.fallback`,
`capability.unavailable`, `mutation.lock.timeout`, `scheduler.abandoned`, `error`, … — are **not**
deliverable. There is no local inbox, no severity model, no escalation and no delivery receipt. A human who
does not poll the CLI learns nothing.

## 10. Pause, resume, cancel, shutdown

| Control | Status | Evidence and limits |
|---|---|---|
| Pause one goal | Implemented, durable | `GoalManager.pause/resume` (`cognition/goals.py:339-343`); `goals pause` CLI (`cli.py:193-200`); engine observes PAUSED at ~15 boundaries and **fails closed** if the goal cannot be read (`engine.py:2267-2293`) |
| Pause semantics | Bounded | ADR-047: no new capability invocation begins; **in-flight capability code is not preemptible**; nothing is rolled back; planner work is discarded |
| Pause audit | Incomplete | the pause *commit* is audited (`goal.state.changed`, `cognition/goals.py:297-304`), but the engine's *observation* of pause at a boundary emits nothing (`engine.py:3084-3086, 3648-3649, 4405-4406`) |
| Task-level pause | Absent | `TaskStatus` has no paused state (`state/models.py:25-33`) |
| Global pause | Absent | — |
| Cancel one goal | Implemented, terminal | `GOAL_TRANSITIONS` (`state/models.py:253-266`); a FAILED goal can be reactivated, a CANCELLED one cannot |
| Stop a running process | Implemented, process-local | `engine.shutdown()` drains the scheduler, cancels this scheduler's QUEUED rows, unregisters, closes owned stores (`engine.py:1527-1568`); idempotent |
| Cross-process stop | Absent | other engine processes are untouched; scheduler registry rows of live peers are never modified (ADR-026) |
| Emergency shutdown | Absent | no kill switch, no durable halt flag, no `SIGTERM` handler (repository grep: only `KeyboardInterrupt` in two CLI watch loops) |
| Restart behaviour | Reclaims, does not remember a stop | `scheduler_reclaim_on_start=True` (`engine.py:173,284-296`; `cli.py:350`): a restart reclaims stale RUNNING leases and abandons dead schedulers' queues. Nothing records that an operator stopped the system |
| Approval state under pause/stop | Untouched | pending approvals neither freeze nor expire on pause; a stop does not close them |
| Recovery gate | Implemented | a failed non-retry-safe mutation creates a durable `MutationRecovery` that blocks the goal until acknowledged; acknowledgement never authorizes (`state/recovery.py:1-31`) |

## 11. Audit trail and observability

**[FACT]** The vocabulary is broad and disciplined: 108 canonical kinds (`events.py:24-137`), a typed
authorization-detail contract with a schema version and resource presentation (`events.py:207-328`), and
required vs best-effort sink semantics (`events.py:407-461`). SQLite is a required sink; JSONL is a
best-effort mirror (`bootstrap.py:88-93`). ADR-019 forbids pruning audit history.

What is missing for oversight:

- **No reader.** `list_events(task_id=None)` loads every row with no kind, goal, actor, time or limit filter
  (`store.py:1027-1039`); `arion events` prints `str(detail)[:120]` (`cli.py:394-397`). There is no joined
  "decision chain" view, no export, and no way to ask "what happened to this file?".
- **No goal linkage.** `audit_events` has `task_id`/`step_id` but no `goal_id` column (`store.py:101-111`);
  goal-scoped events carry it only inside `detail`.
- **No integrity.** Rows live in the same mutable SQLite file as the state they describe; there is no hash
  chain, no append-only trigger, no signature and no external anchor. An operator with file access can
  rewrite history and the system cannot detect it.
- **No control or policy vocabulary.** No `policy.*`, `control.*`, `grant.*`, `budget.*`, `uncertainty.*` or
  `attention.*` kinds exist.
- **Actor is coarse.** `AuditEvent.actor` defaults to `"system"` (`events.py:331-337`); the authorization
  actor and chain appear only inside the typed authorization detail.

## 12. Uncertainty, errors and false success

**[FACT]** Arion records enough to *detect* uncertainty but exposes none of it to a human:

- planner provenance is recorded (`plan.produced` detail `source` ∈ `deterministic|model|stored`,
  `engine.py:3944,4066-4072`); a model failure that falls back to the deterministic planner emits
  `model.fallback`;
- verification strength varies from shape checks to outcome checks (`registry.py:383-391`) and is not
  reported as an assurance level;
- a step may be **skipped** on memory guidance and the task still completes (`task.completed` detail
  `skipped_steps`, `engine.py:3655-3660`) — F03;
- an unsupported mutation intent can complete as a read — F01/F02; an HTTP 500 can verify as a successful
  fetch — F04; non-finite tool output is accepted — F12.

There is no abstention path, no "I could not verify this" surface, and no rule that uncertainty should
restrict what the agent may do next. **[PROPOSAL]** §7 of [02] and §3 of [07] introduce an explicit
uncertainty signal that suspends grants and forces approval.

## 13. Control-plane surfaces

**[FACT]** The HTTP surface has two privilege levels and two resource families: approvals (APPROVER) and
webhook administration (ADMIN) (`webhook_api.py:124`, `approval_api.py:111-127`). There is **no** endpoint
for pause, resume, stop, halt, recovery acknowledgement, policy inspection, audit query or attention items.
Authentication failures (401/403) are returned but not audited. `GET /api/v1/approvals` returns every row
without pagination (`approval_api.py:141-147`), unlike the webhook surface.

## 14. Findings

Severity: **H** = a human can be misled or a control can fail in a way that matters at A2+; **M** = material
gap in transparency or operability; **L** = hygiene.

| ID | Finding | Sev | Evidence | Design response |
|---|---|---|---|---|
| O-01 | Approval is not bound to the payload | H | §8; F07 | [04 §3](04-action-brief-and-approval-binding.md) payload manifest + fingerprint v2 |
| O-02 | The operator is shown no payload, reversibility, verification, consequence, context or expiry | H | §7 | [04 §2](04-action-brief-and-approval-binding.md) action brief |
| O-03 | No human principal in the authorization model; approver identity is free text; any token kind may approve; self-approval is possible | H | §3 | [02 §3](02-autonomy-levels-and-permission-model.md), [04 §5](04-action-brief-and-approval-binding.md) |
| O-04 | A granted approval cannot be revoked, and there is no atomic consumption between approval and execution | H | §6 | [04 §4](04-action-brief-and-approval-binding.md) |
| O-05 | No durable stop or emergency halt; restart reclaims work; pause is goal-scoped and leaves approvals untouched | H | §10 | [06 §4](06-user-control-interface.md) |
| O-06 | Approval expiry is off by default and never runs on its own | M | §6 | [03 §4](03-autonomy-policy-configuration.md), [05 §3](05-approval-and-audit-schema.md) |
| O-07 | `AutoApproveHandler` is a public, unmarked non-human approval path | M | §6 | [02 §6](02-autonomy-levels-and-permission-model.md) |
| O-08 | No notification of errors, uncertainty, policy violations or control state | H | §9 | [07](07-notifications.md) |
| O-09 | The audit trail has no usable reader, no goal linkage, no filters, no export and no integrity chain | H | §11 | [05 §5](05-approval-and-audit-schema.md), [06 §3](06-user-control-interface.md) |
| O-10 | Policy has no version, digest, change record or operator-visible form; the taxonomy is open (F11) | H | §4, §5 | [03](03-autonomy-policy-configuration.md) |
| O-11 | No class ceiling, obligations, budgets, grants or denial memory; a denial can be re-requested under a respelled path (ADR-063 D5) | M | §4, §8 | [02 §5](02-autonomy-levels-and-permission-model.md), [08 §4](08-approval-fatigue.md) |
| O-12 | The engine's observation of pause/stop at a boundary is not audited | M | §10 | [06 §4](06-user-control-interface.md) |
| O-13 | False success and unverified completion are not surfaced as uncertainty (F01–F04, F12) | H | §12 | [02 §7](02-autonomy-levels-and-permission-model.md), [07 §3](07-notifications.md) |
| O-14 | Multi-resource approvals bind the primary role only, and the operator is shown the primary role only | H | §8; ADR-063 | [04 §3](04-action-brief-and-approval-binding.md) |
| O-15 | The approval API has no pagination, no read-only tier, no audited auth failures and no TLS | M | §13 | [06 §5](06-user-control-interface.md) |
| O-16 | The approval record does not say which channel decided, why, or what the human was shown | M | §6 | [05 §3](05-approval-and-audit-schema.md) |
| O-17 | Stop latency is unbounded by design: capability code is not preemptible and timeouts are per-capability | M | §10 | [06 §4](06-user-control-interface.md), [10 §4](10-usability-and-safety-metrics.md) |

## 15. What is already strong and must not be weakened

The design builds on these properties and must preserve each of them; they are the reason the oversight
system can be added without re-architecting authorization.

1. **Registry authority.** Scope, risk, side effects, resources and verification policy come from the live
   `ActionSpec`, never from the plan or the model (`engine.py:1362-1390`, `registry.py:405-471`).
2. **Fail-closed boundaries.** A resource kind without a boundary is denied; every declared role is checked
   (`authz.py:328-388`).
3. **Atomic, fenced approval decisions** with conditional store operations and reconciliation
   (ADR-038, ADR-044).
4. **Live re-authorization** at resume and after a lock wait (`engine.py:1286-1360, 4414-4457`).
5. **Durable recovery gates** for non-retry-safe mutations that never authorize (`state/recovery.py`).
6. **Pause fails closed** when goal state cannot be read (`engine.py:2267-2275`).
7. **Bounded, secret-free projections** for audit and webhook payloads (`resource_identifiers.py:72-96`,
   `payload.py:53-84`).
8. **Required vs best-effort sink semantics**, with SQLite as the required audit trail.
9. **A single API authorization enforcement point** with distinct 401/403 and constant-time token comparison.
10. **Model isolation**: the model cannot set scope, risk, side effects or verification, and cannot approve.
