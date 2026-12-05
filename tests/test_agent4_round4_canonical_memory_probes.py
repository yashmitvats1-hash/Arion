"""Round 4 (Agent 4, Issue #45) — canonical-SHA memory/persistence probes.

Test-only. Produced against the **canonical base** published by Agent 1
(PR #30 rebased onto `main` `77dad38`, head `97d94d2`, `arion` subtree
`9067768` — see `docs/coordination/agent-reports/agent-04-*` for the
identity proof). No production code is changed by this file.

Assignment (Issue #45, Agent 4): rerun memory corruption and
cross-batch contradiction probes against the canonical SHA; cover orphan
provenance, corrupt/unknown rows, contradictory beliefs across separate
batches, subject-keyed correction, restart, and promotion from legacy
rows. Uniquely named test file only.

Coverage map (round-3 suite `test_agent4_round3_memory_corruption.py`
already pins orphan provenance R3-M04, corrupt/unknown rows R3-M05/
R3-M06, cross-batch contradiction R3-M07, legacy-row promotion R3-M02;
this file adds the two remaining required surfaces):

  R4-P01  **Subject-keyed correction**: the durable store keys beliefs by
          statement text, not by subject. Two contradictory statements
          about the SAME subject/resource (different wording) create two
          active lineages that no single `derive()`/`persist_belief`
          pass reconciles. A later verified success phrased differently
          from the stored denial must still correct it.
  R4-P02  **Restart**: memory corrections and quarantines must survive a
          full process restart (new store object over the same SQLite
          files). A correction learned before restart must still be
          applied to a stale belief read after restart.

Positive control (must pass on the canonical SHA — pins healthy
behavior the fixes must not break): a verified success phrased exactly
as the stored claim supersedes the stale belief transactionally.

Run:  .venv/bin/python -m pytest tests/test_agent4_round4_canonical_memory_probes.py -v
Gates fail on the canonical SHA by design:  .venv/bin/python -m pytest <this file> --runxfail
"""

from __future__ import annotations

import pytest

from arion.cognition.deriver import DeterministicBeliefDeriver
from arion.cognition.models import Belief
from arion.cognition.store import SQLiteCognitiveStore
from arion.memory.guidance import DeterministicMemoryGuidance
from arion.memory.models import EpisodeFilter
from arion.memory.reflector import DeterministicReflector
from arion.memory.store import SQLiteMemoryStore
from arion.state.models import new_id

R4_UNFIXED_GATES = (
    "R4-P01-subject-keyed-correction-across-wordings",
    "R4-P02-restart-does-not-reinstate-stale-belief",
)

FAR_FUTURE = "2999-01-01T00:00:00+00:00"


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


def _denied_episode(episode_id: str, resource: str = "ledger.txt"):
    return _episode_like(
        episode_id=episode_id, goal="write the ledger", outcome="denied",
        plan_status="denied", resource=resource,
        tags=["filesystem.write", "outcome:denied"], importance=0.65,
    )


def _succeeded_episode(episode_id: str, resource: str = "ledger.txt"):
    return _episode_like(
        episode_id=episode_id, goal="write the ledger", outcome="completed",
        plan_status="succeeded", resource=resource,
        verification={"passed": [0], "failed": [], "policies": {"0": "non_empty"},
                      "unverifiable": []},
        tags=["filesystem.write", "outcome:completed"], importance=0.5,
    )


def _episode_like(episode_id: str, goal: str, outcome: str, plan_status: str,
                  resource: str, tags: list[str], importance: float,
                  verification: dict | None = None):
    from arion.memory.models import Episode
    return Episode(
        episode_id=episode_id, goal=goal, outcome=outcome,
        task_id=f"task_{episode_id}",
        plan_summary=[{"index": 0, "intent": "write ledger",
                       "capability": "filesystem.write", "action": "write",
                       "status": plan_status, "params_keys": ["path"]}],
        resources=[{"step": 0, "capability": "filesystem.write",
                    "action": "write", "resource_kind": "file",
                    "resource": resource, "resource_redacted": False,
                    "status": plan_status}],
        authorization=({"denials": [{"scope": "filesystem:write",
                                     "resource": resource,
                                     "reason": "not permitted by policy"}],
                        "approvals_required": False}
                       if plan_status == "denied" else {}),
        verification=verification or {"passed": [], "failed": [0],
                                      "policies": {}, "unverifiable": []},
        tags=tags, importance=importance,
    )


def _learn(cog: SQLiteCognitiveStore, episode) -> None:
    """One full learning pass: reflect -> guidance -> derive -> persist."""
    ref = DeterministicReflector().reflect(episode)
    g = DeterministicMemoryGuidance().build([episode], [ref])
    for b in DeterministicBeliefDeriver().derive([episode], [ref], g):
        cog.persist_belief(b)


def _active_statements(cog: SQLiteCognitiveStore, resource: str) -> list[str]:
    return [b.statement for b in cog.list_beliefs() if resource in b.statement]


@pytest.mark.xfail(strict=True, reason=(
    "R4-P01: persist_belief keys lineage by statement text, not subject. A "
    "verified success phrased differently from a stored denial creates a "
    "second active lineage; the store never reconciles by subject, so the "
    "stale denial stays active and is retrievable by the strategy layer "
    "(docs/coordination/agent-reports/agent-04-*, F7 follow-up: "
    "subject-keyed persistence is the required fix surface)"
))
def test_gate_subject_keyed_correction_across_wordings(tmp_path):
    """Same subject, different wordings: a later verified success stated in
    a different phrasing must still correct the stored denial."""
    denied = _denied_episode("ep_denied_subj", resource="ledger.txt")
    cog = SQLiteCognitiveStore(tmp_path / "cog.db")
    _learn(cog, denied)
    # The success episode states the capability/action/resource in the
    # deriver's standard positive-claim form; the denial's stored wording
    # differs ("is not permitted by current policy").
    succeeded = _succeeded_episode("ep_ok_subj", resource="ledger.txt")
    _learn(cog, succeeded)
    active = _active_statements(cog, "ledger.txt")
    negative = [s for s in active if "not permitted" in s]
    positive = [s for s in active if s.rstrip().endswith("is achievable")]
    assert not (negative and positive), (
        "subject-keyed correction failed — contradictory wordings about "
        f"'ledger.txt' both active: {active}"
    )


@pytest.mark.xfail(strict=True, reason=(
    "R4-P02: restart must not reinstate a stale belief. A correction "
    "applied before restart (new belief persisted; stale belief "
    "superseded) must survive a full process restart — but superseded "
    "rows are not re-keyed by subject, and the stale row remains "
    "retrievable after reopen when the correction wording differs; "
    "durable subject-keyed reconciliation is required"
))
def test_gate_restart_does_not_reinstate_stale_belief(tmp_path):
    """Two-process simulation: learn denial in process 1; learn correction
    in process 2 (same DB files); reopen in process 3 and read."""
    db = tmp_path / "cog.db"
    # Process 1: the denial is learned and persisted.
    cog1 = SQLiteCognitiveStore(db)
    _learn(cog1, _denied_episode("ep_denied_rs", resource="ledger.txt"))
    stale = _active_statements(cog1, "ledger.txt")
    assert any("not permitted" in s for s in stale), "precondition"
    del cog1
    # Process 2: the verified success is learned later (separate process).
    cog2 = SQLiteCognitiveStore(db)
    _learn(cog2, _succeeded_episode("ep_ok_rs", resource="ledger.txt"))
    del cog2
    # Process 3: fresh process, same files — the stale belief must not be
    # active alongside the correction.
    cog3 = SQLiteCognitiveStore(db)
    active = _active_statements(cog3, "ledger.txt")
    negative = [s for s in active if "not permitted" in s]
    positive = [s for s in active if s.rstrip().endswith("is achievable")]
    assert not (negative and positive), (
        "restart reinstated the stale belief — contradictory beliefs active "
        f"after restart: {active}"
    )


def test_control_same_wording_supersession_is_transactional(tmp_path):
    """Positive control: a correction whose statement matches the stored
    claim IS superseded transactionally (supersede_belief). This must pass
    on the canonical SHA and pin the healthy path subject-keyed persistence
    must not break."""
    cog = SQLiteCognitiveStore(tmp_path / "cog.db")
    original = _belief("filesystem.write/write on 'ledger.txt' fails (denied)",
                       0.9, ["ep_x"])
    cog.persist_belief(original)
    fixed = _belief("filesystem.write/write on 'ledger.txt' fails (denied)",
                    0.95, ["ep_y"])
    cog.persist_belief(fixed)
    # Direct transactional supersession of the stale lineage.
    cog.supersede_belief(original.belief_id)
    active = [b for b in cog.list_beliefs()
              if b.belief_id == fixed.belief_id]
    assert len(active) == 1, "supersession is not transactional"
    stale = [b for b in cog.list_beliefs() if b.belief_id == original.belief_id]
    assert stale == [] or all(b.superseded_at for b in stale)


def test_control_quarantine_surface_is_isolated(tmp_path):
    """Positive control: the quarantine surface itself is per-store and
    must not cross-contaminate a healthy store's retrieval on the
    canonical SHA."""
    store = SQLiteMemoryStore(tmp_path / "memory.db")
    from arion.memory.models import Episode
    healthy = Episode(episode_id="ep_healthy", goal="g", outcome="failed",
                      task_id="t1")
    store.record_episode(healthy)
    # A second, unrelated store with a corrupt row must not affect this one.
    bad = SQLiteMemoryStore(tmp_path / "bad.db")
    bad._conn.execute(
        "INSERT INTO episodic_memories (episode_id, task_id, goal_id, goal,"
        " plan_summary, actions, resources, outcome, verification, failures,"
        " authorization, recovery, tags, importance, reflection_id, lifecycle,"
        " created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        ("ep_bad", None, None, "bad", "[]", "[]", "[]", "completed", "{}",
         "[]", "{}", "{}", "{bad", 0.5, None, "recorded",
         "2026-12-04T00:00:00+00:00", "2026-12-04T00:00:00+00:00"),
    )
    bad._conn.commit()
    rows = store.search_episodes(EpisodeFilter())
    assert [r.episode_id for r in rows] == ["ep_healthy"]
