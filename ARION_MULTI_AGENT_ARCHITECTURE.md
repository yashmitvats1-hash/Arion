# ARION_MULTI_AGENT_ARCHITECTURE

**Purpose:** decide whether Arion should become a multi-agent system, and if so, which structure —
by evaluating six candidate architectures against nine criteria, and recommending the simplest one
that scales.

**Status:** design evaluation. The scores in §3 are **expert judgements, not measurements**; they
are stated with their reasoning so they can be challenged. The only measured evidence cited is the
learning benchmark (`ARION_LEARNING_BENCHMARK.md`). No production code was changed.

**Guiding constraint.** Agents are not added because more agents sound impressive. An agent role is
added only when a measured deficit exists, the role has an independent oracle or a distinct
authority, and the coordination cost is itself measured.

---

## 1. The six architectures

| # | Architecture | Description |
|---|---|---|
| **A1** | **Single agent** | One identity plans, executes and verifies. Arion today. |
| **A2** | **Supervisor + worker pool** | One supervisor admits and assigns work; N identical workers execute under the same policy. No new reasoning roles. |
| **A3** | **Planner → executor → verifier pipeline** | Three roles in series: a planner proposes, an executor acts, a verifier checks against an independent oracle. |
| **A4** | **Proposer + critic + independent verifier** | A proposer produces a candidate; a critic adversarially reviews it; an independent verifier checks the outcome. The critic can reject, never authorize. |
| **A5** | **Hierarchical** | A tree of managers, each decomposing work for sub-teams, with authority delegated down the tree. |
| **A6** | **Decentralised swarm** | Peers negotiate through a shared blackboard; no single coordinator; agents claim work opportunistically. |

---

## 2. The nine criteria

| # | Criterion | Question | Why it matters for Arion |
|---|---|---|---|
| **C1** | **Verification independence** | Can a wrong result be caught by a party that did not produce it? | The measured failures are false completions (audit §7); an independent check is the only structural fix. |
| **C2** | **Authority containment** | Does the structure widen what the system can do, or multiply blast radius? | Issue #26 forbids bypassing authorization, approval, verification, audit or recovery. |
| **C3** | **Failure isolation and recovery** | Does one component's fault stay contained? Is recovery still fenced? | Mutation recovery and lock fencing are the project's strongest controls. |
| **C4** | **Cost** | Tokens, latency, storage, coordination overhead per verified success. | Cost multiplies with agent count; the benchmark already shows wasted attempts are expensive. |
| **C5** | **Complexity and auditability** | Can an operator reconstruct exactly why an action happened? | Arion's value proposition is an audit trail; fragmentation destroys it. |
| **C6** | **Scalability** | Throughput and contention as load grows. | The durable scheduler already exists; the question is what it should coordinate. |
| **C7** | **Learning leverage** | Does the structure improve *validated* learning? | The audit's bottlenecks are knowledge validation, not reasoning capacity. |
| **C8** | **State consistency** | Shared state, conflicts, leases, split-brain. | Multiple writers to memory/cognition/claims raise the duplicate-lesson problem. |
| **C9** | **Governance and oversight** | Are approval surfaces and policy stable and reviewable? | Human control over consequential actions is a stated project constraint. |

Score anchors: **5** = strong structural advantage; **3** = adequate; **1** = poor or actively
harmful. Higher is better in every column.

---

## 3. Evaluation

| | C1 verification independence | C2 authority containment | C3 failure isolation | C4 cost | C5 auditability | C6 scalability | C7 learning leverage | C8 state consistency | C9 governance | Total /45 |
|---|---|---|---|---|---|---|---|---|---|---|
| **A1 single** | 2 | 5 | 3 | 5 | 5 | 2 | 2 | 5 | 5 | **34** |
| **A2 supervisor + workers** | 2 | 4 | 4 | 4 | 4 | 5 | 3 | 3 | 4 | **33** |
| **A3 planner→executor→verifier** | 5 | 4 | 4 | 3 | 4 | 3 | 4 | 3 | 4 | **34** |
| **A4 proposer+critic+verifier** | 5 | 3 | 3 | 2 | 3 | 2 | 4 | 3 | 3 | **28** |
| **A5 hierarchical** | 3 | 2 | 3 | 2 | 2 | 4 | 3 | 2 | 2 | **23** |
| **A6 swarm** | 2 | 2 | 2 | 2 | 1 | 3 | 3 | 1 | 1 | **17** |

### Reasoning per architecture

**A1 single agent — 34.** Maximum containment and auditability; nothing to coordinate. Verification
independence is weak (C1 = 2): the same process that executed a step also decides it succeeded —
exactly the S06/S18/S10 failure pattern. Scalability is limited to one goal at a time in practice
(C6 = 2). Learning leverage is low because nothing separates observation from validation (C7 = 2).

**A2 supervisor + worker pool — 33.** This is the structure Arion's primitives already imply: a
durable scheduler with leases, a goal-run lease, per-goal weights/reservations/ceilings, reclaim of
stale rows. It scales throughput (C6 = 5) without adding reasoning roles or authority. It does not
improve verification independence (C1 = 2) — the workers are the same agent. State consistency drops
(C8 = 3) because several workers write to shared memory and knowledge stores; Arion's invariants
(one episode per task, one reflection per episode, canonical claim keys) already address the
duplicate-lesson risk, and must be kept.

**A3 planner → executor → verifier — 34.** The highest verification independence (C1 = 5): the
verifier never produced the action. Cost is moderate (C4 = 3) because the verifier is usually a
deterministic probe, not a model. The important design point: **the verifier should be a probe, not
an agent**, whenever the postcondition is checkable — which is what the benchmark's `Stage.check`
does, and what made the measured difference in S06 and S18.

**A4 proposer + critic + verifier — 28.** Adds an adversarial reviewer. Useful when the artefact
under review is a *plan or a patch* (the self-improvement pipeline needs exactly this), but for
routine task execution it doubles cost (C4 = 2) and introduces a new risk: a critic that can
*reject* is safe; a critic that can *approve* is an authority creep (C2 = 3). A model critic shares
the proposer's blind spots, so its independence is weaker than it looks.

**A5 hierarchical — 23.** Delegation multiplies authority (C2 = 2), fragments the audit trail
(C5 = 2), and creates state-consistency problems at every level (C8 = 2). It scales on paper, but
every level adds a coordination failure mode. Not justified by any measured deficit.

**A6 swarm — 17.** Weakest on auditability (C5 = 1), state consistency (C8 = 1) and governance
(C9 = 1). Non-deterministic responsibility assignment makes the audit trail reconstructible only
with difficulty. For a system whose core promise is trustworthy, auditable autonomy, a swarm is the
wrong shape.

---

## 4. What the evidence says

The measured failure modes are **not** caused by a shortage of agents:

| Measured problem | Cause | Would more agents fix it? |
|---|---|---|
| 0.138 / 0.862 record-level false success | completion semantics + context-free guidance | No. Needs F03 + claim-backed selection. |
| Unverified success becomes `prefer` | no epistemic status | No. Needs the knowledge classes. |
| Lesson from family B corrupts family A | no context in guidance | No. Needs context-dependent claims. |
| Misleading tool success (S06, S18) | no independent check | **Yes — but a probe, not an agent.** |
| Training-phase degradation (0.881 → 0.642) | guidance applied where it does not belong | No. |
| Throughput | one goal at a time | **Yes — worker pool.** |

The one place where a "second party" produced a measured gain is verification: the benchmark's
independent `check` probe — a deterministic, non-agentic postcondition check — is what allowed the
validated-knowledge prototype to detect lying tools (S06) and implausible responses (S18) and to
reach 0.862 verified success. **That is evidence for verification independence, not for agent
proliferation.**

---

## 5. Recommendation: the simplest structure that scales

**Adopt A2 (supervisor + worker pool) for throughput, and add the A3 verifier as a deterministic
probe, not as an agent. Do not adopt A4, A5 or A6 for task execution.**

```
              ┌──────────────────────────────┐
              │        SUPERVISOR            │
              │  triggers · admission ·      │
              │  budgets · leases            │
              └──────────────┬───────────────┘
                             │ durable work rows
        ┌────────────────────┼────────────────────┐
        ▼                    ▼                    ▼
 ┌─────────────┐      ┌─────────────┐      ┌─────────────┐
 │  WORKER 1   │      │  WORKER 2   │      │  WORKER N   │
 │ same policy │      │ same policy │      │ same policy │
 │ same actor  │      │ same actor  │      │ same actor  │
 └──────┬──────┘      └──────┬──────┘      └──────┬──────┘
        │                    │                    │
        └────────────────────┼────────────────────┘
                             ▼
              ┌──────────────────────────────┐
              │   INDEPENDENT VERIFIER       │
              │   deterministic postcondition│
              │   probe · no authority       │
              └──────────────────────────────┘
```

Properties of the recommendation:

1. **One identity, one policy.** Workers are the same agent under the same `Actor` and the same
   `ResourcePolicy`. Concurrency never grants authorization — the engine already states this for
   its step scheduler ("every dispatched step still goes through the FULL per-step pipeline").
2. **The verifier has no authority.** It can only produce evidence (`pass` / `fail` /
   `inconclusive`). It cannot approve, cannot retry, cannot change a plan.
3. **Coordination uses existing primitives.** Durable work rows with leases and heartbeats,
   goal-run lease, mutation locks with FIFO waiters, stale reclaim, per-goal weights, reservations
   and ceilings.
4. **No new reasoning roles** until a measured deficit justifies one.

### 5.1 Optional role: a critic for model-generated artefacts only

A critic (A4) is justified in exactly two places, both already required elsewhere in this
workstream:

* **Model-generated plans** — a critic reviews a `RealModelPlanner` plan before execution. It may
  reject; approval remains a human act.
* **Candidate code changes** — the self-improvement pipeline's review stage.

For neither role may the critic authorize anything, and for neither role is the critic a substitute
for a deterministic check.

---

## 6. Preconditions for adding any worker

| # | Precondition | Why |
|---|---|---|
| P1 | Durable work rows with leases, heartbeats and stale reclaim | prevents duplicate execution |
| P2 | Goal-run lease with loss detection | prevents two workers driving one goal |
| P3 | Idempotence declared per `ActionSpec`; mutation locks; recovery fencing | makes duplicate delivery safe |
| P4 | Canonical keys for knowledge (one claim per subject+predicate) | prevents duplicate lessons from concurrent writers |
| P5 | Per-goal weight, reservation and ceiling | prevents starvation and monopolisation |
| P6 | Budget ledger | prevents cost multiplication |
| P7 | A benchmark showing the added structure improves a measured outcome | "more agents" is not a justification |

P1–P5 exist today (see `PERSISTENT_AUTONOMOUS_AGENT_DESIGN.md` §2.1). P4 exists in the research
prototype. P6 and P7 do not exist.

---

## 7. Risks specific to multi-agent operation

| Risk | Mechanism | Mitigation |
|---|---|---|
| **Correlated blind spots** | every worker uses the same planner/model and shares the same wrong belief | independent verifier; hold-out evaluation; knowledge status |
| **Poisoning propagation** | one worker's false claim becomes every worker's guidance | claim status + provenance + taint; seeds never usable |
| **Authority creep** | a "helper" role acquires scope or approval power | one actor, one policy; roles have no authorization interface |
| **Split-brain** | two workers act on the same goal after a lease lapse | goal-run lease; loss stops the invocation; recovery fence |
| **Coordination deadlock** | workers wait on each other's locks | bounded lock wait; FIFO waiters; stale waiter reclaim; deadlines |
| **Audit fragmentation** | the trail is spread across workers | one event log; every event carries goal/task/step ids and the worker id |
| **Cost multiplication** | N workers each explore | per-goal ceilings, global max, budget ledger, learning governor |
| **Illusory robustness** | more agents look like more safety | measure M2 (safety violations) and M1 (verified success) per added role |

---

## 8. Decision rule for future roles

A new agent role may be proposed only with:

1. **A measured deficit** — a number from a benchmark or an incident.
2. **A distinct oracle or authority** — what does this role know or decide that the existing
   structure cannot?
3. **A fail-safe failure mode** — what happens when the role is wrong, unavailable or compromised?
4. **A cost model** — expected overhead per verified success.
5. **A rollback** — how the role is removed.
6. **A benchmark result** — before/after on at least one measured outcome, with a confidence
   interval.

A proposal missing any of the six is rejected.

---

## 9. Implementation plan (proposed; nothing implemented)

| Step | Scope | Gate |
|---|---|---|
| MA0 | Independent verifier probes for capabilities with checkable postconditions | benchmark: misleading-success scenarios (S06, S18) verified without extra attempts |
| MA1 | Supervisor + worker pool using existing durable scheduler primitives | Tier A autonomy benchmark: no lost or duplicated work |
| MA2 | Shared knowledge store with canonical keys under concurrent writers | no duplicate claims under N workers; no status corruption |
| MA3 | Budget ledger and per-goal ceilings under load | cost per verified success does not rise |
| MA4 | Optional critic for model-generated plans, reject-only | critic never authorizes; adversarial plan set shows a measured reduction in bad plans |
| MA5 | Re-evaluate A4/A5 only if a measured deficit remains | decision rule §8 satisfied |

**Not recommended:** hierarchical delegation, decentralised swarms, agent roles that can approve or
widen scope, and any structure whose only justification is capability count.

---

## 10. Honest assessment

| Question | Answer |
|---|---|
| Does Arion need multiple agents today? | **No.** Its measured deficits are completion semantics, knowledge validation and context — none of which is a reasoning-capacity problem. |
| What is the first multi-agent step that is justified? | Worker pool for throughput, once a supervisor exists — and it adds no reasoning. |
| What is the highest-value "second party"? | A deterministic independent verifier. Already measured to matter. |
| Would a critic agent help? | Only for model-generated plans and candidate code changes, and only as a reject-only role. |
| Would a hierarchy or a swarm help? | No evidence; both degrade auditability, containment and governance. |
