import sys, os
root=sys.argv[1]
sys.path.insert(0,root); sys.path.insert(0,os.path.join(root,"tests"))
import test_agent15_required_optional_proposal as T
from arion.state.models import PlanStep, VerificationPolicy
def fs(i): return PlanStep(index=i,intent="req",capability="a15.failing",action="read",scope="filesystem:read",params={"path":"b.txt"},verification=VerificationPolicy("non_empty",{}))
legacy={"index":0,"intent":"legacy","capability":"filesystem.read","action":"read","scope":"filesystem:read","params":{"path":"a.txt"},"verification":{"policy":"schema_keys","args":{"keys":["content"]}},"status":"skipped"}
def fl(cap,i=0): return PlanStep(index=i,intent="req",capability=cap,action="read",scope="filesystem:read",params={"path":"a.txt"},verification=VerificationPolicy("schema_keys",{"keys":["content"]}))
rows=[
 T.measure("C1 all required skipped",[T.mark_skipped(T.read_step(0,"a.txt")),T.mark_skipped(T.read_step(1,"b.txt"))]),
 T.measure("C2 optional skipped + required verified",[T.read_step(0,"a.txt"),T.mark_optional(T.mark_skipped(T.read_step(1,"b.txt")))],objective_met=True),
 T.measure("C3 required verified + required failed",[T.read_step(0,"a.txt"),fs(1)],register=lambda r:T.Failing(),objective_met=False),
 T.measure("C4 required ok + optional failed",[T.read_step(0,"a.txt"),T.mark_optional(fs(1))],register=lambda r:T.Failing(),objective_met=True),
 T.measure("C5 verified + guidance skip",[T.read_step(0,"a.txt"),T.mark_skipped(T.read_step(1,"b.txt"))],objective_met=False),
 T.measure("C6 empty plan",[],objective_met=False),
 T.measure("C7 legacy skipped row",[PlanStep.from_dict(legacy)],objective_met=False),
 T.measure("C8a fail then genuine success",[fl("a15.flaky")],register=lambda r:T.FlakyThenGood(r),objective_met=True),
 T.measure("C8b unverified then failed retry",[fl("a15.flakybad")],register=lambda r:T.FlakyThenBad(),objective_met=False),
 T.measure("CONTROL all required verified",[T.read_step(0,"a.txt"),T.read_step(1,"b.txt")],objective_met=True),
]
print("| Case | Task | Goal | Prog | Achievement | Episodes |")
print("|---|---|---|---|---|---|")
for r in rows:
    print(f"| {r.case} | {r.task_status} | {r.goal_status} | {r.progress:.2f} | {r.achievement} | {','.join(r.episodes) or '-'} |")
print()
for r in rows: print(r.show()); print()
