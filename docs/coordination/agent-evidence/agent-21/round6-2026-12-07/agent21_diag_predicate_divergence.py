import sys, dataclasses
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1])))
from arion.state.models import PlanStep, StepStatus, Task, TaskStatus, VerificationPolicy
from arion.state.outcomes import evaluate_completion, step_is_required, step_outcome
from arion.state.models import task_required_steps

def mk(index, status, *, required=True, optional=False, outcome=None):
    s = PlanStep(index=index, intent=f"step{index}", capability="filesystem.read",
                 action="read", scope="filesystem:read", params={"path": f"f{index}"},
                 verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
                 status=status, required=required, optional=optional)
    if outcome: s.outcome = outcome
    return s

CASES = [
  ("required+success",            [mk(0, StepStatus.SUCCEEDED, outcome="succeeded")]),
  ("required+failed",             [mk(0, StepStatus.FAILED, outcome="failed")]),
  ("required+skipped",            [mk(0, StepStatus.SKIPPED, outcome="skipped")]),
  ("required+denied",             [mk(0, StepStatus.DENIED, outcome="denied")]),
  ("required+unverifiable",       [mk(0, StepStatus.UNVERIFIABLE, outcome="unverifiable")]),
  ("required+in_doubt",           [mk(0, StepStatus.IN_DOUBT, outcome="in_doubt")]),
  ("required+not_run",            [mk(0, StepStatus.NOT_RUN, outcome="not_run")]),
  ("required_ok + optional(req=False) failed", [mk(0, StepStatus.SUCCEEDED, outcome="succeeded"), mk(1, StepStatus.FAILED, required=False, outcome="failed")]),
  ("required_ok + optional(opt=True) failed",  [mk(0, StepStatus.SUCCEEDED, outcome="succeeded"), mk(1, StepStatus.FAILED, optional=True, outcome="failed")]),
  ("required_ok + optional(req=False) skipped",[mk(0, StepStatus.SUCCEEDED, outcome="succeeded"), mk(1, StepStatus.SKIPPED, required=False, outcome="skipped")]),
  ("all optional (req=False)",    [mk(0, StepStatus.SUCCEEDED, required=False, outcome="succeeded")]),
  ("all optional (opt=True)",     [mk(0, StepStatus.SUCCEEDED, optional=True, outcome="succeeded")]),
  ("conflict required+optional",  [mk(0, StepStatus.FAILED, required=True, optional=True, outcome="failed")]),
  ("CACHED success but in_doubt ledger", [mk(0, StepStatus.SUCCEEDED)]),
]
print("%-42s %-12s %-12s %-14s %-14s" % ("case","models.req","outcomes.req","evaluate.verdict","engine.verdict"))
for name, steps in CASES:
    t = Task(id="t1", goal_id="g1", description=name, steps=steps, status=TaskStatus.RUNNING)
    mr = [s.index for s in task_required_steps(t)]
    orr = [s.index for s in steps if step_is_required(s)]
    v = evaluate_completion(t, events=None, registry=None)
    # replicate engine._task_completion
    in_doubt = [s for s in steps if s.status == StepStatus.IN_DOUBT]
    if in_doubt: eng = (False, "mutation_in_doubt")
    else:
        req = task_required_steps(t)
        if not req: eng = (False, "no_required_work")
        else:
            un = [s for s in req if s.status != StepStatus.SUCCEEDED]
            eng = (False, f"required_step_{un[0].status.value}") if un else (True, "achieved")
    print("%-42s %-12s %-12s %-14s %-14s  achieved=%s/%s" % (name, mr, orr, v.achievement.value, eng[1], v.achieved, eng[0]))
