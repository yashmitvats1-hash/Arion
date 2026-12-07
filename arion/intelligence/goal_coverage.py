"""Goal/plan coverage: does a proposed plan actually implement the goal?

Issue #22 F02.  A model-proposed plan used to be checked only for STRUCTURAL
validity (schema, capability/action exist, params match, resources present,
dependencies ordered).  Nothing asked whether the plan implements the goal,
so a model that answered "rename source.txt to target.txt" with
``filesystem.read(source.txt)`` produced a plan that validated, executed and
COMPLETED the goal with the rename never performed.

This module adds the missing goal-level semantic check as a set of
NECESSARY conditions, evaluated against the LIVE registry (never against
model-supplied text):

1. Mutation coverage - a goal that requests a mutation (rename, delete,
   write, ...) must be served by a plan with at least one step whose
   ActionSpec is mutating (``side_effects`` in ``mutating``/``irreversible``).
2. Dedicated-action coverage - an effect that no generic write can emulate
   (rename/move, delete, mkdir, chmod, chown, symlink) must be served by a
   step whose registered action/capability name belongs to that family.  A
   "rename" implemented as read+write is a copy; a "delete" implemented as an
   empty write is not a delete.
3. External-effect coverage - an effect that necessarily leaves the process
   (send, publish, pay, push, install, ...) must be served by a plan with at
   least one step that is not declared ``none``/``read_only``.

4. Named-resource coverage (FS-2) - when the goal text explicitly names a
   filesystem path or an http(s) URL and the plan declares steps of that
   resource kind, at least one step must act on each named resource.  A plan
   that reads ``other.txt`` is not an implementation of "read notes.txt".

What this does NOT decide (documented residual): sufficiency.  A plan that
acts on the named resource in the WRONG way, or that mutates for an
inspection-only goal, still passes - authorization, the mutation locks and
the durability machinery still govern what is actually executed.  These checks
stop a plan that performs no effect at all, or no effect on the goal's own
resource, from being reported as the goal's implementation.
"""

from __future__ import annotations

import re
from typing import Iterable

from arion.capabilities.registry import ActionSpec, CapabilityRegistry, is_mutating
from arion.intelligence.errors import PlanCapabilityValidationError
from arion.intelligence.planner import requested_effects
from arion.state.models import PlanStep

# Effects that request a change to a resource the registry models as a
# mutation.  A plan made only of read-only steps cannot implement them.
MUTATION_EFFECTS = frozenset({
    "rename", "move", "mv", "delete", "remove", "rm", "copy", "cp", "duplicate",
    "create", "write", "append", "edit", "modify", "replace", "overwrite",
    "truncate", "touch", "mkdir", "chmod", "chown", "symlink", "link",
    "insert", "update", "change",
})

# Effects no generic write can emulate: the plan must use a like-named
# registered action (or capability).  Stems are matched as substrings of the
# name tokens, so "mover"/"renamer"/"unlinker" are recognised.
DEDICATED_ACTION_FAMILIES: dict[str, frozenset[str]] = {
    "rename": frozenset({"rename", "move", "mv", "relocate"}),
    "move": frozenset({"move", "mv", "rename", "relocate"}),
    "delete": frozenset({"delete", "remove", "rm", "unlink", "purge", "destroy", "erase", "trash"}),
    "remove": frozenset({"remove", "delete", "rm", "unlink", "purge", "destroy", "erase", "trash"}),
    "mkdir": frozenset({"mkdir", "makedir", "createdir", "createdirectory"}),
    "chmod": frozenset({"chmod", "setmode", "permissions"}),
    "chown": frozenset({"chown", "setowner"}),
    "symlink": frozenset({"symlink", "link"}),
    "link": frozenset({"link", "symlink", "hardlink"}),
    "run": frozenset({"run", "exec", "execute", "invoke", "trigger", "call", "start", "launch", "spawn", "shell", "command", "cmd"}),
    "execute": frozenset({"execute", "exec", "run", "invoke", "trigger", "call", "start", "launch", "spawn", "shell", "command", "cmd"}),
    "exec": frozenset({"exec", "execute", "run", "invoke", "trigger", "call", "start", "launch", "spawn", "shell", "command", "cmd"}),
    "invoke": frozenset({"invoke", "call", "run", "exec", "execute", "trigger", "start", "launch", "spawn"}),
    "trigger": frozenset({"trigger", "invoke", "call", "run", "exec", "execute", "start", "launch", "spawn", "fire"}),
}

# Effects that necessarily leave the process: a plan whose steps are all
# declared ``none``/``read_only`` cannot implement them.
EXTERNAL_EFFECTS = frozenset({
    "send", "email", "post", "put", "patch", "upload", "publish", "deploy",
    "install", "purchase", "pay", "transfer", "schedule", "cancel", "approve",
    "reject", "merge", "push", "rebase", "checkout", "revert", "restore",
    "import", "export", "sync", "migrate",
})

_COVERED_EFFECTS = MUTATION_EFFECTS | EXTERNAL_EFFECTS | frozenset(DEDICATED_ACTION_FAMILIES)

_NAME_SPLIT = re.compile(r"[^a-z0-9]+")


def _name_tokens(*names: str) -> list[str]:
    tokens: list[str] = []
    for name in names:
        for token in _NAME_SPLIT.split((name or "").lower()):
            if token:
                tokens.append(token)
    return tokens


def _family_match(capability: str, spec: ActionSpec, stems: Iterable[str]) -> bool:
    """True when the registered capability/action name carries a family stem."""
    tokens = _name_tokens(capability, spec.name)
    return any(stem in token for token in tokens for stem in stems)


def check_goal_coverage(
    goal_description: str,
    steps: list[PlanStep],
    registry: CapabilityRegistry,
) -> None:
    """Raise PlanCapabilityValidationError when ``steps`` cannot implement the goal.

    ``steps`` must already have passed PlanValidator (every step resolves to a
    live ActionSpec).  A goal with no covered effect request and no explicitly
    named resource is always accepted - this module only refuses plans that
    perform no effect for a goal that asks for one, or that never act on a
    resource the goal names.
    """
    effects = requested_effects(goal_description, _COVERED_EFFECTS)
    if effects:
        resolved: list[tuple[str, ActionSpec]] = []
        for step in steps:
            spec = registry.action_spec(step.capability, step.action)
            if spec is not None:
                resolved.append((step.capability, spec))
        if not resolved:
            raise PlanCapabilityValidationError(
                f"goal {goal_description!r} requests {sorted(set(effects))} but the plan "
                "resolves to no registered action"
            )
        specs = [spec for _, spec in resolved]
        summary = ", ".join(f"{cap}.{spec.name}({spec.side_effects})" for cap, spec in resolved)

        mutations = [e for e in effects if e in MUTATION_EFFECTS]
        if mutations and not any(is_mutating(spec) for spec in specs):
            raise PlanCapabilityValidationError(
                f"goal {goal_description!r} requests the {mutations[0]!r} effect but no step "
                f"performs a mutating action (plan: {summary}); a plan that only reads cannot "
                "implement the goal"
            )

        for effect in effects:
            stems = DEDICATED_ACTION_FAMILIES.get(effect)
            if stems is None:
                continue
            if not any(_family_match(cap, spec, stems) for cap, spec in resolved):
                raise PlanCapabilityValidationError(
                    f"goal {goal_description!r} requests the {effect!r} effect but no step uses a "
                    f"registered action that can perform it (expected an action named like "
                    f"{sorted(stems)}; plan: {summary})"
                )

        externals = [e for e in effects if e in EXTERNAL_EFFECTS]
        if externals and not any(spec.side_effects not in ("none", "read_only") for spec in specs):
            raise PlanCapabilityValidationError(
                f"goal {goal_description!r} requests the {externals[0]!r} effect but every step is "
                f"declared read-only (plan: {summary}); a plan with no external effect cannot "
                "implement the goal"
            )

    # FS-2: the plan must act on the resources the goal itself names.  A plan
    # that only touches other resources is not the goal's implementation, even
    # when every effect the goal requests is performed somewhere.  Evaluated
    # after the effect checks so the most fundamental refusal wins.
    check_named_resource_coverage(goal_description, steps, registry)


# ---------------------------------------------------------------------------
# Named-resource coverage (FS-2)
# ---------------------------------------------------------------------------
#
# "Reading other.txt is not an implementation of `read notes.txt`."  The
# check is deliberately CONSERVATIVE about what counts as a named resource
# (an over-eager rule would refuse honest plans) and only fires when the plan
# is known to act on that kind of resource, so it never decides on evidence it
# does not have:
#
# * A named filesystem path is a whitespace token that either carries a known
#   file extension, is explicitly rooted ("/x", "./x", "../x", "~/x"), or is a
#   directory token ("docs/").  Globs, bare words and ambiguous slash tokens
#   ("and/or", "day/month", "12/25/2026") are NOT names.
# * A token under a negation ("without .env", "do not read secrets.txt") is
#   not a resource the plan must act on.
# * A plan whose actions declare no resource of that kind at all is not
#   judged: the registry does not say what those actions touch.
# * A listing action on a directory that CONTAINS a named path counts as
#   acting on it ("list archive/" answers "is notes.txt in the archive?").

_URL_TOKEN = re.compile(r"\bhttps?://[^\s\"'<>)]+", re.IGNORECASE)

_FILE_EXTENSIONS = frozenset({
    "txt", "md", "markdown", "rst", "json", "jsonl", "yaml", "yml", "toml",
    "ini", "cfg", "conf", "csv", "tsv", "log", "py", "pyi", "js", "mjs",
    "cjs", "ts", "tsx", "jsx", "html", "htm", "css", "scss", "xml", "sql",
    "sh", "bash", "zsh", "ps1", "rb", "go", "rs", "java", "kt", "c", "h",
    "cc", "cpp", "hpp", "cs", "php", "pl", "lua", "r", "tex", "env", "lock",
    "pdf", "png", "jpg", "jpeg", "gif", "svg", "webp", "zip", "tar", "gz",
    "tgz", "bz2", "xz", "whl", "jar", "wasm", "proto", "graphql", "tf",
})

_TOKEN_TRIM = "\"'`()[]{}<>,;:!?"

# Words that make a following resource name something the plan must NOT touch.
_NEGATION_CUES = (
    "not", "n't", "without", "except", "excluding", "exclude", "ignore",
    "ignoring", "skip", "skipping", "avoid", "avoiding", "never", "no",
)
_NEGATION_WINDOW = 40

# Params that hold a secondary path (rename/copy destinations, ...) on actions
# whose registry declaration only names the primary resource.
_PATH_PARAM_NAMES = frozenset({
    "path", "paths", "source", "src", "from", "from_path", "old_path",
    "destination", "dest", "dst", "to", "to_path", "new_path", "target",
    "target_path", "output", "output_path", "filename", "file", "dir",
    "directory", "folder", "root", "cwd", "workdir", "repo", "repository",
    "link", "symlink", "pattern",
})

# Actions that observe a directory and therefore also its contents.
_LISTING_TOKENS = frozenset({
    "list", "ls", "tree", "readdir", "dir", "directory", "scan", "glob",
    "find",
})


def _looks_like_named_path(token: str) -> bool:
    if not token or any(ch in token for ch in "*?[]") or ":" in token:
        return False
    if token.startswith(("http://", "https://", "//")):
        return False
    segments = token.split("/")
    trailing_slash = token.endswith("/")
    if any(seg == "" for seg in segments[1:-1]):
        return False
    last = segments[-1] if not trailing_slash else ""
    stem, dot, ext = last.rpartition(".")
    if dot and stem and ext.lower() in _FILE_EXTENSIONS:
        return True
    if token.startswith(("/", "./", "../", "~/")) and (last or trailing_slash):
        return True
    if trailing_slash and re.fullmatch(r"[A-Za-z]{3,}", segments[0]) \
            and segments[0].lower() not in ("and", "the", "for", "not", "with"):
        return True
    return False


def _is_negated(text: str, start: int) -> bool:
    """True when a negation cue governs the resource name at ``start``.

    The cue must sit in the same clause: the window is cut at sentence and
    clause boundaries, so "do not read secrets.txt but read notes.txt"
    negates only the first name.  Erring towards NOT negated is the safe
    direction - it makes the coverage requirement stricter, never looser.
    """
    window = text[max(0, start - _NEGATION_WINDOW):start].lower()
    for boundary in (". ", "; ", "! ", "? ", "\n", ", ", " but ", " then ",
                     " however ", " instead ", " although ", " though "):
        window = window.rsplit(boundary, 1)[-1]
    for cue in _NEGATION_CUES:
        if cue == "n't":
            if "n't" in window:  # "don't", "can't", "isn't": the n is a letter
                return True
        elif re.search(rf"(?<![a-z]){re.escape(cue)}(?![a-z])", window):
            return True
    return False


def goal_named_resources(goal_description: str | None) -> tuple[list[str], list[str]]:
    """The (filesystem paths, http(s) URLs) the goal text explicitly names."""
    text = goal_description or ""
    urls: list[str] = []
    for match in _URL_TOKEN.finditer(text):
        url = match.group(0).rstrip(".,;:!?")
        if url not in urls:
            urls.append(url)
    text = _URL_TOKEN.sub(" ", text)
    paths: list[str] = []
    for match in re.finditer(r"\S+", text):
        token = match.group(0).strip(_TOKEN_TRIM).rstrip(".")
        if not _looks_like_named_path(token):
            continue
        if _is_negated(text, match.start()):
            continue
        if token not in paths:
            paths.append(token)
    return paths, urls


def _norm_path(value: str) -> str:
    v = (value or "").strip().strip("\"'")
    while v.startswith("./"):
        v = v[2:]
    v = re.sub(r"/{2,}", "/", v)
    if len(v) > 1:
        v = v.rstrip("/")
    return v


def _path_covers(step_value: str, named: str, *, listing: bool) -> bool:
    """True when a step on ``step_value`` acts on the goal-named ``named``."""
    v, n = _norm_path(step_value), _norm_path(named)
    if not v or not n:
        return False
    if v == n or v.startswith(n + "/"):
        return True
    if listing and (v == "." or v == "/" or n.startswith(v + "/")):
        return True
    return False


def _is_listing(step: PlanStep) -> bool:
    tokens = set(_name_tokens(step.capability, step.action))
    return bool(tokens & _LISTING_TOKENS)


def _step_path_values(step: PlanStep, spec: ActionSpec) -> list[str]:
    values: list[str] = []
    for role in spec.resources:
        if role.kind == "filesystem:path":
            value = step.params.get(role.role)
            if isinstance(value, str) and value.strip():
                values.append(value)
    for name, value in (step.params or {}).items():
        if name in _PATH_PARAM_NAMES and isinstance(value, str) and value.strip():
            values.append(value)
    return values


def _same_url(a: str, b: str) -> bool:
    from urllib.parse import urlsplit

    def norm(url: str) -> tuple:
        parts = urlsplit(url.strip())
        scheme = parts.scheme.lower()
        host = (parts.hostname or "").lower()
        port = parts.port
        if port is None or (scheme, port) in (("http", 80), ("https", 443)):
            port = None
        path = parts.path or "/"
        if len(path) > 1:
            path = path.rstrip("/")
        return scheme, host, port, path, parts.query

    return norm(a) == norm(b)


def check_named_resource_coverage(
    goal_description: str,
    steps: list[PlanStep],
    registry: CapabilityRegistry,
) -> None:
    """Raise PlanCapabilityValidationError when the plan never acts on a
    resource the goal explicitly names (FS-2).

    Only decidable plans are judged: a plan is left alone when no step
    declares a resource of the named kind, or when some step's action declares
    no resource of that kind at all, because the registry does not say what
    those actions touch.
    """
    named_paths, named_urls = goal_named_resources(goal_description)
    if not named_paths and not named_urls:
        return
    resolved = [(step, registry.action_spec(step.capability, step.action)) for step in steps]
    resolved = [(step, spec) for step, spec in resolved if spec is not None]

    if named_paths:
        declared = [(step, _step_path_values(step, spec)) for step, spec in resolved
                    if any(role.kind == "filesystem:path" for role in spec.resources)]
        # A step whose action declares no filesystem resource may touch
        # anything: its names are not decidable from the registry, so they are
        # not held against the plan.
        undeclared = any(not any(role.kind == "filesystem:path" for role in spec.resources)
                         for _, spec in resolved)
        if any(values for _, values in declared) and not undeclared:
            plan_paths = sorted({_norm_path(v) for _, values in declared for v in values})
            for named in named_paths:
                if not any(_path_covers(v, named, listing=_is_listing(step))
                           for step, values in declared for v in values):
                    raise PlanCapabilityValidationError(
                        f"goal {goal_description!r} names {named!r} but no step acts on it "
                        f"(plan resources: {plan_paths}); a plan for other resources does not "
                        "implement the goal"
                    )

    if named_urls:
        plan_urls = [step.params.get(role.role) for step, spec in resolved
                     for role in spec.resources if role.kind == "url"
                     and isinstance(step.params.get(role.role), str)
                     and step.params.get(role.role).strip()]
        undeclared = any(not any(role.kind == "url" for role in spec.resources)
                         for _, spec in resolved)
        if plan_urls and not undeclared:
            for named in named_urls:
                if not any(_same_url(v, named) for v in plan_urls):
                    raise PlanCapabilityValidationError(
                        f"goal {goal_description!r} names {named!r} but no step acts on it "
                        f"(plan resources: {plan_urls}); a plan for other resources does not "
                        "implement the goal"
                    )
