"""Domain models: goals, tasks, plans, steps, checkpoints.

These are pure data structures shared across the state, orchestration and
observability layers. No I/O and no business logic live here - serialization
helpers exist so any storage backend can persist a faithful snapshot.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


class TaskStatus(str, Enum):
    CREATED = "created"
    PLANNING = "planning"
    PLANNED = "planned"
    RUNNING = "running"
    AWAITING_APPROVAL = "awaiting_approval"
    COMPLETED = "completed"
    FAILED = "failed"


TASK_TERMINAL_STATUSES = frozenset({TaskStatus.COMPLETED, TaskStatus.FAILED})

# Persisted task lifecycle edges.  CREATED remains intentionally permissive:
# hand-built/stored plans may first become durable at PLANNED, RUNNING,
# AWAITING_APPROVAL, or a terminal validation outcome.  Once execution begins,
# earlier planning states cannot be restored.  Same-state writes persist step
# and coordination progress; terminal rows are separately immutable.
TASK_TRANSITIONS: dict[TaskStatus, frozenset[TaskStatus]] = {
    TaskStatus.CREATED: frozenset(TaskStatus),
    TaskStatus.PLANNING: frozenset({
        TaskStatus.PLANNING,
        TaskStatus.PLANNED,
        TaskStatus.RUNNING,
        TaskStatus.AWAITING_APPROVAL,
        TaskStatus.COMPLETED,
        TaskStatus.FAILED,
    }),
    TaskStatus.PLANNED: frozenset({
        TaskStatus.PLANNED,
        TaskStatus.RUNNING,
        TaskStatus.AWAITING_APPROVAL,
        TaskStatus.COMPLETED,
        TaskStatus.FAILED,
    }),
    TaskStatus.RUNNING: frozenset({
        TaskStatus.RUNNING,
        TaskStatus.AWAITING_APPROVAL,
        TaskStatus.COMPLETED,
        TaskStatus.FAILED,
    }),
    TaskStatus.AWAITING_APPROVAL: frozenset({
        TaskStatus.AWAITING_APPROVAL,
        TaskStatus.RUNNING,
        TaskStatus.FAILED,
    }),
    TaskStatus.COMPLETED: frozenset(),
    TaskStatus.FAILED: frozenset(),
}


class TaskStateError(RuntimeError):
    """A task snapshot lost its revision race or attempted resurrection."""


class StepStatus(str, Enum):
    """Canonical per-step outcome (Round 2.2).

    A step's outcome is derived from EVIDENCE about the world, never from a
    summary, a non-empty result or a "handled" flag:

      SUCCEEDED     executed, and an authoritative verification established
                    the requested outcome
      SKIPPED       deliberately not executed by an explicit decision (plan,
                    operator, memory guidance) - never success
      DENIED        authorization refused (policy boundary, risk, human) - a
                    decision, not an error
      FAILED        executed and the capability raised / returned an error, or
                    verification contradicted the intended outcome
      UNVERIFIABLE  executed, but nothing authoritative established the
                    requested outcome (no declared evidence)
      IN_DOUBT      a non-retry-safe mutation was attempted and its outcome is
                    not durably established - never repeated automatically
      NOT_RUN       never dispatched (blocked by an unsatisfied prerequisite,
                    or the task stopped before it)
    """

    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    SKIPPED = "skipped"  # deliberately not executed (e.g. memory-driven guidance)
    DENIED = "denied"
    UNVERIFIABLE = "unverifiable"
    IN_DOUBT = "in_doubt"
    NOT_RUN = "not_run"


class StepOutcome(str, Enum):
    """What actually became of one step attempt (canonical outcome truth).

    ``StepStatus`` is the persisted lifecycle label; this is the canonical,
    evidence-derived classification consumers use to decide what was
    accomplished, what was verified and what may be learned. A step is
    SUCCEEDED only when it executed AND an authoritative verification
    established the requested outcome on the current attempt.

    NOT_RUN       execution never started (pending, refused before invocation,
                  interrupted, lock never acquired)
    SKIPPED       deliberately not executed (guidance), with provenance
    DENIED        a genuine authorization decision refused it (policy/approval)
    FAILED        the capability was invoked and raised, or verification
                  contradicted the requested outcome
    UNVERIFIABLE  the capability returned but nothing authoritative established
                  the outcome (absent/unknown policy, shape-only evidence for
                  an effect nobody declared trusted)
    IN_DOUBT      a mutation was attempted and its outcome is unknown; never
                  automatically repeated
    SUCCEEDED     executed, and authoritative verification passed
    """

    NOT_RUN = "not_run"
    SKIPPED = "skipped"
    DENIED = "denied"
    FAILED = "failed"
    UNVERIFIABLE = "unverifiable"
    IN_DOUBT = "in_doubt"
    SUCCEEDED = "succeeded"


STEP_OUTCOMES: tuple[str, ...] = tuple(o.value for o in StepOutcome)


class Achievement(str, Enum):
    """Task-level verdict derived from the outcomes of the REQUIRED steps."""

    ACHIEVED = "achieved"            # every required step SUCCEEDED
    PARTIAL = "partial"              # some required work succeeded, some did not
    NOT_ACHIEVED = "not_achieved"    # no required work succeeded
    UNVERIFIED = "unverified"        # required work ran but was not established
    IN_DOUBT = "in_doubt"            # a required mutation's outcome is unknown


# A step that will not change state again on its own.
STEP_TERMINAL_STATUSES = frozenset({
    StepStatus.SUCCEEDED,
    StepStatus.FAILED,
    StepStatus.SKIPPED,
    StepStatus.DENIED,
    StepStatus.UNVERIFIABLE,
    StepStatus.IN_DOUBT,
    StepStatus.NOT_RUN,
})

# Terminal outcomes that are NOT success. A required step in any of these
# states means the task did not achieve its plan.
STEP_UNACHIEVED_STATUSES = STEP_TERMINAL_STATUSES - {StepStatus.SUCCEEDED}


def task_required_steps(task: "Task") -> list["PlanStep"]:
    """Every step of the plan that is not explicitly marked optional."""
    return [s for s in task.steps if not getattr(s, "optional", False)]


def task_unachieved_steps(task: "Task") -> list["PlanStep"]:
    """REQUIRED steps whose outcome is not SUCCEEDED."""
    return [s for s in task_required_steps(task)
            if s.status != StepStatus.SUCCEEDED]


def step_verification_named(step: "PlanStep") -> bool:
    """Whether the step records the verification policy that established it.

    A SUCCEEDED status with no verification policy is a claim with no
    evidence: the executor's own report is never verification (T2/T3). The
    engine never produces this shape, but a hand-built or legacy task can,
    and it must not be able to mint an achieved task or a success episode.
    """
    verification = getattr(step, "verification", None)
    return verification is not None and bool(getattr(verification, "policy", None))


def task_achieved(task: "Task") -> bool:
    """Canonical completion predicate (P0, P1 and P2).

    P0  the plan declares at least one REQUIRED step. A plan with no required
        work (empty, or every step marked optional) cannot be "achieved" by
        vacuous truth: "no pending steps" is not success.
    P1  every REQUIRED step is SUCCEEDED and names the verification policy
        that established it
    P2  no step is IN_DOUBT (an unsettled non-retry-safe mutation)

    A task that fails P0, P1 or P2 did not achieve its plan, whatever its
    status flag says. The engine and the memory layer share this one
    definition.
    """
    if any(s.status == StepStatus.IN_DOUBT for s in task.steps):
        return False
    required = task_required_steps(task)
    if not required:
        return False
    return all(s.status == StepStatus.SUCCEEDED and step_verification_named(s)
               for s in required)


@dataclass
class VerificationPolicy:
    """How the orchestrator decides a step's observation is acceptable."""

    policy: str  # non_empty | schema_keys | write_verified | append_verified | http_status_ok
    args: dict[str, Any] = field(default_factory=dict)


@dataclass
class PlanStep:
    index: int
    intent: str
    capability: str  # registered capability name, e.g. "filesystem.read"
    action: str      # capability action, e.g. "read"
    scope: str       # permission scope required, e.g. "filesystem:read"
    params: dict[str, Any] = field(default_factory=dict)
    verification: VerificationPolicy = field(default_factory=lambda: VerificationPolicy("non_empty"))
    status: StepStatus = StepStatus.PENDING
    attempts: int = 0
    max_attempts: int = 2
    result: dict[str, Any] | None = None
    error: str | None = None
    depends_on: list[int] = field(default_factory=list)  # indices of prerequisite steps
    guidance: list[dict[str, Any]] = field(default_factory=list)  # memory-driven transformation provenance (informational)
    skipped_reason: str | None = None  # why this step was deliberately skipped (guidance)
    # Every step is REQUIRED unless the plan explicitly marks it optional. A
    # required step that is not SUCCEEDED blocks task completion; an optional
    # step never blocks it and is never promoted to positive knowledge.
    optional: bool = False
    # ADR-060 D5: True when this step was rehydrated from a stored plan that
    # carried NO verification at all, as opposed to one that explicitly asked
    # for `non_empty`. The two are indistinguishable once the historical
    # default has been applied, but they must NOT be treated alike for a
    # MUTATING action: an absent policy fails closed, an explicit known policy
    # is honoured. Deliberately NOT serialized by `to_dict` - it is a property
    # of one rehydration, not of the plan, so no schema change is implied.
    verification_absent: bool = False
    # Canonical outcome truth (port of the reference contract).
    #
    # required: the plan author's EXPLICIT declaration. True (the default)
    #   means the requested outcome depends on this step; only then does a
    #   non-SUCCEEDED outcome prevent the task from being completed. False
    #   means "explicitly optional": the task may still be achieved without
    #   it, but the step must be reported as not done. `optional` above is the
    #   compatibility spelling of the same fact and is honoured at the
    #   boundary (`step_is_required`).
    # outcome: the canonical StepOutcome, written by the engine when the step
    #   reaches a terminal state. Absent on rows written before this contract;
    #   `arion.state.outcomes.step_outcome` derives it from durable evidence.
    required: bool = True
    outcome: str | None = None

    def to_dict(self) -> dict[str, Any]:
        d = {
            "index": self.index,
            "intent": self.intent,
            "capability": self.capability,
            "action": self.action,
            "scope": self.scope,
            "params": self.params,
            # A step that declared NO evidence stays "absent" across a
            # save/load roundtrip. Writing the historical `non_empty`
            # fallback here would silently promote "nothing was declared"
            # into "non_empty was requested" - the exact confusion this flag
            # exists to prevent (canonical outcome contract T3).
            "verification": (
                None if self.verification_absent
                else {"policy": self.verification.policy, "args": self.verification.args}
            ),
            "status": self.status.value,
            "attempts": self.attempts,
            "max_attempts": self.max_attempts,
            "result": self.result,
            "error": self.error,
        }
        if self.depends_on:
            d["depends_on"] = self.depends_on
        if self.guidance:
            d["guidance"] = self.guidance
        if self.skipped_reason:
            d["skipped_reason"] = self.skipped_reason
        if self.optional:
            d["optional"] = True
        if self.required is False:
            d["required"] = False
        if self.outcome:
            d["outcome"] = self.outcome
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "PlanStep":
        v = d.get("verification", {}) or {}
        return cls(
            index=d["index"],
            intent=d.get("intent", ""),
            capability=d["capability"],
            action=d["action"],
            scope=d.get("scope", ""),
            params=d.get("params", {}) or {},
            # The historical `non_empty` fallback is retained for READ-ONLY
            # rehydration (ADR-060 §3 established no Arion-written plan
            # actually omits verification, so it is defensive). Whether it was
            # absent is recorded so a MUTATING step can fail closed instead of
            # silently inheriting shape-only verification.
            verification=VerificationPolicy(policy=v.get("policy", "non_empty"), args=v.get("args", {}) or {}),
            verification_absent=not isinstance(v.get("policy"), str) or not v.get("policy"),
            status=StepStatus(d.get("status", StepStatus.PENDING.value)),
            attempts=d.get("attempts", 0),
            max_attempts=d.get("max_attempts", 2),
            result=d.get("result"),
            error=d.get("error"),
            depends_on=list(d.get("depends_on", []) or []),
            guidance=list(d.get("guidance", []) or []),
            skipped_reason=d.get("skipped_reason"),
            optional=bool(d.get("optional", False)),
            # Fail closed: anything that is not an explicit boolean is
            # REQUIRED, and an unknown outcome label is dropped (derived).
            required=(d.get("required", True) if isinstance(d.get("required", True), bool) else True),
            outcome=(d.get("outcome") if d.get("outcome") in STEP_OUTCOMES else None),
        )


@dataclass
class Task:
    id: str
    goal_id: str
    description: str
    status: TaskStatus = TaskStatus.CREATED
    steps: list[PlanStep] = field(default_factory=list)
    current_step: int = 0
    error: str | None = None
    plan_version: int | None = None  # goal plan version this task implements (ADR-016)
    revision: int = 0  # durable CAS token; incremented on every committed task write
    approvals: list[dict[str, Any]] = field(default_factory=list)  # approval records per step (ADR-017)
    lock_wait: dict[str, Any] | None = None  # ADR-022: durable lock-contention wait metadata
                                              # {resource_kind, resource, deadline, attempts,
                                              #  next_retry}; coordination-only, never authorization
    created_at: str = field(default_factory=utcnow)
    updated_at: str = field(default_factory=utcnow)
    completed_at: str | None = None

    @property
    def active_step(self) -> PlanStep | None:
        if 0 <= self.current_step < len(self.steps):
            return self.steps[self.current_step]
        return None

    def to_dict(self) -> dict[str, Any]:
        d = {
            "id": self.id,
            "goal_id": self.goal_id,
            "description": self.description,
            "status": self.status.value,
            "steps": [s.to_dict() for s in self.steps],
            "current_step": self.current_step,
            "error": self.error,
            "revision": self.revision,
            "approvals": self.approvals,
            "lock_wait": self.lock_wait,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "completed_at": self.completed_at,
        }
        if self.plan_version is not None:
            d["plan_version"] = self.plan_version
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Task":
        return cls(
            id=d["id"],
            goal_id=d["goal_id"],
            description=d["description"],
            status=TaskStatus(d.get("status", TaskStatus.CREATED.value)),
            steps=[PlanStep.from_dict(s) for s in d.get("steps", [])],
            current_step=d.get("current_step", 0),
            error=d.get("error"),
            plan_version=d.get("plan_version"),
            revision=int(d.get("revision", 0)),
            approvals=list(d.get("approvals", []) or []),
            lock_wait=dict(d["lock_wait"]) if d.get("lock_wait") else None,
            created_at=d.get("created_at", utcnow()),
            updated_at=d.get("updated_at", utcnow()),
            completed_at=d.get("completed_at"),
        )


class GoalStatus(str, Enum):
    """Explicit goal lifecycle states (ADR-016).

    Transitions are validated by GoalManager; invalid transitions fail closed.
    Terminal states: COMPLETED, FAILED, CANCELLED.
    """

    ACTIVE = "active"
    PAUSED = "paused"
    BLOCKED = "blocked"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


# Allowed goal state transitions (src -> set of allowed destinations).
GOAL_TRANSITIONS: dict[str, set[str]] = {
    GoalStatus.ACTIVE.value: {GoalStatus.PAUSED.value, GoalStatus.BLOCKED.value,
                              GoalStatus.COMPLETED.value, GoalStatus.FAILED.value,
                              GoalStatus.CANCELLED.value},
    GoalStatus.PAUSED.value: {GoalStatus.ACTIVE.value, GoalStatus.CANCELLED.value},
    GoalStatus.BLOCKED.value: {GoalStatus.ACTIVE.value, GoalStatus.FAILED.value,
                               GoalStatus.CANCELLED.value},
    GoalStatus.COMPLETED.value: set(),
    GoalStatus.FAILED.value: {GoalStatus.ACTIVE.value, GoalStatus.CANCELLED.value},
    GoalStatus.CANCELLED.value: set(),
}


class GoalStateError(ValueError):
    """Raised on invalid goal state transitions (fail closed)."""


@dataclass
class Goal:
    """A persistent, versioned, long-horizon goal (ADR-016).

    Backward compatible: `status` accepts a plain string ("active") and old
    persisted rows parse into GoalStatus.
    """

    id: str
    description: str
    source: str = "cli"
    status: GoalStatus | str = GoalStatus.ACTIVE
    version: int = 1                      # CAS token; increments on every committed goal-row write
    strategy: str | None = None           # current strategy name
    blockers: list[dict[str, Any]] = field(default_factory=list)  # structured blocker records
    progress_metadata: dict[str, Any] = field(default_factory=dict)  # last evaluation summary
    last_evaluated_at: str | None = None
    last_replan_reason: str | None = None
    created_at: str = field(default_factory=utcnow)
    updated_at: str = field(default_factory=utcnow)

    def __post_init__(self) -> None:
        if isinstance(self.status, str):
            self.status = GoalStatus(self.status)

    @property
    def status_value(self) -> str:
        return self.status.value

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "description": self.description,
            "source": self.source,
            "status": self.status.value,
            "version": self.version,
            "strategy": self.strategy,
            "blockers": self.blockers,
            "progress_metadata": self.progress_metadata,
            "last_evaluated_at": self.last_evaluated_at,
            "last_replan_reason": self.last_replan_reason,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Goal":
        return cls(
            id=d["id"],
            description=d["description"],
            source=d.get("source", "cli"),
            status=d.get("status", "active"),
            version=int(d.get("version", 1)),
            strategy=d.get("strategy"),
            blockers=list(d.get("blockers", []) or []),
            progress_metadata=dict(d.get("progress_metadata", {}) or {}),
            last_evaluated_at=d.get("last_evaluated_at"),
            last_replan_reason=d.get("last_replan_reason"),
            created_at=d.get("created_at", utcnow()),
            updated_at=d.get("updated_at", utcnow()),
        )


@dataclass
class Checkpoint:
    task_id: str
    status: str
    step_index: int
    snapshot: dict[str, Any]
    reason: str
    id: str = field(default_factory=lambda: new_id("ckpt"))
    created_at: str = field(default_factory=utcnow)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "task_id": self.task_id,
            "status": self.status,
            "step_index": self.step_index,
            "snapshot": self.snapshot,
            "reason": self.reason,
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Checkpoint":
        snapshot = d["snapshot"]
        if isinstance(snapshot, str):  # stored as JSON text by the storage backend
            import json

            snapshot = json.loads(snapshot)
        return cls(
            id=d.get("id", new_id("ckpt")),
            task_id=d["task_id"],
            status=d["status"],
            step_index=d["step_index"],
            snapshot=snapshot,
            reason=d.get("reason", ""),
            created_at=d.get("created_at", utcnow()),
        )
