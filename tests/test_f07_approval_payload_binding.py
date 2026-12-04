"""F07: an approval authorizes one exact payload (issue #22).

The canonical authorization fingerprint bound an approval to the capability,
action, scope, risk, side effects, resource and the params an ActionSpec
declared `security_relevant_params` - nothing else.  `content` was not
declared, so a write approved for "APPROVED_PAYLOAD" could be swapped for
"SUBSTITUTED_PAYLOAD" and still resume as approved.

These tests pin the payload binding: the fingerprint carries a digest of the
COMPLETE parameter set (no parameter value is persisted), any change to any
parameter forces a fresh approval, and a pre-F07 stored fingerprint without
the digest never matches (fail closed).
"""

from __future__ import annotations

import copy
import json
from contextlib import closing
from types import SimpleNamespace

import pytest

from arion.bootstrap import build_engine
from arion.capabilities.registry import ActionSpec, CapabilityRegistry
from arion.orchestration.authz import (
    ApprovalOutcome,
    PendingApprovalHandler,
    RelativePathBoundary,
    ResourcePolicy,
)
from arion.state.models import PlanStep, VerificationPolicy

OFFLINE = SimpleNamespace(enabled=False, fallback_enabled=False, reflection_enabled=False)
FS = "filesystem:path"


# --------------------------------------------------------------------------
# digest
# --------------------------------------------------------------------------


def _digest(params):
    from arion.orchestration.engine import ArionEngine

    return ArionEngine._params_digest(params)


def test_digest_is_stable_across_key_order():
    assert _digest({"b": 2, "a": 1}) == _digest({"a": 1, "b": 2})


def test_digest_is_a_sha256_hex_without_values():
    digest = _digest({"path": "notes.txt", "content": "SECRET-PAYLOAD"})
    assert len(digest) == 64 and all(c in "0123456789abcdef" for c in digest)
    assert "SECRET-PAYLOAD" not in digest
    assert "notes.txt" not in digest


@pytest.mark.parametrize("a,b", [
    ({"content": "A"}, {"content": "B"}),
    ({"content": "A"}, {"content": "a"}),
    ({"content": "A "}, {"content": "A"}),
    ({"overwrite": False}, {"overwrite": True}),
    ({"n": 1}, {"n": 2}),
    ({"n": 1}, {"n": 1.0}),
    ({"n": 1}, {"n": True}),
    ({"n": None}, {"n": ""}),
    ({"a": 1}, {"a": 1, "b": 2}),          # added param
    ({"a": 1, "b": 2}, {"a": 1}),          # removed param
    ({"a": "x"}, {"A": "x"}),              # renamed param
    ({"a": [1, 2]}, {"a": [2, 1]}),        # order inside a list matters
    ({"a": {"x": 1}}, {"a": {"x": 2}}),
])
def test_any_parameter_change_changes_the_digest(a, b):
    assert _digest(a) != _digest(b)


def test_equal_payloads_share_a_digest():
    payload = {"path": "notes.txt", "content": "A", "overwrite": False,
               "nested": {"x": [1, 2, {"y": None}]}}
    assert _digest(payload) == _digest(copy.deepcopy(payload))


@pytest.mark.parametrize("params", [
    {"x": float("nan")},
    {"x": float("inf")},
    {"x": {1, 2, 3}},                      # not JSON-encodable
    {"x": object()},
])
def test_unencodable_params_are_unbound(params):
    """Fail closed: an unbound digest is unique per call, so it can never
    equal a stored digest and no approval can ever be reused for it."""
    first, second = _digest(params), _digest(params)
    assert first != second
    assert first.startswith("unbound:")


# --------------------------------------------------------------------------
# fingerprint
# --------------------------------------------------------------------------


def _engine(root, planner=None, policy=None, approval=None):
    return build_engine(
        root / "arion.db", root / "sandbox", planner=planner,
        policy=policy or _policy(), approval_handler=approval,
        model_config=OFFLINE,
    )


def _policy():
    return ResourcePolicy(
        allowed_scopes={"filesystem:read", "git:read", "filesystem:write"},
        boundaries={FS: RelativePathBoundary()},
        risk_deny=set(),
        risk_approve={"high"},
    )


class FixedPlanner:
    last_source = "deterministic"
    last_transformation = None

    def __init__(self, steps, required):
        self._steps = steps
        self._required = set(required)

    def plan(self, goal_description, task_id, registry, context=None):
        return copy.deepcopy(self._steps)

    def required_capabilities(self, goal_description):
        return set(self._required)


def _write_step(path="notes.txt", content="APPROVED_PAYLOAD"):
    return PlanStep(
        index=0, intent="write report", capability="filesystem.write", action="write",
        scope="filesystem:write",
        params={"path": path, "content": content, "overwrite": False},
        verification=VerificationPolicy("non_empty"),
    )


def _pending(root, content="APPROVED_PAYLOAD"):
    planner = FixedPlanner([_write_step(content=content)], {"filesystem.write"})
    engine = _engine(root, planner=planner, approval=PendingApprovalHandler())
    goal = engine.submit_goal("write notes")
    engine.run_goal(goal.id)
    req = engine.approval_store.list_requests()[0]
    task = engine.goal_manager.task_history(goal.id)[-1]
    return engine, goal, req, task


def test_fingerprint_carries_the_payload_digest_without_values(tmp_path):
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir()
    engine, goal, req, task = _pending(tmp_path)
    try:
        assert len(req.fingerprint["params_digest"]) == 64
        serialized = json.dumps(req.to_dict())
        assert "APPROVED_PAYLOAD" not in serialized
        mirror = engine.storage.load_task(task.id).approvals[-1]
        assert mirror["fingerprint"]["params_digest"] == req.fingerprint["params_digest"]
        assert "APPROVED_PAYLOAD" not in json.dumps(mirror)
    finally:
        engine.close()


# --------------------------------------------------------------------------
# end to end
# --------------------------------------------------------------------------


def test_payload_swap_after_approval_requires_a_fresh_approval(tmp_path):
    """The issue-#22 repro, end to end across a restart."""
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir()
    engine, goal, req, task = _pending(tmp_path)
    engine.resolve_approval_request(req.approval_id, ApprovalOutcome.APPROVED,
                                    actor="user:auditor")
    swapped = engine.storage.load_task(task.id)
    swapped.steps[0].params["content"] = "SUBSTITUTED_PAYLOAD"
    engine.storage.save_task(swapped)
    engine.close()

    planner = FixedPlanner([_write_step(content="APPROVED_PAYLOAD")], {"filesystem.write"})
    with closing(_engine(tmp_path, planner=planner, approval=PendingApprovalHandler())) as engine:
        final = engine.run_goal(goal.id)
        assert final.status.value == "blocked"
        assert not (sandbox / "notes.txt").exists()
        requests = engine.approval_store.list_requests()
        assert len(requests) == 2
        fresh = [r for r in requests if r.status.value == "pending"]
        assert len(fresh) == 1
        assert fresh[0].fingerprint["params_digest"] != req.fingerprint["params_digest"]
        kinds = [e.kind for e in engine.storage.list_events(task.id)]
        assert "capability.executed" not in kinds

        # approving the FRESH request authorizes the new payload only
        engine.resolve_approval_request(fresh[0].approval_id, ApprovalOutcome.APPROVED,
                                        actor="user:auditor")
        final = engine.run_goal(goal.id)
        assert final.status.value == "completed"
        assert (sandbox / "notes.txt").read_text(encoding="utf-8") == "SUBSTITUTED_PAYLOAD"


def test_unchanged_payload_resumes_under_the_original_approval(tmp_path):
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir()
    engine, goal, req, task = _pending(tmp_path)
    engine.resolve_approval_request(req.approval_id, ApprovalOutcome.APPROVED)
    engine.close()
    planner = FixedPlanner([_write_step(content="APPROVED_PAYLOAD")], {"filesystem.write"})
    with closing(_engine(tmp_path, planner=planner, approval=PendingApprovalHandler())) as engine:
        final = engine.run_goal(goal.id)
        assert final.status.value == "completed"
        assert (sandbox / "notes.txt").read_text(encoding="utf-8") == "APPROVED_PAYLOAD"
        assert len(engine.approval_store.list_requests()) == 1


@pytest.mark.parametrize("edit", [
    lambda p: p.__setitem__("content", "OTHER"),
    lambda p: p.__setitem__("overwrite", True),
    lambda p: p.__setitem__("path", "other.txt"),
    lambda p: p.__setitem__("extra", "added"),
    lambda p: p.pop("overwrite"),
])
def test_every_kind_of_param_change_forces_a_fresh_approval(tmp_path, edit):
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir()
    engine, goal, req, task = _pending(tmp_path)
    engine.resolve_approval_request(req.approval_id, ApprovalOutcome.APPROVED)
    changed = engine.storage.load_task(task.id)
    edit(changed.steps[0].params)
    engine.storage.save_task(changed)
    final = engine.run_goal(goal.id)
    assert final.status.value == "blocked"
    assert not (sandbox / "notes.txt").exists()
    assert not (sandbox / "other.txt").exists()
    engine.close()


def test_pending_request_is_not_duplicated_while_the_payload_is_unchanged(tmp_path):
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir()
    engine, goal, req, task = _pending(tmp_path)
    try:
        for _ in range(3):
            engine.run_goal(goal.id)
        assert len(engine.approval_store.list_requests()) == 1
    finally:
        engine.close()


def test_pre_f07_stored_fingerprint_never_matches(tmp_path):
    """A durable approval written before the payload binding carries no
    params_digest; it must not authorize anything (fail closed)."""
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir()
    engine, goal, req, task = _pending(tmp_path)
    engine.resolve_approval_request(req.approval_id, ApprovalOutcome.APPROVED)
    old = engine.approval_store.get_request(req.approval_id)
    old.fingerprint = {k: v for k, v in old.fingerprint.items() if k != "params_digest"}
    engine.approval_store.update_request(old)
    persisted = engine.storage.load_task(task.id)
    for record in persisted.approvals:
        record["fingerprint"] = dict(old.fingerprint)
    engine.storage.save_task(persisted)

    final = engine.run_goal(goal.id)
    assert final.status.value == "blocked"
    assert not (sandbox / "notes.txt").exists()
    engine.close()


def test_read_only_step_is_bound_too(tmp_path):
    """The binding is uniform: a read-only action that needs approval is
    also bound to its exact params."""
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir()

    class Review:
        name = "review.read"
        description = "review"
        actions = [ActionSpec(
            name="review", description="review", required_scope="review:read",
            risk="high", side_effects="read_only",
            param_schema={"target": {"type": "string", "required": True}},
        )]

        def __init__(self):
            self.calls = []

        def execute(self, action, params):
            self.calls.append(params["target"])
            return {"reviewed": params["target"]}

    capability = Review()

    def build():
        planner = FixedPlanner([PlanStep(
            index=0, intent="review", capability="review.read", action="review",
            scope="review:read", params={"target": "alpha"},
            verification=VerificationPolicy("non_empty"),
        )], {"review.read"})
        engine = _engine(
            tmp_path, planner=planner,
            policy=ResourcePolicy(
                allowed_scopes={"review:read"},
                risk_deny=set(), risk_approve={"high"},
            ),
            approval=PendingApprovalHandler(),
        )
        engine.registry.register(capability)
        return engine

    engine = build()
    try:
        goal = engine.submit_goal("review alpha")
        engine.run_goal(goal.id)
        req = engine.approval_store.list_requests()[0]
        engine.resolve_approval_request(req.approval_id, ApprovalOutcome.APPROVED)
        task = engine.goal_manager.task_history(goal.id)[-1]
        changed = engine.storage.load_task(task.id)
        changed.steps[0].params["target"] = "beta"
        engine.storage.save_task(changed)
        final = engine.run_goal(goal.id)
        assert final.status.value == "blocked"
        assert capability.calls == []
    finally:
        engine.close()
