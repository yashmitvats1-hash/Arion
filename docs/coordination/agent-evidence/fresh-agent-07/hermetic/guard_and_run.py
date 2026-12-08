#!/usr/bin/env python3
"""Fresh-07 — environment guard + one documented test invocation (Issue #77 §4).

Problem this solves (measured in `run_environment_matrix.py`):
a release-critical gate can print `1 xfailed`, exit 0, while the subprocess that
decides the verdict imported a *different copy of `arion`* than the tree under
test (or never imported it at all). The summary line cannot distinguish those.

This wrapper refuses to run the suite unless the environment is unambiguous:

  1. PARENT check   — the `arion` imported by this process is inside --tree.
  2. CHILD check    — a subprocess launched exactly like the gates launch theirs
                      (`sys.path[0]` = <tree>/scripts) reports an `arion` inside
                      --tree. This is the check the suite itself does not make.
  3. INSTALL check  — no `arion` copy is resolved that is outside --tree.
  4. COLLECTION     — the target set collects a non-zero number of tests, and the
                      collected count is recorded (a zero-collection suite is a
                      false green, not a pass).

Then it runs pytest with flags that always print counts, and writes a JSON record
containing: tree, exact HEAD SHA of that tree, install mode detected, environment
fingerprint, collected count, per-outcome counts, exit code.

Exit codes: 0 = tests ran and passed/xfailed as reported; 1 = pytest failed;
2 = REFUSED (environment precondition failed, no tests were run).

Usage:
    python3 guard_and_run.py --tree /path/to/checkout -- tests/test_x.py -k y
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

COUNT_RE = re.compile(r"(\d+)\s+(passed|failed|error|errors|skipped|xfailed|xpassed|deselected)")


def counts(text: str) -> dict:
    for line in reversed([ln.strip() for ln in text.splitlines() if ln.strip()]):
        found = COUNT_RE.findall(line)
        if found and " in " in line:
            out = {}
            for n, kind in found:
                out[{"error": "errors"}.get(kind, kind)] = out.get(
                    {"error": "errors"}.get(kind, kind), 0) + int(n)
            return out
    return {}


def inside(value: str, root: Path) -> bool:
    try:
        Path(value).resolve().relative_to(root.resolve())
        return True
    except Exception:
        return False


def _probe(cwd: Path, code: str, label: str) -> dict:
    proc = subprocess.run([sys.executable, "-c", code], cwd=str(cwd),
                          capture_output=True, text=True, timeout=120)
    out = proc.stdout.strip().splitlines()
    return {
        "label": label,
        "sys_executable": sys.executable,
        "cwd": str(cwd),
        "returncode": proc.returncode,
        "arion_file": out[-1] if out and proc.returncode == 0 else "",
        "stderr": proc.stderr.strip()[-300:],
    }


def parent_probe(tree: Path) -> dict:
    """Resolve arion the way `python -m pytest` does from `tree`: cwd first, then PYTHONPATH.

    (`-c` puts the cwd at sys.path[0] exactly as `-m` does; the guard's own
    interpreter is NOT used, because a wrapper script has a different sys.path[0]
    than pytest and would misreport the environment.)
    """
    return _probe(tree, "import arion;print(arion.__file__)", "parent-as-pytest")


def child_probe(tree: Path) -> dict:
    """Launch a child exactly like the gates do, and nothing like `-c`/`-m`.

    A script invocation puts the SCRIPT'S DIRECTORY at sys.path[0] and does NOT
    include the cwd -- that asymmetry with the parent's `python -m pytest` is the
    whole mechanism behind the F10 environment-dependent verdict. `-c` would add
    the cwd and hide it, so the probe is a real script file.
    """
    scripts = tree / "scripts"
    probe = Path(tempfile.mkdtemp(prefix="fresh07-childprobe-")) / "probe_child_import.py"
    probe.write_text(
        "import sys\n"
        "sys.path[0] = %r   # same slot the gate's child gets: the script directory\n"
        "import arion\n"
        "print(arion.__file__)\n" % str(scripts),
        encoding="utf-8",
    )
    proc = subprocess.run([sys.executable, str(probe)], cwd=str(tree),
                          capture_output=True, text=True, timeout=120)
    lines = proc.stdout.strip().splitlines()
    return {
        "label": "child-as-gate",
        "sys_executable": sys.executable,
        "cwd": str(tree),
        "sys_path0": str(scripts),
        "returncode": proc.returncode,
        "arion_file": lines[-1] if lines and proc.returncode == 0 else "",
        "stderr": proc.stderr.strip()[-300:],
    }


def git_head(tree: Path) -> dict:
    out = {}
    for key, args in (("head", ["rev-parse", "HEAD"]), ("dirty", ["status", "--porcelain"]),
                      ("describe", ["log", "-1", "--format=%h %s"])):
        p = subprocess.run(["git", "-C", str(tree)] + args, capture_output=True, text=True)
        out[key] = p.stdout.strip() if p.returncode == 0 else f"<not a git tree: {p.stderr.strip()[:120]}>"
    return out


def install_mode(tree: Path, parent_file: str) -> str:
    if not parent_file:
        return "unresolved"
    pf = Path(parent_file).resolve()
    if inside(str(pf), tree):
        # editable installs point back at the tree; a bare tree on sys.path has no dist-info
        candidates = list((Path(sys.prefix) / "lib").glob("python*/site-packages/arion-*.dist-info"))
        return "editable-or-syspath (resolves inside --tree)" if candidates else "syspath (resolves inside --tree)"
    return f"FOREIGN ({pf})"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tree", required=True)
    ap.add_argument("--out", default=None, help="JSON record path")
    ap.add_argument("--expect-import-root", default=None,
                    help="declare which copy of arion is allowed to run (default: --tree). "
                         "Use for an intentionally installed wheel; loses tree-mutation sensitivity.")
    ap.add_argument("--allow-foreign", action="store_true",
                    help="downgrade the PARENT/CHILD checks to warnings (never use for release evidence)")
    ap.add_argument("pytest_args", nargs=argparse.REMAINDER)
    args = ap.parse_args()

    tree = Path(args.tree).resolve()
    pyargs = [a for a in args.pytest_args if a != "--"]
    record = {
        "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "tree": str(tree),
        "python": sys.version.split()[0],
        "pytest": None,
        "git": git_head(tree),
        "checks": {},
        "refused": False,
        "pytest_args": pyargs,
    }

    try:
        import pytest  # noqa: F401
        record["pytest"] = pytest.__version__
    except Exception as exc:  # pragma: no cover
        record["checks"]["pytest_available"] = {"ok": False, "detail": repr(exc)}
        print("REFUSED: pytest is not importable", file=sys.stderr)
        return 2

    expect = Path(args.expect_import_root).resolve() if args.expect_import_root else tree
    parent = parent_probe(tree)
    parent_file = parent["arion_file"]
    parent_error = None if parent_file else parent["stderr"]
    child = child_probe(tree)

    record["expect_import_root"] = str(expect)
    record["checks"]["parent_import"] = {
        "ok": bool(parent_file) and inside(parent_file, expect),
        "arion_file": parent_file or f"<IMPORT-FAILED: {parent_error}>",
        "install_mode": install_mode(tree, parent_file),
        **parent,
    }
    record["checks"]["child_import"] = {
        "ok": child["returncode"] == 0 and inside(child["arion_file"], expect),
        **child,
    }
    same = (bool(parent_file) and bool(child["arion_file"])
            and Path(parent_file).resolve() == Path(child["arion_file"]).resolve())
    record["checks"]["parent_child_same_copy"] = {
        "ok": same,
        "parent": parent_file,
        "child": child["arion_file"],
        "detail": "a gate whose parent and child execute different copies cannot produce "
                  "one coherent verdict for this tree",
    }

    failed = [k for k, v in record["checks"].items() if not v.get("ok")]
    if failed and not args.allow_foreign:
        record["refused"] = True
        record["refused_because"] = failed
        out = Path(args.out) if args.out else None
        if out:
            out.write_text(json.dumps(record, indent=2), encoding="utf-8")
        print("REFUSED — environment precondition failed: " + ", ".join(failed), file=sys.stderr)
        for k in failed:
            print(f"  {k}: {json.dumps(record['checks'][k])[:400]}", file=sys.stderr)
        print("No tests were run. Fix sys.path/install so that BOTH the parent and a "
              "gate-style child import the tree under test, then re-run.", file=sys.stderr)
        return 2

    # collection count (zero collected = false green, not a pass)
    targets = [a for a in pyargs if not a.startswith("-")] or ["tests"]
    coll = subprocess.run(
        [sys.executable, "-m", "pytest", "-o", "addopts=", "-q", "-p", "no:cacheprovider",
         "--collect-only"] + targets,
        cwd=str(tree), capture_output=True, text=True, timeout=600,
        env={**os.environ},
    )
    tail = [ln.strip() for ln in (coll.stdout + coll.stderr).splitlines() if ln.strip()]
    m = re.search(r"(\d+) tests? collected", " ".join(tail))
    collected = int(m.group(1)) if m else 0
    record["checks"]["collection"] = {"ok": collected > 0, "collected": collected,
                                      "last_line": tail[-1] if tail else ""}
    if collected <= 0 and not args.allow_foreign:
        record["refused"] = True
        record["refused_because"] = ["collection"]
        if args.out:
            Path(args.out).write_text(json.dumps(record, indent=2), encoding="utf-8")
        print("REFUSED — the target set collects 0 tests (a missing/uncollected gate is not a pass)",
              file=sys.stderr)
        return 2

    # the documented invocation: counts always printed, no cache, explicit reasons
    cmd = [sys.executable, "-m", "pytest", "-o", "addopts=", "-q", "-p", "no:cacheprovider",
           "-rxX", "--tb=short"] + (pyargs or ["tests"])
    t0 = time.time()
    proc = subprocess.run(cmd, cwd=str(tree), capture_output=True, text=True)
    record["invocation"] = " ".join(cmd)
    record["exit_code"] = proc.returncode
    record["seconds"] = round(time.time() - t0, 2)
    record["counts"] = counts(proc.stdout + proc.stderr)
    record["summary_tail"] = [ln for ln in (proc.stdout + proc.stderr).strip().splitlines()
                              if ln.strip()][-3:]
    if args.out:
        Path(args.out).write_text(json.dumps(record, indent=2), encoding="utf-8")
    print(json.dumps({k: record[k] for k in
                      ("tree", "git", "checks", "counts", "exit_code", "seconds", "invocation")},
                     indent=2))
    return 0 if proc.returncode == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
