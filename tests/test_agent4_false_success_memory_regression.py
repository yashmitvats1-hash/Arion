"""R-01 — PERMANENT end-to-end regression gate: false success must never
become validated success or reliable knowledge.

Agent-4 (Long-Term Memory Architecture), central integration round, 2026-12-03.

Central question (verbatim from the round): "Can Arion incorrectly believe it
completed a task, retain that belief, and then make future decisions based
on it?"

Independently reproduced answer at baseline main@8e490eff (reproduction
script + captured output: docs/agent_reports/AGENT4_INTEGRATION_REVIEW.md
§6):

  * YES — unverified success. A step with NO verification policy that
    succeeds (the non-mutating path; mutating steps fail closed per
    ADR-060 D5) is recorded faithfully in `episode.verification.unverifiable`
    — but NOTHING in arion/ consumes that marker (grep: written at
    memory/lifecycle.py:115, read nowhere). The memory pipeline then builds
    `prefer` guidance ("prior success"), a HIGH-confidence reflection
    ("...is achievable"), and durable semantic/procedural beliefs from it.
  * YES — skipped work. The engine treats SKIPPED as handled ("every step
    handled -> terminal COMPLETED", engine.py completion path;
    `_complete_task_shared` counts skipped steps and still marks COMPLETED).
    `build_guidance_for_episode`'s completed-branch fallback
    (`_first_resource`, which does NOT filter on status) can then present a
    SKIPPED resource as "prior success", producing a durable "achievable"
    belief for a mutation that never executed.
  * NO — denied / failed work. Both yield `avoid` guidance and correct
    beliefs (positive controls below; consistent with the existing v1
    authority tests).

This file changes NO production code. Positive controls must pass today.
The three desired-invariant GATES are `xfail(strict=True)` (the convention
established by the issue-#18 audit, PR #21): they are RED against v1 by
design, and when the memory-layer fix lands they will XPASS — strict mode
then fails the suite until the gate marker is removed, so the test can never
rot into a silent no-op in either direction.

Minimal fix surface proposed in the integration report (NOT applied here —
the central round assigns ownership): `memory/guidance.py`
`build_guidance_for_episode` completed-branch must (a) only treat steps with
an enforced verification policy as success evidence (skip
`verification["unverifiable"]` indices and any resource whose status is
`skipped`), and (b) degrade to `informational` ("unverified — re-verify
before relying") when no verified success evidence exists;
`cognition/deriver.py` must gate "achievable" statements on verified
evidence. ~15–25 lines, inside the memory subsystem.
"""

from __future__ import annotations

import json

import pytest

from arion.cognition.deriver import DeterministicBeliefDeriver
from arion.cognition.strategy import StrategySelector
from arion.memory.guidance import DeterministicMemoryGuidance
from arion.memory.lifecycle import build_episode_from_task
from arion.memory.models import PlanningContext
from arion.memory.reflector import DeterministicReflector
from arion.observability.events import AuditEvent
from arion.state.models import PlanStep, StepStatus, Task, TaskStatus, utcnow

FIX_REF = "integration round 2026-12-03: guidance/deriver must not consume unverified or skipped success evidence (repro R-B1/R-B2)"


# --------------------------------------------------------------------------
# helpers — the REAL v1 pipeline: lifecycle -> reflector -> guidance ->
# deriver -> PlanningContext.digest (the exact chain the planner consumes)
# --------------------------------------------------------------------------

class _WriteSpec:
    resource_kind = "path"
    resource_param = "path"


class _StubRegistry:
    """Declares a resource param ONLY for filesystem.write/write (mirrors how
    a real CapabilityRegistry ActionSpec drives lifecycle.resources)."""

    def action_spec(self, capability, action):
        return _WriteSpec() if (capability == "filesystem.write" and action == "write") else None


def _task(task_id, description, steps, status=TaskStatus.COMPLETED, error=None):
    return Task(id=task_id, goal_id=f"goal-{task_id}", description=description,
                status=status, steps=steps, error=error, completed_at=utcnow())


def _chain(task, events, registry=None):
    """Run the real capture->reflect->guide->derive->digest chain."""
    episode = build_episode_from_task(task, events, registry=registry)
    reflection = DeterministicReflector().reflect(episode)
    guidance = DeterministicMemoryGuidance().build([episode], [reflection])
    beliefs = DeterministicBeliefDeriver().derive([episode], [reflection], guidance)
    ctx = PlanningContext(
        goal=task.description, episodes=[episode], reflections=[reflection],
        guidance=guidance,
        provenance={"episode_ids": [episode.episode_id],
                    "reflection_ids": [reflection.reflection_id],
                    "guidance_ids": [g.guidance_id for g in guidance]},
    )
    return episode, reflection, guidance, beliefs, ctx.digest()


def _unverified_success_task():
    """Step SUCCEEDED with NO verification policy (the non-mutating read path
    allows this; engine.py resolves requested=None and executes)."""
    step = PlanStep(index=0, intent="persist service config",
                    capability="filesystem.write", action="write",
                    scope="filesystem:write", status=StepStatus.SUCCEEDED,
                    params={"path": "/etc/app/config"}, verification=None)
    return _task("task-fs", "persist service config", [step])


def _skipped_work_task():
    """One verified-ish read step + one SKIPPED mutation; engine semantics:
    'every step handled -> terminal COMPLETED' (skipped counts as handled)."""
    s0 = PlanStep(index=0, intent="check docs", capability="search.web",
                  action="search", scope="search:read",
                  status=StepStatus.SUCCEEDED, params={"query": "config"},
                  verification=None)
    s1 = PlanStep(index=1, intent="persist config", capability="filesystem.write",
                  action="write", scope="filesystem:write",
                  status=StepStatus.SKIPPED, params={"path": "/etc/app/config"},
                  verification=None, skipped_reason="guidance: no safe alternative")
    return _task("task-sk", "check docs then persist config", [s0, s1])


# --------------------------------------------------------------------------
# POSITIVE CONTROLS — v1 behavior that is already sound; must stay green
# --------------------------------------------------------------------------

def test_denied_work_produces_avoid_guidance_never_prefer():
    denied = AuditEvent(kind="permission.denied", task_id="task-d", success=False,
                        detail={"scope": "filesystem:write", "resource_kind": "path",
                                "resource": "/etc/app/config", "reason": "not permitted"})
    task = _task("task-d", "persist config (denied)",
                 [PlanStep(index=0, intent="persist", capability="filesystem.write",
                           action="write", scope="filesystem:write",
                           params={"path": "/etc/app/config"},
                           status=StepStatus.FAILED, error="denied")],
                 status=TaskStatus.FAILED, error="denied")
    episode, _refl, guidance, beliefs, _digest = _chain(task, [denied], registry=_StubRegistry())
    assert episode.outcome == "denied"
    assert guidance and all(g.category == "avoid" for g in guidance)
    assert any("not permitted" in b.statement for b in beliefs)
    assert not any(g.category == "prefer" for g in guidance)


def test_failed_work_produces_avoid_guidance_never_prefer():
    task = _task("task-f", "fetch remote (failed)",
                 [PlanStep(index=0, intent="fetch", capability="http.get", action="get",
                           scope="http:get", params={"url": "https://example.invalid/x"},
                           status=StepStatus.FAILED, error="timeout")],
                 status=TaskStatus.FAILED, error="timeout")
    _episode, _refl, guidance, _beliefs, _digest = _chain(task, [])
    assert guidance and all(g.category == "avoid" for g in guidance)
    assert not any(g.category == "prefer" for g in guidance)


def test_skipped_steps_never_enter_verification_passed():
    episode, _refl, _g, _b, _d = _chain(_skipped_work_task(), [], registry=_StubRegistry())
    assert 1 not in episode.verification["passed"]
    assert episode.verification["failed"] == []


def test_unverifiable_steps_are_recorded_faithfully_in_the_episode():
    """The engine/lifecycle layer DOES record the danger marker (ADR-060 D9);
    the defect is purely in downstream consumption (the gates below)."""
    episode, _refl, _g, _b, _d = _chain(_unverified_success_task(), [], registry=_StubRegistry())
    assert episode.outcome == "completed"
    assert episode.verification["unverifiable"] == [0]
    assert episode.verification["policies"]["0"] is None


def test_guidance_and_beliefs_carry_no_authority_fields():
    """Firewall invariant (S1/P1) extended to the full chain: nothing produced
    here may carry authority-bearing keys (reflection FORBIDDEN_FIELDS doctrine)."""
    episode, _refl, guidance, beliefs, digest = _chain(_unverified_success_task(), [], registry=_StubRegistry())
    forbidden = {"scope", "permissions", "actor", "grant", "approve", "authorization",
                 "allowed", "policy", "boundary", "register"}
    for g in guidance:
        assert not (set(g.to_dict()) & forbidden)
    for b in beliefs:
        assert not (set(b.to_dict()) & forbidden)
        assert set(b.provenance) <= {"episode_ids", "reflection_ids", "guidance_ids",
                                     "consolidation_ids"}
    assert "provenance" in digest  # provenance IDs survive into the model-visible digest


# --------------------------------------------------------------------------
# DESIRED-INVARIANT GATES — strict-xfail: RED against v1 by design; when the
# fix lands they XPASS and strict mode forces marker removal (PR #21 convention)
# --------------------------------------------------------------------------

@pytest.mark.xfail(strict=True, reason=FIX_REF)
def test_gate_unverified_success_must_not_produce_prefer_guidance():
    """Unverified success must never be offered as 'prior success'.
    v1 (repro R-B1): prefer filesystem.write/write reason='prior success'."""
    _ep, _refl, guidance, _beliefs, _digest = _chain(_unverified_success_task(), [],
                                                     registry=_StubRegistry())
    assert not any(g.category == "prefer" for g in guidance), (
        "prefer guidance derived from a step recorded as unverifiable")


@pytest.mark.xfail(strict=True, reason=FIX_REF)
def test_gate_unverified_success_must_not_produce_achievable_beliefs():
    """Durable knowledge must not assert achievability from unverified evidence.
    v1 (repro R-B1): semantic '...is achievable' (0.675) + procedural lesson
    (0.9), both retained append-only in SQLite and re-read by strategy
    selection (engine passes list_beliefs into StrategySelector)."""
    _ep, _refl, _guidance, beliefs, _digest = _chain(_unverified_success_task(), [],
                                                     registry=_StubRegistry())
    assert not any("achievable" in b.statement for b in beliefs), (
        "achievable belief derived from unverifiable-only evidence")


@pytest.mark.xfail(strict=True, reason=FIX_REF)
def test_gate_skipped_resource_must_not_be_presented_as_prior_success():
    """A SKIPPED (never-executed) resource must never become 'prior success'.
    v1 (repro R-B2): guidance fallback `_first_resource` does not filter on
    status -> prefer filesystem.write/write resource='/etc/app/config'
    reason='prior success' + retained 'achievable' belief for the skipped
    mutation."""
    task = _skipped_work_task()
    episode, _refl, guidance, beliefs, _digest = _chain(task, [], registry=_StubRegistry())
    skipped_resources = {r["resource"] for r in episode.resources
                         if r.get("status") == "skipped"}
    assert skipped_resources, "test fixture must actually contain a skipped resource"
    offending = [g for g in guidance
                 if g.category == "prefer" and g.resource in skipped_resources]
    assert not offending, (
        f"prefer guidance cites skipped resources {[g.resource for g in offending]}")
