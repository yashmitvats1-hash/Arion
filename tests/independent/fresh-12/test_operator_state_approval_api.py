"""Fresh-12 — authenticated approval API as an operator surface (Issue #78, Round 5).

The §7 limitation of my Round 4 report said the authenticated approval API was
untested. Issue #78 assigns Fresh-12 "operator-state and approval-lifecycle
tests with Agents 16/19", so this module closes that gap: it asks whether the
*API* surface tells an operator the same truth as the CLI, and whether the
approval-lifecycle defects F12-03/F12-04 are CLI-only or systemic.

Ownership: uniquely owned by Fresh-12. No production code, CLI, approval code,
shared fixture, conftest or shared gate module is modified. The server is built
in-process from the product's own handler class, bound to an ephemeral loopback
port, and driven over HTTP exactly as a UI client would.

Run (explicit path; not part of any release gate):
    python -m pytest tests/independent/fresh-12/test_operator_state_approval_api.py -v
"""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.registry import CapabilityRegistry
from arion.capabilities.write import FilesystemWriteCapability
from arion.cognition.goals import GoalManager
from arion.cognition.progress import DeterministicProgressEvaluator
from arion.cognition.store import SQLiteCognitiveStore
from arion.cognition.strategy import StrategySelector
from arion.cognition.world_state import WorldStateMonitor
from arion.intelligence.router import DeterministicRouter
from arion.interfaces.approval_api import ApprovalAPIHandler
from arion.observability.events import EventLogger
from arion.orchestration.authz import (
    Actor,
    PendingApprovalHandler,
    RelativePathBoundary,
    ResourcePolicy,
)
from arion.orchestration.engine import ArionEngine
from arion.state.models import PlanStep, VerificationPolicy
from arion.state.store import SQLiteStorage

FS = "filesystem:path"
TOKEN = "test-token-fresh12"


class WritePlanner:
    """One high-risk filesystem.write step (risk 'high' -> REQUIRE_APPROVAL)."""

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


def _engine(db: Path, sandbox: Path):
    sandbox.mkdir(parents=True, exist_ok=True)
    storage = SQLiteStorage(str(db))
    registry = CapabilityRegistry()
    registry.register(FilesystemReadCapability(sandbox))
    registry.register(FilesystemWriteCapability(sandbox))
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
    )
    return engine, gm


class ApiClient:
    """Minimal operator-style HTTP client for the approval API."""

    def __init__(self, port: int):
        self.base = f"http://127.0.0.1:{port}"

    def request(self, method: str, path: str, body: dict | None = None,
                token: str | None = TOKEN) -> tuple[int, dict]:
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(self.base + path, data=data, method=method)
        if token is not None:
            req.add_header("Authorization", f"Bearer {token}")
        if data is not None:
            req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                return resp.status, json.loads(resp.read().decode() or "{}")
        except urllib.error.HTTPError as exc:
            payload = exc.read().decode()
            try:
                parsed = json.loads(payload or "{}")
            except json.JSONDecodeError:
                parsed = {"raw": payload}
            return exc.code, parsed


@pytest.fixture()
def api(tmp_path):
    """Start the real API handler on an ephemeral port; tear it down fully."""
    engine, gm = _engine(tmp_path / "api.db", tmp_path / "repo")

    class Handler(ApprovalAPIHandler):
        pass

    Handler.engine = engine  # type: ignore[assignment]
    Handler.tokens = {TOKEN: Actor.user("alice")}  # type: ignore[assignment]
    Handler.registry = None  # type: ignore[assignment]
    Handler._derived_registry = None  # type: ignore[attr-defined]

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    client = ApiClient(server.server_address[1])
    try:
        yield engine, gm, client
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=10)


# ------------------------------------------------- positive controls (PASS) ---
def test_api_pending_approval_is_discoverable(api):
    """CONTROL: the API exposes a live approval with task/goal correlation."""
    engine, _, client = api
    goal = engine.submit_goal("write notes")
    engine.run_goal(goal.id)

    status, payload = client.request("GET", "/api/v1/approvals")
    assert status == 200, payload
    rows = payload["approvals"]
    assert len(rows) == 1
    row = rows[0]
    assert row["status"] == "pending"
    assert row["goal_id"] == goal.id
    assert row["task_id"]
    assert row["resource"] == "notes.txt"

    # unauthenticated callers are refused (control: the surface is not open)
    assert client.request("GET", "/api/v1/approvals", token=None)[0] == 401


def test_api_show_carries_decision_actor_that_cli_list_omits(api):
    """CONTROL (differential): the API returns fields the CLI list drops.

    Establishes that F12-04's CLI gap is a *rendering* choice, not missing
    data: `to_dict()` already carries decision_actor/decided_at/expired_at.
    """
    engine, _, client = api
    goal = engine.submit_goal("write notes")
    engine.run_goal(goal.id)
    req_id = engine.approval_store.list_requests()[0].approval_id

    status, payload = client.request("POST", f"/api/v1/approvals/{req_id}/resolve",
                                     {"outcome": "denied"})
    assert status == 200, payload
    assert payload["status"] == "denied"
    assert payload["decision_actor"] == "user:alice"

    status, shown = client.request("GET", f"/api/v1/approvals/{req_id}")
    assert status == 200
    assert "decision_actor" in shown and "decided_at" in shown


# ------------------------------------------------------- findings (FAIL now) ---
def test_api_does_not_present_orphaned_pending_approval(api):
    """F12-03 at the API surface: a cancelled goal's approval must not read OK.

    A UI built on this endpoint sees `pending` and will offer approve/deny;
    every such action then fails. The API payload carries no terminal-goal
    marker, so the client cannot detect the orphan from this response.
    """
    engine, gm, client = api
    goal = engine.submit_goal("write notes")
    engine.run_goal(goal.id)
    cancel = gm.cancel(goal.id)
    assert cancel.status_value == "cancelled", "control: goal really is terminal"

    status, payload = client.request("GET", "/api/v1/approvals")
    assert status == 200
    rows = [r for r in payload["approvals"] if r["goal_id"] == goal.id]
    assert rows, "control: the approval row is still present"
    orphan = rows[0]

    live_goal_status = gm.get_goal(goal.id).status_value
    assert not (orphan["status"] == "pending" and live_goal_status == "cancelled"), (
        "the API reports a `pending` approval for a CANCELLED goal with no "
        "terminal-goal marker in the payload; an operator UI must either be "
        "told the row is orphaned or not offered the row at all. "
        f"row={ {k: orphan[k] for k in ('approval_id','status','goal_id','task_id')} }"
    )


def test_api_rejected_resolution_does_not_mutate_the_record(api):
    """F12-04 at the API surface: a 4xx must not change durable approval state.

    Observed: POST resolve on a cancelled goal's approval returns 400 with
    'cannot revive a terminal goal' AND flips the row to `denied`
    (decision_actor=system:terminal_goal). A failed request that still mutates
    state is the worst case for a UI client: it will show an error and then
    render a row that changed anyway.
    """
    engine, gm, client = api
    goal = engine.submit_goal("write notes")
    engine.run_goal(goal.id)
    req_id = engine.approval_store.list_requests()[0].approval_id
    gm.cancel(goal.id)

    status, payload = client.request("POST", f"/api/v1/approvals/{req_id}/resolve",
                                     {"outcome": "approved"})
    assert status == 400, f"control: the resolve really is refused ({status})"

    after = engine.approval_store.get_request(req_id)
    assert after.status.value == "pending", (
        "a rejected resolution (HTTP 400, 'cannot revive a terminal goal') "
        f"nonetheless mutated the row to {after.status.value!r} "
        f"(decision_actor={after.decision_actor!r}); the response body does not "
        "say the row was closed, so a client sees failure plus silent state change"
    )
