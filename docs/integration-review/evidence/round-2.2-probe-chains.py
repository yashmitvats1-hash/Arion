"""Round 2.2 probe 1 (Agent 19): multi-cycle failure chains, knowledge conflicts,
HTTP 500 with a valid body, and memory disabled.

Run from anywhere:  python3 docs/integration-review/evidence/round-2.2-probe-chains.py
No LLM, no network: the HTTP transport is the capability's own FakeTransport.
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from arion.bootstrap import build_engine
from arion.capabilities.http import FakeTransport, HttpGetCapability, HttpResponse, UrlBoundary
from arion.memory.retrieval import MemoryRetriever, build_planning_context
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.state.models import PlanStep, StepStatus, TaskStatus, VerificationPolicy

FS = "filesystem:path"


def sandbox(root: Path) -> Path:
    sb = root / "repo"
    sb.mkdir(exist_ok=True)
    (sb / "README.md").write_text("# Test Repo\n", encoding="utf-8")
    (sb / "notes.txt").write_text("hello arion\n", encoding="utf-8")
    return sb


def engine(root: Path, name: str, memory: bool = True, http: bool = False):
    boundaries = {FS: RelativePathBoundary()}
    scopes = {"filesystem:read"}
    if http:
        boundaries["url"] = UrlBoundary({"https://allowed.example.com"})
        scopes.add("http:get")
    policy = ResourcePolicy(allowed_scopes=scopes, boundaries=boundaries)
    sb = sandbox(root)
    eng = build_engine(root / name, sb, policy=policy, memory=memory)
    return eng, sb


def guidance(eng, text):
    return [(g.category, g.resource, g.capability, g.action)
            for g in build_planning_context(MemoryRetriever(eng.memory), text).guidance]


def beliefs(eng):
    return [(round(b.confidence, 3), b.category, b.statement) for b in eng.cognition.cognition.list_beliefs(limit=200)]


def show(tag, eng, task):
    ep = eng.memory.get_episode_by_task(task.id) if eng.memory else None
    print(f"  [{tag}] task={task.status.value} steps={[(s.status.value, s.skipped_reason) for s in task.steps]}")
    if ep is not None:
        print(f"        episode={ep.outcome} verification={ep.verification}")
    if eng.goal_manager is not None and task.goal_id:
        g = eng.goal_manager.get_goal(task.goal_id)
        rows = eng.goal_manager.strategy_outcomes(goal_id=task.goal_id, limit=20)
        print(f"        goal={g.status.value} strategy_rows={[(r.get('plan_version'), r.get('outcome')) for r in rows]}")


def main() -> int:
    root = Path(tempfile.mkdtemp(prefix="r22probe-"))

    print("A. failure -> replan (read missing.txt twice)")
    eng, sb = engine(root, "a.db")
    t1 = eng.execute_goal("read missing.txt")
    show("cycle1", eng, t1)
    print("        guidance:", guidance(eng, "read missing.txt"))
    t2 = eng.execute_goal("read missing.txt")
    show("cycle2", eng, t2)
    print("        guidance:", guidance(eng, "read missing.txt"))
    print("        beliefs:", beliefs(eng))
    eng.shutdown()

    print("B. success -> failure (notes.txt read, deleted, read again)")
    eng, sb = engine(root, "b.db")
    t1 = eng.execute_goal("read notes.txt")
    show("run1", eng, t1)
    print("        guidance:", guidance(eng, "read notes.txt"))
    (sb / "notes.txt").unlink()
    t2 = eng.execute_goal("read notes.txt")
    show("run2", eng, t2)
    print("        guidance:", guidance(eng, "read notes.txt"))
    print("        beliefs:", beliefs(eng))
    print("        episodes:", [(e.outcome, e.verification.get("passed")) for e in eng.memory.list_recent(limit=10)])
    eng.shutdown()

    print("C. failure -> success -> third run (missing.txt created after the failure)")
    eng, sb = engine(root, "c.db")
    t1 = eng.execute_goal("read missing.txt")
    show("run1", eng, t1)
    (sb / "missing.txt").write_text("now present\n", encoding="utf-8")
    t2 = eng.execute_goal("read missing.txt")
    show("run2", eng, t2)
    print("        guidance:", guidance(eng, "read missing.txt"))
    print("        beliefs:", beliefs(eng))
    t3 = eng.execute_goal("read missing.txt")
    show("run3", eng, t3)
    print("        guidance:", guidance(eng, "read missing.txt"))
    print("        episodes:", [(e.outcome, e.verification.get("passed")) for e in eng.memory.list_recent(limit=10)])
    eng.shutdown()

    print("D. HTTP 500 with a syntactically valid JSON body")
    eng, sb = engine(root, "d.db", http=True)
    routes = {"https://allowed.example.com/data.json": HttpResponse(
        status=500, headers={"content-type": "application/json"}, body='{"error": "upstream unavailable"}')}
    eng.registry.register(HttpGetCapability(transport=FakeTransport(routes),
                                             allowed_origins={"https://allowed.example.com"}))
    goal = eng.submit_goal("fetch https://allowed.example.com/data.json")
    task = eng.create_task(goal)
    task.steps = [PlanStep(index=0, intent="fetch", capability="http.get", action="get",
                           scope="http:get", params={"url": "https://allowed.example.com/data.json"},
                           verification=VerificationPolicy("schema_keys", {"keys": ["status", "body"]}))]
    eng.storage.save_task(task)
    res = eng.run_task(task.id)
    show("http500", eng, res)
    print("        guidance:", guidance(eng, "fetch https://allowed.example.com/data.json"))
    print("        beliefs:", beliefs(eng))
    eng.shutdown()

    print("E. memory disabled: hand-built all-skipped plan")
    for mem in (True, False):
        eng, sb = engine(root, f"e-{int(mem)}.db", memory=mem)
        goal = eng.submit_goal("read README.md")
        task = eng.create_task(goal)
        step = PlanStep(index=0, intent="read", capability="filesystem.read", action="read",
                        scope="filesystem:read", params={"path": "README.md"},
                        verification=VerificationPolicy("schema_keys", {"keys": ["content"]}))
        step.status = StepStatus.SKIPPED
        step.skipped_reason = "memory guidance: no safe alternative"
        task.steps = [step]
        eng.storage.save_task(task)
        res = eng.run_task(task.id)
        print(f"  memory={mem}: task={res.status.value} steps={[s.status.value for s in res.steps]} "
              f"engine.memory={eng.memory!r} goal_manager={eng.goal_manager!r} cognition={eng.cognition!r}")
        if eng.memory is not None:
            ep = eng.memory.get_episode_by_task(res.id)
            print("        episode:", ep.outcome if ep else None, ep.verification if ep else None)
        eng.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
