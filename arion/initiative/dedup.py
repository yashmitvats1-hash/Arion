"""Deduplication and dependency detection (ADR-064 §7-8, Agent 6).

Three dedup layers, cheapest first:
  1. Exact fingerprint match (same goal + tokens + capabilities + resources).
  2. Near-duplicate token overlap (>= 0.7 Jaccard on content tokens).
  3. Resource conflict (same mutation resource as live work -> serialize,
     never duplicate).

Dependency detection is conservative: a candidate depends on another when
it shares a goal + overlapping resources, or when its ``depends_on`` names
a candidate that is not yet terminal. Cycles are rejected (fail closed).
"""

from __future__ import annotations

import re
from typing import Any

from arion.initiative.models import InitiativeCandidate, _tokens

NEAR_DUP_THRESHOLD = 0.7


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def is_duplicate(a: InitiativeCandidate, b: InitiativeCandidate) -> tuple[bool, str]:
    """Return (is_duplicate, reason). Deterministic, symmetric."""
    if a.candidate_id == b.candidate_id:
        return (False, "same candidate")
    if a.fingerprint and a.fingerprint == b.fingerprint:
        return (True, "exact fingerprint match")
    if a.goal_id != b.goal_id:
        return (False, "different parent goals")
    # Same goal: near-duplicate on tokens + capability overlap.
    overlap = _jaccard(_tokens(a.description), _tokens(b.description))
    caps_a, caps_b = set(a.capabilities), set(b.capabilities)
    cap_overlap = bool(caps_a & caps_b) if (caps_a and caps_b) else True
    if overlap >= NEAR_DUP_THRESHOLD and cap_overlap:
        return (True, f"near-duplicate token overlap {overlap:.2f}")
    return (False, "distinct work")


def find_duplicates(candidate: InitiativeCandidate,
                    existing: list[InitiativeCandidate]) -> list[tuple[InitiativeCandidate, str]]:
    """All existing candidates that duplicate ``candidate``."""
    out = []
    for other in existing:
        dup, reason = is_duplicate(candidate, other)
        if dup:
            out.append((other, reason))
    return out


def resource_conflicts(candidate: InitiativeCandidate,
                       live: list[InitiativeCandidate]) -> list[InitiativeCandidate]:
    """Live candidates sharing a mutation resource (must serialize)."""
    mine = set(candidate.resources)
    if not mine:
        return []
    return [other for other in live
            if other.candidate_id != candidate.candidate_id
            and mine & set(other.resources)]


def detect_dependencies(candidates: list[InitiativeCandidate],
                        terminal_ids: set[str] | None = None) -> dict[str, list[str]]:
    """Map candidate_id -> list of candidate_ids it depends on.

    A dependency exists when ``depends_on`` names another candidate in the
    batch that is not terminal, or when two candidates share a goal and a
    resource (the later-created one depends on the earlier). The result is
    a DAG check input: callers must reject cycles via ``has_cycle``.
    """
    terminal_ids = terminal_ids or set()
    by_id = {c.candidate_id: c for c in candidates}
    deps: dict[str, list[str]] = {c.candidate_id: [] for c in candidates}
    for cand in candidates:
        for dep_id in cand.depends_on:
            if dep_id in by_id and dep_id not in terminal_ids and dep_id != cand.candidate_id:
                if dep_id not in deps[cand.candidate_id]:
                    deps[cand.candidate_id].append(dep_id)
    # Resource-ordering dependencies within the same goal.
    ordered = sorted(candidates, key=lambda c: (c.created_at, c.candidate_id))
    seen_resources: dict[tuple[str, str], str] = {}
    for cand in ordered:
        for resource in cand.resources:
            key = (cand.goal_id, resource)
            if key in seen_resources and seen_resources[key] != cand.candidate_id:
                prev = seen_resources[key]
                if prev not in deps[cand.candidate_id]:
                    deps[cand.candidate_id].append(prev)
            seen_resources[key] = cand.candidate_id
    return deps


def has_cycle(deps: dict[str, list[str]]) -> bool:
    """True when the dependency graph contains a cycle (fail closed)."""
    WHITE, GREY, BLACK = 0, 1, 2
    color = {node: WHITE for node in deps}

    def visit(node: str) -> bool:
        color[node] = GREY
        for nxt in deps.get(node, []):
            if nxt not in color:
                continue
            if color[nxt] == GREY:
                return True
            if color[nxt] == WHITE and visit(nxt):
                return True
        color[node] = BLACK
        return False

    return any(color[n] == WHITE and visit(n) for n in list(deps))


def topological_order(candidates: list[InitiativeCandidate],
                      deps: dict[str, list[str]]) -> list[InitiativeCandidate]:
    """Deterministic topological order (dependencies first)."""
    by_id = {c.candidate_id: c for c in candidates}
    ordered: list[InitiativeCandidate] = []
    visited: set[str] = set()
    temp: set[str] = set()

    def visit(node: str) -> None:
        if node in visited:
            return
        if node in temp:
            raise ValueError(f"dependency cycle involving {node!r} (fail closed)")
        temp.add(node)
        for dep in sorted(deps.get(node, [])):
            if dep in by_id:
                visit(dep)
        temp.discard(node)
        visited.add(node)
        ordered.append(by_id[node])

    for cand in sorted(candidates, key=lambda c: (c.created_at, c.candidate_id)):
        visit(cand.candidate_id)
    return ordered
