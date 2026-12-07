# Agent 6 — Round 6 / Issue #79 implementation report (P0 replay + P0 HTTP leaks)

**Date:** 7 December 2026
**Issue:** [#79 — December 7 work orders](https://github.com/yashmitvats1-hash/Arion/issues/79) (Round 6, Issue #78 Phase B continuation)
**Report PR:** [#54](https://github.com/yashmitvats1-hash/Arion/pull/54) (this session branch)
**Role:** Agent 6 — sole production-code implementer
**Release decision:** **HOLD / NOT READY** (unchanged; nothing here authorises a merge, freeze or release)

---

## 0. Lineage — read this before using the numbers

| Item | Value |
| --- | --- |
| Frozen validation baseline (work order) | `candidate/reliability-2026-12-05` @ `5c505a413de867d485a53ad8d66da5bd097cb9c2` (tree `5410763bd0b46dab426bc28cceed0862cefd1d25`) |
| `main` | `77dad38ed05e4992a471f86c205a626e96ab81a0` |
| This session branch | `arena/493ae8e6-arion`, pre-existing head `3f4c711377d9baafd85168ccdae8bb055b924346` |
| Merge base of this branch and the frozen baseline | `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` |
| Ancestry: is `5c505a4` an ancestor of this branch? | **NO** (`git merge-base --is-ancestor 5c505a4 3f4c711` → exit 1) |
| Report/test commit | `8ae0b5176ebe74a6c36329c4752f11303846a79b` (source tree `fea96721e5e81784a74d545acfb1203156b8818e`) |

This session is pinned by Arena to the branch/PR above and **cannot create, switch to, or push any other branch**. I therefore did **not** create a "verified remediation descendant of `5c505a4`"; doing so here is impossible, and claiming otherwise would disguise a non-descendant branch as canonical. Per Issue #79 §0 ("If an agent session cannot create/use a valid descendant branch, stop production edits and publish a patch/proposal instead"), treat this work as:

* an **implementation + gate proposal** that Agent 1 must review and port onto the canonical descendant of `5c505a4`, and
* **independent evidence** for the two P0 defect families, measured on the exact SHA named in every artifact below.

No result in this report was pooled with PR #62 (`81c013c`), `958511d` or `5c505a4` runs. The only cross-SHA use is *test code* copied read-only from peer branches (§4); every number quoted for this tree was produced on this tree.

---

## 1. What was implemented

### 1.1 P0-1 — a completed, verified external effect is never replayed

**New module `arion/state/effects.py`** (pure, dependency-light):

* `effect_identity(capability, action, params)` — sha256 over canonical JSON
  (`sort_keys`, `separators=(",", ":")`, `default=str`). Same capability + same
  action + same complete parameter set = same effect. A different content,
  target, flag or URL is a different effect. Path/text similarity is *not*
  identity.
* `EffectReceipt` — durable proof: identity, source task, source step, source
  plan version, copied observation, created_at; `provenance()` is bounded to
  identifiers only.
* `step_established_effect(step, *, mutating=None)` — fails closed. Requires
  `StepStatus.SUCCEEDED`, an explicit verification policy (never
  `verification_absent`), no error, a non-empty dict observation, and a cached
  `outcome` that does not contradict success. For a **mutation** the policy must
  be an *effect* postcondition (`write_verified` / `append_verified`) — a
  shape-only pass (`non_empty`, `schema_keys`) never suppresses a dispatch,
  because it does not establish that the side effect happened (ADR-060 D5).
* `effect_receipts_from_tasks(..., newer_than_plan_version, exclude_task_id,
  spec_resolver)` — receipts only from the **same goal**, only from a
  **strictly older plan version** (a replan descendant), ordered by
  `(created_at, task id, step index)`.

**Engine (`arion/orchestration/engine.py`)**: `ArionEngine._preserve_completed_effects(task)`:

* runs before dispatch in `_run_task_owned` (sequential path) and once per task
  in `_run_tasks_owned` (shared/scheduler path);
* only `PENDING` **mutating** steps are eligible;
* receipts are consumed **one-to-one in plan order**, so a plan that
  legitimately contains the same effect twice still performs the second one;
* the adoption re-runs the **new** step's verification policy
  (`_verify(task, step)`) against the recorded observation;
* success → `status=SUCCEEDED`, `outcome=succeeded`, `attempts` unchanged (0:
  it really was not dispatched in this task) and a durable
  `effect.preserved` audit event with provenance;
* unsatisfied stronger contract → `status=FAILED`,
  `outcome=in_doubt`, explicit error `"...not re-dispatched"` and a recovery
  record. Re-dispatching would duplicate the very effect being preserved.

`arion/observability/events.py`: new event kind `effect.preserved`.

**Why receipts are not retry metadata.** `retry_safe`/`idempotent` declare that
a repetition is *allowed*. A receipt records that the effect *already happened*.
Neither is derived from the other; both now exist independently (§1.3).

### 1.2 P0-2 — no credential material in URL error pathways

Three structural changes (ADR-037, never keyword regexes):

1. `arion/resource_identifiers.py` — `redact_urls_in_text(text)`: replaces every
   absolute `http(s)` URL token in arbitrary text with its presentation
   (`scheme://host:port/path`, `?[query omitted]`, `#[fragment omitted]`,
   userinfo dropped). Malformed URLs collapse to `url:[invalid resource]`.
   `present_resource_reason()` now applies this **before** the exact-primary
   replacement, so a policy reason naming a **non-primary** role's URL is
   scrubbed too (Fresh-03 s04/s06).
2. `arion/observability/error_boundary.py` — `sanitize_error_text()` applies URL
   redaction **first**, at the engine/observability trust boundary. Every
   durable sink that is fed by sanitised text (task error, step error, audit
   events, JSONL, scheduler rows, episodes, reflections) is covered, including
   wrapped `OSError`/`URLError` and re-raised `CapabilityError` text that no
   capability code built.
3. `arion/capabilities/http.py` — the capability branch redacts at the source,
   because a refusal message can be printed by a caller before the engine sees
   it: redirect escape, policy-boundary rejection, redirect loop, malformed URL,
   wrapped transport exceptions, and transport-raised `CapabilityError`
   (`FakeTransport`'s `no route for <url>`).

`AuthorizationEventDetails.to_event_detail()` also redacts the URL structure
inside `reason` before `present_resource_reason`.

### 1.3 P0 (retry metadata) — repetition requires an explicit declaration

Ported from `958511d371` (PR #62) and adapted to this branch's existing
`ActionSpec._declared_fields` provenance:

* `arion/capabilities/registry.py` — `is_declared_retry_safe(spec)`: a
  **mutation** may be repeated automatically only on an explicit
  `retry_safe=True` **and** `idempotent=True` (both actually declared).
  `ActionSpec.to_dict()` now reports `declared_fields` (additive).
* `arion/orchestration/engine.py` — `_execute_attempts` computes
  `retry_ok = spec.retry_safe if not mutating else is_declared_retry_safe(spec)`
  and every retry / journal / in-doubt / recovery decision for a mutation uses
  it. Non-mutating behaviour is unchanged.
* `_authz_fingerprint_base` binds `retry_safe`, `idempotent`, `reversible` **and
  their declaration provenance**, so flipping or withdrawing one invalidates a
  stored approval (Fresh-03 F03-V02).

Not adopted (deliberately, matching `958511d`): flipping the resolved defaults,
or refusing `retry_safe=True` on a mutating action at registration.

---

## 2. Files changed

Production:

* `arion/state/effects.py` (new)
* `arion/orchestration/engine.py`
* `arion/capabilities/registry.py`
* `arion/capabilities/http.py`
* `arion/observability/error_boundary.py`
* `arion/observability/events.py`
* `arion/resource_identifiers.py`

Tests (new, ordinary assertions, no xfail/skip):

* `tests/test_round6_http_credential_leaks.py` — 13 nodes
* `tests/test_round6_effect_replay.py` — 15 nodes
* `tests/test_round6_retry_declarations.py` — 7 nodes

Report/evidence:

* `docs/coordination/agent-reports/agent-06-round6-issue79.md` (this file)
* `docs/coordination/agent-evidence/agent-06/r6-*.txt`

No change to `tests/conftest.py`, shared gate lists, `.github/**`, `pyproject.toml`,
or any other branch.

---

## 3. Verification

**Environment:** local Linux sandbox, Python 3.11.2, `pytest 9.2.0`
(`pip install --break-system-packages pytest`; the sandbox image ships no pytest).
`pytest` CLI is now available; the earlier inline pytest shim is no longer used.
**All runs below are LOCAL — none is GitHub Actions.**

| # | Command | Result | Status |
| --- | --- | --- | --- |
| 1 | `python3 -m pytest tests -q -rs` | **2738 passed, 0 failed, 1 skipped** (skip = `tests/smoke/test_live_provider.py:265`, env-gated live provider) | PASS |
| 2 | `python3 -m pytest tests/test_round6_*.py -v` | **35 passed, 0 failed** | PASS |
| 3 | `PYTHONPATH=. python3 scripts/audit_issue18_controls.py` | 10/10 controls `rejected: true`, exit 0 | PASS |
| 4 | `PYTHONPATH=. python3 scripts/audit_issue18_repro.py` | 12/12 cases `reproduced: false`, exit 1 **by the script's own contract** | PASS (see note) |
| 5 | 20 offline demos (`scripts/demo_adr*.py`, `demo_goal_approval.py`, `demo_goal_replan.py`) | 20/20 exit 0 | PASS |
| 6 | Agent 18 gates (PR #46, 11 nodes) on this tree | 11 passed | PASS |
| 7 | Agent 22 gates (PR #57, 10 nodes) on this tree | 9 passed, **1 failed (obsolete premise)** | see §4.2 |
| 8 | Fresh-03 gates (PR #74, HTTP sink cases s04–s10) on this tree | 10 passed | PASS |
| 9 | Agent 25 composition probes (PR #50) on this tree | 5/5 no replay, 1 effect, 5/5 controls completed — **but goal stays BLOCKED after restart** | see §4.3 |

Note on #4: `scripts/audit_issue18_repro.py` appends a case to `failed` when
`not result.get("reproduced")` and returns `1 if failed else 0`, so exit 1 with
12/12 `reproduced:false` means every audited defect stayed prevented. Unchanged
from the Round-4 contract; not "fixed" here.

### 3.1 Negative controls (the gates really detect the defects)

Measured, not asserted (`docs/coordination/agent-evidence/agent-06/r6-p0-1-pre-fix-reproof.txt`):

* **Replay** — with `ArionEngine._preserve_completed_effects` stubbed to a no-op
  (pre-fix semantics), all five triggers replay: `marker_lines=2`,
  `step0_attempts=1`, task `completed`.
  `execution / verify / deny / approval_denied / approval_expired` → 2 effects each.
  With the fix: `marker_lines=1`, `step0_attempts=0`, one `effect.preserved`,
  task `completed`.
* **HTTP leak** — `git archive 3f4c711 | tar -x` into `/tmp/prefix6`, add only
  `tests/test_round6_http_credential_leaks.py`:
  **9 failed, 5 passed**. The 5 passes are the controls (foreign-origin denial,
  UrlBoundary userinfo rejection, 200-OK redaction, import attestation). On the
  fixed tree: 13 passed.
* **Retry declarations** — with the permissive predicate restored:
  `retry_safe` declared but `idempotent` omitted → **3 calls, 3 attempts,
  outcome `failed`, 0 journal rows**; `retry_safe=True, idempotent=False` → same;
  fully declared → 3 calls (correct). With the fix: 1 call, journal row present,
  outcome `in_doubt`, for both under-declared cases.

### 3.2 What each gate proves

`tests/test_round6_effect_replay.py` (15):

* `test_completed_effect_is_not_replayed_after_a_later_failure_and_replan[execution|verify|deny|approval_denied|approval_expired]`
  — the five triggers, each restarting over the same SQLite state and replanning
  through the engine's own `_plan_for_goal(replan_reason=...)`; asserts one
  effect, one `effect.preserved`, `attempts == 0` on the preserved step, and a
  `completed` task.
* `test_one_receipt_is_consumed_once_in_plan_order` — one receipt + two
  identical steps → 1 preserved + 1 dispatched (2 lines).
* `test_failed_attempt_is_not_a_receipt` — a denied mutation is re-dispatched
  when the policy is corrected, and emits no `effect.preserved`.
* `test_different_content_is_a_different_effect_and_is_dispatched`.
* `test_different_goal_never_inherits_a_receipt` — cross-goal separation.
* `test_same_plan_version_resume_does_not_adopt_its_own_work`.
* `test_strengthened_verification_contract_fences_instead_of_replaying` — effect
  kept once, step `FAILED`/`in_doubt`, error names "not re-dispatched".
* `test_receipt_identity_is_structural`, `test_receipts_are_derived_from_durable_rows_only`
  (a `SUCCEEDED` status without a result/policy is not a receipt; no plan
  version → no receipts; same version → no receipts).
* `test_shared_task_driver_preserves_effects_too` — the ADR-025 shared driver.

`tests/test_round6_http_credential_leaks.py` (13): redirect escape, policy-boundary
hop, redirect loop, malformed target, wrapped `OSError`, transport
`CapabilityError`, userinfo target, nested-exception text, non-primary-role
reason, authorization audit detail, 200-OK positive control (exact URL kept in
`step.params`, presentation redacted in `step.result`), foreign-origin denial
control, import attestation. The sink scanner reads **every text column of every
table** plus the JSONL log, and only exempts `step.params` in
`tasks`/`checkpoints`/`goal_plans` snapshots.

`tests/test_round6_retry_declarations.py` (7): explicit declaration is retried;
`retry_safe` without idempotence is not; declared non-idempotent is not;
undeclared is journaled+fenced; read-only unchanged; predicate matrix;
declaration withdrawal changes the approval fingerprint.

---

## 4. Peer gates on this tree

### 4.1 Agent 18 — PASS
`tests/independent/agent-18/test_agent18_redirect_secret_persistence.py`
(11 nodes, `ARION_EXPECT_SOURCE=/home/user/Arion`): **11 passed**.

### 4.2 Agent 22 — 9 passed, 1 FAIL (premise invalidated by design)
`test_a22r5_08_sanitize_error_text_alone_preserves_query_and_fragment_tokens`
asserts that `sanitize_error_text()` **does not** redact a URL query/fragment.
That test was a *control* for the Round-5 finding "the sink leak comes from
`http.py`, not the trust boundary". Issue #79 P0 now requires the trust boundary
to redact as well, so the control's premise is intentionally false on this tree.
It must be re-derived (the replacement control is `test_http_200_positive_control...`
plus the "reason still names origin/path" assertions in this report's gate).
**No Agent 22 gate that asserts "no leak" fails.**

### 4.3 Agent 25 — no replay, but the goal never resumes (NOT SOLVED, P1)
`docs/coordination/agent-evidence/agent-06/r6-agent25-probes.txt`:

```
R5-{execution,verify,deny,approval_denied,approval_expired}
  cycle1_goal=blocked  cycle2_goal=blocked  tasks=1
  cycle1_marker_lines=1 cycle2_marker_lines=1 confirmed_effect_replayed=false
CONTROL <each>: final_goal_status=completed marker_lines=1 control_kept_effect_once=true
```

Two distinct facts:

1. **No replay.** Correct, but pre-fix this probe was *also* "no replay" on this
   branch — because the goal was blocked and no second task was ever created.
   The probe therefore cannot demonstrate the replay defence on this tree; §3.1
   and §3.2 drive the engine's own replan path to expose it (2 effects pre-fix,
   1 after).
2. **The goal is terminally blocked after a recoverable failure.** `run_goal`
   stores `work_failed` (engine, `_should_continue_after_task`, when memory has
   `avoid` guidance and the planner would repeat the identical plan) and
   `GoalManager.recheck_blockers()` has **no resolver for `work_failed`** — only
   `missing_capability`, `approval_pending`, `lock_contention`,
   `recovery_required`, `authorization_denied`. After a restart the goal is
   still `blocked` with `tasks=1`, even though the failing resource is now
   readable. `authorization_denied` clears on `_relevant_world_changes()`; a
   plain step failure never does.

**Why I did not "fix" it here:** clearing a durable `work_failed` blocker is a
normative outcome/terminality decision owned by Agent 3 + Agent 10 (Issue #79
P1 (c)). The only world-change signal this branch has
(`_relevant_world_changes` → `world_monitor.changed_since`) observes
*registered capabilities* and *plan-mentioned observation keys*; a file
appearing, a permission being fixed, or an operator correcting a payload is not
observed. Clearing on the capability re-observation that every engine restart
produces would unblock on noise and mint a replan task per restart — the
duplicate-task/unbounded-growth family Agent 21 reported. A correct resolver
needs an actual resource-state observation source plus the Agent 3 ruling on
which changes are material. **Status: NOT SOLVED, blocked on Agent 3 + Agent 10
+ a world-state observation source.** With receipts in place the resume path is
now *safe* to enable (the preserved effect cannot replay), which removes the
main objection to doing it.

---

## 5. Explicit non-claims

* This is **not** a descendant of `5c505a4` and **not** a release candidate. See §0.
* **CI was not run.** No GitHub Actions run, commit status or check-run exists for
  this SHA; nothing here should be described as CI evidence.
* The full-suite result is a **single** same-SHA run. Agent 21/Agent 2 reported a
  timing-dependent `tests/test_concurrency_model.py::test_crash_mid_flight_restart_resumes_without_duplicate`
  failure (1 in 3 full runs; 5/1900 cells). I did not reproduce it here, and a
  single green run does not clear it.
* P1 items not addressed in this increment: canonical required/optional accessor,
  one completion verdict, approval TTL/cancellation messaging, memory provenance
  write/read/strategy matrix, harness/manifest/CI reconciliation, durability
  (fsync/power-loss), ADR-064/070–072 drafting.
* `scripts/demo_approval_queue.py` still fails in this sandbox with
  `FileNotFoundError: '/usr/bin/arion'` and was excluded from the demo loop
  (unchanged from Round 4).

---

## 6. Recommended next steps

1. **Agent 1:** verify this branch's parent chain/tree and port §1.1–§1.3 onto the
   canonical descendant of `5c505a4`; do not adopt this branch wholesale, and do
   not treat this report as ancestry evidence.
2. **Agent 3 + Agent 10:** rule on (a) the exact identity for a preserved effect
   (this proposal: capability + action + canonical params, same goal, older plan
   version, one-to-one consumption) and (b) which material world changes clear a
   durable `work_failed` blocker, and which observation source supplies them.
3. **Agent 11 + Fresh-11:** run their declaration matrix against the ported
   `is_declared_retry_safe` (this tree: 7 focused gates + the 17-node PR #62
   suite still needs a run on the ported tree).
4. **Agent 18 + Agent 22 + Fresh-03:** re-run their full matrices (41 + 11 + 22)
   as ordinary tests on the ported SHA, and re-derive A22-R5-08 (§4.2).
5. **Agent 23 + Agent 25:** re-run the five triggers plus new restart windows on
   the ported SHA; the goal-resume blocker (§4.3) must be closed before those
   probes can show `completed` after restart.

---

## 7. SHA discipline

* Source/tested/test-command SHA: **`8ae0b5176ebe74a6c36329c4752f11303846a79b`**
  (tree `fea96721e5e81784a74d545acfb1203156b8818e`) on `arena/493ae8e6-arion`,
  parent `3f4c711377d9baafd85168ccdae8bb055b924346`.
* Every command in §3 was re-run on that committed tree with a clean worktree;
  `docs/coordination/agent-evidence/agent-06/r6-full-suite.txt` records the SHA,
  the tree id and `EXIT=0` next to the summary line.
* This report file and the evidence logs are added by that same commit; a later
  documentation-only commit may follow to publish the PR comment reference. The
  tested SOURCE is `8ae0b51`.
* Environment: Linux, Python `3.11.2`, `pytest 9.2.0`, no network access used by
  any test (transports are injected fakes), local only.
