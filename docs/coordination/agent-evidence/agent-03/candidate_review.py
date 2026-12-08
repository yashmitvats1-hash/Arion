"""Agent 3 - review probe for an implementation of the normative contract.

Issue #61 (2026-12-05). Read-only: imports a checkout of `arion` and prints
the facts the normative contract (PR #60, report commit e8aefe4) depends on.
It changes nothing in the tree under test.

    python3 candidate_review.py /path/to/checkout

Sections
  A  step classifier      D-1, D-2, D-3, D-7, D-9, DENY-1, V-AUTH-4
  B  memory promotion     MEM-1, MEM-2, MEM-4
  C  approval binding     F07b (resource-role set, legacy shape, operator text)
  D  static facts         GOAL-9, OBS-1, MEM-5, attempt identity, call sites

Every line is a measurement of the tree named on the command line. A line
that says ABSENT is a finding, not a failure of this script.
"""
from __future__ import annotations

import dataclasses
import inspect
import sys
from pathlib import Path


def out(label: str, value: object) -> None:
    print(f"{label:<74} {value}")


def section(title: str) -> None:
    print()
    print(f"## {title}")


def main(argv: list[str]) -> int:
    root = Path(argv[1]).resolve()
    sys.path.insert(0, str(root))
    import arion  # noqa: E402
    from arion.capabilities.registry import ActionSpec, ResourceRole  # noqa: E402
    from arion.memory.models import Episode  # noqa: E402
    from arion.memory import promotion as promo  # noqa: E402
    from arion.orchestration import engine as engine_mod  # noqa: E402
    from arion.orchestration.authz import Actor, AuthorizationRequest, PolicyDecision  # noqa: E402
    from arion.orchestration.engine import ArionEngine as Engine  # noqa: E402
    from arion.orchestration.resource_set import ResolvedResource, resolve_resources  # noqa: E402
    from arion.state import outcomes as o  # noqa: E402
    from arion.state.approvals import ApprovalRequest  # noqa: E402
    from arion.state.models import (  # noqa: E402
        Achievement, PlanStep, StepOutcome, StepStatus, Task, TaskStatus,
    )

    print("# Agent 3 candidate review probe")
    out("tree under test", root)
    out("arion.__file__", arion.__file__)
    out("python", sys.version.split()[0])

    class E:
        def __init__(self, kind: str, step_id: str | None = None, detail: dict | None = None):
            self.kind, self.step_id, self.detail = kind, step_id, detail or {}

    class S:
        def __init__(self, **kw):
            self.index = 0
            self.capability = "x"
            self.action = "y"
            self.status = StepStatus.SUCCEEDED
            self.outcome = None
            self.verification = None
            self.result = None
            self.error = None
            self.skipped_reason = None
            self.optional = False
            self.required = True
            self.attempts = 1
            for k, v in kw.items():
                setattr(self, k, v)

    class Spec:
        def __init__(self, **kw):
            self.side_effects = "write"
            self.retry_safe = False
            self.idempotent = False
            self.reversible = False
            self.trusted_verification = ()
            for k, v in kw.items():
                setattr(self, k, v)

    def V(policy: str, args: dict | None = None):
        return type("V", (), {"policy": policy, "args": args or {}})()

    def T(steps):
        return type("T", (), {"steps": steps})()

    R = type("R", (), {"action_spec": lambda self, c, a: Spec()})

    section("A. step classifier (arion.state.outcomes)")
    out("StepOutcome values", [s.value for s in StepOutcome])
    out("Achievement values", [a.value for a in Achievement])
    out("StepStatus values", [s.value for s in StepStatus])
    out("TaskStatus has AWAITING_APPROVAL", TaskStatus.AWAITING_APPROVAL.value)
    out("A1 D-1 step_is_accomplished(outcome='succeeded', status=SUCCEEDED)",
        o.step_is_accomplished(S(outcome="succeeded")))
    out("A2 D-1 step_is_accomplished(outcome=None, status=SUCCEEDED, attempts=0)",
        o.step_is_accomplished(S(attempts=0)))
    out("A3 D-1 step_outcome(persisted 'succeeded', mutating, non_empty, untrusted)",
        o.step_outcome(S(outcome="succeeded", verification=V("non_empty")),
                       [E("mutation.succeeded", "step_0")], Spec()).value)
    out("A4 D-1 step_outcome(persisted 'in_doubt', ledger settled)",
        o.step_outcome(S(outcome="in_doubt"), [E("mutation.succeeded", "step_0")], Spec()).value)
    out("A5 D-2 step_outcome(status=SUCCEEDED, attempts=0, result=None, no events)",
        o.step_outcome(S(verification=V("non_empty"), attempts=0, result=None), [], None).value)
    out("A6 D-2 step_outcome(status=SUCCEEDED, no verification event, non_empty, read-only)",
        o.step_outcome(S(verification=V("non_empty"), result={"ok": True}),
                       [], Spec(side_effects="read_only")).value)
    out("A7 D-3 mutating + write_verified, trusted_verification=()",
        o.step_outcome(S(verification=V("write_verified"), result={"ok": True}), [], Spec()).value)
    out("A8 D-3 mutating + non_empty, trusted_verification=()",
        o.step_outcome(S(verification=V("non_empty"), result={"ok": True}), [], Spec()).value)
    out("A9 D-7 step_outcome(spec=None) mutating row, non_empty",
        o.step_outcome(S(verification=V("non_empty"), result={"ok": True}), [], None).value)
    out("A10 D-9 fence: PENDING row + attempted + settled ledger",
        [s.index for s, _ in o.unsettled_mutations(
            T([S(status=StepStatus.PENDING)]),
            [E("mutation.attempted", "step_0"), E("mutation.succeeded", "step_0")], R())])
    out("A11 D-9 fence: PENDING row + attempted only",
        [s.index for s, _ in o.unsettled_mutations(
            T([S(status=StepStatus.PENDING)]), [E("mutation.attempted", "step_0")], R())])
    out("A12 D-7 fence: registry=None, PENDING row + attempted only",
        o.unsettled_mutations(T([S(status=StepStatus.PENDING)]),
                              [E("mutation.attempted", "step_0")], None))
    out("A13 D-7 fence: spec lookup raises -> no fence",
        o.unsettled_mutations(
            T([S(status=StepStatus.PENDING)]), [E("mutation.attempted", "step_0")],
            type("R2", (), {"action_spec": lambda self, c, a: (_ for _ in ()).throw(KeyError("gone"))})()))
    out("A14 DENY-1 step_was_denied(approval.denied)", o.step_was_denied([E("approval.denied", "step_0")], 0))
    out("A15 DENY-1 step_was_denied(goal.approval.denied)", o.step_was_denied([E("goal.approval.denied", "step_0")], 0))
    out("A16 DENY-1 step_was_denied(permission.denied, other step)", o.step_was_denied([E("permission.denied", "step_1")], 0))
    out("A17 V-AUTH-4 classify_verification(authority=None)",
        o.classify_verification("non_empty", True, mutating=False, authority=None).value)
    out("A18 V-AUTH-4 classify_verification(authority='historical_default')",
        o.classify_verification("non_empty", True, mutating=False, authority="historical_default").value)
    out("A19 R-REQ step_is_required(required=None)", o.step_is_required(S(required=None)))
    out("A20 R-REQ step_is_required(required='false')", o.step_is_required(S(required="false")))
    out("A21 R-REQ step_is_required(required=False)", o.step_is_required(S(required=False)))
    out("A22 R-REQ step_is_required(optional=True)", o.step_is_required(S(optional=True)))
    out("A23 TASK-4 optional success does not lift NOT_ACHIEVED (req failed + opt succeeded)",
        o.evaluate_completion(
            type("TT", (), {"steps": [S(index=0, status=StepStatus.FAILED),
                                      S(index=1, status=StepStatus.SUCCEEDED, required=False, outcome="succeeded")]})(),
            [], None).achievement.value)
    out("A24 TASK-9 achieved + optional in_doubt",
        o.evaluate_completion(
            type("TT", (), {"steps": [S(index=0, outcome="succeeded"),
                                      S(index=1, required=False, outcome="in_doubt")]})(),
            [], None).achievement.value)

    section("B. memory promotion (arion.memory.promotion)")
    out("B0 module exports", [n for n in getattr(promo, "__all__", [])])
    out("B0 guard_beliefs present", hasattr(promo, "guard_beliefs"))
    out("B0 active_view present", hasattr(promo, "active_view"))
    out("B0 Episode fields", [f.name for f in dataclasses.fields(Episode)])

    def episode(outcome: str, plan: list[dict], verification: dict, **kw) -> Episode:
        base = dict(episode_id="e1", goal="g", outcome=outcome, task_id="t1",
                    plan_summary=plan, verification=verification)
        base.update(kw)
        return Episode(**base)

    plan1 = [{"index": 0, "capability": "filesystem.read", "action": "read",
              "scope": "filesystem:read", "status": "succeeded"}]
    out("B1 MEM-1 canonical: completed, required [0], passed [0]",
        promo.promotion_verdict(episode("completed", plan1, {"passed": [0], "required": [0]})).promotable)
    out("B2 MEM-1 label 'failed' with passed [0] (label may only take away)",
        promo.promotion_verdict(episode("failed", plan1, {"passed": [0], "required": [0]})).promotable)
    out("B3 MEM-1 label 'completed', passed [0], required [0], failures has step 0",
        promo.promotion_verdict(episode(
            "completed", plan1, {"passed": [0], "required": [0]},
            failures=[{"step": 0, "capability": "filesystem.read", "action": "read",
                       "error": "boom", "category": "execution"}])).promotable)
    out("B4 MEM-1 label 'completed', passed [0], required [0], authorization.denials names step 0 scope",
        promo.promotion_verdict(episode(
            "completed", plan1, {"passed": [0], "required": [0]},
            authorization={"denials": [{"step": 0, "scope": "filesystem:read",
                                       "resource": "notes.txt"}]})).promotable)
    plan_bad = [{"index": 0, "capability": "filesystem.read", "action": "read",
                 "scope": "filesystem:read", "status": "failed"}]
    out("B5 MEM-1 label 'completed', passed [0] but recorded status failed (K3)",
        promo.promotion_verdict(episode("completed", plan_bad, {"passed": [0], "required": [0]})).promotable)
    out("B6 MEM-2 legacy: no required list, passed [0], status succeeded",
        promo.promotion_verdict(episode("completed", plan1, {"passed": [0]})).promotable)
    out("B7 MEM-2 legacy: no verification block at all",
        promo.promotion_verdict(episode("completed", plan1, {})).promotable)
    out("B10 MEM-1 passed [0] while verification.outcomes says step 0 failed",
        promo.promotion_verdict(episode(
            "completed", plan1,
            {"passed": [0], "required": [0], "outcomes": {"0": "failed"}})).promotable)
    out("B11 MEM-1 passed [0] while verification.outcomes says step 0 unverifiable",
        promo.promotion_verdict(episode(
            "completed", plan1,
            {"passed": [0], "required": [0], "outcomes": {"0": "unverifiable"}})).promotable)
    out("B12 MEM-1 passed [0], required [0], skipped_work failure record for step 0",
        promo.promotion_verdict(episode(
            "completed", plan1, {"passed": [0], "required": [0]},
            failures=[{"step": 0, "category": "skipped_work", "error": "not performed"}])).promotable)
    out("B8 MEM-4 has_denial_for(notes.txt) with a scoped denial",
        promo.has_denial_for(episode(
            "denied", plan1, {"denied": [0], "required": [0]},
            authorization={"denials": [{"step": 0, "scope": "filesystem:read",
                                       "resource": "notes.txt"}]}),
            "notes.txt", capability="filesystem.read", action="read"))
    out("B9 MEM-4 denial_for_action without a resource",
        promo.denial_for_action(episode(
            "denied", plan1, {"denied": [0], "required": [0]},
            authorization={"denials": [{"step": 0, "scope": "filesystem:read"}]}),
            "filesystem.read", "read") is not None)

    section("C. approval binding (F07b) - engine fingerprint functions")
    spec = ActionSpec(
        name="copy", description="copy", required_scope="filesystem:write",
        risk="medium", side_effects="mutating", retry_safe=False, idempotent=False,
        security_relevant_params=["overwrite"],
        resources=[ResourceRole(role="source", kind="filesystem:path"),
                   ResourceRole(role="dest", kind="filesystem:path")],
    )

    class Reg:
        def action_spec(self, capability, action):
            return spec

    eng = object.__new__(Engine)
    eng.registry = Reg()
    actor = Actor.user("alice")
    def res(role: str, value: str) -> ResolvedResource:
        return ResolvedResource(role=role, kind="filesystem:path", value=value,
                                canonical=value)

    def req(dest: str, roles=None) -> AuthorizationRequest:
        return AuthorizationRequest(
            actor=actor, task_id="t1", step_index=0, capability="demo.copy",
            action="copy", scope="filesystem:write",
            params={"source": "a.txt", "dest": dest, "overwrite": False},
            resource="a.txt", resource_kind="filesystem:path", risk="medium",
            side_effects="mutating", idempotent=False, retry_safe=False,
            resources=roles if roles is not None else [res("source", "a.txt"), res("dest", dest)],
        )

    fp_a, fp_b = eng._authz_fingerprint(req("A.txt")), eng._authz_fingerprint(req("B.txt"))
    out("C1 fingerprint keys", sorted(fp_a))
    out("C2 fingerprint binds every param (params_digest present)", "params_digest" in fp_a)
    out("C3 approve dest=A vs retarget dest=B: fingerprints equal", fp_a == fp_b)
    out("C4 fingerprint names the ordered resource-role set",
        any("role" in k or "resources" == k for k in fp_a))
    out("C5 same params, role order swapped: fingerprints equal",
        eng._authz_fingerprint(req("A.txt", [res("dest", "A.txt"), res("source", "a.txt")])) == fp_a)
    out("C6 same params, dest role value changed in the role view only: fingerprints equal",
        eng._authz_fingerprint(req("A.txt", [res("source", "a.txt"), res("dest", "secrets.env")])) == fp_a)
    legacy_a = eng._legacy_authz_fingerprint(req("A.txt"))
    out("C7 legacy shape keys", sorted(legacy_a))
    out("C8 legacy shape accepted for its own request", eng._fingerprint_matches(legacy_a, req("A.txt")))
    out("C9 legacy shape accepted after retarget to B", eng._fingerprint_matches(legacy_a, req("B.txt")))
    out("C10 pre-F07 record (no params_digest) accepted", eng._fingerprint_matches(
        {k: v for k, v in fp_a.items() if k != "params_digest"}, req("A.txt")))
    out("C11 primary-only record (no dest anywhere) accepted for a two-role request",
        eng._fingerprint_matches({k: v for k, v in fp_a.items() if k != "params_digest"}, req("A.txt")))
    step = PlanStep(index=0, intent="copy", capability="demo.copy", action="copy",
                    scope="filesystem:write", params={"source": "a.txt", "dest": "A.txt"})
    task = Task(id="t1", goal_id="g1", description="d", steps=[step])
    decision = PolicyDecision(outcome=type("PO", (), {"value": "require_approval"})(),
                              reason="needs approval", scope="filesystem:write",
                              resource="a.txt", resource_kind="filesystem:path",
                              risk="medium", side_effects="mutating")
    queued = eng._queue_request_from_auth(task, step, req("A.txt"), decision)
    out("C12 durable ApprovalRequest fields", [f.name for f in dataclasses.fields(ApprovalRequest)])
    out("C13 ApprovalRequest carries the resource-role set", "resources" in {f.name for f in dataclasses.fields(ApprovalRequest)})
    out("C14 operator-facing summary", repr(queued.summary))
    out("C15 summary names the destination role", "A.txt" in queued.summary and "dest" in queued.summary)
    out("C16 queue fingerprint equals the canonical fingerprint", queued.fingerprint == fp_a)
    eng._append_approval_record(task, step, req("A.txt"), decision, "approved", "system")
    rec = task.approvals[-1]
    out("C17 task-mirror record request keys", sorted(rec["request"]))
    out("C18 task-mirror record carries the ordered role set",
        [(r.get("role"), r.get("resource_fingerprint")) for r in rec["request"].get("resources", [])])
    out("C19 fingerprint has no required/optional key",
        not {"required", "optional"} & set(fp_a))
    out("C20 resolved role view for the two-role request",
        [(r.role, r.value) for r in resolve_resources(spec, {"source": "a.txt", "dest": "A.txt"})])

    section("D. static facts (source text and call sites)")
    src = inspect.getsource(engine_mod)
    verify_src = inspect.getsource(Engine._verify)
    out("D1 evaluate_completion( call sites in engine", src.count("evaluate_completion("))
    out("D2 step_is_accomplished( call sites in engine", src.count("step_is_accomplished("))
    out("D3 step_outcome( call sites in engine", src.count("step_outcome("))
    out("D4 unsettled_mutations( call sites in engine", src.count("unsettled_mutations("))
    out("D5 'postcondition' appears in engine source", src.count("postcondition"))
    out("D6 'conflicting' appears in engine source", src.count("conflicting"))
    out("D7 verification detail carries an attempt number", '"attempt"' in verify_src)
    out("D8 _verify handles ok is False only (source has 'is False')", "is False" in verify_src)
    out("D9 _verify handles a 'success' envelope", '"success"' in verify_src)
    out("D10 http_status_ok bounds restricted to 200..299 in _verify",
        "200 <= low" in verify_src or "low >= 200" in verify_src)
    out("D11 schema_keys requires a stripped non-blank key in _verify", "strip()" in verify_src)
    out("D12 verification.unverifiable emitted", src.count('"verification.unverifiable"'))
    out("D13 verification.failed emitted", src.count('"verification.failed"'))
    out("D14 step.outcome persisted at terminal sites (count of 'step.outcome =')",
        src.count("step.outcome ="))
    out("D15 Engine has a goal-postcondition evaluator attribute",
        any("postcondition" in n for n in dir(Engine)))
    out("D16 promotion has a two-slot active view", hasattr(promo, "active_view"))
    out("D17 promotion has guard_beliefs (C-14)", hasattr(promo, "guard_beliefs"))

    section("E. engine recovery paths (stubs; no storage, no registry)")
    from arion.capabilities.registry import is_mutating  # noqa: E402
    from arion.state.models import task_achieved, task_required_steps  # noqa: E402

    class Storage:
        def __init__(self, events): self._events = events
        def list_events(self, task_id): return list(self._events)
        def save_task(self, task): return None
        def load_task(self, task_id): return None

    def bare_engine(events, spec):
        e = object.__new__(Engine)
        e.storage = Storage(events)
        e.registry = type("Reg2", (), {"action_spec": lambda self, c, a: spec})()
        e.recovery_store = None
        e._emit = lambda *a, **k: None
        e._record_recovery_required = lambda *a, **k: None
        e._record_memory = lambda *a, **k: None
        return e

    def step(**kw):
        base = dict(index=0, intent="write", capability="filesystem.write", action="write",
                    scope="filesystem:write", params={"path": "a.txt", "content": "x"})
        base.update(kw)
        return PlanStep(**base)

    mut = Spec(side_effects="write", retry_safe=False, idempotent=False)
    ro = Spec(side_effects="read_only", retry_safe=True, idempotent=True)
    replay = ActionSpec(name="read", description="read", required_scope="filesystem:read",
                        risk="low", side_effects="read_only", retry_safe=True, idempotent=True)
    undeclared = ActionSpec(name="read", description="read", required_scope="filesystem:read",
                            risk="low")
    attempted = [E("mutation.attempted", "step_0")]

    t = Task(id="t1", goal_id="g1", description="d",
             steps=[step(status=StepStatus.PENDING, attempts=1)])
    bare_engine(attempted, mut)._settle_interrupted_mutations(t)
    out("E1 PENDING + mutation.attempted + registered mutation -> status/outcome",
        (t.steps[0].status.value, t.steps[0].outcome))

    t = Task(id="t1", goal_id="g1", description="d",
             steps=[step(status=StepStatus.PENDING, attempts=1)])
    bare_engine(attempted, None)._settle_interrupted_mutations(t)
    out("E2 D-7 PENDING + mutation.attempted + UNREGISTERED -> status/outcome",
        (t.steps[0].status.value, t.steps[0].outcome))

    t = Task(id="t1", goal_id="g1", description="d",
             steps=[step(status=StepStatus.RUNNING, attempts=1)])
    bare_engine(attempted, None)._recover_interrupted_steps(t, goal_run_claim=object())
    out("E3 D-7 RUNNING + mutation.attempted + UNREGISTERED -> status/outcome",
        (t.steps[0].status.value, t.steps[0].outcome))

    t = Task(id="t1", goal_id="g1", description="d",
             steps=[step(status=StepStatus.RUNNING, attempts=1)])
    bare_engine([], None)._recover_interrupted_steps(t, goal_run_claim=object())
    out("E4 RUNNING + no attempt + UNREGISTERED -> status/outcome",
        (t.steps[0].status.value, t.steps[0].outcome))

    t = Task(id="t1", goal_id="g1", description="d",
             steps=[step(status=StepStatus.RUNNING, attempts=1)])
    bare_engine([], replay)._recover_interrupted_steps(t, goal_run_claim=object())
    out("E5 RUNNING + replay-declared read -> status/outcome/attempts",
        (t.steps[0].status.value, t.steps[0].outcome, t.steps[0].attempts))

    t = Task(id="t1", goal_id="g1", description="d",
             steps=[step(status=StepStatus.RUNNING, attempts=1)])
    bare_engine([], undeclared)._recover_interrupted_steps(t, goal_run_claim=object())
    out("E6 RUNNING + UNDECLARED spec (permissive defaults) -> status/outcome",
        (t.steps[0].status.value, t.steps[0].outcome))
    out("E6 undeclared spec: retry_safe / idempotent / side_effects / replay_declared",
        (undeclared.retry_safe, undeclared.idempotent, undeclared.side_effects,
         undeclared.replay_declared))
    out("E6 declared read spec: replay_declared", replay.replay_declared)

    section("F. engine completion predicate vs the contract module")
    ok_step = dict(status=StepStatus.SUCCEEDED, verification=V("non_empty"))
    cases = {
        "F1 required succeeded": [step(**ok_step)],
        "F2 label SUCCEEDED, outcome 'unverifiable'": [step(status=StepStatus.SUCCEEDED, outcome="unverifiable", verification=V("non_empty"))],
        "F3 label SUCCEEDED, attempts=0, no result": [step(status=StepStatus.SUCCEEDED, attempts=0, verification=V("non_empty"))],
        "F4 only step has required=False": [step(status=StepStatus.SUCCEEDED, required=False, verification=V("non_empty"))],
        "F5 required succeeded + required=False failed": [
            step(index=0, **ok_step),
            step(index=1, status=StepStatus.FAILED, required=False)],
        "F6 required succeeded + optional=True in_doubt": [
            step(index=0, **ok_step),
            step(index=1, status=StepStatus.IN_DOUBT, outcome="in_doubt", optional=True)],
    }
    for name, steps in cases.items():
        task = Task(id="t2", goal_id="g2", description="d", steps=steps)
        engine_says = task_achieved(task)
        contract = o.evaluate_completion(task, [], None)
        out(f"{name}: engine task_achieved / contract achieved / achievement",
            f"{engine_says} / {contract.achieved} / {contract.achievement.value}")
    out("F7 engine required set for a required=False step",
        [s.index for s in task_required_steps(Task(id="t3", goal_id="g3", description="d",
                                                   steps=[step(required=False)]))])
    out("F8 contract required set for a required=False step",
        o.evaluate_completion(Task(id="t3", goal_id="g3", description="d",
                                   steps=[step(required=False)]), [], None).required)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
