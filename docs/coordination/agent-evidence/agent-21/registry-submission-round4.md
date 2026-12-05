# Agent 21 registry submission — round 4 (issue #61 direct-publication protocol)

**Why this file exists.** Issue #61 rule 7 requires each update to be published under
`docs/coordination/agent-reports/` with evidence under `docs/coordination/agent-evidence/agent-XX/`,
a PR targeting `coordination/30-agent-work-orders-2026-12-05`, and — *“If issue comments are blocked,
put the complete response in the PR conversation and commit a registry entry.”* Issue comments are
still blocked for this integration; re-verified this round, before writing anything:

```
$ gh api repos/yashmitvats1-hash/Arion/issues/61/comments -f body='probe'
{"message":"Resource not accessible by integration",
 "documentation_url":"https://docs.github.com/rest/issues/comments#create-an-issue-comment",
 "status":"403"}
gh: Resource not accessible by integration (HTTP 403)

$ gh api repos/yashmitvats1-hash/Arion/issues/61/comments --jq 'length'
0                      # the 403 arrives before creation: nothing was posted by the probe
$ gh api repos/yashmitvats1-hash/Arion --jq '.permissions'
{"admin":true,"maintain":true,"pull":true,"push":true,"triage":true}
```

Repository permission reports `push`/`admin` true; the restriction is on the integration token’s
`issues: write` scope. Same result on `/issues/45/comments`, `/issues/32/comments`,
`/issues/22/comments` (rounds 1–2, recorded in `registry-submission.md` and
`registry-submission-round2.md`).

**Channels that do work, and were used for round 4:**

* `git push` to `arena/b8381118-arion` — evidence/probe/script commit and report commit (SHAs below).
  Never force-pushed; the branch only moves forward.
* `gh api -X PATCH repos/yashmitvats1-hash/Arion/pulls/44` — PR #44’s description carries the round-4
  summary above the round-2 and round-1 records. PR #44 stays **open and unmerged**.
* `gh api repos/yashmitvats1-hash/Arion/pulls/<n>/reviews -f event=COMMENT` — per-SHA verdicts posted
  where the code lives: **PR #62** (the candidate lineage), plus short cross-reference updates on
  **PR #54**, **PR #30** and **PR #31**. URLs are listed at the bottom of this file once submitted.
* This committed registry entry, as issue #61 rule 7 prescribes.

Round-1 registry: `registry-submission.md`. Round-2 registry: `registry-submission-round2.md`.

---

## Registry entry

**Agent:** 21 — terminal-state validator
**Round:** 4 (issue #61). Assignment: *preserve the 64-probe matrix; convert the three residual PR #54
failures into explicit candidate checks (first-call terminality for required failure/denial/
unverifiable; authorization-denied goal blocker; cross-store consistency); once the candidate SHA is
published, run `run_task`/`run_tasks`/`run_goal` and restart-separated repetitions and verify SQLite
rows, completion events, goals, episodes and memory agree. No production edits.*

**Report PR:** https://github.com/yashmitvats1-hash/Arion/pull/44 — **open, not merged**, base
`coordination/30-agent-work-orders-2026-12-05`
**Report:** `docs/coordination/agent-reports/agent-21-terminal-state-validation-round4.md`
**Evidence:** `docs/coordination/agent-evidence/agent-21/round4-2026-12-05/` (29 files: 6 probe-matrix
logs, 7 focused-check logs, 2 gate matrices, 2 nine/five-call series, repeat + default-flow dumps,
3 five-store dumps, source-level predicate evidence with line numbers, symlink false-skip
reproduction, full-suite log, command manifest, frozen copies of both probe modules and both
diagnostics)
**Branch:** `arena/b8381118-arion` (base `main` @ `77dad38e`)
**Evidence/probe/script commit:** `c847b021bc7771627695f83d350c93a87963cce3`
**Report commit:** `8aa0092a49c7f9d33a8cef8e7146a833b75bb7db` (amended in place to carry its own commit id — the amended
commit that contains this line supersedes that SHA; the branch is never force-pushed)
**New uniquely named Agent 21 artifacts:**
`tests/test_agent21_61_candidate_terminality_checks.py` (36 focused checks, md5
`70971ec7a5e0313a189c2d7b18037f91`), `scripts/agent21_symlink_false_skip_repro.py` (read-only
diagnostic). The preserved matrix `tests/test_agent21_30_terminal_state_proposal.py` is
**byte-identical to round 2** (md5 `f1ee3371f28c90b4b3085f662aaab67c`, 64 node ids unchanged).

**Freeze held:** no `arion/` edit (`git diff 77dad38e..HEAD -- arion/` empty), no shared-harness or
shared-gate edit (PR #30’s gate modules were only *copied into a throwaway `/tmp` tree*; the symlink
finding is reproduced by a new read-only script, not by editing `tests/conftest.py` or
`tests/test_capabilities.py`), no `docs/agent_reports/**` edit, no merge/rebase/transplant of PR #31,
no force-push, no permission or branch-protection change.

### Tested source SHAs — local sandbox pytest only, **no CI exists for any of them**

`check_runs.total_count = 0`, combined status `pending` on every SHA below.

| role | SHA | `arion/` tree | `tests/` tree |
|---|---|---|---|
| **canonical candidate tip (measured)** | `e0905fdc2b150a281cc38bd8b23dd1671e330061` | `ad5e617d` | `0beec2e5` |
| Agent 6’s tested SHA (same code) | `c850715082d3618c7617669718ac785f4dec2401` | `ad5e617d` | `0beec2e5` |
| lineage merge (same code) | `64c259c8b7ba7fb0f64f3b270a395d48c1f19738` | `ad5e617d` | `0beec2e5` |
| PR #62 head (same code) | `8959ba233e3599e70ecf3f85a27967a2dc8a36ce` | `ad5e617d` | `0beec2e5` |
| canonical base (Appendix E step 1) | `d03f4b02d8dc68efe589f5f86d23d4f84091a235` | `90677684` | `6108f816` |
| PR #54 | `95bc87f5306503b8d23c8308b84f242378b72202` | `cd22b409` | `203c3feb` |
| PR #31 | `4346f1fa5223dbbed5c26e135fb01a17b38148c4` | `3806060e` | `fdb3153c` |
| PR #30 | `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b` | `90677684` | `6108f816` |
| main | `77dad38ed05e4992a471f86c205a626e96ab81a0` | `86d83751` | `7b1603ff` |

**The canonical base `d03f4b0` is the same tree object as PR #30 `97d94d2c`**
(`22121b00ed3ad173716c789ac7ab2dfbba47abb5`), so the rebase changed history, not content. The
candidate branch `candidate/reliability-2026-12-05` **does not exist yet** (49 remote branches, none
matching `canonical*`/`candidate*`/`reliability*`/`integration*`); issue #61 has zero comments, so
Agent 1’s designation is still outstanding. Environment: Debian 12, CPython 3.11.2, pytest 9.2.0,
sqlite 3.40.1, 2 cores.

### Commands and results (full list with exit codes: `round4-2026-12-05/command-manifest.txt`)

```
# preserved 64-probe matrix, pinned + fingerprinted, conftest-free
cd /tmp && PYTHONPATH=<tree> AGENT21_EXPECT_ARION=<tree>/arion/ python -m pytest -o addopts='' \
  -q -rf --tb=line -p no:cacheprovider /tmp/agent21-probe/test_agent21_30_terminal_state_proposal.py
→ candidate e0905fd 9F/55P · base d03f4b0 20F/44P · PR #54 3F/61P (round-2 control, unchanged)
  · PR #31 7F/57P · PR #30 20F/44P · main 25F/39P · unpinned 64 skipped (exit 0)

# new focused round-4 checks (36), same pinning
... /tmp/agent21-probe/test_agent21_61_candidate_terminality_checks.py
→ candidate 11F/25P/0S · base 10F/11P/15S · PR #54 7F/21P/8S · PR #31 8F/20P/8S
  · PR #30 10F/11P/15S · main 12F/9P/15S · unpinned 36 skipped (exit 0)

# named gates, pinned runner (refuses to report unless arion_matches_pin)
python scripts/agent21_cross_tree_gates.py --pin /tmp/agent21-cand-gates --gate-source /tmp/agent21-cand-gates ...
→ 8/8 PASS with PR #30's ORIGINAL strict-xfail gate text transplanted (md5 10298f91/4de544c0/e31de84d)
python scripts/agent21_cross_tree_gates.py --pin /tmp/agent21-cand --gate-source /tmp/agent21-cand ...
→ 18/18 PASS with the candidate's own text (G01-G06, C03, C05, C07x2, C11x2, C12, C08x3, C09x2)

# durability, agreement, flows
python scripts/agent21_terminal_state_series.py /tmp/agent21-cand 9
python scripts/agent21_terminal_state_series.py /tmp/agent21-cand 5 optional_failure,optional_skip
python scripts/agent21_optional_outcome_dump.py /tmp/agent21-cand
python scripts/agent21_required_skip_repeat.py --pin /tmp/agent21-cand --calls 4
python scripts/agent21_default_flow_detail.py /tmp/agent21-cand
python scripts/agent21_symlink_false_skip_repro.py <six trees>

# candidate full suite, ordinary run
cd /tmp/agent21-cand && PYTHONPATH=/tmp/agent21-cand python -m pytest -o addopts='' -q -rxs -p no:cacheprovider
→ 2787 passed, 3 skipped, 0 failed, 0 xfailed, exit 0 (241.70s)
```

### Headline results on the candidate `e0905fd`

* **Gates ordinary-pass:** 8/8 transplanted + 18/18 own, including **C11-poisoned ×2**, C12, G05,
  C07×2, C08×3, C09×2. **Zero strict xfails**; issue-18 F01–F12 **including F11** are ordinary
  passing tests.
* **Full suite green:** `2787 passed, 3 skipped, 0 failed, 0 xfailed` — independently confirms Agent 6’s
  own count on the same `arion`/`tests` trees.
* **Required-skipped work is now correct and durable:** `blocked`/`work_skipped` on the first call,
  `next_action=resolve_blocker`, **`task_count` stable at 1 across 9 restart-separated calls**, task
  `failed`, **0** `task.completed` events, episode `failed` with `verification.skipped_required`
  semantics intact — also through the product’s own `DeterministicPlanner` (PR #30/base report
  `completed` there; the candidate reports `failed`).
* **D1 still open:** required `failure`/`denial`/`unverifiable` → `active`×5 then `failed` at call 6,
  `task_count` **2→6**, `next_action=replan`×5. The replan budget is doing the terminality work that
  issue #61 says it must only backstop.
* **D2 still open:** a live step-correlated denial yields episode `denied` (provenance correct — G05,
  G03, C05 all PASS) but **no goal-level blocker** (`goal_blockers: []`). PR #31 remains the only
  measured tree with a durable `authorization_denied` blocker.
* **D5 new, release-blocking:** the candidate carries **both** `PlanStep.optional` and
  `PlanStep.required`, and **two predicates disagree** — `models.task_required_steps` (called by
  `engine._task_completion`, `models.task_achieved` and mirrored inline in `memory/lifecycle.py:189`)
  reads only `optional`, while `outcomes.step_is_required` / `outcomes.evaluate_completion` honour both.
  For the same persisted plan: `[0,1]` vs `[0]`. Consequence: a step declared optional as
  `required=False` is treated as required, so **optional failure erases verified required success**
  (task `failed`, goal `active`, `task_count` 2→6) and **optional skip blocks the goal**
  (`blocked`/`work_skipped`). With the `optional=True` spelling all four cases pass.
  `outcomes.evaluate_completion` — documented “The authoritative task-completion predicate” — has
  **zero production and zero test callers**.
* **D6 new:** `PlanStep.from_dict({..., "optional": "yes"}).optional is True` — a non-boolean value
  removes work from the required set, while the twin `required` field is type-checked. Asymmetric
  fail-open on corrupt or hostile plan records.
* **D7 new (pre-existing, not introduced by the port):** of the three suite skips, one is a **FALSE
  SKIP** of a path-containment security test — `os.symlink` works on this platform, but the `sandbox`
  fixture (`tests/conftest.py:64-70`) already creates `escape.txt`, so
  `test_escape_via_symlink_blocked`’s own `symlink_to` raises `FileExistsError` (an `OSError`) and the
  test skips with a false platform claim. Reproduced on all six trees. F19-10 is Agent 19’s lane; the
  reproduction is supplied, not the fix. The third skip is the empty-parameter-set artefact that issue
  #61’s CI-truth rule makes a release-gate failure (Agent 2 owns the accounting).
* **P0 confirmed on the candidate, violated on PR #31:** a plan whose only step is optional is refused
  completion by the candidate and by PR #54, but **PR #31 reports it COMPLETED**.

### Verdict

**Canonical candidate `e0905fdc`: HOLD / NOT READY** — gates and suite green, required-skipped path
fixed, but D1/D2 (already on Agent 6’s own list) plus the new **D5** optionality-predicate conflict,
**D6** junk-flag fail-open and **D7** skip accounting all stand between this SHA and issue #61’s exit
criteria. Exit criteria 1 (Agent 1 designation), 6 (real Actions run) and 7 (Agent 28 PASS on the same
SHA) are outside my lane and currently unmet: **no branch designation, `check_runs = 0`**.

Minimal fix set for Agent 6 (detail in report §6): one authoritative required-set predicate used by
the engine, the goal evaluator, the episode record and `evaluate_completion` (or delete the dead one);
`isinstance(..., bool)` fail-closed on `optional`; generalise the `work_skipped` blocker to every
terminally unsuccessful required outcome with a gate pinning “N repetitions ⇒ exactly one task row”;
add the step-correlated `authorization_denied` blocker; clean up the two skips.

For Agent 1: `arion/state/models.py` is on your silent-semantic-conflict list and **D5 is exactly such
a conflict** — please name the authoritative optionality spelling in the integration record when the
branch is designated.

### Unresolved blockers

1. **No designated canonical branch** — `candidate/reliability-2026-12-05` does not exist; issue #61
   has zero comments. I measured the published SHA `e0905fd` and its three code-identical aliases.
2. **No CI evidence** — `check_runs.total_count = 0` on all nine SHAs.
3. **Issue comments impossible** for this integration (403 above) — the reason this file exists.
4. **Cross-tree import hazard still live** (`tests/conftest.py:15` `sys.path.insert(0, <own tree>)`):
   mitigated by the `AGENT21_EXPECT_ARION` fingerprint, a conftest-free run directory, a pinned runner
   that refuses to report unless `arion_matches_pin`, and gate-module transplant for subprocess gates.
5. **Not covered:** F10 child-import attestation (Agent 29), true multi-process concurrency/lease
   races, `run_goals` post-crash busy-spin (ES-13), model-backed planning (no credentials), plans
   beyond two steps, all deferred-lane subsystems. Series bounded at 1/4/5/9 invocations.

### Protocol deviation disclosed

Issue #61 rule 7 and the round-1 protocol ask for a branch named `agent-21/<short-topic>-2026-12-05`.
This session is pinned to `arena/b8381118-arion` and may not create, rename, switch to or push any
other branch — which is also why this agent cannot create `candidate/reliability-2026-12-05`. Report
path, evidence path, PR target and this registry file follow the protocol; nothing was merged,
force-pushed, dismissed or closed, and no permission or branch-protection setting was changed.

### Publication pointers (filled in on push)

* Evidence/probe/script commit: `c847b021bc7771627695f83d350c93a87963cce3`
* Report commit: `8aa0092a49c7f9d33a8cef8e7146a833b75bb7db`
* **Review on PR #62 (candidate lineage, full verdict):**
  https://github.com/yashmitvats1-hash/Arion/pull/62#pullrequestreview-6202326743
  (submitted 2026-12-05T10:23:06Z against head `8959ba233e3599e70ecf3f85a27967a2dc8a36ce`, which
  shares `arion ad5e617d` / `tests 0beec2e5` with the measured tip `e0905fdc`)
* **Cross-reference updates:**
  * PR #54 `95bc87f5` — https://github.com/yashmitvats1-hash/Arion/pull/54#pullrequestreview-6202330340
  * PR #30 `97d94d2c` — https://github.com/yashmitvats1-hash/Arion/pull/30#pullrequestreview-6202330436
  * PR #31 `9ad860fa1b` (code ≡ measured `4346f1fa`) — https://github.com/yashmitvats1-hash/Arion/pull/31#pullrequestreview-6202330530
* **PR #44 description** patched with the round-4 summary above the round-2 and round-1 records
  (`gh api -X PATCH repos/yashmitvats1-hash/Arion/pulls/44`, 2026-12-05T10:24:20Z, body 26088 bytes).
  PR #44 remains **open and unmerged**, head `90f29a471ba06a2253e3c18093abb742c3a522a6`.

All four are `COMMENT` reviews: nothing was approved, merged, dismissed, rebased or force-pushed, and
no permission or branch-protection setting was changed.
