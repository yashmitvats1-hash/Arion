#!/usr/bin/env python3
"""Build the positive/negative control manifests for check_environment_declaration.py.

Owner: Fresh-07 (Round 5). Test-only; no production code, no shared fixture.

Controls are synthetic so that each check is exercised in isolation, plus one
control built from the *real* frozen-SHA measurements. Every synthetic row is
labelled `synthetic: true` and its `evidence_class` is `local`; no synthetic
count is ever presented as a measurement of the tree.

    python make_controls.py --outdir controls/
"""

from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path

SHA = "5c505a413de867d485a53ad8d66da5bd097cb9c2"
REPORT_SHA = "7b0d0f1537f6ad21d828269e169815cfdd5bba30"
F10 = (
    "tests/test_f10_child_import_attestation.py::"
    "test_f10_standalone_script_that_cannot_import_fails_loudly"
)
CANON = (
    "env -u PYTHONPATH /tmp/cand-venv/bin/python -m pytest -o addopts=\"\" -q "
    "-p no:cacheprovider -rA --junitxml=run.xml"
)

BASE = {
    "synthetic": True,
    "evidence_class": "local",
    "mode": "release",
    "source_sha": SHA,
    "report_sha": REPORT_SHA,
    "environment": {
        "install": "none",
        "pythonpath": "unset",
        "cwd": "/tmp/cand",
        "sys_path0": "/tmp/cand",
        "python_version": "3.11.2",
        "pytest_version": "9.2.0",
    },
    "invocation": CANON,
    "counts": {
        "collected": 2797,
        "passed": 2794,
        "failed": 0,
        "skipped": 3,
        "xfailed": 0,
        "xpassed": 0,
        "errors": 0,
    },
    "exit_code": 0,
    "arion_file": "/tmp/cand/arion/__init__.py",
    "child_attestation": True,
    "failed_nodes": [],
    "skipped_nodes": [
        "tests/smoke/test_live_provider.py::test_live_provider_roundtrip",
        "tests/test_capabilities.py::test_symlink_capability_containment",
        "tests/test_issue18_audit_regressions.py::test_issue18_enumeration_not_empty",
    ],
    "xfailed_nodes": [],
    "node_id_source": "junit",
    "counts_source": "junit-totals",
    "junit_totals": {"tests": 2797, "failures": 0, "errors": 0, "skipped": 3},
    "counts_conflicts": [],
}


def variant(label: str, **overrides) -> dict:
    m = copy.deepcopy(BASE)
    m["label"] = label
    env = overrides.pop("environment", {})
    m["environment"].update(env)
    counts = overrides.pop("counts", {})
    m["counts"].update(counts)
    m.update(overrides)
    # keep JUnit totals consistent with the counts unless a control deliberately breaks it
    if "junit_totals" not in overrides:
        m["junit_totals"] = {
            "tests": m["counts"]["collected"],
            "failures": m["counts"]["failed"],
            "errors": m["counts"]["errors"],
            "skipped": m["counts"]["skipped"],
        }
    return m


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--outdir", required=True)
    args = ap.parse_args()
    out = Path(args.outdir)
    out.mkdir(parents=True, exist_ok=True)

    cases = {
        # POSITIVE: two declared environments that agree -> checker must exit 0
        "pos-1-clean": variant("pos-1-clean", environment={"install": "none"}),
        "pos-1-editable": variant(
            "pos-1-editable",
            environment={"install": "editable"},
            arion_file="/tmp/cand/arion/__init__.py",
        ),
        # NEGATIVE 1: install mode changes the verdict on one node -> exit 1
        "neg-1-clean": variant("neg-1-clean", environment={"install": "none"}),
        "neg-1-editable": variant(
            "neg-1-editable",
            environment={"install": "editable"},
            counts={"passed": 2793, "failed": 1},
            exit_code=1,
            failed_nodes=[F10],
        ),
        # NEGATIVE 2: pooled counts across SHAs -> exit 1
        "neg-2-sha-a": variant("neg-2-sha-a", source_sha=SHA),
        "neg-2-sha-b": variant("neg-2-sha-b", source_sha="77dad38ed05e4992a471f86c205a626e96ab81a0"),
        # NEGATIVE 3: -qq invocation and an unallowlisted skip -> exit 1
        "neg-3-qq": variant(
            "neg-3-qq",
            invocation="python -m pytest -qq -o addopts=\"\" -p no:cacheprovider",
            skipped_nodes=BASE["skipped_nodes"] + ["tests/test_new.py::test_new_skip"],
            counts={"collected": 2798, "passed": 2794, "skipped": 4},
        ),
        # NEGATIVE 4: exit 0 while a test failed (wrong exit-code plumbing) -> exit 1
        "neg-4-exit": variant(
            "neg-4-exit",
            counts={"passed": 2793, "failed": 1},
            exit_code=0,
            failed_nodes=[F10],
        ),
        # NEGATIVE 5: install=none but arion resolved from site-packages -> exit 1
        "neg-5-wrongtree": variant(
            "neg-5-wrongtree",
            arion_file="/tmp/cand-venv/lib/python3.11/site-packages/arion/__init__.py",
        ),
        # NEGATIVE 7: log summary contradicts JUnit totals -> exit 1
        "neg-7-conflict": variant(
            "neg-7-conflict",
            counts_conflicts=["passed: log summary=2790 junit-derived=2794"],
        ),
        # NEGATIVE 6: exit 4 / no tests collected -> exit 1
        "neg-6-empty": variant(
            "neg-6-empty",
            counts={"collected": 0, "passed": 0, "skipped": 0},
            skipped_nodes=[],
            exit_code=4,
        ),
    }
    for name, manifest in cases.items():
        (out / f"{name}.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {out / (name + '.json')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
