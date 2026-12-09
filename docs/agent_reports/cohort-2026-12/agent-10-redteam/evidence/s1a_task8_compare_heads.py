"""Agent 10 / S1-A task 8 — retry-metadata provenance across three exact heads.

Read-only: uses ``git show <ref>:<path>`` on refs that already exist in the
clone (main, the frozen candidate, the PR #62 head). Nothing is checked out,
moved or edited.

Heads compared
  main      77dad38ed05e4992a471f86c205a626e96ab81a0
  candidate 5c505a413de867d485a53ad8d66da5bd097cb9c2  (frozen reliability baseline)
  pr62      877ead85928b5052dd1e68ac9b9118391da6dbcb  (PR #62 head reported to their coordinator)

The question is provenance, not praise: which parts of the "new" retry-metadata
work already exist in the frozen baseline, which are genuinely only on the PR
head, and which resolved-value reads survive on each.

Run from the repository root:
  PYTHONPATH=. python s1a_task8_compare_heads.py
"""

from __future__ import annotations

import json
import subprocess

HEADS = {
    "main": "77dad38ed05e4992a471f86c205a626e96ab81a0",
    "candidate": "5c505a413de867d485a53ad8d66da5bd097cb9c2",
    "pr62": "877ead85928b5052dd1e68ac9b9118391da6dbcb",
}

MARKERS = {
    "registry.UNDECLARED_sentinel": (("arion/capabilities/registry.py",), "UNDECLARED = _Undeclared()"),
    "registry.retry_safe_declared_flag": (("arion/capabilities/registry.py",), "retry_safe_declared"),
    "registry.is_declared_retry_safe": (("arion/capabilities/registry.py",), "def is_declared_retry_safe"),
    "registry.bool_type_validation": (("arion/capabilities/registry.py",), "declares retry_safe="),
    "engine.journal_before_dispatch": (("arion/orchestration/engine.py",), "_persist_mutation_intent"),
    "engine.retry_ok_centralized": (("arion/orchestration/engine.py",), "retry_ok = "),
    "engine.replay_unsafe_uses_declared": (("arion/orchestration/engine.py",), "is_declared_retry_safe"),
}


def blob(ref: str, path: str) -> str:
    try:
        return subprocess.run(
            ["git", "show", f"{ref}:{path}"],
            capture_output=True, text=True, check=True,
        ).stdout
    except subprocess.CalledProcessError:
        return ""


def main() -> int:
    registry = {name: blob(sha, "arion/capabilities/registry.py") for name, sha in HEADS.items()}
    engine = {name: blob(sha, "arion/orchestration/engine.py") for name, sha in HEADS.items()}

    rows = {}
    for marker, (paths, needle) in MARKERS.items():
        source = registry if "registry" in marker else engine
        rows[marker] = {head: (needle in source[head]) for head in HEADS}

    # Resolved-value reads: the raw ``spec.retry_safe`` consumers that decide
    # retry / recovery / in-doubt outcomes.
    resolved_sites = {}
    for head, text in engine.items():
        occurrences = text.count("not spec.retry_safe") + text.count('not getattr(spec, "retry_safe"')
        resolved_sites[head] = occurrences

    print(json.dumps({
        "heads": HEADS,
        "markers": rows,
        "resolved_retry_safe_decision_sites": resolved_sites,
        "notes": [
            "candidate already carries the UNDECLARED sentinel and the *_declared flags, "
            "so a comparison that credits those to PR #62 double-counts frozen-baseline work",
            "PR #62 is the first tree where an engine retry decision consults declaration "
            "explicitness (is_declared_retry_safe / retry_ok)",
            "resolved-value decision sites survive on the PR head: verify each one before "
            "claiming full adoption",
        ],
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
