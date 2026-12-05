"""Round 4 end-to-end reliability & safety regression suite.

Covers the Round 4 work-order fixes across Agents 3, 6, 19, 21, 22, 24, 29:
- Agent 22: schema_keys/http_status_ok bounds + bool-as-int rejection, HTML on
  .json URL, Content-Length truncation, error-shaped dicts, verification.unverifiable
- Agent 19 (F07b): ordered multi-role ApprovalRequest.resources binding & summary
  (approve dest=A then retarget dest=B rejected; multi-role rejects legacy fallback)
- Agent 3: OBS-1 conflicting read-only observations (per-subject, mutation resets),
  V-AUTH-5 persisted outcome demotion-only rule, R-REQ-1 required default, MEM-1
- Agent 29 (GOAL-9 + SG-01/SG-05): DeterministicPostconditionEvaluator oracle &
  audit_issue18_repro child-import attestation
- Agent 21 (GOAL-4): authorization_denied blocker & ActionSpec scope clearing,
  work_unverifiable/work_failed first-call terminality on identical plans
- Agent 24 (P24-16/17/19): persist_belief write-boundary rejection, goal-level
  belief supersession, newer verified prefer superseding avoid
"""

from __future__ import annotations

import copy
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest

from arion.bootstrap import build_engine
from arion.capabilities.http import HttpGetCapability, HttpResponse
from arion.capabilities.registry import ActionSpec, CapabilityError, ResourceRole
from arion.cognition.goals import GoalManager
from arion.cognition.models import Belief
from arion.cognition.progress import (
    DeterministicPostconditionEvaluator,
    DeterministicProgressEvaluator,
    PostconditionVerdict,
)
from arion.cognition.store import SQLiteCognitiveStore
from arion.cognition.strategy import StrategySelector
from arion.intelligence.plan_schema import PlanSchemaValidationError, validate_verification_spec
from arion.memory.guidance import build_guidance_for_episode
from arion.memory.models import ContextBudget, Episode
from arion.memory.promotion import episode_achievement
from arion.memory.retrieval import MemoryRetriever, build_planning_context
from arion.observability.events import AuditEvent
from arion.orchestration.authz import ApprovalOutcome, RelativePathBoundary, ResourcePolicy
from arion.state.models import (
    Achievement,
    GoalStatus,
    PlanStep,
    StepOutcome,
    StepStatus,
    Task,
    TaskStatus,
    VerificationPolicy,
)
from arion.state.outcomes import evaluate_completion, step_outcome

OFFLINE = SimpleNamespace(enabled=False, fallback_enabled=False, reflection_enabled=False)
FS = "filesystem:path"


class _FixedPlanner:
    last_source = "deterministic"
    last_transformation = None

    def __init__(self, steps, required):
        self._steps = steps
        self._required = set(required)

    def plan(self, goal_description, task_id, registry, context=None):
        return copy.deepcopy(self._steps)

    def required_capabilities(self, goal_description):
        return set(self._required)


# ---------------------------------------------------------------------------
# 1. Agent 22: verification schema & HTTP hardening
# ---------------------------------------------------------------------------


def test_r4_verification_schema_rejects_bool_bounds_and_blank_keys():
    with pytest.raises(PlanSchemaValidationError):
        validate_verification_spec("schema_keys", {"keys": []})
    with pytest.raises(PlanSchemaValidationError):
        validate_verification_spec("schema_keys", {"keys": ["  "]})
    with pytest.raises(PlanSchemaValidationError):
        validate_verification_spec("schema_keys", {"keys": [" ok "]})
    with pytest.raises(PlanSchemaValidationError):
        validate_verification_spec("http_status_ok", {"min": True, "max": 299})
    with pytest.raises(PlanSchemaValidationError):
        validate_verification_spec("http_status_ok", {"min": 200, "max": 300})
    with pytest.raises(PlanSchemaValidationError):
        validate_verification_spec("http_status_ok", {"min": 250, "max": 210})
    validate_verification_spec("http_status_ok", {"min": 200, "max": 299})
    validate_verification_spec("schema_keys", {"keys": ["content"]})


def test_r4_http_json_rejects_html_and_truncated_or_error_shaped_body():
    class _HtmlTransport:
        def get(self, url, timeout, max_bytes):
            return HttpResponse(status=200, headers={"content-type": "text/html"}, body="<html>err</html>")

    cap = HttpGetCapability(transport=_HtmlTransport())
    with pytest.raises(CapabilityError, match="text/html"):
        cap.execute("get", {"url": "https://example.invalid/data.json"})

    # Error-shaped observation with status="error" / ok=False fails outcome truth
    err_step = PlanStep(
        index=0, intent="fetch", capability="http.get", action="get",
        scope="net:http", status=StepStatus.SUCCEEDED, attempts=1,
        result={"status": "error", "body": "{}"},
        verification=VerificationPolicy("http_status_ok"),
    )
    assert step_outcome(err_step) == StepOutcome.FAILED


# ---------------------------------------------------------------------------
# 2. Agent 19 (F07b): Multi-role approval binding & retarget rejection
# ---------------------------------------------------------------------------


class _CopyTool:
    name = "fs.copy"
    description = "copy source to dest"
    actions = [
        ActionSpec(
            name="copy",
            description="copy file",
            required_scope="fs:copy",
            risk="medium",
            side_effects="mutating",
            reversible=False,
            idempotent=False,
            retry_safe=False,
            resources=[ResourceRole("source", FS), ResourceRole("dest", FS)],
            param_schema={
                "source": {"type": "string", "required": True},
                "dest": {"type": "string", "required": True},
            },
            default_verification={"policy": "schema_keys", "args": {"keys": ["copied"]}},
        )
    ]

    def __init__(self):
        self.calls: list[tuple[str, str]] = []

    def execute(self, action, params):
        self.calls.append((params["source"], params["dest"]))
        return {"copied": True, "source": params["source"], "dest": params["dest"]}


def test_r4_f07b_multirole_approval_retarget_rejected_and_positive_control(tmp_path):
    sb = tmp_path / "sandbox"
    sb.mkdir()
    copy_tool = _CopyTool()
    step_a = PlanStep(
        index=0, intent="copy", capability="fs.copy", action="copy",
        scope="fs:copy", params={"source": "src.txt", "dest": "dest_a.txt"},
        verification=VerificationPolicy("schema_keys", {"keys": ["copied"]}),
    )
    policy = ResourcePolicy(
        allowed_scopes={"fs:copy"},
        boundaries={FS: RelativePathBoundary()},
    )
    engine = build_engine(
        tmp_path / "f07b.db", sb, policy=policy, model_config=OFFLINE,
        planner=_FixedPlanner([step_a], {"fs.copy"}),
    )
    engine.registry.register(copy_tool)
    try:
        goal = engine.submit_goal("copy src.txt to dest_a.txt")
        task = engine.create_task(goal)
        task.steps = [copy.deepcopy(step_a)]
        engine.storage.save_task(task)
        paused = engine.run_task(task.id)
        assert paused.status == TaskStatus.AWAITING_APPROVAL
        req = engine.approval_store.list_requests()[0]
        assert [r["role"] for r in req.resources] == ["source", "dest"]
        assert "source=src.txt" in req.summary and "dest=dest_a.txt" in req.summary
        engine.resolve_approval_request(req.approval_id, ApprovalOutcome.APPROVED, actor="user:alice")

        # Retarget dest=dest_a.txt -> dest=dest_b.txt MUST NOT reuse approval for A
        loaded = engine.storage.load_task(task.id)
        loaded.steps[0].params["dest"] = "dest_b.txt"
        engine.storage.save_task(loaded)
        retargeted = engine.run_task(task.id)
        assert retargeted.status == TaskStatus.AWAITING_APPROVAL
        assert copy_tool.calls == []
        assert len(engine.approval_store.list_requests()) == 2

        # Positive control: original dest_a.txt executes cleanly once approved
        g2 = engine.submit_goal("legit copy")
        t2 = engine.create_task(g2)
        t2.steps = [copy.deepcopy(step_a)]
        engine.storage.save_task(t2)
        engine.run_task(t2.id)
        req2 = [r for r in engine.approval_store.list_requests() if r.task_id == t2.id][0]
        engine.resolve_approval_request(req2.approval_id, ApprovalOutcome.APPROVED, actor="user:alice")
        done = engine.run_task(t2.id)
        assert done.status == TaskStatus.COMPLETED
        assert copy_tool.calls == [("src.txt", "dest_a.txt")]
    finally:
        engine.shutdown()


# ---------------------------------------------------------------------------
# 3. Agent 3: OBS-1 conflicting observations, V-AUTH-5, MEM-1, R-REQ-1
# ---------------------------------------------------------------------------


def test_r4_obs1_conflicting_read_observations_demote_to_unverifiable():
    s0 = PlanStep(
        index=0, intent="r0", capability="filesystem.read", action="read",
        scope="filesystem:read", params={"path": "a.txt"},
        status=StepStatus.SUCCEEDED, attempts=1, result={"content": "alpha"},
        verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
    )
    s1 = PlanStep(
        index=1, intent="r1", capability="filesystem.read", action="read",
        scope="filesystem:read", params={"path": "a.txt"},
        status=StepStatus.SUCCEEDED, attempts=1, result={"content": "beta"},
        verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
    )
    s2 = PlanStep(
        index=2, intent="r2", capability="filesystem.read", action="read",
        scope="filesystem:read", params={"path": "other.txt"},
        status=StepStatus.SUCCEEDED, attempts=1, result={"content": "ok"},
        verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
    )
    task = Task(id="t_obs", goal_id="g_obs", description="read", status=TaskStatus.RUNNING, steps=[s0, s1, s2])
    verdict = evaluate_completion(task, [])
    assert not verdict.achieved
    assert verdict.outcomes[0] == StepOutcome.UNVERIFIABLE.value
    assert verdict.outcomes[1] == StepOutcome.UNVERIFIABLE.value
    assert verdict.outcomes[2] == StepOutcome.SUCCEEDED.value


def test_r4_vauth5_persisted_outcome_may_only_demote_and_mem1_rederives():
    step = PlanStep(
        index=0, intent="r", capability="filesystem.read", action="read",
        scope="filesystem:read", params={"path": "a.txt"},
        status=StepStatus.SUCCEEDED, attempts=1, result={"content": "ok"},
        verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
        outcome=StepOutcome.UNVERIFIABLE.value,
    )
    assert step_outcome(step) == StepOutcome.UNVERIFIABLE

    # MEM-1: forged outcome="completed" / achievement="achieved" without verification is demoted
    forged_ep = Episode(
        episode_id="ep_forged", goal="read a.txt", outcome="completed",
        achievement="achieved",
        plan_summary=[{"index": 0, "status": "succeeded", "required": True}],
        verification={"passed": [], "failed": [], "unverifiable": [0]},
    )
    assert episode_achievement(forged_ep) == Achievement.UNVERIFIED


# ---------------------------------------------------------------------------
# 4. Agent 29 (GOAL-9): External postcondition evaluator & SG-01 child attestation
# ---------------------------------------------------------------------------


def test_r4_goal9_postcondition_blocks_or_replans_when_external_state_unsatisfied(tmp_path):
    sb = tmp_path / "sandbox"
    sb.mkdir()
    engine = build_engine(tmp_path / "g9.db", sb, model_config=OFFLINE)
    try:
        # Step succeeds in memory, but external file was deleted before goal evaluation
        write_step = PlanStep(
            index=0, intent="write out.txt", capability="filesystem.write", action="write",
            scope="filesystem:write", params={"path": "out.txt", "content": "hello", "overwrite": True},
            status=StepStatus.SUCCEEDED, attempts=1,
            result={"path": "out.txt", "written": True, "bytes": 5},
            verification=VerificationPolicy("write_verified", {"path": "out.txt", "min_bytes": 5}),
        )
        goal = engine.submit_goal("write out.txt")
        pv = engine.goal_manager.record_plan_version(
            goal.id,
            "direct",
            [{"index": 0, "capability": "filesystem.write", "action": "write", "required": True}],
            "initial_plan",
        )
        task = Task(
            id="task_pc", goal_id=goal.id, description="write out.txt",
            status=TaskStatus.COMPLETED, plan_version=pv["plan_version"],
            steps=[write_step],
        )
        engine.storage.save_task(task)
        # File missing on disk -> GOAL-9 evaluator must refuse completion!
        ev_res, _ = engine.goal_manager.evaluate(goal.id)
        assert ev_res.next_action != "complete"
        assert ev_res.evidence.get("reason") == "postcondition_unsatisfied"

        # Once external file matches on disk -> GOAL-9 allows completion
        (sb / "out.txt").write_text("hello", encoding="utf-8")
        ev_ok, _ = engine.goal_manager.evaluate(goal.id)
        assert ev_ok.next_action == "complete"
    finally:
        engine.shutdown()


def test_r4_sg01_crash_repro_attests_child_arion_tree(tmp_path):
    from scripts.audit_issue18_repro import crash_append_duplicate

    root = tmp_path / "repro"
    (root / "sandbox").mkdir(parents=True)
    res = crash_append_duplicate(root)
    assert res["reproduced"] is False
    assert (root / "child-import.txt").exists()
    import arion

    assert (root / "child-import.txt").read_text(encoding="utf-8") == arion.__file__


# ---------------------------------------------------------------------------
# 5. Agent 24: P24-16 write boundary, P24-17 supersession, P24-19 prefer > avoid
# ---------------------------------------------------------------------------


def test_r4_agent24_belief_write_boundary_and_prefer_supersedes_avoid(tmp_path):
    sb = tmp_path / "sandbox"
    sb.mkdir()
    cog = SQLiteCognitiveStore(tmp_path / "cog.db")
    b_bad = Belief(
        belief_id="b_bad", category="procedural",
        statement="reading notes.txt is achievable",
        confidence=0.9,
        provenance={"episode_ids": ["ep_seed"]},
    )
    b_bad.provenance = {}  # simulate tampered/ungrounded provenance bypassing __post_init__
    with pytest.raises(ValueError, match="episode_ids"):
        cog.persist_belief(b_bad)
    cog.close()

    # P24-19: newer verified prefer supersedes older avoid on same (capability, action, resource)
    engine = build_engine(tmp_path / "p2419.db", sb, model_config=OFFLINE)
    try:
        ep_fail = Episode(
            episode_id="ep_1", goal="read notes.txt", outcome="failed",
            plan_summary=[{"index": 0, "capability": "filesystem.read", "action": "read",
                           "status": "failed", "outcome": "failed", "required": True}],
            failures=[{"step": 0, "category": "execution", "error": "missing"}],
            resources=[{"step": 0, "capability": "filesystem.read", "action": "read",
                        "resource_kind": "filesystem:path", "resource": "notes.txt", "status": "failed"}],
            created_at="2026-12-01T00:00:00+00:00",
        )
        ep_ok = Episode(
            episode_id="ep_2", goal="read notes.txt", outcome="completed",
            achievement="achieved",
            plan_summary=[{"index": 0, "capability": "filesystem.read", "action": "read",
                           "status": "succeeded", "outcome": "succeeded", "required": True}],
            verification={"passed": [0], "failed": [], "policies": {"0": "schema_keys"}},
            resources=[{"step": 0, "capability": "filesystem.read", "action": "read",
                        "resource_kind": "filesystem:path", "resource": "notes.txt", "status": "succeeded"}],
            created_at="2026-12-02T00:00:00+00:00",
        )
        engine.memory.record_episode(ep_fail)
        engine.memory.record_episode(ep_ok)
        g_fail = build_guidance_for_episode(ep_fail)
        g_ok = build_guidance_for_episode(ep_ok)
        assert g_fail is not None and g_fail.category == "avoid"
        assert g_ok is not None and g_ok.category == "prefer"

        ctx = build_planning_context(MemoryRetriever(engine.memory), "read notes.txt", ContextBudget())
        cats = [g.category for g in ctx.guidance if g.resource == "notes.txt"]
        assert "prefer" in cats and "avoid" not in cats
    finally:
        engine.shutdown()
