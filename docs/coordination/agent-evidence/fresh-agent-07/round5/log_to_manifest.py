#!/usr/bin/env python3
"""Turn one pytest run (log + optional JUnit XML) into a declared run manifest.

Owner: Fresh-07 (Round 5, Issue #78). Test-only tooling; no production code.

The manifest is the unit this lane requires instead of a bare count: a count
without its environment declaration is not evidence (Issue #78 §2.7, §5).

Usage
-----
    log_to_manifest.py --log RUN.log --out MANIFEST.json \
        --label clean-uninstalled --source-sha <sha> --report-sha <sha> \
        --install none --pythonpath unset --cwd /tmp/cand --sys-path0 /tmp/cand \
        --mode release --exit-code 0 \
        --python-version 3.11.2 --pytest-version 9.2.0 \
        --arion-file /tmp/cand/arion/__init__.py --child-attestation yes \
        --evidence-class local [--junit RUN.xml] [--invocation "..."]

Counts are parsed from pytest's summary line; node IDs for failures come from
`FAILED <nodeid>` lines, node IDs for skips/xfails come from the JUnit XML when
supplied (file:line locators alone are flagged `locator_only`).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

COUNT_KEYS = (
    "failed",
    "passed",
    "skipped",
    "xfailed",
    "xpassed",
    "errors",
    "deselected",
    "warnings",
)
SUMMARY_RE = re.compile(r"^(?P<body>.*?)\bin \d+(?:\.\d+)?s\b")
COUNT_RE = re.compile(r"(\d+) ([a-z_]+)")
COLLECTED_RE = re.compile(r"collected (\d+) item")


def parse_counts(text: str) -> dict:
    """Last line that carries pytest's `<n> <outcome>, ... in X.XXs` summary."""
    line = None
    for raw in text.splitlines():
        if SUMMARY_RE.match(raw.strip()) and COUNT_RE.search(raw):
            line = raw.strip()
    counts = {k: 0 for k in COUNT_KEYS}
    if line is None:
        return counts, None
    for n, word in COUNT_RE.findall(line):
        word = word.rstrip(",")
        if word == "error":
            word = "errors"
        if word in counts:
            counts[word] = int(n)
    return counts, line


def parse_collected(text: str) -> int | None:
    found = COLLECTED_RE.findall(text)
    if found:
        return int(found[-1])
    # `-q` prints "no tests ran in ..." when nothing was collected
    return None


def parse_failed_nodes(text: str) -> list[str]:
    nodes = []
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("FAILED ") or line.startswith("ERROR "):
            rest = line.split(None, 1)[1]
            nodes.append(rest.split(" - ")[0].strip())
    return nodes


def parse_junit(path: Path) -> dict:
    """Node IDs for every non-passing testcase, plus totals as a cross-check."""
    out = {"skipped": [], "failed": [], "error": [], "xfailed": [], "xpassed": [], "totals": {}}
    tree = ET.parse(path)
    root = tree.getroot()
    suite = root if root.tag == "testsuite" else (root.find("testsuite") if root is not None else None)
    if suite is not None:
        out["totals"] = {k: int(suite.get(k) or 0) for k in ("tests", "failures", "errors", "skipped")}
    for case in tree.iter("testcase"):
        file_attr = case.get("file") or ""
        classname = case.get("classname") or ""
        name = case.get("name") or ""
        path_part = file_attr or (classname.replace(".", "/") + ".py")
        if file_attr and classname.endswith("." + Path(file_attr).stem):
            nodeid = f"{path_part}::{name}"
        elif file_attr and classname and not classname.endswith(Path(file_attr).stem):
            cls = classname.rsplit(".", 1)[-1]
            nodeid = f"{path_part}::{cls}::{name}"
        else:
            nodeid = f"{path_part}::{name}"
        for child in case:
            tag = child.tag
            if tag == "skipped":
                kind = (child.get("type") or "").lower()
                if "xfail" in kind:
                    out["xfailed"].append(nodeid)
                else:
                    out["skipped"].append(nodeid)
                break
            if tag == "failure":
                out["failed"].append(nodeid)
                break
            if tag == "error":
                out["error"].append(nodeid)
                break
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--log", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--junit")
    ap.add_argument("--label", required=True)
    ap.add_argument("--source-sha", required=True)
    ap.add_argument("--report-sha", required=True)
    ap.add_argument("--install", required=True, choices=("none", "editable", "wheel"))
    ap.add_argument("--pythonpath", required=True, help="'unset' or the literal value")
    ap.add_argument("--cwd", required=True)
    ap.add_argument("--sys-path0", required=True)
    ap.add_argument("--mode", required=True, choices=("release", "focused"))
    ap.add_argument("--exit-code", required=True, type=int)
    ap.add_argument("--python-version", required=True)
    ap.add_argument("--pytest-version", required=True)
    ap.add_argument("--arion-file", required=True)
    ap.add_argument("--child-attestation", required=True, choices=("yes", "no"))
    ap.add_argument("--evidence-class", required=True, choices=("local", "ci"))
    ap.add_argument("--invocation", default="")
    args = ap.parse_args(argv)

    text = Path(args.log).read_text(encoding="utf-8", errors="replace")
    counts, summary_line = parse_counts(text)
    collected = parse_collected(text)
    failed_nodes = parse_failed_nodes(text)

    junit = {}
    conflicts: list[str] = []
    log_counts = dict(counts)
    if args.junit:
        junit = parse_junit(Path(args.junit))
        totals = junit["totals"]
        if totals:
            collected = totals["tests"]
            for log_key, junit_key in (("failed", "failures"), ("errors", "errors"), ("skipped", "skipped")):
                if log_counts.get(log_key, 0) != totals[junit_key]:
                    conflicts.append(
                        f"{log_key}: log summary={log_counts.get(log_key, 0)} junit={totals[junit_key]}"
                    )
            counts["failed"] = totals["failures"]
            counts["errors"] = totals["errors"]
            counts["skipped"] = totals["skipped"]
            counts["xfailed"] = len(junit["xfailed"])
            counts["xpassed"] = len(junit["xpassed"])
            passed = totals["tests"] - totals["failures"] - totals["errors"] - totals["skipped"]
            if log_counts.get("passed", 0) != passed:
                conflicts.append(f"passed: log summary={log_counts.get('passed', 0)} junit-derived={passed}")
            counts["passed"] = passed
        if junit["failed"] or junit["error"]:
            failed_nodes = sorted(set(failed_nodes) | set(junit["failed"] + junit["error"]))

    manifest = {
        "label": args.label,
        "evidence_class": args.evidence_class,
        "mode": args.mode,
        "source_sha": args.source_sha,
        "report_sha": args.report_sha,
        "environment": {
            "install": args.install,
            "pythonpath": args.pythonpath,
            "cwd": args.cwd,
            "sys_path0": args.sys_path0,
            "python_version": args.python_version,
            "pytest_version": args.pytest_version,
        },
        "invocation": args.invocation,
        "counts": {**counts, "collected": collected},
        "summary_line": summary_line,
        "exit_code": args.exit_code,
        "arion_file": args.arion_file,
        "child_attestation": args.child_attestation == "yes",
        "failed_nodes": failed_nodes,
        "skipped_nodes": junit.get("skipped", []),
        "xfailed_nodes": junit.get("xfailed", []),
        "node_id_source": "junit" if args.junit else "log-locators",
        "counts_source": "junit-totals" if (junit or {}).get("totals") else "log-summary",
        "junit_totals": (junit or {}).get("totals") or None,
        "counts_conflicts": conflicts,
        "log_summary_counts": log_counts,
        "log": Path(args.log).name,
        "junit": Path(args.junit).name if args.junit else None,
    }
    Path(args.out).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: manifest[k] for k in ("label", "counts", "exit_code")}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
