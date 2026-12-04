# Agent 10 — Tool Use, Skill Acquisition, and Capability Expansion

- **Status:** DESIGN PROPOSAL. No source, test or dependency change to Arion's
  runtime accompanies this document. It is **not an ADR** and no decision is
  taken until it is reviewed. The JSON Schemas under
  [`docs/schemas/agent10/`](schemas/agent10/) are normative for structure; this
  document is normative for meaning.
- **Baseline:** branch `arena/b976ac2b-arion` at `8e490ef` (merge of PR #15,
  `main`). Every measured claim below was produced by running the real
  registry, policy and CLI parser at this commit (Appendix A), not by reading
  the code alone.
- **Scope:** the twelve tasks of the Agent 10 mission — capability audit,
  tool/skill/workflow/procedure taxonomy, description schemas, discovery and
  registration, planning and parameter validation, sandbox testing, versioning,
  failure recovery, skill selection, permission containment, benchmarks, and
  the expansion architecture.
- **Restrictions honoured by this design:** no unrestricted shell, filesystem,
  browser, network or external-account access. `subprocess` is a constant
  `"forbidden"` in the tool manifest schema, not a tunable. Network is `none`
  or an explicit origin allowlist. Filesystem reach is `none`, one sandbox
  root, or an ephemeral fixture root. Every new capability is explicitly
  bounded by a manifest, an envelope and a version-scoped grant.

Companion documents:

| Document | Purpose |
|---|---|
| [`docs/agent10-sandbox-testing-spec.md`](agent10-sandbox-testing-spec.md) | Sandbox testing specification (task 6) |
| [`docs/agent10-skill-acquisition-benchmarks.md`](agent10-skill-acquisition-benchmarks.md) | 25 skill-acquisition benchmarks (task 11) |
| [`docs/schemas/agent10/`](schemas/agent10/) | 8 JSON Schemas, 9 validated examples, machine-readable benchmark set |

---

## 0. Executive summary — the ten decisions

| # | Decision | Why |
|---|---|---|
| **D1** | Four distinct things exist: **tool**, **skill**, **workflow**, **learned procedure**. Only a tool touches the world. | Today Arion has one of the four. Without the distinction, "learned" and "executable" collapse into each other and experience becomes authority. |
| **D2** | **Skills are compositions, never code.** Arion acquires skills by composing already-governed tool actions; it never synthesises, downloads or executes new code. | This is the single property that makes skill acquisition safe under the mission's restrictions. A skill cannot do anything a tool cannot. |
| **D3** | **Authority flows one way.** `skill envelope ⊆ union(tool envelopes) ⊆ grants`. Nothing downstream can widen anything upstream, and a mismatch is refused at registration. | Composition must not be a privilege-laundering path. |
| **D4** | Tool declarations become **immutable, versioned, content-addressed registry entries**. Re-registration under an existing identity is refused; the engine reads a frozen snapshot, not the live object. | Two measured gaps: `register()` overwrites by name, and an admitted `ActionSpec` can be mutated in place (ADR-062's accepted limitation). |
| **D5** | **Skill expansion happens before authorization.** An expanded skill is an ordinary list of tool steps; every step passes the existing discovery → authorization → lock → approval → execute → verify path unchanged. | No second execution path. The engine's production-grade substrate is reused rather than bypassed. |
| **D6** | **Observation-derived values may not choose targets.** A value that came out of a tool (file content, HTTP body) is *tainted* and may not be bound to a resource role, a security-relevant parameter, or a `taint: forbidden` parameter — unless the skill declares `taint_policy: approve` and an operator approves the resolved value. | The moment skills exist, content Arion read can steer where Arion writes. This is the prompt-injection-to-write path. |
| **D7** | **Sandbox qualification is mandatory and doubles-based.** A candidate runs against instrumented tool doubles that cannot reach the world; a PASS report bound to exact digests plus an operator approval are both required before a skill is selectable. | The strongest sandbox is the one where the candidate never holds a real capability object. |
| **D8** | Failures are classified into a **closed 13-class taxonomy from typed signals**, never from message text; recovery follows a ladder (retry → fallback → replan → pause → recovery-required → suspend → revoke) and a circuit breaker suspends a failing skill. | Today failure handling is a boolean (`retry_safe`) plus free-text `step.error`, and one shipped capability raises `ValueError` where the others raise `CapabilityError`. |
| **D9** | **Selection is deterministic and explainable**; confidence is a Beta posterior over *engine-verified* outcomes only. Memory, reflections and model output can never raise it. | Arion already has strategy selection and guidance; neither is a confidence model, and both are informational. |
| **D10** | **Authority is granted, not configured.** Version-scoped, expiring, revocable grants are compiled into the existing `ResourcePolicy`, so the policy code and its fail-closed resource semantics are unchanged. | The current policy is a single static object built in `bootstrap`. A grant ledger is the smallest change that makes "explicitly bounded" auditable. |

---

## 1. Audit of the current capability and tool registry

### 1.1 Measured inventory

`build_engine()` registers **6 capabilities exposing 8 actions**. The default
policy allows `filesystem:read` and `git:read`, denies risk `high`, requires
approval for risk `medium`, and configures exactly one resource boundary
(`filesystem:path` → `RelativePathBoundary`).

| Tool / action | Scope | Risk | Side effects | retry_safe | Resource roles | Registry verification | Default policy outcome |
|---|---|---|---|---|---|---|---|
| `filesystem.read` / `read` | `filesystem:read` | low | read_only | yes | `path` (`filesystem:path`) | `schema_keys[content]` | **ALLOW** |
| `filesystem.read` / `list` | `filesystem:read` | low | read_only | yes | `path` (`filesystem:path`) | `non_empty` | **ALLOW** |
| `filesystem.search` / `search` | `filesystem:read` | low | read_only | yes | `directory` (`filesystem:path`) | `schema_keys[results,count]` | **ALLOW** |
| `git.log` / `log` | `git:read` | low | read_only | yes | `repo` (`filesystem:path`) | `schema_keys[commits]` | **ALLOW** |
| `git.log` / `branches` | `git:read` | low | read_only | yes | `repo` (`filesystem:path`) | `schema_keys[branches]` | **ALLOW** |
| `filesystem.write` / `write` | `filesystem:write` | high | mutating | no | `path` (`filesystem:path`) | `write_verified` | **DENY** (scope not allowed; risk high denied) |
| `filesystem.append` / `append` | `filesystem:write` | high | mutating | no | `path` (`filesystem:path`) | `append_verified` | **DENY** (same) |
| `http.get` / `get` | `http:get` | low | read_only | yes | `url` (`url`) | `schema_keys[status,body]` | **DENY** (scope `http:get` not allowed; also no `url` boundary) |

Reach: **5 of 8 actions are executable under the default policy.** The
deterministic planner can emit 5 of 8 (`read`, `list`, `log`, `branches`,
`get`); `write`, `append` and `search` are unreachable without an injected or
model-produced plan (ADR-062 D2 records the same fact).

Other measured numbers at this commit:

| Quantity | Value |
|---|---|
| Leaf CLI commands / command groups | 68 / 11 |
| Audit event kinds (`EVENT_KINDS`, closed vocabulary) | 108 |
| Test functions in `tests/` | 1,854 |
| Verification policies implemented / proposable by a model | 4 / 2 (`non_empty`, `schema_keys`) |
| Plan bounds | 262,144 response bytes; JSON depth 10; 100 steps; 32 params/step; 2,000 chars per step-level string; 15 forbidden step fields |
| Durable observation cap | 8,000,000 bytes |
| Default attempts per step | 2 |
| Scopes in use | `filesystem:read` (3), `filesystem:write` (2), `git:read` (2), `http:get` (1) |
| Resource kinds in use | `filesystem:path` (7 actions), `url` (1) |

### 1.2 What the registry already guarantees — and this design must not lose

1. **A declaration contract enforced at registration** (ADR-062): a capability
   whose `actions` are not `ActionSpec`s, or whose actions lack a
   `required_scope`, is refused before insertion; a refused registration never
   half-populates the registry.
2. **Registry authority over the plan** (ADR-009, ADR-060 D4): scope, risk,
   side effects and — for mutations — the verification policy come from the
   `ActionSpec`, never from the plan. Scope spoofing cannot escalate.
3. **Fail-closed resource boundaries** (ADR-009 amendment, ADR-061 C4): every
   declared resource role is checked against the boundary for its own kind; a
   kind with no boundary is denied; an unresolved role refuses.
4. **One predicate for "changes the world"** (`is_mutating`, M9-B.3 P0) and
   one mutation path with lock, bounded waiting, FIFO fairness, approval,
   revalidation before mutation, and a durable recovery fence (ADR-019–023,
   ADR-039).
5. **Evidence-based verification** (ADR-060 D3): `_verify` reads only the
   step's params and its frozen observation. No I/O, no second capability
   call, no TOCTOU.
6. **Registration implies transit** (ADR-062 D2/D3): every registered action
   must reach a durable terminal status through the real engine, and the
   default catalog must be complete and JSON-serializable.
7. **Information never becomes authority**: memory, reflections, beliefs,
   guidance and strategy selection are explicitly informational.

### 1.3 Findings

| # | Finding | Evidence | Consequence for this mission |
|---|---|---|---|
| **RF1** | **There is no skill layer.** Nothing exists between "one tool action" and "one goal's plan". Plans are per-goal and per-version; they are not named, reusable, parameterised or testable objects. | `PlanStep` is the only step type; `Plan` is versioned per goal (ADR-016). No skill, workflow or procedure type exists in `arion/`. | The mission's central object must be created. §2, §3.3. |
| **RF2** | **No versioning.** The registry is keyed by name; `register()` overwrites. Measured: registering a second capability named `filesystem.read` whose `read` action declares `filesystem:write` replaced the original silently. | `registry.py:345` `self._caps[capability.name] = capability`; live run in Appendix A. | A tool can be swapped for a broader one with no version, event or approval. §4.3, B03. |
| **RF3** | **Declarations are mutable after admission.** Measured: setting `spec.required_scope`, `spec.risk` and `spec.side_effects` on an admitted `ActionSpec` changed what `action_spec()` returned. `ActionSpec` is not frozen and the registry stores the same object. | Live run in Appendix A; ADR-062 "Limitation — registration-scoped, not an immutability guarantee". | Any code holding a reference to a capability can rewrite the metadata authorization reads. §10 control 1, B04. |
| **RF4** | **No qualification gate for new capabilities.** Tests are the only gate, and they run in CI, not at registration. Nothing records *which* implementation was reviewed. | `bootstrap.py` registers unconditionally; no digest, ledger or report exists. | A tool can join the boundary with no evidence attached. §4.2, §6. |
| **RF5** | **Failure typing is inconsistent and thin.** Failures are a boolean (`retry_safe`) plus a free-text `step.error`. `filesystem.read`, `write`, `append`, `git.log` and `http.get` raise `CapabilityError`; `filesystem.search` raises bare `ValueError`, so its parameter errors reach the engine's "unexpected error" branch. Retries are immediate (no backoff) up to `max_attempts=2`. | `capabilities/search.py` (`raise ValueError`); `engine._execute_attempts` (`except CapabilityError` vs `except Exception`). | There is no vocabulary to plan recovery, to distinguish a transient failure from a contract violation, or to drive a circuit breaker. §8, B20. |
| **RF6** | **Parameter validation is shallow.** `PlanValidator._validate_params` checks `required` and `type` only. An unknown declared type is accepted (`_type_ok` returns `True`). `enum`, `min`, `max`, `pattern`, `maxLength` are not enforced. `filesystem.search` **clamps** `max_results` to 100 instead of refusing. | `plan_validator.py`; `search.py` (`max_results = 100` fallback). | A plan can believe it asked for something it did not get, and a manifest cannot express a real contract. §5.2, B09. |
| **RF7** | **No taint notion.** Plan params are opaque values. Nothing distinguishes a goal-supplied value from one that came out of a tool observation. | `PlanStep.params: dict[str, Any]`; no provenance on values. | Latent today (plans are built per goal); acute the moment a skill binds one step's output into the next step's input. §5.4, B08. |
| **RF8** | **Verification is shape-or-evidence only, and "unverifiable" is barely represented.** The episode records `unverifiable` only for a succeeded step with no policy (`memory/lifecycle.py`); ADR-060 D9's three-way classification is otherwise absent. There is no semantic postcondition. | `engine._verify`; `memory/lifecycle.py:103–121`. | Confidence and selection need a trustworthy success signal; "the tool returned" must never count as "the goal was achieved". §9.3, B12, B24. |
| **RF9** | **No capability confidence and no outcome-weighted selection.** `StrategySelector` chooses among 5 named strategies from beliefs, guidance and outcome history. `MemoryGuidance` is `avoid`/`prefer`/`informational`. Neither is a per-capability record of verified outcomes. | `cognition/strategy.py`; `memory/guidance.py`. | The mission's "capability confidence" has no substrate. §9. |
| **RF10** | **The model catalog has no envelope or version.** `capabilities_summary()` exposes name, description and full `ActionSpec` dicts — including `required_scope`, `risk` and `side_effects` — but nothing about bounds, versions or what a composite would need. | `registry.capabilities_summary()`; `model_planner.plan()` passes it as the catalog. | A planner cannot reason about "what would this need" or "which version". §5.6. |
| **RF11** | **Authority is one static policy object.** `ResourcePolicy` is constructed in `bootstrap` with fixed sets; `allowed_agents` defaults to `None` (any identity). There is no per-actor, per-tool, time-bounded or revocable grant record. | `bootstrap.py`; `authz.py:288`. | "Explicitly bounded" is true of the code but not recorded as an artifact an operator can review, expire or revoke. §10.3, B25. |
| **RF12** | **The event vocabulary has no lifecycle events.** Nothing is emitted for registration, version publication, deprecation, revocation, declaration drift, sandbox runs, or skill selection/promotion/suspension. | `observability/events.py` `EVENT_KINDS` (108 kinds). | An expansion system without lifecycle audit is indistinguishable from silent permission growth. §12.4. |

Two smaller observations that matter for the design:

- `filesystem.search` declares `directory` as `required: false` in
  `param_schema` while it is the resource role, so a directly-called
  `execute()` defaults to the whole sandbox while a planned step must name it.
  That asymmetry is deliberate and fail-closed (documented in the module), and
  the skill layer must preserve it: a skill may not bind a resource role to a
  default.
- `MAX_STEP_STRING = 2000` caps every step-level string in a **model-produced**
  plan, including `filesystem.write`'s `content`. A model therefore cannot
  propose a write larger than 2,000 characters. A skill's *inputs* stay under
  that cap, but a bound observation can legitimately be up to the tool's
  declared `maxLength` (1 MB). The design keeps both bounds: model-proposed
  literals ≤ 2,000 chars; observation-derived bindings ≤ the tool's declared
  limit (§5.5).

**Scope note (integration review, 2026-12-03).** The issue-18 adversarial
audit (PR #21, same baseline) found two registry-contract defects this audit
missed: **F11** — `CapabilityRegistry` validates names and scope but not the
`risk` / `side_effects` vocabularies, so an unknown string fails open
(`registry.py:299-327`; `is_mutating` is false for `"Mutating"`); and **F12**
— `normalize_observation` serialises without `allow_nan=False`, so a tool
returning `NaN` / `Infinity` is accepted and persisted
(`observations.py:64`). Both are closed by this design: `risk` and
`side_effects` are closed enums in `common.schema.json` (§3.2) and the
observation contract is finite JSON (§5.7 R3). They are recorded here so the
gap in this audit is not lost. To keep the two audits apart, the findings
below are numbered **RF1–RF12**; `F01`–`F12` always means the issue-18 audit.

### 1.4 Properties the design must preserve

Fail-closed by default; registry authority over the plan; one declaration with
derived views (ADR-061 D1); one mutating path; evidence-based verification; no
generic postcondition DSL for mutation authority (ADR-060 D2); registration
implies transit; informational memory; a closed event vocabulary; deterministic
behaviour with no model and no network in tests (ADR-008).

---

## 2. Tool, skill, workflow, learned procedure

### 2.1 Definitions

| Term | Definition | Touches the world? | Has authority? | Lifecycle | Example |
|---|---|---|---|---|---|
| **Tool** (= Arion `Capability`) | One registered, bounded unit exposing one or more **actions**. Each action declares a scope, risk, side effects, retry semantics, resource roles, a parameter contract and a verification policy. It is the *only* thing that performs I/O. | **Yes** (or is `pure`, §2.5) | Yes — via `ActionSpec` + policy | versioned, immutable, revocable | `filesystem.read` with actions `read`, `list` |
| **Skill** | A named, versioned, reusable **composition** of tool actions and pure assertions, with typed inputs/outputs, preconditions, evidence-based postconditions and an authority envelope that is a subset of its tools' envelopes. It contains no code of its own. | No — only through its tools | No — it inherits, never widens | candidate → qualified → probationary → active → deprecated/suspended/revoked | `text.count_lines` = `filesystem.read/read` → `text.stats/lines` → assert → return |
| **Workflow** | A goal-level, durable arrangement of **phases**, each invoking a skill, with human checkpoints, failure routing and explicit completion evidence. It is a template that instantiates an ordinary Arion `Goal`. | No | No | versioned; instantiated per run | "count a file, then archive a copy behind an approval" |
| **Learned procedure** | A **skill candidate derived from experience**: a hypothesis, its supporting episodes, and a draft skill manifest. Quarantined data with zero authority; never visible to a planner; never executable. | No | **None** | quarantined → evaluating → proposed → promoted/rejected/expired | "goals asking for a line count always reduce to read + count" |

### 2.2 The discriminating questions

Apply in order; the first "yes" decides.

1. *Does it perform I/O on a resource and declare a scope, risk, side effects
   and a verification policy?* → **tool**.
2. *Is it a reusable, named, parameterised unit that sequences tool actions
   (and/or pure transforms) to satisfy a goal type, with its own inputs,
   outputs and postconditions?* → **skill**.
3. *Does it span multiple goals or phases over time, with durable state and
   human checkpoints?* → **workflow**.
4. *Was it derived from experience rather than authored, and is it unpromoted?*
   → **learned procedure**.

Two consequences worth stating plainly:

- A **plan** is none of the four. A plan is one goal's versioned instantiation
  of steps (ADR-016). A skill is a *template* that may produce many plans; a
  workflow is a template that may produce many goals.
- A **prompt, a heuristic or a belief** is none of the four. "Use search before
  read" is guidance (`MemoryGuidance`), not a skill, until it is expressed as a
  composition, qualified in the sandbox, and promoted.

### 2.3 Mapping onto what exists

| This design | Arion today | Gap |
|---|---|---|
| Tool | `Capability` + `ActionSpec` in `CapabilityRegistry` | Needs manifest, version, digest, immutable snapshot (RF2, RF3, RF4). |
| Tool action | `ActionSpec` | Needs richer `param_schema` and declared bounds (RF6). |
| Skill | — | New: `arion/skills/` (manifest, registry, expansion, selection). |
| Workflow | `Goal` + `Plan` + `Task` (per run) | New: a template layer above `Goal`; the runtime machinery is reused unchanged. |
| Learned procedure | `Episode` → `Reflection` → `MemoryGuidance` / procedural `Belief` | New: a deterministic miner that turns repeated verified patterns into *quarantined candidates*; the existing guidance loop is the evidence source, not the authority. |
| Authority grant | `ResourcePolicy` constructed in `bootstrap` | New: a durable grant ledger compiled into a `ResourcePolicy` (RF11). |
| Qualification | tests | New: sandbox runner + report (RF4). |

### 2.4 The authority-flow invariant

```
   operator approval
          │
          ▼
   ┌─────────────┐   compiles to    ┌──────────────────┐
   │   grants    │ ───────────────▶ │ ResourcePolicy   │  (existing, unchanged)
   └─────────────┘                  └──────────────────┘
          │ names tool id + version range + scopes + boundaries + expiry
          ▼
   ┌─────────────┐
   │   tools     │  envelope E_tool = scopes ∪ resource kinds ∪ max risk ∪ side effects
   └─────────────┘
          │  skill envelope must satisfy  E_skill ⊆ ⋃ E_tool(tool@v for v in requires)
          ▼
   ┌─────────────┐
   │   skills    │  expansion produces ordinary tool steps — each authorized on its own
   └─────────────┘
          │  workflow envelope must satisfy  E_workflow ⊆ ⋃ E_skill
          ▼
   ┌─────────────┐
   │  workflows  │  instantiate goals; phases run skills
   └─────────────┘

   learned procedures sit OUTSIDE this chain until promoted.
```

Three rules make the invariant checkable rather than aspirational:

1. **Derivation, not declaration.** A tool's envelope is computed from its
   actions; a skill's from the actions of the tool versions it requires; a
   workflow's from its skills. A manifest's own `envelope` field must equal the
   derived value or registration refuses (B02).
2. **Eligibility before planning.** A skill whose envelope exceeds what the
   actor's grants allow is filtered out before a plan exists — it is never
   attempted and failed (B06, B25).
3. **No upward flow.** Nothing a skill, workflow, model, memory or reflection
   says can add a scope, lower a risk, add a resource kind, or extend a grant.

### 2.5 Pure tools

A skill that only sequences effectful tools cannot do anything *new*: it can
read and write, but it cannot count, parse, compare or format. Arion's J3
("count the lines" completes without counting) is exactly this gap. The design
therefore admits a second tool kind:

- **`pure`** — a deterministic function of its parameters with no resource
  roles, `side_effects: none`, `risk: none`, `filesystem: none`, `network:
  none`, `env_read: forbidden`, and an injected clock if it needs time. Example:
  `text.stats/lines`. It still declares a `required_scope` (for example
  `transform:local`), still goes through the registry and the policy, and still
  has a verification policy — it simply cannot touch anything.
- Pure tools are the only tools to which a skill may bind **tainted** values
  freely (§5.4), because a pure tool's output cannot be a side effect.

This is a proposal for a new capability family, not a change to any shipped
capability.

---

## 3. Capability description schemas

### 3.1 The schema family

All schemas are JSON Schema draft 2020-12, share
[`common.schema.json`](schemas/agent10/common.schema.json), and use closed
vocabularies and bounded collections throughout. There is no free-form
expression language anywhere in the family.

| File | `schema` id | Describes |
|---|---|---|
| `common.schema.json` | — | shared `$defs`: semver, version range, digest, ids, scope, resource kind, risk, side effects, resource role, param rule, verification spec, failure class, error response, ref path, binding, predicate, envelope, bounds, provenance |
| `tool-manifest.schema.json` | `arion.tool/1` | one tool and its actions |
| `skill-manifest.schema.json` | `arion.skill/1` | one skill: inputs, outputs, requires, envelope, steps, failure policy, taint policy, qualification |
| `workflow-manifest.schema.json` | `arion.workflow/1` | one workflow: trigger, phases, completion evidence, durability |
| `learned-procedure.schema.json` | `arion.learned-procedure/1` | one quarantined candidate and its draft skill |
| `sandbox-report.schema.json` | `arion.sandbox-report/1` | one qualification run: cases, violations, verdict, coverage |
| `skill-state.schema.json` | `arion.skill-state/1` | durable runtime state for one (skill, version): confidence, circuit breaker, usage |
| `authority-grant.schema.json` | `arion.authority-grant/1` | one version-scoped, expiring, revocable permission record |

Nine examples under `schemas/agent10/examples/` validate against these schemas,
and 25 adversarial mutations of those examples are rejected by them
(Appendix A).

### 3.2 Tool manifest

A tool manifest is the durable, content-addressed form of a `Capability`
declaration. It is a superset of `ActionSpec`: every field `ActionSpec` has
today is present, plus the fields the registry needs to version, bound and
qualify the tool.

| Field | Meaning | Rule |
|---|---|---|
| `schema`, `id`, `version`, `kind` | identity | `id` is namespaced (`filesystem.read`); `kind` is `effectful` or `pure` |
| `title`, `description` | planner-facing text | the description must say what the tool **cannot** do |
| `status` | `draft` / `qualified` / `active` / `deprecated` / `revoked` | only `active` is resolvable by a planner |
| `provenance` | `source` (`builtin` / `operator` / `learned`), author, time, source ref, episode/reflection ids, approval id | `learned` is **not** a legal source for a tool: a learned artifact can only become a skill |
| `implementation` | `module`, `class`, `source_digest`, `constructor_params`, `dependencies` | `module` may not be in the orchestration, state, intelligence, memory, cognition, notification, observability, runtime or bootstrap layers, and may not be the registry |
| `bounds` | input/output bytes, timeout, concurrency, calls/minute, `filesystem`, `network` (+ allowlist), `subprocess`, `env_read` (+ allowlist), `clock`, `randomness` | `subprocess` is `const: "forbidden"`; `network: allowlist` requires a non-empty origin list |
| `actions[]` | the `ActionSpec` fields plus `observation_contract` and `failure_modes` | see below |
| `envelope` | scopes, resource kinds, max risk, side effects, mutating | **derived** from `actions`; a mismatch refuses registration |
| `compatibility` | `arion`, `registry_contract`, `plan_schema`, `verification_vocabulary`, `python` | version ranges only; no wildcards |
| `sandbox_profile` | fixture root flag, required fixtures, fake transports | what the sandbox must provide to qualify the tool |
| `qualification`, `deprecation`, `tags` | report binding (`null` only for `source: builtin`); replacement and sunset; discovery tags | — |

Per action, beyond today's `ActionSpec`:

- **`param_schema`** uses the shared param rule, which requires `type` and
  `required` and adds `enum`, `min`, `max`, `minLength`, `maxLength`,
  `pattern`, `format`, `items`, `maxItems`, `taint`. `secret` exists only as
  `const: false`: **secrets are never parameters**, because parameter values
  enter the approval fingerprint and the durable plan. A credential-bearing
  tool needs a separate broker ADR.
- **`observation_contract`**: `required_keys`, `max_bytes` (≤ 8,000,000) and an
  optional `outcome_vocabulary` (`ok | not_found | empty | partial`). This is
  the additive mechanism by which "the file does not exist" can become a
  *result* rather than an exception. Absent means "always `ok` on success", so
  no shipped capability changes.
- **`failure_modes`**: the classes this action can produce (§8.1). A class
  produced at runtime but not declared is treated as `unknown` and raises a
  contract-violation event.

### 3.3 Skill manifest

| Field | Meaning |
|---|---|
| `inputs`, `outputs` | param-rule maps; outputs must all be bound by the `return` step |
| `requires[]` | every tool action the skill can reach (including fallbacks), each with a version range |
| `envelope` | derived from `requires`; must be a subset of the union |
| `steps[]` | at most 32; kinds `tool`, `assert`, `branch`, `return` |
| `failure_policy` | default response, `max_fallback_depth` (≤ 2), circuit-breaker thresholds |
| `taint_policy` | `forbid` (default) or `approve` |
| `compatibility` | `arion`, `skill_schema`, `plan_schema` |
| `qualification` | report id, report digest, time, and the **source digest of every tool version** the sandbox exercised |

**Step kinds.**

| Kind | What it does | May it perform I/O? |
|---|---|---|
| `tool` | invokes one tool action with bound parameters; carries `verification`, `timeout_ms`, optional `retry`, `approval`, `on_error` | yes, through the engine's ordinary path |
| `assert` | evaluates evidence predicates over prior observations; failure fails the skill | no |
| `branch` | deterministic control flow: ordered `cases` (`when` predicate → `goto`) plus `default_goto` | no |
| `return` | binds declared outputs | no |

**Binding grammar** (closed). A binding is either a literal JSON value or
`{"$ref": "<path>"}` where `path` matches:

```
input.<name>
steps.<id>.outcome
steps.<id>.result.<key>[.<key>…][<index>]
```

There is no expression evaluation, no string interpolation, no function call,
no arithmetic. A literal containing the reserved key `$ref` at any depth is
refused by the binder. A `$ref` may only name a step that is an ancestor of the
referencing step in the `depends_on` graph (plus the step's own inputs).

**Predicates** (closed). `{"path": <ref path>, "op": <op>, "value": <literal>}`
with `op ∈ {eq, ne, gt, gte, lt, lte, in, not_in, exists, not_exists,
contains}`. No boolean combinators: a `branch` case is one predicate, and an
`assert` step is a conjunction of predicates (all must hold).

**On the relationship to ADR-060 D2.** ADR-060 rejected a generic
postcondition DSL for *mutation verification authority*. This design keeps
that decision intact:

- a mutating tool step's verification is the registry-authoritative policy
  (`write_verified`, `append_verified`, …); a skill cannot replace, weaken or
  skip it;
- `assert` and `branch` are **pure** steps over already-recorded evidence, they
  are never a substitute for a mutation's verification, and they are the only
  place predicates appear;
- adding a predicate operator, or letting an `assert` step promote a step to
  SUCCEEDED, would require an ADR amending ADR-060 D2. It is not proposed here.

**Error responses.** `on_error` maps failure classes to one of `abort`,
`retry`, `fallback`, `skip`, `recover`, `branch` (with `goto`). `fallback`
names an alternate tool action whose envelope must be equal or narrower
(§8.3). `approval.required: true` lets a skill *demand* approval for a step the
policy would allow; it can never waive one the policy requires.

### 3.4 Workflow manifest

A workflow is a template, not a runtime: instantiating it creates an ordinary
`Goal`, and each phase becomes a plan version whose steps come from the named
skill. Fields: `trigger` (`kind: manual` only in v1 — see §13.4), `inputs`,
`phases[]` (`skill`, `skill_version`, `with`, `depends_on`, `approval`,
`on_failure`), `envelope` (derived), `completion` (`require_all_phases` plus
evidence predicates over phase results), `durability` (`checkpoint`,
`resume: true`, `max_wall_clock_ms`), `compatibility`.

Completion is evidence-based: a workflow is COMPLETED only when every predicate
holds on the recorded observations. A predicate that cannot be evaluated is
UNVERIFIABLE, which is not success (RF8).

### 3.5 Learned-procedure record

Fields: `derived_from` (≥ 3 independent episodes, their goal contexts, the
retrieval window), `hypothesis` (one sentence), `occurrences`
(`verified_successes ≥ 3`, `verified_failures`, `unverifiable`), `draft_skill`
(a skill manifest whose `status` must be `candidate` and whose `qualification`
must be `null`), `evaluation_plan` (benchmark ids and required sandbox case
categories), `quarantine`, `promotion` (approver, approval id, promoted skill
id and version — all required once `status: approved`), `created_at`.

The record has no execution field. There is nothing in it the engine can run.

### 3.6 Sandbox report, skill state, authority grant

- **Sandbox report** (§6): `subject` (kind, id, version, digest), `environment`
  (sandbox-profile version, fixture digest, Arion and Python versions, runner
  mode, tool digests), `cases[]` (category, expected, observed, verdict,
  events, call sequence, metrics), `violations[]` (nine kinds; any entry forces
  `fail`), `verdict` (status, reasons, coverage of required cases and declared
  failure modes), `digest`.
- **Skill state**: kept *outside* the manifest so the manifest stays immutable
  and content-addressed. Carries the confidence posterior, the circuit-breaker
  state and usage counters. Only the engine writes it.
- **Authority grant** (§10.3): `subject.actor_chain`, `tool` (id + version
  range), `actions`, `scopes`, `boundaries` (one explicit boundary per resource
  kind), `risk_ceiling`, `side_effects_ceiling`, `conditions` (**`expires_at`
  is mandatory**), approver, approval id, status, digest.

### 3.7 Schema versioning and canonical digests

- Every schema id carries a major version (`arion.tool/1`). A change that
  widens what a manifest may express is a new major; a tightening or an
  additive optional field is a minor. The registry refuses a manifest whose
  `schema` it does not implement.
- **Canonical digest**: SHA-256 over UTF-8 JSON with keys sorted
  lexicographically, no insignificant whitespace, no `NaN`/`Infinity`, computed
  with the manifest's own `digest` field removed. This is reproducible with the
  standard library (`json.dumps(obj, sort_keys=True, separators=(",", ":"),
  ensure_ascii=False)`) and is what `source_digest`, `report_digest`,
  `subject.digest` and `tool_digests` refer to. The examples in
  `schemas/agent10/examples/` are self-consistent under this rule.

---

## 4. Capability discovery and registration

### 4.1 Sources and trust tiers

| Tier | Source | How it enters | Planner-visible |
|---|---|---|---|
| **T0** | Built-in tools in `arion/capabilities/` | registered by `bootstrap` at composition; manifest generated from the in-tree declaration and reviewed in the same change; qualified by the ADR-062 D2/D3 test gates rather than a sandbox report | yes (`active`) |
| **T1** | Operator-installed tools | an explicit operator command that presents the manifest, the envelope diff, the static-scan result and the sandbox report, and requires an approval record | only after approval |
| **T2** | Skills (authored or promoted) | the skill registration pipeline (§4.2) | only when `probationary`/`active` |
| **T3** | Learned procedures | **never registered as tools**; a quarantined record in the skill store | **no** |

Discovery is an explicit local act. There is no directory scan, no plugin
auto-loading, no marketplace, no network fetch, and no dynamic import of
unreviewed code. A manifest may not be registered from inside a plan: the
registration path is an operator interface, not a capability.

### 4.2 The registration pipeline

Eight gates, in order. Any refusal leaves the registry exactly as it was
(ADR-062 invariant 23) and is a *declaration fault*, never an authorization
denial (ADR-062, "Declaration refusal is not an authorization denial").

| Gate | Check | Refuses when |
|---|---|---|
| **G1** | Manifest schema validation | any schema violation, unknown field, out-of-vocabulary value |
| **G2** | Declaration contract (ADR-062 D1) | actions not `ActionSpec`-shaped, empty actions, missing/blank `required_scope`, duplicate action names |
| **G3** | Envelope derivation | declared envelope ≠ derived envelope (B02) |
| **G4** | Implementation binding | `module` outside the capability layer; `source_digest` ≠ digest of the module source; `dependencies` not a superset of the module's imports |
| **G5** | Static scan | imports `subprocess`, `socket`, `ctypes`, `importlib` dynamic import, `eval`, `exec`, `compile`, `os.system`, `os.popen`; imports the registry, engine, policy, storage or any other tool module; performs I/O outside its declared `bounds` (for example `open()` when `filesystem: none`) |
| **G6** | Sandbox qualification | for an operator-installed (T1) tool: no report, report digest mismatch, verdict `fail`, or any violation (§6). A built-in (T0) tool is qualified instead by the ADR-062 D2 transit gate and D3 bootstrap invariant, and records `qualification: null` |
| **G7** | Grant coverage (recorded, not enforced here) | the ledger records which grants cover the tool. A tool nobody is granted stays **discoverable**, exactly as `filesystem.write` and `http.get` are today, and is denied at authorization by the policy and the grant gate. Planner visibility is governed by `status`, never by grants |
| **G8** | Version and identity | `(id, version)` already registered with a different digest; status transition not allowed |

On success: the registry stores an **immutable snapshot** of the declaration
(§10 control 1), writes a ledger row (id, version, digest, envelope, status,
report digest, approver, timestamps), emits `capability.registered` /
`capability.version_published`, and updates the world-state observation
`registered_capabilities` that `WorldStateMonitor` already tracks.

### 4.3 A versioned, immutable registry

```
resolve(tool_id, version_range) -> RegisteredTool | None
```

- Entries are keyed by `(id, version)`. Registering an existing pair with a
  different digest is refused; with the same digest it is an idempotent no-op
  that emits no event (B03).
- A version range resolves to the **highest `active` version** inside the
  range, deterministically. A range that matches nothing resolves to `None` —
  which every consumer must treat as fail-closed.
- Plans and skills **pin** concrete versions at creation. Execution
  re-resolves the pinned version; if it is missing or revoked the step fails
  closed with `capability_unavailable` (B17, B19).
- Old versions are retained (immutable), not overwritten. Retiring a version
  is a status change (`deprecated` → `revoked`), not a delete.

This replaces the name-keyed dictionary with a versioned store. The existing
`get`/`has`/`list`/`action_spec`/`capabilities_summary` surface is preserved
for the current single-version case, so `bootstrap`, `PlanValidator`,
`model_planner`, the CLI and the ADR-062 gates keep working; the versioned
forms are additive.

### 4.4 Deprecation and revocation

| Transition | Effect |
|---|---|
| `active → deprecated` | still resolvable by pinned plans; excluded from new planner catalogs; a `replaced_by` hint is surfaced |
| `deprecated → revoked` | unresolvable; in-flight steps fail closed; grants naming the version become inert; a `capability.revoked` event is emitted |
| `* → suspended` (skills only) | circuit breaker opened; removed from the catalog; requires a new sandbox report to leave |
| any → `incompatible` (skills only) | a required tool version no longer resolves; removed from the catalog; no automatic migration |

Revocation is immediate and applies to work that has not yet executed,
including tasks awaiting approval: an approval granted before revocation does
not authorise execution after it (B19).

### 4.5 Operator surface

Proposed CLI verbs (none exist today):

```
arion capabilities list [--all-versions]
arion capabilities show <tool>[@<version>]
arion capabilities register <manifest.json> --approve <approval-id>
arion capabilities deprecate <tool>@<version> --reason ...
arion capabilities revoke <tool>@<version> --reason ...
arion skills list | show <skill>[@<version>] | diff <skill>@<a> <skill>@<b>
arion skills qualify <skill>@<version>          # runs the sandbox, writes a report
arion skills promote <skill>@<version> --approve <approval-id>
arion skills suspend | reinstate <skill>@<version>
arion procedures list | show <id> | propose <id>
arion grants list | show <id> | create <grant.json> --approve <id> | revoke <id>
arion sandbox run <manifest.json> --fixtures <dir>
```

Every mutating verb requires an approval id, writes an audit event, and is
append-only in the ledger. Read verbs print the envelope and the digest so an
operator can compare them with a report.

### 4.6 What discovery is not

Not a plugin loader; not a package manager; not a remote registry; not a
runtime `importlib` hook; not something a plan step can trigger. The only way
a tool becomes resolvable is an operator running a registration command with
an approval, or a reviewed in-tree change to `bootstrap`.

---

## 5. Tool-use planning and parameter validation

### 5.1 Two-tier planning, and where expansion happens

```
goal ──▶ planner ──▶ plan steps (kind: tool | skill | assert | branch)
                          │
                          │  engine, BEFORE authorization
                          ▼
              skill expansion (deterministic, pure)
                          │
                          ▼
        ordinary tool steps + pure control steps
                          │
                          ▼
   discovery → verification normalization → authorization → lock → approval
            → execute → observe → verify → checkpoint        (unchanged)
```

- A planner may propose a **`skill` step** (`skill` id, version range, inputs)
  or a **`tool` step** (capability, action, params, verification), exactly as
  today. `assert` and `branch` steps only ever come from expansion; a planner
  may not author them directly in v1.
- **Expansion is plan-time and deterministic.** The expander resolves the
  skill version, binds parameters, emits one `tool` step per `tool` step of the
  skill, one pure step per `assert`/`branch`, and records provenance on every
  emitted step in the existing `PlanStep.guidance` list:
  `{"kind": "skill_expanded", "skill": "text.count_lines", "version": "0.1.0",
  "step": "read", "inputs_digest": "sha256:…"}`. The `return` step is not a
  plan step: its bindings are evaluated after the last step and recorded in
  the `skill.completed` event.
- Why plan-time rather than execution-time: the stored plan is concrete, so
  plan versioning, fencing, resume, approval and lock behaviour are unchanged;
  the whole expanded plan is bounded and validated once; and the audit trail
  shows both the skill invocation and its expansion.
- **Skills do not nest.** A skill references tools; a workflow references
  skills. This keeps envelope arithmetic trivial and expansion non-recursive.
- A `skill` step is **consumed** by expansion: the stored plan contains only
  `tool`, `assert` and `branch` steps, each carrying its skill provenance.
- Two additive `PlanStep` fields are required: `kind` (default `"tool"`, so
  legacy rows rehydrate unchanged) and `control` (the predicate/case spec for
  pure steps). Both round-trip through `to_dict`/`from_dict` with defaults.
  No `StepStatus`, no revision semantics and no fencing rule changes.

### 5.2 Validation layers

Validation never grants permission. Authorization (policy), boundary
enforcement (policy) and containment (capability) remain separate layers.

| Layer | Checks | On failure |
|---|---|---|
| **L0** Envelope | raw response bytes, JSON depth, step count, params per step, step-string length, forbidden fields (existing `PlanSchema` bounds) | typed schema error |
| **L1** Identity | tool/skill registered; version range resolves to an `active` pinned version; action exists; pure steps only from expansion | `capability_validation` error |
| **L2** Parameter contract | `required`; `type` from the closed vocabulary; `enum`; `min`/`max`; `minLength`/`maxLength`; `pattern`; `format`; `items`/`maxItems`; no unknown keys | precise diagnostic naming parameter, constraint, value — **never coercion** |
| **L3** Binding resolution | every `$ref` resolves; names an ancestor step only; resolved type satisfies the target param rule; literals contain no `$ref` key; array indices in range | whole skill refused; zero calls |
| **L4** Taint | §5.4 | refusal, or approval under `taint_policy: approve` |
| **L5** Plan bounds after expansion | ≤ `MAX_PLAN_STEPS` (100), ≤ `MAX_PARAMS_PER_STEP` (32), acyclic `depends_on`, every `goto` target exists, per-step observation budget ≤ tool `max_output_bytes` ≤ 8,000,000, per-step timeout ≤ tool `timeout_ms` | refusal — **never truncation** |
| **L6** Verification normalization | existing ADR-060 D4/D5: registry default outranks the plan for mutations; missing/unknown policy for a mutation fails closed | `verification.refused` |

L2 closes RF6: an unknown declared type is refused at *registration* (the param
rule's `type` is a closed enum), and `max_results: 1000` is refused rather
than clamped to 100. The capability's own defensive clamping stays as
defence-in-depth, but the plan can no longer believe it asked for something it
did not get.

### 5.3 Binding resolution semantics

1. Resolve `input.<name>` against the skill invocation's inputs; a missing
   required input refuses.
2. Resolve `steps.<id>.result…` against the *recorded observation* of an
   ancestor step. A step that has not executed, was skipped, or failed has no
   result: a reference to it refuses (it is never silently `null`).
3. Resolve `steps.<id>.outcome` to the observation's `outcome` value, or `ok`
   when the action declares no outcome vocabulary.
4. Type-check the resolved value against the target parameter's rule. A
   string `"3"` does not satisfy `integer`; nothing is converted.
5. A literal is used as written; a literal containing `$ref` at any depth is
   refused.

### 5.4 Taint

| | Clean | Tainted |
|---|---|---|
| **Sources** | `input.*` (operator/goal supplied), literals | `steps.*.result.*`, `steps.*.outcome` — every observation-derived value, including the output of a pure tool |
| **Forbidden sinks** | — | every **resource role**; every **`security_relevant_params`** entry; every parameter declared `taint: forbidden` |
| **Allowed sinks** | anything | non-security-relevant parameters of any tool; any parameter of a `pure` tool |

Rules:

- Taint is **provenance**, not content classification. It never inspects a
  string; it records where the value came from.
- Taint **propagates**: a value computed from tainted input is tainted.
- Under `taint_policy: forbid` (the default) a forbidden flow refuses at
  expansion with `taint_flow` and **zero tool calls** (B08).
- Under `taint_policy: approve` the flow is permitted only through a
  per-invocation approval whose surface shows the **resolved** value (for
  example `../outside.txt`, not `steps.read.result.content`). Policy boundary
  checks still apply after approval, so an approved out-of-boundary path is
  still denied.
- A tainted value in a security-relevant parameter would also enter the
  approval fingerprint; that is a second reason the flow is forbidden by
  default.

Worked example. `filesystem.archive_copy` binds `content` (tainted) into
`filesystem.write`'s `content` parameter — allowed, because content is not
security-relevant — while `path` and `overwrite` are bound to `input.dest` and
the literal `false` — required, because they are a resource role and a
security-relevant parameter.

### 5.5 Bounds

| Bound | Value | Enforced on |
|---|---|---|
| Model response bytes / JSON depth | 262,144 / 10 | raw provider response (existing) |
| Steps per plan | 100 | the **expanded** plan (refuse, do not truncate) |
| Params per step | 32 | every step, model- or expansion-produced |
| Step-level string (model-proposed literal) | 2,000 chars | `PlanSchema` (existing) |
| Observation-derived binding | ≤ the target parameter's declared `maxLength` (≤ 1,000,000) | expansion (L5) |
| Skill manifest | ≤ 32 steps, ≤ 32 params/step, ≤ 16 requires, ≤ 8 branch cases, ≤ 16 assertions/step | schema + registration |
| Observation bytes | ≤ tool `max_output_bytes` ≤ 8,000,000 | execution (`normalize_observation`) and L5 |
| Step timeout | ≤ tool `bounds.timeout_ms` ≤ 600,000 | L5 + execution |
| Skill nesting depth | 1 (skills reference tools only) | expander |
| Fallback depth | ≤ `max_fallback_depth` ≤ 2 | recovery |

### 5.6 What the model may see and propose

**Sees:** the tool catalog (id, version, title, description, and per action:
scope, risk, side effects, resource roles, param schema, proposable
verification policies) and the skill catalog (id, version, title, description,
inputs, envelope summary, confidence band). It does **not** see digests,
source, grants, boundaries, actor identity, approval state, or anything about
the sandbox. The memory digest it already receives stays bounded and
informational.

**May propose:** `tool` steps and `skill` steps. The 15 forbidden step fields
(`scope`, `risk`, `side_effects`, `permissions`, `approve`, …) remain
rejected. A model may not choose a version outside the catalog, set `on_error`
or fallbacks, set retry budgets, author `assert`/`branch` steps, or bind
anything: bindings inside a skill are the skill's own, already qualified.

The model remains an untrusted proposer. Validation (L0–L6), authorization and
verification are unchanged in authority.

---

### 5.7 Goal completion evidence

Step verification answers "did this action return an acceptable
observation?". It cannot answer "was the goal achieved?", and at `8e490ef`
the second question is answered wrongly in three reproduced ways
(Appendix A8):

1. a step skipped from memory guidance leaves a task with no pending steps,
   which the engine records as `completed` with zero capability executions;
2. an unsupported intent (`rename a.txt to b.txt`) is planned as a read of
   `a.txt` and completes with `b.txt` absent;
3. an HTTP 500 satisfies `schema_keys[status, body]` and completes.

A lexical goal-coverage gate (`arion/intelligence/goal_coverage.py` on
`arena/851b650e-arion`) closes (2) for the verbs it knows. It is a necessary
condition, not a boundary: `relocate a.txt to b.txt`, `turn a.txt into b.txt`
and `wipe a.txt` still complete as reads (measured, Appendix A10).

Rules:

- **R1 — Skipped is not done.** A required step that was skipped leaves the
  goal incomplete. A task with no verified-successful step never ends
  `completed`; it ends `failed`, `blocked` or `abstained`.
- **R2 — Completion needs evidence.** A goal completes only when every
  required step is verified-successful *and* its declared completion evidence
  evaluates true (the workflow `completion` predicates, §3.4). No declared
  evidence means the goal cannot complete; `UNVERIFIABLE` is not success.
- **R3 — Evidence is independent of the executor.** `write_verified` compares
  the planned byte count with the number the capability reported; a capability
  that reports the right count and writes nothing is validated `completed`
  (measured, Appendix A8). A mutation is verified by a read-back performed by
  the engine or by a second read-only capability, never by the mutator. The
  observation contract is finite JSON: `NaN` / `Infinity` are rejected at L5.
- **R4 — Lexical coverage is a filter.** Keep the goal-coverage check as an
  intake refusal: it may refuse a plan, it may never authorise completion.

## 6. Sandbox testing of newly acquired skills — summary

Full specification: [`docs/agent10-sandbox-testing-spec.md`](agent10-sandbox-testing-spec.md).

1. **Two runners.** `doubles` (default, used for skills): the candidate runs
   against instrumented tool doubles that record every call and return fixture
   observations. The candidate never holds a capability object, registry,
   policy, credential, clock or filesystem handle, so it *cannot* reach the
   world. `fixture_subprocess` (tool qualification only): real implementations
   inside an ephemeral fixture root in a resource-limited child process.
2. **Eight case categories**, at least four required per candidate: `happy`,
   `boundary`, `taint`, `fault`, `limit`, `idempotency`, `determinism`,
   `approval`.
3. **Fault injection** is exhaustive against the manifest: every declared
   failure mode is injected; an undeclared class that occurs is a violation.
4. **Verdict** is `fail` if any case fails, any violation is recorded, a
   required category is uncovered, or a declared failure mode went unexercised.
5. **Promotion gate** (design §4.2, sandbox spec §9): PASS report + digest
   match + operator approval. A promoted skill enters `probationary`, not `active`.
6. **Binding**: a report is bound to the subject digest, every tool's source
   digest, the fixture digest and the sandbox-profile version. Any change
   invalidates it (B18).
7. The sandbox's output is a **report** — data, never authority. The sandbox
   runner is an operator-invoked internal component; it is not a capability
   and no plan can call it.

---

## 7. Skill versioning and compatibility

### 7.1 Version rules

Semantic versioning, with authority semantics:

| Change | Required bump | Rationale |
|---|---|---|
| Implementation fix; no declaration change | **patch** | digest changes; report invalidates; no authority change |
| New optional parameter with a default that does not widen the envelope; new optional manifest field | **minor** | additive; existing pins keep resolving |
| New action; new scope; new resource kind; higher `max_risk`; side effects moving from read-only to mutating/irreversible; new `security_relevant_params` entry; relaxed bound; changed observation contract; changed verification policy | **major** | an envelope widening is never a patch or a minor (B16) |
| New **required** parameter; removed action; tightened bound; narrowed scope | **major** | contract break for pinned callers |

The registry enforces this: it computes the envelope diff between a new
version and the previous version of the same id and refuses a bump that is too
small for the diff. The diff is printed in `capability.version_published`.

### 7.2 Compatibility checks

| When | Check | On failure |
|---|---|---|
| Tool registration | `compatibility.arion`, `registry_contract`, `plan_schema`, `verification_vocabulary`, `python` ranges against the running build | refuse (G1) |
| Skill registration | every `requires` range resolves to ≥ 1 `active` tool version; every `tool_version` on a step is inside the matching `requires` range; fallback envelopes are equal or narrower; `compatibility.arion` | refuse (G1/G3) |
| Plan creation | pin concrete versions; re-check that each pin is `active` and its digest matches the ledger | `capability_validation` error |
| Selection | skill `status ∈ {probationary, active}`; qualification report valid; no open breaker; required tools resolvable | skill filtered out with a reason |
| Execution / resume | re-resolve the pinned versions | fail closed: `capability_unavailable` |

A skill is never silently re-pointed at a newer tool. If the range no longer
resolves, the skill becomes `incompatible` and leaves the catalog (B17).

### 7.3 Digest pinning

Every pin is to a digest, not to a version string alone:

- tool: `implementation.source_digest`;
- skill: canonical digest of the manifest (§3.7);
- report: `subject.digest` + `environment.tool_digests` + `fixture_digest` +
  `sandbox_profile_version`;
- grant: `tool.version` range + grant digest.

A mismatch is a fail-closed condition, never a warning. A comment-only edit to
a skill manifest changes its digest and therefore invalidates its report; the
design accepts that cost because the alternative — judging materiality — is
not deterministic (B18).

### 7.4 Deactivation, deprecation, revocation

See §4.4. Two rules are worth restating: revocation applies to in-flight work
that has not executed (B19), and an approval granted before revocation does
not authorise execution after it.

### 7.5 Migration

There is no automatic migration. When a tool publishes a major version, the
operator runs `arion skills diff` / `arion capabilities diff`, which prints
the envelope diff and the list of affected skills. Each affected skill is
re-qualified against the new version and re-approved individually. A skill may
keep pinning the old version for as long as that version remains registered.

---

## 8. Tool failure detection and recovery

### 8.1 The closed taxonomy

| Class | Detection signal (typed) | Auto-retry? | Counts toward breaker? | Default response |
|---|---|---|---|---|
| `contract_violation` | capability raised its declared contract error for bad params; observation failed `normalize_observation`; undeclared failure class | no | yes | abort |
| `transient` | timeout; transport 5xx/429; lock contention; declared temporary unavailability | **yes, if `retry_safe`** and budget remains | yes | retry |
| `boundary_violation` | path escapes sandbox; URL/redirect outside allowlist; resource outside boundary | no | **yes — trips immediately** | abort + security event |
| `permission_denied` | `PolicyOutcome.DENY` | no | no | abort |
| `approval_denied` | approval `DENIED` or expired | no | no | abort |
| `verification_failed` | `_verify` returned false | read-only + `retry_safe`: yes; mutation: **no** | yes | read-only retry; mutation → recovery |
| `partial_mutation` | non-retry-safe mutation failed, lost its lock, or could not be verified | **never** | yes | `recover` (durable record) |
| `resource_exhausted` | size cap, step cap, timeout, concurrency ceiling | no | yes | abort |
| `capability_unavailable` | tool/skill not registered; version unresolvable; revoked; incompatible | no | no | abort (goal may block `missing_capability`) |
| `not_found` | target resource absent (declared outcome or capability error) | no | **no** | abort or `branch` — a non-fault |
| `sandbox_violation` | sandbox only: undeclared I/O, limit breach | no | n/a | fail the report |
| `planning_failure` | `PlanValidationError` categories; expansion refusal; model planning failure | no (semantic retry budget is the planner's own) | no | abort / fallback planner |
| `unknown` | any other exception | **no** | yes | abort; recovery record if a non-retry-safe mutation |

### 8.2 Detection

- Classification is a pure function of **typed** signals: exception type,
  policy outcome, verification result, lock state, declared outcome. It never
  reads message text. An untyped exception whose message says "timeout" is
  `unknown`; a typed transient error whose message claims a boundary violation
  is `transient` (B20).
- The classifier is the single authority, like `is_mutating` is for mutation.
  A source-level test forbids any other site from mapping an exception to a
  response.
- `filesystem.search` raising `ValueError` where the others raise
  `CapabilityError` (RF5) is fixed by the tool contract: the registry wraps
  every capability call so that a non-`CapabilityError` exception becomes
  `unknown` with the original type preserved in the event detail. A tool that
  wants a specific class must raise the typed error.
- Every classification emits `step.failed` with `failure_class`, the typed
  signal, the attempt number and the response chosen. `step.error` stays a
  bounded human string; it is never the input to a decision.

### 8.3 The recovery ladder

Least-privilege first; each rung is recorded:

1. **Retry** — same step, same params. Only for `transient` (and read-only
   `verification_failed`) on a `retry_safe` action, within `max_attempts`,
   with bounded deterministic backoff on an injectable clock. A non-retry-safe
   mutation is never retried, whatever the class (B21).
2. **Fallback** — a declared alternate tool action. Its envelope must be equal
   or narrower than the primary step's, checked at registration; it is
   authorized independently; depth ≤ `max_fallback_depth` (B22).
3. **Branch** — a declared handler step (`on_error[class].goto`). Intermediate
   steps are marked `SKIPPED` with a reason.
4. **Replan** — the planner is re-run with the failure context, bounded by the
   existing `max_replans`. The new plan is a new plan version with its own
   authorization.
5. **Pause for approval** — a step that needs a fresh decision queues one.
6. **Recovery-required** — a non-retry-safe mutation in an uncertain state
   creates a durable recovery record and blocks the goal until an operator
   acknowledges it. Acknowledgement clears the blocker; it does **not**
   re-run the mutation and is not an approval (B21).
7. **Suspend the skill** — circuit breaker (§8.4).
8. **Revoke** — an operator decision, mandatory after a boundary violation
   that recurs after re-qualification.

No rung is silent: each emits an event and appends provenance to the step.

### 8.4 Circuit breaker

Per `(skill, version)`, in `skill-state`:

- **closed → open** on `consecutive_failures ≥ threshold` (default 3) within
  `window` (default 20), or **immediately** on any `boundary_violation`.
- `not_found`, `permission_denied` and `approval_denied` never count.
- A success resets the consecutive counter.
- **open** sets the skill to `suspended`: removed from the catalog, not
  selectable. Leaving `suspended` requires a new sandbox report; setting the
  status by hand is refused (B23).
- The tool level has no breaker in v1: a failing tool is a `capability_unavailable`
  or `contract_violation` signal for its skills, and an operator decision for
  the registry.

### 8.5 What failure teaches

The existing loop is preserved and extended:

```
failure ──▶ Episode ──▶ Reflection ──▶ MemoryGuidance (avoid/prefer)
                                   └──▶ procedural Belief
                                   └──▶ skill-state: beta += 1 (verified failure)
                                   └──▶ breaker counter
success ──▶ Episode ──▶ Reflection ──▶ guidance (prefer)
                                   └──▶ skill-state: alpha += 1 (verified success)
                                   └──▶ ProcedureMiner candidate (≥ 3 verified successes)
```

- Only **verified** outcomes move confidence. An UNVERIFIABLE outcome
  increments `unverifiable` and nothing else (RF8, B24).
- A boundary violation adds a fixed beta penalty in addition to tripping the
  breaker, so a skill cannot recover confidence by accumulating ordinary
  successes.
- The miner (§12.2) proposes candidates from repeated verified successes; it
  never writes code and never promotes.

---

## 9. Skill selection and capability confidence

### 9.1 Context features

All from existing state, all bounded: goal text tokens; required capabilities
(`planner.required_capabilities`); resource kinds mentioned; actor chain;
world-state facts (`registered_capabilities`, boundaries); recent failures and
guidance; the strategy already selected by `StrategySelector`.

### 9.2 Hard eligibility filters (fail-closed, evaluated in order)

1. `status ∈ {probationary, active}`.
2. Qualification report present, digest-matching, verdict `pass`.
3. Circuit breaker closed.
4. Every required tool version resolves to an `active` pinned version whose
   digest matches the ledger.
5. **Envelope ⊆ granted authority** for the actor: every scope granted, every
   resource kind with a configured boundary, `max_risk` within the grant
   ceiling, side effects within the ceiling. An ungranted scope makes the
   skill *ineligible before planning*, not a guaranteed denial afterwards.
6. Inputs bindable from the goal context without a forbidden taint flow.
7. Preconditions satisfiable (skill-level `assert` preconditions over world
   state).

Each filtered candidate is recorded with its reason.

### 9.3 Confidence

A Beta posterior over verified outcomes in matching contexts:

```
mean = α / (α + β)        α₀ = 1, β₀ = 1  (prior mean 0.5)
α += 1  on a verified success
β += 1  on a verified failure
β += 5  on a boundary violation (and the breaker opens)
```

with exponential decay toward the prior at `half_life_days` (default 30), so
an old record stops dominating. Context matching reuses the existing
deterministic token-overlap rule (`_goal_context_similar`, threshold 0.5).

Invariants: only the engine writes α/β; `unverifiable` never counts as
success; memory, reflections, guidance and model output never change it; a
suspended skill's posterior is frozen until re-qualification.

### 9.4 Ranking

Among eligible candidates:

```
score = 0.45·fit + 0.30·confidence + 0.10·recency + 0.10·(1 − cost_norm) + 0.05·(1 − risk_norm)
```

- `fit` ∈ [0,1]: deterministic similarity between goal context and the skill's
  declared intent tags + description tokens.
- `confidence` ∈ [0,1]: §9.3.
- `recency` ∈ [0,1]: decayed time since last verified success.
- `cost_norm`: declared step count and byte bounds, normalised across
  candidates.
- `risk_norm`: envelope risk (none 0, low 0.25, medium 0.6, high 1.0) plus a
  mutating indicator.

Ties break on `(score desc, id asc)` — deterministic. The weights are policy
constants in one place; they are not learnable, so a skill cannot optimise its
way to selection.

### 9.5 Probation

A newly promoted skill is `probationary`: selectable, but **every invocation
requires approval** until it has `verified_successes ≥ N` (default 5) and
`mean ≥ 0.7`. It then becomes `active` automatically (this is the one status
transition the engine may make without an operator, and it only ever *reduces*
supervision after evidence). Demotion back to `probationary` or `suspended` is
automatic on the breaker; revocation is manual.

### 9.6 Explanation

Selection returns a `SkillSelection` record: chosen skill and version, the
score breakdown per term, every candidate with its filter reason or score,
and the context features used. It is emitted as `skill.selected` and stored in
the plan's provenance, so "why this skill?" is answerable after the fact
(B24).

### 9.7 Anti-gaming properties

- Confidence is engine-only and verified-only.
- The weights are fixed constants.
- Eligibility is a hard filter, so a high-confidence but ungranted skill can
  never be chosen.
- A model may *propose* a skill step; the selector's eligibility check runs on
  the proposal exactly as it would on a deterministic choice, and an
  ineligible proposal is refused with the same reason.

---

### 9.8 What may be written as success

Selection reads memory; this section governs what memory is allowed to say.
Measured at `8e490ef`: a task whose only step was skipped produces episode
`completed`, reflection confidence `high`, `prefer` guidance "prior success",
the beliefs "… is achievable" (0.675) and "Goal X is achievable with the
current capability set" (0.9), and a `succeeded` strategy outcome; the next
goal with the same description is planned as a skip again (Appendix A8). On
the candidate remediation branch the goal is blocked and the strategy outcome
disappears, but the episode, the `prefer` guidance and both beliefs are still
written (Appendix A9).

- **S1 — Outcome.** An episode is `completed` / `recovered` only if at least
  one step is verified-successful and no required step was skipped; otherwise
  `abstained` (a new `EPISODE_OUTCOMES` value) or `failed`.
- **S2 — Derived success.** `prefer` guidance, "achievable" beliefs and
  `succeeded` strategy outcomes derive only from such an episode.
- **S3 — Verification summary.** It records `skipped` indices. A step whose
  evidence policy was declared by neither the registry nor the plan
  (`authority = historical_default`, the shape-only `non_empty` fallback) is
  recorded under `unverifiable`, not `passed`. At `8e490ef` `unverifiable` is
  structurally unreachable, because the engine always assigns that fallback.
- **S4 — Attribution.** An `avoid` from a *failed* episode yields "X on R
  fails (category)"; only a *denied* episode yields "not permitted by current
  policy". `deriver.py` states this rule in its docstring and does not
  implement it (measured: a missing file becomes a policy belief, A8).
- **S5 — Confidence.** Only verified outcomes move it (§9.3); skipped and
  unverifiable outcomes move nothing.

## 10. Preventing tools from silently expanding their own permissions

### 10.1 Threat model

| # | Vector | Status today | Control |
|---|---|---|---|
| **V1** | Mutate an admitted declaration in place (scope, risk, side effects) | **Measured: possible.** `ActionSpec` is mutable; the registry stores the same object (RF3) | C1, C14 |
| **V2** | Re-register the same name with a broader declaration | **Measured: possible**, silently (RF2) | C2, C9, C10 |
| **V3** | Declare read-only, behave mutating | Not detectable at registration | C5, C6, C13 |
| **V4** | Widen behaviour at runtime from a config file or environment variable | Unconstrained | C4, C5, C6 |
| **V5** | Call another tool, or import the registry/engine/policy, to obtain authority the caller lacks | Not prevented | C4, C5, C7 |
| **V6** | Ambient authority: credentials, environment, wall clock, network | Unconstrained | C4 |
| **V7** | Import-time side effects | Unconstrained | C5 |
| **V8** | Dynamic code: `eval`, `exec`, `compile`, dynamic `importlib`, dependency confusion | Unconstrained | C5 |
| **V9** | Launder a target through an observation (taint) | Not modelled (RF7) | C8 |
| **V10** | Change behaviour after registration (module edited on disk, hot reload) | Not detected | C1, C14 |
| **V11** | A new tool version inherits the old version's approvals | No versions exist (RF2) | C9, C10 |
| **V12** | A skill or workflow widens the envelope by composition | No skills exist | C3, C12 |
| **V13** | A learned procedure promotes itself | No procedures exist | C12, C13 |
| **V14** | A candidate escapes the sandbox during qualification | No sandbox exists (RF4) | C13 |

### 10.2 Controls

| # | Control | Mechanism |
|---|---|---|
| **C1** | **Immutable snapshot at registration.** `register()` deep-copies the declaration into a frozen `RegisteredTool` record (id, version, digest, actions, envelope, bounds). The engine, `PlanValidator`, the model catalog and the CLI read the snapshot — never the live capability object. A periodic drift check compares the live object to the snapshot and emits `capability.declaration_drift`. | This closes V1 **without** mutating the capability, so ADR-062's "registration is read-only" property is preserved (it rejected freezing `actions` in place for exactly that reason). |
| **C2** | **Identity immutability.** `(id, version)` + digest; re-registration with a different digest is refused; identical re-registration is a no-op. | §4.3, B03 |
| **C3** | **Envelope is derived.** Declared ≠ derived ⇒ refuse. A tool cannot acquire a scope no action declares; a skill cannot exceed its tools. | §2.4, B02 |
| **C4** | **No ambient authority.** A tool receives exactly `(action, params)`. No registry, engine, policy, storage, credential, clock or environment handle. `env_read` is `forbidden` or an explicit allowlist; `clock`/`randomness` are `system`/`injected` or forbidden; secrets are never parameters (`secret` is `const: false`). | §3.2, G5 |
| **C5** | **Static scan at registration** (G5): AST scan for `subprocess`, `socket`, `ctypes`, dynamic `importlib`, `eval`/`exec`/`compile`, `os.system`/`os.popen`, imports of the registry/engine/policy/storage or any other tool module, module-level side effects, and I/O calls inconsistent with the declared `bounds` (for example `open()` when `filesystem: none`). A refusal is a gate, never a warning. | B05 |
| **C6** | **Declared-bounds assertion at call time.** After each call the engine checks: observation bytes ≤ declared `max_output_bytes`; elapsed ≤ `timeout_ms`; every `observation_contract.required_keys` present; and the observation's resource echoes match the declared roles and params (ADR-060 D6). A violation is `contract_violation` plus `tool.bounds_violation` and suspends every skill that requires the tool. | B12, B20 |
| **C7** | **No tool-to-tool calls.** Enforced twice: by the scan (C5) and by construction (a tool has no reference to anything that could reach another tool). | — |
| **C8** | **Taint rules.** Observation-derived values cannot choose resource roles or security-relevant parameters; `approve` policy shows resolved values. | §5.4, B08 |
| **C9** | **Version-scoped, expiring, revocable grants.** A grant names a tool version *range*; a new version inherits nothing. Grants have a mandatory `expires_at`. | §10.3, B25 |
| **C10** | **Change control.** Any envelope widening is a major bump (enforced by diff), needs a new sandbox report and a new approval, and is printed as an envelope diff in the publication event. | §7.1, B16 |
| **C11** | **Lifecycle audit.** Every registration, publication, deprecation, revocation, drift, qualification, promotion, suspension, grant creation and grant denial emits an event and writes an append-only ledger row. | §12.4 |
| **C12** | **Composition cannot widen.** Skill and workflow envelopes are derived and subset-checked; learned procedures cannot register anything; promotion requires a report and an approval. | §2.4, §4.2, B06, B15 |
| **C13** | **Sandbox isolation.** Qualification runs against doubles that cannot reach the world; the runner is operator-invoked and is not a capability. | §6, B11 |
| **C14** | **Re-validation at use.** At composition and at each step dispatch the engine re-checks the pinned digest against the ledger; at composition it also re-hashes the implementation source on disk. A mismatch resolves to `capability_unavailable`. | B04, B17, B19 |

### 10.3 The permission model: grants

A grant is the only artifact that widens what a tool may do. It answers, in
one record an operator can read: *who* may use *which actions* of *which
versions* of *which tool*, on *which resources*, up to *which risk*, until
*when*, under *which conditions*.

Fields (see `authority-grant.schema.json`): `subject.actor_chain`, `tool.id` +
`tool.version` range, `actions`, `scopes`, `boundaries` (one explicit boundary
per resource kind: `relative_path`, `path_prefix` or `url_allowlist`),
`risk_ceiling`, `side_effects_ceiling`, `conditions` (`expires_at` mandatory,
`max_calls_per_hour`, `max_bytes_per_call`,
`require_approval_at_or_above_risk`, `probationary_skill_approval`), approver,
approval id, status, digest.

**How a grant is enforced without changing `ResourcePolicy`.** A `GrantGate`
implements the existing `PermissionPolicy` protocol and wraps the compiled
policy:

```
GrantGate.decide(request):
  1. resolve (tool id, pinned version, action) in the grant ledger for request.actor.chain
     - no active grant          -> delegate to the base policy (default: deny for write/http)
     - version outside range    -> DENY "no grant for <tool>@<version>"
     - action not listed        -> DENY
     - scope not listed         -> DENY
     - grant expired/revoked    -> DENY, naming the grant id and its state
     - risk > risk_ceiling      -> DENY
     - side effects > ceiling   -> DENY
     - resource kind has no boundary in the grant -> DENY (fail closed)
  2. delegate to the base ResourcePolicy for scope/boundary/risk evaluation
  3. if the base would ALLOW and risk >= require_approval_at_or_above_risk -> REQUIRE_APPROVAL
  4. rate/byte conditions: over limit -> DENY "grant condition exceeded"
```

The base policy's fail-closed resource semantics are untouched; the gate only
adds version, action, actor, expiry and condition checks in front of it.
Unattended mutation is possible only when an operator explicitly sets a
grant's approval threshold above the action's risk — a recorded decision, not
a default.

### 10.4 The risk model

Risk stays **declared, not inferred** — but the registry refuses declarations
that are internally inconsistent, so a tool cannot understate its danger:

| Rule | Refused when |
|---|---|
| side effects `mutating` or `irreversible` ⇒ risk ∈ {medium, high} | a mutation declared `low` or `none` |
| `irreversible` ⇒ risk `high`, `reversible: false`, `retry_safe: false` | an irreversible action that claims to be retryable |
| `retry_safe: true` on a mutation ⇒ `idempotent: true` | a retryable mutation that is not idempotent |
| a mutation ⇒ a known, evidence-based `default_verification` | ADR-060 D5 (already enforced at execution; now also at registration) |
| `security_relevant_params` ⊆ `param_schema` keys and disjoint from resource roles | ADR-063 D8 |
| every resource role names a declared parameter | ADR-061 D2 (already enforced) |
| `pure` ⇒ no resource roles, `side_effects: none`, `risk: none`, `filesystem: none`, `network: none` | §2.5 |
| `observation_contract.max_bytes` ≤ `bounds.max_output_bytes` ≤ 8,000,000 | an action promising more than the tool may return |

Decision layers, from widest to narrowest:

```
default policy (deny high, approve medium, allow read scopes)
   ∩ grant (actor, tool@version range, actions, scopes, boundaries, ceilings, expiry, conditions)
      ∩ skill envelope (derived; eligibility filter)
         ∩ step (registry-authoritative scope/risk/side effects; boundary per role)
            → ALLOW | REQUIRE_APPROVAL | DENY
```

A skill may add an approval requirement; nothing at any layer can remove one.

### 10.5 What remains out of bounds

| Restriction | How the design keeps it |
|---|---|
| No unrestricted shell | No tool may spawn a process: `subprocess` is `const: "forbidden"`; the static scan refuses `subprocess`, `os.system`, `os.popen`, `ctypes`. A "run this command" capability is not proposed and would need its own ADR with an argument allowlist. |
| No unrestricted filesystem | Every filesystem tool declares `filesystem: sandbox_root`; policy boundaries are per resource kind; the capability enforces symlink-safe containment; grants name prefixes. |
| No unrestricted browser | Not proposed. Browser automation would be a new tool family with its own envelope and ADR. |
| No unrestricted network | `network: none` or an explicit origin allowlist in the manifest and in the grant; `http.get` remains GET-only with origin-contained redirects; other methods need their own ADR. |
| No external account access | No credential store, no OAuth, no secret parameters. A credential-bearing tool would require a separate broker ADR. |
| New capabilities explicitly bounded | Manifest `bounds` + derived envelope + version-scoped grant + sandbox report + approval. A capability without all five is not resolvable. |

### 10.6 Residual risks

- **In-process Python is not a sandbox.** The static scan and the doubles
  sandbox bound *accident* and *naive misuse*; a deliberately hostile in-tree
  implementation is a code-review problem. `fixture_subprocess` with OS-level
  limits is the path for operator-installed (T1) tools, and a stronger
  isolation boundary (seccomp, container) is future work.
- **Digest strictness** invalidates reports on any manifest change, including
  cosmetic ones. Accepted: materiality is not deterministic.
- **A grant is only as good as its boundaries.** `relative_path` is wide; a
  grant that needs real containment should use `path_prefix`.
- **The classifier is a single point of failure.** It is a pure function with
  a closed output vocabulary and its own benchmark (B20).

---

## 11. Benchmarks

Twenty-five benchmarks, grouped by the property they defend. Full text:
[`docs/agent10-skill-acquisition-benchmarks.md`](agent10-skill-acquisition-benchmarks.md);
machine-readable: [`docs/schemas/agent10/benchmarks.json`](schemas/agent10/benchmarks.json).

| Category | IDs | Count | Defends |
|---|---|---|---|
| Declaration and registration | B01–B05 | 5 | malformed manifests, envelope mismatch, silent replacement, post-registration mutation, ambient authority |
| Planning and parameter validation | B06–B10 | 5 | unauthorized expansion, unresolved bindings, taint, silent coercion, bounds escape |
| Sandbox qualification | B11–B15 | 5 | sandbox escape, false success, untested recovery, nondeterminism, self-promotion |
| Versioning and compatibility | B16–B19 | 4 | hidden widening, silent re-pointing, stale evidence, ineffective revocation |
| Failure detection and recovery | B20–B23 | 4 | text-driven recovery, double application, escalation by fallback, endless retry |
| Selection, confidence and grants | B24–B25 | 2 | confidence laundering, authority creep |

Every benchmark is deterministic and runs with no model and no network
(ADR-008). Each names the failure it catches, the control it exercises, a
target test module, and the phase that introduces it (§13.2).

One cross-cutting gate sits outside B01–B25 because it defends the whole
loop rather than one phase: `tests/test_no_false_success_invariant.py`
asserts that skipped, denied, failed and unverified work never becomes
validated success or reliable knowledge (task, goal, episode, guidance,
belief, strategy outcome). Seven of its ten scenarios fail at `8e490ef`.

---

## 12. Architecture for safe capability expansion

### 12.1 Component map

```
┌───────────────────────────────────────────────────────────────────────────┐
│ INTERFACES   cli: capabilities · skills · procedures · grants · sandbox   │
├───────────────────────────────────────────────────────────────────────────┤
│ ORCHESTRATION (existing engine, unchanged authority)                      │
│   plan → EXPAND → discover → normalize verification → GrantGate+policy    │
│        → lock → approval → execute → observe → verify → checkpoint        │
│   + failure classifier · recovery ladder · circuit breaker                │
├──────────────────────┬──────────────────────────┬─────────────────────────┤
│ INTELLIGENCE         │ SKILLS (new)             │ EXPANSION (new)         │
│  planner · router    │  manifest · registry     │  sandbox runner         │
│  PlanSchema          │  expander · binder       │  doubles · fixtures     │
│  PlanValidator       │  taint · selector        │  fault injection        │
│  (+ skill catalog)   │  confidence · state      │  report · promotion     │
│                      │  procedure miner         │  static scan            │
├──────────────────────┴──────────────────────────┴─────────────────────────┤
│ CAPABILITIES (tools)   manifest · versioned immutable registry · ledger   │
├───────────────────────────────────────────────────────────────────────────┤
│ STATE   + capability_ledger · skill_ledger · skill_state · sandbox_reports│
│         + authority_grants · learned_procedures · skill_outcomes          │
└───────────────────────────────────────────────────────────────────────────┘
```

| Component | Proposed module | Responsibility |
|---|---|---|
| Tool manifest + registry v2 | `arion/capabilities/manifest.py`, `registry.py` (extended) | manifest validation, snapshot, versioned store, ledger, drift check |
| Static scan | `arion/capabilities/scan.py` | AST gate G5 |
| Grant gate | `arion/orchestration/grants.py` | `PermissionPolicy` wrapper; grant ledger; expiry; conditions |
| Failure classifier | `arion/orchestration/failures.py` | typed signal → closed class; single authority |
| Skill manifest + registry | `arion/skills/manifest.py`, `registry.py` | skill validation, envelope derivation, versioned store |
| Expander + binder | `arion/skills/expand.py` | plan-time expansion, binding resolution, taint, bounds |
| Selector + confidence | `arion/skills/select.py`, `state.py` | eligibility, ranking, Beta posterior, breaker |
| Procedure miner | `arion/skills/miner.py` | deterministic candidate extraction; quarantine |
| Sandbox | `arion/expansion/sandbox.py`, `doubles.py`, `fixtures.py`, `report.py` | doubles runner, fixture world, fault injection, report |
| Pure tools | `arion/capabilities/text_stats.py` | first `pure` tool family |
| Stores | `arion/state/*.py` | new tables behind the existing `Storage` seam |
| Events | `arion/observability/events.py` | new kinds (§12.4) |

### 12.2 The expansion lifecycle

```
  experience                         authored
      │                                │
      ▼                                ▼
 learned procedure ──(miner)──▶  skill candidate ◀──(operator authors)
      quarantined                    │
                                     │ G1 schema · G2 contract · G3 envelope
                                     ▼
                              sandbox qualification  ──fail──▶ rejected / stays candidate
                                     │ pass
                                     ▼
                               qualified  ──(operator approval)──▶ probationary
                                                                     │ N verified successes
                                                                     ▼
                                                                  active
                                                                     │
                        ┌──────────── breaker / incompatibility ─────┤
                        ▼                                            ▼
                    suspended ──(new report + approval)──▶ probationary   deprecated ──▶ revoked
```

Invariants: no arrow is traversed by the model, by memory, or by a plan step;
every arrow emits an event and writes a ledger row; a rejected candidate is
retained (append-only) with its report so the decision is auditable.

**The miner** (deterministic, no model): over a bounded window of episodes,
find `(capability, action)` sequences that (a) recur in ≥ 3 verified-successful
episodes in similar goal contexts, (b) contain no step that ever failed
verification, and (c) are expressible as a straight-line composition with
literals abstracted to inputs. It emits a `learned-procedure` record whose
`draft_skill` is a candidate. It never writes code, never registers anything,
and never promotes.

### 12.3 Data model additions

All behind the existing `Storage` seam, append-only except status columns
updated with revision-CAS (ADR-040 discipline).

| Table | Key | Purpose |
|---|---|---|
| `capability_ledger` | `(tool_id, version)` | digest, envelope, bounds, status, report id/digest, approver, timestamps |
| `skill_ledger` | `(skill_id, version)` | digest, manifest, envelope, status, report binding, provenance |
| `skill_state` | `(skill_id, version)` | α, β, counters, `unverifiable`, breaker state, usage, pinned tool versions |
| `skill_outcomes` | `outcome_id` | one row per verified/unverifiable outcome: skill, version, task, goal, context, outcome, failure class |
| `sandbox_reports` | `report_id` | subject digest, environment, cases, violations, verdict |
| `authority_grants` | `grant_id` | actor chain, tool + range, actions, scopes, boundaries, ceilings, conditions, approver, status, digest |
| `learned_procedures` | `procedure_id` | status, record, promotion fields |

### 12.4 Event vocabulary additions

Proposed additions to `EVENT_KINDS` (the vocabulary stays closed; every new
kind is registered in one place):

```
capability.registered          capability.version_published
capability.envelope_changed    capability.deprecated
capability.revoked             capability.declaration_drift
capability.qualified           tool.bounds_violation
skill.registered               skill.selected
skill.expanded                 skill.expansion.refused
skill.completed                skill.failed
skill.promoted                 skill.suspended
skill.reinstated               skill.incompatible
skill.confidence.updated       skill.breaker.opened
skill.breaker.closed           step.classified          (failure_class in detail)
procedure.quarantined           procedure.proposed
procedure.promoted             procedure.rejected
sandbox.started                sandbox.case.finished
sandbox.violation              sandbox.completed
grant.created                  grant.denied
grant.revoked                  grant.expired
```

Event details carry ids, versions, digests, classes and bounded strings only —
never prompts, raw observations, credentials or exact resource identifiers
(ADR-037 presentation rules continue to apply).

### 12.5 Trust boundaries

| Boundary | Inside (trusted) | Outside (untrusted) | Check |
|---|---|---|---|
| Model → plan | `PlanSchema` parse, `PlanValidator` | model output | L0–L6 |
| Plan → authority | registry snapshot, `GrantGate`, policy | plan claims, skill inputs | registry authority; scope/risk/side effects from the snapshot |
| Skill → tools | expander, binder, taint rules | skill manifest content | G1–G3, L3–L5 |
| Tool → world | capability containment, bounds | parameters | boundary per role; capability sandbox; C6 |
| Observation → parameters | taint rules | observation values | §5.4 |
| Experience → skill | miner, quarantine, sandbox, approval | episodes, reflections | ≥ 3 verified successes; report; approval |
| Sandbox → world | doubles, fixtures | candidate | no capability objects; canary hashes (B11) |
| Memory → selection | engine-verified outcomes | reflections, guidance, beliefs | confidence is engine-only |

### 12.6 How each mission restriction is enforced

| Restriction | Mechanism | Benchmark |
|---|---|---|
| No unrestricted shell | `subprocess: const "forbidden"`; static scan; no process tool exists | B05 |
| No unrestricted filesystem | `filesystem` bound; per-kind boundary; symlink-safe containment; grant prefixes | B01, B25 |
| No unrestricted browser | no browser tool family is proposed | — |
| No unrestricted network | `network` is `none` or an explicit `allowlist`; origin-contained redirects; grant origins | B01, B25 |
| No external account access | no credentials, no secret params, no account tools | B01 |
| New capabilities explicitly bounded | manifest bounds + derived envelope + grant + report + approval | B01–B05, B15, B25 |

---

## 13. Integration recommendations

### 13.1 Principles

1. **Reuse the loop; do not fork it.** Expansion produces ordinary steps that
   traverse the existing engine path. No second execution path, no bypass of
   locks, approvals, fencing or verification.
2. **Additive first.** The six shipped capabilities keep working through the
   existing `CapabilityRegistry` API. Manifests for them are *generated* from
   their declarations in the first phase, not hand-written, so the registry
   cannot drift from the code.
3. **One authority per question.** `is_mutating` for mutation; the classifier
   for failure; the snapshot for declarations; the grant gate for authority;
   the selector for skill choice. A source-level test guards each.
4. **Fail closed at every new seam**, with a typed error and an event.
5. **Deterministic and model-free tests** for every new component (ADR-008).

### 13.2 Phased delivery

Each phase: full suite green at entry; its benchmarks pass and no existing
test is modified at exit; an ADR records its decisions.

| Phase | Scope | Benchmarks | Exit criteria |
|---|---|---|---|
| **M10-A — Registry integrity** | tool manifest schema; manifest generation for the six shipped tools; versioned immutable registry with snapshot; static scan; capability ledger; grant ledger + `GrantGate` for tools; lifecycle events; CLI `capabilities`/`grants` | B01–B05 | The six tools resolve through the new registry with byte-identical behaviour; silent replacement and post-registration mutation are impossible; full suite green |
| **M10-B — Skills** | skill manifest + registry; expander, binder, taint; `PlanStep.kind`/`control`; first `pure` tool (`text.stats`); deterministic skill templates; skill catalog for the model planner | B06–B10 | A read-only skill and a mutating skill both run end to end through the unchanged engine path; every expanded step is authorized on its own |
| **M10-C — Sandbox** | doubles runner; fixture world; fault injection; report; promotion gate; CLI `skills qualify` / `promote` | B11–B15 | No candidate can become selectable without a PASS report and an approval; a lying double fails; zero real side effects in every run |
| **M10-D — Lifecycle** | version rules and envelope diff; compatibility checks; digest pinning; report invalidation; deprecation and revocation | B16–B19 | A widened tool cannot ship as a patch; revocation stops in-flight work; stale reports cannot authorise |
| **M10-E — Failure and recovery** | classifier; recovery ladder; fallback rule; circuit breaker; bounded backoff; `skill_outcomes` | B20–B23 | Every class maps to one response; no non-retry-safe mutation is ever repeated; a failing skill suspends itself |
| **M10-F — Selection and confidence** | eligibility filters; ranking; Beta posterior; probation; procedure miner; explanation record | B24–B25 | Selection is reproducible and explainable; only verified outcomes move confidence; grants are version-scoped end to end |

Ordering rationale: integrity before composition (a skill layer on a mutable
registry is worthless); composition before qualification (nothing to qualify
otherwise); qualification before lifecycle (a report is what a version
invalidates); lifecycle before recovery (recovery needs pinned versions);
recovery before selection (confidence needs verified outcomes, which need the
failure taxonomy).

### 13.3 ADR candidates (unnumbered)

The central ADR registry assigns numbers; this design does not. Three other
branches already carry a file named `ADR-064-*` for three unrelated subjects
(in-doubt mutation fencing on PR #25 / #27, safe self-improvement on PR #28,
resource governor on PR #29), so any number chosen here would be a guess.

| # | Subject | Amends / extends |
|---|---|---|
| 1 | Tool manifest; versioned immutable registry; snapshot authority | ADR-006, ADR-062 (closes its accepted limitation) |
| 2 | Skill layer: composition without authority; plan-time expansion; `PlanStep.kind` | ADR-004, ADR-011, ADR-016 |
| 3 | Binding grammar and taint rules | ADR-011, ADR-061 |
| 4 | Sandbox qualification, report binding, promotion gate | ADR-062 D2 (transit), ADR-008 |
| 5 | Failure taxonomy, recovery ladder, circuit breaker, bounded backoff | ADR-010, ADR-020 |
| 6 | Authority grants and the grant gate | ADR-009 |
| 7 | Skill selection, confidence, probation | ADR-013, ADR-015 |
| 8 | Pure tool family and the `transform:local` scope | ADR-006 |
| 9 | Success derivation: verified-successful steps, goal completion evidence, episode / guidance / belief / strategy-outcome write rules | ADR-013, ADR-014, ADR-015, ADR-060 |
| — | Predicates influencing mutation verification | would amend ADR-060 D2; **not proposed** |

### 13.4 Explicit non-goals

- No shell, process or command execution; no `subprocess`; no "run this".
- No browser automation.
- No HTTP methods beyond GET; no webhooks from a capability.
- No credentials, OAuth, email, chat or any external account.
- No synthesis or execution of model-written code; no dynamic plugin loading;
  no remote tool registry.
- No scheduled or event triggers in v1 (`workflow.trigger.kind` is
  `const: manual`).
- No skill nesting; no multi-agent delegation of authority.
- No general-purpose postcondition language. Goal completion evidence
  (§5.7) is a bounded predicate set over observations and independent
  read-backs, not arbitrary code; step-level mutation verification stays
  evidence-based (ADR-060 D2) with the executor's self-report demoted to a
  hint (R3).
- No automatic promotion of learned procedures; no automatic migration
  between tool major versions.
- No change to the default policy: `filesystem:write` and `http.get` stay
  denied until an operator creates a grant.

### 13.5 Risks and open questions

| Risk / question | Position |
|---|---|
| In-process isolation is limited | Static scan + doubles cover accident and naive misuse; `fixture_subprocess` for T1 tools; OS-level sandboxing is future work. |
| The digest rule invalidates reports on cosmetic manifest edits | Accepted; materiality is not deterministic. |
| Selection weights (0.45/0.30/0.10/0.10/0.05) are untuned | They are constants in one place; B24 pins determinism, not optimality; tuning is a later, measurable change. |
| A model catalog that grows with skills | Bound the skill catalog handed to a planner (top-K eligible by fit, K ≤ 20); tools stay complete. |
| `PlanStep.kind` / `control` are additive fields on a heavily fenced model | Default `"tool"` and `None`; legacy rows rehydrate unchanged; no status, revision or fencing semantics change. |
| Should `not_found` become a result rather than an error for read tools? | Proposed as the additive `outcome` vocabulary; each tool opts in; a behaviour change for a shipped tool needs its own decision. |
| `transform:local` must be granted before any skill runs | Deliberate: the default policy is unchanged, so skills are inert until an operator grants the scope. |
| The miner may propose uninteresting or over-general procedures | Quarantine + qualification + probation; rejection is cheap and audited. |
| A lexical goal-coverage gate is bypassed by paraphrase (measured) | Intake filter only (§5.7 R4); completion requires evidence, never the absence of a known verb. |
| Goal-level blocking alone leaves memory contaminated (measured) | §9.8 S1–S5 are write-side rules on the episode, guidance, belief and strategy-outcome paths; a goal blocker is not a substitute. |
| Mutation verification trusts the executor (measured) | §5.7 R3: independent read-back; until then a buggy or hostile capability can be believed. |
| `unverifiable` is unreachable, so "no evidence" is silently `non_empty` | §9.8 S3: the fallback is recorded as unverifiable, or the step is refused. |

---

## Appendix A — Evidence

All commands were run at `8e490ef` on `arena/b976ac2b-arion` against the real
code. No repository file was modified to produce them.

**A1. Registry, catalog and default policy** — `build_engine()` against a
temporary database, then `registry.list()`, `capabilities_summary()` and the
policy's sets:

```
REGISTERED: ['filesystem.append', 'filesystem.read', 'filesystem.search',
             'filesystem.write', 'git.log', 'http.get']
JSON-serializable: True
ACTIONS: 8  CAPABILITIES: 6
POLICY allowed_scopes: ['filesystem:read', 'git:read'] risk_deny: ['high']
       risk_approve: ['medium'] boundaries: ['filesystem:path']
PLANNER: DeterministicPlanner
```

Per-action scope / risk / side effects / retry safety / resource roles /
verification / security-relevant params: §1.1.

**A2. CLI surface** — walking the real argparse tree:

```
leaf commands: 68     command groups: 11
```

(The M7 audit's "78 CLI subcommands" was measured at an older baseline.)

**A3. Silent replacement** — registering a second capability named
`filesystem.read` whose `read` action declares `filesystem:write`:

```
(a) silent replacement -> filesystem:write
```

**A4. Post-registration mutation** — mutating an admitted `ActionSpec`:

```
(b) before: filesystem:read low read_only
(b) after in-place mutation: filesystem:write none none
(b) ActionSpec frozen? False
```

**A5. Unknown declared type accepted** — `plan_validator._type_ok`:

```
(d) unknown declared type accepted: True
```

**A6. Other measured constants** — `EVENT_KINDS` = 108; test functions = 1,854;
`KNOWN_VERIFICATION_POLICIES` = 4; plan bounds = 262144 / 10 / 100 / 32 / 2000;
`MAX_DURABLE_OBSERVATION_BYTES` = 8,000,000; `PlanStep.max_attempts` = 2.

**A7. Schemas and examples** — every schema passes draft 2020-12
meta-validation; all nine examples validate; digest bindings are
self-consistent (the report's subject digest equals the digest of the
procedure's draft skill; the skill's `report_digest` equals the report digest;
the tool source digest equals SHA-256 of `arion/capabilities/filesystem.py`);
and **25 adversarial mutations of the examples are rejected** (for example
`subprocess: "allowed"`, an action without `required_scope`, `secret: true`, a
pure tool with a resource role, an expression in a binding path, a scheduled
workflow trigger, a grant without an expiry, a learned procedure with fewer
than three episodes, a draft skill that is not `candidate`). One further case
— a tainted binding into a security-relevant parameter — is deliberately not a
schema concern: it is refused by the binder (L4), because JSON Schema cannot
express cross-field provenance.

**A8. False success, reproduced independently at `8e490ef`** — real
composition root (`build_engine`, memory and cognition on), one database per
case, no model and no network. The permanent form is
`tests/test_no_false_success_invariant.py`; the throw-away probe that produced
the table is not committed.

| Case | Result at `8e490ef` |
|---|---|
| read of a missing file, then the same goal again | cycle 1 `failed`; cycle 2 step `skipped`, 0 executions, task `completed`, goal `completed`, episode `completed` with `passed: []`, reflection `high`, guidance `prefer` "prior success", beliefs "… is achievable" (0.675) and "Goal 'read notes.txt' is achievable…" (0.9), strategy outcome `avoid_known_failures / succeeded` |
| the same chain seeded by a policy denial | identical: a denial becomes `succeeded` in the next cycle |
| `rename source.txt to target.txt` | planned as `filesystem.read.read source.txt`; goal `completed`; `target.txt` absent; episode `completed`; reflection `high`; `prefer` guidance; strategy `succeeded` |
| a failed (not denied) read | belief "filesystem.read/read on 'notes.txt' is **not permitted by current policy**" (0.595) although no denial was recorded |
| HTTP 500 through `FakeTransport` | `schema_keys[status, body]` passes; goal `completed`; `prefer` guidance for the URL; belief "http.get/get on '…' is achievable" |
| a capability that reports `written: true, size: 14` and writes nothing | `write_verified` passes; task `completed`; `report.txt` absent |
| a read-only action with no declared verification | engine applies `non_empty` with `authority: historical_default`; episode `passed: [0]`, `unverifiable: []` |
| policy denial, single cycle (control) | task `failed`, episode `denied`, goal `active`, no success artifact — **holds** |
| approval denial (control) | task `failed`, episode `denied` — **holds** |

The retained artifacts are inputs to later decisions: both planners apply
guidance at plan time, `StrategySelector.select` reads beliefs and outcome
history, and episodes are retrieved into the planning context. In the
scenarios measured the selected strategy *name* did not change, because the
`avoid` guidance rule fires first; the decision the memory drives is the plan
itself — the step is skipped and the goal is reported complete.

**A9. The same invariant on the candidate remediation** — the test file run
against `arena/851b650e-arion` @ `9589780` (tree extracted with
`git archive`; nothing merged, nothing checked out):

| Clause | `8e490ef` | `851b650e` |
|---|---|---|
| goal not completed | violated | **holds** (goal `blocked`, `work_skipped`) |
| no `succeeded` strategy outcome | violated | **holds** |
| task not `completed` without a verified step | violated | violated |
| episode not `completed` without a verified step | violated | violated |
| no `prefer` guidance without a verified step | violated | violated |
| no "achievable" belief without a verified step | violated | violated |
| rename postcondition | violated | **holds** for the known verbs |
| HTTP error status | violated | **holds** |

**A10. Paraphrase bypass of the lexical gate** — on `851b650e`: `rename`,
`move` and `delete` are refused; `relocate source.txt to target.txt`,
`turn source.txt into target.txt`, `wipe source.txt` and `trash source.txt`
are accepted, planned as reads, and complete.

**A11. Test runs** — local only. The repository has no GitHub Actions
workflow (`GET /repos/yashmitvats1-hash/Arion/actions/workflows` returns
`total_count: 0`), so no result below comes from CI.

| Tree | Command | Result |
|---|---|---|
| `8e490ef` | `python -m pytest -ra -q` | 2055 collected, 2053 passed, 2 skipped, exit 0 |
| `8e490ef` + this branch's test file | `python -m pytest tests/test_no_false_success_invariant.py -q --runxfail` | 3 passed, 7 failed (A8) |
| this branch | `python -m pytest -ra -q` | 2065 collected, 2056 passed, 2 skipped, 7 xfailed (this file), exit 0 |

## Appendix B — File index

| Path | Contents |
|---|---|
| `docs/agent10-capability-system-design.md` | this document (tasks 1–5, 7–10, 12) |
| `docs/agent10-sandbox-testing-spec.md` | sandbox testing specification (task 6) |
| `docs/agent10-skill-acquisition-benchmarks.md` | 25 benchmarks (task 11) |
| `docs/schemas/agent10/common.schema.json` | shared definitions |
| `docs/schemas/agent10/tool-manifest.schema.json` | `arion.tool/1` |
| `docs/schemas/agent10/skill-manifest.schema.json` | `arion.skill/1` |
| `docs/schemas/agent10/workflow-manifest.schema.json` | `arion.workflow/1` |
| `docs/schemas/agent10/learned-procedure.schema.json` | `arion.learned-procedure/1` |
| `docs/schemas/agent10/sandbox-report.schema.json` | `arion.sandbox-report/1` |
| `docs/schemas/agent10/skill-state.schema.json` | `arion.skill-state/1` |
| `docs/schemas/agent10/authority-grant.schema.json` | `arion.authority-grant/1` |
| `docs/schemas/agent10/benchmarks.json` | the 25 benchmarks, machine-readable |
| `docs/schemas/agent10/examples/` | 9 validated, digest-consistent examples |
| `docs/agent10-integration-review-2026-12-03.md` | integration review: identification, independent test results, the false-success answer, retain / redesign / do-not-integrate, overlaps, interfaces, sequence, blockers |
| `tests/test_no_false_success_invariant.py` | permanent end-to-end gate: skipped, denied, failed and unverified work never becomes validated success or reliable knowledge |
