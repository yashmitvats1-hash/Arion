# Agent 30 — Issue #61 Round 4 assignment and candidate status

Date: 2026-12-05 UTC
Issue: [#61 — Round 4: Canonical reliability candidate and same-SHA validation](https://github.com/yashmitvats1-hash/Arion/issues/61)
Session branch: `arena/6f0ef84a-arion`
Publication PR: [#52](https://github.com/yashmitvats1-hash/Arion/pull/52), target `coordination/30-agent-work-orders-2026-12-05`
Role: report-only; no production/shared-gate changes.

## Assignment read and candidate ref check

Read the live issue with:

```text
gh issue view 61 --repo yashmitvats1-hash/Arion --json number,title,state,url,body,assignees,labels,comments
```

Issue #61 assigns Agent 30 to extend independent external-state checks for wrong-resource writes, wrong database rows, tampered reads, retry after denial/failed HTTP, and stale memory, then validate against Agent 6's exact candidate SHA. It states Agent 6 is authorized to create `candidate/reliability-2026-12-05` from canonical base `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b` and rebase onto main `77dad38ed05e4992a471f86c205a626e96ab81a0`; other agents must not substitute different snapshots.

After reading Issue #61, explicitly checked:

```text
git ls-remote --heads origin refs/heads/candidate/reliability-2026-12-05
```

Result: exit 0, empty stdout (no remote ref). Thus no candidate SHA exists to test at this refresh. Candidate verdict: **NOT RUN**. The base results below are not candidate results and are not CI.

## Existing same-harness coverage on canonical base only

All listed cases use exact source SHA `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b`, in disposable source archives. Full machine output is in `issue45-canonical-base-run.txt`; detailed classifications and fixture/claim comparisons are in `docs/coordination/agent-reports/agent-30-issue45-goal-postcondition-status.md`.

| Issue #61 dimension | Probe(s) | Canonical-base assessment |
|---|---|---|
| Wrong-resource filesystem write | A04 | **FAIL** — requested file absent, `scratch/alien.txt` changed, Arion claimed `completed`. |
| Wrong database row | A16 | **FAIL** — wrong row `case-8` changed, requested row `case-7` unchanged, claim `completed`. |
| Tampered/unverified read | A17 | **FAIL** — wrapper invoked the real read then changed observation from source `TRUTH-17` to `DECOY-17`; output mismatched source while claim was `completed`. |
| Retry after denial / failed HTTP | A12 / A08 | **FAIL / FAIL** — repeated denied goal calls invoked planning twice; HTTP 500 fake route was requested twice. Neither case claimed success. |
| Stale memory | A18 / A20 | **NOT REPRODUCED / PASS** — after source appeared, a fresh read succeeded; prior success on `docs/design.md` did not substitute for explicit `notes.txt`. |
| Positive read control | A19 | **PASS** — independent fixture confirmed the requested file was read. |

Commands and results on this pinned base:

```text
python -m py_compile tests/acceptance/agent30_goal_acceptance.py tests/acceptance/agent30_issue45_probes.py
# exit 0; CPython 3.11.2

# In a disposable tree created with `git archive 97d94d2cc78ebcb517dabb91442d4a4e9627dd5b`:
PYTHONPATH="$snapshot" python tests/acceptance/agent30_goal_acceptance.py
# exit 1; 12 cases; 12 oracle matches; 8 behavioral checks; 2 false-success claims; 0 harness errors

PYTHONPATH="$snapshot" python tests/acceptance/agent30_issue45_probes.py
# exit 1; 4 cases; 4 oracle matches; 3 behavioral checks; 1 false-success claim; 0 harness errors
```

Both runner exits are local acceptance failures by design; they do not indicate CI. The 12-case run's false successes were A04 and A16; the A17–A20 run's was A17. No production code or shared gate was edited.

## Next action

When Agent 6 publishes the designated candidate ref, fetch it and record its immutable SHA before testing. Run both standalone runners against a fresh archive of that exact SHA, preserve the full outputs and environment/exit/count metadata, and update PR #52. Do not test PR #31 or another snapshot as a substitute. Keep PR #52 open and unmerged.

## Subsequent Round 5 update

The candidate-absent statement above is historical, from the Issue #61 refresh. Issue #78 subsequently published frozen candidate SHA `5c505a413de867d485a53ad8d66da5bd097cb9c2`; Agent 30 has now run the 12-case and A17–A20 standalone suites against that exact archived source. Current per-case findings and claims are in `docs/coordination/agent-reports/agent-30-issue78-candidate-validation.md`, with raw output in `docs/coordination/agent-evidence/agent-30/issue78-candidate-run.txt`.
