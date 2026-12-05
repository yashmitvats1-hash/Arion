"""Bounded caching for plans and derived results (ADR-PENDING D8).

Continuous operation repeats work: the same exploration goal, the same
repository summary, the same reflection digest. Without a cache every
repeat pays full model tokens; with an UNBOUNDED cache the process leaks
memory until it dies. ``BoundedTTLCache`` is the bounded middle:

- ``max_entries`` AND ``max_bytes`` ceilings (byte accounting uses a
  caller-supplied size hint; the cache never measures or retains values
  beyond the hint it was given).
- TTL expiry checked lazily on access + on insert.
- Deterministic eviction: expired entries first, then oldest-inserted
  (FIFO with move-to-end on touch would be LRU; FIFO is chosen for
  predictability and testability - the hit-rate difference on the workload
  patterns measured in the Agent-11 benchmark is second-order).
- Thread-safe; stats are bounded counters.

``PlanningCache`` specializes the cache for structured plans: keys are
sha256 fingerprints of (goal, capability catalog fingerprint, estimator
config version) - never the raw goal text - so cache keys are safe to log
and bounded. Values are the CALLER's validated plan objects; the cache
stores no authority and makes no routing decisions.

Privacy rule: cache keys are hashes; values must be bounded structured
objects the caller has already validated. Raw prompts, model outputs and
secrets must never be stored (same rule as the audit trail).
"""

from __future__ import annotations

import hashlib
import json
import math
import threading
from collections import OrderedDict
from dataclasses import dataclass
from typing import Any, Callable

#: Estimator/config fingerprint version: bump when heuristic constants or
#: routing policy change, invalidating cached plans priced under old rules.
PLAN_CACHE_SCHEMA_VERSION = "agent11-v1"


def _utc_now() -> float:
    import time

    return time.time()


@dataclass(frozen=True)
class CacheStats:
    entries: int
    bytes: int
    max_entries: int
    max_bytes: int
    hits: int
    misses: int
    evictions: int
    expirations: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "entries": self.entries,
            "bytes": self.bytes,
            "max_entries": self.max_entries,
            "max_bytes": self.max_bytes,
            "hits": self.hits,
            "misses": self.misses,
            "evictions": self.evictions,
            "expirations": self.expirations,
            "hit_rate": round(self.hits / (self.hits + self.misses), 4)
            if (self.hits + self.misses) else 0.0,
        }


class BoundedTTLCache:
    """Entry-count- and byte-bounded TTL cache (deterministic eviction)."""

    def __init__(self, *, max_entries: int = 256, max_bytes: int = 16 * 1024 * 1024,
                 ttl_seconds: float | None = None,
                 clock: Callable[[], float] | None = None) -> None:
        for name, value in (("max_entries", max_entries), ("max_bytes", max_bytes)):
            if not isinstance(value, int) or isinstance(value, bool) or value < 1:
                raise ValueError(f"{name} must be an int >= 1 (got {value!r})")
        if ttl_seconds is not None:
            if (isinstance(ttl_seconds, bool)
                    or not isinstance(ttl_seconds, (int, float))
                    or not math.isfinite(float(ttl_seconds))
                    or float(ttl_seconds) <= 0.0):
                raise ValueError("ttl_seconds must be finite > 0 when set")
            ttl_seconds = float(ttl_seconds)
        self.max_entries = max_entries
        self.max_bytes = max_bytes
        self.ttl_seconds = ttl_seconds
        self._clock = clock or _utc_now
        self._lock = threading.Lock()
        self._entries: OrderedDict[str, tuple[float, int, Any]] = OrderedDict()
        self._bytes = 0
        self._hits = 0
        self._misses = 0
        self._evictions = 0
        self._expirations = 0

    def _now(self) -> float:
        raw = self._clock()
        if isinstance(raw, bool) or not isinstance(raw, (int, float)):
            raise ValueError(f"cache clock must return a finite number (got {raw!r})")
        f = float(raw)
        if not math.isfinite(f):
            raise ValueError(f"cache clock returned non-finite time {raw!r}")
        return f

    # ------------------------------------------------------------------ #

    def _expired(self, inserted_at: float, now: float) -> bool:
        return self.ttl_seconds is not None and (now - inserted_at) >= self.ttl_seconds

    def _purge_expired_locked(self, now: float) -> None:
        if self.ttl_seconds is None:
            return
        for key in list(self._entries.keys()):
            inserted_at, size, _value = self._entries[key]
            if self._expired(inserted_at, now):
                del self._entries[key]
                self._bytes -= size
                self._expirations += 1

    def _make_room_locked(self, incoming_size: int, now: float) -> bool:
        """Evict until the incoming entry fits. Returns False when the entry
        can NEVER fit (single value larger than the whole ceiling) - the
        caller then skips caching rather than thrashing."""
        if incoming_size > self.max_bytes:
            return False
        while (len(self._entries) >= self.max_entries
               or self._bytes + incoming_size > self.max_bytes):
            if not self._entries:
                return False
            _key, (_ins, _size, _value) = next(iter(self._entries.items()))
            self._entries.popitem(last=False)  # oldest first (deterministic)
            self._bytes -= _size
            self._evictions += 1
        return True

    def get(self, key: str) -> Any | None:
        if not isinstance(key, str) or not key:
            raise ValueError("cache key must be a non-empty string")
        now = self._now()
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                self._misses += 1
                return None
            inserted_at, _size, value = entry
            if self._expired(inserted_at, now):
                del self._entries[key]
                self._bytes -= _size
                self._expirations += 1
                self._misses += 1
                return None
            # FIFO insertion order preserved (ADR-PENDING D8 / R3: touch order
            # must never reorder eviction).
            self._hits += 1
            return value

    def peek(self, key: str) -> Any | None:
        """Hit/miss WITHOUT counting or touching (for reporting)."""
        if not isinstance(key, str) or not key:
            raise ValueError("cache key must be a non-empty string")
        now = self._now()
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                return None
            inserted_at, _size, value = entry
            if self._expired(inserted_at, now):
                return None
            return value

    def put(self, key: str, value: Any, size_hint: int) -> bool:
        """Store ``value`` under ``key``; returns True when cached.

        ``size_hint`` MUST be an honest byte estimate of the value's
        retained size (the cache trusts it; over-hinting evicts early,
        under-hinting risks memory growth). Non-positive hints are a typed
        caller error (fail closed), and an entry larger than max_bytes is
        skipped (never thrashes the whole cache)."""
        if not isinstance(key, str) or not key:
            raise ValueError("cache key must be a non-empty string")
        if not isinstance(size_hint, int) or isinstance(size_hint, bool) or size_hint <= 0:
            raise ValueError(f"size_hint must be a positive int (got {size_hint!r})")
        now = self._now()
        with self._lock:
            self._purge_expired_locked(now)
            # replace-in-place accounting when the key already exists
            existing = self._entries.get(key)
            if existing is not None:
                self._bytes -= existing[1]
                del self._entries[key]
            if not self._make_room_locked(size_hint, now):
                return False
            self._entries[key] = (now, size_hint, value)
            self._bytes += size_hint
            return True

    def invalidate(self, key: str) -> bool:
        with self._lock:
            entry = self._entries.pop(key, None)
            if entry is None:
                return False
            self._bytes -= entry[1]
            return True

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()
            self._bytes = 0

    def stats(self) -> CacheStats:
        with self._lock:
            return CacheStats(
                entries=len(self._entries), bytes=self._bytes,
                max_entries=self.max_entries, max_bytes=self.max_bytes,
                hits=self._hits, misses=self._misses,
                evictions=self._evictions, expirations=self._expirations,
            )


def catalog_fingerprint(catalog: Any) -> str:
    """Stable fingerprint of a capability catalog.

    Accepts either a list of dicts ({"name":..., "actions":[...]}) or any
    object with ``capabilities_summary()`` (the registry protocol). Only
    STRUCTURAL facts (names/actions/param keys) enter the hash - never
    param values, never secrets."""
    if hasattr(catalog, "capabilities_summary"):
        items = catalog.capabilities_summary()
    else:
        items = list(catalog or [])
    normalized = []
    for item in sorted(items, key=lambda c: str(c.get("name", ""))):
        actions = sorted(
            f"{a.get('name', '')}:{sorted((a.get('param_schema') or {}).keys())}"
            for a in (item.get("actions") or [])
        )
        normalized.append({"name": item.get("name"), "actions": actions})
    blob = json.dumps(normalized, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:32]


def plan_cache_key(goal: str, catalog_fp: str,
                   estimator_version: str = PLAN_CACHE_SCHEMA_VERSION,
                   tier_hint: str = "") -> str:
    """Bounded, loggable cache key: sha256(goal | catalog | config | tier).

    The raw goal never appears in the key (privacy + bounded size)."""
    blob = json.dumps([goal, catalog_fp, estimator_version, tier_hint],
                      separators=(",", ":"))
    return "plan:" + hashlib.sha256(blob.encode("utf-8")).hexdigest()[:40]


class PlanningCache:
    """Plan-object cache over BoundedTTLCache with fingerprinted keys.

    The cache is keyed on the STRUCTURAL identity of the planning problem
    (goal text + catalog shape + estimator version + tier hint). A hit means
    a previously validated plan for an identical problem - the caller still
    re-validates against the LIVE registry before execution (caching never
    bypasses validation; ADR-011 unchanged)."""

    def __init__(self, cache: BoundedTTLCache | None = None) -> None:
        self.cache = cache or BoundedTTLCache(
            max_entries=128, max_bytes=8 * 1024 * 1024, ttl_seconds=3600.0)

    def key(self, goal: str, catalog: Any, tier_hint: str = "") -> str:
        return plan_cache_key(goal, catalog_fingerprint(catalog), tier_hint=tier_hint)

    def get(self, goal: str, catalog: Any, tier_hint: str = "") -> Any | None:
        return self.cache.get(self.key(goal, catalog, tier_hint))

    def put(self, goal: str, catalog: Any, value: Any, size_hint: int,
            tier_hint: str = "") -> bool:
        return self.cache.put(self.key(goal, catalog, tier_hint), value, size_hint)

    def stats(self) -> CacheStats:
        return self.cache.stats()
