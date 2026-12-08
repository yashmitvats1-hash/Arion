"""Agent 10 red-team probe — declared vs defaulted retry safety (read-only).

Target SHA: 77dad38ed05e4992a471f86c205a626e96ab81a0 (``main``).
No production module is modified. The probe builds a disposable engine with
``arion.bootstrap.build_engine`` and registers a SYNTHETIC mutating capability
that raises ``CapabilityError`` on its first invocation only, then succeeds.

Question: on this SHA, does a mutating capability that *omits*
``retry_safe``/``idempotent`` in its ActionSpec receive an automatic mid-run
retry (a second external invocation) and skip the durable recovery fence?

Three arms:
  A. retry_safe/idempotent OMITTED            (dataclass defaults)
  B. retry_safe=False, idempotent=False       (explicitly declared unsafe)
  C. retry_safe=True,  idempotent=True        (explicitly declared safe)

Arm B is the positive control for "declared unsafe must not retry"; Arm C is the
positive control for "declared safe may retry". Arm A is the probe: if it
behaves like C rather than B, then omission is silently treated as a safe
retry declaration.

Run: PYTHONPATH=. python probe_retry_declaration_default.py
Prints one JSON object per arm plus one metadata object.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from types import SimpleNamespace

from arion.bootstrap import build_engine
from arion.capabilities.registry import ActionSpec, CapabilityError
from arion.intelligence.router import DeterministicRouter
from arion.orchestration.authz import ResourcePolicy
from arion.state.models import PlanStep, VerificationPolicy

OFFLINE_MODEL_CONFIG = SimpleNamespace(
    enabled=False, fallback_enabled=False, reflection_enabled=False
)


class CountingMutation:
    """Synthetic mutating capability. Fails on call 1, succeeds afterwards."""

    name = "probe.mutate"
    description = "Red-team probe capability: one external side effect per call."

    def __init__(self, *, retry_safe, idempotent, calls: list[int]):
        kwargs: dict[str, object] = {
            "side_effects": "mutating",
            "reversible": False,
        }
        if retry_safe is not None:
            kwargs["retry_safe"] = retry_safe
        if idempotent is not None:
            kwargs["idempotent"] = idempotent
        spec = ActionSpec(
            name="apply",
            description="Apply one side effect (probe).",
            required_scope="probe:mutate",
            risk="low",
            param_schema={},
            default_verification={"policy": "schema_keys", "args": {"keys": ["effect"]}},
            **kwargs,
        )
        self.actions = [spec]
        self.spec = spec
        self.calls = calls

    def execute(self, action: str, params: dict) -> dict:
        self.calls.append(1)
        if len(self.calls) == 1:
            raise CapabilityError("synthetic transport failure after dispatch")
        return {"effect": "applied", "invocations": len(self.calls)}


class FixedPlanner:
    """Deterministic, model-free proposer used only by this probe."""

    last_source = "deterministic"

    def __init__(self, steps: list[PlanStep], required: set[str]):
        self._steps = steps
        self._required = set(required)
        self.last_transformation = None

    def plan(self, goal_description, task_id, registry, context=None):
        import copy

        return copy.deepcopy(self._steps)

    def required_capabilities(self, goal_description):
        return set(self._required)


def _policy():
    return ResourcePolicy(
        allowed_scopes={"probe:mutate"},
        risk_deny=set(),
        risk_approve=set(),
        boundaries={},
    )


def _step():
    return PlanStep(
        index=0,
        intent="apply one side effect",
        capability="probe.mutate",
        action="apply",
        scope="probe:mutate",
        params={"target": "synthetic-resource"},
        verification=VerificationPolicy("schema_keys", {"keys": ["effect"]}),
        max_attempts=2,
    )


def _arm(label: str, *, retry_safe, idempotent) -> dict:
    root = Path(tempfile.mkdtemp(prefix="agent10-retry-"))
    (root / "sandbox").mkdir()
    calls: list[int] = []
    planner = FixedPlanner([_step()], {"probe.mutate"})
    engine = build_engine(
        root / "arion.db",
        root / "sandbox",
        planner=planner,
        router=DeterministicRouter(planner),
        policy=_policy(),
        memory=True,
        cognition=True,
        model_config=OFFLINE_MODEL_CONFIG,
    )
    capability = CountingMutation(
        retry_safe=retry_safe, idempotent=idempotent, calls=calls
    )
    engine.registry.register(capability)
    try:
        goal = engine.submit_goal("apply one synthetic side effect")
        engine.run_goal(goal.id)
        task = engine.goal_manager.task_history(goal.id)[-1]
        step = task.steps[0] if task.steps else None
        recoveries = engine.storage.list_recoveries()
        return {
            "arm": label,
            "declared_retry_safe_kwarg": retry_safe,
            "declared_idempotent_kwarg": idempotent,
            "spec_retry_safe_effective": capability.spec.retry_safe,
            "spec_idempotent_effective": capability.spec.idempotent,
            "external_invocations": len(calls),
            "task_status": task.status.value,
            "step_status": step.status.value if step is not None else None,
            "step_attempts": step.attempts if step is not None else None,
            "task_error": task.error,
            "durable_recovery_records": len(recoveries),
        }
    finally:
        engine.close()


def main() -> int:
    defaults = ActionSpec(
        name="defaults", description="defaults probe", required_scope="probe:mutate"
    )
    print(json.dumps({
        "case": "ActionSpec_dataclass_defaults",
        "side_effects_omitted_default": defaults.side_effects,
        "retry_safe_default": defaults.retry_safe,
        "idempotent_default": defaults.idempotent,
        "reversible_default": defaults.reversible,
        "note": "registry.py ActionSpec: retry_safe=True, idempotent=True by default",
    }, sort_keys=True))
    arms = [
        _arm("A-omitted", retry_safe=None, idempotent=None),
        _arm("B-declared-unsafe", retry_safe=False, idempotent=False),
        _arm("C-declared-safe", retry_safe=True, idempotent=True),
    ]
    for arm in arms:
        print(json.dumps(arm, sort_keys=True))
    omitted = arms[0]
    print(json.dumps({
        "finding": "omitted-retry-safety",
        "omitted_equals_declared_safe": (
            omitted["external_invocations"] == arms[2]["external_invocations"]
            and omitted["durable_recovery_records"]
            == arms[2]["durable_recovery_records"]
        ),
        "omitted_differs_from_declared_unsafe": (
            omitted["external_invocations"] != arms[1]["external_invocations"]
            or omitted["durable_recovery_records"]
            != arms[1]["durable_recovery_records"]
        ),
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
