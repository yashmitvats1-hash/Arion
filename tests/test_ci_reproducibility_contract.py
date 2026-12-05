"""CI-specific reproducibility, security-workflow, and gate-honesty tests (Agent 27, Round 3).

These tests verify the CI lane artifacts without altering production code:
  1. `requirements-dev.lock` pins every dependency with `==` and 64-char sha256 hashes.
  2. `scripts/ci_platform_guard.py` enforces Linux + Python 3.11 + `/proc/self/fd`
     + `O_NOFOLLOW`/`O_DIRECTORY`/`dir_fd` + symlinks + SQLite WAL + lockfile pins.
  3. `scripts/ci_check_junit_gates.py` separates `pytest.skip` from `pytest.xfail`
     (which JUnit XML collapses into `skipped`), blocks unexpected skips (such as
     the `test_escape_via_symlink_blocked` fixture collision), reports unresolved
     strict xfails explicitly, and fails with exit code 2 in `--fail-on-xfail`
     release-gate mode.
  4. `scripts/ci_run_focused_suites.py` fails closed when any `CORE_REQUIRED` suite
     is missing and resolves every core suite on this checkout.
  5. The CI workflow YAML (`.github/workflows/ci.yml`, or `docs/ci/ci.yml` when
     GitHub App `workflows` permission blocks pushing under `.github/workflows/`)
     satisfies least-privilege, fork-safety, SHA-pinning, hash-locked installs,
     no error-masking, and valid `bash -n` shell syntax.
  6. Active (non-colliding) symlink escape verification for `FilesystemReadCapability`,
     covering the gap while `tests/test_capabilities.py:51` skips via `FileExistsError`.
  7. Barrier-synchronized (zero wall-clock threshold) concurrent read overlap check.
"""
from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys
import threading

import pytest

from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.registry import CapabilityError, CapabilityRegistry
from arion.intelligence.router import DeterministicRouter
from arion.observability.events import EventLogger
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.orchestration.engine import ArionEngine
from arion.state.models import PlanStep, TaskStatus, VerificationPolicy
from arion.state.store import SQLiteStorage
from scripts import ci_check_junit_gates as junit_gates
from scripts import ci_platform_guard as platform_guard
from scripts import ci_run_focused_suites as focused_suites
from scripts import ci_verify_subprocess_gates as subprocess_gates

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
LOCKFILE = REPO_ROOT / "requirements-dev.lock"
SHA256_RE = re.compile(r"^--hash=sha256:([0-9a-f]{64})$")
PIN_LINE_RE = re.compile(r"^([A-Za-z0-9_.-]+)==([A-Za-z0-9_.+-]+)\s*\\?$")
USES_RE = re.compile(r"^\s*-?\s*uses:\s*([^\s#]+)")
PINNED_ACTION_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+@[0-9a-f]{40}$")


def _workflow_path() -> pathlib.Path:
    primary = REPO_ROOT / ".github" / "workflows" / "ci.yml"
    fallback = REPO_ROOT / "docs" / "ci" / "ci.yml"
    if primary.is_file():
        return primary
    if fallback.is_file():
        return fallback
    raise AssertionError("Neither .github/workflows/ci.yml nor docs/ci/ci.yml exists")


def _extract_run_blocks(yaml_text: str) -> list[str]:
    """Extract multiline `run: |` shell scripts from the workflow without PyYAML."""
    lines = yaml_text.splitlines()
    blocks: list[str] = []
    i = 0
    while i < len(lines):
        m = re.match(r"^(\s*)run:\s*\|\s*$", lines[i])
        if m:
            base_indent = len(m.group(1))
            i += 1
            block_lines: list[str] = []
            while i < len(lines):
                ln = lines[i]
                if ln.strip() == "":
                    block_lines.append("")
                    i += 1
                    continue
                indent = len(ln) - len(ln.lstrip(" "))
                if indent <= base_indent:
                    break
                block_lines.append(ln[base_indent + 2 :] if indent >= base_indent + 2 else ln.lstrip(" "))
                i += 1
            blocks.append("\n".join(block_lines).strip() + "\n")
        else:
            i += 1
    return blocks


# --------------------------------------------------------------------------- #
# 1. Hash-locked requirements-dev.lock
# --------------------------------------------------------------------------- #


def test_lockfile_pins_all_required_packages_with_sha256():
    assert LOCKFILE.is_file(), "requirements-dev.lock is missing"
    lines = LOCKFILE.read_text(encoding="utf-8").splitlines()
    packages: dict[str, list[str]] = {}
    current_pkg: str | None = None
    for raw in lines:
        s = raw.strip()
        if not s or s.startswith("#"):
            continue
        if s.startswith("--hash="):
            assert current_pkg is not None, f"orphan hash line: {s}"
            assert SHA256_RE.match(s), f"invalid sha256 hash format for {current_pkg}: {s}"
            packages[current_pkg].append(s)
        else:
            m = PIN_LINE_RE.match(s)
            assert m, f"unpinned or malformed requirement line: {s!r}"
            current_pkg = m.group(1).lower()
            assert current_pkg not in packages, f"duplicate package in lockfile: {current_pkg}"
            packages[current_pkg] = []

    expected = {"pip", "setuptools", "pytest", "pluggy", "packaging", "iniconfig", "pygments"}
    assert expected <= set(packages), f"missing expected lockfile entries: {expected - set(packages)}"
    for pkg, hashes in packages.items():
        assert len(hashes) >= 1, f"package {pkg} has no --hash=sha256 entry"


# --------------------------------------------------------------------------- #
# 2. Platform and dependency contract guard
# --------------------------------------------------------------------------- #


def test_platform_guard_passes_on_supported_linux_311():
    ok, failures, facts = platform_guard.check_platform_contract(
        expected_repo_root=REPO_ROOT,
        lockfile_path=None,  # version match tested explicitly below
        check_symlinks=True,
        check_sqlite=True,
        check_cli_entrypoint=False,
    )
    assert ok, f"platform guard failed unexpectedly: {failures}"
    assert facts["symlinks_supported"] is True
    assert facts["sqlite_journal_mode"] == "wal"
    assert int(facts["sqlite_synchronous"]) >= 2
    fp = facts["import_fingerprint"]
    assert isinstance(fp, dict)
    assert "arion/__init__.py" in fp["anchor_sha256"]
    assert len(fp["anchor_sha256"]["arion/__init__.py"]) == 64


def test_f10_subprocess_evaluator_rejects_false_green_import_failure():
    # Exact false-green shape: child crashed with rc=1 (ModuleNotFoundError)
    # and probe returned {"reproduced": False}. Evaluator MUST exit 1.
    rc, status, errs = subprocess_gates.evaluate_f10_result(
        {"reproduced": False, "child_returncode": 1, "child_stderr": "ModuleNotFoundError: No module named 'arion'"},
        crash_signal_present=False,
        require_fixed=True,
    )
    assert rc == 1
    assert status == "SETUP_OR_IMPORT_FAILURE"
    assert len(errs) == 2

    # Missing crash signal even with rc=86 must still fail closed (rc=1)
    rc_nosig, status_nosig, _ = subprocess_gates.evaluate_f10_result(
        {"reproduced": False, "child_returncode": 86, "after_crash": "BASEA", "after_restart": "BASEA"},
        crash_signal_present=False,
    )
    assert rc_nosig == 1
    assert status_nosig == "SETUP_OR_IMPORT_FAILURE"

    # Genuine crash rc=86 with reproduced=True: 0 in audit mode, 2 in --require-fixed mode
    repro = {"reproduced": True, "child_returncode": 86, "after_crash": "BASEA", "after_restart": "BASEAA"}
    assert subprocess_gates.evaluate_f10_result(repro, crash_signal_present=True, require_fixed=False)[0] == 0
    assert subprocess_gates.evaluate_f10_result(repro, crash_signal_present=True, require_fixed=True)[0] == 2

    # Genuine crash rc=86 with reproduced=False and intact external state: 0 in both modes
    fixed = {"reproduced": False, "child_returncode": 86, "after_crash": "BASEA", "after_restart": "BASEA"}
    rc_ok, status_ok, errs_ok = subprocess_gates.evaluate_f10_result(
        fixed, crash_signal_present=True, require_fixed=True
    )
    assert (rc_ok, status_ok, errs_ok) == (0, "CHILD_CRASH_VERIFIED_FIXED", [])


def test_f10_evaluator_rejects_foreign_tree_child_import(tmp_path):
    expected_root = tmp_path / "canonical"
    foreign_root = tmp_path / "foreign"
    (expected_root / "arion").mkdir(parents=True)
    (foreign_root / "arion").mkdir(parents=True)
    foreign_init = foreign_root / "arion" / "__init__.py"
    foreign_init.write_text("", encoding="utf-8")
    expected_init = expected_root / "arion" / "__init__.py"
    expected_init.write_text("", encoding="utf-8")

    fixed = {"reproduced": False, "child_returncode": 86, "after_crash": "BASEA", "after_restart": "BASEA"}
    rc_bad, status_bad, errs_bad = subprocess_gates.evaluate_f10_result(
        fixed,
        crash_signal_present=True,
        require_fixed=True,
        expected_repo_root=expected_root,
        child_arion_file=str(foreign_init),
    )
    assert rc_bad == 1
    assert status_bad == "FOREIGN_TREE_CHILD_IMPORT"
    assert any("FOREIGN_TREE_CHILD_IMPORT" in e for e in errs_bad)

    rc_good, status_good, _ = subprocess_gates.evaluate_f10_result(
        fixed,
        crash_signal_present=True,
        require_fixed=True,
        expected_repo_root=expected_root,
        child_arion_file=str(expected_init),
    )
    assert (rc_good, status_good) == (0, "CHILD_CRASH_VERIFIED_FIXED")


def test_autonomy_excluded_subsystems_absent_from_arion():
    """Ordinary required gate: deferred/autonomy-expansion packages stay out of arion/."""
    excluded = {
        "identity",
        "initiative",
        "resource",
        "maintenance",
        "collaboration",
        "self_improvement",
        "self_modification",
        "replication",
    }
    arion_dir = REPO_ROOT / "arion"
    found = sorted(
        entry.stem
        for entry in arion_dir.iterdir()
        if entry.stem in excluded and (entry.is_dir() or entry.suffix == ".py")
    )
    assert found == [], f"Excluded subsystem(s) present in arion/: {found}"


def test_gate_manifest_json_is_valid_and_has_unique_gate_ids():
    manifest_path = REPO_ROOT / "docs" / "ci" / "gate-manifest.json"
    assert manifest_path.is_file(), "docs/ci/gate-manifest.json is missing"
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    gates = data["gates"]
    assert len(gates) >= 40
    ids = [g["gate_id"] for g in gates]
    assert len(ids) == len(set(ids)), "duplicate gate_id in gate-manifest.json"
    assert data["sole_release_allowed_skip"] == junit_gates.SOLE_RELEASE_ALLOWED_SKIP


def test_release_gate_rejects_lenient_allow_skips_and_missing_manifest_gates(tmp_path):
    xml = tmp_path / "clean.xml"
    xml.write_text(
        '<?xml version="1.0"?><testsuite name="pytest" tests="2" failures="0" errors="0" skipped="0">'
        '<testcase classname="tests.a" name="t1" time="0.1"/>'
        '<testcase classname="tests.a" name="t2" time="0.1"/>'
        "</testsuite>",
        encoding="utf-8",
    )
    # Attempting to pass [NOTSET], symlink skip, or wildcard under --release-gate MUST exit 1
    for forbidden in (
        "tests.test_issue18_audit_regressions::test_issue18_desired_invariant[NOTSET]",
        "tests.test_capabilities::test_escape_via_symlink_blocked",
        "tests.smoke.*",
    ):
        assert junit_gates.main([str(xml), "--release-gate", "--allow-skip", forbidden]) == 1

    # Passing sole allowed live-provider skip with complete manifest succeeds
    ok_manifest = tmp_path / "ok_manifest.json"
    ok_manifest.write_text(
        json.dumps({"gates": [{"gate_id": "G1", "junit_id": "tests.a::t1", "required_for_release": True}]}),
        encoding="utf-8",
    )
    assert junit_gates.main([
        str(xml),
        "--release-gate",
        "--gate-manifest", str(ok_manifest),
        "--allow-skip", junit_gates.SOLE_RELEASE_ALLOWED_SKIP,
    ]) == 0

    # Missing node ID or null pending node ID fails --release-gate (exit 1)
    bad_manifest = tmp_path / "bad_manifest.json"
    bad_manifest.write_text(
        json.dumps({
            "gates": [
                {"gate_id": "G1", "junit_id": "tests.a::t1", "required_for_release": True},
                {"gate_id": "G_MISSING", "junit_id": "tests.a::missing", "required_for_release": True},
                {"gate_id": "G_PENDING", "junit_id": None, "required_for_release": True},
            ]
        }),
        encoding="utf-8",
    )
    out = tmp_path / "bad.json"
    assert junit_gates.main([
        str(xml), "--release-gate", "--gate-manifest", str(bad_manifest), "--json-out", str(out)
    ]) == 1
    rep = json.loads(out.read_text(encoding="utf-8"))
    assert rep["release_ready"] is False
    assert rep["manifest_summary"]["missing_count"] == 1
    assert rep["manifest_summary"]["pending_node_id_count"] == 1


@pytest.mark.parametrize(
    "kwargs,expected_fragment",
    [
        ({"sys_platform": "darwin"}, "UNSUPPORTED PLATFORM"),
        ({"sys_platform": "win32"}, "UNSUPPORTED PLATFORM"),
        ({"version_info": (3, 12)}, "UNSUPPORTED PYTHON"),
        ({"version_info": (3, 10)}, "UNSUPPORTED PYTHON"),
        ({"proc_self_fd_exists": False}, "MISSING /proc/self/fd"),
        ({"has_o_nofollow": False}, "MISSING os.O_NOFOLLOW"),
        ({"has_o_directory": False}, "MISSING os.O_DIRECTORY"),
        ({"supports_dir_fd": False}, "MISSING dir_fd"),
    ],
)
def test_platform_guard_fails_closed_on_missing_primitives(kwargs, expected_fragment):
    base = dict(
        sys_platform="linux",
        version_info=(3, 11),
        proc_self_fd_exists=True,
        has_o_nofollow=True,
        has_o_directory=True,
        supports_dir_fd=True,
        check_symlinks=False,
        check_sqlite=False,
        check_cli_entrypoint=False,
    )
    base.update(kwargs)
    ok, failures, _ = platform_guard.check_platform_contract(**base)
    assert not ok
    assert any(expected_fragment in f for f in failures), failures


def test_platform_guard_detects_dependency_drift(tmp_path):
    lock = tmp_path / "req.lock"
    lock.write_text(
        "pytest==9.2.0 \\\n    --hash=sha256:" + "0" * 64 + "\n"
        "packaging==26.3 \\\n    --hash=sha256:" + "1" * 64 + "\n",
        encoding="utf-8",
    )
    ok, failures, _ = platform_guard.check_platform_contract(
        sys_platform="linux",
        version_info=(3, 11),
        proc_self_fd_exists=True,
        has_o_nofollow=True,
        has_o_directory=True,
        supports_dir_fd=True,
        check_symlinks=False,
        check_sqlite=False,
        check_cli_entrypoint=False,
        lockfile_path=lock,
        installed_versions={"pytest": "9.2.0", "packaging": "26.4"},
    )
    assert not ok
    assert any("DEPENDENCY VERSION DRIFT" in f and "packaging" in f for f in failures), failures


# --------------------------------------------------------------------------- #
# 3. JUnit XML skip vs strict-xfail separation & release-gate enforcement
# --------------------------------------------------------------------------- #


SAMPLE_JUNIT = """<?xml version="1.0" encoding="utf-8"?>
<testsuites name="pytest tests">
  <testsuite name="pytest" errors="0" failures="0" skipped="3" tests="5" time="1.0">
    <testcase classname="tests.test_ok" name="test_pass_1" time="0.1" />
    <testcase classname="tests.test_ok" name="test_pass_2" time="0.1" />
    <testcase classname="tests.smoke.test_live_provider" name="test_live_provider_full_path" time="0.0">
      <skipped type="pytest.skip" message="no creds">skipped</skipped>
    </testcase>
    <testcase classname="tests.test_capabilities" name="test_escape_via_symlink_blocked" time="0.0">
      <skipped type="pytest.skip" message="symlinks not supported on this platform">skipped</skipped>
    </testcase>
    <testcase classname="tests.test_issue18_audit_regressions" name="test_f01" time="0.1">
      <skipped type="pytest.xfail" message="confirmed defect F01" />
    </testcase>
  </testsuite>
</testsuites>
"""


def test_junit_gate_separates_skip_from_xfail_and_catches_silent_symlink_skip(tmp_path):
    xml = tmp_path / "report.xml"
    xml.write_text(SAMPLE_JUNIT, encoding="utf-8")

    # Without allow-listing the buggy symlink test, it MUST be flagged as an unexpected skip
    rc = junit_gates.main([
        str(xml),
        "--allow-skip", "tests.smoke.test_live_provider::test_live_provider_full_path",
        "--json-out", str(tmp_path / "out.json"),
    ])
    assert rc == 1
    data = json.loads((tmp_path / "out.json").read_text(encoding="utf-8"))
    assert data["total"] == 5
    assert data["passed"] == 2
    assert data["skipped"] == 2  # NOT 3! xfail is separated
    assert data["xfailed"] == 1
    assert data["release_ready"] is False
    assert [s["node_id"] for s in data["unexpected_skips"]] == [
        "tests.test_capabilities::test_escape_via_symlink_blocked"
    ]


def test_junit_gate_release_mode_blocks_on_strict_xfails(tmp_path):
    xml = tmp_path / "report.xml"
    xml.write_text(SAMPLE_JUNIT, encoding="utf-8")
    summary = tmp_path / "summary.md"

    # Audit mode: exits 0 when skips are explicitly allowed, yet declares NOT RELEASE-READY
    rc_audit = junit_gates.main([
        str(xml),
        "--allow-skip", "tests.smoke.test_live_provider::test_live_provider_full_path",
        "--allow-skip", "tests.test_capabilities::test_escape_via_symlink_blocked",
        "--step-summary", str(summary),
    ])
    assert rc_audit == 0
    assert "NOT RELEASE-READY" in summary.read_text(encoding="utf-8")

    # Release-gate mode: exits 2 because 1 strict xfail remains
    rc_release = junit_gates.main([
        str(xml),
        "--allow-skip", "tests.smoke.test_live_provider::test_live_provider_full_path",
        "--allow-skip", "tests.test_capabilities::test_escape_via_symlink_blocked",
        "--fail-on-xfail",
    ])
    assert rc_release == 2


def test_junit_gate_release_mode_passes_only_with_zero_xfails_and_zero_failures(tmp_path):
    xml = tmp_path / "clean.xml"
    xml.write_text(
        '<?xml version="1.0"?><testsuite name="pytest" tests="2" failures="0" errors="0" skipped="0">'
        '<testcase classname="tests.a" name="t1" time="0.1"/>'
        '<testcase classname="tests.a" name="t2" time="0.1"/>'
        "</testsuite>",
        encoding="utf-8",
    )
    out = tmp_path / "clean.json"
    rc = junit_gates.main([str(xml), "--fail-on-xfail", "--json-out", str(out)])
    assert rc == 0
    assert json.loads(out.read_text(encoding="utf-8"))["release_ready"] is True


def test_junit_gate_analyze_direct_wildcard_and_rejects_f05_skip_under_exact_notset(tmp_path):
    xml = tmp_path / "i18.xml"
    xml.write_text(
        '<?xml version="1.0"?><testsuite name="pytest" tests="2" failures="0" errors="0" skipped="2">'
        '<testcase classname="tests.test_issue18_audit_regressions" name="test_issue18_desired_invariant[NOTSET]" time="0.0">'
        '<skipped type="pytest.skip" message="got empty parameter set" /></testcase>'
        '<testcase classname="tests.test_issue18_audit_regressions" name="test_issue18_desired_invariant[F05-git-dotgit-symlink]" time="0.0">'
        '<skipped type="pytest.skip" message="symlink skipped" /></testcase>'
        "</testsuite>",
        encoding="utf-8",
    )
    # Exact [NOTSET] allow-list MUST allow [NOTSET] and REJECT [F05-git-dotgit-symlink]
    exact = junit_gates.analyze_junit_xml(
        xml,
        allow_skips={"tests.test_issue18_audit_regressions::test_issue18_desired_invariant[NOTSET]"},
    )
    assert [e.node_id for e in exact.allowed_skips] == [
        "tests.test_issue18_audit_regressions::test_issue18_desired_invariant[NOTSET]"
    ]
    assert [e.node_id for e in exact.unexpected_skips] == [
        "tests.test_issue18_audit_regressions::test_issue18_desired_invariant[F05-git-dotgit-symlink]"
    ]

    # Direct analyze_junit_xml() call with trailing wildcard '*' must strip '*' properly
    wild = junit_gates.analyze_junit_xml(
        xml,
        allow_skips={"tests.test_issue18_audit_regressions::test_issue18_desired_invariant*"},
    )
    assert len(wild.allowed_skips) == 2
    assert wild.unexpected_skips == []


# --------------------------------------------------------------------------- #
# 4. Focused suite runner fails closed on missing core files
# --------------------------------------------------------------------------- #


def test_focused_suite_manifest_resolves_all_core_suites_on_repo():
    selected, missing, _, _ = focused_suites.resolve_suites(REPO_ROOT)
    assert missing == [], f"missing CORE_REQUIRED suites: {missing}"
    assert len(selected) >= len(focused_suites.CORE_REQUIRED)
    # Manifest tuples must be disjoint and free of duplicates
    all_entries = (
        list(focused_suites.CORE_REQUIRED)
        + list(focused_suites.CANDIDATE_SUITES)
        + list(focused_suites.OPTIONAL_PORT_SUITES)
    )
    assert len(all_entries) == len(set(all_entries)), "duplicate suite entry across manifest tuples"


def test_focused_suite_runner_fails_closed_on_empty_tree(tmp_path):
    _, missing, _, _ = focused_suites.resolve_suites(tmp_path)
    assert len(missing) == len(focused_suites.CORE_REQUIRED)
    assert focused_suites.main(["--repo-root", str(tmp_path), "--list-only"]) == 2


# --------------------------------------------------------------------------- #
# 5. Workflow security, reproducibility, and shell syntax invariants
# --------------------------------------------------------------------------- #


def test_ci_workflow_security_and_reproducibility_invariants():
    wf = _workflow_path()
    text = wf.read_text(encoding="utf-8")
    non_comment = "\n".join(
        ln for ln in text.splitlines() if not ln.lstrip().startswith("#")
    )

    # Least privilege & fork safety (checked against executable non-comment YAML)
    assert "pull_request_target" not in non_comment, "pull_request_target is forbidden for untrusted PRs"
    assert re.search(r"(?m)^permissions:\s*\n\s+contents:\s*read\s*$", non_comment), "must enforce contents: read"
    for forbidden in ("contents: write", "actions: write", "packages: write", "id-token: write", "security-events: write"):
        assert forbidden not in non_comment, f"over-broad permission found: {forbidden}"
    assert "persist-credentials: false" in non_comment
    assert "secrets." not in non_comment, "CI lane must require zero secrets"

    # No error-masking
    assert "continue-on-error" not in non_comment
    assert "|| true" not in non_comment
    assert "|| :" not in non_comment

    # Hash-locked wheel-only installs & Linux/3.11 contract
    assert "--require-hashes" in non_comment
    assert "--only-binary :all:" in non_comment
    assert "--no-build-isolation" in non_comment
    assert "requirements-dev.lock" in non_comment
    assert "ci_platform_guard.py" in non_comment
    assert "ci_verify_subprocess_gates.py" in non_comment
    assert "ci-import-fingerprint.json" in non_comment
    assert "ci-f10-subprocess-probe.json" in non_comment
    assert "strict_skips" in non_comment
    assert "ci_check_junit_gates.py" in non_comment
    assert "--release-gate" in non_comment
    assert "docs/ci/gate-manifest.json" in non_comment
    assert "(inputs.release_gate == true || inputs.strict_skips == true)" in non_comment
    assert "(inputs.release_gate == true || inputs.require_candidate_suites == true)" in non_comment
    assert 'python-version: "3.11"' in non_comment
    assert "runs-on: ubuntu-24.04" in non_comment
    # Exact [NOTSET] skip allowlist only — never a wildcard that could hide F05/F06 skips
    assert "test_issue18_desired_invariant*" not in non_comment
    assert "test_issue18_desired_invariant[NOTSET]" in non_comment
    # Editable install must be verified outside the repo root cwd
    assert "cd /tmp" in non_comment
    # Never cancel push-to-main or workflow_dispatch release-gate runs
    assert "cancel-in-progress: ${{ github.event_name == 'pull_request' }}" in non_comment

    # Every third-party action pinned to a 40-char commit SHA
    uses_refs = [m.group(1) for ln in text.splitlines() if (m := USES_RE.match(ln))]
    assert len(uses_refs) >= 3, f"expected pinned checkout/setup-python/upload-artifact, got {uses_refs}"
    for ref in uses_refs:
        assert PINNED_ACTION_RE.match(ref), f"action not pinned to 40-char SHA: {ref!r}"

    # Every multiline `run: |` script passes `bash -n`
    blocks = _extract_run_blocks(text)
    assert len(blocks) >= 6, f"expected >= 6 run blocks, got {len(blocks)}"
    for idx, script in enumerate(blocks):
        assert "set -eu" in script, f"run block #{idx} missing `set -eu`"
        proc = subprocess.run(["bash", "-n"], input=script, text=True, capture_output=True, check=False)
        assert proc.returncode == 0, f"bash -n failed on run block #{idx}: {proc.stderr}\n{script}"


# --------------------------------------------------------------------------- #
# 6. Active symlink-escape containment test (non-colliding filename)
# --------------------------------------------------------------------------- #


def test_filesystem_read_symlink_escape_actively_blocked(tmp_path):
    """Actively verifies symlink read containment on Linux.

    `tests/test_capabilities.py::test_escape_via_symlink_blocked` currently
    skips on Linux because `conftest.py`'s `sandbox` fixture already creates
    `escape.txt`, causing `FileExistsError` to be caught by `except OSError`.
    This test uses a dedicated root with zero fixture collision and does NOT
    swallow `FileExistsError`.
    """
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir()
    outside = tmp_path / "outside_secret.txt"
    outside.write_text("TOP_SECRET", encoding="utf-8")
    link = sandbox / "escape_fresh.txt"
    link.symlink_to(outside)
    assert link.is_symlink()

    cap = FilesystemReadCapability(sandbox)
    with pytest.raises(CapabilityError, match="escapes sandbox"):
        cap.execute("read", {"path": "escape_fresh.txt"})


# --------------------------------------------------------------------------- #
# 7. Deterministic barrier-only concurrency check (zero wall-clock threshold)
# --------------------------------------------------------------------------- #


class _BarrierReadCap(FilesystemReadCapability):
    def __init__(self, root: pathlib.Path, barrier: threading.Barrier) -> None:
        super().__init__(root)
        self._barrier = barrier
        self._lock = threading.Lock()
        self.active = 0
        self.max_active = 0

    def execute(self, action: str, params: dict) -> dict:
        with self._lock:
            self.active += 1
            if self.active > self.max_active:
                self.max_active = self.active
        try:
            # A serialized scheduler hits BrokenBarrierError (timeout=5.0s);
            # real concurrent overlap releases immediately with zero sleep.
            self._barrier.wait(timeout=5.0)
            return super().execute(action, params)
        finally:
            with self._lock:
                self.active -= 1


class _TwoReadPlanner:
    def plan(self, goal_description, task_id, registry, context=None):
        return [
            PlanStep(
                index=0,
                intent="read a",
                capability="filesystem.read",
                action="read",
                scope="filesystem:read",
                params={"path": "a.txt"},
                verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
                depends_on=[],
            ),
            PlanStep(
                index=1,
                intent="read b",
                capability="filesystem.read",
                action="read",
                scope="filesystem:read",
                params={"path": "b.txt"},
                verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
                depends_on=[],
            ),
        ]

    def required_capabilities(self, goal_description):
        return {"filesystem.read"}


def test_concurrency_overlap_proven_by_barrier_without_wallclock_threshold(tmp_path):
    """Proves concurrent execution strictly by barrier rendezvous + max_active,
    with NO fragile `elapsed < 0.45` wall-clock stopwatch assertion."""
    sb = tmp_path / "sb"
    sb.mkdir()
    (sb / "a.txt").write_text("alpha", encoding="utf-8")
    (sb / "b.txt").write_text("beta", encoding="utf-8")

    barrier = threading.Barrier(2)
    cap = _BarrierReadCap(sb, barrier)
    storage = SQLiteStorage(str(tmp_path / "arion.db"))
    reg = CapabilityRegistry()
    reg.register(cap)
    planner = _TwoReadPlanner()
    engine = ArionEngine(
        storage=storage,
        registry=reg,
        planner=planner,
        router=DeterministicRouter(planner),
        events=EventLogger(sinks=[storage]),
        policy=ResourcePolicy(boundaries={"filesystem:path": RelativePathBoundary()}),
        max_concurrency=2,
    )
    try:
        task = engine.execute_goal("read a and b")
        assert task.status == TaskStatus.COMPLETED
        assert cap.max_active == 2
    finally:
        engine.shutdown()
        storage.close()
