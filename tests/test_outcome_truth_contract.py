"""PERMANENT Round 2.1 regression gate — canonical outcome truth.

Agent 17. Covers all twelve mandated cases (directive §5) through Arion's real
engine and memory pipeline, with memory ENABLED and DISABLED, plus restart and
subsequent-planning checks, plus the belief-dynamics assignment.

BASELINE
--------
``8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7``. Every ``xfail`` below is a defect
independently reproduced on that commit by
``scripts/audit_outcome_truth_matrix.py`` and
``scripts/audit_belief_dynamics.py`` (evidence in ``docs/evidence/``).

FREEZE COMPLIANCE
-----------------
No ``arion/`` module is modified. The proposed predicate lives in
``tests/outcome_contract_reference.py`` and is imported only by tests.

RELATIONSHIP TO EXISTING SUITES
-------------------------------
``tests/test_step_skipped.py`` pins all-skipped -> ``TaskStatus.COMPLETED`` as
intended scheduler behaviour. This file does NOT contradict it. The contract
separates *terminal state* from *achievement*: a task may be terminally
COMPLETED while its achievement is ``unachieved``. The gates here constrain
what may be CONCLUDED and LEARNED, not the engine's terminal-state rule.
``test_terminal_state_rule_is_unchanged`` locks that compatibility in.

GATE DISCIPLINE
---------------
``strict=True`` everywhere: when a defect is fixed the test XPASSes and the
suite goes RED until the marker is deliberately removed. Controls that pass
today prove the harness can observe success, so an xfail is a real defect and
not a broken probe.

Run:
    .venv/bin/python -m pytest tests/test_outcome_truth_contract.py -o addopts="" -q
    # diagnostic: show the real assertion behind every gate
    .venv/bin/python -m pytest tests/test_outcome_truth_contract.py -o addopts="" -q --runxfail
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from arion.bootstrap import build_engine
from arion.capabilities.http import FakeTransport, HttpResponse, UrlBoundary
from arion.capabilities.registry import CapabilityError
from arion.cognition.models import Belief
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.state.models import (
    PlanStep, StepStatus, TaskStatus, VerificationPolicy, new_id, utcnow,
)
from arion.state.recovery import MutationRecovery

from outcome_contract_reference import (
    Outcome, Requirement, StepEvidence, classify, collect_evidence,
    completion_verdict, may_auto_repeat, permission_denial_for,
    promotion_verdict, resolve_belief, result_failure_indicator,
)

FS = "filesystem:path"
PERMISSION_MARKER = "is not permitted by current policy"
ACHIEVABLE_MARKER = "is achievable"

# Reuse the twelve scenario builders from the probe so the test and the
# evidence script cannot drift apart.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.audit_outcome_truth_matrix import CASES, _observe  # noqa: E402


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #


def _run_case(name: str, tmp_path: Path, *, memory: bool):
    sub = tmp_path / f"{name}_mem{int(memory)}"
    sub.mkdir(parents=True, exist_ok=True)
    engine, task_id, next_goal, truth = CASES[name](sub, memory=memory)
    return engine, task_id, next_goal, truth


def _belief_statements(engine) -> list[str]:
    if engine.cognition is None:
        return []
    return [b.statement for b in engine.cognition.cognition.list_beliefs(limit=200)]


def _ev(index=0, *, status=StepStatus.SUCCEEDED, requirement=Requirement.REQUIRED,
        policy="schema_keys", executed=True, vpassed=True, vfailed=False,
        denied=False, in_doubt=False, retry_safe=True, failure_indicator=None,
        attempts=1) -> StepEvidence:
    return StepEvidence(
        index=index, capability="filesystem.read", action="read", resource="a.txt",
        status=status, requirement=requirement, verification_policy=policy,
        executed=executed, verification_passed=vpassed, verification_failed=vfailed,
        denied=denied, in_doubt=in_doubt, retry_safe=retry_safe, attempts=attempts,
        failure_indicator=failure_indicator,
    )


# --------------------------------------------------------------------------- #
# 1. The contract itself is coherent (these PASS: it is the specification)
# --------------------------------------------------------------------------- #


class TestContractReference:
    """The predicate must be internally consistent before it is proposed."""

    def test_verified_required_success_completes(self):
        v = completion_verdict([_ev()])
        assert v.completed and v.achievement == "achieved"

    def test_skipped_required_step_blocks_completion(self):
        v = completion_verdict([_ev(status=StepStatus.SKIPPED, executed=False, vpassed=False)])
        assert not v.completed and v.achievement == "unachieved"

    def test_partially_skipped_required_steps_are_partial_not_achieved(self):
        v = completion_verdict([
            _ev(0), _ev(1, status=StepStatus.SKIPPED, executed=False, vpassed=False),
        ])
        assert not v.completed and v.achievement == "partial"

    def test_optional_skip_does_not_block_required_success(self):
        """The contract must not over-block: optional work is genuinely optional."""
        v = completion_verdict([
            _ev(0),
            _ev(1, requirement=Requirement.OPTIONAL, status=StepStatus.SKIPPED,
                executed=False, vpassed=False),
        ])
        assert v.completed and v.achievement == "achieved"
        assert v.optional_total == 1

    def test_unverifiable_is_not_success(self):
        ev = _ev(policy="", vpassed=False)
        assert classify(ev) == Outcome.UNVERIFIABLE
        assert not completion_verdict([ev]).completed

    def test_denied_outranks_failed(self):
        ev = _ev(status=StepStatus.FAILED, denied=True, executed=False, vpassed=False)
        assert classify(ev) == Outcome.DENIED

    def test_in_doubt_outranks_everything(self):
        ev = _ev(in_doubt=True, denied=True)
        assert classify(ev) == Outcome.IN_DOUBT
        assert not may_auto_repeat(ev, Outcome.IN_DOUBT)

    def test_in_doubt_optional_step_still_blocks(self):
        v = completion_verdict([
            _ev(0), _ev(1, requirement=Requirement.OPTIONAL, in_doubt=True),
        ])
        assert not v.completed and v.achievement == "unknown"

    def test_shape_only_verification_cannot_outvote_failure_indicator(self):
        ev = _ev(failure_indicator="status=500")
        assert classify(ev) == Outcome.FAILED
        assert not completion_verdict([ev]).completed

    def test_failure_indicator_detection_is_typed_not_textual(self):
        assert result_failure_indicator({"status": 500, "body": "x"}) == "status=500"
        assert result_failure_indicator({"status": 200, "body": "error"}) is None
        assert result_failure_indicator({"ok": False}) == "ok=false"
        assert result_failure_indicator({"content": "error happened"}) is None
        assert result_failure_indicator(None) is None

    def test_not_run_is_distinct_from_skipped(self):
        assert classify(_ev(status=StepStatus.PENDING, executed=False, vpassed=False)) == Outcome.NOT_RUN
        assert classify(_ev(status=StepStatus.SKIPPED, executed=False, vpassed=False)) == Outcome.SKIPPED

    def test_empty_required_set_is_not_achievement(self):
        v = completion_verdict([])
        assert not v.completed and v.achievement == "unknown"

    def test_non_idempotent_executed_step_is_not_auto_repeated(self):
        ev = _ev(retry_safe=False, executed=True)
        assert not may_auto_repeat(ev, Outcome.FAILED)

    def test_promotion_requires_verified_required_success(self):
        for ev in (
            _ev(status=StepStatus.SKIPPED, executed=False, vpassed=False),
            _ev(policy="", vpassed=False),
            _ev(denied=True, executed=False, vpassed=False),
            _ev(in_doubt=True),
            _ev(failure_indicator="status=500"),
        ):
            p = promotion_verdict([ev])
            assert not p.positive_achievement, f"{classify(ev)} licensed positive knowledge"

    def test_confidence_is_capped_by_weakest_evidence(self):
        assert promotion_verdict([_ev()]).confidence_cap == 0.9
        assert promotion_verdict([_ev(in_doubt=True)]).confidence_cap == 0.2
        assert promotion_verdict([_ev(policy="", vpassed=False)]).confidence_cap == 0.4

    def test_contradicting_evidence_supersedes_downward(self):
        r = resolve_belief(0.9, 0.3, contradicts=True, incoming_licenses_success=False)
        assert r.action == "supersede" and r.confidence == 0.3

    def test_unlicensed_claim_cannot_raise_confidence(self):
        r = resolve_belief(0.4, 0.9, contradicts=False, incoming_licenses_success=False)
        assert r.action == "adopt" and r.confidence == 0.4


# --------------------------------------------------------------------------- #
# 2. Production controls - these PASS today and must keep passing
# --------------------------------------------------------------------------- #


class TestProductionControls:
    def test_terminal_state_rule_is_unchanged(self, tmp_path):
        """Compatibility with tests/test_step_skipped.py: all-skipped is terminal."""
        engine, task_id, _, _ = _run_case("01_all_required_skipped", tmp_path, memory=True)
        try:
            task = engine.storage.load_task(task_id)
            assert task.status == TaskStatus.COMPLETED
            assert all(s.status == StepStatus.SKIPPED for s in task.steps)
        finally:
            engine.shutdown()

    def test_genuine_denial_produces_scoped_permission_belief(self, tmp_path):
        engine, task_id, _, _ = _run_case("04_authorization_denied", tmp_path, memory=True)
        try:
            events = engine.storage.list_events(task_id)
            denial = permission_denial_for(events, "filesystem.write", "write", "report.txt")
            assert denial is not None, "a genuine denial must be observable as an event"
            assert any(PERMISSION_MARKER in s for s in _belief_statements(engine))
            assert not any(ACHIEVABLE_MARKER in s for s in _belief_statements(engine))
        finally:
            engine.shutdown()

    def test_denied_write_never_reaches_filesystem(self, tmp_path):
        engine, task_id, _, truth = _run_case("04_authorization_denied", tmp_path, memory=True)
        try:
            assert truth["report_exists"] is False
            events = engine.storage.list_events(task_id)
            assert not [e for e in events if e.kind == "capability.executed"]
        finally:
            engine.shutdown()

    def test_genuine_verified_success_is_learned(self, tmp_path):
        """The opposite control: a real success MUST still produce knowledge."""
        engine, task_id, _, _ = _run_case("12_later_success_validates", tmp_path, memory=True)
        try:
            r = _observe(engine, task_id)
            assert r["production"]["task_status"] == "completed"
            assert r["production"]["verification_passed"] >= 1
            assert r["contract"]["promotion"]["positive_achievement"] is True
            assert any(ACHIEVABLE_MARKER in s for s in _belief_statements(engine))
        finally:
            engine.shutdown()

    def test_optional_skip_does_not_block_production_completion(self, tmp_path):
        engine, task_id, _, _ = _run_case("03_optional_skipped_required_ok", tmp_path, memory=True)
        try:
            r = _observe(engine, task_id)
            assert r["production"]["task_status"] == "completed"
            assert r["contract"]["completion"]["completed"] is True
        finally:
            engine.shutdown()

    def test_memory_disabled_produces_no_beliefs(self, tmp_path):
        """With memory off the knowledge chain must be inert."""
        for name in ("01_all_required_skipped", "06_http_shape_ok_status_bad",
                     "09_in_doubt_mutation"):
            engine, task_id, _, _ = _run_case(name, tmp_path, memory=False)
            try:
                assert _belief_statements(engine) == [], f"{name} learned with memory off"
                assert engine.memory is None
            finally:
                engine.shutdown()

    def test_interrupted_before_execution_is_not_success(self, tmp_path):
        engine, task_id, _, _ = _run_case("08_interrupted_before_execution", tmp_path, memory=True)
        try:
            r = _observe(engine, task_id)
            assert r["production"]["task_status"] != "completed"
            assert r["production"]["capability_executions"] == 0
            assert r["contract"]["step_outcomes"]["0"] == "not_run"
        finally:
            engine.shutdown()


# --------------------------------------------------------------------------- #
# 3. Confirmed defects - the twelve-case matrix
# --------------------------------------------------------------------------- #


#: Cases where production claims COMPLETED but the contract says the requested
#: outcome was not established. Each is independently reproduced.
_FALSE_COMPLETION = [
    pytest.param("01_all_required_skipped", id="case01-all-required-skipped"),
    pytest.param("02_some_required_skipped", id="case02-some-required-skipped"),
    pytest.param("06_http_shape_ok_status_bad", id="case06-http-500"),
    pytest.param("07_unverifiable", id="case07-unverifiable"),
    pytest.param("09_in_doubt_mutation", id="case09-in-doubt-mutation"),
]


class TestFalseCompletionDefects:
    @pytest.mark.xfail(strict=True, reason=(
        "CONFIRMED: task reports COMPLETED although the requested outcome was "
        "not established. Fix: goal-completion predicate must require verified "
        "required-step satisfaction, not terminal state."))
    @pytest.mark.parametrize("case", _FALSE_COMPLETION)
    @pytest.mark.parametrize("memory", [True, False], ids=["memory_on", "memory_off"])
    def test_unestablished_outcome_is_not_completed(self, tmp_path, case, memory):
        engine, task_id, _, _ = _run_case(case, tmp_path, memory=memory)
        try:
            r = _observe(engine, task_id)
            assert not (
                r["production"]["task_status"] == "completed"
                and not r["contract"]["completion"]["completed"]
            ), (
                f"{case}: COMPLETED but achievement="
                f"{r['contract']['completion']['achievement']}, "
                f"blockers={r['contract']['completion']['blockers']}"
            )
        finally:
            engine.shutdown()

    @pytest.mark.xfail(strict=True, reason=(
        "CONFIRMED: unestablished work produces an 'is achievable' belief. "
        "Fix: knowledge-promotion predicate."))
    @pytest.mark.parametrize("case", _FALSE_COMPLETION)
    def test_unestablished_work_mints_no_positive_knowledge(self, tmp_path, case):
        engine, task_id, _, _ = _run_case(case, tmp_path, memory=True)
        try:
            r = _observe(engine, task_id)
            assert not (
                r["production"]["claims_achievable"]
                and not r["contract"]["promotion"]["positive_achievement"]
            ), f"{case}: positive knowledge from {r['contract']['step_outcomes']}"
        finally:
            engine.shutdown()

    @pytest.mark.xfail(strict=True, reason=(
        "CONFIRMED: a pre-existing FALSE success belief survives a real failure "
        "and keeps steering planning. Fix: contradiction handling / retraction."))
    def test_preexisting_false_guidance_does_not_survive_contradiction(self, tmp_path):
        engine, task_id, _, _ = _run_case("11_false_guidance_preexists", tmp_path, memory=True)
        try:
            statements = _belief_statements(engine)
            task = engine.storage.load_task(task_id)
            assert task.status == TaskStatus.FAILED, "precondition: the real attempt failed"
            assert not any("phantom.txt" in s and ACHIEVABLE_MARKER in s for s in statements), (
                "a fabricated success belief survived a genuine failure on the same target"
            )
        finally:
            engine.shutdown()


# --------------------------------------------------------------------------- #
# 4. Belief dynamics - Agent 17's specific assignment
# --------------------------------------------------------------------------- #


class TestBeliefDynamicsDefects:
    @pytest.mark.xfail(strict=True, reason=(
        "CONFIRMED DEFECT (deriver.py:73): ALL 'avoid' guidance becomes a "
        "permission belief, but 'avoid' is produced by ordinary failures too. "
        "A missing file is not an authorization decision."))
    def test_missing_file_does_not_create_permission_belief(self, tmp_path):
        engine, task_id, _, _ = _run_case("05_capability_fails", tmp_path, memory=True)
        try:
            events = engine.storage.list_events(task_id)
            denial = permission_denial_for(events, "filesystem.read", "read", "missing.txt")
            assert denial is None, "precondition: no authorization decision occurred"
            assert not any(PERMISSION_MARKER in s for s in _belief_statements(engine)), (
                "an execution failure was recorded as a permission belief"
            )
        finally:
            engine.shutdown()

    @pytest.mark.xfail(strict=True, reason=(
        "CONFIRMED DEFECT: a transport timeout becomes a permission belief. "
        "Only a genuine authorization decision may do that."))
    def test_network_timeout_does_not_create_permission_belief(self, tmp_path):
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
                            "url": UrlBoundary({"https://example.invalid"})},
            ),
        )
        try:
            engine.registry.get("http.get").transport = TimingOut()
            task = engine.execute_goal(f"fetch {url}")
            events = engine.storage.list_events(task.id)
            assert permission_denial_for(events, "http.get", "get", url) is None
            assert not any(PERMISSION_MARKER in s for s in _belief_statements(engine)), (
                "a timeout was recorded as a permission belief"
            )
        finally:
            engine.shutdown()

    @pytest.mark.xfail(strict=True, reason=(
        "CONFIRMED DEFECT: after a genuine success the stale 'not permitted' "
        "belief remains ACTIVE alongside 'is achievable'. P and not-P coexist."))
    def test_success_retracts_contradicting_permission_belief(self, tmp_path):
        engine, task_id, _, _ = _run_case("12_later_success_validates", tmp_path, memory=True)
        try:
            statements = _belief_statements(engine)
            achievable = any("late.txt" in s and ACHIEVABLE_MARKER in s for s in statements)
            not_permitted = any("late.txt" in s and PERMISSION_MARKER in s for s in statements)
            assert achievable, "precondition: the genuine success must be learned"
            assert not not_permitted, (
                "contradictory permission belief still active after verified success"
            )
        finally:
            engine.shutdown()

    def test_confidence_ratchet_blocks_downward_correction(self, tmp_path):
        """CONTROL (passes today): documents the ratchet so any change is visible.

        ``persist_belief`` supersedes only on STRICTLY HIGHER confidence, so a
        false belief at 0.9 cannot be displaced by weaker contradicting truth.
        """
        sb = tmp_path / "sb"; sb.mkdir(parents=True, exist_ok=True)
        engine = build_engine(tmp_path / "r.db", sb)
        try:
            store = engine.cognition.cognition
            statement = "filesystem.read/read on 'x.txt' is achievable"

            def _b(conf):
                return Belief(belief_id=new_id("belief"), category="semantic",
                              statement=statement, confidence=conf, importance=0.5,
                              provenance={}, source="deterministic", created_at=utcnow())

            store.persist_belief(_b(0.9))
            result = store.persist_belief(_b(0.3))
            active = [b for b in store.list_beliefs(limit=50) if b.statement == statement]
            assert len(active) == 1
            assert active[0].confidence == 0.9
            assert result.created is False
            # The contract's rule would instead supersede downward:
            assert resolve_belief(0.9, 0.3, contradicts=True,
                                  incoming_licenses_success=False).action == "supersede"
        finally:
            engine.shutdown()

    @pytest.mark.xfail(strict=True, reason=(
        "CONFIRMED DEFECT — THE OPERATIONAL COST: a stale false 'avoid' belief "
        "makes a later goal SKIP work that would now succeed, then report "
        "COMPLETED with zero executions. False knowledge measurably reduces "
        "capability."))
    def test_stale_false_belief_does_not_block_achievable_work(self, tmp_path):
        sb = tmp_path / "sb"; sb.mkdir(parents=True, exist_ok=True)
        engine = build_engine(tmp_path / "d.db", sb)
        try:
            g1 = engine.goal_manager.create_goal("read pending.txt")
            engine.run_goal(g1.id, max_replans=1)

            # The objective becomes genuinely achievable.
            (sb / "pending.txt").write_text("READY\n", encoding="utf-8")

            g2 = engine.goal_manager.create_goal("read pending.txt")
            engine.run_goal(g2.id, max_replans=1)
            rows = []
            for t in engine.goal_manager.task_history(g2.id):
                lt = engine.storage.load_task(t.id if hasattr(t, "id") else t["task_id"])
                ev = engine.storage.list_events(lt.id)
                rows.append((
                    sum(1 for x in ev if x.kind == "capability.executed"),
                    sum(1 for x in ev if x.kind == "step.skipped"),
                ))
            assert (sb / "pending.txt").exists(), "precondition: the file is readable now"
            assert not any(execs == 0 and skips > 0 for execs, skips in rows), (
                "a stale false belief caused achievable work to be skipped"
            )
        finally:
            engine.shutdown()


# --------------------------------------------------------------------------- #
# 5. Restart and subsequent-planning behaviour
# --------------------------------------------------------------------------- #


class TestRestartAndPlanning:
    def test_false_completion_survives_restart(self, tmp_path):
        """CONTROL: the false COMPLETED state is durable, not a transient display.

        This is why the defect matters: a restart does not clear it.
        """
        engine, task_id, _, _ = _run_case("01_all_required_skipped", tmp_path, memory=True)
        case_dir = tmp_path / "01_all_required_skipped_mem1"
        db, sb = case_dir / "c1.db", case_dir / "c1"
        assert db.exists(), "precondition: the case database must exist"
        engine.shutdown()

        reopened = build_engine(db, sb)
        try:
            task = reopened.storage.load_task(task_id)
            assert task.status == TaskStatus.COMPLETED, "false completion must persist"
            assert all(s.status == StepStatus.SKIPPED for s in task.steps)
            episodes = [e for e in reopened.memory.list_recent(limit=50) if e.task_id == task_id]
            assert [e.outcome for e in episodes] == ["completed"]
        finally:
            reopened.shutdown()

    @pytest.mark.xfail(strict=True, reason=(
        "CONFIRMED: after restart the false 'completed' episode still yields "
        "positive achievement knowledge for work that never executed."))
    def test_restarted_false_episode_yields_no_positive_knowledge(self, tmp_path):
        engine, task_id, _, _ = _run_case("01_all_required_skipped", tmp_path, memory=True)
        case_dir = tmp_path / "01_all_required_skipped_mem1"
        db, sb = case_dir / "c1.db", case_dir / "c1"
        assert db.exists(), "precondition: the case database must exist"
        engine.shutdown()

        reopened = build_engine(db, sb)
        try:
            statements = _belief_statements(reopened)
            assert not any(ACHIEVABLE_MARKER in s for s in statements), (
                "durable false success knowledge survived a restart"
            )
        finally:
            reopened.shutdown()

    @pytest.mark.xfail(strict=True, reason=(
        "CONFIRMED: an in-doubt mutation is reported COMPLETED and would be "
        "eligible for automatic repetition after restart."))
    def test_in_doubt_mutation_blocks_completion_after_restart(self, tmp_path):
        engine, task_id, _, _ = _run_case("09_in_doubt_mutation", tmp_path, memory=True)
        try:
            recoveries = engine.recovery_store.list_recoveries(task_id=task_id)
            assert recoveries, "precondition: an open recovery requirement exists"
            task = engine.storage.load_task(task_id)
            assert task.status != TaskStatus.COMPLETED, (
                "a task with an ambiguous non-idempotent mutation reported COMPLETED"
            )
        finally:
            engine.shutdown()

    def test_subsequent_planning_consumes_the_knowledge(self, tmp_path):
        """CONTROL: proves the chain reaches a LATER decision, so the gates above
        are about real operational behaviour and not just stored text."""
        engine, task_id, next_goal, _ = _run_case("01_all_required_skipped", tmp_path, memory=True)
        try:
            r = _observe(engine, task_id, next_goal=next_goal)
            planning = r.get("subsequent_planning")
            assert planning is not None, "a later goal must build a planning context"
            assert "next_strategy" in planning
            assert isinstance(planning["guidance"], list)
        finally:
            engine.shutdown()
