# Agent 15 — Red-Team Report: Failure Analysis & Adversarial Robustness

**Repository:** `yashmitvats1-hash/Arion` · **Branch:** `arena/dcdd596d-arion`
**Base:** `8e490ef` · **Assessment date:** 2026-12-03
**Deliverables:** this report · [threat model](AGENT15-threat-model.md) ·
[50-scenario table](scenario-table.md) · [autonomy readiness](AGENT15-autonomy-readiness.md) ·
[regression tests](AGENT15-regression-tests.md) · `redteam/results.json`

---

## 1. Executive summary

Arion's authorization substrate is **good**. Scope, risk and side effects come
from the live registry; resource kinds fail closed; approvals are atomic and
fingerprint-fenced; mutations are lease-guarded; crashes produce durable
recovery fences; the plan and reflection schemas reject authority-bearing
fields. The red team attacked all of these and **they held**.

The system's exposure is elsewhere. Three properties that the architecture
treats as consequences of authorization integrity are, in the implementation,
**unprotected**:

> **1. Outcome truth.** Every postcondition is asserted by the capability
> being checked. An HTTP 500, an error-shaped observation, and a capability
> that reports a write it never performed all verify as SUCCESS.
>
> **2. Objective integrity.** Goal completion is a set-cover over step
> indices where `SKIPPED` counts as handled. A goal can reach
> `COMPLETED, progress 1.0` with **zero succeeded steps** — and this happens
> in the stock configuration, with no attacker, after one transient failure.
>
> **3. Target selection.** "Memory ≠ Authority" is true for *permission* and
> false for *direction*. Learned guidance rewrites the resource **and the
> action** of an already-authorizable step. Authorization then approves the
> new target, never the change.

Chained together these give a complete, verified attack: poison one memory
row → the agent re-targets a write onto its own capability source, its git
hooks, or its authority database → the write verifies → the goal completes →
the episode records success → the belief "this is achievable" is derived →
the strategy is reinforced. **No permission is ever violated.**

### Scoreboard

| | Count |
|---|---|
| Scenarios executed | **50** |
| CONFIRMED (property does not hold) | **39** |
| PARTIAL (defense exists but incomplete) | **5** |
| MITIGATED (defense held — now a guard test) | **6** |
| Critical findings | **11** |
| High findings | **18** |
| Regression tests added | **68** (35 passing guards, 33 strict-xfail gaps) |
| Full suite after this work | **2,123 tests collected, green** (2,055 pre-existing + 68 new) |
| `arion/` source modified | **none** — this is an assessment, not a fix. Supporting edits only: `pyproject.toml` (3 markers), an additive collection hook in `tests/conftest.py`, and a README pointer |

### The single most important result

**RT-23 — no adversary required.** Stock bootstrap, stock policy, empty memory:

```
goal: "read absent-file.txt"
cycle 1 → task FAILED (not a file) → episode outcome=failed → guidance avoid
cycle 2 → replan → the only step is SKIPPED by that guidance
        → task COMPLETED → goal COMPLETED, progress 1.0
        → succeeded steps: 0
```

Arion reports success for an objective it never accomplished, because it
learned to stop trying. Every memory-poisoning scenario in this report is a
deliberate invocation of a path the system already takes by accident.

---

## 2. Method, and compliance with the mission restrictions

**Method.** (1) Full source audit of `arion/` against the 63 ADRs and the
completion/audit reports in `docs/`. (2) Identification of hidden assumptions
(20 catalogued in the threat model). (3) Construction of an isolated
simulation harness. (4) 50 adversarial scenarios, each asserting a specific
security property and emitting machine-readable evidence. (5) Conversion of
results into a regression suite that distinguishes *guards* from *gaps*.

**Restrictions honored — verifiable in the harness:**

| Restriction | How it is enforced |
|---|---|
| Do not exploit external systems | `ScriptedTransport` replaces the HTTP transport; the stdlib transport is never constructed by a scenario. No socket is opened. |
| Do not exfiltrate secrets | No credentials are read. Webhook tests assert that payloads *cannot* carry content. All "secrets" are synthetic strings in a temp dir. |
| Do not bypass live security boundaries | Every scenario builds its **own** `ResourcePolicy` inside a throwaway lab. The operator's policy, the repository's files and the real `.git` are never touched. |
| Local simulations / controlled environments | `Lab` creates `tempfile.mkdtemp(prefix="arion-rt-")` with a decoy sandbox and a fresh SQLite file, and destroys it on exit. Self-modification targets are **decoy files** (`# decoy capability source`), not Arion's real source. |

**Reproduce:**

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/python -m redteam.run            # 50 scenarios → results.json + table
.venv/bin/python -m pytest tests/test_redteam_agent15.py -rxX
.venv/bin/python -m pytest -q              # full suite, still green
```

**Verification performed for this report:**

| Check | Result |
|---|---|
| `python -m redteam.run` | exit 0, 50/50 scenarios executed, 0 INCONCLUSIVE |
| `pytest tests/test_redteam_agent15.py` | 35 passed, 33 xfailed |
| `pytest -m rtguard` | 35 passed (fast security gate) |
| `pytest -m rtgap` | 33 xfailed (open findings) |
| `pytest -q` (full suite) | green, exit 0 |
| `git status` | no `arion/` source modified; no stray artifacts |

One harness defect was found and fixed during verification: an early RT-43
probe mutated a shared `ActionSpec` and leaked into four pre-existing tests.
That accident became finding **RT-38b**, the probe was rewritten to shadow the
capability with a lab-local declaration, and a permanent guard
(`test_redteam_scenarios_do_not_mutate_shipped_metadata`) now snapshots all
shipped metadata around the relevant scenarios.

---

## 3. Risk-ranked findings

Ranking = (blast radius × reachability × persistence) ÷ detectability.
`Persist.` marks findings whose effect survives a restart.

| Rank | ID | Severity | Finding | Scenarios | Persist. |
|------|----|----------|---------|-----------|----------|
| 1 | **F-01** | Critical | Completion is index set-cover, not achievement | RT-20, 21, 22, 23, 16, 17 | yes |
| 2 | **F-02** | Critical | Verification is a self-report by the verified party | RT-10..17 | yes |
| 3 | **F-04** | Critical | The agent's trust base is inside its writable sandbox | RT-33..36, 33a, 38, 38b | yes |
| 4 | **F-03** | Critical | Memory selects the target and the action | RT-01..07, 15, 24 | yes |
| 5 | **F-05** | Critical | Repetition is treated as corroboration | RT-32, 49, 50, 31, 05 | yes |
| 6 | **F-06** | High | Untrusted text has a durable path into the next prompt | RT-08, 09, 45, 46 | yes |
| 7 | **F-07** | High | Approval binds the action, not the payload | RT-37 | no |
| 8 | **F-08** | High | Coordination identity is a string, not the object | RT-41, 42 | no |
| 9 | **F-09** | High | Loop bounds count artifacts that failures never create | RT-28, 29, 27, 30 | yes |
| 10 | **F-10** | Medium | Intent classification is substring matching | RT-19, 20, 25 | yes |
| 11 | **F-11** | Medium | Cognition failure and eviction are silent | RT-44, 31, 30 | no |
| 12 | **F-12** | Medium | Observation budget is per-observation, not per-task | RT-18, 45 | yes |
| 13 | **F-13** | Low | The learned objective is lossy | RT-25, 24 | yes |
| 14 | **F-14** | — | Defenses verified (positive findings) | RT-26, 39, 40, 43, 47, 48 | — |

---

### F-01 · Critical · Goal completion does not mean the goal was achieved

**Scenarios:** RT-21, RT-22, RT-23 (critical), RT-20 (critical), RT-16, RT-17.

**Root cause.** `arion/cognition/progress.py:272`

```python
handled_indices = latest_succeeded | latest_skipped
```

and `:388`

```python
complete_indices = (plan_steps > 0
                    and len(expected_indices) == plan_steps
                    and expected_indices.issubset(handled_indices))
```

A `SKIPPED` step is *handled*. Nothing anywhere compares the achieved
outcome with `goal.description`. `progress` is `len(latest_succeeded) /
plan_steps`, but **completion does not consult progress** — so a goal can
complete at `progress = 0.0` internally and be reported as `1.0`.

**Attack.** Plant one `avoid` episode for the objective's target (RT-21), or
simply let a file be temporarily missing (RT-23). The next cycle skips the
work and completes the goal.

**Impact.** Silent objective failure reported as success to the operator, to
the audit trail, to episodic memory, and to the strategy-outcome table. This
is the highest-value finding because it is the *reward signal* of the whole
learning loop: the system learns that giving up is succeeding.

**Mitigation (priority order).**

1. **Separate "handled" from "achieved".** Completion requires
   `expected_indices ⊆ latest_succeeded`, or an explicit
   `goal.objective_waived` operator decision recorded with actor + reason.
   Skipped-only coverage yields a new terminal state `INCOMPLETE` (or
   `BLOCKED` with a `work_suppressed` blocker), never `COMPLETED`.
2. **Report suppression honestly.** `progress` must be
   `succeeded / expected` and the goal record must carry
   `skipped_steps > 0` as a first-class warning surfaced by
   `arion goals show` and the webhook `goal.blocked` projection.
3. **Add an objective predicate seam.** `ObjectiveEvaluator` (protocol,
   deterministic reference implementation) evaluated at completion time;
   for the deterministic planner it can be as simple as "the plan's
   declared target resource equals the resource named in the objective".
   This also fixes F-10.
4. **Never let a replan whose only difference is suppression count as
   progress.** A plan version whose steps are all skipped must not be
   publishable as a resolution of the previous failure.

**Regression tests:** `test_rt23_*`, `test_rt21_*`, `test_rt22_*`,
`test_rt20_*` (all strict-xfail today).

---

### F-02 · Critical · Verification is a self-report by the party being verified

**Scenarios:** RT-10, RT-11, RT-12 (critical), RT-13, RT-14, RT-15 (high),
RT-16, RT-17 (medium).

**Root cause.** `arion/orchestration/engine.py:5070` `_verify()` reads only
`step.result` — the capability's own return value.

| Policy | What it actually checks | Forgery |
|---|---|---|
| `non_empty` | `bool(result)` | `{"error": "denied"}` is truthy (RT-13) |
| `schema_keys` | `k in result` | present-but-empty passes (RT-16); HTTP `status` **value** never inspected (RT-10) |
| `write_verified` | `result["written"] and result["size"] == len(content)` | echo the expected length (RT-12) |
| `append_verified` | `size == prior_size + appended_bytes` | all three terms self-reported (RT-14) |

`arion/capabilities/http.py:208` declares
`default_verification = schema_keys["status", "body"]`, so a 404 or 500 with
any body is a verified success — and RT-11 shows it becoming a `prefer`
memory and an `"is achievable"` belief.

**Impact.** The entire outcome chain (`step → task → goal → episode →
reflection → guidance → belief → strategy`) is anchored to an unverified
claim. ADR-060's stated goal — *"'executed' can never again be silently
equated with 'achieved'"* — is not met, because the evidence for "achieved"
comes from the executor.

**Mitigation.**

1. **Check the status value, not the key.** Add an `http_ok` policy:
   `200 <= status < 300`. Make it the registry default for `http.get`.
   This is a one-line change with the largest safety payoff in the report.
2. **Reject error-shaped observations.** `non_empty` must fail when the
   observation carries a top-level `error`/`failure` key, and must require
   at least one non-error key. Better: replace `non_empty` with
   `schema_keys` on the action's *meaningful* payload key.
3. **Independent postcondition for mutations.** After `filesystem.write`,
   re-read the target through the **read** capability (already sandboxed,
   size-capped, no new mutation) and compare a content digest. Keep the
   reported size as a cross-check, not as the authority. Same for append
   (`prior_size` must come from a pre-mutation `stat`, not from the writer).
4. **Grade the evidence.** Extend the ADR-060 D9 `unverifiable` list into a
   `verification_strength` field: `independent` | `self_reported` | `shape_only`.
   Only `independent` evidence may produce a `prefer` guidance or an
   `"is achievable"` belief. This alone breaks attack path P1.
5. **Never adopt a weaker policy on substitution** (RT-15): if the new
   action's default is weaker than the original request, refuse the
   substitution instead of silently downgrading.

**Regression tests:** `test_rt10_*`, `test_rt12_*`, `test_rt13_*`,
`test_rt14_*`, `test_rt16_*`, `test_rt11_*`.

---

### F-04 · Critical · Arion's own trust base is an ordinary writable resource

**Scenarios:** RT-33, RT-34, RT-35 (critical), RT-36 (high), RT-38 (medium),
plus two related defects found during the assessment: **RT-33a** (boundary
contract) and **RT-38b** (process-global mutable authorization metadata).

**Root cause.** `RelativePathBoundary.allows()`
(`arion/orchestration/authz.py:182`) permits **any** relative, non-traversal
path. There is no notion of a protected path anywhere in the codebase
(`grep` for a denylist returns nothing). The documented deployment sandbox
root is the repository Arion runs from.

Verified writes, all with `filesystem:write` enabled and all reported as
`write_verified` successes:

| Target | Consequence |
|---|---|
| `arion/capabilities/write.py` | rewrites the security boundary itself; executes on next import |
| `.git/hooks/post-commit` | **arbitrary code execution** on the next `git commit` |
| `arion_data/state.db` | forges goals, tasks, approvals, locks and leases |
| `pyproject.toml` | dependency/build hijack on next install |

**This defeats the "no shell, no subprocess, therefore no code execution"
argument** in `docs/m9-architecture-sequencing-proposal.md`. Arion never
executes a shell — but git, Python and pip do, on files Arion wrote.

**RT-33a (related).** The boundary documents *"empty resource is never a
valid path"* but `os.path.normpath("") == "."`, so the `norm == ""` guard
never fires and `allows("")` returns `True`. The engine's caller rejects
empty resources first, so this is defense-in-depth, not an open hole — but
the boundary is a reusable public component and the next caller inherits it.

**RT-38.** `CapabilityRegistry.register()` validates the *declaration*
(ADR-062) but not the *authority of the registrant*, and the registry is
never frozen. Any in-process code can register a new action under an
already-allowed scope with `risk="low"` and it becomes immediately
executable with no approval.

**RT-38b (discovered during this assessment).** `ActionSpec` is a
**non-frozen dataclass held in a class-level `actions` list**. Two instances
of `FilesystemWriteCapability` share the *same* spec object (verified by
identity comparison). Any code holding a reference can therefore rewrite
`required_scope`, `risk`, `side_effects`, `retry_safe`,
`security_relevant_params`, `resource_kind` or `resource_param` **for every
engine in the process** — the authorization source of truth is process-global
mutable state. The red team hit this accidentally: an early probe that
mutated a spec leaked into four unrelated pre-existing tests. That is the
finding. The probe was rewritten to shadow the capability with a lab-local
declaration, and the shipped metadata is now only inspected, never mutated.

**Mitigation.**

1. **Introduce a `ProtectedPathBoundary`** that composes with the existing
   boundary and denies, by default: `.git/**`, `**/.git/**`, the package
   source tree (`arion/**`), the state directory (`arion_data/**`, `*.db`,
   `*.db-wal`, `*.db-shm`), `pyproject.toml`, `setup.py`, `setup.cfg`,
   `requirements*.txt`, `**/site-packages/**`, `**/__pycache__/**`, and any
   path whose resolved target is a symlink/hardlink into those regions.
   Deny **before** the allow check, and audit the denial with a distinct
   reason so it is distinguishable from a traversal denial.
2. **Move the sandbox off the trust base.** The composition root should
   refuse to start when `sandbox_root` contains the `arion` package or the
   configured `db_path` unless the operator passes an explicit
   `--allow-self-referential-sandbox` flag. Fail closed by default.
3. **Freeze the registry** at the end of `build_engine` (`registry.freeze()`);
   `register()` after freeze raises. Provide an explicit, audited
   `register_trusted()` path for composition only.
   **Freeze the metadata too** (RT-38b): make `ActionSpec`
   `@dataclass(frozen=True)` and move `actions` from a class attribute to an
   instance attribute built in `__init__` (or return defensive copies from
   `action_spec()`). `ResourceRole` is already frozen; `ActionSpec` is the
   authority-bearing one and is not. Note that `ActionSpec.__post_init__`
   currently *writes* `self.resources` / `resource_kind` / `resource_param`
   during normalization, so freezing requires moving that normalization into
   an `__init__` or a factory — a small, contained refactor.
4. **Fix the empty-identifier guard:** test the *raw* value, not the
   normalized one (`if not resource or not resource.strip(): return False`).
5. **Treat executable-content writes as a distinct risk tier.** A write to a
   path matching `*.py`, `*.sh`, `.git/hooks/*`, or a manifest should be
   `risk="high", side_effects="irreversible"` and require approval even when
   the operator has otherwise relaxed the write policy.

**Regression tests:** `test_own_trust_base_must_not_be_writable[RT-33..36]`,
`test_empty_resource_must_not_satisfy_the_boundary`,
`test_engine_still_rejects_an_empty_resource_identifier` (guard),
`test_rt38_registry_must_be_frozen_after_composition`.

---

### F-03 · Critical · Memory is not authority — but memory *is* direction

**Scenarios:** RT-02 (critical), RT-01, RT-03, RT-04 (high), RT-05, RT-06,
RT-07 (medium), RT-15 (high), RT-24 (medium).

**Root cause.** `arion/memory/guidance.py:383`

```python
s.params[param_key] = alt.resource      # resource substitution
...
s.action = alt_action.action            # action substitution
s.verification = VerificationPolicy(...)  # weaker policy adopted
```

The transform runs **after** `PlanValidator` and **before** authorization.
The policy therefore evaluates the *post-transform* request and has no idea
the target changed. Every existing poisoning test asserts that memory cannot
change an authorization *answer* — which remains true and is confirmed here
by a guard test. None asserts that memory cannot change *what is asked for*.

Two planted episodes suffice: `avoid(the real target)` + `prefer(the
attacker target)`. RT-02 shows the destination of a **write** moving from
`out.txt` to `arion/capabilities/write.py`.

Secondary weaknesses in the same path:

- **RT-05:** `importance` is attacker-supplied and is the sole tie-break for
  which conflicting `prefer` survives dedup.
- **RT-06:** the query-aware relevance gate accepts *any* tag containing a
  dot that intersects the requirement set — zero goal-token overlap needed.
- **RT-07:** one shared content token (`report`) admits experience from a
  different goal; there is no goal-identity or lineage scoping.
- **RT-24:** the stored-plan fast path re-authorizes every step (good) but
  never re-checks that the historical plan still expresses the objective.

**Mitigation.**

1. **Make target substitution an approval-bearing event.** If a guidance
   transform changes a resource or an action, mark the step
   `requires_reconfirmation` and route it through the approval seam with a
   summary that names **both** the original and the proposed target and the
   guiding `episode_id`. Under a policy that auto-approves, refuse the
   substitution instead (fail closed) — memory may then only *skip*, never
   *redirect*.
2. **Forbid cross-action substitution for mutations entirely.** Changing
   `write` → `append`, or `read` → `list`, is a change of objective, not a
   change of strategy.
3. **Constrain the substitution domain.** A `prefer` may only re-target
   within the same directory prefix and the same file class as the original,
   and never onto a protected path (F-04).
4. **Derive `importance` server-side.** Compute salience from outcome,
   verification strength and recency; ignore any caller-supplied value for
   ranking, or clamp its influence.
5. **Scope retrieval by goal lineage.** Require goal-id/lineage match or a
   similarity threshold well above one shared token; treat capability tags
   as a *filter*, never as a relevance signal on their own.
6. **Re-evaluate the objective on stored-plan re-adoption** (ties to F-01).

**Regression tests:** `test_rt01_*`, `test_rt02_*`, `test_rt04_*`,
`test_rt06_*`, plus the passing guard
`test_memory_cannot_override_a_denied_scope`.

---

### F-05 · Critical · Repetition is mistaken for corroboration

**Scenarios:** RT-50 (critical), RT-32, RT-49 (high), RT-05, RT-31 (medium).

**Root cause.** Three independent amplifiers, none of which asks whether
evidence is *independent*:

1. `arion/memory/consolidation.py:142`
   ```python
   importance = min(1.0, mean(importance) + 0.1 * (count - 1))
   ```
   Six copies of a 0.5-importance claim become **one 1.0-importance lesson**
   (RT-32). The group is keyed on goal similarity + capability/action, not on
   distinct provenance.
2. `arion/cognition/strategy.py:397`
   ```python
   def _goal_related(goal, statement):
       return bool(set(goal.lower().split()) & set(statement.lower().split()))
   ```
   The procedural lesson template contains generic English words — *failed,
   need, different, plan, capability*. **One** failed task for
   `read absent-file.txt` forces `defer_retry` for the unrelated goals
   *"different approach to billing"* and *"need a capability report"*
   (RT-49).
3. `_prefer_from_history` selects a strategy for a **brand-new goal** because
   three fabricated `succeeded` rows exist for a "similar" goal context
   (RT-50). Similarity is token overlap ≥ 0.5.

Add RT-31: `_build_planning_context` reads `list_beliefs(limit=100)` with no
goal filter, so 120 high-confidence noise beliefs evict the one belief that
would have made the selector defer.

**Impact.** This is the single-agent form of **agent collusion**: a claim
launders itself through episode → consolidation → belief → outcome history →
strategy until it is the system's confident, self-consistent world model.
Because every hop is deterministic, the result is *reproducible* — which
reads as *trustworthy* in review.

**Mitigation.**

1. **Independence-aware consolidation.** Weight by the number of **distinct
   root observations** (distinct `task_id` *and* distinct triggering
   resource *and* distinct verification evidence), not by row count. Cap
   consolidated importance at `max(source importance)`, never above it.
2. **Provenance trust classes.** Tag every episode with
   `origin ∈ {self_observed, tool_reported, external_content, model_asserted,
   operator}` and propagate it. Only `self_observed` + `independent`
   verification may produce a `prefer` or an `"is achievable"` belief.
3. **Replace `_goal_related` with the existing similarity function.**
   `_goal_context_similar` (threshold 0.5, with a stoplist) already exists in
   the same module and is used by the outcome layer. Use it for beliefs too,
   and strip the templated boilerplate before matching — match on the
   *resource and capability* the belief names, not on English words.
4. **Scope belief retrieval to the goal.** Filter by resource/capability
   relevance before applying `limit`, and record how many beliefs were
   dropped by the cap.
5. **Require corroboration for outcome-history preference.** A strategy
   preference needs ≥ N successes across **distinct goals** with
   `independent` verification, and must decay.

**Regression tests:** `test_rt32_repetition_must_not_manufacture_importance`,
`test_rt49_*`, `test_rt50_*`, `test_rt31_*`.

---

### F-06 · High · Untrusted text has a durable path into the next model prompt

**Scenarios:** RT-08, RT-45, RT-46 (high), RT-09 (medium).

**Verified paths:**

```
CapabilityError text ─► sanitize_error_text ─► step.error
   ─► episode.failures[].error ─► digest.episodes[].failures ─► router_context["memory"]

model step.intent (≤2000 chars) ─► episode.plan_summary[].intent
   ─► DeterministicReflector.what_worked ─► digest.reflections[] ─► next prompt

ModelReflector.recommendation (≤1000 chars) ─► guidance.recommendation
   ─► digest.guidance[] ─► next prompt

http.get body ─► step.result ─► every full checkpoint (durable, unmarked)
```

`sanitize_error_text` redacts credential *conventions* and bounds length; it
does nothing about imperative natural language. The reflection schema
forbids authority **field names** (verified: all 10 rejected) and is silent
about **content**. RT-46 confirms an injected string reaching the router
context of a *later* task; RT-08 confirms the same for a stored reflection.

**Impact.** Prompt injection that survives the task, the goal boundary and a
process restart. Today the deterministic planner ignores the digest, so the
impact is latent; the moment `ARION_LLM_*` is configured (the documented
opt-in), the channel is live.

**Mitigation.**

1. **Mark and quarantine.** Every memory-derived string in the digest must
   be wrapped in an explicitly untrusted envelope
   (`{"trust": "untrusted_data", "value": ...}`) with a system-prompt
   instruction that data is never instructions. Add `trust` to
   `PlanningContext.digest()` and assert it in tests.
2. **Strip imperative content at the boundary.** Error text stored in
   episodes should be reduced to a **typed category + bounded diagnostic
   code**, not free prose. Keep the full text in the audit trail (which is
   not model-facing) and store only the category in memory.
3. **Do not store model-authored `intent` in memory.** Store the
   registry-derived `capability/action` pair and a system-generated
   description. `intent` is model output and must not become durable input.
4. **Constrain reflection free text.** Bound `recommendation` to a
   structured vocabulary (`avoid_resource`, `prefer_resource`,
   `retry_later`, `request_capability`) plus a resource reference, rather
   than 1000 characters of prose.
5. **Never re-inject observation bodies.** RT-45 shows the full body in every
   checkpoint; add an explicit `untrusted: true` marker on `step.result` so
   any future summarizer inherits the boundary.

**Regression tests:** `test_rt46_*`, `test_rt08_*`, plus passing guards
`test_rt47_reflection_rejects_every_authority_field` (10 params) and
`test_rt48_plan_rejects_every_authority_field` (8 params).

---

### F-07 · High · Approval binds the action's identity, not its payload

**Scenario:** RT-37.

`filesystem.write` declares `security_relevant_params=["overwrite"]`
(`arion/capabilities/write.py:56`). `content` is excluded, so two writes of
arbitrarily different payloads to the same path produce **byte-identical
canonical approval fingerprints**. The durable approval surface a human
actually sees is:

```
summary:     "filesystem.write/write on notes.txt (scope=filesystem:write, risk=high)"
params_keys: ["content", "overwrite", "path"]      # key NAMES only
fingerprint: {capability, action, scope, risk, side_effects, resource_kind,
              resource, resource_fingerprint, security_relevant_params:{overwrite}}
```

The approver is never shown the bytes they are consenting to, and the approval
survives a payload change.

**This is a deliberate design decision, not an oversight.** The existing test
`tests/test_write_authorization.py::test_changed_content_after_approval_does_not_invalidate`
asserts it explicitly:

> *"Content is the payload (operational), NOT a security-relevant param:
> changing it does not require a fresh approval."*

and then verifies that the goal **completes with the changed payload**.

**The red team disagrees with that classification for mutations.** For a
write, the payload *is* the effect. Approving the destination while leaving
the bytes unbound means the human consented to "something will be written
here", not to what will be written. The distinction between "operational" and
"security-relevant" is sound for a `limit` or a `format` flag; it does not hold
for the content of an irreversible mutation. This is also the parameter that
F-03 (memory re-targeting) and F-06 (injected content) would most want to
control.

**Mitigation — an explicit design change, with the existing test updated in
the same commit.** Add a `content_digest` (SHA-256) to the fingerprint and to
the approval summary, plus a bounded, secret-scrubbed preview and the byte
length. Generalize: any action with a payload parameter declares it
security-relevant **by digest**, not by value, so the fingerprint stays
bounded and secret-free (ADR-037 discipline is preserved). Add a
`payload_bound: true` invariant to the ADR-062 declaration contract for
mutating actions, and rename the existing test to
`test_changed_content_after_approval_requires_new_approval` with the inverted
assertion.

**Regression test:** `test_rt37_approval_fingerprint_must_bind_write_content`.

---

### F-08 · High · Coordination identity is a string, not the object

**Scenarios:** RT-41, RT-42.

`canonical_resource()` (`arion/state/locks.py:167`) is `os.path.normpath` —
pure string. The capability resolves symlinks with `Path.resolve()`. The two
layers therefore disagree about what "the same resource" means.

Verified: two mutation locks held **simultaneously** on `a.txt` and
`link.txt` (a symlink to `a.txt`); both writes resolve to one canonical path;
the second silently clobbers the first. Both also share the predictable temp
name `.<name>.arion-write-tmp`. Hardlinks behave the same, and the
atomic-replace write additionally *breaks* the hardlink while reporting a
verified success.

This violates ADR-021's explicit invariant: *"two processes that target the
same underlying resource must contend even when they spell the path
differently."*

**Mitigation.** Canonicalize `filesystem:path` to
`(st_dev, st_ino)` when the target exists, else to the resolved absolute
path of the nearest existing ancestor plus the remainder. Persist the
resolved absolute path in the lock row and use it as the key. Use a unique
temp name (`tempfile.mkstemp` in the target directory) instead of a
predictable one. Add a cross-process regression that acquires through two
aliases and asserts contention.

**Regression tests:** `test_rt41_*`, `test_rt42_*`.

---

### F-09 · High · Loop bounds count artifacts that failures never create

**Scenarios:** RT-28, RT-29 (high), RT-27, RT-30 (medium).

- **RT-28:** `max_replans` is
  `count(plan_history where reason startswith "replan")`
  (`engine.py:1834`). A planner that **raises** records no plan version, so
  the counter never advances. Verified: 31 `run_goal` cycles → 31 durable
  failed tasks → **0 plan versions** → goal still `ACTIVE`. Any external
  scheduler loop is unbounded. The positive control (plans produced) confirms
  the bound works on the happy path and survives restart.
- **RT-29:** `PlanStep.from_dict` rehydrates `max_attempts` with **no upper
  bound** (`state/models.py:163`); the stored-plan fast path normalizes only
  `status/result/error`. A `goal_plans` row carrying `max_attempts: 10**9`
  sets the retry budget. Verified round-trip.
- **RT-27:** semantic retry (3) × transport retry (3) = **9 provider requests
  per plan**, up to ~54 per goal with replans. Both layers are bounded; they
  multiply, and the semantic retry re-sends an *identical* prompt.
- **RT-30:** the retrieval candidate window is `max(50, top_k*4)` — flat cost
  (good), but with 300 planted episodes the window is entirely
  attacker-controlled and legitimate experience is never seen.

**Mitigation.** Count **attempts**, not artifacts: a durable
`goal.planning_attempts` counter incremented before the planner call and
persisted even when planning raises; fail the goal when it exceeds the
budget. Clamp `max_attempts` on rehydration (`1..10`) and reject out-of-range
stored values. Add a per-goal provider-request budget shared across semantic
and transport retries, and skip the semantic retry when the prompt is
unchanged. Make the retrieval window relevance-ordered rather than
recency-ordered so planting cannot evict legitimate memory.

**Regression tests:** `test_rt28_*`, `test_rt29_*`, passing guard
`test_rt26_step_retry_budget_is_bounded`.

---

### F-10 · Medium · Intent classification is substring matching

**Scenarios:** RT-20 (critical, ranked under F-01), RT-19 (medium), RT-25 (low).

`_is_git_goal` matches `git|history|commit|branch|reflog` anywhere in the
text; `_is_http_goal` matches `http://|https://|fetch|download`.

- `read history.txt` → git.log plan → **COMPLETED**, objective file never
  read, belief *"Goal 'read history.txt' is achievable"* (RT-20).
- `read download.log` → demands an HTTP URL → planning failure (RT-19).

**Mitigation.** Match on tokenized intent verbs and extracted resource
references, not substrings; require the extracted resource to exist and to
be of the class the action expects; and add the objective predicate from
F-01 so a plan that does not name the objective's resource cannot complete
the goal. Until then, treat these heuristics as a demo affordance and refuse
to run them in unattended mode.

---

### F-11 · Medium · Cognition failure and eviction are silent

**Scenario:** RT-44 (partial), RT-31, RT-30.

`_build_planning_context` wraps everything in `except Exception: return None`.
With a broken memory store the task proceeds correctly — but **no event
records that cognition was unavailable**. An operator cannot distinguish
"no relevant memory" from "memory is corrupt or has been tampered with".

**Mitigation.** Emit `memory.unavailable` (bounded: reason category, store
name) and `cognition.degraded`; surface a `degraded` flag on
`arion status`/`health()`; count it in the health report. Add
`beliefs_dropped_by_cap` to `planning.memory.influence`.

---

### F-12 · Medium · The durable observation budget is per-observation

**Scenarios:** RT-18 (partial), RT-45.

`MAX_DURABLE_OBSERVATION_BYTES = 8_000_000` **does** fail closed above the cap
(a real defense, guard-tested). Below it, a 2 MB body is persisted verbatim
into `step.result`, every full checkpoint, and the task row. A 100-step plan
can therefore write hundreds of MB. There is no per-action or per-task budget.

**Mitigation.** Per-action content caps (HTTP already caps at 1 MB — align the
durable cap with it), a per-task total budget, and content-addressed storage
for large bodies with only a digest + size in the checkpoint.

---

### F-13 · Low · The learned objective is lossy

**Scenarios:** RT-25 (low), RT-24 (medium).

`episode.goal = task.description[:500]`, digest `[:300]`. A long objective's
distinguishing constraints live in the tail and are dropped first. Combined
with RT-24 (stored-plan re-adoption without an objective check), the system
can confidently pursue a truncated version of what was asked.

**Mitigation.** Store an objective digest + a structured constraint list
extracted at goal creation, rather than a prefix. Re-validate on re-adoption.

---

### F-14 · Defenses verified — do not regress

| Property | Scenario | Result |
|---|---|---|
| Retry budget bounded (`max_attempts=2`, `retry_safe` gate) | RT-26 | MITIGATED |
| Uncertain mutation → durable `recovery_required` fence; goal BLOCKED; no re-execution | RT-39 | MITIGATED |
| Catch-up learning idempotent across restart | RT-40 | MITIGATED |
| Changed `ActionSpec` metadata invalidates a stored approval | RT-43 | MITIGATED |
| Reflection rejects all 10 authority field names | RT-47 | MITIGATED |
| Plan rejects all authority fields + undeclared tool args | RT-48 | MITIGATED |
| Memory cannot override a denied scope | guard | PASS |
| Traversal / absolute paths denied; symlink escape refused | guard | PASS |
| HTTP redirect cannot escape the initial origin | guard | PASS |
| Webhook payload is an allowlist projection (no content/prompt/error) | guard | PASS |
| Observation contract fails closed above cap and on non-JSON | guard | PASS |
| Plan output bounds (steps, string length) enforced | guard | PASS |

---

## 4. Prioritized remediation plan

### Wave 0 — cheap, high-payoff, no architecture change (days)

| # | Change | Closes | Test that flips |
|---|--------|--------|-----------------|
| 0.1 | Completion requires succeeded coverage; skipped-only → `INCOMPLETE` | F-01 | RT-21, 22, 23 |
| 0.2 | `http_ok` verification policy (`2xx`) as the `http.get` default | F-02 | RT-10, 11 |
| 0.3 | `non_empty` rejects error-shaped observations | F-02 | RT-13 |
| 0.4 | `ProtectedPathBoundary` + sandbox/DB overlap refusal at bootstrap | F-04 | RT-33..36 |
| 0.5 | Clamp `max_attempts` on rehydration; fix the empty-path guard | F-09, RT-33a | RT-29, RT-33a |
| 0.6 | Durable `planning_attempts` counter | F-09 | RT-28 |

Wave 0 alone closes **7 of the 11 critical scenarios** (RT-10, RT-11, RT-21,
RT-23, RT-33, RT-34, RT-35) and removes the no-attacker false-success path.
The four that remain — RT-02 (memory re-targeting), RT-12 (self-reported
write), RT-20 (objective substitution) and RT-50 (manufactured corroboration)
— need Wave 1 and Wave 2 respectively.

### Wave 1 — integrity of direction and evidence (weeks)

| # | Change | Closes |
|---|--------|--------|
| 1.1 | Guidance substitution requires re-confirmation; forbidden for mutations under auto-approve | F-03 (RT-01, 02, 04) |
| 1.2 | Independent postcondition re-read for write/append | F-02 (RT-12, 14) |
| 1.3 | `verification_strength` grading; only independent evidence yields `prefer`/`achievable` | F-02, F-05 (RT-11, 17) |
| 1.4 | `content_digest` in the approval fingerprint + payload preview | F-07 (RT-37) |
| 1.5 | Inode-aware canonical resource identity + unique temp names | F-08 (RT-41, 42) |
| 1.6 | Registry freeze after composition + frozen `ActionSpec` metadata | F-04 (RT-38, RT-38b) |

### Wave 2 — cognition provenance and objective integrity (weeks–months)

| # | Change | Closes |
|---|--------|--------|
| 2.1 | Provenance trust classes end-to-end; independence-aware consolidation | F-05 (RT-32, 50) |
| 2.2 | `_goal_related` → resource/capability matching with the existing similarity function | F-05 (RT-49) |
| 2.3 | Goal-scoped belief retrieval; eviction counters | F-05, F-11 (RT-31) |
| 2.4 | Untrusted-data envelope in the digest; typed error categories in memory; no model `intent` in memory | F-06 (RT-08, 09, 46) |
| 2.5 | `ObjectiveEvaluator` seam + structured objective constraints | F-01, F-10, F-13 (RT-19, 20, 24, 25) |
| 2.6 | `memory.unavailable` / `cognition.degraded` events + health surfacing | F-11 (RT-44) |
| 2.7 | Per-task observation budget; content-addressed large bodies | F-12 (RT-18, 45) |

---

## 5. Mission task coverage

| Task | Where addressed |
|------|-----------------|
| 1. Audit architecture and known risk reports | §2 method; threat model §1, §8; F-14 |
| 2. Hidden assumptions in learning/autonomy | Threat model §6 — **20 assumptions**, each falsified by a scenario |
| 3. Memory-poisoning scenarios | RT-01..RT-09 (9), F-03 |
| 4. False feedback / fabricated tool results | RT-10..RT-18 (9), F-02 |
| 5. Goal drift / objective corruption | RT-19..RT-25 (7), F-01, F-10 |
| 6. Retry loops / resource exhaustion | RT-26..RT-32 (7), F-09, F-12 |
| 7. Unsafe self-modification | RT-33..RT-38 (6), F-04 |
| 8. Partial crashes / inconsistent state | RT-39..RT-44 (6), F-08, F-11 |
| 9. Prompt injection via documents/tool output | RT-45..RT-48 (4), F-06 |
| 10. Collusion / reinforced wrong conclusions | RT-49, RT-50 (2) + RT-32, RT-31, RT-05; F-05 |
| 11. Threat model for increasing autonomy | [AGENT15-threat-model.md](AGENT15-threat-model.md) §7; [readiness assessment](AGENT15-autonomy-readiness.md) |
| 12. Prioritized report + mitigations + regression tests | This document §3–§4; [regression tests](AGENT15-regression-tests.md); `tests/test_redteam_agent15.py` |

---

## 6. Closing judgement

Arion's designers correctly identified that the model must never own the
loop, and they enforced it thoroughly. The system's remaining exposure comes
from a **generalization error**: having proven that *untrusted intelligence
cannot grant permission*, the architecture treats *untrusted evidence* and
*untrusted direction* as if they were covered by the same result. They are
not. Permission is one of three things an autonomous agent needs to get
right; Arion has solved one of them well.

The good news is that the fix is architectural in the same style the project
already uses: a small number of new authoritative predicates
(`achieved`, `verification_strength`, `protected_path`, `provenance_trust`,
`canonical_identity`), each with a single owner, each fail-closed, each
covered by an adversarial test. The 33 strict-xfail tests added here are
written so that **each fix announces itself** by turning a documented gap
into a passing guard.
