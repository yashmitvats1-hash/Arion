"""Round 6 (Issue #79 P0) - no URL query, fragment or userinfo in error text.

Reproduced on `81c013c` (candidate `5c505a4` + the Round 5 retry patch) with the
gates owned by Fresh-03 (s07a/s07b/s08/s09/s10), Agent 18 (A18-R5-01/02) and
Agent 22 (A22R5-01..10): a redirect refusal, a transport exception and a
re-raised ``CapabilityError`` each carried the exact request or redirect URL -
arbitrary query names, values, fragments - into the capability's own error text
and into every durable sink.

This module is the focused regression for the two boundaries that were fixed:

* ``arion.capabilities.http.HttpGetCapability.execute`` scrubs every exception
  that leaves it and drops the cause chain;
* ``ArionEngine._execute_step`` scrubs capability error text before it can
  reach a retry event, a task error, a scheduler record, an audit event, an
  episode or a reflection.

The control is a URL whose query parameter is NOT a credential keyword
(``receipt=``), because the defect was that only keyword regexes were applied.
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import arion  # noqa: E402

from arion.bootstrap import build_engine  # noqa: E402
from arion.capabilities.http import (  # noqa: E402
    FakeTransport, HttpGetCapability, HttpResponse, UrlBoundary,
)
from arion.capabilities.redirects import redirect_authorizer_scope  # noqa: E402
from arion.capabilities.registry import (  # noqa: E402
    ActionSpec, CapabilityError, ResourceRole,
)
from arion.intelligence.router import DeterministicRouter  # noqa: E402
from arion.observability.error_boundary import sanitize_error_text  # noqa: E402
from arion.orchestration.authz import (  # noqa: E402
    AutoApproveHandler, RelativePathBoundary, ResourcePolicy,
)
from arion import resource_identifiers as _resource_identifiers  # noqa: E402

# Resolved at import time so this module still COLLECTS on a tree without the
# remediation: the boundary tests below then run and fail there, which is the
# negative control for the change.
scrub_url_tokens = getattr(_resource_identifiers, "scrub_url_tokens", None)
from arion.state.models import PlanStep, VerificationPolicy  # noqa: E402

OFFLINE = SimpleNamespace(enabled=False, fallback_enabled=False, reflection_enabled=False)
ALLOWED = "https://allowed.example"
QNAME, QVAL, FRAG = "r6receipt", "R6_QUERY_VALUE", "R6_FRAGMENT"
TOKENS = (QNAME, QVAL, FRAG)
SECRET_URL = f"{ALLOWED}/fetch?{QNAME}={QVAL}#{FRAG}"
USER, PASSWORD = "R6_USER", "R6_PASSWORD"


# --------------------------------------------------------------------------- #
# 1. the scrub itself
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("raw, expected", [
    (f"failed for {SECRET_URL}",
     f"failed for {ALLOWED}/fetch?[query omitted]#[fragment omitted]"),
    (f"failed for '{SECRET_URL}' (initial '{ALLOWED}')",
     f"failed for '{ALLOWED}/fetch?[query omitted]#[fragment omitted]' (initial '{ALLOWED}')"),
    (f"https://user:pw@host.example/p?{QNAME}={QVAL}#f",
     "https://host.example/p?[query omitted]#[fragment omitted]"),
    (f"see ({SECRET_URL}).",
     f"see ({ALLOWED}/fetch?[query omitted]#[fragment omitted])."),
    (f"{ALLOWED}/a?x=1,https://user:pw@other.example/b?y=2",
     f"{ALLOWED}/a?[query omitted],https://other.example/b?[query omitted]"),
    ("HTTPS://Host.Example:8443/p?X-Amz-Credential=ABC#frag",
     "https://host.example:8443/p?[query omitted]#[fragment omitted]"),
    (f"malformed 'http://?{QNAME}={QVAL}#{FRAG}'",
     "malformed 'url:[invalid resource]'"),
    (f"prefix{SECRET_URL}", f"prefix{ALLOWED}/fetch?[query omitted]#[fragment omitted]"),
])
def test_scrub_url_tokens_reduces_every_url_token(raw, expected):
    assert scrub_url_tokens is not None, (
        "arion.resource_identifiers does not expose scrub_url_tokens")
    assert scrub_url_tokens(raw) == expected
    # The engine boundary runs after the capability boundary: a second pass
    # must neither change nor split an already-reduced token.
    assert scrub_url_tokens(expected) == expected


@pytest.mark.parametrize("name", ["receipt", "sig", "X-Amz-Credential", "a", "token"])
def test_scrub_does_not_depend_on_the_parameter_name(name):
    assert scrub_url_tokens is not None, (
        "arion.resource_identifiers does not expose scrub_url_tokens")
    scrubbed = scrub_url_tokens(f"{ALLOWED}/p?{name}={QVAL}#{FRAG}")
    assert QVAL not in scrubbed and FRAG not in scrubbed
    assert scrubbed == f"{ALLOWED}/p?[query omitted]#[fragment omitted]"


def test_scrub_does_not_leave_the_tail_of_a_quoted_query_value_behind():
    """A delimiter inside a query value must not end the token."""
    scrubbed = scrub_url_tokens(f"GET '{ALLOWED}/p?{QNAME}=A'B' failed")
    assert scrubbed == f"GET '{ALLOWED}/p?[query omitted]' failed"
    assert "A'B" not in scrubbed
    assert scrub_url_tokens(scrubbed) == scrubbed


def test_scrub_keeps_non_url_text_and_bounds_nothing_else():
    assert scrub_url_tokens is not None, (
        "arion.resource_identifiers does not expose scrub_url_tokens")
    text = "no urls here: token=abc secret=def, file=/tmp/x?y=1"
    assert scrub_url_tokens(text) == text
    assert scrub_url_tokens(12345) == "12345"


# --------------------------------------------------------------------------- #
# 2. the capability boundary (no engine involved)
# --------------------------------------------------------------------------- #


def _direct_error(url, routes, *, allowed_origins, authorizer=None, transport=None):
    capability = HttpGetCapability(
        transport=transport if transport is not None else FakeTransport(routes),
        allowed_origins=set(allowed_origins))
    with pytest.raises(CapabilityError) as raised:
        if authorizer is None:
            capability.execute("get", {"url": url})
        else:
            with redirect_authorizer_scope(authorizer):
                capability.execute("get", {"url": url})
    return raised.value


def _assert_no_tokens(error: str) -> None:
    present = [token for token in TOKENS if token in error]
    assert not present, f"capability error carries raw URL tokens {present}: {error}"


def test_capability_scrubs_containment_escape():
    target = f"https://evil.example/collect?{QNAME}={QVAL}#{FRAG}"
    error = str(_direct_error(
        f"{ALLOWED}/start",
        {f"{ALLOWED}/start": HttpResponse(status=302, headers={"location": target}, body="")},
        allowed_origins={ALLOWED}))
    assert "redirect escaped allowed origin" in error
    assert "evil.example/collect" in error, "the refused target must stay diagnosable"
    _assert_no_tokens(error)


def test_capability_scrubs_policy_boundary_refusal():
    target = f"https://cdn.example/asset?{QNAME}={QVAL}#{FRAG}"
    error = str(_direct_error(
        f"{ALLOWED}/start",
        {f"{ALLOWED}/start": HttpResponse(status=302, headers={"location": target}, body="")},
        allowed_origins={ALLOWED, "https://cdn.example"},
        authorizer=lambda initial, hop: False))
    assert "policy url boundary" in error
    _assert_no_tokens(error)


def test_capability_scrubs_redirect_limit():
    error = str(_direct_error(
        SECRET_URL,
        {SECRET_URL: HttpResponse(status=302, headers={"location": "/loop"}, body=""),
         f"{ALLOWED}/loop": HttpResponse(status=302, headers={"location": "/loop"}, body="")},
        allowed_origins={ALLOWED}))
    assert "too many redirects" in error
    _assert_no_tokens(error)


def test_capability_scrubs_malformed_url_that_is_not_a_url_token():
    error = str(_direct_error(f"not-a-url?{QNAME}={QVAL}#{FRAG}", {}, allowed_origins={ALLOWED}))
    assert "malformed URL" in error
    assert "not-a-url" in error, "the malformed head must stay diagnosable"
    _assert_no_tokens(error)


def test_capability_scrubs_reraised_transport_capability_error():
    """The shipped FakeTransport raises ``no route for {url}``; the capability
    used to re-raise it verbatim."""
    error = str(_direct_error(SECRET_URL, {}, allowed_origins={ALLOWED}))
    assert "no route for" in error
    _assert_no_tokens(error)


def test_capability_scrubs_wrapped_transport_exception_and_drops_the_cause():
    class _UrlEchoingTransport:
        def __init__(self):
            self.calls = []

        def get(self, url, timeout, max_bytes):
            self.calls.append(url)
            raise OSError(f"connection reset while fetching {url}")

    transport = _UrlEchoingTransport()
    exc = _direct_error(SECRET_URL, {}, allowed_origins={ALLOWED}, transport=transport)
    error = str(exc)
    assert "http get failed" in error and "connection reset" in error
    _assert_no_tokens(error)
    # a traceback - or anything walking the chain - must not be able to
    # recover the raw message
    assert exc.__cause__ is None
    assert exc.__context__ is None
    assert transport.calls == [SECRET_URL], "execution still used the exact URL"


# --------------------------------------------------------------------------- #
# 3. the engine boundary and the durable sinks
# --------------------------------------------------------------------------- #


class _FixedPlanner:
    last_source = "deterministic"
    last_transformation = None

    def __init__(self, steps, required):
        self._steps = steps
        self._required = set(required)

    def plan(self, goal_description, task_id, registry, context=None):
        import copy
        return copy.deepcopy(self._steps)

    def required_capabilities(self, goal_description):
        return set(self._required)


def _scan_sinks(db_path: Path, jsonl_path: Path, tokens=TOKENS) -> list[str]:
    leaks: list[str] = []
    if jsonl_path.exists():
        lines = [line for line in jsonl_path.read_text(encoding="utf-8").splitlines()
                 if line.strip() and any(token in line for token in tokens)]
        if lines:
            leaks.append(f"jsonl_log({len(lines)})")
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        tables = [row[0] for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")]
        for table in tables:
            if table == "sqlite_sequence":
                continue
            cols = [row[1] for row in conn.execute(f"PRAGMA table_info({table})")]
            for col in cols:
                if table in ("tasks", "checkpoints", "goal_plans") and col in (
                        "snapshot", "plan_summary", "params", "plan"):
                    continue
                where = " OR ".join(f"CAST({col} AS TEXT) LIKE ?" for _ in tokens)
                try:
                    count = conn.execute(
                        f"SELECT COUNT(*) FROM {table} WHERE {where}",
                        tuple(f"%{token}%" for token in tokens)).fetchone()[0]
                except sqlite3.OperationalError:
                    continue
                if count:
                    leaks.append(f"{table}.{col}({count})")
        for table, col in (("tasks", "snapshot"), ("checkpoints", "snapshot"),
                           ("goal_plans", "plan_summary")):
            if table not in tables:
                continue
            for (blob,) in conn.execute(f"SELECT {col} FROM {table}").fetchall():
                if not blob:
                    continue
                parsed = json.loads(blob)
                snaps = parsed if isinstance(parsed, list) else [parsed]
                errors = json.dumps([
                    {"task_error": snap.get("error") if isinstance(snap, dict) else None,
                     "step_errors": [step.get("error") for step in (snap.get("steps") or [snap])
                                     if isinstance(step, dict)]}
                    for snap in snaps])
                if any(token in errors for token in tokens):
                    leaks.append(f"{table}.error_fields")
                    break
    finally:
        conn.close()
    return leaks


def _http_engine(tmp_path: Path, url: str, routes, *, capability_origins, transport=None):
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir(parents=True, exist_ok=True)
    jsonl = tmp_path / "audit.jsonl"
    step = PlanStep(
        index=0, intent="fetch url", capability="http.get", action="get",
        scope="http:get", params={"url": url},
        verification=VerificationPolicy("http_status_ok", {"min": 200, "max": 299}))
    planner = _FixedPlanner([step], {"http.get"})
    engine = build_engine(
        db_path=tmp_path / "state.db", sandbox_root=sandbox, jsonl_log=jsonl,
        planner=planner, router=DeterministicRouter(planner),
        policy=ResourcePolicy(
            allowed_scopes={"filesystem:read", "http:get"},
            boundaries={"url": UrlBoundary({ALLOWED})},
            risk_deny={"high"}, risk_approve={"medium"}),
        approval_handler=AutoApproveHandler(), model_config=OFFLINE)
    engine.registry.register(HttpGetCapability(
        transport=transport if transport is not None else FakeTransport(routes),
        allowed_origins=set(capability_origins)))
    return engine, jsonl, sandbox


def _run(engine, description="r6 http scrub"):
    goal = engine.submit_goal(description)
    final = engine.run_goal(goal.id)
    tasks = engine.goal_manager.task_history(goal.id)
    return final, tasks


@pytest.mark.parametrize("mode", [
    "containment_escape", "policy_boundary", "redirect_limit",
    "malformed_target", "transport_capability_error", "transport_oserror",
])
def test_engine_sinks_have_no_url_query_or_fragment(tmp_path, mode):
    target = f"https://evil.example/collect?{QNAME}={QVAL}#{FRAG}"
    transport = None
    if mode == "containment_escape":
        url, routes, origins = f"{ALLOWED}/start", {
            f"{ALLOWED}/start": HttpResponse(status=302, headers={"location": target}, body="")}, {ALLOWED}
    elif mode == "policy_boundary":
        url, routes, origins = f"{ALLOWED}/start", {
            f"{ALLOWED}/start": HttpResponse(status=302, headers={"location": target}, body="")}, {
            ALLOWED, "https://evil.example"}
    elif mode == "redirect_limit":
        url, routes, origins = SECRET_URL, {
            SECRET_URL: HttpResponse(status=302, headers={"location": "/loop"}, body=""),
            f"{ALLOWED}/loop": HttpResponse(status=302, headers={"location": "/loop"}, body="")}, {ALLOWED}
    elif mode == "malformed_target":
        url, routes, origins = f"{ALLOWED}/start", {
            f"{ALLOWED}/start": HttpResponse(
                status=302, headers={"location": f"http://?{QNAME}={QVAL}#{FRAG}"}, body="")}, {ALLOWED}
    elif mode == "transport_capability_error":
        url, routes, origins = SECRET_URL, {}, {ALLOWED}
    else:
        class _OsErrorTransport(FakeTransport):
            def get(self, url, timeout, max_bytes):
                self.calls.append(url)
                raise OSError(f"dial failed for {url}")
        url, routes, origins, transport = SECRET_URL, {}, {ALLOWED}, _OsErrorTransport()

    engine, jsonl, _sandbox = _http_engine(
        tmp_path, url, routes, capability_origins=origins, transport=transport)
    try:
        final, tasks = _run(engine)
    finally:
        engine.close()
    assert final.status.value != "completed"
    assert tasks and all(task.status.value == "failed" for task in tasks)
    assert tasks[-1].steps[0].params["url"] == url, "execution params keep the exact URL"
    leaks = _scan_sinks(tmp_path / "state.db", jsonl)
    assert not leaks, f"{mode}: URL query/fragment persisted in non-execution sinks: {leaks}"
    # the diagnosis survives: the reason and the refused origin are still there
    assert tasks[-1].steps[0].error, "the step error must not be empty"


def test_http_200_control_is_unchanged(tmp_path):
    engine, jsonl, _sandbox = _http_engine(
        tmp_path, SECRET_URL, {SECRET_URL: HttpResponse(status=200, body='{"ok": true}')},
        capability_origins={ALLOWED})
    try:
        final, tasks = _run(engine)
    finally:
        engine.close()
    assert final.status.value == "completed"
    step = tasks[-1].steps[0]
    assert step.result["url"] == f"{ALLOWED}/fetch?[query omitted]#[fragment omitted]"
    assert step.params["url"] == SECRET_URL
    assert not _scan_sinks(tmp_path / "state.db", jsonl)


class _UrlBearingErrorCapability:
    """A capability that is NOT http.get and puts a URL in its exception."""

    name = "probe.url_error"
    description = "test-only capability that fails with URL-bearing text"

    def __init__(self, exc_factory):
        self.actions = [ActionSpec(
            name="run", description="fail with a URL in the message",
            required_scope="probe:read", risk="low", side_effects="read_only",
            default_verification={"policy": "non_empty"})]
        self._exc_factory = exc_factory
        self.calls = 0

    def execute(self, action, params):
        self.calls += 1
        raise self._exc_factory()


def _probe_engine(tmp_path: Path, exc_factory):
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir(parents=True, exist_ok=True)
    jsonl = tmp_path / "audit.jsonl"
    step = PlanStep(
        index=0, intent="probe", capability="probe.url_error", action="run",
        scope="probe:read", params={}, verification=VerificationPolicy("non_empty"))
    planner = _FixedPlanner([step], {"probe.url_error"})
    capability = _UrlBearingErrorCapability(exc_factory)
    engine = build_engine(
        db_path=tmp_path / "state.db", sandbox_root=sandbox, jsonl_log=jsonl,
        planner=planner, router=DeterministicRouter(planner),
        policy=ResourcePolicy(allowed_scopes={"probe:read"}, boundaries={},
                              risk_deny={"high"}, risk_approve={"medium"}),
        approval_handler=AutoApproveHandler(), model_config=OFFLINE)
    engine.registry.register(capability)
    return engine, jsonl, capability


@pytest.mark.parametrize("exc_factory", [
    lambda: CapabilityError(f"upstream rejected {SECRET_URL} with 403"),
    lambda: RuntimeError(f"unexpected: {SECRET_URL}"),
])
def test_engine_boundary_scrubs_any_capability_error(tmp_path, exc_factory):
    """The engine boundary does not depend on the capability scrubbing itself."""
    engine, jsonl, capability = _probe_engine(tmp_path, exc_factory)
    try:
        final, tasks = _run(engine, "r6 probe scrub")
    finally:
        engine.close()
    assert final.status.value != "completed"
    assert capability.calls >= 1
    leaks = _scan_sinks(tmp_path / "state.db", jsonl)
    assert not leaks, f"URL query/fragment persisted in non-execution sinks: {leaks}"
    error = tasks[-1].steps[0].error or ""
    assert f"{ALLOWED}/fetch" in error, f"origin and path must survive: {error!r}"
    assert "403" in error or "unexpected" in error, f"the reason must survive: {error!r}"


class _TwoRoleCapability:
    """``dest`` (filesystem) is the PRIMARY role, ``fetch`` (url) is not."""

    name = "probe.two_role"
    description = "test-only capability with a non-primary url resource role"

    def __init__(self):
        self.actions = [ActionSpec(
            name="run", description="probe two resource roles",
            required_scope="probe:read", risk="low", side_effects="read_only",
            idempotent=True, retry_safe=True, reversible=True,
            resources=[ResourceRole("dest", "filesystem:path"),
                       ResourceRole("fetch", "url")],
            default_verification={"policy": "non_empty"})]
        self.calls: list[dict] = []

    def execute(self, action, params):
        self.calls.append(dict(params))
        return {"ok": True, "dest": params.get("dest"), "fetch": params.get("fetch")}


def _two_role_engine(tmp_path: Path, fetch: str):
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir(parents=True, exist_ok=True)
    jsonl = tmp_path / "audit.jsonl"
    step = PlanStep(
        index=0, intent="probe", capability="probe.two_role", action="run",
        scope="probe:read", params={"dest": "b.txt", "fetch": fetch},
        verification=VerificationPolicy("non_empty"))
    planner = _FixedPlanner([step], {"probe.two_role"})
    capability = _TwoRoleCapability()
    engine = build_engine(
        db_path=tmp_path / "state.db", sandbox_root=sandbox, jsonl_log=jsonl,
        planner=planner, router=DeterministicRouter(planner),
        policy=ResourcePolicy(
            allowed_scopes={"probe:read"},
            boundaries={"filesystem:path": RelativePathBoundary(),
                        "url": UrlBoundary({ALLOWED})},
            risk_deny={"high"}, risk_approve={"medium"}),
        approval_handler=AutoApproveHandler(), model_config=OFFLINE)
    engine.registry.register(capability)
    return engine, jsonl, capability


def test_non_primary_url_role_denial_persists_no_userinfo(tmp_path):
    """Fresh-03 s06: the boundary denial of a NON-primary url role used to
    persist ``https://user:password@host/...`` in every non-execution sink."""
    engine, jsonl, capability = _two_role_engine(
        tmp_path, f"https://{USER}:{PASSWORD}@{ALLOWED.split('//', 1)[1]}/x")
    try:
        final, tasks = _run(engine, "r6 non-primary userinfo denial")
    finally:
        engine.close()
    assert final.status.value != "completed"
    assert tasks[-1].status.value == "failed"
    assert capability.calls == [], "the denial must happen before execution"
    leaks = _scan_sinks(tmp_path / "state.db", jsonl, tokens=(USER, PASSWORD))
    assert not leaks, f"userinfo persisted in non-execution sinks: {leaks}"
    error = tasks[-1].steps[0].error or ""
    assert "outside boundary" in error, f"the refusal reason must survive: {error!r}"


def test_non_primary_url_role_control_runs_and_leaks_no_query(tmp_path):
    """Positive control: the same role with an allowed URL runs once, and the
    exact URL stays an execution identifier only."""
    engine, jsonl, capability = _two_role_engine(tmp_path, SECRET_URL)
    try:
        final, tasks = _run(engine, "r6 non-primary url control")
    finally:
        engine.close()
    assert final.status.value == "completed"
    assert capability.calls == [{"dest": "b.txt", "fetch": SECRET_URL}]
    assert tasks[-1].steps[0].params["fetch"] == SECRET_URL
    leaks = _scan_sinks(tmp_path / "state.db", jsonl)
    assert not leaks, f"URL query/fragment persisted in non-execution sinks: {leaks}"


def test_sanitize_error_text_contract_is_unchanged():
    """Agent 22 A22R5-08: ``sanitize_error_text`` stays the keyword/bound
    control it was; the URL control lives at the two boundaries."""
    raw = f"redirect target rejected: '{SECRET_URL}' (initial '{ALLOWED}')"
    assert sanitize_error_text(raw, max_length=500) == raw
