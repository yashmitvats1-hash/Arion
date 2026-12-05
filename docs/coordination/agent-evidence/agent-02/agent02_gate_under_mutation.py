"""Agent 2 — per-gate outcome (PASSED / SKIPPED / FAILED) under a single-point mutation.

The mutation-sensitivity runner only counts FAILED/ERROR lines, so a gate that turns
into a *skip* under a mutation looks like "gate not killed".  This script disambiguates:
it applies one mutation, runs the issue-18 gate file verbosely, prints the outcome of the
named gate cases and every skip reason, then calls the probe function directly and prints
the probe's own result dict.  The mutated file is restored with ``git checkout --``.

Usage:
    python agent02_gate_under_mutation.py <disposable-tree> [--only F05,F05b,F11]
"""
from __future__ import annotations

import argparse
import importlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from agent02_mutation_sensitivity import GATE, MUT  # noqa: E402

PY = sys.executable
ANSI = re.compile(r"\x1b\[[0-9;]*m")
PROBE = {"F05": "git_dotgit_symlink", "F05b": "git_dotgit_symlink", "F06": "write_temp_symlink",
         "F11": "declaration_taxonomy_fail_open", "F12a": "observation_non_finite",
         "F12b": "observation_non_finite", "F04b": "http_500", "F01": "deterministic_rename",
         "F02": "model_rename", "F03": "memory_skip", "F04a": "http_500",
         "F07": "approval_payload_swap", "F08": "redirect_allowlist_mismatch",
         "F09": "provider_unbounded_read", "F10": "crash_append_duplicate"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("tree", type=Path)
    ap.add_argument("--only", default="F05,F05b,F11,F12a,F04b")
    args = ap.parse_args()
    tree = args.tree.resolve()
    sys.path.insert(0, str(tree))
    for mid in [m for m in args.only.split(",") if m]:
        base = mid.rstrip("ab") if mid[-1] in "ab" and mid[:-1] in GATE else mid
        touched = []
        for rel, old, new in MUT[mid]:
            p = tree / rel
            src = p.read_text()
            assert src.count(old) == 1, (mid, rel, src.count(old))
            p.write_text(src.replace(old, new))
            touched.append(rel)
        try:
            cmd = [PY, "-m", "pytest", "-o", "addopts=", "-v", "-rs", "-p", "no:cacheprovider",
                   "tests/test_issue18_audit_regressions.py"]
            r = subprocess.run(cmd, cwd=tree, capture_output=True, text=True,
                               env={**os.environ, "PYTHONPATH": str(tree), "NO_COLOR": "1"})
            out = ANSI.sub("", r.stdout + r.stderr)
            print(f"== {mid}: mutation applied to {', '.join(touched)}; pytest exit={r.returncode}")
            for line in out.splitlines():
                if GATE[base] in line or "negative_control" in line and mid.startswith("F12"):
                    print("   " + line.strip()[:160])
                elif line.startswith(("SKIPPED", "FAILED", "ERROR")):
                    print("   " + line.strip()[:200])
            # call the probe directly (fresh interpreter, mutated tree first on sys.path)
            code = (
                "import json, sys, tempfile\n"
                "from pathlib import Path\n"
                "from scripts import audit_issue18_repro as r\n"
                f"fn = r.{PROBE[mid]}\n"
                "with tempfile.TemporaryDirectory(prefix='a02-') as td:\n"
                "    root = Path(td); (root/'sandbox').mkdir()\n"
                "    print(json.dumps(fn(root), default=str, sort_keys=True))\n"
            )
            q = subprocess.run([PY, "-c", code], cwd=tree, capture_output=True, text=True,
                               env={**os.environ, "PYTHONPATH": str(tree)})
            tail = (q.stdout.strip().splitlines() or ["<no output>"])[-1]
            print(f"   probe {PROBE[mid]} exit={q.returncode}: {tail[:900]}")
            if q.returncode:
                print("   stderr: " + q.stderr.strip().splitlines()[-1][:300])
        finally:
            subprocess.run(["git", "checkout", "--", *touched], cwd=tree, check=True)
        print(f"   restored: {', '.join(touched)}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
