"""Deduplication + dependency tests (ADR-064 §7-8, Agent 6)."""

from __future__ import annotations

import pytest

from arion.initiative.dedup import (
    detect_dependencies, find_duplicates, has_cycle, is_duplicate,
    resource_conflicts, topological_order)
from arion.initiative.models import InitiativeCandidate


def _cand(cid, description, goal_id="goal_1", capabilities=None, resources=None,
          depends_on=None, created_at="2026-01-01T00:00:00+00:00"):
    cand = InitiativeCandidate(
        candidate_id=cid, description=description, goal_id=goal_id,
        capabilities=list(capabilities or []), resources=list(resources or []),
        depends_on=list(depends_on or []))
    cand.created_at = created_at
    return cand


def test_exact_fingerprint_duplicate():
    a = _cand("cand_a", "summarize repository files", capabilities=["filesystem.read"])
    b = _cand("cand_b", "summarize repository files", capabilities=["filesystem.read"])
    dup, reason = is_duplicate(a, b)
    assert dup is True
    assert "fingerprint" in reason


def test_different_goals_not_duplicates():
    a = _cand("cand_a", "summarize repository files", goal_id="goal_1")
    b = _cand("cand_b", "summarize repository files", goal_id="goal_2")
    dup, _reason = is_duplicate(a, b)
    assert dup is False


def test_near_duplicate_detected():
    a = _cand("cand_a", "summarize repository files overview", capabilities=["filesystem.read"])
    b = _cand("cand_b", "summarize repository files overview summary", capabilities=["filesystem.read"])
    dup, _reason = is_duplicate(a, b)
    assert dup is True


def test_distinct_work_not_duplicate():
    a = _cand("cand_a", "summarize repository files", capabilities=["filesystem.read"])
    b = _cand("cand_b", "fetch remote url content", capabilities=["http.get"])
    dup, _reason = is_duplicate(a, b)
    assert dup is False


def test_find_duplicates_returns_all_matches():
    target = _cand("cand_t", "summarize repository files", capabilities=["filesystem.read"])
    dup1 = _cand("cand_1", "summarize repository files", capabilities=["filesystem.read"])
    other = _cand("cand_2", "fetch remote url content", capabilities=["http.get"])
    found = find_duplicates(target, [dup1, other])
    assert len(found) == 1
    assert found[0][0].candidate_id == "cand_1"


def test_resource_conflicts_serialize():
    a = _cand("cand_a", "write report file", resources=["filesystem:path:report.md"])
    b = _cand("cand_b", "append report file", resources=["filesystem:path:report.md"])
    c = _cand("cand_c", "read other file", resources=["filesystem:path:other.md"])
    conflicts = resource_conflicts(a, [b, c])
    assert [x.candidate_id for x in conflicts] == ["cand_b"]


def test_dependency_cycle_detected():
    a = _cand("cand_a", "task alpha", depends_on=["cand_b"])
    b = _cand("cand_b", "task beta", depends_on=["cand_a"])
    deps = detect_dependencies([a, b])
    assert has_cycle(deps) is True


def test_acyclic_dependencies_ordered():
    a = _cand("cand_a", "task alpha")
    b = _cand("cand_b", "task beta", depends_on=["cand_a"],
              created_at="2026-01-02T00:00:00+00:00")
    deps = detect_dependencies([b, a])
    assert has_cycle(deps) is False
    ordered = topological_order([b, a], deps)
    assert [c.candidate_id for c in ordered] == ["cand_a", "cand_b"]


def test_topological_cycle_fails_closed():
    a = _cand("cand_a", "task alpha", depends_on=["cand_b"])
    b = _cand("cand_b", "task beta", depends_on=["cand_a"])
    deps = detect_dependencies([a, b])
    with pytest.raises(ValueError, match="cycle"):
        topological_order([a, b], deps)
