"""Agent 2 — gate-matrix runner and native-suite count parser (read-only w.r.t. production).

Subcommands
-----------
``native <log>``
    Derive passed/skipped/xfail/failed counts from a full-suite ``pytest -q -ra`` log
    (the full suite prints no summary line; counts come from the progress characters).

``gates <tree> <out> [--runxfail] [--gate-src <tests-dir>]``
    Run the four release-gate modules in ``<tree>``:
    ``test_round21_outcome_truth.py``, ``test_round22_false_success_loop.py``,
    ``test_round3_coordination_gates.py`` and ``test_issue18_audit_regressions.py``.
    With ``--gate-src`` the three round modules are copied from that directory into
    ``<tree>/tests`` first (they must be byte-identical PR #30 @3309d2c copies), and the
    issue-18 file is copied only when the tree has none.  Production files are never touched.
    The tree must be a disposable worktree: the copies stay in it.

``collect <tree>``
    Print the collected-case count of each gate module.

Example
-------
    python agent02_gate_matrix.py native /tmp/native-rebase.log
    python agent02_gate_matrix.py gates /tmp/wt-pr31 /tmp/gates-pr31.txt --runxfail --gate-src /tmp/wt-rebase/tests
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

PY = sys.executable
ROUND_MODULES = ("test_round21_outcome_truth.py", "test_round22_false_success_loop.py",
                 "test_round3_coordination_gates.py")
ISSUE18 = "test_issue18_audit_regressions.py"


def native(log: Path) -> int:
    lines = log.read_text(errors="replace").splitlines()
    prog = [l for l in lines if re.match(r"^([.sxXFEu]+)\s+\[\s*\d+%\]$", l.strip())]
    chars = "".join(re.match(r"^([.sxXFEu]+)", l.strip()).group(1) for l in prog)
    c = Counter(chars)
    print(f"collected={len(chars)} passed={c.get('.', 0)} skipped={c.get('s', 0)} "
          f"xfailed={c.get('x', 0)} xpassed={c.get('X', 0)} failed={c.get('F', 0)} "
          f"errors={c.get('E', 0)}")
    for l in lines:
        if l.startswith(("SKIPPED", "XFAIL", "XPASS", "FAILED", "ERROR")):
            print("  " + l[:200])
    tail = [l for l in lines if l.startswith("exit=")]
    if tail:
        print(tail[-1])
    return 0


def gates(tree: Path, out: Path, runxfail: bool, gate_src: Path | None) -> int:
    tests = tree / "tests"
    files = []
    if gate_src is not None:
        for name in ROUND_MODULES:
            shutil.copyfile(gate_src / name, tests / name)
        if not (tests / ISSUE18).exists():
            shutil.copyfile(gate_src / ISSUE18, tests / ISSUE18)
    for name in (*ROUND_MODULES, ISSUE18):
        files.append(str(tests / name))
    cmd = [PY, "-m", "pytest", "-o", "addopts=", "-q", "-ra", "-p", "no:cacheprovider", *files]
    if runxfail:
        cmd.append("--runxfail")
    p = subprocess.run(cmd, cwd=tree, capture_output=True, text=True,
                       env={**__import__("os").environ, "PYTHONPATH": str(tree), "NO_COLOR": "1"})
    out.write_text(p.stdout + p.stderr + f"exit={p.returncode}\n")
    print(f"{tree.name}: exit={p.returncode} -> {out}")
    return 0


def collect(tree: Path) -> int:
    files = [str(tree / "tests" / n) for n in (*ROUND_MODULES, ISSUE18)]
    p = subprocess.run([PY, "-m", "pytest", "-o", "addopts=", "--collect-only", "-q", "-p", "no:cacheprovider", *files],
                       cwd=tree, capture_output=True, text=True,
                       env={**__import__("os").environ, "PYTHONPATH": str(tree), "NO_COLOR": "1"})
    for l in (p.stdout + p.stderr).splitlines():
        if re.match(r"^tests/.*: \d+$", l):
            print(l)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("native"); a.add_argument("log", type=Path)
    b = sub.add_parser("gates"); b.add_argument("tree", type=Path); b.add_argument("out", type=Path)
    b.add_argument("--runxfail", action="store_true"); b.add_argument("--gate-src", type=Path)
    c = sub.add_parser("collect"); c.add_argument("tree", type=Path)
    args = ap.parse_args()
    if args.cmd == "native":
        return native(args.log)
    if args.cmd == "gates":
        return gates(args.tree.resolve(), args.out, args.runxfail, args.gate_src)
    return collect(args.tree.resolve())


if __name__ == "__main__":
    raise SystemExit(main())
