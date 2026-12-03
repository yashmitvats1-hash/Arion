"""Issue #22 residual-risk item 2: Git-metadata ALIASES.

Exact-``.git`` component filtering does not solve every alias problem.  This
module pins what is now closed, what is refused by a different mechanism, and
what the boundary still does not claim:

CLOSED by case-folding the component rule (platform-independent):
  ``.Git`` / ``.GIT`` on a case-insensitive filesystem ARE ``.git``.  The
  rule now compares case-folded on every platform, at the cost of
  deliberately over-refusing a directory literally named ``.Git`` on a
  case-sensitive filesystem.

CLOSED by refusing multi-link regular files in ``filesystem.read``:
  a hard link to ``.git/config`` carries no ``.git`` component.

CLOSED by the descriptor walk (no-follow at every position):
  symlink aliases into ``.git`` - leaf or component.

ALREADY REFUSED (pinned here for the generic side):
  a worktree-style ``.git`` pointer FILE is never dereferenced by the
  generic capabilities or by ``git.log``.

NOT CLAIMED:
  "the generic capabilities can never return bytes that once were Git
  metadata".  A same-user actor who can read ``.git`` can copy its bytes
  into an ordinary single-link in-sandbox file; that file is ordinary
  in-sandbox content, and refusing it would be content classification, not
  containment.  The boundary is path components and inode aliasing.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from arion.capabilities.dirfs import has_git_metadata_component
from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.git import GitLogCapability
from arion.capabilities.registry import CapabilityError
from arion.capabilities.search import FilesystemSearchCapability


def _repo(tmp_path: Path) -> Path:
    """A sandbox with a real (hand-built) .git directory."""
    sb = tmp_path / "repo"
    (sb / ".git" / "logs").mkdir(parents=True)
    (sb / ".git" / "refs" / "heads").mkdir(parents=True)
    (sb / ".git" / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
    (sb / ".git" / "config").write_text("[core]\n\tsecret = METADATA_SECRET\n", encoding="utf-8")
    (sb / ".git" / "logs" / "HEAD").write_text(
        "0" * 40 + " " + "a" * 40 + " Dev <dev@example.invalid> 1700000000 +0000\tcommit: init\n",
        encoding="utf-8",
    )
    (sb / ".git" / "refs" / "heads" / "main").write_text("a" * 40 + "\n", encoding="utf-8")
    (sb / "README.md").write_text("# repo\n", encoding="utf-8")
    return sb


def _outside_metadata(tmp_path: Path) -> Path:
    outside = tmp_path / "outside-metadata"
    (outside / "logs").mkdir(parents=True)
    (outside / "HEAD").write_text("ref: refs/heads/private\n", encoding="utf-8")
    (outside / "config").write_text("[core]\n\tsecret = OUTSIDE_METADATA_SECRET\n", encoding="utf-8")
    (outside / "logs" / "HEAD").write_text(
        "0" * 40 + " " + "1" * 40 + " X <x@example.invalid> 1700000000 +0000\tOUTSIDE_SECRET\n",
        encoding="utf-8",
    )
    return outside


# --------------------------------------------------------------------------
# case-folded component rule
# --------------------------------------------------------------------------


@pytest.mark.parametrize("name", [".git", ".Git", ".GIT", ".gIt"])
def test_case_variant_component_is_metadata(name):
    from arion.capabilities.dirfs import is_git_metadata_component

    assert is_git_metadata_component(name) is True
    assert has_git_metadata_component(("a", name, "config")) is True


@pytest.mark.parametrize("name", [".gitmodules", "notes.git", "git", "gitignore", ".gitignore", "x.Git.txt"])
def test_ordinary_names_are_not_metadata(name):
    from arion.capabilities.dirfs import is_git_metadata_component

    assert is_git_metadata_component(name) is False
    assert has_git_metadata_component(("a", name)) is False


@pytest.mark.parametrize("variant", [".Git", ".GIT"])
def test_case_variant_git_path_refused_by_generic_capabilities(tmp_path, variant):
    """On a case-insensitive filesystem ``variant`` IS ``.git``; the rule is
    now correct there because it is case-folded everywhere.  On Linux this is
    a deliberate over-refusal of a name Git itself does not treat as
    metadata."""
    sb = _repo(tmp_path)
    (sb / variant).mkdir()
    (sb / variant / "config").write_text("[core]\n\tsecret = METADATA_SECRET\n", encoding="utf-8")
    cap = FilesystemReadCapability(sb)
    search = FilesystemSearchCapability(sb)
    with pytest.raises(CapabilityError, match="Git metadata"):
        cap.execute("read", {"path": f"{variant}/config"})
    with pytest.raises(CapabilityError, match="Git metadata"):
        cap.execute("list", {"path": variant})
    with pytest.raises(Exception, match="Git metadata"):
        search.execute("search", {"pattern": "*", "directory": variant})
    # the entry is filtered from listings and searches of its PARENT
    names = {e["name"] for e in cap.execute("list", {"path": "."})["entries"]}
    assert variant not in names
    out = search.execute("search", {"pattern": "*", "directory": "."})
    assert all(variant not in r["path"] for r in out["results"])


# --------------------------------------------------------------------------
# hard-link aliases
# --------------------------------------------------------------------------


def test_hard_link_alias_to_git_config_is_refused(tmp_path):
    sb = _repo(tmp_path)
    os.link(sb / ".git" / "config", sb / "alias.txt")
    os.link(sb / ".git" / "config", sb / "docs-alias.txt") if (sb / "docs").exists() else None
    cap = FilesystemReadCapability(sb)
    with pytest.raises(CapabilityError, match="hard links") as excinfo:
        cap.execute("read", {"path": "alias.txt"})
    assert "METADATA_SECRET" not in str(excinfo.value)
    # the inode really is the metadata file (the test is not vacuous)
    assert (sb / "alias.txt").read_text(encoding="utf-8").startswith("[core]")
    # and the dedicated capability still reads metadata by descriptor
    gcap = GitLogCapability(sb)
    assert gcap.execute("log", {"repo": "."})["commits"]


def test_hard_link_alias_to_outside_file_is_refused(tmp_path):
    """The same rule closes a hard link to a file OUTSIDE the sandbox: an
    inode alias no path check can attribute to its other name."""
    sb = _repo(tmp_path)
    outside = _outside_metadata(tmp_path)
    os.link(outside / "config", sb / "outside-alias.txt")
    cap = FilesystemReadCapability(sb)
    with pytest.raises(CapabilityError, match="hard links"):
        cap.execute("read", {"path": "outside-alias.txt"})


def test_copied_metadata_bytes_are_ordinary_content_not_claimed(tmp_path):
    """Boundary pin (what is NOT claimed): a single-link in-sandbox COPY of
    metadata bytes is ordinary content.  The boundary is path components and
    inode aliasing, not content classification."""
    sb = _repo(tmp_path)
    (sb / "copy.txt").write_text(
        (sb / ".git" / "config").read_text(encoding="utf-8"), encoding="utf-8",
    )
    cap = FilesystemReadCapability(sb)
    assert "METADATA_SECRET" in cap.execute("read", {"path": "copy.txt"})["content"]


# --------------------------------------------------------------------------
# symlink aliases (now refused by the descriptor walk itself)
# --------------------------------------------------------------------------


def test_symlink_alias_into_git_is_refused_leaf_and_component(tmp_path):
    sb = _repo(tmp_path)
    os.symlink(sb / ".git" / "config", sb / "alias.txt")
    (sb / "docs").mkdir()
    os.symlink(sb / ".git", sb / "docs" / "gitlink", target_is_directory=True)
    cap = FilesystemReadCapability(sb)
    with pytest.raises(CapabilityError, match="Git metadata"):
        cap.execute("read", {"path": "alias.txt"})
    with pytest.raises(CapabilityError, match="Git metadata"):
        cap.execute("read", {"path": "docs/gitlink/config"})
    with pytest.raises(CapabilityError, match="Git metadata"):
        cap.execute("list", {"path": "docs/gitlink"})
    search = FilesystemSearchCapability(sb)
    out = search.execute("search", {"pattern": "*", "directory": "."})
    assert all("gitlink" not in r["path"] for r in out["results"])


def test_symlink_alias_to_outside_metadata_is_refused(tmp_path):
    sb = _repo(tmp_path)
    outside = _outside_metadata(tmp_path)
    os.symlink(outside, sb / "meta", target_is_directory=True)
    cap = FilesystemReadCapability(sb)
    with pytest.raises(CapabilityError, match="path escapes sandbox"):
        cap.execute("read", {"path": "meta/config"})
    with pytest.raises(CapabilityError, match="path escapes sandbox"):
        cap.execute("list", {"path": "meta"})
    # git.log reads the GENUINE in-sandbox .git and never the alias: no
    # outside metadata appears in its result.
    gcap = GitLogCapability(sb)
    out = gcap.execute("log", {"repo": "."})
    assert out["commits"]
    assert "OUTSIDE" not in str(out)


# --------------------------------------------------------------------------
# worktree metadata
# --------------------------------------------------------------------------


def test_worktree_gitdir_pointer_is_refused_by_generic_and_git_capabilities(tmp_path):
    outside = _outside_metadata(tmp_path)
    sb = tmp_path / "worktree"
    sb.mkdir()
    (sb / ".git").write_text(f"gitdir: {outside}\n", encoding="utf-8")
    (sb / "README.md").write_text("# wt\n", encoding="utf-8")
    cap = FilesystemReadCapability(sb)
    search = FilesystemSearchCapability(sb)
    # the pointer file itself is a .git component: never readable generically
    with pytest.raises(CapabilityError, match="Git metadata"):
        cap.execute("read", {"path": ".git"})
    # never listed
    assert ".git" not in {e["name"] for e in cap.execute("list", {"path": "."})["entries"]}
    # never searched
    with pytest.raises(Exception, match="Git metadata"):
        search.execute("search", {"pattern": "*", "directory": ".git"})
    # and the dedicated capability refuses the indirection instead of
    # dereferencing it (no outside metadata is returned)
    gcap = GitLogCapability(sb)
    for action in ("log", "branches"):
        with pytest.raises(CapabilityError) as excinfo:
            gcap.execute(action, {"repo": "."})
        assert "OUTSIDE" not in str(excinfo.value)
    assert (outside / "config").read_text(encoding="utf-8").endswith("OUTSIDE_METADATA_SECRET\n")


def test_git_metadata_is_reachable_only_through_git_log(tmp_path):
    """Positive control: a genuine .git directory is read by git.log and
    refused to the generic capabilities."""
    sb = _repo(tmp_path)
    cap = FilesystemReadCapability(sb)
    for rel in (".git/config", ".git/HEAD", ".git/logs/HEAD", ".git/refs/heads/main"):
        with pytest.raises(CapabilityError, match="Git metadata"):
            cap.execute("read", {"path": rel})
    with pytest.raises(CapabilityError, match="Git metadata"):
        cap.execute("list", {"path": ".git"})
    with pytest.raises(CapabilityError, match="Git metadata"):
        cap.execute("list", {"path": ".git/logs"})
    assert ".git" not in {e["name"] for e in cap.execute("list", {"path": "."})["entries"]}
    assert cap.execute("read", {"path": "README.md"})["content"] == "# repo\n"
    gcap = GitLogCapability(sb)
    assert gcap.execute("log", {"repo": "."})["commits"]
    assert {b["name"] for b in gcap.execute("branches", {"repo": "."})["branches"]} == {"main"}
