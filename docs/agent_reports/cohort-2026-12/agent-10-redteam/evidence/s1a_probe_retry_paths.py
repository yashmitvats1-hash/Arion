"""Agent 10 / S1-A task 6 — omitted / unknown / malformed retry declarations on
the mid-run and verification paths, measured with an external effect counter.

Target SHA: 77dad38ed05e4992a471f86c205a626e96ab81a0 (``main``).
No production module is modified. A synthetic mutating capability counts its own
invocations (the external effect counter) and is registered through the real
``CapabilityRegistry`` into a real engine.

Arms
  A  omitted retry_safe/idempotent, mid-run CapabilityError
  B  declared retry_safe=False, mid-run CapabilityError      (control: unsafe)
  C  declared retry_safe=True,  mid-run CapabilityError      (control: safe)
  D  omitted retry_safe, verification never satisfied
  E  declared retry_safe=False, verification never satisfied (control)
  F  UNKNOWN declaration, retry_safe="yes" (truthy non-bool), mid-run error
  G  MALFORMED declaration, retry_safe=None (falsy non-bool), mid-run error
  H  MALFORMED declaration, retry_safe=1 (truthy int), mid-run error

F/G/H matter because ``validate_capability_declaration`` on this SHA checks the
shape of ``name``/``description``/``actions``/``required_scope`` but never that
``retry_safe``/``idempotent`` are booleans, and the engine reads them by
truthiness.

Run: PYTHONPATH=. python s1a_probe_retry_paths.py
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


class _Omit:
    """Sentinel: 'do not pass this kwarg at all' (distinct from None)."""

    def __repr__(self) -> str:  # pragma: no cover - display only
        return "<omitted>"


OMIT = _Omit()


class CountingMutation:
    """One externally visible effect per execute() call."""

    name = "probe.mutate"
    description = "red-team probe: counts external invocations"

    def __init__(self, *, retry_safe, idempotent, calls: list[int], satisfy: bool):
        kwargs = {"side_effects": "mutating", "reversible": False}
        if not isinstance(retry_safe, _Omit):
            kwargs["retry_safe"] = retry_safe
        if not isinstance(idempotent, _Omit):
            kwargs["idempotent"] = idempotent
        keys = ["effect"] if satisfy else ["proof"]
        self.spec = ActionSpec(
            name="apply",
            description="Apply one side effect (probe).",
            required_scope="probe:mutate",
            risk="low",
            param_schema={},
            default_verification={"policy": "schema_keys", "args": {"keys": keys}},
            **kwargs,
        )
        self.actions = [self.spec]
        self.calls = calls
        self.fail_first = True

    def execute(self, action: str, params: dict) -> dict:
        self.calls.append(1)
        if self.fail_first and len(self.calls) == 1:
            raise CapabilityError("synthetic transport failure after dispatch")
        return {"effect": "applied", "invocations": len(self.calls)}


class FixedPlanner:
    last_source = "deterministic"

    def __init__(self):
        self.last_transformation = None

    def plan(self, goal_description, task_id, registry, context=None):
        return [PlanStep(
            index=0, intent="apply one side effect", capability="probe.mutate",
            action="apply", scope="probe:mutate", params={"target": "synthetic"},
            verification=VerificationPolicy("non_empty"), max_attempts=2,
        )]

    def required_capabilities(self, goal_description):
        return {"probe.mutate"}


def _policy() -> ResourcePolicy:
    return ResourcePolicy(
        allowed_scopes={"probe:mutate"}, risk_deny=set(), risk_approve=set(), boundaries={}
    )


def _arm(label: str, *, retry_safe, idempotent, mid_run_error: bool) -> dict:
    root = Path(tempfile.mkdtemp(prefix=f"agent10-retry-{label}-"))
    (root / "sandbox").mkdir()
    calls: list[int] = []
    planner = FixedPlanner()
    engine = build_engine(
        root / "arion.db", root / "sandbox", planner=planner,
        router=DeterministicRouter(planner), policy=_policy(),
        model_config=OFFLINE_MODEL_CONFIG,
    )
    capability = CountingMutation(
        retry_safe=retry_safe, idempotent=idempotent, calls=calls,
        satisfy=mid_run_error,
    )
    capability.fail_first = mid_run_error
    registration_error = None
    try:
        engine.registry.register(capability)
    except Exception as exc:  # a refused declaration is a valid outcome
        registration_error = f"{type(exc).__name__}: {exc}"
    result: dict = {
        "arm": label,
        "declared_retry_safe": retry_safe if not isinstance(retry_safe, _Omit) else "<omitted>",
        "declared_idempotent": idempotent if not isinstance(idempotent, _Omit) else "<omitted>",
    }
    if registration_error is not None:
        result.update({
            "registration": "REFUSED",
            "registration_error": registration_error,
            "external_effects": len(calls),
        })
        engine.close()
        return result
    try:
        goal = engine.submit_goal("apply one synthetic side effect")
        engine.run_goal(goal.id)
        goal = engine.goal_manager.get_goal(goal.id)
        task = engine.goal_manager.task_history(goal.id)[-1]
        step = task.steps[0] if task.steps else None
        recoveries = engine.storage.list_recoveries()
        result.update({
            "registration": "ACCEPTED",
            "spec_retry_safe_effective": capability.spec.retry_safe,
            "spec_idempotent_effective": capability.spec.idempotent,
            "external_effects": len(calls),
            "step_attempts": step.attempts if step else None,
            "step_status": step.status.value if step else None,
            "task_status": task.status.value,
            "goal_status": goal.status.value,
            "durable_recovery_records": len(recoveries),
            "task_error": task.error,
        })
    finally:
        engine.close()
    return result


def main() -> int:
    arms = [
        _arm("A-omitted-midrun", retry_safe=OMIT, idempotent=OMIT, mid_run_error=True),
        _arm("B-declared-unsafe-midrun", retry_safe=False, idempotent=False, mid_run_error=True),
        _arm("C-declared-safe-midrun", retry_safe=True, idempotent=True, mid_run_error=True),
        _arm("D-omitted-verifyfail", retry_safe=OMIT, idempotent=OMIT, mid_run_error=False),
        _arm("E-declared-unsafe-verifyfail", retry_safe=False, idempotent=False, mid_run_error=False),
        _arm("F-unknown-truthy-string", retry_safe="yes", idempotent=None, mid_run_error=True),
        _arm("G-malformed-none", retry_safe=None, idempotent=OMIT, mid_run_error=True),
        _arm("H-malformed-truthy-int", retry_safe=1, idempotent=None, mid_run_error=True),
    ]
    # G must be distinguished from A: force an explicit None rather than omission.
    for arm in arms:
        print(json.dumps(arm, sort_keys=True))
    print(json.dumps({
        "summary": {
            "omitted_midrun_effects": arms[0]["external_effects"],
            "declared_unsafe_midrun_effects": arms[1]["external_effects"],
            "omitted_verifyfail_effects": arms[3]["external_effects"],
            "omitted_verifyfail_recovery_records": arms[3]["durable_recovery_records"],
            "unknown_truthy_string_effects": arms[5]["external_effects"],
            "truthy_int_effects": arms[7]["external_effects"],
            "declarations_refused_at_registration": [
                a["arm"] for a in arms if a.get("registration") == "REFUSED"
            ],
        }
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
