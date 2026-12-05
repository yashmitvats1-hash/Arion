"""F04: an HTTP error status is a parsed response, not a successful fetch
(issue #22).

`http.get` used to be verified with the shape-only policy
`schema_keys {keys: [status, body]}`, so a 500 answer ("upstream failure")
had both keys, verification passed, the step succeeded and the goal
COMPLETED.  These tests pin the semantic condition: the fetch succeeded only
when the response status is 2xx (`http_status_ok`, registry-authoritative -
a plan cannot weaken it), while the capability contract itself is unchanged
(the response is still returned and recorded).
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from arion.bootstrap import build_engine
from arion.capabilities.http import FakeTransport, HttpGetCapability, HttpResponse, UrlBoundary
from arion.capabilities.registry import ActionSpec
from arion.intelligence.model_planner import RealModelPlanner
from arion.intelligence.plan_schema import PLAN_SCHEMA_VERSION, PlanSchema, StructuredStep
from arion.intelligence.plan_validator import PlanValidator
from arion.state.models import PlanStep, StepStatus, Task, TaskStatus, VerificationPolicy

OFFLINE = SimpleNamespace(enabled=False, fallback_enabled=False, reflection_enabled=False)
URL = "https://allowed.example.invalid/data"


def _policy():
    from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy

    return ResourcePolicy(
        allowed_scopes={"filesystem:read", "git:read", "http:get"},
        boundaries={
            "filesystem:path": RelativePathBoundary(),
            "url": UrlBoundary({"https://allowed.example.invalid"}),
        },
        risk_deny={"high"},
        risk_approve={"medium"},
    )


def _engine(tmp_path, transport):
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir(exist_ok=True)
    engine = build_engine(
        tmp_path / "f04.db", sandbox, policy=_policy(), model_config=OFFLINE,
    )
    engine.registry.register(HttpGetCapability(transport=transport))
    return engine


# --------------------------------------------------------------------------
# the verification policy
# --------------------------------------------------------------------------


def _verify(tmp_path, result, policy="http_status_ok", args=None):
    engine = _engine(tmp_path, FakeTransport({}))
    try:
        task = Task(id="t1", goal_id="g1", description="d", status=TaskStatus.RUNNING)
        step = PlanStep(
            index=0, intent="fetch", capability="http.get", action="get",
            scope="http:get", params={"url": URL},
            verification=VerificationPolicy(policy, args or {"min": 200, "max": 299}),
            result=result,
        )
        ok = engine._verify(task, step)
        events = [e for e in engine.storage.list_events(task.id)
                  if e.kind in ("verification.passed", "verification.failed")]
        return ok, events
    finally:
        engine.close()


@pytest.mark.parametrize("status", [200, 201, 204, 299])
def test_2xx_statuses_verify(tmp_path, status):
    ok, events = _verify(tmp_path, {"status": status, "body": "ok"})
    assert ok is True
    assert events[-1].kind == "verification.passed"


@pytest.mark.parametrize("status", [100, 199, 300, 301, 304, 400, 401, 404, 429, 500, 502, 503])
def test_non_2xx_statuses_fail_verification(tmp_path, status):
    ok, events = _verify(tmp_path, {"status": status, "body": "upstream failure"})
    assert ok is False
    assert events[-1].kind == "verification.failed"
    assert events[-1].success is False
    assert events[-1].detail["status"] == status


@pytest.mark.parametrize("result", [
    {"body": "no status"},
    {"status": "200", "body": "string status"},
    {"status": True, "body": "bool status"},
    {"status": 200.0, "body": "float status"},
    {"status": None, "body": "null status"},
])
def test_missing_or_non_integer_status_fails_closed(tmp_path, result):
    ok, _ = _verify(tmp_path, result)
    assert ok is False


def test_bounds_are_honoured(tmp_path):
    ok, _ = _verify(tmp_path, {"status": 201, "body": ""}, args={"min": 200, "max": 200})
    assert ok is False
    ok, _ = _verify(tmp_path, {"status": 200, "body": ""}, args={"min": 200, "max": 200})
    assert ok is True


def test_unknown_policy_still_fails_closed(tmp_path):
    ok, _ = _verify(tmp_path, {"status": 200, "body": ""}, policy="http_ok_maybe")
    assert ok is False


# --------------------------------------------------------------------------
# registry authority
# --------------------------------------------------------------------------


def test_http_get_declares_a_semantic_default():
    from arion.capabilities.registry import SEMANTIC_VERIFICATION_POLICIES

    spec = HttpGetCapability().actions[0]
    assert spec.default_verification == {
        "policy": "http_status_ok", "args": {"min": 200, "max": 299},
    }
    assert spec.default_verification["policy"] in SEMANTIC_VERIFICATION_POLICIES


def test_model_plan_cannot_weaken_the_status_condition(tmp_path):
    engine = _engine(tmp_path, FakeTransport({}))
    try:
        schema = PlanSchema(
            version=PLAN_SCHEMA_VERSION, intent="fetch",
            steps=[StructuredStep(
                intent="fetch", capability="http.get", action="get",
                params={"url": URL},
                verification=VerificationPolicy("schema_keys", {"keys": ["status", "body"]}),
            )],
        )
        steps = PlanValidator(engine.registry).validate(schema)
        assert steps[0].verification.policy == "http_status_ok"
        assert steps[0].verification.args == {"min": 200, "max": 299}
        assert steps[0].guidance[-1]["kind"] == "verification_normalized"
        assert steps[0].guidance[-1]["requested"] == "schema_keys"
    finally:
        engine.close()


def test_other_capabilities_are_unaffected(tmp_path):
    """The rule is scoped to SEMANTIC registry defaults: a shape-only default
    still lets an explicit read-only policy through, and a `status` field in
    some other capability's result is not an HTTP status."""
    from arion.capabilities.registry import resolve_verification_policy

    spec = ActionSpec(
        name="query", description="q", required_scope="x:read",
        side_effects="read_only",
        default_verification={"policy": "schema_keys", "args": {"keys": ["status"]}},
    )
    policy, _, authority = resolve_verification_policy(
        spec, VerificationPolicy("non_empty"))
    assert (policy, authority) == ("non_empty", "explicit")


# --------------------------------------------------------------------------
# end to end
# --------------------------------------------------------------------------


def test_http_500_does_not_complete_the_goal(tmp_path):
    transport = FakeTransport({URL: HttpResponse(status=500, body="upstream failure")})
    engine = _engine(tmp_path, transport)
    try:
        goal = engine.submit_goal(f"fetch {URL}")
        final = engine.run_goal(goal.id)
        assert final.status.value != "completed"
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert task.status == TaskStatus.FAILED
        step = task.steps[0]
        assert step.status == StepStatus.FAILED
        # the response is retained for audit; it is simply not a success
        assert step.result["status"] == 500
        assert step.result["body"] == "upstream failure"
        assert step.verification.policy == "http_status_ok"
        assert step.attempts == step.max_attempts  # bounded retry, then failed
        kinds = [e.kind for e in engine.storage.list_events(task.id)]
        assert "verification.failed" in kinds
        assert "step.retrying" in kinds
        assert len(transport.calls) == step.max_attempts
        assert "goal.completed" not in [e.kind for e in engine.storage.list_events()]
    finally:
        engine.close()


def test_http_200_still_completes(tmp_path):
    transport = FakeTransport({URL: HttpResponse(status=200, body='{"ok":true}')})
    engine = _engine(tmp_path, transport)
    try:
        goal = engine.submit_goal(f"fetch {URL}")
        final = engine.run_goal(goal.id)
        assert final.status.value == "completed"
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert task.steps[0].status == StepStatus.SUCCEEDED
        assert task.steps[0].result["body"] == '{"ok":true}'
    finally:
        engine.close()


def test_transient_500_then_200_succeeds_on_retry(tmp_path):
    class Flaky:
        def __init__(self):
            self.calls = []

        def get(self, url, timeout, max_bytes):
            self.calls.append(url)
            if len(self.calls) == 1:
                return HttpResponse(status=503, body="try later")
            return HttpResponse(status=200, body="ok")

    transport = Flaky()
    engine = _engine(tmp_path, transport)
    try:
        task = engine.execute_goal(f"fetch {URL}")
        assert task.status == TaskStatus.COMPLETED
        assert task.steps[0].attempts == 2
        assert task.steps[0].result["status"] == 200
    finally:
        engine.close()


def test_capability_contract_is_unchanged_for_error_statuses():
    """A non-2xx answer is still returned by the capability (it is a parsed
    response); deciding what it means belongs to verification."""
    capability = HttpGetCapability(
        transport=FakeTransport({URL: HttpResponse(status=404, body="missing")}),
        allowed_origins={"https://allowed.example.invalid"},
    )
    result = capability.execute("get", {"url": URL})
    assert result["status"] == 404
    assert result["body"] == "missing"


def test_model_planner_http_plan_is_normalized_end_to_end(tmp_path):
    class Router:
        def generate(self, prompt, **kwargs):
            return "mock"

        def plan_structured(self, goal, capabilities, context):
            return PlanSchema(
                version=PLAN_SCHEMA_VERSION, intent=goal,
                steps=[StructuredStep(
                    intent="fetch", capability="http.get", action="get",
                    params={"url": URL},
                    verification=VerificationPolicy("schema_keys", {"keys": ["status"]}),
                )],
            )

    transport = FakeTransport({URL: HttpResponse(status=500, body="upstream failure")})
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir(exist_ok=True)
    planner = RealModelPlanner(Router(), fallback_enabled=False)
    engine = build_engine(
        tmp_path / "f04b.db", sandbox, planner=planner, policy=_policy(),
        model_config=OFFLINE,
    )
    engine.registry.register(HttpGetCapability(transport=transport))
    try:
        task = engine.execute_goal(f"fetch {URL}")
        assert task.status == TaskStatus.FAILED
        assert task.steps[0].verification.policy == "http_status_ok"
    finally:
        engine.close()
