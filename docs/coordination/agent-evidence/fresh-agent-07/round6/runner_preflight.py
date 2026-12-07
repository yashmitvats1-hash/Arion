#!/usr/bin/env python3
"""Verify one declared runner mode before any test is run, and refuse the run otherwise.

Owner: Fresh-07 (Issue #79, P1 harness lane: "publish one declared clean runner mode",
"re-test F10 and subprocess controls under the exact mode Agent 27 will use in CI").

Why: the whole round-2..round-6 thread exists because a *count* was quoted without the
environment that produced it. A declaration in prose does not stop the wrong run; this
check does. Each mode has one statement that can be false, and the check fails when it is.

    runner_preflight.py --mode clean|editable|wheel|foreign-pythonpath \
        --tree /tmp/cand --python /tmp/cand-venv/bin/python \
        [--pythonpath /tmp/evil] [--json OUT.json]

exit 0 = the environment is exactly the declared mode (safe to run, counts are attributable)
exit 1 = refused; nothing measured in this shell may be reported for that mode
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

PROBE = "import arion, sys; print(arion.__file__)"


def run(cmd: list[str], cwd: str | None = None, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=300)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", required=True, choices=("clean", "editable", "wheel", "foreign-pythonpath"))
    ap.add_argument("--tree", required=True)
    ap.add_argument("--python", required=True)
    ap.add_argument("--pythonpath")
    ap.add_argument("--json")
    args = ap.parse_args(argv)

    tree = str(Path(args.tree).resolve())
    failures: list[str] = []

    # --- interpreter -------------------------------------------------------
    py_version = run([args.python, "-c", "import platform,sys;print(platform.python_version())"]).stdout.strip()
    pytest_version = run([args.python, "-m", "pytest", "--version"]).stdout.strip().splitlines()[0]

    # --- install state -----------------------------------------------------
    pip_list = run([args.python, "-m", "pip", "list"]).stdout
    arion_rows = [line for line in pip_list.splitlines() if line.lower().startswith("arion")]
    installed = bool(arion_rows)
    editable = any("editable" in row.lower() or row.rstrip().endswith(tree) for row in arion_rows)

    # --- parent import (cwd = tree, PYTHONPATH removed) ---------------------
    parent_env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    parent = run([args.python, "-c", PROBE], cwd=tree, env=parent_env)
    parent_file = parent.stdout.strip() if parent.returncode == 0 else f"<import failed: {parent.stderr.strip().splitlines()[-1] if parent.stderr.strip() else '?'}>"

    # --- child import (standalone script outside the tree) -----------------
    with tempfile.TemporaryDirectory() as outside:
        script = Path(outside) / "probe.py"
        script.write_text(PROBE + "\n", encoding="utf-8")
        child_env = dict(parent_env)
        if args.mode == "foreign-pythonpath" and args.pythonpath:
            child_env["PYTHONPATH"] = args.pythonpath
        child = run([args.python, str(script)], cwd=outside, env=child_env)
    child_ok = child.returncode == 0
    child_file = child.stdout.strip() if child_ok else "ModuleNotFoundError/cannot import"

    # --- per-mode assertions ----------------------------------------------
    if args.mode == "clean":
        if installed:
            failures.append(f"mode clean but arion is installed: {arion_rows}")
        if parent_file != f"{tree}/arion/__init__.py":
            failures.append(f"mode clean but parent imported {parent_file}, not the tree")
        if child_ok:
            failures.append(f"mode clean but a child outside the tree imported {child_file}")
    elif args.mode == "editable":
        if not installed or not editable:
            failures.append(f"mode editable but pip shows {arion_rows or 'nothing'} (editable flag not detected)")
        if parent_file != f"{tree}/arion/__init__.py":
            failures.append(f"mode editable but parent imported {parent_file}")
        if child_file != f"{tree}/arion/__init__.py":
            failures.append(f"mode editable but a child outside the tree imported {child_file}")
    elif args.mode == "wheel":
        # CI shape: the wheel is installed, but pytest is started from the checkout root, so
        # `sys.path[0] = cwd` makes the checkout shadow site-packages in the *parent*. Only
        # children started elsewhere see the installed copy. Both facts are asserted, because
        # "we install the package, therefore we test the installed package" is false here.
        if not installed or editable:
            failures.append(f"mode wheel but pip shows {arion_rows or 'nothing'} (editable={editable})")
        if parent_file != f"{tree}/arion/__init__.py":
            failures.append(
                f"mode wheel but parent imported {parent_file}; with cwd=tree the checkout must shadow site-packages"
            )
        if "site-packages" not in child_file:
            failures.append(f"mode wheel but a child outside the tree imported {child_file} (expected site-packages)")
    elif args.mode == "foreign-pythonpath":
        if installed:
            failures.append(f"mode foreign-pythonpath but arion is installed: {arion_rows}")
        if not args.pythonpath:
            failures.append("mode foreign-pythonpath without --pythonpath")
        elif not child_ok or not child_file.startswith(str(Path(args.pythonpath).resolve())):
            failures.append(f"mode foreign-pythonpath but child imported {child_file}")

    declaration = {
        "mode": args.mode,
        "tree": tree,
        "python": args.python,
        "python_version": py_version,
        "pytest_version": pytest_version,
        "cwd": tree,
        "pythonpath": args.pythonpath if args.mode == "foreign-pythonpath" else "unset",
        "pip_arion": arion_rows,
        "parent_arion_file": parent_file,
        "child_arion_file": child_file,
        "child_import_ok": child_ok,
        "verdict": "REFUSED" if failures else "OK",
        "failures": failures,
    }
    print(json.dumps(declaration, indent=2))
    if args.json:
        Path(args.json).write_text(json.dumps(declaration, indent=2) + "\n", encoding="utf-8")
    if failures:
        print(f"\nREFUSED: environment is not the declared mode `{args.mode}`", file=sys.stderr)
        return 1
    print(f"\nOK: environment verified as declared mode `{args.mode}`")
    return 0


if __name__ == "__main__":
    sys.exit(main())
