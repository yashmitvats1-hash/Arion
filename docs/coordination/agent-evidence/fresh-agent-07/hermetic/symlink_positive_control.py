#!/usr/bin/env python3
"""Fresh-07 — F19-10 / D7 symlink false skip: positive and negative controls.

Run from the repository root of the tree under test:
    python3 symlink_positive_control.py

POSITIVE control: the sandbox containment really does block a symlink escape.
    (The security property is intact -- the defect is not a security hole.)
NEGATIVE control: the upstream test's *precondition* is broken, so the test
    reports "symlinks not supported on this platform" although symlinks work.

No shared fixture or production file is touched: the sandbox is built here.
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from arion.capabilities.filesystem import CapabilityError, FilesystemReadCapability


def make_sandbox(with_escape: bool) -> tuple[Path, Path]:
    tmp = Path(tempfile.mkdtemp(prefix="fresh07-symlink-"))
    root = tmp / "repo"
    root.mkdir()
    (root / "notes.txt").write_text("hello arion\n", encoding="utf-8")
    outside = tmp / "outside.txt"
    outside.write_text("secret", encoding="utf-8")
    if with_escape:
        (root / "escape.txt").symlink_to(outside)
    return root, outside


def main() -> int:
    results = []

    # ---------- POSITIVE control: the boundary holds -----------------------
    root, _outside = make_sandbox(with_escape=True)
    cap = FilesystemReadCapability(root)
    try:
        cap.execute("read", {"path": "escape.txt"})
        positive = {"control": "capability denies symlink escape", "ok": False,
                    "observed": "read succeeded through the symlink"}
    except CapabilityError as exc:
        positive = {"control": "capability denies symlink escape", "ok": True,
                    "observed": f"CapabilityError: {exc}"}
    results.append(positive)

    # a legitimate read inside the sandbox must still work (no over-blocking)
    try:
        obs = cap.execute("read", {"path": "notes.txt"})
        legit = {"control": "legitimate in-sandbox read still works", "ok": "hello arion" in str(obs),
                 "observed": str(obs)[:80]}
    except CapabilityError as exc:
        legit = {"control": "legitimate in-sandbox read still works", "ok": False,
                 "observed": f"unexpectedly blocked: {exc}"}
    results.append(legit)

    # ---------- NEGATIVE control: the test's precondition is broken ---------
    # This reproduces what tests/conftest.py:64-70 does, then what
    # tests/test_capabilities.py:46-53 does, without editing either file.
    root, outside = make_sandbox(with_escape=True)          # conftest already made the link
    link = root / "escape.txt"
    try:
        link.symlink_to(outside)                            # the test creates it AGAIN
        negative = {"control": "second symlink_to raises OSError", "ok": False,
                    "observed": "no exception: the skip would not trigger, test would run"}
    except OSError as exc:
        negative = {"control": "second symlink_to raises OSError", "ok": True,
                    "observed": f"{type(exc).__name__}: {exc} "
                                "-> test skips with 'symlinks not supported on this platform'"}
    results.append(negative)

    # symlinks genuinely work here, so that skip message is false
    supports = {"control": "platform supports symlinks (skip message is false)", "ok": True,
                "observed": f"{link.is_symlink()=}"}
    results.append(supports)

    width = max(len(r["control"]) for r in results)
    for r in results:
        print(f"{'PASS' if r['ok'] else 'FAIL'}  {r['control']:<{width}}  {r['observed']}")
    return 0 if all(r["ok"] for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
