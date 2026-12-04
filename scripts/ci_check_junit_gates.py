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
  0 — Zero failures/errors, zero unexpected skips, AND (if `--fail-on-xfail` is
      set) zero strict xfails. Note: in audit mode (`--fail-on-xfail` omitted),
      `xfailed > 0` prints explicit unresolved-defect warnings and marks
      `release_ready: false` in both JSON and `$GITHUB_STEP_SUMMARY`.
  1 — At least one failure, error, unexpected skip, or unreadable/empty report.
  2 — `--fail-on-xfail` (release-gate mode) is set and `xfailed > 0`.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import subprocess
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass, asdict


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
    passed = 0

    for tc in cases:
        nid = _case_id(tc)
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
                if nid in allow or any(nid.startswith(p) for p in allow if p.endswith("*")):
                    allowed_skips.append(entry)
                else:
                    unexpected_skips.append(entry)
        else:
            passed += 1

    release_ready = (
        len(failures) == 0
        and len(error_entries) == 0
        and len(unexpected_skips) == 0
        and len(xfails) == 0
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
    )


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
    return "\n".join(lines)


def _matches_allow(node_id: str, allow: set[str]) -> bool:
    for pattern in allow:
        if pattern.endswith("*") and node_id.startswith(pattern[:-1]):
            return True
        if node_id == pattern:
            return True
    return False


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
        help="Exit 2 when any strict xfail unresolved defect gate is present (release-gate mode)",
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

    sha, branch = _git_info(args.repo_root)
    try:
        raw_allow = set(args.allow_skip)
        # Normalize wildcard handling consistently
        report = analyze_junit_xml(args.junit_xml, allow_skips=raw_allow, commit_sha=sha, branch=branch)
        # Re-evaluate prefix wildcards cleanly if any end with '*'
        if any(p.endswith("*") for p in raw_allow):
            allowed = [e for e in (report.allowed_skips + report.unexpected_skips) if _matches_allow(e.node_id, raw_allow)]
            unexpected = [e for e in (report.allowed_skips + report.unexpected_skips) if not _matches_allow(e.node_id, raw_allow)]
            report = GateReport(
                total=report.total,
                passed=report.passed,
                failed=report.failed,
                errors=report.errors,
                skipped=report.skipped,
                xfailed=report.xfailed,
                unexpected_skips=unexpected,
                allowed_skips=allowed,
                xfails=report.xfails,
                failures=report.failures,
                error_entries=report.error_entries,
                release_ready=(report.failed == 0 and report.errors == 0 and len(unexpected) == 0 and report.xfailed == 0),
                commit_sha=report.commit_sha,
                branch=report.branch,
                python_version=report.python_version,
            )
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: failed to read JUnit XML {args.junit_xml}: {exc}", file=sys.stderr)
        return 1

    md = render_markdown(report, label=args.label)
    print(md)

    if args.github_annotations:
        for item in report.xfails:
            print(f"::warning title=Unresolved strict xfail defect::{item.node_id} — {item.message}")
        for item in report.unexpected_skips:
            print(f"::error title=Unexpected skipped test::{item.node_id} — {item.message}")

    if args.json_out is not None:
        args.json_out.write_text(json.dumps(asdict(report), indent=2, sort_keys=True) + "\n", encoding="utf-8")

    summary_path = args.step_summary
    if summary_path is None and os.environ.get("GITHUB_STEP_SUMMARY"):
        summary_path = pathlib.Path(os.environ["GITHUB_STEP_SUMMARY"])
    if summary_path is not None:
        with summary_path.open("a", encoding="utf-8") as fh:
            fh.write(md + "\n")

    if report.failed > 0 or report.errors > 0 or report.unexpected_skips:
        return 1
    if args.fail_on_xfail and report.xfailed > 0:
        print(
            f"RELEASE GATE BLOCKED: {report.xfailed} unresolved strict-xfail defect(s) remain.",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
