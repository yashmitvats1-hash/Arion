"""Agent 17 — does PR #30's F07 satisfy the NEW F07b requirement (Issue #61)?

Issue #61 makes F07b a release blocker:
  "bind the ordered complete resource-role set into the approval fingerprint AND
   the operator-facing approval summary. Approving destination A then retargeting
   to B must be rejected, including for optional steps. Define safe legacy
   handling for primary-only approvals."

My Round-3 note recommended A1 could be satisfied by F07 `params_digest` alone.
This probe tests that recommendation against the stronger F07b wording, so the
architecture dependency note can be corrected rather than left stale.

Four sub-requirements measured independently:
  (a) retargeting the destination is rejected by the fingerprint
  (b) the OPERATOR-FACING approval object carries every resource role
  (c) optionality is expressible at all (F07b says "including optional steps")
  (d) a legacy primary-only stored approval cannot be reused

READ-ONLY. Fixture capability in a disposable sandbox; never executed.

Run from a tree root:
    PYTHONPATH=<tree> <venv>/bin/python probe_f07b_architecture.py
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from dataclasses import fields as dc_fields
from pathlib import Path

for var in list(os.environ):
    if var.startswith("ARION_"):
        del os.environ[var]

import arion
from arion.bootstrap import build_engine
from arion.capabilities.registry import ActionSpec, ResourceRole
from arion.orchestration.authz import Actor, AuthorizationRequest
from arion.orchestration.resource_set import resolve_resources
from arion.state.approvals import ApprovalRequest
from arion.state.models import PlanStep


class TwoRoleFixture:
    name = "fixture.tworole"
    description = "Agent 17 fixture: two-role mutation"

    def __init__(self):
        self.actions = [ActionSpec(
            name="transfer", description="two-role mutation",
            required_scope="filesystem:write",
            resources=[ResourceRole(role="source", kind="filesystem:path"),
                       ResourceRole(role="dest", kind="filesystem:path")],
            risk="low", side_effects="mutating", params={},
            default_verification={"policy": "non_empty", "args": {}})]

    def execute(self, action, params):  # pragma: no cover
        raise AssertionError("fixture must never execute")


def main() -> int:
    out = {"probe": "agent17-f07b-architecture",
           "arion_imported_from": arion.__file__,
           "python": sys.version.split()[0]}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp); sb = root / "sb"; sb.mkdir()
        engine = build_engine(db_path=root / "s.db", sandbox_root=sb)
        engine.registry.register(TwoRoleFixture())
        spec = engine.registry.action_spec("fixture.tworole", "transfer")

        def mk(params):
            rs = resolve_resources(spec, params)
            return AuthorizationRequest(
                actor=Actor(kind="user", name="op"), task_id="t", step_index=0,
                capability="fixture.tworole", action="transfer",
                scope="filesystem:write", params=params,
                resource=rs[0].value, resource_kind=rs[0].kind,
                risk=spec.risk, side_effects=spec.side_effects, resources=rs)

        ab = mk({"source": "a.txt", "dest": "b.txt"})
        ac = mk({"source": "a.txt", "dest": "c.txt"})
        fp_ab, fp_ac = engine._authz_fingerprint(ab), engine._authz_fingerprint(ac)

        # (a) retarget rejected?
        out["a_retarget"] = {
            "fingerprints_differ": fp_ab != fp_ac,
            "stored_ab_matches_ac": engine._fingerprint_matches(fp_ab, ac),
            "positive_control_same_payload_matches":
                engine._fingerprint_matches(fp_ab, mk({"source": "a.txt", "dest": "b.txt"})),
            "fingerprint_fields": sorted(fp_ab.keys()),
            "explicit_ordered_role_field_present": any(
                k in fp_ab for k in ("resources", "resource_roles", "role_set")),
        }

        # (b) operator-facing approval object carries every role?
        ar_fields = {f.name for f in dc_fields(ApprovalRequest)}
        role_bearing = sorted(ar_fields & {"resources", "resource_roles", "role_set"})
        # The task-side durable record DOES carry roles; the queue object is separate.
        task_record = engine._resources_metadata(ab)
        out["b_operator_surface"] = {
            "ApprovalRequest_fields": sorted(ar_fields),
            "ApprovalRequest_role_bearing_fields": role_bearing,
            "queue_object_carries_roles": bool(role_bearing),
            "task_record_role_entries": [e.get("role") for e in task_record],
            "task_record_carries_roles": len(task_record) == 2,
            "note": "task-side approval record and operator queue object are "
                    "different projections; F07b names the operator-facing summary",
        }

        # (c) is optionality expressible at all?
        step_fields = {f.name for f in dc_fields(PlanStep)}
        out["c_optionality"] = {
            "PlanStep_fields": sorted(step_fields),
            "has_required_flag": "required" in step_fields,
            "has_optional_flag": "optional" in step_fields,
            "optional_step_testable": ("required" in step_fields) or ("optional" in step_fields),
        }

        # (d) legacy primary-only approval reuse
        legacy_pre_f07 = {
            "capability": ab.capability, "action": ab.action, "scope": ab.scope,
            "risk": ab.risk, "side_effects": ab.side_effects,
            "resource_kind": ab.resource_kind, "security_relevant_params": {},
            "resource": ab.resource,
        }
        out["d_legacy"] = {
            "legacy_shape_has_params_digest": "params_digest" in legacy_pre_f07,
            "legacy_primary_only_reused_for_ab":
                engine._fingerprint_matches(legacy_pre_f07, ab),
            "legacy_primary_only_reused_for_ac":
                engine._fingerprint_matches(legacy_pre_f07, ac),
            "current_legacy_helper_includes_digest":
                "params_digest" in engine._legacy_authz_fingerprint(ab),
        }
        engine._resource_lifecycle.shutdown()

    a, b, c, d = out["a_retarget"], out["b_operator_surface"], out["c_optionality"], out["d_legacy"]
    out["f07b_assessment"] = {
        "a_retarget_rejected": a["fingerprints_differ"] and not a["stored_ab_matches_ac"],
        "b_operator_summary_complete": b["queue_object_carries_roles"],
        "c_optional_steps_testable": c["optional_step_testable"],
        "d_legacy_fails_closed": (not d["legacy_primary_only_reused_for_ab"]
                                  and not d["legacy_primary_only_reused_for_ac"]),
        "f07_alone_satisfies_f07b": (
            a["fingerprints_differ"] and not a["stored_ab_matches_ac"]
            and b["queue_object_carries_roles"] and c["optional_step_testable"]
            and not d["legacy_primary_only_reused_for_ab"]
            and not d["legacy_primary_only_reused_for_ac"]),
    }
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
