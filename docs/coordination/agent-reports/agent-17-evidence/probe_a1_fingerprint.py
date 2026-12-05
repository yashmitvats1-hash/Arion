"""Agent 17 — A1 approval-binding reproducer (READ-ONLY, disposable fixture).

Question: does the durable approval fingerprint bind EVERY declared resource
role, or only the primary one? ADR-063 gate A1 requires per-role binding, and
gate T1 requires that an `a->b` approval must NOT authorize `a->c`.

This probe registers a SYNTHETIC two-role capability inside a temp sandbox.
It does NOT add `filesystem.move` to production and changes no production file.

Includes a POSITIVE CONTROL (single-resource reads of different files must
fingerprint differently) so a passing result cannot be an artifact of the probe
never reaching the fingerprint code.

Run:
    .venv/bin/python docs/coordination/agent-reports/agent-17-evidence/probe_a1_fingerprint.py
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

from arion.bootstrap import build_engine
from arion.capabilities.registry import ActionSpec, ResourceRole
from arion.orchestration.authz import Actor, AuthorizationRequest
from arion.orchestration.resource_set import resolve_resources


class SyntheticTwoRoleCapability:
    """Fixture-only stand-in for a future `filesystem.move` (gate C1).

    Deliberately NOT registered in production. `execute` is never called by this
    probe: we are testing the AUTHORIZATION projection, not performing a move.
    """

    name = "fixture.tworole"
    description = "Agent 17 fixture: two-role action for approval-binding tests"

    def __init__(self) -> None:
        self.actions = [
            ActionSpec(
                name="transfer",
                description="two-role mutating action",
                required_scope="filesystem:write",
                resources=[
                    ResourceRole(role="source", kind="filesystem:path"),
                    ResourceRole(role="dest", kind="filesystem:path"),
                ],
                risk="high",
                side_effects="mutating",
                reversible=True,
                idempotent=True,
                retry_safe=True,
                params={},
                default_verification={"policy": "non_empty", "args": {}},
            )
        ]

    def execute(self, action, params):  # pragma: no cover - never invoked
        raise AssertionError("probe must not execute the fixture capability")


def _request(engine, spec, params, *, capability, action, scope):
    resolved = resolve_resources(spec, params)
    primary = resolved[0].value if resolved else None
    kind = resolved[0].kind if resolved else None
    return AuthorizationRequest(
        actor=Actor(kind="user", name="operator"),
        task_id="t1",
        step_index=0,
        capability=capability,
        action=action,
        scope=scope,
        params=params,
        resource=primary,
        resource_kind=kind,
        risk=spec.risk,
        side_effects=spec.side_effects,
        resources=resolved,
    )


def main() -> int:
    import arion
    out = {"probe": "agent17-a1-fingerprint", "python": sys.version.split()[0],
           "arion_imported_from": arion.__file__}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        sandbox = root / "sandbox"
        sandbox.mkdir()
        engine = build_engine(db_path=root / "state.db", sandbox_root=sandbox)

        fixture = SyntheticTwoRoleCapability()
        engine.registry.register(fixture)
        spec = engine.registry.action_spec("fixture.tworole", "transfer")

        # --- target: same source, DIFFERENT destination -------------------
        ab = _request(engine, spec, {"source": "a.txt", "dest": "b.txt"},
                      capability="fixture.tworole", action="transfer",
                      scope="filesystem:write")
        ac = _request(engine, spec, {"source": "a.txt", "dest": "c.txt"},
                      capability="fixture.tworole", action="transfer",
                      scope="filesystem:write")

        fp_ab = engine._authz_fingerprint(ab)
        fp_ac = engine._authz_fingerprint(ac)

        out["two_role"] = {
            "roles_declared": [r.role for r in spec.resources],
            "roles_resolved_ab": [(r.role, r.value) for r in ab.resources],
            "roles_resolved_ac": [(r.role, r.value) for r in ac.resources],
            "fingerprint_ab": fp_ab,
            "fingerprint_ac": fp_ac,
            "fingerprints_identical": fp_ab == fp_ac,
            "stored_ab_approval_matches_ac_request":
                engine._fingerprint_matches(fp_ab, ac),
            "destination_present_in_fingerprint": any(
                "c.txt" in str(v) or "b.txt" in str(v) for v in fp_ab.values()),
        }

        # --- direction blindness: a->b vs b->a ----------------------------
        ba = _request(engine, spec, {"source": "b.txt", "dest": "a.txt"},
                      capability="fixture.tworole", action="transfer",
                      scope="filesystem:write")
        fp_ba = engine._authz_fingerprint(ba)
        out["direction"] = {
            "fingerprint_ba": fp_ba,
            "ab_equals_ba": fp_ab == fp_ba,
        }

        # --- POSITIVE CONTROL: single-resource reads MUST differ ----------
        rspec = engine.registry.action_spec("filesystem.read", "read")
        r1 = _request(engine, rspec, {"path": "a.txt"},
                      capability="filesystem.read", action="read",
                      scope="filesystem:read")
        r2 = _request(engine, rspec, {"path": "b.txt"},
                      capability="filesystem.read", action="read",
                      scope="filesystem:read")
        f1, f2 = engine._authz_fingerprint(r1), engine._authz_fingerprint(r2)
        out["positive_control"] = {
            "fingerprint_read_a": f1,
            "fingerprint_read_b": f2,
            "differ": f1 != f2,
            "meaning": "the fingerprint mechanism IS live and resource-sensitive "
                       "for single-resource actions; equality above is therefore "
                       "a real binding gap, not a dead probe",
        }

        # --- R1: does MutationRecovery carry every role? ------------------
        from arion.state.recovery import MutationRecovery
        fields = set(MutationRecovery.__dataclass_fields__)
        out["r1_recovery"] = {
            "fields": sorted(fields),
            "has_role_aware_field": bool(fields & {"roles", "resources"}),
            "resource_field_scalar": "resource" in fields,
        }

        # --- reachability today: any real multi-role action? --------------
        multi = []
        for name in sorted(engine.registry.list()):
            if name == "fixture.tworole":
                continue
            for a in engine.registry.get(name).actions:
                if len(a.resources or []) > 1:
                    multi.append(f"{name}.{a.name}")
        out["reachability"] = {
            "production_multi_role_actions": multi,
            "exploitable_in_shipped_capability_set": bool(multi),
        }

        engine._resource_lifecycle.shutdown()

    out["verdict"] = {
        "A1_gap_confirmed": out["two_role"]["fingerprints_identical"],
        "approval_would_be_reused_across_destinations":
            out["two_role"]["stored_ab_approval_matches_ac_request"],
        "positive_control_live": out["positive_control"]["differ"],
        "R1_scalar_confirmed": out["r1_recovery"]["resource_field_scalar"]
                               and not out["r1_recovery"]["has_role_aware_field"],
    }
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
