#!/usr/bin/env python3
"""Parse pytest JUnit XML to prevent silent skips and hidden strict xfails.

Why this script exists:
  pytest's JUnit XML collapses BOTH `pytest.skip` and `pytest.xfail` into the
  top-level `<testsuite skipped="N">` attribute with `failures="0"`. Reading
  only `failures == 0` hides:
    1. Confirmed unresolved defects recorded as `@pytest.mark.xfail(strict=True)`.
    2. Unexpected silent skips (for example `test_escape_via_symlink_blocked`
       raising `FileExistsError` on Linux because `conftest.py` already created
       `escape.txt`).

Exit codes:
  0 — Zero failures/errors, zero unexpected skips, AND (if `--fail-on-xfail` or
      `--release-gate` is set) zero strict xfails, zero empty `[NOTSET]`
      parameter sets, zero disallowed `--allow-skip` entries, and every
      required manifest node ID collected, executed, and PASSED.
  1 — At least one failure, error, unexpected skip, forbidden `[NOTSET]` empty
      parameter set, invalid/lenient `--release-gate` skip allowlist, missing
      or unpassed required manifest node ID, or unreadable/empty report.
  2 — `--fail-on-xfail` / `--release-gate` is set and `xfailed > 0` (with zero
      failures/errors/unexpected skips/manifest errors).
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import subprocess
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass, asdict, field

SOLE_RELEASE_ALLOWED_SKIP = "tests.smoke.test_live_provider::test_live_provider_full_path"


@dataclass(frozen=True)
class GateEntry:
    node_id: str
    kind: str  # "skip" | "xfail" | "failure" | "error"
    message: str


@dataclass(frozen=True)
class GateReport:
    total: int
    passed: int
    failed: int
    errors: int
    skipped: int
    xfailed: int
    unexpected_skips: list[GateEntry]
    allowed_skips: list[GateEntry]
    xfails: list[GateEntry]
    failures: list[GateEntry]
    error_entries: list[GateEntry]
    release_ready: bool
    commit_sha: str
    branch: str
    python_version: str
    empty_param_sets: list[str] = field(default_factory=list)
    passed_ids: list[str] = field(default_factory=list)
    manifest_summary: dict[str, object] | None = None


def _case_id(tc: ET.Element) -> str:
    classname = tc.attrib.get("classname", "")
    name = tc.attrib.get("name", "")
    return f"{classname}::{name}" if classname else name


def _git_info(repo_root: pathlib.Path | None) -> tuple[str, str]:
    cwd = str(repo_root) if repo_root else None
    try:
        sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=cwd, text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:  # noqa: BLE001
        sha = os.environ.get("GITHUB_SHA", "unknown")
    try:
        branch = subprocess.check_output(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=cwd, text=True, stderr=subprocess.DEVNULL
        ).strip()
    except Exception:  # noqa: BLE001
        branch = os.environ.get("GITHUB_REF_NAME", "unknown")
    return sha, branch


def _matches_allow(node_id: str, allow: set[str]) -> bool:
    for pattern in allow:
        if pattern.endswith("*") and node_id.startswith(pattern[:-1]):
            return True
        if node_id == pattern:
            return True
    return False


def analyze_junit_xml(
    xml_path: pathlib.Path,
    *,
    allow_skips: set[str] | None = None,
    commit_sha: str = "unknown",
    branch: str = "unknown",
) -> GateReport:
    """Parse a pytest JUnit XML file into exact passed/skip/xfail/failure counts."""
    allow = set(allow_skips or ())
    tree = ET.parse(xml_path)
    root = tree.getroot()
    cases = list(root.iter("testcase"))
    if not cases:
        raise ValueError(f"JUnit XML contains zero <testcase> entries: {xml_path}")

    allowed_skips: list[GateEntry] = []
    unexpected_skips: list[GateEntry] = []
    xfails: list[GateEntry] = []
    failures: list[GateEntry] = []
    error_entries: list[GateEntry] = []
    empty_param_sets: list[str] = []
    passed_ids: list[str] = []
    passed = 0

    for tc in cases:
        nid = _case_id(tc)
        if "[NOTSET]" in nid:
            empty_param_sets.append(nid)
        fail_el = tc.find("failure")
        err_el = tc.find("error")
        skip_el = tc.find("skipped")
        if fail_el is not None:
            failures.append(GateEntry(nid, "failure", fail_el.attrib.get("message", "")))
        elif err_el is not None:
            error_entries.append(GateEntry(nid, "error", err_el.attrib.get("message", "")))
        elif skip_el is not None:
            stype = skip_el.attrib.get("type", "pytest.skip")
            msg = skip_el.attrib.get("message", "")
            if stype == "pytest.xfail":
                xfails.append(GateEntry(nid, "xfail", msg))
            else:
                entry = GateEntry(nid, "skip", msg)
                if _matches_allow(nid, allow):
                    allowed_skips.append(entry)
                else:
                    unexpected_skips.append(entry)
        else:
            passed += 1
            passed_ids.append(nid)

    release_ready = (
        len(failures) == 0
        and len(error_entries) == 0
        and len(unexpected_skips) == 0
        and len(xfails) == 0
        and len(empty_param_sets) == 0
    )
    return GateReport(
        total=len(cases),
        passed=passed,
        failed=len(failures),
        errors=len(error_entries),
        skipped=len(allowed_skips) + len(unexpected_skips),
        xfailed=len(xfails),
        unexpected_skips=unexpected_skips,
        allowed_skips=allowed_skips,
        xfails=xfails,
        failures=failures,
        error_entries=error_entries,
        release_ready=release_ready,
        commit_sha=commit_sha,
        branch=branch,
        python_version=sys.version.split()[0],
        empty_param_sets=empty_param_sets,
        passed_ids=passed_ids,
    )


def validate_release_allowlist(allow: set[str]) -> list[str]:
    """Return forbidden --allow-skip entries for --release-gate mode.

    In release-gate mode, wildcards are forbidden and ONLY the credential-less
    live-provider smoke test may be allow-listed.
    """
    forbidden: list[str] = []
    for entry in sorted(allow):
        if "*" in entry or entry != SOLE_RELEASE_ALLOWED_SKIP:
            forbidden.append(entry)
    return forbidden


def evaluate_gate_manifest(report: GateReport, manifest_path: pathlib.Path) -> dict[str, object]:
    """Verify exact node-ID collection, execution, and PASS status against a manifest."""
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    gates = data.get("gates", [])
    if not isinstance(gates, list) or not gates:
        raise ValueError(f"Gate manifest contains zero entries: {manifest_path}")

    required = [g for g in gates if g.get("required_for_release", True)]
    if not required:
        raise ValueError("Gate manifest contains zero required release gates")
    gate_ids = [g["gate_id"] for g in gates]
    if len(gate_ids) != len(set(gate_ids)):
        raise ValueError("Duplicate gate_id in manifest")

    passed_set = set(report.passed_ids)
    non_passed_map: dict[str, str] = {}
    for e in report.failures:
        non_passed_map[e.node_id] = "failure"
    for e in report.error_entries:
        non_passed_map[e.node_id] = "error"
    for e in report.xfails:
        non_passed_map[e.node_id] = "xfail"
    for e in report.unexpected_skips + report.allowed_skips:
        non_passed_map[e.node_id] = "skip"

    passed_gates: list[str] = []
    not_passed_gates: list[dict[str, str]] = []
    missing_gates: list[dict[str, str]] = []
    pending_node_id: list[dict[str, str]] = []

    required_count = 0
    for g in gates:
        if not g.get("required_for_release", True):
            continue
        required_count += 1
        gid = str(g["gate_id"])
        jid = g.get("junit_id")
        if not jid:
            pending_node_id.append({"gate_id": gid, "status": str(g.get("status", "pending")), "note": str(g.get("note", ""))})
        elif jid in non_passed_map:
            not_passed_gates.append({"gate_id": gid, "junit_id": str(jid), "outcome": non_passed_map[jid]})
        elif jid in passed_set:
            passed_gates.append(gid)
        else:
            missing_gates.append({"gate_id": gid, "junit_id": str(jid), "status": str(g.get("status", "missing"))})

    all_required_passed = (
        len(not_passed_gates) == 0
        and len(missing_gates) == 0
        and len(pending_node_id) == 0
    )
    return {
        "manifest_path": str(manifest_path),
        "required_count": required_count,
        "passed_count": len(passed_gates),
        "not_passed_count": len(not_passed_gates),
        "missing_count": len(missing_gates),
        "pending_node_id_count": len(pending_node_id),
        "all_required_passed": all_required_passed,
        "not_passed": not_passed_gates,
        "missing": missing_gates,
        "pending_node_id": pending_node_id,
    }


def render_markdown(report: GateReport, label: str = "pytest") -> str:
    verdict = (
        "RELEASE GATE GREEN (0 failures, 0 unexpected skips, 0 unresolved strict xfails)"
        if report.release_ready
        else "NOT RELEASE-READY (unresolved strict xfails, unexpected skips, or failures present)"
    )
    lines = [
        f"## Arion CI Gate Summary — {label}",
        "",
        f"- **Verdict:** **{verdict}**",
        f"- **Branch / Commit:** `{report.branch}` @ `{report.commit_sha}`",
        f"- **Python:** `{report.python_version}`",
        "",
        "| Total | Passed | Failed | Errors | Skipped (`pytest.skip`) | Unexpected Skips | Unresolved Strict XFail Defects (`pytest.xfail`) |",
        "|---:|---:|---:|---:|---:|---:|---:|",
        f"| {report.total} | {report.passed} | {report.failed} | {report.errors} | {report.skipped} | {len(report.unexpected_skips)} | **{report.xfailed}** |",
        "",
    ]
    if report.xfails:
        lines.append("### Unresolved Strict XFail Defect Gates (NOT passing release evidence)")
        lines.append("")
        for item in report.xfails:
            lines.append(f"- `{item.node_id}` — {item.message}")
        lines.append("")
    if report.unexpected_skips:
        lines.append("### Unexpected Skips (FAILED GATE)")
        lines.append("")
        for item in report.unexpected_skips:
            lines.append(f"- `{item.node_id}` — {item.message}")
        lines.append("")
    if report.allowed_skips:
        lines.append("### Explicitly Allowed Skips")
        lines.append("")
        for item in report.allowed_skips:
            lines.append(f"- `{item.node_id}` — {item.message}")
        lines.append("")
    if report.empty_param_sets:
        lines.append("### Empty Parameter Sets (`[NOTSET]`, forbidden in release mode)")
        lines.append("")
        for nid in report.empty_param_sets:
            lines.append(f"- `{nid}`")
        lines.append("")
    if report.manifest_summary is not None:
        ms = report.manifest_summary
        lines.append("### Exact Gate Manifest Check")
        lines.append("")
        lines.append(
            f"- Required: **{ms['required_count']}** · Passed: **{ms['passed_count']}** · "
            f"Not Passed: **{ms['not_passed_count']}** · Missing: **{ms['missing_count']}** · "
            f"Pending Node ID: **{ms['pending_node_id_count']}** · "
            f"All Passed: **`{ms['all_required_passed']}`**"
        )
        lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Analyze pytest JUnit XML for skips and unresolved strict xfails.")
    parser.add_argument("junit_xml", type=pathlib.Path, help="Path to pytest JUnit XML file")
    parser.add_argument("--label", default="full-suite", help="Display label for markdown summary")
    parser.add_argument(
        "--allow-skip",
        action="append",
        default=[],
        help="Exact JUnit node id (classname::name) allowed to skip (repeatable)",
    )
    parser.add_argument(
        "--fail-on-xfail",
        action="store_true",
        help="Exit 2 when any strict xfail unresolved defect gate is present",
    )
    parser.add_argument(
        "--release-gate",
        action="store_true",
        help=(
            "Strict release-gate mode: unconditionally forces --fail-on-xfail, "
            "rejects any --allow-skip outside test_live_provider_full_path (no wildcards, "
            "no [NOTSET], no symlink fixture skip), rejects empty parameter sets, and "
            "requires every gate in --gate-manifest to be collected, executed, and PASSED."
        ),
    )
    parser.add_argument(
        "--gate-manifest",
        type=pathlib.Path,
        default=None,
        help="Path to docs/ci/gate-manifest.json for exact node-ID verification",
    )
    parser.add_argument(
        "--require-manifest",
        action="store_true",
        help="Exit 1 if any required gate in --gate-manifest is missing, pending, or not PASSED",
    )
    parser.add_argument("--json-out", type=pathlib.Path, default=None, help="Write JSON report to path")
    parser.add_argument(
        "--step-summary",
        type=pathlib.Path,
        default=None,
        help="Append markdown summary to path (defaults to $GITHUB_STEP_SUMMARY if set)",
    )
    parser.add_argument(
        "--github-annotations",
        action="store_true",
        help="Emit GitHub Actions ::warning:: / ::error:: annotations for xfails and unexpected skips",
    )
    parser.add_argument("--repo-root", type=pathlib.Path, default=None)
    args = parser.parse_args(argv)

    if (args.release_gate or args.require_manifest) and args.gate_manifest is None:
        print("RELEASE GATE CONFIGURATION ERROR: --gate-manifest is required", file=sys.stderr)
        return 1

    sha, branch = _git_info(args.repo_root)
    raw_allow = set(args.allow_skip)
    if args.release_gate:
        forbidden = validate_release_allowlist(raw_allow)
        if forbidden:
            print(
                "RELEASE GATE CONFIGURATION ERROR: forbidden --allow-skip entries in strict release mode "
                f"(only {SOLE_RELEASE_ALLOWED_SKIP!r} is permitted): {forbidden}",
                file=sys.stderr,
            )
            return 1

    try:
        report = analyze_junit_xml(args.junit_xml, allow_skips=raw_allow, commit_sha=sha, branch=branch)
        manifest_summary: dict[str, object] | None = None
        if args.gate_manifest is not None:
            manifest_summary = evaluate_gate_manifest(report, args.gate_manifest)
            report = GateReport(
                total=report.total,
                passed=report.passed,
                failed=report.failed,
                errors=report.errors,
                skipped=report.skipped,
                xfailed=report.xfailed,
                unexpected_skips=report.unexpected_skips,
                allowed_skips=report.allowed_skips,
                xfails=report.xfails,
                failures=report.failures,
                error_entries=report.error_entries,
                release_ready=(report.release_ready and bool(manifest_summary["all_required_passed"])),
                commit_sha=report.commit_sha,
                branch=report.branch,
                python_version=report.python_version,
                empty_param_sets=report.empty_param_sets,
                passed_ids=report.passed_ids,
                manifest_summary=manifest_summary,
            )
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: failed to read JUnit XML or manifest {args.junit_xml}: {exc}", file=sys.stderr)
        return 1

    md = render_markdown(report, label=args.label)
    print(md)

    if args.github_annotations:
        for item in report.xfails:
            print(f"::warning title=Unresolved strict xfail defect::{item.node_id} — {item.message}")
        for item in report.unexpected_skips:
            print(f"::error title=Unexpected skipped test::{item.node_id} — {item.message}")
        for nid in report.empty_param_sets:
            print(f"::warning title=Empty parameter set [NOTSET]::{nid}")

    if args.json_out is not None:
        out_dict = asdict(report)
        # Keep artifact concise; full node list lives in the JUnit XML itself.
        out_dict.pop("passed_ids", None)
        args.json_out.write_text(json.dumps(out_dict, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    summary_path = args.step_summary
    if summary_path is None and os.environ.get("GITHUB_STEP_SUMMARY"):
        summary_path = pathlib.Path(os.environ["GITHUB_STEP_SUMMARY"])
    if summary_path is not None:
        with summary_path.open("a", encoding="utf-8") as fh:
            fh.write(md + "\n")

    fail_on_xfail = args.fail_on_xfail or args.release_gate
    require_manifest = args.require_manifest or args.release_gate

    if report.failed > 0 or report.errors > 0 or report.unexpected_skips:
        return 1
    if args.release_gate and report.empty_param_sets:
        print(
            f"RELEASE GATE BLOCKED: empty parameter set(s) detected: {report.empty_param_sets}",
            file=sys.stderr,
        )
        return 1
    if require_manifest and report.manifest_summary is not None and not report.manifest_summary["all_required_passed"]:
        ms = report.manifest_summary
        print(
            "RELEASE GATE BLOCKED: exact gate manifest incomplete "
            f"(passed={ms['passed_count']}/{ms['required_count']}, "
            f"not_passed={ms['not_passed_count']}, missing={ms['missing_count']}, "
            f"pending_node_id={ms['pending_node_id_count']}).",
            file=sys.stderr,
        )
        return 1
    if fail_on_xfail and report.xfailed > 0:
        print(
            f"RELEASE GATE BLOCKED: {report.xfailed} unresolved strict-xfail defect(s) remain.",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
