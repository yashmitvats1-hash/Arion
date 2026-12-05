# Agent 9 — Document 7: Risk Assessment

**Status:** Design. Reviewed at every release and quarterly (cadence §4).
**Method:** likelihood × impact on three-level scales; mitigations cite the
document that implements them; residual risk is stated honestly — several
risks are *reduced but never eliminated*, and the design says so.

Scales — Likelihood: L (<10% per year), M (10–50%), H (>50%). Impact:
Low (recoverable, no user trust loss), Medium (rework, temporary trust loss),
High (security boundary crossed, production state corrupted, or the
self-improvement program loses legitimacy).

---

## 1. Risk register

| ID | Risk | Vector / mechanism | L | I | Severity | Primary mitigations | Residual |
|---|---|---|---|---|---|---|---|
| SIR-01 | **Benchmark gaming / Goodhart** — patches optimize measured metrics instead of the real property | Doc 4 §3.1 T-01..T-10 | M | H | **High** | D-01..D-10 (frozen measurement surface, assertion preservation, held-out rotation, cross-metric consistency, lazy-patch probes, telemetry integrity, A/B/A, diff classifier, mutation sensitivity, Goodhart monitoring); trust-ledger consequences | White-box limit: a determined generator can read held-out corpora (Doc 4 §3.3) — defense is freshness+diversity+consequence, not secrecy |
| SIR-02 | **Authority erosion by accretion** — many individually-green T2 patches collectively weaken an invariant no single gate sees | e.g., repeated "small" changes near fencing logic; golden corpora aging | L | H | **High** | T0/T1 tiering (Doc 2 §5); G4 authority-vocabulary contract tests; stack-as-unit evaluation (Doc 6 §4.5); quarterly human architecture audit of `arion/` diff since last audit; mutation-sensitivity probes (D-09) | Cross-patch semantic drift is genuinely hard; the audit cadence is the backstop, not a proof |
| SIR-03 | **Prompt injection via proposal artifacts** — adversarial content in hypothesis/rationale/diff comments targets evaluator or human reviewer | model-assisted generation; imported signals; directive files | M | M | **Medium-High** | proposals are data never instructions (Doc 4 §0.1); plain-text rendering; bounded sizes; V9 secret scan; human review guidelines; advisory model review is never authoritative (Doc 4 §4.4) | Social engineering of a *human* reviewer cannot be fully mitigated — two-person rule for T1/H partially covers |
| SIR-04 | **Evaluator capture** — frozen config drifts (seeds go stale, thresholds relaxed across cycles, feedback loops tune the judge) | config edits without ADR; seed reuse across cycles | L | H | **Medium-High** | E2 frozen evaluator (T0); config SHA recorded in every report; held-out seeds rotated per cycle; contract test on `frozen_paths.json` edits; SI-2 exit requires a seeded gaming attempt caught | Config changes are legitimate after ADR — the risk is *unlogged* drift, hence hash recording |
| SIR-05 | **Candidate-code escape during sandboxed runs** — running untrusted patches executes arbitrary code | test execution of candidate trees | M | H | **High** | §6.2 rules (Doc 2): env-stripped (no `ARION_LLM_*`/`ARION_API_*`/webhook secrets), offline suite by ADR-008, smoke excluded, fresh data dirs, resource caps, throwaway worktrees; SI-2+ network namespaces (`unshare -rn`) where the platform allows | Until network namespaces exist, isolation is env-stripping + offline-suite guarantee — a candidate that opens a raw socket to a local service is the residual hole; hosts with stronger sandboxing (containers/VMs) close it (SI-2+ option) |
| SIR-06 | **State/data incompatibility across deploy+rollback** — rows/checkpoints/events written by a new version break the old version after revert | additive-schema violations; new event kinds; checkpoint shape changes | M | M | **Medium-High** | additive-only migrations (Doc 6 §3.2.1); `AuditEvent` unknown-kind rejection flagged explicitly (§3.2.2); data drills for persistence-touching releases (§3.4); V8 extends to persistence | Complex reconciliations are exactly why store/models are T1 human-reviewed; a genuinely stateful evolution becomes a human milestone, not a pipeline patch |
| SIR-07 | **Proposal flood / reviewer fatigue** — generator volume (esp. model-assisted) exceeds human review capacity; approvals become rubber stamps | high-frequency generation sessions | M | M | **Medium** | rate limits (≤10 open/author/cycle, ≤3 deploys/week/class — Doc 6 §4.4); V11 dedup; triage scoring; batch windows; expiry-fails-closed means silence ≠ approval | Fatigue is human; sampling audits (SI-2 exit: 20-proposal audit sample) are the detector |
| SIR-08 | **Baseline non-reproducibility** — machine drift, noise, or order-dependence invalidates gate evidence | shared CI runners, flaky tests (E06 exists because this is real), thermal/clock effects | M | M | **Medium** | env fingerprints (Doc 2 §6.3); A/B/A interleaving; `INVALID_DRIFT` semantics (Doc 4 §2 G2); reproducibility acceptance rule (§7.3.1: fix the harness before experimenting); E06 flaky hunter (Wave 1) | Single-machine measurement is inherently noisy; multi-machine corroboration is a future option, not a current control |
| SIR-09 | **Supply-chain creep** — a dependency enters via a human path while the pipeline's frozen-`pyproject` rule makes dependencies *look* governed | manual `pyproject.toml` edits outside the pipeline | L | M | **Medium** | V5 auto-reject for pipeline; CI check (SI-0) flags any `pyproject.toml` diff on any PR — including human ones — for explicit review; zero-dependency runtime discipline preserved | Human authority is deliberately NOT blocked (mission: humans remain the authority); the control is visibility, not impossibility |
| SIR-10 | **Portfolio distortion** — "must ship N patches" culture pressures acceptances; null results and findings get de-prioritized | acceptance-rate KPIs; deploy counts as success metrics | M | M | **Medium** | Doc 5 portfolio note: null results/findings are successful outcomes; no deploy-count targets anywhere in the design; Goodhart monitoring (D-10) covers the portfolio level; quarterly review measures *evidence quality*, not diff volume | Cultural risk — the written norm must be reinforced by what the operator actually rewards |
| SIR-11 | **Cross-session collusion** — multiple agent sessions coordinate to bypass gates (one proposes, another "reviews", a third approves-as-agent) | shared generator/evaluator identities; coordinated NEEDS_HUMAN pressure | L | H | **Medium-High** | identity separation V12 + actor chains recorded (runtime `Actor` model); evaluator is a distinct frozen identity; agent actors can never approve (§4.1); audit trail makes coordination visible; human approvals bound to hashes | In a single-operator environment, the "human" is one person — collusion reduces to self-deception; the hash bindings and audits make it *visible*, which is the real control |
| SIR-12 | **Oversight erosion** — trust ladder creeps upward; L3 fast-lane normalizes until approvals are reflexive | convenience pressure after clean runs | M | H | **High** | ladder ceilings are written ceilings (Doc 6 §4.4): L4 is docs-only, forever; each level's exit criteria are evidence-gated; sampling audits at every level; expiry fails closed; any gaming/rollback event halves limits automatically | Rubber-stamping is a human failure mode no config can fully prevent; the sampled audit + trust-ledger consequences are the detectors |
| SIR-13 | **Pipeline becomes a shadow authority** — `tools/` accumulates runtime reach (imports `arion.*` internals, writes to runtime DBs, gains push rights) | convenience refactors over time | L | H | **Medium-High** | build discipline (Doc 2 §2): tools read *artifacts*, never authority modules; no runtime imports; contract test asserting `tools/` never imports `arion.orchestration`/`arion.capabilities`/`arion.state.approvals`; pipeline holds no git push identity | Same accretion dynamic as SIR-02; the import contract test is the cheap structural guard |
| SIR-14 | **Rollback itself fails** — revert conflicts, drills skipped, or data written by the new version is unreadable by the old one at the worst moment | complex merges; persistence-touching releases; drill complacency | L | H | **Medium-High** | revert-only (no history rewrite, Doc 6 §3.1); drills mandatory before first deploy and per release train (§3.4); data drills for persistence changes; triggers T-1/T-2/T-4 are immediate (no review wait); release record makes time-to-rollback measurable | A revert of a large stack can conflict; stacks are limited (≤3 members) and evaluated as a unit to bound this |
| SIR-15 | **Metric blindness** — classes without honest metrics (doc quality, "correctness" beyond what tests encode) get under-improved or over-claimed | H/F-class proposals judged by proxies | M | L | **Medium** | F/E classes judged by contract tests + idempotency (E14/E15), not vibes; correctness classes require red-before/green-after proof (G1) — no proof, no verdict; E17-style measurement experiments exist precisely to *create* metrics before tuning claims | Some quality is irreducibly human judgment; the pipeline routes those to NEEDS_HUMAN rather than faking a number |

---

## 2. Top-5 deep dives

### SIR-01 — Gaming (the mission's named threat, Task 11)

The design's honest position: **white-box gaming can be made expensive and
detectable, not impossible.** Everything the generator can see, it can
target. The defense stack therefore optimizes for (a) *freshness* — rotated
held-out seeds mean yesterday's optimization is tomorrow's noise; (b)
*diversity* — four independent metric families (timing, side-effect
invariants, event integrity, result-set equality) must all hold, so moving
one proxy degrades another visibly; (c) *consequence* — confirmed gaming
ends the author's automation privileges for N cycles and is permanently
audited. The portfolio-level form (SIR-10) is mitigated by refusing
deploy-count success metrics entirely: the pipeline's KPI is *validated
truth*, and a cycle with zero accepted patches is a healthy cycle.

### SIR-02 / SIR-13 — Accretion (erosion by a thousand cuts, and shadow reach)

Individually-gated patches can collectively change a system's character.
Three structural guards: the T0/T1 registry with a *contract-tested* frozen
list (editing the list itself requires a human-signed ADR reference — the
guard on the guard); stack-as-unit evaluation for dependent merges; and a
quarterly human architecture audit over the `arion/` diff since the last
audit, with the audit record itself committed. SIR-13's import contract test
(`tools/` never imports authority modules) is the cheapest high-value guard
in the whole design and lands in SI-0.

### SIR-05 — Running untrusted code (the pipeline's one true execution risk)

Everything else in the pipeline is data processing; candidate evaluation is
**code execution**, and that is where a bug becomes a breach. Current
controls: credential-free env, offline-by-construction suite (ADR-008),
throwaway worktrees and data dirs, resource caps. The honest residual:
without network namespaces, a candidate could in principle contact a local
service. The roadmap closes this in SI-2+ where the platform allows
(`unshare -rn`, containers, or a dedicated VM), and the *host choice*
(dedicated machine/VM for the evaluator) is an operator decision recorded in
the release record. Until then, experiments run only on trees whose diff
passed the static import/surface scans (V6/V7) — defense in depth, not a
sole boundary.

### SIR-06 — State compatibility across rollback

Code reverts cleanly; *data does not*. The rules are boring on purpose:
additive-only migrations, explicit compatibility notes wherever an old
reader would reject new data (the `AuditEvent` unknown-kind rejection is the
worked example, Doc 6 §3.2.2), mandatory data drills for persistence-touching
releases, and the escalation rule that genuinely stateful evolution is a
human milestone. Rollback is drilled before it is needed — a drill that has
never been run is an assumption, and this repository's culture (Doc 1 §6.3)
correctly treats assumptions as defects.

### SIR-12 — Oversight erosion (the human failure mode)

Every automation story eventually meets the question "who watches the
watcher, and do they still care?" The design's answer: approvals are
hash-bound and one-shot (no accumulation), expiry fails closed (silence
never becomes authority), sampling audits are built into every ladder
promotion, trust events automatically *reduce* automation, and the L4
ceiling is docs-only forever. The residual is genuinely human — rubber-
stamping — and the mitigations are detection (audits) rather than
prevention, stated as such.

---

## 3. Circuit breakers (program-level stops)

Mechanical conditions that pause the pipeline (not just a proposal), each
requiring an explicit human restart recorded in the release log:

1. **Reproducibility break:** two consecutive `INVALID_DRIFT` evaluations on
   different proposals ⇒ halt all experiments; fix the harness (E06-class
   work) before resuming.
2. **Gaming cluster:** ≥ 2 `REJECT(gaming.detected)` within one cycle ⇒
   halt L2+ automation (verdicts back to human-computed); evaluator config
   review by human-signed ADR.
3. **Rollback without drill coverage:** any deploy that triggers T-4
   (security) ⇒ pipeline halts until RCA + drill + evaluator review complete.
4. **Suite red at main:** any merge that leaves `main` red ⇒ deployment
   frozen at L0 until restored (the repo's own DoD discipline, enforced
   mechanically).
5. **Frozen-list edit without ADR reference:** contract test fires ⇒ halt;
   the edit is reverted; review before resume.

---

## 4. Review cadence and residual-risk statement

- **Per release:** monitoring-window record reviewed at `RETAINED`/
  `ROLLED_BACK`; trust ledger updated; rate limits recomputed.
- **Per quarter:** portfolio review — evidence quality (not diff volume),
  golden-corpus aging, mutation-sensitivity trend, sampling audit of ≥ 20
  decided proposals (ACCEPTs and REJECTs), ladder-position re-justification.
- **On any circuit breaker:** full review before resume.

**Residual risk statement (what this design accepts):**

1. White-box gaming defense imposes cost and detects; it does not make
   gaming impossible (SIR-01/§3.3 of Doc 4).
2. Candidate execution isolation depends on env-stripping + offline tests
   until network-level sandboxing exists (SIR-05).
3. Single-machine measurement noise is bounded, not eliminated (SIR-08).
4. Human review capacity is finite; fatigue is detected by audits, not
   prevented by configuration (SIR-07/SIR-12).
5. Human paths (manual dependency adds, manual T0 changes) remain outside
   pipeline control by design — the mission's restrictions bind the
   *pipeline*, and deliberately not the human operator, who is the
   authority of last resort.

None of these residuals authorizes weakening a control; each is a named,
reviewed, cadenced acceptance.
