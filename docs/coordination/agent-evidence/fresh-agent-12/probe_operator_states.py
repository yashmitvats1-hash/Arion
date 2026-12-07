"""Fresh-12 probe: operator-visible state representation (Issue #77 §4, read-only).

Drives the REAL CLI as a subprocess against a duck-typed engine built by this
script (same public constructors the product uses: SQLiteStorage, registry,
policies, ArionEngine, GoalManager). It records exactly what an operator would
see for each lifecycle state.

Nothing here modifies production code, the CLI, or approval code. It only
observes. Output: JSON fact sheet + human-readable lines on stdout.

Run:
    python3 docs/coordination/agent-evidence/fresh-agent-12/probe_operator_states.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO))

from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.http import HttpGetCapability
from arion.capabilities.registry import CapabilityError, CapabilityRegistry
from arion.capabilities.write import FilesystemWriteCapability
from arion.cognition.goals import GoalManager
from arion.cognition.progress import DeterministicProgressEvaluator
from arion.cognition.store import SQLiteCognitiveStore
from arion.cognition.strategy import StrategySelector
from arion.cognition.world_state import WorldStateMonitor
from arion.intelligence.planner import DeterministicPlanner
from arion.intelligence.router import DeterministicRouter
from arion.observability.events import EventLogger
from arion.orchestration.authz import (
    PendingApprovalHandler,
    RelativePathBoundary,
    ResourcePolicy,
)
from arion.orchestration.engine import ArionEngine
from arion.state.models import PlanStep, VerificationPolicy
from arion.state.store import SQLiteStorage

FS = "filesystem:path"
RESULTS: dict[str, dict] = {}


# ---------------------------------------------------------------- planners ---
class WritePlanner:
    """One high-risk filesystem.write step (risk=high -> REQUIRE_APPROVAL)."""

    def plan(self, goal_description, task_id, registry, context=None):
        return [
            PlanStep(
                index=0,
                intent="write notes",
                capability="filesystem.write",
                action="write",
                scope="filesystem:write",
                params={"path": "notes.txt", "content": "hello", "overwrite": False},
                verification=VerificationPolicy("write_verified"),
            )
        ]

    def required_capabilities(self, goal_description):
        return {"filesystem.write"}


class FailingWrite(FilesystemWriteCapability):
    """Mutation applied, then a failure: partial non-retry-safe effect."""

    def execute(self, action, params):
        super().execute(action, dict(params))
        raise CapabilityError("fsync failed after write")


# ------------------------------------------------------------------ engines ---
def approval_engine(db: str, sandbox: Path, ttl: float | None = None):
    sandbox.mkdir(parents=True, exist_ok=True)
    storage = SQLiteStorage(db)
    registry = CapabilityRegistry()
    registry.register(FilesystemReadCapability(sandbox))
    registry.register(FilesystemWriteCapability(sandbox))
    events = EventLogger(sinks=[storage])
    planner = WritePlanner()
    cognitive = SQLiteCognitiveStore(db)
    wm = WorldStateMonitor(cognitive, sink=events)
    wm.observe("registered_capabilities", sorted(registry.list()), source="system")
    gm = GoalManager(
        storage=storage,
        cognitive_store=cognitive,
        events=events,
        strategy_selector=StrategySelector(),
        progress_evaluator=DeterministicProgressEvaluator(),
        world_monitor=wm,
    )
    policy = ResourcePolicy(
        allowed_scopes={"filesystem:read", "filesystem:write"},
        risk_deny=set(),
        risk_approve={"high"},
        boundaries={FS: RelativePathBoundary()},
    )
    engine = ArionEngine(
        storage=storage,
        registry=registry,
        planner=planner,
        router=DeterministicRouter(planner),
        events=events,
        policy=policy,
        approval_handler=PendingApprovalHandler(),
        goal_manager=gm,
        world_monitor=wm,
        approval_ttl_seconds=ttl,
    )
    return engine, gm, storage


# ---------------------------------------------------------------- observing ---
def cli(db: str, *argv: str) -> dict:
    """Invoke the real CLI exactly as an operator would."""
    cmd = [sys.executable, "-m", "arion.interfaces.cli", "--db", db, *argv]
    proc = subprocess.run(
        cmd, capture_output=True, text=True, cwd=str(REPO), timeout=180
    )
    return {
        "argv": " ".join(argv),
        "exit": proc.returncode,
        "stdout": proc.stdout.strip(),
        "stderr": proc.stderr.strip(),
    }


def snapshot(db: str, label: str) -> dict:
    return {
        "label": label,
        "goals_list": cli(db, "goals", "list"),
        "goals_show": cli(db, "goals", "show", *_first_goal_id(db)),
        "goals_progress": cli(db, "goals", "progress", *_first_goal_id(db)),
        "tasks": cli(db, "tasks"),
        "task_status": cli(db, "status", *_first_task_id(db)),
        "approvals": cli(db, "approvals", "list"),
        "recovery": cli(db, "recovery", "list"),
    }


def _first_goal_id(db: str) -> tuple[str, ...]:
    out = cli(db, "goals", "list")
    line = (out["stdout"] or "").splitlines()
    return (line[0].split()[0],) if line else ("goal_missing",)


def _first_task_id(db: str) -> tuple[str, ...]:
    out = cli(db, "tasks")
    line = (out["stdout"] or "").splitlines()
    return (line[0].split()[0],) if line else ("task_missing",)


def record(name: str, db: str, extra: dict | None = None) -> None:
    entry = snapshot(db, name)
    if extra:
        entry["extra"] = extra
    RESULTS[name] = entry
    print(f"\n===== {name} =====")
    for key in ("goals_list", "goals_show", "goals_progress", "tasks",
                "task_status", "approvals", "recovery"):
        c = entry[key]
        body = (c["stdout"] or c["stderr"]).splitlines()
        print(f"  $ arion {c['argv']}  -> exit {c['exit']}")
        for line in body[:6]:
            print(f"      {line}")
    if extra:
        for k, v in extra.items():
            print(f"  [{k}] {v}")


# ---------------------------------------------------------------- scenarios ---
def s_completed(work: Path) -> None:
    """Operator path exactly as documented in README: one `arion run`."""
    db = str(work / "completed.db")
    run = cli(db, "run", "summarize this repository")
    record("S1_completed_cli_run", db, {"run_output": run["stdout"], "run_exit": run["exit"]})


def s_denied(work: Path) -> None:
    """Policy DENY on a required capability: what does the operator see?"""
    db = str(work / "denied.db")
    repo = work / "repo_denied"
    repo.mkdir(parents=True, exist_ok=True)
    (repo / "README.md").write_text("hello\n")
    engine = _default_engine(db, repo)
    goal = engine.submit_goal("fetch http://example.com and report the status")
    engine.run_goal(goal.id)
    record("S2_capability_denied", db)


def _default_engine(db: str, sandbox: Path):
    sandbox.mkdir(parents=True, exist_ok=True)
    storage = SQLiteStorage(db)
    registry = CapabilityRegistry()
    registry.register(FilesystemReadCapability(sandbox))
    registry.register(HttpGetCapability())
    events = EventLogger(sinks=[storage])
    planner = DeterministicPlanner()
    cognitive = SQLiteCognitiveStore(db)
    wm = WorldStateMonitor(cognitive, sink=events)
    wm.observe("registered_capabilities", sorted(registry.list()), source="system")
    gm = GoalManager(
        storage=storage,
        cognitive_store=cognitive,
        events=events,
        strategy_selector=StrategySelector(),
        progress_evaluator=DeterministicProgressEvaluator(),
        world_monitor=wm,
    )
    policy = ResourcePolicy(
        allowed_scopes={"filesystem:read", "git:read"},
        boundaries={FS: RelativePathBoundary()},
    )
    return ArionEngine(
        storage=storage,
        registry=registry,
        planner=planner,
        router=DeterministicRouter(planner),
        events=events,
        policy=policy,
        goal_manager=gm,
        world_monitor=wm,
    )


def s_awaiting_and_denied(work: Path) -> None:
    db = str(work / "approval.db")
    sb = work / "repo_approval"
    engine, gm, storage = approval_engine(db, sb)
    goal = engine.submit_goal("write notes")
    engine.run_goal(goal.id)
    record("S3_awaiting_approval", db)

    req = engine.approval_store.list_requests()[0]
    denied = cli(db, "approvals", "deny", req.approval_id, "--actor", "user:alice")
    record("S4_approval_denied", db, {"deny_output": denied["stdout"]})


def s_cancel_while_awaiting(work: Path) -> None:
    """Cancellation truthfulness: is a cancelled goal still actionable?"""
    db = str(work / "cancel.db")
    sb = work / "repo_cancel"
    engine, gm, storage = approval_engine(db, sb)
    goal = engine.submit_goal("write notes")
    engine.run_goal(goal.id)
    req = engine.approval_store.list_requests()[0]
    cancel = cli(db, "goals", "cancel", goal.id)
    rec = record("S5a_cancelled_while_awaiting", db, {"cancel_output": cancel["stdout"]})
    # Is the pending approval still present after cancellation?
    # And is it still resolvable -> would it resume a cancelled goal's task?
    approve = cli(db, "approvals", "approve", req.approval_id, "--actor", "user:mallory")
    after = {
        "approve_output": approve["stdout"],
        "approve_exit": approve["exit"],
        "task_row": cli(db, "tasks")["stdout"],
        "goal_row": cli(db, "goals", "list")["stdout"],
        "approvals_after": cli(db, "approvals", "list")["stdout"],
        "file_written": (sb / "notes.txt").exists(),
    }
    RESULTS["S5b_approve_after_cancel"] = after
    print("\n===== S5b_approve_after_cancel =====")
    for k, v in after.items():
        print(f"  [{k}] {v}")
    _ = rec


def s_expired(work: Path) -> None:
    db = str(work / "expired.db")
    sb = work / "repo_expired"
    engine, gm, storage = approval_engine(db, sb, ttl=1.0)
    goal = engine.submit_goal("write notes")
    engine.run_goal(goal.id)
    expired = engine.expire_stale_approvals(now="2099-01-01T00:00:00+00:00")
    record("S6_expired_approval", db, {"expired_ids": expired})
    approve = cli(db, "approvals", "approve",
                  engine.approval_store.list_requests()[0].approval_id, "--actor", "user:alice")
    RESULTS["S6b_approve_expired"] = {
        "approve_output": approve["stdout"], "approve_exit": approve["exit"]
    }
    print(f"\n===== S6b_approve_expired =====\n  [{approve['exit']}] {approve['stdout']}")

    # CONTROL: the CLI's own engine has no TTL -> expiry never happens there.
    db2 = str(work / "expired_control.db")
    engine2, _, _ = approval_engine(db2, work / "repo_expired_control", ttl=None)
    g2 = engine2.submit_goal("write notes")
    engine2.run_goal(g2.id)
    control = engine2.expire_stale_approvals(now="2099-01-01T00:00:00+00:00")
    RESULTS["S6c_cli_engine_ttl"] = {
        "approval_ttl_seconds": engine2.approval_ttl_seconds,
        "expired_ids_with_2099_now": control,
        "approvals_list": cli(db2, "approvals", "list")["stdout"],
    }
    print(f"\n===== S6c_cli_engine_ttl =====\n  ttl={engine2.approval_ttl_seconds} "
          f"expired={control} list={RESULTS['S6c_cli_engine_ttl']['approvals_list']}")


def s_in_doubt_and_recovered(work: Path) -> None:
    db = str(work / "indoubt.db")
    sb = work / "repo_indoubt"
    sb.mkdir(parents=True, exist_ok=True)
    storage = SQLiteStorage(db)
    registry = CapabilityRegistry()
    registry.register(FilesystemReadCapability(sb))
    registry.register(FailingWrite(sb))
    events = EventLogger(sinks=[storage])
    planner = WritePlanner()
    cognitive = SQLiteCognitiveStore(db)
    wm = WorldStateMonitor(cognitive, sink=events)
    wm.observe("registered_capabilities", sorted(registry.list()), source="system")
    gm = GoalManager(
        storage=storage,
        cognitive_store=cognitive,
        events=events,
        strategy_selector=StrategySelector(),
        progress_evaluator=DeterministicProgressEvaluator(),
        world_monitor=wm,
    )
    policy = ResourcePolicy(
        allowed_scopes={"filesystem:read", "filesystem:write"},
        risk_deny=set(),
        risk_approve=set(),  # no approval needed: exercise the mutation path
        boundaries={FS: RelativePathBoundary()},
    )
    engine = ArionEngine(
        storage=storage, registry=registry, planner=planner,
        router=DeterministicRouter(planner), events=events, policy=policy,
        approval_handler=PendingApprovalHandler(), goal_manager=gm,
        world_monitor=wm,
    )
    goal = engine.submit_goal("write notes")
    engine.run_goal(goal.id)
    rec = engine.recovery_store.list_recoveries()[0]
    record("S7_in_doubt", db, {"recovery_id": rec.recovery_id, "recovery_status": rec.status.value})

    ack = cli(db, "recovery", "acknowledge", rec.recovery_id, "--actor", "user:alice")
    record("S8_recovery_acknowledged", db, {"ack_output": ack["stdout"]})
    # After acknowledgement the goal is unblocked: is it now reported truthfully?
    engine2 = engine  # same process/stores
    after = engine2.goal_manager.get_goal(goal.id)
    RESULTS["S8b_goal_after_ack"] = {
        "goal_status": after.status_value,
        "goal_list": cli(db, "goals", "list")["stdout"],
        "progress": cli(db, "goals", "progress", goal.id)["stdout"],
    }
    print(f"\n===== S8b_goal_after_ack =====\n  status={after.status_value}")
    print(f"  {RESULTS['S8b_goal_after_ack']['progress']}")


def main() -> int:
    work = Path(tempfile.mkdtemp(prefix="fresh12-probe-"))
    print(f"work dir: {work}")
    print(f"source: {REPO} @ {_rev()}")
    s_completed(work)
    s_denied(work)
    s_awaiting_and_denied(work)
    s_cancel_while_awaiting(work)
    s_expired(work)
    s_in_doubt_and_recovered(work)

    out = Path(os.environ.get("FRESH12_OUT", Path(tempfile.gettempdir()) / "fresh12-probe.json"))
    out.write_text(json.dumps(RESULTS, indent=2))
    print(f"\nwrote {out}")
    return 0


def _rev() -> str:
    try:
        return subprocess.run(
            ["git", "-C", str(REPO), "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=30,
        ).stdout.strip()
    except Exception:  # pragma: no cover
        return "unknown"


if __name__ == "__main__":
    raise SystemExit(main())
