"""Durable verified-effect receipts (Issue #79 P0-1 / Round 6).

Defect family: a completed, verified, externally observable mutation is
replayed after a later failure/denial/expiry and a restart/replan.  The trigger
is always the same: the replanned task is a NEW row whose steps start PENDING,
the deterministic planner reproduces the earlier plan, and nothing in the
engine remembers that step 0's effect already reached the world.  The external
counter goes 1 -> 2 while the task honestly reports success.

The receipt model here is deliberately narrow:

* A receipt exists only for a step that is DURABLY recorded as
  ``SUCCEEDED`` with an explicit verification policy, a non-error dict
  result, and a cached outcome that does not contradict success.  That is
  proof that the effect happened - NOT a retry/idempotency declaration.
  ``retry_safe``/``idempotent`` say "it is safe to repeat"; a receipt says
  "it already happened".  They are never conflated.
* The identity is the exact effect: capability + action + canonical params
  (sorted JSON, ``default=str``).  Similar text, a shared path prefix or the
  same capability is NOT a match.  Two different contents appended to the
  same file are two different effects.
* A receipt is only usable inside the SAME goal lineage, only for a task
  whose plan version is strictly NEWER than the plan version that produced
  the receipt (a replan descendant), and only ONCE: plan order consumes
  receipts one-to-one, so a plan that legitimately contains the same effect
  twice still dispatches the second occurrence.
* Admission re-runs the NEW step's verification policy against the recorded
  observation.  If the new contract is not satisfied the step is fenced as
  IN_DOUBT - the effect is known to exist, so re-dispatching it would be the
  very defect being fixed.

This module is pure: it reads durable task rows and produces receipts.  The
engine decides whether to adopt one (``ArionEngine._preserve_completed_effects``)
and emits the durable ``effect.preserved`` audit event.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any, Iterable

from arion.state.models import PlanStep, StepStatus

#: Verification policies that establish an EFFECT (the world changed), as
#: opposed to the shape of an observation.  Only these can prove that a
#: mutation reached the world; a `non_empty`/`schema_keys` pass on a mutation
#: says nothing about the side effect (ADR-060 D5 / ADR-019 / ADR-020).
_EFFECT_POLICIES = frozenset({"write_verified", "append_verified"})
_SHAPE_OR_OUTCOME_POLICIES = frozenset({"non_empty", "schema_keys", "http_status_ok"})


def effect_identity(capability: str, action: str, params: dict[str, Any] | None) -> str:
    """Stable identity of one externally observable effect.

    Canonical JSON over (capability, action, params).  Parameter key order is
    irrelevant; any value difference (target path, content, overwrite flag,
    url, ...) produces a different identity.
    """
    material = json.dumps(
        {
            "capability": capability,
            "action": action,
            "params": params or {},
        },
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(material.encode("utf-8", errors="replace")).hexdigest()


@dataclass(frozen=True)
class EffectReceipt:
    """Durable proof that one effect already reached the world."""

    identity: str
    task_id: str
    step_index: int
    plan_version: int
    capability: str
    action: str
    result: dict[str, Any]
    created_at: str

    def provenance(self) -> dict[str, Any]:
        """Bounded audit metadata - identifiers and the identity only."""
        return {
            "identity": self.identity,
            "source_task_id": self.task_id,
            "source_step_index": self.step_index,
            "source_plan_version": self.plan_version,
        }


def step_established_effect(
    step: PlanStep, *, mutating: bool | None = None
) -> bool:
    """True when this durable step record proves a verified effect happened.

    Fail closed: a missing/absent verification policy, an error, a non-dict
    observation, a non-success status or a cached outcome that contradicts
    success all disqualify the step.

    ``mutating`` (from the action spec) tightens the rule: a MUTATION is only
    proven by an effect postcondition (``write_verified``/``append_verified``).
    A shape-only pass (``non_empty``/``schema_keys``) on a mutation does not
    say the side effect happened, so it can never suppress a dispatch.
    """
    if getattr(step, "status", None) != StepStatus.SUCCEEDED:
        return False
    if getattr(step, "verification_absent", False):
        return False
    verification = getattr(step, "verification", None)
    if verification is None or not getattr(verification, "policy", None):
        return False
    if getattr(step, "error", None):
        return False
    outcome = getattr(step, "outcome", None)
    if isinstance(outcome, str) and outcome and outcome != "succeeded":
        return False
    if not isinstance(getattr(step, "result", None), dict) or not step.result:
        return False
    policy = verification.policy
    if mutating is True:
        if policy not in _EFFECT_POLICIES:
            return False
    elif policy not in (_EFFECT_POLICIES | _SHAPE_OR_OUTCOME_POLICIES):
        return False
    return True


def effect_receipts_from_tasks(
    tasks: Iterable[Any],
    *,
    newer_than_plan_version: int | None,
    exclude_task_id: str | None = None,
    spec_resolver: Any | None = None,
) -> dict[str, list[EffectReceipt]]:
    """Collect adoptable receipts from earlier tasks of one goal lineage.

    ``newer_than_plan_version`` is the plan version of the task about to run:
    only receipts produced by a STRICTLY older plan version are returned, so a
    resume of the same plan never adopts its own work and a plan without a
    version never participates.  Receipts are grouped by identity and ordered
    by (task created_at, task id, step index) so consumption is deterministic.
    """
    if newer_than_plan_version is None:
        return {}
    ordered = sorted(
        (t for t in tasks if getattr(t, "id", None) != exclude_task_id),
        key=lambda t: (getattr(t, "created_at", "") or "", getattr(t, "id", "") or ""),
    )
    receipts: dict[str, list[EffectReceipt]] = {}
    for task in ordered:
        source_version = getattr(task, "plan_version", None)
        if not isinstance(source_version, int):
            continue
        if source_version >= newer_than_plan_version:
            continue
        for step in getattr(task, "steps", []) or []:
            mutating: bool | None = None
            if spec_resolver is not None:
                try:
                    spec = spec_resolver(step.capability, step.action)
                except Exception:
                    spec = None
                if spec is not None:
                    from arion.capabilities.registry import is_mutating

                    mutating = bool(is_mutating(spec))
            if not step_established_effect(step, mutating=mutating):
                continue
            identity = effect_identity(step.capability, step.action, step.params)
            receipts.setdefault(identity, []).append(
                EffectReceipt(
                    identity=identity,
                    task_id=task.id,
                    step_index=int(getattr(step, "index", 0)),
                    plan_version=source_version,
                    capability=step.capability,
                    action=step.action,
                    result=dict(step.result),
                    created_at=getattr(task, "created_at", "") or "",
                )
            )
    return receipts
