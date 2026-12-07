"""Round 6 P0-2 — no URL credential material in non-execution sinks.

Defect family (Issue #79, reproduced independently by Agent 18 A18-R5-01/02,
Agent 22 A22R5-09/10 and Fresh-03 s07..s10 on frozen 5c505a4):

    a URL reaches an error pathway and its query name/value, fragment or
    userinfo is persisted verbatim in a non-execution sink (step error, task
    error, event log, scheduler record, audit row, episode, reflection,
    approval, recovery row, goal blocker).

The fix must live at BOTH boundaries:

* the capability boundary (``HttpGetCapability``), because a refusal message
  is an exception that may be printed by a caller before the engine sees it;
* the engine/observability trust boundary (``sanitize_error_text``), because
  arbitrary wrapped exceptions (``OSError``, re-raised ``CapabilityError`` by
  a transport, ``urllib`` text) can embed a URL that no capability code built.

Redaction is structural (ADR-037 ``present_resource``), never a
sensitive-keyword regex: ``receipt`` or any other arbitrary query name must
disappear exactly like ``token`` would.

Every negative case has a positive control that must keep working: a valid
HTTP 200 completes, keeps the exact request URL in the execution record, and
still tells the operator which origin/path was refused.
"""

from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path

import pytest

import arion
from arion.bootstrap import build_engine
from arion.capabilities.http import (
    FakeTransport,
    HttpGetCapability,
    HttpResponse,
    UrlBoundary,
)
from arion.intelligence.router import DeterministicRouter
from arion.observability.error_boundary import sanitize_error_text
from arion.orchestration.authz import PendingApprovalHandler, ResourcePolicy
from arion.state.models import GoalStatus, PlanStep, TaskStatus, VerificationPolicy

ALLOWED = "https://allowed.example"

#: Non-execution sinks are scanned exhaustively; only the operator-supplied
#: execution identifier (``step.params["url"]`` and the goal description) may
#: carry the exact URL, and never inside an ``error``/``reason`` field.
_EXACT_ALLOWED_TABLES = ("tasks", "checkpoints", "goal_plans", "sqlite_sequence")


def _fixed_plan(steps):
    class _Planner:
        last_source = "deterministic"
        last_transformation = None

        def plan(self, goal_description, task_id, registry, context=None):
            import copy

            return copy.deepcopy([s() if callable(s) else s for s in steps])

        def required_capabilities(self, goal_description):
            return {s.capability for s in steps}

    return _Planner()


def _run_http_scenario(
    tmp_path: Path,
    url: str,
    routes: dict,
    *,
    policy_origins=(ALLOWED,),
    capability_origins=(ALLOWED,),
    transport=None,
    verification=None,
):
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir(parents=True, exist_ok=True)
    jsonl = tmp_path / "audit.jsonl"
    step = PlanStep(
        index=0,
        intent="fetch url",
        capability="http.get",
        action="get",
        scope="http:get",
        params={"url": url},
        verification=verification
        or VerificationPolicy("http_status_ok", {"min": 200, "max": 299}),
    )
    planner = _fixed_plan([step])
    policy = ResourcePolicy(
        allowed_scopes={"filesystem:read", "http:get"},
        boundaries={"url": UrlBoundary(set(policy_origins))},
        risk_deny={"high"},
        risk_approve={"medium"},
    )
    engine = build_engine(
        db_path=tmp_path / "state.db",
        sandbox_root=sandbox,
        jsonl_log=jsonl,
        planner=planner,
        router=DeterministicRouter(planner),
        policy=policy,
        approval_handler=PendingApprovalHandler(),
    )
    active = transport if transport is not None else FakeTransport(routes)
    engine.registry.register(
        HttpGetCapability(transport=active, allowed_origins=set(capability_origins))
    )
    try:
        goal = engine.submit_goal("round 6 http credential hygiene")
        final = engine.run_goal(goal.id)
        tasks = engine.goal_manager.task_history(goal.id)
    finally:
        engine.close()
    return final, tasks, active, tmp_path / "state.db", jsonl


def _table_columns(conn, table):
    return [r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()]


def _scan_text_columns(db: Path, jsonl: Path, tokens) -> list[str]:
    """Every text column of every table + the JSONL event log."""
    leaks: list[str] = []
    if jsonl.exists():
        lines = [
            line
            for line in jsonl.read_text(encoding="utf-8").splitlines()
            if line.strip() and any(tok in line for tok in tokens)
        ]
        if lines:
            kinds = sorted(
                {
                    json.loads(line).get("kind", "?")
                    for line in lines
                    if line.strip()
                }
            )
            leaks.append(f"jsonl{kinds}")
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        tables = [
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        ]
        for table in tables:
            if table in _EXACT_ALLOWED_TABLES:
                continue
            for col in _table_columns(conn, table):
                where = " OR ".join(f"CAST({col} AS TEXT) LIKE ?" for _ in tokens)
                try:
                    rows = conn.execute(
                        f"SELECT COUNT(*) FROM {table} WHERE {where}",
                        tuple(f"%{t}%" for t in tokens),
                    ).fetchone()[0]
                except sqlite3.OperationalError:
                    continue
                if rows:
                    leaks.append(f"{table}.{col}({rows})")
        # Snapshot tables: the exact URL may live in params, NEVER in an
        # error/reason/detail field.
        for table, col in (
            ("tasks", "snapshot"),
            ("checkpoints", "snapshot"),
            ("goal_plans", "plan_summary"),
        ):
            if table not in tables:
                continue
            for (blob,) in conn.execute(f"SELECT {col} FROM {table}").fetchall():
                if not blob:
                    continue
                parsed = json.loads(blob)
                entries = parsed if isinstance(parsed, list) else [parsed]
                for entry in entries:
                    if not isinstance(entry, dict):
                        continue
                    errorish = {
                        "task_error": entry.get("error"),
                        "blockers": entry.get("blockers"),
                        "steps": [
                            {
                                "error": st.get("error"),
                                "skipped_reason": st.get("skipped_reason"),
                                "outcome": st.get("outcome"),
                            }
                            for st in (entry.get("steps") or [])
                            if isinstance(st, dict)
                        ],
                    }
                    blob_text = json.dumps(errorish, default=str)
                    for tok in tokens:
                        if tok in blob_text:
                            leaks.append(f"{table}.{col}.error_fields")
                            break
    finally:
        conn.close()
    return sorted(set(leaks))


# --------------------------------------------------------------------------- #
# Negative cases: every refusal pathway must scrub
# --------------------------------------------------------------------------- #


def test_redirect_escape_scrubs_arbitrary_query_and_fragment(tmp_path):
    """Capability containment escape (off-allowlist hop) — never fetched."""
    target = "https://evil.example/collect?receipt=F06_QSECRET#F06_FRAGMENT"
    routes = {f"{ALLOWED}/start": HttpResponse(302, {"location": target}, "")}
    final, tasks, transport, db, jsonl = _run_http_scenario(
        tmp_path, f"{ALLOWED}/start", routes
    )
    assert set(transport.calls) == {f"{ALLOWED}/start"}
    assert final.status != GoalStatus.COMPLETED
    assert tasks and all(t.status == TaskStatus.FAILED for t in tasks)
    # The operator still learns WHICH origin/path was refused.
    assert "redirect escaped allowed origin" in (tasks[-1].error or "")
    assert "evil.example" in (tasks[-1].error or "")
    leaks = _scan_text_columns(db, jsonl, ("receipt", "F06_QSECRET", "F06_FRAGMENT"))
    assert not leaks, f"redirect-escape target persisted: {leaks}"


def test_policy_boundary_redirect_scrubs_target_query(tmp_path):
    """F08 policy url-boundary rejection of an allowlisted-origin hop."""
    target = "https://cdn.example/asset?freshkey=F06_POLICY_SECRET#F06P_FRAGMENT"
    routes = {f"{ALLOWED}/start": HttpResponse(302, {"location": target}, "")}
    final, tasks, transport, db, jsonl = _run_http_scenario(
        tmp_path,
        f"{ALLOWED}/start",
        routes,
        policy_origins=(ALLOWED,),
        capability_origins=(ALLOWED, "https://cdn.example"),
    )
    assert set(transport.calls) == {f"{ALLOWED}/start"}
    assert final.status != GoalStatus.COMPLETED
    assert "policy url boundary" in (tasks[-1].error or "")
    leaks = _scan_text_columns(
        db, jsonl, ("freshkey", "F06_POLICY_SECRET", "F06P_FRAGMENT")
    )
    assert not leaks, f"policy-boundary target persisted: {leaks}"


def test_redirect_loop_scrubs_initial_query_and_fragment(tmp_path):
    initial = f"{ALLOWED}/loop?receipt=F06_LOOP_SECRET#F06L_FRAGMENT"
    loop = f"{ALLOWED}/loop"
    routes = {
        initial: HttpResponse(302, {"location": "/loop"}, ""),
        loop: HttpResponse(302, {"location": "/loop"}, ""),
    }
    final, tasks, transport, db, jsonl = _run_http_scenario(tmp_path, initial, routes)
    assert transport.calls[0] == initial
    assert len(transport.calls) >= 2
    assert final.status != GoalStatus.COMPLETED
    assert "too many redirects" in (tasks[-1].error or "")
    # Execution record retains the operator's exact request identifier.
    assert tasks[-1].steps[0].params["url"] == initial
    leaks = _scan_text_columns(
        db, jsonl, ("receipt", "F06_LOOP_SECRET", "F06L_FRAGMENT")
    )
    assert not leaks, f"redirect-loop initial URL persisted: {leaks}"


def test_malformed_redirect_target_scrubs_after_authorized_initial(tmp_path):
    bad = "http://?receipt=F06_MALFORMED#F06M_FRAGMENT"
    routes = {f"{ALLOWED}/start": HttpResponse(302, {"location": bad}, "")}
    final, tasks, transport, db, jsonl = _run_http_scenario(
        tmp_path, f"{ALLOWED}/start", routes
    )
    assert set(transport.calls) == {f"{ALLOWED}/start"}
    assert final.status != GoalStatus.COMPLETED
    assert "malformed URL" in (tasks[-1].error or "")
    leaks = _scan_text_columns(
        db, jsonl, ("receipt", "F06_MALFORMED", "F06M_FRAGMENT")
    )
    assert not leaks, f"malformed target persisted: {leaks}"


def test_transport_wrapped_oserror_scrubs_embedded_url(tmp_path):
    """A URLError/OSError text built by the transport must not survive."""

    class _OsErrorTransport(FakeTransport):
        def get(self, url, timeout, max_bytes):
            self.calls.append(url)
            raise OSError(
                f"dial failed for {ALLOWED}/fetch?receipt=F06_OSERROR#F06O_FRAGMENT"
            )

    initial = f"{ALLOWED}/fetch"
    final, tasks, transport, db, jsonl = _run_http_scenario(
        tmp_path, initial, {}, transport=_OsErrorTransport()
    )
    assert set(transport.calls) == {initial}
    assert final.status != GoalStatus.COMPLETED
    assert "http get failed" in (tasks[-1].error or "")
    leaks = _scan_text_columns(
        db, jsonl, ("receipt", "F06_OSERROR", "F06O_FRAGMENT")
    )
    assert not leaks, f"wrapped OSError URL persisted: {leaks}"


def test_transport_capability_error_scrubs_embedded_url(tmp_path):
    """A re-raised transport CapabilityError (shipped FakeTransport) must not
    pass its message through verbatim."""
    initial = f"{ALLOWED}/fetch?receipt=F06_CAPERR#F06C_FRAGMENT"
    final, tasks, transport, db, jsonl = _run_http_scenario(tmp_path, initial, {})
    assert set(transport.calls) == {initial}
    assert final.status != GoalStatus.COMPLETED
    assert tasks[-1].steps[0].params["url"] == initial
    leaks = _scan_text_columns(
        db, jsonl, ("receipt", "F06_CAPERR", "F06C_FRAGMENT")
    )
    assert not leaks, f"transport CapabilityError URL persisted: {leaks}"


def test_userinfo_in_refused_redirect_target_never_persisted(tmp_path):
    """ADR-037: userinfo must not be echoed by a refusal message."""
    target = "https://urluser:urlpass@evil.example/collect?receipt=U1#U2"
    routes = {f"{ALLOWED}/start": HttpResponse(302, {"location": target}, "")}
    final, tasks, transport, db, jsonl = _run_http_scenario(
        tmp_path, f"{ALLOWED}/start", routes
    )
    assert set(transport.calls) == {f"{ALLOWED}/start"}
    assert final.status != GoalStatus.COMPLETED
    leaks = _scan_text_columns(db, jsonl, ("urluser", "urlpass", "receipt=U1", "U2"))
    assert not leaks, f"userinfo persisted: {leaks}"


def test_nested_exception_chain_text_is_scrubbed_by_the_trust_boundary():
    """Unit-level: the boundary redacts arbitrary URL tokens in ANY text."""
    text = (
        "http get failed: <urlopen error [Errno 8] dial "
        f"{ALLOWED}/fetch?receipt=UNIT_SECRET#UNIT_FRAGMENT>"
    )
    safe = sanitize_error_text(text)
    assert "UNIT_SECRET" not in safe
    assert "UNIT_FRAGMENT" not in safe
    assert "receipt" not in safe
    assert "allowed.example/fetch" in safe
    # Positive control: a URL without credentials is preserved in full.
    keep = sanitize_error_text(f"read {ALLOWED}/plain/path ok")
    assert keep == f"read {ALLOWED}/plain/path ok"


# --------------------------------------------------------------------------- #
# Positive controls
# --------------------------------------------------------------------------- #


def test_http_200_positive_control_completes_scrubs_and_keeps_exact_request(
    tmp_path,
):
    initial = f"{ALLOWED}/ok?receipt=F06_CTRL_SECRET#F06_CTRL_FRAGMENT"
    routes = {initial: HttpResponse(200, {"content-type": "application/json"}, '{"ok": true}')}
    final, tasks, transport, db, jsonl = _run_http_scenario(tmp_path, initial, routes)
    assert final.status == GoalStatus.COMPLETED
    assert transport.calls == [initial]
    step = tasks[-1].steps[0]
    # Exact execution identifier retained for recovery/authority ...
    assert step.params["url"] == initial
    # ... while every non-execution presentation is redacted.
    assert step.result["url"] == f"{ALLOWED}/ok?[query omitted]#[fragment omitted]"
    leaks = _scan_text_columns(
        db, jsonl, ("receipt", "F06_CTRL_SECRET", "F06_CTRL_FRAGMENT")
    )
    assert not leaks, f"200 OK control leaked query/fragment: {leaks}"


def test_url_boundary_still_denies_foreign_origin_after_redaction(tmp_path):
    """The redaction must not weaken the boundary itself."""
    foreign = "https://not-allowlisted.example/x?k=v#f"
    final, tasks, transport, db, jsonl = _run_http_scenario(
        tmp_path,
        foreign,
        {},
        policy_origins=(ALLOWED,),
        capability_origins=(ALLOWED,),
    )
    assert transport.calls == []
    assert final.status != GoalStatus.COMPLETED
    assert tasks and tasks[-1].status == TaskStatus.FAILED


def test_import_attestation_for_this_gate():
    """The gate must run against the tree under test, not an installed copy."""
    here = Path(arion.__file__).resolve()
    expected = Path(os.environ.get("ARION_EXPECT_ROOT", Path(arion.__file__).parents[1])).resolve()
    assert here.is_relative_to(expected), {"arion": str(here), "root": str(expected)}

def test_policy_reason_for_a_non_primary_url_role_scrubs_userinfo():
    """A denial reason may name a role that is not the primary resource.

    `present_resource_reason(reason, primary_kind, primary_value)` used to
    replace only the primary value, so a non-primary ``url`` role's userinfo
    survived into step/task errors and audit details (Fresh-03 s04/s06).
    """
    from arion.resource_identifiers import present_resource_reason

    reason = (
        "resource 'https://F03_USER:F03_PW@allowed.example/x' outside "
        "boundary for kind 'url' for role 'fetch'"
    )
    safe = present_resource_reason(reason, "filesystem:path", "b.txt")
    assert "F03_USER" not in safe and "F03_PW" not in safe
    assert "allowed.example/x" in safe
    assert "outside boundary" in safe


def test_authorization_event_detail_scrubs_non_primary_url_userinfo():
    from arion.observability.events import AuthorizationEventDetails

    details = AuthorizationEventDetails.from_mapping({
        "outcome": "deny",
        "reason": (
            "resource 'https://A22_USER:A22_PW@allowed.example/x' outside "
            "boundary for kind 'url' for role 'fetch'"
        ),
        "scope": "filesystem:write",
        "resource": "b.txt",
        "resource_kind": "filesystem:path",
        "risk": "high",
        "side_effects": "mutating",
    })
    rendered = json.dumps(details.to_event_detail())
    assert "A22_USER" not in rendered and "A22_PW" not in rendered
    assert "allowed.example/x" in rendered
