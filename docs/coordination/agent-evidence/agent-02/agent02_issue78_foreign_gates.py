#!/usr/bin/env python3
"""Agent 2 (Issue #78, Phase A) - the manifest gates that are NOT in the frozen candidate.

Agent 27's ``docs/ci/gate-manifest.json`` (PR #38) names 19 required gates whose node ids do
not exist on the frozen SHA ``5c505a41``. For each owner branch this script copies the owner's
own test files into a disposable worktree of the frozen SHA, runs exactly the manifest node ids
(plus a few named extras) against the frozen production code, and records exit code, counts and
per-node outcome. The copied files are removed again and the worktree is cleaned after every
entry, so the frozen tree itself is never changed.

Usage:  agent02_issue78_foreign_gates.py <tree> <out.txt> [--only LABEL,...]

Nothing here is CI. A gate that only exists on another branch is reported as
"requirement status on the frozen SHA", never as a gate of the frozen SHA.
"""
from __future__ import annotations

import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET

PY = sys.executable
TIMEOUT = 900

# label -> (git ref, files to copy, pytest node ids, extra commands)
ENTRIES: dict[str, dict] = {
    "A27": {
        "ref": "origin/arena/d5a28be7-arion",
        "files": ["tests/test_ci_reproducibility_contract.py"],
        "nodes": [
            "tests/test_ci_reproducibility_contract.py::test_autonomy_excluded_subsystems_absent_from_arion",
            "tests/test_ci_reproducibility_contract.py::test_filesystem_read_symlink_escape_actively_blocked",
        ],
    },
    "A19": {
        "ref": "origin/arena/10181e62-arion",
        "files": [
            "docs/coordination/agent-evidence/agent-19/test_agent19_autonomy_exclusion.py",
            "docs/coordination/agent-evidence/agent-19/check_agent19_autonomy_exclusion.py",
        ],
        "nodes": [
            "docs/coordination/agent-evidence/agent-19/test_agent19_autonomy_exclusion.py::test_no_excluded_package_or_module_in_arion",
            "docs/coordination/agent-evidence/agent-19/test_agent19_autonomy_exclusion.py::test_no_module_imports_excluded_subsystem",
            "docs/coordination/agent-evidence/agent-19/test_agent19_autonomy_exclusion.py::test_checker_detects_a_planted_package",
            "docs/coordination/agent-evidence/agent-19/test_agent19_autonomy_exclusion.py::test_checker_detects_a_planted_import",
        ],
        "commands": [
            ("checker --root <tree>",
             [PY, "docs/coordination/agent-evidence/agent-19/check_agent19_autonomy_exclusion.py", "--root", "<tree>"]),
        ],
    },
    "A22": {
        "ref": "origin/arena/c1c7c4b5-arion",
        "files": ["tests/test_agent22_http_verification_authority.py"],
        "nodes": [
            "tests/test_agent22_http_verification_authority.py::test_m01b_http200_under_explicit_http_status_ok_succeeds",
            "tests/test_agent22_http_verification_authority.py::test_m08a_missing_status_key_fails_closed_under_schema_keys",
            "tests/test_agent22_http_verification_authority.py::test_m09_unknown_policy_fails_closed_and_emits_verification_failed",
            "tests/test_agent22_http_verification_authority.py::test_m11b_malformed_schema_keys_non_list_fails_closed",
            "tests/test_agent22_http_verification_authority.py::test_m12a_proposer_cannot_override_http_transport_authority",
            "tests/test_agent22_http_verification_authority.py::test_m12b_proposer_cannot_widen_http_status_ok_bounds_to_5xx",
        ],
        "whole_files": ["tests/test_agent22_http_verification_authority.py"],
    },
    "A29": {
        "ref": "origin/arena/b5b8fb28-arion",
        "files": [
            "tests/harness/f10_child_attestation_contract.py",
            "tests/harness/test_f10_child_attestation.py",
            "tests/harness/test_harness_integrity.py",
            "tests/harness/test_pin_harness_integrity.py",
            "tests/harness/test_subprocess_gate_integrity.py",
        ],
        "nodes": [
            "tests/harness/test_subprocess_gate_integrity.py::test_f10_probe_pins_its_crash_point",
            "tests/harness/test_subprocess_gate_integrity.py::test_f10_child_attests_the_tree_it_imported",
            "tests/harness/test_subprocess_gate_integrity.py::test_every_subprocess_gate_is_registered",
        ],
        "stale_nodes": [
            "tests/harness/test_harness_integrity.py::test_issue18_gate_reports_probe_errors_explicitly",
        ],
        "extra_nodes": [
            "tests/harness/test_harness_integrity.py::test_issue18_gate_does_not_absorb_probe_errors_via_decorator",
        ],
        "whole_files": ["tests/harness"],
    },
    # Agent 6's own Round-4 regression file (PR #54 head 3f4c711) - not on the frozen SHA
    "A06R4": {
        "ref": "origin/arena/493ae8e6-arion",
        "files": ["tests/test_round4_reliability_regressions.py"],
        "nodes": [
            "tests/test_round4_reliability_regressions.py::test_r4_verification_schema_rejects_bool_bounds_and_blank_keys",
            "tests/test_round4_reliability_regressions.py::test_r4_http_json_rejects_html_and_truncated_or_error_shaped_body",
            "tests/test_round4_reliability_regressions.py::test_r4_f07b_multirole_approval_retarget_rejected_and_positive_control",
            "tests/test_round4_reliability_regressions.py::test_r4_obs1_conflicting_read_observations_demote_to_unverifiable",
            "tests/test_round4_reliability_regressions.py::test_r4_vauth5_persisted_outcome_may_only_demote_and_mem1_rederives",
            "tests/test_round4_reliability_regressions.py::test_r4_goal9_postcondition_blocks_or_replans_when_external_state_unsatisfied",
            "tests/test_round4_reliability_regressions.py::test_r4_sg01_crash_repro_attests_child_arion_tree",
            "tests/test_round4_reliability_regressions.py::test_r4_agent24_belief_write_boundary_and_prefer_supersedes_avoid",
        ],
    },
    # Agent 19's F07b gate file and its corrected symlink-containment test (round 5)
    "A19F07B": {
        "ref": "origin/arena/10181e62-arion",
        "files": [
            "tests/test_agent19_approval_resource_binding.py",
            ("tests/test_capabilities.py", "tests/test_capabilities_a19.py"),
        ],
        "nodes": [
            "tests/test_agent19_approval_resource_binding.py::test_legitimate_approval_still_executes",
            "tests/test_agent19_approval_resource_binding.py::test_retargeted_destination_is_not_authorised",
            "tests/test_agent19_approval_resource_binding.py::test_operator_sees_every_resource_role",
            "tests/test_agent19_approval_resource_binding.py::test_retargeted_destination_outside_sandbox_still_fails_closed",
        ],
        "runxfail": True,
        "extra_nodes": [
            "tests/test_capabilities_a19.py::test_escape_via_symlink_blocked",
        ],
    },
    # ---- Fresh validators (Issue #78 Phase A): their own suites on the frozen production code ----
    "F03": {
        "ref": "origin/arena/4d945d75-arion",
        "files": ["tests/independent/fresh-03/test_approval_boundary_adversarial.py"],
        "nodes": [],
        "env": {"FRESH03_SOURCE_ROOT": "<tree>"},
        "whole_files": ["tests/independent/fresh-03/test_approval_boundary_adversarial.py"],
    },
    "F04": {
        "ref": "origin/arena/45eee1b0-arion",
        "files": [("docs/coordination/agent-evidence/fresh-agent-04/matrix/fresh04_consistency_matrix.py",
                   "fresh04_consistency_matrix.py")],
        "nodes": [],
        "env": {"F04_EXPECTED_ROOT": "<tree>", "F04_REF_LABEL": "candidate-5c505a4-agent02",
                "F04_MATRIX_OUT": "<tmp>/f04-matrix.json"},
        "whole_files": ["fresh04_consistency_matrix.py"],
    },
    "F05": {
        "ref": "origin/arena/7a576b79-arion",
        "files": [
            "docs/coordination/agent-evidence/fresh-agent-05/test_durability.py",
            "docs/coordination/agent-evidence/fresh-agent-05/test_guarantees.py",
        ],
        "nodes": [],
        "whole_files": ["docs/coordination/agent-evidence/fresh-agent-05/test_durability.py",
                        "docs/coordination/agent-evidence/fresh-agent-05/test_guarantees.py"],
    },
    "F08": {
        "ref": "origin/arena/a7c9d791-arion",
        "files": [("docs/coordination/agent-evidence/fresh-agent-08/test_fresh08_memory_integrity_validation.py",
                   "docs/coordination/agent-evidence/fresh-agent-08/test_fresh08_memory_integrity_validation.py")],
        "nodes": [],
        "env": {"ARION_EXPECT_ROOT": "<tree>"},
        "whole_files": ["docs/coordination/agent-evidence/fresh-agent-08/test_fresh08_memory_integrity_validation.py"],
    },
    "F11": {
        "ref": "origin/arena/5cbf3b71-arion",
        "files": [
            "tests/independent/fresh-agent-11/test_retry_safety_declaration_audit.py",
            "tests/independent/fresh-agent-11/test_retry_safety_runtime.py",
        ],
        "nodes": [],
        "whole_files": ["tests/independent/fresh-agent-11"],
    },
    "F12": {
        "ref": "origin/arena/cf5f5ac2-arion",
        "files": [
            "tests/independent/fresh-12/test_operator_state_approval_api.py",
            "tests/independent/fresh-12/test_operator_state_visibility.py",
        ],
        "nodes": [],
        "whole_files": ["tests/independent/fresh-12"],
    },
    # Agent 25 Round 5 - multi-cycle replay composition (PR #50)
    "A25": {
        "ref": "origin/arena/cfefba98-arion",
        "files": [
            "tests/independent/agent-25/test_agent25_round5_multicycle_replay.py",
            "scripts/agent25_round5_composition.py",
            "scripts/agent25_redteam_repro.py",
        ],
        "nodes": [],
        "env": {"ARION_EXPECT_ROOT": "<tree>",
                "ARION_EXPECT_SHA": "5c505a413de867d485a53ad8d66da5bd097cb9c2"},
        "whole_files": ["tests/independent/agent-25/test_agent25_round5_multicycle_replay.py"],
    },
    "A30": {
        "ref": "origin/arena/6f0ef84a-arion",
        "files": [
            "tests/acceptance/agent30_baseline_probe.py",
            "tests/acceptance/agent30_goal_acceptance.py",
            "tests/acceptance/agent30_issue45_probes.py",
        ],
        "nodes": [],
        "commands": [
            ("agent30_goal_acceptance.py", [PY, "tests/acceptance/agent30_goal_acceptance.py"]),
            ("agent30_issue45_probes.py", [PY, "tests/acceptance/agent30_issue45_probes.py"]),
        ],
        "path_extra": "tests/acceptance",
    },
}


def git(tree: pathlib.Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=str(tree), capture_output=True, text=True)


def copy_from_ref(tree: pathlib.Path, ref: str, rel: str, dest_rel: str | None = None) -> None:
    blob = subprocess.run(["git", "show", f"{ref}:{rel}"], cwd=str(tree), capture_output=True)
    if blob.returncode != 0:
        raise SystemExit(f"cannot read {ref}:{rel}: {blob.stderr.decode()[:200]}")
    dest = tree / (dest_rel or rel)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(blob.stdout)


def junit_outcomes(xml: pathlib.Path) -> list[tuple[str, str, str]]:
    """(node id, outcome, first line of the failure/skip message).

    A strict xfail that passes is written by pytest as <failure message="[XPASS(strict)] ...">;
    it is reported here as XPASS-STRICT (requirement met, marker stale), never as a real failure.
    """
    out: list[tuple[str, str, str]] = []
    if not xml.exists():
        return out
    for tc in ET.parse(xml).getroot().iter("testcase"):
        nid = f"{tc.attrib.get('classname', '')}::{tc.attrib.get('name', '')}"
        msg = ""
        fail_el = tc.find("failure")
        err_el = tc.find("error")
        skip_el = tc.find("skipped")
        if fail_el is not None:
            msg = (fail_el.attrib.get("message", "") or "").strip().splitlines()
            msg = msg[0][:300] if msg else ""
            outcome = "XPASS-STRICT" if "XPASS(strict)" in msg else "FAILED"
        elif err_el is not None:
            msg = (err_el.attrib.get("message", "") or "").strip().splitlines()
            msg = msg[0][:300] if msg else ""
            outcome = "ERROR"
        elif skip_el is not None:
            msg = (skip_el.attrib.get("message", "") or "").strip().splitlines()
            msg = msg[0][:300] if msg else ""
            outcome = "XFAIL" if skip_el.attrib.get("type") == "pytest.xfail" else "SKIPPED"
        else:
            outcome = "PASSED"
        out.append((nid, outcome, msg))
    return out


def run_pytest(tree: pathlib.Path, nodes: list[str], env: dict[str, str], tmp: pathlib.Path,
               tag: str, runxfail: bool = False) -> tuple[int, str, list[tuple[str, str, str]], float]:
    xml = tmp / f"{tag}.xml"
    cmd = [PY, "-m", "pytest", "-q", "-o", "addopts=", "-p", "no:cacheprovider",
           "--tb=line", "-rA", f"--junitxml={xml}"]
    if runxfail:  # report the real outcome of xfail-marked nodes instead of the marker
        cmd.append("--runxfail")
    cmd.extend(nodes)
    t0 = time.time()
    try:
        proc = subprocess.run(cmd, cwd=str(tree), env=env, capture_output=True, text=True,
                              timeout=TIMEOUT)
        rc, text = proc.returncode, proc.stdout + proc.stderr
    except subprocess.TimeoutExpired:
        rc, text = 124, f"TIMEOUT after {TIMEOUT}s"
    elapsed = time.time() - t0
    tail = [ln for ln in text.strip().splitlines() if ln.strip()]
    summary = ""
    for ln in reversed(tail):
        if " in " in ln and ("passed" in ln or "failed" in ln or "error" in ln or "no tests" in ln):
            summary = ln.strip()
            break
    if not summary:
        summary = tail[-1][:160] if tail else "(no output)"
    return rc, summary, junit_outcomes(xml), elapsed


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__, file=sys.stderr)
        return 2
    tree = pathlib.Path(sys.argv[1]).resolve()
    out = pathlib.Path(sys.argv[2])
    only = None
    if "--only" in sys.argv:
        only = set(sys.argv[sys.argv.index("--only") + 1].split(","))
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="a02-fg-"))
    lines: list[str] = []
    lines.append("# Agent 2 evidence - manifest gates that are absent from the frozen candidate, "
                 "executed against the frozen production code (Issue #78 Phase A)")
    lines.append(f"# tree={tree} python={sys.version.split()[0]} pytest invocation: "
                 "`python -m pytest -q -o addopts= -p no:cacheprovider --tb=line -rA --junitxml=<tmp> <node ids>`")
    lines.append("# every file below was copied from the owner's branch into the disposable worktree and removed again")
    lines.append("")
    for label, spec in ENTRIES.items():
        if only and label not in only:
            continue
        ref = spec["ref"]
        head = git(tree, "rev-parse", ref).stdout.strip()
        when = git(tree, "log", "-1", "--format=%cI", ref).stdout.strip()
        lines.append(f"## {label}  ref={ref} head={head} committed={when}")
        copied: list[str] = []
        for item in spec["files"]:
            src, dest = (item, None) if isinstance(item, str) else item
            copy_from_ref(tree, ref, src, dest)
            copied.append(dest or src)
        env = {**os.environ, "PYTHONPATH": str(tree), "NO_COLOR": "1", "PY_COLORS": "0"}
        if spec.get("path_extra"):
            env["PYTHONPATH"] = f"{tree}:{tree / spec['path_extra']}"
        for key, val in spec.get("env", {}).items():  # owner's own attestation variables
            env[key] = val.replace("<tree>", str(tree)).replace("<tmp>", str(tmp))
        if spec["nodes"]:
            rc, summary, outcomes, elapsed = run_pytest(tree, spec["nodes"], env, tmp, f"{label}-manifest",
                                                        runxfail=bool(spec.get("runxfail")))
            lines.append(f"### manifest node ids: exit={rc} elapsed={elapsed:.1f}s :: {summary}")
            for nid, oc, msg in outcomes:
                lines.append(f"    {oc:12s} {nid}" + (f"  :: {msg}" if msg else ""))
            missing = [n for n in spec["nodes"]
                       if not any(n.endswith(o[0].split("::", 1)[-1]) for o in outcomes)]
            for n in missing:
                lines.append(f"    NOT COLLECTED {n}")
        if spec.get("stale_nodes"):
            # run apart from the valid ids: one unknown id makes pytest abort with exit 4
            rc, summary, outcomes, elapsed = run_pytest(tree, spec["stale_nodes"], env, tmp, f"{label}-stale")
            lines.append(f"### stale node ids (expected: not found, exit 4): exit={rc} elapsed={elapsed:.1f}s :: {summary}")
            for nid, oc, msg in outcomes:
                lines.append(f"    {oc:12s} {nid}  :: {msg}")
        if spec.get("extra_nodes"):
            rc, summary, outcomes, elapsed = run_pytest(tree, spec["extra_nodes"], env, tmp, f"{label}-extra")
            lines.append(f"### extra node ids: exit={rc} elapsed={elapsed:.1f}s :: {summary}")
            for nid, oc, msg in outcomes:
                lines.append(f"    {oc:12s} {nid}" + (f"  :: {msg}" if msg else ""))
        for target in spec.get("whole_files", []):
            rc, summary, outcomes, elapsed = run_pytest(tree, [target], env, tmp, f"{label}-whole")
            lines.append(f"### whole path {target}: exit={rc} elapsed={elapsed:.1f}s :: {summary}")
            bad = [(n, o, m) for n, o, m in outcomes if o != "PASSED"]
            for nid, oc, msg in bad:
                lines.append(f"    {oc:12s} {nid}" + (f"  :: {msg}" if msg else ""))
            lines.append(f"    (non-passed nodes listed: {len(bad)} of {len(outcomes)})")
        for name, cmd in spec.get("commands", []):
            real = [tree.as_posix() if c == "<tree>" else c for c in cmd]
            t0 = time.time()
            try:
                proc = subprocess.run(real, cwd=str(tree), env=env, capture_output=True,
                                      text=True, timeout=TIMEOUT)
                rc, text = proc.returncode, proc.stdout + proc.stderr
            except subprocess.TimeoutExpired:
                rc, text = 124, f"TIMEOUT after {TIMEOUT}s"
            elapsed = time.time() - t0
            lines.append(f"### command {name}: exit={rc} elapsed={elapsed:.1f}s")
            for ln in text.strip().splitlines()[-40:]:
                lines.append(f"    | {ln[:300]}")
        # remove every copied file, then clean untracked leftovers
        for rel in copied:
            p = tree / rel
            if p.exists():
                p.unlink()
            parent = p.parent
            while parent != tree and parent.is_dir() and not any(parent.iterdir()):
                parent.rmdir()
                parent = parent.parent
        for d in ("tests/harness", "tests/acceptance", "docs/coordination/agent-evidence/agent-19"):
            p = tree / d
            if p.is_dir() and not any(p.iterdir()):
                p.rmdir()
        git(tree, "clean", "-fdq", "--", "tests", "docs/coordination/agent-evidence/agent-19")
        dirty = git(tree, "status", "--short").stdout.strip()
        lines.append(f"### worktree after cleanup: {'CLEAN' if not dirty else 'DIRTY ' + dirty[:200]}")
        lines.append("")
        print(f"{label} done", flush=True)
    out.write_text("\n".join(lines) + "\n")
    shutil.rmtree(tmp, ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
