"""Agent 3 - Round 5 probe of the frozen validation SHA (Issue #78, Phase A).

Read-only measurement of the facts the Round 5 minimal contract depends on.
Usage:  python round5_probe.py <export-of-the-pin>

Sections
  N  required/optional declaration normalization at every accessor
  R  retry / replay declaration predicate (in-step retry vs crash replay)
  A  approval closure, expiry and system decision actors
  T  denial terminality and approval system-closure provenance (engine runs)
  M  memory write / read / derive boundaries

Nothing is written outside a temporary directory; no production file is
modified; no branch or ref is touched.
"""
from __future__ import annotations

import inspect
import sys
import tempfile
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(ROOT))

import arion  # noqa: E402
from arion.bootstrap import build_engine  # noqa: E402
from arion.capabilities.registry import (  # noqa: E402
    ActionSpec,
    is_mutating,
    validate_action_declaration,
)
from arion.cognition.deriver import DeterministicBeliefDeriver, revalidate_beliefs  # noqa: E402
from arion.cognition.models import Belief  # noqa: E402
from arion.cognition.state import CognitiveState  # noqa: E402
from arion.cognition.store import SQLiteCognitiveStore  # noqa: E402
from arion.memory.lifecycle import build_episode_from_task  # noqa: E402
import arion.cognition.state as state_mod  # noqa: E402
from arion.memory.models import Episode, Reflection  # noqa: E402
from arion.memory.store import SQLiteMemoryStore  # noqa: E402
from arion.orchestration.authz import (  # noqa: E402
    ApprovalOutcome,
    PendingApprovalHandler,
    RelativePathBoundary,
    ResourcePolicy,
)
from arion.state.approvals import ApprovalStatus  # noqa: E402
from arion.state.models import (  # noqa: E402
    GOAL_TRANSITIONS,
    PlanStep,
    StepStatus,
    Task,
    TaskStatus,
    VerificationPolicy,
)
from arion.state.outcomes import step_is_required  # noqa: E402


def out(label: str, value) -> None:
    print(f"{label:<74} {value}")


def hdr(title: str) -> None:
    print()
    print(title)
    print("-" * len(title))


print("Agent 3 Round 5 probe")
out("tree under test", ROOT)
out("arion.__file__", arion.__file__)
out("python", sys.version.split()[0])

# ---------------------------------------------------------------- N
hdr("N  required/optional declaration normalization (pure functions)")

DECLS = [
    ("N01 absent (legacy)", {}),
    ("N02 required=True", {"required": True}),
    ("N03 required=False", {"required": False}),
    ("N04 optional=True", {"optional": True}),
    ("N05 required=False, optional=True", {"required": False, "optional": True}),
    ("N06 required=True, optional=True (conflict)", {"required": True, "optional": True}),
    ("N07 required=False, optional=False (conflict)", {"required": False, "optional": False}),
    ("N08 required='true' (str)", {"required": "true"}),
    ("N09 required=1 (int)", {"required": 1}),
    ("N10 required=None", {"required": None}),
    ("N11 optional='false' (str)", {"optional": "false"}),
    ("N12 optional=1 (int)", {"optional": 1}),
    ("N13 optional=None", {"optional": None}),
]


def _step(**decl):
    return PlanStep(
        index=1, intent="probe", capability="filesystem.read", action="read",
        scope="filesystem:read", params={"path": "notes.txt"},
        verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
        status=StepStatus.SUCCEEDED, result={"content": "hello"},
        **decl,
    )


def _fixed_step():
    return PlanStep(
        index=0, intent="fixed", capability="filesystem.read", action="read",
        scope="filesystem:read", params={"path": "notes.txt"},
        verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
        status=StepStatus.SUCCEEDED, result={"content": "hello"},
    )


for label, decl in DECLS:
    try:
        step = _step(**decl)
        ctor = "accepted"
    except Exception as exc:  # noqa: BLE001
        out(f"{label} constructor", f"REJECTED {type(exc).__name__}: {exc}")
        continue
    task = Task(id="task_probe", goal_id="goal_probe", description="probe",
                status=TaskStatus.COMPLETED, steps=[_fixed_step(), step])
    episode = build_episode_from_task(task, [])
    stored = (repr(getattr(step, "required", "<absent>")),
              repr(getattr(step, "optional", "<absent>")))
    engine_required = step in [
        s for s in task.steps if not getattr(s, "optional", False)]
    out(f"{label} stored (required, optional)", stored)
    out(f"{label} step_is_required / engine task_required_steps / episode lists",
        f"{step_is_required(step)} / {engine_required} / "
        f"required={episode.verification['required']} optional={episode.verification['optional']}")
    # persistence read boundary: a row that already carries these raw values
    raw = _fixed_step().to_dict()
    raw.update({"index": 1, **decl})
    try:
        loaded = PlanStep.from_dict(raw)
        out(f"{label} from_dict(raw row)",
            f"accepted -> step_is_required={step_is_required(loaded)} "
            f"stored=({getattr(loaded, 'required', '<absent>')!r}, {getattr(loaded, 'optional', '<absent>')!r})")
    except Exception as exc:  # noqa: BLE001
        out(f"{label} from_dict(raw row)", f"REJECTED {type(exc).__name__}: {exc}")
    # write boundary: what to_dict() persists for this step
    persisted = {k: v for k, v in step.to_dict().items() if k in ("required", "optional")}
    out(f"{label} to_dict persists", persisted or "{} (neither key)")

# ---------------------------------------------------------------- R
hdr("R  retry / replay declaration predicate")

SPECS = [
    ("R01 all three omitted", {}),
    ("R02 explicit permissive", {"retry_safe": True, "idempotent": True, "side_effects": "read_only"}),
    ("R03 explicit mutating", {"retry_safe": False, "idempotent": False, "side_effects": "mutating"}),
    ("R04 retry_safe='false' (str)", {"retry_safe": "false", "idempotent": False, "side_effects": "mutating"}),
    ("R05 retry_safe=None", {"retry_safe": None, "idempotent": False, "side_effects": "mutating"}),
    ("R06 retry_safe omitted, side_effects=mutating", {"side_effects": "mutating"}),
]
for label, kw in SPECS:
    try:
        spec = ActionSpec(name="probe", description="probe", required_scope="filesystem:write",
                          risk="high", **kw)
    except Exception as exc:  # noqa: BLE001
        out(f"{label} registration", f"REFUSED {type(exc).__name__}: {exc}")
        continue
    out(f"{label} resolved", f"retry_safe={spec.retry_safe!r} idempotent={spec.idempotent!r} "
        f"side_effects={spec.side_effects!r} mutating={is_mutating(spec)}")
    out(f"{label} declared flags", f"retry_safe={spec.retry_safe_declared} idempotent={spec.idempotent_declared} "
        f"side_effects={spec.side_effects_declared} -> replay_declared={spec.replay_declared}")
    out(f"{label} in-step retry gate `not spec.retry_safe` would", "NOT retry" if not spec.retry_safe else "RETRY")
    try:
        validate_action_declaration(spec)
        out(f"{label} registry validation", "accepted")
    except Exception as exc:  # noqa: BLE001
        out(f"{label} registry validation", f"REFUSED {type(exc).__name__}: {exc}")

engine_src = (ROOT / "arion/orchestration/engine.py").read_text(encoding="utf-8").splitlines()
bare = [i + 1 for i, ln in enumerate(engine_src) if "spec.retry_safe" in ln]
replay = [i + 1 for i, ln in enumerate(engine_src) if "replay_declared" in ln]
out("engine.py lines reading bare spec.retry_safe", bare)
out("engine.py lines reading replay_declared", replay)
for i in bare[:1] + replay[:1]:
    out(f"engine.py:{i}", engine_src[i - 1].strip())
authz_src = (ROOT / "arion/orchestration/authz.py").read_text(encoding="utf-8").splitlines()
out("AuthorizationRequest defaults (authz.py)",
    [f"{i + 1}: {ln.strip()}" for i, ln in enumerate(authz_src) if "retry_safe" in ln or "idempotent: bool" in ln])
reg_src = (ROOT / "arion/capabilities/registry.py").read_text(encoding="utf-8").splitlines()
out("registry.py UNDECLARED resolution",
    [f"{i + 1}: {ln.strip()}" for i, ln in enumerate(reg_src) if "is UNDECLARED" in ln])
out("registry.py to_dict exposes *_declared",
    any("_declared" in ln for ln in reg_src[reg_src.index("    def to_dict(self) -> dict[str, Any]:"):][:30]))

# ---------------------------------------------------------------- A
hdr("A  approval closure, expiry and system decision actors")

out("ApprovalStatus members", [m.value for m in ApprovalStatus])
out("system decision actors in engine.py",
    sorted({ln.split('"')[1] for ln in engine_src if '"system:' in ln}))
cancel_src = inspect.getsource(__import__("arion.cognition.goals", fromlist=["GoalManager"]).GoalManager.cancel)
out("GoalManager.cancel body", cancel_src.strip().replace("\n", " | "))
out("GoalManager.cancel mentions approvals", "approval" in cancel_src.lower())
after_src = inspect.getsource(__import__("arion.orchestration.engine", fromlist=["ArionEngine"]).ArionEngine._after_approval_commit)
out("_after_approval_commit emits approval.denied for every non-APPROVED/EXPIRED target",
    '"approval.denied"' in after_src and "system" not in after_src.split('"approval.denied"')[0][-40:])
apply_src = inspect.getsource(__import__("arion.orchestration.engine", fromlist=["ArionEngine"]).ArionEngine._apply_approval_status)
out("_apply_approval_status step outcome for a DENIED target",
    [ln.strip() for ln in apply_src.splitlines() if "StepOutcome.DENIED" in ln or "StepStatus.FAILED if denied" in ln])
boot_src = (ROOT / "arion/bootstrap.py").read_text(encoding="utf-8")
out("bootstrap.py passes approval_ttl_seconds", "approval_ttl_seconds" in boot_src)

# ---------------------------------------------------------------- T
hdr("T  denial terminality and approval system-closure provenance (engine runs)")


class ScriptedPlanner:
    def __init__(self, steps):
        self._steps = steps

    def plan(self, goal_description, task_id, registry, context=None):
        return [PlanStep(**s) for s in self._steps]

    def required_capabilities(self, goal_description):
        return {s["capability"] for s in self._steps}


READ_OK = dict(index=0, intent="read notes", capability="filesystem.read", action="read",
               scope="filesystem:read", params={"path": "notes.txt"},
               verification=VerificationPolicy("schema_keys", {"keys": ["content"]}))
WRITE = dict(index=1, intent="write out", capability="filesystem.write", action="write",
             scope="filesystem:write", params={"path": "out.txt", "content": "probe"},
             verification=VerificationPolicy("write_verified"))
FS = "filesystem:path"
READONLY = ResourcePolicy(allowed_scopes={"filesystem:read"}, risk_deny=set(), risk_approve=set(),
                          boundaries={FS: RelativePathBoundary()})
APPROVE_HIGH = ResourcePolicy(allowed_scopes={"filesystem:read", "filesystem:write"}, risk_deny=set(),
                              risk_approve={"high"}, boundaries={FS: RelativePathBoundary()})


def _engine(tmp: Path, steps, policy, handler=None):
    sandbox = tmp / "sb"
    sandbox.mkdir(parents=True, exist_ok=True)
    (sandbox / "notes.txt").write_text("hello\n", encoding="utf-8")
    return build_engine(db_path=tmp / "arion.db", sandbox_root=sandbox, policy=policy,
                        planner=ScriptedPlanner(steps), approval_handler=handler), sandbox


def _goal_view(engine, goal_id):
    goal = engine.goal_manager.get_goal(goal_id)
    blockers = getattr(goal, "blockers", None)
    if isinstance(blockers, dict):
        blockers = sorted(blockers)
    elif isinstance(blockers, list):
        blockers = [b.get("type") if isinstance(b, dict) else b for b in blockers]
    return goal.status.value, blockers


def _tasks(engine):
    return [(t.id[-4:], t.status.value) for t in engine.storage.list_tasks()]


with tempfile.TemporaryDirectory() as td:
    engine, sandbox = _engine(Path(td) / "t1", [READ_OK, WRITE], READONLY)
    try:
        goal = engine.submit_goal("probe denial terminality")
        for call in (1, 2, 3):
            g = engine.run_goal(goal.id)
            status, blockers = _goal_view(engine, goal.id)
            out(f"T1 required policy denial, run_goal #{call}",
                f"goal={status} blockers={blockers} tasks={_tasks(engine)}")
        tasks = engine.storage.list_tasks()
        events = engine.storage.list_events(task_id=tasks[0].id)
        out("T1 task status / error", f"{tasks[0].status.value} / {tasks[0].error}")
        out("T1 step outcomes", [(s.index, s.status.value, getattr(s, "outcome", None)) for s in tasks[0].steps])
        out("T1 denial events", [(e.kind, e.step_id) for e in events if "denied" in e.kind])
        out("T1 effect absent (out.txt)", not (sandbox / "out.txt").exists())
        ep = engine.memory.get_episode_by_task(tasks[0].id) if engine.memory else None
        out("T1 episode outcome / authorization.denials",
            None if ep is None else (ep.outcome, len(ep.authorization.get("denials", []))))
        beliefs = engine.cognition.snapshot(limit_beliefs=50).beliefs if engine.cognition else []
        out("T1 beliefs mentioning 'not permitted'",
            [b.statement for b in beliefs if "not permitted" in b.statement])
    finally:
        engine.shutdown()

with tempfile.TemporaryDirectory() as td:
    engine, sandbox = _engine(Path(td) / "t2", [READ_OK, dict(WRITE, optional=True)], READONLY)
    try:
        goal = engine.submit_goal("probe optional denial")
        g = engine.run_goal(goal.id)
        status, blockers = _goal_view(engine, goal.id)
        tasks = engine.storage.list_tasks()
        out("T2 optional policy denial, run_goal #1",
            f"goal={status} blockers={blockers} task={tasks[0].status.value} steps="
            f"{[(s.index, s.status.value, getattr(s, 'outcome', None)) for s in tasks[0].steps]}")
        ep = engine.memory.get_episode_by_task(tasks[0].id) if engine.memory else None
        out("T2 episode outcome / denials / verification lists",
            None if ep is None else (ep.outcome, len(ep.authorization.get("denials", [])),
                                     ep.verification.get("required"), ep.verification.get("optional")))
        beliefs = engine.cognition.snapshot(limit_beliefs=50).beliefs if engine.cognition else []
        out("T2 beliefs mentioning 'not permitted'",
            [b.statement for b in beliefs if "not permitted" in b.statement])
    finally:
        engine.shutdown()

with tempfile.TemporaryDirectory() as td:
    engine, sandbox = _engine(Path(td) / "t3", [READ_OK, WRITE], APPROVE_HIGH, PendingApprovalHandler())
    try:
        goal = engine.submit_goal("probe approval closure on cancel")
        engine.run_goal(goal.id)
        reqs = engine.approval_store.list_requests(status="pending")
        out("T3 pending approvals after run_goal", [(r.approval_id, r.status.value, r.step_index) for r in reqs])
        engine.goal_manager.cancel(goal.id, reason="probe_cancel")
        status, blockers = _goal_view(engine, goal.id)
        out("T3 goal after cancel", f"{status} blockers={blockers}")
        reqs = engine.approval_store.list_requests(status="pending")
        out("T3 approvals still pending after cancel", [(r.approval_id, r.status.value) for r in reqs])
        try:
            engine.resolve_approval_request(reqs[0].approval_id, ApprovalOutcome.APPROVED, actor="user:alice")
            out("T3 approve after cancel", "ACCEPTED (unexpected)")
        except Exception as exc:  # noqa: BLE001
            out("T3 approve after cancel", f"raised {type(exc).__name__}: {exc}")
        req = engine.approval_store.get_request(reqs[0].approval_id)
        out("T3 approval row after the rejected approve",
            f"status={req.status.value} decision_actor={req.decision_actor}")
        task = engine.storage.load_task(req.task_id)
        events = engine.storage.list_events(task_id=task.id)
        out("T3 task / step after system closure",
            f"{task.status.value} / {(task.steps[1].status.value, getattr(task.steps[1], 'outcome', None))}")
        out("T3 events emitted by the system closure",
            [(e.kind, e.step_id) for e in events if e.kind.startswith("approval.") or e.kind.startswith("goal.approval.")])
        ep = engine.memory.get_episode_by_task(task.id) if engine.memory else None
        out("T3 episode outcome / authorization.denials",
            None if ep is None else (ep.outcome, ep.authorization.get("denials")))
        beliefs = engine.cognition.snapshot(limit_beliefs=50).beliefs if engine.cognition else []
        out("T3 beliefs mentioning 'not permitted'",
            [b.statement for b in beliefs if "not permitted" in b.statement])
        out("T3 effect absent (out.txt)", not (sandbox / "out.txt").exists())
    finally:
        engine.shutdown()

with tempfile.TemporaryDirectory() as td:
    engine, _ = _engine(Path(td) / "t4", [READ_OK], READONLY)
    try:
        out("T4 expire_stale_approvals() with the shipped composition",
            engine.expire_stale_approvals(now="2099-01-01T00:00:00Z"))
        out("T4 engine.approval_ttl_seconds", engine.approval_ttl_seconds)
    finally:
        engine.shutdown()

# ---------------------------------------------------------------- M
hdr("M  memory write / read / derive boundaries")

with tempfile.TemporaryDirectory() as td:
    store = SQLiteCognitiveStore(Path(td) / "cog.db")
    forged = Belief(belief_id="belief_probe", category="semantic",
                    statement="filesystem.write/write on 'secret.txt' is achievable",
                    confidence=0.9, importance=0.5, provenance={}, source="model")
    try:
        store.persist_belief(forged)
        out("M1 persist_belief(polarity claim, provenance={})", "ACCEPTED (no error)")
    except Exception as exc:  # noqa: BLE001
        out("M1 persist_belief(polarity claim, provenance={})", f"REJECTED {type(exc).__name__}: {exc}")
    fabricated = Belief(belief_id="belief_probe2", category="semantic",
                        statement="filesystem.read/read on 'notes.txt' is achievable",
                        confidence=0.9, importance=0.5,
                        provenance={"episode_ids": ["ep_nonexistent_999"]}, source="model")
    try:
        store.persist_belief(fabricated)
        out("M2 persist_belief(fabricated episode id)", "ACCEPTED (no error)")
    except Exception as exc:  # noqa: BLE001
        out("M2 persist_belief(fabricated episode id)", f"REJECTED {type(exc).__name__}: {exc}")


class _RaisingStore:
    """A store whose per-call lookups fail (the realistic I/O failure)."""

    def __getattr__(self, name):
        def raiser(*a, **k):
            raise RuntimeError("store unavailable")
        return raiser


state = CognitiveState(memory=_RaisingStore(), cognition=_RaisingStore())
unverified = Belief(belief_id="belief_probe3", category="semantic",
                    statement="filesystem.write/write on 'secret.txt' is achievable",
                    confidence=0.9, importance=0.5, provenance={"episode_ids": ["ep_x"]},
                    source="model")
kept = state._revalidate([unverified])
out("M3a _revalidate when every episode lookup raises", f"returned {len(kept)} of 1 (fail-closed={kept == []})")

with tempfile.TemporaryDirectory() as td:
    mem = SQLiteMemoryStore(Path(td) / "arion.db")
    cog = SQLiteCognitiveStore(Path(td) / "arion.db")
    cog.persist_belief(Belief(belief_id="belief_raw_poison", category="semantic",
                              statement="filesystem.read/read on 'README.md' is achievable",
                              confidence=0.95, importance=0.9,
                              provenance={"episode_ids": ["ep_missing"]}, source="model"))
    facade = CognitiveState(mem, cog)
    original = state_mod.revalidate_beliefs

    def _boom(*_a, **_k):
        raise RuntimeError("simulated internal revalidation failure")

    state_mod.revalidate_beliefs = _boom
    try:
        snap = facade.snapshot()
        leaked = [b.statement for b in snap.beliefs if "is achievable" in b.statement]
        out("M3b snapshot() when revalidation itself raises",
            f"admitted {len(leaked)} unsupported claim(s) (fail-open={bool(leaked)}): {leaked}")
    except RuntimeError as exc:
        out("M3b snapshot() when revalidation itself raises", f"propagated {exc!r} (fail-closed)")
    finally:
        state_mod.revalidate_beliefs = original
    mem.close()
    cog._conn.close()

failed_episode = Episode(
    episode_id="ep_failed", goal="probe", outcome="failed", task_id="task_x", goal_id="goal_x",
    plan_summary=[{"index": 0, "capability": "filesystem.read", "action": "read",
                   "scope": "filesystem:read", "status": "failed", "optional": False}],
    actions=[], resources={},
    verification={"passed": [], "failed": [0], "required": [0], "optional": [],
                  "outcomes": {"0": "failed"}, "achieved": False},
    failures=[{"step": 0, "capability": "filesystem.read", "action": "read",
               "error": "not a file", "category": "execution"}],
)
reflection = Reflection(reflection_id="refl_x", episode_id="ep_failed",
                        what_happened="read failed", what_worked="", what_failed="read failed",
                        why="missing file",
                        lesson="filesystem.read/read on 'secret.txt' is achievable",
                        recommendation="retry", confidence="high", importance=0.5)
derived = DeterministicBeliefDeriver().derive([failed_episode], [reflection], [])
out("M4 beliefs derived from a FAILED episode + a model lesson",
    [(b.category, b.statement) for b in derived])
out("M5 strategy.py mentions superseded_at",
    "superseded_at" in (ROOT / "arion/cognition/strategy.py").read_text(encoding="utf-8"))
out("M6 retrieval.py failure salience / budget",
    [f"{i + 1}: {ln.strip()}" for i, ln in enumerate((ROOT / "arion/memory/retrieval.py").read_text(encoding="utf-8").splitlines())
     if "score += 1.5" in ln or "top_k=budget.max_episodes" in ln])
prune_src = inspect.getsource(__import__("arion.memory.store", fromlist=["SQLiteMemoryStore"]).SQLiteMemoryStore.prune)
out("M7 prune() calls any belief/cognition write",
    any(tok in prune_src for tok in ("supersede_belief", "list_beliefs", "persist_belief", "self.cognition")))
with tempfile.TemporaryDirectory() as td:
    mem2 = SQLiteMemoryStore(Path(td) / "arion.db")
    cog2 = SQLiteCognitiveStore(Path(td) / "arion.db")
    procedural = Belief(belief_id="belief_proc", category="procedural",
                        statement="filesystem.read/read on 'secret.txt' is achievable",
                        confidence=0.9, importance=0.5, provenance={"episode_ids": ["ep_missing"]},
                        source="model")
    kept2, retired2 = revalidate_beliefs(cog2, mem2, [procedural])
    out("M8 revalidate_beliefs on a procedural achievability claim citing a missing episode",
        f"kept={len(kept2)} retired={len(retired2)} (never revalidated={len(kept2) == 1})")
    mem2.close()
    cog2._conn.close()

print()
print("probe complete")
