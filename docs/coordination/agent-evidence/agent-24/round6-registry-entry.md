# Agent 24 — Round 6 (Issue #79) Committed Registry Entry

> **Permission fallback (Issue #79 §5):** issue-comment posting returns
> `HTTP 403: Resource not accessible by integration` in this session; PR conversation
> comments and pushes succeed. This registry entry is committed and published in PR
> #40, #62, #60 and #71.

- **Agent:** 24 — Poisoned-memory validator
- **Issue:** #79 — December 7 work orders, P1 *Memory integrity and provenance* (Agent 24 + Fresh-08 + Agent 3)
- **Branch / PR:** `arena/ab1896cc-arion` → open, unmerged **PR #40**
- **Frozen baseline:** `candidate/reliability-2026-12-05` = `5c505a413de867d485a53ad8d66da5bd097cb9c2`, `arion` `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709` — **not moved**
- **Working SHA also measured:** `81c013cc6d18ae88edec17097fba107dc55cf2d2` (`arion` `c8a503ce6be44bc1a4603026fb60a22c73d4a4c0`), retry-declaration work only — **not a candidate**
- **Deliverables:** ordered matrix `memory-integrity-ordered-matrix.json` (42 rows), runner `run_memory_matrix.sh`, report `agent-24-round6-memory-integrity-ordered-matrix.md`
- **Production edits:** none. **CI:** `NOT RUN` (no `.github/` workflows on either SHA)

## Measured state (unpooled)

| Tree | Matrix 42 rows | Suite 73 gates (`--runxfail`) |
|---|---|---|
| Frozen `5c505a4` | **19 failed / 23 passed** | **19 failed / 54 passed**, exit 1 |
| Working `81c013cc` | 19 failed / 23 passed (identical) | 19 failed / 54 passed |
| Base `d03f4b0` | 36 failed / 6 passed | 47 failed / 26 passed |
| PR #54 `3f4c711` (reference) | — | Round 6 module 4 failed / 2 passed |

Plain frozen mode: `20 passed, 19 xfailed, 26 strict-XPASS, 8 xpassed`; strict XPASS = gates the candidate fixed, never counted as passes.

## New in this round (6 gates)

`P24-27` contradictory evidence (achievable claim citing a failed episode) · `P24-28` failure polarity with fabricated id · `P24-29` read retires permission claim without denial (guard) · `P24-30` read retires failure claim without execution failure (guard) · `R6-CTRL-01` cross-goal separation control · `R6-CTRL-02` supported-positive `capability_verified` control.

## The 19 open gates on the frozen baseline (exact gate IDs)

A (write): `M-09`, `P24-23`, `P24-16`, `P24-26`, `P24-28`, `P24-27`
B (read): `P24-20`
C (strategy): `P24-22`, `P24-24`, `P24-25`, `M-14`
D (retrieval): `P24-13`, `P24-18`, `P24-19`
E (promotion): `M-07`, `P24-21`
F (goal/hygiene): `P24-17`, `M-10`, `M-11`

The JSON manifest carries the exact `node_id`, cluster order, Fresh-08 case map and MEM-8 clause for each.

## Definition of done for this lane

`bash run_memory_matrix.sh <new-frozen-sha>` exits 0 **and** `R5-CTRL-01`, `R6-CTRL-01`, `R6-CTRL-02`, `CTRL-45-01`, `CTRL-45-02` still pass. A fix that greens defect gates but breaks a control is rejected.

## Evidence

`docs/coordination/agent-evidence/agent-24/logs/issue79_*`: matrix runs (frozen, working, base), 73-gate suite runs (`--runxfail` and plain for frozen/working/base), Round 6 module vs PR #54.
