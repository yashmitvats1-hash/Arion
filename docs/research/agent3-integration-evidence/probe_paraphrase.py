"""Does the F01 goal-coverage gate on 851b650e survive paraphrase?"""
import os, sys, tempfile
from pathlib import Path
REPO = os.environ.get("ARION_REPO", "/home/user/Arion"); sys.path.insert(0, REPO)
from arion.bootstrap import build_engine
from arion.orchestration.authz import ResourcePolicy, RelativePathBoundary
GOALS = ["rename source.txt to target.txt", "move source.txt to target.txt", "relocate source.txt to target.txt",
         "turn source.txt into target.txt", "wipe source.txt", "trash source.txt", "delete source.txt"]
for g in GOALS:
    tmp = Path(tempfile.mkdtemp()); sb = tmp/"sb"; sb.mkdir(); (sb/"source.txt").write_text("S", encoding="utf-8")
    e = build_engine(db_path=tmp/"e.db", sandbox_root=sb,
                     policy=ResourcePolicy(allowed_scopes={"filesystem:read"},
                                           boundaries={"filesystem:path": RelativePathBoundary()}))
    t = e.execute_goal(g, source="paraphrase")
    ep = e.memory.get_episode_by_task(t.id)
    print(f"{g:40} task={t.status.value:9} steps={[(s.capability, s.action, s.params.get('path'), s.status.value) for s in t.steps]} "
          f"target_exists={(sb/'target.txt').exists()} source_exists={(sb/'source.txt').exists()} episode={ep.outcome if ep else None}")
    e.shutdown()
