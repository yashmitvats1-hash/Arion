"""Deterministic belief derivation (ADR-014).

Turns experience (episodes + reflections + guidance) into structured beliefs
with FULL provenance:

  every derived belief carries:
    - provenance: source episode/reflection/guidance ids + the canonical
      SUBJECT key the claim is about (round 2.2)
    - confidence (mapped from reflection confidence / importance)
    - timestamps (created_at/updated_at)
    - source marker ("deterministic" | "model")

MEMORY-PROMOTION CONTRACT (round 2.2). A belief is a claim about the world, so
it may only be derived from evidence that actually supports it:

  * "is achievable"  <- a VERIFIED success (episode outcome ``completed`` with
                        passed, non-unverifiable steps, no skipped required
                        step). Skipped, denied, failed, unverifiable,
                        in-doubt and never-run outcomes can NEVER produce it.
  * "is not permitted" <- AUTHORIZATION evidence ONLY: a ``denied`` episode
                        whose guidance came from the authorization layer
                        (strategy ``defer``). An ordinary execution error is
                        never permission evidence.
  * "fails (<category>)" <- an executed failure (category from the episode).
  * nothing             <- skipped/unexecuted work: nothing was attempted, so
                        nothing was learned about achievability or permission.

RECONCILIATION. Beliefs about the same subject (see :func:`subject_key`) may
not contradict each other in the ACTIVE set. At most one claim survives per
subject, chosen by precedence then confidence; the others are not emitted.
Correction history is preserved by episodic memory (every observation keeps
its outcome, verification status and timestamps) and by the belief store's
append-only supersession.

INFORMATIONAL ONLY: beliefs can never authorize anything.
"""

from __future__ import annotations

from typing import Protocol

from arion.cognition.models import Belief
from arion.memory.guidance import MemoryGuidance
from arion.memory.models import Episode, Reflection
from arion.state.models import new_id, utcnow

_CONFIDENCE_MAP = {"low": 0.4, "medium": 0.7, "high": 0.9}

# Precedence between competing claims about ONE subject. Verified success is
# the strongest statement about achievability; authorization denial is a
# statement about permission (a different axis) but must still not sit beside
# an achievable claim for the same subject without reconciliation.
_PRECEDENCE = {"achievable": 3, "not_permitted": 2, "fails": 1}


class BeliefDeriver(Protocol):
    """Derives beliefs from experience."""

    def derive(self, episodes: list[Episode], reflections: list[Reflection], guidance: list[MemoryGuidance]) -> list[Belief]: ...


def subject_key(capability: str | None, action: str | None,
                resource: str | None) -> str | None:
    """Canonical identity of WHAT a belief is about.

    Reconciliation and supersession are keyed on this, not on the English
    statement, so "is achievable" and "is not permitted" for the same
    capability/action/resource are recognisably about the same thing.
    """
    if not capability or not action:
        return None
    return f"{capability}/{action}|{resource if resource is not None else ''}"


def _provenance_for(episode: Episode, reflection: Reflection | None,
                    guidance: MemoryGuidance | None,
                    subject: str | None = None) -> dict[str, list[str]]:
    prov = {
        "episode_ids": [episode.episode_id],
        "reflection_ids": [reflection.reflection_id] if reflection else [],
        "guidance_ids": [guidance.guidance_id] if guidance else [],
    }
    if subject:
        prov["subject_keys"] = [subject]
    return prov


def _confidence(reflection: Reflection | None, importance: float) -> float:
    base = _CONFIDENCE_MAP.get(reflection.confidence, 0.5) if reflection else 0.5
    return round(min(1.0, base * (0.5 + 0.5 * importance)), 3)


def _has_authorization_evidence(episode: Episode, guidance: MemoryGuidance) -> bool:
    """True only when the DENIAL came from the authorization/approval layer.

    Two independent signals must agree: the episode must be a ``denied``
    episode, and the guidance must carry the authorization strategy marker
    (``defer``). An execution failure carrying the word "denied" in an error
    string is not permission evidence.
    """
    return episode.outcome == "denied" and guidance.strategy == "defer"


def _verified_success(episode: Episode) -> bool:
    """The mirror of the memory-promotion contract's success gate."""
    if episode.outcome != "completed":
        return False
    verification = episode.verification or {}
    if not (verification.get("passed") or []):
        return False
    if verification.get("unverifiable"):
        return False
    if verification.get("skipped_required"):
        return False
    return verification.get("outcome") in (None, "succeeded")


def _claim_for(episode: Episode, guidance: MemoryGuidance) -> tuple[str, str] | None:
    """(claim kind, statement) for one guidance entry, or None for no claim."""
    subject_resource = repr(guidance.resource)
    head = f"{guidance.capability}/{guidance.action} on {subject_resource}"
    if guidance.category == "prefer":
        if not _verified_success(episode):
            return None
        return "achievable", f"{head} is achievable"
    if guidance.category == "avoid":
        if _has_authorization_evidence(episode, guidance):
            return "not_permitted", f"{head} is not permitted by current policy"
        # Ordinary execution failure: a statement about reliability, never
        # about permission.
        category = next(
            (f.get("category") for f in episode.failures if f.get("category")),
            "execution",
        )
        return "fails", f"{head} fails ({category})"
    return None


class DeterministicBeliefDeriver:
    """Rule-based belief derivation: deterministic, offline, explainable.

    Rules (round 2.2 memory-promotion contract):
      - verified success    -> semantic: "X on R is achievable"
      - authorization denial-> semantic: "X on R is not permitted by current policy"
      - executed failure    -> semantic: "X on R fails (category)"
      - skipped / unexecuted-> NO belief (nothing was attempted)
      - reflection lesson   -> procedural belief: how-to lesson (bounded)
      - recommendation      -> procedural belief: recommended future behavior
    One active claim per subject, highest precedence then confidence.
    """

    def derive(self, episodes: list[Episode], reflections: list[Reflection],
               guidance: list[MemoryGuidance]) -> list[Belief]:
        ref_by_ep = {r.episode_id: r for r in reflections}
        ep_by_id = {e.episode_id: e for e in episodes}

        # --- semantic claims, reconciled per subject -----------------------
        winners: dict[str, tuple[int, float, str, str, Episode, MemoryGuidance]] = {}
        for g in guidance:
            ep = ep_by_id.get(g.episode_id)
            if ep is None:
                continue
            subject = subject_key(g.capability, g.action, g.resource)
            if subject is None:
                continue
            claim = _claim_for(ep, g)
            if claim is None:
                continue
            kind, statement = claim
            ref = ref_by_ep.get(ep.episode_id)
            conf = _confidence(ref, g.importance)
            score = (_PRECEDENCE[kind], conf)
            current = winners.get(subject)
            if current is None or score > current[:2]:
                winners[subject] = (score[0], score[1], statement, kind, ep, g)

        beliefs: list[Belief] = []
        for subject, (_prec, _conf, statement, _kind, ep, g) in winners.items():
            ref = ref_by_ep.get(ep.episode_id)
            beliefs.append(Belief(
                belief_id=new_id("belief"),
                category="semantic",
                statement=statement,
                confidence=_confidence(ref, g.importance),
                importance=g.importance,
                provenance=_provenance_for(ep, ref, g, subject),
                source="deterministic",
            ))

        # --- procedural beliefs from reflections (bounded statements) ------
        for ref in reflections:
            prov = {"episode_ids": [ref.episode_id],
                    "reflection_ids": [ref.reflection_id],
                    "guidance_ids": []}
            conf = _CONFIDENCE_MAP.get(ref.confidence, 0.5)
            if ref.lesson:
                beliefs.append(Belief(
                    belief_id=new_id("belief"), category="procedural",
                    statement=ref.lesson[:500], confidence=conf,
                    importance=ref.importance, provenance=prov,
                    source="deterministic",
                ))
        return _dedupe(beliefs)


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


def subject_of(belief: Belief) -> str | None:
    """The canonical subject a persisted belief was derived about."""
    keys = (belief.provenance or {}).get("subject_keys") or []
    return keys[0] if keys else None
