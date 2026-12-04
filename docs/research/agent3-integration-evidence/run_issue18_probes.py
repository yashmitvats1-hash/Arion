"""Run the issue-#18 audit probes (from the 851b/PR25 harness) against a chosen arion package.

ARION_REPO   -> provides the `arion` package under test
SCRIPTS_REPO -> provides scripts/audit_issue18_repro.py (the probe harness)
"""
import importlib.util
import os
import sys
import tempfile
from pathlib import Path

ARION = os.environ["ARION_REPO"]
SCRIPTS = os.environ["SCRIPTS_REPO"]
sys.path.insert(0, ARION)
import arion  # noqa: E402

assert Path(arion.__file__).resolve().is_relative_to(Path(ARION).resolve()), arion.__file__
spec = importlib.util.spec_from_file_location(
    "i18_repro", Path(SCRIPTS) / "scripts" / "audit_issue18_repro.py"
)
repro = importlib.util.module_from_spec(spec)
sys.modules["i18_repro"] = repro
spec.loader.exec_module(repro)

GATES = [
    ("F05", "git_dotgit_symlink"),
    ("F06", "write_temp_symlink"),
    ("F10", "crash_append_duplicate"),
    ("F01", "deterministic_rename"),
    ("F02", "model_rename"),
    ("F03", "memory_skip"),
    ("F04", "http_500"),
    ("F07", "approval_payload_swap"),
    ("F08", "redirect_allowlist_mismatch"),
    ("F09", "provider_unbounded_read"),
    ("F11", "declaration_taxonomy_fail_open"),
    ("F12", "observation_non_finite"),
]

print("arion package:", arion.__file__)
for fid, name in GATES:
    root = Path(tempfile.mkdtemp(prefix=f"i18-{fid}-"))
    (root / "sandbox").mkdir()
    try:
        r = repro.__dict__[name](root)
        keys = {k: v for k, v in r.items() if k != "reproduced"}
        detail = str(keys) if fid == "F10" else str(keys)[:150]
        print(f"{fid:4} {name:32} reproduced={r.get('reproduced')!s:5} skipped={r.get('skipped')!s:5} {detail}")
    except Exception as exc:  # noqa: BLE001
        print(f"{fid:4} {name:32} EXCEPTION {type(exc).__name__}: {exc}"[:200])
