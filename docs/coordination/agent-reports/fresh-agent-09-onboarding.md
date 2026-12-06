# Fresh-09 — Arion onboarding report

**Onboarding issue:** [#64](https://github.com/yashmitvats1-hash/Arion/issues/64)
**Report type:** report-only, read-only onboarding. **No production code, shared test, CI workflow, ADR, branch protection or another agent's file was modified.** One PR, kept open and unmerged.
**Fresh-Agent ID:** `Fresh-09` — *derived, not assigned*. Issue #64 publishes the range `Fresh-01…Fresh-12` but no mapping from a session to an ID. I was addressed as "Agent 9"; at the time of writing, onboarding PRs existed for Fresh-01, 02, 04, 05, 06, 08, 10, 11, 12 and `Fresh-09` was unclaimed. See §7.1 for the collision risk with the **existing** Agent 9 role and what to do if the coordinator meant something else.
**Release state as I understand it:** **HOLD / NOT READY**. Nothing in this report changes it.

Comprehension-question index (Issue #64 §6): Q1→§2 · Q2→§3.1 · Q3→§3.2 · Q4→§4.1 · Q5→§4.2 · Q6→§4.3 · Q7→§5.1 · Q8→§5.2 · Q9→§6.1 · Q10→§6.2.

---

## 1. Source snapshot

| Field | Value |
|---|---|
| `main` SHA | `77dad38ed05e4992a471f86c205a626e96ab81a0` — confirmed three ways: `git rev-parse HEAD`, `git ls-remote origin refs/heads/main`, `gh api repos/…/commits/main` |
| Coordination branch | `coordination/30-agent-work-orders-2026-12-05` = `a4e3fa4b8a6de86d5f56903e54281d2ca54950eb` (two docs-only commits on top of `main`) |
| `candidate/reliability-2026-12-05` | **does not exist.** `git ls-remote origin 'refs/heads/candidate/*' 'refs/heads/canonical/*' 'refs/heads/reliability/*' 'refs/heads/integration/*'` returns nothing |
| PR #62 (Agent 6 publication) | head `5c505a413de867d485a53ad8d66da5bd097cb9c2`, **draft**, base = coordination branch. Candidate lineage described in its body: canonical base `d03f4b02…`, tested SHA `c8507150…`, tip `e0905fdc…` — **quoted, not verified by me** |
| PR #63 (Agent 1 addendum) | head `15a3dd0f2ea6c25288635bbdee08b47f3f089f09`, **draft** |
| PRs #57 / #58 / #59 / #38 / #40 / #44 | Agent 22 `df20a7a4…` / Agent 19 `fbf115d3…` / Agent 29 `16a00955…` / Agent 27 (round 2.3/3 retained) / Agent 24 `99d7a35e…` / Agent 21 `a110737e…` — heads as of capture |
| GitHub Actions | **0 runs, 0 workflows, no `.github/` directory at all.** `actions/runs.total_count = 0`, `actions/workflows.total_count = 0`, `commits/main/check-runs.total_count = 0` |
| Working branch | `arena/f8e60dac-arion` (platform-assigned session branch, based on `main@77dad38`; Issue #64 §5 says to use it and not rename it) |
| Report commit | `124a84e8c2dc421f3c93987788c01e3606bf3e74` — the first commit containing this report. A file cannot contain the SHA of the commit that creates it, so this row was completed by a **second, docs-only follow-up commit** (which also adds the issue-comment-attempt evidence); every commit after `124a84e` is docs-only and touches nothing outside this report and `docs/coordination/agent-evidence/fresh-agent-09/`. No commit was rewritten and no force-push occurred; the exact tip SHA is recorded in the PR conversation |
| Environment | CPython 3.11.2, pytest 9.2.0, git 2.39.5, 2 vCPU, Debian-based container, interpreter in `/tmp/avenv` (outside the repo) |
| CI for anything in this report | **none.** Every number below is a local sandbox measurement and is labelled as such |

Repository composition at `77dad38`: 63 files in `docs/adr/`, 183 `tests/**/test_*.py` files, 81 `docs/**/*.md` files, `arion/` 10 packages.

### 1.1 Files and links actually read

- Repository at `77dad38`: `README.md`, `pyproject.toml`, `.gitignore`, `docs/architecture.md` (1770 lines; read in full across the section index plus the sections cited here: five layers, loop, authorization, execution semantics, vertical slice, memory, learning, cognition, goal management, ADR-045…056 fencing, ADR-061, ADR-062, security boundary, "Not built yet"), `tests/test_issue18_audit_regressions.py`, `tests/conftest.py`, `tests/test_capabilities.py`, `scripts/audit_issue18_repro.py` (`crash_append_duplicate`), `docs/agent_reports/ARENA_ISSUE_18_AUDIT.md` (skimmed), `docs/m9b.1-completion.md`, `docs/m9b.2-completion.md`, `docs/m9b.2-architecture-proposal.md`, `docs/m2-completion-report-2026-08-29.md`, `docs/m8-completion-note-2026-09-06.md`.
- Issues: **#64** (onboarding, read in full), **#32** (registry / direct-publication protocol, read in full), **#45** (next-round assignments and gates, read in full), **#61** (Round 4 candidate and same-SHA validation, read in full). All fetched with `gh api` because `gh issue view` fails on this repository with `GraphQL: Projects (classic) is being deprecated…` (a real, reproducible tooling blocker, not an API outage).
- PRs read in full or near-full: **#62**, **#63**, **#57** (Agent 22), **#58** (Agent 19), **#59** (Agent 29), **#40** (Agent 24), **#44** (Agent 21), plus the bodies of #67–#73 (other fresh agents' onboarding PRs, skimmed to avoid duplicating their work).
- **Not read:** the 63 ADRs beyond those cited, the remaining ~50 open PRs, and any candidate tree contents. Issue #64 explicitly defers ADR reading to role assignment.

### 1.2 What I verified myself vs. what I am quoting

| Claim | Status |
|---|---|
| `main` SHA, coordination-branch SHA, absence of any candidate ref | **verified** (`git ls-remote`) |
| Zero GitHub Actions runs / zero workflows / no `.github/` | **verified** (three API calls + `ls`) |
| Full-suite counts at `77dad38` in two environments | **verified, local** — `agent-evidence/fresh-agent-09/full-suite-baseline-2026-12-06.txt` |
| F10 gate is environment-dependent; import failure is scored as "fixed" | **verified, local, with positive/negative controls** — `f10-environment-controls-2026-12-06.txt` |
| The second suite skip is a false skip of a symlink-containment test | **verified, local, with a positive control** — `false-skip-symlink-2026-12-06.txt` |
| `docs/architecture.md:1704` suite claim is unpinned and does not describe this tree | **verified, local** — `doc-claim-ledger-2026-12-06.txt` |
| Candidate SHAs (`d03f4b02`, `c8507150`, `e0905fdc`), Agent 21's `9F/55P`, Agent 22's `38`-case matrix, Agent 24's `11 passed / 7 failed` | **quoted from the authors' GitHub posts; NOT independently measured by me.** I did not fetch or run any candidate tree |

### 1.3 Read-only disclosure

`git status --porcelain` on this branch shows **only** `?? docs/coordination/` (this report and my evidence). No tracked file was modified: `git diff --stat HEAD` is empty. Running the suite did create two **gitignored** artifact trees that I am disclosing rather than hiding: `arion_data/` (SQLite runtime state written by the tests) and `arion.egg-info/` (from `pip install -e .`). Neither is staged or committed. I read this as within "do not modify production code"; if the coordinator reads "read-only" more strictly still, the correct fix is to run everything in a throwaway clone, and I will do that next time.

---

## 2. My understanding of Arion (Q1)

**What it is trying to become.** A dependable personal-computing agent — the project's own framing is "JARVIS/FRIDAY-class", but the load-bearing part of that phrase is *dependable*, not *class*. The stated research ambition (Issue #64 §1) is an agent that can take an unfamiliar goal, plan, use capabilities under explicit authority, observe and verify real outcomes, learn only from evidence, and operate over long horizons while remaining auditable. That is a research objective. It is not a description of the product.

**What the implementation actually is.** A v0.1 vertical slice: one Python package, deterministic by default, with a working goal → plan → authorize → execute → verify → checkpoint loop, SQLite persistence, a durable goal state machine, an approval queue, mutation locks, and episodic memory. Concretely, at `77dad38` the tree implements:

- **State:** SQLite behind a `Storage` abstraction, tasks with monotonic revisions and CAS transitions, checkpoints, audit events, goals, approvals, mutation locks, recovery registry, scheduler leases/reservations.
- **Capabilities:** `filesystem.read`, `filesystem.write`, `filesystem.append`, `filesystem.search`, `git.log`, `http.get` — six capabilities, eight actions, each declaring scope/risk/side-effects/verification. Mutating actions are registered but **denied by the default policy**; `http.get` is denied until an operator configures a URL boundary.
- **Intelligence:** a `Planner` seam with a deterministic default and an **opt-in** model-backed planner (ADR-057) over an OpenAI-compatible adapter; a deterministic router; strict plan schema and validator.
- **Memory/cognition:** episodic memories + reflections + consolidations, retrieval with a relevance gate, deterministic guidance (`avoid`/`prefer`), beliefs/preferences/environment facts with provenance and supersession, strategy selection.
- **Interfaces:** a CLI (`run`, `resume`, `status`, `tasks`, `events`, `capabilities`, `goals …`, `approvals …`, `locks …`, `recovery …`, `memory …`, `cognition …`) and two small HTTP surfaces (approval API, webhook notifications).

**What is explicitly not built** (architecture.md §"Not built yet", corroborated by the absence of the modules on `main`): wake-word, voice pipeline, GUI, vector DB/RAG, browser automation, unrestricted shell, large tool catalogues, multi-agent infrastructure, provider-specific code. `identity/**` and `initiative/**` modules reportedly exist on PR #31's head (15 modules, per Agent 19's post, which states they are not wired into bootstrap) and Issue #45 rule 3 excludes them; I did not read or run that branch, so I treat them as outside Arion rather than as implemented features.

**What I will not claim:** that Arion is autonomous in any unsupervised sense, that it verifies goals in the external world (the GOAL-9 postcondition producer is a named, unimplemented requirement), that it is "reliable", or that local green suites make it release-ready. Arion today is a governed execution loop with real persistence and audited authority — that is a meaningful and unusual property in itself, and it is also all it is.

## 3. Architecture and safety boundaries (Q2, Q3)

### 3.1 The five layers and the loop

```
INTERFACES      cli (today) · voice · vision · gui · api
ORCHESTRATION   goal→plan→permission→execute→observe→verify→checkpoint→complete/recover
INTELLIGENCE    planner · router · (future reflection/learning) — never owns the loop
CAPABILITIES    registered actions + declared scopes, risk, side-effects, verification
STATE           goals · tasks · checkpoints · audit events · SQLite behind Storage
```

The loop is an explicit state machine, not an emergent property: `Goal → Task → Plan → Authorization → Capability → Observation → Verification → Checkpoint → Complete | Recover`. Each step is a persisted object with a monotonic revision, so every transition is comparable-and-swappable, fenced and auditable: a terminal task row cannot be resurrected (ADR-040), only the latest plan version's exact task can complete a goal (ADR-048/054), a goal run requires a renewable durable lease so two engines cannot mint duplicate work (ADR-045/052), and a hard crash after an effect leaves a recovery record instead of a silent retry (ADR-020/043). Long-horizon operation is a *bounded* cycle (`run_goal` with `max_replans`), not a daemon.

### 3.2 Why the LLM does not own the loop, and why authorization and memory are separate

These are not stylistic choices; each one removes a specific failure mode.

- **The LLM does not own the loop** because a model output is *proposal*, not *transition*. If a model could advance a task from RUNNING to COMPLETED, then a plausible-sounding sentence would be a state change with no execution, no result and no verification behind it. Arion instead gives the model at most a plan-shaped input that must first pass schema validation, then authorization against *live registry metadata*, then execution, then verification. The default planner and router are deterministic and the entire suite runs with no model — which is what makes "the loop works" testable independently of "the model is good". Separating these also means a model outage degrades planning quality, not safety.
- **Authorization must remain separate** because the decision must be made from a substrate the planner cannot forge. The authority chain is `Capability → Action → Resource → Parameters → Policy Decision`, where scope, risk and side effects come from the registered `ActionSpec`, **not** from what the plan claims. A plan that declares `filesystem:read` for a write action cannot escalate, because the registry, not the plan, is asked. Outcomes are `ALLOW` / `DENY` / `REQUIRE_APPROVAL`; resource-sensitive actions are denied unless an operator has configured a boundary for that resource kind; **every** declared resource is boundary-checked, not just the primary. Re-authorization happens against current metadata at execution time, so an approval or a past success is never a reusable capability.
- **Memory must never grant authority** because memory is writable by the system's own experience and therefore corruptible, poisoned, or simply stale. Arion's rule — "memory informs planning; memory never authorizes execution" — is implemented as a type-level and control-flow separation: retrieved episodes/reflections/beliefs feed a bounded `PlanningContext` and can change *which* plan is proposed; they are never consulted by the permission policy. Reflection schemas forbid authority-bearing fields (`scope`, `permissions`, `actor`, `grant`, `approve`, `authorization`, capability registration, resource boundaries). This is the correct default because the cost of an over-cautious policy is a blocked step, while the cost of a poisoned memory that grants permission is unbounded.

Two related consequences I want to state explicitly, because they are where the current open findings live: (a) "authorization denied" must be established from an authoritative, step-correlated `permission.denied`/`approval.denied` event — an error string containing "not permitted" or an upstream HTTP 403 is **not** denial evidence; (b) verification policy is owned by the registry, so a plan cannot propose a weaker policy than the capability's declared one.

## 4. Current status and unresolved blockers (Q4, Q5, Q6)

### 4.1 The current engineering priority, and why autonomy expansion is deferred (Q4)

The priority is **reliability of the loop that already exists**, and specifically: making Arion's own claims about what it did true. Not new capabilities, not more autonomy, not more interfaces. Issue #45 rule 3 and Issue #61's deferred-lane list hold identity, initiative, resource governor, maintenance, collaboration and self-improvement subsystems out of the candidate.

The reasoning, as I read it, is structural rather than budgetary. Arion's product is *trustworthy action under declared authority*. Every extension (self-improvement, autonomy expansion, richer capabilities) multiplies the number of decisions that rest on the loop's truthfulness. If a task can be COMPLETED without executed, verified required steps — and on `main` it demonstrably can (the F10 and F03-class findings) — then adding autonomy increases the volume of false claims the system makes about itself. Fixing truth first is the only order in which later features are assessable at all. A second reason specific to this repo: the failure modes found so far are *semantic* conflicts between components that each look correct in isolation (two required-set predicates; label-first outcome classification; error-text denial inference). Those are found by adversarial cross-checks, not by adding surface area.

### 4.2 The unresolved reliability dimensions (Q5)

Summarised from Issues #45/#61 and the reviewers' posted findings. This is my reading of the blockers, not a new verdict:

| Dimension | What "resolved" has to mean | Where it stands (per the authors' own posts) |
|---|---|---|
| **Security — containment & approval binding** | Path containment holds for read/write/append/search including symlinks; redirects satisfy the URL boundary; bounded reads; and an approval binds the **ordered complete resource-role set**, not just the payload and not just the primary resource | F07 (payload binding) closed on the PR #30 base; **F07b (approve dest=A, retarget dest=B) exists on `main`** and the role-set binding is still missing on the candidate (Agent 19 F19-9, Agent 1 §5.2). F19-10: a containment test has never run (see §4.4) |
| **Truthful goal completion** | COMPLETED requires, per required step, an execution attempt, a result, and correlated verification; task row, events, goal state, episode outcome and memory promotion all agree; and the *requested* goal postcondition is judged against external state, not against task status or memory claims | Task truth partly ported; the **GOAL-9 external-postcondition producer is not implemented**, and OBS-1 conflicting-observation handling is missing (Agent 6's own status, Issue #61) |
| **Required/optional semantics** | One authoritative required-set predicate; optional failure never erases verified required success; optional denial/awaiting-approval is explicit; legacy rows without the flag default to **required**; an all-optional plan is refused | Agent 21's **D5**: `PlanStep` carries both `optional` and `required`, `models.task_required_steps` reads only `optional`, `outcomes.step_is_required` reads both, and `outcomes.evaluate_completion` has zero callers. Same persisted plan → `[0,1]` vs `[0]`. **D6**: `optional: "yes"` is truthy |
| **Terminality** | Required skipped/failed/denied/unverifiable work reaches a durable non-success state **on the first call**, and repeated `run_goal` does not mint a new failed task each time; `max_replans` is a backstop, not the mechanism | Required-skip is fixed on the candidate (`task_count` stable at 1 over 9 calls). **D1 open**: required failure/denial/unverifiable still shows `['active'×5,'failed'×4]` with `task_count 2→6` |
| **Approval binding & lifecycle** | Resource-bound approval with operator display of every role; cancellation and expiry covered; identical binding whether the step is required or optional | F19-5 (no approval cancellation) and F19-6 (expiry) partly deferred with named owners; Agent 14's F07b test varies only a single-role primary resource, so it can pass on a tree that is still escapable (Agent 1) |
| **HTTP verification** | Error-shaped observations fail closed (including non-HTTP dicts with `error`/`success:false`, string statuses); `schema_keys.keys` a non-empty list of non-empty normalized strings; `http_status_ok` a bounded 2xx policy that rejects bool-as-int; registry policy authoritative; `verification.failed` events preserved | `main`: 3 PASS / 33 false-positive / 2 false-negative on Agent 22's 38 cases. PR #30: 21/17/0. PR #31: 14/22/2. Only the isolated patch reaches 38/38. **Not on the candidate** |
| **Memory integrity** | Achievement and `prefer` guidance derived from the episode's own executed+verified required steps; poisoned persisted episodes/beliefs quarantined at write/read/strategy-selection; no `_first_resource` fallback promoting an unexecuted step; a newer verified success corrects prior `avoid` across batches/restarts and beyond the small retrieval window | C11-poisoned and C12 ordinary-pass **on the candidate** per Agent 21; but Agent 24 measured 7 still-open cases at PR #31 `4346f1fa` (`P24-04/05/06-09/13`), including the 5-episode eviction of a newer success. Candidate-level re-run is the open question |
| **Recovery / crash integrity** | Fence persisted before effects; RUNNING step recovered without becoming success; only declared-retry-safe work replayed; in-doubt mutations stay fenced; recovery-registry failure fails closed; unknown retry metadata treated as unknown | Dispatch record + interrupted-step recovery + `step.recovered` ported; **F10 child-import attestation absent**, so no F-gate can be called an ordinary pass (Agent 29 SG-01/SG-05) |
| **CI** | A real GitHub Actions run on the exact immutable candidate SHA, in release mode that forces strict skips and fails on empty parameter sets, missing node IDs, unexpected skips, xfails, wrong-tree children and setup errors | **No run exists on any SHA**; the App token cannot create `.github/workflows/ci.yml` (Agent 27), so this gate structurally requires a maintainer action |

Two cross-cutting observations I would add, because they are load-bearing for how the board reads:

1. **The evidence is pinned to different SHAs and cannot be summed.** `main` and candidate numbers are not comparable, and pass counts from different suites on the same SHA are not comparable either. Any single "% done" figure derived from them is invalid.
2. **A named gate without a node ID is not a gate.** Agent 19's F19-11 — "the 13 named reliability gates have no node-ID manifest in the repository" — means "all 13 pass" is currently unfalsifiable, and I confirmed there is no manifest file in the tree.

### 4.3 What HOLD / NOT READY means, and what would change it (Q6)

**HOLD is not "unknown". It is a positive assertion:** on the current evidence, no candidate satisfies the acceptance criteria, therefore no merge, deployment, release or PASS verdict may be issued, and any language implying readiness is wrong. "NOT READY" attaches to the *candidate*, not to the correctness of any individual component — several gates genuinely do pass on the candidate, and that is compatible with HOLD because the criteria are conjunctive and same-SHA.

Evidence required before a release recommendation (Issues #45/#61 exit criteria, restated in my words):

1. Agent 1 publishes one canonical branch and one exact immutable SHA, with the conflict matrix and ADR review complete.
2. Every named gate is an **ordinary collected and executing** test with an exact pytest node ID; no critical gate is skipped, xfailed, or absent from a manifest.
3. The full suite passes on that SHA with skip/xfail accounting explained and reviewed — including that the two current skips are legitimate or gone.
4. F10 proves the child imported *this* tree and reached the intended crash point, with a positive control and a foreign-tree negative control that fails.
5. F07b resource-role approval binding, Agent 22's verification cases, Agent 30's external-state goal checks and the poisoned-memory gates pass **on that same SHA**.
6. A real GitHub Actions run succeeds on that exact SHA (not a local run, not a nearby SHA).
7. Agent 28 independently issues PASS on that same SHA, with node IDs and counts.

And even when all seven hold, the honest statement is "the reliability slice is reproducible on one SHA" — not that Arion is safe for unattended use, and not that it has achieved its long-term ambition.

### 4.4 Three checks I ran, and exactly what they do and do not prove

I ran only read-only probes against `main@77dad38`. They are offered as evidence that I can produce pinned, controlled, reproducible findings — not as candidate validation, and not as replacements for the independent validators who own these domains (Agent 29, Agent 19, Agent 21).

**(a) The F10 gate's verdict is a property of the environment, not of the tree.** Same SHA, same file, same command; the only difference is whether the subprocess child resolves `arion`:

```
child cannot import (package not installed):
  $ python -m pytest -o addopts="" -q -p no:cacheprovider tests/test_issue18_audit_regressions.py
  1 failed, 10 passed, 11 xfailed       exit 1
  FAILED …::test_issue18_desired_invariant[F10-crash-append]
  [XPASS(strict)] Issue #18 confirmed baseline defect; strict gate must be removed by the fix PR
  probe dict: {"reproduced": false, "child_returncode": 1,
               "child_stderr": ["ModuleNotFoundError: No module named 'arion'"]}

child imports this tree (pip install -e .):
  same command → 10 passed, 12 xfailed
  probe dict: {"reproduced": true, "child_returncode": 86, "after_crash": "BASEA",
               "after_restart": "BASEAA", "goal_status": "completed",
               "append_attempts_total": 2, "recovery_records": 0}
```

Read precisely: the defect is real (a non-retry-safe append is duplicated and the goal completes), *and* an import failure is scored as "the defect is fixed" by a gate whose own failure message then instructs the reader to delete the strict xfail. That is the mechanism behind Agent 29's SG-01/SG-03 and Agent 1's F10 finding, reproduced independently. It also means **a green suite on this gate is not evidence of anything until the child attests its own import path** — which is exactly the exit criterion. Evidence: `f10-environment-controls-2026-12-06.txt`.

**(b) The second suite skip is a false skip of a path-containment test.** `os.symlink` works here; the `sandbox` fixture already creates `escape.txt`, so the test's own `link.symlink_to(outside)` raises `FileExistsError` (an `OSError`) and the `except OSError: pytest.skip("symlinks not supported on this platform")` reports a false platform claim. The test never executes. Positive control: calling the capability directly **does** refuse the escape (`CapabilityError: path escapes sandbox: 'escape.txt'`), so this is a harness defect, not a security hole. Not first discovery — Agent 19 (F19-10) and Agent 21 (D7) both reported it; I reproduced it independently and can supply the one-line root cause. Evidence: `false-skip-symlink-2026-12-06.txt`.

**(c) The canonical architecture document's only quantitative suite claim is unpinned and does not describe the tree that carries it.** `docs/architecture.md:1704` states "2042 collected, 2040 passed, 2 skipped, 0 failed, exit 0" with no SHA; measured at `77dad38` with the README's own setup: **2063 passed, 2 skipped, 12 xfailed, exit 0 (2077 collected)**. The figure traces to an earlier M9-B.2 HEAD per `docs/m9b.2-completion.md`, none of which is named on the line. A corpus scan finds **137 claim-bearing lines in 52 files; 101 carry no hex SHA within ±3 lines**. This matters because the project's central rule is "no unsupported claims", and the document a newcomer reads first currently violates it — including describing the false skip above as a benign "symlink platform skip". Evidence: `doc-claim-ledger-2026-12-06.txt` + `doc_claim_scan.py`.

What none of the three proves: nothing about any candidate SHA, nothing about CI, and nothing about the dimensions in §4.2 that other agents own.

---

## 5. GitHub publication protocol (Q7, Q8)

### 5.1 Local tests vs independent validation vs GitHub Actions CI (Q7)

They answer different questions and are not substitutable:

| | Produces | Can be wrong by | Can it be cited as CI? |
|---|---|---|---|
| **Local test run** | a count in a log on one machine, in one environment, often on a mutable working tree | wrong tree imported by a child process; a stale install; a false skip; an unseen `-qq` suppression of the tally; the author's own edits mid-run | **No.** It is a measurement, and only as good as its stated SHA, command, environment and exit code |
| **Independent validation** | a second party re-deriving the claim from the SHA, ideally in a different environment, with positive and negative controls and its own reproducer | sampling; mis-set expectations (a "pass" that only proves the author's harness ran); the same environment bugs, shared | **No.** It is a review, not an execution service |
| **GitHub Actions CI** | a third-party execution on a named commit, with retained logs/artifacts, gating a branch | green on the wrong tree if the child-import attestation is missing; strict skips silently disabled; an empty parameter set collecting zero tests | **This is CI.** Still not "truth" — it witnesses an execution, and the candidate still needs a human/independent verdict |

Concretely for Arion today: there is **no CI at all** (0 workflows, 0 runs, 0 check runs, no `.github/`), so every published number — including the ones in this report — is local. And the F10 control above shows precisely why local counts alone were never going to be enough.

### 5.2 The exact publication workflow, and the fallback (Q8)

As specified in Issue #64 §5, with Issue #45 rule 6 as the register:

1. Refresh the live repository; record the exact HEAD SHA inspected.
2. Use a uniquely owned branch. Where the platform assigns a fixed session branch (here `arena/f8e60dac-arion`), use it and do not rename or overwrite anyone else's branch.
3. Report at `docs/coordination/agent-reports/fresh-agent-XX-onboarding.md`; evidence at `docs/coordination/agent-evidence/fresh-agent-XX/`.
4. Open a **report-only PR targeting `coordination/30-agent-work-orders-2026-12-05`**; keep it open and unmerged; never force-push; never merge, deploy or approve a release.
5. Link the PR from a comment on the onboarding issue (#64), and register in [#32](https://github.com/yashmitvats1-hash/Arion/issues/32) per Issue #45 rule 6.
6. **Fallback if issue comments are blocked:** publish the complete report in your own PR conversation and record the exact permission error in the report. Never publish the only copy on an external site, and never ask the repository owner to copy/paste in place of the agent.

Known state of the channel: Agents 6, 21 and 24 all record `POST /repos/…/issues/32/comments` → `HTTP 403: Resource not accessible by integration`; Fresh-08 recorded the same for issue #64. My own attempt and its exact result are recorded in `agent-evidence/fresh-agent-09/issue-comment-attempt-2026-12-06.txt` and in the PR conversation. What I did in this submission follows the fallback exactly: report committed, complete summary posted in the PR conversation, PR cross-referencing #64 by name in its title and body.

## 6. Workstream fit (Q9, Q10)

### 6.1 What I am not authorized to change (Q9)

During onboarding: no production code (`arion/**`), no shared tests or gate modules, no `.github/**` or CI workflows, no ADRs, no branch protections, no other agent's files or branch, no merges, no force-push, no new candidate branch, no release/deployment decision, no self-assigned production work. I also treat `docs/agent_reports/**` (the issue-18 audit harness) and the shared `scripts/audit_issue18_*` as off-limits without explicit assignment, because other agents' gates depend on them byte-for-byte.

**Production-code ownership rule (current, unchanged):** Agent 6 is the sole production-code writer for the canonical reliability candidate. Everyone else is read-only, or may contribute **uniquely owned** report/test/evidence files. Agent 1 designates the canonical branch and SHA; Agent 28 issues the independent release verdict; Agent 27 owns the CI lane. A report PR is never a licence to implement. I accept this discipline and would decline a second production-writer role — a single writer is the reason the candidate is reviewable at all.

### 6.2 My strongest and second workstream (Q10)

**Strongest — documented-claim ledger: reconciling what Arion's own documents assert against a pinned tree (read-only).**

Not "more tests": the question *"does this repository still tell the truth about itself?"* Every quantitative and capability claim in `docs/**` is currently a claim about some unnamed commit. There are 137 such claim-bearing lines across 52 files; 101 are unpinned within ±3 lines; the canonical architecture document's single suite figure is both unpinned and wrong for the tree it ships in, and mislabels a never-executed security test as a benign skip. That is the same class of defect the project is fighting at the code level (claims that outrun evidence), one level up — and unlike the code-level findings, **nobody on the 30-agent board owns the `docs/**` corpus**: Agent 2 maps requirements→gates, Agent 27 runs one SHA, Agent 29 audits subprocess harness integrity, and the fresh agents so far audit coordination reports rather than shipped documentation.

What I would deliver first, all read-only: a deterministic, offline ledger (`docs/…/claim_ledger.py`) that walks `docs/**/*.md`, extracts each claim (numbers, "green", "all tests pass", capability statements), and classifies it `PINNED-VERIFIED` / `PINNED-MISMATCH` / `UNPINNED` / `NOT-RE-EXECUTABLE`, re-measuring pinned ones on request with the exact command recorded beside the claim. Then a per-file triage so the coordinator can decide what to fix before the candidate's documentation is cited in release evidence.

**Second — gate-claim resolution at a pinned SHA** (does the named gate exist, collect, and execute as an ordinary test, and what are its markers?). This is the concrete machinery behind F19-11 and exit criterion 2. **Disclosed overlap:** Agent 27 is authoring the CI-side node-ID manifest, Agent 2 owns requirement→gate traceability, Agent 29 owns subprocess gate integrity, and Fresh-01 has proposed evidence-provenance linting. If any of those holds it, I yield and supply only the environment-dependence half — the F10 control pair in §4.4(a) generalised to a per-gate table of "what this gate's verdict depends on besides the SHA" (installed package vs `sys.path`, `PYTHONPATH`, symlink support, pre-created fixture paths, git version, `-q` count suppression). That half is clearly mine, already started, and is *input* to Agent 29/27 rather than a competing lane.

**Evidence for fit, from this session only:** the F10 control pair (positive and negative, exit codes, child stderr, and the interpretation reversed relative to the naive reading); the false-skip root cause in one line after a two-command investigation; the corpus measurement with its method's crudeness stated up front; the `-qq` tally suppression caught before I quoted a number I had not seen; citing zero Actions runs from three independent API calls rather than inferring it; and refusing to pool candidate numbers I did not measure. If I have a habit worth using, it is *checking whether the number means what it appears to mean before it enters a report*.

**Context I would need before starting either:** (a) confirmation of my Fresh-Agent ID and that documented-claim work is in scope for the coordinator at all — `docs/**` is not currently release-gated; (b) ownership of `docs/**` and `docs/adr/**` after the candidate lands, since Agent 1 owns the ADR register and I will not edit ADRs; (c) the canonical SHA and node-ID manifest once Agent 1/27 publish them, as input rather than something I re-derive; (d) whether the expected output is a report-only ledger or a protocol other agents must satisfy; (e) which of my two areas the coordinator wants if both overlap with an existing owner.

## 7. Unclear, conflicting or missing information

**7.1 Identifier mapping (blocks correct labelling).** Issue #64 §5 assigns `Fresh-01…Fresh-12` "distinct identifiers" but publishes no mapping from a session to an ID, and the session was addressed as "Agent 9". `Fresh-09` is the natural reading and was unclaimed when I checked (nine onboarding PRs existed, for 01, 02, 04, 05, 06, 08, 10, 11, 12). Risk in both directions: (i) if the intent was the **existing** Agent 9 role — self-improvement / code-evolution, design-only (PRs #28, #47) — then this report is mislabelled and the coordinator should re-file it; (ii) if another agent later claims Fresh-09, the paths here collide. Issue #64 §5 warns that these IDs "do not replace or collide with existing Agent 1–30 roles", but "Agent 9" as an instruction form does exactly that. Suggest the coordinator publish the mapping, or accept a `fresh-agent-<label>` chosen by each session and recorded in one table.

**7.2 The report-commit self-reference has no stated convention.** A report must state its own commit SHA, which cannot be inside the file that commit creates. I adopted: state the SHA of the first commit containing the report, add a docs-only follow-up commit that records it, and disclose that the tip differs from it only in that line (no rewrite, no force-push). An explicit rule would prevent a class of "SHA doesn't match" review churn.

**7.3 The PR base and the session branch are structurally divergent.** Issue #64 requires the PR to target `coordination/30-agent-work-orders-2026-12-05`, but the session branch is assigned off `main`, and the platform forbids creating/pushing other branches. The result: every fresh-agent PR is based two commits behind its own target, and merging any of them is a non-fast-forward unless it goes through a real merge. Since these PRs must stay unmerged, this is harmless today — but it means "PR is green/mergeable" is not a meaningful signal for report PRs, and it silently changes what `git diff` shows a reviewer.

**7.4 The required paths do not exist in the repository.** `docs/coordination/agent-reports/` and `docs/coordination/agent-evidence/` exist on no branch; each fresh agent creates them. There is no schema, template file, or worked example in the repo — only prose in issues. That is why the nine onboarding reports already filed have nine different shapes. Minor, but it costs reviewer time and invites disputes about "required structure".

**7.5 The release gate depends on an actor outside the agent set.** Issue #61 exit criterion 6 (and Issue #45) require a real GitHub Actions run; Agent 27 records that the App token lacks `workflows` permission and cannot create `.github/workflows/ci.yml`; and the candidate branch itself cannot be created by an agent session that may only push its own branch (PR #62 §4). So exit criteria 1 (canonical branch publication) and 6 (a real Actions run) are unreachable by any agent session; both require a maintainer action. Worth stating plainly in the exit criteria so no agent "completes" by claiming what it cannot do.

**7.6 "The 13 named reliability gates" has no manifest.** Agent 19's F19-11 states it and I confirmed there is no manifest in the tree; meanwhile candidates quote 8/8, 18/18 and "13 gates" in different places. "All 13 pass" is unfalsifiable until a node-ID manifest exists, and "13" itself is not traceable to a file. Until then, every "gate count" claim should be treated as descriptive, not verifiable.

**7.7 The architecture document contradicts the project's own evidence rule.** §4.4(c): unpinned suite figure, and a never-executed security test described as a benign platform skip. Not a contradiction inside Arion's code — a contradiction inside its own claim policy. Flagging rather than resolving, as instructed.

**7.8 Stale-characterisation risk in carry-forward text.** `docs/m2-completion-report-2026-08-29.md:93` describes the two skips as "live-provider smoke, symlink platform skip". That phrasing has been copied forward through later reports and into how the suite is discussed, and it is wrong for the second skip. Old reports should not be edited retroactively; but new reports should stop repeating the phrasing.

**7.9 Tooling blocks that cost real time and should be documented once.** (a) `gh issue view <n>` fails on this repository with `GraphQL: Projects (classic) is being deprecated…`; `gh api repos/…/issues/<n> --jq .body` works. (b) `pyproject.toml` sets `addopts = "-q"`, so `pytest -q` runs at `-qq` and **the summary tally line disappears**; two of my runs produced no counts at all before I noticed. (c) The `sandbox` fixture's pre-created `escape.txt` is why a security test skips. These three cost me more time than anything else in this session and would cost every new agent the same.

**7.10 Ambiguity I resolved by choice, not by guessing silently.** "Read-only" vs "run the suite": I ran it (it writes gitignored `arion_data/` and, via `pip install -e .`, `arion.egg-info/`). I disclose this in §1.3 rather than pretending the tree was untouched. If the intended reading is stricter, the work should be done in a throwaway clone.

## 7.11 What I have not claimed

To be explicit, since this is the failure mode the project is guarding against: I did not test any candidate SHA; I did not run GitHub Actions (none exists); I did not verify any other agent's numbers; I did not review the 63 ADRs; I did not measure concurrency, crash-recovery under load, or the model-backed path; and I have proposed no production change. Everything in §4.4 is a local, controlled, reproducible measurement at `77dad38` with its command, environment and exit code recorded beside it.

## 8. Confirmation

I have not modified production code, shared tests, workflows, ADRs or another agent's branch.

Given: `main@77dad38ed05e4992a471f86c205a626e96ab81a0`; working branch `arena/f8e60dac-arion`; base of PR `coordination/30-agent-work-orders-2026-12-05@a4e3fa4b8a6de86d5f56903e54281d2ca54950eb`; report commit `PENDING-COMMIT-2`; PR kept open, unmerged, never force-pushed.

Deliverables:
- this report — `docs/coordination/agent-reports/fresh-agent-09-onboarding.md`
- `docs/coordination/agent-evidence/fresh-agent-09/source-snapshot-and-live-state-2026-12-06.txt`
- `docs/coordination/agent-evidence/fresh-agent-09/full-suite-baseline-2026-12-06.txt`
- `docs/coordination/agent-evidence/fresh-agent-09/f10-environment-controls-2026-12-06.txt`
- `docs/coordination/agent-evidence/fresh-agent-09/false-skip-symlink-2026-12-06.txt`
- `docs/coordination/agent-evidence/fresh-agent-09/doc-claim-ledger-2026-12-06.txt`
- `docs/coordination/agent-evidence/fresh-agent-09/doc_claim_scan.py`
- `docs/coordination/agent-evidence/fresh-agent-09/issue-comment-attempt-2026-12-06.txt`
