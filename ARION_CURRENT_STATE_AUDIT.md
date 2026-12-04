# Arion — Current State Audit

**Work order:** multi-stage engineering work order, issued 3 December 2026
**Author:** Arena (implementation agent), session branch `arena/851b650e-arion`
**Audit date:** 2026-12-03
**Method:** every claim below was re-derived from the live repository and from
commands executed in this session. Prior reports were treated as claims to be
checked, not as evidence. Where a prior report was checked and confirmed, the
source revision is named.

---

## Update — state of this branch after the remediation work (2026-12-03)

Everything from section 1 down is the audit snapshot, taken before any fix, and
is left as written. This section records what changed on
`arena/851b650e-arion` afterwards.

| Item | Snapshot | Now |
| --- | --- | --- |
| F01, F02, F03, F04, F07, F08, F09, F11, F12 | open (reproduced) | fixed; each strict xfail is now an ordinary passing test |
| F05, F06, F10 | fixed by PR #25 (the working base) | unchanged; F10's crash windows additionally verified in `F10_CRASH_RECOVERY_VERIFICATION.md` (`795894b`) |
| R1, R2, R3 | open | contained on this branch (see `RESIDUAL_RISK_DISPOSITION.md`) |
| R4 | open | still open: accepted boundary, with the inode-reuse caveat |
| Issue #22 item 6 (test reliability) | open | the observed wall-clock concurrency threshold replaced by barrier/overlap evidence (`8e4fb5e`) |
| Learning | no experiment / independent evaluation / candidate-vs-verified / correction loop | unchanged in code; `CONTINUOUS_LEARNING_DESIGN.md` is a design proposal only |

One commit per finding: F01 `44e271a`, F02 `5e8203d`, F03 `4773ab3`,
F04 `c8af969`, F07 `eb00517`, F08 `e598888`, F09 `cc32f4c`, F11 `81ffe06`,
F12 `52c14a2`. `UNFIXED_GATES` in `tests/test_issue18_audit_regressions.py` is
empty.

Focused regression tests, run against the pre-fix tree (failed / passed):

| Finding | Test file | Pre-fix result |
| --- | --- | --- |
| F01 | `tests/test_f01_unsupported_intents.py` (39) | does not import on the pre-fix tree (`unsupported_intent` does not exist); the behavioural evidence is the repro case `deterministic_rename`, which reproduced at the session baseline and reports `reproduced: false` now |
| F02 | `tests/test_f02_goal_plan_coverage.py` (32) | 13 failed / 14 passed (27 tests at the time of the check) |
| F03 | `tests/test_f03_skipped_work.py` (18) | 12 failed / 6 passed |
| F04 | `tests/test_f04_http_status_verification.py` (31) | 22 failed / 9 passed |
| F07 | `tests/test_f07_approval_payload_binding.py` (31) | 26 failed / 5 passed |
| F08 | `tests/test_f08_redirect_policy_boundary.py` (14) | 11 failed / 3 passed |
| F09 | `tests/test_f09_provider_bounded_read.py` (18) | 8 failed / 10 passed |
| F11 | `tests/test_f11_closed_declaration_taxonomy.py` (70) | 54 failed / 16 passed, with the taxonomy guard disabled in a scratch copy |
| F12 | `tests/test_f12_finite_observation_contract.py` (25) | 18 failed / 7 passed, with the finiteness guard disabled in a scratch copy |
| F10 | `tests/test_f10_crash_recovery_verification.py` (30) | 9 failed / 21 passed |

Clean-environment run at `c4619b1` (fresh clone of the pushed branch, fresh
virtualenv, Python 3.11.2, pytest 9.2.0): **2577 collected, 2574 passed,
3 skipped, 0 failed, 0 errors, 0 xfailed, exit 0** (232.28 s). The repro
harness reports 0 of 12 cases reproduced; the controls reject 10 of 10; all 21
demo scripts exit 0. The only commit after `c4619b1` adds this section and the
evidence files, and changes no code. Details:
`docs/agent_reports/evidence/issue22-clean-env-summary.txt`.

The first clean-environment run, at `52c14a2`, caught two demo scripts that
still asserted the pre-F03 behaviour (a goal whose required read was skipped
by memory guidance was expected to be COMPLETED). They were corrected in
`8fa9ca2`; the engine was not changed.

Not changed by this session, and still outstanding:

1. Independent review of PR #25 and of this branch. No PR has been approved or
   merged by this session, and the issue #22 acceptance criterion "the
   independent reviewer reproduces the original counterexample and confirms the
   undesirable behaviour is no longer reachable" has not been exercised.
2. No CI: the validated workflow text exists only in a PR #27 comment.
3. The provenance question about `Claude Code` / Claude co-author trailers on
   PR #25 commits.
4. R4 (cleanup tomb-name race).
5. M9-B.3 (V1 -> A1 -> R1 -> L1 -> V2 -> C1 -> T1) is not started; issue #22
   sequences it after this gate is reviewed.

---

## Update 2 — central integration round: can Arion believe it succeeded? (2026-12-04)

The integration round's special priority was: *can Arion incorrectly believe it
completed a task, retain that belief, and base future decisions on it?* The
answer on `9589780` was **yes, through two independent paths**. Both are closed
on this branch and pinned by a permanent end-to-end invariant test,
`tests/test_false_success_memory_invariant.py` (28 tests). Evidence, with
verbatim probe output: `docs/agent_reports/evidence/integration-round-false-success.txt`.

**Path A — memory recorded skipped work as success.** F03 stops the *goal* from
completing on skipped work, but the memory layer derives its outcome from the
*task*, and a task whose required read was skipped still reaches terminal
COMPLETED. On `9589780` that task produced a `completed` episode, the
reflection "All planned steps succeeded and passed verification." / "Goal ...
is achievable", `prefer` guidance ("prior success") and the semantic belief
"filesystem.read/read on 'notes.txt' is achievable" (confidence 0.675) — for a
file that was never read. The belief is durable (survives restart) and flips
the strategy selector to `capability_verified` whenever its crude token
matcher fires.

Fix (memory and cognition are informational only; no authorization path is
touched):

- `arion/memory/lifecycle.py` — a COMPLETED task is a memory success only when
  no step was SKIPPED and no success is unverifiable; `verification["skipped"]`
  is recorded; skipped / unverifiable steps become typed non-execution failures
  (`skipped_work`, `unverified`).
- `arion/memory/guidance.py` — an episode made only of non-execution failures
  yields no guidance at all (neither `avoid` nor `prefer`); in a mixed episode
  the `avoid` targets the step that really failed.
- `arion/memory/reflector.py` — skipped / unverified episodes get an honest
  "planned work did not happen or was not established" lesson.
- `arion/cognition/deriver.py` — an "achievable" belief can only come from a
  `completed` / `recovered` episode.
- `arion/memory/models.py` — `NON_EXECUTION_FAILURE_CATEGORIES`.

**Path B — a goal completed by doing other work.** `apply_guidance_to_steps`
substituted a step whose resource the goal explicitly named ("read notes.txt")
with a `prefer` from memory — another resource, or another action — and the
plan-relative progress evaluator then reported the goal COMPLETED. On `9589780`
this happened even with legitimate memory (a real prior success of `list .`):
the goal "read notes.txt" completed with only a directory listing executed. The
same path is why `scripts/demo_goal_replan.py` Phase 5 asserted COMPLETED.

Fix: `apply_guidance_to_steps(..., goal_description=...)` never substitutes
away work the goal names explicitly; such a step is SKIPPED (F03 then blocks
the goal with `work_skipped`). Both planners pass the goal description.
Substitution for resources the planner chose itself ("inspect this repository"
→ README.md) is unchanged.

Verification: invariant file 16 failed / 12 passed on `9589780`, 28 passed on
this branch; full suite **2602 passed, 3 skipped, 0 failed, 0 errors, 0
xfailed, exit 0** (226.12 s); repro 0 of 12 reproduced; controls 10 of 10
rejected; 21 of 21 demos exit 0. One existing assertion was corrected on
purpose: `tests/test_step_skipped.py::test_skipped_steps_persist_in_memory_provenance`
pinned the defective `ep.outcome == "completed"`.

Still open after this round (reported, not fixed here): the belief deriver
labels every real execution failure "is not permitted by current policy";
`_goal_related` in the strategy selector is a stop-word-blind token overlap;
a denial-derived `avoid` is never invalidated when policy or metadata changes,
so a goal can block forever on a transient denial; the progress evaluator
checks the plan, not the goal's intent, so any future transformation that
replaces required work needs the same guard.


---

## 1. Repository state (verified this session)

| Item | Value | How verified |
| --- | --- | --- |
| `main` HEAD | `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` ("Merge pull request #15 …") | `git rev-parse origin/main` and `gh api repos/…/commits/main` agree |
| Session branch base | `8e490ef` (branched from `main`) | `git merge-base HEAD origin/pr25` |
| PR #21 (adversarial audit) | **OPEN**, head `1bbad351f6fd9f37d996a05351457eb374ac3365`, 7 files, 2 commits, audit-only | `gh pr view 21 --json …` |
| PR #25 (F05/F06/F10) | **OPEN**, head `7c3bce901ac84005e3a3b382fb7072da643a71ca`, 39 files, 23 commits | `gh pr view 25 --json …`; `git fetch` of `arena/8f47cc1a-arion` |
| PR #27 (CI lane) | **OPEN**, head `563f7f4dafaf32440b96c56f54711c63b39ef10d`, 41 files | `gh pr view 27 --json …` |
| PR #16 (charter, draft) | OPEN, head `9909988c45c4603d7543e4eaa3aa427d5e837ef1` | `gh pr list --state all` |
| Issues #22, #23, #24, #26 | **OPEN**, no comments on #22/#23/#24; three owner comments on #26 | `gh issue view N --json …` |
| GitHub Actions | **none exist**: `gh workflow list` empty, `gh run list` empty, `gh pr checks 25` and `27` both report "no checks reported" | commands run this session |

### PR #27 — what is actually in it

The coordinator's review 3 is confirmed by the live file list. PR #27's diff
against `main` contains **all 39 files of PR #25** plus `requirements-dev.lock`
and `.gitignore`. It contains **no `.github/workflows/ci.yml`**: the workflow
exists only as text inside a PR comment. Therefore:

- there is no GitHub-run verification of anything in this repository;
- every test number in PR #25 and PR #27 is a **local** run;
- the workflow permission blocker (`workflows` scope missing on the App token)
  is real and was **not** worked around. This audit did not attempt to bypass it.

### Working base for this session

All Phase 2–6 work depends on PR #25's code (`arion/capabilities/dirfs.py`,
git-metadata containment, secure temp writes, the mutation-intent journal and
ADR-064). PR #25 is **not merged into `main`** and was not merged by this
session. The session branch contains a local merge commit of PR #25's head
(`7c3bce9`) as its working base. `main` itself is unchanged.

---

## 2. Independently reproduced baseline

Environment: Linux x86_64, CPython **3.11.2**, pytest **9.2.0**, fresh
`.venv`, project installed editable with `--no-deps`.

| Command | Result | Exit |
| --- | --- | --- |
| `python -m pytest -ra -p no:cacheprovider` at merge of `7c3bce9` | **2204 passed, 2 skipped, 9 xfailed, 0 failed, 0 errors** (2215 collected, 227.48 s) | 0 |
| `python scripts/audit_issue18_repro.py` | 12 cases: **3 no longer reproduce** (F05, F06, F10), **9 still reproduce** | 1 (script convention: non-reproduced cases) |
| `python scripts/audit_issue18_controls.py` | **9/9 hostile inputs rejected** | 0 |

The two skips are environmental and expected: the live-provider smoke test (no
`ARION_LLM_*` configured) and one platform symlink test.

The reported baseline in PR #25 / PR #27 is therefore **confirmed at the
source revision**, not merely repeated from the reports.

---

## 3. Status table

Classification is relative to the session working base (PR #25 head) unless a
row says `main`.

### 3.1 Implemented and verified (this session)

| Area | Evidence |
| --- | --- |
| Persistent state: SQLite storage, revision-CAS task rows, checkpoints, audit events | full suite green; `arion/state/store.py` |
| Orchestration loop: goal → plan → authorize → lock → execute → observe → verify → checkpoint → complete/recover | `arion/orchestration/engine.py`; suite |
| Cross-goal / cross-process scheduling, leases, capacity, mutation locks with FIFO waiters | `tests/test_*scheduler*`, `tests/test_lock_*`, `tests/test_mutation_lock_*` |
| Durable approval queue with fingerprint-based stale-approval invalidation | `tests/test_atomic_approval.py`, `tests/test_fingerprint_hardening.py`, `tests/test_approval_*` |
| Resource-aware authorization incl. multi-role boundary checks (ADR-061 C4) | `arion/orchestration/authz.py`; `tests/test_boundary_every_resource.py` |
| F05 git-metadata containment for `git.log` (descriptor-relative, symlink-refusing) | repro case `git_dotgit_symlink` no longer reproduces; `tests/test_git_*` |
| F06 secure temp writes (exclusive no-follow staging, identity-bound publish) | repro case `write_temp_symlink` no longer reproduces; `tests/test_write_tempfile_safety.py`, `tests/test_staging_publish_interposition.py` |
| F10 mutation crash integrity (intent journal + in-doubt fence + recovery) | repro case `crash_append_duplicate` no longer reproduces (1 attempt, 1 recovery record, goal `blocked`); `tests/test_mutation_*` |
| Deterministic and model-backed planning behind one validator; bounded fallback | `tests/test_model_*`, `tests/test_plan_validator.py` |
| Memory (episodes, reflections, guidance, consolidation) and cognition (beliefs, world state, goal state machine) | `tests/test_memory_*`, `tests/test_learning*`, `tests/test_cognition*` |
| Hostile-input negative controls (9) | `scripts/audit_issue18_controls.py`, exit 0 |

### 3.2 Implemented but insufficiently verified

| Area | Gap |
| --- | --- |
| F10 durability on the real connection | `PRAGMA journal_mode=WAL` and `synchronous=FULL` are set and read back with a fail-closed guard (`store.py`), but the *recovery state machine as a whole* had not been re-derived window-by-window from the implementation. Re-validated in Phase 2 / Task 3 of this work order. |
| Model-backed path | Only exercised with scripted routers and fakes. The live-provider smoke test is **skipped** (no credentials). No claim of live-model quality is supported. |
| `filesystem.search` containment | Path-based. `rglob` does not descend into symlinked directories and every result is re-resolved and re-contained, so outside content cannot be returned; the residual is in-root substitution. Not descriptor-relative. |
| Webhook notifications | Opt-in, at-least-once delivery; transport is tested against fakes and local servers only. |
| Cross-process scheduler / locks | Subprocess tests exist and pass; no soak or long-running evidence. |

### 3.3 Partially implemented

| Area | State |
| --- | --- |
| Goal-level semantic verification | Per-step shape verification exists (ADR-060); **no goal-outcome contract**. F01/F02/F03 open. |
| HTTP verification | Status is returned and shape-checked; **status is not semantically verified**. F04 open. |
| Approval integrity | Fingerprint binds capability/action/scope/risk/side-effects/resource/security-relevant params; **it does not bind the write payload**. F07 open. |
| Declaration integrity | Names/scopes/resource roles are validated at registration; **risk and side-effect vocabularies are open**. F11 open. |
| Observation contract | Mapping keys, cyclicity, JSON-serializability and size are enforced; **finiteness is not**. F12 open. |
| Network bounds | Capability-level redirect containment and a post-read size check exist; **policy intersection on redirects** and **streaming size enforcement in the provider transport** are missing. F08/F09 open. |
| Learning | Memory stores episodes and reflections and can re-target planning; there is **no experiment, independent evaluation, candidate-vs-verified distinction, or bounded correction loop** (see `CONTINUOUS_LEARNING_DESIGN.md`). |
| M9-B.3 multi-resource mutation | P0 (single mutation classification) landed. V1/A1/R1/L1/V2/C1/T1 are **not** implemented and `filesystem.move` is not registered. |

### 3.4 Not implemented

- `filesystem.move`, delete, stat, glob; any shell/process execution; any HTTP
  method other than GET.
- Any GitHub Actions workflow (repository has none).
- A continuous-learning worker, learning benchmark, or autonomous task
  initiation without a submitted goal.
- Any production wiring that would let memory or a model grant authorization.

### 3.5 Confirmed residual vulnerabilities (at PR #25 head, before this session's fixes)

| # | Residual | Class | Verified how |
| --- | --- | --- | --- |
| R1 | `filesystem.read` / `filesystem.list` are path-based (resolve → check → re-open by name). A same-user process that swaps an intermediate directory for a symlink between the check and the open redirects the read outside the sandbox. | High (sandbox escape, same-UID mutator) | source `filesystem.py` `_resolve_inside` / `_read` / `_list`; reproduced by deterministic interposition in Phase 2 |
| R2 | Exact-`.git` component filtering cannot see **hard-link** aliases to `.git` files. | Medium (in-model attacker only) | measured in Phase 2 |
| R3 | The filter is **case-sensitive**. On case-insensitive filesystems `.Git`/`.GIT` *are* `.git` and are missed. | Medium (platform-conditional) | measured in Phase 2 |
| R4 | Cleanup tomb-name race: the final `os.unlink(tomb)` in `dirfs.unlink_if_identity` is name-based. | Accepted boundary, but the *documented* isolation assumption ("separate uid / 0700") was wrong: 0700 does not isolate same-UID processes, and `dirfs` creates directories 0755. | measured in Phase 2 |
| R5 | Nine confirmed defects F01–F04, F07–F09, F11, F12 reproduce at this head. | Release blockers | `scripts/audit_issue18_repro.py` |

### 3.6 Remaining release blockers

1. The nine open defects in issue #22 (R5). Each needs a fix, a regression test
   that fails on the baseline, and conversion of its strict xfail into an
   ordinary passing test.
2. Disposition of R1–R4 with enforced (not merely documented) boundaries.
3. Independent review of PR #25 **and** of this session's work. No PR has been
   approved or merged by this session.
4. Absence of CI: the validated workflow is ready for the owner to add
   (`.github/workflows/ci.yml` text is in PR #27's comments). Local runs must
   not be reported as GitHub Actions results.
5. **Provenance question (open, not resolved here):** several PR #25 commits
   carry `Claude Code` / Claude co-author trailers alongside Arena trailers,
   while issues #23/#24 define Claude as research-only. This audit can confirm
   the trailers exist in the commit metadata; it cannot determine who operated
   the tool. The coordinator's question stands.

---

## 4. What this audit does not establish

- It does not establish that Arion is correct outside the tested paths; the
  suite is evidence about the paths it exercises.
- It does not establish any property of the live model path (no provider was
  contacted; no external network was used).
- It does not establish exactly-once external side effects. The defensible
  F10 claim is **at-most-once dispatch per task/attempt** with recovery fencing
  of in-doubt work (ADR-064); a later fresh, authorized attempt may duplicate
  an effect that already landed.
- It makes no claim about consciousness, agency, or general autonomy. Those
  are separate research questions (issue #26) and are not evidence produced by
  any engineering property above.

---

## 5. Reproduction commands

```bash
git fetch origin
git checkout arena/851b650e-arion            # contains merge of PR #25 head 7c3bce9
python3 -m venv .venv
.venv/bin/python -m pip install "pytest==9.2.0" "setuptools>=68" wheel
.venv/bin/python -m pip install --editable . --no-deps --no-build-isolation
.venv/bin/python -m pytest -ra -p no:cacheprovider
.venv/bin/python scripts/audit_issue18_repro.py      # exit 0 = every selected case still reproduces the defect
.venv/bin/python scripts/audit_issue18_controls.py   # exit 0
```
