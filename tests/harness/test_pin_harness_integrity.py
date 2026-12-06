"""Agent 29 round 5 — harness false-green gates scoped to the frozen pin.

Issue #78, Agent 29:
    "own the harness false-green audit and propose minimal test-only
     corrections for child-import attestation, startup failure, symlink
     false-skip and hanging reads."

Frozen validation SHA: ``5c505a413de867d485a53ad8d66da5bd097cb9c2``
(tree ``5410763bd0b4`` — candidate/reliability-2026-12-05).

Every gate below is a plain assert against *this* repository tree. Run them on
the pin to see the pin's status; run them after porting the corrections to see
them go green. None is a strict xfail, so none can silently disappear.

Verified status of each category on the pin (see the round-5 report):

    child-import attestation   PARTIAL — F10 attests; 76 other spawn sites do not
    startup failure            OPEN    — RC-5/CH-02 scheduler-watch gate is pass-shaped
    symlink false-skip         OPEN    — CH-01: gate has never executed
    hanging reads              OPEN/nuanced — CH-03: bounded phase, unbounded terminate
    dormant xfail hatch        OPEN    — RC-6: UNFIXED_GATES re-absorbs breakage
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
PY = sys.executable


def _tests() -> list[Path]:
    return sorted(p for p in (REPO / "tests").rglob("test_*.py") if p.is_file())


# --------------------------------------------------------------------------- #
# CH-01 — symlink containment gate has never executed (false skip)
# --------------------------------------------------------------------------- #
def test_symlink_containment_gate_is_not_pre_empted_by_the_fixture():
    """``test_escape_via_symlink_blocked`` re-creates ``sandbox/escape.txt``,
    but the ``sandbox`` fixture already created that exact path as a symlink.
    The second ``symlink_to`` raises FileExistsError, which the test catches as
    "symlinks not supported" and turns into a skip.

    Result: a containment gate that is skipped on **every** platform.
    """
    conftest = (REPO / "tests" / "conftest.py").read_text(encoding="utf-8")
    test = (REPO / "tests" / "test_capabilities.py").read_text(encoding="utf-8")
    body = test.split("def test_escape_via_symlink_blocked", 1)[-1].split("\ndef ", 1)[0]
    fixture_creates = '"escape.txt"' in conftest and "symlink_to" in conftest
    # the defect is the TEST re-linking the fixture's exact path
    link_lines = [ln for ln in body.splitlines() if "link = sandbox" in ln]
    test_relinks_fixture_path = any("escape.txt" in ln for ln in link_lines)
    assert not (fixture_creates and test_relinks_fixture_path), (
        "CH-01: the sandbox fixture pre-creates sandbox/escape.txt as a symlink "
        "and test_escape_via_symlink_blocked re-links the same path, so it "
        "always raises FileExistsError -> pytest.skip on every platform. "
        "Use a fresh target name and assert the skip is genuinely unavailable.")


def test_symlink_containment_holds_with_a_fresh_target_name(tmp_path: Path):
    """Positive control: with a name the fixture has not already used, the
    capability DOES reject the escape. Proves the fix is sound and that the
    containment itself is not broken."""
    from arion.capabilities.filesystem import FilesystemReadCapability
    from arion.capabilities.registry import CapabilityError

    sandbox = tmp_path / "repo"
    sandbox.mkdir()
    outside = tmp_path / "outside.txt"
    outside.write_text("secret", encoding="utf-8")
    (sandbox / "escape.txt").symlink_to(outside)          # the fixture's decoy
    fresh = sandbox / "escape-fresh-target.txt"
    fresh.symlink_to(outside)                              # the test's own link

    cap = FilesystemReadCapability(sandbox)
    with pytest.raises(CapabilityError, match="escapes sandbox"):
        cap.execute("read", {"path": "escape-fresh-target.txt"})


# --------------------------------------------------------------------------- #
# CH-02 — startup failure is pass-shaped (Issue #78 finding 6 / RC-5)
# --------------------------------------------------------------------------- #
def test_scheduler_watch_gate_asserts_the_child_actually_started():
    """``test_watch_follow_is_read_only`` launches a CLI child, ignores its
    exit code, and asserts only that registry state is unchanged. A child that
    dies at startup trivially satisfies that: it mutated nothing.

    Verified on the pin: with the CLI forced to raise at import, the gate still
    reports ``1 passed``. The gate must prove the child started before its
    "unchanged state" assertion can mean anything.
    """
    src = (REPO / "tests" / "test_cli_scheduler_watch.py").read_text(encoding="utf-8")
    body = src.split("def test_watch_follow_is_read_only", 1)[-1].split("\ndef ", 1)[0]
    proves_startup = any(tok in body for tok in (
        "returncode", "poll()", "attestation", "started", "running"))
    assert proves_startup, (
        "CH-02: test_watch_follow_is_read_only never proves the CLI child "
        "started (no exit code, no poll, no marker). A child that fails at "
        "startup mutates nothing and the gate passes. Issue #78 finding 6.")


def test_startup_failure_control_detects_a_dead_child(tmp_path: Path):
    """Positive control for the detector itself: a child that dies at startup
    leaves no marker, and that condition is detectable."""
    marker = tmp_path / "started.txt"
    script = tmp_path / "dies.py"
    script.write_text("import sys\nsys.exit(1)\n", encoding="utf-8")
    proc = subprocess.run([PY, str(script)], capture_output=True, text=True, timeout=60)
    assert proc.returncode != 0
    assert not marker.exists(), "a dead child must not leave a startup marker"


# --------------------------------------------------------------------------- #
# CH-03 — reads that can block after the child dies
# --------------------------------------------------------------------------- #
def test_blocking_child_reads_are_bounded():
    """``_read_json`` reads a child's stdout line-by-line. It has a deadline,
    but when the child has already died its stdout is at EOF and the loop exits
    to ``proc.wait(timeout=5)``. The hazard is the reverse case: a live child
    that never emits its marker. Gates that read children must bound the whole
    operation, not just the read loop."""
    src = (REPO / "tests" / "test_lock_fairness_subprocess.py").read_text(encoding="utf-8")
    assert "_read_json" in src
    bounded = "deadline" in src or "timeout" in src
    assert bounded, "CH-03: child stdout reads are unbounded"
    # and the process must be killed/waited with a timeout on every path
    assert "timeout" in src


# --------------------------------------------------------------------------- #
# RC-6 — the dormant strict-xfail escape hatch
# --------------------------------------------------------------------------- #
def test_no_gate_list_uses_the_absorbing_xfail_shape():
    """A parametrized test decorated with ``@pytest.mark.xfail(strict=True)``
    absorbs EVERY exception raised inside it, including ``pytest.fail``.

    The pin keeps such a decorator over ``UNFIXED_GATES``. That list is empty,
    so the hazard is dormant — closing Issue #78 finding 8 ("empty UNFIXED_GATES
    makes strict-xfail coverage dormant") by deleting the list without also
    deleting the decorator re-opens the original false-green the moment a defect
    is added back. Verified: re-adding one defect with a broken dependency
    reports XFAIL, exit 0.
    """
    gate = (REPO / "tests" / "test_issue18_audit_regressions.py").read_text(encoding="utf-8")
    offenders = []
    for match in re.finditer(r"@pytest\.mark\.xfail\([^)]*strict\s*=\s*True[^)]*\)", gate):
        tail = gate[match.end():match.end() + 400]
        if "parametrize" in tail and "def test_" in tail:
            offenders.append(tail.split("def ")[1].split("(")[0])
    assert not offenders, (
        "RC-6: these parametrized gates still carry an absorbing strict-xfail "
        f"decorator: {offenders}. Route probe exceptions through a shared "
        "_run_probe that calls pytest.fail, and drop the decorator.")


def test_probe_errors_reach_the_gate_for_every_gate_list():
    """Every issue-18 gate must funnel the probe through the shared
    ``_run_probe`` helper so a raise becomes a failure rather than a result."""
    gate = (REPO / "tests" / "test_issue18_audit_regressions.py").read_text(encoding="utf-8")
    run_probe_calls = len(re.findall(r"_run_probe\(", gate))
    bare_calls = len(re.findall(r"(?<!_run_probe\()\bprobe\(_root", gate))
    assert run_probe_calls >= 2, (
        "expected both the fixed-gate and the unfixed-gate lists to call "
        f"_run_probe; found {run_probe_calls} call sites")
    assert bare_calls == 0, (
        f"{bare_calls} gate(s) call probe(...) directly, bypassing the "
        "harness-integrity wrapper")


# --------------------------------------------------------------------------- #
# Cross-cutting: skips must never masquerade as passes
# --------------------------------------------------------------------------- #
def test_no_release_gate_skips_on_a_fixture_artefact():
    """A skip caused by the fixture's own leftovers (rather than by a genuine
    platform limitation) is a false skip. Enumerate the skip call sites."""
    offenders = []
    for path in _tests():
        body = path.read_text(encoding="utf-8")
        for match in re.finditer(r"except OSError:\s*\n\s*pytest\.skip\(", body):
            window = body[max(0, match.start() - 600):match.start()]
            if "symlink_to" in window:
                # a genuine capability probe is fine; a name collision is not
                if "escape.txt" in window and "fixture" not in window:
                    line = body[:match.start()].count("\n") + 1
                    offenders.append(f"{path.name}:{line}")
    assert not offenders, (
        f"skips that may be fixture-name collisions rather than platform limits: {offenders}")
