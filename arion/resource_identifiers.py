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

#: One absolute http(s) URL embedded in free text.  Quotes, angle brackets and
#: whitespace terminate the token, so ``'https://h/p?q=1#f'`` and
#: ``<urlopen error https://h/p?q=1>`` are captured without the delimiters.
_URL_TOKEN = re.compile(r"(?i)\bhttps?://[^\s<>\"'`\\\x00-\x1f]+")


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
    """Replace embedded resources in a reason with their display values.

    Two passes, both structural: every absolute http(s) URL token is replaced
    by its ADR-037 presentation (query/fragment omitted, userinfo dropped), and
    the caller's exact primary resource - if it is not a URL - is replaced by
    its display value.  A policy reason may name a NON-PRIMARY role's resource
    (``... outside boundary for role 'fetch'``), so replacing only the primary
    value is not enough.
    """
    presentation = present_resource(kind, exact)
    value = _one_line(redact_urls_in_text(str(reason)))
    if exact and presentation.display is not None:
        value = value.replace(exact, presentation.display)
    return _bound(value, max_chars)


def redact_urls_in_text(text: object) -> str:
    """Replace every URL token in free text with its ADR-037 presentation.

    Error text is the hostile case: a capability, a transport, ``urllib`` or an
    arbitrary wrapped ``OSError`` can embed a URL whose query, fragment or
    userinfo is credential material.  Keyword regexes cannot see this (the
    query key may be ``receipt`` or anything else), so the URL structure itself
    is the detector: scheme + authority + path survive, query/fragment are
    replaced by an explicit omission marker, and userinfo is dropped.

    Non-URL text is returned unchanged.
    """
    if not isinstance(text, str):
        text = str(text)

    def _replace(match: re.Match[str]) -> str:
        presentation = present_resource("url", match.group(0))
        return presentation.display or "url:[redacted]"

    return _URL_TOKEN.sub(_replace, text)
