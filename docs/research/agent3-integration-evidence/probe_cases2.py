import os, sys, tempfile
from pathlib import Path
REPO = os.environ.get("ARION_REPO", "/home/user/Arion"); sys.path.insert(0, REPO)
from arion.bootstrap import build_engine
from arion.orchestration.authz import ResourcePolicy, RelativePathBoundary
from arion.state.models import PlanStep, Task, TaskStatus, VerificationPolicy
tmp = Path(tempfile.mkdtemp(prefix="arion-probe2-")); sb = tmp/"sb"; sb.mkdir()
(sb/"empty.txt").write_text("", encoding="utf-8")
e = build_engine(db_path=tmp/"e.db", sandbox_root=sb,
                 policy=ResourcePolicy(allowed_scopes={"filesystem:read"}, boundaries={"filesystem:path": RelativePathBoundary()}))
def run(tid, pol, args=None):
    t = Task(id=tid, goal_id="g_"+tid, description="read empty.txt", status=TaskStatus.PLANNED,
             steps=[PlanStep(index=0, intent="read", capability="filesystem.read", action="read",
                             scope="filesystem:read", params={"path": "empty.txt"},
                             verification=VerificationPolicy(pol, args or {}))])
    e.storage.save_task(t); out = e.run_task(t.id)
    ep = e.memory.get_episode_by_task(out.id)
    return out, ep
out, ep = run("t1", "non_empty")
print("non_empty  ->", out.status.value, out.steps[0].status.value, "result=", out.steps[0].result,
      "| ep:", ep.outcome, ep.verification)
out, ep = run("t2", "schema_keys", {"keys": ["content", "sha256"]})
print("schema_keys->", out.status.value, out.steps[0].status.value, "| ep:", ep.outcome, ep.verification)
out, ep = run("t3", "exists")
print("exists     ->", out.status.value, out.steps[0].status.value, "err=", (out.steps[0].error or "")[:70],
      "| ep:", ep.outcome if ep else None, ep.verification if ep else None)
e.shutdown()
