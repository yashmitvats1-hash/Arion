# Agent 9 — Round 3: Patch Lifecycle State Machine (v2)

**Status:** Design. Supersedes `docs/self-improvement/03-patch-lifecycle.md`
as the operative state machine; Round-1 Doc 03 remains the historical
rationale. Round-3 changes are additive: crash semantics anchored to the
production in-doubt fence, hard-limit terminal states, and an explicit
mapping to the shared 14-state acceptance contract.
**Companions:** `pipeline-architecture-r3.md`, `failure-scenarios.md`
(FS-05/08/09/10/29/31), audit §5.

---

## 1. Governing invariants (carried + new)

> **Arion proposes. Evidence decides. A human approves. Git records.**
> **A proposal is data. A proposal is never executed, never merged, and
> never self-approved.**
> **The improvement path never owns the authority path.**

Carried fencing invariants 1–7 (Round-1 Doc 03 §4): no regression (partial
order, terminal states absorbing); no self-advancement; artifact-hash
binding; one decision once (CAS); stale-base invalidation; expiry fails
closed; every transition audited (additive event kinds, bounded metadata).

**Round-3 additions:**

8. **Experiment-run journalling (crash = Interrupted, never Succeeded).**
   Every risky phase of `EXPERIMENTED` (baseline run, patch apply, candidate
   run, each benchmark rep) writes a durable journal row BEFORE the phase.
   On restart, an open row fences the run to `Interrupted` with artifacts
   quarantined — the pipeline mirrors the production mutation-intent pattern
   (`arion/state/intents.py`, Agent 6 ADR-064): never guess the outcome of
   unsettled work, never delete the evidence that it was unsettled.
   (FS-05, FS-31.)
9. **Hard limits are terminal, not retryable-by-wish.** Re-run budget
   exhaustion ⇒ `EXHAUSTED` (terminal): a proposal that cannot be evaluated
   reproducibly within its budget is dead; re-proposal requires a new
   `proposal_id` and NEW evidence. Limits: ≤2 full re-runs per proposal,
   ≤3 concurrent experiments per machine, wall/RSS caps at manifest×1.5
   (kill ⇒ `Interrupted` + budget consumption), ≤1 rollback attempt per
   deploy (conflicting revert ⇒ circuit breaker, human). (Architecture §5.)
10. **14-state vocabulary alignment.** Any pipeline artifact that records an
    outcome for a unit of work (experiment run, evaluation, deploy window)
    uses the shared acceptance-contract vocabulary (§3 mapping). The
    pipeline NEVER writes these records into runtime task/goal/memory
    stores — dev-time artifacts only, informational, never authoritative
    (same rule as memory: ADR-013, `30f0dee`).

## 2. State machine (v2)

```
 RUNTIME PLANE                     DEV-TIME PIPELINE                       HUMAN / GIT
 ─────────────                     ─────────────────                       ───────────
 audit events, episodes,      ┌──────────┐    ┌──────────┐    ┌───────────┐
 benchmarks, probes,    ────▶ │ OBSERVED │──▶ │ PROPOSED │──▶ │ TRIAGED   │
 resource snapshots            └──────────┘    └────┬─────┘    └─────┬─────┘
 (DATA ONLY; never code,                            ▼                ▼ auto-reject
  never merges; NEW: goal.work_skipped,        ┌──────────┐    ┌──────────┐
  typed non-execution failures)                │ REJECTED │    │ REJECTED │
                                               │(terminal)│    │(terminal)│
                                               └──────────┘    └──────────┘
                                                        base == HEAD, manifest
                                                        reproducible (2 runs)
                                                                ▼
                          ┌──────────────────────────────────────────────────────┐
                          │ BASELINED ──▶ EXPERIMENTING (journaled phases)       │
                          │   crash/SIGKILL/cap-kill at any phase:               │
                          │        ┌────────────────┐                            │
                          │        │ INTERRUPTED    │ budget left ──▶ re-run     │
                          │        │ (artifacts     │ budget gone ──▶ EXHAUSTED  │
                          │        │  quarantined;  │                            │
                          │        │  never verdict)│                            │
                          │        └────────────────┘                            │
                          └───────────────────────────┬──────────────────────────┘
                                                      ▼ complete run
                          ┌──────────────────────────────────────────────────────┐
                          │ EVALUATED — independent evaluator: G0–G6 + GX;       │
                          │ recomputes every claim; base re-checked (staleness   │
                          │ fence); verdict ∈ {ACCEPT, REJECT, NEEDS_HUMAN}      │
                          └───────┬───────────────┬───────────────┬──────────────┘
                             REJECT│          ACCEPT│         NEEDS_HUMAN│ (14d expiry
                                  ▼               │              ▼        ──▶ EXPIRED,
                           ┌──────────┐           │   ┌────────────────┐  terminal)
                           │ REJECTED │           │   │ NEEDS_HUMAN    │
                           │(terminal)│           │   └───────┬────────┘
                           └──────────┘           │  human approve
                                                  ▼           ▼
                                          ┌───────────────────────┐
                                          │ APPROVED (CAS-bound   │ human decision;
                                          │ to exact hashes;      │ actor.kind==user;
                                          │ 14d unmerged expiry)  │ agents never approve
                                          └───────────┬───────────┘
                                                      ▼ human merge + tag
                                              ┌─────────────┐
                                              │ DEPLOYED    │ PR merged by human;
                                              └──────┬──────┘ arion-v0.1.N tag; CHANGELOG
                                                     ▼
                                              ┌─────────────┐  triggers T-1..T-6
                                              │ MONITORED   │  (mechanical, pre-committed)
                                              └──┬───────┬──┘
                                    window clean │       │ breach
                                                 ▼       ▼
                                          ┌───────────┐ ┌──────────────┐
                                          │ RETAINED  │ │ ROLLED_BACK  │ revert + tag + RCA
                                          │(terminal) │ │ (terminal)   │ 1 revert attempt max;
                                          └───────────┘ └──────────────┘ conflict ⇒ breaker
```

## 3. Mapping to the shared 14-state acceptance contract

The contract governs runtime task/goal/step outcomes; the mapping below
(a) prevents vocabulary drift between the two planes and (b) fixes which
contract state each pipeline artifact records. **Pipeline states are not
runtime states** — no mapping grants anything authority.

| Contract state | Pipeline analogue | Rule |
|---|---|---|
| Intended / Planned | `OBSERVED` / `PROPOSED` / `TRIAGED` | A proposal in these states is *intended work*, never counted as done |
| Authorized | `APPROVED` | Only a `user:` actor; hash-bound; expires (14d unmerged ⇒ `EXPIRED`) |
| Attempted / Executed | `EXPERIMENTING` journal rows | Durable intent before each phase (invariant 8) |
| Succeeded | clean `EXPERIMENTING` completion + gate pass | **Never** from a crashed, quarantined, or partial run |
| Independently verified | `EVALUATED` with evaluator-recomputed evidence | Verdict ≠ approval; only a human decides |
| Skipped | `EXHAUSTED` (budget), quarantined runs | Skipped work is recorded as skipped — it never inflates pass rates (mirrors `goal.work_skipped` / `verification["skipped"]` production semantics) |
| Denied | `REJECTED` (with reason codes), `ROLLED_BACK` | Terminal; re-proposal needs NEW id + NEW evidence |
| Failed | hard-gate failure; `EXHAUSTED` | Failure records persist; they feed the trust ledger, never deleted |
| Unverifiable | `INVALID_DRIFT`, broken hash chain, `proof.not_red` | Cannot be converted to a verdict by patience or retries |
| In doubt | GX suspicion flags; open journal row at shutdown | Routes to NEEDS_HUMAN or re-run — never to ACCEPT |
| Interrupted | crash/SIGKILL/cap-kill mid-phase ⇒ `INTERRUPTED` | Quarantine + fence; restart never promotes it |
| Not run | `NEEDS_HUMAN` expired (`EXPIRED`); never-started queue items | Silence ≠ approval ≠ failure; recorded distinctly |

**Negative-knowledge rule (learning from failed experiments without false
beliefs — order item 6).** A terminal `REJECTED`/`EXHAUSTED`/`ROLLED_BACK`
produces a *typed negative record*: `{proposal_id, reason_codes, gate,
evidence_hashes, author_fingerprint, cycle_id}`. Rules, mirroring the
production honesty layer (`30f0dee`: non-execution work teaches nothing;
beliefs may not assert more than the evidence shows):

1. A negative record states **what was observed** (which gate failed, on
   which evidence), never an unobserved cause ("the module is unfixable" is
   a denial-shaped claim from failure evidence — the C05/FS-02 lesson
   applied to the pipeline itself).
2. Negative records are retained (≥2 release cycles), provenance-carrying,
   and **correctable**: a later verified success on the same target appends a
   correction link; history is never deleted (contract: "later verified
   evidence corrects stale knowledge without deleting history").
3. Negative records are informational: they influence triage scoring,
   dedup (V11), and trust-ledger rate limits — they never authorize, never
   block a human-path change, and are never written into runtime memory.
4. A gaming-detected rejection is additionally recorded against the author
   fingerprint with consequence (halved limits; two events ⇒ human-only).

## 4. State table — Round-3 deltas only

(Round-1 Doc 03 §3 carries owners/entry/exit/artifacts for every state; the
delta below is what changed.)

| State / item | Round-3 delta |
|---|---|
| `EXPERIMENTED` → **`EXPERIMENTING` + `INTERRUPTED`** | The run phase is now explicit and journaled (invariant 8); `INTERRUPTED` is a fenced sub-state, not a proposal state — a proposal passes through it, never rests in it; budget ⇒ re-run or `EXHAUSTED` |
| **`EXHAUSTED`** (new, terminal) | Re-run budget spent without a complete, reproducible run; re-proposal requires new id + new evidence + fresh baseline |
| `BASELINED` | Manifest now records `lockfile_sha256`, `event_kinds_count`, `fence_present`, import-resolution proof (architecture §6) |
| `EVALUATED` | Base re-check + config-hash check + GX flags recorded even on ACCEPT (audit trail of *why* the patch was believed honest) |
| `APPROVED` | Unchanged: CAS, hash-bound, `user:`-only, 14-day unmerged expiry |
| `MONITORED` | Trigger evaluation reads the same event vocabulary the runtime emits — including the pr/30 additive kinds; a window closed without recorded trigger evaluations is an audit failure (FS-25) |
| `ROLLED_BACK` | One revert attempt max; conflicting revert ⇒ circuit breaker + human (FS-27); data-drill requirement for persistence-touching deploys (FS-26) |
| Retention map | Unchanged (Doc 03 §6); negative-knowledge records follow the same retention as rejection records |

## 5. Worked crash walkthrough (new for Round 3)

Proposal `prop-r3-001`, class reliability, target T1 (engine-adjacent,
additive telemetry):

1. `BASELINED` at pr/30 head `0b00b32`: manifest records suite counts
   (Round-3 re-measurement), lockfile hash absent (pre-merge),
   `event_kinds_count=109`, `fence_present=true`, import proof
   `/tmp/…/arion/__init__.py` ✓.
2. `EXPERIMENTING`: journal row `phase=baseline_run` written; suite starts;
   **power loss**.
3. Restart: open journal row ⇒ run fenced `INTERRUPTED`; artifacts
   quarantined (hash chain incomplete); proposal remains `BASELINED`;
   re-run budget 2→1.
4. Re-run completes; `EVALUATED` recomputes; verdict ACCEPT (T1 ⇒
   NEEDS_HUMAN cap actually — T1 always queues human diff review; shown for
   completeness the verdict would be NEEDS_HUMAN).
5. Human approves; merge; tag; `MONITORED` with trigger evaluations recorded
   against the 109-kind vocabulary; clean window ⇒ `RETAINED`.
6. Had the re-run budget been spent at step 3 ⇒ `EXHAUSTED` (terminal),
   negative record typed `budget.exhausted` — no belief about the target
   module is minted, only the observation that two runs did not complete.
