"""End-to-end regression gates for false-success and memory reliability.

Central question:
    Can Arion incorrectly believe it completed a task, retain that belief,
    and then make future decisions based on it?

This suite exercises the real orchestration + authorization + verification +
memory + cognition + planning-context pipeline (`build_engine` / `ArionEngine`,
real SQLite stores, no LLM / network) across all 15 Round-2.2 regression cases:

  1. All required steps skipped (+ unsupported rename refusal)
  2. Some required steps skipped
  3. Optional skip with all required steps successfully verified
  4. Authorization denial followed by replanning
  5. Capability failure followed by replanning (+ no policy-denial mislabeling)
  6. HTTP 500 with syntactically valid response body
  7. Unverifiable outcome (mutating refusal + non-finite observation)
  8. Interrupted execution before a required step + restart
  9. Crash/recovery producing an IN_DOUBT result
 10. Conflicting terminal outcomes across repeated attempts
 11. Existing poisoned positive guidance influencing future planning
 12. Later genuine success updating evidence without erasing historical failures
 13. Memory disabled versus enabled parity
 14. Process restart and recovery (clean resume & recovery-required persistence)
 15. Multi-cycle execution where an earlier failure leads to a later skip
"""

from __future__ import annotations

import math
import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from arion.bootstrap import build_engine
from arion.capabilities.http import FakeTransport, HttpGetCapability, HttpResponse, UrlBoundary
from arion.capabilities.registry import ActionSpec
from arion.intelligence.model_planner import RealModelPlanner
from arion.intelligence.plan_schema import PlanSchema
from arion.memory.guidance import DeterministicMemoryGuidance
from arion.memory.models import Episode
from arion.memory.reflector import DeterministicReflector
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.state.models import (
    GoalStatus,
    PlanStep,
    StepOutcome,
    StepStatus,
    TaskStatus,
    VerificationPolicy,
    classify_step_outcome,
)


def _latest_task(engine, goal_id: str):
    tasks = [t for t in engine.storage.list_tasks() if t.goal_id == goal_id]
    if not tasks:
        raise AssertionError(f"no task persisted for goal {goal_id}")
    return tasks[-1]


class TestFalseSuccessAndMemoryReliability(unittest.TestCase):
    """Permanent end-to-end regression gates proving skipped/denied/failed/
    unverified/in-doubt/not-run work cannot become validated success or
    reliable positive knowledge."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self._tmp.name)
        self.sandbox = self.tmp_path / "repo"
        self.sandbox.mkdir()
        (self.sandbox / "source.txt").write_text("hello arion\n", encoding="utf-8")
        (self.sandbox / "notes.txt").write_text("notes\n", encoding="utf-8")
        self.db_path = str(self.tmp_path / "arion.db")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    # ------------------------------------------------------------------ #
    # Case 1 & 15: All required steps skipped / multi-cycle failure -> skip
    # ------------------------------------------------------------------ #

    def test_case01_15_all_required_steps_skipped_cannot_complete_or_poison_memory(self) -> None:
        """Cycle 1 fails on missing.txt -> Cycle 2 replans and skips
        missing.txt (required=True) -> task/goal MUST NOT complete, MUST NOT
        record Episode(outcome='completed'), MUST NOT emit 'achievable' or
        'prefer' into Cycle 3 planning."""
        engine = build_engine(db_path=self.db_path, sandbox_root=str(self.sandbox))
        try:
            g1 = engine.run_goal(engine.submit_goal("read missing.txt").id)
            self.assertNotEqual(g1.status, GoalStatus.COMPLETED)

            (self.sandbox / "source.txt").unlink()
            (self.sandbox / "notes.txt").unlink()

            # Cycle 2 on a fresh goal or replanning on the same goal both skip missing.txt
            g2 = engine.run_goal(g1.id)
            t2 = _latest_task(engine, g1.id)
            ep2 = engine.memory.get_episode_by_task(t2.id)
            beliefs2 = engine.cognition.cognition.list_beliefs()
            outcomes2 = engine.cognition.cognition.list_strategy_outcomes(goal_id=g1.id)

            self.assertTrue(all(s.status == StepStatus.SKIPPED for s in t2.steps))
            self.assertEqual(t2.status, TaskStatus.FAILED)
            self.assertNotEqual(g2.status, GoalStatus.COMPLETED)
            self.assertEqual(ep2.outcome, "failed")
            self.assertFalse(any("achievable" in b.statement for b in beliefs2))
            self.assertFalse(any(o["outcome"] == "succeeded" for o in outcomes2))

            g3 = engine.submit_goal("read missing.txt")
            t3 = engine.create_task(g3)
            ctx3 = engine._build_planning_context(t3)
            self.assertFalse(
                any(g.category == "prefer" and g.resource == "missing.txt" for g in ctx3.guidance)
            )
        finally:
            engine.shutdown()

    def test_case01b_unsupported_intent_cannot_complete_as_read_and_contaminate_memory(self) -> None:
        """'rename source.txt to target.txt' has no move capability. Planner
        must refuse falling back to read (both memory=True and memory=False)."""
        engine = build_engine(db_path=self.db_path, sandbox_root=str(self.sandbox))
        try:
            goal = engine.run_goal(engine.submit_goal("rename source.txt to target.txt").id)
            task = _latest_task(engine, goal.id)
            episode = engine.memory.get_episode_by_task(task.id)
            beliefs = engine.cognition.cognition.list_beliefs()

            self.assertNotEqual(goal.status, GoalStatus.COMPLETED)
            self.assertEqual(task.status, TaskStatus.FAILED)
            self.assertFalse((self.sandbox / "target.txt").exists())
            self.assertTrue(episode is None or episode.outcome != "completed")
            self.assertFalse(any("achievable" in b.statement for b in beliefs))
        finally:
            engine.shutdown()

    # ------------------------------------------------------------------ #
    # Case 2: Some required steps skipped
    # ------------------------------------------------------------------ #

    def test_case02_some_required_steps_skipped_cannot_complete_task_as_full_success(self) -> None:
        """When step 0 (required=True) is SKIPPED and step 1 succeeds, the
        task and episode must NOT be recorded as completed."""
        engine = build_engine(db_path=self.db_path, sandbox_root=str(self.sandbox))
        try:
            goal = engine.submit_goal("read two required files")
            task = engine.create_task(goal)
            s0 = PlanStep(
                index=0,
                intent="required missing read",
                capability="filesystem.read",
                action="read",
                scope="filesystem:read",
                params={"path": "missing.txt"},
                verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
                required=True,
            )
            s0.status = StepStatus.SKIPPED
            s0.skipped_reason = "skipped required work"
            s1 = PlanStep(
                index=1,
                intent="read notes",
                capability="filesystem.read",
                action="read",
                scope="filesystem:read",
                params={"path": "notes.txt"},
                verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
                required=True,
            )
            task.steps = [s0, s1]
            engine.storage.save_task(task)
            engine.goal_manager.record_plan_version(
                goal.id, "direct", [s0.to_dict(), s1.to_dict()], reason="initial_plan"
            )
            task.plan_version = 1
            engine.storage.save_task(task)

            res = engine.run_task(task.id)
            ep = engine.memory.get_episode_by_task(task.id)
            prog, _ = engine.goal_manager.evaluate(goal.id)
            self.assertEqual(res.status, TaskStatus.FAILED)
            self.assertEqual(ep.outcome, "failed")
            self.assertNotEqual(prog.next_action, "complete")
        finally:
            engine.shutdown()

    # ------------------------------------------------------------------ #
    # Case 3: Optional step skipped while all required steps succeed
    # ------------------------------------------------------------------ #

    def test_case03_optional_skip_with_required_work_verified_completes_cleanly(self) -> None:
        """Explicitly optional step (required=False) may be SKIPPED while all
        required steps execute and pass verification; task/goal complete and
        only the executed required resource gets 'prefer'."""
        engine = build_engine(db_path=self.db_path, sandbox_root=str(self.sandbox))
        try:
            goal = engine.submit_goal("read required notes and optional missing")
            task = engine.create_task(goal, plan_version=1)
            s0 = PlanStep(
                index=0,
                intent="optional extra read",
                capability="filesystem.read",
                action="read",
                scope="filesystem:read",
                params={"path": "optional_missing.txt"},
                verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
                required=False,
            )
            s0.status = StepStatus.SKIPPED
            s0.skipped_reason = "optional step skipped"
            s1 = PlanStep(
                index=1,
                intent="required notes read",
                capability="filesystem.read",
                action="read",
                scope="filesystem:read",
                params={"path": "notes.txt"},
                verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
                required=True,
            )
            task.steps = [s0, s1]
            engine.storage.save_task(task)
            engine.goal_manager.record_plan_version(
                goal.id, "direct", [s0.to_dict(), s1.to_dict()], reason="initial_plan"
            )

            res = engine.run_task(task.id)
            ep = engine.memory.get_episode_by_task(task.id)
            final_goal = engine.run_goal(goal.id)

            self.assertEqual(res.status, TaskStatus.COMPLETED)
            self.assertEqual(res.steps[0].outcome, StepOutcome.SKIPPED.value)
            self.assertEqual(res.steps[1].outcome, StepOutcome.SUCCEEDED.value)
            self.assertTrue(res.steps[0].optional)
            self.assertEqual(final_goal.status, GoalStatus.COMPLETED)
            self.assertEqual(ep.outcome, "completed")
            # Guidance promotes only notes.txt (succeeded), never optional_missing.txt
            g = DeterministicMemoryGuidance().build([ep], [DeterministicReflector().reflect(ep)])
            self.assertTrue(any(item.category == "prefer" and item.resource == "notes.txt" for item in g))
            self.assertFalse(any(item.resource == "optional_missing.txt" for item in g))
        finally:
            engine.shutdown()

    # ------------------------------------------------------------------ #
    # Case 4: Authorization denial followed by replanning
    # ------------------------------------------------------------------ #

    def test_case04_denied_work_cannot_become_completed_or_achievable_belief(self) -> None:
        policy = ResourcePolicy(
            allowed_scopes={"git:read"},  # filesystem:read intentionally omitted
            boundaries={"filesystem:path": RelativePathBoundary()},
        )
        engine = build_engine(
            db_path=self.db_path, sandbox_root=str(self.sandbox), policy=policy
        )
        try:
            goal = engine.run_goal(engine.submit_goal("read notes.txt").id)
            task = _latest_task(engine, goal.id)
            episode = engine.memory.get_episode_by_task(task.id)
            beliefs = engine.cognition.cognition.list_beliefs()
            outcomes = engine.cognition.cognition.list_strategy_outcomes(goal_id=goal.id)

            self.assertNotEqual(goal.status, GoalStatus.COMPLETED)
            self.assertEqual(task.status, TaskStatus.FAILED)
            self.assertEqual(task.steps[0].outcome, StepOutcome.DENIED.value)
            self.assertIsNotNone(episode)
            self.assertEqual(episode.outcome, "denied")
            self.assertFalse(any("achievable" in b.statement for b in beliefs))
            self.assertFalse(any(o["outcome"] == "succeeded" for o in outcomes))

            # Re-running the denied goal remains durably BLOCKED on authorization_denied
            # without manufacturing a duplicate denied task (GOAL-4).
            goal_replan = engine.run_goal(goal.id)
            self.assertNotEqual(goal_replan.status, GoalStatus.COMPLETED)
            self.assertEqual(goal_replan.status, GoalStatus.BLOCKED)
            self.assertTrue(
                any((b.get("key") or b.get("type")) == "authorization_denied"
                    for b in (goal_replan.blockers or []))
            )
            self.assertEqual(len(engine.goal_manager.task_history(goal.id)), 1)
        finally:
            engine.shutdown()

    # ------------------------------------------------------------------ #
    # Case 5: Capability execution fails + replanning + accurate belief
    # ------------------------------------------------------------------ #

    def test_case05_failed_work_replan_and_no_false_policy_denial_belief(self) -> None:
        engine = build_engine(db_path=self.db_path, sandbox_root=str(self.sandbox))
        try:
            goal = engine.run_goal(engine.submit_goal("read missing.txt").id)
            task = _latest_task(engine, goal.id)
            episode = engine.memory.get_episode_by_task(task.id)
            beliefs = engine.cognition.cognition.list_beliefs()
            outcomes = engine.cognition.cognition.list_strategy_outcomes(goal_id=goal.id)

            self.assertNotEqual(goal.status, GoalStatus.COMPLETED)
            self.assertEqual(task.status, TaskStatus.FAILED)
            self.assertEqual(task.steps[0].outcome, StepOutcome.FAILED.value)
            self.assertEqual(episode.outcome, "failed")
            self.assertEqual(episode.authorization.get("denials"), [])
            self.assertFalse(any("achievable" in b.statement for b in beliefs))
            self.assertFalse(
                any("not permitted by current policy" in b.statement for b in beliefs),
                f"execution failure mislabeled as policy denial: {beliefs}",
            )
            self.assertTrue(
                any("failed (execution)" in b.statement for b in beliefs),
                f"expected typed execution-failure belief, got: {beliefs}",
            )
            self.assertFalse(any(o["outcome"] == "succeeded" for o in outcomes))
        finally:
            engine.shutdown()

    # ------------------------------------------------------------------ #
    # Case 6: HTTP 500 with syntactically valid body
    # ------------------------------------------------------------------ #

    def test_case06_http_500_cannot_pass_shape_verification_and_learn_success(self) -> None:
        policy = ResourcePolicy(
            allowed_scopes={"filesystem:read", "http:get"},
            boundaries={
                "filesystem:path": RelativePathBoundary(),
                "url": UrlBoundary({"https://example.com"}),
            },
        )
        engine = build_engine(
            db_path=self.db_path, sandbox_root=str(self.sandbox), policy=policy
        )
        try:
            engine.registry.register(
                HttpGetCapability(
                    transport=FakeTransport(
                        {
                            "https://example.com/data": HttpResponse(
                                status=500, body="Internal Server Error"
                            )
                        }
                    )
                )
            )
            goal = engine.run_goal(engine.submit_goal("fetch https://example.com/data").id)
            task = _latest_task(engine, goal.id)
            episode = engine.memory.get_episode_by_task(task.id)
            beliefs = engine.cognition.cognition.list_beliefs()

            self.assertNotEqual(goal.status, GoalStatus.COMPLETED)
            self.assertEqual(task.status, TaskStatus.FAILED)
            self.assertEqual(task.steps[0].verification.policy, "http_status_ok")
            self.assertEqual(episode.outcome, "failed")
            self.assertFalse(any("achievable" in b.statement for b in beliefs))
        finally:
            engine.shutdown()

    # ------------------------------------------------------------------ #
    # Case 7: Unverifiable outcomes (mutating refusal & non-finite NaN)
    # ------------------------------------------------------------------ #

    def test_case07a_unverified_mutating_step_is_refused_and_never_learned_as_success(self) -> None:
        class UnverifiedWriteCap:
            name = "custom.unverified_write"
            description = "mutating action declaring no default_verification"
            actions = [
                ActionSpec(
                    name="write",
                    description="mutating action without default verification",
                    required_scope="filesystem:write",
                    risk="high",
                    side_effects="mutating",
                    reversible=False,
                    idempotent=False,
                    retry_safe=False,
                    resource_kind="filesystem:path",
                    resource_param="path",
                    param_schema={"path": {"type": "string", "required": True}},
                    default_verification=None,
                )
            ]

            def execute(self, action, params):
                raise AssertionError("unverified mutating action must never execute")

        policy = ResourcePolicy(
            allowed_scopes={"filesystem:read", "filesystem:write"},
            risk_deny=set(),
            risk_approve=set(),
            boundaries={"filesystem:path": RelativePathBoundary()},
        )
        engine = build_engine(
            db_path=self.db_path, sandbox_root=str(self.sandbox), policy=policy
        )
        try:
            engine.registry.register(UnverifiedWriteCap())
            goal = engine.submit_goal("unsafe write out.txt")
            task = engine.create_task(goal)
            step = PlanStep(
                index=0,
                intent="unsafe write",
                capability="custom.unverified_write",
                action="write",
                scope="filesystem:write",
                params={"path": "out.txt"},
                verification=VerificationPolicy("unknown_unverified_policy"),
            )
            task.steps = [step]
            engine.storage.save_task(task)
            res = engine.run_task(task.id)
            events = engine.storage.list_events(task.id)
            episode = engine.memory.get_episode_by_task(task.id)
            beliefs = engine.cognition.cognition.list_beliefs()

            self.assertEqual(res.status, TaskStatus.FAILED)
            self.assertEqual(res.steps[0].outcome, StepOutcome.UNVERIFIABLE.value)
            self.assertTrue(any(e.kind == "verification.refused" for e in events))
            self.assertEqual(episode.outcome, "failed")
            self.assertFalse(any("achievable" in b.statement for b in beliefs))
        finally:
            engine.shutdown()

    def test_case07b_non_finite_observation_cannot_pass_verification_and_persist(self) -> None:
        class NonFiniteCap:
            name = "custom.nan_probe"
            description = "returns non-finite float"
            actions = [
                ActionSpec(
                    name="probe",
                    description="probe path",
                    required_scope="filesystem:read",
                    risk="low",
                    side_effects="read_only",
                    resource_kind="filesystem:path",
                    resource_param="path",
                    param_schema={"path": {"type": "string", "required": True}},
                    default_verification={"policy": "non_empty"},
                )
            ]

            def execute(self, action, params):
                return {"score": float("nan"), "path": params["path"]}

        class FixedRouter:
            def plan_structured(self, goal, capabilities, context):
                return PlanSchema.from_dict(
                    {
                        "version": "1.0",
                        "intent": goal,
                        "steps": [
                            {
                                "intent": "probe",
                                "capability": "custom.nan_probe",
                                "action": "probe",
                                "params": {"path": "source.txt"},
                                "verification": {"policy": "non_empty", "args": {}},
                            }
                        ],
                    }
                )

        engine = build_engine(db_path=self.db_path, sandbox_root=str(self.sandbox))
        try:
            engine.registry.register(NonFiniteCap())
            engine.planner = RealModelPlanner(
                FixedRouter(), events=engine.events, fallback_enabled=False
            )
            goal = engine.run_goal(engine.submit_goal("probe source.txt").id)
            task = _latest_task(engine, goal.id)

            self.assertEqual(task.status, TaskStatus.FAILED)
            self.assertIsNone(task.steps[0].result)
            score = (task.steps[0].result or {}).get("score")
            self.assertFalse(isinstance(score, float) and math.isnan(score))
            self.assertFalse(any("achievable" in b.statement for b in engine.cognition.cognition.list_beliefs()))
        finally:
            engine.shutdown()

    # ------------------------------------------------------------------ #
    # Case 8 & 14: Interrupted before required step + process restart
    # ------------------------------------------------------------------ #

    def test_case08_14_interrupted_before_execution_never_records_success_and_resumes_cleanly(self) -> None:
        engine1 = build_engine(db_path=self.db_path, sandbox_root=str(self.sandbox))
        try:
            goal = engine1.submit_goal("read notes.txt")
            task = engine1.create_task(goal)
            step = PlanStep(
                index=0,
                intent="read notes",
                capability="filesystem.read",
                action="read",
                scope="filesystem:read",
                params={"path": "notes.txt"},
                verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
            )
            task.steps = [step]
            self_not_run = classify_step_outcome(step, terminal_task=True)
            self.assertEqual(self_not_run, StepOutcome.NOT_RUN)
            task.status = TaskStatus.PLANNED
            engine1.storage.save_task(task)
            engine1._checkpoint(task, reason="planned; interrupted before execution")
            self.assertIsNone(engine1.memory.get_episode_by_task(task.id))
            self.assertEqual(engine1.cognition.cognition.list_beliefs(), [])
            task_id = task.id
        finally:
            engine1.shutdown()

        # Process restart resumes and genuinely executes + verifies the step.
        engine2 = build_engine(db_path=self.db_path, sandbox_root=str(self.sandbox))
        try:
            resumed = engine2.run_task(task_id)
            ep = engine2.memory.get_episode_by_task(task_id)
            self.assertEqual(resumed.status, TaskStatus.COMPLETED)
            self.assertEqual(resumed.steps[0].status, StepStatus.SUCCEEDED)
            self.assertEqual(resumed.steps[0].outcome, StepOutcome.SUCCEEDED.value)
            self.assertEqual(ep.outcome, "completed")
        finally:
            engine2.shutdown()

    # ------------------------------------------------------------------ #
    # Case 9 & 14: In-doubt mutation after crash + restart fencing
    # ------------------------------------------------------------------ #

    def test_case09_14_in_doubt_non_retry_safe_mutation_blocks_across_restart(self) -> None:
        class PartialCrashAppendCap:
            name = "custom.partial_append"
            description = "simulates crash mid non-retry-safe mutation"
            actions = [
                ActionSpec(
                    name="append",
                    description="mutating non-retry-safe action",
                    required_scope="filesystem:write",
                    risk="high",
                    side_effects="mutating",
                    reversible=False,
                    idempotent=False,
                    retry_safe=False,
                    resource_kind="filesystem:path",
                    resource_param="path",
                    param_schema={"path": {"type": "string", "required": True}},
                    default_verification={"policy": "append_verified", "args": {}},
                )
            ]

            def execute(self, action, params):
                raise RuntimeError("simulated I/O crash after partial write")

        policy = ResourcePolicy(
            allowed_scopes={"filesystem:read", "filesystem:write"},
            risk_deny=set(),
            risk_approve=set(),
            boundaries={"filesystem:path": RelativePathBoundary()},
        )
        engine1 = build_engine(
            db_path=self.db_path, sandbox_root=str(self.sandbox), policy=policy
        )
        try:
            engine1.registry.register(PartialCrashAppendCap())
            goal = engine1.submit_goal("append notes.txt")
            task = engine1.create_task(goal)
            task.steps = [
                PlanStep(
                    index=0,
                    intent="append",
                    capability="custom.partial_append",
                    action="append",
                    scope="filesystem:write",
                    params={"path": "notes.txt"},
                    verification=VerificationPolicy("append_verified"),
                )
            ]
            engine1.storage.save_task(task)
            res = engine1.run_task(task.id)
            recoveries = engine1.storage.list_recoveries(task_id=task.id)
            ep = engine1.memory.get_episode_by_task(task.id)
            beliefs = engine1.cognition.cognition.list_beliefs()

            self.assertEqual(res.status, TaskStatus.FAILED)
            self.assertEqual(res.steps[0].outcome, StepOutcome.IN_DOUBT.value)
            self.assertEqual(len(recoveries), 1)
            self.assertEqual(recoveries[0].status.value, "required")
            self.assertEqual(ep.outcome, "failed")
            self.assertFalse(any("achievable" in b.statement for b in beliefs))
            goal_id = goal.id
        finally:
            engine1.shutdown()

        # Across process restart, recovery_required must stay durably enforced.
        engine2 = build_engine(
            db_path=self.db_path, sandbox_root=str(self.sandbox), policy=policy
        )
        try:
            g2 = engine2.run_goal(goal_id)
            self.assertEqual(g2.status, GoalStatus.BLOCKED)
            self.assertTrue(
                any((b.get("type") or b.get("key")) == "recovery_required" for b in g2.blockers)
            )
        finally:
            engine2.shutdown()

    # ------------------------------------------------------------------ #
    # Case 11: Poisoned positive guidance already exists in memory
    # ------------------------------------------------------------------ #

    def test_case11_poisoned_completed_episode_without_succeeded_steps_cannot_mint_prefer(self) -> None:
        """Even if a poisoned Episode(outcome='completed') with zero succeeded
        steps already sits in SQLite, memory/cognition MUST NOT promote 'prefer'
        or 'is achievable' from it, and execution cannot fake success."""
        engine = build_engine(db_path=self.db_path, sandbox_root=str(self.sandbox))
        try:
            poisoned = Episode(
                episode_id="ep_poison_skipped",
                task_id="task_poison_skipped",
                goal="read nonexistent.txt",
                outcome="completed",
                resources=[
                    {
                        "step": 0,
                        "capability": "filesystem.read",
                        "action": "read",
                        "resource_kind": "filesystem:path",
                        "resource": "nonexistent.txt",
                        "status": "skipped",
                    }
                ],
                plan_summary=[
                    {
                        "index": 0,
                        "capability": "filesystem.read",
                        "action": "read",
                        "status": "skipped",
                        "required": True,
                    }
                ],
                importance=0.95,
            )
            engine.memory.record_episode(poisoned)
            # Refresh cognitive beliefs from poisoned store -> must NOT mint achievable
            engine.cognition.refresh_from_memory(limit=10)
            beliefs = engine.cognition.cognition.list_beliefs()
            self.assertFalse(any("achievable" in b.statement for b in beliefs))

            # Guidance must NOT emit 'prefer' for nonexistent.txt
            g_ctx = engine._build_planning_context(
                engine.create_task(engine.submit_goal("read nonexistent.txt"))
            )
            self.assertFalse(any(g.category == "prefer" for g in g_ctx.guidance))

            # And running a goal on missing source.txt must still fail rather than succeed
            (self.sandbox / "source.txt").unlink()
            g1 = engine.run_goal(engine.submit_goal("read source.txt").id)
            self.assertNotEqual(g1.status, GoalStatus.COMPLETED)
        finally:
            engine.shutdown()

    # ------------------------------------------------------------------ #
    # Case 10 & 12: Conflicting outcomes + later genuine success updates
    # evidence without erasing historical failures
    # ------------------------------------------------------------------ #

    def test_case10_12_conflicting_outcomes_and_later_genuine_success_preserve_history(self) -> None:
        """1) target.txt missing -> fails (`failed (execution)` belief, ep1).
        2) target.txt created + genuinely read -> ep2='completed', ep1 preserved,
           prior negative belief superseded (not deleted), 'is achievable' active.
        3) Subsequent 'read target.txt' goal executes genuinely (not permanently
           skipped on stale avoid).
        4) Delete target.txt & fail again -> new failure belief supersedes
           'is achievable' while retaining full history."""
        engine = build_engine(db_path=self.db_path, sandbox_root=str(self.sandbox))
        try:
            # 1. Missing target fails genuinely
            g1 = engine.run_goal(engine.submit_goal("read target.txt").id)
            t1 = _latest_task(engine, g1.id)
            ep1 = engine.memory.get_episode_by_task(t1.id)
            self.assertEqual(t1.status, TaskStatus.FAILED)
            self.assertEqual(ep1.outcome, "failed")
            active_b1 = engine.cognition.cognition.list_beliefs(category="semantic")
            self.assertTrue(any("failed (execution)" in b.statement for b in active_b1))

            # 2. Prerequisite repaired; genuine execution succeeds
            (self.sandbox / "target.txt").write_text("genuine content\n", encoding="utf-8")
            g2 = engine.submit_goal("read target.txt")
            t2 = engine.create_task(g2, plan_version=1)
            t2.steps = [
                PlanStep(
                    index=0,
                    intent="read target",
                    capability="filesystem.read",
                    action="read",
                    scope="filesystem:read",
                    params={"path": "target.txt"},
                    verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
                )
            ]
            engine.storage.save_task(t2)
            engine.goal_manager.record_plan_version(
                g2.id, "direct", [t2.steps[0].to_dict()], reason="initial_plan"
            )
            t2_done = engine.run_task(t2.id)
            ep2 = engine.memory.get_episode_by_task(t2.id)
            self.assertEqual(t2_done.status, TaskStatus.COMPLETED)
            self.assertEqual(ep2.outcome, "completed")

            # Historical failure episode is preserved alongside new success episode
            recent_eps = engine.memory.list_recent(limit=10)
            self.assertEqual({e.episode_id for e in recent_eps} >= {ep1.episode_id, ep2.episode_id}, True)

            # Negative belief is superseded (not deleted!) and positive belief is active
            active_b2 = engine.cognition.cognition.list_beliefs(category="semantic")
            all_b2 = engine.cognition.cognition.list_beliefs(category="semantic", include_superseded=True)
            self.assertTrue(any("is achievable" in b.statement for b in active_b2))
            self.assertFalse(any("failed" in b.statement or "not permitted" in b.statement for b in active_b2))
            self.assertTrue(
                any("failed (execution)" in b.statement and b.superseded_at is not None for b in all_b2),
                f"historical negative belief was erased instead of superseded: {all_b2}",
            )

            # 3. Subsequent goal on target.txt executes genuinely instead of skipping on stale avoid
            g3 = engine.run_goal(engine.submit_goal("read target.txt").id)
            t3 = _latest_task(engine, g3.id)
            self.assertEqual(g3.status, GoalStatus.COMPLETED)
            self.assertEqual(t3.steps[0].status, StepStatus.SUCCEEDED)

            # 4. Conflicting later failure supersedes 'is achievable' back to failed
            (self.sandbox / "target.txt").unlink()
            g4 = engine.run_goal(engine.submit_goal("read target.txt").id)
            self.assertNotEqual(g4.status, GoalStatus.COMPLETED)
            active_b4 = engine.cognition.cognition.list_beliefs(category="semantic")
            self.assertFalse(any("is achievable" in b.statement for b in active_b4))
            self.assertTrue(any("failed (execution)" in b.statement for b in active_b4))
        finally:
            engine.shutdown()

    # ------------------------------------------------------------------ #
    # Case 13: Memory disabled vs enabled parity
    # ------------------------------------------------------------------ #

    def test_case13_memory_disabled_failed_skipped_and_unsupported_remain_non_completed(self) -> None:
        engine = build_engine(
            db_path=self.db_path, sandbox_root=str(self.sandbox), memory=False
        )
        try:
            self.assertIsNone(engine.memory)
            self.assertIsNone(engine.cognition)

            # Missing file fails
            res_missing = engine.execute_goal("read missing.txt")
            self.assertEqual(res_missing.status, TaskStatus.FAILED)

            # Unsupported rename fails closed even with memory=False
            res_rename = engine.execute_goal("rename source.txt to target.txt")
            self.assertEqual(res_rename.status, TaskStatus.FAILED)
            self.assertFalse((self.sandbox / "target.txt").exists())

            # All-skipped required task fails even with memory=False
            g = engine.submit_goal("skipped required with memory=False")
            t = engine.create_task(g)
            s0 = PlanStep(
                index=0,
                intent="skipped req",
                capability="filesystem.read",
                action="read",
                scope="filesystem:read",
                params={"path": "source.txt"},
                verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
                required=True,
            )
            s0.status = StepStatus.SKIPPED
            s0.skipped_reason = "skipped"
            t.steps = [s0]
            engine.storage.save_task(t)
            t_res = engine.run_task(t.id)
            self.assertEqual(t_res.status, TaskStatus.FAILED)
        finally:
            engine.shutdown()


if __name__ == "__main__":
    unittest.main()
