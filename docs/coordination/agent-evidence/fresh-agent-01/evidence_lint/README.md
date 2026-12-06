# Fresh-01 — evidence provenance checker (prototype)

Read-only tooling for Issue #77, lane "Evidence provenance and same-SHA
reproducibility". Nothing here touches `arion/`, `tests/`, `.github/`, ADRs, the
shared gate modules or Agent 27's manifest.

| File | Purpose |
|---|---|
| `provenance_claim.schema.json` | JSON Schema for one claim record: pin, command, environment, exit code, counts, node IDs, CI evidence, codes, verdict |
| `evidence_lint.py` | Deterministic offline linter. Reads documents **out of git objects**, emits claim records, applies rules E001–E014 / N001–N002, and runs a seeded self-test |
| `corpus/seeded/` | 12 documents: 1 clean control, 1 false-positive control, 10 single-defect seeds |
| `corpus/real-corpus.json` | 11 published coordination documents, referenced by commit + path (never copied) |
| `triage.py` | Mechanical classification of the linter's E007/E009 flags |
| `triage-manual.md` | Hand adjudication of 16 sampled flags |
| `selftest.log`, `real-corpus.log`, `real-corpus.json`, `triage.csv` | Pinned outputs |

## Usage

```bash
# false-negative / false-positive contract (exit 0 = every seed caught, controls clean)
python3 evidence_lint.py --selftest

# one document, as it exists at one commit
python3 evidence_lint.py --doc docs/coordination/agent-reports/X.md --commit <sha40>

# a corpus, at three pin scopes, with a machine-readable result
python3 evidence_lint.py --corpus corpus/real-corpus.json --pin-scope block
python3 evidence_lint.py --corpus corpus/real-corpus.json --pin-scope section
python3 evidence_lint.py --corpus corpus/real-corpus.json --pin-scope document --compact --json out.json

# working-copy mode (NOT provenance-grade: the file is not yet in a commit)
python3 evidence_lint.py --file path/to/draft.md

# flag triage
python3 triage.py > triage.csv
```

## Rules

| Code | Meaning | Level |
|---|---|---|
| E001 | quantitative/result claim with no pin at all | FAIL if release-critical, else WARN |
| E002 | evidence pinned to a branch, PR or range instead of a commit | FAIL |
| E003 | 40-hex commit not present in the local object DB (cannot be checked offline) | WARN |
| E004 | counts from more than one tree aggregated into one number | FAIL |
| E005 | CI/actions success asserted with no run id or URL | FAIL |
| E006 | counts with no skip/xfail accounting at all | WARN → FAIL if release-critical |
| E007 | named gate declared passing without an exact `path::test` node ID | WARN → FAIL if release-critical |
| E008 | cited evidence path absent from the document's commit | WARN |
| E009 | skip/xfail/not-run described as a pass | FAIL |
| E010–E012 | run claim without command / environment / exit code | WARN |
| E013 | node ID's test function absent from the pinned tree | WARN |
| E014 | claim inherits only a document-level pin (or an ambiguous multi-SHA snapshot) | WARN |
| N001/N002 | suppressed: explicitly disclaimed pooling; expected xfail wording | INFO |

## Design position (measured, not assumed)

Prose linting caught **11/11** seeded defects but had precision around **20–30 %**
on real documents, and two independent classification passes disagreed with a
hand reading on roughly half the flags. The tool is therefore a **question
generator**, not a judge:

- A `FAIL` is a request for the author to add a pin, a node ID or a run URL.
- A `PASS` means "checkable as written", **not** "verified by an independent party".
- No release decision may cite a lint `FAIL` without a human adjudication line,
  and no release decision may cite a lint `PASS` as evidence of correctness.

The durable fix is structural: each claim should carry its own
`{source_sha, command, environment, exit_code, counts{passed,failed,skipped,xfailed}, node_ids[]}`
record — the schema in this directory — and CI gates should read JUnit XML, not
prose.
