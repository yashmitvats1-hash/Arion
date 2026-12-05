"""Maintenance policy: the only source of repair authorization (ADR-TBD (Agent 8) D6).

The policy is **operator-supplied configuration** (constructor argument or
``ARION_MAINT_*`` environment variables).  It is deliberately NOT durable
state: nothing the maintenance subsystem observes, diagnoses, records or
proposes can widen it, and no maintenance table stores it.  A subsystem that
could persist its own permissions would be a self-escalation path.

Two independent gates must both pass before a repair may be applied:

1. the playbook's declared :class:`RepairTier` (what the repair *is*), and
2. this policy's explicit allowlist (what the operator has *authorized*).

``enabled`` defaults to ``False``: with no configuration the subsystem
observes, classifies, diagnoses and reports, and applies nothing.
"""

from __future__ import annotations

import math
import os
from dataclasses import dataclass, field, replace
from typing import Any, Mapping

from arion.maintenance.models import (
    MaintenancePolicyError,
    RepairTier,
)

ENV_ENABLED = "ARION_MAINT_ENABLED"
ENV_AUTO = "ARION_MAINT_AUTO"
ENV_CONDITIONAL = "ARION_MAINT_CONDITIONAL"
ENV_PLAYBOOK_LIMITS = "ARION_MAINT_PLAYBOOK_LIMITS"
ENV_MAX_REPAIRS_PER_WINDOW = "ARION_MAINT_MAX_REPAIRS_PER_WINDOW"
ENV_MAX_ATTEMPTS_PER_SIGNATURE = "ARION_MAINT_MAX_ATTEMPTS_PER_SIGNATURE"
ENV_MAX_REPAIRS_PER_RUN = "ARION_MAINT_MAX_REPAIRS_PER_RUN"
ENV_WINDOW_SECONDS = "ARION_MAINT_WINDOW_SECONDS"
ENV_COOLDOWN_SECONDS = "ARION_MAINT_COOLDOWN_SECONDS"
ENV_BREAKER_THRESHOLD = "ARION_MAINT_BREAKER_THRESHOLD"
ENV_REQUIRE_REHEARSAL = "ARION_MAINT_REQUIRE_REHEARSAL"
ENV_HUMAN_TTL_SECONDS = "ARION_MAINT_HUMAN_TTL_SECONDS"
ENV_SCHEDULER_EVENT_RETENTION_DAYS = "ARION_MAINT_SCHEDULER_EVENT_RETENTION_DAYS"

_TRUE = frozenset({"1", "true", "yes", "on"})
_FALSE = frozenset({"0", "false", "no", "off"})

#: Hard ceilings that a configuration may not exceed (bounded blast radius).
MAX_REPAIRS_PER_RUN_CEILING = 20
MAX_INCIDENTS_PER_RUN_CEILING = 200
MAX_WINDOW_SECONDS = 30 * 24 * 3600.0


def _require_bool(name: str, value: Any) -> bool:
    if not isinstance(value, bool):
        raise MaintenancePolicyError(f"{name} must be a bool (got {value!r})")
    return value


def _require_int(name: str, value: Any, *, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise MaintenancePolicyError(f"{name} must be an integer (got {value!r})")
    if value < minimum or value > maximum:
        raise MaintenancePolicyError(
            f"{name} must be within [{minimum}, {maximum}] (got {value})"
        )
    return value


def _require_float(name: str, value: Any, *, minimum: float, maximum: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise MaintenancePolicyError(f"{name} must be a number (got {value!r})")
    number = float(value)
    if not math.isfinite(number) or number < minimum or number > maximum:
        raise MaintenancePolicyError(
            f"{name} must be a finite number within [{minimum}, {maximum}] (got {value!r})"
        )
    return number


@dataclass(frozen=True)
class IndicatorThresholds:
    """Deterministic warn/critical thresholds for health indicators.

    Thresholds are configuration, never learned from telemetry: an indicator
    that tuned its own threshold could silently normalize a degrading system.
    """

    queue_warn_seconds: float = 300.0
    queue_critical_seconds: float = 3600.0
    stuck_task_seconds: float = 900.0
    stale_lease_grace_seconds: float = 300.0
    approval_pending_warn_seconds: float = 86400.0
    wal_warn_bytes: float = 64 * 1024 * 1024
    wal_critical_bytes: float = 512 * 1024 * 1024
    db_warn_bytes: float = 1024 * 1024 * 1024
    failure_ratio_warn: float = 0.5
    failure_burst_count: int = 10
    dead_letter_warn_count: int = 10
    delivery_backlog_warn_seconds: float = 900.0
    stale_facts_warn_count: int = 5
    learning_backlog_warn_count: int = 10
    recent_event_window: int = 200

    def __post_init__(self) -> None:
        for name in (
            "queue_warn_seconds", "queue_critical_seconds", "stuck_task_seconds",
            "stale_lease_grace_seconds", "approval_pending_warn_seconds",
            "wal_warn_bytes", "wal_critical_bytes", "db_warn_bytes",
            "delivery_backlog_warn_seconds",
        ):
            object.__setattr__(
                self, name, _require_float(f"thresholds.{name}", getattr(self, name),
                                           minimum=0.0, maximum=1e15)
            )
        object.__setattr__(
            self, "failure_ratio_warn",
            _require_float("thresholds.failure_ratio_warn", self.failure_ratio_warn,
                           minimum=0.0, maximum=1.0),
        )
        for name in ("failure_burst_count", "dead_letter_warn_count",
                     "stale_facts_warn_count", "learning_backlog_warn_count",
                     "recent_event_window"):
            object.__setattr__(
                self, name, _require_int(f"thresholds.{name}", getattr(self, name),
                                         minimum=1, maximum=100000)
            )
        if self.queue_critical_seconds < self.queue_warn_seconds:
            raise MaintenancePolicyError(
                "queue_critical_seconds must be >= queue_warn_seconds"
            )
        if self.wal_critical_bytes < self.wal_warn_bytes:
            raise MaintenancePolicyError("wal_critical_bytes must be >= wal_warn_bytes")

    def to_dict(self) -> dict[str, Any]:
        return {k: getattr(self, k) for k in sorted(self.__dataclass_fields__)}


@dataclass(frozen=True)
class PolicyDecision:
    """The policy's answer to "may this playbook be applied automatically?"."""

    allowed: bool
    tier: RepairTier
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {"allowed": self.allowed, "tier": self.tier.value, "reason": self.reason}


@dataclass(frozen=True)
class MaintenancePolicy:
    """Bounded, fail-closed authorization + budget policy for self-maintenance."""

    enabled: bool = False
    auto_playbooks: frozenset[str] = field(default_factory=frozenset)
    conditional_playbooks: frozenset[str] = field(default_factory=frozenset)
    playbook_limits: dict[str, int] = field(default_factory=dict)
    max_repairs_per_run: int = 3
    max_incidents_per_run: int = 20
    max_repairs_per_window: int = 10
    max_attempts_per_signature: int = 1
    window_seconds: float = 3600.0
    cooldown_seconds: float = 900.0
    breaker_failure_threshold: int = 2
    breaker_reset_seconds: float = 1800.0
    require_dry_run: bool = True
    require_rehearsal: bool = True
    human_authorization_ttl_seconds: float = 3600.0
    scheduler_event_retention_days: float | None = None
    learning_catchup_limit: int = 50
    dead_letter_retry_limit: int = 5
    wal_checkpoint_mode: str = "PASSIVE"
    probe_time_budget_seconds: float = 10.0
    thresholds: IndicatorThresholds = field(default_factory=IndicatorThresholds)

    def __post_init__(self) -> None:
        _require_bool("enabled", self.enabled)
        _require_bool("require_dry_run", self.require_dry_run)
        _require_bool("require_rehearsal", self.require_rehearsal)
        for name in ("auto_playbooks", "conditional_playbooks"):
            value = getattr(self, name)
            if not isinstance(value, (set, frozenset)):
                raise MaintenancePolicyError(f"{name} must be a set of playbook ids")
            for entry in value:
                if not isinstance(entry, str) or not entry.strip():
                    raise MaintenancePolicyError(f"{name} entries must be non-empty strings")
            object.__setattr__(self, name, frozenset(value))
        overlap = self.auto_playbooks & self.conditional_playbooks
        if overlap:
            raise MaintenancePolicyError(
                "a playbook may not be both auto and conditional: "
                + ", ".join(sorted(overlap))
            )
        if not isinstance(self.playbook_limits, Mapping):
            raise MaintenancePolicyError("playbook_limits must be a mapping")
        limits: dict[str, int] = {}
        for key, value in self.playbook_limits.items():
            if not isinstance(key, str) or not key.strip():
                raise MaintenancePolicyError("playbook_limits keys must be playbook ids")
            limits[key] = _require_int(f"playbook_limits[{key}]", value,
                                       minimum=1, maximum=10000)
        object.__setattr__(self, "playbook_limits", limits)

        _require_int("max_repairs_per_run", self.max_repairs_per_run,
                     minimum=1, maximum=MAX_REPAIRS_PER_RUN_CEILING)
        _require_int("max_incidents_per_run", self.max_incidents_per_run,
                     minimum=1, maximum=MAX_INCIDENTS_PER_RUN_CEILING)
        _require_int("max_repairs_per_window", self.max_repairs_per_window,
                     minimum=1, maximum=10000)
        _require_int("max_attempts_per_signature", self.max_attempts_per_signature,
                     minimum=1, maximum=100)
        _require_int("breaker_failure_threshold", self.breaker_failure_threshold,
                     minimum=1, maximum=100)
        _require_int("learning_catchup_limit", self.learning_catchup_limit,
                     minimum=1, maximum=1000)
        _require_int("dead_letter_retry_limit", self.dead_letter_retry_limit,
                     minimum=1, maximum=100)
        _require_float("window_seconds", self.window_seconds,
                       minimum=1.0, maximum=MAX_WINDOW_SECONDS)
        _require_float("cooldown_seconds", self.cooldown_seconds,
                       minimum=0.0, maximum=MAX_WINDOW_SECONDS)
        _require_float("breaker_reset_seconds", self.breaker_reset_seconds,
                       minimum=0.0, maximum=MAX_WINDOW_SECONDS)
        _require_float("human_authorization_ttl_seconds",
                       self.human_authorization_ttl_seconds,
                       minimum=1.0, maximum=MAX_WINDOW_SECONDS)
        _require_float("probe_time_budget_seconds", self.probe_time_budget_seconds,
                       minimum=0.1, maximum=600.0)
        if self.scheduler_event_retention_days is not None:
            _require_float("scheduler_event_retention_days",
                           self.scheduler_event_retention_days,
                           minimum=1.0, maximum=3650.0)
        if self.wal_checkpoint_mode not in ("PASSIVE", "TRUNCATE", "RESTART", "FULL"):
            raise MaintenancePolicyError(
                "wal_checkpoint_mode must be one of PASSIVE|TRUNCATE|RESTART|FULL"
            )
        if not isinstance(self.thresholds, IndicatorThresholds):
            raise MaintenancePolicyError("thresholds must be an IndicatorThresholds")

    # -- authorization ---------------------------------------------------- #

    def decide(self, playbook_id: str, tier: RepairTier) -> PolicyDecision:
        """Whether this policy authorizes AUTOMATIC application of a playbook.

        HUMAN tier is never answered here: it is decided by a human
        authorization record, and FORBIDDEN is never granted.
        """
        if not isinstance(playbook_id, str) or not playbook_id.strip():
            raise MaintenancePolicyError("playbook_id must be a non-empty string")
        if tier is RepairTier.FORBIDDEN:
            return PolicyDecision(False, tier, "forbidden tier: never authorized")
        if tier is RepairTier.HUMAN:
            return PolicyDecision(False, tier,
                                  "human tier: requires an explicit authorization record")
        if not self.enabled:
            return PolicyDecision(False, tier, "maintenance policy is disabled")
        if tier is RepairTier.AUTO:
            if playbook_id in self.auto_playbooks:
                return PolicyDecision(True, tier, "listed in policy.auto_playbooks")
            return PolicyDecision(False, tier,
                                  "playbook is not listed in policy.auto_playbooks")
        if tier is RepairTier.POLICY:
            if playbook_id in self.conditional_playbooks:
                return PolicyDecision(True, tier,
                                      "listed in policy.conditional_playbooks")
            return PolicyDecision(
                False, tier, "playbook is not listed in policy.conditional_playbooks"
            )
        raise MaintenancePolicyError(f"unsupported tier: {tier!r}")  # pragma: no cover

    def validate_against(self, catalog: Mapping[str, RepairTier]) -> None:
        """Fail closed when the policy names an unknown or forbidden playbook."""
        for playbook_id in sorted(self.auto_playbooks | self.conditional_playbooks):
            tier = catalog.get(playbook_id)
            if tier is None:
                raise MaintenancePolicyError(
                    f"policy names unknown playbook {playbook_id!r}"
                )
            if tier is RepairTier.FORBIDDEN:
                raise MaintenancePolicyError(
                    f"policy names forbidden playbook {playbook_id!r}"
                )
            if tier is RepairTier.HUMAN:
                raise MaintenancePolicyError(
                    f"policy lists human-tier playbook {playbook_id!r} as automatic"
                )
            if tier is RepairTier.AUTO and playbook_id not in self.auto_playbooks:
                raise MaintenancePolicyError(
                    f"auto-tier playbook {playbook_id!r} may only appear in auto_playbooks"
                )
            if tier is RepairTier.POLICY and playbook_id not in self.conditional_playbooks:
                raise MaintenancePolicyError(
                    f"policy-tier playbook {playbook_id!r} may only appear in "
                    "conditional_playbooks"
                )
        for playbook_id in sorted(self.playbook_limits):
            if playbook_id not in catalog:
                raise MaintenancePolicyError(
                    f"playbook_limits names unknown playbook {playbook_id!r}"
                )

    def limit_for(self, playbook_id: str) -> int:
        """Per-playbook attempts per window (defaults to the global window budget)."""
        return int(self.playbook_limits.get(playbook_id, self.max_repairs_per_window))

    def with_thresholds(self, thresholds: IndicatorThresholds) -> "MaintenancePolicy":
        return replace(self, thresholds=thresholds)

    def to_dict(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "auto_playbooks": sorted(self.auto_playbooks),
            "conditional_playbooks": sorted(self.conditional_playbooks),
            "playbook_limits": dict(sorted(self.playbook_limits.items())),
            "max_repairs_per_run": self.max_repairs_per_run,
            "max_incidents_per_run": self.max_incidents_per_run,
            "max_repairs_per_window": self.max_repairs_per_window,
            "max_attempts_per_signature": self.max_attempts_per_signature,
            "window_seconds": self.window_seconds,
            "cooldown_seconds": self.cooldown_seconds,
            "breaker_failure_threshold": self.breaker_failure_threshold,
            "breaker_reset_seconds": self.breaker_reset_seconds,
            "require_dry_run": self.require_dry_run,
            "require_rehearsal": self.require_rehearsal,
            "human_authorization_ttl_seconds": self.human_authorization_ttl_seconds,
            "scheduler_event_retention_days": self.scheduler_event_retention_days,
            "learning_catchup_limit": self.learning_catchup_limit,
            "dead_letter_retry_limit": self.dead_letter_retry_limit,
            "wal_checkpoint_mode": self.wal_checkpoint_mode,
            "probe_time_budget_seconds": self.probe_time_budget_seconds,
            "thresholds": self.thresholds.to_dict(),
        }


# --------------------------------------------------------------------------- #
# Environment loading (fail closed on malformed values)
# --------------------------------------------------------------------------- #


def _env_bool(env: Mapping[str, str], name: str, default: bool) -> bool:
    raw = env.get(name)
    if raw is None or raw.strip() == "":
        return default
    normalized = raw.strip().lower()
    if normalized in _TRUE:
        return True
    if normalized in _FALSE:
        return False
    raise MaintenancePolicyError(
        f"{name} must be a boolean (1/0/true/false/yes/no/on/off; got {raw!r})"
    )


def _env_int(env: Mapping[str, str], name: str, default: int) -> int:
    raw = env.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError:
        raise MaintenancePolicyError(f"{name} must be an integer (got {raw!r})") from None


def _env_float(env: Mapping[str, str], name: str, default: float | None) -> float | None:
    raw = env.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return float(raw)
    except ValueError:
        raise MaintenancePolicyError(f"{name} must be a number (got {raw!r})") from None


def _env_id_set(env: Mapping[str, str], name: str) -> frozenset[str]:
    raw = env.get(name)
    if raw is None or raw.strip() == "":
        return frozenset()
    entries = {part.strip() for part in raw.split(",") if part.strip()}
    return frozenset(entries)


def _env_limits(env: Mapping[str, str], name: str) -> dict[str, int]:
    raw = env.get(name)
    if raw is None or raw.strip() == "":
        return {}
    limits: dict[str, int] = {}
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        if "=" not in part:
            raise MaintenancePolicyError(
                f"{name} entries must look like playbook_id=limit (got {part!r})"
            )
        key, _, value = part.partition("=")
        key = key.strip()
        if not key:
            raise MaintenancePolicyError(f"{name} entries must name a playbook id")
        try:
            limits[key] = int(value)
        except ValueError:
            raise MaintenancePolicyError(
                f"{name} limit for {key!r} must be an integer (got {value!r})"
            ) from None
    return limits


def load_maintenance_policy(
    environ: Mapping[str, str] | None = None,
) -> MaintenancePolicy:
    """Build the effective policy from the ``ARION_MAINT_*`` surface.

    Defaults are observation-only: nothing is applied unless an operator both
    enables maintenance and names the playbooks it may run.
    """
    env = os.environ if environ is None else environ
    retention = _env_float(env, ENV_SCHEDULER_EVENT_RETENTION_DAYS, None)
    policy = MaintenancePolicy(
        enabled=_env_bool(env, ENV_ENABLED, False),
        auto_playbooks=_env_id_set(env, ENV_AUTO),
        conditional_playbooks=_env_id_set(env, ENV_CONDITIONAL),
        playbook_limits=_env_limits(env, ENV_PLAYBOOK_LIMITS),
        max_repairs_per_run=_env_int(env, ENV_MAX_REPAIRS_PER_RUN, 3),
        max_repairs_per_window=_env_int(env, ENV_MAX_REPAIRS_PER_WINDOW, 10),
        max_attempts_per_signature=_env_int(env, ENV_MAX_ATTEMPTS_PER_SIGNATURE, 1),
        window_seconds=_env_float(env, ENV_WINDOW_SECONDS, 3600.0) or 3600.0,
        cooldown_seconds=_env_float(env, ENV_COOLDOWN_SECONDS, 900.0) or 0.0,
        breaker_failure_threshold=_env_int(env, ENV_BREAKER_THRESHOLD, 2),
        require_rehearsal=_env_bool(env, ENV_REQUIRE_REHEARSAL, True),
        human_authorization_ttl_seconds=(
            _env_float(env, ENV_HUMAN_TTL_SECONDS, 3600.0) or 3600.0
        ),
        scheduler_event_retention_days=retention,
    )
    # Fail closed at load time: an operator cannot enable a playbook that does
    # not exist, is forbidden, or is human-tier (import is local because the
    # catalog imports this module).
    from arion.maintenance.playbooks import catalog_tiers

    policy.validate_against(catalog_tiers())
    return policy
