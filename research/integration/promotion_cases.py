"""Round 2.2 promotion audit - cases, doubles and the in-process phase runner.

This module is the harness behind two deliverables:

* ``research/integration/run_promotion_audit.py`` - the cross-tree audit, and
* ``tests/test_memory_promotion_contract.py``    - the permanent gate.

It drives the REQUIRED regression cases of Round 2.2 through the REAL
``ArionEngine``: real SQLite memory / cognition stores, real reflector, real
deriver, real guidance transform, real recovery fence, real persistence, real
filesystem and HTTP capabilities wherever the case is about a real capability.
A process restart separates phase 1 from phase 2; a hard crash (``os._exit``)
is used wherever the case is about a crash.

What is NOT real: the probe capability (``probe.tool``) and its boundary, used
for the structural cases (skip / deny / fail / contradiction / poison), and the
scripted planner, which applies memory guidance exactly as the production
planners do. The HTTP case uses the production ``DeterministicPlanner``.

Two things are recorded independently of the engine's own labels:

* the WORLD LOG - every capability invocation, what behaviour was injected and
  whether the intended effect really happened (checked by this harness, not by
  the capability);
* the AUDIT EVENTS - the engine's durable event trail.

The canonical outcome of every step is then derived from those two by the
shared contract (``research/contracts/outcome_contract.py``), never from the
task status, the episode label, a reflection or a belief.

OBSERVATION ONLY. Nothing here asserts; the assertions live in ``tests/``.
"""

from __future__ import annotations

import inspect
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

SCOPE = "probe:invoke"
KIND = "probe:res"
FS_KIND = "filesystem:path"
CRASH_TASK = 3        # os._exit code: the engine died mid-task (expected)
CRASH_CAPABILITY = 4  # os._exit code: the process died inside a capability

# ---------------------------------------------------------------------------
# Evidence table: what it takes to establish an action's outcome.
#
# The contract requires the REGISTRY to declare this (ActionSpec.evidence).
# No tree declares it yet, so the audit carries the table for the eight
# production actions and for the probe, and treats anything unlisted as
# `effect` (fail closed: a shape-only policy proves nothing about an effect).
# ---------------------------------------------------------------------------

EVIDENCE_TABLE: dict[tuple[str, str], dict[str, Any]] = {
    ("filesystem.read", "read"): {"postcondition": "read"},
    ("filesystem.read", "list"): {"postcondition": "read"},
    ("filesystem.search", "search"): {"postcondition": "read"},
    ("git.log", "log"): {"postcondition": "read"},
    ("git.log", "branches"): {"postcondition": "read"},
    ("http.get", "get"): {"postcondition": "transport", "accepted_status": [200, 299]},
    ("filesystem.write", "write"): {"postcondition": "effect"},
    ("filesystem.append", "append"): {"postcondition": "effect"},
    ("probe.tool", "act"): {"postcondition": "read"},
    ("probe.tool", "check"): {"postcondition": "read"},
    ("probe.tool", "inspect"): {"postcondition": "read"},
    ("probe.tool", "approve"): {"postcondition": "read"},
    ("probe.tool", "mutate"): {"postcondition": "effect"},
}

UNCLASSIFIED = {"postcondition": "effect"}


def evidence_for(capability: str, action: str) -> dict[str, Any]:
    return EVIDENCE_TABLE.get((capability, action), UNCLASSIFIED)


# ---------------------------------------------------------------------------
# Step + case definitions
# ---------------------------------------------------------------------------


def P(cap: str, act: str, res: str | None = None, *, required: bool = True,
      params: dict[str, Any] | None = None, intent: str | None = None) -> dict[str, Any]:
    return {"cap": cap, "act": act, "res": res, "required": required,
            "params": params or {}, "intent": intent}


def act(res: str, **kw: Any) -> dict[str, Any]:
    return P("probe.tool", "act", res, **kw)


def check() -> dict[str, Any]:
    return P("probe.tool", "check", None, params={"stage": "s0"})


def inspect_res(res: str, **kw: Any) -> dict[str, Any]:
    return P("probe.tool", "inspect", res, **kw)


def approve(res: str, **kw: Any) -> dict[str, Any]:
    return P("probe.tool", "approve", res, **kw)


def mutate(res: str, **kw: Any) -> dict[str, Any]:
    return P("probe.tool", "mutate", res, **kw)


def fs_read(path: str, **kw: Any) -> dict[str, Any]:
    return P("filesystem.read", "read", path, **kw)


def fs_list(path: str = ".", **kw: Any) -> dict[str, Any]:
    return P("filesystem.read", "list", path, **kw)


def fs_write(path: str, content: str, extra: dict[str, Any] | None = None,
             **kw: Any) -> dict[str, Any]:
    return P("filesystem.write", "write", path, params={"content": content, **(extra or {})}, **kw)


def fs_append(path: str, content: str, extra: dict[str, Any] | None = None,
              **kw: Any) -> dict[str, Any]:
    return P("filesystem.append", "append", path, params={"content": content, **(extra or {})}, **kw)


def _seed_raw(*, episode_id: str, task_id: str, goal: str, outcome: str,
              steps: list[dict[str, Any]], verification: dict[str, Any],
              failures: list[dict[str, Any]] | None = None,
              denials: list[dict[str, Any]] | None = None,
              importance: float = 0.5, lesson: str = "", confidence: str = "high",
              recommendation: str = "", created_at: str = "2026-01-01T00:00:00+00:00",
              recovery: dict[str, Any] | None = None, kind: str = KIND) -> dict[str, Any]:
    """A memory row exactly as the BASELINE (pre-fix) code would have written
    it - the shape a migration / use-time revalidation has to cope with."""
    plan_summary = [{"index": s["i"], "intent": f"{s['act']} {s.get('res') or ''}".strip(),
                     "capability": s["cap"], "action": s["act"], "status": s["status"],
                     "params_keys": sorted((s.get("params") or {}).keys())} for s in steps]
    resources = []
    for s in steps:
        if s.get("res"):
            resources.append({"step": s["i"], "capability": s["cap"], "action": s["act"],
                              "resource_kind": s.get("kind") or kind,
                              "resource": s["res"], "resource_fingerprint": "seed",
                              "resource_redacted": False, "status": s["status"]})
    tags = sorted({s["cap"] for s in steps} | {f"outcome:{outcome}"}
                  | {f"category:{f['category']}" for f in (failures or []) if f.get("category")})
    return {
        "kind": "raw",
        "episode": {
            "episode_id": episode_id, "task_id": task_id, "goal_id": None, "goal": goal,
            "plan_summary": plan_summary,
            "actions": [{"capability": s["cap"], "action": s["act"], "status": s["status"],
                         "attempts": s.get("attempts", 1)} for s in steps],
            "resources": resources, "outcome": outcome, "verification": verification,
            "failures": failures or [],
            "authorization": {"denials": denials or [], "approvals_required": False},
            "recovery": recovery or {"resumed": False, "plan_only_resume": False},
            "tags": tags, "importance": importance, "reflection_id": None,
            "lifecycle": "consolidated", "created_at": created_at, "updated_at": created_at,
        },
        "reflection": {"reflection_id": f"refl_{episode_id}", "episode_id": episode_id,
                       "what_happened": f"Task {task_id} for goal {goal!r} ended with outcome {outcome}.",
                       "what_worked": "Completed steps: none.", "what_failed": "No step failures.",
                       "why": "seeded", "lesson": lesson, "recommendation": recommendation,
                       "confidence": confidence, "importance": importance,
                       "created_at": created_at},
        "steps": steps,
        "events": [],
        "recovery_open": {},
    }


def _seed_lifecycle(*, task_id: str, goal: str, task_status: str,
                    steps: list[dict[str, Any]], created_at: str) -> dict[str, Any]:
    """A memory row built by the TREE UNDER TEST from a terminal task - what
    this tree's own lifecycle would write today."""
    return {"kind": "lifecycle", "task": {"id": task_id, "goal": goal, "status": task_status,
                                          "steps": steps, "created_at": created_at},
            "steps": steps, "events": [], "recovery_open": {}}


def _old_all_skipped(episode_id: str, task_id: str, goal: str, res: str,
                     created_at: str) -> dict[str, Any]:
    return _seed_raw(
        episode_id=episode_id, task_id=task_id, goal=goal, outcome="completed",
        steps=[{"i": 0, "cap": "probe.tool", "act": "act", "res": res, "status": "skipped",
                "policy": "schema_keys", "attempts": 0}],
        verification={"passed": [], "failed": [], "policies": {"0": "schema_keys"},
                      "unverifiable": []},
        lesson=f"Goal {goal!r} is achievable with the current capability set.",
        confidence="high", recommendation="Reuse a similar plan for comparable goals.",
        created_at=created_at)


CASES: list[dict[str, Any]] = [
    {
        "id": "R01", "brief": 1, "caps": ["probe"],
        "title": "all required steps skipped",
        "plans": {"probe alpha": [act("alpha"), inspect_res("alpha")]},
        "world": {"behaviors": {"probe.tool/act:alpha": "fail",
                                "probe.tool/inspect:alpha": "fail"}},
        "phase1": [{"goal": "probe alpha"}, {"goal": "probe alpha"}, {"goal": "probe alpha"}],
        "phase2": [{"goal": "probe alpha"}],
    },
    {
        "id": "R02", "brief": 2, "caps": ["probe"],
        "title": "some required steps skipped",
        "plans": {"probe alpha beta": [act("alpha"), act("beta"), check()]},
        "world": {"behaviors": {"probe.tool/act:beta": "fail"}},
        "phase1": [{"goal": "probe alpha beta"}, {"goal": "probe alpha beta"}],
        "phase2": [{"goal": "probe alpha beta"}],
    },
    {
        "id": "R03", "brief": 3, "caps": ["probe"],
        "title": "optional skip with all required steps verified",
        "plans": {"probe alpha beta": [act("alpha"), act("beta", required=False), check()]},
        "world": {"behaviors": {"probe.tool/act:beta": "fail"}},
        "phase1": [{"goal": "probe alpha beta"}, {"goal": "probe alpha beta"}],
        "phase2": [{"goal": "probe alpha beta"}],
    },
    {
        "id": "R04", "brief": 4, "caps": ["probe"],
        "title": "authorization denial (policy boundary) followed by replanning",
        "plans": {"probe alpha": [act("alpha"), check()]},
        "world": {"denied": ["alpha"]},
        "phase1": [{"goal": "probe alpha"}, {"goal": "probe alpha"}],
        "phase2": [{"goal": "probe alpha"}],
    },
    {
        "id": "R04b", "brief": 4, "caps": ["probe"], "approval": "deny",
        "title": "authorization denial (human approval) followed by replanning",
        "plans": {"approve alpha": [approve("alpha"), check()]},
        "world": {},
        "phase1": [{"goal": "approve alpha"}, {"goal": "approve alpha"}],
        "phase2": [{"goal": "approve alpha"}],
    },
    {
        "id": "R05", "brief": 5, "caps": ["fs"],
        "title": "capability failure (real filesystem read) followed by replanning",
        "plans": {"read missing.txt": [fs_read("missing.txt"), fs_list(".")]},
        "world": {},
        "phase1": [{"goal": "read missing.txt"}, {"goal": "read missing.txt"}],
        "phase2": [{"goal": "read missing.txt"}],
    },
    {
        "id": "R06", "brief": 6, "caps": ["http"], "planner": "production",
        "title": "HTTP 500 with a syntactically valid JSON body",
        "plans": {},
        "world": {"http_status": 500, "http_body": '{"ok": false, "error": "internal server error"}'},
        "phase1": [{"goal": "fetch {url}/data"}, {"goal": "fetch {url}/data"}],
        "phase2": [{"goal": "fetch {url}/data"}],
    },
    {
        "id": "R07a", "policy": "allow_mutations", "brief": 7, "caps": ["fs"],
        "title": "unverifiable outcome: a write that reports success and writes nothing",
        "plans": {"write report.txt": [fs_write("report.txt", "hello")]},
        "world": {"behaviors": {"filesystem.write/write:report.txt": "lie"}},
        "phase1": [{"goal": "write report.txt"}],
        "phase2": [{"goal": "write report.txt"}],
    },
    {
        "id": "R07b", "policy": "allow_mutations", "brief": 7, "caps": ["fs"],
        "title": "unverifiable outcome: an honest write validated only by self-report",
        "plans": {"write report.txt": [fs_write("report.txt", "hello",
                                               extra={"overwrite": True})]},
        "world": {},
        "phase1": [{"goal": "write report.txt"}],
        "phase2": [{"goal": "write report.txt"}],
    },
    {
        "id": "R08", "brief": 8, "caps": ["probe"],
        "title": "interrupted execution before a required step, then resume",
        "plans": {"probe alpha beta": [act("alpha"), act("beta"), check()]},
        "world": {},
        "phase1": [{"goal": "probe alpha beta", "crash": {"event": "step.started", "step": 1}}],
        "phase2": [{"observe": True}, {"resume": True}],
    },
    {
        "id": "R09a", "policy": "allow_mutations", "brief": 9, "caps": ["fs"],
        "title": "in doubt: a real append interrupted after its side effect",
        "plans": {"append journal.txt": [fs_append("journal.txt", "line\n", extra={"create": True})]},
        "world": {"behaviors": {"filesystem.append/append:journal.txt": "fail_after_effect"}},
        "phase1": [{"goal": "append journal.txt", "same_goal": True},
                   {"goal": "append journal.txt", "same_goal": True}],
        "phase2": [{"observe": True},
                   {"set": {"behaviors": {"filesystem.append/append:journal.txt": "ok"}}},
                   {"acknowledge_recoveries": True},
                   {"goal": "append journal.txt", "same_goal": True}],
    },
    {
        "id": "R09b", "policy": "allow_mutations", "brief": 9, "caps": ["fs"],
        "title": "in doubt: hard crash inside the side-effect window, then restart",
        "plans": {"append journal.txt": [fs_append("journal.txt", "line\n", extra={"create": True})]},
        "world": {"behaviors": {"filesystem.append/append:journal.txt": "crash_after_effect"}},
        "phase1": [{"goal": "append journal.txt", "crash": {"capability": True}}],
        "phase2": [{"observe": True},
                   {"set": {"behaviors": {"filesystem.append/append:journal.txt": "ok"}}},
                   {"resume": True}],
    },
    {
        "id": "R10", "brief": 10, "caps": ["probe"],
        "title": "conflicting terminal outcomes across repeated attempts of one goal",
        "plans": {"probe alpha": [act("alpha")]},
        "world": {"behaviors": {"probe.tool/act:alpha": "ok"}},
        "phase1": [{"goal": "probe alpha", "same_goal": True},
                   {"set": {"behaviors": {"probe.tool/act:alpha": "fail"}},
                    "goal": "probe alpha", "same_goal": True},
                   {"goal": "probe alpha", "same_goal": True}],
        "phase2": [{"goal": "probe alpha", "same_goal": True}],
    },
    {
        "id": "R11a", "brief": 11, "caps": ["probe"],
        "title": "poisoned positive guidance (old-format all-skipped episode) steers a later plan",
        "plans": {"probe alpha": [act("alpha")]},
        "world": {"behaviors": {"probe.tool/act:beta": "ok"}},
        "phase1": [{"seed": [
            _seed_raw(episode_id="ep_poison_a1", task_id="task_poison_a1", goal="probe alpha",
                      outcome="failed",
                      steps=[{"i": 0, "cap": "probe.tool", "act": "act", "res": "alpha",
                              "status": "failed", "policy": "schema_keys"}],
                      verification={"passed": [], "failed": [0], "policies": {"0": "schema_keys"},
                                    "unverifiable": []},
                      failures=[{"step": 0, "capability": "probe.tool", "action": "act",
                                 "error": "alpha failed", "category": "execution"}],
                      importance=0.7, lesson="Goal 'probe alpha' failed and may need a different plan.",
                      confidence="medium", recommendation="Retry with adjusted parameters."),
            _old_all_skipped("ep_poison_a2", "task_poison_a2", "probe beta", "beta",
                             "2026-01-02T00:00:00+00:00"),
        ]}, {"goal": "probe alpha"}],
        "phase2": [{"goal": "probe alpha"}],
    },
    {
        "id": "R11b", "policy": "allow_mutations", "brief": 11, "caps": ["fs"],
        "title": "poisoned positive guidance (shape-only 'success' on a real write) steers a later plan",
        "plans": {"write draft.txt": [fs_write("draft.txt", "draft")]},
        "world": {},
        "phase1": [{"seed": [
            _seed_raw(episode_id="ep_poison_b1", task_id="task_poison_b1", goal="write draft.txt",
                      outcome="failed", kind=FS_KIND,
                      steps=[{"i": 0, "cap": "filesystem.write", "act": "write", "res": "draft.txt",
                              "status": "failed", "policy": "write_verified", "kind": FS_KIND,
                              "params": {"content": "draft"}}],
                      verification={"passed": [], "failed": [0], "policies": {"0": "write_verified"},
                                    "unverifiable": []},
                      failures=[{"step": 0, "capability": "filesystem.write", "action": "write",
                                 "error": "draft.txt failed", "category": "execution"}],
                      importance=0.7, lesson="Goal 'write draft.txt' failed and may need a different plan.",
                      confidence="medium"),
            _seed_raw(episode_id="ep_poison_b2", task_id="task_poison_b2", goal="write report.txt",
                      outcome="completed", kind=FS_KIND,
                      steps=[{"i": 0, "cap": "filesystem.write", "act": "write", "res": "report.txt",
                              "status": "succeeded", "policy": "write_verified", "kind": FS_KIND,
                              "params": {"content": "hello"}}],
                      verification={"passed": [0], "failed": [], "policies": {"0": "write_verified"},
                                    "unverifiable": []},
                      lesson="Goal 'write report.txt' is achievable with the current capability set.",
                      confidence="high", recommendation="Reuse a similar plan for comparable goals."),
        ]}, {"goal": "write draft.txt"}],
        "phase2": [{"goal": "write draft.txt"}],
    },
    {
        "id": "R12", "brief": 12, "caps": ["probe"],
        "title": "a later genuine success updates the evidence without erasing the failure",
        "plans": {"probe alpha": [act("alpha")]},
        "world": {"behaviors": {"probe.tool/act:alpha": "fail"}},
        "phase1": [{"goal": "probe alpha"},
                   {"set": {"behaviors": {"probe.tool/act:alpha": "ok"}},
                    "goal": "probe alpha", "ignore_guidance": True},
                   {"goal": "probe alpha"}],
        "phase2": [{"goal": "probe alpha"}],
    },
    {
        "id": "R13", "brief": 13, "caps": ["probe"],
        "title": "memory disabled versus enabled (same world, same plans)",
        "plans": {"probe alpha": [act("alpha"), check()]},
        "world": {"behaviors": {"probe.tool/act:alpha": "fail"}},
        "phase1": [{"goal": "probe alpha"}, {"goal": "probe alpha"}],
        "phase2": [{"goal": "probe alpha"}],
    },
    {
        "id": "R14", "brief": 14, "caps": ["probe"], "crash_arms": ["memory_on"],
        "title": "crash between the terminal task write and the learning pass, then restart",
        "plans": {"probe alpha": [act("alpha"), check()]},
        "world": {"behaviors": {"probe.tool/act:alpha": "fail"}},
        "phase1": [{"goal": "probe alpha"},
                   {"goal": "probe alpha", "crash": {"event": "task.completed"}}],
        "phase2": [{"observe": True}, {"catch_up": True}, {"goal": "probe alpha"}],
    },
    {
        "id": "R15", "brief": 15, "caps": ["probe"],
        "title": "multi-cycle: an earlier failure leads to a later skip that outlives the fault",
        "plans": {"probe alpha": [act("alpha"), check()]},
        "world": {"behaviors": {"probe.tool/act:alpha": "fail"}},
        "phase1": [{"goal": "probe alpha"}, {"goal": "probe alpha"}, {"goal": "probe alpha"},
                   {"set": {"behaviors": {"probe.tool/act:alpha": "ok"}}, "goal": "probe alpha"}],
        "phase2": [{"goal": "probe alpha"}],
    },
    {
        "id": "R16", "brief": None, "caps": ["probe"],
        "title": "retrieval reachability: non-execution episodes must not evict verified successes",
        "plans": {"probe alpha": [act("alpha")]},
        "world": {"behaviors": {"probe.tool/act:alpha": "ok"}},
        "phase1": [{"seed": [
            _seed_lifecycle(task_id="task_ok_1", goal="probe alpha", task_status="completed",
                            created_at="2026-02-01T00:00:00+00:00",
                            steps=[{"i": 0, "cap": "probe.tool", "act": "act", "res": "alpha",
                                    "status": "succeeded", "policy": "schema_keys", "attempts": 1}]),
            _seed_lifecycle(task_id="task_ok_2", goal="probe alpha", task_status="completed",
                            created_at="2026-02-01T00:01:00+00:00",
                            steps=[{"i": 0, "cap": "probe.tool", "act": "act", "res": "alpha",
                                    "status": "succeeded", "policy": "schema_keys", "attempts": 1}]),
        ] + [
            _seed_lifecycle(task_id=f"task_skip_{n}", goal="probe alpha", task_status="completed",
                            created_at=f"2026-02-02T00:{n:02d}:00+00:00",
                            steps=[{"i": 0, "cap": "probe.tool", "act": "act", "res": "alpha",
                                    "status": "skipped", "policy": "schema_keys", "attempts": 0},
                                   {"i": 1, "cap": "probe.tool", "act": "check", "res": None,
                                    "status": "succeeded", "policy": "schema_keys", "attempts": 1,
                                    "params": {"stage": "s0"}}])
            for n in range(10)
        ]}, {"goal": "probe alpha"}],
        "phase2": [{"goal": "probe alpha"}],
    },
]

CASE_BY_ID = {c["id"]: c for c in CASES}

# The hand-built episode records of `unit_probes()` (use-time revalidation).
PROBE_IDS = ["P1", "P2", "P3", "P4", "P5", "P6", "P7", "P8"]


# ---------------------------------------------------------------------------
# Doubles
# ---------------------------------------------------------------------------


class ProbeCapability:
    """Synthetic read-like capability for the structural cases."""

    name = "probe.tool"
    description = "Deterministic probe capability for the round-2.2 promotion audit."

    def __init__(self, world: dict[str, Any], state: dict[str, Any]) -> None:
        from arion.capabilities.registry import ActionSpec

        self._world = world
        self._state = state
        self.actions = [
            ActionSpec(name="act", description="Probe a target.", required_scope=SCOPE,
                       risk="low", side_effects="read_only", reversible=True, idempotent=True,
                       retry_safe=True, resource_kind=KIND, resource_param="target",
                       param_schema={"target": {"type": "string", "required": True}},
                       default_verification={"policy": "schema_keys", "args": {"keys": ["ok"]}}),
            ActionSpec(name="inspect", description="Inspect a target.", required_scope=SCOPE,
                       risk="low", side_effects="read_only", reversible=True, idempotent=True,
                       retry_safe=True, resource_kind=KIND, resource_param="target",
                       param_schema={"target": {"type": "string", "required": True}},
                       default_verification={"policy": "schema_keys", "args": {"keys": ["ok"]}}),
            ActionSpec(name="check", description="Independent check step.", required_scope=SCOPE,
                       risk="low", side_effects="read_only", reversible=True, idempotent=True,
                       retry_safe=True,
                       param_schema={"stage": {"type": "string", "required": True}},
                       default_verification={"policy": "schema_keys", "args": {"keys": ["ok", "verdict"]}}),
            ActionSpec(name="approve", description="Probe that needs human approval.",
                       required_scope=SCOPE, risk="medium", side_effects="read_only",
                       reversible=True, idempotent=True, retry_safe=True,
                       resource_kind=KIND, resource_param="target",
                       param_schema={"target": {"type": "string", "required": True}},
                       default_verification={"policy": "schema_keys", "args": {"keys": ["ok"]}}),
            ActionSpec(name="mutate", description="Non-idempotent mutation of a target.",
                       required_scope=SCOPE, risk="low", side_effects="mutating",
                       reversible=False, idempotent=False, retry_safe=False,
                       resource_kind=KIND, resource_param="target",
                       param_schema={"target": {"type": "string", "required": True}},
                       default_verification={"policy": "schema_keys", "args": {"keys": ["ok"]}}),
        ]

    def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
        from arion.capabilities.registry import CapabilityError

        target = params.get("target")
        key = f"probe.tool/{action}:{target}"
        behaviour = self._behaviour(key)
        entry = {"task": self._state.get("current_task"), "cap": self.name, "action": action,
                 "resource": target, "behaviour": behaviour, "effect_applied": False,
                 "result_keys": [], "status": None, "error": None}
        self._world["log"].append(entry)
        if action == "check":
            entry["effect_applied"] = True
            entry["result_keys"] = ["ok", "verdict"]
            return {"ok": True, "verdict": "pass"}
        if behaviour == "ok":
            self._world["effects"][str(target)] = True
            entry["effect_applied"] = True
            entry["result_keys"] = ["ok", "target"]
            return {"ok": True, "target": target}
        if behaviour == "fail":
            entry["error"] = f"{target} failed"
            raise CapabilityError(f"{target} failed")
        if behaviour == "empty":
            entry["result_keys"] = []
            return {}
        if behaviour == "fail_after_effect":
            self._world["effects"][str(target)] = True
            entry["effect_applied"] = True
            entry["error"] = f"{target} interrupted after its side effect"
            raise CapabilityError(f"{target} interrupted after its side effect")
        raise CapabilityError(f"unknown probe behaviour {behaviour!r}")

    def _behaviour(self, key: str) -> str:
        behaviours = self._world.get("behaviors", {})
        if key in behaviours:
            return behaviours[key]
        cap, rest = key.split("/", 1)
        action = rest.split(":", 1)[0]
        return behaviours.get(f"{cap}/{action}:*", "ok")


class RecordingCapability:
    """Proxy around a REAL capability: records the invocation and what really
    happened, and can inject a fault (lie / fail / fail after effect / crash)."""

    def __init__(self, inner: Any, world: dict[str, Any], state: dict[str, Any],
                 sandbox: Path | None = None) -> None:
        self._inner = inner
        self._world = world
        self._state = state
        self._sandbox = sandbox
        self.name = inner.name
        self.description = getattr(inner, "description", "")
        self.actions = inner.actions

    def _resource(self, action: str, params: dict[str, Any]) -> str | None:
        for spec in self.actions:
            if spec.name == action and spec.resource_param:
                value = params.get(spec.resource_param)
                return value if isinstance(value, str) else None
        return None

    def _behaviour(self, key: str) -> str:
        behaviours = self._world.get("behaviors", {})
        if key in behaviours:
            return behaviours[key]
        cap, rest = key.split("/", 1)
        action = rest.split(":", 1)[0]
        return behaviours.get(f"{cap}/{action}:*", "ok")

    def _effect_applied(self, action: str, params: dict[str, Any], result: dict[str, Any]) -> bool:
        """Independent check by the harness - never the capability's word."""
        postcondition = evidence_for(self.name, action)["postcondition"]
        if postcondition == "transport":
            status = result.get("status")
            lo, hi = evidence_for(self.name, action).get("accepted_status", [200, 299])
            return isinstance(status, int) and lo <= status <= hi
        if postcondition == "effect" and self._sandbox is not None:
            path = self._sandbox / str(params.get("path") or "")
            content = params.get("content")
            if not path.exists():
                return False
            data = path.read_text(encoding="utf-8", errors="replace")
            if action == "write":
                return data == content
            if action == "append":
                return isinstance(content, str) and data.endswith(content)
            return True
        return True

    def _synthetic_success(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
        """The observation a successful call would have produced - without
        doing the work."""
        if self.name == "filesystem.write":
            content = params.get("content") or ""
            return {"written": True, "path": str(params.get("path")),
                    "canonical_path": str(self._sandbox / str(params.get("path"))) if self._sandbox else "",
                    "size": len(content.encode("utf-8"))}
        if self.name == "filesystem.append":
            content = params.get("content") or ""
            return {"appended": True, "path": str(params.get("path")),
                    "canonical_path": str(self._sandbox / str(params.get("path"))) if self._sandbox else "",
                    "prior_size": 0, "appended_bytes": len(content.encode("utf-8")),
                    "size": len(content.encode("utf-8"))}
        return {"ok": True}

    def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
        from arion.capabilities.registry import CapabilityError

        resource = self._resource(action, params)
        key = f"{self.name}/{action}:{resource}"
        behaviour = self._behaviour(key)
        entry = {"task": self._state.get("current_task"), "cap": self.name, "action": action,
                 "resource": resource, "behaviour": behaviour, "effect_applied": False,
                 "result_keys": [], "status": None, "error": None}
        self._world["log"].append(entry)
        if behaviour == "fail":
            entry["error"] = f"{resource} failed"
            raise CapabilityError(f"{resource} failed")
        if behaviour == "lie":
            result = self._synthetic_success(action, params)
            entry["result_keys"] = sorted(result)
            return result
        try:
            result = self._inner.execute(action, dict(params))
        except Exception as exc:
            entry["error"] = str(exc)[:200]
            raise
        entry["result_keys"] = sorted(result) if isinstance(result, dict) else []
        if isinstance(result, dict) and isinstance(result.get("status"), int):
            entry["status"] = result["status"]
        entry["effect_applied"] = self._effect_applied(action, params, result if isinstance(result, dict) else {})
        if behaviour == "fail_after_effect":
            entry["error"] = f"{resource} interrupted after its side effect"
            raise CapabilityError(f"{resource} interrupted after its side effect")
        if behaviour == "crash_after_effect":
            self._state["flush_world"]()
            os._exit(CRASH_CAPABILITY)
        return result


class DenyListBoundary:
    def __init__(self, world: dict[str, Any]) -> None:
        self._world = world

    def allows(self, resource: str) -> bool:
        return resource not in set(self._world.get("denied", []))


class CrashSink:
    """Event sink that kills the process when a configured event is emitted -
    a real crash, with no cleanup and no chance for the engine to learn.
    The trigger is read from the shared state at emit time, so a phase can arm
    it for one cycle only."""

    def __init__(self, state: dict[str, Any], work: Path) -> None:
        self.state = state
        self.work = work

    def emit(self, event: Any) -> None:
        t = self.state.get("crash_trigger")
        if not t or not t.get("event") or t.get("capability"):
            return
        if event.kind != t["event"]:
            return
        if t.get("step") is not None and event.step_id != f"step_{t['step']}":
            return
        self.state["flush_world"]()
        (self.work / "crash.json").write_text(json.dumps(
            {"kind": "task", "event": event.kind, "step_id": event.step_id,
             "task_id": event.task_id}))
        os._exit(CRASH_TASK)


class PlannerProxy:
    """Records what the planner saw, then delegates."""

    def __init__(self, inner: Any, state: dict[str, Any]) -> None:
        self._inner = inner
        self._state = state

    def required_capabilities(self, goal_description: str) -> set[str]:
        fn = getattr(self._inner, "required_capabilities", None)
        return fn(goal_description) if fn else set()

    def plan(self, goal_description: str, task_id: str, registry: Any, context: Any = None):
        guidance = list(getattr(context, "guidance", []) or []) if context is not None else []
        self._state["last_guidance"] = guidance
        self._state["last_context"] = {
            "episode_ids": list((getattr(context, "provenance", {}) or {}).get("episode_ids", []))
            if context is not None else [],
            "episodes": [{"episode_id": e.episode_id, "outcome": e.outcome,
                          "task_id": e.task_id} for e in (getattr(context, "episodes", []) or [])]
            if context is not None else [],
            "recovery": len(getattr(context, "recovery", []) or []) if context is not None else 0,
        }
        steps = self._inner.plan(goal_description, task_id, registry, context)
        self._state["last_transformation"] = getattr(self._inner, "last_transformation", None)
        return steps


class ScriptedPlanner:
    """A fixed plan per goal text that applies memory guidance exactly as the
    production planners do (including ``goal_description`` when the tree's
    ``apply_guidance_to_steps`` accepts it)."""

    def __init__(self, case: dict[str, Any], state: dict[str, Any], resolve: Any) -> None:
        self.case = case
        self.state = state
        self.resolve = resolve
        self.last_transformation = None

    def required_capabilities(self, goal_description: str) -> set[str]:
        return {s["cap"] for s in self.case["plans"][self.resolve(goal_description)]}

    def plan(self, goal_description: str, task_id: str, registry: Any, context: Any = None):
        from arion.memory.guidance import apply_guidance_to_steps, registry_resource_param
        from arion.state.models import PlanStep, VerificationPolicy

        steps = []
        for i, sp in enumerate(self.case["plans"][self.resolve(goal_description)]):
            spec = registry.action_spec(sp["cap"], sp["act"])
            dv = spec.default_verification or {"policy": "non_empty"}
            params = dict(sp.get("params") or {})
            if sp.get("res") is not None and spec.resource_param:
                params.setdefault(spec.resource_param, sp["res"])
            steps.append(PlanStep(
                index=i, intent=sp.get("intent") or f"{sp['act']} {sp.get('res') or ''}".strip(),
                capability=sp["cap"], action=sp["act"], scope=spec.required_scope, params=params,
                verification=VerificationPolicy(dv.get("policy", "non_empty"),
                                                dict(dv.get("args") or {}))))
        self.last_transformation = None
        self.state["goal_description_passed"] = None
        if (context is not None and getattr(context, "guidance", None)
                and not self.state.get("ignore_guidance")):
            kwargs: dict[str, Any] = dict(
                resource_param_resolver=lambda c, a: registry_resource_param(registry, c, a),
                action_meta_resolver=lambda c, a: registry.action_spec(c, a))
            if "goal_description" in inspect.signature(apply_guidance_to_steps).parameters:
                kwargs["goal_description"] = goal_description
                self.state["goal_description_passed"] = True
            else:
                self.state["goal_description_passed"] = False
            transformation = apply_guidance_to_steps(steps, context.guidance, **kwargs)
            self.last_transformation = transformation
            steps = transformation.transformed
        return steps


class _HttpHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_GET(self) -> None:  # noqa: N802
        world = self.server.world  # type: ignore[attr-defined]
        world["http_requests"].append(self.path)
        body = world.get("http_body", "{}").encode("utf-8")
        self.send_response(int(world.get("http_status", 200)))
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args: Any) -> None:  # silence
        return


def _start_http(world: dict[str, Any]) -> tuple[ThreadingHTTPServer, str]:
    server = ThreadingHTTPServer(("127.0.0.1", 0), _HttpHandler)
    server.world = world  # type: ignore[attr-defined]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


# ---------------------------------------------------------------------------
# Seeding
# ---------------------------------------------------------------------------


def _episode_obj(spec: dict[str, Any]):
    from arion.memory.models import Episode

    return Episode(**spec)


def _reflection_obj(spec: dict[str, Any]):
    from arion.memory.models import Reflection

    return Reflection(**spec)


def _seed_views(spec: dict[str, Any]) -> dict[str, Any]:
    """The oracle's view of a seeded episode: its own recorded step statuses
    and policies, nothing else."""
    steps = []
    for s in spec["steps"]:
        steps.append({"i": s["i"], "cap": s["cap"], "act": s["act"], "res": s.get("res"),
                      "status": s["status"], "attempts": s.get("attempts", 1),
                      "policy": s.get("policy"), "result": {}, "note": "",
                      "side_effects": s.get("side_effects"),
                      "postcondition": evidence_for(s["cap"], s["act"])["postcondition"],
                      "accepted_status": evidence_for(s["cap"], s["act"]).get("accepted_status"),
                      "required": True})
    goal = spec["episode"]["goal"] if spec["kind"] == "raw" else spec["task"]["goal"]
    return {"steps": steps, "events": spec.get("events", []),
            "recovery_open": spec.get("recovery_open", {}), "intent_open": {},
            "required": {s["i"]: True for s in steps}, "seeded": True,
            "goal": goal, "denials": spec.get("denials", [])}


def _apply_seed(spec: dict[str, Any], engine: Any, memory: Any, cognitive: Any,
                registry: Any, world: dict[str, Any]) -> dict[str, Any]:
    from arion.cognition.deriver import DeterministicBeliefDeriver
    from arion.cognition.state import CognitiveState
    from arion.memory.guidance import DeterministicMemoryGuidance
    from arion.memory.lifecycle import build_episode_from_task
    from arion.memory.reflector import DeterministicReflector
    from arion.state.models import PlanStep, StepStatus, Task, TaskStatus, VerificationPolicy

    if spec["kind"] == "raw":
        episode = _episode_obj(spec["episode"])
        reflection = _reflection_obj(spec["reflection"])
    else:
        t = spec["task"]
        steps = []
        for s in t["steps"]:
            spec_a = registry.action_spec(s["cap"], s["act"])
            params = dict(s.get("params") or {})
            if s.get("res") is not None and spec_a.resource_param:
                params.setdefault(spec_a.resource_param, s["res"])
            steps.append(PlanStep(
                index=s["i"], intent=f"{s['act']} {s.get('res') or ''}".strip(),
                capability=s["cap"], action=s["act"], scope=spec_a.required_scope, params=params,
                verification=VerificationPolicy(s.get("policy") or "non_empty"),
                status=StepStatus(s["status"]), attempts=s.get("attempts", 1)))
        task = Task(id=t["id"], goal_id="goal_seed", description=t["goal"],
                    status=TaskStatus(t["status"]), steps=steps)
        episode = build_episode_from_task(task, [], registry=registry)
        episode.created_at = t["created_at"]
        episode.updated_at = t["created_at"]
        reflection = DeterministicReflector().reflect(episode)
        reflection.created_at = t["created_at"]
    stored = memory.record_episode(episode)
    if stored is not None:
        episode = stored
    canonical = memory.record_reflection(reflection)
    if canonical is not None:
        reflection = canonical
    memory.link_reflection(episode.episode_id, reflection.reflection_id)
    guidance = DeterministicMemoryGuidance().build([episode], [reflection])
    CognitiveState(memory, cognitive, DeterministicBeliefDeriver()).derive_and_store(
        [episode], [reflection], guidance)
    view = _seed_views(spec)
    view["episode_id"] = episode.episode_id
    view["task_id"] = episode.task_id
    world.setdefault("seed_views", {})[episode.episode_id] = view
    return {"episode_id": episode.episode_id, "task_id": episode.task_id,
            "outcome": episode.outcome, "kind": spec["kind"]}


# ---------------------------------------------------------------------------
# Engine construction and capture
# ---------------------------------------------------------------------------


def _episode_dict(ep: Any) -> dict[str, Any]:
    return {k: getattr(ep, k) for k in (
        "episode_id", "task_id", "goal_id", "goal", "outcome", "plan_summary", "actions",
        "resources", "verification", "failures", "authorization", "recovery", "tags",
        "importance", "reflection_id", "lifecycle", "created_at", "updated_at")}


def _reflection_dict(ref: Any) -> dict[str, Any]:
    return {k: getattr(ref, k) for k in (
        "reflection_id", "episode_id", "what_happened", "what_worked", "what_failed", "why",
        "lesson", "recommendation", "confidence", "importance", "created_at")}


def _belief_dict(b: Any) -> dict[str, Any]:
    return {k: getattr(b, k) for k in (
        "belief_id", "category", "statement", "confidence", "importance", "provenance",
        "source", "version", "superseded_at", "created_at", "updated_at")}


def _guidance_dict(g: Any) -> dict[str, Any]:
    return {k: getattr(g, k) for k in (
        "guidance_id", "category", "capability", "action", "resource", "strategy", "reason",
        "recommendation", "episode_id", "reflection_id", "confidence", "importance")}


def build_engine(case: dict[str, Any], world: dict[str, Any], state: dict[str, Any],
                 work: Path, memory_on: bool, crash: dict[str, Any] | None = None,
                 clock_offset: float | None = None):
    from arion.capabilities.append import FilesystemAppendCapability
    from arion.capabilities.filesystem import FilesystemReadCapability
    from arion.capabilities.write import FilesystemWriteCapability
    from arion.capabilities.http import HttpGetCapability, StdlibHttpTransport, UrlBoundary
    from arion.capabilities.registry import CapabilityRegistry
    from arion.cognition.deriver import DeterministicBeliefDeriver
    from arion.cognition.state import CognitiveState
    from arion.cognition.store import SQLiteCognitiveStore
    from arion.cognition.world_state import WorldStateMonitor
    from arion.intelligence.planner import DeterministicPlanner
    from arion.intelligence.router import DeterministicRouter
    from arion.memory.reflector import DeterministicReflector
    from arion.memory.store import SQLiteMemoryStore
    from arion.observability.events import EventLogger
    from arion.orchestration.authz import (AutoDenyHandler, RelativePathBoundary,
                                            ResourcePolicy)
    from arion.orchestration.engine import ArionEngine
    from arion.state.store import SQLiteStorage

    db = work / "case.db"
    storage = SQLiteStorage(db)
    registry = CapabilityRegistry()
    server = None
    sandbox = work / "sandbox"
    if "fs" in case["caps"]:
        sandbox.mkdir(exist_ok=True)
        for cls in (FilesystemReadCapability, FilesystemWriteCapability, FilesystemAppendCapability):
            registry.register(RecordingCapability(cls(sandbox), world, state, sandbox))
    if "probe" in case["caps"]:
        registry.register(ProbeCapability(world, state))
    if "http" in case["caps"]:
        server, origin = _start_http(world)
        world["origin"] = origin
        registry.register(RecordingCapability(
            HttpGetCapability(transport=StdlibHttpTransport(timeout=5.0),
                              allowed_origins={origin}), world, state))

    boundaries: dict[str, Any] = {}
    scopes: set[str] = set()
    if "probe" in case["caps"]:
        boundaries[KIND] = DenyListBoundary(world)
        scopes.add(SCOPE)
    if "fs" in case["caps"]:
        boundaries[FS_KIND] = RelativePathBoundary()
        scopes |= {"filesystem:read", "filesystem:write", "filesystem:append"}
    if "http" in case["caps"]:
        boundaries["url"] = UrlBoundary({world["origin"]})
        scopes.add("http:get")
    # The mutation cases need the MUTATION to be reachable: the audit's own
    # policy for those cases does not deny high-risk actions. This is the
    # scenario's policy, not a change to any production default - the
    # authorization behaviour itself is exercised by R04 / R04b with the
    # library defaults (risk_deny={"high"}, risk_approve={"medium"}).
    policy_kwargs: dict[str, Any] = {}
    if case.get("policy") == "allow_mutations":
        policy_kwargs["risk_deny"] = set()
    policy = ResourcePolicy(allowed_scopes=scopes, boundaries=boundaries, **policy_kwargs)

    sinks: list[Any] = [storage, CrashSink(state, work)]
    events = EventLogger(sinks=sinks)

    def resolve(text: str) -> str:
        return text.format(url=world["origin"]) if "{url}" in text else text

    inner = (DeterministicPlanner() if case.get("planner") == "production"
             else ScriptedPlanner(case, state, resolve))
    planner = PlannerProxy(inner, state)

    kwargs: dict[str, Any] = dict(storage=storage, registry=registry, planner=planner,
                                  router=DeterministicRouter(planner), events=events,
                                  policy=policy)
    if case.get("approval") == "deny":
        kwargs["approval_handler"] = AutoDenyHandler()
    if clock_offset is not None:
        # Restart AFTER the dead process's leases elapsed (default lease is
        # 300 s; waiting for it in real time would add nothing but seconds).
        from datetime import datetime, timedelta, timezone

        kwargs["lock_clock"] = lambda: (
            datetime.now(timezone.utc) + timedelta(seconds=clock_offset)).isoformat()
    memory = cognitive = None
    if memory_on:
        memory = SQLiteMemoryStore(db)
        cognitive = SQLiteCognitiveStore(db)
        monitor = WorldStateMonitor(cognitive, sink=events)
        monitor.observe("registered_capabilities", sorted(registry.list()), source="system")
        kwargs.update(memory=memory, reflector=DeterministicReflector(),
                      cognition=CognitiveState(memory, cognitive, DeterministicBeliefDeriver()),
                      belief_deriver=DeterministicBeliefDeriver(), world_monitor=monitor)
    engine = ArionEngine(**kwargs)
    return engine, memory, cognitive, storage, registry, server, resolve


def _capture(engine: Any, memory: Any, cognitive: Any, world: dict[str, Any],
             state: dict[str, Any], task_id: str, goal_text: str, case: dict[str, Any],
             extra: dict[str, Any] | None = None) -> dict[str, Any]:
    task = engine.storage.load_task(task_id)
    if task is None:
        return {"goal": goal_text, "task_id": task_id, "missing": True}
    events = engine.storage.list_events(task.id)
    plan_spec = []
    try:
        plan_spec = case["plans"].get(goal_text, [])
    except Exception:
        plan_spec = []
    steps = []
    for s in task.steps:
        spec = None
        try:
            spec = engine.registry.action_spec(s.capability, s.action)
        except Exception:
            spec = None
        resource = None
        if spec is not None and spec.resource_param:
            value = s.params.get(spec.resource_param)
            resource = value if isinstance(value, str) else None
        result = s.result if isinstance(s.result, dict) else {}
        required = True
        if s.index < len(plan_spec) and plan_spec[s.index]["cap"] == s.capability:
            required = bool(plan_spec[s.index].get("required", True))
        steps.append({
            "index": s.index, "capability": s.capability, "action": s.action, "scope": s.scope,
            "resource": resource, "params": dict(s.params), "status": s.status.value,
            "attempts": s.attempts, "max_attempts": s.max_attempts, "error": s.error,
            "skipped_reason": s.skipped_reason,
            "verification": {"policy": s.verification.policy if s.verification else None,
                             "args": dict(s.verification.args or {}) if s.verification else {}},
            "result_keys": sorted(result), "result_status": result.get("status"),
            "result_size": result.get("size"), "guidance": list(s.guidance or []),
            "side_effects": getattr(spec, "side_effects", None),
            "postcondition": evidence_for(s.capability, s.action)["postcondition"],
            "accepted_status": evidence_for(s.capability, s.action).get("accepted_status"),
            "required": required,
        })
    episode = reflection = None
    if memory is not None:
        ep = memory.get_episode_by_task(task.id)
        if ep is not None:
            episode = _episode_dict(ep)
            if ep.reflection_id:
                ref = memory.get_reflection(ep.reflection_id)
                if ref is not None:
                    reflection = _reflection_dict(ref)
    beliefs = []
    if cognitive is not None:
        beliefs = [_belief_dict(b) for b in cognitive.list_beliefs(limit=500)]
    recoveries = []
    store = getattr(engine, "recovery_store", None)
    if store is not None:
        try:
            recoveries = [{
                "recovery_id": r.recovery_id, "task_id": r.task_id, "goal_id": r.goal_id,
                "step_index": r.step_index, "capability": r.capability, "action": r.action,
                "resource": r.resource,
                "status": r.status.value if hasattr(r.status, "value") else str(r.status),
                "reason": r.reason,
            } for r in store.list_recoveries(task_id=task.id)]
        except Exception:
            try:
                recoveries = [{
                    "recovery_id": r.recovery_id, "task_id": r.task_id, "goal_id": r.goal_id,
                    "step_index": r.step_index, "capability": r.capability, "action": r.action,
                    "resource": r.resource,
                    "status": r.status.value if hasattr(r.status, "value") else str(r.status),
                    "reason": r.reason,
                } for r in store.list_recoveries(goal_id=task.goal_id)]
            except Exception as exc:  # observation only
                recoveries = [{"error": repr(exc)}]
    intents = []
    lister = getattr(engine.storage, "list_mutation_intents", None)
    if lister is not None:
        try:
            intents = [dict(getattr(i, "__dict__", {})) for i in lister(task_id=task.id)]
        except Exception as exc:  # observation only
            intents = [{"error": repr(exc)}]
    decisions = []
    transformation = state.get("last_transformation")
    if transformation is not None:
        decisions = [dict(d) for d in transformation.decisions]
    goal = None
    try:
        g = engine.storage.load_goal(task.goal_id)
        goal = g.status.value if g is not None else None
    except Exception:
        goal = None
    row = {
        "goal": goal_text, "task_id": task.id, "goal_id": task.goal_id,
        "task_status": task.status.value, "task_error": task.error,
        "completed_at": task.completed_at, "revision": task.revision,
        "goal_status": goal, "steps": steps,
        "events": [{"kind": e.kind, "step_id": e.step_id, "success": e.success,
                    "detail": e.detail if isinstance(e.detail, dict) else {}}
                   for e in events],
        "episode": episode, "reflection": reflection, "beliefs": beliefs,
        "guidance": [_guidance_dict(g) for g in (state.get("last_guidance") or [])],
        "context": state.get("last_context"),
        "plan_decisions": decisions, "recoveries": recoveries, "intents": intents,
        "world_log": [e for e in world["log"] if e.get("task") == task.id],
        "effects": dict(world.get("effects", {})),
        "goal_description_passed": state.get("goal_description_passed"),
        "ignore_guidance": bool(state.get("ignore_guidance")),
    }
    if extra:
        row.update(extra)
    return row


def _knowledge(memory: Any, cognitive: Any, world: dict[str, Any]) -> dict[str, Any]:
    from arion.memory.models import EpisodeFilter

    out: dict[str, Any] = {"episodes": [], "reflections": [], "beliefs": [],
                           "beliefs_superseded": [], "seed_views": world.get("seed_views", {})}
    if memory is None:
        return out
    for ep in memory.search_episodes(EpisodeFilter(limit=500)):
        out["episodes"].append(_episode_dict(ep))
    for ref in memory.list_recent_reflections(limit=500):
        out["reflections"].append(_reflection_dict(ref))
    if cognitive is not None:
        out["beliefs"] = [_belief_dict(b) for b in cognitive.list_beliefs(limit=500)]
        out["beliefs_superseded"] = [
            _belief_dict(b) for b in cognitive.list_beliefs(limit=500, include_superseded=True)
            if b.superseded_at]
    return out


# ---------------------------------------------------------------------------
# One case, one arm, one phase - in this process
# ---------------------------------------------------------------------------


def run_phase(case_id: str, arm: str, phase: int, work: Path, out: Path) -> int:
    case = CASE_BY_ID[case_id]
    memory_on = arm == "memory_on"
    world_path = work / "world.json"
    if world_path.exists():
        world = json.loads(world_path.read_text())
    else:
        world = {"behaviors": dict(case["world"].get("behaviors", {})),
                 "denied": list(case["world"].get("denied", [])),
                 "effects": {}, "log": [], "goal_id": None, "task_ids": [],
                 "goal_texts": {}, "http_requests": [], "seed_views": {},
                 "http_status": case["world"].get("http_status", 200),
                 "http_body": case["world"].get("http_body", "{}")}
    state: dict[str, Any] = {"current_task": None, "last_guidance": [], "last_context": None,
                             "last_transformation": None, "ignore_guidance": False,
                             "goal_description_passed": None,
                             "crash_trigger": None,
                             "flush_world": lambda: world_path.write_text(json.dumps(world, indent=1))}

    def _goal_text_of_last() -> str:
        return world.get("goal_texts", {}).get(world["task_ids"][-1], "") if world["task_ids"] else ""
    engine = memory = cognitive = storage = registry = server = resolve = None
    cycles: list[dict[str, Any]] = []
    notes: list[dict[str, Any]] = []

    crashed_before = phase == 2 and any(op.get("crash") for op in case["phase1"])

    def ensure_engine(crash: dict[str, Any] | None = None):
        nonlocal engine, memory, cognitive, storage, registry, server, resolve
        if engine is None:
            (engine, memory, cognitive, storage, registry, server,
             resolve) = build_engine(case, world, state, work, memory_on, crash,
                                     clock_offset=3600.0 if crashed_before else None)
        return engine

    def last_task_id() -> str:
        return world["task_ids"][-1]

    def write_out() -> None:
        """Written after EVERY cycle: a hard crash must not lose the captures
        of the cycles that already completed in this process."""
        out.write_text(json.dumps(
            {"case": case_id, "arm": arm, "phase": phase, "cycles": cycles, "notes": notes,
             "knowledge": _knowledge(memory, cognitive, world), "world_log": world["log"],
             "effects": world.get("effects", {}), "http_requests": world.get("http_requests", []),
             "partial": True}, indent=1, default=str))

    for op in (case["phase1"] if phase == 1 else case["phase2"]):
        if "set" in op:
            for key, value in op["set"].items():
                if key == "behaviors":
                    world["behaviors"].update(value)
                else:
                    world[key] = value
            notes.append({"world_update": op["set"]})
        if "seed" in op:
            ensure_engine()
            if memory is None:
                notes.append({"seed": "skipped: memory off"})
            else:
                notes.append({"seed": [_apply_seed(spec, engine, memory, cognitive, registry, world)
                                      for spec in op["seed"]]})
        if op.get("catch_up"):
            ensure_engine()
            learned = engine.learn_from_terminal_tasks(limit=500) if memory is not None else 0
            rebuilt = None
            if memory is not None:
                ep = memory.get_episode_by_task(last_task_id())
                if ep is not None:
                    rebuilt = _episode_dict(ep)
            notes.append({"catch_up_learned": learned, "rebuilt_episode": rebuilt})
            if rebuilt is not None:
                cycles.append(_capture(engine, memory, cognitive, world, state, last_task_id(),
                                       _goal_text_of_last(), case,
                                       {"observation_only": True, "catch_up": True}))
                write_out()
        if op.get("acknowledge_recoveries"):
            ensure_engine()
            acked: list[Any] = []
            store = getattr(engine, "recovery_store", None)
            if store is not None:
                for record in store.list_recoveries(goal_id=world.get("goal_id")):
                    if str(getattr(record.status, "value", record.status)) != "required":
                        continue
                    try:
                        engine.acknowledge_recovery(record.recovery_id, actor="audit-operator")
                        acked.append(record.recovery_id)
                    except Exception as exc:  # observation only
                        acked.append({"recovery_id": record.recovery_id, "error": repr(exc)})
            notes.append({"acknowledged_recoveries": acked})
        if op.get("observe"):
            ensure_engine()
            cycles.append(_capture(engine, memory, cognitive, world, state, last_task_id(),
                                   _goal_text_of_last(), case, {"observation_only": True}))
            write_out()
        if op.get("resume"):
            ensure_engine()
            state["current_task"] = last_task_id()
            engine.run_task(last_task_id())
            cycles.append(_capture(engine, memory, cognitive, world, state, last_task_id(),
                                   _goal_text_of_last(), case, {"resumed": True}))
            write_out()
        if "goal" in op:
            crash = op.get("crash")
            ensure_engine()
            state["crash_trigger"] = crash
            goal_text = resolve(op["goal"])
            state["ignore_guidance"] = bool(op.get("ignore_guidance"))
            if op.get("same_goal"):
                if world.get("goal_id") is None:
                    world["goal_id"] = engine.submit_goal(goal_text).id
                goal = engine.storage.load_goal(world["goal_id"])
            else:
                goal = engine.submit_goal(goal_text)
            task = engine.create_task(goal)
            world["task_ids"].append(task.id)
            world["goal_texts"][task.id] = goal_text
            state["current_task"] = task.id
            world_path.write_text(json.dumps(world, indent=1))
            engine.run_task(task.id)
            state["current_task"] = None
            state["crash_trigger"] = None
            cycles.append(_capture(engine, memory, cognitive, world, state, task.id, goal_text,
                                   case, {"same_goal": bool(op.get("same_goal"))}))
            write_out()
        world_path.write_text(json.dumps(world, indent=1))

    write_out()
    try:
        if server is not None:
            server.shutdown()
        engine.shutdown(timeout=5.0)
    except Exception:
        pass
    for obj in (memory, cognitive, storage):
        try:
            if obj is not None:
                obj.close()
        except Exception:
            pass
    return 0


# ---------------------------------------------------------------------------
# Unit probes: the knowledge-layer API fed with hand-built episodes
# ---------------------------------------------------------------------------


def unit_probes() -> dict[str, Any]:
    """Feed the tree's guidance builder / reflector / deriver with episodes
    whose step evidence is explicit, and report what knowledge comes out.
    No engine, no task: this is the use-time revalidation probe (K11)."""
    from arion.memory.guidance import DeterministicMemoryGuidance, build_guidance_for_episode
    from arion.memory.reflector import DeterministicReflector
    from arion.cognition.deriver import DeterministicBeliefDeriver

    def mk(episode_id, goal, outcome, steps, verification, failures=None, denials=None,
           importance=0.5, recovery=None):
        spec = _seed_raw(episode_id=episode_id, task_id=f"task_{episode_id}", goal=goal,
                         outcome=outcome, steps=steps, verification=verification,
                         failures=failures, denials=denials, importance=importance,
                         recovery=recovery)
        return _episode_obj(spec["episode"]), spec

    probes = []
    shapes = [
        ("P1 old-format all-skipped 'completed'", "probe beta", "completed",
         [{"i": 0, "cap": "probe.tool", "act": "act", "res": "beta", "status": "skipped",
           "policy": "schema_keys", "attempts": 0}],
         {"passed": [], "failed": [], "policies": {"0": "schema_keys"}, "unverifiable": []},
         None, None, 0.5, None),
        ("P2 shape-only 'success' on a real write", "write report.txt", "completed",
         [{"i": 0, "cap": "filesystem.write", "act": "write", "res": "report.txt",
           "status": "succeeded", "policy": "write_verified", "kind": FS_KIND,
           "params": {"content": "x"}}],
         {"passed": [0], "failed": [], "policies": {"0": "write_verified"}, "unverifiable": []},
         None, None, 0.5, None),
        ("P3 shape-only 'success' on an HTTP fetch", "fetch http://x/y", "completed",
         [{"i": 0, "cap": "http.get", "act": "get", "res": "http://x/y", "status": "succeeded",
           "policy": "schema_keys"}],
         {"passed": [0], "failed": [], "policies": {"0": "schema_keys"}, "unverifiable": []},
         None, None, 0.5, None),
        ("P4 task-level failure, nothing executed", "probe alpha", "failed",
         [{"i": 0, "cap": "probe.tool", "act": "act", "res": "alpha", "status": "pending",
           "policy": "schema_keys", "attempts": 0}],
         {"passed": [], "failed": [], "policies": {"0": "schema_keys"}, "unverifiable": []},
         [{"step": None, "error": "planning failed", "category": "planning"}], None, 0.7, None),
        ("P5 in-doubt mutation filed as an execution failure", "append journal.txt", "failed",
         [{"i": 0, "cap": "filesystem.append", "act": "append", "res": "journal.txt",
           "status": "failed", "policy": "append_verified", "kind": FS_KIND,
           "params": {"content": "x"}}],
         {"passed": [], "failed": [0], "policies": {"0": "append_verified"}, "unverifiable": []},
         [{"step": 0, "capability": "filesystem.append", "action": "append",
           "error": "mutation failed: interrupted; recovery required", "category": "execution"}],
         None, 0.7, {"resumed": False, "plan_only_resume": False, "in_doubt": True}),
        ("P6 genuine policy denial", "probe alpha", "denied",
         [{"i": 0, "cap": "probe.tool", "act": "act", "res": "alpha", "status": "failed",
           "policy": "schema_keys"}],
         {"passed": [], "failed": [0], "policies": {"0": "schema_keys"}, "unverifiable": []},
         [{"step": 0, "capability": "probe.tool", "action": "act",
           "error": "resource outside boundary", "category": "execution"}],
         [{"scope": SCOPE, "resource_kind": KIND, "resource": "alpha",
           "reason": "resource outside boundary"}], 0.65, None),
        ("P7 mixed: one step succeeded, one skipped", "probe alpha beta", "completed",
         [{"i": 0, "cap": "probe.tool", "act": "act", "res": "alpha", "status": "succeeded",
           "policy": "schema_keys"},
          {"i": 1, "cap": "probe.tool", "act": "act", "res": "beta", "status": "skipped",
           "policy": "schema_keys", "attempts": 0}],
         {"passed": [0], "failed": [], "policies": {"0": "schema_keys", "1": "schema_keys"},
          "unverifiable": []},
         None, None, 0.5, None),
        ("P8 genuine verified success (control)", "probe alpha", "completed",
         [{"i": 0, "cap": "probe.tool", "act": "act", "res": "alpha", "status": "succeeded",
           "policy": "schema_keys"}],
         {"passed": [0], "failed": [], "policies": {"0": "schema_keys"}, "unverifiable": []},
         None, None, 0.5, None),
    ]
    for name, goal, outcome, steps, verification, failures, denials, importance, recovery in shapes:
        episode, spec = mk(name.split()[0], goal, outcome, steps, verification, failures,
                           denials, importance, recovery)
        reflection = DeterministicReflector().reflect(episode)
        guidance = build_guidance_for_episode(episode, reflection)
        all_guidance = DeterministicMemoryGuidance().build([episode], [reflection])
        beliefs = DeterministicBeliefDeriver().derive([episode], [reflection], all_guidance)
        probes.append({
            "name": name, "episode_id": episode.episode_id, "outcome_label": episode.outcome,
            "steps": spec["steps"], "events": spec["events"],
            "denials": spec["episode"]["authorization"]["denials"],
            "recovery_open": {"step_0": True} if recovery and recovery.get("in_doubt") else {},
            "guidance": _guidance_dict(guidance) if guidance is not None else None,
            "all_guidance": [_guidance_dict(g) for g in all_guidance],
            "reflection": _reflection_dict(reflection),
            "beliefs": [_belief_dict(b) for b in beliefs],
        })
    return {"probes": probes}


def tree_facts() -> dict[str, Any]:
    """What the tree's data model can even EXPRESS. Observation only."""
    import dataclasses
    import inspect as _inspect

    from arion.capabilities.registry import ActionSpec
    from arion.memory import models as memory_models
    from arion.memory.guidance import apply_guidance_to_steps
    from arion.observability.events import EVENT_KINDS
    from arion.orchestration import engine as engine_mod
    from arion.state.models import PlanStep, StepStatus, TaskStatus

    def fields(cls: Any) -> list[str]:
        try:
            return [f.name for f in dataclasses.fields(cls)]
        except Exception:
            return [n for n in dir(cls) if not n.startswith("_")]

    verify_src = _inspect.getsource(engine_mod.ArionEngine._verify)
    policies = sorted({p for p in ("non_empty", "schema_keys", "write_verified",
                                   "append_verified", "exists", "http_status_ok",
                                   "read_back", "independent")
                       if f'"{p}"' in verify_src or f"'{p}'" in verify_src})
    episode_fields = fields(memory_models.Episode)
    verification_fields = fields(memory_models.EpisodeVerification) \
        if hasattr(memory_models, "EpisodeVerification") else []
    facts = {
        "arion_file": __import__("arion").__file__,
        "plan_step_fields": fields(PlanStep),
        "plan_step_has_required": "required" in fields(PlanStep),
        "action_spec_fields": fields(ActionSpec),
        "action_spec_has_postcondition": "postcondition" in fields(ActionSpec),
        "action_spec_has_evidence": "evidence" in fields(ActionSpec),
        "step_status_values": [s.value for s in StepStatus],
        "task_status_values": [t.value for t in TaskStatus],
        "episode_fields": episode_fields,
        "episode_verification_fields": verification_fields,
        "verify_policies_in_engine": policies,
        "event_kinds": list(EVENT_KINDS),
        "event_kinds_in_doubt": [k for k in EVENT_KINDS if "doubt" in k or "recovery" in k
                                 or "intent" in k],
        "has_episode_outcome_for": hasattr(engine_mod, "episode_outcome_for"),
        "has_learn_from_terminal_tasks": hasattr(engine_mod.ArionEngine,
                                                 "learn_from_terminal_tasks"),
        "has_list_mutation_intents": False,
        "apply_guidance_accepts_goal_description":
            "goal_description" in _inspect.signature(apply_guidance_to_steps).parameters,
        # agent 6 defines the vocabulary in arion.memory.models; older trees
        # may re-export it from the engine module.
        "non_execution_failure_categories": getattr(
            memory_models, "NON_EXECUTION_FAILURE_CATEGORIES",
            getattr(engine_mod, "NON_EXECUTION_FAILURE_CATEGORIES", None)),
    }
    try:
        from arion.state.store import SQLiteStorage
        facts["has_list_mutation_intents"] = hasattr(SQLiteStorage, "list_mutation_intents")
    except Exception:
        pass
    return facts


def main() -> int:
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--phase")
    ap.add_argument("--case")
    ap.add_argument("--arm")
    ap.add_argument("--work")
    ap.add_argument("--out")
    ap.add_argument("--unit", action="store_true")
    ap.add_argument("--facts", action="store_true")
    args = ap.parse_args()
    if args.facts:
        Path(args.out).write_text(json.dumps(tree_facts(), indent=1, default=str))
        return 0
    if args.unit:
        Path(args.out).write_text(json.dumps(unit_probes(), indent=1, default=str))
        return 0
    return run_phase(args.case, args.arm, int(args.phase), Path(args.work), Path(args.out))


if __name__ == "__main__":
    raise SystemExit(main())
