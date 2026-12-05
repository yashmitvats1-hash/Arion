"""F08: every redirect hop must satisfy the POLICY url boundary (issue #22).

`http.get` enforced redirect containment only against its own
`allowed_origins`; the authorization layer's `UrlBoundary` was consulted for
the initial URL only.  With a capability allowlist wider than the policy
allowlist, a redirect from an allowed origin to an off-policy origin was
followed and the goal completed with off-policy content.

These tests pin the per-hop policy check: the engine binds an authorizer for
the duration of one capability invocation, the capability consults it before
fetching a hop, the binding is per-thread (no cross-invocation leakage), and
anything it cannot decide fails closed.
"""

from __future__ import annotations

import threading
from contextlib import closing
from types import SimpleNamespace

import pytest

from arion.bootstrap import build_engine
from arion.capabilities.http import (
    FakeTransport,
    HttpGetCapability,
    HttpResponse,
    UrlBoundary,
)
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy

OFFLINE = SimpleNamespace(enabled=False, fallback_enabled=False, reflection_enabled=False)
A = "https://a.example.invalid"
B = "https://b.example.invalid"
C = "https://c.example.invalid"


def _policy(origins):
    return ResourcePolicy(
        allowed_scopes={"filesystem:read", "git:read", "http:get"},
        boundaries={
            "filesystem:path": RelativePathBoundary(),
            "url": UrlBoundary(set(origins)),
        },
        risk_deny={"high"},
        risk_approve={"medium"},
    )


def _engine(tmp_path, policy, transport, capability_origins):
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir(exist_ok=True)
    engine = build_engine(
        tmp_path / "f08.db", sandbox, policy=policy, model_config=OFFLINE,
    )
    engine.registry.register(HttpGetCapability(
        transport=transport, allowed_origins=set(capability_origins),
    ))
    return engine


def _routes():
    return {
        f"{A}/start": HttpResponse(status=302, headers={"location": f"{B}/data"}, body=""),
        f"{B}/data": HttpResponse(status=200, body="OFF_POLICY_BODY"),
        f"{A}/same": HttpResponse(status=301, headers={"location": f"{A}/final"}, body=""),
        f"{A}/final": HttpResponse(status=200, body="ON_POLICY_BODY"),
        f"{B}/hop": HttpResponse(status=302, headers={"location": f"{C}/deep"}, body=""),
        f"{C}/deep": HttpResponse(status=200, body="DEEP_OFF_POLICY"),
    }


# --------------------------------------------------------------------------
# the binding
# --------------------------------------------------------------------------


def test_scope_binds_and_restores_the_authorizer():
    from arion.capabilities.redirects import (
        current_redirect_authorizer,
        redirect_authorizer_scope,
    )

    assert current_redirect_authorizer() is None

    def allow(initial, target):
        return True

    with redirect_authorizer_scope(allow):
        assert current_redirect_authorizer() is allow
        with redirect_authorizer_scope(None):
            assert current_redirect_authorizer() is None
        assert current_redirect_authorizer() is allow
    assert current_redirect_authorizer() is None


def test_authorizer_rejection_is_raised_before_the_hop_is_fetched():
    from arion.capabilities.redirects import redirect_authorizer_scope

    transport = FakeTransport(_routes())
    capability = HttpGetCapability(transport=transport, allowed_origins={A, B})
    seen: list[tuple[str, str]] = []

    def deny(initial, target):
        seen.append((initial, target))
        return False

    with redirect_authorizer_scope(deny):
        with pytest.raises(Exception, match="policy url boundary"):
            capability.execute("get", {"url": f"{A}/start"})
    assert seen == [(f"{A}/start", f"{B}/data")]
    assert transport.calls == [f"{A}/start"]  # the off-policy hop never happened


def test_authorizer_approval_lets_the_capability_containment_decide():
    from arion.capabilities.redirects import redirect_authorizer_scope

    transport = FakeTransport(_routes())
    capability = HttpGetCapability(transport=transport, allowed_origins={A, B})
    with redirect_authorizer_scope(lambda initial, target: True):
        result = capability.execute("get", {"url": f"{A}/start"})
    assert result["status"] == 200
    assert result["body"] == "OFF_POLICY_BODY"


def test_without_an_authorizer_the_capability_behaviour_is_unchanged():
    """Capability-level containment still applies when nothing is bound."""
    transport = FakeTransport(_routes())
    capability = HttpGetCapability(transport=transport, allowed_origins={A})
    with pytest.raises(Exception, match="redirect escaped allowed origin"):
        capability.execute("get", {"url": f"{A}/start"})
    assert transport.calls == [f"{A}/start"]


def test_bindings_do_not_leak_across_threads():
    from arion.capabilities.redirects import redirect_authorizer_scope

    transport = FakeTransport(_routes())
    results: dict[str, str] = {}
    barrier = threading.Barrier(2)

    def run(name, verdict):
        capability = HttpGetCapability(transport=transport, allowed_origins={A, B})
        with redirect_authorizer_scope(lambda initial, target: verdict):
            barrier.wait()
            try:
                capability.execute("get", {"url": f"{A}/start"})
                results[name] = "fetched"
            except Exception as exc:
                results[name] = str(exc)

    threads = [
        threading.Thread(target=run, args=("allow", True)),
        threading.Thread(target=run, args=("deny", False)),
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert results["allow"] == "fetched"
    assert "policy url boundary" in results["deny"]


# --------------------------------------------------------------------------
# the engine-side authorizer
# --------------------------------------------------------------------------


def test_engine_authorizer_uses_the_live_policy_boundary(tmp_path):
    engine = _engine(tmp_path, _policy({A}), FakeTransport({}), {A, B})
    try:
        authorize = engine._redirect_authorizer()
        assert authorize(f"{A}/start", f"{A}/final") is True
        assert authorize(f"{A}/start", f"{B}/data") is False
        assert authorize(f"{A}/start", "not a url") is False
        # the LIVE policy decides: a reconfigured boundary is honoured at once
        engine.policy.boundaries["url"] = UrlBoundary({A, B})
        assert authorize(f"{A}/start", f"{B}/data") is True
    finally:
        engine.close()


@pytest.mark.parametrize("policy", [
    SimpleNamespace(),                              # no boundaries at all
    SimpleNamespace(boundaries={}),                 # no url boundary
    SimpleNamespace(boundaries={"url": object()}),  # boundary without allows
])
def test_engine_authorizer_fails_closed_without_a_usable_boundary(tmp_path, policy):
    engine = _engine(tmp_path, _policy({A}), FakeTransport({}), {A, B})
    try:
        engine.policy = policy
        assert engine._redirect_authorizer()(f"{A}/start", f"{A}/final") is False
    finally:
        engine.close()


def test_engine_authorizer_fails_closed_when_the_boundary_raises(tmp_path):
    class Exploding:
        def allows(self, resource):
            raise RuntimeError("boundary unavailable")

    engine = _engine(tmp_path, _policy({A}), FakeTransport({}), {A, B})
    try:
        engine.policy.boundaries["url"] = Exploding()
        assert engine._redirect_authorizer()(f"{A}/start", f"{A}/final") is False
    finally:
        engine.close()


# --------------------------------------------------------------------------
# end to end
# --------------------------------------------------------------------------


def test_off_policy_redirect_is_refused_end_to_end(tmp_path):
    """The issue-#22 repro: policy allows origin A, the capability's own
    allowlist is wider, and A redirects to B."""
    transport = FakeTransport(_routes())
    engine = _engine(tmp_path, _policy({A}), transport, {A, B})
    try:
        goal = engine.submit_goal(f"fetch {A}/start")
        final = engine.run_goal(goal.id)
        assert final.status.value != "completed"
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert task.status.value == "failed"
        assert "policy url boundary" in (task.error or "")
        assert f"{B}/data" not in transport.calls
        assert f"{B}/data" not in (task.steps[0].result or {}).get("url", "")
    finally:
        engine.close()


def test_on_policy_redirect_is_followed(tmp_path):
    transport = FakeTransport(_routes())
    engine = _engine(tmp_path, _policy({A}), transport, {A})
    try:
        goal = engine.submit_goal(f"fetch {A}/same")
        final = engine.run_goal(goal.id)
        assert final.status.value == "completed"
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert task.steps[0].result["body"] == "ON_POLICY_BODY"
        assert transport.calls == [f"{A}/same", f"{A}/final"]
    finally:
        engine.close()


def test_policy_allowing_both_origins_follows_the_hop(tmp_path):
    transport = FakeTransport(_routes())
    engine = _engine(tmp_path, _policy({A, B}), transport, {A, B})
    try:
        goal = engine.submit_goal(f"fetch {A}/start")
        final = engine.run_goal(goal.id)
        assert final.status.value == "completed"
        assert f"{B}/data" in transport.calls
    finally:
        engine.close()


def test_every_hop_is_checked_not_only_the_first(tmp_path):
    """A -> B (allowed) -> C (not allowed): the second hop is refused."""
    transport = FakeTransport(_routes())
    engine = _engine(tmp_path, _policy({A, B}), transport, {A, B, C})
    try:
        goal = engine.submit_goal(f"fetch {B}/hop")
        final = engine.run_goal(goal.id)
        assert final.status.value != "completed"
        assert f"{C}/deep" not in transport.calls
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert "policy url boundary" in (task.error or "")
    finally:
        engine.close()
