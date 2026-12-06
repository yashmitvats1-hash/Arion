"""Round 5 (Issue #78 Phase B): an HTTP refusal message must not carry the
exact URL, because a redirect target can hold credentials in its query string.

Fresh-03 reported a HIGH-severity path where redirect-related HTTP errors
persist query/fragment values (PR #74). Reproduced here at the CAPABILITY
boundary, not at the durability boundary:

* `http.get` built its refusal messages with the raw target (`{target!r}`), so
  `CapabilityError` text contained `?token=...` verbatim;
* the engine's redaction pass masked it before it reached step.error and the
  event store, so the reported *persistence* did not reproduce - every
  consumer that sees the exception BEFORE that pass (operator traceback, a
  diagnostic sink, a supervisor log) still saw the secret.

The fix redacts at the source through `present_resource` (ADR-037): origin and
path stay, query and fragment are omitted. These tests pin both halves -
no secret, but still actionable.
"""
from __future__ import annotations

import json

import pytest

from arion.capabilities.http import (
    FakeTransport,
    HttpGetCapability,
    HttpResponse,
    UrlBoundary,
)
from arion.capabilities.registry import CapabilityError

SECRET = "SUPERSECRETTOKEN"
ALLOWED = "https://allowed.example.invalid"
INITIAL = f"{ALLOWED}/start?token={SECRET}#frag"


def _capability(routes) -> HttpGetCapability:
    return HttpGetCapability(transport=FakeTransport(routes=routes))


def _message(cap: HttpGetCapability, url: str) -> str:
    with pytest.raises(CapabilityError) as excinfo:
        cap.execute("get", {"url": url})
    return str(excinfo.value)


# --------------------------------------------------------------------------
# the defect: exact URL in a refusal message
# --------------------------------------------------------------------------


def test_redirect_escape_message_carries_no_query_or_fragment():
    cap = _capability({
        INITIAL: HttpResponse(
            status=302,
            headers={"location": f"https://evil.example.invalid/landing?token={SECRET}#frag"},
            body="",
        ),
    })
    text = _message(cap, INITIAL)

    assert SECRET not in text
    # positive control: the operator still learns WHICH target escaped
    assert "evil.example.invalid" in text
    assert "/landing" in text
    assert "query omitted" in text


def test_policy_boundary_rejection_message_carries_no_query():
    cap = _capability({
        INITIAL: HttpResponse(
            status=302,
            headers={"location": f"{ALLOWED}/next?token={SECRET}"},
            body="",
        ),
    })

    def deny_redirect(_initial, _target):
        return False

    from arion.capabilities.redirects import redirect_authorizer_scope

    with redirect_authorizer_scope(deny_redirect):
        text = _message(cap, INITIAL)

    assert SECRET not in text
    assert "rejected by the policy url boundary" in text
    assert "allowed.example.invalid" in text


def test_too_many_redirects_message_carries_no_query():
    routes = {}
    for hop in range(12):
        routes[f"{ALLOWED}/hop{hop}?token={SECRET}"] = HttpResponse(
            status=302,
            headers={"location": f"{ALLOWED}/hop{hop + 1}?token={SECRET}"},
            body="",
        )
    cap = _capability(routes)
    text = _message(cap, f"{ALLOWED}/hop0?token={SECRET}")

    assert SECRET not in text
    assert "too many redirects" in text


def test_malformed_url_message_carries_no_query():
    cap = _capability({})
    text = _message(cap, f"not-a-url?token={SECRET}")
    assert SECRET not in text


def test_transport_failure_message_carries_no_query():
    class Exploding:
        def get(self, url, timeout, max_bytes):
            raise OSError(f"connection reset while fetching {url}")

    cap = HttpGetCapability(transport=Exploding())
    text = _message(cap, f"{ALLOWED}/x?token={SECRET}")

    assert SECRET not in text
    assert "http get failed" in text


# --------------------------------------------------------------------------
# controls: redaction must not swallow the diagnosis
# --------------------------------------------------------------------------


def test_successful_fetch_still_reports_the_display_url():
    url = f"{ALLOWED}/data?token={SECRET}"
    cap = _capability({url: HttpResponse(status=200, headers={}, body="payload")})

    result = cap.execute("get", {"url": url})

    assert SECRET not in json.dumps(result)
    assert result["url"].startswith(ALLOWED)
    assert result["url_redacted"] is True


def test_url_boundary_still_denies_a_foreign_origin():
    boundary = UrlBoundary({ALLOWED})
    assert boundary.allows(f"{ALLOWED}/ok") is True
    assert boundary.allows("https://evil.example.invalid/x") is False
