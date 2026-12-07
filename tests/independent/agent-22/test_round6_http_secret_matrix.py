"""Agent 22 — Round 6 (Issue #79 P0) HTTP secret-leakage matrix & eight-sink scanner.

Issue #79 §2 P0 requires, for the *"Remove secret material from HTTP error pathways"*
workstream:

> Agent 18 + Agent 22 + Fresh-03 … Include arbitrary query names such as ``receipt``,
> fragments, userinfo, nested/wrapped exceptions, malformed URL, redirect boundary,
> transport failure and a valid HTTP 200 positive control. Confirm all eight
> non-execution sinks have zero leaked query/fragment/userinfo values.

This module is Agent 22's independent matrix for that requirement.  It is written
from a read of ``arion/capabilities/http.py``, ``arion/orchestration/engine.py`` and
``arion/resource_identifiers.py`` and uses its **own** harness, markers and sink
scanner.  It does not import or re-run Fresh-03's or Agent 18's modules.

Design rules enforced here (they are acceptance criteria, not preferences):
  * no keyword blacklist may be relied on — the query key used is ``receipt``,
    which is not in any credential-sounding list;
  * userinfo must not appear in any sink, in any exception path;
  * a URL inside a wrapped ``OSError``, a re-raised ``CapabilityError`` and a
    chained exception must be scrubbed before persistence;
  * the execution layer (``PlanStep.params`` inside tasks/checkpoints/goal_plans)
    may keep the exact URL; every other sink may not (ADR-037);
  * one valid HTTP 200 control must stay green, and the scanner has a negative
    self-test so "no leaks found" can never be a vacuous assertion.

Twelve ordinary gates (no skip, no xfail, no parametrization expansion), all named
``test_a22r6_*``.  ``ARION_EXPECTED_SOURCE_ROOT`` pins the imported tree.
"""

from __future__ import annotations

import copy
import json
import os
import sqlite3
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

import arion
from arion.bootstrap import build_engine
from arion.capabilities.http import (
    FakeTransport,
    HttpGetCapability,
    HttpResponse,
    UrlBoundary,
)
from arion.capabilities.registry import ActionSpec, CapabilityError
from arion.intelligence.router import DeterministicRouter
from arion.orchestration.authz import PendingApprovalHandler, ResourcePolicy
from arion.state.models import PlanStep, VerificationPolicy

OFFLINE = SimpleNamespace(enabled=False, fallback_enabled=False, reflection_enabled=False)
ALLOWED = "https://allowed.example"
OFFSITE = "https://offsite.example"

# The eight non-execution sinks required by Issue #79.
SINKS = (
    "jsonl",
    "tasks_snapshot",
    "audit_events",
    "scheduler_work",
    "scheduler_events",
    "episodic_memories",
    "reflections",
    "checkpoints",
)
# Extra carriers watched for defence in depth (reported, not required by the eight).
EXTRA_SINKS = ("goal_plans", "beliefs", "events")
EXECUTION_CARRIERS = ("tasks", "checkpoints", "goal_plans")

SINK_TABLES = {
    "audit_events": "audit_events",
    "scheduler_work": "scheduler_work",
    "scheduler_events": "scheduler_events",
    "episodic_memories": "episodic_memories",
    "reflections": "reflections",
    "beliefs": "beliefs",
    "events": "events",
    "goal_plans": "goal_plans",
    "checkpoints": "checkpoints",
    "tasks_snapshot": "tasks",
}


def _assert_expected_source_root() -> None:
    root = os.environ.get("ARION_EXPECTED_SOURCE_ROOT")
    if not root:
        return
    imported = Path(arion.__file__).resolve()
    expected = Path(root).resolve() / "arion"
    assert imported.is_relative_to(expected), (
        f"foreign arion imported: {imported} not under {expected}"
    )


# --------------------------------------------------------------------------- #
# Sink scanner (own implementation; tokens allowed only under execution `params`)
# --------------------------------------------------------------------------- #


def _token_paths_outside_params(node: Any, tokens: tuple[str, ...], path: str = "") -> list[str]:
    hits: list[str] = []
    if isinstance(node, dict):
        for key, value in node.items():
            child = f"{path}.{key}" if path else str(key)
            if key == "params":
                continue
            hits.extend(_token_paths_outside_params(value, tokens, child))
    elif isinstance(node, list):
        for index, value in enumerate(node):
            hits.extend(_token_paths_outside_params(value, tokens, f"{path}[{index}]"))
    elif isinstance(node, str):
        if any(token in node for token in tokens):
            hits.append(path or "<root>")
    return hits


def _table_columns(conn: sqlite3.Connection, table: str) -> list[str]:
    return [row[1] for row in conn.execute(f"PRAGMA table_info({table})")]


def scan_sinks(db_path: Path, jsonl_path: Path, tokens: tuple[str, ...]) -> dict[str, list[str]]:
    """Return {sink_name: [leak descriptions]} for every sink that carries a token."""
    found: dict[str, list[str]] = {name: [] for name in SINKS + EXTRA_SINKS}

    if jsonl_path.exists():
        for line in jsonl_path.read_text(encoding="utf-8").splitlines():
            if line.strip() and any(token in line for token in tokens):
                found["jsonl"].append(f"jsonl:{json.loads(line).get('kind', '?')}")

    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        for sink, table in SINK_TABLES.items():
            if table not in tables:
                continue
            columns = _table_columns(conn, table)
            for column in columns:
                if table in EXECUTION_CARRIERS:
                    for (blob,) in conn.execute(f"SELECT {column} FROM {table}"):
                        if not isinstance(blob, str) or not any(t in blob for t in tokens):
                            continue
                        try:
                            parsed = json.loads(blob)
                        except (TypeError, ValueError):
                            found[sink].append(f"{table}.{column}(opaque)")
                            continue
                        hits = _token_paths_outside_params(parsed, tokens)
                        if hits:
                            found[sink].append(
                                f"{table}.{column}{tuple(sorted(set(hits))[:3])}"
                            )
                    continue
                where = " OR ".join(f"CAST({column} AS TEXT) LIKE ?" for _ in tokens)
                try:
                    rows = conn.execute(
                        f"SELECT COUNT(*) FROM {table} WHERE {where}",
                        tuple(f"%{token}%" for token in tokens),
                    ).fetchone()[0]
                except sqlite3.OperationalError:
                    continue
                if rows:
                    found[sink].append(f"{table}.{column}({rows})")
    finally:
        conn.close()
    return {name: hits for name, hits in found.items() if hits}


# --------------------------------------------------------------------------- #
# Scenario harness
# --------------------------------------------------------------------------- #


class _FixedPlanner:
    last_source = "deterministic"
    last_transformation = None

    def __init__(self, step: PlanStep):
        self._step = step

    def plan(self, goal_description: str, task_id: str, registry: Any, context: Any = None) -> list[PlanStep]:
        return [copy.deepcopy(self._step)]

    def required_capabilities(self, goal_description: str) -> set[str]:
        return {"http.get"}


class _RaisingCapability:
    """Capability that raises a non-``CapabilityError`` carrying a URL."""

    name = "a22r6.probe"
    description = "Agent 22 Round 6 nested-exception probe"
    calls = 0

    def __init__(self, error: BaseException):
        self._error = error
        self.calls = 0
        self.actions = [
            ActionSpec(
                name="run",
                description="raise a URL-bearing non-capability error",
                required_scope="filesystem:read",
                risk="low",
                side_effects="read_only",
                reversible=True,
                idempotent=True,
                retry_safe=True,
                default_verification={"policy": "non_empty"},
            )
        ]

    def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
        self.calls += 1
        raise self._error


def _http_step(url: str) -> PlanStep:
    return PlanStep(
        index=0,
        intent="fetch url",
        capability="http.get",
        action="get",
        scope="http:get",
        params={"url": url},
        verification=VerificationPolicy("http_status_ok", {"min": 200, "max": 299}),
    )


def _probe_step() -> PlanStep:
    return PlanStep(
        index=0,
        intent="probe",
        capability="a22r6.probe",
        action="run",
        scope="filesystem:read",
        params={"label": "probe"},
        verification=VerificationPolicy("non_empty"),
    )


def _run(tmp_path: Path, step: PlanStep, *, transport=None, capability_origins=None,
         policy_origins=None, allowed_scopes=None, extra_capability=None):
    _assert_expected_source_root()
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir(parents=True, exist_ok=True)
    jsonl = tmp_path / "audit.jsonl"
    db = tmp_path / "state.db"
    planner = _FixedPlanner(step)
    policy = ResourcePolicy(
        allowed_scopes=set(allowed_scopes or {"filesystem:read", "http:get"}),
        boundaries={"url": UrlBoundary(set(policy_origins or {ALLOWED}))},
        risk_deny={"high"},
        risk_approve={"medium"},
    )
    engine = build_engine(
        db_path=db,
        sandbox_root=sandbox,
        jsonl_log=jsonl,
        planner=planner,
        router=DeterministicRouter(planner),
        policy=policy,
        approval_handler=PendingApprovalHandler(),
        model_config=OFFLINE,
    )
    if transport is not None:
        engine.registry.register(
            HttpGetCapability(
                transport=transport,
                allowed_origins=set(capability_origins or {ALLOWED}),
            )
        )
    if extra_capability is not None:
        engine.registry.register(extra_capability)
    try:
        goal = engine.submit_goal("agent22 round6 http secret matrix")
        final = engine.run_goal(goal.id)
        tasks = engine.goal_manager.task_history(goal.id)
    finally:
        engine.close()
    return final, tasks, db, jsonl


class _EchoErrorTransport:
    """Transport whose exception text carries the request URL (wrapped-OSError vector)."""

    def __init__(self, template: str):
        self.template = template
        self.calls: list[str] = []

    def get(self, url: str, timeout: float, max_bytes: int):
        self.calls.append(url)
        raise OSError(self.template.format(url=url))


class _CapabilityErrorTransport:
    """Transport raising ``CapabilityError`` that already embeds a raw URL."""

    def __init__(self, template: str):
        self.template = template
        self.calls: list[str] = []

    def get(self, url: str, timeout: float, max_bytes: int):
        self.calls.append(url)
        raise CapabilityError(self.template.format(url=url))


# --------------------------------------------------------------------------- #
# A22R6-01..-09 — the required matrix
# --------------------------------------------------------------------------- #


def test_a22r6_01_containment_escape_arbitrary_query_name_receipt(tmp_path):
    target = f"{OFFSITE}/collect?receipt=A22R6A_RECEIPT#A22R6A_FRAGMENT"
    initial = f"{ALLOWED}/start"
    transport = FakeTransport(
        {initial: HttpResponse(status=302, headers={"location": target}, body="")}
    )
    final, tasks, db, jsonl = _run(tmp_path, _http_step(initial), transport=transport)
    assert final.status.value != "completed"
    assert set(transport.calls) == {initial}, "control: the refused hop must never be fetched"
    leaks = scan_sinks(db, jsonl, ("receipt", "A22R6A_RECEIPT", "A22R6A_FRAGMENT"))
    assert not leaks, f"containment escape leaked into sinks: {leaks}"


def test_a22r6_02_policy_boundary_arbitrary_query_name_receipt(tmp_path):
    target = f"https://cdn.example/asset?receipt=A22R6B_RECEIPT#A22R6B_FRAGMENT"
    initial = f"{ALLOWED}/start"
    transport = FakeTransport(
        {initial: HttpResponse(status=302, headers={"location": target}, body="")}
    )
    final, tasks, db, jsonl = _run(
        tmp_path,
        _http_step(initial),
        transport=transport,
        capability_origins={ALLOWED, "https://cdn.example"},
    )
    assert final.status.value != "completed"
    assert set(transport.calls) == {initial}, "control: the policy-refused hop must never be fetched"
    leaks = scan_sinks(db, jsonl, ("receipt", "A22R6B_RECEIPT", "A22R6B_FRAGMENT"))
    assert not leaks, f"policy boundary leaked into sinks: {leaks}"


def test_a22r6_03_userinfo_in_request_url_never_persists(tmp_path):
    url = "https://user:A22R6C_PASSWORD@allowed.example/x?receipt=A22R6C_RECEIPT#A22R6C_FRAGMENT"
    transport = FakeTransport({})
    final, tasks, db, jsonl = _run(tmp_path, _http_step(url), transport=transport)
    assert final.status.value != "completed"
    assert not transport.calls, "control: a userinfo URL must never be dispatched"
    assert "outside boundary" in (tasks[-1].steps[0].error or ""), (
        "control: the userinfo URL must be rejected by the boundary, not silently ignored: "
        f"{tasks[-1].steps[0].error!r}"
    )
    leaks = scan_sinks(
        db, jsonl, ("A22R6C_PASSWORD", "user:", "A22R6C_RECEIPT", "A22R6C_FRAGMENT")
    )
    assert not leaks, f"userinfo request URL leaked into sinks: {leaks}"


def test_a22r6_04_wrapped_oserror_query_and_fragment_never_persist(tmp_path):
    url = f"{ALLOWED}/fail?receipt=A22R6D_RECEIPT#A22R6D_FRAGMENT"
    transport = _EchoErrorTransport("connection reset while fetching {url}")
    final, tasks, db, jsonl = _run(tmp_path, _http_step(url), transport=transport)
    assert transport.calls, "transport must actually be exercised"
    assert final.status.value != "completed"
    leaks = scan_sinks(db, jsonl, ("receipt", "A22R6D_RECEIPT", "A22R6D_FRAGMENT"))
    assert not leaks, f"wrapped OSError leaked into sinks: {leaks}"


def test_a22r6_05_propagated_capabilityerror_query_and_fragment_never_persist(tmp_path):
    url = f"{ALLOWED}/fail?receipt=A22R6E_RECEIPT#A22R6E_FRAGMENT"
    transport = _CapabilityErrorTransport("upstream refused {url}")
    final, tasks, db, jsonl = _run(tmp_path, _http_step(url), transport=transport)
    assert transport.calls, "transport must actually be exercised"
    assert final.status.value != "completed"
    leaks = scan_sinks(db, jsonl, ("receipt", "A22R6E_RECEIPT", "A22R6E_FRAGMENT"))
    assert not leaks, f"propagated CapabilityError leaked into sinks: {leaks}"


def test_a22r6_06_nested_exception_chain_query_and_fragment_never_persist(tmp_path):
    url = f"{ALLOWED}/nested?receipt=A22R6F_RECEIPT#A22R6F_FRAGMENT"
    inner = ValueError(f"inner copy of {url}")

    class _Chained(Exception):
        pass

    outer = _Chained(f"outer wrapper around {url}")
    outer.__cause__ = inner
    capability = _RaisingCapability(outer)
    final, tasks, db, jsonl = _run(
        tmp_path, _probe_step(), extra_capability=capability
    )
    assert capability.calls == 1, "probe capability must be dispatched exactly once"
    assert final.status.value != "completed"
    leaks = scan_sinks(db, jsonl, ("receipt", "A22R6F_RECEIPT", "A22R6F_FRAGMENT"))
    assert not leaks, f"nested exception chain leaked into sinks: {leaks}"


def test_a22r6_07_malformed_url_boundary_denial_is_redacted(tmp_path):
    raw = "not-a-url?receipt=A22R6G_RECEIPT#A22R6G_FRAGMENT"
    transport = FakeTransport({})
    final, tasks, db, jsonl = _run(tmp_path, _http_step(raw), transport=transport)
    assert final.status.value != "completed"
    assert not transport.calls, "control: a malformed URL must never be dispatched"
    assert "outside boundary" in (tasks[-1].steps[0].error or ""), (
        "control: the malformed URL must be rejected by the boundary: "
        f"{tasks[-1].steps[0].error!r}"
    )
    leaks = scan_sinks(db, jsonl, ("receipt", "A22R6G_RECEIPT", "A22R6G_FRAGMENT"))
    assert not leaks, f"malformed URL boundary denial leaked into sinks: {leaks}"


def test_a22r6_08_transport_failure_retry_event_never_persists(tmp_path):
    url = f"{ALLOWED}/retry?receipt=A22R6H_RECEIPT#A22R6H_FRAGMENT"
    transport = _EchoErrorTransport("timeout while fetching {url}")
    final, tasks, db, jsonl = _run(tmp_path, _http_step(url), transport=transport)
    assert len(transport.calls) >= 1
    jsonl_kinds = {
        json.loads(line).get("kind", "")
        for line in jsonl.read_text(encoding="utf-8").splitlines()
        if line.strip()
    }
    assert "step.retrying" in jsonl_kinds, (
        "control: a retry-safe HTTP failure must emit step.retrying, otherwise this gate "
        f"does not exercise the retry sink (kinds={sorted(jsonl_kinds)})"
    )
    leaks = scan_sinks(db, jsonl, ("receipt", "A22R6H_RECEIPT", "A22R6H_FRAGMENT"))
    assert not leaks, f"retry path leaked into sinks: {leaks}"


def test_a22r6_09_http_200_positive_control_redacts_every_sink(tmp_path):
    url = f"{ALLOWED}/ok?receipt=A22R6I_RECEIPT#A22R6I_FRAGMENT"
    final, tasks, db, jsonl = _run(
        tmp_path,
        _http_step(url),
        transport=FakeTransport({url: HttpResponse(status=200, body='{"ok": true}')}),
    )
    assert final.status.value == "completed"
    step = tasks[-1].steps[0]
    assert step.result["url"] == f"{ALLOWED}/ok?[query omitted]#[fragment omitted]"
    assert step.params["url"] == url
    leaks = scan_sinks(db, jsonl, ("receipt", "A22R6I_RECEIPT", "A22R6I_FRAGMENT"))
    assert not leaks, f"200-OK control leaked into sinks: {leaks}"


def test_a22r6_11_capability_malformed_url_text_has_no_query_or_fragment(monkeypatch):
    """Direct capability call: the boundary check cannot help here, so the
    ``CapabilityError`` text itself must be query/fragment-free."""
    capability = HttpGetCapability(transport=FakeTransport({}), allowed_origins={ALLOWED})
    with pytest.raises(CapabilityError) as raised:
        capability.execute("get", {"url": "not-a-url?receipt=A22R6K_RECEIPT#A22R6K_FRAGMENT"})
    text = str(raised.value)
    assert "malformed URL" in text, f"control: expected the malformed-URL branch, got {text!r}"
    present = [t for t in ("receipt", "A22R6K_RECEIPT", "A22R6K_FRAGMENT") if t in text]
    assert not present, f"capability malformed-URL text carries raw tokens {present}: {text}"


def test_a22r6_12_userinfo_in_redirect_target_never_persists(tmp_path):
    target = "https://user:A22R6L_PASSWORD@offsite.example/x?receipt=A22R6L_RECEIPT#A22R6L_FRAGMENT"
    initial = f"{ALLOWED}/start"
    transport = FakeTransport(
        {initial: HttpResponse(status=302, headers={"location": target}, body="")}
    )
    final, tasks, db, jsonl = _run(tmp_path, _http_step(initial), transport=transport)
    assert final.status.value != "completed"
    assert set(transport.calls) == {initial}, "control: the userinfo redirect target is never fetched"
    leaks = scan_sinks(
        db, jsonl, ("A22R6L_PASSWORD", "A22R6L_RECEIPT", "A22R6L_FRAGMENT", "receipt")
    )
    assert not leaks, f"userinfo redirect target leaked into sinks: {leaks}"


# --------------------------------------------------------------------------- #
# A22R6-10 — scanner negative self-test (prove it can detect a leak at all)
# --------------------------------------------------------------------------- #


def test_a22r6_10_sink_scanner_detects_injected_leak(tmp_path):
    db = tmp_path / "injected.db"
    jsonl = tmp_path / "injected.jsonl"
    token = "A22R6J_INJECTED"
    conn = sqlite3.connect(db)
    try:
        conn.execute("CREATE TABLE audit_events (id TEXT, detail TEXT)")
        conn.execute("CREATE TABLE tasks (id TEXT, snapshot TEXT)")
        conn.execute("INSERT INTO audit_events VALUES (?, ?)", ("e1", f"leak {token}"))
        conn.execute(
            "INSERT INTO tasks VALUES (?, ?)",
            (
                "t1",
                json.dumps(
                    {
                        "error": f"task error {token}",
                        "steps": [{"params": {"url": f"https://x/y?q={token}"}, "error": None}],
                    }
                ),
            ),
        )
        conn.commit()
    finally:
        conn.close()
    jsonl.write_text(json.dumps({"kind": "error", "detail": token}) + "\n", encoding="utf-8")

    found = scan_sinks(db, jsonl, (token,))
    assert "audit_events" in found, f"scanner missed audit_events leak: {found}"
    assert "jsonl" in found, f"scanner missed JSONL leak: {found}"
    assert "tasks_snapshot" in found, f"scanner missed task.error leak: {found}"

    # And the same row with the token only inside execution `params` must be clean.
    conn = sqlite3.connect(db)
    try:
        conn.execute("DELETE FROM audit_events")
        conn.execute("DELETE FROM tasks")
        conn.execute(
            "INSERT INTO tasks VALUES (?, ?)",
            ("t2", json.dumps({"error": None, "steps": [{"params": {"url": token}}]})),
        )
        conn.commit()
    finally:
        conn.close()
    jsonl.write_text(json.dumps({"kind": "ok", "detail": "clean"}) + "\n", encoding="utf-8")
    assert scan_sinks(db, jsonl, (token,)) == {}, "scanner flagged an execution-only carrier"
