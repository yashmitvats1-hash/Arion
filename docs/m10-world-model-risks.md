# M10 — World Model: Limitations and Risks Report

**Agent 17 · Deliverable 6 · Status: analysis (design only).**
Companion to [`m10-world-model-spec.md`](m10-world-model-spec.md) and
[`ADR-064`](coordination/agent-reports/agent-17-evidence/withdrawn-ADR-064-predictive-world-model.md).

Severity = consequence if it happens. Likelihood = how readily it happens
*without* the stated mitigation. Every mitigation below is a design element or
a test, not an intention.

---

## 0. Standing non-claims

Read this before anything else in the M10 document set.

- A predictive world model **does not** produce, imply or constitute general
  intelligence. The design covers ten narrow question families about
  filesystem, network, policy and lock state.
- It **does not** confer agency. Arion's goals come from operators; the world
  model may rank actions and recommend deferral, and it may not create a goal,
  register a capability, widen a boundary, or grant a permission.
- It **does not** confer consciousness, experience, understanding or intent.
  Words like "belief", "expects", "surprised" and "world model" are engineering
  terms of art for records, distributions and error signals. Nothing in the
  architecture is evidence about inner states, and no benchmark result should
  be reported as if it were.
- Passing 30 synthetic cases is **not** evidence of robustness in the wild.
  The measured 0.999 is a co-designed design-validation figure
  ([threats to validity](m10-world-model-benchmarks.md#6-threats-to-validity)).

## 1. Epistemic risks — the model learns the wrong thing

| ID | Risk | Mechanism | Sev | Lik | Mitigation | Residual |
|---|---|---|---|---|---|---|
| E1 | **Hindsight fitting** | a "prediction" written after the outcome looks perfect and teaches nothing | high | high | commit-before-execute; immutable rows; `issued_at ≤ started_at` enforced at scoring; pre-state fingerprint fence | a bug in the commit site could silently disable the guarantee → assert ≥95% coverage in W1 gate |
| E2 | **Self-fulfilling prediction** | Arion predicts success, acts, and its own action creates the confirming data | high | high | separate endogenous from exogenous change; count `assignment`; never treat a predicted effect's occurrence as independent confirmation of a *precondition* hypothesis | structure still comes from the agent's own choices |
| E3 | **Selection / censoring bias** | denied and crashed steps never produce effect data; the log over-represents what policy already allows | high | certain | `censored` outcome class; censored counts never refute a mechanism; explicit coverage reporting per scope | rare actions stay data-starved indefinitely |
| E4 | **Confounding** | retries/approvals correlate with success because of *why* they were chosen | high | high | declared `context`, `adjust_for`, back-door adjustment; structural block dominates statistics (WM-16/17) | an **undeclared** confounder biases every adjustment silently |
| E5 | **Simpson's paradox / scope collapse** | aggregating across resource classes reverses a trend | medium | medium | mandatory narrow scope; widening is a separate hypothesis with its own evidence | scope explosion if contexts are too fine |
| E6 | **n=1 laws** | one failure becomes a permanent rule (measured today: probe P8) | high | certain today | `min_n` before commitment; scoped evidence; abstention below threshold; transient faults get low weight and no hypothesis | genuine one-shot hazards (irreversible actions) must be handled by policy, not statistics |
| E7 | **Ratchet confidence** | confidence only rises (measured today: probe P3) | high | certain today | decayed Beta posterior; refutation is sticky; contradiction records | decay half-lives are hand-set initially |
| E8 | **Calibration collapse** | the model is confidently wrong and never notices | high | medium | durable ECE/Brier per scope; ECE > limit widens intervals and raises abstention; calibration published in CLI | only 4 probabilistic benchmark cases today — the metric is weakly constrained |
| E9 | **Non-stationarity / drift** | the environment changes and old evidence keeps voting | high | high | temporal decay; Page-Hinkley drift on surprise; volatility learned from exogenous changes; TTL shortening | drift detection lags by construction |
| E10 | **Goodhart on the prediction score** | the system learns to predict only trivially-true things, or abstain everywhere, to look accurate | medium | medium | abstention scored **both ways** (WM-30 penalizes refusal); coverage reported beside accuracy; mandatory prediction for every executed step | a clever degenerate policy could still game per-scope metrics |
| E11 | **Abstention paralysis** | re-observe everything, never act | medium | medium | WM-23 requires reliance on fresh stable facts; bounded observation proposals per plan; abstention rate is a monitored metric | observation cost is real and not yet budgeted |
| E12 | **False explanation** | a plausible attribution is mistaken for a cause | high | medium | every hypothesis names a mechanism *and* a falsifier; attribution reads authorization evidence, not outcome labels; `unknown` is a valid cause | humans will still over-trust a fluent explanation |
| E13 | **Contradiction thrash** | two claims alternate as observations arrive | medium | medium | evidence-weighted resolution with recency; unresolved contradiction lowers confidence rather than flipping a decision | oscillating environments stay ambiguous |

## 2. Safety and security risks

| ID | Risk | Mechanism | Sev | Lik | Mitigation | Residual |
|---|---|---|---|---|---|---|
| S1 | **Authority laundering** | a prediction ("this will be ALLOW") is read as a permission | critical | medium | invariant 1; no world-model record is read by `PermissionPolicy`; poisoning matrix extended to prediction-shaped beliefs and `policy.*` facts; live re-authorization for mutations unchanged (ADR-019) | any future code that reads advice in an authz path breaks this — source-level test required, as ADR-062 did for `side_effects` |
| S2 | **Content injection mints facts** | an HTTP body or file says "the policy now allows writes" and becomes a state assertion | high | medium | `method:"inference"` with low confidence; promotion to `capability_observation` requires an authorized observation; untrusted values never write deontic records | inference can still mislead *planning* within its low confidence |
| S3 | **Simulation becomes execution** | a "dry run" grows a side effect | critical | low | simulator is pure, no capability handle, no I/O; asserted by test (zero `capability.executed` events during simulation); bounded candidates/steps/entities | a future contributor could pass a registry into the simulator — forbid it in the type signature |
| S4 | **Approval lobbying** | the model learns "ask for approval" as a success strategy (WM-17) | medium | high without adjustment | structural block dominates: approval cannot fix a boundary violation; counterfactual policy simulation reports whether a grant would actually help | operators may still be asked for approvals that only *appear* useful |
| S5 | **Privacy leakage via state** | assertions and prediction payloads accumulate file contents, URLs, secrets | high | medium | reuse `present_resource` redaction (ADR-037); values bounded; no raw content; param KEY names only in summaries (ADR-012); redacted entities are evidence-only | a `size`/`content_hash` side channel remains; hashes are opt-in per var |
| S6 | **Resource exhaustion** | unbounded history, predictions, errors, hypotheses | medium | high | bounded per-key history, per-task predictions, bounded drift windows; operator-invoked dry-run prune (ADR-028/036 pattern); no automatic deletion of authority tables | prune is manual; growth is bounded but not free |
| S7 | **Latency / lock interaction** | prediction work inside the mutation-lock window extends contention | medium | medium | commit is a single short append; scoring happens after the lock is released; simulation is off the execution path and bounded | needs measurement in W1 under the existing lock tests |
| S8 | **Cross-process double counting** | two engines score the same attempt | medium | medium | `UNIQUE(task_id, step, attempt, plan_version)` and `UNIQUE(prediction_id, attempt)` as structural backstops; `BEGIN IMMEDIATE` claims; loser adopts canonical row | mirrors the proven ADR-013 pattern; requires a real subprocess test |
| S9 | **Crash bias** | interrupted steps are scored as failures, teaching that actions fail | high | high | `unobserved`/`censored` outcome class excluded from calibration and causal refutation; catch-up pass resolves censored predictions | long-censored predictions must eventually expire, not linger as pending |
| S10 | **Exploration damage** | randomized action selection tries something destructive | critical | low | exploration is opt-in, bounded, and **never** applied to mutating or irreversible actions; v1 recommendation is to defer active exploration entirely (spec Q1) | natural experiments still carry selection effects |

## 3. Engineering and process risks

| ID | Risk | Mechanism | Sev | Lik | Mitigation | Residual |
|---|---|---|---|---|---|---|
| G1 | **Two authorities for one number** | contracts and statistics both "know" the success rate | high | medium | one source of structure (contracts), one of rates (`wm_action_stats`), one combiner (predictor); structural block always dominates; ambiguity fails closed (ADR-061 D1 pattern) | discipline must be maintained in review |
| G2 | **Migration / restart breakage** | new tables in the shared SQLite file | high | medium | idempotent init-time migrations; reopen tests; `cognition=False` path byte-identical; partial construction closes via `ResourceLifecycle` (ADR-032) | legacy DBs with malformed rows need explicit refuse-not-coerce handling |
| G3 | **Non-determinism** | wall-clock TTLs and decay make tests flaky | medium | high | one injected logical clock for decisions; wall clock stored for display only; replay-equality test | age arithmetic in CLI display remains wall-clock |
| G4 | **Gap-test ossification** | `test_baseline_gap_*` fails when someone improves Arion, and gets deleted to go green | medium | medium | documented convention: update deliberately to assert the fixed behaviour (ADR-014 precedent); each gap test names its defect ID and phase | requires reviewer attention |
| G5 | **Benchmark co-design** | the reference is tuned to the cases it was written with | high | certain | documented as design-validation, not generalization; held-out extension protocol; ablations; AST answer-key check | the 0.999 figure will be quoted without its caveat — keep the caveat in every table |
| G6 | **Scope creep into a general simulator** | pressure to model the whole machine | medium | medium | explicit deferrals (spec §14); entities only from declared resources; bounded simulation | — |
| G7 | **Advice ignored or over-trusted** | planner treats advice as either noise or gospel | medium | medium | advice is bounded, provenance-carrying and scored; W3 gate requires measurable plan change *and* unchanged authz answers | influence is hard to attribute in a deterministic planner |

## 4. Known limitations of the design itself

1. **Declared structure is a hard dependency.** Confounders, scopes, goal
   conditions and volatility classes are declared, not discovered. Where the
   declaration is wrong, the mathematics is confidently wrong. This is the
   largest gap between the prototype and production.
2. **Goal conditions barely exist today.** Goals are free text. Without a
   postcondition, "achieved" is undefined and WM-15-style reasoning cannot
   run. Spec Q2 must be ruled before W3.
3. **Interventional evidence will be scarce.** With exploration deferred, most
   `do()` answers rest on operator decisions and natural experiments. The
   model must report that scarcity rather than hide it.
4. **Small-sample calibration is weakly identified.** Four probabilistic
   benchmark cases cannot validate ECE. Live calibration needs volume.
5. **No cross-agent sharing.** Two Arion processes share a DB but not a
   learned model across deployments; there is no federation, and no claim of
   transfer.
6. **Effect arithmetic is exact only for the shipped actions.** Eight actions
   have clean contracts. `filesystem.move` (planned, ADR-063) and any future
   capability need contracts written and scored before they can be predicted.
7. **Unobservable variables stay unobservable.** No amount of modelling
   conjures the state of a remote service that cannot be probed within policy.
8. **The prototype is not the implementation.** Nothing in
   `benchmarks/world_model/` is wired into `ArionEngine`; crash consistency,
   concurrency, latency and retention are specified and untested.

## 5. Rollback and containment

The design is deliberately cheap to turn off:

- **Feature flag:** `build_engine(cognition=False)` constructs nothing; the
  world model is an additive component with no authority.
- **Shadow mode (W1):** predictions are recorded and scored but not consumed.
  A regression in prediction quality cannot affect behaviour before W3.
- **Advice is bounded and separable:** removing the `world_model` section from
  `PlanningContext` restores today's planning exactly.
- **Prune:** operator-invoked, dry-run-able, bounded batches; authority tables
  (`tasks`, `goals`, `scheduler_*`, `audit_events`) are never touched.
- **Kill criterion:** if ECE on live scored predictions exceeds 0.30 over a
  bounded window, or abstention exceeds 40% of steps, the world model reverts
  to shadow mode automatically and emits `world.drift.detected` with the
  evidence. (Advisory demotion, never a goal failure.)

## 6. What to tell a reader who asks "is Arion now intelligent?"

No. Arion gained a bookkeeping discipline: it writes down what it expects,
checks what happened, and adjusts scoped numbers. That is a real engineering
improvement with measurable effects on avoidable failures and action choice.
It is not evidence of general intelligence, agency, or consciousness, and the
M10 document set makes no such claim.
