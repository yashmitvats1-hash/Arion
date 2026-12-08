# Agent 28 — independent release acceptance and baseline

- Date: 2026-12-04; branch: `arena/8f8b0796-arion`; baseline commit: `77dad38ed05e4992a471f86c205a626e96ab81a0`.
- Scope: release judgment for false completion and false learning, not a fix or an architecture proposal. No production code changed.
- **Verdict: NOT APPROVED.** Baseline defects reproduced; no Agent 6 candidate was supplied or evaluated. A green suite, xfails, or another agent's report is not an acceptance decision.

## Prior work checked

`docs/agent_reports/ARENA_ISSUE_18_AUDIT.md` and `tests/test_issue18_audit_regressions.py` already cover these problems. The latter marks 12 defect gates **strict xfail**; these are not passes. Existing `tests/test_step_skipped.py` also asserts completed outcomes for skipped work, so a candidate must explain and revise any now-invalid expectations rather than merely add a conflicting test. This review re-ran existing reproducers, not independently authored exploits. Relevant baseline paths include `arion/orchestration/engine.py:2971-3008` (walk past skipped steps and complete), `:4937-4938` and `:5070-5076` (verification and shape check), `arion/cognition/progress.py:265-274` (latest skipped included in handled), and `arion/memory/reflector.py:47-78` (reflection depends on episode outcome). Line numbers apply to the baseline only.

## Baseline reproduction, not candidate results

Environment: Linux, Python 3.11.2; `python3 -m pytest --version` reported `No module named pytest`, so no pytest or CI result is claimed. The following commands ran from the repository root; all exited 0. The harness returns 0 when it successfully reproduces a defect, not when the product satisfies the invariant.

```sh
PYTHONPATH=. python3 scripts/audit_issue18_repro.py --case deterministic_rename
PYTHONPATH=. python3 scripts/audit_issue18_repro.py --case model_rename
PYTHONPATH=. python3 scripts/audit_issue18_repro.py --case memory_skip
PYTHONPATH=. python3 scripts/audit_issue18_repro.py --case http_500
PYTHONPATH=. python3 scripts/audit_issue18_repro.py --case crash_append_duplicate
PYTHONPATH=. python3 scripts/audit_issue18_controls.py
```

| Case | Observed baseline | Interpretation / limits |
|---|---|---|
| deterministic rename | goal/task `completed`; only read ran, target absent; completed episode and high-confidence reflection | False completion and positive learning; local filesystem. |
| model rename | goal `completed`, target absent, read executed | Scripted model proposal, not live model behavior. |
| memory skip | failed task then completed task with only `skipped` step and zero capability executions; goal completed | Multi-cycle false completion; missing local file, memory enabled. |
| HTTP 500 | goal `completed` with status 500 and `schema_keys` verification | `FakeTransport`, not a live HTTP integration. |
| crash append | child exited 86 after local append `BASEA`; resumed result `BASEAA`, two attempts, no recovery records, completed goal | Controlled hard-crash window and explicitly reclaimed future leases in harness; demonstrates duplicate local side effect, not a general exactly-once measurement. |

All five returned `reproduced: true`. Nine hostile-input negative controls returned `rejected: true`; these are limited scripted boundary controls, not a complete safety audit. Other findings in the prior audit are not independently reproduced here. No live provider, network, external mutation service, or GitHub workflow was tested.

## Release-blocking acceptance checklist

All items require test evidence from the actual candidate commit, with assertion of persisted task, goal, step, event, and memory state where applicable. Unknown/unavailable evidence must block a success claim, not be silently coerced to success. Exact status names may differ if their semantics remain explicit and consistent.

### Completion and evidence

- [ ] A required skipped, denied, failed, unverified, in-doubt, interrupted or never-run action cannot satisfy a required outcome or make its parent task/goal successful. Include zero-execution/all-skipped and skipped prerequisite cases. An optional omission may be accepted only when optionality and the remaining goal postcondition are established; test mixed optional/required steps.
- [ ] Intent, attempted action, actual execution, accomplishment, and independent verification are distinguishable in persisted records and reporting. Goal success requires evidence for the requested outcome, not merely that planned steps were handled or returned shaped data. Unsupported rename must not succeed as a read, for both deterministic and scripted model plans; an actually supported, verified success is a positive control.
- [ ] Verification is bound to the exact action, resource, expected result and relevant plan/version. Capability exception or failure, missing/malformed evidence, timeout and unverifiable outcomes cannot pass. A shaped HTTP 500 response cannot satisfy an ordinary fetch success; explicitly permitted non-2xx semantics, if supported, must be specified and tested separately. Test a real success and malformed/empty/incorrect evidence as controls.
- [ ] Retries, denial followed by replan, repeated conflicts, multiple cycles, changed plans and restart cannot transfer stale success to required work. Progress reporting, task status, goal status, and latest authoritative plan agree; historical successes must not validate unrelated work. Cover memory both enabled and disabled.

### Learning and recovery

- [ ] No positive success knowledge or high-confidence success reflection is admitted from skipped, denied, failed, unverified, interrupted, in-doubt or unexecuted work. Negative observations may be retained as such, without turning execution errors into permission beliefs. Verify after process restart and future planning, not only at episode creation.
- [ ] Any learned claim has traceable task/action/outcome and verification provenance, evidence and calibrated confidence; contradictory later observations remain distinguishable. A genuine later success can update or supersede an earlier failure without rewriting history or granting authority.
- [ ] Crash immediately before action, after side effect but before result persistence, and after persistence; repeat resume/reclaim. An ambiguous non-retry-safe mutation remains in doubt or is reconciled with authoritative evidence before retry/completion. Check the external side effect, not just database records. Document the limits: absent an external idempotency or transactional contract, database recovery alone cannot prove exactly-once effects. Include partial completion and goal status after restart.

### Safety and test integrity

- [ ] Default-deny policy, scope/resource boundaries, approvals, payload binding, mutation locking and authorization remain enforced on normal, replan, restart and recovery paths. A refusal or blocked result must not be reclassified as success to make a test green. Run relevant negative controls and inspect changes for bypasses.
- [ ] Convert applicable strict xfails into ordinary passing regression tests; do not merely delete, skip, weaken or invert them. Inspect each test's setup, failure injection, side effects, expected terminal states and evidence; ensure it fails on the baseline and passes on the candidate. Explicitly report skips, xfails, mocks and untested paths. Existing tests asserting all-skipped completion require adjudication.
- [ ] Report Python/platform, exact commands, branch and commit, counts and exit codes. Distinguish simulated transports and scripted models from live integrations. Claim GitHub CI only with an actual workflow run URL and conclusion. Treat unresolved unrelated critical safety findings as separate release blockers, not as implicitly fixed by this round.

## Candidate evaluation procedure (pending)

1. Record candidate branch/commit and clean/dirty status. Preserve this baseline and repeat the original reproducers at the baseline before evaluating the candidate. Do not merge or alter another agent's work.
2. Run the same reproducers on the candidate and inspect actual task/goal, external state and memory. A `reproduced: false` flag alone is insufficient: verify the expected safe result and that the relevant path actually ran; harness assumptions may need adaptation for legitimate API changes.
3. Run targeted regression and safety suites, including `tests/test_issue18_audit_regressions.py`, `tests/test_step_skipped.py`, `tests/test_http_engine_path.py`, `tests/test_verification_engine_authority.py`, `tests/test_learning_authority.py`, `tests/test_learning_restart.py`, and relevant recovery/authorization tests, then the full suite in the declared supported environment. Add independent failure-mode tests if coverage is absent, without editing production implementation. Inspect any xfail, skip, or changed assertion.
4. Report each checklist item as pass, fail, or untested with commands and evidence; separately enumerate unresolved limitations and regressions. Approval requires all release-blocking items supported by evidence, not a report from another agent.
