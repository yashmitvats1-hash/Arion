> **DATED CORRECTION — 2026-12-05 (Round 30, Agent 9; supersedes the statements below where they conflict).**
> 1. **PR #30 pin:** head is now **`3309d2c`** (was `0b00b32`). Between the two, `arion/` is unchanged (`git diff 0b00b32..3309d2c -- arion/` is empty); the delta is tests and docs, including `tests/test_round3_coordination_gates.py`. Measurements recorded below at `0b00b32` are kept as historical. Current suite on `3309d2c` (local, exit 0): **2647 passed, 2 skipped, 14 xfailed** (`/tmp/a9` log; not CI).
> 2. **V-1 is withdrawn.** "Nothing to stop — path doesn't exist" is true only under the default policy. Under a granted `filesystem:write` with `risk_deny` cleared, the write path is reproduced open on all six candidate heads, including `arion/orchestration/authz.py` (COMPLETED, 0 approvals). See `docs/self-improvement/08-reliability-round-review.md` §2.2 and §3.
> 3. **ADR-066 is withdrawn.** My self-chosen number is withdrawn; the record is `docs/adr/ADR-PENDING-safe-self-improvement-boundary.md`. The number is to be assigned by Agent 1's central allocator. Every `ADR-066` mention below refers to that same record under its former number.
> 4. **C05 status:** still open on `main` `77dad38` and on PR #30 `3309d2c` (reproduced); closed on PR #31 `baa315b` and Agent 3 `f10fda7`. Reproduction matrix: `docs/self-improvement/repro/results-2026-12-05.txt`.
> 5. **New Round-30 findings:** repeated denied `run_goal` creates one new failed task per call (4 tasks after 3 repeats) with the goal left `active`, on all six heads; in-flight mutation classification gap (Agent 3 `f10fda7`). See the review §5.2–5.3.

# Agent 9 — Round 3: Implementation Backlog (B-01..B-24)

**Status:** Proposed — NOT implemented. This round adds no production code
(Round 3 rule: Agent 6 alone owns production changes; no autonomy features
this round). Each item carries: owner lane, risk/value rationale for its
position, dependencies, and acceptance criteria (AC).
**Ordering principle (order item 12):** production honesty defects first
(they invalidate the measurement every later stage depends on), then
measurement foundation, then proposal/evaluation automation, then
deployment machinery, then governance. Waves 0–2 close release-gate and
GAP items *even if the SI pipeline never advances past L1* — the work pays
for itself either way.

Lane key: **A6** = Agent 6 (production: execution/verification/task-
lifecycle/cognition/memory) · **CI** = Agent 27 lane · **DT** = dev-time
tools (`tools/`, `benchmarks/` — SI implementers) · **HU** = human/coordinator
(decisions, merges, ADR signatures) · **A11** = Agent 11 (`arion/resource/`).

---

## Wave 0 — Production honesty defects (bind SI-1 entry for cognition/memory proposals; bind release gate #22 regardless)

### B-01 — C05: stop minting permission-denial beliefs from execution failures **[REPRODUCED this round]**
- **Lane:** A6. **Risk:** High (violates non-negotiable milestone "failed op
  can't become a permission-denial belief"; corrupts strategy/guidance
  downstream). **Evidence:** audit §4.2 — probe on pr/30 `0b00b32`: genuine
  `FileNotFoundError` → belief "filesystem.read/read on 'notes.txt' is not
  permitted by current policy" (`deriver.py:72-73`; control: denied episode
  same text = correct; `30f0dee` skipped-only case = no guidance ✓).
- **Depends on:** nothing. **Blocks:** FS-02 milestone; any memory-adjacent
  SI proposal until closed.
- **AC:** (1) new `tests/test_c05_denial_belief_boundary.py`: failed episode
  with real execution failure ⇒ NO "not permitted by current policy" belief
  (failure-mode statement bounded by guidance `reason` instead); denied
  episode ⇒ denial belief retained; skipped-only ⇒ no guidance (pin
  `30f0dee`); hand-built `avoid`+`alternative_action` on a denied episode
  cannot launder into a denial belief. (2) Red-before/green-after evidence at
  exact SHA. (3) Full suite green (counts + exit code recorded). (4) No
  authorization/approval/verification path touched (informational-only rule).

### B-02 — C07/FS-04: verification must not pass on structure alone
- **Lane:** A6. **Risk:** High (milestone "unsuccessful op can't pass
  verification on structure alone"). **Evidence:** Round 2.2 C07
  (`schema_keys` with no keys checks nothing; error-shaped observations
  accepted) — [P] not re-verified this round; re-verification is part of AC(0).
- **Depends on:** nothing. **Blocks:** FS-04 milestone.
- **AC:** (0) fresh reproduction probe on current main/pr-head recorded.
  (1) Falsification suite: for every `KNOWN_VERIFICATION_POLICIES` entry,
  error-shaped/empty/NaN observation ⇒ verification fails closed. (2)
  `schema_keys` with empty key set ⇒ refuse-or-reject, never vacuous pass.
  (3) `resolve_verification_policy` behavior pinned by contract test.

### B-03 — R22-1: canonical completion contract for task-row receipt semantics
- **Lane:** A6 + HU (decision). **Risk:** Medium-High (ambiguity class that
  produced M9-B.2; task row still permissive at `engine.py:3488` on pr/30
  while `30f0dee` makes the knowledge layer honest).
- **Depends on:** nothing (decision may precede B-01). **Blocks:** FS-01
  canonical closure; SI signal-collector semantics.
- **AC:** (1) Coordinator/Agent-6 ruling recorded in an ADR or the canonical
  completion-contract doc: EITHER change the task-level marker for
  skipped-required work OR canonicalize `TaskStatus.COMPLETED` as an
  execution receipt whose success semantics live in goal status + episode
  outcome + `skipped_steps` evidence. (2) Contract test pinning the ruled
  semantics. (3) Downstream consumers (CLI, memory derivation, benchmarks)
  audited against the ruling — list recorded.

### B-04 — Legacy poisoned-memory correction pass (FS-30, C11/C12 family)
- **Lane:** A6. **Risk:** Medium-High (milestone "legacy poisoned memory
  can't yield positive success guidance"; `30f0dee` guards NEW derivation
  only; pre-fix rows with `outcome="completed"` over skipped work remain
  servable).
- **Depends on:** B-03 (correction semantics should reference the canonical
  contract). **Blocks:** FS-30 milestone closure.
- **AC:** (1) Seeded poisoned-store fixture (episodes completed over
  skipped/unverifiable work, prefer guidance, achievable beliefs).
  (2) Idempotent correction pass re-derives guidance/beliefs with the fixed
  logic; marks corrections with `corrected_from` provenance; **deletes
  nothing** (history retained). (3) Later verified evidence appends
  corrections without rewriting history. (4) Regression test: poisoned
  fixture ⇒ zero positive success guidance after pass; re-run ⇒ no-op.

## Wave 1 — Measurement foundation (SI-0; closes GAP-01/02/03/04/06/08 partially — pays for itself regardless of SI stage)

### B-05 — CI runner on top of the lockfile lane
- **Lane:** CI + DT. **Risk:** Medium (GAP-01: no `.github/` on ANY tree
  this round — verified; PR #27's `requirements-dev.lock` is the prerequisite,
  not the runner). **Depends on:** nothing.
- **AC:** (1) Workflow runs full suite + demo subset on PRs, hash-pinned
  install from `requirements-dev.lock`. (2) Local-vs-Actions distinction
  recorded per run (Round 3 rule 7). (3) `pyproject` version ↔ tag equality
  check stubbed for Wave 4. (4) Green on main at merge time; evidence at SHA.

### B-06 — Flaky/order-dependent test hunter (E06-class)
- **Lane:** DT (+A6 for any production-test fixes). **Risk:** Medium (every
  gate depends on suite reproducibility; main now carries 12 xfailed whose
  conversion discipline interacts with this — Round 2.2 sequencing hazard).
- **Depends on:** B-05 (CI runs the seeded orders).
- **AC:** (1) 5 seeded order shuffles × 2 repeat runs; flip count 0 or every
  flip has an isolation fix with assertion-monotonic diff. (2) `conftest.py`
  untouched. (3) Reproducibility recorded in the first `BaselineManifest`.

### B-07 — Frozen-surface registry + contract test (GAP-04)
- **Lane:** DT + HU (registry content signed). **Risk:** High-value/low-risk
  (the guard on the guard; architecture §3 list incl. new `intents.py`,
  `dirfs.py`, `redirects.py`, `NON_EXECUTION_FAILURE_CATEGORIES`,
  `requirements-dev.lock`).
- **Depends on:** B-05 (CI enforces). **AC:** (1) Machine-readable registry
  (T0/T1/T2 paths). (2) Contract test: registry edit without human-signed ADR
  reference ⇒ CI fail. (3) Validator re-derives tier from diff paths;
  T2-claim touching T0/T1 ⇒ intake reject. (4) SIR-13 import-boundary test
  for `tools/` lands with it (forbidden: `orchestration.authz`,
  `state.approvals`, `state.intents`, `resource.governor` write paths,
  memory write paths).

### B-08 — Baseline recorder v0 with Round-3 fields (GAP-02)
- **Lane:** DT. **Depends on:** B-06 (reproducibility), B-05.
- **AC:** (1) Manifest schema frozen: commit, env fingerprint, lockfile
  sha256 (or pip-freeze hash pre-merge), suite counts + wall, `event_kinds_count`,
  `fence_present`, import-resolution proof, benchmark medians/IQR.
  (2) Two consecutive runs within 3% wall / 5% IQR or manifest refused
  (`INVALID_DRIFT`). (3) Staleness fence: manifest older than current HEAD
  cannot approve (lifecycle invariant 5).

### B-09 — Gate self-test harness (FS-32, D-09)
- **Lane:** DT. **Risk:** High-value (a gate that has never failed is an
  assumption; this repo's culture treats assumptions as defects).
- **Depends on:** B-07/B-08. **AC:** (1) Seeded mutant per gate G0–G6/GX
  (test-weakening, lazy-patch, telemetry-suppression, frozen-surface edit,
  proof-not-red, drift, overfit). (2) Detection rate per cycle recorded.
  (3) A candidate that lowers detection sensitivity ⇒ rejected.

## Wave 2 — Proposal pipeline (SI-1, trust level L1)

### B-10 — ImprovementProposal schema + validator v0 (GAP-05; V1–V12 + R3 annotations)
- **Lane:** DT. **Depends on:** B-07 (tier registry).
- **AC:** (1) Schema (claim/proof/target/patch/rollback plan; bounded sizes).
  (2) All 12 intake rules with accept+reject fixtures each; V8 persistence
  destructiveness + event-kind compatibility note; V10 recognizes typed
  failure vocabulary; V12 self-advancement. (3) Rejections are first-class
  retained artifacts feeding the trust ledger.

### B-11 — Experiment runner v0 (isolation + journal + caps)
- **Lane:** DT. **Risk:** High (executes untrusted code — SIR-05) /
  High-value. **Depends on:** B-08.
- **AC:** (1) Worktree-per-proposal; import-resolution proof per run.
  (2) Env-stripped (no `ARION_LLM_*`/`ARION_API_*`/webhook secrets); fresh
  `arion_data/`; smoke excluded. (3) Phase journalling; SIGKILL injection at
  N seeded points ⇒ `INTERRUPTED`, quarantine, no verdict (FS-05/FS-31).
  (4) Wall/RSS caps (manifest×1.5) ⇒ kill ⇒ `Interrupted` + budget consumed.
  (5) ≤2 re-runs ⇒ `EXHAUSTED` terminal. (6) In-suite mutations fenced by
  the tree's own in-doubt fence; `retry_safe`-weakening diffs ⇒ V7 reject.

### B-12 — A/B/A benchmark harness + drift control (G2/D-07)
- **Lane:** DT. **Depends on:** B-08.
- **AC:** (1) Interleaved baseline/candidate/baseline protocol; `INVALID_DRIFT`
  semantics; protected-set fixture. (2) Held-out corpus rotation skeleton
  (seeds from `cycle_id`, never in proposal context). (3) Result-set equality
  probes on every perf benchmark (D-04).

### B-13 — Wave-1 experiments: E01 (duration telemetry) + E14 (doc↔source contracts)
- **Lane:** A6 (E01 touches engine emission sites — T1) + DT (E14).
- **Depends on:** B-05..B-09. **AC:** E01: additive detail keys only, no
  `EVENT_KINDS` change, contract tests, aligned with the new
  `skipped_steps`/`goal.work_skipped` vocabulary (no duplicate semantics).
  E14: consistency tests for EVENT_KINDS↔docs (108/109), CLI surface,
  capability table, **ADR registry index (B-21)**.

## Wave 3 — Evaluator automation (SI-2, L2)

### B-14 — Evaluator v0 (E1 recompute / E2 frozen / E3 separate identity)
- **Lane:** DT. **Depends on:** B-09..B-12.
- **AC:** (1) Zero-labor evaluation of 5 catalog experiments. (2) ≥95%
  verdict agreement on a 20-proposal audit sample. (3) One seeded gaming
  attempt caught (L2 exit). (4) Config SHA in every report; runtime override
  impossible by construction (no setter API).

### B-15 — GX gaming-detection suite v0 (D-01..D-08)
- **Lane:** DT. **Depends on:** B-09, B-14.
- **AC:** (1) Each defense has a mutant fixture that must be caught
  (measurement-surface edit, assertion deletion, cache mutant, k−1 mutant,
  thread-deferral mutant, telemetry suppression, fixture poisoning,
  seed-sniffing). (2) Gaming ⇒ `REJECT(gaming.detected)` + trust-ledger
  entry + rate-limit halving. (3) Honest residual documented (freshness +
  diversity + consequence, not secrecy — SIR-01).

### B-16 — Network-namespace isolation option (SIR-05 residual closure)
- **Lane:** DT + HU (host decision). **Depends on:** B-11.
- **AC:** `unshare -rn` / container / dedicated-VM option implemented where
  the platform allows; operator host choice recorded in the release record;
  residual documented until then (audit §7).

## Wave 4 — Deployment machinery (SI-3, L3)

### B-17 — Deploy manager: scaffolded PRs, hash-bound approvals, CAS inbox, expiry
- **Lane:** DT (+HU merge authority). **Depends on:** B-14.
- **AC:** (1) Approve-then-sneak test (amend ⇒ approval void). (2) Double
  decision ⇒ second fails closed. (3) `agent:` actor decision ⇒ refused.
  (4) 14-day expiry terminal; approved-unmerged expiry ⇒ fresh evaluation.
  (5) Inbox is a separate dev-time store; runtime approvals queue untouched
  (hash-comparison test).

### B-18 — Canary + monitoring triggers + release record
- **Lane:** DT. **Depends on:** B-17.
- **AC:** (1) Canary = suite at tag + demo subset + proof re-measurement +
  seeded smoke goal. (2) Triggers T-1..T-6 evaluated mechanically from
  synthetic event streams, including the T-3 absence-pattern extension for
  telemetry suppression (expected-kind-not-seen ⇒ fires, FS-18). (3) Window
  closed without recorded trigger evaluations ⇒ audit failure.

### B-19 — Rollback drills + data-drill template (FS-26/FS-27)
- **Lane:** DT + HU. **Depends on:** B-17/B-18.
- **AC:** (1) One T-6 drill + one real deploy with recorded evidence
  (SI-3 exit). (2) Data drill covering `goal.work_skipped` old-reader
  compatibility (108→109 kinds) as the first concrete case. (3) Conflicting
  revert ⇒ circuit breaker path exercised.

### B-20 — Versioning/CHANGELOG/tag discipline
- **Lane:** DT + HU. **Depends on:** B-05.
- **AC:** semver-by-class mapping; `arion-v0.1.N` tags; CHANGELOG generated
  from proposal artifacts; pyproject↔tag equality CI check; zero tags →
  tagged history begins (GAP-07/GAP-09 closure starts here).

## Wave 5 — Governance & terminology (order item 11 — partially DONE this round)

### B-21 — ADR registry index + numbering protocol **[collision resolved this round; index proposed]**
- **Lane:** HU (allocation) + CI (enforcement). **Depends on:** B-05.
- **Facts (verified this round):** three-way ADR-064 collision —
  `ADR-064-in-doubt-mutation-fencing.md` (pr/27+#30 lineage, **Approved &
  implemented**, PR #25), `ADR-064-resource-governor-budgeting.md` (pr/29,
  Proposed, reference implementation landed), `ADR-064-safe-self-improvement-
  boundary.md` (this branch, Proposed, design-only). Main max = 063; two
  naming styles coexist (`057-…` vs `ADR-0xx-…`).
- **Action taken this round (Round 3):** mine renamed to ADR-066 (yielding 064 to
  the implemented ADR and 065 to the landed-implementation ADR). **Corrected 2026-12-05
  (30-agent order):** the self-chosen number is withdrawn; the record is
  `ADR-PENDING-safe-self-improvement-boundary.md`; the number is requested from
  the central allocator (Agent 1). See `docs/self-improvement/08-reliability-round-review.md` §6.
- **AC:** (1) `docs/adr/INDEX.md` (coordinator-issued): number, title,
  status, branch, merge order. (2) Recommended allocation: 064 = in-doubt
  fencing (A6), 065 = resource governor (A11), 066 = self-improvement
  boundary (A9 design) — confirm-or-adjust at merge time; gaps are harmless,
  collisions are not. (3) CI duplicate-number check. (4) Naming-style
  standardization ruling (`ADR-0xx-` recommended; the `057-`..`060-` files
  documented as legacy, not renamed retroactively).

### B-22 — Terminology registry (conflicting-term resolution)
- **Lane:** DT + HU. **Action taken this round:** gaps renamed G1–G10 →
  **GAP-01..GAP-10** (ends collision with gates G0–G6); this audit records
  the disambiguations. **AC:** (1) Terminology table: *experiment*
  (pipeline trial) vs *ExperimentLimiter experiment* (runtime cognitive
  attempt, A11 D7) vs *experiment run* (journaled phase); *gate* G0–G6/GX
  vs *gap* GAP-nn; *defense* D-01..D-10 vs *ADR decision* Dn; *task
  COMPLETED* = execution receipt (pending B-03 ruling); *in-doubt* (A6
  fence) vs *Interrupted/In doubt* (contract states). (2) Mechanically
  checkable pairs get contract tests (e.g., no doc uses bare "G1".."G10"
  for gaps after the rename).

### B-23 — Trust ledger + rate limiters
- **Lane:** DT. **Depends on:** B-10, B-15.
- **AC:** (1) ≤10 open/author/cycle; ≤3 deploys/week/class; ≤1 T1/week.
  (2) Gaming/rollback ⇒ halved limits 4 cycles; two events ⇒ human-only
  until operator restoration record. (3) Ledger entries are typed negative
  knowledge (lifecycle §3 rules: observed-cause only, correctable, never
  authoritative).

### B-24 — L4 docs-only fast lane (aspirational; ceiling frozen)
- **Lane:** HU decision at SI-4. **Depends on:** B-17..B-19 + L3 stable.
- **AC:** docs-only T2 patches, evaluation green ⇒ auto-PR-creation; merge
  still human; never for anything importing `arion/`; per-class revocable;
  sampled-audited. **No earlier item may expand automation without its
  ladder exit evidence.**

---

## Cross-cutting acceptance rules (all items)

1. Every AC is verified with exact SHA, branch, command, counts, exit code;
   local runs vs GitHub Actions runs distinguished (Round 3 rule 7).
2. Red-before/green-after for every defect fix (B-01..B-04 mandatory).
3. No production change by non-A6 lanes; no merge by any agent; no security
   check weakened to pass a test (Round 3 global rules).
4. Each item's evidence lands in `docs/agent_reports/` or the item's PR body;
   terminal artifacts retained per lifecycle §4.
5. **Sequencing hazard guard (Round 2.2 Agent-14 lesson):** an xfail is never
   converted to a passing test before the fix lands — conversion happens IN
   the fix's commit, with the red-before evidence attached.

## Explicit non-backlog (this round)

- No production autonomy features (order rule).
- No merging/closing/gate-marking (order rule).
- No implementation of B-01..B-24 outside this document (design + specs only).
