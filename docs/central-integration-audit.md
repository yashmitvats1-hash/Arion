# Arion — central integration and validation audit

**Base** `main` = `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` · **branch** `arena/59278080-arion` (no commits) ·
**method** every remote head was fetched into `refs/remotes/origin/*` and examined without checkout or merge;
code was exercised from `git archive` extracts under `/tmp/arion_wt/`.

**Question answered** which of the 26 remote heads may be integrated, in what order, and what must be
redesigned or blocked first — with each claim backed by a run made in this session.

---

## 0. Verdict at a glance

| ref | what it is | gate mode¹ | full suite² | verdict |
|---|---|---|---|---|
| `main` `8e490ef` | baseline | 20 failed / 1 passed | 2054 passed, 2 skipped, 20 xfailed (gate included, 222 s) | reference |
| **#21** `arena/82c68d7f` `1bbad351` | issue-18 audit harness + 12 strict xfails (7 files, +1,228) | 20 / 1 | 2 failed³, 2062 passed, 2 skipped, 11 xfailed | **retain** the harness and gates — after one fix (§8 B2) |
| **#25** `arena/8f47cc1a` `7c3bce90` | F05 / F06 / F10 (39 files, +7,308 / −50) | 19 / 2 | 2204 passed, 2 skipped, 9 xfailed | **retain** — first code step |
| **#27** `arena/54b03334` `563f7f4d` | #25 + one `.gitignore` line (`pytest-*.xml`) + `requirements-dev.lock` | 19 / 2 | 2203 passed, 1 load flake, 2 skipped, 9 xfailed | take `.gitignore`; **hold** the lock until CI exists |
| **#28** `arena/39a8d010` `89bfecf9` | safe self-improvement design (9 files, +2,512, docs only) | n/a | n/a | **retain as design input**; renumber its ADR-064 |
| **#29** `arena/9ec54f5d` `7c683033` | `arion/resource/` governor (25 files, +6,260) — unwired | 20 / 1 | 2183 passed, 2 skipped | **do not integrate as-is**; extract the budget core later |
| `arena/851b650e` `9589780` (no PR) | #25 + F01–F04, F07–F09, F11, F12 (80 files, +14,682 / −137) | **10 / 11** | 2574 passed, 3 skipped | **retain as the code base for the fixes**, via reviewed PRs; F03 is only half fixed |
| `arena/774aeba4` · `b359d664` · `b976ac2b` | LTM v2 · continuous learning · capability system (docs only) | n/a | n/a | **retain as design input** |
| `project/2026-10-31-charter-roadmap` | charter / roadmap (#16 draft) | n/a | n/a | governance input |
| `arena/01a01a16` · `arena/01a02e85` | 54 / 60 commits, **no merge base with `main`** | n/a | n/a | **ignore** (stale orphans) |

¹ `pytest --runxfail tests/test_false_success_end_to_end.py` — 21 independent tests (FS-1…FS-13), §6.
² `cd <tree> && python -m pytest -o addopts="" -q -ra`, no `PYTHONPATH`, Python 3.11.2, pytest 9.2.0, 2 vCPU.
³ one is the F10 gate failing only because its crash child cannot import `arion` (§8 B2); the other is a load flake.

**Headline.** Eleven of the twelve issue-#22 findings (F01, F02, F04–F12) are fixed and independently reproduced
on `851b650e` — nine through my gate and probes, F05/F06 through the issue-18 harness. **F03 is not**:
that branch stops the *goal* from completing after a memory-driven skip, and the issue-18 harness therefore
reports it "not reproduced", while the *task* is still recorded COMPLETED and the learning layer still records
the skipped work as a completed episode, a high-confidence "all steps succeeded and passed verification"
reflection, `prefer` guidance and an "is achievable" belief that survives a restart. The release gate is too
narrow; my gate keeps F03 red (10 failures on `851b650e`).

---

## 1. Retain

### 1.1 The gates, before any code change

| artifact | why |
|---|---|
| `tests/test_false_success_end_to_end.py` (new, untracked) | 21 tests over FS-1…FS-13 through `arion.bootstrap.build_engine`. Normal run on `main`: `1 passed, 20 xfailed`; gate mode: `20 failed, 1 passed`. Carries onto any branch unchanged (no harness imports). |
| PR #21 `tests/test_issue18_audit_regressions.py` + `scripts/audit_issue18_{repro,controls}.py` | the 12 desired-invariant gates and the hostile-input controls (10 controls, 10 rejected on `851b650e`). **Needs the child-env fix of §8 B2 first.** |
| PR #27's `.gitignore` change (one line, `pytest-*.xml`) | harmless, independent of CI. |

Landing these on `main` changes no behaviour and makes every later step measurable.

### 1.2 PR #25 — F05, F06, F10 (the containment and crash-replay fixes)

Independent evidence:

* issue-18 harness on the #25 tree: `git_dotgit_symlink` — outside content no longer observed, task fails;
  `write_temp_symlink` — outside file unchanged, inside path is no longer a symlink; `crash_append_duplicate` —
  `BASEA` → `BASEA` (was `BASEAA`), one recovery record, goal blocked. The other nine cases still reproduce.
* my probe `crash_append`: 3 violations → clean; gate test `test_crash_in_doubt_window_does_not_duplicate_append` passes.
* suite: 2204 passed, 2 skipped, 9 xfailed; PR #21's 12 strict xfails reduced to 9 in the same change.

It is the only PR whose fixes are confined to the three findings the operating model (#23/#24) authorised
("F05 → F06 → F10 only"), and it is a strict ancestor of both #27 and `851b650e`.

### 1.3 `851b650e` — the fix commits after #25

Twenty-one commits after #25's tip; the code commits are small and single-purpose. Independent confirmation
per finding (probe = `docs/central-integration-audit/scripts/`, gate = this repository's test file):

| # | defect | commit | independent evidence | status |
|---|---|---|---|---|
| F01 | an unsupported intent is completed by a read | `44e271a` | probe2 `f01_deterministic_rename` 2 → 0 violations; gate `test_unsupported_goal_is_not_completed_by_a_read` passes; controls: all 6 read-shaped goals behave exactly as on `main`, 3 of the 4 effect-shaped goals change from *completed by a read* to *refused at planning* (the fourth, "create a file called new.txt", already failed on `main` as a read of a nonexistent file) | **fixed** (goal stays ACTIVE with a failed task — §2.4) |
| F02 | a model plan that cannot implement the goal is accepted | `5e8203d` | probe2 `f02_model_rename` 2 → 0 (3 router calls, typed refusal "a plan that only reads cannot implement the goal"); gate passes | **fixed at effect-family level**; resource level still open (§2.3) |
| F03 | a memory-skipped step completes task and goal and poisons knowledge | `4773ab3` | harness `memory_skip` not reproduced (goal `blocked`); probe `skip_chain` 10 → 8 violations; gate: 8 tests still fail | **half fixed** (§2.1) |
| F04 | an HTTP error status verifies as success | `c8af969` | probe `http_500` 5 → 0; gate passes | **fixed** |
| F05 | Git metadata read through a symlink | #25 `3122728` … `7c3bce9` | harness: outside content observed → not observed | **fixed** (harness evidence; not in my gate) |
| F06 | write through a temp symlink escapes the sandbox | #25 `c1d2365` … `7240408` | harness: outside file unchanged | **fixed** (harness evidence) |
| F07 | the approval fingerprint ignores the payload | `eb00517` | probe `payload_swap` 2 → 0; gate passes | **fixed** (digest design: §5.4) |
| F08 | a redirect hop escapes the policy | `e598888` | probe2 `f08_redirect_hop` 3 → 0 (the off-policy URL is never requested); gate passes | **fixed** |
| F09 | the provider transport reads unbounded | `cc32f4c` | gate `test_provider_response_is_read_within_the_configured_bound` passes (`read(65)` for a 64-byte bound; an 8 MB body is never materialized) | **fixed** |
| F10 | a crash replays a non-retry-safe append | #25 `0bcad88` … + `795894b` | probe `crash_append` 3 → 0; harness `BASEAA` → `BASEA`; gate passes | **fixed** |
| F11 | an unknown risk / side-effect value fails open | `81ffe06` | probe2 `f11_taxonomy` 4 → 0 (`ActionDeclarationError` at registration; on `main` the same action runs with no approval decision and no mutation lock); gate passes | **fixed** |
| F12 | a non-finite observation is persisted | `52c14a2` | probe `non_finite` 2 → 0; gate passes | **fixed** |

Also retain from that branch: the residual-risk Task 2 commits (`841ee70`, `bda4de4`; R1 descriptor-relative
read/list, R2 hard-link `.git` aliases, R3 case-folded `.git` filter) and the concurrency evidence test
(`8e4fb5e`, which replaces a 0.45 s stopwatch with evidence).

### 1.4 Design inputs (no code)

* **PR #28** `docs/self-improvement/` — two planes, tiers T0–T2, validator V1–V12, gates G0–G6 + GX, trust ladder L0–L4, 20 experiments, risks SIR-01…SIR-15. Its baseline audit conclusion — learning is the only runtime self-modification path and is already schema-validated, bounded and non-authoritative — matches what I measured, with one correction: that path currently *records unachieved work as success* (§2.1).
* **`arena/774aeba4`** (LTM v2): typed `mem_claims`, `mem_contradictions`, `mem_corrections`, hash-chained `mem_events`, FTS5 — the natural schema for §2.1.
* **`arena/b359d664`** (continuous learning): nine-stage loop, `LessonCard`, isolation guards I1–I8, and a release gate that authorization outcomes be byte-identical with and without any learning artefact — the right acceptance test for §2.1.
* **`arena/b976ac2b`** (capability system): D1–D10 (skills are compositions, never code; immutable registry; taint rules; version-scoped grants), 13-class failure taxonomy.
* **`docs/oversight/`** (this session): autonomy A0–A4, policy, brief/approval v2, audit v2 (42 new event kinds, no collisions with the 108 existing), control plane, attention, fatigue, scenarios S-01…S-25, metrics, architecture. Validated: 9 schemas, 19 examples, 190 links, 0 problems.

---

## 2. Redesign (patching is not enough)

### 2.1 The false-success knowledge layer — the remaining half of F03

Measured on `851b650e`, goal "read notes.txt" (file absent), second cycle:

```
goal status        blocked            (was completed on main)
task status        completed          ← unchanged
step status        skipped            (0 capability executions)
episode outcome    completed          ← unchanged
reflection.why     "All planned steps succeeded and passed verification."   confidence high
guidance           prefer  filesystem.read/read on 'notes.txt'  ("prior success")
beliefs            "filesystem.read/read on 'notes.txt' is achievable"                0.675
                   "filesystem.read/read on 'notes.txt' is not permitted by current policy"  0.595
after restart      both beliefs still active; a new goal for the same text is blocked
```

The same pattern holds for a policy denial and a human denial (probe `denied_chain`, `approval_denied_chain`:
7 → 6 violations). The ten gate failures on `851b650e` are exactly this layer plus two coverage gaps:

| gate test | first failing assertion on `851b650e` |
|---|---|
| `test_skipped_required_work_does_not_complete_task_or_goal` | task completed although its work was not done |
| `test_skipped_required_work_is_not_recorded_as_completed_knowledge` | belief records unachieved work as achievable |
| `test_false_success_knowledge_does_not_survive_restart` | the same belief after a restart |
| `test_episode_verification_names_steps_that_were_not_established` | the episode's verification block does not name the skipped step |
| `test_beliefs_about_one_resource_do_not_contradict` | "achievable" and "not permitted by current policy" both active |
| `test_policy_denial_…` / `test_human_denial_…` | task COMPLETED after a denial |
| `test_retargeted_step_does_not_complete_the_goal` | goal target was never read |
| `test_unverified_read_is_not_recorded_as_verified_success` | an outcome nothing established was recorded as verified success |
| `test_plan_for_another_resource_does_not_complete_the_goal` | the goal's own resource was never read |

What has to change together (this is why it is a redesign, not a patch):

1. **One outcome derivation.** `episode_outcome_for` must derive the outcome from step statuses *and* verification evidence — `completed` only when every required step succeeded and was verified; distinct outcomes for skipped, denied, unverifiable and partial work. Today it maps any COMPLETED task to `completed`, and SKIPPED is terminal, satisfies dependencies and is never re-run.
2. **The episode's verification block must name every step whose outcome was not established** (skipped or unverifiable). `verification.unverifiable` is stored and then ignored.
3. **Reflection text must be generated from that record**, never from the task status.
4. **Guidance**: `prefer` only from verified success; a skipped step yields no `prefer`; a denial yields `avoid` with the true reason (policy vs human vs execution failure) — today a skip after an execution failure is recorded as "prior success".
5. **Beliefs**: "is achievable" only from verified success; "not permitted by current policy" only from an authorization denial; a contradiction must supersede, not coexist (`_derive_beliefs` dedupes by `(category, statement)` and keeps both).
6. **Task status**: a task with a skipped required step must not be COMPLETED (FS-1).
7. **Retrieval**: `list_beliefs` and `search_episodes` are `ORDER BY created_at DESC LIMIT ?` windows. Measured on `main` with 250 read goals: 500 beliefs, the belief about the first file exists but is outside the 100-row window, and retrieval for that file returns only the 5 newest episodes. Any claim that Arion "learns" beyond the last 100 beliefs / 5 episodes is unsupported; relevance ranking with a memory-off control is required.

Acceptance: gate mode fully green **and** Agent 3's release gate — authorization outcomes byte-identical with and without any learning artefact.

### 2.2 Verification defaults

A step with no verification policy falls back to `non_empty` (shape-only), and a capability's `default_verification`
is not required. Probe `shape_only_read` (a read-only capability that touches nothing and returns `{"ok": true}`)
records 5 violations on **every** tree including `851b650e`: goal completed, step succeeded, episode `completed`,
`prefer` guidance. An absent policy must mean *unverified*, and a task must not be COMPLETED on unverified
required work unless the plan explicitly declares a shape policy.

### 2.3 Goal coverage at resource level

F02's `check_goal_coverage` is effect-family-level: a plan that reads `other.txt` is accepted for "read
notes.txt" (probe2 `f02_wrong_resource`: 1 violation on all trees), and memory-driven re-targeting still
completes a goal against a resource it never asked for (`substitution_completes`: 4 violations on all trees,
`test_retargeted_step_does_not_complete_the_goal`). Coverage must compare the resource the goal names with the
resource each step acts on, or an explicit postcondition must be verified.

### 2.4 The state of a refused goal

On `851b650e` a planning refusal leaves the goal **ACTIVE** with a failed task, no episode, no reflection and no
belief (measured; events `task.planning`, `task.failed`, `error`). The refusal is correct, the state is not
explicit: an operator and the scheduler see "active". Define a terminal `blocked` / `refused` state with a reason
so that a goal nobody can plan does not look like work in progress.

### 2.5 Approval expiry is never swept

`expire_stale_approvals` (engine.py:1629) has **no production caller** — only tests. Expiry is enforced lazily
when a decision is attempted (`resolve_approval_request` raises "approval expired before decision"), so there is
no authorization hole, but `approval.expired` is never emitted in production and a stale pending request stays
PENDING in storage. The oversight design assumes expiry is audited; add a scheduler/CLI hook.

---

## 3. Do not integrate (as it stands)

1. **PR #29 `arion/resource/` as a whole.** Eleven modules, ~2,900 lines, imported only by its own 8 test files (130 tests, 0.70 s). No persistence, no events, no engine or CLI wiring; ADR-064 D11 defers integration. It overlaps the existing scheduler (§4). Its benchmarks are partly **simulated** (model latency / tokens / USD; failed transport attempts uncharged) and partly real (governor overhead ~100 µs per admission, cache throughput, a 2,180-test engine run) — keep the labels. Keep the package and its tests on the branch; integrate the budget core later behind an agreed interface (§7 step 5); defer `scheduling.py`.
2. **PR #27 `requirements-dev.lock`** — hash-locked dev dependencies for a `.github/workflows/ci.yml` lane that exists on no branch (`git ls-tree .github` empty on `main`, #25, #27, #28, #29 and `851b650e`; `gh run list` empty). The workflow was posted as a PR comment by `yashmitvats79-del` and could not be pushed because the App token lacks the `workflows` scope. A lock file for a nonexistent workflow is dead weight; add the workflow first (owner action), then the lock.
3. **`851b650e` as a branch.** No PR, no independent review (its own audit lists this as open), a merge commit (`830cdb1`) as its base, and four root-level documents (`ARION_CURRENT_STATE_AUDIT.md`, `CONTINUOUS_LEARNING_DESIGN.md`, `F10_CRASH_RECOVERY_VERIFICATION.md`, `RESIDUAL_RISK_DISPOSITION.md`). Take the code commits as reviewed PRs; move the documents under `docs/`.
4. **Three different `ADR-064-*.md`** — in-doubt mutation fencing (#25), safe self-improvement (#28), resource governor (#29). Renumber before any of them lands.
5. **PR #28 and the three PR-less design packages** — no code to merge; they assume a trustworthy learning layer, which §2.1 shows does not exist yet. Consolidate into ADRs after the redesign.
6. **`arena/01a01a16` and `arena/01a02e85`** — no merge base with `main`, ~100 files apart, tips from 2026-08-23/25. Archive; never merge.
7. **PR #21's gate file unchanged** — it fails in a non-installed checkout (§8 B2).

---

## 4. Overlaps

| concept | already on `main` | proposed elsewhere | resolution |
|---|---|---|---|
| scheduling / value | `orchestration/scheduler.py` (`WorkItem`, `StepScheduler`), `state/scheduler_work.py` (weights, global max, `claim_next` / `release_and_claim_next`), `state/store.py` (reservations, ceilings, feasibility + simulation), event kinds `capacity.denied`, `goal_weight.*`, `reservation.*`, `goal_ceiling_changed`, `ceiling.denied` | PR #29 `resource/scheduling.py` (priority = aged value × weight ÷ (1+cost)^α) and `budget.py` scopes; Agent 3 scheduler (lease, budget, DWRR, ceilings, circuit breaker) | one scheduler. PR #29 adds the **spend** dimensions (tokens, calls, USD, CPU, storage, network) only; "value × weight" is not new |
| memory | `memory/store.py` (episodes, reflections), `cognition/store.py` (beliefs), both recency windows | Agent 4 LTM v2 (`mem_claims`, `mem_contradictions`, `mem_corrections`, hash chain, FTS5) | LTM v2 is the candidate schema for §2.1; its contradiction/correction tables answer FS-8 |
| learning | guidance → strategy → beliefs pipeline (`prefer` / `avoid`, "is achievable") | Agent 3 nine-stage loop + `LessonCard`; PR #28 channel audit | the existing pipeline is the thing to redesign; Agent 3's release gate is the acceptance test |
| autonomy / approval | charter ladder 0 Explain … 4 Scheduled assistance (#16) | PR #28 tiers T0–T2 + trust ladder L0–L4; `docs/oversight/` A0–A4; Agent 10 version-scoped grants | four vocabularies for one concept — pick one ladder and map the rest onto it |
| capability declaration | `ActionSpec`, ADR-061 resource roles, ADR-062 registration refusal | `851b650e` F11 closed `RISK_LEVELS` / `SIDE_EFFECTS`; PR #25 `capabilities/dirfs.py`; Agent 10 immutable content-addressed registry + taint rules | F11 is the contract; Agent 10 conforms to it |
| event kinds | 108 on `main`, 109 on `851b650e` (`goal.work_skipped`) | 42 new kinds in `docs/oversight/05` (checked: no collisions) | one registry, namespaced, additive, enforced by a test |
| ADRs | ADR-001…ADR-063 (no 057; 058–060 lack the prefix) | three ADR-064s; `docs/oversight/` would add more | renumber, then allocate |
| document layout | everything under `docs/` | four root-level reports on `851b650e` | `docs/` only |

---

## 5. Interfaces to standardize

1. **Outcome vocabulary** — task status, goal status, episode outcome and verification evidence must come from one derivation function with one test. Today `episode_outcome_for` reads the task status alone.
2. **Verification policy contract** — which policies establish an outcome and which only its shape; what an absent policy means; how `unverifiable` is honoured. `non_empty` and `schema_keys` are shape-only by construction.
3. **Capability declaration contract** — closed risk and side-effect vocabularies (F11), `default_verification` semantics, resource roles (ADR-061), and the policy boundary protocol `allows(resource)` used both for the initial decision and for every hop (F08).
4. **Approval binding** — one canonical encoding and one digest. `851b650e` F07 adds a sha256 of the canonical payload to the existing fingerprint; `docs/oversight/04` specifies a v2 fingerprint (CPE-1) with `payload_digest`, `fingerprint_digest`, `brief_digest` and an echo requirement. Pick one, define the migration, and test that every bound parameter changes the digest.
5. **Event-kind registry** — namespaced (`goal.*`, `step.*`, `capability.*`, `approval.*`, `mutation.*`, `resource.*`, `oversight.*`), additive only, with a test that fails on an unknown kind; define `goal.work_skipped` semantics (durable blocker cleared on a new plan version or an operator action).
6. **Scheduler / resource interface** — `ResourceGovernor.admit()` must keep its stated invariant ("governor coordinates and budgets spend; it never authorizes work") across the boundary to `state/store.py` reservations and ceilings; define how a budget scope maps to an existing reservation and which event kinds each decision emits.
7. **Retrieval contract** — relevance-ranked, bounded, with a memory-off control and a measured recall figure (Agent 4's B1–B10).
8. **Gate convention** — strict xfail carrying the issue id; a fix removes the marker in the same change; every child process gets `PYTHONPATH` (or inserts the repo root itself); no test may depend on an installed package; probes run with `PYTHONPATH=<tree>`.

---

## 6. Independent tests

### 6.1 The permanent gate — `tests/test_false_success_end_to_end.py`

21 tests, FS-1…FS-13, all through `arion.bootstrap.build_engine` with an offline model config, real SQLite,
memory and cognition on, and a fresh engine on the same database where durability matters. Test-only objects:
three capabilities, one planner, one model router, one policy boundary, one provider response. No audit-harness
imports, so it runs unchanged on any branch. Two portable details: the crash child gets the repo root on
`PYTHONPATH` (`_child_env`), and every store assertion runs inside the engine context.

| tree | normal run | gate mode (`--runxfail`) |
|---|---|---|
| `main` | 1 passed, 20 xfailed | 20 failed, 1 passed |
| PR #21 | — | 20 failed, 1 passed |
| PR #25 / #27 | — | 19 failed, 2 passed (crash test) |
| PR #29 | — | 20 failed, 1 passed (identical to `main`: nothing is wired) |
| `851b650e` | 9 XPASS (strict) + 1 passed + 11 xfailed | **10 failed, 11 passed** |

The nine strict XPASS on `851b650e` are the fixes of §1.3; the ten failures are §2.1–§2.3. Running gate mode on
the fix branch also exposed a defect in my own F01 test (an assertion after the engine context had closed) —
fixed before these numbers were taken.

### 6.2 Probes (`docs/central-integration-audit/scripts/`, results in `results/`)

`indep_probe.py` — 11 cases; V = invariant violated:

| case | `main` | #25 | #27 | #29 | `851b650e` |
|---|---|---|---|---|---|
| `skip_chain` | 10 V | 10 | 10 | 10 | **8** |
| `denied_chain` | 7 V | 7 | 7 | 7 | **6** |
| `approval_denied_chain` | 7 V | 7 | 7 | 7 | **6** |
| `prefer_redirect` | 4 V | 4 | 4 | 4 | **3** |
| `substitution_completes` | 4 V | 4 | 4 | 4 | 4 |
| `http_500` | 5 V | 5 | 5 | 5 | **clean** |
| `rename` (F01) | 5 V | 5 | 5 | 5 | **clean** |
| `payload_swap` | 2 V | 2 | 2 | 2 | **clean** |
| `crash_append` | 3 V | **clean** | **clean** | 3 | **clean** |
| `non_finite` | 2 V | 2 | 2 | 2 | **clean** |
| `shape_only_read` | 5 V | 5 | 5 | 5 | 5 |

`indep_probe2.py` — F01 controls, F02, F08, F11:

| case | `main` / #25 | `851b650e` |
|---|---|---|
| `f01_deterministic_rename` | 2 V | clean |
| `f01_controls` | 2 V | 1 V — the same two read-shaped goals as on `main` ("list the files", "summarize source.txt") are not completed by the planner on either tree; 3 of the 4 effect-shaped goals change from *completed by a read* to *refused at planning* |
| `f02_model_rename` | 2 V | clean (3 router calls, typed refusal) |
| `f02_wrong_resource` | 1 V | 1 V |
| `f08_redirect_hop` | 3 V | clean (off-policy URL never requested) |
| `f11_taxonomy` | 4 V | clean (`ActionDeclarationError`) |

### 6.3 Issue-18 harness (PR #21) — 12 cases

| tree | reproduced |
|---|---|
| `main` | 12 / 12 |
| #25 | 9 / 12 (only F05, F06, F10 not reproduced) |
| `851b650e` | 0 / 12; `audit_issue18_controls.py`: 10 controls, 10 rejected, exit 0 |

The harness's F03 case asserts only "goal completed while the file does not exist". `851b650e` passes it with
`goal_status = blocked` while `task_statuses = [failed, completed]` and the last step is `skipped` — which is
why §2.1 exists.

### 6.4 Retention probe

250 read goals on `main`: 500 beliefs (250 semantic, 250 procedural); the 100-row `list_beliefs` window holds
50 + 50, so the belief about the first file is outside it; retrieval for that file returns only the 5 newest
episodes. Confirms the recall collapse Agent 3 measured at N ≥ 5,000.

### 6.5 Not covered

F05/F06 in my gate (they need the Git-metadata and symlink fixtures the issue-18 harness already provides);
Windows (the crash test is POSIX-only); concurrency under load — two tests fail only in a full-suite run on this
2-vCPU box and pass 3/3 in isolation (`test_concurrency_model.py::test_crash_mid_flight_restart_resumes_without_duplicate`
on #27/#25/`main`; `test_reservation_cross_process.py::test_parallel_hot_goal_cannot_consume_reserved_capacity`
on #21/`main`).

Re-run: `cd <tree> && PYTHONPATH=<tree> python docs/central-integration-audit/scripts/indep_probe.py`
(and `indep_probe2.py`); `PYTHONPATH=<tree> python <pr21-or-851b650e>/scripts/audit_issue18_repro.py`.
Without `PYTHONPATH` every probe and harness fails with `ModuleNotFoundError: No module named 'arion'`.

---

## 7. Integration sequence

Each step is one reviewed PR with its own evidence; nothing is merged by this session.

| step | content | acceptance |
|---|---|---|
| **0** | Land the gates on `main`: `tests/test_false_success_end_to_end.py`; PR #21's harness, controls and 12 strict xfails **with the child-env fix**; PR #27's one-line `.gitignore` addition | suite green (`20 xfailed`); gate mode `20 failed / 1 passed` recorded as the baseline |
| **1** | PR #25 — F05, F06, F10 | suite 2204 green; harness 9/12; gate mode `19 / 2`; remove the three fixed xfail markers in the same change |
| **2a** | `841ee70`, `bda4de4` — residual risks R1–R3 | suite green; gate unchanged |
| **2b** | `795894b` (F10 fence), `44e271a` (F01), `5e8203d` (F02), `ac742fd` (tokenizer escape) | gate mode `17 / 4`; probe2 F01/F02 clean; F01 controls unchanged |
| **2c** | `c8af969` (F04), `eb00517` (F07), `e598888` (F08), `cc32f4c` (F09), `81ffe06` (F11), `52c14a2` (F12) | gate mode `10 / 11` — the `851b650e` result; probes clean on all six |
| **2d** | `4773ab3` + `8fa9ca2` — F03 **goal-status half only** | keep F03 and issue #18 open; the ten gate failures stay red (their reasons move from "goal completed" to "task completed / knowledge recorded as success") |
| **3** | Redesign §2.1–§2.3 (knowledge layer, verification defaults, resource-level coverage), then §2.4–§2.5 | **gate mode fully green**; Agent 3's release gate; retention probe shows the first goal's belief retrievable; only then close F03 / #18 |
| **4** | CI: the owner adds `.github/workflows/ci.yml` (posted in PR #27; `checkout` v7.0.1, `setup-python` v7.1.0, `upload-artifact` v7.0.2 pinned by SHA, `permissions: contents: read`, `persist-credentials: false`), then `requirements-dev.lock`; gate mode becomes a required check | a clean-environment run reproduces the counts in §0 |
| **5** | Resource governor: extract `budget` / `estimator` / `pricing` / `degradation` / `limits` behind the scheduler interface of §5.6; add persistence and events; defer `scheduling.py` | 130 tests stay green; engine run unchanged without the governor; simulated figures labelled |
| **6** | Design consolidation: renumber the ADR-064s, one autonomy ladder, LTM v2 schema decision, capability-system phases, `docs/oversight/` control plane | ADRs accepted; no code |

---

## 8. Safety blockers

| # | blocker | evidence | what unblocks it |
|---|---|---|---|
| **B1** | F03 is not fixed where it matters: the learning layer records skipped and denied work as verified success, and the issue-18 gate does not see it | §2.1; gate `10 failed` on `851b650e`; probe `skip_chain` 8 V | step 3; gate mode green; do not close F03 / #18 on a `blocked` goal status |
| **B2** | PR #21's gate fails in a non-installed checkout | `tests/test_issue18_audit_regressions.py` on its own tree: `10 passed, 12 xfailed` with `PYTHONPATH`, `1 failed, 10 passed, 11 xfailed` without — the F10 crash child cannot import `arion` | set `PYTHONPATH` (or insert the repo root) for the child, as `tests/test_false_success_end_to_end.py` does |
| **B3** | No CI exists on any branch; the lock file references a workflow that does not exist; the App token lacks the `workflows` scope | `git ls-tree -r .github` empty on six refs; `gh run list` empty; `gh pr checks` reports none on #16/#21/#25/#27/#28/#29 | the owner pushes the workflow (step 4); until then "clean-environment" claims are not repeatable |
| **B4** | `851b650e` has no PR and no independent review; its residual risk R4 (cleanup tomb-name race, inode reuse) is accepted by the branch, not by the owner; three ADR-064s conflict | branch documents; `git diff --name-only` | reviewed PRs per step 2; owner sign-off on R4; renumbering |
| **B5** | "Completed" does not mean "verified": an absent policy falls back to `non_empty` and `verification.unverifiable` is ignored | probe `shape_only_read` 5 V on every tree | §2.2 |
| **B6** | Approval expiry is never swept in production; `approval.expired` is never emitted | `expire_stale_approvals` has no caller outside tests | §2.5 |
| **B7** | Retention collapse: beliefs and episodes are recency windows | retention probe (§6.4) | §2.1 item 7 |
| **B8** | PR #29 must not be merged as "resource governance" while it is unwired, overlaps the scheduler and reports simulated model costs | §3.1; gate on #29 identical to `main` | step 5 |
| **B9** | Two full-suite tests are load-sensitive on 2 vCPU | §6.5 | a single-process CI lane or an explicit marker; never treat them as branch defects without an isolated rerun |
| **B10** | Stale orphan branches and root-level documents | §3.6, §3.3 | archive / move |

**Provenance note.** No commit in any fetched ref carries a Claude or Anthropic author or co-author trailer; the
only authors are `yashmitvats1-hash` and `Arena Agent <agent@arena.ai>` (tips of #27 and #29). The
"Claude-trailer provenance question" that `851b650e` lists as open is not supported by anything in the fetched
refs.

---

## Appendix — artifacts

| path | content |
|---|---|
| `tests/test_false_success_end_to_end.py` | the gate (21 tests, FS-1…FS-13) |
| `docs/central-integration-audit/scripts/indep_probe.py` | 11-case probe |
| `docs/central-integration-audit/scripts/indep_probe2.py` | F01 controls, F02, F08, F11 |
| `docs/central-integration-audit/scripts/retention_probe.py` | belief / episode retention at N goals |
| `docs/central-integration-audit/results/*.json` | raw probe and harness output for `main`, #25, #27, #29, `851b650e` (the probes print JSON Lines; each file here is the same records as one JSON array, because the repository's `.gitignore` excludes `*.jsonl`) |
| `docs/oversight/` | control-plane design package (9 schemas, 19 examples) |

Corrections made to the design package while auditing: the substituted-payload content digest in
`04-action-brief-and-approval-binding.md` §7 and `09-oversight-scenarios.md` S-05 is `sha256:fa0f8731…`
(19 bytes, `param_digest("content", "SUBSTITUTED-PAYLOAD")`); the `58c3f2d8…` printed there is the *payload*
digest, which the neighbouring line already shows. Re-validated after the edit: 9 schemas and 19 examples valid,
190 links, 0 problems.
