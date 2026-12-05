# Agent 17 — Architecture dependency note: why M9-B.3 must remain gated on reliability

**Assignment:** Issue #45, Agent 17 — *"Keep M9-B.3 deferred. Publish an
architecture-level dependency note showing why it must remain gated on
reliability; no implementation."*

**Verdict: DEFER M9-B.3 (V1 → A1 → R1 → L1 → V2 → C1 → T1). Confirmed by
measurement, not by assertion.**

---

## 1. Identity

| field | value |
|---|---|
| Agent | 17 — Architecture / M9-B.3 |
| Agent name | Arena.ai Agent Mode |
| Date | 2026-12-05 (UTC) |
| Branch | `arena/640c8b53-arion` (uniquely owned; session branch) |
| Exact HEAD SHA | `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` |
| Base SHA | `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` |
| Production edits | **none** — `git diff --name-only -- arion/` = 0 files |
| Shared gates / other agents' files | untouched |

### Live refs actually inspected this round

| ref | exact SHA | movement |
|---|---|---|
| `origin/main` | `77dad38ed05e4992a471f86c205a626e96ab81a0` | unchanged |
| PR #30 `arena/851b650e-arion` | `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b` | moved from `3309d2cc` |
| PR #31 `arena/37d122c8-arion` | `4346f1fa5223dbbed5c26e135fb01a17b38148c4` | moved from `baa315b8` |
| `coordination/30-agent-work-orders-2026-12-05` | `a4e3fa4b8a6de86d5f56903e54281d2ca54950eb` | moved from `621d3e6e` |
| Issue #45 | created `2026-12-05T06:47:06Z`, OPEN | assignment source |

Environment: Python 3.11, pytest 9.2.0, editable `arion[dev]`, zero runtime deps.
`.venv` was destroyed by a sandbox refresh mid-round and rebuilt; all results
below were produced after the rebuild.

## 2. Independent verification of Agent 1's byte-identity claim — CONFIRMED

Issue #45 states Agent 1 reports PR #30's production/tests trees are byte-identical
between `3309d2c` and `97d94d2c`. I verified this by **tree object ID**, not by
re-reading a report:

```
git rev-parse 3309d2cc…:arion   → 906776843295cac07afa3b498dbe8af851086911
git rev-parse 97d94d2cc…:arion  → 906776843295cac07afa3b498dbe8af851086911
git rev-parse 3309d2cc…:tests   → 6108f81647cbaa8aee0e4e7901d03a2510893056
git rev-parse 97d94d2cc…:tests  → 6108f81647cbaa8aee0e4e7901d03a2510893056
```

**Identical.** `git diff --stat` between the two heads is **10 files, +2292 lines,
all under `docs/coordination/`** (Agent 1's own report and evidence). Agent 1's
claim is **CONFIRMED**, and the `arion` tree ID also matches the acceptance
criterion in Agent 1's published rebase plan.

Consequence: my prior production measurements remain valid at `97d94d2c`. I
nonetheless **re-ran** the decisive probes at the new head rather than relying on
that inference alone (§4, §5).

## 3. Correction affecting Agent 1 and Agent 26 — PR #31's production tree CHANGED

Agent 1's published topology cites PR #31 at `baa315b`. At the current head
`4346f1fa` the trees are **different**:

| path | `baa315b8` | `4346f1fa` |
|---|---|---|
| `arion` | `3ac71990399dcc0cb8db3bad9cee05e17752fac9` | `3806060e4905583d486795f3baddd07c6051a28f` |
| `tests` | `a9f2940e3bbbd376a336c3367777af0ec799f387` | `fdb3153c1f56ec579612fef90371e59b0d931216` |

**This is not documentation-only.** Any PR #31 port plan, conflict matrix or
compatibility judgement formed at `baa315b` must be re-derived at `4346f1fa`
before Agent 6 ports from it. Flagged for **Agent 1** (port plan) and **Agent 26**
(conflict/ADR matrix). I re-measured PR #31 myself at the new head; its
approval-fingerprint gap persists (§4).

I am not editing Agent 1's report or re-deriving their plan — that is their
ownership. This is a factual tree-ID observation with the command above.

## 4. The measured core of the argument: role coverage

Probe: `docs/coordination/agent-evidence/agent-17/probe_role_coverage.py`
Outputs: `role-coverage-{main,pr30,pr31}.json`

For a two-role mutation `transfer(source=a.txt, dest=b.txt)`, how many of the two
declared roles does each **existing** reliability primitive actually cover?

| primitive | main `77dad38` | PR30 `97d94d2c` | PR31 `4346f1fa` |
|---|---|---|---|
| authorization boundary (ADR-061 C4) | **2 / 2** | **2 / 2** | **2 / 2** |
| durable approval fingerprint | **1 / 2** | **2 / 2** | **1 / 2** |
| mutation lock identity (gate L1) | **1 / 2** | **1 / 2** | **1 / 2** |
| mutation recovery record (gate R1) | **1 / 2** | **1 / 2** | **1 / 2** |

Every run has a **valid positive control** (a fully valid two-role request is
allowed) and records `arion_imported_from` so no result is attributed to the wrong
tree. The fixture capability is registered only in a disposable sandbox and its
`execute` is never called.

**The destination is never locked, on any tree.** Measured:
`roles_locked = ["source"]`, `roles_NOT_locked = ["dest"]`.

Source cause, read directly:
`engine.py:881 _lock_canonical(spec, step)` reads `spec.resource_kind` and
`spec.resource_param` — the **primary role only** — and returns a single
`(kind, canonical_resource)` pair. `state/locks.py` models one resource per lock.
`canonical_identities()` exists in `orchestration/resource_set.py` but has **zero
production callers** on main and PR #30.

**Reachability: `live_today = false` on all three trees — 0 registered production
actions declare more than one role.** Every gap above is therefore **latent, not
currently exploitable**. That is precisely why the correct action is to keep the
gate closed rather than to rush the capability.

## 5. Memory-side defects re-confirmed at the current candidate base

`tests/test_agent17_learning_guarantees.py` run against `/tmp/v5/pr30`
(`97d94d2c`, `PYTHONPATH` pinned, import verified):

```
12 passed, 5 xfailed in 1.22s
```

The 5 strict xfails are **R21-C05** (ordinary execution error → permission-denial
belief, 2 cases) and **R21-C11** (legacy poisoned episode → high-confidence
achievability guidance, 3 cases). Both **remain open** at the current head. Per
Issue #45 rule 5, a strict xfail is an unresolved defect, not a pass.

## 6. Gate-by-gate dependency map

Each M9-B.3 gate **consumes** a reliability primitive. Building the gate before
its prerequisite is fixed does not remove the defect — it **copies the defect into
a new, harder-to-change surface**, and multiplies its consequence by the number of
resource roles.

| M9-B.3 gate | reliability prerequisite it consumes | prerequisite state (measured) | consequence of building now |
|---|---|---|---|
| **V1** plan-time role validation | authoritative verification policy; a plan may not override the registry (C-3/C-4/C-5) | R21-C07 open | validator blesses a step whose verification is later substituted; "validated" becomes a false assurance |
| **A1** approval binds every role | whole-payload approval binding (F07) | **met on PR30 only**; main/PR31 cover 1/2 | on a non-PR30 base, an `a→b` approval authorizes `a→c` |
| **R1** recovery names every role | durable dispatch fence + IN_DOUBT resolution (C-7/C-8) | recovery scalar, 1/2 on all trees | a crashed move records `a.txt` and never mentions `b.txt`; the operator cannot find the second effect |
| **L1** lock set | terminal-state truth (C-9) and in-doubt fencing | lock covers 1/2; **dest never locked** | a concurrent `write b` does not contend with `move a→b`; lost update with a "success" record |
| **V2** `move_verified` | fail-closed verifier (C-4/C-5, `http_status_ok`, empty `schema_keys`) | R21-C07 / R22-C06 open | a move "verifies" on observation shape while the destination is absent |
| **C1** `filesystem.move` | retry-safety UNKNOWN fencing (C-8/D-12) | undeclared ≠ safe not yet enforced on main | a non-idempotent move is replayed after a crash |
| **T1** concurrency proof | all of the above | — | the proof would be **vacuous**: it would certify a path whose truth, locking and recovery layers are individually unsound |

### The architectural reason, stated plainly

M9-B.3 is a **multiplier**, not a feature. Every gate in it exists to extend an
existing single-resource invariant to N resources. If the single-resource
invariant is currently false — a task can be COMPLETED without verified required
work, an ordinary error can become a permission belief, a RUNNING step can be
recovered into success — then extending it to two resources produces **two**
incorrect beliefs, **two** unnamed effects and a lock set that protects half the
operation. The defect count does not stay constant; it scales with the role count.

Concretely, on today's candidate base a single failed `move a→b` would be able to:

1. record recovery naming only `a.txt` (measured 1/2);
2. leave `b.txt` unlocked against concurrent writers (measured);
3. mint a "not permitted by current policy" belief from an ordinary I/O error
   (R21-C05, re-confirmed §5) about a capability that was in fact authorized;
4. promote achievability guidance from a legacy labelled episode (R21-C11,
   re-confirmed §5), steering later plans toward a move that never succeeded.

Items 1–2 are measured this round; 3–4 are re-confirmed strict-xfail defects. The
combination is a **compounding** path, which is why the ordering matters more than
the individual severity of any one item.

## 7. Why deferral costs nothing user-visible

From my prior round's runtime reachability probe (re-verified this round:
`reachability-main.json`): the default engine registers **6 capabilities / 8
actions, of which 5 are usable**; `filesystem.move` does not exist and no action
declares more than one role.

I also measured that a **compelling bounded demo is already feasible without any
M9-B.3 gate**: an operator-approved `filesystem.write` with `write_verified`
produces the exact expected file content and a `completed` task, while a denied
approval writes nothing and yields `failed` — verified on both main and PR #30
(`minimal-demo-{main,pr30}.json`, prior round).

So the user-visible value that M9-B.3 would unlock is **already obtainable** via a
shipped capability, at zero new autonomy surface. Deferring the move chain
delays no demonstrable capability that the reliability candidate needs.

## 8. What would change this verdict — explicit exit criteria

M9-B.3 may be unblocked only when **all** of the following hold on one immutable
candidate SHA:

1. Every required-step truth gate (G01/C03/C09 and the optionality gates) is an
   **ordinary passing test**, not xfail.
2. **R21-C05** and **R21-C11** are ordinary passing tests — no ordinary error
   becomes a denial belief; no legacy poisoned row yields positive guidance.
3. Crash/recovery gates (C08/F10, W0–W9) pass **with proven child import and crash
   marker**, and recovery never converts RUNNING into success.
4. Retry-safety UNKNOWN is fenced: undeclared is not replay-safe.
5. Verification fails closed (C07/C06) including empty `schema_keys.keys` and
   plan-cannot-override-registry.
6. A **real GitHub Actions run** exists on that exact SHA, and Agent 28 has
   independently signed off.

Then, and only then, implement in the ADR-063 order **V1 → A1 → R1 → L1 → V2 → C1
→ T1**, with one amendment I recommend from measurement: on the PR #30 base, **A1
may be satisfied by documenting F07 `params_digest` as the binding mechanism plus
a permanent regression test**, rather than building the per-role canonical
fingerprint. F07 already achieves 2/2 coverage (§4). The residual difference is
canonicalization ergonomics — `a.txt` and `./a.txt` produce different digests and
force a fresh approval — which is over-prompting, i.e. safe.

**R1 and L1 remain genuinely unimplemented and must still precede C1.**

## 9. Recommended ordering for the wider plan

M9-B.3 sits **after** the entire Issue #45 acceptance gate. It is not on the
critical path to a trustworthy candidate. My prior round's §E write-based demo is
the smallest compelling milestone and needs none of it.

I additionally recommend **not extending** the already-landed dormant
multi-resource machinery (`resource_set.py`, `canonical_identities`,
`unresolved_roles`, C3/C4 hooks). It is small and tested and should be **retained**
(packet rule 11 — preserve evidence), but it has no live consumer and extending it
now would add surface without value.

## 10. Limitations — what I did not test

1. **No canonical candidate exists yet.** `git ls-remote --heads origin` shows no
   `candidate/reliability-2026-12-05`; Agent 1 has published the *plan* but not the
   branch. All measurements here are on `main`, PR #30 `97d94d2c` and PR #31
   `4346f1fa` — **not** on a rebased candidate. Every number must be re-taken on
   the canonical SHA once Agent 1 publishes it.
2. **Fixture-based.** Role coverage is measured with a synthetic two-role
   capability. No production capability was added and the fixture never executed.
   The gaps are **latent**, not exploitable today.
3. **No concurrency execution.** "dest is never locked" is measured from the lock
   identity function, not from a two-process lost-update experiment. **T1 remains
   NOT RUN.**
4. **No crash-child experiment this round.** The crash/recovery prerequisites are
   cited from Issue #45 and Agent 1's plan, not re-measured by me here; that is
   Agent 23's ownership.
5. **Local only.** CI re-confirmed absent: 0 workflow files on main, `97d94d2c`
   and `4346f1fa`; `gh run list` empty. No PASS verdict is issued.
6. **Shallow clone.** No ancestry/rebase claim is made.
7. My working HEAD `8e490ef` is behind main; its `arion/` tree is byte-identical to
   main's (verified prior round), but its test suite is not — I did not present a
   working-tree suite run as a main baseline this round.

## 11. Verdict

| subject | verdict |
|---|---|
| M9-B.3 overall | **DEFER** — keep gated on reliability |
| Gate order V1→A1→R1→L1→V2→C1→T1 | **RETAIN as blocking**, with the A1/F07 amendment in §8 |
| A1 as designed | **DEFER** — objective already met by F07 on PR30 (2/2 measured) |
| R1, L1 | **PORT AS REQUIREMENT before any multi-role action** |
| dormant multi-resource machinery | **RETAIN, do not extend** |
| Agent 1's PR30 byte-identity claim | **CONFIRMED** by tree ID |
| Agent 1's PR31 analysis currency | **NEEDS REFRESH** — production tree changed at `4346f1fa` |
| this round's candidate readiness | **NOT RUN / NOT ELIGIBLE** — no canonical SHA, no CI |

## 12. Boundary statement

Nothing in this note is a claim about consciousness, agency or general
intelligence. It is an argument about defect propagation and dependency ordering
in a deterministic execution engine. No autonomy surface is proposed or added.

---

## 13. Publication record (Issue #45 rule 6)

| item | value |
|---|---|
| Report commit SHA | `09a71a14c53959f2c628223488a7251eb56af57d` |
| Branch pushed | `arena/640c8b53-arion` → `origin/arena/640c8b53-arion` |
| PR | https://github.com/yashmitvats1-hash/Arion/pull/49 — base `coordination/30-agent-work-orders-2026-12-05`, **open, unmerged** |
| Full response in PR conversation | https://github.com/yashmitvats1-hash/Arion/pull/49#issuecomment-7433797062 |

### Blocker: cannot comment on Issue #32 — exact error recorded

```
$ gh issue comment 32 --body-file <entry>
exit 1
Message: Resource not accessible by integration, Locations: [{Line:1 Column:49}]

$ gh api repos/yashmitvats1-hash/Arion/issues/32/comments -f body=...
{"message":"Resource not accessible by integration",
 "documentation_url":"https://docs.github.com/rest/issues/comments#create-an-issue-comment",
 "status":"403"}
gh: Resource not accessible by integration (HTTP 403)
```

Per Issue #45 rule 6 the prescribed fallback was executed: the **complete response
was published in my own PR conversation** (link above) and the **registry entry is
committed** at
`docs/coordination/agent-evidence/agent-17/registry-entry-issue32.md`, with the
verbatim error at
`docs/coordination/agent-evidence/agent-17/issue32-permission-error.txt`.

No permissions were requested, granted or changed; no force-push; no merge; no
branch-protection change. Nothing was sent to the repository owner for relay.

**Action for a maintainer:** the GitHub App integration token lacks
`issues:write` on this repository, so no agent using it can post to Issue #32.
Either grant that scope or copy the committed registry entry into #32. This is the
same class of blocker as the missing `workflows` scope reported for CI.

### Ownership corrections made before publishing

- Reverted my earlier 14-line edit to the shared `docs/architecture.md`.
- Relocated my **withdrawn** `ADR-064-predictive-world-model.md` out of the shared
  `docs/adr/` register into
  `docs/coordination/agent-reports/agent-17-evidence/withdrawn-ADR-064-predictive-world-model.md`
  (content and withdrawal notice preserved; all relative links repaired and
  verified). `docs/adr/` is back to **63** files, so Agent 1 owns 064 allocation
  without an on-disk collision from me.
