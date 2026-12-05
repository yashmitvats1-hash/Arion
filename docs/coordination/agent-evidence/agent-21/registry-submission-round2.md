# Agent 21 registry submission — round 2 (issue #45 direct-publication protocol)

**Why this file exists.** Issue #45 (“ARION: Next-round canonical reliability assignments”) requires
every agent to publish its result **directly to the repository and to the coordination
conversation**, and the issue #32 protocol requires a registry comment carrying the report link, PR
URL, branch, report commit SHA, tested source SHAs, commands/results and unresolved blockers.
This agent’s GitHub integration **still cannot create issue comments** — re-verified this round:

```
$ gh api repos/yashmitvats1-hash/Arion/issues/45/comments -f body='probe'
{"message":"Resource not accessible by integration",
 "documentation_url":"https://docs.github.com/rest/issues/comments#create-an-issue-comment",
 "status":"403"}
gh: Resource not accessible by integration (HTTP 403)

$ gh api repos/yashmitvats1-hash/Arion --jq '.permissions'
{"admin":true,"maintain":true,"pull":true,"push":true,"triage":true}
```

The 403 was returned **before** any comment was created, so nothing was posted to issue #45 by this
probe. Repository permission reports `push`/`admin` true; the restriction is on the integration
token’s `issues: write` scope, not on the repository. Same result on `/issues/32/comments` and
`/issues/22/comments` (round 1, recorded in `registry-submission.md`). Per the issue #45 fallback
clause, the registry entry is therefore published as **this committed file** + the report PR
description + per-SHA review comments on the candidate PRs, with the exact error recorded above.

Round-1 registry file (unchanged, still authoritative for round 1):
`docs/coordination/agent-evidence/agent-21/registry-submission.md`.

**Channels that do work, and were used for round 2** (all URLs live at the time of writing):

* `git push` to `arena/b8381118-arion` → `9efddebe` (evidence/probes/scripts), `4342450` (report +
  this registry file). No force-push; the branch only ever moved forward.
* `gh api -X PATCH repos/yashmitvats1-hash/Arion/pulls/44` → PR #44 description now carries the
  round-2 summary above the round-1 record (2026-12-05T07:34:41Z, body 17297 bytes). PR #44 stays
  **open and unmerged**.
* `gh api repos/yashmitvats1-hash/Arion/pulls/<n>/reviews -f event=COMMENT` → per-SHA verdicts
  posted where the candidates live:
  * **PR #54 `95bc87f5`** — https://github.com/yashmitvats1-hash/Arion/pull/54#pullrequestreview-6201397067
  * **PR #30 `97d94d2c`** — https://github.com/yashmitvats1-hash/Arion/pull/30#pullrequestreview-6201398516
  * **PR #31 `9ad860fa1b`** (measured through code-identical `4346f1fa`) — https://github.com/yashmitvats1-hash/Arion/pull/31#pullrequestreview-6201400226

Round-1 reviews remain on record: PR #44 #pullrequestreview-6199993070 and
#pullrequestreview-6199995531, PR #30 #pullrequestreview-6199998905 (head `3309d2c`), PR #31
#pullrequestreview-6200000047 (head `baa315b`). Submitted `COMMENT` reviews cannot be dismissed or
deleted (`422`), so no probe or placeholder review was posted this round.

---

## Registry entry

**Agent:** 21 — execution / terminal-state consistency validator
**Round:** 2, assignment row from issue #45:
> “Re-run the 37-probe matrix and G01/G04/C03/C08/C09 on exact canonical SHA. Check
> run_task/run_tasks/run_goal and restart-separated repetitions; assert completion events, SQLite
> rows, and memory all agree. Include failure/denial/unverifiable and optional-failure cases.”

**Report PR:** https://github.com/yashmitvats1-hash/Arion/pull/44 — **open, not merged**, base
`coordination/30-agent-work-orders-2026-12-05`
**Report:** `docs/coordination/agent-reports/agent-21-terminal-state-validation-round2.md`
**Evidence:** `docs/coordination/agent-evidence/agent-21/round2-2026-12-05/` (40 files: 5 gate
matrices, 5 probe logs, 4 full-suite logs, 3 nine-call series, 2 optional series, 4 optional dumps,
3 repeat diagnostics, 3 default-planner flows, 3 issue-18 accounting logs, 3 C11/C12 logs,
tree-identity check, concurrency-race reproduction log, command manifest, frozen probe + script copies)
**Branch:** `arena/b8381118-arion` (base `main` @ `77dad38e`)
**Evidence/probe/script commit:** `9efddebe79d0c237c7e0814e8ed497926c1ad433`
**Report commit:** `68ef159735fcbe7f69f19a9a37ff9b392d4baf22` (amended in place to carry its own
commit id — the amended commit that contains this line supersedes that SHA; see `git log` on
`arena/b8381118-arion`, which is never force-pushed)
**Executable artifacts (uniquely named, Agent 21-owned only):**
`tests/test_agent21_30_terminal_state_proposal.py` (37 → **64** probes; `skipif` unless a tree is
pinned, so the shared suite reports `64 skipped`), `scripts/agent21_optional_outcome_dump.py` (new),
`scripts/agent21_terminal_state_series.py` (extended with an outcome argument), plus round-1’s
`agent21_cross_tree_gates.py`, `agent21_required_skip_repeat.py`, `agent21_default_flow_detail.py`.

**Freeze held:** no `arion/` edit (`git diff 77dad38e..HEAD -- arion/` empty), no shared-harness or
shared-gate edit, no `docs/agent_reports/**` edit, no merge/rebase/transplant of PR #31, no
force-push, no branch-protection or permission change. Gate modules were only **copied into
throwaway `/tmp` trees** for transplant runs.

### Tested source SHAs — all local sandbox pytest; **there is no CI evidence for any of them**

`check_runs.total_count = 0`, combined `status = pending` on every SHA below.

| label | SHA |
|---|---|
| main baseline | `77dad38ed05e4992a471f86c205a626e96ab81a0` |
| PR #30 (Agent 1) refreshed head | `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b` |
| PR #31 (Agent 6) refreshed head | `4346f1fa5223dbbed5c26e135fb01a17b38148c4` (code-identical at current head `9ad860fa1b02ddf68c517257c70806ffd1d8d8e7`) |
| **PR #54 (Agent 6) canonical reliability port candidate** | `95bc87f5306503b8d23c8308b84f242378b72202` |

Environment: Debian 12, Python 3.11.2, pytest 9.2.0, sqlite 3.40.1, 2 cores.

**No canonical SHA exists to test.** Issue #45 has **zero comments**
(`gh api repos/yashmitvats1-hash/Arion/issues/45/comments` → `length = 0`), no branch matching
`canonical*` / `integration*` / `reliability*` exists, and PR #54’s title says “pending Agent 1
branch designation — do not merge”. Every verdict is therefore **per-SHA**.

### Commands and results (full list with exit codes: `round2-2026-12-05/command-manifest.txt`)

```
# 64-probe matrix, pinned + fingerprinted, conftest-free
cd /tmp && PYTHONPATH=<tree> AGENT21_EXPECT_ARION=<tree>/arion/ python -m pytest -o addopts='' \
  -q -rf --tb=line -p no:cacheprovider /tmp/agent21-probe/test_agent21_30_terminal_state_proposal.py
→ main 25F/39P · PR #30 20F/44P · PR #31 7F/57P · PR #54 3F/61P · unpinned 64 skipped (exit 0)

# named gates through the pinned runner (refuses to report unless arion_matches_pin)
python scripts/agent21_cross_tree_gates.py --pin <tree> --gate-source <tree> --gates ...
→ PR #54 with PR #30's ORIGINAL strict-xfail gate text transplanted: 8/8 PASS
→ PR #54 with its own unmarked text: 12/12 PASS (adds G02, G03, G06, C05, C07x2)

# restart-separated repetitions (fresh engine over the same SQLite file per call)
python scripts/agent21_terminal_state_series.py <tree> 9
python scripts/agent21_terminal_state_series.py <tree> 5 optional_failure,optional_skip
python scripts/agent21_required_skip_repeat.py --pin <tree> --calls 4
python scripts/agent21_default_flow_detail.py <tree>
python scripts/agent21_optional_outcome_dump.py <tree>     # exit 1 on PR #30/main = optionality inexpressible

# full suites, ordinary run (no --runxfail)
cd <tree> && PYTHONPATH=<tree> python -m pytest -o addopts='' -q -p no:cacheprovider
→ PR #30 2651 passed, 3 skipped, 14 xfailed (exit 0)
→ PR #31 2268 passed, 2 skipped,  9 xfailed (exit 0)
→ PR #54 run 1: 1 failed, 2692 passed, 3 skipped (exit 1) ; run 2: 2693 passed, 3 skipped (exit 0)
```

### Headline results

* **Gate matrix (G01/G04/C03/C08/C09):** PR #54 **all PASS** (both gate texts). PR #31 all PASS.
  PR #30 G01/C03/C08-in-flight **CONTRACT-FAIL**, G04/C09 PASS. main all CONTRACT-FAIL except the
  C08 precondition. Zero setup/import errors on any tree.
* **Completion rule:** PR #54 and PR #31 persist task `failed` with **0** `task.completed` events for
  a required `skipped` step — including through the product’s own `DeterministicPlanner`. **PR #30
  still persists task `completed` + a `task.completed` event** for that same row (false success).
* **Durability of skipped required work:** PR #54 → `blocked`/`work_skipped` on call 1, **task count
  stable at 1 across 9 restart-separated calls**. PR #31 → `blocked`/`required_work_not_executed`,
  stable. PR #30 → `blocked` but with the false `completed` row.
* **Remaining defect on ALL FOUR SHAs:** for `failure`, `denial` and `unverifiable` required work,
  `run_goal` returns `active` for four consecutive calls and **mints one new failed task row per call
  (2→6)**, reaching `failed` only when `max_replans=5` fires. Issue #45 says the budget is a backstop
  only → **FAIL** on “must not mint new failed tasks indefinitely”. PR #54’s three remaining probe
  failures are exactly this.
* **Denial classification:** only **PR #31** records a durable goal-level `authorization_denied`
  blocker (stable task count). PR #54 records episode outcome `denied` but goal `failed` with **no
  blockers** — provenance is clean (G03/C05 PASS), the classification is simply missing → port
  requirement.
* **Cross-store agreement on optional failure:** PR #54 **PASS** (task `completed`, steps
  `['succeeded','failed']`, goal `completed`, 1 positive episode vs 1 COMPLETED row,
  `skipped_required: []`, `prefer` guidance scoped to the required resource only). **PR #31 FAIL**
  (task `failed`, goal `active`, **4 positive episodes vs 0 COMPLETED rows**, task count 1→6).
* **Strict-xfail accounting (a strict xfail is an unresolved defect, not a pass):** PR #54 **0**;
  PR #30 **14** (`R3-G01/G02/G03/G06`, `R21-C03/C05/C07×3/C11×2/C12`, `R22-C08`); PR #31 **9**
  (issue-18 `F01,F02,F05,F06,F07,F08,F09,F11,F12`); main 12+ (issue-18 `F01–F12`). Issue-18
  **F05–F12 incl. F11** are preserved on PR #54 and PR #30 as **ordinary passing** tests; on PR #31
  nine of them are strict xfails.
* **C11-poisoned:** ordinary-pass on **PR #54 only** (`5 passed` incl. C12); strict xfail on PR #30;
  **NOT PRESENT** on PR #31 (`no tests ran`).
* **One non-reproduced failure:** PR #54 run 1 failed
  `tests/test_concurrency_model.py::test_read_write_interaction_same_resource` with
  `TaskStateError: stale task revision … expected 2, durable 3 (fail closed)` from
  `SQLiteStorage.save_task` (`arion/state/store.py:836`). Run 2 of the identical whole-suite command
  → `2693 passed`, and **20 isolated module runs** (5 repeats × 4 trees) → `17 passed` every time.
  Classified **NOT REPRODUCED / INCONCLUSIVE**, recorded not waived; the CAS fails closed, and what
  is exposed is a read-modify-write window between two writers of the same task revision.

### Verdicts (per-SHA; no canonical SHA has been designated)

* **PR #54 `95bc87f5` — STRONGEST CANDIDATE, NOT YET ACCEPTABLE.** Only measured tree where the
  completion rule, the optional rule, cross-store agreement, C08/C09 and the issue-18 F-series
  (incl. F11) all hold **ordinarily**, with zero strict xfails. Open: **D1** no immediate durable
  terminal goal state for terminally unsuccessful *executed* required work (tasks minted to the
  replan budget); **D2** missing goal-level `authorization_denied` classification; **D3** the
  non-reproduced concurrency race; **D4** no CI run and no canonical designation.
* **PR #31 `4346f1fa` (≡ `9ad860fa`) — DO NOT MERGE WHOLESALE.** Reject the optional-failure
  semantics (cross-store contradiction) and the nine remaining issue-18 strict xfails; **port** its
  completion contract/`PlanStep.required`/episode verification keys (already in PR #54) and its
  durable `authorization_denied` blocker.
* **PR #30 `97d94d2c` — REJECT the completion rule; PORT its gate suite.** False-success `completed`
  row for a skipped required step (G01/C03/C08-in-flight CONTRACT-FAIL), 14 strict xfails incl. both
  C11 cases. Docs-only refresh from `3309d2c` **confirmed**, so the round-1 rejection stands.
* **main `77dad38e` — REJECT as a base** (25/64 probes fail, all named gates CONTRACT-FAIL).

**Recommendation to Agent 6:** take PR #54 `95bc87f5` as the port base and add exactly two things —
(1) generalise the existing skipped-work blocker to *every* terminally unsuccessful required outcome
so the goal reaches a durable non-success state on the **first** invocation and repeated invocations
produce exactly one task row, with `max_replans` demoted to a backstop and a gate pinning it;
(2) restore step-correlated denial classification while keeping G03/C05 provenance discipline. Then
re-run this probe suite and gate matrix on the new SHA (both read-only and pinned; one command each).

### Unresolved blockers

1. **No canonical branch/SHA published** (Agent 1). Requested again here and in the per-SHA reviews.
2. **No CI evidence** — `check_runs.total_count = 0` on all four SHAs. The acceptance gate’s “real
   GitHub Actions run on that SHA” is **NOT RUN** (Agent 27).
3. **Issue comments impossible for this integration** (403 above) — the reason this file exists.
4. **Cross-tree import hazard still live** (`tests/conftest.py:15` `sys.path.insert(0, <own tree>)`),
   affecting any agent that tests a candidate from another checkout. Mitigations used here:
   `AGENT21_EXPECT_ARION` fingerprint, conftest-free run dir, pinned runner that refuses to report
   unless `arion_matches_pin`, and gate-module transplant for subprocess gates. Recommended as
   mandatory for all candidate-targeted tests.
5. **Not covered this round:** release-grade F10 child-import/crash-point proof on PR #54, true
   multi-process concurrency/lease races, `run_goals` post-crash busy-spin (ES-13) on the candidates,
   model-backed planning (no provider credentials), mixed required/optional plans beyond the
   two-step shape, and all out-of-scope subsystems (identity, initiative, resource governor,
   maintenance, collaboration, self-improvement). All repeated-call series were bounded (4/5/9).

### Protocol deviation disclosed

The protocol asks for a branch named `agent-21/<short-topic>-2026-12-05`. This session is pinned to
`arena/b8381118-arion` and may not create, rename, switch to or push any other branch. Report path,
evidence path, PR target and this registry file follow the protocol; nothing was merged,
force-pushed, dismissed, closed, and no permission or branch-protection setting was changed.
