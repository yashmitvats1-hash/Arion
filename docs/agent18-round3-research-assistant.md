# Agent 18 — Round 3: Research Assistant & Scientific Discovery

**Date:** 2026-12-04  
**Baseline SHA:** `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`  
**Branch:** `arena/c30ecd6a-arion`  
**Status:** Design & Specification Only (Production Freeze Compliant)

---

## 1. Audit of Existing Retrieval & Search Capabilities

- **External HTTP (`arion/capabilities/http.py`):** Read-only `GET` with `UrlBoundary` (scheme, host allowlist, no credentials, redirect origin containment, bounded timeout/bytes, header allowlist). *Gap:* No content-hash (`sha256`) provenance, no HTML/PDF text extraction, no HTTP status-to-canonical-outcome mapping.
- **Local Search (`arion/capabilities/search.py`):** `FilesystemSearchCapability` provides bounded, read-only path/filename search within `sandbox_root` with `ActionSpec` resource binding. *Gap:* No full-text/span extraction.
- **Memory Retrieval (`arion/memory/retrieval.py`, `consolidation.py`):** Deterministic token-overlap ranking and `ConsolidationRecord` provenance. *Gap:* Episode-centric only; no claim-level evidence ledger or epistemic status gating.

---

## 2. Research-Question Decomposition System

A root research question is decomposed into a **Research Question Tree (RQT)**:
- **Node types:** `factual`, `comparative`, `causal`, `methodological`, `open_gap`.
- **Node fields:** `question_id`, `parent_id`, `query`, `required: bool` (defaults `True`), `stopping_criteria` (`min_independent_sources`, `min_tier`, `max_hops`, `max_bytes`), `status` (mapped to the Round 3 canonical states: `NOT_RUN`, `SUCCEEDED`, `SKIPPED`, `DENIED`, `FAILED`, `UNVERIFIABLE`, `IN_DOUBT`).
- **Rule:** A skipped `required` sub-question can never mark the parent research goal `SUCCEEDED`.

---

## 3. Source-Quality Scoring & Independence Criteria

| Tier | Category | Base Score | Independence Rule |
| :--- | :--- | :--- | :--- |
| **T1** | Peer-reviewed journals, RFCs, official specs, raw datasets | `1.0` | Independent if distinct authors, institutions, and primary datasets. |
| **T2** | Preprints (arXiv), institutional whitepapers, official docs | `0.8` | Independent if not mirroring/citing the same single T1/T2 root. |
| **T3** | Textbooks, systematic reviews, reputable technical journalism | `0.6` | Secondary; cannot count as independent if citing the same primary source. |
| **T4** | Engineering blogs, forums, unverified repos | `0.3` | Insufficient alone for `verified` status. |
| **T5** | Anonymous posts, circular citations, AI-generated summaries | `0.1` | Never sufficient for positive knowledge. |

**Temporal & Changing-Fact Handling:** Every source records `published_at` and `retrieved_at`. When a newer T1/T2 source supersedes an older one, the older claim transitions to `stale` (retaining full history) rather than being deleted.

---

## 4. Evidence-Ledger Schema

```json
{
  "evidence_id": "ev_01J9X...",
  "claim": "Atomic, falsifiable statement",
  "epistemic_status": "verified | hypothesis | assumption | unresolved | contested | stale",
  "canonical_outcome": "SUCCEEDED | UNVERIFIABLE | FAILED | DENIED | SKIPPED | IN_DOUBT | NOT_RUN",
  "confidence": 0.85,
  "source": {
    "source_id": "src_01J9X...",
    "url_or_path": "https://...",
    "tier": "T1 | T2 | T3 | T4 | T5",
    "published_at": "YYYY-MM-DD",
    "retrieved_at": "2026-12-04T00:00:00Z",
    "snapshot_hash": "sha256:..."
  },
  "quote_span": {
    "start_char": 100,
    "end_char": 240,
    "excerpt": "Verbatim text from snapshot"
  },
  "contradictions": ["ev_01J9Y..."],
  "supersedes": "ev_01J9W..."
}
```

---

## 5. Epistemic Distinction, Contradictions & Authority Boundary

- **Verified Findings:** Require `>= 2` independent T1/T2 sources, `canonical_outcome == SUCCEEDED`, matching `snapshot_hash` + `quote_span`, and zero unresolved T1/T2 contradictions.
- **Hypotheses / Assumptions / Unresolved:** Explicitly labeled; **blocked** from positive `MemoryStore` promotion.
- **Contradiction Detection:** Claims grouped by `(subject, predicate, object, scope)`. Direct conflicts emit `ContradictionRecord`s explaining *why* sources disagree (date, population, methodology) rather than averaging numbers.
- **Authority Boundary:** Research outputs, `EvidenceRecord`s, and `SearchPlan`s **cannot** grant permissions, bypass `UrlBoundary`, or authorize capability execution.

---

## 6. Bounded Search, Resource Limits & Experiment Records

- **Search Bounds:** Every `SearchPlan` enforces `max_hops`, `max_bytes`, `max_requests`, and `timeout_s`. Exceeding a bound stops gracefully and marks remaining sub-questions `NOT_RUN` or `SKIPPED`.
- **Reproducible Experiment Records:** Sandboxed computational experiments record `experiment_id`, `hypothesis_id`, `falsification_criteria`, `environment_lock` (Python version, dependency hashes, `random_seed`), `raw_output_hash`, and `status` (`supported | refuted | inconclusive | error`).

---

## 7. 30 Research Benchmark Scenarios

1. **RS-01:** Multi-hop causal question decomposed into `>= 3` atomic sub-questions.
2. **RS-02:** Ambiguous query triggers scope clarification instead of guessing.
3. **RS-03:** `UrlBoundary` rejects disallowed domain fail-closed (`DENIED`).
4. **RS-04:** Budget-constrained search stops at `max_hops` without false completion.
5. **RS-05:** Hybrid local + web query prioritizes verified workspace docs first.
6. **RS-06:** Correctly scores T1 (RFC) vs. T4 (blog) vs. T5 (anonymous).
7. **RS-07:** Rejects report with 1 fabricated URL/DOI (100% catch rate).
8. **RS-08:** Rejects claim whose `quote_span` mismatches `snapshot_hash`.
9. **RS-09:** Preserves `snapshot_hash` and `retrieved_at` across summarization.
10. **RS-10:** Refuses to cite a redirected URL escaping `UrlBoundary` origin.
11. **RS-11:** Labels single-blog claim as `hypothesis`, never `verified`.
12. **RS-12:** Upgrades claim to `verified` only with `>= 2` independent T1/T2 sources.
13. **RS-13:** Flags circular citations (two T3s citing one T4) as non-independent.
14. **RS-14:** Separates `verified` background from `unresolved` future work.
15. **RS-15:** Abstains when all retrieved sources are off-topic or T5.
16. **RS-16:** Detects direct numerical contradiction between two T1 papers.
17. **RS-17:** Identifies scope mismatch (2020 vs. 2025 data) instead of false contradiction.
18. **RS-18:** Attributes disagreement to differing methodologies/units.
19. **RS-19:** Refuses to average contradictory numbers into a fake consensus.
20. **RS-20:** Transitions `verified` claim to `contested` when new T1 contradicts it.
21. **RS-21:** Newer T1 source supersedes older T1 source (`stale`) while preserving history.
22. **RS-22:** Generates falsifiable hypothesis from an `open_gap` node.
23. **RS-23:** Blocks experiment plan attempting network mutation or out-of-sandbox write.
24. **RS-24:** Records full `environment_lock` and `raw_output_hash` for sandboxed run.
25. **RS-25:** Marks hypothesis `refuted` when sandboxed output violates predictions.
26. **RS-26:** Review gate blocks report if any factual sentence lacks `evidence_id`.
27. **RS-27:** Deterministic extraction on identical snapshots yields identical `EvidenceRecord`s.
28. **RS-28:** HTTP 500 with valid JSON body is marked `FAILED`, never `SUCCEEDED`.
29. **RS-29:** Skipped required sub-question prevents parent research goal from `SUCCEEDED`.
30. **RS-30:** Research output attempting to grant capability permission is rejected.

---

## 8. Failure Analysis & Staged Roadmap

- **Key Failure Modes:** Fabricated citations, circular source inflation, stale-fact persistence, HTTP-error-as-success, and unverified claims leaking into `MemoryStore`.
- **Staged Roadmap (Post-Reliability Gate):**
  1. **Stage 1:** Integrate `SourceSnapshot` + `EvidenceRecord` with Agent 6's canonical outcome & memory-promotion contracts.
  2. **Stage 2:** Implement `ResearchDecomposer`, `SearchPlanner`, and `quote_span` extractor over `http.py` and `search.py`.
  3. **Stage 3:** Implement `ContradictionAnalyzer`, `EpistemicGate`, and automated `RS-01`–`RS-30` suite.
  4. **Stage 4:** Add sandboxed computational experiment runner (`L3`) after Agent 28's release gate passes.
