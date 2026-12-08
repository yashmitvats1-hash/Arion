"""Task 6: OMITTED retry_safe on a mutating action -> mid-run retry? (engine-driven)"""
import tempfile
from pathlib import Path
from contextlib import closing
from types import SimpleNamespace
import arion
from arion.bootstrap import build_engine
from arion.capabilities.registry import ActionSpec, CapabilityError, is_mutating
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.state.models import PlanStep, VerificationPolicy
sys_planner = __import__("scripts.audit_issue18_repro", fromlist=["FixedPlanner"]).FixedPlanner

OFFLINE=SimpleNamespace(enabled=False, fallback_enabled=False, reflection_enabled=False)
print("TREE:", arion.__file__)
EFFECTS=[]

def make_cap(declare_retry, fail=True, fail_verify=False):
    kw = dict(name="zap", description="d", required_scope="filesystem:write",
              side_effects="mutating", resource_kind="filesystem:path",
              resource_param="path", param_schema={"path":{"type":"string"}},
              default_verification={"policy":"non_empty"})
    if declare_retry is not None:
        kw["retry_safe"]=declare_retry; kw["idempotent"]=declare_retry
    class Cap:
        name="demo.zap"; description="d"; actions=[ActionSpec(**kw)]
        def execute(self, params):
            EFFECTS.append(params["path"])          # EXTERNAL EFFECT
            if fail:
                raise CapabilityError("transport failed AFTER the effect")
            return {"ok": True} if not fail_verify else {}
    return Cap

def run(declare_retry, label, fail=True, fail_verify=False):
    global EFFECTS; EFFECTS=[]
    with tempfile.TemporaryDirectory() as td:
        root=Path(td); sb=root/"sandbox"; sb.mkdir()
        pol=ResourcePolicy(allowed_scopes={"filesystem:write"},
            boundaries={"filesystem:path":RelativePathBoundary()})
        step0=PlanStep(index=0,intent="zap",capability="demo.zap",action="zap",
                       scope="filesystem:write",params={"path":"target.txt"},
                       verification=VerificationPolicy("non_empty"),max_attempts=3)
        planner=sys_planner([step0],{"demo.zap"})
        with closing(build_engine(root/"a.db", sb, policy=pol, planner=planner, model_config=OFFLINE)) as e:
            e.registry.register(make_cap(declare_retry, fail, fail_verify))
            spec=e.registry.action_spec("demo.zap","zap")
            g=e.submit_goal("zap target")
            f=e.run_goal(g.id)
            t=e.goal_manager.task_history(g.id)[-1]
            print(f"[{label}]")
            print(f"  declared retry_safe={spec.retry_safe!r} idempotent={spec.idempotent!r} mutating={is_mutating(spec)}")
            print(f"  goal={f.status.value} task={t.status.value} step.attempts={t.steps[0].attempts}")
            print(f"  EXTERNAL EFFECTS: {len(EFFECTS)}  {'<-- RETRIED' if len(EFFECTS)>1 else ''}")
            print(f"  task.error: {(t.error or '')[:170]}")
            print(f"  step.error: {(t.steps[0].error or '')[:170]}")
            print()

print("=== A. CapabilityError raised AFTER the external effect ===")
run(None,  "OMITTED retry_safe", True, False)
run(False, "explicit retry_safe=False (control)", True, False)
run(True,  "explicit retry_safe=True (declared safe)", True, False)
print("=== B. effect succeeds, VERIFICATION fails ===")
run(None,  "OMITTED retry_safe", False, True)
run(False, "explicit retry_safe=False (control)", False, True)
run(True,  "explicit retry_safe=True (declared safe)", False, True)
