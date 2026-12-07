"""Fresh-12 — operator-state and approval-lifecycle visibility tests.

Issue #77 §4 (Fresh-12): "Review the operator-visible representation and
lifecycle of completed, failed, blocked, denied, awaiting-approval, cancelled,
expired, in-doubt and recovered operations. Determine whether each state is
distinguishable in status/events/approvals output and whether cancellation/
expiry is truthful and safe."

Ownership: uniquely owned by Fresh-12. No production code, CLI, approval code,
shared fixture, conftest or shared gate module is modified. Engines are built
from the product's own public constructors; the CLI is driven as a SUBPROCESS
so every assertion is about what an operator actually sees.

Reading the results
-------------------
Tests prefixed ``test_`` assert the OPERATOR-VISIBILITY REQUIREMENT. A failure
on a given SHA is a finding about that SHA, not a regression introduced here.
Positive controls (completed / awaiting-approval / no-revival) are included so
an inert suite cannot look green.

Run (explicit path; these are NOT part of any release gate):
    python -m pytest tests/independent/fresh-12/test_operator_state_visibility.py -v
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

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
REPO = Path(__file__).resolve().parents[3]


# ----------------------------------------------------------------- helpers ---
def cli(db: Path, *argv: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    """Invoke the real CLI exactly as an operator would."""
    return subprocess.run(
        [sys.executable, "-m", "arion.interfaces.cli", "--db", str(db), *argv],
        capture_output=True,
        text=True,
        cwd=str(cwd or REPO),
        timeout=180,
    )


def goal_rows(db: Path) -> list[list[str]]:
    out = cli(db, "goals", "list")
    return [line.split() for line in out.stdout.splitlines() if line.strip()]


def only_goal(db: Path) -> list[str]:
    rows = goal_rows(db)
    assert len(rows) == 1, f"expected exactly one goal, got {rows!r}"
    return rows[0]


def task_rows(db: Path) -> list[list[str]]:
    out = cli(db, "tasks")
    return [line.split() for line in out.stdout.splitlines() if line.strip()]


class WritePlanner:
    """One high-risk filesystem.write step (risk 'high' -> policy decides)."""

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
    """Mutation applied, then failure: an in-doubt (unconfirmed) effect."""

    def execute(self, action, params):
        super().execute(action, dict(params))
        raise CapabilityError("fsync failed after write")


def _engine(db: Path, sandbox: Path, *, risk_deny=None, risk_approve=None, ttl=None,
            write_cap=None):
    sandbox.mkdir(parents=True, exist_ok=True)
    if db.exists():  # keep each test's DB isolated; never share state
        db.unlink()
    storage = SQLiteStorage(str(db))
    registry = CapabilityRegistry()
    registry.register(FilesystemReadCapability(sandbox))
    registry.register(write_cap or FilesystemWriteCapability(sandbox))
    events = EventLogger(sinks=[storage])
    planner = WritePlanner()
    cognitive = SQLiteCognitiveStore(str(db))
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
        risk_deny=set() if risk_deny is None else risk_deny,
        risk_approve={"high"} if risk_approve is None else risk_approve,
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


def _denied_engine(db: Path, sandbox: Path):
    """Default-policy engine: http.get is DENIED (no url boundary)."""
    sandbox.mkdir(parents=True, exist_ok=True)
    storage = SQLiteStorage(str(db))
    registry = CapabilityRegistry()
    registry.register(FilesystemReadCapability(sandbox))
    registry.register(HttpGetCapability())
    events = EventLogger(sinks=[storage])
    planner = DeterministicPlanner()
    cognitive = SQLiteCognitiveStore(str(db))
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
        allowed_scopes={"filesystem:read"},
        boundaries={FS: RelativePathBoundary()},
    )
    engine = ArionEngine(
        storage=storage,
        registry=registry,
        planner=planner,
        router=DeterministicRouter(planner),
        events=events,
        policy=policy,
        goal_manager=gm,
        world_monitor=wm,
    )
    return engine, gm, storage


# ------------------------------------------------- positive controls (PASS) ---
def test_completed_goal_is_reported_consistently(tmp_path):
    """CONTROL: a genuinely completed goal must read completed everywhere."""
    README = tmp_path / "README.md"
    README.write_text("hello\n")
    db = tmp_path / "completed.db"
    run = cli(db, "run", "summarize this repository", cwd=tmp_path)
    assert run.returncode == 0, run.stderr

    assert only_goal(db)[1] == "completed"
    progress = cli(db, "goals", "progress", only_goal(db)[0]).stdout
    assert "status=completed" in progress
    assert "next_action=none" in progress
    assert task_rows(db)[0][1] == "completed"


def test_awaiting_approval_is_distinguishable(tmp_path):
    """CONTROL: an approval pause is visible and actionable at every surface."""
    engine, _, _ = _engine(tmp_path / "a.db", tmp_path / "repo")
    goal = engine.submit_goal("write notes")
    engine.run_goal(goal.id)

    row = only_goal(tmp_path / "a.db")
    assert row[1] == "blocked", f"goal row: {row!r}"
    show = cli(tmp_path / "a.db", "goals", "show", goal.id).stdout
    assert "approval_pending" in show
    progress = cli(tmp_path / "a.db", "goals", "progress", goal.id).stdout
    assert "next_action=await_approval" in progress
    assert task_rows(tmp_path / "a.db")[0][1] == "awaiting_approval"

    status = cli(tmp_path / "a.db", "status", task_rows(tmp_path / "a.db")[0][0]).stdout
    assert "AWAITING_APPROVAL" in status
    assert "approvals approve" in status

    listed = cli(tmp_path / "a.db", "approvals", "list").stdout
    assert "pending" in listed and goal.id in listed


def test_cancelled_goal_cannot_be_revived_by_a_later_approval(tmp_path):
    """CONTROL (safety): approval after cancellation must not execute anything."""
    db = tmp_path / "cancel_safe.db"
    engine, gm, _ = _engine(db, tmp_path / "repo_safe")
    goal = engine.submit_goal("write notes")
    engine.run_goal(goal.id)
    req = engine.approval_store.list_requests()[0]

    cancel = cli(db, "goals", "cancel", goal.id)
    assert cancel.returncode == 0, cancel.stderr

    approve = cli(db, "approvals", "approve", req.approval_id, "--actor", "user:mallory")
    assert approve.returncode != 0, "approval after cancellation must be refused"
    assert not (tmp_path / "repo_safe" / "notes.txt").exists(), "write must not happen"
    assert only_goal(db)[1] == "cancelled", "goal must stay terminal"


# ------------------------------------------------------- findings (FAIL now) ---
def test_denied_goal_is_not_reported_active(tmp_path):
    """A policy-DENIED required step needs operator action; 'active' hides it.

    Observed on main: goal `active`, blockers 0, and no CLI filter can find it.
    """
    db = tmp_path / "denied.db"
    engine, _, _ = _denied_engine(db, tmp_path / "repo_denied")
    goal = engine.submit_goal("fetch http://example.com and report the status")
    engine.run_goal(goal.id)

    row = only_goal(db)
    show = cli(db, "goals", "show", goal.id).stdout
    assert task_rows(db)[0][1] == "failed", "control: the step really was denied"
    assert not (row[1] == "active" and "blockers: 0" in show), (
        "a goal whose only task was DENIED by policy reports status=active with "
        f"zero blockers; operator cannot tell it needs authorization. row={row!r}"
    )


def test_goal_show_progress_matches_live_progress(tmp_path):
    """`goals show` prints a STALE snapshot; `goals progress` recomputes live.

    Observed on main: show says next_action=continue / tasks 0 while progress
    says next_action=replan / tasks 1 / failed 1 — same goal, same second.
    """
    db = tmp_path / "stale.db"
    engine, _, _ = _denied_engine(db, tmp_path / "repo_stale")
    goal = engine.submit_goal("fetch http://example.com and report the status")
    engine.run_goal(goal.id)

    show = cli(db, "goals", "show", goal.id).stdout
    live = cli(db, "goals", "progress", goal.id).stdout
    assert "'tasks': 1" in live, "control: live evaluation sees the task"
    assert "'tasks': 0" not in show, (
        "`goals show` renders the persisted progress snapshot (tasks: 0, "
        "next_action: continue) while a task exists and has failed; the shown "
        "evidence contradicts `arion goals progress` for the same goal"
    )


def test_cancelled_goal_exposes_no_actionable_approval(tmp_path):
    """Cancelling a goal must not leave an approval the CLI tells you to approve.

    Observed on main: goal cancelled, but the task stays `awaiting_approval`,
    the approval stays `pending`, and `arion status` still prints the approve
    instruction — a command that then fails.
    """
    db = tmp_path / "cancel.db"
    engine, _, _ = _engine(db, tmp_path / "repo_cancel")
    goal = engine.submit_goal("write notes")
    engine.run_goal(goal.id)
    assert cli(db, "goals", "cancel", goal.id).returncode == 0

    tasks = task_rows(db)
    status = cli(db, "status", tasks[0][0]).stdout
    approvals = cli(db, "approvals", "list").stdout
    assert not (
        tasks[0][1] == "awaiting_approval"
        and "approvals approve" in status
        and "pending" in approvals
    ), (
        "after `goals cancel`, the task still reads AWAITING_APPROVAL with an "
        "'approvals approve' instruction while the approval is still pending; "
        "that instruction always fails ('cannot revive a terminal goal')"
    )


def test_terminal_goal_closure_is_distinguishable_from_operator_denial(tmp_path):
    """An approval auto-closed by the system must not read as an operator denial.

    Observed on main: `approvals list` prints `denied` with no actor/reason, so
    a system closure (decision_actor=system:terminal_goal) is indistinguishable
    from a human denying the request.
    """
    db = tmp_path / "auto_close.db"
    engine, _, _ = _engine(db, tmp_path / "repo_auto")
    goal = engine.submit_goal("write notes")
    engine.run_goal(goal.id)
    req = engine.approval_store.list_requests()[0]
    cli(db, "goals", "cancel", goal.id)
    cli(db, "approvals", "approve", req.approval_id, "--actor", "user:mallory")

    listed = cli(db, "approvals", "list").stdout
    detail = cli(db, "approvals", "show", req.approval_id).stdout
    assert "denied" in listed, "control: the row really did become 'denied'"
    assert "system:terminal_goal" in detail, "control: the detail view records the actor"
    assert "system:" in listed or "closed" in listed.lower(), (
        "`approvals list` prints a bare 'denied' for an approval the SYSTEM "
        "auto-closed (decided_by=system:terminal_goal, visible only via "
        "`approvals show`); an operator auditing the queue cannot tell a system "
        f"closure from their own denial. list={listed!r}"
    )


def test_cli_engine_can_expire_stale_approvals(tmp_path):
    """The shipped composition root must be able to expire a stale approval.

    Observed on main: build_engine() never passes approval_ttl_seconds, so
    expire_stale_approvals() returns [] even for now=2099 and `approvals list
    --status expired` is permanently empty in normal CLI use.
    """
    from arion.bootstrap import build_engine

    db = tmp_path / "cli_ttl.db"
    sandbox = tmp_path / "repo_ttl"
    sandbox.mkdir()
    engine = build_engine(db_path=str(db), sandbox_root=str(sandbox))
    assert engine.approval_store is not None
    assert getattr(engine, "approval_ttl_seconds", None) is not None, (
        "the default engine has approval_ttl_seconds=None: ADR-019 expiry is "
        "reachable only from demos/tests, never from the CLI an operator uses"
    )


def test_task_list_distinguishes_failure_modes(tmp_path):
    """`arion tasks` must let an operator tell WHY work stopped.

    Observed on main: policy denial, approval denial, expiry and an in-doubt
    mutation all render exactly `failed` in the list.
    """
    db_denied = tmp_path / "t_denied.db"
    e1, _, _ = _denied_engine(db_denied, tmp_path / "r1")
    g1 = e1.submit_goal("fetch http://example.com and report the status")
    e1.run_goal(g1.id)

    db_indoubt = tmp_path / "t_indoubt.db"
    r2 = tmp_path / "r2"
    r2.mkdir(parents=True, exist_ok=True)
    e2, _, _ = _engine(db_indoubt, r2, risk_approve=set(),
                       write_cap=FailingWrite(r2))
    g2 = e2.submit_goal("write notes")
    e2.run_goal(g2.id)

    denied_line = cli(db_denied, "tasks").stdout.strip()
    indoubt_line = cli(db_indoubt, "tasks").stdout.strip()
    assert "failed" in denied_line and "failed" in indoubt_line, "control: both failed"
    assert denied_line.split()[1] != indoubt_line.split()[1] or "RECOVERY" in denied_line.upper(), (
        "a policy-denied task and an in-doubt mutation task are indistinguishable "
        f"in `arion tasks` ({denied_line!r} vs {indoubt_line!r}): only the shared "
        "`failed` token is visible"
    )


def test_in_doubt_recovery_is_visible_to_the_operator(tmp_path):
    """An unconfirmed mutation must be discoverable from the goal view (control).

    This one is expected to PASS on main: the recovery gate is the best-behaved
    state (typed blocker + recovery row). It anchors the comparison used above.
    """
    db = tmp_path / "indoubt.db"
    sb = tmp_path / "repo_indoubt"
    sb.mkdir(parents=True, exist_ok=True)
    engine, _, _ = _engine(db, sb, risk_approve=set(), write_cap=FailingWrite(sb))
    goal = engine.submit_goal("write notes")
    engine.run_goal(goal.id)

    row = only_goal(db)
    show = cli(db, "goals", "show", goal.id).stdout
    rec = cli(db, "recovery", "list").stdout
    assert row[1] == "blocked", f"in-doubt goal row: {row!r}"
    assert "recovery_required" in show
    assert "required" in rec
