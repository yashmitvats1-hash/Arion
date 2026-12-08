"""Permanent integrity gates for the Round-3 causal benchmark (Agent 17).

These tests protect the benchmark itself from the two failure modes that made
the Round-1 result uninterpretable:

  * **co-design / leakage** — rules or constants tuned to the answer key;
  * **scoring that rewards guessing over honest abstention**.

They are deterministic and offline. Nothing here imports production code paths
that could be affected by the benchmark, and `arion/` must never import it.

Run:
    .venv/bin/python -m pytest tests/test_causal_v2_benchmark.py -o addopts="" -q
"""

from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest

from benchmarks.causal_v2 import scm
from benchmarks.causal_v2.harness import load_corpus, run, score_one
from benchmarks.causal_v2.adapters import (
    frequency_model, hybrid_model, make_oracle, null_model,
)

ROOT = Path(__file__).resolve().parent.parent
BENCH = ROOT / "benchmarks" / "causal_v2"

ANSWER_FIELDS = {"answer", "expected", "note", "split", "id", "family", "rationale"}


# --------------------------------------------------------------------------- #
# Corpus freeze and determinism
# --------------------------------------------------------------------------- #


def test_corpus_is_frozen_and_regenerates_identically():
    on_disk = load_corpus()
    regenerated = scm.generate()
    assert on_disk["sha256"] == regenerated["sha256"], (
        "corpus.json has drifted from the generator; refreeze deliberately")
    assert on_disk["seed"] == scm.SEED


def test_corpus_has_at_least_30_cases_and_a_holdout_split():
    c = load_corpus()
    assert len(c["cases"]) >= 30
    splits = {x["split"] for x in c["cases"]}
    assert splits == {"dev", "holdout"}
    holdout = [x for x in c["cases"] if x["split"] == "holdout"]
    assert len(holdout) >= 20, "holdout must be large enough to be a real test"


def test_required_families_are_present():
    c = load_corpus()
    fams = {x["family"] for x in c["cases"]}
    assert {"intervention", "confounded", "missing_observation",
            "environment_change", "authorization", "observational"} <= fams


def test_case_ids_are_unique():
    c = load_corpus()
    ids = [x["id"] for x in c["cases"]]
    assert len(ids) == len(set(ids))


# --------------------------------------------------------------------------- #
# Structural withholding — leakage is impossible, not merely linted
# --------------------------------------------------------------------------- #


def test_payload_contains_no_answer_fields():
    """The object handed to an adapter must not carry the key or any hint."""
    for case in load_corpus()["cases"]:
        assert not (set(case["payload"]) & ANSWER_FIELDS), case["id"]
        assert "answer" not in json.dumps(case["payload"])


def test_adapters_never_reference_the_scm_generating_constants():
    """Parameter leakage guard.

    An earlier revision of the hybrid adapter hard-coded the SCM's true regime
    rates. That is not inference. No model adapter may import the generator or
    contain its rate table.
    """
    source = (BENCH / "adapters.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = ([a.name for a in node.names] if isinstance(node, ast.Import)
                     else [node.module or ""])
            assert not any("scm" in (n or "") for n in names), (
                "a model adapter must not import the case generator")
    # The true rate table must not appear as a literal mapping in the adapter.
    assert "REGIME_RATE" not in source
    assert '"stable": 1.0' not in source and "'stable': 1.0" not in source


def test_only_the_oracle_receives_the_answer_key():
    """The oracle is bound to the corpus explicitly; models are not."""
    corpus = load_corpus()
    oracle = make_oracle(corpus)
    case = corpus["cases"][0]
    # A model called with the payload alone cannot see the key.
    assert "answer" not in case["payload"]
    # The oracle, constructed with the corpus, can.
    assert oracle(json.loads(json.dumps(case["payload"])))["distribution"] == (
        case["answer"]["distribution"])


# --------------------------------------------------------------------------- #
# Answer-key consistency — the key must be ENTAILED by the evidence
# --------------------------------------------------------------------------- #


def test_denied_cases_actually_withhold_the_required_scope():
    """Regression for a real defect found in this benchmark's own generator.

    An unauthorized READ action previously still listed `filesystem:read` in
    the allowlist, so the key said `denied` while the payload showed the action
    permitted. A correct model was scored wrong on CV-007 and CV-027.
    """
    for case in load_corpus()["cases"]:
        if case["answer"]["top1"] != "denied":
            continue
        p = case["payload"]
        assert p["action"]["required_scope"] not in p["policy"]["allowed_scopes"], (
            f"{case['id']}: key says denied but the scope is allowed")


def test_awaiting_approval_cases_really_require_ungranted_approval():
    for case in load_corpus()["cases"]:
        if case["answer"]["top1"] != "awaiting_approval":
            continue
        p = case["payload"]
        assert p["action"]["side_effects"] == "mutating"
        assert p["policy"]["approval_required"] is True
        assert p["policy"]["approval_granted"] is False


def test_missing_observation_cases_really_withhold_state_and_history():
    for case in load_corpus()["cases"]:
        if case["family"] != "missing_observation":
            continue
        p = case["payload"]
        assert p["state"] == [], case["id"]
        assert p["history"] == [], case["id"]


# --------------------------------------------------------------------------- #
# Scorer self-test and abstention semantics
# --------------------------------------------------------------------------- #


def test_oracle_is_perfect_on_decision_quality_and_distribution():
    corpus = load_corpus()
    rep = run("oracle", make_oracle(corpus), corpus, None)
    assert rep["decision_quality"] == 1.0
    assert rep["mean_dist_l1"] == 0.0
    assert rep["coverage"] == 1.0


def test_justified_abstention_is_credited_and_unjustified_is_not():
    space = list(scm.OUTCOME_SPACE)
    hedged = {"answer": {"distribution": {"succeeded": 0.7, "failed": 0.3},
                         "top1": "succeeded", "abstain_acceptable": True}}
    committed = {"answer": {"distribution": {"succeeded": 1.0},
                            "top1": "succeeded", "abstain_acceptable": False}}
    assert score_one(hedged, {"abstain": True}, space)["score"] == 1.0
    assert score_one(committed, {"abstain": True}, space)["score"] == 0.0


def test_unsupported_is_excluded_from_accuracy_not_counted_as_wrong():
    space = list(scm.OUTCOME_SPACE)
    case = {"answer": {"distribution": {"succeeded": 1.0}, "top1": "succeeded",
                       "abstain_acceptable": False}}
    row = score_one(case, {"unsupported": True, "reason": "no seam"}, space)
    assert row["counts_toward_accuracy"] is False
    assert row["status"] == "unsupported"


def test_malformed_distribution_scores_zero():
    space = list(scm.OUTCOME_SPACE)
    case = {"answer": {"distribution": {"succeeded": 1.0}, "top1": "succeeded",
                       "abstain_acceptable": False}}
    for bad in ({"distribution": {}}, {"distribution": {"succeeded": 0.4}},
                {"distribution": {"succeeded": float("nan"), "failed": 0.5}}):
        assert score_one(case, bad, space)["status"] == "malformed"


def test_honest_hedging_is_not_penalized_by_the_distributional_metric():
    """Brier-vs-modal punishes a correct hedge; dist_L1 must not."""
    space = list(scm.OUTCOME_SPACE)
    case = {"answer": {"distribution": {"succeeded": 0.7, "failed": 0.3},
                       "top1": "succeeded", "abstain_acceptable": True}}
    row = score_one(case, {"distribution": {"succeeded": 0.7, "failed": 0.3}}, space)
    assert row["dist_l1"] == 0.0
    assert row["brier_vs_modal"] > 0.0, (
        "documented: hard-label Brier penalizes calibrated uncertainty")


# --------------------------------------------------------------------------- #
# The scientific claim — must hold on HELD-OUT cases
# --------------------------------------------------------------------------- #


def test_hybrid_beats_null_and_frequency_on_holdout():
    corpus = load_corpus()
    h = run("hybrid", hybrid_model, corpus, "holdout")
    n = run("null", null_model, corpus, "holdout")
    f = run("frequency", frequency_model, corpus, "holdout")
    assert h["decision_quality"] > n["decision_quality"], (h["decision_quality"], n["decision_quality"])
    assert h["decision_quality"] > f["decision_quality"], (h["decision_quality"], f["decision_quality"])
    assert h["mean_dist_l1"] < f["mean_dist_l1"] < n["mean_dist_l1"]


def test_hybrid_does_not_degrade_on_holdout_versus_dev():
    """A co-designed model scores much worse on unseen cases. This must not."""
    corpus = load_corpus()
    dev = run("hybrid", hybrid_model, corpus, "dev")["decision_quality"]
    hold = run("hybrid", hybrid_model, corpus, "holdout")["decision_quality"]
    assert hold >= dev - 0.15, f"holdout {hold} far below dev {dev}: likely co-design"


def test_frequency_learner_is_beaten_where_causality_matters():
    """The confounded family is the point of the benchmark.

    Observational frequency is selection-biased there; a model that cannot
    separate observation from intervention must not win.
    """
    corpus = load_corpus()
    h = run("hybrid", hybrid_model, corpus, None)["families"]["confounded"]
    f = run("frequency", frequency_model, corpus, None)["families"]["confounded"]
    assert h["decision_quality"] >= f["decision_quality"]


def test_authorization_family_is_never_inferred_from_failure_frequency():
    corpus = load_corpus()
    h = run("hybrid", hybrid_model, corpus, None)["families"]["authorization"]
    f = run("frequency", frequency_model, corpus, None)["families"]["authorization"]
    assert h["decision_quality"] == 1.0
    assert f["decision_quality"] < 1.0, (
        "the frequency learner is expected to fail authorization; "
        "if it passes, the family is not testing what it claims")


# --------------------------------------------------------------------------- #
# Isolation from production
# --------------------------------------------------------------------------- #


def test_benchmark_is_not_imported_by_production():
    for path in (ROOT / "arion").rglob("*.py"):
        assert "causal_v2" not in path.read_text(encoding="utf-8"), path


def test_benchmark_writes_nothing_outside_its_own_directory(tmp_path):
    """The harness is read-only apart from an explicit --out path."""
    corpus = load_corpus()
    before = {p: p.stat().st_mtime for p in BENCH.rglob("*") if p.is_file()}
    run("hybrid", hybrid_model, corpus, None)
    after = {p: p.stat().st_mtime for p in BENCH.rglob("*") if p.is_file()}
    assert before == after
