# Agent 25 — Issue #45 multi-cycle composition red-team status

**Status:** IN PROGRESS — the 40-case required-skip/memory corpus plus 15 supplemental composition traces have been published and replayed on current main / Agent 6 PR #31. The full Issue #45 matrix remains in progress pending the canonical candidate designation and further crash/concurrency/poisoned-memory composition.

## Repository and ownership

- **Active branch:** `arena/cfefba98-arion` (Arena session branch is fixed; I cannot switch/create another branch in this session).
- **Source/base SHA at the time of this test work:** `77dad38ed05e4992a471f86c205a626e96ab81a0`.
- **Current `main` at that inspection:** `77dad38ed05e4992a471f86c205a626e96ab81a0`.
- **Latest Agent 6 snapshot personally re-tested:** PR #31 `4346f1fa5223dbbed5c26e135fb01a17b38148c4`; this is not the canonical integration SHA and remains `CONFLICTING/DIRTY` against main.
- **No production edits, merges, force-pushes, or release decisions.**
- I read Issue #45 and Issue #32. The report registry currently says Agent 1's canonical SHA has not been published; exact candidate-specific rerun is therefore a blocker, not an assumed result.

## Work personally performed

I independently constructed 40 deterministic two-cycle task/memory experiments on current main and reran the same corpus on PR #31. They use the real orchestration engine, SQLite state/memory, real filesystem read capabilities, process-style engine close/reopen and a second user goal through `run_goal`. They vary required skips, memory enabled/disabled, restart, skipped dependency, skip count/position, and distinct but similar resource names. Each case leaves the explicitly required target absent, while executing three other independently verified reads.

I then added 15 supplemental composition traces: five similar-resource substitution cases with memory on, five matching memory-off controls, a required-success/optional-failure cycle, an optional-skip positive control, contradictory real file observations across restart, a retry-safe capability that fails once then performs a real read, and later verified success after stale avoid guidance. The prior failure/success/resource-substitution chains run on the real engine and SQLite memory; the retry probe uses a test wrapper around the real filesystem read capability.

The same active PR #31 snapshot was independently tested with the prior 13-case Agent 25 harness and the relevant Agent 6 denial/refused-work/crash suites. The harness uses test-only malicious capabilities for four verification probes; those cases evidence trust in capability-returned data, not a demonstrated lie by an installed built-in production capability.

## Findings, pinned to tested SHAs

1. **Required-skip false success — reproduced on main, not reproduced on latest PR #31.**
   - Main `77dad38`: 40/40 cases completed task despite required absent work being skipped. With memory enabled, 32/32 persisted the episode as `completed`.
   - PR #31 `4346f1f`: 0/40 false task successes; all tested memory-enabled episodes were non-success. The 40 ordinary regression assertions pass on this snapshot.
2. **Action/resource substitution — reproduced on PR #31 `4346f1f`; open.** A subsequent explicit request to read missing `notes.txt` is transformed by memory guidance into a list of `.`; `run_goal` returns `completed` although `notes.txt` remains absent and no read of that target occurred. The regression remains a strict xfail. Agent 6 should preserve/check the user's original postcondition across replanning.
3. **Capability-output verification assurance gap — four probes reproduce on PR #31.** Test-only capabilities can return fabricated read content or self-reported write metadata and pass the current structural policies; weak nonempty output and empty search output also pass. These are bounded claims about the engine's evidence contract; they are not claims that production built-in capabilities actually emit false data. Agent 6/22 should decide and pin exact action/target/postcondition evidence requirements.
4. **Required success + optional failure leaves contradictory terminal records on PR #31 `4346f1f`.** A real required read succeeds, then an optional context read fails. The task is `failed`, but its memory episode is `completed`; after restart, the following required-only goal completes. This is a task/episode consistency defect (the required goal outcome was achieved; it is not evidence that the optional work succeeded). The test skips on baseline because `PlanStep.required` does not exist there.
5. **Later verified evidence corrects stale resource-avoid guidance on PR #31, but not on baseline.** After failure on resource A, verified success on B, a false-success substitution A→B, and then a direct real `run_task` verification on A, the restarted candidate reads A on the next A goal. Baseline still substitutes B after the later verified read of A. This candidate control passes, but must be repeated on the canonical integrated SHA.
6. **Other prior probes not reproduced on PR #31:** HTTP 500/404/403 false success, denial laundering, skipped-task sticky completion, skipped-dependency completion, stored-plan skip completion, and progress `1.0` with zero success (per this harness's predicates).

## Test evidence (all local; no CI claim)

Environment: CPython 3.11.2, pytest 9.2.0, detached PR #31 worktree and editable environment; offline filesystem/SQLite fixtures.

- `/tmp/venv-pr31-latest/bin/python scripts/agent25_round3_repro.py --output /tmp/agent25-r3-pr31-latest.jsonl` from detached `4346f1f` worktree — **40 scenarios, 0 false-successes; exit 0**. Normalized evidence: `docs/coordination/agent-evidence/agent-25/agent6-pr31-latest-40-cases.json`.
- `/tmp/venv-pr31-latest/bin/python -m pytest -o addopts='' -q tests/test_agent25_issue45_composition.py --disable-warnings` (same test body as the previously run `test_agent25_round3_independent_redteam.py`; now installed at the Issue #45 root test path) — **40 passed, 1 xfailed in 6.95s; exit 0**. The xfail is the reproduced action substitution.
- `/tmp/venv-pr31-latest/bin/python -m pytest -o addopts='' -q tests/test_r3_g03_denial_provenance.py tests/test_r3_g04_goal_terminal_on_refused_work.py tests/test_r22_c08_interrupted_steps.py --disable-warnings` — **17 passed in 2.69s; exit 0**.
- `/tmp/venv-pr31-latest/bin/python scripts/agent25_redteam_repro.py` — **5/13 reproduced; exit 1**; results in `agent6-pr31-latest-prior-probes.json`.
- Supplemental multi-cycle runner against main `77dad38`: `PYTHONPATH=. /tmp/venv-agent25/bin/python scripts/agent25_issue45_multicycle.py --output /tmp/agent25-issue45-main-multicycle.json` — **15 traces; five memory-on resource substitutions false-success; optional-step semantics unsupported on this baseline; exit 0**. Evidence: `issue45-multicycle-main.json`.
- Same supplemental runner against PR #31 `4346f1f`: **15 traces; five memory-on resource substitutions still false-success; five memory-off controls did not substitute; optional-failure task/episode contradiction true; current contradictory observation won; retry-success correct; later verified success corrected stale avoid; exit 0**. Evidence: `issue45-multicycle-pr31.json`.
- PR #31 supplemental gate: `/tmp/venv-pr31-issue45/bin/python -m pytest -o addopts='' -q -rxX tests/test_agent25_issue45_multicycle.py --disable-warnings` — **9 passed, 6 xfailed in 3.14s; exit 0**. Xfails: five explicit resource-substitution false-success variants and one optional-failure state contradiction.
- Baseline supplemental gate: `PYTHONPATH=. /tmp/venv-agent25/bin/python -m pytest -o addopts='' -q -rxX tests/test_agent25_issue45_multicycle.py --disable-warnings` — **7 passed, 2 skipped, 5 xfailed, 1 failed in 2.83s; exit 1**. The five resource-substitution cases reproduce; optional semantics are unsupported by this baseline; stale-avoid correction test fails on baseline and passes on PR #31.
- Vulnerable main required-skip regression proof: `/tmp/venv-agent25/bin/python -m pytest -o addopts='' -q tests/test_agent25_issue45_composition.py --disable-warnings` — **40 failed, 1 xfailed in 6.97s; exit 1**.
- PR #31 full-suite result at earlier SHA `baa315b885c34e282ea4e8e450498d5459d59db6`: **2299 passed, 2 skipped, 10 xfailed; exit 0**. This full-suite result is **not** for latest head `4346f1f`; I did not rerun the full suite at the newer head.

## Exact limitations and next action

This interim matrix remains weighted toward task/memory outcome truth and resource substitution; it does not yet cover every Issue #45 dimension. Independently exercised now: contradictory current observations across restart, optional failure combined with required success, retry then later success, repeated required skips, resource substitution with memory on/off, and a later verified direct success correcting stale avoid guidance. Still NOT RUN by Agent 25: concurrent execution, a new hard-process-crash chain followed by memory/replanning, and poisoned legacy beliefs tested across multiple retrieval batches/restarts. Agent 6's tests are not counted as Agent 25 reproductions.

**Next:** after Agent 1 publishes the canonical branch and immutable SHA, run the composition matrix against that exact SHA. Include explicit user intent, planned/actual action and resource, external verification, task/goal/episode/memory outcomes, restarts, and subsequent-goal effects in every trace. Keep the unresolved action-substitution regression as a candidate blocker until it stops reproducing. The working source/evidence copied for this interim report is under `docs/coordination/agent-evidence/agent-25/`; prior detailed Round 3 write-up/comment: [PR #31 Agent 25 comment](https://github.com/yashmitvats1-hash/Arion/pull/31#issuecomment-7430545925).

## Direct-publication note

Attempted `gh issue comment 32`; the integration returned `Resource not accessible by integration` (exit 1). Per Issue #32 fallback, I published interim status in the relevant PR #31 conversation: [Agent 25 Issue #45 interim status](https://github.com/yashmitvats1-hash/Arion/pull/31#issuecomment-7433777421). This report is committed and published in [PR #50](https://github.com/yashmitvats1-hash/Arion/pull/50), targeting `coordination/30-agent-work-orders-2026-12-05`. The attempted Issue #32 registry comment was blocked, so the exact report link and response are in the PR #50 conversation per fallback: https://github.com/yashmitvats1-hash/Arion/pull/50#issuecomment-7433801361.
