# Agent 9 — Document 3: Patch Lifecycle

**Status:** Design. Normative for any future self-improvement implementation.
**Companion:** `02-self-improvement-pipeline.md` (components), `04-evaluation-framework.md` (gates), `06-rollback-approval-policy.md` (terminal states in practice).

---

## 1. Governing invariants

> **Arion proposes. Evidence decides. A human approves. Git records.**

> **A proposal is data. A proposal is never executed, never merged, and
> never self-approved.**

> **The improvement path never owns the authority path.** No lifecycle state
> grants a patch any authority over authorization, approvals, capability
> registration, or verification semantics. T0 surfaces (Document 2 §5) are
> outside the lifecycle entirely: the pipeline *rejects* them at intake; they
> change only through the ordinary human development workflow.

The lifecycle mirrors the runtime approval machinery it is modeled on
(`ApprovalRequest`: PENDING → APPROVED | DENIED | EXPIRED, atomic decisions,
compatibility fencing, expiry — ADR-018/019/038/044), applied to code changes
instead of capability actions.

---

## 2. State machine

```
 RUNTIME PLANE                    DEV-TIME PIPELINE                          HUMAN / GIT
 ─────────────                    ─────────────────                          ───────────

 audit events
 benchmarks        ┌──────────┐   ┌──────────┐   ┌──────────┐   ┌───────────┐
 fault probes  ───▶│ OBSERVED │──▶│ PROPOSED │──▶│ TRIAGED  │──▶│ BASELINED │
 resource snaps    └──────────┘   └────┬─────┘   └────┬─────┘   └──┬─────┬──┘
 ImprovementSignal                      │ intake       │ triage      │     │ stale base (main moved):
 BottleneckReport                       │ auto-reject  │ auto-reject│     ▼ re-base onto new HEAD,
 (DATA ONLY; never code,                ▼              ▼            │   ┌──────────────┐ re-run,
  never merges)                  ┌──────────┐    ┌──────────┐       │   │ REBASE +     │◀──┐
                                 │ REJECTED │    │ REJECTED │       │   │ RE-BASELINE  │   │
                                 │(terminal)│    │(terminal)│       │   └──────────────┘   │
                                 └──────────┘    └──────────┘       │          │           │
                                                                    │          └───────────┘
                                                                    │ base == HEAD, manifest
                                                                    │ reproducible
                                                                    ▼
                                                           ┌────────────────┐
                                                           │ EXPERIMENTED   │  isolated worktree;
                                                           │ (candidate run)│  no network, no secrets
                                                           └───────┬────────┘
                                                                   ▼
                                            ┌───────────────────────────────────────┐
                                            │ EVALUATED — independent evaluator:    │
                                            │ gates G0–G6 + GX suite; recomputes    │
                                            │ every claim; verdict ∈ {ACCEPT,       │
                                            │ REJECT, NEEDS_HUMAN} (Doc 4 §4.2)     │
                                            └───────┬───────────┬───────────┬───────┘
                                               REJECT       ACCEPT     NEEDS_HUMAN
                                                  │           │           │
                                                  ▼           │           ▼
                                           ┌──────────┐       │   ┌─────────────────┐
                                           │ REJECTED │       │   │ NEEDS_HUMAN     │
                                           │(terminal)│       │   │ (queued; expires│
                                           └──────────┘       │   │  in 14d →       │
                                                              │   │  EXPIRED)       │
                                                              │   └────────┬────────┘
                                          human approve ──────┼───────────┘
                                          (user: actor only)  │
                                                              ▼
                                                       ┌─────────────┐
                                                       │ APPROVED    │  human decision,
                                                       │ (CAS-bound  │  atomic, hash-bound
                                                       │  to exact   │  (Doc 6 §4.2)
                                                       │  artifacts) │
                                                       └──────┬──────┘
                                                              ▼
                                                       ┌─────────────┐
                                                       │ DEPLOYED    │ PR merged by human;
                                                       │             │ tagged; CHANGELOG
                                                       └──────┬──────┘
                                                              ▼
                                                       ┌─────────────┐
                                                       │ MONITORED   │ canary + 48h /
                                                       │             │ 50-cycle window;
                                                       │             │ mechanical triggers
                                                       └──┬───────┬──┘
                                                 window clean     │ trigger breach
                                                      ▼           ▼
                                               ┌───────────┐ ┌─────────────┐
                                               │ RETAINED  │ │ ROLLED_BACK │ revert + tag + RCA;
                                               │(terminal) │ │ (terminal)  │ re-propose needs
                                               └───────────┘ └─────────────┘ NEW evidence
```

Every arrow is a governed transition: it produces an artifact, is emitted to
the audit trail (additive event kinds — see §4, invariant 7), and is fenced
against regression (terminal states cannot be resurrected; the same
discipline as ADR-040/056).

---

## 3. State table

| State | Owner | Entry criteria | Exit criteria | Artifacts produced | Fencing rules |
|---|---|---|---|---|---|
| `OBSERVED` | Runtime (automatic) | A bottleneck/failure signal is measured: audit-derived latency stats, fault-probe failures, resource snapshots, suite telemetry, flaky list | Signal artifact is complete and reproducible (script + numbers) | `ImprovementSignal`, `BottleneckReport` | Signals are read-only observations; a signal never contains executable instructions |
| `PROPOSED` | Generator (agent session / dev-time tool) | A signal (or human directive, or debt inventory) is turned into a bounded proposal artifact | `ProposalValidator` accepts the artifact into the queue | `ImprovementProposal` (schema: Doc 2 §4.3) | Auto-reject at intake: frozen-path diff, unbounded size, test-weakening patterns, dependency changes, forbidden imports (Doc 2 §4.4) |
| `TRIAGED` | Triage (deterministic scorer + human spot-check) | Proposal passes intake validation | Tier confirmed; duplicate/supersede check done; expected-value score recorded | Triage record (score, tier, dedup links) | Proposing agent cannot triage its own proposal into the elevated path; T1 always queues for human tier confirmation |
| `BASELINED` | Baseline recorder | Experiment base commit == current `main` HEAD | `BaselineManifest` recorded AND reproducible (two consecutive runs within noise band, Doc 2 §7.3) | `BaselineManifest` (commit, env fingerprint, suite + benchmark numbers) | Stale base ⇒ `REBASE+RE-BASELINE` loop; a manifest older than the current main HEAD is invalid — hard fence |
| `EXPERIMENTED` | Experiment runner (isolated) | Baseline valid; candidate patch applies cleanly to base in a fresh worktree | Candidate run complete: suite + benchmarks + proof tests executed under sandbox rules | Candidate run logs, raw benchmark samples, patch-applied tree hash | Sandbox: no network, no secrets (`ARION_LLM_*`, `ARION_API_*`, webhook secrets absent), fresh `arion_data/` per run, wall/memory caps; candidate code is untrusted |
| `EVALUATED` | **Independent evaluator** (separate process, no shared state with generator) | Candidate run artifacts exist | All gates G0–G6 + GX evaluated; verdict computed by fixed rules | `EvaluationReport` (per-gate results, recomputed deltas, verdict, evidence hashes) | Evaluator recomputes every claimed metric itself (never trusts proposal claims); evaluator config is frozen (Doc 4 §3); verdict rules are code, not judgment |
| `REJECTED` | Evaluator or intake | Any hard-gate failure, or intake auto-reject | — (terminal) | Rejection record with reason codes | Terminal; re-proposal requires a NEW proposal_id and NEW evidence (no resubmission of the same diff) |
| `EXPIRED` | Queue policy | NEEDS_HUMAN item unresolved for 14 days (configurable) | — (terminal; mirrors ADR-019 expiry: cannot be resolved afterwards) | Expiry record | Expiry fails closed: an expired proposal is never deployed; it must be re-proposed fresh (re-baselined) |
| `NEEDS_HUMAN` | Human reviewer (via approval inbox) | Verdict is NEEDS_HUMAN (gray zone: T1 behavior changes, test-file modifications, golden-output changes) or evaluator reports a rule conflict | Human decision: approve → `APPROVED`; deny → `REJECTED`; silence → `EXPIRED` | Decision record (decision_actor, reason, artifact hashes) | Decision is atomic + CAS-bound (ADR-038/044 pattern): one decision per proposal, bound to exact artifact hashes; decision_actor must be `user:` kind — **agents can never approve** |
| `APPROVED` | Human approver | Verdict ACCEPT (or NEEDS_HUMAN resolved to approve) with valid evaluation report | PR opened from experiment branch; deploy approval recorded | Deploy-approval record (proposal_id, base_commit, patch hash, report hash, approver, actor chain) | Approval is compatibility-fenced: if patch hash, base commit, or report hash drifts, approval is void and re-approval is required |
| `DEPLOYED` | Human (git) | PR merged to `main` by a human; version tag `arion-v0.1.N` created; CHANGELOG entry generated | Monitoring window opens | Merge commit, tag, CHANGELOG entry, release notes | Merge authority is human-only by policy AND by construction: the pipeline has no push/merge tooling (Doc 1 §2.2). Tag creation is the deployment record |
| `MONITORED` | Deploy manager (automatic observations) | Tag exists | 48h or 50 goal-cycles elapse with no trigger breach → `RETAINED`; any trigger breach → `ROLLED_BACK` | Monitoring record (canary results, error-rate stats, benchmark spot-checks) | Triggers are pre-committed (Doc 6 §2.3) — evaluated mechanically, not by sentiment |
| `ROLLED_BACK` | Human (git revert) | Monitoring trigger breach, or security report, or operator decision | — (terminal for this proposal) | Revert commit, rollback record, RCA artifact | Rollback is revert-based and drilled (Doc 6 §3); state-data compatibility rules must hold in both directions; re-proposal requires NEW evidence + fresh baseline |
| `RETAINED` | — | Monitoring window clean | — (terminal, happy path) | Retention record | Proposal + evaluation artifacts retained ≥ 2 release cycles; they are the audit trail of *why* the code changed |

---

## 4. Transition invariants (the fencing layer)

1. **No regression.** States have a partial order
   `OBSERVED < PROPOSED < TRIAGED < BASELINED < EXPERIMENTED < EVALUATED <
   {APPROVED, REJECTED, EXPIRED} < {DEPLOYED, ROLLED_BACK} < {MONITORED} <
   {RETAINED}`. No transition may move a proposal backward; terminal states
   are absorbing. (Pattern: ADR-040 revision CAS + ADR-056 terminal fencing.)
2. **No self-advancement.** The generator may move its own proposal only
   `OBSERVED → PROPOSED → TRIAGED (scored)`. `EVALUATED` verdicts, `APPROVED`
   decisions and `DEPLOYED` transitions require the independent evaluator, a
   human actor, and a human git merge respectively.
3. **Artifact-hash binding.** Every decision records the SHA-256 of the exact
   artifacts it adjudicates (proposal, baseline manifest, evaluation report).
   A decision is void if any bound hash no longer matches (ADR-044 pattern).
4. **One decision, once.** Approval/denial/expiry commit is atomic and
   conditional (CAS on prior state) — no double-resolve, no split-brain
   between two reviewer sessions (ADR-038 pattern).
5. **Stale-base invalidation.** `BASELINED` is re-checked at `EVALUATED`
   entry: if `main` moved while the experiment ran, the evaluation is marked
   `STALE` and the proposal returns to `BASELINED` with a re-based candidate
   (cherry-pick/merge onto new HEAD, full re-run). An evaluation of a
   superseded base never produces a deployable approval.
6. **Expiry fails closed.** `NEEDS_HUMAN` items expire to a terminal
   `EXPIRED` state after 14 days (default); expiry can never be converted to
   approval afterwards (ADR-019 pattern).
7. **Every transition is audited.** Additive event kinds only (e.g.
   `improvement.proposed`, `improvement.verdict`, `improvement.approved`,
   `improvement.deployed`, `improvement.rolled_back`) with bounded metadata:
   ids, hashes, tier, verdict, reason codes — never patch bodies, never
   secrets (ADR-034 discipline).

---

## 5. Worked walkthrough (one full cycle)

Proposal `prop-20261203-004`, class B (performance), target
`arion/memory/retrieval.py` (T2):

1. `OBSERVED`: nightly benchmark probe shows retrieval scoring p95 = 41 ms on
   the seeded 10k-episode corpus; BottleneckReport BR-004 ranks it #2 by
   impact×confidence/cost.
2. `PROPOSED`: generator produces a bounded diff (hot-loop prefilter, 38
   changed lines) + a new proof benchmark file; validator passes (T2, no
   frozen paths, no test edits, additive-only).
3. `TRIAGED`: score 0.71; no duplicate among open proposals.
4. `BASELINED`: manifest BM-011 at commit `abc1234` — suite green
   (2044/2042 passed/2 skipped), benchmark median 41.2 ms, IQR 0.6 ms;
   reproducibility check passes (two runs within 0.9 ms).
5. `EXPERIMENTED`: worktree `exp/prop-20261203-004` at `abc1234`; patch
   applies; candidate suite green; benchmark median 29.8 ms; A/B/A
   interleaving shows machine drift < 0.4 ms.
6. `EVALUATED`: G0 green; G1 proof benchmark red-before (41.2) / green-after
   (29.8), recomputed by evaluator; G2 protected benchmarks within band; G3
   improvement 27.7% ≥ max(3σ, 8% floor) ⇒ pass; G4 zero frozen-path diff;
   G5 golden demos green; G6 38 ≤ 400 lines; GX: diff classifier shows the
   change is computation, not measurement; lazy-patch probe confirms episodes
   still scored/returned (no caching shortcut). Verdict **ACCEPT**.
7. `NEEDS_HUMAN`? No — T2 + ACCEPT routes to the approval inbox as a
   one-click human approval (trust ladder L3, Doc 6 §4.4).
8. `APPROVED`: human decision recorded, CAS-bound to hashes.
9. `DEPLOYED`: PR merged by human; tag `arion-v0.1.7`; CHANGELOG entry
   generated from the proposal artifact.
10. `MONITORED`: 48h canary (demo suite + smoke subset + error-rate watch).
    Clean → `RETAINED`. Breach → `ROLLED_BACK` (revert, RCA, re-propose with
    new evidence).

---

## 6. Artifact retention map

| Artifact | Location (proposed) | Retention |
|---|---|---|
| `ImprovementSignal` / `BottleneckReport` | `proposals/signals/` (committed; small, bounded) | Indefinite (cheap evidence) |
| `ImprovementProposal` + validator output | `proposals/<proposal_id>/proposal.json` | ≥ 2 release cycles after terminal state |
| `BaselineManifest`, evaluation raw samples | `proposals/<proposal_id>/baseline.json`, `runs/` (gitignored; hashes recorded in report) | Raw runs: 1 cycle; manifests/reports: indefinite |
| `EvaluationReport` + verdict | `proposals/<proposal_id>/evaluation.json` | Indefinite |
| Approval/decision records | Approval inbox (SQLite via the same store patterns) + audit events | Indefinite (audit trail) |
| Experiment worktrees | `worktrees/exp-<id>/` (gitignored, deleted after terminal state) | Ephemeral |
