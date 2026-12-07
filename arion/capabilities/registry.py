"""Capability layer: capabilities, permissions and the registry.

A capability is a capability only if it is safe to call from the agent loop.
Every capability:

- declares the permission scope(s) it needs (e.g. "filesystem:read");
- is self-describing (name, description, actions) for discovery;
- returns structured observations;
- raises CapabilityError on failure.

No capability may perform privileged action implicitly - permission checking
lives in the orchestration layer (ADR-006).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


class CapabilityError(Exception):
    """Raised when a capability fails to execute its action."""


class CapabilityDeclarationError(ValueError):
    """Raised when a capability violates the declaration contract (ADR-062 D1).

    The REGISTRATION-TIME analogue of ``ResourceDeclarationError`` (ADR-061 D2):
    a capability whose contract the boundary cannot READ is refused at
    ``register()``, never discovered later as an ``AttributeError`` deep inside
    planning, authorization or the CLI.

    ``ValueError`` subclass, matching ``ResourceDeclarationError``: both are
    "the declaration is malformed" faults raised at construction, and both are
    caller bugs rather than runtime capability failures (``CapabilityError``).
    """


RISK_LEVELS: frozenset[str] = frozenset({"none", "low", "medium", "high"})
SIDE_EFFECTS: frozenset[str] = frozenset({"none", "read_only", "mutating", "irreversible"})


class ActionDeclarationError(CapabilityDeclarationError):
    """Raised when an ActionSpec carries a value outside the closed taxonomy."""


def validate_action_declaration(spec: Any, *, capability: str | None = None) -> None:
    """Fail closed on an ActionSpec whose declared vocabulary is unknown."""
    if not isinstance(spec, ActionSpec):
        return
    where = f"action {spec.name!r}"
    if capability is not None:
        where = f"capability {capability!r} {where}"
    if spec.risk not in RISK_LEVELS:
        raise ActionDeclarationError(
            f"{where} declares risk={spec.risk!r}, which is outside the closed "
            f"risk taxonomy {sorted(RISK_LEVELS)} (fail closed)"
        )
    if spec.side_effects not in SIDE_EFFECTS:
        raise ActionDeclarationError(
            f"{where} declares side_effects={spec.side_effects!r}, which is outside "
            f"the closed side-effect taxonomy {sorted(SIDE_EFFECTS)} (fail closed)"
        )
    if not isinstance(spec.reversible, bool):
        raise ActionDeclarationError(f"{where} declares non-bool reversible={spec.reversible!r}")
    if not isinstance(spec.idempotent, bool):
        raise ActionDeclarationError(f"{where} declares non-bool idempotent={spec.idempotent!r}")
    if not isinstance(spec.retry_safe, bool):
        raise ActionDeclarationError(f"{where} declares non-bool retry_safe={spec.retry_safe!r}")


@dataclass(frozen=True)
class ResourceRole:
    """One named resource slot of an action (ADR-061 D1).

    `role` is BOTH the human-facing role name shown on the approval surface
    ("source", "dest") AND the params key holding the value: an action may not
    call a slot one thing and read another, because a second naming axis would
    be a second source of truth (ADR-061 D1).
    """

    role: str
    kind: str

    @property
    def param(self) -> str:
        """The params key holding this role's resource identifier."""
        return self.role

    def to_dict(self) -> dict[str, Any]:
        return {"role": self.role, "kind": self.kind}


class ResourceDeclarationError(ValueError):
    """Raised when an ActionSpec declares an ambiguous resource declaration.

    Fail closed at construction (ADR-061 D2): an ambiguous declaration is
    never silently resolved by a precedence rule.
    """


@dataclass
class ActionSpec:
    """Declarative metadata for one capability action (ADR-009).

    - required_scope: the permission scope the orchestrator authorizes against
      (source of truth - the engine never trusts a plan's claimed scope).
    - risk: none | low | medium | high - feeds the policy decision.
    - side_effects: none | read_only | mutating | irreversible - what the
      action does to the world.
    - reversible / idempotent / retry_safe: execution-semantics metadata
      (ADR-010). retry_safe=False means a failure must NOT be automatically
      retried (the operation may have partially applied).
    - resource_kind / resource_param: if the action targets a resource, the
      kind ("filesystem:path", future "url", "queue:name", ...) and the params
      key that holds the resource identifier. The policy requires an explicit
      boundary per resource kind (fail closed, ADR-009).
    - resources: ADR-061 D1 - the ORDERED resource-role declaration for actions
      targeting more than one resource. This is the single authoritative
      declaration; the role-preserving and canonical views are DERIVED from it
      (neither derived view is independently authoritative).

      `resource_kind`/`resource_param` remain supported as compatibility sugar
      for the one-resource case and are normalized into a one-element
      `resources` list at construction, so exactly ONE representation exists at
      runtime (ADR-061 D9, invariant 21). Declaring BOTH spellings is a
      construction-time error, never a precedence rule: a spec whose declared
      lock target could differ from its declared approval target is the exact
      divergence D1 exists to foreclose.

      Reading `spec.resources` is always correct; `resource_kind`/
      `resource_param` continue to reflect the PRIMARY (first-declared) role so
      every existing single-resource reader keeps working unchanged.
    - param_schema: declared parameter contract {"name": {"type": "...",
      "required": bool}} used by the PlanValidator to reject missing, wrong-typed
      or arbitrary injected parameters from model-produced plans (ADR-011).
    - default_verification: suggested verification spec shown to planners in
      capability discovery ({"policy": ..., "args": {...}}).
    - security_relevant_params: param NAMES (besides resource_param) whose
      VALUES must be part of the canonical authorization fingerprint (ADR-018,
      Phase D). The resource parameter is always fingerprinted via `resource`.
      Operational parameters (limits, formatting, ...) are NOT fingerprinted
      unless declared here.
    """

    name: str
    description: str
    required_scope: str
    params: dict[str, Any] = field(default_factory=dict)
    risk: str = "low"
    side_effects: str = "read_only"
    reversible: bool = True
    idempotent: bool = True
    retry_safe: bool = True
    resource_kind: str | None = None
    resource_param: str | None = None
    param_schema: dict[str, dict[str, Any]] | None = None
    default_verification: dict[str, Any] | None = None
    security_relevant_params: list[str] = field(default_factory=list)
    resources: list[ResourceRole] = field(default_factory=list)

    @property
    def explicitly_replay_safe(self) -> bool:
        return is_explicitly_replay_safe(self)

    def __post_init__(self) -> None:
        """Normalize the two spellings into exactly one representation.

        ADR-061 D1/D9 (invariants 1, 21). Fail closed on ambiguity (D2).
        """
        singular = self.resource_kind is not None or self.resource_param is not None

        if singular and self.resources:
            raise ResourceDeclarationError(
                f"action {self.name!r} declares BOTH resource_kind/resource_param "
                f"and resources; the two spellings are mutually exclusive "
                f"(ADR-061 D9). Declare only 'resources'."
            )

        if singular:
            # Compatibility sugar -> one-element declaration. Both halves are
            # required: a half-declared resource is ambiguous, not a default.
            if self.resource_kind is None or self.resource_param is None:
                raise ResourceDeclarationError(
                    f"action {self.name!r} declares an incomplete resource: "
                    f"resource_kind={self.resource_kind!r}, "
                    f"resource_param={self.resource_param!r}; both are required."
                )
            self.resources = [
                ResourceRole(role=self.resource_param, kind=self.resource_kind)
            ]

        if not self.resources:
            return

        self._validate_resources()

        # Mirror the PRIMARY role into the singular fields so every existing
        # single-resource reader keeps working unchanged (invariant 16).
        primary = self.resources[0]
        self.resource_kind = primary.kind
        self.resource_param = primary.param

    def _validate_resources(self) -> None:
        """Reject ambiguous role declarations at construction (ADR-061 D2)."""
        seen: set[str] = set()
        for r in self.resources:
            if not isinstance(r, ResourceRole):
                raise ResourceDeclarationError(
                    f"action {self.name!r}: resources entries must be "
                    f"ResourceRole, got {type(r).__name__}"
                )
            if not r.role or not r.kind:
                raise ResourceDeclarationError(
                    f"action {self.name!r}: resource role and kind must both "
                    f"be non-empty (got role={r.role!r}, kind={r.kind!r})"
                )
            if r.role in seen:
                raise ResourceDeclarationError(
                    f"action {self.name!r}: duplicate resource role {r.role!r}"
                )
            seen.add(r.role)
            # A role naming a param the action does not declare is ambiguous:
            # it can never be resolved to a value at runtime.
            if self.param_schema is not None and r.role not in self.param_schema:
                raise ResourceDeclarationError(
                    f"action {self.name!r}: resource role {r.role!r} names a "
                    f"param absent from param_schema "
                    f"({sorted(self.param_schema)})"
                )

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "required_scope": self.required_scope,
            "params": self.params,
            "risk": self.risk,
            "side_effects": self.side_effects,
            "reversible": self.reversible,
            "idempotent": self.idempotent,
            "retry_safe": self.retry_safe,
            # Round 6 (Issue #79 P0): the resolved values above may come from
            # a fail-closed default; this names what the author declared.
            "declared_fields": sorted(getattr(self, "_declared_fields", ()) or ()),
            "resource_kind": self.resource_kind,
            "resource_param": self.resource_param,
            "param_schema": self.param_schema,
            "default_verification": self.default_verification,
            "security_relevant_params": list(self.security_relevant_params),
            # Additive (ADR-061 D9): existing readers ignore the new key, and
            # the singular keys above still carry the primary role.
            "resources": [r.to_dict() for r in self.resources],
        }


_ACTION_SPEC_POS_FIELDS = (
    "name",
    "description",
    "required_scope",
    "params",
    "risk",
    "side_effects",
    "reversible",
    "idempotent",
    "retry_safe",
)
_orig_actionspec_init = ActionSpec.__init__


def _actionspec_init(self: ActionSpec, *args: Any, **kwargs: Any) -> None:
    declared = set(kwargs.keys()) | set(_ACTION_SPEC_POS_FIELDS[:len(args)])
    self._declared_fields = frozenset(declared)
    _orig_actionspec_init(self, *args, **kwargs)
    # Fail-closed defaults for mutating/irreversible/unknown side effects when
    # the caller omitted retry_safe / idempotent (never default mutations to
    # retry_safe=True).
    if self.side_effects not in ("none", "read_only"):
        if "retry_safe" not in declared:
            self.retry_safe = False
        if "idempotent" not in declared:
            self.idempotent = False
        if "reversible" not in declared:
            self.reversible = False


ActionSpec.__init__ = _actionspec_init  # type: ignore[method-assign]


def is_declared_retry_safe(spec: Any) -> bool:
    """Whether an author EXPLICITLY authorised automatic repetition of an effect.

    Issue #79 P0 / Fresh-11: a mutation must be repeated automatically only
    when the author declared BOTH ``retry_safe=True`` AND ``idempotent=True``.
    A resolved value is not a declaration: ``retry_safe`` can hold a
    fail-closed default, and an action can declare itself retry-safe while
    leaving idempotence unknown.  Omitted idempotence means "unknown", so the
    mutation is journaled before dispatch, never repeated mid-run, and fenced
    as in-doubt when it fails.

    This is a REPETITION permission only.  It is never proof that a prior
    attempt completed - that is ``arion.state.effects`` (a verified-effect
    receipt), and the two must not be conflated.
    """
    if spec is None:
        return False
    if getattr(spec, "retry_safe", None) is not True:
        return False
    if getattr(spec, "idempotent", None) is not True:
        return False
    declared = getattr(spec, "_declared_fields", None)
    if declared is not None:
        declared_set = set(declared)
        return {"retry_safe", "idempotent"} <= declared_set
    # Duck-typed doubles without declaration provenance: an explicit True on
    # both attributes is the only declaration they can express.
    return True


def is_explicitly_replay_safe(spec: Any) -> bool:
    """True ONLY when the action explicitly declares retry_safe=True,
    idempotent=True, and side_effects in {"none", "read_only"}.

    Undeclared retry/idempotency semantics are treated as unknown and fenced
    on crash recovery rather than silently replayed (R3-G06 / R22-C08).
    """
    if spec is None:
        return False
    side_effects = getattr(spec, "side_effects", None)
    if side_effects not in ("none", "read_only"):
        return False
    if getattr(spec, "retry_safe", False) is not True:
        return False
    if getattr(spec, "idempotent", False) is not True:
        return False
    if isinstance(spec, ActionSpec):
        declared = getattr(spec, "_declared_fields", frozenset())
        if not ({"retry_safe", "idempotent", "side_effects"} <= declared):
            return False
    return True


class Capability(Protocol):
    """Contract every capability implements."""

    name: str
    description: str
    actions: list[ActionSpec]

    def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
        """Execute an action with the given params, returning a structured observation."""
        ...


def validate_capability_declaration(capability: Any) -> None:
    """Fail closed on a capability the boundary could not govern (ADR-062 D1).

    ``CapabilityRegistry.register`` is the single point where a capability joins
    the authority boundary, so it is the single point where the declaration
    contract can be enforced BEFORE anything downstream has to read it. Three
    consumers read ``capability.actions`` expecting ``ActionSpec`` objects:

      ``CapabilityRegistry.action_spec``    -> ``a.name``      (authorization,
                                              plan validation, audit projection)
      ``CapabilityRegistry.capabilities_summary`` -> ``a.to_dict()`` (the model
                                              planning catalog, the CLI surface)
      ``resolve_verification_policy``       -> ``spec.*``      (ADR-060 D4/D5)

    A capability that declares its actions as raw mappings satisfies the
    ``Capability`` protocol structurally at type-check time and then raises
    ``AttributeError`` in all three readers at runtime. Because ``build_engine``
    registers every capability unconditionally, ONE such capability takes the
    whole catalog down with it - the model planner cannot plan ANY goal and
    ``arion capabilities`` cannot list ANY capability (ADR-062 context).

    An ``ActionSpec`` also carries guarantees a raw mapping silently forfeits:
    ADR-061 D2 resource-role validation in ``__post_init__`` (which is what
    normalizes the singular/plural spellings into one representation), and the
    ADR-060 D4/D5 verification-authority metadata. Accepting a mapping would
    therefore admit a capability that is simultaneously unauthorizable and
    unverifiable.

    Every check here is a construction-time refusal, never a runtime default
    (ADR-061 D2 discipline: ambiguity is never silently resolved).
    """
    if capability is None:
        raise CapabilityDeclarationError("cannot register None as a capability")

    label = type(capability).__name__

    name = getattr(capability, "name", None)
    if not isinstance(name, str) or not name.strip():
        raise CapabilityDeclarationError(
            f"capability {label} must declare a non-empty string 'name' "
            f"(got {name!r})"
        )

    description = getattr(capability, "description", None)
    if not isinstance(description, str) or not description.strip():
        raise CapabilityDeclarationError(
            f"capability {name!r} must declare a non-empty string "
            f"'description' - it is surfaced to planners in capability "
            f"discovery (got {description!r})"
        )

    if not callable(getattr(capability, "execute", None)):
        raise CapabilityDeclarationError(
            f"capability {name!r} must implement execute(action, params): a "
            f"capability that cannot be executed can never be governed"
        )

    actions = getattr(capability, "actions", None)
    if not isinstance(actions, (list, tuple)):
        raise CapabilityDeclarationError(
            f"capability {name!r} must declare 'actions' as a list of "
            f"ActionSpec (got {type(actions).__name__})"
        )
    if not actions:
        raise CapabilityDeclarationError(
            f"capability {name!r} declares an empty 'actions' list: no step "
            f"could ever target it, so it is discoverable noise rather than a "
            f"capability"
        )

    seen: set[str] = set()
    for index, action in enumerate(actions):
        if not isinstance(action, ActionSpec):
            raise CapabilityDeclarationError(
                f"capability {name!r} action #{index} must be an ActionSpec, "
                f"got {type(action).__name__}. A raw mapping forfeits ADR-061 "
                f"D2 resource-role validation and ADR-060 D4/D5 verification "
                f"authority, and makes the registry unreadable to "
                f"authorization, planning and the CLI (ADR-062 D1)."
            )
        if not isinstance(action.name, str) or not action.name.strip():
            raise CapabilityDeclarationError(
                f"capability {name!r} action #{index} must declare a "
                f"non-empty string 'name' (got {action.name!r})"
            )
        if action.name in seen:
            raise CapabilityDeclarationError(
                f"capability {name!r} declares action {action.name!r} twice: "
                f"action_spec() could only ever resolve the first, so the "
                f"second would be silently unauthorizable"
            )
        seen.add(action.name)
        if not isinstance(action.required_scope, str) or not action.required_scope.strip():
            raise CapabilityDeclarationError(
                f"capability {name!r} action {action.name!r} must declare a "
                f"non-empty 'required_scope': the scope is the authorization "
                f"source of truth and an action without one cannot be decided "
                f"(fail closed)"
            )
        validate_action_declaration(action, capability=name)


class CapabilityRegistry:
    """Discovers capabilities by name and provides introspection for planning."""

    def __init__(self) -> None:
        self._caps: dict[str, Capability] = {}

    def register(self, capability: Capability) -> None:
        """Add a capability to the boundary, refusing an ungovernable one.

        ADR-062 D1: validated BEFORE insertion, so a refused capability never
        becomes visible to ``get``/``has``/``list``/``action_spec``/
        ``capabilities_summary`` - the registry is never left half-populated by
        a failed registration.
        """
        validate_capability_declaration(capability)
        self._caps[capability.name] = capability

    def get(self, name: str) -> Capability | None:
        return self._caps.get(name)

    def has(self, name: str) -> bool:
        return name in self._caps

    def list(self) -> list[str]:
        return sorted(self._caps)

    def action_spec(self, capability: str, action: str) -> ActionSpec | None:
        cap = self._caps.get(capability)
        if cap is None:
            return None
        for a in cap.actions:
            if a.name == action:
                return a
        return None

    def capabilities_summary(self) -> list[dict[str, Any]]:
        return [
            {
                "name": cap.name,
                "description": cap.description,
                "actions": [a.to_dict() for a in cap.actions],
            }
            for cap in sorted(self._caps.values(), key=lambda c: c.name)
        ]


# ---------------------------------------------------------------------------
# Verification policy resolution (ADR-060 / M7-A, D4+D5)
# ---------------------------------------------------------------------------

# Verification policies this engine build knows how to evaluate. A policy name
# outside this set is "unknown": `_verify` fails closed on it at execution
# time, and D5 refuses a MUTATING step carrying one before it ever runs.
KNOWN_VERIFICATION_POLICIES: frozenset[str] = frozenset({
    "non_empty",
    "schema_keys",
    "write_verified",
    "append_verified",
    "http_status_ok",
})

# Semantic verification policies verify the intended effect/status rather than
# merely shape/non-emptiness. Registry defaults in this set outrank plan-level
# requests even on read-only actions (e.g. HTTP 500 must fail http_status_ok).
SEMANTIC_VERIFICATION_POLICIES: frozenset[str] = frozenset({
    "write_verified",
    "append_verified",
    "http_status_ok",
})

# The historical rehydration default (`PlanStep.from_dict`). Retained for
# READ-ONLY steps only: ADR-060 §3 established that no Arion-written plan
# actually omits verification, so this is defensive rather than load-bearing.
HISTORICAL_DEFAULT_POLICY = "non_empty"


def is_mutating(spec: ActionSpec) -> bool:
    """Whether an action changes the world (ADR-006 side-effect taxonomy)."""
    if spec.side_effects not in SIDE_EFFECTS:
        return True
    return spec.side_effects in ("mutating", "irreversible")


class VerificationResolutionError(CapabilityError):
    """A mutating action has no usable verification policy (fail closed)."""


def _valid_schema_keys_args(args: dict[str, Any]) -> bool:
    keys = args.get("keys")
    return (
        isinstance(keys, list)
        and len(keys) > 0
        and all(isinstance(k, str) and bool(k.strip()) and k == k.strip() for k in keys)
    )


def resolve_verification_policy(
    spec: ActionSpec,
    requested: "VerificationSpec | None",
) -> tuple[str, dict[str, Any], str]:
    """Decide the AUTHORITATIVE verification policy for one step.

    Returns `(policy, args, authority)` where `authority` is one of
    "explicit" | "registry" | "historical_default".

    ADR-060 D4: for a MUTATING action the registry's `default_verification`
    outranks whatever the plan proposed - a model does not control, and must
    not be responsible for, a reliability invariant of a mutation. This
    mirrors the existing `scope` precedent ("registry authority, not the
    model").

    ADR-060 D5: four cases, deliberately NOT collapsed --

      explicit known policy   -> honoured (both mutating and read-only)
      registry default        -> applied
      missing verification    -> mutating: FAIL CLOSED; read-only: historical
      unknown policy          -> mutating: FAIL CLOSED; read-only: left alone
                                 so `_verify`'s existing else-branch fails it

    A mutating action with NEITHER a registry default NOR an explicit known
    policy is refused with a precise diagnostic rather than silently executed
    under shape-only verification. Honouring an explicit known policy is what
    keeps a custom mutating capability that declares no default from becoming
    permanently unexecutable.
    """
    default = spec.default_verification or None
    default_policy = None
    default_args: dict[str, Any] = {}
    if isinstance(default, dict):
        candidate = default.get("policy")
        if isinstance(candidate, str) and candidate:
            default_policy = candidate
            default_args = dict(default.get("args") or {})

    req_policy = getattr(requested, "policy", None) if requested is not None else None
    req_args = dict(getattr(requested, "args", {}) or {}) if requested is not None else {}
    req_missing = not isinstance(req_policy, str) or not req_policy

    if default_policy in SEMANTIC_VERIFICATION_POLICIES:
        return default_policy, default_args, "registry"

    if not is_mutating(spec):
        # Read-only: the historical model is untouched. An unknown policy is
        # left in place so `_verify` fails it closed at execution time.
        if req_missing:
            if default_policy is not None:
                return default_policy, default_args, "registry"
            return HISTORICAL_DEFAULT_POLICY, {}, "historical_default"
        return req_policy, req_args, "explicit"

    # Mutating from here on (ADR-060 D4/D5).
    if default_policy is not None:
        return default_policy, default_args, "registry"
    if not req_missing and req_policy in KNOWN_VERIFICATION_POLICIES:
        if req_policy == "schema_keys" and not _valid_schema_keys_args(req_args):
            raise VerificationResolutionError(
                f"mutating action {spec.name!r} requests 'schema_keys' without "
                f"non-empty string keys (fail closed)"
            )
        return req_policy, req_args, "explicit"

    reason = (
        "carries no verification policy"
        if req_missing
        else f"requests unknown verification policy {req_policy!r}"
    )
    raise VerificationResolutionError(
        f"mutating action {spec.name!r} {reason} and its ActionSpec declares no "
        f"default_verification; refusing to execute a mutation under "
        f"shape-only verification (ADR-060 D5, fail closed)"
    )
