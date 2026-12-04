"""Round 2.2 - planning-context provenance for unpaired reflections.

`build_planning_context` fills its reflection budget in two steps: first the
reflections LINKED to the retrieved episodes, then recent reflections that
belong to episodes the retriever did NOT return (the "unpaired" path). The
unpaired path existed before Round 2.2 and was never pinned by a test.

What must hold, and is pinned here:

* guidance is derived ONLY from retrieved episodes. A reflection whose
  episode was not retrieved can appear in `PlanningContext.reflections`, but
  it never becomes an `avoid` / `prefer` recommendation and never appears as
  the provenance of one;
* an unpaired reflection cannot smuggle positive achievement knowledge into
  the context: a legacy false-success episode (labelled `completed`, required
  work skipped) reflects as "NOT established as achievable", never as
  "achievable";
* a genuine achieved episode's reflection may say "achievable" - that claim
  is evidence-backed, and the context records the reflection id in provenance.

The Round 2.2 fields (`Episode.achievement`, `Episode.step_outcomes`) are
assigned after construction so that these tests also RUN on the
pre-Round-2.2 baseline, where the false-success lesson fails on its assertion.
"""

from __future__ import annotations

from arion.memory.models import ContextBudget, Episode
from arion.memory.reflector import DeterministicReflector
from arion.memory.retrieval import MemoryRetriever, build_planning_context
from arion.memory.store import SQLiteMemoryStore
from arion.state.models import new_id


def _episode(goal, resource, *, achieved, tags=("filesystem.read",)):
    status = "succeeded" if achieved else "skipped"
    ep = Episode(
        episode_id=new_id("ep"), task_id=new_id("task"), goal_id=None, goal=goal,
        plan_summary=[{"index": 0, "intent": "read", "capability": "filesystem.read",
                       "action": "read", "status": status, "params_keys": ["path"]}],
        actions=[{"capability": "filesystem.read", "action": "read",
                  "status": status, "attempts": 1 if achieved else 0}],
        resources=[{"step": 0, "capability": "filesystem.read", "action": "read",
                    "resource_kind": "filesystem:path", "resource": resource,
                    "resource_fingerprint": "fp", "resource_redacted": False,
                    "status": status}],
        outcome="completed",
        verification={"passed": [0] if achieved else [], "failed": [],
                      "policies": {"0": "schema_keys"}, "unverifiable": []},
        failures=[], authorization={"denials": [], "approvals_required": False},
        recovery={"resumed": False},
        tags=[*tags, "outcome:completed"], importance=0.5,
    )
    # Round 2.2 fields, assigned so the episode also builds on the baseline.
    ep.achievement = "achieved" if achieved else "not_achieved"
    ep.step_outcomes = [f"0:{'succeeded' if achieved else 'skipped'}"]
    return ep


def _store(tmp_path, *episodes):
    store = SQLiteMemoryStore(tmp_path / "mem.db")
    for ep in episodes:
        stored = store.record_episode(ep) or ep
        ref = DeterministicReflector().reflect(stored)
        store.record_reflection(ref)
        store.link_reflection(stored.episode_id, ref.reflection_id)
    return store


def test_unpaired_reflection_never_becomes_guidance(tmp_path):
    relevant = _episode("read notes.txt", "notes.txt", achieved=True)
    # no goal-token overlap and no capability tag -> never retrieved
    unrelated = _episode("deploy kubernetes cluster", "cluster.yaml",
                         achieved=True, tags=())
    store = _store(tmp_path, relevant, unrelated)

    ctx = build_planning_context(MemoryRetriever(store), "read notes.txt",
                                 ContextBudget())

    assert ctx.provenance["episode_ids"] == [relevant.episode_id]
    assert [g.episode_id for g in ctx.guidance] == [relevant.episode_id]
    # the unpaired reflection IS in the bounded reflection list ...
    by_episode = {r.episode_id: r for r in ctx.reflections}
    assert unrelated.episode_id in by_episode
    # ... and it is traced, but it recommends nothing
    assert by_episode[unrelated.episode_id].reflection_id in ctx.provenance["reflection_ids"]
    assert not [g for g in ctx.guidance if g.episode_id == unrelated.episode_id]
    store.close()


def test_unpaired_reflection_of_a_false_success_never_claims_achievable(tmp_path):
    relevant = _episode("read notes.txt", "notes.txt", achieved=True)
    false_success = _episode("deploy kubernetes cluster", "cluster.yaml",
                             achieved=False, tags=())
    store = _store(tmp_path, relevant, false_success)

    ctx = build_planning_context(MemoryRetriever(store), "read notes.txt",
                                 ContextBudget())

    lessons = {r.episode_id: r.lesson for r in ctx.reflections}
    assert "is achievable" in lessons[relevant.episode_id].lower()
    assert "is achievable" not in lessons[false_success.episode_id].lower()
    assert "not established as achievable" in lessons[false_success.episode_id].lower()
    assert not [g for g in ctx.guidance if g.episode_id == false_success.episode_id]
    store.close()


def test_achieved_reflection_is_provenance_traced(tmp_path):
    achieved = _episode("read notes.txt", "notes.txt", achieved=True)
    store = _store(tmp_path, achieved)

    ctx = build_planning_context(MemoryRetriever(store), "read notes.txt",
                                 ContextBudget())

    assert [g.category for g in ctx.guidance] == ["prefer"]
    assert ctx.guidance[0].resource == "notes.txt"
    assert ctx.guidance[0].reflection_id == ctx.reflections[0].reflection_id
    assert ctx.provenance["reflection_ids"] == [ctx.reflections[0].reflection_id]
    store.close()
