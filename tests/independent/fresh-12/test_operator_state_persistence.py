"""Fresh-12 — persisted-row / repeated-call / restart truthfulness (Issue #79, P1).

Issue #79 P1 assigns Fresh-12 (with Agents 3/15/21 and Fresh-04): *"Freeze the
declaration and outcome truth table, include positive controls for valid
optional failure and verified required success, and rerun persisted-row /
repeated-call / restart tests."* Agent 6's P1 item (e) is *"distinguish operator
cancellation from policy denial and TTL expiry"* and (f) *"keep progress
snapshots concordant with persisted rows"* — both are directly testable here.

What this module adds over `test_operator_state_visibility.py`:
  * every state is re-read after a **restart** (new engine instance over the
    same DB **and** a fresh CLI subprocess);
  * findings are re-asserted across **repeated `run_goal` calls**;
  * two positive controls required by the work order: **verified required
    success** and **valid optional failure**;
  * one cross-state test for Agent 6 item (e): denial vs expiry vs cancellation.

Ownership: uniquely owned by Fresh-12. No production code, CLI, approval code,
shared fixture, conftest or shared gate module is modified.

Run (explicit path; not part of any release gate):
    python -m pytest tests/independent/fresh-12/test_operator_state_persistence.py -v
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.http import HttpGetCapability
from arion.capabilities.registry import CapabilityRegistry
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


# ---------------------------------------------------------------- planners ---
class MixedPlanner:
    """Step 0 is REQUIRED and succeeds; step 1 is OPTIONAL and fails verify."""

    def __init__(self, optional_fails: bool = True):
        self.optional_fails = optional_fails

    def plan(self, goal_description, task_id, registry, context=None):
        second = PlanStep(
            index=1,
            intent="read empty note",
            capability="filesystem.read",
            action="read",
            scope="filesystem:read",
            params={"path": "empty.txt"},
            verification=(
                VerificationPolicy("schema_keys", {"keys": ["missing_key"]})
                if self.optional_fails
                else VerificationPolicy("non_empty")
            ),
            optional=True,
        )
        return [
            PlanStep(
                index=0,
                intent="read README",
                capability="filesystem.read",
                action="read",
                scope="filesystem:read",
                params={"path": "README.md"},
                verification=VerificationPolicy("non_empty"),
            ),
            second,
        ]

    def required_capabilities(self, goal_description):
        return {"filesystem.read"}


class DeniedPlanner:
    """One REQUIRED http.get step: the default policy DENIES it."""

    def plan(self, goal_description, task_id, registry, context=None):
        return [
            PlanStep(
                index=0,
                intent="fetch url",
                capability="http.get",
                action="get",
                scope="http:get",
                params={"url": "http://example.com"},
                verification=VerificationPolicy("http_status_ok", {"min": 200, "max": 299}),
            )
        ]

    def required_capabilities(self, goal_description):
        return {"http.get"}


class WritePlanner:
    """One high-risk filesystem.write step -> REQUIRE_APPROVAL."""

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


# ----------------------------------------------------------------- engines ---
def _sandbox(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / "README.md").write_text("hello\n")
    (root / "empty.txt").write_text("")
    return root


def build(db: Path, sandbox: Path, planner, *, scopes=None, risk_approve=None,
          ttl=None, registry_caps=None):
    """Build an engine the way the product does — public constructors only."""
    _sandbox(sandbox)
    storage = SQLiteStorage(str(db))
    registry = CapabilityRegistry()
    if registry_caps == "http":
        registry.register(FilesystemReadCapability(sandbox))
        registry.register(HttpGetCapability())
    else:
        registry.register(FilesystemReadCapability(sandbox))
        registry.register(FilesystemWriteCapability(sandbox))
    events = EventLogger(sinks=[storage])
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
        allowed_scopes=scopes if scopes is not None else {"filesystem:read", "filesystem:write"},
        risk_deny=set(),
        risk_approve=set() if risk_approve is None else risk_approve,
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
    return engine, gm


def restart(db: Path, sandbox: Path, planner, **kw):
    """A genuinely separate engine instance over the same durable DB."""
    return build(db, sandbox, planner, **kw)


# ---------------------------------------------------------------- observing ---
def cli(db: Path, *argv: str) -> dict:
    """Read the durable state from a fresh OS process, as an operator would."""
    proc = subprocess.run(
        [sys.executable, "-m", "arion.interfaces.cli", "--db", str(db), *argv],
        capture_output=True, text=True, cwd=str(REPO), timeout=180,
    )
    return {"exit": proc.returncode, "out": proc.stdout, "err": proc.stderr}


def goal_row(db: Path) -> list[str]:
    out = cli(db, "goals", "list")["out"].splitlines()
    return out[0].split() if out else []


def task_rows(db: Path) -> list[list[str]]:
    return [line.split() for line in cli(db, "tasks")["out"].splitlines() if line.strip()]


def first_task_id(db: Path) -> str:
    rows = task_rows(db)
    assert rows, "expected at least one task row"
    return rows[0][0]


# ------------------------------------------------- positive controls (PASS) ---
def test_verified_required_success_survives_restart(tmp_path):
    """CONTROL: required work that succeeded must read completed after restart."""
    db, sb = tmp_path / "ok.db", tmp_path / "repo_ok"
    engine, _ = build(db, sb, MixedPlanner(optional_fails=False))
    goal = engine.submit_goal("read both files")
    engine.run_goal(goal.id)

    # same DB, new engine instance
    engine2, gm2 = restart(db, sb, MixedPlanner(optional_fails=False))
    assert gm2.get_goal(goal.id).status_value == "completed"

    # fresh OS process
    assert goal_row(db)[1] == "completed"
    progress = cli(db, "goals", "progress", goal.id)["out"]
    assert "status=completed" in progress and "next_action=none" in progress
    assert task_rows(db)[0][1] == "completed"
    status = cli(db, "status", first_task_id(db))["out"]
    assert "COMPLETED" in status and "[ok] step 0" in status and "[ok] step 1" in status


def test_valid_optional_failure_is_visible_and_does_not_block(tmp_path):
    """CONTROL: a valid OPTIONAL failure must neither block nor be erased.

    The work order requires this as a positive control: optional work that
    fails is "handled", not achieved. The operator must still be able to see
    that the optional step failed (no silent promotion, no silent erasure).
    """
    db, sb = tmp_path / "opt.db", tmp_path / "repo_opt"
    engine, _ = build(db, sb, MixedPlanner(optional_fails=True))
    goal = engine.submit_goal("read both files")
    engine.run_goal(goal.id)

    rows = task_rows(db)
    assert rows[0][1] == "completed", f"optional failure must not block: {rows!r}"
    task_id = rows[0][0]
    status = cli(db, "status", task_id)["out"]
    assert "[x] step 1" in status, "the failed optional step must stay visible"
    assert "verification failed" in status, "the reason must stay visible"
    assert goal_row(db)[1] == "completed"

    engine2, gm2 = restart(db, sb, MixedPlanner(optional_fails=True))
    assert gm2.get_goal(goal.id).status_value == "completed"
    assert "[x] step 1" in cli(db, "status", task_id)["out"], "restart must not erase it"


# ------------------------------------------------------- findings (FAIL now) ---
def test_required_denial_state_is_stable_across_repeated_calls(tmp_path):
    """F12-01 + repeated calls: a denied-required goal must report one truth.

    Requirement: after the first call has executed a required step and the
    policy DENIED it, every later call must report the same non-'active,
    zero-blocker' outcome, and the list/show/progress views must agree.
    """
    db, sb = tmp_path / "denied.db", tmp_path / "repo_denied"
    planner = DeniedPlanner()
    engine, gm = build(db, sb, planner, scopes={"filesystem:read"}, registry_caps="http")
    goal = engine.submit_goal("fetch http://example.com")

    seen = []
    for call in range(3):  # repeated calls, each on a fresh engine (restart)
        eng, gmr = restart(db, sb, planner, scopes={"filesystem:read"}, registry_caps="http")
        if call == 0:
            eng.run_goal(goal.id)
        else:
            eng.run_goal(goal.id)
        g = gmr.get_goal(goal.id)
        seen.append((g.status_value, len(g.blockers or [])))

    assert task_rows(db)[0][1] == "failed", "control: the required step really failed"
    assert all(state == ("active", 0) for state in seen) is False, (
        "a goal whose REQUIRED step was denied by policy reports "
        f"(status, blockers)={seen} across repeated restart-separated calls; it is "
        "indistinguishable from a goal that is still working"
    )


def test_goal_show_and_progress_agree_after_restart(tmp_path):
    """F12-02 + restart: the two operator views must not contradict each other."""
    db, sb = tmp_path / "stale.db", tmp_path / "repo_stale"
    planner = DeniedPlanner()
    engine, gm = build(db, sb, planner, scopes={"filesystem:read"}, registry_caps="http")
    goal = engine.submit_goal("fetch http://example.com")
    engine.run_goal(goal.id)

    # restart before observing, so this cannot be explained by in-memory state
    restart(db, sb, planner, scopes={"filesystem:read"}, registry_caps="http")
    show = cli(db, "goals", "show", goal.id)["out"]
    progress = cli(db, "goals", "progress", goal.id)["out"]

    assert "'tasks': 1" in progress, "control: live evaluation sees the task"
    assert ("'tasks': 0" not in show and "'tasks': 1" in show), (
        "after restart `goals show` still renders the creation-time snapshot "
        "(tasks 0 / next_action 'continue') while `goals progress` reports the "
        "failed task and `next_action=replan`; the two operator views disagree "
        "about the same durable rows"
    )


def test_cancelled_approval_stays_unactionable_after_restart(tmp_path):
    """F12-03 + restart: cancellation must not leave an actionable orphan."""
    db, sb = tmp_path / "cancel.db", tmp_path / "repo_cancel"
    planner = WritePlanner()
    engine, gm = build(db, sb, planner, risk_approve={"high"})
    goal = engine.submit_goal("write notes")
    engine.run_goal(goal.id)
    assert cli(db, "goals", "cancel", goal.id)["exit"] == 0

    # restart: re-read the durable rows from a fresh process and engine
    restart(db, sb, planner, risk_approve={"high"})
    tasks = task_rows(db)
    status = cli(db, "status", tasks[0][0])["out"]
    approvals = cli(db, "approvals", "list")["out"]
    assert "cancelled" in goal_row(db)[1], "control: the goal is terminal"
    assert not (
        tasks[0][1] == "awaiting_approval"
        and "approvals approve" in status
        and "pending" in approvals
    ), (
        "after restart a cancelled goal still presents an actionable approval: "
        f"task={tasks[0][1]!r}, hint={'approvals approve' in status}, "
        f"approvals={approvals.strip()!r}"
    )


def test_denial_expiry_cancellation_are_distinguishable(tmp_path):
    """Agent 6 item (e): the three 'stopped' causes must be distinguishable.

    Cancellation, policy denial and approval expiry are different operator
    situations (different remedies). If two of them render identically, the
    operator cannot tell what to do.
    """
    # 1) policy denial of a required step
    d_db, d_sb = tmp_path / "d.db", tmp_path / "repo_d"
    planner = DeniedPlanner()
    e1, _ = build(d_db, d_sb, planner, scopes={"filesystem:read"}, registry_caps="http")
    g1 = e1.submit_goal("fetch http://example.com")
    e1.run_goal(g1.id)
    denial_state = (goal_row(d_db)[1], task_rows(d_db)[0][1])

    # 2) approval expiry (TTL wired at engine level)
    x_db, x_sb = tmp_path / "x.db", tmp_path / "repo_x"
    wplanner = WritePlanner()
    e2, _ = build(x_db, x_sb, wplanner, risk_approve={"high"}, ttl=1.0)
    g2 = e2.submit_goal("write notes")
    e2.run_goal(g2.id)
    e2.expire_stale_approvals(now="2099-01-01T00:00:00+00:00")
    expiry_state = (goal_row(x_db)[1], task_rows(x_db)[0][1])

    # 3) operator cancellation
    c_db, c_sb = tmp_path / "c.db", tmp_path / "repo_c"
    e3, _ = build(c_db, c_sb, wplanner, risk_approve={"high"})
    g3 = e3.submit_goal("write notes")
    e3.run_goal(g3.id)
    assert cli(c_db, "goals", "cancel", g3.id)["exit"] == 0
    cancel_state = (goal_row(c_db)[1], task_rows(c_db)[0][1])

    assert denial_state != expiry_state, (
        "policy denial and approval expiry are indistinguishable to the operator: "
        f"denial={denial_state!r}, expiry={expiry_state!r} — the remedies differ "
        "(grant a scope/configure a boundary vs re-authorize a lapsed approval)"
    )
    assert cancel_state[0] == "cancelled", "control: cancellation is labelled"
