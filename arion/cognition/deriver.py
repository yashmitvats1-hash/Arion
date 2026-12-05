"""Deterministic belief derivation (ADR-014).

Turns experience (episodes + reflections + guidance) into structured beliefs
with FULL provenance:

  every derived belief carries:
    - provenance: source episode/reflection/guidance ids
    - confidence (mapped from reflection confidence / importance)
    - timestamps (created_at/updated_at)
    - source marker ("deterministic" | "model")

The deterministic deriver is the reference path (offline-testable); model-
backed derivation would implement the same Belief protocol and stay strictly
validated + advisory.

INFORMATIONAL ONLY: beliefs can never authorize anything.
"""

from __future__ import annotations

from typing import Protocol

from arion.cognition.models import Belief
from arion.memory.guidance import MemoryGuidance, build_guidance_for_episode
from arion.memory.models import Episode, Reflection
from arion.memory.promotion import (
    denial_for_action,
    execution_failure_for,
    has_denial_for,
    promotion_verdict,
)
from arion.state.models import new_id, utcnow

_CONFIDENCE_MAP = {"low": 0.4, "medium": 0.7, "high": 0.9}


class BeliefDeriver(Protocol):
    """Derives beliefs from experience."""

    def derive(self, episodes: list[Episode], reflections: list[Reflection], guidance: list[MemoryGuidance]) -> list[Belief]: ...


def _provenance_for(episode: Episode, reflection: Reflection | None, guidance: MemoryGuidance | None) -> dict[str, list[str]]:
    return {
        "episode_ids": [episode.episode_id],
        "reflection_ids": [reflection.reflection_id] if reflection else [],
        "guidance_ids": [guidance.guidance_id] if guidance else [],
    }


def _confidence(reflection: Reflection | None, importance: float) -> float:
    base = _CONFIDENCE_MAP.get(reflection.confidence, 0.5) if reflection else 0.5
    return round(min(1.0, base * (0.5 + 0.5 * importance)), 3)


class DeterministicBeliefDeriver:
    """Rule-based belief derivation: deterministic, offline, explainable.

    Rules (canonical knowledge-promotion contract):
      - avoid + recorded denial for R
                        -> semantic belief: "X on R is not permitted by current policy"
      - avoid + step-level execution failure for R
                        -> semantic belief: "X on R failed before (<category>)"
      - prefer + achieved, verified episode
                        -> semantic belief: "X on R is achievable"
      - reflection lesson-> procedural belief: how-to lesson (bounded)

    Evidence gates (K1-K4):
      * a permission belief cites ONLY a recorded authorization denial;
        an execution error is never a policy statement;
      * an achievability belief cites ONLY an achieved episode with a
        verified step and a consistent verification block;
      * any other avoid/prefer entry yields NO belief - it is a fact about one
        attempt, not knowledge about the resource.
    Deduplicated by (category, statement) keeping the highest confidence.
    """

    def derive(self, episodes: list[Episode], reflections: list[Reflection], guidance: list[MemoryGuidance]) -> list[Belief]:
        ref_by_ep = {r.episode_id: r for r in reflections}
        beliefs: list[Belief] = []
        for g in guidance:
            ep = next((e for e in episodes if e.episode_id == g.episode_id), None)
            if ep is None:
                continue
            ref = ref_by_ep.get(ep.episode_id)
            prov = _provenance_for(ep, ref, g)
            conf = _confidence(ref, g.importance)
            if g.category == "avoid":
                if g.resource is None:
                    # The decision could not name a target: the belief is about
                    # the ACTION under the scope it required, never about a
                    # resource (R3-G03: only an authorization decision, and only
                    # for this capability/action).
                    denial = denial_for_action(ep, g.capability, g.action)
                    if denial is None:
                        continue  # no authorization decision: no belief
                    statement = (f"{g.capability}/{g.action} (scope "
                                 f"{denial.get('scope')!r}) is not permitted by "
                                 f"current policy")
                    beliefs.append(Belief(
                        belief_id=new_id("belief"), category="semantic", statement=statement,
                        confidence=conf, importance=g.importance, provenance=prov, source="deterministic",
                    ))
                    continue
                if has_denial_for(ep, g.resource, capability=g.capability,
                                  action=g.action):
                    statement = (f"{g.capability}/{g.action} on {g.resource!r} "
                                 f"is not permitted by current policy")
                    beliefs.append(Belief(
                        belief_id=new_id("belief"), category="semantic", statement=statement,
                        confidence=conf, importance=g.importance, provenance=prov, source="deterministic",
                    ))
                else:
                    failure = execution_failure_for(ep, g.resource)
                    if failure is None:
                        continue  # no authorization decision, no execution failure: no belief
                    category = failure.get("category") or "execution"
                    statement = (f"{g.capability}/{g.action} on {g.resource!r} "
                                 f"failed before ({category})")
                    beliefs.append(Belief(
                        belief_id=new_id("belief"), category="semantic", statement=statement,
                        confidence=conf, importance=g.importance, provenance=prov, source="deterministic",
                    ))
            elif g.category == "prefer":
                if not promotion_verdict(ep).promotable:
                    continue  # unachieved or unverified work is never positive knowledge
                statement = f"{g.capability}/{g.action} on {g.resource!r} is achievable"
                beliefs.append(Belief(
                    belief_id=new_id("belief"), category="semantic", statement=statement,
                    confidence=conf, importance=g.importance, provenance=prov, source="deterministic",
                ))
        # procedural beliefs from reflections (bounded statements)
        for ref in reflections:
            prov = {"episode_ids": [ref.episode_id], "reflection_ids": [ref.reflection_id], "guidance_ids": []}
            conf = _CONFIDENCE_MAP.get(ref.confidence, 0.5)
            if ref.lesson:
                beliefs.append(Belief(
                    belief_id=new_id("belief"), category="procedural",
                    statement=ref.lesson[:500], confidence=conf, importance=ref.importance,
                    provenance=prov, source="deterministic",
                ))
        return _dedupe(beliefs)


POSITIVE_SUFFIX = "is achievable"
NEGATIVE_MARKERS = ("is not permitted by current policy", " failed before (")


def belief_polarity(statement: str) -> str | None:
    """``"prefer"`` | ``"avoid"`` | None for a semantic belief statement."""
    if statement.endswith(POSITIVE_SUFFIX):
        return "prefer"
    if any(marker in statement for marker in NEGATIVE_MARKERS):
        return "avoid"
    return None


def belief_claim_kind(statement: str) -> str | None:
    """``"achievable"`` | ``"permission"`` | ``"failure"`` | None.

    The three resource claims the deriver can make. They are NOT
    interchangeable: "is not permitted by current policy" is a statement
    about an authorization decision, "failed before" is a statement about an
    execution, "is achievable" is a statement about verified success.
    """
    if statement.endswith(POSITIVE_SUFFIX):
        return "achievable"
    if NEGATIVE_MARKERS[0] in statement:  # "is not permitted by current policy"
        return "permission"
    if NEGATIVE_MARKERS[1] in statement:  # " failed before ("
        return "failure"
    return None


def belief_is_supported(belief: Belief, episodes) -> bool:
    """Whether a stored polarity belief is still backed by its provenance.

    A semantic belief that asserts achievability, permission or a prior
    failure is a CLAIM about a resource. It is supported only when one of the
    episodes it cites still yields the guidance entry that claim was derived
    from AND that episode carries the evidence THIS KIND of claim requires:

      * "is achievable"                 - an achieved, verified episode;
      * "is not permitted by current policy" - a recorded denial for the
        resource made under the exact scope the action requires;
      * "failed before"                 - a real step-level execution failure
        for the resource.

    Same polarity is not enough: an execution failure never supports a
    permission claim, and a denial never supports a failure claim. A belief
    whose provenance is gone, or whose episodes no longer support it, is not
    knowledge: it is a leftover claim.
    """
    if belief.category != "semantic":
        return True
    kind = belief_claim_kind(belief.statement)
    if kind is None:
        return True
    for episode in episodes:
        guidance = build_guidance_for_episode(episode)
        if guidance is None:
            continue
        prefix = f"{guidance.capability}/{guidance.action} on {guidance.resource!r} "
        if not belief.statement.startswith(prefix):
            if guidance.resource is not None or kind != "permission":
                continue
            # An action-level permission claim: the decision named no
            # resource, so the claim is about this capability/action under the
            # scope it required and is supported only by a denial for it.
            if (guidance.category == "avoid"
                    and belief.statement.startswith(
                        f"{guidance.capability}/{guidance.action} (scope ")
                    and denial_for_action(episode, guidance.capability,
                                          guidance.action) is not None):
                return True
            continue
        if kind == "achievable":
            if (guidance.category == "prefer"
                    and promotion_verdict(episode).promotable):
                return True
        elif kind == "permission":
            if (guidance.category == "avoid"
                    and has_denial_for(episode, guidance.resource,
                                       capability=guidance.capability,
                                       action=guidance.action)):
                return True
        elif kind == "failure":
            if (guidance.category == "avoid"
                    and execution_failure_for(episode, guidance.resource)
                    is not None):
                return True
    return False


def revalidate_beliefs(store, memory, beliefs: list[Belief]) -> tuple[list[Belief], list[Belief]]:
    """Retire active polarity beliefs their own provenance does not support.

    Returns ``(active, retired)``. A retired belief is durably superseded in
    the store (its row is kept as history) and is excluded from the active
    set whether or not that write succeeded - an unsupported claim must never
    reach a decision. Beliefs that make no resource claim (procedural lessons,
    other semantic statements) are never touched.
    """
    kept: list[Belief] = []
    retired: list[Belief] = []
    getter = getattr(memory, "get_episode", None)
    for belief in beliefs:
        if belief.category != "semantic" or belief_polarity(belief.statement) is None:
            kept.append(belief)
            continue
        episodes = []
        if callable(getter):
            for episode_id in (belief.provenance or {}).get("episode_ids") or []:
                try:
                    episode = getter(episode_id)
                except Exception:
                    episode = None
                if episode is not None:
                    episodes.append(episode)
        if belief_is_supported(belief, episodes):
            kept.append(belief)
            continue
        retired.append(belief)
        try:
            store.supersede_belief(belief.belief_id)
        except Exception:
            pass  # still excluded from the active set: fail closed
    return kept, retired


def retire_opposite_beliefs(store, beliefs: list[Belief], guidance: list[MemoryGuidance]) -> int:
    """Newest evidence per subject wins (K5).

    When a semantic belief about one subject (capability, action, resource) is
    derived from the newest episode, every ACTIVE semantic belief about the
    same subject with the OPPOSITE polarity is superseded: a later verified
    failure withdraws an earlier "is achievable", a later verified success or
    denial withdraws an earlier negative belief. History is preserved
    (superseded rows stay in the store); only the active set changes.

    Returns the number of beliefs retired. Best-effort: never raises.
    """
    subjects: dict[str, str] = {}
    for g in guidance:
        if g.category in ("prefer", "avoid") and g.capability and g.action and g.resource:
            subjects[f"{g.capability}/{g.action} on {g.resource!r} "] = g.category
    if not subjects:
        return 0
    retired = 0
    for b in beliefs:
        if b.category != "semantic":
            continue
        prefix = next((p for p in subjects if b.statement.startswith(p)), None)
        if prefix is None:
            continue
        polarity = subjects[prefix]
        try:
            active = store.list_beliefs(category="semantic", limit=1000)
        except Exception:
            return retired
        for row in active:
            if row.belief_id == b.belief_id or not row.statement.startswith(prefix):
                continue
            other = belief_polarity(row.statement)
            if other is not None and other != polarity:
                try:
                    store.supersede_belief(row.belief_id)
                    retired += 1
                except Exception:
                    pass
    return retired


def _dedupe(beliefs: list[Belief]) -> list[Belief]:
    best: dict[tuple, Belief] = {}
    order: list[tuple] = []
    for b in beliefs:
        key = (b.category, b.statement)
        if key not in best or b.confidence > best[key].confidence:
            best[key] = b
            order.append(key)
    seen: set = set()
    out: list[Belief] = []
    for key in order:
        if key in seen:
            continue
        seen.add(key)
        out.append(best[key])
    out.sort(key=lambda b: (-b.importance, b.created_at))
    return out
