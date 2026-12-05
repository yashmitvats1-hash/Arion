"""Agent 17 — residual A1/L1 questions AFTER PR #30's F07 params_digest.

F07 binds the complete param payload, which incidentally binds a second
resource role. This probe asks what A1's *designed* per-role canonical
fingerprint would still add, and whether L1 (lock SET) is present.

Cases:
  1. a->b vs a->c            : must differ (destination bound)
  2. a->b vs b->a            : must differ (direction bound)
  3. "a.txt" vs "./a.txt"    : canonically the SAME file. If digests differ,
                               F07 over-reprompts; that is ergonomics, not a hole.
  4. unencodable param       : must fail closed (never reuse an approval)
  5. lock set                : does the engine lock EVERY role or only primary?

Run from a tree root:
    PYTHONPATH=<tree> <venv>/bin/python probe_a1_residual.py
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


class Fixture:
    name = "fixture.tworole"
    description = "Agent 17 fixture"

    def __init__(self):
        self.actions = [ActionSpec(
            name="transfer", description="two-role", required_scope="filesystem:write",
            resources=[ResourceRole(role="source", kind="filesystem:path"),
                       ResourceRole(role="dest", kind="filesystem:path")],
            risk="high", side_effects="mutating", params={},
            default_verification={"policy": "non_empty", "args": {}})]

    def execute(self, action, params):  # pragma: no cover
        raise AssertionError("must not execute")


def req(engine, spec, params):
    resolved = resolve_resources(spec, params)
    return AuthorizationRequest(
        actor=Actor(kind="user", name="op"), task_id="t", step_index=0,
        capability="fixture.tworole", action="transfer", scope="filesystem:write",
        params=params, resource=resolved[0].value, resource_kind=resolved[0].kind,
        risk=spec.risk, side_effects=spec.side_effects, resources=resolved)


def main() -> int:
    out = {"probe": "agent17-a1-residual", "arion_imported_from": arion.__file__,
           "python": sys.version.split()[0]}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp); sb = root / "sb"; sb.mkdir()
        engine = build_engine(db_path=root / "s.db", sandbox_root=sb)
        engine.registry.register(Fixture())
        spec = engine.registry.action_spec("fixture.tworole", "transfer")
        fp = lambda p: engine._authz_fingerprint(req(engine, spec, p))

        ab = fp({"source": "a.txt", "dest": "b.txt"})
        ac = fp({"source": "a.txt", "dest": "c.txt"})
        ba = fp({"source": "b.txt", "dest": "a.txt"})
        dot = fp({"source": "./a.txt", "dest": "b.txt"})

        out["destination_bound"] = ab != ac
        out["direction_bound"] = ab != ba
        out["canonical_spelling_same_digest"] = ab == dot
        out["canonical_spelling_over_reprompts"] = ab != dot

        # fail-closed on unencodable payload
        class Unencodable:
            pass
        bad1 = fp({"source": "a.txt", "dest": "b.txt", "extra": Unencodable()})
        bad2 = fp({"source": "a.txt", "dest": "b.txt", "extra": Unencodable()})
        out["unencodable_fails_closed"] = (bad1 != bad2) and (bad1 != ab)

        # NaN must not silently bind
        nan1 = fp({"source": "a.txt", "dest": "b.txt", "limit": float("nan")})
        nan2 = fp({"source": "a.txt", "dest": "b.txt", "limit": float("nan")})
        out["nan_fails_closed"] = (nan1 != nan2) and (nan1 != ab)

        # L1: how many locks does the mutation path take for a 2-role action?
        import inspect
        from arion.state import locks as locks_mod
        src = inspect.getsource(locks_mod)
        out["locks_module"] = {
            "has_acquire_many": "def acquire_many" in src or "def acquire_set" in src,
            "lock_dataclass_resource_scalar": "resource: str" in src,
        }
        eng_src = inspect.getsource(type(engine))
        # count lock-acquisition call sites referencing the resolved role list
        out["engine_lock_sites"] = {
            "mentions_canonical_identities": "canonical_identities" in eng_src,
            "mentions_acquire_many": "acquire_many" in eng_src,
            "mentions_resolve_resources": "resolve_resources" in eng_src,
        }
        engine._resource_lifecycle.shutdown()
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
