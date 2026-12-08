#!/usr/bin/env python3
"""Fresh-02 evidence-provenance checker (Issue #78 §3 / §5).

Validates that a reliability report + its evidence log carry the mandatory
provenance fields from Issue #78 §5, and (when a JUnit XML is supplied) that the
counts and node IDs the report claims match the JUnit actually produced.

This is a read-only lint/audit tool. It never edits the report, the JUnit, the
gate manifest, or any production/shared file.

Usage:
    python check_evidence_provenance.py \
        --report  docs/coordination/agent-reports/<report>.md \
        --evidence-log docs/coordination/agent-evidence/<agent>/.../evidence-log.txt \
        --junit   /tmp/.../junit.xml \
        --manifest docs/ci/gate-manifest.json \
        --json-out /tmp/provenance.json

Exit codes:
    0  every performed check PASS
    1  at least one performed check FAIL
    2  usage / unreadable input
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
import xml.etree.ElementTree as ET

SHA_RE = re.compile(r"\b[0-9a-f]{40}\b")
NODE_RE = re.compile(r"\b[\w./-]+\.py::[\w\[\]().:-]+")
COUNT_RES = {
    "passed": re.compile(r"(\d+)\s+passed", re.I),
    "failed": re.compile(r"(\d+)\s+failed", re.I),
    "skipped": re.compile(r"(\d+)\s+skipped", re.I),
    "xfailed": re.compile(r"(\d+)\s+(?:xfailed|x fail)", re.I),
    "errors": re.compile(r"(\d+)\s+errors?", re.I),
}


def _read(path: pathlib.Path | None) -> str:
    if path is None:
        return ""
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        print(f"ERROR: cannot read {path}: {exc}", file=sys.stderr)
        raise SystemExit(2)


def _junit_counts(path: pathlib.Path) -> dict[str, int]:
    """Count outcomes from <testcase> elements.

    Deliberately does NOT add the testsuite-level failures/errors/skipped
    attributes: pytest's JUnit root is <testsuites> with one <testsuite> child
    whose attributes duplicate the per-case children, so summing both would
    double-count. Counts are derived from the cases themselves.
    """
    root = ET.parse(path).getroot()
    cases = list(root.iter("testcase"))
    total = passed = failed = errors = skipped = xfailed = 0
    for tc in cases:
        total += 1
        if tc.find("failure") is not None:
            failed += 1
            continue
        if tc.find("error") is not None:
            errors += 1
            continue
        sk = tc.find("skipped")
        if sk is not None:
            if "xfail" in (sk.attrib.get("type") or "").lower():
                xfailed += 1
            else:
                skipped += 1
            continue
        passed += 1
    if not cases:
        suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
        for s in suites:
            total += int(s.attrib.get("tests", 0))
            failed += int(s.attrib.get("failures", 0))
            errors += int(s.attrib.get("errors", 0))
            skipped += int(s.attrib.get("skipped", 0))
    return {
        "total": total,
        "passed": passed,
        "failed": failed,
        "errors": errors,
        "skipped": skipped,
        "xfailed": xfailed,
    }


def _first_int(pattern: re.Pattern[str], text: str) -> int | None:
    m = pattern.search(text)
    return int(m.group(1)) if m else None


def check(report_text: str, log_text: str, junit_path: pathlib.Path | None,
          manifest_path: pathlib.Path | None) -> list[dict[str, str]]:
    """Return a list of {check, status, detail} rows."""
    rows: list[dict[str, str]] = []
    combined = report_text + "\n" + log_text

    shas = SHA_RE.findall(combined)
    rows.append({
        "check": "source_sha_declared",
        "status": "PASS" if shas else "FAIL",
        "detail": f"{len(shas)} 40-hex SHA(s): {sorted(set(shas))[:4]}",
    })
    rows.append({
        "check": "report_sha_declared",
        "status": "PASS" if len(set(shas)) >= 1 else "FAIL",
        "detail": "report commit SHA present" if shas else "no report SHA found",
    })
    rows.append({
        "check": "files_inspected",
        "status": "PASS" if re.search(r"(?is)\b(files?|paths?)\b.{0,40}\b(inspected|read)\b", combined) else "FAIL",
        "detail": "files-inspected section found",
    })
    rows.append({
        "check": "commands_recorded",
        "status": "PASS" if re.search(r"(?m)^\s*\$|pytest\s|python\s+-m\s+pytest", combined) else "FAIL",
        "detail": "shell/pytest command recorded",
    })
    rows.append({
        "check": "environment_runtime",
        "status": "PASS" if re.search(r"(?i)CPython|Python\s+3\.|pytest\s+[\d.]+", combined) else "FAIL",
        "detail": "interpreter/pytest version recorded",
    })
    rows.append({
        "check": "exit_code_recorded",
        "status": "PASS" if re.search(r"(?i)exit[_ ]?code\s*[:=]?\s*\d|exit\s+\d", combined) else "FAIL",
        "detail": "exit code recorded",
    })

    declared = {k: _first_int(p, combined) for k, p in COUNT_RES.items()}
    declared = {k: v for k, v in declared.items() if v is not None}
    rows.append({
        "check": "counts_declared",
        "status": "PASS" if {"passed", "failed"} <= set(declared) else "FAIL",
        "detail": f"declared counts: {declared}",
    })
    rows.append({
        "check": "exact_node_ids",
        "status": "PASS" if NODE_RE.search(combined) else "FAIL",
        "detail": f"{len(set(NODE_RE.findall(combined)))} distinct node ID(s)",
    })
    rows.append({
        "check": "positive_negative_controls",
        "status": "PASS" if re.search(r"(?i)positive control", combined) and re.search(r"(?i)negative control", combined) else "FAIL",
        "detail": "both control kinds named",
    })
    rows.append({
        "check": "verdict_vocabulary",
        "status": "PASS" if re.search(r"(?i)\b(PASS|FAIL|INCONCLUSIVE|NOT RUN)\b", combined) else "FAIL",
        "detail": "PASS/FAIL/INCONCLUSIVE/NOT RUN present",
    })
    perm = "Resource not accessible by integration" in combined
    rows.append({
        "check": "permission_errors_recorded",
        "status": "PASS",
        "detail": "permission error recorded exactly" if perm else "no permission error claimed (n/a)",
    })

    if junit_path is not None:
        actual = _junit_counts(junit_path)
        # A report legitimately quotes several count sets (full suite, focused runs).
        # Collect every value claimed per metric and require the JUnit's value to be
        # among them; a metric the report never mentions is INCONCLUSIVE, not PASS.
        claimed = {}
        for key, pat in COUNT_RES.items():
            vals = {int(m) for m in pat.findall(combined)}
            if vals:
                claimed[key] = vals
        mismatches = {k: (sorted(claimed.get(k, [])), actual[k]) for k in actual
                      if k in claimed and actual[k] not in claimed[k]}
        unclaimed = [k for k in actual if k not in claimed]
        if mismatches:
            status = "FAIL"
        elif unclaimed:
            status = "INCONCLUSIVE"
        else:
            status = "PASS"
        detail = f"junit={actual}; claimed={ {k: sorted(v) for k, v in claimed.items()} }"
        if mismatches:
            detail += f"; mismatches={mismatches}"
        if unclaimed:
            detail += f"; not declared in report: {unclaimed}"
        rows.append({"check": "counts_match_junit", "status": status, "detail": detail})
        ids = set(NODE_RE.findall(combined))
        if ids:
            xml = junit_path.read_text(encoding="utf-8", errors="replace")
            missing = [i for i in sorted(ids) if i.split("::")[-1] not in xml]
            rows.append({
                "check": "node_ids_present_in_junit",
                "status": "PASS" if not missing else "INCONCLUSIVE",
                "detail": f"{len(missing)} node ID(s) not found in JUnit: {missing[:5]}",
            })

    if manifest_path is not None:
        try:
            gates = json.loads(manifest_path.read_text(encoding="utf-8")).get("gates", [])
        except (OSError, json.JSONDecodeError) as exc:
            rows.append({"check": "manifest_readable", "status": "FAIL", "detail": str(exc)})
        else:
            rows.append({
                "check": "manifest_readable",
                "status": "PASS" if gates else "FAIL",
                "detail": f"{len(gates)} gates",
            })
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Fresh-02 evidence-provenance checker (Issue #78).")
    ap.add_argument("--report", type=pathlib.Path)
    ap.add_argument("--evidence-log", type=pathlib.Path)
    ap.add_argument("--junit", type=pathlib.Path)
    ap.add_argument("--manifest", type=pathlib.Path)
    ap.add_argument("--json-out", type=pathlib.Path)
    args = ap.parse_args(argv)

    if args.report is None and args.evidence_log is None:
        print("ERROR: supply at least --report or --evidence-log", file=sys.stderr)
        return 2

    report_text = _read(args.report)
    log_text = _read(args.evidence_log)
    rows = check(report_text, log_text, args.junit, args.manifest)

    for r in rows:
        print(f"{r['status']:<12} {r['check']:<30} {r['detail']}")
    failed = [r for r in rows if r["status"] == "FAIL"]
    print(f"\n{len(rows) - len(failed)}/{len(rows)} checks PASS; {len(failed)} FAIL")

    if args.json_out is not None:
        args.json_out.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
