#!/usr/bin/env python3
"""Fail-closed CI environment and platform-contract guard for Arion.

Supported contract: Linux + CPython 3.11 + /proc/self/fd + O_NOFOLLOW/O_DIRECTORY
+ dir_fd + working filesystem symlinks + SQLite WAL/FULL synchronous mode +
installed `arion` package matching the current checkout + exact pinned tool
versions from `requirements-dev.lock`.

Exits 0 only if every check passes; exits 1 with a diagnostic listing all
failures otherwise. This prevents tests from silently passing or skipping
because of missing OS or environment primitives.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import pathlib
import platform
import re
import sqlite3
import subprocess
import sys
import tempfile
from typing import Mapping

_PIN_RE = re.compile(r"^([A-Za-z0-9_.-]+)==([A-Za-z0-9_.+-]+)")

_FINGERPRINT_ANCHORS: tuple[str, ...] = (
    "arion/__init__.py",
    "arion/bootstrap.py",
    "arion/orchestration/engine.py",
    "arion/state/store.py",
    "arion/memory/guidance.py",
    "scripts/audit_issue18_repro.py",
)


def _sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _git_rev(repo_root: pathlib.Path, spec: str) -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", spec],
            cwd=str(repo_root),
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except Exception:  # noqa: BLE001
        return "unknown"


def probe_clean_subprocess_import() -> tuple[bool, str]:
    """Import `arion` in a child interpreter from /tmp with PYTHONPATH unset.

    Proves subprocesses (including crash-recovery children such as F10) resolve
    the editable install without relying on repo-root `cwd` or `PYTHONPATH`.
    """
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    tmp_cwd = tempfile.gettempdir()
    proc = subprocess.run(
        [sys.executable, "-c", "import arion, pathlib; print(pathlib.Path(arion.__file__).resolve())"],
        cwd=tmp_cwd,
        env=env,
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or f"rc={proc.returncode}").strip()
        return False, detail[-500:]
    return True, proc.stdout.strip().splitlines()[-1]


def build_import_fingerprint(repo_root: pathlib.Path) -> dict[str, object]:
    """Compute an immutable SHA-256 + git-OID fingerprint for the imported tree."""
    anchors: dict[str, str] = {}
    for rel in _FINGERPRINT_ANCHORS:
        p = repo_root / rel
        if p.is_file():
            anchors[rel] = _sha256_file(p)
    return {
        "repo_root": str(repo_root.resolve()),
        "git_head": _git_rev(repo_root, "HEAD"),
        "git_arion_tree": _git_rev(repo_root, "HEAD:arion"),
        "git_tests_tree": _git_rev(repo_root, "HEAD:tests"),
        "executable": str(pathlib.Path(sys.executable).resolve()),
        "anchor_sha256": anchors,
    }


def parse_lockfile_versions(lock_text: str) -> dict[str, str]:
    """Extract lowercase distribution -> pinned version from requirements-dev.lock."""
    pins: dict[str, str] = {}
    for raw in lock_text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith("--hash="):
            continue
        m = _PIN_RE.match(line)
        if m:
            pins[m.group(1).lower()] = m.group(2)
    return pins


def check_platform_contract(
    *,
    sys_platform: str | None = None,
    version_info: tuple[int, int] | None = None,
    proc_self_fd_exists: bool | None = None,
    has_o_nofollow: bool | None = None,
    has_o_directory: bool | None = None,
    supports_dir_fd: bool | None = None,
    expected_repo_root: pathlib.Path | None = None,
    lockfile_path: pathlib.Path | None = None,
    installed_versions: Mapping[str, str] | None = None,
    check_symlinks: bool = True,
    check_sqlite: bool = True,
    check_cli_entrypoint: bool = True,
    check_subprocess_import: bool = False,
) -> tuple[bool, list[str], dict[str, object]]:
    """Run all platform and dependency checks. Returns (ok, failures, facts)."""
    failures: list[str] = []
    plat = sys.platform if sys_platform is None else sys_platform
    ver = sys.version_info[:2] if version_info is None else version_info
    proc_fd = os.path.isdir("/proc/self/fd") if proc_self_fd_exists is None else proc_self_fd_exists
    o_nofollow = (getattr(os, "O_NOFOLLOW", 0) != 0) if has_o_nofollow is None else has_o_nofollow
    o_directory = (getattr(os, "O_DIRECTORY", 0) != 0) if has_o_directory is None else has_o_directory
    dir_fd = (os.open in getattr(os, "supports_dir_fd", set())) if supports_dir_fd is None else supports_dir_fd

    facts: dict[str, object] = {
        "platform": plat,
        "platform_detail": platform.platform(),
        "python_version": sys.version.split()[0],
        "python_minor": f"{ver[0]}.{ver[1]}",
        "sqlite_version": sqlite3.sqlite_version,
        "proc_self_fd": proc_fd,
        "o_nofollow": o_nofollow,
        "o_directory": o_directory,
        "supports_dir_fd": dir_fd,
    }

    if not plat.startswith("linux"):
        failures.append(f"UNSUPPORTED PLATFORM: Arion CI requires Linux, got {plat!r}")
    if ver != (3, 11):
        failures.append(f"UNSUPPORTED PYTHON: Arion CI requires Python 3.11, got {ver[0]}.{ver[1]}")
    if not proc_fd:
        failures.append("MISSING /proc/self/fd: required for identity-bound mutation publication")
    if not o_nofollow:
        failures.append("MISSING os.O_NOFOLLOW: symlink-safe descriptor opens unavailable")
    if not o_directory:
        failures.append("MISSING os.O_DIRECTORY: directory-anchored descriptor opens unavailable")
    if not dir_fd:
        failures.append("MISSING dir_fd support on os.open")

    if check_symlinks:
        try:
            with tempfile.TemporaryDirectory(prefix="arion-ci-sym-") as td:
                root = pathlib.Path(td)
                target = root / "target.txt"
                target.write_text("ok", encoding="utf-8")
                link = root / "link.txt"
                link.symlink_to(target)
                if not link.is_symlink() or link.resolve() != target.resolve():
                    failures.append("SYMLINK CHECK FAILED: created link did not resolve to target")
                facts["symlinks_supported"] = True
        except OSError as exc:
            facts["symlinks_supported"] = False
            failures.append(f"SYMLINKS UNAVAILABLE: {type(exc).__name__}: {exc}")

    if check_sqlite:
        try:
            with tempfile.TemporaryDirectory(prefix="arion-ci-sql-") as td:
                db = pathlib.Path(td) / "probe.db"
                conn = sqlite3.connect(str(db))
                try:
                    jm = conn.execute("PRAGMA journal_mode=WAL").fetchone()[0]
                    syn = conn.execute("PRAGMA synchronous").fetchone()[0]
                    facts["sqlite_journal_mode"] = str(jm).lower()
                    facts["sqlite_synchronous"] = int(syn)
                    if str(jm).lower() != "wal":
                        failures.append(f"SQLITE WAL FAILED: got journal_mode={jm!r}")
                    if int(syn) < 2:
                        failures.append(f"SQLITE DURABILITY LOW: expected synchronous>=2 (FULL), got {syn!r}")
                finally:
                    conn.close()
        except sqlite3.Error as exc:
            failures.append(f"SQLITE PROBE FAILED: {exc}")

    if expected_repo_root is not None:
        expected = expected_repo_root.resolve()
        facts["import_fingerprint"] = build_import_fingerprint(expected)
        parent_arion_file: pathlib.Path | None = None
        try:
            import arion  # noqa: PLC0415

            parent_arion_file = pathlib.Path(arion.__file__).resolve()
            facts["arion_file"] = str(parent_arion_file)
            try:
                parent_arion_file.relative_to(expected)
            except ValueError:
                failures.append(
                    f"ARION IMPORT MISMATCH: imported {parent_arion_file}, expected inside {expected}"
                )
        except Exception as exc:  # noqa: BLE001
            failures.append(f"ARION IMPORT FAILED: {type(exc).__name__}: {exc}")

        if check_subprocess_import:
            sub_ok, sub_out = probe_clean_subprocess_import()
            facts["subprocess_import_ok"] = sub_ok
            facts["subprocess_arion_file"] = sub_out if sub_ok else None
            if not sub_ok:
                failures.append(
                    f"SUBPROCESS IMPORT FAILED (cwd=/tmp, PYTHONPATH unset): {sub_out}"
                )
            else:
                sub_path = pathlib.Path(sub_out).resolve()
                try:
                    sub_path.relative_to(expected)
                except ValueError:
                    failures.append(
                        f"SUBPROCESS ARION IMPORT MISMATCH: child imported {sub_path}, expected inside {expected}"
                    )
                if parent_arion_file is not None and sub_path != parent_arion_file:
                    failures.append(
                        f"SUBPROCESS ARION DRIFT: child imported {sub_path} != parent {parent_arion_file}"
                    )

    if check_cli_entrypoint:
        cli_path = pathlib.Path(sys.executable).parent / "arion"
        facts["arion_cli"] = str(cli_path)
        if not cli_path.is_file() or not os.access(cli_path, os.X_OK):
            failures.append(f"MISSING CLI ENTRYPOINT: expected executable at {cli_path}")

    if lockfile_path is not None:
        if not lockfile_path.is_file():
            failures.append(f"MISSING LOCKFILE: {lockfile_path}")
        else:
            pins = parse_lockfile_versions(lockfile_path.read_text(encoding="utf-8"))
            if not pins:
                failures.append(f"EMPTY LOCKFILE: no == pins found in {lockfile_path}")
            checked: dict[str, str] = {}
            for pkg, expected_ver in sorted(pins.items()):
                if installed_versions is not None:
                    actual = installed_versions.get(pkg)
                else:
                    try:
                        actual = importlib.metadata.version(pkg)
                    except importlib.metadata.PackageNotFoundError:
                        actual = None
                checked[pkg] = actual or "<missing>"
                if actual is None:
                    failures.append(f"MISSING PINNED PACKAGE: {pkg}=={expected_ver}")
                elif actual != expected_ver:
                    failures.append(
                        f"DEPENDENCY VERSION DRIFT: {pkg} installed={actual!r} != locked={expected_ver!r}"
                    )
            facts["locked_packages"] = checked

    return (len(failures) == 0), failures, facts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify Arion CI Linux/Python 3.11 platform contract.")
    parser.add_argument("--lockfile", type=pathlib.Path, default=None, help="Path to requirements-dev.lock")
    parser.add_argument(
        "--repo-root",
        type=pathlib.Path,
        default=pathlib.Path(__file__).resolve().parent.parent,
        help="Expected repo root for `import arion`",
    )
    parser.add_argument("--no-cli-check", action="store_true", help="Skip checking the `arion` console script")
    parser.add_argument(
        "--no-subprocess-check",
        action="store_true",
        help="Skip clean subprocess import check from /tmp with PYTHONPATH unset",
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON output to stdout")
    parser.add_argument("--json-out", type=pathlib.Path, default=None, help="Write JSON facts/fingerprint to file")
    args = parser.parse_args(argv)

    ok, failures, facts = check_platform_contract(
        expected_repo_root=args.repo_root,
        lockfile_path=args.lockfile,
        check_cli_entrypoint=not args.no_cli_check,
        check_subprocess_import=not args.no_subprocess_check,
    )
    payload = json.dumps({"ok": ok, "failures": failures, "facts": facts}, indent=2, sort_keys=True) + "\n"
    if args.json_out is not None:
        args.json_out.write_text(payload, encoding="utf-8")
    if args.json:
        print(payload, end="")
    else:
        fp = facts.get("import_fingerprint") or {}
        head = fp.get("git_head", "unknown") if isinstance(fp, dict) else "unknown"
        print(
            f"platform={facts['platform']} python={facts['python_version']} "
            f"sqlite={facts['sqlite_version']} proc_fd={facts['proc_self_fd']} "
            f"symlinks={facts.get('symlinks_supported')} "
            f"sub_import={facts.get('subprocess_import_ok')} head={str(head)[:12]}"
        )
        if ok:
            print("PASS: platform, import-fingerprint, and dependency contract satisfied.")
        else:
            for item in failures:
                print(f"FAIL: {item}", file=sys.stderr)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
