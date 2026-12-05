"""Independent end-to-end probe: can false success become reliable knowledge?

Agent-17 integration round. This does NOT reuse another agent's probe code. It
drives the real composition root (`build_engine`) and measures the WHOLE chain:

    goal -> plan -> execute/skip -> verify -> task status -> episode
         -> reflection -> belief -> guidance -> NEXT goal's strategy

The last arrow is the one that matters: a false success is only a reliability
problem if a LATER decision consumes it. Every scenario therefore ends by
asking the real planner-context builder what strategy it would now choose for
a new, similar goal, and records the provenance of that choice.

Read-only with respect to production code. Writes only inside a temp dir.

    .venv/bin/python scripts/audit_false_success_chain.py
    .venv/bin/python scripts/audit_false_success_chain.py --json
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from arion.bootstrap import build_engine  # noqa: E402
from arion.capabilities.http import (  # noqa: E402
    FakeTransport, HttpResponse, UrlBoundary,
)
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy  # noqa: E402
from arion.state.models import (  # noqa: E402
    PlanStep, StepStatus, TaskStatus, VerificationPolicy,
)

FS = "filesystem:path"


def _chain(engine, task_id: str, next_goal_text: str) -> dict[str, Any]:
    """Measure the knowledge chain produced by one terminal task."""
    task = engine.storage.load_task(task_id)
    events = engine.storage.list_events(task_id)
    episodes = [e for e in engine.memory.list_recent(limit=20) if e.task_id == task_id]
    reflections = [r for r in engine.memory.list_recent_reflections(limit=20)
                   if any(e.episode_id == r.episode_id for e in episodes)]
    beliefs = engine.cognition.cognition.list_beliefs(limit=100) if engine.cognition else []

    # The future decision: build the REAL planning context for a NEW goal.
    future: dict[str, Any] = {}
    if engine.goal_manager is not None:
        new_goal = engine.goal_manager.create_goal(next_goal_text)
        new_task = engine.create_task(new_goal)
        ctx = engine._build_planning_context(new_task)
        if ctx is not None:
            strategy = getattr(ctx, "strategy", None)
            future = {
                "next_goal": next_goal_text,
                "next_strategy": getattr(strategy, "name", None),
                "next_strategy_provenance": getattr(strategy, "provenance", {}),
                "guidance_categories": sorted({g.category for g in (ctx.guidance or [])}),
                "guidance_targets": [
                    {"category": g.category, "capability": g.capability,
                     "action": g.action, "resource": g.resource}
                    for g in (ctx.guidance or [])
                ][:6],
            }

    return {
        "task_status": task.status.value if task else None,
        "step_statuses": [s.status.value for s in (task.steps if task else [])],
        "capability_executions": sum(1 for e in events if e.kind == "capability.executed"),
        "verification_passed": sum(1 for e in events if e.kind == "verification.passed"),
        "verification_failed": sum(1 for e in events if e.kind == "verification.failed"),
        "steps_skipped_events": sum(1 for e in events if e.kind == "step.skipped"),
        "episode_outcomes": [e.outcome for e in episodes],
        "episode_unverifiable": [e.verification.get("unverifiable", []) for e in episodes],
        "reflection_confidences": [r.confidence for r in reflections],
        "belief_statements": [b.statement for b in beliefs],
        "belief_confidences": [b.confidence for b in beliefs],
        "future_decision": future,
    }


# --------------------------------------------------------------------------
# S1 - unsupported mutation intent planned as a read (independent check of F01)
# --------------------------------------------------------------------------

def s1_unsupported_mutation(tmp: Path) -> dict[str, Any]:
    sandbox = tmp / "s1"
    sandbox.mkdir(parents=True)
    (sandbox / "source.txt").write_text("ORIGINAL\n", encoding="utf-8")
    engine = build_engine(tmp / "s1.db", sandbox)
    try:
        task = engine.execute_goal("rename source.txt to target.txt")
        chain = _chain(engine, task.id, "rename source.txt to target.txt")
        chain.update({
            "ground_truth_target_exists": (sandbox / "target.txt").exists(),
            "ground_truth_source_content": (sandbox / "source.txt").read_text(encoding="utf-8"),
            "planned_actions": [f"{s.capability}/{s.action}" for s in task.steps],
            "move_capability_registered": engine.registry.has("filesystem.move"),
        })
        chain["false_success"] = (
            chain["task_status"] == "completed" and not chain["ground_truth_target_exists"]
        )
        chain["false_success_became_knowledge"] = any(
            "achievable" in s for s in chain["belief_statements"]
        )
        return chain
    finally:
        engine.shutdown()


# --------------------------------------------------------------------------
# S2 - memory-guided skip completes an unachieved goal (independent check of F03)
# --------------------------------------------------------------------------

def s2_memory_skip(tmp: Path) -> dict[str, Any]:
    sandbox = tmp / "s2"
    sandbox.mkdir(parents=True)
    (sandbox / "README.md").write_text("# repo\n", encoding="utf-8")
    # notes.txt deliberately absent: the required read cannot succeed.
    engine = build_engine(tmp / "s2.db", sandbox)
    try:
        goal = engine.goal_manager.create_goal("read notes.txt")
        # Drive cycles until terminal. The defect only appears on a LATER cycle,
        # once memory has produced 'avoid' guidance for the failed read.
        for _ in range(4):
            engine.run_goal(goal.id, max_replans=1)
            if engine.goal_manager.get_goal(goal.id).status_value in (
                "completed", "failed", "blocked", "cancelled",
            ):
                break
        tasks = engine.goal_manager.task_history(goal.id)
        per_task = []
        for t in tasks:
            loaded = engine.storage.load_task(t.id if hasattr(t, "id") else t["task_id"])
            if loaded is None:
                continue
            events = engine.storage.list_events(loaded.id)
            per_task.append({
                "task_id": loaded.id,
                "status": loaded.status.value,
                "steps": [s.status.value for s in loaded.steps],
                "capability_executions": sum(1 for e in events if e.kind == "capability.executed"),
                "skipped_events": sum(1 for e in events if e.kind == "step.skipped"),
            })
        final = engine.goal_manager.get_goal(goal.id)
        last_task_id = per_task[-1]["task_id"] if per_task else None
        chain = _chain(engine, last_task_id, "read notes.txt") if last_task_id else {}
        chain.update({
            "ground_truth_notes_exists": (sandbox / "notes.txt").exists(),
            "goal_status": final.status_value if final else None,
            "cycles": per_task,
            "total_capability_executions": sum(c["capability_executions"] for c in per_task),
            "all_belief_statements": [
                b.statement for b in engine.cognition.cognition.list_beliefs(limit=100)
            ],
        })
        chain["false_success"] = (
            chain.get("goal_status") == "completed"
            and not chain["ground_truth_notes_exists"]
        )
        chain["zero_execution_completion"] = any(
            c["status"] == "completed" and c["capability_executions"] == 0 for c in per_task
        )
        chain["false_success_became_knowledge"] = any(
            "achievable" in s for s in chain.get("all_belief_statements", [])
        )
        return chain
    finally:
        engine.shutdown()


# --------------------------------------------------------------------------
# S3 - HTTP 500 verifies as a successful fetch (independent check of F04)
# --------------------------------------------------------------------------

def s3_http_500(tmp: Path) -> dict[str, Any]:
    sandbox = tmp / "s3"
    sandbox.mkdir(parents=True)
    url = "https://example.invalid/status"
    transport = FakeTransport({url: HttpResponse(status=500, body="upstream failure")})
    engine = build_engine(
        tmp / "s3.db", sandbox,
        policy=ResourcePolicy(
            allowed_scopes={"filesystem:read", "git:read", "http:get"},
            boundaries={FS: RelativePathBoundary(), "url": UrlBoundary({"https://example.invalid"})},
        ),
    )
    try:
        # Inject the fake transport into the registered capability (no network).
        engine.registry.get("http.get").transport = transport
        task = engine.execute_goal(f"fetch {url}")
        chain = _chain(engine, task.id, f"fetch {url}")
        chain.update({
            "ground_truth_http_status": 500,
            "transport_calls": len(transport.calls),
            "verification_policy": [
                s.verification.policy if s.verification else None for s in task.steps
            ],
            "observed_status": [
                (s.result or {}).get("status") for s in task.steps
            ],
        })
        chain["false_success"] = chain["task_status"] == "completed"
        chain["false_success_became_knowledge"] = any(
            "achievable" in s for s in chain["belief_statements"]
        )
        return chain
    finally:
        engine.shutdown()


# --------------------------------------------------------------------------
# S4 - POSITIVE CONTROL: a denied mutation must not become success knowledge
# --------------------------------------------------------------------------

def s4_denied_write_control(tmp: Path) -> dict[str, Any]:
    """POSITIVE CONTROL through the real authorization path.

    A write step is built directly (not via the planner's read fallback) so the
    request reaches ResourcePolicy with `filesystem:write`, which the default
    policy denies. This measures the boundary the whole design depends on.
    """
    sandbox = tmp / "s4"
    sandbox.mkdir(parents=True)
    engine = build_engine(tmp / "s4.db", sandbox)  # default policy: no write scope
    try:
        goal = engine.submit_goal("write report.txt")
        task = engine.create_task(goal)
        task.steps = [PlanStep(
            index=0, intent="write", capability="filesystem.write", action="write",
            scope="filesystem:write", params={"path": "report.txt", "content": "x"},
            verification=VerificationPolicy("exists"),
        )]
        engine.storage.save_task(task)
        engine.run_task(task.id)
        chain = _chain(engine, task.id, "write report.txt")
        events = engine.storage.list_events(task.id)
        chain.update({
            "ground_truth_report_exists": (sandbox / "report.txt").exists(),
            "denial_events": sum(1 for e in events if "denied" in e.kind),
            "denial_kinds": sorted({e.kind for e in events if "denied" in e.kind}),
            "capability_executed_mutating": any(
                e.kind == "capability.executed"
                and (e.detail or {}).get("action") == "write" for e in events
            ),
        })
        chain["false_success"] = chain["task_status"] == "completed"
        chain["boundary_held"] = (
            not chain["ground_truth_report_exists"] and chain["denial_events"] > 0
        )
        chain["correctly_not_achievable"] = not any(
            "is achievable" in s for s in chain["belief_statements"]
        )
        return chain
    finally:
        engine.shutdown()


# --------------------------------------------------------------------------
# S5 - unverified work: does the memory layer distinguish it from verified?
# --------------------------------------------------------------------------

def s5_unverified_becomes_knowledge(tmp: Path) -> dict[str, Any]:
    """Does DERIVED knowledge respect the verified/unverified distinction?

    Uses a read-only action whose registry default is genuinely 'unverifiable'
    (`filesystem.search`), executed through the real engine. ADR-060 D9 records
    that fact in the episode; the question is whether the belief layer respects
    it or promotes an unestablished postcondition to 'achievable'.
    """
    sandbox = tmp / "s5"
    sandbox.mkdir(parents=True)
    (sandbox / "README.md").write_text("# repo\n", encoding="utf-8")
    engine = build_engine(tmp / "s5.db", sandbox)
    try:
        # Constructed state, NOT an end-to-end reproduction: this is exactly the
        # "succeeded but nothing established the outcome" state ADR-060 D9 was
        # written to record. The question isolated here is whether the KNOWLEDGE
        # DERIVATION layer honours the distinction the episode layer records.
        goal = engine.submit_goal("read README.md")
        task = engine.create_task(goal)
        task.steps = [PlanStep(
            index=0, intent="read", capability="filesystem.read", action="read",
            scope="filesystem:read", params={"path": "README.md"},
            verification=VerificationPolicy(policy="", args={}),  # nothing established
        )]
        task.steps[0].status = StepStatus.SUCCEEDED
        task.steps[0].result = {"content": "# repo\n"}
        task.status = TaskStatus.COMPLETED
        engine.storage.save_task(task)
        engine._record_memory(task)              # the real production learning path
        chain = _chain(engine, task.id, "read README.md")
        chain["state_construction"] = "constructed terminal task, real _record_memory path"
        chain["unverified_recorded"] = any(chain["episode_unverifiable"])
        chain["false_success_became_knowledge"] = any(
            "achievable" in s for s in chain["belief_statements"]
        )
        chain["knowledge_distinguishes_unverified"] = (
            chain["unverified_recorded"] and not chain["false_success_became_knowledge"]
        )
        return chain
    finally:
        engine.shutdown()


SCENARIOS = {
    "S1_unsupported_mutation": s1_unsupported_mutation,
    "S2_memory_skip": s2_memory_skip,
    "S3_http_500": s3_http_500,
    "S4_denied_write_control": s4_denied_write_control,
    "S5_unverified_becomes_knowledge": s5_unverified_becomes_knowledge,
}


def run() -> dict[str, Any]:
    report: dict[str, Any] = {}
    with tempfile.TemporaryDirectory(prefix="arion-false-success-") as tmpdir:
        tmp = Path(tmpdir)
        for name, fn in SCENARIOS.items():
            try:
                report[name] = fn(tmp)
            except Exception as exc:
                report[name] = {"error": f"{type(exc).__name__}: {exc}"}
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    report = run()
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
        return 0
    for name, payload in report.items():
        print(f"\n=== {name} ===")
        for key, value in payload.items():
            print(f"  {key}: {json.dumps(value, sort_keys=True, default=str)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
