#!/usr/bin/env python3
"""Fresh-01 / Issue #79 — decide whether a green pytest run is *evidence*.

A tally line is not a gate result. This checker takes the run's log, the node set
the tree was expected to collect, the process exit code and an explicit skip
policy, and returns PASS only when the arithmetic, the coverage and the skip set
all agree. It is read-only and never executes anything.

    run_integrity.py --log RUN.log --expected collected.txt --exit-code 0 \
        [--command "..."] [--skips declared-skips.txt] \
        [--allow-skip GLOB]... [--forbid GLOB]... [--allow-xpass]

Exit: 0 PASS, 1 FAIL, 2 usage error.
"""
from __future__ import annotations

import argparse
import fnmatch
import re
import sys

TALLY_RE = re.compile(
    r"(?P<passed>\d+) passed(?:, (?P<failed>\d+) failed)?(?:, (?P<error>\d+) error(?:s)?)?"
    r"(?:, (?P<skipped>\d+) skipped)?(?:, (?P<xfailed>\d+) xfailed)?(?:, (?P<xpassed>\d+) xpassed)?")
SKIP_RE = re.compile(r"^SKIPPED \[(?P<n>\d+)\] (?P<file>[^:]+):(?P<line>\d+): (?P<reason>.*)$")
# Options that make a run a subset, and therefore unable to certify a gate.
PARTIAL_FLAGS = ("-k ", "--deselect", "--ignore=", "--maxfail", "--lf", "--last-failed", " -x", "--durations-min")


def forms(node: str) -> tuple[str, ...]:
    """The three spellings a policy file may use for one node id."""
    path, _, rest = node.partition("::")
    dotted_path = path[:-3].replace("/", ".") if path.endswith(".py") else path.replace("/", ".")
    return (node, f"{dotted_path}::{rest}", f"{dotted_path}.{rest}")


def matches(pattern: str, node: str) -> bool:
    return any(fnmatch.fnmatchcase(f, pattern) for f in forms(node))


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", required=True)
    ap.add_argument("--expected", required=True, help="collected node ids for the tested tree")
    ap.add_argument("--exit-code", type=int, required=True)
    ap.add_argument("--command", default="")
    ap.add_argument("--skips", help="declared skipped node ids (one per line)")
    ap.add_argument("--allow-skip", action="append", default=[])
    ap.add_argument("--forbid", action="append", default=[])
    ap.add_argument("--allow-xpass", action="store_true")
    a = ap.parse_args(argv)

    try:
        log = open(a.log, encoding="utf-8", errors="replace").read().splitlines()
        expected = [ln.strip() for ln in open(a.expected, encoding="utf-8") if "::" in ln]
    except OSError as exc:
        print(f"USAGE-ERROR: {exc}", file=sys.stderr)
        return 2

    findings: list[str] = []

    tallies = [m for m in (TALLY_RE.search(ln) for ln in log) if m]
    if not tallies:
        print("FAIL  no tally line found in the log — a run that reports no counts is not a result")
        return 1
    t = tallies[-1]
    g = lambda k: int(t.group(k) or 0)  # noqa: E731
    passed, failed, error, skipped = g("passed"), g("failed"), g("error"), g("skipped")
    xfailed, xpassed = g("xfailed"), g("xpassed")

    skips = []
    for ln in log:
        m = SKIP_RE.match(ln)
        if m:
            for _ in range(int(m.group("n"))):
                skips.append((m.group("file").strip(), int(m.group("line")), m.group("reason")))

    declared = None
    if a.skips:
        declared = [ln.strip() for ln in open(a.skips, encoding="utf-8") if "::" in ln]

    total = passed + failed + error + skipped + xfailed + xpassed
    if total != len(expected):
        findings.append(f"COVERAGE {total} reported outcomes vs {len(expected)} collected nodes — "
                        f"tests appeared or disappeared relative to the tested tree")

    if a.exit_code != 0:
        findings.append(f"EXIT_CODE pytest exited {a.exit_code}")
    if failed or error:
        findings.append(f"FAILURES {failed} failed / {error} error while the exit code was {a.exit_code}")
    if xpassed and not a.allow_xpass:
        findings.append(f"XPASS {xpassed} node(s) marked xfail passed — the marker is now a false claim")
    if xfailed:
        findings.append(f"XFAIL_NOTE {xfailed} node(s) reported as expected-failure; verify each is a "
                        f"declared defect, not absorbed breakage")
    if skipped and not skips:
        findings.append(f"SKIPS_HIDDEN {skipped} skipped but the log carries no SKIPPED lines "
                        f"(run without -rs/-rxX): the skips cannot be audited")

    if declared is not None:
        if len(declared) != skipped:
            findings.append(f"SKIP_SET {len(declared)} declared skip nodes vs {skipped} skipped in the log")
        by_file_decl = {}
        for n in declared:
            by_file_decl[n.split("::")[0]] = by_file_decl.get(n.split("::")[0], 0) + 1
        by_file_log = {}
        for f, _, _ in skips:
            by_file_log[f] = by_file_log.get(f, 0) + 1
        if by_file_decl != by_file_log:
            findings.append(f"SKIP_FILES declared {by_file_decl} vs log {by_file_log}")
        for n in declared:
            if n not in expected:
                findings.append(f"SKIP_UNCOLLECTED declared skip {n} is not in the collected set")
            if any(matches(p, n) for p in a.forbid):
                findings.append(f"SKIP_FORBIDDEN {n} matches a forbidden pattern")
            elif not any(matches(p, n) for p in a.allow_skip):
                findings.append(f"SKIP_UNAPPROVED {n} matches no allowed pattern")

    for flag in PARTIAL_FLAGS:
        if flag in f" {a.command} ":
            findings.append(f"PARTIAL_RUN command contains '{flag.strip()}' — a subset run cannot certify a gate")

    w = sys.stdout.write
    w("run integrity check\n")
    w(f"  log          : {a.log}\n")
    w(f"  expected     : {len(expected)} collected nodes\n")
    w(f"  command      : {a.command or '(not supplied)'}\n")
    w(f"  counts       : {passed} passed, {failed} failed, {error} error, {skipped} skipped, "
      f"{xfailed} xfailed, {xpassed} xpassed  (exit {a.exit_code})\n")
    w(f"  skips seen   : {len(skips)}\n")

    hard = [f for f in findings if not f.startswith("XFAIL_NOTE")]
    for f in findings:
        w(f"  - {f}\n")
    verdict = "PASS" if not hard else "FAIL"
    w(f"\nVERDICT: {verdict}\n")
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
