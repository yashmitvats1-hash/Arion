"""Cross-branch evaluation of the false-success GATES (research tool).

Four agents independently wrote a "permanent end-to-end regression test" for
the same invariant on four different branches. This tool runs every one of
those gate files, unmodified, against every ref under test, so the central
round can compare them on evidence instead of on their docstrings.

Each ref is extracted with ``git archive`` into a temporary directory outside
the repository (never a checkout, never a merge). A gate file that the ref
does not already contain is copied in from its source ref with ``git show``.

Usage::

    .venv/bin/python -m research.integration.run_gate_matrix \\
        --out research/results/false_success_gate_matrix.json
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
OUTCOME_RE = re.compile(r"^(PASSED|FAILED|XPASS|XFAIL|ERROR|SKIPPED)\s+(\S+)")

DEFAULT_REFS = [
    "8e490ef",                        # baseline (main)
    "origin/arena/851b650e-arion",    # agent-6: F01-F12 + memory-layer fix (contains PR #25)
    "origin/arena/9ec54f5d-arion",    # PR #29 resource governor + agent-11 gate
    "origin/arena/774aeba4-arion",    # agent-4 long-term memory design + gate
    "origin/arena/b976ac2b-arion",    # agent-10 capability/skill design + gate
    "origin/arena/6e25153b-arion",    # agent-12 bounded collaboration + gate
    "origin/arena/39a8d010-arion",    # PR #28 agent-9 self-improvement design + gate
    "origin/arena/b359d664-arion",    # agent-3 docs + evidence only (production == baseline)
]

# (label, source ref, path inside that ref)
DEFAULT_GATES = [
    ("agent-01f52669", "WORKTREE", "tests/test_false_success_memory_regression.py"),
    ("agent-01f52669-r2", "WORKTREE", "tests/test_round2_outcome_contract.py"),
    ("agent-11", "origin/arena/9ec54f5d-arion", "tests/test_false_success_regression.py"),
    ("agent-4", "origin/arena/774aeba4-arion",
     "tests/test_agent4_false_success_memory_regression.py"),
    ("agent-10", "origin/arena/b976ac2b-arion", "tests/test_no_false_success_invariant.py"),
    ("agent-6", "origin/arena/851b650e-arion", "tests/test_false_success_memory_invariant.py"),
    # needs arion.collaboration: only importable on the agent-12 branch
    ("agent-12", "origin/arena/6e25153b-arion",
     "tests/test_false_success_memory_reliability_e2e.py"),
    ("agent-9", "origin/arena/39a8d010-arion", "tests/test_false_success_memory_e2e.py"),
]


def _git(*args: str, binary: bool = False):
    proc = subprocess.run(["git", *args], cwd=REPO, check=True, capture_output=True)
    return proc.stdout if binary else proc.stdout.decode()


def _extract(ref: str, dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    raw = _git("archive", "--format=tar", ref, binary=True)
    with tarfile.open(fileobj=__import__("io").BytesIO(raw)) as tar:
        if sys.version_info >= (3, 12):
            tar.extractall(dest, filter="data")
        else:  # 3.11: git archive output only contains tracked regular files
            tar.extractall(dest)


def _run(ref_dir: Path, python: str, test_path: str) -> dict:
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    proc = subprocess.run(
        [python, "-m", "pytest", test_path, "-q", "--runxfail", "-p", "no:cacheprovider", "-rA"],
        cwd=ref_dir, capture_output=True, text=True, env=env)
    outcomes: dict[str, str] = {}
    for line in proc.stdout.splitlines():
        m = OUTCOME_RE.match(line.strip())
        if m:
            outcomes[Path(m.group(2)).name] = m.group(1).lower()
    counts: dict[str, int] = {}
    for v in outcomes.values():
        counts[v] = counts.get(v, 0) + 1
    return {"exit_code": proc.returncode, "counts": counts, "outcomes": outcomes,
            "stderr_tail": proc.stderr[-300:] if proc.returncode not in (0, 1) else ""}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refs", nargs="*", default=DEFAULT_REFS)
    ap.add_argument("--gates", nargs="*", default=None,
                    help="label=src_ref:path triples (default: the four known gates)")
    ap.add_argument("--out", default=str(REPO / "research/results/false_success_gate_matrix.json"))
    ap.add_argument("--python", default=str(REPO / ".venv/bin/python"))
    args = ap.parse_args()

    gates = DEFAULT_GATES
    if args.gates:
        gates = []
        for spec in args.gates:
            label, rest = spec.split("=", 1)
            src, path = rest.split(":", 1)
            gates.append((label, src, path))

    results: dict[str, dict] = {}
    for ref in args.refs:
        entry: dict[str, dict] = {}
        with tempfile.TemporaryDirectory(prefix="arion-gates-") as tmp:
            ref_dir = Path(tmp) / "repo"
            _extract(ref, ref_dir)
            for label, src, path in gates:
                target = ref_dir / path
                if not target.exists():
                    target.parent.mkdir(parents=True, exist_ok=True)
                    if src == "WORKTREE":      # this workstream's own uncommitted file
                        target.write_bytes((REPO / path).read_bytes())
                    else:
                        target.write_bytes(_git("show", f"{src}:{path}", binary=True))
                entry[label] = _run(ref_dir, args.python, path)
        results[ref] = entry
        print(f"{ref}  ({_git('rev-parse', '--short', ref).strip()})")
        for label, r in entry.items():
            print(f"    {label:16s} {r['counts']}")

    Path(args.out).write_text(json.dumps(results, indent=2))
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
