"""Agent 19 - autonomy-expansion exclusion gate.

Work order rule 3 forbids the reliability candidate from carrying identity,
initiative, resource-governor, maintenance, collaboration or self-improvement
subsystems. Rule 2 forbids merging PR #31 wholesale.

Prose promises do not enforce that. This module does: it fails if an excluded
package exists under ``arion/`` or is imported anywhere in shipped code.

Run against any candidate tree:

    python scripts/check_agent19_autonomy_exclusion.py [--root PATH]

Exit codes
    0  no excluded package and no import of one
    1  violation found (details printed)
    2  the gate could not run (must be treated as an ERROR, never a pass)

Agent 19 asserts no ownership of production code; this is an isolated checker
that Agent 6/27 may adopt or Agent 28 may run at verdict time.
"""

from __future__ import annotations

import argparse
import ast
import sys
from pathlib import Path

#: Work-order rule 3. Any top-level package under ``arion/`` matching one of
#: these names is an autonomy expansion and must not be in the candidate.
EXCLUDED_PACKAGES = (
    "initiative",
    "identity",
    "maintenance",
    "collaboration",
    "self_improve",
    "self_improvement",
    "governor",
    "resource_governor",
)

#: Searching for these import roots catches a subsystem that was renamed into
#: the tree instead of being carried as a package.
EXCLUDED_IMPORT_ROOTS = tuple(f"arion.{name}" for name in EXCLUDED_PACKAGES)


def _imports_in(path: Path) -> set[str]:
    """Every dotted module name imported by ``path`` (best effort, no exec)."""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    except (SyntaxError, UnicodeDecodeError, OSError):
        return set()
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.module and node.level == 0:
                found.add(node.module)
    return found


def check(root: Path) -> list[str]:
    """Return a list of human-readable violations; empty means clean."""
    problems: list[str] = []
    pkg_root = root / "arion"
    if not pkg_root.is_dir():
        raise FileNotFoundError(f"no arion/ package under {root}")

    for name in EXCLUDED_PACKAGES:
        target = pkg_root / name
        if target.is_dir():
            members = sorted(p.name for p in target.glob("*.py"))
            problems.append(
                f"excluded package present: arion/{name}/ ({len(members)} module(s): "
                f"{', '.join(members[:4])}{'...' if len(members) > 4 else ''})"
            )
        elif target.with_suffix(".py").is_file():
            problems.append(f"excluded module present: arion/{name}.py")

    for path in sorted(pkg_root.rglob("*.py")):
        for imported in _imports_in(path):
            if imported in EXCLUDED_IMPORT_ROOTS or any(
                imported.startswith(root_name + ".") for root_name in EXCLUDED_IMPORT_ROOTS
            ):
                rel = path.relative_to(root)
                problems.append(f"import of excluded subsystem: {rel} imports {imported}")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="repository root (default: cwd)")
    args = parser.parse_args(argv)

    try:
        problems = check(Path(args.root).resolve())
    except FileNotFoundError as exc:
        print(f"ERROR: gate could not run: {exc}", file=sys.stderr)
        return 2

    if not problems:
        print("PASS: no autonomy subsystem present and none imported")
        return 0

    print(f"FAIL: {len(problems)} autonomy-expansion violation(s)", file=sys.stderr)
    for problem in problems:
        print(f"  - {problem}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
