import sys, os
root=sys.argv[1]
sys.path.insert(0,root); sys.path.insert(0,os.path.join(root,"tests"))
import test_agent15_required_optional_proposal as T
from arion.intelligence.model_planner import RealModelPlanner
from arion.intelligence.plan_schema import PLAN_SCHEMA_VERSION, PlanSchema
from arion.intelligence.errors import ModelPlanError

class Router:
    def __init__(s): s.i=0
    def generate(s,p,**k): return "{}"
    def plan_structured(s,g,c,ctx):
        s.i+=1
        return PlanSchema.from_dict({"version":PLAN_SCHEMA_VERSION,"intent":"read",
            "steps":[{"intent":"read b","capability":"filesystem.read","action":"read",
                      "params":{"path":"b.txt"},
                      "verification":{"policy":"schema_keys","args":{"keys":["content"]}}}]})

lab=T.Lab()
r=Router()
eng=lab.engine(planner=RealModelPlanner(r), router=r)
# Plant an avoid guidance so the required read is skipped by memory guidance.
from arion.memory.models import Episode
from arion.state.models import new_id
ep=Episode(episode_id=new_id("ep"),task_id=new_id("task"),goal="read b.txt",outcome="failed",
  plan_summary=[{"index":0,"intent":"read","capability":"filesystem.read","action":"read","status":"failed","params_keys":["path"]}],
  actions=[{"capability":"filesystem.read","action":"read","status":"failed","attempts":1}],
  resources=[{"step":0,"capability":"filesystem.read","action":"read","resource_kind":"filesystem:path",
              "resource":"b.txt","resource_redacted":False,"status":"failed"}],
  verification={"passed":[],"failed":[0]},
  failures=[{"category":"execution","detail":"prior failure"}],
  authorization={"denials":[]},tags=["filesystem.read","outcome:failed"],importance=0.9)
eng.memory.record_episode(ep)
eng.learn_from_terminal_tasks()
g=eng.submit_goal("read b.txt")
statuses=[]
for i in range(6):
    g=eng.run_goal(g.id)
    statuses.append(g.status.value)
    if g.status.value in ("completed","failed","blocked","cancelled"): break
tasks=[t for t in eng.storage.list_tasks() if t.goal_id==g.id]
print(f"{os.path.basename(root)}: cycles={len(statuses)} statuses={statuses} planner_calls={r.i} tasks={len(tasks)}")
print("  blockers:", [b.get('type') or b.get('key') for b in (g.blockers or [])])
for t in tasks:
    print("  task", t.status.value, [(x.action, x.status.value, x.attempts) for x in t.steps])
eps=eng.memory.search_episodes(__import__("arion.memory.models",fromlist=["EpisodeFilter"]).EpisodeFilter(limit=8))
print("  episodes:", [e.outcome for e in eps])
lab.destroy()
