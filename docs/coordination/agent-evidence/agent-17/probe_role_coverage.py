"""Agent 17 — role-coverage measurement for the M9-B.3 dependency note.

Issue #45, Agent 17: "Keep M9-B.3 deferred. Publish an architecture-level
dependency note showing why it must remain gated on reliability."

This probe QUANTIFIES the argument instead of asserting it. For a two-role
mutation it measures how many of the declared resource roles each existing
reliability primitive actually covers:

  * authorization boundary (ADR-061 C4)
  * durable approval fingerprint (ADR-037 / F07)
  * mutation lock identity (ADR-022/023, gate L1)
  * mutation recovery record (gate R1)

A primitive covering 1 of 2 roles is a primitive that would silently under-protect
a multi-resource action. READ-ONLY: registers a fixture capability in a disposable
sandbox, never executes it, adds no production capability.

Run from a tree root:
    PYTHONPATH=<tree> <venv>/bin/python probe_role_coverage.py
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

for var in list(os.environ):
    if var.startswith("ARION_"):
        del os.environ[var]

import arion
from arion.bootstrap import build_engine
from arion.capabilities.registry import ActionSpec, ResourceRole
from arion.orchestration.authz import Actor, AuthorizationRequest
from arion.orchestration.resource_set import resolve_resources
from arion.state.models import PlanStep, VerificationPolicy


class TwoRoleFixture:
    """Stand-in for a future filesystem.move (gate C1). NEVER executed."""

    name = "fixture.tworole"
    description = "Agent 17 fixture: two-role mutation"

    def __init__(self):
        self.actions = [ActionSpec(
            name="transfer", description="two-role mutation",
            required_scope="filesystem:write",
            resources=[ResourceRole(role="source", kind="filesystem:path"),
                       ResourceRole(role="dest", kind="filesystem:path")],
            risk="low", side_effects="mutating",
            reversible=True, idempotent=True, retry_safe=True, params={},
            default_verification={"policy": "non_empty", "args": {}})]

    def execute(self, action, params):  # pragma: no cover
        raise AssertionError("fixture must never execute")


def main() -> int:
    out = {"probe": "agent17-role-coverage",
           "arion_imported_from": arion.__file__,
           "python": sys.version.split()[0]}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp); sb = root / "sb"; sb.mkdir()
        engine = build_engine(db_path=root / "s.db", sandbox_root=sb)
        engine.registry.register(TwoRoleFixture())
        spec = engine.registry.action_spec("fixture.tworole", "transfer")
        params = {"source": "a.txt", "dest": "b.txt"}
        declared = [r.role for r in spec.resources]
        values = {r.role: params[r.role] for r in spec.resources}

        step = PlanStep(index=0, intent="transfer", capability="fixture.tworole",
                        action="transfer", params=params, scope="filesystem:write",
                        verification=VerificationPolicy("non_empty", {}))
        resolved = resolve_resources(spec, params)
        req = AuthorizationRequest(
            actor=Actor(kind="user", name="op"), task_id="t", step_index=0,
            capability="fixture.tworole", action="transfer",
            scope="filesystem:write", params=params,
            resource=resolved[0].value, resource_kind=resolved[0].kind,
            risk=spec.risk, side_effects=spec.side_effects, resources=resolved)

        # --- 1. boundary coverage: does C4 check every role? ---------------
        from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
        pol = ResourcePolicy(
            allowed_scopes={"filesystem:write"}, risk_deny=set(), risk_approve=set(),
            boundaries={"filesystem:path": RelativePathBoundary()})
        bad_dest = dict(params, dest="/etc/passwd")
        bad_src = dict(params, source="/etc/passwd")
        def denies(p):
            rs = resolve_resources(spec, p)
            r = AuthorizationRequest(
                actor=req.actor, task_id="t", step_index=0,
                capability="fixture.tworole", action="transfer",
                scope="filesystem:write", params=p,
                resource=rs[0].value, resource_kind=rs[0].kind,
                risk=spec.risk, side_effects=spec.side_effects, resources=rs)
            d = pol.decide(r)
            return str(getattr(d.outcome, "value", d.outcome)) != "allow"
        boundary_roles = int(denies(bad_src)) + int(denies(bad_dest))
        out["boundary"] = {
            "positive_control_allows_valid": not denies(params),
            "out_of_boundary_source_denied": denies(bad_src),
            "out_of_boundary_dest_denied": denies(bad_dest),
            "roles_covered": boundary_roles,
        }

        # --- 2. approval fingerprint coverage ------------------------------
        fp_ab = engine._authz_fingerprint(req)
        rs_c = resolve_resources(spec, {"source": "a.txt", "dest": "c.txt"})
        req_ac = AuthorizationRequest(
            actor=req.actor, task_id="t", step_index=0,
            capability="fixture.tworole", action="transfer",
            scope="filesystem:write", params={"source": "a.txt", "dest": "c.txt"},
            resource=rs_c[0].value, resource_kind=rs_c[0].kind,
            risk=spec.risk, side_effects=spec.side_effects, resources=rs_c)
        fp_ac = engine._authz_fingerprint(req_ac)
        dest_bound = fp_ab != fp_ac
        out["approval_fingerprint"] = {
            "destination_change_detected": dest_bound,
            "roles_covered": 2 if dest_bound else 1,
            "fingerprint_keys": sorted(fp_ab.keys()),
        }

        # --- 3. lock identity coverage (gate L1) ---------------------------
        kind, canon = engine._lock_canonical(spec, step)
        # Which declared values does the single lock identity correspond to?
        from arion.state.locks import canonical_resource
        locked_values = [role for role, v in values.items()
                         if canon is not None
                         and canon == canonical_resource("filesystem:path", v)]
        out["lock_identity"] = {
            "returns_single_pair": True,
            "kind": kind, "canonical": canon,
            "roles_covered": len(locked_values),
            "roles_locked": locked_values,
            "roles_NOT_locked": [r for r in declared if r not in locked_values],
        }

        # --- 4. recovery record coverage (gate R1) -------------------------
        from arion.state.recovery import MutationRecovery
        fields = set(MutationRecovery.__dataclass_fields__)
        role_aware = bool(fields & {"roles", "resources"})
        out["recovery_record"] = {
            "fields": sorted(fields),
            "role_aware": role_aware,
            "roles_covered": len(declared) if role_aware else 1,
            "scalar_field": "resource" in fields,
        }

        # --- reachability: is any of this live today? ----------------------
        multi = [f"{n}.{a.name}" for n in sorted(engine.registry.list())
                 if n != "fixture.tworole"
                 for a in engine.registry.get(n).actions
                 if len(a.resources or []) > 1]
        out["reachability"] = {"production_multi_role_actions": multi,
                               "live_today": bool(multi)}
        engine._resource_lifecycle.shutdown()

    n = len(declared)
    out["summary"] = {
        "declared_roles": declared, "declared_role_count": n,
        "coverage": {
            "authorization_boundary": out["boundary"]["roles_covered"],
            "approval_fingerprint": out["approval_fingerprint"]["roles_covered"],
            "mutation_lock": out["lock_identity"]["roles_covered"],
            "recovery_record": out["recovery_record"]["roles_covered"],
        },
        "under_covering_primitives": [k for k, v in {
            "authorization_boundary": out["boundary"]["roles_covered"],
            "approval_fingerprint": out["approval_fingerprint"]["roles_covered"],
            "mutation_lock": out["lock_identity"]["roles_covered"],
            "recovery_record": out["recovery_record"]["roles_covered"],
        }.items() if v < n],
    }
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
