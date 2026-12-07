#!/usr/bin/env python3
"""Issue #79 P0 cross-check: does the maintenance lane inherit the HTTP leak?

Read-only, stdlib-only probe.  It loads ``arion/observability/error_boundary.py``
directly from disk (no package import, no third-party dependency) and exercises
``sanitize_error_text`` with the exact shapes Issue #79 reports as leaking:

    Fresh-03 5/7: wrapped ``OSError`` and re-raised ``CapabilityError`` carry
    arbitrary query keys, fragments and userinfo into durable sinks.

Why this matters for Agent 8: every durable text value the maintenance lane
writes is produced by ``arion/maintenance/models.py::bound_text``, which is a
thin alias for ``sanitize_error_text``.  If the sanitizer retains arbitrary
query keys, the maintenance sinks (incidents, repairs, authorizations,
rehearsal reports, CLI/report exports) inherit the defect verbatim.

Run:  python3 docs/coordination/agent-evidence/agent-08/probe_issue79_http_leak_maintenance.py
Exit: 0 when the probe *reproduces the defect* (leak observed) and every positive
      control still redacts; 1 otherwise.
"""

from __future__ import annotations

import importlib.util
import json
import pathlib
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parents[4]
MODULE = REPO / "arion" / "observability" / "error_boundary.py"


def load_sanitizer():
    spec = importlib.util.spec_from_file_location("_a8_error_boundary", MODULE)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    # dataclasses resolve annotations through sys.modules[cls.__module__].
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def blob_sha(rev: str, path: str) -> str | None:
    try:
        out = subprocess.run(
            ["git", "rev-parse", f"{rev}:{path}"],
            cwd=REPO, capture_output=True, text=True, timeout=30,
        )
    except Exception:  # pragma: no cover - git absent
        return None
    return out.stdout.strip() if out.returncode == 0 else None


# Leak cases: ordinary URLs whose query keys are NOT credential keywords.
LEAK_CASES = {
    "non_keyword_query": "HTTP 500 from https://api.example.com/v1/items?receipt=AB12CD34&page=2",
    "query_with_fragment": "GET https://api.example.com/v1/items?receipt=AB12CD34#frag-secret",
    "userinfo": "connect failed: https://svc-user:s3cr3t@api.example.com/v1/items",
    "wrapped_oserror": "OSError: <urlopen error https://api.example.com/v1/items?receipt=AB12CD34>",
    "capability_error_reraise": "CapabilityError: http.get failed for https://api.example.com/v1/items?receipt=AB12CD34",
    "session_id_query": "HTTP 502 https://api.example.com/session?id=9f2a77&sig=Zm9vYmFy",
}

# Positive controls: the sanitizer's documented keyword conventions must still fire.
CONTROL_CASES = {
    "bearer": ("Authorization: Bearer abcdef123456", "abcdef123456"),
    "token_assignment": ("request https://api.example.com/x?token=SUPERSECRET123", "SUPERSECRET123"),
    "openai_key": ("key sk-ABCDEFGH12345678 rejected", "sk-ABCDEFGH12345678"),
    "password_assignment": ("login failed password=hunter2hunter2", "hunter2hunter2"),
}

# The tokens that must NOT survive into a durable sink if the leak is closed.
FORBIDDEN_TOKENS = ("AB12CD34", "frag-secret", "s3cr3t", "svc-user", "9f2a77", "Zm9vYmFy")


def main() -> int:
    eb = load_sanitizer()
    sanitize = eb.sanitize_error_text

    print(f"repo:                 {REPO}")
    print(f"module:               {MODULE.relative_to(REPO)}")
    print(f"error_boundary blob on HEAD:                 {blob_sha('HEAD', 'arion/observability/error_boundary.py')}")
    print(f"error_boundary blob on 5c505a4 (frozen base): {blob_sha('5c505a4', 'arion/observability/error_boundary.py')}")
    print(f"error_boundary blob on 77dad38 (main):        {blob_sha('77dad38', 'arion/observability/error_boundary.py')}")
    print()

    leaks = 0
    print("== leak cases (arbitrary query keys / fragment / userinfo) ==")
    for name, text in LEAK_CASES.items():
        cleaned = sanitize(text, max_length=300)
        # bound_text() in arion/maintenance/models.py uses these bounds.
        as_maintenance = sanitize(text, max_length=160)
        survived = [tok for tok in FORBIDDEN_TOKENS if tok in cleaned]
        if survived:
            leaks += 1
        print(f"  [{name}]")
        print(f"    in        : {text}")
        print(f"    300-bound : {cleaned}")
        print(f"    160-bound : {as_maintenance}   (maintenance evidence projection)")
        print(f"    leaked    : {survived if survived else 'none'}")

    controls_ok = 0
    print("\n== positive controls (keyword conventions must still redact) ==")
    for name, (text, secret) in CONTROL_CASES.items():
        cleaned = sanitize(text, max_length=300)
        redacted = secret not in cleaned and "<redacted>" in cleaned
        controls_ok += int(redacted)
        print(f"  [{name}] ok={redacted}")
        print(f"    in     : {text}")
        print(f"    out    : {cleaned}")

    summary = {
        "leak_cases": len(LEAK_CASES),
        "leak_cases_leaking": leaks,
        "controls": len(CONTROL_CASES),
        "controls_redacted": controls_ok,
        "defect_reproduced": leaks == len(LEAK_CASES),
        "controls_preserved": controls_ok == len(CONTROL_CASES),
        "sanitizer_shared_with_maintenance": str(MODULE.relative_to(REPO)),
        "maintenance_alias": "arion/maintenance/models.py::bound_text -> sanitize_error_text",
    }
    print("\n== summary ==")
    print(json.dumps(summary, indent=2))

    ok = summary["defect_reproduced"] and summary["controls_preserved"]
    print(f"\nRESULT: {'DEFECT REPRODUCED + CONTROLS GREEN' if ok else 'PROBE DID NOT REPRODUCE THE REPORTED SHAPE'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
