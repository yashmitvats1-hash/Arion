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

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
PY = sys.executable


def _tests() -> list[Path]:
    return sorted(p for p in (REPO / "tests").rglob("test_*.py") if p.is_file())


# --------------------------------------------------------------------------- #
# Behavioural detectors. Round 5 shipped two gates that matched *source tokens*
# instead of behaviour: the CH-02 gate matched the word "running" inside a dead
# ``if False else`` branch, and the CH-03 gate matched the word "deadline" which
# the defective reader really does contain. Both passed on trees that are worse
# than the pin. Issue #79 item 7. These helpers execute the gate instead of
# reading it.
# --------------------------------------------------------------------------- #
GREEN, RED, HANG, NO_OP = "GREEN", "RED", "HANG", "NO-OP"


def _sandbox(tmp_path: Path) -> Path:
    """A throw-away copy of this tree plus a visible ``sitecustomize`` that puts
    it at the head of ``sys.path`` in every child process. The installed
    ``arion`` is then shadowed, so a defect injected here is the one executed."""
    root = tmp_path / "tree"
    root.mkdir()
    for name in ("arion", "tests", "pyproject.toml"):
        src = REPO / name
        if src.is_dir():
            shutil.copytree(src, root / name)
        elif src.is_file():
            shutil.copy2(src, root / name)
    (root / "sitecustomize.py").write_text(
        "import sys\nsys.path.insert(0, sys.path[0] or '')\n", encoding="utf-8")
    return root


def _gate_outcome(root: Path, nodeid: str, timeout: float) -> str:
    env = dict(os.environ, PYTHONPATH=str(root), PYTHONDONTWRITEBYTECODE="1")
    # NOTE: no ``-q`` here. ``addopts`` already carries one, and a second
    # would make ``-qq``, which suppresses the summary line this must read.
    try:
        proc = subprocess.run([PY, "-m", "pytest", nodeid, "-p", "no:cacheprovider",
                               "--tb=no", "-ra"], cwd=str(root), env=env,
                              capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return HANG
    out = proc.stdout + proc.stderr

    def _count(word: str) -> int:
        m = re.search(rf"(\d+) {word}", out)
        return int(m.group(1)) if m else 0

    # A skip is NOT a pass. That conflation is the whole subject of this audit.
    if _count("failed") + _count("error") >= 1:
        return RED
    if _count("skipped") >= 1 and _count("passed") == 0:
        return "SKIP"
    if _count("passed") >= 1:
        return GREEN
    if _count("xfailed") + _count("xpassed") >= 1:
        return "XFAIL"
    return NO_OP


def _run_gate_against_mutant(label: str, specs: dict, timeout: float = 180.0) -> str:
    """Mutate a product file in a sandbox, run the gate, and demand RED.

    A gate that stays GREEN against a deliberately broken child is measuring
    source text, not behaviour."""
    root = _sandbox(Path(tempfile.mkdtemp()))
    for nodeid, (rel, old, new) in specs.items():
        target = root / rel
        body = target.read_text(encoding="utf-8")
        assert old in body, f"{label}: anchor missing in {rel}"
        target.write_text(body.replace(old, new, 1), encoding="utf-8")
        outcome = _gate_outcome(root, nodeid, timeout)
    return outcome


def _probe_child_read_cases(timeout: float = 6.0) -> dict:
    """Run a bounded child reader against all three defect shapes from the P1
    row: dead-before-marker, dead-after-marker, live-silent-child."""
    script = Path(tempfile.mkdtemp()) / "probe.py"
    script.write_text(
        "import json, subprocess, sys, time\n"
        "sys.path.insert(0, sys.argv[1])\n"
        "from tests.test_lock_fairness_subprocess import _read_json\n"
        "code = {'dead_before': 'import sys;sys.exit(0)',\n"
        "        'dead_after': \"import sys;print('M',flush=True);sys.exit(0)\",\n"
        "        'live_silent': 'import time;time.sleep(300)'}[sys.argv[2]]\n"
        "p = subprocess.Popen([sys.executable,'-c',code], stdout=subprocess.PIPE,\n"
        "                     text=True)\n"
        "try:\n"
        "    _read_json(p, timeout=2)\n"
        "    print('RETURNED')\n"
        "except BaseException as exc:\n"
        "    print('RAISED', type(exc).__name__)\n"
        "finally:\n"
        "    p.kill()\n", encoding="utf-8")
    env = dict(os.environ, PYTHONPATH=str(REPO))
    results = {}
    for case in ("dead_before", "dead_after", "live_silent"):
        try:
            proc = subprocess.run([PY, str(script), str(REPO), case], env=env,
                                  capture_output=True, text=True, timeout=timeout)
            results[case] = "RETURNED" if "RETURNED" in proc.stdout else proc.stdout.strip()[:40]
        except subprocess.TimeoutExpired:
            results[case] = "HANG"
    return results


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
    verdict = _run_gate_against_mutant("CH-02", {
        "tests/test_cli_scheduler_watch.py::test_watch_follow_is_read_only": (
            "arion/interfaces/cli.py",
            "def main(argv: list[str] | None = None) -> int:",
            "def main(argv: list[str] | None = None) -> int:\n"
            "    raise RuntimeError('CH-02 mutant: CLI cannot start')"),
    })
    assert verdict is RED, (
        "CH-02: with the CLI forced to raise at startup the watch gate still "
        f"reported {verdict}. A child that dies at startup mutates nothing, so "
        "'state unchanged' is satisfied vacuously. The gate must prove the child "
        "started: read its startup banner, assert it is still alive, and assert "
        "the exit status after terminate.")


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
    verdicts = _probe_child_read_cases()
    assert verdicts["dead_before"] != "HANG", (
        "CH-03: reading a child that died before its marker hung")
    assert verdicts["dead_after"] != "HANG", (
        "CH-03: reading a child that died after its marker hung")
    assert verdicts["live_silent"] != "HANG", (
        f"CH-03: reading a LIVE but silent child returned {verdicts['live_silent']}. "
        "The pin's _read_json checks its deadline only BETWEEN blocking "
        "readline() calls, so a child that never writes wedges the gate forever. "
        "Bound the wait itself (select/poll with a deadline), not just the loop.")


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
