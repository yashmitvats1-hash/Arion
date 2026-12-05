#!/usr/bin/env python
"""Run the canonical outcome contract gate against one or more source trees.

    python docs/canonical-outcome-truth/scripts/contract_probe.py \
        main=/home/user/Arion pr30=/tmp/arion_wt/pr30@5c77a23 ...

For every ``label=path[@commit]`` the script

  1. copies ``tests/test_canonical_outcome_contract.py`` into the tree as
     ``tests/zz_tmp_canonical_outcome_contract.py`` (and always removes it),
  2. runs it twice with the repository's own ``tests/conftest.py`` and code:
       gate mode    ``--runxfail``  - every clause asserted
       normal mode  (default)       - baseline defects are strict xfail
  3. writes ``results/contract_<label>.json`` with the per-test outcome and
     the first failing assertion of every test.

No branch is checked out, merged or modified: the trees are read-only inputs
(``git archive`` extracts). Use ``--matrix`` to (re)build
``results/contract_matrix.md`` from the JSON files.

The interpreter must have pytest; set ``PYTEST_PYTHON`` to choose one.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
REPO = SCRIPTS.parents[2]
TEST_FILE = REPO / "tests" / "test_canonical_outcome_contract.py"
RESULTS = SCRIPTS.parent / "results"
COPY_NAME = "zz_tmp_canonical_outcome_contract.py"

# label -> (tree, commit) for the trees this repository has already extracted.
KNOWN = {
    "main": (REPO, "8e490ef"),
    "9589780": ("/tmp/arion_wt/f03_12", "9589780"),
    "pr21": ("/tmp/arion_wt/pr21", "1bbad35"),
    "pr25": ("/tmp/arion_wt/pr25", "7c3bce9"),
    "pr27": ("/tmp/arion_wt/pr27", "563f7f4"),
    "pr28": ("/tmp/arion_wt/pr28b", "32c945d"),
    "pr29": ("/tmp/arion_wt/pr29b", "8bdff5f"),
    "pr30": ("/tmp/arion_wt/pr30", "5c77a23"),
    "agent4": ("/tmp/arion_wt/agent4b", "6e56856"),
    "agent10": ("/tmp/arion_wt/agent10b", "198f356"),
    "agent12": ("/tmp/arion_wt/agent12", "b86f960"),
}


def _pytest_version(python: str, env: dict[str, str]) -> str:
    out = subprocess.run([python, "-c", "import pytest; print(pytest.__version__)"],
                         capture_output=True, text=True, env=env)
    return out.stdout.strip() or "unknown"


def run_tree(label: str, tree: Path, commit: str, python: str) -> dict:
    if not tree.is_dir():
        raise SystemExit(f"{label}: no such tree {tree}")
    RESULTS.mkdir(parents=True, exist_ok=True)
    copy = tree / "tests" / COPY_NAME
    shutil.copyfile(TEST_FILE, copy)
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join([str(tree), str(SCRIPTS)])
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env.pop("CONTRACT_REPORT", None)
    report = {"label": label, "tree": str(tree), "commit": commit,
              "python": platform.python_version(),
              "pytest": _pytest_version(python, env),
              "test_file_sha256": hashlib.sha256(TEST_FILE.read_bytes()).hexdigest(),
              "test_file": "tests/test_canonical_outcome_contract.py"}
    try:
        for mode, extra in (("gate", ["--runxfail"]), ("normal", [])):
            target = RESULTS / f".tmp_{label}_{mode}.json"
            env["CONTRACT_REPORT"] = str(target)
            command = [python, "-m", "pytest", "-p", "no:cacheprovider",
                       "-p", "contract_report_plugin", "-o", "addopts=", "-q",
                       "--tb=short", *extra, f"tests/{COPY_NAME}"]
            started = time.time()
            proc = subprocess.run(command, cwd=tree, env=env, capture_output=True, text=True)
            elapsed = round(time.time() - started, 2)
            payload = json.loads(target.read_text(encoding="utf-8")) if target.exists() else {
                "exit_code": proc.returncode, "counts": {}, "tests": [],
                "error": (proc.stderr or proc.stdout)[-2000:]}
            target.unlink(missing_ok=True)
            payload["wall_s"] = elapsed
            payload["command"] = " ".join(command[2:])
            report[mode] = payload
    finally:
        copy.unlink(missing_ok=True)
    RESULTS.mkdir(parents=True, exist_ok=True)
    out = RESULTS / f"contract_{label}.json"
    out.write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


def _cell(status: str) -> str:
    return {"passed": "P", "failed": "F", "error": "E", "skipped": "S",
            "xfailed": "x", "xpassed_strict": "X", "unknown": "?"}.get(status, "?")


def build_matrix(labels: list[str]) -> str:
    reports = {}
    for label in labels:
        path = RESULTS / f"contract_{label}.json"
        if path.exists():
            reports[label] = json.loads(path.read_text(encoding="utf-8"))
    if not reports:
        raise SystemExit("no result files to build a matrix from")
    tests: list[str] = []
    for label in labels:
        for entry in reports[label]["gate"]["tests"]:
            if entry["test"] not in tests:
                tests.append(entry["test"])
    lines = [
        "# Canonical outcome contract — gate-mode matrix",
        "",
        "Generated by `scripts/contract_probe.py --matrix`. `P` pass, `F` fail, "
        "`E` error, `S` skipped. Gate mode (`--runxfail`) asserts every clause.",
        "",
        "| test | " + " | ".join(f"`{label}`" for label in labels) + " |",
        "|---|" + "---|" * len(labels),
    ]
    for test in tests:
        row = [test]
        for label in labels:
            status = {e["test"]: e["status"] for e in reports[label]["gate"]["tests"]}.get(test)
            row.append(_cell(status) if status else "–")
        lines.append("| " + " | ".join(row) + " |")
    lines += ["", "| tree | commit | gate: passed / failed / error / skipped | normal: passed / xfailed / strict-xpass / other |",
              "|---|---|---|---|"]
    for label in labels:
        report = reports[label]
        gate, normal = report["gate"]["counts"], report["normal"]["counts"]
        lines.append(
            f"| `{label}` | `{report['commit']}` | "
            f"{gate.get('passed', 0)} / {gate.get('failed', 0)} / {gate.get('error', 0)} / {gate.get('skipped', 0)} | "
            f"{normal.get('passed', 0)} / {normal.get('xfailed', 0)} / {normal.get('xpassed_strict', 0)} / "
            f"{sum(v for k, v in normal.items() if k not in ('passed', 'xfailed', 'xpassed_strict'))} |")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("targets", nargs="*",
                        help="label=path[@commit]; defaults to every known tree that exists")
    parser.add_argument("--matrix", action="store_true",
                        help="only rebuild results/contract_matrix.md from existing JSON")
    parser.add_argument("--python", default=os.environ.get("PYTEST_PYTHON", sys.executable))
    args = parser.parse_args()

    targets: list[tuple[str, Path, str]] = []
    if args.targets:
        for item in args.targets:
            label, _, rest = item.partition("=")
            path, _, commit = rest.partition("@")
            targets.append((label, Path(path), commit or "unknown"))
    else:
        for label, (path, commit) in KNOWN.items():
            if Path(path).is_dir():
                targets.append((label, Path(path), commit))

    if not args.matrix:
        for label, tree, commit in targets:
            report = run_tree(label, tree, commit, args.python)
            gate, normal = report["gate"]["counts"], report["normal"]["counts"]
            print(f"{label:8s} {commit:8s} gate {gate.get('passed', 0):2d}P "
                  f"{gate.get('failed', 0):2d}F {gate.get('error', 0):2d}E "
                  f"{gate.get('skipped', 0):2d}S | normal {normal.get('passed', 0):2d}P "
                  f"{normal.get('xfailed', 0):2d}x {normal.get('xpassed_strict', 0):2d}X "
                  f"({report['gate'].get('wall_s')} s)")
    labels = [label for label, _, _ in targets] or list(KNOWN)
    matrix = build_matrix(labels)
    (RESULTS / "contract_matrix.md").write_text(matrix, encoding="utf-8")
    print(f"matrix -> {RESULTS / 'contract_matrix.md'}")


if __name__ == "__main__":
    main()
