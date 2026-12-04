#!/usr/bin/env python3
"""Round 3 — scan git refs for consciousness-related prose and claim-hygiene
violations, without checking anything out.

Usage (from the repository root):

    .venv/bin/python docs/research/agent-19/round-3/evidence/scan_refs.py \
        review/main review/arena/851b650e-arion ... --json out.json

Each ref is read through ``git ls-tree`` and ``git cat-file``; nothing is
written to the working tree and no branch is checked out. The detector is
imported from ``tests/test_consciousness_claim_hygiene.py`` so the audit and
the regression guard cannot drift apart.

For every ref the report records:

* ``files_scanned``            prose files the guard is responsible for;
* ``core_term_files``          files that mention consciousness terms at all
                               (including denials and research discussion);
* ``anthropic_term_files``     files that use language inviting a phenomenal or
                               personhood inference beyond the core terms
                               (curiosity, intrinsic purpose, affect, life and
                               death, moral status, inner states);
* ``boundary_term_files``      files that mention the functional-self concepts
                               that are routinely conflated with phenomenal
                               consciousness (self-model, metacognition,
                               introspection, access consciousness, autonomy,
                               persistence, identity, self-generated goals,
                               self-improvement, theory of mind, agency);
* ``violations``               sentences the guard flags, by rule;
* ``hits``                     per file: which term classes occur, so a human
                               reviewer can go straight to the documents that
                               need reading.

``--include-excluded`` also reads ``tests/`` and ``scripts/``, which the
regression guard skips because fixtures legitimately contain claim-shaped
strings. It is an audit mode, not the guard.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[5]
GUARD_PATH = REPO_ROOT / "tests" / "test_consciousness_claim_hygiene.py"

CORE_TERMS = {
    "conscious": r"conscious(?:ness|ly)?",
    "sentient": r"sentien(?:t|ce|cy)",
    "phenomenal": r"phenomenal(?:ly|ity)?",
    "qualia": r"qualia",
    "subjective_experience": r"subjective experience|inner experience|inner life|"
                             r"what it (?:is|feels) like|something it is like",
    "self_aware": r"self-aware(?:ness)?",
    "feelings": r"\bfeelings?\b|\bemotions?\b|\bsuffer(?:s|ing)?\b|\bpleasure\b|\bpain\b",
}

# Category A - language that invites a phenomenal or personhood inference
# beyond the core terms (affect, life/death, moral status, inner states).
ANTHROPIC_TERMS = {
    "curiosity": r"\bcurious\b|\bcuriosity\b",
    "intrinsic_purpose": r"intrinsic (?:purpose|motivation|value|goal)s?|intrinsically motivated",
    "affect": r"\bafraid\b|\bfears?\b|\bhopes?\b|\bworries\b|\bproud\b|\bashamed\b|"
              r"\bhappy\b|\bsad\b|\bbored\b|\blonely\b|\bloves?\b|\bhates?\b|\banger\b|"
              r"\bfrustration\b|\benjoys?\b|\bfrightened\b|\banxious\b",
    "life_death": r"\balive\b|\bliving\b|\blife\b|\bdies\b|\bdeath\b|\bsurvive[sd]?\b|"
                  r"\bsurvival\b|\bimmortal\b",
    "personhood": r"\bpersonhood\b|\bmoral (?:status|patient|subject)\b|\bwelfare\b|"
                  r"\bwellbeing\b|well-being|\brights\b|\bdignity\b|\binterests\b|\bsoul\b|"
                  r"\bdigital (?:being|entity|person)\b|\bpersistent entity\b|"
                  r"\bongoing entity\b|\bselfhood\b|\bconscious subject\b",
    "inner_states": r"\binner (?:life|state|world|voice|experience)s?\b|\bmental state?s?\b|"
                    r"\bin its mind\b|\bmind's\b",
}

# Category B - the functional-self concepts that are routinely conflated with
# phenomenal consciousness (self-model, metacognition, autonomy, persistence,
# self-generated goals, self-improvement, theory of mind, agency).
BOUNDARY_TERMS = {
    "self_model": r"self-model(?:s|ling|ed)?|model of (?:itself|its own)|self-representation|"
                  r"self-knowledge",
    "metacognition": r"metacognit\w*|meta-cognit\w*|metarepresent\w*|meta-represent\w*",
    "introspection": r"introspect\w*|introspective|self-reflect\w*|self-reflection",
    "access_consciousness": r"access consciousness|access-conscious",
    "autonomy": r"\bautonom\w*|self-direct\w*|self-initiat\w*|self-motivat\w*|unattended",
    "persistence": r"\bpersist(?:s|ence|ent|ently)\b|continuity|across restarts?",
    "identity": r"\bidentity\b",
    "self_generated_goals": r"self-generated goals?|own goals?|\bdesires?\b|\bwants?\b|"
                            r"\bintentions?\b|\bvolition\b|free will",
    "self_improvement": r"self-improv\w*|self-modif\w*|self-repair\w*|self-maintain\w*|"
                        r"recursive self-improvement",
    "theory_of_mind": r"theory of mind|\bToM\b|mirror test|self-recognition",
    "agency": r"\bagency\b|\bagentive\b|\bacts? on its own\b|\binitiates?\b",
}

CORE_RE = {k: re.compile(v, re.IGNORECASE) for k, v in CORE_TERMS.items()}
ANTHROPIC_RE = {k: re.compile(v, re.IGNORECASE) for k, v in ANTHROPIC_TERMS.items()}
BOUNDARY_RE = {k: re.compile(v, re.IGNORECASE) for k, v in BOUNDARY_TERMS.items()}


def load_guard():
    spec = importlib.util.spec_from_file_location("claim_hygiene_guard", GUARD_PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def git(*args: str) -> str:
    result = subprocess.run(
        ["git", *args], cwd=REPO_ROOT, capture_output=True, text=True, check=False
    )
    if result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout


def list_blobs(ref: str, guard) -> list[tuple[str, str, int]]:
    """(path, blob sha, size) for every scannable file in ``ref``."""
    out = git("ls-tree", "-r", "-l", ref)
    blobs = []
    for line in out.splitlines():
        meta, _, path = line.partition("\t")
        parts = meta.split()
        if len(parts) < 4 or parts[1] != "blob":
            continue
        size = int(parts[3])
        if size > guard.MAX_BYTES or not guard.is_scannable(path):
            continue
        blobs.append((path, parts[2], size))
    return blobs


def read_blobs(shas: list[str]) -> dict[str, str]:
    """Read many blobs with one ``git cat-file --batch`` process."""
    if not shas:
        return {}
    proc = subprocess.run(
        ["git", "cat-file", "--batch"],
        cwd=REPO_ROOT,
        input=("\n".join(shas) + "\n").encode("ascii"),
        capture_output=True,
        check=False,
    )
    data = proc.stdout
    texts: dict[str, str] = {}
    pos = 0
    while pos < len(data):
        nl = data.find(b"\n", pos)
        if nl < 0:
            break
        header = data[pos:nl].decode("ascii", "replace").split()
        pos = nl + 1
        if len(header) < 3:
            continue
        sha, size = header[0], int(header[2])
        texts[sha] = data[pos:pos + size].decode("utf-8", "replace")
        pos += size + 1
    return texts


def scan_ref(ref: str, guard, include_excluded: bool = False) -> dict:
    if include_excluded:
        guard.SKIP_DIRS = frozenset(guard.SKIP_DIRS - {"tests", "scripts"})
    commit = git("rev-parse", ref).strip()
    blobs = list_blobs(ref, guard)
    texts = read_blobs([sha for _, sha, _ in blobs])
    violations: list[dict] = []
    hits: list[dict] = []
    core_files = anthropic_files = boundary_files = 0
    for path, sha, _size in blobs:
        text = texts.get(sha, "")
        core = sorted(k for k, rx in CORE_RE.items() if rx.search(text))
        anthropic = sorted(k for k, rx in ANTHROPIC_RE.items() if rx.search(text))
        boundary = sorted(k for k, rx in BOUNDARY_RE.items() if rx.search(text))
        if core:
            core_files += 1
        if anthropic:
            anthropic_files += 1
        if boundary:
            boundary_files += 1
        if core or anthropic or boundary:
            hits.append({"path": path, "core": core, "anthropic": anthropic,
                         "boundary": boundary})
        for hit in guard.violations_in_text(text, Path(path).suffix, path):
            violations.append({"path": hit.path, "rule": hit.rule, "sentence": hit.sentence})
    return {
        "ref": ref,
        "commit": commit,
        "commit_short": commit[:7],
        "files_scanned": len(blobs),
        "core_term_files": core_files,
        "anthropic_term_files": anthropic_files,
        "boundary_term_files": boundary_files,
        "violations": violations,
        "hits": hits,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("refs", nargs="+", help="git refs to scan")
    parser.add_argument("--json", type=Path, help="also write the JSON result to this file")
    parser.add_argument("--hits", action="store_true", help="print the per-file hits")
    parser.add_argument(
        "--include-excluded",
        action="store_true",
        help="also scan tests/ and scripts/, which the regression guard skips",
    )
    args = parser.parse_args()

    guard = load_guard()
    reports = [scan_ref(ref, guard, args.include_excluded) for ref in args.refs]
    payload = {
        "guard": str(GUARD_PATH.relative_to(REPO_ROOT)),
        "rules": [rule.id for rule in guard.RULES],
        "core_terms": sorted(CORE_TERMS),
        "anthropic_terms": sorted(ANTHROPIC_TERMS),
        "boundary_terms": sorted(BOUNDARY_TERMS),
        "include_excluded": args.include_excluded,
        "reports": reports,
    }
    text = json.dumps(payload, indent=1, ensure_ascii=False)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(text + "\n", encoding="utf-8")
    header = (f"{'ref':46s} {'sha':8s} {'files':>6s} {'core':>5s} {'anthr':>6s} "
              f"{'bound':>6s} {'viol':>5s}")
    print(header)
    for r in reports:
        print(
            f"{r['ref']:46s} {r['commit_short']:8s} {r['files_scanned']:6d} "
            f"{r['core_term_files']:5d} {r['anthropic_term_files']:6d} "
            f"{r['boundary_term_files']:6d} {len(r['violations']):5d}"
        )
        for v in r["violations"]:
            print(f"    VIOLATION {v['rule']} | {v['path']} | {v['sentence'][:150]}")
        if args.hits:
            for h in r["hits"]:
                print(f"    {h['path']}  core={','.join(h['core'])}  "
                      f"anthropic={','.join(h['anthropic'])}  boundary={','.join(h['boundary'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
