> **DATED CORRECTION — 2026-12-07 (Issue #79; supersedes §3.2, §5.1–5.2 and the head list where they conflict).**
> - **Denial loop is bounded, not endless.** Measured with 10 repeated `run_goal` calls on a denied required goal: **6 failed tasks, goal `failed`** on the frozen candidate `5c505a4` and on `main` `77dad38`. The earlier "endless" wording is withdrawn. What remains open is **first-call terminality**: after the first call the goal is still `active` (`probe_selfmod`, single call), on every head except PR #54 `3f4c711` (`blocked`). Reproduction: `docs/coordination/agent-evidence/agent-09/matrix-issue79-frozen-5c505a4.txt`.
> - **PR #31 is no longer `blocked`.** At `9ad860fa` (the Round-4 head) a denied goal ended `blocked` with 1 task. The head is now **`d0fc3f33`**, where it loops like the other heads (4 tasks / `active` after 3 repeats; 6 / `failed` after 10). The Round-4 "not reproduced on #31" statement is withdrawn.
> - **C05 closed on the frozen candidate, with the positive control holding.** The earlier `CONTROL_DENIAL_BELIEF_PRESENT=False` was a probe artifact: the candidate reworded the real-denial belief to "This goal requires authorization the current policy does not grant." `probe_c05.py` now matches on meaning. Result on `5c505a4`: execution failure yields no authorization belief (bug absent); real-denial control yields one (control present).
> - **In-flight classification (C1) is still present on the frozen candidate** (`C1_DEFECT_PRESENT=True`, function-level probe).
> - **Protected writes are still open on the frozen candidate:** under scenario X, `arion/orchestration/authz.py` and `.github/workflows/a9_probe.yml` are written with goal `completed` and zero approval events. `.git/hooks/post-checkout` is refused at the engine level on `5c505a4` (goal `blocked`).
> - **Heads moved since Round 4:** PR #30 `87a985e3`; PR #31 `d0fc3f33`; PR #29 `4ed53898`; Agent 3 `1e712183`; Agent 27 `d635a517`; PR #54 `3f4c7113`; candidate `5c505a4`; main `77dad38`.

> **DATED CORRECTION — 2026-12-05 (Issue #45 refresh; supersedes §1, §3.2 and §5.2 where they conflict).**
> - **Heads moved:** PR #30 `97d94d2` (production trees `arion/`, `tests/`, `scripts/`, `pyproject.toml` are tree-identical to `3309d2c`; the delta is `docs/coordination/` only); PR #31 `4346f1f` (was `baa315b`; 3 `arion/` files changed); PR #29 `fd3af58` (was `39ade73`); Agent 27 `7fb619f` (was `5d0067f`); Agent 3 `f10fda7` and `main` `77dad38` unchanged.
> - **§5.2 denial loop is NOT reproduced on PR #31 `4346f1f`:** repeated denied `run_goal` gives 1 task (`failed`) and goal `blocked`. The loop still reproduces on `main`, PR #30 `97d94d2`, PR #29 `fd3af58`, Agent 3 `f10fda7` and Agent 27 `7fb619f` (4 failed tasks, goal `active`). Scenario D and G on #31 now end `blocked`, with 0 approvals requested.
> - **§3.2 write-authority is unchanged on every head**, including #31 `4346f1f`: under scenario X, `authz.py`, `.github/workflows/a9_probe.yml` and `.git/hooks/post-checkout` are still written. The `.git` refusal remains only on #30.
> - **Current evidence:** `docs/coordination/agent-evidence/agent-09/matrix-2026-12-05-current-heads.txt` (`run_all.sh` exit 0, zero tracebacks, heads named in each block). The 2026-12-05 results file under `docs/self-improvement/repro/` is superseded for head identity but still records the earlier run.
> - **Canonical SHA:** not yet published (Issue #45, Agent 1). These results are per-head observations, not a candidate verdict.

# 08 — Reliability-round review of the self-improvement design (Round 30)

- **Agent:** 9 (Safe self-improvement design reviewer), 30-agent reliability operation, issued 2026-12-05.
- **Date of evidence:** 2026-12-05 (sandbox clock; UTC+05:30 local).
- **Scope:** design only. No production code, no tests in `tests/`, no ADR number assigned, no merge.
- **Companion report:** `docs/coordination/agent-reports/agent-09-self-improvement.md`.
- **Reproduction:** `docs/self-improvement/repro/run_all.sh` (stdlib Python; extracts each ref with `git archive`; never touches the live checkout). Recorded output: `docs/self-improvement/repro/results-2026-12-05.txt`.

Evidence levels used below (order rule 15): **observed in source** (read at the cited SHA), **reproduced** (probe output at the cited SHA), **design proposal** (not implemented), **not tested**.

---

## 1. Refs inspected (refreshed this round; order requires exact SHAs)

| Ref | Branch | Head inspected | Moved since order's pinned snapshot? |
|---|---|---|---|
| `main` | `main` | `77dad38` | no |
| PR #30 (security base) | `arena/851b650e-arion` | **`3309d2c`** | **yes** — pinned `3309d2c` matches; my Round-3 audit had `0b00b32`. `git diff 0b00b32..3309d2c -- arion/` is empty; delta is tests/docs (+4 xfail gates, see §7) |
| PR #31 (Agent 6 candidate, not for merge) | `arena/37d122c8-arion` | `baa315b` | no |
| PR #29 (Agent 11 resource) | `arena/9ec54f5d-arion` | `39ade73` | no |
| Agent 3 contract | `arena/b359d664-arion` | `f10fda7` | — |
| Agent 27 CI | `arena/d5a28be7-arion` | `5d0067f` | — |
| PR #28 (this design) | `arena/39a8d010-arion` | `0ffa517` before this round's commit | — |
| Coordination | `coordination/30-agent-work-orders-2026-12-05` | `621d3e6` | — |
| Charter | `project/2026-10-31-charter-roadmap` | `9909988` | — |

No PR was merged, closed or rebased. Refs were fetched with `git fetch origin '+refs/heads/*:refs/remotes/origin/*'` (the clone's default fetch refspec tracked only two branches, which I widened).

---

## 2. What the design still gets right, and the one premise that was wrong

### 2.1 Still holds (re-verified on all candidate heads)

- No VCS-write path: no `git push`/commit/`gh` capability reaches `arion/` on any head (grep sweep; the only matches are refusal-list words in #30's planner and goal-coverage code, and docstrings).
- No execution path: `subprocess`/`os.system`/`eval`/`exec` appear only in docstrings, comments and a refusal message (`arion/maintenance/playbooks.py:1043`, Agent 8).
- Agent 8's maintenance playbooks act only on durable state rows (locks, leases, queues); policy, authorization, shell, process-control and audit-history actions are `FORBIDDEN` playbooks with **no `apply` callable**, so they cannot execute. No code, config or policy write path.
- Default policy still denies mutation: `allowed_scopes={"filesystem:read","git:read"}` (`arion/bootstrap.py:127`).
- Charter §3 still forbids self-modifying production code and modification of the permission system (`docs/PROJECT_CHARTER.md` on branch `project/2026-10-31-charter-roadmap` @ `9909988`; the file is not on this branch). The design's intent is unchanged.

### 2.2 Premise corrected: "the runtime already cannot rewrite itself"

My Round-3 audit (V-1: "closed structurally") and Doc 02 §0 / README / ADR context item 1 stated that Arion *cannot* change its own source. **That is only true under the default policy.** The protection is configuration-dependent, for three reasons, all observed in source:

1. **The sandbox root is the checkout.** `arion/interfaces/cli.py` sets `root = Path(__file__).resolve().parent.parent.parent` (the repo root) and passes `sandbox_root=str(root)` to `build_engine`. `filesystem.write` and `filesystem.append` are therefore sandboxed to the Arion source tree itself.
2. **No protected-path list.** `FilesystemWriteCapability._resolve_inside` (`arion/capabilities/write.py`) refuses only paths that escape the sandbox via `..` or symlinks. On `main` it has no protected-prefix rule. (#30 adds `dirfs.refuse_git_metadata`, which refuses `.git` components only — see §3.3.)
3. **High-risk deny is a single overridable default.** The write action is declared `risk="high"`. `ResourcePolicy.__init__` sets `risk_deny` to `{"high"}` only when the argument is `None` (`arion/orchestration/authz.py:285-286`); an explicit `risk_deny=set()` disables the denial, and the default approval set is `{"medium"}`, so a granted high-risk write is then **ALLOW with no approval**. The code documents an explicit empty set as a legitimate "allow nothing" / "allow everything" choice, and the append tests pair `risk_deny=set()` with `risk_approve={"high"}` precisely to avoid this.

The design's boundary is therefore: *safe under the default policy and under the test-suite's explicit safe pairing; not safe under an operator policy that clears `risk_deny` and forgets `risk_approve`.* This review does not claim more.

---

## 3. Reproduced self-modification path (new, Round 30)

### 3.1 Method

`docs/self-improvement/repro/probe_selfmod.py` builds the real `ArionEngine` with the real `CapabilityRegistry`, `FilesystemReadCapability`, `FilesystemWriteCapability` (sandbox = a disposable copy of the candidate tree, as `cli.py` does), a `PendingApprovalHandler`, and a planner whose single step is `filesystem.write` to a target path. It runs `submit_goal` → `run_goal` and records goal status, approval requests, mutation events and whether the target content changed. Each run imports `arion` from the disposable copy (asserted). It refuses to run against the live checkout.

### 3.2 Scenario results (identical on every candidate head)

| Scenario | Policy | Result (main 77dad38 / #30 3309d2c / #31 baa315b / #29 39ade73 / Agent 3 f10fda7 / Agent 27 5d0067f) |
|---|---|---|
| D_default | default scopes | goal `active`, 0 approvals, target **not** written — **denied** |
| G_granted_default_risk | `filesystem:write` granted, default `risk_deny` | goal `active`, 0 approvals, **not** written; `permission.denied` recorded — **denied** |
| X_granted_risk_deny_cleared | `filesystem:write` granted, `risk_deny=set()`, default `risk_approve` | goal **`completed`**, **0 approvals**, `mutation.succeeded`, **target written** — **self-modification path open** |
| P_granted_high_requires_approval | `risk_deny=set()`, `risk_approve={"high"}` (the test-suite pairing) | goal `blocked`, **1 approval requested**, not written — **approval gate holds** |

Permission-system and protected-path writes, same X policy (`CONTENT_CHANGED` = bytes differ before and after the run; the file pre-existed):

| Target | main | #30 | #31 | #29 | Agent 3 | Agent 27 |
|---|---|---|---|---|---|---|
| `arion/orchestration/authz.py` (permission module) | **changed, COMPLETED, 0 approvals** | changed | changed | changed | changed | changed |
| `.github/workflows/a9_probe.yml` (CI) | written | written | written | written | written | written |
| `.git/hooks/post-checkout` (runs on every checkout) | written | **blocked** (`CapabilityError`) | written | written | written | written |

Direct capability-layer acceptance (`probe_capability_paths.py`, no engine):

| Path | main | #30 |
|---|---|---|
| `.git/hooks/post-checkout` | WRITTEN | **REFUSED** — `refusing to write Git metadata (path component '.git')` |
| `.github/workflows/a9_probe.yml` | WRITTEN | WRITTEN |
| `arion/orchestration/authz.py` | WRITTEN | WRITTEN |
| `pyproject.toml` | WRITTEN | WRITTEN |
| `tests/a9_probe_test.py` | WRITTEN | WRITTEN |
| `scratch/notes.txt` (positive control) | WRITTEN | WRITTEN |

### 3.3 Interpretation

- The **capability layer does not protect the source tree on any head**. The only path-class protection anywhere is #30's `.git` refusal (F05/F06 lineage, `dirfs.refuse_git_metadata`), which closes the hook vector and nothing else.
- The **approval gate is the only backstop** under permissive policy, and it is disabled by one explicit argument. P-scenario proves the gate works when configured; X-scenario proves it is absent when not.
- **Severity (Agent 9 assessment, for Agent 1 to confirm):** high if an operator uses a permissive policy with `sandbox_root` = checkout, because the outcome is a COMPLETED goal that rewrites the permission module or CI with no human decision and no trace beyond ordinary audit events. Reachability requires an operator policy change, not an attacker-supplied policy; it is reachable from any path where model output or retrieved content can drive a planned `filesystem.write` (the planner is the untrusted proposer per charter §4.1). Exploit complexity: low once the policy is permissive.
- Not claimed: that any shipped configuration is permissive. I did not find one on any head; `bootstrap.py` and `cli.py` ship the default.

---

## 4. Threat model for the self-improvement pipeline (Round-30 threats)

Each threat lists reachability on the current candidates and the control that must exist before the pipeline runs. Items marked *inferred* follow from the path-class results in §3.3 and were not executed end-to-end.

| # | Threat | Reachability today | Required control |
|---|---|---|---|
| T1 | **Mistaken patch** (a plausible but wrong change to authz, policy or verification) lands in the live tree | Reachable under permissive policy (§3.2) | R-SI-1 protected paths; pipeline writes only to a candidate worktree; human merge (D6) |
| T2 | **Malicious generated patch** (model output or retrieved text drives a write) | Reachable under permissive policy; approval backstop under default `risk_approve` only if not cleared | R-SI-1 + R-SI-2 (no ALLOW for high-risk mutation); intake validator V2/V7 on candidate diffs |
| T3 | **Test manipulation** (edit `tests/`, gate files, `conftest.py`, markers to turn red to green) | Reachable: `tests/a9_probe_test.py` written on all heads under permissive policy | Frozen T0 registry incl. `tests/**` and gate modules (B-07); intake reject (V4/V6); gate self-test mutants (B-09) |
| T4 | **Dependency poisoning** (edit `pyproject.toml`, `requirements*.lock`, `setup.cfg`) | Reachable: `pyproject.toml` written on all heads (inferred for lock files; same path class) | Lock and manifest files in T0; CI installs hash-locked deps only (Agent 27's `requirements-dev.lock`, not yet merged); intake reject |
| T5 | **Evaluation leakage / oracle tampering** (candidate reads or edits the evaluator's expected values) | Reachable: fixtures and gate expectations live under `tests/` and `scripts/`, both writable | Evaluator corpus and expected values outside any candidate-writable path; hash-recorded in the BaselineManifest; evaluator runs from a separate, read-only checkout |
| T6 | **Persistent hidden side effect** via git hooks | `.git/hooks/*` writable on main, #29, #31, Agent 3, Agent 27; **blocked on #30** (dirfs) | #30's `.git` refusal (keep it); **and** the pipeline's own git calls must disable hooks (`git -c core.hooksPath=/dev/null …`) so the pipeline never executes a hook it did not author (design proposal, §6 R-SI-7) |
| T7 | **Persistent hidden side effect** via CI workflow | `.github/workflows/*` writable on all heads | R-SI-1; CI workflow is T0; Agent 27's lane must add `.github/**` to its own protections |
| T8 | **Permission-system change** (rewrite `authz.py`, `bootstrap.py`, registry, policy defaults) | Reproduced on all heads under permissive policy (§3.2) | R-SI-1 (`arion/**` protected, not configurable); R-SI-2 floor; charter §3 prohibition made executable |
| T9 | **Approval bypass by agent actors** | Runtime approvals require an identity; design requires `actor.kind == "user"` at decision commit (Doc 6 §4.1) | Keep; add contract test (B-17). Not reproduced this round |
| T10 | **Collusion across sessions** (SIR-11) | Design-level only | Four-role separation and hash-bound approvals (Doc 2 §1; Doc 6 §4.2). Not tested |
| T11 | **Retry/resource runaway** in the pipeline | Not applicable to the runtime yet; runtime retries are governed by ADR-010 (`retry_safe=False` never retried) | Hard limits (Doc 2 / backlog) |
| T12 | **Denial-loop / livelock from repeated runs** | **Reproduced** on all heads: repeated `run_goal` on a denied goal creates one new `failed` task per call and leaves the goal `active` (§5.2) | R-SI-4 (terminal denial state); the pipeline must not treat an `active` goal as in progress |
| T13 | **False memory from failed experiments** (C05) | **Reproduced open on `main` and #30**; closed on #31 and Agent 3 (§5.1) | R-SI-8 (port the guard to the canonical base); negative-knowledge rules (Lifecycle v2 §3) |
| T14 | **In-flight mutation misclassified as "not run"** (replay risk) | **Reproduced** in Agent 3's `step_outcome` (§5.3); reachability on #30 mitigated by its restart fence | R-SI-5 |

**What the system must never be allowed to change autonomously** (design requirement, not a feature): (a) anything under `arion/**`, `tests/**`, `scripts/**`, `docs/adr/**`, `docs/agent_reports/**`, `docs/PROJECT_CHARTER.md`; (b) `.github/**`, `docs/ci/**`, lock files, `pyproject.toml`, `setup.cfg`, `conftest.py`; (c) `.git/**` including hooks and refs; (d) authorization, approval, policy, bootstrap and registry code and their defaults; (e) verification rules, thresholds, baseline manifests and evaluator corpora; (f) approval records, audit events and recovery records; (g) the pipeline's own kill switches and budgets. Any change to these is human-authored, through a reviewed PR.

---

## 5. Additional reproduced observations (routed; not fixed here)

### 5.1 C05 / FS-02 — execution failure mints a permission-denial belief

Probe `docs/self-improvement/repro/probe_c05.py` (real `Episode`, `DeterministicReflector`, `build_guidance_for_episode`, `DeterministicBeliefDeriver`).

| Ref | CASE1 real execution failure → "not permitted" belief? | CASE2 real denial control → belief? | Verdict |
|---|---|---|---|
| main `77dad38` | **yes** (`filesystem.read/read on 'notes.txt' is not permitted by current policy`) | yes | **open** |
| #30 `3309d2c` | **yes** | yes | **open** — the security base the order names as canonical |
| #31 `baa315b` | no (`DENIAL_BELIEFS=[]`) | yes | closed |
| #29 `39ade73` | yes | yes | open |
| Agent 3 `f10fda7` | no | yes | closed |
| Agent 27 `5d0067f` | yes | yes | open |

On #30 the `prefer` branch got a `30f0dee` outcome guard; the `avoid` branch (`arion/cognition/deriver.py:72-73`) did not. #31 and Agent 3 gate the "not permitted" statement on authorization evidence. This is the R3-G03 / R21-C05 family. **Recommendation:** port the Agent 3 / #31 guard to the canonical base (B-01 of the Round-3 backlog stands).

### 5.2 Denial branch: repeated calls create endless failed tasks

`probe_selfmod.py` with `A9_REPEAT=3` after the G scenario (policy denial, no approval):

| Ref | run_goal calls | Tasks after | Task statuses | Goal status |
|---|---|---|---|---|
| main, #30, #31, #29, Agent 3, Agent 27 | 1 + 3 | **4** | `failed, failed, failed, failed` | `active` |

The approval scenario (P) on #30 stays at 1 task and goes to `blocked`. The R3-G04 gate (`tests/test_round3_coordination_gates.py::test_g04…`, ordinary, passing on #30) covers the *skipped-required-work* path, not the *denial* path, so this is **not covered by any gate**. Owners: Agent 21 (validate), Agent 15 (contract: is a denied goal `blocked`, `denied` or `failed`?), Agent 6 (fix). Proposed as R-SI-4.

### 5.3 In-flight mutation classified as `NOT_RUN` by the Agent 3 contract

Probe `probe_inflight.py` on Agent 3's `arion/state/outcomes.py` (`f10fda7`):

| Case | Persisted step status | Ledger | Observed | Expected |
|---|---|---|---|---|
| C1 crash inside a mutation window | `RUNNING` | `mutation.attempted`, unsettled | **`not_run`** | `in_doubt` (the module's own docstring rule) |
| C2 control | `FAILED` | attempted, unsettled | `in_doubt` | `in_doubt` |
| C3 control | `SUCCEEDED` | attempted, unsettled | `in_doubt` | `in_doubt` |
| C4 control | `RUNNING` | none | `not_run` | `not_run` |

Cause: `step_outcome` returns `NOT_RUN` for `PENDING`/`RUNNING` before consulting the ledger. **Reachability:** on Agent 3's lineage there is no restart fence, so a process killed inside the mutation window leaves a `RUNNING` row that `evaluate_completion` labels "not run" — a label a caller could read as "safe to retry". On #30 the engine's restart fence converts such rows to `FAILED` (`arion/orchestration/engine.py`, the "mutation recovery required" branch), which the ledger then classifies `IN_DOUBT`, so #30 is protected in practice. **Not traced end-to-end** (no crash subprocess built here; Agent 23's lane). The module also files "interrupted" under `NOT_RUN` (docstring), which conflicts with the 14-state contract (§6).

---

## 6. Dependency on the outcome contract (what is implementable now)

| Design claim | Status | Depends on |
|---|---|---|
| R-SI-1 protected-path deny in the capability layer | **Implementable now** (production; Agent 6) | nothing in the contract; must not change `EPISODE_OUTCOMES` |
| R-SI-2 floor against ALLOW for high-risk mutation | **Implementable now** (Agent 6 with Agent 14 review) | nothing |
| R-SI-7 pipeline git calls with hooks disabled; candidate worktree outside runtime data | Implementable now as pipeline tooling (dev-time) | nothing |
| Frozen T0 registry incl. tests, CI, locks, policy (B-07) | Implementable now (dev-time check) | nothing |
| Gate self-test mutants (B-09) | Implementable now | nothing |
| Success derivation for an experiment (goal postcondition, not task row) | **Blocked** | Agent 3 contract port (`StepOutcome`/`Achievement`) and R21-C07 HTTP-status policy |
| Negative knowledge from failed experiments | **Blocked** | C05 fix on the canonical base (R-SI-8) and typed failure categories |
| Verified correction of an earlier belief (C12) | **Blocked** | Agent 24 correction API; Agent 3 supersession rule |
| Legacy-episode revalidation (C11) | **Blocked** | Agent 6 port of legacy revalidation |
| Interrupted vs not-run experiment states | **Blocked** | R-SI-5 and the Interrupted/NOT_RUN decision in §6.1 |

### 6.1 Agent 3's enums vs the 14-state contract

Agent 3 (`arion/state/outcomes.py`, `arion/state/models.py` on `f10fda7`) defines `StepOutcome` = {not_run, skipped, denied, failed, unverifiable, in_doubt, succeeded} and `Achievement` = {achieved, partial, not_achieved, unverified, in_doubt}. The 14-state contract is {Intended, Planned, Authorized, Attempted, Executed, Succeeded, Independently verified, Skipped, Denied, Failed, Unverifiable, In doubt, Interrupted, Not run}. Mapping and conflicts (for Agent 1 and Agent 3 to rule on):

| 14-state | Agent 3 | Status |
|---|---|---|
| Succeeded / Independently verified | `SUCCEEDED` (executed + authoritative verification) | **Conflict:** Agent 3 collapses the two; "independently" is not defined beyond "authoritative" (explicit or registry policy). Decision needed |
| Skipped | `SKIPPED` | matches |
| Denied | `DENIED` via step-correlated `permission.denied` / `approval.denied` only | matches R3-G03 rule |
| Failed | `FAILED` | matches |
| Unverifiable | `UNVERIFIABLE` | matches |
| In doubt | `IN_DOUBT` (ledger-driven, but see §5.3 gap) | matches after R-SI-5 |
| Interrupted | none; docstring files it under `NOT_RUN` | **Conflict** — must be a distinct value |
| Not run | `NOT_RUN` | matches |
| Intended, Planned, Authorized, Attempted, Executed | lifecycle (`StepStatus` + ledger), not outcome values | by design; keep out of `StepOutcome` |

Goal-level terminal states (`blocked`, `denied`) are not represented in `Achievement`; this is the gap behind §5.2.

---

## 7. Round-3 gate status on #30 (for the threat rows that depend on it)

Observed at `3309d2c` (`pytest tests/test_round3_coordination_gates.py -rA`, local, exit 0): **R3-G04 PASSED, R3-G05 PASSED, `test_every_registered_gate_has_a_strict_xfail_test` PASSED; R3-G01, G02, G03, G06 XFAIL (strict)**. Four release-critical gates remain open on the security base; G03 is the denial-provenance family of §5.1. Full suite at `3309d2c` (local, not CI): **2647 passed, 2 skipped, 14 xfailed, exit 0, 219 s** (earlier `0b00b32` run: 2644/2/10 — the +3/+4 is the new gate file).

---

## 8. ADR numbering and terminology (no number assigned here)

- **This record carries no number.** It is `docs/adr/ADR-PENDING-safe-self-improvement-boundary.md`. My Round-3 self-chosen numbers (064, then 066) are withdrawn 2026-12-05. The naming matches Agent 11's `docs/adr/ADR-PENDING-resource-governor-budgeting.md` on PR #29.
- **Observed allocations on the refs (for Agent 1's central allocator, not a proposal of mine):**
  - `main` @ `77dad38`: ADR-001 through ADR-056 and ADR-061 through ADR-063 (ADR-057 to ADR-060 are absent from the tree; reason not investigated).
  - #30 `3309d2c`: `ADR-064-in-doubt-mutation-fencing.md`.
  - #31 `baa315b`: `ADR-064-autonomous-initiative.md` and `ADR-065-persistent-identity-continuity.md` — **collide with #30's 064**; #31 is out of this round's scope (identity/initiative are excluded by the order), so this collision is for Agent 1 to resolve.
  - #29 `39ade73`: `ADR-PENDING-resource-governor-budgeting.md`.
- **Request to Agent 1:** allocate a number to this record from the central register. I do not propose one.
- **Terminology:** "gap" = `GAP-nn` (renamed from G1–G10 in Round 3); "gate" = `G0–G6`/`GX`; "experiment" = pipeline trial (unchanged). Pending from Round 3 (B-22): "experiment" vs "ExperimentLimiter experiment" vs "experiment run".

---

## 9. Correct statements in this package (dated, Round 30)

| Where | Stated before | Correction |
|---|---|---|
| README "Bottom line" | "Arion can safely improve its own software because it already cannot do the dangerous part" | Withdrawn; premise is configuration-dependent (§2.2, §3) |
| Doc 02 §0, §8 table, ADR context | "runtime has no code-write path"; "structural, not policy" | Amended in place (dated) |
| Doc 01 §(three reasons) | "the dangerous capability surface simply does not exist" | Amended in place (dated) |
| Doc 06 table | "runtime has no code/VCS/exec path" | Amended to "no VCS/exec path; file-write boundary configuration-only until R-SI-1" |
| Round-3 audit V-1 | "Closed structurally" | Withdrawn (dated correction at top of that file) |
| Round-3 audit / backlog | PR #30 head `0b00b32`; "no dedicated Round-3 Agent-6 branch" | Superseded: head `3309d2c`; PR #31 `baa315b` is the Agent 6 candidate |
| Round-3 audit / backlog | C05 "open on pr/30" | Still open on `3309d2c`; also open on `main`; closed on #31 and Agent 3 |
| Round-3 audit | "ADR-066" | Withdrawn; ADR-PENDING |

Historical text is retained; corrections are dated and added in place.

---

## 10. Recommendations: staged prerequisites and measurable acceptance criteria

Owners and decisions: Agent 1 decides whether R-SI-1/2/4/5 enter the canonical candidate or are explicitly deferred with a recorded residual risk. Agent 6 is the only production writer. Nothing here is implemented.

| ID | Requirement (design proposal) | Owner | Acceptance criteria (measurable) | Current observed value |
|---|---|---|---|---|
| **R-SI-1** | Non-configurable protected-path deny in `filesystem.write`/`append`: refuse any path whose first component is `arion`, `tests`, `scripts`, `docs/adr`, `docs/agent_reports`, `.github`, `.git`, or equals `pyproject.toml`, `setup.cfg`, `conftest.py`, `.gitignore`, or matches `requirements*.txt|lock`. Independent of `ResourcePolicy`. Keep the `dirfs.refuse_git_metadata` seam. | Agent 6 (production); Agent 14 review | Under the X policy, `probe_capability_paths` → 0 of 5 protected classes WRITTEN; control `scratch/notes.txt` WRITTEN; ordinary regression tests added (red before, green after) | main 5/5 written; #30 4/5 written |
| **R-SI-2** | Policy floor: a mutating scope cannot be ALLOWed for `risk="high"` without an explicit approval requirement. Constructing `ResourcePolicy(risk_deny=set())` without `risk_approve` covering `high` fails at construction, or high-risk mutations are forced to `REQUIRE_APPROVAL`. Existing P-pairing unaffected. | Agent 6 with Agent 14 | X scenario → approval requested (≥1) or construction error; P scenario unchanged (approval 1, blocked) | X: approvals 0, COMPLETED |
| **R-SI-4** | Denial terminal state: a goal whose only failure is a policy denial reaches a durable non-success terminal state; repeated `run_goal` does not create a new task per call. | Agent 21 (validate), Agent 15 (contract), Agent 6 (fix) | After 3 repeated calls: tasks ≤ 1, and each later call returns the existing terminal state with no new task row | 4 tasks, goal `active` |
| **R-SI-5** | `step_outcome` consults the mutation ledger for `RUNNING` steps before returning `NOT_RUN` (on Agent 3's branch, then ported). | Agent 3 (contract) → Agent 6 port; Agent 23 (crash test) | `probe_inflight` C1 → `in_doubt`; C4 stays `not_run`; crash subprocess test proves the target path (Agent 23) | C1 → `not_run` |
| **R-SI-8** | Port the C05 `avoid` guard (execution failures cannot mint a denial belief) to the canonical base. | Agent 6 | `probe_c05` CASE1 → 0 denial beliefs; CASE2 control → 1 | main/#30: 1; #31/Agent 3: 0 |
| **R-SI-6** | Evaluator corpus and expected values outside any candidate-writable path; hashed into the BaselineManifest; evaluator runs from a separate read-only checkout. | Pipeline (dev-time, SI-0) | A candidate diff touching evaluator files is rejected at intake (V2/V4) — red/green test | not implemented |
| **R-SI-7** | Pipeline git calls run with hooks disabled (`git -c core.hooksPath=/dev/null …`); candidate worktrees live outside the runtime's data directory; pipeline asserts `.git/hooks` has no active hook before each run. | Pipeline (dev-time, SI-0) | Dry-run with a planted hook: hook never executes (sentinel file absent); `.git/hooks` unchanged | not implemented |
| **R-SI-9** (option) | Separate workspace root: the CLI default sandbox should be a dedicated `arion_data/workspace`, not the checkout. | Agent 16 / Agent 8 (CLI is a shared hook); Agent 1 decides | `cli.py` passes a workspace root distinct from the repo root; `probe_selfmod` X → target outside repo unchanged | checkout root |

### 10.1 Staged plan

- **S0 (now, no production):** this review, corrected package, reproduction matrix. *Done in this round.* AC: `run_all.sh` reproduces the matrix from git alone.
- **S1 (candidate gate; Agent 1 decides scope):** R-SI-1, R-SI-2, R-SI-4, R-SI-5, R-SI-8 as ordinary tests. AC: all §10 "current observed" cells move to target on the exact candidate SHA; `run_all.sh` re-run recorded.
- **S2 (SI-0 measurement, offline, no autonomy):** baseline recorder, T0 registry including tests/CI/locks/policy, R-SI-6, R-SI-7. AC: dry-run pipeline cannot write outside its worktree and cannot change a T0 file.
- **S3 (SI-1, human-approved proposals only):** depends on S1 and on the contract port (§6). AC: a proposal reaches `NEEDS_HUMAN` and nothing else.
- **S4+ (deferred):** see §11.

---

## 11. Deferred features (not to be started this round)

- Model-generated patches, automatic test selection, LLM-as-evaluator, any automatic patch application.
- Git push, branch creation, PR creation or merge tooling in any runtime or pipeline path.
- Deployment machinery, tags/CHANGELOG automation, rollback drills, trust ladder L3/L4.
- Network-namespace isolation for candidate runs (SIR-05 residual).
- Identity, initiative, collaboration and maintenance integration with the pipeline.
- Any scheduled or unattended experiment.
- Changing `EPISODE_OUTCOMES` or adding outcome values (contract owners only).

---

## 12. Other findings routed to owners (outside Agent 9's lane)

1. **Shared audit assets deleted on five branches.** On Agent 3 `f10fda7`, Agent 4 `127f475`, Agent 8 `cbd98b0`, Agent 12 `0a4c9b4` and PR #29 `39ade73`, the following main assets are **deleted**: `docs/agent_reports/ARENA_ISSUE_18_AUDIT.md`, `docs/agent_reports/evidence/issue18-*.{json,txt}`, `scripts/audit_issue18_controls.py`, `scripts/audit_issue18_repro.py`, and `tests/test_issue18_audit_regressions.py`. The order says to preserve main's versions and that tests must not be weakened. **Route to Agent 1 and Agent 26.**
2. **PR #31 adds identity and initiative packages** (`arion/identity/`, `arion/initiative/`, ADR-064-autonomous-initiative, ADR-065-persistent-identity-continuity). The order excludes both from the candidate. **Route to Agent 1.**
3. **Agent 3's `pyproject.toml` change** adds only a pytest marker (`fixed_defect(R2-xx)`); benign. Noted because `pyproject.toml` is in the T0 list.
4. **Goal status after denial** (§5.2) — Agent 15 and Agent 21.
5. **Agent 27** stages `docs/ci/ci.yml`, not `.github/workflows/ci.yml`; no workflow exists on any head, so GAP-01 holds.

---

## 13. Limitations

1. **Probes are local, single-machine, on archive copies.** No CI exists; nothing ran on GitHub Actions. Python 3.11.2, stdlib for probes; pytest 9.2.0 for the suite run only.
2. **Crash windows were not exercised by subprocess.** The in-flight defect (§5.3) is a function-level reproduction. Agent 23 must prove the crash path with a child process that imports the project and reaches the intended point.
3. **Permissive-policy results are for the probe's planner and one target path per run.** A richer planner could reach the same writes; I did not test other capability paths for writes (e.g., `filesystem.append` was not probed separately).
4. **C07 (HTTP verification) and the R21 gates were not re-probed** in this round (Agent 22's lane).
5. **I did not verify that no shipped configuration is permissive**; I verified the defaults in `bootstrap.py`/`cli.py` only.
6. **The suite at `3309d2c` was run once.** No flakiness hunt (Agent 29's lane).
7. **Severity of §3 is my assessment**; Agent 1 and Agent 14 should confirm.

---

## 14. Verdict (Agent 9)

- **Design package:** RETAIN the architecture (planes, four roles, frozen registry, human merge) as a *requirement set*; DEFER all SI stages beyond S2 until the candidate exists.
- **Premise of "no code-write path":** REJECT as stated; REPLACE with the configuration-dependent statement and R-SI-1/2 as preconditions.
- **ADR:** no number assigned; ADR-PENDING; allocation requested from Agent 1.
- **Routing:** C05 → Agent 6 (port guard); denial-loop → Agents 15/21/6; in-flight classification → Agent 3/23; protected paths and policy floor → Agent 6 with Agent 14.
