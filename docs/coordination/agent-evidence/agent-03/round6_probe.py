"""Agent 3 - Round 6 probe of the frozen validation SHA (Issue #79, P0).

Read-only measurement of the facts the prior-verified-effect preservation rule
depends on. Usage:  python round6_probe.py <export-of-the-pin>

Sections
  S  can the pin represent a completed effect at all? (model, storage, tokens)
  D  the shipped declaration catalogue and the two predicates
  U  unknown-outcome handling (interrupted attempts, acknowledgement)
  P  preservation behaviour: the Agent 25 replay shape, its control, and the
     same-resource / different-payload counterexample

Nothing is written outside a temporary directory; no production file is
modified; no branch or ref is touched.
"""
from __future__ import annotations

import dataclasses
import inspect
import re
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(ROOT))

import arion  # noqa: E402
from arion.bootstrap import build_engine  # noqa: E402
from arion.capabilities.registry import ActionSpec  # noqa: E402
from arion.orchestration.authz import (  # noqa: E402
    AutoApproveHandler,
    RelativePathBoundary,
    ResourcePolicy,
)
from arion.state.models import PlanStep, VerificationPolicy  # noqa: E402

FS = "filesystem:path"
POLICY = ResourcePolicy(allowed_scopes={"filesystem:read", "filesystem:write"},
                        risk_deny=set(), risk_approve={"high"},
                        boundaries={FS: RelativePathBoundary()})


def out(label: str, value) -> None:
    print(f"{label:<78} {value}")


def hdr(title: str) -> None:
    print()
    print(title)
    print("-" * len(title))


print("Agent 3 Round 6 probe")
out("tree under test", ROOT)
out("arion.__file__", arion.__file__)
out("python", sys.version.split()[0])

TOKENS = ("receipt", "effect_id", "preserved_from", "already_completed",
          "completed_effect", "effect_digest", "occurrence", "preserv")

# ---------------------------------------------------------------- S
hdr("S  can the pin represent a completed effect?")

fields = [f.name for f in dataclasses.fields(PlanStep)]
out("PlanStep fields", fields)
out("PlanStep fields matching a receipt/effect/occurrence token",
    [f for f in fields if any(t in f for t in TOKENS)])
task_fields = [f.name for f in dataclasses.fields(__import__(
    "arion.state.models", fromlist=["Task"]).Task)]
out("Task fields", task_fields)
out("Task fields matching a receipt/effect/occurrence token",
    [f for f in task_fields if any(t in f for t in TOKENS)])

hits = {}
for t in TOKENS:
    n = 0
    for p in (ROOT / "arion").rglob("*.py"):
        n += len(re.findall(t, p.read_text(encoding="utf-8")))
    hits[t] = n
out("token occurrences in arion/**/*.py", hits)

with tempfile.TemporaryDirectory() as td:
    db = Path(td) / "tables.db"
    from arion.state.store import SQLiteStorage
    st = SQLiteStorage(db)
    con = sqlite3.connect(str(db))
    tables = sorted(r[0] for r in con.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"))
    con.close()
    st.close()
out("storage tables", tables)
out("table count", len(tables))
out("tables matching a receipt/effect token",
    [t for t in tables if any(tok in t for tok in TOKENS)])

from arion.orchestration.engine import ArionEngine  # noqa: E402
out("ArionEngine.create_task signature", str(inspect.signature(ArionEngine.create_task)))
out("create_task mentions a parent/lineage parameter",
    any(k in inspect.signature(ArionEngine.create_task).parameters
        for k in ("parent", "parent_task_id", "supersedes", "lineage")))
out("engine source mentions 'preserv'", len(re.findall(
    "preserv", (ROOT / "arion/orchestration/engine.py").read_text(encoding="utf-8"))))

# ---------------------------------------------------------------- D
hdr("D  shipped declarations and the two predicates")

with tempfile.TemporaryDirectory() as td:
    eng = build_engine(db_path=Path(td) / "t.db", sandbox_root=Path(td), policy=POLICY)
    cat = []
    for cap_name in eng.registry.list():
        for spec in eng.registry.get(cap_name).actions:
            cat.append((cap_name, spec.name, spec.side_effects, spec.idempotent,
                        spec.retry_safe, spec.replay_declared,
                        spec.side_effects_declared, spec.idempotent_declared,
                        spec.retry_safe_declared))
    if hasattr(eng, "shutdown"):
        eng.shutdown()
for row in cat:
    out(f"spec {row[0]}.{row[1]}",
        f"side_effects={row[2]} idempotent={row[3]} retry_safe={row[4]} "
        f"replay_declared={row[5]} declared={row[6]}/{row[7]}/{row[8]}")
out("shipped action count", len(cat))
out("shipped mutating actions", [(r[0], r[1]) for r in cat if r[2] not in ("none", "read_only")])
out("shipped mutating actions declared repeatable",
    [(r[0], r[1]) for r in cat
     if r[2] not in ("none", "read_only") and r[3] is True and r[4] is True])
out("ActionSpec.to_dict() keys", sorted(ActionSpec(
    name="x", description="x", required_scope="s").to_dict().keys()))
out("to_dict() exposes *_declared", any(k.endswith("_declared") for k in ActionSpec(
    name="x", description="x", required_scope="s").to_dict()))

eng_src = (ROOT / "arion/orchestration/engine.py").read_text(encoding="utf-8").splitlines()
bare = [i + 1 for i, ln in enumerate(eng_src) if re.search(r"\bspec\.retry_safe\b", ln)]
aware = [i + 1 for i, ln in enumerate(eng_src)
         if re.search(r"replay_declared|is_declared_retry_safe", ln)]
out("engine.py bare `spec.retry_safe` reads (lines)", bare)
out("engine.py declaration-aware reads (lines)", aware)

# ---------------------------------------------------------------- U
hdr("U  unknown-outcome handling")

settle = inspect.getsource(ArionEngine._settle_interrupted_mutations)
requeue = inspect.getsource(ArionEngine._recover_interrupted_steps)
ack = inspect.getsource(ArionEngine.acknowledge_recovery)
out("_settle_interrupted_mutations exists", True)
out("its docstring: retry_safe governs a REPORTED failure",
    "retry_safe`` governs a REPORTED failure" in settle)
out("_recover_interrupted_steps docstring names replay_declared",
    "replay_declared" in requeue)
out("_recover_interrupted_steps: absence of an attempt record proves never invoked",
    "its absence proves the capability never ran" in requeue)
out("acknowledge_recovery signature", str(inspect.signature(ArionEngine.acknowledge_recovery)))
out("acknowledge_recovery: acknowledgement is NOT authorization",
    "acknowledgement is NOT" in ack)
out("recovery statuses", [s.value for s in __import__(
    "arion.state.recovery", fromlist=["RecoveryStatus"]).RecoveryStatus])

# ---------------------------------------------------------------- P
hdr("P  preservation behaviour (engine runs on a temporary sandbox)")


class ScriptedPlanner:
    last_source = "deterministic"
    last_transformation = None

    def __init__(self, steps):
        self._steps = steps

    def plan(self, goal_description, task_id, registry, context=None):
        return [PlanStep(**s) for s in self._steps]

    def required_capabilities(self, goal_description):
        return {s["capability"] for s in self._steps}


def append_step(index, content, path="notes.txt"):
    return dict(index=index, intent=f"append {content.strip()}", capability="filesystem.append",
                action="append", scope="filesystem:write",
                params={"path": path, "content": content, "create": True},
                verification=VerificationPolicy("append_verified"))


def read_step(index, path="followup.txt"):
    return dict(index=index, intent="read followup", capability="filesystem.read",
                action="read", scope="filesystem:read", params={"path": path},
                verification=VerificationPolicy("schema_keys", {"keys": ["content"]}))


def engine_for(root: Path, steps):
    sandbox = root / "sb"
    sandbox.mkdir(parents=True, exist_ok=True)
    return build_engine(db_path=root / "arion.db", sandbox_root=sandbox, policy=POLICY,
                        planner=ScriptedPlanner(steps),
                        approval_handler=AutoApproveHandler()), sandbox


def marker_lines(sandbox: Path):
    p = sandbox / "notes.txt"
    if not p.exists():
        return []
    return [ln for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()]


def trace(engine, goal_id):
    gm = engine.goal_manager
    tasks = gm.task_history(goal_id)
    return [{"task": t.id[:12], "status": t.status.value,
             "steps": [(s.index, s.status.value, s.outcome) for s in t.steps]}
            for t in tasks]


def run_replay(root: Path):
    plan1 = [append_step(0, "marker-A\n"), read_step(1)]
    engine, sandbox = engine_for(root, plan1)
    goal = engine.submit_goal("append once, then read the follow-up")
    g1 = engine.run_goal(goal.id)
    t1 = trace(engine, goal.id)
    after1 = marker_lines(sandbox)
    (sandbox / "followup.txt").write_text("followup is now available\n", encoding="utf-8")
    engine.close() if hasattr(engine, "close") else None
    engine2, sandbox2 = engine_for(root, plan1)
    g2 = engine2.run_goal(goal.id)
    t2 = trace(engine2, goal.id)
    after2 = marker_lines(sandbox2)
    return {"cycle1_goal": g1.status.value, "cycle2_goal": g2.status.value,
            "tasks": t2, "after_cycle1": after1, "after_cycle2": after2,
            "task_count": len(t2), "replayed": len(after2) > len(after1)}


def run_control(root: Path):
    plan = [append_step(0, "marker-A\n"), read_step(1)]
    engine, sandbox = engine_for(root, plan)
    (sandbox / "followup.txt").write_text("followup is available\n", encoding="utf-8")
    goal = engine.submit_goal("append once, then read the follow-up")
    g1 = engine.run_goal(goal.id)
    g2 = engine.run_goal(goal.id)
    return {"goal": g2.status.value, "tasks": trace(engine, goal.id),
            "lines": marker_lines(sandbox), "task_count": len(trace(engine, goal.id))}


def run_same_resource(root: Path):
    plan1 = [append_step(0, "marker-A\n"), read_step(1)]
    engine, sandbox = engine_for(root, plan1)
    goal = engine.submit_goal("append A, then read; later also append B")
    engine.run_goal(goal.id)
    after1 = marker_lines(sandbox)
    (sandbox / "followup.txt").write_text("followup is now available\n", encoding="utf-8")
    if hasattr(engine, "close"):
        engine.close()
    plan2 = [append_step(0, "marker-A\n"), append_step(1, "marker-B\n"), read_step(2)]
    engine2, sandbox2 = engine_for(root, plan2)
    g2 = engine2.run_goal(goal.id)
    after2 = marker_lines(sandbox2)
    return {"cycle2_goal": g2.status.value, "after_cycle1": after1, "after_cycle2": after2,
            "task_count": len(trace(engine2, goal.id))}


with tempfile.TemporaryDirectory() as td:
    r = run_replay(Path(td) / "replay")
out("P1 cycle-1 goal status", r["cycle1_goal"])
out("P1 cycle-2 goal status", r["cycle2_goal"])
out("P1 task count", r["task_count"])
out("P1 marker lines after cycle 1", r["after_cycle1"])
out("P1 marker lines after cycle 2", r["after_cycle2"])
out("P1 verified effect replayed", r["replayed"])
for t in r["tasks"]:
    out("P1 task row", t)

with tempfile.TemporaryDirectory() as td:
    c = run_control(Path(td) / "control")
out("P2 control goal status", c["goal"])
out("P2 control task count", c["task_count"])
out("P2 control marker lines", c["lines"])
for t in c["tasks"]:
    out("P2 task row", t)

with tempfile.TemporaryDirectory() as td:
    s = run_same_resource(Path(td) / "same")
out("P3 cycle-2 goal status", s["cycle2_goal"])
out("P3 lines after cycle 1", s["after_cycle1"])
out("P3 lines after cycle 2", s["after_cycle2"])
out("P3 expected under the Round 6 rule", ["marker-A", "marker-B"])
out("P3 task count", s["task_count"])

print()
print("probe complete")
