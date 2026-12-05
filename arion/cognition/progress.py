"""Deterministic progress evaluation (ADR-016).

ProgressEvaluator is a seam that evaluates a goal's progress from:

  - completed / failed / skipped work (task steps)
  - blockers
  - outstanding plan steps (latest plan version)
  - world-state changes since the last evaluation

It returns a structured ProgressResult:

  progress (0..1), status, blockers, next_action, evidence (with provenance)

Deterministic, model-independent, and INFORMATIONAL - it can never authorize
anything. It only recommends the next action for the goal loop.

next_action values:
  none              - terminal goal (no action)
  paused            - goal is paused
  await_approval    - a task is AWAITING_APPROVAL; stop cleanly (no spin), the
                      goal is durably BLOCKED with an approval_pending blocker
  resolve_blocker   - goal is blocked; do not execute
  continue          - run the next task for outstanding plan steps
  replan            - a task failed, the world materially changed, or a
                      missing-capability blocker became satisfiable; produce a
                      NEW plan version
  skipped_work      - required steps of the LATEST plan were SKIPPED (memory
                      guidance) and never succeeded: the goal's work was not
                      performed. Block durably with a work_skipped blocker;
                      never report completion (issue #22 F03)
  complete          - all required plan steps succeeded and no blockers
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from arion.state.models import Goal, GoalStatus, StepOutcome, StepStatus, TaskStatus, classify_step_outcome
from arion.state.outcomes import step_is_required, step_was_denied


@dataclass
class PostconditionVerdict:
    """GOAL-9: independent external-world postcondition verdict."""

    status: str  # "satisfied" | "unknown" | "unsatisfied"
    reason: str = ""
    evidence: dict[str, Any] = field(default_factory=dict)


class PostconditionEvaluator(Protocol):
    """Evaluates whether a goal's external-world postcondition actually holds."""

    def evaluate(
        self,
        goal: Goal,
        tasks: list,
        world_state: dict | None = None,
    ) -> PostconditionVerdict: ...


class DeterministicPostconditionEvaluator:
    """GOAL-9 external-world postcondition producer for filesystem mutations.

    Verifies observed external filesystem state inside `sandbox_root` rather
    than trusting step/task/episode labels alone. When a completed required
    write/append target is missing or tampered on disk, reports `unsatisfied`.
    """

    def __init__(self, sandbox_root: str | Path | None = None):
        self.sandbox_root = Path(sandbox_root).resolve() if sandbox_root is not None else None

    def evaluate(
        self,
        goal: Goal,
        tasks: list,
        world_state: dict | None = None,
    ) -> PostconditionVerdict:
        if self.sandbox_root is None:
            return PostconditionVerdict(status="satisfied", reason="no external sandbox bound")
        checked = 0
        for task in tasks:
            for step in getattr(task, "steps", []) or []:
                if not step_is_required(step) or step.status != StepStatus.SUCCEEDED:
                    continue
                if step.capability not in ("filesystem.write", "filesystem.append"):
                    continue
                rel = (step.params or {}).get("path")
                if not isinstance(rel, str) or not rel:
                    continue
                target = (self.sandbox_root / rel).resolve()
                try:
                    target.relative_to(self.sandbox_root)
                except ValueError:
                    return PostconditionVerdict(
                        status="unsatisfied",
                        reason=f"external path {rel!r} escaped sandbox",
                        evidence={"path": rel},
                    )
                if not target.is_file():
                    return PostconditionVerdict(
                        status="unsatisfied",
                        reason=f"expected postcondition file {rel!r} missing on disk",
                        evidence={"path": rel},
                    )
                content = (step.params or {}).get("content")
                if isinstance(content, str):
                    try:
                        actual = target.read_text(encoding="utf-8", errors="replace")
                    except OSError as exc:
                        return PostconditionVerdict(
                            status="unsatisfied",
                            reason=f"cannot read postcondition file {rel!r}: {exc}",
                            evidence={"path": rel},
                        )
                    if step.action == "write" and actual != content:
                        return PostconditionVerdict(
                            status="unsatisfied",
                            reason=f"external file {rel!r} content does not match written postcondition",
                            evidence={"path": rel},
                        )
                    if step.action == "append" and content and not actual.endswith(content):
                        return PostconditionVerdict(
                            status="unsatisfied",
                            reason=f"external file {rel!r} does not reflect appended postcondition",
                            evidence={"path": rel},
                        )
                checked += 1
        return PostconditionVerdict(
            status="satisfied",
            reason="observed external state satisfies goal postconditions",
            evidence={"checked_mutations": checked},
        )


@dataclass
class ProgressResult:
    """Structured progress evaluation for a goal."""

    goal_id: str
    progress: float                      # 0..1
    status: str                          # suggested goal status
    blockers: list[dict[str, Any]] = field(default_factory=list)
    next_action: str = "continue"
    evidence: dict[str, Any] = field(default_factory=dict)  # counts + provenance

    def to_dict(self) -> dict[str, Any]:
        return {
            "goal_id": self.goal_id,
            "progress": round(self.progress, 3),
            "status": self.status,
            "blockers": self.blockers,
            "next_action": self.next_action,
            "evidence": self.evidence,
        }


class ProgressEvaluator(Protocol):
    def evaluate(self, goal: Goal, tasks: list, latest_plan: dict | None,
                 world_changes: list | None = None, world_state: dict | None = None) -> ProgressResult: ...


def canonical_exact_task(tasks: list, plan_version) -> Any:
    """The deterministic canonical task implementing an exact plan version.

    ADR-051/053 selection: exact-version matches ordered by
    ``(created_at, task_id)`` — the first is canonical; retained noncanonical
    duplicates are historical. Shared by progress evaluation (coordination
    authority) and pending-task selection so both use ONE definition of the
    authoritative latest-plan task.
    """
    exact = [task for task in tasks if task.plan_version == plan_version]
    if not exact:
        return None
    return sorted(exact, key=lambda task: (task.created_at, task.id))[0]


class DeterministicProgressEvaluator:
    """Deterministic progress evaluation (reference path, offline).

    Coordination/progress authority (ADR-053) is scoped to the canonical
    task implementing the LATEST immutable plan version (with the legacy
    unversioned fallback when no exact task exists). Superseded versions and
    retained noncanonical duplicates remain observable history but never
    coordinate the current goal.

    Rules (first match wins):
      1. terminal goal status           -> next_action "none"
      2. paused                         -> next_action "paused"
      3. AUTHORITATIVE task AWAITING_APPROVAL
                                       -> next_action "await_approval" (durable
                                          BLOCKED; never spin)
      3b. AUTHORITATIVE task durably waiting on a mutation lock
                                       -> next_action "await_lock"
      4. blockers present:
         - missing_capability blockers whose capabilities are ALL present in
           the current world state -> next_action "replan" (capability_available)
         - otherwise                -> next_action "resolve_blocker"
      5. a resumable (non-terminal) authoritative task implements the LATEST
         plan version -> next_action "continue" (resume it; never abandon
         in-flight work - e.g. an approved task - merely because the world
         changed)
      6. world changes since last eval -> next_action "replan" (material)
      7. no plan / no tasks            -> next_action "continue" (first plan)
      8. an AUTHORITATIVE task failed  -> next_action "replan"
      9. all plan steps succeeded      -> next_action "complete"
      10. outstanding steps remain     -> next_action "continue"
    """

    @staticmethod
    def _registered_capabilities(world_state: dict | None) -> list:
        if not world_state:
            return []
        reg = world_state.get("registered_capabilities") or {}
        if isinstance(reg, dict):
            return list(reg.get("value", []) or [])
        if isinstance(reg, list):
            return list(reg)
        return []

    def evaluate(
        self,
        goal: Goal,
        tasks: list,
        latest_plan: dict | None,
        world_changes: list | None = None,
        world_state: dict | None = None,
        *,
        events_by_task: dict[str, list] | None = None,
        postcondition_evaluator: PostconditionEvaluator | None = None,
    ) -> ProgressResult:
        world_changes = world_changes or []
        status = goal.status_value

        # Terminal / paused goals: no action.
        if goal.status in (GoalStatus.COMPLETED, GoalStatus.FAILED, GoalStatus.CANCELLED):
            return ProgressResult(
                goal_id=goal.id, progress=1.0 if goal.status == GoalStatus.COMPLETED else 0.0,
                status=status, next_action="none",
                evidence={"terminal": True, "goal_version": goal.version},
            )
        if goal.status == GoalStatus.PAUSED:
            return ProgressResult(
                goal_id=goal.id, progress=goal.progress_metadata.get("progress", 0.0),
                status=status, next_action="paused",
                evidence={"paused": True, "goal_version": goal.version},
            )

        evidence: dict[str, Any] = {
            "goal_version": goal.version,
            "tasks": len(tasks),
            "completed": 0, "failed": 0, "skipped": 0, "pending": 0,
            "awaiting_approval": 0,
            "waiting_for_lock": 0,
            "plan_versions": 0,
            "world_changes": [w.to_dict() if hasattr(w, "to_dict") else w for w in world_changes[:10]],
        }
        blockers = list(goal.blockers or [])

        # Task-status totals remain observational over the FULL task history
        # (ADR-048): historical rows stay visible without holding authority.
        for t in tasks:
            st = t.status.value if hasattr(t.status, "value") else str(t.status)
            if st == TaskStatus.COMPLETED.value:
                evidence["completed"] += 1
            elif st == TaskStatus.FAILED.value:
                evidence["failed"] += 1
            else:
                evidence["pending"] += 1
        for t in tasks:
            for s in getattr(t, "steps", []):
                if s.status == StepStatus.SKIPPED:
                    evidence["skipped"] += 1

        plan_steps = 0
        plan_summary: list[dict[str, Any]] = []
        latest_version = None
        authoritative_tasks = list(tasks)
        expected_indices: set[int] = set()
        if latest_plan is not None:
            try:
                plan_summary = list(latest_plan.get("plan_summary") or [])
                plan_steps = len(plan_summary)
            except (AttributeError, TypeError):
                plan_summary = []
                plan_steps = 0
            latest_version = latest_plan.get("plan_version")
            exact_latest = [
                task for task in tasks
                if task.plan_version == latest_version
            ]
            # Revision-era tasks carry an exact version. Unversioned tasks are
            # accepted only when no exact implementing task exists, preserving
            # legacy snapshots without letting them inflate current work.
            #
            # ADR-053: coordination/progress authority belongs to the single
            # deterministic CANONICAL exact-version task (the ADR-051
            # selection). Retained noncanonical duplicates and superseded
            # versions are historical state: they never coordinate the
            # current goal.
            canonical = canonical_exact_task(tasks, latest_version)
            if canonical is not None:
                authoritative_tasks = [canonical]
            else:
                authoritative_tasks = [
                    task for task in tasks if task.plan_version is None
                ]
            for position, item in enumerate(plan_summary):
                index = item.get("index", position) if isinstance(item, dict) else position
                if isinstance(index, int) and not isinstance(index, bool):
                    expected_indices.add(index)
                else:
                    expected_indices.add(position)
            evidence["plan_versions"] = plan_steps
            evidence["latest_plan_version"] = latest_version
            evidence["latest_plan_tasks"] = len(authoritative_tasks)

        # ADR-053: coordination state is scanned ONLY over authoritative
        # latest-plan work. A superseded or noncanonical task awaiting an
        # approval or parked on a mutation lock keeps its durable history but
        # loses the ability to block, park, or redirect current progress.
        awaiting: list[dict[str, Any]] = []
        lock_waiters: list[dict[str, Any]] = []
        for t in authoritative_tasks:
            st = t.status.value if hasattr(t.status, "value") else str(t.status)
            if st == TaskStatus.AWAITING_APPROVAL.value:
                evidence["awaiting_approval"] += 1
                awaiting.append({
                    "task_id": t.id,
                    "step_index": t.current_step,
                    "plan_version": t.plan_version,
                })
            if (st not in (TaskStatus.COMPLETED.value, TaskStatus.FAILED.value)
                    and getattr(t, "lock_wait", None)):
                # ADR-022: a task waiting (bounded) on a mutation lock is
                # its own durable state - distinct from approval-pending,
                # missing capability, recovery, and terminal failure.
                evidence["waiting_for_lock"] += 1
                lock_waiters.append({
                    "task_id": t.id,
                    "step_index": t.current_step,
                    "plan_version": t.plan_version,
                    "resource_kind": t.lock_wait.get("resource_kind"),
                    "resource": t.lock_wait.get("resource"),
                    "waiter_id": t.lock_wait.get("waiter_id"),
                    "position": t.lock_wait.get("position"),
                    "deadline": t.lock_wait.get("deadline"),
                    "attempts": t.lock_wait.get("attempts"),
                    "next_retry": t.lock_wait.get("next_retry"),
                })

        # Historical totals remain observational. Completion/progress authority
        # is scoped to unique step indices implemented by the latest plan.
        succeeded_steps = 0
        skipped_steps = 0
        for task in tasks:
            for step in getattr(task, "steps", []):
                if step.status == StepStatus.SUCCEEDED:
                    succeeded_steps += 1
                elif step.status == StepStatus.SKIPPED:
                    skipped_steps += 1
        evidence["succeeded_steps"] = succeeded_steps
        evidence["skipped_steps_total"] = skipped_steps

        latest_succeeded: set[int] = set()
        latest_succeeded_required: set[int] = set()
        latest_skipped: set[int] = set()
        latest_skipped_optional: set[int] = set()
        latest_failed_optional: set[int] = set()
        latest_skipped_required: set[int] = set()
        latest_denied_required: set[int] = set()
        denied_details: list[dict[str, Any]] = []
        latest_unverifiable: set[int] = set()
        required_by_index: dict[int, bool] = {}
        for pos, item in enumerate(plan_summary):
            if isinstance(item, dict):
                idx = item.get("index", pos)
                if isinstance(idx, int) and not isinstance(idx, bool):
                    required_by_index[idx] = False if item.get("required") is False else True
        for task in authoritative_tasks:
            t_events = (events_by_task or {}).get(task.id)
            for step in getattr(task, "steps", []):
                step_required = (
                    (False if getattr(step, "required", required_by_index.get(step.index, True)) is False else True)
                    and getattr(step, "optional", False) is not True
                )
                if step.status == StepStatus.SUCCEEDED:
                    outcome = classify_step_outcome(step, terminal_task=True)
                    if outcome == StepOutcome.UNVERIFIABLE:
                        latest_unverifiable.add(step.index)
                    else:
                        latest_succeeded.add(step.index)
                        if step_required:
                            latest_succeeded_required.add(step.index)
                elif step.status == StepStatus.SKIPPED:
                    latest_skipped.add(step.index)
                    if step_required:
                        latest_skipped_required.add(step.index)
                    else:
                        latest_skipped_optional.add(step.index)
                elif step.status == StepStatus.FAILED:
                    persisted_out = getattr(step, "outcome", None)
                    is_denied = (
                        persisted_out == StepOutcome.DENIED.value
                        or step_was_denied(t_events, step.index)
                    )
                    if step_required:
                        if is_denied:
                            latest_denied_required.add(step.index)
                            denied_details.append({
                                "step_index": step.index,
                                "capability": step.capability,
                                "action": step.action,
                                "reason": "authorization denied",
                            })
                    else:
                        outcome = classify_step_outcome(step, terminal_task=True)
                        if outcome != StepOutcome.IN_DOUBT:
                            latest_failed_optional.add(step.index)
        handled_indices = latest_succeeded | latest_skipped_optional | latest_failed_optional
        skipped_only = {
            index for index in expected_indices
            if index in latest_skipped_required and index not in latest_succeeded
        }
        evidence["latest_succeeded_steps"] = len(latest_succeeded)
        evidence["latest_skipped_steps"] = len(latest_skipped)
        evidence["latest_skipped_required_steps"] = len(latest_skipped_required)
        evidence["latest_skipped_optional_steps"] = len(latest_skipped_optional)
        evidence["latest_failed_optional_steps"] = len(latest_failed_optional)
        evidence["latest_skipped_only_steps"] = len(skipped_only)
        evidence["latest_unverifiable_steps"] = len(latest_unverifiable)
        evidence["latest_handled_steps"] = len(handled_indices)

        progress = 0.0
        if latest_plan is not None:
            if plan_steps:
                progress = min(1.0, len(latest_succeeded) / plan_steps)
        else:
            total_steps = max(succeeded_steps + evidence["failed"], 1)
            progress = min(1.0, succeeded_steps / total_steps)

        # Rule 3: a task awaiting approval -> stop cleanly (never spin), the
        # goal stays durably BLOCKED; approval-pending is distinct from a task
        # failure and from a missing capability.
        if awaiting:
            return ProgressResult(
                goal_id=goal.id, progress=progress,
                status=GoalStatus.BLOCKED.value if blockers else goal.status_value,
                blockers=blockers, next_action="await_approval",
                evidence={**evidence, "reason": "awaiting_approval",
                          "approval_pending_steps": awaiting[:10]},
            )

        # Rule 3b: a task durably waiting (bounded) for a mutation lock
        # (ADR-022) is its own state - coordination, never authorization. The
        # goal stays BLOCKED with an explainable lock_contention blocker; the
        # blocker clears when the live lock store reports the resource free.
        if lock_waiters:
            return ProgressResult(
                goal_id=goal.id, progress=progress,
                status=GoalStatus.BLOCKED.value if blockers else goal.status_value,
                blockers=blockers, next_action="await_lock",
                evidence={**evidence, "reason": "awaiting_lock",
                          "lock_waiting_steps": lock_waiters[:10]},
            )

        # A work_skipped blocker is a mirror of "the latest plan has required
        # steps that were skipped and never succeeded". Clear it once stale.
        stale_blockers: list[str] = []
        if blockers:
            kept_blockers: list[dict[str, Any]] = []
            for b in blockers:
                key = b.get("key") or b.get("type")
                if key == "work_skipped":
                    recorded_version = b.get("plan_version")
                    stale = (
                        not skipped_only
                        or (recorded_version is not None
                            and latest_version is not None
                            and recorded_version != latest_version)
                    )
                    if stale:
                        stale_blockers.append(key)
                        continue
                kept_blockers.append(b)
            blockers = kept_blockers
            if stale_blockers:
                evidence["stale_blockers"] = stale_blockers

        # Rule 4: blockers.
        # A missing_capability blocker whose required capabilities are ALL
        # present in the CURRENT world state is resolved -> replan
        # (capability_available). Any other blocker (e.g. approval_pending,
        # or a missing capability that is STILL missing) -> resolve_blocker.
        if blockers:
            missing_blocks = [
                b for b in blockers
                if (b.get("key") or b.get("type")) == "missing_capability"
                and (b.get("capabilities") or [])
            ]
            non_missing = [
                b for b in blockers
                if (b.get("key") or b.get("type")) != "missing_capability"
            ]
            caps = self._registered_capabilities(world_state)
            still_missing = [
                cap for b in missing_blocks for cap in (b.get("capabilities") or [])
                if cap not in caps
            ]
            if missing_blocks and not non_missing and not still_missing:
                return ProgressResult(
                    goal_id=goal.id, progress=progress, status=GoalStatus.ACTIVE.value,
                    blockers=[], next_action="replan",
                    evidence={**evidence, "reason": "capability_available",
                              "cleared_blockers": ["missing_capability"]},
                )
            return ProgressResult(
                goal_id=goal.id, progress=progress, status=GoalStatus.BLOCKED.value,
                blockers=blockers, next_action="resolve_blocker",
                evidence={**evidence, "reason": "blocked"},
            )

        # Rule 5: a resumable task for the LATEST plan version takes priority
        # over a world-change replan - never abandon in-flight work (e.g. an
        # approved step awaiting resume) just because the world changed.
        if latest_plan is not None:
            resumable = [
                task for task in authoritative_tasks
                if task.status not in (TaskStatus.COMPLETED, TaskStatus.FAILED)
                and task.status != TaskStatus.AWAITING_APPROVAL
            ]
            if resumable:
                return ProgressResult(
                    goal_id=goal.id, progress=progress, status=goal.status_value,
                    blockers=[], next_action="continue",
                    evidence={**evidence, "reason": "resume_pending",
                              "resume_task_id": resumable[0].id},
                )

        # Rule 6: world changed materially -> replan
        if world_changes:
            return ProgressResult(
                goal_id=goal.id, progress=progress, status=GoalStatus.ACTIVE.value,
                blockers=[], next_action="replan",
                evidence={**evidence, "reason": "world_changed",
                          "world_change_keys": [w.key for w in world_changes[:10]]},
            )

        # Rule 7: no plan yet -> continue (first plan)
        if latest_plan is None:
            return ProgressResult(
                goal_id=goal.id, progress=0.0, status=GoalStatus.ACTIVE.value,
                blockers=[], next_action="continue",
                evidence={**evidence, "reason": "initial_plan"},
            )

        # A failed task in the authoritative latest-plan task set is unresolved
        # work. Superseded versions and unversioned rows ignored in favor of an
        # exact latest implementation cannot block or complete current work.
        latest_failed = [
            task for task in authoritative_tasks
            if task.status == TaskStatus.FAILED
        ]
        non_skip_failed = [
            task for task in latest_failed
            if getattr(task, "error", None) != "required step(s) skipped (not executed)"
        ]
        evidence["latest_plan_failed"] = len(latest_failed)

        # Rule 8: every distinct expected step of the LATEST version is handled
        # (SUCCEEDED with verification, or explicitly OPTIONAL SKIPPED) with at
        # least one genuinely succeeded step, zero skipped required steps, zero
        # unverifiable steps, and no unresolved latest failure.
        complete_indices = (
            plan_steps > 0
            and len(expected_indices) == plan_steps
            and expected_indices.issubset(handled_indices)
            and len(latest_succeeded_required) > 0
            and not skipped_only
            and not latest_unverifiable
            and not latest_denied_required
        )
        if complete_indices and not latest_failed:
            if postcondition_evaluator is not None:
                verdict = postcondition_evaluator.evaluate(goal, authoritative_tasks, world_state)
                pc_status = getattr(verdict, "status", "unknown")
                pc_ev = {
                    "status": pc_status,
                    "reason": getattr(verdict, "reason", ""),
                    "evidence": getattr(verdict, "evidence", {}),
                }
                if pc_status == "unknown":
                    return ProgressResult(
                        goal_id=goal.id, progress=progress, status=GoalStatus.ACTIVE.value,
                        blockers=[], next_action="verify_postcondition",
                        evidence={**evidence, "reason": "postcondition_unknown", "postcondition": pc_ev},
                    )
                if pc_status != "satisfied":
                    return ProgressResult(
                        goal_id=goal.id, progress=progress, status=GoalStatus.ACTIVE.value,
                        blockers=[], next_action="replan",
                        evidence={**evidence, "reason": "postcondition_unsatisfied", "postcondition": pc_ev},
                    )
            return ProgressResult(
                goal_id=goal.id, progress=1.0, status=GoalStatus.COMPLETED.value,
                blockers=[], next_action="complete",
                evidence={**evidence, "reason": "all_work_complete"},
            )

        # Rule 9a (GOAL-4): required step(s) refused by authorization -> block durably
        if latest_denied_required:
            cleared_pv = (goal.progress_metadata or {}).get("cleared_denied_plan_version")
            if cleared_pv is not None and latest_version == cleared_pv:
                return ProgressResult(
                    goal_id=goal.id, progress=progress, status=GoalStatus.ACTIVE.value,
                    blockers=[], next_action="replan",
                    evidence={**evidence, "reason": "authorization_context_changed"},
                )
            blocker = {
                "type": "authorization_denied",
                "plan_version": latest_version,
                "steps": denied_details[:10],
                "detail": (
                    f"{len(latest_denied_required)} required step(s) of plan v{latest_version} "
                    "were denied by authorization"
                ),
            }
            return ProgressResult(
                goal_id=goal.id, progress=progress,
                status=GoalStatus.BLOCKED.value, blockers=[blocker],
                next_action="blocked_denied",
                evidence={**evidence, "reason": "authorization_denied",
                          "denied_steps": denied_details[:10]},
            )

        # Rule 9: unresolved non-skip failure or unverifiable work -> replan
        if non_skip_failed or latest_unverifiable:
            reason = "unverified_work" if latest_unverifiable else "task_failed"
            return ProgressResult(
                goal_id=goal.id, progress=progress, status=GoalStatus.ACTIVE.value,
                blockers=[], next_action="replan",
                evidence={**evidence, "reason": reason},
            )

        # Rule 9b (F03): required steps of the latest plan were SKIPPED and
        # never succeeded -> durably block with work_skipped (never complete).
        if skipped_only:
            details: list[dict[str, Any]] = []
            for task in authoritative_tasks:
                for step in getattr(task, "steps", []):
                    if step.index in skipped_only and step.status == StepStatus.SKIPPED:
                        details.append({
                            "step_index": step.index,
                            "capability": step.capability,
                            "action": step.action,
                            "reason": (step.skipped_reason or "")[:200],
                        })
            blocker = {
                "type": "work_skipped",
                "plan_version": latest_version,
                "steps": details[:10],
                "detail": (
                    f"{len(skipped_only)} required step(s) of plan v{latest_version} were "
                    "skipped (memory guidance) and never succeeded; the goal's work "
                    "was not performed"
                ),
            }
            return ProgressResult(
                goal_id=goal.id, progress=progress,
                status=GoalStatus.BLOCKED.value, blockers=[blocker],
                next_action="skipped_work",
                evidence={**evidence, "reason": "work_skipped",
                          "skipped_steps": details[:10]},
            )

        # Rule 10: outstanding work remains -> continue
        return ProgressResult(
            goal_id=goal.id, progress=progress, status=GoalStatus.ACTIVE.value,
            blockers=[], next_action="continue",
            evidence={**evidence, "reason": "outstanding_work"},
        )
