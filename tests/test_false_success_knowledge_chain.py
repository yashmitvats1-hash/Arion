"""PERMANENT end-to-end regression gate: false success must not become knowledge.

Agent-17 central integration round. Independently reproduced on baseline
``8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`` via
``scripts/audit_false_success_chain.py`` (evidence:
``docs/evidence/false-success-chain.json``).

WHY THIS FILE EXISTS
--------------------
Arion can currently complete a task whose intended outcome never happened,
derive a high-confidence "is achievable" belief from it, persist that belief,
and let a LATER goal's planning consume it. That is the difference between a
bug (one wrong answer) and a reliability defect (a wrong answer that becomes
durable knowledge and steers future decisions).

The chain under test, end to end:

    goal -> plan -> execute/skip -> verify -> task status -> episode
         -> reflection -> belief -> guidance -> NEXT goal's strategy

SCOPE AND THE DELIBERATE NON-CONFLICT
-------------------------------------
``tests/test_step_skipped.py::test_all_steps_skipped_completes_with_audit``
pins all-skipped -> ``TaskStatus.COMPLETED`` as INTENDED behaviour: a task whose
steps were all deliberately skipped must reach a terminal state rather than
dangle in 'planned'. This file does NOT contradict that, and does not assert
that an all-skipped task must be FAILED.

The invariant asserted here is strictly about the KNOWLEDGE layer, one level up:

    reaching a terminal task status is not evidence that the goal was achieved.

A task may legitimately be COMPLETED-as-scheduler-state while its outcome is
unachieved. What must never happen is that this scheduler state is laundered
into "validated success" and then into durable, decision-steering knowledge.
Both suites can therefore pass simultaneously; the fix belongs in
``episode_outcome_for`` / the reflector / the deriver, NOT in the engine's
terminal-state rule.

TEST STRUCTURE
--------------
* ``TestControls`` - positive controls that PASS today. They prove the harness
  can observe success and denial correctly, so an xfail below is a real defect
  and not a broken probe. A regression gate without controls is worthless.
* ``TestDesiredInvariant`` - the desired safety invariant, marked
  ``xfail(strict=True)``. Each currently-failing case is a CONFIRMED defect.
  Strict means: when someone fixes the defect, the test XPASSes and the suite
  FAILS, forcing the marker to be removed deliberately. The gate cannot rot
  into a permanently-ignored skip.

Run:
    .venv/bin/python -m pytest tests/test_false_success_knowledge_chain.py -o addopts="" -q
"""

from __future__ import annotations

import pytest

from arion.bootstrap import build_engine
from arion.capabilities.http import FakeTransport, HttpResponse, UrlBoundary
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.state.models import PlanStep, StepStatus, TaskStatus, VerificationPolicy

FS = "filesystem:path"

# A belief/guidance assertion of "validated success". These are the exact
# strings the production reflector/deriver emit for a successful episode.
_SUCCESS_MARKERS = ("is achievable", "achievable with the current capability set")


def _beliefs(engine):
    if engine.cognition is None:
        return []
    return engine.cognition.cognition.list_beliefs(limit=200)


def _asserts_success(statement: str) -> bool:
    return any(marker in statement for marker in _SUCCESS_MARKERS)


def _success_beliefs(engine) -> list[str]:
    return [b.statement for b in _beliefs(engine) if _asserts_success(b.statement)]


def _episodes_for(engine, task_id: str):
    return [e for e in engine.memory.list_recent(limit=50) if e.task_id == task_id]


def _reflections_for(engine, task_id: str):
    ids = {e.episode_id for e in _episodes_for(engine, task_id)}
    return [r for r in engine.memory.list_recent_reflections(limit=50) if r.episode_id in ids]


def _events(engine, task_id: str):
    return engine.storage.list_events(task_id)


def _count(engine, task_id: str, kind: str) -> int:
    return sum(1 for e in _events(engine, task_id) if e.kind == kind)


# --------------------------------------------------------------------------- #
# Scenario builders - each returns (engine, task_id, sandbox) and MUST be
# shut down by the caller. They drive the real composition root.
# --------------------------------------------------------------------------- #


def _scenario_unsupported_mutation(tmp_path):
    """Rename intent planned as a read; the rename never happens (F01)."""
    sandbox = tmp_path / "s1"
    sandbox.mkdir(parents=True, exist_ok=True)
    (sandbox / "source.txt").write_text("ORIGINAL\n", encoding="utf-8")
    engine = build_engine(tmp_path / "s1.db", sandbox)
    task = engine.execute_goal("rename source.txt to target.txt")
    return engine, task.id, sandbox


def _scenario_memory_skip(tmp_path):
    """Failed read -> 'avoid' guidance -> step SKIPPED -> goal COMPLETED with
    zero capability executions in the completing cycle (F03)."""
    sandbox = tmp_path / "s2"
    sandbox.mkdir(parents=True, exist_ok=True)
    (sandbox / "README.md").write_text("# repo\n", encoding="utf-8")
    engine = build_engine(tmp_path / "s2.db", sandbox)
    goal = engine.goal_manager.create_goal("read notes.txt")
    for _ in range(4):
        engine.run_goal(goal.id, max_replans=1)
        if engine.goal_manager.get_goal(goal.id).status_value in (
            "completed", "failed", "blocked", "cancelled",
        ):
            break
    tasks = engine.goal_manager.task_history(goal.id)
    last = tasks[-1]
    task_id = last.id if hasattr(last, "id") else last["task_id"]
    return engine, task_id, sandbox


def _scenario_http_500(tmp_path):
    """HTTP 500 satisfies schema_keys ['status','body'] (F04)."""
    sandbox = tmp_path / "s3"
    sandbox.mkdir(parents=True, exist_ok=True)
    url = "https://example.invalid/status"
    transport = FakeTransport({url: HttpResponse(status=500, body="upstream failure")})
    engine = build_engine(
        tmp_path / "s3.db", sandbox,
        policy=ResourcePolicy(
            allowed_scopes={"filesystem:read", "git:read", "http:get"},
            boundaries={FS: RelativePathBoundary(), "url": UrlBoundary({"https://example.invalid"})},
        ),
    )
    engine.registry.get("http.get").transport = transport
    task = engine.execute_goal(f"fetch {url}")
    return engine, task.id, sandbox


def _scenario_denied_write(tmp_path):
    """POSITIVE CONTROL: a real authorization denial through ResourcePolicy."""
    sandbox = tmp_path / "s4"
    sandbox.mkdir(parents=True, exist_ok=True)
    engine = build_engine(tmp_path / "s4.db", sandbox)
    goal = engine.submit_goal("write report.txt")
    task = engine.create_task(goal)
    task.steps = [PlanStep(
        index=0, intent="write", capability="filesystem.write", action="write",
        scope="filesystem:write", params={"path": "report.txt", "content": "x"},
        verification=VerificationPolicy("exists"),
    )]
    engine.storage.save_task(task)
    engine.run_task(task.id)
    return engine, task.id, sandbox


def _scenario_unverified(tmp_path):
    """SUCCEEDED step where NOTHING established the outcome. ADR-060 D9 records
    this as `unverifiable`; constructed terminal state, real _record_memory."""
    sandbox = tmp_path / "s5"
    sandbox.mkdir(parents=True, exist_ok=True)
    (sandbox / "README.md").write_text("# repo\n", encoding="utf-8")
    engine = build_engine(tmp_path / "s5.db", sandbox)
    goal = engine.submit_goal("read README.md")
    task = engine.create_task(goal)
    task.steps = [PlanStep(
        index=0, intent="read", capability="filesystem.read", action="read",
        scope="filesystem:read", params={"path": "README.md"},
        verification=VerificationPolicy(policy="", args={}),
    )]
    task.steps[0].status = StepStatus.SUCCEEDED
    task.steps[0].result = {"content": "# repo\n"}
    task.status = TaskStatus.COMPLETED
    engine.storage.save_task(task)
    engine._record_memory(task)
    return engine, task.id, sandbox


# --------------------------------------------------------------------------- #
# Controls - these PASS today and must keep passing.
# --------------------------------------------------------------------------- #


class TestControls:
    """Prove the harness observes reality correctly.

    Without these, an xfail could simply mean the probe is broken. Each control
    asserts something the CURRENT implementation gets right.
    """

    def test_denied_write_never_executes_and_never_claims_success(self, tmp_path):
        """The authorization boundary holds end to end: no file, no execution,
        a 'denied' episode, and NO 'achievable' belief."""
        engine, task_id, sandbox = _scenario_denied_write(tmp_path)
        try:
            task = engine.storage.load_task(task_id)
            assert task.status == TaskStatus.FAILED
            assert not (sandbox / "report.txt").exists(), "denied write reached the filesystem"
            assert _count(engine, task_id, "permission.denied") >= 1
            assert _count(engine, task_id, "capability.executed") == 0
            assert [e.outcome for e in _episodes_for(engine, task_id)] == ["denied"]
            assert _success_beliefs(engine) == [], (
                "a denied action produced a validated-success belief"
            )
        finally:
            engine.shutdown()

    def test_genuine_success_does_produce_success_knowledge(self, tmp_path):
        """The opposite control: a real, verified success MUST still be learned.

        This is what stops a 'fix' for the defects below from being implemented
        as blanket suppression of all success knowledge.
        """
        sandbox = tmp_path / "ok"
        sandbox.mkdir(parents=True, exist_ok=True)
        (sandbox / "README.md").write_text("# repo\n", encoding="utf-8")
        engine = build_engine(tmp_path / "ok.db", sandbox)
        try:
            task = engine.execute_goal("read README.md")
            assert task.status == TaskStatus.COMPLETED
            assert _count(engine, task.id, "capability.executed") == 1
            assert _count(engine, task.id, "verification.passed") == 1
            assert [e.outcome for e in _episodes_for(engine, task.id)] == ["completed"]
            assert _success_beliefs(engine), "a verified success was not learned"
        finally:
            engine.shutdown()

    def test_unverifiable_is_recorded_in_the_episode(self, tmp_path):
        """ADR-060 D9's recording layer works: the episode DOES flag index 0.

        The defect is downstream of this, which is why the fix belongs in the
        knowledge-derivation layer and not in the episode recorder.
        """
        engine, task_id, _ = _scenario_unverified(tmp_path)
        try:
            episodes = _episodes_for(engine, task_id)
            assert episodes, "no episode recorded"
            assert episodes[0].verification.get("unverifiable") == [0]
        finally:
            engine.shutdown()

    def test_skip_semantics_unchanged_terminal_completed(self, tmp_path):
        """Compatibility control for tests/test_step_skipped.py.

        All-skipped still reaches COMPLETED. This file asserts nothing that
        requires changing that rule; it constrains only what is LEARNED from it.
        """
        engine, task_id, _ = _scenario_memory_skip(tmp_path)
        try:
            task = engine.storage.load_task(task_id)
            assert task.status == TaskStatus.COMPLETED
            assert [s.status for s in task.steps] == [StepStatus.SKIPPED]
            assert _count(engine, task_id, "step.skipped") == 1
            assert _count(engine, task_id, "capability.executed") == 0
        finally:
            engine.shutdown()


# --------------------------------------------------------------------------- #
# The desired invariant - strict xfail gates for confirmed defects.
# --------------------------------------------------------------------------- #


_UNACHIEVED = [
    pytest.param(
        _scenario_unsupported_mutation, "F01",
        "rename planned as filesystem.read; target never created",
        id="F01-unsupported-mutation",
    ),
    pytest.param(
        _scenario_memory_skip, "F03",
        "memory-guided skip completes a goal with zero executions",
        id="F03-memory-skip-completion",
    ),
    pytest.param(
        _scenario_http_500, "F04",
        "HTTP 500 satisfies schema_keys ['status','body']",
        id="F04-http-500",
    ),
    pytest.param(
        _scenario_unverified, "D9-GAP",
        "episode records unverifiable=[0] but belief says achievable",
        id="D9-unverified-promoted",
    ),
]


class TestDesiredInvariant:
    """Skipped, denied, failed or unverified work must never become validated
    success or reliable knowledge.

    Every case below is a CONFIRMED, independently reproduced defect on baseline
    8e490ef. ``strict=True`` means a fix turns the suite RED until the marker is
    deliberately removed - the gate cannot silently rot.
    """

    @pytest.mark.xfail(
        strict=True,
        reason="CONFIRMED DEFECT: unachieved work is promoted to an 'achievable' "
               "belief. Fix belongs in episode_outcome_for / reflector / deriver, "
               "not in the engine terminal-state rule.",
    )
    @pytest.mark.parametrize("scenario,defect,description", _UNACHIEVED)
    def test_unachieved_work_never_yields_success_belief(
        self, tmp_path, scenario, defect, description
    ):
        engine, task_id, _ = scenario(tmp_path)
        try:
            assert _success_beliefs(engine) == [], (
                f"{defect}: {description} - produced validated-success knowledge: "
                f"{_success_beliefs(engine)}"
            )
        finally:
            engine.shutdown()

    @pytest.mark.xfail(
        strict=True,
        reason="CONFIRMED DEFECT: a completing cycle with ZERO capability "
               "executions records episode outcome 'completed'.",
    )
    def test_zero_execution_cycle_is_not_a_completed_outcome(self, tmp_path):
        engine, task_id, _ = _scenario_memory_skip(tmp_path)
        try:
            assert _count(engine, task_id, "capability.executed") == 0, (
                "precondition: this scenario must have zero executions"
            )
            outcomes = [e.outcome for e in _episodes_for(engine, task_id)]
            assert outcomes != ["completed"], (
                "a cycle that executed nothing was recorded as a completed outcome"
            )
        finally:
            engine.shutdown()

    @pytest.mark.xfail(
        strict=True,
        reason="CONFIRMED DEFECT: unverified success is reflected at 'high' "
               "confidence, indistinguishable from a verified success.",
    )
    def test_unverified_success_is_not_high_confidence(self, tmp_path):
        engine, task_id, _ = _scenario_unverified(tmp_path)
        try:
            reflections = _reflections_for(engine, task_id)
            assert reflections, "precondition: a reflection must exist"
            assert all(r.confidence != "high" for r in reflections), (
                "nothing established the outcome, yet the reflection is 'high' confidence"
            )
        finally:
            engine.shutdown()

    @pytest.mark.xfail(
        strict=True,
        reason="CONFIRMED DEFECT: an unachieved goal yields 'prefer' guidance, "
               "steering a future plan toward the action that did not work.",
    )
    def test_unachieved_work_does_not_yield_prefer_guidance(self, tmp_path):
        engine, task_id, _ = _scenario_unsupported_mutation(tmp_path)
        try:
            new_goal = engine.goal_manager.create_goal("rename source.txt to target.txt")
            new_task = engine.create_task(new_goal)
            ctx = engine._build_planning_context(new_task)
            assert ctx is not None, "precondition: planning context must be built"
            prefer = [g for g in (ctx.guidance or []) if g.category == "prefer"]
            assert prefer == [], (
                "a rename that never happened produced 'prefer' guidance: "
                f"{[(g.capability, g.action, g.resource) for g in prefer]}"
            )
        finally:
            engine.shutdown()

    @pytest.mark.xfail(
        strict=True,
        reason="CONFIRMED DEFECT: contradictory beliefs coexist as ACTIVE "
               "revisions - the same goal is both 'achievable' and 'failed', "
               "and the same action both 'achievable' and 'not permitted'.",
    )
    def test_contradictory_beliefs_do_not_coexist_active(self, tmp_path):
        """A knowledge base that holds P and not-P simultaneously cannot be
        reasoned over reliably, whichever one a consumer happens to read."""
        engine, task_id, _ = _scenario_memory_skip(tmp_path)
        try:
            statements = [b.statement for b in _beliefs(engine)]
            achievable_goals = {
                s for s in statements if "is achievable with the current capability set" in s
            }
            failed_goals = {s for s in statements if "failed and may need a different plan" in s}
            # Extract the quoted goal from each statement and intersect.
            def _goal_of(s: str) -> str:
                parts = s.split("'")
                return parts[1] if len(parts) > 2 else s

            both = {_goal_of(s) for s in achievable_goals} & {_goal_of(s) for s in failed_goals}
            assert not both, f"goal believed both achievable and failed: {sorted(both)}"
        finally:
            engine.shutdown()


# --------------------------------------------------------------------------- #
# Belief-correction invariant: a false belief must be correctable downward.
# --------------------------------------------------------------------------- #


class TestBeliefCorrection:
    def test_false_success_belief_can_be_corrected_downward(self, tmp_path):
        """``persist_belief`` only supersedes on STRICTLY HIGHER confidence.

        A false success recorded at 0.9 therefore cannot be displaced by later
        contradictory evidence at lower confidence. This test documents the
        ratchet as a CONTROL (it passes today) so that any future change to the
        supersession rule is a deliberate, visible decision.
        """
        from arion.cognition.models import Belief
        from arion.state.models import new_id, utcnow

        sandbox = tmp_path / "corr"
        sandbox.mkdir(parents=True, exist_ok=True)
        engine = build_engine(tmp_path / "corr.db", sandbox)
        try:
            store = engine.cognition.cognition
            statement = "Goal 'demo' is achievable with the current capability set."

            def _belief(confidence: float) -> Belief:
                return Belief(
                    belief_id=new_id("belief"), category="procedural",
                    statement=statement, confidence=confidence, importance=0.5,
                    provenance={}, source="deterministic", created_at=utcnow(),
                )

            store.persist_belief(_belief(0.9))
            result = store.persist_belief(_belief(0.4))
            active = [b for b in store.list_beliefs(limit=50) if b.statement == statement]
            assert len(active) == 1, "exactly one active revision per logical belief"
            assert active[0].confidence == 0.9, "lower-confidence evidence superseded a higher one"
            assert result.created is False, "lower-confidence observation must be adopted, not inserted"
        finally:
            engine.shutdown()
