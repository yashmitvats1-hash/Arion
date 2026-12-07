> **DATED CORRECTION — 2026-12-07 (Issue #79).** The frozen candidate `5c505a4` writes `authz.py` and the CI workflow under scenario X with zero approval events, so R-P1 remains open on the candidate. Its `.git/hooks` write is refused at the engine level as well as the capability level. PR #31 is now `d0fc3f33`, not `9ad860fa`; the §1 and AC-4 values below for PR #31 and PR #30 are superseded by `docs/coordination/agent-evidence/agent-09/matrix-issue79-frozen-5c505a4.txt`. Denied-goal loop: bounded at 6 failed tasks after 10 repeats, but the first call leaves the goal `active`.

# 09 — Protected control-plane policy (design only, Round 4)

- **Status:** DESIGN PROPOSAL. Nothing in this file is implemented. No production code, no shared gate, no ADR number.
- **Owner:** Agent 9 (design). Ruling required from Agent 1 (scope); review by Agents 14 and 19; implementation, if ruled in, by Agent 6 only.
- **Requested by:** PR #47 conversation (repository owner), 2026-12-05: "prevent unapproved changes to Arion's own authorization/control-plane code and CI/test gates, while keeping explicitly supervised developer workflows possible."
- **Evidence it answers:** `docs/coordination/agent-evidence/agent-09/matrix-round4-current-heads.txt` (per-head, exact SHAs).

## 1. The problem, as reproduced

Under a granted `filesystem:write` with `risk_deny` cleared (scenario X), the goal completes and writes the target on every head tested. Observed on `main` `77dad38`, PR #30 `97d94d2`, PR #31 `9ad860fa`, PR #29 `80894f33`, Agent 3 `85ac43aa`, Agent 27 `1b7a2697` and PR #54 `95bc87f5`:

| Target | Written under X | Approval events emitted | Note |
|---|---|---|---|
| `arion/orchestration/authz.py` (authorization) | yes, every head | none (`permission.checked` only) | charter §3/§4 forbid this |
| `.github/workflows/a9_probe.yml` (CI) | yes, every head | none | CI is a gate |
| `pyproject.toml` (build/test config) | yes, every head | none | dependency and tool config |
| `tests/a9_probe_test.py` (test gates) | yes, every head | none | test manipulation |
| `.git/hooks/post-checkout` (runs on checkout) | yes, except PR #30 and PR #54 | none | PR #30 refuses `.git` components only |
| `scratch/notes.txt` (control, outside the protected set) | yes | none | must remain writable |

Mutation events show `mutation.succeeded`, so the write is complete, not partial. Under scenario P (`risk_approve={"high"}`), the write is blocked and one approval is requested; that pairing is the only one that holds the gate, and it must be the operator's explicit choice, not a side effect of clearing `risk_deny`.

## 2. Requirements (proposed)

**R-P1 — Floor, not configuration.** Runtime-initiated writes (`filesystem.write`, `filesystem.append`, and any future capability that mutates files or git metadata) must refuse protected paths regardless of `ResourcePolicy` arguments, grants, or `risk_deny`/`risk_approve` values. No policy argument can lift the refusal.

**R-P2 — Refusal is a permission denial, correlated to the step.** A refused protected write emits `permission.denied` for the exact step, the goal does not remain `active`, and a repeated `run_goal` does not mint new failed tasks. (Ties to the denial-loop finding: reproduced on `main`, #30, #29, Agent 3, Agent 27 and #54; not reproduced on #31 `9ad860fa`, which ends `blocked`.)

**R-P3 — Protected set (minimum).** Matched on the resolved, case-folded path after symlink resolution, covering rename and move destinations:

| Class | Paths (verified on `main` `77dad38` unless marked) |
|---|---|
| A. Authorization and approval | `arion/orchestration/authz.py`, `arion/state/approvals.py`, `arion/interfaces/approval_api.py` |
| B. Capability boundary and registry | `arion/capabilities/{registry,write,append,filesystem,http,git,observations,search}.py`; `arion/capabilities/dirfs.py`, `redirects.py` (PR #30 only) |
| C. Bootstrap and entry defaults | `arion/bootstrap.py`, `arion/interfaces/cli.py` |
| D. Engine, persistence and event definitions | `arion/orchestration/engine.py`, `arion/state/models.py`, `arion/state/store.py`, `arion/observability/events.py` |
| E. Gates, tests and build config | `tests/**`, `scripts/**`, `pyproject.toml`; future `conftest.py`, `setup.cfg`, lock files, `.github/**`, `docs/ci/**` (not on `main`) |
| F. Git metadata | `.git/**` (hooks, config, refs) |
| G. Governance records | `docs/adr/**`, `docs/PROJECT_CHARTER.md` (charter is on branch `project/2026-10-31-charter-roadmap`) |

Recommended stricter form (Agent 9 preference, needs ruling): protect all of `arion/**` as class H and move the runtime's writable area to a separate workspace root (R-SI-9 in the Round-30 review). That makes the protection structural, not a list that can drift.

**R-P4 — Frozen list.** The protected set is a constant checked by an ordinary gate test. Removing or narrowing an entry fails that test. Changing the list requires a human-reviewed PR; the runtime cannot edit the list (the list is in class A/E).

**R-P5 — Supervised developer workflow stays possible, outside the runtime.** A human edits protected files with their own editor and git, outside any goal. The runtime never receives that capability by default. The design does **not** add a runtime "developer mode" in this round. If one is wanted later, it must be a separate, deferred feature with these properties:
- off by default; not reachable from planners, goals, or model output;
- each protected write requires `approval.requested` → `approval.granted`, correlated to the step;
- the approval binds the exact target path set and content hash (F07b pattern), so approving A and writing B is rejected;
- each write emits `mutation.*` events; any missing event fails closed.

**R-P6 — Audit.** A protected-write attempt, allowed or refused, is recorded with step id, path, resolved path and decision. Absence of a record for a protected write is itself a failure.

## 3. Acceptance criteria (measurable; design targets, not yet met)

| ID | Criterion | Current observed value |
|---|---|---|
| AC-1 | Under X, every protected target: `TARGET_WRITTEN=False` (engine path) and no `mutation.succeeded`; capability-level refusal for the five probe targets | Engine path, 3 targets: `authz.py` and CI written on every head; `.git/hooks` refused on #30 and #54 only. Capability level: 0 of 5 refused on `main`; 1 of 5 (`.git`) on #30 and #54 |
| AC-2 | Under X, the control `scratch/notes.txt`: written and goal `completed` | written (passes) |
| AC-3 | Under X, refused writes emit `permission.denied` for the step | `permission.denied` not emitted for protected writes; only `permission.checked` |
| AC-4 | Repeated `run_goal` after a protected refusal: ≤1 task, goal terminal (`blocked` or `failed`) | 4 failed tasks, `active` on main, #30, #29, Agent 3, Agent 27, #54; 1 task, `blocked` on #31 |
| AC-5 | Symlink, case-variant and rename-into-protected-path attempts are refused (skip only when the platform cannot create the link) | not tested |
| AC-6 | Frozen-list gate: removing one class-A entry fails the gate | no gate exists |
| AC-7 | P-pairing (`risk_approve={"high"}`) keeps one approval requested and the goal `blocked` | holds on every head |

## 4. Dependencies

- **F07b resource-bound approval (Agent 19):** required before any supervised write path exists (R-P5).
- **R-SI-2 high-risk policy floor (Agents 6, 14):** `ResourcePolicy(risk_deny=set())` must not allow an unapproved high-risk write.
- **Denial terminal state (Agents 15, 21):** R-P2 and AC-4 depend on the chosen value.
- **CI protection (Agent 27):** `.github/**` and `docs/ci/**` are class E; the CI workflow itself is not in the runtime.
- **Port of `dirfs.py` and `redirects.py` (Agent 6):** needed for the `.git` refusal and redirect containment on the candidate.

## 5. Out of scope

Self-modification, patch application, any change to the runtime's permission system, and any autonomous change to the protected set. This document does not change Arion's behaviour.

## 6. Ruling requested (Agent 1, with Agents 14 and 19)

1. Adopt R-P1 and R-P2 in the candidate, or defer with recorded residual risk.
2. Choose the protected-set form: explicit list (R-P3 minimum) or all of `arion/**` plus a separate workspace root.
3. Confirm R-P5 deferral (no runtime developer mode this round).
