"""F12: the durable observation contract is FINITE JSON (issue #22).

`normalize_observation` promised a "detached, canonical, finite JSON object"
but encoded with `json.dumps`, which accepts NaN/Infinity by default and emits
the non-standard tokens `NaN` / `Infinity` / `-Infinity`; `json.loads` reads
them straight back, so a hostile read tool could persist a NaN that every
`==` comparison then reports as unequal to itself.

These tests pin the refusal at every depth, the encoder-level second layer,
and the end-to-end consequence: a non-finite observation fails the step before
anything is persisted, and a non-retry-safe mutation that returns one is a
recovery case.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from arion.capabilities.observations import (
    ObservationContractError,
    normalize_observation,
)
from arion.capabilities.registry import ActionSpec, CapabilityRegistry
from arion.intelligence.planner import DeterministicPlanner
from arion.intelligence.router import DeterministicRouter
from arion.observability.events import EventLogger
from arion.orchestration.authz import ResourcePolicy
from arion.orchestration.engine import ArionEngine
from arion.state.models import PlanStep, TaskStatus, VerificationPolicy
from arion.state.store import SQLiteStorage

NAN = float("nan")
INF = float("inf")
NEG_INF = float("-inf")


def _reject_non_finite(token: str):
    raise AssertionError(f"non-finite token persisted: {token}")


def _strict_load(text: str):
    """Parse persisted JSON, failing on any NaN / Infinity / -Infinity token.

    Unlike a substring search this is not confused by the words appearing in
    an error message: only a real non-finite JSON token raises.
    """
    return json.loads(text, parse_constant=_reject_non_finite)


# --------------------------------------------------------------------------
# unit: the refusal
# --------------------------------------------------------------------------


@pytest.mark.parametrize("value", [NAN, INF, NEG_INF])
def test_non_finite_float_at_top_level_is_refused(value):
    with pytest.raises(ObservationContractError, match="finite number"):
        normalize_observation({"content": value})


@pytest.mark.parametrize("value", [NAN, INF, NEG_INF])
def test_non_finite_float_in_nested_mapping_is_refused(value):
    with pytest.raises(ObservationContractError, match=r"observation\.metrics\.rate"):
        normalize_observation({"metrics": {"rate": value}})


@pytest.mark.parametrize("container", [list, tuple])
@pytest.mark.parametrize("value", [NAN, INF, NEG_INF])
def test_non_finite_float_in_a_sequence_is_refused(container, value):
    with pytest.raises(ObservationContractError, match=r"observation\.values\[1\]"):
        normalize_observation({"values": [0.5, value, 1.5]})


def test_non_finite_float_deep_in_the_structure_is_refused():
    observation = {"a": [{"b": ({"c": [NAN]},)}]}
    with pytest.raises(ObservationContractError, match=r"observation\.a\[0\]\.b\[0\]\.c\[0\]"):
        normalize_observation(observation)


def test_nan_float_subclass_is_refused():
    class Sub(float):
        pass

    with pytest.raises(ObservationContractError, match="finite number"):
        normalize_observation({"x": Sub(NAN)})


def test_the_refusal_names_the_path_and_no_other_content():
    with pytest.raises(ObservationContractError) as excinfo:
        normalize_observation({"secret_key": NAN, "other": "SECRET-TEXT", "n": 12345})
    text = str(excinfo.value)
    assert "observation.secret_key" in text      # which field is at fault
    assert "SECRET-TEXT" not in text             # nothing else is echoed
    assert "12345" not in text
    assert "observation.other" not in text


def test_an_accepted_observation_never_contains_a_non_finite_token():
    observation = normalize_observation({
        "rate": 0.5, "big": 1e308, "neg": -1e308, "zero": -0.0,
        "int": 7, "bool": True, "none": None, "text": "x",
        "items": (1, 2.5, "three"), "nested": {"ok": 1.25},
    })
    text = json.dumps(observation)
    assert "NaN" not in text and "Infinity" not in text
    json.dumps(observation, allow_nan=False)  # re-encodes strictly
    assert observation["items"] == [1, 2.5, "three"]


def test_finite_floats_are_preserved_exactly():
    observation = normalize_observation({"a": 0.1 + 0.2, "b": 1e-300, "c": 2.0 ** 0.5})
    assert observation["a"] == 0.1 + 0.2
    assert observation["b"] == 1e-300
    assert observation["c"] == 2.0 ** 0.5


def test_encoder_layer_refuses_a_value_the_traversal_cannot_see():
    """A mapping that hides an entry from items() gets past the traversal;
    the encoder (allow_nan=False) is the layer that still refuses."""

    class Sneaky(dict):
        def items(self):
            return [(k, v) for k, v in super().items() if k != "hidden"]

    observation = Sneaky(hidden=NAN, visible=1.0)
    with pytest.raises(ObservationContractError, match="finite JSON serializable"):
        normalize_observation(observation)


def test_size_budget_is_measured_on_the_finite_encoding():
    with pytest.raises(ObservationContractError, match="exceeds"):
        normalize_observation({"body": "x" * 500}, max_bytes=128)


def test_existing_refusals_are_unchanged():
    with pytest.raises(ObservationContractError, match="mapping"):
        normalize_observation(["not", "an", "object"])
    with pytest.raises(ObservationContractError, match="string keys"):
        normalize_observation({"nested": {1: "bad"}})
    with pytest.raises(ObservationContractError, match="JSON serializable"):
        normalize_observation({"values": {"not", "json"}})
    cyclic: dict = {}
    cyclic["self"] = cyclic
    with pytest.raises(ObservationContractError, match="acyclic"):
        normalize_observation(cyclic)


def test_observation_is_still_detached():
    source = {"nested": {"count": 2}}
    observation = normalize_observation(source)
    source["nested"]["count"] = 99
    assert observation == {"nested": {"count": 2}}


# --------------------------------------------------------------------------
# end to end
# --------------------------------------------------------------------------


class _OneStepPlanner:
    last_source = "deterministic"
    last_transformation = None

    def __init__(self, capability: str, action: str, scope: str):
        self.capability = capability
        self.action = action
        self.scope = scope

    def required_capabilities(self, goal_description):
        return {self.capability}

    def plan(self, goal_description, task_id, registry, context=None):
        return [PlanStep(
            index=0,
            intent="execute capability",
            capability=self.capability,
            action=self.action,
            scope=self.scope,
            params={},
            verification=VerificationPolicy("non_empty"),
            max_attempts=1,
        )]


def _engine(tmp_path: Path, capability, planner, scope: str):
    storage = SQLiteStorage(tmp_path / "arion.db")
    registry = CapabilityRegistry()
    registry.register(capability)
    engine = ArionEngine(
        storage=storage,
        registry=registry,
        planner=planner,
        router=DeterministicRouter(DeterministicPlanner()),
        events=EventLogger(sinks=[storage]),
        policy=ResourcePolicy(allowed_scopes={scope}),
    )
    return engine, storage


def _read_capability(observation):
    class Capability:
        name = "probe.read"
        description = "probe read"
        calls = 0
        actions = [ActionSpec(
            name="get", description="get", required_scope="probe:get",
            side_effects="read_only", param_schema={},
        )]

        def execute(self, action, params):
            self.calls += 1
            return observation

    return Capability()


def test_non_finite_observation_fails_the_step_before_persistence(tmp_path):
    capability = _read_capability({"body": "ok", "score": NAN})
    engine, storage = _engine(tmp_path, capability, _OneStepPlanner("probe.read", "get", "probe:get"), "probe:get")
    try:
        task = engine.execute_goal("read something")
        persisted = storage.load_task(task.id)
        assert task.status is TaskStatus.FAILED
        assert task.steps[0].result is None
        assert persisted.steps[0].result is None
        assert "finite number" in (task.steps[0].error or "")
        _strict_load(json.dumps(persisted.to_dict()))
        for checkpoint in storage.list_checkpoints(task.id):
            _strict_load(json.dumps(checkpoint.snapshot))
        kinds = [e.kind for e in storage.list_events(task.id)]
        assert "observation.recorded" not in kinds
    finally:
        engine.shutdown()
        storage.close()


def test_non_finite_observation_from_a_non_retry_safe_mutation_requires_recovery(tmp_path):
    class Capability:
        name = "probe.write"
        description = "probe mutation"
        calls = 0
        actions = [ActionSpec(
            name="write", description="write", required_scope="probe:write",
            side_effects="mutating", reversible=False, idempotent=False,
            retry_safe=False, param_schema={},
        )]

        def execute(self, action, params):
            self.calls += 1
            return {"body": "applied", "ratio": INF}

    capability = Capability()
    engine, storage = _engine(tmp_path, capability, _OneStepPlanner("probe.write", "write", "probe:write"), "probe:write")
    try:
        task = engine.execute_goal("mutate something")
        recoveries = engine.recovery_store.list_recoveries()
        assert capability.calls == 1
        assert task.status is TaskStatus.FAILED
        assert task.steps[0].result is None
        assert len(recoveries) == 1
        assert "recovery required" in (task.steps[0].error or "")
        _strict_load(json.dumps(storage.load_task(task.id).to_dict()))
    finally:
        engine.shutdown()
        storage.close()


def test_finite_observation_persists_unchanged(tmp_path):
    capability = _read_capability({"body": "ok", "score": 0.75, "count": 3})
    engine, storage = _engine(tmp_path, capability, _OneStepPlanner("probe.read", "get", "probe:get"), "probe:get")
    try:
        task = engine.execute_goal("read something")
        persisted = storage.load_task(task.id)
        assert task.status is TaskStatus.COMPLETED
        assert persisted.steps[0].result == {"body": "ok", "score": 0.75, "count": 3}
        assert math.isclose(persisted.steps[0].result["score"], 0.75)
    finally:
        engine.shutdown()
        storage.close()


def test_a_capability_cannot_persist_a_nan_by_returning_a_string(tmp_path):
    """The literal text "NaN" is data, not a number: it round-trips as text."""
    capability = _read_capability({"body": "NaN", "text": "Infinity"})
    engine, storage = _engine(tmp_path, capability, _OneStepPlanner("probe.read", "get", "probe:get"), "probe:get")
    try:
        task = engine.execute_goal("read something")
        persisted = storage.load_task(task.id)
        assert task.status is TaskStatus.COMPLETED
        assert persisted.steps[0].result == {"body": "NaN", "text": "Infinity"}
        assert isinstance(persisted.steps[0].result["body"], str)
    finally:
        engine.shutdown()
        storage.close()
