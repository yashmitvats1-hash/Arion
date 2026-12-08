# Round 2.2 — independent reproduction of the false-success chains

Agent 19 · 2026-12-04 (UTC) · branch `arena/10181e62-arion` · baseline `main@77dad38`
Directive: "ARION — ROUND 2.2: FIX, REPRODUCE, AND CLOSE THE FALSE-SUCCESS LOOP"

This document records what Agent 19 reproduced **before any fix exists on this
branch**, using the real engine, the real SQLite stores, the deterministic
planner and the real memory/cognition loop. No LLM and no network are involved.
It is the "independently reproduced before the fix" evidence for the round and
the acceptance oracle for whoever lands the fix.

**No production code is changed on this branch.** Agent 6 owns the production
fix; Agent 14 owns the conversion of these gates into ordinary passing tests
once a fix exists. See `round-2.2-canonical-contract-map.md` for the mapping of
the branch prototypes to the two canonical contracts.

---

## 0. Environment and commands

| Item | Value |
|---|---|
| Baseline | `main@77dad38` (PR #21 merged 2026-12-04 04:53:37 UTC; docs, scripts and tests only) |
| Production code | identical to `8e490ef` (`git diff 8e490ef..77dad38 -- arion` is empty) |
| This branch | `arena/10181e62-arion`, fast-forwarded from `8e490ef` to `77dad38` before any Round 2.2 commit |
| Python / pytest | 3.11.2 / 9.2.0, Linux 6.1.158, 2 CPUs |
| Oracle | `tests/test_false_success_invariant.py` (1,354 lines, 35 tests) |

```bash
# the oracle on the baseline
.venv/bin/python -m pytest tests/test_false_success_invariant.py -q -p no:cacheprovider -o addopts= -rxX
# -> 12 passed, 23 xfailed (strict)

# why each strict xfail fails (every one fails on its intended assertion)
.venv/bin/python -m pytest tests/test_false_success_invariant.py -q -p no:cacheprovider -o addopts= --runxfail

# the raw scenarios, without pytest
python3 docs/integration-review/evidence/round-2.2-probe-chains.py
python3 docs/integration-review/evidence/round-2.2-probe-crash.py
```

Raw output: `evidence/round-2.2-baseline-run.txt`,
`evidence/round-2.2-probe-chains.txt`, `evidence/round-2.2-probe-crash.txt`.

---

## 1. What was added to the oracle

The Round 1 file had 20 tests (9 passing controls, 11 strict xfails) covering
the all-skipped and partial-skip chains. Round 2.2 adds 15 tests so that every
one of the directive's fifteen required regression cases has a named test. The
case → test table is at the top of the Round 2.2 section in the test file.

* 12 new strict xfails — cases 3, 5, 6, 7, 9, 10, 11, 12, 13, 14, 15 and the
  permission-belief guarantee.
* 3 new passing controls — case 8 (interruption before a required step),
  case 13 with memory disabled (a verified success still completes), and a
  genuine denial *does* produce a permission belief.

Two of the new tests need a decision that is not Agent 19's to make, and say so
in their docstrings: case 3 names the canonical field `required`, and case 7
encodes the stricter reading of ADR-060 D9 (a shape-only default is not
verification), the same reading as the existing GAP-4 gate.

---

## 2. The fifteen cases on `main@77dad38`

"REPRODUCED" means the defect is present on the baseline and the named test
fails on its intended assertion. "HOLDS" means the baseline already behaves
correctly and the test passes.

| # | Required case | Verdict | What the baseline does (observed) |
|---|---|---|---|
| 1 | all required steps skipped | **REPRODUCED** | Task `completed`; episode `completed`; `prefer` guidance for `README.md`, which was never read; belief "filesystem.read/read on 'README.md' is achievable" (0.675) and lesson "Goal 'read README.md' is achievable with the current capability set." (0.9); survives a restart; goal `completed` at progress 1.0 with a `succeeded` strategy row. |
| 2 | some required steps skipped | **REPRODUCED** | Goal `completed` at 1.0. When no succeeded step declares a resource, `prefer` falls back to the first *declared* resource — the skipped step's. Control: when a succeeded step does declare one, `prefer` names only executed resources. |
| 3 | optional skip, required verified | **NOT EXPRESSIBLE** | `PlanStep` has no required/optional marker: `PlanStep(..., required=False)` raises `TypeError`. Every skip is therefore a required skip. |
| 4 | authorization denial, then replanning | **REPRODUCED** | Cycle 1 is denied (`permission.denied`, task `failed`, episode `denied`). Cycle 2 retrieves the `avoid`, finds no alternative and skips the only step — and is then recorded exactly like case 1. |
| 5 | capability failure, then replanning | **REPRODUCED** | Cycle 1 fails (`not a file: 'missing.txt'`). Cycle 2 skips with reason "prior failure (execution)"; task `completed`; episode `completed`; `prefer` + "achievable" (0.675) + lesson (0.9). |
| 6 | HTTP 500 with a valid body | **REPRODUCED** | `http.get` returns `{"status": 500, "body": "{\"error\": \"upstream unavailable\"}"}`; `schema_keys ["status","body"]` passes; step `succeeded`; task `completed`; `prefer` for the URL and "http.get/get on '…' is achievable" (0.675). |
| 7 | unverifiable outcome | **REPRODUCED** | A read-only step with no policy of its own is verified by the shape-only `non_empty` default, is `succeeded`, completes the task, mints `prefer`, and is **not** recorded in the episode's `unverifiable` list. A custom mutating capability with no registry default executes under the same shape-only default. |
| 8 | interrupted before a required step | **HOLDS** | An interruption (`KeyboardInterrupt` from the capability) during step 0 leaves the durable task `created`, both steps `pending` with `attempts == 0` and no error, and no episode. Resuming executes both steps for real and only then completes. |
| 9 | crash / recovery → IN_DOUBT | **REPRODUCED** | A child process applies a non-idempotent append and calls `os._exit(7)` before returning. Nothing records the in-doubt attempt. After the dead worker's scheduler lease expires, the resume **replays** the append (the file has two lines), the step is `succeeded`, the task `completed`, the episode `completed`, and `prefer` + "achievable" (0.675, 0.9) are minted. |
| 10 | conflicting outcomes across attempts | **REPRODUCED** | Success, then the file is removed and the same goal fails: `avoid` and `prefer` are both active for `notes.txt`; "… is achievable" (0.675) and "… is not permitted by current policy" (0.595) coexist. Both episodes are retained. |
| 11 | poisoned positive guidance | **REPRODUCED** | A legacy episode in the exact pre-fix shape (`completed`, one skipped step, `verification={}`) yields `prefer` guidance for `README.md` in the planning context. |
| 12 | later genuine success | **REPRODUCED (partly)** | The verified success is recorded and the earlier failure episode is retained — history is not erased. But the failure's `avoid` stays active, so the next *planned* run skips the now-readable file and is recorded as `completed` with positive knowledge. |
| 13 | memory disabled vs enabled | **REPRODUCED** | The all-skipped task is `completed` with memory enabled **and** with memory disabled. With memory disabled there is no memory store, no cognitive state and no goal manager at all, so the goal layer cannot even be evaluated. Control: a verified success completes with memory disabled. |
| 14 | process restart and recovery | **REPRODUCED** | Poisoned knowledge survives a restart and reaches the next planning context. `learn_from_terminal_tasks()` (ADR-013 catch-up) turns a terminal all-skipped row that has no episode — the state a crash between the terminal save and the episode write leaves — into a `completed` episode, `prefer` guidance and "achievable" beliefs. |
| 15 | multi-cycle failure → later skip | **REPRODUCED** | Through `run_goal`: the failure is replanned into a skip, the all-skipped task completes, and the goal reaches `completed` with a `succeeded` strategy row. |

Learning guarantee (not one of the fifteen, but required by the directive):

| Guarantee | Verdict | Observed |
|---|---|---|
| permission beliefs only from authorization evidence | **REPRODUCED** | A plain `FileNotFoundError` with no `permission.denied` event produces the belief "filesystem.read/read on 'missing.txt' is not permitted by current policy" (0.595). Control: a genuine denial does produce it. |

---

## 3. The same oracle on the candidate fixes

The file was copied unchanged into scratch trees of four branches
(`git archive <sha> | tar -x`; the copy was never committed to those branches)
and run there. `XPASS(strict)` means the branch already satisfies that gate —
the conversion signal Agent 14 needs. Full per-test matrix:
`evidence/round-2.2-invariant-matrix.json`.

| Tree | pass | xfail | XPASS(strict) |
|---|---|---|---|
| `main@77dad38` | 12 | 23 | 0 |
| PR #30 `851b650e@113b788` | 12 | 12 | **11** |
| PR #29 `9ec54f5d@865a55c` | 12 | 19 | **4** |
| `37d122c8@79d2a67` | 12 | 19 | **4** |
| PR #27 `54b03334@563f7f4` | 12 | 22 | **1** |

**PR #30 closes** case 6 (HTTP status), case 9 (in-doubt crash), case 14
(catch-up learning), case 15 (goal loop), the five GAP-2 knowledge gates
(episode label, `prefer`, "achievable", restart, partial `prefer`) and both
GAP-3 goal gates.

**PR #30 leaves open** the task-level verdict (GAP-1, case 5, case 13 — an
all-skipped or failure-then-skip task is still `TaskStatus.COMPLETED`), case 3
(no optional marker), case 7 and GAP-4/GAP-5 (structural verification still
counts as verification; a mutating capability with no default still executes),
case 10 and case 12 (contradiction and stale `avoid`), case 11 (legacy poisoned
episode) and the permission-belief guarantee. Its own
`ROUND21_UNFIXED_GATES` registers C03, C05, C07, C11 and C12; the task-level
verdict and GAP-5 are **not** registered there.

**PR #29 and `37d122c8` close the same four** knowledge gates (the three
all-skipped knowledge gates plus case 11, the legacy episode) and nothing else.
**PR #27 closes case 9** alone — the F10 in-doubt fencing stack, which PR #30
also contains.

No tree in this table closes the task-level verdict, the required/optional
distinction, the contradiction cases, the unverifiable cases or the
permission-belief wording. (`37d122c8` did so at 05:25 UTC: §6.)

---

## 4. Two harness findings that can produce a false "fixed" signal

Both were found while reproducing case 9, and both are about tests, not about
the engine.

### 4.1 The F10 gate merged into `main` is environment-sensitive

`tests/test_issue18_audit_regressions.py` came into `main` with PR #21. Its
`test_issue18_desired_invariant[F10-crash-append]` is a strict xfail. On
`main@77dad38`:

| How it is run | Result |
|---|---|
| bare venv (pytest only, `arion` not installed) | **1 failed** (XPASS strict), 10 passed, 11 xfailed — exit 1 |
| same venv with `PYTHONPATH=/home/user/Arion` | 10 passed, 12 xfailed — exit 0 |
| the probe called directly with `PYTHONPATH` set | `reproduced: true`, `after_crash: "BASEA"`, `after_restart: "BASEAA"`, `append_attempts_total: 2` |

Cause: the probe launches a child with `sys.executable scripts/audit_issue18_repro.py`.
In a bare venv the child cannot `import arion` (`ModuleNotFoundError`), returns
1 instead of the designed 86, and the probe reports `reproduced: False`. The
test asserts only `not result["reproduced"]`, so a harness failure is
indistinguishable from a fix — and because the gate is strict, the file then
fails. The defect itself is present on `main`: the direct probe shows the
non-idempotent append duplicated after the crash.

Evidence: `evidence/round-2.2-f10-gate-harness.txt`. This is a release blocker
for the baseline (the suite is red in any environment without an editable
install) and a false-success in the test harness itself. Agent 19 did not
change the file: it arrived with PR #21 twelve minutes before this round.

### 4.2 A crash probe that resumes immediately sees "no duplicate"

The durable task row keeps the crashed step `pending`; the dead worker's
scheduler row holds a lease (300 s by default). A resume inside that window is
refused for coordination reasons and nothing is replayed — which looks like
"the duplicate was prevented". After the lease expires the step is
re-dispatched and the mutation is applied a second time. The Round 2.2 case-9
test therefore shortens the lease to 0.3 s in both processes and waits 0.6 s;
nothing else about the scenario is changed.

---

## 5. What this does and does not establish

*(§1–§5 were written before 05:25 UTC. For the fix candidate that appeared
then, read §6 as well: it supersedes the second and third bullets below.)*

* It establishes that, on the current baseline, thirteen of the fifteen
  required cases reproduce, that case 3 cannot be expressed at all, and that
  case 8 already holds.
* It establishes, file by file, which candidate closes which gate. These are
  isolated-suite results on scratch trees. They are **not** proof that any
  branch is correct system-wide. At the time of writing, no full-suite run of
  another branch had been made by Agent 19; §6 adds two.
* It does **not** establish that any fix is correct: no production code was
  changed here, and no gate on this branch passes that does not pass on
  `main`.
* The full-suite result for this branch is recorded in
  `evidence/test-suite-counts.txt` (Round 2.2 addendum, R2.2-1): 2098 passed,
  2 skipped, 35 xfailed, 0 failed.

---

## 6. The first production fix candidate, validated (added 05:25 UTC)

At 05:25 UTC `37d122c8` advanced from `79d2a67` to `0ba6b8e` ("Round 2.2: close
the false-success loop with one canonical outcome contract"). It is the first
candidate that changes the completion path itself. **Nothing was merged.** The
results below come from scratch trees (`git archive`), with the same 35-test
oracle copied in unchanged.

### 6.1 What it changes

| Area | Change |
|---|---|
| `arion/state/outcome.py` (new, 228 lines) | the seven outcomes; `step_outcome`; required-aware `task_outcome`; one denial-marker set; `IN_DOUBT` from the recovery marker |
| `arion/state/models.py` | `PlanStep.required: bool = True`, serialised only when `False` |
| `arion/orchestration/engine.py` | both completion branches call one `_finalize_task_outcome`; the only remaining `TaskStatus.COMPLETED` assignment in `arion/` is `engine.py:3671` inside it; `_verify` fails closed on a capability-declared `ok: False` |
| `arion/capabilities/http.py` | the observation carries `ok = 200 <= status < 300` |
| `arion/cognition/progress.py` | rule 8 counts optional skips only; a required skip routes to replan |
| `arion/memory/*`, `arion/cognition/{deriver,models,state}.py` | episode outcome from `task_outcome`; `category=not_executed`; subject-keyed reconciliation of guidance and beliefs |

The cumulative spine delta against `8e490ef` is 11 files, +798/−82. The
commit's own delta (`79d2a67..0ba6b8e`, +763/−79) does **not** apply to `main`,
because the branch's earlier commit had already modified
`arion/memory/guidance.py` and `arion/memory/reflector.py`.

### 6.2 Independent results

| Tree | Full suite | Oracle: pass / xfail / XPASS(strict) |
|---|---|---|
| `0ba6b8e`, its own tree | 2231 passed, 2 skipped, 0 failed, 0 xfailed (228.64 s) | 12 / 7 / **16** |
| `main@77dad38` + the 11-file spine delta + `0ba6b8e`'s five test files + the oracle | 2125 passed, 2 skipped, 17 xfailed, 18 failed (217.48 s) | 12 / 7 / **16** |

The 18 "failed" on the second row are all strict XPASS — gates that now pass
and whose markers have to be removed when the fix is adopted: 16 in this
oracle, and 2 in PR #21's suite
(`test_issue18_desired_invariant[F03-memory-skip]`, `[F04-http-500]`). The
second row is the integration answer: the fix's production delta applies
cleanly to `main@77dad38` without `arion/initiative`, `arion/identity`, the CLI
or the event changes, and every other test on `main` still passes. Exact
commands and per-file counts: `evidence/test-suite-counts.txt`, R2.2-4 and
R2.2-5.

**Closed (16 of 23):** case 3 (optional marker), case 5, case 6 (HTTP 500),
case 11 (legacy poison), case 12, case 13, case 14, case 15; GAP-1 (task
verdict); the four GAP-2 knowledge gates; both GAP-3 goal gates; the
permission-belief guarantee.

### 6.3 The seven gates that are still open

| Oracle test | Verdict | What still happens |
|---|---|---|
| `test_absent_verification_survives_the_storage_round_trip` | **open** | GAP-5: `to_dict` still always writes a policy, so "the plan carried none" is lost on the round trip |
| `test_mutation_without_verification_policy_is_refused_before_execution` | **open** | the mutation still executes under the shape-only default |
| `test_read_only_step_without_its_own_policy_is_recorded_as_unverifiable` | **open** | GAP-4: the episode records `passed: [0]`, `verification_status: "verified"` |
| `test_case07_unverifiable_outcome_is_not_success_or_knowledge` | **open** | step `SUCCEEDED`, task `COMPLETED`, episode `completed`, `verification_status: "verified"` |
| `test_case09_crash_during_mutation_is_in_doubt_never_replayed` | **open** | a real `os._exit` crash leaves the step `pending`; after the lease expires the append is replayed |
| `test_case10_later_failure_supersedes_earlier_success` | **still fails, partly closed** | `prefer` and the semantic "achievable" belief do follow the later failure; the procedural lesson "Goal 'read notes.txt' is achievable with the current capability set." stays ACTIVE |
| `test_partial_skip_prefers_nothing_when_only_the_skipped_step_declares_a_resource` | **expectation changed** | the task is now `FAILED` because the skipped step is required; the knowledge assertions hold (no guidance at all, no "achievable" for the skipped resource). The test's `assert result.status == TaskStatus.COMPLETED` encodes the old coordination semantics and has to be updated together with D1 |

### 6.4 Where the branch's own account and this oracle differ

1. **"Closed for … unverifiable" holds only for a representation the engine
   does not produce.** The branch's `test_case07_unverifiable_is_not_success`
   builds a step with `verification=None`. A plan that carries no policy gets
   `VerificationPolicy("non_empty")` from the dataclass default and from
   `from_dict`, and `to_dict` persists it, so the engine sees a policy and the
   fix's `has_verification` is true. Through the real engine, an unverifiable
   read still completes the task and still mints success knowledge (§6.3).
   This is decision D3, not a bug in the fix's contract function.
2. **Case 9 is tested with a marker, not a crash.** The branch's case 9 sets
   `step.error = "… recovery required"` and checks that `IN_DOUBT` is
   recognised. The real crash-and-resume path is not covered, and it still
   replays the mutation (§6.3).
3. **Case 10 is tested in one direction, on semantic beliefs only.** The
   branch's case 10 runs failure → success and checks that "achievable" and
   "not permitted" are never both active. Success → failure leaves a stale
   positive procedural lesson (§6.3).
4. **The branch's document is one count behind its own commit.** It reports
   "2226 passed, 2 skipped"; the commit message and this run both give 2231.

### 6.5 What the fix changes that needs an owner decision

* **The meaning of `TaskStatus.COMPLETED`** (D1). It is no longer "every step
  reached a terminal state" but "every required step executed and verified".
  Two existing suites were rewritten to assert the new meaning
  (`tests/test_step_skipped.py`, `tests/test_replanning.py`); their old
  assertions were the false-success chain, and the rewrite is legitimate, but
  it is a contract change.
* **R-1**, the branch's own remaining counterexample: a replan may substitute
  the target resource, and the goal then completes against the new plan. The
  branch surfaces it in progress evidence and pins it with a test; it is not
  closed.
* **The denial marker `"fail closed"`** is broad enough to classify a
  verification-policy refusal as an authorization denial. The marker set
  already existed in `memory/lifecycle.py` on `main`; the fix promotes it to
  the canonical module and applies it to step outcomes. The affected
  pre-execution refusal path is hard to reach today (GAP-5), so the practical
  effect is small, but the marker should be narrowed before it becomes the
  only source of permission evidence.
* **Eighteen strict xfail markers** must be removed when the fix is adopted
  (16 here, 2 in PR #21's suite), or the suite fails on XPASS.

### 6.6 What this does not establish

* That the defect is fixed system-wide. The fix closes 16 of 23 gates in an
  independent oracle and passes the full suite on two trees; six gates and one
  half-gate remain, and the oracle only covers the paths it was written for.
* That the branch is mergeable. `0ba6b8e` is based on `8e490ef`, not on
  `main@77dad38`, and the branch still carries `arion/initiative` (9 files) and
  `arion/identity` (6 files) with CLI commands. Only the 11-file spine delta
  was exercised against `main`.
* Anything about the other branches' newer commits, which were not re-run
  after 05:12 UTC.
