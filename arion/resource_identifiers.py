"""Execution-independent resource presentation (ADR-037).

Exact identifiers stay in execution/recovery authority.  This module produces a
bounded display value and stable correlation fingerprint for audit, approval,
memory, cognition, and other destinations that must not execute the resource.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from urllib.parse import urlsplit, urlunsplit

MAX_RESOURCE_DISPLAY_CHARS = 300


def _one_line(value: str) -> str:
    return value.replace("\r", " ").replace("\n", " ").replace("\t", " ")


def _bound(value: str, limit: int = MAX_RESOURCE_DISPLAY_CHARS) -> str:
    if len(value) <= limit:
        return value
    if limit <= 3:
        return value[:limit]
    return value[: limit - 3] + "..."


def _fingerprint(kind: str | None, exact: str) -> str:
    material = f"{kind or ''}\0{exact}".encode("utf-8", errors="replace")
    return hashlib.sha256(material).hexdigest()


def _url_display(exact: str) -> str:
    try:
        parts = urlsplit(exact)
        scheme = (parts.scheme or "").lower()
        host = (parts.hostname or "").lower()
        if scheme not in ("http", "https") or not host:
            return "url:[invalid resource]"
        if ":" in host and not host.startswith("["):
            host = f"[{host}]"
        port = parts.port
        netloc = host + (f":{port}" if port is not None else "")
        display = urlunsplit((scheme, netloc, parts.path or "", "", ""))
        if parts.query:
            display += "?[query omitted]"
        if parts.fragment:
            display += "#[fragment omitted]"
        return display
    except (TypeError, ValueError):
        return "url:[invalid resource]"


@dataclass(frozen=True)
class ResourcePresentation:
    """Safe non-executable representation of one exact resource identifier."""

    kind: str | None
    display: str | None
    fingerprint: str | None
    redacted: bool

    def metadata(self) -> dict[str, object]:
        return {
            "resource": self.display,
            "resource_fingerprint": self.fingerprint,
            "resource_redacted": self.redacted,
        }


def present_resource(
    kind: str | None,
    exact: str | None,
) -> ResourcePresentation:
    """Build bounded display/correlation metadata without retaining ``exact``."""
    if exact is None:
        return ResourcePresentation(
            kind=kind,
            display=None,
            fingerprint=None,
            redacted=False,
        )
    if not isinstance(exact, str):
        raise TypeError("resource identifier must be a string or None")
    if kind == "url":
        display = _url_display(exact)
    else:
        display = _one_line(exact)
    display = _bound(display)
    return ResourcePresentation(
        kind=kind,
        display=display,
        fingerprint=_fingerprint(kind, exact),
        redacted=display != exact,
    )


def present_resource_reason(
    reason: str,
    kind: str | None,
    exact: str | None,
    *,
    max_chars: int = 500,
) -> str:
    """Replace an exact resource embedded in a reason with its display value.

    A reason is free text, so it can also embed a URL that is NOT ``exact``: a
    secondary resource role, a redirect hop, a transport string.  Issue #79 P0
    (Fresh-03 s06; Agent 18 A18-R5-01): every URL token in the reason is
    reduced to origin + path as well, so no query name, query value, fragment
    or userinfo can reach an audit event, a task error, a scheduler record, an
    approval mirror, an episode or a reflection.  The reason itself survives.
    """
    presentation = present_resource(kind, exact)
    value = _one_line(str(reason))
    if exact and presentation.display is not None:
        value = value.replace(exact, presentation.display)
    return _bound(scrub_url_tokens(value), max_chars)


# --------------------------------------------------------------------------- #
# URL tokens inside free-form diagnostic text
# --------------------------------------------------------------------------- #

# One absolute http(s) URL inside arbitrary text (an exception message, a repr,
# a policy reason, a transport string).  A token runs to the next whitespace or
# to a comma that is immediately followed by another URL (a comma-separated
# list stays readable).  Nothing else ends a token: a quote or a bracket inside
# a query value must not make the scanner leave the rest of that value behind.
# There is no look-behind either: a URL-like substring is rewritten wherever it
# appears, because over-scrubbing costs a few display characters while a missed
# token can carry a query value.
#
# The two display markers are the one exception to "whitespace ends a token":
# text that was already scrubbed must be recognised as ONE token, or a second
# pass would split it at the space inside ``[query omitted]``.
#
# This is deliberately NOT a secret scanner: EVERY URL is reduced to its origin
# and path, so the control never has to guess which query names are sensitive
# (Issue #79 P0; Fresh-03 F03-07; Agent 18 A18-R5-01/02; Agent 22 A22R5-01..10).
_URL_TOKEN = re.compile(
    r"(?i)https?://(?:(?!,https?://)(?:\?\[query omitted\]|"
    r"#\[fragment omitted\]|\S))+"
)
# Sentence punctuation and closing delimiters that follow a URL are not part of
# the URL.
_URL_TRAILING = ".,;:!?)]}'\""


def scrub_url_tokens(text: object) -> str:
    """Rewrite every http(s) URL token in ``text`` to its ADR-037 display.

    The display keeps scheme, host, port and path and replaces the query and
    fragment with ``?[query omitted]`` / ``#[fragment omitted]``; userinfo is
    dropped because only the host and port are rebuilt.  A URL with no valid
    http(s) origin becomes ``url:[invalid resource]``, so nothing from it
    survives.  Surrounding diagnostic text is preserved, which keeps the reason
    for a refusal readable.  The function is idempotent: text that is already
    in display form is returned unchanged.

    This is the single control for text that a capability, a transport, a
    policy or an OS error supplies and the engine never controls.  It is applied
    at the capability boundary, at the engine error boundary and to every
    presented reason, before the text can reach a retry event, a task error, a
    scheduler record, an audit event, an episode or a reflection.
    """
    value = text if isinstance(text, str) else str(text)

    def _one(match: re.Match[str]) -> str:
        whole = match.group(0)
        displayed = _bound(_url_display(whole))
        if whole == displayed or (
                whole.startswith(displayed)
                and all(ch in _URL_TRAILING for ch in whole[len(displayed):])):
            # Already the display form, possibly followed by the closing
            # delimiters of the surrounding text.
            return whole
        token = whole
        trailing = ""
        while token and token[-1] in _URL_TRAILING:
            trailing = token[-1] + trailing
            token = token[:-1]
        if not token:
            return whole
        return _bound(_url_display(token)) + trailing

    return _URL_TOKEN.sub(_one, value)
