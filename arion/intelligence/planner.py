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


# Effects the deterministic planner has NO template for.  It can only inspect
# (filesystem.read list/read), read git history (git.log) and fetch a URL
# (http.get).  A goal that asks for one of these effects must be REFUSED:
# silently planning a read of a path that happens to appear in the text turns
# an unsupported task into a "successful" one (issue #22 F01 - "rename
# source.txt to target.txt" used to complete as a read of source.txt).
_UNSUPPORTED_EFFECT_VERBS = frozenset({
    "rename", "move", "mv", "delete", "remove", "rm", "copy", "cp", "duplicate",
    "create", "write", "append", "edit", "modify", "replace", "overwrite",
    "truncate", "touch", "mkdir", "chmod", "chown", "symlink", "link",
    "upload", "send", "email", "post", "put", "patch", "publish", "deploy",
    "install", "execute", "exec", "run", "invoke", "trigger", "schedule",
    "cancel", "approve", "reject", "purchase", "pay", "transfer", "insert",
    "change", "update", "merge", "push", "rebase", "checkout",
    "revert", "restore", "import", "export", "sync", "migrate",
})

# Verbs that make a goal explicitly inspection-shaped.
_READ_INTENT_VERBS = frozenset({
    "read", "show", "list", "view", "open", "display", "print", "cat",
    "inspect", "summarize", "summarise", "explore", "review", "search",
    "find", "grep", "look", "check", "examine", "describe", "explain",
    "what", "which", "who", "where", "when", "how", "tell", "get", "fetch",
    "download", "query", "history", "log", "diff", "status",
})

_FILENAME_TOKEN = re.compile(r"\.\w+$")

# Words after which a verb reads as a REQUEST ("... and delete it", "please
# rename ...", "the file should be deleted").  A verb anywhere else in the
# sentence is treated as a noun/modifier ("show the change log") and does not
# refuse an inspection goal.
_IMPERATIVE_TRIGGERS = frozenset({
    "and", "then", "also", "please", "to", "must", "should", "will",
    "can", "could", "would", "after", "before", "finally", "next", "first",
    "second", "not", "never", "do", "dont", "don't", "now",
})

# "... be deleted", "was moved": a passive request.  A passive verb in a
# sentence that already contains a read-intent word describes a past event
# instead ("what has been changed", "tell me which files were deleted").
_COPULA_TRIGGERS = frozenset({"be", "been", "is", "are", "was", "were"})

# "can you delete ..." - "you" only introduces a request after a modal.
_MODALS_BEFORE_YOU = frozenset({
    "can", "could", "would", "will", "should", "must", "do", "dont", "don't",
})


def _prose_tokens(text: str) -> list[tuple[str, bool]]:
    """(token, clause_initial) for the goal words that are NOT identifiers.

    ``post-processing.md`` and ``https://host/path`` are identifiers, not
    requests; only the prose around them is classified.  A token is
    clause-initial when it is the first token or follows a token ending in a
    comma/semicolon ("read notes.txt, delete it").
    """
    out: list[tuple[str, bool]] = []
    previous_raw = ""
    for index, raw in enumerate(re.split(r"\s+", text)):
        token = raw.strip(".,;:!?\"'()[]{}").lower()
        if not token:
            continue
        clause_initial = index == 0 or previous_raw.rstrip("\"')]}").endswith((",", ";"))
        previous_raw = raw
        if "/" in token or "\\" in token or ":" in token or _FILENAME_TOKEN.search(token):
            continue
        out.append((token, clause_initial))
    return out


def _verb_forms(token: str) -> set[str]:
    """A token plus its simple inflections ("renamed" -> "rename")."""
    forms = {token}
    if token.endswith("ied") and len(token) > 4:
        forms.add(token[:-3] + "y")
    if token.endswith("ies") and len(token) > 4:
        forms.add(token[:-3] + "y")
    if token.endswith("ing") and len(token) > 5:
        base = token[:-3]
        forms.add(base)
        forms.add(base + "e")
        if len(base) >= 3 and base[-1] == base[-2]:
            forms.add(base[:-1])
    if token.endswith("ed") and len(token) > 4:
        forms.add(token[:-2])
        forms.add(token[:-1])
    if token.endswith("es") and len(token) > 4:
        forms.add(token[:-2])
    if token.endswith("s") and len(token) > 3:
        forms.add(token[:-1])
    return forms


def requested_effects(goal_description: str, vocabulary) -> list[str]:
    """The effects from ``vocabulary`` that a goal REQUESTS, in prose order.

    A verb is read as a request when it stands in imperative position:

    - the first prose word, or the first word of a clause in base form
      ("read notes.txt, delete it");
    - after a request trigger ("and", "please", "to", a modal, ...);
    - after a modal + "you" ("can you delete ...");
    - after a copula ("be deleted", "was moved") unless a read-intent word
      came earlier in the sentence ("what has been changed" is inspection).

    A verb anywhere else is a noun/modifier ("show the change log", "the
    report, updated last week") and is not a request.  Path/URL/filename
    tokens are never read as requests, and an explicitly read-shaped
    git-history goal ("show the last merge commit") is inspection.
    """
    text = goal_description.lower().strip()
    tokens = _prose_tokens(text)
    words = [token for token, _ in tokens]
    if (DeterministicPlanner._is_git_goal(text)
            and any(w in _READ_INTENT_VERBS for w in words)):
        return []
    found: list[str] = []
    for index, (word, clause_initial) in enumerate(tokens):
        form: str | None = None
        if index == 0 or (clause_initial and word in vocabulary):
            form = word if word in vocabulary else None
        if form is None and index > 0:
            previous = words[index - 1]
            before_previous = words[index - 2] if index >= 2 else ""
            if previous in _COPULA_TRIGGERS:
                if any(w in _READ_INTENT_VERBS for w in words[:index]):
                    continue  # descriptive passive, not a request
            elif previous == "you":
                if before_previous not in _MODALS_BEFORE_YOU:
                    continue
            elif previous not in _IMPERATIVE_TRIGGERS:
                continue
        if form is None:
            for candidate in _verb_forms(word):
                if candidate in vocabulary:
                    form = candidate
                    break
        if form is not None and form not in found:
            found.append(form)
    return found


def unsupported_intent(goal_description: str) -> str | None:
    """The unsupported effect a goal REQUESTS, or None.

    Documented residual: a mutation expressed only as a bare noun phrase
    ("source.txt -> target.txt", "old.txt, gone") is not classified and still
    reaches the read fallback.  Closing that needs semantic understanding,
    which is what the model-backed planner is for (issue #22 F02).
    """
    found = requested_effects(goal_description, _UNSUPPORTED_EFFECT_VERBS)
    return found[0] if found else None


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

        # F01: refuse an effect this planner cannot perform.  The fallback
        # below would otherwise turn "rename source.txt to target.txt" into a
        # read of source.txt and the goal would COMPLETE with the rename
        # never done.  An unsupported intent is refused, never substituted.
        unsupported = unsupported_intent(goal_description)
        if unsupported is not None:
            raise ValueError(
                f"goal not decomposable by DeterministicPlanner: {goal_description!r} "
                f"asks for the {unsupported!r} effect, which this planner has no "
                "template for (it can only inspect files, read git history, or "
                "fetch a URL); refusing instead of planning a different task "
                "(use a model-backed planner or register a capability that "
                "performs this effect)"
            )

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
                    verification=VerificationPolicy("http_status_ok", {"min": 200, "max": 299}),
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
            # An http/git goal whose capability is NOT registered must be
            # refused, not downgraded to a read of a token in the text (the
            # engine's missing_capability gate blocks such goals earlier; this
            # keeps a direct planner call honest too).
            if self._is_http_goal(text):
                raise ValueError(
                    f"goal not decomposable by DeterministicPlanner: {goal_description!r} "
                    "is an HTTP fetch goal but capability 'http.get' is not registered"
                )
            if self._is_git_goal(text):
                raise ValueError(
                    f"goal not decomposable by DeterministicPlanner: {goal_description!r} "
                    "is a git-history goal but capability 'git.log' is not registered"
                )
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
                # Fallback: attempt a direct read of a path mentioned in the goal (e.g. a file name).
                m = re.search(r"(\S+\.\w+)", goal_description)
                if not m:
                    raise ValueError(
                        f"goal not decomposable by DeterministicPlanner: {goal_description!r} "
                        "(extend planner templates or use a model-backed planner)"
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
                goal_description=goal_description,
            )
            self.last_transformation = transformation
            steps = transformation.transformed
        self.last_source = "deterministic"  # ADR-057 D3 source marker (reaffirmed)
        return steps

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
