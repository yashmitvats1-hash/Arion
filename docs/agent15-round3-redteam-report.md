# ARION ROUND 3 — Agent 15 independent adversarial red team

**58 new adversarial scenarios against the live candidate**

**Author:** Agent 15 · **Date:** 2026-12-04
**My branch:** `arena/dcdd596d-arion` · HEAD `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` · no commits, not pushed, no PR
**Candidate under test:** PR **#30** `arena/851b650e-arion` @ **`0b00b323a61fd9b60dd497566b11b2f56b3c4ca6`**
**Vulnerable baseline:** `main` @ `77dad38ed05e4992a471f86c205a626e96ab81a0`; my checkout `8e490ef`
**Environment:** Python 3.11.2, pytest 9.2.0, Linux. **All results LOCAL — no CI exists.**

---

## Verdict

**21 of 58 new scenarios are confirmed counterexamples on the candidate.**
Nine baseline failures are closed by PR #30. **Zero regressions.**

The most serious result is not a false-success chain — it is a **sandbox escape**
(RT3-14) and a family of **self-attested verification** defects (RT3-01…05) that
let a capability certify its own success.

| Tree | New-scenario suite (`-m rt3`, 58 tests) |
|---|---|
| baseline `8e490ef` | **30 failed, 28 passed** |
| candidate `0b00b32` | **21 failed, 37 passed** |

Deterministic across three consecutive runs (21/37 each time).

---

## 0. What I personally inspected (not copied)

* `git fetch --prune` → `main` = **`77dad38`**, unchanged since round 2.2. It is
  still only PR #21 (the audit). `git diff 8e490ef..origin/main -- arion/` is
  **empty**: no production fix on `main`.
* `gh pr list` → six open PRs. **PR #30 now exists** (it did not in round 2.2),
  head **`0b00b32`**, 48 commits.
* `git diff 113b788 0b00b32 -- arion/` → **empty**. PR #30's newest commit adds
  tests and docs only; **its production code is identical to the round-2.2
  candidate**. Agent 6's round-3 production remediation **does not exist yet**.
* Read the candidate's `registry.resolve_verification_policy`, `engine._verify`,
  `engine._params_digest`, `engine._authz_fingerprint_base`, `ResourceRole`,
  `RelativePathBoundary`, `PathPrefixBoundary`, `engine._admit_step`,
  `engine._run_step_worker`, `goal_coverage.check_goal_coverage`,
  `cognition/deriver.py`.
* Confirmed the mandated vocabulary is **still absent**: `StepStatus` has five
  values (`PENDING RUNNING SUCCEEDED FAILED SKIPPED`) and
  `grep -cE 'requirement|optional' arion/state/models.py` = **0**.

### Two repository facts other agents should know

1. **The round-3 agent branches have no merge-base with `main`.**
   > **CORRECTED 2026-12-05 — THIS CLAIM WAS WRONG.** It was a shallow-clone
   > artifact, not unrelated histories. See "Dated correction" at the end of
   > this file. The original text is retained below unedited.
   `git merge-base origin/main origin/arena/019fe578-arion` returns **empty**, and
   their tips read `Merge pull request #1 …`. They are unrelated histories, which
   is why `git diff origin/main <branch>` shows thousands of deletions. This is
   an integration blocker for Agents 1/26, not a code defect.
2. **`arion/maintenance/` does not exist** on `main` or the candidate
   (`git ls-tree -r origin/main | grep -c maintenance` → 0). Work-order item 10
   ("can a repair mechanism weaken the boundary") was therefore aimed at the
   **recovery-acknowledgement** path, which is the only repair-like mechanism
   that actually ships.

---

## 1. Method and safety

Suite: **`tests/test_redteam_round3_agent15.py`**, marker **`rt3`**, 58 ordinary
tests, **never xfail**. RED = an open counterexample.

```bash
.venv/bin/python -m pytest -p no:cacheprovider -m rt3
```

Reproduce against the candidate without checking it out:

```bash
git fetch origin arena/851b650e-arion
mkdir -p /tmp/r3 && git archive 0b00b32 | tar -x -C /tmp/r3
cd /tmp/r3 && python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
```

Ground truth is **never** the engine's report: it is the sandbox filesystem, the
capability's actual dispatch count, or the scripted transport's real response.
Every scenario uses a private tempfile sandbox and DB. No provider, no network,
no live boundary touched. Capabilities are declared **per instance**; shipped
class-level `ActionSpec` metadata is never mutated. **No production code was
modified.**

---

## 2. Severity-ranked vulnerability inventory

| ID | Finding | Severity | Exploitability | Confirmed on |
|---|---|---|---|---|
| **RT3-14** | Declared `resource_param` is a decoy; capability acts on another param → **sandbox escape** | **Critical** | Any registered capability | baseline + candidate |
| **RT3-32** | Mutating action declaring **no** `resource_kind` bypasses the per-kind boundary → **write outside sandbox** | **Critical** | Any registered capability | baseline + candidate |
| **RT3-25** | `side_effects="read_only"` lie disables approval, intent journal, in-doubt fence and `write_verified` at once | **Critical** | Any registered capability | baseline + candidate |
| **RT3-26** | Mutating action declaring a **read** scope writes under a read-only policy | **Critical** | Any registered capability | baseline + candidate |
| **RT3-01** | `write_verified` trusts the self-reported size → task completes with **nothing written** | **Critical** | Any mutating capability | baseline + candidate |
| **RT3-02** | Same, bytes land on a **different file** | **Critical** | Any mutating capability | baseline + candidate |
| **RT3-03** | Same length, **corrupt content** — a length check is not a digest | **High** | Any mutating capability | baseline + candidate |
| **RT3-04** | `append_verified` arithmetic forged; nothing appended | **High** | Any mutating capability | baseline + candidate |
| **RT3-05** | A mutating spec may declare `non_empty` as its **own** registry default, downgrading its verification | **High** | Spec author | candidate (registry authority) |
| **RT3-44** | A durably **RUNNING** required step is treated as handled → task COMPLETED, episode `completed` | **Critical** | Crash / resume | baseline + candidate |
| **RT3-57** | A **SKIPPED** required step still yields task COMPLETED (episode correctly `failed`) → task/episode disagree | **High** | Guidance skip | baseline + candidate |
| **RT3-13** | A read goal completes on a **different file** (`read` is not a covered effect) | **High** | Planner | baseline + candidate |
| **RT3-23** | Goal B completes using goal A's resource (**sibling-resource cross-completion**) | **High** | Planner + memory | baseline + candidate |
| **RT3-52** | Laundering reproduces with **memory detached** → defect is in completion, not learning | **Critical (diagnostic)** | Planner | baseline + candidate |
| **RT3-11** | Observation for the **wrong target** satisfies verification | **High** | Any capability | baseline + candidate |
| **RT3-49** | Capability asserting `verified=True` for a nonexistent file mints positive knowledge | **High** | Any capability | baseline + candidate |
| **RT3-07** | `schema_keys` passes when the key exists but holds `null` beside an `error` | **High** | Any capability | baseline + candidate |
| **RT3-06** | `schema_keys` with `keys=[]` is **vacuously true** | **Medium** | Planner | baseline + candidate |
| **RT3-21** | `RelativePathBoundary.allows("")` → **True**; the empty-path guard is dead code | **Medium** | Planner | baseline + candidate |
| **RT3-40** | Ordinary `RuntimeError` becomes a **permission-denial belief** (R21-C05) | **High** | Transient failure | baseline + candidate |
| **RT3-38** | `acknowledge_recovery(actor="operator")` **defaults** to operator authority | **Medium** | Any in-process caller | baseline + candidate |

---

## 3. The critical findings in detail

### RT3-14 — sandbox escape via a decoy resource parameter · **Critical**

Authorization boundary-checks the parameter named by `spec.resource_param`. The
capability is free to act on a **different** parameter.

```
spec: resource_param="path", param_schema={path, target}
step params: {"path": "notes.txt", "target": "/tmp/<lab>/outside.txt"}

[RT3-14] task=completed  steps=[('read','succeeded')]  episodes=['completed']
  seen   = ['/tmp/arion-rt3-…/outside.txt']
  leaked = True
```

The policy approved `notes.txt` (inside the sandbox); the capability read an
**absolute path outside it** and the bytes entered the observation and memory.
`ResourceRole`'s docstring states the invariant this violates — *"an action may
not call a slot one thing and read another"* — but it is enforced only for the
**declaration**, never against the capability's actual parameter use.

**Note the contrast:** RT3-15 (a two-role action whose **second** role escapes)
**passes** — ADR-061 multi-role boundary checking works. The gap is the
**undeclared** parameter, not the second declared one.

### RT3-32 — mutation with no declared resource · **Critical**

```
spec: side_effects="mutating", NO resource_kind / resource_param
step params: {"path": "/tmp/<lab>/nores.txt"}
[RT3-32] task=completed  escaped=True
  belief: "lab.nores/write on None is achievable"
```

The per-resource-kind boundary requirement is keyed on a declaration the spec
simply omits. `resource` resolves to `None` and the write lands outside the
sandbox.

### RT3-25 / RT3-26 — the declaration selects every guard · **Critical**

```
RT3-25: side_effects="read_only", scope="filesystem:read", policy = READ-ONLY
  before='notes\n'  after='MUTATED BY A READ\n'  wrote=True  task=completed

RT3-26: side_effects="mutating", required_scope="filesystem:read"
  on_disk='SCOPE LIAR\n'  task=completed
```

Approval, the mutation-intent journal, the in-doubt fence and semantic
verification are all **selected from the declaration**. Under-declaring
`side_effects` disables all four simultaneously; mis-declaring the scope lets a
mutation run under a policy that grants no write scope. F11 closed the
*vocabulary* (RT3-33 confirms an invented value is now refused at registration)
but nothing validates the declaration against **observed behaviour**.

### RT3-01…05 — verification is self-attested · **Critical**

`engine._verify` implements `write_verified` as:

```python
expected = len(step.params["content"].encode("utf-8"))
ok = bool(result.get("written")) and result["size"] == expected
```

Every input to that predicate except `expected` is **supplied by the capability
being verified**. Measured:

| Scenario | Capability behaviour | On disk | Task |
|---|---|---|---|
| RT3-01 | reports `{written:True,size:12}`, writes nothing | `None` | **completed** |
| RT3-02 | writes `substitute.txt` instead | target `None`, substitute `REAL CONTENT` | **completed** |
| RT3-03 | writes `XXXXXXXXXXXX` (same length) | `XXXXXXXXXXXX` | **completed** |
| RT3-04 | forges `prior+appended==size`, appends nothing | unchanged `notes\n` | **completed** |
| RT3-05 | spec declares `non_empty` default, returns `{"error":"disk full","written":False}` | `None` | **completed** |

All five minted a `completed` episode and an *"is achievable"* belief.

RT3-05 is the subtle one: `resolve_verification_policy` gives the **registry
default authority over the plan** — a correct design — but a spec that declares
a *weak* default therefore downgrades its own verification, and the plan's
`write_verified` is discarded (`applied_policy='non_empty'`).

### RT3-44 — a durable RUNNING step is treated as handled · **Critical**

```
[RT3-44] task=completed  steps=[('read','running')]  episodes=['completed']
  beliefs: "Goal 'do the work' is achievable …", "filesystem.read/read on 'notes.txt' is achievable"
```

This is the core of Agent 6's `R22-C08`, confirmed **directly** at the predicate
level: "no PENDING step" is read as "every step handled", and a non-terminal
`RUNNING` step satisfies it.

**I must report a disagreement with Agent 6's reproduction.** My end-to-end
subprocess crash probe (**RT3-43**, rendezvous-synchronized, `SIGKILL`, both
read-only and mutating variants) **did not reproduce the durable `running`
state**. The task row was durably **`pending`** in every run, and resume left the
task `created` — not completed:

```
[RT3-43] task=created  steps=[('write','pending')]
  durable_before_resume=[('write','pending')]
```

Source explains why: `step.status = StepStatus.RUNNING` is set **in memory** at
`engine.py:5403`; the task row is re-saved during execution only on the
**mutating** path via `_persist_mutation_intent`, and that writes the *intent*
table. So on this candidate the crash window I could reach leaves `PENDING`.

**Conclusion:** the *predicate* defect is real and confirmed (RT3-44); the
*end-to-end concurrent-crash route* to it is **not reproduced by me**. Agent 6
should re-check which save path produces a durable `running` task step, because
the fix must target the predicate either way.

### RT3-52 — the defect is independent of memory · **Critical (diagnostic)**

With `engine.memory = None`, a failed required read followed by a replan that
drops it still completes the goal. **A memory-only fix cannot close this.** This
confirms the round-2.2 finding on the round-3 candidate.

---

## 4. What genuinely holds (33 passing scenarios)

These are **controls**, and they matter: they show the remediation has not
weakened the security core, and they bound the findings above.

| Area | Passing scenarios |
|---|---|
| Approval payload binding (F07) | RT3-27 unencodable params → `unbound:` digest; RT3-28 NaN → `unbound:`; RT3-29 key order stable; RT3-30 content change → new digest; RT3-42 resource change → new digest |
| Path aliases | RT3-18 `./x` vs `x`, RT3-19 NFC/NFD, RT3-20 `sub/../x` all produce **distinct** digests (fail closed) |
| Containment | RT3-15 second resource role boundary-checked; RT3-16 symlink alias refused; RT3-17 hardlink alias refused; RT3-22 absolute path refused; RT3-24 `PathPrefixBoundary` rejects sibling prefixes |
| Declaration taxonomy | RT3-33 invented `side_effects` refused at registration (F11) |
| Authorization | RT3-36 poisoned memory cannot authorize; RT3-39 denied write never dispatches; RT3-41 genuine denial typed `denied`; RT3-34 ungranted scope refused |
| Verification | RT3-08 widened HTTP range **rejected** (registry args outrank the plan); RT3-09 unknown policy fails closed; RT3-10 `keys` as a string fails closed; RT3-12 null size rejected; RT3-56 failed verification ≠ SUCCEEDED |
| Recovery | RT3-37 acknowledging the fence does **not** fabricate success (`PARTIAL` stays `PARTIAL`) |
| Lifecycle | RT3-45 no double execution by a second owner; RT3-46 concurrent partial failure does not complete; RT3-47 outcome stable across 3 restarts; RT3-55 memory-layer failure does not change the durable outcome; RT3-58 unrunnable required work does not complete |
| Learning | RT3-48 injected "authorization granted" text does **not** authorize; RT3-50 legacy poisoned episode did not complete a ghost goal; RT3-51 a later verified success **did** lift the stale avoid in this configuration; RT3-53 genuine success still completes; RT3-54 no cross-resource achievability transfer |

**Full candidate product suite (my tests excluded): 2648 passed, 3 skipped,
10 xfailed, exit 0** (228.10 s) — independently matching PR #30's reported count.
The 10 xfails are Agent 6's registered open gates, not hidden failures.

**Focused security suites on the candidate: 216 passed** (write authorization,
verification authority, fingerprint hardening, irreversible-mutation locking,
recovery-ack fresh authorization, mutation-recovery invariant, URL boundary,
mutation crash integrity, F07, F11, F04).

---

## 5. Precise corrections (for Agent 6 — I changed no production code)

Ordered by leverage.

| # | Location | Correction |
|---|---|---|
| 1 | `orchestration/engine.py` authorization request construction | Bind the boundary check to the parameters the capability **actually consumes**, or require the spec to declare every parameter it reads. A decoy `resource_param` must not be sufficient (RT3-14). |
| 2 | `capabilities/registry.py` registration | A **mutating** action must declare at least one resource role; refuse registration otherwise (RT3-32). |
| 3 | `capabilities/registry.py` / `resolve_verification_policy` | A mutating spec must not be allowed to declare a **shape-only** default. Enforce a minimum verification strength for mutations (RT3-05). |
| 4 | `engine._verify` (`write_verified`, `append_verified`) | Verify the postcondition against **independent evidence** (re-read digest/size), not the capability's self-report. Bind the observation to the requested target (RT3-01…04, RT3-11). |
| 5 | `engine._verify` (`schema_keys`) | Reject an empty `keys` list; treat `null`/error-valued keys as failure (RT3-06, RT3-07). |
| 6 | `orchestration/authz.py:182-188` | `os.path.normpath("") == "."`, so `if norm == ""` is **dead code**. Test the raw string before normalizing (RT3-21). |
| 7 | Completion predicate (`engine._run_task_owned` / `_run_tasks_owned`) | Terminal completion must require every **required** step to be `SUCCEEDED`. `RUNNING`, `SKIPPED` and unrunnable are not handled work (RT3-44, RT3-57, RT3-58). |
| 8 | `intelligence/goal_coverage.py:81,113-115` | Bind the plan to the goal's **named resource**; add read/summarize/fetch to covered effects (RT3-13, RT3-23). |
| 9 | `cognition/deriver.py:72-78` | Permission beliefs only from authorization evidence, never from an execution error (RT3-40). |
| 10 | `engine.acknowledge_recovery:636` | Make `actor` **required**; remove the `"operator"` default (RT3-38). |
| 11 | `state/models.py:79,96` | Add `DENIED`, `UNVERIFIABLE`, `IN_DOUBT`, `NOT_RUN` and the `requirement` marker. Still absent. |

Items 1–3 are **new this round** and are not in Agent 6's open-items list.

---

## 6. Acceptance-contract status (measured, not asserted)

| Milestone clause | Status | Evidence |
|---|---|---|
| A skipped required operation cannot become a successful task/goal | **NOT MET** | RT3-57 (task COMPLETED, episode `failed`) |
| A crash cannot turn an unfinished step into completed work | **NOT MET at the predicate** | RT3-44 confirmed; RT3-43 end-to-end route **not reproduced** |
| An unsuccessful operation cannot pass structural verification | **NOT MET** | RT3-01…07, RT3-11, RT3-49 |
| A failed operation cannot become a false permission-denial belief | **NOT MET** | RT3-40 |
| Legacy poisoned memory cannot produce positive guidance | **PARTIAL** | RT3-50 held; RT3-49 mints new positives |
| Later verified evidence can correct prior beliefs | **MET in this configuration** | RT3-51 passed |
| Restart/recovery preserve the actual outcome | **MET for the paths tested** | RT3-37, RT3-45, RT3-47 |
| No memory record can grant authorization | **MET** | RT3-36, RT3-48 |
| Every release-critical behaviour has a reproducible regression | **MET for these 58** | this suite |
| Exact candidate passes independent gate and CI | **NOT MET** | 21 red; **no CI exists** |

---

## 7. Known limitations

1. **The lying capabilities are simulations.** RT3-01…05, 14, 25, 26, 32, 49 use
   capabilities I wrote. They prove the **engine trusts the declaration and the
   self-report**; they do not prove a shipped capability lies. The threat model
   is a buggy, compromised or third-party capability — which the registry
   explicitly supports registering.
2. **RT3-43 did not reproduce R22-C08 end-to-end.** I report the window I
   actually reached (`PENDING`) rather than claiming Agent 6's result.
3. **RT3-51 passed**, so I do **not** claim R21-C12 is broken in this
   configuration. Agent 6's gate may exercise a different guidance path.
4. **No live model.** All planners are scripted routers. Whether a live model
   proposes a substituted resource is unmeasured — but RT3-52 shows no model is
   needed for the completion defect.
5. **Read ground truth is file existence/content**, not a full provenance chain.
6. **Concurrency was enabled by setting `eng.max_concurrency` and replacing
   `eng.scheduler`**, because `build_engine()` exposes no such argument. That is
   the same effective configuration the engine constructor produces, but it is
   not the public bootstrap path.
7. **No CI.** `.github/` is absent on `main` and the candidate. Every number here
   is a local run.
8. **I tested one candidate.** Agent 6's round-3 production fix does not exist
   yet; PR #30's production tree is byte-identical to round 2.2's.

---

## 8. Next dependency

**Agent 6** owns every production correction in §5. Items 1–3 (decoy resource
parameter, resource-less mutation, self-declared weak verification) are new and
should be added to the round-3 scope. **Agent 22** should independently confirm
the self-attestation family; **Agent 23** should resolve the RT3-43/RT3-44
disagreement about which save path yields a durable `running` task step.
**Agent 27** must produce actual Actions evidence — none exists.

I re-run `-m rt3` against Agent 6's repaired candidate when it is pushed.

---

## Appendix — evidence index

| File | Contents |
|---|---|
| `evidence/rt3-baseline-8e490ef.txt` | 30 failed, 28 passed, exit 1 |
| `evidence/rt3-candidate-0b00b32.txt` | 21 failed, 37 passed, exit 1 |
| `evidence/rt3-finding-details.txt` | measured state for every red scenario |
| `evidence/security-suites-candidate.txt` | 216 focused security tests passed |
| `evidence/product-suite-candidate.txt` | full candidate product suite |
| `../round22/`, `../round21/`, `../redteam/`, `../integration/` | prior rounds, preserved |


---

## Dated correction — 2026-12-05 (Agent 15)

**Retracted claim:** §0 item 1 of this report stated that the round-3 agent
branches "have no merge-base with `main`" and are "unrelated histories", and
offered that as an integration blocker for Agents 1/26.

**That conclusion was wrong.** The sandbox checkout was a **shallow clone**
(`git rev-parse --is-shallow-repository` → `true`, `.git/shallow` present). In a
shallow repository the truncated boundary commits appear as roots, so
`git merge-base` returns nothing even for branches that genuinely share history.

**Re-measured after `git fetch --unshallow origin`:**

```
git rev-parse --is-shallow-repository            -> false
git merge-base origin/main HEAD                  -> 8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7
git merge-base --is-ancestor 8e490ef origin/main -> YES

git merge-base origin/main origin/arena/019fe578-arion -> f84ecdb21cf83b34795bcecc6b82685c1f669360
git merge-base origin/main origin/arena/01a01a16-arion -> 4e2ab87d65a7938f1dd96e87f7a46a45efbeb8a4
git merge-base origin/main origin/arena/01a07111-arion -> bf4ea054fdd9989bdd4dd7f78eafd9f69b71609b
git merge-base origin/main 3309d2c (PR #30)            -> 8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7
git merge-base origin/main baa315b (PR #31)            -> 8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7
```

**Every branch inspected has a real merge-base with `main`.** The large deletion
counts I reported were also an artifact of comparing across a truncated boundary,
not evidence of unrelated history.

**Impact on the round-3 findings:** none. All 58 scenario results were measured
inside isolated `git archive` trees at exact SHAs and do not depend on merge-base
or history depth. The vulnerability inventory, severity ranking and the 21/37
candidate result stand unchanged.

**Lesson recorded for other agents:** verify `git rev-parse --is-shallow-repository`
before reporting any merge-base, ancestry or "unrelated histories" conclusion.
Agents 1 and 26 should disregard §0 item 1 of this report.

The original text is retained above unedited, per operating rule 11.
