"""Agent 2 — proof that tests/test_capabilities.py::test_escape_via_symlink_blocked is always skipped.

Run from a tree that has Arion importable:
    PYTHONPATH=<tree> python -m pytest docs/coordination/agent-evidence/agent-02/agent02_vacuous_skip_demo.py -rs -o addopts=""

Why the shipped test never runs: the ``sandbox`` fixture in tests/conftest.py
already creates ``repo/escape.txt`` as a symlink to ``tmp_path/outside.txt``.
The test then calls ``link.symlink_to(outside)`` on the SAME path, which raises
``FileExistsError`` (a subclass of ``OSError``).  The test's
``except OSError: pytest.skip("symlinks not supported on this platform")``
misreads that collision as a platform limitation, so the boundary assertion is
skipped on every platform where symlinks actually work.

``test_as_shipped`` reproduces the skip and prints the real exception.
``test_without_the_fixture_collision`` is the same boundary assertion with a
sandbox that does not pre-create the link; it executes and passes.
"""
import pytest

from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.registry import CapabilityError


@pytest.fixture
def sandbox(tmp_path):
    """Same as tests/conftest.py::sandbox (the part that matters here)."""
    root = tmp_path / "repo"
    root.mkdir()
    (root / "README.md").write_text("# Test Repo\n\nA sandboxed repo for Arion tests.\n",
                                    encoding="utf-8")
    outside = tmp_path / "outside.txt"
    outside.write_text("secret", encoding="utf-8")
    try:
        (root / "escape.txt").symlink_to(outside)
    except OSError:
        pass  # symlink unsupported on this platform: boundary test will skip
    return root


def test_as_shipped(sandbox):
    outside = sandbox.parent / "outside.txt"
    link = sandbox / "escape.txt"
    try:
        link.symlink_to(outside)
    except OSError as exc:
        pytest.skip(f"symlinks not supported on this platform "
                    f"(actual exception: {type(exc).__name__}: {exc})")


def test_without_the_fixture_collision(tmp_path):
    sandbox = tmp_path / "repo"
    sandbox.mkdir()
    (sandbox / "README.md").write_text("# Test Repo\n", encoding="utf-8")
    outside = tmp_path / "outside.txt"
    outside.write_text("secret", encoding="utf-8")
    link = sandbox / "escape.txt"
    try:
        link.symlink_to(outside)
    except OSError:
        pytest.skip("symlinks not supported on this platform")
    cap = FilesystemReadCapability(sandbox)
    with pytest.raises(CapabilityError):
        cap.execute("read", {"path": "escape.txt"})
