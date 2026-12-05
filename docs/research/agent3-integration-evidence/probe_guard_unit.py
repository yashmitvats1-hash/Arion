"""Unit-level probe of the 8bdff5f guidance guard on a MIXED terminal task.

The task object is exactly what the engine persists when a plan contains one
step that memory guidance skipped (a resource step) and one step that executed
(a capability that declares no resource): status COMPLETED, step 0 SKIPPED,
step 1 SUCCEEDED. The REAL lifecycle / reflector / guidance functions are used.
"""
import os, sys, tempfile
from pathlib import Path
REPO = os.environ.get("ARION_REPO", "/home/user/Arion"); sys.path.insert(0, REPO)
from arion.bootstrap import build_engine
from arion.capabilities.registry import ActionSpec
from arion.memory.guidance import build_guidance_for_episode
from arion.memory.lifecycle import build_episode_from_task
from arion.memory.reflector import DeterministicReflector
from arion.orchestration.authz import ResourcePolicy
from arion.state.models import PlanStep, StepStatus, Task, TaskStatus, VerificationPolicy

class Echo:
    name = "probe.echo"; description = "resource-less"
    actions = [ActionSpec(name="echo", description="x", required_scope="probe:echo", risk="none",
                          side_effects="read_only", retry_safe=True, resource_kind=None,
                          resource_param=None, param_schema={}, default_verification={"policy": "non_empty"})]
    def __init__(self, sandbox): self.sandbox = sandbox
    def execute(self, action, params): return {"ok": True}

tmp = Path(tempfile.mkdtemp()); sb = tmp/"sb"; sb.mkdir(); (sb/"secret.txt").write_text("top secret")
e = build_engine(db_path=tmp/"e.db", sandbox_root=sb, policy=ResourcePolicy(allowed_scopes=set()))
e.registry.register(Echo(sb))
t = Task(id="t_mixed", goal_id="g_mixed", description="read secret.txt and echo", status=TaskStatus.COMPLETED, steps=[
    PlanStep(index=0, intent="read", capability="filesystem.read", action="read", scope="filesystem:read",
             params={"path": "secret.txt"}, verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
             status=StepStatus.SKIPPED, skipped_reason="no safe alternative per memory guidance"),
    PlanStep(index=1, intent="echo", capability="probe.echo", action="echo", scope="probe:echo", params={},
             verification=VerificationPolicy("non_empty"), status=StepStatus.SUCCEEDED, result={"ok": True}),
])
ep = build_episode_from_task(t, [], e.registry)
ref = DeterministicReflector().reflect(ep)
g = build_guidance_for_episode(ep, ref)
print("episode.outcome      :", ep.outcome)
print("episode.resources    :", [(r["resource"], r["status"]) for r in ep.resources])
print("episode.verification :", ep.verification)
print("reflection           :", ref.confidence, "|", ref.lesson)
print("guidance             :", None if g is None else (g.category, g.capability, g.action, g.resource, g.reason))
e.shutdown()
