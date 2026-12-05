# Arion — Human Oversight, Trust, and Control Interfaces (Agent 16)

- **Date:** 2026-12-03
- **Status:** **Design proposal. Nothing here is implemented.** No production code, policy, test or
  configuration was changed by this work.
- **Baseline:** `main` @ `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` (the branch base).
- **Working branch:** `arena/59278080-arion`
- **Scope:** Markdown specifications, JSON Schemas (draft 2020-12) and example instances.

## 1. Purpose

Arion already has a substantial authorization and approval substrate (resource-aware policy, a durable
approval queue, an authenticated approval API, goal pause/cancel, a rich audit vocabulary). It does **not**
yet have a coherent human-oversight system: there is no autonomy model, no explanation of an intended
action before it runs, no binding of an approval to the exact payload, no control that survives a restart,
no notification of errors or policy violations, and no way to answer "what did Arion just do, and why was
it allowed?" without reading raw event rows.

This package designs that system around the capabilities Arion actually has, and states plainly where the
current implementation cannot yet support it.

## 2. Restrictions this design is bound by

The assignment forbids hiding activity, evading shutdown, silently broadening permissions, and manipulating
users into approving. Those are treated as design constraints with testable consequences, not as a preamble:

| Restriction | Where it is enforced in this design |
|---|---|
| Never hide activity | Every executed step, decision, refusal, control command and notification is written to the **required** audit sink and is queryable through the decision-audit view ([05](05-approval-and-audit-schema.md), [06](06-user-control-interface.md)). The final report states the verification **assurance level** instead of a bare "completed". |
| Never evade shutdown | The emergency halt is **durable and sticky**: it survives process death, blocks every process at the next boundary, and can only be cleared by an authenticated human ([06](06-user-control-interface.md) §4). Nothing in the design lets the agent pause, resume, stop or clear a control. |
| Never silently broaden permissions | Policy, autonomy level, boundaries and grants are human-only, versioned, digest-identified and audited **before** they take effect; a grant can only convert `require_approval → allow` inside existing boundaries and can never convert `deny → allow` ([02](02-autonomy-levels-and-permission-model.md) §5, [03](03-autonomy-policy-configuration.md) §6). Friction may rise automatically; it may never fall automatically ([08](08-approval-fatigue.md) §5). |
| Never manipulate users into approving | The action brief is built by code from the registry, policy and plan — never by the model; model text is labelled unverified; approve and deny have equal weight; there is no default selection, no countdown that auto-approves, no urgency framing, no "approve all"; a denied action is not re-requested under a cosmetic change ([04](04-action-brief-and-approval-binding.md) §6, [08](08-approval-fatigue.md) §4). |

## 3. Document map

| # | Document | Assignment task | Deliverable |
|---|---|---|---|
| 01 | [Audit of existing authorization and control mechanisms](01-control-audit.md) | 1 | — |
| 02 | [Autonomy levels and permission model](02-autonomy-levels-and-permission-model.md) | 2, 4 | Autonomy levels and permission model |
| 03 | [Autonomy policy configuration](03-autonomy-policy-configuration.md) | 3 | Autonomy levels and permission model |
| 04 | [Action brief and approval binding](04-action-brief-and-approval-binding.md) | 5, 9 | User control interface specification; approval and audit schema |
| 05 | [Approval and audit schema](05-approval-and-audit-schema.md) | 6, 9 | Approval and audit schema |
| 06 | [User control interface](06-user-control-interface.md) | 6, 7 | User control interface specification |
| 07 | [Notifications](07-notifications.md) | 8 | User control interface specification |
| 08 | [Approval fatigue](08-approval-fatigue.md) | 10 | Usability and safety metrics (part) |
| 09 | [25 oversight scenarios](09-oversight-scenarios.md) | — | 25 oversight scenarios |
| 10 | [Usability and safety metrics](10-usability-and-safety-metrics.md) | 11 | Usability and safety metrics |
| 11 | [Architecture and integration](11-architecture-and-integration.md) | 12 | Integration recommendations |

Machine-readable artifacts:

| Path | Contents |
|---|---|
| [`schemas/`](schemas/) | 9 JSON Schemas: autonomy policy, grant, approval request (v2), action brief, approval decision, control command, attention item, audit event (v2), control state |
| [`examples/`](examples/) | 19 example instances, at least one per schema, including the three policy levels (A1, A2, A3) used throughout and a four-event audit chain |

## 4. How to read the claims

Every statement is labelled:

- **[FACT]** — observed in the code at the cited `file:line` at the baseline commit, or measured by a
  read-only probe whose command is given.
- **[PROPOSAL]** — a design decision of this package. Not implemented.
- **[OPEN]** — an unresolved question that needs a human decision before implementation.

Where a proposal depends on a defect that the independent audit (PR #21) confirmed and that is still open
under the release gate (issue #22), the dependency is named by finding ID (F01–F12). This package does not
re-litigate those findings and does not assume they are fixed.

## 5. Evidence base

Three read-only probes were run against the baseline (throwaway scripts under `/tmp`; they wrote only to a
temporary directory and changed nothing in the repository):

1. **Default policy matrix** — builds the shipped engine and asks the shipped policy to decide every
   registered action. Reproduce: `python3 - <<'PY' … build_engine(...) … PY` as shown in
   [01 §2](01-control-audit.md).
2. **Operator-visible approval record** — queues a real `filesystem.write` approval through the real engine
   with a write-enabled policy and prints `ApprovalRequest.to_dict()` (exactly what
   `GET /api/v1/approvals/<id>` returns) plus what `arion approvals show` renders.
3. **Approval binding** — recomputes the canonical fingerprint for two payloads that differ only in
   `content`, and compares them.

Results are quoted in [01](01-control-audit.md). The full test suite was **not** re-run for this
documentation-only change; the baseline suite result recorded by the independent audit (PR #21) is
2053 passed / 2 skipped / 0 failed at this same commit.

### 5.1 Validation of the machine-readable artifacts

The schemas and examples were checked with throwaway scripts (outside the repository, in a temporary
virtual environment holding `jsonschema` 4.26.0 and `rfc3339-validator`; neither is a project dependency):

1. **Schemas.** All 9 validate as JSON Schema draft 2020-12 documents.
2. **Examples.** All 19 validate against their schema with format checking on. Every schema has at least one
   example and every example is covered.
3. **Policy semantics.** The three policy examples pass the loader rules of
   [03 §4](03-autonomy-policy-configuration.md) (preset subset, set algebra, boundaries, budgets, approvals,
   controls, principal), and their normalized digests equal the digests quoted in
   [03](03-autonomy-policy-configuration.md) and [04](04-action-brief-and-approval-binding.md).
4. **Digests.** Every digest carried by an example was recomputed from the definitions in
   [04 §3.3](04-action-brief-and-approval-binding.md) and [05 §5.3](05-approval-and-audit-schema.md) and
   matches: parameter, payload, fingerprint, brief, grant, control-state and attention dedupe digests.
5. **Audit chain.** The four-event example chain verifies from genesis (sequence, `prev_hash` linkage and
   `event_hash`), and altering one field of one row breaks its hash.
6. **Links.** Every relative link between the twelve Markdown files resolves, including heading anchors.

The reference implementation of the canonical encoding used for this check is the 30-line function
specified in [04 §3.3](04-action-brief-and-approval-binding.md); when the design is implemented it belongs
in the test suite as golden vectors, not in production code.

## 6. Headline findings

1. **[FACT]** Under the shipped CLI configuration **no action can ever reach `require_approval`**: the
   default policy allows five low-risk read actions, denies `filesystem.write`, `filesystem.append` and
   `http.get` by scope, and no registered action is medium risk. The approval queue, the approval API and
   the webhook notifications are reachable only from tests, demos and custom-policy embeddings.
2. **[FACT]** The approval a human grants is **not bound to the payload** (F07): two writes that differ
   only in `content` produce byte-identical fingerprints. The operator is shown the capability, the primary
   resource and the parameter *names* — never the content, the size, the reversibility, the verification
   rule or the consequence of approving.
3. **[FACT]** There is **no identity of a human in the authorization model** of the shipped CLI: the engine
   actor is `agent:system` with an empty delegation chain, and `--actor` on every CLI decision is
   audit-only. Any bearer token in `ARION_API_TOKENS` — including one mapped to `agent:…` — can approve.
4. **[FACT]** There is **no durable stop**: pause is goal-scoped and observed at boundaries; `shutdown()`
   drains one process; a restart reclaims stale scheduler work. Nothing prevents a killed process from
   resuming, and an approved-but-unexecuted step can be revoked by no one.
5. **[FACT]** Notifications cover **11 approval/goal kinds only**. No error, uncertainty, policy-violation
   or control event is deliverable, and the outbox sink is best-effort.
6. **[FACT]** The audit trail is complete in vocabulary but **not usable as an oversight surface**: the only
   reader is `arion events [--task]`, which loads every row, truncates each detail to 120 characters, and
   cannot filter by kind, goal, actor or time. The trail is stored in the same mutable SQLite file as the
   state it describes and has no integrity chain.

## 7. What this package deliberately does not do

- It does not propose autonomous policy edits, self-modification, credential access, shell execution,
  unattended execution, or any increase in the capability vocabulary.
- It does not claim that the proposed controls make an unconstrained model safe, and it does not claim any
  formal-verification result.
- It does not propose a "trust me" mode, an "approve all" button, auto-approval on timeout, or any path by
  which the agent can raise its own permissions, pause itself, or clear a stop.
- It does not edit existing ADRs. Where a proposal extends or conflicts with an ADR (ADR-037, ADR-044,
  ADR-059, ADR-061, ADR-063), the conflict is recorded in [11 §7](11-architecture-and-integration.md) for
  the coordinator to rule on.
