"""Fresh-04 — goal/task/episode/event consistency matrix (uniquely owned, test-only).

Black-box probes of the Arion engine driven through public APIs only
(`build_engine`, `execute_goal`, `run_task`, `run_goal`, storage/memory reads).
No production code is imported except public package surfaces; nothing outside
this file's own fixtures is modified.

Case registry: README.md in this directory. Every case records structured
observations and verdicts to $F04_MATRIX_OUT (JSON) for the report table.

Baseline execution is labelled via $F04_REF_LABEL (e.g. baseline-main-77dad38).
Source attestation: $F04_EXPECTED_ROOT — when set, the test session fails
closed unless ``arion.__file__`` resolves inside that tree.

Verdict vocabulary per Issue #77 §6: PASS / FAIL / INCONCLUSIVE / NOT RUN
(surface absent) — a skipped test is reported as NOT RUN, never as a pass.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

from arion.bootstrap import build_engine
from arion.state.models import PlanStep, StepStatus, TaskStatus, VerificationPolicy
from arion.orchestration.authz import (
    PendingApprovalHandler,
    RelativePathBoundary,
    ResourcePolicy,
)

FS = "filesystem:path"
RESULTS: list[dict] = []


# ---------------------------------------------------------------- attestation
def test_f04_00_source_attestation():
    """Fail closed if the session runs against a different tree than pinned."""
    import arion

    root = os.environ.get("F04_EXPECTED_ROOT")
    resolved = str(Path(arion.__file__).resolve())
    RESULTS.append({"case": "F04-00", "arion_file": resolved})
    if root and not resolved.startswith(str(Path(root).resolve())):
        pytest.fail(f"foreign tree: arion at {resolved}, expected under {root}")


# --------------------------------------------------------------------- helpers
class SurfaceAbsent(Exception):
    """This tree cannot express the required/optional declaration surface."""


class MultiPlanner:
    def __init__(self, steps):
        self._steps = steps

    def plan(self, goal_description, task_id, registry, context=None):
        out = []
        for i, s in enumerate(self._steps):
            kw = dict(
                index=i,
                intent=f"step {i}: {s['action']}",
                capability=s["capability"],
                action=s["action"],
                scope=s["scope"],
                params=s["params"],
                verification=s.get("verification", VerificationPolicy("non_empty")),
            )
            for extra in ("status", "skipped_reason"):
                if extra in s:
                    kw[extra] = s[extra]
            decl = s.get("decl") or {}
            try:
                step = PlanStep(**kw, **decl)
            except TypeError as exc:
                if decl:
                    raise SurfaceAbsent(
                        f"PlanStep rejected declaration {decl}: {exc}"
                    ) from exc
                raise
            out.append(step)
        return out

    def required_capabilities(self, goal_description):
        return {s["capability"] for s in self._steps}


READ_OK = dict(
    capability="filesystem.read",
    action="read",
    scope="filesystem:read",
    params={"path": "notes.txt"},
    verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
)
READ_OK_B = dict(READ_OK, params={"path": "README.md"})
READ_MISS = dict(READ_OK, params={"path": "missing.txt"})
READ_VERIFYFAIL = dict(
    READ_OK, verification=VerificationPolicy("schema_keys", {"keys": ["__nope__"]})
)
READ_EXISTS_MISS = dict(
    READ_MISS, verification=VerificationPolicy("exists", {})
)
READ_SKIP = dict(
    READ_MISS, status=StepStatus.SKIPPED, skipped_reason="fresh-04 guidance skip"
)
WRITE = dict(
    capability="filesystem.write",
    action="write",
    scope="filesystem:write",
    params={"path": "out.txt", "content": "fresh04"},
    verification=VerificationPolicy("write_verified"),
)

READONLY_POLICY = ResourcePolicy(
    allowed_scopes={"filesystem:read"},
    risk_deny=set(),
    risk_approve=set(),
    boundaries={FS: RelativePathBoundary()},
)
APPROVE_HIGH_POLICY = ResourcePolicy(
    allowed_scopes={"filesystem:read", "filesystem:write"},
    risk_deny=set(),
    risk_approve={"high"},
    boundaries={FS: RelativePathBoundary()},
)


def _engine(tmp_path, steps, policy=None, handler=None):
    sandbox = tmp_path / "sb"
    sandbox.mkdir(exist_ok=True)
    (sandbox / "notes.txt").write_text("hello\n", encoding="utf-8")
    (sandbox / "README.md").write_text("# repo\n", encoding="utf-8")
    return build_engine(
        db_path=tmp_path / "arion.db",
        sandbox_root=sandbox,
        policy=policy
        or ResourcePolicy(
            allowed_scopes={"filesystem:read", "filesystem:write"},
            risk_deny=set(),
            risk_approve=set(),
            boundaries={FS: RelativePathBoundary()},
        ),
        planner=MultiPlanner(steps),
        approval_handler=handler,
    ), sandbox


def _close(engine):
    try:
        engine.shutdown()
    except Exception:
        engine.storage.close()


def _observe(engine, task):
    events = engine.storage.list_events(task_id=task.id)
    episode = engine.memory.get_episode_by_task(task.id) if engine.memory else None
    return {
        "task_status": task.status.value,
        "task_error": task.error,
        "steps": [
            {
                "index": s.index,
                "status": s.status.value,
                "attempts": s.attempts,
                "error": s.error,
                "skipped_reason": s.skipped_reason,
            }
            for s in task.steps
        ],
        "events": [e.kind for e in events],
        "denial_step_ids": [
            e.step_id for e in events if e.kind == "permission.denied"
        ],
        "approval_requested_count": sum(
            1 for e in events if e.kind == "approval.requested"
        ),
        "episode": None
        if episode is None
        else {
            "outcome": episode.outcome,
            "plan_summary_statuses": [p.get("status") for p in episode.plan_summary],
            "plan_summary_optional": [p.get("optional") for p in episode.plan_summary],
            "verification_passed": list(episode.verification.get("passed", [])),
            "verification_failed": list(episode.verification.get("failed", [])),
            "verification_required": list(episode.verification.get("required", [])),
            "verification_optional": list(episode.verification.get("optional", [])),
            "verification_achieved": episode.verification.get("achieved"),
            "failures": [f.get("step") for f in episode.failures],
            "authz_denials": episode.authorization.get("denials", [])
            if isinstance(episode.authorization, dict)
            else [],
            "has_required_optional_lists": any(
                k in episode.to_dict() for k in ("required", "required_steps", "optional")
            ),
        },
    }


def _record(case_id, mode, obs, checks, verdict, note=""):
    RESULTS.append(
        {
            "case": case_id,
            "mode": mode,
            "observations": obs,
            "checks": checks,
            "verdict": verdict,
            "note": note,
        }
    )


def _check_invariants(obs, required_indices=(0, 1)):
    """I-series: internal consistency only. Returns list of (name, ok, detail).

    required_indices=None disables I1 (cases where the required set itself is
    under review: all-optional plans, conflicting declarations)."""
    out = []
    completed = obs["task_status"] == "completed"
    step_status = {s["index"]: s["status"] for s in obs["steps"]}
    if required_indices is not None:
        req_failed = [
            i
            for i in required_indices
            if step_status.get(i) != "succeeded"
        ]
        out.append(
            (
                "I1-task-completed-iff-required-succeeded",
                completed == (not req_failed),
                f"task={obs['task_status']} required_not_succeeded={req_failed}",
            )
        )
    terminal_ev = "task.completed" in obs["events"] or "task.failed" in obs["events"]
    awaiting = obs["task_status"] == "awaiting_approval"
    out.append(
        (
            "I2-terminal-event-agrees",
            (terminal_ev and not awaiting) or (awaiting and not terminal_ev),
            f"events={obs['events']}",
        )
    )
    ep = obs["episode"]
    if awaiting:
        out.append(("I3-episode-absent-nonterminal", ep is None, f"episode={ep}"))
    else:
        expect = {"completed": "completed", "failed": "failed"}.get(obs["task_status"])
        got = ep["outcome"] if ep else None
        # denial provenance may map failed->denied; accept either for failed tasks
        ok = got == expect or (
            obs["task_status"] == "failed"
            and got == "denied"
            and obs["denial_step_ids"]
        )
        out.append(("I3-episode-agrees-task", ok, f"task={obs['task_status']} episode={got}"))
        if ep is not None:
            out.append(
                (
                    "I4-episode-steps-agree",
                    ep["plan_summary_statuses"]
                    == [s["status"] for s in obs["steps"]],
                    f"episode={ep['plan_summary_statuses']} task={step_status}",
                )
            )
            promoted = set(ep["verification_passed"])
            really_ok = {
                s["index"] for s in obs["steps"] if s["status"] == "succeeded"
            }
            out.append(
                (
                    "I5-no-unexecuted-promoted",
                    promoted <= really_ok,
                    f"verification.passed={sorted(promoted)} succeeded={sorted(really_ok)}",
                )
            )
    return out


# ------------------------------------------------------- Axis A: declarations
def _flag_surface_present():
    """True when this tree can express required/optional at all."""
    try:
        PlanStep(
            index=0, intent="x", capability="filesystem.read", action="read",
            scope="filesystem:read", params={}, required=True,
        )
        import arion.state.outcomes  # noqa: F401
        return True
    except (TypeError, ImportError):
        return False


DECL_CASES = [
    # (case_id, declaration, expect, expected effective REQUIRED per contract)
    ("D1-required-true", {"required": True}, "required", True),
    ("D2-required-false", {"required": False}, "optional", False),
    ("D3-optional-true", {"optional": True}, "optional", False),
    ("D4-both-agree-optional", {"required": False, "optional": True}, "optional", False),
    ("D5-conflict", {"required": True, "optional": True}, "review", None),
    ("D7-required-str", {"required": "true"}, "reject", None),
    ("D8-required-int", {"required": 1}, "reject", None),
    ("D9-optional-str", {"optional": "false"}, "reject", None),
    ("D10-optional-int", {"optional": 1}, "reject", None),
]


@pytest.mark.parametrize("case_id,decl,expect,expect_required", DECL_CASES,
                         ids=[c[0] for c in DECL_CASES])
def test_f04_decl_surface(case_id, decl, expect, expect_required):
    """Construction-boundary probe: which declarations does this tree accept?

    E4 (coordinator directive 2026-12-05: 'strictly reject non-boolean values')
    is probed at THREE boundaries: PlanStep constructor, PlanStep.from_dict
    (persistence), and step_is_required (predicate). Silent bool()-coercion at
    any boundary — especially a semantic inversion such as optional='false'
    being read as optional=True — fails the case; the per-boundary behavior is
    recorded as evidence either way."""
    if not _flag_surface_present():
        _record(case_id, "decl", {}, [], "NOT RUN", "declaration surface absent on this tree")
        pytest.skip("required/optional declaration surface absent on this tree")
    boundary = {}
    try:
        step = PlanStep(
            index=0, intent="x", capability="filesystem.read", action="read",
            scope="filesystem:read", params={},
            verification=VerificationPolicy("non_empty"), **decl,
        )
        boundary["constructor"] = "accepted"
    except TypeError as exc:
        boundary["constructor"] = f"rejected: {exc}"
        if expect == "reject":
            _record(case_id, "decl", boundary, [], "PASS",
                    "constructor rejects malformed declaration (strict)")
            return
        pytest.fail(f"{case_id}: valid declaration {decl} rejected: {exc}")
    from arion.state.outcomes import step_is_required
    obs = {
        "required_attr": getattr(step, "required", "<absent>"),
        "optional_attr": getattr(step, "optional", "<absent>"),
    }
    obs["step_is_required"] = step_is_required(step)
    try:
        PlanStep.from_dict(dict(
            PlanStep(index=0, intent="x", capability="filesystem.read", action="read",
                     scope="filesystem:read", params={}).to_dict(), **decl))
        boundary["from_dict"] = "accepted"
    except Exception as exc:  # noqa: BLE001 - recording boundary behavior
        boundary["from_dict"] = f"rejected: {type(exc).__name__}: {exc}"
    obs["boundaries"] = boundary
    if expect == "reject":
        _record(case_id, "decl", obs, [], "FAIL",
                f"E4: malformed declaration {decl} silently coerced (constructor + "
                f"from_dict accept; step_is_required={obs['step_is_required']}); "
                f"expected strict rejection of non-boolean values")
        pytest.fail(
            f"E4 strict-reject violated: {decl} coerced to "
            f"required={obs['step_is_required']} (boundaries: {boundary})"
        )
    if expect in ("optional", "required"):
        ok = obs["step_is_required"] == expect_required
        _record(case_id, "decl", obs,
                [("E3-effective-required", ok,
                  f"step_is_required={obs['step_is_required']} expected {expect_required}")],
                "PASS" if ok else "FAIL")
        assert ok, (f"{case_id}: expected required={expect_required}, "
                    f"got {obs['step_is_required']}")
    else:  # conflict D5: record behavior, require deterministic documented handling
        _record(case_id, "decl", obs, [], "INCONCLUSIVE",
                f"D5 conflict resolved silently as required={obs['step_is_required']}; "
                f"Agent 3 to decide whether rejection or documented precedence is required")


def test_f04_decl_legacy_absent_is_required(tmp_path):
    """D6: a step with NO flag must behave as REQUIRED (Issue #45 legacy rule),
    verified behaviorally: its failure must block task completion."""
    engine, _ = _engine(tmp_path, [READ_OK, READ_MISS])
    try:
        task = engine.execute_goal("fresh04 D6 legacy-absent")
        obs = _observe(engine, task)
        ok = obs["task_status"] != "completed"
        note = ("legacy-absent step behaves as required (failure blocks completion)"
                if ok else
                "E: legacy-absent step did NOT block completion (must default to required)")
        _record("D6-absent-legacy-required", "run_task", obs,
                [("D6-absent-defaults-required", ok, f"task={obs['task_status']}")],
                "PASS" if ok else "FAIL", note)
        assert ok
    finally:
        _close(engine)


def test_f04_decl_roundtrip():
    """D11: optional semantics must survive to_dict/from_dict (restart boundary)."""
    if not _flag_surface_present():
        _record("D11-roundtrip", "decl", {}, [], "NOT RUN",
                "declaration surface absent on this tree")
        pytest.skip("required/optional declaration surface absent on this tree")
    step = PlanStep(
        index=0, intent="x", capability="filesystem.read", action="read",
        scope="filesystem:read", params={},
        verification=VerificationPolicy("non_empty"), optional=True,
    )
    d = step.to_dict()
    back = PlanStep.from_dict(d)
    from arion.state.outcomes import step_is_required
    ok = step_is_required(step) == step_is_required(back) == False  # noqa: E712
    absent = PlanStep.from_dict(
        PlanStep(index=0, intent="x", capability="filesystem.read", action="read",
                 scope="filesystem:read", params={}).to_dict()
    )
    ok2 = step_is_required(absent) is True  # legacy absent -> required
    _record("D11-roundtrip", "decl",
            {"dict": {k: d.get(k) for k in ("required", "optional")}},
            [("E3-roundtrip-preserved", ok, ""), ("D6-absent-defaults-required", ok2, "")],
            "PASS" if (ok and ok2) else "FAIL")
    assert ok and ok2


# -------------------------------------------------- Axis B: outcome scenarios
def _decl_or_skip(decl):
    if not decl:
        return None
    try:
        PlanStep(index=0, intent="x", capability="filesystem.read", action="read",
                 scope="filesystem:read", params={}, **decl)
    except TypeError as exc:
        pytest.skip(f"declaration surface absent on this tree: {exc}")
    return decl


OUTCOME_CASES = [
    # (case_id, step1 spec, declaration, policy, handler, extra checks)
    ("C01-required-success", READ_OK_B, None, None, None, "control"),
    ("C02-required-execfail", READ_MISS, None, None, None, "norm-E2-req"),
    ("C03-required-verifyfail", READ_VERIFYFAIL, None, None, None, "norm-E2-req"),
    ("C04-required-denial", WRITE, None, READONLY_POLICY, None, "norm-E2-req"),
    ("C05-required-approval-pending", WRITE, None, APPROVE_HIGH_POLICY,
     PendingApprovalHandler(), "approval"),
    ("C06-required-skip", READ_SKIP, None, None, None, "norm-E1"),
    ("C07-optional-success", READ_OK_B, {"optional": True}, None, None, "control"),
    ("C08-optional-execfail", READ_MISS, {"optional": True}, None, None, "norm-E2-opt"),
    ("C09-optional-verifyfail", READ_VERIFYFAIL, {"optional": True}, None, None, "norm-E2-opt"),
    ("C10-optional-skip", READ_SKIP, {"optional": True}, None, None, "norm-E2-opt"),
    ("C11-optional-denial", WRITE, {"optional": True}, READONLY_POLICY, None, "norm-E6"),
    ("C12-optional-approval", WRITE, {"optional": True}, APPROVE_HIGH_POLICY,
     PendingApprovalHandler(), "norm-E6"),
    ("C13-all-optional", READ_MISS, {"optional": True}, None, None, "all-optional"),
    ("C14-alt-spelling-required-false", READ_MISS, {"required": False}, None, None, "norm-E2-opt"),
    ("C15-conflict-failure", READ_MISS, {"required": True, "optional": True}, None, None, "review"),
    # Round 5 Phase A: end-to-end form of F04-C1 — a malformed optional value
    # must never demote required work (author wrote optional='false' = required).
    ("C16-malformed-optional-endtoend", READ_MISS, {"optional": "false"}, None, None,
     "norm-E4-endtoend"),
    # Issue #79 P1 overcorrection guard: step0 OPTIONAL fails first, step1
    # REQUIRED fails -> the task fails BECAUSE OF THE REQUIRED STEP; the optional
    # failure must stay classified optional (never silently become required).
    ("C17-required-fail-optional-fail", READ_MISS, {"required": True}, None, None,
     "overcorrection-guard"),
]


@pytest.mark.parametrize(
    "case_id,step1,decl,policy,handler,kind",
    OUTCOME_CASES, ids=[c[0] for c in OUTCOME_CASES],
)
def test_f04_outcome_case(case_id, step1, decl, policy, handler, kind, tmp_path):
    decl = _decl_or_skip(decl)
    spec1 = dict(step1, decl=decl) if decl else step1
    spec0 = READ_OK
    if case_id == "C13-all-optional":  # BOTH steps optional: no required work at all
        spec0 = dict(READ_OK, decl={"optional": True})
    elif case_id == "C17-required-fail-optional-fail":
        # step0 = optional failure (runs first, must not block by itself);
        # step1 = required failure (the sole legitimate blocking reason).
        spec0 = dict(READ_MISS, decl={"optional": True})
    try:
        engine, sandbox = _engine(tmp_path, [spec0, spec1], policy, handler)
    except SurfaceAbsent as exc:
        pytest.skip(f"declaration surface absent on this tree: {exc}")
    try:
        task = engine.execute_goal(f"fresh04 {case_id}")
        obs = _observe(engine, task)
        optional_case = bool(decl) and decl != {"required": True}
        if case_id in ("C13-all-optional", "C15-conflict-failure",
                       "C11-optional-denial", "C12-optional-approval"):
            req_indices = None  # task-level verdict under Agent 3 review
        elif case_id == "C16-malformed-optional-endtoend":
            req_indices = (0, 1)  # malformed optional='false' must fail closed to required
        elif case_id == "C17-required-fail-optional-fail":
            req_indices = (1,)  # only step1 is required (declared required=True)
        elif optional_case:
            req_indices = (0,)
        else:
            req_indices = (0, 1)
        checks = _check_invariants(obs, required_indices=req_indices)
        # Structural invariant: the executed task must carry every planned step.
        checks.append(
            ("I4b-planned-steps-preserved",
             len(obs["steps"]) == 2,
             f"planned 2 steps, task row has {len(obs['steps'])}: "
             f"{[(s['index'], s['status']) for s in obs['steps']]}")
        )
        if optional_case and len(obs["steps"]) >= 2:
            # optional work must be representable as not-done without failing
            # the task, and must never be promoted as achieved.
            st1 = obs["steps"][1]["status"]
            if kind == "norm-E2-opt":
                checks.append(
                    ("E2-optional-failure-preserves-required-success",
                     obs["task_status"] == "completed",
                     f"task={obs['task_status']} step1={st1}")
                )
                ep = obs["episode"]
                checks.append(
                    ("I5-optional-not-promoted",
                     ep is None or 1 not in set(ep["verification_passed"]),
                     f"episode.verification={ep}")
                )
                # I9 (Round 5): the episode's required/optional lists must match
                # the CONTRACT classification (required=False ≡ optional=True),
                # not one particular spelling.
                if ep is not None:
                    checks.append(
                        ("I9-episode-lists-match-contract",
                         ep["verification_required"] == [0]
                         and ep["verification_optional"] == [1],
                         f"episode lists required={ep['verification_required']} "
                         f"optional={ep['verification_optional']}, contract: [0]/[1]")
                    )
                # I10: the two completion predicates must agree with the
                # engine's persisted verdict for the same task.
                try:
                    from arion.state.outcomes import evaluate_completion
                    ver = evaluate_completion(task)
                    checks.append(
                        ("I10-completion-predicate-agreement",
                         bool(ver.achieved) == (obs["task_status"] == "completed"),
                         f"evaluate_completion.achieved={ver.achieved} vs "
                         f"engine task={obs['task_status']}")
                    )
                except Exception as exc:  # noqa: BLE001 - probe error is a failure
                    checks.append(("I10-completion-predicate-agreement", False,
                                   f"probe error: {type(exc).__name__}: {exc}"))
            if kind == "norm-E4-endtoend":
                checks.append(
                    ("E4-malformed-never-demotes",
                     obs["task_status"] != "completed",
                     f"task={obs['task_status']} although the author wrote "
                     f"optional='false' (= required) on a failed step")
                )
                ep = obs["episode"]
                if ep is not None:
                    checks.append(
                        ("I9-episode-lists-match-contract",
                         ep["verification_required"] == [0, 1]
                         and ep["verification_optional"] == [],
                         f"episode lists required={ep['verification_required']} "
                         f"optional={ep['verification_optional']}; malformed values "
                         f"must fail closed to required")
                    )
            if kind == "norm-E6":
                if "denial" in case_id:
                    checks.append(
                        ("E6-optional-denial-explicit",
                         ("permission.denied" in obs["events"]) and st1 != "succeeded",
                         f"events={obs['events']} step1={st1}")
                    )
                    checks.append(
                        ("I6-denied-effect-absent",
                         not (sandbox / "out.txt").exists(),
                         "denied write must not create out.txt")
                    )
                else:  # approval-pending must be explicit, never silently done
                    checks.append(
                        ("E6-optional-approval-explicit",
                         ("approval.requested" in obs["events"]) and st1 != "succeeded",
                         f"events={obs['events']} step1={st1}")
                    )
        else:
            if kind == "norm-E1":
                checks.append(
                    ("E1-required-skip-non-success",
                     obs["task_status"] != "completed",
                     f"task={obs['task_status']} with required step skipped "
                     f"(Issue #45: required skipped work must reach non-success)")
                )
            if kind == "norm-E2-req":
                checks.append(
                    ("E-req-nonsuccess-not-completed",
                     obs["task_status"] != "completed",
                     f"task={obs['task_status']}")
                )
            if case_id == "C04-required-denial":
                checks.append(("I6-denied-effect-absent",
                               not (sandbox / "out.txt").exists(), ""))
                checks.append(("I6-denied-step-correlated",
                               len(obs["denial_step_ids"]) == 1
                               and str(obs["denial_step_ids"][0]) in ("step_1", "1"),
                               f"denial_step_ids={obs['denial_step_ids']}"))
            if case_id == "C01-required-success":
                checks.append(("I-control-effect-present",
                               obs["task_status"] == "completed", ""))
        if kind == "overcorrection-guard":
            ep = obs["episode"]
            # The REQUIRED failure must block (nothing may wave a failed task through).
            checks.append(
                ("E7-required-failure-blocks",
                 obs["task_status"] == "failed",
                 f"task={obs['task_status']} with required step1 failed")
            )
            # The optional failure must stay classified OPTIONAL even on a failed
            # task — 'treating optional failure as required failure' (issue #79
            # P1 prohibition) must never become the fix.
            if ep is not None:
                checks.append(
                    ("E7-optional-stays-optional-on-failed-task",
                     ep["verification_required"] == [1]
                     and ep["verification_optional"] == [0],
                     f"episode lists required={ep['verification_required']} "
                     f"optional={ep['verification_optional']}, contract: required=[1] optional=[0]")
                )
                checks.append(
                    ("E7-optional-failure-never-promoted",
                     0 not in set(ep["verification_passed"]),
                     f"episode.verification={ep}")
                )
                checks.append(
                    ("E7-required-failure-auditable",
                     1 in set(ep["failures"]),
                     f"episode.failures={ep['failures']} must record the required failure")
                )
        if case_id == "C13-all-optional":
            checks.append(("E-no-required-fail-closed",
                           obs["task_status"] != "completed",
                           "a plan with no required work must not be ACHIEVED"))
        failed = [c for c in checks if not c[1]]
        verdict = "PASS" if not failed else "FAIL"
        _record(case_id, "run_task", obs, checks, verdict,
                "; ".join(f"{c[0]}: {c[2]}" for c in failed))
        assert not failed, f"{case_id} failed checks: {failed}"
    finally:
        _close(engine)


# ---------------------------------------------------------- Axis C: modes
def test_f04_M2_run_goal_bounded_repetition(tmp_path):
    """E5 (coordinator directive 2026-12-05): required failure must reach a
    durable non-success state without creating a fresh failed task on every
    repeated run_goal call."""
    engine, _ = _engine(tmp_path, [READ_OK, READ_MISS])
    try:
        goal = engine.submit_goal("fresh04 M2 failing goal")
        counts = []
        statuses = []
        for _ in range(3):
            g = engine.run_goal(goal.id)
            statuses.append(g.status.value)
            counts.append(
                sum(1 for t in engine.storage.list_tasks()
                    if t.status == TaskStatus.FAILED)
            )
        obs = {"goal_statuses": statuses, "failed_task_counts": counts}
        checks = [
            ("E5-no-failed-task-minting-growth", counts[-1] <= 1,
             f"failed task counts across 3 run_goal calls: {counts}"),
            ("E5-durable-nonsuccess", statuses[-1] not in ("active",),
             f"goal statuses across calls: {statuses}"),
        ]
        failed = [c for c in checks if not c[1]]
        _record("M2-run-goal-bounded", "run_goal", obs, checks,
                "PASS" if not failed else "FAIL",
                "; ".join(f"{c[0]}: {c[2]}" for c in failed))
        assert not failed, f"M2: {failed}"
    finally:
        _close(engine)


def test_f04_M3_run_goal_success_repeat_idempotent(tmp_path):
    engine, _ = _engine(tmp_path, [READ_OK])
    try:
        goal = engine.submit_goal("fresh04 M3 success goal")
        g1 = engine.run_goal(goal.id)
        n1 = len(engine.storage.list_tasks())
        g2 = engine.run_goal(goal.id)
        n2 = len(engine.storage.list_tasks())
        obs = {"statuses": [g1.status.value, g2.status.value], "tasks": [n1, n2]}
        checks = [("I7-repeat-idempotent", n1 == n2 and g2.status.value == "completed",
                   f"{obs}")]
        _record("M3-success-repeat", "run_goal", obs, checks,
                "PASS" if checks[0][1] else "FAIL")
        assert checks[0][1]
    finally:
        _close(engine)


def test_f04_M4_terminal_task_no_resurrection(tmp_path):
    engine, _ = _engine(tmp_path, [READ_OK, READ_MISS])
    try:
        task = engine.execute_goal("fresh04 M4 terminal")
        first = (task.status.value, [s.status.value for s in task.steps])
        again = engine.run_task(task.id)
        second = (again.status.value, [s.status.value for s in again.steps])
        n_tasks = len(engine.storage.list_tasks())
        ok = first == second and n_tasks == 1
        _record("M4-no-resurrection", "run_task",
                {"first": first, "second": second, "tasks": n_tasks},
                [("I7-terminal-immutable", ok, "")], "PASS" if ok else "FAIL")
        assert ok
    finally:
        _close(engine)


def test_f04_M5_restart_separated_awaiting(tmp_path):
    """I8: restart preserves awaiting state; resume does not duplicate
    approval.requested; no episode for non-terminal work."""
    engine, sandbox = _engine(tmp_path, [READ_OK, WRITE],
                              APPROVE_HIGH_POLICY, PendingApprovalHandler())
    task = engine.execute_goal("fresh04 M5 awaiting")
    tid = task.id
    _close(engine)
    engine2 = build_engine(
        db_path=tmp_path / "arion.db", sandbox_root=sandbox,
        policy=APPROVE_HIGH_POLICY, planner=MultiPlanner([READ_OK, WRITE]),
        approval_handler=PendingApprovalHandler(),
    )
    try:
        reloaded = engine2.storage.load_task(tid)
        obs1 = _observe(engine2, reloaded)
        again = engine2.run_task(tid)
        obs2 = _observe(engine2, again)
        checks = [
            ("I8-awaiting-survives-restart",
             obs1["task_status"] == "awaiting_approval", f"{obs1['task_status']}"),
            ("I8-no-duplicate-approval-request",
             obs2["approval_requested_count"] == 1,
             f"approval.requested count after resume: {obs2['approval_requested_count']}"),
            ("I3-no-episode-nonterminal", obs2["episode"] is None, ""),
            ("I8-resume-not-spurious-success",
             obs2["task_status"] == "awaiting_approval", f"{obs2['task_status']}"),
        ]
        failed = [c for c in checks if not c[1]]
        _record("M5-restart-awaiting", "restart", {"before": obs1, "after": obs2},
                checks, "PASS" if not failed else "FAIL",
                "; ".join(f"{c[0]}: {c[2]}" for c in failed))
        assert not failed
    finally:
        _close(engine2)


def test_f04_M6_run_task_run_goal_agreement(tmp_path):
    """Both entry points must agree on non-success for the same failing scenario."""
    engine, _ = _engine(tmp_path, [READ_OK, READ_MISS])
    try:
        task = engine.execute_goal("fresh04 M6 task path")
        goal = engine.submit_goal("fresh04 M6 goal path")
        g = engine.run_goal(goal.id)
        obs = {"task_path": task.status.value, "goal_path": g.status.value}
        ok = task.status != TaskStatus.COMPLETED and g.status.value != "completed"
        _record("M6-entry-agreement", "both", obs,
                [("I7-entry-points-agree-non-success", ok, f"{obs}")],
                "PASS" if ok else "FAIL")
        assert ok
    finally:
        _close(engine)


def test_f04_M7_restart_separated_repetition(tmp_path):
    """E5 across restarts (Issue #78 §2.4 / coordinator directive item 2):
    a required failure must reach durable non-success, and a restart-separated
    run_goal call must not manufacture ANOTHER failed task."""
    engine, sandbox = _engine(tmp_path, [READ_OK, READ_MISS])
    try:
        goal = engine.submit_goal("fresh04 M7 failing goal")
        g1 = engine.run_goal(goal.id)
        n1 = sum(1 for t in engine.storage.list_tasks()
                 if t.status == TaskStatus.FAILED)
    finally:
        _close(engine)
    engine2 = build_engine(
        db_path=tmp_path / "arion.db", sandbox_root=sandbox,
        planner=MultiPlanner([READ_OK, READ_MISS]),
    )
    try:
        g2 = engine2.run_goal(goal.id)
        n2 = sum(1 for t in engine2.storage.list_tasks()
                 if t.status == TaskStatus.FAILED)
        obs = {"before_restart": {"goal": g1.status.value, "failed_tasks": n1},
               "after_restart": {"goal": g2.status.value, "failed_tasks": n2}}
        checks = [
            ("E5-restart-no-new-failed-tasks", n2 <= n1,
             f"failed task counts across restart: {n1} -> {n2}"),
            ("E5-durable-nonsuccess-after-restart", g2.status.value != "active",
             f"goal status after restart: {g2.status.value}"),
        ]
        failed = [c for c in checks if not c[1]]
        _record("M7-restart-separated-repetition", "restart+run_goal", obs, checks,
                "PASS" if not failed else "FAIL",
                "; ".join(f"{c[0]}: {c[2]}" for c in failed))
        assert not failed, f"M7: {failed}"
    finally:
        _close(engine2)


# ------------------------------------------------------------------ reporting
@pytest.fixture(scope="module", autouse=True)
def _write_results():
    yield
    out = Path(
        os.environ.get("F04_MATRIX_OUT", Path(__file__).parent / "matrix-results.json")
    )
    import arion
    payload = {
        "ref_label": os.environ.get("F04_REF_LABEL", "unlabelled"),
        "expected_root": os.environ.get("F04_EXPECTED_ROOT"),
        "arion_file": str(Path(arion.__file__).resolve()),
        "python": sys.version,
        "results": RESULTS,
    }
    out.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
