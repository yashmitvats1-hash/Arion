"""Agent-4 round 2.1 - canonical outcome truth: permanent repro harness.

Reproduces the 12 central failure cases through the REAL engine
(arion.bootstrap.build_engine) and the REAL memory pipeline, on ANY tree:

    ARION_ROOT=/path/to/tree  python scripts/agent4_round21_outcome_truth_repro.py

(default ARION_ROOT = this repository's root; no network - HTTP uses
FakeTransport; deterministic; ~2 s; writes only to a temp dir.)

Evidence transcripts of the two runs recorded this round (baseline main@8e490ef
and PR #30 head 5c77a23) live in docs/agent_reports/evidence/. The gate tests
are the permanent executable form: tests/test_agent4_outcome_truth_regression.py.
This script is test/evidence tooling - it changes no production code.
"""
import os, sys, json, tempfile, dataclasses
from pathlib import Path
sys.path.insert(0, os.environ.get("ARION_ROOT", str(Path(__file__).resolve().parent.parent)))

from arion.bootstrap import build_engine
from arion.capabilities.append import FilesystemAppendCapability
from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.git import GitLogCapability
from arion.capabilities.http import (FakeTransport, HttpGetCapability,
                                     HttpResponse, UrlBoundary)
from arion.capabilities.registry import CapabilityRegistry
from arion.capabilities.search import FilesystemSearchCapability
from arion.capabilities.write import FilesystemWriteCapability
from arion.cognition.deriver import DeterministicBeliefDeriver
from arion.cognition.goals import GoalManager
from arion.cognition.models import Belief
from arion.cognition.progress import DeterministicProgressEvaluator
from arion.cognition.state import CognitiveState
from arion.cognition.store import SQLiteCognitiveStore
from arion.cognition.strategy import StrategySelector
from arion.cognition.world_state import WorldStateMonitor
from arion.intelligence.planner import DeterministicPlanner
from arion.intelligence.router import DeterministicRouter
from arion.memory.guidance import DeterministicMemoryGuidance
from arion.memory.lifecycle import build_episode_from_task
from arion.memory.models import PlanningContext
from arion.memory.reflector import DeterministicReflector
from arion.memory.retrieval import MemoryRetriever, build_planning_context
from arion.memory.store import SQLiteMemoryStore
from arion.observability.events import AuditEvent, EventLogger
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.orchestration.engine import ArionEngine
from arion.runtime.lifecycle import ResourceLifecycle
from arion.state.models import (PlanStep, StepStatus, Task, TaskStatus,
                                VerificationPolicy, new_id, utcnow)
from arion.state.recovery import RecoveryStatus
from arion.state.store import SQLiteStorage

RESULTS = []
def verdict(case, name, state, evidence):
    RESULTS.append((case, name, state))
    print(f"\n--- CASE {case}: {name} -> {state}")
    for line in evidence:
        print("   ", line)

def make_sandbox(root: Path):
    root.mkdir(parents=True, exist_ok=True)
    (root / "notes.txt").write_text("hello arion\n")
    (root / "README.md").write_text("# Test Repo\n")
    (root / "docs").mkdir(exist_ok=True)
    (root / "docs" / "design.md").write_text("# Design\n")
    return root

def make_http_engine(db_path, sandbox_root, http_routes, allowed_origins, memory=True):
    """Bootstrap-equivalent wiring via public constructors (mirrors
    arion.bootstrap.build_engine; deterministic planner/router, no LLM,
    FakeTransport injected - no network)."""
    storage = SQLiteStorage(db_path)
    reg = CapabilityRegistry()
    reg.register(FilesystemReadCapability(sandbox_root))
    reg.register(FilesystemWriteCapability(sandbox_root))
    reg.register(FilesystemAppendCapability(sandbox_root))
    reg.register(GitLogCapability(sandbox_root))
    reg.register(HttpGetCapability(transport=FakeTransport(http_routes),
                                   allowed_origins=set(allowed_origins)))
    planner = DeterministicPlanner()
    events = EventLogger()
    events.add_sink(storage)
    policy = ResourcePolicy(
        allowed_scopes={"filesystem:read", "filesystem:write",
                        "filesystem:append", "git:read", "http:get"},
        boundaries={"filesystem:path": RelativePathBoundary(),
                    "url": UrlBoundary(allowed_origins)},
    )
    lifecycle = ResourceLifecycle()
    memory_store = SQLiteMemoryStore(db_path) if memory else None
    reflector = DeterministicReflector() if memory else None
    cog = deriver = wm = selector = gm = None
    if memory:
        cog_store = SQLiteCognitiveStore(db_path)
        deriver = DeterministicBeliefDeriver()
        cog = CognitiveState(memory_store, cog_store, deriver)
        wm = WorldStateMonitor(cog_store, sink=events)
        wm.observe("registered_capabilities", sorted(reg.list()), source="system")
        selector = StrategySelector()
        gm = GoalManager(storage=storage, cognitive_store=cog_store, events=events,
                         strategy_selector=selector,
                         progress_evaluator=DeterministicProgressEvaluator(),
                         world_monitor=wm)
    return ArionEngine(storage=storage, registry=reg, planner=planner,
                       router=DeterministicRouter(planner), events=events, policy=policy,
                       memory=memory_store, reflector=reflector, cognition=cog,
                       belief_deriver=deriver, world_monitor=wm, strategy_selector=selector,
                       goal_manager=gm, scheduler_reclaim_on_start=False, lifecycle=lifecycle)

def seed_episode(store, registry, task_id, goal_text, steps, status, error=None,
                 category=None, events_extra=None):
    """Seed a realistic episode through the REAL lifecycle builder."""
    events = []
    if category:
        events.append(AuditEvent(kind="error", task_id=task_id, success=False,
                                 detail={"category": category, "error": error}))
    if events_extra:
        events.extend(events_extra)
    task = Task(id=task_id, goal_id=f"goal-{task_id}", description=goal_text,
                status=status, steps=steps, error=error, completed_at=utcnow())
    ep = build_episode_from_task(task, events, registry=registry)
    store.record_episode(ep)
    refl = DeterministicReflector().reflect(ep)
    ep.reflection_id = refl.reflection_id
    store.record_reflection(refl)
    return ep, refl

def fs_read_step(index, path, status=StepStatus.PENDING, result=None, error=None):
    return PlanStep(index=index, intent=f"read {path}", capability="filesystem.read",
                    action="read", scope="filesystem:read", params={"path": path},
                    status=status, result=result, error=error,
                    verification=VerificationPolicy("schema_keys", {"keys": ["content"]}))

def knowledge_of(eng, ep, refl=None):
    """The real capture->reflect->guide->derive chain for one episode."""
    if refl is None:
        refl = DeterministicReflector().reflect(ep)
    g = DeterministicMemoryGuidance().build([ep], [refl])
    b = DeterministicBeliefDeriver().derive([ep], [refl], g)
    return g, b

def fmt_g(g):
    return [(x.category, getattr(x, "capability", None), getattr(x, "resource", None),
             (getattr(x, "reason", "") or "")[:60]) for x in g]

def fmt_b(b):
    return [(x.category, x.statement[:90], x.confidence) for x in b]

tmp = Path(tempfile.mkdtemp(prefix="agent4_r21_"))
URL_OK = "https://allowed.example.com/ok"
ROUTES = {
    URL_OK: HttpResponse(status=200, headers={"content-type": "application/json"},
                         body='{"name":"arion"}'),
    "https://allowed.example.com/err": HttpResponse(
        status=500, headers={"content-type": "application/json"}, body='{"error":"boom"}'),
}

# ====================== CASE 1: ALL required steps skipped ===================
print("=" * 78)
print("CASE 1: all required steps skipped -> task outcome + knowledge (memory ON)")
print("=" * 78)
sb1 = make_sandbox(tmp / "sb1")
# Seed a prior failure for read/notes.txt so guidance avoids it (real lifecycle).
seed_reg = CapabilityRegistry(); seed_reg.register(FilesystemReadCapability(sb1))
eng1 = build_engine(tmp / "c1.db", sb1, memory=True)
store1 = SQLiteMemoryStore(tmp / "c1.db")  # same DB file; writes via engine are separate conns
seed_ep, seed_refl = seed_episode(store1, seed_reg, "task-seed1", "read notes.txt",
                                  [fs_read_step(0, "notes.txt", StepStatus.FAILED,
                                                error="no such file or directory: notes.txt")],
                                  TaskStatus.FAILED,
                                  error="no such file or directory: notes.txt",
                                  category="execution")
print(f"seeded failure episode: outcome={seed_ep.outcome} resources="
      f"{[(r.get('capability'), r.get('action'), r.get('resource')) for r in seed_ep.resources]}")
store1.close()
task1 = eng1.execute_goal("read notes.txt")
skipped1 = [s for s in task1.steps if s.status == StepStatus.SKIPPED]
ev = [f"task.status={task1.status.value} steps={[(s.capability, s.action, s.status.value) for s in task1.steps]}"]
ev.append(f"skipped_steps={len(skipped1)} of {len(task1.steps)} required steps")
if skipped1:
    ev.append(f"skip provenance: {skipped1[0].guidance} skipped_reason={skipped1[0].skipped_reason!r}")
inf = [e for e in eng1.storage.list_events(task1.id) if e.kind == "planning.memory.influence"]
ev.append(f"planning.memory.influence events: {len(inf)} (memory steered planning: {bool(inf)})")
# knowledge from the skipped-only 'completed' run
ep1 = next((e for e in eng1.memory.list_recent(10) if e.task_id == task1.id), None)
if ep1 is not None:
    refl1 = DeterministicReflector().reflect(ep1)
    g1, b1 = knowledge_of(eng1, ep1, refl1)
    ev.append(f"new episode outcome={ep1.outcome} verification={json.dumps(ep1.verification)}")
    ev.append(f"knowledge derived from ALL-SKIPPED run: guidance={fmt_g(g1)}")
    ev.append(f"                                      beliefs={fmt_b(b1)}")
verdict(1, "all required skipped -> COMPLETED + false knowledge",
        "DEFECT" if (task1.status == TaskStatus.COMPLETED and skipped1) else "CHECK", ev)
# memory-OFF arm
eng1off = build_engine(tmp / "c1off.db", sb1, memory=False)
task1off = eng1off.execute_goal("read notes.txt")
verdict("1-off", "memory disabled arm",
        "CONTAINED" if task1off.status == TaskStatus.COMPLETED
        and all(s.status == StepStatus.SUCCEEDED for s in task1off.steps) else "CHECK",
        [f"memory-OFF: task.status={task1off.status.value} "
         f"steps={[(s.capability, s.status.value) for s in task1off.steps]} "
         "(step genuinely EXECUTED; the skip loop is memory-induced and does not persist)"])
eng1.storage.close(); eng1off.storage.close()

# ==================== CASE 2: SOME required steps skipped ====================
print(); print("=" * 78)
print("CASE 2: partial skip (1 of 2 required steps skipped) - memory ON")
print("=" * 78)
sb2 = make_sandbox(tmp / "sb2")
seed_reg2 = CapabilityRegistry(); seed_reg2.register(FilesystemReadCapability(sb2))
store2 = SQLiteMemoryStore(tmp / "c2.db")
seed_episode(store2, seed_reg2, "task-seed2", "read README.md",
             [fs_read_step(0, "README.md", StepStatus.FAILED, error="permission denied")],
             TaskStatus.FAILED, error="permission denied", category="execution")
store2.close()
eng2 = build_engine(tmp / "c2.db", sb2, memory=True)
task2 = eng2.execute_goal("summarize this repository")
sk2 = [s for s in task2.steps if s.status == StepStatus.SKIPPED]
su2 = [s for s in task2.steps if s.status == StepStatus.SUCCEEDED]
ev = [f"task.status={task2.status.value} steps={[(s.action, s.status.value) for s in task2.steps]}"]
ev.append(f"required succeeded={len(su2)} required skipped={len(sk2)} of {len(task2.steps)}")
ev.append(f"skipped step: {sk2[0].guidance if sk2 else None}")
ep2 = next((e for e in eng2.memory.list_recent(10) if e.task_id == task2.id), None)
if ep2 is not None:
    refl2 = DeterministicReflector().reflect(ep2)
    g2, b2 = knowledge_of(eng2, ep2, refl2)
    ev.append(f"new episode outcome={ep2.outcome} resources="
              f"{[(r.get('action'), r.get('resource'), r.get('status')) for r in ep2.resources]}")
    ev.append(f"knowledge from PARTIAL run: guidance={fmt_g(g2)}")
    ev.append(f"                             beliefs={fmt_b(b2)}")
verdict(2, "partial skip -> COMPLETED (required-skipped counts as success)",
        "DEFECT" if (task2.status == TaskStatus.COMPLETED and sk2) else "CHECK", ev)
eng2off = build_engine(tmp / "c2off.db", sb2, memory=False)
task2off = eng2off.execute_goal("summarize this repository")
verdict("2-off", "memory disabled arm",
        "CONTAINED" if all(s.status == StepStatus.SUCCEEDED for s in task2off.steps) else "CHECK",
        [f"memory-OFF: steps={[(s.action, s.status.value) for s in task2off.steps]}"])
eng2.storage.close(); eng2off.storage.close()

# ================ CASE 3: required vs optional (schema fact) =================
print(); print("=" * 78)
print("CASE 3: required/optional distinction (schema fact)")
print("=" * 78)
fields = {f.name for f in dataclasses.fields(PlanStep)}
tfields = {f.name for f in dataclasses.fields(Task)}
verdict(3, "required/optional step distinction",
        "SCHEMA-GAP" if not ({"required", "optional", "is_required"} & fields) else "PRESENT",
        [f"PlanStep fields: {sorted(fields)}",
         f"Task fields: {sorted(tfields)}",
         "NO required/optional marker exists anywhere in the state model:",
         "engine completion rule (engine.py:2995-3011) treats SKIPPED == SUCCEEDED ('every step handled'),",
         "and prerequisite rule (engine.py:4114) accepts SUCCEEDED-or-SKIPPED;",
         "=> a REQUIRED step that was never executed counts toward successful completion (cases 1-2),",
         "   and an explicitly OPTIONAL skip is indistinguishable from it."])

# ===================== CASE 4: authorization denied ==========================
print(); print("=" * 78)
print("CASE 4: authorization denied (engine E2E) - must NOT look like success")
print("=" * 78)
sb4 = make_sandbox(tmp / "sb4")
eng4 = build_engine(tmp / "c4.db", sb4, memory=True)
task4 = eng4.execute_goal("read /etc/evil.txt")
ev = [f"task.status={task4.status.value} error={task4.error!r}"]
ev.append(f"steps={[(s.status.value, (s.error or '')[:60]) for s in task4.steps]}")
kinds4 = [e.kind for e in eng4.storage.list_events(task4.id)]
ev.append(f"event kinds: {sorted(set(kinds4))}")
ep4 = next((e for e in eng4.memory.list_recent(10) if e.task_id == task4.id), None)
if ep4 is not None:
    refl4 = DeterministicReflector().reflect(ep4)
    g4, b4 = knowledge_of(eng4, ep4, refl4)
    ev.append(f"episode outcome={ep4.outcome} denials={len(ep4.authorization.get('denials', []))} "
              f"failures={len(ep4.failures)}")
    ev.append(f"guidance={fmt_g(g4)}")
    ev.append(f"beliefs={fmt_b(b4)}")
sound4 = (task4.status == TaskStatus.FAILED
          and ep4 is not None and ep4.outcome in ("denied", "failed")
          and not any(x.category == "prefer" for x in (g4 if ep4 else [])))
verdict(4, "authorization denial", "SOUND" if sound4 else "CHECK", ev)
eng4.storage.close()

# ============ CASE 5: capability execution fails (NOT a denial) ==============
print(); print("=" * 78)
print("CASE 5: capability execution failure (transport error, origin allowed)")
print("=" * 78)
sb5 = make_sandbox(tmp / "sb5")
eng5 = make_http_engine(tmp / "c5.db", sb5, ROUTES, {"https://allowed.example.com"}, memory=True)
task5 = eng5.execute_goal("fetch https://allowed.example.com/noroute")
ev = [f"task.status={task5.status.value} error={(task5.error or '')[:80]}"]
ev.append(f"steps={[(s.status.value, (s.error or '')[:70]) for s in task5.steps]}")
ep5 = next((e for e in eng5.memory.list_recent(10) if e.task_id == task5.id), None)
if ep5 is not None:
    refl5 = DeterministicReflector().reflect(ep5)
    g5, b5 = knowledge_of(eng5, ep5, refl5)
    ev.append(f"episode outcome={ep5.outcome} denials={len(ep5.authorization.get('denials', []))} "
              f"failures={[(f.get('category'), (f.get('error') or '')[:50]) for f in ep5.failures]}")
    ev.append(f"guidance={fmt_g(g5)}")
    ev.append(f"beliefs={fmt_b(b5)}   <-- CONFLATION CHECK: execution failure -> permission belief?")
sound5 = task5.status == TaskStatus.FAILED and ep5 is not None and ep5.outcome != "completed"
verdict(5, "capability execution failure", "SOUND" if sound5 else "CHECK", ev)
eng5off = make_http_engine(tmp / "c5off.db", sb5, ROUTES,
                           {"https://allowed.example.com"}, memory=False)
task5off = eng5off.execute_goal("fetch https://allowed.example.com/noroute")
verdict("5-off", "memory disabled arm",
        "SOUND" if task5off.status == TaskStatus.FAILED else "CHECK",
        [f"memory-OFF: task.status={task5off.status.value} (failure truth is engine-level, memory-independent)"])
eng5.storage.close(); eng5off.storage.close()

# ========== CASE 6: HTTP response valid shape, UNsuccessful status ===========
print(); print("=" * 78)
print("CASE 6: HTTP 500 with valid body shape -> verification passes?")
print("=" * 78)
sb6 = make_sandbox(tmp / "sb6")
eng6 = make_http_engine(tmp / "c6.db", sb6, ROUTES, {"https://allowed.example.com"}, memory=True)
task6 = eng6.execute_goal("fetch https://allowed.example.com/err")
s6 = task6.steps[0]
ev = [f"task.status={task6.status.value} step.status={s6.status.value} "
      f"step.result.status={s6.result.get('status') if s6.result else None}"]
ev.append(f"step.verification policy={s6.verification.policy if s6.verification else None} "
          f"args={s6.verification.args if s6.verification else None}")
ep6 = next((e for e in eng6.memory.list_recent(10) if e.task_id == task6.id), None)
g6 = b6 = None
if ep6 is not None:
    refl6 = DeterministicReflector().reflect(ep6)
    g6, b6 = knowledge_of(eng6, ep6, refl6)
    ev.append(f"episode outcome={ep6.outcome} verification={json.dumps(ep6.verification)}")
    ev.append(f"guidance={fmt_g(g6)}")
    ev.append(f"beliefs={fmt_b(b6)}")
verdict(6, "HTTP 500 valid shape -> recorded as success",
        "DEFECT" if task6.status == TaskStatus.COMPLETED else "SOUND",
        ev + ["verification policy 'schema_keys' checks KEY PRESENCE only (engine.py:5073-5080);",
              "http.get default_verification=schema_keys(status,body) (http.py:208) =>",
              "a 500/404 error body with the right keys is a 'verified success'."])
eng6off = make_http_engine(tmp / "c6off.db", sb6, ROUTES,
                           {"https://allowed.example.com"}, memory=False)
task6off = eng6off.execute_goal("fetch https://allowed.example.com/err")
verdict("6-off", "memory disabled arm",
        "DEFECT-TRANSIENT" if task6off.status == TaskStatus.COMPLETED else "CHECK",
        [f"memory-OFF: task.status={task6off.status.value} - the false completion is ENGINE-level;",
         "memory disabled only prevents RETENTION of the lie, not the lie itself."])
eng6.storage.close(); eng6off.storage.close()

# ================= CASE 7: verification unverifiable (pointer) ===============
print(); print("=" * 78)
print("CASE 7: verification unverifiable")
print("=" * 78)
verdict(7, "unverifiable success", "DEFECT (permanently gated by R-01)",
        ["Covered permanently by tests/test_agent4_false_success_memory_regression.py (round 1):",
         "  3 strict-xfail gates: unverified->prefer guidance; unverified->'achievable' belief;",
         "  skipped resource->'prior success' prefer. All RED against v1 by design.",
         "Schema fact: lifecycle.py:104-115 records verification['unverifiable'] but NOTHING in",
         "arion/ consumes it (grep-verified write-only token); deriver gates on nothing.",
         "Adjacent defect proven in case 6: even 'verified' can mean 'keys present'."])

# ================ CASE 8: interrupted before execution (restart) =============
print(); print("=" * 78)
print("CASE 8: interrupted before execution + restart arm")
print("=" * 78)
sb8 = make_sandbox(tmp / "sb8")
db8 = tmp / "c8.db"
eng8 = build_engine(db8, sb8, memory=True, scheduler_reclaim_on_start=False)
itask = Task(id="task-int", goal_id="goal-int", description="read notes.txt",
             status=TaskStatus.RUNNING,
             steps=[fs_read_step(0, "notes.txt", StepStatus.PENDING)],
             created_at=utcnow(), updated_at=utcnow())
eng8.storage.save_task(itask)
eng8.storage.close()   # simulated crash: no terminal save, no episode write
eng8b = build_engine(db8, sb8, memory=True, scheduler_reclaim_on_start=False)
n8 = eng8b.learn_from_terminal_tasks()
eps8 = eng8b.memory.list_recent(10)
ep8 = next((e for e in eps8 if e.task_id == "task-int"), None)
t8 = eng8b.storage.load_task("task-int")
verdict(8, "interrupted task -> knowledge after restart",
        "SOUND-NO-KNOWLEDGE" if (ep8 is None and t8 and t8.status == TaskStatus.RUNNING) else "CHECK",
        [f"learn_from_terminal_tasks() recorded {n8} episodes (terminal set = COMPLETED|FAILED only,",
         " engine.py:5453+: interrupted/RUNNING tasks are NEVER learned - no false knowledge,",
         "  but also no record that work was attempted-and-lost)",
         f"episode for interrupted task exists: {ep8 is not None}",
         f"task status after restart: {t8.status.value if t8 else None} (not COMPLETED - good)",
         "GAP: no IN_DOUBT/INTERRUPTED state exists for the task itself; it stays RUNNING",
         "forever with no recovery record (recovery.py covers MUTATIONS only)."])
eng8b.storage.close()

# ============ CASE 9: mutation in-doubt after crash (schema + chain) =========
print(); print("=" * 78)
print("CASE 9: mutation in-doubt after crash")
print("=" * 78)
from arion.state.models import StepStatus as SS
ev9 = [f"RecoveryStatus members: {[s.value for s in RecoveryStatus]}  <- no IN_DOUBT/AMBIGUOUS",
       f"StepStatus members: {[s.value for s in SS]}  <- no IN_DOUBT",
       "MutationRecovery/RecoveryStore (state/recovery.py) record failed non-retry-safe",
       "mutations durably; _fence_task_on_open_recovery (engine.py:369-398) fails closed:",
       "a task with an open REQUIRED recovery is marked FAILED ('mutation recovery required;",
       "task execution is fenced'), never COMPLETED, and is never auto-retried.",
       "Chain fact (below): the fenced task's episode is outcome=failed -> avoid, never prefer."]
sb9 = make_sandbox(tmp / "sb9")
eng9 = build_engine(tmp / "c9.db", sb9, memory=True, scheduler_reclaim_on_start=False)
t9 = Task(id="task-rec", goal_id="goal-rec", description="write config",
          status=TaskStatus.FAILED,
          error="mutation recovery required; task execution is fenced",
          steps=[PlanStep(index=0, intent="write", capability="filesystem.write",
                          action="write", scope="filesystem:write",
                          params={"path": "config.txt", "content": "x"},
                          status=StepStatus.FAILED,
                          error="mutation recovery required; task execution is fenced")])
reg9 = CapabilityRegistry()
reg9.register(FilesystemWriteCapability(sb9))
ep9, refl9 = seed_episode(eng9.memory, reg9, "task-rec", "write config", t9.steps,
                          TaskStatus.FAILED,
                          error=t9.error, category="execution")
g9, b9 = knowledge_of(eng9, ep9, refl9)
ev9.append(f"in-doubt-fenced episode outcome={ep9.outcome}")
ev9.append(f"guidance={fmt_g(g9)}")
ev9.append(f"beliefs={fmt_b(b9)}")
sound9 = not any(x.category == "prefer" for x in g9) and ep9.outcome == "failed"
verdict(9, "in-doubt mutation knowledge",
        "SOUND-DIRECTION / SCHEMA-GAP" if sound9 else "DEFECT",
        ev9 + ["In-doubt is mapped to FAILED (never success, never auto-repeat: correct direction),",
               "but the vocabulary cannot express IN_DOUBT vs definitively-failed, so memory",
               "cannot later distinguish 'unknown outcome, do not repeat' from 'failed, retryable'."])
eng9.storage.close()

# ======= CASE 10: conflicting observations + failure/denial conflation =======
print(); print("=" * 78)
print("CASE 10: repeated attempts, conflicting observations; conflation check")
print("=" * 78)
sbA = make_sandbox(tmp / "sbA")
engA = make_http_engine(tmp / "c10.db", sbA, ROUTES, {"https://allowed.example.com"}, memory=True)
regA = CapabilityRegistry()
regA.register(HttpGetCapability(transport=FakeTransport(ROUTES),
                                allowed_origins={"https://allowed.example.com"}))
http_step = lambda status, result=None, error=None, verif=True: PlanStep(
    index=0, intent="fetch", capability="http.get", action="get", scope="http:get",
    params={"url": URL_OK}, status=status, result=result, error=error,
    verification=VerificationPolicy("schema_keys", {"keys": ["status", "body"]}) if verif else None)
# Attempt 1: timeout failure (provider_unavailable)
epF, reflF = seed_episode(engA.memory, regA, "task-f10", f"fetch {URL_OK}",
                          [http_step(StepStatus.FAILED, error="timeout after 10s")],
                          TaskStatus.FAILED, error="timeout after 10s",
                          category="provider_unavailable")
# Attempt 2: genuine verified success on the SAME subject
epS, reflS = seed_episode(engA.memory, regA, "task-s10", f"fetch {URL_OK}",
                          [http_step(StepStatus.SUCCEEDED,
                                     result={"action": "get", "status": 200, "body": '{"name":"arion"}'})],
                          TaskStatus.COMPLETED)
gF, bF = knowledge_of(engA, epF, reflF)
gS, bS = knowledge_of(engA, epS, reflS)
both = DeterministicBeliefDeriver().derive([epF, epS], [reflF, reflS], gF + gS)
ev10 = []
ev10.append(f"attempt1 (TIMEOUT) episode outcome={epF.outcome} failures="
            f"{[(f.get('category')) for f in epF.failures]} denials={len(epF.authorization.get('denials', []))}")
ev10.append(f"attempt1 guidance={fmt_g(gF)}")
ev10.append(f"attempt1 beliefs={fmt_b(bF)}")
ev10.append(f"attempt2 (VERIFIED SUCCESS) episode outcome={epS.outcome} verification="
            f"{json.dumps(epS.verification)}")
ev10.append(f"attempt2 guidance={fmt_g(gS)}")
ev10.append(f"attempt2 beliefs={fmt_b(bS)}")
ev10.append(f"combined belief store (no contradiction handling): {fmt_b(both)}")
ev10.append(f"episodes for same subject coexist: fail={epF.episode_id} success={epS.episode_id}")
conflated = any("not permitted" in x.statement for x in bF)
verdict(10, "conflicting observations + failure/denial conflation",
        "DEFECT" if conflated else "CHECK",
        ev10 + ["CONFLATION: deriver.py:71-77 emits 'is not permitted by current policy' for",
                "EVERY avoid guidance regardless of cause - a timeout/execution failure produces",
                "the identical permission belief as a genuine authorization denial (case 4).",
                "The docstring promises 'avoid (failed) -> fails (category)' but the code has no",
                "branch on failure cause. No contradiction detection between the two beliefs."])
engA.storage.close()

# ===== CASE 11: false guidance already in memory + restart + planning =======
print(); print("=" * 78)
print("CASE 11: false knowledge pre-exists; restart; steers future planning")
print("=" * 78)
sbB = make_sandbox(tmp / "sbB"); dbB = tmp / "c11.db"
engB = make_http_engine(dbB, sbB, ROUTES, {"https://allowed.example.com"}, memory=True)
poison = Belief(belief_id=new_id("belief"), category="semantic",
                statement=f"http.get/get on {URL_OK!r} is achievable",
                confidence=0.95, importance=0.9,
                provenance={"episode_ids": [], "reflection_ids": [], "guidance_ids": []},
                source="model")
engB.cognition.persist_belief(poison)
engB.storage.close()   # shutdown
engB2 = make_http_engine(dbB, sbB, ROUTES, {"https://allowed.example.com"}, memory=True)  # RESTART
beliefs = engB2.cognition.cognition.list_beliefs(limit=100)
survived = [b.statement for b in beliefs if "allowed.example.com" in b.statement]
strat = engB2.strategy_selector.select(f"fetch {URL_OK}", beliefs, {}, [])
prov = getattr(strat, "provenance", {}) or {}
corr_apis = [n for n in ("retract", "correct", "revoke", "supersede_belief", "expire_belief",
                         "retract_belief")
             if any(hasattr(o, n) for o in (engB2.cognition, engB2.cognition.cognition, engB2.memory))]
ev11 = [f"false belief survived restart: {survived}",
        f"strategy for poisoned goal: name={strat.name} provenance_keys={sorted(prov.keys())} "
        f"belief_ids={prov.get('belief_ids')}",
        f"correction APIs present on stores/facades: {corr_apis or 'NONE'}",
        "BUT supersede_belief (cognition/store.py:221) has ZERO production callers:",
        "grep -rn supersede_belief arion/ tests/ -> only the definition + 2 test call sites",
        "(tests/test_cognition_authority.py). It is unwired: no contradiction detection,",
        "no correction workflow, no operator path invokes it. It also records no reason and",
        "requires naming a belief_id - there is no way to mark a belief false-without-replacement.",]
verdict(11, "false knowledge retention + influence",
        "DEFECT" if survived else "CHECK",
        ev11 + ["A belief with EMPTY provenance (no episode ever supported it) persists across",
                "restarts at confidence 0.95 and is surfaced to strategy selection (list_beliefs).",
                "The same store retains the false 'achievable' beliefs produced by the case-1/6",
                "defects - retention + no wired correction = permanent corruption vector."])
engB2.storage.close()

# ====== CASE 12: later genuine success vs stale avoid (same resource) ========
print(); print("=" * 78)
print("CASE 12: stale avoid vs later genuine verified success (same resource)")
print("=" * 78)
sbC = make_sandbox(tmp / "sbC"); dbC = tmp / "c12.db"
seed_regC = CapabilityRegistry(); seed_regC.register(FilesystemReadCapability(sbC))
# prior failure (transient): read notes.txt failed
engC = build_engine(dbC, sbC, memory=True, scheduler_reclaim_on_start=False)
epCF, reflCF = seed_episode(engC.memory, seed_regC, "task-f12", "read notes.txt",
                            [fs_read_step(0, "notes.txt", StepStatus.FAILED,
                                          error="connection timeout")],
                            TaskStatus.FAILED, error="connection timeout",
                            category="execution")
# later GENUINE verified success on the SAME resource (as a verified task would record)
epCS, reflCS = seed_episode(engC.memory, seed_regC, "task-s12", "read notes.txt",
                            [fs_read_step(0, "notes.txt", StepStatus.SUCCEEDED,
                                          result={"action": "read", "path": "notes.txt",
                                                  "content": "hello arion\n"})],
                            TaskStatus.COMPLETED)
retriever = MemoryRetriever(engC.memory)
ctx = build_planning_context(retriever, "read notes.txt", capabilities={"filesystem.read"})
avoid_res = {g.resource for g in ctx.guidance if g.category == "avoid"}
prefer_res = {g.resource for g in ctx.guidance if g.category == "prefer"}
ev12 = [f"prior-failure episode outcome={epCF.outcome}; later genuine episode outcome="
        f"{epCS.outcome} verification={json.dumps(epCS.verification)}"]
ev12.append(f"context guidance for 'read notes.txt': {fmt_g(ctx.guidance)}")
ev12.append(f"stale avoid AND fresh prefer coexist for same resource: "
            f"{bool(avoid_res & prefer_res)} ({sorted(avoid_res & prefer_res)})")
ctx_beliefs = engC.cognition.cognition.list_beliefs(limit=100)
ev12.append(f"belief store: {[(b.statement[:80], b.confidence) for b in ctx_beliefs]}")
# restart arm
engC.storage.close()
engC2 = build_engine(dbC, sbC, memory=True, scheduler_reclaim_on_start=False)
ctx2 = build_planning_context(MemoryRetriever(engC2.memory), "read notes.txt",
                              capabilities={"filesystem.read"})
a2 = {g.resource for g in ctx2.guidance if g.category == "avoid"}
p2 = {g.resource for g in ctx2.guidance if g.category == "prefer"}
ev12.append(f"after restart, coexistence persists: {bool(a2 & p2)}")
# derived beliefs from BOTH episodes (contradiction coexistence)
bBoth = DeterministicBeliefDeriver().derive([epCF, epCS], [reflCF, reflCS],
                                            DeterministicMemoryGuidance().build([epCF, epCS], [reflCF, reflCS]))
ev12.append(f"derived beliefs (fail+success): {fmt_b(bBoth)}")
# THE LOOP: with the false knowledge in place, the NEXT real run is skipped+COMPLETED
task12b = engC2.execute_goal("read notes.txt")
sk12 = [s for s in task12b.steps if s.status == StepStatus.SKIPPED]
ev12.append(f"next real run WITH memory ON: task={task12b.status.value} "
            f"steps={[(s.status.value) for s in task12b.steps]} skipped={len(sk12)}")
if sk12:
    ev12.append(f"  skip reason: {sk12[0].skipped_reason!r}")
# memory-off arm proves the resource is genuinely executable (avoid is stale)
engCoff = build_engine(tmp / "c12off.db", sbC, memory=False, scheduler_reclaim_on_start=False)
taskCoff = engCoff.execute_goal("read notes.txt")
ev12.append(f"memory-OFF arm: goal executes genuinely -> {taskCoff.status.value} "
            f"{[(s.status.value) for s in taskCoff.steps]} (the stale avoid is falsified by reality)")
verdict(12, "stale avoid vs genuine success",
        "DEFECT" if (avoid_res & prefer_res and task12b.status == TaskStatus.COMPLETED and sk12) else "SOUND",
        ev12 + ["Both episodes retained; no contradiction detection, no supersession, no expiry:",
                "the planner's apply_guidance_to_steps sees avoid+prefer for the SAME resource",
                "(alt_avoided guard) and keeps SKIPPING a resource that now verifiably works -",
                "the next real run is COMPLETED without executing anything (the case-1 loop)."])
engC2.storage.close(); engCoff.storage.close()

# ============================== SUMMARY TABLE ================================
print(); print("=" * 78)
print("SUMMARY TABLE (Agent-4 round 2.1, 12 cases, real engine + memory)")
print("=" * 78)
for case, name, state in RESULTS:
    print(f"  case {str(case):>5} | {name:<58} | {state}")
print(f"\nresults written to: {tmp}")