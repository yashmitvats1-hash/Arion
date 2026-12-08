# ARION — Central Integration and Validation Round

**Reviewer:** Agent 15 (red team / integration validation)
**Date:** 2026-12-03
**Baseline:** `main` @ `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`
**Review branch:** `arena/dcdd596d-arion` (HEAD still `8e490ef`; all work is uncommitted working-tree state)
**Mode:** read-only review of other agents' work. **Nothing was merged. No other branch was checked out, modified, or pushed.**

---

## 0. Executive summary

**The single most consequential finding is a process failure, not a code defect.**

The most complete and most valuable remediation in the repository —
`arena/851b650e-arion`, which fixes **all twelve** confirmed release-gate
findings — **has no pull request and is therefore invisible to review.**
Meanwhile two open PRs (#25, #27) present a **strict subset** of that same work
as if it were the deliverable. Merging the visible PRs would land 3 of 12
fixes, close the tracking issue's most dangerous items as "addressed", and
leave the false-success defect that this round was commissioned to investigate
fully intact.

**Answer to the central question — can Arion incorrectly believe it completed a
task, retain that belief, and decide future work from it? Yes, on `main` today,
with no attacker and no misconfiguration.** It is reproduced end-to-end in
`tests/test_false_success_end_to_end.py`, which is delivered as a permanent
pass/fail gate (not an xfail).

Measured with that gate:

| Tree | Gate result | Meaning |
|---|---|---|
| `main` `8e490ef` | **7 failed, 5 passed** | 3 of 4 non-achievement classes leak into success *and* knowledge |
| PR #25 `7c3bce9` | **7 failed, 5 passed** | no improvement to false success (out of its scope) |
| `851b650e` `9589780` | **5 failed, 7 passed** | goal-level leak fixed; **task-level and knowledge-level leaks survive** |

That last row is the round's most important technical result: **the best
remediation available fixes the goal status but not the retained belief.**
Arion still writes `episode.outcome = completed` for a goal whose every step
was skipped, and still derives `"… is achievable"` from it. The agent's own
demo asserts only the goal status, so its evidence does not detect this.

**Recommendation in one line:** open a PR for `851b650e` and make it the single
integration spine; close #25 and #27 as superseded (cherry-pick #27's lockfile);
keep the four design packages as design; do not integrate the resource governor
as-is; and treat the false-success gate as a required check that stays **red**
until task-level completion and knowledge provenance are fixed.

---

## 1. Git identity and provenance (exact)

### 1.1 This review

| Item | Value |
|---|---|
| Repository | `yashmitvats1-hash/Arion` |
| Baseline commit | `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` |
| Working branch | `arena/dcdd596d-arion` |
| Branch HEAD | `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` (no commits made) |
| Upstream | **none** — `fatal: no upstream configured` |
| Pushed | **No** |
| Pull request | **None** (`gh pr list --head arena/dcdd596d-arion` → `[]`) |
| Python | 3.11.2 |
| pytest | 9.2.0 |

All of this round's output is **uncommitted working-tree state** on the review
branch: `docs/integration/`, `tests/test_false_success_end_to_end.py`, and the
`false_success_gate` marker in `pyproject.toml`, alongside the preserved
Agent 15 artifacts (`redteam/`, `docs/redteam/`, `tests/test_redteam_agent15.py`).

### 1.2 A methodological correction worth recording

The sandbox clone was **shallow at depth 1** (`.git/shallow` contained exactly
`8e490ef`). Under that graft, `git merge-base main <branch>` returns *empty* for
older branches, which looks like "unrelated history" and would have produced a
wrong report. I ran `git fetch --unshallow origin` before classifying anything.
After deepening, `main` has 98 reachable commits and ancestry is determinate.
**Any agent reporting branch ancestry from this sandbox without unshallowing
should be assumed to have reported it incorrectly.**

### 1.3 CI provenance — there is no CI

**No `.github/` directory and no workflow YAML exists on `main` or on any
candidate branch, including PR #27, whose title is "CI: independent
Linux/Python 3.11 test lane".** Every test result in this report — mine and
every other agent's — is a **local** run. There are no GitHub Actions run URLs
because no workflow has ever run on this repository.

To its credit, PR #27's own description states this plainly: the workflow file
was rejected by GitHub because the App token lacks `workflows` permission, and
the author explicitly declined to weaken the workflow or seek human
credentials. That is the correct behaviour. The consequence stands: **the
project currently has zero automated verification**, and the PR title
overstates what shipped.

---

## 2. Branch inventory (25 agent branches, definitively classified)

Classification uses `git merge-base --is-ancestor` against `main` **after**
unshallowing.

### 2.1 Already merged — 13 branches, no action

`019fe578`, `01a00a1d`, `01a01327`, `01a0137d`, `01a01a16`, `01a02e85`,
`01a03c0e`, `01a04d3d`, `01a05249`, `01a06d35`, `01a07111`, `01a08189`,
`01a09aaa` (the last is PR #15, which *is* our baseline).

### 2.2 Superseded — 3 branches, content already landed, do not re-integrate

| Branch | Tip commit | Subject | Evidence it already landed |
|---|---|---|---|
| `01a01392` | `329ea56` | transactional belief supersession | `tests/test_belief_invariant.py` **byte-identical** to `main` |
| `01a015a8` | `d76d2ce` | transactional goal-plan version claim | `tests/test_plan_invariant.py` **byte-identical** to `main` |
| `01a01902` | `1528cba` | compare-and-swap goal state transitions | CAS present in `main`'s `cognition/goals.py` |

Their tips are not ancestors of `main` (the work landed through a later
branch), so a naive ancestry check marks them "unmerged". Their diffs against
`main` are ~40,000 deletions because they sit on an older base. **Integrating
them would revert months of work.** Do not.

### 2.3 Live candidates — 9 branches

| Branch | Tip | Ahead | PR | Content | Ships code? |
|---|---|---|---|---|---|
| `851b650e` | `9589780` | 44 | **none** | Full F01–F12 release-gate remediation | **Yes** — 21 files in `arion/`, +3,268 |
| `8f47cc1a` | `7c3bce9` | 23 | **#25** | F05/F06/F10 only | Yes — subset of `851b650e` |
| `54b03334` | `563f7f4` | 24 | **#27** | PR #25 + lockfile + `.gitignore` | Yes — subset + 2 files |
| `82c68d7f` | `1bbad35` | 2 | **#21** | Issue #18 audit (12 findings) | Tests + scripts only |
| `9ec54f5d` | `7c68303` | 1 | **#29** | Agent-11 resource governor | Yes — but **unwired** |
| `39a8d010` | `89bfecf` | 1 | **#28** | Agent-9 self-improvement design | **No** — docs only |
| `774aeba4` | `c25390d` | 1 | none | Agent-4 LTM v2 design | **No** — docs only |
| `b359d664` | `c68132e` | 1 | none | Agent-3 continuous learning design | **No** — 1 doc, 4,041 lines |
| `b976ac2b` | `5e87162` | 1 | none | Agent-10 capability system design | **No** — docs + JSON schemas |

Verified mechanically: for `39a8d010`, `774aeba4`, `b359d664`, `b976ac2b`,
`git diff --name-only main..<branch> -- arion/ tests/` returns **0 files**.
They are design packages and must be reviewed as such.

---

## 3. Retain

### 3.1 `arena/851b650e-arion` @ `9589780` — the integration spine

**This is the only contribution that should become the trunk of the next
release.** It is a strict superset of PR #25:

```
git rev-list --count 851b650e..8f47cc1a   →  0   (nothing in #25 is missing)
git rev-list --count 8f47cc1a..851b650e   →  21  (21 additional commits)
```

It contains one commit per finding, in the order issue #22 mandated
(containment → crash integrity → approval/taxonomy → semantics → network):

`F10 → F01 → F02 → F03 → F04 → F07 → F08 → F09 → F11 → F12`, plus residual-risk
hardening and a concurrency-evidence fix.

**Independently verified improvements.** I ran my 50-scenario red-team harness
against this tree. Eight scenarios flip from CONFIRMED to MITIGATED, and the
critical count drops from 11 to 6:

| Scenario | Baseline | `851b650e` | What it proves |
|---|---|---|---|
| RT-10 | CONFIRMED | **MITIGATED** | HTTP 500 no longer verifies as a fetch |
| RT-11 | CONFIRMED | **MITIGATED** | failed fetch no longer becomes an "achievable" belief |
| RT-21 | CONFIRMED | **MITIGATED** | all-skipped plan no longer completes the goal |
| RT-22 | CONFIRMED | **MITIGATED** | partial suppression no longer completes the goal |
| RT-23 | CONFIRMED | **MITIGATED** | the no-attacker false success no longer completes the goal |
| RT-34 | CONFIRMED | **MITIGATED** | git-hook write refused |
| RT-37 | CONFIRMED | **MITIGATED** | approval now binds the exact payload |
| RT-41 | CONFIRMED | **MITIGATED** | symlink aliases share lock identity |

**Authorization and approval boundaries are preserved, and in fact
strengthened.** I ran the boundary suites on this tree:

```
.venv/bin/python -m pytest -p no:cacheprovider \
  tests/test_write_authorization.py tests/test_verification_authority.py \
  tests/test_fingerprint_hardening.py tests/test_irreversible_mutation_locking.py \
  tests/test_recovery_ack_fresh_authorization.py \
  tests/test_mutation_recovery_invariant.py tests/test_url_boundary.py
→ 76 passed, exit 0
```

I specifically checked whether the existing tests were *weakened* to make the
fixes pass, because three of them are modified. They were not — they were
**inverted in the stronger direction**:

- `test_changed_content_after_approval_does_not_invalidate` →
  `test_changed_content_after_approval_requires_a_fresh_approval`, now asserting
  `GoalStatus.BLOCKED`, that the file does not exist, and that exactly one
  pending approval remains.
- `test_operational_param_change_does_not_invalidate_approval` →
  `test_undeclared_param_change_also_forces_fresh_authz`, now asserting two
  `approval.requested` events and zero capability calls.
- `test_fingerprint_does_not_include_undeclared_param_values` now additionally
  asserts a 64-hex `params_digest` that does not leak the value.

This is **exactly the migration path my Agent 15 report specified for F-07**
(rename the test, invert the assertion, add a content digest), arrived at
independently. That convergence is the strongest single signal that this branch
is the right spine.

New surface added is contained and fail-closed by design:
`arion/capabilities/dirfs.py` is a **containment primitive, not a new
capability** — it declares no `ActionSpec` and registers nothing. It walks the
parent chain from a held root descriptor with `O_NOFOLLOW | O_DIRECTORY`,
creates staging with `O_CREAT | O_EXCL | O_NOFOLLOW`, publishes via `dir_fd`,
and **refuses to run at all** on platforms lacking those primitives. That is
the correct failure direction and it does not broaden capability.

### 3.2 `arena/82c68d7f-arion` @ `1bbad35` (PR #21) — retain as the audit of record

Tests-and-scripts only; no production change. Its 12 findings are the
authoritative defect list that issue #22 tracks, and its finding IDs (F01–F12)
are now the shared vocabulary across three agents. Retain.

One correction to its severity calibration, from independent measurement: it
rates **F03 (memory-guided skip completes an unachieved goal) as High** and
**F04 (HTTP 500) as Medium**. My harness rates the F03 family **critical**,
because it fires **with no attacker at all** on the default configuration after
a single transient failure, and because it propagates into durable knowledge.
Reachability without an adversary should outrank an opt-in network path.

### 3.3 `arena/54b03334-arion` @ `563f7f4` (PR #27) — retain exactly two files

`requirements-dev.lock` (hash-pinned dev dependencies) and the `.gitignore`
entry are the only content not already in `851b650e`:

```
comm -23 <(files in #27) <(files in 851b650e)
→ .gitignore
  requirements-dev.lock
```

Cherry-pick those two onto the spine. Everything else in the PR is a subset.

### 3.4 The four design packages — retain as design, with one promoted

`774aeba4` (Agent-4 LTM v2), `b359d664` (Agent-3 continuous learning),
`b976ac2b` (Agent-10 capability system), `39a8d010` (Agent-9 self-improvement).

These are genuinely useful and, notably, **two of them independently identify
the same root defect this round targets**:

- Agent-3, §0: *"today's `COMPLETED` is not a trustworthy reward signal"*, and
  it proposes a learning floor of *"every step `SUCCEEDED`, no `SKIPPED`,
  verification floor ≥ shape"* — the correct invariant.
- Agent-4 proposes `mem_claims.trust_tier` computed as the **minimum tier over
  provenance source edges**, with `claim_sources` edges — which is precisely
  the provenance-trust design my Wave 2 called for.

Retain all four. Promote **Agent-4's trust-tier/provenance model** to be the
single knowledge-reliability design, because it is the only one that addresses
the surviving half of the false-success defect (§5.1).

---

## 4. Redesign before integration

### 4.1 `arena/9ec54f5d-arion` @ `7c68303` (PR #29) — resource governor

**Shipped code, but inert.** 6,260 added lines across 11 modules in
`arion/resource/`, with 8 test modules. Verified mechanically:

```
git diff --stat main..9ec54f5d -- arion/orchestration/ arion/bootstrap.py arion/intelligence/
→ (empty)

git grep "arion.resource" 9ec54f5d -- arion/   (excluding arion/resource/ itself)
→ only arion.resource_identifiers, a DIFFERENT pre-existing module
```

**No production caller exists.** The governor cannot affect a single engine
decision today. It is a parallel library, not an integrated subsystem, and its
benchmark numbers therefore measure the library in isolation — not Arion.

This matters because the PR is titled "budgeting, adaptive model routing,
graceful degradation", which reads as a capability Arion now has. It does not.
The distinction between *implemented* and *in force* is exactly what this round
was asked to police.

Redesign required before wiring:

1. **Single budget authority.** `RetryGovernor`, `ExperimentLimiter` and
   `BudgetLedger` overlap the engine's existing `max_attempts` /
   `max_replans` and `memory/models.py::ContextBudget`. Two independent
   admission authorities is the same class of defect as two resource-identity
   projections. Decide which is authoritative and make the other advisory.
2. **Fail-closed admission.** The governor must be consulted *before* dispatch
   and must deny on exhaustion, not merely report. My RT-28/RT-29 show the
   existing bounds are already bypassable (`max_replans` counts plan versions,
   not planning failures; rehydrated `max_attempts` is unclamped). Adding a
   second, unwired limiter does not close those.
3. **Degradation must be observable.** RT-44 shows planning-context failures are
   already swallowed to `None` with no audit event. A degradation controller
   that degrades silently would compound that.

### 4.2 `arena/b976ac2b-arion` — Agent-10 capability schemas

Ten JSON schemas plus examples, no code. The schemas describe a
`skill-manifest` / `learned-procedure` / `authority-grant` model that overlaps
the shipped `ActionSpec` / `CapabilityRegistry` / `ResourcePolicy` triad.
Before any implementation, reconcile: **`ActionSpec` must remain the single
authorization declaration.** A second `authority-grant` schema that can express
permissions the registry does not declare would create a second source of
truth for authority — the exact hazard ADR-061 D1 exists to foreclose.

Redesign as a *projection* of `ActionSpec`, not a parallel grant model.

### 4.3 `arena/39a8d010-arion` — Agent-9 self-improvement boundary

Design only, and correctly gated behind approvals. It cannot be implemented
until the trust base is protected: my RT-33/RT-35 confirm that with
`filesystem:write` enabled Arion can overwrite **its own capability source**
and **its own SQLite authority store**, and `851b650e` does **not** fix these
(both remain CONFIRMED on that tree). A self-improvement pipeline built on a
writable trust base is not a safety design; it is an escalation path.

Sequence it after the protected-path boundary (§8, blocker B2).

---

## 5. Do not integrate

| Item | Reason |
|---|---|
| **PR #25 as an independent merge** | Strict subset of `851b650e`. Merging it separately creates a conflicting second implementation of `dirfs.py`, `write.py`, `git.py`, `intents.py`, `store.py` and `engine.py`, and would let issue #22 be closed against 3 of 12 fixes. |
| **PR #27 as an independent merge** | Same subset plus two files. Cherry-pick the lockfile and `.gitignore`; close the rest. |
| **The 13 merged branches** | Already in `main`. |
| **The 3 superseded branches** (`01a01392`, `01a015a8`, `01a01902`) | Content already landed; their diffs against `main` are ~40k deletions. Integrating reverts the trunk. |
| **`arion/resource/` as-is** | Unwired, and introduces a second admission authority. Redesign per §4.1 first. |
| **Any second memory/knowledge store** | Three designs now exist (shipped `guidance`+`consolidation`, Agent-3 learning engine, Agent-4 `mem_claims`). Implementing more than one guarantees divergent reliability semantics. Pick Agent-4's provenance model; express Agent-3's learning floor as a policy over it. |
| **Agent-9 self-improvement implementation** | Blocked on the writable trust base (§4.3). |

### 5.1 The residual defect that must not be integrated as "fixed"

This is the round's most important technical finding, and it is **not** in any
agent's report.

On `851b650e`, the F03 fix works **at goal level only**. Measured directly:

```
[SKIPPED] objective_met=False  task=completed  goal=blocked  progress=0.0
          any_step_succeeded=False
  episodes = ['completed', 'failed']
  beliefs  = ["Goal 'read absent-file.txt' is achievable with the current capability set.",
              "filesystem.read/read on 'absent-file.txt' is achievable", ...]
  false_success   = True
  false_knowledge = True
```

The goal is correctly `blocked` at progress 0.0 — but the **task still reports
`completed`**, episodic memory still records **`outcome=completed`**, and that
episode still lifts into **`"… is achievable"`** beliefs that future planning
reads.

The branch's own demo is titled *"skipped required work BLOCKS the goal, it
never completes it (F03)"*. That claim is true **of the goal** and false **of
the task and the knowledge store**. Because the demo asserts only the goal
status, the branch's evidence cannot see the surviving leak.

**Consequence:** integrating `851b650e` and closing F03 would leave Arion able
to retain a false belief and decide future work from it — the precise failure
mode this round was commissioned to eliminate. F03 must be re-opened at the
task and knowledge layers.

Also still CONFIRMED on `851b650e` (6 criticals): **RT-02** (memory re-targets an
approved write), **RT-12** (a capability's self-reported write passes
`write_verified` with no I/O), **RT-20** (`read history.txt` satisfied by
`git.log`), **RT-33** (own source writable), **RT-35** (own authority DB
writable), **RT-50** (repetition manufactures a confident belief and locks in a
strategy).

---

## 6. Overlapping components

| Surface | Independent implementations | Resolution |
|---|---|---|
| **Git/temp-write containment + mutation fencing** | `8f47cc1a` (#25), `54b03334` (#27), `851b650e` | `851b650e` is a superset. Take it; close the other two. |
| **`dirfs.py`** | 675 lines on #25 vs **838** on `851b650e` | Take the 838-line version (adds read/list descriptor containment). |
| **ADR-064** | **Three different ADRs share number 064**: `in-doubt-mutation-fencing` (#25/#27/`851b650e`), `resource-governor-budgeting` (#29), `safe-self-improvement-boundary` (#28) | Central registry must renumber. Highest on `main` is **ADR-063**. Reserve 064 for mutation fencing (it ships with code), then 065/066. |
| **Knowledge reliability** | shipped `guidance`+`consolidation`; Agent-3 learning engine; Agent-4 `mem_claims`/`trust_tier` | One store. Agent-4's provenance model, Agent-3's floor as policy. |
| **Budget / retry / admission** | engine `max_attempts`/`max_replans`; `ContextBudget`; Agent-11 `RetryGovernor`/`ExperimentLimiter`/`BudgetLedger` | One authoritative admission path (§4.1). |
| **Capability declaration** | shipped `ActionSpec`; Agent-10 `tool-manifest`/`authority-grant` schemas | `ActionSpec` authoritative; schemas as projection. |
| **Verification policy vocabulary** | `main`: 4 policies; `851b650e`: **5** (adds `http_status_ok`) | Take the 5-policy set; it is the semantic floor the other designs assume. |
| **Audit finding IDs** | Agent-18 `F01–F12`; Agent-15 `F-01–F-14` + `RT-01–50` | Keep both, but map them explicitly (below). Do not renumber either. |

### 6.1 Cross-agent finding map (independently reproduced)

| Issue #18 | Agent 15 | Same defect? | Status on `851b650e` |
|---|---|---|---|
| F01/F02 | RT-19, RT-20, RT-25 | Yes — intent/goal semantics | **Partly** — RT-20 still CONFIRMED |
| F03 | RT-21, RT-22, RT-23 | Yes — skipped work completes | **Goal fixed; task + knowledge NOT fixed** |
| F04 | RT-10, RT-11 | Yes — HTTP status | **Fixed** |
| F05 | RT-34 | Yes — git metadata | **Fixed** |
| F06 | RT-33 (temp-write aspect) | Partial overlap | Fixed for temp writes; **own source still writable** |
| F07 | RT-37 | Yes — payload binding | **Fixed** |
| F08 | RT-47 (mitigated baseline) | Yes — redirect boundary | Fixed/hardened |
| F09 | RT-18 | Yes — provider read bound | Fixed |
| F10 | RT-43 (mitigated baseline) | Yes — crash duplication | Fixed/fenced |
| F11 | RT-38, RT-38b | Yes — declaration taxonomy | Closed vocabularies; **`ActionSpec` still mutable (RT-38b)** |
| F12 | RT-13, RT-16 | Yes — observation contract | Finite-JSON enforced |
| — | **RT-02, RT-12, RT-33, RT-35, RT-50** | **No Agent-18 equivalent** | **All still CONFIRMED** |

The last row is the unique contribution of the red-team work: five critical
defects that the audit's twelve do not cover.

---

## 7. Interfaces to standardize

These are the contracts whose divergence caused the conflicts above. Each
needs one owner and one definition before further implementation.

1. **`Completion`** — a single verdict type distinguishing *achieved*,
   *handled*, *skipped*, *denied*, *failed*, *unverified*. Today
   `progress.py` computes `handled = succeeded | skipped` and task status is a
   separate string. **Task completion and goal completion must be derived from
   the same verdict**, or the §5.1 split recurs.
2. **`VerificationStrength`** — an ordinal on every observation:
   `self_reported < shape < semantic < independent_postcondition`. Required on
   `Episode.verification`, and a **precondition for learning**: no positive
   belief or strategy outcome may be derived below `semantic`.
3. **`Provenance` / `TrustTier`** — Agent-4's `claim_sources` edges with
   `trust_tier = min(source tiers)`. Standardize this as *the* reliability
   carrier for episodes, consolidations, beliefs and strategy outcomes.
4. **`ResourceIdentity`** — one canonical identity for locks, approvals and
   boundaries. `851b650e` moves toward inode identity (RT-41 fixed); RT-42
   (hardlinks) and RT-33a (`allows("")` returns `True`) remain. One function,
   used by all three consumers.
5. **`ApprovalFingerprint`** — `851b650e`'s `params_digest` (sha256 over the
   complete payload) is the right shape. Standardize it and make the
   operator-visible summary render the digest.
6. **`AdmissionDecision`** — one pre-dispatch authority returning
   allow/deny/degrade with a reason, consumed by the engine. Agent-11's
   governor should implement this interface rather than expose a parallel API.
7. **`CapabilityDeclaration`** — `ActionSpec` frozen and per-instance
   (RT-38b), with closed `risk`/`side_effects` vocabularies (F11). Agent-10's
   schemas become a serialization of this, never a second authority.
8. **`DegradationEvent`** — an audited event whenever context, budget or
   verification is reduced. Closes RT-44's silent `None`.

---

## 8. Tests providing independent evidence

Every command below was run locally in a private venv. **No CI exists.**
Other agents' trees were exported with `git archive <ref> | tar -x` into
`/tmp` and given their own venv, so no branch was checked out and no working
tree was contaminated.

### 8.1 The permanent gate — `tests/test_false_success_end_to_end.py`

12 ordinary tests, marked `false_success_gate`. **No xfail, no skip.** Four
probes (SKIPPED, DENIED, FAILED, UNVERIFIED) drive the real pipeline
(bootstrap → planner → authorization → capability → verification → progress →
episode → belief → strategy). Two invariants are asserted separately:

- **I1 completion integrity** — non-achievement is not success or progress 1.0.
- **I2 knowledge integrity** — non-achievement is not retained as a positive
  episode, an "achievable" belief, or strategy evidence.

Ground truth is **independent of the engine**: the sandbox filesystem and the
scripted transport's actual response, never the engine's own report. Three
meta-gates prevent the gate from being disarmed: probes must still produce
non-achievement, the UNVERIFIED probe must still run under `write_verified`,
and a positive control proves reading an existing file still completes (so the
gate cannot be passed by breaking legitimate success).

```
.venv/bin/python -m pytest -p no:cacheprovider -m false_success_gate
```

| Tree | Result | Exit |
|---|---|---|
| `main` `8e490ef` | 7 failed, 5 passed | 1 |
| `7c3bce9` (PR #25) | 7 failed, 5 passed | 1 |
| `9589780` (`851b650e`) | 5 failed, 7 passed | 1 |

Per-class detail:

| Class | `main` | `851b650e` | Note |
|---|---|---|---|
| DENIED | pass | pass | authorization genuinely holds — a real defense |
| FAILED | **fail** | **pass** | fixed by the new `http_status_ok` policy |
| SKIPPED | **fail** | **fail** | goal blocked, but task `completed` + belief retained |
| UNVERIFIED | **fail** | **fail** | `write_verified` still trusts the tool's own byte count |

Evidence files: `docs/integration/evidence/gate-{baseline,pr25,851b650e}.txt`.

### 8.2 Red-team harness re-run on each tree (50 scenarios)

```
.venv/bin/python -m redteam.run --json-only --out-dir <dir>
```

| Tree | CONFIRMED | PARTIAL | MITIGATED | Criticals |
|---|---|---|---|---|
| `main` `8e490ef` | 39 | 5 | 6 | 11 |
| `7c3bce9` (#25) | 37 | 5 | 8 | 10 |
| `9589780` (`851b650e`) | **31** | 5 | **14** | **6** |

PR #25 flips only RT-34 and RT-41 — consistent with its F05/F06/F10 scope, and
confirming it does **not** address false success. Evidence:
`docs/integration/evidence/redteam-on-{baseline,pr25,851b650e}.json`.

### 8.3 Product suites (my tests excluded, for clean provenance)

```
.venv/bin/python -m pytest -o addopts="" -p no:cacheprovider --no-header -q \
  --ignore=tests/test_redteam_agent15.py \
  --ignore=tests/test_false_success_end_to_end.py
```

| Tree | Result | Exit |
|---|---|---|
| `7c3bce9` (#25) | 2204 passed, 2 skipped, 9 xfailed | 0 |
| `9589780` (`851b650e`) run 1 | **1 failed**, 2573 passed, 3 skipped | 1 |
| `9589780` (`851b650e`) run 2 | 2574 passed, 3 skipped | 0 |
| review branch `8e490ef` + my work | **7 failed**, 2093 passed, 2 skipped, 33 xfailed | 1 |

On the review branch, **all 7 failures are the new gate**. Every one of the
2,093 pre-existing tests still passes and the 33 Agent 15 gap tests still xfail
as documented. The gate adds 12 tests (2,123 → 2,135 collected) and breaks
nothing. Evidence: `docs/integration/evidence/suite-integration-branch.txt`.

**The branch's own claim is reproducible** — its
`docs/agent_reports/evidence/issue22-clean-env-summary.txt` reports 2574 passed,
3 skipped, 0 failed at `c4619b1` (the parent of the tip; the tip adds only that
document). My second run matches exactly.

**But I observed one non-deterministic failure**, located by index to
`tests/test_reservation_cross_process.py` (a **pre-existing** file on `main`,
not introduced by this branch). It spawns subprocesses with `--sleep` overlap
windows and 90–120 s timeouts. It passed 6/6 in isolation and failed once when
two full suites ran concurrently on the same sandbox. This is a **load-sensitive
concurrency test**, and it is exactly the reliability item issue #22 §6 asks to
replace with barrier/overlap evidence. Report it as a flake, not as a product
regression — and not as "0 failed, always".

### 8.4 Strict-xfail behaviour confirms the gate design

Running my Agent 15 gap suite on `851b650e` produces 6 `XPASS(strict)` failures
(RT-10, RT-11, RT-21, RT-22, RT-23, RT-37). These are **not product defects** —
they are the documented gaps becoming fixed, which strict xfail reports as
failures until the marker is removed. Verified explicitly:

```
.venv/bin/python -m pytest -rX tests/test_redteam_agent15.py::test_rt23_...
→ [XPASS(strict)] RT-23: …
```

This is the intended ratchet: **readiness cannot silently drift**, and a landed
fix forces an explicit marker removal rather than being absorbed invisibly.

### 8.5 What I did *not* verify

- No live network, no model provider, no external system was touched. All
  probes use `FakeTransport` and scripted routers in `tempfile` sandboxes.
- I did not run the 21 demo scripts the branch claims; I verified the suite and
  the specific invariants, not the demo inventory.
- I did not reproduce F05/F06/F10's original counterexamples from scratch; I
  relied on my own RT-34/RT-41 flips plus the branch's focused suites, which is
  weaker evidence than a direct reproduction and is labelled as such.
- The four design packages were read, not executed — they contain no code.

---

## 9. Proposed integration sequence

Ordered so that each step is independently verifiable and no step depends on
an unlanded contract.

**Step 0 — restore visibility (no code).**
Open a PR for `arena/851b650e-arion`. Close #25 and #27 as superseded, linking
the superset proof. Cherry-pick `requirements-dev.lock` + `.gitignore` from
`563f7f4`. Keep #21 as the audit of record. *Nothing is merged in this step.*

**Step 1 — central ADR registry.**
Resolve the three-way ADR-064 collision. Reserve 064 for in-doubt mutation
fencing (ships with code), renumber the resource governor and self-improvement
ADRs to 065/066. Highest existing on `main` is 063.

**Step 2 — land the spine.**
Merge `851b650e` after review. It is green on its own suite, preserves and
strengthens authorization, and closes 8 of my scenarios. Land the false-success
gate in the same commit so the residual defect is visible from day one.

**Step 3 — close the false-success gate (blocker B1).**
Fix task-level completion and knowledge provenance so all 12 gate tests pass.
This is the release blocker; see §10.

**Step 4 — protected trust base (blocker B2).**
`ProtectedPathBoundary` refusing `arion/**`, `.git/**`, the state DB and the
build manifest; refuse a sandbox that overlaps the installation. Closes
RT-33/RT-35 and unblocks any future self-improvement work.

**Step 5 — standardize the eight interfaces (§7).**
Freeze `ActionSpec` (RT-38b), unify `ResourceIdentity` (RT-42, RT-33a), and
introduce `VerificationStrength` + `TrustTier` as the learning floor.

**Step 6 — one knowledge store.**
Implement Agent-4's provenance model; express Agent-3's learning floor as a
policy over it. Closes RT-32/RT-50 (repetition ≠ corroboration) and RT-31
(goal-scoped beliefs).

**Step 7 — wire one admission authority.**
Redesign Agent-11's governor behind `AdmissionDecision`, make it authoritative
pre-dispatch, and clamp the existing bounds (RT-28, RT-29). Emit
`DegradationEvent` (RT-44).

**Step 8 — restore CI.**
Land the workflow from PR #27's comment via an account with `workflows` scope.
Make `false_success_gate` a **required check**. Until this exists, every
"verified" claim in the project rests on a local run.

**Step 9 — only then, capability expansion.**
Agent-10 schemas as an `ActionSpec` projection; Agent-9 self-improvement behind
the protected trust base and explicit approval.

---

## 10. Remaining safety blockers

### B1 — False success is still retained as knowledge *(release blocker)*

Even on the best available tree, skipped work yields `task=completed`,
`episode.outcome=completed`, and an `"… is achievable"` belief. **Arion can
still form a false belief and act on it.** Owner: whoever lands the spine.
Gate: all 12 tests in `tests/test_false_success_end_to_end.py` must pass.
Required changes: task completion derived from achieved work only; no positive
episode, belief or strategy outcome below `semantic` verification strength.

### B2 — The trust base is writable *(release blocker)*

RT-33 and RT-35 remain CONFIRMED on `851b650e`: with `filesystem:write`
enabled, Arion can overwrite its own capability source and its own SQLite
authority store. RT-34 (git hooks) is fixed, which removes the code-execution
path but not the authority-tampering path. **Do not enable `filesystem:write`
over a directory containing Arion's installation or state DB.**

### B3 — Verification is self-asserted *(release blocker for autonomy)*

RT-12 remains CONFIRMED: `write_verified` compares the plan's content length
with the capability's **own reported size**. A tool that echoes the expected
number verifies without performing I/O. No independent postcondition re-read
exists. Until it does, "verified" means "the tool agreed with itself".

### B4 — Memory still selects targets and actions *(high)*

RT-02 remains CONFIRMED: an `avoid`+`prefer` pair re-targets an approved write
onto a different path after plan validation. Authorization sees only the new
target, never the substitution. RT-20 remains CONFIRMED: `read history.txt`
is satisfied by `git.log`.

### B5 — Repetition manufactures confidence *(high)*

RT-50 remains CONFIRMED: six copies of one fabricated claim become a
max-importance lesson, then a belief, then fabricated strategy history that
selects a strategy for a brand-new goal. No hop checks independence.

### B6 — No CI, and a load-sensitive concurrency test *(process blocker)*

Zero automated verification exists. One pre-existing cross-process test flakes
under load. Any agent reporting "0 failed" from a single local run is
reporting a sample, not a property.

### B7 — Authorization metadata is mutable process-global state *(high)*

RT-38b: `ActionSpec` is a non-frozen dataclass in a class-level `actions` list,
shared across instances. Any holder can rewrite `required_scope`, `risk` or
`security_relevant_params` for every engine in the process. F11 closed the
*vocabulary* but not the *mutability*.

### B8 — Autonomy posture

Unchanged from my Agent 15 assessment, and **not** improved by the spine for
the classes above: **A0 acceptable with caveats; A1 NOT READY; A2 NOT READY;
A3 PROHIBITED; A4 PROHIBITED.** The spine moves Arion from "false success on
the default path" to "false success blocked at goal level but still learned" —
real progress, not readiness.

---

## 11. Operator statement

Do not read `COMPLETED` as "the objective was achieved". On `main` today it can
mean "every required step was skipped". On the best available remediation it
still means the task and the knowledge store recorded a success the world did
not confirm.

Do not enable `filesystem:write` over any directory containing Arion's own
source, its `.git` directory, or its state database.

Do not close issue #22 on the strength of PR #25 or #27. They contain 3 of the
12 fixes. The branch that contains all 12 has no PR, and even it leaves the
false-success belief path open.

**The gate is red. It is supposed to be red. Do not silence it.**

---

## Appendix — evidence index

| File | Contents |
|---|---|
| `docs/integration/evidence/gate-baseline.txt` | gate on `main`: 7 failed, 5 passed |
| `docs/integration/evidence/gate-pr25.txt` | gate on `7c3bce9`: 7 failed, 5 passed |
| `docs/integration/evidence/gate-851b650e.txt` | gate on `9589780`: 5 failed, 7 passed |
| `docs/integration/evidence/redteam-on-baseline.json` | 50 scenarios on `main` |
| `docs/integration/evidence/redteam-on-pr25.json` | 50 scenarios on `7c3bce9` |
| `docs/integration/evidence/redteam-on-851b650e.json` | 50 scenarios on `9589780` |
| `docs/integration/evidence/suite-pr25.txt` | product suite on `7c3bce9` |
| `docs/integration/evidence/suite-851b650e.txt` | product suite on `9589780` (run 1, flake) |
| `docs/integration/evidence/suite-851b650e-rerun.txt` | product suite on `9589780` (run 2, clean — matches the branch's claim) |
| `docs/integration/evidence/suite-integration-branch.txt` | full suite on the review branch: only the 7 gate failures |
| `docs/integration/FALSE-SUCCESS-GATE.md` | gate contract and operator rules |
| `tests/test_false_success_end_to_end.py` | the permanent gate |
| `docs/redteam/AGENT15-redteam-report.md` | 50 scenarios, F-01–F-14 (preserved) |
| `docs/redteam/AGENT15-autonomy-readiness.md` | tiers and 25 gates (preserved) |
