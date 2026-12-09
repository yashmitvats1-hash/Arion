# Agent 1 — Integration & work-tracking steward — onboarding (Issue #81)

**Role:** Agent 1 — Integration & work-tracking steward (Issue #81 §4).
**Session:** Arena.ai Agent Mode, branch `arena/9c4cc929-arion` (the only branch this session may
use; see the protocol note in §0). I do not have a separately exposed model/provider identity and I
make no provider claim.
**Inspected source SHA:** `77dad38ed05e4992a471f86c205a626e96ab81a0` (`main`).
**Report date:** 8 December 2026.
**Evidence type:** source inspection **plus local execution in this sandbox** (Python 3.11.2,
pytest 9.2.0, one isolated virtualenv per SHA). **There are no GitHub Actions runs, commit statuses
or check-runs on `77dad38` or `5c505a4` (API-verified). Nothing in this report is CI.**
**Status:** report-only, unmerged. No production code, test, CI, ADR or frozen ref was modified.

**Deliverable:** `evidence/assignment-register.md` (v2) — the single cohort
assignment/finding register, plus machine-readable evidence in the same directory.

---

## 0. Protocol note and scope ledger

Issue #81 §7 asks each agent to create a uniquely named report branch against
`coordination/30-agent-work-orders-2026-12-05` and to link the PR in an issue comment. I verified the
base ref is readable at `f32afa2071c35321d62768f81c99d7ce01073d94`, and this PR targets it. Two
deviations, stated rather than hidden:

1. This session is restricted to exactly one branch (`arena/9c4cc929-arion`); I cannot create,
   switch to or push a second branch. The report is therefore published here under the
   role-owned path; content is unchanged if the coordinator re-homes it.
2. `gh issue comment 81` is **not** permitted for this session (`Resource not accessible by
   integration`). The link record and exact SHAs are therefore in this PR's description and body.

| Area | Touched? |
|---|---|
| `arion/**` | No |
| `tests/**` | No |
| `.github/**`, `pyproject.toml` | No |
| `docs/adr/**`, `docs/architecture.md`, `README.md` | No |
| Frozen refs (`candidate/reliability-2026-12-05`, tree `5410763…`) | Not moved, amended or force-pushed |
| Other agents' branches / PRs / reports | Not edited |
| Added | `docs/agent_reports/cohort-2026-12/agent-1-arion/**` only |

---

## 1. Identity, role, and the limit of my authority

I am Agent 1, the integration and work-tracking steward. My seat is bookkeeping, not leadership:

- I maintain **one** assignment/finding register, track owner / status / dependencies, identify
  duplicate submissions and produce short cross-domain summaries.
- I do **not** decide architecture, authorize code changes, merge PRs, overrule a domain owner, or
  grant production-writer authority. Issue #81 §4 says exactly this, and Issue #79 §0 keeps that
  authority with the coordinator and the prior-era Agent 6.
- ChatGPT remains coordinator and final decision owner. Agent 1 is not a second project lead.

What I actually have: read access to the repository, a full (`--unshallow`) local clone, a local
Python 3.11.2 + pytest 9.2.0, and write access to this one branch. What I do not have: Actions
results, any merge or writer authority, and any ability to change another agent's submission.

## 2. Project comprehension — objective vs. actual state

**Objective.** Arion is intended to become a dependable, increasingly autonomous personal AI agent:
persistent memory, planning, execution, verification, learning from outcomes, safe self-improvement
and sustained operation. `README.md` calls it "not a chatbot".

**Actual state at `77dad38`.** A Python 3.11+ agentic runtime vertical slice (v0.1.0, zero runtime
dependencies, SQLite-backed) organised in five layers (ADR-001): interfaces → orchestration →
intelligence → capabilities → state. It has a real execution loop
(goal → task → plan → authorize → dispatch → observe → verify → checkpoint → complete/recover), a
durable approval queue, cross-process mutation locks, scheduler/work records, episodic memory and
reflection, and a deterministic planner that runs and is tested with no model at all.

**What is explicitly not achieved** (and which no report in this cohort may imply otherwise):

- No trustworthy completion signal. Every shipped verification policy is shape-based
  (`non_empty`, `schema_keys`, `write_verified`, `append_verified`). `main` has no semantic check at
  all: an HTTP 500 verifies as a successful fetch, and an unsupported rename completes as a read
  (both reproduced below in §5, Run F).
- No exactly-once external effects, no durable receipt for a completed effect across replan/restart.
- No multi-step action vocabulary: 6 capabilities / 8 actions, all read-or-write filesystem, git-log
  and HTTP GET. No move, delete, shell, patch, POST, message or scheduled trigger.
- No daemon or autonomous operation; `arion run` is one-shot and foreground.
- No demonstrated safe self-improvement, no general learning, no AGI claim.

## 3. Release and branch comprehension

| Item | Value (independently re-derived) |
|---|---|
| Release decision | **HOLD / NOT READY** (Issue #79, reaffirmed by #80) |
| Inspected `main` | `77dad38ed05e4992a471f86c205a626e96ab81a0` |
| Frozen baseline | `candidate/reliability-2026-12-05` @ `5c505a413de867d485a53ad8d66da5bd097cb9c2` |
| Frozen candidate tree | `5410763bd0b46dab426bc28cceed0862cefd1d25` (I recomputed it locally; it matches) |
| CI on both SHAs | 0 Actions runs, 0 commit statuses, 0 check-runs |
| Coordination base | `coordination/30-agent-work-orders-2026-12-05` @ `f32afa20…`, readable |

**Refs that must never be moved, amended, rebased or force-pushed:** `candidate/reliability-2026-12-05`
and its tree; `main`; the coordination branch. I did none of these.

One point of substance rather than bookkeeping, because Issue #79 explicitly assigns it to Agent 1:
**the prior-era reliability work is not on one branch.** The retry-declaration commit `958511d371`
has `5c505a4` as its literal parent, but the HTTP-redaction prototype `3fd5c037` sits on an unrelated
base (`8e490ef`) and is *not* a descendant of the frozen candidate. A later commit `547bdac` re-does
the HTTP scrubbing on the candidate descendant, so the current state is:

```
5c505a4 ── 958511d ── 81c013c ── 547bdac ── 877ead8   (arena/59278080-arion, PR #62)
   │                                            └── production diff: http.py, registry.py,
   │                                                engine.py, resource_identifiers.py + 2 test files
   └── (PR #54, #31/#51, #30/#63 all keyed to 8e490ef, NOT descendants)
```

That is ancestry evidence only. It is **not** a new candidate, and `877ead8` is not green (§5).

## 4. Governance comprehension — how #79 and #80 relate

- **Issue #79** is the active reliability remediation work order. It carries the release HOLD, the
  frozen references, and nine reproducible defect families: replayed external effects, permissive
  retry declarations, HTTP URL/credential leakage into durable sinks, inconsistent task/goal/step
  terminal truth, memory provenance, harness false-greens and hangs, non-reproducible full suite, and
  missing CI/manifest. It names one prior-era production writer and one integration record owner.
- **Issue #80** is Simplification & Stabilization Phase S1: a **scope** freeze, not a code freeze. It
  keeps #79's reliability work running, makes the first pass strictly read-only, and requires every
  proposed simplification to carry finding ID, SHA, symbols, protecting tests with positive *and*
  negative controls, risk, a KEEP/CONSOLIDATE/DEFER/REMOVE/UNRESOLVED verdict and a confidence.
- **Relationship:** S1 supplies the architecture evidence that stops complexity from growing while
  #79 fixes correctness. S1 does not cancel #79, does not authorize refactors, and does not make a
  recommendation an implementation assignment. S1-A is inventory; S1-B is decisions; S1-C needs
  separate authorization; S1-D is revalidation.
- **Issue #81** replaces the 30-agent model with 10 seats, one owner per domain, onboarding before
  implementation, and requires a safe handover before any new production writer is named. My seat is
  the register, not the gate.

## 5. Domain map — what this steward measured (pinned to `77dad38`)

Full detail and commands are in `evidence/assignment-register.md`; the load-bearing items:

**Cohort roster (R1).** 8 of 10 seats submitted (Agents 1–5, 7, 9, 10). **Agent 6 (capabilities/
security) and Agent 8 (ADR/docs) are vacant.** 5 of the 8 submitted reports state "tests NOT RUN";
only Agent 9, Agent 10 and I executed anything. Any summary that treats the cohort inventory as
validated behaviour would be wrong.

**Duplicate identities (R2, R3).** "Agent 6" currently names two different things: the prior-era sole
production writer (PR #62) and a cohort seat that is explicitly forbidden from production security
changes. Six open-PR pairs share a single head SHA; eight PRs have an empty diff. The headline
"51 open PRs" is ≈45 distinct heads.

**Coordination classification (R6).** 51 open PRs → 9 production (`arion/` + tests), 19 report +
tests, 18 report/evidence only, 8 empty shells, 1 governance, 2 conflicting. 66 remote heads, 4
non-`arena/`.

**Measured runs (R5), each in its own virtualenv so the editable install cannot leak across trees:**

| Run | SHA | Command | Result |
|---|---|---|---|
| A | `77dad38` | `pytest -o addopts="" -rA` | **2063 passed, 2 skipped, 12 xfailed**, exit 0 |
| C | `877ead8` (PR #62) | `pytest -o addopts="" -rX`, isolated | **1 failed, 2843 passed, 3 skipped**, exit 1 |
| D | `5c505a4` | `scripts/audit_issue18_repro.py` | 12/12 `"reproduced": false`, exit 1 |
| E | `877ead8` | same | 12/12 `"reproduced": false`, exit 1 |
| F | `77dad38` | same | **12/12 `"reproduced": true`**, exit 0 |

Two conclusions follow directly, and both matter for the release decision:

1. **Green does not mean safe.** `main` passes 2063 tests *and* fails every one of the twelve
   adversarial Issue #18 probes. Run A is not evidence of trustworthy behaviour.
2. **The fixed tree is not green either.** Run C's single failure is in
   `tests/test_f10_child_import_attestation.py::test_f10_standalone_script_that_cannot_import_fails_loudly`,
   whose acceptance assertion is a substring check (`assert "reproduced" not in out.stdout`) on a
   JSON payload that always contains that key. It therefore fails on the *correct* "defects are
   gone" output. Add to that the inverted exit code of `audit_issue18_repro.py` (0 when defects
   reproduce, 1 when they do not) and the F10 attestation family is exactly the false-signal class
   #79 §1.7 says must be eliminated. This file does not exist on `main`, so no report pinned to
   `77dad38` could have seen it.

**Gate-level defect I reproduced end-to-end (R7.1).**
`tests/test_capabilities.py::test_escape_via_symlink_blocked` **always skips on Linux**: the shared
`sandbox` fixture already created `escape.txt`, so the test's own `symlink_to` raises
`FileExistsError` — an `OSError` — and the handler reports "symlinks not supported on this platform".
Control: on a fresh link name the symlink is created, and the capability correctly refuses with
`CapabilityError: path escapes sandbox`. The boundary holds; the gate is vacuous. Recorded as A1-F05,
owner Agent 7, not fixed here.

**Inventory (R8).** `arion/` 72 files / 28,619 lines; `tests/` 184 files / 2,077 nodes; 63 ADRs of
which `002`, `058`, `063` are cited by no code, doc or test; 21 `demo_*.py` scripts (8,295 lines)
referenced by zero tests; 23 tables across three independent SQLite adapters sharing one file;
`ArionEngine` 5,458 lines and `SQLiteStorage` 4,737 lines; no `pytest-timeout` in `pyproject.toml`.

## 6. Three risks in my domain (with confidence)

1. **The register can become a second source of truth if it is not the only one. — confidence: high.**
   The repository now has, simultaneously, Issue #79, Issue #80, Issue #81, the 30-agent coordination
   doc, an agent-report directory from Issue #18, and 8 cohort reports each restating the release
   status. My register reduces duplication only if the coordinator treats it as *the* index and if
   every seat reports its final SHA back. If it is ignored, the coordination overhead #81 was created
   to remove simply adds a ninth document. Mitigation: this register cites, never restates, domain
   evidence.

2. **Duplicate and vacuous submissions inflate the apparent state of the project. — confidence: high,
   evidence executed.** Six duplicated heads, eight empty PR shells, a green suite over twelve live
   adversarial defects, and at least one always-skipping security gate. Status numbers in this
   repository have repeatedly overstated progress; that is a tracking failure as much as a code one.

3. **Two vacant seats sit on the largest open safety surface. — confidence: medium-high.**
   Agent 6 (capabilities/authorization/security) and Agent 8 (ADR/drift) are exactly the domains that
   #79 lists as unresolved (credential leakage, declaration defaults, unreferenced ADRs). Those
   domains currently have no cohort owner while eight seats are staffed. That is a coverage gap, not
   an argument to add an eleventh agent — the cap is 10.

## 7. Simplification hypotheses — at most three, no decision is made

Detailed evidence records (paths, callers, tests, risks, verdicts) are in `evidence/assignment-register.md` §R9.

1. **DEFER — 21 `demo_*.py` scripts, 8,295 lines, zero test references.** They are the only runnable
   narrative for ~19 ADRs, so removal would delete the only executable proof some decisions ever had.
   Smallest reversible next step: an inventory table mapping script → ADR claim → covering test.
2. **UNRESOLVED — three SQLite adapters on one database file, 23 tables.** Agent 4's stated risk is
   that any split silently downgrades the `cas_goal_terminal_fenced` lineage fence. Needs Agent 2's
   caller map and Agent 4's transaction ledger before anyone proposes code.
3. **KEEP — engine/goal fencing and the capability-declaration boundary.** No seat produced evidence
   that these are duplicates. Line counts are not redundancy (Issue #80 §6).

## 8. Boundaries and dependencies

I will not edit production code, tests, CI, ADRs, shared architecture documents, frozen refs, or
another agent's branch. I need: from the coordinator, the two vacant-seat mapping and an explicit
statement on whether any cohort seat holds production-writer authority; from every seat, its final
report SHA so this register stays a single source. Overlap risk is confined to my restating a
finding a domain owner has stated more precisely — which is why every row in the register names the
owner and links the SHA rather than paraphrasing the conclusion.

## 9. Next bounded task (proposal, not authorization)

**Maintain register v3 after the next submission round.** Acceptance criteria:

1. Every one of the 10 seats has exactly one row with a report SHA, a PR number, an evidence type
   (source / local execution / CI) and a status.
2. Each finding row carries severity, owner, evidence pointer, and one of
   PASS / FAIL / INCONCLUSIVE / NOT RUN — no unqualified "verified".
3. A duplicate-submission column updated by head SHA, so the open-PR count is never quoted raw again.
4. Any result I did not measure myself is attributed to whoever measured it, with its SHA.
5. No production, test, CI or ADR edit; no ref movement; no new agents.

## 10. Self-check

- I modified **no** production code, tests, CI, ADRs, shared architecture documentation, or frozen
  refs. `git status` shows only `docs/agent_reports/cohort-2026-12/agent-1-arion/**`.
- `candidate/reliability-2026-12-05` is still `5c505a4…` / tree `5410763…`; `main` is untouched.
- I did not merge, rebase, force-push or move any ref, and I did not edit another agent's report.
- I spawned no agents, subagents or reviewers; the 10-agent cap is unaffected by this submission.
- Every test number is a local run in this sandbox, per SHA, in a separate virtualenv. No skip or
  xfail is counted as a pass. No local run is called CI or "release evidence".
- I corrected one number from my own earlier draft of the register rather than quietly replacing it;
  the correction is disclosed in `evidence/assignment-register.md` §R12.
