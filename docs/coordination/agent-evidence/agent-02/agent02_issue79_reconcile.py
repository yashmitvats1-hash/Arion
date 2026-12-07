#!/usr/bin/env python3
"""Agent 2 (Issue #79) - release-requirement reconciliation and corrected gate inventory
for one exact working SHA.

Issue #79 section 2 (P1, "Harness, manifest and CI integrity"): "Reconcile every release
requirement to exact current node IDs and source files. Correct the 87-gate inventory,
missing/stale nodes, absent test_ci_reproducibility_contract.py, 3 current skip IDs, and
xfail/empty-param handling."

Inputs (all for ONE SHA; nothing is pooled across SHAs or environments):
  <tree>                 worktree at the working SHA (81c013cc6d18ae88edec17097fba107dc55cf2d2)
  <junit.xml>            JUnit of the full suite on that SHA in the declared mode
  <gate-manifest.json>   Agent 27's manifest file (PR #38), read-only
  <mode-label>           e.g. "A-clean" (recorded in every output row)
  <out-prefix>           writes
      <prefix>-manifest-rows.csv       one row per manifest gate (214 at fa2a556): exact current node id,
                                       presence in the tree, testpaths membership, collection,
                                       outcome, registry membership, proposed correction
      <prefix>-gate-inventory.csv      every node of the nine gate files (220): node id, file,
                                       outcome, manifest gate, registry gate, role, basis,
                                       requirement text, proposed gate id / group
      <prefix>-skip-xfail.txt          the exact skip node ids and reasons, xfail markers,
                                       empty-parameter and false-skip handling
      <prefix>-proposed-manifest.json  PROPOSAL for Agent 27 (never applied to docs/ci/*):
                                       corrected rows + proposed new rows + provenance fields

  [<manifest-sha>]       optional 40-hex commit of Agent 27's branch that contains the manifest
                         (recorded as provenance; the file's sha256 is always recorded)

This tool writes only into Agent 2's evidence namespace. It edits no manifest, no test,
no production file.
"""
from __future__ import annotations

import ast
import csv
import hashlib
import json
import pathlib
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

WORKING_SHA = "81c013cc6d18ae88edec17097fba107dc55cf2d2"
PIN_SHA = "5c505a413de867d485a53ad8d66da5bd097cb9c2"
MANIFEST_SHA = "unknown"  # set from argv[6] when given

# the nine gate files of the working SHA: four that the manifest references, four candidate gate
# files it does not reference at all, and the round-5 retry-declaration file added by 958511d
GATE_FILES: dict[str, dict[str, str]] = {
    "tests/test_issue18_audit_regressions.py": {"group": "issue18_fixed", "prefix": "I18"},
    "tests/test_round21_outcome_truth.py": {"group": "round21_outcome_truth", "prefix": "R21"},
    "tests/test_round22_false_success_loop.py": {"group": "round22_false_success", "prefix": "R22"},
    "tests/test_round3_coordination_gates.py": {"group": "round3_coordination", "prefix": "R3"},
    "tests/test_round3_release_gates.py": {"group": "round3_release_gates", "prefix": "R3R"},
    "tests/test_canonical_outcome_contract.py": {"group": "canonical_outcome_contract", "prefix": "COC"},
    "tests/test_false_success_end_to_end.py": {"group": "false_success_end_to_end", "prefix": "FSE"},
    "tests/test_f10_child_import_attestation.py": {"group": "f10_child_import_attestation", "prefix": "F10A"},
    "tests/test_round5_retry_declaration_gates.py": {"group": "round5_retry_declaration", "prefix": "R5RD"},
}

# manifest rows that are not in the candidate tree: requirement status on the WORKING SHA,
# measured by agent02_issue79_foreign_gates.py (owner file copied into a disposable worktree).
# gate_id -> (status, proposed_status, proposed_node_id, proposed_source_sha, evidence)
FOREIGN: dict[str, tuple[str, str, str, str, str]] = {
    "A27-AUTONOMY-EXCL": (
        "ABSENT on the working SHA; PASSES as an overlay (not a gate of this SHA)",
        "absent_on_working_sha__portable_only_with_full_ci_overlay",
        "",
        "fa2a55695f14c81baceea2d2fbab5da9c5d20b34",
        "tests/test_ci_reproducibility_contract.py does not exist at 81c013c, so the node is NOT "
        "COLLECTED there. Copied alone from PR #38 d635a517 it is not even importable (ImportError: "
        "cannot import name 'ci_check_junit_gates' from 'scripts'). Copied TOGETHER with its own "
        "overlay from fa2a556 (scripts/ci_{check_junit_gates,platform_guard,run_focused_suites,"
        "verify_subprocess_gates}.py, requirements-dev.lock, docs/ci/{ci.yml,gate-manifest.json}) it "
        "passes on the working SHA's production code: whole file 25 passed / 0 failed, exit 0"),
    "A27-SYMLINK-ACTIVE": (
        "ABSENT on the working SHA; PASSES as an overlay (not a gate of this SHA)",
        "absent_on_working_sha__portable_only_with_full_ci_overlay",
        "",
        "fa2a55695f14c81baceea2d2fbab5da9c5d20b34",
        "same file and same overlay; this node is the active symlink-escape check and it PASSES with "
        "the overlay, while the working SHA's own tests/test_capabilities.py::"
        "test_escape_via_symlink_blocked still false-skips (FileExistsError from the pre-created link "
        "target is caught as 'symlinks not supported on this platform'). The two must not be counted "
        "as the same requirement: one is a skip of the candidate, the other is a foreign overlay"),
    "A19-AUTONOMY-PKG": (
        "PASS (owner file copied in; outside testpaths)",
        "absent_on_working_sha__ported_file_passes_outside_testpaths",
        "tests/independent/agent-19/test_agent19_autonomy_exclusion.py::test_no_excluded_package_or_module_in_arion",
        "f822a5e82f8ad4c4cc60bde8e37d0c738eeab243",
        "4/4 A19 autonomy nodes pass on the working SHA and the owner checker exits 0; the node path "
        "must move under tests/ (or the CI invocation must name it) before a default run collects it"),
    "A19-AUTONOMY-IMP": (
        "PASS (owner file copied in; outside testpaths)",
        "absent_on_working_sha__ported_file_passes_outside_testpaths",
        "tests/independent/agent-19/test_agent19_autonomy_exclusion.py::test_no_module_imports_excluded_subsystem",
        "f822a5e82f8ad4c4cc60bde8e37d0c738eeab243",
        ""),
    "A19-AUTONOMY-PLANTED-PKG": (
        "PASS (owner file copied in; outside testpaths)",
        "absent_on_working_sha__ported_file_passes_outside_testpaths",
        "tests/independent/agent-19/test_agent19_autonomy_exclusion.py::test_checker_detects_a_planted_package",
        "f822a5e82f8ad4c4cc60bde8e37d0c738eeab243",
        ""),
    "A19-AUTONOMY-PLANTED-IMP": (
        "PASS (owner file copied in; outside testpaths)",
        "absent_on_working_sha__ported_file_passes_outside_testpaths",
        "tests/independent/agent-19/test_agent19_autonomy_exclusion.py::test_checker_detects_a_planted_import",
        "f822a5e82f8ad4c4cc60bde8e37d0c738eeab243",
        ""),
    "A19-F07B-RESOURCE-APPROVAL": (
        "FAIL (partially met; no node id in the manifest)",
        "no_node_id__requirement_partially_met",
        "tests/test_agent19_approval_resource_binding.py::test_operator_sees_every_resource_role "
        "(+ ::test_retargeted_destination_is_not_authorised as an ordinary test once the marker is deleted)",
        "f822a5e82f8ad4c4cc60bde8e37d0c738eeab243",
        "on the working SHA with --runxfail: test_retargeted_destination_is_not_authorised PASSES "
        "(F07 params_digest binds every value, so it would be a strict XPASS if ported unchanged), "
        "test_operator_sees_every_resource_role FAILS ('ApprovalRequest has no resources'); Fresh-03 "
        "r01-r05 (role reorder/promotion/demotion with unchanged values) still execute under a stale "
        "approval; ApprovalRequest.resources exists only on PR #54 3f4c711"),
    "A22-M01B-HTTP200": (
        "PASS (owner file copied in; ordinary test at the owner head)",
        "absent_on_working_sha__ported_file_passes",
        "",
        "324faaa94f30e847d2f7a89a9738e7bae404169b",
        "PR #57 head 324faaa removed all 16 strict-xfail markers; all six A22 manifest nodes pass as "
        "ordinary tests on the working SHA. Seven other nodes of the same file are ordinary failures "
        "(m02a, m02b, m04d, m07a, m07c, m13[err_obs1], m13[err_obs2])"),
    "A22-M08A-MISSING-STATUS": ("PASS (owner file copied in; ordinary test at the owner head)",
                                "absent_on_working_sha__ported_file_passes", "",
                                "324faaa94f30e847d2f7a89a9738e7bae404169b", ""),
    "A22-M09-UNKNOWN-POLICY": ("PASS (owner file copied in; ordinary test at the owner head)",
                               "absent_on_working_sha__ported_file_passes", "",
                               "324faaa94f30e847d2f7a89a9738e7bae404169b", ""),
    "A22-M11B-SCHEMA-NON-LIST": ("PASS (owner file copied in; ordinary test at the owner head)",
                                 "absent_on_working_sha__ported_file_passes", "",
                                 "324faaa94f30e847d2f7a89a9738e7bae404169b", ""),
    "A22-M12A-NO-OVERRIDE": ("PASS (owner file copied in; ordinary test at the owner head)",
                             "absent_on_working_sha__ported_file_passes", "",
                             "324faaa94f30e847d2f7a89a9738e7bae404169b", ""),
    "A22-M12B-NO-WIDEN-5XX": ("PASS (owner file copied in; ordinary test at the owner head)",
                              "absent_on_working_sha__ported_file_passes", "",
                              "324faaa94f30e847d2f7a89a9738e7bae404169b", ""),
    "A29-SG-F10-CRASH-PIN": ("FAIL (owner file copied in)",
                             "absent_on_working_sha__ported_file_fails", "",
                             "bec39592bda67c0ffe0ccdee8216439d09c2ddc0",
                             "AssertionError: F10 does not pin the exact crash exit code"),
    "A29-SG-F10-CHILD-ATTEST": ("PASS (owner file copied in)",
                                "absent_on_working_sha__ported_file_passes", "",
                                "bec39592bda67c0ffe0ccdee8216439d09c2ddc0",
                                "passes on the working SHA at PR #59 head bec3959 (mode A: no install). "
                                "It does NOT cover the editable-install case: in mode B "
                                "(pip install -e of the 81c013c export) the candidate's own "
                                "tests/test_f10_child_import_attestation.py::"
                                "test_f10_standalone_script_that_cannot_import_fails_loudly FAILS"),
    "A29-SG-REGISTERED": ("FAIL (owner file copied in)",
                          "absent_on_working_sha__ported_file_fails", "",
                          "bec39592bda67c0ffe0ccdee8216439d09c2ddc0",
                          "AssertionError: unreviewed subprocess gates: 12 files, including "
                          "tests/test_round5_retry_declaration_gates.py added by 958511d and "
                          "tests/test_f10_child_import_attestation.py"),
    "A29-SG-ISSUE18-ERRORS": (
        "FAIL (stale node id; the renamed node fails)",
        "stale_node_id__renamed_node_fails_on_working_sha",
        "tests/harness/test_harness_integrity.py::test_issue18_gate_does_not_absorb_probe_errors_via_decorator",
        "bec39592bda67c0ffe0ccdee8216439d09c2ddc0",
        "the 59-row manifest named test_issue18_gate_reports_probe_errors_explicitly (exit 4, not "
        "found at bec3959); the 214-row manifest at fa2a556 names "
        "test_issue18_gate_does_not_absorb_probe_errors_via_decorator, which FAILS on the working SHA "
        "because tests/test_issue18_audit_regressions.py:87 still carries the absorbing "
        "@pytest.mark.xfail(strict=True) on a function whose parameter set is empty"),
    "A30-GOAL-ACCEPTANCE": ("FAIL (no node id; standalone runner)", "no_node_id__runner_fails", "",
                            "63283f63dfa7385fb134dc3a13c0788ce86a1696",
                            "exit 1 on the working SHA: 12 cases, behavior_checks_passed 9, "
                            "claim_mismatch_count 1, false_success_count 0, harness_errors 0, "
                            "oracle_self_checks_passed true, behavioral_acceptance_pass false; "
                            "failing behavior checks A08-http-500, A12-repeat-after-denial, "
                            "A16-wrong-database-row"),
    "A30-ISSUE45-PROBES": ("FAIL (no node id; standalone runner)", "no_node_id__runner_fails", "",
                           "63283f63dfa7385fb134dc3a13c0788ce86a1696",
                           "exit 1 on the working SHA: 4 cases, behavior_checks_passed 3, "
                           "false_success_count 1 (A17-unverified-read-observation), "
                           "typed_public_report_available false"),
}


def git(tree: pathlib.Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=str(tree), capture_output=True, text=True).stdout.strip()


def junit(xml: pathlib.Path) -> tuple[dict[str, str], dict[str, str], dict[str, str]]:
    """junit_id -> outcome; junit_id -> skip/failure message; junit_id -> classname."""
    res: dict[str, str] = {}
    msg: dict[str, str] = {}
    cls: dict[str, str] = {}
    for tc in ET.parse(xml).getroot().iter("testcase"):
        nid = f"{tc.attrib.get('classname', '')}::{tc.attrib.get('name', '')}"
        cls[nid] = tc.attrib.get("classname", "")
        fail = tc.find("failure")
        err = tc.find("error")
        skip = tc.find("skipped")
        if fail is not None:
            m = fail.attrib.get("message", "") or ""
            res[nid] = "XPASS-STRICT" if "XPASS(strict)" in m else "FAILED"
            msg[nid] = m.strip().splitlines()[0][:240] if m.strip() else ""
        elif err is not None:
            res[nid] = "ERROR"
            m = err.attrib.get("message", "") or ""
            msg[nid] = m.strip().splitlines()[0][:240] if m.strip() else ""
        elif skip is not None:
            res[nid] = "XFAIL" if skip.attrib.get("type") == "pytest.xfail" else "SKIPPED"
            m = skip.attrib.get("message", "") or ""
            msg[nid] = m.strip().splitlines()[0][:240] if m.strip() else ""
        else:
            res[nid] = "PASSED"
    return res, msg, cls


def module_ast(tree: pathlib.Path, rel: str) -> ast.Module:
    return ast.parse((tree / rel).read_text())


def registries(tree: pathlib.Path) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    """function name -> gate ids (FIXED/CANDIDATE registries); file -> unfixed gate tuple."""
    by_func: dict[str, list[str]] = {}
    unfixed: dict[str, list[str]] = {}
    for rel in GATE_FILES:
        mod = module_ast(tree, rel)
        for node in mod.body:
            targets = []
            value = None
            if isinstance(node, ast.Assign):
                targets = [t for t in node.targets if isinstance(t, ast.Name)]
                value = node.value
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                targets = [node.target]
                value = node.value
            for t in targets:
                if value is None:
                    continue
                if t.id.endswith("_FIXED_GATES") and isinstance(value, ast.Dict):
                    for k, v in zip(value.keys, value.values):
                        try:
                            gate = ast.literal_eval(k)
                            tests = ast.literal_eval(v)
                        except Exception:
                            continue
                        for name in tests:
                            by_func.setdefault(f"{rel}::{name}", []).append(gate)
                elif t.id.endswith("_UNFIXED_GATES"):
                    try:
                        unfixed[rel] = list(ast.literal_eval(value))
                    except Exception:
                        unfixed[rel] = ["<unparsed>"]
    return by_func, unfixed


def issue18_params(tree: pathlib.Path) -> dict[str, tuple[str, str]]:
    """node id suffix -> (finding, invariant) for tests/test_issue18_audit_regressions.py."""
    out: dict[str, tuple[str, str]] = {}
    mod = module_ast(tree, "tests/test_issue18_audit_regressions.py")
    for node in mod.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in ("FIXED_GATES", "UNFIXED_GATES")
                                                for t in node.targets):
            if not isinstance(node.value, ast.List):
                continue
            for el in node.value.elts:
                if not isinstance(el, ast.Call):
                    continue
                args = []
                for a in el.args:
                    try:
                        args.append(ast.literal_eval(a))
                    except Exception:
                        args.append("")
                ident = ""
                for kw in el.keywords:
                    if kw.arg == "id":
                        try:
                            ident = ast.literal_eval(kw.value)
                        except Exception:
                            ident = ""
                if len(args) >= 3 and ident:
                    out[ident] = (str(args[1]), str(args[2]))
    return out


def docstrings(tree: pathlib.Path, rel: str) -> dict[str, str]:
    out: dict[str, str] = {}
    mod = module_ast(tree, rel)
    for node in ast.walk(mod):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
            doc = ast.get_docstring(node) or ""
            first = next((ln.strip() for ln in doc.splitlines() if ln.strip()), "")
            out[node.name] = first[:300]
    return out


def functions(tree: pathlib.Path, rel: str) -> set[str]:
    mod = module_ast(tree, rel)
    return {n.name for n in ast.walk(mod)
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test_")}


def slug(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-").upper()


def main() -> int:
    tree, xml, manifest, mode, prefix = (pathlib.Path(a) for a in sys.argv[1:6])
    global MANIFEST_SHA
    if len(sys.argv) > 6 and re.fullmatch(r"[0-9a-f]{40}", sys.argv[6]):
        MANIFEST_SHA = sys.argv[6]
    prefix = str(prefix)
    mode = str(mode)
    manifest_sha256 = hashlib.sha256(manifest.read_bytes()).hexdigest()
    man = json.loads(manifest.read_text())
    out_j, out_msg, out_cls = junit(xml)
    reg, unfixed = registries(tree)
    i18 = issue18_params(tree)
    tree_sha = git(tree, "rev-parse", "HEAD")
    if tree_sha != WORKING_SHA:
        print(f"ABORT: tree at {tree_sha}, expected {WORKING_SHA}", file=sys.stderr)
        return 3

    # ---------------------------------------------------------------- manifest rows
    rows = []
    named_junit: dict[str, str] = {}
    for g in man["gates"]:
        gid = g["gate_id"]
        node = g.get("pytest_node_id") or ""
        jid = g.get("junit_id") or ""
        file_rel = node.split("::")[0] if node else ""
        fn = node.split("::")[-1].split("[")[0] if node else ""
        file_in_tree = bool(file_rel) and (tree / file_rel).is_file()
        node_in_tree = file_in_tree and fn in functions(tree, file_rel)
        inside = file_rel.startswith("tests/")
        collected = bool(jid) and jid in out_j
        outcome = out_j.get(jid, "NOT COLLECTED" if jid else "n/a (null node id)")
        if jid:
            named_junit[jid] = gid
        reg_hit = ",".join(reg.get(f"{file_rel}::{fn}", []))
        if gid in FOREIGN:
            status, prop_status, prop_node, prop_sha, evidence = FOREIGN[gid]
        else:
            status = outcome
            prop_status = ("present_and_passing_on_working_sha" if collected and outcome == "PASSED"
                           else "check")
            prop_node = ""
            prop_sha = ""
            evidence = ""
        rows.append({
            "gate_id": gid,
            "group": g.get("group", ""),
            "manifest_status": g.get("status", ""),
            "required_for_release": g.get("required_for_release", True),
            "manifest_pytest_node_id": node or "(null)",
            "manifest_junit_id": jid or "(null)",
            "manifest_source_sha": g.get("source_sha", ""),
            "file_in_working_tree": "yes" if file_in_tree else "no",
            "node_in_working_tree": "yes" if node_in_tree else "no",
            "inside_testpaths": "yes" if inside else ("no" if node else "n/a"),
            "collected_in_mode": "yes" if collected else ("no" if jid else "n/a"),
            "outcome_on_working_sha": outcome,
            "requirement_status_on_working_sha": status,
            "candidate_registry_gate": reg_hit,
            "proposed_status": prop_status,
            "proposed_node_id": prop_node,
            "proposed_source_sha": prop_sha,
            "measured_on_sha": WORKING_SHA,
            "measured_mode": mode,
            "evidence": evidence,
        })
    with open(f"{prefix}-manifest-rows.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    # ---------------------------------------------------------------- gate inventory
    inv = []
    for rel, meta in GATE_FILES.items():
        docs = docstrings(tree, rel)
        modname = rel.replace("/", ".")[:-3]
        nodes = sorted(n for n in out_j if out_cls.get(n) == modname)
        for nid in nodes:
            name = nid.split("::", 1)[1]
            fn, _, param = name.partition("[")
            param = param[:-1] if param.endswith("]") else param
            node_id = f"{rel}::{name}"
            gate = named_junit.get(nid, "")
            reg_hit = ",".join(reg.get(f"{rel}::{fn}", []))
            if "control" in fn:
                role, basis = "control", "control"
            elif fn in ("test_every_registered_gate_has_a_strict_xfail_test",
                        "test_every_required_case_has_a_permanent_test"):
                role, basis = "registry-integrity", "registry-integrity"
            elif param == "NOTSET":
                role, basis = "empty-parameter-set", "empty-parameter-set"
            elif reg_hit or fn == "test_issue18_fixed_invariant":
                role, basis = "gate", "registry"
            else:
                role, basis = "gate", "ordinary-regression-in-gate-file"
            requirement = docs.get(fn, "")
            if rel == "tests/test_issue18_audit_regressions.py" and param in i18:
                finding, invariant = i18[param]
                requirement = f"{finding}: {invariant}"
                reg_hit = reg_hit or finding
            if not requirement:
                requirement = f"(no docstring) {fn}" + (f"[{param}]" if param else "")
            # sibling parameters of the same function are the mechanical control relation
            siblings = [n.split("::", 1)[1] for n in nodes
                        if n.split("::", 1)[1].partition("[")[0] == fn and n != nid]
            control = ""
            if role == "control":
                control = "control node (must pass for the gate to mean anything)"
            elif siblings:
                control = "sibling parameters: " + "; ".join(siblings[:6]) + (" ..." if len(siblings) > 6 else "")
            elif param in ("True", "False", "mem-on", "mem-off"):
                control = "paired parameter not collected in this file"
            proposed_id = ""
            if not gate:
                proposed_id = f"{meta['prefix']}-{slug(fn.removeprefix('test_'))}"
                if param:
                    proposed_id += f"-{slug(param)}"
            inv.append({
                "node_id": node_id,
                "junit_id": nid,
                "file": rel,
                "function": fn,
                "parameter": param,
                "outcome_on_working_sha": out_j[nid],
                "manifest_gate_id": gate,
                "candidate_registry_gate": reg_hit,
                "role": role,
                "basis": basis,
                "requirement": requirement,
                "control": control,
                "proposed_gate_id": proposed_id,
                "proposed_group": meta["group"] if not gate else "",
                "required_for_release_proposal": True,
                "measured_on_sha": WORKING_SHA,
                "measured_mode": mode,
            })
    with open(f"{prefix}-gate-inventory.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(inv[0].keys()))
        w.writeheader()
        w.writerows(inv)

    # ---------------------------------------------------------------- skip / xfail
    skips = [(n, out_msg.get(n, "")) for n in sorted(out_j) if out_j[n] in ("SKIPPED", "XFAIL")]
    xfail_markers = []
    for p in sorted((tree / "tests").rglob("*.py")):
        for i, ln in enumerate(p.read_text().splitlines(), 1):
            if "pytest.mark.xfail" in ln or "pytest.xfail(" in ln:
                xfail_markers.append(f"{p.relative_to(tree)}:{i}: {ln.strip()[:150]}")
    i18_mod = module_ast(tree, "tests/test_issue18_audit_regressions.py")
    unfixed_i18 = None
    for node in i18_mod.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "UNFIXED_GATES"
                                                for t in node.targets):
            unfixed_i18 = ast.literal_eval(node.value)
    lines = [
        "# Agent 2 evidence (Issue #79) - skip, xfail and empty-parameter handling on the working SHA",
        f"# working SHA {WORKING_SHA}; JUnit mode {mode}; tree {tree}",
        f"# counts in this JUnit: {len(out_j)} nodes; "
        + ", ".join(f"{k}={sum(1 for v in out_j.values() if v == k)}" for k in sorted(set(out_j.values()))),
        "",
        "## skip / xfail node ids in this run (exact)",
    ]
    for n, m in skips:
        lines.append(f"    {out_j[n]:8s} {n.replace('.', '/', n.count('.') - 1) if False else n}  :: {m}")
    lines += [
        "",
        "## xfail markers present in tests/ of the working SHA (source lines)",
    ]
    lines += [f"    {x}" for x in xfail_markers] or ["    (none)"]
    lines += [
        "",
        "## empty-parameter and unfixed-gate registries",
        f"    tests/test_issue18_audit_regressions.py UNFIXED_GATES = {unfixed_i18!r} "
        "-> test_issue18_desired_invariant has an EMPTY parameter set and is reported as one SKIPPED "
        "node test_issue18_desired_invariant[NOTSET]; the same function carries "
        "@pytest.mark.xfail(strict=True) (line 87), so the only strict-xfail marker of the tree sits on "
        "a test that never executes",
    ]
    for rel, val in sorted(unfixed.items()):
        lines.append(f"    {rel} *_UNFIXED_GATES = {val!r}")
    lines += [
        "",
        "## conditional skip sites in tests/ of the working SHA (not all triggered)",
    ]
    for p in sorted((tree / "tests").rglob("*.py")):
        for i, ln in enumerate(p.read_text().splitlines(), 1):
            if "pytest.skip(" in ln or "pytest.mark.skip" in ln:
                lines.append(f"    {p.relative_to(tree)}:{i}: {ln.strip()[:140]}")
    pathlib.Path(f"{prefix}-skip-xfail.txt").write_text("\n".join(lines) + "\n")

    # ---------------------------------------------------------------- proposed manifest
    proposed_rows = []
    for r in rows:
        g = next(x for x in man["gates"] if x["gate_id"] == r["gate_id"])
        new = dict(g)
        new["proposed_status"] = r["proposed_status"]
        if r["proposed_node_id"]:
            new["proposed_pytest_node_id"] = r["proposed_node_id"]
        if r["proposed_source_sha"]:
            new["proposed_source_sha"] = r["proposed_source_sha"]
        new["measured_on_sha"] = WORKING_SHA
        new["measured_mode"] = mode
        new["measured_outcome"] = r["outcome_on_working_sha"]
        new["requirement_status_on_working_sha"] = r["requirement_status_on_working_sha"]
        new["file_in_working_tree"] = r["file_in_working_tree"]
        new["inside_testpaths"] = r["inside_testpaths"]
        proposed_rows.append(new)
    new_rows = []
    for r in inv:
        if r["manifest_gate_id"] or r["role"] == "empty-parameter-set":
            continue
        jid = r["junit_id"]
        new_rows.append({
            "gate_id": r["proposed_gate_id"],
            "group": r["proposed_group"],
            "status": "proposed_by_agent2__unnamed_gate_node",
            "required_for_release": True,
            "pytest_node_id": r["node_id"],
            "junit_id": jid,
            "role": r["role"],
            "basis": r["basis"],
            "requirement": r["requirement"],
            "control": r["control"],
            "candidate_registry_gate": r["candidate_registry_gate"],
            "measured_on_sha": WORKING_SHA,
            "measured_mode": mode,
            "measured_outcome": r["outcome_on_working_sha"],
        })
    proposal = {
        "schema_version": "1.1-proposal (not applied)",
        "status": "PROPOSAL for Agent 27 (manifest owner). Agent 2 did not edit docs/ci/gate-manifest.json.",
        "generated_by": "Agent 2 - release-gate traceability (report and evidence only)",
        "generated_from_sha": WORKING_SHA,
        "generated_from_trees": {
            "commit": git(tree, "rev-parse", "HEAD^{tree}"),
            "arion": git(tree, "rev-parse", "HEAD:arion"),
            "tests": git(tree, "rev-parse", "HEAD:tests"),
        },
        "frozen_baseline": PIN_SHA,
        "base_manifest": {"owner": man.get("owner"), "source_pr": 38, "source_sha": MANIFEST_SHA,
                          "file_sha256": manifest_sha256,
                          "schema_version": man.get("schema_version"), "generated_date": man.get("generated_date"),
                          "rows": len(man["gates"]), "inventory_note": man.get("inventory_note")},
        "reference_heads": {
            "main": git(tree, "rev-parse", "origin/main"),
            "frozen_baseline": PIN_SHA,
            "working_sha_measured": WORKING_SHA,
            "pr38_agent27": MANIFEST_SHA,
            "pr58_agent19": "f822a5e82f8ad4c4cc60bde8e37d0c738eeab243",
            "pr57_agent22": "324faaa94f30e847d2f7a89a9738e7bae404169b",
            "pr59_agent29": "bec39592bda67c0ffe0ccdee8216439d09c2ddc0",
            "pr52_agent30": "63283f63dfa7385fb134dc3a13c0788ce86a1696",
        },
        "sole_release_allowed_skip": man.get("sole_release_allowed_skip"),
        "forbidden_release_patterns": man.get("forbidden_release_patterns"),
        "skip_policy_note": (
            "the base manifest declares sole_release_allowed_skip and forbidden_release_patterns, but "
            "scripts/ci_check_junit_gates.py reads only `gates`: sole_release_allowed_skip is duplicated "
            "as the module constant SOLE_RELEASE_ALLOWED_SKIP and forbidden_release_patterns is never "
            "read. Strict mode rejects every --allow-skip other than that constant and rejects empty "
            "parameter sets, so today's two forbidden patterns are blocked by hardcoded logic; a later "
            "manifest change would not reach the checker. On the working SHA the three skip node ids "
            f"are the ones in {prefix}-skip-xfail.txt."),
        "skip_handling_proposals": [
            {
                "node_id": "tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant[NOTSET]",
                "problem": ("UNFIXED_GATES is empty, so the parametrised test has an empty parameter set; "
                            "pytest reports one skipped node, and the function carries the tree's only "
                            "@pytest.mark.xfail(strict=True) (line 87). A skip is not a pass and the "
                            "strict xfail marker sits on a test that never executes."),
                "proposal": ("delete the parametrisation together with UNFIXED_GATES, or replace it by an "
                             "ordinary test asserting UNFIXED_GATES == [] and that no xfail marker "
                             "remains (test_every_registered_gate_has_a_strict_xfail_test already "
                             "asserts the latter). Do not list this node as a gate row; keep it in "
                             "forbidden_release_patterns only until it no longer exists."),
                "owner": "Agent 29 (shared-test file) under Agent 1 path-level approval; Agent 2 proposes only",
            },
            {
                "node_id": "tests/test_capabilities.py::test_escape_via_symlink_blocked",
                "problem": ("false skip: the fixture pre-creates the link target, the FileExistsError is "
                            "caught and reported as 'symlinks not supported on this platform'. Agent 19's "
                            "copy of the same test passes on this platform, and Agent 27's overlay node "
                            "test_filesystem_read_symlink_escape_actively_blocked passes too."),
                "proposal": ("fresh symlink name, assert is_symlink(), real escape-rejection assertion; "
                             "then remove the node from forbidden_release_patterns."),
                "owner": "Agent 29 under Agent 1 path-level approval (Issue #79 section 3 names the "
                         "permitted change)",
            },
            {
                "node_id": "tests/smoke/test_live_provider.py::test_live_provider_full_path",
                "problem": "environmental skip; the only skip the manifest allows for release.",
                "proposal": ("keep as the sole allowed skip; the checker must take the value from the "
                             "manifest instead of a constant."),
                "owner": "Agent 27",
            },
        ],
        "result_fields_required": ["command", "exit_code", "environment", "collected", "passed", "failed",
                                  "skipped", "xfailed", "evidence_path", "measured_on_sha", "measured_mode"],
        "gates": proposed_rows,
        "proposed_new_rows": new_rows,
        "counts": {
            "base_rows": len(proposed_rows),
            "base_rows_present_and_passing_in_mode": sum(1 for r in rows if r["proposed_status"] == "present_and_passing_on_working_sha"),
            "proposed_new_rows": len(new_rows),
            "gate_file_nodes": len(inv),
        },
    }
    pathlib.Path(f"{prefix}-proposed-manifest.json").write_text(json.dumps(proposal, indent=2) + "\n")

    print(json.dumps({
        "manifest_rows": len(rows),
        "present_and_passing": sum(1 for r in rows if r["proposed_status"] == "present_and_passing_on_working_sha"),
        "base_manifest_sha": MANIFEST_SHA,
        "base_manifest_sha256": manifest_sha256,
        "foreign_rows": len(FOREIGN),
        "gate_file_nodes": len(inv),
        "named_by_manifest": sum(1 for r in inv if r["manifest_gate_id"]),
        "unnamed": sum(1 for r in inv if not r["manifest_gate_id"]),
        "by_file": {rel: sum(1 for r in inv if r["file"] == rel) for rel in GATE_FILES},
        "skips": [n for n, _ in skips],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
