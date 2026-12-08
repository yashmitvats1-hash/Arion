"""Agent-17 world-model audit probe (read-only, offline, deterministic).

Measures what Arion's CURRENT cognitive stack actually does about prediction,
causal attribution, disconfirmation, change history and staleness. It changes
no production code and writes only inside a temporary directory.

    .venv/bin/python scripts/audit_world_model_baseline.py          # report
    .venv/bin/python scripts/audit_world_model_baseline.py --json   # machine

Every probe returns measured values, not opinions. The numbers quoted in
`docs/m10-world-model-audit.md` come from this script.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from arion.bootstrap import build_engine  # noqa: E402
from arion.cognition.deriver import DeterministicBeliefDeriver  # noqa: E402
from arion.cognition.models import Belief, EnvironmentFact  # noqa: E402
from arion.cognition.store import SQLiteCognitiveStore  # noqa: E402
from arion.cognition.strategy import StrategySelector  # noqa: E402
from arion.cognition.world_state import WorldStateMonitor  # noqa: E402
from arion.memory.guidance import build_guidance_for_episode  # noqa: E402
from arion.memory.models import Episode  # noqa: E402
from arion.observability.events import EVENT_KINDS  # noqa: E402
from arion.state.models import new_id  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def _episode(outcome: str, resource: str = "docs/a.md", *,
             category: str = "execution", denied: bool = False) -> Episode:
    """A minimal, structurally valid episode targeting one declared resource."""
    entry = {
        "step": 0,
        "capability": "filesystem.read",
        "action": "read",
        "resource_kind": "filesystem:path",
        "resource": resource,
        "resource_fingerprint": "fp-" + resource,
        "resource_redacted": False,
        "status": "succeeded" if outcome == "completed" else "failed",
    }
    return Episode(
        episode_id=new_id("ep"),
        goal=f"read {resource}",
        outcome=outcome,
        task_id=new_id("task"),
        plan_summary=[{"index": 0, "intent": "read", "capability": "filesystem.read",
                       "action": "read", "status": entry["status"],
                       "params_keys": ["path"]}],
        actions=[{"capability": "filesystem.read", "action": "read",
                  "status": entry["status"], "attempts": 1}],
        resources=[entry],
        verification={"passed": [0] if outcome == "completed" else [],
                      "failed": [] if outcome == "completed" else [0],
                      "policies": {"0": "non_empty"}, "unverifiable": []},
        failures=[] if outcome == "completed" else [
            {"step": 0, "capability": "filesystem.read", "action": "read",
             "error": "file not found: " + resource, "category": category}
        ],
        authorization={"denials": [{"scope": "filesystem:read", "resource": resource,
                                    "reason": "outside boundary"}] if denied else [],
                       "approvals_required": False},
        recovery={"resumed": False, "plan_only_resume": False},
        tags=["filesystem.read", f"outcome:{outcome}"],
        importance=0.7,
    )


# --------------------------------------------------------------------------
# P1 - vocabulary: is there ANY prediction machinery in the shipped source?
# --------------------------------------------------------------------------

def probe_vocabulary() -> dict[str, Any]:
    pattern = re.compile(r"\b(predict\w*|counterfactual\w*|calibrat\w*|causal\w*|simulat\w*)",
                         re.IGNORECASE)
    hits: dict[str, int] = {}
    files = 0
    for path in sorted((ROOT / "arion").rglob("*.py")):
        files += 1
        text = path.read_text(encoding="utf-8")
        for match in pattern.findall(text):
            key = match.lower()
            hits[key] = hits.get(key, 0) + 1
    kinds = [k for k in EVENT_KINDS if pattern.search(k)]
    return {
        "python_files_scanned": files,
        "prediction_vocabulary_hits": hits,
        "prediction_event_kinds": kinds,
        "event_kind_vocabulary_size": len(EVENT_KINDS),
    }


# --------------------------------------------------------------------------
# P2 - coverage: what does a REAL run actually put into the world model?
# --------------------------------------------------------------------------

def probe_world_coverage(tmp: Path) -> dict[str, Any]:
    sandbox = tmp / "repo"
    sandbox.mkdir(parents=True, exist_ok=True)
    (sandbox / "README.md").write_text("# repo\n", encoding="utf-8")
    (sandbox / "notes.txt").write_text("hello\n", encoding="utf-8")
    engine = build_engine(tmp / "coverage.db", sandbox)
    try:
        task = engine.execute_goal("inspect this repository")
        facts = engine.world_monitor.current_state()
        episodes = engine.memory.list_recent(limit=10)
        resources = sorted({r["resource"] for e in episodes for r in e.resources})
        events = engine.storage.list_events(task.id)
        beliefs = engine.cognition.cognition.list_beliefs(limit=50)
        return {
            "task_status": task.status.value,
            "steps_executed": len(task.steps),
            "environment_fact_keys": sorted(facts),
            "environment_fact_count": len(facts),
            "resources_touched": resources,
            "resources_with_a_world_state_fact": [r for r in resources if r in facts],
            "belief_statements": [b.statement for b in beliefs],
            "event_kinds_emitted": sorted({e.kind for e in events}),
            "ex_ante_expectation_events": [
                e.kind for e in events
                if e.kind.startswith("prediction.") or e.kind.endswith(".predicted")
            ],
        }
    finally:
        engine.shutdown()


# --------------------------------------------------------------------------
# P3 - disconfirmation: can evidence LOWER a belief's confidence?
# --------------------------------------------------------------------------

def probe_disconfirmation(tmp: Path) -> dict[str, Any]:
    store = SQLiteCognitiveStore(tmp / "disconf.db")
    try:
        statement = "filesystem.read/read on 'docs/a.md' is achievable"
        first = Belief(belief_id=new_id("belief"), category="semantic",
                       statement=statement, confidence=0.9, importance=0.7)
        store.persist_belief(first)
        revisions = 0
        for _ in range(10):
            lower = Belief(belief_id=new_id("belief"), category="semantic",
                           statement=statement, confidence=0.1, importance=0.7)
            result = store.persist_belief(lower)
            revisions += int(result.created)
        active = [b for b in store.list_beliefs(limit=50) if b.statement == statement]
        return {
            "initial_confidence": 0.9,
            "contradicting_observations": 10,
            "contradicting_confidence": 0.1,
            "new_revisions_written": revisions,
            "active_confidence_after": active[0].confidence if active else None,
            "active_version_after": active[0].version if active else None,
            "confidence_can_decrease": bool(active and active[0].confidence < 0.9),
        }
    finally:
        store.close()


# --------------------------------------------------------------------------
# P4 - attribution: does an EXECUTION failure become a POLICY belief?
# --------------------------------------------------------------------------

def probe_attribution() -> dict[str, Any]:
    ep = _episode("failed", category="execution")
    guidance = build_guidance_for_episode(ep)
    beliefs = DeterministicBeliefDeriver().derive([ep], [], [guidance] if guidance else [])
    return {
        "episode_outcome": ep.outcome,
        "authorization_denials": ep.authorization["denials"],
        "failure_category": ep.failures[0]["category"],
        "guidance_category": guidance.category if guidance else None,
        "guidance_reason": guidance.reason if guidance else None,
        "derived_belief_statements": [b.statement for b in beliefs],
        "attributes_execution_failure_to_policy": any(
            "not permitted by current policy" in b.statement for b in beliefs
        ),
    }


# --------------------------------------------------------------------------
# P5 - contradiction: do incompatible beliefs coexist unnoticed?
# --------------------------------------------------------------------------

def probe_contradiction(tmp: Path) -> dict[str, Any]:
    store = SQLiteCognitiveStore(tmp / "contra.db")
    try:
        deriver = DeterministicBeliefDeriver()
        success = _episode("completed")
        failure = _episode("failed")
        for ep in (success, failure):
            g = build_guidance_for_episode(ep)
            for b in deriver.derive([ep], [], [g] if g else []):
                store.persist_belief(b)
        active = store.list_beliefs(limit=50)
        achievable = [b.statement for b in active if "is achievable" in b.statement]
        forbidden = [b.statement for b in active if "not permitted" in b.statement]
        return {
            "same_resource": "docs/a.md",
            "active_achievable_beliefs": achievable,
            "active_not_permitted_beliefs": forbidden,
            "both_active_simultaneously": bool(achievable and forbidden),
            "store_exposes_contradiction_check": hasattr(store, "contradictions"),
        }
    finally:
        store.close()


# --------------------------------------------------------------------------
# P6 - history: can transitions be reconstructed after the fact?
# --------------------------------------------------------------------------

def probe_change_history(tmp: Path) -> dict[str, Any]:
    store = SQLiteCognitiveStore(tmp / "history.db")
    try:
        monitor = WorldStateMonitor(store)
        t0 = datetime.now(timezone.utc).isoformat()
        monitor.observe("service.status", "up")
        monitor.observe("service.status", "degraded")
        monitor.observe("service.status", "down")
        changes = monitor.changed_since(t0)
        facts = store.list_environment_facts(limit=10)
        return {
            "observations": 3,
            "true_transitions": 2,
            "stored_fact_rows_for_key": len([f for f in facts if f.key == "service.status"]),
            "stored_version": facts[0].version if facts else None,
            "stored_value": facts[0].value if facts else None,
            "changed_since_rows": [c.to_dict() for c in changes],
            "rows_with_a_real_old_value": sum(1 for c in changes if c.old_value is not None),
            "reconstructable_transitions": sum(1 for c in changes if c.old_value is not None),
        }
    finally:
        store.close()


# --------------------------------------------------------------------------
# P7 - staleness: does an OLD fact mislead planning, and does anything check?
# --------------------------------------------------------------------------

def probe_staleness(tmp: Path) -> dict[str, Any]:
    store = SQLiteCognitiveStore(tmp / "stale.db")
    try:
        monitor = WorldStateMonitor(store)
        old = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat()
        store.record_environment_fact(EnvironmentFact(
            fact_id=new_id("fact"), key="registered_capabilities",
            value=["filesystem.read", "email.send"], source="system",
            version=1, observed_at=old,
        ))
        state = monitor.current_state()
        stale = monitor.stale_facts(max_age_days=7.0)
        selector = StrategySelector()
        goal = "use email.send to notify the operator"
        with_stale = selector.select(goal, [], state)
        truth = {"registered_capabilities": {"value": ["filesystem.read"], "version": 2}}
        with_truth = selector.select(goal, [], truth)
        return {
            "fact_age_days": 30,
            "current_state_entry": state.get("registered_capabilities"),
            "current_state_carries_staleness_marker": any(
                k in (state.get("registered_capabilities") or {})
                for k in ("stale", "age_seconds", "ttl", "confidence")
            ),
            "stale_facts_detected_by_diagnostics": [f.key for f in stale],
            "strategy_using_stale_state": with_stale.name,
            "strategy_using_true_state": with_truth.name,
            "stale_state_misleads_planning": with_stale.name != with_truth.name,
        }
    finally:
        store.close()


# --------------------------------------------------------------------------
# P8 - generalization: does ONE failure generalize to unrelated goals?
# --------------------------------------------------------------------------

def probe_generalization() -> dict[str, Any]:
    ep = _episode("failed", resource="docs/a.md")
    guidance = build_guidance_for_episode(ep)
    selector = StrategySelector()
    same = selector.select("read docs/a.md", [], {}, [guidance] if guidance else [])
    other = selector.select("read docs/b.md", [], {}, [guidance] if guidance else [])
    unrelated = selector.select("fetch https://example.com/status", [], {},
                                [guidance] if guidance else [])
    return {
        "evidence_episodes": 1,
        "failed_resource": "docs/a.md",
        "strategy_same_resource": same.name,
        "strategy_different_resource": other.name,
        "strategy_unrelated_capability_goal": unrelated.name,
        "generalizes_from_n1_without_scope_check": (
            other.name != "direct" or unrelated.name != "direct"
        ),
    }


PROBES = {
    "P1_vocabulary": probe_vocabulary,
    "P2_world_coverage": probe_world_coverage,
    "P3_disconfirmation": probe_disconfirmation,
    "P4_attribution": probe_attribution,
    "P5_contradiction": probe_contradiction,
    "P6_change_history": probe_change_history,
    "P7_staleness": probe_staleness,
    "P8_generalization": probe_generalization,
}


def run() -> dict[str, Any]:
    report: dict[str, Any] = {}
    with tempfile.TemporaryDirectory(prefix="arion-wm-audit-") as tmpdir:
        tmp = Path(tmpdir)
        for name, fn in PROBES.items():
            try:
                report[name] = fn(tmp) if fn.__code__.co_argcount else fn()
            except Exception as exc:  # a probe must never hide its own failure
                report[name] = {"error": f"{type(exc).__name__}: {exc}"}
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="emit JSON only")
    args = parser.parse_args()
    report = run()
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
        return 0
    for name, payload in report.items():
        print(f"\n=== {name} ===")
        for key, value in payload.items():
            print(f"  {key}: {json.dumps(value, sort_keys=True)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
