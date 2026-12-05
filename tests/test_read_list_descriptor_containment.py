"""Issue #22 residual-risk item 1: read/list check-then-use race.

Before this fix ``filesystem.read`` / ``filesystem.list`` resolved the
requested path, checked containment, and then RE-OPENED THE RESOLVED PATH
BY NAME (``is_file`` / ``stat`` / ``read_text`` / ``iterdir``).  A same-user
process that replaced an intermediate directory with a symlink to outside
storage between those two name walks redirected the open outside the
sandbox (measured by the sixth-pass residual-risk report).

These tests interpose the attacker at the EXACT check/use boundary
(deterministically, inside the call that performs the containment check) and
assert:

1. the PRE-FIX algorithm, reproduced verbatim in ``_prefix_read_by_name``,
   does return outside content under that interposition - this is the
   original failure, kept executable as the control;
2. the shipped capability refuses the same interposition for a component
   swap, a leaf swap, and a directory swap for ``list``;
3. the guarantees that replace it (no symlink following at any position,
   hard-link refusal, bounded read through the descriptor, pinned root
   identity, fail-closed on platforms without descriptor primitives) and the
   positive controls that must keep working.
"""

from __future__ import annotations

import os
import stat as stat_mod
import threading
from pathlib import Path

import pytest

from arion.capabilities import dirfs
from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.registry import CapabilityError

OUTSIDE = "OUTSIDE_SECRET"


def _sandbox(tmp_path: Path) -> Path:
    sb = tmp_path / "sandbox"
    (sb / "sub").mkdir(parents=True)
    (sb / "sub" / "inner.txt").write_text("INSIDE", encoding="utf-8")
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text(OUTSIDE, encoding="utf-8")
    (outside / "inner.txt").write_text(OUTSIDE, encoding="utf-8")
    return sb


def _swap_component_for_symlink(sandbox: Path, tmp_path: Path, name: str = "sub") -> None:
    """Attacker action: replace directory ``name`` with a symlink to outside."""
    real = sandbox / f"{name}-real"
    os.rename(sandbox / name, real)
    os.symlink(tmp_path / "outside", sandbox / name, target_is_directory=True)


def _prefix_read_by_name(sandbox: Path, rel: str, attack) -> str | None:
    """The PRE-FIX read algorithm, verbatim, with the attacker interposed.

    resolve -> containment check -> (attacker swaps a component) -> open the
    resolved path BY NAME.  Returns the content that was read.
    """
    root = sandbox.resolve()
    candidate = (root / rel).resolve()
    candidate.relative_to(root)          # the containment check that "passed"
    attack()                             # the concurrent same-user mutator
    path = candidate                     # re-entered by NAME (the bug)
    if not path.is_file():
        return None
    return path.read_text(encoding="utf-8")


def test_prefix_algorithm_is_redirectable_control(tmp_path):
    """Control: the original failure is real and deterministic."""
    sb = _sandbox(tmp_path)
    content = _prefix_read_by_name(
        sb, "sub/inner.txt",
        lambda: _swap_component_for_symlink(sb, tmp_path),
    )
    assert content == OUTSIDE, (
        "the interposition must hit the real check-then-use window; if this "
        "control stops reproducing, the regression tests below are vacuous"
    )


def test_component_swap_after_resolution_cannot_redirect_read(tmp_path):
    """The actual race: a component swapped for a symlink after the
    containment check must not redirect the read outside the sandbox."""
    sb = _sandbox(tmp_path)
    cap = FilesystemReadCapability(sb)
    original = cap._resolve_inside

    def resolve_then_attack(rel_path: str) -> Path:
        resolved = original(rel_path)
        _swap_component_for_symlink(sb, tmp_path)   # attacker acts here
        return resolved

    cap._resolve_inside = resolve_then_attack  # type: ignore[method-assign]
    with pytest.raises(CapabilityError) as excinfo:
        cap.execute("read", {"path": "sub/inner.txt"})
    assert OUTSIDE not in str(excinfo.value)
    assert "symlink" in str(excinfo.value).lower()


def test_leaf_swap_after_resolution_cannot_redirect_read(tmp_path):
    """A leaf replaced by a symlink to an outside file is refused."""
    sb = _sandbox(tmp_path)
    cap = FilesystemReadCapability(sb)
    original = cap._resolve_inside

    def resolve_then_attack(rel_path: str) -> Path:
        resolved = original(rel_path)
        (sb / "sub" / "inner.txt").unlink()
        os.symlink(tmp_path / "outside" / "secret.txt", sb / "sub" / "inner.txt")
        return resolved

    cap._resolve_inside = resolve_then_attack  # type: ignore[method-assign]
    with pytest.raises(CapabilityError) as excinfo:
        cap.execute("read", {"path": "sub/inner.txt"})
    assert OUTSIDE not in str(excinfo.value)


def test_component_swap_after_resolution_cannot_redirect_list(tmp_path):
    """``list`` had the identical pattern; a directory swap must not leak
    outside entry names."""
    sb = _sandbox(tmp_path)
    cap = FilesystemReadCapability(sb)
    original = cap._resolve_inside

    def resolve_then_attack(rel_path: str) -> Path:
        resolved = original(rel_path)
        _swap_component_for_symlink(sb, tmp_path)
        return resolved

    cap._resolve_inside = resolve_then_attack  # type: ignore[method-assign]
    with pytest.raises(CapabilityError) as excinfo:
        cap.execute("list", {"path": "sub"})
    assert "secret.txt" not in str(excinfo.value)


def test_symlinks_are_never_followed_even_inside_the_sandbox(tmp_path):
    """Documented behaviour change: no-follow at every position.  An
    in-sandbox symlink is refused rather than resolved."""
    sb = _sandbox(tmp_path)
    (sb / "target.txt").write_text("INSIDE", encoding="utf-8")
    os.symlink(sb / "target.txt", sb / "alias.txt")
    os.symlink(sb / "sub", sb / "sub-alias", target_is_directory=True)
    cap = FilesystemReadCapability(sb)
    with pytest.raises(CapabilityError, match="symlink"):
        cap.execute("read", {"path": "alias.txt"})
    with pytest.raises(CapabilityError, match="symlink"):
        cap.execute("read", {"path": "sub-alias/inner.txt"})
    with pytest.raises(CapabilityError, match="symlink"):
        cap.execute("list", {"path": "sub-alias"})
    # the real entries stay readable
    assert cap.execute("read", {"path": "target.txt"})["content"] == "INSIDE"
    assert cap.execute("read", {"path": "sub/inner.txt"})["content"] == "INSIDE"


def test_hard_link_alias_is_refused(tmp_path):
    """A hard link is an inode alias no path check can inspect: multi-link
    regular files are refused (fail closed)."""
    sb = _sandbox(tmp_path)
    outside = tmp_path / "outside" / "secret.txt"
    os.link(outside, sb / "alias.txt")
    cap = FilesystemReadCapability(sb)
    with pytest.raises(CapabilityError, match="hard links"):
        cap.execute("read", {"path": "alias.txt"})
    # the same bytes with a single link are ordinary in-sandbox content
    (sb / "copy.txt").write_text(OUTSIDE, encoding="utf-8")
    assert cap.execute("read", {"path": "copy.txt"})["content"] == OUTSIDE
    # listable, just not readable
    names = {e["name"] for e in cap.execute("list", {"path": "."})["entries"]}
    assert "alias.txt" in names


def test_read_is_bounded_through_the_descriptor(tmp_path):
    sb = _sandbox(tmp_path)
    big = sb / "big.txt"
    big.write_bytes(b"x" * (1_000_000 + 1))
    cap = FilesystemReadCapability(sb)
    with pytest.raises(CapabilityError, match="file too large"):
        cap.execute("read", {"path": "big.txt"})
    # exactly at the cap is readable
    big.write_bytes(b"y" * 1_000_000)
    assert cap.execute("read", {"path": "big.txt"})["size"] == 1_000_000


def test_fifo_leaf_cannot_block_the_read(tmp_path):
    """A leaf swapped for a FIFO must fail fast, not hang the engine."""
    sb = _sandbox(tmp_path)
    os.mkfifo(sb / "pipe")
    cap = FilesystemReadCapability(sb)
    outcome: dict[str, object] = {}

    def run() -> None:
        try:
            cap.execute("read", {"path": "pipe"})
            outcome["result"] = "read"
        except CapabilityError as exc:
            outcome["error"] = str(exc)

    worker = threading.Thread(target=run, daemon=True)
    worker.start()
    worker.join(timeout=10)
    assert not worker.is_alive(), "read of a FIFO blocked (O_NONBLOCK missing?)"
    assert "not a file" in str(outcome.get("error", ""))


def test_list_reports_symlink_type_without_following(tmp_path):
    """``is_dir`` is lstat-derived: a symlink to an outside directory is
    reported as a non-directory (no type leak about outside files)."""
    sb = _sandbox(tmp_path)
    os.symlink(tmp_path / "outside", sb / "outlink", target_is_directory=True)
    cap = FilesystemReadCapability(sb)
    entries = {e["name"]: e for e in cap.execute("list", {"path": "."})["entries"]}
    assert entries["outlink"]["is_dir"] is False
    assert entries["sub"]["is_dir"] is True


def test_replaced_root_is_refused(tmp_path):
    """The authorized root's identity is pinned: a root swapped for another
    directory is refused instead of silently re-anchored."""
    sb = _sandbox(tmp_path)
    cap = FilesystemReadCapability(sb)
    os.rename(sb, tmp_path / "sandbox-real")
    (tmp_path / "sandbox").mkdir()
    (tmp_path / "sandbox" / "inner.txt").write_text(OUTSIDE, encoding="utf-8")
    with pytest.raises(CapabilityError, match="sandbox root was replaced"):
        cap.execute("read", {"path": "inner.txt"})


def test_ordinary_reads_and_lists_still_work(tmp_path):
    """Positive control: the common path is unchanged in shape and result."""
    sb = _sandbox(tmp_path)
    (sb / "docs").mkdir()
    (sb / "docs" / "design.md").write_text("# Design\n", encoding="utf-8")
    (sb / ".gitmodules").write_text("[submodule]\n", encoding="utf-8")
    (sb / "notes.git").write_text("not metadata\n", encoding="utf-8")
    cap = FilesystemReadCapability(sb)
    obs = cap.execute("read", {"path": "docs/design.md"})
    assert obs["content"] == "# Design\n"
    assert obs["path"] == "docs/design.md"
    assert obs["size"] == len("# Design\n")
    assert obs["truncated"] is False
    assert cap.execute("read", {"path": "./docs//design.md"})["content"] == "# Design\n"
    assert cap.execute("read", {"path": ".gitmodules"})["content"] == "[submodule]\n"
    assert cap.execute("read", {"path": "notes.git"})["content"] == "not metadata\n"
    names = {e["name"] for e in cap.execute("list", {"path": "."})["entries"]}
    assert {"sub", "docs", ".gitmodules", "notes.git"} <= names
    assert {e["name"] for e in cap.execute("list", {"path": "docs"})["entries"]} == {"design.md"}
    with pytest.raises(CapabilityError, match="not a file"):
        cap.execute("read", {"path": "missing.txt"})
    with pytest.raises(CapabilityError, match="not a directory"):
        cap.execute("list", {"path": "docs/design.md"})
    with pytest.raises(CapabilityError, match="path escapes sandbox"):
        cap.execute("read", {"path": "../outside/secret.txt"})
    with pytest.raises(CapabilityError, match="not a text file"):
        (sb / "blob.bin").write_bytes(b"\x00\x01\x02\xff")
        cap.execute("read", {"path": "blob.bin"})


def test_read_list_fail_closed_without_descriptor_primitives(tmp_path, monkeypatch):
    """Where the descriptor primitives are unavailable the capability
    refuses instead of degrading to name-based I/O."""
    sb = _sandbox(tmp_path)
    cap = FilesystemReadCapability(sb)
    monkeypatch.setattr(dirfs, "SECURE_DIR_FD", False)
    with pytest.raises(CapabilityError, match="secure directory-relative"):
        cap.execute("read", {"path": "sub/inner.txt"})
    with pytest.raises(CapabilityError, match="secure directory-relative"):
        cap.execute("list", {"path": "sub"})


def test_descriptor_walk_pins_each_component(tmp_path):
    """White-box: the walk opens one component per descriptor, no-follow, so
    no step re-enters the path namespace by name."""
    from arion.capabilities.dirfs import open_contained_directory

    sb = _sandbox(tmp_path)
    fd = open_contained_directory(sb, ("sub",))
    try:
        assert stat_mod.S_ISDIR(os.fstat(fd).st_mode)
        names = os.listdir(fd)
        assert names == ["inner.txt"]
    finally:
        os.close(fd)
