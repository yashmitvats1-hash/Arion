"""The second write-like capability: filesystem.append (ADR-020).

Appends plain text to a sandboxed, repo-relative file:

- NEVER clobbers: open-for-append only, existing content always preserved;
- refuses to create a missing file unless `create: true` is EXPLICIT
  (creation is a security-relevant parameter, fingerprinted in approvals);
- bounded appended content (hard cap, configurable);
- NO shell, NO subprocess, NO os.system - pure Path I/O;
- strict containment: the resolved path must stay inside the sandbox root
  (symlink escapes and ``../`` traversal are resolved away and rejected);
- directory-relative containment (F05/F06 second pass): the append runs
  through held directory descriptors (``dirfs``) - parent components are
  opened ``O_NOFOLLOW|O_DIRECTORY`` from the root, and the target itself is
  opened ``O_NOFOLLOW`` through the parent descriptor - so a component or
  leaf swapped for a symlink after validation is refused, never followed;
- deterministic verification contract: reports prior_size / appended_bytes /
  size so the engine can confirm the postcondition without another mutation.

The capability NEVER decides authorization. It enforces its own sandbox
containment only; whether an append may happen at all is decided by the
orchestration authorization layer (scope/boundary/risk/approval), never here.
"""

from __future__ import annotations

import os
import stat as stat_mod
from pathlib import Path
from typing import Any

from arion.capabilities import dirfs
from arion.capabilities.registry import ActionSpec, CapabilityError

_MAX_APPEND_BYTES = 1_000_000  # 1 MB content cap (hard default, configurable)


class FilesystemAppendCapability:
    """Append plain text inside a sandbox directory tree (single action)."""

    name = "filesystem.append"
    description = "Sandboxed plain-text append capability (ADR-020)."
    actions = [
        ActionSpec(
            name="append",
            description=(
                "Append text content to a repo-relative file inside the sandbox. "
                "Existing content is never modified; refuses to create a missing "
                "file unless create=true."
            ),
            required_scope="filesystem:write",
            risk="high",
            side_effects="mutating",
            reversible=False,
            idempotent=False,
            retry_safe=False,  # a failed append may have partially applied - never auto-retry
            resource_kind="filesystem:path",
            resource_param="path",
            param_schema={
                "path": {"type": "string", "required": True},
                "content": {"type": "string", "required": True},
                "create": {"type": "boolean", "required": False},
            },
            default_verification={"policy": "append_verified", "args": {}},
            # The author declares this policy authoritative evidence of the
            # effect (canonical outcome contract: a mutation is verified only
            # by a trusted effect policy or by independent evidence).
            trusted_verification=("append_verified",),
            security_relevant_params=["create"],
        ),
    ]

    def __init__(self, sandbox_root: str | Path, max_bytes: int = _MAX_APPEND_BYTES):
        self.sandbox_root = Path(sandbox_root).resolve()
        if not self.sandbox_root.is_dir():
            raise CapabilityError(f"sandbox root does not exist: {self.sandbox_root}")
        self._root_identity = dirfs.root_identity(self.sandbox_root)
        if max_bytes <= 0:
            raise CapabilityError("max_bytes must be positive")
        self.max_bytes = max_bytes

    def _resolve_inside(self, rel_path: str) -> Path:
        """Resolve a repo-relative path and enforce the sandbox boundary.

        `.resolve()` follows symlinks, so a link pointing outside the sandbox
        resolves to a path OUTSIDE the root and is rejected - symlink escapes
        fail closed (same pattern as read/write).
        """
        candidate = (self.sandbox_root / rel_path).resolve()
        try:
            candidate.relative_to(self.sandbox_root)
        except ValueError as exc:
            raise CapabilityError(f"path escapes sandbox: {rel_path!r}") from exc
        return candidate

    def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
        if action != "append":
            raise CapabilityError(f"unknown action {action!r} for {self.name}")
        return self._append(params)

    def _append(self, params: dict[str, Any]) -> dict[str, Any]:
        rel = params.get("path")
        if not isinstance(rel, str) or not rel:
            raise CapabilityError("'path' is required and must be a non-empty string")
        content = params.get("content")
        if not isinstance(content, str):
            raise CapabilityError("'content' is required and must be a string")

        data = content.encode("utf-8")
        if len(data) > self.max_bytes:
            raise CapabilityError(
                f"content too large: {len(data)} bytes exceeds the {self.max_bytes} byte cap"
            )
        create = bool(params.get("create", False))

        # Symlink-safe containment check (unchanged messages are part of the
        # capability contract: "path escapes sandbox").  Actual I/O below
        # never re-enters the path namespace by name - it runs through held
        # directory descriptors (``dirfs``), so a path component or leaf
        # swapped for a symlink after this check is refused, never followed.
        target = self._resolve_inside(rel)
        if target.is_dir():
            raise CapabilityError(f"not a file: {rel!r}")
        if not target.exists():
            if not create:
                raise CapabilityError(
                    f"target does not exist and create was not requested: {rel!r}"
                )
        rel_parts = dirfs.normalize_rel_parts(rel)
        dirfs.refuse_git_metadata(rel_parts)
        dirfs.require_secure_primitives()
        parent_fd, leaf = dirfs.open_contained_parent(
            self.sandbox_root, rel_parts, create=create,
            root_identity=self._root_identity,
        )
        try:
            flags = os.O_WRONLY | os.O_APPEND | os.O_NOFOLLOW | os.O_NONBLOCK
            if create:
                flags |= os.O_CREAT
            try:
                # O_APPEND positions every write atomically at the end
                # (same semantics as open("ab")); O_NOFOLLOW refuses a
                # leaf swapped for a symlink instead of appending through
                # it.  O_NONBLOCK ensures a leaf swapped for a FIFO can
                # never block the engine (issue #23 fifth pass) - the
                # descriptor type check below then refuses it.  0o666
                # matches the historical open("ab") creation mode (umask
                # applies).
                fd = os.open(leaf, flags, 0o666, dir_fd=parent_fd)
            except FileNotFoundError as exc:
                raise CapabilityError(
                    f"target does not exist and create was not requested: {rel!r}"
                ) from exc
            except OSError as exc:
                raise CapabilityError(f"append failed: {exc}") from exc
            try:
                # Verify the opened DESCRIPTOR is a regular file: a FIFO
                # or directory substituted between the path check and the
                # open is refused, never appended through (issue #23).
                if not stat_mod.S_ISREG(os.fstat(fd).st_mode):
                    raise CapabilityError(
                        f"append target is not a regular file: {rel!r}"
                    )
                # Size BEFORE the append, taken from the held descriptor
                # (immune to name swaps between stat and open).
                prior_size = os.fstat(fd).st_size
                dirfs.write_all(fd, data)
            except OSError as exc:
                raise CapabilityError(f"append failed: {exc}") from exc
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
            "appended": True,
            "path": str(rel),
            "canonical_path": str(target),
            "prior_size": prior_size,
            "appended_bytes": len(data),
            "size": prior_size + len(data),
        }
