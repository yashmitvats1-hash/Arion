"""Cross-branch evaluation of the false-success chain (research tool).

Extracts each ref into a temporary directory with ``git archive`` (never a
checkout, never a merge, never a worktree inside the repository), copies this
workstream's permanent regression test and benchmark into it, and runs both
against THAT ref's ``arion`` package.

Usage::

    .venv/bin/python -m research.integration.run_false_success_matrix \
        --out research/results/false_success_matrix.json

Refs default to the baseline plus every open implementation branch. Add
``--benchmark`` to also run the 27-scenario learning benchmark per ref.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TEST_FILE = "tests/test_false_success_memory_regression.py"
DEFAULT_REFS = [
    "8e490ef",                              # baseline (main)
    "origin/arena/851b650e-arion",          # F01-F12 integration branch (contains PR #25)
    "origin/arena/8f47cc1a-arion",          # PR #25 F05/F06/F10
    "origin/arena/54b03334-arion",          # PR #27 CI lane (PR #25 + lock file)
    "origin/arena/9ec54f5d-arion",          # PR #29 resource governor + agent-11 guard
    "origin/arena/774aeba4-arion",          # agent-4 long-term memory design + gate
    "origin/arena/b976ac2b-arion",          # agent-10 capability/skill design + gate
    "origin/arena/6e25153b-arion",          # agent-12 bounded collaboration (unwired package)
]

OUTCOME_RE = re.compile(r"^(PASSED|FAILED|XPASS|XFAIL|ERROR)\s+(\S+)")
SUMMARY_RE = re.compile(r"^(\d+) (passed|failed|xfailed|xpassed|error)")


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=REPO, check=True,
                          capture_output=True, text=True).stdout


def _extract(ref: str, dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(["git", "archive", "--format=tar", ref], cwd=REPO,
                          check=True, capture_output=True)
    with tarfile.open(fileobj=__import__("io").BytesIO(proc.stdout)) as tar:
        if sys.version_info >= (3, 12):
            tar.extractall(dest, filter="data")
        else:  # 3.11: git archive output only contains tracked regular files
            tar.extractall(dest)


def _run_test(ref_dir: Path, python: str) -> dict:
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    proc = subprocess.run(
        [python, "-m", "pytest", TEST_FILE, "-q", "--runxfail", "-p", "no:cacheprovider", "-rA"],
        cwd=ref_dir, capture_output=True, text=True, env=env)
    outcomes: dict[str, str] = {}
    for line in proc.stdout.splitlines():
        m = OUTCOME_RE.match(line.strip())
        if m:
            outcomes[Path(m.group(2)).name] = m.group(1).lower()
    return {"exit_code": proc.returncode, "outcomes": outcomes}


def _run_benchmark(ref_dir: Path, python: str) -> dict | None:
    """Per-ref `arion` behaviour, measured with THIS workstream's fixed
    benchmark. The world model, scenarios and scoring are held constant across
    refs; only the ``arion`` package under test changes."""
    out = ref_dir / "bench.json"
    work = ref_dir / "bench_work"
    proc = subprocess.run(
        [python, "-m", "research.benchmark.run_learning_benchmark",
         "--workdir", str(work), "--out", str(out), "--quiet"],
        cwd=ref_dir, capture_output=True, text=True,
        env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
    if proc.returncode != 0 or not out.exists():
        return {"error": (proc.stderr or proc.stdout)[-600:]}
    data = json.loads(out.read_text())
    summary = data.get("summary") or data.get("aggregate") or {}
    keep = ("verified_success_rate", "false_success_rate", "correct_rate",
            "mean_attempts", "mean_tool_calls", "total_skipped_steps",
            "train_success_rate")
    return {arm: {k: s[k] for k in keep if k in s} for arm, s in summary.items()}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refs", nargs="*", default=DEFAULT_REFS)
    ap.add_argument("--out", default=str(REPO / "research/results/false_success_matrix.json"))
    ap.add_argument("--benchmark", action="store_true")
    ap.add_argument("--python", default=str(REPO / ".venv/bin/python"))
    args = ap.parse_args()

    results = {}
    for ref in args.refs:
        with tempfile.TemporaryDirectory(prefix="arion-matrix-") as tmp:
            ref_dir = Path(tmp) / "repo"
            _extract(ref, ref_dir)
            shutil.copy2(REPO / TEST_FILE, ref_dir / TEST_FILE)
            shutil.copytree(REPO / "research", ref_dir / "research",
                            ignore=shutil.ignore_patterns("results", "__pycache__"))
            entry = {"commit": _git("rev-parse", "--short", ref).strip(),
                     "subject": _git("log", "-1", "--format=%s", ref).strip(),
                     "test": _run_test(ref_dir, args.python)}
            if args.benchmark:
                entry["benchmark"] = _run_benchmark(ref_dir, args.python)
            results[ref] = entry
            print(f"{ref:34s} {entry['commit']}  {entry['subject'][:60]}")
            for name, outcome in sorted(entry["test"]["outcomes"].items()):
                print(f"    {outcome:7s} {name}")
            if args.benchmark and entry.get("benchmark"):
                for arm, s in entry["benchmark"].items():
                    if isinstance(s, dict) and "verified_success_rate" in s:
                        print(f"    bench {arm:15s} verified={s['verified_success_rate']:.3f} "
                              f"false={s['false_success_rate']:.3f} "
                              f"attempts={s['mean_attempts']:.2f} "
                              f"skipped={s['total_skipped_steps']}")

    Path(args.out).write_text(json.dumps(results, indent=2))
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
