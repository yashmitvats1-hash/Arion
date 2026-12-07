"""Agent 18 — isolated regression *proposal* for redirect-diagnostic secret persistence.

Ownership: `tests/independent/agent-18/` (uniquely owned by Agent 18).
Status: PROPOSED, NOT MERGED. Do not wire into shared gates; Agent 6/Agent 1
decide adoption. These tests are expected to FAIL on
`candidate/reliability-2026-12-05` @ `5c505a413de867d485a53ad8d66da5bd097cb9c2`
and to pass only after the fix.

Rationale (ADR-037): the exact query names, query values and fragments of a
resource URL belong to the EXECUTION record only. They must never appear in
step/task errors, audit details, scheduler work/events, episodic memory
failures, or reflections. Markers below are synthetic.

Run:
    PYTHONPATH=<frozen-tree> python -m pytest tests/independent/agent-18 -q
"""

from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path
from types import SimpleNamespace

import pytest

import arion as _arion

_EXPECTED = os.environ.get("ARION_EXPECT_SOURCE")
if _EXPECTED:  # harness-integrity guard: never attest the wrong source tree
    assert Path(_arion.__file__).resolve().is_relative_to(Path(_EXPECTED).resolve()), (
        f"imported arion from {_arion.__file__}, expected under {_EXPECTED}"
    )

from arion.bootstrap import build_engine
from arion.capabilities.http import FakeTransport, HttpGetCapability, HttpResponse, UrlBoundary
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy

A = "https://a18.example.invalid"
B = "https://a18b.example.invalid"
OFFLINE = SimpleNamespace(enabled=False, fallback_enabled=False, reflection_enabled=False)

DIAGNOSTIC_COLUMNS = {"error", "reason", "detail", "failures", "what_failed", "last_error"}


def _policy(origins):
    return ResourcePolicy(
        allowed_scopes={"http:get"},
        boundaries={"url": UrlBoundary(set(origins))},
        risk_deny={"high"},
        risk_approve={"medium"},
    )


def _run(tmp_path, tag, target, routes, policy_origins, cap_origins, transport=None):
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir(exist_ok=True)
    db = tmp_path / f"{tag}.db"
    jsonl = tmp_path / f"{tag}.jsonl"
    engine = build_engine(db, sandbox, jsonl_log=jsonl,
                          policy=_policy(policy_origins), model_config=OFFLINE)
    transport = transport or FakeTransport(routes)
    engine.registry.register(HttpGetCapability(
        transport=transport, allowed_origins=set(cap_origins)))
    try:
        goal = engine.submit_goal(f"fetch {target}")
        engine.run_goal(goal.id)
        task = engine.goal_manager.task_history(goal.id)[-1]
    finally:
        engine.close()
    return db, jsonl, task


def _leaks(db, jsonl, tokens, goal_text):
    """Return [(sink, column, marker)] for markers outside the goal echo."""
    leaks = []
    con = sqlite3.connect(db)
    try:
        tables = [r[0] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        for table in tables:
            cols = [r[1] for r in con.execute(f'PRAGMA table_info("{table}")').fetchall()]
            for row in con.execute(f'SELECT * FROM "{table}"').fetchall():
                for col, value in zip(cols, row):
                    if col not in DIAGNOSTIC_COLUMNS:
                        continue
                    text = str(value).replace(goal_text, "<goal>")
                    hits = [m for m in tokens if m in text]
                    if hits:
                        leaks.append((table, col, hits))
    finally:
        con.close()
    if jsonl.exists():
        for line in jsonl.read_text(errors="replace").splitlines():
            residual = line.replace(goal_text, "<goal>")
            hits = [m for m in tokens if m in residual]
            if hits:
                leaks.append(("<jsonl>", "line", hits))
    return leaks


def _case(tmp_path, tag, target, routes, policy_origins, cap_origins, *,
          qname, qvalue, fragment, transport=None):
    tokens = [qname, qvalue, fragment]
    db, jsonl, task = _run(tmp_path, tag, target, routes, policy_origins,
                           cap_origins, transport=transport)
    leaks = _leaks(db, jsonl, tokens, goal_text=f"fetch {target}")
    assert leaks == [], (
        f"{tag}: query name/value/fragment persisted outside the execution record: {leaks}\n"
        f"task.error={ (task.error or '')[:200]!r}"
    )


# --------------------------------------------------------------------------- #
# defect cases (expected to FAIL until fixed)
# --------------------------------------------------------------------------- #


def test_a18_s07a_capability_containment_escape_error_is_scrubbed(tmp_path):
    q, v, f = "a18s07akey", "A18_S07A_QSECRET", "A18_S07A_FRAGMENT"
    target = f"{A}/r"
    routes = {target: HttpResponse(302, {"location": f"{B}/data?{q}={v}#{f}"}, "")}
    _case(tmp_path, "s07a", target, routes, {A}, {A}, qname=q, qvalue=v, fragment=f)


def test_a18_s07b_policy_boundary_rejection_error_is_scrubbed(tmp_path):
    q, v, f = "a18s07bkey", "A18_S07B_QSECRET", "A18_S07B_FRAGMENT"
    target = f"{A}/r"
    routes = {target: HttpResponse(302, {"location": f"{B}/data?{q}={v}#{f}"}, "")}
    _case(tmp_path, "s07b", target, routes, {A}, {A, B}, qname=q, qvalue=v, fragment=f)


def test_a18_s08_redirect_limit_error_is_scrubbed(tmp_path):
    q, v, f = "a18s08key", "A18_S08_QSECRET", "A18_S08_FRAGMENT"
    loop = f"{A}/loop?{q}={v}#{f}"
    routes = {loop: HttpResponse(302, {"location": loop}, "")}
    _case(tmp_path, "s08", loop, routes, {A}, {A}, qname=q, qvalue=v, fragment=f)


def test_a18_s12_malformed_redirect_target_error_is_scrubbed(tmp_path):
    q, v, f = "a18s12key", "A18_S12_QSECRET", "A18_S12_FRAGMENT"
    target = f"{A}/r"
    routes = {target: HttpResponse(302, {"location": f"http://?{q}={v}#{f}"}, "")}
    _case(tmp_path, "s12", target, routes, {A}, {A, B}, qname=q, qvalue=v, fragment=f)


def test_a18_s10_transport_capability_error_is_scrubbed(tmp_path):
    q, v, f = "a18s10key", "A18_S10_QSECRET", "A18_S10_FRAGMENT"
    target = f"{A}/nope?{q}={v}#{f}"
    _case(tmp_path, "s10", target, {}, {A}, {A}, qname=q, qvalue=v, fragment=f)


def test_a18_s11_transport_exception_message_is_scrubbed(tmp_path):
    q, v, f = "a18s11key", "A18_S11_QSECRET", "A18_S11_FRAGMENT"

    class Boom:
        def __init__(self):
            self.calls = []

        def get(self, url, timeout, max_bytes):
            self.calls.append(url)
            raise RuntimeError(f"connection reset while reading {url}")

    target = f"{A}/x?{q}={v}#{f}"
    _case(tmp_path, "s11", target, {}, {A}, {A}, qname=q, qvalue=v, fragment=f,
          transport=Boom())


# --------------------------------------------------------------------------- #
# Round 6 (Issue #79 §2, P0 HTTP) additions
# --------------------------------------------------------------------------- #


def test_a18_s13_arbitrary_query_key_receipt_is_scrubbed(tmp_path):
    """The key is `receipt`, not token/secret/password: keyword regexes cannot pass."""
    q, v, f = "receipt", "A18_S13_RECEIPT_SECRET", "A18_S13_FRAGMENT"
    target = f"{A}/r"
    routes = {target: HttpResponse(302, {"location": f"{B}/data?{q}={v}#{f}"}, "")}
    _case(tmp_path, "s13", target, routes, {A}, {A, B}, qname=q, qvalue=v, fragment=f)


def test_a18_s14_userinfo_in_redirect_target_never_persists(tmp_path):
    q, v, f = "a18s14key", "A18_S14_QSECRET", "A18_S14_FRAGMENT"
    target = f"{A}/r"
    location = f"https://a18user:A18_USERINFO_SECRET@b.example.invalid/data?{q}={v}#{f}"
    routes = {target: HttpResponse(302, {"location": location}, "")}
    _case(tmp_path, "s14", target, routes, {A}, {A, B}, qname=q, qvalue=v, fragment=f)


def test_a18_s15_wrapped_oserror_carrying_the_url_is_scrubbed(tmp_path):
    q, v, f = "receipt", "A18_S15_RECEIPT_SECRET", "A18_S15_FRAGMENT"

    class Wrapped:
        def __init__(self):
            self.calls = []

        def get(self, url, timeout, max_bytes):
            self.calls.append(url)
            raise OSError(2, "No such file or directory", url)  # filename IS the url

    target = f"{A}/w?{q}={v}#{f}"
    _case(tmp_path, "s15", target, {}, {A}, {A}, qname=q, qvalue=v, fragment=f,
          transport=Wrapped())


def test_a18_s16_wrapped_exception_with_fragment_stripped_url_is_scrubbed(tmp_path):
    """Real transports strip the fragment before the request, so an exception
    usually embeds `scheme://host/path?query` and never the `#frag` form. An
    exact-string replacement of the original URL (which still has the fragment)
    misses it and leaves the query behind."""
    q, v, f = "receipt", "A18_S16_RECEIPT_SECRET", "A18_S16_FRAGMENT"

    class NoFragment:
        def __init__(self):
            self.calls = []

        def get(self, url, timeout, max_bytes):
            self.calls.append(url)
            raise RuntimeError(f"connection reset while reading {url.split('#')[0]}")

    target = f"{A}/y?{q}={v}#{f}"
    _case(tmp_path, "s16", target, {}, {A}, {A}, qname=q, qvalue=v, fragment=f,
          transport=NoFragment())


# --------------------------------------------------------------------------- #
# controls (must PASS both before and after the fix)
# --------------------------------------------------------------------------- #


def test_a18_s09_control_on_policy_success_keeps_url_out_of_diagnostics(tmp_path):
    q, v, f = "a18s09key", "A18_S09_QSECRET", "A18_S09_FRAGMENT"
    target = f"{A}/ok?{q}={v}#{f}"
    routes = {target: HttpResponse(200, {}, "OK_BODY")}
    _case(tmp_path, "s09", target, routes, {A}, {A}, qname=q, qvalue=v, fragment=f)


def test_a18_s09_control_goal_completes(tmp_path):
    q, v, f = "a18s09bkey", "A18_S09B_QSECRET", "A18_S09B_FRAGMENT"
    target = f"{A}/ok?{q}={v}#{f}"
    db, jsonl, task = _run(tmp_path, "s09b", target,
                           {target: HttpResponse(200, {}, "OK_BODY")}, {A}, {A})
    assert task.status.value == "completed"
    assert (task.steps[0].result or {}).get("body") == "OK_BODY"
    # the success result must not echo query/fragment either
    result_url = (task.steps[0].result or {}).get("url", "")
    assert v not in result_url and f not in result_url and q not in result_url


# --------------------------------------------------------------------------- #
# path containment regressions (PASS on the frozen candidate; guard against drift)
# --------------------------------------------------------------------------- #


def test_a18_git_metadata_append_refused(tmp_path):
    from arion.capabilities.append import FilesystemAppendCapability
    from arion.capabilities.registry import CapabilityError

    sandbox = tmp_path / "repo"
    (sandbox / ".git").mkdir(parents=True)
    (sandbox / ".git" / "config").write_text("[core]\n")
    cap = FilesystemAppendCapability(sandbox)
    with pytest.raises(CapabilityError, match="Git metadata"):
        cap.execute("append", {"path": ".git/config", "content": "[x]\n", "create": True})


def test_a18_git_metadata_write_refused(tmp_path):
    """No shipped end-to-end test asserts this today (only the `dirfs` helper is
    unit-tested); on `main@77dad38` this write succeeded with overwrite=True."""
    from arion.capabilities.registry import CapabilityError
    from arion.capabilities.write import FilesystemWriteCapability

    sandbox = tmp_path / "repo"
    (sandbox / ".git").mkdir(parents=True)
    (sandbox / ".git" / "config").write_text("[core]\n")
    cap = FilesystemWriteCapability(sandbox)
    with pytest.raises(CapabilityError, match="Git metadata"):
        cap.execute("write", {"path": ".git/config", "content": "[evil]\n",
                              "overwrite": True})
    assert (sandbox / ".git" / "config").read_text() == "[core]\n"


def test_a18_symlink_escape_blocked_with_fresh_target(tmp_path):
    """F19-10 fix: create the target inside the test, never through the fixture.

    The shipped `tests/test_capabilities.py::test_escape_via_symlink_blocked`
    re-creates a link the `sandbox` fixture already made, so `FileExistsError`
    (an `OSError`) is converted into a skip. This version proves symlink
    creation works in the same environment before asserting containment.
    """
    from arion.capabilities.filesystem import FilesystemReadCapability
    from arion.capabilities.registry import CapabilityError

    sandbox = tmp_path / "repo"
    sandbox.mkdir()
    outside = tmp_path / "outside.txt"
    outside.write_text("OUTSIDE_SECRET")

    link = sandbox / "a18_fresh_escape_link.txt"
    try:
        link.symlink_to(outside)
    except OSError as exc:  # only skip if the platform truly cannot symlink
        pytest.skip(f"symlink unsupported here: {exc}")
    assert os.path.islink(link)  # positive control: the link really exists

    cap = FilesystemReadCapability(sandbox)
    with pytest.raises(CapabilityError):
        cap.execute("read", {"path": "a18_fresh_escape_link.txt"})
    assert outside.read_text() == "OUTSIDE_SECRET"
