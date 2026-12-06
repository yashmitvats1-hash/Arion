#!/usr/bin/env python3
"""Read-only scan: which documented quantitative suite claims are pinned to a commit?

Fresh-09 onboarding evidence. Reads docs/**/*.md in the tree at the SHA printed
by the caller. Writes nothing, imports nothing from arion, needs no network.

Method (deliberately crude and stated as such):
  * a "claim line" is a line matching one of  <n> passed | collected | xfailed | failed
    with n having 3-5 digits;
  * a claim line counts as "same-line pinned" if it also contains a 7-40 char hex token;
  * a file counts as "file-level pinned" if its own text contains a hex token within
    3 lines above/below the claim (ADRs here cite the SHA one line up);
  * neither is proof that the number was measured on that SHA. This is a triage
    ledger, not a verification.
Usage: python3 doc_claim_scan.py [repo_root]
"""
import re
import sys
import pathlib

CLAIM = re.compile(r"\b\d{3,5}\s+(passed|collected|xfailed|failed)\b")
SHA = re.compile(r"\b[0-9a-f]{7,40}\b")
WINDOW = 3


def main() -> int:
    root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    files = sorted((root / "docs").rglob("*.md"))
    rows = []
    for p in files:
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        for i, line in enumerate(lines, 1):
            if not CLAIM.search(line):
                continue
            same = bool(SHA.search(line))
            lo, hi = max(0, i - 1 - WINDOW), min(len(lines), i + WINDOW)
            near = any(SHA.search(l) for l in lines[lo:hi])
            rows.append((str(p.relative_to(root)), i, same, near, line.strip()[:150]))
    print(f"markdown files scanned under docs/: {len(files)}")
    print(f"claim-bearing lines:                {len(rows)}")
    print(f"  hex SHA on the same line:         {sum(r[2] for r in rows)}")
    print(f"  hex SHA within +/-{WINDOW} lines:     {sum(r[3] for r in rows)}")
    print(f"  no SHA anywhere in the window:    {sum(1 for r in rows if not (r[2] or r[3]))}")
    print(f"files contributing claims:          {len({r[0] for r in rows})}")
    print()
    print("claim lines with no SHA within +/-3 lines  (file:line | text)")
    for r in rows:
        if not (r[2] or r[3]):
            print(f"  {r[0]}:{r[1]} | {r[4]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
