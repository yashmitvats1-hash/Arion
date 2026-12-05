#!/usr/bin/env python3
"""Scan candidate branches for claim-hygiene violations without checking them out.

Usage (from the repository root):

    .venv/bin/python docs/research/agent-19/round-2.1/evidence/scan_branch_claims.py \
        review/arena/851b650e-arion review/arena/9ec54f5d-arion ...

Each ref is read through ``git ls-tree`` and ``git show``; nothing is written to
the working tree and no branch is checked out. The detector is imported from
``tests/test_consciousness_claim_hygiene.py`` so the audit and the regression
guard can never drift apart.

Output: a JSON document on stdout with one entry per ref:

    {
      "ref": "...",
      "commit": "...",
      "files_scanned": 1234,
      "files_with_consciousness_terms": 5,
      "violations": [{"path": ..., "rule": ..., "sentence": ...}, ...]
    }

``files_with_consciousness_terms`` counts prose files that mention the topic at
all (including denials); ``violations`` counts only sentences the guard flags.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[5]
GUARD_PATH = REPO_ROOT / "tests" / "test_consciousness_claim_hygiene.py"

TERM = re.compile(
    r"conscious|sentien|phenomenal|qualia|subjective experience|what it is like|"
    r"self-aware|inner experience|feelings?",
    re.IGNORECASE,
)


def load_guard():
    spec = importlib.util.spec_from_file_location("claim_hygiene_guard", GUARD_PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def git(*args: str) -> str:
    result = subprocess.run(
        ["git", *args], cwd=REPO_ROOT, capture_output=True, text=True, check=False
    )
    if result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout


def scan_ref(ref: str, guard, include_excluded: bool = False) -> dict:
    commit = git("rev-parse", "--short", ref).strip()
    if include_excluded:
        # One-off audit mode: the regression guard does not scan tests/ or
        # scripts/ (fixtures and doubles legitimately contain claim-shaped
        # strings), so this mode reads them anyway to see whether any real
        # claim has entered through a test name, a fixture or a helper.
        guard.SKIP_DIRS = frozenset(guard.SKIP_DIRS - {"tests", "scripts"})
    paths = [
        line
        for line in git("ls-tree", "-r", "--name-only", ref).splitlines()
        if guard.is_scannable(line)
    ]
    violations: list[dict] = []
    files_with_terms = 0
    scanned = 0
    for path in paths:
        size = int(git("cat-file", "-s", f"{ref}:{path}").strip() or 0)
        if size > guard.MAX_BYTES:
            continue
        text = git("show", f"{ref}:{path}")
        scanned += 1
        if TERM.search(text):
            files_with_terms += 1
        for hit in guard.violations_in_text(text, Path(path).suffix, path):
            violations.append({"path": hit.path, "rule": hit.rule, "sentence": hit.sentence})
    return {
        "ref": ref,
        "commit": commit,
        "files_scanned": scanned,
        "files_with_consciousness_terms": files_with_terms,
        "violations": violations,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("refs", nargs="+", help="git refs to scan")
    parser.add_argument("--json", type=Path, help="also write the JSON result to this file")
    parser.add_argument(
        "--include-excluded",
        action="store_true",
        help="also scan tests/ and scripts/, which the regression guard skips",
    )
    args = parser.parse_args()

    guard = load_guard()
    reports = [scan_ref(ref, guard, args.include_excluded) for ref in args.refs]
    payload = {
        "guard": str(GUARD_PATH.relative_to(REPO_ROOT)),
        "rules": [rule.id for rule in guard.RULES],
        "reports": reports,
    }
    text = json.dumps(payload, indent=2, ensure_ascii=False)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
