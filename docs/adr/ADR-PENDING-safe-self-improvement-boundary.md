# ADR (number PENDING) — Safe self-improvement boundary: Arion proposes, evidence decides, a human approves

- **Status:** Proposed — DESIGN ONLY. No number assigned.
- **Number:** **PENDING — requested from Agent 1 (central ADR allocator).** This
  record does not assign itself a number. History: the author self-chose 064
  (Round 3 draft, colliding with the in-doubt fencing record on PR #30 and the
  governor record on PR #29), then 066 (Round 3, 2026-12-04). Both self-chosen
  numbers are **withdrawn on 2026-12-05** under the 30-agent order ("correct the
  ADR title/number discrepancy through the central allocator, not by inventing a
  number"). The file name, title and internal references now carry the
  `PENDING` placeholder; the convention matches `ADR-PENDING-resource-governor-budgeting.md`
  on PR #29. Current allocations observed on the candidate heads are recorded in
  `docs/agent9-round3-self-improvement-audit.md` (dated correction, 2026-12-05).
  Gaps formerly cited as G1–G10 are renamed **GAP-01–GAP-10** to end the
  collision with evaluation gates G0–G6. No source, test, dependency, or
  configuration change accompanies this ADR. Implementation sequencing begins only
  on operator ruling (SI-0 entry, Doc 2 §8).
- **Round-30 review:** `docs/self-improvement/08-reliability-round-review.md`
  (2026-12-05) — records two corrections to the decision basis: the
  "no code-write path" premise is configuration-dependent, not structural, and
  Decision D1 is amended accordingly (see that document §2).
- **Deciders:** Arena AI (engineering agent — Agent 9 mission, author);
  human operator (pending ruling).
- **Baseline (Round 1, historical):** `8e490ef` (merge PR #15, `main`). Suite at baseline:
  **2055 collected, 2053 passed, 2 skipped, 0 failed, exit 0** (two
  independent runs; wall ≈ 222 s on the audit machine; env fingerprint
  recorded in `docs/self-improvement/02-self-improvement-pipeline.md` §7.4).
- **Mission:** Agent 9 — "Safe self-improvement and code evolution": design a
  system by which Arion proposes improvements to its own software, tests them
  rigorously, and adopts only validated changes.
- **Restrictions honored:** no push to main; no merge into production; no
  weakening of security controls; no unrestricted authority to rewrite
  itself (§Decision D7 maps each restriction to its enforcement point).
- **Related:** ADR-006 (capability/permission model), ADR-009
  (resource-aware authorization), ADR-013 (memory informs, never authorizes),
  ADR-018/019/038/044 (approval queue, expiry, atomic decisions,
  compatibility fencing), ADR-057 (the model may propose; Arion decides),
  ADR-060 D4/D5 (registry-authoritative verification), ADR-062 (declaration
  contract, refuse-at-registration).
- **Package:** `docs/self-improvement/` — `01-workflow-audit.md` (evidence
  base), `02-self-improvement-pipeline.md` (architecture, generator,
  bottleneck detection, isolation, baselines, roadmap),
  `03-patch-lifecycle.md` (state machine), `04-evaluation-framework.md`
  (gates, evaluator, thresholds, gaming detection),
  `05-experiment-catalog.md` (20 experiments),
  `06-rollback-approval-policy.md` (deployment, rollback, approvals),
  `07-risk-assessment.md` (register, circuit breakers, residual risks).

---

## Context

The mission asks whether Arion can safely improve its own software. The audit
(`01-workflow-audit.md`) establishes three facts that shape the entire design:

1. **The runtime cannot rewrite itself under the default policy.** The only
   mutating capabilities are DENIED by the default policy
   (`allowed_scopes={"filesystem:read", "git:read"}`); there is no VCS-write
   path (`git.log` reads `.git` metadata; no commit/branch/checkout/push/shell)
   and no execution path (no subprocess, no shell, anywhere in `arion/`).
   **Correction (2026-12-05, Round-30 Agent 9 review):** this is
   *configuration-dependent*, not structural. The mutating capabilities are
   registered against the checkout root (`arion/interfaces/cli.py` passes
   `sandbox_root=repo root`) and carry no protected-path list, so an operator
   policy that grants `filesystem:write` and clears the default `risk_deny={"high"}`
   lets the runtime write into `arion/**`, `.git/hooks/*` and `.github/**`.
   See `docs/self-improvement/08-reliability-round-review.md` §3 (reproduced on
   `main`, `pr/29`, `pr/30`, `pr/31`, Agent 3 and Agent 27 branches).
2. **A governed proposal channel already exists — for memory.** Reflection,
   guidance, and strategy learning implement exactly the required shape:
   bounded, schema-validated, provenance-carrying proposals that are
   informational, fail closed on invalid output, and never authorize
   (ADR-013; `reflection_schema` rejects authority-bearing fields). Code
   evolution needs the same shape one level up.
3. **The missing pieces are measurement and process, not permission.** No
   CI, no benchmark harness, no baseline manifests, no frozen-surface
   registry, no proposal artifact format, no experiment-isolation
   convention, no versioning/tags/CHANGELOG, no rollback drills (gaps
   GAP-01–GAP-10, audit §6.1). All are buildable additively without touching a
   single authority module.

The project's own history supplies the threat model: M9-B.2 exists because a
completion note claimed a green suite that was red at the merge base
(ADR-062 Context — 16 failures of 1979 traced to one line). A
self-improvement pipeline that trusts claims — its own or a generator's —
will reproduce that failure at machine speed. Anti-gaming machinery is not
an optional extra; it is the point.

## Governing invariants

> **Arion proposes. Evidence decides. A human approves. Git records.**

> **A proposal is data. A proposal is never executed, never merged, and
> never self-approved.**

> **The improvement path never owns the authority path.**

These extend, rather than replace, ADR-057 ("the model may propose; Arion
decides") and ADR-013 ("memory informs planning; memory never authorizes").

## Decision

### D1 — Two planes; the pipeline exits the runtime as data

The runtime plane observes (audit events, seeded probes, suite telemetry,
resource snapshots) and emits bounded `ImprovementSignal`/`BottleneckReport`
artifacts. The dev-time plane (proposed `tools/`) generates, validates,
baselines, experiments, and evaluates. The git/human plane is the only plane
that can change `main`. Four roles — generator, runner, evaluator,
approver/deployer — never overlap on one proposal (Doc 2 §1). The runtime
gains **no** new capability, scope, or write path, and no tool in the runtime
applies a patch. **Amended 2026-12-05:** the statement that the runtime could
never change its own source is *not* structural. Existing `filesystem.write` and
`filesystem.append` are registered against the checkout root with no
protected-path deny, so their safety depends on policy configuration. Decision
D1 therefore carries a precondition: **R-SI-1** (a non-configurable
protected-path deny for `arion/`, `tests/`, `scripts/`, `.github/`, `.git/`,
`pyproject.toml`, lock files and the policy/authorization modules, enforced in
the capability layer independent of `ResourcePolicy`) must land, with
reproduction tests, before any SI-stage component runs against a tree the
runtime can write to. Owner: Agent 6 (production); design: Agent 9 (Doc 08).

### D2 — Three change tiers with a contract-tested frozen registry

T0 FROZEN (auto-rejected at intake; human development only): authorization,
approvals, capability contract + implementations, model-output boundaries,
error boundary, lock semantics, event-kind vocabulary, the measurement
surface (benchmarks, evaluator config, test infrastructure, CI), and
packaging/dependencies. T1 RESTRICTED (pipeline-eligible with elevated gate
+ mandatory human diff review): engine, scheduler, persistence, bootstrap,
retrieval/guidance/strategy constants, planner internals, notifications.
T2 OPEN (standard gates): docs, new tests/scripts/tools, benchmarks,
additive observability, demos. The registry is machine-readable and guarded
by a contract test: editing it requires a human-signed ADR reference (the
guard on the guard). (Doc 2 §5.)

### D3 — Proposals are validated artifacts, refused at intake like bad declarations

`ImprovementProposal` is a versioned, bounded JSON artifact (claim, evidence,
target, patch, proof, rollback plan). `ProposalValidator` enforces twelve
fail-closed rules (schema, tiers, bounds, test integrity incl.
assertion-count monotonicity, dependencies, forbidden imports, surface
expansion, authority vocabulary, secrets, claim/diff consistency,
duplication, self-advancement). A proposal the pipeline cannot govern is
refused at intake, never discovered later — the ADR-062 D1 discipline
applied to code evolution. Model-assisted generation is optional and treats
model output exactly as M9-A treats model plans: untrusted, bounded,
schema-validated, deterministically fallen back from. (Doc 2 §4.)

### D4 — Independent evaluator; gates, not judgment

The evaluator is a separate frozen process that **recomputes** every claimed
metric (E1), whose config cannot be moved by the thing it judges (E2), and
which shares no state or identity with the generator (E3). Seven hard gates:
G0 suite integrity (run twice), G1 proof test (red-before/green-after,
evaluator-reproduced — ADR-060 D4's "registry outranks the plan" applied to
claims), G2 no-regression + A/B/A drift control, G3 significance
(`delta ≥ max(3σ, min_meaningful[class])`), G4 security surface (zero T0
diff re-derived from the patch, import scans, authority-vocabulary contract
tests), G5 behavioral golden corpus + demos (declared behavior changes cap
the verdict at NEEDS_HUMAN, forever), G6 diff hygiene. Verdicts are
computed by fixed rules: ACCEPT / REJECT / NEEDS_HUMAN. (Doc 4 §2, §4.)

### D5 — Gaming detection is a first-class gate (GX)

Threat catalog T-01..T-10 (measurement-surface edits, test weakening,
verification trivialization, seed overfitting, lazy patches, proxy myopia,
telemetry suppression, baseline poisoning, evaluator capture,
too-good-to-be-true) with ten mapped defenses D-01..D-10: frozen
measurement surface, assertion preservation, rotated held-out corpora,
cross-metric consistency, lazy-patch side-effect probes, telemetry-integrity
invariants, A/B/A drift control, diff-vs-claim classification,
mutation-sensitivity probes, and longitudinal Goodhart monitoring. The
white-box limit is stated honestly: defense = freshness + diversity +
consequence (trust ledger, rate-limit halvings), not secrecy. (Doc 4 §3.)

### D6 — Versioned deployment; revert-only rollback; drills before trust

Deployment is a human-created, human-merged PR with a scaffolded body bound
by SHA-256 to the proposal, patch, baseline manifest, and evaluation report
(ADR-044 pattern); semver-mapped patch/minor bumps; `arion-v0.1.N` tags;
generated CHANGELOG. Post-merge canary + a 48h/50-cycle monitoring window
with six pre-committed mechanical triggers (security triggers roll back
without review). Rollback is `git revert` + new tag, never history rewrite;
state compatibility rules (additive-only migrations, explicit
old-reader-compatibility notes, mandatory data drills for persistence
changes); rollback drills are mandatory before the first real deploy and per
release train. (Doc 6 §1–§3.)

### D7 — Approval policy mirrors the runtime approval machinery; authority never transfers

Deployment approvals reuse the proven lifecycle shapes — one decision once
(CAS, ADR-038), hash-bound compatibility fencing (ADR-044), 14-day expiry
that fails closed (ADR-019) — in a separate dev-time inbox that never
writes into the runtime approval queue (T0). Decision actors must be
`user:` kind: **agent actors can never approve**. No blanket grants; no
approval of future proposals; fast lanes skip waiting, never watching. A
trust ladder (L0→L4) gates automation expansion on evidence (SI exit
criteria, audit-sample agreement ≥ 95%, one caught gaming attempt); L4 is
docs-only forever. Rate limits and trust-ledger consequences tighten
automatically on gaming detections and rollbacks. (Doc 6 §4.)

### D8 — Restriction compliance (each mission restriction → enforcement)

| Restriction | Enforcement |
|---|---|
| Do not push to main | pipeline holds no push identity; deploy/rollback are human git actions (D1, D6; Doc 2 §6.1, Doc 6 §2.1/§3.3) |
| Do not merge into production | human-only merge at every trust level; L4 ceiling is docs-only and still human-merged (D7; Doc 6 §4.4) |
| Do not weaken security controls | T0 frozen + contract test (D2); intake rules V2/V4/V6/V7/V8 (D3); G4 (D4); GX (D5); approval grants no authority (D7); security triggers roll back immediately (D6) |
| No unrestricted self-rewrite | runtime has no code/VCS/exec path and gains none (D1); four-role separation; agents never approve; expiry fails closed; hash-bound one-shot approvals; circuit breakers pause the program (Doc 7 §3) |

### D9 — Roadmap: measurement before autonomy

SI-0 measurement foundation (CI, benchmark harness v0, baseline recorder,
frozen-registry contract test, validator v0) → SI-1 proposal export with the
human loop (L1) → SI-2 evaluator automation (L2; exit: zero-labor
evaluation of 5 experiments, ≥95% verdict agreement, one seeded gaming
attempt caught) → SI-3 deployment machinery + first drill + first real
deploy (L3) → SI-4 optional trust expansion with written ceilings. The
twenty catalogued experiments (Doc 5) are the initial portfolio; waves are
ordered so measurement prerequisites (E01 durations, E06 flaky hunter) land
first, and null results/findings count as successful outcomes — the
pipeline's KPI is validated truth, not diff volume.

## Consequences

**Positive:**

- Self-improvement becomes possible at all: today no change Arion proposes
  can be tested or adopted; after SI-1/SI-2 a proposal can traverse
  propose→baseline→experiment→evaluate→approve→deploy→monitor with zero
  human measurement labor and one human decision.
- The authority surface is untouched by construction: the frozen registry
  and the runtime's missing write paths mean "Arion weakens its own security"
  is not an available action for any component of this design.
- Every adoption decision is reproducible and auditable: hash-bound
  artifacts, retained evidence, mechanical triggers, RCA-on-rollback.
- The anti-gaming stack doubles as measurement hygiene for the *human*
  workflow: CI, benchmarks, baselines, contract tests, and drills are useful
  with or without the pipeline (they close gaps GAP-01–GAP-08 independently).

**Negative / costs:**

- Substantial new dev-time tooling (`tools/`, `benchmarks/`, `proposals/`,
  approval inbox) to build and maintain, milestone by milestone.
- Human review burden is real and permanent (T1 diff reviews, H-class
  approvals, sampling audits, drills, quarterly portfolio review); the
  design detects rubber-stamping but cannot prevent it (SIR-12).
- Speed: significance bands, A/B/A interleaving, and doubled suite runs make
  one evaluation cycle minutes-to-hours; deliberately slower than "just
  merge it".
- Honest residuals (Doc 7 §4): white-box gaming is cost-imposed, not
  impossible; candidate-execution isolation is env-level until
  network-level sandboxing exists; single-machine noise is bounded, not
  eliminated.

**Neutral:**

- The runtime codebase is unchanged by this ADR; the first implementation
  slice (SI-0) adds only `tools/`, `benchmarks/`, CI, and contract tests.
- Existing conventions are extended, not replaced: the approval lifecycle
  patterns, verification-authority discipline, declaration-contract
  refusals, and evidence-culture docs all continue as the templates.

## Alternatives considered

1. **A runtime `code.write`/`git.commit` capability + self-merge with tests
   as the only gate.** Rejected: violates the mission restrictions
   directly; makes the test suite the sole judge (the exact Gaming vector
   T-01/T-02 targets); grants the runtime a write path the architecture has
   deliberately never had.
2. **No self-improvement channel at all (status quo).** Rejected: forgoes
   eight measurable improvement classes (Doc 1 §7.1) and leaves the
   development workflow's measurement gaps (GAP-01–GAP-08) unfunded; the audit shows
   the gaps are cheap to close and expensive to keep.
3. **Full autonomy with rollback as the only safety net.** Rejected:
   rollback cannot undo reputation, trust, or state-compatibility damage
   (SIR-06), and "we'll revert it" is an assumption — this repository's own
   culture treats unverified claims as defects (ADR-062 Context).
4. **Evaluator = the proposing agent's own test runs (no separation).**
   Rejected: self-reported metrics are the M9-B.1 failure mode
   ("Full suite: PASS" claimed, suite red at merge base) machine-generated
   at scale; E1/E3 exist because claims must be recomputed by a different
   identity.
5. **Single trust level (human-in-the-loop forever).** Rejected as the
   *terminal* design but adopted as the *starting* one: L0/L1 are exactly
   this; the ladder promotes only on evidence, and the ceilings (T0,
   agent-never-approves, docs-only L4) never move.

## References

- `docs/self-improvement/01-workflow-audit.md` — audit evidence, capability
  inventory, gap analysis GAP-01–GAP-10, measurable-class taxonomy.
- `docs/self-improvement/02-self-improvement-pipeline.md` — architecture,
  bottleneck detection (M1–M6), proposal generator + validator (V1–V12),
  tiers, isolation, baselines (measured at `8e490ef`), roadmap SI-0..SI-4.
- `docs/self-improvement/03-patch-lifecycle.md` — state machine, fencing
  invariants, walkthrough, retention map.
- `docs/self-improvement/04-evaluation-framework.md` — gates G0–G6, GX
  gaming suite (T-01..T-10 / D-01..D-10), evaluator design, thresholds,
  rejection codes, calibration verdicts.
- `docs/self-improvement/05-experiment-catalog.md` — 20 experiments
  (SI-E01..SI-E20) in four waves.
- `docs/self-improvement/06-rollback-approval-policy.md` — versioning,
  deployment, canary, triggers, revert-based rollback, drills, approval
  policy, trust ladder, rate limits.
- `docs/self-improvement/07-risk-assessment.md` — register SIR-01..SIR-15,
  circuit breakers, cadence, residual-risk statement.
