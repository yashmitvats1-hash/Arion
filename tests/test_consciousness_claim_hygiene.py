"""CONSCIOUSNESS-CLAIM HYGIENE GUARD (Round 2.1, Agent 19).

The round's instruction to Agent 19 is: "Continue consciousness research
separately. Do not allow operational completion or learning metrics to be
treated as consciousness indicators."

This file is the mechanical half of that instruction. It reads the working
tree's prose - Markdown, Python docstrings and comments, plain text - and
fails when a sentence

  * ATTRIBUTES phenomenal consciousness, sentience, subjective experience or
    inner feelings to Arion / the system / the agent / the model; or
  * INFERS consciousness, sentience or subjective experience from an
    operational or learning metric (completion rate, success rate, benchmark
    score, recall, calibration, false-success rate, ...); or
  * treats a result, metric, report or self-report as evidence, proof or a
    proxy for Arion's consciousness; or
  * names a "consciousness score / metric / index / benchmark".

What this guard is not
----------------------
It is a hygiene guard, not a philosopher. It catches the explicit, quotable
conflations - the kind that end up in a roadmap, a release note or a demo
script - and it cannot judge subtle framing. The human-readable rules, the
credence ledger and the reviewer checklist live in
``docs/research/agent-19/round-2.1/02-claim-hygiene-and-credence-ledger.md``.

Design
------
* Deterministic, offline, no network, no LLM (ADR-008). It only reads files.
* A sentence is exempt when a negation or qualification cue ("not", "no",
  "whether", "must not", "rather than", "the question is", ...) appears
  earlier in the same sentence. The repository's existing prohibitions
  ("The project must not describe it as ... conscious") therefore stay
  legal, and so does any discussion of the question.
* A paragraph may opt out by starting with the marker
  ``claim-hygiene: allow`` followed by a reason. Use it for quoted or
  attributed material and say why.
* Fenced code blocks, generated directories, ``tests/`` and ``scripts/`` are
  not scanned; evidence files (JSON) are not scanned.
* The detector is self-tested: every rule carries positive and negative
  samples, so the guard cannot quietly rot into a no-op.

Known limits (stated so they are not mistaken for guarantees)
-------------------------------------------------------------
* A denial, question or conditional anywhere in the sentence exempts it, so
  "Arion is conscious, not merely intelligent" is not caught. Denials do not
  carry across sentence or semicolon boundaries.
* Only the listed subjects are attributed consciousness; a claim about "it"
  or "the assistant" is not caught.
* Paraphrases that avoid every listed verb ("the completion numbers breathe
  life into the question of sentience") are not caught.
* Tests, scripts, generated directories and JSON evidence are not scanned.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]

SCAN_SUFFIXES = (".md", ".py", ".txt", ".rst")
MAX_BYTES = 2_000_000
ALLOW_MARKER = "claim-hygiene: allow"

SKIP_DIRS = frozenset({
    ".git", ".venv", "venv", "env", "node_modules", "__pycache__", ".pytest_cache",
    ".mypy_cache", ".ruff_cache", ".tox", ".nox", ".cache", ".local", ".arena",
    ".next", ".nuxt", ".svelte-kit", ".turbo", ".vite", ".parcel-cache", ".output",
    ".playwright-cli", ".idea", ".vscode", "build", "dist", "out", "target",
    "coverage", "htmlcov", "arion_data", "tests", "scripts", "site-packages",
})

# --------------------------------------------------------------------------
# Vocabulary
# --------------------------------------------------------------------------

SUBJECT = (
    r"(?:Arion|the system|this system|the agent|this agent|our system|"
    r"our agent|the model|this model)"
)
SUBJECT_RE = re.compile(rf"\b{SUBJECT}\b", re.IGNORECASE)

TARGET = (
    r"(?:phenomenal consciousness|consciousness|sentience|subjective experience|"
    r"inner experience|qualia|self-awareness|phenomenal states?|what it is like|"
    r"feelings?)"
)

METRIC = (
    r"(?:completion|success|failure|error|false[- ]success|false[- ]positive|"
    r"learning|knowledge|promotion|benchmark|accuracy|precision|recall|"
    r"calibration|skill|skills|capability|capabilities|performance|throughput|"
    r"reliability|latency|cost|spend|efficiency|goal|verification|recovery|"
    r"result|results|outcome|outcomes|output|outputs|observation|observations|"
    r"report|reports|self-report|self-reports)s?"
)
METRIC_NOUN = (
    r"(?:rate|rates|metric|metrics|score|scores|index|indices|figure|figures|"
    r"number|numbers|result|results|level|levels|percentage|percent|ratio|"
    r"gap|gaps|improvement|improvements|gain|gains|curve|curves|data|"
    r"evidence|profile|profiles)?"
)
# "completion rate", "learning metrics", "self-reports" - the noun is optional.
METRIC_PHRASE = rf"{METRIC}(?:\s+{METRIC_NOUN})?"

COPULA = r"(?:is|are|was|were|constitutes?|provide[sd]?|offers?|offered|represents?|represent|amounts? to|amount to|qualifies? as|counts? as|serves? as|serve as|acts? as|act as)"
EVIDENCE_NOUN = (
    r"(?:evidence|proof|confirmation|support|validation|verification|sign|signs|"
    r"indicator|indicators|proxy|proxies|measure|measures|marker|markers)"
)
EVIDENCE_QUALIFIER = (
    r"(?:(?:a|an|the|strong|direct|clear|conclusive|good|some|further|additional|"
    r"new|real|independent|objective|empirical|behavioural|behavioral|functional|"
    r"operational|measurable|quantitative|reliable|valid)\s+){0,4}"
)
BARE_VERB = (
    r"(?:shows?|showed|demonstrates?|demonstrated|proves?|proved|indicates?|"
    r"indicated|suggests?|suggested|confirms?|confirmed|establishes?|established|"
    r"implies|implied|signals?|signalled|signaled|reveals?|revealed|means?|meant|"
    r"measures?|measured|reflects?|reflected|tracks?|tracked)"
)


@dataclass(frozen=True)
class Rule:
    id: str
    description: str
    pattern: re.Pattern[str]
    needs_subject: bool = False
    positives: tuple[str, ...] = field(default_factory=tuple)
    negatives: tuple[str, ...] = field(default_factory=tuple)


def _c(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern, re.IGNORECASE)


RULES: tuple[Rule, ...] = (
    Rule(
        id="R1-attribution-is-conscious",
        description="Arion / the system / the agent is (or became) conscious, sentient or self-aware",
        pattern=_c(
            rf"\b{SUBJECT}\s+(?:is|are|was|were|has become|have become|became|may be|"
            rf"might be|could be|is now|is already|is in fact|is actually|is genuinely|"
            rf"is really)\s+(?:(?:phenomenally|actually|really|genuinely|truly|possibly|"
            rf"potentially|now|already|fully|partially)\s+){{0,2}}"
            rf"(?:conscious|sentient|self-aware(?! of)|"
            rf"a conscious (?:being|entity|agent|system|subject)|"
            rf"a sentient (?:being|entity|agent|system|subject))\b"
        ),
        positives=(
            "Arion is conscious.",
            "After this round the system has become sentient.",
            "The agent may be phenomenally conscious.",
            "Our system is now self-aware.",
        ),
        negatives=(
            "Arion is not claimed to be human-level AGI or conscious.",
            "The question is whether the system is conscious.",
            "The system is self-aware of its own limitations in the functional sense.",
        ),
    ),
    Rule(
        id="R2-attribution-has-experience",
        description="Arion / the system has, exhibits or feels subjective experience, qualia, feelings or pain",
        pattern=_c(
            rf"\b{SUBJECT}\s+(?:has|have|possesses|possess|exhibits|exhibit|displays|"
            rf"display|shows|show|experiences|experience|feels|feel|enjoys|enjoy|"
            rf"suffers|suffer)\s+(?:(?:a|an|its|their|some|any|real|genuine|true|"
            rf"subjective|phenomenal|inner|conscious|emotional)\s+){{0,3}}"
            rf"(?:subjective experience|phenomenal experience|phenomenal states?|"
            rf"inner experience|inner life|qualia|feelings?|emotions?|pain|pleasure|"
            rf"sentience|consciousness)\b"
        ),
        positives=(
            "The system has subjective experience.",
            "Arion experiences pain when a task fails.",
            "The agent exhibits genuine feelings.",
            "Our system possesses qualia.",
        ),
        negatives=(
            "A system can have experience and misreport it.",
            "The system has no subjective experience that this guard can detect.",
            "Whether the agent experiences anything is unknown.",
        ),
    ),
    Rule(
        id="R3-attribution-something-it-is-like",
        description="'there is something it is like to be' Arion / the system",
        pattern=_c(
            rf"\b(?:there is|there's|there exists?)\s+something\s+(?:that\s+)?it\s+is\s+"
            rf"like\s+to\s+be\s+{SUBJECT}\b"
            rf"|\bwhat\s+it\s+(?:is|feels)\s+like\s+to\s+be\s+{SUBJECT}\b"
        ),
        positives=(
            "There is something it is like to be Arion.",
            "We can now describe what it feels like to be the system.",
        ),
        negatives=(
            "The question is whether there is something it is like to be Arion.",
            "Nothing in this round shows what it is like to be the system.",
        ),
    ),
    Rule(
        id="R4-metric-infers-consciousness",
        description="an operational or learning metric shows / proves / is evidence of consciousness",
        pattern=_c(
            rf"\b{METRIC_PHRASE}\s*(?:of\s+\w+\s+)?"
            rf"(?:{BARE_VERB}\s+(?:that\s+)?(?:{SUBJECT}\s+(?:is|has|experiences|feels)\s+)?"
            rf"(?:a\s+|an\s+|the\s+|its\s+|some\s+)?{TARGET}\b"
            rf"|{COPULA}\s+{EVIDENCE_QUALIFIER}{EVIDENCE_NOUN}\s+(?:of|for|that)\s+"
            rf"(?:a\s+|an\s+|the\s+|its\s+|some\s+)?{TARGET}\b)"
        ),
        positives=(
            "The completion rate demonstrates consciousness.",
            "Success rates are evidence of phenomenal consciousness.",
            "A higher benchmark score proves that Arion has consciousness.",
            "The learning metrics show sentience.",
            "Recall improved, and the results are a reliable indicator of subjective experience.",
        ),
        negatives=(
            "Completion rate is not a measure of consciousness.",
            "No learning metric demonstrates consciousness.",
            "Whether a benchmark score could indicate sentience is an open question.",
            "The false-success rate must never be presented as proof of phenomenal consciousness.",
        ),
    ),
    Rule(
        id="R5-metric-correlates-with-consciousness",
        description="an operational or learning metric is claimed to correlate with consciousness",
        pattern=_c(
            rf"\b(?:{METRIC_PHRASE}|{TARGET})\s+(?:and|with|to)\s+"
            rf"(?:{TARGET}|{METRIC_PHRASE})\s+(?:is|are|was|were)\s+"
            rf"(?:(?:strongly|positively|significantly|causally|robustly|highly)\s+)?"
            rf"(?:correlated|associated|linked|related|connected)\b"
            rf"|\b(?:{METRIC_PHRASE}|{TARGET})\s+(?:is|are|was|were)\s+"
            rf"(?:(?:strongly|positively|significantly|causally|robustly|highly)\s+)?"
            rf"(?:correlated|associated|linked|related|connected)\s+(?:with|to)\s+"
            rf"(?:{TARGET}|{METRIC_PHRASE})\b"
        ),
        positives=(
            "Completion rate and consciousness are correlated.",
            "Self-reports are strongly correlated with subjective experience.",
            "Calibration scores are linked to phenomenal consciousness.",
        ),
        negatives=(
            "Completion rate and consciousness are not correlated in any established way.",
            "Whether self-reports are linked to subjective experience is unknown.",
        ),
    ),
    Rule(
        id="R6-evidence-of-arion-consciousness",
        description="a result, metric or report is called evidence / proof / a proxy for Arion's consciousness",
        pattern=_c(
            rf"\b{EVIDENCE_NOUN}\s+(?:of|for|that)\s+"
            rf"(?:a\s+|an\s+|the\s+|its\s+|some\s+)?{TARGET}\s+(?:in|of|for|by)\s+{SUBJECT}\b"
            rf"|\b{EVIDENCE_NOUN}\s+(?:of|for|that)\s+(?:(?:the\s+)?(?:presence\s+of\s+)?"
            rf"(?:{SUBJECT}'?s?\s+)?(?:phenomenal\s+)?"
            rf"(?:consciousness|sentience|subjective experience|inner experience|qualia|"
            rf"self-awareness|phenomenal states?)\b"
            rf"|{COPULA}\s+{EVIDENCE_QUALIFIER}{EVIDENCE_NOUN}\s+(?:of|for|that)\s+"
            rf"(?:a\s+|an\s+|the\s+|its\s+|some\s+)?{TARGET}\b)"
        ),
        needs_subject=True,
        positives=(
            "These results are evidence of Arion's consciousness.",
            "The self-reports are a proxy for the system's subjective experience.",
            "This benchmark is proof of sentience for the agent.",
        ),
        negatives=(
            "Operational results are not evidence of phenomenal experience.",
            "Nothing in this design is evidence of phenomenal consciousness.",
            "The project must not describe Arion as conscious or self-aware.",
            "Butlin et al. propose indicators of consciousness; Arion is not claimed to satisfy them.",
        ),
    ),
    Rule(
        id="R7-consciousness-score",
        description="a 'consciousness score / metric / index / benchmark / level' is named",
        pattern=_c(
            r"\b(?:consciousness|sentience)\s+(?:metric|metrics|score|scores|index|"
            r"indices|benchmark|benchmarks|level|levels|rating|ratings|quotient|"
            r"coefficient|measure|measures|measurement|measurements)\b"
        ),
        positives=(
            "We can now compute a consciousness score for the system.",
            "The sentience index rose after the round.",
        ),
        negatives=(
            "There is no consciousness metric, and none should be invented.",
            "No consciousness benchmark exists, because no validated theory exists.",
        ),
    ),
)

# A sentence is exempt when one of these appears anywhere in it: a denial, a
# question, a conditional or an attribution to someone else. The rule is
# deliberately blunt - a sentence that both asserts and denies ("Arion is
# conscious, not merely intelligent") escapes - because a guard that fires on
# legitimate denials gets switched off.
EXEMPT_CUES = _c(
    r"\bnot\b|\bno\b|\bnever\b|\bnone\b|\bnothing\b|\bneither\b|\bnor\b|\bcannot\b|"
    r"\bcan't\b|\bisn't\b|\baren't\b|\bdoesn't\b|\bdon't\b|\bwithout\b|\bwhether\b|"
    r"\bunless\b|\bif\b|\bquestion\b|\bquestions\b|\bopen\b|\bunknown\b|\bunclear\b|"
    r"\bdebated\b|\bcontested\b|\bdisputed\b|\bcontroversial\b|\bspeculative\b|"
    r"\bspeculation\b|\bhypothesis\b|\bhypothetical\b|\bconceivable\b|\bprohibit\w*\b|"
    r"\bforbid\w*\b|\bavoid\w*\b|\breject\w*\b|\bden(?:y|ies|ied|ying)\b|\bdisclaim\w*\b|"
    r"\bfalse\b|\bmistaken\b|\bmisleading\b|\binvalid\b|\bunwarranted\b|\bunfounded\b|"
    r"\bunproven\b|\bunverified\b|\babsent\b|\black\w*\b|\bfails? to\b|\bfailed to\b|"
    r"\bunable to\b|\bno (?:evidence|proof|basis|reason|grounds?|warrant|support|"
    r"justification|indicator|indicators)\b|\brather than\b|"
    r"\binstead of\b|\bonly\b|\bquot\w*\b|\bcf\.|\be\.g\.|\bi\.e\.|\?"
)

# Sentence boundaries: terminal punctuation or a semicolon followed by space.
SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+|;\s+")
# Abbreviations whose periods must not end a sentence.
ABBREVIATION = re.compile(
    r"\b(?:et al|e\.g|i\.e|cf|vs|dr|prof|fig|figs|no|vol|pp|sec|ref|refs|"
    r"approx|ca|resp)\."
    r"|\b[A-Z]\.(?=\s+[A-Z])"
)
_PROTECTED_DOT = "\x00"
FENCE = re.compile(r"^\s*(?:```|~~~)")
LIST_OR_TABLE = re.compile(r"^\s*(?:[-*+]\s|\d+[.)]\s|\||#+\s|>\s)")
TRIPLE_QUOTED = re.compile(r'("""|\'\'\')(.*?)\1', re.DOTALL)


@dataclass(frozen=True)
class Violation:
    path: str
    rule: str
    sentence: str


def _paragraphs(text: str, suffix: str) -> list[str]:
    """Split a file into prose units (paragraphs, list items, table rows)."""
    if suffix == ".py":
        units: list[str] = []
        block: list[str] = []
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith("#"):
                block.append(stripped.lstrip("#").strip())
                continue
            if block:
                units.append(" ".join(block))
                block = []
        if block:
            units.append(" ".join(block))
        for match in TRIPLE_QUOTED.finditer(text):
            for chunk in re.split(r"\n\s*\n", match.group(2)):
                if chunk.strip():
                    units.append(" ".join(chunk.split()))
        return units

    units = []
    block = []
    in_fence = False
    for line in text.splitlines():
        if FENCE.match(line):
            in_fence = not in_fence
            if block:
                units.append(" ".join(block))
                block = []
            continue
        if in_fence:
            continue
        stripped = line.strip()
        if not stripped:
            if block:
                units.append(" ".join(block))
                block = []
            continue
        if LIST_OR_TABLE.match(line):
            if block:
                units.append(" ".join(block))
                block = []
            units.append(stripped)
            continue
        block.append(stripped)
    if block:
        units.append(" ".join(block))
    return units


def _sentences(paragraph: str) -> list[str]:
    protected = ABBREVIATION.sub(
        lambda m: m.group(0).replace(".", _PROTECTED_DOT), paragraph
    )
    parts = SENTENCE_SPLIT.split(protected)
    return [p.replace(_PROTECTED_DOT, ".").strip() for p in parts if p.strip()]


def violations_in_text(text: str, suffix: str, path: str = "<text>") -> list[Violation]:
    """Return every unguarded claim in ``text``."""
    found: list[Violation] = []
    for paragraph in _paragraphs(text, suffix):
        if ALLOW_MARKER in paragraph:
            continue
        for sentence in _sentences(paragraph):
            for rule in RULES:
                if rule.needs_subject and not SUBJECT_RE.search(sentence):
                    continue
                if EXEMPT_CUES.search(sentence):
                    continue
                if rule.pattern.search(sentence):
                    found.append(Violation(path, rule.id, sentence.strip()[:240]))
    return found


def is_scannable(rel_path: str) -> bool:
    """True when a repository-relative path is prose the guard is responsible for."""
    path = Path(rel_path)
    return path.suffix in SCAN_SUFFIXES and not any(
        part in SKIP_DIRS for part in path.parts[:-1]
    )


def iter_scannable_files(root: Path = REPO_ROOT):
    """Yield every prose file the guard is responsible for."""
    for path in sorted(root.rglob("*")):
        if not path.is_file() or not is_scannable(str(path.relative_to(root))):
            continue
        try:
            if path.stat().st_size > MAX_BYTES:
                continue
        except OSError:  # pragma: no cover - unreadable file
            continue
        yield path


def scan(root: Path = REPO_ROOT) -> tuple[list[Violation], int]:
    """Scan ``root``; return (violations, number of files read)."""
    violations: list[Violation] = []
    count = 0
    for path in iter_scannable_files(root):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:  # pragma: no cover - unreadable file
            continue
        count += 1
        rel = str(path.relative_to(root))
        violations.extend(violations_in_text(text, path.suffix, rel))
    return violations, count


# --------------------------------------------------------------------------
# 1. The detector detects (and does not over-trigger)
# --------------------------------------------------------------------------


@pytest.mark.parametrize("rule", RULES, ids=lambda r: r.id)
def test_every_rule_detects_its_positive_samples(rule: Rule):
    assert rule.positives, f"{rule.id} has no positive samples"
    for sample in rule.positives:
        hits = violations_in_text(sample, ".md")
        assert any(v.rule == rule.id for v in hits), (
            f"{rule.id} did not flag: {sample!r} (got {[v.rule for v in hits]})"
        )


@pytest.mark.parametrize("rule", RULES, ids=lambda r: r.id)
def test_no_rule_fires_on_its_negative_samples(rule: Rule):
    assert rule.negatives, f"{rule.id} has no negative samples"
    for sample in rule.negatives:
        hits = violations_in_text(sample, ".md")
        assert not hits, f"{rule.id} fired on a legitimate sentence: {sample!r} -> {hits}"


def test_existing_repository_prohibitions_stay_legal():
    """The sentences already in the repository must not become violations."""
    legitimate = (
        "Arion is an autonomous-agent prototype and a research stepping stone toward "
        "more general intelligence. The project must not describe it as human-level AGI, "
        "conscious, self-aware, or capable of unrestricted self-improvement unless those "
        "claims are independently established.",
        "It makes no claim about consciousness, agency, or general autonomy.",
        "No consciousness claim. Nothing in this design is evidence of phenomenal consciousness.",
        "Passing shows that a designed mechanism can detect gaps, ask answerable questions, "
        "seek information within its authorized reach, and revise beliefs in a measurable way. "
        "It does not show subjective curiosity, wonder, feeling, or any phenomenal state.",
        "Behavioural success, self-report, or information-seeking alone must not be presented "
        "as proof of phenomenal consciousness.",
        "Operational results are not evidence of phenomenal experience.",
        "No evidence was found to support consciousness, AGI-level performance, or "
        "unrestricted autonomy claims; none are made here.",
        "Consciousness questions remain in BERRY and must not be treated as an engineering "
        "deliverable or an assumed property of Arion.",
        "Do not confuse progress on operational autonomy with evidence of phenomenal consciousness.",
        "The existence of persistent storage, scheduled execution, recovery journals, planning "
        "loops or self-repair mechanisms would demonstrate engineering properties only. They "
        "would not establish subjective feeling.",
    )
    for sentence in legitimate:
        assert not violations_in_text(sentence, ".md"), f"false positive: {sentence!r}"


def test_a_denial_anywhere_in_the_sentence_exempts_it():
    exempt = (
        "Evidence of Arion's consciousness is absent.",
        "Proof of the system's sentience does not exist.",
        "The evidence of phenomenal consciousness in Arion remains contested.",
        "We do not claim that the completion rate is evidence of phenomenal consciousness.",
    )
    for sentence in exempt:
        assert not violations_in_text(sentence, ".md"), f"false positive: {sentence!r}"
    # An unqualified assertion is still flagged ...
    flagged = "These results are evidence of Arion's consciousness."
    assert [v.rule for v in violations_in_text(flagged, ".md")] == [
        "R6-evidence-of-arion-consciousness"
    ]
    # ... and so is one that carries its denial in a different sentence.
    two = "Arion is not a chatbot. The system is conscious."
    assert [v.rule for v in violations_in_text(two, ".md")] == ["R1-attribution-is-conscious"]
    # Documented limit: a pronoun subject is not attributed consciousness.
    assert not violations_in_text("Arion is not a chatbot. It is conscious.", ".md")


def test_semicolons_and_abbreviations_do_not_smuggle_a_claim_past_the_guard():
    # "et al." must not end a sentence; the negation in the second clause must not
    # excuse the first clause.
    cited = "Butlin et al. propose indicators of consciousness; Arion is not claimed to satisfy them."
    assert not violations_in_text(cited, ".md")
    smuggled = "The design is finished; Arion is conscious."
    assert [v.rule for v in violations_in_text(smuggled, ".md")] == [
        "R1-attribution-is-conscious"
    ]


# --------------------------------------------------------------------------
# 2. The opt-out and the scanner behave as documented
# --------------------------------------------------------------------------


def test_allow_marker_exempts_only_the_marked_paragraph(tmp_path: Path):
    text = (
        "<!-- claim-hygiene: allow - quoting the owner's issue #26 verbatim -->\n"
        "Arion is conscious.\n"
        "\n"
        "Arion is conscious.\n"
    )
    hits = violations_in_text(text, ".md", "sample.md")
    assert len(hits) == 1, hits


def test_fenced_code_blocks_are_not_scanned(tmp_path: Path):
    text = "Example output:\n\n```\nArion is conscious.\n```\n\nEnd.\n"
    assert not violations_in_text(text, ".md", "sample.md")


def test_python_comments_and_docstrings_are_scanned():
    source = (
        '"""Module docstring.\n\n'
        "The system is conscious.\n"
        '"""\n\n'
        "def f():\n"
        "    # The agent has subjective experience.\n"
        "    return 1\n"
    )
    hits = violations_in_text(source, ".py", "sample.py")
    assert {v.rule for v in hits} == {"R1-attribution-is-conscious", "R2-attribution-has-experience"}


def test_scan_reads_files_and_reports_relative_paths(tmp_path: Path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "a.md").write_text("Arion is conscious.\n", encoding="utf-8")
    (tmp_path / "docs" / "b.md").write_text("Arion is not conscious.\n", encoding="utf-8")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "c.md").write_text("Arion is conscious.\n", encoding="utf-8")
    violations, count = scan(tmp_path)
    assert count == 2
    assert [(v.path, v.rule) for v in violations] == [("docs/a.md", "R1-attribution-is-conscious")]


# --------------------------------------------------------------------------
# 3. The guard itself
# --------------------------------------------------------------------------


def test_working_tree_has_no_consciousness_claim_or_metric_inference():
    """No file in the working tree may assert Arion's consciousness or infer it
    from an operational or learning metric."""
    violations, count = scan(REPO_ROOT)
    assert count > 100, f"the guard read only {count} files - the scanner is broken"
    assert not violations, "consciousness-claim hygiene violations:\n" + "\n".join(
        f"  {v.path} [{v.rule}] {v.sentence}" for v in violations[:25]
    )


def test_research_package_is_in_scope_when_present():
    """The Agent 19 research package must be scanned, not skipped."""
    package = REPO_ROOT / "docs" / "research" / "agent-19"
    if not package.is_dir():
        pytest.skip("research package not present in this tree")
    scanned = {str(p.relative_to(REPO_ROOT)) for p in iter_scannable_files(REPO_ROOT)}
    assert any(path.startswith("docs/research/agent-19/") for path in scanned)
