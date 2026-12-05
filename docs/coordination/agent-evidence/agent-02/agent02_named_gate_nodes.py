"""Agent 2 — Issue #61: exact pytest node ids and outcomes of the named gates on a candidate tree.

Named gates (Issue #61): R3-G01, R3-G03, R3-G04, R3-G06; R21-C03, R21-C07, R21-C09, R21-C11 (legacy and
poisoned belief); R22-C08.  R3-G02, R21-C05 and R21-C12 are included because the candidate's own gate
registries list them as fixed on the same SHA.  F05-F12 are the issue-18 ``test_issue18_fixed_invariant``
parameters.

Usage: python agent02_named_gate_nodes.py <tree> <out.txt>
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

PY = sys.executable
PREFIX = {
    "tests/test_round3_coordination_gates.py": ("test_g01_", "test_g02_", "test_g03_", "test_g04_", "test_g06_"),
    "tests/test_round21_outcome_truth.py": ("test_c03_", "test_c05_", "test_c07_", "test_c09_", "test_c11_", "test_c12_"),
    "tests/test_round22_false_success_loop.py": ("test_c08_",),
}


def run(tree: Path, args: list[str]) -> str:
    p = subprocess.run([PY, "-m", "pytest", "-o", "addopts=", "-p", "no:cacheprovider", *args], cwd=tree,
                       capture_output=True, text=True,
                       env={**os.environ, "PYTHONPATH": str(tree), "NO_COLOR": "1"})
    return p.stdout + p.stderr


def main() -> int:
    tree, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
    mods = list(PREFIX)
    collected = run(tree, ["--collect-only", "-q", *mods])
    nodes: dict[str, list[str]] = {}
    for line in collected.splitlines():
        if "::" not in line:
            continue
        mod, _, rest = line.strip().partition("::")
        if mod in PREFIX and rest.startswith(PREFIX[mod]):
            nodes.setdefault(mod, []).append(line.strip())
    lines = [f"# tree: {tree}  HEAD: " + subprocess.run(["git", "rev-parse", "HEAD"], cwd=tree, capture_output=True,
                                                       text=True).stdout.strip()]
    total = sum(len(v) for v in nodes.values())
    lines.append(f"# named round-gate nodes collected: {total}")
    for mod in mods:
        lines.append(f"## {mod}: {len(nodes.get(mod, []))} nodes")
        lines += ["  " + n for n in nodes.get(mod, [])]
    allnodes = [n for v in nodes.values() for n in v]
    for label, extra in (("default", []), ("--runxfail", ["--runxfail"])):
        res = run(tree, ["-v", "--tb=no", "-rA", *extra, *allnodes])
        outcomes = []
        for line in res.splitlines():
            m = re.match(r"^(\S+::\S+) (PASSED|FAILED|SKIPPED|XFAIL|XPASS|ERROR)\b", line.strip())
            if m:
                outcomes.append((m.group(1), m.group(2)))
        counts: dict[str, int] = {}
        for _, o in outcomes:
            counts[o] = counts.get(o, 0) + 1
        summary = next((l for l in reversed(res.splitlines()) if re.search(r"\bpassed|failed|skipped|xfailed", l)), "")
        lines.append(f"## run {label}: {counts} :: {summary.strip()[:120]}")
        lines += [f"  {o} {n}" for n, o in outcomes]
    # issue-18 F05-F12
    res = run(tree, ["-v", "--tb=no", "-rA", "tests/test_issue18_audit_regressions.py"])
    lines.append("## tests/test_issue18_audit_regressions.py (F05-F12 and controls), default mode")
    for line in res.splitlines():
        m = re.match(r"^(\S+::\S+) (PASSED|FAILED|SKIPPED|XFAIL|XPASS|ERROR)\b", line.strip())
        if m:
            lines.append(f"  {m.group(2)} {m.group(1)}")
        elif line.startswith(("SKIPPED", "XFAIL", "XPASS")):
            lines.append("  " + line.strip()[:200])
    summary = next((l for l in reversed(res.splitlines()) if re.search(r"\bpassed|failed|skipped|xfailed", l)), "")
    lines.append("  summary: " + summary.strip()[:120])
    # marker census
    lines.append("## xfail / skip marker census in the candidate's gate files")
    for mod in [*mods, "tests/test_issue18_audit_regressions.py"]:
        src = (tree / mod).read_text()
        marks = re.findall(r"@pytest\.mark\.(xfail|skip\w*|skipif)", src)
        strict = len(re.findall(r"strict=True", src))
        lines.append(f"  {mod}: marker lines={len(marks)} strict=True={strict}")
    out.write_text("\n".join(lines) + "\n")
    print(f"{tree.name}: {total} named nodes -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
