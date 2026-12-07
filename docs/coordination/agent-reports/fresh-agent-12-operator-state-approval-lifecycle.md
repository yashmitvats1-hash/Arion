# Fresh-12 — Operator-state and approval-lifecycle validation

**Assignment:** Issue #77 §4, lane *Fresh-12 — Operator-state and approval-lifecycle validation* ("can begin immediately: operator-state inventory"; candidate rerun after Agent 1 designates the canonical ref).
**Status of this report:** §1–§9 are the read-only inventory on `main` = **baseline / non-canonical** (Issue #77 §3.5). **§10 is the same-SHA rerun on the canonical pin `5c505a413de867d485a53ad8d66da5bd097cb9c2`** and supersedes the earlier "candidate rerun: NOT RUN" status. Both runs are local, neither is CI, and the release state is unchanged (HOLD).
**Release state:** unchanged by this report (HOLD / NOT READY).

| Field | Value |
|---|---|
| Fresh identity | **Fresh-12** (a new identity; *not* existing Agent 12/Collaboration, and not a production owner — Issue #77 §2) |
| Report path | `docs/coordination/agent-reports/fresh-agent-12-operator-state-approval-lifecycle.md` |
| Branch | `arena/cf5f5ac2-arion` (fixed session branch; never renamed, never force-pushed) |
| Report commit / PR | recorded in PR #67 (this file's commit) — PR kept **open, unmerged** |
| Tested source SHA | `main` `77dad38ed05e4992a471f86c205a626e96ab81a0` (working tree identical to that commit for all production paths — see §9) |
| Coordination branch tip read | `a4e3fa4b8a6de86d5f56903e54281d2ca54950eb` |
| Environment | CPython 3.11.2, pytest 9.2.0, local sandbox; `.venv` editable install (`pip install -e ".[dev]"`) |
| CI | **none.** `gh run list` returns no runs; no workflow exists on `main`. Nothing in this report is CI evidence. |
| Production code changed | **No** — zero edits under `arion/**`, `docs/adr/**`, `.github/**`, shared tests/fixtures |

---

## 1. Assignment, owners coordinated with, and overlap boundary

Issue #77 asks Fresh-12 to review the operator-visible representation and lifecycle of **completed, failed, blocked, denied, awaiting-approval, cancelled, expired, in-doubt and recovered** operations, decide whether each is distinguishable in `status`/`events`/`approvals` output, judge whether cancellation and expiry are *truthful and safe*, and produce a state table plus uniquely owned tests — while explicitly **not** implementing a UI, changing the CLI, or modifying approval production code.

| Existing owner | Their lane | My boundary (what I deliberately did not do) |
|---|---|---|
| Agent 16 | CLI / operator-state review | I did not open or modify their reports; I add independent, executable operator-visibility evidence only |
| Agent 19 | approval / safety (F07b, F19-5, F19-6) | I do not claim approval **binding** findings; I only report what the *queue surface* shows |
| Agent 14 | approval lifecycle | I do not re-derive the approval lifecycle matrix; I test operator-visible truthfulness of its end states |
| Agent 21 | terminality / required-vs-optional | I do not claim terminality semantics; my finding F12-01 is about **display**, and is explicitly compatible with their open D1 terminality item |
| Agent 6 | sole production writer | No fix proposed as a patch; §8 offers bounded options for them to decide |

**Blockers carried into this report**

1. **No canonical candidate ref.** Re-verified in this session: `git ls-remote origin 'refs/heads/candidate/*' 'refs/heads/canonical/*'` → *empty*; `gh run list` → *no runs*. Therefore "Fresh-12's candidate UI/state rerun" is **NOT RUN**, and every result here is labelled baseline.
2. **Issue #77's 12 assignment comments are not visible to this session's token.** `gh api repos/yashmitvats1-hash/Arion/issues/77/comments --jq length` → `0`; the issue timeline shows 12 `cross-referenced` events and no `commented` events. I proceeded from the assignment text in the Issue #77 body (§4), which is unambiguous for Fresh-12. Exact command and result recorded so the coordinator can check whether the comments were posted to a different repository/identity, or are simply invisible to this integration. (Same class of failure as the `Resource not accessible by integration` errors recorded in PRs #62/#44 and my own Issue #64 attempt.)

---

## 2. Source snapshot and files inspected

All paths at `77dad38ed05e4992a471f86c205a626e96ab81a0`:

| Path | Lines read | Why |
|---|---|---|
| `arion/interfaces/cli.py` | 1–330 (parser), 1100–1240 (approvals/goals rendering), 1040–1100 (recovery rendering) | Every operator surface under test |
| `arion/cognition/goals.py` | 340–370 (`cancel`/`fail_goal`/`complete_goal`), 840–940 (`evaluate` persistence, `summarize`) | Where displayed truth comes from |
| `arion/state/models.py` | 237–260 (`GoalStatus`, `GOAL_TRANSITIONS`) | The vocabulary available to represent state |
| `arion/orchestration/engine.py` | 195–215 (stores, TTL), 1627–1665 (expiry), 2334–2400 (approval resolution) | Lifecycle decisions behind the surfaces |
| `arion/bootstrap.py` | 1–240 (composition root, policy, engine construction) | Whether the CLI can reach expiry/approval states at all |
| `arion/state/approvals.py`, `arion/state/recovery.py` | full | Status enums and bounded metadata |
| `scripts/demo_adr019_write_approval.py`, `scripts/demo_adr020_append_recovery.py` | 55–150 | Reproduction of approval/recovery wiring *outside* the CLI |

Commands used (all local, all read-only against the product):

```
.venv/bin/arion --db <tmp>/<case>.db goals list|show|progress|cancel <id>
.venv/bin/arion --db <tmp>/<case>.db tasks | status <task_id>
.venv/bin/arion --db <tmp>/<case>.db approvals list|show|approve|deny <id>
.venv/bin/arion --db <tmp>/<case>.db recovery list|acknowledge <id>
.venv/bin/arion --db <tmp>/<case>.db events
```

Engines for the approval/recovery cases were built from the product's own public constructors (`SQLiteStorage`, `CapabilityRegistry`, `ResourcePolicy`, `ArionEngine`, `GoalManager`) — the same wiring the demos use — because the shipped CLI policy can never produce an approval (see F12-05). Those DBs are then read by the **real CLI subprocess**, so the observations are genuinely operator-facing.

---

## 3. The state table (primary deliverable)

Observed output, `main` @ `77dad38`, one scenario per state. `—` = command printed nothing.

| Required state | `goals list` | `goals show` | `goals progress` | `tasks` | `status <id>` | `approvals list` | `recovery list` | Distinguishable? |
|---|---|---|---|---|---|---|---|---|
| **completed** | `completed` | `status=completed`, progress 1.0, `next_action=complete` | `completed`, `next_action=none` | `completed` | `COMPLETED`, steps `[ok]` | — | — | **Yes** (control) |
| **awaiting approval** | `blocked` | `blocked`, `blockers: 1` → `approval_pending` | `next_action=await_approval` | `awaiting_approval` | `AWAITING_APPROVAL` + `[A]` + approve hint | `pending … goal=<id>` | — | **Yes** (control) |
| **denied (policy)** | **`active`** | **`status=active`, `blockers: 0`**, stale progress `next_action=continue`, `tasks: 0` | `next_action=replan`, `failed: 1`, reason `world_changed` | `failed` | `FAILED`, `error: scope 'http:get' not permitted by policy` | — | — | **No at goal level.** Only the task error text and `events` (`permission.denied`) reveal it |
| **denied (approval)** | **`active`** | **`active`, `blockers: 0`**, stale `tasks: 0` | `replan`, `failed: 1` | `failed` | `FAILED`, `error: approval denied` | `denied` | — | **Partially** (approval row + task error); goal view says "active" |
| **failed (verification/exec)** | `active` | `active`, blockers 0 (stale snapshot) | `replan`, `failed: 1` | `failed` | `FAILED` + step error | — | — | **Partially** (task-level only) |
| **expired** | **`active`** | **`active`, `blockers: 0`** | `replan`, `failed: 1` | `failed` | `FAILED`, `error: approval expired; recovery requires new authorization` | `expired … expired_at=…` | — | **Only if a TTL is wired**, which the shipped CLI never does (F12-05) |
| **in-doubt (recovery required)** | `blocked` | `blocked`, `blockers: 1` → `recovery_required` | `next_action=resolve_blocker` | `failed` | `FAILED`, `error: mutation failed: …; recovery required` | — | `required … on notes.txt` | **Yes** — the best-behaved state |
| **recovered (acknowledged)** | `active` | `active`, `blockers: 0` | `replan`, `failed: 1` | `failed` (unchanged text "recovery required") | `FAILED` (same text) | — | `acknowledged … acknowledged_by=user:alice` | **Only in `recovery list`**; the goal/task view gives no "handled" signal |
| **cancelled (idle)** | `cancelled` | `cancelled` | `terminal: True`, `next_action=none` | (unchanged) | — | — | — | **Yes** |
| **cancelled (while awaiting approval)** | `cancelled` | `cancelled` **but `blockers: 1` `approval_pending`** | `terminal: True` | **`awaiting_approval`** | **`AWAITING_APPROVAL` + "run `approvals approve`"** | **`pending`** | — | **No** — see F12-03 |

**Summary of the vocabulary problem (F12-06).** `GoalStatus` has exactly six values — `active, paused, blocked, completed, failed, cancelled` (`arion/state/models.py:237-257`). Five of the nine states my assignment enumerates have no goal-level representation: approval-pending and in-doubt map to `blocked`; denied, expired and acknowledged map to **`active`** (or `failed`). Because `goals list --status` filters on those six strings only, no CLI invocation can list "goals waiting on me for authorization" — the one category an operator most needs.

---

## 4. Findings

Severity is about **operator truthfulness**, not exploitability. None of these is a security bypass; the safety controls I did test all held (§6).

### F12-01 (HIGH) — a policy-denied goal is reported `active` with zero blockers
A goal whose only task was DENIED by policy returns `status: active` from `arion run`, lists as `active`, and `goals show` prints `blockers: 0`. The only durable evidence of the denial is the task error text and `permission.denied` in `events` (which has no type filter — only `--task`). Denial requires an operator decision (grant a scope, configure a boundary, or change the goal); every *other* operator-actionable state (approval, recovery) is surfaced as a typed `blocked` blocker. The most actionable state is the least visible.
Node: `test_denied_goal_is_not_reported_active`.
**Not claimed:** I do not claim this is the same defect as Agent 21's D1 (first-call terminality). Terminality is about whether the goal *becomes* failed/blocked durably; this finding is that the goal *displays* `active` with no blocker. They share a root area and should be fixed together.

### F12-02 (HIGH) — `goals show` renders a stale evaluation that contradicts `goals progress`
`GoalManager.summarize()` returns `goal.progress_metadata` (`arion/cognition/goals.py:933`), the **persisted** snapshot; `goals progress` calls the non-mutating live evaluation. Measured on one DB, one goal, same second:

- `goals show`: `next_action 'continue'`, `'tasks': 0`, `reason 'initial_plan'`
- `goals progress`: `next_action=replan`, `'tasks': 1`, `'failed': 1`, `reason 'world_changed'`

I also confirmed there is exactly **one** persisted evaluation for that goal (the pre-task one): `progress.evaluated`/`goal.evaluated` with `next_action=continue`, `tasks=0`; no post-failure evaluation was persisted. So `show` is not merely "slightly behind" — it presents creation-time evidence after the task has failed, with no age indicator.
Node: `test_goal_show_progress_matches_live_progress`.

### F12-03 (HIGH) — cancelling a goal leaves an actionable-looking approval that cannot succeed
After `arion goals cancel <goal>` while a step awaited approval:

- goal: `cancelled` (v3) ✔
- `goals show`: `blockers: 1` — still `approval_pending` on a terminal goal
- `tasks`: **`awaiting_approval`**
- `status <task>`: **`AWAITING_APPROVAL`** and "awaiting approval: `arion approvals list` then `arion approvals approve <approval_id>`"
- `approvals list`: **`pending`**

The instruction is a dead end: `approve` exits 1 with `cannot revive a terminal goal`. Retrying with `deny` also exits 1 with the same message, and both attempts leave the row `denied` with `decided_by=system:terminal_goal` (measured, see F12-04). So the row is not closable *deliberately* — it is closed by whichever rejected command the operator happens to try first, and with no TTL wired (F12-05) it otherwise stays `pending` indefinitely. Net effect: a `status` screen issuing an instruction that always fails, and a queue entry whose final state is decided by accident.
Node: `test_cancelled_goal_exposes_no_actionable_approval`.

### F12-04 (MEDIUM) — a *rejected* approval command still mutates the approval record, and the queue shows it as a plain "denied"
`gh`-free reproduction: `approvals approve <id>` on a cancelled goal exits **1** ("cannot revive a terminal goal") **and** the row transitions `pending → denied` with `decided_by=system:terminal_goal`. Closing the row is defensible state-machine hygiene; what is not defensible for an operator is the **representation**: `approvals list` prints a bare `denied`, so a system auto-closure is indistinguishable from a human denial. Only `approvals show` reveals `decided_by=system:terminal_goal`.

Measured for both directions: `approve` on a cancelled goal → exit 1, row `denied`, `decided_by=system:terminal_goal`; `deny` on a cancelled goal → exit 1, row `denied`, `decided_by=system:terminal_goal`. Both commands report failure and both nonetheless change durable state (F12-03).

This matters for audit: the queue is the record of "who authorized what". A reader of `approvals list` sees a denial that no human made — and the operator who typed `approve` sees the opposite of what they asked for, with the change in durable state visible only by re-listing or by opening `approvals show`.
Node: `test_terminal_goal_closure_is_distinguishable_from_operator_denial`.

### F12-05 (HIGH) — the shipped CLI can never expire an approval; `--status expired` is dead
`build_engine()` (`arion/bootstrap.py:213`) never passes `approval_ttl_seconds`, so the engine's TTL is `None` and `expire_stale_approvals()` returns `[]` unconditionally (`arion/orchestration/engine.py:1632`). The CLI never calls it either — only demos and tests do. Measured control: with a **TTL wired**, `now=2099-01-01` expired an approval correctly and the task failed closed with `approval expired; recovery requires new authorization`; with the **CLI composition** and the same `2099` clock, `expired=[]` and the row stayed `pending`.

Consequence: ADR-019 expiry is real code that no operator can reach. Combined with F12-03, approvals can accumulate as permanently `pending`, and `arion approvals list --status expired` is guaranteed empty in production use.
Node: `test_cli_engine_can_expire_stale_approvals`.

### F12-06 (MEDIUM) — no goal-level representation for five required states
See §3's closing summary. `paused` exists but is not one of the states my lane enumerates; conversely there is no `awaiting_approval`, `denied`, `expired`, `in_doubt`, `recovered`. Two states are lossily folded into `blocked`, three into `active`/`failed`. This is the structural cause of F12-01/F12-03: the CLI cannot display a distinction the model cannot store.

### F12-07 (MEDIUM) — `arion tasks` collapses every failure mode into `failed`
A policy-denied task and an in-doubt mutation task render identically (`<id>  failed  <description>`), differing only in the free-text description. `tasks --status` accepts only task statuses, so an operator cannot list "tasks needing authorization" or "tasks with unconfirmed mutations" — they must open each task or read the raw event trail.
Node: `test_task_list_distinguishes_failure_modes`.

### Observation (not a defect) — recovery acknowledgement is truthful but visible only in `recovery list`
After `recovery acknowledge`, the recovery row reads `acknowledged … acknowledged_by=user:alice`, the goal unblocks to `active` with `blockers: 0`, and the failed task truthfully keeps its historical error. That is coherent: history is not rewritten. The gap is only that the goal/task view carries no "a mutation was left unconfirmed and was acknowledged" marker, so an operator reading `goals show` cannot tell a clean failure from one that involved an unconfirmed write. I recorded this as a proposal (§8), not a failing test, because "history must not be rewritten" makes it a design question rather than a bug.

---

## 5. Test matrix — exact node IDs and verdicts

Command (local, not CI):

```
.venv/bin/python -m pytest tests/independent/fresh-12/test_operator_state_visibility.py -v -o addopts= -p no:cacheprovider
```

Result: **10 collected, 4 passed, 6 failed, 0 skipped, 0 xfailed, exit code 1** on `main@77dad38`. Full log: `docs/coordination/agent-evidence/fresh-agent-12/pytest-operator-state-visibility.log`.

| Node ID (`tests/independent/fresh-12/test_operator_state_visibility.py::`) | Kind | Verdict on `main@77dad38` |
|---|---|---|
| `test_completed_goal_is_reported_consistently` | positive control | **PASS** |
| `test_awaiting_approval_is_distinguishable` | positive control | **PASS** |
| `test_cancelled_goal_cannot_be_revived_by_a_later_approval` | negative control (safety) | **PASS** |
| `test_in_doubt_recovery_is_visible_to_the_operator` | positive control | **PASS** |
| `test_denied_goal_is_not_reported_active` | requirement | **FAIL** (F12-01) |
| `test_goal_show_progress_matches_live_progress` | requirement | **FAIL** (F12-02) |
| `test_cancelled_goal_exposes_no_actionable_approval` | requirement | **FAIL** (F12-03) |
| `test_terminal_goal_closure_is_distinguishable_from_operator_denial` | requirement | **FAIL** (F12-04) |
| `test_cli_engine_can_expire_stale_approvals` | requirement | **FAIL** (F12-05) |
| `test_task_list_distinguishes_failure_modes` | requirement | **FAIL** (F12-07) |

**These FAILs are findings about `main`, not regressions I introduced.** The tests assert the operator-visibility requirement; nothing in `arion/**` was modified. They are deliberately *not* `xfail`ed: an xfail would convert a live defect into a green gate, which Issue #77 §3.7 forbids. They live only in my uniquely owned path and must not be added to any release gate by anyone but the owning agents.

Candidate rerun: **NOT RUN** — no canonical branch/SHA exists (re-verified). "PASS on candidate" is therefore unavailable and is not claimed anywhere.

---

## 6. Positive and negative controls actually executed

| Control | Purpose | Result |
|---|---|---|
| Completed goal (`arion run "summarize this repository"`) | proves the surfaces *can* be truthful and the harness observes real output | `completed` at every surface, progress 1.0, exit 0 |
| Awaiting approval | proves a blocked state *is* representable and discoverable | `blocked` + typed `approval_pending` blocker + `AWAITING_APPROVAL` + pending row with goal id |
| In-doubt mutation | proves the recovery gate is the well-behaved comparison case | `blocked` + `recovery_required` blocker + `required` recovery row |
| Approve after cancel (negative, safety) | prove the *safety* property holds even though the display is wrong | approve rejected (exit 1), goal stays `cancelled`, `notes.txt` **not** written |
| CLI composition with `now=2099` (negative, F12-05) | prove expiry is unreachable, not merely unobserved | `expired=[]`, row stayed `pending` |
| Engine with TTL + `now=2099` (positive, F12-05) | prove the expiry code works when wired | 1 approval expired, task failed closed with the expiry error |

So the defects are **truthfulness defects, not authority defects**: in every case where an operator was misled, the underlying control still refused the action.

---

## 7. Limitations / what I did not verify

- Everything is local pytest and local CLI invocation on `main@77dad38`. **Not CI.** No Actions run exists.
- Args: 8 states × 6 surfaces is a large space; I exercised one concrete path per state, not the cross-product (e.g. I did not vary actors, chain identity, or legacy rows without a goal id).
- I did not test the authenticated approval **API** (`arion api`, `arion/interfaces/approval_api.py`) — a second operator surface with its own rendering. It is in neither my lane nor my evidence.
- I did not test `scheduler watch`/telemetry rendering, `locks` rendering, or the webhook notification path; those are other agents' surfaces.
- Fresh-12's assignment also mentions "premature success display". I covered premature *progress/status* display (F12-02) but did **not** attempt false-success on goal completion — that is Agent 14/21/30's area and is already under active measurement. I make no claim about it.
- Line numbers cited are from `77dad38`; they will drift as Agent 6 ports the candidate.

---

## 8. Proposals (not implemented — for the owning agents to decide)

Ordered by cost, all representational, none touching authorization logic:

1. **Close orphan approvals on goal cancellation** (Agent 14/19, Agent 6 to implement): when `GoalManager.cancel()` accepts a transition, close that goal's pending approvals as a distinct `orphaned`/`cancelled` status (never `denied`), and make `arion status` stop printing the approve hint once the goal is terminal. Fixes F12-03 and prevents queue rot.
2. **Never present a stale evaluation as current** (Agent 16, Agent 6): either have `goals show` call the same non-mutating live evaluation as `goals progress`, or label the block `progress (as of <last_evaluated_at>)`. Fixes F12-02 at near-zero cost and removes the show/progress contradiction.
3. **Surface the deciding actor in `approvals list`** (Agent 16/19): append `by=<decision_actor>` for non-pending rows, so `system:terminal_goal` cannot read as an operator denial. Fixes F12-04's representation half. *(Pairs with keeping the existing closure behavior — I am not proposing to let approvals revive terminal goals.)*
4. **Give denial a first-class blocked state** (Agent 21/19, Agent 6): a required step denied by policy should add a typed `authorization_denied` blocker instead of leaving the goal `active` with zero blockers. This is the display half of Agent 21's terminality work and should land with it, not separately.
5. **Wire expiry or retire the promise** (Agent 14/19, Agent 6): either plumb `approval_ttl_seconds` through `build_engine()` (env or config) and call `expire_stale_approvals()` on CLI command start, or state in the docs that expiry is not part of the shipped CLI. Today the code and the operator surface disagree.
6. **Add a failure-reason token to `arion tasks`** (Agent 16): a short reason column (`denied`, `expired`, `recovery`, `verify`) rather than a second CLI command. Fixes F12-07 without changing any state machine.
7. **Add `events --type <kind>`** (Agent 16): denial evidence already exists as `permission.denied`; without a filter the operator must read the whole trail.

---

## 9. Confirmation

- **No production code was changed.** `git diff --stat origin/main...HEAD` for this branch touches only `docs/coordination/**` and `tests/independent/fresh-12/**` (report + evidence + uniquely owned test module). `arion/**`, `docs/adr/**`, `.github/**`, `conftest.py` and shared gate modules are untouched.
- No CLI behaviour was modified; every observation above came from running the product as shipped.
- No merge, release, deployment, branch creation, force-push, or permission change was performed. No other agent's file was edited.
- Local pytest results are labelled local everywhere; no count from this report is offered as CI evidence, and no result is attributed to the canonical candidate because none exists.

---

# 10. Candidate addendum — same-SHA rerun on `5c505a413de867d485a53ad8d66da5bd097cb9c2`

The canonical validation ref now exists (Issue #61 coordinator update, Issue #77 coordinator update). This section replaces the earlier "candidate rerun: NOT RUN" status. §1–§9 above remain the `main@77dad38` baseline and are unchanged.

| Field | Value |
|---|---|
| Candidate branch / pin | `candidate/reliability-2026-12-05` @ `5c505a413de867d485a53ad8d66da5bd097cb9c2` (verified by `git ls-remote`, not by the message text) |
| Isolated export | `git worktree add --detach /tmp/candidate-5c505a4 <sha>` — detached HEAD, no branch switched, no candidate file modified |
| Isolated environment | `python3.11 -m venv /tmp/candvenv` + `pip install -e "/tmp/candidate-5c505a4[dev]"`; pytest 9.2.0 |
| Overlay | only `tests/independent/fresh-12/test_operator_state_visibility.py`, copied from branch `arena/cf5f5ac2-arion` commit `c923d5cf5f65a19d0d0791500221be2770e4b5e3` (blob `67cfad6063b0c6852d561d87557a06a36b47d81b`) |
| Import attestation (Issue #77 instruction) | parent `arion.__file__` = `/tmp/candidate-5c505a4/arion/__init__.py`; **child** `arion.__file__` = `/tmp/candidate-5c505a4/arion/__init__.py` |
| Commands | `pytest … -v -o addopts= -p no:cacheprovider`; `probe_operator_states.py` (real CLI subprocesses) |
| Result | **10 collected — 4 passed, 6 failed, 0 skipped, 0 xfailed, exit 1** |
| CI | **none.** Independently re-verified on the pin: `check-runs` → `total_count 0`; commit status → `pending`, 0 contexts; `.github/workflows` → **404** (directory absent). |
| Evidence | `docs/coordination/agent-evidence/fresh-agent-12/candidate-5c505a4/` (`pytest-…log` with attestation header, probe log, JSON fact sheet) |

## 10.1 Lineage checks I reproduced (and one caution)

| Claim in the coordinator update | My measurement | Verdict |
|---|---|---|
| Branch exists at `5c505a4…` | `git ls-remote` → `refs/heads/candidate/reliability-2026-12-05 = 5c505a4…` | **Confirmed** |
| 61 commits ahead of `main`, 0 behind | GitHub compare API `main...5c505a4` → `ahead_by 61, behind_by 0`; merge-base = `77dad38…` | **Confirmed** |
| 13 commits after `d03f4b02` | compare API `d03f4b0...5c505a4` → `ahead_by 13, behind_by 0` | **Confirmed** |
| No `arion/**` production change in the last increment | `git diff --name-only e0905fd..5c505a4 -- arion/` → empty | **Confirmed** |
| Tree identity of the canonical base | `d03f4b0^{tree}` = `22121b00…` (matches Agent 21's reported tree); candidate tree = `5410763b…` | Confirmed as reported |

**Caution for other validators:** "ahead by N" is tool-dependent and three defensible numbers exist for the same pin — `61` (GitHub compare), `38` (`git rev-list --count --first-parent origin/main..5c505a4`) and `159` (`git rev-list --count origin/main..5c505a4`, which counts every merged side-branch commit). The invariant worth citing is **`behind_by = 0` with merge-base `77dad38…`**, plus an explicit tree object. A bare "N commits ahead" will not reconcile across agents.

## 10.2 Per-node result on the pin, and what changed versus `main`

| Node (`tests/independent/fresh-12/::`) | `main@77dad38` | **candidate@5c505a4** | Finding |
|---|---|---|---|
| `test_completed_goal_is_reported_consistently` | PASS | **PASS** | control |
| `test_awaiting_approval_is_distinguishable` | PASS | **PASS** | control |
| `test_cancelled_goal_cannot_be_revived_by_a_later_approval` | PASS | **PASS** | control (safety) |
| `test_in_doubt_recovery_is_visible_to_the_operator` | PASS | **PASS** | control |
| `test_denied_goal_is_not_reported_active` | FAIL | **FAIL** | F12-01 |
| `test_goal_show_progress_matches_live_progress` | FAIL | **FAIL** | F12-02 |
| `test_cancelled_goal_exposes_no_actionable_approval` | FAIL | **FAIL** | F12-03 |
| `test_terminal_goal_closure_is_distinguishable_from_operator_denial` | FAIL | **FAIL** | F12-04 |
| `test_cli_engine_can_expire_stale_approvals` | FAIL | **FAIL** | F12-05 |
| `test_task_list_distinguishes_failure_modes` | FAIL | **FAIL** | F12-07 |

**No Fresh-12 finding is resolved by the candidate.** The candidate's reliability work is visible but does not reach these surfaces:

- The candidate's live progress evidence now carries required/optional semantics — `latest_required_steps: 1`, `latest_unachieved_steps: [0]` on the denied goal. The engine *knows* the required step is unachieved, yet `goals list` still prints `active`, `goals show` still prints `blockers: 0` **and a creation-time snapshot** (`tasks: 0`, `next_action 'continue'`, `reason 'initial_plan'`) while `goals progress` prints `tasks: 1`, `failed: 1`, `replan`. This sharpens F12-01/F12-02: the missing piece is display, not data.
- `arion/bootstrap.py` on the pin still contains **no** `approval_ttl_seconds` (grep: absent), so F12-05 is unchanged.
- Cancel-while-awaiting on the pin still yields goal `cancelled` + blocker `approval_pending` + task `awaiting_approval` + approval `pending` + the `approvals approve` hint, and `approve` still exits 1 with `cannot revive a terminal goal` (F12-03/F12-04 unchanged).
- In-doubt recovery remains the best-behaved state (typed blocker + `required` row), so §6's comparison still holds on the pin.

## 10.3 Against the priorities posted with the pin

My lane sits under **"High — HTTP verification and operator truth" (16, 22, Fresh-12)**. On the pin I have now produced same-SHA operator-truth evidence, which is what that line needs before any claim of operator-facing reliability. Two consequences worth flagging:

1. **The "2,794 passed" full-suite figure cannot speak to these findings.** My module is not in that suite's scope; it is a differently-owned suite. Even if it were, a green count does not encode "the goal displayed `active` while it was denied". This is the same distinction the coordinator drew between suite cleanliness and reliability — I am supplying the concrete instance for the operator-truth lane.
2. **F12-03 is an approval-lifecycle item that also sits in the Critical approval lane.** Cancelling a goal leaves a pending approval that no command can resolve deliberately. That is worth folding into the Agent 14/19 approval-integrity work at the same SHA rather than waiting for my lane.

## 10.4 Still not verified (unchanged)

- No CI, no check run, no workflow on the pin — verified absent, not assumed.
- Not run by me: the full suite, the authenticated approval **API** surface, `scheduler watch`/`locks` rendering, and the six semantic-conflict paths (Fresh-10's lane).
- My 6 FAILs are requirement assertions against a **HOLD** tree. They are not a release verdict; Agent 28 owns that.

---

# 11. Round 5 (Issue #78) — approval-API surface closed, and the remediation acceptance contract

**Assignment restated (Issue #78 §3):** *"Fresh-12: operator-state and approval-lifecycle tests with Agents 16/19."* Round 5 asks Phase A owners to confirm/specify, Phase B Agent 6 to remediate, Phase C to freeze a **new** SHA and revalidate. My lane is Phase A plus the test assets Phase C will need.

**Frozen state re-verified at the start of this round** (not taken from the issue text): `git ls-remote` → `candidate/reliability-2026-12-05 = 5c505a413de867d485a53ad8d66da5bd097cb9c2`; check-runs on that commit → `0`; commit status → `pending`, 0 contexts; `.github/workflows` at that ref → 404. I did not move the ref.

## 11.1 What is new: the operator surface I had left untested

§7 of this report recorded one limitation: *"I did not test the authenticated approval API (`arion api`, `arion/interfaces/approval_api.py`) — a second operator surface with its own rendering."* Round 5's operator-state lane makes that a gap worth closing, because a UI client consumes that API, not the CLI. New module: `tests/independent/fresh-12/test_operator_state_approval_api.py` (4 nodes), driven over real HTTP against `ApprovalAPIHandler` on an ephemeral loopback port with token auth.

| Node (`::test_…`, module `test_operator_state_approval_api.py`) | Kind | `main` | **pin `5c505a4`** |
|---|---|---|---|
| `test_api_pending_approval_is_discoverable` | control (also 401 control) | PASS | **PASS** |
| `test_api_show_carries_decision_actor_that_cli_list_omits` | control (differential) | PASS | **PASS** |
| `test_api_does_not_present_orphaned_pending_approval` | finding | FAIL | **FAIL** |
| `test_api_rejected_resolution_does_not_mutate_the_record` | finding | FAIL | **FAIL** |

Combined Round 5 suite on the pin — **14 collected, 6 passed, 8 failed, 0 skipped, 0 xfailed, exit 1**:

```
tests/independent/fresh-12/  (-v -o addopts= -p no:cacheprovider)
  6 PASS  = 4 CLI/state controls + 2 API controls
  8 FAIL  = 6 CLI/state findings (F12-01..F12-05, F12-07) + 2 API findings
```

Three consequences that matter for triage:

1. **F12-03 and F12-04 are systemic, not CLI-only.** The API also returns a `pending` approval for a **cancelled** goal, with no terminal-goal marker in the payload, and a UI client would offer approve/deny on it. Exact payload: `{'approval_id': 'approval_01fbeca6445d', 'status': 'pending', 'goal_id': …, 'task_id': …}`.
2. **A rejected resolution mutates state over HTTP too.** `POST /api/v1/approvals/<id>/resolve {"outcome":"approved"}` on that orphan returns **400** ("cannot revive a terminal goal") *and* the row becomes `denied` with `decision_actor=system:terminal_goal`; the response body does not say the row was closed. A client sees an error and then renders a changed row.
3. **F12-04's CLI half is purely a rendering gap — proven, not assumed.** `to_dict()` already carries `decision_actor`, `decided_at` and `expired_at`; the API returns them (control PASS), and `arion approvals list` simply does not print them. So the fix Agent 16/19 needs for the CLI is a display change, not a data-model change.

**Not covered even now (stated so nobody over-reads this):** my tests instantiate `ApprovalAPIHandler` directly. They do **not** exercise the `arion api` CLI bootstrap — `load_api_tokens()` env parsing, `TokenRegistry.from_env()`, port binding, or the webhook admin mixin. Those remain untested by me.

## 11.2 Acceptance criteria for remediation (Phase A deliverable)

Minimal, observable, and executable by the node IDs already committed. "Must not change" is part of the criterion: a fix that satisfies the assertion while weakening a safety invariant is not accepted.

| Finding | Required observable after fix | Node ID(s) that must flip to PASS | Must NOT change |
|---|---|---|---|
| **F12-01** denied goal reported `active` | A required step denied by policy yields either a typed goal blocker (`authorization_denied`-class, visible in `goals show`) or a durable non-success goal state; `blockers: 0` + `active` is not acceptable | `::test_denied_goal_is_not_reported_active` | `permission.denied` audit event must still be emitted; denial must not become an approval request |
| **F12-02** stale `goals show` | `goals show` reports the same evaluation `goals progress` reports, or labels its snapshot with an explicit `as_of`/`last_evaluated_at` and never shows a task count contradicting live evidence | `::test_goal_show_progress_matches_live_progress` | `show` must stay non-mutating (use the existing non-mutating `peek_evaluate()`; no `progress.evaluated` event from a read) |
| **F12-03** cancelled goal keeps actionable approval | After `goals cancel`, the goal's pending approvals are closed as a distinct non-`denied` state (`orphaned`/`cancelled`), the task no longer reads `AWAITING_APPROVAL`, and `status` stops printing the approve hint. API returns the same truth | `::test_cancelled_goal_exposes_no_actionable_approval`, `::test_api_does_not_present_orphaned_pending_approval` | Cancellation must not execute anything; approvals must still be unable to revive a terminal goal |
| **F12-04** rejected decision mutates + is mislabelled | Either the rejection leaves the row `pending`, or the response/`list` states the row was auto-closed and why. `approvals list` surfaces `decision_actor` for non-pending rows | `::test_terminal_goal_closure_is_distinguishable_from_operator_denial`, `::test_api_rejected_resolution_does_not_mutate_the_record` | The refusal itself must remain (terminal goals stay terminal); no approval may become a revival path |
| **F12-05** expiry unreachable | `build_engine()`/CLI exposes a TTL (env or config) and expiry is invoked on a CLI path, so a stale `pending` row eventually becomes `expired`; **or** the docs state expiry is not shipped | `::test_cli_engine_can_expire_stale_approvals` | Expired must stay unresolvable; expiry must never grant, escalate or replay anything |
| **F12-07** `tasks` collapses failure modes | `arion tasks` shows a bounded failure-reason token (`denied`/`expired`/`recovery`/`verify`) for failed rows | `::test_task_list_distinguishes_failure_modes` | Task status vocabulary itself need not change; no new authority semantics |

**Regression guard for the whole fix set:** the 6 controls must stay PASS — completed-state consistency, awaiting-approval distinguishability, no-revival-after-cancel (the safety control), in-doubt visibility, API discoverability + 401 refusal, and `to_dict()` field completeness. Any remediation that turns a control red is rejected regardless of how many findings it closes.

## 11.3 Boundary with Agents 16 and 19 (coordination, no takeover)

- **Agent 16** owns the CLI/operator-state decisions: whether `tasks` gains a reason column, how `goals show` labels a snapshot, whether `events --type` is added. My tests only assert the *observable requirement*; they do not prescribe a variable name or output format.
- **Agent 19** owns the approval-safety contract: whether orphaned approvals get a new status, and what an operator-facing "safe stop" must guarantee. F12-03/F12-04 are handed to that lane explicitly, because they are approval-lifecycle semantics, not rendering.
- **Agent 14** owns the approval lifecycle matrix; F12-05 (TTL reachability) is a lifecycle question I only measured.
- I do not edit their files, their tests, `arion/**`, `conftest.py`, shared gates, or any CI workflow. If any of them changes a shared predicate my tests depend on, the node IDs above are the contract to re-run.

## 11.4 Round 5 phase status for this lane

| Phase | Status |
|---|---|
| **A — confirm & specify** | **DONE for my lane.** 8 findings reproduced on the frozen SHA with exact node IDs; acceptance criteria published above; API surface added. Agent 16/19 confirmation of the criteria is still outstanding (their call, not mine). |
| **B — controlled remediation** | **NOT MINE.** Agent 6 is the sole production writer; nothing here authorizes a fix. |
| **C — freeze & revalidate** | **NOT RUN — blocked, by design.** No new immutable SHA has been designated. Per Issue #78 §4 I am publishing this rather than waiting silently; the moment a new SHA exists, `pytest tests/independent/fresh-12/` against an isolated export of it is a single command, and I will report per-node outcomes on that exact SHA. |

I did not pool any count across SHAs: `main` (`arion/` tree `86d8375…`, identical to `77dad38`) and the pin (`5c505a4`) were run in separate environments with separate logs (`round5-baseline-main/` and `round5-5c505a4/`). Neither is CI.

---

# 12. Round 6 (Issue #79, P1) — truth-table freeze, restart/repeated-call rerun, and two new controls

**Assignment (Issue #79 §P1):** *"Agent 3 + Agent 15 + Agent 21 + Fresh-04 + Fresh-12. Freeze the declaration and outcome truth table, include positive controls for valid optional failure and verified required success, and rerun persisted-row / repeated-call / restart tests. Agent 16 reviews the CLI/operator-visible states and approval TTL/cancellation messages."*

**Frozen state re-verified this round:** `candidate/reliability-2026-12-05` @ `5c505a413de867d485a53ad8d66da5bd097cb9c2` (`git ls-remote`), tree `5410763b…`, ref not moved. No remediation descendant has been designated, so the new-SHA rerun is **NOT RUN** (see §12.6).

## 12.1 Three new positive controls, and the declaration facts behind them

The work order asked for controls for **verified required success** and **valid optional failure**. Building them required establishing how optionality is actually declared on the pin — which turned out to be the most useful thing this round produced for Agents 3/15/6.

| Mechanism (pin `5c505a4`) | Exact location | Encoding |
|---|---|---|
| Step-level declaration | `arion/state/models.py:247` — `optional: bool = False` | typed bool on `PlanStep` |
| Progress/completion authority | `arion/cognition/progress.py:334` — `if not (isinstance(item, dict) and item.get("optional"))` | **truthiness of a persisted `plan_summary` dict key** |
| Memory/guidance promotion | `arion/memory/guidance.py:164` — `if isinstance(entry, dict) and entry.get("optional")` | truthiness of the same dict |
| Episode/outcome record | `arion/memory/lifecycle.py:131,189` — `bool(getattr(s, "optional", False))` | `bool()` of the **step attribute** |
| Model-produced plans | `arion/intelligence/plan_schema.py:76-80` — `"optional"` in `FORBIDDEN_STEP_FIELDS` | model **cannot** mark its own steps optional (good) |
| All-optional plan | observed: task `failed`, error `"planning produced no required work: every step is optional, so success could never be established"` | refused (good) |

**Why this matters for the truth table:** three consumers read optionality in three encodings — a typed bool on the step, raw truthiness on a persisted dict, and `bool()` on the attribute. A value like `"optional": "false"` is a *falsy-looking string that is truthy*: progress would treat the step as optional while `lifecycle` (reading the step attribute) would treat it as required. That is exactly the "malformed/non-boolean declarations must reject or fail closed as required" case in Agent 6's item (a). I am reporting the mechanism, not prescribing the fix — Agent 3/15 own the normative table, and Fresh-04 owns the malformed-value matrix; my contribution is the three-encoding divergence with line-exact citations, plus the operator-visible consequence.

Controls delivered and **passing on the pin** (both are new; the earlier six controls remain in place):

| Control node | What it proves |
|---|---|
| `test_operator_state_persistence.py::test_verified_required_success_survives_restart` | required work that genuinely succeeded reads `completed` in a new engine instance **and** a fresh OS process; both steps `[ok]` |
| `test_operator_state_persistence.py::test_valid_optional_failure_is_visible_and_does_not_block` | required step succeeds + optional step **fails verification** → task `completed` (optional does not block), and the failed optional step **stays visible** with its reason (`[x] step 1 … verification failed`) before and after restart — no silent erasure, no silent promotion |

## 12.2 New finding — F12-08 (MEDIUM-HIGH): policy denial and approval expiry are indistinguishable

Agent 6's item (e) is *"distinguish operator cancellation from policy denial and TTL expiry"*. Measured on the pin, with three separate goals driven to each outcome:

| Cause | `goals list` | `tasks` |
|---|---|---|
| policy denial of a required step | `active` | `failed` |
| approval expiry (TTL wired) | `active` | `failed` |
| operator cancellation | `cancelled` | `awaiting_approval` |

Cancellation is labelled; **denial and expiry are byte-identical at the goal level** (`active` / `failed`). Their remedies are different — grant a scope or configure a resource boundary vs re-authorize a lapsed approval — so an operator reading `goals list` cannot tell which action is needed. Only the free-text task error distinguishes them.
Nodes: `test_operator_state_persistence.py::test_denial_expiry_cancellation_are_distinguishable`.
**Not claimed:** this is the display half of item (e). Whether expiry should also *terminate* the goal is Agent 3/14/19's call, not mine.

## 12.3 Restart and repeated-call rerun (the assigned revalidation)

Three findings are now confirmed to survive process restart and repeated calls, not just a single in-process read:

| Node | Assertion | Pin |
|---|---|---|
| `::test_required_denial_state_is_stable_across_repeated_calls` | a denied-required goal must not report `(active, 0 blockers)` on **three restart-separated `run_goal` calls** | **FAIL** — reports exactly `('active', 0)` each time |
| `::test_goal_show_and_progress_agree_after_restart` | `goals show` and `goals progress` must agree about the same durable rows after restart | **FAIL** — `show` still renders `tasks 0 / next_action 'continue'` while `progress` reports the failed task and `replan` |
| `::test_cancelled_approval_stays_unactionable_after_restart` | a cancelled goal must not present an actionable approval after restart | **FAIL** — task still `awaiting_approval`, approval still `pending`, hint still printed |

So F12-01/F12-02/F12-03 are **persisted-state defects**, not in-memory artefacts. That matters: any fix must be durable (row-level), and Agent 6 item (f) — "keep progress snapshots concordant with persisted rows" — is the same defect I measure here.

I did **not** assert a bound on task growth across repeated calls: Agent 21 reports the goal stabilising after two tasks on the pin, and task-count blast radius is explicitly their lane. I record the observed counts in the evidence log rather than turning them into my assertion.

## 12.4 Round 6 suite status on the frozen pin

`tests/independent/fresh-12/` — **20 collected, 8 passed, 12 failed, 0 skipped, 0 xfailed, exit 1**

| Module | Nodes | Pass | Fail |
|---|---|---|---|
| `test_operator_state_visibility.py` | 10 | 4 | 6 (F12-01…05, F12-07) |
| `test_operator_state_approval_api.py` | 4 | 2 | 2 (F12-03/04 at the API) |
| `test_operator_state_persistence.py` (new) | 6 | **2** (controls) | **4** (F12-01/02/03 + **F12-08**) |

**Scope honesty:** `test_operator_state_persistence.py` is **pin-scoped**, not main-comparable — it uses `PlanStep.optional`, which exists only from the candidate lineage (`models.py:247`; `main@77dad38` has no such field). On `main` the module therefore errors at construction (`TypeError: unexpected keyword argument 'optional'`), which is **not** a finding and is **not** counted anywhere. Evidence: `round6-5c505a4/pin-scoped-module-note.log`.

## 12.5 Interim check on Agent 6's working head (non-canonical)

Because no remediation descendant is designated yet, I ran the suite against the measured PR #62 head — labelled interim, not canonical:

| SHA | Relationship to pin | Result |
|---|---|---|
| `5c505a4…` (frozen) | baseline | 8 passed / 12 failed |
| `81c013c…` (PR #62 head) | pin + 2 commits (`958511d` retry-declaration patch, `81c013c` report/evidence); `arion/` diff = `registry.py` +25, `engine.py` +40/−9 | **8 passed / 12 failed — identical** |

Reading: the scoped retry patch neither closes nor regresses anything in the operator-state lane — expected, since it touches retry declarations, not display. That is a **compatibility** datapoint for Agent 6/Agent 1, not a verdict on P0. It is **not** evidence about replay, redaction or release readiness, and I do not pool it with the pin.

## 12.6 Blocked / next

- **New-SHA revalidation: NOT RUN.** Issue #79 requires Agent 1 to designate a verified remediation descendant before the same-SHA rerun is meaningful. None exists yet. When it does, `python -m pytest tests/independent/fresh-12/` against an isolated export is the whole procedure, and I will report per-node outcomes on that exact SHA with parent/child import attestation.
- **Criteria carry forward unchanged** from §11.2, plus F12-08: *denial and expiry must be distinguishable at the goal level, or the goal view must name the cause.* Agent 16 reviews the CLI/operator wording; Agent 19 owns whether the causes deserve distinct durable states.
- No production file, ADR, workflow, shared fixture, candidate ref or other agent's file was touched. `HEAD:arion` remains byte-identical to `main`'s (`86d8375…`) on my branch. Nothing here is CI.
