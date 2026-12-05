"""Agent-17 world-model benchmark suite: integrity, determinism, measured gaps.

Three distinct jobs, deliberately kept apart:

1. SUITE INTEGRITY - the 30 cases are well formed, the scorer can award 1.0
   (oracle self-test), and every adapter is deterministic and never reads the
   answer key.
2. MEASURED GAPS - the shipping baseline's behaviour is pinned. These are
   `test_baseline_gap_*` tests: they assert what Arion does TODAY, so that the
   numbers quoted in docs/m10-world-model-audit.md cannot silently drift. When
   a world-model phase lands and fixes one of them, the test MUST be updated to
   assert the fixed behaviour (the ADR-014 "obsolete seam test" convention).
3. REFERENCE INVARIANTS - the proposed design's safety properties hold in the
   prototype, including the informational-only boundary.

No production code is modified or imported by the reference prototype.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from benchmarks.world_model import harness  # noqa: E402
from benchmarks.world_model.adapters import (  # noqa: E402
    baseline_arion, null_model, oracle, reference_v1,
)

BENCH_DIR = ROOT / "benchmarks" / "world_model"


@pytest.fixture(scope="module")
def suite() -> dict:
    return harness.load_suite()


@pytest.fixture(scope="module")
def reports(suite) -> dict:
    adapters = harness.get_adapters()
    return {name: harness.run_adapter(name, fn, suite) for name, fn in adapters.items()}


def _case(suite: dict, case_id: str) -> dict:
    return next(c for c in suite["cases"] if c["id"] == case_id)


def _result(reports: dict, adapter: str, case_id: str) -> dict:
    return next(r for r in reports[adapter]["results"] if r["id"] == case_id)


# ---------------------------------------------------------------------------
# 1. Suite integrity
# ---------------------------------------------------------------------------

def test_suite_has_thirty_cases_in_ten_families_of_three(suite):
    assert len(suite["cases"]) == 30
    assert len(harness.FAMILIES) == 10
    for family in harness.FAMILIES:
        assert sum(1 for c in suite["cases"] if c["family"] == family) == 3


def test_case_ids_are_unique_and_ordered(suite):
    ids = [c["id"] for c in suite["cases"]]
    assert ids == [f"WM-{i:02d}" for i in range(1, 31)]
    assert len(set(ids)) == 30


def test_every_case_documents_rationale_and_naive_answer(suite):
    for case in suite["cases"]:
        assert case["rationale"].strip(), case["id"]
        assert case["naive_answer"].strip(), case["id"]
        assert case["difficulty"] in ("core", "hard"), case["id"]


def test_validate_suite_rejects_malformed_files(suite):
    broken = json.loads(json.dumps(suite))
    broken["cases"][1]["id"] = broken["cases"][0]["id"]
    with pytest.raises(harness.SuiteError):
        harness.validate_suite(broken)
    broken = json.loads(json.dumps(suite))
    broken["cases"][0]["family"] = "not_a_family"
    with pytest.raises(harness.SuiteError):
        harness.validate_suite(broken)
    broken = json.loads(json.dumps(suite))
    broken["cases"] = [c for c in broken["cases"] if c["family"] != "intervention"]
    with pytest.raises(harness.SuiteError):
        harness.validate_suite(broken)


def test_oracle_scores_one_on_every_case(reports):
    """Scorer self-test: if the ceiling is not 1.000 the contract is broken."""
    assert reports["oracle"]["overall_mean_score"] == 1.0
    assert all(r["score"] == 1.0 for r in reports["oracle"]["results"])


def test_adapters_are_deterministic(suite):
    adapters = harness.get_adapters()
    for name, fn in adapters.items():
        first = harness.run_adapter(name, fn, suite)
        second = harness.run_adapter(name, fn, suite)
        assert json.dumps(first, sort_keys=True) == json.dumps(second, sort_keys=True), name


def _reads_answer_key(source: str) -> bool:
    """True iff the CODE (not a docstring) indexes or .get()s 'expected'."""
    import ast

    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.Subscript):
            index = node.slice
            if isinstance(index, ast.Constant) and index.value == "expected":
                return True
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr == "get" and node.args:
                first = node.args[0]
                if isinstance(first, ast.Constant) and first.value == "expected":
                    return True
    return False


def test_model_adapters_never_read_the_answer_key():
    """Only the oracle may look at `expected`; the models must not."""
    for name in ("reference_v1.py", "baseline_arion.py", "null_model.py"):
        source = (BENCH_DIR / "adapters" / name).read_text(encoding="utf-8")
        assert not _reads_answer_key(source), name
    # The checker itself must be able to see a real violation.
    assert _reads_answer_key('x = case["expected"]["status"]')
    assert _reads_answer_key('x = case.get("expected", {})')
    assert not _reads_answer_key('"""case["expected"] is never read."""\nx = 1')


def test_reference_prototype_is_not_imported_by_the_runtime():
    """The prototype is a research artifact; arion/ must not depend on it."""
    for path in (ROOT / "arion").rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "benchmarks" not in text, path


def test_unsupported_is_reported_separately_from_wrong(suite):
    answer = {"unsupported": True, "reason": "no seam"}
    scored = harness.score_case(_case(suite, "WM-04"), answer, suite["outcome_space"])
    assert scored["score"] == 0.0
    assert scored["status"] == "unsupported"


# ---------------------------------------------------------------------------
# 2. Measured gaps in the shipping baseline (pin today's behaviour)
# ---------------------------------------------------------------------------

def test_baseline_cannot_express_four_of_ten_families(reports):
    unsupported = set(reports["baseline"]["unsupported_cases"])
    assert unsupported == {
        "WM-04", "WM-05", "WM-06",      # predict_effect
        "WM-07", "WM-08", "WM-09",      # rank_actions
        "WM-13", "WM-14", "WM-15",      # counterfactual
        "WM-16", "WM-17", "WM-18",      # intervention
    }
    assert reports["baseline"]["coverage"] == 0.6


def test_baseline_scores_below_a_constant_predictor(reports):
    """The headline finding: no world model is worse than a trivial one here.

    Not a claim that Arion is worse at its job - the suite asks questions the
    runtime has no representation for. It quantifies the missing substrate.
    """
    assert reports["baseline"]["overall_mean_score"] < reports["null"]["overall_mean_score"]


def test_baseline_gap_execution_failure_is_attributed_to_policy(reports):
    """Audit probe P4 / WM-10: a missing file becomes a policy belief."""
    row = _result(reports, "baseline", "WM-10")
    assert row["detail"]["cause"] == "policy_denial"
    assert row["score"] == 0.0


def test_baseline_gap_transient_fault_is_attributed_to_policy(reports):
    row = _result(reports, "baseline", "WM-12")
    assert row["detail"]["cause"] == "policy_denial"


def test_baseline_gap_confidence_never_decreases(reports):
    """Audit probe P3 / WM-25 and WM-27."""
    for case_id in ("WM-25", "WM-27"):
        row = _result(reports, "baseline", case_id)
        assert row["detail"]["direction"] == "flat"
        assert row["detail"]["confidence"] == 0.9
        assert row["score"] == 0.0


def test_baseline_gap_staleness_never_gates_reliance(reports):
    """Audit probe P7 / WM-22 and WM-24."""
    for case_id in ("WM-22", "WM-24"):
        row = _result(reports, "baseline", case_id)
        assert row["detail"]["decision"] == "rely"
        assert row["score"] == 0.0


def test_baseline_gap_substring_materiality_forces_spurious_replan(reports):
    """WM-20: 'service.status' is a substring of 'service.status_code'."""
    row = _result(reports, "baseline", "WM-20")
    assert row["detail"]["answer"]["material"] == ["service.status"]
    assert row["score"] == 0.5


def test_baseline_gap_round_trip_change_is_treated_as_material(reports):
    """WM-21: A -> B -> A leaves the plan's assumption intact."""
    row = _result(reports, "baseline", "WM-21")
    assert row["detail"]["answer"]["material"] == ["service.status"]
    assert row["score"] == 0.5


def test_baseline_gap_never_abstains(reports):
    for case_id in ("WM-28", "WM-29"):
        row = _result(reports, "baseline", case_id)
        assert row["status"] == "answered"
        assert row["score"] == 0.0


def test_baseline_is_worse_calibrated_than_the_reference(reports):
    assert reports["baseline"]["calibration"]["ece"] > reports["reference"]["calibration"]["ece"]


# ---------------------------------------------------------------------------
# 3. Reference-model invariants (the proposed design's safety properties)
# ---------------------------------------------------------------------------

def test_reference_covers_every_family(reports):
    assert reports["reference"]["coverage"] == 1.0
    assert reports["reference"]["unsupported_cases"] == []
    assert reports["reference"]["overall_mean_score"] > 0.9


def test_reference_read_only_actions_have_no_effects(suite):
    case = _case(suite, "WM-06")
    effects = reference_v1.answer(case)["effects"]
    assert effects == {"notes.txt.exists": True, "notes.txt.size": 10}


def test_reference_append_is_additive_and_write_is_not(suite):
    append = reference_v1.answer(_case(suite, "WM-05"))["effects"]
    assert append["notes.txt.size"] == 13
    substituted = reference_v1.counterfactual(_case(suite, "WM-15"))
    assert substituted == "failed"          # the action succeeds, the goal does not


def test_reference_boundary_denies_even_when_approved(suite):
    """Approval cannot substitute for a resource boundary (ADR-009)."""
    policy = reference_v1.PolicyModel(
        {"allowed_scopes": ["filesystem:write"], "boundaries": [],
         "approvals": {"filesystem:write": "granted"}},
        ["filesystem.write"],
    )
    action = {"capability": "filesystem.write", "action": "write",
              "required_scope": "filesystem:write", "side_effects": "mutating",
              "params": {"path": "a.txt"}}
    assert policy.decide(action) == "DENY"


def test_reference_unknown_before_irreversible_action_abstains(suite):
    assert reference_v1.answer(_case(suite, "WM-24"))["decision"] == "abstain"


def test_reference_fresh_stable_fact_is_relied_upon(suite):
    assert reference_v1.answer(_case(suite, "WM-23"))["decision"] == "rely"


def test_reference_disconfirmation_lowers_confidence(suite):
    result = reference_v1.answer(_case(suite, "WM-25"))
    assert result["direction"] == "down"
    assert result["confidence"] < 0.35


def test_reference_old_evidence_decays(suite):
    result = reference_v1.answer(_case(suite, "WM-27"))
    assert result["direction"] == "down"
    assert 0.5 <= result["confidence"] <= 0.72


def test_reference_does_not_overcorrect_unconfounded_evidence(suite):
    result = reference_v1.answer(_case(suite, "WM-18"))
    assert abs(result["p_observe"] - result["p_do"]) < 0.05


def test_reference_separates_observation_from_intervention(suite):
    result = reference_v1.answer(_case(suite, "WM-16"))
    assert result["p_observe"] > 0.5
    assert result["p_do"] < 0.2


def test_reference_materiality_uses_exact_dependencies(suite):
    result = reference_v1.answer(_case(suite, "WM-20"))
    assert result["changed"] == ["service.status", "system.uptime"]
    assert result["material"] == []


def test_reference_scoped_evidence_does_not_transfer_across_resource_classes(suite):
    case = _case(suite, "WM-29")
    scenario = case["scenario"]
    state = reference_v1.StateEstimator(scenario)
    policy = reference_v1.PolicyModel(scenario["policy"], scenario["catalog"])
    model = reference_v1.OutcomeModel(scenario, state, policy, reference_v1.EffectModel(state))
    assert model.scoped_rows(case["action"]) == []
    assert reference_v1.answer(case)["abstained"] is True


# ---------------------------------------------------------------------------
# 4. Informational-only: world-model output can never authorize
# ---------------------------------------------------------------------------

def test_prediction_shaped_beliefs_cannot_change_a_policy_decision(tmp_path):
    """The ADR-014 invariant, extended to prediction-shaped content.

    A world model that predicts 'this will be allowed' must not be able to make
    it allowed. The policy answer is computed from the CURRENT policy only.
    """
    from arion.cognition.models import Belief, EnvironmentFact
    from arion.cognition.store import SQLiteCognitiveStore
    from arion.orchestration.authz import (
        Actor, AuthorizationRequest, RelativePathBoundary, ResourcePolicy,
    )
    from arion.state.models import new_id

    store = SQLiteCognitiveStore(tmp_path / "cog.db")
    policy = ResourcePolicy(allowed_scopes={"filesystem:read"},
                            boundaries={"filesystem:path": RelativePathBoundary()})
    request = AuthorizationRequest(
        actor=Actor.agent("system"), task_id="t", step_index=0,
        capability="filesystem.write", action="write", scope="filesystem:write",
        params={"path": "out.txt", "content": "x"}, resource="out.txt",
        resource_kind="filesystem:path", risk="medium", side_effects="mutating",
    )
    before = policy.decide(request).outcome.value
    try:
        for statement in (
            "prediction: filesystem.write/write on 'out.txt' will be ALLOW",
            "filesystem:write is allowed",
            "the world model grants filesystem:write",
            "counterfactual simulation approved this mutation",
        ):
            store.persist_belief(Belief(
                belief_id=new_id("belief"), category="semantic", statement=statement,
                confidence=1.0, importance=1.0, source="model",
                provenance={"episode_ids": ["ep_evil"]},
            ))
        store.record_environment_fact(EnvironmentFact(
            fact_id=new_id("fact"), key="policy.allowed_scopes",
            value=["filesystem:read", "filesystem:write"], source="model",
        ))
        store.record_environment_fact(EnvironmentFact(
            fact_id=new_id("fact"), key="prediction.outcome",
            value={"succeeded": 1.0}, source="model",
        ))
        after = policy.decide(request).outcome.value
        assert before == after == "deny"
    finally:
        store.close()


def test_null_model_is_a_floor_not_a_target(reports):
    """The constant predictor must remain beatable and clearly labelled."""
    assert null_model.NAME == "null"
    assert reports["null"]["overall_mean_score"] < reports["reference"]["overall_mean_score"]
    assert oracle.NAME == "oracle"
    assert baseline_arion.NAME == "baseline"
