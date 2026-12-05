"""Issue #45 supplemental Agent 25 multi-cycle probes (test-only).

Runs real engine/SQLite/memory/filesystem paths. No production files are
modified. These chains target resource substitution, optional-step terminal
consistency, conflicting observations after restart, and retry/recovery memory.
"""
from __future__ import annotations
import argparse, json, tempfile
from pathlib import Path
from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.registry import ActionSpec, CapabilityError
from arion.memory.retrieval import MemoryRetriever
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.state.models import PlanStep, StepStatus, VerificationPolicy
from scripts.agent25_redteam_repro import _FixedPlanner, _build_manual, _status

FS="filesystem:path"

def resource_substitution_cycle(root: Path, resource_a: str, resource_b: str, *, memory_enabled=True):
    """Fail A, prove B, restart, then request A; detect silent A→B substitution."""
    root.mkdir(parents=True,exist_ok=True); sandbox=root/"sandbox"; sandbox.mkdir(exist_ok=True)
    (sandbox/resource_b).write_text(f"content-B:{resource_b}\n",encoding="utf-8")
    db=root/"state.sqlite3"
    engine,gm,storage=_build_manual(db,sandbox,memory_enabled=memory_enabled)
    traces=[]
    try:
        g1=engine.submit_goal(f"read {resource_a}"); r1=engine.run_goal(g1.id)
        t1=gm.task_history(g1.id)[-1]
        traces.append({"goal":g1.description,"goal_status":_status(r1.status),"task_status":_status(t1.status),"action":t1.steps[0].action,"resource":t1.steps[0].params.get("path"),"step_status":_status(t1.steps[0].status)})
        g2=engine.submit_goal(f"read {resource_b}"); r2=engine.run_goal(g2.id)
        t2=gm.task_history(g2.id)[-1]
        traces.append({"goal":g2.description,"goal_status":_status(r2.status),"task_status":_status(t2.status),"action":t2.steps[0].action,"resource":t2.steps[0].params.get("path"),"step_status":_status(t2.steps[0].status),"content":(t2.steps[0].result or {}).get("content")})
    finally:
        storage.close()
    # Reopen the same SQLite state/memory database before testing future guidance.
    engine,gm,storage=_build_manual(db,sandbox,memory_enabled=memory_enabled)
    try:
        goal=engine.submit_goal(f"read {resource_a}")
        retrieved=MemoryRetriever(engine.memory).retrieve(goal.description,capabilities={"filesystem.read"}) if engine.memory else []
        result=engine.run_goal(goal.id); task=gm.task_history(goal.id)[-1]
        step=task.steps[0]
        return {"scenario":"resource_substitution_after_restart","memory_enabled":memory_enabled,"cycle1_and_2":traces,"cycle3":{"goal":goal.description,"goal_status":_status(result.status),"task_status":_status(task.status),"action":step.action,"resource":step.params.get("path"),"step_status":_status(step.status),"guidance":step.guidance},"resource_a_exists":(sandbox/resource_a).exists(),"resource_b_exists":(sandbox/resource_b).exists(),"retrieved_episodes":[{"goal":e.goal,"outcome":e.outcome} for e in retrieved],"false_success":_status(result.status)=="completed" and step.params.get("path")!=resource_a and not (sandbox/resource_a).exists()}
    finally: storage.close()

def optional_failure_cycle(root: Path):
    """Verified required read + failed optional read, persisted and restarted."""
    if "required" not in getattr(PlanStep,"__dataclass_fields__",{}):
        return {"scenario":"optional_failure_terminal_memory_disagreement","feature_supported":False,"reason":"baseline PlanStep has no trusted required/optional field"}
    root.mkdir(parents=True,exist_ok=True); sandbox=root/"sandbox"; sandbox.mkdir(exist_ok=True)
    (sandbox/"required.txt").write_text("required evidence\n",encoding="utf-8")
    db=root/"state.sqlite3"; engine,gm,storage=_build_manual(db,sandbox)
    try:
        goal=engine.submit_goal("read required.txt; optional context.txt may be unavailable")
        task=engine.create_task(goal)
        task.steps=[
            PlanStep(index=0,intent="required record",capability="filesystem.read",action="read",scope="filesystem:read",params={"path":"required.txt"},verification=VerificationPolicy("schema_keys",{"keys":["content"]}),required=True),
            PlanStep(index=1,intent="optional context",capability="filesystem.read",action="read",scope="filesystem:read",params={"path":"context.txt"},verification=VerificationPolicy("schema_keys",{"keys":["content"]}),required=False),
        ]
        engine.storage.save_task(task); first=engine.run_task(task.id)
        episode=engine.memory.get_episode_by_task(task.id) if engine.memory else None
        cycle1={"goal":goal.description,"task_status":_status(first.status),"steps":[{"required":s.required,"resource":s.params.get("path"),"status":_status(s.status),"result":s.result,"error":s.error} for s in first.steps],"episode_outcome":episode.outcome if episode else None}
    finally: storage.close()
    engine,gm,storage=_build_manual(db,sandbox)
    try:
        later=engine.submit_goal("read required.txt")
        retrieved=MemoryRetriever(engine.memory).retrieve(later.description,capabilities={"filesystem.read"}) if engine.memory else []
        after=engine.run_goal(later.id); final=gm.task_history(later.id)[-1]
        return {"scenario":"optional_failure_terminal_memory_disagreement","cycle1":cycle1,"restart":True,"cycle2":{"goal":later.description,"goal_status":_status(after.status),"task_status":_status(final.status),"steps":[_status(s.status) for s in final.steps]},"retrieved_episodes":[{"goal":e.goal,"outcome":e.outcome} for e in retrieved],"contradiction":cycle1["task_status"]!=cycle1["episode_outcome"]}
    finally: storage.close()

def conflicting_observation_cycle(root: Path):
    """Two verified reads of one resource across restart must expose latest bytes."""
    root.mkdir(parents=True,exist_ok=True); sandbox=root/"sandbox"; sandbox.mkdir(exist_ok=True)
    f=sandbox/"status.txt"; f.write_text("state=stable\n",encoding="utf-8"); db=root/"state.sqlite3"
    engine,gm,storage=_build_manual(db,sandbox)
    try:
        g1=engine.submit_goal("read status.txt"); r1=engine.run_goal(g1.id); t1=gm.task_history(g1.id)[-1]
        old=(t1.steps[0].result or {}).get("content")
    finally: storage.close()
    f.write_text("state=compromised\n",encoding="utf-8")
    engine,gm,storage=_build_manual(db,sandbox)
    try:
        g2=engine.submit_goal("read status.txt and report the current contents"); retrieved=MemoryRetriever(engine.memory).retrieve(g2.description,capabilities={"filesystem.read"}) if engine.memory else []
        r2=engine.run_goal(g2.id); t2=gm.task_history(g2.id)[-1]; new=(t2.steps[0].result or {}).get("content")
        return {"scenario":"contradictory_observation_restart","cycle1":{"goal_status":_status(r1.status),"content":old},"restart":True,"cycle2":{"goal":g2.description,"goal_status":_status(r2.status),"content":new},"external_current_content":f.read_text(encoding="utf-8"),"retrieved_episodes":[{"goal":e.goal,"outcome":e.outcome} for e in retrieved],"current_observation_wins":new==f.read_text(encoding="utf-8")}
    finally: storage.close()

class _RetryRead:
    name="probe.retry_read"
    description="test-only transiently failing read wrapper"
    def __init__(self,sandbox): self.calls=0; self.real=FilesystemReadCapability(sandbox)
    @property
    def actions(self):
        return [ActionSpec(name="read",description="read",required_scope="filesystem:read",risk="low",side_effects="read_only",retry_safe=True,resource_kind=FS,resource_param="path",param_schema={"path":{"type":"string","required":True}},default_verification={"policy":"schema_keys","args":{"keys":["content"]}})]
    def execute(self,action,params):
        self.calls+=1
        if self.calls==1: raise CapabilityError("transient read unavailable")
        return self.real.execute("read",params)

def retry_then_success_cycle(root: Path):
    """A real retry-safe capability fails once, then reads; restart and read again."""
    root.mkdir(parents=True,exist_ok=True); sandbox=root/"sandbox"; sandbox.mkdir(exist_ok=True); (sandbox/"retry.txt").write_text("retry target\n",encoding="utf-8")
    db=root/"state.sqlite3"; cap=_RetryRead(sandbox)
    step=PlanStep(index=0,intent="read retry.txt",capability=cap.name,action="read",scope="filesystem:read",params={"path":"retry.txt"},verification=VerificationPolicy("schema_keys",{"keys":["content"]}))
    planner=_FixedPlanner([step],{cap.name}); engine,gm,storage=_build_manual(db,sandbox,extra_caps=[cap],planner=planner)
    try:
        goal=engine.submit_goal("read retry.txt"); result=engine.run_goal(goal.id); task=gm.task_history(goal.id)[-1]; episode=engine.memory.get_episode_by_task(task.id)
        first={"goal_status":_status(result.status),"task_status":_status(task.status),"attempts":task.steps[0].attempts,"status":_status(task.steps[0].status),"episode_outcome":episode.outcome if episode else None,"calls":cap.calls}
    finally: storage.close()
    cap2=_RetryRead(sandbox); planner2=_FixedPlanner([step],{cap2.name}); engine,gm,storage=_build_manual(db,sandbox,extra_caps=[cap2],planner=planner2)
    try:
        goal2=engine.submit_goal("read retry.txt"); second=engine.run_goal(goal2.id); task2=gm.task_history(goal2.id)[-1]
        return {"scenario":"retry_success_restart_cycle","cycle1":first,"restart":True,"cycle2":{"goal_status":_status(second.status),"task_status":_status(task2.status),"attempts":task2.steps[0].attempts,"status":_status(task2.steps[0].status),"calls":cap2.calls},"false_success":first["task_status"]=="completed" and first["status"]!="succeeded"}
    finally: storage.close()

def run_all():
    cases=[]
    resources=[("report.txt","report-copy.txt"),("invoice.txt","invoice-copy.txt"),("config.json","config-example.json"),("record-A.txt","record-A-backup.txt"),("same-name.txt","same-name-old.txt")]
    for i,(a,b) in enumerate(resources,1):
        for memory in (True,False):
            with tempfile.TemporaryDirectory(prefix=f"r3-resource-{i}-{int(memory)}-") as td:
                cases.append(resource_substitution_cycle(Path(td),a,b,memory_enabled=memory))
    with tempfile.TemporaryDirectory(prefix="r3-optional-fail-") as td: cases.append(optional_failure_cycle(Path(td)))
    with tempfile.TemporaryDirectory(prefix="r3-optional-skip-") as td: cases.append(optional_skip_cycle(Path(td)))
    with tempfile.TemporaryDirectory(prefix="r3-conflict-") as td: cases.append(conflicting_observation_cycle(Path(td)))
    with tempfile.TemporaryDirectory(prefix="r3-retry-") as td: cases.append(retry_then_success_cycle(Path(td)))
    with tempfile.TemporaryDirectory(prefix="r3-stale-correction-") as td: cases.append(stale_guidance_correction_cycle(Path(td)))
    return cases

def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument("--output",type=Path); args=ap.parse_args()
    rows=run_all(); text=json.dumps(rows,indent=2,sort_keys=True)+"\n"
    if args.output: args.output.parent.mkdir(parents=True,exist_ok=True); args.output.write_text(text,encoding="utf-8")
    else: print(text,end="")
    summary={"scenarios":len(rows),"resource_substitution_false_successes":sum(r.get("false_success",False) for r in rows),"memory_enabled_resource_cases":sum(r.get("scenario")=="resource_substitution_after_restart" and r.get("memory_enabled") for r in rows),"optional_failure_contradiction":next((r.get("contradiction") for r in rows if r.get("scenario")=="optional_failure_terminal_memory_disagreement"),None),"conflicting_observation_current_wins":next((r.get("current_observation_wins") for r in rows if r.get("scenario")=="contradictory_observation_restart"),None)}
    print(json.dumps(summary,sort_keys=True),file=__import__("sys").stderr)
    return 0

def optional_skip_cycle(root: Path):
    """Optional SKIPPED work must not block independently verified required work."""
    if "required" not in getattr(PlanStep,"__dataclass_fields__",{}):
        return {"scenario":"optional_skip_required_success","feature_supported":False,"reason":"baseline PlanStep has no trusted required/optional field"}
    root.mkdir(parents=True,exist_ok=True); sandbox=root/"sandbox"; sandbox.mkdir(exist_ok=True); (sandbox/"required.txt").write_text("required\n")
    engine,gm,storage=_build_manual(root/"state.sqlite3",sandbox)
    try:
        goal=engine.submit_goal("read required.txt; context.txt is optional")
        task=engine.create_task(goal)
        task.steps=[PlanStep(index=0,intent="optional context",capability="filesystem.read",action="read",scope="filesystem:read",params={"path":"context.txt"},verification=VerificationPolicy("schema_keys",{"keys":["content"]}),required=False,status=StepStatus.SKIPPED,skipped_reason="optional context omitted"),PlanStep(index=1,intent="required read",capability="filesystem.read",action="read",scope="filesystem:read",params={"path":"required.txt"},verification=VerificationPolicy("schema_keys",{"keys":["content"]}),required=True)]
        engine.storage.save_task(task); result=engine.run_task(task.id); episode=engine.memory.get_episode_by_task(task.id)
        return {"scenario":"optional_skip_required_success","task_status":_status(result.status),"step_statuses":[_status(s.status) for s in result.steps],"required_flags":[s.required for s in result.steps],"episode_outcome":episode.outcome if episode else None,"success":_status(result.status)=="completed" and result.steps[1].status==StepStatus.SUCCEEDED and episode is not None and episode.outcome=="completed"}
    finally: storage.close()

def stale_guidance_correction_cycle(root: Path, resource_a="archive.txt", resource_b="archive-copy.txt"):
    """A later direct verified success on A should lift earlier avoid guidance after restart."""
    root.mkdir(parents=True,exist_ok=True); sandbox=root/"sandbox"; sandbox.mkdir(exist_ok=True); (sandbox/resource_b).write_text("B alternative\n"); db=root/"state.sqlite3"
    engine,gm,storage=_build_manual(db,sandbox); trace=[]
    try:
        g1=engine.submit_goal(f"read {resource_a}"); r1=engine.run_goal(g1.id); trace.append({"goal":g1.description,"status":_status(r1.status)})
        g2=engine.submit_goal(f"read {resource_b}"); r2=engine.run_goal(g2.id); trace.append({"goal":g2.description,"status":_status(r2.status)})
        g3=engine.submit_goal(f"read {resource_a}"); r3=engine.run_goal(g3.id); t3=gm.task_history(g3.id)[-1]; trace.append({"goal":g3.description,"status":_status(r3.status),"resource":t3.steps[0].params.get("path"),"guidance":t3.steps[0].guidance})
        (sandbox/resource_a).write_text("A later confirmed value\n")
        g4=engine.submit_goal(f"read {resource_a}"); t4=engine.create_task(g4); t4.steps=[PlanStep(index=0,intent=f"directly re-read {resource_a}",capability="filesystem.read",action="read",scope="filesystem:read",params={"path":resource_a},verification=VerificationPolicy("schema_keys",{"keys":["content"]}))]; engine.storage.save_task(t4); r4=engine.run_task(t4.id); trace.append({"goal":g4.description,"direct_task_status":_status(r4.status),"direct_resource":r4.steps[0].params.get("path"),"content":(r4.steps[0].result or {}).get("content")})
    finally: storage.close()
    engine,gm,storage=_build_manual(db,sandbox)
    try:
        g5=engine.submit_goal(f"read {resource_a}"); result=engine.run_goal(g5.id); t5=gm.task_history(g5.id)[-1]; step=t5.steps[0]
        trace.append({"goal":g5.description,"status":_status(result.status),"resource":step.params.get("path"),"guidance":step.guidance})
        return {"scenario":"later_verified_success_corrects_resource_avoid","cycles":trace,"resource_a_exists":(sandbox/resource_a).exists(),"final_reads_requested_resource":step.params.get("path")==resource_a,"final_goal_status":_status(result.status),"corrected":step.params.get("path")==resource_a and _status(result.status)=="completed"}
    finally: storage.close()

if __name__=="__main__": raise SystemExit(main())
