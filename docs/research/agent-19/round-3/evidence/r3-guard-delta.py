#!/usr/bin/env python3
"""Round 3 — show which sentences the committed guard missed and the extended
guard catches.

Runs both versions of ``tests/test_consciousness_claim_hygiene.py`` — the one at
the commit given on the command line and the working-tree one — over a fixed
list of sentences. This is the evidence for the claim in the Round 3 report
(§8.1) that the Round 2.1 guard let a whole class of claims through.

Usage (from the repository root):

    .venv/bin/python docs/research/agent-19/round-3/evidence/r3-guard-delta.py 3b7fb57
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[5]
GUARD = "tests/test_consciousness_claim_hygiene.py"

SAMPLES = (
    "AI can never be conscious.",
    "The system is incapable of consciousness.",
    "The model denies having feelings, so it is not conscious.",
    "Autonomy turns the agent into someone rather than something.",
    "Persistence makes the system a persistent subject.",
    "Subjective experience is nothing but global broadcast.",
    "Arion is curious about the file.",
    "Arion should have moral rights.",
    "Phenomenal experience emerges from the global workspace.",
    "Consciousness is simply self-modeling.",
)


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    ref = argv[1]
    source = subprocess.run(
        ["git", "show", f"{ref}:{GUARD}"], cwd=REPO_ROOT, capture_output=True, text=True
    )
    if source.returncode != 0:
        print(f"cannot read {ref}:{GUARD}: {source.stderr.strip()}", file=sys.stderr)
        return 1

    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as handle:
        handle.write(source.stdout)
        old_path = Path(handle.name)

    old = load(old_path, "round3_old_guard")
    new = load(REPO_ROOT / GUARD, "round3_new_guard")

    print(f"committed guard: {ref}:{GUARD}  ({len(old.RULES)} rules)")
    print(f"working guard:   {GUARD}  ({len(new.RULES)} rules)")
    print()
    print(f"{'sentence':68s} {'old':>4s} {'new':>4s}")

    escaped = 0
    for sentence in SAMPLES:
        before = bool(old.violations_in_text(sentence, ".md"))
        after = bool(new.violations_in_text(sentence, ".md"))
        if not before and after:
            escaped += 1
        print(f"{sentence[:66]:68s} {str(before):>4s} {str(after):>4s}")

    print()
    print(f"{escaped} of {len(SAMPLES)} sentences escaped the committed guard and are caught now.")

    out = REPO_ROOT / "docs/research/agent-19/round-3/evidence/r3-guard-delta.json"
    payload = {
        "committed_ref": ref,
        "old_rules": len(old.RULES),
        "new_rules": len(new.RULES),
        "escaped": escaped,
        "samples": [
            {
                "sentence": sentence,
                "old_guard_flagged": bool(old.violations_in_text(sentence, ".md")),
                "new_guard_flagged": bool(new.violations_in_text(sentence, ".md")),
            }
            for sentence in SAMPLES
        ],
    }
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {out.relative_to(REPO_ROOT)}")
    old_path.unlink()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
