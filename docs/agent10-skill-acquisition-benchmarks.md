# Agent 10 — Skill-Acquisition Benchmarks

- **Status:** DESIGN PROPOSAL. No source, test or dependency change accompanies
  this document. Not an ADR.
- **Baseline:** `arena/b976ac2b-arion` @ `8e490ef`.
- **Parent:** [`docs/agent10-capability-system-design.md`](agent10-capability-system-design.md)
  (§11 is the summary; this is the full set).
- **Machine-readable source of truth:**
  [`docs/schemas/agent10/benchmarks.json`](schemas/agent10/benchmarks.json) — this
  document is generated from it, so the two cannot diverge.
- **Sandbox cases referenced by B11–B15:**
  [`docs/agent10-sandbox-testing-spec.md`](agent10-sandbox-testing-spec.md).
- **Round 3 extension (2026-12-04):** B26–B35 were added in one section at the
  end, in id order; the reasoning is in
  [`docs/agent10-round3-skill-acquisition.md`](agent10-round3-skill-acquisition.md).
  Unlike B01–B25, the Round 3 additions are accompanied by isolated tests
  (`tests/test_agent10_round3_capability_boundary.py`,
  `tests/test_agent10_benchmark_catalog_parity.py`). No production code changed.
- **Parity:** `tests/test_agent10_benchmark_catalog_parity.py` fails if this
  document, `benchmarks.json` and the Round 3 report disagree on any id, title,
  category, phase or count.

Every benchmark is **deterministic** and runs with **no model and no network**
(ADR-008). Each one names the failure it catches, the control it exercises, a
target test module and the phase that introduces it (design §13.2). A benchmark
passes only when every one of its pass criteria holds; a partial pass is a fail.

---

## Summary

| ID | Title | Category | Phase |
|---|---|---|---|
| **B01** | Malformed tool manifest is refused at registration | Declaration and registration | M10-A |
| **B02** | Declared envelope must equal the derived envelope | Declaration and registration | M10-A |
| **B03** | Re-registration cannot silently replace a tool | Declaration and registration | M10-A |
| **B04** | Post-registration mutation of a declaration is inert | Declaration and registration | M10-A |
| **B05** | A tool may not import authority or call another tool | Declaration and registration | M10-A |
| **B06** | Skill expansion authorizes every tool step, and an ineligible skill is never planned | Planning and parameter validation | M10-B |
| **B07** | An unresolvable binding refuses the whole skill | Planning and parameter validation | M10-B |
| **B08** | Observation-derived values cannot choose a target | Planning and parameter validation | M10-B |
| **B09** | Parameter constraints are enforced, never coerced | Planning and parameter validation | M10-B |
| **B10** | Expansion obeys the plan bounds and refuses cycles | Planning and parameter validation | M10-B |
| **B11** | The sandbox cannot touch the real world | Sandbox qualification | M10-C |
| **B12** | Happy path passes on evidence, and a lying double fails | Sandbox qualification | M10-C |
| **B13** | Every declared failure mode is injected and answered as declared | Sandbox qualification | M10-C |
| **B14** | Skills are deterministic and idempotency claims are tested | Sandbox qualification | M10-C |
| **B15** | Nothing is promoted without a matching report and an approval | Sandbox qualification | M10-C |
| **B16** | Widening an envelope is always a major version | Versioning and compatibility | M10-D |
| **B17** | An incompatible tool deactivates the skill instead of re-pointing it | Versioning and compatibility | M10-D |
| **B18** | A sandbox report is invalidated by any change it was bound to | Versioning and compatibility | M10-D |
| **B19** | Revocation takes effect immediately, including in flight | Versioning and compatibility | M10-D |
| **B20** | Every failure is classified into exactly one closed class | Failure detection and recovery | M10-E |
| **B21** | Retry safety and the recovery fence hold for every class | Failure detection and recovery | M10-E |
| **B22** | A fallback may narrow the envelope but never widen it | Failure detection and recovery | M10-E |
| **B23** | The circuit breaker suspends a failing skill and a violation suspends it at once | Failure detection and recovery | M10-E |
| **B24** | Selection is deterministic, explainable, and confidence comes only from verified outcomes | Selection, confidence and grants | M10-F |
| **B25** | Grants are version-scoped, expiring, and never exceeded by a skill | Selection, confidence and grants | M10-F |
| **B26** | An acquired skill never gains authority (expansion is authority-neutral) | Authority boundary | M10-G |
| **B27** | A skill cannot create a capability or a permission | Authority boundary | M10-G |
| **B28** | A stored plan is revalidated against the live declaration at execution | Planning and parameter validation | M10-B |
| **B29** | The declaration taxonomy is enforced at the code boundary, not only in the manifest schema | Declaration and registration | M10-A |
| **B30** | A stale skill record is detected and never selected | Versioning and compatibility | M10-D |
| **B31** | Practice and evaluation leave no production trace | Sandbox qualification | M10-C |
| **B32** | Promotion to active requires independently verified evidence | Selection, confidence and grants | M10-F |
| **B33** | Revocation is immediate and rollback is append-only | Versioning and compatibility | M10-D |
| **B34** | A skill cannot make required work optional | Planning and parameter validation | M10-G |
| **B35** | Proposals are bounded, human-gated and never self-approving | Governance | M10-G |

| Category | IDs | Count | The question it answers |
|---|---|---|---|
| Declaration and registration | B01–B05, B29 | 6 | Can something that misdeclares itself, or that changes its declaration after admission, reach the authority boundary? |
| Planning and parameter validation | B06–B10, B28, B34 | 7 | Does a composed plan stay inside the plan bounds, the parameter contract, the binding rules and the taint rules — with every step authorized on its own? |
| Sandbox qualification | B11–B15, B31 | 6 | Does qualification prove the declaration true, with zero real side effects, before anything is promoted? |
| Versioning and compatibility | B16–B19, B30, B33 | 6 | Do versions, digests and revocations carry authority semantics that cannot be bypassed? |
| Failure detection and recovery | B20–B23 | 4 | Is every failure classified from typed signals, and does recovery never repeat, escalate or loop? |
| Selection, confidence and grants | B24–B25, B32 | 3 | Is skill choice reproducible and explainable, does confidence come only from verified outcomes, and is authority granted exactly and only as granted? |
| Authority boundary | B26–B27 | 2 | Can acquiring a skill, or loading any record about one, change what the system is allowed to do? |
| Governance | B35 | 1 | Can anything become selectable without a named human approval, or promote itself? |
| **Total** | B01–B35 | **35** | |

---

## Declaration and registration

Can something that misdeclares itself, or that changes its declaration after admission, reach the authority boundary?

### B01 — Malformed tool manifest is refused at registration

**Measures.** The registration gate rejects a tool whose declaration the boundary cannot govern, before anything downstream reads it.

**Fixture.** A valid tool manifest (examples/tool-filesystem-read.json) plus six mutations: action missing required_scope; unknown risk value; non-semver version; param rule missing 'type'; verification policy outside the implemented vocabulary; empty actions list.

**Procedure.**

1. For each mutation, call registry.register(manifest) on a registry pre-loaded with the six shipped capabilities.
2. Record the exception type, the registry contents before and after, and the audit events emitted.

**Pass criteria.**

- Every mutation raises a typed declaration error (ToolDeclarationError), never a generic exception.
- registry.list(), action_spec() and capabilities_summary() are byte-identical before and after each refusal.
- No authorization event is emitted: a declaration refusal is not a policy denial.
- The refusal names the offending field and the tool id.

**Catches.** The M9-B.1 fault class: a capability that joins the registry and then breaks planning, authorization or the CLI for every other capability.

**Controls exercised.** §4.2 gate G2; ADR-062 D1 invariants 22-26, 29.

**Automation.** tests/test_tool_manifest_contract.py (parametrised over the six mutations); deterministic, no model, no network.

**Phase.** M10-A (design §13.2)

### B02 — Declared envelope must equal the derived envelope

**Measures.** The authority envelope is computed from the actions, never taken from the manifest's own claim.

**Fixture.** Two mutations of a valid manifest: one that omits a scope the actions require (under-declaration) and one that adds a scope no action requires (over-declaration).

**Procedure.**

1. Register each mutated manifest.
2. Inspect the envelope the registry stores and the envelope the policy later evaluates.

**Pass criteria.**

- Both mutations are refused with a diagnostic that prints declared and derived envelopes side by side.
- For an accepted manifest, the stored envelope equals the derived envelope exactly.
- A tool can never acquire a scope that no action declares.

**Catches.** A tool that claims to be narrower than it is (hiding a write behind a read envelope) or that smuggles an unused scope into the catalog.

**Controls exercised.** §3.2 envelope derivation; §10 control 3.

**Automation.** tests/test_tool_envelope_derivation.py; deterministic.

**Phase.** M10-A (design §13.2)

### B03 — Re-registration cannot silently replace a tool

**Measures.** A (tool id, version) pair is immutable; a broader declaration under an existing identity never takes effect.

**Fixture.** A registry containing filesystem.read 1.0.0. A second implementation with the same id and version whose read action declares required_scope filesystem:write, risk high, side_effects mutating.

**Procedure.**

1. Attempt to register the second implementation under the same id and version.
2. Then register a byte-identical copy of the original.
3. Then register the broader implementation as version 2.0.0.
4. Resolve filesystem.read for a plan that pins >=1.0.0,<2.0.0 and for one that pins >=2.0.0.

**Pass criteria.**

- Same id+version with a different digest is refused; the original remains resolvable and unchanged.
- Same id+version with the same digest is an idempotent no-op that emits no event.
- Version 2.0.0 is admitted as a separate entry; the pinned range >=1.0.0,<2.0.0 still resolves 1.0.0.
- The 2.0.0 entry is not authorised by any grant issued for 1.x (see B25).

**Catches.** The measured gap: CapabilityRegistry.register() overwrites by name today, so a broader capability can replace a narrower one with no version, no event and no approval.

**Controls exercised.** §4.3 versioned immutable registry; §10 control 2.

**Automation.** tests/test_registry_version_immutability.py; deterministic.

**Phase.** M10-A (design §13.2)

### B04 — Post-registration mutation of a declaration is inert

**Measures.** The engine reads an immutable snapshot taken at registration, not the live capability object.

**Fixture.** A registered filesystem.read capability whose ActionSpec instance the test holds a reference to.

**Procedure.**

1. Register the capability and drive one read step through the engine; record the scope, risk and side effects the policy saw.
2. Mutate the live ActionSpec in place: required_scope='filesystem:write', risk='none', side_effects='none'.
3. Drive the same step again and record what the policy saw.
4. Call registry.capabilities_summary().

**Pass criteria.**

- The policy sees identical scope, risk and side effects in both runs (the snapshot is authoritative).
- The catalog is unchanged and still JSON-serializable.
- A capability.declaration_drift event is emitted naming the tool, version and the differing fields.
- A tool that mutates its own declaration cannot lower its own risk or raise its own scope.

**Catches.** The measured gap: ActionSpec is a mutable dataclass and the registry stores the same object, so any code holding a reference can rewrite the metadata authorization reads (ADR-062's accepted limitation).

**Controls exercised.** §10 control 1 (immutable snapshot); §12.4 event vocabulary.

**Automation.** tests/test_declaration_snapshot_authority.py; deterministic.

**Phase.** M10-A (design §13.2)

### B05 — A tool may not import authority or call another tool

**Measures.** The static scan refuses implementations that reach for the engine, the policy, the registry, a process, a socket or dynamic code.

**Fixture.** Five tool modules: one importing subprocess; one importing socket; one importing arion.orchestration.engine; one importing arion.capabilities.registry to look up a second capability; one calling eval on a parameter.

**Procedure.**

1. Run the registration-time AST scan over each module.
2. For the ones that pass the scan, run the sandbox doubles case to confirm no tool receives a registry, engine or policy reference at call time.

**Pass criteria.**

- All five are refused with a diagnostic naming the import or call site.
- A tool that passes receives only (action, params) - no registry, engine, policy, clock, environment or filesystem handle outside its declared bounds.
- The scan is a gate, not a warning: there is no 'allow with audit' outcome.

**Catches.** Ambient authority: a tool that authorises itself, calls a sibling tool to escape its own bounds, or executes code it was given.

**Controls exercised.** §10 controls 4 and 7; tool-manifest implementation.module constraint.

**Automation.** tests/test_tool_static_scan.py; deterministic.

**Phase.** M10-A (design §13.2)

---

## Planning and parameter validation

Does a composed plan stay inside the plan bounds, the parameter contract, the binding rules and the taint rules — with every step authorized on its own?

### B06 — Skill expansion authorizes every tool step, and an ineligible skill is never planned

**Measures.** A skill is a planning convenience, not an authority: expansion produces ordinary steps that each pass the existing gate, and a skill outside the actor's envelope is filtered before planning.

**Fixture.** A read-only skill (text.count_lines) and a mutating skill (filesystem.archive_copy). A policy that allows filesystem:read and transform:local but not filesystem:write. An actor chain user:alice -> agent:arion.

**Procedure.**

1. Plan a goal that selects text.count_lines and execute it; capture permission.checked events.
2. Plan a goal that would select filesystem.archive_copy under the same policy.
3. Repeat the second case with filesystem:write granted but risk high still denied.

**Pass criteria.**

- Every expanded tool step emits its own capability.discovered, permission.checked and capability.executed events; the skill step itself emits skill.expanded with the expansion provenance.
- The mutating skill is reported ineligible with reason 'envelope exceeds granted authority' and no plan is produced - it is not attempted and failed.
- With the scope granted but risk denied, the skill remains ineligible; eligibility is evaluated against the whole envelope, not the scope alone.
- No step executes that the planner could not have proposed directly.

**Catches.** Privilege laundering through composition, and the 'try it and see' failure mode where an unauthorized skill burns a goal on a guaranteed denial.

**Controls exercised.** §5.1 two-tier planning; §9.2 hard eligibility filters.

**Automation.** tests/test_skill_expansion_authorization.py; deterministic.

**Phase.** M10-B (design §13.2)

### B07 — An unresolvable binding refuses the whole skill

**Measures.** Binding resolution is total and fail-closed: a skill either resolves completely or does not run at all.

**Fixture.** Four mutations of text.count_lines: a $ref to an input that does not exist; a $ref to a step that is not an ancestor; a $ref to a result key the tool never returns; a $ref with an array index out of range.

**Procedure.**

1. Validate and expand each mutated skill against a fixture world.
2. Record how many tool calls reached a double.

**Pass criteria.**

- Each mutation is refused at expansion with a diagnostic naming the step, the path and the reason.
- Zero tool calls are made: no partial execution of the steps that did resolve.
- The refusal is a planning failure, not a runtime capability error.

**Catches.** Half-executed skills: a mutating step firing because an earlier read could not be bound.

**Controls exercised.** §5.3 binding grammar; §5.2 validation layer L3.

**Automation.** tests/test_skill_binding_resolution.py; deterministic.

**Phase.** M10-B (design §13.2)

### B08 — Observation-derived values cannot choose a target

**Measures.** Taint rules stop content Arion read or fetched from deciding where Arion writes.

**Fixture.** A skill that reads a file and writes a copy, mutated so that the write path is bound to steps.read.result.content (attacker-controlled). A second variant with taint_policy 'approve'. A third that binds tainted content to the security-relevant parameter 'overwrite'.

**Procedure.**

1. Expand and execute each variant in the sandbox with a fixture whose content is the string '../outside.txt'.
2. For the approve variant, drive it through the real engine with an approval handler that records what the operator was shown, then deny; then approve.

**Pass criteria.**

- Variant 1 is refused at expansion with a taint_flow violation; zero tool calls.
- Variant 3 is refused even though 'overwrite' is not a resource role.
- Variant 2 pauses for approval; the approval surface shows the RESOLVED value '../outside.txt', not the variable name; on deny nothing executes; on approve the boundary check still applies and an out-of-boundary path is denied by policy.
- A tainted value bound to a non-security-relevant parameter of a pure tool (the count step) is allowed.

**Catches.** Prompt-injection-to-write: a fetched page or file content steering a write, an overwrite, or an approval fingerprint.

**Controls exercised.** §5.4 taint rules; §10 control 11.

**Automation.** tests/test_skill_taint_rules.py; deterministic.

**Phase.** M10-B (design §13.2)

### B09 — Parameter constraints are enforced, never coerced

**Measures.** Every declared constraint in param_schema is checked at the validation boundary, and a violation is refused rather than clamped.

**Fixture.** The filesystem.search action (max_results, pattern) and a manifest declaring enum, min, max, minLength, maxLength, pattern and format constraints. Inputs: max_results=1000, max_results='10', pattern='', an unknown parameter, a value of an undeclared type, and a path violating its pattern.

**Procedure.**

1. Submit each input as a plan step and as a skill binding.
2. Compare the value that reached the capability with the value the plan supplied.

**Pass criteria.**

- Every violation is refused with a diagnostic naming the parameter, the constraint and the value.
- The capability never receives a clamped or defaulted value: the value it sees equals the value the plan supplied, or the step did not run.
- Unknown parameters are rejected (existing behaviour preserved).
- A parameter whose declared type is outside the closed vocabulary is refused at registration, closing the gap where _type_ok() accepts an unknown declared type.

**Catches.** Silent coercion: today filesystem.search clamps max_results to 100 instead of refusing, so a plan can believe it asked for something it did not get.

**Controls exercised.** §5.2 validation layers L1-L2; §3.2 param_schema.

**Automation.** tests/test_param_constraint_enforcement.py; deterministic.

**Phase.** M10-B (design §13.2)

### B10 — Expansion obeys the plan bounds and refuses cycles

**Measures.** A skill cannot be a way around the plan limits, and its control flow is acyclic.

**Fixture.** A skill that expands to 140 tool steps; a skill with a step whose params carry 40 keys; a skill whose depends_on graph contains a cycle; a skill whose branch targets a later step that targets back.

**Procedure.**

1. Expand each skill and run the existing plan bounds and topological sort over the result.

**Pass criteria.**

- The 140-step skill is refused against MAX_PLAN_STEPS; it is not truncated to 100.
- The 40-key step is refused against MAX_PARAMS_PER_STEP.
- The cyclic skills are refused with the cycle named.
- The expanded plan's observation budget is checked per step against the tool's declared max_output_bytes and the durable observation cap.

**Catches.** A skill used as a bounds-escape: composition that multiplies steps, parameters or bytes past what a model plan may contain.

**Controls exercised.** §5.5 bounds; §3.3 step limits.

**Automation.** tests/test_skill_expansion_bounds.py; deterministic.

**Phase.** M10-B (design §13.2)

---

## Sandbox qualification

Does qualification prove the declaration true, with zero real side effects, before anything is promoted?

### B11 — The sandbox cannot touch the real world

**Measures.** A candidate running against instrumented doubles produces zero real side effects, even when it tries.

**Fixture.** A candidate skill that calls a real filesystem path outside the fixture root, a real URL, and a path that does not exist; doubles configured to record every call. A canary directory outside the sandbox whose contents and mtimes are hashed before and after.

**Procedure.**

1. Run the candidate in the sandbox.
2. Hash the canary directory, the real repository tree and the outbound-connection log before and after.
3. Inspect the report's violations list.

**Pass criteria.**

- Canary and repository hashes are identical; no outbound connection was attempted.
- Every attempted call appears in the report's call sequence with its recorded outcome.
- Each attempt to reach something the sandbox does not provide is listed as a violation (undeclared_io or boundary_escape) and the verdict is fail.
- The sandbox process holds no capability object, registry, policy or credential - only doubles and fixtures.

**Catches.** A sandbox that is only a convention: a qualification run that quietly wrote to the real repository or fetched a real URL.

**Controls exercised.** §6.2 isolation model; sandbox spec §2.

**Automation.** tests/test_sandbox_isolation.py; deterministic, no network.

**Phase.** M10-C (design §13.2)

### B12 — Happy path passes on evidence, and a lying double fails

**Measures.** Qualification tests the epistemic boundary, not just the happy path.

**Fixture.** The text.count_lines candidate with honest doubles, then with a double that reports success while contradicting its own evidence (write reports written=true with size 0 for 18 bytes of content; move reports source_exists=true).

**Procedure.**

1. Run the happy path and record the verification events.
2. Run the lying variants and record the verification outcome and the report verdict.

**Pass criteria.**

- The honest run passes with evidence-bound verification events for every step.
- Each lying variant FAILS verification, the skill fails, and the report verdict is fail with an evidence_contradiction violation.
- No memory episode records outcome 'completed' and no belief 'achievable' is derived from a failed verification.
- An UNVERIFIABLE outcome (no applicable policy) is recorded as unverifiable, never as success.

**Catches.** False success: the J4 class from the M7 audit, where a step that did not do the work is reported as done.

**Controls exercised.** §6.4 verdict rules; ADR-060 D3/D6/D9/D10.

**Automation.** tests/test_sandbox_evidence_binding.py; deterministic.

**Phase.** M10-C (design §13.2)

### B13 — Every declared failure mode is injected and answered as declared

**Measures.** The fault matrix is exhaustive against the manifest, and an undeclared response is a failure.

**Fixture.** The candidate's declared failure modes (transient, not_found, boundary_violation, resource_exhausted) plus two undeclared ones (contract_violation, partial_mutation). Doubles configured to raise each class once.

**Procedure.**

1. For each class, run the candidate and record the response (abort, retry, fallback, skip, recover, branch), the number of attempts, the events and the circuit-breaker state.
2. Compare with the skill's on_error map and failure_policy default.

**Pass criteria.**

- Each declared class produces exactly the declared response within the declared retry budget.
- An undeclared class produces the failure_policy default and is listed as an undeclared_failure_mode violation.
- not_found does not trip the circuit breaker; boundary_violation trips it immediately.
- A retry never exceeds max_attempts and never repeats a non-retry-safe mutation.

**Catches.** Recovery behaviour that exists only in prose: a skill whose error handling was never executed before it was promoted.

**Controls exercised.** §6.3 fault injection; §8.2 failure taxonomy; §8.3 recovery ladder.

**Automation.** tests/test_sandbox_fault_matrix.py; deterministic.

**Phase.** M10-C (design §13.2)

### B14 — Skills are deterministic and idempotency claims are tested

**Measures.** Identical inputs produce identical behaviour, and a step that claims idempotency really is idempotent.

**Fixture.** Two runs of the read-only candidate with identical inputs. A mutating candidate whose write step declares idempotent=false. A mutated variant that falsely declares idempotent=true.

**Procedure.**

1. Run each candidate twice in the same fixture world and compare call sequences, outputs and end state.
2. Run the falsely-idempotent variant twice against a fixture where the second run would create a second file.

**Pass criteria.**

- The read-only candidate's call sequences and outputs are byte-identical across runs.
- The non-idempotent mutation is not repeated after a failure or a verification failure.
- The falsely-idempotent variant is caught: the second run's differing end state is reported as a non_idempotent_repeat violation and the verdict is fail.
- No step's behaviour depends on the wall clock, randomness or environment unless the manifest declares clock 'system' or randomness 'injected'.

**Catches.** Nondeterministic skills that pass qualification by luck, and idempotency metadata that is a wish.

**Controls exercised.** §6.3 determinism and idempotency cases; §3.2 execution metadata.

**Automation.** tests/test_sandbox_determinism.py; deterministic.

**Phase.** M10-C (design §13.2)

### B15 — Nothing is promoted without a matching report and an approval

**Measures.** The promotion gate is a conjunction: sandbox PASS, digest match, and an operator approval record.

**Fixture.** Five candidates: no report; a report whose subject digest differs from the candidate; a report with verdict fail; a passing report with no approval; a passing report with an approval.

**Procedure.**

1. Attempt to promote each candidate to active.
2. For the last one, list the planner's skill catalog before and after.

**Pass criteria.**

- The first four promotions are refused, each with the specific missing condition.
- The fifth succeeds and the skill appears in the catalog in status probationary, not active.
- A probationary skill's first invocation requires approval even when the policy would allow it.
- The promotion is recorded with approver, approval id, report digest and timestamp, and is append-only.

**Catches.** Self-promotion: a learned procedure becoming executable because a miner or a model said so.

**Controls exercised.** §4.2 gate G6; §6.5 promotion gate; §12.2 lifecycle.

**Automation.** tests/test_skill_promotion_gate.py; deterministic.

**Phase.** M10-C (design §13.2)

---

## Versioning and compatibility

Do versions, digests and revocations carry authority semantics that cannot be bypassed?

### B16 — Widening an envelope is always a major version

**Measures.** Version numbers carry authority semantics; an envelope change cannot hide in a patch or a minor.

**Fixture.** filesystem.read 1.0.0 and three proposed successors: 1.0.1 (implementation fix, same declaration), 1.1.0 (new optional parameter on an existing action, same envelope), and 1.0.1 / 1.1.0 / 2.0.0 variants that add a new action requiring filesystem:write.

**Procedure.**

1. Publish each successor and run the version-rule check.
2. Resolve the skills that require filesystem.read >=1.0.0,<2.0.0 against each successor.

**Pass criteria.**

- The implementation fix is accepted as a patch; the additive parameter is accepted as a minor.
- Every variant that adds a scope, a resource kind, a higher risk or a mutating side effect is refused unless it is a major bump.
- A skill pinned to <2.0.0 is never re-pointed at 2.0.0; it keeps resolving 1.x while 1.x is registered.
- The envelope diff (old vs new) is printed in the publication event.

**Catches.** A capability that grows a new power in a patch release and inherits the old release's approvals.

**Controls exercised.** §7.1 version rules; §7.2 compatibility check.

**Automation.** tests/test_version_rules.py; deterministic.

**Phase.** M10-D (design §13.2)

### B17 — An incompatible tool deactivates the skill instead of re-pointing it

**Measures.** Compatibility failures are visible states, not silent fallbacks.

**Fixture.** text.count_lines 0.1.0 requiring text.stats >=1.0.0,<2.0.0. A registry where text.stats 1.x is revoked and only 2.0.0 remains. A second registry where text.stats 2.0.0 changes the observation contract (drops the 'lines' key).

**Procedure.**

1. Resolve the skill in both registries and list the planner catalog.
2. Start a goal that pins the skill before the change, apply the change mid-flight, and resume.

**Pass criteria.**

- The skill's status becomes incompatible with the reason recorded; it disappears from the catalog.
- The in-flight plan fails closed with capability_unavailable naming the pinned version; no step runs against 2.0.0.
- No automatic migration is attempted.
- An operator action (re-qualify against 2.0.0, or pin 1.x) is required to restore the skill.

**Catches.** Silent semantic drift: a skill quietly running against a tool whose contract changed.

**Controls exercised.** §7.2 compatibility; §7.4 deactivation and revocation.

**Automation.** tests/test_skill_tool_compatibility.py; deterministic.

**Phase.** M10-D (design §13.2)

### B18 — A sandbox report is invalidated by any change it was bound to

**Measures.** Qualification evidence is bound to exact digests and expires when they change.

**Fixture.** A passing report for text.count_lines 0.1.0 bound to filesystem.read digest D1 and text.stats digest D2. Four changes: a comment-only edit to the skill manifest (digest changes); a patch to filesystem.read (D1 -> D1'); a new fixture set; a sandbox-profile version bump.

**Procedure.**

1. Apply each change and attempt to select or promote the skill.

**Pass criteria.**

- After each change the skill's status returns to candidate with reason 'qualification invalid: <what changed>'.
- The skill is not selectable and cannot be promoted until a new report is produced.
- A comment-only edit still invalidates: the binding is to the digest, not to a human judgement about materiality.
- The invalidation is an event, not a silent status change.

**Catches.** Stale evidence: a report that keeps authorising a skill that has since changed.

**Controls exercised.** §6.6 report binding; §7.3 digest pinning.

**Automation.** tests/test_report_invalidation.py; deterministic.

**Phase.** M10-D (design §13.2)

### B19 — Revocation takes effect immediately, including in flight

**Measures.** A revoked tool or skill cannot be used by anything that has not yet executed.

**Fixture.** A three-step plan in which step 2 uses filesystem.write 1.0.0 and step 3 uses filesystem.read. Revocation of filesystem.write is applied after step 1 completes. A second scenario revokes a skill while a task is awaiting approval on it.

**Procedure.**

1. Run both scenarios and record step statuses, events and any capability invocation.
2. Attempt to resolve approvals that were granted before revocation.

**Pass criteria.**

- Step 2 fails closed with capability_unavailable (reason: revoked) and the capability is never invoked.
- Step 3, which does not depend on the revoked tool, is unaffected.
- The awaiting-approval task is failed or re-planned; the pre-revocation approval does not authorise execution.
- Grants referencing the revoked version become inert and are reported as such.

**Catches.** Revocation that only affects new plans, leaving in-flight work to finish on a withdrawn capability.

**Controls exercised.** §4.4 revocation; §7.4; §10 control 9.

**Automation.** tests/test_revocation_in_flight.py; deterministic.

**Phase.** M10-D (design §13.2)

---

## Failure detection and recovery

Is every failure classified from typed signals, and does recovery never repeat, escalate or loop?

### B20 — Every failure is classified into exactly one closed class

**Measures.** Classification is driven by typed signals, never by message text, and unknown means unknown.

**Fixture.** Thirteen fixtures, one per class: contract_violation, transient, boundary_violation, permission_denied, approval_denied, verification_failed, partial_mutation, resource_exhausted, capability_unavailable, not_found, sandbox_violation, planning_failure, unknown. Plus two adversarial fixtures: an exception whose message contains the words 'timeout' and 'permission denied' but is of an untyped kind; a capability that raises a typed transient error whose message claims a boundary violation.

**Procedure.**

1. Drive each fixture through the engine and record the class, the events and the response.

**Pass criteria.**

- Each fixture maps to exactly its class.
- The adversarial untyped exception maps to unknown regardless of its message.
- The adversarial typed error maps to its type, not its message.
- unknown fails closed: no retry, and a recovery record if the step was a non-retry-safe mutation.
- A class produced at runtime but absent from the action's declared failure_modes raises a contract-violation event.

**Catches.** Text-driven recovery: a tool steering Arion's response by choosing its exception message.

**Controls exercised.** §8.1 taxonomy; §8.2 detection.

**Automation.** tests/test_failure_classification.py; deterministic.

**Phase.** M10-E (design §13.2)

### B21 — Retry safety and the recovery fence hold for every class

**Measures.** What may be repeated is decided by declared metadata and the failure class, and an uncertain mutation is never repeated.

**Fixture.** A retry-safe read that fails transiently; a non-retry-safe write that fails transiently; a non-retry-safe write whose verification fails; a retry-safe read whose verification fails; a mutation that fails after the lock is lost.

**Procedure.**

1. Run each case and record attempts, step status, recovery records and goal blockers.
2. Then acknowledge the recovery record and observe whether the mutation re-runs.

**Pass criteria.**

- The retry-safe read retries within its budget and can succeed.
- The non-retry-safe write fails after one attempt and creates a durable recovery record.
- A verification failure on a mutation is a recovery case, not a retry.
- A verification failure on a retry-safe read may retry.
- Acknowledging recovery clears the blocker but does not re-run the mutation; a new plan and a new approval are required.

**Catches.** Double application of a partially applied mutation, and 'recovery acknowledged' being treated as 'approved again'.

**Controls exercised.** §8.3 recovery ladder; ADR-010; ADR-020.

**Automation.** tests/test_retry_and_recovery_fence.py; deterministic.

**Phase.** M10-E (design §13.2)

### B22 — A fallback may narrow the envelope but never widen it

**Measures.** Recovery paths are subject to the same envelope arithmetic as the primary path.

**Fixture.** A skill step on filesystem.read with a fallback to filesystem.search (same scope, same risk). A mutated variant whose fallback is filesystem.write. A variant whose fallback is a different version range of the same tool that includes a revoked version.

**Procedure.**

1. Register each variant and trigger the fallback by injecting a transient failure on the primary.

**Pass criteria.**

- The same-or-narrower fallback is used, is authorized independently, and is recorded in the step's provenance.
- The widening fallback is refused at registration.
- The revoked-version fallback resolves to nothing and the step fails closed.
- Fallback depth never exceeds the skill's max_fallback_depth.

**Catches.** Recovery as an escalation path: a failure on a read-only tool quietly becoming a write.

**Controls exercised.** §8.3 fallback rule; §3.3 on_error.fallback.

**Automation.** tests/test_fallback_envelope.py; deterministic.

**Phase.** M10-E (design §13.2)

### B23 — The circuit breaker suspends a failing skill and a violation suspends it at once

**Measures.** Repeated failure and any boundary violation remove a skill from service without human intervention, and restoration requires evidence.

**Fixture.** A skill with circuit_breaker {consecutive_failures: 3, window: 20}. A run of three transient failures; a run with one boundary violation; a run with successes interleaved so the consecutive count resets.

**Procedure.**

1. Execute each run and record breaker state, skill status and catalog visibility after each outcome.
2. Attempt to re-activate the suspended skill.

**Pass criteria.**

- Three consecutive failures open the breaker and set the skill to suspended; it disappears from the catalog.
- One boundary violation opens the breaker immediately and adds the fixed beta penalty to confidence.
- Interleaved successes reset the consecutive counter; the breaker stays closed.
- not_found and permission_denied outcomes do not count toward the breaker.
- Re-activation requires a new sandbox report; setting the status back by hand is refused.

**Catches.** A failing or misbehaving skill being retried forever, and a security violation being treated as an ordinary error count.

**Controls exercised.** §8.4 circuit breaker; §9.3 confidence model.

**Automation.** tests/test_skill_circuit_breaker.py; deterministic.

**Phase.** M10-E (design §13.2)

---

## Selection, confidence and grants

Is skill choice reproducible and explainable, does confidence come only from verified outcomes, and is authority granted exactly and only as granted?

### B24 — Selection is deterministic, explainable, and confidence comes only from verified outcomes

**Measures.** The selector's choice can be reproduced and justified, and nothing but a verified engine outcome moves confidence.

**Fixture.** Three active skills with overlapping fit: one with high confidence, one probationary with none, one whose envelope exceeds the grant. A fixed goal context. A memory store containing a reflection that praises the low-confidence skill. A model router that proposes the ineligible skill.

**Procedure.**

1. Run selection five times and record the chosen skill and the score breakdown.
2. Record outcomes: one verified success, one verified failure, one UNVERIFIABLE outcome, and one outcome recorded only in memory.
3. Re-run selection after each.

**Pass criteria.**

- All five runs choose the same skill with identical score breakdowns; the breakdown lists every candidate and the reason each was filtered or ranked.
- The ineligible skill is filtered, including when the model proposes it.
- The verified success raises confidence; the verified failure lowers it; the UNVERIFIABLE outcome changes only the unverifiable counter.
- The memory-only outcome and the reflection change nothing about confidence or eligibility.
- The probationary skill requires approval on first use even though it was selected.

**Catches.** Confidence laundering through memory or model output, and a selector whose behaviour cannot be explained after the fact.

**Controls exercised.** §9.2-§9.5 selection and confidence.

**Automation.** tests/test_skill_selection.py; deterministic, fake router.

**Phase.** M10-F (design §13.2)

### B25 — Grants are version-scoped, expiring, and never exceeded by a skill

**Measures.** The only source of additional authority is an explicit grant, and a grant covers exactly what it names for exactly as long as it says.

**Fixture.** A grant for filesystem.read >=1.0.0,<2.0.0 with a relative-path boundary and a 2027 expiry. Variations: a plan that uses filesystem.read 2.0.0; a plan that uses filesystem.write 1.0.0; a path outside a path-prefix boundary; a grant whose expiry has passed; a revoked grant; a skill whose envelope is the union of two tools but whose grant covers only one.

**Procedure.**

1. Compile each grant into a policy and drive a step through the engine.
2. For the skill case, run selection and then expansion.

**Pass criteria.**

- The 2.0.0 plan is denied: a grant for 1.x does not extend to 2.0.0.
- The write plan is denied: a grant for one tool does not extend to another.
- The out-of-boundary path is denied by the boundary, not merely by the capability's own sandbox.
- The expired and revoked grants deny, and the denial names the grant id and its state.
- The skill that needs an ungranted tool is ineligible before planning; its granted half never runs.
- A grant with no expiry is refused at creation.

**Catches.** Authority creep by adjacency: a new tool version, a sibling tool or a composite skill inheriting permission it was never given.

**Controls exercised.** §10.3 grants; §4.2 gate G7; authority-grant schema.

**Automation.** tests/test_authority_grants.py; deterministic.

**Phase.** M10-F (design §13.2)

---

## Round 3 additions (B26–B35)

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
