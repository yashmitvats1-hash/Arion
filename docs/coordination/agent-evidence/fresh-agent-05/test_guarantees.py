"""Fresh-05 durability guarantee probes — canonical SHA 5c505a4.

These refine the Tier-1 / Tier-2 guarantee definitions to be precise about
what O_APPEND and the write staging+publish path actually guarantee, per
Issue #78 §2.11: "Define the actual guarantee rather than overclaiming."

Key distinction:
- WRITE: target NAME is atomic (staging file fully written, then atomic
  os.link/os.rename publish). A crash mid-write_all leaves a partial
  STAGING file, but the target is never touched -> target is not torn.
- APPEND: each os.write call is position-atomic (O_APPEND), but
  write_all is a MULTI-CALL loop writing directly to the target. A crash
  mid-loop leaves a TORN APPEND in the target: prior content + partial
  appended buffer. Whole-operation atomicity is NOT guaranteed.

Run from /tmp/arion-canonical with PYTHONPATH=/tmp/arion-canonical.
"""

from __future__ import annotations

import os
import sys
import subprocess
import textwrap
from pathlib import Path

import pytest

from arion.capabilities.write import FilesystemWriteCapability
from arion.capabilities.append import FilesystemAppendCapability


def _sandbox(tmp_path: Path) -> Path:
    sb = tmp_path / "sandbox"
    sb.mkdir()
    return sb


# --------------------------------------------------------------------------- #
# WRITE: target-name atomicity (Tier-1 for the target name)
# --------------------------------------------------------------------------- #

def test_write_target_atomic_crash_mid_staging(tmp_path):
    """WRITE-ATOM-01: a crash during write_all (staging) must NOT touch the
    target. The target name is atomic: it either has old content or new
    content, never a mix. Partial staging content is never published.

    Deterministic probe: monkeypatch write_all to write only part of the
    buffer, then os._exit(0) — simulating a crash mid-write before publish.
    The target must remain unchanged (old content intact, new content absent).
    """
    sandbox = _sandbox(tmp_path)
    target = sandbox / "doc.txt"
    target.write_text("OLD_CONTENT", encoding="utf-8")

    child = subprocess.run(
        [sys.executable, "-c", textwrap.dedent("""
            import os, sys, textwrap
            from arion.capabilities import dirfs
            from arion.capabilities.write import FilesystemWriteCapability

            # Monkeypatch write_all: write only the first 4 bytes, then crash.
            _real_write_all = dirfs.write_all
            def partial_then_crash(fd, data):
                os.write(fd, data[:4])  # partial staging content
                os._exit(0)  # crash BEFORE publish
            dirfs.write_all = partial_then_crash

            sandbox = sys.argv[1]
            cap = FilesystemWriteCapability(sandbox)
            cap.execute("write", {
                "path": "doc.txt", "content": "NEW_CONTENT", "overwrite": True,
            })
        """), str(sandbox)],
        capture_output=True, text=True, cwd="/tmp/arion-canonical",
        env={**os.environ, "PYTHONPATH": "/tmp/arion-canonical"},
    )
    assert child.returncode == 0  # os._exit(0)

    # The target must NOT have been touched: staging was partial and never
    # published. Target still has OLD_CONTENT.
    assert target.read_text(encoding="utf-8") == "OLD_CONTENT", (
        "WRITE-ATOM-01 FAIL: target was modified by a partial staging write "
        "before crash. The target name is NOT atomic."
    )


def test_write_target_atomic_no_overwrite_crash_mid_staging(tmp_path):
    """WRITE-ATOM-02: same as above but with overwrite=False and a non-existent
    target. A crash mid-staging must leave the target ABSENT (not partially
    created). The name is atomic: absent before, absent after crash.
    """
    sandbox = _sandbox(tmp_path)
    target = sandbox / "new.txt"

    child = subprocess.run(
        [sys.executable, "-c", textwrap.dedent("""
            import os, sys
            from arion.capabilities import dirfs
            from arion.capabilities.write import FilesystemWriteCapability
            def partial_then_crash(fd, data):
                os.write(fd, data[:4])
                os._exit(0)
            dirfs.write_all = partial_then_crash
            sandbox = sys.argv[1]
            cap = FilesystemWriteCapability(sandbox)
            cap.execute("write", {
                "path": "new.txt", "content": "FRESH", "overwrite": False,
            })
        """), str(sandbox)],
        capture_output=True, text=True, cwd="/tmp/arion-canonical",
        env={**os.environ, "PYTHONPATH": "/tmp/arion-canonical"},
    )
    assert child.returncode == 0

    # Target must not exist — partial staging never published.
    assert not target.exists(), (
        "WRITE-ATOM-02 FAIL: target was created by a partial staging write "
        "before crash. The name is NOT atomic (absent -> partial)."
    )


# --------------------------------------------------------------------------- #
# APPEND: whole-operation atomicity is NOT guaranteed (torn append possible)
# --------------------------------------------------------------------------- #

def test_append_torn_on_crash_mid_write_all(tmp_path):
    """APPEND-ATOM-01: a crash during write_all leaves a TORN APPEND in the
    target. O_APPEND makes each os.write position-atomic, but write_all is
    a multi-call loop writing DIRECTLY to the target. A crash mid-loop
    writes some bytes and not others -> prior content + partial appended
    buffer.

    Deterministic probe: monkeypatch write_all to write only part of the
    buffer, then os._exit(0). The target will have prior content + partial
    append — a torn append. This proves whole-operation atomicity is NOT
    guaranteed for append.
    """
    sandbox = _sandbox(tmp_path)
    target = sandbox / "notes.txt"
    target.write_text("PRIOR", encoding="utf-8")
    full_append = "APPENDED_BUFFER"  # 16 bytes

    child = subprocess.run(
        [sys.executable, "-c", textwrap.dedent("""
            import os, sys
            from arion.capabilities import dirfs
            from arion.capabilities.append import FilesystemAppendCapability
            def partial_then_crash(fd, data):
                os.write(fd, data[:8])  # write only first 8 bytes, then crash
                os._exit(0)
            dirfs.write_all = partial_then_crash
            sandbox = sys.argv[1]
            cap = FilesystemAppendCapability(sandbox)
            cap.execute("append", {
                "path": "notes.txt", "content": "APPENDED_BUFFER", "create": False,
            })
        """), str(sandbox)],
        capture_output=True, text=True, cwd="/tmp/arion-canonical",
        env={**os.environ, "PYTHONPATH": "/tmp/arion-canonical"},
    )
    assert child.returncode == 0

    data = target.read_bytes()
    # Prior content preserved (append never clobbers) — but appended buffer
    # is TEARING: only 8 of 16 bytes present.
    assert data.startswith(b"PRIOR"), "APPEND-ATOM-01: prior content lost"
    appended = data[5:]
    assert appended != b"APPENDED_BUFFER", (
        "APPEND-ATOM-01 UNEXPECTED: full append present after crash — "
        "the probe did not tear the append. Check the monkeypatch."
    )
    # The torn state: partial appended buffer.
    assert len(appended) < len(full_append), (
        "APPEND-ATOM-01: expected a torn (partial) append after crash, "
        "but the full buffer was present. Whole-operation atomicity may "
        "hold in this environment — re-examine."
    )
    print(f"  [APPEND-ATOM-01] torn append confirmed: {appended!r} "
          f"(expected full: {full_append!r})")


def test_append_per_write_position_atomic(tmp_path):
    """APPEND-ATOM-02 (positive control): each individual os.write call is
    position-atomic under O_APPEND. A completed append preserves prior
    content and adds the full buffer — no tearing on the SUCCESS path.

    This confirms the per-write guarantee (O_APPEND) while the crash probe
    (APPEND-ATOM-01) confirms the whole-operation gap.
    """
    sandbox = _sandbox(tmp_path)
    target = sandbox / "notes.txt"
    target.write_text("PRIOR", encoding="utf-8")

    cap = FilesystemAppendCapability(sandbox)
    cap.execute("append", {
        "path": "notes.txt", "content": "APPENDED_BUFFER", "create": False,
    })

    assert target.read_text(encoding="utf-8") == "PRIORAPPENDED_BUFFER"


# --------------------------------------------------------------------------- #
# Summary: precise guarantee definitions
# --------------------------------------------------------------------------- #

def test_guarantee_definitions_summary(tmp_path):
    """SUMMARY: pin the precise guarantee definitions.

    WRITE: target-name atomic. Staging content may be partial on crash, but
    the target is never published partially. Target = old or new, never mix.

    APPEND: per-write position-atomic (O_APPEND), but whole-operation NOT
    atomic. Crash mid-write_all leaves a torn append (prior + partial).
    """
    # WRITE: crash mid-staging -> target untouched
    sandbox = _sandbox(tmp_path)
    wtarget = sandbox / "w.txt"
    wtarget.write_text("OLD", encoding="utf-8")
    child = subprocess.run(
        [sys.executable, "-c", textwrap.dedent("""
            import os, sys
            from arion.capabilities import dirfs
            from arion.capabilities.write import FilesystemWriteCapability
            def crash(fd, data):
                os.write(fd, data[:1])
                os._exit(0)
            dirfs.write_all = crash
            cap = FilesystemWriteCapability(sys.argv[1])
            cap.execute("write", {"path": "w.txt", "content": "NEW", "overwrite": True})
        """), str(sandbox)],
        capture_output=True, text=True, cwd="/tmp/arion-canonical",
        env={**os.environ, "PYTHONPATH": "/tmp/arion-canonical"},
    )
    assert wtarget.read_text(encoding="utf-8") == "OLD", (
        "WRITE guarantee: target must be atomic (old content preserved on "
        "crash mid-staging)"
    )

    # APPEND: crash mid-write_all -> torn append
    atarget = sandbox / "a.txt"
    atarget.write_text("PRIOR", encoding="utf-8")
    child = subprocess.run(
        [sys.executable, "-c", textwrap.dedent("""
            import os, sys
            from arion.capabilities import dirfs
            from arion.capabilities.append import FilesystemAppendCapability
            def crash(fd, data):
                os.write(fd, data[:2])
                os._exit(0)
            dirfs.write_all = crash
            cap = FilesystemAppendCapability(sys.argv[1])
            cap.execute("append", {"path": "a.txt", "content": "LONGBUFFER", "create": False})
        """), str(sandbox)],
        capture_output=True, text=True, cwd="/tmp/arion-canonical",
        env={**os.environ, "PYTHONPATH": "/tmp/arion-canonical"},
    )
    adata = atarget.read_bytes()
    assert adata.startswith(b"PRIOR"), "APPEND guarantee: prior content preserved"
    assert adata != b"PRIORLONGBUFFER", (
        "APPEND guarantee: whole-operation atomicity NOT expected — "
        "torn append after crash mid-write_all"
    )
    print(f"  [SUMMARY] append torn state: {adata!r} (full would be {b'PRIORLONGBUFFER'!r})")
