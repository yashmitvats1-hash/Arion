#!/usr/bin/env python3
"""evidence_lint.py — read-only evidence-provenance checker (Fresh-01, Issue #77).

WHAT THIS IS
  A deterministic, offline judge of whether a *published* report/PR claim would
  survive a reviewer's question "which tree does this number describe?". It reads
  documents out of git objects (never the working copy) and emits one claim
  record per evidence-bearing block, against provenance_claim.schema.json.

WHAT THIS IS NOT
  It cannot prove a command produced the output it is quoted next to, and it
  cannot see evidence that was deleted. It judges the *fitness of the published
  claim*, not the truth of the underlying work. A PASS means "pinned and
  accountable as written", not "verified by an independent party".

RULES (each maps to a code in the schema)
  E001 unpinned            quantitative/result claim with no resolvable commit
  E002 moving-ref pin      evidence pinned to a branch/tag/PR/range, not a commit
  E003 unresolvable pin    40-hex commit not present in the local object DB
  E004 mixed-SHA pooling   counts attributed to >1 SHA and aggregated as one
  E005 local-as-CI         CI/actions success asserted with no run id or URL
  E006 incomplete counts   suite counts without passed/failed/skipped/xfailed
  E007 missing node id     named gate result without path::test[param]
  E008 dangling artifact   cited repo path absent from the document's commit
  E009 skip-as-pass        "pass/green" applied to a skip/xfail/not-run result
  E010 no command          counts without the command that produced them
  E011 no environment      counts without runtime/pytest/OS information
  E012 no exit code        counts without an exit code
  E013 node not at SHA     node ID's test function absent from the pinned tree
  E014 weak pin            claim only inherits the document-level snapshot SHA
  N001 disclaimed pooling  aggregation language paired with an explicit
                           "not pooled / never combined" disclaimer (suppressed)
  N002 expected xfail      "xfail" described as expected/known, not as a pass

USAGE
  python3 evidence_lint.py --doc <path> --commit <sha> [--json out.json]
  python3 evidence_lint.py --corpus corpus/real-corpus.json --json out.json
  python3 evidence_lint.py --selftest            # FP/FN contract, exit != 0 on breach
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from dataclasses import dataclass, field, asdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[5]

# ---------------------------------------------------------------- patterns ---
SHA40 = re.compile(r"\b([0-9a-f]{40})\b")
SHA_ABBREV = re.compile(r"\b([0-9a-f]{7,12})\b")
RANGE = re.compile(r"\b[0-9a-f]{7,40}\.\.[0-9a-f]{7,40}\b")
BRANCH_PIN = re.compile(
    r"\b(?:on|at|against|branch|ref|base)\s+`?(main|master|HEAD|origin/[\w./-]+|[\w-]+/[\w./-]*\d{2,}|"
    r"(?:arena|coordination|candidate|agent-[\w]+)/[\w./-]+)`?", re.I)
PR_REF = re.compile(r"\bPR\s?#\d+")
COUNTS = {
    "passed": re.compile(r"\b(\d{1,6})\s+passed\b", re.I),
    "failed": re.compile(r"\b(\d{1,6})\s+failed\b", re.I),
    "skipped": re.compile(r"\b(\d{1,6})\s+skipped\b", re.I),
    "xfailed": re.compile(r"\b(\d{1,6})\s+xfailed\b", re.I),
}
COUNT_LOOSE = re.compile(r"\b\d{1,6}\s*(?:/|of)\s*\d{1,6}\b|\b\d{1,6}\s*(?:passed|failed|skipped|xfailed|xpassed)\b", re.I)
RESULT_TOKEN = re.compile(r"\b(PASS|FAIL|REPRODUCED|NOT REPRODUCED|INCONCLUSIVE|NOT RUN|exit\s*(?:code\s*)?[01])\b")
OUTCOME_VERB = re.compile(r"\b(passed|passes|pass|failed|fails|fail|green|skipped|skip)\b", re.I)
COUNT_PAIR = re.compile(r"\b\d{1,6}\s+(?:passed|failed|skipped|xfailed|xpassed)\b", re.I)
NEGATED_SUCCESS = re.compile(r"\b(?:never|not|no longer|cannot be|isn't|is not)\s+(?:a\s+)?"
                             r"(?:pass(?:ed|es)?|green|success(?:ful)?)\b", re.I)
EXIT_CODE = re.compile(r"\bexit(?:\s*code)?\s*[:=]?\s*(\d{1,3})\b", re.I)
NODE_ID = re.compile(r"([\w./-]+\.py)::([A-Za-z_][\w]*(?:\[[^\]]*\])?)")
BACKTICK_PATH = re.compile(r"`((?:docs|tests|scripts|arion)/[\w./@+-]+)`")
GATE_ID = re.compile(r"\b(?:F(?:0[5-9]|1[0-2])|R3-G0\d|R21-C\d{1,2}|G0[1-6]|C0[3-9]|C1[1-4])\b")
RELEASE_CTX = re.compile(r"release[\s-]?gate|required_for_release|exit criteri|release.critical|acceptance gate", re.I)
COMMAND = re.compile(r"\b(pytest|python3?|\.venv/bin/[a-z]+|bash|scripts/[\w.]+|gh api|git )", re.I)
ENV = re.compile(r"(CPython|Python 3\.\d+|pytest \d|git \d|vCPU|cpu|Linux|Debian|macOS|Windows)", re.I)
AGGREGATE = re.compile(r"\b(total|combined|across|pooled|pool|overall|in all|sum(?:med)?|aggregate|"
                       r"all told|between (?:them|the two))\b", re.I)
NON_POOL_DISCLAIMER = re.compile(
    r"(not pooled|never pooled|do not pool|don't pool|must not be combined|not combined|"
    r"not aggregate|no pooling|counts (?:are|were) not|cannot be combined|must not be pooled)", re.I)
CI_WORD = re.compile(r"\b(CI|GitHub Actions|actions/runs|workflows? run|check runs?)\b", re.I)
CI_CLAIM = re.compile(
    r"(?:\bCI\b|\bGitHub Actions\b|\bCI lane\b|\bCI run\b|\bCI job\b|\bthe workflow\b)"
    r"[^.\n]{0,60}?\b(?:passed|succeeded|succeeds|is green|was green|green|is passing|has passed)\b", re.I)
CI_NEGATION = re.compile(r"(not CI|no CI|no GitHub Actions|CI (?:is |was )?(?:not run|absent|unavailable)|"
                         r"NOT RUN|0 workflows|0 runs|zero (?:workflows|runs)|does not exist|"
                         r"cannot run|local, not CI|not a CI|cannot be CI|no workflow)", re.I)
SUCCESS_WORD = re.compile(r"\b(pass(?:ed|es)?|green|succeed(?:ed)?|success|succeeds)\b", re.I)
SKIP_WORD = re.compile(r"\b(skip(?:ped|s)?|xfail(?:ed|s)?|not run|uncollected)\b", re.I)
EXPECTED_XFAIL = re.compile(r"(expected xfail|strict xfail (?:as|is) expected|known[- ]fail|"
                            r"xfails? (?:are|is) expected|as designed)", re.I)
PYTEST_PARAM_EMPTY = re.compile(r"\[NOTSET\]|empty parameter set|UNFIXED_GATES\s*=\s*\[\]", re.I)

RULE_LEVEL = {
    "E001": "FAIL", "E002": "FAIL", "E003": "WARN", "E004": "FAIL", "E005": "FAIL",
    "E006": "WARN", "E007": "WARN", "E008": "WARN", "E009": "FAIL", "E010": "WARN",
    "E011": "WARN", "E012": "WARN", "E013": "WARN", "E014": "WARN",
    "N001": "INFO", "N002": "INFO",
}
STRICT_ESCALATION = {"E006", "E007", "E013"}  # WARN -> FAIL for release-critical claims
# E001 is FAIL for a release-critical claim with no pin at all, WARN otherwise
# (a prose number in a narrative section is a prompt to add a pin, not a scandal).
SOFT_WHEN_NOT_CRITICAL = {"E001", "E006", "E007", "E010", "E011", "E012", "E014"}


# ------------------------------------------------------------------- git io ---
def git(*args: str) -> tuple[int, str]:
    proc = subprocess.run(["git", "-C", str(REPO_ROOT), *args],
                          capture_output=True, text=True, timeout=60)
    return proc.returncode, proc.stdout


def resolves_to_commit(sha: str) -> bool:
    code, out = git("rev-parse", "--verify", "--quiet", f"{sha}^{{commit}}")
    return code == 0 and out.strip().startswith(sha[:12]) or (code == 0 and out.strip() != "")


def object_exists(sha: str) -> bool:
    return git("cat-file", "-e", f"{sha}^{{commit}}")[0] == 0


def read_at(commit: str, path: str) -> str | None:
    code, out = git("show", f"{commit}:{path}")
    return out if code == 0 else None


def path_exists_at(commit: str, path: str) -> bool:
    return git("cat-file", "-e", f"{commit}:{path}")[0] == 0


def test_function_exists(commit: str, path: str, func: str) -> bool:
    body = read_at(commit, path)
    if body is None:
        return False
    return re.search(rf"^\s*(?:async\s+)?def\s+{re.escape(func)}\s*\(", body, re.M) is not None


# ---------------------------------------------------------------- document ---
@dataclass
class Block:
    line_start: int
    line_end: int
    text: str


def blocks_of(doc: str) -> list[Block]:
    """Paragraphs and table rows. Table rows are individual claims; paragraphs
    are joined until a blank line or a heading."""
    out: list[Block] = []
    lines = doc.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip() or line.lstrip().startswith("#"):
            i += 1
            continue
        if line.lstrip().startswith("|"):
            out.append(Block(i + 1, i + 1, line))
            i += 1
            continue
        start = i
        buf = [line]
        while i + 1 < len(lines) and lines[i + 1].strip() and not lines[i + 1].lstrip().startswith(
                ("#", "|")):
            i += 1
            buf.append(lines[i])
        out.append(Block(start + 1, i + 1, "\n".join(buf)))
        i += 1
    return out


def is_evidence_block(text: str) -> bool:
    """A block is evidence-bearing if it states a quantity, a result token, an
    exit code, a pytest node ID, or an outcome verdict about a named gate."""
    return bool(COUNT_LOOSE.search(text) or RESULT_TOKEN.search(text)
                or EXIT_CODE.search(text) or NODE_ID.search(text)
                or (GATE_ID.search(text) and OUTCOME_VERB.search(text)))


def classify(text: str) -> str:
    if CI_WORD.search(text) and not CI_NEGATION.search(text):
        return "ci-run"
    if NODE_ID.search(text) or (GATE_ID.search(text) and RELEASE_CTX.search(text)):
        return "gate-result"
    if COUNTS["passed"].search(text) and ("pytest" in text.lower() or "suite" in text.lower()):
        return "suite-run"
    if BACKTICK_PATH.search(text):
        return "artifact"
    if re.search(r"\breproduced\b|exit\s*\d", text, re.I):
        return "case-run"
    return "static-fact"


# -------------------------------------------------------------- claim build ---
@dataclass
class Claim:
    claim_id: str
    doc: str
    doc_commit: str
    line_start: int
    line_end: int
    kind: str
    release_critical: bool
    text_digest: str
    pins: list[dict] = field(default_factory=list)
    pin_strength: str = "none"
    command: str | None = None
    environment: str | None = None
    exit_code: int | None = None
    counts: dict | None = None
    node_ids: list[str] = field(default_factory=list)
    ci_evidence: dict | None = None
    artifact_paths: list[str] = field(default_factory=list)
    codes: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    verdict: str = "INFO"
    # internal
    _text: str = ""

    def finalise(self) -> None:
        levels = []
        for c in self.codes:
            if c not in RULE_LEVEL:
                continue
            lvl = RULE_LEVEL[c]
            if c in SOFT_WHEN_NOT_CRITICAL and not self.release_critical:
                lvl = "WARN" if lvl == "FAIL" else lvl
            levels.append(lvl)
        for c in self.codes:
            if c in STRICT_ESCALATION and self.release_critical:
                levels.append("FAIL")
        if "FAIL" in levels:
            self.verdict = "FAIL"
        elif "WARN" in levels:
            self.verdict = "WARN"
        elif levels:
            self.verdict = "INFO"
        else:
            self.verdict = "PASS"


def slug(path: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", path.lower()).strip("-")[-40:]


def pin_index(doc: str) -> tuple[list[tuple[int, list[str]]], list[int], str | None, set[str]]:
    """Line -> (line number, SHAs) index of every SHA occurrence, the line
    numbers of every heading, and the document-level primary SHA (the first SHA
    that appears in the first 80 lines, i.e. the snapshot/intro region)."""
    pins: list[tuple[int, list[str]]] = []
    headings: list[int] = []
    primary: str | None = None
    early: set[str] = set()
    for i, line in enumerate(doc.splitlines(), start=1):
        if line.lstrip().startswith("#"):
            headings.append(i)
        found = SHA40.findall(line)
        if found:
            pins.append((i, found))
            if i <= 80:
                early.update(found)
                if primary is None:
                    primary = found[0]
    return pins, headings, primary, early


def scope_of(line: int, pins, headings, primary, doc_path, *, pin_scope: str, block_pins,
             inherit_lines: int, early_shas=frozenset()):
    """Return (pins, pin_strength) for a claim at `line`, honouring the
    configured scope. block = only the block's own text; section = a SHA
    anywhere in the same section; document = the document's snapshot SHA."""
    if block_pins:
        return ([{"sha": s, "origin": "explicit", "resolves_to_commit": object_exists(s)} for s in block_pins],
                "explicit")
    if pin_scope == "block":
        return ([], "none")
    section_start = max([h for h in headings if h <= line], default=0)
    in_section = [shas for (ln, shas) in pins if section_start <= ln < line]
    if in_section:
        shas = in_section[-1]
        return ([{"sha": s, "origin": "section", "resolves_to_commit": object_exists(s)} for s in shas],
                "section")
    if pin_scope == "document" and primary:
        strength = "document-ambiguous" if len(early_shas) > 1 else "document"
        return ([{"sha": primary, "origin": "document", "resolves_to_commit": object_exists(primary)}],
                strength)
    # section scope: a pin before the current heading is not usable evidence
    return ([], "none")


def build_claims(doc_path: str, commit: str, doc: str, *, inherit_lines: int = 40,
                 pin_scope: str = "document") -> list[Claim]:
    claims: list[Claim] = []
    sha_index, headings, primary, early_shas = pin_index(doc)
    last_pin: tuple[int, list[str]] | None = None
    for blk in blocks_of(doc):
        text = blk.text
        for m in SHA40.finditer(text):
            last_pin = (blk.line_end, [m.group(1)])
        if BRANCH_PIN.search(text) or PR_REF.search(text):
            # a branch/PR reference is context, not a pin; do not inherit it as a SHA
            pass
        if not is_evidence_block(text):
            continue
        c = Claim(
            claim_id=f"{slug(doc_path)}:{blk.line_start}",
            doc=doc_path, doc_commit=commit,
            line_start=blk.line_start, line_end=blk.line_end,
            kind=classify(text),
            release_critical=bool(RELEASE_CTX.search(text) or (GATE_ID.search(text) and RELEASE_CTX.search(text))),
            text_digest="sha256:" + hashlib.sha256(" ".join(text.split()).encode()).hexdigest(),
            _text=text,
        )
        block_pins = SHA40.findall(text)
        c.pins, c.pin_strength = scope_of(blk.line_start, sha_index, headings, primary, doc_path,
                                          pin_scope=pin_scope, block_pins=block_pins,
                                          inherit_lines=inherit_lines, early_shas=early_shas)

        # ---- extraction
        cm = COMMAND.search(text)
        if cm:
            line = next((ln for ln in text.splitlines() if cm.group(0) in ln), text)
            c.command = line.strip()[:300]
        if ENV.search(text):
            c.environment = ENV.search(text).group(0)
        em = EXIT_CODE.search(text)
        if em:
            c.exit_code = int(em.group(1))
        if any(COUNTS[k].search(text) for k in COUNTS):
            c.counts = {k: (int(COUNTS[k].search(text).group(1)) if COUNTS[k].search(text) else None)
                        for k in COUNTS}
        c.node_ids = [f"{m.group(1)}::{m.group(2)}" for m in NODE_ID.finditer(text)
                      if m.group(1).startswith(("tests/", "test_"))
                      or m.group(1).split("/")[-1].startswith("test_")]
        c.artifact_paths = sorted({m.group(1) for m in BACKTICK_PATH.finditer(text)})

        # ---- rules
        codes = c.codes
        if not c.pins:
            codes.append("E001")
        elif c.pin_strength == "document":
            codes.append("E014")
            c.notes.append("document-scoped pin only: no SHA in this claim's own section")
        elif c.pin_strength == "document-ambiguous":
            codes.append("E014")
            c.notes.append("ambiguous document pin: the document names several SHAs, so this claim "
                           "cannot be tied to one tree without its own pin")
        for p in c.pins:
            if not p["resolves_to_commit"]:
                codes.append("E003")
        if RANGE.search(text) or BRANCH_PIN.search(text) or (PR_REF.search(text) and not c.pins):
            verb = re.search(r"\b(ran|tested|validated|measured|verified|at|on|against)\b", text, re.I)
            if (RANGE.search(text) or PR_REF.search(text)) and verb:
                codes.append("E002")

        # E004 mixed-SHA pooling
        sems = {p["sha"] for p in c.pins}
        if len(sems) > 1 and AGGREGATE.search(text):
            if NON_POOL_DISCLAIMER.search(text):
                codes.append("N001")
            else:
                codes.append("E004")

        # E005 local-as-CI
        ci_claim = bool(CI_CLAIM.search(text)) and not CI_NEGATION.search(text)
        run_url = re.search(r"https://github\.com/[\w/-]+/actions/runs/\d+", text)
        run_id = re.search(r"\brun[_ ]id[:\s]*(\d+)", text, re.I)
        if ci_claim:
            if run_url or run_id:
                c.ci_evidence = {"run_id": run_id.group(1) if run_id else None,
                                 "run_url": run_url.group(0) if run_url else None}
            elif c.pins and all(p["origin"] == "explicit" for p in c.pins) and \
                    re.search(r"\b(local|sandbox|not from CI)\b", text, re.I):
                codes.append("E005")
            else:
                codes.append("E005")

        # E006 incomplete accounting
        if c.counts and any(v is not None for v in c.counts.values()):
            # Accounting must exist, not be encyclopaedic: a claim that names
            # neither skips nor xfails has no skip/xfail accounting at all.
            if c.counts["skipped"] is None and c.counts["xfailed"] is None:
                codes.append("E006")
        elif COUNT_LOOSE.search(text) and not EXIT_CODE.search(text):
            codes.append("E006")

        # E007 missing node id for a named gate
        # E007 is deliberately narrowed to *success* claims about a named gate:
        # a skip/fail statement without a node ID is not a false-pass risk, and
        # flagging it produced a real false positive on the FP control
        # ("F05-F12 carry a strict expected-fail marker").
        affirmative = NEGATED_SUCCESS.sub(" ", text)
        gate_near_success = False
        for gm in GATE_ID.finditer(affirmative):
            window = affirmative[gm.end(): gm.end() + 60]
            if SUCCESS_WORD.search(window):
                gate_near_success = True
                break
        gate_context = text.lstrip().startswith("|") or re.search(r"\bgate\b", text, re.I)
        if gate_near_success and gate_context and not c.node_ids:
            codes.append("E007")
        if GATE_ID.search(text) and c.node_ids and RELEASE_CTX.search(text):
            c.release_critical = True

        # E008 dangling artifact (checked at the document's own commit)
        for path in c.artifact_paths:
            if not path_exists_at(commit, path) and path.startswith(("docs/coordination/agent-evidence/", "tests/", "scripts/")):
                codes.append("E008")
                c.notes.append(f"path not present at document commit: {path}")

        # E009 skip-as-pass
        subject = bool(GATE_ID.search(text) or c.node_ids)
        scrubbed = COUNT_PAIR.sub(" ", text)
        proximity = False
        for sm in SKIP_WORD.finditer(scrubbed):
            window = scrubbed[max(0, sm.start() - 80): sm.end() + 80]
            if SUCCESS_WORD.search(NEGATED_SUCCESS.sub(" ", window)):
                proximity = True
                break
        if subject and proximity and not EXPECTED_XFAIL.search(text):
            codes.append("E009")
        if EXPECTED_XFAIL.search(text):
            codes.append("N002")

        # E010/E011/E012 accounting completeness for runs
        if c.kind in ("suite-run", "case-run") and c.counts:
            if not c.command:
                codes.append("E010")
            if not c.environment:
                codes.append("E011")
            if c.exit_code is None:
                codes.append("E012")

        # E013 node ids resolvable at the pinned tree
        pin_sha = (next((p["sha"] for p in c.pins if p["resolves_to_commit"]), None)
                   if c.pin_strength != "document-ambiguous" else None)
        if pin_sha and c.node_ids:
            for nid in c.node_ids:
                path, func = nid.split("::", 1)
                func = func.split("[")[0]
                if not test_function_exists(pin_sha, path, func):
                    codes.append("E013")
                    c.notes.append(f"node id not found at {pin_sha[:12]}: {nid}")

        c.codes = sorted(set(codes))
        c.finalise()
        claims.append(c)
    return claims


# ------------------------------------------------------------------ selftest ---
SELFTEST = [
    ("clean.md", []),
    ("seed_e001_no_sha.md", ["E001"]),
    ("seed_e002_ref_pin.md", ["E002"]),
    ("seed_e003_unknown_sha.md", ["E003"]),
    ("seed_e004_mixed_sha.md", ["E004"]),
    ("seed_e005_local_as_ci.md", ["E005"]),
    ("seed_e006_accounting.md", ["E006"]),
    ("seed_e007_node_id.md", ["E007"]),
    ("seed_e008_artifact.md", ["E008"]),
    ("seed_e009_skip_as_pass.md", ["E009"]),
    ("seed_e013_node_not_at_sha.md", ["E013"]),
    ("fp_control.md", []),
]


def selftest(corpus_dir: Path, pinned_commit: str) -> int:
    failures: list[str] = []
    print(f"{'doc':34s} {'expected':22s} {'observed':28s} verdict")
    for name, expected in SELFTEST:
        path = corpus_dir / name
        text = path.read_text(encoding="utf-8")
        claims = build_claims(str(path.relative_to(REPO_ROOT)) if path.is_relative_to(REPO_ROOT) else name,
                             pinned_commit, text)
        observed = sorted({c for cl in claims for c in cl.codes if c.startswith("E")})
        verdicts = sorted({cl.verdict for cl in claims})
        ok = set(expected) <= set(observed) and not (
            expected == [] and "FAIL" in verdicts)
        if not ok:
            failures.append(f"{name}: expected {expected}, observed {observed}, verdicts {verdicts}")
        print(f"{name:34s} {str(expected):22s} {str(observed):28s} {'ok' if ok else 'BREACH'} "
              f"{'/'.join(verdicts)}")
    print()
    if failures:
        print("SELFTEST BREACH:")
        for f in failures:
            print("  -", f)
        return 1
    print("SELFTEST OK: every seeded defect detected; clean and false-positive controls clean.")
    return 0


# ---------------------------------------------------------------------- main ---
def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--doc")
    ap.add_argument("--file", help="working-copy mode: lint a file from disk (NOT provenance-grade)")
    ap.add_argument("--commit")
    ap.add_argument("--corpus")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--json")
    ap.add_argument("--inherit-lines", type=int, default=40)
    ap.add_argument("--compact", action="store_true", help="machine summary only (no notes/full digests)")
    ap.add_argument("--pin-scope", choices=["block", "section", "document"], default="document")
    ap.add_argument("--pin-for-selftest", default="77dad38ed05e4992a471f86c205a626e96ab81a0")
    args = ap.parse_args(argv)

    here = Path(__file__).resolve().parent
    if args.selftest:
        return selftest(here / "corpus" / "seeded", args.pin_for_selftest)

    records: list[dict] = []
    if args.corpus:
        manifest = json.loads(Path(args.corpus).read_text(encoding="utf-8"))
        for entry in manifest["documents"]:
            text = read_at(entry["commit"], entry["path"])
            if text is None:
                records.append({"doc": entry["path"], "error": f"not present at {entry['commit']}"})
                continue
            for cl in build_claims(entry["path"], entry["commit"], text,
                                   inherit_lines=args.inherit_lines, pin_scope=args.pin_scope):
                records.append(asdict(cl))
        summary = summarise(records)
        print_summary(records, summary)
        if args.json:
            if args.compact:
                records = [{
                    "claim_id": r.get("claim_id"), "doc": r.get("doc"),
                    "line": r.get("line_start"), "kind": r.get("kind"),
                    "release_critical": r.get("release_critical"),
                    "pin_strength": r.get("pin_strength"),
                    "pins": [p_["sha"][:12] for p_ in r.get("pins", [])],
                    "codes": r.get("codes"), "verdict": r.get("verdict"),
                    "text_digest_16": (r.get("text_digest") or "")[:16],
                } | ({"error": r["error"]} if "error" in r else {}) for r in records]
            Path(args.json).write_text(json.dumps(
                {"generated_by": "fresh-01 evidence_lint.py", "corpus": args.corpus,
                 "compact": args.compact, "summary": summary, "claims": records},
                indent=1, sort_keys=True), encoding="utf-8")
        return 0 if summary["FAIL"] == 0 else 2

    if args.file:
        path = Path(args.file)
        commit = args.commit or "WORKING-TREE"
        text = path.read_text(encoding="utf-8")
        claims = build_claims(str(path), commit, text, inherit_lines=args.inherit_lines,
                              pin_scope=args.pin_scope)
        for cl in claims:
            print(f"{cl.verdict:4s} L{cl.line_start:<5d} {cl.kind:12s} pin={cl.pin_strength:9s} "
                  f"{','.join(cl.codes) or '-'}")
            for n in cl.notes:
                print(f"          note: {n}")
        return 0 if not any(c.verdict == "FAIL" for c in claims) else 2

    if args.doc and args.commit:
        text = read_at(args.commit, args.doc)
        if text is None:
            print(f"error: {args.doc} not present at {args.commit}", file=sys.stderr)
            return 1
        claims = build_claims(args.doc, args.commit, text, inherit_lines=args.inherit_lines,
                              pin_scope=args.pin_scope)
        for cl in claims:
            print(f"{cl.verdict:4s} L{cl.line_start:<5d} {cl.kind:12s} pin={cl.pin_strength:9s} "
                  f"{','.join(cl.codes) or '-'}")
            if cl.notes:
                for n in cl.notes:
                    print(f"          note: {n}")
        if args.json:
            Path(args.json).write_text(json.dumps([asdict(c) for c in claims], indent=2, sort_keys=True),
                                       encoding="utf-8")
        return 0 if not any(c.verdict == "FAIL" for c in claims) else 2

    ap.print_help()
    return 1


def summarise(records: list[dict]) -> dict:
    verdicts = {"PASS": 0, "WARN": 0, "FAIL": 0, "INFO": 0}
    per_doc: dict[str, dict[str, int]] = {}
    codes: dict[str, int] = {}
    for r in records:
        if "error" in r:
            per_doc.setdefault(r["doc"], {"PASS": 0, "WARN": 0, "FAIL": 1, "INFO": 0})
            verdicts["FAIL"] += 1
            codes["MISSING_DOC"] = codes.get("MISSING_DOC", 0) + 1
            continue
        verdicts[r["verdict"]] += 1
        per_doc.setdefault(r["doc"], {"PASS": 0, "WARN": 0, "FAIL": 0, "INFO": 0})[r["verdict"]] += 1
        for c in r["codes"]:
            codes[c] = codes.get(c, 0) + 1
    return {"claims": len(records), **verdicts, "by_doc": per_doc, "codes": codes}


def print_summary(records: list[dict], s: dict) -> None:
    print(f"claims={s['claims']} PASS={s['PASS']} WARN={s['WARN']} FAIL={s['FAIL']} INFO={s['INFO']}\n")
    print(f"{'document':72s} {'PASS':>5s} {'WARN':>5s} {'FAIL':>5s} {'INFO':>5s}")
    for doc, v in sorted(s["by_doc"].items()):
        print(f"{doc[:72]:72s} {v['PASS']:5d} {v['WARN']:5d} {v['FAIL']:5d} {v['INFO']:5d}")
    print("\ncodes:", json.dumps(s["codes"], sort_keys=True))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
