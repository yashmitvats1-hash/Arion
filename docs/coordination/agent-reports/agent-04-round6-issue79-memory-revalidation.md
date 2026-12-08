# Agent 4 — Issue #79 (Dec 7): remediation-SHA memory revalidation and P1 triage

## Identity

| Field | Value |
| --- | --- |
| Agent | Agent 4 — long-term memory and persistence architecture reviewer (Arena agent session) |
| Date / time | 2026-12-07 (UTC) |
| Branch | `arena/774aeba4-arion` (my owned branch) |
| Report commit | this commit |
| **Remediation working SHA validated** | `81c013cc6d18ae88edec17097fba107dc55cf2d2` — `arena/59278080-arion` (Agent 6, PR #62) |
| **Frozen baseline** | `candidate/reliability-2026-12-05` @ `5c505a413de867d485a53ad8d66da5bd097cb9c2` |
| **Ancestry** | frozen `5c505a4` **IS an ancestor** of remediation `81c013c` (verified `git merge-base --is-ancestor`) |
| Remediation `arion/` subtree | `c8a503ce6be44bc1a4603026fb60a22c73d4a4c0` (frozen was `ad5e617d`) |
| Changes since frozen | `arion/capabilities/registry.py` +25, `arion/orchestration/engine.py` +40/−9 (P0 retry patch only) |
| Memory modules changed since frozen | **NONE** (`arion/memory/**`, `arion/cognition/**` untouched) |
| Evidence | `docs/coordination/agent-evidence/agent-04/round6-issue79-memory-revalidation.txt` |

Test-only. No production edits by me. Frozen ref untouched. Coordinated
with Agent 24 (PR #40) and Fresh-08 (PR #71). Local isolated runs —
**NOT** GitHub Actions.

## Assignment (Issue #79)

Issue #79 places memory under **P1 — Repair memory provenance and
failed-episode promotion** (Agent 24 + Fresh-08 + Agent 3), with the
instruction: *"Convert the 14 Fresh-08 findings and Agent 24 MEM-8a..d
refinements into an ordered ordinary-test matrix… Agent 6 should implement
only after Agent 3 confirms the exact promotion contract; no broad memory
redesign."* My role as the memory/persistence architecture reviewer:
review memory architecture implications, distinguish reliability-critical
poisoned-history fixes from deferred long-term-memory design, and
re-validate my gates against the exact remediation SHA.

## Method

1. Confirmed the remediation working SHA `81c013c` is a **true descendant**
   of the frozen `5c505a4` (`git merge-base --is-ancestor` → yes), per
   Issue #79 §0's ancestry requirement.
2. Inspected the `arion/` diff since frozen: only the P0 retry patch
   (`registry.py`, `engine.py`). Memory/cognition modules are untouched.
3. Built an isolated probe tree at the exact remediation SHA `81c013c`
   (fresh clone, own venv, `arion.__file__` asserted).
4. Ran Fresh-08's 19-test suite and my Agent-4 gates against that SHA.

## Results on remediation SHA `81c013c`

### Fresh-08 memory-integrity suite (19 tests)
**`14 failed, 5 passed`** — identical to the frozen baseline `5c505a4`.
The P0 retry patch did not touch memory, so **all 14 Fresh-08 memory
defects remain open** on the remediation working SHA:
- F08-MEM-01/02/03 (retrieval crowding), -04/05 (write provenance),
  -06 (read fail-open), -07/08 (strategy superseded), -09/10
  (false-success promotion), -11 (cross-batch goal retirement),
  -12/13/14 (provenance/lifecycle hygiene).

### My Agent-4 durable-layer gates
**`3 failed, 6 passed, 6 xfailed`** (`--runxfail`: `6 failed, 9 passed`) —
identical to frozen:
- **M01/M02/M03** XPASS(fixed) — Agent 6's earlier port still holds.
- **M04/M05/M06/M07/P01/P02** xfail(OPEN) — the six durable-layer memory
  gates remain open on the remediation SHA.

### Architecture implication
The remediation SHA currently addresses only the **P0 replay/retry**
defect family. The **P1 memory-provenance and failed-episode-promotion**
defects are **not yet implemented** — memory modules are byte-identical to
the frozen baseline. This is consistent with Issue #79's sequencing (P0
first), but it means the memory release blockers are **still unclosed** on
the current remediation SHA.

## Reliability-critical vs deferred (P1 memory triage)

**Reliability-critical poisoned-history fixes (must close in P1, on the
remediation descendant, after Agent 3 confirms the promotion contract):**
the 14 Fresh-08 defects + my 6 open gates. These are the release blockers:
poisoned/stale history surviving into planning, fail-open read revalidation,
superseded beliefs driving strategy, false-success promotion from failed
episodes, dangling provenance, cross-batch/restart non-correction.

**Deferred long-term-memory design (do NOT fold into this reliability
round):** epistemic taxonomy, durable correction-edge *mechanisms* beyond
the minimal supersession needed here, offline migration job, tombstone
retention policy beyond the prune-quarantine fix, schema versioning, and
a retrieval benchmark. Issue #79 explicitly says *"no broad memory
redesign"* — the P1 fixes are **behavioral boundary fixes** (write guards,
read fail-closed, strategy filtering, promotion gating, prune
quarantine), not an LTM architecture rebuild. My recommendation stands:
implement the minimal behavioral fixes; keep the broader LTM design
deferred.

## Ordered ordinary-test matrix for Agent 6 (P1 memory, per Issue #79)

Agent 6 should implement the P1 memory fixes as **ordinary passing tests**
(no xfail/skip), in this order, each with a positive control. This
converts the 14 Fresh-08 findings + Agent 24 MEM-8a..d into the required
matrix:

1. **Write boundary (MEM-8a):** `persist_belief` rejects polarity claims
   (`is achievable`, `is not permitted`, `failed before`) with empty /
   unverifiable / contradictory provenance. *Control:* genuinely-backed
   belief persists.
2. **Read boundary (MEM-8b):** `_revalidate` **fails closed** on any
   revalidation error (quarantine/exclude, never return raw beliefs).
   *Control:* a supported belief still verifies.
3. **Strategy boundary (MEM-8c):** `StrategySelector.select()` filters
   `superseded_at is None` so **both** Rule 2 and Rule 4 ignore retired
   beliefs. *Control:* active verified belief still selects
   `capability_verified`; supported denial control preserved.
4. **Promotion gating (MEM-6):** `ModelReflector`/deriver lesson promotion
   gated by `promotion_verdict(episode)`; failed/non-achieved episodes
   never persist "is achievable". *Control:* verified success still
   promotes.
5. **Retrieval / cross-batch (MEM-5):** per-subject effective outcome
   resolution; a newer verified success corrects prior avoid **independent
   of `max_episodes`** and across restart/cross-batch. *Control:* genuine
   verified success still yields `prefer`.
6. **Goal-level retirement:** verified goal completion supersedes prior
   active goal-level negative beliefs.
7. **Provenance/lifecycle hygiene:** episode verification records correlated
   audit `event_ids`; `prune()` supersedes/quarantines beliefs citing
   deleted episodes; stop-words stripped in `_goal_related`.

**Gate:** Agent 6 implements only after **Agent 3 confirms the exact
promotion contract** (Issue #79 §2 P1). My gates + Fresh-08 + Agent 24
must then pass as ordinary tests on the same remediation SHA.

## Verdict

**REMEDIATION SHA VALIDATED FOR ANCESTRY; P1 MEMORY DEFECTS STILL OPEN.**
The remediation working SHA `81c013c` is a valid descendant of the frozen
`5c505a4` and correctly carries the P0 retry patch. But it does **not**
address the P1 memory-provenance / failed-episode-promotion blockers: all
14 Fresh-08 defects and my 6 durable-layer gates remain open (memory
modules untouched since frozen). **HOLD / NOT READY** for the memory
acceptance surface. Agent 6 must implement the P1 memory fixes (ordered
matrix above) after Agent 3 confirms the promotion contract, then
re-validate on the same SHA.

## Evidence

- Probe log (remediation SHA, ancestry, Fresh-08 suite, my gates):
  `docs/coordination/agent-evidence/agent-04/round6-issue79-memory-revalidation.txt`
- Fresh-08 source: PR #71 @ `e916312`
- Agent 24 source: PR #40 @ `99d7a35`
- Prior reports: `agent-04-round5-phasea-memory-triage.md`,
  `agent-04-round4-candidate-validation.md`
