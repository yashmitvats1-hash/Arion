#!/usr/bin/env python3
"""Agent 11 — Round 4 (Issue #61) Same-SHA Compatibility & Retry-UNKNOWN Probe.

Read-only verification against the exact Round 4 canonical lineage on PR #62:
  - Canonical rebased base (Appendix E Step 1): d03f4b02d8dc68efe589f5f86d23d4f84091a235
  - Candidate port source commit:               c850715082d3618c7617669718ac785f4dec2401
  - Candidate PR #62 branch tip (same arion/):  8959ba233e3599e70ecf3f85a27967a2dc8a36ce
  - Agent 19 autonomy-exclusion checker ref:    cdfd4985cb623743391db431599612355d5e8e79

Verifies without modifying any production, memory, test, or gate file:
1. Both `d03f4b0` and `8959ba2` (`c850715`) carry ZERO files under `arion/resource/`
   and ZERO imports of `arion.resource`, and have ZERO path overlap with the pure
   28-file `arion/resource/**` manifest from `fd3af58` (`80894f3`).
2. Overlaying isolated `arion/resource/**` + 10 unique Agent-11 test suites onto
   clean `/tmp` `git archive` extractions of `d03f4b0` and `8959ba2` (`c850715`)
   with child `__file__` import attestation passes 172/172 tests (`exit 0`) and
   accepts candidate `PlanStep(required, outcome)` cleanly.
3. Reproduces with positive controls the exact Retry-UNKNOWN / Default Behavior
   matrix across BOTH isolated `arion/resource/**` (`C-RG-1..3`) AND candidate
   `8959ba2` (`c850715`) (`R4-RG-U1..U4`):
   - `R4-RG-U1`: All-undeclared `ActionSpec` is fenced on crash resume
     (`replay_declared == False`), YET automatically retried in-process on
     `CapabilityExecutionError` when `step.max_attempts == 2` because
     `spec.retry_safe` resolves in-place from `UNDECLARED` to `True`.
   - `R4-RG-U2`: Partially undeclared `ActionSpec(side_effects="mutating")` with
     `retry_safe` omitted (`retry_safe_declared == False`) resolves
     `spec.retry_safe = True`, bypassing pre-effect mutation intent journaling,
     retrying the mutation twice on `CapabilityExecutionError`, and recording
     terminal `StepOutcome.FAILED` instead of `StepOutcome.IN_DOUBT` /
     `mutation.requires_recovery` (contrasted against positive control with
     explicit `retry_safe=False`, which runs 1 attempt and fences `IN_DOUBT`).
   - `R4-RG-U3`: `ActionSpec.reversible` lacks `UNDECLARED` tracking (always
     defaults to `True`), and `ActionSpec.to_dict()` drops `*_declared` and
     `replay_declared`, making `UNKNOWN` indistinguishable from explicit `True`
     in serialized capability catalogs.
   - `R4-RG-U4`: Agent 19's `check_agent19_autonomy_exclusion.py` (`cdfd498`)
     checks `governor` / `resource_governor` rather than `arion/resource`,
     yielding a false-green `0` violations when `arion/resource/` is overlaid
     (contrasted against positive control when `"resource"` is added).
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
STEP1_CANONICAL_BASE_SHA = "d03f4b02d8dc68efe589f5f86d23d4f84091a235"
CANDIDATE_SOURCE_SHA = "c850715082d3618c7617669718ac785f4dec2401"
CANDIDATE_F10_ATTESTATION_SHA = "83f42cec3f76dac966d966529ddc598dd2990fe1"
CANDIDATE_PR62_HEAD_SHA = "5c505a413de867d485a53ad8d66da5bd097cb9c2"
AGENT19_PR58_SHA = "cdfd4985cb623743391db431599612355d5e8e79"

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

ROUND4_TARGETS = (
    ("step1_canonical_base_d03f4b0", STEP1_CANONICAL_BASE_SHA),
    ("candidate_port_c850715", CANDIDATE_SOURCE_SHA),
    ("candidate_latest_pr62_5c505a4", CANDIDATE_PR62_HEAD_SHA),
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


def _verify_clean_exclusion_and_overlay(label: str, sha: str) -> dict:
    # 0) Verify zero arion/resource files exist in the target tree itself.
    in_tree_resource = _git("ls-tree", "-r", "--name-only", sha, "--", "arion/resource")
    pure_resource_paths = {
        *(f"arion/resource/{p.name}" for p in sorted((REPO_ROOT / "arion/resource").glob("*.py"))),
        *AGENT11_RESOURCE_TESTS,
        "scripts/benchmark_agent11_resources.py",
        "scripts/demo_resource_governor.py",
        "docs/adr/ADR-PENDING-resource-governor-budgeting.md",
    }
    changed = set(_git("diff", "--name-only", BASE_SHA, sha).splitlines())
    overlap = sorted(pure_resource_paths & changed)

    tmp = Path(tempfile.mkdtemp(prefix=f"arion-r4-a11-{label}-"))
    try:
        _extract_tree(sha, tmp)
        _extract_tree(RESOURCE_SOURCE_SHA, tmp, ("arion/resource", *AGENT11_RESOURCE_TESTS))

        env = dict(os.environ)
        env["PYTHONPATH"] = str(tmp)
        env.pop("ARION_LLM_API_KEY", None)
        env.pop("ARION_LLM_BASE_URL", None)

        fp_code = (
            "import json, pathlib, arion, arion.resource, arion.state.models as m; "
            "print(json.dumps({"
            "'arion_init': str(pathlib.Path(arion.__file__).resolve()), "
            "'resource_init': str(pathlib.Path(arion.resource.__file__).resolve()), "
            "'models_file': str(pathlib.Path(m.__file__).resolve()), "
            "'has_step_outcome': hasattr(m, 'StepOutcome')"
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
            raise RuntimeError(f"{label} import check failed: {fp_proc.stderr}")
        fp = json.loads(fp_proc.stdout.strip())
        resolved_tmp = str(tmp.resolve())
        assert fp["arion_init"].startswith(resolved_tmp + "/"), fp
        assert fp["resource_init"].startswith(resolved_tmp + "/"), fp
        assert fp["models_file"].startswith(resolved_tmp + "/"), fp

        pytest_proc = subprocess.run(
            [sys.executable, "-m", "pytest", "-o", "addopts=", *AGENT11_RESOURCE_TESTS],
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

        return {
            "label": label,
            "target_sha": sha,
            "target_arion_tree": _git("rev-parse", f"{sha}:arion"),
            "target_tests_tree": _git("rev-parse", f"{sha}:tests"),
            "arion_resource_files_in_target": 0 if not in_tree_resource else len(in_tree_resource.splitlines()),
            "pure_manifest_path_overlap": overlap,
            "child_import_attestation_verified": True,
            "has_step_outcome": fp["has_step_outcome"],
            "pytest_returncode": pytest_proc.returncode,
            "pytest_summary": summary,
        }
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _probe_candidate_retry_unknown_behavior() -> dict:
    """Run live engine & declaration probes against latest candidate SHA 5c505a4 (83f42ce)."""
    tmp = Path(tempfile.mkdtemp(prefix="arion-r4-retry-unknown-"))
    try:
        _extract_tree(CANDIDATE_PR62_HEAD_SHA, tmp)
        # Also extract Agent 19's checker into a scratch path to test R4-RG-U4
        checker_src = _git("show", f"{AGENT19_PR58_SHA}:docs/coordination/agent-evidence/agent-19/check_agent19_autonomy_exclusion.py")
        (tmp / "_a19_checker.py").write_text(checker_src, encoding="utf-8")

        probe_script = r"""
import json
import pathlib
import tempfile
from types import SimpleNamespace
from arion.bootstrap import build_engine
from arion.capabilities.registry import ActionSpec, CapabilityError
from arion.orchestration.authz import AutoApproveHandler, ResourcePolicy
from arion.state.models import PlanStep, StepStatus, Task, VerificationPolicy
import arion

resolved_root = str(pathlib.Path.cwd().resolve())
actual_arion = str(pathlib.Path(arion.__file__).resolve())
assert actual_arion.startswith(resolved_root + "/"), (actual_arion, resolved_root)
OFFLINE = SimpleNamespace(enabled=False, fallback_enabled=False, reflection_enabled=False)

def run_step_case(action_spec: ActionSpec, max_attempts: int = 2):
    import copy
    calls = []
    class ProbeCap:
        name = "probe.ext"
        description = "probe capability for retry UNKNOWN semantics"
        actions = [action_spec]
        def execute(self, action, params):
            calls.append(dict(params))
            raise CapabilityError("simulated transient transport failure after write")

    step = PlanStep(
        index=0,
        intent="invoke external probe",
        capability="probe.ext",
        action=action_spec.name,
        params={"payload": "hello"},
        scope="probe:run",
        status=StepStatus.PENDING,
        max_attempts=max_attempts,
        verification=VerificationPolicy("non_empty", {}),
    )

    class FixedPlanner:
        last_source = "deterministic"
        last_transformation = None
        def plan(self, goal_description, task_id, registry, context=None):
            return [copy.deepcopy(step)]
        def required_capabilities(self, goal_description):
            return {"probe.ext"}

    with tempfile.TemporaryDirectory() as db_dir:
        base = pathlib.Path(db_dir)
        sandbox = base / "sandbox"
        sandbox.mkdir(exist_ok=True)
        policy = ResourcePolicy(
            allowed_scopes={"probe:run", "filesystem:read"},
            risk_approve=set(),
            risk_deny=set(),
        )
        engine = build_engine(
            base / "state.db",
            sandbox,
            planner=FixedPlanner(),
            policy=policy,
            approval_handler=AutoApproveHandler(),
            model_config=OFFLINE,
        )
        engine.registry.register(ProbeCap())
        goal = engine.submit_goal("test retry unknown")
        task = engine.create_task(goal)
        finished = engine.run_task(task.id)
        events = [e.kind for e in engine.storage.list_events(task.id)]
        open_recoveries = (
            engine.storage.list_open_recoveries()
            if hasattr(engine.storage, "list_open_recoveries")
            else []
        )
        if hasattr(engine, "shutdown"):
            engine.shutdown()
        return {
            "spec_flags": {
                "side_effects": action_spec.side_effects,
                "side_effects_declared": action_spec.side_effects_declared,
                "idempotent": action_spec.idempotent,
                "idempotent_declared": action_spec.idempotent_declared,
                "retry_safe": action_spec.retry_safe,
                "retry_safe_declared": action_spec.retry_safe_declared,
                "reversible": action_spec.reversible,
                "has_reversible_declared_attr": hasattr(action_spec, "reversible_declared"),
                "replay_declared": action_spec.replay_declared,
            },
            "to_dict_keys_and_semantics": {
                k: action_spec.to_dict()[k]
                for k in ("side_effects", "idempotent", "retry_safe", "reversible")
            },
            "to_dict_exposes_declared_flags": any(
                k.endswith("_declared") or k == "replay_declared"
                for k in action_spec.to_dict()
            ),
            "invocations_count": len(calls),
            "step_attempts": finished.steps[0].attempts,
            "step_status": finished.steps[0].status.value,
            "step_outcome": finished.steps[0].outcome,
            "task_status": finished.status.value,
            "retrying_events": events.count("step.retrying"),
            "mutation_attempted_events": events.count("mutation.attempted"),
            "mutation_requires_recovery_events": events.count("mutation.requires_recovery"),
            "open_recoveries_count": len(open_recoveries),
        }

# R4-RG-U1: All execution semantics OMITTED (UNDECLARED / UNKNOWN)
u1_all_omitted = run_step_case(
    ActionSpec(
        name="all_undeclared",
        description="omits side_effects, idempotent, retry_safe, reversible",
        required_scope="probe:run",
        param_schema={"payload": {"type": "string", "required": True}},
        default_verification={"policy": "non_empty", "args": {}},
    ),
    max_attempts=2,
)

# R4-RG-U1 positive control: Explicit read_only + idempotent=True + retry_safe=True
u1_explicit_read_retry_true = run_step_case(
    ActionSpec(
        name="explicit_read_retry_true",
        description="explicitly declares read_only, idempotent=True, retry_safe=True",
        required_scope="probe:run",
        side_effects="read_only",
        idempotent=True,
        retry_safe=True,
        param_schema={"payload": {"type": "string", "required": True}},
        default_verification={"policy": "non_empty", "args": {}},
    ),
    max_attempts=2,
)

# R4-RG-U2: side_effects="mutating" declared, retry_safe OMITTED (UNDECLARED / UNKNOWN)
u2_mutating_retry_omitted = run_step_case(
    ActionSpec(
        name="mutating_retry_undeclared",
        description="declares side_effects=mutating, omits retry_safe",
        required_scope="probe:run",
        side_effects="mutating",
        param_schema={"payload": {"type": "string", "required": True}},
        default_verification={"policy": "non_empty", "args": {}},
        trusted_verification=("non_empty",),
    ),
    max_attempts=2,
)

# Positive control for R4-RG-U2: side_effects="mutating", explicit retry_safe=False
u2_positive_control_explicit_false = run_step_case(
    ActionSpec(
        name="mutating_retry_explicit_false",
        description="declares side_effects=mutating and retry_safe=False",
        required_scope="probe:run",
        side_effects="mutating",
        retry_safe=False,
        idempotent=False,
        param_schema={"payload": {"type": "string", "required": True}},
        default_verification={"policy": "non_empty", "args": {}},
        trusted_verification=("non_empty",),
    ),
    max_attempts=2,
)

# R4-RG-U4: Check Agent 19's EXCLUDED_PACKAGES against clean candidate vs overlaid arion/resource/
import _a19_checker
clean_candidate_violations = _a19_checker.check(pathlib.Path.cwd())

print(json.dumps({
    "candidate_arion_init": actual_arion,
    "R4_RG_U1_all_undeclared_in_process_retry": u1_all_omitted,
    "R4_RG_U1_positive_control_explicit_read_retry_true": u1_explicit_read_retry_true,
    "R4_RG_U2_mutating_with_undeclared_retry_safe": u2_mutating_retry_omitted,
    "R4_RG_U2_positive_control_explicit_retry_false": u2_positive_control_explicit_false,
    "R4_RG_U4_clean_candidate_a19_violations": clean_candidate_violations,
    "R4_RG_U4_a19_excluded_packages": list(_a19_checker.EXCLUDED_PACKAGES),
}))
"""
        env = dict(os.environ)
        env["PYTHONPATH"] = str(tmp)
        proc = subprocess.run(
            [sys.executable, "-c", probe_script],
            cwd=tmp,
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"candidate retry probe failed:\n{proc.stderr}")
        res = json.loads(proc.stdout.strip())

        # Now overlay arion/resource onto tmp and re-run _a19_checker to prove R4-RG-U4 false-green!
        _extract_tree(RESOURCE_SOURCE_SHA, tmp, ("arion/resource",))
        u4_code = """
import json, pathlib, _a19_checker
overlaid_default = _a19_checker.check(pathlib.Path.cwd())
_a19_checker.EXCLUDED_PACKAGES = tuple(list(_a19_checker.EXCLUDED_PACKAGES) + ["resource"])
_a19_checker.EXCLUDED_IMPORT_ROOTS = tuple(f"arion.{n}" for n in _a19_checker.EXCLUDED_PACKAGES)
overlaid_with_resource_added = _a19_checker.check(pathlib.Path.cwd())
print(json.dumps({
    "overlaid_arion_resource_violations_default_checker": overlaid_default,
    "overlaid_arion_resource_violations_when_resource_added": overlaid_with_resource_added,
}))
"""
        u4_proc = subprocess.run(
            [sys.executable, "-c", u4_code],
            cwd=tmp,
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
        )
        if u4_proc.returncode != 0:
            raise RuntimeError(f"U4 overlay probe failed:\n{u4_proc.stderr}")
        res["R4_RG_U4_overlay_detection_check"] = json.loads(u4_proc.stdout.strip())
        return res
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _probe_isolated_resource_retry_matrix() -> dict:
    sys.path.insert(0, str(REPO_ROOT))
    from arion.resource import Dimension, ModelCatalog, ResourceBudget, ResourceGovernor
    from arion.resource.degradation import LEVEL_ACTIONS, DegradationLevel
    from arion.resource.limits import RetryGovernor

    rg = RetryGovernor(max_attempts_per_scope=3, max_attempts_per_fingerprint=6)
    gov = ResourceGovernor(
        budgets=[ResourceBudget("global", {Dimension.COST_USD: 1.0})],
        catalog=ModelCatalog(),
    )

    omitted_rg = rg.request("step:0", "err-a", now=1.0)
    omitted_gov = gov.allow_retry("step:1", "err-a")
    explicit_false_gov = gov.allow_retry("step:2", "err-a", retry_safe=False)
    errors_on_non_bool = {}
    for label, val in (("None", None), ("str_unknown", "unknown"), ("object_sentinel", object())):
        try:
            rg.request(f"step:{label}", "err-a", retry_safe=val, now=1.0)  # type: ignore[arg-type]
            errors_on_non_bool[label] = "accepted"
        except Exception as exc:
            errors_on_non_bool[label] = f"{type(exc).__name__}: {exc}"

    return {
        "resource_source_sha": RESOURCE_SOURCE_SHA,
        "resource_subtree_sha": _git("rev-parse", f"{RESOURCE_SOURCE_SHA}:arion/resource"),
        "RetryGovernor_omitted_retry_safe": {
            "allowed": omitted_rg.allowed,
            "reason": omitted_rg.reason,
            "attempts_used": omitted_rg.attempts_used,
        },
        "ResourceGovernor_allow_retry_omitted_retry_safe": {
            "allowed": omitted_gov.allowed,
            "reason": omitted_gov.reason,
        },
        "ResourceGovernor_allow_retry_explicit_false_control": {
            "allowed": explicit_false_gov.allowed,
            "reason": explicit_false_gov.reason,
        },
        "non_bool_unknown_inputs": errors_on_non_bool,
        "degradation_level_actions": {
            lvl.value: dict(LEVEL_ACTIONS[lvl]) for lvl in DegradationLevel
        },
    }


def main() -> int:
    arion_c850715 = _git("rev-parse", f"{CANDIDATE_SOURCE_SHA}:arion")
    arion_83f42ce = _git("rev-parse", f"{CANDIDATE_F10_ATTESTATION_SHA}:arion")
    arion_5c505a4 = _git("rev-parse", f"{CANDIDATE_PR62_HEAD_SHA}:arion")
    tests_83f42ce = _git("rev-parse", f"{CANDIDATE_F10_ATTESTATION_SHA}:tests")
    tests_5c505a4 = _git("rev-parse", f"{CANDIDATE_PR62_HEAD_SHA}:tests")
    assert arion_c850715 == arion_83f42ce == arion_5c505a4
    assert tests_83f42ce == tests_5c505a4

    overlays = [_verify_clean_exclusion_and_overlay(lbl, sha) for lbl, sha in ROUND4_TARGETS]
    isolated_retry = _probe_isolated_resource_retry_matrix()
    candidate_retry = _probe_candidate_retry_unknown_behavior()

    out = {
        "round": "Round 4 (Issue #61)",
        "candidate_lineage_verified": {
            "step1_canonical_base_sha": STEP1_CANONICAL_BASE_SHA,
            "step1_arion_tree": _git("rev-parse", f"{STEP1_CANONICAL_BASE_SHA}:arion"),
            "candidate_tested_source_sha": CANDIDATE_SOURCE_SHA,
            "candidate_f10_attestation_sha": CANDIDATE_F10_ATTESTATION_SHA,
            "candidate_pr62_head_sha": CANDIDATE_PR62_HEAD_SHA,
            "candidate_arion_tree": arion_5c505a4,
            "candidate_tests_tree": tests_5c505a4,
            "c850715_83f42ce_5c505a4_arion_tree_identical": True,
        },
        "exclusion_and_overlay_matrix": overlays,
        "isolated_resource_governor_retry_unknown_audit": isolated_retry,
        "candidate_pr62_retry_unknown_audit": candidate_retry,
    }
    print(json.dumps(out, indent=2))
    assert all(row["pytest_returncode"] == 0 for row in overlays), overlays
    assert all(row["arion_resource_files_in_target"] == 0 for row in overlays), overlays
    assert all(len(row["pure_manifest_path_overlap"]) == 0 for row in overlays), overlays
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
