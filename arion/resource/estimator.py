"""Task-level resource estimation (ADR-PENDING D3).

Purpose: BEFORE a plan runs, know its expected cost shape - model tokens,
dollars, CPU seconds, storage, network - so the scheduler can admit, route,
throttle or refuse it. Estimates are HEURISTICS with explicit, tunable
constants; they are planning inputs, never authority, and never claim
precision they do not have.

Two estimation sources:

1. ``estimate_plan`` - static model: plan steps x per-action cost profiles
   (registry-shaped metadata) + model-call token heuristics priced through
   the static PriceTable.
2. ``estimate_from_history`` - learned refinement: EWMA over observed step
   records (capability, action, attempts, duration, storage) with Bayesian
   shrinkage toward the static defaults, so cold starts behave like the
   static model and warm systems get measured costs.

Privacy/bound rule: estimators consume STRUCTURED metadata only (counts,
names, categories). Prompts, model outputs and file contents are never
ingested; the memory digest is accounted as a CHARACTER COUNT, not its text.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Any, Iterable, Mapping, Protocol

from arion.resource.errors import EstimateError
from arion.resource.pricing import PriceTable


def _est_nonneg_int(value: Any, what: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise EstimateError(f"{what} must be an int >= 0 (got {value!r})")
    return value


def _est_nonneg_finite(value: Any, what: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise EstimateError(f"{what} must be a finite number >= 0 (got {value!r})")
    f = float(value)
    if not math.isfinite(f) or f < 0.0:
        raise EstimateError(f"{what} must be a finite number >= 0 (got {value!r})")
    return f

# --------------------------------------------------------------------------- #
# Token heuristics (documented planning constants; ~4 chars per token)
# --------------------------------------------------------------------------- #

#: PLANNING_SYSTEM_PROMPT in providers/openai_compat.py is ~1.7 KB -> ~450 tokens.
PLANNING_SYSTEM_PROMPT_TOKENS = 450
#: One catalog entry (name + actions + param schema summary) ~ 35 tokens.
CATALOG_TOKENS_PER_CAPABILITY = 35
#: Rough chars->tokens for goal text and the memory digest.
TOKENS_PER_CHAR = 0.25
#: Memory digest is bounded by ContextBudget.max_chars (default 4000).
MEMORY_DIGEST_TOKENS_DEFAULT = 1000
#: One emitted JSON plan step (intent+capability+action+params+verification).
OUTPUT_TOKENS_PER_STEP = 110
#: Envelope overhead around a structured plan response.
OUTPUT_ENVELOPE_TOKENS = 60
#: Reflection pass (episode digest in, structured reflection out).
REFLECTION_INPUT_TOKENS = 1500
REFLECTION_OUTPUT_TOKENS = 350


@dataclass(frozen=True)
class EstimateConfig:
    """Tunable heuristic constants (frozen: replace() for variants)."""

    planning_system_prompt_tokens: int = PLANNING_SYSTEM_PROMPT_TOKENS
    catalog_tokens_per_capability: int = CATALOG_TOKENS_PER_CAPABILITY
    tokens_per_char: float = TOKENS_PER_CHAR
    memory_digest_tokens: int = MEMORY_DIGEST_TOKENS_DEFAULT
    output_tokens_per_step: int = OUTPUT_TOKENS_PER_STEP
    output_envelope_tokens: int = OUTPUT_ENVELOPE_TOKENS
    reflection_input_tokens: int = REFLECTION_INPUT_TOKENS
    reflection_output_tokens: int = REFLECTION_OUTPUT_TOKENS
    #: Reflection runs once per task when enabled (learning loop, ADR-013).
    reflection_enabled: bool = True
    #: Unknown capabilities are priced at this conservative profile rather
    #: than assumed free (fail closed).
    unknown_capability_penalty: float = 2.0
    #: Shrinkage weight for history blending (more = trust static defaults).
    history_blend_weight: float = 3.0
    #: Transient-failure retry weight applied to mutating actions when the
    #: registry's retry_safe metadata is unavailable (integration maps it).
    mutating_retry_weight: float = 1.3

    def __post_init__(self) -> None:
        for name in (
            "planning_system_prompt_tokens",
            "catalog_tokens_per_capability",
            "memory_digest_tokens",
            "output_tokens_per_step",
            "output_envelope_tokens",
            "reflection_input_tokens",
            "reflection_output_tokens",
        ):
            _est_nonneg_int(getattr(self, name), name)
        for name in (
            "tokens_per_char",
            "unknown_capability_penalty",
            "history_blend_weight",
            "mutating_retry_weight",
        ):
            _est_nonneg_finite(getattr(self, name), name)
        if not isinstance(self.reflection_enabled, bool):
            raise EstimateError("reflection_enabled must be a bool")


@dataclass(frozen=True)
class StepCostProfile:
    """Expected local cost of ONE (capability, action) execution.

    ``failure_rate`` is the observed/assumed probability of a transient
    failure needing a retry; ``mutating`` marks world-changing actions
    (feeds difficulty scoring and the retry weight)."""

    cpu_seconds: float = 0.02
    memory_bytes: int = 4 * 1024 * 1024
    storage_bytes: int = 0
    network_requests: int = 0
    network_bytes: int = 0
    failure_rate: float = 0.05
    mutating: bool = False

    def __post_init__(self) -> None:
        _est_nonneg_finite(self.cpu_seconds, "cpu_seconds")
        _est_nonneg_int(self.memory_bytes, "memory_bytes")
        _est_nonneg_int(self.storage_bytes, "storage_bytes")
        _est_nonneg_int(self.network_requests, "network_requests")
        _est_nonneg_int(self.network_bytes, "network_bytes")
        _est_nonneg_finite(self.failure_rate, "failure_rate")
        if not isinstance(self.mutating, bool):
            raise EstimateError("mutating must be a bool")


#: Default profiles for the capabilities Arion ships (M0-M9 registry).
#: Values are order-of-magnitude planning figures for a typical personal
#: machine; history blending replaces them with measured values over time.
DEFAULT_STEP_PROFILES: dict[tuple[str, str], StepCostProfile] = {
    # filesystem.read: list / read - local IO, cheap, occasional partial read
    ("filesystem.read", "list"): StepCostProfile(cpu_seconds=0.005, storage_bytes=8_000,
                                                 failure_rate=0.02),
    ("filesystem.read", "read"): StepCostProfile(cpu_seconds=0.01, storage_bytes=64_000,
                                                 failure_rate=0.03),
    # filesystem.search: walks a tree - CPU-bound
    ("filesystem.search", "search"): StepCostProfile(cpu_seconds=0.25, memory_bytes=16 * 1024 * 1024,
                                                     storage_bytes=128_000, failure_rate=0.05),
    # filesystem.write / append: mutating, verification + checkpoint overhead
    ("filesystem.write", "write"): StepCostProfile(cpu_seconds=0.03, storage_bytes=256_000,
                                                   failure_rate=0.08, mutating=True),
    ("filesystem.append", "append"): StepCostProfile(cpu_seconds=0.02, storage_bytes=64_000,
                                                     failure_rate=0.08, mutating=True),
    # git.log: spawns a subprocess - the most expensive local action
    ("git.log", "log"): StepCostProfile(cpu_seconds=0.4, memory_bytes=32 * 1024 * 1024,
                                        storage_bytes=256_000, failure_rate=0.05),
    # http.get: the ONLY network action - bandwidth + latency + flakiness
    ("http.get", "get"): StepCostProfile(cpu_seconds=0.1, memory_bytes=8 * 1024 * 1024,
                                         network_requests=1, network_bytes=512_000,
                                         failure_rate=0.2, mutating=False),
}

#: Conservative profile for capabilities nobody profiled yet (fail closed).
UNKNOWN_PROFILE = StepCostProfile(cpu_seconds=0.5, memory_bytes=32 * 1024 * 1024,
                                  storage_bytes=256_000, network_requests=1,
                                  network_bytes=256_000, failure_rate=0.2,
                                  mutating=True)


def profile_for(capability: str, action: str,
                extra: dict[tuple[str, str], StepCostProfile] | None = None,
                ) -> tuple[StepCostProfile, bool]:
    """(profile, is_known) for one action; unknown actions get the
    conservative fallback (never a free pass)."""
    if extra:
        hit = extra.get((capability, action))
        if hit is not None:
            return hit, True
    hit = DEFAULT_STEP_PROFILES.get((capability, action))
    if hit is not None:
        return hit, True
    # capability-level fallback: any action of a known capability
    for (cap, _act), prof in sorted(DEFAULT_STEP_PROFILES.items()):
        if cap == capability:
            return prof, True
    return UNKNOWN_PROFILE, False


@dataclass
class ResourceEstimate:
    """Expected resource shape of one task/plan (all planning figures)."""

    model_calls: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0
    cpu_seconds: float = 0.0
    memory_bytes: int = 0        # peak working set (max over steps, not sum)
    storage_bytes: int = 0       # cumulative persisted bytes
    network_requests: int = 0
    network_bytes: int = 0
    #: number of steps whose profile was unknown (conservative pricing)
    unknown_steps: int = 0

    def add(self, other: "ResourceEstimate") -> "ResourceEstimate":
        return ResourceEstimate(
            model_calls=self.model_calls + other.model_calls,
            tokens_in=self.tokens_in + other.tokens_in,
            tokens_out=self.tokens_out + other.tokens_out,
            cost_usd=round(self.cost_usd + other.cost_usd, 6),
            cpu_seconds=round(self.cpu_seconds + other.cpu_seconds, 6),
            memory_bytes=max(self.memory_bytes, other.memory_bytes),
            storage_bytes=self.storage_bytes + other.storage_bytes,
            network_requests=self.network_requests + other.network_requests,
            network_bytes=self.network_bytes + other.network_bytes,
            unknown_steps=self.unknown_steps + other.unknown_steps,
        )

    def scale(self, factor: float) -> "ResourceEstimate":
        f = _est_nonneg_finite(factor, "scale factor")
        return ResourceEstimate(
            model_calls=int(self.model_calls * f),
            tokens_in=int(self.tokens_in * f),
            tokens_out=int(self.tokens_out * f),
            cost_usd=round(self.cost_usd * f, 6),
            cpu_seconds=round(self.cpu_seconds * f, 6),
            memory_bytes=int(self.memory_bytes * f),
            storage_bytes=int(self.storage_bytes * f),
            network_requests=int(self.network_requests * f),
            network_bytes=int(self.network_bytes * f),
            unknown_steps=self.unknown_steps,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "model_calls": self.model_calls,
            "tokens_in": self.tokens_in,
            "tokens_out": self.tokens_out,
            "cost_usd": round(self.cost_usd, 6),
            "cpu_seconds": round(self.cpu_seconds, 4),
            "memory_bytes": self.memory_bytes,
            "storage_bytes": self.storage_bytes,
            "network_requests": self.network_requests,
            "network_bytes": self.network_bytes,
            "unknown_steps": self.unknown_steps,
        }


class _StepLike(Protocol):
    """Duck type accepted by the estimator: PlanStep, StructuredStep, or a
    simple namespace exposing the same fields."""

    capability: str
    action: str
    depends_on: list[int]


def _step_field(step: Any, name: str, default: Any = None) -> Any:
    if isinstance(step, dict):
        return step.get(name, default)
    return getattr(step, name, default)


def _normalize_steps(steps: Iterable[Any]) -> list[Any]:
    out = list(steps)
    for i, s in enumerate(out):
        cap = _step_field(s, "capability")
        act = _step_field(s, "action")
        if not isinstance(cap, str) or not isinstance(act, str):
            raise EstimateError(
                f"step {i}: capability/action must be strings "
                f"(got {cap!r}/{act!r}) - fail closed")
    return out


def estimate_plan(
    steps: Iterable[Any],
    *,
    goal: str = "",
    catalog_size: int = 8,
    memory_digest_chars: int = 0,
    tier: str = "medium",
    prices: PriceTable | None = None,
    config: EstimateConfig | None = None,
    profiles: dict[tuple[str, str], StepCostProfile] | None = None,
    reflection_enabled: bool | None = None,
) -> ResourceEstimate:
    """Static estimate for one plan.

    ``steps`` may be PlanStep/StructuredStep/dicts. ``tier`` prices the model
    calls through ``prices`` (default: the planning snapshot). Unknown
    capabilities are priced conservatively (never free).
    """
    cfg = config or EstimateConfig()
    table = prices or PriceTable.planning_snapshot()
    if not isinstance(goal, str):
        raise EstimateError(f"goal must be a string (got {type(goal).__name__})")
    _est_nonneg_int(catalog_size, "catalog_size")
    _est_nonneg_int(memory_digest_chars, "memory_digest_chars")
    refl_enabled = cfg.reflection_enabled if reflection_enabled is None else reflection_enabled
    if not isinstance(refl_enabled, bool):
        raise EstimateError("reflection_enabled must be a bool")
    norm = _normalize_steps(steps)

    # ---- model-call tokens (planning pass) ----
    goal_tokens = int(len(goal) * cfg.tokens_per_char)
    memory_tokens = int(memory_digest_chars * cfg.tokens_per_char) if memory_digest_chars else 0
    tokens_in = (
        cfg.planning_system_prompt_tokens
        + catalog_size * cfg.catalog_tokens_per_capability
        + goal_tokens
        + memory_tokens
    )
    tokens_out = (
        cfg.output_envelope_tokens
        + len(norm) * cfg.output_tokens_per_step
    )
    calls = 1
    if refl_enabled:
        calls += 1
        tokens_in += cfg.reflection_input_tokens
        tokens_out += cfg.reflection_output_tokens

    price = table.price_for(tier)
    cost = price.cost_usd(tokens_in, tokens_out)

    est = ResourceEstimate(
        model_calls=calls,
        tokens_in=tokens_in,
        tokens_out=tokens_out,
        cost_usd=cost,
    )

    # ---- local execution costs (per step) ----
    local = ResourceEstimate()
    for s in norm:
        cap = _step_field(s, "capability")
        act = _step_field(s, "action")
        prof, known = profile_for(cap, act, profiles)
        if not known:
            # conservative penalty applied on top of the unknown profile
            prof = replace(
                prof,
                cpu_seconds=round(prof.cpu_seconds * cfg.unknown_capability_penalty, 6),
            )
        # retry weight: mutating actions cost more in expectation
        weight = cfg.mutating_retry_weight if prof.mutating else 1.0
        attempts = 1.0 + prof.failure_rate * weight
        local = local.add(ResourceEstimate(
            cpu_seconds=round(prof.cpu_seconds * attempts, 6),
            memory_bytes=prof.memory_bytes,
            storage_bytes=int(prof.storage_bytes * attempts),
            network_requests=int(prof.network_requests * attempts),
            network_bytes=int(prof.network_bytes * attempts),
            unknown_steps=0 if known else 1,
        ))
    return est.add(local)


# --------------------------------------------------------------------------- #
# History-based refinement (learning loop input)
# --------------------------------------------------------------------------- #

def estimate_from_history(
    records: Iterable[dict[str, Any]],
    *,
    config: EstimateConfig | None = None,
    base: ResourceEstimate | None = None,
) -> ResourceEstimate:
    """Blend observed step records into the static estimate.

    ``records``: dicts with keys ``capability``, ``action`` and OPTIONAL
    ``attempts`` (int >= 1), ``duration_s`` (float >= 0), ``storage_bytes``
    (int >= 0), ``status`` (str; anything not "completed"/"success" counts
    as a failure for the empirical failure rate).

    Per (capability, action) the observed mean is shrunk toward the static
    profile with weight ``history_blend_weight`` (Bayesian-style): with 0
    samples the static profile wins; with many samples measurements dominate.
    """
    cfg = config or EstimateConfig()
    w = _est_nonneg_finite(cfg.history_blend_weight, "history_blend_weight")

    records = list(records)  # materialize once (callers may pass generators)
    observed: dict[tuple[str, str], list[Mapping[str, Any]]] = {}
    if not records:
        # No observations: the static estimate IS the estimate (callers pass
        # base=estimate_plan(...) and get it back untouched). Learning only
        # ever REPLACES per-action statics with measured blends.
        return base if base is not None else ResourceEstimate()
    for r in records:
        if not isinstance(r, Mapping):
            raise EstimateError("history records must be mappings")
        cap, act = r.get("capability"), r.get("action")
        if not isinstance(cap, str) or not isinstance(act, str):
            raise EstimateError("history records need string capability/action")
        raw_att = r.get("attempts")
        if raw_att is not None:
            if isinstance(raw_att, bool) or not isinstance(raw_att, int) or raw_att < 1:
                raise EstimateError(
                    f"history record attempts must be int >= 1 (got {raw_att!r})")
        raw_dur = r.get("duration_s")
        if raw_dur is not None:
            _est_nonneg_finite(raw_dur, "history record duration_s")
        raw_sto = r.get("storage_bytes")
        if raw_sto is not None:
            _est_nonneg_finite(raw_sto, "history record storage_bytes")
        observed.setdefault((cap, act), []).append(r)

    merged_profiles: dict[tuple[str, str], StepCostProfile] = {}
    for key, rows in sorted(observed.items()):
        static, known = profile_for(key[0], key[1])
        n = len(rows)
        denom = n + w
        # attempts -> retry weight; duration -> cpu; storage -> storage
        attempts = [int(r["attempts"]) if r.get("attempts") is not None else 1
                    for r in rows]
        durations = [float(r["duration_s"]) for r in rows
                     if r.get("duration_s") is not None]
        storages = [int(r["storage_bytes"]) for r in rows
                    if r.get("storage_bytes") is not None]
        failures = sum(1 for r in rows
                       if str(r.get("status", "completed")).lower()
                       not in ("completed", "success"))
        mean_attempts = sum(attempts) / n
        cpu_obs = (sum(durations) / len(durations) / max(1.0, mean_attempts)) if durations else static.cpu_seconds
        storage_obs = (sum(storages) / len(storages)) if storages else float(static.storage_bytes)
        fail_obs = failures / n
        blended = StepCostProfile(
            cpu_seconds=round((static.cpu_seconds * w + cpu_obs * n) / denom, 6),
            memory_bytes=static.memory_bytes,  # memory not observed yet; keep static
            storage_bytes=int((static.storage_bytes * w + storage_obs * n) / denom),
            network_requests=static.network_requests,
            network_bytes=static.network_bytes,
            failure_rate=round((static.failure_rate * w + fail_obs * n) / denom, 6),
            mutating=static.mutating,
        )
        merged_profiles[key] = blended

    # Rebuild a static-shaped estimate from merged profiles so callers can
    # compare static vs learned directly.
    est = base or ResourceEstimate()
    local = ResourceEstimate()
    for key, prof in sorted(merged_profiles.items()):
        weight = cfg.mutating_retry_weight if prof.mutating else 1.0
        attempts = 1.0 + prof.failure_rate * weight
        local = local.add(ResourceEstimate(
            cpu_seconds=round(prof.cpu_seconds * attempts, 6),
            memory_bytes=prof.memory_bytes,
            storage_bytes=int(prof.storage_bytes * attempts),
            network_requests=int(prof.network_requests * attempts),
            network_bytes=int(prof.network_bytes * attempts),
        ))
    return est.add(local)


# --------------------------------------------------------------------------- #
# Difficulty assessment (feeds adaptive model selection, ADR-PENDING D5)
# --------------------------------------------------------------------------- #

_HARD_KEYWORDS = ("design", "architect", "optimize", "refactor", "prove",
                  "derive", "strategy", "evaluate", "compare", "plan a")
_EASY_KEYWORDS = ("summarize", "list", "read", "inspect", "show", "status",
                  "what is", "where is")


@dataclass(frozen=True)
class DifficultyAssessment:
    """Bounded difficulty signal in [0, 1] with auditable factors.

    Heuristic and deterministic BY DESIGN: the same goal+plan always scores
    the same, so routing decisions are reproducible and testable (ADR-008).
    """

    score: float
    factors: tuple[str, ...] = ()

    @property
    def band(self) -> str:
        if self.score < 0.34:
            return "easy"
        if self.score < 0.67:
            return "medium"
        return "hard"


def assess_difficulty(goal: str, steps: Iterable[Any],
                      config: EstimateConfig | None = None,
                      ) -> DifficultyAssessment:
    """Deterministic difficulty heuristic (see module docstring rules)."""
    norm = _normalize_steps(steps)
    factors: list[str] = []
    score = 0.15  # baseline: every plan costs something to think about

    if len(norm) > 4:
        extra = min(len(norm) - 4, 8)
        score += 0.04 * extra
        factors.append(f"step_count={len(norm)}")

    mutating = network = 0
    for s in norm:
        prof, _known = profile_for(_step_field(s, "capability"),
                                   _step_field(s, "action"))
        if prof.mutating:
            mutating += 1
        if prof.network_requests:
            network += 1
    if mutating:
        score += 0.15
        factors.append(f"mutating_steps={mutating}")
    if network:
        score += 0.10
        factors.append(f"network_steps={network}")

    text = (goal or "").lower()
    hard_hits = sum(1 for k in _HARD_KEYWORDS if k in text)
    if hard_hits:
        score += min(0.05 * hard_hits, 0.15)
        factors.append(f"hard_keywords={hard_hits}")
    easy_hits = sum(1 for k in _EASY_KEYWORDS if k in text)
    if easy_hits and not hard_hits:
        score -= 0.05
        factors.append(f"easy_keywords={easy_hits}")
    if len(goal or "") > 200:
        score += 0.05
        factors.append("long_goal")

    depth = 0
    for s in norm:
        deps = _step_field(s, "depends_on") or []
        depth = max(depth, len(deps))
    if depth >= 2:
        score += 0.05
        factors.append(f"dependency_width={depth}")

    return DifficultyAssessment(score=round(min(max(score, 0.0), 1.0), 4),
                                factors=tuple(factors))
