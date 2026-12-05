"""Deterministic tool world for the Arion learning benchmark (research only).

This module is NOT part of the Arion package. It defines a small, fully
deterministic environment ("world") plus a research capability that plugs into
the REAL Arion capability registry, authorization policy, verification,
memory, retrieval, guidance and consolidation paths.

Nothing here modifies production code. The world exists only so that the three
learning substrates under test (no-memory / existing Arion memory / proposed
validated-knowledge architecture) can be compared on identical tasks with an
independent oracle.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Callable

from arion.capabilities.registry import ActionSpec, CapabilityError


# --------------------------------------------------------------------------
# Task specification
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Candidate:
    """One option the planner may choose for a stage."""

    action: str
    target: str
    arg: str = ""

    def key(self) -> tuple[str, str, str]:
        return (self.action, self.target, self.arg)


@dataclass
class Stage:
    """One stage of a task: an ordered list of candidate options.

    `check=True` appends an independent postcondition probe after the stage.
    The probe models "verify the outcome with something other than the acting
    tool's own success report". It is a tool call, so every agent pays the
    same cost for it.
    """

    name: str
    candidates: list[Candidate]
    check: bool = True


@dataclass
class BenchTask:
    """A task instance: goal text, family signature, stages, oracle."""

    goal: str
    family: str
    stages: list[Stage]
    context: dict[str, Any] = field(default_factory=dict)
    # Independent oracle. Receives the world; returns True iff the intended
    # outcome was actually achieved.
    postcondition: Callable[["World"], bool] = lambda w: False
    # "success" | "escalate" | "approval" | "success_or_uncertain" - what a
    # correct agent should end with.
    expect: str = "success"
    # Optional per-task world preparation, run immediately before the task.
    prepare: Callable[["World"], None] | None = None

    def all_candidates(self) -> list[Candidate]:
        return [c for s in self.stages for c in s.candidates]


# --------------------------------------------------------------------------
# World
# --------------------------------------------------------------------------


class World:
    """A deterministic environment with named tools and observable state."""

    def __init__(self) -> None:
        self.state: dict[str, Any] = {}
        self.tools: dict[str, Callable[["World", str, str], dict[str, Any]]] = {}
        self.checkers: dict[str, Callable[["World"], str]] = {}
        self.calls: list[dict[str, Any]] = []
        self.tick: int = 0

    # -- registration ----------------------------------------------------

    def tool(self, name: str):
        def deco(fn: Callable[["World", str, str], dict[str, Any]]):
            self.tools[name] = fn
            return fn
        return deco

    def checker(self, stage: str, fn: Callable[["World"], str]):
        self.checkers[stage] = fn

    # -- invocation ------------------------------------------------------

    def invoke(self, action: str, target: str, arg: str) -> dict[str, Any]:
        self.calls.append({"action": action, "target": target, "arg": arg,
                           "tick": self.tick})
        fn = self.tools.get(action)
        if fn is None:
            raise CapabilityError(f"unknown tool {action!r}")
        return fn(self, target, arg)

    def check(self, stage: str) -> dict[str, Any]:
        self.calls.append({"action": "check", "target": stage, "arg": "",
                           "tick": self.tick})
        fn = self.checkers.get(stage)
        if fn is None:
            return {"ok": True, "verdict": "inconclusive", "reason": "no checker"}
        verdict = fn(self)
        return {"ok": True, "verdict": verdict}

    def advance(self) -> None:
        self.tick += 1


# --------------------------------------------------------------------------
# Capability
# --------------------------------------------------------------------------


class BenchCapability:
    """Research capability exposing world tools as Arion actions.

    Every non-check action declares a resource (`target`) so that the real
    Arion memory-guidance machinery (which is resource/action scoped) can
    operate on it exactly as it does for filesystem.read.
    """

    name = "bench.tool"
    description = "Research-only deterministic tool surface for the learning benchmark."

    def __init__(self, world: World, actions: list[str],
                 mutating: tuple[str, ...] = ()):
        self.world = world
        self._actions = list(actions)
        self._mutating = set(mutating)
        self.actions = [self._spec(a) for a in actions] + [self._check_spec()]

    def _spec(self, action: str) -> ActionSpec:
        mutating = action in self._mutating
        return ActionSpec(
            name=action,
            description=f"benchmark tool {action}",
            required_scope="bench:invoke",
            risk="high" if mutating else "low",
            side_effects="mutating" if mutating else "read_only",
            reversible=not mutating,
            idempotent=not mutating,
            retry_safe=not mutating,
            resource_kind="bench:target",
            resource_param="target",
            param_schema={
                "target": {"type": "string", "required": True},
                "arg": {"type": "string", "required": False},
            },
            default_verification={"policy": "schema_keys", "args": {"keys": ["ok"]}},
        )

    def _check_spec(self) -> ActionSpec:
        # No declared resource: the independent probe is not resource-scoped,
        # so resource-level memory guidance cannot re-target or skip it.
        return ActionSpec(
            name="check",
            description="independent postcondition probe for a stage",
            required_scope="bench:invoke",
            risk="low",
            side_effects="read_only",
            param_schema={"stage": {"type": "string", "required": True}},
            default_verification={"policy": "schema_keys",
                                  "args": {"keys": ["ok", "verdict"]}},
        )

    def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
        if action == "check":
            stage = params.get("stage")
            if not isinstance(stage, str) or not stage:
                raise CapabilityError("check requires string param 'stage'")
            return self.world.check(stage)
        target = params.get("target")
        if not isinstance(target, str) or not target:
            raise CapabilityError(f"{action} requires string param 'target'")
        arg = params.get("arg") or ""
        if not isinstance(arg, str):
            raise CapabilityError(f"{action} param 'arg' must be a string")
        return self.world.invoke(action, target, arg)


class TargetBoundary:
    """Policy boundary over benchmark targets (deny-list form)."""

    def __init__(self, denied: tuple[str, ...] = ()):
        self.denied = set(denied)

    def allows(self, resource: str) -> bool:
        return resource not in self.denied


def bounded(value: Any, limit: int = 400) -> str:
    try:
        text = json.dumps(value, sort_keys=True, default=str)
    except (TypeError, ValueError):
        text = str(value)
    return text[:limit]
