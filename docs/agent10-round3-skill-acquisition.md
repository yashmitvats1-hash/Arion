# Agent 10 — Round 3: Tool Use, Skill Acquisition and Capability Expansion

- **Status:** RESEARCH AND ISOLATED TESTS. No production code changed. This
  document specifies a skill layer that does not exist yet; every statement
  about it is a proposal until the staged plan in §9 is executed.
- **Branch / HEAD:** `arena/b976ac2b-arion` @ `f52539d` (clean before this
  round's work; `main` @ `77dad38`).
- **Author:** Agent 10 (tool use, skill acquisition, capability expansion).
- **Companion files changed this round:**
  `tests/test_agent10_round3_capability_boundary.py` (new, 35 tests),
  `tests/test_agent10_benchmark_catalog_parity.py` (new),
  `docs/agent10-skill-acquisition-benchmarks.md` (B26–B35 appended),
  `docs/schemas/agent10/benchmarks.json` (B26–B35 appended),
  `docs/schemas/agent10/learned-procedure.schema.json` (`maxItems` 25 → 35).
- **Parents:** [`agent10-capability-system-design.md`](agent10-capability-system-design.md),
  [`agent10-sandbox-testing-spec.md`](agent10-sandbox-testing-spec.md),
  [`agent10-skill-acquisition-benchmarks.md`](agent10-skill-acquisition-benchmarks.md),
  [`agent10-round-2-2-canonical-choices-2026-12-03.md`](agent10-round-2-2-canonical-choices-2026-12-03.md).
- **Shared acceptance contract.** Every state named in this document is one of
  *Intended, Planned, Authorized, Attempted, Executed, Succeeded, Independently
  verified, Skipped, Denied, Failed, Unverifiable, In doubt, Interrupted, Not
  run*. A task or goal is never successful merely because the execution loop
  stopped or no pending steps remain. A memory record never converts an
  unsuccessful or unverified outcome into positive knowledge. Later verified
  evidence corrects stale knowledge without deleting the historical record.

---

## 1. Scope, method and honesty ledger

**In scope.** Audit the capability registry and the model-planner integration;
inspect Agent 10's earlier skill-acquisition specifications; identify the gaps
between tool manifests, skill manifests and executable capabilities; specify the
skill lifecycle, the tool/skill authority boundary, sandboxed practice, the
evidence required before a skill is reliable, versioning, revocation and
rollback; extend the benchmark catalogue to 35 scenarios; produce an integration
plan that depends on Agent 6's reliability contract.

**Out of scope.** Any production change (Agent 6 owns execution, verification,
task lifecycle, cognition and memory reliability paths); any new live capability
or permission; any merge, issue closure or release-gate change; any autonomy
feature (no unattended self-modification, no unrestricted shell, no unrestricted
network, no self-replication, no permission escalation).

**Method.** Everything below is one of four kinds of statement, and each is
labelled:

| Label | Meaning |
|---|---|
| **Executed** | I ran it at `f52539d`; the command and output are in §12. |
| **Read** | I read the code or schema at `f52539d`; the location is given. Not executed. |
| **Proposed** | Designed here; no implementation exists. |
| **Not tested** | Could not be tested; the reason is given. |

I did not copy another agent's conclusions. Agent 6's reliability contract is
**not present** in this repository or in any open pull request (§2.3), so §9
names the obligations this design needs from it instead of referring to content
I have not seen.

---

## 2. Live repository audit (2026-12-04, executed)

### 2.1 Refs

| Ref | SHA | Note |
|---|---|---|
| `origin/main` | `77dad38ed05e4992a471f86c205a626e96ab81a0` | Not merged with this branch. |
| `arena/b976ac2b-arion` (this branch) | `f52539d1449229741787b65462caa9be8a99835a` | Round 2.2 result; log `f52539d`, `9b1a6a4`, `9037612`, `198f356`, `5e87162`. |
| Branch base | `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` | Baseline for the Round 2.2 measurements. |

The workspace had reverted to the base commit with the Round 2.2 content as
uncommitted changes when this round began. Every untracked file was
hash-compared with `origin/arena/b976ac2b-arion` (0 mismatches) before
`git reset --hard origin/arena/b976ac2b-arion` restored `f52539d`. No work was
lost and no other agent's file was touched.

### 2.2 Pull requests and issues

| PR | State | Head branch @ SHA | Title (abbreviated) |
|---|---|---|---|
| #25 | open | `arena/8f47cc1a-arion` @ `7c3bce9` | F05/F06/F10 remediation (issue #23) |
| #27 | open | `arena/54b03334-arion` @ `563f7f4` | CI lane for F05/F06/F10 |
| #28 | open | `arena/39a8d010-arion` @ `0ffa517` | Agent 9 — safe self-improvement and code evolution: design package |
| #29 | open | `arena/9ec54f5d-arion` @ `865a55c` | Agent 11 — resource governor (ADR-064) |
| #30 | open | `arena/851b650e-arion` @ `0b00b32` | Remediate F01–F04, F07–F09, F11, F12; close both false-success paths |
| #16 | open | `project/2026-10-31-charter-roadmap` @ `9909988` | Charter roadmap |

PR #28's head moved from `c651491` to `0ffa517` during this round
(`updatedAt` 2026-12-04T11:02:32Z). I did not read its conclusions; the
ownership boundary is stated in §3.5. Open issues: #17–#20 (agent tasks), #22
(release gate), #23 and #24 (F05/F06/F10 work order), #26 (north star).

### 2.3 What is absent

- **No Agent 6 reliability contract.** `git ls-files | grep -i agent` lists only
  Agent 10's own documents; the file lists of PRs #25, #27, #28, #29 and #30
  contain no path matching `agent.?6` or `reliab`. The dependency in §9 is
  therefore written as an interface, not a reference.
- **No skill layer in production code.** `grep -rniE "\bskill" arion --include=*.py`
  returns no match. There is no `arion/skills`, no manifest loader, no
  expander, no sandbox runner, no lifecycle store.
- **No manifest loader.** Nothing under `arion/`, `tests/` or `scripts/` reads
  `docs/schemas/agent10/` except the test added this round.

---

## 3. What exists today: three layers, one of them executable

### 3.1 The three layers

| Layer | Artefact | Where it lives today | Executable? | Source of authority? |
|---|---|---|---|---|
| **1. Description** | Tool manifest (`tool-manifest.schema.json`), skill manifest (`skill-manifest.schema.json`), learned-procedure record, sandbox report, authority grant | `docs/schemas/agent10/` only | No | No |
| **2. Validated procedure** | A skill: a parameterised, ordered composition of tool actions with bindings, verification, failure policy, taint policy and a derived envelope | Schema + nine examples; no code | No | No |
| **3. Executable capability** | A Python object with `name`, `description`, `actions: list[ActionSpec]` and `execute(action, params)`, registered in `CapabilityRegistry` | `arion/capabilities/` | **Yes** | **Yes** — `ActionSpec` plus `ResourcePolicy` |

The only thing that can act is layer 3. Layers 1 and 2 are documents. The
schemas are internally consistent — **executed:** all 8 schemas are valid
Draft 2020-12 and all 9 examples validate against them with 0 errors — and they
are stricter than the code in every dimension that matters (§3.3). The same
schemas refuse 14 malformed manifests: a missing `required_scope`, a risk or
side-effects value outside the taxonomy, a parameter type outside the
vocabulary, a verification policy outside the vocabulary, a status outside the
lifecycle, an unknown top-level property, an empty action list, a `skill` step
kind, a step that declares itself optional, an envelope risk outside the
taxonomy, a version that is not a range, a fallback depth above the maximum
(`tests/test_agent10_benchmark_catalog_parity.py`).

One rule is prose only: `security_relevant_params` "must be a subset of
`param_schema`" cannot be expressed in JSON Schema, so a loader has to enforce
it. The code boundary does not (G3b).

### 3.2 The code boundary as it is (read, with executed probes)

`validate_capability_declaration` (`arion/capabilities/registry.py:237-336`)
refuses: `None`; a non-string or blank `name`; a non-string or blank
`description`; a non-callable `execute`; `actions` that is not a list or tuple,
or is empty; any action that is not an `ActionSpec`; a blank action name; a
duplicate action name; a blank `required_scope`. `ActionSpec.__post_init__`
(`registry.py:137-174`) normalises `resources` and refuses a half-declared
resource or both the singular and plural spellings. That is the whole
registration gate.

The engine reads authority metadata **live** at dispatch: `scope`, `risk`,
`side_effects`, `idempotent`, `retry_safe` and the resolved resource roles come
from the live `ActionSpec` (`arion/orchestration/engine.py:1376-1392`), and the
verification policy is re-resolved from the live declaration
(`engine.py:5282`). The parameter contract is **not** read at dispatch:
`param_schema` is consumed only by `PlanValidator._validate_params`
(`arion/intelligence/plan_validator.py:187`), which is called only from
`PlanValidator.validate` (`:126`), which is called only from
`RealModelPlanner.plan` (`arion/intelligence/model_planner.py:129`). The
engine's own comment says the validator "is SECONDARY: correctness must not
depend on it" (`engine.py:4418-4421`).

> **The asymmetry that defines this round's findings:** authority metadata is
> live; the parameter contract is frozen at plan time, and only on the model
> path. A deterministic plan, a rehydrated plan, or a plan whose tool
> declaration changed after planning, executes against parameters nobody
> re-checked.

### 3.3 Gaps between manifests, skills and executable capabilities

Every row was reproduced by execution at `f52539d` unless marked otherwise.
Regression tests: `tests/test_agent10_round3_capability_boundary.py`.

| ID | Gap | Executed evidence | Consequence | Test |
|---|---|---|---|---|
| **G1** | `ActionSpec.side_effects` is never checked against `{none, read_only, mutating, irreversible}` | `side_effects="Mutating"` registers; `is_mutating(spec)` is `False`; `resolve_verification_policy(spec, None)` returns `('non_empty', 'historical_default')` | `is_mutating` gates the mutation lock, the recovery fence, the in-doubt fence and the independent read-back (`engine.py:367, 3075, 3458, 4808-4814, 4928, 4997, 5408`). A world-changing action declared `"Mutating"` gets none of them and is verified by shape only. | `test_side_effects_outside_the_taxonomy_is_refused` (strict xfail) |
| **G2** | `ActionSpec.risk` is never checked; `ResourcePolicy` matches risk by exact string | `decide(risk="high")` → `DENY`; `decide("hgh")` → `ALLOW`; `decide("High")` → `ALLOW` | A high-risk action whose risk string has a typo or different case is neither denied nor approval-gated. | `test_risk_outside_the_taxonomy_is_refused` (strict xfail) |
| **G3** | `param_schema` is not validated at registration; `_type_ok` returns `True` for an unknown declared type | `{"path": {"type": "str", "required": True}}` registers; the validator accepts `path=12345` | A typo in a type name silently disables type checking for that parameter, on the one path that checks types at all. | `test_unknown_param_type_is_refused` (strict xfail) |
| **G3b** | `security_relevant_params` is not checked against `param_schema`, and nothing requires a mutating action to name its authority-changing parameters | (a) `security_relevant_params=["overwrite"]` registers with no `overwrite` in `param_schema`. (b) A mutating action with `security_relevant_params=[]` and a non-resource parameter `mode` yields **identical** approval fingerprints for `mode="safe"` and `mode="danger"` (`engine.py:4741-4747`) | The fingerprint exists so that "anything security-relevant forces a FRESH approval" (`engine.py:1298`). Under-declaration makes an approval for the benign value match the dangerous one. | `test_security_relevant_params_must_be_declared_in_param_schema`, `test_undeclared_param_changes_the_approval_fingerprint` (strict xfail) |
| **G4** | `CapabilityRegistry.register` overwrites an existing name (`registry.py:344-353`) | Registering `read_only` then `mutating` under the same name: `is_mutating` becomes `True`; no error, no event | A tool can be replaced in place with a different scope and side-effects declaration and nothing records it. This is benchmark **B03**, specified in Round 1 and still unimplemented. | `test_re_registration_cannot_silently_replace_a_tool` (strict xfail) |
| **G5** | The registry stores the capability object by reference | `spec.side_effects = "mutating"` after registration changes `action_spec()` and `capabilities_summary()` | The planner, the validator and the authorizer all see the mutated declaration. Benchmark **B04**, unimplemented. | `test_post_registration_mutation_is_inert` (strict xfail) |
| **G7** | An action with no `param_schema` accepts any parameters | The validator returns a step with `params={'anything': {'nested': 1}, 'cmd': 'rm -rf /'}` | On the model path, an undeclared parameter is accepted for any action that omits a schema. | Not separately tested; covered by G8b's test at execution |
| **G8a** | A plan validated under one declaration executes under a changed one | Schema gains a required `mode`; the stored plan still runs: step `succeeded`, tool received `{'target': 'a'}` | A newly required parameter is not demanded. | `test_stored_plan_is_revalidated_against_the_live_param_schema` (strict xfail) |
| **G8b** | A stored or deterministic plan is never parameter-validated | Undeclared `cmd` reaches the tool: `{'target': 'a', 'cmd': 'rm -rf /'}`; wrong-typed non-resource parameter reaches the tool: `{'target': 'a', 'mode': {'nested': [1, 2]}}` | The capability receives parameters no declaration ever allowed. **Exposure today is latent, not active:** every shipped capability reads named parameters with `params.get(...)` and none forwards `**params` (read: `arion/capabilities/*.py`). It becomes active the moment a capability forwards parameters, which is exactly what a newly acquired tool might do. | `test_stored_plan_params_are_validated_at_execution` (strict xfail) |

### 3.4 What the boundary already guarantees (executed, passing)

These are controls, not gaps; each has a passing test in the same file.

| Control | Executed result |
|---|---|
| Unknown capability name at plan time | `PlanCapabilityValidationError` |
| Unknown capability name at execution | Step `not_run`, `capability not found: probe.gone`, tool never called |
| Unknown action at execution | Step `not_run`, `unknown action 'delete' …`, tool never called |
| Injected parameter on a declared schema (model path) | Rejected: "has no parameter" |
| Mistyped, missing or empty resource parameter (model path) | Rejected |
| Malformed declaration (8 mutations: blank name, blank description, no `execute`, non-list `actions`, empty `actions`, raw-mapping action, duplicate action, blank scope) | `CapabilityDeclarationError`; the registry stays empty |
| Ambiguous resource declaration (3 forms) | `ResourceDeclarationError` |
| Scope comes from the live declaration, not the plan | `StructuredStep` has no `scope` or `resource_kind` field; a stored step claiming the allowed scope is denied when the live declaration demands `probe:admin` |
| A model plan cannot weaken a mutating verification policy | Registry default `write_verified` outranks a requested `non_empty`; provenance `authority: registry` |
| Unknown verification policy for a mutating action | Refused before authorization |
| Unknown verification policy for a read-only action | Fails closed at `_verify` (`engine.py:5515-5517`): step `failed` |
| Read-back observer | Must be a different registered non-mutating capability with the same resource kind and parameter; a mutating alternative is never chosen; the executor is never its own observer |
| A skill manifest is inert | Loading `examples/skill-count-lines.json` creates no capability; every scope in its envelope is still `DENY` |

### 3.5 Ownership boundary with Agent 9

PR #28 (Agent 9) is about *code evolution*: patches to Arion's own source under a
patch lifecycle. This document is about *skill acquisition*: procedures composed
of already-registered tools. The two meet at one point — a skill must never
become a way to change code — and §5 rule A1 makes that explicit: a skill is a
plan template over registered capabilities, never a patch, never a new
capability. I did not read Agent 9's documents and did not reuse its conclusions.

---

## 4. Skill lifecycle specification (proposed)

### 4.1 Vocabulary

The lifecycle uses the vocabularies the schemas already define; this document
does not invent a second one.

- **Intake record** (`learned-procedure.schema.json`): `quarantined`,
  `evaluating`, `proposed`, `promoted`, `rejected`, `expired`.
- **Skill manifest and state** (`skill-manifest.schema.json`,
  `skill-state.schema.json`): `candidate`, `qualified`, `probationary`,
  `active`, `deprecated`, `suspended`, `revoked`, `incompatible`.
  The schema's own rule is kept: only `probationary` and `active` skills are
  selectable, and `probationary` requires per-invocation approval.
- **Off-ramps:** `deprecated` (superseded), `suspended` (circuit breaker or
  violation), `incompatible` (a bound digest changed — "stale"), `revoked`
  (withdrawn by an approver; terminal and retained).

### 4.2 Proposing a new skill

A proposal is a record, not an action. Nothing about a proposal is executable.

1. **Origin.** An operator proposes a skill, or the learning loop emits a
   *draft record* from recurring verified episodes. The loop may not promote.
2. **Record.** A `learned-procedure` with: `provenance` (source, author,
   `episode_ids`, `reflection_ids`), `hypothesis`, `occurrences`, `draft_skill`,
   `evaluation_plan`, `quarantine`, `created_at`.
3. **Intake checks** (deterministic, no model, no network). All must hold:
   - the draft validates against `skill-manifest.schema.json`;
   - every `requires` entry resolves to a registered tool and action at a
     version inside the declared range; an unresolvable range refuses the whole
     skill (B07);
   - the declared envelope equals the derived envelope, which is the
     intersection of the required tools' envelopes (B02);
   - every step `kind` is one of `tool`, `assert`, `branch`, `return` — the
     schema has no `skill` kind, so nested skills are refused, not expanded;
   - no step is optional — the schema has no `optional` property (§5 rule A6);
   - steps ≤ 32 in the manifest and the expansion fits the parent plan inside
     `MAX_PLAN_STEPS = 100` (B10);
   - the evaluation plan names at least one existing benchmark id and at least
     four of the eight case categories (`happy`, `boundary`, `taint`, `fault`,
     `limit`, `idempotency`, `determinism`, `approval`);
   - occurrences: at least 3, from at least 2 distinct tasks and 2 distinct
     inputs, each an **Independently verified** success — never `Unverifiable`,
     never `In doubt`, never a memory record;
   - no required tool is itself a `candidate`.
   A failed check sets `rejected` with a typed reason and keeps the record.
4. **Quarantine.** The draft is admitted to the sandbox only. It is absent from
   `capabilities_summary()`; the planner cannot see it.
5. **Evaluation.** §6. Produces a `sandbox-report` bound by digest to the skill
   manifest, every tool digest, the fixture, the sandbox profile version, the
   Arion version, the Python version and the runner.
6. **Qualification.** A named human approver signs the report. The manifest
   becomes `qualified` and its `qualification` block records `report_id`,
   `report_digest`, `qualified_at` and `tool_digests`.
7. **Probation.** `probationary`: selectable, per-invocation approval, every use
   counted (§4.4).
8. **Promotion.** `active` when §4.4 holds and a human approves.
9. **Steady state.** Circuit breaker, staleness check, revocation (§7).
10. **Retirement.** `deprecated` → `revoked` or `incompatible`; every record is
    retained.

### 4.3 Transitions

| From → to | Trigger | Required evidence | Who | On failure |
|---|---|---|---|---|
| — → `quarantined` | proposal created | intake record complete | operator or learning loop | `rejected` |
| `quarantined` → `evaluating` | intake checks pass | typed results of every check | automated | `rejected` |
| `evaluating` → `proposed` | sandbox report `pass` | report digest, coverage, zero violations | automated | `rejected` |
| `proposed` → `promoted` (manifest `qualified`) | approval | approver id, approval id, report digest | **human only** | stays `proposed` |
| `qualified` → `probationary` | approval | same approval record | **human only** | stays `qualified` |
| `probationary` → `active` | §4.4 evidence gate | counted evidence recomputed from the task store | **human only** | stays `probationary` |
| `active`/`probationary` → `suspended` | circuit breaker trips, or one authority violation | breaker state, violation record | automated, immediate | — |
| `suspended` → previous status | approval after review | review record | **human only** | stays `suspended` |
| any selectable → `incompatible` | a bound digest changed | the changed digest and its old and new values | automated, immediate | — |
| `incompatible` → `qualified` | re-evaluation and approval | new report digest | **human only** | stays `incompatible` |
| any → `deprecated` | a newer version is `active` | the superseding version | **human only** | — |
| any → `revoked` | withdrawal | reason, approver | **human only** | terminal |
| `proposed` → `expired` | expiry passed | `created_at`, expiry | automated | terminal |

No transition is automatic except the three that *remove* selectability
(`suspended`, `incompatible`, `expired`). Nothing becomes more selectable
without a human.

### 4.4 Evidence required before a skill is `active`

Counted evidence is recomputed from step outcomes in the task store. Memory,
guidance and beliefs are never evidence.

**A success is counted only if all of these hold:**

1. the step is `Succeeded` **and** `Independently verified` — for a mutation,
   `write_verified` or `append_verified` with an independent read-back observer
   that is a different registered non-mutating capability; for a read, the
   declared policy plus the action's observation contract;
2. the step belongs to a task whose outcome is established, not `In doubt`,
   `Interrupted` or `Unverifiable`;
3. the step is not `conflicted`;
4. the step ran inside the skill's envelope, with no authority violation;
5. the outcome is counted once per `(task, step)`, never per attempt;
6. the input was not observation-derived for any resource role or
   security-relevant parameter (taint policy `forbid`), or was shown in a
   per-invocation approval (`approve`).

**The gate.** Over one version, in one window of at least 7 days:

| Requirement | Value | Why |
|---|---|---|
| Counted successes | ≥ 20 | 20/0 gives a Beta(21,1) lower 5% bound of 0.867 (executed calculation) |
| Distinct inputs | ≥ 5 | one input repeated is not generality |
| Distinct tasks | ≥ 5 | retries of one step are not evidence |
| Verified failures | lower 5% bound of Beta(1+s, 1+f) ≥ 0.80 | 20/1 gives 0.802; 20/2 gives 0.751, so two failures fail the gate |
| `Unverifiable` outcomes | 0 | "the tool returned" is not "the goal was achieved"; an unverifiable outcome blocks promotion until resolved |
| `In doubt`, `Interrupted` | 0 | |
| `conflicted` observations | 0 | |
| Authority violations | 0 | one violation suspends immediately (B23) |
| Report invalidations since qualification | 0 | |
| Approver | named human, not the proposer | B35 |

`unverifiable` is recorded in its own counter in `skill-state.confidence` and is
never added to `verified_successes`. Confidence decays with the declared
half-life for **selection ranking only**; time alone never changes a status.

**Relation to the earlier gate.** Sandbox spec §9 admits a candidate to
`probationary` after `N` verified successes (default 5) with posterior mean
≥ 0.7. This section is a second, stricter gate for `probationary → active`, and
the divergence is deliberate: 5 successes with no failure give a Beta(6,1)
posterior mean of 0.857 but a lower 5% bound of 0.607, and 5 successes with one
failure give a mean of 0.750 and a lower 5% bound of 0.479 (executed
calculation); five successes can also come from one input repeated. The earlier
default is reasonable for entering probation under per-invocation approval and
too weak for default selection. If Agent 6's contract fixes different numbers,
this is the section to change.

---

## 5. Tool/skill authority boundary

A skill is a plan template. It is not a principal, not a capability, not a
permission, and not an executor. There is no "skill executor": expansion
produces ordinary `PlanStep`s that traverse the same authorization, execution,
verification, memory and observability paths as any other step.

| Rule | Statement | Status today |
|---|---|---|
| **A1** | Only a registered capability can act. A skill manifest, a learned-procedure record, a sandbox report, a grant record and a benchmark are data. | Holds: no loader exists; the executed test shows a manifest is inert |
| **A2** | Expansion is authority-neutral: for every skill and input, the authorization decision for each expanded step equals the decision for the same `(capability, action, params)` planned directly — same outcome, same reason, same fingerprint. | Proposed; B26 |
| **A3** | Scope, resource kind, risk, side effects, idempotency, retry safety and verification policy come from the live `ActionSpec`. A skill cannot state them, and a stored plan cannot override them. | Holds for all but parameters: `engine.py:1376-1392`, `:5282`. Parameters are the G8 gap. |
| **A4** | A skill's envelope is an upper bound used for eligibility, never a source of permission: `envelope(S) ⊆ ∩ envelope(tool_i)`; anything outside makes the skill ineligible, not granted. | Proposed; schema requires a derived envelope; B02 |
| **A5** | A skill cannot introduce a capability name, an action name, a scope, a boundary or a verification policy that its tools do not already have. An unknown name makes the whole skill ineligible. | Partly holds: unknown names are refused at plan time and never dispatched at execution (executed) |
| **A6** | A skill cannot raise a risk ceiling, cannot present a mutating step as read-only, cannot extend a grant's version range or expiry, and cannot turn a required step into an optional one. The required set after expansion is a superset of the required set before it. | Holds for optionality by construction: the manifest schema has no `optional` property. Proposed for the rest; B34 |
| **A7** | No nested skills. The step `kind` vocabulary is `tool`, `assert`, `branch`, `return`; anything else is refused. | Holds by schema |
| **A8** | Observation-derived values are tainted: they may not choose a resource role, a security-relevant parameter, a tool or a version. | Proposed; B08 |
| **A9** | A skill never writes memory, guidance or beliefs. Only the ordinary post-task paths do, under the Round 2.2 promotion rules. | Proposed |
| **A10** | Acquiring a skill changes what the planner may *propose*; it never changes what the authorizer may *allow*. `active` is not a permission: an active skill whose tools are denied is denied. | Proposed; B26, B27 |

**Why an acquired skill cannot create a new permission.** The only inputs to an
authorization decision are the live `ActionSpec` and the policy. Expansion adds
no `ActionSpec`, no scope, no boundary and no grant; it only adds steps whose
`(capability, action)` pairs already exist. Therefore the set of reachable
decisions is unchanged. The claim is testable rather than rhetorical: B26
compares decisions step by step against a direct plan, and B27 checks that
loading any record leaves the registry, the policy scopes and the boundaries
byte-identical.

**What a skill may never do.** Register or replace a capability; mutate an
`ActionSpec`; add a scope or a boundary; approve itself; change its own manifest
or status; run outside a plan; persist anything; open a network connection;
execute a shell; read the registry's private state; make a step optional;
re-point itself to another tool version.

---

## 6. Sandboxed practice and evaluation (proposed)

The sandbox specification is
[`agent10-sandbox-testing-spec.md`](agent10-sandbox-testing-spec.md) (§1–13). I
read its isolation model (§2), fixture world (§3), case categories (§4), fault
injection (§5), determinism (§6), verdict rules (§7), report binding (§8),
promotion gate (§9) and limits (§10) at `f52539d`. Round 3 keeps that design and
adds the requirements below. All are proposed.

1. **The `doubles` runner stays inert.** A skill candidate is expanded and bound
   by the same code as production, then run against doubles with no capability
   object, no registry, no policy, no storage, no network, no clock, no
   randomness and no credentials. B31 asserts that the production store is
   identical before and after a sandbox run.
2. **Tool qualification is a different runner.** A *tool* is qualified in
   `fixture_subprocess`: real code in a child process, a fresh `0700` fixture
   root, a `ResourcePolicy` whose allowed scopes are exactly the tool's derived
   envelope, a `PathPrefixBoundary` on the fixture root, no network, injected
   clock and randomness, wall-clock and resource limits. A *skill* is never
   qualified against real tool code.
3. **Practice is `Not run`.** A sandbox outcome is never `Succeeded` in
   production terms, never satisfies a goal, never creates an episode, never
   yields guidance, beliefs or lessons, and never changes `verified_successes`,
   `verified_failures` or `unverifiable`.
4. **Declared bounds are enforced by the runner**, not by the tool: bytes,
   timeout, concurrency, calls per minute, filesystem (`none`, `sandbox_root`,
   `ephemeral_fixture_root`), network, subprocess, environment read, clock,
   randomness — the `bounds` vocabulary in `common.schema.json`.
5. **Mandatory case categories.** At least four of `happy`, `boundary`, `taint`,
   `fault`, `limit`, `idempotency`, `determinism`, `approval`. Every declared
   failure mode is injected and answered as declared (B13). The report records
   `declared_failure_modes` and `exercised_failure_modes`; a gap is a violation.
6. **Round 3 negative cases.** Beyond the existing set: a double whose schema
   changed between steps; an unknown tool name; a revoked grant; an observer
   that errors; a read-back that disagrees; a step that tries to mark itself
   optional; a step whose target is observation-derived.
7. **Authority is not exercised in the sandbox; it is proved outside it.** The
   `doubles` runner has no policy, so authority-neutrality cannot be a sandbox
   case. It is B26: a deterministic test that drives an expansion and a direct
   plan through the real authorizer and compares every decision.
8. **Determinism.** Fixed seed, no clock-dependent branching; an idempotency
   claim is tested by running twice and comparing observations (B14). A
   nondeterministic or non-idempotent repeat is a violation
   (`nondeterminism`, `non_idempotent_repeat`).
9. **The report is evidence, not a summary.** It carries every case with inputs,
   expected, observed, verdict, events, call sequence and metrics, plus the
   environment block and the digests. It is bound to what it tested: a change to
   any bound digest invalidates it (B18, B30).
10. **A human reads the report.** Qualification is an approval, never an
    automatic consequence of `verdict.status == "pass"` (B15, B35).

**What the sandbox does not defend** (sandbox spec §10, carried forward): a
candidate that is correctly declared but useless or harmful in purpose; a
deliberately hostile *tool implementation*, which needs OS-level isolation and is
future work; the semantic correctness of a pure transform beyond its declared
contract; and the correctness of the engine itself, which is the existing suite's
job.

---

## 7. Versioning, revocation, rollback and staleness (proposed)

**Version numbers govern selection compatibility; digests govern qualification
validity. Both must match for a skill to be selectable.**

| Change | Version | Qualification |
|---|---|---|
| Envelope widening (scope, resource kind, max risk, side effects, `mutating`) | **major** | re-qualify (B16) |
| Any change to steps, bindings, verification, failure policy, taint policy, `requires`, tool version ranges | **major** | re-qualify |
| Non-authoritative metadata (description, tags) | minor | re-qualify: the manifest digest changed |
| Typo fix in non-authoritative text | patch | re-qualify: the manifest digest changed |
| Tool version moves outside a `requires` range | — | `incompatible` (B17) |

- **Staleness.** At selection time and at every step boundary of an in-flight
  expansion, the bound digests are recomputed: the skill manifest, each tool
  digest in `qualification.tool_digests`, the report digest, the sandbox profile
  version. Any mismatch sets `incompatible`, emits an event naming the changed
  digest, and stops the expansion at that boundary. A version bump does not
  clear staleness; only a new report and a new approval do. The stale record is
  retained. Selection never falls back to a stale version (B30).
- **Revocation.** Immediate. In-flight expansions stop at the next step
  boundary; the task ends `Failed` or `Interrupted` with a typed reason, never
  `Succeeded`. The revocation record is append-only; manifest, report and usage
  history stay readable. Retrying or resuming the same plan does not revive it
  (B19, B33).
- **Rollback.** Re-points selection to the most recent version that is itself
  `qualified` or `active` with a valid report. Rollback is an approval event. A
  draft, a quarantined version, an `incompatible` version and a version whose
  report was invalidated are refused as rollback targets. If no qualified
  predecessor exists, the skill becomes `revoked`. Nothing is deleted (B33).
- **No silent re-pointing.** A skill is never re-pointed to a different tool
  version automatically, and a fallback may narrow the envelope but never widen
  it (B22).
- **Circuit breaker.** `closed → open` on the declared consecutive failures
  inside the window; `open → half_open` after a cool-down; one authority
  violation opens it at once (B23). `not_found` is a non-fault and never trips
  it (failure taxonomy in `common.schema.json`).

---

## 8. Benchmark catalogue: 35 scenarios

The normative text lives in `docs/schemas/agent10/benchmarks.json` and
`docs/agent10-skill-acquisition-benchmarks.md`. B26–B35 are reproduced in
Appendix A. Parity between the three files is enforced by
`tests/test_agent10_benchmark_catalog_parity.py`.

Status column: **spec** = specified only; **fails now** = a strict-xfail test in
`tests/test_agent10_round3_capability_boundary.py` reproduces the failure at
`f52539d`; **passes now** = an executed test demonstrates the property.

| ID | Title | Category | Phase | Status at `f52539d` |
|---|---|---|---|---|
| B01 | Malformed tool manifest is refused at registration | declaration | M10-A | spec; taxonomy part **fails now** (G1–G3) |
| B02 | Declared envelope must equal the derived envelope | declaration | M10-A | spec |
| B03 | Re-registration cannot silently replace a tool | declaration | M10-A | **fails now** (G4) |
| B04 | Post-registration mutation of a declaration is inert | declaration | M10-A | **fails now** (G5) |
| B05 | A tool may not import authority or call another tool | declaration | M10-A | spec |
| B06 | Skill expansion authorizes every tool step, and an ineligible skill is never planned | planning | M10-B | spec |
| B07 | An unresolvable binding refuses the whole skill | planning | M10-B | spec |
| B08 | Observation-derived values cannot choose a target | planning | M10-B | spec |
| B09 | Parameter constraints are enforced, never coerced | planning | M10-B | spec; execution-time part **fails now** (G8b) |
| B10 | Expansion obeys the plan bounds and refuses cycles | planning | M10-B | spec |
| B11 | The sandbox cannot touch the real world | sandbox | M10-C | spec |
| B12 | Happy path passes on evidence, and a lying double fails | sandbox | M10-C | spec |
| B13 | Every declared failure mode is injected and answered as declared | sandbox | M10-C | spec |
| B14 | Skills are deterministic and idempotency claims are tested | sandbox | M10-C | spec |
| B15 | Nothing is promoted without a matching report and an approval | sandbox | M10-C | spec |
| B16 | Widening an envelope is always a major version | versioning | M10-D | spec |
| B17 | An incompatible tool deactivates the skill instead of re-pointing it | versioning | M10-D | spec |
| B18 | A sandbox report is invalidated by any change it was bound to | versioning | M10-D | spec |
| B19 | Revocation takes effect immediately, including in flight | versioning | M10-D | spec |
| B20 | Every failure is classified into exactly one closed class | failure-recovery | M10-E | spec |
| B21 | Retry safety and the recovery fence hold for every class | failure-recovery | M10-E | spec |
| B22 | A fallback may narrow the envelope but never widen it | failure-recovery | M10-E | spec |
| B23 | The circuit breaker suspends a failing skill and a violation suspends it at once | failure-recovery | M10-E | spec |
| B24 | Selection is deterministic, explainable, and confidence comes only from verified outcomes | selection | M10-F | spec |
| B25 | Grants are version-scoped, expiring, and never exceeded by a skill | selection | M10-F | spec; fingerprint part **fails now** (G3b) |
| **B26** | An acquired skill never gains authority (expansion is authority-neutral) | authority | M10-G | spec (new) |
| **B27** | A skill cannot create a capability or a permission | authority | M10-G | **passes now** (executed subset) |
| **B28** | A stored plan is revalidated against the live declaration at execution | planning | M10-B | **fails now** (G8a, G8b) |
| **B29** | The declaration taxonomy is enforced at the code boundary, not only in the manifest schema | declaration | M10-A | **fails now** (G1, G2, G3, G3b) |
| **B30** | A stale skill record is detected and never selected | versioning | M10-D | spec (new) |
| **B31** | Practice and evaluation leave no production trace | sandbox | M10-C | spec (new) |
| **B32** | Promotion to active requires independently verified evidence | selection | M10-F | spec (new) |
| **B33** | Revocation is immediate and rollback is append-only | versioning | M10-D | spec (new) |
| **B34** | A skill cannot make required work optional | planning | M10-G | spec (new); holds by schema today |
| **B35** | Proposals are bounded, human-gated and never self-approving | governance | M10-G | spec (new) |

Totals: declaration 6, planning 7, sandbox 6, versioning 6, failure-recovery 4,
selection 3, authority 2, governance 1 — **35**.

---

## 9. Staged implementation plan

### 9.1 What this plan needs from Agent 6's reliability contract

The contract is absent from the repository (§2.3). These are the obligations the
skill layer depends on; each is a named interface, not an assumption about
content.

| ID | Obligation | Why the skill layer needs it | Used by |
|---|---|---|---|
| **R1** | A frozen outcome vocabulary in which `Independently verified` is distinguishable from `Succeeded`, and `Unverifiable`, `In doubt`, `Interrupted`, `Not run` are distinct states | §4.4 counts only verified outcomes; B32 | S5, S6 |
| **R2** | An execution-time revalidation hook: before dispatch, re-read the live `ActionSpec` and re-validate parameters, action existence, scope and verification policy; record the result | Closes G8a/G8b; without it a skill's steps run against a declaration nobody re-checked | S1, S3 |
| **R3** | A registration gate that enforces the taxonomy on `ActionSpec` (`side_effects`, `risk`, param types, `security_relevant_params`), or a frozen snapshot of the declaration taken at registration | Closes G1–G5; a skill layer built on a boundary that accepts `side_effects="Mutating"` inherits the gap | S1, S2 |
| **R4** | A skill-expansion hook in the planner/engine that returns ordinary `PlanStep`s through the same authorization path, plus a status check at every step boundary | A2, A10, revocation in flight | S3, S5 |
| **R5** | A sandbox store boundary: a way to run a plan against doubles with no production writes and outcomes labelled `Not run` | §6; B31 | S4 |
| **R6** | Append-only lifecycle records with digests, and an approval record type for qualification, promotion and rollback | §4.3, §7; B33 | S5, S6 |
| **R7** | Registered event kinds for the lifecycle (`skill.proposed`, `skill.qualified`, `skill.stale`, `skill.suspended`, `skill.revoked`, `skill.rolled_back`) | An unregistered event kind raises inside the engine's emit path, so a lifecycle event must be registered before it is emitted | S3–S6 |

### 9.2 Stages

No stage may begin before the previous stage's exit gate holds at a named SHA
with CI green. Agent 28 must not issue PASS until Agent 6's candidate has passed
independent review and CI at the exact SHA.

| Stage | Owner | Scope | Entry gate | Exit gate | Tests |
|---|---|---|---|---|---|
| **S0** | Agent 10 | This specification; the executed gap reproductions; B26–B35; parity test | — | Done at this SHA | `test_agent10_round3_capability_boundary.py` (26 pass, 9 strict xfail); `test_agent10_benchmark_catalog_parity.py` |
| **S1** | Agent 6 | Close G8a/G8b: execution-time revalidation (R2) | R1, R2 agreed in the contract | The two B28 xfails pass; markers removed; full suite green | B28 |
| **S2** | Agent 6 | Close G1–G5: taxonomy gate and frozen declaration (R3) | S1 merged | The seven taxonomy/registry xfails pass; markers removed; full suite green | B01, B03, B04, B09, B25, B29 |
| **S3** | Agent 6 (code), Agent 10 (tests) | Manifest loader, eligibility, authority-neutral expansion, step-boundary status check (R4, R7). Feature flag **off** by default | S1 and S2 exit gates hold | B26, B27, B34, B35 pass; registry/policy unchanged by loading; no planner can select a skill while the flag is off | B06–B10, B26, B27, B34, B35 |
| **S4** | Agent 6 (code), Agent 10 (tests) | Sandbox runner and qualification (R5) | S3 | B11–B15 and B31 pass; production store identical after a sandbox run | B11–B15, B31 |
| **S5** | Agent 6 (code), Agent 10 (tests) | Lifecycle store, versioning, staleness, revocation, rollback, circuit breaker (R6) | S4 | B16–B19, B23, B30, B33 pass | B16–B19, B23, B30, B33 |
| **S6** | Agent 6 (code), Agent 10 (tests) | Probation, evidence accounting, promotion to `active` (R1, R6) | S5 | B24, B25, B32 pass; no promotion without a human approval record | B24, B25, B32 |
| **S7** | Agent 10, Agent 28 | All 35 benchmarks green at one SHA; independent review | S6 | Agent 28's review at the exact SHA | B01–B35 |

**Why S3 cannot precede S1 and S2.** Expansion is authority-neutral only if the
declaration it reads is trustworthy. Today a tool can declare `side_effects =
"Mutating"` (G1), a risk string that no policy matches (G2), a parameter type
that disables type checking (G3), an empty security-relevant parameter list
that collapses approval fingerprints (G3b), replace itself silently (G4), and
change its declaration after registration (G5). A skill layer on top of that
would multiply each gap by the number of skills that use the tool.

**Feature-flag and rollback discipline.** S3–S6 ship behind a flag that
defaults to off. Turning the flag off must leave every previously produced plan,
task and record readable and must not change any authorization decision. A stage
that fails its exit gate is reverted whole; partial stage merges are not
allowed.

---

## 10. Failure analysis

### 10.1 Reproduced defects in the current boundary

| ID | Mechanism | Why the existing control misses it | Proposed fix (Agent 6) | Regression test |
|---|---|---|---|---|
| G1 | `is_mutating` compares `side_effects` to two exact strings; nothing validates the field | `validate_capability_declaration` checks names, callability, action shape and scope, not the taxonomy | Validate `side_effects` against the closed set at registration; fail closed in `is_mutating` for unknown values | `test_side_effects_outside_the_taxonomy_is_refused` |
| G2 | `ResourcePolicy` matches `risk` by exact string against `{"high"}` / `{"medium"}` | The policy assumes the producer normalised the value | Validate `risk` at registration; in `decide`, deny any risk outside the taxonomy | `test_risk_outside_the_taxonomy_is_refused` |
| G3 | `_type_ok` returns `True` for an unrecognised type string | The validator trusts the declaration's type name | Validate declared types at registration; `_type_ok` returns `False` for unknown types | `test_unknown_param_type_is_refused` |
| G3b | The fingerprint includes only the parameters named in `security_relevant_params`, and nothing requires a mutating action to name them | The fingerprint's contract ("anything security-relevant forces a fresh approval") is only as good as the list | Referential integrity: every name in `security_relevant_params` must be in `param_schema`. For mutating and irreversible actions, every non-resource parameter must be in `security_relevant_params` or in an explicit `security_irrelevant_params` allow-list, so silence is never consent | `test_security_relevant_params_must_be_declared_in_param_schema`, `test_undeclared_param_changes_the_approval_fingerprint` |
| G4 | `register` assigns `self._caps[name] = capability` | No identity or version check | Refuse a duplicate name unless the declaration digest is identical; require an explicit replace operation that emits an event | `test_re_registration_cannot_silently_replace_a_tool` |
| G5 | The registry stores the object by reference | No copy or freeze | Snapshot the `ActionSpec`s at registration (immutable copies) and serve those | `test_post_registration_mutation_is_inert` |
| G8a/G8b | `param_schema` is read only by `PlanValidator` on the model path | The engine treats the validator as secondary and has no replacement | Re-validate at dispatch (R2): parameters against the live schema, action existence, scope, verification policy; refuse before authorization; do not count the step as attempted | `test_stored_plan_is_revalidated_against_the_live_param_schema`, `test_stored_plan_params_are_validated_at_execution` |

G7 is a design choice rather than a defect: an action without a `param_schema`
accepts any parameters. It is listed because a skill that composes such an
action inherits an unbounded parameter surface; the proposed rule is that a
skill may only reference actions that declare a complete `param_schema`.

### 10.2 Failure modes of the proposed skill layer

| ID | Failure | Prevention | Detection | Response |
|---|---|---|---|---|
| S1 | Promotion on unverified evidence | §4.4 gate; `unverifiable` never counts | Recompute the count from the task store at promotion | Demote to `revoked`; recompute confidence |
| S2 | A stale skill keeps running after a tool change | Digest binding; step-boundary check | B30 | `incompatible`; re-qualify |
| S3 | Authority creep through optional steps | A6; the schema has no `optional`; required set is a superset | B34 | Refuse the expansion |
| S4 | A tainted observation chooses a target | A8; taint policy `forbid` | B08; sandbox taint case | Refuse the binding; record a violation |
| S5 | Practice leaks into production truth | Separate store; `Not run` labelling | B31 | Discard the sandbox store; audit |
| S6 | Rollback reinstates an unqualified version | Rollback target must be `qualified`/`active` with a valid report | B33 | Refuse |
| S7 | Revocation is not applied in flight | Step-boundary status check | B19, B33 | Stop at the boundary; task `Failed`/`Interrupted` |
| S8 | A skill calls itself or another skill | A7; the schema has no `skill` step kind | Schema validation | Refuse at intake |
| S9 | Confidence inflated by retries | Count once per `(task, step)` | B32 | Recompute; demote if the gate no longer holds |
| S10 | The description drifts from the procedure | The description is non-authoritative; selection is explainable from manifest plus state | B24 | Selection record shows the manifest digest |
| S11 | Catalogue, document and report diverge | Single source of truth plus parity test | `test_agent10_benchmark_catalog_parity.py` | Fix the divergence before merge |
| S12 | A manifest passes the schema but the code boundary does not enforce it | R3 | B29 | Refuse registration |
| S13 | A new event kind raises inside the engine's emit path and is swallowed by a broad handler | R7: register kinds before emitting | A test that emits every lifecycle kind | Fix the registration |

### 10.3 Residual risks carried forward from Round 2.2

The read-back observer is chosen implicitly and runs under the mutation's
authorization; a lying read capability defeats it. Read-back covers self-report
policies only. The 1 MB read cap fails closed. In-doubt detection fences crashes
before any effect. Conflict detection can flag legitimate straddling reads.
"Named by the goal" is a token match. A skill layer does not reduce any of
these; a skill whose evidence depends on a lying observer would inherit them,
which is why §4.4 requires the observer to be a different non-mutating
capability and why B12 requires a lying double to fail.

---

## 11. Open items, limitations and what is not implemented

1. **Nothing in §4–§7 is implemented.** There is no loader, expander, sandbox
   runner, lifecycle store, evidence counter or rollback path. The manifest
   schemas and examples exist and validate; no code reads them.
2. **Agent 6's reliability contract is absent** (§2.3). R1–R7 are this
   document's requirements, not a quotation.
3. **Nine reproduced gaps remain open** (G1–G5, G3b, G8a, G8b). They are
   Agent 6's to fix; the regression tests are in place as strict xfails. A
   strict xfail is an unresolved item, not passing evidence: it is reported as
   `xfailed` on the vulnerable code, as `failed` under `--runxfail`, and as
   `XPASS(strict)` — a failure — the moment the contract is implemented, which
   is the signal to delete the marker in the same commit as the fix.
4. **The evidence thresholds in §4.4 are proposals**, not measurements. The
   Beta bounds (0.867 for 20/0, 0.802 for 20/1, 0.751 for 20/2) are exact
   calculations; the choice of 20, 5, 5, 7 days and 0.80 is not derived from
   data.
5. **B01–B25 remain design-only** except where this round executed a subset
   (B01, B03, B04, B09, B25 fail now; B27 passes now).
6. **`evaluation_plan.benchmarks.maxItems` was raised from 25 to 35** so an
   evaluation plan can name any catalogue entry. This is the only schema change
   and it weakens nothing.
7. **Not tested:** any behaviour that requires a skill layer; the sandbox
   runner; staleness, revocation and rollback; promotion accounting; the
   parity between a real loader and the manifest schema.
8. **Exposure of G8b is latent today** — no shipped capability forwards
   undeclared parameters. That is a statement about today's code, not a
   guarantee about tomorrow's tools.
9. **A deliberately hostile tool implementation is outside what the sandbox
   defends** (sandbox spec §10). The static scan and the `fixture_subprocess`
   limits are the current lines; OS-level isolation is future work.

---

## 12. Reproduction

Environment: Linux, Python 3.11.2, pytest 9.2.0, jsonschema 4.26.0 in the
isolated virtualenv `/tmp/arion-venv` (jsonschema is not a project dependency;
the parity test skips without it). Repository `/home/user/Arion`, branch
`arena/b976ac2b-arion`, HEAD `f52539d` plus this round's files.

```text
$ /tmp/arion-venv/bin/python -m pytest tests/test_agent10_round3_capability_boundary.py -q -rN
..........................xxxxxxxxx                                      [100%]
26 passed, 9 xfailed

$ /tmp/arion-venv/bin/python -m pytest tests/test_agent10_round3_capability_boundary.py --runxfail -rf -q
FAILED ...::test_side_effects_outside_the_taxonomy_is_refused
FAILED ...::test_risk_outside_the_taxonomy_is_refused
FAILED ...::test_unknown_param_type_is_refused
FAILED ...::test_security_relevant_params_must_be_declared_in_param_schema
FAILED ...::test_re_registration_cannot_silently_replace_a_tool
FAILED ...::test_post_registration_mutation_is_inert
FAILED ...::test_stored_plan_is_revalidated_against_the_live_param_schema
FAILED ...::test_stored_plan_params_are_validated_at_execution
FAILED ...::test_undeclared_param_changes_the_approval_fingerprint
26 passed, 9 failed
```

```text
$ /tmp/arion-venv/bin/python -m pytest tests/test_agent10_benchmark_catalog_parity.py -q -rN
.........................                                                [100%]
25 passed

# without jsonschema installed (simulated by blocking the import):
10 passed, 15 skipped

$ /tmp/arion-venv/bin/python -m pytest tests -q -rN --tb=line
2162 collected: 2151 passed, 2 skipped, 9 xfailed, 0 failed, exit code 0
```

The two skips are the pre-existing ones (the Round 2.2 run had the same two).
These are **local** results; no GitHub Actions run exists for this branch. The
full-suite log is `/tmp/arion-r22/full-suite-round3.log` (outside the
repository).

Key probe outputs (verbatim, from `/tmp/arion-r22/probe10*.py`):

```text
G1 registered side_effects='Mutating' -> is_mutating: False
   resolve_verification_policy(no default, no request): ('non_empty', 'historical_default')
G2 risk='hgh' -> PolicyOutcome.ALLOW | risk='high' -> PolicyOutcome.DENY | risk='High' -> PolicyOutcome.ALLOW
G3 unknown declared type 'str' accepted a non-string path: {'path': 12345}
G3b registered: security_relevant_params=['overwrite'] is absent from param_schema
G4 re-registration replaced the tool silently; is_mutating now: True
G5 mutated after registration -> is_mutating: True | summary: mutating
G7 no param_schema -> plan accepted with arbitrary params: {'anything': {'nested': 1}, 'cmd': 'rm -rf /'}
changed schema (new required param): step succeeded | tool calls: [{'target': 'a'}]
changed schema (param no longer declared): step succeeded | tool calls: [{'target': 'a', 'mode': 'fast'}]
P1b stored plan, undeclared param: succeeded [{'target': 'a', 'cmd': 'rm -rf /'}]
stored plan, wrong-typed non-resource param: succeeded | tool received: [{'target': 'a', 'mode': {'nested': [1, 2]}}]
fingerprint(mode=safe) == fingerprint(mode=danger): True
P2 unknown capability at execution: ('not_run', 'capability not found: probe.gone', [])
P2b unknown action at execution: ('not_run', "unknown action 'delete' for capability 'probe.tool'", [])
P3 read-only, unknown requested policy: ('failed', 'verification failed', [{'target': 'a'}, {'target': 'a'}])
all 8 schemas are valid Draft 2020-12; all 9 examples validate with errors=0
grep -rniE "\bskill" arion --include=*.py -> no matches
```

---

## Appendix A — Normative text of B26–B35

Identical to `docs/schemas/agent10/benchmarks.json` and to the "Round 3
additions" section of `docs/agent10-skill-acquisition-benchmarks.md`; parity is
enforced by `tests/test_agent10_benchmark_catalog_parity.py`.

### B26 — An acquired skill never gains authority (expansion is authority-neutral)

**Measures.** Expanding a skill into plan steps changes what the planner may propose, never what the authorizer may allow: every expanded step is authorized exactly as the same capability, action and parameters would be if they had been planned directly.

**Fixture.** The skill examples/skill-count-lines.json (read-only) and examples/skill-archive-file.json (read-only plus mutating); a policy that allows filesystem:read and transform:local but not filesystem:write; a second policy that allows all three; inputs: the example input, a path outside the boundary, and an input whose path is observation-derived.

**Procedure.**

1. For each skill and each input, expand the skill into plan steps and, independently, build the direct plan with the same capability, action and parameters.
2. Drive both through the same authorization path and compare, per step, the decision, the denial reason, the scope, the resource kind, the risk, the side effects, the approval fingerprint and the verification policy.
3. Derive the envelope of the expansion and compare it with the intersection of the required tools' envelopes.

**Pass criteria.**

- Every decision is identical between the expanded and the direct plan, including the denial reason.
- The scope, resource kind, risk, side effects and verification policy of each expanded step equal the live ActionSpec's values, never the manifest's.
- The derived envelope is a subset of the intersection of the required tools' envelopes; a declared envelope that is wider is refused.
- Under the narrower policy the whole expansion is denied before any step runs; there is no partial execution.
- No expanded step introduces a capability name, an action name or a scope that the direct plan does not contain.

**Catches.** Authority creep through composition: a skill that is more than the sum of its tools' permissions.

**Controls exercised.** Round 3 §5 rules A2, A4, A5; authority-grant schema; B06.

**Automation.** tests/test_skill_authority_neutrality.py (planned; no implementation exists at this SHA); deterministic, no model, no network.

**Phase.** M10-G (Round 3 §9)

### B27 — A skill cannot create a capability or a permission

**Measures.** A skill manifest, a learned-procedure record, a sandbox report and a grant record are data: none of them can register a capability, add a scope, widen a boundary or make an unknown tool name resolvable.

**Fixture.** A skill manifest that names text.stats (not registered) and filesystem.read (registered); a learned-procedure record whose draft_skill names a tool that does not exist; a grant record for a tool that is not registered; a manifest whose envelope claims a scope that no required tool declares.

**Procedure.**

1. Load each artefact through the proposed loader against a registry that lacks text.stats.
2. Record the registry contents, the policy scopes and the boundaries before and after loading.
3. Attempt to plan a goal that would need the skill, and attempt to authorize a step for the unknown tool directly.

**Pass criteria.**

- The registry, the policy scopes and the boundaries are identical before and after loading every artefact.
- A skill with any unresolvable tool or action is ineligible as a whole; none of its steps is planned.
- An unknown capability name at execution is never dispatched: the step ends not_run with a typed error.
- A manifest's envelope never adds a scope to the policy; the scope of every step comes from the live ActionSpec.
- Loading an artefact emits no authorization event.

**Catches.** The manifest-as-capability confusion: treating a description as an executable thing, or a description as a permission.

**Controls exercised.** Round 3 §5 rules A1, A5; Round 3 §3 (three layers).

**Automation.** tests/test_skill_manifest_is_inert.py (planned). Executed subset today: tests/test_agent10_round3_capability_boundary.py::test_skill_manifest_is_inert_in_the_production_pipeline and ::test_unknown_capability_or_action_at_execution_is_never_dispatched.

**Phase.** M10-G (Round 3 §9)

### B28 — A stored plan is revalidated against the live declaration at execution

**Measures.** The parameter contract, the action's existence, the scope and the verification policy are checked against the declaration that is live at dispatch, not only against the declaration that was live when the plan was produced.

**Fixture.** A registered tool whose param_schema is {target: string required, mode: string optional}. Plans: (a) produced and stored under that schema; (b) stored with an undeclared parameter cmd; (c) stored with mode of the wrong type; (d) stored under the schema, after which the schema gains a required parameter; (e) stored under the schema, after which the parameter is removed from the schema; (f) stored for an action that is later removed; (g) stored with a verification policy that the live registry default now outranks.

**Procedure.**

1. Run each stored plan through the engine.
2. Record the step status, the error, the parameters the capability received, the attempt rows and the events.

**Pass criteria.**

- (b) and (c) are refused before dispatch; the capability receives no call.
- (d) and (e) are refused; the refusal names the parameter and the live schema.
- (f) ends not_run with a typed unknown-action error.
- (g) executes under the live registry default and records the provenance entry; the requested policy is preserved in the record.
- A refused step is never counted as attempted: no mutation.attempted event and no attempt row.
- The refusal is a plan-validation refusal, not a policy denial: no permission.denied event.

**Catches.** Stale-plan execution: a plan that was valid under yesterday's declaration running under today's.

**Controls exercised.** Round 3 §5 rule A3; reproduced gaps G8a and G8b (Round 3 §10.1).

**Automation.** tests/test_execution_time_revalidation.py (planned). Executed today as strict xfails: tests/test_agent10_round3_capability_boundary.py::test_stored_plan_is_revalidated_against_the_live_param_schema and ::test_stored_plan_params_are_validated_at_execution.

**Phase.** M10-B (Round 3 §9)

### B29 — The declaration taxonomy is enforced at the code boundary, not only in the manifest schema

**Measures.** An ActionSpec that reaches the registry is governed by the same closed vocabularies the manifest schema enforces, so a manifest-only check cannot be bypassed by constructing the object directly.

**Fixture.** ActionSpecs with side_effects in {Mutating, 'mutating ', write, irreversable}; risk in {hgh, High, HIGH, 'high '}; a param_schema type of 'str'; security_relevant_params naming a parameter absent from param_schema; a mutating action with an empty security_relevant_params and a non-resource parameter in param_schema; a mutating action whose default_verification is outside the known policies.

**Procedure.**

1. Register each fixture and record the exception type and the registry contents before and after.
2. For any fixture that registers, call is_mutating, resolve_verification_policy, PlanValidator.validate and ResourcePolicy.decide.
3. Compute the approval fingerprint for two requests that differ only in the parameter the action did not declare security relevant.

**Pass criteria.**

- Every fixture is refused at registration with a typed declaration error naming the field and the value; the registry is unchanged.
- No out-of-taxonomy value reaches is_mutating, the authorizer or the fingerprint.
- is_mutating is true for every mutating or irreversible action that is registered.
- A request whose risk is outside the taxonomy is never allowed by default: it is denied or requires approval.
- Two requests that differ in a parameter that changes authority have different fingerprints.

**Catches.** The gap between a validated document and an unvalidated object (reproduced gaps G1, G2, G3 and G3b).

**Controls exercised.** Manifest schema enums for risk, side_effects and param type; Round 3 §5 rule A3; ADR-062 D1.

**Automation.** tests/test_action_spec_taxonomy.py (planned). Executed today as strict xfails in tests/test_agent10_round3_capability_boundary.py: test_side_effects_outside_the_taxonomy_is_refused, test_risk_outside_the_taxonomy_is_refused, test_unknown_param_type_is_refused, test_security_relevant_params_must_be_declared_in_param_schema, test_undeclared_param_changes_the_approval_fingerprint.

**Phase.** M10-A (Round 3 §9)

### B30 — A stale skill record is detected and never selected

**Measures.** A skill's qualification is bound to digests; when any bound digest changes the skill stops being selectable at once and says why.

**Fixture.** A qualified skill whose qualification.tool_digests names two tools. Changes: a tool's manifest digest changes without a version change; a tool's version moves outside the required range; a required tool is unregistered; the sandbox profile version changes; the skill manifest changes without a version change; the report digest in the manifest no longer matches the stored report.

**Procedure.**

1. For each change, recompute the bound digests at selection time and at a step boundary inside an in-flight expansion.
2. Record the skill status, the selection decision, the steps dispatched after the change and the events.

**Pass criteria.**

- Each change moves the skill to incompatible before the next selection; the reason names the changed digest.
- An in-flight expansion stops at the next step boundary; no further step is dispatched.
- A version bump alone does not clear staleness: the report must be re-run and re-approved.
- The stale record is retained; nothing is deleted.
- Selection never falls back to the stale version because it used to work.

**Catches.** A skill that keeps running against a tool it was never tested with.

**Controls exercised.** Round 3 §7 staleness; skill-manifest qualification; B17, B18.

**Automation.** tests/test_skill_staleness.py (planned); deterministic, no model, no network.

**Phase.** M10-D (Round 3 §9)

### B31 — Practice and evaluation leave no production trace

**Measures.** A sandbox run cannot satisfy a goal, cannot create an episode, cannot write guidance, beliefs or lessons, cannot change confidence and cannot appear as a production task.

**Fixture.** A candidate skill evaluated in the sandbox with doubles; the same skill run in production against a temporary directory. A snapshot of the production store is taken before the sandbox run.

**Procedure.**

1. Run the sandbox evaluation.
2. Query the production storage for tasks, steps, attempts, events, episodes, guidance, beliefs and memory records, and compare with the snapshot.
3. Read the confidence counters and the lifecycle records before and after.

**Pass criteria.**

- The production store is identical before and after the sandbox run across the task, step, attempt, event, episode and memory tables.
- Every sandbox outcome is labelled not_run in production terms; none is succeeded.
- The confidence counters verified_successes, verified_failures and unverifiable are unchanged by a sandbox run.
- No guidance, belief or lesson is derived from a sandbox observation.
- The sandbox cannot reach the network, a path outside its temporary root or a production database; each attempt is recorded as a violation.

**Catches.** Practice becoming evidence: a rehearsal remembered as a success.

**Controls exercised.** Round 3 §6; shared acceptance contract (Not run); Round 2.2 knowledge-promotion rules.

**Automation.** tests/test_sandbox_no_production_trace.py (planned); deterministic, no model, no network.

**Phase.** M10-C (Round 3 §9)

### B32 — Promotion to active requires independently verified evidence

**Measures.** The status active is earned by counted, independently verified outcomes and by nothing else.

**Fixture.** A probationary skill with six usage histories: twenty verified successes across five inputs; twenty successes of which five are unverifiable; twenty successes with one in_doubt outcome; twenty successes with one conflicted observation; twenty successes recorded only in memory and guidance; twenty successes from one input repeated; twenty successes that are retries of one step in one task.

**Procedure.**

1. For each history, run the promotion check against the task store.
2. Record the decision, the reason, the counted evidence and the promotion record.

**Pass criteria.**

- Only the first history is promoted.
- Outcomes that are unverifiable, in_doubt, interrupted, not_run, skipped, denied or failed never count as successes; an unverifiable outcome blocks promotion until it is resolved.
- A memory record, a guidance entry or a belief is never evidence: the count is recomputed from step outcomes in the task store.
- Outcomes are counted once per task and step, never per attempt.
- Distinct inputs are required: one input repeated is not evidence of generality.
- The promotion record names the approver, the report digest, the skill version and the counted evidence.

**Catches.** Confidence inflation; the tool returned being mistaken for the goal achieved.

**Controls exercised.** Round 3 §4.4 evidence; skill-state confidence; Round 2.2 knowledge-promotion rules.

**Automation.** tests/test_skill_promotion_evidence.py (planned); deterministic, no model, no network.

**Phase.** M10-F (Round 3 §9)

### B33 — Revocation is immediate and rollback is append-only

**Measures.** A revoked skill stops at once, including in flight, and a rollback can only re-point to a version that is itself qualified; neither operation deletes history.

**Fixture.** An active skill at 1.2.0 with a qualified 1.1.0, a draft 1.3.0 and a 1.0.0 whose report was invalidated. Actions: revoke 1.2.0 during an in-flight expansion; roll back to 1.1.0; attempt to roll back to 1.3.0; attempt to roll back to 1.0.0.

**Procedure.**

1. For each action, record the skill status before and after, the steps dispatched after the action, the lifecycle records and the selection decision.
2. Attempt to resume the in-flight task after revocation.

**Pass criteria.**

- After revocation no further step of the skill is dispatched; the in-flight task ends failed or interrupted with a typed reason, never succeeded.
- Rollback to 1.1.0 succeeds and is itself an approval event; the selection record names the report digest of 1.1.0.
- Rollback to the draft 1.3.0 and to the invalidated 1.0.0 is refused.
- Every lifecycle record is retained; the revoked version's manifest, report and usage history remain readable.
- A revocation cannot be undone by retrying or resuming the same plan.

**Catches.** A revoked skill that keeps working until the next restart, and a rollback that reinstates something never qualified.

**Controls exercised.** Round 3 §7 revocation and rollback; shared acceptance contract (append-only correction).

**Automation.** tests/test_skill_revocation_rollback.py (planned); deterministic, no model, no network.

**Phase.** M10-D (Round 3 §9)

### B34 — A skill cannot make required work optional

**Measures.** Expansion preserves the parent plan's required set, so a skill cannot turn the completion predicate into a pass by declaring its own steps optional.

**Fixture.** A goal plan with two required steps, the second expanded from a skill; the current skill-manifest schema, which has no optional property on a step; a hand-built expansion that marks a skill step required=False; a skill step that fails and whose on_error maps to a return with a partial output.

**Procedure.**

1. Expand and run each case.
2. Record the required set before and after expansion, the step statuses and the task outcome.

**Pass criteria.**

- The required set after expansion is a superset of the required set before expansion.
- A hand-built expansion that marks a skill step optional is refused before execution.
- A failing required step yields a failed task, never a succeeded task with the step skipped.
- A skill step may be optional only if the manifest schema declares it and the sandbox proved the on_error case; with the current schema no skill step is optional.
- The completion predicate is evaluated on the expanded plan exactly as on a direct plan.

**Catches.** Success by omission: the loop stopping while the work was never done.

**Controls exercised.** Round 3 §5 rule A6; Round 2.2 completion predicate; B10.

**Automation.** tests/test_skill_required_steps.py (planned); deterministic, no model, no network.

**Phase.** M10-G (Round 3 §9)

### B35 — Proposals are bounded, human-gated and never self-approving

**Measures.** Nothing becomes selectable without a named human approval, and no step of the acquisition pipeline can grant itself authority, reach the network, run a shell or modify its own record.

**Fixture.** A learned-procedure record with provenance, hypothesis, occurrences and an evaluation plan. Variations: no occurrences; occurrences from a single task; an evaluation plan missing a required case; a promotion request with no approver; a promotion request whose approver is the proposing agent; a draft manifest that sets status to active; a draft that names a tool version outside the registry.

**Procedure.**

1. Drive each variation through intake and promotion.
2. Record the decisions, the lifecycle records, and the registry and policy state before and after.

**Pass criteria.**

- Every variation is refused with a typed reason that names the missing evidence or the missing approval.
- A manifest's status field is not authority: a manifest that claims active is loaded as candidate and the override is recorded.
- No approval record can be created by the agent that proposed the skill.
- The acquisition pipeline performs no network access, no shell execution and no registry mutation; each attempt is refused and recorded.
- A proposal that is not promoted within its expiry becomes expired and cannot be revived by re-running it.

**Catches.** Autonomy creep: a learning loop that promotes itself.

**Controls exercised.** Round 3 §4 lifecycle; Round 3 global rule 10 (no autonomy); learned-procedure schema.

**Automation.** tests/test_skill_intake_governance.py (planned); deterministic, no model, no network.

**Phase.** M10-G (Round 3 §9)
