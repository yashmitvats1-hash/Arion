#!/usr/bin/env python3
"""Fail-closed CI verifier for F10 subprocess crash-recovery reachability.

Why this script exists (Issue #45 harness-integrity rule):
  In `scripts/audit_issue18_repro.py::crash_append_duplicate`, any child exit
  code other than 86 (for example `ModuleNotFoundError: No module named 'arion'`
  giving exit code 1) or missing `crash-signal.txt` causes the probe to return
  `{"reproduced": False}`, which can create a false-green F10 test pass without
  ever running the crash child.

  This wrapper runs the F10 probe with `PYTHONPATH` stripped and fails closed:
    * exit 1 — setup, import, wrong-tree, missing crash signal, or
               `child_returncode != 86` (SETUP_OR_IMPORT_FAILURE).
    * exit 2 — `--require-fixed` is set and the child genuinely crashed (`rc=86`)
               but the duplicate-append defect still reproduced (`reproduced=True`).
    * exit 0 — child genuinely imported the target checkout, reached the intended
               crash point (`rc=86` + `crash-signal.txt`), AND (if
               `--require-fixed` is set) `reproduced is False` with external file
               content preserved (`after_crash == "BASEA"`, `after_restart == "BASEA"`).
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import pathlib
import subprocess
import sys
import tempfile
from typing import Any


def check_child_tree_attestation(
    child_arion_file: str | None,
    expected_repo_root: pathlib.Path,
) -> tuple[bool, str | None]:
    """Return (matches_expected, error_message) for a child's attested arion.__file__."""
    if not child_arion_file:
        return False, "Missing child arion.__file__ attestation"
    resolved = pathlib.Path(child_arion_file).resolve()
    expected = expected_repo_root.resolve()
    try:
        resolved.relative_to(expected)
    except ValueError:
        return (
            False,
            f"FOREIGN_TREE_CHILD_IMPORT: child imported {resolved}, expected inside {expected}",
        )
    return True, None


def probe_child_arion_file(*, extra_env: dict[str, str] | None = None) -> tuple[bool, str]:
    """Run a child interpreter from temp dir with PYTHONPATH stripped (unless overridden)."""
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    if extra_env:
        env.update(extra_env)
    proc = subprocess.run(
        [sys.executable, "-c", "import arion, pathlib; print(pathlib.Path(arion.__file__).resolve())"],
        cwd=tempfile.gettempdir(),
        env=env,
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    if proc.returncode != 0:
        return False, (proc.stderr or proc.stdout or f"rc={proc.returncode}").strip()[-400:]
    return True, proc.stdout.strip().splitlines()[-1]


def evaluate_f10_result(
    result: dict[str, Any],
    *,
    crash_signal_present: bool,
    require_fixed: bool = False,
    expected_repo_root: pathlib.Path | None = None,
    child_arion_file: str | None = None,
) -> tuple[int, str, list[str]]:
    """Classify a `crash_append_duplicate` probe dict without false greens."""
    errors: list[str] = []
    attested_path = child_arion_file if child_arion_file is not None else result.get("child_arion_file")
    if expected_repo_root is not None:
        tree_ok, tree_err = check_child_tree_attestation(
            str(attested_path) if attested_path else None,
            expected_repo_root,
        )
        if not tree_ok and tree_err:
            return 1, "FOREIGN_TREE_CHILD_IMPORT", [tree_err]

    child_rc = result.get("child_returncode")
    if child_rc != 86:
        stderr_tail = str(result.get("child_stderr", ""))[-300:]
        errors.append(
            f"F10 child did not exit with intended crash code 86 (got {child_rc!r}); "
            f"stderr_tail={stderr_tail!r}"
        )
    if not crash_signal_present:
        errors.append("F10 crash marker file `crash-signal.txt` was NOT written by child")
    if errors:
        return 1, "SETUP_OR_IMPORT_FAILURE", errors

    after_crash = result.get("after_crash")
    if after_crash != "BASEA":
        errors.append(f"Unexpected pre-restart external state: after_crash={after_crash!r}, expected 'BASEA'")
        return 1, "SETUP_OR_IMPORT_FAILURE", errors

    reproduced = bool(result.get("reproduced"))
    after_restart = result.get("after_restart")
    if reproduced:
        if require_fixed:
            errors.append(
                f"F10 duplicate-append defect still reproduced (after_restart={after_restart!r})"
            )
            return 2, "CHILD_CRASH_VERIFIED_DEFECT_REPRODUCED", errors
        return 0, "CHILD_CRASH_VERIFIED_DEFECT_REPRODUCED", []

    if after_restart != "BASEA":
        errors.append(
            f"F10 reported reproduced=False yet external state changed: after_restart={after_restart!r}"
        )
        return 1, "UNEXPECTED_EXTERNAL_STATE", errors

    return 0, "CHILD_CRASH_VERIFIED_FIXED", []


def _git_head(repo_root: pathlib.Path) -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            cwd=str(repo_root),
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except Exception:  # noqa: BLE001
        return "unknown"


def run_f10_probe(repo_root: pathlib.Path) -> tuple[dict[str, Any], bool, str]:
    """Load `scripts/audit_issue18_repro.py` from repo_root and run F10 without PYTHONPATH."""
    repro_path = (repo_root / "scripts" / "audit_issue18_repro.py").resolve()
    if not repro_path.is_file():
        raise FileNotFoundError(f"Missing probe module: {repro_path}")

    import arion  # noqa: PLC0415

    arion_file = str(pathlib.Path(arion.__file__).resolve())
    pathlib.Path(arion_file).relative_to(repo_root.resolve())

    spec = importlib.util.spec_from_file_location("_arion_ci_f10_repro", str(repro_path))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load spec for {repro_path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    old_pypath = os.environ.pop("PYTHONPATH", None)
    try:
        with tempfile.TemporaryDirectory(prefix="arion-ci-f10-") as td:
            root = pathlib.Path(td)
            (root / "sandbox").mkdir(parents=True, exist_ok=True)
            result = mod.crash_append_duplicate(root)
            crash_sig = (root / "crash-signal.txt").is_file()
            return dict(result), crash_sig, arion_file
    finally:
        if old_pypath is not None:
            os.environ["PYTHONPATH"] = old_pypath


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify F10 subprocess crash reachability (no false greens).")
    parser.add_argument(
        "--repo-root",
        type=pathlib.Path,
        default=pathlib.Path(__file__).resolve().parent.parent,
    )
    parser.add_argument(
        "--require-fixed",
        action="store_true",
        help="Exit 2 if F10 defect still reproduces (release-gate mode)",
    )
    parser.add_argument("--json-out", type=pathlib.Path, default=None, help="Write JSON evidence to path")
    args = parser.parse_args(argv)

    repo_root = args.repo_root.resolve()
    head = _git_head(repo_root)
    repro_path = repo_root / "scripts" / "audit_issue18_repro.py"
    probe_self_attests = False
    if repro_path.is_file():
        repro_src = repro_path.read_text(encoding="utf-8", errors="replace")
        probe_self_attests = ("arion.__file__" in repro_src and "child_arion_file" in repro_src)

    child_ok, child_out = probe_child_arion_file()
    child_arion_file: str | None = child_out if child_ok else None
    try:
        result, crash_sig, arion_file = run_f10_probe(repo_root)
        in_probe_child = result.get("child_arion_file")
        if in_probe_child:
            child_arion_file = str(in_probe_child)
        rc, status, errors = evaluate_f10_result(
            result,
            crash_signal_present=crash_sig,
            require_fixed=args.require_fixed,
            expected_repo_root=repo_root,
            child_arion_file=child_arion_file,
        )
    except Exception as exc:  # noqa: BLE001
        result = {}
        crash_sig = False
        arion_file = "unknown"
        rc = 1
        status = "SETUP_OR_IMPORT_FAILURE"
        errors = [f"{type(exc).__name__}: {exc}"]

    # Foreign-tree negative control: confirm our validator catches a child
    # redirected to a temporary fake `arion` package via PYTHONPATH.
    foreign_ctrl_caught = False
    with tempfile.TemporaryDirectory(prefix="arion-ci-foreign-") as ftd:
        fake_pkg = pathlib.Path(ftd) / "arion"
        fake_pkg.mkdir()
        (fake_pkg / "__init__.py").write_text("# planted foreign-tree control\n", encoding="utf-8")
        f_ok, f_out = probe_child_arion_file(extra_env={"PYTHONPATH": ftd})
        if f_ok:
            match_ok, _ = check_child_tree_attestation(f_out, repo_root)
            foreign_ctrl_caught = not match_ok

    child_matches_expected, _ = check_child_tree_attestation(child_arion_file, repo_root)
    report = {
        "gate": "F10-crash-append-subprocess",
        "status": status,
        "exit_code": rc,
        "require_fixed": args.require_fixed,
        "commit_sha": head,
        "expected_repo_root": str(repo_root),
        "arion_file": arion_file,
        "child_arion_file": child_arion_file,
        "child_tree_matches_expected": child_matches_expected,
        "probe_self_attests_child_tree": probe_self_attests,
        "foreign_tree_negative_control_caught": foreign_ctrl_caught,
        "crash_signal_present": crash_sig,
        "errors": errors,
        "probe_result": result,
    }
    text = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.json_out is not None:
        args.json_out.write_text(text, encoding="utf-8")
    print(
        f"F10 subprocess check: status={status} child_rc={result.get('child_returncode')} "
        f"crash_signal={crash_sig} reproduced={result.get('reproduced')} "
        f"child_tree_ok={child_matches_expected} probe_self_attests={probe_self_attests} "
        f"foreign_ctrl_caught={foreign_ctrl_caught} "
        f"after_crash={result.get('after_crash')!r} after_restart={result.get('after_restart')!r}"
    )
    for err in errors:
        print(f"FAIL: {err}", file=sys.stderr)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
