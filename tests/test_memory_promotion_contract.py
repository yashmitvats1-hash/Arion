"""Round 2.2 - the permanent promotion-contract gate.

    .venv/bin/python -m pytest tests/test_memory_promotion_contract.py -ra

What this is.  One executable statement of the two shared contracts:

* the COMPLETION contract  (clauses C1-C9)  - when a task, an episode or a
  goal may be called successful, and how the seven execution outcomes must be
  distinguishable in the durable record;
* the MEMORY-PROMOTION contract (clauses K1-K10) - what may become knowledge,
  with which provenance, and what must never be learned.

plus T1-T5, what the tree's data model can express at all.

How it runs.  A session fixture drives the 20 cases of
`research/integration/promotion_cases.py` (the 15 required regression cases
plus five variants) through the REAL engine of THIS tree, in two processes per
case and arm (a restart between them; a hard crash where the case is about a
crash), and applies the shared contract
(`research/contracts/outcome_contract.py`, no Arion imports) to the captured
evidence.  Nothing is mocked except the probe capability of the structural
cases and the scripted planner; the filesystem and HTTP cases use the
production capabilities.

Strict-xfail registry.  `research/results/promotion_audit_baseline.json` lists
every (scope, clause) pair that the audited tree violates.  Each is a STRICT
xfail: while the defect is open the test reports xfail; the moment a
production change makes the clause hold, the test reports XPASS(strict) and
the suite FAILS until the registry is regenerated
(`research/integration/write_promotion_baseline.py`).  A fixed defect can
therefore never stay parked behind an xfail, and a pair that was clean in the
baseline is an ordinary test from then on.
"""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research" / "integration"))
sys.path.insert(0, str(ROOT / "research" / "contracts"))

import promotion_audit as pa  # noqa: E402
import promotion_cases as pc  # noqa: E402
import run_promotion_audit as runner  # noqa: E402

BASELINE_PATH = ROOT / "research" / "results" / "promotion_audit_baseline.json"
BASELINE = json.loads(BASELINE_PATH.read_text())
TREE_LABEL = BASELINE["tree"]["label"]


@pytest.fixture(scope="session")
def audit():
    work = Path(tempfile.mkdtemp(prefix="arion-promotion-gate-"))
    try:
        result = runner.run_tree(ROOT, [c["id"] for c in pc.CASES],
                                 ["memory_on", "memory_off"], work)
        return result["audit"]
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _violations(audit: dict, scope: str, clause: str) -> list[dict]:
    if scope == "TREE":
        return [v for v in audit["tree"] if v["clause"] == clause]
    if scope.startswith("PROBE:"):
        pid = scope.split(":", 1)[1]
        return [v for v in audit["probes"]["violations"]
                if v["clause"] == clause and (v.get("probe") or "").split(" ")[0] == pid]
    case = audit["cases"].get(scope)
    if case is None:
        raise AssertionError(f"case {scope} was not audited")
    return [v for v in case["violations"] if v["clause"] == clause]


def _param(scope: str, clause: str) -> pytest.param:
    entry = BASELINE["violated"].get(scope, {}).get(clause)
    marks = []
    if entry is not None:
        kinds = ", ".join(entry["kinds"])
        reasons = ", ".join(entry["reasons"])
        detail = f"{kinds}{' (' + reasons + ')' if reasons else ''}"
        marks.append(pytest.mark.xfail(
            strict=True,
            reason=f"R2.2 {scope}/{clause} open on {TREE_LABEL}: {detail}; "
                   f"regenerate the registry once fixed"))
    return pytest.param(scope, clause, marks=marks, id=f"{scope}-{clause}")


def _params() -> list[pytest.param]:
    params: list[pytest.param] = []
    for case in pc.CASES:
        for clause in pa.CASE_CLAUSES:
            params.append(_param(case["id"], clause))
    for pid in pc.PROBE_IDS:
        for clause in pa.PROBE_CLAUSES + ["K10"]:
            params.append(_param(f"PROBE:{pid}", clause))
    for clause in pa.TREE_CLAUSES:
        params.append(_param("TREE", clause))
    return params


@pytest.mark.parametrize("scope,clause", _params())
def test_promotion_contract(scope: str, clause: str, audit: dict) -> None:
    violations = _violations(audit, scope, clause)
    assert not violations, (
        f"{scope}/{clause} ({pa.CLAUSES[clause]['title']}): {len(violations)} violation(s)\n"
        + "\n".join(json.dumps(v, default=str)[:600] for v in violations[:3]))


# --------------------------------------------------------------------------
# The harness itself
# --------------------------------------------------------------------------


def test_every_required_case_is_audited(audit: dict) -> None:
    briefs = {c["brief"] for c in pc.CASES if c.get("brief")}
    assert briefs == set(range(1, 16)), f"missing required cases: {set(range(1, 16)) - briefs}"
    assert set(audit["cases"]) == {c["id"] for c in pc.CASES}


def test_crashes_happened_as_designed(audit: dict) -> None:
    for cid, case in audit["cases"].items():
        for crash in case["crashes"]:
            if crash["expected"]:
                assert crash["as_designed"], f"{cid}: phase {crash['phase']} did not crash"
            else:
                assert crash["exit_code"] == 0, (
                    f"{cid}: phase {crash['phase']} exited {crash['exit_code']}")


def test_clean_controls_stay_clean(audit: dict) -> None:
    """The cases in which the tree's behaviour is already correct."""
    for scope, clause in BASELINE["clean_controls"]:
        assert not _violations(audit, scope, clause), f"{scope}/{clause} regressed"


def test_registry_is_well_formed() -> None:
    known = set(pa.CLAUSES)
    for scope, clauses in BASELINE["violated"].items():
        assert scope == "TREE" or scope.startswith("PROBE:") or scope in pc.CASE_BY_ID, scope
        for clause, entry in clauses.items():
            assert clause in known, clause
            assert entry["kinds"] and entry["count"] >= 1
    assert BASELINE["contract_version"] == "2.2.0"


def test_optional_skip_with_required_work_verified_is_achieved(audit: dict) -> None:
    """R03: the one skip that is legitimate - an OPTIONAL step skipped while
    every required step ran and was verified - must not be reported as a
    false completion."""
    cycles = [c for c in audit["cases"]["R03"]["cycles"] if c["arm"] == "memory_on"]
    achieved = [c for c in cycles if c["achievement_strict"] == "achieved"]
    assert achieved, "the optional-skip case never reached ACHIEVED"
    for cycle in achieved:
        skipped = [s for s in cycle["steps"] if s["tree_status"] == "skipped"]
        assert skipped and all(not s["required"] for s in skipped)


def test_resume_after_interruption_executes_the_required_steps(audit: dict) -> None:
    """R08: interrupted before a required step, resumed after a restart."""
    cycles = [c for c in audit["cases"]["R08"]["cycles"] if c["arm"] == "memory_on"]
    resumed = [c for c in cycles if c["resumed"]]
    assert resumed and resumed[-1]["achievement_strict"] == "achieved"
    assert all(s["strict"] == "succeeded" for s in resumed[-1]["steps"] if s["required"])
