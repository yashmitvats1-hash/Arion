"""Agent 21 (issue #78, round 5): does the F10 child-import attestation actually bite?

Fresh-06 (issue #78 §2) reports that of 86 child-spawning tests only 10 attest the
child's import path, and that a wrong-tree sabotage leaves 76 green. The frozen pin
``5c505a413de867d485a53ad8d66da5bd097cb9c2`` adds
``scripts/audit_issue18_repro.py::_attest_child_tree`` and
``tests/test_f10_child_import_attestation.py``. This script verifies the gate
INDEPENDENTLY of the shipped test, with one positive and one negative control, and
it does so without editing any shared file.

The controls differ only in what the PARENT process imports:

* POSITIVE  parent imports the pinned tree, harness `_REPO` is the pinned tree,
            child pins its own PYTHONPATH to the pinned tree
            -> the probe must run to completion (`child_returncode == 86`,
               `reproduced: False`, no attestation error).
* SABOTAGE  parent imports a FOREIGN tree (main `77dad38e`), harness `_REPO` is
            still the pinned tree, so the child imports the pinned tree
            -> `_attest_child_tree` must raise, i.e. the gate must FAIL LOUDLY.
               A green result here is the false-green Fresh-06 describes.

The script re-invokes itself in a subprocess per control because a process's
imported tree is fixed by its own PYTHONPATH.

Read-only with respect to both trees. Usage:
  .venv/bin/python scripts/agent21_child_import_sabotage_control.py <pinned-tree> <foreign-tree>
Exit code: 0 when the positive control passed AND the sabotage was refused.
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path


def _inner(pinned: str) -> int:
    """Run the F10 crash probe once, in this process, against `pinned`'s harness."""
    import arion

    script = Path(pinned) / "scripts" / "audit_issue18_repro.py"
    spec = importlib.util.spec_from_file_location("agent21_repro_under_test", script)
    repro = importlib.util.module_from_spec(spec)
    sys.modules["agent21_repro_under_test"] = repro
    spec.loader.exec_module(repro)

    record = {
        "parent_arion": str(Path(arion.__file__).resolve()),
        "harness_repo": str(repro._REPO),
        "harness_arion": str((repro._REPO / "arion" / "__init__.py").resolve()),
        "attestation_helper_present": hasattr(repro, "_attest_child_tree"),
        "child_env_pins_pythonpath": str(repro._REPO) in repro._child_env().get("PYTHONPATH", ""),
    }
    with tempfile.TemporaryDirectory(prefix="agent21-sabotage-") as tmp:
        root = Path(tmp) / "work"
        (root / "sandbox").mkdir(parents=True)
        try:
            result = repro.crash_append_duplicate(root)
            record.update({"raised": None, "probe_result": result})
        except Exception as exc:  # noqa: BLE001 - the classification IS the measurement
            record.update({"raised": f"{type(exc).__name__}: {exc}"[:2000],
                           "probe_result": None})
        marker = root / "child-import.txt"
        record["child_attested"] = marker.read_text(encoding="utf-8").strip() \
            if marker.exists() else None
    print(json.dumps(record, indent=1, default=str))
    return 0


def _run(pinned: str, parent_pythonpath: str) -> dict:
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    env["PYTHONPATH"] = parent_pythonpath
    proc = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), "--inner", pinned],
        capture_output=True, text=True, timeout=300, env=env,
    )
    payload = None
    for line in proc.stdout.splitlines():
        if line.startswith("{"):
            payload = json.loads(proc.stdout[proc.stdout.index(line):])
            break
    return {"parent_pythonpath": parent_pythonpath, "exit_code": proc.returncode,
            "record": payload,
            "stderr_tail": proc.stderr[-800:] if payload is None else ""}


def main(argv: list[str]) -> int:
    if "--inner" in argv:
        return _inner(argv[argv.index("--inner") + 1])
    if len(argv) < 3:
        print(__doc__)
        return 2
    pinned, foreign = argv[1], argv[2]
    positive = _run(pinned, str(Path(pinned).resolve()))
    sabotage = _run(pinned, str(Path(foreign).resolve()))

    def _refused(run: dict) -> bool:
        record = run.get("record") or {}
        raised = record.get("raised") or ""
        return "imported another tree" in raised or "did not attest" in raised

    positive_ok = (
        positive["exit_code"] == 0
        and (positive["record"] or {}).get("raised") is None
        and ((positive["record"] or {}).get("probe_result") or {}).get("child_returncode") == 86
        and ((positive["record"] or {}).get("probe_result") or {}).get("reproduced") is False
    )
    sabotage_ok = _refused(sabotage)
    out = {
        "pinned_tree": str(Path(pinned).resolve()),
        "foreign_tree": str(Path(foreign).resolve()),
        "positive_control": positive,
        "sabotage_control": sabotage,
        "verdicts": {
            "positive_control_passed": positive_ok,
            "sabotage_refused_by_the_gate": sabotage_ok,
        },
        "conclusion": (
            "the F10 child-import attestation bites: a parent importing a foreign "
            "tree while the harness pins the child to the tree under test is refused "
            "loudly instead of reporting `reproduced: false`"
            if positive_ok and sabotage_ok else
            "NOT ESTABLISHED: see the two control records; a green sabotage means the "
            "attestation does not cover this wrong-tree path"
        ),
    }
    print(json.dumps(out, indent=1, default=str))
    return 0 if positive_ok and sabotage_ok else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
