"""Agent 21 cross-tree gate runner: run coordination gate functions against a
PINNED candidate source tree and classify each outcome.

Why this exists: `pytest` auto-loads `tests/conftest.py` of whatever tree the
test file lives in, and that conftest does
`sys.path.insert(0, <that tree>)`. Running a probe that lives in the working
checkout therefore silently imports the working checkout's `arion`, not the
candidate's. This runner pins `sys.path` explicitly, verifies which `arion` was
imported, and separates:

  PASS            - the gate function returned without error
  CONTRACT-FAIL   - AssertionError: the contract under test is violated
  SETUP-ERROR     - any other exception: the harness/tree could not express the
                    case; this is NOT a reproduced defect and is reported as such

Read-only: no production file, shared harness or gate module is modified.

Usage:
  .venv/bin/python scripts/agent21_cross_tree_gates.py \
      --pin /tmp/agent21-pr31 --gate-source /tmp/agent21-pr30 \
      --gates test_g01_skipped_required_step_is_not_a_completed_task \
              test_g04_skipped_required_work_reaches_a_terminal_goal_state \
              test_c03_optional_step_skipped_does_not_block_and_teaches_nothing
"""
from __future__ import annotations

import argparse
import importlib
import json
import sys
import tempfile
import traceback
from pathlib import Path

GATE_MODULES = (
    "tests.test_round3_coordination_gates",
    "tests.test_round21_outcome_truth",
    "tests.test_round22_false_success_loop",
)


def _pin_sys_path(pin: str, gate_source: str) -> None:
    pin_path = str(Path(pin).resolve())
    gate_path = str(Path(gate_source).resolve())
    kept = []
    for entry in sys.path:
        resolved = str(Path(entry or ".").resolve())
        # Drop the working checkout (editable install) so it can never shadow
        # the pinned candidate.
        if resolved == "/home/user/Arion":
            continue
        kept.append(entry)
    sys.path[:] = kept
    for path in (gate_path, pin_path):       # pin_path ends up first
        if path in sys.path:
            sys.path.remove(path)
        sys.path.insert(0, path)
    for name in [m for m in sys.modules if m == "arion" or m.startswith("arion.")]:
        del sys.modules[name]


def _coerce(value: str):
    if value in ("True", "False"):
        return value == "True"
    try:
        return int(value)
    except ValueError:
        return value


def _parse_spec(spec: str) -> tuple[str, dict]:
    """`gate_name` or `gate_name:param=value:param2=value2` (parametrized gates)."""
    parts = spec.split(":")
    kwargs = {}
    for part in parts[1:]:
        key, _, value = part.partition("=")
        kwargs[key] = _coerce(value)
    return parts[0], kwargs


def _run_gate(module_name: str, gate: str, workdir: Path, kwargs: dict | None = None) -> dict:
    module = importlib.import_module(module_name)
    func = getattr(module, gate, None)
    if func is None:
        return {"gate": gate, "module": module_name, "verdict": "NOT-FOUND"}
    kwargs = dict(kwargs or {})
    label = gate + ("".join(f"[{k}={v}]" for k, v in kwargs.items()))
    case_dir = workdir / label.replace("=", "-").replace("[", "_").replace("]", "")
    case_dir.mkdir(parents=True, exist_ok=True)
    try:
        func(case_dir, **kwargs)
    except AssertionError as exc:
        return {
            "gate": label, "module": module_name, "verdict": "CONTRACT-FAIL",
            "assertion": str(exc).splitlines()[0] if str(exc) else "assertion failed",
            "detail": str(exc)[:1500],
            "traceback": "".join(traceback.format_exception(exc)[-3:])[:1800],
        }
    except Exception as exc:                  # noqa: BLE001 - classified, not swallowed
        return {
            "gate": label, "module": module_name, "verdict": "SETUP-ERROR",
            "exception": f"{type(exc).__name__}: {exc}"[:600],
            "traceback": traceback.format_exc()[-1500:],
        }
    return {"gate": label, "module": module_name, "verdict": "PASS"}


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pin", required=True, help="candidate source tree")
    parser.add_argument("--gate-source", required=True,
                        help="tree whose tests/ provide the gate modules")
    parser.add_argument("--gates", nargs="+", required=True)
    args = parser.parse_args(argv[1:])

    _pin_sys_path(args.pin, args.gate_source)
    for module_name in GATE_MODULES:
        try:
            importlib.import_module(module_name)
        except Exception as exc:               # noqa: BLE001
            print(json.dumps({"fatal": f"cannot import {module_name}: {exc}"}, indent=2))
            return 2

    import arion
    from arion.orchestration import engine as engine_module
    from arion.state import models as models_module
    import dataclasses
    from arion.state.models import PlanStep

    report = {
        "pinned_tree": str(Path(args.pin).resolve()),
        "gate_source_tree": str(Path(args.gate_source).resolve()),
        "arion_file": arion.__file__,
        "engine_file": engine_module.__file__,
        "models_file": models_module.__file__,
        "arion_matches_pin": arion.__file__.startswith(str(Path(args.pin).resolve())),
        "planstep_optionality_fields": sorted(
            {"optional", "required"} & {f.name for f in dataclasses.fields(PlanStep)}),
        "sys_path_head": sys.path[:4],
        "gates": [],
    }
    if not report["arion_matches_pin"]:
        report["fatal"] = "pinned tree was NOT imported; results would be meaningless"
        print(json.dumps(report, indent=2))
        return 3

    with tempfile.TemporaryDirectory(prefix="agent21-gates-") as tmp:
        workdir = Path(tmp)
        for spec in args.gates:
            gate, kwargs = _parse_spec(spec)
            module_name = next(
                (m for m in GATE_MODULES
                 if hasattr(importlib.import_module(m), gate)), None)
            if module_name is None:
                report["gates"].append({"gate": spec, "verdict": "NOT-FOUND"})
                continue
            report["gates"].append(_run_gate(module_name, gate, workdir, kwargs))

    print(json.dumps(report, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
