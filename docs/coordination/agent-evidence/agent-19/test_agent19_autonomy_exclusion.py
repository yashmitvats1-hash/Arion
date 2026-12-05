"""Agent 19 - ordinary regression gate for work-order rule 3 (no autonomy expansion).

This is a *proposed* gate, not production code and not owned by Agent 6. It is
written as an ordinary passing test so that it satisfies the release condition
"critical regressions are ordinary tests" rather than a skip or an xfail.

What it enforces
----------------
Work-order rule 3 excludes identity, initiative, resource-governor, maintenance,
collaboration and self-improvement subsystems from the reliability candidate.
Today that rule lives only in prose. If a future integration sweeps a package
in - the most likely accident, since PR #31 carries ``arion/initiative`` and
``arion/identity`` and the candidate is built partly from PR #30/#31 material -
nothing in the suite notices.

Three gates
-----------
1. no excluded package or module exists under ``arion/``
2. no module under ``arion/`` imports one
3. the checker itself fails closed (its own error path is an error, not a pass)

Gate 3 is the control for the other two: a checker that silently passes when it
cannot read the tree would make gates 1 and 2 meaningless.
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[4]
CHECKER = (
    REPO_ROOT
    / "docs"
    / "coordination"
    / "agent-evidence"
    / "agent-19"
    / "check_agent19_autonomy_exclusion.py"
)


def _load_checker():
    """Import the checker by path so this test does not depend on packaging."""
    spec = importlib.util.spec_from_file_location("agent19_autonomy_checker", CHECKER)
    if spec is None or spec.loader is None:  # pragma: no cover - defensive
        raise AssertionError(f"checker not importable at {CHECKER}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_checker_exists():
    """A missing checker must fail the gate, not skip it."""
    assert CHECKER.is_file(), f"autonomy-exclusion checker missing: {CHECKER}"


def test_no_excluded_package_or_module_in_arion():
    """Gate 1: the excluded subsystems are absent from the shipped package."""
    checker = _load_checker()
    problems = checker.check(REPO_ROOT)
    packages = [p for p in problems if "package present" in p or "module present" in p]
    assert not packages, "work-order rule 3 violation(s):\n" + "\n".join(packages)


def test_no_module_imports_excluded_subsystem():
    """Gate 2: nothing in ``arion/`` imports an excluded subsystem."""
    checker = _load_checker()
    problems = checker.check(REPO_ROOT)
    imports = [p for p in problems if "import of excluded subsystem" in p]
    assert not imports, "work-order rule 3 violation(s):\n" + "\n".join(imports)


def test_checker_detects_a_planted_package(tmp_path):
    """Positive control: the gate must FAIL on a tree that does carry one.

    Without this, gates 1 and 2 could both pass simply because the check is
    inert (wrong path, empty glob, swallowed exception).
    """
    checker = _load_checker()
    pkg = tmp_path / "arion"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "initiative").mkdir()
    (pkg / "initiative" / "__init__.py").write_text("", encoding="utf-8")

    problems = checker.check(tmp_path)
    assert any("arion/initiative" in p for p in problems), (
        "positive control failed: a planted arion/initiative package was not detected"
    )


def test_checker_detects_a_planted_import(tmp_path):
    """Positive control for gate 2: an import alone is a violation."""
    checker = _load_checker()
    pkg = tmp_path / "arion"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "engine.py").write_text("from arion.identity import store\n", encoding="utf-8")

    problems = checker.check(tmp_path)
    assert any("imports arion.identity" in p for p in problems), (
        "positive control failed: a planted import of arion.identity was not detected"
    )


def test_checker_fails_closed_when_it_cannot_read_the_tree(tmp_path):
    """Gate 3: an unreadable tree is an ERROR exit code, never a pass."""
    empty = tmp_path / "no_arion_here"
    empty.mkdir()
    result = subprocess.run(
        [sys.executable, str(CHECKER), "--root", str(empty)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 2, (
        "checker must exit 2 when it cannot inspect a tree; "
        f"got {result.returncode}\nstdout={result.stdout}\nstderr={result.stderr}"
    )
    assert "ERROR" in result.stderr


@pytest.mark.parametrize("name", ["initiative", "identity", "maintenance", "collaboration"])
def test_excluded_vocabulary_is_not_reintroduced_as_a_package(tmp_path, name):
    """Each excluded name is covered, not just the two PR #31 happens to carry."""
    checker = _load_checker()
    pkg = tmp_path / "arion"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    (pkg / name).mkdir()
    (pkg / name / "__init__.py").write_text("", encoding="utf-8")

    assert checker.check(tmp_path), f"excluded package {name!r} was not detected"
