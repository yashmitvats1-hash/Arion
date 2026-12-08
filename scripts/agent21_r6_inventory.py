#!/usr/bin/env python3
"""Compute the ``arion/`` inventory digest a SHA must be declared with.

``tests/test_agent21_79_outcome_truth_table.py`` refuses to produce a verdict
unless the imported ``arion`` subtree is byte-identical to the SHA the caller
declared (issue #79 §4: a validator must not test a moving name and quote
results without the measured SHA).  For a SHA that is not already in that
module's ``KNOWN_TREES`` table the caller must supply the digest, and this
script is the only supported way to produce it.

Usage::

    python3 scripts/agent21_r6_inventory.py /tmp/agent21-<sha> [arion]
    python3 scripts/agent21_r6_inventory.py /tmp/agent21-<sha> tests

Digest definition (identical to the module's own guard, so the two cannot
drift): md5 over the UTF-8 encoding of ``"<sub>/<repo-relative-path>:<file-md5>"``
lines, sorted, one trailing newline, directories and ``__pycache__`` excluded.

Always run this against a PRISTINE extraction, never against a working copy a
previous pytest run has written ``.pyc`` files into::

    mkdir -p /tmp/agent21-<sha>
    curl -sSL https://codeload.github.com/yashmitvats1-hash/Arion/tar.gz/<sha> \\
      | tar -xz -C /tmp/agent21-<sha> --strip-components=1
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path


def inventory(root: Path, sub: str) -> tuple[int, str]:
    base = root / sub
    if not base.is_dir():
        raise SystemExit(f"{base} is not a directory")
    lines = []
    for path in sorted(base.rglob("*")):
        if path.is_dir() or "__pycache__" in path.parts:
            continue
        rel = path.relative_to(base).as_posix()
        digest = hashlib.md5(path.read_bytes()).hexdigest()
        lines.append(f"{sub}/{rel}:{digest}")
    blob = ("\n".join(lines) + "\n").encode()
    return len(lines), hashlib.md5(blob).hexdigest()


def main(argv: list[str]) -> int:
    if not argv:
        raise SystemExit(__doc__)
    root = Path(argv[0]).resolve()
    subs = argv[1:] or ["arion"]
    for sub in subs:
        count, digest = inventory(root, sub)
        print(f"{sub:8s} tree={root}  files={count:4d}  inventory_md5={digest}")
        print(f"         declare with: AGENT21_R6_INVENTORY_MD5={digest} "
              f"AGENT21_R6_FILE_COUNT={count}   (for AGENT21_R6_SHA=<full sha>)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
