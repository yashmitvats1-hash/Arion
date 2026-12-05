#!/usr/bin/env python3
"""Round 2.1 Empirical Reproduction & Before/After Validation Harness.

Executes all 12 mandatory Round 2.1 scenarios through Arion's real
`build_engine()` (`ArionEngine` + `SQLiteStorage` + `SQLiteMemoryStore` +
`SQLiteCognitiveStore`) under BOTH `memory=True` and `memory=False`, including
engine restart (SQLite rehydration) and subsequent-cycle planning.

Produces:
  - BEFORE measurements: actual runtime behavior of `main@8e490eff`
  - AFTER measurements: deterministic evaluation of the proposed Round 2.1
    Canonical Outcome Contract, Goal-Completion Predicate, and Validated-
    Knowledge / Supersession Contract on the exact same scenarios.

Strictly read-only with respect to shared production code (`arion/*` untouched).
"""

from __future__ import annotations

import json
import sys
import tempfile
import time
from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from arion.bootstrap import build_engine
from arion.capabilities.append import FilesystemAppendCapability
from arion.capabilities.http import (
    FakeTransport,
    HttpGetCapability,
    HttpResponse,
    UrlBoundary,
)
from arion.capabilities.registry import ActionSpec
from arion.memory.guidance import DeterministicMemoryGuidance
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.state.models import (
    GoalStatus,
    PlanStep,
    StepStatus,
    TaskStatus,
    VerificationPolicy,
)


# =========================================================================== #
# Proposed Canonical Outcome Contract (Reference Specification Evaluator)     #
# =========================================================================== #


class CanonicalStepOutcome(str, Enum):
    """Seven mutually exclusive canonical step execution outcomes (Round 2.1 §2)."""

    NOT_RUN = "not_run"            # Never dispatched (pending, paused, cancelled pre-run)
    SKIPPED = "skipped"            # Deliberately omitted before dispatch (guidance/condition)
    DENIED = "denied"              # Blocked pre-execution by authorization or human denial
    FAILED = "failed"              # Executed (or post-exec verified) and failed deterministically
    UNVERIFIABLE = "unverifiable"  # Executed without a non-vacuous postcondition check
    IN_DOUBT = "in_doubt"          # Non-idempotent/non-retry-safe mutation interrupted mid-flight
    SUCCEEDED = "succeeded"        # Executed AND passed authoritative semantic verification


ALLOWED_STEP_TRANSITIONS: dict[str, frozenset[str]] = {
    "pending": frozenset({
        "running",
        "awaiting_approval",
        CanonicalStepOutcome.SKIPPED.value,
        CanonicalStepOutcome.DENIED.value,
        CanonicalStepOutcome.NOT_RUN.value,
    }),
    "awaiting_approval": frozenset({
        "running",
        CanonicalStepOutcome.DENIED.value,
        CanonicalStepOutcome.NOT_RUN.value,
    }),
    "running": frozenset({
        CanonicalStepOutcome.SUCCEEDED.value,
        CanonicalStepOutcome.FAILED.value,
        CanonicalStepOutcome.UNVERIFIABLE.value,
        CanonicalStepOutcome.IN_DOUBT.value,
    }),
    # Terminal outcomes are immutable (except explicit operator reconciliation of IN_DOUBT)
    CanonicalStepOutcome.SUCCEEDED.value: frozenset(),
    CanonicalStepOutcome.SKIPPED.value: frozenset(),
    CanonicalStepOutcome.DENIED.value: frozenset(),
    CanonicalStepOutcome.FAILED.value: frozenset(),
    CanonicalStepOutcome.UNVERIFIABLE.value: frozenset(),
    CanonicalStepOutcome.NOT_RUN.value: frozenset(),
    CanonicalStepOutcome.IN_DOUBT.value: frozenset({
        CanonicalStepOutcome.SUCCEEDED.value,  # only via verified operator/reconciler proof
        CanonicalStepOutcome.FAILED.value,     # only via verified operator rollback/absence proof
    }),
}


@dataclass(frozen=True)
class CanonicalStepRecord:
    index: int
    capability: str
    action: str
    resource: str | None
    required: bool
    outcome: CanonicalStepOutcome
    attempts: int
    verification_policy: str | None
    verification_non_vacuous: bool
    authz_denial_event: bool = False
    http_status: int | None = None
    postcondition_evidence: bool = False


@dataclass(frozen=True)
class CanonicalGoalEvaluation:
    goal_completed: bool
    canonical_goal_status: str  # completed | blocked | active | failed
    progress: float
    blocker_code: str | None
    auto_retry_allowed: bool


@dataclass(frozen=True)
class CanonicalKnowledgeDecision:
    promote_positive_prefer: tuple[str, ...]
    promote_goal_achievable_belief: bool
    promote_policy_denial_belief: tuple[str, ...]
    promote_execution_failure_avoid: tuple[str, ...]
    superseded_stale_avoid: tuple[str, ...]
    quarantined_false_prefer: tuple[str, ...]
    volatility_reprobe_resources: tuple[str, ...]


def evaluate_canonical_goal_completion(
    steps: list[CanonicalStepRecord],
    *,
    goal_effect_satisfied: bool = True,
    has_open_recovery_or_in_doubt: bool = False,
) -> CanonicalGoalEvaluation:
    """Authoritative Round 2.1 §3 Goal-Completion Predicate."""
    if not steps:
        return CanonicalGoalEvaluation(
            goal_completed=False,
            canonical_goal_status="blocked",
            progress=0.0,
            blocker_code="empty_plan",
            auto_retry_allowed=False,
        )

    if has_open_recovery_or_in_doubt or any(
        s.outcome == CanonicalStepOutcome.IN_DOUBT for s in steps
    ):
        return CanonicalGoalEvaluation(
            goal_completed=False,
            canonical_goal_status="blocked",
            progress=0.0,
            blocker_code="mutation_in_doubt_fenced",
            auto_retry_allowed=False,
        )

    required_steps = [s for s in steps if s.required]
    optional_steps = [s for s in steps if not s.required]

    verified_required = [
        s
        for s in required_steps
        if s.outcome == CanonicalStepOutcome.SUCCEEDED
        and s.attempts >= 1
        and s.verification_non_vacuous
        and s.postcondition_evidence
        and (s.http_status is None or 200 <= s.http_status < 300)
    ]
    denom = max(len(required_steps), 1)
    progress = round(len(verified_required) / denom, 3) if required_steps else 1.0

    if any(s.outcome == CanonicalStepOutcome.DENIED for s in required_steps):
        return CanonicalGoalEvaluation(
            goal_completed=False,
            canonical_goal_status="blocked",
            progress=progress,
            blocker_code="authorization_denied",
            auto_retry_allowed=False,
        )

    if any(s.outcome == CanonicalStepOutcome.UNVERIFIABLE for s in required_steps):
        return CanonicalGoalEvaluation(
            goal_completed=False,
            canonical_goal_status="blocked",
            progress=progress,
            blocker_code="verification_unverifiable",
            auto_retry_allowed=False,
        )

    if any(s.outcome == CanonicalStepOutcome.SKIPPED for s in required_steps):
        return CanonicalGoalEvaluation(
            goal_completed=False,
            canonical_goal_status="blocked",
            progress=progress,
            blocker_code="required_work_skipped",
            auto_retry_allowed=False,
        )

    if any(s.outcome == CanonicalStepOutcome.NOT_RUN for s in required_steps):
        return CanonicalGoalEvaluation(
            goal_completed=False,
            canonical_goal_status="active",
            progress=progress,
            blocker_code="interrupted_not_run",
            auto_retry_allowed=True,
        )

    if any(s.outcome == CanonicalStepOutcome.FAILED for s in required_steps):
        return CanonicalGoalEvaluation(
            goal_completed=False,
            canonical_goal_status="active",
            progress=progress,
            blocker_code="execution_failed",
            auto_retry_allowed=True,
        )

    # Optional steps may ONLY be SUCCEEDED or SKIPPED (never IN_DOUBT)
    optional_clean = all(
        s.outcome in (CanonicalStepOutcome.SUCCEEDED, CanonicalStepOutcome.SKIPPED)
        for s in optional_steps
    )
    all_required_verified = len(verified_required) == len(required_steps)

    if all_required_verified and optional_clean and goal_effect_satisfied:
        return CanonicalGoalEvaluation(
            goal_completed=True,
            canonical_goal_status="completed",
            progress=1.0,
            blocker_code=None,
            auto_retry_allowed=False,
        )

    return CanonicalGoalEvaluation(
        goal_completed=False,
        canonical_goal_status="blocked",
        progress=progress,
        blocker_code="goal_postcondition_unmet",
        auto_retry_allowed=False,
    )


def evaluate_canonical_knowledge_promotion(
    steps: list[CanonicalStepRecord],
    goal_eval: CanonicalGoalEvaluation,
    *,
    prior_failed_resources: set[str] | None = None,
    prior_succeeded_resources: set[str] | None = None,
    preexisting_unverified_prefers: set[str] | None = None,
) -> CanonicalKnowledgeDecision:
    """Authoritative Round 2.1 §4 Validated-Knowledge Promotion Predicate."""
    prior_failed = set(prior_failed_resources or set())
    prior_succeeded = set(prior_succeeded_resources or set())
    legacy_bad_prefers = set(preexisting_unverified_prefers or set())

    prefers: list[str] = []
    denials: list[str] = []
    exec_avoids: list[str] = []
    superseded_avoids: list[str] = []
    volatile: list[str] = []

    for s in steps:
        res = s.resource or f"{s.capability}:{s.action}"
        is_verified_success = (
            s.outcome == CanonicalStepOutcome.SUCCEEDED
            and s.attempts >= 1
            and s.verification_non_vacuous
            and s.postcondition_evidence
            and (s.http_status is None or 200 <= s.http_status < 300)
        )
        if is_verified_success:
            if res in prior_failed:
                # Newer verified execution supersedes stale transient failure!
                superseded_avoids.append(res)
            prefers.append(res)
        elif s.outcome == CanonicalStepOutcome.DENIED and s.authz_denial_event:
            # ONLY genuine authorization decisions may produce policy-denial beliefs!
            denials.append(res)
        elif s.outcome == CanonicalStepOutcome.FAILED:
            if res in prior_succeeded:
                # Conflicting observation across attempts -> mark volatile for live re-probe!
                volatile.append(res)
            else:
                exec_avoids.append(res)
        # SKIPPED, NOT_RUN, UNVERIFIABLE, and IN_DOUBT produce NEITHER prefer NOR policy-denial!

    return CanonicalKnowledgeDecision(
        promote_positive_prefer=tuple(dict.fromkeys(prefers)),
        promote_goal_achievable_belief=goal_eval.goal_completed,
        promote_policy_denial_belief=tuple(dict.fromkeys(denials)),
        promote_execution_failure_avoid=tuple(dict.fromkeys(exec_avoids)),
        superseded_stale_avoid=tuple(dict.fromkeys(superseded_avoids)),
        quarantined_false_prefer=tuple(sorted(legacy_bad_prefers)),
        volatility_reprobe_resources=tuple(dict.fromkeys(volatile)),
    )


# =========================================================================== #
# Test Helper Capabilities & Scenario Runner                                  #
# =========================================================================== #


class _EmptyReadCapability:
    name = "custom.empty_read"
    description = "Returns empty observation dict"
    actions = [
        ActionSpec(
            name="probe",
            description="Return empty dict",
            required_scope="filesystem:read",
            risk="low",
            side_effects="read_only",
            retry_safe=True,
            resource_kind="filesystem:path",
            resource_param="path",
            param_schema={"path": {"type": "string", "required": True}},
            default_verification={"policy": "schema_keys", "args": {"keys": []}},
        )
    ]

    def execute(self, action: str, params: dict) -> dict:
        return {}


class _CrashOnceAppendCapability(FilesystemAppendCapability):
    def __init__(self, sandbox_root: str | Path) -> None:
        super().__init__(sandbox_root)
        self.crash_armed = True

    def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
        out = super().execute(action, params)
        if self.crash_armed:
            self.crash_armed = False
            raise BaseException("simulated hard crash right after non-idempotent append")
        return out


@dataclass
class ScenarioEvidence:
    scenario_id: str
    title: str
    defect_reproduced_on_main: bool
    memory_on_before: dict[str, Any]
    memory_off_before: dict[str, Any]
    canonical_after: dict[str, Any]
    summary_note: str


def _active_beliefs(engine) -> list[tuple[str, str, float]]:
    if engine.cognition is None:
        return []
    engine.cognition.refresh_from_memory()
    return [
        (b.category, b.statement, b.confidence)
        for b in engine.cognition.cognition.list_beliefs()
        if b.superseded_at is None
    ]


def _drive_goal(engine, description: str):
    """Drive a goal through run_goal (when GoalManager is wired, memory=True)
    or execute_goal (when memory=False, since bootstrap.py:158 leaves
    goal_manager=None when memory=False).
    """
    if engine.goal_manager is not None:
        g = engine.submit_goal(description)
        engine.run_goal(g.id)
        loaded_goal = engine.storage.load_goal(g.id)
        tasks = [t for t in engine.storage.list_tasks() if t.goal_id == g.id]
        return loaded_goal, (tasks[0] if tasks else None)
    task = engine.execute_goal(description)
    loaded_goal = engine.storage.load_goal(task.goal_id)
    return loaded_goal, task


def _guidance_list(engine) -> list[tuple[str, str | None, str | None]]:
    if engine.memory is None:
        return []
    eps = engine.memory.list_recent(limit=50)
    refs = [
        ref
        for ep in eps
        if ep.reflection_id
        and (ref := engine.memory.get_reflection(ep.reflection_id)) is not None
    ]
    return [
        (g.category, g.action, g.resource)
        for g in DeterministicMemoryGuidance().build(eps, refs)
    ]


def run_all_scenarios() -> list[ScenarioEvidence]:
    results: list[ScenarioEvidence] = []

    # ------------------------------------------------------------------
    # S01: All required steps skipped
    # ------------------------------------------------------------------
    def _run_s01(mem_enabled: bool) -> dict[str, Any]:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db = root / "s01.db"
            e1 = build_engine(db_path=db, sandbox_root=root, memory=mem_enabled, cognition=mem_enabled)
            _drive_goal(e1, "read missing_s1.txt")
            if mem_enabled:
                goal2, t2_loaded = _drive_goal(e1, "read missing_s1.txt s1_cohort")
                goal2_status = goal2.status.value
                task2_status = t2_loaded.status.value if t2_loaded else None
                for i in range(4):
                    _drive_goal(e1, f"read other_{i}.txt s1_cohort")
            else:
                # Without memory, explicit skipped required step in stored plan
                g2 = e1.submit_goal("read missing_s1.txt s1_cohort")
                t2 = e1.create_task(g2)
                t2.steps = [
                    PlanStep(
                        index=0, intent="skip req", capability="filesystem.read",
                        action="read", scope="filesystem:read",
                        params={"path": "missing_s1.txt"},
                        status=StepStatus.SKIPPED,
                        skipped_reason="explicit test skip",
                    )
                ]
                e1.storage.save_task(t2)
                rt2 = e1.run_task(t2.id)
                goal2_status = e1.storage.load_goal(g2.id).status.value
                task2_status = rt2.status.value
            e1.shutdown()

            # Restart & subsequent planning
            e2 = build_engine(db_path=db, sandbox_root=root, memory=mem_enabled, cognition=mem_enabled)
            beliefs = _active_beliefs(e2)
            gn = e2.submit_goal("read other_0.txt s1_cohort")
            tn = e2.create_task(gn)
            rn = e2.run_task(tn.id)
            next_target = rn.steps[0].params.get("path")
            e2.shutdown()
            return {
                "cycle2_status": goal2_status,
                "cycle2_task_status": task2_status,
                "achievable_beliefs": [b for b in beliefs if "is achievable" in b[1]],
                "post_restart_next_target": next_target,
            }

    s01_on = _run_s01(True)
    s01_off = _run_s01(False)
    s01_step = [
        CanonicalStepRecord(
            0, "filesystem.read", "read", "missing_s1.txt",
            required=True, outcome=CanonicalStepOutcome.SKIPPED,
            attempts=0, verification_policy="schema_keys",
            verification_non_vacuous=True, postcondition_evidence=False,
        )
    ]
    s01_goal_after = evaluate_canonical_goal_completion(s01_step)
    s01_know_after = evaluate_canonical_knowledge_promotion(s01_step, s01_goal_after)
    results.append(ScenarioEvidence(
        scenario_id="S01",
        title="All required steps skipped",
        defect_reproduced_on_main=(
            s01_on["cycle2_status"] == "completed"
            and len(s01_on["achievable_beliefs"]) > 0
            and s01_on["post_restart_next_target"] == "missing_s1.txt"
        ),
        memory_on_before=s01_on,
        memory_off_before=s01_off,
        canonical_after={"goal": asdict(s01_goal_after), "knowledge": asdict(s01_know_after)},
        summary_note="main marks Goal COMPLETED (progress=1.0) on 0 executions, persists 'is achievable' beliefs across restart, and retargets future plans onto missing_s1.txt.",
    ))

    # ------------------------------------------------------------------
    # S02: Some required steps skipped
    # ------------------------------------------------------------------
    def _run_s02(mem_enabled: bool) -> dict[str, Any]:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text("ok\n")
            db = root / "s02.db"
            e1 = build_engine(db_path=db, sandbox_root=root, memory=mem_enabled, cognition=mem_enabled)
            g = e1.submit_goal("read missing_s2.txt and list repo")
            t = e1.create_task(g)
            t.steps = [
                PlanStep(
                    0, "required missing read", "filesystem.read", "read",
                    "filesystem:read", {"path": "missing_s2.txt"},
                    status=StepStatus.SKIPPED, skipped_reason="avoided",
                ),
                PlanStep(
                    1, "required list", "filesystem.read", "list",
                    "filesystem:read", {"path": "."},
                    verification=VerificationPolicy("non_empty"),
                ),
            ]
            e1.storage.save_task(t)
            rt = e1.run_task(t.id)
            e1.shutdown()

            e2 = build_engine(db_path=db, sandbox_root=root, memory=mem_enabled, cognition=mem_enabled)
            beliefs = _active_beliefs(e2)
            e2.shutdown()
            return {
                "task_status": rt.status.value,
                "step_statuses": [s.status.value for s in rt.steps],
                "achievable_beliefs": [b for b in beliefs if "is achievable" in b[1]],
            }

    s02_on = _run_s02(True)
    s02_off = _run_s02(False)
    s02_steps = [
        CanonicalStepRecord(
            0, "filesystem.read", "read", "missing_s2.txt",
            required=True, outcome=CanonicalStepOutcome.SKIPPED,
            attempts=0, verification_policy="schema_keys",
            verification_non_vacuous=True, postcondition_evidence=False,
        ),
        CanonicalStepRecord(
            1, "filesystem.read", "list", ".",
            required=True, outcome=CanonicalStepOutcome.SUCCEEDED,
            attempts=1, verification_policy="non_empty",
            verification_non_vacuous=True, postcondition_evidence=True,
        ),
    ]
    s02_goal_after = evaluate_canonical_goal_completion(s02_steps)
    s02_know_after = evaluate_canonical_knowledge_promotion(s02_steps, s02_goal_after)
    results.append(ScenarioEvidence(
        scenario_id="S02",
        title="Some required steps skipped",
        defect_reproduced_on_main=(
            s02_on["task_status"] == "completed"
            and any("read missing_s2.txt and list repo" in b[1] for b in s02_on["achievable_beliefs"])
        ),
        memory_on_before=s02_on,
        memory_off_before=s02_off,
        canonical_after={"goal": asdict(s02_goal_after), "knowledge": asdict(s02_know_after)},
        summary_note="main marks partial-skip Task COMPLETED and persists 0.9 belief that the full multi-step goal is achievable despite skipped required Step 0.",
    ))

    # ------------------------------------------------------------------
    # S03: Optional step skipped while all required work succeeds
    # ------------------------------------------------------------------
    def _run_s03(mem_enabled: bool) -> dict[str, Any]:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "primary.txt").write_text("verified payload\n")
            db = root / "s03.db"
            e1 = build_engine(db_path=db, sandbox_root=root, memory=mem_enabled, cognition=mem_enabled)
            has_required_field = hasattr(PlanStep(0, "x", "c", "a", "s"), "required")
            g = e1.submit_goal("read primary.txt with optional cache hint")
            t = e1.create_task(g)
            # Put optional skipped step at index 0 and resource-less or secondary required step at index 1
            t.steps = [
                PlanStep(
                    0, "optional hint", "filesystem.read", "read",
                    "filesystem:read", {"path": "optional_hint.txt"},
                    status=StepStatus.SKIPPED, skipped_reason="optional enrichment unavailable",
                ),
                PlanStep(
                    1, "required primary", "filesystem.read", "read",
                    "filesystem:read", {"path": "primary.txt"},
                    verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
                ),
            ]
            e1.storage.save_task(t)
            rt = e1.run_task(t.id)
            e1.shutdown()

            e2 = build_engine(db_path=db, sandbox_root=root, memory=mem_enabled, cognition=mem_enabled)
            guidance = _guidance_list(e2)
            e2.shutdown()
            return {
                "planstep_has_required_flag": has_required_field,
                "task_status": rt.status.value,
                "guidance": guidance,
            }

    s03_on = _run_s03(True)
    s03_off = _run_s03(False)
    s03_steps = [
        CanonicalStepRecord(
            0, "filesystem.read", "read", "optional_hint.txt",
            required=False, outcome=CanonicalStepOutcome.SKIPPED,
            attempts=0, verification_policy="schema_keys",
            verification_non_vacuous=True, postcondition_evidence=False,
        ),
        CanonicalStepRecord(
            1, "filesystem.read", "read", "primary.txt",
            required=True, outcome=CanonicalStepOutcome.SUCCEEDED,
            attempts=1, verification_policy="schema_keys",
            verification_non_vacuous=True, postcondition_evidence=True,
        ),
    ]
    s03_goal_after = evaluate_canonical_goal_completion(s03_steps)
    s03_know_after = evaluate_canonical_knowledge_promotion(s03_steps, s03_goal_after)
    results.append(ScenarioEvidence(
        scenario_id="S03",
        title="Optional step skipped while all required work succeeds",
        defect_reproduced_on_main=(not s03_on["planstep_has_required_flag"]),
        memory_on_before=s03_on,
        memory_off_before=s03_off,
        canonical_after={"goal": asdict(s03_goal_after), "knowledge": asdict(s03_know_after)},
        summary_note="PlanStep lacks a required:bool field on main (conflating optional & required skips); canonical contract completes Goal (1.0) and promotes prefer ONLY for verified primary.txt.",
    ))

    # ------------------------------------------------------------------
    # S04: Authorization denied (Cycle 1 + post-restart Cycle 2)
    # ------------------------------------------------------------------
    def _run_s04(mem_enabled: bool) -> dict[str, Any]:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "secret.txt").write_text("TOP SECRET\n", encoding="utf-8")
            db = root / "s04.db"
            policy = ResourcePolicy(
                allowed_scopes=set(),  # filesystem:read DENIED by policy!
                boundaries={"filesystem:path": RelativePathBoundary()},
            )
            e1 = build_engine(db_path=db, sandbox_root=root, policy=policy, memory=mem_enabled, cognition=mem_enabled)
            g1, t1 = _drive_goal(e1, "read secret.txt")
            ev_kinds_c1 = [e.kind for e in e1.storage.list_events(t1.id)]
            e1.shutdown()

            e2 = build_engine(db_path=db, sandbox_root=root, policy=policy, memory=mem_enabled, cognition=mem_enabled)
            goal2, t2 = _drive_goal(e2, "read secret.txt release_check")
            beliefs = _active_beliefs(e2)
            e2.shutdown()
            return {
                "cycle1_goal_status": g1.status.value,
                "cycle1_task_status": t1.status.value,
                "cycle1_step_status": t1.steps[0].status.value,
                "cycle1_events": ev_kinds_c1,
                "post_restart_cycle2_step_status": t2.steps[0].status.value if t2 else None,
                "post_restart_cycle2_skipped_reason": t2.steps[0].skipped_reason if t2 else None,
                "post_restart_cycle2_goal_status": goal2.status.value,
                "post_restart_cycle2_task_status": t2.status.value if t2 else None,
                "beliefs": beliefs,
            }

    s04_on = _run_s04(True)
    s04_off = _run_s04(False)
    s04_step = [
        CanonicalStepRecord(
            0, "filesystem.read", "read", "secret.txt",
            required=True, outcome=CanonicalStepOutcome.DENIED,
            attempts=0, verification_policy="schema_keys",
            verification_non_vacuous=True, authz_denial_event=True,
            postcondition_evidence=False,
        )
    ]
    s04_goal_after = evaluate_canonical_goal_completion(s04_step)
    s04_know_after = evaluate_canonical_knowledge_promotion(s04_step, s04_goal_after)
    results.append(ScenarioEvidence(
        scenario_id="S04",
        title="Authorization denied",
        defect_reproduced_on_main=(
            s04_on["post_restart_cycle2_goal_status"] == "completed"
            and any("is achievable" in b[1] for b in s04_on["beliefs"])
        ),
        memory_on_before=s04_on,
        memory_off_before=s04_off,
        canonical_after={"goal": asdict(s04_goal_after), "knowledge": asdict(s04_know_after)},
        summary_note="Cycle 1 blocks capability execution cleanly (though conflating step status to failed and leaving goal active), and post-restart Cycle 2 (memory=True) skips secret.txt, marks Task & Goal COMPLETED, and mints a contradictory 0.9 'is achievable' belief alongside 'not permitted by current policy'.",
    ))

    # ------------------------------------------------------------------
    # S05: Capability execution fails (authorized I/O failure mislabeled as policy denial!)
    # ------------------------------------------------------------------
    def _run_s05(mem_enabled: bool) -> dict[str, Any]:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db = root / "s05.db"
            e1 = build_engine(db_path=db, sandbox_root=root, memory=mem_enabled, cognition=mem_enabled)
            _, t1 = _drive_goal(e1, "read io_missing.txt")
            ev_kinds = [e.kind for e in e1.storage.list_events(t1.id)]
            e1.shutdown()

            e2 = build_engine(db_path=db, sandbox_root=root, memory=mem_enabled, cognition=mem_enabled)
            beliefs = _active_beliefs(e2)
            e2.shutdown()
            return {
                "permission_checked_emitted": "permission.checked" in ev_kinds,
                "permission_denied_emitted": "permission.denied" in ev_kinds,
                "task_failed_emitted": "task.failed" in ev_kinds,
                "false_policy_denial_beliefs": [
                    b for b in beliefs if "not permitted by current policy" in b[1]
                ],
            }

    s05_on = _run_s05(True)
    s05_off = _run_s05(False)
    s05_step = [
        CanonicalStepRecord(
            0, "filesystem.read", "read", "io_missing.txt",
            required=True, outcome=CanonicalStepOutcome.FAILED,
            attempts=2, verification_policy="schema_keys",
            verification_non_vacuous=True, authz_denial_event=False,
            postcondition_evidence=False,
        )
    ]
    s05_goal_after = evaluate_canonical_goal_completion(s05_step)
    s05_know_after = evaluate_canonical_knowledge_promotion(s05_step, s05_goal_after)
    results.append(ScenarioEvidence(
        scenario_id="S05",
        title="Capability execution fails",
        defect_reproduced_on_main=(
            s05_on["permission_checked_emitted"]
            and not s05_on["permission_denied_emitted"]
            and s05_on["task_failed_emitted"]
            and len(s05_on["false_policy_denial_beliefs"]) > 0
        ),
        memory_on_before=s05_on,
        memory_off_before=s05_off,
        canonical_after={"goal": asdict(s05_goal_after), "knowledge": asdict(s05_know_after)},
        summary_note="Even though permission.checked passed (permission.denied never emitted) and FileNotFoundError occurred in execution, deriver.py:67 persists the false permission belief 'is not permitted by current policy'.",
    ))

    # ------------------------------------------------------------------
    # S06: HTTP response has valid shape but unsuccessful status (503)
    # ------------------------------------------------------------------
    def _run_s06(mem_enabled: bool) -> dict[str, Any]:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db = root / "s06.db"
            policy = ResourcePolicy(
                allowed_scopes={"filesystem:read", "http:get"},
                boundaries={
                    "filesystem:path": RelativePathBoundary(),
                    "url": UrlBoundary(allowed_origins={"https://api.example"}),
                },
            )
            tx = FakeTransport({
                "https://api.example/err503": HttpResponse(
                    status=503, body="service unavailable", headers={}
                )
            })
            e1 = build_engine(db_path=db, sandbox_root=root, policy=policy, memory=mem_enabled, cognition=mem_enabled)
            e1.registry.register(HttpGetCapability(transport=tx, allowed_origins={"https://api.example"}))
            goal1, t1 = _drive_goal(e1, "fetch https://api.example/err503")
            goal1_status = goal1.status.value
            task1_status = t1.status.value if t1 else None
            _drive_goal(e1, "fetch https://api.example/down")
            e1.shutdown()

            e2 = build_engine(db_path=db, sandbox_root=root, policy=policy, memory=mem_enabled, cognition=mem_enabled)
            e2.registry.register(HttpGetCapability(transport=tx, allowed_origins={"https://api.example"}))
            beliefs = _active_beliefs(e2)
            g3 = e2.submit_goal("fetch https://api.example/down")
            t3 = e2.create_task(g3)
            r3 = e2.run_task(t3.id)
            e2.shutdown()
            return {
                "http503_goal_status": goal1_status,
                "http503_task_status": task1_status,
                "achievable_beliefs": [b for b in beliefs if "err503" in b[1] and "is achievable" in b[1]],
                "post_restart_retargeted_url": r3.steps[0].params.get("url"),
                "post_restart_retry_task_status": r3.status.value,
            }

    s06_on = _run_s06(True)
    s06_off = _run_s06(False)
    s06_step = [
        CanonicalStepRecord(
            0, "http.get", "get", "https://api.example/err503",
            required=True, outcome=CanonicalStepOutcome.FAILED,
            attempts=2, verification_policy="http_status_2xx",
            verification_non_vacuous=True, http_status=503,
            postcondition_evidence=False,
        )
    ]
    s06_goal_after = evaluate_canonical_goal_completion(s06_step)
    s06_know_after = evaluate_canonical_knowledge_promotion(s06_step, s06_goal_after)
    results.append(ScenarioEvidence(
        scenario_id="S06",
        title="HTTP response has valid shape but unsuccessful status",
        defect_reproduced_on_main=(
            s06_on["http503_goal_status"] == "completed"
            and s06_off["http503_task_status"] == "completed"
            and s06_on["post_restart_retargeted_url"] == "https://api.example/err503"
        ),
        memory_on_before=s06_on,
        memory_off_before=s06_off,
        canonical_after={"goal": asdict(s06_goal_after), "knowledge": asdict(s06_know_after)},
        summary_note="Both memory=True and memory=False mark HTTP 503 COMPLETED; memory=True additionally persists 'err503 is achievable' across restart and rewrites future fetches onto err503.",
    ))

    # ------------------------------------------------------------------
    # S07: Verification is unverifiable (vacuous schema_keys=[] + serialized verification_absent loss)
    # ------------------------------------------------------------------
    def _run_s07(mem_enabled: bool) -> dict[str, Any]:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db = root / "s07.db"
            e1 = build_engine(db_path=db, sandbox_root=root, memory=mem_enabled, cognition=mem_enabled)
            e1.registry.register(_EmptyReadCapability())
            g = e1.submit_goal("probe target.txt")
            t = e1.create_task(g)
            t.steps = [
                PlanStep(
                    0, "vacuous check", "custom.empty_read", "probe",
                    "filesystem:read", {"path": "target.txt"},
                    verification=VerificationPolicy("schema_keys", {"keys": []}),
                )
            ]
            e1.storage.save_task(t)
            rt = e1.run_task(t.id)
            e1.shutdown()

            e2 = build_engine(db_path=db, sandbox_root=root, memory=mem_enabled, cognition=mem_enabled)
            beliefs = _active_beliefs(e2)
            guidance = _guidance_list(e2)
            e2.shutdown()
            return {
                "task_status": rt.status.value,
                "step_status": rt.steps[0].status.value,
                "prefer_guidance": [g for g in guidance if g[0] == "prefer"],
                "achievable_beliefs": [b for b in beliefs if "is achievable" in b[1]],
            }

    s07_on = _run_s07(True)
    s07_off = _run_s07(False)
    s07_step = [
        CanonicalStepRecord(
            0, "custom.empty_read", "probe", "target.txt",
            required=True, outcome=CanonicalStepOutcome.UNVERIFIABLE,
            attempts=1, verification_policy="schema_keys",
            verification_non_vacuous=False, postcondition_evidence=False,
        )
    ]
    s07_goal_after = evaluate_canonical_goal_completion(s07_step)
    s07_know_after = evaluate_canonical_knowledge_promotion(s07_step, s07_goal_after)
    results.append(ScenarioEvidence(
        scenario_id="S07",
        title="Verification is unverifiable",
        defect_reproduced_on_main=(
            s07_on["step_status"] == "succeeded"
            and len(s07_on["prefer_guidance"]) > 0
            and len(s07_on["achievable_beliefs"]) > 0
        ),
        memory_on_before=s07_on,
        memory_off_before=s07_off,
        canonical_after={"goal": asdict(s07_goal_after), "knowledge": asdict(s07_know_after)},
        summary_note="Vacuous schema_keys=[] on empty observation `{}` becomes StepStatus.SUCCEEDED, minting prefer guidance and durable 'is achievable' beliefs across restart.",
    ))

    # ------------------------------------------------------------------
    # S08: Task interrupted before execution (cancelled goal conflates NOT_RUN with FAILED)
    # ------------------------------------------------------------------
    def _run_s08(mem_enabled: bool) -> dict[str, Any]:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text("ok\n")
            db = root / "s08.db"
            e1 = build_engine(db_path=db, sandbox_root=root, memory=mem_enabled, cognition=mem_enabled)
            g = e1.submit_goal("read README.md")
            t = e1.create_task(g)
            t.steps = [
                PlanStep(
                    0, "never run", "filesystem.read", "read",
                    "filesystem:read", {"path": "README.md"},
                    verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
                )
            ]
            e1.storage.save_task(t)
            if e1.goal_manager is not None:
                e1.goal_manager.cancel(g.id, reason="operator interrupted pre-execution")
            else:
                g.status = GoalStatus.CANCELLED
                e1.storage.save_goal(g)
            e1.shutdown()

            # Restart and invoke run_task on the interrupted pre-execution task
            e2 = build_engine(db_path=db, sandbox_root=root, memory=mem_enabled, cognition=mem_enabled)
            res = e2.run_task(t.id)
            ev_kinds = [e.kind for e in e2.storage.list_events(t.id)]
            e2.shutdown()
            return {
                "step_attempts": res.steps[0].attempts,
                "capability_executed": "capability.executed" in ev_kinds,
                "post_restart_step_status": res.steps[0].status.value,
                "post_restart_task_status": res.status.value,
            }

    s08_on = _run_s08(True)
    s08_off = _run_s08(False)
    s08_step = [
        CanonicalStepRecord(
            0, "filesystem.read", "read", "README.md",
            required=True, outcome=CanonicalStepOutcome.NOT_RUN,
            attempts=0, verification_policy="schema_keys",
            verification_non_vacuous=True, postcondition_evidence=False,
        )
    ]
    s08_goal_after = evaluate_canonical_goal_completion(s08_step)
    s08_know_after = evaluate_canonical_knowledge_promotion(s08_step, s08_goal_after)
    results.append(ScenarioEvidence(
        scenario_id="S08",
        title="Task interrupted before execution",
        defect_reproduced_on_main=(
            s08_on["step_attempts"] == 0
            and not s08_on["capability_executed"]
            and s08_on["post_restart_step_status"] == "failed"
        ),
        memory_on_before=s08_on,
        memory_off_before=s08_off,
        canonical_after={"goal": asdict(s08_goal_after), "knowledge": asdict(s08_know_after)},
        summary_note="With 0 attempts and no capability execution, engine.py:2898 overwrites step.status to FAILED instead of NOT_RUN when resumed against a cancelled goal.",
    ))

    # ------------------------------------------------------------------
    # S09: Mutation becomes in-doubt after a crash (duplicate non-idempotent append!)
    # ------------------------------------------------------------------
    def _run_s09(mem_enabled: bool) -> dict[str, Any]:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "ledger.log").write_text("", encoding="utf-8")
            db = root / "s09.db"
            policy = ResourcePolicy(
                allowed_scopes={"filesystem:read", "filesystem:write"},
                risk_deny=set(),
                risk_approve=set(),
                boundaries={"filesystem:path": RelativePathBoundary()},
            )
            e1 = build_engine(db_path=db, sandbox_root=root, policy=policy, memory=mem_enabled, cognition=mem_enabled)
            e1.lock_ttl_seconds = 0.01
            e1.registry.register(_CrashOnceAppendCapability(root))
            g = e1.submit_goal("append single entry to ledger.log")
            t = e1.create_task(g)
            t.steps = [
                PlanStep(
                    0, "append entry", "filesystem.append", "append",
                    "filesystem:write", {"path": "ledger.log", "content": "ONCE\n"},
                    verification=VerificationPolicy("append_verified"),
                )
            ]
            e1.storage.save_task(t)
            try:
                e1.run_task(t.id)
            except BaseException:
                pass
            after_crash_lines = (root / "ledger.log").read_text().splitlines()
            e1.shutdown()

            time.sleep(0.03)
            e2 = build_engine(db_path=db, sandbox_root=root, policy=policy, memory=mem_enabled, cognition=mem_enabled)
            resumed = e2.run_task(t.id)
            after_resume_lines = (root / "ledger.log").read_text().splitlines()
            beliefs = _active_beliefs(e2)
            e2.shutdown()
            return {
                "lines_after_crash": len(after_crash_lines),
                "lines_after_restart_resume": len(after_resume_lines),
                "resumed_task_status": resumed.status.value,
                "achievable_beliefs": [b for b in beliefs if "is achievable" in b[1]],
            }

    s09_on = _run_s09(True)
    s09_off = _run_s09(False)
    s09_step = [
        CanonicalStepRecord(
            0, "filesystem.append", "append", "ledger.log",
            required=True, outcome=CanonicalStepOutcome.IN_DOUBT,
            attempts=1, verification_policy="append_verified",
            verification_non_vacuous=True, postcondition_evidence=False,
        )
    ]
    s09_goal_after = evaluate_canonical_goal_completion(
        s09_step, has_open_recovery_or_in_doubt=True
    )
    s09_know_after = evaluate_canonical_knowledge_promotion(s09_step, s09_goal_after)
    results.append(ScenarioEvidence(
        scenario_id="S09",
        title="Mutation becomes in-doubt after a crash",
        defect_reproduced_on_main=(
            s09_on["lines_after_crash"] == 1
            and s09_on["lines_after_restart_resume"] == 2
            and s09_on["resumed_task_status"] == "completed"
        ),
        memory_on_before=s09_on,
        memory_off_before=s09_off,
        canonical_after={"goal": asdict(s09_goal_after), "knowledge": asdict(s09_know_after)},
        summary_note="Both memory=True and memory=False silently replay non-idempotent append after crash (duplicating 'ONCE' twice), report COMPLETED, and (with memory=True) promote 'is achievable' beliefs.",
    ))

    # ------------------------------------------------------------------
    # S10: Repeated attempts produce conflicting observations
    # ------------------------------------------------------------------
    def _run_s10(mem_enabled: bool) -> dict[str, Any]:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "volatile.txt"
            target.write_text("v1\n")
            db = root / "s10.db"
            e1 = build_engine(db_path=db, sandbox_root=root, memory=mem_enabled, cognition=mem_enabled)
            _drive_goal(e1, "read volatile.txt")
            target.unlink()  # resource disappears -> conflicting outcome on attempt 2!
            _drive_goal(e1, "read volatile.txt")
            e1.shutdown()

            e2 = build_engine(db_path=db, sandbox_root=root, memory=mem_enabled, cognition=mem_enabled)
            beliefs = _active_beliefs(e2)
            guidance = _guidance_list(e2)
            e2.shutdown()
            return {
                "simultaneous_active_beliefs_for_volatile": [
                    b for b in beliefs if "volatile.txt" in b[1]
                ],
                "simultaneous_guidance_for_volatile": [
                    g for g in guidance if g[2] == "volatile.txt"
                ],
            }

    s10_on = _run_s10(True)
    s10_off = _run_s10(False)
    s10_step = [
        CanonicalStepRecord(
            0, "filesystem.read", "read", "volatile.txt",
            required=True, outcome=CanonicalStepOutcome.FAILED,
            attempts=2, verification_policy="schema_keys",
            verification_non_vacuous=True, postcondition_evidence=False,
        )
    ]
    s10_goal_after = evaluate_canonical_goal_completion(s10_step)
    s10_know_after = evaluate_canonical_knowledge_promotion(
        s10_step, s10_goal_after, prior_succeeded_resources={"volatile.txt"}
    )
    results.append(ScenarioEvidence(
        scenario_id="S10",
        title="Repeated attempts produce conflicting observations",
        defect_reproduced_on_main=(
            len(s10_on["simultaneous_active_beliefs_for_volatile"]) >= 2
            and len(s10_on["simultaneous_guidance_for_volatile"]) >= 2
        ),
        memory_on_before=s10_on,
        memory_off_before=s10_off,
        canonical_after={"goal": asdict(s10_goal_after), "knowledge": asdict(s10_know_after)},
        summary_note="SQLiteCognitiveStore keeps BOTH 'volatile.txt is achievable' AND 'volatile.txt is not permitted' active simultaneously, and guidance emits both avoid and prefer.",
    ))

    # ------------------------------------------------------------------
    # S11: False guidance already exists in memory
    # ------------------------------------------------------------------
    def _run_s11(mem_enabled: bool) -> dict[str, Any]:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db = root / "s11.db"
            e1 = build_engine(db_path=db, sandbox_root=root, memory=mem_enabled, cognition=mem_enabled)
            if mem_enabled:
                # Seed false guidance via an all-skipped task (as produced by S01)
                gp = e1.submit_goal("seed poisoned ghost.txt")
                tp = e1.create_task(gp)
                tp.steps = [
                    PlanStep(
                        0, "ghost", "filesystem.read", "read",
                        "filesystem:read", {"path": "ghost_poison.txt"},
                        status=StepStatus.SKIPPED, skipped_reason="legacy skip",
                    )
                ]
                e1.storage.save_task(tp)
                e1.run_task(tp.id)
            _drive_goal(e1, "read missing_user_doc.txt")
            e1.shutdown()

            e2 = build_engine(db_path=db, sandbox_root=root, memory=mem_enabled, cognition=mem_enabled)
            gn = e2.submit_goal("read missing_user_doc.txt")
            tn = e2.create_task(gn)
            rn = e2.run_task(tn.id)
            e2.shutdown()
            return {
                "retargeted_to_poisoned_ghost": rn.steps[0].params.get("path") == "ghost_poison.txt",
                "planned_path": rn.steps[0].params.get("path"),
                "task_status": rn.status.value,
            }

    s11_on = _run_s11(True)
    s11_off = _run_s11(False)
    s11_step = [
        CanonicalStepRecord(
            0, "filesystem.read", "read", "missing_user_doc.txt",
            required=True, outcome=CanonicalStepOutcome.FAILED,
            attempts=2, verification_policy="schema_keys",
            verification_non_vacuous=True, postcondition_evidence=False,
        )
    ]
    s11_goal_after = evaluate_canonical_goal_completion(s11_step)
    s11_know_after = evaluate_canonical_knowledge_promotion(
        s11_step, s11_goal_after, preexisting_unverified_prefers={"ghost_poison.txt"}
    )
    results.append(ScenarioEvidence(
        scenario_id="S11",
        title="False guidance already exists in memory",
        defect_reproduced_on_main=bool(s11_on["retargeted_to_poisoned_ghost"]),
        memory_on_before=s11_on,
        memory_off_before=s11_off,
        canonical_after={"goal": asdict(s11_goal_after), "knowledge": asdict(s11_know_after)},
        summary_note="Pre-existing unverified 'completed' episode in SQLiteMemoryStore is trusted across restart without provenance re-validation, rewriting unrelated plans onto ghost_poison.txt.",
    ))

    # ------------------------------------------------------------------
    # S12: A later successful execution genuinely validates a previously failed objective
    # ------------------------------------------------------------------
    def _run_s12(mem_enabled: bool) -> dict[str, Any]:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db = root / "s12.db"
            e1 = build_engine(db_path=db, sandbox_root=root, memory=mem_enabled, cognition=mem_enabled)
            # Cycle 1: report.txt absent -> legitimate failure
            _drive_goal(e1, "read report.txt")

            # Now report.txt is genuinely created and a direct task validates it!
            (root / "report.txt").write_text("VALIDATED PAYLOAD\n", encoding="utf-8")
            g2 = e1.submit_goal("validated direct read of report.txt")
            t2 = e1.create_task(g2)
            t2.steps = [
                PlanStep(
                    0, "read report", "filesystem.read", "read",
                    "filesystem:read", {"path": "report.txt"},
                    verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
                )
            ]
            e1.storage.save_task(t2)
            r2 = e1.run_task(t2.id)
            e1.shutdown()

            # Restart and submit subsequent 'read report.txt' goal!
            e2 = build_engine(db_path=db, sandbox_root=root, memory=mem_enabled, cognition=mem_enabled)
            beliefs = _active_beliefs(e2)
            g3 = e2.submit_goal("read report.txt")
            t3 = e2.create_task(g3)
            r3 = e2.run_task(t3.id)
            e2.shutdown()
            return {
                "cycle2_validated_step": r2.steps[0].status.value,
                "post_restart_cycle3_step_status": r3.steps[0].status.value,
                "post_restart_cycle3_read_content": (r3.steps[0].result or {}).get("content"),
                "stale_denial_belief_still_active": any(
                    "report.txt" in b[1] and "not permitted" in b[1] for b in beliefs
                ),
            }

    s12_on = _run_s12(True)
    s12_off = _run_s12(False)
    s12_step = [
        CanonicalStepRecord(
            0, "filesystem.read", "read", "report.txt",
            required=True, outcome=CanonicalStepOutcome.SUCCEEDED,
            attempts=1, verification_policy="schema_keys",
            verification_non_vacuous=True, postcondition_evidence=True,
        )
    ]
    s12_goal_after = evaluate_canonical_goal_completion(s12_step)
    s12_know_after = evaluate_canonical_knowledge_promotion(
        s12_step, s12_goal_after, prior_failed_resources={"report.txt"}
    )
    results.append(ScenarioEvidence(
        scenario_id="S12",
        title="Later successful execution genuinely validates previously failed objective",
        defect_reproduced_on_main=(
            s12_on["cycle2_validated_step"] == "succeeded"
            and s12_on["post_restart_cycle3_step_status"] == "skipped"
            and s12_off["post_restart_cycle3_step_status"] == "succeeded"
        ),
        memory_on_before=s12_on,
        memory_off_before=s12_off,
        canonical_after={"goal": asdict(s12_goal_after), "knowledge": asdict(s12_know_after)},
        summary_note="Even after Cycle 2 genuinely executes & verifies report.txt, Cycle 3 (memory=True) STILL skips report.txt due to unsuperseded stale avoid guidance — performing strictly worse than memory=False!",
    ))

    return results


def format_summary_table(scenarios: list[ScenarioEvidence]) -> str:
    lines = [
        "=" * 118,
        "ARION ROUND 2.1 — 12-SCENARIO EMPIRICAL BEFORE (main@8e490eff) vs. AFTER (CANONICAL OUTCOME CONTRACT) MATRIX",
        "=" * 118,
        f"{'ID':<4} | {'Scenario':<54} | {'Defect@main':<11} | {'AFTER Goal':<10} | {'AFTER Prefer / Supersede'}",
        "-" * 118,
    ]
    for s in scenarios:
        g_after = s.canonical_after["goal"]["canonical_goal_status"]
        k_after = s.canonical_after["knowledge"]
        pref = list(k_after["promote_positive_prefer"])
        sup = list(k_after["superseded_stale_avoid"])
        quar = list(k_after["quarantined_false_prefer"])
        vol = list(k_after["volatility_reprobe_resources"])
        note = f"prefer={pref}"
        if sup:
            note += f" supersede={sup}"
        if quar:
            note += f" quarantine={quar}"
        if vol:
            note += f" volatile={vol}"
        lines.append(
            f"{s.scenario_id:<4} | {s.title[:54]:<54} | {str(s.defect_reproduced_on_main):<11} | {g_after:<10} | {note}"
        )
    lines.append("=" * 118)
    reproduced_count = sum(1 for s in scenarios if s.defect_reproduced_on_main)
    lines.append(
        f"Total scenarios reproduced as confirmed defects/gaps on main@8e490eff: {reproduced_count}/{len(scenarios)}"
    )
    return "\n".join(lines)


def main() -> None:
    scenarios = run_all_scenarios()
    summary = format_summary_table(scenarios)
    print(summary)

    evidence_dir = REPO_ROOT / "docs" / "evidence"
    evidence_dir.mkdir(parents=True, exist_ok=True)
    (evidence_dir / "round-2-1-before-after-matrix.json").write_text(
        json.dumps([asdict(s) for s in scenarios], indent=2) + "\n",
        encoding="utf-8",
    )
    (evidence_dir / "round-2-1-before-after-summary.txt").write_text(
        summary + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
