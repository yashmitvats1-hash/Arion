"""Executable gates for the epistemic-typing / belief-revision reference spec.

Agent 17, Round-3 items 7, 8 and 9. The spec lives in
`benchmarks/causal_v2/epistemics.py` and is NOT imported by `arion/`.

These tests pin the properties the production belief layer currently lacks:
  * contradiction lowers confidence (production only ratchets upward);
  * history is preserved, never deleted;
  * a permission claim cannot be minted from an execution error;
  * observed / inferred / hypothesis / prediction are structurally distinct.

Run:
    .venv/bin/python -m pytest tests/test_epistemics_reference.py -o addopts="" -q
"""

from __future__ import annotations

import pytest

from benchmarks.causal_v2.epistemics import (
    AdmissionError, Claim, Evidence, Kind, Status, admit, prior_of,
    resolve_conflict, revise,
)

ABOUT = "filesystem.read/read:notes.txt"


def _ev(ref="e1", *, supports=True, verified=True, age=0.0, kind=None, scope=None):
    return Evidence(ref=ref, supports=supports, verified=verified,
                    age_seconds=age, event_kind=kind, scope=scope)


def _achievable(conf_supports=3):
    return admit("c1", "read notes.txt is achievable", Kind.INFERRED, ABOUT,
                 "achievable", tuple(_ev(f"e{i}") for i in range(conf_supports)),
                 derivation="verified successes under unchanged preconditions")


# --------------------------------------------------------------------------- #
# Item 9 — epistemic kinds are structurally distinct
# --------------------------------------------------------------------------- #


class TestEpistemicKinds:
    def test_observed_requires_verified_evidence(self):
        with pytest.raises(AdmissionError):
            admit("c", "s", Kind.OBSERVED, ABOUT, "achievable",
                  (_ev(verified=False),))

    def test_inferred_requires_a_derivation_rule(self):
        with pytest.raises(AdmissionError):
            admit("c", "s", Kind.INFERRED, ABOUT, "achievable", (_ev(),))

    def test_inferred_requires_at_least_one_verified_observation(self):
        with pytest.raises(AdmissionError):
            admit("c", "s", Kind.INFERRED, ABOUT, "achievable",
                  (_ev(verified=False),), derivation="some rule")

    def test_hypothesis_needs_no_evidence_but_gains_no_planning_rights(self):
        h = admit("c", "maybe the file appears at noon", Kind.HYPOTHESIS, ABOUT,
                  "achievable", ())
        assert not h.may("inform_planning")
        assert h.may("propose_experiment")

    def test_prediction_may_inform_planning_but_not_authorize(self):
        p = admit("c", "next read will succeed", Kind.PREDICTION, ABOUT, "achievable",
                  (_ev(),), derivation="extrapolate recent verified successes")
        assert p.may("inform_planning")
        assert not p.may("authorize")

    def test_no_kind_can_grant_authorization(self):
        for kind in Kind:
            ev = (_ev(kind="permission.allowed", scope="filesystem:read"),)
            try:
                c = admit("c", "s", kind, ABOUT, "achievable", ev,
                          derivation="d" if kind != Kind.OBSERVED else None)
            except AdmissionError:
                continue
            assert not c.may("authorize"), kind

    def test_confidence_is_labelled_uncalibrated(self):
        assert _achievable().calibration_status == "uncalibrated_pseudo_count_mean"


# --------------------------------------------------------------------------- #
# Item 8 — permission claims require genuine authorization evidence
# --------------------------------------------------------------------------- #


class TestPermissionProvenance:
    def test_permission_claim_from_execution_error_is_refused(self):
        with pytest.raises(AdmissionError, match="authorization event"):
            admit("c", "not permitted", Kind.OBSERVED, ABOUT, "not_permitted",
                  (_ev(kind="error"),))

    def test_permission_claim_from_timeout_is_refused(self):
        with pytest.raises(AdmissionError):
            admit("c", "not permitted", Kind.OBSERVED, ABOUT, "not_permitted",
                  (_ev(kind="capability.timeout"),))

    def test_permission_claim_cannot_be_inferred(self):
        with pytest.raises(AdmissionError, match="must be OBSERVED"):
            admit("c", "not permitted", Kind.INFERRED, ABOUT, "not_permitted",
                  (_ev(kind="permission.denied", scope="filesystem:read"),),
                  derivation="it failed, so presumably denied")

    def test_genuine_denial_with_scope_is_admitted(self):
        c = admit("c", "not permitted", Kind.OBSERVED, ABOUT, "not_permitted",
                  (_ev(kind="permission.denied", scope="filesystem:read"),))
        assert c.confidence > 0.5
        assert c.evidence[0].scope == "filesystem:read"

    def test_denial_without_scope_is_refused(self):
        with pytest.raises(AdmissionError, match="exact denied scope"):
            admit("c", "not permitted", Kind.OBSERVED, ABOUT, "not_permitted",
                  (_ev(kind="permission.denied"),))

    def test_unverified_denial_event_is_refused(self):
        with pytest.raises(AdmissionError):
            admit("c", "not permitted", Kind.OBSERVED, ABOUT, "not_permitted",
                  (_ev(kind="permission.denied", scope="filesystem:read", verified=False),))


# --------------------------------------------------------------------------- #
# Item 7 — contradiction lowers confidence and preserves history
# --------------------------------------------------------------------------- #


class TestContradictionRevision:
    def test_contradicting_evidence_strictly_lowers_confidence(self):
        c = _achievable(5)
        before = c.confidence
        r = revise(c, (_ev("bad", supports=False),), new_id="c2")
        assert r.confidence < before, (before, r.confidence)

    def test_lower_confidence_correction_is_not_blocked(self):
        """The production ratchet refuses this; the contract must allow it."""
        c = _achievable(8)
        r = revise(c, tuple(_ev(f"bad{i}", supports=False) for i in range(6)),
                   new_id="c2")
        assert r.confidence < c.confidence
        assert r.version == c.version + 1

    def test_history_is_preserved_not_deleted(self):
        c = _achievable(4)
        r = revise(c, (_ev("bad", supports=False),), new_id="c2")
        prior = prior_of(r)
        assert prior is not None
        assert prior.status == Status.SUPERSEDED
        assert prior.confidence == c.confidence, "the historical record must be intact"
        assert r.supersedes == c.claim_id
        assert len(r.history) == len(c.history) + 1
        assert r.evidence[:len(c.evidence)] == c.evidence

    def test_strong_contradiction_retracts_but_retains(self):
        c = _achievable(1)
        r = revise(c, tuple(_ev(f"bad{i}", supports=False) for i in range(12)),
                   new_id="c2")
        assert r.status == Status.RETRACTED
        assert r.confidence <= 0.25
        assert prior_of(r).status == Status.SUPERSEDED
        assert not r.may("inform_planning"), "a retracted claim must not steer planning"

    def test_unverified_evidence_changes_nothing(self):
        c = _achievable(3)
        r = revise(c, (_ev("x", supports=False, verified=False),), new_id="c2")
        assert r is c, "unverified evidence must not create a revision"

    def test_unverified_support_cannot_raise_confidence(self):
        c = _achievable(2)
        r = revise(c, (_ev("x", supports=True, verified=False),), new_id="c2")
        assert r.confidence == c.confidence

    def test_older_contradiction_counts_less_than_fresh(self):
        c = _achievable(4)
        fresh = revise(c, (_ev("f", supports=False, age=0),), new_id="c2")
        stale = revise(c, (_ev("s", supports=False, age=7200),), new_id="c3")
        assert fresh.confidence < stale.confidence

    def test_agreeing_evidence_raises_confidence(self):
        c = _achievable(2)
        r = revise(c, (_ev("more", supports=True),), new_id="c2")
        assert r.confidence > c.confidence


# --------------------------------------------------------------------------- #
# Conflict detection is on the logical target, not statement text
# --------------------------------------------------------------------------- #


class TestConflictDetection:
    def test_achievable_vs_not_permitted_is_contradictory(self):
        a = _achievable(2)
        b = admit("c2", "different wording entirely", Kind.OBSERVED, ABOUT,
                  "not_permitted",
                  (_ev(kind="permission.denied", scope="filesystem:read"),))
        assert a.statement != b.statement
        assert resolve_conflict(a, b) == "contradictory"

    def test_different_targets_are_unrelated(self):
        a = _achievable(2)
        b = admit("c2", "s", Kind.INFERRED, "filesystem.read/read:other.txt",
                  "achievable", (_ev(),), derivation="d")
        assert resolve_conflict(a, b) == "unrelated"

    def test_same_predicate_is_concurrent_not_contradictory(self):
        a = _achievable(2)
        b = admit("c2", "reworded", Kind.INFERRED, ABOUT, "achievable",
                  (_ev(),), derivation="d")
        assert resolve_conflict(a, b) == "concurrent"


def test_reference_spec_is_not_imported_by_production():
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    for path in (root / "arion").rglob("*.py"):
        assert "epistemics" not in path.read_text(encoding="utf-8"), path
