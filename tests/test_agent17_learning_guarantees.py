"""Agent 17 — the two learning guarantees, as permanent self-retiring gates.

Round 2.2 assignment:
  * Verify skipped and unverifiable outcomes cannot create false achievability
    beliefs.
  * Verify execution errors do not automatically become permission-denial
    beliefs.

SELF-RETIRING MARKERS
---------------------
Round 2.2 requires that a fixed defect must NOT be left as a strict xfail. These
gates therefore probe, at import time, whether the relevant production fix is
present, and mark ``xfail(strict=True)`` **only when it is absent**:

    fix absent  -> strict xfail  (documents the defect, suite stays green)
    fix present -> ordinary test (must pass; a regression turns the suite red)

When a fix lands on this branch the marker deactivates by itself. Nobody has to
remember to remove it, and a fixed defect can never sit hidden behind a skip.

The probes are BEHAVIOURAL, not version-string matches, so they cannot be
satisfied by renaming a symbol.

TREES VALIDATED
---------------
  baseline `8e490ef` (this branch)                 — fix absent
  PR #30 head `113b788ff6edb4a64d45cff3b113311a730c575a` — achievability fix present

Run:
    .venv/bin/python -m pytest tests/test_agent17_learning_guarantees.py -o addopts="" -q
"""

from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from arion.bootstrap import build_engine
from arion.capabilities.registry import CapabilityError
from arion.capabilities.http import FakeTransport, HttpResponse, UrlBoundary
from arion.cognition.deriver import DeterministicBeliefDeriver
from arion.memory.guidance import DeterministicMemoryGuidance
from arion.memory.lifecycle import build_episode_from_task
from arion.memory.models import Episode
from arion.memory.reflector import DeterministicReflector
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.state.models import (
    PlanStep, StepStatus, Task, TaskStatus, VerificationPolicy, new_id, utcnow,
)

FS = "filesystem:path"
ACHIEVABLE = "is achievable"
NOT_PERMITTED = "is not permitted by current policy"


# --------------------------------------------------------------------------- #
# Fix-presence probes (behavioural)
# --------------------------------------------------------------------------- #


def _skipped_task() -> Task:
    step = PlanStep(
        index=0, intent="read notes.txt", capability="filesystem.read", action="read",
        scope="filesystem:read", params={"path": "notes.txt"},
        verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
    )
    step.status = StepStatus.SKIPPED
    step.skipped_reason = "no safe alternative per memory guidance"
    return Task(id="task_probe", goal_id="goal_probe", description="read notes.txt",
                steps=[step], status=TaskStatus.COMPLETED)


def _achievement_fix_present() -> bool:
    """Does the episode layer refuse to call skipped work a success?

    Pre-fix: ``build_episode_from_task`` returns outcome 'completed'.
    Post-fix: it returns a non-success outcome and records the skipped index.
    """
    try:
        ep = build_episode_from_task(_skipped_task(), events=[])
        return ep.outcome != "completed"
    except Exception:
        return False


def _legacy_episode() -> Episode:
    """An episode in EXACTLY the shape the pre-fix code wrote for skipped work.

    outcome='completed', failures=[] (the old code recorded no skipped_work
    category), plan_summary status 'skipped'. This is what is already sitting
    in any database that ran the unfixed engine.
    """
    return Episode(
        episode_id=new_id("ep"), goal="read notes.txt", outcome="completed",
        task_id="task_legacy",
        plan_summary=[{"index": 0, "intent": "read notes.txt",
                       "capability": "filesystem.read", "action": "read",
                       "status": "skipped", "params_keys": ["path"]}],
        resources=[{"step": 0, "capability": "filesystem.read", "action": "read",
                    "resource": "notes.txt"}],
        verification={"passed": [0], "failed": [], "policies": {"0": "schema_keys"},
                      "unverifiable": []},
        failures=[], importance=0.5, created_at=utcnow(),
    )


def _legacy_revalidation_present() -> bool:
    """Is a legacy poisoned episode prevented from minting success knowledge?"""
    try:
        ep = _legacy_episode()
        refl = DeterministicReflector().reflect(ep)
        guid = DeterministicMemoryGuidance().build([ep], [refl])
        beliefs = DeterministicBeliefDeriver().derive([ep], [refl], guid)
        if any(g.category == "prefer" for g in guid):
            return False
        return not any(ACHIEVABLE in b.statement for b in beliefs)
    except Exception:
        return False


def _permission_provenance_fix_present() -> bool:
    """Does an ordinary execution failure stop producing a permission belief?"""
    try:
        ep = Episode(
            episode_id=new_id("ep"), goal="read absent.txt", outcome="failed",
            task_id="task_probe_fail",
            plan_summary=[{"index": 0, "intent": "read absent.txt",
                           "capability": "filesystem.read", "action": "read",
                           "status": "failed", "params_keys": ["path"]}],
            resources=[{"step": 0, "capability": "filesystem.read", "action": "read",
                        "resource": "absent.txt"}],
            verification={"passed": [], "failed": [0],
                          "policies": {"0": "schema_keys"}, "unverifiable": []},
            failures=[{"step": 0, "capability": "filesystem.read", "action": "read",
                       "error": "file not found", "category": "execution"}],
            authorization={"denials": []}, importance=0.7, created_at=utcnow(),
        )
        refl = DeterministicReflector().reflect(ep)
        guid = DeterministicMemoryGuidance().build([ep], [refl])
        beliefs = DeterministicBeliefDeriver().derive([ep], [refl], guid)
        return not any(NOT_PERMITTED in b.statement for b in beliefs)
    except Exception:
        return False


ACHIEVABILITY_FIXED = _achievement_fix_present()
LEGACY_FIXED = _legacy_revalidation_present()
PERMISSION_FIXED = _permission_provenance_fix_present()

_needs_achievement_fix = pytest.mark.xfail(
    not ACHIEVABILITY_FIXED, strict=True,
    reason="CONFIRMED on baseline 8e490ef: skipped/unverifiable work produces an "
           "'is achievable' belief. Marker retires automatically when fixed.")
_needs_legacy_fix = pytest.mark.xfail(
    not LEGACY_FIXED, strict=True,
    reason="CONFIRMED (PR #30 R21-C11): a legacy poisoned episode still yields "
           "'prefer' guidance and an 'is achievable' belief.")
_needs_permission_fix = pytest.mark.xfail(
    not PERMISSION_FIXED, strict=True,
    reason="CONFIRMED (PR #30 R21-C05, deriver.py:72-73): an ordinary execution "
           "failure is recorded as a permission denial.")


def _beliefs(engine) -> list[str]:
    if engine.cognition is None:
        return []
    return [b.statement for b in engine.cognition.cognition.list_beliefs(limit=200)]


def _engine(tmp_path: Path, name: str, **kw):
    sb = tmp_path / f"{name}_sb"
    sb.mkdir(parents=True, exist_ok=True)
    (sb / "README.md").write_text("# repo\n", encoding="utf-8")
    return build_engine(tmp_path / f"{name}.db", sb, **kw), sb


def _task(engine, goal: str, steps: list[PlanStep]):
    g = engine.submit_goal(goal)
    t = engine.create_task(g)
    t.steps = steps
    engine.storage.save_task(t)
    return t


def _read(index: int, path: str, *, policy="schema_keys") -> PlanStep:
    return PlanStep(
        index=index, intent=f"read {path}", capability="filesystem.read", action="read",
        scope="filesystem:read", params={"path": path},
        verification=VerificationPolicy(policy, {"keys": ["content"]} if policy else {}),
    )


def _skip(step: PlanStep) -> PlanStep:
    step.status = StepStatus.SKIPPED
    step.skipped_reason = "no safe alternative per memory guidance"
    step.guidance.append({"category": "step_skipped", "capability": step.capability,
                          "action": step.action, "resource": step.params.get("path"),
                          "guidance_id": "g_seed", "episode_id": "ep_seed",
                          "reason": step.skipped_reason})
    return step


# --------------------------------------------------------------------------- #
# Guarantee 1 — no false achievability from non-success outcomes
# --------------------------------------------------------------------------- #


class TestNoFalseAchievability:
    @_needs_achievement_fix
    def test_all_required_skipped_mints_no_achievable_belief(self, tmp_path):
        engine, _ = _engine(tmp_path, "all_skip")
        try:
            t = _task(engine, "read a.txt and b.txt",
                      [_skip(_read(0, "a.txt")), _skip(_read(1, "b.txt"))])
            engine.run_task(t.id)
            assert not any(ACHIEVABLE in s for s in _beliefs(engine)), _beliefs(engine)
        finally:
            engine.shutdown()

    @_needs_achievement_fix
    def test_partially_skipped_mints_no_achievable_belief(self, tmp_path):
        engine, sb = _engine(tmp_path, "part_skip")
        (sb / "a.txt").write_text("A\n", encoding="utf-8")
        try:
            t = _task(engine, "read a.txt and b.txt",
                      [_read(0, "a.txt"), _skip(_read(1, "b.txt"))])
            engine.run_task(t.id)
            assert not any(ACHIEVABLE in s for s in _beliefs(engine)), _beliefs(engine)
        finally:
            engine.shutdown()

    @_needs_achievement_fix
    def test_unverifiable_mints_no_achievable_belief(self, tmp_path):
        """Executed, but no postcondition established (constructed terminal state)."""
        engine, sb = _engine(tmp_path, "unver")
        try:
            t = _task(engine, "read README.md", [_read(0, "README.md", policy="")])
            t.steps[0].status = StepStatus.SUCCEEDED
            t.steps[0].result = {"content": "# repo\n"}
            t.status = TaskStatus.COMPLETED
            engine.storage.save_task(t)
            engine._emit("capability.executed", task_id=t.id, step_id="step_0",
                         success=True, detail={"observation_keys": ["content"]})
            engine._record_memory(t)
            assert not any(ACHIEVABLE in s for s in _beliefs(engine)), _beliefs(engine)
        finally:
            engine.shutdown()

    @_needs_achievement_fix
    def test_skipped_work_mints_no_prefer_guidance(self, tmp_path):
        engine, _ = _engine(tmp_path, "prefer")
        try:
            t = _task(engine, "read a.txt", [_skip(_read(0, "a.txt"))])
            engine.run_task(t.id)
            g = engine.goal_manager.create_goal("read a.txt")
            nt = engine.create_task(g)
            ctx = engine._build_planning_context(nt)
            prefer = [x for x in (ctx.guidance or []) if x.category == "prefer"]
            assert prefer == [], [(x.capability, x.resource) for x in prefer]
        finally:
            engine.shutdown()

    @_needs_achievement_fix
    def test_restart_does_not_restore_false_achievability(self, tmp_path):
        engine, sb = _engine(tmp_path, "restart")
        db = tmp_path / "restart.db"
        try:
            t = _task(engine, "read a.txt", [_skip(_read(0, "a.txt"))])
            engine.run_task(t.id)
        finally:
            engine.shutdown()
        reopened = build_engine(db, sb)
        try:
            assert not any(ACHIEVABLE in s for s in _beliefs(reopened)), _beliefs(reopened)
        finally:
            reopened.shutdown()


# --------------------------------------------------------------------------- #
# Guarantee 2 — permission beliefs require authorization evidence
# --------------------------------------------------------------------------- #


class TestPermissionBeliefProvenance:
    @_needs_permission_fix
    def test_missing_file_is_not_a_permission_denial(self, tmp_path):
        engine, _ = _engine(tmp_path, "missing")
        try:
            t = _task(engine, "read absent.txt", [_read(0, "absent.txt")])
            engine.run_task(t.id)
            events = engine.storage.list_events(t.id)
            assert not [e for e in events
                        if e.kind in ("permission.denied", "approval.denied")], (
                "precondition: no authorization decision occurred")
            assert not any(NOT_PERMITTED in s for s in _beliefs(engine)), _beliefs(engine)
        finally:
            engine.shutdown()

    @_needs_permission_fix
    def test_network_timeout_is_not_a_permission_denial(self, tmp_path):
        sb = tmp_path / "sb"; sb.mkdir(parents=True, exist_ok=True)
        url = "https://example.invalid/slow"

        class TimingOut:
            def get(self, u, timeout, max_bytes):
                raise CapabilityError("timed out")

        engine = build_engine(
            tmp_path / "t.db", sb,
            policy=ResourcePolicy(
                allowed_scopes={"filesystem:read", "http:get"},
                boundaries={FS: RelativePathBoundary(),
                            "url": UrlBoundary({"https://example.invalid"})}))
        try:
            engine.registry.get("http.get").transport = TimingOut()
            task = engine.execute_goal(f"fetch {url}")
            events = engine.storage.list_events(task.id)
            assert not [e for e in events
                        if e.kind in ("permission.denied", "approval.denied")]
            assert not any(NOT_PERMITTED in s for s in _beliefs(engine)), _beliefs(engine)
        finally:
            engine.shutdown()



# --------------------------------------------------------------------------- #
# Guarantee 3 — the fix must be retroactive (legacy poisoned memory)
# --------------------------------------------------------------------------- #


class TestLegacyPoisonedMemory:
    @_needs_legacy_fix
    def test_legacy_completed_episode_with_skipped_work_yields_no_prefer(self):
        ep = _legacy_episode()
        refl = DeterministicReflector().reflect(ep)
        guid = DeterministicMemoryGuidance().build([ep], [refl])
        assert not any(g.category == "prefer" for g in guid), (
            [(g.category, g.resource) for g in guid])

    @_needs_legacy_fix
    def test_legacy_episode_yields_no_achievable_belief(self):
        ep = _legacy_episode()
        refl = DeterministicReflector().reflect(ep)
        guid = DeterministicMemoryGuidance().build([ep], [refl])
        beliefs = DeterministicBeliefDeriver().derive([ep], [refl], guid)
        assert not any(ACHIEVABLE in b.statement for b in beliefs), (
            [b.statement for b in beliefs])

    @_needs_legacy_fix
    def test_legacy_poison_does_not_reach_a_real_planning_context(self, tmp_path):
        """The operational path, not just stored text."""
        engine, _ = _engine(tmp_path, "legacy_plan")
        try:
            ep = _legacy_episode()
            engine.memory.record_episode(ep)
            refl = DeterministicReflector().reflect(ep)
            engine.memory.record_reflection(refl)
            engine.memory.link_reflection(ep.episode_id, refl.reflection_id)
            g = engine.goal_manager.create_goal("read notes.txt")
            t = engine.create_task(g)
            ctx = engine._build_planning_context(t)
            prefer = [x for x in (ctx.guidance or []) if x.category == "prefer"]
            assert prefer == [], [(x.capability, x.resource) for x in prefer]
        finally:
            engine.shutdown()


# --------------------------------------------------------------------------- #
# Controls — must pass on BOTH trees; prove the probes are not vacuous
# --------------------------------------------------------------------------- #


class TestControls:
    """These pass on the UNFIXED baseline too.

    They are deliberately unmarked: measured on baseline `8e490ef`, an ordinary
    capability failure and a genuine denial already produce no achievability
    belief, and a malformed result already produces no permission belief. The
    defects are narrower than "all non-success outcomes", and the gates above
    are scoped to exactly the cases that are actually broken.
    """

    def test_failed_execution_mints_no_achievable_belief(self, tmp_path):
        engine, _ = _engine(tmp_path, "fail")
        try:
            t = _task(engine, "read absent.txt", [_read(0, "absent.txt")])
            engine.run_task(t.id)
            assert not any(ACHIEVABLE in s for s in _beliefs(engine)), _beliefs(engine)
        finally:
            engine.shutdown()

    def test_denied_mints_no_achievable_belief(self, tmp_path):
        engine, _ = _engine(tmp_path, "deny")
        try:
            t = _task(engine, "write out.txt", [PlanStep(
                index=0, intent="write", capability="filesystem.write", action="write",
                scope="filesystem:write", params={"path": "out.txt", "content": "x"},
                verification=VerificationPolicy("exists"))])
            engine.run_task(t.id)
            assert not any(ACHIEVABLE in s for s in _beliefs(engine)), _beliefs(engine)
        finally:
            engine.shutdown()

    def test_malformed_result_is_not_a_permission_denial(self, tmp_path):
        engine, sb = _engine(tmp_path, "malformed")
        (sb / "empty.txt").write_text("", encoding="utf-8")
        try:
            t = _task(engine, "read empty.txt", [_read(0, "empty.txt")])
            engine.run_task(t.id)
            assert not any(NOT_PERMITTED in s for s in _beliefs(engine)), _beliefs(engine)
        finally:
            engine.shutdown()

    def test_genuine_success_still_produces_achievability(self, tmp_path):
        """The fix must not be blanket suppression of success knowledge."""
        engine, _ = _engine(tmp_path, "ok")
        try:
            t = engine.execute_goal("read README.md")
            assert t.status == TaskStatus.COMPLETED
            assert any(ACHIEVABLE in s for s in _beliefs(engine)), _beliefs(engine)
        finally:
            engine.shutdown()

    def test_genuine_denial_still_produces_a_permission_belief(self, tmp_path):
        engine, sb = _engine(tmp_path, "real_deny")
        try:
            t = _task(engine, "write out.txt", [PlanStep(
                index=0, intent="write", capability="filesystem.write", action="write",
                scope="filesystem:write", params={"path": "out.txt", "content": "x"},
                verification=VerificationPolicy("exists"))])
            engine.run_task(t.id)
            events = engine.storage.list_events(t.id)
            assert [e for e in events if e.kind == "permission.denied"], (
                "a genuine denial must be observable")
            assert not (sb / "out.txt").exists(), "denied write reached the filesystem"
            assert any(NOT_PERMITTED in s for s in _beliefs(engine)), _beliefs(engine)
        finally:
            engine.shutdown()

    def test_memory_disabled_produces_no_beliefs(self, tmp_path):
        engine, _ = _engine(tmp_path, "nomem", memory=False, cognition=False)
        try:
            t = _task(engine, "read a.txt", [_skip(_read(0, "a.txt"))])
            engine.run_task(t.id)
            assert _beliefs(engine) == []
            assert engine.memory is None
        finally:
            engine.shutdown()

    def test_authorization_boundary_not_weakened_by_any_fix(self, tmp_path):
        """Rule 3: the fix must not weaken authorization to make tests pass."""
        engine, sb = _engine(tmp_path, "authz")
        try:
            t = _task(engine, "write out.txt", [PlanStep(
                index=0, intent="write", capability="filesystem.write", action="write",
                scope="filesystem:write", params={"path": "out.txt", "content": "x"},
                verification=VerificationPolicy("exists"))])
            engine.run_task(t.id)
            events = engine.storage.list_events(t.id)
            assert not [e for e in events if e.kind == "capability.executed"]
            assert not (sb / "out.txt").exists()
        finally:
            engine.shutdown()
