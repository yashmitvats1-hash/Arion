#!/usr/bin/env python3
"""Agent 3 — outcome / memory-promotion contract probe (Round 4, 30-agent run).

Read-only. Changes no production code and no shared gate. It loads THREE
implementations side by side and prints, for every contract question, what each
one answers:

  ref   arion/state/outcomes.py + arion/memory/promotion.py   (0dae803, this tree)
  pr31  arion/state/outcome.py + arion/memory/guidance.py     (origin/arena/37d122c8-arion @ baa315b)
  pr30  resolve_verification_policy / policy sets             (origin/arena/851b650e-arion @ 3309d2c)

The PR #30 / PR #31 sources are read with `git show` and executed in an
isolated module namespace; nothing is written to the working tree.

Every group ends with a POSITIVE CONTROL whose expected value is asserted, so a
run that silently failed to execute the target code cannot look like a pass.

Run from the repository root:

    .venv/bin/python docs/coordination/agent-reports/agent-03-evidence/contract_probe.py

Exit code 0 = every positive control held and every case was evaluated.
"""

from __future__ import annotations

import ast
import subprocess
import sys
import types
from pathlib import Path
from types import SimpleNamespace

REPO = Path(__file__).resolve().parents[4]
# PR #30 and PR #31 both moved while this report was being written. Pass the
# SHAs to measure specific heads (production trees are identical across the
# moves):  .venv/bin/python contract_probe.py 4346f1f 3309d2c
PR31 = sys.argv[1] if len(sys.argv) > 1 else "origin/arena/37d122c8-arion"
PR30 = sys.argv[2] if len(sys.argv) > 2 else "origin/arena/851b650e-arion"


def short_sha(ref: str) -> str:
    return subprocess.run(["git", "-C", str(REPO), "rev-parse", "--short", ref],
                          capture_output=True, text=True, check=True).stdout.strip()

if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from arion.capabilities.registry import ActionSpec  # noqa: E402
from arion.memory.models import Episode  # noqa: E402
from arion.memory.promotion import episode_achievement  # noqa: E402
from arion.state.models import (  # noqa: E402
    Achievement,
    PlanStep,
    StepOutcome,
    StepStatus,
    Task,
    VerificationPolicy,
)
from arion.state import outcomes as ref  # noqa: E402

FAILURES: list[str] = []
ROWS: list[tuple[str, str, str, str, str, str]] = []


def git_show(ref: str, path: str) -> str:
    out = subprocess.run(
        ["git", "-C", str(REPO), "show", f"{ref}:{path}"],
        capture_output=True, text=True, check=True,
    )
    return out.stdout


def load_module(name: str, ref: str, path: str) -> types.ModuleType:
    src = git_show(ref, path)
    mod = types.ModuleType(name)
    mod.__file__ = f"{ref}:{path}"
    # dataclasses resolves annotations through sys.modules[cls.__module__].
    sys.modules[name] = mod
    exec(compile(src, f"{ref}:{path}", "exec"), mod.__dict__)
    return mod


def extract(src: str, names: set[str], filename: str) -> dict:
    """Compile only the named top-level defs/classes/assignments."""
    tree = ast.parse(src, filename=filename)
    keep = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if node.name in names:
                keep.append(node)
        elif isinstance(node, ast.Assign):
            targets = {t.id for t in node.targets if isinstance(t, ast.Name)}
            if targets & names:
                keep.append(node)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            if node.target.id in names:
                keep.append(node)
    ns: dict = {}
    # PR #30's VerificationResolutionError subclasses CapabilityError, which is
    # not extracted; the base class only has to exist.
    from arion.capabilities.registry import CapabilityError
    ns["CapabilityError"] = CapabilityError
    exec(compile(ast.Module(body=keep, type_ignores=[]), filename, "exec"), ns)
    missing = names - set(ns)
    if missing:
        raise RuntimeError(f"{filename}: could not extract {sorted(missing)}")
    return ns


pr31_outcome = load_module("pr31_outcome", PR31, "arion/state/outcome.py")
pr31_guidance = load_module("pr31_guidance", PR31, "arion/memory/guidance.py")


def load_pr31_planstep():
    """PR #31's OWN PlanStep (its from_dict differs from this tree's)."""
    from dataclasses import dataclass, field
    from typing import Any

    src = git_show(PR31, "arion/state/models.py")
    tree = ast.parse(src)
    node = next(n for n in tree.body
                if isinstance(n, ast.ClassDef) and n.name == "PlanStep")
    ns = {"dataclass": dataclass, "field": field, "Any": Any,
          "StepStatus": StepStatus, "VerificationPolicy": VerificationPolicy}
    exec(compile(ast.Module(body=[node], type_ignores=[]),
                 f"{PR31}:arion/state/models.py", "exec"), ns)
    return ns["PlanStep"]


pr31_planstep = load_pr31_planstep()


class _Registry:
    """Minimal registry stand-in for outcomes.unsettled_mutations."""

    def __init__(self, mutating_spec, capability="probe.mutate", action="apply"):
        self._spec = mutating_spec
        self._cap = capability
        self._act = action

    def action_spec(self, capability, action):
        if (capability, action) == (self._cap, self._act):
            return self._spec
        return spec()
pr30_ns = extract(
    git_show(PR30, "arion/capabilities/registry.py"),
    {
        "KNOWN_VERIFICATION_POLICIES", "SEMANTIC_VERIFICATION_POLICIES",
        "HISTORICAL_DEFAULT_POLICY", "SIDE_EFFECTS", "is_mutating",
        "VerificationResolutionError", "resolve_verification_policy",
    },
    f"{PR30}:arion/capabilities/registry.py",
)


# --------------------------------------------------------------------------- #
# fixtures
# --------------------------------------------------------------------------- #

def ev(kind: str, step: int | None = None, **detail) -> SimpleNamespace:
    """A ledger event. `step.recovered` is not in this tree's EVENT_KINDS yet,
    so a plain namespace is used; outcomes.py reads kind/step_id/detail only."""
    return SimpleNamespace(
        kind=kind, task_id="t",
        step_id=None if step is None else f"step_{step}",
        success=True, detail=detail,
    )


def step(
    *, index: int = 0, capability: str = "probe.tool", action: str = "run",
    policy: str | None = "non_empty", args: dict | None = None,
    status: StepStatus = StepStatus.SUCCEEDED, result: dict | None = None,
    error: str | None = None, required: bool = True,
    outcome: str | None = None, guidance: list | None = None,
) -> PlanStep:
    return PlanStep(
        index=index, intent="probe", capability=capability, action=action,
        scope="probe:run", params={},
        verification=VerificationPolicy(policy, args or {}) if policy else None,
        status=status, result=result, error=error, required=required,
        outcome=outcome, guidance=list(guidance or []),
    )


def task(*steps: PlanStep) -> Task:
    return Task(id="t", goal_id="g", description="probe", steps=list(steps))


def spec(*, side_effects: str = "read_only", default: dict | None = None,
         trusted: tuple[str, ...] = (), retry_safe: bool = True,
         idempotent: bool = True) -> ActionSpec:
    return ActionSpec(
        name="run", description="probe", required_scope="probe:run",
        side_effects=side_effects, retry_safe=retry_safe, idempotent=idempotent,
        default_verification=default, trusted_verification=trusted,
    )


def row(case: str, question: str, expected: str, ref_v: str, pr31_v: str,
        pr30_v: str = "-") -> None:
    ROWS.append((case, question, expected, ref_v, pr31_v, pr30_v))


def control(case: str, got: str, expected: str) -> None:
    if got != expected:
        FAILURES.append(f"POSITIVE CONTROL {case}: got {got!r}, expected {expected!r}")


def val(x) -> str:
    return getattr(x, "value", str(x))


def p31_step_outcome(s, events=None) -> str:
    """PR #31 step verdict, wired the way its own engine wires it.

    baa315b: step_outcome(step) - denial inferred from error text.
    5c01e94: step_outcome(step, denied=denial_evidence(events, step_index=...)).
    """
    if hasattr(pr31_outcome, "denial_evidence"):
        denied = pr31_outcome.denial_evidence(events or [], step_index=s.index)
        return val(pr31_outcome.step_outcome(s, denied=denied))
    return val(pr31_outcome.step_outcome(s))


def p31_task_outcome(t, events=None) -> str:
    if hasattr(pr31_outcome, "denial_evidence"):
        denial_steps = frozenset(
            st.index for st in t.steps
            if pr31_outcome.denial_evidence(events or [], step_index=st.index))
        return val(pr31_outcome.task_outcome(t, denial_steps=denial_steps))
    return val(pr31_outcome.task_outcome(t))


# --------------------------------------------------------------------------- #
# A. denial authority
# --------------------------------------------------------------------------- #

def group_a() -> None:
    # A1: an upstream error whose TEXT contains denial wording, no denial event.
    s = step(status=StepStatus.FAILED,
             error="remote service: operation not permitted by upstream provider")
    r = val(ref.step_outcome(s, []))
    p = p31_step_outcome(s, [])
    row("A1", "FAILED step, error text says 'not permitted', no denial event",
        "failed", r, p)
    control("A1-ref-is-not-denied", r, "failed")

    # A2 (positive control): a real authorization decision, no error text.
    s = step(status=StepStatus.FAILED, error=None)
    events = [ev("permission.denied", 0, reason="outside boundary")]
    r = val(ref.step_outcome(s, events))
    p = p31_step_outcome(s, events)
    row("A2", "FAILED step + permission.denied event, no error text",
        "denied", r, p)
    control("A2-ref-is-denied", r, "denied")

    # A3: PR #30's own verification-refusal text contains the marker "fail closed".
    refusal = (
        "mutating action 'run' carries no verification policy and its ActionSpec "
        "declares no default_verification; refusing to execute a mutation under "
        "shape-only verification (ADR-060 D5, fail closed)"
    )
    s = step(status=StepStatus.FAILED, error=refusal)
    r = val(ref.step_outcome(s, []))
    p = p31_step_outcome(s, [])
    row("A3", "FAILED step refused by PR #30 policy resolution (text has 'fail closed')",
        "not_run", r, p)
    if not hasattr(pr31_outcome, "denial_evidence"):
        # baa315b only: the text heuristic reads "fail closed" as a denial.
        control("A3-pr31-misreads-refusal-as-denial", p, "denied")
    else:
        control("A3-pr31-does-not-invent-denial", p, "failed")
    control("A3-ref-does-not-invent-denial", r, "failed")

    # A4: PR #30's F10 in-doubt text through PR #31's text matcher.
    f10 = ("recovery required: crash; no usable recovery mechanism is configured "
           "(probe.tool run step 0), so the mutation is not replayed")
    is_denial = getattr(pr31_outcome, "is_denial", None)
    row("A4", "is_in_doubt(text of PR #30 F10 terminalization)",
        "text is corroboration only", "-",
        str(pr31_outcome.is_in_doubt(f10)) + " / is_denial="
        + ("n/a (deleted)" if is_denial is None else str(is_denial(f10))),
        "-")


# --------------------------------------------------------------------------- #
# B. unknown verification policy / policy authority (PR #30 resolver)
# --------------------------------------------------------------------------- #

def group_b() -> None:
    s = step(policy="totally_unknown")
    r = val(ref.step_outcome(s, [], spec()))
    p = p31_step_outcome(s, [])
    row("B1", "persisted SUCCEEDED row, unknown policy", "unverifiable", r, p)
    control("B1-ref-unverifiable", r, "unverifiable")

    s = step(policy="non_empty")
    r = val(ref.step_outcome(s, [], spec()))
    p = p31_step_outcome(s, [])
    row("B2", "positive control: SUCCEEDED read, non_empty", "succeeded", r, p)
    control("B2-ref-succeeded", r, "succeeded")
    control("B2-pr31-succeeded", p, "succeeded")

    resolve = pr30_ns["resolve_verification_policy"]
    ro = spec()
    out = resolve(ro, VerificationPolicy("nonsense_policy"))
    row("B3", "PR #30 resolver: read-only unknown policy",
        "left for _verify to fail", "-", "-", f"{out[0]}/{out[2]}")
    control("B3-pr30-explicit", out[2], "explicit")

    mut = spec(side_effects="mutating")
    try:
        resolve(mut, VerificationPolicy("made_up"))
        raised = "no"
    except pr30_ns["VerificationResolutionError"]:
        raised = "yes"
    row("B4", "PR #30 resolver: mutating unknown policy, no registry default",
        "refused before execution", "-", "-", f"raised={raised}")
    control("B4-pr30-raises", raised, "yes")

    try:
        resolve(mut, None)
        raised = "no"
    except pr30_ns["VerificationResolutionError"]:
        raised = "yes"
    row("B5", "PR #30 resolver: mutating step with no policy, no registry default",
        "refused before execution", "-", "-", f"raised={raised}")
    control("B5-pr30-raises", raised, "yes")

    # F04: a semantic registry default outranks the proposer, read-only too.
    http = spec(default={"policy": "http_status_ok", "args": {"min": 200, "max": 299}})
    out = resolve(http, VerificationPolicy("non_empty"))
    row("B6", "PR #30 F04: proposer non_empty vs registry http_status_ok (read-only)",
        "http_status_ok/registry", "-", "-", f"{out[0]}/{out[2]}")
    control("B6-pr30-registry", (out[0], out[2]), ("http_status_ok", "registry"))

    # D4: registry outranks the proposer for a mutation.
    w = spec(side_effects="mutating", default={"policy": "write_verified"})
    out = resolve(w, VerificationPolicy("non_empty"))
    row("B7", "PR #30 D4: proposer non_empty vs registry write_verified (mutating)",
        "write_verified/registry", "-", "-", f"{out[0]}/{out[2]}")
    control("B7-pr30-registry", (out[0], out[2]), ("write_verified", "registry"))

    # D5: explicit known policy on a mutation with no registry default still runs.
    out = resolve(mut, VerificationPolicy("write_verified"))
    row("B8", "PR #30 D5: plan-proposed write_verified, no registry default (mutating)",
        "resolver: explicit; outcome: unverifiable unless trusted", "-", "-",
        f"{out[0]}/{out[2]}")
    control("B8-pr30-explicit", out[2], "explicit")


# --------------------------------------------------------------------------- #
# C. verification authority
# --------------------------------------------------------------------------- #

def group_c() -> None:
    # C1: mutation verified by a registry-declared SHAPE policy.
    s = step(policy="non_empty")
    sp = spec(side_effects="mutating", default={"policy": "non_empty"})
    r = val(ref.step_outcome(s, [], sp))
    p = p31_step_outcome(s, [])
    row("C1", "SUCCEEDED mutation, registry default non_empty (author-declared)",
        "succeeded (author declaration; see report V-AUTH-5)", r, p)

    # C2: mutation verified by a PLAN-proposed shape policy, nothing declared.
    sp = spec(side_effects="mutating")
    r = val(ref.step_outcome(s, [], sp))
    row("C2", "SUCCEEDED mutation, plan-proposed non_empty, no declaration",
        "unverifiable", r, p)
    control("C2-ref-unverifiable", r, "unverifiable")

    # C3: mutation verified by a plan-proposed EFFECT policy, nothing declared.
    s = step(policy="write_verified", result={"written": True, "size": 0})
    r = val(ref.step_outcome(s, [], spec(side_effects="mutating")))
    row("C3", "SUCCEEDED mutation, plan-proposed write_verified, no declaration",
        "unverifiable unless trusted_verification lists it", r, p)
    control("C3-ref-unverifiable", r, "unverifiable")

    # C4 (positive control): the capability vouches for the policy.
    r = val(ref.step_outcome(s, [], spec(side_effects="mutating", trusted=("write_verified",))))
    row("C4", "positive control: trusted_verification=('write_verified',)",
        "succeeded", r, p)
    control("C4-ref-succeeded", r, "succeeded")

    # C5: authority is the engine's own historical fallback.
    r = val(ref.classify_verification("non_empty", True, mutating=False,
                                      authority="historical_default"))
    p = p31_step_outcome(step(policy="non_empty"), [])
    row("C5", "read-only step whose policy came from historical_default",
        "unverifiable", r, p)
    control("C5-ref-unverifiable", r, "unverifiable")

    # C6: capability-declared failure (`ok is False`) under a shape policy.
    for cap in ("http.get", "probe.tool"):
        s = step(capability=cap, policy="non_empty",
                 result={"ok": False, "status": 500, "body": '{"error": "boom"}'})
        r = val(ref.step_outcome(s, [], spec()))
        p = p31_step_outcome(s, [])
        row(f"C6-{cap}", f"SUCCEEDED row, result.ok is False, shape policy ({cap})",
            "failed", r, p)
    control("C6-http-ref-failed", val(ref.step_outcome(
        step(capability="http.get", policy="non_empty",
             result={"ok": False, "status": 500, "body": "x"}), [], spec())), "failed")
    control("C6-nonhttp-ref-gap", val(ref.step_outcome(
        step(capability="probe.tool", policy="non_empty",
             result={"ok": False, "status": 500, "body": "x"}), [], spec())), "succeeded")

    # C7: legacy row - no `ok` key, HTTP 500 under a shape policy.
    s = step(capability="http.get", policy="non_empty", result={"status": 500, "body": "x"})
    r = val(ref.step_outcome(s, [], spec()))
    p = p31_step_outcome(s, [])
    row("C7", "legacy SUCCEEDED row: http.get status 500, no `ok` key, non_empty",
        "failed (legacy guard)", r, p)
    control("C7-ref-failed", r, "failed")

    # C8 (positive control): 2xx.
    s = step(capability="http.get", policy="non_empty", result={"status": 200, "body": "x"})
    r = val(ref.step_outcome(s, [], spec()))
    p = p31_step_outcome(s, [])
    row("C8", "positive control: http.get status 200, non_empty", "succeeded", r, p)
    control("C8-ref-succeeded", r, "succeeded")


# --------------------------------------------------------------------------- #
# D. required / optional rows and task verdict
# --------------------------------------------------------------------------- #

def group_d() -> None:
    base = {"index": 0, "capability": "c", "action": "a"}

    def legacy(required, cls=PlanStep):
        d = dict(base)
        if required is not _ABSENT:
            d["required"] = required
        return cls.from_dict(d)

    for label, value in (("absent", _ABSENT), ("null", None), ("0", 0), ("'false'", "false")):
        s = legacy(value)
        p = legacy(value, pr31_planstep)
        row(f"D1-{label}", f"legacy step row with required={label}",
            "required (fail closed)", str(s.required), str(p.required))
        control(f"D1-{label}-ref-required", str(s.required), "True")
    # PR #31's own from_dict on the two rows that are not explicit booleans.
    for label, value in (("null", None), ("0", 0)):
        p = legacy(value, pr31_planstep)
        row(f"D2-{label}", f"PR #31 from_dict(required={label})",
            "required (fail closed)", "-", str(p.required))
        control(f"D2-{label}-pr31-fail-open", str(p.required), "False")

    # D3: external planner spelling optional=True.
    s = step()
    s.optional = True
    row("D3", "step carrying optional=True (external planner spelling)",
        "optional", str(ref.step_is_required(s)),
        str(bool(getattr(s, "required", True))))
    control("D3-ref-optional", str(ref.step_is_required(s)), "False")

    # D4 (positive control): explicit required=False.
    s = step(required=False)
    row("D4", "positive control: required=False", "optional",
        str(ref.step_is_required(s)), str(bool(getattr(s, "required", True))))
    control("D4-ref-optional", str(ref.step_is_required(s)), "False")

    # D5: plan with no required work, every declared step succeeded.
    t = task(step(required=False))
    r = val(ref.evaluate_completion(t, [], None).achievement)
    p = p31_task_outcome(t, [])
    row("D5", "no required step, the only (optional) step SUCCEEDED",
        "not_achieved", r, p)
    control("D5-ref-not-achieved", r, "not_achieved")

    # D6 (positive control): one required step succeeded.
    t = task(step())
    r = val(ref.evaluate_completion(t, [], None).achievement)
    p = p31_task_outcome(t, [])
    row("D6", "positive control: one required step SUCCEEDED", "achieved", r, p)
    control("D6-ref-achieved", r, "achieved")

    # D7: optional step failed, required succeeded.
    t = task(step(index=0), step(index=1, status=StepStatus.FAILED, required=False))
    r = val(ref.evaluate_completion(t, [], None).achievement)
    p = p31_task_outcome(t, [])
    row("D7", "required SUCCEEDED, optional FAILED", "achieved", r, p)
    control("D7-ref-achieved", r, "achieved")

    # D8: optional in-doubt mutation (crash state) + required succeeded.
    events = [ev("mutation.attempted", 1)]
    t = task(step(index=0),
             step(index=1, capability="probe.mutate", action="apply",
                  status=StepStatus.RUNNING, required=False))
    reg = _Registry(spec(side_effects="mutating", retry_safe=False, idempotent=False))
    r = val(ref.evaluate_completion(t, events, reg).achievement)
    fence = ref.unsettled_mutations(t, events, reg)
    row("D8", "required SUCCEEDED, optional mutation attempted and unsettled (crash)",
        "achieved at task level + engine fence on the optional step",
        r + f" (fenced={len(fence)})", "n/a (no ledger input)")
    control("D8-ref-achieved", r, "achieved")
    control("D8-ref-fences-optional", str(len(fence)), "1")

    # D9 (positive control): REQUIRED in-doubt mutation.
    events = [ev("mutation.attempted", 0)]
    t = task(step(index=0, status=StepStatus.FAILED))
    r = val(ref.evaluate_completion(t, events, None).achievement)
    row("D9", "positive control: required mutation unsettled", "in_doubt", r, "-")
    control("D9-ref-in-doubt", r, "in_doubt")

    # D10: required SKIPPED.
    t = task(step(status=StepStatus.SKIPPED))
    r = val(ref.evaluate_completion(t, [], None).achievement)
    p = p31_task_outcome(t, [])
    row("D10", "the only required step SKIPPED", "not_achieved", r, p)
    control("D10-ref-not-achieved", r, "not_achieved")

    # D11: one required SUCCEEDED, one required FAILED.
    t = task(step(index=0), step(index=1, status=StepStatus.FAILED))
    r = val(ref.evaluate_completion(t, [], None).achievement)
    p = p31_task_outcome(t, [])
    row("D11", "required[0] SUCCEEDED, required[1] FAILED", "partial", r, p)
    control("D11-ref-partial", r, "partial")

    # D12: required FAILED + required UNVERIFIABLE.
    t = task(step(index=0, status=StepStatus.FAILED),
             step(index=1, policy="totally_unknown"))
    r = val(ref.evaluate_completion(t, [], None).achievement)
    p = p31_task_outcome(t, [])
    row("D12", "required FAILED + required UNVERIFIABLE", "unverified (precedence)", r, p)
    control("D12-ref-unverified", r, "unverified")


_ABSENT = object()


# --------------------------------------------------------------------------- #
# E. interrupted steps
# --------------------------------------------------------------------------- #

def group_e() -> None:
    # E1: a step left durably RUNNING by a crash, no ledger entry.
    s = step(status=StepStatus.RUNNING)
    r = val(ref.step_outcome(s, []))
    p = p31_step_outcome(s, [])
    row("E1", "step durably RUNNING after a crash, no mutation ledger entry",
        "in_doubt (undeclared replay semantics)", r, p)

    # E2: PR #31's recovery terminalized it, event present, error text cleared.
    s = step(status=StepStatus.FAILED, error=None)
    events = [ev("step.recovered", 0, decision="in_doubt", retry_safe=False)]
    r = val(ref.step_outcome(s, events))
    p = p31_step_outcome(s, [])
    row("E2", "FAILED + step.recovered(decision=in_doubt), no error text",
        "in_doubt", r, p)

    # E3: same state expressed only as PR #31's error text.
    s = step(status=StepStatus.FAILED, error=(
        "in doubt: process interrupted while this step was RUNNING and the action "
        "is not retry-safe/idempotent; recovery required"))
    r = val(ref.step_outcome(s, []))
    p = p31_step_outcome(s, [])
    row("E3", "FAILED, in-doubt evidence only in error text, no event",
        "failed (text is not authority)", r, p)

    # E4 (positive control): a settled failed mutation (retry-safe action).
    s = step(status=StepStatus.FAILED, error="mutation failed: boom")
    events = [ev("mutation.attempted", 0), ev("mutation.failed", 0)]
    r = val(ref.step_outcome(s, events))
    p = p31_step_outcome(s, [])
    row("E4", "positive control: mutation.attempted then mutation.failed (settled)",
        "failed", r, p)
    control("E4-ref-failed", r, "failed")
    control("E4-pr31-failed", p, "failed")

    # E4b: PR #30's real sequence for a NON-retry-safe mutation that failed:
    # attempted -> failed -> requires_recovery (the effect may have applied).
    s = step(status=StepStatus.FAILED, error="mutation failed: boom; recovery required")
    events = [ev("mutation.attempted", 0), ev("mutation.failed", 0),
              ev("mutation.requires_recovery", 0)]
    r = val(ref.step_outcome(s, events))
    p = p31_step_outcome(s, [])
    row("E4b", "attempted -> failed -> requires_recovery (open recovery obligation)",
        "in_doubt", r, p)
    control("E4b-ref-derivation-gap", r, "failed")
    control("E4b-pr31-in-doubt", p, "in_doubt")

    # E5: a step refused BEFORE execution (PR #30 verification.refused).
    s = step(status=StepStatus.FAILED, error="refusing to execute a mutation ...")
    r = val(ref.step_outcome(s, []))
    row("E5", "FAILED step with no capability.executed event (refused pre-execution)",
        "not_run", r, "-")

    # E6 (positive control): executed then failed.
    s = step(status=StepStatus.FAILED, error="boom")
    r = val(ref.step_outcome(s, [ev("capability.executed", 0, error="boom")]))
    row("E6", "positive control: capability.executed then FAILED", "failed", r, "-")
    control("E6-ref-failed", r, "failed")


# --------------------------------------------------------------------------- #
# F. memory promotion / legacy rows / supersession
# --------------------------------------------------------------------------- #

def legacy_episode(eid: str, statuses: list[str], *, outcome: str = "completed",
                   created_at: str = "2026-01-01T00:00:00+00:00",
                   verification: dict | None = None, **extra_verification) -> Episode:
    ver = dict(verification or {})
    ver.update(extra_verification)
    return Episode(
        episode_id=eid, goal="read the audit log", task_id=f"task-{eid}",
        outcome=outcome,
        plan_summary=[
            {"index": i, "intent": f"step {i}", "capability": "filesystem.read",
             "action": "read", "status": st, "params_keys": ["path"]}
            for i, st in enumerate(statuses)
        ],
        resources=[{"step": 0, "capability": "filesystem.read", "action": "read",
                     "resource": "audit.log"}],
        verification=ver, created_at=created_at,
    )


def group_f() -> None:
    hp = pr31_guidance.has_positive_success_evidence

    cases = [
        ("F1", "legacy completed, statuses [succeeded, skipped], passed=[0]",
         legacy_episode("f1", ["succeeded", "skipped"], passed=[0]), "unverified", "False"),
        ("F2", "legacy completed, statuses [succeeded], passed=[0]",
         legacy_episode("f2", ["succeeded"], passed=[0]), "achieved", "True"),
        ("F3", "legacy completed, statuses [succeeded], verification={} (no passed list)",
         legacy_episode("f3", ["succeeded"]), "unverified (proposed rule)", "False"),
        ("F4", "legacy completed, statuses [succeeded], failed=[0]",
         legacy_episode("f4", ["succeeded"], passed=[0], failed=[0]), "unverified", "False"),
        ("F5", "legacy completed, statuses [succeeded, failed], passed=[0]",
         legacy_episode("f5", ["succeeded", "failed"], passed=[0], failed=[1]), "unverified", "False"),
    ]
    for cid, q, ep, expected, pr31_expected in cases:
        r = val(episode_achievement(ep))
        p = str(hp(ep))
        row(cid, q, expected, r, p)
        control(f"{cid}-pr31", p, pr31_expected)

    # F6: a CANONICAL episode (this tree's shape) whose steps all have lifecycle
    # status succeeded but whose canonical outcome is unverifiable.
    ep = legacy_episode("f6", ["succeeded"], passed=[0], outcomes={"0": "unverifiable"},
                        achievement="unverified", required_steps=[0])
    ep.achievement = "unverified"
    ep.step_outcomes = ["0:unverifiable"]
    r = val(episode_achievement(ep))
    p = str(hp(ep))
    row("F6", "canonical episode: all statuses succeeded, outcome unverifiable",
        "unverified", r, p)
    control("F6-ref-unverified", r, "unverified")
    control("F6-pr31-launders", p, "True")

    # F7: PR #31's canonical shape with a contradictory skipped_required list.
    ep = legacy_episode("f7", ["succeeded", "skipped"], passed=[0],
                        verification={"outcome": "succeeded", "skipped_required": [1]})
    row("F7", "PR #31 canonical keys present + skipped_required=[1]",
        "no positive evidence", "-", str(hp(ep)))
    control("F7-pr31-predicate-trusts-label", str(hp(ep)), "True")
    control("F7-pr31-guidance-still-refuses",
            str(pr31_guidance.build_guidance_for_episode(ep, None)), "None")

    # F8: later verified success supersedes an earlier avoid (guidance level).
    def failed_ep(eid: str, created_at: str) -> Episode:
        ep = legacy_episode(eid, ["failed"], outcome="failed", passed=[], failed=[0],
                            created_at=created_at)
        ep.failures = [{"step": 0, "capability": "filesystem.read", "action": "read",
                        "error": "boom", "category": "execution"}]
        return ep

    old = failed_ep("f8-old", "2026-01-01T00:00:00+00:00")
    new = legacy_episode("f8-new", ["succeeded"], passed=[0],
                         created_at="2026-02-01T00:00:00+00:00")
    p31 = pr31_guidance.DeterministicMemoryGuidance().build([old, new], [])
    cats = sorted(g.category for g in p31 if g.resource == "audit.log")
    from arion.memory.guidance import DeterministicMemoryGuidance as RefGuidance
    mine = RefGuidance().build([old, new], [])
    rcats = sorted(g.category for g in mine if g.resource == "audit.log")
    row("F8", "older failed + newer verified success, same subject",
        "['prefer'] only", str(rcats), str(cats))
    control("F8-pr31-reconciles", cats, ["prefer"])
    control("F8-ref-keeps-both", rcats, ["avoid", "prefer"])

    # F9 (positive control): older success + newer failure -> avoid wins.
    old = legacy_episode("f9-old", ["succeeded"], passed=[0],
                         created_at="2026-01-01T00:00:00+00:00")
    new = failed_ep("f9-new", "2026-02-01T00:00:00+00:00")
    p31 = pr31_guidance.DeterministicMemoryGuidance().build([old, new], [])
    cats = sorted(g.category for g in p31 if g.resource == "audit.log")
    row("F9", "positive control: older success + newer failure",
        "['avoid'] only", "-", str(cats))
    control("F9-pr31-reconciles", cats, ["avoid"])

    # F10: a step that never executed must not yield a capability claim.
    # Legacy shape (no canonical step outcomes) + PR #30's refusal text.
    ep = failed_ep("f10", "2026-01-01T00:00:00+00:00")
    ep.failures[0]["error"] = ("mutating action 'run' carries no verification policy "
                               "and its ActionSpec declares no default_verification; "
                               "refusing to execute a mutation under shape-only "
                               "verification (ADR-060 D5, fail closed)")
    g31 = pr31_guidance.build_guidance_for_episode(ep, None)
    gref = __import__("arion.memory.guidance", fromlist=["x"]).build_guidance_for_episode(ep, None)
    from arion.memory.promotion import classify_guidance
    d = classify_guidance(ep)
    row("F10", "legacy episode whose only failure was a pre-execution refusal",
        "no guidance, no negative observation",
        f"guidance={'yes' if gref else 'no'} allow_negative={d.allow_negative_observation}",
        f"guidance={'yes' if g31 else 'no'}")
    control("F10-ref-emits-avoid", str(gref is not None), "True")
    control("F10-pr31-emits-avoid", str(g31 is not None), "True")

    # F11 (positive control): the same episode once the engine records the
    # canonical outcome / category for a step that never executed.
    ep = failed_ep("f11", "2026-01-01T00:00:00+00:00")
    ep.step_outcomes = ["0:not_run"]
    ep.failures[0]["category"] = "not_executed"
    g31 = pr31_guidance.build_guidance_for_episode(ep, None)
    gref = __import__("arion.memory.guidance", fromlist=["x"]).build_guidance_for_episode(ep, None)
    d = classify_guidance(ep)
    row("F11", "positive control: outcome not_run + category not_executed",
        "no guidance, no negative observation",
        f"guidance={'yes' if gref else 'no'} allow_negative={d.allow_negative_observation}",
        f"guidance={'yes' if g31 else 'no'}")
    control("F11-ref-no-guidance", str(gref is None), "True")
    control("F11-pr31-no-guidance", str(g31 is None), "True")
    control("F11-ref-still-allows-negative", str(d.allow_negative_observation), "True")


# --------------------------------------------------------------------------- #

def main() -> int:
    for fn in (group_a, group_b, group_c, group_d, group_e, group_f):
        fn()
    width = [max(len(r[i]) for r in ROWS) for i in range(6)]
    header = ("case", "question", "contract", "ref 0dae803",
              f"pr31 {short_sha(PR31)}", f"pr30 {short_sha(PR30)}")
    print(" | ".join(h.ljust(w) for h, w in zip(header, width)))
    print("-+-".join("-" * w for w in width))
    for r in ROWS:
        print(" | ".join(c.ljust(w) for c, w in zip(r, width)))
    print()
    print(f"cases evaluated: {len(ROWS)}")
    if FAILURES:
        print("POSITIVE-CONTROL FAILURES:")
        for f in FAILURES:
            print("  -", f)
        return 1
    print("all positive controls held")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
