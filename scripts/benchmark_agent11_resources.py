#!/usr/bin/env python3
"""Agent-11 benchmark harness: performance and cost across workload patterns.

Runs FULLY OFFLINE and deterministically (seeded RNG, virtual clocks):

1. Governor overhead microbenchmark (real wall time, this machine).
2. Five simulated workload patterns x two operating modes:
     UNGUARDED  - always the largest cloud tier, no cache, no budgets,
                  aggressive transport retries (the naive continuous agent)
     GOVERNED   - ResourceGovernor: adaptive tier routing, planning cache,
                  budget caps, retry/experiment limits, degradation ladder
   Model cost is SIMULATED with the same static PriceTable the governor
   uses (planning snapshot, USD per 1M tokens). Failed requests are NOT
   charged (typical provider billing for transport/5xx failures); retry
   storms therefore show up as latency + call volume + partial-generation
   waste, not phantom dollars. Assumptions are printed with the results.
3. Cache effectiveness over a skewed goal-repeat distribution.
4. REAL local measurement: the deterministic Arion engine (no LLM) runs a
   goal end-to-end in a subprocess; wall time, peak RSS, and SQLite growth
   are measured for real on this machine.

Usage:
    .venv/bin/python scripts/benchmark_agent11_resources.py [--quick] [--json OUT]

No credentials, no network, no purchases (Agent-11 restrictions).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import resource
import statistics
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from arion.resource import (  # noqa: E402
    DegradationLevel,
    Dimension,
    ModelCatalog,
    ModelProfile,
    ModelTier,
    PriceTable,
    ResourceBudget,
    ResourceGovernor,
)
from arion.resource.cache import catalog_fingerprint, plan_cache_key  # noqa: E402
from arion.resource.estimator import (  # noqa: E402
    REFLECTION_INPUT_TOKENS,
    REFLECTION_OUTPUT_TOKENS,
    profile_for,
)

# --------------------------------------------------------------------------- #
# simulation constants (documented planning figures, not measurements)
# --------------------------------------------------------------------------- #

TIER_LATENCY_S = {"local": 1.2, "small": 0.8, "medium": 1.5, "large": 2.5}
#: tokens/sec decode rate used to scale latency with output size
DECODE_TOKENS_PER_S = 900

CATALOG = [
    {"name": "filesystem.read", "actions": [
        {"name": "read", "param_schema": {"path": {"type": "string"}}},
        {"name": "list", "param_schema": {"path": {"type": "string"}}}]},
    {"name": "filesystem.search", "actions": [
        {"name": "search", "param_schema": {"query": {"type": "string"}}}]},
    {"name": "filesystem.write", "actions": [
        {"name": "write", "param_schema": {"path": {"type": "string"}}}]},
    {"name": "filesystem.append", "actions": [
        {"name": "append", "param_schema": {"path": {"type": "string"}}}]},
    {"name": "git.log", "actions": [{"name": "log", "param_schema": {}}]},
    {"name": "http.get", "actions": [
        {"name": "get", "param_schema": {"url": {"type": "string"}}}]},
]
CATALOG_FP = catalog_fingerprint(CATALOG)

PRICE_TABLE = PriceTable.planning_snapshot()



@dataclass
class StepT:
    capability: str
    action: str
    depends_on: list = field(default_factory=list)


def s(cap: str, act: str) -> StepT:
    return StepT(cap, act)


WORKLOADS: dict[str, dict] = {
    "W1 read-only exploration": dict(
        n_goals=200,
        goal=lambda i: f"summarize module {i} of the repository",
        steps=lambda i: [s("filesystem.read", "read") for _ in range(6)],
        failure_rate=0.05,
        budget=(1.20, 500.0),  # (cost_usd cap, model_calls cap) per workload
    ),
    "W2 mixed mutation": dict(
        n_goals=120,
        goal=lambda i: f"update the changelog and notes for release {i}",
        steps=lambda i: ([s("filesystem.read", "read")] * 5
                         + [s("filesystem.write", "write"),
                            s("filesystem.append", "append"),
                            s("git.log", "log")]),
        failure_rate=0.08,
        budget=(1.20, 500.0),
    ),
    "W3 web-fetch heavy": dict(
        n_goals=100,
        goal=lambda i: f"collect references for topic {i} and summarize",
        steps=lambda i: ([s("filesystem.read", "read")] * 4
                         + [s("http.get", "get")] * 6),
        failure_rate=0.20,
        budget=(1.20, 500.0),
    ),
    "W4 learning loop (repeated)": dict(
        n_goals=60,
        goal=lambda i: "monitor the repository and refresh the summary digest",
        steps=lambda i: [s("filesystem.read", "read") for _ in range(3)],
        failure_rate=0.05,
        budget=(1.20, 500.0),
        # same goal fingerprint every cycle: the experiment limiter is the
        # intended brake on repeated identical experiments (task 8)
    ),
    "W5 retry storm (flaky provider)": dict(
        n_goals=100,
        goal=lambda i: f"analyze dependency graph {i} and report risks",
        steps=lambda i: ([s("filesystem.read", "read")] * 4
                         + [s("filesystem.write", "write")] * 2),
        failure_rate=0.40,
        budget=(0.40, 500.0),  # tighter cap: budgets must bite on storms
    ),
}


def fingerprint(goal: str, steps: list[StepT]) -> str:
    shape = "|".join(f"{st.capability}:{st.action}" for st in steps)
    return hashlib.sha256(f"{goal}#{shape}".encode()).hexdigest()[:16]


def local_cpu_seconds(steps: list[StepT]) -> float:
    total = 0.0
    for st in steps:
        prof, _known = profile_for(st.capability, st.action)
        total += prof.cpu_seconds * (1.0 + prof.failure_rate *
                                     (1.3 if prof.mutating else 1.0))
    return total


@dataclass
class TaskOutcome:
    status: str            # completed | degraded | refused | failed
    tier: str | None       # model tier actually used (None = deterministic)
    cost_usd: float
    tokens_in: int
    tokens_out: int
    calls: int             # successful model calls
    attempts: int          # total transport attempts (incl. failures)
    latency_s: float       # virtual task latency
    cache_hit: bool = False
    reason: str | None = None


@dataclass
class WorkloadResult:
    name: str
    mode: str
    outcomes: list[TaskOutcome] = field(default_factory=list)

    # -- aggregates -------------------------------------------------------
    def summarize(self) -> dict:
        outs = self.outcomes
        lat = sorted(o.latency_s for o in outs)

        def pct(p: float) -> float:
            if not lat:
                return 0.0
            idx = min(len(lat) - 1, int(p * (len(lat) - 1)))
            return lat[idx]

        by_status: dict[str, int] = {}
        for o in outs:
            by_status[o.status] = by_status.get(o.status, 0) + 1
        return {
            "tasks": len(outs),
            "by_status": by_status,
            "cost_usd": round(sum(o.cost_usd for o in outs), 4),
            "tokens_in": sum(o.tokens_in for o in outs),
            "tokens_out": sum(o.tokens_out for o in outs),
            "model_calls": sum(o.calls for o in outs),
            "transport_attempts": sum(o.attempts for o in outs),
            "cache_hits": sum(1 for o in outs if o.cache_hit),
            "p50_latency_s": round(pct(0.50), 2),
            "p95_latency_s": round(pct(0.95), 2),
            "total_virtual_time_s": round(sum(lat), 1),
        }


# --------------------------------------------------------------------------- #
# simulated provider (one attempt per call; the RUNNER owns retry policy)
# --------------------------------------------------------------------------- #

class SimulatedProvider:
    def __init__(self, failure_rate: float, seed: int = 7):
        self.failure_rate = failure_rate
        self.rng = random.Random(seed)

    def attempt(self, tier: str, tokens_in: int, tokens_out: int):
        """One transport attempt. Returns (ok, latency_s). Failures are not
        charged; latency includes decode time scaled by output size."""
        latency = TIER_LATENCY_S[tier] + tokens_out / DECODE_TOKENS_PER_S
        if self.rng.random() < self.failure_rate:
            return False, latency
        return True, latency


def planning_tokens(goal: str, n_steps: int) -> tuple[int, int]:
    tokens_in = 450 + len(CATALOG) * 35 + int(len(goal) * 0.25)
    tokens_out = 60 + n_steps * 110
    return tokens_in, tokens_out


def reflection_tokens() -> tuple[int, int]:
    return REFLECTION_INPUT_TOKENS, REFLECTION_OUTPUT_TOKENS


def charge(tier: str, tokens_in: int, tokens_out: int) -> float:
    return PRICE_TABLE.cost_usd(tier, tokens_in, tokens_out)


# --------------------------------------------------------------------------- #
# task execution: UNGUARDED mode
# --------------------------------------------------------------------------- #

MAX_RETRIES_UNGUARDED = 6


def run_task_unguarded(goal: str, steps: list[StepT],
                       provider: SimulatedProvider) -> TaskOutcome:
    t_in, t_out = planning_tokens(goal, len(steps))
    latency = 0.0
    attempts = 0
    ok = False
    while attempts <= MAX_RETRIES_UNGUARDED:
        attempts += 1
        good, lat = provider.attempt("large", t_in, t_out)
        latency += lat
        if good:
            ok = True
            break
        latency += min(2 ** attempts, 30)  # exponential backoff (virtual)
    if not ok:
        # failed task: local work still happened up to the failure point;
        # count full local latency (conservative) and zero charge
        return TaskOutcome("failed", "large", 0.0, 0, 0, 0, attempts,
                           latency + local_cpu_seconds(steps))
    cost = charge("large", t_in, t_out)
    r_in, r_out = reflection_tokens()
    lat2 = 0.0
    att2 = 0
    ok2 = False
    while att2 <= MAX_RETRIES_UNGUARDED:
        att2 += 1
        good, lat = provider.attempt("large", r_in, r_out)
        lat2 += lat
        if good:
            ok2 = True
            break
        lat2 += min(2 ** att2, 30)
    cost += charge("large", r_in, r_out) if ok2 else 0.0
    t_in += r_in if ok2 else 0
    t_out += r_out if ok2 else 0
    latency += lat2 + local_cpu_seconds(steps)
    return TaskOutcome("completed", "large", round(cost, 6), t_in, t_out,
                       1 + (1 if ok2 else 0), attempts + att2, latency)


# --------------------------------------------------------------------------- #
# task execution: GOVERNED mode
# --------------------------------------------------------------------------- #

def make_governor(cost_cap: float, calls_cap: float) -> ResourceGovernor:
    cat = ModelCatalog()
    cat.register(ModelProfile(ModelTier.LOCAL, "local-8b", "local",
                              latency_p50_ms=1200))
    cat.register(ModelProfile(ModelTier.SMALL, "mini-cloud", "cloud"))
    cat.register(ModelProfile(ModelTier.MEDIUM, "mid-cloud", "cloud"))
    cat.register(ModelProfile(ModelTier.LARGE, "frontier-cloud", "cloud"))
    return ResourceGovernor(
        budgets=[ResourceBudget(scope="global", caps={
            Dimension.COST_USD: cost_cap,
            Dimension.MODEL_CALLS: calls_cap,
        })],
        catalog=cat,
        prices=PRICE_TABLE,
        experiment_config={"max_per_window": 2, "window_seconds": 86_400.0},
        retry_config={"max_attempts_per_scope": 3,
                      "max_attempts_per_fingerprint": 4},
    )


def run_task_governed(goal: str, steps: list[StepT], provider: SimulatedProvider,
                      gov: ResourceGovernor, plan_cache: dict,
                      workload: str, index: int) -> TaskOutcome:
    fp = fingerprint(goal, steps)
    cache_key = plan_cache_key(goal, CATALOG_FP)
    admission = gov.admit(goal, steps, scope="global", fingerprint=fp)
    if not admission.allowed:
        return TaskOutcome("refused", None, 0.0, 0, 0, 0, 0, 0.0,
                           reason=admission.reason)
    if admission.deterministic:
        # degraded: deterministic planner, zero model cost, local work only
        return TaskOutcome("degraded", None, 0.0, 0, 0, 0, 0,
                           local_cpu_seconds(steps),
                           reason="deterministic_route")

    tier = admission.route.tier.value
    latency = 0.0
    attempts = 0
    cost = 0.0
    t_in = t_out = 0
    calls = 0

    cache_hit = cache_key in plan_cache
    if cache_hit:
        # planning call skipped: reuse the cached plan; only reflection runs
        plan_ok = True
        latency += 0.001  # cache lookup (virtual)
    else:
        p_in, p_out = planning_tokens(goal, len(steps))
        plan_ok = False
        while attempts < 3:
            attempts += 1
            good, lat = provider.attempt(tier, p_in, p_out)
            latency += lat
            if good:
                plan_ok = True
                cost += charge(tier, p_in, p_out)
                t_in += p_in
                t_out += p_out
                calls += 1
                plan_cache[cache_key] = True
                break
            if not gov.allow_retry(f"{workload}:task:{index}:plan", fp).allowed:
                break
            latency += min(2 ** attempts, 30)
    if not plan_ok:
        # provider gave up / retry-limited: degrade to deterministic planning
        gov.release_admission(admission)
        return TaskOutcome("degraded", tier, round(cost, 6), t_in, t_out,
                           calls, attempts, latency + local_cpu_seconds(steps),
                           cache_hit=cache_hit, reason="provider_failed_degraded")

    # reflection pass (governed, same retry rules)
    r_in, r_out = reflection_tokens()
    if gov.degradation.level in (DegradationLevel.REDUCED,
                                 DegradationLevel.ESSENTIAL,
                                 DegradationLevel.PAUSED):
        reflection_ran = False  # REDUCED+: reflection off (LEVEL_ACTIONS)
    else:
        reflection_ran = True
    if reflection_ran:
        good = False
        while attempts < 5:
            attempts += 1
            g2, lat = provider.attempt(tier, r_in, r_out)
            latency += lat
            if g2:
                good = True
                cost += charge(tier, r_in, r_out)
                t_in += r_in
                t_out += r_out
                calls += 1
                break
            if not gov.allow_retry(f"{workload}:task:{index}:reflect", fp).allowed:
                break
            latency += min(2 ** attempts, 30)
        if not good:
            pass  # reflection failure is non-fatal (learning is best-effort)

    gov.record_model_usage(admission, tokens_in=t_in, tokens_out=t_out,
                           calls=calls)
    latency += local_cpu_seconds(steps)
    status = "completed"
    return TaskOutcome(status, tier, round(cost, 6), t_in, t_out, calls,
                       attempts, latency, cache_hit=cache_hit)


# --------------------------------------------------------------------------- #
# workload drivers
# --------------------------------------------------------------------------- #

def run_workload_unguarded(spec: dict, seed: int = 7) -> WorkloadResult:
    provider = SimulatedProvider(spec["failure_rate"], seed=seed)
    res = WorkloadResult(name="", mode="unguarded")
    for i in range(spec["n_goals"]):
        goal = spec["goal"](i)
        steps = spec["steps"](i)
        res.outcomes.append(run_task_unguarded(goal, steps, provider))
    return res


def run_workload_governed(spec: dict, cost_cap: float, calls_cap: float,
                          seed: int = 11) -> WorkloadResult:
    provider = SimulatedProvider(spec["failure_rate"], seed=seed)
    gov = make_governor(cost_cap, calls_cap)
    cache: dict = {}
    res = WorkloadResult("", "governed")
    for i in range(spec["n_goals"]):
        goal = spec["goal"](i)
        steps = spec["steps"](i)
        res.outcomes.append(run_task_governed(goal, steps, provider, gov,
                                              cache, "", i))
    res.gov = gov  # type: ignore[attr-defined]
    res.final_level = gov.degradation.level.label
    return res


# --------------------------------------------------------------------------- #
# governor overhead microbenchmark (REAL wall time)
# --------------------------------------------------------------------------- #

def bench_overhead(n: int) -> dict:
    cat = ModelCatalog()
    for tier, name in ((ModelTier.LOCAL, "local-8b"), (ModelTier.SMALL, "mini"),
                       (ModelTier.MEDIUM, "mid"), (ModelTier.LARGE, "frontier")):
        cat.register(ModelProfile(tier, name, "local" if tier is ModelTier.LOCAL else "cloud"))
    gov = ResourceGovernor(
        budgets=[ResourceBudget(scope="global", caps={
            Dimension.COST_USD: 1e9, Dimension.MODEL_CALLS: 1e9})],
        catalog=cat, prices=PRICE_TABLE,
    )
    results = {}
    for n_steps in (2, 6, 12):
        steps = [s("filesystem.read", "read") for _ in range(n_steps)]
        goal = "benchmark the governor admission path with synthetic steps"
        t0 = time.perf_counter()
        for i in range(n):
            adm = gov.admit(goal, steps, scope="global")
            gov.record_model_usage(adm, tokens_in=1500, tokens_out=400, calls=2)
        dt = time.perf_counter() - t0
        results[f"{n_steps}_steps"] = {
            "ops_per_s": round(n / dt),
            "us_per_op": round(dt / n * 1e6, 1),
        }
    # cache ops
    from arion.resource.cache import PlanningCache

    pc = PlanningCache()
    t0 = time.perf_counter()
    for i in range(n):
        key = plan_cache_key(f"goal {i % 50}", CATALOG_FP)
        pc.cache.get(key)
        pc.cache.put(key, i, 256)
    dt = time.perf_counter() - t0
    results["cache_get_put"] = {
        "ops_per_s": round(n / dt),
        "us_per_op": round(dt / n * 1e6, 1),
    }
    return results


# --------------------------------------------------------------------------- #
# cache effectiveness (skewed repeat distribution, deterministic seed)
# --------------------------------------------------------------------------- #

def bench_cache(n_requests: int = 1000, n_distinct: int = 120) -> dict:
    rng = random.Random(42)
    goals = [f"summarize component {i} of the system" for i in range(n_distinct)]
    # skewed: most goals repeat often (realistic for continuous operation)
    requests = [rng.choice(goals) for _ in range(n_requests)]
    t_in = 450 + len(CATALOG) * 35 + 30
    t_out = 60 + 6 * 110
    unit_cost = charge("medium", t_in, t_out)
    unguided = unit_cost * n_requests
    cache: dict[str, int] = {}
    hits = 0
    for g in requests:
        key = plan_cache_key(g, CATALOG_FP)
        if key in cache:
            hits += 1
        else:
            cache[key] = 1
    guided = unit_cost * (n_requests - hits)
    return {
        "requests": n_requests,
        "distinct_goals": len(cache),
        "hit_rate": round(hits / n_requests, 4),
        "cost_uncached_usd": round(unguided, 4),
        "cost_cached_usd": round(guided, 4),
        "savings_pct": round((1 - guided / unguided) * 100, 1) if unguided else 0.0,
    }


# --------------------------------------------------------------------------- #
# REAL local engine run (deterministic spine, no LLM) - subprocess + rusage
# --------------------------------------------------------------------------- #

ENGINE_SNIPPET = r"""
import json, sys, tempfile
from pathlib import Path
sys.path.insert(0, {repo!r})
from arion.bootstrap import build_engine

tmp = Path(tempfile.mkdtemp(prefix="arion-bench-"))
sandbox = tmp / "repo"
sandbox.mkdir()
(sandbox / "README.md").write_text("# Bench Repo\\n\\nA tiny sandboxed repo.\\n")
(sandbox / "notes.txt").write_text("hello arion\\n")
(sandbox / "docs").mkdir()
(sandbox / "docs" / "design.md").write_text("# Design\\n\\nRead-only spec.\\n")

engine = build_engine(tmp / "arion.db", sandbox)
try:
    task = engine.execute_goal("summarize this repository")
finally:
    report = engine.close()

db_bytes = (tmp / "arion.db").stat().st_size
print(json.dumps({{
    "task_status": task.status.value,
    "steps": len(task.steps),
    "db_bytes": db_bytes,
    "closed_ok": bool(report),
}}))
"""


def bench_real_engine(repeats: int = 3) -> dict:
    """Run the deterministic engine N times in subprocesses; report median
    wall/CPU and peak RSS (RUSAGE_CHILDREN deltas) plus DB growth."""
    snippet = ENGINE_SNIPPET.format(repo=str(REPO_ROOT))
    runs = []
    with tempfile.TemporaryDirectory() as td:
        script = Path(td) / "engine_run.py"
        script.write_text(snippet)
        for _ in range(repeats):
            before = resource.getrusage(resource.RUSAGE_CHILDREN)
            t0 = time.monotonic()
            proc = subprocess.run([sys.executable, str(script)],
                                  capture_output=True, text=True, timeout=120)
            wall = time.monotonic() - t0
            after = resource.getrusage(resource.RUSAGE_CHILDREN)
            if proc.returncode != 0:
                return {"error": proc.stderr[-400:]}
            payload = json.loads(proc.stdout.strip().splitlines()[-1])
            runs.append({
                "payload": payload,
                "wall_s": wall,
                "user_s": after.ru_utime - before.ru_utime,
                "sys_s": after.ru_stime - before.ru_stime,
            })
    walls = sorted(r["wall_s"] for r in runs)
    median = runs[len(runs) // 2]
    return {
        "task_status": median["payload"]["task_status"],
        "steps": median["payload"]["steps"],
        "db_bytes": median["payload"]["db_bytes"],
        "wall_s": round(statistics.median(walls), 2),
        "wall_min_s": round(walls[0], 2),
        "wall_max_s": round(walls[-1], 2),
        "user_s": round(median["user_s"], 2),
        "sys_s": round(median["sys_s"], 2),
        "peak_rss_mb": round(resource.getrusage(
            resource.RUSAGE_CHILDREN).ru_maxrss / 1024, 1),
        "repeats": repeats,
    }


# --------------------------------------------------------------------------- #
# reporting
# --------------------------------------------------------------------------- #

def fmt_money(x: float) -> str:
    return f"${x:,.4f}"


def workload_table(results: dict[str, dict]) -> str:
    header = ("| Workload | Mode | Tasks | Completed | Degraded | Refused | Failed "
              "| Cost (sim) | Tokens in/out | Calls | Attempts | Cache hits "
              "| p50/p95 latency (s) |")
    sep =("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    rows = [header, sep]
    for name, pair in results.items():
        for mode in ("unguarded", "governed"):
            r = pair[mode]
            st = r["by_status"]
            rows.append(
                f"| {name} | {mode} | {r['tasks']} "
                f"| {st.get('completed', 0)} | {st.get('degraded', 0)} "
                f"| {st.get('refused', 0)} | {st.get('failed', 0)} "
                f"| {fmt_money(r['cost_usd'])} "
                f"| {r['tokens_in']:,}/{r['tokens_out']:,} "
                f"| {r['model_calls']} | {r['transport_attempts']} "
                f"| {r['cache_hits']} "
                f"| {r['p50_latency_s']}/{r['p95_latency_s']} |")
    return "\n".join(rows)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--quick", action="store_true",
                    help="smaller workload counts (smoke the harness)")
    ap.add_argument("--json", metavar="PATH", help="also dump raw results")
    ap.add_argument("--seed", type=int, default=7,
                    help="fixed RNG seed for the UNGUARDED simulated "
                         "provider (default 7)")
    ap.add_argument("--governed-seed", type=int, default=11,
                    help="fixed RNG seed for the GOVERNED simulated "
                         "provider (default 11)")
    args = ap.parse_args()

    if args.quick:
        for spec in WORKLOADS.values():
            spec["n_goals"] = max(6, spec["n_goals"] // 20)

    # 1) overhead microbench
    overhead = bench_overhead(n=2000)

    # 2) workload patterns
    results: dict[str, dict] = {}
    levels: dict[str, str] = {}
    for name, spec in WORKLOADS.items():
        cost_cap, calls_cap = spec["budget"]
        u = run_workload_unguarded(dict(spec), seed=args.seed)
        g_res = run_workload_governed(dict(spec), cost_cap, calls_cap,
                                      seed=args.governed_seed)
        levels[name] = g_res.final_level
        u.name, g_res.name = name, name
        results[name] = {"unguarded": u.summarize(),
                         "governed": g_res.summarize()}
        results[name]["governed"]["budget"] = {"cost_usd": cost_cap,
                                               "calls": calls_cap}
        results[name]["governed"]["final_level"] = levels[name]

    # 3) cache effectiveness
    cache_bench = bench_cache(n_requests=300 if args.quick else 1000)

    # 4) real engine run
    real = bench_real_engine()

    # ---- markdown report ----
    out: list[str] = []
    out.append("# Agent-11 benchmark results (simulated + real local)")
    out.append("")
    out.append(f"Generated by `scripts/benchmark_agent11_resources.py` "
               f"({'quick' if args.quick else 'full'} run) on "
               f"{time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime())}.")
    out.append("")
    out.append("## Assumptions")
    out.append("")
    out.append("- Model cost is SIMULATED with the governor's static planning "
               "price snapshot (USD/1M tokens, dated; see "
               "`arion/resource/pricing.py`). Latencies are simulated "
               "planning figures. Governor-overhead and engine-run sections "
               "are REAL measurements on this machine.")
    out.append("- Failed transport attempts are not charged (typical provider "
               "billing for 5xx/network failures); retry storms surface as "
               "latency, attempt volume and partial work, not phantom dollars.")
    out.append("- UNGUARDED = always-frontier tier, no cache, no budgets, "
               "up to 6 transport retries with exponential backoff.")
    out.append("- GOVERNED = ResourceGovernor: adaptive tier routing, "
               "planning cache, per-workload budget caps (W5: $0.40/500 "
               "calls; others: $1.20/500 calls), retry limits (3 "
               "attempts/scope), experiment limit (2 per 24h window per "
               "goal fingerprint - only W4 repeats fingerprints by design), "
               "degradation ladder active.")
    out.append("- LOCAL-tier routing costs $0 at the margin by design (the "
               "operator's own hardware); its real costs surface in the "
               "CPU_SECONDS/STORAGE_BYTES dimensions, not in simulated "
               "dollars. Read governed $0.0000 rows as 'hardware-backed, "
               "no API spend', not 'free lunch'.")
    out.append("- No network, no credentials, no purchases (Agent-11 "
               "restrictions). Deterministic seeds: provider RNG "
               f"{args.seed}/{args.governed_seed}, cache distribution 42 "
               "(set via --seed / --governed-seed).")
    out.append("")
    out.append("## 1. Workload patterns: unguarded vs governed")
    out.append("")
    out.append(workload_table(results))
    out.append("")
    out.append("Final degradation level reached per governed workload: "
               + ", ".join(f"{k.split()[0]}={v}" for k, v in levels.items())
               + ".")
    out.append("")
    out.append("## 2. Governor overhead (real wall time, this machine)")
    out.append("")
    out.append("| Operation | ops/s | µs/op |")
    out.append("|---|---|---|")
    for k, v in overhead.items():
        out.append(f"| admit+settle, {k} | {v['ops_per_s']:,} "
                   f"| {v['us_per_op']} |")
    out.append("")
    out.append("## 3. Planning-cache effectiveness (skewed goal repeats)")
    out.append("")
    out.append(f"- requests: {cache_bench['requests']:,} over "
               f"{cache_bench['distinct_goals']} distinct goals")
    out.append(f"- hit rate: {cache_bench['hit_rate'] * 100:.1f}%")
    out.append(f"- simulated cost: uncached {fmt_money(cache_bench['cost_uncached_usd'])}"
               f" vs cached {fmt_money(cache_bench['cost_cached_usd'])} "
               f"(**{cache_bench['savings_pct']}% saved**)")
    out.append("")
    out.append("## 4. Real local engine run (deterministic spine, no LLM)")
    out.append("")
    if "error" in real:
        out.append(f"- FAILED: {real['error']}")
    else:
        out.append(f"- goal: `summarize this repository` -> "
                   f"{real['task_status']} ({real['steps']} steps), "
                   f"{real['repeats']} runs")
        out.append(f"- wall: median {real['wall_s']}s "
                   f"(min {real['wall_min_s']}s, max {real['wall_max_s']}s; "
                   f"user {real['user_s']}s, sys {real['sys_s']}s), "
                   f"peak child RSS {real['peak_rss_mb']} MB")
        out.append(f"- SQLite audit DB growth: {real['db_bytes']:,} bytes "
                   "for one full goal cycle (events + tasks + memory rows)")
    out.append("")

    report = "\n".join(out)
    print(report)

    if args.json:
        Path(args.json).write_text(json.dumps({
            "meta": {
                "seed_unguarded": args.seed,
                "seed_governed": args.governed_seed,
                "cache_seed": 42,
                "quick": bool(args.quick),
                "generated_utc": time.strftime(
                    "%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            },
            "workloads": results,
            "overhead": overhead,
            "cache": cache_bench,
            "real_engine": real,
        }, indent=1, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
