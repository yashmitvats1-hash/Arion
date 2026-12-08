# Agent-4 — Round 2.1: Canonical Outcome Truth and Integration Freeze

**Date:** 2026-12-04 · **Agent:** 4 (long-term memory) · **Round:** 2.1
"canonical outcome truth and integration freeze"

## Status block

| Item | Value |
| --- | --- |
| Baseline | `main@8e490ef` (`8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`) |
| Branch / HEAD | `arena/774aeba4-arion@6e56856` (this round's commit on top) |
| Pushed / PR | pushed to origin; **no PR for this branch; nothing merged** |
| Freeze compliance | **zero production-code changes** (`git diff 8e490ef..HEAD -- arion/` is empty). Deliverables are docs + isolated regression tests + one evidence script. No new ADR number, no new subsystem, no engine redesign. |
| Independent verification target | PR #30 head `5c77a23` (code `30f0dee`), branch `arena/851b650e-arion` — the in-flight remediation candidate that claims to close "both false-success paths" |
| Test totals (baseline, this round) | full suite **2064 passed, 2 skipped, 11 xfailed, 213.34 s, exit 0** (before this round: 2058/2/3) |
| Test totals (PR #30 clean tree, my run) | **2602 passed, 3 skipped, 221.27 s** — matches PR #30's claimed counts exactly |
| Contract deliverable | `docs/agent-4-long-term-memory/11-outcome-truth-contract.md` (PROPOSED, registry-pending) |

---

## 0. Executive summary

1. **All 12 central failure cases were independently reproduced through the
   real engine and the real memory pipeline** (bootstrap-equivalent wiring,
   `FakeTransport` for HTTP — no network), memory ON and OFF, with restart
   arms. Permanent harness: `scripts/agent4_round21_outcome_truth_repro.py`
   (runs on any tree via `ARION_ROOT`); permanent gates:
   `tests/test_agent4_outcome_truth_regression.py` (6 controls + 8 strict-xfail
   gates) plus the round-1 R-01 file (5 controls + 3 gates).
2. **PR #30 appeared mid-round** claiming to close both false-success paths
   (its commit `30f0dee`) plus audit findings F01–F12, opened *for
   independent review* — exactly what issue #22's acceptance criteria demand.
   I ran my full harness against its head. **Independent verification result:
   5 of my 8 new/old gates XPASS on PR #30** (the fixes work), its clean-tree
   suite matches its claimed counts, and `arion/orchestration/authz.py` +
   `arion/state/approvals.py` are **byte-identical to baseline** (the
   authorization system is intact).
3. **What PR #30 fixes (gate-verified):** skipped/unverified work no longer
   produces `prefer` guidance or "achievable" beliefs; episode outcomes map
   honestly (`COMPLETED`+skipped/unverifiable → `failed`); HTTP error statuses
   fail verification (`http_status_ok`); goal explicitly-named resources are
   never substituted away; the goal goes durably `BLOCKED` with a
   `work_skipped` blocker instead of completing.
4. **What remains open (my gates red on PR #30 head, matching its own
   "still open" items 4/6/7 plus two I add):**
   - **task-level** completion truth: tasks with skipped required steps still
     report `COMPLETED` (goal-level BLOCKED does not repair every consumer of
     `task.status`);
   - **conflation**: every execution failure still derives the permission
     belief "is not permitted by current policy" (deriver has no cause
     branch — their open item 7);
   - **contradictions/stale knowledge**: avoid+prefer coexist for the same
     resource; a verified success never clears a stale avoid; `supersede_belief`
     still has **zero production callers**;
   - **baseless provenance**: beliefs with empty evidence lists persist at
     confidence 0.95 and survive restarts;
   - **schema gaps**: no required/optional step marker, no IN_DOUBT vocabulary.
5. The **canonical contract** (§1–§3 below, full text in
   `11-outcome-truth-contract.md`) defines one outcome vocabulary, the
   goal-completion predicate, and the knowledge-promotion predicate, and
   reconciles the "Agents 2/3/4/5" learning workstreams into ONE shared
   validated-knowledge contract (§4 of the contract).

---

## 1. Canonical state/outcome definitions (deliverable 1)

Full normative text: `docs/agent-4-long-term-memory/11-outcome-truth-contract.md` §1.
Summary:

- **Step outcomes (7, closed):** `NOT_RUN`, `SUCCEEDED` (executed + enforced
  verification passed), `UNVERIFIABLE` (executed, no enforced verification),
  `SKIPPED` (required-skip default vs explicitly-optional-skip), `DENIED`
  (authorization decision, pre-execution), `FAILED` (typed cause: execution /
  provider_unavailable / timeout / malformed_result / verification_failed /
  schema), `IN_DOUBT` (mutation dispatched, outcome unknown, fenced).
- **Task terminals:** `COMPLETED` **only if** all required steps verified;
  otherwise `BLOCKED` (typed blockers) / `FAILED` / recovery-fenced. A
  required-skip can never count as handled.
- **Episode outcomes (memory):** adopt PR #30's `episode_outcome_for`
  mapping verbatim — denials→`denied`; mid-execution resume→`recovered`;
  COMPLETED with skipped/unverifiable steps→`failed` (categories
  `skipped_work`/`unverified`); else `failed`.
- **Required vs optional:** the state model has **no** required/optional
  marker (verified: `PlanStep` field list, repro case 3). Contract proposes
  `required: bool = True` (serialized, fail-closed default); until it
  exists, every skip is treated as required.
- **Transition rules** are evidence-driven (audit events), never
  model-asserted: `UNVERIFIABLE→SUCCEEDED` only via later enforced
  verification; `IN_DOUBT` resolves only via authoritative verification or
  operator recovery handling, never by timeout and never auto-repeated for
  non-idempotent mutations; denial-derived knowledge carries the policy
  fingerprint and is re-evaluated on policy change.

## 2. Goal-completion predicate (deliverable 2)

Contract §2. `GOAL_COMPLETED(g)` iff **all**:

- **P1** every REQUIRED step of the final plan is `SUCCEEDED` with enforced
  verification passed (optional steps excluded entirely — they never gate);
- **P2** authoritative post-execution verification: registry/policy-declared,
  runtime-enforced, PASSED; `verification_absent`/`UNVERIFIABLE` ⇒ not
  completed; protocol capabilities verify **status**, not shape
  (`http_status_ok` is the reference fix);
- **P3** evidence the requested outcome occurred: intent-coverage check of
  the FINAL plan against the goal (plan-relative "every step succeeded" is
  necessary, not sufficient); explicitly-named work is never substituted away;
- **P4** no open in-doubt recovery touches the goal;
- **P5** partial completion is typed (`PARTIAL`), never plain `COMPLETED`;
  required-unsatisfied ⇒ `BLOCKED`/`FAILED`.

**Explicitly NOT completion evidence:** model summary/self-report; successful
API response alone; non-empty result; "step handled"; `task.status ==
COMPLETED` with skipped required steps; prerequisites satisfied by
SUCCEEDED-**or-SKIPPED**; a plan that succeeded without addressing the goal.

## 3. Knowledge-promotion predicate (deliverable 3)

Contract §3. Positive achievement knowledge (`prefer`, "achievable", success
lessons) requires **all**: E1 episode `outcome == completed`; E2
`verification.passed` non-empty covering all cited evidence; E3 evidence
steps `SUCCEEDED` (never skipped/unverifiable/failed/denied); E4 verification
ENFORCED (self-reported success caps at informational "re-verify before
relying", never `prefer`); E5 provenance cites episode+reflection+guidance
ids — **empty provenance ⇒ quarantined, never active, never
planning-visible**.

Negative knowledge: failure guidance may promote but must carry the typed
cause. **Permission beliefs only from genuine authorization decisions** —
never from generic exceptions, network failures, timeouts, malformed
results, or verification failures (the deriver firewall; baseline and PR #30
both violate it — reproduced). Confidence calibration table and
contradiction handling (newer verified evidence supersedes stale failure;
pending contradiction ⇒ ×0.3 + retrieval-excluded; both-active is a
violation) and correction (append-only supersession with reason+evidence;
wire `supersede_belief`; no auto-delete) are specified in contract §3.3–§3.5.
The memory-never-authorizes firewall (§3.6) is invariant.

## 4. Exact reproducible regression tests (deliverable 4)

| Artifact | Content | Baseline result | PR #30 head result |
| --- | --- | --- | --- |
| `tests/test_agent4_outcome_truth_regression.py` (new) | 6 positive controls (denial≠success, failure≠denial, memory-off truth, interruption produces no knowledge, in-doubt fence never prefers, verified success MAY prefer) + 8 strict-xfail desired-invariant gates | `6 passed, 8 xfailed in 1.16s` | normal mode: `6 failed, 10 passed, 6 xfailed` — **5 of 6 failures are XPASS(strict) = fixes verified**; 1 is a control semantic drift (below); `--runxfail`: `7 failed, 15 passed` |
| `tests/test_agent4_false_success_memory_regression.py` (R-01, round 1, unchanged) | 5 controls + 3 gates | `5 passed, 3 xfailed in 0.06s` | all 3 gates **XPASS** (fixed); 1 control (`..._recorded_faithfully...`) fails because PR #30 intentionally changes unverified-"completed" episodes to `outcome=failed` — an improvement; the control needs a one-line rebaseline **when the fix merges** (documented here, not silently changed) |
| `scripts/agent4_round21_outcome_truth_repro.py` (new) | the 12-case harness, tree-agnostic (`ARION_ROOT`), no network, deterministic, ~2 s | summary table below (baseline) | summary table below (PR #30) |

Commands (exact):

```
.venv/bin/python -m pytest tests/test_agent4_outcome_truth_regression.py -v -p no:cacheprovider
.venv/bin/python -m pytest tests/test_agent4_false_success_memory_regression.py -v -p no:cacheprovider
.venv/bin/python -m pytest --tb=short -p no:cacheprovider        # full suite
.venv/bin/python scripts/agent4_round21_outcome_truth_repro.py   # 12 cases
# PR #30 verification (read-only clone at /tmp/pr30, own venv):
ARION_ROOT=/tmp/pr30 /tmp/pr30/.venv/bin/python scripts/agent4_round21_outcome_truth_repro.py
```

Full evidence: `docs/agent_reports/evidence/agent4-r21-gate-matrix.txt`
(all commands + counts), `agent4-r21-repro-baseline.txt`,
`agent4-r21-repro-pr30.txt`, `agent4-r21-goal-probe-pr30.txt`.

## 5. Before-and-after evidence (deliverable 5)

12-case harness, **before** = baseline `8e490ef`/`6e56856`; **after** =
PR #30 head `5c77a23` (code `30f0dee`), both run with the identical harness:

| Case | Before (baseline) | After (PR #30 head) | Delta |
| --- | --- | --- | --- |
| 1 all required skipped | **DEFECT**: task `completed`, episode `completed`, `prefer … prior success`, beliefs "achievable" 0.675 + procedural 0.9 | knowledge path **FIXED**: episode `failed`, `verification.skipped=[0]`, guidance `[]`, belief "was not achieved: … skipped_work"; GOAL `BLOCKED` (`work_skipped` blocker, typed, explainable); **task still `COMPLETED`** | FIXED at knowledge+goal level; task-level open |
| 1-off memory disabled | CONTAINED (step genuinely executed) | CONTAINED | — |
| 2 partial skip | **DEFECT**: `list succeeded + read skipped → completed`; prefer from the succeeded step only, "achievable" beliefs retained | same knowledge fix as case 1; goal BLOCKED; task COMPLETED | PARTIAL FIX |
| 2-off | CONTAINED | CONTAINED | — |
| 3 required/optional marker | SCHEMA-GAP (no field) | SCHEMA-GAP (unchanged) | OPEN |
| 4 authorization denied | SOUND: task `failed`, episode `denied`, denials=1, `permission.denied` event, avoid "not permitted" (legitimate), belief 0.742 | SOUND (identical) | — |
| 5 capability execution fails | SOUND at task/episode level (`failed`, denials=0, typed category) **but** derived belief "not permitted by current policy" 0.595 — conflation | identical (conflation persists — their open item 7) | OPEN (conflation) |
| 5-off | SOUND | SOUND | — |
| 6 HTTP 500 valid shape | **DEFECT**: `schema_keys` presence-check passed → step `succeeded`, task `completed`, `prefer`, "achievable" | **FIXED**: verification policy `http_status_ok {min:200,max:299}` → step `failed`, task `failed`, episode `failed`, avoid guidance | FIXED (gate XPASS) |
| 6-off | DEFECT-TRANSIENT (engine-level lie) | **FIXED at engine level**: task `failed` even with memory off | FIXED |
| 7 verification unverifiable | **DEFECT** (R-01 gates red): unverified success → prefer + achievable | **FIXED** (all 3 R-01 gates XPASS; unverified "completed" → episode `failed`, category `unverified`) | FIXED |
| 8 interrupted before execution + restart | SOUND-NO-KNOWLEDGE (0 episodes learned; task stays RUNNING) | unchanged | OPEN (no IN_DOUBT/INTERRUPTED vocabulary; lost work invisible) |
| 9 mutation in-doubt after crash | SOUND-DIRECTION (fence → `failed` → avoid, never prefer) / SCHEMA-GAP (`RecoveryStatus` = required/acknowledged only) | unchanged | OPEN (vocabulary) |
| 10 repeated attempts, conflicting observations | **DEFECT**: timeout-failure + verified-success episodes coexist; beliefs "not permitted" 0.595 AND "achievable" 0.675 active simultaneously; no contradiction detection | unchanged (their open item 6 family) | OPEN |
| 11 false knowledge already in memory | **DEFECT**: baseless belief (empty provenance, conf 0.95) survives restart, surfaced to strategy selection; `supersede_belief` zero production callers | unchanged (grep-verified on their tree: definition only) | OPEN |
| 12 later genuine success vs stale avoid | **DEFECT**: avoid+prefer coexist for `notes.txt`; next real run SKIPPED + `completed` ("prior failure (execution): connection timeout") although memory-off arm executes genuinely | avoid+prefer still coexist; goal BLOCKED (no false success) but the resource is **never re-verified** — false pessimism with a false-success signature (their open item 6) | PARTIAL FIX |

**Goal-level probe (PR #30, verbatim in evidence file):** case 1 yields
`GOAL status: GoalStatus.BLOCKED` with blocker
`{type: work_skipped, plan_version: 1, steps: [{step_index: 0, capability:
filesystem.read, action: read, reason: "prior failure (execution): … the
goal explicitly names this resource, so substituting other work is not
allowed"}], detail: "1 required step(s) of plan v1 were skipped (memory
guidance) and never succeeded; the goal's work was not performed"}` while
`TASK status: TaskStatus.COMPLETED steps=['skipped']`.

**Independent verification of PR #30's own claims:**
- Clean-tree full suite (my run, my venv, no agent-4 files present):
  **2602 passed, 3 skipped, 221.27 s** — matches its claimed counts.
- Security boundary: `git diff 8e490ef..pr30 -- arion/orchestration/authz.py
  arion/state/approvals.py` → **empty** (byte-identical). `registry.py` +109
  is the F11 closed-taxonomy hardening (additive, fails closed).
- Its "still open" list items 4 (plan-relative completion), 6 (denial-avoid
  never expires), 7 (deriver conflation) are **independently confirmed** by
  my red gates on its head. Its Path A/B fixes are **independently confirmed**
  by my XPASSing gates.

## 6. Current code locations requiring correction (deliverable 6)

Baseline line references (`8e490ef`); PR #30 shifts engine lines (~+500 in
`engine.py`). Status column = verified on PR #30 head.

| # | Location | Defect | PR #30 |
| --- | --- | --- | --- |
| 1 | `memory/guidance.py` `build_guidance_for_episode` completed-branch (`_first_resource` unfiltered by step status) | skipped/unverified work → `prefer … prior success` | **fixed** (gate XPASS) |
| 2 | `cognition/deriver.py:71–77` | every `avoid` → "is not permitted by current policy" regardless of cause (docstring promises a cause branch that does not exist); conflation of timeout/execution failure with authorization denial | **open** (their item 7) |
| 3 | `orchestration/engine.py:5070–5080` `_verify` (`schema_keys` = key presence) + `capabilities/http.py:208` (`default_verification=schema_keys(status,body)`) | HTTP 500/404 with right-shaped body = "verified success" | **fixed** (`http_status_ok`, registry-authoritative) |
| 4 | `engine.py:2995–3011` completion ("every step handled → COMPLETED"; SKIPPED counted) + `:3638` `_complete_task_shared` | required-skipped → task COMPLETED | **open at task level** (goal-level BLOCKED added; task still COMPLETED) |
| 5 | `engine.py:4114` prerequisites satisfied by SUCCEEDED-**or-SKIPPED** (PR #30: same rule, line 4613) | skipped prerequisite unblocks dependent work | **open** (unchanged) |
| 6 | `engine.py:5453` `learn_from_terminal_tasks` (terminal = COMPLETED\|FAILED) | interrupted/RUNNING work never learned (no false knowledge, but lost work invisible); COMPLETED-with-skips learned as honest `failed` episodes post-PR#30 | **partially addressed** (episode honesty); vocabulary gap open |
| 7 | `memory/retrieval.py:61` + `memory/store.py` (`limit=max(50, top_k*4)`, 50-newest window) | old-but-true knowledge unreachable (reliability defect, distinct from falsity) | **open** (unchanged) |
| 8 | `state/models.py` `PlanStep` | no required/optional marker | **open** |
| 9 | `state/recovery.py:33` `RecoveryStatus` (required/acknowledged), `StepStatus` | no IN_DOUBT/AMBIGUOUS vocabulary for interrupted/in-doubt work | **open** |
| 10 | `cognition/store.py:221` `supersede_belief` | zero production callers — correction mechanism exists but is unwired | **open** |
| 11 | `cognition/state.py:52` `persist_belief` / `SQLiteCognitiveStore.persist_belief` | no evidence-provenance gate: baseless beliefs persist as active | **open** |
| 12 | `memory/lifecycle.py:104–115` `verification.unverifiable` | baseline: write-only token, zero consumers | **fixed** (consumed by outcome mapping + categories) |

## 7. Interface conflicts with other agent branches (deliverable 7)

1. **PR #30 overlaps every contract touchpoint**: `memory/{guidance,
   lifecycle,reflector,models}.py`, `cognition/deriver.py`,
   `intelligence/{planner,model_planner}.py`, `orchestration/engine.py`
   (+643), `cognition/progress.py` (+83). **Consequence:** contract items
   §1.1/§1.2/§2-P1/§3.2/§3.4/§3.5 must be implemented ON TOP of PR #30 (or
   its successor), not against baseline — sequencing constraint, see §8.
2. **`apply_guidance_to_steps(..., goal_description=...)`** — PR #30 adds an
   optional 5th parameter ("EXPLICITLY REQUESTED WORK IS NEVER SUBSTITUTED
   AWAY"). Any planner applying memory guidance must pass the goal (PR #30
   review §5.2). My round-1 R-01 file and this round's tests do not call it
   directly; no test conflict. Downstream seams (PR #28/#29 designs) inherit
   the requirement.
3. **Three learning/self-improvement design packages now exist**: this
   package (`docs/agent-4-long-term-memory/01–11`), `CONTINUOUS_LEARNING_DESIGN.md`
   (PR #30, design-only), PR #28 `docs/self-improvement/`. Contract §4 makes
   `11-outcome-truth-contract.md` the shared layer and requires the other two
   to consolidate as amendments — one vocabulary, no parallel contracts.
4. **ADR-064 three-way collision** (PR #25 fencing — implemented; PR #28
   self-improvement; PR #29 governor). This contract assigns **no number**
   (registry-pending, per freeze).
5. **Gate-test overlap**: PR #30 `tests/test_false_success_memory_invariant.py`
   (28 tests) vs my 11 gates (R-01 3 + outcome-truth 8). No file conflict;
   mine additionally pin task-level completion truth, the permission-belief
   firewall, contradiction coexistence, stale-avoid clearing, and
   baseless-provenance — none of which PR #30 covers. Keep both until merge,
   then reconcile into one suite.
6. **PR #21 supersession** (PR #30 review §3): my R-01 file is NOT part of
   #21 and does not conflict; #21's audit harness files are superseded by
   PR #30's fixed versions.
7. **Report placement**: PR #30's review notes root-level vs
   `docs/agent_reports/` inconsistency; this report follows
   `docs/agent_reports/` (consistent), evidence under
   `docs/agent_reports/evidence/` (their precedent).

## 8. Integration sequence preserving existing security boundaries (deliverable 8)

Freeze-preserving order (no merges performed by this round; sequence is a
proposal for the central coordinator):

- **S0 — freeze holds.** This round's diff is docs + tests + one evidence
  script; `arion/` untouched (verified).
- **S1 — central ADR registry** resolves the 064 collision; this contract
  gets a number only when the registry assigns it.
- **S2 — merge order per PR #30 review §3:** #25 first → PR #30 (superset);
  close #21 as superseded; take #27's lockfile + workflow text as proposal
  only. Security check already performed: `authz.py`/`approvals.py`
  byte-identical; F05/F06/F10 containment rides with #25.
- **S3 — adopt the implemented half of the contract** (episode outcome
  mapping, `work_skipped` blocker, `http_status_ok`, substitution guard)
  **with my 5 XPASSing gates as the acceptance tests** — at merge time the
  strict-xfail markers are removed (the suite mechanically enforces this).
  Rebaseline the one R-01 control (`outcome=completed` → `failed` for
  unverified tasks) in the same commit.
- **S4 — assigned implementation task:** contract §1.1 `required` field +
  §1.2/§2-P1 task-level completion truth (task `BLOCKED`, not `COMPLETED`,
  when required work is skipped) + §2-P5 typed PARTIAL. Acceptance: my two
  task-level gates go green; prerequisite rule (§6 #5) revisited.
- **S5 — assigned task:** §3.2 permission-belief firewall (cause-typed
  deriver; permission statements only from denial events; policy fingerprint
  + re-evaluation on policy change). Acceptance: conflation gate goes green;
  their open item 7 closes.
- **S6 — assigned task:** §3.4/§3.5 contradiction detection + wire
  `supersede_belief` (reason + evidence, append-only) + baseless-provenance
  gate in `persist_belief`. Acceptance: contradiction, stale-avoid, and
  provenance gates go green; their open items 4/6 close.
- **S7 — §2-P3 intent coverage** at the planner/evaluator boundary (their
  §2.1 redesign) so no future plan transformation can reintroduce
  "completed by doing other work".
- **S8 — benchmark validation** (`08-benchmarks.md` B-series: memory-off
  control arms, guidance-harm ≤ 2%, Δsuccess ≥ +10pp target): demonstrates
  acceptance criterion 2 ("corrected knowledge improves future decisions")
  with measurements, not assertions.
- **S9 — close issue #22 items** only after S3–S8 review; re-run the
  tree-agnostic harness + gate suite on merged `main`
  (`ARION_ROOT=<repo> python scripts/agent4_round21_outcome_truth_repro.py`).

**Security preservation at every step:** no changes to `authz.py`,
`approvals.py`, capability registration, approval binding, or recovery
fencing; memory/cognition remain informational and never authorize
(contract §3.6); no new scopes, no network changes, no new autonomous
subsystems.

## 9. Remaining unverified assumptions (deliverable 9)

1. **Agent roster:** the numbered "Agents 2, 3, 4, 5" grouping cannot be
   resolved from the repository (charter defines named workstreams Gemini/
   Arena/Claude/DeepSeek as issues #17–#20; PR #28 = "Agent 9", PR #29 =
   "Agent-11"). Contract §4 reconciles against file/PR-level facts, which
   hold under any roster mapping.
2. PR #30's §6 claims about #27's hash-pinned lockfile and #29's governor
   library were **not** re-verified (out of scope); I verified its own test
   counts and the false-success fixes.
3. **Model-backed paths untested:** no provider is configured in this
   sandbox, so `RealModelPlanner`/`ModelReflector` were not exercised. PR #30
   open item 5 (model reflections validated structurally only, can claim
   success for a non-success episode) is therefore unverified here; contract
   §3.3 caps self-reported confidence but that cap is not yet tested.
4. Scheduler/reclaim interactions with RUNNING tasks were not fully exercised
   (case 8 used `scheduler_reclaim_on_start=False` wiring).
5. **Consumer audit of `task.status`** is incomplete: besides
   `learn_from_terminal_tasks`, the progress evaluator and CLI, other
   consumers may exist; the task-level gate (§6 #4) assumes the conservative
   position that any consumer can be misled.
6. Line numbers cite baseline `8e490ef`; PR #30 shifts them (e.g.
   prerequisites 4114 → 4613).
7. My v1 performance measurements (LTM package `07`/`09`: ~0.4 ms/episode,
   6.3 MB/10k episodes, retrieval ~1.1 ms) were not re-run this round.
8. PR #30's substitution guard was verified only for the guidance-driven
   path; the model-planner fallback and any future transformation are
   untested (their §2.1 says exactly this).
9. Case 9 verified the fence + vocabulary facts, not a real crash-window
   mutation (PR #30's F10 child-process crash tests cover that; I did not
   independently re-run them).
10. PR #30's `deriver.py` diff (+8 lines) was not fully read; my verdict on
    conflation is behavioral (reproduced on its head), not diff-based.

## 10. Acceptance criteria status

1. **"Demonstrate Arion cannot convert unexecuted or unverified work into
   successful knowledge"** — Baseline: **NO** (reproduced: cases 1/2/6/7/11/12).
   PR #30 head: **PARTIAL** — the knowledge/promotion path is fixed and
   gate-verified (no `prefer`/"achievable" from skipped or unverified work;
   honest episode outcomes; HTTP status fixed; goals durably BLOCKED), but
   task-level status still claims `COMPLETED` when required steps were
   skipped (two gates remain red by design). The criterion is met at the
   knowledge level and NOT yet at the task-status level.
2. **"Corrected knowledge improves future decisions"** — mechanism
   demonstrated (planning-memory-influence events; memory-off arms isolate
   the causal effect of guidance; case 12 quantifies the harm of stale
   knowledge; case 1 shows the corruption loop end-to-end). Measured
   improvement (Δsuccess / guidance-harm benchmarks) is specified in
   `08-benchmarks.md` and sequenced at S8 — not re-run this round.
3. **"The existing authorization system remains intact"** — **YES**:
   `authz.py`/`approvals.py` byte-identical between baseline and PR #30
   (diff-verified); denial vs execution-failure discrimination SOUND on both
   trees (cases 4/5 controls); bootstrap fail-closed policy unchanged; no
   test or production code in this round touches authorization.

**"Do not build around an incorrect definition of success."** — the
contract (`11-outcome-truth-contract.md`) is that definition, proposed for
central adoption under the freeze; nothing here implements it unilaterally.

---

## Appendix A — evidence files

| File | Content |
| --- | --- |
| `evidence/agent4-r21-repro-baseline.txt` | 12-case harness transcript, baseline (210 lines, verbatim) |
| `evidence/agent4-r21-repro-pr30.txt` | 12-case harness transcript, PR #30 head (210 lines, verbatim) |
| `evidence/agent4-r21-gate-matrix.txt` | every command + exact result for all test runs (baseline + PR #30, normal + `--runxfail`), security diffs |
| `evidence/agent4-r21-goal-probe-pr30.txt` | goal-level BLOCKED/work_skipped probe output + `supersede_belief` caller grep |

## Appendix B — key verbatim excerpts (baseline → PR #30)

Case 1, baseline:

```
task.status=completed steps=[('filesystem.read', 'read', 'skipped')]
new episode outcome=completed verification={"passed": [], "failed": [], "policies": {"0": "schema_keys"}, "unverifiable": []}
knowledge derived from ALL-SKIPPED run: guidance=[('prefer', 'filesystem.read', 'notes.txt', 'prior success')]
                                      beliefs=[('semantic', "filesystem.read/read on 'notes.txt' is achievable", 0.675),
                                               ('procedural', "Goal 'read notes.txt' is achievable with the current capability set.", 0.9)]
```

Case 1, PR #30 head (same harness):

```
task.status=completed steps=[('filesystem.read', 'read', 'skipped')]   # task-level still COMPLETED
skip provenance: [... 'substitution_refused': True] skipped_reason='... the goal explicitly names this resource, so substituting other work is not allowed'
new episode outcome=failed verification={"passed": [], "failed": [], "skipped": [0], "policies": {"0": "schema_keys"}, "unverifiable": []}
knowledge derived from ALL-SKIPPED run: guidance=[]
                                      beliefs=[('procedural', "Goal 'read notes.txt' was not achieved: the task ended with skipped_work work.", 0.7)]
GOAL status: GoalStatus.BLOCKED  (blocker type=work_skipped, detail="1 required step(s) of plan v1 were skipped (memory guidance) and never succeeded; the goal's work was not performed")
```

Case 6, baseline → PR #30:

```
BEFORE: task.status=completed step.status=succeeded step.result.status=500   verification=schema_keys{status,body}
AFTER:  task.status=failed   step.status=failed   verification=http_status_ok{min:200,max:299}   episode outcome=failed
```

Case 5/10 conflation, unchanged on PR #30 (their open item 7):

```
belief from a TIMEOUT:   "http.get/get on '…' is not permitted by current policy"  (conf 0.595)
belief from a DENIAL:    "filesystem.read/read on '/etc/evil.txt' is not permitted by current policy"  (conf 0.742)
-> identical statement shape; only confidence differs. The deriver has no cause branch.
```