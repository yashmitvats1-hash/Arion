#!/usr/bin/env python3
"""Agent 2 (Issue #79) - owner-lane suites executed against one exact working SHA.

Issue #79 section 4 ("Independent check - no premature freeze"): validators re-run their owned
tests against the same working SHA while it is still being assembled, quote the measured SHA,
and identify failures, controls and cross-suite compatibility.

This script copies each owner's OWN test files from a PINNED owner commit into a disposable
worktree of the working SHA (or into a throw-away directory outside the tree for suites that
must not see a conftest), runs them against the working SHA's production code, and records
exit code, counts and per-node outcome. Every copied file is removed again and the worktree is
verified clean after each entry, so the working tree itself is never changed.

Usage:  agent02_issue79_foreign_gates.py <tree> <out.txt> [--only LABEL,...] [--artifact-dir DIR]

Nothing here is CI. A gate that only exists on another branch is reported as "requirement
status on the working SHA", never as a gate of the working SHA.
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
TIMEOUT = 1500
WORKING_SHA = "81c013cc6d18ae88edec17097fba107dc55cf2d2"
PIN_SHA = "5c505a413de867d485a53ad8d66da5bd097cb9c2"

# label -> spec.  `ref` is a pinned 40-hex owner commit (never a moving branch name).
ENTRIES: dict[str, dict] = {
    # ------------------------------------------------------------------ P0 replay / retry
    "A25": {
        "ref": "896db6d3449071180542861077714a4dfeb6fb61",
        "lane": "P0 replay of completed external effects (Agent 25, PR #50)",
        "files": [
            "tests/independent/agent-25/test_agent25_round5_multicycle_replay.py",
            "scripts/agent25_round5_composition.py",
            "scripts/agent25_redteam_repro.py",
        ],
        "nodes": [],
        "env": {"ARION_EXPECT_ROOT": "<tree>", "ARION_EXPECT_SHA": WORKING_SHA},
        "whole_files": ["tests/independent/agent-25/test_agent25_round5_multicycle_replay.py"],
    },
    "A10R6": {
        "ref": "10a41aaf34ff159bcd7559c2f808f9d2888a45dc",
        "lane": "P0 prior-effect preservation challenge model (Agent 10 round 6, PR #48) - model tests, no production import",
        "files": [
            ("docs/coordination/agent-evidence/agent-10/round6/test_agent10_replay_challenge.py",
             "test_agent10_replay_challenge.py"),
            ("docs/coordination/agent-evidence/agent-10/round6/replay_challenge.py",
             "replay_challenge.py"),
        ],
        "standalone": {"dir": "a10r6", "targets": ["test_agent10_replay_challenge.py"]},
    },
    "F11": {
        "ref": "f5cbba7971dc0ece2f586be5584384a5865e6b52",
        "lane": "P0 retry/declaration metadata (Fresh-11, PR #69)",
        "files": [
            "tests/independent/fresh-agent-11/test_retry_safety_declaration_audit.py",
            "tests/independent/fresh-agent-11/test_retry_safety_runtime.py",
        ],
        "nodes": [],
        "whole_files": ["tests/independent/fresh-agent-11"],
    },
    "A11": {
        "ref": "4ed538983b1536516cc8a15d05b5908d1440b01c",
        "lane": "P0 retry/declaration audit (Agent 11 round 5, PR #56)",
        # The module computes Path(__file__).resolve().parents[4] eagerly (as the default of
        # os.environ.get), so it only imports from a path at least five levels deep; and that
        # default resolves to <tree>/docs for its own location, so ARION_EXPECTED_TREE must be set.
        "files": [
            "docs/coordination/agent-evidence/agent-11/round5-2026-12-06/test_agent11_round5_retry_declaration_audit.py",
        ],
        "env": {"ARION_EXPECTED_TREE": "<tree>"},
        "nodes": [],
        "whole_files": ["docs/coordination/agent-evidence/agent-11/round5-2026-12-06/"
                        "test_agent11_round5_retry_declaration_audit.py"],
    },
    # ------------------------------------------------------------------ P0 HTTP credential leakage
    "F03": {
        "ref": "c6468db54fbd141e55029803d297c2f71a05ed38",
        "lane": "P0 approval boundary + credential hygiene (Fresh-03, PR #74)",
        "files": ["tests/independent/fresh-03/test_approval_boundary_adversarial.py"],
        "nodes": [],
        "env": {"FRESH03_SOURCE_ROOT": "<tree>"},
        "whole_files": ["tests/independent/fresh-03/test_approval_boundary_adversarial.py"],
    },
    "A18": {
        "ref": "5b3d8d3670f9fb6a0c25ba220bf01d04e795e1af",
        "lane": "P0 redirect-diagnostic secret persistence (Agent 18, PR #46)",
        "files": ["tests/independent/agent-18/test_agent18_redirect_secret_persistence.py"],
        "nodes": [],
        "env": {"ARION_EXPECT_SOURCE": "<tree>"},
        "whole_files": ["tests/independent/agent-18/test_agent18_redirect_secret_persistence.py"],
    },
    "A22": {
        "ref": "324faaa94f30e847d2f7a89a9738e7bae404169b",
        "lane": "P0 HTTP verification authority (Agent 22, PR #57)",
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
    # ------------------------------------------------------------------ approval boundary / F07b
    "A19F07B": {
        "ref": "f822a5e82f8ad4c4cc60bde8e37d0c738eeab243",
        "lane": "F07b resource-role approval binding + corrected symlink node (Agent 19, PR #58)",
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
        "extra_nodes": ["tests/test_capabilities_a19.py::test_escape_via_symlink_blocked"],
    },
    "A19": {
        "ref": "f822a5e82f8ad4c4cc60bde8e37d0c738eeab243",
        "lane": "autonomy-exclusion manifest rows (Agent 19, PR #58)",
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
    # ------------------------------------------------------------------ P1 outcome / terminal state
    "A21": {
        "ref": "b88cf4f3d988e2bef8b5bab664a679e44ed03b0f",
        "lane": "P1 persisted terminal states and repeated calls (Agent 21 round 5, PR #44)",
        "files": [
            ("docs/coordination/agent-evidence/agent-21/round5-2026-12-06/r5-candidate-checks-108.py",
             "r5-candidate-checks.py"),
            ("docs/coordination/agent-evidence/agent-21/round4-2026-12-05/terminal-state-probe-64.py",
             "terminal-state-probe-64.py"),
            ("docs/coordination/agent-evidence/agent-21/round4-2026-12-05/r4-candidate-checks-36.py",
             "r4-candidate-checks-36.py"),
        ],
        "env": {
            "AGENT21_EXPECT_ARION": "<tree>/arion/",
            "AGENT21_PIN_TREE": "<tree>",
            "AGENT21_PROBE": "<sd>/terminal-state-probe-64.py",
            "AGENT21_R4": "<sd>/r4-candidate-checks-36.py",
            "AGENT21_R5_DUMP": "<sd>/r5-dump.json",
            # F5 self-audit reads Agent 21's own probe modules from this directory (default
            # /home/user/Arion/tests, i.e. the Agent 21 session's checkout); pass an export of
            # the owner's tests/ tree so the node measures the owner namespace, not the runner's.
            "AGENT21_REPO_TESTS": "<env:AGENT21_REPO_TESTS>",
        },
        "standalone": {"dir": "a21", "targets": ["r5-candidate-checks.py"], "keep": ["r5-dump.json"],
                       "pytest_args": ["-rxs"]},
    },
    "F04": {
        "ref": "ad36995b9d7747b980bdfd1e2357f4730e54e907",
        "lane": "P1 required/optional declaration and outcome matrix (Fresh-04, PR #70)",
        "files": [("docs/coordination/agent-evidence/fresh-agent-04/matrix/fresh04_consistency_matrix.py",
                   "fresh04_consistency_matrix.py")],
        "nodes": [],
        "env": {"F04_EXPECTED_ROOT": "<tree>", "F04_REF_LABEL": "working-81c013c-agent02",
                "F04_MATRIX_OUT": "<tmp>/f04-matrix.json"},
        "whole_files": ["fresh04_consistency_matrix.py"],
    },
    "F12": {
        "ref": "c7ab16d08ccaeef968ca2bc0b5ebe65812567904",
        "lane": "P1 operator state and approval lifecycle (Fresh-12, PR #67)",
        "files": [
            "tests/independent/fresh-12/test_operator_state_approval_api.py",
            "tests/independent/fresh-12/test_operator_state_visibility.py",
        ],
        "nodes": [],
        "whole_files": ["tests/independent/fresh-12"],
    },
    "F08": {
        "ref": "710b38a806d58f2f7ae81fd0aca5c656ad0066d8",
        "lane": "P1 memory provenance (Fresh-08, PR #71)",
        "files": [("docs/coordination/agent-evidence/fresh-agent-08/test_fresh08_memory_integrity_validation.py",
                   "docs/coordination/agent-evidence/fresh-agent-08/test_fresh08_memory_integrity_validation.py")],
        "nodes": [],
        "env": {"ARION_EXPECT_ROOT": "<tree>"},
        "whole_files": ["docs/coordination/agent-evidence/fresh-agent-08/test_fresh08_memory_integrity_validation.py"],
    },
    # ------------------------------------------------------------------ P1 harness / manifest rows
    "A29": {
        "ref": "bec39592bda67c0ffe0ccdee8216439d09c2ddc0",
        "lane": "P1 subprocess gate integrity, manifest rows (Agent 29, PR #59)",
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
    },
    "A29W": {
        "ref": "bec39592bda67c0ffe0ccdee8216439d09c2ddc0",
        "lane": "P1 Agent 29 whole harness path (cross-suite compatibility)",
        "files": [
            "tests/harness/f10_child_attestation_contract.py",
            "tests/harness/test_f10_child_attestation.py",
            "tests/harness/test_harness_integrity.py",
            "tests/harness/test_pin_harness_integrity.py",
            "tests/harness/test_subprocess_gate_integrity.py",
        ],
        "nodes": [],
        "whole_files": ["tests/harness"],
    },
    "A27": {
        "ref": "d635a517c8ec38233027859b257fa7b59c26a0f7",
        "lane": "manifest rows A27 (Agent 27, PR #38)",
        "files": ["tests/test_ci_reproducibility_contract.py"],
        "nodes": [
            "tests/test_ci_reproducibility_contract.py::test_autonomy_excluded_subsystems_absent_from_arion",
            "tests/test_ci_reproducibility_contract.py::test_filesystem_read_symlink_escape_actively_blocked",
        ],
    },
    "A27PORT": {
        "ref": "fa2a55695f14c81baceea2d2fbab5da9c5d20b34",
        "lane": ("portability probe: Agent 27's CI contract file WITH its own CI overlay (scripts/ci_*.py, "
                 "requirements-dev.lock, docs/ci/*) from the same owner commit, run against the working SHA's "
                 "production code; not a gate of the working SHA and not a port"),
        "files": [
            "tests/test_ci_reproducibility_contract.py",
            "scripts/ci_check_junit_gates.py",
            "scripts/ci_platform_guard.py",
            "scripts/ci_run_focused_suites.py",
            "scripts/ci_verify_subprocess_gates.py",
            "requirements-dev.lock",
            "docs/ci/ci.yml",
            "docs/ci/gate-manifest.json",
        ],
        "nodes": [
            "tests/test_ci_reproducibility_contract.py::test_autonomy_excluded_subsystems_absent_from_arion",
            "tests/test_ci_reproducibility_contract.py::test_filesystem_read_symlink_escape_actively_blocked",
        ],
        "whole_files": ["tests/test_ci_reproducibility_contract.py"],
    },
    "A06R4": {
        "ref": "3f4c711377d9baafd85168ccdae8bb055b924346",
        "lane": "Agent 6 round-4 regression file (PR #54)",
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
    "A23": {
        "ref": "26b7a00758c2a28af869e4cba5ecb95af8a451b5",
        "lane": "P2 crash-durability reviews (Agent 23, PR #35)",
        "files": [
            "tests/test_agent23_concurrent_crash_review.py",
            "tests/test_agent23_recovery_registry_unavailable.py",
        ],
        "nodes": [],
        "whole_files": ["tests/test_agent23_concurrent_crash_review.py",
                        "tests/test_agent23_recovery_registry_unavailable.py"],
    },
    "A30": {
        "ref": "63283f63dfa7385fb134dc3a13c0788ce86a1696",
        "lane": "independent goal postconditions / Issue 45 probes (Agent 30, PR #52)",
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


def copy_from_ref(tree: pathlib.Path, ref: str, rel: str, dest: pathlib.Path) -> None:
    blob = subprocess.run(["git", "show", f"{ref}:{rel}"], cwd=str(tree), capture_output=True)
    if blob.returncode != 0:
        raise SystemExit(f"cannot read {ref}:{rel}: {blob.stderr.decode()[:200]}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(blob.stdout)


def junit_outcomes(xml: pathlib.Path) -> list[tuple[str, str, str]]:
    """(node id, outcome, first line of the failure/skip message)."""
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


def run_pytest(cwd: pathlib.Path, nodes: list[str], env: dict[str, str], tmp: pathlib.Path,
               tag: str, runxfail: bool = False,
               extra_args: list[str] | None = None) -> tuple[int, str, list[tuple[str, str, str]], float, str]:
    xml = tmp / f"{tag}.xml"
    cmd = [PY, "-m", "pytest", "-q", "-o", "addopts=", "-p", "no:cacheprovider",
           "--tb=line", "-rA", f"--junitxml={xml}"]
    if runxfail:
        cmd.append("--runxfail")
    if extra_args:
        cmd.extend(extra_args)
    cmd.extend(nodes)
    t0 = time.time()
    try:
        proc = subprocess.run(cmd, cwd=str(cwd), env=env, capture_output=True, text=True,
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
    return rc, summary, junit_outcomes(xml), elapsed, " ".join(cmd)


def emit_outcomes(lines: list[str], outcomes: list[tuple[str, str, str]], list_all: bool) -> None:
    counts: dict[str, int] = {}
    for _, oc, _ in outcomes:
        counts[oc] = counts.get(oc, 0) + 1
    lines.append("    outcome counts: " + (", ".join(f"{k}={v}" for k, v in sorted(counts.items())) or "(none)"))
    shown = outcomes if list_all else [o for o in outcomes if o[1] != "PASSED"]
    for nid, oc, msg in shown:
        lines.append(f"    {oc:12s} {nid}" + (f"  :: {msg}" if msg else ""))
    if not list_all:
        lines.append(f"    (non-passed nodes listed: {len(shown)} of {len(outcomes)})")


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__, file=sys.stderr)
        return 2
    tree = pathlib.Path(sys.argv[1]).resolve()
    out = pathlib.Path(sys.argv[2])
    only = None
    if "--only" in sys.argv:
        only = set(sys.argv[sys.argv.index("--only") + 1].split(","))
    artifact_dir = None
    if "--artifact-dir" in sys.argv:
        artifact_dir = pathlib.Path(sys.argv[sys.argv.index("--artifact-dir") + 1])
        artifact_dir.mkdir(parents=True, exist_ok=True)
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="a02-f79-"))
    tree_sha = git(tree, "rev-parse", "HEAD").stdout.strip()
    lines: list[str] = []
    lines.append("# Agent 2 evidence (Issue #79) - owner-lane suites executed against one exact working SHA")
    lines.append(f"# working tree={tree} sha={tree_sha} (expected {WORKING_SHA})")
    lines.append(f"# frozen baseline for comparison={PIN_SHA}; nothing here is CI; no file of the working tree was changed")
    lines.append(f"# python={sys.version.split()[0]} interpreter={PY}")
    lines.append("# pytest invocation: `python -m pytest -q -o addopts= -p no:cacheprovider --tb=line -rA "
                 "--junitxml=<tmp> <node ids>` (cwd = the working tree, or a throw-away directory for standalone suites)")
    lines.append("")
    if tree_sha != WORKING_SHA:
        lines.append(f"# ABORT: tree is at {tree_sha}, not {WORKING_SHA}")
        out.write_text("\n".join(lines) + "\n")
        return 3
    for label, spec in ENTRIES.items():
        if only and label not in only:
            continue
        ref = spec["ref"]
        kind = git(tree, "cat-file", "-t", ref).stdout.strip()
        if kind != "commit":
            lines.append(f"## {label}  ref={ref}  ABORT: not a commit in this clone ({kind!r})")
            lines.append("")
            continue
        when = git(tree, "log", "-1", "--format=%cI", ref).stdout.strip()
        subject = git(tree, "log", "-1", "--format=%s", ref).stdout.strip()
        lines.append(f"## {label}  owner_commit={ref} committed={when}")
        lines.append(f"    lane: {spec.get('lane', '')}")
        lines.append(f"    owner commit subject: {subject[:160]}")
        sd = None
        if spec.get("standalone"):
            sd = tmp / spec["standalone"]["dir"]
            sd.mkdir(parents=True, exist_ok=True)
        copied: list[pathlib.Path] = []
        for item in spec["files"]:
            src, dest_rel = (item, None) if isinstance(item, str) else item
            if sd is not None:
                dest = sd / (dest_rel or pathlib.Path(src).name)
            else:
                dest = tree / (dest_rel or src)
            copy_from_ref(tree, ref, src, dest)
            copied.append(dest)
            lines.append(f"    copied {src} -> {dest.relative_to(sd if sd is not None else tree)}")
        env = {**os.environ, "PYTHONPATH": str(tree), "NO_COLOR": "1", "PY_COLORS": "0"}
        if spec.get("path_extra"):
            env["PYTHONPATH"] = f"{tree}:{tree / spec['path_extra']}"
        for key, val in spec.get("env", {}).items():
            if val.startswith("<env:"):
                env[key] = os.environ.get(val[5:-1], "")
            else:
                env[key] = (val.replace("<tree>", str(tree)).replace("<tmp>", str(tmp))
                            .replace("<sd>", str(sd) if sd is not None else ""))
        if sd is not None:
            st = spec["standalone"]
            rc, summary, outcomes, elapsed, cmd = run_pytest(
                sd, st["targets"], env, tmp, f"{label}-standalone",
                extra_args=st.get("pytest_args"))
            lines.append(f"### standalone pytest (cwd={sd}): exit={rc} elapsed={elapsed:.1f}s :: {summary}")
            lines.append(f"    command: {cmd}")
            emit_outcomes(lines, outcomes, list_all=len(outcomes) <= 120)
            for name in st.get("keep", []):
                src = sd / name
                if src.exists():
                    dest = (artifact_dir or out.parent) / f"{out.stem}-{label}-{name}"
                    shutil.copy2(src, dest)
                    lines.append(f"    artifact kept: {dest}")
        else:
            if spec["nodes"]:
                rc, summary, outcomes, elapsed, cmd = run_pytest(tree, spec["nodes"], env, tmp,
                                                                 f"{label}-manifest",
                                                                 runxfail=bool(spec.get("runxfail")))
                lines.append(f"### manifest node ids: exit={rc} elapsed={elapsed:.1f}s :: {summary}")
                lines.append(f"    command: {cmd}")
                emit_outcomes(lines, outcomes, list_all=True)
                missing = [n for n in spec["nodes"]
                           if not any(n.endswith(o[0].split("::", 1)[-1]) for o in outcomes)]
                for n in missing:
                    lines.append(f"    NOT COLLECTED {n}")
            if spec.get("stale_nodes"):
                rc, summary, outcomes, elapsed, cmd = run_pytest(tree, spec["stale_nodes"], env, tmp,
                                                                 f"{label}-stale")
                lines.append(f"### stale node ids (expected: not found, exit 4): exit={rc} elapsed={elapsed:.1f}s :: {summary}")
                for nid, oc, msg in outcomes:
                    lines.append(f"    {oc:12s} {nid}  :: {msg}")
            if spec.get("extra_nodes"):
                rc, summary, outcomes, elapsed, cmd = run_pytest(tree, spec["extra_nodes"], env, tmp,
                                                                 f"{label}-extra")
                lines.append(f"### extra node ids: exit={rc} elapsed={elapsed:.1f}s :: {summary}")
                emit_outcomes(lines, outcomes, list_all=True)
            for target in spec.get("whole_files", []):
                rc, summary, outcomes, elapsed, cmd = run_pytest(tree, [target], env, tmp, f"{label}-whole")
                lines.append(f"### whole path {target}: exit={rc} elapsed={elapsed:.1f}s :: {summary}")
                lines.append(f"    command: {cmd}")
                emit_outcomes(lines, outcomes, list_all=len(outcomes) <= 120)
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
                for ln in text.strip().splitlines()[-45:]:
                    lines.append(f"    | {ln[:300]}")
            for rel in copied:
                if rel.exists():
                    rel.unlink()
                parent = rel.parent
                while parent != tree and parent.is_dir() and not any(parent.iterdir()):
                    parent.rmdir()
                    parent = parent.parent
            for d in ("tests/harness", "tests/acceptance", "docs/coordination/agent-evidence/agent-19"):
                p = tree / d
                if p.is_dir() and not any(p.iterdir()):
                    p.rmdir()
            git(tree, "clean", "-fdq", "--", "tests", "docs/coordination/agent-evidence/agent-19")
            dirty = git(tree, "status", "--short").stdout.strip()
            lines.append(f"### worktree after cleanup: {'CLEAN' if not dirty else 'DIRTY ' + dirty[:300]}")
        lines.append("")
        print(f"{label} done", flush=True)
    out.write_text("\n".join(lines) + "\n")
    shutil.rmtree(tmp, ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
