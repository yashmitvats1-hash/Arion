"""F11: the capability declaration vocabularies are CLOSED (issue #22).

The policy decides by exact membership: ``spec.risk`` is tested against
``risk_deny`` / ``risk_approve`` and ``spec.side_effects`` is read through
``is_mutating`` (mutation lock, durable mutation intent, replan guard,
goal-coverage).  An unknown value fell through every gate: ``risk="critical"``
matched neither risk set and ran with no approval, and
``side_effects="Mutating"`` was not ``"mutating"`` so the write ran with no
mutation lock.

These tests pin the closed taxonomy at registration, the fail-closed
``is_mutating`` for specs built outside a registry, and that every registered
capability in the tree still registers.
"""

from __future__ import annotations

import pkgutil
import importlib
from contextlib import closing
from types import SimpleNamespace

import pytest

from arion.bootstrap import build_engine
from arion.capabilities.registry import (
    RISK_LEVELS,
    SIDE_EFFECTS,
    ActionDeclarationError,
    ActionSpec,
    CapabilityDeclarationError,
    CapabilityRegistry,
    is_mutating,
    validate_action_declaration,
    validate_capability_declaration,
)
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy

OFFLINE = SimpleNamespace(enabled=False, fallback_enabled=False, reflection_enabled=False)


def _spec(**overrides):
    fields = dict(
        name="write", description="probe", required_scope="filesystem:write",
        risk="low", side_effects="read_only",
    )
    fields.update(overrides)
    return ActionSpec(**fields)


class _Capability:
    name = "probe.cap"
    description = "probe capability"

    def __init__(self, *actions):
        self.actions = list(actions) or [_spec()]

    def execute(self, action, params):
        return {"ok": True}


# --------------------------------------------------------------------------
# the vocabularies
# --------------------------------------------------------------------------


def test_taxonomies_are_the_documented_ones():
    assert RISK_LEVELS == frozenset({"none", "low", "medium", "high"})
    assert SIDE_EFFECTS == frozenset({"none", "read_only", "mutating", "irreversible"})


@pytest.mark.parametrize("risk", sorted(RISK_LEVELS))
def test_every_known_risk_registers(risk):
    registry = CapabilityRegistry()
    registry.register(_Capability(_spec(risk=risk)))


@pytest.mark.parametrize("side_effects", sorted(SIDE_EFFECTS))
def test_every_known_side_effect_registers(side_effects):
    registry = CapabilityRegistry()
    registry.register(_Capability(_spec(side_effects=side_effects)))


@pytest.mark.parametrize("risk", [
    "critical", "Critical", "HIGH", "severe", "", " ", "high ", None, 3, True,
])
def test_unknown_risk_is_refused(risk):
    registry = CapabilityRegistry()
    with pytest.raises(ActionDeclarationError, match="risk"):
        registry.register(_Capability(_spec(risk=risk)))


@pytest.mark.parametrize("side_effects", [
    "Mutating", "MUTATING", "write", "mutating ", "read", "destructive", "",
    " ", None, 1, False,
])
def test_unknown_side_effects_is_refused(side_effects):
    registry = CapabilityRegistry()
    with pytest.raises(ActionDeclarationError, match="side_effects"):
        registry.register(_Capability(_spec(side_effects=side_effects)))


@pytest.mark.parametrize("field", ["reversible", "idempotent", "retry_safe"])
@pytest.mark.parametrize("value", [1, 0, "yes", "false", None, [], 1.0])
def test_non_bool_execution_semantics_are_refused(field, value):
    """A truthy non-bool would be read as True by every gate that tests it
    (``if spec.retry_safe``), so a partial effect could be retried."""
    registry = CapabilityRegistry()
    with pytest.raises(ActionDeclarationError, match=field):
        registry.register(_Capability(_spec(**{field: value})))


def test_refusal_is_a_declaration_error_subclass():
    assert issubclass(ActionDeclarationError, CapabilityDeclarationError)
    assert issubclass(ActionDeclarationError, ValueError)


def test_refused_capability_never_becomes_visible():
    registry = CapabilityRegistry()
    with pytest.raises(ActionDeclarationError):
        registry.register(_Capability(_spec(risk="critical")))
    assert registry.list() == []
    assert registry.get("probe.cap") is None
    assert registry.has("probe.cap") is False
    assert registry.action_spec("probe.cap", "write") is None
    assert registry.capabilities_summary() == []


def test_only_the_offending_action_is_named():
    registry = CapabilityRegistry()
    with pytest.raises(ActionDeclarationError) as excinfo:
        registry.register(_Capability(_spec(name="ok"), _spec(name="bad", risk="critical")))
    text = str(excinfo.value)
    assert "'bad'" in text and "'critical'" in text
    assert "'ok'" not in text


def test_direct_validator_works_outside_a_registry():
    validate_action_declaration(_spec())  # known values: no raise
    with pytest.raises(ActionDeclarationError, match="risk"):
        validate_action_declaration(_spec(risk="critical"))
    with pytest.raises(ActionDeclarationError, match="side_effects"):
        validate_action_declaration(_spec(side_effects="Mutating"))


def test_direct_validator_ignores_non_action_specs():
    validate_action_declaration({"name": "raw"})  # the caller's own check reports it
    validate_action_declaration(None)


def test_capability_validator_calls_the_action_validator():
    with pytest.raises(ActionDeclarationError):
        validate_capability_declaration(_Capability(_spec(side_effects="Mutating")))


# --------------------------------------------------------------------------
# is_mutating fails closed
# --------------------------------------------------------------------------


@pytest.mark.parametrize("side_effects,expected", [
    ("none", False), ("read_only", False),
    ("mutating", True), ("irreversible", True),
])
def test_is_mutating_known_values(side_effects, expected):
    assert is_mutating(_spec(side_effects=side_effects)) is expected


@pytest.mark.parametrize("side_effects", ["Mutating", "write", "", None, 1, False])
def test_is_mutating_unknown_value_fails_closed(side_effects):
    """An ActionSpec built outside a registry is not covered by the
    registration check, so containment treats it as mutating."""
    assert is_mutating(_spec(side_effects=side_effects)) is True


# --------------------------------------------------------------------------
# end to end: an unknown declaration cannot reach the policy
# --------------------------------------------------------------------------


def _engine(tmp_path, write=False):
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir(exist_ok=True)
    scopes = {"filesystem:read", "git:read"}
    if write:
        scopes.add("filesystem:write")
    return build_engine(
        tmp_path / "f11.db", sandbox, model_config=OFFLINE,
        policy=ResourcePolicy(
            allowed_scopes=scopes,
            boundaries={"filesystem:path": RelativePathBoundary()},
            risk_deny=set(), risk_approve={"high", "medium"},
        ),
    )


def test_unknown_risk_capability_cannot_be_registered(tmp_path):
    engine = _engine(tmp_path, write=True)
    try:
        with pytest.raises(ActionDeclarationError):
            engine.registry.register(_Capability(_spec(risk="critical")))
        assert engine.registry.get("probe.cap") is None
    finally:
        engine.close()


def test_unknown_side_effect_capability_cannot_be_registered(tmp_path):
    engine = _engine(tmp_path)
    try:
        with pytest.raises(ActionDeclarationError):
            engine.registry.register(_Capability(_spec(side_effects="Mutating")))
        assert engine.registry.get("probe.cap") is None
    finally:
        engine.close()


# --------------------------------------------------------------------------
# nothing in the tree regresses
# --------------------------------------------------------------------------


def test_every_capability_module_in_the_tree_still_registers():
    """Import every capability module and register each declared action."""
    from arion import capabilities as package

    checked = 0
    for info in pkgutil.iter_modules(package.__path__):
        if info.name in {"registry", "observations", "redirects"}:
            continue
        module = importlib.import_module(f"arion.capabilities.{info.name}")
        for attr in vars(module).values():
            if not isinstance(attr, type):
                continue
            actions = getattr(attr, "actions", None)
            if not isinstance(actions, (list, tuple)) or not actions:
                continue
            if not all(isinstance(a, ActionSpec) for a in actions):
                continue
            for action in actions:
                validate_action_declaration(action, capability=attr.__name__)
                checked += 1
    assert checked > 0
