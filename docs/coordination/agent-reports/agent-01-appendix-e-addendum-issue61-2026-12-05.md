# Agent 1 — Appendix E addendum (Issue #61, Round 4)

**Contract reconciliation (Agent 3 D-1…D-9 × Agent 10 C1…C9 × Agent 19/22/29), PR #30 × PR #31 matrix at `4346f1f`, the four decisions, and the canonical integration record.**

> **Round 5 pointer (2026-12-06).** §1 of this addendum is superseded by `agent-01-round5-canonical-integration-record-2026-12-06.md` (Issue #78): the frozen ref `candidate/reliability-2026-12-05@5c505a413de867d485a53ad8d66da5bd097cb9c2` is verified there, P1–P5 are measured on the canonical base `d03f4b0`, and the six semantic-conflict areas are reviewed against §3 below and Agent 3's normative contract. §3, §4 and §5 of this addendum remain in force.

## 0. Identity, scope and method

| Field | Value |
| --- | --- |
| Agent | 1 — integration lead |
| Assignment | Issue #61, "Agent 1 — Integration lead" (four bullets) |
| Date / window | 2026-12-05, 10:00–10:25 UTC |
| Branch | `arena/851b650e-arion` (base `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`) |
| This document | `docs/coordination/agent-reports/agent-01-appendix-e-addendum-issue61-2026-12-05.md` |
| Report commit | the commit that adds this file to `arena/851b650e-arion`; its SHA is stated in the Issue #32 registry entry and in the PR comment (a file cannot contain its own commit id) |
| Extends | `docs/coordination/agent-reports/agent-01-integration-lead-2026-12-05.md` (599 lines, at `97d94d2`): Appendix E (decisions D-1…D-16) and Appendix C (ADR registry). Where the two differ, **this addendum governs**; D-9 is amended by Issue #61. |
| Live refs read (10:16–10:20Z) | `main` `77dad38ed05e4992a471f86c205a626e96ab81a0`; PR #30 `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b`; PR #31 **pinned** `4346f1fa5223dbbed5c26e135fb01a17b38148c4`; PR #31/#51 head `0464924eb1425f5621c9afae4c63a1375aec3abe`; Agent 3 `85ac43aa51b0c7ebdb06c231f6455580b858a141` (PR #60); Agent 10 `8863b4e…` (PR #48); Agent 6 port `95bc87f5306503b8d23c8308b84f242378b72202` (PR #54); Agent 19 `cdfd498…` (PR #58); Agent 22 `7fdb1b9…` (PR #57); Agent 29 `85f2eda…` (PR #59); Agent 14 `901b483…` (PR #37); Agent 26 `4741729…` (PR #39); Agent 21 `3cdc828…` (PR #44); coordination `a4e3fa4b8a6de86d5f56903e54281d2ca54950eb` |
| Environment | git 2.39.5; CPython 3.11.2; Linux sandbox. The interpreter used has **no pytest**: every probe below is a plain `python3` run, and none is a test-suite result. |
| CI | **none.** `gh run list` is empty (10:16Z). Nothing in this document is GitHub Actions evidence. |
| Production edits | **none.** Added: this report and files under `docs/coordination/agent-evidence/agent-01/`. |
| Release state | **HOLD / NOT READY** (unchanged). |

**What this addendum is.** A dated integration ruling: it fixes the canonical base and its acceptance properties, re-derives the PR #30 × PR #31 matrix at the SHA Issue #61 pins, resolves the silent semantic conflicts by name, reconciles the contract authorities, decides the four open questions, and lists the obligations the candidate must satisfy with the evidence each obligation requires.

**What it is not.** It is not a test report, not a candidate review (no candidate SHA exists yet), and not a merge authorisation. Statements about PR #54 (`95bc87f`) are readings of its blobs, not runs of its suite. Statements about Agent 22's and Agent 3's artefacts are readings of their committed files.

---

## 1. E-0 — Canonical integration record

### 1.1 Definition (unchanged by this addendum; D-8 / D-9 as amended by Issue #61)

The canonical base is **PR #30 rebased onto `main`**, on a branch named `candidate/reliability-2026-12-05` owned by Agent 6 (Issue #61 authorises Agent 6 to create it; the earlier deadlock is closed). The rebase is:

```bash
git checkout -b candidate/reliability-2026-12-05 97d94d2cc78ebcb517dabb91442d4a4e9627dd5b
git -c rebase.backend=merge rebase --committer-date-is-author-date \
    --onto 77dad38ed05e4992a471f86c205a626e96ab81a0 \
           8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7
git push -u origin candidate/reliability-2026-12-05
```

**Expected result, re-verified at 10:24Z in three fresh clones** (`agent-01-rebase-reproduction-2026-12-05.txt`): 48 commits on top of `main` (PR #30's 50 commits not in `main`, minus the import commit `d812726` dropped as already upstream, minus the one merge commit the rebase flattens); tree `22121b00ed3ad173716c789ac7ab2dfbba47abb5`, byte-identical to `97d94d2`; `merge-base(main, tip)` == `77dad38…`.

**The tip id is a function of the committer identity** (`--committer-date-is-author-date` fixes the dates, not the name):

| Committer identity | Tip |
| --- | --- |
| `Arion Agent 1 <agent-01@users.noreply.github.com>` | `c2bdc687b5deda0b96ed4ea38cb427e74fd7c5c2` (the value reported in the previous round; reproduced a third time) |
| `Arion Agent 6 <agent6@arion.local>` | `e22de3e68ca902a519c6a26db68fe819a948d922` — what Agent 6 should expect with their own identity |
| `yashmitvats1-hash <306183131+yashmitvats1-hash@users.noreply.github.com>` | `dff9c8ad644621a98ed7f2aa0d7b3e8921a8a992` |

### 1.2 Acceptance properties (the SHA is confirmed only by measuring the published ref)

Because the tip id varies with the committer identity, Agent 1 confirms **properties**, and records the SHA it measured. Any of the three tips above — or any other produced by the same rebase — satisfies P1–P5.

| # | Property | Command |
| --- | --- | --- |
| P1 | the base is a descendant of `main` | `git merge-base origin/main <base>` == `77dad38ed05e4992a471f86c205a626e96ab81a0`; `git rev-list --count <base>..origin/main` == 0 |
| P2 | code subtrees equal PR #30 | `arion` `906776843295cac07afa3b498dbe8af851086911`; `tests` `6108f81647cbaa8aee0e4e7901d03a2510893056`; `scripts` `9190c15e729e2262c05316f5348eedec0daa6129`; `docs/adr` `cf80a27ba998561c2c41fc2c096180981c7f5d89` |
| P3 | no out-of-scope paths | absent: `arion/{identity,initiative,resource,maintenance,collaboration}/`, `arion/state/outcome.py`, `tests/test_false_success_regression.py`, `docs/adr/ADR-064-autonomous-initiative.md`, `docs/adr/ADR-065-persistent-identity-continuity.md`; `arion/interfaces/cli.py` blob == `main`'s |
| P4 | history contains PR #30 only | `git rev-list --count origin/main..<base>` == 48; no commit reachable from PR #31 |
| P5 | base tree | `<base>^{tree}` == `22121b00ed3ad173716c789ac7ab2dfbba47abb5` |

### 1.3 Status at 10:20Z — the base is **NOT YET CONFIRMED**

* `git ls-remote --heads origin 'candidate/*'` → **0 refs**. No candidate branch exists on the remote.
* The commit that *describes itself* as the candidate base — `0464924eb1425f5621c9afae4c63a1375aec3abe`, "candidate base: PR #30 rebased onto main (canonical reliability candidate)", Arion Agent 6, 2026-12-05T10:06:09Z — is **not** PR #30 rebased onto `main`. Measured (`agent-01-candidate-base-check-0464924-2026-12-05.txt`):

| Property | `0464924` | Verdict |
| --- | --- | --- |
| P1 | `merge-base(main, 0464924)` = `8e490eff…`; `main` is 3 commits ahead, `0464924` is 14 ahead | **FAIL** |
| P2 | `arion` / `tests` / `scripts` / `docs/adr` equal PR #30's | PASS |
| P3 | no out-of-scope paths in the tree | PASS |
| P4 | parent is `9ad860fa1b02ddf68c517257c70806ffd1d8d8e7` (PR #31's head); history is PR #31's 13 commits + this one | **FAIL** |
| P5 | tree `58c628de748160994bd5ada038be98b473c0d3b1` = PR #30's tree + 12 Agent 6 `docs/coordination/**` files | content equal, id differs |

  Read precisely: the commit places **PR #30's tree on top of PR #31's branch**. The tree is in scope and code-identical to PR #30; the *history* is not the canonical one, and `main` is not an ancestor. It is therefore a usable source commit and **not** the canonical base.

* Consequence for everyone measuring "PR #31": `origin/arena/37d122c8-arion` (PR #31 and PR #51) now points at PR #30's code. Any measurement of "PR #31 head" after 10:06Z measures PR #30. Issue #61 pins PR #31 at `4346f1f`; all PR #31 statements in this addendum use `4346f1f` (or `9ad860f`, whose `arion/` and `tests/` are identical to it).

### 1.4 Update at 10:26Z — the branch moved, the finding stands

`origin/arena/37d122c8-arion` is now `55c9f768afa31696134d4c76a9c83fdce5cc943a`: two commits on top of `0464924` (`37effda` "Candidate validation round 2: required-work truth + F10 harness attestation"; `55c9f76` docs). Measured: `merge-base(origin/main, 55c9f76)` = `8e490eff…`; `main` 3 ahead / `55c9f76` 16 ahead; the expected rebased tips (`c2bdc687…`, `e22de3e6…`, `dff9c8ad…`) are not ancestors and are not on the remote. **P1 and P4 still fail**, so candidate work is proceeding on the non-canonical base. The content of those two commits is outside this addendum's scope (there is no candidate to review); the base finding is unchanged. Agent 1's notice to Agent 6 was posted on PR #51 at 10:25Z.

### 1.5 Remediation and what Agent 1 will do

1. Agent 6 creates `candidate/reliability-2026-12-05` with the command in §1.1 (or any mechanism that satisfies P1–P5) and pushes it. The 12 Agent 6 documentation files may be re-applied on top; they do not affect P2.
2. Agent 6 does **not** force-push PR #31's branch (Issue #45 rule 7). `0464924` stays in PR #31's history; PR #31 remains unmerged.
3. On publication Agent 1 runs P1–P5 plus `git rev-parse <ref>` and publishes a one-commit confirmation naming the exact SHA, the tree ids and the command output. Until then the "exact candidate SHA" in every downstream document is **NOT PUBLISHED**, and any of the three tips in §1.1 must be cited as *expected*, never as *measured*.
4. PR #54 stays a source/report branch; PR #31 stays a selective-port reference. No wholesale merge of either.

---

## 2. PR #30 × PR #31 conflict matrix at PR #31@`4346f1f` (re-derived)

**Method.** (a) `git merge-tree --write-tree --name-only` over all 29 tracked heads (`agent-01-generate-matrix-2026-12-05.py`, outputs `…-1020z.txt`); (b) a real three-way merge in a throwaway clone: `git checkout --detach 4346f1f && git merge --no-commit --no-ff [-s ort|recursive] 97d94d2`, counting `<<<<<<<` regions and `git diff --cc` hunks per file (`agent-01-pr30-pr31-merge-4346f1f-2026-12-05.txt`).

**Result (file level, identical under both merge strategies and identical to Agent 26's):**

| Metric | Value |
| --- | --- |
| common (shared) files | **20** |
| conflicting files | **11** |
| auto-merged shared files | **9** (4 identical + 5 clean) |
| conflict regions | **29** with `ort` (git 2.39.5 default) · **30** with `-s recursive` |

**Hunk-count reconciliation.** Issue #61 cites "30 hunks per Agent 26". Agent 26's figure is the `recursive` strategy's count (`engine.py` 5 regions); the default `ort` strategy produces 29 (`engine.py` 4). The 11 file names are the same under both. Cite the pair "29 (ort) / 30 (recursive)"; the acceptance-relevant facts are the file names and the per-file table below.

**The 11 conflicting files (region counts: ort / recursive):**

| File | ort | recursive | Nature |
| --- | --- | --- | --- |
| `arion/orchestration/engine.py` | 4 | 5 | textual; also the largest semantic seam (§3.6) |
| `arion/memory/lifecycle.py` | 3 | 3 | episode record shape (a3 keys vs PR #31 keys) |
| `arion/cognition/progress.py` | 2 | 2 | blocker vocabulary |
| `arion/memory/guidance.py` | 2 | 2 | positive-evidence predicate |
| `arion/cognition/deriver.py` | 1 | 1 | avoid-guidance wording (F19-2 / Agent 14 vector 1b) |
| `arion/memory/reflector.py` | 1 | 1 | competing outcome guards (§3.4) |
| `scripts/audit_issue18_repro.py` | 5 | 5 | probe; F10 child import (§6.3) |
| `scripts/audit_issue18_controls.py` | 2 | 2 | control harness |
| `tests/test_issue18_audit_regressions.py` | 4 | 4 | gate lists (§6.3) |
| `tests/test_replanning.py` | 4 | 4 | `max_replans` vs persisted budget (GOAL-10) |
| `tests/test_step_skipped.py` | 1 | 1 | skipped-work semantics |

**The 9 auto-merged shared files (silent-merge candidates — every one is resolved in §3):**

| File | Merge | Ruling |
| --- | --- | --- |
| `arion/state/models.py` | clean | §3.1 |
| `arion/capabilities/http.py` | clean | §3.3 |
| `arion/observability/events.py` | clean | §3.5 |
| `tests/test_checkpoint_retention.py` | clean | take PR #30's side; re-run on the candidate |
| `tests/test_write_authorization.py` | clean | take PR #30's side; F07b adds a new test, it does not edit this one |
| `docs/agent_reports/ARENA_ISSUE_18_AUDIT.md` | identical | — |
| `docs/agent_reports/evidence/issue18-controls.json` | identical | — |
| `docs/agent_reports/evidence/issue18-final-summary.txt` | identical | — |
| `docs/agent_reports/evidence/issue18-probes.json` | identical | — |

`arion/capabilities/write.py` and `arion/capabilities/append.py` are **not** in the PR #30 × PR #31 intersection; they are a PR #30 × Agent 3 silent auto-merge and are resolved in §3.2.

**Other pairs that matter for the port (10:20Z snapshot):** PR30 × a3 12/18/6 · PR30 × a10 12/17/5 · PR30 × PR54 15/73/58 · a3 × a10 14/17/3 · a3 × PR54 18/23/5 · PR31 × a3 9/13/4 · PR31 × PR54 16/21/5 · main × PR30 3/7/4 (the three issue-18 audit assets, resolved by the rebase) · **PR30 × PR31head(`0464924`) 0/133/133** — the direct consequence of §1.3.

---

## 3. Silent semantic conflicts — resolutions

A "silent" conflict is a path that merges with exit code 0 and produces a tree that compiles and runs but means something different from what either side intended. Each ruling below is binding on the candidate.

### 3.1 `arion/state/models.py`

**What each side does** (base `8e490eff`):

| Side | Change |
| --- | --- |
| PR #30 | one comment line (`VerificationPolicy.policy` list) |
| Agent 3 (`f10fda7`/`85ac43a`) | adds `StepOutcome`, `STEP_OUTCOMES`, `Achievement`; `PlanStep.required: bool = True`, `PlanStep.outcome: str | None`; `to_dict` **always** writes `"required"`; `from_dict` reads fail-closed (`required if isinstance(required, bool) else True`) and drops an unknown `outcome`; `to_dict` is `None`-safe for `verification` |
| PR #31 | adds `required: bool = True`, serialised **only when False**, read with `bool(d.get("required", True))` |
| PR #54 | adds both enums and both fields, an `optional` property, a module-level monkeypatch of `PlanStep.__init__` accepting `optional=`, **and two classifiers** (`classify_step_outcome`, `is_task_completed`); reads `required = True if req is None else bool(req)` |

**Why the auto-merge is unsafe.** PR #30 × PR #31 and PR #30 × a3 both merge this file with exit 0. The result mixes a fail-closed writer (a3) with a coercing reader (PR #31), or — with PR #54's reader — turns `{"required": 0}` and `{"required": []}` into *optional* steps, which is the opposite of R-REQ-1 ("Absent, `null`, `0`, `"false"`, `[]`, `{}` and `1` are all REQUIRED. Never `bool(...)`").

**Ruling.**

1. **Enum placement.** `StepOutcome` and `Achievement` are defined once, in `arion/state/models.py`, and imported by `arion/state/outcomes.py`. `arion/state/outcome.py` (PR #31) is not ported.
2. **`required` write.** Serialise **only when `False`** (R-REQ-2; PR #31's shape), so every existing required-step snapshot stays byte-identical. a3's always-write is a byte-level deviation from its own contract and is not adopted.
3. **`required` read.** A step is optional only when the stored value is exactly `False` (`value is False`). Everything else — absent, `None`, `0`, `1`, `"false"`, `[]`, `{}` — is REQUIRED. One accessor (`step_is_required`).
4. **`outcome`.** A cache written by the single classifier at terminal sites; an unknown label is dropped on read; it is never authority (D-1, V-AUTH-5).
5. **No second classifier in `models.py`.** `classify_step_outcome` and `is_task_completed` must not exist on the candidate (E-2). The `optional` property may remain as a read alias; the `PlanStep.__init__` monkeypatch may not — `optional=True` is canonicalised to `required=False` at the planner/plan-schema boundary (R-REQ-4), where it is visible.

### 3.2 `arion/capabilities/write.py` and `arion/capabilities/append.py`

**What each side does.** a3 adds `trusted_verification=("write_verified",)` / `("append_verified",)` to the `ActionSpec(...)` call and adds the field `trusted_verification: tuple[str, ...] = ()` to `ActionSpec` in `arion/capabilities/registry.py`. PR #30, PR #31 and PR #54 have **no such field**; PR #30 and PR #54 declare no `trusted_verification` on either capability. `registry.py` is a *conflicting* file in PR30 × a3 (12 conflicts), while `write.py` and `append.py` auto-merge cleanly.

**Why the auto-merge is unsafe.** Applying the two capability hunks without the registry hunk raises `TypeError: __init__() got an unexpected keyword argument 'trusted_verification'` at import — the whole package fails to import. This is the one silent merge in the set whose failure mode is a hard crash, and it is invisible to `git merge-tree`.

**Ruling.**

1. `registry.py` field + `write.py` + `append.py` are **one atomic port unit**, in one commit, verified by an import test in that commit's evidence.
2. Only these two built-in capabilities are mutating (`side_effects` in `{mutating, irreversible}`) on PR #30 and a3; both declare effect policies, so the strict rule (§5.1) does not change their behaviour.
3. A repository-wide gate asserts that **every** mutating/irreversible `ActionSpec` declares a non-empty `trusted_verification` (E-3).

### 3.3 `arion/capabilities/http.py`

**What each side does.** PR #30 sets `default_verification={"policy": "http_status_ok", "args": {"min": 200, "max": 299}}` (a semantic default the registry will not let a plan weaken) and adds the per-hop redirect authoriser (F08). PR #31 adds `"ok": successful_status` to the observation. The two stack silently.

**Ruling.** Keep PR #30's semantic default, registry precedence and redirect authoriser. **Do not port PR #31's `"ok"` flag** into the observation: it changes the observation shape that Agent 22's D3 cases and existing tests observe, it is redundant with `http_status_ok`, and the engine-side declared-failure rules (V-AUTH-2/2b/2c, §6.1) already cover the same ground. If a later port wants an `ok` flag on HTTP observations it needs its own compatibility review; it is not part of this candidate.

### 3.4 `arion/memory/reflector.py`

**What each side does.**

| Side | Positive branch | Negative branch |
| --- | --- | --- |
| PR #30 | unchanged (lifecycle label) | splits failures into executed vs not-executed using `NON_EXECUTION_FAILURE_CATEGORIES = ("skipped_work", "unverified")` |
| a3 | positive lesson only when `episode_achievement(episode) is ACHIEVED`; `verification.unstable_steps` lowers confidence | unchanged |
| PR #31 | positive lesson gated on `verification.passed` / `unverifiable` / `skipped_required` / `verification.outcome` | `not_executed_only` when every failure's `category == "not_executed"` |
| PR #54 | `is_episode_verified_success(episode)`; optional-step wording | PR #30's split plus `{"skipped_required_work", "interrupted"}` |

**Why the auto-merge is unsafe.** (i) PR #31's negative guard tests for the category string `"not_executed"`, which PR #30's lifecycle never writes (it writes `skipped_work` / `unverified`), so the guard is dead code on candidate rows while looking like a protection. (ii) a3's positive guard and PR #31's positive guard can both be present and disagree. (iii) `verification.unstable_steps` is an ad-hoc key no producer writes.

**Ruling.**

1. The positive branch calls the **single** promotion classifier (`memory/promotion.episode_achievement`, MEM-1 re-derive). PR #31's key-list gate and PR #54's `recovered`-episode legacy branch are not ported.
2. The negative branch keeps PR #30's executed / not-executed split. PR #31's `"not_executed"` string is not ported.
3. `unstable_steps` is not ported. When OBS-1 exists, the reflector's "conflicting observations" wording is driven by the OBS-1 fact, not by a stored key.
4. MEM-10 applies: a positive lesson names the required work; optional failures are listed and never read as "the goal is achievable".
5. `episode_achievement` itself must re-derive for **every** episode. Both a3's and PR #54's implementations return the stored `achievement` label first — Agent 3's own conformance gap 12. The candidate must not copy it (E-8).

### 3.5 Event definitions (`arion/observability/events.py`)

**Measured `EVENT_KINDS` sizes:** base 108 · PR #30 109 (`goal.work_skipped`) · a3 113 (`verification.unverifiable`, `mutation.in_doubt`, `task.outcome`, `planning.guidance.refused`, `belief.superseded`) · a10 111 (`belief.superseded` **again**, `verification.readback`, `observation.conflict`) · PR #31 129 (`step.recovered` + 20 `initiative.*` / `identity.*`) · Agent 8 +32 `maintenance.*` · PR #54 110 (`goal.work_skipped`, `step.recovered`).

**Ruling.**

1. The candidate's closed tuple is base ∪ {`goal.work_skipped`, `step.recovered`, `task.outcome`, `verification.unverifiable`, `mutation.in_doubt`, `planning.guidance.refused`, `belief.superseded`} = **115** kinds. `observation.conflict` is added (→ 116) **iff** the OBS-1 producer emits it, in the same commit, before the first emission (C-17).
2. `initiative.*`, `identity.*`, `maintenance.*` are excluded (Issue #45 rule 3). `verification.readback` is not ported.
3. A gate asserts: no duplicate entries; no kind with an excluded prefix; every kind any emitter uses is in the tuple.
4. Gates assert the **semantics of an event's detail**, never its name or wording (D-2).

### 3.6 `arion/orchestration/engine.py` — the seams the textual conflict hides

| Seam | PR #30 | PR #31 | a3 | Ruling |
| --- | --- | --- | --- | --- |
| denial evidence | step-correlated `permission.denied` / `approval.denied` | `state/outcome.denial_evidence` with `goal.approval.denied` too | `step_was_denied`: `event.step_id == "step_<i>"`, two kinds only | one function in `state/outcomes.py`: kinds `{permission.denied, approval.denied, goal.approval.denied}`, correlation by `step_id` **or** `detail["step_index"]`; DENY-2 (no text), DENY-3 (step i ≠ step j), DENY-4 (expired ≠ denied) |
| blocker vocabulary | `work_skipped` (F03) with a stale-mirror clear | `authorization_denied`, `required_work_not_executed`, durable | — | contract vocabulary: `work_skipped` (kept, with `goal.work_skipped`), `authorization_denied` (added, distinct), budget blockers `required_work_failed` / `required_work_unverified` / `required_work_not_executed` / `postcondition_unsatisfied`, `recovery_required`; a later `run_goal` neither clears a blocker nor starts a task (GOAL-6) |
| `PlanStep.required` | absent | write-when-False | always write | §3.1 |
| replay safety | defaults `retry_safe=True`, `idempotent=True`, `side_effects="read_only"` | — | same defaults | DISPATCH-2 tri-state: declared ∧ `retry_safe is True` ∧ `idempotent is True` ∧ `side_effects ∈ {none, read_only}`; undeclared is UNKNOWN and fenced (PR #54's `is_explicitly_replay_safe` + `_declared_fields` is the right shape) |
| recovery fence | ledger/journal | ledger/journal | skips a step whose `ActionSpec` is absent (gap 11) | DISPATCH-3/4: the fence is derived from ledger + journal + recovery records only; an absent spec is UNKNOWN; a read error refuses all dispatch |
| terminality | `max_replans` loop | `authorization_denied` blocks durably | — | GOAL-6 + GOAL-10 (persisted budget 2) + `authorization_denied`; closes Agent 21's three residual probes on PR #54 (tasks 2→6, no denial blocker) |

---

## 4. Reconciliation — Agent 3 D-1…D-9 × Agent 10 C1…C9 × Agent 19/22/29

Agent 3's dispositions of Agent 10 (its §17) are accepted as written: C1, C2, C3, C4, C5, C6, C7 **accepted**; C8, C9 **confirmed passes**. The table adds what the new Round-4 findings change and what the candidate must show.

| Agent 3 | Agent 10 | New finding (Round 4) | Agent 1 ruling | Candidate obligation |
| --- | --- | --- | --- | --- |
| **D-1** persisted `PlanStep.outcome` is a cache that may only take away (V-AUTH-5) | **C1** critical — accepted; reverses the main report's V-AUTH-5 | PR #54 re-introduces label-first: `state/outcomes.step_outcome` returns the persisted label before reading the row; `models.classify_step_outcome` reads `explicit` for FAILED rows | **ADOPT D-1.** PR #54's label-first code is not ported | E-2 |
| **D-2** SUCCEEDED needs an attempt, a result and a step+attempt-correlated verdict (EXEC-1…4) | **C2** high — accepted | PR #54's `step_outcome` passes `passed=True` and `authority="explicit"` as constants for every SUCCEEDED row | **ADOPT D-2.** The classifier reads the verdict and the resolver's authority | E-4 |
| **D-3** a mutation's policy must be in `ActionSpec.trusted_verification` (C-3); V-AUTH-3b not adopted | — | Agent 22 I45-A22-3.2 recommends `effective_trusted = (*trusted, default_pol)`; PR #54 trusts `trusted ∪ EFFECT ∪ OUTCOME` by policy class | **ADOPT D-3 strictly. REJECT V-AUTH-3b and PR #54's policy-class trust** (§5.1) | E-3 |
| **D-4** conflicting verified observations are representable and fail closed (OBS-1…4) | **C5** high — accepted | PR #54 has no producer (`conflicting_observation` appears 0 times); a10 proposes an `observation.conflict` event | **ADOPT D-4.** A producer is mandatory; a silent omission is a contract violation (OBS-3) | E-10 |
| **D-5** a goal is never completed because a task completed; independent postcondition, default `unknown` (GOAL-9) | **C4** high — accepted as an interface requirement | PR #54 has no producer (its four `postcondition` hits are comments). Agent 3 flags this as the largest integration risk | **ADOPT D-5.** The producer is Agent 6's, against Agent 30's evaluator interface; default `unknown` → `verify_postcondition`, goal stays active | E-10 |
| **D-6** two slots per subject (achievability, permission), one effective claim; inconclusive newest evidence suspends (MEM-5) | rec. 4; Agent 4 R4-P01 | PR #54 adds `_belief_has_poisoned_provenance`, cross-batch supersession and `corrections_for`; a3's `guard_beliefs` is read-time only | **ADOPT D-6.** Quarantine at derivation, `persist_belief` (write) and snapshot / strategy selection (read); never delete | E-9 |
| **D-7** the recovery fence never depends on the capability still being registered (DISPATCH-3/4) | **C7** high — accepted | PR #54's `step_mutation_unsettled` reads only the ledger — already registry-independent | **ADOPT D-7.** Keep it registry-independent; a registry/journal read error refuses all dispatch | E-12 |
| **D-8** a later `run_goal` never starts a task after a non-achieved verdict; in-loop, persisted budget (GOAL-6/10) | — (Agent 1 C-11) | Agent 21: on PR #54 `failure` / `denial` / `unverifiable` return `active`×4 then `failed`, minting task rows 2→6, and a denial yields **no** `authorization_denied` blocker | **ADOPT D-8.** This is the single largest residual semantic gap on PR #54 | E-11 |
| **D-9** an unsettled mutation cannot make an explicitly replay-safe action in doubt (IN-DOUBT-3) | — (Agent 1 C-7) | main / PR #30 / a3 defaults make "undeclared" indistinguishable from "declared safe". PR #54's `step_mutation_unsettled` lists `mutation.requires_recovery` and `mutation.in_doubt` in `_MUTATION_SETTLED_KINDS`, so a recovery obligation is read as a settlement — the reference implementation's gap 6, carried over | **ADOPT D-9** with DISPATCH-2's tri-state; undeclared = UNKNOWN; `mutation.requires_recovery` is an obligation, not a settlement | E-12 |
| MEM-1 / MEM-2 (no D-number) | **C3** high — accepted | `episode_achievement` returns the stored label first on a3 **and** PR #54 | **ADOPT.** Re-derive for every episode; a disagreement is `legacy_revalidation` evidence | E-8 |
| IN-DOUBT-1 (no D-number) | **C6** high — accepted (reference gap 5) | — | **ADOPT.** A RUNNING row at a terminal boundary is IN_DOUBT unless explicitly replay-safe or never dispatched | E-12 |
| MEM-10 (no D-number) | **C8** pass, wording caveat adopted | — | **ADOPT** the caveat | E-7 |
| — | **C9** pass | — | **CONFIRMED**; pin with Agent 3's `test_contract_model.py` rows | — |

**Agent 19 (PR #58 `cdfd498`) — dispositions**

| Finding | Agent 19 verdict | Agent 1 disposition |
| --- | --- | --- |
| F19-9 / F07b: approval not bound to the resource-role set | PORT AS REQUIREMENT (blocking for "human approval") | **ADOPT, with a correction of scope** — measured in §5.2: the retarget escape exists on `main` and is already closed on the PR #30 base by F07's payload digest. What is still missing on the base is the ordered role set in the fingerprint and every role in the operator summary |
| F19-10: `test_escape_via_symlink_blocked` skips with a false reason | PORT PATCH (Agent 29) | **ADOPT.** Present on PR #30 (`tests/conftest.py:65-71` creates `escape.txt`; `tests/test_capabilities.py:46-56` recreates the same path, catches `FileExistsError` as `OSError`, skips). Agent 29's patch does **not** touch these files. Shared-harness edit → Agent 6 applies, Agent 19 verifies (E-16) |
| F19-7: F05/F06 gates vanish where symlinks are refused | PORT PATCH | **ADOPT.** The probes return `{"skipped": ...}` on `OSError` and the gate calls `pytest.skip`. A setup error must be a failure (E-16) |
| F19-11: the "13 named gates" are not defined in the repository | PORT AS REQUIREMENT, prerequisite to any verdict | **ADOPT.** Agent 2's node-ID manifest is a precondition for any gate claim (E-19) |
| Autonomy-exclusion checker + test | PORT AS REQUIREMENT, delivered (10/10, 3 controls) | **ADOPT** as a merge condition on the candidate SHA (E-21) |
| F19-5 / F19-6 | NEEDS MORE EVIDENCE, unassigned | **DECIDED** in §5.3 and §5.4 |

**Agent 22 (PR #57 `7fdb1b9`) — dispositions.** Its 38-case matrix (`main` 3 PASS / PR #30 21 / PR #31 14 / a3 20; PR #30 + its diff 38/38 in an ephemeral tree) is accepted as the HTTP/verification acceptance suite. The five strengthenings of I45-A22-3 are dispositioned in §6.1.

**Agent 29 (PR #59 `85f2eda`) — dispositions.** SG-01/SG-05 (child-import attestation) **PORT AS REQUIREMENT**; SG-03/SG-04 (diagnostics) **PORT PATCH**. Two gaps in the patch itself are recorded in §6.3.

**Agent 14 (PR #37 `901b483`, `agent-14-issue61-authz-approval.md`) — dispositions.** Its Issue #61 report (tested source `8e490ef`; local, not CI) records 10 passed and 1 strict xfail in `tests/test_agent14_authz_denial_provenance.py`, and 8/8 on `tests/test_approval_expiry.py`. The two new tests are reconciled in §5.2 (F07b) and §5.3 (F19-5). The strict xfail `test_vector_1b_deriver_must_not_turn_execution_failure_into_policy_denial_belief` is an unresolved defect on the base and must be an ordinary pass on the candidate (E-9); a strict xfail is not a pass.

---

## 5. The four decisions

### 5.1 V-AUTH-3b — **NOT ADOPTED** (C-3 strict)

**Question.** For a mutating action, does the registry default (`ActionSpec.default_verification`) count as author-declared when the resolver applied it (authority `registry`), or must the policy be listed in `ActionSpec.trusted_verification`?

**Decision.** The policy must be in `ActionSpec.trusted_verification`. `default_verification` never confers trust for a mutation.

**Reasons.**

1. Agent 3's D-3 and my C-3 (binding for the port) say so; the two built-in mutating capabilities agree under either reading, so the decision only affects capabilities that have not declared trust.
2. V-AUTH-3b makes the clause nearly vacuous: every capability that sets `default_verification` would be trusted for whatever it set, including shape-only `non_empty` — the exact false-success class this round exists to close ("a shape-only policy proves the response was parsed, not that the requested outcome happened"). Only capabilities with no default would fail closed, and those already fail under V-AUTH-4 (`historical_default`).
3. PR #54's variant is weaker still: `trusted ∪ EFFECT_VERIFICATION_POLICIES ∪ OUTCOME_VERIFICATION_POLICIES` trusts `write_verified` / `append_verified` / `http_status_ok` for any mutating action that never declared them.
4. The compatibility cost is bounded and enumerable. On PR #30 there are **22** mutating/irreversible `ActionSpec(` blocks in `tests/` (20 files); **8** declare `default_verification` and **none** declares `trusted_verification` (`test_append_authorization.py:281`, `test_f10_crash_recovery_verification.py:92`, `test_goal_run_lease.py:31`, `test_irreversible_mutation_locking.py:69`, `test_mutation_crash_integrity.py:121`, `test_round21_outcome_truth.py:424` and `:775`, `test_write_authorization.py:370`). The port must add `trusted_verification=(<the policy the test expects to be authoritative>,)` to each block whose mutation is expected to verify, list every edit with file and line, and change no assertion. (Method limit: the enumeration is a regular-expression scan of `ActionSpec(` literals; specs built by `**kwargs` or `dataclasses.replace` are not seen and must be found by the gate in E-3.)

**Corollaries.**

* The rule is **post-hoc** (V-AUTH-3 in the classifier → `UNVERIFIABLE`), as the contract writes it. It is **not** a new pre-execution refusal: refusing before authorization would mask the authorization decision (a boundary or policy denial would surface as `verification.refused`), which would break the denial-provenance gates. A mutation that cannot be authoritatively verified is `UNVERIFIABLE`, and for a non-retry-safe mutation PR #30 already routes a verification failure into recovery (ADR-021 Phase D).
* Agent 22's `effective_trusted` recommendation (I45-A22-3.2) is rejected for the same reason; the three tests it names are kept green by the declaration edits, not by weakening the rule.
* Agent 3's pseudo-diff defect (computing `author_declared` and then not passing the default into `classify_verification`) disappears: there is no default to pass.

### 5.2 F07b — resource-bound approval and legacy approvals

**Measured first** (`agent-01-f07b-probe-2026-12-05.py`, results in `agent-01-f07b-probe-results-2026-12-05.txt`; two-role action `demo.copy/copy` with `source`, `dest`; policy `risk=high → REQUIRE_APPROVAL`; approve `dest=notes.txt`, retarget to `dest=secrets.env` in the durable task row, `run_goal`):

| Tree | canonical fingerprint A vs B | stored fingerprint matches live B | approved record after retarget | final goal | `secrets.env` written | summary names `dest` |
| --- | --- | --- | --- | --- | --- | --- |
| `main` `77dad38` | **identical** | **yes** | **yes** | **completed** | **yes** | no |
| PR #30 `97d94d2` | differs | no | no | blocked (fresh approval queued) | no | no |
| PR #54 `95bc87f` | differs | no | no | blocked (fresh approval queued) | no | no |

Positive control on all three trees: approve without retarget → goal `completed`, `notes.txt` written, one capability call.

**Reading.** Agent 19's F19-9 is reproduced independently on `main` (its report measured a tree whose production code equals `main`, which has no `_params_digest`). On the PR #30 base the escape is already closed by F07's complete-payload digest, because every declared role's value is a parameter. What the base still lacks is what Issue #61 asks for: the ordered role set is not in the fingerprint, the operator summary names only the primary role, and the durable queue record carries no `resources`.

**Decision.**

1. **Fingerprint.** `_authz_fingerprint_base` gains `"resources"`: the ordered list of `{role, resource_kind, **present_resource(kind, value).metadata()}` — the same projection `_resources_metadata` already writes into the task mirror — so role identity, role order and each role's presentation are bound. No raw value is persisted.
2. **Operator summary.** The approval summary names **every** declared role, in declared order. Truncation may not drop a role: if the 300-character bound is reached, the summary is cut only after the last complete role, and the queue record carries the complete ordered `resources` list.
3. **Legacy approvals (the "F07b legacy" question).** A stored fingerprint in the legacy primary-only shape (no `resources` key) matches the live request **only if all three hold**: (a) the live request resolves to exactly **one** resource role — a legacy record never displayed or bound a second role; (b) the stored fingerprint contains `params_digest` and it equals the live digest — a pre-F07 record without the digest is rejected, because it does not bind the payload; (c) the stored primary presentation equals the live one. Otherwise the approval does not match and a fresh approval is required. The legacy shape stays *readable* (durable compatibility); it never becomes a way to approve a multi-role action.
4. **Gate.** F07b is an ordinary test: approve `dest=A`, retarget to `dest=B`, assert rejection **and** a fresh approval request; a positive control (approve, no retarget, completes); the summary asserts every role is displayed; a same-sandbox boundary control; and the same retarget case on an **optional** step (`required=False`) — optionality never weakens approval binding. Agent 19 writes the adversarial test (its Issue #61 row); Agent 14 writes the required/optional retarget test (its row). Neither edits `tests/test_write_authorization.py`.
5. **Unresolved roles.** A role whose value cannot be resolved stays in the set as unresolved and fails closed (ADR-061 invariants 5, 6); it is never dropped to make the set look single-role.

**Reconciliation with Agent 14's F07b test.** `test_issue61_f07b_resource_retargeted_approval_rejected` (PR #37 `901b483`, PASS at `8e490ef`) approves `filesystem.write` on `a.txt`, retargets `params["path"]` to `b.txt`, and asserts `b.txt` is untouched and the task is not `COMPLETED`. It varies the **primary** resource of a **single-role** action — an axis `main` already binds through the primary resource's presentation — so it passes on the pre-candidate base and would also pass on a candidate that still lacks the ordered role set. It is necessary, not sufficient: the F07b gate must additionally vary a **non-primary role of a multi-role action** (the shape measured above) and assert that the operator summary names every role. Agent 14's own next action says the optional-step variant follows once `PlanStep.required` exists; that variant is part of E-13.

### 5.3 F19-5 — approval cancellation: **DEFERRED, with owner and acceptance contract**

**Facts.** `resolve_approval_request` accepts only `APPROVED` and `DENIED`; a `DENIED` resolution sets the step and the task `FAILED` with reason `"approval denied"` and emits `approval.denied`. There is no way for an operator to withdraw a pending approval without recording a genuine denial.

**Reconciliation with Agent 14's F19-5 test.** `test_issue61_f19_5_cancelled_goal_blocks_post_approval_execution` (PR #37 `901b483`, PASS at `8e490ef`) cancels the **goal** while its task is `AWAITING_APPROVAL`, then attempts approval and resume, and asserts the file is untouched. That is the existing goal-cancel control, not an approval-cancellation resolution; it does not change the deferral below and must pass on the candidate (E-18).

**Decision.**

1. **Not in this candidate.** Issue #61's release blockers and exit criteria do not name it; Issue #45's Agent 1 row requires a narrow change-set; Agent 19's own verdict is "needs more evidence", not "port as requirement". The candidate is not blocked on it, and the gap is recorded here so that it is visible to Agent 28.
2. **Ownership.** Production: **Agent 6** (next candidate). Test: **Agent 14** (`tests/test_agent14_approval_cancellation.py`). Adversarial review: **Agent 19**.
3. **Interim rule for the candidate.** `DENIED` stays the only withdrawal path and stays a genuine denial (DENY-1): it keeps emitting `approval.denied` and keeps producing a denial-shaped record. No code may treat an operator `DENIED` as "not a denial" to imitate cancellation.
4. **Acceptance contract for the follow-up** (fixed now so it is not re-litigated): a `CANCELLED` resolution and status; a cancelled request cannot later be approved, denied or expired; **no** `permission.denied` / `approval.denied` / `goal.approval.denied` event and **no** denial belief (MEM-4); the awaiting step's outcome is `NOT_RUN` (nothing executed); the awaiting task becomes `FAILED` with `task.error = "approval cancelled"` — mirroring expiry, never failing an already-verified step's own outcome; the goal returns to `ACTIVE` (replan allowed, no blocker); `approval.cancelled` is added to `EVENT_KINDS` before the first emission; CLI and approval API expose it; the eight Agent 14 expiry tests and the compatibility-fencing tests stay green.

### 5.4 F19-6 — approval expiry: coverage decided

**Facts.** `approval_ttl_seconds` defaults to `None`, so `expire_stale_approvals` returns `[]` unconditionally. Its only callers are tests and one demo script — **no production caller**: even with a TTL configured, nothing expires unless someone calls the sweep. Agent 14's `tests/test_approval_expiry.py` (8 tests; 8/8 at `8e490ef` per `agent-14-issue61-authz-approval.md`) pins: `ApprovalStatus.EXPIRED`; an expired request cannot be approved or denied (typed `ApprovalError`); idempotent; non-expired not marked; real-clock TTL; audit history preserved; restart; CLI state. On expiry the awaiting task is `FAILED` with `"approval expired"` and the goal is `ACTIVE`.

**Decision.**

1. **Default stays `None`.** A default TTL for medium+ risk changes operator-visible behaviour for every existing deployment and is a policy default, not a reliability invariant; Issue #61 forbids product features. The residual gap is stated: with the default, a pending approval never expires.
2. **The bound is enforced where it matters.** With a TTL configured, `resolve_approval_request` runs the sweep for that request before committing a decision: an approval whose TTL has elapsed is expired first and the resolution raises the same typed `ApprovalError` the existing tests expect. This closes "expiry is not a bound" without touching the atomic commit path. One production call (Agent 6); one ordinary test (Agent 14).
3. **Default-off is pinned** by one ordinary test: with the default configuration, a pending approval is not expired by the sweep and a late resolution succeeds.
4. **Agent 14's eight expiry tests pass unchanged on the candidate**, as ordinary tests with exact node ids.
5. **Deferred, owner Agent 6, owner decision required:** a default TTL, and a scheduler-tick sweep. Both are product decisions.

---

## 6. Verification, subprocess and harness rulings

### 6.1 Agent 22's five strengthenings (I45-A22-3)

| # | Agent 22 requirement | Ruling |
| --- | --- | --- |
| 1 | fail closed on error-shaped observations (`error`, `success`, `ok`, integer `status`) | **ADOPT, identity-based.** `ok is False` → `FAILED`; `ok` present and `ok is not True` → `UNVERIFIABLE`; `success is False` → `FAILED`; `success` present and `success is not True` → `UNVERIFIABLE`; truthy top-level `error` with no `ok is True` → `FAILED`; integer `status` outside 200–299 (bool excluded) → `FAILED`. Agent 22's harness asserts "goal not completed / task not completed / no positive belief", which both `FAILED` and `UNVERIFIABLE` satisfy; its 38-case gate needs no amendment |
| 2 | pass `effective_trusted = (*trusted, default_pol)` | **REJECT** (§5.1) |
| 3 | `schema_keys.keys` must be a non-empty list of non-empty, stripped strings, checked in `validate_verification_spec` **and** `Engine._verify`; a malformed value must not raise | **ADOPT** |
| 4 | `http_status_ok` bounds: both `int`, not `bool`, `200 <= min <= max <= 299`; narrowing allowed, widening and `False`/`True` rejected | **ADOPT** |
| 5 | keep emitting `verification.failed` whenever verification does not succeed (`detail["outcome"]`), optionally also `verification.unverifiable` | **ADOPT** — `verification.failed` is preserved; `verification.unverifiable` is additional, never a replacement |

### 6.2 What Agent 22's matrix implies for the candidate

PR #30 fails 17 of 38 (7/7 error-shaped, 5/6 `schema_keys.keys`, 2/5 bound tampering, 3/8 body/transport). The candidate's target is **38/38** with `NOT_RUN = 0`, run as `tests/independent/agent-22/test_issue45_http_verification_validator.py` on the candidate SHA, alongside `tests/test_f04_http_status_verification.py` and the converted R21-C07 gates. PR #31 is rejected wholesale (14/38, two false negatives on HTTP 200).

### 6.3 F10 and Agent 29's patch

**Measured on the base** (`agent-01-f10-child-import-2026-12-05.txt`; parent imports `arion` through `sys.path` as pytest does, `PYTHONPATH` unset):

| Tree | Probe result | Gate `test_issue18_fixed_invariant[F10-crash-append]` |
| --- | --- | --- |
| PR #30 `97d94d2` | `{"reproduced": false, "child_returncode": 1, "child_stderr": "ModuleNotFoundError: No module named 'arion'"}` | **passes** — the child never imported the project |
| PR #54 `95bc87f` | `{"reproduced": false, "child_returncode": 86, "after_crash": "BASEA", "after_restart": "BASEA", "append_attempts_total": 1, "goal_status": "blocked", "recovery_records": 1}` | passes — and this time the evidence is real (PR #54 sets `PYTHONPATH=<repo_root>` for the child) |

**Rulings.**

1. **The base's F10 pass is a false green.** The ordinary gate asserts only `not result.get("reproduced")`. An import failure, a foreign tree or a setup error all yield `reproduced: False` and therefore a pass.
2. **Agent 29's attestation is necessary but not conversion-safe.** The patch makes the child write `arion.__file__` and the parent compare it with its own; on a mismatch the probe returns `reproduced: False` plus `child_imported_other_tree`. While the gate is a strict xfail that is a failure (XPASS); once the gate is an ordinary test, `assert not reproduced` **passes** on a foreign tree. The gate itself must fail on `child_imported_other_tree`, on `child_returncode != 86`, on a missing crash marker, and on any probe exception.
3. **Required F10 shape on the candidate.** The probe result carries: the child's `arion.__file__`, the expected tree root (the candidate's), `child_returncode == 86`, the crash marker, `after_crash`, `append_attempts_total == 1`, and the recovery record count. The gate asserts each. The child must reach the crash point — a marker written before `os._exit` (SG-02 confirmed all eight `os._exit` sites already emit one).
4. **Positive control.** A deliberately broken child (no `PYTHONPATH`, or a foreign tree on `PYTHONPATH`) must make the gate **fail**, and that failure must be shown in the candidate's evidence. A gate that cannot fail is not a gate.
5. **Conversion order.** F10 is converted from strict xfail to an ordinary test only after 2–4 are in place (Issue #61's instruction to Agent 6).
6. **SG-03/SG-04** (child stderr in failure messages; two gates discarding stderr) are ported as diagnostics.

### 6.4 Skip and xfail truth on the candidate

* `UNFIXED_GATES = []` produces one skipped test ("got empty parameter set"). In release mode that is a gate failure, not a harness artefact: either the empty-parameter test is removed or it is made an ordinary pass. No gate may report "pass" through an empty parameter set.
* A strict xfail is an unresolved defect (Issue #45 rule 5). The candidate must report zero strict xfails.
* A skip is permitted only when the platform genuinely lacks the capability, and the skip reason must be the observed error (F19-10's rule).

---

## 7. Obligations the candidate must satisfy (E-1…E-21)

Each row names the owner and the evidence that closes it. "Ordinary test" means a passing test with an exact node id, no skip, no xfail.

| # | Obligation | Owner | Evidence that closes it |
| --- | --- | --- | --- |
| E-1 | `candidate/reliability-2026-12-05` exists and satisfies P1–P5 (§1.2) | Agent 6 | command output; Agent 1's confirmation commit |
| E-2 | one classifier: `state/models.py` has no `classify_step_outcome` / `is_task_completed`; engine, lifecycle, progress and promotion all route through `state/outcomes.step_outcome` / `evaluate_completion`; no label-first read; no error-text classification | Agent 6 | blob ids; Agent 2's manifest maps every call site |
| E-3 | atomic port unit `registry.trusted_verification` + `write.py` + `append.py`; the 22 test blocks declared as in §5.1; a repository-wide gate that every mutating/irreversible `ActionSpec` declares a non-empty `trusted_verification` | Agent 6 | import test; edit list with file:line; gate node id |
| E-4 | the classifier reads the step+attempt-correlated verification verdict and the resolver's authority; never constants | Agent 6 | Agent 3's conformance rows; an ordinary test per EXEC-1…4 and V-AUTH-4 |
| E-5 | `required` read is `value is False` only; written only when `False`; no `bool()` coercion; no `PlanStep.__init__` monkeypatch | Agent 6 | ordinary tests for `0`, `1`, `"false"`, `[]`, `{}`, `None`, absent |
| E-6 | `EVENT_KINDS` = 115 (116 with `observation.conflict`); no duplicates; no `initiative.` / `identity.` / `maintenance.`; added before first emission | Agent 6 | gate node id; Agent 19's autonomy-exclusion checker |
| E-7 | reflector: single promotion classifier; PR #30 executed/not-executed split; no `"not_executed"` string; no `unstable_steps`; MEM-10 wording | Agent 6 | ordinary tests for positive/negative/optional-failure lessons |
| E-8 | `episode_achievement` re-derives for every episode; stored `achievement` / `outcome` / `verification.outcome` are never authority | Agent 6 | poisoned-episode tests (Agent 24's), legacy-row tests |
| E-9 | denial evidence: one function, three kinds, both correlation forms, DENY-2/3/4; quarantine at write/read/strategy selection | Agent 6 | Agent 14's seven vectors + three multi-step tests, ordinary passes |
| E-10 | OBS-1 producer and GOAL-9 producer exist; `unknown` postcondition → `verify_postcondition`, goal stays active; blocker vocabulary per §3.6 | Agent 6 (with Agent 30's evaluator) | Agent 21's 64-probe matrix; Agent 30's external-state cases; Agent 13's oracle |
| E-11 | terminality: a later `run_goal` after a non-achieved verdict starts no task; persisted budget 2; `authorization_denied` distinct from `work_skipped` | Agent 6 | Agent 21's three residual probes as ordinary passes |
| E-12 | replay-safety tri-state; fence independent of the registry; dispatch record persisted before effects; `step.recovered`; no replay of unknown or non-idempotent work | Agent 6 | Agent 23's W0–W9 / C08; Agent 5's crash audit |
| E-13 | F07b: ordered role set in the fingerprint and the summary; legacy rule §5.2.3; adversarial gate with positive control, boundary control, a non-primary-role retarget and an optional-step variant | Agent 6 (production); Agent 19, Agent 14 (tests) | ordinary passes with node ids; Agent 14's `test_issue61_f07b_resource_retargeted_approval_rejected` among them |
| E-14 | HTTP/verification: §6.1 rulings; 38/38 on Agent 22's suite; `verification.failed` preserved | Agent 6 | Agent 22's re-run on the candidate SHA |
| E-15 | F10 per §6.3, including the positive control; conversion only afterwards | Agent 6; Agent 29 verifies | probe JSON with attestation fields; gate fails on a broken child |
| E-16 | F19-10 fix (`tests/test_capabilities.py`, `tests/conftest.py`); F19-7: symlink probe setup failure is a failure, not a skip | Agent 6 applies; Agent 19 verifies | the formerly skipped node id passes; a forced `OSError` fails |
| E-17 | F19-6 per §5.4: late-resolution bound; default-off pin; Agent 14's eight expiry tests unchanged | Agent 6 (one call); Agent 14 (tests) | ordinary passes with node ids |
| E-18 | F19-5 deferred; interim rule §5.3.3 holds on the candidate; Agent 14's goal-cancel test still passes | Agent 6 | Agent 14's denial vectors still show `approval.denied` for an operator denial; `test_issue61_f19_5_cancelled_goal_blocks_post_approval_execution` passes |
| E-19 | gate manifest with exact node ids; no empty-parameter "pass"; zero strict xfails; skip accounting reviewed | Agent 2, Agent 27 | manifest file; strict-skip workflow run |
| E-20 | ADRs 070, 071, 072 drafted on the candidate; no renumbering elsewhere | Agent 6 | file list |
| E-21 | Agent 19's autonomy-exclusion checker passes on the candidate SHA | Agent 19 | checker output |

**Release remains HOLD / NOT READY** until the exit criteria of Issue #61 hold on one immutable SHA, including a real GitHub Actions run on that SHA and Agent 28's independent PASS.

---

## 8. ADR review (Appendix C, refreshed)

| Slot | Topic | Where the document lives now | Ruling |
| --- | --- | --- | --- |
| 064 | in-doubt mutation fencing | `docs/adr/ADR-064-in-doubt-mutation-fencing.md` on PR #30 (`70d894c3`) | on the candidate; keep |
| 065 | resource governor & budgeting | `ADR-PENDING-resource-governor-budgeting.md` on PR #29 | number reserved; PR #29 is out of scope; its owner renames at approval |
| 066 | safe self-improvement boundary | `ADR-PENDING-safe-self-improvement-boundary.md` on PR #28/#47 | number reserved; out of scope; Agent 26's correction stands (the file is `ADR-PENDING-*`, and PR #28's title still says "ADR-064") |
| 067 | autonomous initiative | `ADR-064-autonomous-initiative.md` on PR #31 | **collision with 064**; out of scope; must not enter the candidate; rename to 067 only on its own branch |
| 068 | persistent identity continuity | `ADR-065-persistent-identity-continuity.md` on PR #31 | out of scope; rename to 068 only on its own branch |
| 069 | bounded multi-agent collaboration | `DRAFT-bounded-multi-agent-collaboration.md` on Agent 12's branch | reserved; not accepted; post-gate backlog |
| 070 | canonical step outcome & task achievement | — | **draft on the candidate** |
| 071 | memory promotion & belief quarantine | — | **draft on the candidate** |
| 072 | explicit execution-semantics declarations | — | **draft on the candidate** |
| 073 | self-maintenance & diagnostics | Agent 8 (PR #43), no file | reserved only (Agent 26's addition); out of scope |
| 074+ | free | | |

`main` ends at 063. The candidate adds exactly 070–072 and carries 064. No other branch's ADR file is renamed by Agent 1.

---

## 9. Evidence index and reproduction

All files are under `docs/coordination/agent-evidence/agent-01/`.

| File | What it is | Command |
| --- | --- | --- |
| `agent-01-generate-matrix-2026-12-05.py` | read-only DAG + pairwise matrix generator (live heads; pins warn) | `python3 <script> /home/user/Arion docs/coordination/agent-evidence/agent-01` |
| `agent-01-branch-dag-2026-12-05-1020z.txt` | 29-head table at 10:20Z | generator |
| `agent-01-conflict-matrix-2026-12-05-1020z.txt` | pairwise `git merge-tree` results, with conflict/auto lists | generator |
| `agent-01-pr30-pr31-merge-4346f1f-2026-12-05.txt` | real merge at `4346f1f`: 11 files, 29 (ort) / 30 (recursive) regions, the 9 auto-merged paths | throwaway clone, `git merge --no-commit --no-ff` |
| `agent-01-rebase-reproduction-2026-12-05.txt` | the canonical rebase in three fresh clones, three committer identities → three tips, one tree | `git rebase --onto …` in a throwaway clone |
| `agent-01-candidate-base-check-0464924-2026-12-05.txt` | P1–P5 on `0464924` | `git merge-base`, `rev-parse`, `diff` |
| `agent-01-f07b-probe-2026-12-05.py` + `…-results-2026-12-05.txt` | approve A / retarget B on `main`, PR #30, PR #54 | `PYTHONPATH=<tree> python3 <probe> <label>` |
| `agent-01-f10-child-import-2026-12-05.txt` | F10 child import on PR #30 and PR #54 | `env -u PYTHONPATH python3 -c "…runpy…"` |
| `agent-01-port-inventory-2026-12-05.txt` | 49-file three-way port inventory vs `8e490eff` | earlier round |
| `…-0700z.txt`, `…-1006z.txt` | earlier snapshots (07:00Z, 10:06Z) | generator |

**Earlier-round results this addendum relies on** (from `agent-01-integration-lead-2026-12-05.md` at `97d94d2`): the rebase result `c2bdc687…`, reproduced then in two independent clones and now a third time (§1.1); tree `22121b00…` equal to `97d94d2`; PR #30's 12 named F-fix files at `3309d2c`: 360 collected, 359 passed, 1 skipped, exit 0.

---

## 10. Limitations

1. **No candidate exists.** Every statement about "the candidate" is an obligation, not an observation. PR #54 (`95bc87f`) is the closest artefact and is not the candidate.
2. **No CI.** `gh run list` is empty. The probes here are plain `python3` runs, not pytest, and not GitHub Actions.
3. **PR #54 was read, not run.** Its blob ids are cited; its suite results are Agent 6's and Agent 21's to report.
4. **Agent 22's, Agent 3's and Agent 14's artefacts were read, not executed.** Their numbers are theirs (Agent 14: 10 passed, 1 strict xfail, 8/8 expiry at `8e490ef`).
5. **Heads move.** The matrix snapshot is 10:20Z; by the time it is read, `origin/arena/37d122c8-arion` and others may have moved again. Every claim is pinned to a SHA.
6. **The 22-block enumeration** is a regular-expression scan of `ActionSpec(` literals in PR #30's `tests/`; it is a lower bound.
7. **The hunk count depends on the merge strategy** (29 ort / 30 recursive). Both are reported; neither is "wrong".
8. **F19-5 is deferred and F19-6 is partly deferred.** Both gaps are stated in §5.3 and §5.4 so that they are visible to Agent 28 and to the owner.
