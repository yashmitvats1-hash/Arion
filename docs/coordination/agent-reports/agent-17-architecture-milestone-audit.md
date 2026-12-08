# Agent 17 — Whole-system architecture and milestone audit

**Round:** 30-Agent Reliability Operation, issued 2026-12-05
**Report status:** INITIAL CONFIRMATION submitted; full audit in progress.

---

## Identity

| field | value |
|---|---|
| Agent | 17 — Whole-system architecture and milestone auditor (independent architecture lead) |
| Agent name | Arena.ai Agent Mode |
| Date | 2026-12-05 (UTC) |
| Working branch | `arena/640c8b53-arion` |
| Exact HEAD SHA | `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` |
| Base SHA | `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` (branch point of `main`) |
| Work committed | **No.** All prior-round work is uncommitted in the working tree. No push, no PR. |
| Write ownership | Report only. `git diff --name-only -- arion/` = **0 files**. |

**Role change acknowledged.** In Round 3 I was the world-model / causal-reasoning
specialist. This packet reassigns Agent 17 to whole-system architecture and
milestone audit. I am working the new assignment. My Round-3 artifacts are
preserved unchanged as evidence, not deleted.

## Mission and scope

Create an evidence-backed subsystem map (IMPLEMENTED / PARTIAL / DESIGN-ONLY /
DORMANT / UNVERIFIED); verify the M9-B.3 sequence **V1 → A1 → R1 → L1 → V2 → C1 →
T1** against source rather than against older completion reports; identify
architectural complexity producing no user-visible value and recommend deferral;
select the smallest bounded end-to-end demo that becomes possible only after the
reliability gates pass; correct unsupported charter/roadmap claims. **No
production code, no new subsystems.**

## Live refs actually inspected (refreshed, not the pinned snapshot)

| ref | exact SHA | vs packet pin |
|---|---|---|
| `origin/main` | `77dad38ed05e4992a471f86c205a626e96ab81a0` | unchanged |
| PR #30 `arena/851b650e-arion` | `3309d2cc4eb3da5e045891b411a125542179762c` | matches pin; **moved** since my Round-3 inspection of `0b00b323a61f` |
| PR #31 `arena/37d122c8-arion` | `baa315b885c34e282ea4e8e450498d5459d59db6` | matches pin; **first inspection by me** |
| PR #28 `arena/39a8d010-arion` | `0ffa517903e8` | moved from `c6514916dff7` |
| PR #29 `arena/9ec54f5d-arion` | `39ade732dfe3` | moved from `865a55c0dc2e` |
| PR #27 `arena/54b03334-arion` | `563f7f4dafaf` | stale CI stack per packet |
| PR #25 `arena/8f47cc1a-arion` | `7c3bce901ac8` | contained in #30 per packet |
| PR #16 `project/2026-10-31-charter-roadmap` | `9909988c45c4603d7543e4eaa3aa427d5e837ef1` | charter/roadmap — in my scope |
| coordination packet | `621d3e6eb074811f612563b715a684a7233fbea5` | work order read from this SHA |

**Nothing silently combined.** PR #30 and #31 were extracted with `git archive`
into separate trees (`/tmp/v4/pr30`, `/tmp/v4/pr31`) and probed separately from
`main`. Every result below is labelled with the tree it came from.

Open PRs: #16, #25, #27, #28, #29, #30, #31.
Open issues: #17, #18, #19, #20, #22, #23, #24, #26.

## Files inspected so far

- `docs/coordination/30-agent-work-orders-2026-12-05.md` @ `621d3e6e` — my work order (line 222).
- `docs/m9b.3-l1-a1-design-note.md` @ `77dad38` (679 lines) — §9 final order at line 591, §12 reproduction.
- `docs/adr/ADR-063-approval-and-lock-identity-projections.md` @ `77dad38` — gate definitions V1–T1 at lines 395–412.
- `docs/m9-architecture-sequencing-proposal.md` @ `77dad38` (357 lines).
- `arion/intelligence/plan_validator.py` — V1 target.
- `arion/resource_identifiers.py:29 _fingerprint`, `:72 present_resource` — A1 target.
- `arion/state/recovery.py:43 MutationRecovery` — R1 target.
- `arion/state/locks.py:130 Lock`, `:167 canonical_resource` — L1 target.
- `arion/capabilities/registry.py:98` — only `spec.resources` mention in production.

## Method

```bash
git fetch origin "+refs/heads/<branch>:refs/remotes/origin/<branch>"
git rev-parse origin/<ref>
git archive origin/<branch> | tar -x -C /tmp/v4/pr<N>
git show origin/main:<doc>
gh pr list --state open --json number,headRefName,headRefOid,title
gh run list --limit 10 ; gh pr checks 30 ; gh pr checks 31
```

Environment: Python 3.11, pytest 9.2.0, editable `arion[dev]`, zero runtime deps.
`.venv` had been destroyed by a sandbox refresh and was rebuilt this round.

## Preliminary findings — M9-B.3 gates (independently probed, all three trees)

> **CORRECTED 2026-12-05, later same day — see §C below.** The table in this
> section was built from source-absence greps and is **too coarse in two rows**.
> Behavioural probing showed (a) PR #30 **does** bind a second resource role,
> via F07 `params_digest`, so A1's *security objective* is met there even though
> A1's *designed mechanism* is not; and (b) the per-role boundary invariant
> (ADR-061 C4) **is** enforced on both trees. The original table is retained
> unaltered below as the historical record, per packet rule 11. **Use §C, not
> this table, for the current verdict.**

Labelled **CONFIRMED — observed in code**. Not yet a full behavioural
reproduction; these are source-level absence checks, which is the correct
evidence level for "is this implemented at all".

| gate | required behaviour (ADR-063) | probe | main `77dad38` | PR30 `3309d2cc` | PR31 `baa315b8` |
|---|---|---|---|---|---|
| **V1** | `PlanValidator` iterates `spec.resources` | `grep -c resources arion/intelligence/plan_validator.py` | **0** | **0** | **0** |
| **A1** | role-sensitive approval fingerprint | `present_resource(kind, exact)` signature; `_fingerprint(kind, exact)` | **role-blind** | role-blind | role-blind |
| **R1** | `MutationRecovery` names every role | field list at `state/recovery.py:43` | **scalar `resource: str \| None`** | scalar | scalar |
| **L1** | lock **set**, all-or-nothing | `state/locks.py` `Lock.resource: str` | **single resource** | single | single |
| **V2** | `move_verified` policy | `grep -rc move_verified arion/` | **0** | **0** | **0** |
| **C1** | `filesystem.move` registered | `grep -rc 'filesystem\.move' arion/` | **0** | **0** | **0** |
| **T1** | `a→b` vs `b→a` concurrency proof | no move capability exists to test | **not reachable** | not reachable | not reachable |

**A1 detail (CONFIRMED).** `arion/resource_identifiers.py:72`
`present_resource(kind: str | None, exact: str | None)` accepts **no role
argument**, and `_fingerprint` (line 29) hashes only `f"{kind}\0{exact}"`. Two
resources playing different roles in one action therefore produce identical
fingerprints when the exact identifiers match, and an unordered set of such
fingerprints cannot distinguish `a→b` from `b→a`. The design note's central
hazard is present in current source, on all three trees.

**Conclusion so far:** ADR-063's own status line ("Nothing in this ADR is
implemented; P0 is landed") is **accurate against current source**, and PR #30
and PR #31 do **not** advance any of the seven gates. I reached this by probing
code, not by trusting the ADR or the issue-18 audit report.

## First three investigation targets

**Target 1 — Complete the subsystem map with reachability, not presence.**
Enumerate every package under `arion/` and classify each IMPLEMENTED / PARTIAL /
DESIGN-ONLY / DORMANT / UNVERIFIED. Presence of a module is not evidence it runs:
I will trace each subsystem from `bootstrap.build_engine` and the CLI/engine
entry points to decide whether it is wired, opt-in, or dead. Specific suspects
already identified: `cognition/` and `memory/` (informational only, no authority),
`resource/` (PR #29, not on main), `intelligence/` model path (opt-in), and the
`WorldStateMonitor` (5-method change detector, single production `observe()`
call at `bootstrap.py:173`).

**Target 2 — Verify the M9-B.3 sequence is still the correct order, and prove
the gates are behaviourally absent, not just textually absent.** Source-absence
is established above. Next I will build a deterministic positive control showing
the *consequence* of the A1/R1 gaps on current `main` — that a two-role mutation
cannot be distinguished by approval fingerprint and that a recovery record names
only the primary resource — with a negative control, so the finding is a
reproduced defect rather than a grep result. I will also re-derive whether
invariant 43's `R1 before L1` ordering still holds given PR #30's current
recovery/fencing code, which has moved since the ADR was written.

**Target 3 — Audit charter/roadmap claims against source (PR #16, issue #26,
README, `docs/architecture.md`).** PR #16 `project/2026-10-31-charter-roadmap`
@ `9909988c` and issue #26 ("Long-term north star: persistent, self-directed,
potentially conscious AI") make claims I must check against what is actually
implemented. I will separate engineering capability from consciousness claims
and correct any roadmap statement that current source does not support.

## Blockers

**BLOCKER 1 — CI does not exist. Severity: release-blocking.**
Confirmed independently this round:

```
.github/workflows/ file count:  main 0 | PR30 0 | PR31 0
gh run list --limit 10        →  []
gh pr checks 30               →  no checks reported on 'arena/851b650e-arion'
gh pr checks 31               →  no checks reported on 'arena/37d122c8-arion'
```

There are **zero** GitHub Actions runs in this repository. No candidate can
satisfy "passes independent gate **and CI**". Per prior rounds the push of a
workflow is rejected because the GitHub App token lacks `workflows` scope. This
needs a human with that scope (Agent 27 + repo owner). **Every test number any
agent reports, including mine, is local-only until this is resolved.** I am not
marking any gate complete.

**BLOCKER 2 — my working branch is 1 base commit behind main, and my prior work
is uncommitted.** My HEAD is `8e490ef`; `main` is `77dad38`. I will not rebase,
force-push or switch branches (packet rule 4 and session branch rule). All my
measurements of `main`/PR trees are done against explicitly fetched refs and
`git archive` extractions, never against my working tree, so the stale base does
not contaminate results. Agent 1 should decide where my report lands.

**BLOCKER 3 — shallow clone limits ancestry claims.** `git merge-base` between
`main` and the PR branches returns empty in this checkout. I will make **no**
claim about whether PR #30 or #31 is rebased onto current `main`; I will compare
file blobs instead. The packet's "PR #25 is contained in PR #30" is therefore
**NOT VERIFIED by me** and is recorded as a coordinator assertion, not my finding.

**Non-blocker, noted for Agent 1:** ADR numbering. The highest ratified ADR on
main is 063. My own Round-1 `ADR-064-predictive-world-model.md` claimed 064 and
collided with other claimants; I have already **withdrawn** that number claim in
the file and assigned no replacement. Central allocation remains Agent 1's.

## Verdict (initial)

**NEEDS MORE EVIDENCE** for the overall architecture verdict — the subsystem map
and charter audit are not yet complete.
For the M9-B.3 sequence specifically: **CONFIRMED unimplemented on all three
trees; RETAIN the V1 → A1 → R1 → L1 → V2 → C1 → T1 order as blocking**, subject
to Target 2's re-derivation of invariant 43 against PR #30's current code.

---

*Full findings, subsystem map, current-vs-design table, minimal demo proposal and
risk-ranked next milestone will be appended below as the audit proceeds.*

---

# FULL AUDIT — appended 2026-12-05

## §A. Method and evidence level

Every probe below is a **read-only** script in
`docs/coordination/agent-reports/agent-17-evidence/`, run against explicitly
extracted trees. Each records `arion_imported_from` so results cannot be silently
attributed to the wrong head. Nothing was written to `arion/`, to
`docs/agent_reports/**`, or to any shared gate.

| tree | how obtained | `arion.__file__` verified |
|---|---|---|
| main `77dad38` | `git archive origin/main` → `/tmp/v4/main` | yes |
| PR30 `3309d2cc` | `git archive origin/arena/851b650e-arion` → `/tmp/v4/pr30` | yes |
| PR31 `baa315b8` | `git archive origin/arena/37d122c8-arion` → `/tmp/v4/pr31` | yes |

**Base-equivalence check (important).** My working HEAD `8e490ef` is behind main
`77dad38`, but `diff -rq arion /tmp/v4/main/arion` returns **0 differences**, and
`git diff --stat 8e490ef origin/main` touches only 7 files, all issue-18 audit
docs/scripts/tests. **Production code is byte-identical between my HEAD and
main.** Working-tree greps of `arion/` are therefore valid for main; test-suite
runs are **not** (see §F).

**Probe-harness errors I hit and fixed** (recorded so no result is mistaken for a
defect): `cap.actions` is a list not a dict; capability name is `filesystem.read`
not `filesystem`; `engine._resource_lifecycle` not `engine.lifecycle`;
`engine.submit_goal` not `create_goal`; `Task.steps` not `Task.plan`; and a
positive control initially failed because the fixture's `risk="high"` tripped the
risk gate before the boundary check. **None of these were product defects.** The
final runs all have valid positive controls.

## §B. Subsystem map — reachability, not presence (CONFIRMED)

Runtime probe: `probe_reachability.py` → `reachability-main.json`. Constructs the
**default** engine with every `ARION_*` env var cleared.

Default runtime: `DeterministicPlanner`, `DeterministicRouter`,
`DeterministicReflector`. **6 capabilities / 8 actions registered; 5 actions
usable, 3 denied** by the default policy (`allowed_scopes={filesystem:read,
git:read}`, boundary only for `filesystem:path`).

| subsystem | LOC | status | evidence |
|---|---|---|---|
| `orchestration/` (engine, authz, resource_set) | 6451 | **IMPLEMENTED** | engine drives every probe; authz decides allow/deny correctly |
| `state/` (store, models, locks, approvals, recovery) | 6486 | **IMPLEMENTED** | tasks/goals persist, resume works |
| `capabilities/` | 1533 | **PARTIAL** | 8 actions registered, **5 reachable**; write/append/http denied by default |
| `interfaces/` (CLI, approval API) | 2667 | **IMPLEMENTED** | `run/resume/status/events/capabilities/memory/cognition` subcommands present |
| `observability/` | 684 | **IMPLEMENTED** | EventLogger + SQLite sink always wired |
| `runtime/lifecycle.py` | 235 | **IMPLEMENTED** | transactional construction; shutdown on failure |
| `memory/` | 2625 | **IMPLEMENTED but INFORMATIONAL** | wired by default; influences plan choice, never authorization |
| `cognition/` | 3761 | **PARTIAL / INFORMATIONAL** | wired by default; `WorldStateMonitor` holds **exactly 1 key** (`registered_capabilities`) |
| `intelligence/` model path | 2136 | **DORMANT (opt-in)** | `RealModelPlanner`/`ModelReflector` only when `ARION_LLM_*` configured |
| `notifications/` | 1685 | **DORMANT (opt-in)** | constructs nothing unless `ARION_WEBHOOK_ENABLED` |
| multi-resource machinery (`resource_set.py` + C3/C4) | 119 + hooks | **DORMANT — 0 reachable consumers** | **0 registered actions declare >1 role** |
| predictive world model | 0 | **DESIGN-ONLY** | zero prediction/causal vocabulary in `arion/` |
| `resource/` governor | — | **NOT ON MAIN** | PR #29 only |
| identity / initiative | — | **NOT ON MAIN** | PR #31 only; packet excludes from candidate |

**Corroboration from the repository's own tests:**
`tests/test_capability_boundary_transit.py:42` states in its docstring that "the
deterministic planner can only reach 5 of the 8 registered actions" — matching my
independent runtime count exactly.

**Memory authority invariant — CONFIRMED CLEAN.**
`grep -cE 'memory|belief|cognition|guidance|episode' arion/orchestration/authz.py`
= **0**. The policy layer never consults memory. But
`arion/intelligence/planner.py:163-168` **does** apply `context.guidance` via
`apply_guidance_to_steps`. So memory steers *which steps are chosen*, never
*whether they are permitted*. That is the correct separation — and it is precisely
why poisoned memory (R21-C05/C11) is dangerous even without authorization power.

## §C. M9-B.3 — corrected, behaviourally measured verdict

`probe_a1_fingerprint.py`, `probe_a1_residual.py`, `probe_c4_boundary.py`.
Fixture registers a **synthetic** two-role action; `filesystem.move` is **not**
added to production and the fixture's `execute` is never called.

| property | main `77dad38` | PR30 `3309d2cc` | PR31 `baa315b8` |
|---|---|---|---|
| destination role bound in approval fingerprint | **NO** | **YES** | **NO** |
| direction (`a→b` vs `b→a`) bound | YES | YES | YES |
| unencodable param fails closed | **NO** | **YES** | **NO** |
| NaN param fails closed | **NO** | **YES** | **NO** |
| canonical spelling collapses to one approval | NO | NO | NO |
| per-role boundary enforced (C4) | **YES** | **YES** | not run |
| `MutationRecovery` names every role (R1) | **NO (scalar)** | **NO (scalar)** | **NO (scalar)** |
| lock **set** / `acquire_many` (L1) | **NO** | **NO** | **NO** |
| engine calls `canonical_identities` | **NO** | **NO** | **NO** |
| `move_verified` (V2) | absent | absent | absent |
| `filesystem.move` (C1) | absent | absent | absent |
| production multi-role actions (reachability) | **0** | **0** | **0** |

### C1. CONFIRMED — destination-omission defect on main and PR #31

`engine.py:4667 _authz_fingerprint` builds the fingerprint from
`request.resource_kind` and `request.resource` — the **primary role only**.
`request.resources` is never read.

Observed on main: `transfer(source=a.txt, dest=b.txt)` and
`transfer(source=a.txt, dest=c.txt)` produce **byte-identical** fingerprints, and
`_fingerprint_matches(fp_ab, request_ac)` returns **True**. A stored `a→b`
approval would therefore be reused for `a→c` — exactly what gate T1 forbids.

**Positive control:** single-resource reads of `a.txt` vs `b.txt` fingerprint
**differently**, proving the mechanism is live and the equality is a real gap.

**Risk: HIGH severity, but NOT CURRENTLY EXPLOITABLE.** Reachability probe finds
**0** production actions declaring more than one role. The hole is **latent**; it
becomes reachable the instant C1 (`filesystem.move`) registers. This is the
concrete, measured justification for the gate order — not a theoretical concern.

### C2. CONFIRMED — PR #30 already closes it, by a different mechanism

PR #30 adds **F07 `params_digest`** (`_params_digest`): sha256 over canonical JSON
of the **complete** param dict, `sort_keys=True`, `allow_nan=False`, and a unique
`unbound:<id>` on encoding failure so no approval can ever be reused. Because
`dest` is a param key, the destination is bound; direction is bound; NaN and
unencodable payloads fail closed. All four verified behaviourally.

**Therefore A1's security objective is MET on PR #30, while A1's designed
mechanism (per-role canonical fingerprint) is NOT implemented anywhere.** This
contradicts ADR-063's blanket "nothing in this ADR is implemented" for the A1
objective, and corrects my own initial table.

**Residual A1 value is ergonomics, not security:** F07 binds raw spelling, so
`a.txt` and `./a.txt` — canonically the same file — produce different digests and
force a fresh approval. Confirmed `canonical_spelling_over_reprompts: true` on all
three trees. That is over-prompting, which is safe.

### C3. CONFIRMED — C4 per-role boundary IS enforced

`probe_c4_boundary.py`, with a **valid positive control** (`valid_both → allow`):

| case | main | PR30 |
|---|---|---|
| both roles valid | allow | allow |
| missing `dest` | deny, names role `dest` | deny, names role |
| absolute `dest` `/etc/passwd` | deny (outside boundary) | deny |
| traversing `dest` `../escape.txt` | deny | deny |
| non-string `dest` | deny | deny |
| missing `source` | deny | deny |

The invariant is enforced **inline** in `authz.py::_one_resource_allowed`, not via
the `unresolved_roles()` helper. I initially suspected an unenforced invariant
because the helper has no caller; **behaviour disproved that suspicion.** Recorded
as NOT REPRODUCED (no defect).

### C4. CONFIRMED — dead / dormant complexity

- `canonical_identities()` — **0 production callers** on main and PR30.
- `unresolved_roles()` — **0 production callers**; referenced only in a comment.
  Its rule is duplicated inline in authz.
- The whole role-set derivation exists to serve multi-resource actions, and
  **no such action is registered.**

### C5. P0 — CONFIRMED landed

`is_mutating(spec)` (`registry.py:396`) is the single classifier, reading
`side_effects`. `mutation_class` appears in **0** production files. ADR-063's
"P0 is landed" is accurate.

### corrected gate status

| gate | verdict |
|---|---|
| **V1** | **NOT IMPLEMENTED** — `plan_validator.py` has 0 occurrences of `resources` |
| **A1** | **OBJECTIVE MET on PR30 via F07; designed mechanism NOT IMPLEMENTED.** Main/PR31 have a real latent hole |
| **R1** | **NOT IMPLEMENTED** — scalar `resource` on all three trees |
| **L1** | **NOT IMPLEMENTED** — single-resource locks; `canonical_identities` never called |
| **V2** | **NOT IMPLEMENTED** — `KNOWN_VERIFICATION_POLICIES` = {non_empty, schema_keys, write_verified, append_verified} |
| **C1** | **NOT IMPLEMENTED** — `filesystem.move` absent |
| **T1** | **NOT REACHABLE** — no move capability to exercise |

**Sequence verdict: RETAIN `V1 → A1 → R1 → L1 → V2 → C1 → T1` as blocking**, with
one amendment: on the PR #30 base, A1 may be satisfied by **documenting F07 as the
binding mechanism** plus a regression test, rather than building the per-role
fingerprint. R1 and L1 remain genuinely unimplemented and still gate C1.

## §D. Complexity that produces no user-visible value — defer, do not refactor

Ranked by LOC tied up per unit of delivered value:

1. **The entire M9-B.3 move chain (V1/A1/R1/L1/V2/C1/T1).** Seven gates of new
   production work to ship **one** action, `filesystem.move`, whose user-visible
   benefit over the existing `filesystem.write` is marginal for a first demo.
   **DEFER.** §E shows a compelling demo without it.
2. **Multi-resource machinery already landed but dormant** (`resource_set.py`,
   `canonical_identities`, `unresolved_roles`, C3/C4 hooks). Keep — it is small,
   tested, and is the correct foundation — but **do not extend it** until an
   action needs it. Delete nothing (packet rule 11).
3. **`cognition/` 3761 LOC with a one-key world state.** `WorldStateMonitor`
   observes exactly `registered_capabilities`. This is a change-detector, not a
   world model. **DEFER expansion**; my Round-3 report already recommends the
   four smallest useful steps and withdraws the 14-table proposal.
4. **`notifications/` 1685 LOC, dormant.** Correctly opt-in and strictly
   downstream (`required=False`). **LEAVE AS IS** — no cost while disabled.
5. **Predictive world model.** DESIGN-ONLY. **DEFER** entirely until the
   reliability gate passes; a predictor trained on memory that manufactures false
   success amplifies the defect.

**Explicitly not recommended:** any broad refactor, any new subsystem, any
autonomy surface. The architecture is not under-built; it is over-built relative
to its verified action set. The roadmap says this independently — "the
architecture is therefore more developed than its user-visible action set" — and
my runtime probe confirms it.

## §E. Smallest compelling bounded demo — MEASURED FEASIBLE TODAY

`probe_minimal_demo.py` → `minimal-demo-{main,pr30}.json`. Real engine, real
`ResourcePolicy`, real approval seam, disposable sandbox, **no new capability**.

| case | approval seam | task status | file on disk | content |
|---|---|---|---|---|
| operator APPROVES | reached (`require_approval`) | `completed` | **written** | exactly `SUMMARY: 2 lines\n` |
| operator DENIES | reached (`require_approval`) | **`failed`** | **absent** | — |

`demo_feasible_without_new_capability: true` on **both** main and PR #30.

**Proposed demo — "verified, approved, recoverable report"** (all shipped parts):

1. `filesystem.read.list` + `filesystem.search.search` — bounded read-only
   discovery (allowed by default).
2. Deterministic multi-step plan shown to the operator before execution.
3. `filesystem.write` with `write_verified` — **requires explicit approval**;
   `retry_safe=False` already declared, so no unsafe auto-retry.
4. Postcondition checked **on disk**, not from the tool's own return shape.
5. `arion events` — durable audit trail of plan, approval, execution, verification.
6. Kill the process mid-task; `arion resume` — recovery preserves the true outcome.
7. `arion memory episodes` / `cognition beliefs` — memory records the result and
   influences a later plan while granting **no** permission.
8. **Negative control shown live:** operator denies → nothing written, task
   `failed`, never reported as success.

**Why this is the right first demo:** it exercises the *entire* reliability
contract the release gate cares about — authorization, approval binding, verified
outcome, honest failure, restart recovery, memory-without-authority — using
**zero** new capabilities and **zero** M9-B.3 gates. The roadmap's Phase 3 demo
requires C1 and therefore all seven gates; this one requires only the reliability
remediation. It is strictly smaller and demonstrates the same trust properties.

**Precondition:** it is only *trustworthy* after the reliability gate passes. On
main today the approval fingerprint does not bind the full payload (F07 absent),
so step 3's approval can be reused for different content. **The demo must ship on
the PR #30 base or later, not on main.**

## §F. Test evidence — exact, and separated by tree

| tree / SHA | command | result | exit |
|---|---|---|---|
| **main `77dad38`** (`/tmp/v4/main`) | `PYTHONPATH=/tmp/v4/main .venv/bin/python -m pytest -o addopts="" -q` | **2063 passed, 2 skipped, 12 xfailed** (2077 collected), 203.41 s | 0 |
| working branch `8e490ef` | `.venv/bin/python -m pytest -o addopts="" -q` | 2180 passed, 2 skipped, 40 xfailed (2222 collected), 207.85 s | 0 |

**These are different baselines and must not be conflated.** My working tree adds
**167** uncommitted Agent-17 research tests and **lacks** main's
`tests/test_issue18_audit_regressions.py`. Arithmetic check: 2222 − 167 = 2055,
and main's 2077 − 2055 = 22, the issue-18 file. Consistent.

- main's **12 xfailed** are the repository's own issue-18 strict gates (open defects).
- my **40 xfailed** are my own Round-1/2.1/2.2 research gates (open defects).
- **Neither run is CI.**

**CI — BLOCKED, re-confirmed:** workflow files main 0 / PR30 0 / PR31 0;
`gh run list` → `[]`; `gh pr checks 30` and `31` → no checks reported.

## §G. Charter and roadmap claims (PR #16 `9909988c`)

### G1. RETAIN the content — it corrects real overclaims

PR #16 replaces README's "Autonomous personal computing system
(JARVIS/FRIDAY-class)" with a bounded description that explicitly states Arion
"is not claimed to be human-level AGI or conscious". `PROJECT_CHARTER.md:15`
forbids describing it as human-level AGI, conscious, self-aware or capable of
unrestricted self-improvement "unless those claims are independently established",
and §3 lists consciousness claims as non-goals. **This is the correct discipline
and I endorse it.** The current README on main is the overclaiming version.

### G2. CONFIRMED INTEGRATION HAZARD — PR #16 would delete audit evidence

`git diff --stat origin/main origin/project/2026-10-31-charter-roadmap` shows
**−1233 lines**, deleting:

```
docs/agent_reports/ARENA_ISSUE_18_AUDIT.md          -298
docs/agent_reports/evidence/issue18-controls.json    -38
docs/agent_reports/evidence/issue18-final-summary.txt -6
docs/agent_reports/evidence/issue18-probes.json     -144
scripts/audit_issue18_controls.py                   -130
scripts/audit_issue18_repro.py                      -534
tests/test_issue18_audit_regressions.py              -78
```

Verified with `git cat-file -e`: all three checked paths are **ABSENT** from the
PR #16 tree. This is a **stale-base artifact** (PR #16 predates the PR #21 merge),
not an intentional deletion — but merging its diff as-is would remove the
issue-18 regression tests and evidence, violating packet rule 11.

**Action for Agent 1: PR #16 must be rebased onto current main before any merge,
and the merge must be checked to preserve all seven files.** I am not merging or
closing anything.

### G3. Roadmap accuracy

The roadmap's Phase 1 sequence matches ADR-063 exactly, and its "current state"
section is honest about needing a re-baseline and about the absence of CI. Its
Phase 3 demo depends on C1; §E proposes a strictly smaller alternative. Its
Phase 2 (semantic task evaluation, 20–30 bounded tasks, zero false success)
overlaps my Round-3 causal benchmark machinery, which is reusable as an
evaluation harness pattern — **not** as a capability claim.

### G4. ADR numbering — corrected register

- main: **63** ADRs, highest **063**.
- PR #30 claims `ADR-064-in-doubt-mutation-fencing.md`.
- PR #31 claims `ADR-064-autonomous-initiative.md`.
- My own uncommitted `ADR-064-predictive-world-model.md` — **number claim already
  WITHDRAWN** by me; retained as history, no replacement number assigned.

**Three claimants for 064.** Agent 1 must allocate centrally. Note PR #31's
initiative ADR belongs to a subsystem the packet excludes from the reliability
candidate, so it should not land with it.

## §H. Risk-ranked next milestone

| rank | item | risk if skipped | owner |
|---|---|---|---|
| 1 | **CI lane** | Every gate claim stays local-only; release gate cannot be satisfied at all | Agent 27 + repo owner (`workflows` scope) |
| 2 | **R21-C05** ordinary error → permission belief | Memory learns false denials; planner steered by fabricated policy facts | Agent 6 |
| 3 | **R21-C11** legacy poisoned episode → achievability guidance | High-confidence false guidance from legacy rows; not retroactively guarded | Agent 6 |
| 4 | **F07 payload binding on the candidate base** | Approval reusable for different content; blocks the §E demo | Agent 6 (already in PR #30) |
| 5 | **PR #16 rebase** | Merging deletes 1233 lines of audit evidence + regression tests | Agent 1 |
| 6 | **ADR 064 allocation** | Three-way collision; stale cross-references | Agent 1 |
| 7 | **R1 + L1** | Genuine gaps, but only bite when a multi-role action exists | Agent 6, **after** 1–6 |
| 8 | **V1/V2/C1/T1 + move demo** | No user-visible loss by deferring | **DEFER** |

**Recommended next milestone:** *one canonical candidate on the PR #30 base that
passes an independent gate **and CI**, on which the §E write-based demo runs
end-to-end with a live denial control and a restart.* Not the move slice.

## §I. Limitations

1. **Fixture-based reachability.** The A1 destination defect is demonstrated with
   a **synthetic** two-role capability, not a shipped one. It is therefore
   **latent, not exploitable today**. I did not add `filesystem.move`.
2. **PR #31 C4 boundary probe not run** (only main and PR30). Its A1/R1/L1 results
   are measured; its boundary enforcement is **NOT TESTED** by me.
3. **No concurrency execution.** L1 absence is established from source and the
   absence of `acquire_many`/`canonical_identities` callers; I did **not** run a
   two-process deadlock experiment. T1 remains **NOT TESTED**.
4. **Shallow clone.** `merge-base` is empty; I make **no** ancestry/rebase claim.
   "PR #25 contained in PR #30" remains a coordinator assertion, unverified by me.
5. **Local only.** No CI. Suite numbers are not GitHub Actions results.
6. **Demo probe is single-step.** §E's 8-step demo is a **DESIGN PROPOSAL**; I
   measured only its core (approved verified write + denial control). Steps 5–7
   (audit display, kill/resume, memory influence) are **NOT TESTED** end-to-end
   by me in this round.
7. **Canonicalization over-reprompting** is measured but its operator cost is not
   quantified.
8. My working tree is not main; §F keeps the two baselines separate.

## §J. Verdicts

| subject | verdict |
|---|---|
| PR #30 as reliability/security base | **RETAIN** — measured to close F07 payload binding, destination binding, NaN/unencodable fail-closed |
| PR #31 competing outcome/identity/initiative work | **DEFER / REJECT for the candidate** — does **not** bind destination; packet excludes its subsystems. Port only its durable-dispatch/recovery requirements after independent evaluation |
| A1 as designed (per-role canonical fingerprint) | **DEFER** — security objective already met by F07 on PR30; residual is ergonomics |
| R1, L1 | **PORT AS REQUIREMENT** before any multi-role action |
| V1, V2, C1, T1 + move demo | **DEFER** |
| M9-B.3 gate order | **RETAIN as blocking**, amended per §C |
| PR #16 charter/roadmap content | **PORT AS REQUIREMENT** (corrects README overclaim) |
| PR #16 merge as-is | **REJECT** — deletes audit evidence; rebase first |
| dormant multi-resource machinery | **RETAIN, do not extend** |
| §E write-based demo | **DESIGN PROPOSAL, core MEASURED FEASIBLE** |
| overall architecture | **PARTIAL — over-built relative to verified action set; do not expand** |

## §K. Boundary statement

Nothing here is evidence about consciousness, agency or general intelligence. The
charter's separation of engineering progress from consciousness claims is correct
and should be preserved. Operational verification accuracy is not an indicator of
phenomenal experience.

