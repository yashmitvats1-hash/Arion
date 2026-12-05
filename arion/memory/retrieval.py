"""Deterministic memory retrieval + bounded context construction (ADR-012).

Retrieval ranks episodes by structured signals: goal-token overlap, shared
capabilities, outcome, failure category, tags, importance, recency. It is
deterministic and testable - no embeddings or vector DB (deferred).

build_planning_context implements the bounded, deterministic context policy:

    recent relevant episodes + high-importance relevant episodes
    + recent reflections

The result is a PlanningContext object (never a raw concatenation of strings)
whose digest() is what a model receives - relevant memory, not the whole DB.
"""

from __future__ import annotations

import re
from typing import Protocol

from arion.memory.guidance import DeterministicMemoryGuidance
from arion.memory.interface import MemoryStore
from arion.memory.models import ContextBudget, Episode, EpisodeFilter, PlanningContext

_STOP = {"a", "an", "the", "this", "that", "of", "in", "on", "for", "to", "and", "or",
         "with", "my", "your", "please", "can", "you", "me", "i", "it", "is", "are",
         "read", "list", "inspect", "summarize", "explore", "do", "make", "file"}


def _tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9_]+", (text or "").lower()) if t not in _STOP and len(t) > 1}


class MemoryRetriever:
    """Deterministic relevance ranking over a MemoryStore."""

    def __init__(self, store: MemoryStore):
        self.store = store

    def retrieve(
        self,
        goal: str,
        top_k: int = 5,
        capability: str | None = None,
        outcome: str | None = None,
        failure_category: str | None = None,
        tag: str | None = None,
        capabilities: set[str] | None = None,
    ) -> list[Episode]:
        """Return the top-k episodes ranked by relevance (score, then recency).

        `capabilities` (optional) is the query-aware precision seam
        (ADR-013 addendum): when the CALLER knows which capabilities the
        current task may use (the planner's requirement heuristic), a
        capability tag counts as a relevance signal ONLY if it matches one
        of them. Without it, capability tags remain a relevance signal
        (original ADR-012 semantics preserved for direct callers).
        """
        candidates = self.store.search_episodes(
            EpisodeFilter(outcome=outcome, capability=capability, failure_category=failure_category,
                          tag=tag, limit=max(50, top_k * 4))
        )
        goal_tokens = _tokens(goal)
        scored: list[tuple[float, Episode]] = []
        for episode in candidates:
            # goal-token overlap
            overlap = goal_tokens & _tokens(episode.goal)
            # shared capabilities (episodes carry capability tags)
            cap_tags = {t for t in episode.tags if "." in t}
            # RELEVANCE GATE: an episode must share at least one goal token
            # or capability with the current goal to be retrieved at all. An
            # unrelated episode (even recent or high-importance) is excluded.
            # With caller-supplied `capabilities`, capability relevance is
            # precise: the episode's capability tags must match one of the
            # task's likely capabilities (an http task never receives
            # filesystem memory just because a tag looks like a capability).
            if capabilities is not None:
                if not overlap and not (cap_tags & capabilities):
                    continue
            elif not overlap and not cap_tags:
                continue
            score = 0.0
            score += 2.0 * len(overlap)
            score += 1.0 * len(cap_tags)
            # outcome salience: failed/denied episodes carry more signal
            if episode.outcome == "failed":
                score += 1.5
            elif episode.outcome == "denied":
                score += 1.0
            elif episode.outcome == "recovered":
                score += 0.5
            # importance
            score += 0.5 * episode.importance
            scored.append((score, episode))
        # deterministic: score desc, then created_at desc (recency breaks ties)
        scored.sort(key=lambda pair: (pair[0], pair[1].created_at), reverse=True)
        selected = [ep for _, ep in scored[:top_k]]
        # Do not let older high-salience failure episodes crowd out a newer
        # verified success when selecting an unfiltered window (R21-C12 / P24-13).
        if outcome is None and top_k >= 2 and len(scored) > top_k:
            from arion.memory.lifecycle import is_episode_verified_success

            if not any(is_episode_verified_success(ep) for ep in selected):
                oldest_selected_ts = min(ep.created_at for ep in selected)
                newer_verified = [
                    ep for _, ep in scored[top_k:]
                    if is_episode_verified_success(ep) and ep.created_at > oldest_selected_ts
                ]
                if newer_verified:
                    newest_ok = max(newer_verified, key=lambda ep: ep.created_at)
                    selected[-1] = newest_ok
        return selected


def build_planning_context(
    retriever: MemoryRetriever,
    goal: str,
    budget: ContextBudget | None = None,
    capabilities: set[str] | None = None,
) -> PlanningContext:
    """Bounded, deterministic context: relevant episodes + recent reflections.

    `capabilities` (optional): the caller's knowledge of which capabilities
    this task may use (the engine passes the planner's requirement
    heuristic). Enables the query-aware capability relevance gate.
    """
    budget = budget or ContextBudget()

    # relevant episodes, ranked (score desc, recency tie-break) and bounded.
    # Recency is a tie-breaker within relevance - an irrelevant episode is
    # never included just because it is recent.
    episodes = retriever.retrieve(goal, top_k=budget.max_episodes,
                                  capabilities=capabilities)

    # recent reflections (prefer linked to selected episodes, then recent)
    reflections: list = []
    seen_ref: set[str] = set()
    for ep in episodes:
        if ep.reflection_id and ep.reflection_id not in seen_ref:
            ref = retriever.store.get_reflection(ep.reflection_id)
            if ref is not None:
                reflections.append(ref)
                seen_ref.add(ref.reflection_id)
    for ref in retriever.store.list_recent_reflections(limit=budget.max_reflections * 3):
        if ref.reflection_id not in seen_ref:
            reflections.append(ref)
            seen_ref.add(ref.reflection_id)
            if len(reflections) >= budget.max_reflections:
                break
    reflections = sorted(reflections, key=lambda r: r.created_at, reverse=True)[: budget.max_reflections]

    # Recommendations: deterministic guidance derived from the retrieved memory.
    # Also include recent verified completed episodes for this goal so a later
    # verified success is never starved out of temporal avoid-lifting by older
    # high-salience failure episodes.
    seen_ep_ids = {e.episode_id for e in episodes}
    guidance_episodes = list(episodes)
    for ep in retriever.retrieve(goal, top_k=budget.max_episodes, outcome="completed", capabilities=capabilities):
        if ep.episode_id not in seen_ep_ids:
            guidance_episodes.append(ep)
            seen_ep_ids.add(ep.episode_id)
    guidance = DeterministicMemoryGuidance().build(guidance_episodes, reflections)

    # P24-19 / M-16: per-subject latest-recovery lookup beyond the top_k retrieval
    # window so unrelated-resource successes or denials cannot crowd out a newer
    # verified success on an avoided (capability, action, resource) subject.
    avoid_entries = [g for g in guidance if g.category == "avoid" and g.capability and g.resource]
    if avoid_entries:
        from arion.memory.lifecycle import is_episode_verified_success
        from arion.memory.models import EpisodeFilter

        ep_by_id = {e.episode_id: e for e in guidance_episodes}
        added_recovery = False
        for g in avoid_entries:
            avoid_ep = ep_by_id.get(g.episode_id)
            avoid_ts = avoid_ep.created_at if avoid_ep is not None else ""
            try:
                candidates = retriever.store.search_episodes(
                    EpisodeFilter(capability=g.capability, outcome="completed", limit=200)
                )
            except Exception:
                candidates = []
            for cand in candidates:
                if cand.episode_id in seen_ep_ids or cand.created_at <= avoid_ts:
                    continue
                if not is_episode_verified_success(cand):
                    continue
                matches_subject = any(
                    isinstance(r, dict)
                    and ((r.get("capability") or (cand.actions[0].get("capability") if cand.actions else None)) == g.capability)
                    and (not g.action or not r.get("action") or r.get("action") == g.action)
                    and r.get("resource") == g.resource
                    and (r.get("status") in (None, "succeeded"))
                    for r in (cand.resources or [])
                )
                if matches_subject:
                    guidance_episodes.append(cand)
                    seen_ep_ids.add(cand.episode_id)
                    added_recovery = True
        if added_recovery:
            guidance = DeterministicMemoryGuidance().build(guidance_episodes, reflections)

    # Provenance: which memories influenced this context (IDs only).
    provenance = {
        "episode_ids": [e.episode_id for e in episodes],
        "reflection_ids": [r.reflection_id for r in reflections],
        "guidance_ids": [g.guidance_id for g in guidance],
    }

    return PlanningContext(
        goal=goal, episodes=episodes, reflections=reflections,
        guidance=guidance, provenance=provenance, budget=budget,
    )
