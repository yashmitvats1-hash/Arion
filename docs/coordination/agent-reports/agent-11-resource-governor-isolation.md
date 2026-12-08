# Agent 11 — Resource-Governor Isolation and Readiness Report

## Identity

- **Agent:** Agent 11 — Resource-governor isolation and readiness (Arena.ai Agent Mode)
- **Date / Time (UTC):** 2026-12-05 03:00 UTC
- **Working branch:** `arena/9ec54f5d-arion` (PR #29, status `pr_open`)
- **Base SHA (branched from `main`):** `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`
- **Pre-round HEAD SHA inspected:** `39ade732dfe3bc19b5dd3a538078ff7435a758a9`
- **Hardened implementation + test commit SHA:** `6c66ccb3e9b1ae065aa23e6dc2c149441f304c50` (`HEAD` of this report commit is its direct child on `arena/9ec54f5d-arion`)
- **Refreshed live comparison SHAs (fetched 2026-12-05 — none moved relative to work-order packet):**
  - `coordination/30-agent-work-orders-2026-12-05`: `621d3e6eb074811f612563b715a684a7233fbea5`
  - `main`: `77dad38ed05e4992a471f86c205a626e96ab81a0`
  - PR #30 (`arena/851b650e-arion`): `3309d2cc4eb3da5e045891b411a125542179762c` *(advanced from `0b00b32` since Round 2.2)*
  - PR #31 (`arena/37d122c8-arion`): `baa315b885c34e282ea4e8e450498d5459d59db6` *(opened after Round 3 push)*
  - Agent 3 contract (`arena/b359d664-arion`): `f10fda73f2b99812beb7847f8ba3ff577a4b96c6`
  - Agent 8 maintenance (`arena/0078b87a-arion`): `cbd98b0d6bf468aad98f12d0d32cc2e1a55d6420`
  - PR #28 self-improvement (`arena/39a8d010-arion`): `0ffa517903e8a66198aaf5573c4c0c0cbcc36963`
  - Agent 12 collaboration (`arena/6e25153b-arion`): `0a4c9b42e16c496305424dbbc8a4417201f1d808`
  - Agent 27 CI (`arena/d5a28be7-arion`): `5d0067f5b0ab54bf058082c918a5c8a0c95f5e5f`

---

## Mission and scope

Preserve and independently audit the isolated resource-governor package (`arion/resource/**`) on PR #29 while keeping it strictly out of the canonical reliability candidate:

1. Audit `arion/resource/**`, its test suites, offline benchmark harness, demo script, and ADR design to verify whether the package is genuinely side-effect-free where claimed, memory-bounded, deterministic, fail-closed on overflow/malformed/unknown inputs, and independent of credentials, network access, subprocesses, and filesystem writes.
2. Review budgets, adaptive model routing, planning/TTL caching, degradation hysteresis, value/cost scheduling, static + history-blended estimation, overshoot/overflow handling, and fallback behaviour — fixing any confirmed defects inside `arion/resource/**` with permanent regression tests.
3. Explicitly identify and prepare a non-destructive isolation diff plan to remove PR #29's contested edits (`arion/memory/guidance.py`, `arion/memory/reflector.py`, and the duplicate `tests/test_false_success_regression.py`) **without modifying those files in this round**.
4. Reconcile all test counts against the current Python 3.11 / `pytest` dependency baseline and classify every benchmark output as either **offline simulation** or **real local measurement**.
5. Provide a deferred post-reliability integration proposal and formally request a central ADR number from Agent 1 without self-assigning one.

---

## Files inspected

### Resource package (`arion/resource/**` — 11 modules, 3,250 lines at `6c66ccb`)
- `arion/resource/__init__.py` — public exports and authority-boundary contract.
- `arion/resource/errors.py` — `ResourceGovernorError`, `BudgetExhaustedError`, `LimitExceededError`, `EstimateError`, `ModelPolicyError`.
- `arion/resource/budget.py` — `Dimension`, `_check_amount`, `ResourceBudget`, `Reservation`, `BudgetLedger` (`reserve`, `commit`, `release`, `record`, `used_fraction`, `remaining`, `snapshot`), `BudgetRegistry` (`get`, `_evict_locked`, `snapshot_all`).
- `arion/resource/pricing.py` — `ModelPrice` (`cost_usd`), `PriceTable` (`planning_snapshot`, `register`, `price_for`, `cost_usd`, `snapshot`).
- `arion/resource/estimator.py` — `EstimateConfig`, `StepCostProfile`, `DEFAULT_STEP_PROFILES`, `UNKNOWN_PROFILE`, `profile_for`, `ResourceEstimate` (`add`, `scale`), `estimate_plan`, `estimate_from_history`, `DifficultyAssessment`, `assess_difficulty`.
- `arion/resource/model_policy.py` — `ModelTier`, `ModelProfile`, `ModelCatalog` (`register`, `pick`, `tiers_available`), `RouteDecision`, `RoutingPolicy`, `select_route`.
- `arion/resource/cache.py` — `CacheStats`, `BoundedTTLCache` (`get`, `peek`, `put`, `invalidate`, `clear`, `_purge_expired_locked`, `_make_room_locked`), `catalog_fingerprint`, `plan_cache_key`, `PlanningCache`.
- `arion/resource/degradation.py` — `DegradationLevel`, `LEVEL_ACTIONS`, `PressureSample` (`score`), `DegradationConfig`, `DegradationDecision`, `DegradationController` (`evaluate`, `force`, `snapshot`).
- `arion/resource/limits.py` — `RetryDecision`, `RetryGovernor` (`request`, `attempts_in_window`, `snapshot`), `ExperimentDecision`, `ExperimentLimiter` (`note`, `count`, `reset`, `snapshot`), `enforce_limit`.
- `arion/resource/scheduling.py` — `SchedCandidate`, `SchedulingPolicy`, `priority`, `rank`, `monetize`, `rank_with_budget`.
- `arion/resource/governor.py` — `ResourceGovernorConfig`, `Admission`, `ResourceGovernor` (`admit`, `_reserve_model_spend`, `_reserve_local_spend`, `_finish`, `record_model_usage`, `record_local_usage`, `_settle`, `release_admission`, `allow_retry`, `status`).

### Supporting scripts, docs, tests, and cross-branch references inspected
- `arion/state/models.py` (`utcnow`, `new_id`) — sole external `arion.*` import used by `arion/resource/governor.py`.
- `scripts/benchmark_agent11_resources.py` (`SimulatedProvider`, `run_task_unguarded`, `run_task_governed`, `bench_overhead`, `bench_cache`, `bench_real_engine`, `main`) and `scripts/demo_resource_governor.py`.
- `docs/adr/ADR-PENDING-resource-governor-budgeting.md` and `docs/architecture.md` (`:1708–1811`).
- Resource test suites: `tests/test_resource_{budget,cache,degradation,estimator,governor,limits,model_policy,scheduling,round3_validation}.py` (Agent 11) and `tests/test_resource_{declaration,presentation,views}.py` (pre-existing `arion/orchestration/resource_set.py` suites on `main`).
- Contested / cross-branch files (read-only): `arion/memory/guidance.py`, `arion/memory/reflector.py`, `tests/test_false_success_regression.py` (compared against PR #31 `@ baa315b`), `tests/test_round21_outcome_contract.py`, `pyproject.toml`, `.gitignore`, Agent 27's `requirements-dev.lock` (`@ 5d0067f`), Issue #22, and `docs/coordination/30-agent-work-orders-2026-12-05.md` (`@ 621d3e6`).

---

## Method

1. **Git/ref hygiene:** Fetched live heads into `refs/tmp/*` without touching branch refs; verified snapshot-restored local index aligned cleanly to `origin/arena/9ec54f5d-arion` (`39ade732dfe3bc19b5dd3a538078ff7435a758a9`) with zero dirty files; recreated `.venv` on Linux `6.1.158+` with `Python 3.11.2`, `pytest 9.2.0` (`pluggy 1.7.0`, matching `requirements-dev.lock` `@ 5d0067f`), and `pyflakes`.
2. **Line-by-line adversarial code review + pre-fix reproduction (`@ 39ade73`):** Read all 11 modules of `arion/resource/**` from scratch rather than relying on prior round summaries; wrote deterministic in-process reproducers for iterator exhaustion, `NaN`/`Inf`/`bool` fail-open paths, unbounded map growth, `enforce_limit()` type mismatch, raw-goal prompt/secret retention in `status()`, deterministic fallback pricing leakage, and cache eviction order.
3. **AST + runtime isolation traps:** Combined static AST import verification (confirming `arion/resource/*.py` imports only Python stdlib + `arion.state.models.{new_id, utcnow}`) with runtime monkeypatches trapping `socket.socket`, `socket.create_connection`, `urllib.request.urlopen`, `subprocess.Popen`, `subprocess.run`, `builtins.open`, `Path.open`, `Path.write_text`, `Path.write_bytes`, and `os.open`, plus environment credential/endpoint canary injection (`ARION_LLM_API_KEY`, `OPENAI_API_KEY`, `ARION_LLM_BASE_URL`).
4. **Cross-branch diff & overlap audit:** Computed exact `git diff --name-only 8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7 <ref>` intersections between PR #29 and `main` (`77dad38`), PR #30 (`3309d2c`), PR #31 (`baa315b`), Agent 3 (`f10fda7`), Agent 8 (`cbd98b0`), PR #28 (`0ffa517`), Agent 12 (`0a4c9b4`), and Agent 27 (`5d0067f`), plus blob/content inspection of `tests/test_false_success_regression.py` across PR #29 and PR #31.
5. **Reproducible benchmark & full local suite verification (`@ 6c66ccb`):** Executed two default-seed (`7`/`11`, cache `42`) full runs and one alternate-seed (`99`/`99`) full run of `scripts/benchmark_agent11_resources.py`, verified bit-identical simulated outputs on matching seeds and 5/5 workload sensitivity on seed change, then ran `pytest -o addopts="" -rs tests/` across the entire repository.

---

## Findings

- **RG-F01 (`CONFIRMED` at `39ade73`, fixed & regression-tested at `6c66ccb`) — Single-pass `steps: Iterable[Any]` iterator exhaustion in `ResourceGovernor.admit()` bypassed hard local budget caps and under-estimated output tokens.** `admit()` passed `steps` directly to `assess_difficulty(goal, steps)` (which called `list(steps)`, draining any generator/iterator) and then passed the exhausted `steps` iterator to `estimate_plan(steps, ...)`, causing `estimate_plan` to see `0` steps (`network_requests=0`, `cpu_seconds=0.0`, `storage_bytes=0`).
- **RG-F02 (`CONFIRMED` at `39ade73`, fixed & regression-tested at `6c66ccb`) — `NaN` / `Infinity` / `bool` pressure observations failed OPEN in `DegradationController`, demoting `PAUSED` → `FULL`.** In `PressureSample.score()`, `max(0.0, float("nan"))` evaluated to `0.0` (because `nan > 0.0` is `False` in Python), clearing hysteresis (`0.0 <= paused_at - 0.05`) and dropping an automatically `PAUSED` controller straight back to `DegradationLevel.FULL`. In addition, `DegradationController.evaluate()` in `system_thresholds=False` mode omitted the `+0.05 * (exhausted - 1)` multi-dimension exhaustion escalation, preventing automatic `PAUSED` under total budget exhaustion.
- **RG-F03 (`CONFIRMED` at `39ade73`, fixed & regression-tested at `6c66ccb`) — Three defects in `arion/resource/limits.py`: unbounded `RetryGovernor` tracking maps, `enforce_limit()` `AttributeError` on `RetryDecision`, and `NaN`-clock infinite-retry bypass.**
  1. Unlike `ExperimentLimiter` (`max_entries=4096`), `RetryGovernor` had no `max_entries` cap on `_scopes` or `_fingerprints`, growing linearly with every unique task/step scope ID over continuous operation.
  2. `enforce_limit(decision, what)` accessed `decision.count`, which exists on `ExperimentDecision` but not `RetryDecision` (`attempts_used`), raising `AttributeError` instead of `LimitExceededError`.
  3. Passing `now=float("nan")` (or a broken clock returning `NaN`) caused `[t for t in hits if t > cutoff]` to prune all prior attempts to `[]` on every call, allowing unlimited retries on `max_attempts_per_scope=1`.
- **RG-F04 (`CONFIRMED` at `39ade73`, fixed & regression-tested at `6c66ccb`) — Raw `goal[:80]` stored in `ResourceGovernor.status()["decisions"]` violated the bounded-metadata / no-prompt / no-secret contract.** `governor.py:_finish()` stored `"goal": (goal or "")[:80]` inside `self._decisions` (returned verbatim by `status()`), exposing raw user prompts and any inline URL query secrets (`?api_key=...`) despite `status()`'s docstring and ADR Invariant 6 promising hashes/counts/ids only.
- **RG-F05 (`CONFIRMED` at `39ade73`, fixed & regression-tested at `6c66ccb`) — Malformed negative / `NaN` / `Inf` / `bool` inputs failed open or corrupted estimates across `estimator.py`, `pricing.py`, `cache.py`, `model_policy.py`, and `scheduling.py`.** Specifically: negative `memory_digest_chars` in `estimate_plan` subtracted tokens from `tokens_in` and under-priced cloud calls; negative `duration_s` / `storage_bytes` in `estimate_from_history` yielded negative `cpu_seconds` / `storage_bytes`; `PriceTable.register` accepted `NaN`/`+inf` prices (`nan < 0` is `False`); `BoundedTTLCache(ttl_seconds=float("nan"))` never expired entries; `select_route(..., pressure=float("nan"))` skipped pressure demotion and routed `HARD` work to `LARGE`; and `priority(..., now=float("nan"))` evaluated `waited = max(0.0, nan)` to `0.0`, disabling starvation aging.
- **RG-F06 (`CONFIRMED` at `39ade73`, fixed & regression-tested at `6c66ccb`) — Missing deterministic clock/ID/timestamp injection seams on `ResourceGovernor`.** `ResourceGovernor` invoked wall-clock `utcnow()` and random UUID4 `new_id("adm")` unconditionally without optional `clock` / `id_factory` / `timestamp_factory` parameters, preventing bit-identical `Admission.to_dict()` and `status()` replay in deterministic tests.
- **RG-F07 (`CONFIRMED` at `39ade73`, fixed & regression-tested at `6c66ccb`) — Non-zero `cost_usd` leaked onto deterministic fallback and `PAUSED` admissions, and `cap == 0.0` reported `0.0` `used_fraction`.** When `_reserve_model_spend` hit `BudgetExhaustedError` on a cloud tier and degraded `route` to `deterministic` (`tier=None`) — or when `PAUSED` refused admission with `route=None` — `est.cost_usd` retained the cloud/placeholder dollar amount (e.g. `$0.010785`), causing `adm.estimate.cost_usd`, `monetize(adm.estimate)`, and `status()["decisions"][-1]["cost_usd"]` to report phantom model spend on a `$0` route. Separately, `BudgetLedger.used_fraction` returned `0.0` for `cap == 0.0` (an already-exhausted `$0` cap) instead of `1.0`.
- **RG-F08 (`CONFIRMED` at `39ade73`, fixed & regression-tested at `6c66ccb`) — `BoundedTTLCache.get()` reordered entries as LRU despite module docstring and ADR D8 / R3 specifying strict oldest-inserted FIFO.** `BoundedTTLCache.get()` called `self._entries.move_to_end(key)` on cache hits, directly contradicting `cache.py:13–17` and ADR Rejected Alternative R3 (`"LRU cache rejected; FIFO+TTL eviction is deterministic"`).
- **RG-F09 (`CONFIRMED`) — Pure-logic & side-effect-freedom verification of `arion/resource/**`.** With `RG-F01`–`RG-F08` remediated at `6c66ccb`, static AST inspection and runtime I/O/credential traps confirm `arion/resource/**` performs zero network calls, zero subprocess spawns, zero filesystem opens/writes, and zero environment/credential reads, and cannot grant or alter authorization (`ResourcePolicy.decide()` is invariant to governor state).
- **RG-F10 (`CONFIRMED`) — Contested memory edits and duplicate `tests/test_false_success_regression.py` on PR #29 overlap PR #30 / PR #31 and encode retired Round-1 task-completion semantics.** Across all 8 active comparison branches, PR #29's `arion/resource/**` files have **zero** file overlap. All true reliability conflicts come from three Round-1 files still carried on PR #29:
  1. `arion/memory/guidance.py` (`blob 92b6b04` on #29 vs `e365abf` on #30, `ec43dab` on #31, `f10fda7` on Agent 3).
  2. `arion/memory/reflector.py` (`blob d3c20b9` on #29 vs `8f7664f` on #30, `6ff32a6` on #31, `f10fda7` on Agent 3).
  3. `tests/test_false_success_regression.py` (`blob d3f63be`, 326 lines on #29 vs add/add collision `blob 58e9ce8`, 267 lines on PR #31 `@ baa315b`) — furthermore, lines 10–13 of PR #29's copy explicitly assert the retired Round-1 rule that an all-skipped task reaches `TaskStatus.COMPLETED`, contradicting Acceptance Condition #1 (`Every required step executes and passes authoritative verification before a task can be successful`). Per work-order instructions, none of these three files were modified in this round (`git diff 39ade73..HEAD` on all three = `0` bytes).
- **RG-F11 (`CONFIRMED`) — Benchmark numbers combine offline price/latency simulations with two real local measurements.** Workload dollar savings (`$59.1119` unguarded vs `$1.9460` governed, `−96.7%`) and planning-cache dollar savings (`$8.9250` vs `$1.0710`, `88.0%` hit rate) are **100% offline simulations** computed from the static `2026-12-03` `PriceTable.planning_snapshot()` and seeded `SimulatedProvider` RNGs (`7`/`11`/`42`), **not** real provider billing savings. Only Section 2 (in-process governor/cache wall-clock latency: `84.5–129.4 µs/op` and `12.4 µs/op`) and Section 4 (deterministic engine subprocess: `0.24s` median wall, `26.7 MB` peak child RSS, `425,984 B` SQLite growth per goal cycle) are **real local measurements** on this machine.
- **RG-F12 (`DESIGN PROPOSAL`) — Deferred post-reliability integration & central ADR number allocation.** Keep `arion/resource/**` completely out of the canonical reliability candidate until Agent 6 closes all reliability gates and Agent 28 issues `PASS`. Request Agent 1 allocate a canonical ADR number from the central registry to replace `docs/adr/ADR-PENDING-resource-governor-budgeting.md` (and note PR #29's GitHub PR title still carries the historical `(ADR-064)` string from Round 1 even though ADR-064 now belongs to PR #30's `ADR-064-in-doubt-mutation-fencing.md`).

---

## Evidence

### 1. Pre-fix reproductions on `39ade732dfe3bc19b5dd3a538078ff7435a758a9` (before `6c66ccb`)

Executed locally under `.venv/bin/python` (`Python 3.11.2` on Linux `6.1.158+`):

| Finding | Observed at `39ade73` (pre-fix) | Expected / Observed at `6c66ccb` (post-fix) |
|---|---|---|
| **RG-F01** (`governor.py:admit` with generator `(s for s in steps_list)` of 5 `http.get` steps vs `NETWORK_REQUESTS: 1` cap) | `list`: `allowed=False, reason='budget_exhausted:network_requests', net_req=5`; **generator**: `allowed=True, reason=None, net_req=0` | Both `list` and generator: `allowed=False, reason='budget_exhausted:network_requests', net_req=5`; `Admission.to_dict()` identical |
| **RG-F02** (`DegradationController` at `paused`, fed `PressureSample(budget_fractions={"cost_usd": float("nan")})`) | `before NaN: paused` → **`after NaN: full score= 0.0`** | Raises `ValueError`; controller remains locked at `DegradationLevel.PAUSED` |
| **RG-F03a** (`RetryGovernor` fed 5,000 rotating scopes) | `tracked_scopes == 5000` (unbounded) | Bounded by `max_entries` (default `4096`; tested at `32` → `tracked_scopes <= 32`) |
| **RG-F03b** (`enforce_limit(denied_retry_decision, "step retry")`) | `AttributeError: 'RetryDecision' object has no attribute 'count'` | Raises `LimitExceededError("step retry refused: scope_attempt_limit (1/1)")` |
| **RG-F03c** (`RetryGovernor(max_attempts_per_scope=1)` with `now=float("nan")` × 5 calls) | `[True, True, True, True, True]` (limit bypassed) | Raises `ValueError("now must be finite (got nan)")` |
| **RG-F04** (`gov.admit("Fetch ...?api_key=sk-LIVE-SECRET-999", ...)` → `gov.status()["decisions"][0]`) | Contained `'goal': 'Fetch https://internal.local/run?api_key=sk-LIVE-SECRET-999'` | `'goal'` key removed; stores `'goal_sha256'` (16 hex chars) + `'goal_chars'`; zero secret/URL substring in `json.dumps(gov.status())` |
| **RG-F05** (`memory_digest_chars=-1600`; history `duration_s=-100.0`; `NaN` price/TTL/pressure/`now`) | `tokens_in` dropped `2230 → 1830` (`$0.06465 → $0.05865`); history `cpu_seconds=-77.453291, storage_bytes=-372406`; `NaN` price & TTL accepted; `NaN` pressure routed `ModelTier.LARGE`; `NaN` `now` dropped aged priority `8.9815 → 0.8165` | Raises typed `EstimateError` / `ValueError` / `ModelPolicyError` / `ResourceGovernorError` (fail closed) |
| **RG-F06** (Two `ResourceGovernor` runs with identical inputs) | Differed in `admission_id` (`uuid4`) and `created_at` (`utcnow`) | Bit-identical `adm.to_dict()` and `gov.status()` when `clock`, `id_factory`, and `timestamp_factory` are injected |
| **RG-F07** (`goal:tight` `$0.0001` cap degrading `MEDIUM` route to `deterministic`) | `adm.deterministic == True`, `adm.estimate.cost_usd == 0.010785`, `status()['decisions'][-1]['cost_usd'] == 0.010785`; `0.0` cap `used_fraction == 0.0` | `adm.estimate.cost_usd == 0.0`, `monetize(adm.estimate) == 0.0`, `decisions[-1]['cost_usd'] == 0.0`; `0.0` cap `used_fraction == 1.0` |
| **RG-F08** (`BoundedTTLCache(max_entries=2)`: `put("oldest")`, `put("newer")`, `get("oldest")`, `put("third")`) | Evicted `"newer"` (LRU behaviour from `move_to_end` on `get`) | Evicts `"oldest"` (strict oldest-inserted FIFO matching `cache.py` docstring & ADR D8 / R3) |

### 2. Reconciled test ledger against the Python 3.11 / `pytest 9.2.0` baseline (ALL LOCAL — NOT CI)

Environment: Linux `6.1.158+`, `Python 3.11.2`, `pytest==9.2.0`, `pluggy==1.7.0`, `iniconfig==2.3.1`, `packaging==26.3`, runtime `dependencies = []` in `pyproject.toml` (matches Agent 27's `requirements-dev.lock` at `5d0067f`). No GitHub Actions workflow runs exist (`gh run list` empty); every result below is **local pytest execution**.

| Suite / Command | Collected | Result | Duration | Exit |
|---|---:|---|---:|---:|
| `.venv/bin/python -m pytest -o addopts="" -v tests/test_resource_isolation_readiness.py` *(new Round-4 suite)* | 11 | **11 passed** | 0.13s | 0 |
| Agent-11 `arion/resource/**` suites only (10 files — see manifest Table A) | 172 | **172 passed** | 0.72s | 0 |
| Pre-existing `arion/orchestration/resource_set.py` suites on `main` (`test_resource_{declaration,presentation,views}.py`, 3 files) | 38 | **38 passed** | 0.15s | 0 |
| Combined `.venv/bin/python -m pytest -o addopts="" $(ls tests/test_resource_*.py)` (13 files) | 210 | **210 passed** | 0.87s | 0 |
| `.venv/bin/pyflakes arion/resource/ tests/test_resource_isolation_readiness.py scripts/benchmark_agent11_resources.py scripts/demo_resource_governor.py` | — | **clean (0 warnings)** | 0.18s | 0 |
| `.venv/bin/python scripts/demo_resource_governor.py` | — | **scenarios A–G clean** | 0.09s | 0 |
| Full repository `.venv/bin/python -m pytest -o addopts="" -rs tests/` | 2,249 | **2,245 passed, 2 skipped, 2 xfailed** | 205.30s | 0 |

*Note on skips and xfails in the full local suite:*
- `SKIPPED`: `tests/smoke/test_live_provider.py:265` (no `ARION_LLM_BASE_URL` / `ARION_LLM_API_KEY`); `tests/test_capabilities.py:53` (platform symlink capability gate).
- `XFAILED`: the 2 strict-xfail Round-2.1 engine/memory contract gates in `tests/test_round21_outcome_contract.py` (`D-1` all-skipped `run_task`, `D-2` unverified `ok=False` HTTP response on `8e490ef` base).

### 3. Benchmark methodology & explicit Simulation vs Real-Measurement classification

Command executed twice with default seeds (`--seed 7 --governed-seed 11`, internal cache seed `42`) and once with `--seed 99 --governed-seed 99` at `6c66ccb`:
```bash
.venv/bin/python scripts/benchmark_agent11_resources.py --json /tmp/bench_dec5_a.json
.venv/bin/python scripts/benchmark_agent11_resources.py --json /tmp/bench_dec5_b.json
.venv/bin/python scripts/benchmark_agent11_resources.py --seed 99 --governed-seed 99 --json /tmp/bench_dec5_s99.json
```

- **Reproducibility verified:** `a["workloads"] == b["workloads"]` is `True` (bit-identical) and `a["cache"] == b["cache"]` is `True`; changing seeds to `99/99` alters all 5/5 workloads (`W1`–`W5`), confirming results are driven by live execution of the seeded simulation rather than hardcoded constants.

| Benchmark Section | Key Figures (`@ 6c66ccb`, seeds `7/11/42`) | Evidence Classification | What It Actually Proves (and Does NOT Prove) |
|---|---|---|---|
| **§1. Workload patterns (`W1`–`W5`, 580 tasks/mode)** | Unguarded `$59.1119` vs Governed `$1.9460` (`−96.7%`), `0` hard failures (`W1`: `$19.3470 → $0.0000` local; `W2`: `$13.1958 → $0.8211`; `W3`: `$12.3165 → $0.8093`, 99 completed / 1 degraded; `W4`: `$4.6197 → $0.0000`, 2 completed / 58 experiment-refused; `W5`: `$9.6329 → $0.3156`, 92 completed / 8 degraded, p95 virtual latency `54.39s → 32.87s`) | **OFFLINE SIMULATION** | Proves `ResourceGovernor` routing, reservations, retry caps, experiment limiter, and degradation hysteresis behave deterministically as designed under synthetic token formulas and the static `2026-12-03` `PriceTable` (`local=$0`, `small=$0.15/$0.60`, `medium=$2.50/$10`, `large=$15/$60` per MTok). **Does NOT prove real cloud billing savings, model plan quality parity on `local`/`small` tiers, or real network latency.** |
| **§2. Governor & cache microbenchmark (`n=2,000`/case)** | `admit+settle`: `84.5 µs/op` (2 steps, `11,835 ops/s`), `111.6 µs/op` (6 steps, `8,964 ops/s`), `129.4 µs/op` (12 steps, `7,726 ops/s`); `PlanningCache` `get+put`: `12.4 µs/op` (`80,885 ops/s`) | **REAL LOCAL MEASUREMENT** (`time.perf_counter()` in-process on Linux sandbox) | Proves in-memory Python admission + ledger settlement overhead is ~`0.1 ms` per plan on Python 3.11, negligible compared to SQLite or model I/O. Subject to host CPU jitter across runs. |
| **§3. Planning-cache effectiveness (1,000 requests / 120 distinct goals)** | `88.0%` hit rate (`880/1,000` hits); simulated `medium`-tier cost `$8.9250` uncached vs `$1.0710` cached (`88.0%` simulated reduction) | **OFFLINE SIMULATION** (uniform `rng.choice` over 120 synthetic strings + static `medium` price) | Proves key fingerprinting deduplicates exact goal+catalog repeats (`1 - 120/1000 = 88%`). Real hit rates depend on actual operator goal repetition; dollar figures are simulated. |
| **§4. Deterministic Arion engine run (`repeats=3` subprocesses)** | Goal `summarize this repository` → `completed` (`2` steps); wall median `0.24s` (`0.23–0.24s`), user `0.12s`, sys `0.04s`, peak child RSS `26.7 MB`, SQLite DB size **`425,984 bytes`** for 1 goal cycle | **REAL LOCAL MEASUREMENT** (`subprocess.run` + `resource.getrusage(RUSAGE_CHILDREN)` + `stat().st_size`) | Proves real baseline cost of one un-governed deterministic engine cycle and reproduces the ~`0.42 MB`/goal SQLite audit-table growth (`events` lacks pruning). Note `ResourceGovernor` is **not** wired into `build_engine` here (D11 unwired). |

---

## Risk

| ID | Severity | Reachability / Preconditions | Impact if Unfixed | Status at `6c66ccb` |
|---|---|---|---|---|
| **RG-F01** | **High** (within resource package) | Any future engine/planner caller passing a generator expression `(s for s in plan.steps)` to `gov.admit(goal, steps)` (typed `Iterable[Any]`). | Local `CPU_SECONDS`, `STORAGE_BYTES`, `NETWORK_REQUESTS`, and `NETWORK_BYTES` caps completely bypassed (`0` reserved) and output tokens under-estimated. | **Closed + regression-tested** (`test_rg_f01_*`) |
| **RG-F02** | **High** (within resource package) | Any upstream telemetry reader passing `float("nan")` (e.g. `0.0/0.0` CPU/mem probe or corrupted metric) into `PressureSample`. | Silently resets an active `PAUSED` or `ESSENTIAL` controller back to `FULL`, re-enabling cloud spending during resource exhaustion. | **Closed + regression-tested** (`test_rg_f02_*`) |
| **RG-F03** | **Medium** | Long-running daemon generating unique `task:<id>:step:<idx>` retry scopes (`RG-F03a`); any caller passing `RetryDecision` to `enforce_limit()` (`RG-F03b`); non-finite injected clock (`RG-F03c`). | Unbounded dict growth in `RetryGovernor`; unhandled `AttributeError` instead of typed `LimitExceededError`; infinite retry bypass under `NaN` clock. | **Closed + regression-tested** (`test_rg_f03_*`) |
| **RG-F04** | **Medium** | Any goal string containing sensitive prompt context or URL tokens passed to `gov.admit()` followed by `gov.status()` logging/inspection. | Exposes up to 80 raw chars of goal/secret text in `status()["decisions"]`, violating ADR Invariant 6. | **Closed + regression-tested** (`test_rg_f04_*`) |
| **RG-F05 / F07 / F08** | **Low–Medium** | Malformed config/history inputs (`negative`, `NaN`, `Inf`, `bool`), tight per-goal dollar caps triggering deterministic fallback, or high-churn `BoundedTTLCache` hits. | Token under-pricing, negative learned CPU/storage profiles, phantom `$` figures on deterministic routes, or history-dependent LRU eviction instead of documented FIFO. | **Closed + regression-tested** (`test_rg_f05_*`, `test_rg_f07_*`, `test_rg_f08_*`) |
| **RG-F10** | **High** (integration hazard if merged un-isolated) | Merging PR #29 wholesale into `main` or the reliability candidate without stripping its 3 Round-1 memory/regression files. | Merge/semantic conflict with PR #30 & PR #31 on `guidance.py`/`reflector.py`, add/add collision with PR #31 on `tests/test_false_success_regression.py`, and reintroduction of retired Round-1 `all-skipped -> COMPLETED` assertions. | **Contained via isolation diff plan below (contested files untouched this round; PR #29 deferred)** |

---

## Recommended action

### 1. Smallest safe changes already applied on `arena/9ec54f5d-arion` (`6c66ccb`)
- Fixed `RG-F01`–`RG-F08` strictly inside `arion/resource/{budget,cache,degradation,estimator,governor,limits,model_policy,pricing,scheduling}.py` and added 11 permanent regression + runtime I/O-isolation tests in `tests/test_resource_isolation_readiness.py`.
- **Contested files deliberately left untouched (`0` diff bytes vs `39ade73`):** `arion/memory/guidance.py`, `arion/memory/reflector.py`, and `tests/test_false_success_regression.py` were not edited or deleted in this round, obeying both the explicit Agent-11 instruction (`do not change those files in this round`) and Operating Rule 11 (`Preserve evidence`).

### 2. Deliverable — Authoritative Resource-Only File Manifest (`28` files at `6c66ccb` + this report)

**Table A — Pure Resource-Governor Files (`RETAIN` for future separate review; `0` file overlap with `main`, PR #30, PR #31, PR #28, Agent 3, Agent 12, Agent 27):**

| Group | Path(s) | Lines (`@ 6c66ccb`) | Tests Collected | Overlap Across Active Branches |
|---|---|---:|---:|---|
| Runtime package (11 files) | `arion/resource/{__init__,budget,cache,degradation,errors,estimator,governor,limits,model_policy,pricing,scheduling}.py` | 3,250 | — | `∅` (none) |
| Unique resource tests (10 files) | `tests/test_resource_budget.py` (20), `cache.py` (14), `degradation.py` (13), `estimator.py` (20), `governor.py` (20), `isolation_readiness.py` (11), `limits.py` (13), `model_policy.py` (15), `round3_validation.py` (31), `scheduling.py` (15) | 2,731 | **172** | `∅` (none) |
| Offline scripts (2 files) | `scripts/benchmark_agent11_resources.py` (753), `scripts/demo_resource_governor.py` (171) | 924 | — | `∅` (none) |
| Design ADR (1 file) | `docs/adr/ADR-PENDING-resource-governor-budgeting.md` | 398 | — | `∅` (renamed from `ADR-064` in Round 3) |
| Resource reports (4 files) | `docs/agent-11-resource-management-2026-12-03.md`, `docs/agent-11-benchmark-results-2026-12-03.md`, `docs/agent11-round3-resource-governor-validation.md`, `docs/coordination/agent-reports/agent-11-resource-governor-isolation.md` | 1,739 + this file | — | `∅` (none) |
| Deferred shared-doc hunk (1 file, apply at D11/review time) | `docs/architecture.md` (`:1708–1811`, `+41` lines) | +41 delta | — | Appends at EOF; Agent 8 (`cbd98b0`) also appends at EOF |

*(Note: `tests/test_resource_declaration.py` [15], `tests/test_resource_presentation.py` [7], and `tests/test_resource_views.py` [16] — 38 tests total — already exist on `main` for `arion/orchestration/resource_set.py` and are NOT part of PR #29.)*

**Table B — Non-Resource Files Currently Carried on PR #29 (`EXCLUDE` from resource-only port & from reliability candidate):**

| Path on PR #29 | Status vs `8e490ef` | Why It Must Be Excluded / Removed When Authorized |
|---|---|---|
| `arion/memory/guidance.py` (`blob 92b6b04`) | `M` (`+11/−2`) | Contested Round-1 memory guard; conflicts with PR #30 (`e365abf`), PR #31 (`ec43dab`), and Agent 3 (`f10fda7`). Owned by Agent 6. |
| `arion/memory/reflector.py` (`blob d3c20b9`) | `M` (`+38/−3`) | Contested Round-1 reflector guard; overlaps PR #30 (`8f7664f`), PR #31 (`6ff32a6`), and Agent 3 (`f10fda7`). Owned by Agent 6. |
| `tests/test_false_success_regression.py` (`blob d3f63be`) | `A` (`+326`) | Add/add collision with PR #31 (`blob 58e9ce8`, 267 lines) AND asserts retired Round-1 `all-skipped -> COMPLETED` task semantics (lines 10–13). |
| `tests/test_round21_outcome_contract.py` | `A` (`+500`) | Round-2.1 engine/memory gate suite (`R21-C01..C13`), not `arion/resource/**`; superseded by canonical Agent 6 / Agent 2 / Agent 21–24 gate suites. |
| `docs/central-integration-review-2026-12-03.md`, `docs/agent-11-round-2-1-freeze-and-interface-map.md`, `docs/agent-11-round-2-2-contract-mapping.md` | `A` | Historical cross-PR audit records; preserve on branch history, omit from clean resource subsystem port. |

### 3. Deliverable — Exact Non-Destructive Isolation Diff Plan (for execution when Agent 1 authorizes)

- **Option A — Clean PR #29 in-place via a revert commit (preserves full git history per Rule 11, no force-push):**
  ```bash
  git checkout 8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7 -- arion/memory/guidance.py arion/memory/reflector.py
  git rm tests/test_false_success_regression.py tests/test_round21_outcome_contract.py
  git commit -m "isolate(resource): drop Round-1 memory hunks and non-resource regression suites from PR #29"
  ```
  Post-command verification: `git diff --name-only 8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7 HEAD` contains zero files under `arion/memory/**` and zero non-resource `tests/` files.

- **Option B — Extract a fresh resource-only branch directly onto post-reliability `main` (`<CANONICAL_MAIN_SHA>`):**
  ```bash
  git checkout -b feature/resource-governor <CANONICAL_MAIN_SHA>
  git checkout <PR29_HEAD_SHA> -- \
    arion/resource \
    tests/test_resource_budget.py \
    tests/test_resource_cache.py \
    tests/test_resource_degradation.py \
    tests/test_resource_estimator.py \
    tests/test_resource_governor.py \
    tests/test_resource_isolation_readiness.py \
    tests/test_resource_limits.py \
    tests/test_resource_model_policy.py \
    tests/test_resource_round3_validation.py \
    tests/test_resource_scheduling.py \
    scripts/benchmark_agent11_resources.py \
    scripts/demo_resource_governor.py \
    docs/adr/ADR-PENDING-resource-governor-budgeting.md \
    docs/agent-11-resource-management-2026-12-03.md \
    docs/agent-11-benchmark-results-2026-12-03.md \
    docs/agent11-round3-resource-governor-validation.md \
    docs/coordination/agent-reports/agent-11-resource-governor-isolation.md
  ```
  Because every path in Option B is net-new (`A`) relative to `main`, PR #30, and PR #31, Option B applies with **zero merge conflicts**.

### 4. Formal ADR Number Request to Agent 1
- **Request:** Please allocate one official ADR number from the central ADR registry (after `ADR-063` on `main` and `ADR-064-in-doubt-mutation-fencing.md` on PR #30) for `docs/adr/ADR-PENDING-resource-governor-budgeting.md`.
- Once assigned (`ADR-0XX`), renumbering is a single mechanical `git mv` + `sed` across `arion/resource/*.py`, the 10 `tests/test_resource_*.py` files, `docs/architecture.md`, and `scripts/demo_resource_governor.py` (decision IDs `D1`–`D11` remain unchanged), plus updating PR #29's GitHub title to replace the stale `(ADR-064)` suffix. Agent 11 has **not** assigned a number.

---

## Integration

- **Files Agent 6 must touch for the canonical reliability candidate:** **NONE (`0` files).** Agent 6 must **not** port `arion/resource/**` and must **not** import PR #29's `arion/memory/guidance.py`, `arion/memory/reflector.py`, or `tests/test_false_success_regression.py` into the reliability candidate.
- **Compatibility with the canonical reliability candidate:** `arion/resource/**` is 100% isolated (`arion/state/models.py`'s `new_id` and `utcnow` are its only `arion.*` imports) and unwired from `ExecutionEngine`, `RealModelPlanner`, `MemoryService`, `Authz`, and CLI. Keeping PR #29 unmerged during the reliability round poses **zero risk** to Agent 6's port or Agent 28's release gate.
- **Future post-reliability integration proposal (Milestone D11 — only AFTER canonical reliability candidate passes CI and Agent 28 review, under separate Agent 1 authorization):**
  1. **Outcome-contract alignment (`arion/orchestration/engine.py` & `arion/state/outcomes.py`):** A governor admission refusal (`adm.allowed is False` due to `budget_exhausted:*`, `experiment_limit`, or `degradation_paused`) occurs *before* dispatch and must map to canonical non-executed/refused outcome (`NOT_RUN` / durable blocked goal state per Acceptance Conditions #1 & #2) — **never** `TaskStatus.COMPLETED`, **never** `permission.denied` (`R3-G03`), and **never** positive/negative capability beliefs (`R21-C11`).
  2. **Planner & reflector routing seam (`arion/intelligence/model_planner.py`, `arion/memory/reflector.py`):** Inject optional `governor: ResourceGovernor | None = None`; when `None`, behaviour is byte-identical to today (`ADR-057 D8`). When present, `admit()` selects the tier/router (or falls back to `DeterministicPlanner` / `DeterministicReflector` at `REDUCED`/`ESSENTIAL`), `PlanningCache` caches validated plan structures while **always** re-running `PlanValidator` and live authorization before step execution, and `record_model_usage` settles actual provider token counts from `model.response.received`.
  3. **Durable accounting & retention (`arion/state/store.py`, `arion/observability/events.py`):** Rehydrate daily/global `BudgetLedger` totals from additive audit events (`resource.admitted`, `resource.settled`, `resource.degraded`) and add bounded-batch pruning for `events` to address the measured `425,984 B/goal` SQLite growth.
  4. **Operator CLI (`arion/interfaces/cli.py`):** Explicit operator-only subcommands (`arion budget status|reset`, `arion resource degrade force|clear`), registered via the single CLI extension point coordinated with Agent 8 and Agent 16.

---

## Limitations

1. **No GitHub Actions CI run:** All test and benchmark results in this report are **local** (`Python 3.11.2`, `pytest 9.2.0` on Linux `6.1.158+`). No `.github/workflows/ci.yml` execution exists yet on this repository (`gh run list` is empty; owned by Agent 27 + maintainer action).
2. **No live LLM provider or real billing validation:** `ARION_LLM_BASE_URL` and `ARION_LLM_API_KEY` are unset (`test_live_provider.py` skipped). All dollar figures in `scripts/benchmark_agent11_resources.py` (`$59.1119` vs `$1.9460`) are offline simulations from the static `2026-12-03` planning snapshot, and downstream plan quality differences between `LOCAL`/`SMALL`/`LARGE` models are not empirically evaluated here.
3. **Package-boundary vs end-to-end engine proof:** Because D11 engine wiring is intentionally prohibited in this round, invariants (`refusal never becomes completed work`; `resource limits never authorize actions`) are proven structurally (AST import allowlist + runtime I/O traps + `ResourcePolicy.decide()` non-interference), not through a live `ExecutionEngine` hook. End-to-end integration tests will be required when D11 is scheduled post-reliability.
4. **Platform single-branch constraint:** Arena binds this session to `arena/9ec54f5d-arion` (PR #29) and forbids creating or pushing another branch name; Option B's clean branch extraction is therefore provided as a verified command sequence for Agent 1 / maintainer execution rather than pushed to a second branch ref.

---

## Verdict

- **For the canonical reliability candidate:** **`DEFER`** — keep `arion/resource/**` and all of PR #29 completely **out** of Agent 6's canonical reliability candidate (`0` files for Agent 6 to touch), and **REJECT** PR #29's Round-1 edits to `arion/memory/guidance.py`, `arion/memory/reflector.py`, and `tests/test_false_success_regression.py` from entering any candidate branch.
- **For the isolated resource-governor subsystem (`arion/resource/**` + 10 unique test suites, 172/172 passing at `6c66ccb`):** **`RETAIN`** on its isolated track (`arena/9ec54f5d-arion`) for a separate post-reliability review once (a) the canonical reliability candidate passes GitHub Actions CI and Agent 28's release gate, (b) Agent 1 assigns an official ADR number to `ADR-PENDING-resource-governor-budgeting.md`, and (c) Agent 1 authorizes executing the isolation diff plan above.
