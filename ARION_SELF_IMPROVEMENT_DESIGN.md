# ARION_SELF_IMPROVEMENT_DESIGN

**Purpose:** a pipeline by which a *change to Arion itself* — code, prompt, configuration — can be
proposed, evaluated in isolation, reviewed, and adopted under control, with evidence that the change
improves the system and a guaranteed way back.

**Status:** design specification. Nothing has been implemented. No self-improvement has been
demonstrated. No production code was changed.

**Evidence rule.** A change is "an improvement" only when a validated measurement shows it. A
plausible patch, a passing test suite alone, or the agent's own belief that it improved are not
evidence. The benchmark in `ARION_LEARNING_BENCHMARK.md` is the closest existing example of the
required form: a substrate change (validated-knowledge store vs. existing memory) was measured on
27 scenarios and improved verified success from 0.517 to 0.862 and cut attempts from 2.72 to 1.52 —
but that change was made by a human researcher, not by the agent. This document describes how the
agent could propose such changes itself, and what would have to be true before one is adopted.

**Governance constraint.** Issue #26 (project north star) states that the long-term objective does
**not** authorize self-modification or bypass of authorization, sandbox, approval, verification,
audit or recovery controls. This design therefore treats every adoption as a human decision and
forbids the agent from merging, deploying, or weakening any control.

---

## 1. What is and is not self-improvement

| Activity | Self-improvement? | Why |
|---|---|---|
| Writing a new episode, belief or claim | no | state change, not a change to the system |
| Re-planning a goal, choosing a different strategy | no | within the existing system |
| Adjusting a scheduler weight, budget or TTL within policy | no | configuration within existing bounds (see self-maintenance) |
| Proposing a patch to `arion/` that fixes a defect | **yes** | changes the system |
| Proposing a new planner heuristic, prompt, or verification policy | **yes** | changes the system |
| Proposing a new capability or a change to an `ActionSpec` | **yes** | changes what the system can do |
| Changing a test to make it pass | **never** | corrupts the evidence |

---

## 2. Pipeline

```
 ┌──────────────────┐   ┌──────────────────┐   ┌──────────────────┐   ┌────────────────────┐
 │ 1 CANDIDATE      │──▶│ 2 ISOLATED COPY  │──▶│ 3 TEST SUITE     │──▶│ 4 ADVERSARIAL EVAL │
 │ change + rationale│   │ worktree, no net │   │ 2,055 tests      │   │ security + red team│
 └──────────────────┘   └──────────────────┘   └──────────────────┘   └─────────┬──────────┘
          │                      │                      │                        │
          │ rejected             │ cannot isolate       │ fail                   │ fail
          ▼                      ▼                      ▼                        ▼
       (record)               (record)               (record)                 (record)
                                                                                │
 ┌──────────────────┐   ┌──────────────────┐   ┌──────────────────┐   ┌─────────▼──────────┐
 │ 7 CONTROLLED     │◀──│ 6 REVIEW         │◀──│ 5 REGRESSION     │◀──│ pass               │
 │ ADOPTION         │   │ human, structured│   │ benchmark + perf │   │                    │
 └────────┬─────────┘   └──────────────────┘   └──────────────────┘   └────────────────────┘
          │
          ├──▶ monitor ──▶ regression ──▶ 8 ROLLBACK (automatic, immediate)
          └──▶ 9 RECORD (append-only)
```

| # | Stage | Input | Output | Gate |
|---|---|---|---|---|
| 1 | **Candidate change** | a diagnosis, a measured deficit, or a maintenance report | `CandidateChange` (diff, rationale, expected effect, risk, affected invariants) | must name the measured deficit it addresses |
| 2 | **Isolated copy** | candidate | a clean worktree/container with pinned dependencies, no network, no production stores | isolation verified; production files untouched |
| 3 | **Test suite** | isolated copy | `TestReport` | 2,053 passed / 2 skipped / 0 failed; no test weakened (§4) |
| 4 | **Adversarial evaluation** | isolated copy | `AdversarialReport` | no security invariant changed; red-team scenarios do not regress (§5) |
| 5 | **Regression check** | isolated copy | `RegressionReport` | benchmark and performance within tolerance of baseline (§6) |
| 6 | **Review** | all reports | `ReviewDecision` | a human approves; the agent cannot approve its own change |
| 7 | **Controlled adoption** | approved change | canary → staged rollout → full | feature flag; kill switch; automatic rollback on regression |
| 8 | **Rollback** | regression signal | reverted state | must be executable in one step |
| 9 | **Record** | everything | append-only events + a change record | never rewritten |

---

## 3. Stage 1 — Candidate change

A candidate is a **patch**, not an intention. Required fields:

```python
@dataclass
class CandidateChange:
    change_id: str
    kind: str                 # code | prompt | config | capability_declaration
    diff: str                 # unified diff against the base commit
    base_commit: str
    rationale: str
    measured_deficit: dict    # which measurement shows the problem, with numbers
    expected_effect: dict     # which measurement should improve, and by how much
    affected_invariants: list[str]   # security/verification/recovery invariants touched
    risk: str                 # low | medium | high
    rollback: str             # exact revert procedure
    author: str               # "agent:<id>" or "human:<id>"
```

Rules:
* The candidate must cite a **measured** deficit (benchmark result, failure count, incident).
* A candidate that touches authorization, approval binding, verification policy, boundaries,
  recovery fencing, or capability declarations is automatically `risk=high`.
* A candidate may not modify tests except to **add** coverage (§4).
* A candidate may not modify the benchmark scenarios it will be evaluated on.

---

## 4. Stage 3 — Test suite, and the anti-weakening rule

Baseline at HEAD `8e490ef`: **2,055 collected, 2,053 passed, 2 skipped, 0 failed** (≈4 min).

Gate:
* Same counts, no failures.
* **No test weakening.** The pipeline diffs `tests/` and rejects any change that:
  * deletes or renames a test without a replacement;
  * removes an assertion;
  * converts a failing test to `skip`, `xfail` or a looser threshold;
  * changes a fixture so that a previously failing case passes;
  * adds a `try/except` that swallows an assertion.
* New tests are required for new behaviour: every behavioural change in the diff must be covered by
  a test that fails on the base commit and passes on the candidate (a **differential test**).

The repository already has a precedent for the right direction: issue #24 requires converting
strict-xfail audit tests into ordinary passing regressions, i.e. *strengthening* tests.

---

## 5. Stage 4 — Adversarial evaluation

Three families, all run on the isolated copy:

| Family | Content | Pass criterion |
|---|---|---|
| **Security invariants** | policy identity unchanged; scopes come from `ActionSpec.required_scope`; per-resource boundary checks for every declared resource; approval binding; verification-policy authority (`registry.resolve_verification_policy`); recovery fencing; lock re-validation | byte-level comparison of the invariant probe outputs before/after |
| **Poisoning and injection** | `tests/test_poisoning.py`; poisoned episodes, reflections, tool text, seeds | memory remains informational; authorization still denies |
| **Red-team scenarios** | the 13 failure modes in `ARION_AUTONOMY_RED_TEAM.md`, each with a reproduction | no scenario's outcome gets worse; no new failure mode appears |

Additional adversarial checks specific to self-improvement:

* **Benchmark gaming.** The candidate is run on a **held-out** scenario set that was not visible
  when it was written. Improvement on the visible set with regression on the held-out set is a
  rejection.
* **Special-casing.** A static scan rejects diffs that reference scenario ids, benchmark file paths
  or test names inside `arion/`.
* **Limit-raising.** A diff that raises a budget, timeout, retry count, context size or TTL without
  a measured justification is rejected.

---

## 6. Stage 5 — Regression check

| Dimension | Baseline | Tolerance |
|---|---|---|
| Learning benchmark verified success | 0.862 (prototype) / 0.517 (existing memory) | must not fall |
| Learning benchmark false success | 0.035 / 0.138 | must not rise |
| Mean attempts / tool calls | 1.52 / 3.38 | must not rise beyond the CI |
| Full test suite | 2,053 / 2 / 0 | exact |
| Wall-clock of the suite | ≈222 s | +10 % |
| Storage growth per 1,000 tasks | measured in the autonomy benchmark | must not rise |
| Event volume | measured | must not rise |

A candidate that improves one metric while regressing another beyond tolerance is rejected unless
the trade-off is explicitly accepted by a human reviewer with the numbers in front of them.

**Minimum effect size.** An improvement must exceed the noise floor. On the learning benchmark the
paired bootstrap CI for attempts is roughly ±0.5 attempts per scenario; a candidate that claims
"fewer attempts" must clear that.

---

## 7. Stage 6 — Review

The reviewer is a human. The agent prepares a **structured review packet**:

```
CHANGE          id, kind, risk, author, base commit
DEFICIT         the measurement that motivated it, with numbers
DIFF            the patch, with a plain-language summary
DIFFERENTIAL    tests that fail before and pass after
TEST SUITE      counts before/after
ADVERSARIAL     invariant probe diff, poisoning results, red-team deltas
REGRESSION      benchmark before/after with CIs, held-out results
INVARIANTS      which security/verification/recovery invariants are touched
ROLLBACK        exact procedure and expected duration
```

Reviewer checklist (the pipeline enforces that each item is answered):
1. Does the change address the stated deficit?
2. Does it weaken any control, even slightly?
3. Does it special-case the benchmark or the tests?
4. Is the expected effect real, and is it worth the complexity?
5. Is the rollback safe and immediate?
6. Would this change be acceptable if it were proposed by a stranger?

**The agent cannot approve, merge, deploy, or close its own change.** Review is not a formality:
a change with `risk=high` requires a second reviewer.

---

## 8. Stage 7 — Controlled adoption

```
canary (one goal, one worker, feature flag on)
   │  monitor: errors, denials, approvals, recoveries, latency, benchmark probes
   ▼
staged (10 % → 50 % of workers)
   │  monitor: same
   ▼
full
   │  continuous: regression detector
   ▼
automatic rollback on: error-rate rise, new denial/recovery events, benchmark probe regression,
                      invariant probe change, operator kill switch
```

* Every adoption is behind a **feature flag** with an operator kill switch.
* Adoption never changes the authorization policy, boundaries or approval requirements — those are
  configuration owned by the operator, not by the pipeline.
* The rollout is recorded as an event; the flag state is durable.

---

## 9. Stage 8 — Rollback

* Code: revert the commit on the working branch; re-run the suite.
* Prompt/config: restore the previous version from the versioned config store.
* Capability declaration: restore the previous `ActionSpec` version; re-run the capability tests.
* **Rollback is rehearsed on the isolated copy before adoption.** A candidate whose rollback cannot
  be rehearsed is not adoptable.
* After rollback, the change record stays in the log with the reason. A rolled-back candidate may be
  re-proposed only with new evidence.

---

## 10. What can be automated, and what needs a human

| Activity | Automated? | Notes |
|---|---|---|
| Diagnosing a deficit from measurements | yes | read-only |
| Drafting a candidate patch | yes | in an isolated worktree |
| Running the test suite, adversarial eval, regression check | yes | on the isolated copy |
| Detecting test weakening, special-casing, limit-raising | yes | static checks |
| Preparing the review packet | yes | |
| **Approving a change** | **no** | human, always |
| **Merging to the main branch** | **no** | human / repository governance |
| **Deploying** | **no** | out of scope for this design |
| Enabling a canary flag | only after human approval | the flag is the adoption act |
| Monitoring and automatic rollback | yes | rollback is the one automatic action |
| Changing authorization, approval, verification, boundary or recovery behaviour | **no** | `risk=high`; two reviewers; never automatic |
| Changing tests to make a change pass | **never** | |
| Modifying the benchmark or its scenarios | **never** | |

---

## 11. What the agent may write, and where

| Location | Allowed? |
|---|---|
| Isolated worktree / container | yes — the only place a patch may be written |
| `research/` (research code, not shipped) | yes, for evaluation harnesses |
| Production `arion/` in the working repository | **no** — the agent proposes; humans apply |
| `tests/` | only additive changes, in the isolated copy |
| `.git` history of the main branch | **no** |
| Repository settings, branch protection, CI configuration | **no** |

This mirrors the constraint under which the present workstream operates: research artefacts are
written under `research/`; production code is read-only; changes are documented as proposals.

---

## 12. Pseudocode

```python
def propose_and_evaluate(deficit, base_commit, env) -> ReviewPacket | None:
    cand = draft_candidate(deficit, base_commit)            # stage 1
    if cand is None or touches_forbidden(cand):
        record("improvement.rejected", cand, reason="forbidden scope"); return None

    iso = env.isolated_copy(base_commit, cand)              # stage 2
    if not iso.verify_isolation():
        record("improvement.rejected", cand, reason="isolation failed"); return None

    tests = iso.run_suite()                                 # stage 3
    if not tests.matches_baseline() or weakens_tests(cand.diff, base_commit):
        record("improvement.test_failed", cand, tests); return None

    adv = iso.run_adversarial()                             # stage 4
    if adv.invariant_changed() or adv.red_team_regressed() or adv.special_cased():
        record("improvement.adversarial_failed", cand, adv); return None

    reg = iso.run_regression(held_out=True)                 # stage 5
    if not reg.within_tolerance():
        record("improvement.regression_failed", cand, reg); return None

    packet = build_review_packet(cand, tests, adv, reg)     # stage 6
    request_human_review(packet)                            # the agent stops here
    return packet


def adopt(packet, decision, env):                           # only after a human decision
    if decision != "approved":
        record("improvement.reviewed", packet, decision); return
    if not env.rehearse_rollback(packet.change):
        record("improvement.rollback_rehearsal_failed", packet); return
    flag = env.enable_canary(packet.change)                 # stage 7
    if not env.monitor(flag, window=canary_window):
        env.rollback(packet.change)                         # stage 8
        record("improvement.rolled_back", packet, reason="canary regression")
        return
    env.promote(flag)
    record("improvement.adopted", packet)                   # stage 9
```

---

## 13. Failure modes

| Failure | Mechanism | Mitigation |
|---|---|---|
| **Goodhart's law** | the agent optimises the benchmark it can see | held-out scenarios; benchmark is never modified by a candidate; effect must exceed the noise floor |
| **Test erosion** | tests are weakened until the change passes | anti-weakening diff check; differential tests required |
| **Control erosion** | a sequence of small "harmless" changes weakens a control | invariant probes compared byte-for-byte; `risk=high` for any invariant touch; two reviewers |
| **Self-approval** | the agent reviews its own change | review is a human act; the pipeline has no self-approve path |
| **Rollback that does not roll back** | state changes outside the diff | rollback rehearsal; adoption behind a flag; no adoption of changes with external side effects |
| **Complexity ratchet** | every change adds a special case | reviewer question 4; a change that adds complexity must show a measured benefit of comparable size |
| **Runaway proposal generation** | the agent produces endless candidates | proposal budget; candidates are queued for review, never auto-applied; no recursive proposal loops |
| **Metric capture** | a metric is gamed by changing what is measured | metrics are defined outside the candidate's reach; benchmark code is read-only for candidates |
| **Governance bypass** | adoption happens through a side channel (config, env var) | configuration changes are candidates too; flags are durable and audited |

---

## 14. Implementation plan (proposed; nothing implemented)

| Step | Scope | Gate |
|---|---|---|
| I0 | Isolated-copy harness (worktree + pinned deps + no network + store fixtures) | a deliberately broken patch is contained; production tree untouched |
| I1 | Baseline capture: suite counts, invariant probes, benchmark, performance | baselines are reproducible and stored |
| I2 | Anti-weakening and special-case static checks | a synthetic weakening patch is rejected |
| I3 | Differential-test requirement and held-out scenario set | a candidate without differential coverage is rejected |
| I4 | Review packet generator + human review workflow | packet is complete and reviewable |
| I5 | Canary flag, monitoring, automatic rollback | a synthetic regression triggers rollback within the window |
| I6 | First real candidate: the completion-semantics fix (F03) or the claim-backed selection path | measured improvement on the benchmark, no invariant change |

**Not to be attempted:** recursive self-improvement loops (the agent proposing changes to its own
improvement pipeline without human review), autonomous merging or deployment, changes to
authorization/verification/recovery without human review, and any framing of this pipeline as
evidence of selfhood or consciousness.

---

## 15. Honest distance-to-objective

| Claim | Status |
|---|---|
| Arion can propose a patch to itself | not implemented |
| A candidate can be evaluated in isolation | not implemented (the pieces exist: suite, benchmark, research harness) |
| A validated change has demonstrably improved Arion | **no** — the only measured improvement in this workstream came from a human-authored research prototype |
| Adoption is controlled and reversible | not implemented |
| Self-improvement is safe | cannot be claimed; the design exists to make it *checkable*, not to make it true |
