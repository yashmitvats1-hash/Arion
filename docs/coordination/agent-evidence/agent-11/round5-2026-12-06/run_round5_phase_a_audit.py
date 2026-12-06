#!/usr/bin/env python3
"""Agent 11 — Round 5 Phase A (Issue #78) Read-Only Verification & Blast-Radius Runner.

Executes against clean `git archive` snapshots of the frozen validation ref
`candidate/reliability-2026-12-05` @ `5c505a413de867d485a53ad8d66da5bd097cb9c2`
without modifying any repository ref, branch, production file, or shared gate.
"""

from __future__ import annotations

import ast
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

EVIDENCE_DIR = Path(__file__).resolve().parent
REPO_ROOT = EVIDENCE_DIR.parents[4]

FROZEN_REF = "refs/tmp/frozen_cand"
FROZEN_SHA = "5c505a413de867d485a53ad8d66da5bd097cb9c2"
MAIN_SHA = "77dad38ed05e4992a471f86c205a626e96ab81a0"
STEP1_BASE_SHA = "d03f4b02d8dc68efe589f5f86d23d4f84091a235"
FRESH11_13_SHA = "7bc4f8f438c88ae3fdf03ee8938d0c8c667c4691"
FRESH11_18_SHA = "26df9db369e6f14897f662ef304e3b5e6c62c668"


def _git(*args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=REPO_ROOT, text=True).strip()


def _extract(sha: str, dest: Path, paths: tuple[str, ...] = ()) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    p1 = subprocess.Popen(["git", "archive", sha, *paths], cwd=REPO_ROOT, stdout=subprocess.PIPE)
    assert p1.stdout is not None
    p2 = subprocess.Popen(["tar", "-x", "-C", str(dest)], stdin=p1.stdout)
    p1.stdout.close()
    rc2 = p2.wait(timeout=60)
    rc1 = p1.wait(timeout=60)
    if rc1 != 0 or rc2 != 0:
        raise RuntimeError(f"git archive {sha} failed: rc1={rc1}, rc2={rc2}")


def _clean_env(tree: Path) -> dict[str, str]:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(tree)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["ARION_EXPECTED_TREE"] = str(tree.resolve())
    env.pop("ARION_LLM_API_KEY", None)
    env.pop("ARION_LLM_BASE_URL", None)
    return env


def _verify_frozen_lineage() -> dict:
    remote_cand = _git("ls-remote", "origin", "refs/heads/candidate/reliability-2026-12-05").split()[0]
    remote_main = _git("ls-remote", "origin", "refs/heads/main").split()[0]
    assert remote_cand == FROZEN_SHA, remote_cand
    assert remote_main == MAIN_SHA, remote_main

    # Check commit-count views to resolve Fresh-11 §1.1 lineage arithmetic note!
    # Notice `5c505a4^2` (`8ba6320`) is the linear candidate lineage tip on top of `d03f4b0`!
    cand_second_parent = _git("rev-parse", f"{FROZEN_SHA}^2")
    return {
        "is_shallow_repository": _git("rev-parse", "--is-shallow-repository") == "true",
        "remote_candidate_ref_sha": remote_cand,
        "remote_main_sha": remote_main,
        "frozen_tree_sha": _git("rev-parse", f"{FROZEN_SHA}^{{tree}}"),
        "frozen_arion_subtree_sha": _git("rev-parse", f"{FROZEN_SHA}:arion"),
        "frozen_tests_subtree_sha": _git("rev-parse", f"{FROZEN_SHA}:tests"),
        "arion_resource_files_at_pin": len(
            [x for x in _git("ls-tree", "-r", "--name-only", FROZEN_SHA, "--", "arion/resource").splitlines() if x]
        ),
        "github_workflow_files_at_pin": len(
            [x for x in _git("ls-tree", "-r", "--name-only", FROZEN_SHA, "--", ".github").splitlines() if x]
        ),
        "behind_main": int(_git("rev-list", "--count", f"{FROZEN_SHA}..{MAIN_SHA}")),
        "ahead_main_all_ancestors": int(_git("rev-list", "--count", f"{MAIN_SHA}..{FROZEN_SHA}")),
        "ahead_main_first_parent": int(_git("rev-list", "--count", "--first-parent", f"{MAIN_SHA}..{FROZEN_SHA}")),
        "candidate_second_parent_tip": cand_second_parent,
        "ahead_main_via_candidate_lineage_tip_8ba6320": int(
            _git("rev-list", "--count", f"{MAIN_SHA}..{cand_second_parent}")
        ),
        "after_d03f4b0_via_candidate_lineage_tip_8ba6320": int(
            _git("rev-list", "--count", f"{STEP1_BASE_SHA}..{cand_second_parent}")
        ),
        "after_d03f4b0_all_ancestors": int(_git("rev-list", "--count", f"{STEP1_BASE_SHA}..{FROZEN_SHA}")),
        "after_d03f4b0_first_parent": int(_git("rev-list", "--count", "--first-parent", f"{STEP1_BASE_SHA}..{FROZEN_SHA}")),
    }


def _run_fresh11_suite(suite_sha: str, out_filename: str) -> dict:
    tmp = Path(tempfile.mkdtemp(prefix="arion-r5-fresh11-"))
    try:
        _extract(FROZEN_SHA, tmp)
        _extract(suite_sha, tmp, ("tests/independent/fresh-agent-11",))
        proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "tests/independent/fresh-agent-11",
                "-p",
                "no:cacheprovider",
                "-o",
                "addopts=",
                "-v",
            ],
            cwd=tmp,
            env=_clean_env(tmp),
            capture_output=True,
            text=True,
            timeout=120,
        )
        (EVIDENCE_DIR / out_filename).write_text(proc.stdout + proc.stderr, encoding="utf-8")
        summary = [ln.strip() for ln in proc.stdout.splitlines() if "passed" in ln or "failed" in ln][-1]
        return {
            "fresh11_suite_sha": suite_sha,
            "tested_source_sha": FROZEN_SHA,
            "returncode": proc.returncode,
            "summary": summary,
            "log_file": out_filename,
        }
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _run_agent11_round5_suite(out_filename: str) -> dict:
    tmp = Path(tempfile.mkdtemp(prefix="arion-r5-agent11-"))
    try:
        _extract(FROZEN_SHA, tmp)
        dest_dir = tmp / "tests" / "independent" / "agent-11"
        dest_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(
            EVIDENCE_DIR / "test_agent11_round5_retry_declaration_audit.py",
            dest_dir / "test_agent11_round5_retry_declaration_audit.py",
        )
        proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "tests/independent/agent-11/test_agent11_round5_retry_declaration_audit.py",
                "-p",
                "no:cacheprovider",
                "-o",
                "addopts=",
                "-v",
            ],
            cwd=tmp,
            env=_clean_env(tmp),
            capture_output=True,
            text=True,
            timeout=120,
        )
        (EVIDENCE_DIR / out_filename).write_text(proc.stdout + proc.stderr, encoding="utf-8")
        summary = [ln.strip() for ln in proc.stdout.splitlines() if "passed" in ln or "failed" in ln][-1]
        return {
            "tested_source_sha": FROZEN_SHA,
            "returncode": proc.returncode,
            "summary": summary,
            "log_file": out_filename,
        }
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _scan_actionspec_blast_radius() -> dict:
    """AST-scan every ActionSpec(...) call across arion/ and tests/ on frozen 5c505a4."""
    tmp = Path(tempfile.mkdtemp(prefix="arion-r5-ast-"))
    try:
        _extract(FROZEN_SHA, tmp)
        stats = {
            "arion_calls": 0,
            "tests_calls": 0,
            "tests_omitting_retry_safe": [],
            "tests_omitting_idempotent": [],
            "tests_omitting_reversible": [],
            "tests_omitting_side_effects": [],
            "tests_explicit_mutating_and_retry_safe_true": [],
            "tests_mutating_omitting_reversible_or_reversible_true": [],
            "tests_read_only_omitting_reversible": [],
            "engine_bare_retry_safe_sites": [],
        }

        def _const(node):
            if isinstance(node, ast.Constant):
                return True, node.value
            return False, None

        for root_sub, counter_key in (("arion", "arion_calls"), ("tests", "tests_calls")):
            for py in sorted((tmp / root_sub).rglob("*.py")):
                rel = str(py.relative_to(tmp))
                src = py.read_text(encoding="utf-8")
                tree = ast.parse(src, filename=rel)
                for node in ast.walk(tree):
                    if isinstance(node, ast.Call):
                        fn = node.func
                        name = fn.id if isinstance(fn, ast.Name) else (fn.attr if isinstance(fn, ast.Attribute) else "")
                        if name != "ActionSpec":
                            continue
                        stats[counter_key] += 1
                        if any(k.arg is None for k in node.keywords):
                            continue  # **kwargs helper wrapper
                        kw = {k.arg: k.value for k in node.keywords if k.arg is not None}
                        loc = f"{rel}:{node.lineno}"
                        if root_sub == "tests":
                            if "retry_safe" not in kw:
                                stats["tests_omitting_retry_safe"].append(loc)
                            if "idempotent" not in kw:
                                stats["tests_omitting_idempotent"].append(loc)
                            if "reversible" not in kw:
                                stats["tests_omitting_reversible"].append(loc)
                            if "side_effects" not in kw:
                                stats["tests_omitting_side_effects"].append(loc)

                            has_se, se_val = _const(kw["side_effects"]) if "side_effects" in kw else (False, None)
                            has_rs, rs_val = _const(kw["retry_safe"]) if "retry_safe" in kw else (False, None)
                            has_rev, rev_val = _const(kw["reversible"]) if "reversible" in kw else (False, None)

                            if has_se and se_val == "mutating" and has_rs and rs_val is True:
                                stats["tests_explicit_mutating_and_retry_safe_true"].append(loc)
                            if has_se and se_val in ("mutating", "irreversible"):
                                if "reversible" not in kw or (has_rev and rev_val is True):
                                    stats["tests_mutating_omitting_reversible_or_reversible_true"].append(loc)
                            if (not has_se and "side_effects" not in kw) or (has_se and se_val in ("none", "read_only")):
                                if "reversible" not in kw:
                                    stats["tests_read_only_omitting_reversible"].append(loc)

        eng_lines = (tmp / "arion" / "orchestration" / "engine.py").read_text(encoding="utf-8").splitlines()
        for idx, line in enumerate(eng_lines, 1):
            if "retry_safe" in line and not line.lstrip().startswith("#"):
                stats["engine_bare_retry_safe_sites"].append(f"arion/orchestration/engine.py:{idx}: {line.strip()}")

        return {
            "arion_actionspec_calls": stats["arion_calls"],
            "tests_actionspec_calls": stats["tests_calls"],
            "counts": {
                "tests_omitting_retry_safe": len(stats["tests_omitting_retry_safe"]),
                "tests_omitting_idempotent": len(stats["tests_omitting_idempotent"]),
                "tests_omitting_reversible": len(stats["tests_omitting_reversible"]),
                "tests_omitting_side_effects": len(stats["tests_omitting_side_effects"]),
                "tests_explicit_mutating_and_retry_safe_true": len(stats["tests_explicit_mutating_and_retry_safe_true"]),
                "tests_mutating_omitting_reversible_or_reversible_true": len(
                    stats["tests_mutating_omitting_reversible_or_reversible_true"]
                ),
                "tests_read_only_omitting_reversible": len(stats["tests_read_only_omitting_reversible"]),
            },
            "samples": {
                "tests_explicit_mutating_and_retry_safe_true": stats["tests_explicit_mutating_and_retry_safe_true"],
                "tests_mutating_omitting_reversible_or_reversible_true": stats[
                    "tests_mutating_omitting_reversible_or_reversible_true"
                ][:25],
                "tests_omitting_retry_safe_sample": stats["tests_omitting_retry_safe"][:20],
            },
            "engine_retry_safe_call_sites": stats["engine_bare_retry_safe_sites"],
        }
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main() -> int:
    lineage = _verify_frozen_lineage()
    f11_13 = _run_fresh11_suite(FRESH11_13_SHA, "pytest-frozen-5c505a4-fresh11-13cases.txt")
    f11_18 = _run_fresh11_suite(FRESH11_18_SHA, "pytest-frozen-5c505a4-fresh11-18cases.txt")
    a11_r5 = _run_agent11_round5_suite("pytest-frozen-5c505a4-agent11-round5.txt")
    blast = _scan_actionspec_blast_radius()

    summary = {
        "round": "Round 5 Phase A (Issue #78)",
        "frozen_lineage_verification": lineage,
        "fresh11_13case_reproduction": f11_13,
        "fresh11_18case_reproduction": f11_18,
        "agent11_round5_suite_execution": a11_r5,
        "actionspec_blast_radius_and_engine_sites": blast,
    }
    (EVIDENCE_DIR / "round5-phase-a-summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
