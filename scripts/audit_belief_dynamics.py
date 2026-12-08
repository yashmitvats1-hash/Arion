"""Agent 17 special assignment — how observations become beliefs.

Round 2.1: "Investigate how contradictory observations, execution failures, and
authorization outcomes affect beliefs. Do not expand the world-model
implementation yet."

This probe does NOT touch the world model. It measures the EXISTING
episode -> reflection -> guidance -> belief pipeline and asks three questions:

  Q1  Does an ordinary execution failure produce a PERMISSION belief?
      (It must not: a missing file is not an authorization decision.)
  Q2  What happens when a later observation CONTRADICTS an earlier one?
      (Which belief survives, and can a false one be corrected downward?)
  Q3  Does a genuine authorization denial produce a correct, scoped belief?

Freeze-compliant: read-only w.r.t. production code; temp dirs only.

    .venv/bin/python scripts/audit_belief_dynamics.py
    .venv/bin/python scripts/audit_belief_dynamics.py --json
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from arion.bootstrap import build_engine                       # noqa: E402
from arion.capabilities.registry import CapabilityError        # noqa: E402
from arion.capabilities.http import (                          # noqa: E402
    FakeTransport, HttpResponse, UrlBoundary,
)
from arion.cognition.models import Belief                      # noqa: E402
from arion.orchestration.authz import (                        # noqa: E402
    RelativePathBoundary, ResourcePolicy,
)
from arion.state.models import (                               # noqa: E402
    PlanStep, TaskStatus, VerificationPolicy, new_id, utcnow,
)
from outcome_contract_reference import permission_denial_for   # noqa: E402

FS = "filesystem:path"
PERMISSION_MARKER = "is not permitted by current policy"
ACHIEVABLE_MARKER = "is achievable"


def _beliefs(engine) -> list[dict[str, Any]]:
    if engine.cognition is None:
        return []
    return [
        {"statement": b.statement, "confidence": b.confidence,
         "category": b.category, "version": b.version, "provenance": b.provenance}
        for b in engine.cognition.cognition.list_beliefs(limit=200)
    ]


def _read_task(engine, goal: str, path: str):
    g = engine.submit_goal(goal)
    t = engine.create_task(g)
    t.steps = [PlanStep(
        index=0, intent=f"read {path}", capability="filesystem.read", action="read",
        scope="filesystem:read", params={"path": path},
        verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
    )]
    engine.storage.save_task(t)
    return t


# --------------------------------------------------------------------------- #
# Q1 - error class vs permission belief
# --------------------------------------------------------------------------- #


def q1_error_classes(tmp: Path) -> dict[str, Any]:
    """Four DIFFERENT failure causes. Only one is an authorization decision.

    For each, record whether Arion minted a permission belief, and whether a
    genuine denial event exists to justify one.
    """
    results: dict[str, Any] = {}

    # (a) missing file - an ordinary execution error
    sb = tmp / "q1a"; sb.mkdir(parents=True, exist_ok=True)
    e = build_engine(tmp / "q1a.db", sb)
    try:
        t = _read_task(e, "read absent.txt", "absent.txt")
        e.run_task(t.id)
        ev = e.storage.list_events(t.id)
        results["missing_file"] = {
            "cause": "file does not exist",
            "genuine_denial_event": permission_denial_for(ev, "filesystem.read", "read", "absent.txt"),
            "permission_belief": any(PERMISSION_MARKER in b["statement"] for b in _beliefs(e)),
            "beliefs": [b["statement"] for b in _beliefs(e)],
        }
    finally:
        e.shutdown()

    # (b) network timeout - a transport failure
    sb = tmp / "q1b"; sb.mkdir(parents=True, exist_ok=True)
    url = "https://example.invalid/slow"

    class TimingOut:
        def get(self, u, timeout, max_bytes):
            raise CapabilityError("timed out")

    e = build_engine(
        tmp / "q1b.db", sb,
        policy=ResourcePolicy(
            allowed_scopes={"filesystem:read", "http:get"},
            boundaries={FS: RelativePathBoundary(), "url": UrlBoundary({"https://example.invalid"})},
        ),
    )
    try:
        e.registry.get("http.get").transport = TimingOut()
        t = e.execute_goal(f"fetch {url}")
        ev = e.storage.list_events(t.id)
        results["network_timeout"] = {
            "cause": "transport timeout",
            "genuine_denial_event": permission_denial_for(ev, "http.get", "get", url),
            "permission_belief": any(PERMISSION_MARKER in b["statement"] for b in _beliefs(e)),
            "beliefs": [b["statement"] for b in _beliefs(e)],
        }
    finally:
        e.shutdown()

    # (c) malformed result - verification failure
    sb = tmp / "q1c"; sb.mkdir(parents=True, exist_ok=True)
    (sb / "empty.txt").write_text("", encoding="utf-8")
    e = build_engine(tmp / "q1c.db", sb)
    try:
        t = _read_task(e, "read empty.txt", "empty.txt")
        e.run_task(t.id)
        ev = e.storage.list_events(t.id)
        results["malformed_result"] = {
            "cause": "result fails schema verification",
            "genuine_denial_event": permission_denial_for(ev, "filesystem.read", "read", "empty.txt"),
            "permission_belief": any(PERMISSION_MARKER in b["statement"] for b in _beliefs(e)),
            "beliefs": [b["statement"] for b in _beliefs(e)],
        }
    finally:
        e.shutdown()

    # (d) GENUINE authorization denial - the only legitimate source
    sb = tmp / "q1d"; sb.mkdir(parents=True, exist_ok=True)
    e = build_engine(tmp / "q1d.db", sb)
    try:
        g = e.submit_goal("write report.txt")
        t = e.create_task(g)
        t.steps = [PlanStep(
            index=0, intent="write", capability="filesystem.write", action="write",
            scope="filesystem:write", params={"path": "report.txt", "content": "x"},
            verification=VerificationPolicy("exists"),
        )]
        e.storage.save_task(t)
        e.run_task(t.id)
        ev = e.storage.list_events(t.id)
        results["genuine_denial"] = {
            "cause": "ResourcePolicy denied filesystem:write",
            "genuine_denial_event": permission_denial_for(ev, "filesystem.write", "write", "report.txt"),
            "permission_belief": any(PERMISSION_MARKER in b["statement"] for b in _beliefs(e)),
            "beliefs": [b["statement"] for b in _beliefs(e)],
        }
    finally:
        e.shutdown()

    for name, r in results.items():
        r["correct"] = (r["genuine_denial_event"] is not None) == r["permission_belief"]
    return results


# --------------------------------------------------------------------------- #
# Q2 - contradiction
# --------------------------------------------------------------------------- #


def q2_contradiction(tmp: Path) -> dict[str, Any]:
    """Failure then success on the SAME target: which beliefs remain active?"""
    sb = tmp / "q2"; sb.mkdir(parents=True, exist_ok=True)
    e = build_engine(tmp / "q2.db", sb)
    try:
        t1 = _read_task(e, "read late.txt", "late.txt")
        e.run_task(t1.id)
        after_failure = [b["statement"] for b in _beliefs(e)]

        (sb / "late.txt").write_text("ARRIVED\n", encoding="utf-8")
        t2 = _read_task(e, "read late.txt", "late.txt")
        e.run_task(t2.id)
        after_success = _beliefs(e)

        stmts = [b["statement"] for b in after_success]
        return {
            "after_failure": after_failure,
            "after_success": stmts,
            "still_claims_not_permitted": any(PERMISSION_MARKER in s for s in stmts),
            "now_claims_achievable": any(ACHIEVABLE_MARKER in s for s in stmts),
            "contradiction_persists": (
                any(PERMISSION_MARKER in s and "late.txt" in s for s in stmts)
                and any(ACHIEVABLE_MARKER in s and "late.txt" in s for s in stmts)
            ),
            "active_belief_count": len(stmts),
        }
    finally:
        e.shutdown()


def q2_ratchet(tmp: Path) -> dict[str, Any]:
    """Can a high-confidence FALSE belief be corrected by lower-confidence truth?"""
    sb = tmp / "q2r"; sb.mkdir(parents=True, exist_ok=True)
    e = build_engine(tmp / "q2r.db", sb)
    try:
        store = e.cognition.cognition
        statement = "filesystem.read/read on 'x.txt' is achievable"

        def _b(conf: float) -> Belief:
            return Belief(
                belief_id=new_id("belief"), category="semantic", statement=statement,
                confidence=conf, importance=0.5, provenance={}, source="deterministic",
                created_at=utcnow(),
            )

        store.persist_belief(_b(0.9))          # the false success
        res = store.persist_belief(_b(0.3))    # later, weaker, contradicting truth
        active = [b for b in store.list_beliefs(limit=50) if b.statement == statement]
        return {
            "false_confidence": 0.9,
            "correcting_confidence": 0.3,
            "surviving_confidence": active[0].confidence if active else None,
            "surviving_version": active[0].version if active else None,
            "correction_inserted": res.created,
            "false_belief_uncorrectable": bool(active and active[0].confidence == 0.9),
        }
    finally:
        e.shutdown()


# --------------------------------------------------------------------------- #
# Q3 - does corrected knowledge improve a later decision?
# --------------------------------------------------------------------------- #


def q3_decision_effect(tmp: Path) -> dict[str, Any]:
    """Measure the DECISION, not just the belief text.

    A false 'avoid' belief makes the planner skip a step that would now work.
    This is the operational cost of the misclassification in Q1.
    """
    sb = tmp / "q3"; sb.mkdir(parents=True, exist_ok=True)
    e = build_engine(tmp / "q3.db", sb)
    try:
        # Cycle 1: target absent -> genuine failure.
        g = e.goal_manager.create_goal("read pending.txt")
        e.run_goal(g.id, max_replans=1)
        first = e.goal_manager.get_goal(g.id).status_value

        # The file now appears: the objective is genuinely achievable.
        (sb / "pending.txt").write_text("READY\n", encoding="utf-8")

        g2 = e.goal_manager.create_goal("read pending.txt")
        e.run_goal(g2.id, max_replans=1)
        tasks = e.goal_manager.task_history(g2.id)
        rows = []
        for t in tasks:
            lt = e.storage.load_task(t.id if hasattr(t, "id") else t["task_id"])
            ev = e.storage.list_events(lt.id)
            rows.append({
                "status": lt.status.value,
                "steps": [s.status.value for s in lt.steps],
                "executions": sum(1 for x in ev if x.kind == "capability.executed"),
                "skips": sum(1 for x in ev if x.kind == "step.skipped"),
            })
        return {
            "first_goal_status": first,
            "file_now_exists": True,
            "second_goal_status": e.goal_manager.get_goal(g2.id).status_value,
            "second_goal_cycles": rows,
            "beliefs": [b["statement"] for b in _beliefs(e)],
            "stale_avoid_blocked_real_work": any(
                r["skips"] > 0 and r["executions"] == 0 for r in rows
            ),
        }
    finally:
        e.shutdown()


PROBES = {
    "Q1_error_class_vs_permission_belief": q1_error_classes,
    "Q2_contradiction": q2_contradiction,
    "Q2_confidence_ratchet": q2_ratchet,
    "Q3_decision_effect": q3_decision_effect,
}


def run() -> dict[str, Any]:
    out: dict[str, Any] = {}
    with tempfile.TemporaryDirectory(prefix="arion-belief-dynamics-") as td:
        tmp = Path(td)
        for name, fn in PROBES.items():
            try:
                out[name] = fn(tmp)
            except Exception as exc:
                import traceback
                out[name] = {"error": f"{type(exc).__name__}: {exc}",
                             "traceback": traceback.format_exc()[-1200:]}
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    report = run()
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True, default=str))
        return 0
    print(json.dumps(report, indent=2, sort_keys=True, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
