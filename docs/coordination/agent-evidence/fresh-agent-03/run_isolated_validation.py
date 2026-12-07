#!/usr/bin/env python3
"""Fresh-03 isolated, per-SHA approval-boundary validation runner (Issue #77).

Exports one pinned commit with ``git archive`` into a temporary directory
(never switching branches or dirtying the working checkout), overlays ONLY
Fresh-03's uniquely owned test module, verifies every exported ``arion/`` blob
OID against ``git ls-tree -r <sha> arion``, attests ``arion.__file__`` in the
exact child environment, runs pytest with JUnit XML, and writes one log + one
JSON summary per SHA.  Counts from different SHAs are NEVER pooled.

Usage:
  python3 run_isolated_validation.py --sha <40-hex> --label main-baseline \
      --classification "baseline / interim / non-canonical"
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import platform
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET

REPO = Path(__file__).resolve().parents[4]
EVIDENCE_DIR = Path(__file__).resolve().parent
TEST_REL = Path("tests/independent/fresh-03/test_approval_boundary_adversarial.py")
VENV_PYTHON = Path("/tmp/fresh03-venv/bin/python")


def _run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, text=True, capture_output=True, **kw)


def _verify_exported_arion(repo: Path, sha: str, export: Path) -> dict:
    ls = _run(["git", "-C", str(repo), "ls-tree", "-r", sha, "--", "arion"], check=True)
    expected: dict[str, str] = {}
    for line in ls.stdout.splitlines():
        meta, rel = line.split("\t", 1)
        mode, typ, oid = meta.split()
        expected[rel] = oid
    actual: dict[str, str] = {}
    for path in sorted((export / "arion").rglob("*")):
        if path.is_file():
            rel = path.relative_to(export).as_posix()
            oid = _run(["git", "hash-object", str(path)], check=True).stdout.strip()
            actual[rel] = oid
    if actual != expected:
        missing = sorted(set(expected) - set(actual))
        extra = sorted(set(actual) - set(expected))
        mismatched = sorted(k for k in set(expected) & set(actual) if expected[k] != actual[k])
        raise RuntimeError(
            f"exported arion/ differs from {sha}: missing={missing[:5]} "
            f"extra={extra[:5]} mismatched={mismatched[:5]}"
        )
    return {
        "arion_tree_oid": _run(
            ["git", "-C", str(repo), "rev-parse", f"{sha}:arion"], check=True
        ).stdout.strip(),
        "commit_tree_oid": _run(
            ["git", "-C", str(repo), "rev-parse", f"{sha}^{{tree}}"], check=True
        ).stdout.strip(),
        "arion_files_verified": len(actual),
        "arion_blobs_match": True,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sha", required=True)
    ap.add_argument("--label", required=True)
    ap.add_argument(
        "--classification", default="baseline / interim / non-canonical"
    )
    ap.add_argument("--python", default=str(VENV_PYTHON))
    ap.add_argument("--keep-export", action="store_true")
    args = ap.parse_args()

    sha = _run(
        ["git", "-C", str(REPO), "rev-parse", "--verify", f"{args.sha}^{{commit}}"],
        check=True,
    ).stdout.strip()
    short = sha[:12]
    stem = f"approval-boundary-{args.label}-{short}"
    log_path = EVIDENCE_DIR / f"{stem}.log"
    json_path = EVIDENCE_DIR / f"{stem}.json"
    xml_path = EVIDENCE_DIR / f"{stem}.junit.xml"

    work = Path(tempfile.mkdtemp(prefix=f"fresh03-{args.label}-{short}-"))
    export = work / "src"
    export.mkdir()
    started = time.monotonic()
    try:
        # 1. Exact archive export of the pinned commit.
        archive = subprocess.run(
            ["git", "-C", str(REPO), "archive", sha], capture_output=True
        )
        if archive.returncode != 0:
            raise RuntimeError(f"git archive failed: {archive.stderr.decode()}")
        tar = subprocess.run(
            ["tar", "-x", "-C", str(export)],
            input=archive.stdout,
            capture_output=True,
        )
        if tar.returncode != 0:
            raise RuntimeError(f"tar extract failed: {tar.stderr.decode()}")
        attestation = _verify_exported_arion(REPO, sha, export)

        # 2. Overlay ONLY Fresh-03's uniquely owned test file.
        dest_test = export / TEST_REL
        dest_test.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO / TEST_REL, dest_test)
        test_blob = _run(["git", "hash-object", str(dest_test)], check=True).stdout.strip()

        # 3. Hermetic offline environment.
        env = {
            k: v
            for k, v in os.environ.items()
            if not k.startswith(("ARION_LLM_", "ARION_WEBHOOK_", "OPENAI_", "ANTHROPIC_"))
        }
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["PYTHONPATH"] = str(export)
        env["FRESH03_SOURCE_ROOT"] = str(export)
        env["FRESH03_SOURCE_SHA"] = sha

        probe_code = (
            "import json, sys, sqlite3, platform, pytest, arion; "
            "from pathlib import Path; "
            "p = Path(arion.__file__).resolve(); "
            "root = Path(sys.argv[1]).resolve(); "
            "assert p.is_relative_to(root / 'arion'), f'foreign arion: {p}'; "
            "print(json.dumps({'arion_file': str(p), 'python': platform.python_version(), "
            "'pytest': pytest.__version__, 'sqlite': sqlite3.sqlite_version, "
            '\'platform\': platform.platform()}))'
        )
        probe = subprocess.run(
            [args.python, "-c", probe_code, str(export)],
            env=env, cwd=export, text=True, capture_output=True,
        )
        if probe.returncode != 0:
            raise RuntimeError(f"child attestation failed: {probe.stderr}")
        child_env = json.loads(probe.stdout.strip())

        cmd = [
            args.python, "-m", "pytest",
            "-o", "addopts=",
            "-p", "no:cacheprovider",
            "-ra", "-v",
            f"--junitxml={xml_path}",
            TEST_REL.as_posix(),
        ]
        t0 = time.monotonic()
        proc = subprocess.run(
            cmd, env=env, cwd=export, text=True, capture_output=True
        )
        pytest_seconds = round(time.monotonic() - t0, 3)

        cases = []
        counts = {"tests": 0, "passed": 0, "failed": 0, "errors": 0, "skipped": 0}
        if xml_path.exists():
            root_el = ET.parse(xml_path).getroot()
            suite = root_el.find("testsuite") if root_el.tag == "testsuites" else root_el
            counts["tests"] = int(suite.attrib.get("tests", 0))
            counts["failed"] = int(suite.attrib.get("failures", 0))
            counts["errors"] = int(suite.attrib.get("errors", 0))
            counts["skipped"] = int(suite.attrib.get("skipped", 0))
            counts["passed"] = (
                counts["tests"] - counts["failed"] - counts["errors"] - counts["skipped"]
            )
            for tc in suite.findall("testcase"):
                classname = tc.attrib.get("classname", "")
                name = tc.attrib["name"]
                rel_class = classname.replace(".", "/")
                if not rel_class.endswith(".py"):
                    rel_class += ".py"
                nodeid = f"{rel_class}::{name}"
                failure = tc.find("failure")
                error = tc.find("error")
                skipped = tc.find("skipped")
                if error is not None:
                    verdict, detail = "ERROR", (error.attrib.get("message") or "")[:400]
                elif failure is not None:
                    verdict, detail = "FAIL", (failure.attrib.get("message") or "")[:400]
                elif skipped is not None:
                    verdict, detail = "SKIPPED", (skipped.attrib.get("message") or "")[:400]
                else:
                    verdict, detail = "PASS", ""
                cases.append({
                    "nodeid": nodeid,
                    "verdict": verdict,
                    "seconds": float(tc.attrib.get("time", 0.0)),
                    "detail": " ".join(detail.split()),
                })

        summary_tail = [
            line for line in proc.stdout.splitlines()
            if re.search(r"(passed|failed|error|skipped|xfailed|no tests ran)", line)
        ][-3:]

        record = {
            "agent": "Fresh-03",
            "classification": args.classification,
            "ci": False,
            "source_sha": sha,
            "report_branch": "arena/4d945d75-arion",
            "report_pr": 74,
            "test_file": TEST_REL.as_posix(),
            "test_file_blob_oid": test_blob,
            "overlay_files": [TEST_REL.as_posix()],
            "attestation": attestation,
            "environment": child_env,
            "command": " ".join(cmd),
            "cwd": str(export),
            "pytest_seconds": pytest_seconds,
            "exit_code": proc.returncode,
            "junit_counts": counts,
            "summary_lines": summary_tail,
            "cases": cases,
        }
        json_path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
        log_path.write_text(
            "\n".join([
                f"# Fresh-03 isolated validation — {args.label}",
                f"classification: {args.classification} (LOCAL, NOT GitHub Actions CI)",
                f"source_sha: {sha}",
                f"attestation: {json.dumps({**attestation, **child_env}, sort_keys=True)}",
                f"test_file_blob_oid: {test_blob}",
                f"cwd: {export}",
                f"env: PYTHONPATH={export} FRESH03_SOURCE_ROOT={export} PYTHONDONTWRITEBYTECODE=1 (ARION_LLM_*/ARION_WEBHOOK_* stripped)",
                f"command: {' '.join(cmd)}",
                "",
                "=== STDOUT ===",
                proc.stdout,
                "=== STDERR ===",
                proc.stderr,
                f"=== EXIT CODE: {proc.returncode} ({pytest_seconds}s) ===",
            ]) + "\n",
            encoding="utf-8",
        )

        print(f"[{args.label} @ {short}] exit={proc.returncode} counts={counts} time={pytest_seconds}s")
        for c in cases:
            mark = "PASS" if c["verdict"] == "PASS" else c["verdict"]
            print(f"  {mark:7s} {c['nodeid'].split('::')[-1]}")
            if c["detail"]:
                print(f"          {c['detail'][:220]}")
        return 0
    finally:
        if not args.keep_export:
            shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
