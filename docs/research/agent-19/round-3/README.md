# Agent 19 — Round 3: consciousness research, the engineering boundary and the prohibited-claims register

**Date:** 2026-12-04 (UTC)
**Status:** Research and audit package. Not an ADR. No production code modified.
**Branch:** `arena/10181e62-arion`, baseline `3b7fb57` (on `main@77dad38`).
**Predecessors:** [Mission A](../README.md), [Round 2.1](../round-2.1/README.md), [Round 2.2](../round-2.2/README.md).

## Assignment

> "Continue consciousness research separately. Do not allow operational completion or
> learning metrics to be treated as consciousness indicators."

Round 3 adds the parts of the issue #26 programme that Mission A left as a map and
Round 2.1 left as an audit: **current** theory status rather than the 2023 picture, an
engineering-versus-consciousness table an engineer can use directly, an explicit
uncertainty register, a stated judgement on whether any measurable indicator exists, a
strict prohibited-claims register, and a widened set of mechanically enforced rules.

## The answer, in five lines

1. No theory is established; the 2025 Cogitate result hurt IIT and GNWT at once, and the
   2026 substrate dispute (*Nature*, Seth/Block/Tononi) is now the decisive open question.
2. The 14-indicator framework yields evidence, not proof; its own authors say no current
   AI is a strong candidate.
3. Arion has no positive indicator under any theory, and its real engineering properties
   are non-diagnostic under functionalism and irrelevant under non-functionalism.
4. No measurable indicator of phenomenal consciousness currently exists for any
   artificial system, and none can arise from more engineering inside this repository.
5. Nothing in this round moves the credence that Arion is conscious, in either
   direction. That is the intended result.

## Deliverables

| File | What it is |
|---|---|
| [agent19-round3-consciousness-boundary.md](agent19-round3-consciousness-boundary.md) | The report: theory status matrix (§2), 31-row engineering/consciousness table (§3), uncertainty register (§4), measurable-indicator assessment (§5), prohibited-claims register with 22 claim families and permitted paraphrases (§6), roadmap with five gates and kill criteria (§7), and the audit (§8). |
| `evidence/scan_refs.py` | Scans any git ref without checking it out; imports the guard's detector so audit and regression test cannot drift apart. |
| `evidence/r3-ref-scan.json` | 15 refs, per-file term classes and violations. |
| `evidence/guard-run.txt` | Guard run summary and counts. |
| `evidence/r3-guard-run.txt` | Verbatim pytest output for the 45-test guard. |
| `evidence/r3-suite-counts.txt` | Guard, full suite (bare venv and with `PYTHONPATH`), JUnit counts and exit codes: R3-1 … R3-6. |
| `evidence/r3-guard-delta.py` / `.json` | Ten sentences run through both guard versions: all ten escaped the committed guard and all ten are caught now. |

The guard itself is [`tests/test_consciousness_claim_hygiene.py`](../../../../tests/test_consciousness_claim_hygiene.py).

## The guard, before and after

| | Round 2.1 (`3b7fb57`) | Round 3 |
|---|---|---|
| Rules | R1–R7 | R1–R16 |
| Tests | 23 | 45 |
| Catches a definitive **denial** of AI consciousness | no | yes (R8) |
| Catches a **self-report or denial treated as evidence** | no | yes (R13) |
| Catches continuity/autonomy read as **subjecthood** | no | yes (R10) |
| Catches moral-status and affect attribution | no | yes (R14, R16) |
| Working-tree violations | 0 | 0 (after 28 allow-markers, all on rows that quote a prohibited sentence) |

Two false-positive bugs in the committed guard were found and fixed: `longs?` matched
"long-lived"/"long-term" in three ADRs, and `rather than` exempted the exact sentence R10
exists to catch. Both are recorded in the report §8.1 because they show how a guard tuned
only against false positives drifts into a no-op.

## How to run

```bash
# the guard (45 tests; scans the whole working tree)
.venv/bin/python -m pytest tests/test_consciousness_claim_hygiene.py -q

# the ref scan without checking anything out
.venv/bin/python docs/research/agent-19/round-3/evidence/scan_refs.py \
  review/main review/arena/10181e62-arion review/arena/851b650e-arion \
  --json /tmp/scan.json
```

## Limits

- The guard is a regex over sentences. It catches quotable conflations, not framing,
  not a table without a disclaimer, and not a pronoun subject. These limits are tested
  in the file.
- No branch in this repository has CI, so the guard runs only when someone runs it.
- The theory matrix is a reading of verified sources, several of them secondary; the
  *Nature* 2026 comment's full text was not retrieved, and its sentences must not be
  quoted without retrieving it (report §4.4).
- This package was written by an AI system of the kind it assesses. Its statements are
  not independent evidence.
