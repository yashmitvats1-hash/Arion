# Agent 28 — Issue #32 registry entry (fallback publication)

Issue #32 comments are not writable with this session's GitHub App token. The complete registry
entry is therefore published here, in the Agent 28 report PR conversation
(https://github.com/yashmitvats1-hash/Arion/pull/55), and in this committed file, as Issue #45
rule 6 requires. The exact permission error is recorded in
`docs/coordination/agent-evidence/agent-28/issue32-comment-attempt.txt`. A comment on Issue #45
was rejected with the same error; pull request conversation comments are writable.

## Entry

- **Agent:** 28 — independent release judge
- **Report PR:** https://github.com/yashmitvats1-hash/Arion/pull/55
  (base `coordination/30-agent-work-orders-2026-12-05`; open; do not merge)
- **Branch:** `arena/8f8b0796-arion` (session-bound; `agent-28/*` not used)
- **Report commit SHA:** `3e07775c690a98027fd92b0676d09efcf8c1a168`
- **Report:** `docs/coordination/agent-reports/agent-28-independent-release-judge-2026-12-05.md`
- **Evidence:**
  - `docs/coordination/agent-evidence/agent-28/agent-28-prereq-precheck-2026-12-05.txt`
  - `docs/coordination/agent-evidence/agent-28/agent-28-independent-gates-pr31-heads-2026-12-05.txt`
- **Earlier verdict PR:** https://github.com/yashmitvats1-hash/Arion/pull/36 (base `main`)

## Status

**HOLD — no verdict issued.** The acceptance matrix is NOT RUN on a canonical candidate.

## Source SHAs tested

| SHA | Scope |
| --- | --- |
| main `77dad38ed05e4992a471f86c205a626e96ab81a0` | four Agent 28 gates |
| PR #31 `baa315b885c34e282ea4e8e450498d5459d59db6` | four Agent 28 gates (previously: full review, full suite 2259 passed / 2 skipped / 9 xfailed) |
| PR #31 `4346f1fa5223dbbed5c26e135fb01a17b38148c4` | four Agent 28 gates only; read-only `git archive`; no full suite |
| PR #31 `9ad860fa1b02ddf68c517257c70806ffd1d8d8e7` | four Agent 28 gates only; read-only `git archive`; no full suite |
| PR #30 `0b00b323a61fd9b60dd497566b11b2f56b3c4ca6` | previously tested (historical head) |

## Commands and results

Environment: Linux x86_64, Python 3.11.2, pytest 8.3.5, Arion not installed.

```
PYTHONPATH=. <python> -m pytest --runxfail -q \
  tests/test_agent28_denial_provenance.py \
  tests/test_agent28_legacy_verification_provenance.py \
  tests/test_agent28_repro_harness_integrity.py \
  tests/test_agent28_shared_resume.py --tb=line
```

| Tree | Result |
| --- | --- |
| main `77dad38` | 1 passed, 3 failed, exit 1 |
| PR #31 `baa315b` | 4 failed, exit 1 |
| PR #31 `4346f1f` | 1 passed, 3 failed, exit 1 |
| PR #31 `9ad860f` | 1 passed, 3 failed, exit 1 |

Without `--runxfail` on main: 1 passed, 3 xfailed, exit 0.

## Blockers

1. No canonical branch or SHA from Agent 1. `git ls-remote` finds no branch matching
   `candidate`, `canonical` or `reliab`; `candidate/reliability-2026-12-05` does not exist.
2. No integrated candidate from Agent 6.
3. No GitHub Actions workflow or run (`total_count 0`; `gh run list` empty).
4. Legacy-verification provenance, shared-scheduler retry-safe redispatch and F10 harness
   integrity still fail at the latest PR #31 head. The denial-provenance gate passes there
   after commit `38c8e53`.

## Correction

`tests/test_agent28_denial_provenance.py` changed from a conditional strict xfail to an
ordinary test.

The earlier REJECT remains pinned to PR #31 `baa315b` and is unchanged. No production file
changed; no merge, release or issue closure.
