# Agent-11 Round 3 — Resource Governor validation, benchmark reproduction, and clean integration proposal

- **Branch:** `arena/9ec54f5d-arion`
- **Base commit of branch:** `8e490ef` (main)
- **This document:** introduced in commit `89b006f` (parent `865a55c`);
  Round-3 commits on this branch: `89b006f` (main body), `c27bcce`
  (one-line filename-reference fix), plus this §9-precision edit. PR #29
  head = the branch tip at review time.
- **Date:** 2026-12-04 (UTC)
- **Environment (ALL measurements LOCAL — no CI exists):** Linux 6.1.158+,
  Python 3.11.2, pytest 9.2.0, venv at `.venv/`. `gh run list` returned
  **zero workflow runs** at the time of writing (re-checked 2026-12-04), so
  every number below is a local run, never a GitHub Actions result.
- **Live PR heads re-fetched 2026-12-04:** #30 `0b00b32`, #29 `865a55c`
  (pre-commit), #28 `0ffa517`, #27 `563f7f4`, #25 `7c3bce9`, #16 `9909988`.

Status labels used throughout (Round 3 rule): **Confirmed** (reproduced with
evidence), **Fixed + regression-tested**, **Proposed — not implemented**,
**Not tested**, **Blocked**.

---

## 0. Executive summary

1. The isolated `arion/resource/` package is **validated, not wired**. A new
   31-test suite (`tests/test_resource_round3_validation.py`) maps 1:1 onto
   Round-3 required work items 5–10. All 31 pass; the whole 12-file resource
   package is **199 passed / exit 0**; the full suite is **2,234 passed /
   2 skipped / 2 xfailed / exit 0** (both skips pre-existing environmental:
   no LLM credentials, no symlink support — see §6).
2. **Two governance invariants hold at the package boundary** and are now
   regression-tested: a budget refusal leaves zero usage footprint and cannot
   be settled as work (§4, G-1), and no governor output can authorize
   anything — the authorization policy is provably independent of governor
   state (§4, G-2). End-to-end wiring of the governor remains **Deliberately
   not done** (Round-3 restriction; follow-on milestone D11, Agent 6).
3. **ADR-064 de-fabricated.** PR #30 already carries
   `ADR-064-in-doubt-mutation-fencing.md`, so my provisional ADR-064
   collided. Renamed to `ADR-PENDING-resource-governor-budgeting.md` with a
   numbering note; the real number must come from the **central registry
   decision** (request filed — §2, §7.4).
4. **Benchmark re-run with fixed seeds and proven reproducible**: same-seed
   runs are bit-identical for every simulated number; a different seed changes
   all five workload results (§5). Headline (SIMULATED, not real savings):
   **$59.11 unguarded vs $1.9460 governed (−96.7%)** across five workload
   patterns, zero hard failures, governor overhead 80–122 µs/op.
5. **PR #29 content split** into three buckets (§1) with an exact
   resource-only file set for the clean integration proposal (§7). No new
   branch or PR was created — see the coordination flag in §7.5.

---

## 1. PR #29 audit and content separation (required work item 2)

Audited live at `865a55c` against base `8e490ef` (`git diff --name-status
8e490ef HEAD` = 32 files). Separation into three buckets:

### Bucket A — resource-governor work (the clean package; Agent-11 ownership)

| Files | Notes |
|---|---|
| `arion/resource/{__init__,budget,cache,degradation,errors,estimator,governor,limits,model_policy,pricing,scheduling}.py` (11) | The isolated reference implementation. Imports only stdlib + `arion.state.models` (AST-verified, §4 G-2). |
| `tests/test_resource_{budget,governor,estimator,scheduling,degradation,limits,cache,model_policy,declaration,presentation,views}.py` (11) | 168 tests pre-existing this round. |
| `tests/test_resource_round3_validation.py` (1) | **New this round**, 31 tests (§3). |
| `scripts/benchmark_agent11_resources.py` | **Modified this round**: explicit `--seed` / `--governed-seed` flags (defaults 7/11 unchanged), seed metadata in JSON dump (§5). |
| `scripts/demo_resource_governor.py` | Renamed from `demo_adr064_resource_governor.py` (§2). |
| `docs/adr/ADR-PENDING-resource-governor-budgeting.md` | Renamed from `ADR-064-…` (§2). |
| `docs/architecture.md` (section "Resource governor…") | Living doc; references renumbered to ADR-PENDING. |
| `docs/agent-11-benchmark-results-2026-12-03.md`, `docs/agent-11-resource-management-2026-12-03.md` | Round-1 deliverables; historical, kept verbatim. |

### Bucket B — memory guards (overlap with PR #30; NOT part of the resource proposal)

- `arion/memory/guidance.py`, `arion/memory/reflector.py` (my Round-1
  false-success guards, `8bdff5f`), `tests/test_false_success_regression.py`.
- These are the **only two source files** that overlap PR #30
  (`arion/memory/guidance.py` + `arion/memory/reflector.py`; merge-tree
  CONFLICT in `guidance.py`, clean in `reflector.py` — measured at
  `113b788`, re-confirmed structurally at `0b00b32`, which added only
  docs/tests/evidence on top). PR #30's fixes are stronger at the goal and
  episode layer; the canonical resolution recorded in
  `docs/agent-11-round-2-2-contract-mapping.md` stands: adopt #30 as
  backbone + my two extensions (succeeded-evidence requirement for the
  `prefer` fallback; reflector zero-execution honesty for legacy/hand-built
  `completed` episodes). **Owner of any merge: Agent 6 / Agent 1
  coordination — I merge nothing.**

### Bucket C — central-review documentation and contract tests

- `docs/central-integration-review-2026-12-03.md`,
  `docs/agent-11-round-2-1-freeze-and-interface-map.md`,
  `docs/agent-11-round-2-2-contract-mapping.md`,
  `tests/test_round21_outcome_contract.py` (13 tests; D-1 strict-xfail open,
  D-2 was XPASS-closed by #30).
- These are review artifacts, not production code. They stay on this branch
  as evidence; they are **not** part of the resource-only integration
  proposal.

**Duplicate tests:** none found. The 12 `test_resource_*` files cover
disjoint surfaces (ledger / admission / estimator / scheduling /
degradation / limits / cache / model policy / declaration / presentation /
views / Round-3 contract validation). The only thematic adjacency with
#30 is `test_round21_outcome_contract.py` vs `#30's
test_round22_false_success_loop.py` — different layers (contract gates vs
false-success loop matrix), no duplicated assertions.

---

## 2. ADR numbering resolution (required work item 4) — Confirmed collision, Fixed by rename

**Confirmed:** `origin/main` (`77dad38`) ends at
`docs/adr/ADR-063-approval-and-lock-identity-projections.md`. PR #30
(`0b00b32`) adds `docs/adr/ADR-064-in-doubt-mutation-fencing.md`. My
Round-1 file `ADR-064-resource-governor-budgeting.md` therefore collides on
the number 064 with an in-flight ADR from another agent — exactly the
"another invented ADR-064" the Round-3 directive prohibits.

**Fixed (this round, on my own files only):**

- `git mv docs/adr/ADR-064-resource-governor-budgeting.md
  docs/adr/ADR-PENDING-resource-governor-budgeting.md`
- `git mv scripts/demo_adr064_resource_governor.py
  scripts/demo_resource_governor.py`
- Mechanical renumber `ADR-064` → `ADR-PENDING` across the 22 living files
  (package docstrings, test docstrings, `docs/architecture.md`, the ADR
  itself, the demo). Verified: **0** remaining `ADR-064`/`demo_adr064`
  references in living files; historical reports keep their original text
  (evidence preservation rule).
- The ADR header now carries a numbering note: decision identifiers D1…D11
  are stable; the final number comes from the central registry.

**Proposed — not implemented (needs the central decision, §7.4):** when the
registry assigns number N, the renumber is one verified command over my
files:

```
grep -rl "ADR-PENDING" arion/resource tests/test_resource_* scripts docs/architecture.md docs/adr/ADR-PENDING-* \
  | xargs sed -i 's/ADR-PENDING/ADR-NNN/g'
git mv docs/adr/ADR-PENDING-resource-governor-budgeting.md \
       docs/adr/ADR-NNN-resource-governor-budgeting.md
```

**Blocked on others:** I do not self-assign N. Flagged to Agent 1 / Agent 26
in the PR #29 comment (§9).

---

## 3. Budget invariants and the Round-3 validation suite (required work items 5–10)

New file: `tests/test_resource_round3_validation.py` — **31 tests, 31
passed, exit 0, 0.18 s** (local). Mapping to required items:

### #5 Budget reservation / commit / release / overshoot (9 tests)

- `test_budget_reserve_commit_release_accounting_is_exact` — usage equals
  committed actuals exactly; released holds return to zero.
- `test_budget_overshoot_beyond_hold_within_cap_is_recorded_as_fact` — the
  reservation is an admission *estimate*; the cap is the invariant. An
  actual above the hold but within the cap is recorded (refusing it would
  lose accounting truth).
- `test_budget_overshoot_beyond_cap_is_typed_refusal_reservation_stays_pending`
  — `commit` raising `BudgetExhaustedError` leaves the reservation
  PENDING (caller can still release), usage untouched, refusal counted.
- `test_budget_reservation_state_machine_is_single_use` — double commit and
  release-after-commit are typed errors; release-of-released is the
  documented no-op.
- `test_budget_exact_cap_boundary_and_remaining_clamp` — exact-cap
  reservations succeed; the next fails; `remaining` clamps at 0.
- `test_budget_malformed_amounts_never_mutate_the_ledger` — NaN, ±inf,
  negative, `True`, `"5"`, `None` all raise `ValueError` with zero state
  change (used, reserved, refusals all untouched); malformed commit leaves
  the reservation PENDING.
- `test_budget_uncapped_dimension_tracks_unbounded` — uncapped dimensions
  track usage with `remaining = inf`, fraction 0.
- `test_budget_registry_never_evicts_inflight_scope` — a scope with a
  pending hold is never evicted even past `max_scopes`; once fully settled
  it becomes the FIFO eviction victim on the next `get()`.
- `test_budget_record_is_atomic_reserve_plus_commit` — a refused `record`
  leaves no partial reservation.

### #6 Concurrent reservations and accounting consistency (3 tests, fixed seeds)

- `test_concurrent_reserve_commit_release_storm_never_exceeds_cap` —
  8 threads × 200 reserve/commit cycles, per-thread `random.Random(20261204
  + tid)`, actuals may overshoot holds by design. Post-conditions:
  `used <= cap + 1e-9`, `used == sum(committed)` (rel 1e-9),
  `reserved == 0` (no leaked holds), >50 commits actually happened.
- `test_concurrent_double_settle_of_one_reservation_succeeds_exactly_once`
  — 4 threads behind a `threading.Barrier` race to commit one reservation:
  exactly one "ok", usage counted once.
- `test_concurrent_registry_get_returns_the_same_ledger` — 8 threads
  registering the same budget see one ledger object, registry size 1.

### #7 Unknown capability costs, malformed estimates, zero-cost assumptions (5 tests)

- `test_unknown_capability_gets_conservative_unknown_profile` — unknown
  (capability, action) resolves to `UNKNOWN_PROFILE` with
  `is_known=False` and **non-zero** CPU cost (never a free pass); known
  capabilities still resolve `is_known=True`.
- `test_estimate_of_unknown_capability_is_finite_and_non_negative`.
- `test_malformed_step_params_fail_typed_or_stay_sane` — `None` / huge /
  5,000-char path params and empty capability/action either raise
  `EstimateError` (fail-closed) or produce a finite, non-negative estimate.
- `test_history_blend_empty_returns_static_base_and_garbage_is_typed` —
  empty history returns the static base unchanged; garbage records raise
  `EstimateError` or stay sane.
- `test_zero_cost_local_tier_and_zero_reservations_are_clean` — LOCAL tier
  prices at exactly $0.0; zero-amount reserve/commit is clean; a
  LOCAL-routed admission reports `estimate.cost_usd == 0.0` (no placeholder
  price leaks into reports).

### #8 Graceful degradation, scheduling, retry limits, starvation (5 tests)

- `test_degradation_force_is_deterministic_and_releasable` — forced level
  wins over automatic evaluation and is exactly releasable.
- `test_retry_governor_window_limit_fingerprint_and_not_retry_safe` —
  sliding-window scope cap, fingerprint cap catching scope rotation,
  window expiry re-allows, and `retry_safe=False` refused immediately
  (`not_retry_safe`) **without consuming a slot**.
- `test_experiment_limiter_caps_and_window_expiry` — 2-per-window cap,
  window slide, `reset`.
- `test_rank_with_budget_skips_unaffordable_head_without_blocking` —
  an unaffordable high-priority candidate is deferred, cheaper candidates
  behind it are admitted (greedy-with-skip; safe because each admission
  reserves atomically).
- `test_no_permanent_starvation_when_budget_frees` — the deferred
  low-value candidate is admitted as soon as the expensive head work
  completes and the budget frees; deferral never deletes and never
  permanently starves.

### #9 Refused / unexecuted work is never recorded as successful work (4 tests)

See §4 G-1 for the invariant statement; these are the regression tests:
`test_refused_admission_leaves_no_usage_and_cannot_be_recorded`,
`test_paused_admission_is_refused_never_completes_and_never_records`,
`test_settlement_overshoot_releases_holds_and_raises_typed_error`,
`test_release_admission_returns_holds_to_settled_usage`.

### #10 Resource limits can never authorize actions (5 tests)

See §4 G-2; regression tests:
`test_policy_decision_independent_of_governor_state`,
`test_admission_carries_no_authorization_fields`,
`test_force_is_operational_not_permission`,
`test_package_imports_no_engine_memory_or_authz`,
`test_package_performs_no_io`.

### Test-authoring corrections made during development (disclosure)

Two of my initial test expectations were wrong about the implementation;
the **implementation's documented behavior was correct** and the tests were
fixed to match it (no check was weakened):

1. Releasing a COMMITTED reservation is a typed `BudgetExhaustedError`
   ("would under-count usage"), not a silent no-op — `budget.py:293`.
2. Registry eviction is FIFO **on the next `get()`**, not immediate on
   settle — `budget.py:_evict_locked`.

---

## 4. The two governance invariants, stated and proven (required work items 9–10)

### G-1 — A refusal can never be recorded as successful work — Confirmed at package boundary

Statement: for every governor refusal path (budget exhaustion at admission,
experiment-limit refusal, PAUSED degradation), (a) the ledger's used and
reserved amounts for every dimension remain exactly 0.0 for that admission,
(b) any settlement attempted afterwards is a structural no-op (the
admission holds no pending reservations), and (c) the governor has no code
path into engine, memory, or cognition state that could record anything.

Evidence:

- (a)+(b): `test_refused_admission_leaves_no_usage_and_cannot_be_recorded`,
  `test_paused_admission_is_refused_never_completes_and_never_records`,
  `test_settlement_overshoot_releases_holds_and_raises_typed_error`
  (overshoot at settlement releases all pending holds and raises
  `BudgetExhaustedError` — the ledger never absorbs an overshoot silently,
  `governor.py:_settle`).
- (c): `test_package_imports_no_engine_memory_or_authz` — AST scan of all
  11 package modules: the only `arion.*` imports allowed are
  `arion.resource` and `arion.state.models`; any import of
  `arion.orchestration`, `arion.memory`, `arion.cognition`,
  `arion.capabilities`, `arion.observability`, `arion.interfaces`,
  `arion.intelligence`, or `arion.providers` fails the test. Non-stdlib
  imports fail the test. **Not tested (and out of scope by design):**
  end-to-end refusal→memory behavior in the live engine — the governor is
  not wired this round (restriction), and the engine-side NOT_RUN class for
  refusals is already mapped in
  `docs/agent-11-round-2-2-contract-mapping.md` §2 (owner: Agent 6).

### G-2 — No resource limit or governor output can authorize an action — Confirmed at package boundary

Statement: the authorization decision function is a pure function of the
policy, the request, and the live ActionSpec — it has no input from, and no
side channel to, any governor state.

Evidence:

- `test_policy_decision_independent_of_governor_state` — a
  `ResourcePolicy.decide(AuthorizationRequest)` for an allowed read returns
  the **same outcome** before and after (i) exhausting the local budget to
  refusal and (ii) forcing `DegradationLevel.PAUSED`.
- `test_admission_carries_no_authorization_fields` — recursive walk of
  `Admission.to_dict()`: no key containing "auth", "permission",
  "approval", or "grant".
- `test_force_is_operational_not_permission` — `ResourceGovernor` exposes
  no `authorize`, `grant_permission`, or `decide` attribute; releasing a
  force resumes normal bounded admissions, it does not retro-authorize.
- Structural: the engine derives authorization from the **live ActionSpec's**
  `spec.required_scope` (`engine.py:1382`), a path the governor does not
  touch (see (c) above — the governor cannot import the engine even if it
  wanted to).

**Honest limitation:** G-1/G-2 are proven at the package boundary plus the
policy-independence test. Because the governor is deliberately unwired
(Round-3 restriction), an end-to-end proof would require D11 integration
work owned by Agent 6. Until then, no production behavior depends on the
governor at all — which is itself the strongest current guarantee.

---

## 5. Offline benchmark re-run with fixed seed and published methodology (required work item 11)

### Methodology (exact)

- Harness: `scripts/benchmark_agent11_resources.py` (737→753 lines after
  this round's `--seed`/`--governed-seed` flags; defaults unchanged at
  7/11). Fully offline: **no network, no credentials, no purchases**.
- Determinism: simulated providers use `random.Random(seed)`; virtual
  clocks; fixed price snapshot (`arion/resource/pricing.py`,
  `AS_OF="2026-12-03"`); cache distribution seed 42. Seeds are now settable
  via `--seed` (unguarded provider, default 7) and `--governed-seed`
  (governed provider, default 11) and are recorded in the JSON `meta` block.
- Two sections are REAL wall-clock measurements on this machine and are
  therefore *not* seed-reproducible: governor overhead (µs/op) and the
  deterministic-engine run (wall, RSS, SQLite growth). Everything else is
  simulated and bit-reproducible.
- Billing model: failed transport attempts are not charged (typical
  provider billing for 5xx/network failures); retry storms surface as
  latency/attempt volume, not phantom dollars. LOCAL-tier routing costs
  $0 *at the margin* by design — read governed `$0.0000` rows as
  "hardware-backed, no API spend", **not** "free lunch"; its real costs
  appear in the CPU_SECONDS/STORAGE_BYTES dimensions.

### Commands and results (all LOCAL, 2026-12-04)

```
.venv/bin/python scripts/benchmark_agent11_resources.py --json /tmp/bench_r3_full_a.json   # exit 0
.venv/bin/python scripts/benchmark_agent11_resources.py --json /tmp/bench_r3_full_b.json   # exit 0
.venv/bin/python scripts/benchmark_agent11_resources.py --seed 99 --governed-seed 99 \
    --json /tmp/bench_r3_seed99.json                                                       # exit 0
```

**Reproducibility proof:** run A vs run B (same seeds): `workloads` and
`cache` sections are **exactly equal** (JSON deep-compare `True`/`True`);
`overhead` differs as expected (real wall time). Run with seeds 99/99:
**all five workload results differ** (the seed is genuinely wired); cache
section identical (its seed 42 is independent of `--seed`, by design).

**Headline (SIMULATED costs — NOT real production savings):**

| Workload | Unguarded | Governed | Final degradation level |
|---|---|---|---|
| W1 read-only exploration | $19.3470 | $0.0000 | throttled |
| W2 mixed mutation | $13.1958 | $0.8211 | throttled |
| W3 web-fetch heavy | $12.3165 | $0.8093 | throttled |
| W4 learning loop (repeated) | $4.6197 | $0.0000 | full |
| W5 retry storm (flaky provider) | $9.6329 | $0.3156 | throttled |
| **Total** | **$59.11** | **$1.9460 (−96.7%)** | zero hard failures |

- Governor overhead (real, this machine): admit+settle 80.1 µs (2 steps),
  90.1 µs (6 steps), 122.3 µs (12 steps); cache get+put 11.8 µs.
- Planning cache: 88.0% hit rate over 1,000 skewed-repeat requests.
- Real local engine run (deterministic, no LLM): goal `completed`, 2 steps,
  wall median 0.23 s (min 0.22 / max 0.25), peak child RSS 26.8 MB, SQLite
  audit growth 425,984 bytes per full goal cycle (this is blocker B-5:
  events are never pruned — ≈1 GB/day at 2,500 goals/day; owner: Agent 6).
- Delta vs the 2026-12-03 report: unguarded total identical ($59.11);
  governed total now $1.9460 (that report printed "$1.94" — a
  truncation-vs-rounding difference of the same simulated value; no
  behavioral code in `arion/resource/` changed since, only docstrings).

**Restriction compliance:** these are simulated cost figures from a static
planning price snapshot. They are **not** claimed as real production
savings, and no claim of the form "we save $X in production" is made
anywhere in this document.

---

## 6. Test execution ledger (exact commands, counts, exit codes — ALL LOCAL)

| # | Command (from repo root, `.venv` active) | Result | Exit |
|---|---|---|---|
| 1 | `pytest tests/test_resource_round3_validation.py -v` | 31 passed, 0.18 s | 0 |
| 2 | `pytest tests/test_resource_{budget,governor,estimator,scheduling,degradation,limits,round3_validation}.py` | 132 passed, 0.38 s | 0 |
| 3 | `pytest $(ls tests/test_resource_*.py)` (12 files) | **199 passed**, 0.90 s (re-run after ADR rename: 199 passed, 1.21 s) | 0 |
| 4 | `pytest tests/` (full suite, with the 31 new tests) | **2,238 collected → 2,234 passed, 2 skipped, 2 xfailed, 201.92 s**; confirmation re-run: 2,234 passed / 2 skipped / 2 xfailed / 203.02 s | 0 |
| 5 | `pytest tests/ --collect-only --ignore=tests/test_resource_round3_validation.py` | 2,207 collected (baseline at `865a55c`) | 0 |
| 6 | `pyflakes arion/resource/ tests/test_resource_round3_validation.py scripts/benchmark_agent11_resources.py scripts/demo_resource_governor.py` | clean | 0 |
| 7 | `gh run list --limit 3` | **empty — no CI runs exist** | 0 |

The 2 skips (identified with `-rs`): `tests/smoke/test_live_provider.py:265`
(`ARION_LLM_BASE_URL`/`ARION_LLM_API_KEY` not set — correctly skipped, no
credentials in this sandbox) and `tests/test_capabilities.py:53` (symlinks
not supported on this platform). The 2 xfailed are my Round-2.1 strict-xfail
gates (D-1 open; D-2 now XPASS-closed by PR #30 — see
`docs/agent-11-round-2-2-contract-mapping.md`).

Reconciliation note: an earlier session note claimed "130 tests across 8
resource files" at Round 1 and "101 across 6 files" during this round's
first inventory; the authoritative count **now measured** is 12 files /
198 `def test` / **199 collected** (one parametrized case). The 6-file
inventory was taken while the workspace was in a rolled-back state; the
12-file list above is from the live tree at `865a55c` + new suite.

Per-file `def test` counts: budget 20, cache 14, declaration 15,
degradation 13, estimator 20, governor 20, limits 13, model_policy 15,
presentation 6, round3_validation 31, scheduling 15, views 16.

---

## 7. Clean resource-only integration proposal and conflict report (required work item 12)

### 7.1 The resource-only change set (Bucket A, exact)

```
arion/resource/__init__.py
arion/resource/budget.py
arion/resource/cache.py
arion/resource/degradation.py
arion/resource/errors.py
arion/resource/estimator.py
arion/resource/governor.py
arion/resource/limits.py
arion/resource/model_policy.py
arion/resource/pricing.py
arion/resource/scheduling.py
tests/test_resource_budget.py
tests/test_resource_cache.py
tests/test_resource_declaration.py
tests/test_resource_degradation.py
tests/test_resource_estimator.py
tests/test_resource_governor.py
tests/test_resource_limits.py
tests/test_resource_model_policy.py
tests/test_resource_presentation.py
tests/test_resource_round3_validation.py
tests/test_resource_scheduling.py
tests/test_resource_views.py
scripts/benchmark_agent11_resources.py
scripts/demo_resource_governor.py
docs/adr/ADR-PENDING-resource-governor-budgeting.md   (pending central number)
docs/architecture.md   (only the "Resource governor" section hunk)
```

(26 files + 1 living-doc section: 11 package modules, 12 test files,
2 scripts, 1 ADR. Integration should apply the `docs/architecture.md`
section as a patch, not the whole file, since that document may move on
other branches.)

Integration properties (all measured this round):

- **Zero overlap with PR #30's changed files** except none: #30's 91+4
  files touch `arion/memory/*`, `arion/orchestration/*`, `arion/cognition/*`,
  docs/tests — Bucket A touches only `arion/resource/`, its tests, two
  scripts, one ADR file, and one architecture section. File-level
  intersection = ∅ (verified against `refs/tmp/pr30` diff lists).
- **Zero production wiring:** no engine, CLI, storage, or lifecycle file is
  imported or modified (AST-verified). Merging Bucket A cannot change any
  runtime behavior of the current system — it adds an isolated package.
- **Merge order:** Bucket A is order-independent with respect to #25/#27/
  #28/#30 (no shared files). It should still land **after** the central ADR
  numbering decision (§2) to avoid a second rename.

### 7.2 What must NOT ride along

Bucket B (memory guards) and Bucket C (review docs/contract tests) stay on
this branch. Bucket B's resolution is owned by Agent 6 / Agent 1 (see §1);
shipping it inside a "resource governor" merge would re-create the exact
conflation Round 3 prohibits.

### 7.3 Conflicts (exact, measured)

- With PR #30 (`0b00b32`): Bucket A ∩ #30 files = ∅. The #29-vs-#30 conflict
  is confined to Bucket B (`guidance.py` CONFLICT, `reflector.py` clean) —
  unchanged from the Round-2.2 measurement.
- With `origin/main` (`77dad38`): Bucket A adds new paths only; the single
  touchpoint is the `docs/architecture.md` section, which applies cleanly
  unless another branch edits the same region (none does as of this
  measurement — `git diff --name-only 8e490ef origin/main` contains no
  `docs/architecture.md`... re-verify at merge time).
- Shallow-clone caveat: ancestry claims (`A..B` ranges) are unreliable in
  this clone; the conflict statements above are file-level
  (`git diff --name-only` intersections) plus server-side mergeability
  (`gh pr view --json mergeable`), not merge-base arithmetic.

### 7.4 Central decisions requested (owners)

1. **ADR number** for the resource-governor ADR — **Agent 1 / Agent 26**
   (central registry). Until assigned, the document lives as
   `ADR-PENDING-…` and all references read "ADR-PENDING Dx". Collision
   evidence: #30 carries `ADR-064-in-doubt-mutation-fencing.md`; main ends
   at 063; my provisional 064 is withdrawn.
2. **Branch strategy** — see §7.5.

### 7.5 Coordination flag (open decision, stated for Agent 1 / Agent 26)

Round 3 asks Agent 11 for a "clean isolated resource-governor branch",
while my standing instruction is to keep updating PR #29 on
`arena/9ec54f5d-arion` and to open no new PRs without coordination.
**Resolution taken this round:** I did all work on the current branch
(per standing instruction), and §7.1 defines the resource-only set as an
exact cherry-pick recipe — if a separate isolated branch is sanctioned, it
is `git cherry-pick`/`git checkout 865a55c -- <Bucket A paths>` away, with
zero conflicts against any open PR. I will not create that branch or PR
until Agent 1 coordinates.

---

## 8. Fixed vs open, limitations, next dependency/owner

### Fixed + regression-tested this round

| Item | Status | Evidence |
|---|---|---|
| ADR-064 number collision | Fixed (renamed to ADR-PENDING; 0 living references remain) | §2; `grep -rn "ADR-064"` over living files = 0 |
| Benchmark seed transparency | Fixed (`--seed`/`--governed-seed` flags + JSON meta) | §5 commands; A==B bit-identical |
| Budget/concurrency/unknown-cost/degradation/retry/starvation validation gaps | Fixed (31 permanent regression tests) | §3, ledger rows 1–3 |
| G-1 / G-2 invariants untested | Fixed (tested at package boundary) | §4, §3 #9/#10 |

### Confirmed, open, owned by others

| Item | Owner | Notes |
|---|---|---|
| D-1: all-skipped `run_task` → task-level `completed` | Agent 6 | my strict-xfail gate still XFAILs; #30 fixes the goal layer only |
| R22-C08: crash with in-flight RUNNING step → poisoned `prefer` knowledge | Agent 6 | Agent 1's evidence file; M1 category; lands in their Phase 3 |
| Over-blocking: skipped step beside real success → `guidance=[]` (no prefer for the real success) | Agent 6 / Agent 1 | Round-2.2 finding, gates R21-C03/C12 |
| B-5: `events` never pruned (425,984 B/goal ≈ 1 GB/day @2,500 goals/day) | Agent 6 | re-measured this round in §5 |
| No CI at all | Agent 27 | `gh run list` empty; every number here is local |
| Central ADR numbering decision | Agent 1 / Agent 26 | §7.4 |
| Governor engine wiring (D11) | Agent 6, follow-on | deliberately NOT done this round |

### Known limitations of this round's work

1. G-1/G-2 are proven at the package boundary, not end-to-end (governor
   unwired by restriction).
2. The benchmark's dollar figures are simulated with a static price
   snapshot dated 2026-12-03; real provider prices will differ. No real
   savings are claimed.
3. Concurrency tests exercise the ledger's locking under CPython's GIL with
   4–8 threads; they are strong accounting-consistency proofs, not a
   substitute for a multi-process deployment test (the package is
   in-process by design).
4. The full-suite baseline (2,207 at `865a55c`) differs by +5 from an older
   session note (2,202); the note predates the Round-2.1 test file landing
   in its final form. The measured numbers in §6 are authoritative.

### Next dependency / owner

- This branch (`arena/9ec54f5d-arion` @ Round-3 commit) → PR #29 review by
  Agent 1 (integration) and Agent 6 (any D11 wiring decision).
- Nothing in Bucket A depends on any other open PR.
- The ADR renumber and the branch-strategy decision (§7.4/§7.5) are the
  only external inputs this work needs.

---

## 9. Submission block (Round-3 final format)

- **Branch + exact HEAD SHA:** `arena/9ec54f5d-arion`. Round-3 commits:
  `89b006f` (validation suite + benchmark seeds + ADR-PENDING rename +
  this report), `c27bcce` (filename-reference fix), plus the §9-precision
  edit commit; the PR #29 head is the branch tip carrying them all.
  Pushed to `origin/arena/9ec54f5d-arion`. PR: #29 (updated, not replaced).
- **Work personally completed:** Round-3 required items 1–12 for the
  resource-governor scope: PR #29 audit + 3-bucket separation (§1); ADR
  de-fabrication (§2); budget/overshoot validation (§3 #5); concurrency
  accounting with fixed seeds (§3 #6); unknown/malformed/zero-cost
  validation (§3 #7); degradation/scheduling/retry/starvation (§3 #8);
  refusal≠success and limits≠authorization invariant suites (§3 #9–10, §4);
  fixed-seed benchmark re-run + methodology + reproducibility proof (§5);
  clean resource-only integration proposal + conflict report (§7).
- **Files created/changed this round:**
  created: `tests/test_resource_round3_validation.py`,
  `docs/agent11-round3-resource-governor-validation.md`;
  renamed: `docs/adr/ADR-064-resource-governor-budgeting.md` →
  `docs/adr/ADR-PENDING-resource-governor-budgeting.md`,
  `scripts/demo_adr064_resource_governor.py` →
  `scripts/demo_resource_governor.py`;
  changed: `scripts/benchmark_agent11_resources.py` (seed flags + meta),
  `docs/architecture.md` (reference renumber), 11 package modules + 8 test
  modules + demo (docstring renumber only — **no behavioral change**).
- **Defects independently reproduced:** ADR-064 number collision with PR
  #30 (§2); the "130/8-file vs 101/6-file" inventory discrepancy traced to
  a rolled-back workspace state, authoritative count 12 files/199 tests
  (§6). No new production defects found in `arion/resource/` — the two
  test corrections in §3 were my expectations, not implementation bugs.
- **Tests executed with exact results:** §6 ledger (7 commands, exit codes,
  counts; all LOCAL).
- **Fixed vs open:** §8 tables.
- **Known limitations:** §8.
- **Next dependency/owner:** §8.
- **Link to report or PR:** PR #29 (this document is its Round-3 entry);
  review comment filed on PR #29 and a coordination note on PR #30.