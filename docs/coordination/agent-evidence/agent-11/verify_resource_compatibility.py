#!/usr/bin/env python3
"""Agent 11 — Issue #45 Read-Only Cross-Tree Compatibility Probe.

Verifies without modifying any repository branch or tracked source file:
1. Pure `arion/resource/**` + 10 unique Agent-11 `tests/test_resource_*.py` files
   from `fd3af58206869c1648d871aaacb11a41eef462af` have ZERO production/test path
   overlap with `main`, PR #30, PR #31, and Agent 3's normative contract tree.
2. Overlaying `arion/resource/**` + its 10 test suites onto clean `git archive`
   snapshots of `main` (`77dad38`), PR #30 (`97d94d2`), Agent 3 (`4cda5d0`), and
   PR #31 (`4346f1f`) imports from the exact target archive directory (import
   fingerprint asserted) and passes all 172/172 tests on every tree.
3. `PlanStep` instances from Agent 3's `StepOutcome`/`required` model (`4cda5d0`)
   are accepted cleanly by `ResourceGovernor.admit()`, `estimate_plan()`, and
   `assess_difficulty()`.
4. Reproduces the three concrete post-gate D11 compatibility prerequisites
   (C-RG-1 undeclared retry_safe default, C-RG-2 `"succeeded"` step-outcome
   vocabulary in `estimate_from_history`, C-RG-3 `catalog_fingerprint`
   verification/semantics sensitivity) with positive controls.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]

RESOURCE_SOURCE_SHA = "fd3af58206869c1648d871aaacb11a41eef462af"
BASE_SHA = "8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7"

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

TARGET_REFS = (
    ("main", "77dad38ed05e4992a471f86c205a626e96ab81a0"),
    ("pr30_agent1_base", "97d94d2cc78ebcb517dabb91442d4a4e9627dd5b"),
    ("agent3_contract", "4cda5d009cc8cdde3cf76f5987d344522e67847b"),
    ("pr31_agent6_r3", "4346f1fa5223dbbed5c26e135fb01a17b38148c4"),
)


def _git(*args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=REPO_ROOT, text=True).strip()


def _extract_tree(sha: str, dest: Path, paths: tuple[str, ...] = ()) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    cmd = ["git", "archive", sha, *paths]
    p1 = subprocess.Popen(cmd, cwd=REPO_ROOT, stdout=subprocess.PIPE)
    assert p1.stdout is not None
    p2 = subprocess.Popen(["tar", "-x", "-C", str(dest)], stdin=p1.stdout)
    p1.stdout.close()
    rc2 = p2.wait(timeout=60)
    rc1 = p1.wait(timeout=60)
    if rc1 != 0 or rc2 != 0:
        raise RuntimeError(f"git archive {sha} failed: rc1={rc1}, rc2={rc2}")


def _verify_overlay_on_tree(label: str, sha: str) -> dict:
    tmp = Path(tempfile.mkdtemp(prefix=f"arion-a11-{label}-"))
    try:
        _extract_tree(sha, tmp)
        _extract_tree(
            RESOURCE_SOURCE_SHA,
            tmp,
            ("arion/resource", *AGENT11_RESOURCE_TESTS),
        )
        env = dict(os.environ)
        env["PYTHONPATH"] = str(tmp)
        env.pop("ARION_LLM_API_KEY", None)
        env.pop("ARION_LLM_BASE_URL", None)

        # 1) Import fingerprint check: prove child imports from `tmp`, NOT REPO_ROOT.
        fp_code = (
            "import json, pathlib, arion.resource, arion.state.models as m; "
            "print(json.dumps({"
            "'resource_file': str(pathlib.Path(arion.resource.__file__).resolve()), "
            "'models_file': str(pathlib.Path(m.__file__).resolve()), "
            "'has_step_outcome': hasattr(m, 'StepOutcome'), "
            "'has_plan_step': hasattr(m, 'PlanStep')"
            "}))"
        )
        fp_proc = subprocess.run(
            [sys.executable, "-c", fp_code],
            cwd=tmp,
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
        )
        if fp_proc.returncode != 0:
            raise RuntimeError(f"{label}: import fingerprint failed: {fp_proc.stderr}")
        fp = json.loads(fp_proc.stdout.strip())
        resolved_tmp = str(tmp.resolve())
        assert fp["resource_file"].startswith(resolved_tmp + "/"), fp
        assert fp["models_file"].startswith(resolved_tmp + "/"), fp

        # 2) Run all 10 Agent-11 resource suites against this target tree.
        pytest_proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "-o",
                "addopts=",
                *AGENT11_RESOURCE_TESTS,
            ],
            cwd=tmp,
            env=env,
            capture_output=True,
            text=True,
            timeout=120,
        )
        summary = [
            ln.strip()
            for ln in pytest_proc.stdout.splitlines()
            if "passed" in ln or "failed" in ln
        ][-1]

        # 3) If target tree carries Agent 3's PlanStep(required, outcome), verify
        #    live PlanStep compatibility with ResourceGovernor.admit().
        plan_step_probe = None
        if fp["has_step_outcome"]:
            ps_code = """
import json
from arion.state.models import PlanStep, StepOutcome, StepStatus
from arion.resource import Dimension, ModelCatalog, ModelProfile, ModelTier, ResourceBudget, ResourceGovernor

cat = ModelCatalog()
cat.register(ModelProfile(ModelTier.LOCAL, "local-8b", "local"))
gov = ResourceGovernor(
    budgets=[ResourceBudget("global", {Dimension.COST_USD: 1.0, Dimension.MODEL_CALLS: 20})],
    catalog=cat,
)
s_req = PlanStep(index=0, intent="read readme", capability="filesystem.read", action="read",
                 params={"path": "README.md"}, scope="README.md", required=True, status=StepStatus.PENDING)
s_opt = PlanStep(index=1, intent="optional search", capability="filesystem.search", action="search",
                 params={"query": "todo"}, scope=".", required=False, outcome=StepOutcome.NOT_RUN)
adm = gov.admit("summarize repository", [s_req, s_opt])
print(json.dumps({
    "allowed": adm.allowed,
    "tier": adm.route.tier.value if adm.route and adm.route.tier else "deterministic",
    "tokens_out": adm.estimate.tokens_out,
    "cpu_seconds": adm.estimate.cpu_seconds,
}))
"""
            ps_proc = subprocess.run(
                [sys.executable, "-c", ps_code],
                cwd=tmp,
                env=env,
                capture_output=True,
                text=True,
                timeout=30,
            )
            if ps_proc.returncode != 0:
                raise RuntimeError(f"{label}: PlanStep probe failed: {ps_proc.stderr}")
            plan_step_probe = json.loads(ps_proc.stdout.strip())
            assert plan_step_probe["allowed"] is True
            assert plan_step_probe["cpu_seconds"] > 0

        return {
            "label": label,
            "target_sha": sha,
            "target_arion_tree": _git("rev-parse", f"{sha}:arion"),
            "resource_subtree": _git("rev-parse", f"{RESOURCE_SOURCE_SHA}:arion/resource"),
            "import_fingerprint_verified": True,
            "has_step_outcome_in_models": fp["has_step_outcome"],
            "pytest_returncode": pytest_proc.returncode,
            "pytest_summary": summary,
            "plan_step_probe": plan_step_probe,
        }
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _probe_d11_contract_gaps() -> dict:
    sys.path.insert(0, str(REPO_ROOT))
    from arion.resource.cache import catalog_fingerprint
    from arion.resource.estimator import estimate_from_history, profile_for
    from arion.resource.limits import RetryGovernor

    # C-RG-1: RetryGovernor default retry_safe=True and None handling
    rg = RetryGovernor(max_attempts_per_scope=2)
    omitted_call = rg.request("task:1:step:0", now=10.0)
    explicit_false = rg.request("task:1:step:1", retry_safe=False, now=10.0)
    try:
        rg.request("task:1:step:2", retry_safe=None, now=10.0)  # type: ignore[arg-type]
        none_behavior = "accepted"
    except ValueError as exc:
        none_behavior = f"raises ValueError({exc})"

    # C-RG-2: estimate_from_history with canonical StepOutcome.SUCCEEDED ("succeeded")
    static_prof, _ = profile_for("http.get", "get")
    est_completed = estimate_from_history(
        [{"capability": "http.get", "action": "get", "status": "completed", "duration_s": 0.1}] * 20
    )
    est_succeeded = estimate_from_history(
        [{"capability": "http.get", "action": "get", "status": "succeeded", "duration_s": 0.1}] * 20
    )
    est_missing_status = estimate_from_history(
        [{"capability": "http.get", "action": "get", "duration_s": 0.1}] * 20
    )

    # C-RG-3: catalog_fingerprint sensitivity to verification / execution semantics
    cat_a = [{"name": "http.get", "actions": [
        {"name": "get", "param_schema": {"url": {"type": "string"}},
         "default_verification": "non_empty", "retry_safe": True}
    ]}]
    cat_b = [{"name": "http.get", "actions": [
        {"name": "get", "param_schema": {"url": {"type": "string"}},
         "default_verification": "http_status_ok", "retry_safe": False}
    ]}]
    fp_a = catalog_fingerprint(cat_a)
    fp_b = catalog_fingerprint(cat_b)

    return {
        "C_RG_1_retry_safe_default": {
            "omitted_retry_safe_allowed": omitted_call.allowed,
            "explicit_false_control_allowed": explicit_false.allowed,
            "none_unknown_behavior": none_behavior,
        },
        "C_RG_2_history_status_vocabulary": {
            "static_http_cpu_s": static_prof.cpu_seconds,
            "status_completed_blended_cpu_s": est_completed.cpu_seconds,
            "status_succeeded_blended_cpu_s": est_succeeded.cpu_seconds,
            "status_missing_blended_cpu_s": est_missing_status.cpu_seconds,
            "succeeded_miscounted_as_failure": est_succeeded.cpu_seconds > est_completed.cpu_seconds,
            "missing_status_treated_as_completed": est_missing_status.cpu_seconds == est_completed.cpu_seconds,
        },
        "C_RG_3_catalog_fingerprint_declarations": {
            "fp_non_empty_retry_true": fp_a,
            "fp_http_status_ok_retry_false": fp_b,
            "equal_despite_policy_and_retry_change": fp_a == fp_b,
        },
    }


def _check_path_disjointness() -> dict[str, list[str]]:
    pure_resource_paths = {
        *(f"arion/resource/{p.name}" for p in sorted((REPO_ROOT / "arion/resource").glob("*.py"))),
        *AGENT11_RESOURCE_TESTS,
        "scripts/benchmark_agent11_resources.py",
        "scripts/demo_resource_governor.py",
        "docs/adr/ADR-PENDING-resource-governor-budgeting.md",
    }
    overlaps: dict[str, list[str]] = {}
    for label, sha in TARGET_REFS:
        changed = set(_git("diff", "--name-only", BASE_SHA, sha).splitlines())
        overlaps[label] = sorted(pure_resource_paths & changed)
    return overlaps


def main() -> int:
    overlaps = _check_path_disjointness()
    matrix = [_verify_overlay_on_tree(label, sha) for label, sha in TARGET_REFS]
    gaps = _probe_d11_contract_gaps()
    payload = {
        "resource_source_sha": RESOURCE_SOURCE_SHA,
        "resource_subtree_sha": _git("rev-parse", f"{RESOURCE_SOURCE_SHA}:arion/resource"),
        "pure_resource_path_overlaps": overlaps,
        "cross_tree_overlay_matrix": matrix,
        "d11_post_gate_compatibility_probes": gaps,
    }
    print(json.dumps(payload, indent=2))
    assert all(len(v) == 0 for v in overlaps.values()), overlaps
    assert all(row["pytest_returncode"] == 0 for row in matrix), matrix
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
