"""Agent 10, Round 3 — benchmark catalogue parity (isolated, test-only).

`docs/agent10-skill-acquisition-benchmarks.md` states that it is generated from
`docs/schemas/agent10/benchmarks.json` "so the two cannot diverge". No generator
is checked in, so this test makes the claim enforceable: it fails if the JSON,
the benchmarks document and the Round 3 report disagree on any id, title,
category, phase or count, and it checks the manifest layer (schemas valid,
examples valid) when `jsonschema` is importable.

No production code is touched.

Run:  python -m pytest tests/test_agent10_benchmark_catalog_parity.py -q
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCHEMA_DIR = REPO / "docs/schemas/agent10"
CATALOGUE = SCHEMA_DIR / "benchmarks.json"
BENCHMARKS_MD = REPO / "docs/agent10-skill-acquisition-benchmarks.md"
ROUND3_MD = REPO / "docs/agent10-round3-skill-acquisition.md"

DISPLAY = {
    "declaration": "Declaration and registration",
    "planning": "Planning and parameter validation",
    "sandbox": "Sandbox qualification",
    "versioning": "Versioning and compatibility",
    "failure-recovery": "Failure detection and recovery",
    "selection": "Selection, confidence and grants",
    "authority": "Authority boundary",
    "governance": "Governance",
}
PHASES = {"M10-A", "M10-B", "M10-C", "M10-D", "M10-E", "M10-F", "M10-G"}
REQUIRED_KEYS = ("id", "title", "category", "measures", "fixture", "procedure",
                 "pass_criteria", "catches", "controls", "automation", "phase")
MINIMUM_SCENARIOS = 30

HEADING_RE = re.compile(r"^### (B\d{2}) — (.+)$", re.M)
SUMMARY_ROW_RE = re.compile(r"^\| \*\*(B\d{2})\*\* \| (.+?) \| (.+?) \| (M10-[A-G]) \|$", re.M)
ROUND3_ROW_RE = re.compile(r"^\| \*{0,2}(B\d{2})\*{0,2} \| (.+?) \| (\S+) \| (M10-[A-G]) \|", re.M)
CATEGORY_ROW_RE = re.compile(r"^\| (.+?) \| (B\d{2}(?:[–-]B?\d{2})?(?:, B\d{2}(?:[–-]B?\d{2})?)*) \| (\d+) \| (.+?) \|$", re.M)
TOTAL_ROW_RE = re.compile(r"^\| \*\*Total\*\* \| B01–B(\d{2}) \| \*\*(\d+)\*\* \| \|$", re.M)


@pytest.fixture(scope="module")
def catalogue() -> list[dict]:
    return json.loads(CATALOGUE.read_text())


@pytest.fixture(scope="module")
def benchmarks_md() -> str:
    return BENCHMARKS_MD.read_text()


@pytest.fixture(scope="module")
def round3_md() -> str:
    return ROUND3_MD.read_text()


def _expand_ids(cell: str) -> set[str]:
    ids: set[str] = set()
    for token in cell.split(", "):
        token = token.strip()
        if "–" in token or "-" in token:
            dash = "–" if "–" in token else "-"
            first, last = token.split(dash)
            start = int(re.sub(r"\D", "", first))
            end = int(re.sub(r"\D", "", last))
            ids.update(f"B{n:02d}" for n in range(start, end + 1))
        else:
            ids.add(token)
    return ids


# --------------------------------------------------------------------------
# the catalogue itself
# --------------------------------------------------------------------------


def test_catalogue_has_at_least_thirty_contiguous_scenarios(catalogue):
    ids = [e["id"] for e in catalogue]
    assert len(ids) >= MINIMUM_SCENARIOS, f"only {len(ids)} benchmark scenarios"
    assert ids == [f"B{n:02d}" for n in range(1, len(ids) + 1)], "ids are not contiguous B01..Bnn"


def test_every_scenario_is_complete(catalogue):
    for e in catalogue:
        missing = [k for k in REQUIRED_KEYS if not e.get(k)]
        assert not missing, f"{e['id']} is missing {missing}"
        assert e["category"] in DISPLAY, f"{e['id']} has an unknown category {e['category']!r}"
        assert e["phase"] in PHASES, f"{e['id']} has an unknown phase {e['phase']!r}"
        assert isinstance(e["procedure"], list) and len(e["procedure"]) >= 1
        assert isinstance(e["pass_criteria"], list) and len(e["pass_criteria"]) >= 2


# --------------------------------------------------------------------------
# benchmarks document <-> catalogue
# --------------------------------------------------------------------------


def test_benchmarks_document_headings_match_the_catalogue(catalogue, benchmarks_md):
    headings = dict(HEADING_RE.findall(benchmarks_md))
    assert len(headings) == len(catalogue), "duplicate or missing '### Bnn — title' headings"
    for e in catalogue:
        assert headings.get(e["id"]) == e["title"], f"{e['id']} title differs"


def test_benchmarks_summary_table_matches_the_catalogue(catalogue, benchmarks_md):
    rows = {m.group(1): m.groups()[1:] for m in SUMMARY_ROW_RE.finditer(benchmarks_md)}
    assert len(rows) == len(catalogue), "summary table does not have one row per scenario"
    for e in catalogue:
        title, category, phase = rows[e["id"]]
        assert title == e["title"], f"{e['id']} title differs in the summary table"
        assert category == DISPLAY[e["category"]], f"{e['id']} category differs"
        assert phase == e["phase"], f"{e['id']} phase differs"


def test_benchmarks_category_table_counts_match_the_catalogue(catalogue, benchmarks_md):
    rows = CATEGORY_ROW_RE.findall(benchmarks_md)
    by_display = {name: set() for name in DISPLAY.values()}
    for e in catalogue:
        by_display[DISPLAY[e["category"]]].add(e["id"])
    seen: set[str] = set()
    for name, ids_cell, count, _question in rows:
        if name not in by_display:
            continue
        ids = _expand_ids(ids_cell)
        assert ids == by_display[name], f"category {name!r} lists {sorted(ids)}"
        assert int(count) == len(ids), f"category {name!r} count {count} != {len(ids)}"
        seen |= ids
    assert seen == {e["id"] for e in catalogue}, "category table does not cover every scenario"


def test_benchmarks_total_row_matches_the_catalogue(catalogue, benchmarks_md):
    m = TOTAL_ROW_RE.search(benchmarks_md)
    assert m, "no total row"
    assert int(m.group(1)) == len(catalogue) == int(m.group(2))


# --------------------------------------------------------------------------
# Round 3 report <-> catalogue
# --------------------------------------------------------------------------


def test_round3_report_lists_every_scenario(catalogue, round3_md):
    rows = {m.group(1): m.groups()[1:] for m in ROUND3_ROW_RE.finditer(round3_md)}
    assert len(rows) == len(catalogue), "the Round 3 table does not have one row per scenario"
    for e in catalogue:
        title, category, phase = rows[e["id"]]
        assert title == e["title"], f"{e['id']} title differs in the Round 3 report"
        assert category == e["category"], f"{e['id']} category differs in the Round 3 report"
        assert phase == e["phase"], f"{e['id']} phase differs in the Round 3 report"


def test_round3_appendix_is_identical_to_the_benchmarks_section(benchmarks_md, round3_md):
    start = benchmarks_md.index("### B26")
    in_benchmarks = benchmarks_md[start:].rstrip("\n")
    start_r3 = round3_md.index("### B26")
    in_round3 = round3_md[start_r3:].rstrip("\n")
    assert in_round3 == in_benchmarks, "Appendix A diverged from the benchmarks document"


# --------------------------------------------------------------------------
# the manifest layer (skipped when jsonschema is unavailable)
# --------------------------------------------------------------------------


def test_manifest_schemas_and_examples_are_valid():
    jsonschema = pytest.importorskip("jsonschema")
    referencing = pytest.importorskip("referencing")
    from referencing.jsonschema import DRAFT202012

    docs = {p.name.replace(".schema.json", ""): json.loads(p.read_text())
            for p in SCHEMA_DIR.glob("*.schema.json")}
    assert len(docs) >= 8
    registry = referencing.Registry().with_resources([
        (d["$id"], referencing.Resource.from_contents(d, default_specification=DRAFT202012))
        for d in docs.values()
    ])
    for name, schema in docs.items():
        jsonschema.Draft202012Validator.check_schema(schema)
        assert schema["$schema"].endswith("2020-12/schema"), name

    alias = {"arion.tool": "tool-manifest", "arion.skill": "skill-manifest",
             "arion.workflow": "workflow-manifest", "arion.skill-state": "skill-state",
             "arion.authority-grant": "authority-grant",
             "arion.learned-procedure": "learned-procedure",
             "arion.sandbox-report": "sandbox-report"}
    examples = sorted((SCHEMA_DIR / "examples").glob("*.json"))
    assert len(examples) >= 9
    for path in examples:
        doc = json.loads(path.read_text())
        key = alias.get(str(doc.get("schema", "")).split("/")[0])
        assert key in docs, f"{path.name} declares an unknown schema id {doc.get('schema')!r}"
        errors = list(jsonschema.Draft202012Validator(docs[key], registry=registry).iter_errors(doc))
        assert not errors, f"{path.name}: {errors[0].message}"


def test_evaluation_plan_can_name_every_benchmark(catalogue):
    schema = json.loads((SCHEMA_DIR / "learned-procedure.schema.json").read_text())
    rule = schema["properties"]["evaluation_plan"]["properties"]["benchmarks"]
    assert rule["items"]["pattern"] == "^B[0-9]{2}$"
    assert rule["maxItems"] == len(catalogue), (
        "an evaluation plan must be able to name every catalogue entry"
    )


def test_skill_manifest_schema_has_no_optional_step_and_no_skill_step_kind():
    schema = json.loads((SCHEMA_DIR / "skill-manifest.schema.json").read_text())
    step = schema["$defs"]["step"]
    assert "optional" not in step["properties"], "a skill step must not be able to declare itself optional"
    assert step["properties"]["kind"]["enum"] == ["tool", "assert", "branch", "return"]
    assert step["properties"]["verification"]["$ref"].endswith("verification_spec")
    common = json.loads((SCHEMA_DIR / "common.schema.json").read_text())
    policies = common["$defs"]["verification_spec"]["properties"]["policy"]["enum"]
    assert policies == ["non_empty", "schema_keys", "write_verified", "append_verified"]
    assert common["$defs"]["risk"]["enum"] == ["none", "low", "medium", "high"]
    assert common["$defs"]["side_effects"]["enum"] == ["none", "read_only", "mutating", "irreversible"]


# --------------------------------------------------------------------------
# malformed manifests (skipped when jsonschema is unavailable)
# --------------------------------------------------------------------------

TOOL_EXAMPLE = "tool-filesystem-read.json"
SKILL_EXAMPLE = "skill-count-lines.json"

# (id, example file, mutation). Every mutation is a defect the CODE boundary
# accepts today (G1, G2, G3, G7) or a lifecycle violation, and the manifest
# layer must refuse it.
MALFORMED_MANIFESTS = [
    ("action-without-required-scope", TOOL_EXAMPLE,
     lambda d: d["actions"][0].pop("required_scope")),
    ("risk-outside-the-taxonomy", TOOL_EXAMPLE,
     lambda d: d["actions"][0].__setitem__("risk", "hgh")),
    ("side-effects-outside-the-taxonomy", TOOL_EXAMPLE,
     lambda d: d["actions"][0].__setitem__("side_effects", "Mutating")),
    ("param-type-outside-the-vocabulary", TOOL_EXAMPLE,
     lambda d: d["actions"][0]["param_schema"]["path"].__setitem__("type", "str")),
    ("verification-policy-outside-the-vocabulary", TOOL_EXAMPLE,
     lambda d: d["actions"][0]["default_verification"].__setitem__("policy", "looks_fine")),
    ("tool-status-outside-the-lifecycle", TOOL_EXAMPLE,
     lambda d: d.__setitem__("status", "reliable")),
    ("unknown-top-level-property", TOOL_EXAMPLE,
     lambda d: d.__setitem__("permissions", ["filesystem:write"])),
    ("no-actions", TOOL_EXAMPLE,
     lambda d: d.__setitem__("actions", [])),
    ("skill-step-kind-skill", SKILL_EXAMPLE,
     lambda d: d["steps"][0].__setitem__("kind", "skill")),
    ("skill-step-declares-itself-optional", SKILL_EXAMPLE,
     lambda d: d["steps"][0].__setitem__("optional", True)),
    ("skill-envelope-risk-outside-the-taxonomy", SKILL_EXAMPLE,
     lambda d: d["envelope"].__setitem__("max_risk", "extreme")),
    ("skill-requires-version-not-a-range", SKILL_EXAMPLE,
     lambda d: d["requires"][0].__setitem__("version", "latest")),
    ("skill-fallback-depth-above-the-maximum", SKILL_EXAMPLE,
     lambda d: d["failure_policy"].__setitem__("max_fallback_depth", 5)),
    ("skill-status-outside-the-lifecycle", SKILL_EXAMPLE,
     lambda d: d.__setitem__("status", "reliable")),
]


@pytest.mark.parametrize("case_id,example,mutate", MALFORMED_MANIFESTS, ids=[c[0] for c in MALFORMED_MANIFESTS])
def test_malformed_manifest_is_refused_by_the_schema(case_id, example, mutate):
    jsonschema = pytest.importorskip("jsonschema")
    referencing = pytest.importorskip("referencing")
    from referencing.jsonschema import DRAFT202012

    docs = {p.name.replace(".schema.json", ""): json.loads(p.read_text())
            for p in SCHEMA_DIR.glob("*.schema.json")}
    registry = referencing.Registry().with_resources([
        (d["$id"], referencing.Resource.from_contents(d, default_specification=DRAFT202012))
        for d in docs.values()
    ])
    key = "tool-manifest" if example == TOOL_EXAMPLE else "skill-manifest"
    original = json.loads((SCHEMA_DIR / "examples" / example).read_text())
    validator = jsonschema.Draft202012Validator(docs[key], registry=registry)
    assert list(validator.iter_errors(original)) == [], "the example itself must be valid"

    broken = json.loads(json.dumps(original))
    mutate(broken)
    errors = list(validator.iter_errors(broken))
    assert errors, f"{case_id}: the manifest schema accepted a malformed manifest"
