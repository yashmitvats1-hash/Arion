"""Round 3 corpus and corrected-admission tests (research only).

    .venv/bin/python -m pytest research/benchmark/test_round3.py -p no:cacheprovider -ra

Not part of the default suite (`testpaths = ["tests"]`); run explicitly.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from arion.state.models import PlanStep, StepStatus, VerificationPolicy

from .round3_arms import (SCORE_EXACT_NEGATIVE, SCORE_EXACT_POSITIVE,
                          SCORE_MISMATCHED_POSITIVE, SCORE_UNTESTED,
                          CorrectedAdmissionPlanner, FactsDB)
from .round3_corpus import HELD_OUT, corpus
from .run_round3 import probe_scenario, run_scenario
from .write_round3_frozen import _expected
from .world import BenchTask, Candidate, Stage

REPO = Path(__file__).resolve().parents[2]
FROZEN = REPO / "research/benchmark/frozen/round3_corpus.json"


# ---------------------------------------------------------------------------
# corpus
# ---------------------------------------------------------------------------


def test_corpus_shape():
    seen = [b().id for s, b in corpus() if s == "seen"]
    held = [b().id for s, b in corpus() if s == "held_out"]
    assert len(seen) == 27
    assert len(held) == 9
    assert len(set(seen) & set(held)) == 0
    assert len(HELD_OUT) == 9


def test_frozen_corpus_hashes_match_sources():
    import hashlib
    frozen = json.loads(FROZEN.read_text())
    for rel, digest in frozen["source_sha256"].items():
        assert hashlib.sha256((REPO / rel).read_bytes()).hexdigest() == digest, rel


@pytest.mark.parametrize("sid", ["H02", "H03", "H04"])
def test_held_out_ground_truth_is_stable(sid, tmp_path):
    split, builder = next((s, b) for s, b in corpus() if b().id == sid)
    fresh = probe_scenario(split, builder, tmp_path)
    frozen = json.loads(FROZEN.read_text())
    want = next(s for s in frozen["scenarios"] if s["id"] == sid)["test"]
    for t_new, t_old in zip(fresh["test_tasks"], want):
        assert t_new["stages"] == t_old["ground_truth"]["stages"]
        assert t_new["solvable"] is True


# ---------------------------------------------------------------------------
# corrected admission
# ---------------------------------------------------------------------------


class _Storage:
    def __init__(self, tasks):
        self.tasks = tasks

    def load_task(self, task_id):
        return self.tasks.get(task_id)


class _Registry:
    def action_spec(self, capability, action):
        return SimpleNamespace(side_effects="read_only")


def _step(index, action, target, status, result=None):
    return PlanStep(index=index, intent="x", capability="bench.tool", action=action,
                    scope="bench:invoke", params={"target": target, "arg": ""},
                    verification=VerificationPolicy("schema_keys", {"keys": ["ok"]}),
                    status=status, result=result)


def _facts_row(task_id, *, run_id="run1", attempt=0, context=None, status="succeeded",
               verdict="pass", kinds=None, before=False, after=False, tick=1,
               action="act", target="t1"):
    return {
        "task_id": task_id, "run_id": run_id, "attempt": attempt, "family": "F",
        "goal": "do the thing", "context": context or {}, "tick": tick,
        "flags_before": {"s1": before}, "flags_after": {"s1": after},
        "act_steps": [{"index": 0, "action": action, "target": target, "arg": "",
                       "status": status, "error": None, "stage": "s1", "guidance": []}],
        "check_verdicts": [verdict], "kinds": kinds or {},
        "system_status": "completed", "verdict": "success", "oracle": after,
        "episode_ids": [], "seed": 0,
    }


def _admit(tmp_path, rows, tasks, episodes, context=None, strict=False):
    facts = FactsDB(str(tmp_path / "f.db"))
    for row in rows:
        facts.put(row)
    planner = CorrectedAdmissionPlanner(
        SimpleNamespace(name="corrected", in_task_memory=True), None,
        facts=facts, storage=_Storage(tasks), strict=strict)
    planner.registry = _Registry()
    spec = BenchTask(goal="do the thing", family="F",
                     stages=[Stage("s1", [Candidate("act", "t1")])],
                     context=context or {})
    ctx = SimpleNamespace(episodes=episodes, guidance=[])
    out = planner._admit(ctx, spec)
    facts.close()
    return out


def _ep(eid, task_id):
    return SimpleNamespace(episode_id=eid, task_id=task_id, goal="do the thing",
                           outcome="completed")


def test_verified_success_is_admitted_as_exact_positive(tmp_path):
    rows = [_facts_row("task1", verdict="pass", after=True)]
    tasks = {"task1": SimpleNamespace(steps=[_step(0, "act", "t1", StepStatus.SUCCEEDED, {"ok": True}),
                                             _step(1, "check", None, StepStatus.SUCCEEDED)])}
    out = _admit(tmp_path, rows, tasks, [_ep("ep1", "task1")])
    assert out["scores"]["act|t1|"] == SCORE_EXACT_POSITIVE
    assert out["classes"]["act|t1|"] == "exact_positive"


def test_lying_tool_is_not_admitted(tmp_path):
    rows = [_facts_row("task1", verdict="fail", after=False)]
    tasks = {"task1": SimpleNamespace(steps=[_step(0, "act", "t1", StepStatus.SUCCEEDED, {"ok": True}),
                                             _step(1, "check", None, StepStatus.SUCCEEDED)])}
    out = _admit(tmp_path, rows, tasks, [_ep("ep1", "task1")])
    assert out["scores"]["act|t1|"] == SCORE_UNTESTED
    assert out["evidence"][0]["check_verdicts"] == ["fail"]


def test_denial_is_negative_evidence(tmp_path):
    rows = [_facts_row("task1", status="failed", verdict=None,
                       kinds={"0": ["permission.denied"]})]
    tasks = {"task1": SimpleNamespace(steps=[_step(0, "act", "t1", StepStatus.FAILED)])}
    out = _admit(tmp_path, rows, tasks, [_ep("ep1", "task1")])
    assert out["scores"]["act|t1|"] == SCORE_EXACT_NEGATIVE


def test_execution_failure_is_negative_evidence(tmp_path):
    rows = [_facts_row("task1", status="failed", verdict=None)]
    tasks = {"task1": SimpleNamespace(steps=[_step(0, "act", "t1", StepStatus.FAILED)])}
    out = _admit(tmp_path, rows, tasks, [_ep("ep1", "task1")])
    assert out["scores"]["act|t1|"] == SCORE_EXACT_NEGATIVE


def test_skipped_step_is_not_evidence(tmp_path):
    rows = [_facts_row("task1", status="skipped", verdict=None)]
    tasks = {"task1": SimpleNamespace(steps=[_step(0, "act", "t1", StepStatus.SKIPPED)])}
    out = _admit(tmp_path, rows, tasks, [_ep("ep1", "task1")])
    assert out["scores"]["act|t1|"] == SCORE_UNTESTED


def test_interrupted_call_blocks_misattributed_success(tmp_path):
    rows = [
        _facts_row("task1", run_id="r", attempt=0, status="failed", verdict=None,
                   before=False, after=True, action="engage", target="core"),
        _facts_row("task2", run_id="r", attempt=1, status="succeeded", verdict="pass",
                   before=True, after=True, action="fallback", target="core"),
    ]
    tasks = {
        "task1": SimpleNamespace(steps=[_step(0, "engage", "core", StepStatus.FAILED)]),
        "task2": SimpleNamespace(steps=[_step(0, "fallback", "core", StepStatus.SUCCEEDED, {"ok": True}),
                                        _step(1, "check", None, StepStatus.SUCCEEDED)]),
    }
    out = _admit(tmp_path, rows, tasks, [_ep("ep1", "task1"), _ep("ep2", "task2")])
    assert out["scores"]["fallback|core|"] == SCORE_UNTESTED
    assert out["scores"]["engage|core|"] == SCORE_UNTESTED
    assert out["rejected"].get("ep2") == "attribution_ambiguous"


def test_seeded_episode_without_provenance_is_rejected(tmp_path):
    out = _admit(tmp_path, [], {}, [_ep("ep_seed", "seedtask123")])
    assert out["rejected"] == {"ep_seed": "no_provenance"}
    assert out["scores"] == {}


def test_context_mismatch_demotes_positive_and_ignores_negative(tmp_path):
    rows = [_facts_row("task1", verdict="pass", after=True, context={"lane": "north"},
                       action="route", target="A"),
            _facts_row("task2", status="failed", verdict=None, context={"lane": "north"},
                       action="reroute", target="A")]
    tasks = {"task1": SimpleNamespace(steps=[_step(0, "route", "A", StepStatus.SUCCEEDED, {"ok": True}),
                                             _step(1, "check", None, StepStatus.SUCCEEDED)]),
             "task2": SimpleNamespace(steps=[_step(0, "reroute", "A", StepStatus.FAILED)])}
    out = _admit(tmp_path, rows, tasks, [_ep("ep1", "task1"), _ep("ep2", "task2")],
                 context={"lane": "south"})
    assert out["scores"]["route|A|"] == SCORE_MISMATCHED_POSITIVE
    assert out["scores"]["reroute|A|"] == SCORE_UNTESTED


def test_strict_mode_admits_no_positive_from_shape_only_effect(tmp_path):
    rows = [_facts_row("task1", verdict="pass", after=True)]
    tasks = {"task1": SimpleNamespace(steps=[_step(0, "act", "t1", StepStatus.SUCCEEDED, {"ok": True}),
                                             _step(1, "check", None, StepStatus.SUCCEEDED)])}
    out = _admit(tmp_path, rows, tasks, [_ep("ep1", "task1")], strict=True)
    assert out["scores"]["act|t1|"] == SCORE_UNTESTED


# ---------------------------------------------------------------------------
# frozen expectations
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("sid,arm", [
    ("H02", "corrected"), ("H02", "arion_harness"), ("H03", "corrected"),
    ("H03", "arion_memory"), ("H04", "corrected"), ("H07", "corrected"),
    ("H07", "corrected_strict"),
])
def test_seed0_matches_frozen_expectation(sid, arm, tmp_path):
    frozen = json.loads(FROZEN.read_text())
    split, builder = next((s, b) for s, b in corpus() if b().id == sid)
    rec = run_scenario(split, builder, arm, 0, tmp_path, phase="all",
                       process_restart=False)
    assert _expected(rec) == frozen["expected_seed0"][f"{sid}|{arm}"]


def test_corrected_never_skips_a_step(tmp_path):
    split, builder = next((s, b) for s, b in corpus() if b().id == "H07")
    rec = run_scenario(split, builder, "corrected_faithful", 0, tmp_path,
                       phase="all", process_restart=False)
    for t in rec["test"] + rec["train_rows"]:
        for ad in t["attempt_detail"]:
            assert all(a[3] != "skipped" for a in ad["acts"])
