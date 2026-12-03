"""Issue #22 residual-risk item 3: cleanup isolation - what is ENFORCED.

The sixth-pass report documented the tomb-name unlink window in
``dirfs.unlink_if_identity`` as safe under a "separate uid / 0700 ownership"
assumption.  That assumption was wrong in one direction and unenforced in the
other:

* mode 0700 excludes OTHER UIDs only; it does not isolate a second process
  running under the SAME UID (the actor this boundary already treats as
  in-model);
* nothing in the code checked the ownership of the directory at all, so the
  "assumption" was documentation, not a control.

This module pins the corrected position:

ENFORCED (code, on every mutating walk - root, intermediates, parent):
  a directory that other principals can write to is REFUSED, unless it is a
  sticky directory owned by this effective UID.  ``dirfs`` creates
  directories with mode 0755, which satisfies the check.

NOT ENFORCED (and not claimed): isolation from a concurrent same-UID
  process.  The tomb-name window is pinned below as a residual with the
  precise reason it grants that actor nothing new: it can only remove an
  entry in a directory it can already write to, and it can already unlink
  any entry there directly.

SCOPE: read/list do NOT require the check - they never create, rename or
  unlink an entry, so directory writability cannot redirect them; their
  guarantee is the no-follow descriptor walk.
"""

from __future__ import annotations

import os
import stat as stat_mod
from pathlib import Path

import pytest

from arion.capabilities import dirfs
from arion.capabilities.append import FilesystemAppendCapability
from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.git import GitLogCapability
from arion.capabilities.registry import CapabilityError
from arion.capabilities.write import FilesystemWriteCapability


def _sandbox(tmp_path: Path) -> Path:
    sb = tmp_path / "sandbox"
    sb.mkdir()
    return sb


# --------------------------------------------------------------------------
# the enforced directory-ownership property
# --------------------------------------------------------------------------


@pytest.mark.parametrize("mode", [0o775, 0o777, 0o757, 0o770])
def test_mutating_walk_refuses_directory_writable_by_other_principals(tmp_path, mode):
    sb = _sandbox(tmp_path)
    os.chmod(sb, mode)
    wcap = FilesystemWriteCapability(sb)
    acap = FilesystemAppendCapability(sb)
    with pytest.raises(CapabilityError, match="writable by other principals"):
        wcap.execute("write", {"path": "out.txt", "content": "x"})
    with pytest.raises(CapabilityError, match="writable by other principals"):
        acap.execute("append", {"path": "journal.txt", "content": "x", "create": True})
    assert not (sb / "out.txt").exists()
    assert not (sb / "journal.txt").exists()


def test_sticky_directory_owned_by_this_uid_is_allowed(tmp_path):
    """A sticky directory (like /tmp) prevents other principals from
    renaming or unlinking entries they do not own - the only substitution
    the name-based tomb-unlink window could be abused for."""
    sb = _sandbox(tmp_path)
    os.chmod(sb, 0o1777)
    wcap = FilesystemWriteCapability(sb)
    obs = wcap.execute("write", {"path": "out.txt", "content": "x"})
    assert obs["written"] is True
    assert (sb / "out.txt").read_text(encoding="utf-8") == "x"


def test_plain_0755_directory_is_allowed(tmp_path):
    """Positive control: the mode dirfs itself creates passes the check."""
    sb = _sandbox(tmp_path)
    os.chmod(sb, 0o755)
    wcap = FilesystemWriteCapability(sb)
    assert wcap.execute("write", {"path": "out.txt", "content": "x"})["written"] is True


def test_world_writable_intermediate_component_is_refused(tmp_path):
    """The check covers every directory on the walk, not only the parent."""
    sb = _sandbox(tmp_path)
    os.chmod(sb, 0o755)
    (sb / "sub").mkdir()
    os.chmod(sb / "sub", 0o777)
    wcap = FilesystemWriteCapability(sb)
    with pytest.raises(CapabilityError, match="writable by other principals"):
        wcap.execute("write", {"path": "sub/out.txt", "content": "x"})
    assert not (sb / "sub" / "out.txt").exists()


def test_world_writable_root_is_refused_even_for_nested_targets(tmp_path):
    sb = _sandbox(tmp_path)
    (sb / "sub").mkdir()
    os.chmod(sb / "sub", 0o755)
    os.chmod(sb, 0o777)
    wcap = FilesystemWriteCapability(sb)
    with pytest.raises(CapabilityError, match="writable by other principals"):
        wcap.execute("write", {"path": "sub/out.txt", "content": "x"})


def test_directories_created_by_dirfs_satisfy_the_check(tmp_path):
    sb = _sandbox(tmp_path)
    os.chmod(sb, 0o755)
    wcap = FilesystemWriteCapability(sb)
    assert wcap.execute("write", {"path": "a/b/c/out.txt", "content": "x"})["written"] is True
    for rel in ("a", "a/b", "a/b/c"):
        mode = stat_mod.S_IMODE(os.stat(sb / rel).st_mode)
        assert not (mode & (stat_mod.S_IWGRP | stat_mod.S_IWOTH)), (rel, oct(mode))
        assert mode == 0o755, (rel, oct(mode))


def test_read_and_list_do_not_require_directory_isolation(tmp_path):
    """Scope pin: the isolation check guards MUTATIONS only.  A read never
    creates, renames or unlinks an entry, so directory writability cannot
    redirect it - the no-follow descriptor walk is the guarantee."""
    sb = _sandbox(tmp_path)
    (sb / "note.txt").write_text("hello", encoding="utf-8")
    os.chmod(sb, 0o777)
    cap = FilesystemReadCapability(sb)
    assert cap.execute("read", {"path": "note.txt"})["content"] == "hello"
    assert {e["name"] for e in cap.execute("list", {"path": "."})["entries"]} == {"note.txt"}


def test_git_log_is_read_only_and_does_not_require_directory_isolation(tmp_path):
    """Same scope pin for the other read-only capability that uses the
    descriptor walk: ``git.log`` reads history in a group/other-writable
    repository (it mutates nothing), while a write in the same directory is
    refused."""
    sb = _sandbox(tmp_path)
    git = sb / ".git"
    (git / "logs").mkdir(parents=True)
    (git / "refs" / "heads").mkdir(parents=True)
    (git / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
    (git / "logs" / "HEAD").write_text(
        "0" * 40 + " " + "a" * 40 + " Dev <dev@example.invalid> 1700000000 +0000\tcommit: init\n",
        encoding="utf-8",
    )
    (git / "refs" / "heads" / "main").write_text("a" * 40 + "\n", encoding="utf-8")
    os.chmod(sb, 0o777)
    gcap = GitLogCapability(sb)
    assert gcap.execute("log", {"repo": "."})["commits"]
    wcap = FilesystemWriteCapability(sb)
    with pytest.raises(CapabilityError, match="writable by other principals"):
        wcap.execute("write", {"path": "out.txt", "content": "x"})


# --------------------------------------------------------------------------
# the residual tomb-name window, pinned deterministically
# --------------------------------------------------------------------------


def test_tomb_name_substitution_window_is_pinned_and_grants_nothing_new(tmp_path):
    """Deterministic interposition between identity verification and unlink.

    The attacker (a process that can write to the parent directory) moves
    our taken entry aside and renames an innocent entry onto the tomb name;
    our name-based unlink then removes that entry.  What the test pins:

    * the window exists (it is NOT claimed away);
    * it is confined to the held parent directory;
    * OUR created inode is never destroyed by it;
    * the actor could have unlinked the same entry directly - it already
      had write access to the directory.  No new capability is granted.
    """
    parent = _sandbox(tmp_path)
    parent_fd = os.open(str(parent), os.O_RDONLY | os.O_DIRECTORY)
    try:
        fd, staging = dirfs.open_staging(parent_fd, "leaf.txt")
        identity = dirfs.file_identity(fd)   # descriptor stays OPEN: pins the inode
        (parent / "innocent.txt").write_text("INNOCENT", encoding="utf-8")

        real_unlink = os.unlink
        calls: list[str] = []

        def attack_then_unlink(name, *args, **kwargs):
            # The window is exactly here: identity verification has already
            # returned, and the name-based unlink has not run yet.
            if (isinstance(name, str) and name.endswith(".arion-unlink-tmp")
                    and not calls):
                calls.append(name)
                os.rename(name, "attacker-moved",
                          src_dir_fd=parent_fd, dst_dir_fd=parent_fd)
                os.rename("innocent.txt", name,
                          src_dir_fd=parent_fd, dst_dir_fd=parent_fd)
            return real_unlink(name, *args, **kwargs)

        os.unlink = attack_then_unlink  # type: ignore[assignment]
        try:
            removed = dirfs.unlink_if_identity(parent_fd, staging, identity)
        finally:
            os.unlink = real_unlink  # type: ignore[assignment]

        assert calls, "the interposition never reached the verify->unlink window"
        assert removed is True  # our unlink ran (on the substituted name)
        # the innocent entry was removed by our unlink: the window is real
        assert not (parent / "innocent.txt").exists()
        assert not any(n.endswith(".arion-unlink-tmp") for n in os.listdir(parent_fd))
        # OUR inode survives (moved by the attacker, never destroyed by us)
        assert "attacker-moved" in os.listdir(parent_fd)
        st = os.stat("attacker-moved", dir_fd=parent_fd, follow_symlinks=False)
        assert (st.st_dev, st.st_ino) == identity
        os.close(fd)
    finally:
        os.close(parent_fd)


def test_uncertain_entry_is_restored_never_unlinked(tmp_path):
    """The take/verify/restore contract that bounds the window: an entry
    substituted at the STAGING name is taken, found not to be ours, and put
    back no-replace.  It is never unlinked at its own name."""
    parent = _sandbox(tmp_path)
    parent_fd = os.open(str(parent), os.O_RDONLY | os.O_DIRECTORY)
    try:
        fd, staging = dirfs.open_staging(parent_fd, "leaf.txt")
        identity = dirfs.file_identity(fd)
        # The descriptor stays OPEN: an open descriptor pins the inode, so the
        # recorded (st_dev, st_ino) can never be freed and reused by an
        # innocent file.  (Closing it first would let the attacker's new file
        # inherit the same inode number and defeat the gate.)
        os.unlink(staging, dir_fd=parent_fd)
        (parent / staging).write_text("ATTACKER", encoding="utf-8")
        assert dirfs.unlink_if_identity(parent_fd, staging, identity) is False
        assert (parent / staging).read_text(encoding="utf-8") == "ATTACKER"
        os.close(fd)
    finally:
        os.close(parent_fd)


def test_identity_gate_requires_a_held_descriptor(tmp_path):
    """Why the descriptor must stay open: once it is closed, the inode
    number can be reused, and a stale identity would authorise the unlink
    of an innocent file.  This pins the rule the production callers obey
    (write.py / append.py hold the staging descriptor until after cleanup).
    """
    parent = _sandbox(tmp_path)
    parent_fd = os.open(str(parent), os.O_RDONLY | os.O_DIRECTORY)
    try:
        fd, staging = dirfs.open_staging(parent_fd, "leaf.txt")
        identity = dirfs.file_identity(fd)
        os.close(fd)                       # released: the inode may be reused
        os.unlink(staging, dir_fd=parent_fd)
        (parent / staging).write_text("ATTACKER", encoding="utf-8")
        reused = dirfs.name_identity(parent_fd, staging) == identity
        if not reused:
            pytest.skip("filesystem did not reuse the inode number on this run")
        # With a stale identity the gate cannot distinguish the entries: this
        # is the reason the held descriptor is part of the contract.
        assert dirfs.unlink_if_identity(parent_fd, staging, identity) is True
    finally:
        os.close(parent_fd)


def test_require_isolated_directory_fails_closed_when_unverifiable():
    """If the directory's mode cannot be read, the check refuses (it never
    assumes isolation)."""
    with pytest.raises(CapabilityError, match="cannot verify directory isolation"):
        dirfs.require_isolated_directory(-1, what="probe")
