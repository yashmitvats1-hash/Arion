# Agent 4 — Issue #78 Round 5 Phase A: frozen-SHA memory triage

## Identity

| Field | Value |
| --- | --- |
| Agent | Agent 4 — long-term memory and persistence architecture reviewer (Arena agent session) |
| Date / time | 2026-12-06 (UTC) |
| Branch | `arena/774aeba4-arion` (my owned branch) |
| Report commit | this commit |
| **Frozen validation ref** | `candidate/reliability-2026-12-05` @ `5c505a413de867d485a53ad8d66da5bd097cb9c2` |
| Ancestry | `77dad38…5c505a4` = **ahead 61 / behind 0** (GitHub compare API authoritative) |
| `arion/` subtree | `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709` |
| Evidence | `docs/coordination/agent-evidence/agent-04/round5-phasea-memory-triage.txt` |

Test-only. No production edits by me. No change to the frozen ref. Coordinated
with Agent 24 (PR #40 @ `99d7a35`) and Fresh-08 (PR #71 @ `e916312`).

## Assignment (Issue #78, Agent 4)

*"Review memory architecture implications and distinguish the
reliability-critical poisoned-history fixes from deferred long-term-memory
design; coordinate with Agent 24/Fresh-08."* Phase A: inspect the Fresh
reports, record whether each issue is reproduced, contradicted or
inconclusive on the frozen SHA, and publish minimal acceptance criteria.

## Method

1. Verified the frozen ref `candidate/reliability-2026-12-05` = `5c505a4`,
   61 ahead / 0 behind main (GitHub API). Confirmed `arion/` subtree
   `ad5e617d`.
2. Built an isolated probe tree at the exact frozen SHA (fresh clone, own
   venv, `arion.__file__` asserted). Local only — **not** GitHub Actions.
3. Ran Fresh-08's 19-test suite (from PR #71) against the frozen SHA.
4. Ran my own Agent-4 gates against the frozen SHA.
5. Spot-checked two representative defects directly in the frozen source
   to confirm they are genuine (not test artifacts).
6. Cross-checked against Agent 24's Round-4 report (PR #40), which
   independently reports 49 pass / 13 fail on the same SHA.

## Phase A classification of Fresh-08 memory defects on frozen SHA `5c505a4`

**Headline: Fresh-08's 14 failures are REPRODUCED, not contradicted and not
inconclusive.** My independent run on the exact frozen SHA gives
`14 failed, 5 passed` — identical to Fresh-08's reported counts and node
IDs (`F08-MEM-01..14` fail, `F08-CTRL-01..05` pass). Agent 24's
independent 13 open gates map to the same defect clusters, so two
independent validators plus my own gates converge.

### Cluster 1 — Retrieval-window / salience crowding (F08-MEM-01, -02, -03)
| Node | Fresh-08 claim | Agent-4 verdict on `5c505a4` | Class |
| --- | --- | --- | --- |
| F08-MEM-01 | 6 prior failures evict a newer verified success; stale `avoid` emitted | **REPRODUCED** | Reliability-critical |
| F08-MEM-02 | `max_episodes=2` drops a verified recovery across restart; stale `avoid` | **REPRODUCED** | Reliability-critical |
| F08-MEM-03 | Unrelated high-overlap successes crowd out per-subject correction | **REPRODUCED** | Reliability-critical |

**Architecture reading:** the retriever caps a salience-ordered slice
(`arion/memory/retrieval.py`) instead of resolving a per-subject
`(capability, action, resource_kind, resource)` effective outcome. This is
the durable-layer form of my R3-M07/R4-P01 finding — a later verified
success must correct prior avoid *beyond a small retrieval window*. This
is a **poisoned-history reliability fix**, not deferred design.

### Cluster 2 — Write-boundary provenance (F08-MEM-04, -05)
| Node | Fresh-08 claim | Agent-4 verdict on `5c505a4` | Class |
| --- | --- | --- | --- |
| F08-MEM-04 | `persist_belief` accepts a polarity claim with `provenance={}` | **REPRODUCED** (spot-check: `created=True`, stored) | Reliability-critical |
| F08-MEM-05 | `persist_belief` accepts fabricated/contradictory `episode_ids` | **REPRODUCED** | Reliability-critical |

**Architecture reading:** the write boundary does not enforce provenance
for polarity claims. Spot-check confirmed `SQLiteCognitiveStore.persist_belief`
accepts `provenance={}` and stores it. **Reliability-critical** — this is
how poisoned beliefs enter the store at all. Fresh-08's pitfall #1 warns
that guarding only positive achievability lets forged negative beliefs
persist; the fix must guard **all polarity claims**.

### Cluster 3 — Read-boundary fail-open (F08-MEM-06)
| Node | Fresh-08 claim | Agent-4 verdict on `5c505a4` | Class |
| --- | --- | --- | --- |
| F08-MEM-06 | `_revalidate` catches store error and returns raw beliefs fail-open | **REPRODUCED** (spot-check: `arion/cognition/state.py:52-55` `except Exception: return beliefs`) | Reliability-critical |

**Architecture reading:** `CognitiveState._revalidate`'s docstring says
"on any failure the claim is excluded, never admitted," but the code
returns `beliefs` verbatim on exception. This is a direct
**fail-closed violation** — one store error admits every unsupported claim.
**Reliability-critical.**

### Cluster 4 — Strategy-selection ignores superseded beliefs (F08-MEM-07, -08)
| Node | Fresh-08 claim | Agent-4 verdict on `5c505a4` | Class |
| --- | --- | --- | --- |
| F08-MEM-07 | Strategy Rule 2 ignores `superseded_at`, selects from retired negative | **REPRODUCED** | Reliability-critical |
| F08-MEM-08 | Strategy Rule 4 ignores `superseded_at`, selects from retired positive | **REPRODUCED** | Reliability-critical |

**Architecture reading:** `StrategySelector.select()`
(`arion/cognition/strategy.py`) does not filter `superseded_at is None`
at the top, so retired beliefs still drive `defer_retry` /
`capability_verified`. Fresh-08's pitfall #2 warns that PR #54 checked
`superseded_at` on Rule 4 but not Rule 2. **Reliability-critical** — a
durable supersession that planning ignores is no supersession.

### Cluster 5 — Poisoned positive knowledge from model reflection (F08-MEM-09, -10)
| Node | Fresh-08 claim | Agent-4 verdict on `5c505a4` | Class |
| --- | --- | --- | --- |
| F08-MEM-09 | Model-reflection "is achievable" on a FAILED episode becomes an active belief | **REPRODUCED** | Reliability-critical |
| F08-MEM-10 | Failed episode persists "all planned steps succeeded… is achievable" in reflections | **REPRODUCED** | Reliability-critical |

**Architecture reading:** `ModelReflector` output and deriver lesson
promotion are not gated by `promotion_verdict(episode)`, so a failed
episode launders a false-success claim into durable memory. **Reliability-critical**
(false-success / memory-as-nonauthority).

### Cluster 6 — Cross-batch goal-level belief retirement (F08-MEM-11)
| Node | Fresh-08 claim | Agent-4 verdict on `5c505a4` | Class |
| --- | --- | --- | --- |
| F08-MEM-11 | Post-restart verified goal win leaves stale goal-level failure belief active | **REPRODUCED** | Reliability-critical |

**Architecture reading:** a verified goal completion does not supersede a
prior active goal-level negative procedural belief. This is the
goal-level twin of my R3-M07 cross-batch defect. **Reliability-critical.**

### Cluster 7 — Provenance / lifecycle hygiene (F08-MEM-12, -13, -14)
| Node | Fresh-08 claim | Agent-4 verdict on `5c505a4` | Class |
| --- | --- | --- | --- |
| F08-MEM-12 | `episode.verification` omits correlated audit `event_ids` | **REPRODUCED** | Reliability-critical (audit) |
| F08-MEM-13 | Pruning leaves active beliefs citing deleted episodes (dangling provenance) | **REPRODUCED** | Reliability-critical — **my R3-M04, same defect** |
| F08-MEM-14 | Stop-word overlap bleeds a negative belief onto an unrelated goal | **REPRODUCED** | Reliability-critical |

**Architecture reading:** F08-MEM-13 is exactly my R3-M04 (prune orphans
active-belief provenance) — independently reproduced by a second
validator on the frozen SHA. F08-MEM-12 is an audit-provenance gap;
F08-MEM-14 is a retrieval-scoring over-reach. **Reliability-critical.**

## Reliability-critical vs deferred long-term-memory design

**Reliability-critical poisoned-history fixes (must close in Phase B, on
the new candidate SHA):** all 14 Fresh-08 defects (Clusters 1–7) plus my
open gates R3-M04/M05/M06/M07, R4-P01/P02. These are the release
blockers: they let poisoned or stale history survive into planning,
violate fail-closed, or launder false success into durable memory.

**Deferred long-term-memory design (do NOT fold into this reliability
round):** the items I flagged in earlier rounds as design-only and still
deferred — epistemic taxonomy, durable correction-edge *mechanisms* beyond
the minimal supersession needed here, offline migration job, tombstone
retention policy beyond the prune-quarantine fix, schema versioning, and
a retrieval benchmark. These are architecture work, not the poisoned-history
reliability blocker. Phase B should fix the **behavioral** defects (write
guards, read fail-closed, strategy filtering, promotion gating, prune
quarantine) and can leave the broader LTM design deferred. Fresh-08's
remediation guidance §5 is consistent with this split.

## My own gates on the frozen SHA (cross-check)

| Gate | Frozen `5c505a4` | Maps to |
| --- | --- | --- |
| R3-M01/M02/M03 | XPASS(fixed) | Agent 6 port holds |
| R3-M04 prune-orphan | xfail OPEN | F08-MEM-13 (same defect) |
| R3-M05 corrupt-json row | xfail OPEN | read-boundary quarantine |
| R3-M06 unknown-outcome row | xfail OPEN | read-boundary quarantine |
| R3-M07 cross-batch | xfail OPEN | F08-MEM-11 / Cluster 1 |
| R4-P01 subject-keyed across wordings | xfail OPEN | Cluster 1 |
| R4-P02 restart reinstates stale | xfail OPEN | Cluster 1 / F08-MEM-02 |

My open gates and Fresh-08's 14 defects are **the same underlying
defects observed from two independent angles** (durable-layer persistence
gates vs multi-boundary integrity gates). No contradiction.

## Minimal acceptance criteria for Phase B (Agent 6, on the new SHA)

For each Fresh-08 defect class, the new candidate SHA must make the
corresponding gate an **ordinary passing test** (no xfail/skip), with a
positive control proving the healthy path:

1. **Cluster 1 (retrieval):** per-subject effective outcome resolution
   that a newer verified success corrects prior avoid **independent of
   `max_episodes`** and across restart. Control: genuine verified success
   still yields `prefer`.
2. **Cluster 2 (write boundary):** `persist_belief` rejects any polarity
   claim (`is achievable`, `is not permitted`, `failed before`) whose
   provenance is empty/unverifiable/contradictory. Control: a
   genuinely-backed belief persists.
3. **Cluster 3 (read boundary):** `_revalidate` **fails closed** on any
   revalidation error (quarantine/exclude, never return raw beliefs).
   Control: a supported belief still verifies.
4. **Cluster 4 (strategy):** `StrategySelector.select()` filters
   `superseded_at is None` so BOTH Rule 2 and Rule 4 ignore retired
   beliefs. Control: an active verified belief still selects
   `capability_verified`.
5. **Cluster 5 (promotion gating):** `ModelReflector`/deriver lesson
   promotion gated by `promotion_verdict(episode)`; failed episodes never
   persist "is achievable". Control: a verified success still promotes.
6. **Cluster 6 (goal-level retirement):** verified goal completion
   supersedes prior active goal-level negative beliefs.
7. **Cluster 7 (hygiene):** episode verification records correlated
   audit `event_ids`; `prune()` supersedes/quarantines beliefs citing
   deleted episodes; stop-words stripped in `_goal_related`.
8. **Re-validate on the exact new SHA** (not a moving branch), fresh
   per-tree venv, `arion.__file__` attested. Fresh-08 + Agent 24 + Agent 4
   gates must all pass as ordinary tests.

## Verdict

**REPRODUCED (14/14 Fresh-08 memory defects) + CONSISTENT with Agent 24
(13 open) and my own 6 open durable-layer gates, all on the frozen SHA
`5c505a4`.** The frozen candidate is a real improvement (Agent 6's port
closed M01–M03 and the round-2.x false-success gates) but **HOLD / NOT
READY**: the poisoned-history memory blockers are all still open. Current
decision remains **HOLD / NOT READY**.

## Evidence

- Probe log (frozen SHA, Fresh-08 suite, my gates, spot-checks):
  `docs/coordination/agent-evidence/agent-04/round5-phasea-memory-triage.txt`
- Fresh-08 source: PR #71 @ `e916312` (report + 19-test suite)
- Agent 24 source: PR #40 @ `99d7a35` (25 gates, 49 pass / 13 fail)
- Prior reports: `agent-04-round4-candidate-validation.md`,
  `agent-04-round4-canonical-probes.md`
