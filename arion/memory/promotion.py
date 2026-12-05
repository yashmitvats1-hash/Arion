"""The ONE memory-promotion contract (Round 2.2 / Agent 3 contract).

Learning is a *promotion*: an observation becomes positive knowledge only
when the evidence for it is real. This module is the single place that
decides what may cross that line, and every memory writer goes through it:

  * `classify_guidance`  - one episode + its reflection -> what may be
    published as planning guidance / used to derive beliefs.
  * `guard_beliefs`      - the final gate on derived beliefs.
  * `contradiction_for`  - supersedes stale achievability claims while
    preserving immutable history (R21-C12).

Everything here is deterministic and offline-testable. Nothing in this module
authorizes anything.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Iterable

from arion.state.models import Achievement, StepOutcome
from arion.state.outcomes import KNOWN_VERIFICATION_POLICIES

POSITIVE_EPISODE_OUTCOMES: frozenset[str] = frozenset({"completed"})

SUCCESS_CLAIM_MARKERS: tuple[str, ...] = (
    "is achievable",
    "achievable",
    "succeeded",
    "successfully",
    "works reliably",
    "is reliable",
    "recommended",
    "prefer ",
    "always works",
)

MAX_STORED_OUTCOMES = 12


def _as_list(value: Any) -> list:
    if value is None:
        return []
    if isinstance(value, (list, tuple, set, frozenset)):
        return list(value)
    return [value]


def _outcome_values(raw: Any) -> set[str]:
    """Canonical outcome values from `["0:succeeded", ...]` or `["succeeded"]`."""
    out: set[str] = set()
    for item in _as_list(raw):
        text = str(item).strip().lower()
        if not text:
            continue
        if ":" in text:
            text = text.rsplit(":", 1)[-1].strip()
        out.add(text)
    return out


def episode_has_authorization_denial(episode: Any) -> bool:
    """True only when the episode carries an ACTUAL authorization decision."""
    authz = getattr(episode, "authorization", None)
    if isinstance(authz, dict):
        return bool(authz.get("denials"))
    if authz is None:
        return False
    denials = getattr(authz, "denials", None)
    return bool(denials) if denials is not None else bool(getattr(authz, "denied", False))


def episode_has_execution_failure(episode: Any) -> bool:
    return bool(_as_list(getattr(episode, "failures", None)))


def episode_achievement(episode: Any) -> Achievement:
    """The task-level achievement an episode is evidence for (MEM-1 / MEM-2).

    Re-derives achievement from the episode's own durable record; a stored
    `achievement` label may only take away (preserving `in_doubt` or demoting
    an otherwise-`achieved` derivation to `unverified`), never grant positive
    achievement on its own.
    """
    stored = getattr(episode, "achievement", None)
    outcome = str(getattr(episode, "outcome", "") or "").strip().lower()
    if "denied" in outcome:
        return Achievement.NOT_ACHIEVED
    if "recover" in outcome:
        return Achievement.IN_DOUBT
    if outcome not in POSITIVE_EPISODE_OUTCOMES:
        return Achievement.NOT_ACHIEVED
    plan_rows = _as_list(getattr(episode, "plan_summary", None))
    optional_indices = {
        row.get("index")
        for row in plan_rows
        if isinstance(row, dict) and row.get("required") is False
    }
    required_failures = [
        f for f in _as_list(getattr(episode, "failures", None))
        if not isinstance(f, dict)
        or not optional_indices
        or f.get("step") not in optional_indices
        or f.get("category") in ("interrupted", "recovery_required", "in_doubt")
    ]
    if required_failures:
        return Achievement.UNVERIFIED
    verification = getattr(episode, "verification", None)
    if isinstance(verification, dict):
        req_failed = [
            idx for idx in (verification.get("failed") or [])
            if not optional_indices or idx not in optional_indices
        ]
        if (
            req_failed
            or verification.get("unverifiable")
            or verification.get("non_terminal")
            or verification.get("skipped_required")
        ):
            return Achievement.UNVERIFIED
        passed = list(verification.get("passed") or [])
        if not passed:
            return Achievement.UNVERIFIED
        policies = verification.get("policies")
        if isinstance(policies, dict):
            for idx in passed:
                pol = policies.get(str(idx))
                if pol is None:
                    pol = policies.get(idx)
                if not isinstance(pol, str) or pol not in KNOWN_VERIFICATION_POLICIES:
                    return Achievement.UNVERIFIED
    else:
        return Achievement.UNVERIFIED

    required_statuses: set[str] = set()
    has_required_succeeded = False
    for row in plan_rows:
        if not isinstance(row, dict):
            return Achievement.UNVERIFIED
        st = str(row.get("status", "")).strip().lower()
        req = False if row.get("required") is False else True
        if st == StepOutcome.SUCCEEDED.value:
            if req:
                has_required_succeeded = True
        elif st in (StepOutcome.SKIPPED.value, StepOutcome.FAILED.value) and not req:
            continue
        else:
            return Achievement.UNVERIFIED
        if req:
            required_statuses.add(st)
    action_statuses: set[str] = set()
    for pos, row in enumerate(_as_list(getattr(episode, "actions", None))):
        if pos in optional_indices:
            continue
        if isinstance(row, dict) and row.get("status") is not None:
            action_statuses.add(str(row["status"]).strip().lower())
    recorded = _outcome_values(getattr(episode, "step_outcomes", None))
    if recorded and not optional_indices and not recorded <= {StepOutcome.SUCCEEDED.value, StepOutcome.SKIPPED.value}:
        return Achievement.UNVERIFIED
    if action_statuses and not action_statuses <= {StepOutcome.SUCCEEDED.value, StepOutcome.SKIPPED.value}:
        return Achievement.UNVERIFIED
    if _as_list(getattr(episode, "plan_summary", None)) and not has_required_succeeded:
        return Achievement.UNVERIFIED
    if not required_statuses and not action_statuses and not recorded:
        return Achievement.UNVERIFIED
    if isinstance(stored, str):
        if stored == Achievement.IN_DOUBT.value:
            return Achievement.IN_DOUBT
        if stored != Achievement.ACHIEVED.value:
            try:
                Achievement(stored)
                return Achievement.UNVERIFIED
            except ValueError:
                pass
    return Achievement.ACHIEVED


def lesson_claims_success(text: str | None) -> bool:
    if not text:
        return False
    lowered = text.lower()
    return any(marker in lowered for marker in SUCCESS_CLAIM_MARKERS)


@dataclass
class PromotionDecision:
    """What may be promoted from one episode."""

    achievement: Achievement
    allow_positive: bool
    allow_permission_belief: bool
    allow_negative_observation: bool
    reasons: list[str] = field(default_factory=list)
    evidence: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "achievement": self.achievement.value,
            "allow_positive": self.allow_positive,
            "allow_permission_belief": self.allow_permission_belief,
            "allow_negative_observation": self.allow_negative_observation,
            "reasons": list(self.reasons),
            "evidence": dict(self.evidence),
        }


def classify_guidance(episode: Any, reflection: Any | None = None) -> PromotionDecision:
    """Decide what one episode may be promoted to (rules P1-P3)."""
    achievement = episode_achievement(episode)
    denied = episode_has_authorization_denial(episode)
    failed = episode_has_execution_failure(episode)
    step_outcomes = sorted(_outcome_values(getattr(episode, "step_outcomes", None)))
    reasons: list[str] = []
    if achievement is Achievement.ACHIEVED:
        reasons.append("task achieved: required work executed and authoritatively verified")
    else:
        reasons.append(f"task not achieved ({achievement.value}): no positive success knowledge")
    if denied:
        reasons.append("actual authorization denial present")
    if failed:
        reasons.append("execution/verification failures recorded")
    return PromotionDecision(
        achievement=achievement,
        allow_positive=achievement is Achievement.ACHIEVED,
        allow_permission_belief=denied,
        allow_negative_observation=failed or denied,
        reasons=reasons,
        evidence={
            "episode_id": getattr(episode, "episode_id", None),
            "outcome": getattr(episode, "outcome", None),
            "achievement": achievement.value,
            "authorization_denied": denied,
            "failure_count": len(_as_list(getattr(episode, "failures", None))),
            "step_outcomes": step_outcomes[:MAX_STORED_OUTCOMES],
            "verification": getattr(episode, "verification", None),
        },
    )


def _guidance_category(g: Any) -> str:
    return str(getattr(g, "category", "") or "")


def filter_guidance(episode: Any, guidance: Iterable[Any]) -> list[Any]:
    """Drop guidance that the episode's evidence does not support (P1/P3)."""
    decision = classify_guidance(episode)
    kept: list[Any] = []
    for g in guidance:
        category = _guidance_category(g)
        if category == "prefer" and not decision.allow_positive:
            continue
        if category == "avoid" and not decision.allow_negative_observation:
            continue
        kept.append(g)
    return kept


def _provenance_list(belief: Any, key: str) -> list:
    prov = getattr(belief, "provenance", None)
    if not isinstance(prov, dict):
        return []
    return _as_list(prov.get(key))


def _episode_index(episodes: Iterable[Any]) -> dict[str, Any]:
    return {
        str(getattr(e, "episode_id", "")): e
        for e in episodes
        if getattr(e, "episode_id", None)
    }


def guard_beliefs(
    beliefs: Iterable[Any],
    episodes: Iterable[Any],
    reflections: Iterable[Any] | None = None,
) -> list[Any]:
    """Final gate on derived beliefs (P1-P5)."""
    by_id = _episode_index(episodes)
    kept: list[Any] = []
    for b in beliefs:
        statement = str(getattr(b, "statement", "") or "")
        lowered = statement.lower()
        is_permission_claim = "not permitted" in lowered
        is_achievability_claim = "achievable" in lowered and "not " not in lowered
        claims_success = is_achievability_claim or lesson_claims_success(statement)
        source_ids = _provenance_list(b, "episode_ids")
        sources = [by_id[eid] for eid in source_ids if eid in by_id]
        if not sources:
            if claims_success or is_permission_claim:
                continue
            kept.append(b)
            continue
        decisions = [classify_guidance(ep) for ep in sources]
        if claims_success and not any(d.allow_positive for d in decisions):
            continue
        if is_permission_claim and not any(d.allow_permission_belief for d in decisions):
            continue
        _record_evidence(b, sources, decisions)
        kept.append(b)
    return kept


def _verification_status(achievement: Achievement) -> str:
    return {
        Achievement.ACHIEVED: "verified",
        Achievement.UNVERIFIED: "unverifiable",
        Achievement.IN_DOUBT: "in_doubt",
    }.get(achievement, "not_verified")


def _record_evidence(belief: Any, sources: list, decisions: list) -> None:
    """Attach outcome/verification evidence to a belief's provenance."""
    prov = getattr(belief, "provenance", None)
    if not isinstance(prov, dict):
        return
    prov.setdefault("outcomes", sorted({
        str(getattr(ep, "outcome", "") or "unknown") for ep in sources
    }))
    prov.setdefault("achievements", sorted({d.achievement.value for d in decisions}))
    prov.setdefault("verification_status", sorted({
        _verification_status(d.achievement) for d in decisions
    }))
    prov.setdefault("denial_episode_ids", sorted({
        str(getattr(ep, "episode_id", "")) for ep, d in zip(sources, decisions)
        if d.allow_permission_belief and getattr(ep, "episode_id", None)
    }))


def contradiction_for(belief: Any, episodes: Iterable[Any]) -> Any | None:
    """P4: a corrected, LOWER-confidence revision when evidence contradicts."""
    statement = str(getattr(belief, "statement", "") or "")
    if not is_positive_achievability(statement):
        return None
    capability, action, resource = _parse_achievability(statement)
    if capability is None:
        return None
    best: Any | None = None
    for ep in episodes:
        decision = classify_guidance(ep)
        if decision.allow_positive:
            continue
        if not decision.allow_negative_observation:
            continue
        if not _episode_mentions(ep, capability, action, resource):
            continue
        if best is None or str(getattr(ep, "created_at", "")) >= str(getattr(best, "created_at", "")):
            best = ep
    if best is None:
        return None
    from arion.cognition.models import Belief
    from arion.state.models import new_id

    old_conf = float(getattr(belief, "confidence", 0.5) or 0.5)
    new_conf = round(max(0.05, old_conf - 0.2), 3)
    if new_conf >= old_conf:
        new_conf = round(old_conf / 2, 3)
    prov = dict(getattr(belief, "provenance", None) or {})
    prov["episode_ids"] = [
        str(v) for v in _as_list(prov.get("episode_ids"))
        if v is not None
    ] + ([str(best.episode_id)] if getattr(best, "episode_id", None) else [])
    prov["superseded_belief_ids"] = _as_list(prov.get("superseded_belief_ids")) + [
        str(getattr(belief, "belief_id", "") or "unknown")
    ]
    prov["correction_reasons"] = _as_list(prov.get("correction_reasons")) + [
        "contradicted by a later non-achieving episode"
    ]
    decision = classify_guidance(best)
    prov["outcomes"] = sorted(set(_as_list(prov.get("outcomes"))) | {
        str(getattr(best, "outcome", "") or "unknown")})
    prov["achievements"] = sorted(set(_as_list(prov.get("achievements"))) | {decision.achievement.value})
    prov["verification_status"] = sorted(set(_as_list(prov.get("verification_status"))) | {
        _verification_status(decision.achievement)})
    prov["denial_episode_ids"] = sorted(set(_as_list(prov.get("denial_episode_ids"))) | ({
        str(best.episode_id)} if decision.allow_permission_belief and getattr(best, "episode_id", None) else set()))
    return Belief(
        belief_id=new_id("belief"),
        category=str(getattr(belief, "category", "semantic")),
        statement=(
            f"{capability}/{action} on {resource!r} failed in the latest attempt "
            f"(outcome: {getattr(best, 'outcome', 'unknown')}); earlier success is "
            "retained in history but is no longer established"
        ),
        confidence=new_conf,
        importance=float(getattr(belief, "importance", 0.5) or 0.5),
        provenance=prov,
        source="deterministic",
    )


def is_positive_achievability(statement: str) -> bool:
    """True for a claim that something IS achievable (never for a correction)."""
    lowered = (statement or "").lower()
    return "achievable" in lowered and "not " not in lowered


def corrections_for(active_beliefs: Iterable[Any], episodes: Iterable[Any]) -> list[tuple[Any, Any]]:
    """(old_belief, corrected_belief) pairs for contradicted achievability claims."""
    out: list[tuple[Any, Any]] = []
    for b in active_beliefs:
        corrected = contradiction_for(b, episodes)
        if corrected is not None:
            out.append((b, corrected))
    return out


def resolve_episodes(memory: Any, ids: Iterable[str]) -> list[Any]:
    """Best-effort lookup of episodes by id (never raises)."""
    out: list[Any] = []
    for eid in ids:
        if not eid:
            continue
        try:
            ep = memory.get_episode(eid)
        except Exception:
            ep = None
        if ep is not None:
            out.append(ep)
    return out


_SUBJECT_RE = re.compile(
    r"^\s*(?P<cap>[^/\s]+)/(?P<act>[^\s]+)\s+on\s+"
    r"(?:'(?P<q>[^']*)'|\"(?P<qq>[^\"]*)\"|(?P<bare>\S+))"
)


def parse_subject(statement: str) -> tuple[str | None, str, str]:
    """(capability, action, resource) named by a belief statement, or None."""
    m = _SUBJECT_RE.match(statement or "")
    if not m:
        return None, "", ""
    resource = m.group("q")
    if resource is None:
        resource = m.group("qq")
    if resource is None:
        resource = m.group("bare")
    return m.group("cap"), m.group("act"), (resource or "").strip()


_parse_achievability = parse_subject


def _episode_mentions(ep: Any, capability: str, action: str, resource: str) -> bool:
    rows = [r for r in _as_list(getattr(ep, "resources", None)) if isinstance(r, dict)]
    if rows:
        for row in rows:
            if row.get("capability") != capability:
                continue
            if action and row.get("action") != action:
                continue
            if resource and str(row.get("resource") or "") != resource:
                continue
            return True
        return False
    if resource:
        return False
    for row in _as_list(getattr(ep, "actions", None)):
        if isinstance(row, dict) and row.get("capability") == capability and (
                not action or row.get("action") == action):
            return True
    return False


__all__ = [
    "Achievement",
    "POSITIVE_EPISODE_OUTCOMES",
    "PromotionDecision",
    "SUCCESS_CLAIM_MARKERS",
    "classify_guidance",
    "contradiction_for",
    "corrections_for",
    "is_positive_achievability",
    "parse_subject",
    "resolve_episodes",
    "episode_achievement",
    "episode_has_authorization_denial",
    "episode_has_execution_failure",
    "filter_guidance",
    "guard_beliefs",
    "lesson_claims_success",
]
