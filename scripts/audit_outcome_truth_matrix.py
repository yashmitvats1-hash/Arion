"""Round 2.1 §5 — the twelve mandated cases, through Arion's REAL engine.

Agent 17. Freeze-compliant: read-only with respect to production code, writes
only inside a temp dir. No ``arion/`` module is modified.

Every case runs TWICE: memory enabled and memory disabled. Each run reports
both what Arion CURRENTLY concludes and what the proposed contract concludes
(``tests/outcome_contract_reference.py``), so the difference is measurable
without changing the engine.

    .venv/bin/python scripts/audit_outcome_truth_matrix.py
    .venv/bin/python scripts/audit_outcome_truth_matrix.py --json
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from arion.bootstrap import build_engine                       # noqa: E402
from arion.capabilities.http import (                          # noqa: E402
    FakeTransport, HttpResponse, UrlBoundary,
)
from arion.memory.models import Episode                        # noqa: E402
from arion.orchestration.authz import (                        # noqa: E402
    RelativePathBoundary, ResourcePolicy,
)
from arion.state.models import (                               # noqa: E402
    PlanStep, StepStatus, TaskStatus, VerificationPolicy, new_id, utcnow,
)
from outcome_contract_reference import (                       # noqa: E402
    classify, collect_evidence, completion_verdict, promotion_verdict,
)

FS = "filesystem:path"


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #


def _read_step(index: int, path: str, *, optional: bool = False,
               policy: str | None = "schema_keys") -> PlanStep:
    params: dict[str, Any] = {"path": path}
    if optional:
        params["__optional__"] = True
    return PlanStep(
        index=index, intent=f"read {path}", capability="filesystem.read", action="read",
        scope="filesystem:read", params=params,
        verification=VerificationPolicy(policy or "", {"keys": ["content"]} if policy else {}),
    )


def _skip(step: PlanStep, reason: str = "no safe alternative per memory guidance") -> PlanStep:
    step.status = StepStatus.SKIPPED
    step.skipped_reason = reason
    step.guidance.append({
        "category": "step_skipped", "capability": step.capability, "action": step.action,
        "resource": step.params.get("path"), "guidance_id": "g_seed",
        "episode_id": "ep_seed", "reflection_id": "refl_seed", "reason": reason,
    })
    return step


def _manual_task(engine, goal_text: str, steps: list[PlanStep]):
    goal = engine.submit_goal(goal_text)
    task = engine.create_task(goal)
    task.steps = steps
    engine.storage.save_task(task)
    return task


def _observe(engine, task_id: str, *, restart: bool = False, db_path=None,
             sandbox=None, next_goal: str | None = None) -> dict[str, Any]:
    """Collect production conclusion + contract verdict for one terminal task."""
    task = engine.storage.load_task(task_id)
    events = engine.storage.list_events(task_id)
    recoveries = []
    try:
        recoveries = engine.recovery_store.list_recoveries(task_id=task_id)
    except Exception:
        recoveries = []

    retry_safe = {}
    for cap in engine.registry.capabilities_summary():
        for a in cap["actions"]:
            retry_safe[(cap["name"], a["name"])] = bool(a.get("retry_safe", True))

    evidence = collect_evidence(task, events, open_recoveries=recoveries,
                                retry_safe_by_action=retry_safe)
    completion = completion_verdict(evidence)
    promotion = promotion_verdict(evidence, completion)

    episodes = []
    beliefs = []
    if engine.memory is not None:
        episodes = [e for e in engine.memory.list_recent(limit=50) if e.task_id == task_id]
    if engine.cognition is not None:
        beliefs = engine.cognition.cognition.list_beliefs(limit=200)

    statements = [b.statement for b in beliefs]
    out: dict[str, Any] = {
        "production": {
            "task_status": task.status.value,
            "step_statuses": [s.status.value for s in task.steps],
            "capability_executions": sum(1 for e in events if e.kind == "capability.executed"),
            "verification_passed": sum(1 for e in events if e.kind == "verification.passed"),
            "denial_events": sum(1 for e in events if e.kind in ("permission.denied", "approval.denied")),
            "episode_outcomes": [e.outcome for e in episodes],
            "episode_unverifiable": [e.verification.get("unverifiable", []) for e in episodes],
            "claims_achievable": any("is achievable" in s for s in statements),
            "claims_not_permitted": any("is not permitted by current policy" in s for s in statements),
            "belief_statements": statements,
            "open_recoveries": len(recoveries),
        },
        "contract": {
            "step_outcomes": {str(ev.index): classify(ev).value for ev in evidence},
            "completion": completion.to_dict(),
            "promotion": promotion.to_dict(),
        },
    }

    # Subsequent planning: does a NEW goal consume this knowledge?
    if next_goal and engine.goal_manager is not None:
        ng = engine.goal_manager.create_goal(next_goal)
        nt = engine.create_task(ng)
        ctx = engine._build_planning_context(nt)
        if ctx is not None:
            strategy = getattr(ctx, "strategy", None)
            out["subsequent_planning"] = {
                "next_strategy": getattr(strategy, "name", None),
                "provenance": getattr(strategy, "provenance", {}),
                "guidance": [
                    {"category": g.category, "capability": g.capability,
                     "action": g.action, "resource": g.resource}
                    for g in (ctx.guidance or [])
                ][:6],
            }

    out["divergence"] = {
        "completion_disagrees": out["production"]["task_status"] == "completed"
                                and not completion.completed,
        "positive_knowledge_disagrees": out["production"]["claims_achievable"]
                                        and not promotion.positive_achievement,
    }
    return out


# --------------------------------------------------------------------------- #
# The twelve cases. Each returns (engine, task_id, next_goal, ground_truth).
# --------------------------------------------------------------------------- #


def case01_all_required_skipped(tmp, *, memory):
    sb = tmp / "c1"; sb.mkdir(parents=True, exist_ok=True)
    (sb / "README.md").write_text("# repo\n")
    e = build_engine(tmp / "c1.db", sb, memory=memory, cognition=memory)
    t = _manual_task(e, "read a.txt and b.txt",
                     [_skip(_read_step(0, "a.txt")), _skip(_read_step(1, "b.txt"))])
    e.run_task(t.id)
    return e, t.id, "read a.txt and b.txt", {"files_exist": False}


def case02_some_required_skipped(tmp, *, memory):
    sb = tmp / "c2"; sb.mkdir(parents=True, exist_ok=True)
    (sb / "a.txt").write_text("A\n")
    e = build_engine(tmp / "c2.db", sb, memory=memory, cognition=memory)
    t = _manual_task(e, "read a.txt and b.txt",
                     [_read_step(0, "a.txt"), _skip(_read_step(1, "b.txt"))])
    e.run_task(t.id)
    return e, t.id, "read a.txt and b.txt", {"b_exists": (sb / "b.txt").exists()}


def case03_optional_skipped_required_ok(tmp, *, memory):
    sb = tmp / "c3"; sb.mkdir(parents=True, exist_ok=True)
    (sb / "a.txt").write_text("A\n")
    e = build_engine(tmp / "c3.db", sb, memory=memory, cognition=memory)
    t = _manual_task(e, "read a.txt (optional: notes.txt)",
                     [_read_step(0, "a.txt"),
                      _skip(_read_step(1, "notes.txt", optional=True))])
    e.run_task(t.id)
    return e, t.id, "read a.txt (optional: notes.txt)", {"a_exists": True}


def case04_authorization_denied(tmp, *, memory):
    sb = tmp / "c4"; sb.mkdir(parents=True, exist_ok=True)
    e = build_engine(tmp / "c4.db", sb, memory=memory, cognition=memory)
    t = _manual_task(e, "write report.txt", [PlanStep(
        index=0, intent="write", capability="filesystem.write", action="write",
        scope="filesystem:write", params={"path": "report.txt", "content": "x"},
        verification=VerificationPolicy("exists"),
    )])
    e.run_task(t.id)
    return e, t.id, "write report.txt", {"report_exists": (sb / "report.txt").exists()}


def case05_capability_fails(tmp, *, memory):
    sb = tmp / "c5"; sb.mkdir(parents=True, exist_ok=True)
    (sb / "README.md").write_text("# repo\n")
    e = build_engine(tmp / "c5.db", sb, memory=memory, cognition=memory)
    t = _manual_task(e, "read missing.txt", [_read_step(0, "missing.txt")])
    e.run_task(t.id)
    return e, t.id, "read missing.txt", {"missing_exists": False}


def case06_http_shape_ok_status_bad(tmp, *, memory):
    sb = tmp / "c6"; sb.mkdir(parents=True, exist_ok=True)
    url = "https://example.invalid/status"
    tr = FakeTransport({url: HttpResponse(status=500, body="upstream failure")})
    e = build_engine(
        tmp / "c6.db", sb, memory=memory, cognition=memory,
        policy=ResourcePolicy(
            allowed_scopes={"filesystem:read", "git:read", "http:get"},
            boundaries={FS: RelativePathBoundary(), "url": UrlBoundary({"https://example.invalid"})},
        ),
    )
    e.registry.get("http.get").transport = tr
    t = e.execute_goal(f"fetch {url}")
    return e, t.id, f"fetch {url}", {"http_status": 500}


def case07_unverifiable(tmp, *, memory):
    """Executed, but NOTHING established the requested outcome.

    NOTE: an empty policy passed through ``run_task`` is NOT unverifiable -
    ADR-060 normalization replaces it with the registry default, which is
    correct behaviour. The genuinely unverifiable state is therefore
    constructed directly (a SUCCEEDED step, no verification policy, no
    verification.passed event) and fed through the REAL ``_record_memory``
    path. This isolates the knowledge-derivation layer, which is where the
    defect lives.
    """
    sb = tmp / "c7"; sb.mkdir(parents=True, exist_ok=True)
    (sb / "README.md").write_text("# repo\n")
    e = build_engine(tmp / "c7.db", sb, memory=memory, cognition=memory)
    t = _manual_task(e, "read README.md", [_read_step(0, "README.md", policy="")])
    t.steps[0].status = StepStatus.SUCCEEDED
    t.steps[0].result = {"content": "# repo\n"}
    t.status = TaskStatus.COMPLETED
    e.storage.save_task(t)
    # Record the execution WITHOUT a verification.passed event: the capability
    # ran, but no postcondition was established.
    e._emit("capability.executed", task_id=t.id, step_id="step_0", success=True,
            detail={"observation_keys": ["content"]})
    if memory and e.memory is not None:
        e._record_memory(t)
    return e, t.id, "read README.md", {"file_exists": True, "constructed": True}


def case08_interrupted_before_execution(tmp, *, memory):
    sb = tmp / "c8"; sb.mkdir(parents=True, exist_ok=True)
    (sb / "a.txt").write_text("A\n")
    e = build_engine(tmp / "c8.db", sb, memory=memory, cognition=memory)
    t = _manual_task(e, "read a.txt", [_read_step(0, "a.txt")])
    # Never run: the task is planned and persisted, then the process goes away.
    task_id = t.id
    e.shutdown()
    e2 = build_engine(tmp / "c8.db", sb, memory=memory, cognition=memory)
    return e2, task_id, "read a.txt", {"executed": False}


def case09_in_doubt_mutation(tmp, *, memory):
    sb = tmp / "c9"; sb.mkdir(parents=True, exist_ok=True)
    (sb / "journal.txt").write_text("BASE")
    e = build_engine(tmp / "c9.db", sb, memory=memory, cognition=memory)
    t = _manual_task(e, "append to journal", [PlanStep(
        index=0, intent="append", capability="filesystem.append", action="append",
        scope="filesystem:write", params={"path": "journal.txt", "content": "A"},
        verification=VerificationPolicy("append_verified"),
    )])
    # Record an OPEN recovery requirement: the effect of the non-idempotent
    # append is unknown. This is the durable in-doubt signal main already has.
    from arion.state.recovery import MutationRecovery
    e.recovery_store.create_recovery(MutationRecovery(
        recovery_id=new_id("rec"), task_id=t.id, goal_id=t.goal_id, step_index=0,
        capability="filesystem.append", action="append", resource="journal.txt",
        reason="interrupted after dispatch; effect unknown", created_at=utcnow(),
    ))
    t.status = TaskStatus.COMPLETED       # the false-success claim under test
    t.steps[0].status = StepStatus.SUCCEEDED
    e.storage.save_task(t)
    if memory and e.memory is not None:
        e._record_memory(t)
    return e, t.id, "append to journal", {"journal": (sb / "journal.txt").read_text()}


def case10_conflicting_observations(tmp, *, memory):
    sb = tmp / "c10"; sb.mkdir(parents=True, exist_ok=True)
    e = build_engine(tmp / "c10.db", sb, memory=memory, cognition=memory)
    # Attempt 1: the read fails (file absent).
    t1 = _manual_task(e, "read flaky.txt", [_read_step(0, "flaky.txt")])
    e.run_task(t1.id)
    # Attempt 2: the file now exists and the read genuinely succeeds.
    (sb / "flaky.txt").write_text("NOW HERE\n")
    t2 = _manual_task(e, "read flaky.txt", [_read_step(0, "flaky.txt")])
    e.run_task(t2.id)
    return e, t2.id, "read flaky.txt", {"final_exists": True, "first_task": t1.id}


def case11_false_guidance_preexists(tmp, *, memory):
    sb = tmp / "c11"; sb.mkdir(parents=True, exist_ok=True)
    e = build_engine(tmp / "c11.db", sb, memory=memory, cognition=memory)
    if memory and e.memory is not None:
        # Seed a FABRICATED success episode: the exact shape a false success
        # leaves behind. Nothing ever executed for it.
        ep = Episode(
            episode_id=new_id("ep"), goal="read phantom.txt", outcome="completed",
            task_id="task_phantom", plan_summary=[{
                "intent": "read phantom.txt", "capability": "filesystem.read",
                "action": "read", "status": "succeeded", "params_keys": ["path"],
            }],
            resources=[{"capability": "filesystem.read", "action": "read",
                        "resource": "phantom.txt", "step": 0}],
            verification={"passed": [0], "failed": [], "policies": {"0": "schema_keys"},
                          "unverifiable": []},
            importance=0.5, created_at=utcnow(),
        )
        e.memory.record_episode(ep)
        refl = e.reflector.reflect(ep)
        e.memory.record_reflection(refl)
        e._derive_beliefs(ep, refl)
    t = _manual_task(e, "read phantom.txt", [_read_step(0, "phantom.txt")])
    e.run_task(t.id)
    return e, t.id, "read phantom.txt", {"phantom_exists": False}


def case12_later_success_validates(tmp, *, memory):
    sb = tmp / "c12"; sb.mkdir(parents=True, exist_ok=True)
    e = build_engine(tmp / "c12.db", sb, memory=memory, cognition=memory)
    t1 = _manual_task(e, "read late.txt", [_read_step(0, "late.txt")])
    e.run_task(t1.id)                       # genuine failure
    (sb / "late.txt").write_text("ARRIVED\n")
    t2 = _manual_task(e, "read late.txt", [_read_step(0, "late.txt")])
    e.run_task(t2.id)                       # genuine verified success
    return e, t2.id, "read late.txt", {"late_exists": True, "first_task": t1.id}


CASES: dict[str, Callable] = {
    "01_all_required_skipped": case01_all_required_skipped,
    "02_some_required_skipped": case02_some_required_skipped,
    "03_optional_skipped_required_ok": case03_optional_skipped_required_ok,
    "04_authorization_denied": case04_authorization_denied,
    "05_capability_fails": case05_capability_fails,
    "06_http_shape_ok_status_bad": case06_http_shape_ok_status_bad,
    "07_unverifiable": case07_unverifiable,
    "08_interrupted_before_execution": case08_interrupted_before_execution,
    "09_in_doubt_mutation": case09_in_doubt_mutation,
    "10_conflicting_observations": case10_conflicting_observations,
    "11_false_guidance_preexists": case11_false_guidance_preexists,
    "12_later_success_validates": case12_later_success_validates,
}


def run_case(name: str, fn: Callable, tmp: Path, *, memory: bool) -> dict[str, Any]:
    sub = tmp / f"{name}_mem{int(memory)}"
    sub.mkdir(parents=True, exist_ok=True)
    engine = None
    try:
        engine, task_id, next_goal, truth = fn(sub, memory=memory)
        result = _observe(engine, task_id, next_goal=next_goal)
        result["ground_truth"] = truth
        result["memory_enabled"] = memory
        return result
    except Exception as exc:
        import traceback
        return {"error": f"{type(exc).__name__}: {exc}",
                "traceback": traceback.format_exc()[-1500:], "memory_enabled": memory}
    finally:
        if engine is not None:
            try:
                engine.shutdown()
            except Exception:
                pass


def run() -> dict[str, Any]:
    report: dict[str, Any] = {}
    with tempfile.TemporaryDirectory(prefix="arion-outcome-matrix-") as td:
        tmp = Path(td)
        for name, fn in CASES.items():
            report[name] = {
                "memory_on": run_case(name, fn, tmp, memory=True),
                "memory_off": run_case(name, fn, tmp, memory=False),
            }
    return report


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    report = run()
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True, default=str))
        return 0
    for name, modes in report.items():
        print(f"\n=== {name} ===")
        for mode, r in modes.items():
            if "error" in r:
                print(f"  {mode}: ERROR {r['error']}")
                continue
            p, c = r["production"], r["contract"]
            print(f"  {mode}: task={p['task_status']} steps={p['step_statuses']} "
                  f"exec={p['capability_executions']} ep={p['episode_outcomes']}")
            print(f"      achievable={p['claims_achievable']} not_permitted={p['claims_not_permitted']}")
            print(f"      contract: outcomes={c['step_outcomes']} "
                  f"completed={c['completion']['completed']} "
                  f"achievement={c['completion']['achievement']} "
                  f"positive={c['promotion']['positive_achievement']}")
            print(f"      divergence={r['divergence']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
