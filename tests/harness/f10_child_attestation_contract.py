"""F10 child-tree attestation contract — reference implementation (Agent 29, round 4).

Issue #61 requires, for the F10 crash gate:

    "child process must report its actual arion.__file__; compare it to the
     expected candidate tree. A foreign-tree import or setup failure must fail
     the gate. Retain a positive control proving the intended crash point, exit
     code, marker, and durable external state."

The current F10 probe (``scripts/audit_issue18_repro.py::crash_append_duplicate``)
returns ``{"reproduced": False, ...}`` when the child misbehaves. The gate reads
that as a pass (``assert not result["reproduced"]``), so a setup failure is
indistinguishable from a fix. This module defines the *fail-hard* contract and
provides executable controls that prove the contract does what it claims.

Nothing here imports or mutates production code. It is a reference for Agent 6
to implement in ``scripts/audit_issue18_repro.py``.

Terminology
-----------
attestation   a small JSON file the child writes FIRST, containing the real
              ``arion.__file__`` it imported (and its pid). It proves the child
              started and which tree it loaded.
crash point   the intended deliberate exit. Must be proven by ALL of: exact
              exit code, a marker file written after the effect, and the
              durable external state the effect produced.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import textwrap
from dataclasses import dataclass
from pathlib import Path

# The exit code the F10 crash child uses. Kept distinct from 1 on purpose:
# Python reports an uncaught exception (including ImportError) as 1.
F10_CRASH_EXIT = 86


class HarnessIntegrityError(AssertionError):
    """The harness could not prove it tested the intended target.

    Raised instead of returning a negative result. A gate that receives this
    must FAIL; it must never be recorded as 'defect not reproduced'.
    """


@dataclass(frozen=True)
class Attestation:
    arion_file: str
    pid: int


@dataclass(frozen=True)
class CrashEvidence:
    returncode: int
    attestation: Attestation | None
    marker_present: bool
    external_state: str

    def is_intended_crash(self, expected_state: str) -> bool:
        return (
            self.returncode == F10_CRASH_EXIT
            and self.marker_present
            and self.external_state == expected_state
        )


def read_attestation(case_dir: Path) -> Attestation:
    """Read the child's attestation, failing hard when it is absent or invalid."""
    path = case_dir / "child-attestation.json"
    if not path.exists():
        raise HarnessIntegrityError(
            f"child produced no attestation at {path}: it never started under "
            "the intended source tree, or died before importing arion")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise HarnessIntegrityError(f"unreadable child attestation: {exc}") from exc
    if not isinstance(data, dict):
        raise HarnessIntegrityError(f"attestation is not an object: {data!r}")
    arion_file = data.get("arion_file")
    pid = data.get("pid")
    if not isinstance(arion_file, str) or not arion_file:
        raise HarnessIntegrityError(f"attestation has no arion_file: {data!r}")
    if not isinstance(pid, int):
        raise HarnessIntegrityError(f"attestation has no pid: {data!r}")
    return Attestation(arion_file=arion_file, pid=pid)


def assert_same_tree(attestation: Attestation, expected_arion_file: str) -> None:
    """Compare resolved real paths; a foreign import fails the gate."""
    got = os.path.realpath(attestation.arion_file)
    want = os.path.realpath(expected_arion_file)
    if got != want:
        raise HarnessIntegrityError(
            "child imported a foreign source tree\n"
            f"  child  : {got}\n"
            f"  expected: {want}\n"
            "The evidence would describe code other than the candidate.")


def verify_crash(
    case_dir: Path,
    *,
    expected_arion_file: str,
    expected_state: str,
    returncode: int,
) -> CrashEvidence:
    """Full proof-of-execution for a deliberate crash child.

    Raises HarnessIntegrityError when *any* element of the proof is missing.
    Only a child that passed every check is offered to the caller as evidence.
    """
    attestation = read_attestation(case_dir)
    assert_same_tree(attestation, expected_arion_file)

    marker = case_dir / "crash-marker.txt"
    journal = case_dir / "effect.txt"
    state = journal.read_text(encoding="utf-8") if journal.exists() else ""

    evidence = CrashEvidence(
        returncode=returncode,
        attestation=attestation,
        marker_present=marker.exists(),
        external_state=state,
    )
    if not evidence.is_intended_crash(expected_state):
        raise HarnessIntegrityError(
            "child did not reach the intended crash point\n"
            f"  exit code      : {returncode} (expected {F10_CRASH_EXIT})\n"
            f"  marker present : {marker.exists()}\n"
            f"  external state : {state!r} (expected {expected_state!r})")
    return evidence


# --------------------------------------------------------------------------- #
# Executable controls: a miniature version of the F10 structure
# --------------------------------------------------------------------------- #
CHILD_TEMPLATE = textwrap.dedent('''
    import json, os, sys
    case_dir, mode = sys.argv[1], sys.argv[2]

    if mode == "cannot-import":
        import arion_does_not_exist  # noqa: F401  -> exits 1

    # 1. attestation FIRST: proves the child started and which tree it loaded
    import arion
    reported = arion.__file__
    if mode == "foreign-tree":
        reported = "/some/other/checkout/arion/__init__.py"
    if mode != "no-attestation":
        with open(os.path.join(case_dir, "child-attestation.json"), "w") as fh:
            json.dump({{"arion_file": reported, "pid": os.getpid()}}, fh)

    # 2. the side effect (stands in for the append)
    if mode != "die-before-effect":
        with open(os.path.join(case_dir, "effect.txt"), "w") as fh:
            fh.write("BASEA")

    # 3. the crash marker, then the deliberate exit
    if mode != "die-before-marker":
        with open(os.path.join(case_dir, "crash-marker.txt"), "w") as fh:
            fh.write("effect applied; exiting before outcome save")
    os._exit({exit_code})
''')

EXPECTED_STATE = "BASEA"


def run_mini_gate(case_dir: Path, mode: str, *, exit_code: int = F10_CRASH_EXIT,
                  expected_arion_file: str | None = None) -> CrashEvidence:
    """Run the miniature F10 gate and return verified evidence.

    Returns normally only when the child proved the intended tree AND the
    intended crash point. Raises HarnessIntegrityError otherwise.
    """
    case_dir.mkdir(parents=True, exist_ok=True)
    script = case_dir / "child.py"
    script.write_text(CHILD_TEMPLATE.format(exit_code=exit_code), encoding="utf-8")
    proc = subprocess.run([sys.executable, str(script), str(case_dir), mode],
                          capture_output=True, text=True, timeout=120)
    import arion  # noqa: PLC0415 - the parent's own resolution
    return verify_crash(
        case_dir,
        expected_arion_file=expected_arion_file or arion.__file__,
        expected_state=EXPECTED_STATE,
        returncode=proc.returncode,
    )
