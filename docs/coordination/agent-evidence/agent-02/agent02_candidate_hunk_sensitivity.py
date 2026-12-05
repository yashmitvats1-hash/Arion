"""Agent 2 — Issue #61: hunk-excision sensitivity of the named gates on the canonical candidate.

Question answered: the candidate removed every strict xfail from the Round-2/3 gate modules.
Is each named gate now an ordinary pass *because of the ported production change*, and does the
gate notice when that change is taken away?

Method (all in a disposable worktree; production files are restored after every mutation):

1. collect the named gate nodes from the candidate's own gate registries
   (``*_FIXED_GATES``) plus the named gates that already passed (``g04``, ``c09``);
2. run exactly those nodes under ``coverage`` and keep the production lines they execute;
3. take every added hunk of ``git diff -U0 <base> <candidate> -- arion`` that the named gates
   execute; delete the hunk's added lines, compile-check the file, run the named gate nodes;
4. classify: LETHAL (at least one named gate node fails or errors), GREEN (every named gate
   node still passes -> the hunk is not load-bearing for the named gates), INCONCLUSIVE
   (the file no longer compiles / the run times out);
5. GREEN hunks are re-run against the wider gate set (the three round modules, the issue-18
   file and the candidate's three new gate files) to see whether any other test notices.

Usage:
    python agent02_candidate_hunk_sensitivity.py <disposable-tree> <base-sha> <candidate-sha> <out.txt>
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

PY = sys.executable
MAX_HUNK = 60
RUN_TIMEOUT = 420


def git(tree: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=tree, capture_output=True, text=True, check=True).stdout


def collect_nodes(tree: Path) -> list[str]:
    """The named round gates, selected by test-name prefix (see agent02_named_gate_nodes.py)."""
    prefix = {
        "tests/test_round3_coordination_gates.py": ("test_g01_", "test_g02_", "test_g03_", "test_g04_", "test_g06_"),
        "tests/test_round21_outcome_truth.py": ("test_c03_", "test_c05_", "test_c07_", "test_c09_", "test_c11_", "test_c12_"),
        "tests/test_round22_false_success_loop.py": ("test_c08_",),
    }
    out = subprocess.run([PY, "-m", "pytest", "-o", "addopts=", "--collect-only", "-q", "-p", "no:cacheprovider",
                          *prefix], cwd=tree, capture_output=True, text=True,
                         env={**os.environ, "PYTHONPATH": str(tree), "NO_COLOR": "1"}).stdout
    nodes = []
    for line in out.splitlines():
        if "::" not in line:
            continue
        mod, _, rest = line.strip().partition("::")
        if mod in prefix and rest.startswith(prefix[mod]):
            nodes.append(line.strip())
    return sorted(set(nodes))


def collect_round3(tree: Path) -> list[str]:
    """The named gates that the first sensitivity run did not cover: R3-G01/G02/G03/G04/G06, R21-C09 and the
    second R22-C08 node."""
    wanted = {
        "tests/test_round3_coordination_gates.py": ("test_g01_", "test_g02_", "test_g03_", "test_g04_", "test_g06_"),
        "tests/test_round21_outcome_truth.py": ("test_c09_",),
        "tests/test_round22_false_success_loop.py": ("test_c08_concurrent_crash_leaves_a_required_step_non_terminal",),
    }
    out = subprocess.run([PY, "-m", "pytest", "-o", "addopts=", "--collect-only", "-q", "-p", "no:cacheprovider",
                          *wanted], cwd=tree, capture_output=True, text=True,
                         env={**os.environ, "PYTHONPATH": str(tree), "NO_COLOR": "1"}).stdout
    nodes = []
    for line in out.splitlines():
        if "::" not in line:
            continue
        mod, _, rest = line.strip().partition("::")
        if mod in wanted and rest.startswith(wanted[mod]):
            nodes.append(line.strip())
    return sorted(set(nodes))


def run_nodes(tree: Path, nodes: list[str], files: list[str] | None = None) -> tuple[int, dict[str, str], str]:
    target = files if files is not None else nodes
    cmd = [PY, "-m", "pytest", "-o", "addopts=", "-q", "-rA", "--tb=no", "-p", "no:cacheprovider", *target]
    try:
        p = subprocess.run(cmd, cwd=tree, capture_output=True, text=True, timeout=RUN_TIMEOUT,
                           env={**os.environ, "PYTHONPATH": str(tree), "NO_COLOR": "1"})
    except subprocess.TimeoutExpired:
        return 124, {}, "TIMEOUT"
    outcomes: dict[str, str] = {}
    for line in (p.stdout + p.stderr).splitlines():
        m = re.match(r"^(PASSED|FAILED|ERROR|SKIPPED|XFAIL|XPASS) (\S+)", line.strip())
        if m:
            outcomes[m.group(2)] = m.group(1)
    return p.returncode, outcomes, (p.stdout + p.stderr)[-1500:]


def added_ranges(tree: Path, base: str, cand: str) -> dict[str, list[tuple[int, int, str]]]:
    diff = git(tree, "diff", "-U0", base, cand, "--", "arion")
    ranges: dict[str, list[tuple[int, int, str]]] = {}
    cur = None
    for line in diff.splitlines():
        if line.startswith("+++ b/"):
            cur = line[6:]
            ranges.setdefault(cur, [])
        elif line.startswith("@@") and cur:
            m = re.match(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@ (.*)$", line)
            if not m:
                continue
            start, count = int(m.group(1)), int(m.group(2) or 1)
            if count == 0:
                continue
            ranges[cur].append((start, start + count - 1, m.group(3)[:90]))
    return ranges


def collect_issue18(tree: Path) -> list[str]:
    out = subprocess.run([PY, "-m", "pytest", "-o", "addopts=", "--collect-only", "-q", "-p", "no:cacheprovider",
                          "tests/test_issue18_audit_regressions.py"], cwd=tree, capture_output=True, text=True,
                         env={**os.environ, "PYTHONPATH": str(tree), "NO_COLOR": "1"}).stdout
    return sorted({l.strip() for l in out.splitlines() if "::" in l and "NOTSET" not in l})


def main() -> int:
    tree, base, cand, out = Path(sys.argv[1]).resolve(), sys.argv[2], sys.argv[3], Path(sys.argv[4])
    mode = sys.argv[5] if len(sys.argv) > 5 else "round"
    nodes = {"issue18": collect_issue18, "round3": collect_round3}.get(mode, collect_nodes)(tree)
    lines = [f"# named gate nodes on {cand} ({len(nodes)}):"]
    lines += ["  " + n for n in nodes]
    rc, base_outcomes, tail = run_nodes(tree, nodes)
    lines.append(f"# baseline named-gate run: exit={rc} "
                 f"passed={sum(1 for v in base_outcomes.values() if v == 'PASSED')} "
                 f"other={sorted(n for n, v in base_outcomes.items() if v != 'PASSED')}")
    if rc != 0 or any(v != "PASSED" for v in base_outcomes.values()):
        # the empty-parameter node is excluded from the node list, so any non-PASSED node is a real problem
        lines.append("# BASELINE NOT CLEAN — sensitivity results are not interpretable")
        out.write_text("\n".join(lines) + "\n" + tail)
        return 1
    # coverage of the named gates
    cov = subprocess.run([PY, "-m", "coverage", "run", "--include=arion/*", "-m", "pytest", "-o", "addopts=",
                          "-q", "--tb=no", "-p", "no:cacheprovider", *nodes], cwd=tree, capture_output=True,
                         text=True, env={**os.environ, "PYTHONPATH": str(tree), "NO_COLOR": "1"})
    subprocess.run([PY, "-m", "coverage", "json", "-o", "/tmp/a02-cov.json", "-q"], cwd=tree, capture_output=True)
    data = json.loads(Path("/tmp/a02-cov.json").read_text())
    executed = {f: set(v.get("executed_lines", [])) for f, v in data["files"].items()}
    lines.append(f"# coverage run exit={cov.returncode}; files with executed lines: {len(executed)}")
    ranges = added_ranges(tree, base, cand)
    wide = ["tests/test_round21_outcome_truth.py", "tests/test_round22_false_success_loop.py",
            "tests/test_round3_coordination_gates.py", "tests/test_issue18_audit_regressions.py",
            "tests/test_round3_release_gates.py", "tests/test_canonical_outcome_contract.py",
            "tests/test_false_success_end_to_end.py"]
    total = lethal = green = inconclusive = skipped = 0
    for rel, hunks in sorted(ranges.items()):
        path = tree / rel
        exec_lines = executed.get(rel, set())
        orig = path.read_text().splitlines(keepends=True)
        for start, end, ctx in hunks:
            hit = [n for n in range(start, end + 1) if n in exec_lines]
            if not hit or end - start + 1 > MAX_HUNK:
                skipped += 1
                continue
            total += 1
            mutated = orig[:start - 1] + orig[end:]
            path.write_text("".join(mutated))
            try:
                compile("".join(mutated), rel, "exec")
            except SyntaxError as exc:
                path.write_text("".join(orig))
                inconclusive += 1
                lines.append(f"INCONCLUSIVE {rel}:{start}-{end} ({end - start + 1} lines, {len(hit)} executed) "
                             f"compile: {exc.msg}")
                continue
            t0 = time.time()
            rc, outcomes, tail = run_nodes(tree, nodes)
            bad = sorted(n for n, v in outcomes.items() if v != "PASSED" and "NOTSET" not in n)
            missing = sorted(set(nodes) - set(outcomes))
            if rc == 124:
                inconclusive += 1
                lines.append(f"INCONCLUSIVE {rel}:{start}-{end} timeout")
            elif bad or missing or rc != 0:
                lethal += 1
                lines.append(f"LETHAL {rel}:{start}-{end} ({end - start + 1} lines, {len(hit)} executed, "
                             f"{time.time() - t0:.1f}s) kills {len(bad) + len(missing)}: "
                             + "; ".join((bad + missing)[:8]))
            else:
                green += 1
                wrc, wout, _ = run_nodes(tree, [], files=wide)
                wbad = sorted(n for n, v in wout.items() if v not in ("PASSED", "SKIPPED"))
                lines.append(f"GREEN {rel}:{start}-{end} ({end - start + 1} lines, {len(hit)} executed, "
                             f"{time.time() - t0:.1f}s) named gates still pass; wide set exit={wrc} "
                             f"non-pass={len(wbad)}: " + "; ".join(wbad[:6]))
            path.write_text("".join(orig))
    lines.append(f"# hunks executed by the named gates and tried: {total}; LETHAL={lethal}; GREEN={green}; "
                 f"INCONCLUSIVE={inconclusive}; not tried (not executed by the named gates or >{MAX_HUNK} lines)={skipped}")
    out.write_text("\n".join(lines) + "\n")
    subprocess.run(["git", "checkout", "--", "arion"], cwd=tree)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
