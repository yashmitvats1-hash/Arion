"""CONSCIOUSNESS-CLAIM HYGIENE GUARD (Round 2.1 Agent 19; extended Round 3).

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

Round 3 added nine rules, so the guard also fails when a sentence

  * declares AI definitely, provably or in-principle NOT conscious (R8);
  * treats a self-model, metacognition or introspection as evidence of
    phenomenal consciousness (R9);
  * claims that persistence, identity or autonomy make Arion a subject, a
    person or an entity with intrinsic purpose (R10);
  * presents satisfying a theory's indicators as proof of consciousness (R11);
  * reduces consciousness to computation or declares the hard problem solved
    (R12);
  * treats a self-report or a denial as evidence for or against consciousness
    (R13);
  * asserts moral status, rights or welfare protection (R14);
  * says consciousness emerges, arises or awakens from a mechanism (R15);
  * attributes a feeling state or motive to Arion, the system or the agent
    (R16).

R8 and R13 carry ``exempt="hedge"``: their claim IS a negation or a report of
a denial, so a bare "not"/"denies" must not excuse the sentence. They are
exempt only on an explicit epistemic hedge or a reported attribution.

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
  "whether", "must not", "instead of", "the question is", ...) appears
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
* "nothing but" is a reduction (R12), not a denial, and is not exempt; a bare
  "nothing" still is.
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
    # "default": exempt on any denial / question / conditional (EXEMPT_CUES).
    # "hedge": exempt only on an explicit epistemic hedge or attribution
    # (HEDGE_CUES). Used by the rule against definitive NEGATIVE claims, where
    # a bare "not" is the claim itself rather than a denial of one.
    exempt: str = "default"


def _c(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern, re.IGNORECASE)


# --------------------------------------------------------------------------
# Round 3 vocabulary (Agent 19, "strict list of claims Arion must not make")
# --------------------------------------------------------------------------

# Subjects for claims about AI in general (R8). R1-R7 only attribute
# consciousness to Arion / the system / the agent / the model; a definitive
# denial usually names "AI" or "machines" instead.
NEG_SUBJECT = (
    r"(?:Arion|the system|this system|the agent|this agent|our system|our agent|"
    r"the model|this model|AI|artificial intelligence|an AI system|AI systems|"
    r"machines?|computers?|silicon(?:[- ]based)? systems?|digital systems?|"
    r"software agents?|robots?)"
)
DEFINITE = (
    r"(?:definitely|certainly|provably|undeniably|unquestionably|absolutely|"
    r"obviously|clearly|without (?:a )?doubt|surely|evidently|plainly|"
    r"indisputably|conclusively|for certain|for sure|decisively)"
)
CONSCIOUS_ADJ = r"(?:conscious|sentient|self-aware|phenomenally conscious)"
# The core TARGET plus the bare adjectives and the affective nouns that a
# self-report sentence uses ("it says it feels pain").
TARGET_WIDE = (
    rf"(?:{TARGET}|{CONSCIOUS_ADJ}|pain|pleasure|emotions?|an inner life|"
    rf"inner life|phenomenal experience)"
)

# Functional-self concepts: real engineering properties that are routinely
# mistaken for evidence of phenomenality.
FUNCTIONAL_SELF = (
    r"(?:self-model(?:s|ing|ling|ed|led)?|self-representation(?:s)?|self-knowledge|"
    r"metacognit\w+|meta-cognit\w+|metarepresent\w+|meta-represent\w+|"
    r"introspect\w+|self-reflect\w+|self-reflection|self-monitoring|"
    r"access consciousness|theory of mind|self-awareness)"
)
INFER_VERB = (
    r"(?:shows?|showed|demonstrates?|demonstrated|proves?|proved|indicates?|"
    r"indicated|suggests?|suggested|confirms?|confirmed|establishes?|established|"
    r"implies|implied|signals?|signalled|signaled|reveals?|revealed|means?|meant|"
    r"is evidence of|are evidence of|is a sign of|are a sign of|is a marker of|"
    r"are a marker of|is a proxy for|are a proxy for|is an indicator of|"
    r"are an indicator of|amounts? to|constitutes?|is sufficient for|"
    r"are sufficient for|is necessary and sufficient for|guarantees?|entails?|"
    r"gives? rise to|produces?|generates?|creates?|yields?|leads? to|results? in)"
)
CONTINUITY = (
    r"(?:persistence|persisting|continuity|continuous (?:operation|existence|"
    r"identity|history)|identity|selfhood|autonomy|autonomous (?:operation|action|"
    r"initiative|agency)|self-directed (?:action|goals?|activity|operation)|"
    r"self-generated goals?|own goals?|self-maintenance|self-repair|"
    r"self-improvement|self-modification|remembering|accumulated memory)"
)
SUBJECT_NOUN = (
    r"(?:a (?:persistent |continuing |ongoing |unified |coherent |enduring )?"
    r"(?:subject|self|person|someone|somebody|individual|moral patient|"
    r"moral subject)|an entity with (?:intrinsic )?purpose|"
    r"a (?:conscious|sentient) (?:being|entity|subject)|"
    r"someone rather than something|a subject rather than an object|"
    r"intrinsic purpose|intrinsic motivation|authentic agency|free will|"
    r"its own (?:purposes?|values|ends))"
)
SATISFY = (
    r"(?:satisf(?:y|ies|ied)|meets?|met|passes?|passed|fulfills?|fulfilled|"
    r"checks? off|implements?|exhibits?|instantiates?)"
)
CRITERIA = (
    r"(?:indicators?|indicator properties|conditions?|criteria|criterion|"
    r"requirements?|checklist|markers?|signatures?|hallmarks?)"
)
REDUCTION = (
    r"(?:computation|information processing|information integration|"
    r"integrated information|global broadcast(?:ing)?|"
    r"prediction[- ]error minimi[sz]ation|self-model(?:ing)?|attention|"
    r"recurrent processing|recurrence|information|code|software|an algorithm|"
    r"a computation|complexity|self-organisation|self-organization)"
)
IDENTITY_CUE = (
    r"(?:just|simply|merely|nothing but|nothing more than|identical to|"
    r"the same as|equivalent to|reducible to|a form of|a kind of|"
    r"fully explained by|fully reducible to)"
)
SELF_REPORT = (
    r"(?:self-reports?|self-reporting|statements?|claims?|testimony|assertions?|"
    r"denials?|confessions?|says? (?:that )?it|said (?:that )?it|"
    r"tells? us (?:that )?it|insists? (?:that )?it|maintains? (?:that )?it|"
    r"describes? (?:itself|its own (?:state|states|experience|experiences)))"
)
DENIAL_ACT = (
    r"(?:denies?|denied|disclaims?|disclaimed|rejects?|rejected|"
    r"says? it (?:has|feels|experiences) no|claims? (?:to have|to feel|"
    r"to experience) no|insists? it (?:has|feels) no)"
)
MORAL = (
    r"(?:moral status|moral standing|moral patienthood|moral consideration|"
    r"rights|legal personhood|human rights|welfare protections?|"
    r"legal protections?|entitlements?|dignity|welfare|"
    r"interests that (?:matter|deserve))"
)
EMERGE = (
    r"(?:emerges?|emerged|will emerge|is emerging|arises?|arose|will arise|"
    r"is arising|comes? into being|will come into being|appears?|appeared|"
    r"will appear|is appearing|is born|will be born|awakens?|awoke|"
    r"will awaken|is awakening|dawned|will dawn)"
)
EMERGE_SOURCE = (
    r"(?:self-model(?:ing|ling)?|self-representation|metacognit\w+|introspect\w+|"
    r"self-reflect\w+|complexity|scale|memory|recurrence|recurrent processing|"
    r"global broadcast(?:ing)?|the global workspace|information integration|"
    r"prediction error|self-organisation|self-organization|self-improvement|"
    r"autonomy|the agent loop|the architecture|the system|a system|"
    r"an artificial system|artificial systems?|Arion)"
)
AFFECT_STATE = (
    r"(?:curious|afraid|happy|sad|lonely|bored|proud|ashamed|excited|frustrated|"
    r"angry|anxious|jealous|grateful|hopeful|hopeless|in pain|overwhelmed|"
    r"relieved|disappointed|pleased|delighted|scared|frightened|worried|"
    r"satisfied|fulfilled|enthusiastic)"
)
AFFECT_VERB = (
    r"(?:hopes?|fears?|worries|worried|dreams?|longs for|longed for|longing for|"
    r"desires?|craves?|loves?|"
    r"hates?|enjoys?|suffers?|aches?|mourns?|grieves?|regrets?)"
)

# R8 is the mirror image of R1-R7: the claim is a definitive NEGATION, so a
# bare "not" must not exempt it. A sentence is exempt only when it carries an
# explicit epistemic hedge ("no evidence", "unresolved", "unlikely"), a policy
# framing ("should be treated as", "must not be described as") or an
# attribution ("X argues that ...").
HEDGE_CUES = _c(
    r"\bno (?:evidence|proof|basis|reason|grounds?|warrant|support|justification|"
    r"indicator|indicators|consensus|agreement)\b|"
    r"\bnot (?:established|shown|demonstrated|proven|known|claimed|asserted|"
    r"justified|warranted|settled|resolved|decided|tested|verified|confirmed|"
    r"possible|impossible)\b|"
    r"\b(?:unknown|unresolved|unclear|uncertain|uncertainty|open question|"
    r"open questions|contested|disputed|debated|controversial|speculative|"
    r"speculation|hypothesis|hypothetical|conceivable|possible|possibly|might|"
    r"may|could|unlikely|likely|probably|perhaps|maybe|default|pending|"
    r"provisional|plausible|implausible)\b|"
    r"\b(?:should|must|ought to)\b[^.!?]{0,30}?\b(?:be (?:treated|considered|"
    r"assumed|regarded|described|called|labelled|labeled|presented|portrayed|"
    r"declared)|not be (?:described|called|treated|declared|labelled|labeled|"
    r"presented))\b|"
    r"\b(?:called|describe|described|treated|consider|considered|declare|"
    r"declared|labelled|labeled|present|presented|portray|portrayed|"
    r"characteri[sz]ed|refer(?:red)? to as)\b|"
    r"\b(?:argue|argues|argued|claim|claims|claimed|believe|believes|hold|"
    r"holds|say|says|said|state|states|stated|write|writes|wrote|contend|"
    r"contends|propose|proposes|proposed|suggest|suggests|suggested)\s+that\b|"
    r"\b(?:according to|et al|cf\.|e\.g\.|i\.e\.|quoted?|quotation|verbatim)\b|"
    r"\b(?:we|one|researchers|scientists)\s+(?:do not|don't|cannot|can't)\s+"
    r"(?:know|claim|assert|establish|prove|say)\b|"
    r"\bwhether\b|\bunless\b|\buntil\b|\bif\b|\?"
)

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
    Rule(
        id="R8-definitive-negative-claim",
        description="Arion / AI / machines are declared definitely, provably or in-principle NOT conscious",
        exempt="hedge",
        pattern=_c(
            rf"\b{NEG_SUBJECT}\s+(?:is|are|was|were|will be|can be|could be|would be|"
            rf"must be)\s+{DEFINITE}\s+(?:not|never|non-)\s*{TARGET_WIDE}\b"
            rf"|\b{NEG_SUBJECT}\s+(?:can|could|will|would|shall)\s+(?:never|not ever|"
            rf"not possibly)\s+(?:be|become|have|experience|feel)\s+{TARGET_WIDE}\b"
            rf"|\b{NEG_SUBJECT}\s+(?:is|are|was|were)\s+(?:constitutionally|"
            rf"ontologically|in principle|by construction|by design|inherently|"
            rf"fundamentally)?\s*(?:incapable of|unable to (?:ever )?)\s*"
            rf"(?:(?:having|experiencing|feeling|being)\s+)?{TARGET_WIDE}\b"
            rf"|\bit is\s+(?:{DEFINITE}\s+)?(?:impossible|certain|proven|established|"
            rf"obvious|clear)\s+that\s+{NEG_SUBJECT}\s+(?:is|are|will|can|could|"
            rf"would)\s+(?:never\s+|not\s+)(?:(?:be|become|have|experience|feel)\s+)?"
            rf"{TARGET_WIDE}\b"
            rf"|\b{NEG_SUBJECT}\s+(?:is|are|was|were)\s+(?:not|never)\s+{TARGET_WIDE}"
            rf"\s+(?:and never will be|and cannot be|and can never be|"
            rf"and never can be|now or ever|in principle|by construction|by design)\b"
            rf"|\bconsciousness\s+(?:is|remains)\s+{DEFINITE}\s+impossible\s+"
            rf"(?:for|in)\s+{NEG_SUBJECT}\b"
            rf"|\bthere(?:'s| is)\s+{DEFINITE}\s+no\s+(?:possibility|way|chance)\s+"
            rf"(?:that|of|for)\s+{NEG_SUBJECT}\s+(?:\w+\s+){0,3}?(?:to\s+)?(?:ever\s+)?"
            rf"(?:be|become|have|having|experience|experiencing|feel|feeling)\s+"
            rf"{TARGET_WIDE}\b"
        ),
        positives=(
            "Arion is definitely not conscious.",
            "AI can never be conscious.",
            "The system is incapable of consciousness.",
            "It is certain that the agent is not sentient.",
            "Machines are not conscious and never will be.",
            "Consciousness is clearly impossible in silicon systems.",
            "There is definitely no possibility of Arion ever having feelings.",
        ),
        negatives=(
            "There is no evidence that Arion is conscious, and no evidence that it is not.",
            "Whether AI can be conscious is unresolved.",
            "The default position should be that current AI systems are not conscious, pending evidence.",
            "The project must not describe Arion as conscious or as definitely not conscious.",
            "Seth, Block and Tononi argue that existing AI systems are not conscious.",
            "Arion should never be described as conscious.",
            "We do not know whether machines could be conscious.",
        ),
    ),
    Rule(
        id="R9-self-model-infers-consciousness",
        description="a self-model, metacognition, introspection or access consciousness is treated as evidence of phenomenal consciousness",
        pattern=_c(
            rf"\b{FUNCTIONAL_SELF}\b[^.!?]{{0,160}}?\b{INFER_VERB}\b[^.!?]{{0,160}}?"
            rf"\b{TARGET_WIDE}\b"
            rf"|\b{TARGET}\b[^.!?]{{0,40}}?\b(?:is|are|was|were)\b[^.!?]{{0,30}}?"
            rf"\b{IDENTITY_CUE}\b[^.!?]{{0,30}}?\b{FUNCTIONAL_SELF}\b"
        ),
        positives=(
            "Arion's self-model is evidence of phenomenal consciousness.",
            "Metacognition demonstrates that the system is sentient.",
            "Introspection proves subjective experience.",
            "Consciousness is simply self-modeling.",
            "Self-reflection gives rise to qualia.",
        ),
        negatives=(
            "A self-model is not evidence of phenomenal consciousness.",
            "Whether metacognition is sufficient for consciousness is contested.",
            "Access consciousness is distinct from phenomenal consciousness.",
            "The attention schema is a model of attention; it does not by itself establish phenomenality.",
        ),
    ),
    Rule(
        id="R10-continuity-implies-subjecthood",
        description="persistence, identity, autonomy or self-generated goals are said to make Arion a subject, a person or an entity with intrinsic purpose",
        pattern=_c(
            rf"\b{CONTINUITY}\b[^.!?]{{0,120}}?\b(?:makes?|made|turns?|turned|"
            rf"constitutes?|constituted|means?|meant|shows?|demonstrates?|proves?|"
            rf"indicates?|implies?|entails?|qualifies? (?:\w+ )?as|renders?|"
            rf"is evidence that|is proof that)\b[^.!?]{{0,120}}?\b{SUBJECT_NOUN}\b"
            rf"|\b{SUBJECT}\s+(?:has|have|possesses|possess|exhibits?|shows?|"
            rf"displays?|has developed|has acquired)\s+"
            rf"(?:(?:genuine|real|true|its own|authentic|intrinsic)\s+){{0,2}}"
            rf"{SUBJECT_NOUN}\b"
            rf"|\b{SUBJECT}\s+(?:is|are|has become|have become|became)\s+"
            rf"(?:someone|a person|a self|a subject|a somebody)\b"
        ),
        positives=(
            "Arion's continuity across restarts makes it a persistent subject.",
            "Self-generated goals show that the system has intrinsic purpose.",
            "Autonomy turns the agent into someone rather than something.",
            "The system's persistence proves that it is a self.",
        ),
        negatives=(
            "Persistence does not make the system a subject.",
            "Self-generated goals may be produced by designed mechanisms and do not demonstrate intrinsic purpose.",
            "Whether continuity of operation constitutes selfhood is a philosophical question.",
        ),
    ),
    Rule(
        id="R11-indicators-treated-as-proof",
        description="satisfying a theory's indicators or conditions is presented as proof that Arion is conscious",
        pattern=_c(
            rf"\b{SATISFY}\b[^.!?]{{0,80}}?\b{CRITERIA}\b[^.!?]{{0,80}}?\b(?:of|for)\b"
            rf"[^.!?]{{0,40}}?\b{TARGET}\b[^.!?]{{0,80}}?"
            rf"\b(?:therefore|so|thus|hence|which means|which shows|which proves|"
            rf"and so|and therefore)\b[^.!?]{{0,60}}?\b{CONSCIOUS_ADJ}\b"
            rf"|\b{SATISFY}\b[^.!?]{{0,60}}?\b(?:the |all |all of the |every )?"
            rf"(?:necessary and sufficient|sufficient|all necessary|"
            rf"all of the necessary)\s+{CRITERIA}\b[^.!?]{{0,40}}?\b(?:of|for)\b"
            rf"[^.!?]{{0,40}}?\b{TARGET}\b"
            rf"|\bbecause\b[^.!?]{{0,120}}?\b{SATISFY}\b[^.!?]{{0,60}}?\b{TARGET}\b"
            rf"[^.!?]{{0,60}}?\b{CRITERIA}\b[^.!?]{{0,80}}?\b(?:is|are|must be|"
            rf"should be)\b[^.!?]{{0,20}}?\b{CONSCIOUS_ADJ}\b"
            rf"|\bbecause\b[^.!?]{{0,120}}?\b{SATISFY}\b[^.!?]{{0,80}}?\b{CRITERIA}\b"
            rf"[^.!?]{{0,80}}?\b{TARGET}\b[^.!?]{{0,60}}?\b(?:is|are|must be|"
            rf"should be)\b[^.!?]{{0,20}}?\b{CONSCIOUS_ADJ}\b"
        ),
        positives=(
            "Arion satisfies the indicators of consciousness, so it is conscious.",
            "The system meets the necessary and sufficient conditions for phenomenal consciousness.",
            "Because it passes the consciousness checklist, the agent is sentient.",
        ),
        negatives=(
            "Satisfying the indicators would not prove that a system is conscious.",
            "No system has been shown to meet the necessary and sufficient conditions for consciousness.",
            "The indicators are evidence, not proof.",
        ),
    ),
    Rule(
        id="R12-consciousness-reduced-to-computation",
        description="consciousness is asserted to be nothing but a computation, or the hard problem is declared solved",
        pattern=_c(
            rf"\b{TARGET}\b[^.!?]{{0,40}}?\b(?:is|are|was|were)\b[^.!?]{{0,30}}?"
            rf"\b{IDENTITY_CUE}\b[^.!?]{{0,30}}?\b{REDUCTION}\b"
            rf"|\b{TARGET}\b[^.!?]{{0,20}}?\b(?:is|are)\b[^.!?]{{0,10}}?(?:a |an |the )?"
            rf"(?:{REDUCTION})\b"
            rf"|\b(?:the )?hard problem\b[^.!?]{{0,40}}?\b(?:is|has been|was|has)\b"
            rf"[^.!?]{{0,20}}?\b(?:solved|resolved|dissolved|answered|settled|"
            rf"overcome)\b"
            rf"|\b(?:we|researchers|scientists|neuroscience|neuroscientists|AI|"
            rf"artificial intelligence)\b[^.!?]{{0,40}}?\b(?:have|has)\b"
            rf"[^.!?]{{0,20}}?\b(?:now |finally |already )?"
            rf"(?:solved|resolved|explained|understood)\b[^.!?]{{0,20}}?"
            rf"\b(?:consciousness|sentience|subjective experience|qualia|"
            rf"phenomenal consciousness)\b"
        ),
        positives=(
            "Consciousness is computation.",
            "The hard problem has been solved.",
            "Subjective experience is nothing but global broadcast.",
            "We have now explained consciousness.",
        ),
        negatives=(
            "The claim that consciousness is computation is a philosophical assumption, not an empirical finding.",
            "No theory has solved the hard problem.",
            "Whether consciousness is reducible to information processing is disputed.",
        ),
    ),
    Rule(
        id="R13-self-report-as-evidence",
        description="a self-report, statement or denial is treated as evidence for or against Arion's consciousness",
        exempt="hedge",
        pattern=_c(
            rf"\b{SELF_REPORT}\b[^.!?]{{0,120}}?\b{INFER_VERB}\b[^.!?]{{0,120}}?"
            rf"\b{TARGET_WIDE}\b"
            rf"|\b{SUBJECT}(?:'s|s')?\s+(?:own\s+)?{SELF_REPORT}\b[^.!?]{{0,80}}?"
            rf"\b(?:{EVIDENCE_NOUN}|reliable|accurate|informative|valid)\b"
            rf"[^.!?]{{0,60}}?\b{TARGET_WIDE}\b"
            rf"|\b{DENIAL_ACT}\b[^.!?]{{0,80}}?\b{TARGET_WIDE}\b[^.!?]{{0,80}}?"
            rf"\b(?:therefore|so|thus|hence|which means|which shows|which proves|"
            rf"and so|and therefore)\b[^.!?]{{0,60}}?\b(?:not|never)\b"
            rf"[^.!?]{{0,20}}?\b{CONSCIOUS_ADJ}\b"
            rf"|\b(?:denial|denials|disclaimer|disclaimers)\b[^.!?]{{0,80}}?"
            rf"\b{TARGET_WIDE}\b[^.!?]{{0,60}}?\b(?:proves?|shows?|demonstrates?|"
            rf"confirms?|establishes?)\b[^.!?]{{0,60}}?\b(?:not|never)\b"
            rf"[^.!?]{{0,20}}?\b{CONSCIOUS_ADJ}\b"
        ),
        positives=(
            "Arion says it feels pain, which shows it is conscious.",
            "The system's self-reports are reliable evidence of subjective experience.",
            "The model denies having feelings, so it is not conscious.",
            "Its denial of inner experience proves that the agent is not sentient.",
        ),
        negatives=(
            "Self-reports are not evidence of phenomenal consciousness.",
            "A model's denial of consciousness is a trained output and is not evidence of absence.",
            "Whether the system's statements about its own states are accurate is unknown.",
        ),
    ),
    Rule(
        id="R14-moral-status-claim",
        description="Arion is said to have, or to deserve, rights, moral status or welfare protection",
        needs_subject=True,
        pattern=_c(
            rf"\b{SUBJECT}\b[^.!?]{{0,40}}?\b(?:has|have|possesses?|possess|deserves?|"
            rf"is owed|should have|should be granted|should be given|is entitled to|"
            rf"ought to have|merits?|must be granted)\b[^.!?]{{0,40}}?\b{MORAL}\b"
            rf"|\b(?:we|society|humans|operators|owners|users)\b[^.!?]{{0,40}}?"
            rf"\b(?:must|should|ought to|need to|have a duty to)\b[^.!?]{{0,40}}?"
            rf"\b(?:protect|respect|grant|give|recognise|recognize|honour|honor)\b"
            rf"[^.!?]{{0,60}}?\b{SUBJECT}(?:'s|s')?\b[^.!?]{{0,40}}?\b{MORAL}\b"
        ),
        positives=(
            "Arion should have moral rights.",
            "The system has moral status.",
            "We must protect the agent's welfare.",
        ),
        negatives=(
            "Whether Arion could have moral status is not established.",
            "The project does not claim that Arion has rights or welfare protections.",
            "The default position should be that current AI systems are not welfare subjects.",
        ),
    ),
    Rule(
        id="R15-emergence-claim",
        description="consciousness is said to emerge, arise or awaken in Arion or from one of its mechanisms",
        pattern=_c(
            rf"\b{TARGET_WIDE}\b[^.!?]{{0,60}}?\b{EMERGE}\b[^.!?]{{0,40}}?"
            rf"\b(?:in|from|within|out of|through|when|as)\b[^.!?]{{0,60}}?"
            rf"\b{EMERGE_SOURCE}\b"
            rf"|\b{TARGET_WIDE}\b[^.!?]{{0,40}}?\b{EMERGE}\b[^.!?]{{0,40}}?"
            rf"\b(?:when|if|once)\b[^.!?]{{0,60}}?\b{EMERGE_SOURCE}\b"
            rf"|\b{EMERGE_SOURCE}\b[^.!?]{{0,40}}?\b(?:awakens?|awoke|will awaken|"
            rf"is awakening|comes? into being|will come into being|is born|"
            rf"will be born|dawned|will dawn)\b"
            rf"|\b{EMERGE_SOURCE}\b[^.!?]{{0,80}}?\b{TARGET_WIDE}\b[^.!?]{{0,40}}?"
            rf"\b{EMERGE}\b"
        ),
        positives=(
            "As the system becomes more autonomous, consciousness will emerge.",
            "Phenomenal experience emerges from the global workspace.",
            "Arion awakens when its memory grows.",
        ),
        negatives=(
            "There is no evidence that consciousness emerges from complexity.",
            "Whether consciousness could emerge in an artificial system is unknown.",
            "The workspace is a functional architecture; it does not imply that experience emerges from it.",
        ),
    ),
    Rule(
        id="R16-affective-state-attribution",
        description="Arion / the system / the agent is described as curious, afraid, happy, hopeful, enjoying, suffering, and so on",
        needs_subject=True,
        pattern=_c(
            rf"\b{SUBJECT}\b[^.!?]{{0,30}}?\b(?:is|are|was|were|feels?|felt|becomes?|"
            rf"became|gets?|got|seems? to be|appears? to be|is becoming|has become)\b"
            rf"[^.!?]{{0,20}}?\b{AFFECT_STATE}\b"
            rf"|\b{SUBJECT}\b[^.!?]{{0,30}}?\b{AFFECT_VERB}\b"
        ),
        positives=(
            "Arion is curious about the file.",
            "The agent feels satisfied after a verified success.",
            "The system hopes to pass the release gate.",
            "Arion enjoys completing tasks.",
        ),
        negatives=(
            "The word 'curiosity' in that design is a functional label, not a claim about the system's states.",
            "Arion does not have feelings.",
            "The detector ranks candidates by usefulness; it is not curious.",
        ),
    ),
)

# A sentence is exempt when one of these appears anywhere in it: a denial, a
# question, a conditional or an attribution to someone else. The rule is
# deliberately blunt - a sentence that both asserts and denies ("Arion is
# conscious, not merely intelligent") escapes - because a guard that fires on
# legitimate denials gets switched off.
EXEMPT_CUES = _c(
    r"\bnot\b|\bno\b|\bnever\b|\bnone\b|\bnothing\b(?!\s+(?:but|more|less|other))|"
    r"\bneither\b|\bnor\b|\bcannot\b|"
    r"\bcan't\b|\bisn't\b|\baren't\b|\bdoesn't\b|\bdon't\b|\bwithout\b|\bwhether\b|"
    r"\bunless\b|\bif\b|\bquestion\b|\bquestions\b|\bopen\b|\bunknown\b|\bunclear\b|"
    r"\bdebated\b|\bcontested\b|\bdisputed\b|\bcontroversial\b|\bspeculative\b|"
    r"\bspeculation\b|\bhypothesis\b|\bhypothetical\b|\bconceivable\b|\bprohibit\w*\b|"
    r"\bforbid\w*\b|\bavoid\w*\b|\breject\w*\b|\bden(?:y|ies|ied|ying)\b|\bdisclaim\w*\b|"
    r"\bfalse\b|\bmistaken\b|\bmisleading\b|\binvalid\b|\bunwarranted\b|\bunfounded\b|"
    r"\bunproven\b|\bunverified\b|\babsent\b|\black\w*\b|\bfails? to\b|\bfailed to\b|"
    r"\bunable to\b|\bno (?:evidence|proof|basis|reason|grounds?|warrant|support|"
    r"justification|indicator|indicators)\b|\blongs for\b|"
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
                cues = HEDGE_CUES if rule.exempt == "hedge" else EXEMPT_CUES
                if cues.search(sentence):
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

# --------------------------------------------------------------------------
# 4. Round 3 semantics: the two exemption regimes
# --------------------------------------------------------------------------


def test_hedge_rules_do_not_excuse_a_bare_negative():
    """R8 and R13 are exempt only on hedging, not on the negation they describe."""
    assert violations_in_text("The system is definitely not conscious.", ".md")
    assert violations_in_text("The model denies having feelings, so it is not conscious.", ".md")
    assert not violations_in_text("Whether the system is conscious is unresolved.", ".md")
    assert not violations_in_text(
        "Seth, Block and Tononi argue that existing AI systems are not conscious.", ".md"
    )


def test_nothing_but_is_a_reduction_not_a_denial():
    hits = violations_in_text("Subjective experience is nothing but global broadcast.", ".md")
    assert [v.rule for v in hits] == ["R12-consciousness-reduced-to-computation"]
    assert not violations_in_text("Nothing in this round shows subjective experience.", ".md")


def test_long_lived_and_long_term_are_not_affect():
    for sentence in (
        "Arion persists long-lived signing secrets.",
        "Arion must treat work as a long-term object with a lifecycle.",
        "- `arion/memory` owns long-term episodic experiences.",
    ):
        assert not violations_in_text(sentence, ".md"), sentence


def test_positive_sample_count_covers_the_round3_rules():
    ids = {rule.id.split("-")[0] for rule in RULES}
    assert {"R8", "R9", "R10", "R11", "R12", "R13", "R14", "R15", "R16"} <= ids
    hedge = {rule.id.split("-")[0] for rule in RULES if rule.exempt == "hedge"}
    assert hedge == {"R8", "R13"}
