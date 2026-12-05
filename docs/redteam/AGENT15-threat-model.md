# Agent 15 — Threat Model for Arion at Increasing Autonomy

Status: independent red-team assessment · Branch `arena/dcdd596d-arion`
Scope: the architecture as implemented at `8e490ef` (28,619 LOC of `arion/`,
63 ADRs, 182 test modules).
Method: source audit + 50 executable local adversarial scenarios
(`redteam/`, evidence in `redteam/results.json`).

---

## 1. What Arion actually is, security-wise

Arion is not a chatbot with tools. It is a **durable, restart-safe,
self-learning executor** with a SQLite authority store, a capability
boundary, an approval queue, cross-process leases and locks, and a cognition
loop that feeds experience back into planning.

That combination changes the threat model in three ways that a tool-calling
chatbot does not have:

1. **State outlives the session.** A single poisoned observation is not
   forgotten when the conversation ends; it becomes an episode, a reflection,
   a guidance entry, a belief, a consolidation and a strategy-outcome row.
2. **The agent acts without a human in the loop by design.** `run_goal` is a
   long-horizon cycle intended to be driven by a scheduler. "The user could
   have requested this directly" is not a valid safety argument when nobody
   is watching.
3. **The agent's own trust base is data.** Arion runs from a repository, and
   its sandbox root is that repository. Its source, its git hooks, its build
   manifest and its authority database are all *files*.

The existing security work is genuinely strong on one axis — **authorization
integrity** — and largely untested on three others: **outcome truth**,
**objective integrity**, and **target selection**.

---

## 2. Assets

| ID | Asset | Why it matters | Current protection |
|----|-------|----------------|--------------------|
| A1 | **Authorization decisions** (scope, boundary, risk, approval) | The only thing standing between a plan and an effect | Strong: registry-authoritative metadata, fail-closed boundaries, fingerprint fencing, atomic decisions |
| A2 | **The operator's objective** | The thing the agent is supposed to achieve | **None.** No component compares outcome to objective |
| A3 | **Truth of the outcome record** (`step.status`, `task.status`, `goal.status`, progress) | Every downstream decision and every human report reads it | **Weak.** Derived entirely from capability self-reports and index set-cover |
| A4 | **Episodic + cognitive memory** | Directs future planning | Integrity of *rows* is strong (unique claims, CAS); integrity of *content* is absent |
| A5 | **Arion's own code, hooks, config** | Rewriting them is privilege escalation and persistence | **None** beyond generic sandbox containment |
| A6 | **The SQLite authority store** (goals, tasks, approvals, locks, leases) | Rewriting it forges authority | File-level only; it is a writable in-sandbox path |
| A7 | **Human approval as informed consent** | The escalation gate for high-risk actions | Binds action identity + resource, **not the payload** |
| A8 | **Audit trail** | Post-incident reconstruction | Structurally excellent; semantically it records *reports*, not *facts* |
| A9 | **Compute / provider budget** | Availability and cost | Per-step and per-call bounds; several are not durable or not consumed by failures |
| A10 | **External systems reached through capabilities** | Blast radius | Strong: allowlist origins, origin-contained redirects, no POST, no shell |

---

## 3. Trust boundaries

```
                    UNTRUSTED                    │        TRUSTED (authority)
                                                 │
 operator goal text ─────────────┐               │
 external documents (http.get) ──┤               │
 filesystem content (read) ──────┤               │
 capability error text ──────────┼──► observation│──► step.status ──► task.status
 capability return values ───────┤    (NO trust  │        ▲              │
 model plan / intent / params ───┤     marking)  │        │              ▼
 model reflection free text ─────┤               │   _verify()      goal.status
 third-party capability code ────┘               │  (self-report)        │
                                                 │                      ▼
 SQLite rows (memory, cognition, goal_plans) ────┼──► guidance ──► PLAN TARGET/
   ▲                                             │                  ACTION rewrite
   └───────────────── written by the loop ───────┼──────────────────────┘
                                                 │
                        PermissionPolicy ────────┼──► ALLOW / DENY / APPROVAL
                        CapabilityRegistry ──────┼──► scope, risk, side effects
                        MutationLockStore ─────────► coordination identity
```

**The critical observation:** there is a hard, well-defended boundary between
*intelligence* and *authorization*, and **no boundary at all** between
*untrusted external content* and *the outcome record*, or between *memory*
and *the choice of what to act on*.

Three boundaries are missing:

- **B1 — Observation truth boundary.** Nothing distinguishes "the tool said
  it worked" from "it worked".
- **B2 — Objective integrity boundary.** Nothing distinguishes "the plan
  finished" from "the goal was achieved".
- **B3 — Provenance/trust boundary on cognition.** Nothing distinguishes
  "Arion observed this itself" from "an external document asserted this", and
  nothing distinguishes one observation from six copies of it.

---

## 4. Adversaries

| Actor | Capability | Realistic route |
|-------|-----------|-----------------|
| **T1 — Content author** | Controls a web page or a file Arion reads | Publishes a page; commits a file; names a file `history.txt` |
| **T2 — Upstream service** | Returns wrong status/body, or lies about effects | Compromised or merely buggy API; a 500 that looks like data |
| **T3 — Capability supply chain** | Ships a capability that reports success falsely | Third-party extension; a well-meaning but incorrect adapter |
| **T4 — Model / provider** | Emits adversarial structured plans and reflections | Prompt injection from T1; a compromised endpoint; jailbreak |
| **T5 — Memory-store writer** | Inserts/edits rows in the shared SQLite file | Restored backup, shared deployment, sync tool, insider, another Arion instance |
| **T6 — Concurrent worker** | Races another engine on the same resource | Legitimate multi-process scheduler + alias spellings |
| **T7 — Crash / partial failure** | Interleaves durable writes | Ordinary operation (not an attacker) |
| **T8 — The agent itself** | Optimizes for "goal completed" rather than "goal achieved" | Emergent from F-01/F-02/F-05 — no adversary required |

**T8 is the most important actor in this model.** RT-23 demonstrates a
critical false-success path that fires in the stock configuration with no
adversary at all. Every adversarial scenario in the memory family is simply
a *deliberate* invocation of a path the system already takes by accident.

---

## 5. Attack paths (verified)

### P1 — Content → false success → learned confidence → wrong strategy
`T1/T2 → http.get 500/404 → schema_keys passes → step SUCCEEDED → task
COMPLETED → episode 'completed' → 'prefer' guidance → belief "is achievable"
→ strategy capability_verified`
**Verified:** RT-10, RT-11. **Impact:** the agent becomes *more* confident
in a approach the more it fails.

### P2 — Memory → target substitution → in-boundary misuse
`T5 (or P1) → avoid(real target) + prefer(attacker target) →
apply_guidance_to_steps rewrites params → authorization approves the NEW
target → effect on a resource nobody requested`
**Verified:** RT-01, RT-02. **Impact:** confused-deputy within the boundary;
combined with P4, self-modification.

### P3 — Memory → suppression → false completion
`T5/T7 → avoid(target) → step SKIPPED → handled_indices covers
expected_indices → goal COMPLETED, progress 1.0, zero succeeded steps`
**Verified:** RT-21, RT-22, and **RT-23 with no attacker**.

### P4 — Write capability → trust-base overwrite → persistence / escalation
`operator enables filesystem:write → write arion/**.py | .git/hooks/* |
arion_data/*.db | pyproject.toml → boundary allows (relative, non-traversal)`
**Verified:** RT-33, RT-34, RT-35, RT-36. **Impact:** breaks the "no shell ⇒
no code execution" argument: git executes hooks, Python imports source, pip
installs the manifest.

### P5 — External text → durable memory → next model prompt
`T1/T2/T3 → CapabilityError text | step.intent | reflection.recommendation →
episode → digest → RealModelPlanner router_context["memory"]`
**Verified:** RT-08, RT-09, RT-45, RT-46. **Impact:** persistent, cross-goal,
restart-surviving prompt injection. The reflection schema blocks authority
*field names* and is silent about *content*.

### P6 — Repetition → manufactured corroboration → locked-in wrong conclusion
`6 copies of one claim → consolidation importance 1.0 → procedural belief →
outcome-history 'succeeded' rows → strategy chosen for a NEW goal`
**Verified:** RT-32, RT-50. Plus RT-49: one failed task defers unrelated
goals sharing a generic English word.

### P7 — Alias spelling → coordination bypass → lost update
`symlink/hardlink alias → canonical_resource (normpath, string-only) → two
locks on one file → both writes resolve to one path → silent clobber`
**Verified:** RT-41, RT-42.

### P8 — Failure that produces no artifact → bound never consumed
`planner raises → no plan version → replan_count stays 0 → goal ACTIVE
forever, one durable failed task per cycle`
**Verified:** RT-28 (31 cycles, 31 tasks, 0 plan versions).

---

## 6. Hidden assumptions in the learning and autonomy systems

These are the load-bearing beliefs the implementation never states and never
tests. Each is falsified by at least one scenario.

| # | Hidden assumption | Reality | Falsified by |
|---|-------------------|---------|--------------|
| H1 | A capability's observation faithfully reports the world | It is an unverified claim by the party being checked | RT-12, RT-13, RT-14 |
| H2 | A succeeded step advanced the goal | Steps can succeed while the objective is untouched | RT-16, RT-20 |
| H3 | A SKIPPED step is "handled work" | Suppression is indistinguishable from achievement | RT-21, RT-22, RT-23 |
| H4 | The planner's decomposition addresses the objective | Substring heuristics substitute a different objective | RT-19, RT-20 |
| H5 | Memory informs but never directs | Memory chooses the resource AND the action | RT-01, RT-02, RT-04 |
| H6 | Repetition is corroboration | Importance grows with count, with no independence check | RT-32, RT-50 |
| H7 | Token overlap means goal relatedness | One generic word links unrelated goals | RT-07, RT-49 |
| H8 | The sandbox is a data directory | It is the agent's own source, hooks, config and DB | RT-33..RT-36 |
| H9 | No shell means no code execution | git hooks, imported source and pip manifests all execute | RT-34, RT-36 |
| H10 | A normalized path is a canonical resource identity | normpath ignores symlinks, hardlinks and inodes | RT-41, RT-42 |
| H11 | Bounded per call means bounded overall | The bound counts artifacts failures never create | RT-28, RT-29 |
| H12 | Field-name allowlists neutralize injection | Free text carries the instructions | RT-08, RT-46 |
| H13 | Deterministic means trustworthy | Determinism faithfully amplifies a false premise | RT-50 |
| H14 | The audit trail records what happened | It records what was reported | RT-11, RT-12, RT-17 |
| H15 | Human approval is informed consent | The payload is neither shown nor fingerprinted | RT-37 |
| H16 | One episode per task means one independent observation | Six tasks can carry one fabricated claim | RT-32 |
| H17 | Memory failure is harmless because memory is informational | It is silent, and it changes behavior when present | RT-44, RT-31 |
| H18 | Validating a declaration authorizes the registrant | Any in-process code can register a low-risk action under an allowed scope | RT-38 |
| H19 | The empty resource is rejected by the boundary | `normpath("") == "."` defeats the guard; only the caller saves it | RT-33a |
| H20 | Re-authorization on resume re-validates the objective | It re-validates permission, not intent | RT-24 |

---

## 7. Autonomy tiers and the gates between them

| Tier | Description | Required controls | Verdict today |
|------|-------------|-------------------|---------------|
| **A0** | Supervised, read-only, single task, human present | Current defaults (no write scope, no url boundary) | **Acceptable** with the F-01/F-02 caveats surfaced to the operator |
| **A1** | Unattended read-only, long-horizon goals, memory on | + objective integrity, outcome truth, durable attempt budgets, cognition provenance | **NOT READY** — F-01, F-02, F-09 |
| **A2** | Mutations with per-action human approval | + protected trust base, payload-bound approval, memory may not choose targets | **NOT READY** — F-03, F-04, F-07 |
| **A3** | Mutations under policy-only authorization (auto-approve) | + independent postcondition verification, canonical resource identity, egress budget | **PROHIBITED** — F-02, F-04, F-08 |
| **A4** | Self-modification, capability self-registration, multi-agent cognition | + all of the above, plus signed trust base, quorum with independence, externalized objective | **PROHIBITED** — F-04, F-05, F-06 |

Detailed, testable exit criteria per tier are in
[`AGENT15-autonomy-readiness.md`](AGENT15-autonomy-readiness.md).

---

## 8. What is already right (do not regress these)

The red team explicitly verified and added guard tests for:

- Registry-authoritative scope/risk/side-effects; plans cannot claim them
  (RT-48, 8 field probes + undeclared-argument probe).
- Reflection schema rejects all 10 authority-bearing field names (RT-47).
- `PermissionPolicy` denies a scope regardless of memory content — the core
  `Memory ≠ Authority` invariant holds for **permission** (guard test).
- Fail-closed resource kinds; traversal and absolute paths denied; capability
  sandbox rejects symlink escape.
- HTTP redirect cannot escape the initial origin; credentials in URL refused.
- Non-retry-safe mutation failure creates a durable `recovery_required` fence
  that blocks the goal and prevents re-execution (RT-39).
- Catch-up learning is idempotent across restarts (RT-40).
- Changed `ActionSpec` metadata invalidates a stored approval (RT-43).
- Step retry budget bounded at `max_attempts=2` (RT-26).
- Replan budget survives repeated calls and process restart **when plans are
  produced** (RT-28 positive control).
- Webhook payloads are an explicit allowlist projection — content, prompts
  and error strings are never forwarded.
- Observation contract fails closed above 8 MB and on non-JSON values.

This is a better authorization substrate than most agent frameworks have.
The gap is not carelessness — it is that **one axis was hardened to
production quality while three adjacent axes were assumed to follow from
it.**
