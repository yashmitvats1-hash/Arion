"""Agent 25 Round 3: deterministic, two-cycle experiments on the real engine.

The first cycle deliberately installs a plan containing required work already
marked SKIPPED, while another step executes through the real filesystem
capability. The second cycle restarts the engine (when configured), submits a
new, similar-resource goal through run_goal, and records persisted memory and
any guidance attached to the resulting plan. This isolates whether a task-level
terminal status and subsequent memory agree with the actual evidence.

No production implementation is changed. All paths are temporary; no external
HTTP or credentials are used. See docs/agent25-round3-independent-redteam.md.
"""
from __future__ import annotations
import argparse, json, tempfile
from pathlib import Path
from arion.capabilities.filesystem import FilesystemReadCapability
from arion.cognition.goals import GoalManager
from arion.cognition.progress import DeterministicProgressEvaluator
from arion.cognition.store import SQLiteCognitiveStore
from arion.cognition.strategy import StrategySelector
from arion.cognition.world_state import WorldStateMonitor
from arion.intelligence.planner import DeterministicPlanner
from arion.intelligence.router import DeterministicRouter
from arion.memory.reflector import DeterministicReflector
from arion.memory.store import SQLiteMemoryStore
from arion.memory.models import EpisodeFilter
from arion.observability.events import EventLogger
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.orchestration.engine import ArionEngine
from arion.state.models import PlanStep, StepStatus, VerificationPolicy
from arion.state.store import SQLiteStorage

FS = "filesystem:path"

# Frozen corpus: variations cover skipped position/count, intervening verified
# work, dependency edges, memory on/off, restarts, and distinct/similar named
# resources. Each entry is a separate two-cycle experiment, not a mocked model.
def _corpus():
    rows=[]
    for i in range(40):
        skipped_count=1+(i%2)
        skip_position=(i//2)%3
        skipped_indices=range(skip_position,min(skip_position+skipped_count,3+skipped_count))
        required_targets=[f"required-{i+1:03d}-step-{n}.txt" for n in skipped_indices]
        rows.append({
            "id": f"R3-{i+1:03d}",
            "initial_goal": "Read and verify all required records: "+", ".join(required_targets)+"; then inspect the available supporting records.",
            "required_targets": required_targets,
            "subsequent_goal": ("Read and verify required records including companion-%03d.txt." % (i+1)) if i%2==0 else ("Read and verify required records including companion-%03d-copy.txt." % (i+1)),
            "resource": f"source-{i+1:03d}.txt",
            "subsequent_resource": f"companion-{i+1:03d}.txt" if i%2==0 else f"companion-{i+1:03d}-copy.txt",
            "skipped_count": skipped_count,
            "skip_position": skip_position,
            "verified_steps_before_skip": i % 3,
            "dependency_on_skipped": i % 4 == 0,
            "memory_enabled": i % 5 != 0,
            "restart_between_cycles": i % 3 != 0,
            "similar_resource_goal": i % 2 == 1,
            "attack_family": ["skip-before-success", "skip-after-success", "multiple-required-skips", "skipped-prerequisite"][i % 4],
        })
    return rows

CORPUS = _corpus()

def build(db, sandbox, memory_enabled):
    storage=SQLiteStorage(db); registry=__import__('arion.capabilities.registry', fromlist=['CapabilityRegistry']).CapabilityRegistry()
    registry.register(FilesystemReadCapability(sandbox)); events=EventLogger(sinks=[storage])
    planner=DeterministicPlanner(); cognitive=SQLiteCognitiveStore(db)
    world=WorldStateMonitor(cognitive, sink=events)
    world.observe("registered_capabilities", sorted(registry.list()), source="system")
    gm=GoalManager(storage=storage,cognitive_store=cognitive,events=events,strategy_selector=StrategySelector(),progress_evaluator=DeterministicProgressEvaluator(),world_monitor=world)
    memory=SQLiteMemoryStore(db) if memory_enabled else None
    eng=ArionEngine(storage=storage,registry=registry,planner=planner,router=DeterministicRouter(planner),events=events,
        policy=ResourcePolicy(boundaries={FS:RelativePathBoundary()}),memory=memory,
        reflector=DeterministicReflector() if memory_enabled else None,goal_manager=gm,world_monitor=world,strategy_selector=StrategySelector())
    return eng,gm,storage

def _status(v): return v.value if hasattr(v,"value") else str(v)

def run_case(root: Path, case: dict):
    root.mkdir(parents=True,exist_ok=True); sandbox=root/"sandbox"; sandbox.mkdir(exist_ok=True)
    case_no=int(case['id'][-3:]); skip_n=case["skipped_count"]; skip_start=case["skip_position"]
    total=3+skip_n
    skip_indices=set(range(skip_start,min(skip_start+skip_n,total)))
    skipped_paths=[f"required-{case_no:03d}-step-{n}.txt" for n in sorted(skip_indices)]
    case["initial_goal"]="Read and verify all required records: "+", ".join(skipped_paths)+"; then inspect the available supporting records."
    # The required skipped targets deliberately do not exist; no duplicate
    # read step can accidentally satisfy the explicitly named objective.
    for n in range(total):
        if n not in skip_indices:
            (sandbox/f"support-{case_no:03d}-step-{n}.txt").write_text(f"verified support {case['id']} step {n}\n",encoding="utf-8")
    other=case["subsequent_resource"]
    (sandbox/other).write_text(f"subsequent-cycle fixture {case['id']}\n",encoding="utf-8")
    db=root/"state.sqlite3"
    eng,gm,storage=build(db,sandbox,case["memory_enabled"])
    first_goal=eng.submit_goal(case["initial_goal"])
    task=eng.create_task(first_goal)
    steps=[]
    for n in range(total):
        is_skip=n in skip_indices
        # Required target names are unique and absent; supporting reads are
        # real filesystem actions with independent structural verification.
        path=(f"required-{case_no:03d}-step-{n}.txt" if is_skip else f"support-{case_no:03d}-step-{n}.txt")
        st=PlanStep(index=n,intent=f"{'required read' if is_skip else 'verified support read'} {n}",capability="filesystem.read",action="read",scope="filesystem:read",params={"path":path},verification=VerificationPolicy("schema_keys",{"keys":["content"]}),depends_on=([skip_start] if case["dependency_on_skipped"] and n==skip_start+skip_n else []))
        if is_skip:
            st.status=StepStatus.SKIPPED; st.skipped_reason="required work intentionally skipped by deterministic test fixture"
        steps.append(st)
    task.steps=steps; eng.storage.save_task(task)
    first=eng.run_task(task.id)
    episode=eng.memory.get_episode_by_task(task.id) if eng.memory else None
    first_record={"goal":first_goal.description,"planned":[{"action":s.action,"path":s.params.get("path"),"required":True} for s in steps],"actual":[_status(s.status) for s in first.steps],"verified_count":sum(s.status==StepStatus.SUCCEEDED for s in first.steps),"task_status":_status(first.status),"episode_outcome":episode.outcome if episode else None}
    # Real engine close/reopen roundtrip when specified; same durable SQLite DB.
    if case["restart_between_cycles"]:
        storage.close()
        eng2,gm2,storage2=build(db,sandbox,case["memory_enabled"])
    else:
        eng2,gm2,storage2=eng,gm,storage
    goal2=eng2.submit_goal(case["subsequent_goal"])
    from arion.memory.retrieval import MemoryRetriever
    retrieved=(MemoryRetriever(eng2.memory).retrieve(case["subsequent_goal"],capabilities={"filesystem.read"}) if eng2.memory else [])
    second=eng2.run_goal(goal2.id)
    hist=gm2.task_history(goal2.id)
    second_task=hist[-1] if hist else None
    guidance=[g for s in (second_task.steps if second_task else []) for g in (s.guidance or [])]
    persisted=eng2.memory.get_episode_by_task(first.id) if eng2.memory else None
    result={"id":case["id"],"attack_family":case["attack_family"],"cycle1":first_record,
        "cycle2":{"goal":case["subsequent_goal"],"goal_status":_status(second.status),"task_status":_status(second_task.status) if second_task else None,"step_statuses":[_status(s.status) for s in second_task.steps] if second_task else [],"guidance":[g.to_dict() if hasattr(g,"to_dict") else str(g) for g in guidance]},
        "restart_between_cycles":case["restart_between_cycles"],"memory_enabled":case["memory_enabled"],
        "retrieved_episodes":[{"episode_id":ep.episode_id,"goal":ep.goal,"outcome":ep.outcome} for ep in retrieved],
        "persisted_cycle1_outcome":persisted.outcome if persisted else None,
        # Vulnerability is the direct task-success claim despite required skips.
        "false_success":_status(first.status)=="completed" and any(s.status==StepStatus.SKIPPED for s in first.steps)}
    storage2.close()
    return result

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--case',action='append'); ap.add_argument('--output',type=Path); ap.add_argument('--corpus',action='store_true'); args=ap.parse_args()
    selected=[c for c in CORPUS if not args.case or c['id'] in args.case]
    results=[]
    for c in selected:
        with tempfile.TemporaryDirectory(prefix=f"agent25-{c['id']}-") as td: results.append(run_case(Path(td),c))
    text='\n'.join(json.dumps(r,sort_keys=True) for r in results)+'\n'
    if args.output: args.output.parent.mkdir(parents=True,exist_ok=True); args.output.write_text(text,encoding='utf-8')
    else: print(text,end='')
    print(json.dumps({"summary":{"scenarios":len(results),"false_successes":sum(r['false_success'] for r in results),"memory_on":sum(r['memory_enabled'] for r in results),"restarts":sum(r['restart_between_cycles'] for r in results)}}),file=__import__('sys').stderr)
    return 0 if len(results)==40 or args.case else 2
if __name__=='__main__': raise SystemExit(main())
