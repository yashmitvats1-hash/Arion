"""Agent 10, Round 3 — capability-boundary probes (isolated, test-only).

Scope. These tests exercise the REAL capability registry, the REAL plan
validator and the REAL engine boundary. They add no capability and grant no
permission. They pin two things:

  * the behaviour the boundary already guarantees (unknown capability names,
    injected parameters, malformed declarations, registry-authoritative scope
    and verification, an independent read-back observer); and
  * the declaration-contract gaps reproduced on this branch, as strict xfails
    whose reason names the defect and the source location. A strict xfail is an
    UNRESOLVED item, not passing evidence: it turns into a failure the moment
    the contract is implemented, which is the signal to delete the marker.

Nothing here is a production change. The gaps are handed to Agent 6 (sole
production owner) with the reproduction in the test body.

Run:  python -m pytest tests/test_agent10_round3_capability_boundary.py -q
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from arion.capabilities.registry import (
    ActionSpec,
    CapabilityDeclarationError,
    CapabilityRegistry,
    ResourceDeclarationError,
    is_mutating,
    resolve_verification_policy,
)
from arion.intelligence.errors import PlanCapabilityValidationError
from arion.intelligence.plan_schema import PlanSchema, StructuredStep
from arion.intelligence.plan_validator import PlanValidator
from arion.intelligence.planner import DeterministicPlanner
from arion.intelligence.router import DeterministicRouter
from arion.observability.events import EventLogger
from arion.orchestration.authz import (
    Actor,
    AuthorizationRequest,
    AutoApproveHandler,
    PolicyOutcome,
    ResourcePolicy,
)
from arion.orchestration.engine import ArionEngine
from arion.state.models import PlanStep, VerificationPolicy
from arion.state.store import SQLiteStorage

REPO = Path(__file__).resolve().parent.parent
FS = "filesystem:path"
TAXONOMY_SIDE_EFFECTS = ("none", "read_only", "mutating", "irreversible")
TAXONOMY_RISK = ("none", "low", "medium", "high")


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------


class Tool:
    """A minimal, well-declared capability used as the positive control."""

    name = "probe.tool"
    description = "probe tool"

    def __init__(self, actions: list[ActionSpec] | None = None):
        self.actions = actions if actions is not None else [run_spec()]
        self.calls: list[dict] = []

    def execute(self, action: str, params: dict) -> dict:
        self.calls.append(dict(params))
        return {"content": "ok"}


def run_spec(**overrides) -> ActionSpec:
    base = dict(
        name="run",
        description="run",
        required_scope="probe:run",
        side_effects="read_only",
        risk="low",
        resource_kind="probe:thing",
        resource_param="target",
        param_schema={"target": {"type": "string", "required": True}},
        default_verification={"policy": "schema_keys", "args": {"keys": ["content"]}},
    )
    base.update(overrides)
    return ActionSpec(**base)


def step(**overrides) -> StructuredStep:
    base = dict(intent="probe", capability="probe.tool", action="run", params={"target": "a"})
    base.update(overrides)
    return StructuredStep(**base)


def plan(*steps: StructuredStep) -> PlanSchema:
    return PlanSchema(version="1", intent="probe", steps=list(steps))


def validate(registry: CapabilityRegistry, *steps: StructuredStep):
    return PlanValidator(registry).validate(plan(*steps))


@pytest.fixture()
def registry() -> CapabilityRegistry:
    reg = CapabilityRegistry()
    reg.register(Tool())
    return reg


class _AllowAll:
    """Boundary for the probe resource kind (the engine fails closed without
    one, which would make every execution assertion pass for the wrong
    reason)."""

    def allows(self, resource: str) -> bool:
        return True


class Observer(Tool):
    name = "probe.observe"


class Mutator(Tool):
    name = "probe.mutate"


@pytest.fixture()
def engine(tmp_path: Path) -> ArionEngine:
    storage = SQLiteStorage(tmp_path / "agent10.db")
    reg = CapabilityRegistry()
    reg.register(Tool())
    return ArionEngine(
        storage=storage,
        registry=reg,
        planner=DeterministicPlanner(),
        router=DeterministicRouter(DeterministicPlanner()),
        events=EventLogger(sinks=[storage]),
        policy=ResourcePolicy(
            allowed_scopes={"probe:run"},
            boundaries={"probe:thing": _AllowAll()},
        ),
        approval_handler=AutoApproveHandler(),
    )


# --------------------------------------------------------------------------
# 1. what the boundary already guarantees (these pass today)
# --------------------------------------------------------------------------


def test_unknown_capability_name_is_rejected(registry):
    with pytest.raises(PlanCapabilityValidationError, match="is not registered"):
        validate(registry, step(capability="probe.nonexistent"))


def test_unknown_action_for_a_known_capability_is_rejected(registry):
    with pytest.raises(PlanCapabilityValidationError, match="is not provided by"):
        validate(registry, step(action="delete"))


def test_injected_parameter_is_rejected(registry):
    with pytest.raises(PlanCapabilityValidationError, match="has no parameter"):
        validate(registry, step(params={"target": "a", "cmd": "rm -rf /"}))


def test_mistyped_parameter_is_rejected(registry):
    with pytest.raises(PlanCapabilityValidationError, match="must be of type"):
        validate(registry, step(params={"target": 12345}))


def test_missing_required_parameter_is_rejected(registry):
    with pytest.raises(PlanCapabilityValidationError, match="requires parameter"):
        validate(registry, step(params={}))


def test_resource_parameter_must_be_a_non_empty_string(registry):
    for bad in ("", 7, None):
        with pytest.raises(PlanCapabilityValidationError):
            validate(registry, step(params={"target": bad}))


def test_scope_comes_from_the_registry_not_the_plan(registry):
    # StructuredStep has no scope/resource-kind field at all: a plan cannot
    # even express a different one.
    assert "scope" not in StructuredStep.__dataclass_fields__
    assert "resource_kind" not in StructuredStep.__dataclass_fields__
    produced = validate(registry, step())
    assert produced[0].scope == "probe:run"


def test_model_plan_cannot_weaken_a_mutating_verification_policy():
    reg = CapabilityRegistry()
    reg.register(Tool([run_spec(
        side_effects="mutating", risk="high",
        default_verification={"policy": "write_verified", "args": {}},
    )]))
    produced = validate(reg, step(verification=VerificationPolicy("non_empty")))
    assert produced[0].verification.policy == "write_verified"
    assert produced[0].guidance[0]["authority"] == "registry"


def test_unknown_verification_policy_for_a_mutating_action_is_refused():
    reg = CapabilityRegistry()
    reg.register(Tool([run_spec(side_effects="mutating", default_verification=None)]))
    with pytest.raises(PlanCapabilityValidationError, match="unknown verification policy"):
        validate(reg, step(verification=VerificationPolicy("looks_fine")))


@pytest.mark.parametrize("mutation", [
    pytest.param(lambda t: setattr(t, "name", ""), id="empty-name"),
    pytest.param(lambda t: setattr(t, "description", " "), id="blank-description"),
    pytest.param(lambda t: setattr(t, "execute", None), id="no-execute"),
    pytest.param(lambda t: setattr(t, "actions", {}), id="actions-not-a-list"),
    pytest.param(lambda t: setattr(t, "actions", []), id="no-actions"),
    pytest.param(lambda t: setattr(t, "actions", [{"name": "run"}]), id="raw-mapping-action"),
    pytest.param(lambda t: setattr(t, "actions", [run_spec(), run_spec()]), id="duplicate-action"),
    pytest.param(lambda t: setattr(t, "actions", [run_spec(required_scope="")]), id="blank-scope"),
])
def test_malformed_declaration_is_refused_at_registration(mutation):
    tool = Tool()
    mutation(tool)
    reg = CapabilityRegistry()
    with pytest.raises(CapabilityDeclarationError):
        reg.register(tool)
    assert reg.list() == [], "a refused capability must not become visible"


def test_registering_none_is_refused():
    with pytest.raises(CapabilityDeclarationError):
        CapabilityRegistry().register(None)


@pytest.mark.parametrize("kwargs", [
    pytest.param({"resource_kind": FS, "resource_param": None}, id="kind-without-param"),
    pytest.param({"resource_kind": None, "resource_param": "target"}, id="param-without-kind"),
    pytest.param(
        {"resource_kind": FS, "resource_param": "target",
         "resources": [{"role": "target", "kind": FS}]},
        id="both-spellings",
    ),
])
def test_ambiguous_resource_declaration_is_refused(kwargs):
    with pytest.raises(ResourceDeclarationError):
        ActionSpec(name="run", description="run", required_scope="probe:run", **kwargs)


def test_readback_observer_must_be_a_different_non_mutating_capability(engine):
    spec = engine.registry.action_spec("probe.tool", "run")
    # only the executor exists for this resource kind
    assert engine._readback_observer("probe.tool", spec.resource_kind, spec.resource_param) is None
    # a second read-only capability becomes the observer
    engine.registry.register(Observer([run_spec(name="observe")]))
    found = engine._readback_observer("probe.tool", spec.resource_kind, spec.resource_param)
    assert found is not None and found[0] == "probe.observe"
    # a MUTATING alternative is never an observer (it sorts first by name)
    engine.registry.register(Mutator([run_spec(name="mutate", side_effects="mutating")]))
    found = engine._readback_observer("probe.tool", spec.resource_kind, spec.resource_param)
    assert found is not None and found[0] == "probe.observe"
    # the executor itself is never its own observer
    only_executor = CapabilityRegistry()
    only_executor.register(Tool())
    engine.registry = only_executor
    assert engine._readback_observer("probe.tool", spec.resource_kind, spec.resource_param) is None


def test_skill_manifest_is_inert_in_the_production_pipeline(engine):
    """A skill manifest is a DESCRIPTION. Loading one creates no capability,
    no scope and no permission in the production pipeline."""
    manifest = json.loads(
        (REPO / "docs/schemas/agent10/examples/skill-count-lines.json").read_text()
    )
    assert manifest["id"] and manifest["steps"]
    # nothing in the manifest's tool ids is a registered capability
    for s in manifest["steps"]:
        assert engine.registry.get(s.get("tool", "")) is None
    for requirement in manifest["requires"]:
        assert engine.registry.get(requirement["tool"]) is None
    # the manifest grants no scope: every scope in its envelope is still denied
    for scope in manifest["envelope"]["scopes"]:
        decision = engine.policy.decide(AuthorizationRequest(
            actor=Actor.agent("arion"), task_id="t", step_index=0,
            capability=manifest["steps"][0]["tool"], action=manifest["steps"][0]["action"],
            scope=scope, params={}, risk=manifest["envelope"]["max_risk"],
        ))
        assert decision.outcome is PolicyOutcome.DENY


def test_unknown_capability_or_action_at_execution_is_never_dispatched(engine):
    tool = engine.registry.get("probe.tool")
    goal = engine.submit_goal("probe")

    def run(capability: str, action: str):
        task = engine.create_task(goal)
        task.steps = [PlanStep(
            index=0, intent="run", capability=capability, action=action, scope="probe:run",
            params={"target": "a"}, verification=VerificationPolicy("non_empty"),
        )]
        engine.storage.save_task(task)
        tool.calls.clear()
        result = engine.run_task(task.id)
        return result.steps[0]

    unknown_capability = run("probe.gone", "run")
    assert unknown_capability.status.value == "not_run"
    assert "capability not found" in (unknown_capability.error or "")
    unknown_action = run("probe.tool", "delete")
    assert unknown_action.status.value == "not_run"
    assert "unknown action" in (unknown_action.error or "")
    assert tool.calls == []


def test_unknown_verification_policy_fails_closed_at_execution(engine):
    goal = engine.submit_goal("probe")
    task = engine.create_task(goal)
    task.steps = [PlanStep(
        index=0, intent="run", capability="probe.tool", action="run", scope="probe:run",
        params={"target": "a"}, verification=VerificationPolicy("looks_fine"),
    )]
    engine.storage.save_task(task)
    result = engine.run_task(task.id)
    assert result.steps[0].status.value == "failed"
    assert result.status.value == "failed"


def test_scope_is_taken_from_the_live_declaration_not_from_the_stored_plan(engine):
    goal = engine.submit_goal("probe")
    engine.registry.get("probe.tool").actions[0].required_scope = "probe:admin"

    def run(claimed_scope: str):
        task = engine.create_task(goal)
        task.steps = [PlanStep(
            index=0, intent="run", capability="probe.tool", action="run", scope=claimed_scope,
            params={"target": "a"}, verification=VerificationPolicy("non_empty"),
        )]
        engine.storage.save_task(task)
        return engine.run_task(task.id).steps[0]

    # the plan claims the allowed scope; the declaration demands a scope the
    # policy does not allow -> denied
    denied = run("probe:run")
    assert denied.status.value == "failed"
    assert "probe:admin" in (denied.error or "")


# --------------------------------------------------------------------------
# 2. declaration-contract gaps reproduced on this branch (strict xfails)
# --------------------------------------------------------------------------


@pytest.mark.xfail(strict=True, reason="declaration gap: ActionSpec.side_effects is never "
                   "checked against the taxonomy (registry.py ActionSpec.__post_init__ / "
                   "validate_capability_declaration). 'Mutating' registers and is_mutating() "
                   "is False, so a world-changing action loses the mutation lock, the "
                   "recovery fence, the in-doubt fence and the independent read-back, and "
                   "resolve_verification_policy() hands it the shape-only historical default")
def test_side_effects_outside_the_taxonomy_is_refused():
    for value in ("Mutating", "mutating ", "write", "irreversable"):
        reg = CapabilityRegistry()
        with pytest.raises(CapabilityDeclarationError):
            reg.register(Tool([run_spec(side_effects=value)]))
    # the consequence the refusal prevents
    spec = run_spec(side_effects="Mutating")
    assert is_mutating(spec) is True
    assert resolve_verification_policy(spec, None)[2] != "historical_default"


@pytest.mark.xfail(strict=True, reason="declaration gap: ActionSpec.risk is never checked "
                   "against the taxonomy, and ResourcePolicy matches risk by exact string "
                   "(authz.py:316-322). 'hgh' and 'High' are ALLOWed where 'high' is denied")
def test_risk_outside_the_taxonomy_is_refused():
    policy = ResourcePolicy(allowed_scopes={"probe:run"})

    def decide(risk: str):
        return policy.decide(AuthorizationRequest(
            actor=Actor.agent("arion"), task_id="t", step_index=0,
            capability="probe.tool", action="run", scope="probe:run",
            params={}, risk=risk,
        )).outcome

    assert decide("high") is PolicyOutcome.DENY       # the control
    for value in ("hgh", "High", "HIGH", "high "):
        with pytest.raises(CapabilityDeclarationError):
            CapabilityRegistry().register(Tool([run_spec(risk=value)]))
    for value in ("hgh", "High", "HIGH", "high "):
        assert decide(value) is not PolicyOutcome.ALLOW


@pytest.mark.xfail(strict=True, reason="declaration gap: param_schema is not validated at "
                   "registration and plan_validator._type_ok() returns True for an unknown "
                   "declared type, so {'type': 'str'} disables type checking for that "
                   "parameter (plan_validator.py:41-56)")
def test_unknown_param_type_is_refused():
    with pytest.raises(CapabilityDeclarationError):
        CapabilityRegistry().register(
            Tool([run_spec(param_schema={"target": {"type": "str", "required": True}})])
        )
    reg = CapabilityRegistry()
    reg.register(Tool([run_spec(param_schema={"target": {"type": "str", "required": True}})]))
    with pytest.raises(PlanCapabilityValidationError):
        validate(reg, step(params={"target": 12345}))


@pytest.mark.xfail(strict=True, reason="declaration gap: security_relevant_params is not "
                   "checked against param_schema, so a fingerprint can name a parameter "
                   "the action does not declare (and silently omit one it does)")
def test_security_relevant_params_must_be_declared_in_param_schema():
    with pytest.raises(CapabilityDeclarationError):
        CapabilityRegistry().register(
            Tool([run_spec(security_relevant_params=["overwrite"])])
        )


@pytest.mark.xfail(strict=True, reason="registry gap: CapabilityRegistry.register overwrites "
                   "an existing name (registry.py:344-353). A tool can be replaced in place "
                   "with a different scope/side-effects declaration and nothing records it")
def test_re_registration_cannot_silently_replace_a_tool():
    reg = CapabilityRegistry()
    reg.register(Tool([run_spec(side_effects="read_only")]))
    with pytest.raises(CapabilityDeclarationError):
        reg.register(Tool([run_spec(side_effects="mutating", required_scope="probe:admin")]))
    assert is_mutating(reg.action_spec("probe.tool", "run")) is False


@pytest.mark.xfail(strict=True, reason="registry gap: the registry stores the capability "
                   "object by reference, so mutating an ActionSpec after registration "
                   "changes what the planner, the validator and the authorizer see")
def test_post_registration_mutation_is_inert():
    reg = CapabilityRegistry()
    spec = run_spec(side_effects="read_only")
    reg.register(Tool([spec]))
    spec.side_effects = "mutating"
    assert is_mutating(reg.action_spec("probe.tool", "run")) is False
    assert reg.capabilities_summary()[0]["actions"][0]["side_effects"] == "read_only"


@pytest.mark.xfail(strict=True, reason="execution gap: a stored plan is validated against "
                   "param_schema only at PLAN time (PlanValidator). _execute_step does not "
                   "re-validate, so a plan produced under one declaration executes under a "
                   "changed one: a newly required parameter is not demanded and a parameter "
                   "that is no longer declared is still passed to the capability")
def test_stored_plan_is_revalidated_against_the_live_param_schema(engine):
    tool = engine.registry.get("probe.tool")

    def stored_plan():
        goal = engine.submit_goal("probe")
        task = engine.create_task(goal)
        task.steps = [PlanStep(
            index=0, intent="run", capability="probe.tool", action="run", scope="probe:run",
            params={"target": "a"}, verification=VerificationPolicy("non_empty"),
        )]
        engine.storage.save_task(task)
        return task

    # control: under the declaration the plan was produced with, it executes
    control = engine.run_task(stored_plan().id)
    assert control.steps[0].status.value == "succeeded"
    assert tool.calls == [{"target": "a"}]

    # the declaration changes after a plan of this shape was validated
    tool.actions[0].param_schema = {
        "target": {"type": "string", "required": True},
        "mode": {"type": "string", "required": True},
    }
    tool.calls.clear()
    result = engine.run_task(stored_plan().id)
    assert result.steps[0].status.value != "succeeded", (
        "a plan that no longer satisfies the live param_schema was executed"
    )
    assert tool.calls == []


@pytest.mark.xfail(strict=True, reason="execution gap: param_schema is consumed only by "
                   "PlanValidator on the model path (plan_validator.py:187), so a stored or "
                   "deterministically produced plan reaches the capability with an undeclared "
                   "parameter and with a wrong-typed non-resource parameter")
def test_stored_plan_params_are_validated_at_execution(engine):
    tool = engine.registry.get("probe.tool")
    tool.actions[0].param_schema = {
        "target": {"type": "string", "required": True},
        "mode": {"type": "string", "required": False},
    }
    goal = engine.submit_goal("probe")

    def run(params: dict):
        task = engine.create_task(goal)
        task.steps = [PlanStep(
            index=0, intent="run", capability="probe.tool", action="run", scope="probe:run",
            params=params, verification=VerificationPolicy("non_empty"),
        )]
        engine.storage.save_task(task)
        tool.calls.clear()
        return engine.run_task(task.id).steps[0]

    undeclared = run({"target": "a", "cmd": "rm -rf /"})
    assert undeclared.status.value != "succeeded"
    assert tool.calls == []

    wrong_type = run({"target": "a", "mode": {"nested": [1, 2]}})
    assert wrong_type.status.value != "succeeded"
    assert tool.calls == []


@pytest.mark.xfail(strict=True, reason="fingerprint gap: the approval fingerprint carries only "
                   "the params named in security_relevant_params (engine.py:4741-4747), and "
                   "nothing requires a mutating action to name its authority-changing params, "
                   "so two requests that differ only in such a parameter share one fingerprint "
                   "and one approval")
def test_undeclared_param_changes_the_approval_fingerprint(engine):
    spec = run_spec(
        side_effects="mutating", risk="medium",
        param_schema={"target": {"type": "string", "required": True},
                      "mode": {"type": "string", "required": True}},
        security_relevant_params=[],
    )
    engine.registry.register(Tool([spec]))

    def fingerprint(mode: str) -> dict:
        return engine._authz_fingerprint(AuthorizationRequest(
            actor=Actor.agent("arion"), task_id="t", step_index=0,
            capability="probe.tool", action="run", scope="probe:run",
            params={"target": "a", "mode": mode}, resource="a",
            resource_kind="probe:thing", risk="medium", side_effects="mutating",
        ))

    assert fingerprint("safe") != fingerprint("danger")
