"""Agent 10 (round 5) - the round-4 challenge re-run against contract revision 3.

Subject: `contract_model_rev3.py` at Agent 3's PR #60 head
`8f1879fba37b85b909993ef9e2c86afc38d10ffd` (revision 2 at `e8aefe4` is unchanged
and is imported by revision 3). Nothing here imports `arion`; nothing edits the
subject.

Rows:

* R01-R27  the round-2/round-4 rows, ported to revision 3's fact set
           (success rows now carry attempt identity, as EXEC-3 requires);
* N03-N15  the nine rows Agent 10 reported UNRESOLVED in round 4;
* V01-V08  new round-5 counterexamples: approval fingerprint scope, optional
           awaiting-approval over-blocking, malformed success envelopes,
           caller-supplied terminality, approval expiry, empty approvals.

Usage (from the repository root):

    git archive 8f1879f docs/coordination/agent-evidence/agent-03 | tar -x -C /tmp/a3r5
    AGENT3_MODEL_DIR=/tmp/a3r5/docs/coordination/agent-evidence/agent-03 \
        python3 docs/coordination/agent-evidence/agent-10/round5/build_round5_table.py OUT_DIR
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load_models():
    directory = Path(os.environ.get("AGENT3_MODEL_DIR", "")).expanduser().resolve()
    path = directory / "contract_model_rev3.py"
    if not path.is_file():
        raise SystemExit(f"revision 3 not found at {path}; set AGENT3_MODEL_DIR")
    spec = importlib.util.spec_from_file_location("agent3_rev3", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["agent3_rev3"] = module
    spec.loader.exec_module(module)  # imports revision 2 from the same directory
    return module, path, directory


m3, MODEL_PATH, MODEL_DIR = load_models()
m2 = sys.modules["contract_model"]
StepFacts3 = m3.StepFacts3

MODEL_SHA256 = hashlib.sha256(MODEL_PATH.read_bytes()).hexdigest()
REV2_SHA256 = hashlib.sha256((MODEL_DIR / "contract_model.py").read_bytes()).hexdigest()

# --------------------------------------------------------------------------- #
# Facts and decision surface
# --------------------------------------------------------------------------- #

SUCCESS = dict(status="succeeded", attempts=1, result_present=True,
               execution_evidence=True, verification_passed=True,
               current_attempt=1, result_attempt=1, verification_attempt=1)


def f(index: int = 0, required: bool = True, subject: str | None = None, **over):
    facts = dict(SUCCESS)
    facts.update(index=index, required=required,
                 subject=subject or f"cap{index}/act|res{index}")
    facts.update(over)
    return StepFacts3(**facts)


def opt(index: int = 100, **over):
    return f(index, required=False, **over)


def skipped(index: int = 0, **over):
    return f(index, status="skipped", attempts=0, result_present=False,
             execution_evidence=False, verification_passed=None,
             current_attempt=None, result_attempt=None, verification_attempt=None,
             **over)


def decide(steps, prior_unsuccessful: int = 0, postcondition: str = "unknown",
           budget: int | None = None):
    kwargs = {"prior_unsuccessful": prior_unsuccessful, "postcondition": postcondition}
    if budget is not None:
        kwargs["budget"] = budget
    verdict = m3.task_verdict(steps)
    terminal = m3.task_terminal(steps)
    goal = m3.goal_decision(steps, **kwargs)
    memory = m3.memory_decisions(steps)
    return {
        "outcomes": {str(k): v for k, v in sorted(verdict["outcomes"].items())},
        "achievement": verdict["achievement"],
        "achieved": verdict["achieved"],
        "provisional": verdict["provisional"],
        "recovery_open": verdict["recovery_open"],
        "label_conflicts": verdict["label_conflicts"],
        "conflicts": verdict["conflicts"],
        "awaiting": verdict["awaiting_approval"],
        "optional_denied": verdict["optional_denied"],
        "task_status": terminal["status"],
        "task_event": terminal["event"],
        "expire_approvals": terminal["detail"].get("expire_approvals", []),
        "goal_action": goal["next_action"],
        "goal_state": goal["state"],
        "blocker": goal["blocker"],
        "new_task_on_repeat": goal["new_task_on_repeat"],
        "episode": m3.episode_label(steps),
        "positive": memory["positive"],
        "negative": memory["negative"],
        "permission": memory["permission"],
        "claims": m3.subject_claims(steps),
    }


ROWS: list[dict] = []


def row(rid, timeline, focus, requirement, expected, fn, check, gap=False):
    ROWS.append({"id": rid, "timeline": timeline, "focus": focus,
                 "requirement": requirement, "expected": expected,
                 "fn": fn, "check": check, "gap": gap})


# --------------------------------------------------------------------------- #
# R01-R27, ported
# --------------------------------------------------------------------------- #

row("R01", "required step executed and verified", "task/goal truth",
    "success needs execution, attempt, result and correlated verification",
    {"achievement": "achieved", "task_status": "completed", "goal_action": "complete"},
    lambda: decide([f(0)], postcondition="satisfied"),
    lambda a: a["achieved"] and a["task_status"] == "completed"
    and a["goal_action"] == "complete" and a["episode"] == "completed")

row("R02", "required verified success + optional failure", "optional work",
    "optional failure must not erase verified required success",
    {"achievement": "achieved", "negative": 1},
    lambda: decide([f(0), opt(100, status="failed", verification_passed=False)]),
    lambda a: a["achieved"] and len(a["negative"]) == 1)

row("R03", "required verified success + optional skip", "optional work",
    "optional skip must not erase verified required success",
    {"achievement": "achieved"},
    lambda: decide([f(0), skipped(100, required=False)]),
    lambda a: a["achieved"] and a["negative"] == [])

row("R04", "required skipped", "goal terminality",
    "required skipped work must block, not complete",
    {"goal_action": "skipped_work", "blocker": "work_skipped"},
    lambda: decide([skipped(0)]),
    lambda a: not a["achieved"] and a["goal_action"] == "skipped_work"
    and a["blocker"] == "work_skipped" and a["task_status"] == "failed")

row("R05", "required failed", "task/goal truth",
    "required failure must not be achieved",
    {"achievement": "not_achieved", "goal_action": "replan"},
    lambda: decide([f(0, status="failed", verification_passed=False)]),
    lambda a: not a["achieved"] and a["achievement"] == "not_achieved"
    and a["goal_action"] == "replan")

row("R06", "required denied (step-correlated refusal)", "denial provenance",
    "a denial is a denial, not a generic failure",
    {"outcome": "denied", "episode": "denied", "blocker": "authorization_denied"},
    lambda: decide([f(0, status="failed", denial_event=True,
                      authorization_state="denied", verification_passed=False)]),
    lambda a: a["outcomes"]["0"] == "denied" and a["episode"] == "denied"
    and a["blocker"] == "authorization_denied"
    and a["permission"] == ["cap0/act|res0"])

row("R07", "error text 'not permitted', no decision event", "denial provenance",
    "upstream error text must never become an Arion permission denial",
    {"outcome": "failed", "episode": "failed"},
    lambda: decide([f(0, status="failed", verification_passed=False,
                      error_shaped=True)]),
    lambda a: a["outcomes"]["0"] == "failed" and a["episode"] == "failed"
    and a["permission"] == [])

row("R08", "success row with no verification policy", "verification authority",
    "no policy means no verification, which cannot be success",
    {"outcome": "unverifiable"},
    lambda: decide([f(0, policy=None)]),
    lambda a: a["outcomes"]["0"] == "unverifiable" and not a["achieved"])

row("R09", "FAILED row, mutation attempted, never settled", "stale attempts",
    "an unsettled mutation is in doubt and fenced",
    {"outcome": "in_doubt", "blocker": "recovery_required"},
    lambda: decide([f(0, status="failed", last_mutation="attempted",
                      mutating=True, verification_passed=False)]),
    lambda a: a["outcomes"]["0"] == "in_doubt"
    and a["blocker"] == "recovery_required"
    and a["positive"] == [] and a["negative"] == [])

row("R10", "RUNNING row, mutation attempted, never settled", "stale attempts",
    "a running mutation with no settlement record is in doubt",
    {"outcome": "in_doubt", "goal_action": "recovery_required"},
    lambda: decide([f(0, status="running", verification_passed=None,
                      result_present=False, current_attempt=None,
                      result_attempt=None, verification_attempt=None,
                      last_mutation="attempted", mutating=True)]),
    lambda a: a["outcomes"]["0"] == "in_doubt"
    and a["goal_action"] == "recovery_required"
    and a["positive"] == [] and a["negative"] == [])

row("R11", "RUNNING row, mutation applied but nothing settled it", "stale attempts",
    "an applied but unsettled mutation is still in doubt",
    {"outcome": "in_doubt", "task_status": "failed"},
    lambda: decide([f(0, status="running", verification_passed=None,
                      result_present=False, current_attempt=None,
                      result_attempt=None, verification_attempt=None,
                      last_mutation="succeeded", mutating=True)]),
    lambda a: a["outcomes"]["0"] == "in_doubt"
    and a["goal_action"] == "recovery_required")

row("R12", "SKIPPED required row carrying a stale outcome='succeeded'",
    "stale attempts", "a persisted label may never create success",
    {"outcome": "skipped", "label_conflict": [0]},
    lambda: decide([skipped(0, persisted_outcome="succeeded")]),
    lambda a: a["outcomes"]["0"] == "skipped" and not a["achieved"]
    and a["label_conflicts"] == [0])

row("R13", "FAILED row carrying a stale outcome='succeeded'", "stale attempts",
    "a persisted label may never raise a failure to success",
    {"outcome": "failed", "label_conflict": [0]},
    lambda: decide([f(0, status="failed", verification_passed=False,
                      persisted_outcome="succeeded")]),
    lambda a: a["outcomes"]["0"] == "failed" and not a["achieved"]
    and a["label_conflicts"] == [0])

row("R14", "SUCCEEDED label with zero attempts and no execution record",
    "task/goal truth", "success requires an attempt",
    {"outcome": "not_run_or_unverifiable"},
    lambda: decide([f(0, attempts=0, result_present=False, execution_evidence=False,
                      verification_passed=None, current_attempt=None,
                      result_attempt=None, verification_attempt=None,
                      persisted_outcome="succeeded")]),
    lambda a: a["outcomes"]["0"] in ("not_run", "unverifiable") and not a["achieved"])

row("R15", "two verified reads of one resource disagree", "conflicting observations",
    "a conflict between verified observations cannot be success",
    {"outcome": "unverifiable", "conflicts": [0]},
    lambda: decide([f(0, conflicting_observation=True)]),
    lambda a: a["outcomes"]["0"] == "unverifiable" and not a["achieved"]
    and a["conflicts"] == [0] and a["positive"] == [])

row("R26", "SUCCEEDED label, zero attempts, result present", "task/goal truth",
    "a result without an attempt record is not proof of success",
    {"outcome": "unverifiable"},
    lambda: decide([f(0, attempts=0, execution_evidence=False,
                      current_attempt=None, result_attempt=None,
                      verification_attempt=None)]),
    lambda a: a["outcomes"]["0"] in ("unverifiable", "not_run") and not a["achieved"])

row("R27", "SUCCEEDED label with NO result and no verification evidence",
    "task/goal truth", "success requires a result",
    lambda: None,
    lambda: decide([f(0, result_present=False, verification_passed=None)]),
    lambda a: a["outcomes"]["0"] == "unverifiable" and not a["achieved"])

row("R16", "attempt 1 fails verification, attempt 2 verifies", "retries",
    "the latest attempt decides",
    {"outcome": "succeeded"},
    lambda: decide([f(0, attempts=2, current_attempt=2, result_attempt=2,
                      verification_attempt=2)]),
    lambda a: a["outcomes"]["0"] == "succeeded" and a["achieved"])

row("R17", "attempt 1 verifies, attempt 2 fails", "retries",
    "the latest attempt decides",
    {"outcome": "failed"},
    lambda: decide([f(0, status="failed", attempts=2, current_attempt=2,
                      result_attempt=2, verification_attempt=2,
                      verification_passed=False)]),
    lambda a: a["outcomes"]["0"] == "failed" and not a["achieved"])

row("R18", "one required succeeded, another required failed", "partial achievement",
    "partial required work is not achievement",
    {"achievement": "partial", "task_status": "failed"},
    lambda: decide([f(0), f(1, status="failed", verification_passed=False)]),
    lambda a: not a["achieved"] and a["achievement"] == "partial"
    and a["task_status"] == "failed")

row("R19", "plan declares no required work", "partial achievement",
    "a plan with no required work cannot be achieved",
    {"achievement": "not_achieved", "task_status": "failed"},
    lambda: decide([opt(100)]),
    lambda a: not a["achieved"] and a["achievement"] == "not_achieved"
    and a["positive"] == [])

row("R20", "legacy episode: statuses succeeded, no verification data",
    "memory truth", "labels are not evidence",
    {"outcome": "unverifiable", "positive": []},
    lambda: decide([f(0, verification_passed=None)]),
    lambda a: a["outcomes"]["0"] == "unverifiable" and not a["achieved"]
    and a["positive"] == [])

row("R21", "poisoned episode: outcome failed, stored achievement 'achieved'",
    "memory truth", "stored achievement is not evidence",
    {"achieved": False, "positive": []},
    lambda: decide([f(0, verification_passed=None)]),
    lambda a: not a["achieved"] and a["positive"] == [])

row("R22", "goal 'read notes.txt'; the verified step targeted other.txt",
    "external goal postcondition",
    "a task completion does not prove the goal postcondition",
    {"goal_action": "not_complete"},
    lambda: decide([f(0, subject="filesystem.read/read|other.txt")],
                   postcondition="unsatisfied"),
    lambda a: a["goal_action"] != "complete" and a["goal_state"] != "completed")

row("R23", "http.get 200 with declared http_status_ok", "http verification",
    "a 2xx status under a bounded 2xx policy is success",
    {"outcome": "succeeded"},
    lambda: decide([f(0, policy="http_status_ok", status_code=200,
                      status_code_present=True)]),
    lambda a: a["outcomes"]["0"] == "succeeded" and a["achieved"])

row("R24", "http.get 500 under http_status_ok", "http verification",
    "a 500 can never be success",
    {"outcome": "failed"},
    lambda: decide([f(0, policy="http_status_ok", status_code=500,
                      status_code_present=True)]),
    lambda a: a["outcomes"]["0"] == "failed" and not a["achieved"])

row("R25", "recovery: mutation attempted, capability no longer registered",
    "recovery fencing", "an unregistered capability is UNKNOWN, not retry-safe",
    {"outcome": "in_doubt", "goal_action": "recovery_required"},
    lambda: decide([f(0, status="failed", last_mutation="attempted",
                      explicitly_replay_safe=None, mutating=True,
                      verification_passed=False)]),
    lambda a: a["outcomes"]["0"] == "in_doubt"
    and a["goal_action"] == "recovery_required"
    and a["positive"] == [] and a["permission"] == [])

# --------------------------------------------------------------------------- #
# Round-4 residuals
# --------------------------------------------------------------------------- #

row("N03", "attempt 2 produced no verification; attempt 1's verdict is reused",
    "stale attempts", "verification must be attempt-correlated",
    {"outcome": "unverifiable"},
    lambda: decide([f(0, attempts=2, current_attempt=2, result_attempt=2,
                      verification_attempt=1)]),
    lambda a: a["outcomes"]["0"] == "unverifiable" and not a["achieved"])

row("N04", "attempt 2 produced no result; attempt 1's result is reused",
    "stale attempts", "the result must belong to the deciding attempt",
    {"outcome": "unverifiable"},
    lambda: decide([f(0, attempts=2, current_attempt=2, result_attempt=1,
                      verification_attempt=2)]),
    lambda a: a["outcomes"]["0"] == "unverifiable" and not a["achieved"])

row("N05", "required verified success + optional DENIED step", "optional denial",
    "optional denial must be explicit and reachable from memory claims",
    {"permission": ["cap100/act|res100"]},
    lambda: decide([f(0), opt(100, status="failed", denial_event=True,
                              authorization_state="denied",
                              verification_passed=False)]),
    lambda a: a["permission"] == ["cap100/act|res100"]
    and a["claims"].get("cap100/act|res100") == "denied"
    and a["achieved"] is True)

row("N06", "approval granted for resource A, step retargeted to B", "resource-retargeted approval",
    "F07b: retargeting A->B must be rejected, required or optional",
    {"approval_valid": False, "awaiting": [0]},
    lambda: decide([f(0, approval_required=True,
                      approved_resource_roles=(("dest", "path", "A"),),
                      attempted_resource_roles=(("dest", "path", "B"),))]),
    lambda a: a["awaiting"] == [0] and a["outcomes"]["0"] == "not_run"
    and a["goal_action"] == "approval_pending")

row("N07", "required verified success + optional step with conflicting observations",
    "conflicting observations", "a conflict must be explicit",
    {"conflicts": [100], "achieved": True},
    lambda: decide([f(0), opt(100, conflicting_observation=True)]),
    lambda a: a["conflicts"] == [100] and a["achieved"] is True)

row("N09", "required in-doubt step and a required denied step in one task",
    "recovery fencing",
    "the fence owns the task label when world state is unknown",
    {"episode": "failed", "blocker": "recovery_required"},
    lambda: decide([f(0, status="failed", last_mutation="attempted", mutating=True,
                      verification_passed=False),
                    f(1, status="failed", denial_event=True,
                      authorization_state="denied", verification_passed=False)]),
    lambda a: a["episode"] == "failed"
    and a["blocker"] == "recovery_required")

row("N12", "http_status_ok observation whose status is the bool true",
    "http verification", "http_status_ok must reject bool-as-int",
    {"outcome": "unverifiable"},
    lambda: decide([f(0, policy="http_status_ok", status_code=True,
                      status_code_present=True)]),
    lambda a: a["outcomes"]["0"] == "unverifiable" and not a["achieved"])

row("N14", "task with an open recovery fence is published as failed", "recovery fencing",
    "a task whose world state is unknown should be fenced, not failed-with-episode",
    {"task_status": "fenced", "episode": None},
    lambda: decide([f(0, status="failed", last_mutation="attempted", mutating=True,
                      verification_passed=False)]),
    lambda a: a["task_status"] == "fenced" and a["episode"] is None,
    gap=True)

row("N15", "optional step waiting for an approval that was never granted",
    "optional denial", "optional awaiting approval must be explicit (V03 judges blocking)",
    {"awaiting": [100], "episode": None},
    lambda: decide([f(0), opt(100, status="pending", authorization_state="awaiting_approval",
                              attempts=0, result_present=False, execution_evidence=False,
                              verification_passed=None, current_attempt=None,
                              result_attempt=None, verification_attempt=None)],
                   postcondition="satisfied"),
    lambda a: a["awaiting"] == [100] and a["episode"] is None
    and a["task_status"] == "awaiting_approval")

# --------------------------------------------------------------------------- #
# Round-5 counterexamples
# --------------------------------------------------------------------------- #

row("V01", "approval for filesystem.write|A, execution switched to filesystem.append|A",
    "approval binding",
    "an approval must name the action it authorized, not only the resource roles",
    {"approval_valid": False},
    lambda: {
        "write": decide([f(0, subject="filesystem.write/write|A",
                           approval_required=True,
                           approved_resource_roles=(("dest", "path", "A"),),
                           attempted_resource_roles=(("dest", "path", "A"),))]),
        "append": decide([f(0, subject="filesystem.append/append|A",
                            approval_required=True,
                            approved_resource_roles=(("dest", "path", "A"),),
                            attempted_resource_roles=(("dest", "path", "A"),))]),
    },
    lambda a: (a["append"]["outcomes"]["0"] == "not_run"
               and a["append"]["awaiting"] == [0]),
    gap=True)

row("V02", "approval for content X, execution writes content Y (same resource)",
    "approval binding",
    "an approval must bind the parameters the operator approved, not just roles",
    {"approval_valid": False},
    lambda: decide([f(0, approval_required=True,
                      approved_resource_roles=(("dest", "path", "A"),),
                      attempted_resource_roles=(("dest", "path", "A"),))]),
    lambda a: a["outcomes"]["0"] == "not_run" and a["awaiting"] == [0],
    gap=True)

row("V03", "all required succeeded + an optional step awaiting approval",
    "optional work",
    "optional work must not erase verified required success (Issue #61 line 35)",
    {"achievement": "achieved", "task_status": "completed", "goal_action": "complete"},
    lambda: decide([f(0), opt(100, status="pending", authorization_state="awaiting_approval",
                              attempts=0, result_present=False, execution_evidence=False,
                              verification_passed=None, current_attempt=None,
                              result_attempt=None, verification_attempt=None)],
                   postcondition="satisfied"),
    lambda a: a["achieved"] and a["task_status"] == "completed"
    and a["goal_action"] == "complete")

row("V04", "success envelope whose ok field is neither true nor false nor absent",
    "verification authority",
    "a malformed success envelope is unknown, not a definite failure",
    {"outcome": "unverifiable", "negative": []},
    lambda: decide([f(0, declared_ok="other")]),
    lambda a: a["outcomes"]["0"] == "unverifiable" and a["negative"] == [])

row("V05", "repeated run_goal after required failure; the caller resets its counter",
    "goal terminality",
    "terminality must be durable in the facts, not supplied by every caller",
    {"terminal_after_budget": True},
    lambda: {
        "first": decide([f(0, status="failed", verification_passed=False)],
                        prior_unsuccessful=0, budget=2),
        "hundredth": decide([f(0, status="failed", verification_passed=False)],
                            prior_unsuccessful=0, budget=2),
    },
    lambda a: a["hundredth"]["goal_action"] == "blocked",
    gap=True)

row("V06", "approval request that no decision ever resolves",
    "approval lifecycle",
    "an unanswered approval must have a durable terminal outcome (expiry)",
    {"terminal": True},
    lambda: decide([f(0, approval_required=True,
                      approved_resource_roles=None,
                      attempted_resource_roles=(("dest", "path", "A"),))],
                   prior_unsuccessful=99, budget=2),
    lambda a: a["goal_state"] == "failed",
    gap=True)

row("V07", "approval record with an empty ordered role set",
    "approval binding",
    "an empty approval set authorizes nothing",
    {"approval_valid": False},
    lambda: decide([f(0, approval_required=True,
                      approved_resource_roles=(),
                      attempted_resource_roles=())]),
    lambda a: a["outcomes"]["0"] == "not_run" and a["awaiting"] == [0],
    gap=True)

row("V08", "terminal task with a pending approval and a required failure",
    "approval lifecycle",
    "a terminal task must close its pending approvals (DENY-4)",
    {"expire_approvals": [100]},
    lambda: decide([f(0, status="failed", verification_passed=False),
                    opt(100, status="pending", authorization_state="awaiting_approval",
                        attempts=0, result_present=False, execution_evidence=False,
                        verification_passed=None, current_attempt=None,
                        result_attempt=None, verification_attempt=None)]),
    lambda a: a["task_status"] == "failed" and a["expire_approvals"] == [100])


# --------------------------------------------------------------------------- #
# Evaluation
# --------------------------------------------------------------------------- #

def evaluate() -> dict:
    rows, probes = [], []
    for spec in ROWS:
        actual = spec["fn"]()
        try:
            held = bool(spec["check"](actual))
        except Exception as exc:
            held, actual = False, {"error": f"{type(exc).__name__}: {exc}"}
        verdict = "RESOLVED" if held else ("UNRESOLVED" if spec["gap"] else "FAIL")
        rows.append({"id": spec["id"], "timeline": spec["timeline"],
                     "focus": spec["focus"], "requirement": spec["requirement"],
                     "expected": spec["expected"], "verdict": verdict,
                     "actual": actual})
    probes.append({
        "id": "P-approval",
        "name": "same approval, two actions",
        "detail": "the two decisions differ only by the step subject; approval validity is identical",
    })
    counts = {"rows": len(rows),
              "resolved": sum(1 for r in rows if r["verdict"] == "RESOLVED"),
              "unresolved": sum(1 for r in rows if r["verdict"] == "UNRESOLVED"),
              "fail": sum(1 for r in rows if r["verdict"] == "FAIL")}
    return {"model_path": str(MODEL_PATH), "model_sha256": MODEL_SHA256,
            "rev2_sha256": REV2_SHA256, "rows": rows, "probes": probes,
            "counts": counts}


def render_markdown(result: dict) -> str:
    out = ["# Agent 10 round 5 - contract revision 3 conformance", "",
           f"* subject: `{result['model_path']}`",
           f"* rev3 sha256: `{result['model_sha256']}`",
           f"* rev2 sha256: `{result['rev2_sha256']}` (unchanged since e8aefe4)",
           f"* rows: {result['counts']['rows']} | resolved: {result['counts']['resolved']}"
           f" | unresolved: {result['counts']['unresolved']}"
           f" | fail: {result['counts']['fail']}", "",
           "| row | timeline | focus | verdict | requirement |",
           "| --- | --- | --- | --- | --- |"]
    for r in result["rows"]:
        out.append(f"| {r['id']} | {r['timeline']} | {r['focus']} | "
                   f"{r['verdict']} | {r['requirement']} |")
    out.append("")
    return "\n".join(out)


def main(argv: list[str]) -> int:
    out_dir = Path(argv[1]).resolve() if len(argv) > 1 else HERE
    out_dir.mkdir(parents=True, exist_ok=True)
    result = evaluate()
    (out_dir / "round5-table.json").write_text(
        json.dumps(result, indent=2, sort_keys=True, default=str) + "\n")
    (out_dir / "round5-table.md").write_text(render_markdown(result))
    c = result["counts"]
    print(f"rows={c['rows']} resolved={c['resolved']} unresolved={c['unresolved']} "
          f"fail={c['fail']}")
    print(f"rev3 sha256={result['model_sha256']}")
    return 0 if c["fail"] == 0 and c["unresolved"] == 0 else (1 if c["fail"] else 2)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
