"""Agent 17 — READ-ONLY subsystem reachability probe.

Research probe. Not production code, not a shared gate, imports nothing from
another agent's report. Constructs the DEFAULT engine in a disposable temp
directory and reports what is actually wired and usable, versus merely present.

Run:
    .venv/bin/python docs/coordination/agent-reports/agent-17-evidence/probe_reachability.py

Writes JSON to stdout. Mutates nothing outside its own temp dir.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

# Ensure a clean default environment: no opt-in subsystem enabled by ambient env.
for var in list(os.environ):
    if var.startswith("ARION_"):
        del os.environ[var]

from arion.bootstrap import build_engine


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        sandbox = root / "sandbox"
        sandbox.mkdir()
        engine = build_engine(db_path=root / "state.db", sandbox_root=sandbox)

        registry = engine.registry
        policy = engine.policy
        names = sorted(registry.list())

        caps = []
        for name in names:
            cap = registry.get(name)
            for spec in sorted(cap.actions, key=lambda a: a.name):
                roles = [{"role": r.role, "kind": r.kind}
                         for r in (spec.resources or [])]
                caps.append({
                    "capability": name,
                    "action": spec.name,
                    "scope": spec.required_scope,
                    "roles": roles,
                    "role_count": len(roles),
                    "side_effects": spec.side_effects,
                    "risk": spec.risk,
                    "retry_safe": spec.retry_safe,
                    "idempotent": spec.idempotent,
                    "reversible": spec.reversible,
                    "default_verification": spec.default_verification,
                })

        allowed_scopes = sorted(getattr(policy, "allowed_scopes", set()) or set())
        boundaries = sorted((getattr(policy, "boundaries", {}) or {}).keys())

        def wired(attr):
            return getattr(engine, attr, None) is not None

        out = {
            "probe": "agent17-reachability",
            "python": sys.version.split()[0],
            "default_env_arion_vars": [],
            "registered_capabilities": names,
            "action_specs": caps,
            "policy_allowed_scopes": allowed_scopes,
            "policy_boundaries": boundaries,
            "engine_components_wired": {
                a: wired(a) for a in (
                    "storage", "registry", "planner", "router", "events", "policy",
                    "approval_handler", "memory", "reflector", "cognition",
                    "belief_deriver", "world_monitor", "strategy_selector",
                    "goal_manager", "policy",
                )
            },
            "planner_class": type(engine.planner).__name__,
            "router_class": type(engine.router).__name__,
            "reflector_class": type(getattr(engine, "reflector", None)).__name__,
            "world_state_keys": (
                sorted(engine.world_monitor.current_state().keys())
                if getattr(engine, "world_monitor", None) is not None else None
            ),
        }

        # Which registered actions can actually be authorized under the DEFAULT
        # policy? This is the difference between "present" and "usable".
        usable, denied = [], []
        for c in caps:
            key = f"{c['capability']}.{c['action']}"
            (usable if c["scope"] in allowed_scopes else denied).append(
                {"action": key, "scope": c["scope"]})
        out["default_usable_actions"] = usable
        out["default_denied_actions"] = denied
        out["multi_resource_actions"] = [c for c in caps if c["role_count"] > 1]
        from arion.capabilities.registry import KNOWN_VERIFICATION_POLICIES
        out["known_verification_policies"] = sorted(KNOWN_VERIFICATION_POLICIES)
        out["counts"] = {
            "multi_resource_actions": sum(1 for c in caps if c["role_count"] > 1),
            "registered_capabilities": len(names),
            "registered_actions": len(caps),
            "usable_under_default_policy": len(usable),
            "denied_under_default_policy": len(denied),
        }

        engine._resource_lifecycle.shutdown()
        print(json.dumps(out, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
