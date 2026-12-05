"""Agent 17 — is the per-role boundary invariant (ADR-061 C4) actually enforced?

`unresolved_roles()` has no production caller, which could mean the invariant is
unenforced. This probe tests the BEHAVIOUR rather than the call graph, using a
fixture two-role action and the real ResourcePolicy.

Cases (each with a positive control):
  valid both roles            -> ALLOW
  missing dest                -> DENY, reason names role 'dest'
  absolute/traversing dest    -> DENY (policy must not bless out-of-boundary)
  missing source              -> DENY, names 'source'

Run from a tree root:
    PYTHONPATH=<tree> <venv>/bin/python probe_c4_boundary.py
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
from arion.orchestration.authz import (
    Actor, AuthorizationRequest, RelativePathBoundary, ResourcePolicy,
)
from arion.orchestration.resource_set import resolve_resources


class Fixture:
    name = "fixture.tworole"
    description = "Agent 17 fixture"

    def __init__(self):
        self.actions = [ActionSpec(
            name="transfer", description="two-role", required_scope="filesystem:write",
            resources=[ResourceRole(role="source", kind="filesystem:path"),
                       ResourceRole(role="dest", kind="filesystem:path")],
            risk="low", side_effects="mutating", params={},
            default_verification={"policy": "non_empty", "args": {}})]

    def execute(self, action, params):  # pragma: no cover
        raise AssertionError("must not execute")


def main() -> int:
    out = {"probe": "agent17-c4-boundary", "arion_imported_from": arion.__file__}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp); sb = root / "sb"; sb.mkdir()
        engine = build_engine(db_path=root / "s.db", sandbox_root=sb)
        engine.registry.register(Fixture())
        spec = engine.registry.action_spec("fixture.tworole", "transfer")

        # Grant write scope so we are testing the BOUNDARY, not the scope gate.
        policy = ResourcePolicy(
            allowed_scopes={"filesystem:read", "filesystem:write", "git:read"},
            boundaries={"filesystem:path": RelativePathBoundary()})

        def check(params):
            resolved = resolve_resources(spec, params)
            r = AuthorizationRequest(
                actor=Actor(kind="user", name="op"), task_id="t", step_index=0,
                capability="fixture.tworole", action="transfer",
                scope="filesystem:write", params=params,
                resource=resolved[0].value if resolved else None,
                resource_kind="filesystem:path", risk=spec.risk,
                side_effects=spec.side_effects, resources=resolved)
            d = policy.decide(r)
            return {"outcome": str(d.outcome.value if hasattr(d.outcome, "value")
                               else d.outcome), "reason": d.reason}

        out["cases"] = {
            "valid_both": check({"source": "a.txt", "dest": "b.txt"}),
            "missing_dest": check({"source": "a.txt"}),
            "absolute_dest": check({"source": "a.txt", "dest": "/etc/passwd"}),
            "traversing_dest": check({"source": "a.txt", "dest": "../escape.txt"}),
            "missing_source": check({"dest": "b.txt"}),
            "nonstring_dest": check({"source": "a.txt", "dest": 123}),
        }
        c = out["cases"]
        out["verdict"] = {
            "positive_control_allows": c["valid_both"]["outcome"] == "allow",
            "missing_dest_denied": c["missing_dest"]["outcome"] != "allow",
            "missing_dest_names_role": "dest" in (c["missing_dest"]["reason"] or ""),
            "absolute_dest_denied": c["absolute_dest"]["outcome"] != "allow",
            "traversing_dest_denied": c["traversing_dest"]["outcome"] != "allow",
            "nonstring_dest_denied": c["nonstring_dest"]["outcome"] != "allow",
            "missing_source_denied": c["missing_source"]["outcome"] != "allow",
        }
        engine._resource_lifecycle.shutdown()
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
