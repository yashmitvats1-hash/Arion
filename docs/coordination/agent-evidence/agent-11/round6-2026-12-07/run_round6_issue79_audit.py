#!/usr/bin/env python3
"""Agent 11 — Round 6 / Issue #79 Verification & Compatibility Runner.

Executes strictly against clean `/tmp` `git archive` snapshots of:
  1. Frozen validation baseline: `candidate/reliability-2026-12-05` @ `5c505a413de867d485a53ad8d66da5bd097cb9c2`
  2. Agent 6 scoped retry patch proposal: `958511d37117dbfac5761b2165d9e03073e31ac6`

Never pools counts across SHAs. Modifies zero production, test, or shared-gate files.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

EVIDENCE_DIR = Path(__file__).resolve().parent
REPO_ROOT = EVIDENCE_DIR.parents[4]
R5_SUITE = REPO_ROOT / "docs/coordination/agent-evidence/agent-11/round5-2026-12-06/test_agent11_round5_retry_declaration_audit.py"
R6_SUITE = EVIDENCE_DIR / "test_agent11_round6_issue79_retry_patch_audit.py"

MAIN_SHA = "77dad38ed05e4992a471f86c205a626e96ab81a0"
FROZEN_SHA = "5c505a413de867d485a53ad8d66da5bd097cb9c2"
PROPOSAL_SHA = "958511d37117dbfac5761b2165d9e03073e31ac6"
FRESH11_18_SHA = "26df9db369e6f14897f662ef304e3b5e6c62c668"
AGENT11_RESOURCE_SHA = "fd3af58206869c1648d871aaacb11a41eef462af"

AGENT11_RESOURCE_TESTS = (
    "tests/test_resource_budget.py",
    "tests/test_resource_cache.py",
    "tests/test_resource_degradation.py",
    "tests/test_resource_estimator.py",
    "tests/test_resource_governor.py",
    "tests/test_resource_isolation_readiness.py",
    "tests/test_resource_limits.py",
    "tests/test_resource_model_policy.py",
    "tests/test_resource_round3_validation.py",
    "tests/test_resource_scheduling.py",
)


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


def _parse_counts(output: str) -> dict[str, int]:
    collected = 0
    m_col = re.search(r"collected\s+(\d+)\s+items?", output)
    if m_col:
        collected = int(m_col.group(1))
    counts = {"collected": collected, "passed": 0, "failed": 0, "errors": 0, "skipped": 0, "xfailed": 0}
    summary_lines = [ln for ln in output.splitlines() if ln.startswith("=") and ("passed" in ln or "failed" in ln or "error" in ln)]
    if summary_lines:
        last = summary_lines[-1]
        for key in ("passed", "failed", "error", "errors", "skipped", "xfailed"):
            m = re.search(rf"(\d+)\s+{key}", last)
            if m:
                counts["errors" if key == "error" else key] = int(m.group(1))
    return counts


def _verify_lineage_and_refs() -> dict:
    heads_raw = _git("ls-remote", "--heads", "origin").splitlines()
    candidate_refs = {
        parts[1]: parts[0]
        for line in heads_raw
        for parts in [line.split()]
        if "candidate/" in parts[1] or "remediation" in parts[1]
    }
    remote_main = _git("ls-remote", "origin", "refs/heads/main").split()[0]
    assert candidate_refs.get("refs/heads/candidate/reliability-2026-12-05") == FROZEN_SHA
    assert remote_main == MAIN_SHA

    proposal_parents = _git("rev-list", "--parents", "-n", "1", PROPOSAL_SHA).split()[1:]
    is_descendant = subprocess.call(
        ["git", "merge-base", "--is-ancestor", FROZEN_SHA, PROPOSAL_SHA], cwd=REPO_ROOT
    ) == 0
    changed_files = _git("diff", "--name-only", FROZEN_SHA, PROPOSAL_SHA).splitlines()

    return {
        "is_shallow_repository": _git("rev-parse", "--is-shallow-repository") == "true",
        "remote_main_sha": remote_main,
        "remote_candidate_refs": candidate_refs,
        "canonical_round6_remediation_ref_published": any(
            ref != "refs/heads/candidate/reliability-2026-12-05" for ref in candidate_refs
        ),
        "frozen_baseline": {
            "sha": FROZEN_SHA,
            "tree": _git("rev-parse", f"{FROZEN_SHA}^{{tree}}"),
            "arion_subtree": _git("rev-parse", f"{FROZEN_SHA}:arion"),
            "tests_subtree": _git("rev-parse", f"{FROZEN_SHA}:tests"),
            "arion_resource_files": len(
                [x for x in _git("ls-tree", "-r", "--name-only", FROZEN_SHA, "--", "arion/resource").splitlines() if x]
            ),
        },
        "agent6_scoped_proposal": {
            "sha": PROPOSAL_SHA,
            "parents": proposal_parents,
            "is_direct_descendant_of_frozen_5c505a4": is_descendant and proposal_parents == [FROZEN_SHA],
            "merge_base_with_5c505a4": _git("merge-base", FROZEN_SHA, PROPOSAL_SHA),
            "merge_base_with_main": _git("merge-base", MAIN_SHA, PROPOSAL_SHA),
            "ahead_behind_vs_5c505a4": _git("rev-list", "--left-right", "--count", f"{FROZEN_SHA}...{PROPOSAL_SHA}"),
            "tree": _git("rev-parse", f"{PROPOSAL_SHA}^{{tree}}"),
            "arion_subtree": _git("rev-parse", f"{PROPOSAL_SHA}:arion"),
            "tests_subtree": _git("rev-parse", f"{PROPOSAL_SHA}:tests"),
            "changed_files_from_5c505a4": changed_files,
            "arion_resource_files": len(
                [x for x in _git("ls-tree", "-r", "--name-only", PROPOSAL_SHA, "--", "arion/resource").splitlines() if x]
            ),
            "approval_status": "PROPOSAL ONLY — NOT Agent-1-approved Round 6 canonical remediation ref",
        },
    }


def _run_pytest_on_sha(source_sha: str, label: str, setup_fn, rel_target: str, out_log: str) -> dict:
    tmp = Path(tempfile.mkdtemp(prefix=f"arion-r6-{label}-"))
    try:
        _extract(source_sha, tmp)
        setup_fn(tmp)
        proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                rel_target,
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
        combined = proc.stdout + proc.stderr
        (EVIDENCE_DIR / out_log).write_text(combined, encoding="utf-8")
        return {
            "source_sha": source_sha,
            "target": rel_target,
            "exit_code": proc.returncode,
            "counts": _parse_counts(combined),
            "log_file": out_log,
        }
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _verify_resource_governor_compatibility_on_proposal() -> dict:
    tmp = Path(tempfile.mkdtemp(prefix="arion-r6-resource-compat-"))
    try:
        _extract(PROPOSAL_SHA, tmp)
        assert not (tmp / "arion" / "resource").exists()
        _extract(AGENT11_RESOURCE_SHA, tmp, ("arion/resource", *AGENT11_RESOURCE_TESTS))
        proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                *AGENT11_RESOURCE_TESTS,
                "-p",
                "no:cacheprovider",
                "-o",
                "addopts=",
                "-q",
            ],
            cwd=tmp,
            env=_clean_env(tmp),
            capture_output=True,
            text=True,
            timeout=90,
        )
        out = proc.stdout + proc.stderr
        return {
            "base_sha": PROPOSAL_SHA,
            "overlaid_resource_sha": AGENT11_RESOURCE_SHA,
            "exit_code": proc.returncode,
            "summary": [ln.strip() for ln in out.splitlines() if ln.strip()][-1],
        }
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _verify_exact_three_non_shared_test_updates() -> dict:
    """Empirically verify in /tmp that applying AC-R5-11-1..4 + fixing `:888`/`:5747`
    plus updating ONLY the exact three non-shared test files (`test_irreversible_mutation_locking.py`,
    `test_round21_outcome_truth.py`, `test_semantics.py`) passes all impacted suites AND
    protected shared gates with 0 edits to any shared gate."""
    tmp = Path(tempfile.mkdtemp(prefix="arion-r6-3files-"))
    try:
        _extract(PROPOSAL_SHA, tmp)

        # 1. Production tightening in /tmp only (never in repo):
        reg_py = tmp / "arion" / "capabilities" / "registry.py"
        rtxt = reg_py.read_text(encoding="utf-8")
        rtxt = rtxt.replace(
            "    reversible: bool = True",
            "    reversible: Any = UNDECLARED",
        ).replace(
            "    retry_safe_declared: bool = field(init=False, default=False, compare=False, repr=False)",
            "    retry_safe_declared: bool = field(init=False, default=False, compare=False, repr=False)\n    reversible_declared: bool = field(init=False, default=False, compare=False, repr=False)",
        ).replace(
            '        self.retry_safe_declared = self.retry_safe is not UNDECLARED\n        if self.side_effects is UNDECLARED:\n            self.side_effects = "read_only"\n        if self.idempotent is UNDECLARED:\n            self.idempotent = True\n        if self.retry_safe is UNDECLARED:\n            self.retry_safe = True',
            '        self.retry_safe_declared = self.retry_safe is not UNDECLARED\n        self.reversible_declared = self.reversible is not UNDECLARED\n        if self.side_effects is UNDECLARED:\n            self.side_effects = "read_only"\n        if self.idempotent is UNDECLARED:\n            self.idempotent = False\n        if self.retry_safe is UNDECLARED:\n            self.retry_safe = False\n        if self.reversible is UNDECLARED:\n            self.reversible = False',
        ).replace(
            '            "retry_safe_declared": self.retry_safe_declared,',
            '            "retry_safe_declared": self.retry_safe_declared,\n            "reversible_declared": self.reversible_declared,\n            "replay_declared": self.replay_declared,',
        ).replace(
            '    if not isinstance(spec.retry_safe, bool):\n        raise ActionDeclarationError(\n            f"{where} declares retry_safe={spec.retry_safe!r}; a non-bool is "\n            f"read as truthy by every gate that tests it, so a partial effect "\n            f"could be retried (ADR-062 D2)."\n        )',
            '''    if not isinstance(spec.retry_safe, bool):
        raise ActionDeclarationError(
            f"{where} declares retry_safe={spec.retry_safe!r}; a non-bool is "
            f"read as truthy by every gate that tests it, so a partial effect "
            f"could be retried (ADR-062 D2)."
        )
    if spec.retry_safe_declared and spec.retry_safe and spec.idempotent_declared and not spec.idempotent:
        raise ActionDeclarationError(f"{where} declares retry_safe=True with explicit idempotent=False")
    if spec.side_effects == "irreversible" and spec.reversible_declared and spec.reversible:
        raise ActionDeclarationError(f"{where} declares side_effects='irreversible' with reversible=True")
    if spec.side_effects_declared and spec.side_effects in ("none", "read_only") and spec.reversible_declared and not spec.reversible:
        raise ActionDeclarationError(f"{where} declares effect-free side_effects={spec.side_effects!r} with reversible=False")''',
        )
        reg_py.write_text(rtxt, encoding="utf-8")

        eng_py = tmp / "arion" / "orchestration" / "engine.py"
        etxt = eng_py.read_text(encoding="utf-8")
        etxt = etxt.replace(
            '            if getattr(spec, "retry_safe", False):\n                continue  # replay after a crash is the declared contract',
            '            if is_declared_retry_safe(spec):\n                continue  # replay after a crash is the declared contract',
        ).replace(
            '                        if not getattr(spec, "retry_safe", False):',
            '                        if not is_declared_retry_safe(spec):',
        )
        eng_py.write_text(etxt, encoding="utf-8")

        # 2. Apply ONLY the exact 3 non-shared test compatibility updates in /tmp:
        f1 = tmp / "tests" / "test_irreversible_mutation_locking.py"
        f1.write_text(
            f1.read_text(encoding="utf-8").replace(
                "        reversible=False,\n        idempotent=False,\n        retry_safe=retry_safe,",
                "        reversible=(side_effects in ('none', 'read_only')),\n        idempotent=retry_safe,\n        retry_safe=retry_safe,",
            ),
            encoding="utf-8",
        )
        f2 = tmp / "tests" / "test_round21_outcome_truth.py"
        f2.write_text(
            f2.read_text(encoding="utf-8").replace(
                '        side_effects="read_only", param_schema={}, default_verification={"policy": "non_empty"},',
                '        side_effects="read_only", idempotent=True, retry_safe=True, param_schema={}, default_verification={"policy": "non_empty"},',
            ),
            encoding="utf-8",
        )
        f3 = tmp / "tests" / "test_semantics.py"
        f3.write_text(
            f3.read_text(encoding="utf-8").replace(
                '                       risk="low", side_effects="read_only", retry_safe=retry_safe)',
                '                       risk="low", side_effects="read_only", reversible=True, idempotent=retry_safe, retry_safe=retry_safe)',
            ),
            encoding="utf-8",
        )

        # Verify against all 3 updated files + protected shared gates (untouched!):
        suites = [
            "tests/test_irreversible_mutation_locking.py",
            "tests/test_round21_outcome_truth.py",
            "tests/test_semantics.py",
            "tests/test_capabilities.py",
            "tests/test_round3_coordination_gates.py",
            "tests/test_round3_release_gates.py",
            "tests/test_mutation_crash_integrity.py",
            "tests/test_mutation_recovery_invariant.py",
            "tests/test_verification_engine_authority.py",
        ]
        proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                *suites,
                "-p",
                "no:cacheprovider",
                "-o",
                "addopts=",
                "-q",
            ],
            cwd=tmp,
            env=_clean_env(tmp),
            capture_output=True,
            text=True,
            timeout=180,
        )
        out = proc.stdout + proc.stderr
        return {
            "non_shared_test_files_updated": [
                "tests/test_irreversible_mutation_locking.py",
                "tests/test_round21_outcome_truth.py",
                "tests/test_semantics.py",
            ],
            "shared_gate_files_edited": [],
            "suites_verified": suites,
            "exit_code": proc.returncode,
            "summary": [ln.strip() for ln in out.splitlines() if ln.strip()][-1],
        }
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main() -> int:
    lineage = _verify_lineage_and_refs()

    # Setup helpers for each suite
    def _setup_a6_gates(tmp: Path) -> None:
        if not (tmp / "tests/test_round5_retry_declaration_gates.py").exists():
            _extract(PROPOSAL_SHA, tmp, ("tests/test_round5_retry_declaration_gates.py",))

    def _setup_fresh11(tmp: Path) -> None:
        _extract(FRESH11_18_SHA, tmp, ("tests/independent/fresh-agent-11",))

    def _setup_a11_r5(tmp: Path) -> None:
        dest = tmp / "tests/independent/agent-11"
        dest.mkdir(parents=True, exist_ok=True)
        shutil.copy2(R5_SUITE, dest / R5_SUITE.name)

    def _setup_a11_r6(tmp: Path) -> None:
        dest = tmp / "tests/independent/agent-11"
        dest.mkdir(parents=True, exist_ok=True)
        shutil.copy2(R6_SUITE, dest / R6_SUITE.name)

    runs_5c505a4 = {
        "agent6_17_gates_on_5c505a4": _run_pytest_on_sha(
            FROZEN_SHA, "a6-5c5", _setup_a6_gates,
            "tests/test_round5_retry_declaration_gates.py",
            "pytest-5c505a4-agent6-17gates.txt",
        ),
        "fresh11_18_cases_on_5c505a4": _run_pytest_on_sha(
            FROZEN_SHA, "f11-5c5", _setup_fresh11,
            "tests/independent/fresh-agent-11",
            "pytest-5c505a4-fresh11-18cases.txt",
        ),
        "agent11_r5_10_cases_on_5c505a4": _run_pytest_on_sha(
            FROZEN_SHA, "a11r5-5c5", _setup_a11_r5,
            f"tests/independent/agent-11/{R5_SUITE.name}",
            "pytest-5c505a4-agent11-r5-10cases.txt",
        ),
        "agent11_r6_10_cases_on_5c505a4": _run_pytest_on_sha(
            FROZEN_SHA, "a11r6-5c5", _setup_a11_r6,
            f"tests/independent/agent-11/{R6_SUITE.name}",
            "pytest-5c505a4-agent11-r6-10cases.txt",
        ),
    }

    runs_958511d = {
        "agent6_17_gates_on_958511d": _run_pytest_on_sha(
            PROPOSAL_SHA, "a6-958", _setup_a6_gates,
            "tests/test_round5_retry_declaration_gates.py",
            "pytest-958511d-agent6-17gates.txt",
        ),
        "fresh11_18_cases_on_958511d": _run_pytest_on_sha(
            PROPOSAL_SHA, "f11-958", _setup_fresh11,
            "tests/independent/fresh-agent-11",
            "pytest-958511d-fresh11-18cases.txt",
        ),
        "agent11_r5_10_cases_on_958511d": _run_pytest_on_sha(
            PROPOSAL_SHA, "a11r5-958", _setup_a11_r5,
            f"tests/independent/agent-11/{R5_SUITE.name}",
            "pytest-958511d-agent11-r5-10cases.txt",
        ),
        "agent11_r6_10_cases_on_958511d": _run_pytest_on_sha(
            PROPOSAL_SHA, "a11r6-958", _setup_a11_r6,
            f"tests/independent/agent-11/{R6_SUITE.name}",
            "pytest-958511d-agent11-r6-10cases.txt",
        ),
    }

    resource_compat = _verify_resource_governor_compatibility_on_proposal()
    three_file_compat = _verify_exact_three_non_shared_test_updates()

    summary = {
        "round": "Round 6 / Issue #79 (December 7 Work Orders)",
        "canonical_round6_remediation_verdict": "NOT RUN — awaiting Agent 1 verified remediation descendant SHA",
        "proposal_958511d_verdict": "FAIL (partial fix: closes _execute_attempts in-step mutating retry, leaves R6-A11-01..04 & R6-A11-05 cross-replan replay open)",
        "lineage_and_refs": lineage,
        "frozen_5c505a4_results": runs_5c505a4,
        "proposal_958511d_results": runs_958511d,
        "resource_governor_isolation_check": resource_compat,
        "three_non_shared_test_compatibility_verification": three_file_compat,
    }
    (EVIDENCE_DIR / "round6-issue79-summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
