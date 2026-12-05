"""Measure the UNION of the two independent remediations in a throwaway tree.

Neither branch is merged into the repository. `851b650e` (F03 goal-level fix)
is extracted with `git archive` into a temporary directory, and the two
memory-layer guard hunks from `9ec54f5d` (guidance.py + reflector.py) are
applied to that copy with `git apply`. The four gates are then run against the
composition. This answers "what would integrating both achieve?" without
integrating anything.

Usage::

    .venv/bin/python -m research.integration.run_combined_measurement \\
        --out research/results/false_success_combined_measurement.json
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from research.integration.run_gate_matrix import (
    DEFAULT_GATES, REPO, _extract, _git, _run,
)

BASE = "origin/arena/851b650e-arion"
GUARD_FROM = "7c68303"          # 9ec54f5d before its integration-review commit
GUARD_TO = "origin/arena/9ec54f5d-arion"
GUARD_PATHS = ["arion/memory/guidance.py", "arion/memory/reflector.py"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(REPO / "research/results/false_success_combined_measurement.json"))
    ap.add_argument("--python", default=str(REPO / ".venv/bin/python"))
    args = ap.parse_args()

    patch = _git("diff", GUARD_FROM, GUARD_TO, "--", *GUARD_PATHS, binary=True)
    result: dict = {
        "base": BASE,
        "base_commit": _git("rev-parse", "--short", BASE).strip(),
        "guard_patch": f"{GUARD_FROM}..{GUARD_TO} -- {' '.join(GUARD_PATHS)}",
        "note": "temporary composition in a temp dir; nothing is merged into the repository",
        "gates": {},
    }
    with tempfile.TemporaryDirectory(prefix="arion-combined-") as tmp:
        ref_dir = Path(tmp) / "repo"
        _extract(BASE, ref_dir)
        proc = subprocess.run(["git", "apply", "--verbose", "-"], cwd=ref_dir,
                              input=patch, capture_output=True)
        result["patch_applied"] = proc.returncode == 0
        result["patch_stderr"] = proc.stderr.decode()[-400:]
        if proc.returncode != 0:
            Path(args.out).write_text(json.dumps(result, indent=2))
            print("patch failed:", result["patch_stderr"])
            return 1
        for label, src, path in DEFAULT_GATES:
            target = ref_dir / path
            if not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                if src == "WORKTREE":
                    target.write_bytes((REPO / path).read_bytes())
                else:
                    target.write_bytes(_git("show", f"{src}:{path}", binary=True))
            result["gates"][label] = _run(ref_dir, args.python, path)

    Path(args.out).write_text(json.dumps(result, indent=2))
    for label, r in result["gates"].items():
        print(f"{label:16s} {r['counts']}")
        for name, outcome in sorted(r["outcomes"].items()):
            if outcome == "failed":
                print(f"    still red: {name.split('::')[-1]}")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
