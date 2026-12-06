"""Canonical knowledge-promotion contract (Round 2.2).

ONE definition of what experience may become positive knowledge, shared by
every consumer: guidance (``memory.guidance``), reflection
(``memory.reflector``) and belief derivation (``cognition.deriver``).

Positive knowledge - a ``prefer`` guidance entry, an "is achievable" belief,
a success lesson - may be created only when ALL of:

  K1  the source episode's task was ACHIEVED: every required step SUCCEEDED
      and no step was IN_DOUBT;
  K2  the episode names at least one step whose outcome was verified;
  K3  the episode's verification block accounts for every step and never names
      a step that did not succeed as passed.

Failed, skipped, denied, unexecuted, unverifiable and in-doubt outcomes never
generate positive achievement knowledge. They are facts about THIS attempt,
not about the resource.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from arion.memory.models import Episode

# Verification-block keys that name a step whose outcome is NOT success.
NON_SUCCESS_KEYS = (
    "failed", "skipped", "denied", "unverifiable", "in_doubt", "not_run",
)
# Every per-step key a verification block may carry.
STEP_KEYS = ("passed",) + NON_SUCCESS_KEYS

SUCCESS_EPISODE_OUTCOMES = ("completed", "recovered")

# Typed `Episode.failures` records that are NOT evidence about a resource:
# the step was never performed (skipped_work) or claims success with no
# verification policy (unverified). They exist so avoided and unverified work
# is auditable; guidance and belief derivation must ignore them.
NON_EXECUTION_FAILURE_CATEGORIES = frozenset({"skipped_work", "unverified"})


def is_execution_failure(failure: Any) -> bool:
    """A step-level failure that really happened during execution."""
    return (
        isinstance(failure, dict)
        and failure.get("step") is not None
        and failure.get("category") not in NON_EXECUTION_FAILURE_CATEGORIES
    )


@dataclass(frozen=True)
class PromotionVerdict:
    promotable: bool
    reason: str
    verified_steps: tuple[int, ...] = ()


def _verification(episode: Episode) -> dict[str, Any]:
    verification = episode.verification
    return verification if isinstance(verification, dict) else {}


def _indices(verification: dict[str, Any], key: str) -> set[int]:
    out: set[int] = set()
    for value in verification.get(key) or []:
        if isinstance(value, int) and not isinstance(value, bool):
            out.add(value)
    return out


def _plan_indices(episode: Episode) -> set[int]:
    return {
        entry.get("index") for entry in episode.plan_summary
        if isinstance(entry, dict) and isinstance(entry.get("index"), int)
        and not isinstance(entry.get("index"), bool)
    }


def _required_indices(episode: Episode, verification: dict[str, Any],
                      plan_indices: set[int]) -> set[int]:
    """The steps the episode's own evidence says were REQUIRED.

    A current episode records ``required`` explicitly. An older episode
    predates the distinction, when every step was required.
    """
    required = verification.get("required")
    if isinstance(required, list):
        return {i for i in required
                if isinstance(i, int) and not isinstance(i, bool)}
    return plan_indices


def episode_achieved(episode: Episode) -> bool:
    """K1: the source task satisfied P0, P1 and P2 - on the RECORDED EVIDENCE.

    A stored ``outcome`` of ``completed``/``recovered`` and a stored
    ``achieved: true`` are CLAIMS; they are never trusted on their own. What
    decides is the episode's own step-level evidence:

      * the episode names a plan, and that plan has at least one required step
        (P0 - an episode with no required work proves nothing);
      * no step is IN_DOUBT (P2);
      * every required step is named in ``passed`` and in NO non-success list
        (P1).

    An explicit ``achieved: false`` is authoritative in the negative. A legacy
    episode (no ``required`` list, no ``achieved`` flag - written by pre-fix
    code) is therefore revalidated here: it is promotable only if its
    verification block positively accounts for every step as passed. A legacy
    record that merely says "completed" while its steps were skipped, failed,
    unexecuted or unaccounted for is refused.
    """
    if episode.outcome not in SUCCESS_EPISODE_OUTCOMES:
        return False
    verification = _verification(episode)
    if _indices(verification, "in_doubt"):
        return False
    achieved = verification.get("achieved")
    if isinstance(achieved, bool) and not achieved:
        return False
    plan_indices = _plan_indices(episode)
    if not plan_indices:
        return False
    required = _required_indices(episode, verification, plan_indices)
    if not required:
        return False
    non_success: set[int] = set()
    for key in NON_SUCCESS_KEYS:
        non_success |= _indices(verification, key)
    if required & non_success:
        return False
    return required.issubset(_indices(verification, "passed"))


def verified_steps(episode: Episode) -> tuple[int, ...]:
    """K2: the steps whose outcome the episode records as verified."""
    return tuple(sorted(_indices(_verification(episode), "passed")))


def verification_is_consistent(episode: Episode) -> bool:
    """K3: every step accounted for, and nothing non-succeeded named as passed."""
    verification = _verification(episode)
    plan_indices = _plan_indices(episode)
    if not plan_indices:
        return False  # no plan evidence at all: nothing to promote
    accounted: set[int] = set()
    for key in STEP_KEYS:
        accounted |= _indices(verification, key)
    if not plan_indices.issubset(accounted):
        return False
    succeeded = {
        entry.get("index") for entry in episode.plan_summary
        if isinstance(entry, dict) and entry.get("status") == "succeeded"
    }
    return _indices(verification, "passed").issubset(succeeded)


def promotion_verdict(episode: Episode) -> PromotionVerdict:
    """The single promotion decision for one episode."""
    if not episode_achieved(episode):
        return PromotionVerdict(False, "task was not achieved (K1)")
    steps = verified_steps(episode)
    if not steps:
        return PromotionVerdict(False, "no verified step (K2)")
    if not verification_is_consistent(episode):
        return PromotionVerdict(
            False, "verification block does not account for every step (K3)")
    return PromotionVerdict(True, "achieved and verified", steps)


def denial_for_action(episode: Episode, capability: str | None,
                      action: str | None) -> dict[str, Any] | None:
    """The denial decision for this capability/action when no resource is named.

    Some capabilities declare no resource kind, so the authorization decision
    cannot name a target (the engine never stores raw params as a resource).
    The decision is still an exact fact about THIS capability/action under the
    scope the step required, and only about that:

      * the episode records at least one denial;
      * the episode planned a step of exactly this capability/action;
      * the denial names a scope, and it is the scope that step required.

    A denial decided under another scope, an ordinary execution error, a
    timeout or an HTTP error is never a denial for this action.
    """
    authorization = episode.authorization
    if not isinstance(authorization, dict):
        return None
    denials = [
        d for d in authorization.get("denials") or []
        if isinstance(d, dict)
    ]
    if not denials:
        return None
    steps = [
        entry for entry in episode.plan_summary
        if isinstance(entry, dict)
        and entry.get("capability") == capability
        and entry.get("action") == action
    ]
    if not steps:
        return None
    scopes = {
        entry.get("scope") for entry in steps
        if isinstance(entry.get("scope"), str) and entry.get("scope")
    }
    for denial in denials:
        scope = denial.get("scope")
        if not isinstance(scope, str) or not scope:
            continue  # a denial that names no scope is not an exact decision
        if scopes and scope not in scopes:
            continue  # decided under a different scope
        return denial
    return None


def has_denial_for(episode: Episode, resource: str | None, *,
                   capability: str | None = None,
                   action: str | None = None) -> bool:
    """K4: a recorded authorization denial for exactly this resource.

    A permission belief may cite only a denial record, and only one that was
    made about THIS action under the scope this action requires:

      * the denial names the resource (an exact match on the recorded value);
      * the episode shows a step of this capability/action (when given);
      * the denial names a scope, and that scope is the scope the step
        required. A decision made under a different scope says nothing about
        this action's permission.

    An ordinary execution error, a timeout, a missing file, a verification
    failure or an unregistered capability is never a denial.
    """
    if resource is None:
        return False
    authorization = episode.authorization
    if not isinstance(authorization, dict):
        return False
    denials = [
        d for d in authorization.get("denials") or []
        if isinstance(d, dict) and d.get("resource") == resource
    ]
    if not denials:
        return False
    if capability is None and action is None:
        return True
    steps = [
        entry for entry in episode.plan_summary
        if isinstance(entry, dict)
        and (capability is None or entry.get("capability") == capability)
        and (action is None or entry.get("action") == action)
    ]
    if not steps:
        return False
    scopes = {
        entry.get("scope") for entry in steps
        if isinstance(entry.get("scope"), str) and entry.get("scope")
    }
    for denial in denials:
        scope = denial.get("scope")
        if not isinstance(scope, str) or not scope:
            continue  # a denial that names no scope is not an exact decision
        if scopes and scope not in scopes:
            continue  # decided under a different scope
        return True
    return False


def execution_failure_for(episode: Episode, resource: str | None) -> dict[str, Any] | None:
    """A real execution failure (step-level) for exactly this resource."""
    if resource is None:
        return None
    by_step = {
        entry.get("step"): entry for entry in episode.resources
        if isinstance(entry, dict) and entry.get("resource") == resource
    }
    for failure in episode.failures:
        if not is_execution_failure(failure):
            continue  # a task-level note or a typed non-execution record
        if failure.get("step") in by_step:
            return failure
    return None
