#!/usr/bin/env python3
"""Agent 1 - Round 5 (Issue #78) read-only probe of the six semantic-conflict
areas at the frozen validation pin 5c505a413de867d485a53ad8d66da5bd097cb9c2.

The probe imports `arion` from the tree on PYTHONPATH. It performs no network
call (the HTTP transport is scripted), writes no file, and edits nothing.

    git archive 5c505a4 arion | tar -x -C /tmp/pin
    PYTHONPATH=/tmp/pin python3 agent-01-round5-six-area-probe-2026-12-06.py <label>

Each probe prints: id | area | question / observed / contract / verdict.
Verdicts:
  FINDING  the tree contradicts the named clause of Agent 3's normative
           contract (PR #60, agent-03-normative-contract-decision-table) or a
           Round-4 ruling of Agent 1 (PR #63 section 3)
  CONFORM  the tree matches the clause
  CONTROL  a positive or negative control; it must behave as it does
  N/A      the symbol does not exist at this tree
"""
from __future__ import annotations

import sys
from types import SimpleNamespace

LABEL = sys.argv[1] if len(sys.argv) > 1 else "tree"
print(f"Agent 1 Round 5 six-area probe - tree={LABEL} - python {sys.version.split()[0]}")

from arion.capabilities.http import HttpGetCapability, HttpResponse  # noqa: E402
from arion.capabilities.redirects import redirect_authorizer_scope  # noqa: E402
from arion.capabilities.registry import ActionSpec  # noqa: E402
from arion.memory import models as memory_models  # noqa: E402
from arion.memory.models import Episode  # noqa: E402
from arion.memory.reflector import DeterministicReflector  # noqa: E402
from arion.observability.error_boundary import sanitize_error_text  # noqa: E402
from arion.observability.events import EVENT_KINDS  # noqa: E402
from arion.state.models import (  # noqa: E402
    PlanStep,
    StepStatus,
    Task,
    VerificationPolicy,
)

try:
    from arion.state import outcomes as O  # type: ignore
except Exception as exc:  # pragma: no cover - base tree
    O = None
    print(f"NOTE arion.state.outcomes not importable: {exc!r}")
try:
    from arion.memory import promotion as P  # type: ignore
except Exception as exc:  # pragma: no cover - base tree
    P = None
    print(f"NOTE arion.memory.promotion not importable: {exc!r}")
try:
    from arion.state.models import task_achieved, task_required_steps  # type: ignore
except Exception:
    task_achieved = task_required_steps = None
try:
    from arion.state.models import StepOutcome  # type: ignore
except Exception:
    StepOutcome = None

COUNTS = {"FINDING": 0, "CONFORM": 0, "CONTROL": 0, "N/A": 0}


def report(pid: str, area: str, question: str, observed: str, contract: str, verdict: str) -> None:
    COUNTS[verdict] = COUNTS.get(verdict, 0) + 1
    print(f"\n{pid} | {area} | {question}")
    print(f"    observed: {observed}")
    print(f"    contract: {contract}")
    print(f"    verdict : {verdict}")


def ev(kind: str, index: int = 0) -> SimpleNamespace:
    return SimpleNamespace(kind=kind, step_id=f"step_{index}", detail={}, success=None)


def step(**kw) -> PlanStep:
    base = dict(
        index=0,
        intent="probe step",
        capability="filesystem.read",
        action="read",
        scope="filesystem:read",
        params={"path": "/tmp/probe"},
        verification=VerificationPolicy("non_empty", {}),
        status=StepStatus.PENDING,
        attempts=1,
        max_attempts=2,
        result={"content": "x"},
    )
    base.update(kw)
    return PlanStep(**base)


def row(**kw) -> PlanStep:
    """A stored row rehydrated through PlanStep.from_dict."""
    base = {
        "index": 0,
        "intent": "probe step",
        "capability": "filesystem.read",
        "action": "read",
        "scope": "filesystem:read",
        "params": {"path": "/tmp/probe"},
        "verification": {"policy": "non_empty", "args": {}},
        "status": "pending",
        "attempts": 0,
        "max_attempts": 2,
        "result": None,
        "error": None,
    }
    base.update(kw)
    return PlanStep.from_dict(base)


# --------------------------------------------------------------------------- #
# A. arion/capabilities/http.py - redirect error text (Fresh-03 HIGH)
# --------------------------------------------------------------------------- #
SECRET_Q = "token=SECRET-Q-9f3a"
SECRET_F = "frag-SECRET-F-77c1"
START = "https://a.example/start?x=1"
ESCAPE = f"https://b.example/cb?{SECRET_Q}#{SECRET_F}"
SAME = f"https://a.example/final?{SECRET_Q}#{SECRET_F}"


class ScriptedTransport:
    def __init__(self, script: dict[str, HttpResponse]):
        self.script = script
        self.calls: list[str] = []

    def get(self, url: str, timeout: float, max_bytes: int) -> HttpResponse:
        self.calls.append(url)
        return self.script[url]


def http_error_text(target: str, authorizer=None) -> str:
    cap = HttpGetCapability(
        transport=ScriptedTransport({START: HttpResponse(302, {"location": target}, "")}),
        allowed_origins={"https://a.example"},
    )
    try:
        if authorizer is None:
            cap.execute("get", {"url": START})
        else:
            with redirect_authorizer_scope(authorizer):
                cap.execute("get", {"url": START})
    except Exception as exc:  # CapabilityError
        return sanitize_error_text(exc, max_length=500)
    return "(no error raised)"


PLAIN_Q = "q=SECRET-Q-9f3a"
PLAIN_F = "frag-SECRET-F-77c1"
PLAIN_ESCAPE = f"https://b.example/cb?{PLAIN_Q}#{PLAIN_F}"
PLAIN_SAME = f"https://a.example/final?{PLAIN_Q}#{PLAIN_F}"

text = http_error_text(PLAIN_ESCAPE)
report(
    "A1", "http.py", "origin-escape redirect error, query key 'q': does the durable error text keep the hop's query/fragment?",
    f"sanitize_error_text(...) = {text!r}; query kept={PLAIN_Q in text}; fragment kept={PLAIN_F in text}",
    "Fresh-03 HIGH / Agent 18: a redirect error must not persist URL query or fragment values in logs or durable state",
    "FINDING" if (PLAIN_Q in text or PLAIN_F in text) else "CONFORM",
)
text = http_error_text(PLAIN_SAME, authorizer=lambda initial, target: False)
report(
    "A2", "http.py", "policy-rejected redirect error, query key 'q': same question on the per-hop authorizer path",
    f"sanitize_error_text(...) = {text!r}; query kept={PLAIN_Q in text}; fragment kept={PLAIN_F in text}",
    "same as A1",
    "FINDING" if (PLAIN_Q in text or PLAIN_F in text) else "CONFORM",
)
text = http_error_text(ESCAPE)
report(
    "A1c", "http.py", "the same origin-escape error with query key 'token': what does the credential-convention redactor do?",
    f"sanitize_error_text(...) = {text!r}; query kept={SECRET_Q in text}; fragment kept={SECRET_F in text}",
    "control: sanitize_error_text redacts only the names in its convention list (token, secret, password, api key, ...), not URL structure",
    "CONTROL" if (SECRET_Q not in text and SECRET_F not in text) else "FINDING",
)
cap = HttpGetCapability(
    transport=ScriptedTransport({
        START: HttpResponse(302, {"location": SAME}, ""),
        SAME: HttpResponse(200, {"content-type": "text/plain"}, "ok"),
    }),
    allowed_origins={"https://a.example"},
)
obs = cap.execute("get", {"url": START})
blob = repr(obs)
report(
    "A3", "http.py", "success path after a same-origin redirect: is the hop's query/fragment absent from the observation?",
    f"url={obs.get('url')!r} url_redacted={obs.get('url_redacted')!r} "
    f"requested_url_fingerprint={'requested_url_fingerprint' in obs} "
    f"secret anywhere in observation={SECRET_Q in blob or SECRET_F in blob}",
    "control: the success path presents display/fingerprint/redacted only",
    "CONTROL" if (SECRET_Q not in blob and SECRET_F not in blob and obs.get("url_redacted") is True) else "FINDING",
)

# --------------------------------------------------------------------------- #
# B. arion/state/models.py - required work (R-REQ-1/2/4)
# --------------------------------------------------------------------------- #
if O is None:
    report("B*", "state/models.py", "required-work semantics", "arion.state.outcomes absent", "R-REQ-1..4", "N/A")
else:
    s = row(optional="false")
    report(
        "B1", "state/models.py", "stored row with optional=\"false\" (a string): is the step still REQUIRED?",
        f"PlanStep.optional={s.optional!r}; step_is_required={O.step_is_required(s)}",
        "R-REQ-1: only an explicit boolean False makes a step optional; \"false\" is REQUIRED; never bool(...)",
        "FINDING" if O.step_is_required(s) is False else "CONFORM",
    )
    s = row(required="false")
    report(
        "B2", "state/models.py", "stored row with required=\"false\" (a string)",
        f"PlanStep.required={s.required!r}; step_is_required={O.step_is_required(s)}",
        "R-REQ-1: fail closed - REQUIRED",
        "CONTROL" if O.step_is_required(s) is True else "FINDING",
    )
    s = step(required=False)
    div = None if task_required_steps is None else [x.index for x in task_required_steps(Task(id="t", goal_id="g", description="d", steps=[s]))]
    report(
        "B3", "state/models.py", "row with the canonical required=False: do the two accessors agree?",
        f"step_is_required={O.step_is_required(s)}; task_required_steps -> {div}",
        "R-REQ-2: one accessor (step_is_required); the engine's required set must be the same set",
        "FINDING" if (div is not None and O.step_is_required(s) is False) else "CONFORM",
    )
    s = step(optional=True)
    div = None if task_required_steps is None else [x.index for x in task_required_steps(Task(id="t", goal_id="g", description="d", steps=[s]))]
    report(
        "B4", "state/models.py", "row with the compatibility optional=True: do the two accessors agree?",
        f"step_is_required={O.step_is_required(s)}; task_required_steps -> {div}",
        "R-REQ-4: honoured at the boundary and canonicalized to required=False on ingest",
        "CONTROL" if (div == [] and O.step_is_required(s) is False) else "FINDING",
    )
    s = step(optional=True, required=True)
    d = s.to_dict()
    report(
        "B5", "state/models.py", "conflicting row optional=True and required=True: what is written back?",
        f"to_dict keys: optional={d.get('optional')!r} required={d.get('required')!r}",
        "R-REQ-4: canonicalized on ingest, so a conflicting row cannot persist",
        "FINDING" if d.get("optional") is True and d.get("required") is None else "CONFORM",
    )

# --------------------------------------------------------------------------- #
# C/D. arion/state/outcomes.py - label authority and the execution record
# --------------------------------------------------------------------------- #
if O is None:
    report("C*/D*", "state/outcomes.py", "step classifier", "arion.state.outcomes absent", "V-AUTH-5, EXEC-1..4", "N/A")
else:
    s = step(status=StepStatus.FAILED, outcome="succeeded", error="boom")
    got = O.step_outcome(s, [], None)
    report(
        "C1", "state/outcomes.py", "FAILED row carrying the persisted label outcome='succeeded'",
        f"step_outcome -> {got.value}",
        "D-1 / V-AUTH-5: the persisted label may only take away; a label may never elevate a row",
        "FINDING" if got.value == "succeeded" else "CONFORM",
    )
    s = step(status=StepStatus.FAILED, error="boom")
    got = O.step_outcome(s, [], None)
    report(
        "C2", "state/outcomes.py", "the same FAILED row without a persisted label",
        f"step_outcome -> {got.value}",
        "control: FAILED",
        "CONTROL" if got.value == "failed" else "FINDING",
    )
    s = step(status=StepStatus.SUCCEEDED, outcome="failed")
    got = O.step_outcome(s, [], None)
    report(
        "C3", "state/outcomes.py", "SUCCEEDED row carrying the persisted label outcome='failed'",
        f"step_outcome -> {got.value}",
        "V-AUTH-5c: the label removes the positive claim and adds no other claim -> UNVERIFIABLE",
        "FINDING" if got.value != "unverifiable" else "CONFORM",
    )
    s = step(status=StepStatus.SUCCEEDED, attempts=0, result=None)
    got = O.step_outcome(s, [], None)
    report(
        "D1", "state/outcomes.py", "SUCCEEDED row with attempts=0, result=None and no verification event",
        f"step_outcome -> {got.value}",
        "D-2 / EXEC-1..4: without an attempt, a result and a correlated verification verdict the outcome is NOT_RUN or UNVERIFIABLE",
        "FINDING" if got.value == "succeeded" else "CONFORM",
    )
    s = step(status=StepStatus.SUCCEEDED, verification=VerificationPolicy("no_such_policy", {}))
    got = O.step_outcome(s, [], None)
    report(
        "D2", "state/outcomes.py", "SUCCEEDED row with an unknown verification policy",
        f"step_outcome -> {got.value}",
        "V-AUTH-1: unknown policy -> UNVERIFIABLE",
        "CONTROL" if got.value == "unverifiable" else "FINDING",
    )
    s = step(status=StepStatus.SUCCEEDED, verification=VerificationPolicy("write_verified", {}))
    untrusted = ActionSpec(name="write", description="probe", required_scope="filesystem:write",
                           side_effects="mutating", reversible=False, idempotent=False, retry_safe=False,
                           resource_kind="filesystem:path", resource_param="path")
    trusted = ActionSpec(name="write", description="probe", required_scope="filesystem:write",
                         side_effects="mutating", reversible=False, idempotent=False, retry_safe=False,
                         resource_kind="filesystem:path", resource_param="path",
                         trusted_verification=("write_verified",))
    got_u = O.step_outcome(s, [], untrusted)
    got_t = O.step_outcome(s, [], trusted)
    report(
        "D3", "state/outcomes.py", "mutating spec without / with trusted_verification, policy write_verified",
        f"untrusted -> {got_u.value}; trusted -> {got_t.value}",
        "D-3 / V-AUTH-3: a mutation verified by a policy not in ActionSpec.trusted_verification -> UNVERIFIABLE",
        "CONTROL" if (got_u.value == "unverifiable" and got_t.value == "succeeded") else "FINDING",
    )
    s = step(status=StepStatus.SUCCEEDED, verification_absent=True)
    got = O.step_outcome(s, [], None)
    report(
        "D4", "state/outcomes.py", "SUCCEEDED row rehydrated with NO declared verification (historical fallback)",
        f"step_outcome -> {got.value}; the classifier is called with authority='explicit' unconditionally",
        "V-AUTH-4: authority historical_default -> UNVERIFIABLE; the classifier must read the resolver's authority",
        "FINDING" if got.value == "succeeded" else "CONFORM",
    )
    s = step(status=StepStatus.RUNNING)
    got = O.step_outcome(s, [ev("mutation.attempted")], None)
    report(
        "D5", "state/outcomes.py", "RUNNING row whose last ledger entry is mutation.attempted",
        f"step_outcome -> {got.value}",
        "IN-DOUBT-1: a dispatched RUNNING step that is not explicitly replay-safe -> IN_DOUBT",
        "FINDING" if got.value != "in_doubt" else "CONFORM",
    )
    s = step(status=StepStatus.SUCCEEDED)
    got = O.step_outcome(s, [ev("mutation.attempted"), ev("mutation.in_doubt")], None)
    report(
        "D6", "state/outcomes.py", "SUCCEEDED row whose last ledger entry is mutation.in_doubt",
        f"step_outcome -> {got.value}; 'mutation.in_doubt' in EVENT_KINDS = {'mutation.in_doubt' in EVENT_KINDS}",
        "IN-DOUBT-3: last entry mutation.in_doubt -> IN_DOUBT (it is evidence of doubt, not a settlement)",
        "FINDING" if got.value != "in_doubt" else "CONFORM",
    )
    s = step(status=StepStatus.SUCCEEDED)
    got = O.step_outcome(s, [ev("mutation.attempted"), ev("mutation.requires_recovery")], None)
    report(
        "D7", "state/outcomes.py", "SUCCEEDED row whose last ledger entry is mutation.requires_recovery",
        f"step_outcome -> {got.value}",
        "IN-DOUBT-3: mutation.requires_recovery is a recovery obligation, not a settlement -> IN_DOUBT",
        "FINDING" if got.value != "in_doubt" else "CONFORM",
    )
    s = step(status=StepStatus.SUCCEEDED)
    got = O.step_outcome(s, [ev("mutation.attempted"), ev("mutation.succeeded")], None)
    report(
        "D8", "state/outcomes.py", "SUCCEEDED row whose attempt is settled by mutation.succeeded",
        f"step_outcome -> {got.value}",
        "control: a settled attempt is not in doubt",
        "CONTROL" if got.value == "succeeded" else "FINDING",
    )
    s = step(status=StepStatus.SUCCEEDED)
    got = O.step_outcome(s, [ev("goal.approval.denied")], None)
    report(
        "D9", "state/outcomes.py", "FAILED row whose only denial event is goal.approval.denied",
        f"step_outcome(FAILED) -> {O.step_outcome(step(status=StepStatus.FAILED), [ev('goal.approval.denied')], None).value}",
        "DENY-1: permission.denied, approval.denied or goal.approval.denied correlated to the step -> DENIED",
        "FINDING" if O.step_outcome(step(status=StepStatus.FAILED), [ev("goal.approval.denied")], None).value != "denied" else "CONFORM",
    )

    # E. TASK-4
    req = step(index=0, status=StepStatus.FAILED, error="boom")
    opt = step(index=1, status=StepStatus.SUCCEEDED)
    task = Task(id="t", goal_id="g", description="d", steps=[req, opt])
    verdict = O.evaluate_completion(task, [], None)
    report(
        "E1", "state/outcomes.py", "required FAILED + optional SUCCEEDED",
        f"evaluate_completion -> achievement={verdict.achievement.value} achieved={verdict.achieved}",
        "TASK-4: an optional success never lifts NOT_ACHIEVED to PARTIAL",
        "FINDING" if verdict.achievement.value == "partial" else "CONFORM",
    )
    verdict = O.evaluate_completion(Task(id="t", goal_id="g", description="d", steps=[req]), [], None)
    report(
        "E2", "state/outcomes.py", "required FAILED only",
        f"evaluate_completion -> achievement={verdict.achievement.value}",
        "control: NOT_ACHIEVED",
        "CONTROL" if verdict.achievement.value == "not_achieved" else "FINDING",
    )

    # F. predicate divergence
    s = step(status=StepStatus.SUCCEEDED, verification=VerificationPolicy("write_verified", {}))
    task = Task(id="t", goal_id="g", description="d", steps=[s])
    a = None if task_achieved is None else task_achieved(task)
    v = O.evaluate_completion(task, [ev("mutation.attempted")], None)
    report(
        "F1", "state/models.py + state/outcomes.py", "required SUCCEEDED step with an unsettled mutation attempt: do the two completion predicates agree?",
        f"task_achieved (models.py, used by lifecycle.py) = {a}; evaluate_completion (outcomes.py) = {v.achievement.value}",
        "C-1 / TASK-7: exactly one completion predicate; every path routes through it",
        "FINDING" if (a is True and v.achievement.value == "in_doubt") else "CONFORM",
    )

# --------------------------------------------------------------------------- #
# G. arion/memory/reflector.py - narration and the duplicated constant
# --------------------------------------------------------------------------- #
episode = Episode(
    episode_id="e-probe",
    goal="probe goal",
    outcome="failed",
    task_id="t-probe",
    plan_summary=[{"index": 0, "intent": "write the file", "capability": "filesystem.write",
                   "action": "write", "status": "skipped", "scope": "filesystem:write"}],
    actions=[{"capability": "filesystem.write", "action": "write", "status": "skipped", "attempts": 0}],
    verification={"passed": [], "failed": [], "skipped": [0], "denied": [], "unverifiable": [],
                  "in_doubt": [], "not_run": []},
    failures=[{"step": 0, "capability": "filesystem.write", "action": "write",
               "error": "skipped by memory guidance", "category": "skipped_work"}],
    authorization={"denials": [], "approvals_required": []},
)
reflection = DeterministicReflector().reflect(episode)
report(
    "G1", "memory/reflector.py", "episode whose only failure record has category skipped_work: how is what_failed narrated?",
    f"what_failed={reflection.what_failed!r}",
    "Round-4 ruling (PR #63 section 3): avoided / unverified work is never narrated as an execution failure",
    "FINDING" if "failure(s)" in reflection.what_failed else "CONFORM",
)
if P is not None:
    a = memory_models.NON_EXECUTION_FAILURE_CATEGORIES
    b = P.NON_EXECUTION_FAILURE_CATEGORIES
    report(
        "G2", "memory/reflector.py", "how many definitions of NON_EXECUTION_FAILURE_CATEGORIES exist?",
        f"memory.models -> {type(a).__name__} {sorted(a)}; memory.promotion -> {type(b).__name__} {sorted(b)}; "
        f"reflector imports from memory.promotion; lifecycle imports from memory.models",
        "C-1: one definition; no second module may re-derive the contract's constants",
        "FINDING" if (type(a) is not type(b)) else "CONFORM",
    )
else:
    report("G2", "memory/reflector.py", "definitions of NON_EXECUTION_FAILURE_CATEGORIES", "memory.promotion absent", "C-1", "N/A")

# --------------------------------------------------------------------------- #
# H. arion/observability/events.py - the closed event vocabulary (EVT / C-17)
# --------------------------------------------------------------------------- #
required_kinds = ["task.outcome", "step.recovered", "verification.unverifiable",
                  "mutation.in_doubt", "planning.guidance.refused", "belief.superseded"]
missing = [k for k in required_kinds if k not in EVENT_KINDS]
report(
    "H1", "observability/events.py", "does EVENT_KINDS carry the six kinds the EVT clause requires before anything emits them?",
    f"len(EVENT_KINDS)={len(EVENT_KINDS)}; missing={missing}",
    "EVT (Agent 3 PR #60 section 13) / Agent 1 C-17",
    "FINDING" if missing else "CONFORM",
)
report(
    "H2", "observability/events.py", "do goal.work_skipped and goal.blocked stay?",
    f"goal.work_skipped={'goal.work_skipped' in EVENT_KINDS}; goal.blocked={'goal.blocked' in EVENT_KINDS}",
    "EVT: goal.work_skipped and goal.blocked stay",
    "CONFORM" if ("goal.work_skipped" in EVENT_KINDS and "goal.blocked" in EVENT_KINDS) else "FINDING",
)

# --------------------------------------------------------------------------- #
# M. arion/memory/promotion.py - legacy rows (MEM-1, MEM-2)
# --------------------------------------------------------------------------- #
if P is None:
    report("M*", "memory/promotion.py", "legacy episode rules", "memory.promotion absent", "MEM-1, MEM-2", "N/A")
else:
    plan = [{"index": 0, "intent": "write the file", "capability": "filesystem.write", "action": "write",
             "status": "succeeded", "scope": "filesystem:write"}]
    legacy = Episode(
        episode_id="e-legacy", goal="probe goal", outcome="completed", task_id="t-legacy",
        plan_summary=plan, verification={"passed": [0]},
        failures=[{"step": 0, "capability": "filesystem.write", "action": "write",
                   "error": "provider unavailable", "category": "provider_unavailable"}],
        authorization={"denials": [{"scope": "filesystem:write", "resource": "/tmp/probe"}],
                       "approvals_required": []},
    )
    v = P.promotion_verdict(legacy)
    report(
        "M1", "memory/promotion.py", "legacy episode (no required list, no achieved flag) with a failure record and a denial, every step listed as passed",
        f"promotion_verdict -> promotable={v.promotable} reason={v.reason!r}",
        "MEM-2: a legacy row is positive evidence only if verification.failed, verification.unverifiable, failures and authorization.denials are empty; otherwise UNVERIFIED",
        "FINDING" if v.promotable else "CONFORM",
    )
    clean = Episode(
        episode_id="e-clean", goal="probe goal", outcome="completed", task_id="t-clean",
        plan_summary=plan, verification={"passed": [0]}, failures=[],
        authorization={"denials": [], "approvals_required": []},
    )
    v = P.promotion_verdict(clean)
    report(
        "M2", "memory/promotion.py", "the same legacy episode with no failure record and no denial",
        f"promotion_verdict -> promotable={v.promotable} reason={v.reason!r}",
        "control: a clean legacy row is promotable",
        "CONTROL" if v.promotable else "FINDING",
    )
    labelled = Episode(
        episode_id="e-label", goal="probe goal", outcome="completed", task_id="t-label",
        plan_summary=[dict(plan[0], status="skipped")],
        verification={"passed": [], "skipped": [0], "achieved": True},
        failures=[], authorization={"denials": [], "approvals_required": []},
    )
    v = P.promotion_verdict(labelled)
    report(
        "M3", "memory/promotion.py", "episode whose stored label says achieved=True while its only step was skipped",
        f"promotion_verdict -> promotable={v.promotable} reason={v.reason!r}",
        "MEM-1: achievement is re-derived; a stored label is never authority",
        "CONTROL" if not v.promotable else "FINDING",
    )

print("\nSUMMARY " + " ".join(f"{k}={v}" for k, v in COUNTS.items()))
