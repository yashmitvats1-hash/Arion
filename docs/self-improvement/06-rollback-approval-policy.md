# Agent 9 — Document 6: Versioned Deployment, Rollback, and Approval Policy

**Status:** Design. Normative for SI-3 (deployment machinery).
**Companions:** `03-patch-lifecycle.md` (states), `02-self-improvement-pipeline.md` §8 (roadmap).

---

## 1. Versioning and release record

Measured starting facts (Doc 1 §6): version pinned at `0.1.0` since inception;
zero tags; no CHANGELOG; history squashed to one merge commit. The versioning
model therefore starts fresh and is deliberately boring:

1. **Semver mapping by change class** (bump decided at deploy-approval time,
   recorded in the approval artifact):
   - `0.1.N` patch bump — T2 classes: docs, tests, probes, benchmarks,
     additive observability, non-behavioral performance/reliability fixes;
   - `0.N.0` minor bump — T1 changes, new tooling under `tools/`, any
     behavior-affecting change (classes H), any change touching
     persistence/scheduling semantics;
   - major (`1.0`) — reserved for human architecture decisions (e.g.,
     capability-vocabulary expansion milestones), never pipeline-driven.
2. **Tags:** `arion-v0.1.N` created on the merge commit by the deploying
   human (or a script the human runs with their own credentials — the
   pipeline holds no push rights, Doc 2 §6.1). The tag is the deployment
   record; `git describe` becomes the operator-facing version.
3. **CHANGELOG.md:** generated from proposal artifacts (id, class, tier,
   claim, evaluation report id, tag) at deploy time; human-editable before
   merge; never regenerated silently afterwards.
4. **pyproject version:** bumped in the same PR as the tag target, so the
   package version and the git tag can never disagree (a CI check enforces
   equality once CI exists — SI-0).

---

## 2. Deployment

### 2.1 PR-only path

```
experiment branch (exp/prop-...)  ──human creates PR──▶  main
        │                                                     │
        │  PR body is SCAFFOLDED, not authored, by the         │
        │  deploy manager: proposal summary, tier, gates table,│
        │  verdict, report id + hash, baseline manifest id,    │
        │  rollback plan, approval record id                   │
        ▼                                                     ▼
  pipeline has NO merge right                      human reviews + merges
```

- The merge is performed by a human on GitHub (or `git merge` locally with
  their credentials). The pipeline *cannot* merge: it holds no remote-write
  identity, and the approval record binds to hashes that a merge would have
  to match (see §4.2).
- PR review requirement: T2 → one human approval of the scaffolded PR (fast
  lane possible, §4.4); T1 → the human diff review recorded at triage IS the
  PR review (same person or a second one; identity recorded); T0 → out of
  scope (human dev workflow, normal PR review).
- CI (once it exists, SI-0) must be green on the PR head before merge —
  belt-and-braces over the evaluator's run (different machine, different
  moment; catches "green in sandbox, red in CI" drift).

### 2.2 Canary protocol (post-merge, pre-trust)

Immediately after the tag exists:

1. Fresh checkout of the tag in a clean worktree; full suite run (G0 repeat
   on the deployed artifact, not the experiment tree);
2. All 21 demo scripts executed (the repo's executable specs);
3. The proposal's own proof benchmark re-run (canary re-measurement — feeds
   Goodhart monitoring, Doc 4 §3.2 D-10);
4. A seeded smoke goal set through `build_engine` (offline, deterministic).

Canary failure ⇒ trigger T-1 (§2.3) ⇒ rollback path, no debate.

### 2.3 Monitoring window and mechanical rollback triggers

Window: **48 hours or 50 goal-cycles**, whichever comes first (the operator's
personal system may be idle; cycle count keeps the window meaningful).
Triggers are pre-committed and mechanical — evaluated from audit events and
canary re-runs, not from sentiment:

| Trigger | Condition | Class |
|---|---|---|
| T-1 canary failure | any §2.2 step fails on the tagged build | immediate rollback |
| T-2 suite red at deploy | CI/suite run on the tag fails | immediate rollback |
| T-3 error-rate breach | `task.failed` + `verification.failed` rate over the window exceeds the pre-deploy baseline rate by > 2σ (baseline from the previous release's audit data) | rollback review ⇒ default rollback |
| T-4 security report | any containment/authorization/secret-boundary regression reported (probe E09/E10 class finding, operator report, or GX retro-flag) | immediate rollback — security triggers never wait for review |
| T-5 benchmark regression in field | canary re-measurement of protected benchmarks regresses > 5% vs the pre-deploy manifest | rollback |
| T-6 operator decision | any explicit `arion deploy rollback <tag>` equivalent (CLI/PR) | rollback |

### 2.4 Monitoring artifacts

Every trigger evaluation appends to the release record: window start/end,
observed rates vs baseline, canary results, decision + actor. The record is
the evidence base for the post-release review (Doc 7 §4 cadence).

---

## 3. Rollback

### 3.1 Mechanism: revert-based, always

- Rollback = `git revert -m 1 <merge-commit>` on `main`, creating a new
  commit; **history is never rewritten** (no force-push, no rebase of main —
  the squashed-history fact, Doc 1 §6, makes a clean append-only story more
  important, not less).
- A rollback release gets its own patch bump and tag (`arion-v0.1.N+1` with
  CHANGELOG entry "Revert <proposal-id>: <reason trigger>").
- The reverted proposal's lifecycle state → `ROLLED_BACK` (terminal; Doc 3).
  Its artifacts are retained (they are the RCA input) and the approval
  record is annotated, never deleted.

### 3.2 Data/state compatibility rules (the hard part)

Code rollback is easy; *state* written by the new code is the risk. Rules,
designed around the existing persistence conventions (additive columns via
`PRAGMA table_info` checks; `schema_version` on `scheduler_events`;
revision-CAS rows):

1. **Additive-only migrations through the pipeline.** A patch may add
   columns/tables/kinds; it may not drop, rename, or reinterpret existing
   persisted data. (V8 extends to persistence: destructive schema diffs are
   `authority.vocabulary`-class rejections.)
2. **Rollback-safe reads.** New-version rows must remain readable by the
   previous version: additive columns have defaults; new event kinds are
   ignored (not crashed on) by old `EVENT_KINDS` validation… **except**
   `AuditEvent.__post_init__` currently *rejects unknown kinds* — so event-
   kind additions require a compatibility note: old readers must tolerate or
   the release record must declare "rollback requires data reset of the
   affected store" (explicit, reviewed, never silent).
3. **Checkpoints/recovery rows:** a rollback across a release that changed
   checkpoint *shape* requires the recovery registry to reconcile — the
   existing ADR-020/041/043 machinery is the reference implementation; the
   deploy-approval must state which reconciliation applies.
4. **Incompatibility ⇒ escalation:** any proposal whose patch cannot satisfy
   1–3 is not pipeline-deployable at any trust level; it becomes a human dev
   milestone with a migration plan (this is why `store.py`/`models.py` are
   T1 and schema work is reviewed line by line).
5. **The rollback drill (§3.4) is the proof**: compatibility rules are
   verified by executing a rollback, not by arguing about it.

### 3.3 Authority

Rollback *execution* is a human git action (revert + tag + push). The
pipeline may: detect triggers (§2.3), prepare the revert PR (scaffolded,
with the release record attached), and record the decision. It may never
push, merge, or revert unilaterally — the same construction as deployment.

### 3.4 Rollback drills (mandatory, before first real deploy and per release train)

1. Deploy a canary release through the full path (tag, CHANGELOG, canary,
   monitoring window opened);
2. Force trigger T-6 (operator decision) — the cheapest drill — and execute
   revert + tag + CHANGELOG;
3. Verify: suite green at the reverted tag; demo suite green; state written
   by the canary release still readable (compatibility rules §3.2.2/.3);
4. File the drill record (what broke, what didn't, time-to-rollback);
5. **Exit criterion for SI-3:** one real deploy AND one drill completed with
   recorded evidence (Doc 2 §8).

A release that touched persistence (T1 store/models changes) additionally
requires a *data drill*: write rows with the new version, roll back, read
with the old version, assert compatibility (§3.2.2/.3) before the window
closes.

### 3.5 Post-rollback lifecycle

- RCA artifact required within one release cycle: why did every gate (G0–G6,
  GX) and the canary/monitoring miss it? Gate gaps found this way become
  evaluator-config changes — **by human-signed ADR only** (E2, Doc 4 §0).
- The proposal is terminal; re-proposal requires a NEW proposal id, NEW
  evidence (fresh signals), and a fresh baseline (lifecycle invariant:
  terminal states are absorbing, Doc 3 §4.1).
- The author's trust score (Doc 4 §3.2 D-10) is decremented; two rollbacks
  by the same author/mode ⇒ that author routes to NEEDS_HUMAN for every
  subsequent proposal until the operator restores it.

---

## 4. Approval policy

### 4.1 Roles and identities

| Role | Actor identity | Notes |
|---|---|---|
| Proposer | `agent:<session>` (generator) | may create artifacts only |
| Evaluator | `agent:evaluator` | may compute verdicts only |
| Reviewer (T1 diff review, NEEDS_HUMAN decisions) | `user:<name>` | human |
| Approver (deploy approval) | `user:<name>` | human; **`agent:` actors can never approve** — enforced by checking `actor.kind == "user"` at decision commit, mirroring the runtime policy's Actor model (`orchestration/authz.py`) |
| Deployer/rollbacker | human git credentials | pipeline holds none |

Approval never transfers: approving proposal P grants nothing about P′, even
from the same author, class, or files (no blanket grants — the runtime
approval precedent is per-(task, step, fingerprint), ADR-018).

### 4.2 Decision mechanics (inherited from the runtime approval machinery)

- **One decision, once:** decision commit is atomic and conditional on the
  prior state (CAS) — the ADR-038 pattern applied to the approval inbox;
  a second decision attempt on a decided request fails closed.
- **Hash binding:** the decision record carries SHA-256 of
  (proposal.json, patch, baseline manifest, evaluation report). If the PR
  head no longer matches the bound patch hash at merge time, the approval is
  void and must be re-issued (ADR-044 compatibility-fencing pattern). This
  is designed to make "approve then sneak a change in" impossible. **Round-30 note (2026-12-05):** this is a design requirement, not a present control. No head implements the merge-time hash check; it holds only if the future merge path enforces it (`08-reliability-round-review.md` §4, T2).
- **Provenance:** decision_actor, actor chain, timestamp, reason code, and
  the report id are recorded; the audit trail gets an additive event kind
  (`improvement.approved` / `improvement.denied` / `improvement.expired`).

### 4.3 Expiry (fail closed)

- NEEDS_HUMAN items and APPROVED-but-unmerged deploys expire after **14
  days** (configurable, frozen default): state → `EXPIRED`, terminal,
  cannot be resolved afterwards — the exact ADR-019 semantics ("stale PENDING
  cannot be resolved; auditable").
- Expiry of an approved-but-unmerged deploy means the merge must restart from
  a fresh evaluation if the base moved (staleness fence, Doc 3 §4.5) —
  silence never accumulates deploy authority.

### 4.4 Trust ladder and rate limits

| Level | What is automated | What the human does | Eligibility |
|---|---|---|---|
| **L0** (today → SI-0) | nothing beyond measurement | everything: proposes, evaluates, approves, merges | default at pipeline birth |
| **L1** (SI-1) | proposal generation, baselining, sandboxed experiments, gate scripts | verdict review, approval, merge | after SI-0 exit criteria |
| **L2** (SI-2) | automatic verdict computation (ACCEPT/REJECT/NEEDS_HUMAN) | approves ACCEPTs (spot-audits REJECTs), merges | after SI-2 exit: ≥ 95% verdict agreement on audit sample, one seeded gaming attempt caught |
| **L3** (SI-3) | + canary, monitoring, revert-PR scaffolding, CHANGELOG | one-click approval of T2 fast-lane; full review for T1/H | after SI-3: one real deploy + one drill |
| **L4** (aspirational, operator decision) | fast-lane merge *proposals* for **docs-only** T2 patches (evaluation green ⇒ auto-PR-creation; merge still human) | merge | per-class, revocable, sampled-audited; **never** for anything importing `arion/` runtime modules |

Ceilings (non-negotiable at every level): T0 surfaces are outside the
pipeline; agent actors never approve; no auto-merge of runtime code; expiry
always fails closed.

Rate limits (frozen defaults, tighten on trust events):

- ≤ 3 deploys per week per change class;
- ≤ 10 open proposals per author per cycle (dedup + V11 keeps quality up);
- ≤ 1 T1 deploy per week (elevated changes are deliberately slow);
- any `REJECT(gaming.detected)` or `ROLLED_BACK` halves the author's limits
  for the next 4 cycles; two such events ⇒ NEEDS_HUMAN-for-everything until
  operator restoration (§3.5).

### 4.5 Batch, stack, and combined-approval rules

- **Stacks:** dependent experiments (e.g., E01 before E20) may merge as a
  stack only if *every* member is independently green and the stack head was
  evaluated as a unit on the stacked base (staleness fence applies to the
  stack, not just members).
- **Mixed-tier batches:** a batch containing any T1 or behavioral member
  routes the whole batch to human review (no T2 fast-lane escape hatch
  through a T1 neighbor).
- **One approval per merge commit:** the approval record binds to the PR
  head hash; a force-push or amend invalidates it (§4.2).

### 4.6 What approval never grants

- No authority over runtime authorization: an approved patch still cannot
  touch T0, still passes G4, still ships with the same fail-closed defaults
  (`bootstrap.py` policy unchanged unless a human dev milestone says so).
- No approval of *future* proposals (§4.1).
- No exemption from monitoring: every deploy, fast-lane or not, gets the
  canary + window (§2.2/§2.3) — the fast lane skips waiting, not watching.
- No persistence authority: approvals never write into Arion's runtime
  approval queue (`state/approvals.py` is T0); the pipeline's inbox is a
  separate dev-time store that *mirrors the patterns*, not the table.

---

## 5. Mission-restriction compliance map (consolidated)

| Restriction | Enforcement points |
|---|---|
| Do not push to main | §2.1 (no pipeline push identity; human merge), §3.3 (revert is human), Doc 2 §6.1 (local branches only) |
| Do not merge into production | §2.1, §4.4 L4 ceiling (docs-only fast-lane still human-merged), Doc 3 §3 (`DEPLOYED` owner = human) |
| Do not weaken security controls | T0 frozen registry (Doc 2 §5) + V2/V4/V6/V7/V8 intake rules + G4 + contract tests; §4.6 (approval grants no authority); security triggers T-4 roll back immediately without review |
| No unrestricted self-rewrite authority | runtime has no VCS/exec path (Doc 1 §2.2) and gains none; **file-write boundary is configuration-only until R-SI-1 (`08` §3);** four-role separation (Doc 2 §1); §4.1 agent actors can never approve; §4.3 expiry fails closed; §4.4 rate limits + trust ledger; hash-bound one-shot approvals (§4.2) |
