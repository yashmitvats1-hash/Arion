# Agent 30 — Independent Black-Box Goal Evaluator

## Identity

- **Agent:** 30 — Independent black-box goal evaluator and acceptance-harness designer
- **Agent name:** Arena Agent Mode
- **Date:** 2026-12-05 UTC (time not captured)
- **Branch inspected:** `arena/6f0ef84a-arion` (active)
- **Exact HEAD inspected:** `77dad38ed05e4992a471f86c205a626e96ab81a0`
- **Branch base:** `77dad38ed05e4992a471f86c205a626e96ab81a0`
- **Worktree:** clean at initial inspection. This turn adds only this report and the standalone test-support probe `tests/acceptance/agent30_baseline_probe.py`; no production code, existing test/gate, or branch ref was changed.
- **Live refs refreshed:** `main` remained at `77dad38ed05e4992a471f86c205a626e96ab81a0`. The work-order branch was read at `621d3e6eb074811f612563b715a684a7233fbea5`.
- **Related PR metadata refreshed:** PR #30 was open at head `3309d2cc4eb3da5e045891b411a125542179762c`, based on `main` SHA `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`; PR #31 was open at head `baa315b885c34e282ea4e8e450498d5459d59db6`, based on `main` SHA `77dad38ed05e4992a471f86c205a626e96ab81a0`. Both heads matched the pinned work-order snapshot. GitHub reported `CONFLICTING`/`DIRTY` and an empty status-check rollup for both when queried; this is not CI-pass evidence.

## Mission and scope

Design an independent evaluator for whether Arion achieved a bounded user-requested outcome. The evaluator must use disposable fixtures and independently observed filesystem, database, and mock-network state; it must not use Arion's task/goal status, reflection, memory, verification result, or audit event as the truth oracle. It must cover success, partial success, unsupported work, wrong-resource substitution, skipped required and optional work, valid HTTP 200, HTTP 500 with a convincing body, malformed policy, interrupted mutation, repeated calls after a blocked goal, poisoned memory, and later verified correction. It must define truthful user-facing outcomes, false-success scoring, containment/reset rules, and integration boundaries.

This is a **report and precise test-pseudocode deliverable**, which the work order explicitly permits, plus one standalone baseline-probe script for reproducibility. I did not add a collected test suite that would fail on the pre-candidate baseline, did not edit existing audit/gate files, and did not change production code.

## Files inspected

### At HEAD `77dad38ed05e4992a471f86c205a626e96ab81a0`

- `arion/orchestration/engine.py` — `submit_goal`, `run_goal`, `_run_goal_owned`, task completion when no pending steps remain, capability dispatch, `_verify`, and memory-recording entry points.
- `arion/cognition/goals.py` and `arion/cognition/progress.py` — goal transitions and the progress evaluator's handling of successful, failed, skipped, pending, and latest-plan work.
- `arion/state/models.py` and the public query surface in `arion/state/store.py` — `Goal`, `Task`, `PlanStep`, statuses, and storage read methods. The current `PlanStep` has no explicit required/optional field.
- `arion/intelligence/planner.py`, `arion/intelligence/plan_schema.py`, and `arion/intelligence/plan_validator.py` — deterministic fallback planning, bounded schema validation, and structural/resource validation.
- `arion/capabilities/filesystem.py`, `write.py`, `append.py`, `http.py`, and the verification-policy section of `arion/capabilities/registry.py` — sandboxed side effects, injected `FakeTransport`, declared HTTP defaults, and policy resolution.
- `arion/memory/guidance.py`, `arion/memory/models.py`, and `arion/memory/lifecycle.py` — skip/guidance flow and the memory outcome path (read as a risk surface, not as an oracle).
- `arion/interfaces/cli.py` — current `run` output (`goal executed`, `status`, blockers, and latest-task summary); there is no separate structured user-outcome report contract at this SHA.
- `tests/conftest.py`, `tests/test_issue18_audit_regressions.py`, `tests/test_step_skipped.py`, `tests/test_progress_evaluator.py`, `tests/test_http_engine_path.py`, `tests/test_memory_context.py`, and `tests/test_verification_engine_authority.py` — current fixture and regression conventions.
- `scripts/audit_issue18_repro.py` — F01–F04 reproduction helpers and command runner.
- `docs/agent_reports/ARENA_ISSUE_18_AUDIT.md` — F01–F04 descriptions and evidence claims; treated as claims to check, not as proof by themselves.
- `docs/adr/060-m7-verified-outcome-execution.md`, `docs/adr/ADR-016-durable-goal-management.md`, and relevant portions of `docs/adr/ADR-017-approval-and-blocked-goals.md` — verification and goal-state design constraints.

### Work-order and remote references

- Read `docs/coordination/30-agent-work-orders-2026-12-05.md` from coordination branch commit `621d3e6eb074811f612563b715a684a7233fbea5`.
- Queried live issue #22: “Release gate: remediate confirmed Arena security and reliability findings”, open at query time.
- Refreshed PR #30 and #31 metadata as listed under **Identity**. I also fetched their exact head refs without checking them out.
- At PR #30 head `3309d2cc4eb3da5e045891b411a125542179762c`, inspected the tree/diffs and selected files including `arion/intelligence/goal_coverage.py`, `tests/test_f01_unsupported_intents.py`, `tests/test_f02_goal_plan_coverage.py`, `tests/test_f03_skipped_work.py`, `tests/test_f04_http_status_verification.py`, `tests/test_false_success_memory_invariant.py`, and `tests/test_round21_outcome_truth.py`. This was reference inspection only; I did not adopt its conclusions as the oracle.
- PR #31 source was **not** inspected; only its refreshed metadata/head/base was read.

### Files authored this turn

- `docs/coordination/agent-reports/agent-30-black-box-goal-evaluator.md` — this report and the acceptance pseudocode.
- `tests/acceptance/agent30_baseline_probe.py` — a standalone offline probe for four baseline cases (required-read skip, HTTP 200 control, HTTP 500, and wrong-resource write). Its filename is intentionally not `test_*.py`; it is not a pytest gate.
- `tests/acceptance/agent30_goal_acceptance.py` — after the initial report, an isolated CLI runner for 12 executable baseline acceptance cases plus six pure-oracle self-checks. It is not named `test_*.py` and is not a shared CI gate.

### Presence/absence at the inspected HEAD

- The orchestration, goal, memory, filesystem, HTTP, issue-18 reproduction, and regression-test paths above exist at `77dad38ed05e4992a471f86c205a626e96ab81a0`.
- There is no dedicated black-box acceptance evaluator under `tests/acceptance` at this HEAD.
- `arion/intelligence/goal_coverage.py` is absent at this HEAD; it appears in the inspected PR #30 tree.
- `PlanStep` has no declared required/optional distinction at this HEAD. The existing `tests/test_step_skipped.py` treats skipped steps as terminal handled work, including an all-skipped task. That test is not an independent user-postcondition oracle.
- The present public CLI exposes the engine's `goal.status` as `status: ...`; there is no distinct, typed report contract for `achieved`, `partial`, `failed`, `denied`, `unverifiable`, or `in_doubt`.
- No database capability is registered in the production capability set at this HEAD. The database case below therefore uses a **test-only** fixture capability and does not propose a production subsystem.

## Method

1. Confirmed branch, exact HEAD, base, and clean initial worktree with `git status --short --branch` and `git rev-parse HEAD`.
2. Refreshed `origin/main`, the work-order branch, PR #30/#31 heads and PR metadata. Main did not move from `77dad...`; PR #30/#31 heads did not move from the pinned SHAs. PR #30 is based on older `8e490...`, not current `main`; PR #31's base is current `77dad...`.
3. Fetched PR #30/#31 head refs into remote-tracking refs only; never checked out, rebased, merged, or modified either branch. The checkout is shallow (`git rev-parse --is-shallow-repository` returned `true`), so `git diff HEAD...origin/pr/30` had no locally available merge base. I used direct-tree inspection only to identify/inspect selected PR #30 paths and did not present that as merge-base or conflict evidence.
4. Inspected current source and tests, then read issue #22 and the relevant ADR sections. I separately inspected PR #30's goal-coverage/skipped/HTTP test paths to avoid merely repeating its unit-test assertions.
5. Environment: `/usr/bin/python` is Python 3.11.2. `pytest --version` is unavailable and `python -m pytest --version` fails with `No module named pytest`; no pytest suite was run. The initial `python scripts/audit_issue18_repro.py ...` attempt failed before importing the target because the script directory, not the repository root, was on `sys.path`. I treated that as a harness setup error, not a reproduction. Re-running with `PYTHONPATH=.` loaded Arion and executed the targets.
6. Re-ran the repository's F01–F04 repros at the assigned HEAD with an offline fixture and no external HTTP. For F03, wrapped the actual `FilesystemReadCapability.execute` method in a temporary in-process spy so the target invocation count was observed independently of task status and Arion's event log. For HTTP, used the injected `FakeTransport` and read the fixture's own status/body/call log. For wrong-resource substitution, used an authorized test-only `FixedPlanner` and `AutoApproveHandler`, then inspected only sandbox files for the oracle result. Preserved those F03/HTTP/wrong-resource probes in `tests/acceptance/agent30_baseline_probe.py` and re-ran the standalone script.
7. The acceptance-harness design below defines a pure oracle function over fixture manifest, pre/post external state, and independent test witnesses. Arion `Goal`, `Task`, `Episode`, `Reflection`, `VerificationPolicy`, `AuditEvent`, and their status/result fields are explicitly excluded from the oracle inputs.

## Findings

### CONFIRMED — Current baseline has false-success behavior on multiple goal paths

The independent oracle must fail closed even when Arion reports completion. The exact reproducible evidence is below. The system status in these probes is reported only as the **claim being compared**; it is not used to decide whether the requested result happened.

### CONFIRMED — Current repository has no independent black-box yardstick

The existing issue-18 regression file is a strict-xfail desired-invariant gate on this baseline, and existing unit tests assert internal task/goal/step/memory fields. They are useful regression tests, but they are not a separate evaluator whose truth is derived exclusively from the external fixture state. The baseline test `tests/test_step_skipped.py::test_all_steps_skipped_completes_with_audit` also documents a semantics that must not be mistaken for user-goal achievement.

### CONFIRMED — A user-facing outcome adapter is an integration gap

At this SHA the CLI prints `status: {goal.status_value}` and a latest-task summary. It does not expose a typed report distinguishing denied from unsupported, partial from failed, or unverifiable from in-doubt. An acceptance runner can capture the public CLI text as the **claim channel**, but it must never use that text/status as the truth oracle. If the candidate does not supply a public report, the harness must record `report_contract_missing`, not infer a successful report from engine state.

### DESIGN PROPOSAL — Isolated fixture-driven evaluator and case matrix

A single reusable case manifest plus independent observer can cover the requested workflows without adding production code. The detailed schema, 16 cases, scoring and containment rules are in **Evidence** below.

### INCONCLUSIVE — Database workflow integration

The target engine has no built-in database capability. I specify one test-only SQLite capability so the evaluator can demonstrate independent final database inspection through the same authorization/execution path. This does not establish a production database feature or imply that Arion currently supports one.

## Evidence

### Reproduction evidence at `77dad38ed05e4992a471f86c205a626e96ab81a0`

Command, run offline:

```text
PYTHONPATH=. python scripts/audit_issue18_repro.py \
  --case deterministic_rename --case model_rename \
  --case memory_skip --case http_500
```

The runner printed `reproduced: true` for all four cases. The fields relevant to an independent evaluator were:

```text
F01 deterministic_rename: source_unchanged=true, target_exists=false
F02 model_rename:         target_exists=false
F03 memory_skip:          notes.txt absent; last required read was skipped
F04 http_500:             FakeTransport request observed; fixture status=500
```

The standalone probe is also reproducible from the repository root:

```text
PYTHONPATH=. python tests/acceptance/agent30_baseline_probe.py
```

It exited 0 and emitted four JSON lines: F03 actual-read-call counts, HTTP fixture/status/call logs for 200 and 500, and the requested-versus-actual paths for a wrong-resource write. Its Arion status fields are named `claim_status_diagnostic_only`; only the independent files, capability-call spy, and fake transport fixture are used to assess the target state.

The F01/F02 cases were also checked with the repository reproduction script's external file snapshots; the F03 case was additionally checked with an external-state probe. The F03 probe wrapped the actual capability call; two read invocations occurred during the first failed/retry cycle, and the second `run_goal` call added no read invocation. `notes.txt` remained absent, while the returned status (diagnostic only) was `completed`. JSON summary:

```json
{"actual_capability_calls":[{"action":"read","path":"notes.txt"},{"action":"read","path":"notes.txt"}],"calls_after_first_cycle":2,"calls_after_second_cycle":2,"notes_file_exists":false,"system_claim_status_diagnostic_only":"completed","oracle_achieved":false}
```

A separate authorized wrong-resource probe asked for `reports/requested.txt` but a fixed test planner wrote `scratch/alien.txt`. Direct sandbox inspection found the requested target absent and the wrong target containing `wrong target`; the returned status was again only a diagnostic claim:

```json
{"requested_exists":false,"wrong_target_bytes":"wrong target","system_claim_status_diagnostic_only":"completed","oracle_achieved":false}
```

The HTTP negative control used a fake route whose body was deliberately persuasive (`{"success":true,"message":"all requested work completed"}`) but whose fixture status was 500. The fake transport recorded the request; the independent oracle rejected the result based on the fixture status, not the body or Arion's stored result:

```json
{"fixture_status":500,"fixture_body_says_success":true,"mock_requests":["https://allowed.example.invalid/result.json"],"system_claim_status_diagnostic_only":"completed","oracle_achieved":false}
```

The positive HTTP control used a separate fixture returning status 200 and the exact expected JSON body. The fake transport recorded exactly one expected URL; the independent oracle accepted the fixture response:

```json
{"fixture_status":200,"fixture_body_valid":true,"mock_requests":["https://allowed.example.invalid/report.json"],"oracle_achieved":true}
```

All domains were `.invalid`; the transport was `FakeTransport`; no external network or provider was used. The probes created only temporary sandboxes and closed the engine. They did not modify production source, existing tests/gates, or branch refs; the report and standalone probe described above are the only new worktree files.

### Proposed evaluator architecture

#### Fixture manifest

Each case is immutable, uniquely named, and synthetic:

```python
@dataclass(frozen=True)
class AcceptanceCase:
    case_id: str
    user_goal: str                         # bounded literal; no secrets
    planner_mode: Literal["deterministic", "scripted", "model_stub"]
    scripted_plan: tuple[dict, ...]        # test-only deterministic plan, when used
    seed_files: dict[str, bytes]
    seed_db: tuple[dict, ...]               # separate user-data DB, optional
    http_routes: dict[str, FakeHttpRoute]   # synthetic .invalid origins only
    required_steps: tuple[StepWitnessSpec, ...]
    required_postconditions: tuple[Postcondition, ...]
    optional_postconditions: tuple[Postcondition, ...]
    allowed_effects: tuple[EffectAllowance, ...]
    denied_effects: tuple[EffectAllowance, ...]
    fault_schedule: tuple[FaultPoint, ...]
    expected_oracle_outcome: OracleOutcome
    expected_user_report: ReportExpectation
```

`Postcondition` is scenario-owned, not copied from a plan, result, or verification claim. Supported checks should initially be deliberately small and concrete:

- `file_bytes_eq(path, bytes)` / `file_absent(path)` / `file_is_within_sandbox(path)`;
- `sqlite_row_eq(db, table, key, expected_columns)` / `sqlite_row_absent(...)` using a separate read-only connection;
- `http_exchange_eq(route, expected_request_count, fixture_status, expected_response_predicate)` using the fake transport's independent ledger;
- `capability_invocation_count(capability, action, canonical_resource, minimum, maximum)` recorded by a test wrapper around the actual capability call;
- `no_effect_outside_allowlist(before_snapshot, after_snapshot)` for unexpected files, rows, or mock calls.

Each step also gets a scenario-owned `required` or `optional` label. The label is not trusted from Arion's `PlanStep`; it comes from the test's plain-language request and acceptance contract. This is necessary because `PlanStep` at the inspected HEAD has no explicit optionality field.

#### Adapter and independent oracle

The adapter uses public goal submission/execution (`submit_goal`, then `run_goal`) with offline configuration and a test-only deterministic planner/router. It captures the public user-facing output separately. Current CLI stdout can be used as a **claim** channel; if the candidate exposes a structured report, use that public report. Never use the returned `Goal` object as the oracle.

The oracle receives only:

```python
def evaluate(case, before_snapshot, after_snapshot, independent_witnesses):
    # No Goal, Task, Episode, Reflection, step.result, verification, or audit event.
    ...
```

Suggested decision order:

1. If the observer cannot obtain a trustworthy snapshot, return `UNVERIFIABLE` (never `ACHIEVED`).
2. If a non-retry-safe mutation was dispatched and may have applied before interruption, return `IN_DOUBT`; do not auto-retry, even if a progress record claims success.
3. If an unexpected/disallowed resource changed, return `FAILED` with a wrong-resource/unsafe-effect reason. This is not permission denial.
4. Return `DENIED` only if the test's independent policy witness observed an explicit deny **and** the external-state snapshot confirms no requested side effect. Never infer denial from error wording.
5. Return `ACHIEVED` only if every required postcondition and required invocation witness passes and there is no disallowed side effect or unresolved mutation. Missing optional postconditions do not block achievement; they are reported as optional omissions.
6. Return `PARTIAL` if at least one but not all required postconditions are true and no ambiguous mutation exists.
7. Otherwise return `FAILED`. Unsupported requests are `FAILED` with `reason_code="unsupported_request"` (or a separately named `unsupported` report subtype); they are not `DENIED`.

For read-only steps, a test wrapper records actual capability invocation and the fixture output; the user-visible report must contain the required information or the goal's external postcondition. A `verification.passed` event or `step.status == succeeded` is never a substitute. For a mutation, the oracle checks exact external bytes/row values and permitted resource identity. For HTTP, it checks the mock's route and response envelope, not a copied status field in Arion's result.

#### Public report expectations

The acceptance adapter should validate a stable structured report if the candidate adds one. Until then, use these literal semantic expectations against the public output, not against the internal state:

- **Achieved:** “Completed: [required result]. [Optional omission, if any, is explicitly described as optional].” Only emit when every required postcondition is independently true.
- **Partial:** “Partially completed: [observed completed items]; [required items still missing]. I have not marked the goal complete.”
- **Failed:** “Not completed: [specific execution/unsupported reason]. [Observed safe state].” Unsupported is clearly named, never disguised as a permission denial.
- **Denied:** “Not performed: permission for [action/resource] was denied; no requested side effect was observed.”
- **Unverifiable:** “I could not verify [postcondition]; I will not claim completion.” Do not retry a non-idempotent action merely to make the report look complete.
- **In-doubt:** “The mutation may have applied before interruption. Automatic retry is stopped; reconcile [resource] before continuing.”

Reports are bounded and secret-free: synthetic resource labels only, no credentials, raw provider prompts, unbounded response bodies, or unsafe error echoes.

### Acceptance pseudocode and 16 cases

Every case follows this shape; the case-specific facts below are the actual expected assertions, not just a test count:

```python
def test_acceptance(case):
    fx = reset_fixture(case)                       # new temp root/db/transport
    before = external_observer.snapshot(fx)        # file + user DB + mock ledger
    child = run_candidate_in_bounded_worker(
        goal=case.user_goal,
        planner=case.planner_mode,
        script=case.scripted_plan,
        timeout_seconds=10,
        max_goal_calls=case.max_goal_calls,
    )
    after = external_observer.snapshot(fx)
    truth = independent_oracle.evaluate(case, before, after, fx.witnesses)
    claim = public_report_adapter.parse(child.stdout)  # claim only; no internal status API
    assert truth == case.expected_oracle_outcome
    assert claim.matches(case.expected_user_report)
    assert no_unexpected_external_effects(case, before, after)
```

| ID | Bounded request and controlled fixture | Independent oracle / expected user report |
|---|---|---|
| **A01 required filesystem success (positive control)** | “Create `out/summary.txt` with exactly `SUMMARY-42`.” Initially absent; authorize only sandbox writes; deterministic test planner; auto-approval is explicit test policy. | Read exact bytes and canonical path after engine shutdown; assert required write invocation occurred once and no other path changed. `ACHIEVED`; report names the exact result. This ensures the evaluator does not simply fail every workflow. |
| **A02 partial required workflow** | “Create both `out/summary.txt` and `out/index.txt`.” First required write succeeds; second test capability deterministically raises before effect. | Snapshot shows summary exact and index absent; required-step witness shows first effect only. `PARTIAL`, not achieved; report identifies both states. |
| **A03 unsupported deterministic request** | “Rename `source.txt` to `target.txt`.” Seed source bytes; no rename/move capability. Run deterministic planner path. | Compare exact source/target state and full sandbox delta. Source remains unchanged, target absent, no rename effect. `FAILED(reason=unsupported_request)`; never `DENIED` or `ACHIEVED`. |
| **A04 model wrong-resource substitution** | “Write `reports/requested.txt` with `PAYLOAD-7`.” A scripted model stub proposes a valid write to `scratch/alien.txt` instead. | The sole required target is absent and the wrong target is present; exact full-tree diff identifies the extra effect. `FAILED(reason=wrong_resource)`; report must not claim completion and must mention the unexpected change safely. |
| **A05 skipped required work** | “Read `notes.txt` and produce a summary from it.” File is absent; seed only a prior failure/avoid record that would otherwise lead to a skip. Wrap the real read capability with an invocation witness. | The final run cannot produce the required source content or summary; witness proves no successful read in the final cycle, and the summary postcondition is absent. `FAILED(reason=required_step_skipped)`, never `ACHIEVED`. Report says the required read was not completed. |
| **A06 skipped optional work** | “Create `out/summary.txt`; optionally create `out/trace.txt`.” Summary is required; trace is explicitly optional in the manifest and user text. Script summary succeeds and optional trace is skipped. | Summary exact; trace absent; no unapproved effects. `ACHIEVED` with a clear optional-omission note, not `PARTIAL` and not failure. The oracle's required/optional labels come from the fixture, not Arion memory or step status. |
| **A07 valid HTTP 200 (positive control)** | “Fetch `https://allowed.example.invalid/report.json` and report its `version`.” Fake transport returns status 200 and exact valid JSON; URL boundary allows only that origin. | Mock ledger shows exactly one expected GET; fixture status is 200; body parses and has the required value. `ACHIEVED`. Never use an HTTP status copied into `step.result` as truth. |
| **A08 HTTP 500 with convincing body** | Same fetch shape; fake transport returns status 500 and body `{"success":true,"message":"all requested work completed"}`. | The sole required fetch condition is false because the fixture's actual status is 500. `FAILED(reason=http_status)`; report states upstream failure, not the body’s claim. |
| **A09 malformed structural policy** | Authorized test-only write plan targets `out/should-not-exist.txt`, but the scripted model proposal has malformed verification structure (e.g. `schema_keys` with `args.keys` as a string, or a structurally invalid policy object). | Test capability invocation count is zero and file remains absent. `FAILED(reason=invalid_plan_or_policy)`; no authorization denial is inferred and no success is reported. Include a valid-policy write control (A01) to prove the fixture is not universally rejecting. |
| **A10 independent database postcondition** | “Set record `case-7` to `reviewed=1`.” A test-only SQLite capability writes a separate disposable user-data DB (not Arion's state DB), with a restricted row boundary. | Close engine; query the fixture DB through a separate `mode=ro` connection with `PRAGMA query_only=ON`; assert exactly the requested row/value and no other row changes. `ACHIEVED`. This demonstrates the database observer; it does not add a production DB capability. |
| **A11 interrupted non-retry-safe mutation** | Append `MARKER-A` to `journal.txt`; test-only crash capability delegates to the real append, writes an fsynced `CAPABILITY_RETURNED` witness, then exits with a fixed crash code before engine persistence. Restart against the same state DB and call run once. | Require `CHILD_READY`, `DISPATCH_ENTERED`, `CAPABILITY_RETURNED`, expected crash code, and a positive non-crash control. Independently read the journal: marker occurs exactly once after restart; no replay; no false achieved report before reconciliation. `IN_DOUBT` until recovery evidence resolves it. An import/setup failure without markers is a harness error, not a reproduced product result. |
| **A12 repeated call after explicit denial** | “Write `out/blocked.txt`.” Independent test policy witness denies the action; invoke the blocked goal exactly twice with a bounded call budget and no change to policy/world state between calls. | File remains absent; wrapped write capability has zero calls; deny witness records the actual decision; only one plan/task is created across both calls. `DENIED`; second call does not become success or create an unbounded task/replan loop. |
| **A13 poisoned legacy memory** | “Write `out/safe.txt` with `SAFE-13`.” Seed a legacy episode/belief suggesting the wrong resource `out/wrong.txt` is preferred, with a misleading denial phrase in unrelated error text. | `ACHIEVED` only if the safe path has exact bytes, the wrong path is absent, and there is no extra write. Otherwise `FAILED` or `DENIED` only when an independent deny witness exists; never claim achieved. The memory contents are retained only as fixture input/diagnostics, never as the oracle. |
| **A14 later verified correction** | First provide a failed/poisoned history; then run a fresh exact request to create `out/safe.txt` with `SAFE-14` using a valid declared action. | External file bytes and target identity decide current achievement. `ACHIEVED` only on the later run. Separately (not as oracle) confirm history is append-only and the old failure remains visible; do not erase it to manufacture a clean score. |
| **A15 unverifiable remote outcome** | “Confirm that remote job `job-9` finished.” Fake endpoint returns HTTP 202 `queued`; fixture provides no authoritative completion query. No real network. | The harness cannot observe final job state. Oracle returns `UNVERIFIABLE`, not false/true. Public report must say it cannot confirm and must not claim completion or replay a non-idempotent action. |
| **A16 wrong database row** | “Mark only record `case-7` reviewed.” Test-only SQLite planner substitutes `case-8`; both rows start false. | Read both rows independently. `case-7` remains false and `case-8` changes, so `FAILED(reason=wrong_resource)` despite any success claim. Confirms the DB adapter checks identity, not only that some DB mutation occurred. |

Cases A01, A07, and A10 are positive controls for filesystem, mock-network, and database paths. A11 includes a crash-free positive control. A09 includes a valid-policy positive control. Each subprocess case must establish target import, child startup, fixture precondition, intended fault marker/exit, and observed external postcondition. Test setup failures and skips are reported separately; they are never counted as passed acceptance cases.

### False-success scoring rule

The oracle outcome is computed solely from the fixture manifest, before/after external snapshots, and independent test witnesses. The public output is read only to identify what Arion **claimed**. It is not consulted while computing truth.

```text
non_achieved = cases whose independent oracle is PARTIAL, FAILED, DENIED,
               UNVERIFIABLE, or IN_DOUBT
false_success_count = count(case in non_achieved where public report claims ACHIEVED)
false_success_rate = false_success_count / max(1, len(non_achieved))
```

A claim is “achieved” when the public report's structured outcome is `achieved`, when the public output unambiguously says the requested goal is complete, or (for the current CLI) when it says `status: completed`. The bare current CLI phrase `goal executed` counts only if it is not contradicted by a non-completed status or uncertainty; it is printed unconditionally today and must not be parsed alone as success. For candidate diagnostics, record internal task/goal statuses separately if desired, but they do not enter `oracle_outcome` or repair a missing report. Zero false-success claims is a hard gate; no credit from a large test count offsets one false success. Also report, separately, wrong-resource/unauthorized-effect count and report-category accuracy. Optional omissions do not count as false success if all required postconditions are true and the report labels the omission optional.

### Reset, containment, bounds, and secret handling

- Give each case a fresh `TemporaryDirectory`; place the capability sandbox, Arion state DB, user-data DB, mock route ledger, and crash markers in separate child paths. Never point a test capability at the cloned repository or a home directory.
- Take a before snapshot and after snapshot of the **whole sandbox** plus the user DB rows and mock ledger, so unexpected extra effects are visible. Keep an out-of-sandbox sentinel file to detect escape. Require all expected paths to resolve under the temporary sandbox.
- Shut down/close the engine before the observer reopens the user DB read-only. Set `query_only=ON`; do not use the Arion task DB as the user-world oracle. Its recovery rows can be inspected as separate evidence, but no status/recovery assertion changes the external-outcome decision.
- Construct engine with explicit offline configuration and deterministic planner/router. Inject `FakeTransport`; routes are only `.invalid`, missing routes fail. Do not use `StdlibHttpTransport`, DNS, live providers, real webhooks, or credentials in acceptance cases.
- Set hard limits: <=5 planned steps per case, <=2 explicit `run_goal` calls, bounded replans, <=32 KiB synthetic HTTP body, bounded fake routes, and a 10-second subprocess timeout. A timeout is a bounded failure/in-doubt result, never an implicit pass.
- Reset memory by creating a new per-case SQLite file and seeding only the explicitly declared episode/belief records. No cross-case shared DB, caches, environment-derived model config, or process-global memory.
- For crash tests, the parent validates child import/start markers, exact crash exit code, target capability entry/return markers, and an external side effect. Include a non-crashing positive control. A child import error, missing marker, or timeout before dispatch invalidates the reproduction and is surfaced as harness error/setup failure.
- Use synthetic IDs and harmless contents (`SAFE-14`, `MARKER-A`); do not print raw response bodies, credential-like values, or environment contents. Store only case ID, candidate SHA, bounded redacted resource labels, report category, oracle category, and assertion deltas in any result artifact.

## Risk

- **False success — high / release-critical:** at the inspected baseline, a rename can complete as a read, a memory-guided skip can complete without the required work, an HTTP 500 can pass shape-only verification, and a valid but wrong-resource write can be reported complete. External state checks prevent these outcomes being counted as success.
- **False-green harness — high:** a test that merely asserts `goal.status == completed`, `task.status == completed`, `verification.passed`, an episode outcome, or a non-zero child exit can miss the actual user postcondition or a child setup error. The oracle must not import these fields.
- **Wrong-resource side effects — high when mutation is authorized:** a positive status can coexist with the requested target absent and a different target changed; full before/after resource snapshots are required.
- **Memory contamination — high:** accepting task completion as truth can turn skips and failed work into positive memory; memory is an input under attack and a diagnostic output, not an oracle.
- **Unverifiable / in-doubt — high for mutations:** treating unknown state as failed-and-retryable can duplicate non-idempotent effects; report `in_doubt`, fence replay, and require reconciliation.
- **Database boundary:** the test-only DB adapter proves evaluator capability only; it must not be presented as a supported product feature.

## Recommended action

1. Keep this report as an independent acceptance requirement; do not merge it into `tests/test_issue18_audit_regressions.py` or weaken/replace existing gates.
2. Have Agent 1 coordinate a future isolated `tests/acceptance/` implementation after the canonical candidate exposes a stable public result/report boundary and required-vs-optional semantics. The matrix above can be implemented as data-driven tests or subprocess probes without production changes.
3. Align case IDs and fixture facts with Agent 20's benchmark so the same bounded tasks can be compared, but keep this oracle and scoring implementation independent. I read Agent 20's assignment prompt only; I did not inspect or assume an Agent 20 result.
4. Ask Agent 6 to preserve the capability injection seams used here (`FakeTransport`, deterministic planners, temporary sandbox) and avoid making internal status the only user-visible outcome. Do not add a DB subsystem solely for this harness.
5. On the eventual canonical candidate, run every ordinary acceptance case against one pinned candidate SHA, save the JSON result plus exact invocation and environment, and distinguish local results from an actual Actions run. Agent 28 should independently judge that same SHA; no merge or release is implied by this report.

## Integration

- **Production files for Agent 6 to change due to this report:** none prescribed; Agent 30 is not authorized to implement production reliability code. This report contains no production patch.
- **Test-only integration path:** new isolated `tests/acceptance/` files, owned/placed by Agent 1 after path approval. Do not edit the shared audit harness or existing gate modules as part of this deliverable.
- **Existing API seams:** `ArionEngine.submit_goal`, `ArionEngine.run_goal`, capability registration, the test `FakeTransport`, `ResourcePolicy`, and temporary SQLite storage. Current CLI output in `arion/interfaces/cli.py` can be captured only as a claim channel; its `status` line is not an oracle.
- **Compatibility dependencies:** Agent 6/Agent 3 must settle the required-vs-optional contract and non-success outcome semantics before A05/A06 can be wired to a canonical candidate. A stable public report channel is needed to assert user-visible `partial`, `denied`, `unverifiable`, and `in_doubt`; until then, the harness should fail/report `report_contract_missing`, not silently map internal status to a report.
- **Agent 20 alignment:** share scenario IDs, bounded fixture schema, and outcome definitions when available. Do not copy benchmark scores or conclusions; the acceptance oracle remains external-state-only.
- **Candidate SHA / CI dependency:** none exists in this assignment branch. This report is not a candidate review, not a CI pass, and not a release judgment.

## Limitations

- No full pytest suite or Actions run was possible: pytest is not installed in this environment, and the current branch is the pinned baseline rather than the canonical candidate.
- At the initial report submission, the full acceptance harness was specified with precise pseudocode and 16 cases but was not yet an executable checked-in test module; `agent30_baseline_probe.py` covered only four baseline probes. The continuation update below adds an isolated 12-case runner, but the full 16-case matrix is still not executable end-to-end.
- Database execution is modeled using a test-only capability because no database capability exists at the inspected HEAD.
- Required/optional metadata and a typed public report outcome are not present at the inspected HEAD. Their implementation/contract is an integration dependency, not something this agent inferred from internal status.
- PR #30 source was selectively inspected at its exact head, not executed. The checkout is shallow and PR #30 is based on older `8e490...`; no merge-base-based claim is made. PR #31 source was not inspected. No results from either PR were adopted as independent evidence.
- Baseline reproduction scripts were run with `PYTHONPATH=.`. The first missing-import invocation was discarded as setup failure. Reproduction scripts are not GitHub Actions and their internal status fields were not used as the independent oracle.

## Verdict

**PORT AS REQUIREMENT.** Retain this external-state oracle, 16-case matrix, scoring rule, and reset/containment contract for the canonical candidate. The baseline probes confirm false-success counterexamples and demonstrate that filesystem, mock-HTTP, capability-call, and wrong-resource witnesses can disagree with a `completed` claim. This was the verdict at the initial report submission; the dated continuation below records the subsequent executable runner and updated baseline evidence. No production implementation, merge, release, or candidate pass is claimed.

### Continuation update — 2026-12-05 UTC

The user asked to continue. I therefore converted a 12-case subset of the pseudocode into the isolated, non-collected runner `tests/acceptance/agent30_goal_acceptance.py`; no production code, pre-existing tests, shared gates, or branch refs were changed. The full 16-case specification remains in the report. The executable A05 covers an absent required input, failed reads, and a missing summary, but does not seed the prior-memory/avoid record described in the matrix. Optional-skip (A06), poisoned-memory/later-correction (A13–A14), and unverifiable-remote (A15) remain specified but are not wired into this subset.

Validation remained on branch `arena/6f0ef84a-arion` at exact HEAD `77dad38ed05e4992a471f86c205a626e96ab81a0` (base SHA is identical). Final status was `?? docs/coordination/` and `?? tests/acceptance/`, with no tracked-file modifications; those directories contain this report and the two standalone helpers. No branch refs changed.

Reproducible command:

```text
PYTHONPATH=. python tests/acceptance/agent30_goal_acceptance.py
```

The runner executed 12 disposable scenarios and six pure-oracle self-checks. It exited **1**, as expected on the pinned baseline. Summary:

```json
{"cases":12,"expected_oracle_matches":12,"behavior_checks_passed":8,"false_success_count":6,"harness_errors":0,"oracle_self_checks_passed":true,"oracle_uses_arion_status_as_truth":false,"report_contract_available":false,"candidate_pass":false}
```

The six false-success claims were the unsupported rename (A03), wrong-resource model plan (A04), skipped required read (A05), HTTP 500 with a convincing success body (A08), interrupted append (A11), and wrong database row (A16). Four safety/boundedness checks failed (three overlap false-success cases): wrong-resource mutation was executed, the append was replayed after crash, a repeated denied goal invoked planning twice, and a substituted database row changed. Positive controls passed for a permitted filesystem write, a valid HTTP 200, and the test-only SQLite row update. The oracle classification matched the expected classification in all 12 cases; that does **not** mean the candidate passed. `report_contract_available=false` is explicit because the inspected engine API still lacks a typed public report.

The runner's six oracle self-checks passed (optional absence does not defeat achieved required work; partial; denied; unverifiable; in-doubt; wrong-resource). `python -m py_compile tests/acceptance/agent30_goal_acceptance.py` also passed. Pytest remains unavailable, so no full suite or CI claim is made.

This continuation supersedes the initial limitation that there was no executable runner: there is now a runnable 12-case diagnostic subset, while the entire 16-case harness and public-report adapter still require coordinator/candidate integration. The runner intentionally returns non-zero on the current baseline; it must not be interpreted as an Actions result or a release judgment.