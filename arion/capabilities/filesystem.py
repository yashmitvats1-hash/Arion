"""Constrained, read-only filesystem capability.

Security boundary (per architecture decision): this capability is read-only
and uses NO shell execution. All paths are resolved against the configured
sandbox root and must stay inside it.

Containment model (issue #22 residual-risk item 1, corrected):

- The AUTHORITATIVE I/O is DESCRIPTOR-RELATIVE, under the ``dirfs``
  pinned-root / no-follow boundary - the same boundary the mutating
  capabilities use.  Every directory component is opened from the previous
  descriptor with ``O_NOFOLLOW | O_DIRECTORY``, and the leaf is opened
  ``O_NOFOLLOW`` relative to the held parent descriptor.  A path component
  or leaf swapped for a symlink after validation is therefore REFUSED,
  never followed: there is no check-then-use window left in which a
  concurrent same-user process can redirect a read or a listing outside
  the sandbox.
- The earlier ``Path.resolve`` containment check is retained only as an
  early diagnostic that preserves the historical error messages.  It is
  NOT the security boundary and is never the basis for the open.
- Symlinks are never followed at any position (component or leaf), even
  when the target is inside the sandbox.  Following them would reintroduce
  name-based indirection; the refusal is the same rule the mutating
  capabilities already enforce.
- Hard-link aliases are refused: a regular file with ``st_nlink > 1`` is
  not readable through this capability.  A hard link carries no path
  component that any name check can inspect, so an inode alias to
  ``.git`` metadata - or to a file outside the sandbox - cannot be
  distinguished from an ordinary file by path.  Refusing multi-link files
  closes the class deterministically.  Cost (accepted): legitimately
  hard-linked files, and a file still linked to a crash-orphaned staging
  name, are listable but not readable here.
- Git metadata: any ``.git`` path component (case-folded) is refused for
  read/list - lexically, after resolution, and in the descriptor walk -
  and ``.git`` entries are filtered from listings.  Repository metadata is
  exposed only through the dedicated ``git.log`` capability.  Ordinary
  names (``.gitmodules``, ``*.git``) stay accessible.
- Platform: this capability needs ``O_NOFOLLOW``/``O_DIRECTORY`` and
  ``dir_fd`` support; where they are missing it FAILS CLOSED at operation
  time instead of degrading to name-based I/O (same contract as the
  mutating capabilities).

Mutating filesystem actions live in their OWN capabilities behind the same
boundary model (filesystem.write - ADR-019, filesystem.append - ADR-020).
Delete/move/glob/stat are explicitly NOT built yet.
"""

from __future__ import annotations

import os
import stat as stat_mod
from pathlib import Path, PurePosixPath
from typing import Any

from arion.capabilities import dirfs
from arion.capabilities.dirfs import (
    has_git_metadata_component,
    refuse_git_metadata_access,
)
from arion.capabilities.registry import ActionSpec, CapabilityError

_MAX_READ_BYTES = 1_000_000  # 1 MB per file, hard cap
_READ_CHUNK_BYTES = 65_536

# O_NONBLOCK: a leaf swapped for a FIFO must never block the engine at
# open(); the descriptor type check below then refuses it.  It has no
# effect on regular files.
_READ_OPEN_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC


def _read_bounded(fd: int, limit: int) -> bytes:
    """Read at most ``limit`` bytes from ``fd`` (never materializes more).

    Bounded independently of ``fstat``: a file that grows between the size
    check and the read still cannot push more than ``limit`` bytes into
    memory.
    """
    chunks: list[bytes] = []
    remaining = limit
    while remaining > 0:
        chunk = os.read(fd, min(_READ_CHUNK_BYTES, remaining))
        if not chunk:
            break
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


class FilesystemReadCapability:
    """Read-only access to a sandbox directory tree."""

    name = "filesystem.read"
    description = "Read-only, sandboxed filesystem access (read + list) for Arion tasks."
    actions = [
        ActionSpec(
            name="read",
            description="Read a text file from the sandbox (size-capped).",
            required_scope="filesystem:read",
            risk="low",
            side_effects="read_only",
            reversible=True,
            idempotent=True,
            retry_safe=True,
            resource_kind="filesystem:path",
            resource_param="path",
            param_schema={"path": {"type": "string", "required": True}},
            default_verification={"policy": "schema_keys", "args": {"keys": ["content"]}},
        ),
        ActionSpec(
            name="list",
            description="List entries of a directory inside the sandbox.",
            required_scope="filesystem:read",
            risk="low",
            side_effects="read_only",
            reversible=True,
            idempotent=True,
            retry_safe=True,
            resource_kind="filesystem:path",
            resource_param="path",
            param_schema={"path": {"type": "string", "required": True}},
            default_verification={"policy": "non_empty"},
        ),
    ]

    def __init__(self, sandbox_root: str | Path):
        self.sandbox_root = Path(sandbox_root).resolve()
        if not self.sandbox_root.is_dir():
            raise CapabilityError(f"sandbox root does not exist: {self.sandbox_root}")
        # Pin the authorized root's identity once (dirfs.root_identity):
        # every later operation re-opens the root by name and refuses a
        # different inode, so a root replaced or redirected through a
        # swapped ancestor is never silently re-anchored.
        self._root_identity = dirfs.root_identity(self.sandbox_root)

    def _resolve_inside(self, rel_path: str) -> Path:
        """Resolve a repo-relative path and enforce the sandbox boundary.

        DIAGNOSTIC ONLY (retained for the historical error contract).  The
        authoritative containment is the descriptor walk in ``_read`` /
        ``_list``; nothing is opened through the path this returns.
        """
        candidate = (self.sandbox_root / rel_path).resolve()
        try:
            candidate.relative_to(self.sandbox_root)
        except ValueError as exc:
            raise CapabilityError(f"path escapes sandbox: {rel_path!r}") from exc
        return candidate

    def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
        if action == "read":
            return self._read(params)
        if action == "list":
            return self._list(params)
        raise CapabilityError(f"unknown action {action!r} for {self.name}")

    def _read(self, params: dict[str, Any]) -> dict[str, Any]:
        rel = params.get("path")
        if not isinstance(rel, str) or not rel:
            raise CapabilityError("read requires string param 'path'")
        # F05: refuse Git metadata by lexical component AND by resolved
        # path (a symlink alias into .git resolves to a .git component).
        refuse_git_metadata_access(PurePosixPath(rel).parts, action="read")
        path = self._resolve_inside(rel)
        refuse_git_metadata_access(
            path.relative_to(self.sandbox_root).parts, action="read",
        )
        if not path.is_file():
            raise CapabilityError(f"not a file: {rel!r}")

        # ---- authoritative, race-free I/O: descriptor-relative ----
        parts = dirfs.normalize_rel_parts(rel)
        refuse_git_metadata_access(parts, action="read")
        try:
            parent_fd, leaf = dirfs.open_contained_parent(
                self.sandbox_root, parts, create=False,
                root_identity=self._root_identity,
                require_isolation=False,  # a read never mutates the directory
            )
        except dirfs.ComponentSymlinkError as exc:
            raise CapabilityError(
                f"refusing to read {rel!r} through a symlinked path component "
                f"({exc})"
            ) from exc
        try:
            try:
                fd = os.open(leaf, _READ_OPEN_FLAGS, dir_fd=parent_fd)
            except FileNotFoundError as exc:
                raise CapabilityError(f"not a file: {rel!r}") from exc
            except OSError as exc:
                if dirfs.is_symlink_at(parent_fd, leaf):
                    raise CapabilityError(
                        f"refusing to read {rel!r} through a symlink"
                    ) from exc
                raise CapabilityError(f"not a file: {rel!r}") from exc
            try:
                st = os.fstat(fd)
                if not stat_mod.S_ISREG(st.st_mode):
                    raise CapabilityError(f"not a file: {rel!r}")
                if st.st_nlink > 1:
                    raise CapabilityError(
                        f"refusing to read {rel!r}: the file has {st.st_nlink} "
                        "hard links, so it may alias Git metadata or a file "
                        "outside the sandbox (no path check can see an inode "
                        "alias)"
                    )
                size = st.st_size
                if size > _MAX_READ_BYTES:
                    raise CapabilityError(
                        f"file too large to read: {size} bytes > {_MAX_READ_BYTES}"
                    )
                data = _read_bounded(fd, _MAX_READ_BYTES)
                size = len(data)
                try:
                    content = data.decode("utf-8")
                except UnicodeDecodeError as exc:
                    raise CapabilityError(f"not a text file: {rel!r}") from exc
            finally:
                try:
                    os.close(fd)
                except OSError:
                    pass
        finally:
            try:
                os.close(parent_fd)
            except OSError:
                pass
        return {
            "action": "read",
            "capability": self.name,
            "path": rel,
            "size": size,
            "truncated": False,
            "content": content,
        }

    def _list(self, params: dict[str, Any]) -> dict[str, Any]:
        rel = params.get("path", ".")
        if not isinstance(rel, str):
            raise CapabilityError("list param 'path' must be a string")
        refuse_git_metadata_access(PurePosixPath(rel).parts, action="list")
        path = self._resolve_inside(rel)
        refuse_git_metadata_access(
            path.relative_to(self.sandbox_root).parts, action="list",
        )
        if not path.is_dir():
            raise CapabilityError(f"not a directory: {rel!r}")

        # ---- authoritative, race-free I/O: descriptor-relative ----
        parts = dirfs.normalize_rel_parts(rel)
        refuse_git_metadata_access(parts, action="list")
        try:
            dir_fd = dirfs.open_contained_directory(
                self.sandbox_root, parts, root_identity=self._root_identity,
            )
        except dirfs.ComponentSymlinkError as exc:
            raise CapabilityError(
                f"refusing to list {rel!r} through a symlinked path component "
                f"({exc})"
            ) from exc
        try:
            entries = []
            for name in sorted(os.listdir(dir_fd)):
                try:
                    if has_git_metadata_component((name,)):
                        continue  # .git metadata is never enumerated here
                    # lstat through the held descriptor: a symlink is
                    # reported as a symlink, never as its target's type
                    # (following it would leak the type of a file that may
                    # be outside the sandbox).
                    st = os.stat(name, dir_fd=dir_fd, follow_symlinks=False)
                except OSError:
                    continue  # unreadable entry: skip, do not fail the whole listing
                entries.append({
                    "name": name,
                    "is_dir": stat_mod.S_ISDIR(st.st_mode),
                })
        finally:
            try:
                os.close(dir_fd)
            except OSError:
                pass
        return {
            "action": "list",
            "capability": self.name,
            "path": rel,
            "entries": entries,
        }


# Simple path check used by permission policy evaluation
def is_within_sandbox(rel_path: str, sandbox_root: str | Path) -> bool:
    try:
        root = Path(sandbox_root).resolve()
        candidate = (root / rel_path).resolve()
        candidate.relative_to(root)
        return True
    except (ValueError, OSError):
        return False
