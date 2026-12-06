# Agent 26 — Branch, File, Semantic & ADR Conflict Resolution Report (30-Agent Reliability Operation)

---

## 1. Identity
- **Agent:** Agent 26 — Branch, file and ADR conflict resolver *(Arena.ai Agent Mode; read-only conflict analyst, no merge authority)*
- **Date / Snapshot (UTC):** `2026-12-05T02:25:50Z`
- **Local Working Branch:** `arena/f7f9c14c-arion` (isolated, active, clean tracked tree; unpushed)
- **Local `HEAD` SHA:** `77dad38ed05e4992a471f86c205a626e96ab81a0`
- **Remote `origin/main` SHA:** `77dad38ed05e4992a471f86c205a626e96ab81a0` (`Merge pull request #21`, `2026-12-04T04:53:37Z`; parents `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` and `1bbad351f6fd9f37d996a05351457eb374ac3365`)
- **Work-Order Ref Inspected:** `coordination/30-agent-work-orders-2026-12-05` @ `621d3e6eb074811f612563b715a684a7233fbea5` (`docs/coordination/30-agent-work-orders-2026-12-05.md`, `2026-12-05T02:18:16Z`)
- **Predecessor Reports (preserved untouched):**
  - `docs/agent_reports/AGENT26_CENTRAL_INTEGRATION_MAP_2026-12-04.md` (Round 2.3 snapshot `2026-12-04T05:14:18Z`)
  - `docs/agent26-round3-integration-conflict-map.md` (Round 3 snapshot `2026-12-04T10:52:36Z`)

---

## 2. Mission and Scope
Independently refresh the live GitHub branch, pull-request, issue, status-check, and ADR graph for `yashmitvats1-hash/Arion` and produce an exact, SHA-grounded conflict register covering:
- **PR `#30`** (`arena/851b650e-arion`), **PR `#31`** (`arena/37d122c8-arion`), current **`main`**, **Agent 3** (`arena/b359d664-arion`), **PR `#29`** (`arena/9ec54f5d-arion`), **PR `#28`** (`arena/39a8d010-arion`), **Agent 8** (`arena/0078b87a-arion`), **Agent 12** (`arena/6e25153b-arion`), and **Agent 27** (`arena/d5a28be7-arion`), plus **Agent 10** (`arena/b976ac2b-arion`), **PR `#27`**, **PR `#25`**, **PR `#16`**, and the remaining active read-only branches (`A4`, `A19`, `A22`, `A24`, `coordination/`).
- Exact `head`/`base` SHAs, Git merge bases, ahead/behind counts, changed-file overlaps, true 3-way textual merge conflicts, add/add collisions, and **semantic conflicts Git silently auto-merges (`rc = 0`)**.
- Reconciliation against Agent 1's existing `docs/agent_reports/evidence/round3-conflict-matrix.txt` (on PR `#30@3309d2cc4eb3`) and prior Agent 26 Round 3 map (`docs/agent26-round3-integration-conflict-map.md`).
- File-by-file resolution recommendations (which files take `main@77dad38`, which diffs must be reapplied, which branches are superseded/deferred), centralized ADR allocation request, and stale statements to correct.
- **Strictly read-only on repository refs:** zero merges, rebases, PR edits/closes, branch switches, or production-code changes.

---

## 3. Files Inspected
- **Coordination & prior conflict registers:**
  - `coordination/30-agent-work-orders-2026-12-05:docs/coordination/30-agent-work-orders-2026-12-05.md` (378 lines; global rules, Agent 1, Agent 26, Agent 27, acceptance conditions)
  - `PR#30@3309d2cc:docs/agent_reports/evidence/round3-conflict-matrix.txt` (148 lines; Agent 1 `git merge-tree` conflict matrix)
  - `docs/agent26-round3-integration-conflict-map.md` (local Round 3 report, snapshot `2026-12-04T10:52:36Z`)
- **Issue-18 audit assets (exact blob diffs across `main@77dad38`, PR `#30`, PR `#31`, PR `#25`, PR `#27`):**
  - `scripts/audit_issue18_controls.py` (`tool_output_non_finite`, `CONTROLS`)
  - `scripts/audit_issue18_repro.py` (F07/F08/F11/F12 probes, `_crash_child` subprocess invocation at L350–365)
  - `tests/test_issue18_audit_regressions.py` (`DEFECT_GATES`, `FIXED_GATES`, `UNFIXED_GATES`)
  - 4 JSON/MD/TXT evidence files under `docs/agent_reports/` (verified blob-identical across `main`, `#25`, `#27`, `#30`, `#31`)
- **Core production & overlap blobs (3-way merged & semantically diffed):**
  - `arion/state/models.py` (`VerificationPolicy`, `PlanStep.required`, `StepOutcome`, `TaskOutcome`)
  - `arion/state/store.py` (`mutation_intents`, `PRAGMA synchronous=FULL`, `recent_audit_events`)
  - `arion/capabilities/http.py` (`default_verification` `http_status_ok`, `current_redirect_authorizer`, `"ok": successful_status`)
  - `arion/capabilities/write.py` & `arion/capabilities/append.py` (`trusted_verification`)
  - `arion/memory/guidance.py`, `arion/memory/reflector.py`, `arion/memory/lifecycle.py`
  - `arion/observability/events.py` (event-kind registry across 5 branches)
  - `arion/interfaces/cli.py` (subcommand dispatch across PR `#31` & Agent 8)
  - `arion/orchestration/engine.py`, `arion/cognition/{deriver,models,progress,state}.py`, `arion/intelligence/{planner,model_planner}.py`
  - `docs/architecture.md`, `README.md`, `.gitignore`, `requirements-dev.lock`
  - `docs/adr/ADR-064-*`, `ADR-065-*`, `ADR-066-*`, `ADR-PENDING-*`, `DRAFT-*`
  - `tests/test_false_success_regression.py` (`PR#31` vs `PR#29`) and core colliding test files (`test_replanning.py`, `test_step_skipped.py`, `test_checkpoint_retention.py`, `test_scheduler_restart.py`, `test_task_lifecycle_fencing.py`, `test_verification_authority.py`, `test_verification_engine_authority.py`)
- **Live GitHub PRs & Issues read:** All 7 open PRs (`#16`, `#25`, `#27`, `#28`, `#29`, `#30`, `#31`), commit status/check-runs on `#30` and `#31`, all 8 open issues (`#17–#20`, `#22–#24`, `#26`), and `actions/runs`.

---

## 4. Method
- **Environment:** `git version 2.39.5`, `Python 3.11.2`, `gh` CLI authenticated against `yashmitvats1-hash/Arion`, shallow clone with refspec scoped to `main` and `arena/f7f9c14c-arion*`, **no system `pytest`**.
- **Snapshot & ancestry:** Queried `gh api` for `/branches?per_page=100`, `/pulls?state=open`, `/pulls/{n}`, `/pulls/{n}/files` (paginated), `/compare/main...{branch}`, pairwise `/compare/{a}...{b}`, `/commits/{sha}/status`, `/commits/{sha}/check-runs`, and `/actions/runs`.
- **Note on GitHub API line-count truncation:** On very large diffs (`PR #30`, `Agent 3`), GitHub's `/compare` endpoint suppresses per-file `+/-` counts (reporting `0/0`) while still returning exact `sha` blob hashes. All PR line counts in this report use exact paginated `/pulls/{n}/files` metadata; all conflict checks operate on exact raw Git blob bytes fetched from `/git/blobs/{sha}`.
- **True 3-way conflict check:** Because the shallow clone lacks non-`main` remote objects for local `git merge-tree`, exact base, left, and right blobs were written to ephemeral `/tmp/r4_merge/` and merged using **`git merge-file -p /tmp/r4_merge/a /tmp/r4_merge/base /tmp/r4_merge/b`**. For files added on both sides (add/add collisions, e.g., PR `#21` audit assets and `tests/test_false_success_regression.py`), an empty 0-byte file served as the common ancestor. Exit code `!= 0` = true textual conflict; conflict hunks counted by `<<<<<<< ` markers. Every result matched Agent 1's `git merge-tree --write-tree --name-only` run 100% on shared pairs.
- **Disjointness verification:** Programmatically checked all `C(11, 2) = 55` pairs of the stripped/deferred branch set for zero file overlap.

---

## 5. Findings

1. **`[CONFIRMED]` Live ref movement & 3 new remote branches (`32 → 35` branches, `6 → 7` open PRs):**
   - `main` (`77dad38ed05e`), PR `#30` (`3309d2cc4eb3`), and PR `#31` (`baa315b885c3`, **newly opened draft PR**) all **match the work-order pinned SHAs**.
   - **One branch already moved *after* the work orders were committed (`2026-12-05T02:18:16Z`):** **Agent 4** (`arena/774aeba4-arion`) pushed commit `acf486b3f65a` at **`2026-12-05T02:24:06Z`** (adds `docs/coordination/agent-reports/agent-04-memory-persistence-review.md` and `tests/test_agent4_round3_memory_corruption.py`; 0 overlap with any other branch).
   - **Agent 8 (`arena/0078b87a-arion` @ `cbd98b0d6bf4`) and Agent 27 (`arena/d5a28be7-arion` @ `5d0067f5b0ab`) are now pushed.** `arion/maintenance/` (14 files) now exists on Agent 8's branch (still absent from `main`).
2. **`[CONFIRMED]` Zero GitHub Actions CI runs and zero status checks:**
   - `actions/runs` returns `total_count: 0`. Both `PR #30 @ 3309d2cc4eb3` and `PR #31 @ baa315b885c3` have `total_statuses: 0`, `check_runs: 0` (`state: pending`). No `.github/workflows/` exists on `main` or any branch.
3. **`[CONFIRMED]` Why PR `#31` is `dirty` against `main@77dad38`:**
   - PR `#31`'s metadata reports `base.sha = 77dad38ed05e`, but its **true Git merge base is `8e490eff8faf` (`+7/-3`)**. Commit `6e4e50cce781` copied PR `#21`'s 7 files *without* merging `main`, then edited 2 of them (`scripts/audit_issue18_repro.py` +10L, `tests/test_issue18_audit_regressions.py` +19L), causing **2 add/add conflicts** against `main@77dad38` (`1` hunk and `5` hunks).
4. **`[CONFIRMED]` Critical silent false-green subprocess bug found in `main` AND `PR #30`'s `scripts/audit_issue18_repro.py`:**
   - Both `main@77dad38` (`c30d31de`) and `PR #30 @ 3309d2cc` (`954a403a`) spawn `_crash_child` **without passing `PYTHONPATH=<repo_root>`** (`env` omitted on `subprocess.run`). Outside an editable install, the child dies with `ModuleNotFoundError`, and `returncode != 86` can read as *"defect did not reproduce"* (false green — violates Operating Rule 7).
   - `PR #31 @ baa315b8` (`beb2f757`, L350–365) fixes `PYTHONPATH` propagation, **while `PR #30` carries 4 post-fix null-safety/registration-refusal probe updates** (F07 `target.exists()`, F08 `result or {}`, F11 `try: register()`, F12 `"content" in result`) **plus `tool_output_non_finite`** in `audit_issue18_controls.py`. Neither side alone is complete; **both deltas must be reapplied** onto `main`'s canonical baseline.
5. **`[CONFIRMED]` True textual merge-conflict explosion across competing full-stack branches:**
   - Merging **any two** of the 4 full-stack branches (`PR #30`, `PR #31`, `Agent 3`, `Agent 10`) produces **9 to 14 conflicting files (23 to 48 conflict hunks)** — worst: `A3 × A10` (**14 files, 48 hunks**).
   - **`PR #30 × PR #31` jumped from 7 conflicts (14 hunks) → 11 conflicts (29 hunks)** since Round 3 snapshot (`10:52Z`) due to `engine.py` recovery edits (4h) and copied/diverged issue-18 audit files (`controls` 2h, `repro` 5h, `test_issue18_audit_regressions.py` 4h).
   - `arion/memory/guidance.py` conflicts on **10/10** pairs across the 5 branches touching it (`#30`, `#31`, `A3`, `A10`, `#29`).
   - `arion/interfaces/cli.py` conflicts on **`PR #31 × A8` (4 hunks)**; `arion/observability/events.py` conflicts on **`PR #31 × A8` (1 hunk)**; `docs/architecture.md` conflicts on **`PR #29 × A8` (1 hunk)**; `tests/test_false_success_regression.py` collides add/add on **`PR #31 × PR #29` (3 hunks)**; `.gitignore` (1h) and `requirements-dev.lock` (1h) conflict on **`A27 × PR #27`**.
6. **`[CONFIRMED]` High-severity semantic conflicts that Git SILENTLY AUTO-MERGES (`rc = 0`):**
   - `arion/state/models.py` (`PR#30 × A3`, `PR#30 × PR#31`, `PR#30 × A10`): line 91 comment edit is identical on `#30` and `A3`, so Git merges cleanly while mixing **two incompatible verdict taxonomies** (`TaskStatus`/`GoalStatus` vs `StepOutcome`/`TaskOutcome`).
   - `arion/capabilities/{write,append}.py` (`PR#30 × A3`): Git auto-merges cleanly, adding `trusted_verification=(...)` kwargs to `CapabilitySpec` — **crashes at import/registration (`TypeError`) unless `registry.py` also accepts `trusted_verification`**.
   - `arion/capabilities/http.py` (`PR#30 × PR#31`): Git auto-merges cleanly, stacking **two separate HTTP 2xx mechanisms** (`http_status_ok` registry policy + `"ok": successful_status` observation key).
   - `arion/memory/reflector.py` (`PR#30 × PR#29`): Git auto-merges cleanly (`#30` touches L16/56/84, `#29` touches L68), creating **two competing episode-outcome guards** in the same function.
   - `arion/observability/events.py` (`A3 × A10`, `PR#30 × PR#31`, `PR#30 × A8`): Git auto-merges cleanly, **duplicating literal `"belief.superseded"`** in `A3 × A10` and silently pulling 22 `initiative.*`/`identity.*` or 32 `maintenance.*` event kinds into the reliability candidate.
   - `arion/state/store.py` (`PR#30 × A8`): Git auto-merges cleanly (`mutation_intents` + `PRAGMA synchronous=FULL` vs `recent_audit_events()`).
   - **Competing report path (no Git overlap):** `docs/agent_reports/ARION_ROUND_3_MASTER_STATUS.md` (PR `#30`) vs repo-root `ARION_ROUND_3_MASTER_STATUS.md` (PR `#31`).
7. **`[CONFIRMED]` Reconciliation gaps in Agent 1's `round3-conflict-matrix.txt`:**
   - Agent 1's file conflict sets match our `git merge-file` outputs **100%** on every pair it ran, **but** it cites **3 stale SHAs** (`PR#30` `0b00b32` → `3309d2cc`, `a10` `f52539d` → `1b1f6913`, `a4` `127f475` → `acf486b3`) and **omits 2 conflicting pairs** (`PR#29 × A8` on `docs/architecture.md`, `A27 × PR#27` on `.gitignore` & `requirements-dev.lock`) plus `A12`, `PR#16 × PR#31`, `A3 × A8`, and `A10 × A8`.
8. **`[CONFIRMED]` ADR collision changed from 4-way → 2-way `ADR-064` + unilateral `ADR-065` & `ADR-066`:**
   - **PR `#29` (Agent 11)** renamed `ADR-064` → `docs/adr/ADR-PENDING-resource-governor-budgeting.md` **and** renamed `scripts/demo_adr064_resource_governor.py` → `scripts/demo_resource_governor.py` *(PR title/body are now STALE!)*.
   - **PR `#28` (Agent 9)** self-renamed `ADR-064` → **`docs/adr/ADR-066-safe-self-improvement-boundary.md`** (unilateral numeric claim without central allocation; PR title still says `ADR-064` and body note wrongly says only "three branches" claimed `064`).
   - **PR `#31` (`37d122c8`)** STILL holds colliding `ADR-064-autonomous-initiative.md` **and** `ADR-065-persistent-identity-continuity.md` (both self-marked Approved).
   - **PR `#30` / `#27` / `#25`** hold earliest `ADR-064-in-doubt-mutation-fencing.md` (`2026-11-11`).
   - **Agent 12** properly uses `DRAFT-bounded-multi-agent-collaboration.md`. **Agent 8** added no ADR file (`ADR-TBD` in code comments only).
9. **`[CONFIRMED]` Exact supersets & CI stack comparison:**
   - **PR `#25` (`7c3bce901ac8`)** is 100% contained in **PR `#30` (`3309d2cc4eb3`, `+26/-0` ahead of `#25`)**.
   - **PR `#27` (`563f7f4dafaf`)** is `+1/-0` over PR `#25` (only `.gitignore` + `requirements-dev.lock`). **Agent 27's `arena/d5a28be7-arion` (`5d0067f5b0ab`, clean on `main@77dad38`)** supersedes PR `#27` with the exact same 7 pinned wheel versions (`pip==26.3`, `iniconfig==2.3.1`, `packaging==26.3`, `pluggy==2.21.0`, `pygments==2.21.0`, `pytest==9.2.0`, `setuptools==84.2.1`) plus `--only-binary :all: --no-deps`, `docs/ci/ci.yml`, `scripts/ci_*.py`, and `tests/test_ci_reproducibility_contract.py` — with **0 file overlap against PR `#30`, `#31`, `#29`, `#28`, `A3`, `A8`, `A12`**.
10. **`[DESIGN PROPOSAL]` Disjoint clean target topology validated:**
    - Checking all **`C(11, 2) = 55` pairs** of `{PR#30, A27, PR#28, PR#29-resource-only (minus guidance.py & reflector.py), PR#16, A4, A12, A19, A22, A24, coordination/}` produces **EXACTLY `0` overlapping files**.

---

## 6. Evidence

### 6.1 Active Remote Branches (17 Active + 3 Historical Squash-Merged + 14 Merged + `main` = 35 Total)

| Branch | Owner / Role | PR / State | Exact HEAD SHA | Git Merge Base vs `main` | Ahead / Behind | Files | Diff (`+/-`) | Last Commit (UTC) | Delta vs Pinned / R3 |
|---|---|---|---|---|---|---:|---:|---|---|
| `arena/851b650e-arion` | Agent 1 (Lead Impl. / PR #30) | **#30** (`dirty`) | `3309d2cc4eb3` | `8e490eff8f` | `+49 / -3` | 123 | `+25,570/-168` | `2026-12-04T12:16:35Z` | Matches pin (`0b00b323` -> `3309d2cc` since R3) |
| `arena/37d122c8-arion` | Agent 6 (+ R1 Agent 7 / PR #31) | **#31** (`dirty`, draft) | `baa315b885c3` | `8e490eff8f` | `+7 / -3` | 69 | `+11,740/-106` | `2026-12-04T11:11:53Z` | Matches pin (`0ba6b8e5` -> `baa315b8`, PR #31 opened) |
| `arena/b359d664-arion` | Agent 3 (Contract ref.) | *None* | `f10fda73f2b9` | `8e490eff8f` | `+6 / -3` | 127 | `+46,004/-83` | `2026-12-04T11:13:51Z` | Moved since R3 (`0dae803f` -> `f10fda73`) |
| `arena/b976ac2b-arion` | Agent 10 (Challenger) | *None* | `1b1f69132bab` | `8e490eff8f` | `+6 / -3` | 57 | `+12,903/-149` | `2026-12-04T11:23:30Z` | Moved since R3 (`f52539d1` -> `1b1f6913`) |
| `arena/9ec54f5d-arion` | Agent 11 (Resource / PR #29) | **#29** (`clean`) | `39ade732dfe3` | `8e490eff8f` | `+7 / -3` | 34 | `+9,527/-5` | `2026-12-04T11:07:14Z` | Moved since R3 (`865a55c0` -> `39ade732`) |
| `arena/39a8d010-arion` | Agent 9 (Self-improv. / PR #28) | **#28** (`clean`) | `0ffa517903e8` | `77dad38ed0` | `+8 / -0` | 19 | `+7,625/-0` | `2026-12-04T11:02:30Z` | Moved since R3 (`c6514916` -> `0ffa5179`) |
| `arena/0078b87a-arion` | Agent 8 (Maintenance — NEW) | *None* | `cbd98b0d6bf4` | `8e490eff8f` | `+1 / -3` | 28 | `+14,296/-5` | `2026-12-04T11:16:00Z` | **NEW** branch since R3 (pushed `12-04T11:16Z`) |
| `arena/6e25153b-arion` | Agent 12 (Collaboration) | *None* | `0a4c9b42e16c` | `8e490eff8f` | `+5 / -3` | 27 | `+16,651/-0` | `2026-12-04T11:18:54Z` | Moved since R3 (`62a53553` -> `0a4c9b42`) |
| `arena/d5a28be7-arion` | Agent 27 (CI lane — NEW) | *None* | `5d0067f5b0ab` | `77dad38ed0` | `+1 / -0` | 9 | `+1,847/-0` | `2026-12-04T11:08:23Z` | **NEW** branch since R3 (pushed `12-04T11:08Z`) |
| `arena/54b03334-arion` | Stale CI stack (PR #27) | **#27** (`dirty`) | `563f7f4dafaf` | `8e490eff8f` | `+24 / -3` | 41 | `+7,353/-50` | `2026-11-13T12:24:00Z` | Unchanged since `2026-11-13` |
| `arena/8f47cc1a-arion` | F05/06/10 subset (PR #25) | **#25** (`dirty`) | `7c3bce901ac8` | `8e490eff8f` | `+23 / -3` | 39 | `+7,308/-50` | `2026-11-13T10:49:44Z` | Unchanged since `2026-11-13` |
| `project/2026-10-31-charter-roadmap` | Owner Charter (PR #16 draft) | **#16** (`clean`, draft) | `9909988c45c4` | `8e490eff8f` | `+4 / -3` | 4 | `+352/-5` | `2026-10-31T17:05:08Z` | Unchanged since `2026-10-31` |
| `arena/774aeba4-arion` | Agent 4 (Memory — MOVED 12-05) | *None* | `acf486b3f65a` | `8e490eff8f` | `+6 / -3` | 27 | `+7,895/-0` | `2026-12-05T02:24:06Z` | **MOVED AFTER WORK ORDERS** (`12-05T02:24:06Z`!) |
| `arena/10181e62-arion` | Agent 19 (Safety / oversight) | *None* | `fcaae32320cf` | `77dad38ed0` | `+3 / -0` | 57 | `+30,000/-0` | `2026-12-04T11:55:43Z` | Moved since R3 (`3b7fb57b` -> `fcaae323`) |
| `arena/ab1896cc-arion` | Agent 24 (Memory poisoning) | *None* | `82b667379ae7` | `77dad38ed0` | `+2 / -0` | 3 | `+2,564/-0` | `2026-12-04T11:05:35Z` | Moved since R3 (`44e5993a` -> `82b66737`) |
| `arena/c1c7c4b5-arion` | Agent 22 (Verification) | *None* | `5a2714b6a62e` | `77dad38ed0` | `+2 / -0` | 7 | `+3,537/-0` | `2026-12-04T11:33:16Z` | Moved since R3 (`f62d4eb0` -> `5a2714b6`) |
| `coordination/30-agent-work-orders-2026-12-05` | Coordinator work orders (NEW) | *None* | `621d3e6eb074` | `77dad38ed0` | `+1 / -0` | 1 | `+379/-0` | `2026-12-05T02:18:16Z` | **NEW** (`12-05T02:18:16Z`) |

- **3 historical squash-merged branches (Aug 2026; false `ahead=1`, safe archive candidates):** `arena/01a01392-arion` (`329ea56f7a43`, PR `#5`), `arena/01a015a8-arion` (`d76d2ce6e7a5`, PR `#6`), `arena/01a01902-arion` (`1528cbad48f7`, PR `#7`).
- **14 historical merged branches (`ahead=0`):** `019fe578`, `01a00a1d`, `01a01327`, `01a0137d`, `01a01a16`, `01a02e85`, `01a03c0e`, `01a04d3d`, `01a05249`, `01a06d35`, `01a07111`, `01a08189`, `01a09aaa`, `82c68d7f` (PR `#21`).
- **Open issues (8 total, unchanged):** `#17`, `#19`, `#20` (charter), `#18` *(stale open post-PR `#21`)*, `#22` (primary release gate), `#23` & `#24` *(duplicate title)*, `#26` (north star).

### 6.2 Open Pull Requests — Full SHA & Merge-Base Table (7 Open PRs)

| PR | State / Mergeable | Draft | Head Branch | Full Head SHA | PR Reported `base.sha` | True Git Merge Base | Commits | Files | Diff (`+/-`) | Updated (UTC) |
|---:|---|:---:|---|---|---|---|---:|---:|---:|---|
| **#31** | `OPEN` / `dirty` | Yes | `arena/37d122c8-arion` | `baa315b885c34e282ea4e8e450498d5459d59db6` | `77dad38ed05e` | `8e490eff8faf` | 7 | 69 | `+11,740/-106` | `2026-12-04T12:16:53Z` |
| **#30** | `OPEN` / `dirty` | No | `arena/851b650e-arion` | `3309d2cc4eb3da5e045891b411a125542179762c` | `8e490eff8faf` | `8e490eff8faf` | 49 | 123 | `+25,570/-168` | `2026-12-04T12:16:47Z` |
| **#29** | `OPEN` / `clean` | No | `arena/9ec54f5d-arion` | `39ade732dfe3bc19b5dd3a538078ff7435a758a9` | `8e490eff8faf` | `8e490eff8faf` | 7 | 34 | `+9,527/-5` | `2026-12-04T11:07:23Z` |
| **#28** | `OPEN` / `clean` | No | `arena/39a8d010-arion` | `0ffa517903e8a66198aaf5573c4c0c0cbcc36963` | `77dad38ed05e` | `77dad38ed05e` | 8 | 19 | `+7,625/-0` | `2026-12-04T11:02:32Z` |
| **#27** | `OPEN` / `dirty` | No | `arena/54b03334-arion` | `563f7f4dafaf32440b96c56f54711c63b39ef10d` | `8e490eff8faf` | `8e490eff8faf` | 24 | 41 | `+7,353/-50` | `2026-11-16T04:50:32Z` |
| **#25** | `OPEN` / `dirty` | No | `arena/8f47cc1a-arion` | `7c3bce901ac84005e3a3b382fb7072da643a71ca` | `8e490eff8faf` | `8e490eff8faf` | 23 | 39 | `+7,308/-50` | `2026-11-16T04:50:30Z` |
| **#16** | `OPEN` / `clean` | Yes | `project/2026-10-31-charter-roadmap` | `9909988c45c4603d7543e4eaa3aa427d5e837ef1` | `8e490eff8faf` | `8e490eff8faf` | 4 | 4 | `+352/-5` | `2026-11-02T04:56:10Z` |

*(Note: PR `#31` displays `base.sha = 77dad38ed05e` in GitHub's PR object because it targets current `main`, but its actual Git merge base is `8e490eff8faf` — 3 commits behind `main`.)*

### 6.3 Exact Pairwise `git merge-file -p` Conflict Matrix (Base = `8e490eff8faf`)

*(Branches `PR#28`, `A12`, `A4`, `A19`, `A22`, `A24`, and `coordination/` have **0 overlapping files** with every other branch. `A27` overlaps **only** stale `PR#27`. `PR#25` omitted as strict ancestor of `PR#30`.)*

| Branch Pair | Common Files | Identical Blobs | Clean Auto-Merges (`rc=0`) | Textual Conflicts (`rc!=0`) | Conflict Hunks | Conflicting Paths (Hunks) | Clean Auto-Merged Paths *(check §6.4 for semantic conflicts)* |
|---|---:|---:|---:|---:|---:|---|---|
| `A3 x A10` | 17 | 0 | 3 | **14** | **48** | `arion/capabilities/registry.py` (1h), `arion/cognition/deriver.py` (2h), `arion/cognition/models.py` (1h), `arion/cognition/progress.py` (1h), `arion/intelligence/planner.py` (1h), `arion/memory/guidance.py` (6h), `arion/memory/lifecycle.py` (2h), `arion/memory/reflector.py` (2h), `arion/orchestration/engine.py` (16h), `arion/state/models.py` (4h), `tests/test_checkpoint_retention.py` (1h), `tests/test_replanning.py` (6h), `tests/test_scheduler_restart.py` (3h), `tests/test_step_skipped.py` (2h) | `arion/memory/models.py`, `arion/observability/events.py`, `tests/test_verification_engine_authority.py` |
| `PR#30 x A10` | 17 | 0 | 5 | **12** | **27** | `arion/capabilities/http.py` (1h), `arion/cognition/progress.py` (1h), `arion/intelligence/model_planner.py` (1h), `arion/intelligence/planner.py` (1h), `arion/memory/guidance.py` (7h), `arion/memory/lifecycle.py` (3h), `arion/memory/models.py` (1h), `arion/memory/reflector.py` (1h), `arion/orchestration/engine.py` (1h), `tests/test_checkpoint_retention.py` (2h), `tests/test_replanning.py` (6h), `tests/test_scheduler_restart.py` (2h) | `arion/capabilities/registry.py`, `arion/cognition/deriver.py`, `arion/observability/events.py`, `arion/state/models.py`, `tests/test_step_skipped.py` |
| `PR#30 x A3` | 18 | 0 | 6 | **12** | **23** | `arion/capabilities/registry.py` (1h), `arion/cognition/deriver.py` (1h), `arion/cognition/progress.py` (1h), `arion/intelligence/planner.py` (1h), `arion/memory/guidance.py` (6h), `arion/memory/lifecycle.py` (1h), `arion/memory/reflector.py` (1h), `arion/orchestration/engine.py` (1h), `tests/test_checkpoint_retention.py` (2h), `tests/test_replanning.py` (5h), `tests/test_scheduler_restart.py` (2h), `tests/test_step_skipped.py` (1h) | `arion/capabilities/append.py`, `arion/capabilities/write.py`, `arion/memory/models.py`, `arion/observability/events.py`, `arion/state/models.py`, `tests/test_verification_authority.py` |
| `PR#30 x PR#31` | 19 | 4 | 4 | **11** | **29** | `arion/cognition/deriver.py` (1h), `arion/cognition/progress.py` (2h), `arion/memory/guidance.py` (2h), `arion/memory/lifecycle.py` (3h), `arion/memory/reflector.py` (1h), `arion/orchestration/engine.py` (4h), `scripts/audit_issue18_controls.py` (2h), `scripts/audit_issue18_repro.py` (5h), `tests/test_issue18_audit_regressions.py` (4h), `tests/test_replanning.py` (4h), `tests/test_step_skipped.py` (1h) | `arion/capabilities/http.py`, `arion/observability/events.py`, `arion/state/models.py`, `tests/test_checkpoint_retention.py` |
| `PR#31 x A10` | 14 | 0 | 4 | **10** | **23** | `arion/cognition/deriver.py` (2h), `arion/cognition/models.py` (1h), `arion/cognition/progress.py` (2h), `arion/memory/guidance.py` (2h), `arion/memory/lifecycle.py` (5h), `arion/memory/reflector.py` (1h), `arion/orchestration/engine.py` (2h), `arion/state/models.py` (2h), `tests/test_replanning.py` (5h), `tests/test_step_skipped.py` (1h) | `arion/capabilities/http.py`, `arion/observability/events.py`, `tests/test_checkpoint_retention.py`, `tests/test_task_lifecycle_fencing.py` |
| `PR#31 x A3` | 13 | 0 | 4 | **9** | **25** | `arion/cognition/deriver.py` (2h), `arion/cognition/models.py` (1h), `arion/memory/guidance.py` (3h), `arion/memory/lifecycle.py` (2h), `arion/memory/reflector.py` (1h), `arion/orchestration/engine.py` (2h), `arion/state/models.py` (2h), `tests/test_replanning.py` (5h), `tests/test_step_skipped.py` (7h) | `arion/cognition/progress.py`, `arion/cognition/state.py`, `arion/observability/events.py`, `tests/test_checkpoint_retention.py` |
| `PR#31 x PR#29` | 3 | 0 | 0 | **3** | **5** | `arion/memory/guidance.py` (1h), `arion/memory/reflector.py` (1h), `tests/test_false_success_regression.py` (3h) | *(none)* |
| `PR#31 x A8` | 2 | 0 | 0 | **2** | **5** | `arion/interfaces/cli.py` (4h), `arion/observability/events.py` (1h) | *(none)* |
| `A10 x PR#29` | 2 | 0 | 0 | **2** | **2** | `arion/memory/guidance.py` (1h), `arion/memory/reflector.py` (1h) | *(none)* |
| `A27 x PR#27` | 2 | 0 | 0 | **2** | **2** | `.gitignore` (1h), `requirements-dev.lock` (1h) | *(none)* |
| `A3 x PR#29` | 2 | 0 | 0 | **2** | **2** | `arion/memory/guidance.py` (1h), `arion/memory/reflector.py` (1h) | *(none)* |
| `PR#29 x A8` | 1 | 0 | 0 | **1** | **1** | `docs/architecture.md` (1h) | *(none)* |
| `PR#30 x PR#29` | 2 | 0 | 1 | **1** | **1** | `arion/memory/guidance.py` (1h) | `arion/memory/reflector.py` |
| `A10 x A8` | 1 | 0 | 1 | **0** | **0** | *(none)* | `arion/observability/events.py` |
| `A3 x A8` | 1 | 0 | 1 | **0** | **0** | *(none)* | `arion/observability/events.py` |
| `PR#30 x A8` | 2 | 0 | 2 | **0** | **0** | *(none)* | `arion/observability/events.py`, `arion/state/store.py` |
| `PR#31 x PR#16` | 1 | 0 | 1 | **0** | **0** | *(none)* | `README.md` |

### 6.4 `main@77dad38ed05e` vs Branch Add/Add Collisions (PR `#21` Issue-18 Audit Assets)

| File (merged via PR `#21` on `main@77dad38`) | `main` Blob (Lines) | PR `#30` (`3309d2cc`) | PR `#31` (`baa315b8`) | PR `#25` (`7c3bce90`) | PR `#27` (`563f7f4d`) |
|---|---|---|---|---|---|
| `docs/agent_reports/ARENA_ISSUE_18_AUDIT.md` | `7b73448c` (298L) | IDENTICAL | IDENTICAL | IDENTICAL | IDENTICAL |
| `docs/agent_reports/evidence/issue18-controls.json` | `1dd07b54` (38L) | IDENTICAL | IDENTICAL | IDENTICAL | IDENTICAL |
| `docs/agent_reports/evidence/issue18-final-summary.txt` | `4f0cf501` (6L) | IDENTICAL | IDENTICAL | IDENTICAL | IDENTICAL |
| `docs/agent_reports/evidence/issue18-probes.json` | `7a3be900` (144L) | IDENTICAL | IDENTICAL | IDENTICAL | IDENTICAL |
| `scripts/audit_issue18_controls.py` | `edd8b576` (130L) | **ADD/ADD CONFLICT (`2h`)** `cde62305` (138L) | IDENTICAL `edd8b576` | IDENTICAL | IDENTICAL |
| `scripts/audit_issue18_repro.py` | `c30d31de` (534L) | **ADD/ADD CONFLICT (`4h`)** `954a403a` (559L) | **ADD/ADD CONFLICT (`1h`)** `beb2f757` (544L) | IDENTICAL | IDENTICAL |
| `tests/test_issue18_audit_regressions.py` | `561469cc` (78L) | **ADD/ADD CONFLICT (`3h`)** `92579131` (106L) | **ADD/ADD CONFLICT (`5h`)** `f8c7588d` (97L) | **ADD/ADD CONFLICT (`4h`)** `f9ef4c1c` (101L) | **ADD/ADD CONFLICT (`4h`)** `f9ef4c1c` (101L) |

### 6.5 Semantic Conflicts That Git Silently Auto-Merges (`rc = 0`)

| File | Branch Pair(s) (`rc = 0`) | Why Git Auto-Merges Cleanly | Actual Runtime / Architectural Conflict |
|---|---|---|---|
| `arion/state/models.py` | `PR#30 × A3`, `PR#30 × PR#31`, `PR#30 × A10` | `#30` only changes L91 comment; `A3` makes the **exact same** L91 comment edit + adds classes at L87/L165 | Mixes `#30`'s `TaskStatus`/`GoalStatus` with `A3`'s `StepOutcome`/`TaskOutcome` (`PlanStep.outcome: str \| None`) or `A10`'s 7-value `StepStatus`. |
| `arion/capabilities/write.py` & `append.py` | `PR#30 × A3` | `#30` edits execution/durability paths; `A3` inserts `trusted_verification=(...)` into `CapabilitySpec(...)` | **Cross-file `TypeError` risk** if merged without `A3`'s `registry.py` `CapabilitySpec` field definition. |
| `arion/capabilities/http.py` | `PR#30 × PR#31` | `#30` edits L212 (`default_verification`) & L253 (redirect authorizer); `#31` appends L254/L269 (`"ok": successful_status`) | **Dual HTTP-2xx verification authorities** (`http_status_ok` registry policy vs capability-declared `ok` boolean). |
| `arion/memory/reflector.py` | `PR#30 × PR#29` | `#30` edits L16/56/84; `#29` inserts at L68 | **Two competing episode-outcome reflection guards** executing sequentially in the same method. |
| `arion/observability/events.py` | `A3 × A10`, `PR#30 × PR#31`, `PR#30 × A8`, `A3 × A8`, `A10 × A8` | Disjoint insertion points inside event-kind tuple/set | **`A3 × A10` duplicates `"belief.superseded"`**; `#30 × #31` pulls 22 unrelated `initiative.*`/`identity.*` events; `#30 × A8` pulls 32 `maintenance.*` events. |
| `arion/state/store.py` | `PR#30 × A8` | `#30` adds `mutation_intents` schema + `PRAGMA synchronous=FULL`; `A8` appends `recent_audit_events()` | Scope leakage: pulls maintenance query API into reliability candidate. |
| `tests/test_checkpoint_retention.py` | `PR#30 × PR#31` | Disjoint hunk offsets | Different checkpoint assumptions (`#30` F10 intent store vs `#31` dispatch record). |
| `README.md` | `PR#31 × PR#16` | Disjoint sections | Links unrelated subsystems (`initiative/`/`identity/`) alongside charter roadmap. |
| `ARION_ROUND_3_MASTER_STATUS.md` | `PR#30` vs `PR#31` | **Different paths** (`docs/agent_reports/...` vs repo root) | Two contradictory "master status" documents exist simultaneously. |

### 6.6 All 38 Divergent-Blob Overlapping Files Across 17 Active Branches

*(Total unique files touched across 17 active branches: **525**; shared by ≥2 branches: **64** — **38 divergent blobs** below + **26 identical lineage blobs** shared only within PR `#25`/`#27`/`#30`/`#31`. Note: for no-PR branch `A3`, GitHub's `/compare` API omits patch line stats (`+0/-0`) on 6 tail test files due to total-diff truncation; all blob SHA hashes and `git merge-file` checks use full raw blobs and are exact.)*

| File | Branches | Distinct Blobs | Branch Diffs & Blob Prefixes |
|---|---:|---:|---|
| `.gitignore` | 2 | 2 | `PR#27` (M `+1/-0` `5fd47e7`), `A27` (M `+2/-0` `b058ac4`) |
| `README.md` | 2 | 2 | `PR#31` (M `+9/-0` `224fcd6`), `PR#16` (M `+19/-5` `a0f0152`) |
| `arion/capabilities/append.py` | 4 | 2 | `PR#27` (M `+64/-7` `37b4249`), `PR#30` (M `+64/-7` `37b4249`), `PR#25` (M `+64/-7` `37b4249`), `A3` (M `+4/-0` `de6fa7b`) |
| `arion/capabilities/dirfs.py` | 3 | 2 | `PR#27` (A `+675/-0` `6d757d3`), `PR#30` (A `+838/-0` `f94c6f6`), `PR#25` (A `+675/-0` `6d757d3`) |
| `arion/capabilities/filesystem.py` | 3 | 2 | `PR#27` (M `+26/-1` `9d53e0d`), `PR#30` (M `+179/-14` `37b61e8`), `PR#25` (M `+26/-1` `9d53e0d`) |
| `arion/capabilities/git.py` | 3 | 2 | `PR#27` (M `+358/-21` `bf3c545`), `PR#30` (M `+363/-21` `5bf1a71`), `PR#25` (M `+358/-21` `bf3c545`) |
| `arion/capabilities/http.py` | 3 | 3 | `PR#31` (M `+9/-0` `18f15e4`), `PR#30` (M `+18/-1` `3ce2518`), `A10` (M `+11/-0` `8681944`) |
| `arion/capabilities/registry.py` | 3 | 3 | `PR#30` (M `+109/-1` `51fc8b3`), `A3` (M `+24/-0` `dfa8837`), `A10` (M `+8/-0` `da1098c`) |
| `arion/capabilities/search.py` | 3 | 2 | `PR#27` (M `+32/-1` `2412896`), `PR#30` (M `+42/-1` `ee2ee46`), `PR#25` (M `+32/-1` `2412896`) |
| `arion/capabilities/write.py` | 4 | 2 | `PR#27` (M `+108/-14` `02af27f`), `PR#30` (M `+108/-14` `02af27f`), `PR#25` (M `+108/-14` `02af27f`), `A3` (M `+6/-0` `53fa53e`) |
| `arion/cognition/deriver.py` | 4 | 4 | `PR#31` (M `+148/-33` `f937526`), `PR#30` (M `+8/-0` `6d512b3`), `A3` (M `+33/-8` `c1e3183`), `A10` (M `+57/-3` `9738e5a`) |
| `arion/cognition/models.py` | 3 | 3 | `PR#31` (M `+5/-1` `ea6c25f`), `A3` (M `+11/-2` `bacfc55`), `A10` (M `+5/-1` `24c7a57`) |
| `arion/cognition/progress.py` | 4 | 4 | `PR#31` (M `+56/-4` `7df93a5`), `PR#30` (M `+79/-4` `77b1526`), `A3` (M `+22/-3` `f0a89c6`), `A10` (M `+33/-8` `8290eb4`) |
| `arion/cognition/state.py` | 2 | 2 | `PR#31` (M `+35/-0` `c1e7c96`), `A3` (M `+36/-1` `9770ecc`) |
| `arion/intelligence/model_planner.py` | 2 | 2 | `PR#30` (M `+13/-1` `988b7b9`), `A10` (M `+3/-0` `6c01930`) |
| `arion/intelligence/planner.py` | 3 | 3 | `PR#30` (M `+186/-1` `526d08d`), `A3` (M `+2/-0` `324dc1a`), `A10` (M `+48/-3` `5a94e35`) |
| `arion/interfaces/cli.py` | 2 | 2 | `A8` (M `+346/-5` `1218d3f`), `PR#31` (M `+180/-0` `5a19e84`) |
| `arion/memory/guidance.py` | 5 | 5 | `PR#31` (M `+130/-3` `ec43dab`), `PR#30` (M `+51/-7` `e365abf`), `PR#29` (M `+12/-1` `92b6b04`), `A3` (M `+101/-9` `1407f74`), `A10` (M `+114/-17` `47235ef`) |
| `arion/memory/lifecycle.py` | 4 | 4 | `PR#31` (M `+87/-14` `9da7107`), `PR#30` (M `+56/-10` `1133c1b`), `A3` (M `+116/-0` `8d2431b`), `A10` (M `+68/-9` `5aeb55a`) |
| `arion/memory/models.py` | 3 | 3 | `PR#30` (M `+6/-0` `71fc289`), `A3` (M `+10/-0` `7a2cca9`), `A10` (M `+127/-3` `b7834a1`) |
| `arion/memory/reflector.py` | 5 | 5 | `PR#31` (M `+49/-8` `6ff32a6`), `PR#30` (M `+27/-9` `8f7664f`), `PR#29` (M `+37/-4` `d3c20b9`), `A3` (M `+45/-5` `f12cf41`), `A10` (M `+25/-5` `3481de5`) |
| `arion/observability/events.py` | 5 | 5 | `A8` (M `+32/-0` `8f53a3f`), `PR#31` (M `+23/-0` `d560bce`), `PR#30` (M `+1/-0` `b704011`), `A3` (M `+8/-0` `c832c0d`), `A10` (M `+3/-0` `d2da2f8`) |
| `arion/orchestration/engine.py` | 6 | 5 | `PR#31` (M `+253/-19` `6087020`), `PR#27` (M `+419/-1` `6789c90`), `PR#30` (M `+636/-7` `45121db`), `PR#25` (M `+419/-1` `6789c90`), `A3` (M `+397/-38` `96075e3`), `A10` (M `+502/-43` `0e6e439`) |
| `arion/state/models.py` | 4 | 4 | `PR#31` (M `+11/-0` `73e853e`), `PR#30` (M `+1/-1` `3527cb8`), `A3` (M `+77/-2` `6553700`), `A10` (M `+93/-1` `5a26015`) |
| `arion/state/store.py` | 4 | 2 | `A8` (M `+28/-0` `ce5fe10`), `PR#27` (M `+190/-0` `253ca96`), `PR#30` (M `+190/-0` `253ca96`), `PR#25` (M `+190/-0` `253ca96`) |
| `docs/architecture.md` | 2 | 2 | `A8` (M `+28/-0` `1282d0c`), `PR#29` (M `+41/-0` `dfecdf3`) |
| `requirements-dev.lock` | 2 | 2 | `PR#27` (A `+44/-0` `2dceeb5`), `A27` (A `+45/-0` `c8738a0`) |
| `scripts/audit_issue18_controls.py` | 4 | 2 | `PR#31` (A `+130/-0` `edd8b57`), `PR#27` (A `+130/-0` `edd8b57`), `PR#30` (A `+138/-0` `cde6230`), `PR#25` (A `+130/-0` `edd8b57`) |
| `scripts/audit_issue18_repro.py` | 4 | 3 | `PR#31` (A `+544/-0` `beb2f75`), `PR#27` (A `+534/-0` `c30d31d`), `PR#30` (A `+559/-0` `954a403`), `PR#25` (A `+534/-0` `c30d31d`) |
| `tests/test_checkpoint_retention.py` | 6 | 4 | `PR#31` (M `+6/-1` `834534a`), `PR#27` (M `+41/-2` `c99ded8`), `PR#30` (M `+41/-2` `c99ded8`), `PR#25` (M `+41/-2` `c99ded8`), `A3` (M `+0/-0` `31df2ae`), `A10` (M `+13/-4` `468b7f9`) |
| `tests/test_false_success_regression.py` | 2 | 2 | `PR#31` (A `+267/-0` `58e9ce8`), `PR#29` (A `+327/-0` `d3f63be`) |
| `tests/test_issue18_audit_regressions.py` | 4 | 3 | `PR#31` (A `+97/-0` `f8c7588`), `PR#27` (A `+101/-0` `f9ef4c1`), `PR#30` (A `+106/-0` `9257913`), `PR#25` (A `+101/-0` `f9ef4c1`) |
| `tests/test_replanning.py` | 4 | 4 | `PR#31` (M `+28/-10` `5d2eb20`), `PR#30` (M `+29/-12` `4371d42`), `A3` (M `+0/-0` `31ff483`), `A10` (M `+26/-18` `20e1c4f`) |
| `tests/test_scheduler_restart.py` | 5 | 3 | `PR#27` (M `+27/-3` `2cb29ab`), `PR#30` (M `+27/-3` `2cb29ab`), `PR#25` (M `+27/-3` `2cb29ab`), `A3` (M `+0/-0` `3cafc30`), `A10` (M `+13/-8` `96f4834`) |
| `tests/test_step_skipped.py` | 4 | 4 | `PR#31` (M `+34/-11` `4d644ce`), `PR#30` (M `+10/-1` `aa40161`), `A3` (M `+0/-0` `516d1ee`), `A10` (M `+31/-6` `26e8193`) |
| `tests/test_task_lifecycle_fencing.py` | 2 | 2 | `PR#31` (M `+4/-1` `7ae55fc`), `A10` (M `+12/-4` `343206e`) |
| `tests/test_verification_authority.py` | 2 | 2 | `PR#30` (M `+28/-1` `0eaed7c`), `A3` (M `+0/-0` `1d2e783`) |
| `tests/test_verification_engine_authority.py` | 2 | 2 | `A3` (M `+0/-0` `251f641`), `A10` (M `+2/-1` `f9c8e23`) |

**26 identical-blob lineage files:**
`arion/state/intents.py`, `docs/adr/ADR-010-execution-semantics.md`, `docs/adr/ADR-019-write-capability-and-approval-expiry.md`, `docs/adr/ADR-020-append-and-mutation-recovery.md`, `docs/adr/ADR-026-cross-process-scheduler.md`, `docs/adr/ADR-064-in-doubt-mutation-fencing.md`, `docs/agent_reports/ARENA_ISSUE_18_AUDIT.md`, `docs/agent_reports/evidence/issue18-controls.json`, `docs/agent_reports/evidence/issue18-final-summary.txt`, `docs/agent_reports/evidence/issue18-probes.json`, `tests/test_generic_git_metadata_boundary.py`, `tests/test_git_meta_robustness.py`, `tests/test_git_metadata_containment.py`, `tests/test_git_metadata_read_substitution.py`, `tests/test_git_worktree_indirection.py`, `tests/test_journal_interface_adapters.py`, `tests/test_mutation_crash_integrity.py`, `tests/test_mutation_intent_interface.py`, `tests/test_mutation_recovery_invariant.py`, `tests/test_path_component_substitution.py`, `tests/test_recovery_ack_fresh_authorization.py`, `tests/test_root_anchoring.py`, `tests/test_sqlite_durability_contract.py`, `tests/test_staging_publish_interposition.py`, `tests/test_write_result_semantics.py`, `tests/test_write_tempfile_safety.py`

### 6.7 Reconciliation vs Existing `round3-conflict-matrix.txt` (PR `#30 @ 3309d2cc`)

| Item | Agent 1's `round3-conflict-matrix.txt` | Live Verification (`2026-12-05T02:25:50Z`) | Status |
|---|---|---|---|
| Shared pairwise conflict file lists | 12/12 `main` pairs + 13/13 cross-branch pairs | **Exact 100% file-list match** via `git merge-file -p` | Verified accurate |
| `PR#30` SHA cited | `0b00b32` | **`3309d2cc4eb3`** (`+1` Round 3 docs/tests commit) | **STALE SHA** *(0 new conflicts)* |
| `a10` SHA cited | `f52539d` | **`1b1f69132bab`** (`+1` Round 3 benchmarks commit) | **STALE SHA** *(0 new conflicts)* |
| `a4` SHA cited | `127f475` | **`acf486b3f65a`** (pushed `2026-12-05T02:24:06Z`) | **STALE SHA** *(0 new conflicts)* |
| `PR#29 × A8` | *Omitted* | **CONFLICT: `docs/architecture.md` (1 hunk)** | **MISSING CONFLICT** |
| `A27 × PR#27` | *Omitted* | **CONFLICT: `.gitignore` (1h), `requirements-dev.lock` (1h)** | **MISSING CONFLICT** |
| `A12 (0a4c9b4)`, `PR#16 × PR#31`, `A3 × A8`, `A10 × A8` | *Omitted* | `A12`: 0 overlaps; `PR#16 × PR#31`: `README.md` clean; `A3/A10 × A8`: `events.py` clean | **MISSING PAIRS** |

### 6.8 Central ADR Allocation Request *(For Agent 1 + Maintainer — NOT Unilaterally Assigned)*

`main@77dad38` contains **63 ADRs (`001–063`, zero gaps)**; `057–060` omit the `ADR-` prefix (leave untouched to avoid link churn).

| Requested Slot | Current Path on Branch | Branch / PR | Blob | Current Self-Claim / Status | Required Action |
|---|---|---|---|---|---|
| **`ADR-064`** | `docs/adr/ADR-064-in-doubt-mutation-fencing.md` | `#25`, `#27`, **`#30`** | `70d894c3` | Approved & implemented (`2026-11-11`) | **ALLOCATE `ADR-064`** (earliest by 22 days; F10 release-gate dependency). |
| **`ADR-065`** *(reserve)* | *(to be drafted on canonical candidate)* | Agent 1 + Agent 6 | — | *Reserved* | **Canonical Outcome Truth & Memory-Admission Contract** (reconciled `#30` + `A3` + `#31` dispatch/recovery). |
| **`DRAFT` → `ADR-066`** | `docs/adr/ADR-PENDING-resource-governor-budgeting.md` | **PR `#29`** (Agent 11) | `c8cfeb28` | Proposed *(already renamed off 064!)* | Keep unnumbered until post-freeze merge; update stale PR `#29` title & body. |
| **`DRAFT` → `ADR-067`** | `docs/adr/ADR-066-safe-self-improvement-boundary.md` | **PR `#28`** (Agent 9) | `105c0cd1` | **Unilateral `066` claim** (Proposed, design-only) | Rename to `DRAFT-safe-self-improvement-boundary.md` (or confirm `067` centrally); update stale PR `#28` title (`ADR-064`) & internal `"three branches"` note. |
| **`DRAFT` → `ADR-068`** | `docs/adr/ADR-064-autonomous-initiative.md` | **PR `#31`** (Agent 6) | `0f8375a0` | **COLLISION `064` + self-ratified "Approved"** | Keep out of reliability candidate; downgrade to `Proposed`, rename to `DRAFT-autonomous-initiative.md` in split PR. |
| **`DRAFT` → `ADR-069`** | `docs/adr/ADR-065-persistent-identity-continuity.md` | **PR `#31`** (Agent 7) | `e8832b46` | **Unapproved `065` + self-ratified "Approved"** | Keep out of reliability candidate; downgrade to `Proposed`, rename to `DRAFT-persistent-identity-continuity.md` in split PR. |
| **`DRAFT` → `ADR-070`** | `docs/adr/DRAFT-bounded-multi-agent-collaboration.md` | **`6e25153b`** (Agent 12) | `876e19c1` | Draft Proposal *(compliant)* | Keep `DRAFT-*` until post-freeze review. |
| **`DRAFT` → `ADR-071`** | *(none yet; `ADR-TBD` in `events.py` comments)* | **`0078b87a`** (Agent 8) | — | No ADR file yet | Author `DRAFT-self-maintenance-diagnostics.md` before post-freeze review. |

### 6.9 Stale Statements Requiring Correction Across Repository & PRs

| Location | Stale Statement | Actual Verified Fact (`2026-12-05T02:25:50Z`) |
|---|---|---|
| **PR `#30` body** | `"#29 zero file overlap"`, `"Do not merge #21 after this branch"`, `"three ADR-064 files"` | `#30 × #29` overlaps 2 files (`guidance.py` **1h conflict**, `reflector.py` semantic); PR `#21` is already merged (`77dad38`); **2** `ADR-064` filenames remain (`#30` vs `#31`). |
| **PR `#29` title & body** | `(ADR-064)` in title; `demo_adr064` references in body | Branch already renamed both to `ADR-PENDING-resource-governor-budgeting.md` and `scripts/demo_resource_governor.py`. |
| **PR `#28` title & ADR body** | `(ADR-064, design only)` in title; `"three branches then claimed 064"` inside `ADR-066` | File is now `ADR-066-safe-self-improvement-boundary.md` (unilateral); **four** branches originally claimed `064` (`#25/#27/#30`, `#28`, `#29`, `#31`). |
| **`PR#30:round3-conflict-matrix.txt`** | Cites `PR#30@0b00b32`, `a10@f52539d`, `a4@127f475`; omits `PR#29 × A8` & `A27 × PR#27` | Current heads: `3309d2cc`, `1b1f6913`, `acf486b3`; `PR#29 × A8` conflicts (`docs/architecture.md` 1h); `A27 × PR#27` conflicts (`.gitignore` 1h, `requirements-dev.lock` 1h). |
| **`docs/agent26-round3-integration-conflict-map.md`** *(preserved R3 report)* | 32 branches, 6 PRs, `arion/maintenance/` absent, 4-way `ADR-064`, `PR#30 × 37d122c8` = 7 conflicts (14h) | Superseded by this dated report: 35 branches, 7 PRs (+ `#31`), `arion/maintenance/` exists on `0078b87a`, 2-way `ADR-064`, `PR#30 × PR#31` = **11 conflicts (29h)**. |
| **GitHub Issue `#18` & `#24`** | `#18` still open; `#24` duplicates `#23` title | PR `#21` already landed issue `#18` audit; `#24` should be closed as duplicate of `#23` (owner action). |

### 6.10 File-by-File Resolution Table (Canonical Reliability Candidate)

| File / Path Family | Base Version to Keep | Exact Diff(s) to Reapply / Port | Do NOT Import |
|---|---|---|---|
| `docs/agent_reports/ARENA_ISSUE_18_AUDIT.md` + 3 `evidence/issue18-*` files | **`main@77dad38`** | None (byte-identical on `#30` and `#31`). | Duplicate add/add commit history. |
| `scripts/audit_issue18_controls.py` | **`main@77dad38`** (`edd8b576`) | Reapply **PR `#30`** delta (`+8L`: `tool_output_non_finite` F12 control). | — |
| `scripts/audit_issue18_repro.py` | **`main@77dad38`** (`c30d31de`) | Reapply **PR `#30`** deltas (F07 `target.exists()`, F08 `result or {}`, F11 `try: register()`, F12 `"content" in result`) **AND PR `#31`** delta (`PYTHONPATH=<repo_root>` on `_crash_child`, L350–365) + assert `child.returncode == 86`. | Leaving `PYTHONPATH` unset (silent false green!). |
| `tests/test_issue18_audit_regressions.py` | **`main@77dad38`** (`561469cc`) | Reapply **PR `#30`** `FIXED_GATES` structure (all 12 F01–F12 ordinary assertions; remove any `strict=True` xfail only once verified passing on candidate). | PR `#31`'s partial 3-gate `FIXED_GATES` list (drops F01/02/05–09/11/12). |
| `arion/state/models.py` & `arion/state/outcomes.py` | **PR `#30` rebased on `main`** | Reconcile & port **Agent 3**'s `outcomes.py` + `PlanStep.required: bool = True` + canonical verdict enum (Agent 6). | PR `#31`'s competing `arion/state/outcome.py` (singular); Agent 12's `canonical_contracts.py`. |
| `arion/memory/{guidance,reflector,lifecycle}.py` & `promotion.py` | **PR `#30` rebased on `main`** | Port **Agent 3**'s `promotion.py` semantics + **PR `#31`**'s legacy-episode positive-evidence revalidation (Agent 6). | **PR `#29`**'s `guidance.py` & `reflector.py` hunks; direct merge of `A3`/`A10`/`#31`. |
| `arion/orchestration/engine.py` | **PR `#30` rebased on `main`** | Port **PR `#31`**'s durable dispatch record & crash recovery on top of **PR `#30`**'s `MutationIntentStore` (fail closed on undeclared retry/idempotency!). | PR `#31`'s permissive retry defaults; direct merge of `#31`/`A3`/`A10`. |
| `arion/cognition/deriver.py` | **PR `#30` rebased on `main`** | Enforce denial provenance solely from authorization denial events (`permission.denied` / `approval.denied`). | PR `#31`'s text-derived denial inference. |
| `arion/observability/events.py` | **PR `#30` rebased on `main`** | Add **only** `"step.recovered"` (from PR `#31`) + reconciled outcome-truth events (`verification.unverifiable`, `mutation.in_doubt`, `task.outcome`, `planning.guidance.refused`, `belief.superseded` — once!). | 22 `initiative.*`/`identity.*` (`#31`); 32 `maintenance.*` (`A8`). |
| `arion/capabilities/{http,write,append,registry}.py` | **PR `#30` rebased on `main`** | Preserve PR `#30`'s F04 `http_status_ok`, F05/F06/F08/F10/F11; if porting `trusted_verification`, update `CapabilitySpec` in `registry.py` together. | Stacking dual HTTP 2xx gates blindly (`http.py`). |
| `arion/interfaces/cli.py` | **`main@77dad38`** | None for reliability candidate. | Both `#31` (`+180L` identity/initiative) and `A8` (`+346/-5L` maintenance). |
| `arion/state/store.py` | **PR `#30` rebased on `main`** | Keep `mutation_intents` + `PRAGMA synchronous=FULL` + add durable dispatch record migration if stored in SQLite. | `A8`'s `recent_audit_events()`; `PR#31`'s separate `arion/identity/store.py` `schema_migrations`. |
| `tests/test_false_success_regression.py` | *Neither directly* | Deduplicate & fold unique assertions into canonical suite. | Keeping either colliding copy in `#31` or `#29`. |
| `.gitignore`, `requirements-dev.lock`, `docs/ci/ci.yml`, `scripts/ci_*.py` | **Agent 27 (`d5a28be7`)** | Cherry-pick / rebase Agent 27's branch onto `main@77dad38`; owner pushes `.github/workflows/ci.yml`. | Stale **PR `#27`** (`54b03334`). |
| `arion/{initiative,identity,resource,maintenance,collaboration}/` | **Keep OFF reliability candidate** | Defer all 5 packages to separate post-freeze PRs. | Bundling any into reliability candidate. |
| `ARION_ROUND_3_MASTER_STATUS.md` (root on `#31`) | **Do not merge root copy** | Keep single canonical status file owned by Agent 1 under `docs/coordination/` or `docs/agent_reports/`. | Two competing master status files. |

### 6.11 Branch Disposition Summary
- **Canonical base (rebase onto `main@77dad38`):** **PR `#30`** (`arena/851b650e-arion @ 3309d2cc4eb3`).
- **Port selectively as requirements (DO NOT merge branch):** **PR `#31`** (`baa315b885c3` — dispatch record, `step.recovered`, legacy revalidation, `PYTHONPATH` fix in `audit_issue18_repro.py`); **Agent 3** (`f10fda73f2b9` — `outcomes.py` + `promotion.py` semantic contract); **Agent 10** (`1b1f69132bab` — consider `bootstrap.py` `memory=False` `GoalManager` fix & read-back verification concept).
- **Superseded (owner closes after canonical/CI lands):** **PR `#25`** (`7c3bce901ac8`, contained in `#30`); **PR `#27`** (`563f7f4dafaf`, superseded by Agent 27 `d5a28be7`).
- **Adopt for CI lane (independent of feature freeze):** **Agent 27** (`arena/d5a28be7-arion @ 5d0067f5b0ab`, clean on `main@77dad38`, 0 overlap with `#30`).
- **Deferred post-freeze (strip/rename first):** **PR `#29`** (strip `guidance.py`, `reflector.py`, `test_false_success_regression.py`; fix title), **PR `#28`** (rename `ADR-066` → `DRAFT-*` or confirm allocation; fix title), **PR `#16`** (refresh charter), **Agent 8** (`0078b87a`, `arion/maintenance/`), **Agent 12** (`6e25153b`, `arion/collaboration/`), split **`initiative/`** & **`identity/`** out of `37d122c8`.
- **Read-only audit/gate sources (0 overlaps):** **Agent 4** (`acf486b3f65a`), **Agent 19** (`fcaae32320cf`), **Agent 22** (`5a2714b6a62e`), **Agent 24** (`82b667379ae7`).

---

## 7. Risk
- **CRITICAL — Silent false green in `audit_issue18_repro.py` (`F10`):** Merging `main` or `PR #30`'s version without `PR #31`'s `PYTHONPATH` propagation (and explicit `returncode == 86` assertion) can pass the crash probe via `ModuleNotFoundError` whenever `arion` is not editable-installed into `sys.executable`.
- **CRITICAL — Merging `PR #31`, `A3`, or `A10` directly into `main`:** Drops **all F01–F12 security fixes** (unless based on PR `#30`) and triggers **9–14 multi-hunk conflicts** plus silent semantic inversions (`rc = 0` in `models.py`, `write.py`/`append.py`, `http.py`, `reflector.py`, `events.py`).
- **HIGH — Zero GitHub Actions CI (`total_count: 0`):** Every test result across all 35 branches is local-only and unverified in CI.
- **MEDIUM — ADR number drift & unilateral numeric claims:** `PR #28` already claimed `ADR-066` unilaterally while `PR #31` still holds `ADR-064` & `ADR-065`; without central `DRAFT-*` enforcement, post-freeze merges will create duplicate/conflicting ADR histories.

---

## 8. Recommended Action
1. **Smallest safe integration base:** Agent 1 directs creation of a clean canonical candidate branch starting from `main@77dad38ed05e` + rebased **PR `#30@3309d2cc4eb3`**, keeping `main`'s 7 issue-18 audit files as base and reapplying **both** PR `#30`'s probe/control deltas **and** PR `#31`'s `PYTHONPATH` `_crash_child` fix (plus strict `returncode == 86` check).
2. **Single production writer (Agent 6):** Selectively port reconciled `outcomes.py`/`promotion.py` semantics (`A3`) and durable dispatch record / `step.recovered` / legacy revalidation (`PR #31`) onto that base. **Do not git-merge `PR #31`, `A3`, `A10`, `A8`, `A12`, or `PR #29` into the candidate.**
3. **CI lane first (Owner + Agent 27):** Adopt `arena/d5a28be7-arion @ 5d0067f5b0ab` (0 overlap with `#30`) and have the repository owner add `.github/workflows/ci.yml` with `workflows` token scope.
4. **Central ADR registry:** Agent 1 + owner ratify `ADR-064..071` (§6.8) and require `DRAFT-*` on all unmerged proposals.

---

## 9. Integration
- **Files Agent 6 must touch on canonical candidate** (`main@77dad38` + rebased `PR #30`):
  - `scripts/audit_issue18_controls.py`, `scripts/audit_issue18_repro.py`, `tests/test_issue18_audit_regressions.py`
  - `arion/state/models.py`, `arion/state/outcomes.py` *(new, reconciled from `A3`)*, `arion/state/store.py`
  - `arion/orchestration/engine.py`, `arion/observability/events.py`
  - `arion/memory/{guidance,reflector,lifecycle}.py`, `arion/memory/promotion.py` *(new, reconciled from `A3`)*
  - `arion/cognition/{deriver,progress,models,state}.py`
  - `arion/capabilities/{http,write,append,registry}.py` *(only where reconciled with `trusted_verification` / F04)*
  - `arion/bootstrap.py` *(if adopting `memory=False` `GoalManager` decoupling)*
- **Files Agent 6 must NOT touch / import:** `arion/interfaces/cli.py`, `arion/state/outcome.py` (singular), `arion/{initiative,identity,resource,maintenance,collaboration}/`, `docs/architecture.md`, `tests/test_false_success_regression.py`.
- **Safe to port directly?** **NO** full branch is safe to blind-merge; **YES** selective file-by-file porting per §6.10 is clean and disjoint (`0` overlaps across `C(11, 2) = 55` pairs of the stripped branch set).

---

## 10. Limitations
- **Snapshot point-in-time:** Live remote state frozen at `2026-12-05T02:25:50Z` (`2026-12-05`); other agents are actively pushing (e.g., Agent 4 pushed 6 minutes after work orders).
- **No `pytest` in sandbox:** Code execution/regression tests were **not run** locally; this is a static/Git-blob/3-way-merge conflict analysis.
- **Shallow clone:** Could not run local `git merge-tree --write-tree` across non-`main` branches; mitigated by fetching exact remote Git blobs via `gh api` and executing real `git merge-file -p` (`git 2.39.5`), verified 100% consistent with Agent 1's `git merge-tree` file lists.
- **Read-only permission/role boundary:** No refs modified, no PRs closed/merged, no remote push executed.

---

## 11. Verdict
- **Report artifact (`agent-26-branch-file-adr-conflicts.md`):** **`RETAIN`** (incorporate into Agent 1's shared conflict/ADR register).
- **Per-branch verdicts:**
  - `PR #30` (`3309d2cc4eb3`): **`PORT PATCH`** *(canonical base after rebasing onto `main@77dad38` and resolving 3 audit files + adding `PYTHONPATH` fix; not merge-ready as-is)*
  - `PR #31` (`baa315b885c3`): **`PORT AS REQUIREMENT`** *(dispatch record, `step.recovered`, legacy revalidation, `audit_issue18_repro.py` `PYTHONPATH` fix only; reject direct merge)*
  - `Agent 3` (`f10fda73f2b9`): **`PORT AS REQUIREMENT`** *(`outcomes.py` + `promotion.py` semantic contract reconciled with `#30`; reject direct merge)*
  - `Agent 10` (`1b1f69132bab`): **`PORT AS REQUIREMENT`** *(review `bootstrap.py` `GoalManager` fix & read-back concept only; reject direct merge)*
  - `Agent 27` (`5d0067f5b0ab`): **`RETAIN`** *(ready CI lane replacement; blocked on owner pushing `.github/workflows/ci.yml`)*
  - `PR #25` (`7c3bce901ac8`) & `PR #27` (`563f7f4dafaf`): **`REJECT`** *(superseded — `#25` inside `#30`, `#27` superseded by Agent 27)*
  - `PR #29` (`39ade732dfe3`), `PR #28` (`0ffa517903e8`), `PR #16` (`9909988c45c4`), `Agent 8` (`cbd98b0d6bf4`), `Agent 12` (`0a4c9b42e16c`): **`DEFER`** *(post-freeze after stripping overlapping memory files / renaming ADRs)*

---

## 12. Dated Refresh & Line-Level Conflict Anatomy Addendum (`2026-12-05T02:35:11Z`)

*Added per Operating Rule 11 (earlier §1–§11 snapshot from `2026-12-05T02:25:50Z` preserved intact above).*

### 12.1 Live Ref Movements (`02:25:50Z` → `02:35:11Z`)
- **Totals unchanged:** **35** remote branches, **7** open PRs, **8** open issues, **0** GitHub Actions runs (`main`, PR `#30`, PR `#31`, PR `#29`, PR `#28`, PR `#27`, PR `#25`, PR `#16`, Agent 3, Agent 8, Agent 10, Agent 12, and Agent 27 unchanged).
- **2 branches pushed new commits (both read-only / test-only; zero new file overlaps):**
  1. **`arena/10181e62-arion` (Agent 19):** `fcaae32320cf` → **`bc4c3a7bb098`** (`+1/-0`, `2026-12-05T02:33:03Z`) — adds `docs/coordination/agent-reports/agent-19-safety-oversight.md` (`+477/-0`).
  2. **`arena/774aeba4-arion` (Agent 4):** `acf486b3f65a` → **`3b05522bd915`** (`+1/-0`, `2026-12-05T02:33:38Z`) — updates `docs/coordination/agent-reports/agent-04-memory-persistence-review.md` (`+4/-2`) and `tests/test_agent4_round3_memory_corruption.py` (`+74/-1`; `R3-M07` cross-batch correction gate).

### 12.2 Line-Level Conflict Hunk Anatomy (`git merge-file -p`, Base = `8e490eff8faf`)

| File | Pair | `rc` / Hunks | Exact Merged Line Ranges & Competing Constructs |
|---|---|---:|---|
| `arion/memory/guidance.py` | `PR#30 × PR#31` | `2` / **2h** | H1 `L258–285` (9L vs 16L): `avoid` gate (`skipped`/unestablished vs Round 2.2 memory-promotion failure rule). H2 `L311–341` (5L vs 23L): defence-in-depth vs central false-success guard. |
| `arion/memory/guidance.py` | `PR#30 × PR#29` | `1` / **1h** | H1 `L251–269` (7L vs 9L): `#30` defence-in-depth vs `#29` Round-1 `FALSE-SUCCESS GUARD`. |
| `arion/memory/guidance.py` | `PR#30 × A3` | `6` / **6h** | H1 `L238–277` (`avoid` target execution), H2 `L296–312` (`promotion` P1 `"completed"` guard), H3 `L408–428` (no-substitution docstring), H4 `L477–501` (`_goal_names_resource` vs `goal_named_hard`), H5 `L514–518` & H6 `L538–542` (`goal_named` vs `goal_named_hard`). |
| `arion/memory/reflector.py` | `PR#30 × PR#31` | `1` / **1h** | H1 `L115–147` (12L vs 18L): `if failed and not executed_failures:` vs `categories = {f.get("category") ...}`. |
| `arion/memory/reflector.py` | `PR#30 × PR#29` | `0` / **0h** | **Silent auto-merge** — `#30` edits `L16/56/84`, `#29` edits `L68` (two competing reflection guards). |
| `arion/memory/reflector.py` | `PR#30 × A3` | `1` / **1h** | H1 `L16–23` (2L vs 3L): `NON_EXECUTION_*` import mismatch (`arion.memory.models`). |
| `arion/orchestration/engine.py` | `PR#30 × PR#31` | `4` / **4h** | H1 `L463–631` (35L vs 131L: `_fail_task_unreadable_journal` vs dispatch helpers), H2 `L3549–3563` (6L vs 6L: F10 journaled intent vs `R22-C08` `RUNNING` step recovery), H3 `L5598–5664` (46L vs 18L: `mutating and not spec.retry_safe` vs durable dispatch record), H4 `L5669–5675` (1L vs 3L: event detail dict). |
| `arion/orchestration/engine.py` | `PR#30 × A3` | `1` / **1h** | H1 `L3746–3752` (2L vs 2L): `_fence_task_on_in_doubt_mutation(task)` vs `_fence_in_doubt_mutations(task)`. |
| `arion/interfaces/cli.py` | `PR#31 × A8` | `4` / **4h** | H1 `L330–443` (subparsers: `initiative` vs `maintenance`), H2 `L455–459` (`db_initiative` vs `db_maintenance`), H3 `L539–547` (`elif args.command ==`), H4 `L552–945` (`_initiative_command` 131L vs `_maintenance_command` 260L). |
| `arion/observability/events.py` | `PR#31 × A8` | `1` / **1h** | H1 `L136–192` (22L `initiative.*` vs 32L `maintenance.*` appended at identical end-of-tuple site). |
| `docs/architecture.md` | `PR#29 × A8` | `1` / **1h** | H1 `L1708–1775` (38L `## Resource governor` vs 27L `## Self-maintenance and diagnostics` appended at EOF). |
| `tests/test_false_success_regression.py` | `PR#31 × PR#29` | `3` / **3h** | Entirely distinct test suites sharing one filename (`PR#31`: 6 test functions; `PR#29`: 9 test functions; 0 shared function names; file does **not** exist on `main@77dad38`). |

### 12.3 Additional Inaccuracies Found in Coordination Docs (`PR #30` & `PR #31`)

1. **`[CONFIRMED]` `PR#30:docs/agent_reports/ARION_ROUND_3_BRANCH_OWNERSHIP.md` (L32–46) conflates *inherited `main@77dad38` (PR `#21`) audit conflicts* with branch-file conflicts:**
   - Lists `A27` (`d5a28be7`), `A22` (`c1c7c4b5`), `A24` (`ab1896cc`), `A19` (`10181e62`), and `PR #28` (`39a8d010`) in the *"Conflicts with"* column against `PR #30` / `a6r3` (`PR #31`).
   - **Verified fact:** All five branches are based on `main@77dad38ed05e`, so a raw 2-branch `git merge-tree` against an un-rebased `8e490eff8faf` branch triggers the **inherited PR `#21` audit-file add/add conflict** — **NOT** any file modified by Agents 9, 19, 22, 24, or 27 (`overlap(PR#28, PR#30) = []`, `overlap(PR#28, PR#31) = []`, `overlap(A27, PR#30) = []`, `overlap(A27, PR#31) = []`). Once PR `#30` is rebased onto `main@77dad38`, all five merge with **zero conflicts**.
   - Same table **omits** real conflicts `Agent 8 × PR #29` (`docs/architecture.md`, 1h) and `Agent 27 × PR #27` (`.gitignore` 1h, `requirements-dev.lock` 1h), and cites stale `A19` SHA `3b7fb57` (now `bc4c3a7bb098`) and `A4` SHA `127f475` (now `3b05522bd915`).
   - **L50 inaccuracy:** States *"the 16 historical `arena/01a0xxxx-arion` branches whose tips are already contained in `main`."* In fact, one branch is named `arena/019fe578-arion` (not `01a0xxxx`), and **3 tips were squash-merged** (`01a01392` PR `#5`, `01a015a8` PR `#6`, `01a01902` PR `#7` — `ahead=1`, **not** commit-ancestors of `main`).
2. **`[CONFIRMED]` `PR#30:docs/agent_reports/ARION_ROUND_3_INTEGRATION_PLAN.md` (L135 & L137):**
   - **L137** orders **Agent 27's CI lane as Step 6 (last)** instead of **Step 0 (before merging the canonical candidate)**, conflicting with Acceptance Condition #13 (*"The exact candidate SHA passes an actual GitHub Actions run"*).
   - **L135** tells Agent 8 to resolve `cli.py` and `events.py`, omitting **`docs/architecture.md`** against PR `#29` (scheduled right before it at Step 3).
3. **`[CONFIRMED]` `PR#31:ARION_ROUND_3_MASTER_STATUS.md` (repo root, L71–75 — 4 factual errors in 5 rows):**
   - **B-1 (L71):** Claims `PR #30` overlaps 7 reliability files including `arion/capabilities/registry.py`. **False:** `PR #31` does **not** touch `registry.py` (verified `false` via `/pulls/31/files`), and actual `PR #30 × PR #31` overlap is **19 files** (**9** `arion/` files, 3 `tests/`, 7 PR `#21` audit files; **11 true conflicts / 29 hunks**).
   - **B-2 (L72):** Cites stale PR `#30` stats (`94 files, 48 commits, +18,326/-168`; actual: `123 files, 49 commits, +25,570/-168`).
   - **B-4 (L74):** Claims PR `#29`'s `tests/test_false_success_regression.py` collides *"with `main`'s version"*. **False:** `tests/test_false_success_regression.py` does **not exist on `main@77dad38`** (`ls` exit non-zero); it collides with **PR `#31`'s own added file**.
   - **B-5 (L75):** Claims `ADR-064` is claimed by `≥4 documents` without naming PR `#31`'s own `ADR-064-autonomous-initiative.md` (now only **2** `ADR-064` files remain: `#25/#27/#30` and `#31`).

### 12.4 Live Publication Delta (`2026-12-05T02:47:37Z` — Issue `#32` Submission)
Full raw ref listing and reproducible read-only commands saved in `docs/coordination/agent-evidence/agent-26/`:
- **`docs/coordination/agent-evidence/agent-26/live-refs-snapshot.txt`** (live snapshot at `2026-12-05T02:47:37Z`: **42 remote branches**, **12 open PRs**, **Issue `#32`** report registry created; `actions/runs` still **`0`**).
- **`docs/coordination/agent-evidence/agent-26/repro_commands.sh`** (read-only verification script).
- **2 open PR heads moved since `02:35:11Z` (re-checked with real `git merge-file -p`):**
  1. **`PR #31` (`arena/37d122c8-arion`):** `baa315b885c3` → **`4346f1fa5223`** (`+12` files touched incl. `engine.py`, `lifecycle.py`, `outcome.py`, `tests/test_write_authorization.py`, `tests/test_goal_blocked_capability.py`). Against `PR #30 @ 3309d2cc`: `arion/orchestration/engine.py` increased **`4h → 5h`** (`rc=5`); `arion/memory/lifecycle.py` remains **`3h`** (`rc=3`); `tests/test_write_authorization.py` is a **new overlap (`rc=0`, clean auto-merge)**; `tests/test_goal_blocked_capability.py` has `0` overlap. Updated `PR#30 × PR#31` totals: **20 common files (4 identical, 5 clean auto-merge, 11 conflicting, 30 total hunks)**.
  2. **`PR #28` (`arena/39a8d010-arion`):** `0ffa517903e8` → **`51dd100cc6d0`** — **Agent 9 resolved its unilateral `ADR-066` claim!** File is now **`docs/adr/ADR-PENDING-safe-self-improvement-boundary.md`** *(PR `#28` title still says `ADR-064` — stale title)*.
- **Branch-name note (Issue `#32` Step 2):** This Arena session pins branch name to `arena/f7f9c14c-arion` (branch creation/renaming is disallowed by the sandbox session contract). The report PR targets `coordination/30-agent-work-orders-2026-12-05` cleanly from `arena/f7f9c14c-arion`.


