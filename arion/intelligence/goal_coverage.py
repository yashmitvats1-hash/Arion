"""Goal/plan coverage: does a proposed plan actually implement the goal?

Issue #22 F02.  A model-proposed plan used to be checked only for STRUCTURAL
validity (schema, capability/action exist, params match, resources present,
dependencies ordered).  Nothing asked whether the plan implements the goal,
so a model that answered "rename source.txt to target.txt" with
``filesystem.read(source.txt)`` produced a plan that validated, executed and
COMPLETED the goal with the rename never performed.

This module adds the missing goal-level semantic check as a set of
NECESSARY conditions, evaluated against the LIVE registry (never against
model-supplied text):

1. Mutation coverage - a goal that requests a mutation (rename, delete,
   write, ...) must be served by a plan with at least one step whose
   ActionSpec is mutating (``side_effects`` in ``mutating``/``irreversible``).
2. Dedicated-action coverage - an effect that no generic write can emulate
   (rename/move, delete, mkdir, chmod, chown, symlink) must be served by a
   step whose registered action/capability name belongs to that family.  A
   "rename" implemented as read+write is a copy; a "delete" implemented as an
   empty write is not a delete.
3. External-effect coverage - an effect that necessarily leaves the process
   (send, publish, pay, push, install, ...) must be served by a plan with at
   least one step that is not declared ``none``/``read_only``.

What this does NOT decide (documented residual): sufficiency.  A plan that
mutates the WRONG thing, or that mutates for an inspection-only goal, still
passes - authorization, the mutation locks and the durability machinery still
govern what is actually executed.  These checks stop a plan that performs no
effect at all from being reported as the goal's implementation.
"""

from __future__ import annotations

import re
from typing import Iterable

from arion.capabilities.registry import ActionSpec, CapabilityRegistry, is_mutating
from arion.intelligence.errors import PlanCapabilityValidationError
from arion.intelligence.planner import requested_effects
from arion.state.models import PlanStep

# Effects that request a change to a resource the registry models as a
# mutation.  A plan made only of read-only steps cannot implement them.
MUTATION_EFFECTS = frozenset({
    "rename", "move", "mv", "delete", "remove", "rm", "copy", "cp", "duplicate",
    "create", "write", "append", "edit", "modify", "replace", "overwrite",
    "truncate", "touch", "mkdir", "chmod", "chown", "symlink", "link",
    "insert", "update", "change",
})

# Effects no generic write can emulate: the plan must use a like-named
# registered action (or capability).  Stems are matched as substrings of the
# name tokens, so "mover"/"renamer"/"unlinker" are recognised.
DEDICATED_ACTION_FAMILIES: dict[str, frozenset[str]] = {
    "rename": frozenset({"rename", "move", "mv", "relocate"}),
    "move": frozenset({"move", "mv", "rename", "relocate"}),
    "delete": frozenset({"delete", "remove", "rm", "unlink", "purge", "destroy", "erase", "trash"}),
    "remove": frozenset({"remove", "delete", "rm", "unlink", "purge", "destroy", "erase", "trash"}),
    "mkdir": frozenset({"mkdir", "makedir", "createdir", "createdirectory"}),
    "chmod": frozenset({"chmod", "setmode", "permissions"}),
    "chown": frozenset({"chown", "setowner"}),
    "symlink": frozenset({"symlink", "link"}),
    "link": frozenset({"link", "symlink", "hardlink"}),
    "run": frozenset({"run", "exec", "execute", "invoke", "trigger", "call", "start", "launch", "spawn", "shell", "command", "cmd"}),
    "execute": frozenset({"execute", "exec", "run", "invoke", "trigger", "call", "start", "launch", "spawn", "shell", "command", "cmd"}),
    "exec": frozenset({"exec", "execute", "run", "invoke", "trigger", "call", "start", "launch", "spawn", "shell", "command", "cmd"}),
    "invoke": frozenset({"invoke", "call", "run", "exec", "execute", "trigger", "start", "launch", "spawn"}),
    "trigger": frozenset({"trigger", "invoke", "call", "run", "exec", "execute", "start", "launch", "spawn", "fire"}),
}

# Effects that necessarily leave the process: a plan whose steps are all
# declared ``none``/``read_only`` cannot implement them.
EXTERNAL_EFFECTS = frozenset({
    "send", "email", "post", "put", "patch", "upload", "publish", "deploy",
    "install", "purchase", "pay", "transfer", "schedule", "cancel", "approve",
    "reject", "merge", "push", "rebase", "checkout", "revert", "restore",
    "import", "export", "sync", "migrate",
})

_COVERED_EFFECTS = MUTATION_EFFECTS | EXTERNAL_EFFECTS | frozenset(DEDICATED_ACTION_FAMILIES)

_NAME_SPLIT = re.compile(r"[^a-z0-9]+")


def _name_tokens(*names: str) -> list[str]:
    tokens: list[str] = []
    for name in names:
        for token in _NAME_SPLIT.split((name or "").lower()):
            if token:
                tokens.append(token)
    return tokens


def _family_match(capability: str, spec: ActionSpec, stems: Iterable[str]) -> bool:
    """True when the registered capability/action name carries a family stem."""
    tokens = _name_tokens(capability, spec.name)
    return any(stem in token for token in tokens for stem in stems)


def check_goal_coverage(
    goal_description: str,
    steps: list[PlanStep],
    registry: CapabilityRegistry,
) -> None:
    """Raise PlanCapabilityValidationError when ``steps`` cannot implement the goal.

    ``steps`` must already have passed PlanValidator (every step resolves to a
    live ActionSpec).  A goal with no covered effect request is always
    accepted - this module only refuses plans that perform no effect for a
    goal that asks for one.
    """
    effects = requested_effects(goal_description, _COVERED_EFFECTS)
    if not effects:
        return
    resolved: list[tuple[str, ActionSpec]] = []
    for step in steps:
        spec = registry.action_spec(step.capability, step.action)
        if spec is not None:
            resolved.append((step.capability, spec))
    if not resolved:
        raise PlanCapabilityValidationError(
            f"goal {goal_description!r} requests {sorted(set(effects))} but the plan "
            "resolves to no registered action"
        )
    specs = [spec for _, spec in resolved]
    summary = ", ".join(f"{cap}.{spec.name}({spec.side_effects})" for cap, spec in resolved)

    mutations = [e for e in effects if e in MUTATION_EFFECTS]
    if mutations and not any(is_mutating(spec) for spec in specs):
        raise PlanCapabilityValidationError(
            f"goal {goal_description!r} requests the {mutations[0]!r} effect but no step "
            f"performs a mutating action (plan: {summary}); a plan that only reads cannot "
            "implement the goal"
        )

    for effect in effects:
        stems = DEDICATED_ACTION_FAMILIES.get(effect)
        if stems is None:
            continue
        if not any(_family_match(cap, spec, stems) for cap, spec in resolved):
            raise PlanCapabilityValidationError(
                f"goal {goal_description!r} requests the {effect!r} effect but no step uses a "
                f"registered action that can perform it (expected an action named like "
                f"{sorted(stems)}; plan: {summary})"
            )

    externals = [e for e in effects if e in EXTERNAL_EFFECTS]
    if externals and not any(spec.side_effects not in ("none", "read_only") for spec in specs):
        raise PlanCapabilityValidationError(
            f"goal {goal_description!r} requests the {externals[0]!r} effect but every step is "
            f"declared read-only (plan: {summary}); a plan with no external effect cannot "
            "implement the goal"
        )
