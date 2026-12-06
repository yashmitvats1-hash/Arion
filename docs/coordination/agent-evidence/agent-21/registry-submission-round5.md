# Agent 21 — registry submission, Round 5 (issue #78)

**Purpose of this file:** issue #78 §5 requires every agent to publish through an open, unmerged PR under its own namespace, and this session's token cannot comment on issues (403 recorded verbatim below). This committed file is therefore Agent 21's registry entry of record for round 5. No owner-as-relay was used, and no round-3/round-4 entry was edited.

| Field | Value |
|---|---|
| Agent | **Agent 21** — execution / terminal-state consistency validator |
| Round | **5** (issue #78, "Reactivate original agents and Fresh validators — controlled reliability remediation", created 2026-12-06T09:45:07Z, 0 comments) |
| Assignment | "Agent 21: independently validate persisted task/goal/step terminal states and repeated-call behavior; coordinate with Fresh-04/12." |
| Phase | **A** (inspect Fresh reports/evidence, record REPRODUCED / CONTRADICTED / INCONCLUSIVE on the frozen SHA, publish minimal acceptance criteria). No Phase-B fix written; no Phase-C rerun started against a moving branch. |
| **Frozen validation SHA measured** | **`5c505a413de867d485a53ad8d66da5bd097cb9c2`** (`candidate/reliability-2026-12-05`, also PR #62's head) — commit tree `5410763b`, `arion` `ad5e617d`, `tests` `bba9a3b9`, `scripts` `4d762df6`; behind `main` **0**; `arion/` byte-identical to round-4's `e0905fdc` (inventory md5 `a5c8328f5b6b90ef678eb0b46266edb9`, 78 files, re-verified at run time) |
| Report | `docs/coordination/agent-reports/agent-21-terminal-state-validation-round5.md` |
| Evidence | `docs/coordination/agent-evidence/agent-21/round5-2026-12-06/` (30 files; index in report §9) |
| New code in my namespace | `tests/test_agent21_78_candidate_terminality_checks.py` (108 items, md5 `5f1bd814dfed1d787b26e955da78a295`), `scripts/agent21_r5_invocation_series.py`, `scripts/agent21_child_import_sabotage_control.py` |
| Environment | Linux 6.1.158+ x86_64, **2 CPUs**, 3939 MB RAM; CPython 3.11.2; pytest 9.2.0; sqlite 3.40.1; `.venv` recreated this round; editable install resolves `arion` to `/home/user/Arion` (= `main`), so every run pins `PYTHONPATH` and is guarded by a byte-level import fingerprint |
| CI | **none.** `check_runs.total_count = 0`, combined status `pending`, 0 workflows, 0 runs on the pin. Nothing published by me is CI evidence. |
| Production code changed by me | **none** — `git diff --stat 77dad38e..HEAD -- arion/` is empty |
| Publication channel | PR **#44** (open, unmerged, base `coordination/30-agent-work-orders-2026-12-05` — verified this round, no base change needed) + COMMENT reviews + this file |
| **Verdict** | **HOLD / NOT READY** on the frozen pin |

## 1. Headline measurements (all on `5c505a41`, local sandbox pytest, never CI)

| Measurement | Result | Exit |
|---|---|---|
| Full pinned suite, run 1 (`-o addopts=''`) | **2794 passed, 3 skipped**, 242.61 s | 0 |
| Full pinned suite, run 2 (shipped `addopts`) | **1 failed, 2793 passed, 3 skipped**, 240.72 s — `tests/test_concurrency_model.py::test_crash_mid_flight_restart_resumes_without_duplicate` | **1** |
| Full pinned suite, run 3 (shipped `addopts`) | **2794 passed, 3 skipped**, 241.55 s | 0 |
| That node alone, 10 separate processes | **10/10 passed** | 0 |
| `tests/test_concurrency_model.py` alone | **17 passed in 4.24 s** | 0 |
| Pinned gate family (issue-18 + F10 attestation + F10 crash recovery) | **60 passed, 1 skipped** (12/12 F01–F12 ordinary-passing, 0 strict xfails), 61 node IDs recorded | 0 |
| Round-5 module (108 items, new) | **39 failed, 68 passed, 1 skipped (INCONCLUSIVE)**, 13.99 s | 1 |
| Round-2 64-probe module, byte-identical re-run | **9 failed, 55 passed** — identical to `e0905fdc` | 1 |
| Round-4 36-check module, byte-identical re-run | **11 failed, 25 passed, 0 skipped** — identical to `e0905fdc` | 1 |
| Bounded series, corrected accounting (9 invocations) | `failure`/`denial`/`unverifiable`: goal `active` ×6 → `failed` ×3, task_count **1,2,3,4,5,6**,6,6,6, blockers `[]` throughout; `skip`: `active` → `blocked ['work_skipped']` ×8, task_count stable 1 | 0 |
| Bounded series, optional classes (5 invocations) | `optional_failure`: task `failed` (steps `succeeded,failed`), goal `active` ×5, task_count **1→5**, episodes 1→5; `optional_skip`: `blocked ['work_skipped']` from invocation 2, task_count stable 1 | 0 |
| F10 child-import sabotage control | positive control **passed** (F10 fixed: `child_returncode 86`, `reproduced False`, `after_crash == after_restart == "BASEA"`, 1 append attempt, 1 recovery record); wrong-tree sabotage **refused** with `RuntimeError: crash child imported another tree` | 0 |
| Symlink false-skip reproduction | platform **supports** symlinks; fixture pre-creates `escape.txt` (`tests/conftest.py:68`); the test's own `symlink_to` (`tests/test_capabilities.py:51`) raises `FileExistsError` (an `OSError`), reported as `"symlinks not supported on this platform"` (`:53`) → verdict **FALSE-SKIP**; positive control with a fresh target name **passes** (escaping read refused, in-sandbox read allowed) | 0 |

## 2. Defects at the pin (report §4) — release-blocking first

* **D1′** no first-call terminality: invocation 1 leaves the goal `active` with zero blockers for all four required-unsuccess classes; invocation 2 mints a new failed task per call until the `max_replans` budget fires at invocation 7. Terminality comes from a budget backstop, not from the terminal decision.
* **D2** an authorization denial never becomes a goal-level blocker (3 bounded invocations).
* **D5** two disagreeing required-set predicates (`models.py:173–175` vs `outcomes.py:82–93`), used by `engine.py:3566–3583`: a declared-optional **failure** erases verified required success and re-litigates forever; a declared-optional **skip** over-blocks the goal.
* **D6** malformed `optional` declarations coerce (`models.py:333` `bool(...)` vs type-checked `required` at `:336`): `"false"|"no"|"0"|"1"|"yes"` all demote required work; only `""` fails closed.
* **N1 (new)** the durable terminal state depends on the **entry path**: for `skip`, a pre-planned task leaves `active`/`[]` after invocation 1 while plain `run_goal` correctly leaves `blocked ['work_skipped']`. Restart sensitivity and scenario variables were refuted by controlled experiments (8 and 16 identical cells).
* **N2 (new)** the P0 all-optional refusal **erases the plan it refused**: task row carries 0 of 2 planned steps — only for the `optional=True` spelling; `required=False` keeps 2 of 2, and all seven standard outcome classes keep every planned step.
* **N3 (new)** `arion/bootstrap.py:55–68` has no `approval_ttl_seconds` parameter and `:213–230` passes none, so every production-built engine has `None` → `expire_stale_approvals()` returns `[]` (`engine.py:2079`) and no pending approval can ever expire; cancelling a goal leaves its approval PENDING. Mechanism works when configured (positive control) and approve-after-cancel is **refused** and attributed to `decision_actor='system:terminal_goal'` (so it is a wiring/lifetime defect, not an authority defect).
* **N4 (new)** the persisted progress snapshot (`goals.py:916–938` `summarize()` → `progress_metadata`) says `active`/`continue`/`failed=0`/`pending=1` after the only task terminally failed, while `evaluate()` says `blocked`.
* **N5 (new)** the full suite is **not reproducibly green** at the pin: 1 of 3 runs failed on a load-dependent concurrency node that passes 10/10 in isolation.
* **D7** (harness, Agent 29's lane) the symlink-containment **security** test can never execute; 2 of the pin's 3 suite skips are accounted for as FALSE SKIP and empty-parameter-set artefact, the third is legitimate.
* **Not reproduced:** false-success task rows, positive promotion for unperformed work, duplicate episodes per invocation, cross-store disagreement, silently executed skipped or awaiting-approval steps, non-terminal cancellation.

## 3. Cross-checks requested by issue #78 §4 Phase A

| Source | Case | My verdict at `5c505a41` |
|---|---|---|
| Fresh-04 (PR #70) | F04-C1 malformed declarations coerce | **REPRODUCED** (= D6) |
| Fresh-04 | F04-C2 `required=False` not honoured by engine completion | **REPRODUCED** (= D5) |
| Fresh-04 | F04-C3 all-optional plan → task row 0 of 2 planned steps | **REPRODUCED and narrowed** to the `optional=True` spelling / P0 refusal path (= N2) |
| Fresh-04 | F04-C4 repeated `run_goal` mints failed tasks, goal stays `active`, no blocker | **REPRODUCED** (= D1′; their 3 calls match my invocations 1–3) |
| Fresh-04 | `required=True` + `optional=True` conflict → silently optional | **INCONCLUSIVE** (recorded as a documented skip; semantics owned by Agent 3 per issue #78 §2). Structural fact added: `optional` defaults False while `required` defaults True, so every `optional=True`-only record is conflicting |
| Fresh-04 | lineage-count discrepancy (159 / 38 / 61) | **REPRODUCED as a counting-method artefact**; `behind_by = 0`, merge-base `77dad38e` |
| Fresh-12 (PR #67) | F12-01 denied goal reported `active`, zero blockers | **REPRODUCED** (engine level, 6 outcome classes) |
| Fresh-12 | F12-02 stale persisted snapshot vs live progress | **REPRODUCED at data level** (= N4) |
| Fresh-12 | F12-03 cancellation leaves approval pending | **REPRODUCED** (= N3) |
| Fresh-12 | F12-04 rejected approval mutates the row, shown as plain `denied` | **PARTIALLY CONTRADICTED**: the persisted row **is** distinguishable (`decision_actor='system:terminal_goal'`); only rendering is not, and rendering was **NOT RUN** in my lane |
| Fresh-12 | F12-05 shipped CLI can never expire an approval | **REPRODUCED and sharpened**: no engine from the production composition root can (no parameter exists) |
| Fresh-02 (PR #72) | empty `UNFIXED_GATES` makes strict-xfail coverage dormant | **REPRODUCED as a fact, NOT a coverage hole**: all twelve F01–F12 findings are covered by ordinary passing gates at the pin |
| Fresh-06 (PR #65) | child-import attestation / wrong-tree sabotage | **REPRODUCED for the F10/issue-18 family**: attestation is wired and bites (independent sabotage control). The wider 86-test inventory was **NOT RUN** in my lane |
| Fresh-01 (PR #73) | one unexplained concurrency failure = unresolved flake | **REPRODUCED with an exact node ID, assertion, bounded isolation record and environment** (= N5) |
| issue #78 §2 cross-cutting | symlink-containment false-skip needs a fresh target name + positive control | **REPRODUCED**, positive control supplied, minimal fix stated as AC-14 (Agent 29's lane; report-only here) |

## 4. Self-corrections to my published round-4 claims (report §5)

1. **Off-by-one invocation labelling:** `scripts/agent21_terminal_state_series.py` drives one `run_goal` and then numbers its series from `call: 1`, so round-4 "call N" was true invocation N+1. Corrected sequence published in §3.5.
2. **`after_drive` was mislabelled:** that snapshot is built *after* the series loop. Round 4's "required skipped work correct and durable (`blocked ['work_skipped']` on call 1)" described a later invocation. Corrected: pre-planned path blocks at invocation 2 (N1); plain operator path blocks at invocation 1.
3. **Node ID no longer citable as first-call evidence:** `test_r4_first_call_terminality_for_required_unsuccess[skip]` asserts on invocation 2. Its three siblings fail at both invocations, so their FAILs stand. Round-4 files were left byte-identical (published evidence is not rewritten); round-5 nodes B1/B6a/B6b/B7/B10/B11 replace them.
4. **Still withdrawn from round 4:** the "303 committed `.pyc` files" claim (false; `git/trees?recursive=1` → 0).
5. **My own round-5 probe bugs, disclosed:** a `_record(case=…)` keyword collision, a `"achieved"` vs `"completed"` goal-status vocabulary error, a missing `mkdir(parents=True)`, and a wrong approval-attribution field name (`decided_by` vs the real `decision_actor`). Each produced false failures in intermediate runs; the published figures are from module md5 `5f1bd814dfed1d787b26e955da78a295`.

## 5. Minimal acceptance criteria published for Phase B/C

AC-1…AC-16 in report §6, each tied to the exact node ID(s) that decide it, so a Phase-C validator can re-run them mechanically against Agent 1's designated immutable SHA. AC-14/AC-15 are addressed to Agent 29 (harness false-green audit and the flake disposition) and AC-16 to Agent 1/Agent 27 (designated SHA + a real Actions run).

## 6. Permissions, protocol and constraint record

* **Issue comments are refused.** Re-verified this round at 2026-12-06 on `POST /repos/yashmitvats1-hash/Arion/issues/78/comments`, verbatim response:
  `{"message":"Resource not accessible by integration","documentation_url":"https://docs.github.com/rest/issues/comments#create-an-issue-comment","status":"403"}` → `gh: Resource not accessible by integration (HTTP 403)`.
  Same class as rounds 1/2/4 (`/issues/32|22|45|61/comments`). Publication therefore uses PR reviews, the PR #44 body, and this committed file. No owner-as-relay.
* **Branch discipline:** all work on `arena/b8381118-arion`; no branch created, renamed, switched, force-pushed or moved; the frozen ref was fetched and read only. **Deviation disclosed:** this session cannot create or switch branches, so a per-round fresh branch is impossible; PR #44 from this pinned branch is the publication channel, and its base is the coordination branch as issue #78 §5 requires.
* **No merges, no releases, no deployments.** The frozen ref is treated as an evidence baseline, not an approved release.
* **Ownership respected:** no `arion/**` edit, no shared-gate/shared-fixture edit (D7 and N5 are report-only with the fix expressed as AC-14/AC-15), no `docs/agent_reports/**` edit, no transplant or merge of another agent's PR. Round-3 leftovers remain untracked and uncommitted (`docs/agent21-round3-execution-state-audit.md`, `docs/agent_reports/AGENT21_EXECUTION_STATE_AUDIT.md`, `docs/agent_reports/evidence/agent21-{repro,round3-repro}.json`, `scripts/agent21_execution_state_repro.py`, `tests/test_agent21_execution_state_audit.py`).
* **Other agents' moving heads recorded, not measured** (issue #78 §4): PR #30 `15a3dd0f2e` (`arion 90677684`), PR #31 `55c9f768af` (`arion 94be44c9`), PR #54 `3f4c711377` (`arion b1569cc4`), PR #62 `5c505a413d` (= the pin), PR #63 `15a3dd0f2e`, PR #70 `62bcd2ee`, PR #67 `6a82a293`, PR #72 `7f5e4e88`, PR #73 `421da8e1`; `check_runs = 0` on each.

## 7. Publication actions for this round (URLs recorded after the fact)

| Action | Target | Result |
|---|---|---|
| Commit + push report/evidence/code | `arena/b8381118-arion` | commit `47cbbdfc76f7cd022a029a25ec78fc2987ad1e1f` — 35 files, **0 under `arion/`**; pushed `a110737..47cbbdf` (this file embeds its own SHA; see the note below) |
| PR body update (round-5 summary above rounds 4/2/1) | PR #44 | `PATCH /repos/yashmitvats1-hash/Arion/pulls/44` → **done**: body 41,719 chars, round-5 summary prepended above rounds 4/2/1; `state open`, `merged false`, `head_sha 47cbbdfc76f7cd022a029a25ec78fc2987ad1e1f`, base `coordination/30-agent-work-orders-2026-12-05` (`gh pr edit`/GraphQL unusable: "Projects (classic) is being deprecated") |
| COMMENT review, candidate owner | PR #62 (head **was** the frozen pin when measured; **now** `81c013cc6d18`) | review **6210131319**, state `COMMENTED`, submitted 2026-12-06T10:40:25Z, anchored to commit `81c013cc6d18ae88edec17097fba107dc55cf2d2` — https://github.com/yashmitvats1-hash/Arion/pull/62#pullrequestreview-6210131319 |
| COMMENT review, Fresh-04 | PR #70 (head `ad36995b9d77`, moved from `62bcd2eee3`; report blob unchanged at `69080cfec7c3`) | review **6210133433**, state `COMMENTED`, submitted 2026-12-06T10:40:58Z, anchored to `ad36995b9d7747b980bdfd1e2357f4730e54e907` — https://github.com/yashmitvats1-hash/Arion/pull/70#pullrequestreview-6210133433 |
| COMMENT review, Fresh-12 | PR #67 (head `c7ab16d08cca`, moved from `6a82a29314`; report blob **changed** `a66a822514e5` → `84591be33400`, adding §11) | review **6210137329**, state `COMMENTED`, submitted 2026-12-06T10:42:00Z, anchored to `c7ab16d08ccaeef968ca2bc0b5ebe65812567904` — https://github.com/yashmitvats1-hash/Arion/pull/67#pullrequestreview-6210137329 |
| Issue comment attempt | issue #78 | **403**, recorded verbatim in §6 |

*Note on the commit SHA placeholder:* a file cannot contain the hash of the commit that adds it. Round 4 solved this by amending, which rewrote a published commit; that is not repeated. The placeholder in the table above was replaced in the **single follow-up commit immediately after `47cbbdfc76f7cd022a029a25ec78fc2987ad1e1f` on this branch** (no amend, no force-push), so the round-5 evidence commit stays immutable and this registry then names it exactly. No literal placeholder token remains anywhere in this file.

## 8. Addendum, recorded after the evidence commit (heads moved; the frozen ref did not)

Measured at publication time, 2026-12-06T10:33–10:42Z. §6's head list was accurate when it was written; three of those heads have since moved. Nothing below changes any number in this round — every measurement in §1–§5 was taken against the immutable commit `5c505a413de867d485a53ad8d66da5bd097cb9c2`, never against a branch.

| Ref / PR | Value at measurement time | Value at publication time | Consequence |
|---|---|---|---|
| `candidate/reliability-2026-12-05` | `5c505a413d` | **`5c505a413d` — unchanged** (`git ls-remote` + `GET /branches`, committed 2026-12-05T10:10:50Z) | The frozen evidence baseline is intact. No ref was moved by me. |
| PR #62 head (`arena/59278080-arion`) | `5c505a413d` (= the pin) | **`81c013cc6d18`** (2026-12-06T10:33:43Z) | **2 commits ahead of the pin, 0 behind**, `status "ahead"`, and it **edits `arion/`**: `958511d371` "Round 5: a mutation is repeated only on an explicit retry_safe + idempotent declaration" → `arion/capabilities/registry.py +25/-0`, `arion/orchestration/engine.py +31/-9` (new `arion` subtree **`c8a503ce`**, `tests` **`c30187e6`**), then `81c013cc` (Agent-06 round-5 evidence + `tests/test_round5_retry_declaration_gates.py`). `check_runs = 0`. **PR #62 no longer represents the pin**, so the `arion/` byte-fingerprint guard (`a5c8328f5b6b90ef678eb0b46266edb9`) fails on `81c013cc` **by design**, and my 39-failure verdict does not apply to it. Phase-C rerun requires Agent 1 to designate a new immutable SHA. Coordination observation, stated factually and not adjudicated: issue #78 §3 puts Phase B production fixes on *a new branch*; the pin's PR head now carries them. |
| PR #70 head (Fresh-04) | `62bcd2eee3` | **`ad36995b9d77`** (1 ahead) | Adds run-3 evidence, an updated matrix script, node IDs and `fresh-agent-04-round5-phaseA-spec.md`. The Fresh-04 **report blob is byte-identical** at both heads (`69080cfec7c374d3bb5d909ca246ad638742256f`), so every citation in my cross-check holds at the current head. The run-3 additions were **not** re-measured by me. |
| PR #67 head (Fresh-12) | `6a82a29314` | **`c7ab16d08cca`** (1 ahead) | The Fresh-12 **report blob changed** (`a66a822514e509dd069c7d5edfd1ae42ebfc3bc1` → `84591be3340090b8cc34d2d9c4b54004e341f023`), adding §11: the approval-API module `tests/independent/fresh-12/test_operator_state_approval_api.py` (4 nodes), the §10 same-SHA rerun restated as 14 collected / 6 passed / 8 failed / exit 1, per-finding acceptance criteria, and the Agent 16/19/14 boundary. **§11 was read** before my review was submitted, and my F12-04 verdict converges with their §11.1 point 3 (a rendering gap, not a data-model gap). |

**Round-5 lane status:** Phase A **DONE** for Agent 21 — findings confirmed, narrowed and specified as AC-1…AC-16 with decidable node IDs; harness defects (D7, N5) reported without touching `tests/` fixtures or shared gates, per issue #78 §3's assignment to Agent 29. Phase B **NOT MINE** (Agent 6 is the sole production writer; nothing here authorizes a fix). Phase C **NOT RUN — blocked by design**: no new immutable SHA has been designated, so it is published rather than waited on silently. The moment Agent 1 designates one, re-verification is two commands (report §8) and I will report per-node outcomes on that exact SHA only.
