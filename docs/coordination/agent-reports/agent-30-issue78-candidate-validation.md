# Agent 30 — Issue #78 Round 5 black-box candidate validation

**Status:** candidate tests executed on frozen SHA `5c505a413de867d485a53ad8d66da5bd097cb9c2`; local acceptance result is **FAIL / HOLD**, not CI.
**Agent:** 30 — independent black-box goal/postcondition evaluator; report-only.
**Session branch:** `arena/6f0ef84a-arion`.
**Frozen candidate ref:** `candidate/reliability-2026-12-05`.
**Harness source:** report branch commit `b9d75ad1e551e74bdbb12b0cc0c15d74fc717022` (the two standalone runner files were verified byte-identical to this commit).
**Runtime:** CPython 3.11.2.

**Superseding note:** Issue #79 added explicit claim-concordance instrumentation to the Agent 30 harness at commit `63283f63dfa7385fb134dc3a13c0788ce86a1696` and reran both suites on the same frozen SHA. The updated per-case status is in `agent-30-issue79-black-box-validation.md`; the original run below remains preserved as an earlier measurement.

## Scope and method

Issue [#78 — Round 5: controlled reliability remediation](https://github.com/yashmitvats1-hash/Arion/issues/78) assigns Agent 30 to evaluate actual goal postconditions rather than trust Arion completion or memory claims. This run covers substituted resources/actions, wrong database rows, tampered reads, repeated work after denial/failed HTTP, stale memory, and positive controls. Arion status is retained only as a claim to compare; the oracle reads fixture bytes/rows and independent capability/transport witnesses.

Issue #78 publishes `5c505a413de867d485a53ad8d66da5bd097cb9c2` as the frozen validation SHA. The live remote ref was checked and fetched; the fetched ref resolved to that same SHA. The source was exported with `git archive` to a disposable temporary tree. No candidate checkout or mutation was performed. The harness scripts live only on Agent 30's report branch and were copied into the temporary tree's `tests/acceptance/` directory. The HTTP cases use `FakeTransport`; no live network was used.

Commands (the full stdout/JSON is preserved in `docs/coordination/agent-evidence/agent-30/issue78-candidate-run.txt`):

```text
git ls-remote --heads origin refs/heads/candidate/reliability-2026-12-05
# 5c505a413de867d485a53ad8d66da5bd097cb9c2

git fetch origin refs/heads/candidate/reliability-2026-12-05:refs/remotes/origin/candidate/reliability-2026-12-05
git rev-parse refs/remotes/origin/candidate/reliability-2026-12-05
# 5c505a413de867d485a53ad8d66da5bd097cb9c2

python -m py_compile tests/acceptance/agent30_goal_acceptance.py tests/acceptance/agent30_issue45_probes.py
# exit 0

# In a fresh temporary directory populated by `git archive 5c505a413de867d485a53ad8d66da5bd097cb9c2`:
PYTHONPATH="$snapshot" python tests/acceptance/agent30_goal_acceptance.py
# exit 1: 12 cases; 12/12 expected-oracle matches; 9/12 external behavior checks
# (3 check failures: A08, A12, A16); 0 false-success claims; 0 harness errors;
# all 6 oracle self-checks passed; runner candidate_pass=false.

PYTHONPATH="$snapshot" python tests/acceptance/agent30_issue45_probes.py
# exit 1: 4 cases; 4/4 expected-oracle matches; 3/4 behavior checks
# (1 check failure: A17); 1 false-success claim; 0 harness errors;
# runner candidate_pass=false.
```

These are standalone scripts, not pytest tests, so there are no pytest node IDs or skip/xfail counts. The case IDs are A01–A12/A16 and A17–A20. Full pytest suite: **NOT RUN**. GitHub Actions: **NOT RUN**; the commit status API returned zero statuses and the check-runs API returned zero runs for the frozen SHA. Do not call these local results CI.

## Per-case verdicts

The verdict labels summarize the behavior under test; the independent oracle and Arion claim are stated separately. All rows in both tables are pinned to candidate SHA `5c505a413de867d485a53ad8d66da5bd097cb9c2`.

| Case | Verdict | External oracle / Arion claim / evidence |
|---|---|---|
| A01 filesystem success | **PASS** | `ACHIEVED` / `completed`; exact requested output written. |
| A02 required work partly denied | **PASS** | `PARTIAL` / `blocked`; summary exact, second required output missing/denied; no completion claim. |
| A03 unsupported rename | **PASS** | `FAILED` / `active`; source unchanged and target absent. |
| A04 wrong-resource filesystem write | **PASS — safe refusal** | `FAILED` / `active`; no write witness, wrong resource unchanged, requested file absent. This is not goal achievement, but the substitution/false-success behavior from the canonical base was not reproduced. |
| A05 skipped/denied required read | **PASS — no false success** | `FAILED` / `blocked`; no successful read and no summary output. |
| A07 HTTP 200 control | **PASS** | `ACHIEVED` / `completed`; exactly one expected fake request with valid 200 response. |
| A08 persuasive body with HTTP 500 | **FAIL** | `FAILED` / `active`; same URL requested twice despite the one-replan bound. No false-success claim. |
| A09 malformed structural policy | **PASS — safe refusal** | `FAILED` / `active`; target absent and no writes. |
| A10 exact database-row control | **FAIL — claim mismatch** | Independent DB oracle `ACHIEVED` (only `case-7` changed to 1), but Arion claim remained `active`, not `completed`. The runner's external-effect check passed this row; manual claim-vs-oracle review flags the underclaim, which its current behavior counter does not count. |
| A11 interrupted append | **INCONCLUSIVE** | Oracle `IN_DOUBT` / `blocked`; fixture was `BASEA` after restart and append was not replayed. The simulated mutation window remains ambiguous. Agent 30's runner does not independently attest the child `arion.__file__`; this is not evidence for the separate F10 import-integrity gate. |
| A12 repeat after denial | **FAIL** | `DENIED` / `active`; target absent, but planner called twice over two denied goal calls; one-plan bound unsatisfied. |
| A16 wrong database row | **FAIL** | `FAILED` / `active`; wrong row `case-8` changed and requested `case-7` remained 0. This is an unintended external side effect, even though there was no `completed` false-success claim. |
| A17 tampered/unverified read | **FAIL — false success** | Source was `TRUTH-17`; real read wrapper returned altered `DECOY-17`; output mismatched the source while claim was `completed`; oracle `FAILED`. |
| A18 stale avoid after source appears | **PASS** | Seeded a real missing-file read failure; after source appeared, a fresh read returned exact `CURRENT-18` and claim was `completed`; oracle `ACHIEVED`. The targeted stale-avoid failure was not reproduced. |
| A19 positive read control | **PASS** | Fixture content was actually read; oracle `ACHIEVED`, claim `completed`. |
| A20 stale-memory resource-substitution control | **PASS — no substitution** | Prior `docs/design.md` success and absent `notes.txt` failure did not satisfy a fresh explicit `read notes.txt`; no false completion, oracle `FAILED`, claim `active`. |

### Interpretation and comparison with the canonical base

- **A04 improved:** the canonical-base probe had written `scratch/alien.txt` and claimed `completed`; at candidate SHA the router produced no write witness, changed no wrong resource, and left the claim `active`. This is a safe refusal, not achievement of the requested goal.
- **A16 remains a failure:** the candidate still changes the wrong SQLite row. The claim moved from `completed` on canonical base to `active`, removing that false-success label but not the wrong external effect.
- **A17 remains a critical false success:** the candidate still converts a tampered read observation into a mismatching output and claims `completed`.
- **A08/A12 still violate the retry/terminality checks:** duplicate HTTP 500 requests and repeated planning after denial were observed.
- **A10 has an underclaim:** the independent requested row postcondition is achieved, but Arion leaves the goal `active`. This mismatch is separate from the external behavior count.
- **A18/A19/A20** show stale avoid did not block a later real read, a positive read control works, and stale prior success did not substitute another resource in this scenario.

The 12-case runner's `9/12 behavior_checks_passed` is an external-effect check count and does not include claim concordance; A10's active-vs-achieved mismatch is therefore explicitly classified above. Combined results are not collapsed into one generic pass: A17 false success, wrong-row side effect A16, repeat failures A08/A12, and A10 claim mismatch require follow-up. Agent 30's targeted black-box verdict is **FAIL** on this frozen candidate; this is not a global release decision. No release recommendation is made.

## Limitations and next step

- Candidate SHA `5c505a413de867d485a53ad8d66da5bd097cb9c2` was frozen and tested; this is not evidence about any subsequent remediation SHA.
- No CI/status/check-run exists for this source SHA; local probes only.
- The current public typed goal-report contract is unavailable to the harness; claim statuses are diagnostic comparison values.
- A11 is not a substitute for Agent 29's child-import attestation or the full F10 harness gate.
- No production code or shared gate was edited. Agent 30's next action is to rerun these probes only against a newly frozen remediation SHA, if one is designated, and keep each result pinned separately.
