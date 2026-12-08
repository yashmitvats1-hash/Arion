"""Agent 3 - conformance of Agent 3's own reference (`0dae803`) against the
implementation-independent contract model (Issue #45).

The model decides from facts; the reference decides from `PlanStep` + events +
`ActionSpec`. For every case the same facts are expressed both ways and the two
verdicts are compared. A mismatch is a GAP THE PORT MUST CLOSE, not a bug in the
model; a case the reference has no input for is reported as NOT EXPRESSIBLE.

Run from anywhere:

    .venv/bin/python docs/coordination/agent-evidence/agent-03/conformance_reference.py
"""
from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("contract_model", HERE / "contract_model.py")
m = importlib.util.module_from_spec(_spec)
sys.modules["contract_model"] = m
_spec.loader.exec_module(m)
StepFacts = m.StepFacts

REPO = HERE.parents[3]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))          # a child without the repo root dies on import

import arion  # noqa: E402
from arion.capabilities.registry import ActionSpec  # noqa: E402
from arion.memory.models import Episode  # noqa: E402
from arion.memory.promotion import classify_guidance  # noqa: E402
from arion.state import outcomes as canon  # noqa: E402
from arion.state.models import (  # noqa: E402
    PlanStep, StepStatus, Task, VerificationPolicy,
)


def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(REPO), *args],
                          capture_output=True, text=True, check=True).stdout.strip()


def ev(kind: str, index: int, **detail):
    return SimpleNamespace(kind=kind, task_id="t", step_id=f"step_{index}",
                           success=True, detail=detail)


def to_reference(f: StepFacts, declared_via: str = "trusted", capability: str = "probe.tool"):
    result = None
    if f.result_present:
        result = {}
        if f.declared_ok != "absent":
            result["ok"] = {"true": True, "false": False}.get(f.declared_ok, "maybe")
        if f.status_code is not None:
            result["status"] = f.status_code
        if f.error_shaped:
            result["error"] = "upstream: not found"
    policy = f.policy if isinstance(f.policy, str) else None
    step = PlanStep(
        index=f.index, intent="probe", capability=capability, action="run",
        scope="probe:run", params={},
        verification=VerificationPolicy(policy, {}) if policy else None,
        verification_absent=False,
        status=StepStatus(f.status), attempts=f.attempts, result=result,
        error=None, required=f.required if isinstance(f.required, bool) else True,
        outcome=f.persisted_outcome if isinstance(f.persisted_outcome, str) else None,
    )
    events = []
    if f.execution_evidence:
        events.append(ev("capability.executed", f.index))
    if f.verification_passed is True:
        events.append(ev("verification.passed", f.index))
    elif f.verification_passed is False:
        events.append(ev("verification.failed", f.index))
    if f.last_mutation == "attempted":
        events.append(ev("mutation.attempted", f.index))
    elif f.last_mutation == "succeeded":
        events += [ev("mutation.attempted", f.index), ev("mutation.succeeded", f.index)]
    elif f.last_mutation == "failed":
        events += [ev("mutation.attempted", f.index), ev("mutation.failed", f.index)]
    elif f.last_mutation == "requires_recovery":
        events += [ev("mutation.attempted", f.index), ev("mutation.failed", f.index),
                   ev("mutation.requires_recovery", f.index)]
    elif f.last_mutation == "in_doubt":
        events += [ev("mutation.attempted", f.index), ev("mutation.in_doubt", f.index)]
    if f.recovered:
        events.append(ev("step.recovered", f.index, decision=f.recovered))
    if f.denial_event:
        events.append(ev("permission.denied", f.index, reason="outside boundary"))
    spec = ActionSpec(
        name="run", description="probe", required_scope="probe:run",
        side_effects="mutating" if f.mutating else "read_only",
        retry_safe=bool(f.explicitly_replay_safe), idempotent=bool(f.explicitly_replay_safe),
        default_verification=({"policy": policy} if declared_via == "registry" and policy else None),
        trusted_verification=((policy,) if declared_via == "trusted" and policy else ()),
    )
    return step, events, spec


OK = dict(status="succeeded", attempts=1, result_present=True,
          execution_evidence=True, verification_passed=True)
# name, facts, declared_via, capability, expressible in the reference
STEP_CASES: list[tuple[str, StepFacts, str, str, bool]] = [
    ("succeeded, read-only, explicit", StepFacts(**OK), "trusted", "probe.tool", True),
    ("succeeded, mutation, trusted_verification", StepFacts(mutating=True, **OK), "trusted", "probe.tool", True),
    ("succeeded, mutation, registry default only (C-3)", StepFacts(mutating=True, author_declared=False, **OK), "registry", "probe.tool", True),
    ("succeeded, mutation, plan-proposed only", StepFacts(mutating=True, author_declared=False, **OK), "none", "probe.tool", True),
    ("unknown policy", StepFacts(policy="totally_unknown", **OK), "trusted", "probe.tool", True),
    ("schema_keys with empty keys", StepFacts(policy="schema_keys", policy_checks_something=False, **OK), "trusted", "probe.tool", True),
    ("historical_default authority", StepFacts(authority="historical_default", **OK), "trusted", "probe.tool", False),
    ("declared ok is False (non-http)", StepFacts(declared_ok="false", **OK), "trusted", "probe.tool", True),
    ("declared ok is not a boolean", StepFacts(declared_ok="other", **OK), "trusted", "probe.tool", True),
    ("status 404 (non-http capability)", StepFacts(status_code=404, **OK), "trusted", "probe.tool", True),
    ("status 404 (http.get)", StepFacts(status_code=404, **OK), "trusted", "http.get", True),
    ("error-shaped observation", StepFacts(error_shaped=True, **OK), "trusted", "probe.tool", True),
    ("denied by event", StepFacts(status="failed", denial_event=True), "trusted", "probe.tool", True),
    ("failed after execution", StepFacts(status="failed", attempts=1, execution_evidence=True), "trusted", "probe.tool", True),
    ("refused before execution", StepFacts(status="failed"), "trusted", "probe.tool", True),
    ("skipped", StepFacts(status="skipped"), "trusted", "probe.tool", True),
    ("pending", StepFacts(status="pending"), "trusted", "probe.tool", True),
    ("running, undeclared", StepFacts(status="running", attempts=1), "trusted", "probe.tool", True),
    ("running, never dispatched", StepFacts(status="running"), "trusted", "probe.tool", True),
    ("running, declared replay-safe", StepFacts(status="running", attempts=1, explicitly_replay_safe=True), "trusted", "probe.tool", True),
    ("mutation attempted, unsettled", StepFacts(status="failed", attempts=1, execution_evidence=True, last_mutation="attempted"), "trusted", "probe.tool", True),
    ("mutation requires_recovery", StepFacts(status="failed", attempts=1, execution_evidence=True, last_mutation="requires_recovery"), "trusted", "probe.tool", True),
    ("step.recovered in_doubt", StepFacts(status="failed", recovered="in_doubt"), "trusted", "probe.tool", True),
    ("persisted in_doubt on a succeeded row", StepFacts(persisted_outcome="in_doubt", **OK), "trusted", "probe.tool", True),
    ("persisted failed on a succeeded row", StepFacts(persisted_outcome="failed", **OK), "trusted", "probe.tool", True),
    ("stale label succeeded on a skipped row", StepFacts(status="skipped", persisted_outcome="succeeded"), "trusted", "probe.tool", True),
    ("stale label succeeded on a failed row", StepFacts(status="failed", attempts=2, execution_evidence=True, persisted_outcome="succeeded"), "trusted", "probe.tool", True),
    ("stale label succeeded, no attempt", StepFacts(status="succeeded", persisted_outcome="succeeded"), "trusted", "probe.tool", True),
    ("succeeded, no attempt, no result", StepFacts(status="succeeded"), "trusted", "probe.tool", True),
    ("succeeded, result, no attempt record", StepFacts(status="succeeded", result_present=True), "trusted", "probe.tool", True),
    ("succeeded, attempt, no result", StepFacts(status="succeeded", attempts=1, execution_evidence=True, verification_passed=True), "trusted", "probe.tool", True),
    ("succeeded, no verification event", StepFacts(status="succeeded", attempts=1, result_present=True, execution_evidence=True), "trusted", "probe.tool", True),
    ("succeeded, verification failed event", StepFacts(status="succeeded", attempts=1, result_present=True, execution_evidence=True, verification_passed=False), "trusted", "probe.tool", True),
    ("conflicting observations", StepFacts(conflicting_observation=True, **OK), "trusted", "probe.tool", False),
]

# name, facts, spec registered?
FENCE_CASES: list[tuple[str, StepFacts, bool]] = [
    ("unsettled mutation, capability registered", StepFacts(status="running", attempts=1, last_mutation="attempted", mutating=True), True),
    ("unsettled mutation, capability unregistered", StepFacts(status="running", attempts=1, last_mutation="attempted", mutating=True), False),
    ("settled mutation, row still RUNNING", StepFacts(status="running", attempts=1, last_mutation="succeeded", mutating=True), True),
    ("unsettled mutation, declared replay-safe", StepFacts(status="running", attempts=1, last_mutation="attempted", mutating=True, explicitly_replay_safe=True), True),
]


def _row(i: int, status: str, **kw) -> dict:
    return {"index": i, "capability": "probe.tool", "action": "run", "status": status,
            "attempts": kw.pop("attempts", 1 if status in ("succeeded", "failed") else 0),
            "resource": f"res{i}", **kw}


def _episode(eid: str, outcome: str, plan: list[dict], **kw) -> Episode:
    return Episode(episode_id=eid, goal="probe", outcome=outcome, plan_summary=plan,
                   verification=kw.pop("verification", {}) or {},
                   failures=list(kw.pop("failures", ()) or ()),
                   authorization=kw.pop("authorization", {}) or {},
                   achievement=kw.pop("achievement", None),
                   step_outcomes=list(kw.pop("step_outcomes", ()) or ()), **kw)


# name, episode, expressible in the reference
MEMORY_CASES: list[tuple[str, Episode, bool]] = [
    ("achieved episode, verified",
     _episode("m1", "completed", [_row(0, "succeeded")], verification={"passed": [0]},
              achievement="achieved", step_outcomes=["0:succeeded"]), True),
    ("stored achieved, outcome failed, one failure",
     _episode("m2", "failed", [_row(0, "failed")],
              failures=[{"step": 0, "error": "boom"}], achievement="achieved",
              step_outcomes=["0:failed"]), True),
    ("legacy episode, no verification data",
     _episode("m3", "completed", [_row(0, "succeeded")], achievement="achieved",
              step_outcomes=["0:succeeded"]), True),
    ("stored achieved, required step skipped",
     _episode("m4", "completed", [_row(0, "skipped")], achievement="achieved",
              step_outcomes=["0:skipped"]), True),
    ("stored achieved, step not established",
     _episode("m5", "completed", [_row(0, "succeeded")],
              verification={"unverifiable": [0]}, achievement="achieved",
              step_outcomes=["0:unverifiable"]), True),
    ("denied episode",
     _episode("m6", "denied", [_row(0, "failed")],
              authorization={"denials": [{"step": 0, "kind": "permission.denied"}]},
              achievement="not_achieved", step_outcomes=["0:denied"]), True),
    ("conflicting observations",
     _episode("m7", "completed", [_row(0, "succeeded")], verification={"passed": [0]},
              achievement="achieved", step_outcomes=["0:succeeded"],
              tags=["observation_conflict"]), False),
]


def episode_to_facts(ep: Episode) -> list[StepFacts]:
    """The same episode expressed as model facts (the port must do this too)."""
    ver = ep.verification or {}
    passed = set(ver.get("passed") or ())
    failed = set(ver.get("failed") or ())
    unverifiable = set(ver.get("unverifiable") or ())
    denied = bool((ep.authorization or {}).get("denials"))
    conflict = "observation_conflict" in (ep.tags or ())
    facts = []
    for i, row in enumerate(ep.plan_summary):
        status = str(row.get("status", "succeeded"))
        ran = status in ("succeeded", "failed")
        facts.append(StepFacts(
            index=i, required=row.get("required", True), status=status,
            attempts=int(row.get("attempts", 1 if ran else 0)), result_present=ran,
            execution_evidence=ran,
            verification_passed=True if i in passed else (False if i in failed else None),
            policy="totally_unknown" if i in unverifiable else "non_empty",
            denial_event=denied and status == "failed",
            conflicting_observation=conflict,
            subject=f"{row.get('capability', 'cap')}/{row.get('action', 'act')}|"
                    f"{row.get('resource', i)}"))
    return facts


class _Registry:
    def __init__(self, specs):
        self._specs = specs

    def action_spec(self, capability, action):
        return self._specs.get((capability, action))


def main() -> int:
    lines = ["Agent 3 - contract model (rev 2) vs Agent 3's reference implementation",
             f"import fingerprint: arion from {Path(arion.__file__).parent}",
             f"repository: {REPO}",
             f"HEAD: {_git('rev-parse', '--short', 'HEAD')}",
             f"outcomes.py blob: {_git('rev-parse', 'HEAD:arion/state/outcomes.py')}",
             f"promotion.py blob: {_git('rev-parse', 'HEAD:arion/memory/promotion.py')}",
             ""]
    gaps: list[str] = []

    # ---- step level ------------------------------------------------------- #
    lines += ["## Step outcome", "",
              f"{'case':46} {'contract':13} {'reference':13} match"]
    step_total = step_bad = step_na = 0
    for name, facts, declared_via, capability, expressible in STEP_CASES:
        want = m.step_outcome(facts)
        step, events, spec = to_reference(facts, declared_via, capability)
        got = canon.step_outcome(step, events, spec).value
        step_total += 1
        if not expressible:
            step_na += 1
            verdict = "n/a"
        else:
            step_bad += want != got
            verdict = "yes" if want == got else "NO"
        lines.append(f"{name:46} {want:13} {got:13} {verdict}")
        if expressible and want != got:
            gaps.append(f"step  {name}: contract={want} reference={got}")
        elif not expressible:
            gaps.append(f"step  {name}: NOT EXPRESSIBLE - the reference has no input "
                        f"(contract={want}, reference={got})")

    # ---- task level ------------------------------------------------------- #
    lines += ["", "## Task verdict (112 required x optional combinations)", "",
              f"{'required':46} {'optional':34} {'contract':13} {'reference':13} "
              f"{'model(ref outcomes)':20} match"]
    task_total = task_bad = verdict_bad = 0
    for rname, req in m.REQUIRED_CASES.items():
        for oname, opt in m.OPTIONAL_CASES.items():
            facts = m.build_steps(req, opt)
            steps, events, specs = [], [], {}
            for f in facts:
                s, e, sp = to_reference(f)
                steps.append(s)
                events += e
                specs[(s.capability, s.action)] = sp
            task = Task(id="t", goal_id="g", description="probe", steps=steps)
            want = m.task_verdict(facts)["achievement"]
            got = canon.evaluate_completion(task, events, _Registry(specs)).achievement.value
            ref_outcomes = canon.step_outcomes(steps, events, _Registry(specs))
            # the model's verdict aggregation over the REFERENCE's own step outcomes
            as_facts = [m._nominal(ref_outcomes[f.index].value, f.index, m.is_required(f))
                        for f in facts]
            model_on_ref = m.task_verdict(as_facts)["achievement"]
            task_total += 1
            task_bad += want != got
            verdict_bad += model_on_ref != got
            lines.append(f"{rname:46} {oname:34} {want:13} {got:13} {model_on_ref:20} "
                         f"{'yes' if want == got else 'NO'}")

    # ---- recovery fence --------------------------------------------------- #
    lines += ["", "## Recovery fence (steps a resume must never dispatch again)", "",
              f"{'case':46} {'contract':13} {'reference':13} match"]
    fence_total = fence_bad = 0
    for name, facts, registered in FENCE_CASES:
        want = sorted(f.index for f in [facts] if m.step_outcome(f) == "in_doubt")
        step, events, spec = to_reference(facts)
        registry = _Registry({(step.capability, step.action): spec} if registered else {})
        got = sorted(s.index for s, _ in canon.unsettled_mutations(
            Task(id="t", goal_id="g", description="probe", steps=[step]), events, registry))
        fence_total += 1
        fence_bad += want != got
        lines.append(f"{name:46} {str(want):13} {str(got):13} "
                     f"{'yes' if want == got else 'NO'}")
        if want != got:
            gaps.append(f"fence {name}: contract={want} reference={got}")

    # ---- memory ----------------------------------------------------------- #
    lines += ["", "## Memory promotion (positive guidance from one episode)", "",
              f"{'case':46} {'contract':13} {'reference':13} match"]
    mem_total = mem_bad = mem_na = 0
    for name, episode, expressible in MEMORY_CASES:
        want = bool(m.memory_decisions(episode_to_facts(episode))["positive"])
        got = bool(classify_guidance(episode).allow_positive)
        mem_total += 1
        if not expressible:
            mem_na += 1
            verdict = "n/a"
        else:
            mem_bad += want != got
            verdict = "yes" if want == got else "NO"
        lines.append(f"{name:46} {str(want):13} {str(got):13} {verdict}")
        if expressible and want != got:
            gaps.append(f"mem   {name}: contract={want} reference={got}")
        elif not expressible:
            gaps.append(f"mem   {name}: NOT EXPRESSIBLE - the reference has no input "
                        f"(contract={want}, reference={got})")

    lines += ["",
              f"step level : {step_total - step_bad - step_na}/{step_total - step_na} agree, "
              f"{step_bad} gaps, {step_na} not expressible",
              f"task level : {task_total - task_bad}/{task_total} agree, {task_bad} rows differ",
              f"verdict logic isolated (model over the reference's own step outcomes): "
              f"{task_total - verdict_bad}/{task_total} agree",
              f"fence      : {fence_total - fence_bad}/{fence_total} agree, {fence_bad} gaps",
              f"memory     : {mem_total - mem_bad - mem_na}/{mem_total - mem_na} agree, "
              f"{mem_bad} gaps, {mem_na} not expressible",
              "", "Gaps and unexpressible cases (the port must close them):"]
    lines += [f"  {g}" for g in gaps]
    out = HERE / "conformance_reference.txt"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:8]))
    print(f"step {step_total - step_bad - step_na}/{step_total - step_na} agree, "
          f"{step_bad} gaps, {step_na} n/a | "
          f"task {task_total - task_bad}/{task_total} | "
          f"fence {fence_total - fence_bad}/{fence_total} | "
          f"memory {mem_total - mem_bad - mem_na}/{mem_total - mem_na} agree, "
          f"{mem_bad} gaps, {mem_na} n/a")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
