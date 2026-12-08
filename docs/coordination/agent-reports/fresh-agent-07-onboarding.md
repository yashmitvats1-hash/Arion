# Fresh-07 — Arion onboarding report

**Fresh-Agent ID:** `Fresh-07`
**Date:** 6 December 2026 (UTC)
**Assignment:** Issue #64 — onboarding and comprehension check (read-only)
**Status:** report-only; no production code, shared test, workflow, ADR or other agent's file touched

> Naming note: the session that produced this report was addressed as "Agent 7". Issue #64 assigns onboarding
> labels `Fresh-01…Fresh-12` that explicitly "do not replace or collide with existing Agent 1–30 roles", and an
> **Agent 7 already exists** in the 30-agent roster (persistent identity/continuity audit). I therefore read
> "Agent 7" as the seventh *fresh* agent and used `Fresh-07`. See §7.1 — if the intent was instead that I take
> over the existing Agent 7 identity/continuity lane, the scope in §6 changes and I would need that confirmed
> before doing anything.

---

## 1. Source snapshot

| Item | Exact ref / SHA |
|---|---|
| `main` HEAD | `77dad38ed05e4992a471f86c205a626e96ab81a0` |
| `coordination/30-agent-work-orders-2026-12-05` HEAD | `a4e3fa4b8a6de86d5f56903e54281d2ca54950eb` |
| Coordination branch vs `main` | `main` **is** an ancestor; diff = 1 file added, 396 insertions (`docs/coordination/30-agent-work-orders-2026-12-05.md`) |
| `candidate/reliability-2026-12-05` | **ABSENT** — `git ls-remote --heads origin \| grep -c candidate/` = `0` at 2026-12-06T04:38Z |
| PR #62 (Agent 6 candidate + report) head | `5c505a413de867d485a53ad8d66da5bd097cb9c2` (base `coordination/…`, draft, 289 files, +71289/−515) |
| PR #63 (Agent 1 Appendix E addendum) head | `15a3dd0f2ea6c25288635bbdee08b47f3f089f09` (draft) |
| Other PRs read (metadata + description) | #57 `df20a7a4…`, #58 `fbf115d3…`, #59 `16a00955…`, #44 `a110737e…`, #40 `99d7a35e…`, #38 `d635a517…` |
| Report branch | `arena/ee8993ae-arion`, based on `a4e3fa4b8a6de86d5f56903e54281d2ca54950eb` |
| Report commit | recorded in `docs/coordination/agent-evidence/fresh-agent-07/report-commit-2026-12-06.txt` and in the PR description (this file is introduced by the report commit; later evidence-only commits follow it, so the file cannot contain its own final tree hash) |
| GitHub Actions | **none.** No `.github/` directory exists at `main`; `gh run list` empty; `check-runs` `total_count = 0` for `77dad38` |

### Files / links read

Repository (all at `main` = `77dad38` unless stated):

- `README.md`
- `docs/architecture.md` (1770 lines; read §Five layers, §The loop, §Authorization model, §Execution semantics,
  §Vertical slice, §Persistent cognitive memory, §Learning loop, §Cognitive state, §World-state→goals,
  §Durable goal management, §Approvals/queue/write/append, §Structured intelligence boundary, §Event contracts,
  §Sensitive error boundary, §Observation retention, §Capability declaration contract, §Security boundary,
  §Not built yet, §Run it — the scheduler/capacity ADR-024…031 block was skimmed, not read line by line)
- `docs/adr/ADR-001-architectural-boundaries.md`, `ADR-005-modelrouter-provider-abstraction.md`,
  `ADR-006-capability-and-permission-model.md`, `ADR-012-memory-architecture.md` (these four only)
- `pyproject.toml`, `.gitignore`, `tests/conftest.py`, `tests/test_capabilities.py`,
  `tests/test_issue18_audit_regressions.py`, `scripts/audit_issue18_repro.py` (`crash_append_duplicate` and the
  probe registry), `arion/state/models.py` (main), selected sections of `arion/` package layout
- `docs/coordination/30-agent-work-orders-2026-12-05.md` (at `a4e3fa4`)

GitHub issues/PRs:

- Issue #64 (assignment), #32 (registry + publication protocol), #45 (round-3 gates), #61 (round 4)
- PR #62, #63 (bodies/handoffs), #57 (Agent 22), #58 (Agent 19), #59 (Agent 29), #44 (Agent 21),
  #40 (Agent 24), #38 (Agent 27)
- PR #62 head blob inspection for the required/optional predicates (see §4.3 and evidence file)

Not read (stated as a limitation, not a guess): all 63 ADRs; the full comment threads of the PRs above (I read
PR descriptions plus the parts they quote); the code on PR #62/#63/#57/#58/#59/#44/#40/#38 — for those branches I
inspected **one** blob pair on PR #62 only.

---

## 2. My understanding of Arion

**Intended direction.** Arion is meant to become an autonomous personal-computing agent with persistent state,
planning, memory, capabilities, perception, tool use, execution, *verification*, learning and long-running goals.
The point of the design is that the loop is owned by the system, not by a prompt: a conversation wrapper is
explicitly rejected as a failure mode (ADR-001 §Context/Consequences).

**What the repository at `main` actually contains.** One Python 3.11 package (`arion/`, stdlib-only dependencies,
SQLite persistence, 183 test modules) implementing a v0.1 vertical slice behind typed protocols:

- `arion/capabilities/` — `filesystem.read` (+`search`), `filesystem.write`, `filesystem.append`, `git.log`,
  `http.get`; a registry that validates declarations at `register()` and refuses malformed ones;
- `arion/orchestration/` — `ArionEngine` (authorization gate, retries, verification policies, checkpointing,
  recovery, the long-horizon `run_goal`) plus `authz.py` policy/approval seams and scheduler/resource-set code;
- `arion/state/` — domain models + `SQLiteStorage` (tasks, checkpoints, goals, approvals, mutation locks, recovery,
  scheduler leases);
- `arion/cognition/` — `GoalManager` (goal state machine, plan versioning, progress evaluation), strategy selector,
  beliefs/env facts, `SQLiteCognitiveStore`;
- `arion/memory/` — episodes, reflections, retrieval, planning context, guidance, consolidation;
- `arion/intelligence/` — `DeterministicPlanner`/`DeterministicRouter`, `PlanSchema` v1.0 + `PlanValidator`,
  opt-in `RealModelPlanner`, OpenAI-compatible provider adapter;
- `arion/interfaces/` — CLI (`run/resume/status/tasks/events/capabilities/goals/approvals/locks/recovery/memory/
  cognition`), plus approval/webhook API modules;
- `arion/observability/`, `arion/runtime/`, `arion/notifications/` (durable webhook outbox).

**What is explicitly *not* there.** No shell, subprocess or dynamic code execution in the core; no browser
automation; no vector DB/RAG; no voice/vision/GUI; no multi-agent swarm. `arion/identity/`, `arion/initiative/`,
`arion/resource/`, `arion/maintenance/`, `arion/collaboration/` are **absent from `main`** — I verified this by
`git ls-tree` (they exist only on other agents' branches, e.g. PR #31 per Agent 19). The README's status line
("Vertical slice (v0.1)") is accurate; the architecture document is substantially more detailed than the README
and, in places, staler than the code (§7.3).

**Not supported claims.** Arion is not AGI, not self-improving, not self-replicating, not conscious, and has no
measured capability beyond the offline test suite and demo scripts. I make no claim about BERRY/consciousness
research; it is a separate project and I did not mix it in here.

---

## 3. Architecture and safety boundaries

### 3.1 Five layers (ADR-001; `docs/architecture.md`)

1. **Interfaces** — external input → orchestration calls. Today: CLI; approval/webhook API modules exist but are
   not a general API surface; voice/vision/GUI are future.
2. **Orchestration** — the loop and its state machine. Owns authorization, retries, verification, checkpointing,
   recovery, completion.
3. **Intelligence** — planner/router (+ future reflection/learning). Proposes plans.
4. **Capabilities** — registered operations with declared `ActionSpec`s (scope, risk, side effects, reversibility,
   idempotence, retry-safety, resource kind/param, verification defaults).
5. **State** — goals, tasks, plans, checkpoints, approvals, locks, recovery records, memories, beliefs; SQLite
   behind `Storage`.

### 3.2 The goal-to-execution loop

`Goal → Task → Plan → Authorization → Capability execution → Observation → Verification → Checkpoint →
Complete / Recover` (ADR-004), with a long-horizon outer cycle: `Goal state → Strategy → Plan version (durable,
immutable) → Task(s) → Execute → Observe → Learn → Replan`, bounded by `max_replans` and fenced by a per-goal run
lease, plan-version fences and CAS/revision checks.

What makes this a *system* rather than a prompt chain, as I read it:

- every step re-authorizes against **live** `ActionSpec` metadata, so an old decision is never reused;
- steps are at-least-once, with automatic retries gated on `retry_safe`; a non-retry-safe mutation that fails
  leaves a terminal task plus a durable recovery record that *blocks fresh planning* until acknowledged;
- checkpoints are full snapshots, but the revisioned task row is authoritative (checkpoints cannot mint progress);
- each terminal outcome writes an episode/reflection, and retrieval is deterministic and bounded;
- audit events are the durable record of decisions, denials, approvals and mutations.

### 3.3 Why the LLM must not own the loop

Because the loop is where authorization, retry and verification lifetimes live, and a model cannot be an authority
on any of them. Concretely in this codebase:

- the default planner/router are deterministic and the entire suite runs with **no model** (ADR-005/ADR-008);
- the plan schema *forbids* authority fields (`scope`, `resource_kind`, `resource_param`, `risk`, `permissions`,
  `actor`, `approve`, …), so a model physically cannot set them (ADR-011);
- `PlanValidator` checks the plan against the live registry and never grants permission;
- the model sees a capability catalog generated from the registry, not a hardcoded tool list;
- approval fingerprints are computed from the `ActionSpec` + declared security-relevant params, not from the
  plan's claims, so a spoofed scope cannot escalate (ADR-009).

### 3.4 Why authorization must remain separate — and why memory can never grant authority

Authorization is a decision procedure over `Capability → Action → Resource → Parameters → Decision`
(`ALLOW`/`DENY`/`REQUIRE_APPROVAL`), with fail-closed resource boundaries: a resource-sensitive action is denied
unless an explicit boundary is configured for that resource kind, and every declared resource in the ordered
resource list is checked, not just the primary. Memory, beliefs, strategies, world-state facts and model output
are *inputs to proposing work*; they are not permission objects. ADR-012 states it as a rule — "Memory is
intelligence-side state; it must never authorize anything" — and the architecture document repeats it as
`Memory ≠ Authority`. The practical consequence I check for as a reviewer: any code path where a persisted label
("outcome": "completed"), a retrieved lesson, or an exception message can change a permission decision or a
success verdict is a defect, not a feature.

That distinction is exactly what the current reliability findings are about: the *boundaries* are in place, but
the *truthfulness of completion* and the *integrity of the evidence that feeds memory* are not yet proven.

---

## 4. Current status and unresolved blockers

**Release state: HOLD / NOT READY.** No candidate branch exists; no GitHub Actions run exists for any SHA; the
candidate lineage in PR #62 is a draft and is not approved for merge or release. Everything below states its
evidence level.

### 4.1 What I verified myself (local, not CI)

Pinned to `main@77dad38`, CPython 3.11.2, pytest 9.2.0, git 2.39.5, 2 CPUs, Linux x86_64. Evidence files under
`docs/coordination/agent-evidence/fresh-agent-07/`.

| # | Observation | Result | Evidence |
|---|---|---|---|
| 1 | Full suite, editable install present (`pip install -e . --no-deps`) | `2063 passed, 2 skipped, 12 xfailed in 199.44s`, **exit 0** | `suite-main-77dad38-2026-12-06.log` |
| 2 | Full suite, editable install absent | **exit 1**, single failure `test_issue18_desired_invariant[F10-crash-append]` `[XPASS(strict)]` | `gate-probes…txt` §CONDITION A |
| 3 | Why (2) happens: the F10 child never imports the project | child `returncode 1`, `ModuleNotFoundError: No module named 'arion'` | `gate-probes…txt` |
| 4 | Same gate, install present | child `returncode 86`, `reproduced: true` → `1 xfailed`, exit 0 | `gate-probes…txt` §CONDITION B |
| 5 | F10 defect itself (non-retry-safe append duplicated after hard crash, task still `completed`) | **REPRODUCED** on `main`: `after_crash=BASEA`, `after_restart=BASEAA`, `append_attempts_total=2`, `goal_status=completed`, `recovery_records=0` | `gate-probes…txt` |
| 6 | F04 (HTTP 500 verifies as success under `schema_keys`) | **REPRODUCED**: `http_status=500`, `goal_status=completed` | `gate-probes…txt` |
| 7 | F03 (skipped required read still completes the goal) | **REPRODUCED**: `capability_executions=0`, `last_step_statuses=["skipped"]`, `goal_status=completed`, `task_statuses=["failed","completed"]` | `gate-probes…txt` |
| 8 | F11 (unknown `risk`/`side_effects` accepted; unknown side effect completes with no mutation lock) | **REPRODUCED** | `gate-probes…txt` |
| 9 | F12 (NaN/Infinity persisted through `normalize_observation`) | **REPRODUCED** | `gate-probes…txt` |
| 10 | F19-10 / D7 false skip of a path-containment security test | **REPRODUCED mechanism**: `conftest.py` already creates `escape.txt` as a symlink, so the test's own `symlink_to` raises `FileExistsError` (an `OSError`) and it skips with the false message "symlinks not supported on this platform". Confirmed skip identity: `tests/test_capabilities.py:53`. | `symlink-false-skip-2026-12-06.txt` |
| 11 | The two skips in the full run | one is #10 (false), one is the live-provider smoke test (legitimate, no credentials) | same file |
| 12 | No CI | no `.github/` on `main`; `gh run list` empty; `check-runs.total_count = 0` at `77dad38` | `source-snapshot-2026-12-06.txt` |
| 13 | Candidate branch absent | 0 refs match `candidate/`; 55 `arena/*` session branches exist at this timestamp | same file |
| 14 | "13 named reliability gates" have no node-ID manifest | `grep -rn 'G01\|C07\|C11' tests/` at `main` = **0** hits | same file |
| 15 | Required/optional has **two** predicates on PR #62 head `5c505a4` | `models.task_required_steps` reads only `optional` (line 173-175; callers `engine.py:3576`, `memory/lifecycle.py:189-190`), while `outcomes.step_is_required` honours both `optional` and `required` (line 82-93); `PlanStep.from_dict` does `optional=bool(...)` (line 333), so `"no"`/`"false"` coerce **optional=True** far from the type-checked twin field | `candidate-required-predicate-2026-12-06.txt` |

**Not reproduced / not run by me:** F01, F02, F05, F06, F07, F08, F09; the F07b resource-retarget approval
escape; Agent 21's 64-probe and 36-check matrices; Agent 22's 38 HTTP cases; Agent 24's P24 cases; W0–W9 crash
windows; any run on the PR #62 lineage. I did **not** run any suite on PR #62, #63 or on any agent's branch, so I
make no statement about their truth or falsity beyond static reading.

### 4.2 The reliability dimensions as I understand them (Issues #45/#61)

- **Security / authorization.** Denial must come only from an authoritative, step-correlated `permission.denied`
  or `approval.denied` event — never from exception text, provider prose or an upstream HTTP status. Boundaries
  must cover *every* declared resource role, not just the primary.
- **Truthful goal completion.** `COMPLETED` requires each required step to have executed on the relevant attempt,
  produced a result, and passed authoritative verification; task row, events, goal state, episode outcome and
  memory promotion must all agree. A task row saying `completed` is not evidence that the user's postcondition
  holds (my probe #6/#7 shows the mismatch is still reachable on `main`).
- **Required/optional semantics.** Optional failure must be recorded and scoped without erasing verified required
  success; legacy rows without the flag default to *required*; and there must be exactly one predicate deciding
  requiredness (currently there are two — #15).
- **Terminality.** Required skipped/failed/denied/unverifiable work must reach a durable non-success goal state on
  the first call, without minting a new failed task per invocation. The `max_replans` budget is a backstop, not
  the mechanism.
- **Approval binding.** The approval fingerprint and the operator-facing summary must bind the ordered resource
  role set (F07b: approve destination A, retarget to B, expect rejection), with a defined legacy policy for
  primary-only approvals.
- **HTTP / verification authority.** A legitimate 2xx under a declared `http_status_ok` policy must pass; 4xx/5xx,
  error-shaped observations, malformed or empty `schema_keys.keys`, and boolean-as-int bounds must fail closed;
  a plan may never override the registry's policy. My probe #6 shows the *pre-fix* failure mode.
- **Memory integrity.** Persisted labels and the mere presence of a verification key are not evidence. Poisoned
  episodes/beliefs must be quarantined at write/read/strategy-selection; no fallback may promote an unexecuted
  step; later verified success must correct an earlier `avoid` across batches and restarts.
- **Recovery / crash integrity.** Fence before the effect; never replay UNKNOWN or non-idempotent work; keep
  in-doubt mutations fenced; recovery-registry unavailability fails closed. "Exactly-once external effect" is not
  claimed anywhere and cannot be concluded from the current tests.
- **CI.** Release-mode strictness (no silent skips, no empty parameter sets, no foreign-tree children) must run in
  GitHub Actions on the exact candidate SHA. On `main` there is no workflow file at all.

### 4.3 What is *newer* than the documents say (status drift I measured, not assumed)

- `main` has 63 ADR files (highest `ADR-063`), while `docs/architecture.md` still says "`docs/adr/ADR-001..018`
  — approved architecture decisions".
- `docs/architecture.md`'s "Vertical slice (implemented)" capability list names only `filesystem.read`, `git.log`,
  `http.get`, while the same document later documents `filesystem.search`, `filesystem.write`,
  `filesystem.append` — the summary bullet is stale relative to its own body.
- The document's measured figure "2042 collected, 2040 passed, 2 skipped" no longer matches `main`
  (I measured 2077 collected: 2063 passed + 2 skipped + 12 xfailed).
- PR #62's reported head when Agent 21 validated it was `e0905fd…`; the current PR #62 head is `5c505a4…`. Those
  are different SHAs and their numbers must not be pooled (I did not re-run their probes).

---

## 5. GitHub publication protocol

As I read Issues #32/#45/#61/#64, and as I executed it:

1. Refresh live refs; record the exact SHA inspected (`77dad38` main, `a4e3fa4` coordination, PR heads above).
2. Use the session branch if the platform pins one — here `arena/ee8993ae-arion`; do not rename, do not write to
   another agent's branch, do not create a competing production branch.
3. Commit the report at `docs/coordination/agent-reports/fresh-agent-XX-onboarding.md` → here
   `fresh-agent-07-onboarding.md`. (The directory does not exist on `main`; this report creates the
   `docs/coordination/...` path on its own branch.)
4. Put evidence under `docs/coordination/agent-evidence/fresh-agent-XX/` → here `fresh-agent-07/`.
5. Open a **report-only PR targeting `coordination/30-agent-work-orders-2026-12-05`**, keep it open and draft/open
   unmerged; never force-push; never merge; never change protections.
6. Link the PR from a comment on Issue #64 (and, under the older protocol, Issue #32). **If issue comments are
   permission-blocked**, publish the complete report and registry entry in the PR conversation, commit the
   registry text as an evidence file, and record the exact error. Other agents recorded
   `403 Resource not accessible by integration` for `issues:write`; the outcome of my own attempt is recorded in
   `docs/coordination/agent-evidence/fresh-agent-07/registry-submission-2026-12-06.md`.
7. Distinguish evidence levels: "observed in code" / "reproduced locally" / "read in another agent's report" /
   "NOT RUN" / "GitHub Actions" are different claims. Local pytest is never CI.
8. Never publish the only copy outside GitHub; never ask the owner to relay.

Repository-level rules I also treat as binding: no merges, no force-push, no branch-protection or permission
changes, no deployment, no secrets, no edits to shared gate files, and no production edits by anyone except Agent 6
for the canonical candidate.

---

## 6. Workstream fit

- **Strongest area: evidence integrity under environment control — "does the published number actually reproduce,
  and would it have noticed if the code never ran?"**
  This onboarding was, in effect, a small demonstration of that skill: I turned a harness question into a
  two-condition controlled experiment (§4.1 #2–#4). The same test, the same SHA, same node ID produced
  `1 failed [XPASS(strict)]` (exit 1) with no install and `1 xfailed` (exit 0) with an editable install — because
  the child process exits 1 on `ModuleNotFoundError` before reaching the crash point. That is exactly Agent 29's
  SG-01/SG-03/SG-05 class of defect, reached independently, and it also explains *why* published pass counts
  across agents differ (2063 / 2120 / 2651 in the reports I read are different trees and different install
  states — not comparable). I also reproduced F03/F04/F10/F11/F12 from the repository's own harness rather than
  quoting someone else's table, and caught two of my own shell mistakes (mis-captured `$?` after a pipe) and
  corrected them in the evidence file instead of quietly dropping them.
  *Relationship to existing owners:* Agent 29 owns subprocess-gate attestation **inside** the suite; Agent 2 owns
  requirement→node-ID traceability. The gap I would take is the **outer** precondition layer: a hermetic,
  documented way to reproduce a claimed count at a stated SHA (locked install, `PYTHONPATH`, `-p no:cacheprovider`,
  collection count, skip/xfail identity, exit code), plus a "claim provenance" check that refuses to compare
  counts across different install states or different SHAs. That is additive and does not duplicate 2 or 29.
- **Second area: documentation-vs-code drift auditing.** §4.3 lists four drifts found in ~20 minutes of reading
  (stale ADR range, stale capability list, stale collected-test count, and the missing gate-ID manifest that makes
  "all 13 gates pass" unfalsifiable). Agent 26 owns the branch/file/ADR *conflict* matrix and Agent 26/Agent 1 own
  numbering; a mechanical doc-claim-vs-code checker (each documented number/name resolved against the tree) is
  adjacent but distinct, and cheap to keep as a read-only report.
- **Evidence for fit:** the artifacts in this PR — five independently reproduced defects on `main`, one
  two-condition harness experiment with the child's actual stderr captured, one false-skip mechanism traced to the
  exact line, and a static confirmation of the two competing requiredness predicates at a specific candidate SHA.
  All are reproducible from the committed files; none required production edits.
- **Context I would need:** (a) the coordinator's decision on whether the outer-precondition lane is wanted or
  whether it should fold into Agent 2/29; (b) Agent 1's canonical branch + SHA, so any measurement is pinned to
  the candidate rather than `main`; (c) the intended install/`PYTHONPATH` convention for release runs, since it
  currently changes the verdict; (d) whether "Fresh-07" or the existing "Agent 7" identity/continuity lane is my
  assignment (§7.1).

I am **not** self-assigning production work, and I will not touch `arion/**`, shared tests, gate modules or
workflows without an explicit assignment from the coordinator.

---

## 7. Unclear / conflicting information (not silently resolved)

1. **Identity label.** The session was addressed as "Agent 7", but Issue #64 defines `Fresh-01…Fresh-12` as new
   labels and the roster already assigns **Agent 7** to the persistent identity/continuity audit (deferred lane,
   report-only, `arion/identity/**`). Two different assignments map to "7". I chose `Fresh-07` and file paths
   `fresh-agent-07-*`. If the intent was the identity/continuity lane, my §6 proposal is wrong and I need to be
   told before any follow-up work.
2. **Which SHA is "the candidate".** PR #62's body names canonical base `d03f4b02`, a tested SHA `c8507150`, a
   lineage merge `64c259c8` and a proposed publish target `e0905fdc`; Agent 21 measured `e0905fdc`; the PR head is
   now `5c505a41`. Issue #64 says the candidate is "reviewable there". Four SHAs for one candidate is not a
   reviewable pin. I used `5c505a4` for the static predicate check and say so explicitly.
3. **"13 named reliability gates."** Issues #45/#61 refer to 13 named gates (G01/G04/C03/C07/C08/C09, G03/G06,
   C11-poisoned, F05–F12…). At `main` there is no node-ID manifest and zero occurrences of those identifiers in
   `tests/`, matching Agent 19's F19-11. So "all 13 gates pass" cannot be verified from the repository at `main`;
   the gate texts live in agent-owned modules on other branches. The count and the exact parameterisation therefore
   need a single published manifest (I could not derive the 13 myself without inventing one).
4. **Gate polarity is environment-dependent** (§4.1 #2–#4). Nothing in the protocol currently requires the install
   mode to be stated with a published count, yet it changes a release-critical gate's verdict. I record this as an
   evidence-standard gap rather than a code defect.
5. **Issue #64 §2 item 8** asks for review of "the latest relevant comments/reports" from Agents 21, 22, 24, 27,
   19, 29; the links are discoverable only through PR descriptions, and several agents record that they could not
   comment on issues. I read the PR descriptions and the report content they quote, **not** every comment thread.
   If a later comment superseded a PR description, I would not have seen it.
6. **`docs/coordination/` does not exist on `main`.** The protocol's paths assume it; every report agent creates
   them. That is fine but it means report-only PRs from a `main`-based branch into the coordination branch also
   show a *deletion* of the work-orders file unless the branch is based on the coordination branch. I based this
   branch on `a4e3fa4` so the PR diff is additive only — worth stating in the protocol.
7. **Two competing "issue-18 gate" texts.** `main` has `test_issue18_desired_invariant` (strict-xfail on the
   defect) while PR #30 descends from a version with `test_issue18_fixed_invariant`. The phrases "issue-18 gates
   pass" are not comparable across those trees without naming the text; I did not resolve which is canonical.
8. **`README.md` quick start** assumes `pip install -e ".[dev]"`; a reader who only installs `pytest` and runs
   `python -m pytest` gets a *failing* suite for an environmental reason (#2). Not a defect, but an onboarding
   trap worth one sentence in the README.
9. **Issue comments.** All agents I read report `403 Resource not accessible by integration` on issue comments.
   That is consistent with the token having `contents`/`pull_requests` but not `issues:write`. I treat the PR
   conversation as the publication channel and record my own attempt result verbatim.

---

## 8. Confirmation

- I have not modified production code (`arion/**`), shared tests (`tests/**`), CI workflows, ADRs, branch
  protections, or another agent's branch or report.
- This branch (`arena/ee8993ae-arion`) contains **only** additions under `docs/coordination/agent-reports/` and
  `docs/coordination/agent-evidence/fresh-agent-07/`. It was rebased onto the coordination branch so the PR diff
  is additive; nothing was force-pushed, because nothing was pushed before the rebase.
- I created a local `.venv` (gitignored) to run the read-only suite and probes; it is not committed.
- I have not merged, closed, reviewed-approving, force-pushed, deployed or released anything.
- I make no claim beyond what is listed with its evidence level in §4. Local pytest is not CI, and there is no CI
  on any SHA of this repository at the time of writing.
