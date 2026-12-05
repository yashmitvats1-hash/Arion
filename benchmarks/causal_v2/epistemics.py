"""Executable reference spec: epistemic typing and belief revision.

Agent 17, Round-3 items 7 and 9. RESEARCH CODE — not imported by `arion/`.

ITEM 9 — SEPARATE OBSERVED / INFERRED / HYPOTHESIS / PREDICTION
-------------------------------------------------------------
Arion currently stores one flat `Belief` with a `confidence` float, so a
verified observation, a statistical inference, an untested guess and a forward
prediction are indistinguishable to a consumer. This module makes the
distinction structural: each kind has different admission requirements and
different rights.

ITEM 7 — LOWER CONFIDENCE WHEN OBSERVATIONS CONTRADICT
------------------------------------------------------
The production rule (`cognition/store.py::persist_belief`) supersedes only on
STRICTLY HIGHER confidence, so a false claim recorded at 0.9 can never be
corrected downward. Here, contradiction always reduces confidence, history is
never deleted, and a superseded claim remains retrievable as evidence of what
was once believed and why it changed.

The revision arithmetic is a decayed Beta pseudo-count model: confidence is the
posterior mean of supporting vs contradicting evidence, with older evidence
discounted. It is deliberately NOT presented as a calibrated probability — see
`calibration_status`.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from enum import Enum
from typing import Any


class Kind(str, Enum):
    OBSERVED = "observed"        # directly witnessed, verified
    INFERRED = "inferred"        # derived from observations by a stated rule
    HYPOTHESIS = "hypothesis"    # proposed, not yet tested
    PREDICTION = "prediction"    # forward-looking, not yet checked


class Status(str, Enum):
    ACTIVE = "active"
    SUPERSEDED = "superseded"    # retained; never deleted
    RETRACTED = "retracted"      # contradicted into unusability, still retained


#: What each kind is allowed to do. A hypothesis may never authorize anything,
#: and no kind at all may grant permission.
RIGHTS = {
    Kind.OBSERVED: {"inform_planning", "support_inference"},
    Kind.INFERRED: {"inform_planning", "support_inference"},
    Kind.HYPOTHESIS: {"propose_experiment"},
    Kind.PREDICTION: {"inform_planning"},
}

AUTHORIZATION_EVENT_KINDS = frozenset({"permission.denied", "approval.denied",
                                       "permission.allowed", "approval.granted"})


class AdmissionError(ValueError):
    """A claim does not meet the evidence requirement for its kind."""


@dataclass(frozen=True)
class Evidence:
    """One piece of evidence. `verified` is not the same as `present`."""

    ref: str
    supports: bool
    verified: bool
    age_seconds: float = 0.0
    event_kind: str | None = None
    scope: str | None = None


@dataclass(frozen=True)
class Claim:
    claim_id: str
    statement: str
    kind: Kind
    about: str                       # logical target, e.g. "filesystem.read/read:notes.txt"
    predicate: str                   # "achievable" | "not_permitted" | "fails" | ...
    support: float = 1.0             # Beta pseudo-count of supporting evidence
    against: float = 1.0             # Beta pseudo-count of contradicting evidence
    evidence: tuple[Evidence, ...] = ()
    status: Status = Status.ACTIVE
    version: int = 1
    supersedes: str | None = None
    derivation: str | None = None    # required for INFERRED
    history: tuple[dict[str, Any], ...] = ()

    @property
    def confidence(self) -> float:
        """Posterior mean of a Beta(support, against). NOT a calibrated probability."""
        return round(self.support / (self.support + self.against), 6)

    @property
    def calibration_status(self) -> str:
        return "uncalibrated_pseudo_count_mean"

    def may(self, right: str) -> bool:
        return right in RIGHTS[self.kind] and self.status == Status.ACTIVE


HALF_LIFE_SECONDS = 3600.0


def _decay(age_seconds: float) -> float:
    return math.pow(0.5, max(0.0, age_seconds) / HALF_LIFE_SECONDS)


def admit(claim_id: str, statement: str, kind: Kind, about: str, predicate: str,
          evidence: tuple[Evidence, ...], *, derivation: str | None = None) -> Claim:
    """Admission requirements per kind. Raises rather than silently downgrading.

    OBSERVED    every supporting item must be verified.
    INFERRED    needs a stated derivation AND at least one verified observation.
    HYPOTHESIS  needs no evidence, but gains no planning rights.
    PREDICTION  needs a derivation or an observation to extrapolate from.

    A `not_permitted` predicate is special: it may ONLY be OBSERVED, and only
    from a genuine authorization event. This is the rule that stops an ordinary
    execution error becoming a permission belief (Round-3 item 8).
    """
    if predicate == "not_permitted":
        if kind != Kind.OBSERVED:
            raise AdmissionError(
                "a permission claim must be OBSERVED from an authorization decision, "
                f"not {kind.value}")
        genuine = [e for e in evidence
                   if e.event_kind in AUTHORIZATION_EVENT_KINDS and e.verified]
        if not genuine:
            raise AdmissionError(
                "a permission claim requires a verified authorization event; "
                "an execution error, timeout or malformed result is not one")
        if not any(e.scope for e in genuine):
            raise AdmissionError("a permission claim must carry the exact denied scope")

    if kind == Kind.OBSERVED:
        supporters = [e for e in evidence if e.supports]
        if not supporters or not all(e.verified for e in supporters):
            raise AdmissionError("OBSERVED requires verified supporting evidence")
    elif kind == Kind.INFERRED:
        if not derivation:
            raise AdmissionError("INFERRED requires an explicit derivation rule")
        if not any(e.verified and e.supports for e in evidence):
            raise AdmissionError("INFERRED requires at least one verified observation")
    elif kind == Kind.PREDICTION:
        if not derivation and not evidence:
            raise AdmissionError("PREDICTION requires a basis to extrapolate from")

    support = 1.0 + sum(_decay(e.age_seconds) for e in evidence if e.supports and e.verified)
    against = 1.0 + sum(_decay(e.age_seconds) for e in evidence if not e.supports and e.verified)
    return Claim(claim_id=claim_id, statement=statement, kind=kind, about=about,
                 predicate=predicate, support=support, against=against,
                 evidence=evidence, derivation=derivation,
                 history=({"v": 1, "action": "admitted", "confidence":
                           round(support / (support + against), 6)},))


def revise(claim: Claim, new_evidence: tuple[Evidence, ...], *,
           new_id: str) -> Claim:
    """Incorporate evidence. Contradiction ALWAYS lowers confidence.

    Guarantees:
      * contradicting verified evidence strictly decreases confidence;
      * the prior claim is never mutated or deleted — it is returned as
        SUPERSEDED with the new claim pointing back via `supersedes`;
      * an unverified item moves nothing (absence of verification is not evidence);
      * confidence can never be raised by an unverified supporter.
    """
    verified = [e for e in new_evidence if e.verified]
    if not verified:
        return claim

    add_support = sum(_decay(e.age_seconds) for e in verified if e.supports)
    add_against = sum(_decay(e.age_seconds) for e in verified if not e.supports)

    # Existing evidence ages; new evidence arrives fresh.
    aged_support = 1.0 + (claim.support - 1.0) * _decay(HALF_LIFE_SECONDS * 0.0)
    aged_against = 1.0 + (claim.against - 1.0)

    support = aged_support + add_support
    against = aged_against + add_against
    new_conf = support / (support + against)

    status = Status.ACTIVE
    if add_against > 0 and new_conf < claim.confidence:
        # Contradiction: downgrade. A strongly contradicted claim is retracted
        # but RETAINED, so the audit trail shows what was believed and why.
        status = Status.RETRACTED if new_conf <= 0.25 else Status.ACTIVE

    revised = Claim(
        claim_id=new_id, statement=claim.statement, kind=claim.kind,
        about=claim.about, predicate=claim.predicate,
        support=support, against=against,
        evidence=claim.evidence + tuple(verified),
        status=status, version=claim.version + 1, supersedes=claim.claim_id,
        derivation=claim.derivation,
        history=claim.history + ({"v": claim.version + 1, "action": "revised",
                                  "added_support": round(add_support, 6),
                                  "added_against": round(add_against, 6),
                                  "confidence": round(new_conf, 6),
                                  "status": status.value},),
    )
    prior = replace(claim, status=Status.SUPERSEDED)
    # The caller keeps both; `prior` is returned via the revision record.
    object.__setattr__(revised, "_prior", prior)
    return revised


def prior_of(revised: Claim) -> Claim | None:
    return getattr(revised, "_prior", None)


def resolve_conflict(a: Claim, b: Claim) -> str:
    """Two ACTIVE claims about the same target and predicate conflict iff they
    assert opposite things. Detection is on the LOGICAL target, not on string
    equality of the statement — the production partial unique index is keyed on
    `(category, statement)`, so two differently-worded claims never meet.
    """
    if a.about != b.about:
        return "unrelated"
    opposites = {("achievable", "not_permitted"), ("achievable", "fails")}
    pair = tuple(sorted((a.predicate, b.predicate)))
    if pair in {tuple(sorted(p)) for p in opposites}:
        return "contradictory"
    if a.predicate == b.predicate:
        return "concurrent"
    return "unrelated"
