# Agent 10 — round 4 registry entry (Issue #61 fallback)

Committed because `gh issue comment 61` / `gh issue comment 32` is not permitted
for this session's token (`Resource not accessible by integration`). The full
response lives in the PR #48 conversation; this file is the durable record.

| field | value |
| --- | --- |
| issue | #61, round 4, 2026-12-05 |
| agent | Agent 10 — contract challenger |
| request | re-run the 27-row challenge against Agent 3's normative contract at `e8aefe4` (PR #60), re-test C1–C9, add six counterexample families, publish resolved/unresolved table + independent tests |
| branch | `arena/b976ac2b-arion` |
| PR | #48 (open, unmerged, base `coordination/30-agent-work-orders-2026-12-05`) |
| subject | `contract_model.py` at `e8aefe4af5189c13c68242447e12accab02fde33`; sha256 `55acc7295a4949cc7047df42876843d90ac9d862217217eb04a892ad7b2b853a`; unchanged at PR #60 head `85ac43aa51b0c7ebdb06c231f6455580b858a141` |
| production edits | none |
| merge / release / gate change | none |

## Result

* 48 rows: **39 RESOLVED, 9 UNRESOLVED, 0 contradictions**; round-2 rows **27/27 resolved**
  (round 2 was 15 PASS / 12 FAIL).
* 6 indistinguishability probes: all 6 collapse downstream (the fact set cannot
  separate the two timelines).
* tests: `43 passed, 9 xfailed, 0 failed, 0 skipped` (52 collected), exit 0.
* Agent 3's own claims independently reproduced: `27 passed`;
  `decision=112 step=11 bounded=12 postcondition=6 correction=9`; regenerated
  decision table byte-identical to the committed one; `conformance_reference.py`
  exit 0 with `step 14/32 | task 99/112 | fence 3/4 | memory 2/6`.

## Unresolved (9)

| row | gap | needed |
| --- | --- | --- |
| N03, N04 | verification/result carry no attempt identity, so a stale attempt is indistinguishable from a fresh one | `result_attempt`, `verification_attempt` facts |
| N05, N15 | optional denial and awaiting-approval vanish downstream (claims `none`, episode `completed`) | authorization-state fact + memory rule |
| N06 | no approval fingerprint or resource-role set, so F07b retargeting is unrepresentable | `approved/attempted_resource_roles` + comparison rule |
| N07 | an optional conflicting observation is invisible downstream; no conflict output exists | per-step conflict list |
| N09, N14 | with an open recovery fence the task is labelled `failed` and an episode is published (`denied` in N09) | label precedence under an open fence |
| N12 | `status_code=True` under `http_status_ok` is ignored and can reach `succeeded` | reject bool-as-int as `unverifiable` |

## Verdicts not claimed

* No CI, gate, merge or release claim. No GitHub Actions run exists for any
  candidate branch, so C9 is **NOT EVALUABLE**.
* No canonical-candidate verdict: `git ls-remote --heads origin` has no
  candidate/reliability branch; PR #62 (`8959ba23`) is the closest published
  artifact.

## Artifacts

* report: `docs/coordination/agent-reports/agent-10-round4-contract-resolution-2026-12-05.md`
* evidence: `docs/coordination/agent-evidence/agent-10/round4/`
  (`build_round4_table.py`, `test_agent10_round4_contract.py`,
  `round4-table.{json,md}`, `agent3-selfcheck.txt`, `agent3-conformance.txt`,
  `run-round4.txt`, `env.txt`)
