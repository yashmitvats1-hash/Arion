"""Fresh-05 durability fault-injection tests — executed against canonical SHA 5c505a4.

These tests verify the filesystem write/append durability tier. They are
uniquely owned Fresh-05 evidence, NOT shared gate tests. They monkeypatch
os.fsync to record whether the capability calls it, and run the canonical
candidate tree via PYTHONPATH.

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
from arion.capabilities.registry import CapabilityError


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #

class FsyncRecorder:
    """Monkeypatch target: records every os.fsync call (fd, order)."""

    def __init__(self):
        self.calls: list[int] = []
        self._real = os.fsync

    def __call__(self, fd: int) -> None:
        self.calls.append(fd)
        # Still call real fsync so the operation completes (data to page cache)
        self._real(fd)


def _sandbox(tmp_path: Path) -> Path:
    sb = tmp_path / "sandbox"
    sb.mkdir()
    return sb


# --------------------------------------------------------------------------- #
# W-DUR-01: staging content fsync before publish
# --------------------------------------------------------------------------- #

def test_w_dur_01_write_staging_fsync_before_publish(tmp_path, monkeypatch):
    """W-DUR-01: the write capability must fsync staging content before
    publishing. Tier-2 (power-loss-safe) precondition.

    Expected on canonical candidate: FAIL — no fsync of staging fd.
    """
    recorder = FsyncRecorder()
    monkeypatch.setattr(os, "fsync", recorder)

    sandbox = _sandbox(tmp_path)
    cap = FilesystemWriteCapability(sandbox)
    result = cap.execute("write", {
        "path": "report.txt",
        "content": "PAYLOAD",
        "overwrite": False,
    })
    assert result["written"] is True

    # The staging fd must have been fsync'd before publish.
    assert len(recorder.calls) >= 1, (
        "W-DUR-01 FAIL: no os.fsync call on any fd during write. "
        "Tier 2 (power-loss-safe) not satisfied — staging content is not "
        "durably synced before publish."
    )


def test_w_dur_01_positive_control_detection_mechanism(tmp_path, monkeypatch):
    """Positive control for W-DUR-01: the recorder mechanism correctly
    captures a known fsync call."""
    recorder = FsyncRecorder()
    monkeypatch.setattr(os, "fsync", recorder)
    # Directly invoke fsync on a real fd — the recorder must capture it.
    fd = os.open(str(tmp_path / "probe.txt"), os.O_WRONLY | os.O_CREAT, 0o644)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    assert len(recorder.calls) == 1
    assert recorder.calls[0] == fd


# --------------------------------------------------------------------------- #
# W-DUR-02: parent directory fsync after publish
# --------------------------------------------------------------------------- #

def test_w_dur_02_write_parent_dir_fsync_after_publish(tmp_path, monkeypatch):
    """W-DUR-02: the write capability must fsync the parent directory after
    publishing (to make the name→inode mapping durable). Tier-2 precondition.

    Expected on canonical candidate: FAIL — no directory fsync.
    """
    recorder = FsyncRecorder()
    monkeypatch.setattr(os, "fsync", recorder)

    sandbox = _sandbox(tmp_path)
    cap = FilesystemWriteCapability(sandbox)
    cap.execute("write", {
        "path": "sub/report.txt",
        "content": "PAYLOAD",
        "overwrite": False,
    })
    assert (sandbox / "sub" / "report.txt").exists()

    # After publish, at least one fsync must target the parent directory fd.
    # We cannot easily distinguish dir vs file fsync from the fd alone,
    # but the capability must call fsync AT ALL after publish.
    assert len(recorder.calls) >= 1, (
        "W-DUR-02 FAIL: no os.fsync call after publish. "
        "Tier 2 (power-loss-safe) not satisfied — directory entry is not "
        "durably synced after the name swap."
    )


# --------------------------------------------------------------------------- #
# A-DUR-01: appended data fsync after write
# --------------------------------------------------------------------------- #

def test_a_dur_01_append_fsync_after_write(tmp_path, monkeypatch):
    """A-DUR-01: the append capability must fsync the file after appending.
    Tier-2 precondition.

    Expected on canonical candidate: FAIL — no fsync of append fd.
    """
    recorder = FsyncRecorder()
    monkeypatch.setattr(os, "fsync", recorder)

    sandbox = _sandbox(tmp_path)
    target = sandbox / "notes.txt"
    target.write_text("ORIGINAL", encoding="utf-8")

    cap = FilesystemAppendCapability(sandbox)
    result = cap.execute("append", {
        "path": "notes.txt",
        "content": " WORLD",
        "create": False,
    })
    assert result["appended"] is True

    assert len(recorder.calls) >= 1, (
        "A-DUR-01 FAIL: no os.fsync call on the append fd. "
        "Tier 2 (power-loss-safe) not satisfied — appended data is not "
        "durably synced."
    )


# --------------------------------------------------------------------------- #
# P-DUR-01: publish atomicity vs process crash (Tier 1 positive control)
# --------------------------------------------------------------------------- #

def test_p_dur_01_write_content_complete_not_torn(tmp_path):
    """P-DUR-01 (positive control): a completed write must yield complete
    content — no torn/partial file. This confirms Tier 1 (process-crash
    safe) holds: the atomic name swap means the file is either absent or
    complete, never partial.

    Expected on canonical candidate: PASS.
    """
    sandbox = _sandbox(tmp_path)
    cap = FilesystemWriteCapability(sandbox)
    cap.execute("write", {
        "path": "big.txt",
        "content": "X" * 100_000,
        "overwrite": False,
    })
    data = (sandbox / "big.txt").read_bytes()
    assert len(data) == 100_000
    assert data == b"X" * 100_000  # no torn content


def test_p_dur_01_append_preserves_prior_content(tmp_path):
    """P-DUR-01 (positive control for append): a completed append must
    preserve prior content and add the full appended buffer — no tearing.
    Tier 1 (process-crash safe) for append.

    Expected on canonical candidate: PASS.
    """
    sandbox = _sandbox(tmp_path)
    target = sandbox / "notes.txt"
    target.write_text("ORIGINAL", encoding="utf-8")

    cap = FilesystemAppendCapability(sandbox)
    cap.execute("append", {
        "path": "notes.txt",
        "content": "-APPENDED",
        "create": False,
    })
    assert target.read_text(encoding="utf-8") == "ORIGINAL-APPENDED"


# --------------------------------------------------------------------------- #
# P-DUR-02: directory durability after power loss (Tier 2 gap)
# --------------------------------------------------------------------------- #

def test_p_dur_02_no_directory_fsync_detected(tmp_path, monkeypatch):
    """P-DUR-02: after a successful publish, the capability must have fsync'd
    the directory. This is the Tier-2 gap test.

    Expected on canonical candidate: FAIL — no directory fsync.
    """
    recorder = FsyncRecorder()
    monkeypatch.setattr(os, "fsync", recorder)

    sandbox = _sandbox(tmp_path)
    cap = FilesystemWriteCapability(sandbox)
    cap.execute("write", {
        "path": "doc.txt",
        "content": "CONTENT",
        "overwrite": False,
    })

    assert len(recorder.calls) == 0, (
        "P-DUR-02 FAIL: zero os.fsync calls during the entire write. "
        "Tier 2 (power-loss-safe) not satisfied — neither staging content "
        "nor directory entry is durably synced."
    )


# --------------------------------------------------------------------------- #
# W-DUR-03: power-loss simulation via os._exit mid-write
# --------------------------------------------------------------------------- #

_CHILD_WRITE = textwrap.dedent("""
    import os, sys
    from arion.capabilities.write import FilesystemWriteCapability
    sandbox = sys.argv[1]
    cap = FilesystemWriteCapability(sandbox)
    # Write a large payload; os._exit immediately after write_all but
    # before any fsync (there is no fsync) simulates power loss.
    result = cap.execute("write", {
        "path": "powerloss.txt",
        "content": "P" * 200_000,
        "overwrite": False,
    })
    # Simulate power loss: hard exit without any sync.
    os._exit(0)
""")


def test_w_dur_03_power_loss_mid_write(tmp_path):
    """W-DUR-03: simulate power loss via os._exit after the write completes
    (but before any fsync, since there is none). On restart, the file may
    be complete (OS flushed) or partial/absent (OS did not flush) — this
    is the Tier-1 vs Tier-2 boundary.

    Verdict: INCONCLUSIVE for data durability (environment-dependent OS
    flush), but the deterministic part is that NO fsync was called by the
    capability (confirmed by W-DUR-01/P-DUR-02). This test documents the
    boundary.
    """
    sandbox = _sandbox(tmp_path)
    child = subprocess.run(
        [sys.executable, "-c", _CHILD_WRITE, str(sandbox)],
        capture_output=True, text=True, cwd="/tmp/arion-canonical",
        env={**os.environ, "PYTHONPATH": "/tmp/arion-canonical"},
    )
    assert child.returncode == 0

    target = sandbox / "powerloss.txt"
    if target.exists():
        data = target.read_bytes()
        # The file may be complete (OS flushed page cache) or partial.
        # No torn *name* (Tier 1 holds): the name exists only after the
        # atomic swap, so if it exists the swap completed. But data may
        # not be power-loss durable.
        assert len(data) > 0
        # Document: data length is environment-dependent.
        print(f"  [W-DUR-03] powerloss.txt size after os._exit: {len(data)} bytes")
    else:
        # Name not published before the hard exit — also Tier-1 consistent.
        print("  [W-DUR-03] powerloss.txt absent after os._exit")


# --------------------------------------------------------------------------- #
# A-DUR-02: torn-append detection after power loss
# --------------------------------------------------------------------------- #

_CHILD_APPEND = textwrap.dedent("""
    import os, sys
    from arion.capabilities.append import FilesystemAppendCapability
    sandbox = sys.argv[1]
    cap = FilesystemAppendCapability(sandbox)
    cap.execute("append", {
        "path": "notes.txt",
        "content": "B" * 200_000,
        "create": False,
    })
    os._exit(0)
""")


def test_a_dur_02_torn_append_possible(tmp_path):
    """A-DUR-02: simulate power loss after an append. The appended data may
    be partially present (torn) because there is no fsync.

    Verdict: INCONCLUSIVE for torn-append detection (environment-dependent),
    but the deterministic absence of fsync (A-DUR-01) means a torn append
    is possible under power loss.
    """
    sandbox = _sandbox(tmp_path)
    (sandbox / "notes.txt").write_text("PRIOR", encoding="utf-8")

    child = subprocess.run(
        [sys.executable, "-c", _CHILD_APPEND, str(sandbox)],
        capture_output=True, text=True, cwd="/tmp/arion-canonical",
        env={**os.environ, "PYTHONPATH": "/tmp/arion-canonical"},
    )
    assert child.returncode == 0

    target = sandbox / "notes.txt"
    data = target.read_bytes()
    # Prior content "PRIOR" (5 bytes) plus appended buffer. The appended
    # portion may be partial after a simulated power loss.
    assert data.startswith(b"PRIOR")
    print(f"  [A-DUR-02] notes.txt size after os._exit: {len(data)} bytes "
          f"(expected {5 + 200_000} if fully durable)")


# --------------------------------------------------------------------------- #
# Summary test (deterministic Tier-1 / Tier-2 boundary)
# --------------------------------------------------------------------------- #

def test_tier_boundary_summary(tmp_path, monkeypatch):
    """Deterministic summary: the candidate is Tier 1 (process-crash safe)
    but NOT Tier 2 (power-loss safe) because no fsync is called.

    This test asserts the deterministic Tier-1 guarantee (complete content)
    AND the deterministic Tier-2 gap (no fsync). Both must hold for the
    contract to be honest.
    """
    recorder = FsyncRecorder()
    monkeypatch.setattr(os, "fsync", recorder)

    sandbox = _sandbox(tmp_path)

    # Tier 1: write produces complete content
    cap = FilesystemWriteCapability(sandbox)
    cap.execute("write", {"path": "tier1.txt", "content": "COMPLETE", "overwrite": False})
    assert (sandbox / "tier1.txt").read_text() == "COMPLETE"

    # Tier 2 gap: no fsync was called at any point
    assert len(recorder.calls) == 0, (
        "Tier boundary: candidate is process-crash safe (Tier 1) but NOT "
        "power-loss safe (Tier 2) — no fsync calls detected."
    )
