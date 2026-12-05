"""Agent 2 — single-point mutation sensitivity for the F01–F12 guards (read-only audit).

Each mutation replaces one guard in a DISPOSABLE worktree with an inert string, runs the
finding's focused regression file plus the issue-18 gate file, records which tests fail,
and restores the file with ``git checkout --``.  Production files in tracked branches are
never touched; run this only in a throw-away worktree.

Usage:
    python agent02_mutation_sensitivity.py <tree> [--only F01,F02,F11] [--json out.json]

A run that does not terminate within the per-mutation cap is killed and recorded as a hang.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import signal
import subprocess
import sys
from pathlib import Path

PY = sys.executable
ISSUE18 = "tests/test_issue18_audit_regressions.py"
ANSI = re.compile(r"\x1b\[[0-9;]*m")

F = {
    "F01": ["tests/test_f01_unsupported_intents.py"],
    "F02": ["tests/test_f02_goal_plan_coverage.py"],
    "F03": ["tests/test_f03_skipped_work.py"],
    "F04": ["tests/test_f04_http_status_verification.py"],
    "F05": ["tests/test_git_metadata_containment.py"],
    "F06": ["tests/test_write_tempfile_safety.py"],
    "F07": ["tests/test_f07_approval_payload_binding.py"],
    "F08": ["tests/test_f08_redirect_policy_boundary.py"],
    "F09": ["tests/test_f09_provider_bounded_read.py"],
    "F10": ["tests/test_mutation_crash_integrity.py", "tests/test_f10_crash_recovery_verification.py"],
    "F11": ["tests/test_f11_closed_declaration_taxonomy.py"],
    "F12": ["tests/test_f12_finite_observation_contract.py"],
}
GATE = {"F01": "F01-deterministic-rename", "F02": "F02-model-rename", "F03": "F03-memory-skip",
        "F04": "F04-http-500", "F05": "F05-git-dotgit-symlink", "F06": "F06-write-temp-symlink",
        "F07": "F07-approval-payload", "F08": "F08-redirect-boundary", "F09": "F09-provider-read-bound",
        "F10": "F10-crash-append", "F11": "F11-declaration-taxonomy", "F12": "F12-finite-observation"}
MUT = {
    "F01": [("arion/intelligence/planner.py",
             "        unsupported = unsupported_intent(goal_description)\n",
             "        unsupported = None\n")],
    "F02": [("arion/intelligence/goal_coverage.py",
             "    effects = requested_effects(goal_description, _COVERED_EFFECTS)\n",
             "    effects = []\n")],
    "F03": [("arion/cognition/progress.py",
             "        if skipped_only and not latest_failed:\n", "        if False:\n")],
    "F04a": [("arion/orchestration/engine.py",
              "                and low <= status <= high\n", "                and True\n")],
    "F04b": [("arion/capabilities/registry.py",
              "    if default_policy in SEMANTIC_VERIFICATION_POLICIES:\n", "    if False:\n")],
    "F05": [("arion/capabilities/git.py",
             "        resolved = candidate.resolve()\n", "        resolved = candidate\n")],
    "F05b": [("arion/capabilities/git.py",
              "        if isinstance(exc, dirfs.ComponentSymlinkError):\n            raise CapabilityError(",
              "        if isinstance(exc, dirfs.ComponentSymlinkError):\n            return None\n            raise CapabilityError(")],
    "F07": [("arion/orchestration/engine.py",
             "        fp[\"params_digest\"] = self._params_digest(request.params)\n",
             "        fp[\"params_digest\"] = \"\"\n")],
    "F08": [("arion/orchestration/engine.py",
             "                return bool(allows(target))\n", "                return True\n")],
    "F09": [("arion/intelligence/providers/openai_compat.py",
             "            raw = resp.read(max_bytes + 1)\n", "            raw = resp.read()\n")],
    "F10": [("arion/orchestration/engine.py",
             "    def _persist_mutation_intent(self, task: Task, step: PlanStep, spec) -> None:\n",
             "    def _persist_mutation_intent(self, task: Task, step: PlanStep, spec) -> None:\n        return\n")],
    "F11": [("arion/capabilities/registry.py",
             "        validate_action_declaration(action, capability=name)\n", "        pass\n")],
    "F12a": [("arion/capabilities/observations.py",
              "    elif isinstance(value, float) and not math.isfinite(value):\n", "    elif False:\n")],
    "F12b": [("arion/capabilities/observations.py",
              "    elif isinstance(value, float) and not math.isfinite(value):\n", "    elif False:\n"),
             ("arion/capabilities/observations.py",
              "encoded = json.dumps(dict(value), allow_nan=False)",
              "encoded = json.dumps(dict(value), allow_nan=True)")],
}
EXTRA = {"F04b": ["tests/test_round22_false_success_loop.py"]}
TIMEOUT = {"F03": 150, "F10": 420}


def run(tree: Path, files: list[str], timeout: int) -> dict:
    cmd = [PY, "-m", "pytest", "-q", "-ra", "-p", "no:cacheprovider", *files]
    p = subprocess.Popen(cmd, cwd=tree, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                         env={**os.environ, "PYTHONPATH": str(tree), "NO_COLOR": "1", "PY_COLORS": "0"},
                         start_new_session=True)
    try:
        out, _ = p.communicate(timeout=timeout)
        rc, timed_out = p.returncode, False
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        out, _ = p.communicate()
        rc, timed_out = None, True
    out = ANSI.sub("", out)
    failed = sorted({l.split(" ")[1] for l in out.splitlines() if l.startswith(("FAILED ", "ERROR "))})
    return {"exit": rc, "timed_out": timed_out, "n_failed": len(failed), "failed": failed}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("tree", type=Path)
    ap.add_argument("--only", default="")
    ap.add_argument("--json", type=Path)
    args = ap.parse_args()
    tree = args.tree.resolve()
    only = {m for m in args.only.split(",") if m}
    res: dict[str, dict] = {}
    for mid, muts in MUT.items():
        base = mid.rstrip("ab") if mid[-1] in "ab" and mid[:-1] in F else mid
        if only and mid not in only and base not in only:
            continue
        files = list(F[base]) + EXTRA.get(mid, [])
        touched = []
        ok = True
        for rel, old, new in muts:
            p = tree / rel
            src = p.read_text()
            if src.count(old) != 1:
                res[mid] = {"error": f"pattern count {src.count(old)} in {rel}"}
                ok = False
                break
            p.write_text(src.replace(old, new))
            touched.append(rel)
        if ok:
            try:
                r = run(tree, files + [ISSUE18], TIMEOUT.get(base, 240))
            finally:
                subprocess.run(["git", "checkout", "--", *touched], cwd=tree, check=True)
            r["gate_failed"] = any(GATE[base] in f for f in r["failed"])
            r["ordinary_failed"] = [f for f in r["failed"] if "test_issue18" not in f]
            res[mid] = r
        r = res[mid]
        print(f"MUT {mid}: exit={r.get('exit')} timed_out={r.get('timed_out')} "
              f"n_failed={r.get('n_failed')} gate_failed={r.get('gate_failed')} {r.get('error', '')}",
              flush=True)
    if args.json:
        args.json.write_text(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
