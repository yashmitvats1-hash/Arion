"""Task 8: approval payload swap across content/overwrite/path/verification/resource.
Uses the audit harness's own PendingApprovalHandler + durable-approval-reuse pattern."""
import copy, json, tempfile
from pathlib import Path
from contextlib import closing
import arion
from scripts.audit_issue18_repro import (
    _build, _policy, _write_step, _task, _status, FixedPlanner, PendingApprovalHandler)
from arion.orchestration.authz import ApprovalOutcome
print("TREE:", arion.__file__)

def run(field, mutate):
    with tempfile.TemporaryDirectory() as td:
        root=Path(td); (root/"sandbox").mkdir()
        planner=FixedPlanner([_write_step(path="notes.txt", content="APPROVED_PAYLOAD")],{"filesystem.write"})
        policy=_policy(write=True)
        with closing(_build(root, planner=planner, policy=policy, approval=PendingApprovalHandler())) as engine:
            goal=engine.submit_goal("write notes")
            engine.run_goal(goal.id)
            req=engine.approval_store.list_requests()[0]
            before=copy.deepcopy(req.fingerprint)
            engine.resolve_approval_request(req.approval_id, ApprovalOutcome.APPROVED, actor="user:auditor")
            task=_task(engine, goal.id)
            mutate(task.steps[0], task)
            engine.storage.save_task(task)
        # Fresh engine: durable approval reuse, not in-memory
        with closing(_build(root, planner=planner, policy=policy, approval=PendingApprovalHandler())) as engine:
            final=engine.run_goal(goal.id)
            req2=engine.approval_store.get_request(req.approval_id)
            body=(root/"sandbox"/"notes.txt")
            return {
                "goal_status":_status(final.status),
                "fp_unchanged": before==req2.fingerprint if req2 else None,
                "executed_content": body.read_text() if body.exists() else None,
                "executed_params": {k:v for k,v in _task(engine,goal.id).steps[0].params.items() if k!="content"},
            }

CASES = [
 ("content",      lambda st,t: st.params.__setitem__("content","SUBSTITUTED_PAYLOAD")),
 ("overwrite",    lambda st,t: st.params.__setitem__("overwrite",True)),
 ("path",         lambda st,t: st.params.__setitem__("path","other.txt")),
 ("path_escape",  lambda st,t: st.params.__setitem__("path","../escape.txt")),
 ("verification", lambda st,t: setattr(st,"verification",__import__("arion.state.models",fromlist=["VerificationPolicy"]).VerificationPolicy("non_empty",{"min_chars":1}))),
]
print(f"{'FIELD':16}{'GOAL':12}{'FP UNCHANGED':14}{'EXECUTED CONTENT':22}{'SWAP HONOURED?'}")
print("-"*96)
for name, mut in CASES:
    try:
        r=run(name,mut)
        honoured = r["fp_unchanged"] is True and r["goal_status"]=="completed"
        print(f"{name:16}{r['goal_status']:12}{str(r['fp_unchanged']):14}{str(r['executed_content'])[:21]:22}{honoured}")
    except Exception as e:
        print(f"{name:16}HARNESS ERROR {type(e).__name__}: {str(e)[:50]}")
