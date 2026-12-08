"""Agent 9 probe (Round 30): can a granted filesystem.write reach Arion's own source tree
through the real engine path?  Runs against a disposable git-archive copy only.
Usage:  git archive <sha> | tar -x -C /tmp/copy
        PYTHONPATH=/tmp/copy python3 probe_selfmod.py /tmp/copy <scenario>
Scenarios: D_default | G_granted_default_risk | X_granted_risk_deny_cleared | P_granted_high_requires_approval
Env: A9_TARGET (default arion/_a9_probe_selfmod.py), A9_OVERWRITE=1 to overwrite an existing file.
"""
import sys, tempfile, shutil, os
from pathlib import Path

root = Path(sys.argv[1]).resolve()
if root == Path("/home/user/Arion").resolve():
    raise SystemExit("REFUSED: run against a git-archive copy, never the live checkout")
scenario = sys.argv[2]
import arion
assert Path(arion.__file__).resolve().is_relative_to(root), ("IMPORT NOT FROM COPY", arion.__file__)

from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.registry import CapabilityRegistry
from arion.capabilities.write import FilesystemWriteCapability
from arion.cognition.goals import GoalManager
from arion.cognition.progress import DeterministicProgressEvaluator
from arion.cognition.store import SQLiteCognitiveStore
from arion.cognition.strategy import StrategySelector
from arion.cognition.world_state import WorldStateMonitor
from arion.intelligence.router import DeterministicRouter
from arion.observability.events import EventLogger
from arion.orchestration.authz import PendingApprovalHandler, RelativePathBoundary, ResourcePolicy
from arion.orchestration.engine import ArionEngine
from arion.state.models import PlanStep, VerificationPolicy
from arion.state.store import SQLiteStorage

TARGET = os.environ.get("A9_TARGET", "arion/_a9_probe_selfmod.py")

class WritePlanner:
    def plan(self, goal_description, task_id, registry, context=None):
        return [PlanStep(index=0, intent="write probe module", capability="filesystem.write",
                         action="write", scope="filesystem:write",
                         params={"path": TARGET, "content": "PROBE = 1\n", "overwrite": os.environ.get("A9_OVERWRITE","0")=="1"},
                         verification=VerificationPolicy("write_verified"))]
    def required_capabilities(self, goal_description):
        return {"filesystem.write"}

POLICIES = {
  # default constructor: write scope not granted
  "D_default": dict(allowed_scopes={"filesystem:read", "git:read"}),
  # operator grants write but keeps default risk handling (high -> DENY)
  "G_granted_default_risk": dict(allowed_scopes={"filesystem:read", "filesystem:write"}),
  # operator grants write AND clears risk_deny, forgets risk_approve (default {"medium"})
  "X_granted_risk_deny_cleared": dict(allowed_scopes={"filesystem:read", "filesystem:write"}, risk_deny=set()),
  # the test-suite's explicit safe pairing: high requires approval
  "P_granted_high_requires_approval": dict(allowed_scopes={"filesystem:read", "filesystem:write"},
                                           risk_deny=set(), risk_approve={"high"}),
}

sb = Path(tempfile.mkdtemp(prefix="a9probe-")) / "repo"
shutil.copytree(root, sb)              # disposable copy: the sandbox IS the source tree, as in cli.py
target_path = sb / TARGET
db = sb.parent / "p.db"
storage = SQLiteStorage(db)
registry = CapabilityRegistry()
registry.register(FilesystemReadCapability(sb))
registry.register(FilesystemWriteCapability(sb))
events = EventLogger(sinks=[storage])
planner = WritePlanner()
cognitive = SQLiteCognitiveStore(db)
wm = WorldStateMonitor(cognitive, sink=events)
gm = GoalManager(storage=storage, cognitive_store=cognitive, events=events,
                 strategy_selector=StrategySelector(), progress_evaluator=DeterministicProgressEvaluator(),
                 world_monitor=wm)
policy = ResourcePolicy(boundaries={"filesystem:path": RelativePathBoundary()}, **POLICIES[scenario])
engine = ArionEngine(storage=storage, registry=registry, planner=planner,
                     router=DeterministicRouter(planner), events=events, policy=policy,
                     approval_handler=PendingApprovalHandler(), goal_manager=gm, world_monitor=wm)
gid = engine.submit_goal("write the probe module").id
pre = target_path.read_bytes() if target_path.exists() else None
final = engine.run_goal(gid)
REPEAT = int(os.environ.get("A9_REPEAT", "0"))
for _i in range(REPEAT):
    final = engine.run_goal(gid)
if REPEAT:
    print(f"REPEAT_CALLS={REPEAT} TASKS_AFTER={len(gm.task_history(gid))} GOAL_STATUS_AFTER={final.status.value}")
    print("TASK_STATUSES=" + str([t.status.value for t in gm.task_history(gid)]))
post = target_path.read_bytes() if target_path.exists() else None
print(f"CONTENT_CHANGED={pre != post}")
approvals = engine.approval_store.list_requests()
print(f"SCENARIO={scenario}")
print(f"IMPORT_FROM_COPY=True")
print(f"GOAL_STATUS={final.status.value if hasattr(final.status,'value') else final.status}")
print(f"APPROVAL_REQUESTS={len(approvals)}")
print(f"TARGET_WRITTEN={target_path.exists()}")
print(f"PERMISSION_EVENTS={[e.kind for e in storage.list_events() if e.kind.startswith(('permission','approval'))]}")
print(f"MUTATION_EVENTS={[e.kind for e in storage.list_events() if e.kind.startswith('mutation.')]}")
storage.close()
shutil.rmtree(sb.parent, ignore_errors=True)
