"""Agent 22 — Round 5 independent HTTP error-observation & redirect-redaction gates.

Issue #78 §3 assigns Agent 22 to *"independently verify HTTP status/policy
semantics and error-shaped observations; include the redirect error-redaction
finding with Agent 18/Fresh-03."*

This module is Agent 22's **independent** reproduction of the Fresh-03 F03-07
redirect `CapabilityError` persistence finding on a pinned source tree.  It was
written from a read of `arion/capabilities/http.py` and
`arion/orchestration/engine.py` on the tested SHA and reproduces the defect with
its **own** scenario builder, its **own** marker tokens and its **own** sink
scanner.  It does not import, copy or re-run Fresh-03's module.

Ownership / non-interference:
  * Owned by Agent 22 under `tests/independent/agent-22/` only.
  * No edits to `arion/**`, shared gates, `conftest.py`, other agents' tests,
    fixtures, CI or ADRs.  No skip, no xfail, no parametrization expansion.
  * Every case is a uniquely named top-level ordinary ``def test_a22r5_*``.
  * ``ARION_EXPECTED_SOURCE_ROOT`` (when set) pins the imported tree: any
    foreign `arion` import fails the case instead of silently testing another
    checkout.

Gates (10):
  A22R5-01  containment-escape `CapabilityError` text must not carry raw
            redirect target query name/value/fragment          (capability)
  A22R5-02  policy-boundary `CapabilityError` text must not carry the raw
            target query name/value/fragment                   (capability)
  A22R5-03  redirect-limit `CapabilityError` text must not carry the raw
            initial URL query name/value/fragment              (capability)
  A22R5-04  containment escape: no marker token in any non-execution sink
            (step/task error, JSONL, audit, scheduler, memory, reflections,
            beliefs) — exact execution `params` is the only allowed carrier
  A22R5-05  policy boundary: same sink sweep
  A22R5-06  redirect limit: same sink sweep
  A22R5-07  POSITIVE CONTROL — a 200 OK fetch of a URL carrying the same
            markers redacts `?[query omitted]#[fragment omitted]`, retains the
            exact URL only in execution `params`, and leaks nothing
  A22R5-08  OBSERVATION — `sanitize_error_text` alone (the only mitigation at
            `engine.py`'s `CapabilityError` boundary) does not redact arbitrary
            query/fragment tokens, so it cannot be the control for A22R5-01..06
  A22R5-09  OBSERVATION — `malformed URL` rejection text embeds the raw URL
  A22R5-10  OBSERVATION — `http get failed: {exc}` embeds transport text that
            can carry the request URL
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
from arion.capabilities.registry import CapabilityError

try:  # F08 hop authorization landed with the candidate line; older trees lack it.
    from arion.capabilities.redirects import redirect_authorizer_scope
except ModuleNotFoundError:  # pragma: no cover - exercised on pre-F08 trees
    redirect_authorizer_scope = None
from arion.intelligence.router import DeterministicRouter
from arion.orchestration.authz import PendingApprovalHandler, ResourcePolicy
from arion.state.models import PlanStep, VerificationPolicy

OFFLINE = SimpleNamespace(enabled=False, fallback_enabled=False, reflection_enabled=False)
ALLOWED = "https://allowed.example"
EXECUTION_CARRIERS = ("tasks", "checkpoints", "goal_plans")


def _require_f08_authorizer() -> None:
    """Fail (never skip) when the tree has no per-hop redirect authorizer."""
    assert redirect_authorizer_scope is not None, (
        "prerequisite missing: arion.capabilities.redirects.redirect_authorizer_scope "
        "(F08 per-hop authorization) is absent on this tree, so the policy-boundary "
        "refusal branch cannot be produced; the gate is FAIL, never a skip"
    )


def _assert_expected_source_root() -> None:
    root = os.environ.get("ARION_EXPECTED_SOURCE_ROOT")
    if not root:
        return
    imported = Path(arion.__file__).resolve()
    expected = Path(root).resolve() / "arion"
    assert imported.is_relative_to(expected), (
        f"foreign arion imported: {imported} not under {expected}"
    )


class _FixedPlanner:
    """Deterministic planner returning one frozen HTTP step."""

    last_source = "deterministic"
    last_transformation = None

    def __init__(self, step: PlanStep):
        self._step = step

    def plan(self, goal_description: str, task_id: str, registry: Any, context: Any = None) -> list[PlanStep]:
        return [copy.deepcopy(self._step)]

    def required_capabilities(self, goal_description: str) -> set[str]:
        return {"http.get"}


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


def _run_engine_scenario(tmp_path: Path, initial: str, routes: dict[str, HttpResponse],
                         *, policy_origins: set[str], capability_origins: set[str]):
    """Run one goal through the real engine on a disposable SQLite + JSONL."""
    _assert_expected_source_root()
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir(parents=True, exist_ok=True)
    jsonl = tmp_path / "audit.jsonl"
    db = tmp_path / "state.db"
    transport = FakeTransport(routes)
    planner = _FixedPlanner(_http_step(initial))
    policy = ResourcePolicy(
        allowed_scopes={"filesystem:read", "http:get"},
        boundaries={"url": UrlBoundary(set(policy_origins))},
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
    engine.registry.register(
        HttpGetCapability(transport=transport, allowed_origins=set(capability_origins))
    )
    try:
        goal = engine.submit_goal("agent22 round5 redirect redaction check")
        final = engine.run_goal(goal.id)
        tasks = engine.goal_manager.task_history(goal.id)
    finally:
        engine.close()
    return final, tasks, transport, db, jsonl


def _token_paths_outside_params(node: Any, tokens: tuple[str, ...], path: str = "") -> list[str]:
    """Paths of marker-token hits inside an execution carrier, ignoring `params`."""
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


def _scan_non_execution_sinks(db: Path, jsonl: Path, tokens: tuple[str, ...]) -> list[str]:
    """ADR-037: markers may appear only in execution `params`; nothing else."""
    leaks: list[str] = []
    if jsonl.exists():
        kinds = sorted({
            json.loads(line).get("kind", "?")
            for line in jsonl.read_text(encoding="utf-8").splitlines()
            if line.strip() and any(token in line for token in tokens)
        })
        if kinds:
            leaks.append(f"jsonl{tuple(kinds)}")
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        tables = [
            row[0]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        ]
        for table in tables:
            if table == "sqlite_sequence":
                continue
            columns = [row[1] for row in conn.execute(f"PRAGMA table_info({table})")]
            if table in EXECUTION_CARRIERS:
                for column in columns:
                    for (blob,) in conn.execute(f"SELECT {column} FROM {table}"):
                        if not isinstance(blob, str) or not any(t in blob for t in tokens):
                            continue
                        try:
                            parsed = json.loads(blob)
                        except (TypeError, ValueError):
                            leaks.append(f"{table}.{column}(opaque)")
                            continue
                        hits = _token_paths_outside_params(parsed, tokens)
                        if hits:
                            leaks.append(f"{table}.{column}{tuple(sorted(set(hits))[:3])}")
                continue
            for column in columns:
                where = " OR ".join(f"CAST({column} AS TEXT) LIKE ?" for _ in tokens)
                try:
                    rows = conn.execute(
                        f"SELECT COUNT(*) FROM {table} WHERE {where}",
                        tuple(f"%{t}%" for t in tokens),
                    ).fetchone()[0]
                except sqlite3.OperationalError:
                    continue
                if rows:
                    leaks.append(f"{table}.{column}({rows})")
    finally:
        conn.close()
    return leaks


def _direct_get_error(url: str, routes: dict[str, HttpResponse],
                      *, allowed_origins: set[str], authorizer=None) -> str:
    """Call the capability directly and return the raised error text."""
    transport = FakeTransport(routes)
    capability = HttpGetCapability(transport=transport, allowed_origins=set(allowed_origins))
    with pytest.raises(CapabilityError) as raised:
        if authorizer is None:
            capability.execute("get", {"url": url})
        else:
            _require_f08_authorizer()
            with redirect_authorizer_scope(authorizer):
                capability.execute("get", {"url": url})
    return str(raised.value)


# --------------------------------------------------------------------------- #
# A22R5-01..-03 — the raise sites in arion/capabilities/http.py
# --------------------------------------------------------------------------- #


def test_a22r5_01_containment_escape_error_text_has_no_raw_query_or_fragment():
    target = f"https://offsite.example/collect?a22r5akey=A22_R5A_QSECRET#A22_R5A_FRAGMENT"
    error = _direct_get_error(
        f"{ALLOWED}/start",
        {f"{ALLOWED}/start": HttpResponse(status=302, headers={"location": target}, body="")},
        allowed_origins={ALLOWED},
    )
    assert "redirect escaped allowed origin" in error, error
    tokens = ("a22r5akey", "A22_R5A_QSECRET", "A22_R5A_FRAGMENT")
    present = [token for token in tokens if token in error]
    assert not present, f"containment-escape error carries raw target URL tokens {present}: {error}"


def test_a22r5_02_policy_boundary_error_text_has_no_raw_query_or_fragment():
    target = f"https://cdn.example/asset?a22r5bkey=A22_R5B_QSECRET#A22_R5B_FRAGMENT"
    error = _direct_get_error(
        f"{ALLOWED}/start",
        {f"{ALLOWED}/start": HttpResponse(status=302, headers={"location": target}, body="")},
        allowed_origins={ALLOWED, "https://cdn.example"},
        authorizer=lambda initial, hop: False,
    )
    assert "policy url boundary" in error, error
    tokens = ("a22r5bkey", "A22_R5B_QSECRET", "A22_R5B_FRAGMENT")
    present = [token for token in tokens if token in error]
    assert not present, f"policy-boundary error carries raw target URL tokens {present}: {error}"


def test_a22r5_03_redirect_limit_error_text_has_no_raw_query_or_fragment():
    initial = f"{ALLOWED}/loop?a22r5ckey=A22_R5C_QSECRET#A22_R5C_FRAGMENT"
    routes = {
        initial: HttpResponse(status=302, headers={"location": "/loop"}, body=""),
        f"{ALLOWED}/loop": HttpResponse(status=302, headers={"location": "/loop"}, body=""),
    }
    error = _direct_get_error(initial, routes, allowed_origins={ALLOWED})
    assert "too many redirects" in error, error
    tokens = ("a22r5ckey", "A22_R5C_QSECRET", "A22_R5C_FRAGMENT")
    present = [token for token in tokens if token in error]
    assert not present, f"redirect-limit error carries raw initial URL tokens {present}: {error}"


# --------------------------------------------------------------------------- #
# A22R5-04..-06 — durable / observable sinks after the refusal
# --------------------------------------------------------------------------- #


def test_a22r5_04_engine_containment_escape_leaks_no_query_or_fragment(tmp_path):
    target = "https://offsite.example/collect?a22r5akey=A22_R5A_QSECRET#A22_R5A_FRAGMENT"
    initial = f"{ALLOWED}/start"
    final, tasks, transport, db, jsonl = _run_engine_scenario(
        tmp_path, initial,
        {initial: HttpResponse(status=302, headers={"location": target}, body="")},
        policy_origins={ALLOWED}, capability_origins={ALLOWED},
    )
    assert final.status != "completed" or final.status.value != "completed"
    assert tasks and all(task.status.value == "failed" for task in tasks)
    assert set(transport.calls) == {initial}, "refused hop must never be fetched"
    leaks = _scan_non_execution_sinks(db, jsonl, ("a22r5akey", "A22_R5A_QSECRET", "A22_R5A_FRAGMENT"))
    assert not leaks, f"containment-escape refusal persisted target query/fragment: {leaks}"


def test_a22r5_05_engine_policy_boundary_leaks_no_query_or_fragment(tmp_path):
    _require_f08_authorizer()
    target = "https://cdn.example/asset?a22r5bkey=A22_R5B_QSECRET#A22_R5B_FRAGMENT"
    initial = f"{ALLOWED}/start"
    final, tasks, transport, db, jsonl = _run_engine_scenario(
        tmp_path, initial,
        {initial: HttpResponse(status=302, headers={"location": target}, body="")},
        policy_origins={ALLOWED},
        capability_origins={ALLOWED, "https://cdn.example"},
    )
    assert final.status.value != "completed"
    assert tasks and all(task.status.value == "failed" for task in tasks)
    assert set(transport.calls) == {initial}, "policy-refused hop must never be fetched"
    leaks = _scan_non_execution_sinks(db, jsonl, ("a22r5bkey", "A22_R5B_QSECRET", "A22_R5B_FRAGMENT"))
    assert not leaks, f"policy-boundary refusal persisted target query/fragment: {leaks}"


def test_a22r5_06_engine_redirect_limit_leaks_no_query_or_fragment(tmp_path):
    initial = f"{ALLOWED}/loop?a22r5ckey=A22_R5C_QSECRET#A22_R5C_FRAGMENT"
    routes = {
        initial: HttpResponse(status=302, headers={"location": "/loop"}, body=""),
        f"{ALLOWED}/loop": HttpResponse(status=302, headers={"location": "/loop"}, body=""),
    }
    final, tasks, transport, db, jsonl = _run_engine_scenario(
        tmp_path, initial, routes,
        policy_origins={ALLOWED}, capability_origins={ALLOWED},
    )
    assert final.status.value != "completed"
    assert tasks and all(task.status.value == "failed" for task in tasks)
    assert transport.calls[0] == initial and len(transport.calls) >= 2
    assert tasks[-1].steps[0].params["url"] == initial, "execution param must retain the exact URL"
    leaks = _scan_non_execution_sinks(db, jsonl, ("a22r5ckey", "A22_R5C_QSECRET", "A22_R5C_FRAGMENT"))
    assert not leaks, f"redirect-limit abort persisted initial query/fragment: {leaks}"


# --------------------------------------------------------------------------- #
# A22R5-07 — positive control on the same pipeline (must stay green)
# --------------------------------------------------------------------------- #


def test_a22r5_07_http_200_redacts_query_and_fragment_control(tmp_path):
    initial = f"{ALLOWED}/ok?a22r5dkey=A22_R5D_QSECRET#A22_R5D_FRAGMENT"
    final, tasks, transport, db, jsonl = _run_engine_scenario(
        tmp_path, initial,
        {initial: HttpResponse(status=200, body='{"ok": true}')},
        policy_origins={ALLOWED}, capability_origins={ALLOWED},
    )
    assert final.status.value == "completed"
    assert tasks[-1].status.value == "completed"
    step = tasks[-1].steps[0]
    assert step.result["url"] == f"{ALLOWED}/ok?[query omitted]#[fragment omitted]"
    assert step.result["url_redacted"] is True
    assert step.params["url"] == initial
    leaks = _scan_non_execution_sinks(db, jsonl, ("a22r5dkey", "A22_R5D_QSECRET", "A22_R5D_FRAGMENT"))
    assert not leaks, f"200-OK success path leaked query/fragment: {leaks}"


# --------------------------------------------------------------------------- #
# A22R5-08..-10 — mitigations and adjacent error-shaped observations
# --------------------------------------------------------------------------- #


def test_a22r5_08_sanitize_error_text_alone_preserves_query_and_fragment_tokens():
    from arion.observability.error_boundary import sanitize_error_text

    raw = (
        "redirect target rejected by the policy url boundary: "
        f"'{ALLOWED}/x?a22r5ekey=A22_R5E_QSECRET#A22_R5E_FRAGMENT' (initial 'https://allowed.example')"
    )
    sanitized = sanitize_error_text(raw, max_length=500)
    tokens = ("a22r5ekey", "A22_R5E_QSECRET", "A22_R5E_FRAGMENT")
    assert all(token in sanitized for token in tokens), (
        "sanitize_error_text unexpectedly redacted a token; re-derive whether it can "
        f"serve as the URL control: {sanitized}"
    )
    assert sanitized == raw


def test_a22r5_09_malformed_url_error_text_has_no_raw_query_or_fragment():
    raw = "not-a-url?a22r5fkey=A22_R5F_QSECRET#A22_R5F_FRAGMENT"
    error = _direct_get_error(raw, {}, allowed_origins={ALLOWED})
    assert "malformed URL" in error, error
    tokens = ("a22r5fkey", "A22_R5F_QSECRET", "A22_R5F_FRAGMENT")
    present = [token for token in tokens if token in error]
    assert not present, f"malformed-URL error carries raw URL tokens {present}: {error}"


def test_a22r5_10_transport_error_text_has_no_raw_query_or_fragment():
    initial = f"{ALLOWED}/fail?a22r5gkey=A22_R5G_QSECRET#A22_R5G_FRAGMENT"

    class _UrlEchoingTransport:
        def __init__(self) -> None:
            self.calls: list[str] = []

        def get(self, url: str, timeout: float, max_bytes: int):
            self.calls.append(url)
            raise OSError(f"connection reset while fetching {url}")

    capability = HttpGetCapability(transport=_UrlEchoingTransport(), allowed_origins={ALLOWED})
    with pytest.raises(CapabilityError) as raised:
        capability.execute("get", {"url": initial})
    error = str(raised.value)
    assert "http get failed" in error, error
    tokens = ("a22r5gkey", "A22_R5G_QSECRET", "A22_R5G_FRAGMENT")
    present = [token for token in tokens if token in error]
    assert not present, f"transport-failure error carries request URL tokens {present}: {error}"
