"""Per-hop authorization for redirect-following capabilities (issue #22 F08).

Boundary enforcement belongs to the authorization layer, but a redirect hop
is a NEW resource that only the capability sees before it is fetched: by the
time a result is returned the off-policy request has already happened.  The
capability therefore needs a decision at hop time.

This module carries that decision without coupling the capability to a policy
object: the orchestrator binds an authorizer for the duration of ONE
capability invocation through `redirect_authorizer_scope`, and the capability
consults it for every hop.  The binding lives in a ContextVar, so concurrent
invocations in different worker threads never see each other's authorizer and
the capability instance is never mutated.

An authorizer is `callable(initial_url: str, target_url: str) -> bool`.
When no authorizer is bound the capability keeps its own containment
behaviour; when one is bound, a hop it rejects is never fetched.
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from typing import Callable, Iterator

RedirectAuthorizer = Callable[[str, str], bool]

_REDIRECT_AUTHORIZER: ContextVar[RedirectAuthorizer | None] = ContextVar(
    "arion_redirect_authorizer", default=None,
)


@contextmanager
def redirect_authorizer_scope(authorizer: RedirectAuthorizer | None) -> Iterator[None]:
    """Bind `authorizer` for the duration of one capability invocation."""
    token = _REDIRECT_AUTHORIZER.set(authorizer)
    try:
        yield
    finally:
        _REDIRECT_AUTHORIZER.reset(token)


def current_redirect_authorizer() -> RedirectAuthorizer | None:
    """The authorizer bound for the current invocation, if any."""
    return _REDIRECT_AUTHORIZER.get()
