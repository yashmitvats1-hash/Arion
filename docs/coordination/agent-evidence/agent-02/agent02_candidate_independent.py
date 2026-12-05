"""Agent 2 — Issue #61: other agents' reproducer / gate files executed on the canonical candidate.

Same contract as ``agent02_independent_reproducers.py`` (Round 4) with three changes:

* the file map is the one observed on 2026-12-05 after the foreign branches advanced;
* the Agent 2 strict-XPASS plugin is loaded so every strict xfail that passes is listed
  with its node id and reason (a strict XPASS is a requirement that is met on the
  candidate but still booked as unfixed);
* Agent 19's autonomy-exclusion gate (evidence directory, not ``tests/``) and Agent 30's
  standalone acceptance runners are executed as well.

Nothing is written to the candidate's tracked files: every extracted file is removed again.

Usage:
    python agent02_candidate_independent.py <disposable-tree-at-candidate> <out.txt> [--only LABEL,...]
"""
from __future__ import annotations

import argparse
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

PY = sys.executable
PLUGIN_DIR = Path(__file__).resolve().parent
ANSI = re.compile(r"\x1b\[[0-9;]*m")
A19 = "docs/coordination/agent-evidence/agent-19"
# label -> (branch, test files, support files copied but not run)
AGENTS: dict[str, tuple[str, list[str], list[str]]] = {
    "agent-06": ("origin/arena/37d122c8-arion", [
        "tests/test_memory_legacy_revalidation.py", "tests/test_r22_c08_interrupted_steps.py",
        "tests/test_r3_g03_denial_provenance.py", "tests/test_r3_g04_goal_terminal_on_refused_work.py",
        "tests/test_outcome_truth_round2_2.py", "tests/test_redteam_outcome_chains.py",
        "tests/test_canonical_outcome_round2_1.py", "tests/test_false_success_regression.py"], []),
    "agent-17": ("origin/arena/640c8b53-arion", [
        "tests/test_outcome_truth_contract.py", "tests/test_false_success_knowledge_chain.py",
        "tests/test_agent17_learning_guarantees.py"], ["tests/outcome_contract_reference.py"]),
    "agent-15": ("origin/arena/dcdd596d-arion", [
        "tests/test_agent15_optional_consistency_round4.py", "tests/test_agent15_required_optional_proposal.py",
        "tests/test_false_success_chains_round22.py",
        "tests/test_outcome_truth_round21.py", "tests/test_redteam_agent15.py",
        "tests/test_redteam_round3_agent15.py"], []),
    "agent-04": ("origin/arena/774aeba4-arion", [
        "tests/test_agent4_false_success_memory_regression.py", "tests/test_agent4_outcome_truth_regression.py",
        "tests/test_agent4_round22_outcome_semantics.py", "tests/test_agent4_round3_memory_corruption.py",
        "tests/test_agent4_round4_canonical_memory_probes.py"], []),
    "agent-27": ("origin/arena/d5a28be7-arion", ["tests/test_ci_reproducibility_contract.py"], []),
    "agent-25": ("origin/arena/cfefba98-arion", [
        "tests/test_agent25_issue45_composition.py", "tests/test_agent25_issue45_multicycle.py"], []),
    "agent-21": ("origin/arena/b8381118-arion", ["tests/test_agent21_30_terminal_state_proposal.py"], []),
    "agent-22": ("origin/arena/c1c7c4b5-arion", [
        "tests/independent/agent-22/test_issue45_http_verification_validator.py",
        "tests/test_agent22_http_verification_authority.py",
        "tests/test_agent22_verification_contract.py"], []),
    "agent-10": ("origin/arena/b976ac2b-arion", [
        "tests/test_agent10_benchmark_catalog_parity.py", "tests/test_agent10_round3_capability_boundary.py",
        "tests/test_no_false_success_invariant.py", "tests/test_outcome_truth_cases.py"], []),
    "agent-03": ("origin/arena/b359d664-arion", [
        "tests/test_round2_outcome_truth.py", "tests/test_round2_retrieval_provenance.py",
        "tests/test_round2_strategy_outcome_achievement.py", "tests/test_round3_learning_path_gates.py"], []),
    "agent-28": ("origin/arena/8f8b0796-arion", [
        "tests/test_agent28_denial_provenance.py", "tests/test_agent28_legacy_verification_provenance.py",
        "tests/test_agent28_repro_harness_integrity.py", "tests/test_agent28_shared_resume.py"], []),
    "agent-14": ("origin/arena/4954427b-arion", [
        "tests/test_agent14_authz_denial_provenance.py", "tests/test_canonical_outcome_truth_repro.py",
        "tests/test_evaluation_framework.py", "tests/test_false_success_and_memory_reliability.py"], []),
    "agent-23": ("origin/arena/ef6bf8d5-arion", [
        "tests/test_agent23_concurrent_crash_review.py", "tests/test_agent23_recovery_registry_unavailable.py",
        "tests/test_crash_recovery_at_least_once.py"], []),
    "agent-30": ("origin/arena/6f0ef84a-arion", [], []),
    "agent-24": ("origin/arena/ab1896cc-arion", [
        "tests/independent/agent-24/test_agent24_issue45_canonical_gates.py",
        "tests/test_agent24_memory_admission_provenance.py",
        "tests/test_agent24_poisoning_and_correction.py"], []),
    "agent-13": ("origin/arena/493ae8e6-arion", [
        "tests/test_false_success_and_memory_reliability.py",
        "tests/test_round3_reliability_regressions.py"], []),
    "agent-19": ("origin/arena/10181e62-arion", [
        "tests/test_false_success_invariant.py", "tests/test_consciousness_claim_hygiene.py",
        f"{A19}/test_agent19_autonomy_exclusion.py"], [f"{A19}/check_agent19_autonomy_exclusion.py"]),
    "agent-29": ("origin/arena/b5b8fb28-arion", [
        "tests/harness/test_harness_integrity.py", "tests/harness/test_subprocess_gate_integrity.py"], []),
}
AGENT30_RUNNERS = ("tests/acceptance/agent30_baseline_probe.py", "tests/acceptance/agent30_goal_acceptance.py",
                   "tests/acceptance/agent30_issue45_probes.py")
TIMEOUT = 480


def sh(cmd: list[str], cwd: Path, timeout: int, extra_env: dict[str, str] | None = None,
       extra_path: str = "") -> tuple[int | None, str]:
    env = {**os.environ, "PYTHONPATH": f"{cwd}:{PLUGIN_DIR}{extra_path}", "NO_COLOR": "1", "PY_COLORS": "0"}
    env.update(extra_env or {})
    p = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                         env=env, start_new_session=True)
    try:
        out, _ = p.communicate(timeout=timeout)
        return p.returncode, out
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        out, _ = p.communicate()
        return None, out


def pytest_cmd(rel: str) -> list[str]:
    return [PY, "-m", "pytest", "-o", "addopts=", "-q", "-ra", "--tb=line", "-p", "no:cacheprovider",
            "-p", "agent02_strict_xpass_plugin", rel]


def summarize(out: str) -> tuple[str, list[str], int, list[str], list[str]]:
    olines = out.splitlines()
    summary = next((l for l in reversed(olines)
                    if re.search(r"\b(passed|failed|error|skipped|xfailed|no tests ran)\b", l)), "")
    bad = [l for l in olines if l.startswith(("FAILED ", "ERROR "))]
    xpass = sum(1 for l in olines if l.startswith("[XPASS(strict)]"))
    reasons: list[str] = []
    for l in olines:
        if l.startswith("[XPASS(strict)]") or re.match(r"^\S+\.py:\d+: ", l):
            r = l.strip()
            if r not in reasons:
                reasons.append(r)
    nodes = [l.split("STRICTXPASS ", 1)[1].strip() for l in olines if "STRICTXPASS " in l]
    return summary.strip()[:200], bad, xpass, reasons, nodes


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("tree", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--only", default="")
    args = ap.parse_args()
    tree = args.tree.resolve()
    only = {a for a in args.only.split(",") if a}
    lines: list[str] = []
    for label, (branch, tests, support) in AGENTS.items():
        if only and label not in only:
            continue
        head = subprocess.run(["git", "rev-parse", "--short", branch], cwd=tree, capture_output=True,
                              text=True).stdout.strip()
        copied: list[str] = []
        extra = subprocess.run(["git", "ls-tree", "-r", "--name-only", branch, "--", "scripts"], cwd=tree,
                               capture_output=True, text=True).stdout.split()
        cand = subprocess.run(["git", "ls-tree", "-r", "--name-only", "HEAD", "--", "scripts"], cwd=tree,
                              capture_output=True, text=True).stdout.split()
        support = [*support, *[p for p in extra if p.endswith(".py") and p not in cand]]
        if label == "agent-30":
            tests = list(AGENT30_RUNNERS)
        for rel in [*support, *tests]:
            dst = tree / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            blob = subprocess.run(["git", "show", f"{branch}:{rel}"], cwd=tree, capture_output=True)
            if blob.returncode:
                lines.append(f"{label} {branch}@{head} MISSING {rel}")
                continue
            dst.write_bytes(blob.stdout)
            copied.append(rel)
        for rel in tests:
            if rel not in copied:
                continue
            t0 = time.time()
            if label == "agent-30":
                rc, out = sh([PY, rel], tree, TIMEOUT, extra_path=f":{tree}/tests/acceptance")
            else:
                extra_env = {"AGENT21_EXPECT_ARION": f"{tree}/arion/"} if label == "agent-21" else None
                rc, out = sh(pytest_cmd(rel), tree, TIMEOUT, extra_env=extra_env)
            out = ANSI.sub("", out)
            summary, bad, xpass, reasons, nodes = summarize(out)
            status = "TIMEOUT" if rc is None else f"exit={rc}"
            lines.append(f"{label} {branch}@{head} {rel} {status} {time.time() - t0:.1f}s :: "
                         f"{summary} :: strict_xpass={xpass} reasons={len(reasons)}")
            for b in bad[:12]:
                lines.append("    " + b[:180])
            if len(bad) > 12:
                lines.append(f"    ... {len(bad) - 12} more FAILED/ERROR lines")
            for reason in reasons[:25]:
                lines.append("    why " + reason[:180])
            if len(reasons) > 25:
                lines.append(f"    ... {len(reasons) - 25} more reasons")
            for n in nodes[:40]:
                lines.append("    strictxpass " + n[:240])
            if len(nodes) > 40:
                lines.append(f"    ... {len(nodes) - 40} more strict XPASS nodes")
            for b in [l for l in out.splitlines() if "ModuleNotFoundError" in l or "ImportError" in l][:2]:
                lines.append("    setup: " + b.strip()[:180])
            if label == "agent-30":
                rows = [l for l in out.splitlines() if l.startswith("{")]
                for r in rows[:60]:
                    lines.append("    json " + r.strip()[:420])
                for l in out.splitlines()[-4:]:
                    lines.append("    tail " + l.strip()[:200])
        if label == "agent-19":
            checker = tree / A19 / "check_agent19_autonomy_exclusion.py"
            if checker.exists():
                rc, out = sh([PY, str(checker), "--root", str(tree)], tree, 120)
                lines.append(f"{label} {branch}@{head} {A19}/check_agent19_autonomy_exclusion.py --root <tree> "
                             f"exit={rc}")
                for l in ANSI.sub("", out).splitlines()[:12]:
                    lines.append("    " + l.strip()[:200])
        subprocess.run(["git", "clean", "-fdq", "--", "tests", "scripts", "docs/coordination/agent-evidence/agent-19"],
                       cwd=tree)
        args.out.write_text("\n".join(lines) + "\n")
        print(f"{label} done", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
