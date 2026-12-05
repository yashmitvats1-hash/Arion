"""Agent 21 diagnostic: the DEFAULT planner + memory flow (no test planner).

Submits a goal whose required read really fails, then invokes `run_goal` twice in
separate engines over the same database and dumps the persisted rows: task
status, plan version, per-step status/attempts/skipped_reason, whether
`task.completed` and `verification.passed` were emitted, and the episode outcomes
with their verification dicts. This is the evidence that the terminal-state
defects are not artifacts of a test-only planner.

Read-only. Usage:
  .venv/bin/python scripts/agent21_default_flow_detail.py <candidate-tree>
"""
import json, sys, tempfile
from pathlib import Path
from types import SimpleNamespace
def pin(p):
    r=str(Path(p).resolve()); sys.path[:]=[e for e in sys.path if str(Path(e or ".").resolve())!="/home/user/Arion"]
    if r in sys.path: sys.path.remove(r)
    sys.path.insert(0,r)
    for m in [m for m in sys.modules if m=="arion" or m.startswith("arion.")]: del sys.modules[m]
tree=sys.argv[1]; pin(tree)
import arion
from arion.bootstrap import build_engine
from arion.memory.models import EpisodeFilter
OFFLINE=SimpleNamespace(enabled=False,fallback_enabled=False,reflection_enabled=False)
res={"tree":tree,"arion":arion.__file__}
with tempfile.TemporaryDirectory(prefix="agent21-detail-") as tmp:
    root=Path(tmp); sb=root/"sandbox"; sb.mkdir(); db=root/"state.db"
    e=build_engine(db,sb,model_config=OFFLINE); g=e.submit_goal("read agent21-absent.txt"); gid=g.id; e.close()
    for i in range(2):
        e=build_engine(db,sb,model_config=OFFLINE)
        try:
            r=e.run_goal(gid); tasks=e.goal_manager.task_history(gid)
            last=tasks[-1]
            res[f"call{i+1}"]={"returned":r.status.value,"goal_blockers":[b.get("key") or b.get("type") for b in (r.blockers or [])],
                "task_count":len(tasks),
                "tasks":[{"id":t.id,"status":t.status.value,"plan_version":t.plan_version,
                          "steps":[{"index":s.index,"status":s.status.value,"attempts":s.attempts,
                                    "capability":s.capability,"skipped_reason":s.skipped_reason} for s in t.steps],
                          "events":sorted({ev.kind for ev in e.storage.list_events(t.id)})} for t in tasks],
                "episodes":[{"outcome":ep.outcome,"task_id":ep.task_id,"verification":ep.verification} for ep in e.memory.search_episodes(EpisodeFilter())]}
        finally: e.close()
print(json.dumps(res,indent=1,default=str))
