# Arion — Current State Audit

**Work order:** multi-stage engineering work order, issued 3 December 2026
**Author:** Arena (implementation agent), session branch `arena/851b650e-arion`
**Audit date:** 2026-12-03
**Method:** every claim below was re-derived from the live repository and from
commands executed in this session. Prior reports were treated as claims to be
checked, not as evidence. Where a prior report was checked and confirmed, the
source revision is named.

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
.venv/bin/python scripts/audit_issue18_repro.py      # exit 1 while defects remain
.venv/bin/python scripts/audit_issue18_controls.py   # exit 0
```
