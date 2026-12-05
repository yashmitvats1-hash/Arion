"""F02: a model plan must be able to implement the goal (issue #22).

A model-proposed plan used to be validated only structurally, so a model
that answered "rename source.txt to target.txt" with a read of source.txt
produced a plan that validated, executed and COMPLETED the goal with the
rename never done.

These tests pin the goal-level semantic validation (`goal_coverage`) wired
into RealModelPlanner: necessary conditions evaluated against the LIVE
registry - mutation coverage, dedicated-action coverage (rename/move, delete,
...), external-effect coverage.  They also pin what is deliberately NOT
decided (sufficiency), and that inspection goals are never refused.
"""

from __future__ import annotations

import pytest

from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.registry import ActionSpec, CapabilityRegistry
from arion.intelligence.errors import (
    ModelPlanError,
    PlanCapabilityValidationError,
)
from arion.intelligence.model_planner import RealModelPlanner
from arion.intelligence.plan_schema import (
    PLAN_SCHEMA_VERSION,
    PlanSchema,
    StructuredStep,
)
from arion.intelligence.planner import DeterministicPlanner
from arion.intelligence.router import DeterministicRouter
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.state.models import PlanStep, VerificationPolicy

FS = "filesystem:path"


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------


class _Capability:
    """Minimal registry-compatible capability with declared ActionSpecs."""

    def __init__(self, name: str, actions: list[ActionSpec]):
        self.name = name
        self.description = name
        self.actions = actions
        self.calls = 0

    def execute(self, action, params):
        self.calls += 1
        return {"ok": True}


def _action(name, side_effects="mutating", scope="custom:write", schema=None):
    return ActionSpec(
        name=name,
        description=name,
        required_scope=scope,
        side_effects=side_effects,
        reversible=True,
        idempotent=True,
        retry_safe=True,
        param_schema=schema,
    )


def _registry(tmp_path, extra: list[_Capability] | None = None) -> CapabilityRegistry:
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir(exist_ok=True)
    (sandbox / "source.txt").write_text("keep me", encoding="utf-8")
    reg = CapabilityRegistry()
    reg.register(FilesystemReadCapability(sandbox))
    for cap in extra or []:
        reg.register(cap)
    return reg


def _read(path="source.txt"):
    return StructuredStep(
        intent="read file", capability="filesystem.read", action="read",
        params={"path": path},
        verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
    )


def _step(capability, action, params=None, scope="custom:write"):
    return StructuredStep(
        intent=f"{capability}.{action}", capability=capability, action=action,
        params=params or {}, verification=VerificationPolicy("non_empty"),
    )


class _Router:
    def __init__(self, *steps: StructuredStep):
        self._steps = list(steps)
        self.calls = 0

    def generate(self, prompt, **kwargs):
        return "mock"

    def plan_structured(self, goal, capabilities, context):
        self.calls += 1
        return PlanSchema(version=PLAN_SCHEMA_VERSION, intent=goal, steps=list(self._steps))


def _plan(router, goal, registry, **kw):
    # Strict mode by default so the typed coverage refusal is what the test
    # observes; the fallback path has its own test below.
    kw.setdefault("fallback_enabled", False)
    planner = RealModelPlanner(router, **kw)
    return planner.plan(goal, "task-1", registry)


WRITE = _Capability("filesystem.write", [_action(
    "write", "mutating", "filesystem:write",
    {"path": {"type": "string", "required": True},
     "content": {"type": "string", "required": True}},
)])
MOVER = _Capability("filesystem.move", [_action(
    "rename", "mutating", "filesystem:write",
    {"source": {"type": "string", "required": True},
     "destination": {"type": "string", "required": True}},
)])
DELETER = _Capability("filesystem.delete", [_action(
    "unlink", "mutating", "filesystem:write",
    {"path": {"type": "string", "required": True}},
)])
MAILER = _Capability("mailer.send", [_action("send", "mutating", "mailer:send")])
RUNNER = _Capability("test.runner", [_action("run", "read_only", "test:run")])


# --------------------------------------------------------------------------
# the defect
# --------------------------------------------------------------------------


def test_model_read_plan_for_a_rename_goal_is_rejected(tmp_path):
    router = _Router(_read("source.txt"))
    with pytest.raises(PlanCapabilityValidationError) as exc:
        _plan(router, "rename source.txt to target.txt", _registry(tmp_path))
    assert exc.value.category == "capability_validation"
    assert "rename" in str(exc.value)
    assert "no step performs a mutating action" in str(exc.value)


def test_semantic_retry_budget_is_bounded(tmp_path):
    router = _Router(_read("source.txt"))
    with pytest.raises(PlanCapabilityValidationError):
        _plan(router, "rename source.txt to target.txt", _registry(tmp_path),
              semantic_max_retries=2)
    assert router.calls == 3  # one attempt + two semantic retries


def test_read_plus_write_cannot_impersonate_a_rename(tmp_path):
    """A rename implemented as read+write is a copy; it must not complete."""
    router = _Router(
        _read("source.txt"),
        _step("filesystem.write", "write", {"path": "target.txt", "content": "x"}),
    )
    with pytest.raises(PlanCapabilityValidationError) as exc:
        _plan(router, "rename source.txt to target.txt", _registry(tmp_path, [WRITE]))
    assert "no step uses a registered action that can perform it" in str(exc.value)


def test_empty_write_cannot_impersonate_a_delete(tmp_path):
    router = _Router(_step("filesystem.write", "write", {"path": "old.txt", "content": ""}))
    with pytest.raises(PlanCapabilityValidationError) as exc:
        _plan(router, "delete old.txt", _registry(tmp_path, [WRITE]))
    assert "no step uses a registered action that can perform it" in str(exc.value)


def test_write_goal_with_a_read_only_plan_is_rejected(tmp_path):
    router = _Router(_read("notes.txt"))
    with pytest.raises(PlanCapabilityValidationError) as exc:
        _plan(router, "write notes.txt", _registry(tmp_path, [WRITE]))
    assert "no step performs a mutating action" in str(exc.value)


def test_external_effect_goal_with_a_read_only_plan_is_rejected(tmp_path):
    router = _Router(_read("report.md"))
    with pytest.raises(PlanCapabilityValidationError) as exc:
        _plan(router, "send the report to ops", _registry(tmp_path, [MAILER]))
    assert "every step is declared read-only" in str(exc.value)


def test_run_goal_with_a_read_only_plan_is_rejected(tmp_path):
    router = _Router(_read("tests/test_x.py"))
    with pytest.raises(PlanCapabilityValidationError):
        _plan(router, "run tests/test_x.py", _registry(tmp_path, [RUNNER]))


# --------------------------------------------------------------------------
# positive controls: plans that can implement the goal are accepted
# --------------------------------------------------------------------------


def test_rename_with_a_registered_rename_action_is_accepted(tmp_path):
    router = _Router(_step(
        "filesystem.move", "rename",
        {"source": "source.txt", "destination": "target.txt"},
    ))
    steps = _plan(router, "rename source.txt to target.txt", _registry(tmp_path, [MOVER]))
    assert [(s.capability, s.action) for s in steps] == [("filesystem.move", "rename")]
    assert steps[0].scope == "filesystem:write"  # registry authority, not the model


def test_copy_as_read_plus_write_is_accepted(tmp_path):
    router = _Router(
        _read("a.txt"),
        _step("filesystem.write", "write", {"path": "b.txt", "content": "x"}),
    )
    steps = _plan(router, "copy a.txt to b.txt", _registry(tmp_path, [WRITE]))
    assert len(steps) == 2


def test_delete_with_a_registered_delete_action_is_accepted(tmp_path):
    router = _Router(_step("filesystem.delete", "unlink", {"path": "old.txt"}))
    steps = _plan(router, "delete old.txt", _registry(tmp_path, [DELETER]))
    assert [s.action for s in steps] == ["unlink"]


def test_write_goal_with_a_mutating_plan_is_accepted(tmp_path):
    router = _Router(_step("filesystem.write", "write", {"path": "notes.txt", "content": "x"}))
    steps = _plan(router, "write notes.txt", _registry(tmp_path, [WRITE]))
    assert [s.capability for s in steps] == ["filesystem.write"]


def test_external_effect_goal_with_an_effectful_step_is_accepted(tmp_path):
    router = _Router(_read("report.md"), _step("mailer.send", "send", {"to": "ops"}))
    steps = _plan(router, "send the report to ops", _registry(tmp_path, [MAILER]))
    assert len(steps) == 2


def test_run_goal_with_a_run_action_is_accepted_even_when_read_only(tmp_path):
    """A read-only `run` capability is not falsely refused."""
    router = _Router(_step("test.runner", "run", {"target": "tests/test_x.py"}))
    steps = _plan(router, "run tests/test_x.py", _registry(tmp_path, [RUNNER]))
    assert [s.capability for s in steps] == ["test.runner"]


@pytest.mark.parametrize("goal, path", [
    ("read notes.txt", "notes.txt"),
    ("summarize this repository", "notes.txt"),
    ("inspect this repository", "notes.txt"),
    ("inspect git history of this repository", "notes.txt"),
    # FS-2: a goal that names a resource needs a plan for THAT resource; the
    # plan below therefore reads the path the goal names.
    ("show the change log in docs/CHANGELOG.md", "docs/CHANGELOG.md"),
    ("what changed in the last release", "notes.txt"),
    ("what has been changed in the last release", "notes.txt"),
    ("which files were deleted", "notes.txt"),
    ("show the files that were deleted from notes.txt", "notes.txt"),
    ("summarize the report, updated last week", "notes.txt"),
    ("show the latest commit, merged yesterday", "notes.txt"),
])
def test_inspection_goals_are_never_refused(tmp_path, goal, path):
    router = _Router(_read(path))
    steps = _plan(router, goal, _registry(tmp_path, [WRITE]))
    assert steps


def test_inspection_goal_with_a_mutating_step_is_not_refused(tmp_path):
    """Documented residual: coverage is a NECESSARY condition, not
    sufficiency - a model that mutates for an inspection goal still passes
    here (authorization and the mutation machinery still govern execution)."""
    router = _Router(_read("notes.txt"),
                     _step("filesystem.write", "write", {"path": "x.txt", "content": "x"}))
    steps = _plan(router, "summarize this repository", _registry(tmp_path, [WRITE]))
    assert len(steps) == 2


# --------------------------------------------------------------------------
# FS-2: a plan for other resources is not the goal's implementation
# --------------------------------------------------------------------------


def test_plan_for_another_resource_is_rejected(tmp_path):
    """Reading other.txt is not an implementation of 'read notes.txt'."""
    router = _Router(_read("other.txt"))
    with pytest.raises(PlanCapabilityValidationError, match="names 'notes.txt'"):
        _plan(router, "read notes.txt", _registry(tmp_path))


def test_plan_that_reads_the_named_resource_is_accepted(tmp_path):
    router = _Router(_read("notes.txt"))
    assert _plan(router, "read notes.txt", _registry(tmp_path))


def test_every_named_resource_must_be_acted_on(tmp_path):
    router = _Router(_read("a.txt"))
    with pytest.raises(PlanCapabilityValidationError, match="names 'b.txt'"):
        _plan(router, "read a.txt and b.txt", _registry(tmp_path))


def test_plan_for_a_child_of_a_named_directory_is_accepted(tmp_path):
    router = _Router(_read("docs/guide.md"))
    assert _plan(router, "summarize docs/", _registry(tmp_path))


def test_a_listing_of_the_containing_directory_covers_a_named_path(tmp_path):
    router = _Router(StructuredStep(
        intent="list archive", capability="filesystem.read", action="list",
        params={"path": "archive"}, verification=VerificationPolicy("non_empty"),
    ))
    assert _plan(router, "is archive/notes.txt present?", _registry(tmp_path))


def test_a_negated_resource_is_not_required(tmp_path):
    router = _Router(_read("notes.txt"))
    assert _plan(router, "read notes.txt without touching .env", _registry(tmp_path))


def test_an_action_that_declares_no_resource_leaves_the_plan_undecided(tmp_path):
    """Documented limit: the registry does not say what `mailer.send` touches,
    so it is not held against the plan."""
    router = _Router(_read("other.txt"), _step("mailer.send", "send", {"to": "ops"}))
    assert _plan(router, "read notes.txt", _registry(tmp_path, [MAILER]))


FETCHER = _Capability("http.get", [ActionSpec(
    name="get", description="get", required_scope="http:get",
    side_effects="read_only", reversible=True, idempotent=True, retry_safe=True,
    resource_kind="url", resource_param="url",
    param_schema={"url": {"type": "string", "required": True}},
)])


def test_plan_fetching_another_url_is_rejected(tmp_path):
    router = _Router(_step("http.get", "get", {"url": "https://b.example.invalid/other"}))
    with pytest.raises(PlanCapabilityValidationError, match="a.example.invalid/data"):
        _plan(router, "fetch https://a.example.invalid/data", _registry(tmp_path, [FETCHER]))


def test_plan_fetching_the_named_url_is_accepted(tmp_path):
    router = _Router(_step("http.get", "get", {"url": "https://a.example.invalid/data/"}))
    assert _plan(router, "fetch https://a.example.invalid/data", _registry(tmp_path, [FETCHER]))


# direct unit tests of the coverage check
# --------------------------------------------------------------------------


def _plan_step(capability, action, index=0):
    return PlanStep(index=index, intent="x", capability=capability, action=action,
                    scope="s", params={}, verification=VerificationPolicy("non_empty"))


def test_check_goal_coverage_is_a_noop_without_a_covered_request(tmp_path):
    from arion.intelligence.goal_coverage import check_goal_coverage

    check_goal_coverage("read notes.txt", [_plan_step("filesystem.read", "read")],
                        _registry(tmp_path))


def test_check_goal_coverage_rejects_an_unresolvable_plan(tmp_path):
    from arion.intelligence.goal_coverage import check_goal_coverage

    with pytest.raises(PlanCapabilityValidationError, match="no registered action"):
        check_goal_coverage("delete old.txt", [_plan_step("nope.cap", "nope")],
                            _registry(tmp_path))


# --------------------------------------------------------------------------
# fallback + deterministic router parity
# --------------------------------------------------------------------------


def test_deterministic_router_refuses_an_unsupported_intent(tmp_path):
    router = DeterministicRouter(DeterministicPlanner())
    catalog = [{"name": "filesystem.read"}]
    with pytest.raises(ModelPlanError, match="not decomposable by DeterministicRouter"):
        router.plan_structured("rename a.txt to b.txt", catalog, {})
    with pytest.raises(ModelPlanError, match="not decomposable by DeterministicRouter"):
        router.plan_structured("delete a.txt", catalog, {})
    # inspection still plans
    schema = router.plan_structured("read a.txt", catalog, {})
    assert schema.steps[0].capability == "filesystem.read"


class _RecordingEvents:
    def __init__(self):
        self.events = []

    def emit(self, event):
        self.events.append(event)


def test_coverage_refusal_is_audited_as_capability_validation(tmp_path):
    router = _Router(_read("source.txt"))
    events = _RecordingEvents()
    with pytest.raises(PlanCapabilityValidationError):
        _plan(router, "rename source.txt to target.txt", _registry(tmp_path),
              events=events)
    kinds = [e.kind for e in events.events]
    assert kinds.count("planning.requested") == 1
    assert kinds.count("plan.validation.failed") == 1
    assert "plan.validation.passed" not in kinds
    assert "model.fallback" not in kinds  # strict mode: no silent fallback
    failed = [e for e in events.events if e.kind == "plan.validation.failed"][0]
    assert failed.success is False
    assert failed.detail["category"] == "capability_validation"


def test_fallback_does_not_complete_a_rename_goal(tmp_path):
    """fallback_enabled=True: the bad model plan is rejected, the
    deterministic fallback refuses the rename too, and planning fails."""
    router = _Router(_read("source.txt"))
    with pytest.raises(ValueError, match="not decomposable by DeterministicPlanner"):
        _plan(router, "rename source.txt to target.txt", _registry(tmp_path),
              fallback_enabled=True)


# --------------------------------------------------------------------------
# end to end
# --------------------------------------------------------------------------


def _engine(tmp_path, router, fallback_enabled=False):
    """The bootstrap wiring used by the issue-#22 repro script (goal manager,
    memory and event sinks included), with a model planner under test."""
    from types import SimpleNamespace

    from arion.bootstrap import build_engine

    sandbox = tmp_path / "sandbox"
    sandbox.mkdir(exist_ok=True)
    (sandbox / "source.txt").write_text("keep me", encoding="utf-8")
    planner = RealModelPlanner(router, fallback_enabled=fallback_enabled)
    engine = build_engine(
        tmp_path / "f02.db", tmp_path / "sandbox", planner=planner,
        policy=ResourcePolicy(
            allowed_scopes={"filesystem:read", "git:read"},
            boundaries={FS: RelativePathBoundary()},
            risk_deny={"high"}, risk_approve={"medium"},
        ),
        model_config=SimpleNamespace(
            enabled=False, fallback_enabled=False, reflection_enabled=False,
        ),
    )
    return engine, engine.storage


def test_end_to_end_model_rename_goal_does_not_complete(tmp_path):
    router = _Router(_read("source.txt"))
    engine, storage = _engine(tmp_path, router)
    try:
        goal = engine.submit_goal("rename source.txt to target.txt")
        final = engine.run_goal(goal.id)
        assert final.status.value != "completed"
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert task.status.value == "failed"
        assert "planning failed" in (task.error or "")
        assert "cannot implement the goal" in (task.error or "")
        assert task.steps == []
        assert (tmp_path / "sandbox" / "source.txt").read_text(encoding="utf-8") == "keep me"
        assert not (tmp_path / "sandbox" / "target.txt").exists()
        kinds = [e.kind for e in storage.list_events()]
        assert "capability.executed" not in kinds
        assert "plan.produced" not in kinds  # no plan was ever published
    finally:
        engine.close()


def test_end_to_end_inspection_goal_still_completes(tmp_path):
    router = _Router(_read("source.txt"))
    engine, storage = _engine(tmp_path, router)
    try:
        task = engine.execute_goal("read source.txt")
        assert task.status.value == "completed"
        assert task.steps[0].result["content"] == "keep me"
    finally:
        engine.close()
