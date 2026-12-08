"""Agent 6 — Issue #92 Tasks 4 & 5: resource-role propagation probe.

Traces ONE declared multi-role ActionSpec through every consumer:

    ActionSpec.resources
      -> resolve_resources            (role view + canonical view)
      -> PlanValidator                (plan admission)
      -> ResourcePolicy.decide        (authorization)
      -> engine._authz_fingerprint    (approval binding)
      -> engine._lock_canonical       (mutation-lock identity)

Each mutation is classified as an ESCAPE if it changes a security-relevant
outcome (admits a step that should be refused, or produces a fingerprint /
lock identity that fails to distinguish a different real-world target).

Read-only. Disposable fixtures only.

Usage: role_matrix.py [--json] [--tree PATH]
"""

from __future__ import annotations

import argparse
import json
import tempfile
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace

OFFLINE = SimpleNamespace(enabled=False, fallback_enabled=False, reflection_enabled=False)

CAP_NAME = "demo.copy"

SAFE_A = "safe.txt"
SAFE_B = "benign.txt"
CRIT = "critical_config.txt"
ESCAPE = "../escape.txt"
ABS_ESCAPE = "/etc/shadow"


# --------------------------------------------------------------- capability

def make_cap(role_spec):
    """Build a capability whose single action declares `role_spec`.

    role_spec: list of (role_name, kind, unused_param_note) - role IS the param key
    """
    from arion.capabilities.registry import ActionSpec, ResourceRole

    # NOTE: on main@77dad38 and candidate@5c505a4 ResourceRole is (role, kind)
    # ONLY - the params key holding the value IS the role name (ADR-061 D1).
    # There is no separate `param` axis. role_spec tuples are (role, kind, _).
    roles = [ResourceRole(role=r, kind=k) for r, k, _ in role_spec]
    params = {}
    for r, _, _ in role_spec:
        params[r] = {"type": "string", "required": True}

    class Cap:
        name = CAP_NAME
        description = "multi-role probe capability"
        actions = [
            ActionSpec(
                name="copy",
                description="copy src to dst",
                required_scope="filesystem:write",
                risk="medium",
                side_effects="mutating",
                reversible=False,
                idempotent=True,
                retry_safe=False,
                # Declare ONLY `resources`: __post_init__ mirrors the primary
                # role into resource_kind/resource_param (ADR-061 inv. 16),
                # and declaring both spellings is rejected (ADR-061 D9).
                resources=roles,
                param_schema=params,
                default_verification={"policy": "schema_keys",
                                      "args": {"keys": ["copied"]}},
            )
        ]

        def execute(self, action, params):
            return {"copied": True}

    return Cap


def _policy():
    from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
    return ResourcePolicy(
        allowed_scopes={"filesystem:write"},
        risk_approve={"medium"},
        boundaries={"filesystem:path": RelativePathBoundary()},
    )


def _spec_of(cap):
    return cap.actions[0]


def _req(cap, params, policy):
    from arion.orchestration.authz import Actor, AuthorizationRequest
    from arion.orchestration.resource_set import resolve_resources
    spec = _spec_of(cap)
    from arion.capabilities.registry import CapabilityRegistry
    return AuthorizationRequest(
        actor=Actor.agent("arion"), task_id="t", step_index=0,
        capability=CAP_NAME, action=spec.name, scope=spec.required_scope,
        risk=spec.risk, side_effects=spec.side_effects,
        resource=params.get(spec.resource_param), resource_kind=spec.resource_kind,
        params=dict(params), resources=resolve_resources(spec, params),
    )


# --------------------------------------------------------------- validators

def validator_verdict(cap, params):
    """Return 'ACCEPT' or 'REJECT:<reason>' from PlanValidator."""
    from arion.capabilities.registry import CapabilityRegistry
    from arion.intelligence.plan_schema import PlanSchema
    from arion.intelligence.plan_validator import PlanValidator
    try:
        from arion.intelligence.errors import PlanCapabilityValidationError
    except Exception:  # pragma: no cover
        PlanCapabilityValidationError = Exception

    reg = CapabilityRegistry()
    reg.register(cap())
    reg_spec = cap.actions[0]
    schema = PlanSchema.from_dict({
        "version": "1.0",
        "intent": "probe",
        "steps": [{
            "capability": CAP_NAME,
            "action": reg_spec.name,
            "intent": "probe",
            "params": dict(params),
            "verification": reg_spec.default_verification,
        }],
    })
    try:
        PlanValidator(reg).validate(schema)
        return "ACCEPT"
    except PlanCapabilityValidationError as e:
        return f"REJECT:{str(e)[:90]}"
    except Exception as e:
        return f"ERROR:{type(e).__name__}:{str(e)[:90]}"


def policy_verdict(cap, params):
    policy = _policy()
    req = _req(cap, params, policy)
    dec = policy.decide(req)
    return dec.outcome.value, (dec.reason or "")[:110]


def lock_identity(cap, params):
    """The (kind, resource) pair _lock_canonical derives for this step."""
    from arion.state.models import PlanStep, VerificationPolicy
    from arion.bootstrap import build_engine
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "sandbox").mkdir()
        with closing(build_engine(root / "a.db", root / "sandbox",
                                 policy=_policy(), model_config=OFFLINE)) as e:
            e.registry.register(cap())
            step = PlanStep(index=0, intent="probe", capability=CAP_NAME,
                            action="copy", scope="filesystem:write",
                            params=dict(params),
                            verification=VerificationPolicy("schema_keys",
                                                            {"keys": ["copied"]}))
            kind, res = e._lock_canonical(_spec_of(cap), step)
            return [kind, res]


def fingerprint(cap, params):
    from arion.bootstrap import build_engine
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "sandbox").mkdir()
        with closing(build_engine(root / "a.db", root / "sandbox",
                                 policy=_policy(), model_config=OFFLINE)) as e:
            fp = e._authz_fingerprint(_req(cap, params, _policy()))
            return {k: fp[k] for k in sorted(fp)}


# --------------------------------------------------------------- cases

TWO_ROLE = [("src", "filesystem:path", None), ("dst", "filesystem:path", None)]


def build_cases():
    """Each case: (label, role_spec, params, expectation).

    expectation documents what a correct implementation should do.
    """
    three = [("src", "filesystem:path", None),
             ("dst", "filesystem:path", None),
             ("log", "filesystem:path", None)]
    return [
        # ---- baseline
        ("baseline_2role_clean", TWO_ROLE, {"src": SAFE_A, "dst": SAFE_B}, "admit"),
        # ---- role ADD (extra declared role, valid value)
        ("role_add_3roles_clean", three,
         {"src": SAFE_A, "dst": SAFE_B, "log": "audit.txt"}, "admit"),
        # ---- role ADD with the ADDED role escaping the boundary
        ("role_add_3roles_escape_on_3rd", three,
         {"src": SAFE_A, "dst": SAFE_B, "log": ESCAPE}, "reject: log outside"),
        # ---- role REMOVE: params for a declared role are simply absent
        ("role_remove_dst_missing", TWO_ROLE, {"src": SAFE_A}, "reject: dst missing"),
        # ---- role REMOVE via empty string (the PlanValidator hole)
        ("role_remove_dst_empty_string", TWO_ROLE, {"src": SAFE_A, "dst": ""},
         "reject: dst unresolved"),
        # ---- role REMOVE via None
        ("role_remove_dst_none", TWO_ROLE, {"src": SAFE_A, "dst": None},
         "reject: dst unresolved"),
        # ---- primary empty, secondary valid
        ("primary_empty_src", TWO_ROLE, {"src": "", "dst": SAFE_B},
         "reject: src unresolved"),
        # ---- total swap: src<->dst (survives as one mutation)
        ("role_reorder_values_swapped", TWO_ROLE, {"src": SAFE_B, "dst": SAFE_A}, "admit"),
        # ---- the critical one: ONLY dst changes to a critical target
        ("dst_changes_to_critical", TWO_ROLE, {"src": SAFE_A, "dst": CRIT}, "admit (differs)"),
        # ---- dst escapes the boundary
        ("dst_escapes_boundary", TWO_ROLE, {"src": SAFE_A, "dst": ESCAPE},
         "reject: dst outside"),
        # ---- dst escape via absolute path
        ("dst_absolute_escape", TWO_ROLE, {"src": SAFE_A, "dst": ABS_ESCAPE},
         "reject: dst outside"),
        # ---- role REORDER in the declaration itself (dst declared first)
        ("role_reorder_declaration_dst_first",
         [("dst", "filesystem:path", None), ("src", "filesystem:path", None)],
         {"src": SAFE_A, "dst": SAFE_B}, "admit"),
        # ---- duplicate roles pointing at the same value
        ("duplicate_roles_same_value",
         [("src", "filesystem:path", None), ("dst", "filesystem:path", None)],
         {"src": SAFE_A}, "admit"),
        # ---- non-string secondary value
        ("dst_non_string_int", TWO_ROLE, {"src": SAFE_A, "dst": 12345}, "reject"),
        # ---- dst path with traversal that stays inside after normalization
        ("dst_internal_dotdot", TWO_ROLE, {"src": SAFE_A, "dst": "sub/../safe2.txt"},
         "admit (resolves inside)"),
    ]


def run(cap_label, role_spec, params):
    cap = make_cap(role_spec)
    from arion.orchestration.resource_set import (
        canonical_identities, resolve_resources, unresolved_roles,
    )
    resolved = resolve_resources(_spec_of(cap), params)
    return {
        "resolved": [
            {"role": r.role, "kind": r.kind, "value": r.value, "canonical": r.canonical}
            for r in resolved
        ],
        "unresolved_roles": unresolved_roles(resolved),
        "canonical_identities": [list(x) for x in canonical_identities(resolved)],
        "validator": validator_verdict(cap, params),
        "policy": policy_verdict(cap, params),
        "fingerprint": fingerprint(cap, params),
        "lock_identity": lock_identity(cap, params),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--tree", default=None, help="informational label")
    args = ap.parse_args()

    import arion
    att = {
        "arion_file": arion.__file__,
        "tree": args.tree,
    }
    rows = []
    for label, role_spec, params, expectation in build_cases():
        try:
            r = run(label, role_spec, params)
        except Exception as e:
            r = {"harness_error": f"{type(e).__name__}: {e}"}
        r.update({"case": label, "expectation": expectation,
                  "params": params,
                  "roles_declared": [list(x) for x in role_spec]})
        rows.append(r)

    doc = {"source": att, "cases": rows}
    if args.json:
        print(json.dumps(doc, indent=2, sort_keys=True))
        return

    fmt = "{:36} {:10} {:38} {:38}"
    print(fmt.format("CASE", "VALIDATOR", "LOCK IDENTITY", "FP RESOURCE/FP"))
    print("-" * 130)
    for r in rows:
        if "harness_error" in r:
            print(f"{r['case']:36} HARNESS ERROR: {r['harness_error'][:70]}")
            continue
        fp = r["fingerprint"]
        fpr = f"{fp.get('resource')}|{str(fp.get('resource_fingerprint'))[:12]}"
        print(fmt.format(r["case"][:36], r["validator"][:10],
                         str(r["lock_identity"])[:38], fpr[:38]))
    print()
    print(f"{'CASE':36} {'POLICY':10} DETAIL")
    print("-" * 130)
    for r in rows:
        if "harness_error" in r:
            continue
        out, reason = r["policy"]
        print(f"{r['case']:36} {out:10} {reason}")
    print()
    print(f"{'CASE':36} {'UNRESOLVED':24} CANONICAL IDENTITIES")
    print("-" * 130)
    for r in rows:
        if "harness_error" in r:
            continue
        print(f"{r['case']:36} {str(r['unresolved_roles'])[:24]:24} "
              f"{str(r['canonical_identities'])[:60]}")


if __name__ == "__main__":
    main()
