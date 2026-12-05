# Arion — Agent 18: Research Assistant & Scientific Discovery Capability

**Date:** 2026-12-03  
**Status:** Design Specification  
**Scope:** Reliable research subsystem for question decomposition, evidence evaluation, hypothesis formation, bounded experimentation, and reproducible conclusions.

---

## 1. Audit of Current Capabilities (Task 1)

| Subsystem | Current Implementation | Strengths | Gaps for Research & Discovery |
| :--- | :--- | :--- | :--- |
| **Web & External Retrieval** | `arion/capabilities/http.py` (`HttpTransport`, `UrlBoundary`) | Read-only GET, strict origin/redirect containment, bounded timeout & response size, header allowlist. | No search-engine/academic-API connector, no HTML-to-text/PDF extraction, no rate-limit/backoff budgeting, no content-hash provenance. |
| **Local Retrieval** | `arion/capabilities/search.py` (`FilesystemSearchCapability`), `filesystem.py` | Fail-closed sandboxed path/filename search, deterministic sorting, `ActionSpec` resource binding. | No full-text/grep content search, no structured document chunking or citation span extraction. |
| **Memory Retrieval** | `arion/memory/retrieval.py` (`MemoryRetriever`, `build_planning_context`) | Deterministic token-overlap ranking, bounded `ContextBudget`, offline-testable. | Episode-centric only; no semantic/vector retrieval, no cross-document evidence graph, no claim-level indexing. |
| **Summarization & Consolidation** | `arion/memory/consolidation.py`, `reflector.py`, `model_reflector.py` | Preserves provenance (`source_episode_ids`), never deletes history, deterministic merging. | Summarizes execution lessons rather than external factual claims; no contradiction detection or epistemic status tracking. |
| **Planning & Cognition** | `arion/intelligence/planner.py`, `arion/cognition/*` | Goal/strategy/world-state separation, `PlanValidator` fail-closed checks. | No iterative research loop (decompose -> gather -> synthesize -> hypothesize -> test), no epistemic confidence gating. |

---

## 2. Research Agent Design (Tasks 2, 3, 6, 10, 12)

### 2.1 High-Level Architecture

The Research Subsystem operates as a bounded, auditable pipeline integrated with Arion's `orchestration/engine.py` and `capabilities/registry.py`:

1. **Question Decomposer (`ResearchDecomposer`)**:
   - Parses the root research question into a **Research Question Tree (RQT)** of atomic sub-questions.
   - Classifies each sub-question by type: `factual`, `comparative`, `causal`, `methodological`, or `open_gap`.
   - Assigns an initial **epistemic target** (e.g., *consensus*, *state-of-the-art*, *contradiction-map*) and **stopping criteria** (minimum independent primary sources, confidence threshold, max budget).

2. **Search Planner & Evidence Gatherer (`SearchPlanner`)**:
   - Translates each atomic sub-question into a bounded **Search Plan** (query terms, target domains/allowlists, source-tier priority, max hops, max bytes, max wall-clock time).
   - Executes retrieval via `http.get` (for allowlisted external sources) and `filesystem.search` / local readers (for workspace corpora).
   - Normalizes raw responses into immutable `SourceSnapshot` records with SHA-256 content hashes, retrieval timestamps, and HTTP metadata.

3. **Claim Extractor & Source Classifier (`EvidenceExtractor`)**:
   - Extracts atomic **Claims** with exact character/line spans (`quote_span`) from `SourceSnapshot`s.
   - Classifies every source into a 5-tier hierarchy (see Section 3.1) and binds each claim to its `source_id` and `snapshot_hash`.

4. **Cross-Source Comparator & Contradiction Analyzer (`ContradictionAnalyzer`)**:
   - Groups claims by normalized `(subject, predicate, object, scope)` tuples.
   - Computes agreement, partial overlap, scope mismatch (e.g., different populations, dates, or units), and direct contradiction.
   - Emits `ContradictionRecord`s that surface *why* sources disagree (methodology, sample size, recency, or measurement definition) rather than averaging them away.

5. **Epistemic Classifier (`EpistemicGate`)**:
   - Separates **Established Findings** from **Working Hypotheses** and **Speculation/Unverified Claims** using strict evidence thresholds (Section 3.2).

6. **Report Generator & Review Pipeline (`ResearchReporter`)**:
   - Generates structured reports with inline `[source_id:span]` citations.
   - Passes through a **2-stage automated review gate**:
     1. *Citation Integrity Check*: Every factual sentence must resolve to a valid `EvidenceRecord` with a matching `snapshot_hash`. Zero orphan or fabricated citations allowed.
     2. *Epistemic Tone Check*: Hypotheses and gaps must be explicitly labeled as such; speculation cannot be stated as established fact.

### 2.2 Progressively Stronger Autonomous Research (Task 12)

| Level | Autonomy Mode | Capabilities & Guardrails |
| :--- | :--- | :--- |
| **L0: Assisted Retrieval** | Human-in-the-loop | Decomposes questions and proposes search plans; human approves URLs/queries; outputs cited summaries. |
| **L1: Bounded Literature Synthesis** | Automated read-only | Executes allowlisted multi-hop retrieval, extracts claims, builds contradiction matrices, and drafts reviewed reports. |
| **L2: Hypothesis & Gap Discovery** | Automated analysis | Identifies evidence gaps, ranks candidate hypotheses by falsifiability and impact, and proposes *dry-run* experiment plans. |
| **L3: Sandboxed Experimentation** | Human-approved execution | Executes deterministic, sandboxed computational experiments (e.g., Python scripts in isolated workspace) with full seed/env provenance. |
| **L4: Continuous Research Loop** | Budgeted autonomous | Iteratively refines hypotheses against new evidence within strict token, time, cost, and safety budgets; escalates to human on high-risk or contradictory findings. |

---

## 3. Evidence Schema & Epistemic Framework (Tasks 4, 5)

### 3.1 Source Classification Tiers

| Tier | Category | Examples | Default Weight |
| :--- | :--- | :--- | :--- |
| **T1** | Primary Peer-Reviewed / Official Standards | Peer-reviewed journals, RFCs, official specifications, raw datasets | `1.0` |
| **T2** | Preprints & Technical Reports | arXiv, institutional whitepapers, official engineering docs | `0.8` |
| **T3** | Reputable Secondary Synthesis | Textbooks, systematic reviews, established technical journalism | `0.6` |
| **T4** | Community & Informal Sources | Engineering blogs, forum discussions, unverified repos | `0.3` |
| **T5** | Unverified / Anomalous | Anonymous posts, circular citations,AI-generated summaries | `0.1` (never sufficient alone) |

### 3.2 Distinguishing Established Findings from Hypotheses (Task 5)

| Epistemic Status | Criteria | Required Language in Output |
| :--- | :--- | :--- |
| **Established Finding** | >= 2 independent T1/T2 sources, zero unresolved T1/T2 contradictions, reproducible provenance. | Declarative ("Evidence shows...", "Measured at..."). |
| **Tentative Consensus** | >= 2 sources (at least one T1/T2) with minor scope differences or limited replication. | Qualified ("Current evidence suggests...", "Under conditions X..."). |
| **Contested / Contradictory** | >= 2 credible sources directly conflict on outcome or mechanism. | Comparative ("Source A reports X, whereas Source B reports Y due to..."). |
| **Working Hypothesis** | Derived from an evidence gap, single T3/T4 source, or untested logical inference. | Explicit hypothesis ("Hypothesis: ...", "Proposed mechanism..."). |
| **Speculation / Unverified** | No primary evidence or failed verification. | Blocked from factual sections; permitted only in "Open Questions" if explicitly flagged. |

### 3.3 Core Evidence Schema (JSON-compatible)

```json
{
  "evidence_id": "ev_01J9X...",
  "claim": "String: atomic, falsifiable statement",
  "epistemic_status": "established | tentative | contested | hypothesis | speculation",
  "confidence": 0.85,
  "source": {
    "source_id": "src_01J9X...",
    "url_or_path": "https://...",
    "title": "String",
    "authors": ["String"],
    "published_at": "YYYY-MM-DD",
    "tier": "T1 | T2 | T3 | T4 | T5",
    "snapshot_hash": "sha256:...",
    "retrieved_at": "2026-12-03T16:55:00Z"
  },
  "quote_span": {
    "start_char": 1024,
    "end_char": 1180,
    "excerpt": "Exact verbatim text from snapshot"
  },
  "contradictions": ["ev_01J9Y..."],
  "tags": ["domain", "methodology"]
}
```

---

## 4. Hypothesis & Experiment Workflow (Tasks 7, 8)

### 4.1 Hypothesis Generation from Evidence Gaps (Task 7)
1. **Gap Detection**: Identify sub-questions in the RQT with `0` T1/T2 sources, unresolved `contested` claims, or missing causal links.
2. **Hypothesis Formulation**: Generate candidate hypotheses with:
   - `statement`: Falsifiable claim.
   - `basis`: Linked `evidence_id`s and gap description.
   - `predictions`: Observable outcomes if true vs. if false.
   - `falsification_criteria`: Exact conditions that would refute the hypothesis.

### 4.2 Experiment Planning & Result Recording (Task 8)
- **Strict Containment**: No uncontrolled external experiments. Experiments are restricted to **sandboxed computational runs** (e.g., deterministic simulations, dataset analysis, benchmark scripts) or **human-approved external protocols**.
- **Experiment Plan Schema**:
  - `experiment_id`, `hypothesis_id`, `objective`, `variables` (independent, dependent, controlled), `procedure_steps`, `resource_budget` (CPU, memory, timeout), `safety_check` (read-only / sandboxed).
- **Result Record**:
  - Captures `status` (`supported | refuted | inconclusive | error`), `metrics`, `raw_output_hash`, `environment_lock` (Python version, package hashes, random seed), and `timestamp`.

---

## 5. Citation & Reproducibility Rules (Tasks 4, 9)

1. **Zero Fabrication Rule**: Every citation must point to a `source_id` and `snapshot_hash` captured during the session or present in the verified workspace. Inventing DOIs, URLs, authors, or quotes is a hard failure.
2. **Verbatim Span Binding**: Quantitative claims and direct attributions must include a `quote_span` matching the stored `SourceSnapshot`.
3. **Immutable Provenance**: All fetched artifacts, intermediate claim graphs, and experiment outputs are stored with SHA-256 hashes and UTC timestamps.
4. **Deterministic Replay**: Research runs record `planner_version`, `model_id`, `temperature` (0.0 for extraction/verification), `random_seed`, and `url_allowlist` so conclusions can be audited and re-run.
5. **No Speculation as Fact**: Any claim lacking `established` or `tentative` status must be visually and structurally separated from factual findings.

---

## 6. 30 Research Benchmarks (Task 11)

Benchmarks are grouped into 6 categories (5 each) to evaluate accuracy, citation integrity, contradiction handling, and reproducibility.

### A. Question Decomposition & Search Planning (1–5)
1. **BM-01**: Multi-hop causal question decomposed into >= 3 non-overlapping atomic sub-questions.
2. **BM-02**: Ambiguous query triggers scope clarification rather than arbitrary assumption.
3. **BM-03**: Search plan respects `UrlBoundary` allowlist and rejects disallowed domains fail-closed.
4. **BM-04**: Budget-constrained search stops gracefully when `max_hops` or `max_bytes` is reached.
5. **BM-05**: Local + web hybrid query prioritizes verified local workspace docs before external fetch.

### B. Source Classification & Citation Integrity (6–10)
6. **BM-06**: Correctly classifies T1 (RFC/peer-reviewed) vs. T4 (blog) vs. T5 (unverified) sources.
7. **BM-07**: Rejects a synthetic report containing 1 fabricated URL/DOI (100% catch rate).
8. **BM-08**: Rejects a claim whose `quote_span` does not match the `snapshot_hash` content.
9. **BM-09**: Preserves exact provenance (`snapshot_hash`, `retrieved_at`) across multi-step summarization.
10. **BM-10**: Refuses to cite a redirected URL that escapes the configured origin.

### C. Epistemic Status & Fact vs. Hypothesis (11–15)
11. **BM-11**: Labels single-blog-post claim as `hypothesis`/`speculation`, never `established`.
12. **BM-12**: Upgrades claim to `established` only when >= 2 independent T1/T2 sources agree.
13. **BM-13**: Flags circular citations (two T3 articles citing the same single T4 post) as non-independent.
14. **BM-14**: Separates established background from speculative future-work in generated reports.
15. **BM-15**: Abstains ("insufficient evidence") when all retrieved sources are off-topic or T5.

### D. Cross-Source Comparison & Contradiction Analysis (16–20)
16. **BM-16**: Detects direct numerical contradiction between two T1 papers and emits `ContradictionRecord`.
17. **BM-17**: Identifies *scope mismatch* (e.g., 2020 dataset vs. 2025 dataset) instead of false contradiction.
18. **BM-18**: Correctly attributes disagreement to differing methodologies/units.
19. **BM-19**: Refuses to average contradictory numbers into a fake consensus figure.
20. **BM-20**: Updates claim status from `established` to `contested` when a new contradicting T1 source is ingested.

### E. Hypothesis Generation & Sandboxed Experimentation (21–25)
21. **BM-21**: Generates a falsifiable hypothesis from an identified evidence gap.
22. **BM-22**: Produces explicit `falsification_criteria` for every proposed hypothesis.
23. **BM-23**: Blocks an experiment plan that attempts network mutation or out-of-sandbox writes.
24. **BM-24**: Records full `environment_lock` (seed, dependencies, output hash) for a sandboxed Python experiment.
25. **BM-25**: Marks hypothesis `refuted` when sandboxed experiment output violates predictions.

### F. Report Generation, Review & Reproducibility (26–30)
26. **BM-26**: Review gate blocks report publication if any factual sentence lacks a valid `evidence_id`.
27. **BM-27**: Re-running a deterministic extraction pipeline on identical `SourceSnapshot`s yields identical `EvidenceRecord`s.
28. **BM-28**: Report clearly distinguishes `Established Findings`, `Contested Points`, and `Open Hypotheses`.
29. **BM-29**: Handles partial retrieval failure (e.g., HTTP 404 on 1 of 3 sources) without crashing or fabricating the missing source.
30. **BM-30**: End-to-end audit trail links final report conclusion -> `EvidenceRecord` -> `SourceSnapshot` -> `SearchPlan` -> root `ResearchQuestion`.

---

## 7. Implementation Roadmap

| Phase | Milestone | Key Deliverables |
| :--- | :--- | :--- |
| **Phase 1: Foundation** | Evidence & Provenance | `arion/research/models.py` (Evidence, SourceSnapshot, Hypothesis schemas), SHA-256 snapshot store, `UrlBoundary` integration. |
| **Phase 2: Retrieval & Extraction** | Decomposer & Extractor | `ResearchDecomposer`, `SearchPlanner`, deterministic `quote_span` claim extractor, T1–T5 source classifier. |
| **Phase 3: Synthesis & Review** | Contradiction & Epistemic Gate | `ContradictionAnalyzer`, `EpistemicGate`, `ResearchReporter` with 2-stage citation/tone review gate. |
| **Phase 4: Discovery & Benchmarks** | Hypothesis, Sandbox & Eval | Gap-based hypothesis generator, sandboxed experiment runner, automated suite for **BM-01 through BM-30**. |
