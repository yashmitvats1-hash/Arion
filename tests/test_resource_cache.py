"""ADR-PENDING D8: bounded TTL cache + fingerprinted planning cache."""

from __future__ import annotations

import pytest

from arion.resource.cache import (
    BoundedTTLCache,
    PlanningCache,
    catalog_fingerprint,
    plan_cache_key,
)


class FakeClock:
    def __init__(self, t: float = 0.0):
        self.t = t

    def __call__(self) -> float:
        return self.t

    def advance(self, s: float) -> None:
        self.t += s


CATALOG = [
    {"name": "filesystem.read",
     "actions": [{"name": "read", "param_schema": {"path": {"type": "string"}}},
                 {"name": "list", "param_schema": {"path": {"type": "string"}}}]},
    {"name": "git.log", "actions": [{"name": "log", "param_schema": {}}]},
]


# --------------------------------------------------------------------------- #
# BoundedTTLCache
# --------------------------------------------------------------------------- #

def test_put_get_stats():
    c = BoundedTTLCache(max_entries=4, max_bytes=1024)
    assert c.get("k") is None  # miss
    assert c.put("k", {"v": 1}, size_hint=100)
    assert c.get("k") == {"v": 1}  # hit
    stats = c.stats()
    assert stats.hits == 1 and stats.misses == 1
    assert stats.bytes == 100


def test_entry_count_eviction_is_fifo():
    c = BoundedTTLCache(max_entries=2, max_bytes=1024)
    c.put("a", 1, 10)
    c.put("b", 2, 10)
    c.put("c", 3, 10)  # evicts 'a' (oldest)
    assert c.get("a") is None
    assert c.get("b") == 2
    assert c.get("c") == 3
    assert c.stats().evictions == 1


def test_byte_ceiling_eviction():
    c = BoundedTTLCache(max_entries=100, max_bytes=250)
    c.put("a", 1, 150)
    assert c.put("b", 2, 150)   # 150+150 > 250 -> evict 'a', then fits
    assert c.get("a") is None
    assert c.get("b") == 2
    assert c.stats().bytes == 150


def test_oversized_value_is_skipped_not_thrashing():
    c = BoundedTTLCache(max_entries=10, max_bytes=100)
    assert not c.put("big", "x", size_hint=500)  # can never fit
    assert c.stats().entries == 0


def test_ttl_expiry():
    clock = FakeClock()
    c = BoundedTTLCache(max_entries=4, max_bytes=1024, ttl_seconds=10.0,
                        clock=clock)
    c.put("k", "v", 10)
    assert c.get("k") == "v"
    clock.advance(11.0)
    assert c.get("k") is None
    assert c.stats().expirations >= 1


def test_replace_accounting():
    c = BoundedTTLCache(max_entries=4, max_bytes=1024)
    c.put("k", "old", 100)
    c.put("k", "new", 50)
    assert c.get("k") == "new"
    assert c.stats().bytes == 50
    assert c.stats().entries == 1


def test_invalidate_and_clear():
    c = BoundedTTLCache(max_entries=4, max_bytes=1024)
    c.put("k", 1, 10)
    assert c.invalidate("k")
    assert not c.invalidate("k")
    c.put("k2", 2, 10)
    c.clear()
    assert c.stats().entries == 0 and c.stats().bytes == 0


def test_size_hint_validation():
    c = BoundedTTLCache()
    with pytest.raises(ValueError):
        c.put("k", "v", 0)
    with pytest.raises(ValueError):
        c.put("k", "v", -5)
    with pytest.raises(ValueError):
        c.get("")


def test_config_validation():
    with pytest.raises(ValueError):
        BoundedTTLCache(max_entries=0)
    with pytest.raises(ValueError):
        BoundedTTLCache(max_bytes=0)
    with pytest.raises(ValueError):
        BoundedTTLCache(ttl_seconds=0)


# --------------------------------------------------------------------------- #
# PlanningCache / fingerprints
# --------------------------------------------------------------------------- #

def test_catalog_fingerprint_is_stable_and_order_insensitive():
    import copy

    fp1 = catalog_fingerprint(CATALOG)
    shuffled = copy.deepcopy(CATALOG)
    shuffled.reverse()
    shuffled[0]["actions"].reverse()
    fp2 = catalog_fingerprint(shuffled)
    assert fp1 == fp2
    # structural change -> different fingerprint
    changed = copy.deepcopy(CATALOG)
    changed[0]["actions"][0]["param_schema"]["extra"] = {"type": "int"}
    assert catalog_fingerprint(changed) != fp1


def test_catalog_fingerprint_accepts_registry_protocol():
    class FakeRegistry:
        def capabilities_summary(self):
            return CATALOG

    assert catalog_fingerprint(FakeRegistry()) == catalog_fingerprint(CATALOG)


def test_plan_cache_key_is_bounded_hash_not_goal_text():
    key = plan_cache_key("summarize the very long repository goal text", "fp" * 16)
    assert key.startswith("plan:")
    assert "repository" not in key
    assert len(key) <= 46


def test_planning_cache_roundtrip():
    cache = PlanningCache()
    assert cache.get("goal", CATALOG) is None
    cache.put("goal", CATALOG, [{"step": 1}], size_hint=64)
    assert cache.get("goal", CATALOG) == [{"step": 1}]
    assert cache.stats().hits == 1


def test_planning_cache_misses_on_different_goal_or_tier():
    cache = PlanningCache()
    cache.put("goal-a", CATALOG, "plan-a", size_hint=64)
    assert cache.get("goal-b", CATALOG) is None
    assert cache.get("goal-a", CATALOG, tier_hint="large") is None
