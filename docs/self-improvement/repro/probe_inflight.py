"""Agent 9 probe: Agent-3 contract step_outcome() on a step that crashed INSIDE a mutation window.
Disposable archive copy only. Real PlanStep/StepStatus/StepOutcome and real outcomes.step_outcome."""
import sys
from pathlib import Path
from types import SimpleNamespace as NS
root = Path(sys.argv[1]).resolve()
if root == Path("/home/user/Arion").resolve():
    raise SystemExit("REFUSED: run against a git-archive copy, never the live checkout")
import arion
assert Path(arion.__file__).resolve().is_relative_to(root), ("IMPORT NOT FROM COPY", arion.__file__)
from arion.state.models import PlanStep, StepStatus, VerificationPolicy
from arion.state.outcomes import step_outcome

def step(status):
    return PlanStep(index=0, intent="write notes", capability="filesystem.write", action="write",
                    scope="filesystem:write", params={"path": "notes.txt"},
                    verification=VerificationPolicy("write_verified"), status=status)

attempted = [NS(kind="mutation.attempted", step_id="step_0", detail={})]   # dispatched, never settled
none = []
cases = [
    ("C1_RUNNING_crash_in_mutation_window", step(StepStatus.RUNNING), attempted, "IN_DOUBT (docstring rule)"),
    ("C2_control_FAILED_unsettled_attempt", step(StepStatus.FAILED), attempted, "IN_DOUBT"),
    ("C3_control_SUCCEEDED_unsettled_attempt", step(StepStatus.SUCCEEDED), attempted, "IN_DOUBT"),
    ("C4_control_RUNNING_no_dispatch", step(StepStatus.RUNNING), none, "NOT_RUN"),
]
for label, s, ev, expected in cases:
    got = step_outcome(s, ev, None).value
    print(f"{label}: observed={got} expected={expected} MATCH={got.upper() == expected.split()[0]}")
print("C1_DEFECT_PRESENT=" + str(step_outcome(step(StepStatus.RUNNING), attempted, None).value == "not_run"))
