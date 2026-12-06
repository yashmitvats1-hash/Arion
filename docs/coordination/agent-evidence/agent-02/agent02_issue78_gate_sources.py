#!/usr/bin/env python3
"""Agent 2 (Issue #78, Phase A) - production source attribution for named gate nodes.

For every pytest target given on stdin (one node id or file path per line) run it once under
coverage in a detached tree of the frozen SHA and record

  * the pytest outcome line and exit code (ordinary pass / fail / skip / xfail / error),
  * the production files under ``arion/`` that the node executed (parent process only; a
    child spawned by the node is NOT measured), with the number of executed statements,
  * the first production line executed in each of the top files (a locator, not a claim
    about which line enforces the requirement).

Usage:  agent02_issue78_gate_sources.py <tree> <out.txt> <targets.txt> [--top N]

The tree is never modified: coverage data is written to a temporary directory, pytest runs
with ``-p no:cacheprovider``.
"""
from __future__ import annotations

import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import time


def main() -> int:
    if len(sys.argv) < 4:
        print(__doc__, file=sys.stderr)
        return 2
    tree = pathlib.Path(sys.argv[1]).resolve()
    out = pathlib.Path(sys.argv[2])
    targets = [ln.strip() for ln in pathlib.Path(sys.argv[3]).read_text().splitlines()
               if ln.strip() and not ln.startswith("#")]
    top = 8
    if "--top" in sys.argv:
        top = int(sys.argv[sys.argv.index("--top") + 1])
    from coverage import CoverageData  # imported here so --help works without coverage

    tmp = pathlib.Path(tempfile.mkdtemp(prefix="a02-src-"))
    lines: list[str] = []
    lines.append("# Agent 2 evidence - production source attribution for named gates (Issue #78 Phase A)")
    lines.append(f"# tree={tree} python={sys.version.split()[0]}")
    lines.append("# runner: agent02_issue78_gate_sources.py; per target: "
                 "`python -m coverage run --context=<id> --source=arion --branch -m pytest "
                 "-q -o addopts= -p no:cacheprovider <target>` with PYTHONPATH=<tree>")
    lines.append("# coverage is PARENT-PROCESS ONLY: a child process spawned by the node is not measured")
    lines.append("# 'files' lists the arion/ modules the node executed, most statements first; "
                 "'locator' is the first executed line of that module")
    lines.append("")
    summary: list[tuple[str, str, int, float, int]] = []
    for i, target in enumerate(targets):
        ctx = f"a02-{i:03d}"
        datafile = tmp / f".coverage-{ctx}"
        env = dict(os.environ, PYTHONPATH=str(tree), COVERAGE_FILE=str(datafile))
        cmd = [sys.executable, "-m", "coverage", "run", f"--context={ctx}",
               "--source=arion", "--branch", "-m", "pytest", "-q", "-o", "addopts=",
               "-p", "no:cacheprovider", target]
        t0 = time.time()
        try:
            proc = subprocess.run(cmd, cwd=str(tree), env=env, capture_output=True,
                                  text=True, timeout=900)
            rc, tail = proc.returncode, (proc.stdout + proc.stderr).strip().splitlines()
        except subprocess.TimeoutExpired:
            rc, tail = 124, ["TIMEOUT after 900 s"]
        elapsed = time.time() - t0
        outcome = ""
        for ln in reversed(tail):
            m = re.search(r"(\d+ (?:passed|failed|skipped|xfailed|error|errors|xfailed))", ln)
            if m:
                outcome = m.group(1)
                break
        if not outcome:
            outcome = tail[-1][:120] if tail else "(no output)"
        files: list[tuple[int, str, str]] = []
        total = 0
        if datafile.exists():
            data = CoverageData(str(datafile))
            # coverage 7.18: CoverageData.read() loads the sqlite file; loads() takes bytes.
            if hasattr(data, "read"):
                data.read()
            else:  # pragma: no cover - older coverage
                data.loads(datafile.read_bytes())
            data.set_query_contexts(ctx)
            for f in data.measured_files():
                if not f.startswith(str(tree / "arion")):
                    continue
                lns = sorted(data.lines(f) or [])
                if not lns:
                    continue
                rel = os.path.relpath(f, tree)
                files.append((len(lns), rel, str(lns[0])))
            total = sum(n for n, _, _ in files)
            files.sort(reverse=True)
            data.close()
        lines.append(f"## {target}")
        lines.append(f"exit={rc} elapsed={elapsed:.1f}s outcome={outcome} "
                     f"arion_statements_executed={total} arion_files_executed={len(files)}")
        for n, rel, first in files[:top]:
            lines.append(f"    {n:5d} stmts  {rel}:{first}")
        if len(files) > top:
            lines.append(f"    ... {len(files) - top} more files")
        lines.append("")
        summary.append((target, outcome, rc, elapsed, total))
        print(f"[{i + 1}/{len(targets)}] {target} -> {outcome} exit={rc} "
              f"files={len(files)} stmts={total}", flush=True)
    lines.append("## summary")
    for target, outcome, rc, elapsed, total in summary:
        lines.append(f"{outcome:>12s} exit={rc} {elapsed:6.1f}s stmts={total:6d}  {target}")
    out.write_text("\n".join(lines) + "\n")
    shutil.rmtree(tmp, ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
