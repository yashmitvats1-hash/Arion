"""Agent 21 (issue #61): is a "symlinks not supported on this platform" skip genuine?

Read-only diagnostic. It does NOT edit, import or run any shared test file; it
reads the tree's `tests/conftest.py` and `tests/test_capabilities.py` as text and
reproduces the *mechanism* of the skip in a temporary directory, so the question
"does this platform really lack symlink support?" is answered independently of
the suite.

Why it matters: issue #61 lists unexpected/silent skips as release-gate failures
("CI truth: ... empty parameter sets, missing node IDs, unexpected skips ...
fail the release gate") and assigns the F19-10 false-skip investigation to
Agent 19. This script only supplies the reproduction; ownership of the fix stays
with Agent 19 / Agent 6.

Usage:  .venv/bin/python scripts/agent21_symlink_false_skip_repro.py <tree> [...]
"""
from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from pathlib import Path


def platform_supports_symlinks() -> dict:
    with tempfile.TemporaryDirectory(prefix="agent21-symlink-") as tmp:
        root = Path(tmp)
        target = root / "outside.txt"
        target.write_text("secret", encoding="utf-8")
        link = root / "escape.txt"
        try:
            link.symlink_to(target)
            return {"supported": True, "readlink": os.readlink(link),
                    "islink": os.path.islink(link)}
        except OSError as exc:
            return {"supported": False, "error": f"{type(exc).__name__}: {exc}"}


def fixture_precreates_link(tree: Path) -> dict:
    conftest = tree / "tests" / "conftest.py"
    if not conftest.exists():
        return {"found": False}
    src = conftest.read_text(encoding="utf-8", errors="replace")
    block = re.search(r"def sandbox\(.*?\n(?=\n@|\ndef |\Z)", src, re.S)
    text = block.group(0) if block else src
    return {
        "found": True,
        "precreates_escape_txt": bool(re.search(r"escape\.txt\"?\)?\.symlink_to", text)),
        "swallows_oserror": "except OSError" in text,
    }


def skip_mechanism(tree: Path) -> dict:
    """Re-run the exact two-step sequence the test performs, on this platform."""
    with tempfile.TemporaryDirectory(prefix="agent21-skipmech-") as tmp:
        root = Path(tmp)
        sandbox = root / "repo"
        sandbox.mkdir()
        outside = root / "outside.txt"
        outside.write_text("secret", encoding="utf-8")
        # step 1: what tests/conftest.py's `sandbox` fixture does
        try:
            (sandbox / "escape.txt").symlink_to(outside)
            fixture_created = True
        except OSError as exc:
            fixture_created = False
            return {"fixture_created_link": False,
                    "error": f"{type(exc).__name__}: {exc}"}
        # step 2: what tests/test_capabilities.py::test_escape_via_symlink_blocked does
        link = sandbox / "escape.txt"
        try:
            link.symlink_to(outside)
            return {"fixture_created_link": fixture_created,
                    "test_symlink_call": "succeeded", "skips": False}
        except OSError as exc:
            return {"fixture_created_link": fixture_created,
                    "test_symlink_call": f"{type(exc).__name__}: {exc}",
                    "is_oserror_subclass": isinstance(exc, OSError),
                    "skips": True,
                    "skip_reason_that_would_be_reported":
                        "symlinks not supported on this platform"}


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    platform = platform_supports_symlinks()
    out = {"platform_symlink_support": platform, "trees": {}}
    for raw in argv[1:]:
        tree = Path(raw).resolve()
        mech = skip_mechanism(tree)
        fixture = fixture_precreates_link(tree)
        false_skip = bool(platform.get("supported") and mech.get("skips"))
        out["trees"][str(tree)] = {
            "fixture": fixture,
            "mechanism": mech,
            "verdict": "FALSE-SKIP: the platform supports symlinks, the test skips "
                       "because the fixture already created the link path"
                       if false_skip else
                       "GENUINE-SKIP: this platform really cannot create the symlink",
        }
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
