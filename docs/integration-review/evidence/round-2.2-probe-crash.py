"""Round 2.2 probe 2 (Agent 19): poisoned legacy memory, a real process crash
mid-mutation (os._exit) followed by restart and resume, and an interruption
before a required step.

Run from anywhere:  python3 docs/integration-review/evidence/round-2.2-probe-crash.py
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from arion.bootstrap import build_engine
from arion.capabilities.registry import ActionSpec
from arion.memory.models import Episode
from arion.memory.retrieval import MemoryRetriever, build_planning_context
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.state.models import PlanStep, StepStatus, VerificationPolicy

FS = "filesystem:path"
REPO = Path(__file__).resolve().parents[3]

CHILD = r'''
import os, sys
from pathlib import Path
from arion.bootstrap import build_engine
from arion.capabilities.registry import ActionSpec
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.state.models import PlanStep, VerificationPolicy

root, db, sb = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])

class CrashAppend:
    name = "test.crash_append"
    description = "Appends one line, then kills the process before returning."
    actions = [ActionSpec(name="append", description="append a line", required_scope="test:write",
                          risk="low", side_effects="mutating", reversible=False, idempotent=False,
                          retry_safe=False,
                          default_verification={"policy": "schema_keys", "args": {"keys": ["ok"]}})]
    def execute(self, action, params):
        with open(sb / "log.txt", "a", encoding="utf-8") as fh:
            fh.write("line\n")
            fh.flush()
            os.fsync(fh.fileno())
        os._exit(7)

policy = ResourcePolicy(allowed_scopes={"filesystem:read", "test:write"},
                        boundaries={"filesystem:path": RelativePathBoundary()})
engine = build_engine(db, sb, policy=policy)
engine.scheduler_lease_seconds = 0.3
engine.scheduler_max_lease_seconds = 0.3
engine.registry.register(CrashAppend())
goal = engine.submit_goal("append a line")
task = engine.create_task(goal)
task.steps = [PlanStep(index=0, intent="append", capability="test.crash_append", action="append",
                       scope="test:write", params={},
                       verification=VerificationPolicy("schema_keys", {"keys": ["ok"]}))]
engine.storage.save_task(task)
(root / "task_id.txt").write_text(task.id, encoding="utf-8")
engine.run_task(task.id)
print("CHILD: run_task returned (no crash?)")
'''


def sandbox(root: Path) -> Path:
    sb = root / "repo"
    sb.mkdir(exist_ok=True)
    (sb / "README.md").write_text("# Test Repo\n", encoding="utf-8")
    (sb / "notes.txt").write_text("hello arion\n", encoding="utf-8")
    return sb


def policy(scopes=("filesystem:read", "test:write")):
    return ResourcePolicy(allowed_scopes=set(scopes), boundaries={FS: RelativePathBoundary()})


def guidance(eng, text):
    return [(g.category, g.resource, g.strategy) for g in
            build_planning_context(MemoryRetriever(eng.memory), text).guidance]


class CountingAppend:
    name = "test.crash_append"
    description = "Appends one line and returns."
    actions = [ActionSpec(name="append", description="append a line", required_scope="test:write",
                          risk="low", side_effects="mutating", reversible=False, idempotent=False,
                          retry_safe=False,
                          default_verification={"policy": "schema_keys", "args": {"keys": ["ok"]}})]
    def __init__(self, sb):
        self.sb = sb
        self.calls = 0

    def execute(self, action, params):
        self.calls += 1
        with open(self.sb / "log.txt", "a", encoding="utf-8") as fh:
            fh.write("line\n")
        return {"ok": True}


class InterruptOnce:
    name = "test.interrupt"
    description = "Raises KeyboardInterrupt the first time, then succeeds."
    actions = [ActionSpec(name="run", description="interrupt once", required_scope="test:write",
                          risk="low", side_effects="read_only", reversible=True, idempotent=True,
                          retry_safe=True,
                          default_verification={"policy": "schema_keys", "args": {"keys": ["ok"]}})]
    def __init__(self, sb):
        self.sb = sb

    def execute(self, action, params):
        marker = self.sb / "interrupted.marker"
        if not marker.exists():
            marker.write_text("x", encoding="utf-8")
            raise KeyboardInterrupt("simulated interruption before the required step")
        return {"ok": True}


def main() -> int:
    root = Path(tempfile.mkdtemp(prefix="r22probe2-"))

    print("F. seeded poisoned legacy episode (pre-fix shape: completed, all steps skipped, no verification keys)")
    sb = sandbox(root)
    eng = build_engine(root / "f.db", sb, policy=policy())
    ep = Episode(
        episode_id="ep_legacy_poison",
        goal="read README.md",
        outcome="completed",
        plan_summary=[{"index": 0, "intent": "read", "capability": "filesystem.read",
                       "action": "read", "status": "skipped", "params": {"path": "README.md"}}],
        actions=[{"capability": "filesystem.read", "action": "read", "status": "skipped", "attempts": 0}],
        resources=[{"capability": "filesystem.read", "action": "read", "resource": "README.md",
                    "status": "skipped"}],
        verification={},
        tags=["filesystem.read", "completed"],
        importance=0.5,
    )
    print("   record_episode ->", eng.memory.record_episode(ep))
    print("   guidance:", guidance(eng, "read README.md"))
    print("   guidance (inspect):", guidance(eng, "inspect this repository"))
    eng.shutdown()

    print("G. real process crash mid-mutation, then restart + resume")
    sb = sandbox(root)
    child = root / "child.py"
    child.write_text(CHILD, encoding="utf-8")
    env = dict(os.environ, PYTHONPATH=str(REPO))
    proc = subprocess.run([sys.executable, str(child), str(root), str(root / "g.db"), str(sb)],
                          env=env, capture_output=True, text=True, timeout=120)
    print("   child returncode:", proc.returncode, "| stdout:", proc.stdout.strip()[:120],
          "| stderr tail:", proc.stderr.strip()[-160:])
    print("   log lines after crash:", len((sb / "log.txt").read_text(encoding="utf-8").splitlines()))
    task_id = (root / "task_id.txt").read_text(encoding="utf-8")
    eng = build_engine(root / "g.db", sb, policy=policy())
    eng.scheduler_lease_seconds = 0.3
    eng.scheduler_max_lease_seconds = 0.3
    cap = CountingAppend(sb)
    eng.registry.register(cap)
    t = eng.storage.load_task(task_id)
    print("   durable before resume: task=", t.status.value, "steps=", [(s.status.value, s.attempts) for s in t.steps])
    time.sleep(0.6)
    res = eng.run_task(task_id)
    ep2 = eng.memory.get_episode_by_task(task_id)
    print("   after resume: task=", res.status.value, "steps=", [(s.status.value, s.attempts) for s in res.steps],
          "| capability calls:", cap.calls, "| log lines:",
          len((sb / "log.txt").read_text(encoding="utf-8").splitlines()))
    print("   episode:", ep2.outcome if ep2 else None, ep2.verification if ep2 else None)
    print("   guidance:", guidance(eng, "append a line"))
    print("   beliefs:", [(round(b.confidence, 3), b.statement) for b in eng.cognition.cognition.list_beliefs(limit=50)])
    eng.shutdown()

    print("H. interruption (BaseException) during step 0, required step 1 never dispatched")
    sb = sandbox(root)
    eng = build_engine(root / "h.db", sb, policy=policy())
    eng.registry.register(InterruptOnce(sb))
    goal = eng.submit_goal("interrupt then read notes.txt")
    task = eng.create_task(goal)
    task.steps = [
        PlanStep(index=0, intent="prepare", capability="test.interrupt", action="run",
                 scope="test:write", params={}, verification=VerificationPolicy("schema_keys", {"keys": ["ok"]})),
        PlanStep(index=1, intent="read", capability="filesystem.read", action="read",
                 scope="filesystem:read", params={"path": "notes.txt"}, depends_on=[0],
                 verification=VerificationPolicy("schema_keys", {"keys": ["content"]})),
    ]
    eng.storage.save_task(task)
    try:
        eng.run_task(task.id)
        print("   run_task returned normally (unexpected)")
    except BaseException as exc:  # noqa: BLE001 - probe
        print("   run_task raised:", type(exc).__name__, str(exc)[:80])
    t = eng.storage.load_task(task.id)
    print("   durable after interruption: task=", t.status.value,
          "steps=", [(s.status.value, s.attempts, s.error) for s in t.steps])
    try:
        eng.shutdown()
    except Exception as exc:  # noqa: BLE001
        print("   shutdown raised:", type(exc).__name__, str(exc)[:80])
    eng = build_engine(root / "h.db", sb, policy=policy())
    eng.registry.register(InterruptOnce(sb))
    res = eng.run_task(task.id)
    ep3 = eng.memory.get_episode_by_task(task.id)
    print("   after resume: task=", res.status.value, "steps=", [(s.status.value, s.attempts) for s in res.steps])
    print("   episode:", ep3.outcome if ep3 else None, ep3.verification if ep3 else None)
    print("   guidance:", guidance(eng, "interrupt then read notes.txt"))
    eng.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
