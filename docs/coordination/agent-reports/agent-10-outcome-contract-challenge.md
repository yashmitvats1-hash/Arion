# Agent 10 — Independent challenge to the outcome contract

**Report:** adversarial semantics review of the contract this agent authored
(`completion_shortfall`, `step_earned_success`, `attempt_results`, `conflicted`)
against PR #30's task/goal rules and Agent 3's `StepOutcome`/`Achievement`
model. Review only: no production code, no shared tests, no new outcome module.

---

## Identity

| Field | Value |
| --- | --- |
| Agent | 10 — independent outcome-contract challenger |
| Date/time | 2026-12-05 02:31 UTC |
| Branch | `arena/b976ac2b-arion` (status `active`, branched from `8e490ef`) |
| HEAD inspected | `1b1f69132bab1e97c041af22a7e88120a153a0ea` (Round 3, 6 commits ahead of `main`) |
| Base SHA | `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` |
| `origin/main` | `77dad38ed05e4992a471f86c205a626e96ab81a0` — unchanged |
| Other trees inspected | Agent 3 `f10fda73f2b99812beb7847f8ba3ff577a4b96c6` (`arena/b359d664-arion`); PR #30 `3309d2cc4eb3da5e045891b411a125542179762c` (`arena/851b650e-arion`, **moved** from `0b00b32` in the Round-3 master status to a coordinator commit); PR #31 `baa315b885c34e282ea4e8e450498d5459d59db6` (`arena/37d122c8-arion`) |
| Environment | Python 3.11.2, pytest 9.2.0, jsonschema 4.26.0; isolated `/tmp/arion-venv`; trees extracted with `git archive` into `/tmp/arion-cmp/{a10,a3,pr30,pr31}` |
| Repo writes | this report only. No `arion/**`, no `tests/**`, no PR, no merge, no branch rewrite |

**Refresh result.** `main` has not moved. PR #30's head is now a coordinator
commit (`3309d2cc`, "Round 3: six coordination gates …"), not the reliability
commit `0b00b32` that the Round-3 master status measured; every PR #30 line
number below was read at `3309d2cc`. PR #31 is still `baa315b`. PR #25 `7c3bce9`,
PR #27 `563f7f4`, PR #28 `0ffa517`, PR #29 `39ade73`, PR #16 `9909988`; open
issues #17–#20, #22–#24, #26. Still zero GitHub Actions workflows and zero runs,
so nothing here is CI evidence.

## Mission and scope

Independently inspect the existing contract and compare it with PR #30's
task/goal rules and Agent 3's `StepOutcome`/`Achievement` model. Find
contradictions, ambiguous transitions, double-counted outcomes, false-denial
classifications, last-attempt versus all-attempt semantics, and places where
verification *shape* is confused with verified success. Challenge it with
concrete timelines. State what must be retained as requirements and what should
be retired. Do not defend the existing branch because this agent authored it.

## Files inspected

At `1b1f691` (Agent 10):

- `arion/state/models.py` — `StepStatus` L82; `completion_shortfall` L92–124;
  `_attempt_count` L126; `step_earned_success` L138–150; `PlanStep` L153–261
  including `required` L186, `attempt_results` L196, `conflicted` L201,
  `to_dict` L207, `from_dict` L232.
- `arion/orchestration/engine.py` — completion predicate call sites L3013–3037
  and L3688–3712; `_flag_conflicting_observations` L4977–5010;
  `_execute_attempts` L5020–5230 (conflict logic L5147–5185, verification
  L5196–5210); `_verify_step`/`_readback_observer`/`_independent_readback`
  L5365–5460; `_verify` L5462–5530; unknown policy fails closed L5530.
- `arion/memory/lifecycle.py` — `episode_outcome_for` L27–46; episode builder
  L60–240, `denied_steps` L114–118, `_unverifiable` L119–123, verification
  buckets L125–160, `_category_for` L246–258, dead `_DENY_MARKERS` L22.
- `arion/cognition/progress.py` — `step_earned_success` use L267/L280;
  latest-plan accounting L262–300; goal completion rule L400–420; replan rule
  L429.
- `arion/capabilities/registry.py` — `resolve_verification_policy` L413–475
  (read-only explicit policy honoured L455–468); `is_mutating` L404.
- `arion/capabilities/http.py` — contract-carrying observation L228–272,
  `UrlBoundary` L167.
- `tests/test_outcome_truth_cases.py` — `canonical_outcome` L491–520,
  case-10 tests L1369–1393; `tests/test_verification_engine_authority.py`
  fixture L116.

At `f10fda7` (Agent 3): `arion/state/outcomes.py` (whole file: `classify_verification`
L114–138, `step_outcome` L196–240, `evaluate_completion` L303–362,
`unsettled_mutations` L365–406); `arion/memory/promotion.py` (P1–P5, guidance
promotion); `arion/state/models.py` (`StepOutcome` L87, `Achievement` L122–129,
`PlanStep.required`/`outcome` L178–179); `arion/memory/lifecycle.py` L72–240.

At `3309d2cc` (PR #30): `arion/orchestration/engine.py` task completion
L3489–3493, `_block_on_skipped_work` L2375–2395, `_verify` L5680–5760;
`arion/cognition/progress.py` skipped accounting L284, goal rules L414–490;
`arion/capabilities/registry.py` `resolve_verification_policy` L506–566 with
`SEMANTIC_VERIFICATION_POLICIES` L548–553; `tests/test_f03_skipped_work.py`
L54–330; `docs/agent_reports/ARION_ROUND_3_MASTER_STATUS.md`,
`ARENA_ROUND_2_2_CONTRACT_MAPPING.md`, `ARION_ROUND_3_BLOCKERS.md`.

At `baa315b` (PR #31): `arion/state/outcome.py` (`DENIAL_MARKERS`,
`step_outcome`, `task_outcome`), `arion/orchestration/engine.py` `_verify`
`declared = result.get("ok")` L5296, `arion/capabilities/http.py` `ok` field
L259.

## Method

1. Fetched live refs and PR metadata; recorded every SHA. Extracted each tree
   with `git archive` (no checkout, no ref changes) so all three contracts
   could be executed side by side.
2. Built **one shared set of 17 durable-row timelines** (`fixtures.py`,
   data only) and applied them to each candidate's *own* public model and
   predicate: `completion_shortfall`/`step_earned_success`/`build_episode_from_task`
   for Agent 10; `evaluate_completion`/`step_outcome`/`build_episode_from_task`/
   `classify_guidance` for Agent 3.
3. Drove the **real `ArionEngine`** (fixture capabilities + planners, temporary
   SQLite storage) for the timelines whose verdict depends on engine ordering:
   retry-after-failure, two reads of a changing resource, skipped required work
   over two `run_goal` calls, HTTP 500 under an explicitly shape-only policy, a
   custom mutating capability with no declared verification.
4. Re-ran the same engine probes unchanged against PR #30's tree to separate
   *my* defects from *shared* ones.
5. Read PR #30's own regression test for skipped work and PR #31's outcome
   module; executed PR #30's `tests/test_f03_skipped_work.py` (18 passed).
6. Ran the full Agent 10 suite to establish whether the defects are covered.

## Findings

### F1 — CONFIRMED (high): a normal retry after a transient failure is turned into a contradiction and a false task failure

Timeline: attempt 1 returns a malformed observation and fails `schema_keys`;
attempt 2 returns a valid observation and passes; the step is `retry_safe`.

Observed on `1b1f691` with the real engine (`probe_timelines.py`, S1):

```
task.status  = failed
task.error   = "required work did not succeed: step 0 succeeded
                (conflicting observations across attempts 1 and 2 of step 0; ...)"
step.status  = succeeded   attempts = 2   conflicted = True
attempt_results = [{1, {"wrong": 1}, verified False},
                   {2, {"value": 2}, verified True}]
episode      = failed, passed=[], unverifiable=[0], conflicted=[0], guidance=None
```

The last attempt **passed authoritative verification** and the durable step
label is `succeeded`, yet the task fails with a message that says both
"step 0 succeeded" and "required work did not succeed". The cause is explicit:
the conflict check compares the new observation with **every** prior attempt
observation, including attempts whose verification failed
(`engine.py:5147–5167`), and `step_earned_success` refuses any `conflicted`
step (`models.py:138–150`). An observation that failed verification is not
evidence about the postcondition; treating it as counter-evidence inverts the
meaning of "retry".

Agent 3's model answers the same timeline `achieved` (matrix T2), because it
classifies the *current* attempt and does not compare attempts.

### F2 — CONFIRMED (high): two verified reads of a legitimately changing resource fail the task

Timeline: two steps read the same file/path; the value changes between reads;
both observations pass `non_empty`.

Observed (S2):

```
capability_calls = 2      task.status = failed
step 0: succeeded, conflicted=True, result {"value": 1}
step 1: succeeded, conflicted=True, result {"value": 2}
episode: passed=[], unverifiable=[0,1], conflicted=[0,1], denied=[0,1]
task.error: conflicting observations of probe.counter/read on 'counter' across steps [0,1]
```

`_flag_conflicting_observations` (`engine.py:4977–5010`) groups verified
read-only steps by `(capability, action, resource)` and declares any difference
a contradiction. Repeated reads of a log, counter, clock, queue depth or file
that another process may write are normal; a difference between two reads says
the **world changed**, not that "the result is not established". The rule has no
notion of time, version or expected-change. This is over-blocking that produces
false failure and withholds positive knowledge from a real success.

### F3 — CONFIRMED (medium): `episode.verification.denied` names every step mentioned by any audit event

Observed (`probe_denied_bucket.py`, `1b1f691`):

| Timeline | `episode.outcome` | `verification.denied` | authorization denials |
| --- | --- | --- | --- |
| completed step, only `capability.executed` event | `completed` | `[0]` | 0 |
| failed step, error text "not permitted", only `error` event | `failed` | `[0]` | 0 |
| failed step, real `permission.denied` event | `denied` | `[0]` | 1 |

The cause is `memory/lifecycle.py:114–118`: `denied_steps` is built from
`_step_index_from_event(e)` for **every** event, with no
`permission.denied`/`approval.denied` filter. Every ordinary completed episode
therefore records its steps as denied. `episode.outcome` and
`authorization.denials` are correct (event-derived), so today no guidance or
belief consumes the false flag — but the episode is the durable evidence
bundle, and Round-3 gate R3-G05 already fails on this branch for exactly this
reason. This is the one place where a **denial label is manufactured without a
decision**, although from event shape rather than from wording.

### F4 — CONFIRMED (medium): `verification.readback` is emitted with `success=True` when no read-back happened

Observed (T13, real engine): a custom mutating capability with
`default_verification=None`, executed under a plan-requested `non_empty`
policy, completes:

```
task.status = completed, step.status = succeeded, applied_policy = non_empty
events: mutation.attempted, mutation.succeeded, verification.passed,
        verification.readback {success: True, detail: {reason: "", policy: "non_empty"}}
```

`_verify_step` unconditionally calls `_independent_readback` and emits the
event (`engine.py:5365–5390`); `_independent_readback` returns
`(True, "", {})` for any policy outside `write_verified`/`append_verified`
(`engine.py:5421–5436`). The audit trail therefore attests to an independent
confirmation that never occurred, and the mutation is "verified" only by the
executor's own well-shaped self-report. In the same probe PR #30 also completes
the task (no readback event, no independent evidence), so this is a shared
semantic gap, not only an Agent 10 defect.

### F5 — CONFIRMED (high): skipped required work leaves the goal ACTIVE and re-plans on every call

Observed (S3: planner returns one required step already `SKIPPED`, the normal
memory-guidance shape; memory disabled):

| Call | task.status | goal.status | tasks | capability calls |
| --- | --- | --- | --- | --- |
| `run_goal` #1 | `failed` | `active` | 1 | 0 |
| `run_goal` #2 | `failed` | `active` | 2 | 0 |

`progress.py` treats a failed latest-plan task as "replan" (Rule 9, ~L429) and
has no `work_skipped` blocker, so every later call plans, fails and records
another episode. The task-level verdict is right (required work did not
succeed); the **goal** never reaches a durable non-success state. This is
acceptance condition #2 unmet and Round-3 gate R3-G04 failing on `a10`
independently reproduced. PR #30's goal rule (`work_skipped` blocker,
`engine.py:2375–2395`, `progress.py:454–490`) is the missing piece.

### F6 — CONFIRMED (high, PR #30): a task whose only required step was skipped is durably `COMPLETED`

At `3309d2cc`, `engine.py:3489–3493` still reads "every step handled → terminal
COMPLETED", with `task.completed` emitted and no inspection of required work or
step outcome. PR #30's own regression test encodes it:
`tests/test_f03_skipped_work.py:244` asserts task statuses
`["failed", "completed"]` for (failed run, skipped run). PR #30 therefore fixes
the **goal** (blocked with `work_skipped`) and the **memory** (episode failed),
but not the **task**, contradicting acceptance condition #1 ("every required
step executes and passes authoritative verification before a task can be
successful").

Consequence for the integration decision: `a10` and PR #30 each hold one half.
`a10` passes R3-G01 and fails R3-G04; PR #30 passes R3-G04 and fails R3-G01.
Neither is a candidate alone.

### F7 — CONFIRMED (high): PR #31 infers permission denial from error wording

At `baa315b`, `arion/state/outcome.py` maps `FAILED` + error text through
`DENIAL_MARKERS` (`"not permitted"`, `"outside boundary"`, `"fail closed"`, …)
to `StepOutcome.DENIED`. Executed:

```
StepStatus.FAILED, error "capability raised: not permitted"  -> denied
StepStatus.FAILED, error "boom"                              -> failed
```

This resurrects the false-denial path the audit closed, and the work orders
explicitly exclude that module. It must not be ported, whatever else is taken
from PR #31.

The same tree's `declared = result.get("ok")` verification gate
(`engine.py:5296`) and the `ok` field in `http.get` observations are genuine,
useful requirements. They are **not** present in PR #30 at `0b00b32` or
`3309d2cc` (`git grep '"ok"'`/`get("ok")` over `arion/` finds no verification
use), so the work order's phrase "PR #30's rule that capability-declared
`ok=False` overrides body-shape checks" does not match the code at either SHA.
Recommendation: port the `ok` gate from PR #31, attribute it correctly, and do
not port its classifier.

### F8 — CONFIRMED (medium, shared): a mutation with no declared verification and an explicit shape-only policy is "verified" by shape alone

T13 completes on both `a10` and PR #30 (see F4). Agent 10's
`resolve_verification_policy` honours an explicit known policy for a mutating
action when the capability declares no default (`registry.py:455–475`); the
read-back path only covers `write_verified`/`append_verified`. Agent 3's
`classify_verification` rejects this case by construction: a mutation is
verified only by a policy in the capability's `trusted_verification`, otherwise
`UNVERIFIABLE` (`outcomes.py:114–138`). That is the correct rule for
acceptance #1; the "keep custom mutators executable" argument (ADR-060 D5) is
satisfied by allowing execution with `UNVERIFIABLE`, not by calling it success.

### F9 — DESIGN (medium): legacy rows are over-blocked and cannot be distinguished from forged ones

`PlanStep.from_dict` defaults `required` to `True` (fail closed, correct), but a
row with `status="succeeded"` and **no** `attempts`/`attempt_results` is
refused by `step_earned_success` (`attempts > 0`). Matrix T8: `a10` fails the
timeline, Agent 3 reports `achieved`. Neither can tell "this row was written by
a pre-attempt engine" from "this row never dispatched". A row imported from an
older schema or written by a non-engine writer would be re-failed on resume,
converting a historical success into a new failure — which acceptance #8's
"correct without deleting history" spirit does not license. Recommended rule:
an **absent** attempts key means legacy (accept the label as best available
evidence, Agent 3's `_accomplished`), a **present** zero means never dispatched.

### F10 — DESIGN (medium, Agent 3's model): in-doubt is not derivable from a stale RUNNING row

Matrix T11/T12: `step_outcome` returns `NOT_RUN` for any `PENDING`/`RUNNING`
row **before** consulting the mutation ledger (`outcomes.py:210–215`), so a
crashed mid-mutation step can never become `IN_DOUBT` from evidence, and
`evaluate_completion` reports `NOT_ACHIEVED` instead of `IN_DOUBT`. The replay
fence is separate (`unsettled_mutations`, L365–406) and correct, but the verdict
loses "the world may have changed". `Achievement` also has no `DENIED`/`SKIPPED`
value; both collapse into `NOT_ACHIEVED`/`PARTIAL` at task level (step level
retains the cause).

### F11 — CONFIRMED (low): attempt evidence contradicts the step verdict

When a conflict is detected and the last attempt verifies, the engine sets
`attempt_results[-1]["verified"] = True` and `step.status = SUCCEEDED` and then
returns (`engine.py:5179–5185`), while `conflicted` makes the step
unenforceable for completion. The retained evidence therefore says "verified"
about a result the contract calls "not established". No production consumer
reads `attempt_results` today (only this branch's own tests), so the practical
risk is a future reader.

### F12 — CONFIRMED (high): a registry-declared semantic success condition does not outrank an explicit shape-only policy for read-only actions

`http.get` itself is protected on `a10` — its `ActionSpec` carries
`default_verification = schema_keys[status, body]` plus an
`observation_contract` that rejects non-2xx (`http.py:216–219`,
`engine.py:5510–5524`) — but that is a property of one capability, not of the
engine. `resolve_verification_policy` returns the plan's explicit policy for
any **read-only** action (`registry.py:455–468`), so a capability that declares
`default_verification = http_status_ok` is overridden by a planning model that
asks for `non_empty`. Reproduced with the same fixture the Round-2 gate uses
(`FakeHttp`, a read-only capability declaring the semantic default):

```
a10  : task completed, step succeeded, applied policy non_empty,
       observed status 500, no verification.normalized event
pr30 : task failed,    step failed, applied policy http_status_ok (registry)
```

A 500 response with a body is therefore a **successful task** on `a10`
whenever the capability is not the built-in HTTP client. This is the F04 defect
class the work orders require to stay closed, and it is reproduced here, not
inferred from Agent 1's matrix. The durable step also records the weaker
policy, so nothing downstream can tell that a semantic default existed.

### F13 — CONFIRMED (medium): `PlanStep.verification = None` crashes plan persistence

A planner that returns a step with no verification object makes `to_dict`
raise `AttributeError: 'NoneType' object has no attribute 'policy'`
(`models.py:211`) inside `_plan`; the exception handler's own
`storage.save_task(task)` raises the same error, so the plan is never
persisted. Reproduced identically on `a10` and on PR #30 (`3309d2cc`,
`models.py:129`). Agent 3's `to_dict` handles `None` explicitly
(`f10fda7:arion/state/models.py:189–200`). Consequence: the "verification
absent" semantics that ADR-060 D5 relies on cannot be produced by any planner
on either tree; a legacy/imported `None` row crashes instead of failing closed.

### F14 — CONFIRMED (high): `http_status_ok` is a registry-accepted policy the verifier cannot evaluate

`KNOWN_VERIFICATION_POLICIES` on `a10` contains only
`non_empty|schema_keys|write_verified|append_verified`
(`registry.py:391–396`), yet `resolve_verification_policy` will apply a
registry-declared default verbatim. A read-only capability whose
`default_verification` is `http_status_ok` (with an empty requested policy, so
the registry authority applies) fails verification on `a10`:

```
a10   : policy http_status_ok, step failed, task failed, "verification failed", 2 attempts
pr30  : policy http_status_ok, step succeeded, task completed
```

`http.get` avoids this only because `a10` changed its default to
`schema_keys` + contract. Any capability (including a future non-HTTP one)
that declares the documented semantic policy, and any plan rehydrated with it,
fails closed on a policy the registry itself recommends. This is the
mechanism behind R21-C06's `c06_success_status_is_still_success` failing on
`a10` in Agent 1's matrix — now reproduced independently, not accepted on the
matrix's word.

## Evidence

### E1 — 17-timeline matrix (same durable row, each tree's own classifier)

Columns: predicate result at `1b1f691` (Agent 10) and at `f10fda7` (Agent 3),
then the task/episode consequence.

| # | Timeline (durable row) | a10 | a3 | a10 episode / a3 achievement | Note |
| --- | --- | --- | --- | --- | --- |
| T1 | success then failure, same obs | FAIL | not_achieved | failed / not_achieved | agree |
| T2 | failure (unverified) then verified success, different obs | **FAIL** | **achieved** | failed / completed+allow_positive | F1 |
| T3 | failure then success, same obs | PASS | achieved | completed / achieved | agree |
| T4 | success then failure, different obs | FAIL | not_achieved | failed / failed | agree |
| T5 | required succeeded + optional failed | PASS | achieved | completed / achieved | agree |
| T6 | required skipped + optional succeeded | FAIL | partial | failed / failed | agree on non-success |
| T7 | no required steps | FAIL | not_achieved | failed / failed | fail closed both |
| T8 | legacy succeeded, attempts absent | **FAIL** | **achieved** | failed / completed | F9 |
| T9 | denied required step (decision event) | FAIL | not_achieved (denied step) | denied / denied | agree |
| T10 | error text "not permitted", no decision | FAIL | not_achieved (failed step) | failed / failed | no false denial in either |
| T11 | interrupted before effect (RUNNING row) | FAIL | not_achieved (not_run) | failed / failed | F10 |
| T12 | interrupted after effect (RUNNING row) | FAIL | not_achieved (not_run) | failed / failed | F10 |
| T13 | mutation verified by shape only | **PASS** | **unverified** | completed / failed | F8 |
| T14 | optional step conflicted, required ok | PASS | achieved | completed / achieved | conflict can vanish on optional work |
| T15 | `http.get` 500, `http_status_ok` | PASS at row level | FAIL | completed / failed | row label never occurs (engines refuse 500) |
| T16 | `http.get` 500, `non_empty` | PASS at row level | FAIL | completed / failed | `http.get` contract rejects; a custom capability does complete (F12) |
| T17 | succeeded with no policy | PASS at row level | unverified | completed / failed | unreachable via engine (`from_dict` supplies `non_empty`) |

"PASS at row level" for T15–T17 means the predicate trusts a label the engine
does not currently produce **for that capability**; it is defence-in-depth, not
a reproduced false success. T16's shape *is* reproduced end-to-end for a custom
capability (F12/E7: 500 body, `non_empty`, task completed), and T13 is
reproduced as-is (F4/F8).

### E2 — engine probes (exact commands)

```bash
# trees, read-only extraction
for t in a10:1b1f691 a3:f10fda7 pr30:3309d2cc pr31:baa315b; do
  git archive "${t##*:}" | tar -x -C "/tmp/arion-cmp/${t%%:*}"
done

# classifier matrix (each runs in its own tree)
/tmp/arion-venv/bin/python /tmp/arion-cmp/matrix_a10.py > /tmp/arion-cmp/a10.json
/tmp/arion-venv/bin/python /tmp/arion-cmp/matrix_a3.py  > /tmp/arion-cmp/a3.json

# real-engine timelines
/tmp/arion-venv/bin/python /tmp/arion-r22/probe_timelines.py        # S1, S2, S3
/tmp/arion-venv/bin/python /tmp/arion-r22/probe_http500.py /tmp/arion-cmp/a10
/tmp/arion-venv/bin/python /tmp/arion-r22/probe_http500.py /tmp/arion-cmp/pr30
/tmp/arion-venv/bin/python /tmp/arion-r22/probe_mutation_shape.py /tmp/arion-cmp/a10
/tmp/arion-venv/bin/python /tmp/arion-r22/probe_mutation_shape.py /tmp/arion-cmp/pr30
/tmp/arion-venv/bin/python /tmp/arion-r22/probe_denied_bucket.py /tmp/arion-cmp/a10
```

### E3 — minimal reproducer for F1 (no repository file changed)

```python
class FlakyRead:                       # retry_safe read
    name = "probe.flaky"
    actions = [ActionSpec(name="read", required_scope="filesystem:read",
                          risk="low", side_effects="read_only",
                          idempotent=True, retry_safe=True)]
    def __init__(self): self.calls = 0
    def execute(self, action, params):
        self.calls += 1
        return {"wrong": 1} if self.calls == 1 else {"value": 2}

step = PlanStep(index=0, intent="read", capability="probe.flaky", action="read",
                scope="filesystem:read", params={"path": "x"},
                verification=VerificationPolicy("schema_keys", {"keys": ["value"]}))
# run_goal(...) -> step.status succeeded, attempts 2, conflicted True
#              -> task.status failed
#              -> task.error "...step 0 succeeded (conflicting observations ...)"
```

### E4 — PR #30's own test pins the task-level false success

`/tmp/arion-cmp/pr30$ pytest tests/test_f03_skipped_work.py -q` → `18 passed`.
Line 244 of that file asserts `[t.status.value for t in tasks] == ["failed",
"completed"]` for the skipped-work run.

### E5 — suite state (false green)

Full Agent 10 suite at `1b1f691`: **2162 collected = 2151 passed, 2 skipped,
9 xfailed, 0 failed, exit 0** (`/tmp/arion-r22/full-suite-a10.log`) — the branch is green
while F1, F2, F3, F4 and F5 reproduce on it. Specifically,
`tests/test_outcome_truth_cases.py::test_case10_conflicting_attempts_are_retained_and_not_promoted`
runs exactly the F1 timeline (`[{"transient": "busy"}, {"content": "B"}]`) and
passes, because its oracle `canonical_outcome` (`L491–520`) encodes the same
"conflicted → UNVERIFIABLE" rule as the implementation. An oracle that mirrors
the implementation cannot falsify it.

### E6 — claims check

| Claim | Source | Observed at the named SHA |
| --- | --- | --- |
| "PR #30 keeps `ok=False` authority" | work order, Agent 6 section | **Not in code** at `0b00b32` or `3309d2cc`; it is in PR #31 (`baa315b`) |
| "a10 fails R3-G01" | Round-3 gate matrix | **No** — `ok` on a10/a10r3; the task does fail on skipped work (S3) |
| "a10 fails R3-G04" | Round-3 gate matrix | **Confirmed** independently (S3: 2 calls → 2 tasks, goal active) |
| "a10 fails R3-G05" | Round-3 gate matrix | **Confirmed** independently (F3; no denial event, `denied=[0]`) |
| "a10 fails `c06_http_500_valid_body_proposer_policy_is_overridden`" | Round-3 gate matrix | **Confirmed** independently (F12): with a read-only capability declaring `http_status_ok`, a 500 body completes the task on `a10` and fails on PR #30. The built-in `http.get` is protected only by its own `observation_contract` |
| "a10 fails `c06_success_status_is_still_success`" | Round-3 gate matrix | **Confirmed** independently: `http_status_ok` is unevaluable on `a10` (F14) |

### E7 — F12/F13/F14 probes (same fixture, two trees; changed bytes only in the probe)

```
a10  FakeHttp(default http_status_ok) + plan non_empty + 500
     -> task completed, step succeeded, policy non_empty, observed status 500
pr30 same fixture
     -> task failed, step failed, policy http_status_ok, verification.normalized

a10  custom read, default http_status_ok, requested "" + 200
     -> task failed after 2 attempts ("verification failed")
pr30 same fixture
     -> task completed

a10 / pr30  PlanStep(verification=None)
     -> AttributeError in models.to_dict during _plan; the save in the
        exception handler raises the same AttributeError
a3   same row
     -> serializes (to_dict handles None)
```


## Risk

| ID | Severity | Reachability | Impact |
| --- | --- | --- | --- |
| F1 | High | any retry-safe capability whose first attempt fails verification without a transient error (malformed payload, partial body, 429-shaped body) | genuine success recorded as failure; required-work failure; negative/neutral learning; self-contradictory error text |
| F2 | High | two plan steps reading the same mutable resource | false failure, `unverifiable` memory, avoid-ish guidance on a working plan |
| F3 | Medium | every task | durable episode evidence claims denials that never happened; any future/other consumer of the field would file false permission knowledge |
| F4 | Medium | mutating capability without `default_verification`, plan-selected shape policy | successful completion with audit evidence asserting an independent read-back that did not occur |
| F5 | High | memory guidance skips a required step | unbounded re-planning: tasks, episodes and audit rows accumulate with no terminal goal state |
| F6 | High | PR #30, any skipped required step | `COMPLETED` task row and `task.completed` event; contradicts acceptance #1 regardless of goal blocking |
| F7 | High | PR #31 classifier | a tool error containing "not permitted" becomes a permission belief |
| F8 | Medium | custom mutator, explicit shape policy | success claimed on a self-report; same class as F4 |
| F9 | Medium | legacy/imported rows | historical success re-failed on resume, or forged row accepted — the two cannot be told apart |
| F12 | High | any read-only capability declaring a semantic default; plan requests a shape policy | HTTP 400/500 body recorded as a completed task (F04 regression) |
| F13 | Medium | any planner/writer emitting `verification=None` | plan persistence crashes (and the error path crashes again); no step row, no fail-closed verdict |
| F14 | High | capability declaring `http_status_ok` as its default, or a plan rehydrated with it | a registry-sanctioned policy is unevaluable: genuine success becomes failure after two attempts |

## Recommended action

Smallest safe change set, in dependency order. None of it is implemented here.

1. **Conflict rule (F1, F2, F11).** Only attempts that passed verification are
   observations of the postcondition. Compare the new verified observation with
   prior **verified** observations, and only for actions whose `resource_kind`
   names an immutable/versioned target; for mutable resources, keep the history
   and do not block. When a conflict does block, set the step to
   `FAILED`/`UNVERIFIABLE` — never `SUCCEEDED` — and do not write
   `verified=True` on the retained attempt.
   Alternatively retire `conflicted` as an authority and keep `attempt_results`
   as audit only (Agent 3's model needs neither).
2. **Denial provenance (F3).** Build `denied_steps` only from
   `permission.denied`/`approval.denied` events; delete the dead
   `_DENY_MARKERS` table; add an ordinary test that a completed episode has
   `verification.denied == []`.
3. **Read-back honesty (F4).** Emit `verification.readback` only when a policy
   requires independent confirmation; make `_independent_readback` return a
   distinguishable "not applicable" that the caller does not log as success.
4. **Mutation authority (F8).** Port Agent 3's rule: a mutating step is
   verified only by a policy in `ActionSpec.trusted_verification`, otherwise
   `UNVERIFIABLE` (execution allowed, success not).
5. **Semantic verification defaults (F12, F14).** Make a registry-declared
   semantic policy outrank an explicit plan request for read-only actions too
   (PR #30 `registry.py:548–553`), and either implement `http_status_ok` in
   `_verify` or reject the declaration at registration. Disagreement between
   `KNOWN_VERIFICATION_POLICIES` and the verifier must be impossible.
6. **Serialization (F13).** Handle `verification=None` in `to_dict` exactly as
   Agent 3 does; a row that cannot be persisted must fail closed with a typed
   error, not with `AttributeError` in the plan path and again in its handler.
7. **Goal disposition (F5) + task disposition (F6).** Keep the task-level
   predicate (required-only, no vacuous success, dispatch required) **and** add
   PR #30's goal-level `work_skipped` blocker with stale-blocker clearing.
   Neither tree has both.
8. **Legacy boundary (F9).** Treat an absent `attempts`/`attempt_results` key as
   legacy (label is best evidence) and a present `0` as never dispatched.
9. **Agent 3 model patches before the port (F10).** `RUNNING`/`PENDING` +
   `mutation.attempted` with no terminal settlement must yield `IN_DOUBT`, not
   `NOT_RUN`; add `DENIED`/`SKIPPED` achievement values or state explicitly that
   the task verdict collapses them.
10. **Do not port** `arion/state/outcome.py` (text-marker denial), PR #30's
   "every step handled = COMPLETED" task rule, or any second outcome module.

## Integration

Agent 6 is the only production writer. Exact files and what to take:

| File | Action |
| --- | --- |
| `arion/state/outcomes.py` (new, from Agent 3 `f10fda7`) | port with F10 patches; delete `completion_shortfall`/`step_earned_success` from `models.py` once all call sites move |
| `arion/memory/promotion.py` (new, from Agent 3) | port unchanged; it reads episode evidence, not wording |
| `arion/state/models.py` | add `PlanStep.outcome`; keep `required`; `attempt_results`/`conflicted` either removed or explicitly audit-only (F11) |
| `arion/orchestration/engine.py` | call `evaluate_completion` at both completion sites (L3013, L3688); patch conflict logic L5147–5185; `ok is False` gate before policy checks; no readback event without an observer |
| `arion/cognition/progress.py` | add `work_skipped` blocker + stale clearing from PR #30 L454–490; keep `step_earned_success`-style authority via the new outcomes module |
| `arion/memory/lifecycle.py` | filter `denied_steps` by event kind (F3); persist `achievement` + `step_outcomes` from the verdict |
| `arion/capabilities/registry.py` | declare `trusted_verification`; make semantic defaults outrank a plan request for read-only actions too (F12); keep `KNOWN_VERIFICATION_POLICIES` equal to what `_verify` can evaluate (F14) |
| `arion/capabilities/http.py` | keep the `ok` field and `http_status_ok` default; keep the `observation_contract` as defence in depth |

Compatibility: PR #30 has 13 regression test files (367 tests) that the Agent 3
and Agent 10 trees cannot collect (missing `arion.state.intents`,
`unsupported_intent`, `RISK_LEVELS`). Any port must run those unchanged
(Agent 1's matrix already records 105–128 failures on the candidate trees); this
review does not excuse them.

The work is safe to port as *semantics*; it is not a merge proposal and must
not be merged by this agent.

## Limitations

- The classifier matrix uses hand-built durable rows (`registry=None` except
  T13); reachability was established separately by engine probes for F1, F2,
  F4, F5, F8, F12, F13, F14 and F6 (PR #30) — T8, T11/T12, T14 remain row-level
  only.
- No crash/recovery probe was run here; F10's replay claim rests on reading
  `unsettled_mutations` plus the Round-3 G06 evidence, not on a new crash test.
- Agent 3's tree was extracted and its classifiers executed, but its full suite
  was not run; its own gates are Agent 1's measurement, not mine.
- PR #30 was evaluated at `3309d2cc` (coordinator commit). Its earlier
  reliability commit `0b00b32` was only checked for the `ok`-gate claim.
- No CI exists, so no statement here is CI evidence; every number is a local
  run on Python 3.11.2 / pytest 9.2.0.
- The suite tally above is from this sandbox; the workspace has reverted between
  sessions before, so the exact SHA and the tally must be re-measured together.

## Verdict

| Artifact | Verdict |
| --- | --- |
| `completion_shortfall` (required-only, fail-closed, no vacuous success) | **RETAIN AS REQUIREMENT** — port the predicate's meaning into `evaluate_completion` |
| `step_earned_success` | **PORT PATCH** — keep "dispatched + not conflicted", restrict conflict to verified evidence, add the legacy-key distinction |
| `attempt_results` | **RETAIN AS EVIDENCE** — audit only, never authority |
| `conflicted` (cross-attempt and cross-step) | **PORT PATCH** — as implemented it produces false failures (F1, F2); do not carry the rule as-is |
| Agent 10's model-level contract as an implementation | **RETIRE** (agrees with Agent 1 D-1); its four insights above survive as requirements |
| Agent 10's episode `denied` bucket | **REJECT** — defect, fix before any port |
| Agent 3 `arion/state/outcomes.py` + `arion/memory/promotion.py` | **RETAIN AS SEMANTIC REFERENCE**, port with F10 patches |
| PR #30 goal rule (`work_skipped`) | **PORT AS REQUIREMENT** |
| PR #30 task rule ("every step handled → COMPLETED") | **REJECT** |
| PR #31 `arion/state/outcome.py` | **REJECT** (text-marker denial) |
| PR #31 `ok is False` gate + `ok` field | **PORT AS REQUIREMENT** (attribute to PR #31) |
| PR #30 semantic-default precedence (`SEMANTIC_VERIFICATION_POLICIES`) | **PORT AS REQUIREMENT** (F12) |
| Agent 10 `_verify` policy set (no `http_status_ok`) | **PORT PATCH** — implement the policy or reject it at declaration (F14) |
| Overall | **NEEDS MORE EVIDENCE** on one point only: whether any row in production storage predates `attempts`; everything else is decided above |
