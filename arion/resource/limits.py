"""Retry and repeated-experiment limits (ADR-PENDING D7).

Two distinct protections, both bounded and deterministic:

1. ``RetryGovernor`` - bounds REPEATED attempts on the same unit of work.
   Honors the registry's ``retry_safe`` semantics (ADR-010): an action
   declared retry_safe=False is NEVER retried by policy, full stop. Tracks
   per-scope attempt counts in a sliding window (injected clock), so a
   crash-looping step cannot burn retries forever, and a per-fingerprint
   counter catches "same failure, new scope" retry storms.

2. ``ExperimentLimiter`` - bounds REPEATED EXPERIMENTS. An "experiment" is
   one cognitive attempt at a goal fingerprint (goal + plan shape + config).
   Re-running the identical experiment after it produced no new information
   is the classic continuous-operation waste: it costs full model tokens and
   storage for a result already known. The limiter keeps a bounded,
   LRU-evicted count per fingerprint per day-window and refuses beyond
   ``max_per_window``.

Both are coordination objects: they can refuse to spend more; they can
never authorize or block execution authority.
"""

from __future__ import annotations

import math
import threading
from collections import OrderedDict
from dataclasses import dataclass
from typing import Any, Callable

from arion.resource.errors import LimitExceededError


def _utc_now() -> float:
    import time

    return time.time()


def _check_time(value: Any, what: str = "now") -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{what} must be a finite number (got {type(value).__name__})")
    f = float(value)
    if not math.isfinite(f):
        raise ValueError(f"{what} must be finite (got {value!r})")
    return f


def _check_window(value: Any) -> float:
    f = _check_time(value, "window_seconds")
    if f <= 0.0:
        raise ValueError("window_seconds must be > 0")
    return f


@dataclass(frozen=True)
class RetryDecision:
    """Outcome of one retry request (bounded reason codes)."""

    allowed: bool
    reason: str
    attempts_used: int
    limit: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "allowed": self.allowed,
            "reason": self.reason,
            "attempts_used": self.attempts_used,
            "limit": self.limit,
        }


class RetryGovernor:
    """Sliding-window attempt limiter per scope + per fingerprint.

    ``scope`` is caller-chosen (e.g. "task:<id>:step:3" or
    "goal:<id>:model_call"). Limits:

    - ``max_attempts_per_scope``: attempts allowed inside ``window_seconds``
    - ``max_attempts_per_fingerprint``: same, keyed by a work fingerprint
      (catches scope rotation)
    - ``retry_safe=False`` is refused immediately with reason
      "not_retry_safe" (ADR-010 semantics, enforced HERE as policy so no
      caller can accidentally retry an unsafe action)
    """

    def __init__(
        self,
        *,
        max_attempts_per_scope: int = 3,
        max_attempts_per_fingerprint: int = 6,
        window_seconds: float = 3600.0,
        max_entries: int = 4096,
        clock: Callable[[], float] | None = None,
    ) -> None:
        for name, value in (
            ("max_attempts_per_scope", max_attempts_per_scope),
            ("max_attempts_per_fingerprint", max_attempts_per_fingerprint),
            ("max_entries", max_entries),
        ):
            if not isinstance(value, int) or isinstance(value, bool) or value < 1:
                raise ValueError(f"{name} must be an int >= 1 (got {value!r})")
        self.window_seconds = _check_window(window_seconds)
        self.max_attempts_per_scope = max_attempts_per_scope
        self.max_attempts_per_fingerprint = max_attempts_per_fingerprint
        self.max_entries = max_entries
        self._clock = clock or _utc_now
        self._lock = threading.Lock()
        self._scopes: OrderedDict[str, list[float]] = OrderedDict()
        self._fingerprints: OrderedDict[str, list[float]] = OrderedDict()
        self._denials = 0

    def _prune(self, hits: list[float], now: float) -> list[float]:
        cutoff = now - self.window_seconds
        return [t for t in hits if t > cutoff]

    def _evict_track_locked(self, track: OrderedDict[str, list[float]],
                            now: float) -> None:
        if len(track) <= self.max_entries:
            return
        # First purge entries whose sliding window has completely expired.
        for key in list(track.keys()):
            pruned = self._prune(track[key], now)
            if pruned:
                track[key] = pruned
            else:
                del track[key]
        # Then enforce the hard entry cap deterministically (oldest first).
        while len(track) > self.max_entries:
            track.popitem(last=False)

    def request(self, scope: str, fingerprint: str | None = None,
                *, retry_safe: bool = True, now: float | None = None) -> RetryDecision:
        """Ask permission for ONE more attempt on ``scope``.

        Returns a RetryDecision; the attempt is RECORDED when allowed
        (callers that want check-then-act separation may inspect
        ``attempts_used`` first). ``retry_safe=False`` never consumes a
        slot and is never allowed."""
        if not isinstance(scope, str) or not scope:
            raise ValueError("scope must be a non-empty string")
        if fingerprint is not None and (not isinstance(fingerprint, str) or not fingerprint):
            raise ValueError("fingerprint must be a non-empty string when provided")
        if not isinstance(retry_safe, bool):
            raise ValueError("retry_safe must be a bool")
        if not retry_safe:
            with self._lock:
                self._denials += 1
            return RetryDecision(False, "not_retry_safe", 0, 0)
        ts = _check_time(self._clock() if now is None else now, "now")
        with self._lock:
            scope_hits = self._prune(self._scopes.get(scope, []), ts)
            if not scope_hits:
                self._scopes.pop(scope, None)
            if len(scope_hits) >= self.max_attempts_per_scope:
                self._denials += 1
                self._scopes[scope] = scope_hits
                return RetryDecision(
                    False, "scope_attempt_limit",
                    len(scope_hits), self.max_attempts_per_scope)
            fp_hits: list[float] = []
            if fingerprint is not None:
                fp_hits = self._prune(self._fingerprints.get(fingerprint, []), ts)
                if not fp_hits:
                    self._fingerprints.pop(fingerprint, None)
                if len(fp_hits) >= self.max_attempts_per_fingerprint:
                    self._denials += 1
                    self._fingerprints[fingerprint] = fp_hits
                    return RetryDecision(
                        False, "fingerprint_attempt_limit",
                        len(fp_hits), self.max_attempts_per_fingerprint)
            # allowed: record the attempt in both tracks
            scope_hits.append(ts)
            self._scopes[scope] = scope_hits
            self._scopes.move_to_end(scope)
            self._evict_track_locked(self._scopes, ts)
            if fingerprint is not None:
                fp_hits.append(ts)
                self._fingerprints[fingerprint] = fp_hits
                self._fingerprints.move_to_end(fingerprint)
                self._evict_track_locked(self._fingerprints, ts)
            return RetryDecision(True, "allowed", len(scope_hits),
                                 self.max_attempts_per_scope)

    def attempts_in_window(self, scope: str, now: float | None = None) -> int:
        if not isinstance(scope, str) or not scope:
            raise ValueError("scope must be a non-empty string")
        ts = _check_time(self._clock() if now is None else now, "now")
        with self._lock:
            return len(self._prune(self._scopes.get(scope, []), ts))

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "max_attempts_per_scope": self.max_attempts_per_scope,
                "max_attempts_per_fingerprint": self.max_attempts_per_fingerprint,
                "window_seconds": self.window_seconds,
                "max_entries": self.max_entries,
                "tracked_scopes": len(self._scopes),
                "tracked_fingerprints": len(self._fingerprints),
                "denials": self._denials,
            }


@dataclass(frozen=True)
class ExperimentDecision:
    allowed: bool
    reason: str
    count: int
    limit: int

    def to_dict(self) -> dict[str, Any]:
        return {"allowed": self.allowed, "reason": self.reason,
                "count": self.count, "limit": self.limit}


class ExperimentLimiter:
    """Bounded per-fingerprint experiment counter (window = budget period).

    Fingerprints are OPAQUE strings supplied by the caller (typically a
    sha256 of goal + plan shape + config version - the caller hashes; this
    module never sees prompts). Entries beyond ``max_entries`` are evicted
    oldest-first (deterministic FIFO/LRU hybrid: move_to_end on touch)."""

    def __init__(self, *, max_per_window: int = 3,
                 window_seconds: float = 86_400.0,
                 max_entries: int = 4096,
                 clock: Callable[[], float] | None = None) -> None:
        if not isinstance(max_per_window, int) or isinstance(max_per_window, bool) or max_per_window < 1:
            raise ValueError("max_per_window must be an int >= 1")
        if not isinstance(max_entries, int) or isinstance(max_entries, bool) or max_entries < 1:
            raise ValueError("max_entries must be an int >= 1")
        self.window_seconds = _check_window(window_seconds)
        self.max_per_window = max_per_window
        self.max_entries = max_entries
        self._clock = clock or _utc_now
        self._lock = threading.Lock()
        self._counts: OrderedDict[str, tuple[int, float]] = OrderedDict()
        self._denials = 0

    def note(self, fingerprint: str, *, now: float | None = None) -> ExperimentDecision:
        """Record one experiment attempt; refuse beyond the window limit.

        The attempt is ALWAYS counted when allowed (experiments that run
        count; only the refusal is free), so a loop cannot dodge the limit
        by re-deciding."""
        if not isinstance(fingerprint, str) or not fingerprint:
            raise ValueError("fingerprint must be a non-empty string")
        ts = _check_time(self._clock() if now is None else now, "now")
        with self._lock:
            count, first = self._counts.get(fingerprint, (0, ts))
            if ts - first >= self.window_seconds:
                count, first = 0, ts  # window rolled over
            if count >= self.max_per_window:
                self._denials += 1
                self._counts[fingerprint] = (count, first)
                return ExperimentDecision(False, "experiment_limit",
                                          count, self.max_per_window)
            count += 1
            self._counts[fingerprint] = (count, first)
            self._counts.move_to_end(fingerprint)
            while len(self._counts) > self.max_entries:
                self._counts.popitem(last=False)  # evict oldest (deterministic)
            return ExperimentDecision(True, "allowed", count, self.max_per_window)

    def count(self, fingerprint: str, now: float | None = None) -> int:
        if not isinstance(fingerprint, str) or not fingerprint:
            raise ValueError("fingerprint must be a non-empty string")
        ts = _check_time(self._clock() if now is None else now, "now")
        with self._lock:
            entry = self._counts.get(fingerprint)
            if entry is None:
                return 0
            count, first = entry
            return 0 if ts - first >= self.window_seconds else count

    def reset(self, fingerprint: str | None = None) -> None:
        """Operator reset (e.g. new information invalidates 'known' state)."""
        with self._lock:
            if fingerprint is None:
                self._counts.clear()
            else:
                self._counts.pop(fingerprint, None)

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "max_per_window": self.max_per_window,
                "window_seconds": self.window_seconds,
                "tracked_fingerprints": len(self._counts),
                "max_entries": self.max_entries,
                "denials": self._denials,
            }


def enforce_limit(decision: Any, what: str) -> None:
    """Raise LimitExceededError when a decision refused (helper for callers
    that prefer exceptions over branchy code). Supports both RetryDecision
    (``attempts_used``) and ExperimentDecision (``count``)."""
    if not hasattr(decision, "allowed"):
        raise LimitExceededError(f"{what} refused: malformed limit decision")
    if not decision.allowed:
        used = getattr(decision, "count", getattr(decision, "attempts_used", 0))
        limit = getattr(decision, "limit", 0)
        reason = getattr(decision, "reason", "limit_exceeded")
        raise LimitExceededError(
            f"{what} refused: {reason} ({used}/{limit})",
            limit=reason,
        )
