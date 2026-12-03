"""F09: the provider transport must READ BOUNDED (issue #22).

`OpenAICompatModelRouter` enforced `max_response_bytes` only after
`resp.read()` had already materialised the whole provider body, so one
oversize or endless response exhausted memory; and with retries configured an
injected transport could return an oversize body on every attempt, so every
attempt was unbounded.

These tests pin the bound at the read (at most `max_response_bytes + 1`
bytes are ever pulled), the typed deterministic rejection on every path
(2xx, 5xx, 429, transport error), and that an oversize body is never retried.
"""

from __future__ import annotations

import io
import urllib.error
import urllib.request

import pytest

from arion.intelligence.errors import (
    MalformedProviderResponseError,
    ProviderRateLimitError,
    ProviderUnavailableError,
)
from arion.intelligence.providers import openai_compat
from arion.intelligence.providers.openai_compat import OpenAICompatModelRouter

MAX = 64


class EndlessBody(io.RawIOBase):
    """An HTTP body that never ends; only a bounded read returns."""

    status = 200
    headers: dict[str, str] = {}

    def __init__(self):
        self.reads: list[int | None] = []

    def readable(self):
        return True

    def read(self, n=None):
        self.reads.append(n)
        if n is None:
            raise AssertionError("unbounded read() of an endless provider body")
        return b"x" * n

    def readinto(self, b):
        self.reads.append(len(b))
        b[:] = b"x" * len(b)
        return len(b)

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class FixedBody(io.RawIOBase):
    status = 200
    headers: dict[str, str] = {}

    def __init__(self, payload: bytes):
        self._payload = payload
        self.reads: list[int | None] = []
        self._offset = 0

    def readable(self):
        return True

    def read(self, n=None):
        self.reads.append(n)
        if n is None:
            data, self._offset = self._payload[self._offset:], len(self._payload)
            return data
        data = self._payload[self._offset:self._offset + n]
        self._offset += len(data)
        return data

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


@pytest.fixture
def urlopen(monkeypatch):
    """Capture the response object the default transport receives."""
    holder: dict[str, object] = {}

    def fake(req, timeout=None):
        holder["request"] = req
        holder["timeout"] = timeout
        holder["response"] = holder["factory"]()
        return holder["response"]

    monkeypatch.setattr(openai_compat.urllib.request, "urlopen", fake)
    return holder


def _router(**kwargs):
    return OpenAICompatModelRouter(api_key="", max_response_bytes=MAX, **kwargs)


# --------------------------------------------------------------------------
# the read bound
# --------------------------------------------------------------------------


def test_default_transport_reads_at_most_the_bound_plus_one(urlopen):
    urlopen["factory"] = lambda: EndlessBody()
    with pytest.raises(MalformedProviderResponseError):
        _router(max_retries=0)._chat({"messages": []})
    response = urlopen["response"]
    assert response.reads == [MAX + 1]  # bounded, never read(None)


def test_read_bound_uses_the_configured_max_not_the_module_default(urlopen):
    urlopen["factory"] = lambda: EndlessBody()
    with pytest.raises(MalformedProviderResponseError):
        _router(max_retries=0)._chat({"messages": []})
    assert urlopen["response"].reads == [65]


def test_body_exactly_at_the_bound_is_accepted(urlopen):
    payload = b'{"ok":"' + b"y" * (MAX - 9) + b'"}'
    assert len(payload) == MAX
    urlopen["factory"] = lambda: FixedBody(payload)
    assert _router(max_retries=0)._chat({"messages": []}) == {"ok": "y" * (MAX - 9)}


def test_body_one_byte_over_the_bound_is_rejected(urlopen):
    payload = b"x" * (MAX + 1)
    urlopen["factory"] = lambda: FixedBody(payload)
    with pytest.raises(MalformedProviderResponseError, match="exceeds maximum size"):
        _router(max_retries=0)._chat({"messages": []})
    assert urlopen["response"].reads == [MAX + 1]


def test_oversize_error_reports_the_bounded_figure_only(urlopen):
    urlopen["factory"] = lambda: EndlessBody()
    with pytest.raises(MalformedProviderResponseError) as excinfo:
        _router(max_retries=0)._chat({"messages": []})
    text = str(excinfo.value)
    assert f"({MAX + 1} bytes > {MAX})" in text
    assert "x" * 8 not in text  # no body content leaks into the error


def test_multibyte_cut_at_the_bound_still_rejects(urlopen):
    """The cut may land inside a multibyte character; the oversize signal
    must survive the decode."""
    urlopen["factory"] = lambda: FixedBody("é".encode("utf-8") * (MAX + 1))
    with pytest.raises(MalformedProviderResponseError, match="exceeds maximum size"):
        _router(max_retries=0)._chat({"messages": []})


def test_non_json_but_within_the_bound_is_still_malformed(urlopen):
    urlopen["factory"] = lambda: FixedBody(b"not json")
    with pytest.raises(MalformedProviderResponseError, match="malformed JSON"):
        _router(max_retries=0)._chat({"messages": []})


# --------------------------------------------------------------------------
# oversize is deterministic on every path - never retried
# --------------------------------------------------------------------------


def test_oversize_is_never_retried(urlopen):
    calls = []

    def factory():
        calls.append(1)
        return EndlessBody()

    urlopen["factory"] = factory
    router = _router(max_retries=3, retry_backoff_base=0.001, retry_backoff_max=0.001,
                     sleep=lambda _seconds: None)
    with pytest.raises(MalformedProviderResponseError):
        router._chat({"messages": []})
    assert len(calls) == 1


def test_injected_transport_oversize_is_rejected_before_any_retry():
    calls = []

    def transport(url, headers, body):
        calls.append(url)
        return 200, "x" * (MAX + 1)

    router = _router(transport=transport, max_retries=3, retry_backoff_base=0.001,
                     retry_backoff_max=0.001, sleep=lambda _seconds: None)
    with pytest.raises(MalformedProviderResponseError, match="exceeds maximum size"):
        router._chat({"messages": []})
    assert len(calls) == 1


def test_injected_transport_oversize_on_a_retryable_status_is_rejected():
    """A 5xx body is normally retried and its text dropped; an oversize one
    must still be refused deterministically rather than read again."""
    calls = []

    def transport(url, headers, body):
        calls.append(url)
        return 503, "x" * (MAX * 4)

    router = _router(transport=transport, max_retries=2, retry_backoff_base=0.001,
                     retry_backoff_max=0.001, sleep=lambda _seconds: None)
    with pytest.raises(MalformedProviderResponseError):
        router._chat({"messages": []})
    assert len(calls) == 1


def test_injected_transport_non_text_body_fails_closed():
    router = _router(transport=lambda url, headers, body: (200, object()), max_retries=0)
    with pytest.raises(MalformedProviderResponseError, match="exceeds maximum size"):
        router._chat({"messages": []})


def test_injected_transport_within_the_bound_is_unaffected():
    payload = '{"choices":[{"message":{"content":"{}"}}]}'
    assert len(payload) <= MAX
    router = _router(transport=lambda url, headers, body: (200, payload), max_retries=0)
    assert router.generate("hi") == "{}"


def test_injected_transport_retryable_status_still_retries():
    statuses = [503, 503, 200]
    calls = []

    def transport(url, headers, body):
        calls.append(1)
        return statuses[min(len(calls) - 1, 2)], '{"ok":1}'

    router = _router(transport=transport, max_retries=3, retry_backoff_base=0.001,
                     retry_backoff_max=0.001, sleep=lambda _seconds: None)
    assert router._chat({"messages": []}) == {"ok": 1}
    assert len(calls) == 3


def test_injected_transport_rate_limit_still_raises_rate_limit():
    def transport(url, headers, body):
        raise ProviderRateLimitError("429", retry_after_seconds=0.001)

    router = _router(transport=transport, max_retries=0)
    with pytest.raises(ProviderRateLimitError):
        router._chat({"messages": []})


def test_transport_oserror_still_becomes_provider_unavailable(urlopen):
    def factory():
        raise OSError("connection reset")

    urlopen["factory"] = factory
    with pytest.raises(ProviderUnavailableError):
        _router(max_retries=0)._chat({"messages": []})


# --------------------------------------------------------------------------
# non-2xx default transport paths are unchanged
# --------------------------------------------------------------------------


def test_http_error_body_is_never_read(urlopen):
    class Exploding:
        def read(self, n=None):
            raise AssertionError("error body must not be read")

        def close(self):
            pass

    def fake(req, timeout=None):
        raise urllib.error.HTTPError(
            req.full_url, 500, "boom", {}, Exploding(),
        )

    original = openai_compat.urllib.request.urlopen
    openai_compat.urllib.request.urlopen = fake
    try:
        with pytest.raises(ProviderUnavailableError, match="HTTP 500"):
            _router(max_retries=0)._chat({"messages": []})
    finally:
        openai_compat.urllib.request.urlopen = original


def test_http_429_still_maps_to_rate_limit():
    def fake(req, timeout=None):
        raise urllib.error.HTTPError(req.full_url, 429, "slow down", {}, io.BytesIO(b""))

    original = openai_compat.urllib.request.urlopen
    openai_compat.urllib.request.urlopen = fake
    try:
        with pytest.raises(ProviderRateLimitError):
            _router(max_retries=0)._chat({"messages": []})
    finally:
        openai_compat.urllib.request.urlopen = original


def test_default_transport_bound_argument_is_honoured_directly(urlopen):
    """The bound is a parameter, not a hard-coded default: a direct caller
    that passes its own value gets exactly that many bytes plus one."""
    urlopen["factory"] = lambda: EndlessBody()
    status, text = openai_compat._default_transport(
        "https://x.invalid", {}, "{}", timeout=1.0, max_bytes=16,
    )
    assert urlopen["response"].reads == [17]
    assert status == 200 and len(text) == 17  # oversize signal survives the decode
