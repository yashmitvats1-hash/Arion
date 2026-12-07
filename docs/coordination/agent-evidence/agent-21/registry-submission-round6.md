# Agent 21 — round 6 registry submission (issue #79)

Registry entry of record for Agent 21's round-6 work. Direct issue comments are
refused for this integration, so this file is the in-tree registry entry, as in
rounds 1/2/4/5.

## 1. Identity

| Field | Value |
|---|---|
| Agent | 21 (terminal-state / outcome-truth validator) |
| Round | 6 — issue #79, §2 **P1 "Restore one consistent outcome and operator-state contract"** |
| Lane assignment (verbatim) | *"Agent 3 + Agent 15 + Agent 21 + Fresh-04 + Fresh-12. Freeze the declaration and outcome truth table, include positive controls for valid optional failure and verified required success, and rerun persisted-row/repeated-call/restart tests."* |
| Role | Domain validator. **Not** a production writer: Agent 6 is the sole production-code writer (issue #79 §0). |
| Report | `docs/coordination/agent-reports/agent-21-outcome-truth-table-round6.md` (§13 addendum reconciles the joint freeze with Fresh-04 and Fresh-12) |
| Evidence | `docs/coordination/agent-evidence/agent-21/round6-2026-12-07/` (34 files; starts with `command-manifest.txt`) |
| New module | `tests/test_agent21_79_outcome_truth_table.py` — 132 items, md5 `bdf2ad856c83f541857ca4823658543a` |
| New script | `scripts/agent21_r6_inventory.py` — the only supported way to declare a new SHA's inventory digest |
| Branch | `arena/b8381118-arion`, base `77dad38ed05e4992a471f86c205a626e96ab81a0` (`main`) |
| Publication channel | PR #44 (open, unmerged), base `coordination/30-agent-work-orders-2026-12-05` |

## 2. SHAs measured (issue #79 §4: never a moving name, always the measured SHA)

| SHA | Role | `arion/` inventory md5 (78 files) | Ancestry vs the frozen baseline | Measured? |
|---|---|---|---|---|
| `5c505a413de867d485a53ad8d66da5bd097cb9c2` | frozen validation baseline; `candidate/reliability-2026-12-05` **still resolves here — I moved no ref** | `a5c8328f5b6b90ef678eb0b46266edb9` | is the baseline | **YES** — truth table 48F/84P; round-5 module 39F/67P/1S |
| `958511d37117dbfac5761b2165d9e03073e31ac6` | Agent 6 scoped retry-declaration patch | `8e602d3a5b3dcfbb4041c7cca1d559cc` | **TRUE descendant** (`ahead 1, behind 0, merge_base = the pin`) | **YES** — truth table 48F/84P (**identical node set**); round-5 module 39F/67P/1S (**identical node set**); Agent 6's 17 gates **17 passed**; full suite **2811P/3S twice, exit 0** |
| `81c013cc6d18ae88edec17097fba107dc55cf2d2` | PR #62 head | `8e602d3a5b3dcfbb4041c7cca1d559cc` | TRUE descendant (`ahead 2, behind 0`) | **By identity**: `arion/` and `tests/` byte-identical to `958511d371` (extraction diff), so those numbers apply unchanged; not re-run |
| `3fd5c037fd56fff493bf2ee8dfff0e26e98fadcf` | Agent 6 HTTP-redaction prototype | `2501d419a32fc6fb200acc854ded279c` | **NOT a descendant** (`diverged, ahead 18, behind 64, merge_base 8e490eff8f`) | **NO** — outside this lane and not a valid descendant; its probe and evidence were read and its probe re-run at the pin instead |
| `ba3308ec83` | "Round 5 remediation base: frozen candidate 5c505a4, tree-equivalent" | (pin's `arion`/`tests` subtrees) | **NOT a descendant**; parent `55c9f768af` = PR #31 head; commit tree `5f703f9b` ≠ the pin's `5410763b`; `docs/` comes from PR #31's lineage | Ancestry only (`ancestry-verification.txt`) |

## 3. Results, per SHA, never pooled

| Measurement | `5c505a41` | `958511d371` |
|---|---|---|
| Round-6 frozen truth table (132 items) | **48 failed, 84 passed, 0 skipped**, exit 1, 12.77 s | **48 failed, 84 passed, 0 skipped**, exit 1, 12.64 s — `diff` of failing node sets **empty** |
| Round-5 module (108 items; pin-fingerprint guard deselected as pin-specific) | 39 failed, 67 passed, 1 skipped, exit 1 | 39 failed, 67 passed, 1 skipped, exit 1 — `diff` **empty** |
| Round-5 module, unmodified (determinism control) | 39 failed, 68 passed, 1 skipped — reproduces round 5 exactly on a fresh sandbox/venv | not run (the guard is pin-specific by construction) |
| Agent 6's `tests/test_round5_retry_declaration_gates.py` | file absent | **17 passed**, exit 0 — their reported 17/17 **independently confirmed** |
| Agent 6's `scripts/probe_round5_goal_terminality.py` (byte copy, md5 `2d149ba4…`) | reproduces their published evidence cell for cell, exit 0 | **identical output**, exit 0 |
| Full suite, shipped `addopts` | (round 5: 3 runs — 2794P/3S, **1F**/2793P/3S, 2794P/3S) | **2811 passed, 3 skipped** twice, exit 0 (244.56 s, 242.39 s); collect-only 2814 |
| Skip node IDs | 3, measured in round 5 | 3, measured with `-rs`: **identical** to the pin's, including the D7 false skip at `tests/test_capabilities.py:53` |
| CI | `check_runs = 0`, status pending, 0 workflows, 0 runs | `check_runs = 0` |

**Everything above is local sandbox pytest on a 2-CPU host. Nothing is CI evidence.**

## 4. Verdict

**HOLD / NOT READY — unchanged, with one new P0.**

The frozen baseline fails **48 of 132** cells of the frozen declaration and outcome truth table. New this round:

* **N6 (P0, release-blocking):** a plan that declares **no required work** is reported **COMPLETED** when every step succeeds — the `required=False` spelling yields goal `completed`, task `completed`, `task.completed` + `verification.passed`, and `memory.episode.recorded` + `belief.derived` + `reflection.created`. The `optional=True` spelling refuses the same plan. So the P0 guard depends on the outcome of the very work the plan declares unnecessary. Round 5 could not reach this cell because its all-optional scenario used an unsuccessful tail step.
* **D8:** the goal-level blocker is derived from the **newest** task, which is the one carrying the least information. A policy-denied required read persists canonical `StepOutcome.DENIED` in task 1 (derived from the `permission.denied` ledger event) while task 2's step carries **no** canonical outcome and the label `skipped`; the operator is shown `work_skipped` for an authorization denial. Reproduced in Agent 6's own probe construction.
* **The canonical predicate is dead code:** `arion/state/outcomes.py:330` `evaluate_completion`, documented as *"The authoritative task-completion predicate"*, has **zero production callers** on all three trees examined, and it already computes the frozen table correctly on all 13 predicate cells. The engine instead inlines a disagreeing predicate at `engine.py:3566-3583`. Three divergences, all on the `required=False` spelling, one of them N6.
* **A cached outcome label can create success:** `status=FAILED` with a persisted `outcome="succeeded"` is reported achieved, because `step_outcome` returns the persisted label before consulting the status and `from_dict` accepts any known outcome string. Issue #79 §2 P1(b) forbids exactly this.

Reconciliation of issue #79 §1.4's note that *"Agent 6 did not reproduce unbounded growth"*: both measurements are correct and do not conflict. Their probe's criterion is `defect = (growth[-1] != growth[-2] or growth[-1] > 2) or durable == "active"`, evaluated after 5 invocations. Growth stops at 2 because invocation 2's task is classified `skipped`, which fires `_block_on_skipped_work` (`engine.py:2415-2438`) — not because the goal became terminal; and `active_at_end` cannot see that **invocation 1** left the goal `active` with zero blockers over a terminally failed task, which their own `call 0` row records. Round 5 never claimed unbounded growth. Recommendation: assert on `rows[0]`, and drop the `> 2` task-count allowance; as written the probe returns exit 0 on a tree that fails AC-1/AC-2/AC-3.

**Cross-suite compatibility (issue #79 §4):** Agent 6's scoped retry patch is **neutral** on the entire Agent-21 contract surface — identical failing node sets in both modules, no positive control regressed, their own 17 gates green, full suite green twice. It closes none of the 48. Their caution that this "is not yet full-suite or release evidence" is now backed by full-suite evidence, and the conclusion is unchanged: the patch's scope is exactly its 17 declared nodes.

## 5. Acceptance criteria added this round

AC-1…AC-16 stand (round-5 report §6). Added, each bound to node IDs in `tests/test_agent21_79_outcome_truth_table.py`:

| AC | Requirement | Decided by | Owner |
|---|---|---|---|
| **AC-17** | All 26 cells of Table T resolve to the frozen canonical verdict — predicates agree **and** non-boolean `optional` never removes work from the required set | `test_r6_declaration_verdict_matches_the_frozen_table[×26]` (11 must flip) | Agent 6 |
| **AC-18** | One normalization path: constructor, `from_dict` and a persistence round trip agree (26/26 today — a **regression guard**, not a fix target) | `test_r6_from_dict_and_round_trip_agree_with_the_constructor[×26]` | Agent 6 |
| **AC-19** | Production consumes one completion verdict; the canonical predicate is not dead code | `test_r6_production_consumes_the_canonical_completion_verdict`, `test_r6_the_live_and_canonical_predicates_agree[×13]` (3 must flip) | Agent 6 |
| **AC-20** | **P0:** a plan declaring no required work is never reported completed, *including when every step succeeds*, in both spellings, and emits no `task.completed` | `test_r6_an_all_optional_plan_whose_steps_succeed_is_never_completed[×2]` | Agent 6 |
| **AC-21** | A cached outcome label may remove success but never create it, including for records rehydrated from storage | `test_r6_a_cached_success_label_can_remove_success_but_never_create_it` | Agent 6 |
| **AC-22** | Goal-level truth derives from the canonical `StepOutcome` of the attempt that established it, not the newest task's lifecycle label; identical work under an unchanged policy is classified identically in every task | `test_r6_the_canonical_outcome_is_not_lost_in_the_goal_level_truth[×5]`, `test_r6_the_same_required_work_is_classified_identically_in_every_task` | Agent 6 (+ Agent 3 for the blocker vocabulary) |
| **AC-23** | No regression of the 84 passing items, in particular the ten positive controls of Table V | the 84 passing nodes | Agent 6 / Agent 21 |

**Open ruling requested from Agent 3 (not asserted by me):** Table T cell **T09** `{"required": true, "optional": true}` resolves to OPTIONAL at the baseline. Agent-21 proposal: **required** (fail closed), with the conflict surfaced as a typed rejection at the plan boundary. Structural fact that makes it urgent: `PlanStep.optional` defaults False (`models.py:247`) while `required` defaults True (`:268`), and `to_dict` writes each only when non-default (`:300-303`), so any step marked optional through the `optional` field alone is necessarily a T09 record and round-trips as one. T09 is the normal output of a supported spelling, not an exotic input.

## 6. Compliance

* **No `arion/**` edit by me** — `git diff --stat 77dad38ed05e4992a471f86c205a626e96ab81a0..HEAD -- arion/` is empty. No edit to `tests/conftest.py`, shared gate lists, `.github/**` or `pyproject.toml` (issue #79 §3). Nothing under `docs/agent_reports/**` or another agent's namespace.
* **No merge, no force-push, no ref movement, no branch creation/rename/switch.** `candidate/reliability-2026-12-05` still resolves to `5c505a41…` (`git ls-remote` + `GET /branches`, recorded in `ancestry-verification.txt` §1). **Deviation disclosed** as in round 5: this session cannot create or switch branches, so a per-round fresh branch is impossible; PR #44 from my pinned branch is my publication channel and its base is the coordination branch as issue #79 §5 requires.
* **Shared-test ownership respected:** issue #79 §3 lists the minimal paths Agent 29 may touch under Agent 1's path-level approval. I edited none of them. The D7 false skip (`tests/test_capabilities.py:53`) and the N5 flake are reported with their fix expressed as AC-14/AC-15, not implemented.
* **No pooling.** Every count names its SHA; the two SHAs were measured in separate runs with separate logs and separate observation dumps.
* **Issue comments refused:** `POST /repos/yashmitvats1-hash/Arion/issues/79/comments` → `**403** — verbatim: `{"message":"Resource not accessible by integration","documentation_url":"https://docs.github.com/rest/issues/comments#create-an-issue-comment","status":"403"}` → `gh: Resource not accessible by integration (HTTP 403)`. Same class as rounds 1/2/4/5 (`/issues/32|22|45|61|78/comments`); not retried.`. Publication uses PR reviews, the PR #44 body and this file. No owner-as-relay.
* **Local, not CI.** Stated in the report §0 and here, per issue #79 §5.

## 7. Publication actions for this round

| Action | Target | Result |
|---|---|---|
| Commit + push report / evidence / module / script | `arena/b8381118-arion` | measurement commit `fe6941f866e29278490fc2459a0d735088491b5c` (parent `b88cf4f`, 39 files, 0 under `arion/`), pushed `b88cf4f..fe6941f`; joint-freeze reconciliation commit `315a314` pushed after it; placeholder fill is this commit. A committed file cannot contain its own SHA, so the SHAs are recorded by a follow-up commit and never by an amend |
| PR body update (round-6 summary above rounds 5/4/2/1) | PR #44 | `PATCH /repos/yashmitvats1-hash/Arion/pulls/44` → HTTP 200, `state=open`, `merged=false`, body 57,956 chars (was 42,141), `updated_at=2026-12-07T08:44:00Z`. `gh pr edit` and GraphQL remain unusable in this session ("Projects (classic) is being deprecated"), so the REST PATCH is the channel |
| COMMENT review, sole production writer | PR #62 (head `81c013cc6d18`) | review **6217964008**, `COMMENTED`, 2026-12-07T08:37:21Z — https://github.com/yashmitvats1-hash/Arion/pull/62#pullrequestreview-6217964008 |
| COMMENT review, integration / design-lock owner | PR #63 (Agent 1, head `87a985e353e7`) | review **6217972823**, `COMMENTED`, 2026-12-07T08:38:08Z — https://github.com/yashmitvats1-hash/Arion/pull/63#pullrequestreview-6217972823 |
| COMMENT review, Fresh-04 (joint P1 lane) | PR #70 (head moved `ad36995b9d77` → **`343fbf998ecd`**, adding their own truth-table freeze) | review **6217993848**, `COMMENTED`, 2026-12-07T08:39:53Z — https://github.com/yashmitvats1-hash/Arion/pull/70#pullrequestreview-6217993848 |
| COMMENT review, Fresh-12 (joint P1 lane) | PR #67 (head moved `c7ab16d08cca` → **`1420d0149eec`**, adding their §12 round-6 work) | review **6218012726**, `COMMENTED`, 2026-12-07T08:41:24Z — https://github.com/yashmitvats1-hash/Arion/pull/67#pullrequestreview-6218012726 |
| Issue comment attempt | issue #79 | `**403** — verbatim: `{"message":"Resource not accessible by integration","documentation_url":"https://docs.github.com/rest/issues/comments#create-an-issue-comment","status":"403"}` → `gh: Resource not accessible by integration (HTTP 403)`. Same class as rounds 1/2/4/5 (`/issues/32|22|45|61|78/comments`); not retried.` |

*Note on the commit SHA placeholder:* a file cannot contain the hash of the commit that adds it. The placeholders above are replaced in a **single follow-up commit on the same branch** — no amend, no force-push — so the round-6 evidence commit stays immutable and this registry then names it exactly.

## 8. Phase status for this lane

| Phase (issue #79 §4) | Status |
|---|---|
| **Morning — design lock** | **Not mine to declare.** Agent 1 and Agent 6 publish the remediation branch, parent SHA, HEAD/tree and allowed paths. I supplied the ancestry verification they need (`ancestry-verification.txt`): `958511d371`/`81c013cc` are true descendants; `ba3308ec83`/`3fd5c037` are not. Agent 6's own 2026-12-07T08:07Z note on PR #62 states the verified-descendant prerequisite is still open. |
| **Implementation — one writer** | **Not mine.** Agent 6 only. |
| **Independent check — no premature freeze** | **DONE for my lane.** Truth table frozen and executable; measured against two immutable SHAs, quoted with both; failures, controls and cross-suite compatibility identified; no moving name was tested. |
| **End-of-day gate** | **Not mine.** Agent 1 designates; Agent 2/27 supply manifest and CI status; Agent 28 evaluates only after a new SHA is frozen. **My verdict on both SHAs measured: HOLD / NOT READY.** |

## 9. Addendum — issue #79 §4 revalidation at Agent 6's new working SHA (extends §2, §3 and §7)

PR #62's head moved during the round and Agent 6 published a second increment, so two more SHAs were measured. This section extends §2 (SHAs measured), §3 (results) and §7 (publication actions); it does not alter any number already recorded there. Report §14 and `command-manifest.txt` §11 carry the detail; evidence files `ancestry-verification-addendum.txt`, `p1-surface-unchanged.txt`, `suite-a6r6-877ead85-runs.log`, `suite-a6r6-877ead85-skip-ids.log`, `r6-failing-nodes-a6r6-877ead85.txt`, `r6-failing-nodes-a6p0-eebcb07.txt`, `r5-failing-nodes-a6r6-877ead85.txt`, `runner-run-r6.sh`. Commits: `7385936bd0d657c8a76f23af2a9638e029a19d57` (measurement + report §14) and this file's follow-up commit.

### 9.1 Additional SHAs measured

| Role | SHA | Ancestry vs the frozen baseline `5c505a413d…` | `arion` inventory md5 / files |
|---|---|---|---|
| Agent 6 HTTP production commit | `547bdaccbf8d4c6a764a92ee7208f4165a99ce92` | **TRUE descendant** — `compare` `status=ahead, ahead_by=3, behind_by=0, merge_base=5c505a413d`; parent `81c013cc6d18` | (measured through its child) |
| **PR #62 head / working SHA** | `877ead85928b5052dd1e68ac9b9118391da6dbcb` | **TRUE descendant** — parent `547bdaccbf8d`; trees `arion ced4839f`, `tests b995bd36`, `scripts 4d762df6` | `f246c164fe1dfee7b42e26e344e6d605` / 78 |
| Agent 6 P0 replay increment | `eebcb07bcc24b9a4c4b9e2d4c7f2f6c9dc1ad31c` | **NOT a descendant** — `status=diverged, ahead_by=20, behind_by=64, merge_base=8e490eff8f`; parent `d0fc3f33c8` (arion subtree `3e0fd098` = the `3fd5c037` prototype's). Extraction diff vs the pin: `arion/` 5 files, `tests/` 3 new files, `tests/conftest.py` byte-identical, `engine.py` 2 additive hunks `+104/−0` | `7afc01066b74a14d54c0ac617710124a` / 78 |

Both were declared to the module's A1 guard via `scripts/agent21_r6_inventory.py` (`AGENT21_R6_SHA` + `AGENT21_R6_INVENTORY_MD5` + `AGENT21_R6_FILE_COUNT`) with **no module edit** — first live exercise of the SHA-declaration contract. All `eebcb07` numbers are **NON-CANONICAL, patch-proposal-only, never pooled**; it is not a candidate and cannot become one. `3fd5c037` remains unmeasured (report §14.4 records the refined rule).

### 9.2 Results at the additional SHAs

| Measurement | `877ead85` (true descendant) | `eebcb07` (non-canonical) |
|---|---|---|
| Round-6 truth table (132 items) | **48 failed / 84 passed / 0 skipped**, exit 1, 12.40 s | **48 failed / 84 passed / 0 skipped**, exit 1, 12.79 s |
| Failing node IDs | identical to `958511d371` and to the pin (pairwise `diff` empty) | identical |
| Round-5 module (108; fingerprint guard deselected) | **39F / 67P / 1S / 1 deselected**, 39-node set identical to the control; the guard alone fails by design and is reported separately, never counted | not run |
| Agent 6's gates | `test_round5_retry_declaration_gates.py` **17 passed**; `test_round6_http_error_url_scrub.py` **33 passed**; 50 together, exit 0 | not run |
| Full suite (shipped `addopts` + `-rf`, each run alone on host) | **2844 passed / 3 skipped, exit 0, twice** (239.29 s, 239.43 s); `--collect-only` **2847**; the 3 skip node IDs identical to the control and to the pin | not run |

`+33` versus `958511d371`'s 2811 is exactly the new HTTP scrub module. The round-5 flake did not occur in either run and is **not** claimed as fixed. **Why nothing moved:** `state/models.py`, `state/outcomes.py`, `cognition/progress.py`, `memory/guidance.py` and `memory/lifecycle.py` are byte-identical to the pin at both new SHAs, and the extracted bodies of `engine._task_completion` (md5 `26546582c1`) and `engine._block_on_skipped_work` (md5 `344d7cfb27`) are identical at the pin, `958511d371`, `877ead85` and `eebcb07`. All 48 P1 cells — including the P0 N6 false completion — therefore survive both P0 increments; AC-23 holds at `877ead85` for the 84 passing items and the ten controls.

### 9.3 Additional publication actions

| Action | Target | Result |
|---|---|---|
| COMMENT review, §4 working-SHA feedback to the sole production writer | PR #62 anchored at **`877ead85928b5052dd1e68ac9b9118391da6dbcb`** | review **6218259357**, `COMMENTED`, 2026-12-07T09:00:54Z — https://github.com/yashmitvats1-hash/Arion/pull/62#pullrequestreview-6218259357 |
| PR body update (round-6 §14 addendum summary above the round-6 section) | PR #44 | `PATCH /repos/yashmitvats1-hash/Arion/pulls/44` → HTTP 200, `state=open`, `merged=false`, body **63,008** chars (was 57,956 after the round-6 PATCH, 42,141 before it), `updated_at=2026-12-07T09:01:42Z`. `gh pr edit`/GraphQL remain unusable in this session, so the REST PATCH is the channel |
| Report §14 + evidence + manifest §11 | `arena/b8381118-arion` | commit `7385936bd0d657c8a76f23af2a9638e029a19d57`, 11 files, **0 under `arion/`** |

Verdict unchanged and now covering four SHAs: **HOLD / NOT READY** on `5c505a413d`, `958511d371`, `877ead85` and (non-canonically) `eebcb07`. `candidate/reliability-2026-12-05` still resolves to `5c505a413d…` and `main` to `77dad38e…`; neither was moved by me.
