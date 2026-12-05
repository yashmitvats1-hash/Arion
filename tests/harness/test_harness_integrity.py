"""Agent 29 — test-harness integrity gates (false-green detectors).

These are *test-only* meta-tests. They exercise no product behaviour. They
assert that release-critical harnesses FAIL when they should, and PASS only
when the code path they claim to cover actually executed.

Proof-of-execution contract every critical reproduction must satisfy:

    target marker      evidence the intended code path was reached
    expected exit      the child's exact exit code / signal, never "non-zero"
    precondition       the harness proves the fixture is in the claimed state
    observable effect  the side effect the defect produces is actually observed
    postcondition      post-fix state is asserted, not inferred
    positive control   a deliberately correct case must PASS
    negative control   a deliberately broken harness must FAIL

Gates whose name starts with ``PENDING`` encode a property the repository does
not yet satisfy. They are intentionally red and go green when the named defect
is fixed; they are not strict xfails, so they can never silently disappear.

Run alone:  python -m pytest tests/harness -q
"""
from __future__ import annotations

import shlex
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
PY = sys.executable


def _python_tests() -> list[Path]:
    return sorted(p for p in (REPO / "tests").rglob("test_*.py") if p.is_file())


# --------------------------------------------------------------------------- #
# 1. pytest configuration must not mask failures
# --------------------------------------------------------------------------- #
def _pytest_addopts() -> list[str]:
    import tomllib

    data = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))
    raw = data.get("tool", {}).get("pytest", {}).get("ini_options", {}).get("addopts", "")
    return shlex.split(raw) if isinstance(raw, str) else list(raw)


@pytest.mark.parametrize("forbidden", [
    "-x", "--exitfirst", "--lf", "--last-failed", "--ff", "--failed-first",
    "--sw", "--stepwise", "--continue-on-collection-errors",
])
def test_pytest_addopts_does_not_mask_failures(forbidden):
    """A release gate must not stop at the first failure, re-run only last
    failures, or continue past collection errors."""
    opts = _pytest_addopts()
    assert forbidden not in opts, f"addopts masks failures: {forbidden!r} in {opts}"


def test_pytest_unknown_markers_are_errors():
    """An unknown/mistyped marker must be an error, not a silent no-op."""
    opts = _pytest_addopts()
    assert "--strict-markers" in opts, (
        "addopts must include --strict-markers so a mistyped marker cannot "
        f"silently disable a gate; got {opts}")


# --------------------------------------------------------------------------- #
# 2. The F10 strict-xfail gate must not swallow harness breakage
# --------------------------------------------------------------------------- #
BREAKAGE_MARKER = "SIMULATED_HARNESS_BREAKAGE"


def test_xfail_absorbs_probe_crashes_pytest_semantics(tmp_path: Path):
    """Pins the pytest behaviour our gate design must compensate for.

    With ``strict=True``, a probe that raises ANY exception is reported
    ``XFAIL`` (exit 0) and the exception text is not surfaced. Therefore a
    strict-xfail gate cannot distinguish "defect observed" from "probe
    crashed": setup errors must be caught inside the gate itself.

    This gate fails loudly if pytest ever changes that semantics (a good
    thing - the compensating design would need re-review).
    """
    probe = tmp_path / "test_probe.py"
    probe.write_text(textwrap.dedent(f"""
        import pytest

        @pytest.mark.xfail(reason="F10 baseline defect", strict=True)
        def test_f10_probe():
            raise RuntimeError("{BREAKAGE_MARKER}")
    """), encoding="utf-8")
    proc = subprocess.run([PY, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(probe)],
                          capture_output=True, text=True, timeout=120, cwd=str(tmp_path))
    combined = proc.stdout + proc.stderr
    assert proc.returncode == 0, f"pytest semantics changed; re-review the gate: {combined[-800:]}"
    assert "xfailed" in combined.lower(), (
        "expected the crash to be absorbed as an expected failure; if it is now "
        f"surfaced as a failure, pytest semantics changed. out={combined[-800:]}")
    assert BREAKAGE_MARKER not in combined, (
        "the crash message is now surfaced; pytest semantics changed")


def test_issue18_gate_does_not_absorb_probe_errors_via_decorator():
    """A probe that raises must FAIL the gate, not be absorbed as an expected
    failure.

    Round-1 correction: a ``try/except`` that calls ``pytest.fail`` inside a
    test decorated with ``@pytest.mark.xfail`` is still absorbed as XFAIL -
    proven with a 2x2 control in the round-4 report. The only shape that works
    is *no* xfail decorator plus an imperative ``pytest.xfail`` on the branch
    that observed the defect. This gate encodes that shape.
    """
    src = (REPO / "tests" / "test_issue18_audit_regressions.py").read_text(encoding="utf-8")
    body = src.split("def test_issue18_desired_invariant", 1)[-1].split("\ndef ", 1)[0]
    decorator_above = src.split("def test_issue18_desired_invariant", 1)[0].splitlines()[-3:]
    has_decorator = any("xfail" in line for line in decorator_above)
    has_imperative = "pytest.xfail(" in body
    assert not has_decorator or has_imperative, (
        "@xfail decorator absorbs every exception raised by the probe, "
        "including pytest.fail; harness breakage is then reported as an "
        "expected failure. Remove the decorator and call pytest.xfail() only "
        "on the branch that observed the defect. See report RC-1.")


# --------------------------------------------------------------------------- #
# 3. No assertion may be vacuously true
# --------------------------------------------------------------------------- #
# `assert X or True` and a comprehension over a literal empty collection can
# never fail; they are permanent false-green assertions.
VACUOUS_PATTERNS = ("or True", "for l in []", "for _ in []")


@pytest.mark.parametrize("path", _python_tests(), ids=lambda p: p.name)
def test_no_vacuous_assertions(path: Path):
    hits = []
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        stripped = line.strip()
        if not stripped.startswith("assert "):
            continue
        if any(pat in stripped for pat in VACUOUS_PATTERNS):
            hits.append(f"{path.name}:{lineno}: {stripped[:120]}")
    assert not hits, "vacuous assertions can never fail:\n" + "\n".join(hits)


# --------------------------------------------------------------------------- #
# 4. Every test file must contain at least one real assertion
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("path", _python_tests(), ids=lambda p: p.name)
def test_test_file_asserts_something(path: Path):
    body = path.read_text(encoding="utf-8")
    assert "assert " in body, f"{path.name} defines tests but contains no assertions"


# --------------------------------------------------------------------------- #
# 5. Oversize-input tests need a positive control
# --------------------------------------------------------------------------- #
def test_output_bounds_has_a_positive_control():
    """tests/test_m9a_output_bounds.py only proves oversize input RAISES via
    `pytest.raises(Exception)`. Without an at-limit ACCEPT assertion, any
    unrelated exception (including harness breakage) satisfies it."""
    from arion.intelligence.plan_schema import MAX_PLAN_STEPS, MAX_STEP_STRING, PlanSchema

    def plan(n, intent="x"):
        return {"version": "1.0", "intent": "x", "steps": [
            {"intent": intent, "capability": "c", "action": "a", "params": {},
             "verification": {"policy": "non_empty", "args": {}}}] * n}

    PlanSchema.from_dict(plan(MAX_PLAN_STEPS))                  # at limit: accepted
    PlanSchema.from_dict(plan(1, intent="y" * MAX_STEP_STRING))  # at limit: accepted
