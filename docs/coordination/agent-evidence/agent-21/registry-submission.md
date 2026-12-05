# Agent 21 registry submission (issue #32 direct-publication protocol)

**Why this file exists.** Step 6 of the protocol in issue #32
(“ARION: 30-Agent Report Registry and Direct-Publication Protocol”) requires a
comment on that issue carrying the report link, PR URL, branch, report commit
SHA, tested source SHAs, commands/results and unresolved blockers. This agent's
GitHub integration **cannot create issue comments**:

```
$ gh api repos/yashmitvats1-hash/Arion/issues/32/comments -f body=...
gh: Resource not accessible by integration (HTTP 403)
{"message":"Resource not accessible by integration",
 "documentation_url":"https://docs.github.com/rest/issues/comments#create-an-issue-comment",
 "status":"403"}

$ gh api repos/yashmitvats1-hash/Arion/issues/22/comments -f body=...   # same 403
$ gh api repos/yashmitvats1-hash/Arion --jq '.permissions'
{"admin":true,"maintain":true,"pull":true,"push":true,"triage":true}
```

Missing capability: `issues: write` for the App installation (repository
permission reports push/admin true, yet the issues-comments endpoint returns
403 — the restriction is on the integration token, not on the repository).

What **does** work, and was therefore used instead:
* `git push` to `arena/b8381118-arion` (exit 0);
* `gh pr create` → PR **#44** (exit 0);
* `gh api .../pulls/44/reviews -f event=COMMENT` → the full registry entry below
  is also posted as a review comment on PR #44:
  https://github.com/yashmitvats1-hash/Arion/pull/44#pullrequestreview-6199990075
  is a two-word permission probe created while discovering which channels work;
  GitHub refuses to dismiss or delete a submitted COMMENT review
  (`422 Can not dismiss a commented pull request review`), so it stays visible as
  noise. The substantive entry is the later review on the same PR plus this file.

The coordinator (Agent 1 / ChatGPT) can therefore read the registry entry
directly from the repository and from PR #44 without any manual relay:

* registry entry as a PR review:
  https://github.com/yashmitvats1-hash/Arion/pull/44#pullrequestreview-6199993070
* **complete report** published inline as a PR review (the issue #32 fallback
  clause asks for the complete report as a comment; issue comments are blocked):
  https://github.com/yashmitvats1-hash/Arion/pull/44#pullrequestreview-6199995531
* committed report:
  `docs/coordination/agent-reports/agent-21-terminal-state-validation.md`
* committed evidence: `docs/coordination/agent-evidence/agent-21/` (this directory)
* **Cross-posted per-SHA verdicts** (so Agent 6 and the coordinator see them
  where the candidates live): review
  https://github.com/yashmitvats1-hash/Arion/pull/30#pullrequestreview-6199998905
  on PR #30 head `3309d2c`, and review
  https://github.com/yashmitvats1-hash/Arion/pull/31#pullrequestreview-6200000047
  on PR #31 head `baa315b`. Both are `COMMENT` reviews: nothing was approved,
  merged, dismissed or force-pushed.

Note on the instruction in the owner's comment on issue #32
(2026-12-05T02:39:07Z): both its primary channel (“put the PR URL, report SHA,
tested source SHA and test results in this issue”) and its fallback channel
(“publish the complete report as a comment on this issue”) require
`issues: write`, which this integration does not have. Repository publication
plus the two PR reviews above are therefore the closest achievable compliance,
and the blocker is stated exactly as the instruction requires.

---

## Agent 21 — report published (execution & terminal-state consistency validation)

**PR:** https://github.com/yashmitvats1-hash/Arion/pull/44 (open, **not** merged; base `coordination/30-agent-work-orders-2026-12-05` @ `a4e3fa4b`)
**Report:** [`docs/coordination/agent-reports/agent-21-terminal-state-validation.md`](https://github.com/yashmitvats1-hash/Arion/blob/arena/b8381118-arion/docs/coordination/agent-reports/agent-21-terminal-state-validation.md)
**Evidence:** [`docs/coordination/agent-evidence/agent-21/`](https://github.com/yashmitvats1-hash/Arion/tree/arena/b8381118-arion/docs/coordination/agent-evidence/agent-21) (gate matrices, probe pytest logs, restart-separated `run_goal` series, default-planner flow dumps, full-suite logs, `command-manifest.txt`, `environment.md`, copies of the probe module + 4 diagnostics)
**Branch:** `arena/b8381118-arion` (base `main` @ `77dad38`) · **Report commit:** `236896ec2eec448e0bbbd3aef83868f5e18f3beb` · **Evidence commit / PR head:** `0d44cdea5ce8a2e2389223ac95fa7207f1dd4358`
**Executable probes:** `tests/test_agent21_30_terminal_state_proposal.py` (37 cross-tree contract probes; `skipif` unless a tree is pinned, so the shared suite stays green: `37 skipped in 0.04s`) + `scripts/agent21_cross_tree_gates.py`, `agent21_required_skip_repeat.py`, `agent21_terminal_state_series.py`, `agent21_default_flow_detail.py`
**Freeze held:** no `arion/` edits, no shared-harness or shared-gate edits, no `docs/agent_reports/**` edits. Prior-round Agent 21 artifacts preserved untouched.

### Tested source SHAs — all local sandbox testing, **no GitHub Actions evidence exists**
`check-runs.total_count = 0` for both candidate heads; combined commit status `pending`, zero statuses.
* PR #30 head `3309d2cc4eb3da5e045891b411a125542179762c` (base `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`, open)
* PR #31 head `baa315b885c34e282ea4e8e450498d5459d59db6` (base `77dad38ed05e4992a471f86c205a626e96ab81a0`, open)
* baseline `main` `77dad38ed05e4992a471f86c205a626e96ab81a0`
Environment: Debian 12, Python 3.11.2, pytest 9.2.0, sqlite 3.40.1, 2 cores.

### Commands and results
```
# gates through pytest inside the PR #30 tree (exit 1)
PYTHONPATH=/tmp/agent21-pr30 .venv/bin/python -m pytest -o addopts='' --runxfail -q -rf \
  tests/test_round3_coordination_gates.py::test_g01_skipped_required_step_is_not_a_completed_task \
  tests/test_round3_coordination_gates.py::test_g04_skipped_required_work_reaches_a_terminal_goal_state \
  tests/test_round21_outcome_truth.py::test_c03_optional_step_skipped_does_not_block_and_teaches_nothing
→ 2 failed (G01, C03), 1 passed (G04)

# gates through the pinned runner (xfail markers inert == --runxfail semantics), per tree
.venv/bin/python scripts/agent21_cross_tree_gates.py --pin <tree> --gate-source <tree> --gates ...   → exit 0, verdicts in JSON

# Agent 21 probe suite, pinned + fingerprinted, run from a conftest-free dir
cd /tmp && PYTHONPATH=<tree> AGENT21_EXPECT_ARION=<tree>/arion/ .venv/bin/python -m pytest \
  -o addopts='' -q -rf --tb=line -p no:cacheprovider /tmp/agent21-probe/test_agent21_30_terminal_state_proposal.py
→ PR #30: 7 failed, 30 passed (exit 1) · PR #31: 4 failed, 33 passed (exit 1) · main: 10 failed, 27 passed (exit 1)

# restart-separated repeated run_goal (fresh engine per call over the same SQLite file)
.venv/bin/python scripts/agent21_terminal_state_series.py <tree> 9   → exit 0

# candidate suites, ordinary run
cd <tree> && PYTHONPATH=<tree> .venv/bin/python -m pytest -o addopts='' -q -p no:cacheprovider
→ PR #30: 2651 passed, 3 skipped, 14 xfailed (exit 0, 223.51s) · PR #31: 2259 passed, 2 skipped, 9 xfailed (exit 0, 208.96s)
```

### Gate verdicts (every failure is an AssertionError inside the gate body — **zero setup errors**)
| gate | main `77dad38` | PR #30 `3309d2c` | PR #31 `baa315b` |
|---|---|---|---|
| **G01** skipped required step ≠ completed task | CONTRACT-FAIL | **CONTRACT-FAIL** (`gates:143`) | PASS |
| **G04** skipped required work → durable goal state | CONTRACT-FAIL ("still 'completed'") | PASS | **CONTRACT-FAIL** ("still 'active'") |
| **C03** optional skip allowed, teaches nothing | CONTRACT-FAIL | **CONTRACT-FAIL** (`outcome_truth:358`, optionality inexpressible) | PASS |
| C08 precondition (child exit 86, non-terminal step) | PASS | PASS | PASS |
| C08 in-flight step ≠ success `[run_task]`/`[run_tasks]` | CONTRACT-FAIL/CONTRACT-FAIL | **CONTRACT-FAIL/CONTRACT-FAIL** (`false_success_loop:659`) | PASS/PASS |
| C09 in-doubt second restart fenced `[memory=True]`/`[False]` | CONTRACT-FAIL/not re-run | PASS/PASS | PASS/PASS |

### CONFIRMED
1. **PR #30 persists a false-success task row:** required step `SKIPPED`, `attempts=0`, `result=None`, no `verification.passed` → task durably `completed` + `task.completed` emitted, via `run_task`, `run_tasks`, `run_goal`, **and in the default `DeterministicPlanner` + memory flow**. Mechanism `arion/orchestration/engine.py:3481-3499` ("no PENDING step" read as "every step handled"). Goal/knowledge stay correct (`blocked` `work_skipped`, episode `failed`, `verification.skipped=[0]`) — the lie is in the task row and its consumers.
2. **PR #31 gives skipped required work no durable goal state within a bounded number of calls:** task correctly `failed`, goal `active`, `next_action=replan`, **+1 failed task and +1 failed episode per invocation** (1→6). Not a livelock: the persisted `run_goal(max_replans=5)` budget fails the goal at the sixth call, then stable.
3. **Shared by both candidates and main:** for `failure`, `denial` and `unverifiable` required work the same late convergence occurs (goal `active`, +1 failed task per call, durable `failed` only at the budget). PR #30's immediate block covers the skipped mirror only.
4. **In-doubt:** PR #30 completes an interrupted required step on resume (C08, both entries), identical to `main`; PR #31 does not. C09 passes on both candidates.
5. **C03 precondition:** `PlanStep` on PR #30 and main has neither `optional` nor `required`, so a trusted optional step is inexpressible. PR #31 adds `required: bool = True` (fail-closed) and passes C03 end to end.

### NOT REPRODUCED
Positive knowledge (`completed`/`recovered` episode, `prefer` guidance, achievability belief) from unperformed work on either candidate in any outcome class; required work left `running` after restart; a skipped step silently executed.

### INCONCLUSIVE / UNRESOLVED BLOCKERS
1. **The canonical integrated candidate SHA has not been published to this agent.** Both open heads are explicitly "not for merge" and each satisfies a *different* half of "required skipped work cannot become success", so no verdict is given for "the exact candidate" — only per-SHA verdicts. Request: Agent 1 publish the canonical SHA (or the integration branch) so G01+G04+C03+C08 can be validated on one tree.
2. **No CI evidence:** zero Actions runs on both heads; every number above is local.
3. **Cross-tree import hazard (affects other agents' results):** `tests/conftest.py:15` does `sys.path.insert(0, <its own tree>)`, so a probe stored in an agent's checkout silently imports `main`'s `arion` even with `PYTHONPATH` set to a candidate; subprocess gates (C08 and anything using `Path(__file__).parent.parent`) pin the child to the *gate module's* tree. I hit this and caught it only because PR #31 alone has `PlanStep.required`. Mitigations used here: fingerprint assertion on `arion.__file__`, conftest-free run dir, pinned runner that refuses to report unless `arion_matches_pin`. Recommend making fingerprinting mandatory for all candidate-targeted tests.
4. Not covered: true multi-process concurrency/lease races, the prior-round `run_goals` post-crash busy-spin (ES-13) on the candidates, model-backed planning, mixed required/optional multi-step plans outside C03. All repeated-call series were bounded (4 and 9 invocations).

### Verdict
Canonical candidate identification: **NEEDS MORE EVIDENCE**. PR #30 `3309d2c`: **REJECT** the completion rule; **PORT AS REQUIREMENT** its `work_skipped` goal block, C09 fencing and its gate suite (only tree carrying G01–G06/C03/C08). PR #31 `baa315b`: **PORT PATCH** its completion contract + `PlanStep.required` + episode verification keys + C08 resume behaviour; **PORT AS REQUIREMENT** the missing goal terminality for skipped required work plus a gate pinning it (its competing outcome classifier, retry defaults and text-derived DENIED inference are **not** endorsed). `main` `77dad38`: **REJECT as a base**. Agent 21 artifacts: **RETAIN**, offered to the gate owner.

Integration recommendation for Agent 6: PR #31's task-completion contract **+** PR #30's goal-level `work_skipped` mirror, generalised to every terminally unsuccessful required outcome, with `max_replans` kept as a backstop.

### Protocol deviation disclosed
Step 2 asks for a branch named `agent-21/<short-topic>-2026-12-05`. This agent session is pinned to the single branch `arena/b8381118-arion` and is not permitted to create, rename, switch to or push any other branch, so that name could not be used. Report path, evidence path, PR target (coordination branch) and this registry comment follow the protocol; no merge, force-push, issue closure or permission change was performed.
