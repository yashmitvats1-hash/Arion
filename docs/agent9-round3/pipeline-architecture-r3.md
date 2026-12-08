# Agent 9 — Round 3: Revised Self-Improvement Pipeline Architecture

**Status:** Design. Supersedes `docs/self-improvement/02-self-improvement-pipeline.md`
as the *operative* architecture; Round-1 Doc 02 remains the historical design
rationale. Verified against live trees this round (main `77dad38`, pr/30
`0b00b32`, pr/29 `865a55c`, pr/27 `563f7f4`, branch `c651491`).
**Companions:** `patch-lifecycle-r3.md` (states), `failure-scenarios.md`
(32 scenarios), `implementation-backlog.md` (B-01..), and the main audit
`docs/agent9-round3-self-improvement-audit.md`.

---

## 1. What changed since the Round-1 design (verification deltas)

Round-1 Doc 02 was written against `8e490ef`. Re-verified this round:

| Round-1 fact | Round-3 status (verified) |
|---|---|
| `arion/` = 72 modules, no code-write/VCS-write/exec path | **Holds on main** — `git diff 8e490ef..origin/main -- arion/` is EMPTY; main `arion/` identical to the audited baseline |
| Default policy `allowed_scopes={"filesystem:read","git:read"}` | **Holds** — `bootstrap.py:127` unchanged on main AND pr/30 (no bootstrap diff) |
| 108 `EVENT_KINDS` | **Holds on main** (108). pr/30 adds `goal.work_skipped` → **109** (additive; old-reader compatibility note required — FS-26) |
| G1 "No CI" | **Still open** — no `.github/` on any tree (main, #27, #29, #30, mine). PR #27 lands `requirements-dev.lock` (hash-pinned test deps "for the CI lane") — a prerequisite, not a runner |
| G2–G10 gaps | All still open on main; renamed **GAP-02..GAP-10** this round to end the G#/G# collision with gates G0–G6 (order item 11) |
| Suite baseline 2055/2053/2 @ `8e490ef` | **Stale** — Round-3 re-measurement in the audit §3 (main + pr/30 worktrees) |
| "21 demo scripts + 3 helper workers" | **Holds** — 21 `scripts/demo_*.py` + 3 `scripts/_*` helpers on main (a grep for `demo_` also matches `_lock_demo_worker.py`; the strict count is 21) |
| 181 test modules | **Stale** — 184 test `.py` files on main |
| No experiment-isolation convention | **Partially precedent-set** — this round's audit ran candidate trees in throwaway git worktrees (`/tmp/r3-main`, `/tmp/r3-pr30`) with import-resolution verification; the convention is now demonstrated, still not codified (GAP-06 open) |

**New production surface the Round-1 design did not know about** (all on the
pr/25→#27/#30 lineage, none merged to main):

1. **Mutation-intents journal + in-doubt fence** (Agent 6 ADR-064-in-doubt,
   PR #25): `arion/state/intents.py`, `mutation_intents` table,
   `_fence_task_on_in_doubt_mutation` at task resume and the dispatch
   choke point; recovery-capability invariant refuses dispatch of
   journaled replay-unsafe mutations without a usable recovery mechanism.
2. **Memory-honesty layer** (pr/30 `30f0dee`): typed non-execution failures
   (`skipped_work`, `unverified`; `NON_EXECUTION_FAILURE_CATEGORIES`,
   `models.py:29`); prefer-beliefs only from `completed|recovered` episodes;
   skipped/unverifiable work teaches nothing; `apply_guidance_to_steps`
   takes `goal_description` and never substitutes away explicitly-named work
   (PATH B closed); permanent 28-test invariant suite
   (`tests/test_false_success_memory_invariant.py`).
3. **Capability hardening** (pr/30): `arion/capabilities/dirfs.py`
   (dirfd-based TOCTOU-safe containment), `arion/capabilities/redirects.py`
   (per-hop redirect authorization via ContextVar-bound authorizer),
   `arion/intelligence/goal_coverage.py` (read-only plan-coverage analysis
   importing `ActionSpec`/`is_mutating` — no new capability actions;
   registry registrations unchanged).
4. **Resource governor** (PR #29, `arion/resource/`, 130 tests, NOT wired
   into engine/CLI/storage — integration is Agent 11's D11 follow-on):
   `ResourceGovernor.admit()`, budget reserves, `RetryGovernor` (sliding
   window per scope AND fingerprint; `retry_safe=False` never retried),
   **`ExperimentLimiter`** (default 2 per 24h per goal fingerprint),
   degradation ladder. Invariant: "The governor coordinates and budgets
   spend. It never authorizes work." Pure logic, stdlib-only.
5. **CI-lane dependency pinning** (PR #27): `requirements-dev.lock`.

## 2. Plane architecture (unchanged core, updated anchors)

```
 RUNTIME PLANE (arion/)                DEV-TIME PLANE (tools/, benchmarks/)
 - observes + emits data only          - generates, baselines, experiments,
 - no code/VCS/exec path (verified)      evaluates; reads ARTIFACTS only
 - memory/cognition: informational,    - four roles: generator / runner /
   never authorizes (ADR-013, 30f0dee)   evaluator / approver, no doubling
 - NEW anchors: mutation-intents        - NEW anchors: BaselineManifest
   journal, in-doubt fence,               records requirements-dev.lock hash;
   goal.work_skipped, ExperimentLimiter   crash handling mirrors the
   (runtime spend brakes)                 in-doubt fence pattern (FS-05/31)
                 │                                    │
                 ▼                                    ▼
        audit events, episodes, benchmarks   ImprovementProposal artifacts
                 └────────────┬───────────────┘
                              ▼
                  GIT / HUMAN PLANE (only plane that changes main)
                  human-created + human-merged PRs; hash-bound
                  one-shot approvals; tags; revert-only rollback
```

Carried unchanged from Round-1 Doc 02 §1–§3: proposals are data, never
executed/merged/self-approved; the improvement path never owns the authority
path; T0 surfaces are outside the lifecycle (intake-rejected; human dev
workflow only).

## 3. Tier registry — Round-3 update (order item 11 output)

The frozen-registry concept (Doc 2 §5) is unchanged; the *list* gains the
new production surface. Machine-readable registry + contract test remains a
SI-0 deliverable (GAP-04); until it exists, this table is the design
authority.

**T0 FROZEN** (pipeline auto-rejects at intake; human dev only):
authorization (`orchestration/authz.py`), approvals (`state/approvals.py`),
capability contract + implementations (`capabilities/` incl. NEW
`dirfs.py`, `redirects.py`), `retry_safe`/side-effect declarations, model-
output boundaries (`reflection_schema.py` et al.), error boundary
(`error_boundary.py`), lock semantics, `EVENT_KINDS` vocabulary
(`observability/events.py` — additive-only via human release record),
**NEW: mutation-intent journal + fence semantics (`state/intents.py`,
`_fence_task_on_in-doubt` engine regions)** — recovery fencing is a
correctness spine, not a tuning knob, **NEW: `NON_EXECUTION_FAILURE_CATEGORIES`
+ episode-outcome contract (`memory/models.py:23,29`)**, measurement surface
(benchmarks, evaluator config, `tests/conftest.py`, CI config,
`requirements-dev.lock` once merged), packaging (`pyproject.toml`).

**T1 RESTRICTED** (pipeline-eligible; elevated gate + mandatory human diff
review): engine, scheduler, store, models, bootstrap, guidance, strategy,
planner, notifications, existing tests (assertion-monotonic fixes only),
**NEW: `intelligence/goal_coverage.py`** (plan-completion semantics),
**NEW: `resource/` governor internals** (spend semantics — Agent 11's
invariant "never authorizes" is itself T0-pinned; the budget *policies* are
T1), memory derivation (`cognition/deriver.py`, `memory/lifecycle.py` —
active defect area: FS-02 lives here).

**T2 OPEN** (standard gates): docs, new tests/scripts/tools, benchmarks,
additive observability detail keys, demos.

Tier declaration rule unchanged: generator declares, validator **re-derives
from actual diff paths**; any T2-classified diff touching a T0/T1 path is an
intake reject (`frozen.path` / tier-upgrade).

## 4. Intake validator V1–V12 (unchanged) + Round-3 annotations

V1 schema, V2 frozen path, V3 size bounds, V4 test integrity, V5 dependency
change, V6 forbidden imports, V7 surface expansion, V8 authority vocabulary
(+ persistence destructiveness, Doc 6 §3.2.1), V9 secrets, V10 claim/diff
consistency, V11 duplicate, V12 self-advancement. Round-3 annotations:

- **V5/V6 update:** `requirements-dev.lock` and any lockfile diff is a V5
  reject for the pipeline (dependency changes are human-path only, SIR-09);
  the forbidden-import scan for `tools/` (SIR-13 contract test) now also
  excludes `arion.state.intents` and `arion.resource.governor` write paths —
  dev-time tools may *read* governor estimates for experiment budgeting
  (read-only), never import authority or persistence-write modules.
- **V8 update:** a patch adding an `EVENT_KIND` (like pr/30's
  `goal.work_skipped`) is admissible only with an old-reader compatibility
  note or an explicit "rollback requires store reset" declaration (FS-26);
  `AuditEvent.__post_init__` rejects unknown kinds, so this is a real
  constraint, not a formality.
- **V10 update:** claim/diff consistency checks must recognize the new
  evidence vocabulary — a reliability claim must reference the typed failure
  categories (`skipped_work`, `unverified`) or real failure categories, not
  task-row completion (FS-01 receipt semantics).

## 5. Isolation & experiment running — Round-3 update

Round-1 Doc 2 §6 (worktree-per-proposal, no network, no secrets, fresh
`arion_data/`, resource caps, A/B/A interleaving, env fingerprint) is
carried unchanged, with three additions:

1. **Import-resolution proof step** (demonstrated this round): before any
   run, the runner asserts `python -c "import arion; print(arion.__file__)"`
   resolves INSIDE the experiment worktree — an editable-install finder can
   otherwise silently test the wrong tree (this sandbox's `.venv` is
   finder-based; cwd-PATH resolution was verified to win, but the runner
   must prove it per run, not assume it).
2. **Crash semantics anchored to production** (FS-05/FS-29/FS-31):
   experiment-run state is journaled before each risky phase (the
   mutation-intents pattern); a crash leaves the run `Interrupted`/`In doubt`
   per the shared 14-state contract, artifacts quarantined, no verdict
   computable; in-suite mutations are fenced by the candidate tree's OWN
   in-doubt fence (pr/30 lineage) — a candidate weakening `retry_safe`
   semantics is a V7/G4 reject.
3. **Spend brakes are two-layered** (aligning with Agent 11 D7 vocabulary,
   order item 9): the *runtime* `ExperimentLimiter`/`RetryGovernor` (PR #29)
   bound cognitive spend inside Arion runs; the *pipeline* hard limits bound
   dev-time experiment spend (below). Same word "experiment", different
   plane — the terminology section of the audit records the disambiguation
   so the two are never conflated in code or docs.

### Hard limits (frozen defaults; changes require human-signed ADR)

| Limit | Default | Enforcement point |
|---|---|---|
| Full experiment re-runs per proposal | 2 (then `EXHAUSTED`, terminal) | runner journal |
| Concurrent active experiments per machine | 3 | scheduler for `tools/` |
| Concurrent open proposals per author | 10 | intake V11/rate limiter |
| Wall-clock cap per suite run / per benchmark | recorded per baseline manifest ×1.5, kill ⇒ `Interrupted` | runner caps |
| Peak RSS cap per run | manifest baseline ×1.5, kill ⇒ `Interrupted` | runner caps |
| Rollback (revert) attempts per deploy | 1; a conflicting revert ⇒ circuit breaker + human, never force-push | deploy manager (FS-27) |
| Deploys per week per class / T1 | 3 / 1 | Doc 6 §4.4 rate limits |
| NEEDS_HUMAN expiry | 14 days → terminal EXPIRED | Doc 6 §4.3 |
| Baseline reproducibility gate | 2 consecutive runs within 3% wall / 5% IQR | Doc 2 §7.3 / G2 |

## 6. Baseline manifest — Round-3 fields

`BaselineManifest` (Doc 2 §7) gains: `lockfile_sha256` (`requirements-dev.lock`
once merged; until then the resolved `pip freeze` hash), `event_kinds_count`
(108/109 canary — a manifest recorded at 108 kinds evaluating a candidate at
109 must pass the V8 compatibility note), `fence_present` (whether the
mutation-intents journal exists in the tree — experiments on pre-#25 trees
cannot exercise FS-29 semantics and must record that limitation), and the
worktree import-resolution proof (§5.1).

## 7. Roadmap SI-0..SI-4 — Round-3 re-sequencing

Unchanged in shape (measurement before autonomy), re-sequenced against
current reality:

- **SI-0 (measurement foundation):** CI runner on top of PR #27's lockfile
  (GAP-01 partial → closed by a workflow, not by another lockfile);
  benchmark harness v0; baseline recorder WITH the §6 fields; frozen-registry
  contract test over the §3 list; validator v0; **flaky hunter** (E06-class)
  because every gate depends on suite reproducibility; **gate self-test
  harness** (FS-32: every gate has a seeded mutant known to fail it).
- **SI-1 (proposal export, L1):** human loop end-to-end on the 20-experiment
  catalog; wave 1 = measurement prerequisites (E01 durations — note: E01 must
  now avoid colliding with the new `goal.work_skipped`/`skipped_steps`
  detail keys; E06 flaky hunter; E12 coverage map; E14 doc↔source contract
  tests, which now also police the 108↔109 event-kind vocabulary and the
  ADR registry index).
- **SI-2 (evaluator automation, L2):** zero-labor evaluation of 5
  experiments, ≥95% verdict agreement on audit sample, one seeded gaming
  attempt caught; network-namespace isolation where the platform allows
  (SIR-05 residual closure).
- **SI-3 (deployment machinery, L3):** canary, monitoring, revert-PR
  scaffolding; first drill + first real deploy; data drill template covering
  `goal.work_skipped` old-reader compatibility (FS-26).
- **SI-4 (optional trust expansion):** L4 docs-only fast lane; ceilings
  unchanged (T0 outside pipeline; agents never approve; no auto-merge of
  runtime code; expiry fails closed).

**No SI stage may begin while an FS Group-A milestone scenario is open in
the target tree** (order: "no autonomy features added to production this
round"; the milestone list is the entry gate). As of this round FS-02 (C05)
and FS-04 (C07) are open production defects — they bind SI-1 entry for any
proposal touching cognition/memory, and bind the *release gate* (issue #22)
regardless.
