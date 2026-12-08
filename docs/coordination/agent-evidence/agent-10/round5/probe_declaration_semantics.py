"""Agent 10 (round 5) - independent reproduction of Fresh-04's declaration findings.

Subject: the frozen validation candidate `5c505a413de867d485a53ad8d66da5bd097cb9c2`
(`candidate/reliability-2026-12-05`). Fresh-04 reported (PR #70):

  F04-C1  non-boolean `required`/`optional` values are silently coerced, and
          `optional="false"` reads as OPTIONAL (semantic inversion)
  F04-C2  `required=False` and `optional=True` are equivalent at the predicate
          but not at engine completion
  D5      `required=True, optional=True` silently resolves to optional

This probe re-implements the checks from the public API only; it does not
import Fresh-04's matrix module and does not read their code. Run from a clean
export of the candidate:

    git archive 5c505a4 | tar -x -C /tmp/cand5c
    PYTHONPATH=/tmp/cand5c python3 probe_declaration_semantics.py out.json

Every case prints the contract expectation (Agent 3 rev 2/rev 3 `is_required`:
only an explicit boolean False makes a step optional; malformed declarations
are REQUIRED) beside what the candidate does.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from arion.state.models import PlanStep, StepStatus, Task, TaskStatus, VerificationPolicy
from arion.state.outcomes import evaluate_completion, step_is_required

CASES = []


def case(cid, claim, expectation, fn):
    CASES.append({"id": cid, "claim": claim, "expectation": expectation, "fn": fn})


def step(**kw):
    base = dict(index=0, intent="read", capability="filesystem.read", action="read",
                scope="filesystem:path", params={"path": "notes.txt"},
                verification=VerificationPolicy("non_empty"))
    base.update(kw)
    return PlanStep(**base)


def required_of(planstep):
    try:
        return step_is_required(planstep)
    except Exception as exc:  # a probe that cannot run is reported, not guessed
        return f"ERROR {type(exc).__name__}: {exc}"


case("D1", "required=True", {"required": True, "fresh04": "PASS"},
     lambda: {"required": required_of(step(required=True))})
case("D2", "required=False", {"required": False, "fresh04": "PASS"},
     lambda: {"required": required_of(step(required=False))})
case("D3", "optional=True", {"required": False, "fresh04": "PASS"},
     lambda: {"required": required_of(step(optional=True))})
case("D5", "required=True + optional=True", {"required": "reject or required",
                                            "fresh04": "INCONCLUSIVE (resolves optional)"},
     lambda: {"required": required_of(step(required=True, optional=True))})
case("D7", "required='true' (string)", {"required": True, "fresh04": "FAIL"},
     lambda: {"required": required_of(step(required="true"))})
case("D8", "required=1 (int)", {"required": True, "fresh04": "FAIL"},
     lambda: {"required": required_of(step(required=1))})
case("D9", "optional='false' (string)", {"required": True, "fresh04": "FAIL (inverted)"},
     lambda: {"required": required_of(step(optional="false"))})
case("D10", "optional=1 (int)", {"required": True, "fresh04": "FAIL"},
     lambda: {"required": required_of(step(optional=1))})

case("D6", "legacy row with neither field", {"required": True, "fresh04": "PASS"},
     lambda: {"required": required_of(step())})

case("D11", "required=False survives to_dict/from_dict",
     {"required": False, "fresh04": "PASS"},
     lambda: {"required": required_of(PlanStep.from_dict(step(required=False).to_dict()))})
case("D12", "optional='false' through from_dict", {"required": True, "fresh04": "FAIL"},
     lambda: {"required": required_of(PlanStep.from_dict(
         {"index": 0, "intent": "read", "capability": "filesystem.read",
          "action": "read", "scope": "filesystem:path", "params": {"path": "notes.txt"},
          "verification": {"policy": "non_empty", "args": {}}, "optional": "false"}))})
case("D13", "required=1 through from_dict", {"required": True, "fresh04": "FAIL"},
     lambda: {"required": required_of(PlanStep.from_dict(
         {"index": 0, "intent": "read", "capability": "filesystem.read",
          "action": "read", "scope": "filesystem:path", "params": {"path": "notes.txt"},
          "verification": {"policy": "non_empty", "args": {}}, "required": 1}))})
case("D14", "required=True + optional=True through from_dict",
     {"required": "reject or required", "fresh04": "INCONCLUSIVE"},
     lambda: {"required": required_of(PlanStep.from_dict(
         {"index": 0, "intent": "read", "capability": "filesystem.read",
          "action": "read", "scope": "filesystem:path", "params": {"path": "notes.txt"},
          "verification": {"policy": "non_empty", "args": {}}, "required": True,
          "optional": True}))})


def _task_with_failed_step(**kw):
    """One required success + one failed step declared by the spelling under test."""
    ok = step(index=0, status=StepStatus.SUCCEEDED, attempts=1, result={"read": "notes"})
    bad = step(index=1, status=StepStatus.FAILED, attempts=1, error="boom", **kw)
    return Task(id="t1", goal_id="g1", description="do work",
                status=TaskStatus.COMPLETED, steps=[ok, bad])


def completion(**kw):
    verdict = evaluate_completion(_task_with_failed_step(**kw), [], None)
    return {"achievement": verdict.achievement.value, "achieved": verdict.achieved}


case("C14a", "required success + REQUIRED failure (negative control)",
     {"achievement": "partial", "fresh04": "n/a"},
     lambda: completion(required=True))
case("C14b", "required success + optional failure, spelled optional=True",
     {"achievement": "achieved", "fresh04": "PASS"},
     lambda: completion(optional=True))
case("C14c", "required success + optional failure, spelled required=False",
     {"achievement": "achieved", "fresh04": "FAIL (over-blocks)"},
     lambda: completion(required=False))
case("C14d", "required success + failure, spelled optional='false'",
     {"achievement": "partial (the string must not demote required work)",
      "fresh04": "FAIL (semantic inversion: treated optional)"},
     lambda: completion(optional="false"))


def attestation() -> dict:
    import arion
    return {"arion_file": arion.__file__, "python": sys.version.split()[0]}


def run() -> dict:
    rows = []
    for spec in CASES:
        try:
            actual = spec["fn"]()
            error = None
        except Exception as exc:
            actual, error = None, f"{type(exc).__name__}: {exc}"
        rows.append({"id": spec["id"], "claim": spec["claim"],
                     "expectation": spec["expectation"], "actual": actual,
                     "error": error})
    return {"source_sha": "5c505a413de867d485a53ad8d66da5bd097cb9c2",
            "probe": "declaration semantics (Fresh-04 C1/C2/D5)",
            "attestation": attestation(), "rows": rows}


if __name__ == "__main__":
    result = run()
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("probe_declaration_semantics.json")
    out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    for r in result["rows"]:
        print(f"{r['id']:6s} {r['claim'][:52]:52s} -> {r['actual']}")
