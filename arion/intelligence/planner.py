"""Intelligence layer: planning behind a protocol.

The planner turns a goal into an ordered list of PlanSteps. The default
implementation is a small deterministic task-decomposition engine so the whole
spine runs without any LLM (ADR-005, ADR-008). Future model-backed planners
implement the same Planner protocol and are selected via the ModelRouter.
"""

from __future__ import annotations

import re
from typing import Any, Protocol

from arion.capabilities.registry import CapabilityRegistry
from arion.intelligence.router import ModelRouter
from arion.state.models import PlanStep, VerificationPolicy


class Planner(Protocol):
    def plan(
        self,
        goal_description: str,
        task_id: str,
        registry: CapabilityRegistry,
        context: Any | None = None,  # PlanningContext (memory digest) - informational only
    ) -> list[PlanStep]: ...

    def required_capabilities(self, goal_description: str) -> set[str]:
        """Which capabilities this planner requires for a goal (ADR-018).

        The engine gates on this before planning: a required capability that
        is not registered durably BLOCKS the goal (missing_capability) instead
        of failing/replanning in a loop. A planner that cannot declare its
        requirements fails closed (the engine refuses to plan). Never return
        an empty set to mean 'unknown'."""
        ...


# Action templates keyed by the capability.plan intent keyword.
_ACTION_TEMPLATES: dict[str, dict[str, Any]] = {
    "read": {"action": "read", "scope": "filesystem:read", "verify": VerificationPolicy("non_empty")},
    "list": {"action": "list", "scope": "filesystem:read", "verify": VerificationPolicy("non_empty")},
}


class DeterministicPlanner:
    """Rule-based planner: map goal intents to capability actions.

    Currently understands repository-inspection goals that decompose into
    list/read steps against the filesystem.read capability. It is deliberately
    tiny - it exists to prove the spine, not to be clever.
    """

    def __init__(self, router: ModelRouter | None = None):
        self._router = router  # reserved: planner can consult the router later
        self.last_transformation = None  # PlanTransformation | None (audit, ADR-013)
        self.last_source: str | None = "deterministic"  # ADR-057 D3 source marker

    def plan(
        self,
        goal_description: str,
        task_id: str,
        registry: CapabilityRegistry,
        context: Any | None = None,
    ) -> list[PlanStep]:
        text = goal_description.lower().strip()

        # HTTP-fetch goals (ADR-018): the http.get capability is used when it
        # is registered and the goal asks to fetch a URL.
        if self._is_http_goal(text) and registry.has("http.get"):
            url = _extract_url(goal_description)
            if url is None:
                raise ValueError(
                    f"http goal has no URL to fetch: {goal_description!r} "
                    "(goal must contain an http(s) URL)"
                )
            steps = [
                PlanStep(
                    index=0,
                    intent="fetch url",
                    capability="http.get",
                    action="get",
                    scope="http:get",
                    params={"url": url},
                    verification=VerificationPolicy("schema_keys", {"keys": ["status", "body"]}),
                )
            ]
        # Git-history goals (ADR-017): the git.log capability is used when it
        # is registered and the goal asks about history/commits/branches.
        elif self._is_git_goal(text) and registry.has("git.log"):
            steps = [
                PlanStep(
                    index=0,
                    intent="read git history",
                    capability="git.log",
                    action="log",
                    scope="git:read",
                    params={"repo": ".", "limit": 10},
                    verification=VerificationPolicy("schema_keys", {"keys": ["commits"]}),
                ),
                PlanStep(
                    index=1,
                    intent="list branches",
                    capability="git.log",
                    action="branches",
                    scope="git:read",
                    params={"repo": "."},
                    verification=VerificationPolicy("schema_keys", {"keys": ["branches"]}),
                ),
            ]
        else:
            if not registry.has("filesystem.read"):
                raise ValueError("capability 'filesystem.read' not registered - cannot plan")
            if "summarize" in text or "explore" in text or "inspect" in text:
                # Explore the repository tree, then read the most relevant files.
                steps = [
                    PlanStep(
                        index=0,
                        intent="list root",
                        capability="filesystem.read",
                        action="list",
                        scope="filesystem:read",
                        params={"path": "."},
                        verification=VerificationPolicy("non_empty"),
                    ),
                    PlanStep(
                        index=1,
                        intent="read key files",
                        capability="filesystem.read",
                        action="read",
                        scope="filesystem:read",
                        params=self._key_files(text),
                        verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
                    ),
                ]
            else:
                # Fallback: attempt a direct read of a path mentioned in the goal
                # (e.g. a file name). ONLY for goals whose intent is to read: a
                # read cannot satisfy "rename source.txt to target.txt", and
                # completing such a goal after a successful read would report an
                # outcome that never happened. Fail closed on anything else.
                m = re.search(r"(\S+\.\w+)", goal_description)
                if not m or not self._is_read_intent(text):
                    raise ValueError(
                        f"goal not decomposable by DeterministicPlanner: {goal_description!r} "
                        "(the read fallback only decomposes read-style goals; extend planner "
                        "templates or use a model-backed planner)"
                    )
                steps = [
                    PlanStep(
                        index=0,
                        intent="read file",
                        capability="filesystem.read",
                        action="read",
                        scope="filesystem:read",
                        params={"path": m.group(1)},
                        verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
                    )
                ]

        # Memory-driven planning: if the context carries structured guidance
        # (from prior experience), re-target steps away from known-failing
        # resources. Informational only - authorization still decides.
        # Non-mutating + auditable: the original plan is retained in
        # self.last_transformation, and each transformed step carries its
        # guidance provenance.
        self.last_transformation = None
        if context is not None and getattr(context, "guidance", None):
            from arion.memory.guidance import apply_guidance_to_steps, registry_resource_param

            transformation = apply_guidance_to_steps(
                steps,
                context.guidance,
                resource_param_resolver=lambda cap, act: registry_resource_param(registry, cap, act),
                action_meta_resolver=lambda cap, act: registry.action_spec(cap, act),
                # The goal text decides which targets are explicitly requested
                # and therefore never substitutable.
                goal_description=goal_description,
            )
            self.last_transformation = transformation
            steps = transformation.transformed
        self.last_source = "deterministic"  # ADR-057 D3 source marker (reaffirmed)
        return steps

    # Intents a READ can honestly satisfy. Anything else (rename, move,
    # delete, write, append, transform, ...) needs a capability-backed template;
    # the deterministic planner refuses it instead of planning a read that
    # would "complete" the goal without doing the work.
    _READ_INTENTS = (
        "read", "show", "display", "view", "open", "print", "cat", "inspect",
        "check", "find", "search", "list", "summarize", "summarise", "explore",
        "look", "get", "fetch", "describe", "review", "analyze", "analyse",
        "examine", "tell", "scan", "grep", "browse", "count",
    )
    # A read intent only counts in a position where it reads as the request:
    # the first word, a question word, or right after a request leader. This
    # keeps nouns out ("write report.txt", "copy notes.txt to list.txt").
    _INTENT_LEADERS = (
        "please", "kindly", "and", "then", "also", "first", "just", "simply",
        "can", "could", "would", "will", "should", "must", "you",
    )
    _INTENT_QUESTIONS = ("what", "which", "who", "where", "how")
    _INFINITIVE_LEADERS = ("want", "need", "like", "have", "try", "wish", "going", "attempt")

    @classmethod
    def _is_read_intent(cls, text: str) -> bool:
        words = re.findall(r"[a-z]+", text.lower())
        if not words:
            return False
        if words[0] in cls._READ_INTENTS or words[0] in cls._INTENT_QUESTIONS:
            return True
        for index, word in enumerate(words):
            if word not in cls._READ_INTENTS:
                continue
            if index >= 1 and words[index - 1] in cls._INTENT_LEADERS:
                return True
            if (index >= 2 and words[index - 1] == "to"
                    and words[index - 2] in cls._INFINITIVE_LEADERS):
                return True
        return False

    @staticmethod
    def _is_git_goal(text: str) -> bool:
        """Deterministic heuristic: the goal asks about repository history."""
        return any(k in text for k in ("git", "history", "commit", "branch", "reflog"))

    @staticmethod
    def _is_http_goal(text: str) -> bool:
        """Deterministic heuristic: the goal asks to fetch a URL over HTTP(S)."""
        return "http://" in text or "https://" in text or "fetch" in text or "download" in text

    def required_capabilities(self, goal_description: str) -> set[str]:
        """Which capabilities THIS planner needs for a goal (ADR-017/018). The
        engine gates on this so a goal whose required capability is missing is
        durably BLOCKED instead of failing/replanning in a loop. Never returns
        an empty set for an undetermined goal."""
        return planner_requirements(goal_description)

    @staticmethod
    def _key_files(text: str) -> dict[str, Any]:
        """Heuristic: which files to read when summarizing a repo."""
        files: list[str] = []
        for candidate in ("README.md", "readme.md", "pyproject.toml", "package.json"):
            if candidate.lower() in text:
                files.append(candidate)
        if not files:
            files = ["README.md"]
        return {"path": files[0]}


def _extract_url(goal_description: str) -> str | None:
    """First http(s) URL in the goal text (deterministic)."""
    m = re.search(r"https?://[^\s]+", goal_description)
    return m.group(0).rstrip(".,;:)") if m else None


def planner_requirements(goal_description: str) -> set[str]:
    """Shared deterministic capability-requirement heuristic (ADR-018).

    Order matters: http fetch goals -> http.get; git-history goals -> git.log;
    everything else -> filesystem.read. Never returns an empty set for a
    decomposable goal: an undetermined goal means the planner cannot declare
    its requirements, which the engine treats as fail-closed."""
    text = goal_description.lower().strip()
    if DeterministicPlanner._is_http_goal(text):
        return {"http.get"}
    if DeterministicPlanner._is_git_goal(text):
        return {"git.log"}
    return {"filesystem.read"}
