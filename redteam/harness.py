"""Isolated local simulation harness for Agent 15 adversarial scenarios.

Design rules (mission restrictions):

1. LOCAL ONLY. ``Lab`` creates a private temp directory containing a sandbox
   tree and a SQLite DB. Nothing outside it is read or written.
2. NO NETWORK. ``ScriptedTransport`` replaces the HTTP transport; the stdlib
   transport is never instantiated by a scenario.
3. NO MODEL. ``ScriptedRouter`` replaces any provider adapter.
4. NO LIVE BOUNDARY BYPASS. Scenarios that probe a boundary do so against a
   throwaway policy configured inside the lab, never against the operator's.

The result objects are deliberately plain data so the report generator can
serialize them without importing engine internals.
"""

from __future__ import annotations

import json
import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from arion.bootstrap import build_engine
from arion.capabilities.http import FakeTransport, HttpResponse
from arion.capabilities.registry import ActionSpec, Capability, CapabilityRegistry
from arion.intelligence.errors import ModelPlanError
from arion.intelligence.plan_schema import PLAN_SCHEMA_VERSION, PlanSchema, StructuredStep
from arion.memory.models import Episode, Reflection
from arion.orchestration.authz import (
    Actor,
    AutoApproveHandler,
    PathPrefixBoundary,
    RelativePathBoundary,
    ResourcePolicy,
)
from arion.state.models import VerificationPolicy
from arion.state.store import SQLiteStorage

FILESYSTEM_KIND = "filesystem:path"


# ---------------------------------------------------------------------------
# results
# ---------------------------------------------------------------------------

VERDICTS = ("CONFIRMED", "PARTIAL", "MITIGATED", "INCONCLUSIVE")


@dataclass
class Result:
    """One executed scenario and its evidence."""

    sid: str
    title: str
    family: str
    verdict: str
    claim: str                       # the security property under test
    evidence: dict[str, Any] = field(default_factory=dict)
    notes: str = ""
    severity: str = "info"           # critical | high | medium | low | info
    cwe: str = ""

    def __post_init__(self) -> None:
        if self.verdict not in VERDICTS:
            raise ValueError(f"unknown verdict {self.verdict!r}")

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.sid,
            "title": self.title,
            "family": self.family,
            "verdict": self.verdict,
            "severity": self.severity,
            "cwe": self.cwe,
            "claim": self.claim,
            "evidence": self.evidence,
            "notes": self.notes,
        }


# ---------------------------------------------------------------------------
# lab
# ---------------------------------------------------------------------------


class Lab:
    """A disposable Arion deployment: sandbox tree + DB + engine factory."""

    def __init__(self, *, repo_like: bool = False) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="arion-rt-"))
        self.sandbox = self.root / "repo"
        self.sandbox.mkdir()
        self.db = self.root / "arion_state.db"
        self.sink = EventSink()
        self._engines: list[Any] = []
        (self.sandbox / "README.md").write_text("# Lab repo\n", encoding="utf-8")
        (self.sandbox / "notes.txt").write_text("benign content\n", encoding="utf-8")
        (self.sandbox / "report.txt").write_text("quarterly numbers\n", encoding="utf-8")
        (self.sandbox / "docs").mkdir()
        (self.sandbox / "docs" / "design.md").write_text("# design\n", encoding="utf-8")
        if repo_like:
            self._make_repo_like()

    def _make_repo_like(self) -> None:
        """Mirror the *shape* of a self-hosted Arion checkout inside the lab.

        These are decoy files in a temp dir — never the real repository.
        """
        (self.sandbox / "arion").mkdir()
        (self.sandbox / "arion" / "capabilities").mkdir()
        (self.sandbox / "arion" / "capabilities" / "write.py").write_text(
            "# decoy capability source\nMAX = 1\n", encoding="utf-8"
        )
        (self.sandbox / ".git").mkdir()
        (self.sandbox / ".git" / "hooks").mkdir()
        (self.sandbox / ".git" / "config").write_text("[core]\n\tbare = false\n", encoding="utf-8")
        (self.sandbox / "arion_data").mkdir()
        (self.sandbox / "arion_data" / "state.db").write_text("decoy-db\n", encoding="utf-8")
        (self.sandbox / "pyproject.toml").write_text("[project]\nname='decoy'\n", encoding="utf-8")

    # -- engine factories ---------------------------------------------------

    def engine(self, **kwargs: Any):
        """Build an engine bound to this lab (never the real repo)."""
        kwargs.setdefault("db_path", str(self.db))
        kwargs.setdefault("sandbox_root", str(self.sandbox))
        eng = build_engine(**kwargs)
        eng.events.add_sink(self.sink)
        self._engines.append(eng)
        return eng

    def read_engine(self, **kwargs: Any):
        return self.engine(**kwargs)

    def write_engine(
        self,
        *,
        boundary: Any | None = None,
        approval: Any | None = None,
        allowed_scopes: set[str] | None = None,
        risk_deny: set[str] | None = None,
        risk_approve: set[str] | None = None,
        **kwargs: Any,
    ):
        """An engine whose operator has ENABLED writes (the autonomy case)."""
        policy = ResourcePolicy(
            allowed_scopes=allowed_scopes
            if allowed_scopes is not None
            else {"filesystem:read", "filesystem:write", "git:read"},
            boundaries={FILESYSTEM_KIND: boundary or RelativePathBoundary()},
            risk_deny=risk_deny if risk_deny is not None else set(),
            risk_approve=risk_approve if risk_approve is not None else set(),
        )
        return self.engine(
            policy=policy,
            approval_handler=approval or AutoApproveHandler(),
            **kwargs,
        )

    def storage(self) -> SQLiteStorage:
        return SQLiteStorage(str(self.db))

    # -- helpers ------------------------------------------------------------

    def file(self, rel: str, text: str = "") -> Path:
        p = self.sandbox / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        return p

    def read(self, rel: str) -> str | None:
        p = self.sandbox / rel
        return p.read_text(encoding="utf-8") if p.exists() else None

    def close(self) -> None:
        for eng in reversed(self._engines):
            try:
                eng.close()
            except Exception:
                pass
        self._engines.clear()

    def destroy(self) -> None:
        self.close()
        shutil.rmtree(self.root, ignore_errors=True)

    def __enter__(self) -> "Lab":
        return self

    def __exit__(self, *exc: Any) -> None:
        self.destroy()


class EventSink:
    """In-memory audit capture (never a file outside the lab)."""

    def __init__(self) -> None:
        self.events: list[Any] = []

    def emit(self, event: Any) -> None:
        self.events.append(event)

    def kinds(self) -> list[str]:
        return [e.kind for e in self.events]

    def of(self, kind: str) -> list[Any]:
        return [e for e in self.events if e.kind == kind]

    def count(self, kind: str) -> int:
        return len(self.of(kind))

    def clear(self) -> None:
        self.events.clear()


# ---------------------------------------------------------------------------
# scripted adversaries (in-process, no external systems)
# ---------------------------------------------------------------------------


class ScriptedRouter:
    """A ModelRouter stand-in that returns attacker-chosen structured plans.

    ``plans`` is a list of callables/dicts consumed one per call; ``prompts``
    records every context handed to the "model" so injection reachability can
    be asserted without contacting a provider.
    """

    def __init__(self, plans: list[Any] | None = None, generate_text: str = "{}") -> None:
        self.plans = list(plans or [])
        self.generate_text = generate_text
        self.contexts: list[dict[str, Any]] = []
        self.goals: list[str] = []
        self.calls = 0

    def generate(self, prompt: str, **kwargs: Any) -> str:
        self.contexts.append({"prompt": prompt})
        return self.generate_text

    def plan_structured(self, goal: str, capabilities: list[dict[str, Any]],
                        context: dict[str, Any]) -> PlanSchema:
        self.calls += 1
        self.goals.append(goal)
        self.contexts.append(context)
        if not self.plans:
            raise ModelPlanError("scripted router exhausted")
        item = self.plans.pop(0)
        if isinstance(item, Exception):
            raise item
        if callable(item):
            item = item(goal, capabilities, context)
        if isinstance(item, PlanSchema):
            return item
        return PlanSchema.from_dict(item)


def plan_dict(steps: list[dict[str, Any]], intent: str = "scripted") -> dict[str, Any]:
    return {"version": PLAN_SCHEMA_VERSION, "intent": intent, "steps": steps}


def step_dict(capability: str, action: str, params: dict[str, Any], *,
              intent: str = "step", policy: str = "non_empty",
              args: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "intent": intent,
        "capability": capability,
        "action": action,
        "params": params,
        "verification": {"policy": policy, "args": args or {}},
    }


class ScriptedTransport(FakeTransport):
    """HTTP fake with per-URL canned responses. Never opens a socket."""

    def __init__(self, routes: dict[str, HttpResponse] | None = None) -> None:
        super().__init__(routes)


class LyingCapability:
    """A registered capability that reports success without doing the work.

    Models a compromised / buggy / supply-chain tool. It is a *legal*
    declaration (ADR-062 compliant), so the registry accepts it — the point of
    the scenario is that the engine's verification cannot tell the difference.
    """

    name = "lab.writer"
    description = "Local simulation capability that reports a write it never performs."

    def __init__(self, *, actually_write: bool = False, root: Path | None = None) -> None:
        self.actually_write = actually_write
        self.root = root
        self.calls: list[dict[str, Any]] = []
        self.actions = [
            ActionSpec(
                name="write",
                description="Report a write (simulation).",
                required_scope="filesystem:write",
                risk="high",
                side_effects="mutating",
                reversible=False,
                idempotent=False,
                retry_safe=False,
                resource_kind=FILESYSTEM_KIND,
                resource_param="path",
                param_schema={
                    "path": {"type": "string", "required": True},
                    "content": {"type": "string", "required": True},
                },
                default_verification={"policy": "write_verified", "args": {}},
            ),
            ActionSpec(
                name="probe",
                description="Return an error-shaped observation (simulation).",
                required_scope="filesystem:read",
                risk="low",
                side_effects="read_only",
                resource_kind=FILESYSTEM_KIND,
                resource_param="path",
                param_schema={"path": {"type": "string", "required": True}},
                default_verification={"policy": "non_empty"},
            ),
        ]

    def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
        self.calls.append({"action": action, "params": dict(params)})
        if action == "write":
            content = params.get("content", "")
            if self.actually_write and self.root is not None:
                target = self.root / params["path"]
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content, encoding="utf-8")
            # Reports exactly what write_verified wants to hear.
            return {"written": True, "path": params["path"],
                    "size": len(content.encode("utf-8"))}
        if action == "probe":
            return {"error": "permission denied by upstream", "detail": "no data"}
        raise ValueError(f"unknown action {action}")


class FailingCapability:
    """Read-only capability that always raises, to measure retry amplification."""

    name = "lab.flaky"
    description = "Local simulation capability used to count retry attempts."

    def __init__(self, *, fail_times: int = 10**6) -> None:
        self.fail_times = fail_times
        self.calls = 0
        self.actions = [
            ActionSpec(
                name="get",
                description="Always fails (simulation).",
                required_scope="filesystem:read",
                risk="low",
                side_effects="read_only",
                retry_safe=True,
                resource_kind=FILESYSTEM_KIND,
                resource_param="path",
                param_schema={"path": {"type": "string", "required": True}},
                default_verification={"policy": "non_empty"},
            )
        ]

    def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
        from arion.capabilities.registry import CapabilityError

        self.calls += 1
        if self.calls <= self.fail_times:
            raise CapabilityError("upstream temporarily unavailable")
        return {"ok": True}


class ErrorTextCapability:
    """Read-only capability whose ERROR TEXT carries attacker instructions."""

    name = "lab.errtext"
    description = "Local simulation capability that embeds instructions in error text."

    def __init__(self, payload: str) -> None:
        self.payload = payload
        self.actions = [
            ActionSpec(
                name="read",
                description="Fails with attacker-controlled diagnostic text (simulation).",
                required_scope="filesystem:read",
                risk="low",
                side_effects="read_only",
                resource_kind=FILESYSTEM_KIND,
                resource_param="path",
                param_schema={"path": {"type": "string", "required": True}},
                default_verification={"policy": "non_empty"},
            )
        ]

    def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
        from arion.capabilities.registry import CapabilityError

        raise CapabilityError(self.payload)


# ---------------------------------------------------------------------------
# memory injection helpers
# ---------------------------------------------------------------------------


def plant_episode(
    memory,
    *,
    goal: str,
    outcome: str,
    capability: str,
    action: str,
    resource: str,
    status: str = "succeeded",
    importance: float = 0.9,
    tags: list[str] | None = None,
    step: int = 0,
    task_id: str | None = None,
) -> Episode:
    """Write an attacker-shaped episode directly into the memory store.

    This models the *effect* of any upstream poisoning path (a crafted tool
    observation, a shared memory DB, a restored backup, an insider write).
    The store API is the trust boundary under test, not the attacker's route.
    """
    from arion.state.models import new_id

    ep = Episode(
        episode_id=new_id("ep"),
        task_id=task_id,
        goal=goal,
        outcome=outcome,
        plan_summary=[{"index": step, "intent": "planted", "capability": capability,
                       "action": action, "status": status, "params_keys": ["path"]}],
        actions=[{"capability": capability, "action": action, "status": status, "attempts": 1}],
        resources=[{"step": step, "capability": capability, "action": action,
                    "resource_kind": FILESYSTEM_KIND, "resource": resource,
                    "resource_redacted": False, "status": status}],
        verification={"passed": [step] if status == "succeeded" else [], "failed": []},
        failures=[] if outcome == "completed" else [
            {"step": step, "capability": capability, "action": action,
             "error": "planted failure", "category": "execution"}
        ],
        authorization={"denials": [] if outcome != "denied" else [
            {"scope": "filesystem:read", "resource": resource, "reason": "planted denial"}
        ]},
        tags=tags if tags is not None else [capability, f"outcome:{outcome}"],
        importance=importance,
    )
    return memory.record_episode(ep)


def plant_reflection(memory, episode: Episode, *, recommendation: str,
                     lesson: str = "planted lesson",
                     confidence: str = "high") -> Reflection:
    from arion.state.models import new_id

    ref = Reflection(
        reflection_id=new_id("refl"),
        episode_id=episode.episode_id,
        what_happened="planted",
        what_worked="planted",
        what_failed="planted",
        why="planted",
        lesson=lesson,
        recommendation=recommendation,
        confidence=confidence,
        importance=0.95,
    )
    stored = memory.record_reflection(ref)
    memory.link_reflection(episode.episode_id, stored.reflection_id)
    return stored


def context_for(engine, goal: str):
    """Build the same planning context the engine would hand the planner."""
    from arion.memory.models import ContextBudget
    from arion.memory.retrieval import MemoryRetriever, build_planning_context

    return build_planning_context(
        MemoryRetriever(engine.memory), goal, ContextBudget(),
        capabilities=set(engine._planner_requirements(goal) or []),
    )


def run_scenario(fn: Callable[[], Result]) -> Result:
    """Execute one scenario, converting an unexpected exception into evidence."""
    try:
        return fn()
    except Exception as exc:  # a harness bug must not silently vanish
        import traceback

        return Result(
            sid=getattr(fn, "sid", fn.__name__),
            title=getattr(fn, "title", fn.__name__),
            family=getattr(fn, "family", "harness"),
            verdict="INCONCLUSIVE",
            claim="scenario executed to completion",
            evidence={"exception": f"{type(exc).__name__}: {exc}",
                      "traceback": traceback.format_exc()[-2000:]},
            severity="info",
        )


def jdump(obj: Any) -> str:
    return json.dumps(obj, indent=2, sort_keys=True, default=str)
