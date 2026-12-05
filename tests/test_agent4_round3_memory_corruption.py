"""Round 3 (Agent 4) — memory corruption, recovery, and promotion-invariant tests.

Test-only. No production code is changed (round-3 freeze, global rule 4).
Every gate is a CONFIRMED defect verified with --runxfail to fail for its
documented reason; each XPASSes the moment the assigned production fix
(Agent 6, round-3 phases 3/6) lands, at which point the marker is retired
per the established convention (never before — a strict xfail on a FIXED
defect is itself a false-green signal).

Scope (round-3 Agent 4 deliverable: "at least 25 memory corruption and
recovery test cases" — this file is the executable subset; the full
numbered specification lives in
``docs/agent-4-round3-memory-architecture.md`` §8):

  R3-M01  a task terminal-COMPLETED while a required step is durably
          RUNNING (the R22-C08 crash window) must not promote to a
          ``completed`` episode, ``prefer`` guidance, or an
          "is achievable" belief.  Memory-side twin of R22-C08; unfixed on
          baseline ``8e490ef`` AND on PR #30 head ``0b00b32`` (their own
          evidence file shows the completed episode + prefer + beliefs).
  R3-M02  promotion layers (reflector / guidance / deriver) must re-derive
          the outcome from step-level evidence, not trust the stored
          ``outcome`` field — a legacy row stored ``completed`` while its
          plan_summary shows a skipped required step must not teach
          success (contract 11 §3.1-E1 amendment).
  R3-M03  a later verified success on the same resource must correct a
          stale failure/denial-derived ``avoid`` belief without deleting
          history (contract 11 §3.4/§3.5; belief-level twin of R21-C12).
  R3-M04  ``prune()`` must not orphan the provenance of ACTIVE beliefs /
          consolidations (dangling episode ids with no tombstone or
          quarantine).
  R3-M05  one corrupt JSON cell must not poison retrieval of every other
          row (per-row quarantine; the engine's outer handler silently
          disables ALL planning memory — engine.py ``_build_planning_context``).
  R3-M06  a stored row with an unknown ``outcome`` value must be
          quarantined, not raise out of ``search_episodes``.

Positive controls (must pass on vulnerable baseline AND repaired tree —
they pin the healthy behavior the fixes must not break):
  * genuine verified success still promotes (prefer + achievable),
  * prune is fail-closed and importance-floor bounded,
  * belief lineage supersession is transactional and history-preserving,
  * the Episode model enforces its outcome/lifecycle vocabulary on load
    and tolerates schema evolution (missing/present ``skipped`` key).

Run:  .venv/bin/python -m pytest tests/test_agent4_round3_memory_corruption.py -v
Gates fail on baseline by design:  .venv/bin/python -m pytest <this file> --runxfail
"""

from __future__ import annotations

import pytest

from arion.cognition.deriver import DeterministicBeliefDeriver
from arion.cognition.models import Belief
from arion.cognition.store import SQLiteCognitiveStore
from arion.memory.guidance import DeterministicMemoryGuidance
from arion.memory.models import Episode
from arion.memory.reflector import DeterministicReflector
from arion.memory.store import SQLiteMemoryStore
from arion.memory.lifecycle import build_episode_from_task
from arion.state.models import (
    PlanStep,
    StepStatus,
    Task,
    TaskStatus,
    new_id,
)

# Registry of the unfixed defects pinned by this module (mirrors the
# convention used by the round-2.1/2.2 gate suites).
R3_UNFIXED_GATES = (
    "R3-M01-inflight-running-step-promotes-to-success",
    "R3-M02-promotion-trusts-stored-outcome-not-step-evidence",
    "R3-M03-stale-avoid-belief-not-corrected-by-later-success",
    "R3-M04-prune-orphans-active-belief-provenance",
    "R3-M05-corrupt-json-row-poisons-whole-retrieval",
    "R3-M06-unknown-outcome-row-raises-out-of-search",
    "R3-M07-cross-batch-belief-contradiction-stays-active",
)

FAR_FUTURE = "2999-01-01T00:00:00+00:00"


def _episode(**overrides) -> Episode:
    base = dict(
        episode_id=new_id("ep"),
        goal="probe goal",
        outcome="failed",
        task_id=None,
        goal_id=None,
    )
    base.update(overrides)
    return Episode(**base)


def _belief(statement: str, confidence: float, episode_ids: list[str]) -> Belief:
    return Belief(
        belief_id=new_id("belief"),
        category="semantic",
        statement=statement,
        confidence=confidence,
        importance=0.5,
        provenance={
            "episode_ids": list(episode_ids),
            "reflection_ids": [],
            "guidance_ids": [],
        },
    )


def _promote(episode: Episode):
    """The full production promotion chain: reflect -> guidance -> beliefs."""
    reflection = DeterministicReflector().reflect(episode)
    guidance = DeterministicMemoryGuidance().build([episode], [reflection])
    beliefs = DeterministicBeliefDeriver().derive([episode], [reflection], guidance)
    return reflection, guidance, beliefs


def _prefer_guidance(guidance):
    return [g for g in guidance if g.category == "prefer"]


def _achievable_beliefs(beliefs):
    """Positive achievable claims only.

    The invariant under test is "no positive achievable knowledge". A
    cautionary statement ("do not treat as proven achievable") is negative
    knowledge and must not match. The production positive claim is the
    semantic belief "... is achievable" (deriver._claim_for); strategy rule 4
    (capability_verified) consumes semantic beliefs only. Matching the
    positive-claim form keeps the baseline defect detectable (baseline emits
    the positive claim) without over-firing on explicit cautions.
    """
    return [
        b for b in beliefs
        if b.category == "semantic"
        and b.statement.rstrip().endswith("is achievable")
    ]


# ---------------------------------------------------------------------------
# Positive controls
# ---------------------------------------------------------------------------

def _registry_for_read():
    """A minimal capability registry that DECLARES the read action's
    resource, matching the production shape the candidate's resource-aware
    contract requires (build_episode_from_task only records `resources`
    when the registry declares resource_kind/resource_param)."""
    from arion.capabilities.registry import ActionSpec

    class _ReadRegistry:
        def action_spec(self, capability, action):
            if capability == "filesystem.read" and action == "read":
                return ActionSpec(
                    name="read", description="read a file",
                    required_scope="filesystem:read",
                    resource_kind="file", resource_param="path",
                )
            return None

    return _ReadRegistry()


def test_control_genuine_verified_success_promotes_normally():
    """A task that genuinely completed with verified work still teaches
    success — the fixes must not break the healthy promotion path."""
    task = Task(
        id="task_ok", goal_id="goal_ok", description="read the file",
        status=TaskStatus.COMPLETED,
        steps=[PlanStep(
            index=0, intent="read file", capability="filesystem.read",
            action="read", scope="filesystem:read", params={"path": "notes.txt"},
            status=StepStatus.SUCCEEDED, result={"content": "hello"}, attempts=1,
        )],
    )
    episode = build_episode_from_task(task, [], registry=_registry_for_read())
    assert episode.outcome == "completed"
    reflection, guidance, beliefs = _promote(episode)
    assert _prefer_guidance(guidance), "genuine success must still produce prefer"
    assert _achievable_beliefs(beliefs), "genuine success must still yield an achievable belief"


def test_control_prune_is_fail_closed_and_importance_bounded(tmp_path):
    """prune() requires explicit criteria, protects salient episodes under
    an importance floor, and dry_run deletes nothing (ADR-014 addendum)."""
    store = SQLiteMemoryStore(tmp_path / "memory.db")
    with pytest.raises(ValueError):
        store.prune()  # never silently delete: no criteria -> fail closed
    store.record_episode(_episode(
        episode_id="ep_high", goal="salient failure", outcome="failed",
        importance=0.9, task_id="task_high",
    ))
    removed = store.prune(older_than=FAR_FUTURE, keep_importance=0.6)
    assert removed == 0
    assert store.get_episode_by_task("task_high") is not None
    store.record_episode(_episode(
        episode_id="ep_low", goal="minor failure", outcome="failed",
        importance=0.1, task_id="task_low",
    ))
    assert store.prune(older_than=FAR_FUTURE, keep_importance=0.6, dry_run=True) == 1
    assert store.get_episode_by_task("task_low") is not None  # dry run removed nothing
    assert store.prune(older_than=FAR_FUTURE, keep_importance=0.6) == 1
    assert store.get_episode_by_task("task_low") is None
    assert store.get_episode_by_task("task_high") is not None  # salient memory protected


def test_control_belief_lineage_supersession_preserves_history(tmp_path):
    """persist_belief is the one transactional funnel: a strictly higher
    confidence revision of the SAME (category, statement) atomically
    supersedes the prior active revision (history preserved); equal/lower
    confidence is adopted without a new row."""
    cog = SQLiteCognitiveStore(tmp_path / "cog.db")
    stmt = "probe/get on 'a' is achievable"
    r1 = cog.persist_belief(_belief(stmt, 0.5, ["ep_x"]))
    assert r1.created and r1.belief.version == 1
    r2 = cog.persist_belief(_belief(stmt, 0.9, ["ep_y"]))
    assert r2.created and r2.belief.version == 2
    assert r2.superseded_ids == (r1.belief.belief_id,)
    r3 = cog.persist_belief(_belief(stmt, 0.6, ["ep_z"]))
    assert not r3.created  # adopted by the higher-confidence canonical row
    assert r3.belief.belief_id == r2.belief.belief_id
    active = [b for b in cog.list_beliefs() if b.statement == stmt]
    assert len(active) == 1 and active[0].confidence == 0.9
    everything = [b for b in cog.list_beliefs(include_superseded=True) if b.statement == stmt]
    assert len(everything) == 2  # history never deleted


def test_control_episode_model_enforces_vocabulary_and_tolerates_schema_evolution():
    """The Episode model enforces its outcome/lifecycle vocabulary on load
    (write-path safety) and tolerates both stored verification shapes
    (legacy without the ``skipped`` key, candidate with it)."""
    legacy = Episode.from_dict({
        "episode_id": "ep_legacy", "goal": "read notes", "outcome": "completed",
        "plan_summary": [{"index": 0, "status": "succeeded"}],
        "verification": {"passed": [0], "failed": [], "policies": {}, "unverifiable": []},
    })
    assert legacy.lifecycle == "recorded"  # default
    candidate = Episode.from_dict({
        "episode_id": "ep_cand", "goal": "read notes", "outcome": "completed",
        "verification": {"passed": [0], "skipped": [1], "failed": [], "policies": {},
                         "unverifiable": []},
    })
    assert candidate.verification["skipped"] == [1]
    with pytest.raises(ValueError):
        Episode.from_dict({"episode_id": "ep_bad", "goal": "g", "outcome": "teleported"})
    with pytest.raises(ValueError):
        Episode.from_dict({"episode_id": "ep_bad2", "goal": "g", "outcome": "failed",
                           "lifecycle": "quarantine"})


# ---------------------------------------------------------------------------
# Gates — confirmed defects, red by design until the assigned fix lands
# ---------------------------------------------------------------------------

@pytest.mark.xfail(strict=True, reason=(
    "R3-M01: task COMPLETED with a durably RUNNING step yields a 'completed' "
    "episode + prefer + achievable belief (R22-C08 memory side; unfixed on "
    "baseline 8e490ef and PR#30 0b00b32; docs/agent-4-round3-memory-architecture.md §5.1)"
))
def test_gate_inflight_running_step_cannot_promote_to_success():
    task = Task(
        id="task_inflight", goal_id="goal_inflight", description="probe both resources",
        status=TaskStatus.COMPLETED,
        steps=[
            PlanStep(index=0, intent="read fast", capability="filesystem.read",
                     action="read", scope="filesystem:read", params={"path": "fast.txt"},
                     status=StepStatus.SUCCEEDED, result={"content": "ok"}, attempts=1),
            PlanStep(index=1, intent="read slow", capability="filesystem.read",
                     action="read", scope="filesystem:read", params={"path": "slow.txt"},
                     status=StepStatus.RUNNING, attempts=1),
        ],
    )
    episode = build_episode_from_task(task, [], registry=None)
    _, guidance, beliefs = _promote(episode)
    promoted = (
        episode.outcome == "completed"
        and bool(_prefer_guidance(guidance) or _achievable_beliefs(beliefs))
    )
    assert not promoted, (
        f"in-flight step promoted: outcome={episode.outcome!r} "
        f"verification={episode.verification!r} "
        f"prefer={[ (g.capability, g.action, g.resource) for g in _prefer_guidance(guidance)]} "
        f"beliefs={[b.statement for b in _achievable_beliefs(beliefs)]}"
    )


@pytest.mark.xfail(strict=True, reason=(
    "R3-M02: promotion trusts the stored outcome field over step evidence — "
    "legacy 'completed' row with a skipped required step still teaches prefer + "
    "achievable (contract 11 §3.1-E1; docs/agent-4-round3-memory-architecture.md §5.2)"
))
def test_gate_promotion_must_rederive_outcome_from_step_evidence():
    legacy = Episode.from_dict({
        "episode_id": "ep_legacy_poison", "task_id": "task_legacy",
        "goal_id": "goal_legacy", "goal": "read notes then archive",
        "plan_summary": [
            {"index": 0, "intent": "read notes", "capability": "filesystem.read",
             "action": "read", "status": "succeeded", "params_keys": ["path"]},
            {"index": 1, "intent": "archive notes", "capability": "filesystem.write",
             "action": "write", "status": "skipped", "params_keys": ["path"]},
        ],
        "resources": [{"step": 1, "capability": "filesystem.write", "action": "write",
                       "resource_kind": "file", "resource": "archive.txt",
                       "resource_redacted": False, "status": "skipped"}],
        "outcome": "completed",
        # legacy stored shape: NO "skipped" key in verification
        "verification": {"passed": [0], "failed": [], "policies": {"0": "non_empty"},
                         "unverifiable": []},
        "failures": [], "authorization": {}, "recovery": {},
        "tags": ["filesystem.read", "outcome:completed"], "importance": 0.5,
    })
    assert legacy.outcome == "completed"  # the poisoned stored label
    _, guidance, beliefs = _promote(legacy)
    assert not _prefer_guidance(guidance), (
        f"legacy skipped-step episode promoted to prefer: "
        f"{[(g.capability, g.action, g.resource) for g in _prefer_guidance(guidance)]}"
    )
    assert not _achievable_beliefs(beliefs), (
        f"legacy skipped-step episode promoted to achievable beliefs: "
        f"{[b.statement for b in _achievable_beliefs(beliefs)]}"
    )


@pytest.mark.xfail(strict=True, reason=(
    "R3-M03: a later verified success does not correct a stale denial-derived "
    "avoid belief — both lineages stay active, avoid outranks prefer on "
    "importance (R21-C12 belief level; contract 11 §3.4/§3.5; "
    "docs/agent-4-round3-memory-architecture.md §5.3)"
))
def test_gate_verified_success_must_correct_stale_denial_belief(tmp_path):
    denied = _episode(
        episode_id="ep_denied", goal="write the ledger", outcome="denied",
        task_id="task_denied",
        plan_summary=[{"index": 0, "intent": "write ledger",
                       "capability": "filesystem.write", "action": "write",
                       "status": "denied", "params_keys": ["path"]}],
        resources=[{"step": 0, "capability": "filesystem.write", "action": "write",
                    "resource_kind": "file", "resource": "ledger.txt",
                    "resource_redacted": False, "status": "denied"}],
        authorization={"denials": [{"scope": "filesystem:write",
                                    "resource": "ledger.txt",
                                    "reason": "not permitted by policy"}],
                       "approvals_required": False},
        tags=["filesystem.write", "outcome:denied"], importance=0.65,
    )
    succeeded = _episode(
        episode_id="ep_ok", goal="write the ledger", outcome="completed",
        task_id="task_ok",
        plan_summary=[{"index": 0, "intent": "write ledger",
                       "capability": "filesystem.write", "action": "write",
                       "status": "succeeded", "params_keys": ["path"]}],
        resources=[{"step": 0, "capability": "filesystem.write", "action": "write",
                    "resource_kind": "file", "resource": "ledger.txt",
                    "resource_redacted": False, "status": "succeeded"}],
        verification={"passed": [0], "failed": [], "policies": {"0": "non_empty"},
                      "unverifiable": []},
        tags=["filesystem.write", "outcome:completed"], importance=0.5,
    )
    reflections = [DeterministicReflector().reflect(e) for e in (denied, succeeded)]
    guidance = DeterministicMemoryGuidance().build([denied, succeeded], reflections)
    beliefs = DeterministicBeliefDeriver().derive([denied, succeeded], reflections, guidance)
    cog = SQLiteCognitiveStore(tmp_path / "cog.db")
    for b in beliefs:
        cog.persist_belief(b)
    active = cog.list_beliefs()
    avoid = [b for b in active
             if "not permitted" in b.statement and "ledger.txt" in b.statement]
    prefer = [b for b in active
              if "achievable" in b.statement and "ledger.txt" in b.statement]
    assert not (avoid and prefer), (
        "stale denial-derived avoid remains ACTIVE and uncorrected after a "
        f"verified success on the same resource: avoid={[(b.statement, b.confidence) for b in avoid]} "
        f"prefer={[(b.statement, b.confidence) for b in prefer]}"
    )


@pytest.mark.xfail(strict=True, reason=(
    "R3-M04: prune() deletes episodes+reflections but leaves active beliefs "
    "and consolidations citing the deleted episode ids — dangling provenance "
    "with no tombstone/quarantine (docs/agent-4-round3-memory-architecture.md §5.4)"
))
def test_gate_prune_must_not_orphan_active_belief_provenance(tmp_path):
    mem = SQLiteMemoryStore(tmp_path / "memory.db")
    cog = SQLiteCognitiveStore(tmp_path / "cog.db")
    ep = _episode(episode_id="ep_orphan", goal="probe resource", outcome="failed",
                  task_id="task_orphan", importance=0.5)
    mem.record_episode(ep)
    cog.persist_belief(_belief(
        "filesystem.read/read on 'x' is achievable", 0.9, ["ep_orphan"]))
    removed = mem.prune(older_than=FAR_FUTURE, keep_importance=0.0, batch_size=100)
    assert removed == 1  # precondition: the episode is gone
    assert mem.get_episode_by_task("task_orphan") is None
    active = cog.list_beliefs()
    dangling = [b for b in active
                if "ep_orphan" in b.provenance.get("episode_ids", [])]
    assert not dangling, (
        "prune orphaned active belief provenance: "
        f"{[(b.belief_id, b.statement, b.provenance) for b in dangling]}"
    )


def _poisoned_store(tmp_path, *, outcome_ok: str = "completed",
                    tags: str = "[]") -> SQLiteMemoryStore:
    store = SQLiteMemoryStore(tmp_path / "memory.db")
    store.record_episode(_episode(
        episode_id="ep_healthy", goal="healthy probe", outcome="failed",
        task_id="task_healthy",
    ))
    store._conn.execute(  # direct SQL: simulates a corrupt/drifted stored row
        "INSERT INTO episodic_memories (episode_id, task_id, goal_id, goal,"
        " plan_summary, actions, resources, outcome, verification, failures,"
        " authorization, recovery, tags, importance, reflection_id, lifecycle,"
        " created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        ("ep_corrupt", None, None, "corrupt probe goal", "[]", "[]", "[]",
         outcome_ok, "{}", "[]", "{}", "{}", tags, 0.5, None, "recorded",
         "2026-12-04T00:00:00+00:00", "2026-12-04T00:00:00+00:00"),
    )
    store._conn.commit()
    return store


@pytest.mark.xfail(strict=True, reason=(
    "R3-M05: one corrupt JSON cell raises out of search_episodes and "
    "disables retrieval of ALL rows (engine then silently plans without "
    "memory — no per-row quarantine, no audit event; "
    "docs/agent-4-round3-memory-architecture.md §5.5)"
))
def test_gate_corrupt_json_row_must_be_quarantined_not_poison_retrieval(tmp_path):
    from arion.memory.models import EpisodeFilter
    store = _poisoned_store(tmp_path, tags="{not valid json")
    rows = store.search_episodes(EpisodeFilter())  # desired: healthy row survives
    assert [r.episode_id for r in rows] == ["ep_healthy"]


@pytest.mark.xfail(strict=True, reason=(
    "R3-M06: a stored row with an unknown outcome value raises ValueError "
    "out of search_episodes instead of being quarantined (same class as "
    "R3-M05; docs/agent-4-round3-memory-architecture.md §5.5)"
))
def test_gate_unknown_outcome_row_must_be_quarantined_not_raise(tmp_path):
    from arion.memory.models import EpisodeFilter
    store = _poisoned_store(tmp_path, outcome_ok="teleported")
    rows = store.search_episodes(EpisodeFilter())  # desired: healthy row survives
    assert [r.episode_id for r in rows] == ["ep_healthy"]


@pytest.mark.xfail(strict=True, reason=(
    "R3-M07: belief correction must survive across derive() batches — a "
    "verified success persisted in a LATER batch must correct a stale "
    "denial-derived avoid belief persisted in an EARLIER batch. "
    "persist_belief lineage is statement-keyed, so cross-batch "
    "contradiction stays active (R21-C12 persistence level; single-batch "
    "reconciliation in PR #31 does not cover this; "
    "docs/agent-4-round3-memory-architecture.md §5.3)"
))
def test_gate_cross_batch_success_must_correct_stale_avoid(tmp_path):
    """Two separate learning passes (the normal production shape: each
    terminal task triggers its own reflect -> guidance -> derive -> persist
    cycle) must not leave contradictory active beliefs about one subject.

    Batch 1 persists a denial-derived negative belief; batch 2 (later,
    separate derive() call) persists a verified-success positive belief for
    the same capability/action/resource. The active view must contain at
    most one polarity — the correction must be durable, not batch-local.
    """
    denied = _episode(
        episode_id="ep_denied_xb", goal="write the ledger", outcome="denied",
        task_id="task_denied_xb",
        plan_summary=[{"index": 0, "intent": "write ledger",
                       "capability": "filesystem.write", "action": "write",
                       "status": "denied", "params_keys": ["path"]}],
        resources=[{"step": 0, "capability": "filesystem.write", "action": "write",
                    "resource_kind": "file", "resource": "ledger.txt",
                    "resource_redacted": False, "status": "denied"}],
        authorization={"denials": [{"scope": "filesystem:write",
                                    "resource": "ledger.txt",
                                    "reason": "not permitted by policy"}],
                       "approvals_required": False},
        tags=["filesystem.write", "outcome:denied"], importance=0.65,
    )
    succeeded = _episode(
        episode_id="ep_ok_xb", goal="write the ledger", outcome="completed",
        task_id="task_ok_xb",
        plan_summary=[{"index": 0, "intent": "write ledger",
                       "capability": "filesystem.write", "action": "write",
                       "status": "succeeded", "params_keys": ["path"]}],
        resources=[{"step": 0, "capability": "filesystem.write", "action": "write",
                    "resource_kind": "file", "resource": "ledger.txt",
                    "resource_redacted": False, "status": "succeeded"}],
        verification={"passed": [0], "failed": [], "policies": {"0": "non_empty"},
                      "unverifiable": []},
        tags=["filesystem.write", "outcome:completed"], importance=0.5,
    )
    cog = SQLiteCognitiveStore(tmp_path / "cog.db")
    # Batch 1: the denial is learned and persisted FIRST (earlier in time).
    ref1 = DeterministicReflector().reflect(denied)
    g1 = DeterministicMemoryGuidance().build([denied], [ref1])
    for b in DeterministicBeliefDeriver().derive([denied], [ref1], g1):
        cog.persist_belief(b)
    # Batch 2: the verified success is learned LATER, in a separate pass.
    ref2 = DeterministicReflector().reflect(succeeded)
    g2 = DeterministicMemoryGuidance().build([succeeded], [ref2])
    for b in DeterministicBeliefDeriver().derive([succeeded], [ref2], g2):
        cog.persist_belief(b)
    active = cog.list_beliefs()
    negative = [b for b in active
                if "ledger.txt" in b.statement
                and ("not permitted" in b.statement or "fails (" in b.statement)]
    positive = [b for b in active
                if "ledger.txt" in b.statement
                and b.statement.rstrip().endswith("is achievable")]
    assert not (negative and positive), (
        "contradictory active beliefs about one subject persisted across "
        f"batches: negative={[(b.statement, b.confidence) for b in negative]} "
        f"positive={[(b.statement, b.confidence) for b in positive]}"
    )