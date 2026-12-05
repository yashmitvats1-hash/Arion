# ARION Round 2.2 — Agent 9 deliverable

**Landscape verification, PR #30 independent validation, the xfail-conversion
inventory, and the mapping of every open prototype to the Round 2.2 canonical
contracts.**

- Date: 2026-12-04 (UTC)
- Branch: `arena/39a8d010-arion` (PR #28)
- Role this round: Agent 9 is not named in any Round 2.2 role bucket
  (6 / 14 / 15 / 2-3-5 / 17 / 20), so this session executes the
  **"all other agents"** mandate — freeze feature expansion, map current
  prototypes to the canonical contracts, identify what should be retained,
  discarded, or deferred — plus the standing independent-verification duty
  (reproduce rather than trust; Rule 4: passing isolated tests are not
  system-wide proof).
- **Freeze compliance: the only changes on this branch this round are this
  document and a merge of `origin/main` (`77dad38`).** No production code
  changed. No xfail record was converted (that is Agent 14's named task —
  this document hands them a verified inventory instead). No experimental
  branch was merged. Nothing was weakened.

---

## 0. Environment note (transparency)

The sandbox was recreated before this round: the local branch ref had been
reset to the branch point and the clone was **shallow** (`.git/shallow`
grafted `77dad38` and `8e490ef`, which made `git merge origin/main` fail with
"refusing to merge unrelated histories" even though `77dad38`'s real parents
are `8e490ef` + `1bbad35`). Recovery performed: verified all 13 tracked files
byte-identical to the pushed `151d370`, `git fetch --unshallow origin`
(local-only fix; remote history untouched), then merged `origin/main`
cleanly — **`5b8911d`**, zero conflicts (PR #21's 7 files vs this branch's
docs/tests: no overlap). Post-merge sanity: `tests/test_issue18_audit_regressions.py`
(merged from #21) runs 10 passed / 12 xfailed on this unfixed tree (the 12
defect records xfail correctly), and both my gates run unchanged (8 passed /
15 xfailed).

---

## 1. Landscape at Round 2.2 time (re-verified 2026-12-04)

| Ref | Head | State | Round 2.2 disposition |
|---|---|---|---|
| `origin/main` | `77dad38` | **moved**: PR #21 merged (7 files: audit doc, 3 evidence files, 2 scripts, audit gate test) | new baseline |
| PR #30 | `113b788` | OPEN — "Remediate audit findings F01-F04, F07-F09, F11, F12 and close both false-success paths (issue #22)"; 47 commits, 91 files, +17,212/−168; base `8e490ef` (stale vs main); **contains #25's head `7c3bce9` as a merge parent (superset of #25)**; opened *for independent review*, not for merge | retain as the remediation candidate — independently validated in §2 |
| PR #25 | `7c3bce9` | OPEN | **discard after #30 lands** (contained; #30's body warns merging #25 afterwards conflicts in 8 files) |
| PR #27 | `563f7f4` | OPEN (= #25 + lockfile + `.gitignore` + ADR-064-in-doubt doc) | defer — not included in #30; unique value is `requirements-dev.lock` (hash-verified per #30's body); its CI lane is text-only (Round 1: zero workflow files on the branch) |
| PR #29 | `2b20fc7` | OPEN (governor + learning-layer guards + Agent 11 map/suite) | retain — contract input; governor still unwired (B7 dual-authority risk stands) |
| PR #28 | `151d370` → `5b8911d` | OPEN (this branch) | retain — Round 1/2.1 gates (the conversion source, §3) + contract proposals |
| PR #16 | `9909988` | OPEN (charter docs) | defer — coordinator |

**ADR-064 three-way collision persists**: in-doubt mutation fencing
(#25, carried into #30), safe self-improvement boundary (#28), resource
governor (#29). #30's own body confirms: "need a central registry." No ADR
number is assigned or renumbered by this document.

---

## 2. Independent validation of PR #30 — every headline claim reproduced

All runs local (the repository has no CI), in a worktree at `113b788` using
the main `.venv`; pytest resolves `arion` from the worktree (verified via
`arion.__file__`), scripts pinned with `PYTHONPATH`. **Not one claim diverged.**

| #30 claim | My verification | Result |
|---|---|---|
| Full suite at `113b788`: 2637 collected; 2626 passed, 3 skipped, 8 xfailed (strict), exit 0 | full-suite run in worktree | **exact match** — 2626 passed, 3 skipped, 8 xfailed, exit 0 (226.75 s) |
| `test_round21_outcome_truth.py`: 24 passed, 8 xfailed (strict) | direct run | **exact match** (32 markers: 24 `.` + 8 `x`) |
| `test_false_success_memory_invariant.py`: 28 passed | direct run | **exact match** (28 dots) |
| `UNFIXED_GATES` empty: every strict xfail now an ordinary passing test | direct run + skip reason | **match** — 23 passed, 1 skipped, 0 xfailed; the skip is `got empty parameter set for (probe, finding, invariant)` — the probe set is empty *because every finding is fixed* |
| Repro harness: 12 cases, 0 reproduced | `scripts/audit_issue18_repro.py` with pinned `PYTHONPATH` | **match** — 12/12 `reproduced=false` (all twelve issue-#18 defects unreachable on #30's tree) |
| Controls: 10/10 rejected, exit 0 | `scripts/audit_issue18_controls.py` | **match** — 10/10 `rejected=true` |

Mechanism spot-checks (evidence for the mapping in §4, not a full patch
audit — that is Agent 20's lane):

- **F02 fix is real and strong**: the hostile model proposal (read-for-rename)
  is refused at planning time — task `failed`, error: *"planning failed: goal
  'rename …' requests the 'rename' effect but no step performs a mutating
  action (plan: filesystem.read.read(read_only))"* (`intelligence/goal_coverage.py`,
  `check_goal_coverage`).
- **F11 fix is real**: registration of an out-of-taxonomy declaration now
  raises `ActionDeclarationError` at `registry.py:274` ("outside the closed
  risk taxonomy ['high','low','medium','none'] … ADR-062 D2") — refuse-at-registration,
  fail closed.
- **F07 fix is real**: the post-approval payload swap no longer executes —
  the file is never written (the approval is bound to a `params_digest`).
- **F03 approach**: goal-level `work_skipped` blocker
  (`engine.py:2378-2391`, `gm.set_blocked`, `goal.work_skipped` event) +
  honest episode derivation + `skipped_steps` in the `task.completed`
  detail. **But the task-level branch is unchanged** — see finding R22-1 (§4.2).
- **New IN_DOUBT fence at completion**: `_fence_task_on_in_doubt_mutation`
  (`engine.py:3478`) gates the terminal-completion branch.
- **C05 confirmed at source**: `cognition/deriver.py:72-73` mints
  *"{capability}/{action} on {resource!r} is not permitted by current policy"*
  for EVERY `avoid` guidance row — including avoids derived from ordinary
  execution failures. This is a direct violation of Round 2.2's learning
  guarantee #2 (§4.3).

---

## 3. The xfail-conversion inventory (verified input for Agent 14)

Round 2.2 Rule (Agent 14): *"Convert known false-success tests into ordinary
permanent passing regression tests after the fix. Do not leave critical fixed
defects as strict xfails."* My branch owns 15 strict-xfail defect records
(Round 1: F01/F03/F04/F12 in `tests/test_false_success_memory_e2e.py`;
Round 2.1: F02/F05/F06/F07/F08/F09/F10/F11 + chains C1/C2/C3 in
`tests/test_round21_twelve_case_gate.py`). Run on #30's tree
(`113b788`, both files copied in):

**Result: 12 XPASS(strict) + 3 stale-shape failures + 8 hard-invariant passes.
All 15 defects are confirmed fixed by #30; 12 records need marker removal,
3 need assertion rewrites. Zero records indicate a remaining defect.**

| Record | Result on #30 tree | Conversion action (Agent 14) |
|---|---|---|
| R1 F01 rename-postcondition | XPASS(strict) | remove marker → hard gate |
| R1 F03 zero-execution skip | XPASS(strict) | remove marker → hard gate |
| R1 F04 HTTP-500 | XPASS(strict) | remove marker → hard gate |
| R1 F12 non-finite persistence | XPASS(strict) | remove marker → hard gate |
| R21 F05 git `.git` symlink | XPASS(strict) | remove marker → hard gate |
| R21 F06 write temp symlink | XPASS(strict) | remove marker → hard gate |
| R21 F08 redirect boundary | XPASS(strict) | remove marker → hard gate |
| R21 F09 provider unbounded read | XPASS(strict) | remove marker → hard gate |
| R21 F10 crash-append duplicate | XPASS(strict) | remove marker → hard gate |
| R21 C1 restart retention | XPASS(strict) | remove marker → hard gate |
| R21 C2 subsequent-planning influence | XPASS(strict) | remove marker → hard gate |
| R21 C3 memory-off engine-level | XPASS(strict) | remove marker → hard gate |
| R21 F02 model rename | fails on a STALE harness assumption (`planner.last_source is None`; the fix refuses the plan before the source marker is set — verified: task `failed`, planning refused) | rewrite: assert planning refusal / task-not-completed; drop the `last_source` assumption |
| R21 F07 approval payload swap | fails on a STALE harness assumption (test reads the file unconditionally; the fix prevents the write, so the file never exists) | rewrite: assert the swapped payload is NEVER written (file absent or content ≠ `SUBSTITUTED_PAYLOAD`); handle the new pause/fence flow |
| R21 F11 taxonomy fail-open | fails at `registry.register(...)` — the fix raises `ActionDeclarationError` (verified) | rewrite: assert registration raises `ActionDeclarationError` for out-of-taxonomy declarations |

The 8 hard invariants (Round 1 Part A ×3: denied / failed / unverifiable-refused;
Round 2.1 Part A ×5: vocabulary+importance+privacy pin, memory-off F03
contrast, crash-leaves-no-durable-completion, approval-fingerprint durability,
URL-boundary authority) **all still pass on #30's tree** — they survive the
production changes intact and should be kept as-is. Note A1's pin held
because #30 kept `EPISODE_OUTCOMES` at 4 values (§4.1).

**Sequencing hazard (flag to coordinator):** if #30 and #28 co-land without
this conversion, the merged tree FAILS (12 XPASS-strict errors + 3 stale-shape
failures from my records). Conversion is a hard prerequisite for co-landing,
and it must happen on the merged tree (main + #30 + #28), not in isolation.
The same rule applies in mirror image to #30's own 8 strict gates
(`ROUND21_UNFIXED_GATES`: `R21-C03-optional-step`,
`R21-C05-permission-belief-from-non-authorization-failure`,
`R21-C07-structural-verification-is-not-outcome-verification`,
`R21-C11-legacy-poisoned-episode`, `R21-C11-poisoned-belief`,
`R21-C12-stale-avoid-not-corrected`) — those must not survive the fixes that
close them.

---

## 4. Mapping prototypes to the Round 2.2 canonical contracts

### 4.1 Required outcome semantics (the seven outcomes)

**#30 keeps `EPISODE_OUTCOMES = ("completed", "failed", "denied", "recovered")`
— the vocabulary was NOT extended.** Its approach is behavioral: make false
`completed` unreachable (goal blockers, planning refusal, honest episode
derivation, capability-level fixes) rather than renaming the state space.
Mapping each Round 2.2 outcome to #30's current mechanism:

| Round 2.2 outcome | #30 mechanism | Residual gap |
|---|---|---|
| SUCCEEDED | executed + registry verification passed; episode `verification.passed` | "verified" still means "passed a structural policy" (C07): error-shaped observations accepted; `schema_keys` with no `keys` checks nothing |
| SKIPPED | `skipped_reason` + goal `work_skipped` blocker + `skipped_steps` event detail | no required/optional distinction (C03): an optional skip over-blocks the goal (false-NEGATIVE, not false success) |
| DENIED | denial events → episode `denied`; poisoned `prefer` cannot authorize a later attempt (matrix, memory on+off) | none observed |
| FAILED | unchanged; `_category_for` typing intact | none observed |
| UNVERIFIABLE | ADR-060 D9 `verification.unverifiable` index; unverifiable mutation refused pre-side-effect (my Part A, still passes) | C07 partial |
| IN_DOUBT | durable mutation-intent journal + fencing (#25) + new `_fence_task_on_in_doubt_mutation` at completion; matrix: effect applied once, never repeated, never reported completed | not a first-class vocabulary value — carried by events/journal |
| NOT_RUN | planning refusal (`check_goal_coverage`) → task `failed` with planning error; no vocabulary value | attribution lives in error text, not a status |

**Contract decision needed (coordinator + Agents 2/3/5 + completion owner):**
either extend the vocabulary (my Round 2.1 §2 proposal stands as input, still
without an ADR number) or formally declare the event+blocker mapping
(canonical: outcomes observable via episode structures, blockers, and event
details) and amend Round 2.2's wording accordingly. Either is defensible;
ambiguity is not — three of the round's regression cases (3, 7, 9) read
differently under each choice.

### 4.2 Completion contract — and NEW finding R22-1

#30's completion stack: plan-relative progress + goal-coverage validation
(refusal at planning) + `work_skipped` goal blocker + in-doubt fence +
`skipped_steps` audit detail. **R22-1: the task-level branch still marks a
task whose REQUIRED step was skipped as `TaskStatus.COMPLETED`**
(`engine.py:3488`, comment "every step handled -> terminal COMPLETED
(existing semantics)"). Verified empirically on #30's tree: cycle-2 goal
`read definitely_absent_r22.txt` → goal `blocked`, episode outcome `failed`,
**task `completed`** with the step `skipped`. #30's own
`tests/test_f03_skipped_work.py:339` codifies the permissive task-level
semantics (`assert task.status.value in ("failed", "completed")`).

Round 2.2 wording: *"A task may only be marked successful when its required
work has actually executed and authoritative verification establishes the
required outcome."* Under a strict reading, R22-1 is a remaining violation at
the TASK level (the goal and knowledge layers are honest; the task row is
not). Required decision (coordinator/Agent 6): either change the task-level
marker for skipped-required work, or formally reclassify `TaskStatus.COMPLETED`
as an execution receipt whose success semantics live in the goal status +
episode outcome + `skipped_steps` evidence — and say so in the canonical
completion contract. This is exactly the class of ambiguity that produced the
original defect (the old `test_step_skipped.py` contract), so it should be
settled in writing, not left in a comment.

### 4.3 Memory-promotion contract — Round 2.2 learning guarantees vs #30

| Guarantee | Status on #30 | Evidence |
|---|---|---|
| 1. Failed/skipped/denied/unexecuted/unverifiable/in-doubt outcomes must not independently produce positive success knowledge | **met at the source**; legacy poisoned knowledge is NOT re-validated (C11 ×2 gates) | Path A/B fixes + `test_false_success_memory_invariant.py` (28 passed, verified); my C1/C2/C3 records XPASS; C11 registered open |
| 2. Permission beliefs only from actual authorization evidence — never ordinary execution errors | **VIOLATED** (C05) | `deriver.py:72-73` mints "is not permitted by current policy" from any `avoid` row, including execution-failure avoids (verified at source); registered as `R21-C05-permission-belief-from-non-authorization-failure` |
| 3. Knowledge retains provenance, outcome, verification status, confidence, contradiction/correction history | **partial** — provenance/outcome/verification-index/confidence all present and append-only-versioned; contradiction/correction history ABSENT (no correction API; my Round 2.1 gap G-2 stands; #30's C11/C12 stand) | episode structures + `cognition/models.py` versioning; C11/C12 registered open |

**Round 2.2 acceptance criterion "Memory cannot promote invalid outcomes into
positive knowledge":** met for NEW knowledge (the chains are closed — my 15
records all confirm), NOT met for PRE-EXISTING poisoned knowledge (C11) — a
poisoned legacy episode still yields `prefer` guidance and a poisoned belief
still selects `capability_verified`. **Acceptance criterion "corrected
knowledge improves future decisions":** NOT met — #30 self-reports this via
C12 (a later verified success does not lift an earlier `avoid`; the next goal
is blocked with `work_skipped`). The round therefore cannot fully close on
#30 alone; C11/C12 need the contract agents' re-validation/correction design.

---

## 5. The fifteen required regression cases — cross-walk

Coverage on #30's tree (`113b788`), combining #30's suites, its matrix file,
#29's suite, and my two gates. Status: FIXED (covered by passing tests) /
GAP (mechanism absent) / OPEN (registered defect) / PARTIAL.

| # | Case | Covered by | Status |
|---|---|---|---|
| 1 | all required steps skipped | #30 matrix (pass); `test_f03_skipped_work.py` (18); my R1-F03 record (XPASS) | FIXED — knowledge honest, goal blocked; task-level caveat R22-1 |
| 2 | some required steps skipped | #30 matrix (pass) | FIXED — R22-1 caveat |
| 3 | optional skip with all required verified | #30 matrix + gate `R21-C03` (xfail) | GAP — no required/optional distinction exists; optional skip over-blocks (false-negative) |
| 4 | authorization denial then replanning | #30 matrix (pass, memory on+off; poisoned `prefer` cannot authorize); my R1 Part A denied invariant (passes); A1 vocabulary pin | FIXED |
| 5 | capability failure then replanning | #30 matrix (pass, on+off); my R1 Part A failed invariant (passes) | FIXED |
| 6 | HTTP 500 with valid body | #30 matrix (pass); `test_f04_http_status_verification.py` (31); my R1-F04 record (XPASS) | FIXED |
| 7 | unverifiable outcome | #30 matrix (pass, fail-closed reachable paths); my R1 Part A unverifiable-refused (passes); gate `R21-C07` (xfail) | PARTIAL — structural verification accepts error-shaped observations; `schema_keys` without keys checks nothing |
| 8 | interrupted before required step | #30 matrix (pass, restart, on+off); my A3 (passes) | FIXED |
| 9 | crash/recovery → IN_DOUBT | #30 matrix (pass: effect once, never repeated, never reported completed); my R21-F10 record (XPASS); `F10_CRASH_RECOVERY_VERIFICATION.md`; `_fence_task_on_in_doubt_mutation` | FIXED — IN_DOUBT carried by journal/fence/events, not vocabulary |
| 10 | conflicting terminal outcomes across attempts | #30 matrix (pass: conflicting observations across attempts) | covered — Agent 17's verification lane owns the guarantee |
| 11 | poisoned positive guidance influences planning | gates `R21-C11-legacy-poisoned-episode` + `R21-C11-poisoned-belief` (xfail ×2); my C1/C2 (XPASS — NEW poisoning closed) | OPEN — legacy poisoned knowledge is never re-validated |
| 12 | later genuine success updates evidence without erasing failures | gate `R21-C12-stale-avoid-not-corrected` (xfail) | OPEN — #30 self-reports the round's second acceptance criterion as not met |
| 13 | memory disabled vs enabled | both #30 matrix and my round run on+off; my R21-C3 record (XPASS: fix is memory-independent at engine level) | covered |
| 14 | process restart and recovery | #30 matrix restart coverage; my C1 (XPASS); #25 recovery paths re-verified in #30 | FIXED |
| 15 | multi-cycle: earlier failure → later skip | my R1-F03 record (XPASS); `test_f03_skipped_work.py`; Path A fix | FIXED — R22-1 caveat |

**Summary: 9 FIXED (cases 1/2/4/5/6/8/9/14/15), 2 covered-by-matrix without
a defect to fix (10/13), 1 PARTIAL (7, gate C07), 1 mechanism GAP (3, gate
C03), 2 OPEN (11/12, gates C11/C12) — plus the R22-1 task-level caveat
touching cases 1/2/15.** The false-success chains proper — the round's
primary blocker — are closed on #30's tree and independently confirmed both
by #30's suites and by my fifteen records converting to XPASS/confirmed-fixed.

---

## 6. Retain / discard / defer (the "all other agents" mandate)

**Retain:**

- **#30** as the remediation candidate — validated (§2), pending the
  independent-review criterion of issue #22 (this document contributes
  evidence toward it).
- **#29** — Agent 11's contract input + the governor as UNWIRED code (B7
  dual-authority risk stands until the coordinator wires it deliberately).
- **#28 (this branch)** — the two gates (conversion source per §3) and the
  Round 2.1 contract proposals (§2–§4 of that doc remain valid input; their
  C05/C11/C12 status updates are in this document).
- **My Part A hard invariants** — keep as-is; they survived #30's production
  changes and pin the contract baseline.

**Discard (after #30 lands):**

- **#25** — contained in #30 (head `7c3bce9` is #30's merge parent). Closing
  it as contained avoids the 8-file conflict #30's body warns about.

**Defer (coordinator decisions):**

- **#27** — unique value is `requirements-dev.lock` (+ `.gitignore`); the
  coordinator may extract the lockfile into #30 or land #27 separately. Its
  CI-lane comments remain text-only.
- **#16** — charter docs; no code.
- **Contract vocabulary** (7 outcomes vs 4 values + event/blocker mapping) —
  Agents 2/3/5 + completion owner + coordinator; my Round 2.1 §2 proposal is
  input, unadopted, unnumbered.
- **C03 / C05 / C07 / C11 / C12 / R22-1** — registered defects; C05 is the
  smallest and most urgent (direct violation of a round learning guarantee;
  a scoped deriver-attribution fix).

---

## 7. Integration sequence (Round 2.2, preserving security boundaries)

1. **Coordinator:** merge `origin/main` into #30 and resolve the seven-file
   conflict in favor of #30's fixed-gate versions (main now carries #21's
   pre-fix copies; #30's body predates the merge and says "do not merge #21
   after this branch" — the merge already happened, so the resolution
   direction must be explicit or `UNFIXED_GATES` resurrects).
2. **Agent 14:** perform the §3 conversion on the merged tree (main + #30 +
   converted #28): remove 12 markers, rewrite 3 (F02/F07/F11 shapes given),
   re-run both gates green as ordinary tests; keep the 8 hard invariants.
3. **Coordinator/Agent 6:** settle R22-1 (task-level semantics decision, in
   writing, in the canonical completion contract) and assign C05 (smallest
   scoped fix; boundary-neutral).
4. **Contract agents (2/3/5 + completion owner):** adopt the vocabulary /
   required-optional decision (C03), then the C07 verification-authority and
   C11/C12 re-validation/correction designs. Never weaken authorization,
   verification, or safety policy to make tests pass (Rule 3).
5. **Coordinator:** ADR registry resolves the 064 three-way collision.
6. **Land order:** #30 (+ conversions) → #29 (governor unwired) → #27
   (lockfile, optional) → #16 (charter). #25 closes as contained. #28 lands
   with the converted gates.
7. Strict-xfail discipline throughout (issue #23 pattern): an xfail is a
   defect record, never a product pass; the fixing PR converts it.

---

## 8. Risks and unverified assumptions

1. **Conflict-resolution direction in step 1 is assumed**, not executed — if
   main's #21 copies win any file, the audit gate regresses to pre-fix state.
2. My validation ran on `113b788` in a worktree with the main `.venv`
   (editable install pointing at `/home/user/Arion`); pytest resolved `arion`
   from the worktree (verified) and scripts were `PYTHONPATH`-pinned. All
   evidence is LOCAL; no CI exists anywhere.
3. C05/C07/C11/C12/R22-1 were verified by source inspection + targeted
   probes (deriver lines, engine completion branch, F03 scenario) and by
   #30's own gate registrations — not by a full red-team (Agent 15's lane) or
   full patch audit (Agent 20's lane).
4. #30's open items I did not re-verify: model-reflection success claims
   (their item 5), wall-clock flake thresholds (item 11), the #25
   co-author-trailer provenance question (item 12), `dirfs.publish_replace`
   inode-reuse window (item 3, R4).
5. The shallow-clone "unrelated histories" episode (§0) was local-only; the
   remote history is intact and `--unshallow` restored the local graph.
6. Case 10 (conflicting observations) passing coverage was taken from #30's
   matrix claim + full-suite verification, not independently re-derived;
   Agent 17 owns the guarantee verification.
7. The conversion inventory (§3) assumes #30's head stays at `113b788`; if
   the branch moves, re-run the two gates on the new head before converting.

---

## 9. Self-report — acceptance criteria from my lane

**I can attest (evidence above):**

- The original false-success chains were independently reproduced BEFORE the
  fix (Round 1: 4 chains + F-NEW-1; Round 2.1: 12/12 issue-#18 cases at
  `32c945d`, memory on/off, restart, subsequent planning) and the fix
  candidate closes them (0/12 reproduced on `113b788`; my 15 records convert).
- The production fix (#30) does not weaken authorization or verification in
  the surfaces I checked: F07 binds approvals to a params digest, F08 makes
  the policy boundary authoritative on every redirect hop, F11 fails closed
  at registration, F05/F06 contain metadata/temp paths, F10 fences in-doubt
  mutations — all strengthening; my 8 hard invariants (including approval
  fingerprint durability and URL-boundary authority) still pass on their tree.
- Permanent regression coverage exists for direct and multi-cycle paths —
  but the conversion of my strict records is Agent 14's task; until it
  happens, co-landing #30 + #28 fails the suite (§3 hazard).
- Restart and recovery do not restore false success (C1/C3 XPASS; #30 matrix
  restart cases pass).

**I cannot attest (other lanes):** system-wide correctness beyond the suites
I ran (Rule 4); the red-team (Agent 15); the patch audit (Agent 20); contract
adoption (Agents 2/3/5/6 + coordinator); the C12 acceptance criterion
(open, self-reported by #30); guarantee #2 (C05 — currently violated).

**Milestone status, precisely:** after #30, Arion distinguishes what it
attempted (plan + coverage refusal), what it executed (events, attempts,
`skipped_steps`), what it accomplished (goal status + blockers), what it
verified (episode verification indices — with the C07 caveat that
"structural policy passed" is the current meaning of verified), and is NOT
yet fully justified in what it learns (C05 attribution, C11 re-validation,
C12 correction remain open). The primary engineering blocker — false success
flowing into memory and future planning — is closed at the source on #30's
tree, independently verified here.
