"""Reproducibility envelope and environment fingerprinting."""

from __future__ import annotations

import hashlib
import os
import platform
import sqlite3
import subprocess
import sys
from pathlib import Path
from typing import Any


def _git_output(args: list[str], cwd: Path) -> str:
    try:
        out = subprocess.check_output(
            ["git", *args],
            cwd=str(cwd),
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=5,
        )
        return out.strip()
    except Exception:
        return "unknown"


def capture_environment(repo_root: Path) -> dict[str, Any]:
    """Capture a complete, redacted reproducibility fingerprint."""
    llm_env_keys = sorted(k for k in os.environ if k.startswith("ARION_LLM_"))
    return {
        "python_version": sys.version.split()[0],
        "platform": platform.platform(),
        "machine": platform.machine(),
        "sqlite_version": sqlite3.sqlite_version,
        "git_commit": _git_output(["rev-parse", "HEAD"], repo_root),
        "git_branch": _git_output(["rev-parse", "--abbrev-ref", "HEAD"], repo_root),
        "git_dirty": bool(_git_output(["status", "--porcelain"], repo_root)),
        "llm_env_configured": len(llm_env_keys) > 0,
        "llm_env_keys_present": llm_env_keys,  # keys only, never values/secrets
    }


def fingerprint_outcome(payload: Any) -> str:
    """Deterministic SHA-256 hash of a normalized outcome structure."""
    raw = repr(payload).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:16]


def measure_reproducibility(run_fn, repeats: int = 3) -> tuple[float, list[str]]:
    """Run a deterministic probe `repeats` times and measure outcome agreement.

    Returns (reproducibility_score in [0, 1], list of outcome fingerprints).
    """
    if repeats < 1:
        raise ValueError("repeats must be >= 1")
    fingerprints = [fingerprint_outcome(run_fn(i)) for i in range(repeats)]
    most_common = max(fingerprints.count(fp) for fp in set(fingerprints))
    return round(most_common / repeats, 4), fingerprints
