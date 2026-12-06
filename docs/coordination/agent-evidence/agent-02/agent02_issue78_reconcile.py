#!/usr/bin/env python3
"""Agent 2 (Issue #78, Phase A) - release-requirement reconciliation for the frozen SHA.

Joins four independent registries for one immutable SHA
(candidate/reliability-2026-12-05 = 5c505a413de867d485a53ad8d66da5bd097cb9c2):

  1. Agent 27's CI gate manifest  docs/ci/gate-manifest.json   (PR #38 head d635a517)
  2. the candidate's own gate registries  ROUND21/ROUND22/ROUND3_*_GATES
  3. my JUnit XML of the full suite on the frozen SHA (per-node outcome)
  4. my foreign-gate runs (owner tests executed against the frozen production code)

and writes a row per manifest gate plus the nodes of the four gate files that the manifest
does not name. Curated columns (implementation symbol, control, sensitivity) come from the
dict below; every other column is derived mechanically.

Usage:
  agent02_issue78_reconcile.py <frozen-tree> <junit.xml> <gate-manifest.json>
                               <gate-sources.txt> <out-prefix>
"""
from __future__ import annotations

import ast
import csv
import pathlib
import re
import sys
import xml.etree.ElementTree as ET

FROZEN = "5c505a413de867d485a53ad8d66da5bd097cb9c2"

# gate_id -> (implementation on the frozen SHA, control, sensitivity, note)
CURATED: dict[str, tuple[str, str, str, str]] = {
    "F01": ("arion/intelligence/planner.py::unsupported_intent (not changed by the port)",
            "mutation M-F01 kills the gate (22 failures); hunk excision: 1 lethal hunk",
            "gate killed by M-F01", ""),
    "F02": ("arion/intelligence/goal_coverage.py (+240 lines in the port)",
            "mutation M-F02: 8 failures, gate not killed; hunk excision: 1 lethal hunk "
            "(arion/cognition/progress.py:325-349)",
            "second guard exists; M-F02 no longer sufficient", ""),
    "F03": ("arion/cognition/progress.py",
            "mutation M-F03 pattern no longer present (INCONCLUSIVE); hunk excision: 10 lethal hunks",
            "10 lethal hunks", ""),
    "F04": ("arion/orchestration/engine.py status bounds; arion/capabilities/http.py (+5); "
            "arion/capabilities/registry.py::resolve_verification_policy",
            "mutation M-F04a: 1 failure, gate not killed; hunk excision: 10 lethal hunks",
            "10 lethal hunks", "Agent 22 matrix: 4 of 6 manifest A22 nodes are strict XPASS on this SHA"),
    "F05": ("arion/capabilities/git.py:446-459",
            "mutation M-F05: 0 failures (survives); hunk excision: 6 lethal hunks",
            "6 lethal hunks", ""),
    "F06": ("arion/capabilities/write.py (+4)",
            "hunk excision: 8 lethal hunks", "8 lethal hunks", ""),
    "F07": ("arion/orchestration/engine.py (approval fingerprint fp['params_digest'])",
            "mutation M-F07 kills the gate (6 failures); hunk excision: 6 lethal hunks",
            "6 lethal hunks", "F07b (resource-role set) is a separate requirement - see A19-F07B"),
    "F08": ("arion/orchestration/engine.py (return bool(allows(target)))",
            "mutation M-F08 kills the gate (5 failures); hunk excision: 8 lethal hunks",
            "8 lethal hunks", ""),
    "F09": ("arion/intelligence/providers/openai_compat.py (resp.read(max_bytes + 1))",
            "mutation M-F09 kills the gate (7 failures); no ported hunk is load-bearing",
            "guard is base code", ""),
    "F10": ("arion/orchestration/engine.py::_persist_mutation_intent; on this SHA also "
            "scripts/audit_issue18_repro.py::_child_env/_attest_child_tree/_require_intended_crash",
            "mutation M-F10: 13 failures, gate not killed; hunk excision: 6 lethal hunks; "
            "Agent 2 child-setup demo: 4 cases fail closed on this SHA",
            "6 lethal hunks", "child-import attestation added by 83f42ce"),
    "F11": ("arion/capabilities/registry.py::validate_action_declaration (343-397, called at 500)",
            "mutation M-F11: 47 failures, gate not killed; no ported hunk is load-bearing; "
            "Agent 2 sub-predicate probe: both unknown declarations refused",
            "guard is base code",
            "GATE SOUNDNESS OPEN: with the validator neutralised both unknown declarations register, "
            "execute and write with zero approvals and the gate still passes (the probe requires task "
            "completion)"),
    "F12": ("arion/capabilities/observations.py",
            "mutation M-F12b kills the gate (20 failures), M-F12a does not (16); hunk excision: 4 lethal hunks",
            "4 lethal hunks", ""),
    "R3-G01": ("arion/cognition/progress.py:325-349,502-509; arion/orchestration/engine.py:47,3818-3842; "
               "arion/state/models.py:244-269", "hunk excision: 13 lethal hunks", "13 lethal hunks", ""),
    "R3-G02": ("arion/cognition/state.py:38-56; arion/memory/guidance.py:41-48,252-261; "
               "arion/orchestration/engine.py:6404-6440; arion/state/models.py:256-269",
               "hunk excision: 19 lethal hunks", "19 lethal hunks",
               "contradicted by Agent 15 RT3-44 and Agent 10 case09 on e0905fd (same arion tree)"),
    "R3-G03": ("arion/memory/guidance.py:252-266; arion/cognition/state.py:38-56; "
               "arion/cognition/progress.py:325-349", "hunk excision: 20 lethal hunks", "20 lethal hunks",
               "Agent 6 test_r3_g03_denial_provenance.py cannot be imported on this SHA "
               "(arion.state.outcome absent) - owner requirement NOT RUN"),
    "R3-G04": ("arion/cognition/progress.py:502-509,537-543; arion/orchestration/engine.py:2429-2432,"
               "3818-3842,4864,6976-7002", "hunk excision: 17 lethal hunks", "17 lethal hunks",
               "covers the SKIPPED-work path only; Agent 6 (2 real failures) and Agent 21 (3) show the "
               "goal stays active on denied/failed/unverifiable required work"),
    "R3-G05": ("coverage only (see gate-sources): arion/memory/lifecycle.py, arion/cognition/*, "
               "arion/orchestration/engine.py", "sensitivity NOT MEASURED for this node",
               "not measured", "not in ROUND3_FIXED_GATES; listed in ROUND3_CANDIDATE_GATES"),
    "R3-G06": ("arion/capabilities/registry.py:208-217; arion/orchestration/engine.py:6404-6440; "
               "arion/state/models.py:244-269", "hunk excision: 14 lethal hunks", "14 lethal hunks",
               "covers crash replay only; Fresh-11 shows the mid-run retry gate (engine.py:5899) reads "
               "bare spec.retry_safe - no manifest gate for it"),
    "R21-C01-mem-on": ("arion/orchestration/engine.py (skip + work_skipped blocker); "
                       "arion/cognition/progress.py; arion/memory/lifecycle.py",
                       "sensitivity NOT MEASURED; sibling control test_c01_all_required_steps_skipped_memory_off",
                       "not measured", ""),
    "R21-C01-restart": ("same as R21-C01-mem-on, across engine restart",
                        "sensitivity NOT MEASURED", "not measured", ""),
    "R21-C02-mem-on": ("same as R21-C01 plus memory promotion gate (a non-success task teaches nothing)",
                       "sensitivity NOT MEASURED; sibling control [False] (memory off)",
                       "not measured", "manifest names only the memory=True parameter"),
    "R21-C03": ("arion/capabilities/registry.py:81-114; arion/cognition/progress.py:75-111,325-349; "
                "arion/cognition/state.py:38-56; arion/memory/guidance.py:41-48",
                "hunk excision: 28 lethal hunks", "28 lethal hunks",
                "CONTRADICTED on e0905fd (same arion tree) by 13 independent tests: an optional step that "
                "fails or is skipped erases verified required success (Agents 15/21/25/10); Fresh-04 "
                "F04-C1/C5 adds malformed required/optional demotion"),
    "R21-C04-mem-auth": ("arion/orchestration/authz.py + engine authorization path (memory is informational)",
                         "sensitivity NOT MEASURED; sibling test_c04_authorization_denied_is_not_success[True/False]",
                         "not measured", ""),
    "R21-C05-perm-belief": ("arion/capabilities/registry.py:208-217; arion/memory/guidance.py:252-266",
                            "hunk excision: 22 lethal hunks; sibling test_c05_capability_failure_is_not_success[True/False]",
                            "22 lethal hunks", ""),
    "R21-C06-http-200": ("arion/orchestration/engine.py status bounds (positive control for R21-C06 error status)",
                         "sensitivity NOT MEASURED; sibling test_c06_error_status_is_not_success[True/False]",
                         "not measured", "this node is itself the positive control"),
    "R21-C07-no-policy": ("arion/orchestration/engine.py:3818-3844,3860,6404-6440,6976-7002",
                          "hunk excision: 17-25 lethal hunks across the four C07 nodes",
                          "17-25 lethal hunks", "not in ROUND21_FIXED_GATES (ordinary test)"),
    "R21-C07-mem-on": ("same as R21-C07-no-policy", "hunk excision: 17 lethal hunks", "17 lethal hunks",
                       "in ROUND21_FIXED_GATES"),
    "R21-C07-empty-policy": ("same as R21-C07-no-policy", "hunk excision: 24 lethal hunks", "24 lethal hunks",
                             "in ROUND21_FIXED_GATES"),
    "R21-C07-mem-off": ("same as R21-C07-no-policy", "hunk excision: 25 lethal hunks", "25 lethal hunks",
                        "in ROUND21_FIXED_GATES"),
    "R21-C08-mem-on": ("arion/orchestration/engine.py interrupted-step handling; arion/state/models.py",
                       "sensitivity NOT MEASURED; sibling [False] (memory off)",
                       "not measured", "manifest names only the memory=True parameter"),
    "R21-C09-mem-on": ("arion/capabilities/registry.py:603-619 (is_mutating fail-closed); "
                       "arion/orchestration/engine.py:4864,6976-7002; arion/state/models.py:256-269",
                       "hunk excision: 16 lethal hunks; sibling [False] (memory off)",
                       "16 lethal hunks", "manifest names only the memory=True parameter"),
    "R21-C10-conflict": ("arion/state/models.py + engine attempt bookkeeping",
                         "sensitivity NOT MEASURED; sibling test_c10_conflicting_failed_attempts_never_become_success[True/False]",
                         "not measured", ""),
    "R21-C11-legacy-episode": ("arion/memory/lifecycle.py; arion/cognition/deriver.py; arion/cognition/state.py",
                              "hunk excision: 11 lethal hunks", "11 lethal hunks",
                              "Agent 15 CH-07/CH-08 (fabricated/laundered episode survives restart) fail on e0905fd"),
    "R21-C11-poisoned-belief": ("arion/cognition/deriver.py:24; arion/cognition/state.py:20-25,38-56",
                                "hunk excision: 12 lethal hunks", "12 lethal hunks",
                                "Agent 24's 31 strict XPASS (0 real failures) are the owner evidence; not in the candidate tree"),
    "R21-C12-correct-avoid": ("arion/memory/guidance.py:283-285,327-337; arion/memory/reflector.py:16-20",
                              "hunk excision: 15 lethal hunks", "15 lethal hunks",
                              "CONTRADICTED on e0905fd by 5 independent tests (a later success is not attempted)"),
    "R22-C08-run_task": ("arion/capabilities/registry.py:208-217; arion/memory/guidance.py:252-261,324",
                         "hunk excision: 3 lethal hunks (in-flight variant)", "3 lethal hunks",
                         "in ROUND22_FIXED_GATES"),
    "R22-C08-run_tasks": ("same as R22-C08-run_task", "hunk excision: 3 lethal hunks", "3 lethal hunks",
                          "in ROUND22_FIXED_GATES"),
    "R22-C09-second-restart-on": ("arion/state/store.py waiter/lock fencing; arion/orchestration/engine.py",
                                  "sensitivity NOT MEASURED; sibling [False]", "not measured",
                                  "manifest names only one parameter"),
    "R22-C11-poisoned-prefer": ("arion/cognition/strategy.py; arion/memory/guidance.py",
                                "sensitivity NOT MEASURED", "not measured", ""),
    "R22-C14-restart-skip": ("arion/orchestration/engine.py skip + blocker; arion/cognition/progress.py",
                             "sensitivity NOT MEASURED", "not measured", ""),
}

# non-canonical manifest rows: status on the frozen SHA from agent02-issue78-foreign-gates.txt
FOREIGN: dict[str, tuple[str, str]] = {
    "A27-AUTONOMY-EXCL": ("NOT PORTABLE - collection ImportError",
                          "tests/test_ci_reproducibility_contract.py imports scripts.ci_check_junit_gates and "
                          "requires requirements-dev.lock, docs/ci/ci.yml, docs/ci/gate-manifest.json, "
                          "scripts/ci_platform_guard.py, scripts/ci_run_focused_suites.py - none exists on the frozen SHA"),
    "A27-SYMLINK-ACTIVE": ("NOT PORTABLE - collection ImportError",
                           "same file; this node is the ACTIVE symlink-escape check that the candidate's own "
                           "tests/test_capabilities.py::test_escape_via_symlink_blocked never executes (false skip)"),
    "A19-AUTONOMY-PKG": ("PASS (file copied in; outside testpaths)", "4/4 A19 autonomy nodes pass; checker exit 0"),
    "A19-AUTONOMY-IMP": ("PASS (file copied in; outside testpaths)", ""),
    "A19-AUTONOMY-PLANTED-PKG": ("PASS (file copied in; outside testpaths)", ""),
    "A19-AUTONOMY-PLANTED-IMP": ("PASS (file copied in; outside testpaths)", ""),
    "A19-F07B-RESOURCE-APPROVAL": ("NULL NODE ID in manifest; requirement PARTIALLY MET",
                                   "Agent 19 tests/test_agent19_approval_resource_binding.py @ f822a5e on the frozen SHA "
                                   "(--runxfail): test_retargeted_destination_is_not_authorised PASSES, "
                                   "test_operator_sees_every_resource_role FAILS (ApprovalRequest has no `resources`); "
                                   "Agent 6's round-4 test test_r4_f07b_multirole_approval_retarget_rejected_and_positive_control "
                                   "(PR #54 @ 3f4c711) cannot be collected on the frozen SHA"),
    "A22-M01B-HTTP200": ("XPASS-STRICT (requirement met; marker stale)", "strict xfail on PR #57 head; passes on the frozen production code"),
    "A22-M08A-MISSING-STATUS": ("PASS", ""),
    "A22-M09-UNKNOWN-POLICY": ("PASS", ""),
    "A22-M11B-SCHEMA-NON-LIST": ("XPASS-STRICT (requirement met; marker stale)", ""),
    "A22-M12A-NO-OVERRIDE": ("XPASS-STRICT (requirement met; marker stale)", ""),
    "A22-M12B-NO-WIDEN-5XX": ("XPASS-STRICT (requirement met; marker stale)", ""),
    "A29-SG-F10-CRASH-PIN": ("FAIL (file copied in)",
                             "AssertionError: F10 does not pin the exact crash exit code (Agent 29 @ bec3959)"),
    "A29-SG-F10-CHILD-ATTEST": ("PASS (file copied in)", "passes on the frozen SHA; Fresh-02's FAIL was measured at PR #59 head 16a00955"),
    "A29-SG-REGISTERED": ("FAIL (file copied in)",
                          "AssertionError: unreviewed subprocess gates (test_canonical_outcome_contract.py, "
                          "test_f10_child_import_attestation.py, test_f10_crash_recovery_verification.py, "
                          "test_false_success_end_to_end.py, test_git_meta_robustness.py, test_mutation_crash_integrity.py, ...)"),
    "A29-SG-ISSUE18-ERRORS": ("STALE NODE ID (exit 4)",
                              "renamed at the live head to test_issue18_gate_does_not_absorb_probe_errors_via_decorator, "
                              "which FAILS on the frozen SHA (absorbing @xfail decorator)"),
    "A30-GOAL-ACCEPTANCE": ("NULL NODE ID in manifest; runner result candidate_pass=false",
                            "tests/acceptance/agent30_goal_acceptance.py @ b7445c9: 12 cases, behaviour 9/12, "
                            "false_success_count 0, candidate_pass false, report_contract_available false "
                            "(A08-http-500, A12-repeat-after-denial, A16-wrong-database-row fail)"),
    "A30-ISSUE45-PROBES": ("NULL NODE ID in manifest; runner result candidate_pass=false",
                           "tests/acceptance/agent30_issue45_probes.py @ b7445c9: 4 cases, behaviour 3/4, "
                           "false_success_count 1 (A17-unverified-read-observation), typed_public_report_available false"),
}


def registries(tree: pathlib.Path) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for f in ("tests/test_round21_outcome_truth.py", "tests/test_round22_false_success_loop.py",
              "tests/test_round3_coordination_gates.py"):
        mod = ast.parse((tree / f).read_text())
        for node in mod.body:
            if isinstance(node, ast.Assign):
                for t in node.targets:
                    if isinstance(t, ast.Name) and t.id.endswith("_FIXED_GATES"):
                        try:
                            val = ast.literal_eval(node.value)
                        except Exception:
                            continue
                        for gate, tests in val.items():
                            for name in tests:
                                out[f"{f}::{name}"] = [gate]
    return out


def junit(xml: pathlib.Path) -> dict[str, str]:
    res: dict[str, str] = {}
    for tc in ET.parse(xml).getroot().iter("testcase"):
        nid = f"{tc.attrib.get('classname', '')}::{tc.attrib.get('name', '')}"
        if tc.find("failure") is not None:
            msg = tc.find("failure").attrib.get("message", "")
            res[nid] = "XPASS-STRICT" if "XPASS(strict)" in msg else "FAILED"
        elif tc.find("error") is not None:
            res[nid] = "ERROR"
        elif tc.find("skipped") is not None:
            sk = tc.find("skipped")
            res[nid] = "XFAIL" if sk.attrib.get("type") == "pytest.xfail" else "SKIPPED"
        else:
            res[nid] = "PASSED"
    return res


def coverage(sources: pathlib.Path) -> dict[str, str]:
    out: dict[str, str] = {}
    cur = None
    for ln in sources.read_text().splitlines():
        if ln.startswith("## "):
            cur = ln[3:].strip()
            out[cur] = ""
        elif cur and ln.startswith("    ") and "stmts" in ln:
            m = re.match(r"\s+(\d+) stmts\s+(\S+)", ln)
            if m:
                out[cur] = (out[cur] + "; " if out[cur] else "") + f"{m.group(2)} ({m.group(1)})"
    return out


def main() -> int:
    tree, xml, manifest, sources, prefix = (pathlib.Path(a) for a in sys.argv[1:6])
    man = __import__("json").loads(manifest.read_text())
    out_j = junit(xml)
    reg = registries(tree)
    cov = coverage(sources)
    rows = []
    for g in man["gates"]:
        gid = g["gate_id"]
        jid = g.get("junit_id") or ""
        node = g.get("pytest_node_id") or ""
        impl, control, sens, note = CURATED.get(gid, ("", "", "", ""))
        if jid and jid in out_j:
            status = out_j[jid]
            collected = "yes"
        elif jid:
            status = "MISSING (file/node absent on the frozen SHA)"
            collected = "no"
        else:
            status = "NOT RUN (null node id)"
            collected = "n/a"
        if gid in FOREIGN:
            status = FOREIGN[gid][0]
            note = (note + " | " if note else "") + FOREIGN[gid][1]
        # registry membership by test function name
        fn = node.split("::")[-1].split("[")[0] if node else ""
        reg_hit = ""
        for key, gates in reg.items():
            if key.endswith("::" + fn):
                reg_hit = ",".join(gates)
        if not impl:
            impl = "coverage: " + cov.get(node, "(not measured)")
        rows.append({
            "gate_id": gid,
            "group": g.get("group", ""),
            "manifest_status": g.get("status", ""),
            "required_for_release": g.get("required_for_release", True),
            "pytest_node_id": node or "(null)",
            "collected_on_frozen": collected,
            "status_on_frozen_5c505a4": status,
            "candidate_registry_gate": reg_hit,
            "implementation_source": impl,
            "control": control,
            "sensitivity": sens,
            "note": note,
        })
    with open(f"{prefix}.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    # nodes of the four gate files that the manifest does not name
    gate_files = ("tests.test_issue18_audit_regressions", "tests.test_round21_outcome_truth",
                  "tests.test_round22_false_success_loop", "tests.test_round3_coordination_gates")
    named = {g.get("junit_id") for g in man["gates"]}
    orphans = [(nid, oc) for nid, oc in sorted(out_j.items())
               if nid.split("::")[0] in gate_files and nid not in named]
    lines = [
        "# Agent 2 evidence - nodes of the candidate's four gate files that Agent 27's manifest does not name",
        f"# frozen SHA {FROZEN}; source: JUnit XML of the full suite on that SHA",
        f"# gate-file nodes: {sum(1 for n in out_j if n.split('::')[0] in gate_files)}; "
        f"named by the manifest: {sum(1 for n in out_j if n.split('::')[0] in gate_files and n in named)}; "
        f"not named: {len(orphans)}",
        "",
    ]
    for nid, oc in orphans:
        lines.append(f"{oc:12s} {nid}")
    pathlib.Path(f"{prefix}-unnamed-gate-nodes.txt").write_text("\n".join(lines) + "\n")

    # new gate files on the candidate
    extra = ("tests.test_round3_release_gates", "tests.test_canonical_outcome_contract",
             "tests.test_false_success_end_to_end", "tests.test_f10_child_import_attestation")
    lines = ["# Agent 2 evidence - candidate gate files that Agent 27's manifest does not reference at all",
             f"# frozen SHA {FROZEN}", ""]
    for f in extra:
        nodes = [(n, o) for n, o in sorted(out_j.items()) if n.split("::")[0] == f]
        lines.append(f"## {f}: {len(nodes)} nodes; outcomes: "
                     + ", ".join(sorted({o for _, o in nodes})))
        for n, o in nodes:
            lines.append(f"    {o:8s} {n}")
        lines.append("")
    pathlib.Path(f"{prefix}-unreferenced-gate-files.txt").write_text("\n".join(lines) + "\n")
    print(f"rows={len(rows)} unnamed_gate_nodes={len(orphans)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
