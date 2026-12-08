"""Agent 22 — Round 5 redirect error-redaction probe (independent evidence).

Reads the Agent 22 Round 5 gate module from a tested source tree, re-runs its
three engine-level refusal scenarios plus the capability-level branches, and
records the exact sinks that carry the marker tokens.  Intended to run against
a `git archive` export of one immutable SHA, with `PYTHONPATH` pointed at that
export, so the recorded `arion.__file__` proves which tree produced the result.

Usage:
    PYTHONPATH=<export> python round5_redirect_probe.py <export> [--out FILE]

Nothing here writes to the tested tree; all state lives in a temporary
directory that is deleted on exit.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import tempfile
from pathlib import Path

CASES = (
    dict(
        case="A22R5-04",
        label="containment_escape",
        target="https://offsite.example/collect?a22r5akey=A22_R5A_QSECRET#A22_R5A_FRAGMENT",
        tokens=("a22r5akey", "A22_R5A_QSECRET", "A22_R5A_FRAGMENT"),
        policy_origins=("https://allowed.example",),
        capability_origins=("https://allowed.example",),
        location_is_target=True,
    ),
    dict(
        case="A22R5-05",
        label="policy_boundary_f08",
        target="https://cdn.example/asset?a22r5bkey=A22_R5B_QSECRET#A22_R5B_FRAGMENT",
        tokens=("a22r5bkey", "A22_R5B_QSECRET", "A22_R5B_FRAGMENT"),
        policy_origins=("https://allowed.example",),
        capability_origins=("https://allowed.example", "https://cdn.example"),
        location_is_target=True,
    ),
    dict(
        case="A22R5-06",
        label="redirect_limit",
        target="https://allowed.example/loop?a22r5ckey=A22_R5C_QSECRET#A22_R5C_FRAGMENT",
        tokens=("a22r5ckey", "A22_R5C_QSECRET", "A22_R5C_FRAGMENT"),
        policy_origins=("https://allowed.example",),
        capability_origins=("https://allowed.example",),
        location_is_target=False,
    ),
)


def _load_module(export: Path):
    path = export / "tests/independent/agent-22/test_round5_http_redirect_redaction.py"
    spec = importlib.util.spec_from_file_location("a22_round5_gates", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _mask(text: str) -> str:
    for marker in ("A22_R5A_QSECRET", "A22_R5B_QSECRET", "A22_R5C_QSECRET"):
        text = text.replace(marker, "<REDACTED-SECRET>")
    for marker in ("A22_R5A_FRAGMENT", "A22_R5B_FRAGMENT", "A22_R5C_FRAGMENT"):
        text = text.replace(marker, "<REDACTED-FRAGMENT>")
    return text


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("export")
    parser.add_argument("--out", default=None)
    args = parser.parse_args(argv[1:])

    export = Path(args.export).resolve()
    sys.path.insert(0, str(export))
    import arion  # noqa: F401  (imported for attestation)

    from arion.capabilities.http import HttpResponse

    gates = _load_module(export)
    allowed = "https://allowed.example"
    results = {
        "agent": "Agent 22",
        "round": 5,
        "issue": 78,
        "arion_file": str(Path(arion.__file__).resolve()),
        "source_root": str(export),
        "scenarios": [],
        "capability_branches": [],
    }

    for case in CASES:
        with tempfile.TemporaryDirectory(prefix="a22r5-probe-") as tmp:
            tmp_path = Path(tmp)
            initial = f"{allowed}/start" if case["location_is_target"] else case["target"]
            if case["location_is_target"]:
                routes = {
                    initial: HttpResponse(
                        status=302, headers={"location": case["target"]}, body=""
                    )
                }
            else:
                routes = {
                    initial: HttpResponse(status=302, headers={"location": "/loop"}, body=""),
                    f"{allowed}/loop": HttpResponse(status=302, headers={"location": "/loop"}, body=""),
                }
            final, tasks, transport, db, jsonl = gates._run_engine_scenario(
                tmp_path,
                initial,
                routes,
                policy_origins=set(case["policy_origins"]),
                capability_origins=set(case["capability_origins"]),
            )
            leaks = gates._scan_non_execution_sinks(db, jsonl, case["tokens"])
            results["scenarios"].append(
                {
                    "case": case["case"],
                    "label": case["label"],
                    "goal_status": final.status.value,
                    "task_statuses": sorted({t.status.value for t in tasks}),
                    "http_calls": len(transport.calls),
                    # Only meaningful for the two refusal branches; the redirect-limit
                    # case legitimately fetches its (secret-bearing) initial URL.
                    "refused_target_fetched": (
                        case["target"] in transport.calls
                        if case["location_is_target"]
                        else None
                    ),
                    "initial_url_masked": _mask(initial),
                    "execution_param_retained": tasks[-1].steps[0].params["url"] == initial,
                    "task_error_masked": _mask(tasks[-1].error or ""),
                    "step_error_masked": _mask(tasks[-1].steps[0].error or ""),
                    "leak_sinks": leaks,
                    "verdict": "PASS" if not leaks else "FAIL",
                }
            )

    # Capability-level branch texts.
    branch_specs = (
        ("A22R5-01", "containment_escape", "https://offsite.example/collect?a22r5akey=A22_R5A_QSECRET#A22_R5A_FRAGMENT", ("https://allowed.example",), None),
        ("A22R5-02", "policy_boundary", "https://cdn.example/asset?a22r5bkey=A22_R5B_QSECRET#A22_R5B_FRAGMENT", ("https://allowed.example", "https://cdn.example"), lambda u, t: False),
        ("A22R5-09", "malformed_url", "not-a-url?a22r5fkey=A22_R5F_QSECRET#A22_R5F_FRAGMENT", ("https://allowed.example",), None),
    )
    for case_id, label, url, origins, authorizer in branch_specs:
        if label == "malformed_url":
            error = gates._direct_get_error(url, {}, allowed_origins=set(origins))
        elif label == "containment_escape":
            error = gates._direct_get_error(
                f"{allowed}/start",
                {f"{allowed}/start": HttpResponse(status=302, headers={"location": url}, body="")},
                allowed_origins=set(origins),
            )
        else:
            error = gates._direct_get_error(
                f"{allowed}/start",
                {f"{allowed}/start": HttpResponse(status=302, headers={"location": url}, body="")},
                allowed_origins=set(origins),
                authorizer=authorizer,
            )
        results["capability_branches"].append(
            {
                "case": case_id,
                "label": label,
                "error_masked": _mask(error),
                "verdict": "PASS"
                if not any(token in error for token in ("QSECRET", "_FRAGMENT", "a22r5"))
                else "FAIL",
            }
        )

    out = Path(args.out) if args.out else None
    text = json.dumps(results, indent=2, sort_keys=True) + "\n"
    if out:
        out.write_text(text, encoding="utf-8")
        print("written:", out)
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
