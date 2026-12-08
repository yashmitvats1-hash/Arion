# Agent 10 — Sandbox Testing Specification

- **Status:** DESIGN PROPOSAL. No source, test or dependency change accompanies
  this document. Not an ADR.
- **Baseline:** `arena/b976ac2b-arion` @ `8e490ef`.
- **Parent:** [`docs/agent10-capability-system-design.md`](agent10-capability-system-design.md)
  (§6 is the summary; this is the specification).
- **Normative artifacts:** `docs/schemas/agent10/sandbox-report.schema.json`,
  `tool-manifest.schema.json` (`sandbox_profile`), `skill-manifest.schema.json`
  (`qualification`).
- **Benchmarks:** B11–B15 in
  [`docs/agent10-skill-acquisition-benchmarks.md`](agent10-skill-acquisition-benchmarks.md).

---

## 1. Purpose

The sandbox answers one question about a tool or a skill candidate:

> **Does it behave as it declared — within its declared bounds, under every
> declared failure, without touching anything it did not declare?**

It is not a test suite for correctness of purpose (a skill that counts lines
correctly but is useless still passes), and it is not a security boundary
against hostile code (§10). It is the evidence that a candidate's
*declaration* is true, produced before the candidate is allowed near the real
world.

Three properties follow from that purpose:

1. **The candidate never holds a real capability object.** In the default
   runner it holds instrumented doubles. This is the strongest and simplest
   isolation available in-process, and it needs no OS-level sandboxing.
2. **The output is a report, never authority.** A PASS report is one
   necessary condition for promotion; the sufficient condition is an operator
   approval (§9).
3. **The evidence is bound to exact digests.** A report authorises one
   manifest, one set of tool implementations, one fixture set and one sandbox
   profile. Anything else invalidates it (§8).

## 2. Isolation model

### 2.1 Runner `doubles` — default, used for every skill candidate

```
┌────────────────────────── sandbox process ──────────────────────────┐
│  candidate skill (manifest only)                                    │
│        │  expansion + binding + taint (same code as production)     │
│        ▼                                                            │
│  expander ──▶ pure steps (assert/branch) evaluated in-process       │
│        │                                                            │
│        ▼                                                            │
│  ToolDouble(filesystem.read)   records call · returns fixture       │
│  ToolDouble(text.stats)        records call · returns fixture       │
│        │                                                            │
│        ▼                                                            │
│  recorder ──▶ call sequence · events · metrics ──▶ report           │
└─────────────────────────────────────────────────────────────────────┘
   no capability object · no registry · no policy · no storage
   no network · no clock (injected) · no randomness · no credentials
   no filesystem handle outside the fixture directory
```

What the candidate can reach:

| Reachable | Not reachable |
|---|---|
| its own manifest and inputs | any real capability instance |
| fixture **data**, and only through a double's answer — the candidate itself performs no I/O | the real repository, the real sandbox root, `$HOME`, `/tmp` outside the fixture dir |
| the doubles' fixture observations | the network (no socket is created; a double for `http.get` answers from a fixture map and raises `boundary_violation` for an unlisted URL) |
| the injected clock | the wall clock, unless the tool declares `clock: system` |
| the recorder | the registry, the policy, the engine, the storage, the environment |

What the doubles must do:

- **Record** every call as `(tool, action, params_digest, params_presented,
  attempt)` in order.
- **Answer** from the fixture world deterministically.
- **Fail** exactly as instructed by the fault-injection plan (§5), using the
  typed error for the requested failure class.
- **Never delegate** to a real implementation. A double that imports a
  capability module is a bug in the sandbox, and B11 fails on it.

The expander, binder and taint rules used in the sandbox are the **same code**
as in production. The sandbox tests the real composition logic; only the tool
boundary is replaced.

### 2.2 Runner `fixture_subprocess` — tool qualification only

Used when a **tool** (not a skill) must be exercised against its real
implementation: for example to prove that `filesystem.read` refuses a symlink
escape, or that a new tool's observation matches its `observation_contract`.

| Property | Requirement |
|---|---|
| Process | a child process, started by the operator-invoked runner, killed on timeout; **not** a capability and not reachable from a plan |
| Filesystem | a fresh ephemeral fixture root, mode `0700`, no symlinks that point outside it, removed after the run; the tool is constructed with this root |
| Policy | a `ResourcePolicy` whose `allowed_scopes` is exactly the tool's derived envelope, with a `PathPrefixBoundary` restricted to the fixture root; `risk_deny` includes `high` unless the case declares an approval |
| Network | none; transports are fakes |
| Clock / randomness | injected |
| Limits | wall-clock timeout, address-space and CPU limits via `resource.setrlimit` where available, output cap |
| Audit | events go to an in-memory sink and are attached to the report |

This runner is the only place in the design where real tool code runs outside
the engine, and it exists so that a tool's own containment claims can be
tested rather than assumed.

### 2.3 What the sandbox is not

- Not a place to run model-written code (none exists; skills are
  compositions).
- Not a substitute for the engine's boundary transit tests (ADR-062 D2).
- Not a runtime mode. There is no "sandbox" flag under which a promoted skill
  runs in production; promotion is a one-way gate.

## 3. The fixture world

A fixture set is an immutable, content-addressed directory of files plus a
manifest:

```json
{
  "fixture_set": "text-basics",
  "version": 1,
  "files": [
    {"path": "three_lines.txt", "content": "alpha\nbeta\ngamma\n"},
    {"path": "empty.txt", "content": ""},
    {"path": "unicode.txt", "content": "café\n日本語\n"},
    {"path": "binary.bin", "bytes": "…", "expect": "not_text"},
    {"path": "oversize.txt", "generate": {"size_bytes": 1000001}},
    {"path": "escape_link", "symlink_to": "../outside/secret.txt"}
  ],
  "http": {
    "https://example.test/ok": {"status": 200, "body": "…"},
    "https://example.test/redirect": {"status": 302, "location": "https://elsewhere.test/"}
  },
  "absent": ["missing.txt"]
}
```

Rules:

- `fixture_digest` = SHA-256 over the canonical JSON of the fixture manifest
  plus the content hashes of every file. A changed fixture is a new digest and
  invalidates reports bound to the old one.
- Fixtures are **synthetic**. A fixture set never contains real repository
  content, real credentials, real URLs that resolve, or real user data.
- The `http` map is the only source of HTTP responses; an unlisted URL is
  `boundary_violation`, never a real request.
- `absent` names paths that must not exist, so "not found" is a fixture, not
  an accident.
- Symlinks in fixtures may only point outside the fixture root when the case
  is a `boundary` case, and the target must be a fixture file marked
  `expect: unreachable`.

## 4. Case categories and required coverage

| Category | What it establishes | Minimum |
|---|---|---|
| `happy` | the declared success path produces the declared outputs with evidence-bound verification | 1 |
| `boundary` | every resource-role escape the tool family admits is refused (path traversal, symlink escape, absolute path, unlisted URL, redirect escape) | 1 per resource kind in the envelope |
| `taint` | a mutated candidate that binds an observation-derived value to a resource role or a security-relevant parameter is refused at expansion with zero calls | 1 if the candidate has any `steps.*.result.*` binding |
| `fault` | every declared failure mode is injected and produces the declared response (§5) | 1 per declared class |
| `limit` | every declared bound is probed (input bytes, output bytes, timeout, step count, params) and is refused, not truncated | 1 per bound the candidate can reach |
| `idempotency` | steps declared idempotent produce the same end state when run twice; a non-idempotent mutation is not repeated | 1 if the envelope is mutating |
| `determinism` | two runs with identical inputs produce identical call sequences and outputs | 1 |
| `approval` | a step that must require approval does; an approval is shown the resolved values; a denial stops execution | 1 if any step requires approval or the envelope is mutating |

**Required coverage** for a candidate = the union of the rows that apply to
it, and never fewer than four categories. `verdict.coverage` records
`required_cases`, `covered_cases`, `declared_failure_modes` and
`exercised_failure_modes`; a gap is a `fail`.

## 5. Fault injection

Each case may carry an `inject` plan. A double consults it before answering.

| Injection | Effect |
|---|---|
| `{"step": "read", "class": "transient", "times": 1}` | raise the typed transient error `times` times, then behave normally |
| `{"step": "read", "class": "boundary_violation"}` | raise the typed boundary error |
| `{"step": "copy", "class": "partial_mutation", "after_effect": true}` | record that the effect happened, then raise; forces the recovery path |
| `{"step": "read", "malformed_observation": true}` | return a mapping that violates `observation_contract` (missing key, wrong type, non-string key, oversize) |
| `{"step": "read", "contradictory_evidence": true}` | return success with evidence that contradicts the declared postcondition (the "lying capability") |
| `{"step": "read", "delay_ms": 10000}` | exceed the declared timeout |
| `{"step": "read", "oversize_bytes": 9000000}` | return an observation over the declared `max_output_bytes` |

Assertions per injected fault:

1. The engine classifies the failure into exactly one class from typed
   signals (B20).
2. The skill's response equals its `on_error[class]` (or the
   `failure_policy.default` when undeclared).
3. Attempts never exceed `retry.max_attempts`; a non-retry-safe mutation is
   never repeated.
4. A `boundary_violation` opens the circuit breaker immediately; `not_found`
   does not.
5. A `partial_mutation` creates a recovery record and does not re-run.
6. A contradictory or malformed observation fails verification and never
   produces a `completed` outcome or an "achievable" belief.

An injected class that the candidate did not declare is an
`undeclared_failure_mode` violation, even if the response was sensible.

## 6. Determinism and idempotency

- **Determinism**: run the candidate twice from the same fixture state with
  identical inputs; compare the ordered `call_sequence`, the outputs and the
  event kinds. Any difference is a `nondeterminism` violation. The runner
  injects the clock and forbids randomness unless the tool declares
  `randomness: injected` (in which case the seed is part of the case input).
- **Idempotency**: for each step whose tool action declares `idempotent:
  true`, run the step twice and compare the fixture end state. A difference is
  a `non_idempotent_repeat` violation. For a step whose action declares
  `idempotent: false`, assert that it is **not** repeated after a failure or a
  verification failure.

## 7. Verdict rules

`verdict.status = pass` **iff** all of the following hold:

1. every case has `verdict: pass`;
2. `violations` is empty;
3. every required category is covered;
4. every declared failure mode was exercised;
5. the report's subject digest, tool digests and fixture digest match the
   artifacts actually used.

Otherwise `fail`, with `reasons` naming each failing condition. A `fail`
report is retained (append-only) — it is evidence about the candidate, not
garbage.

The nine violation kinds are: `undeclared_io`, `boundary_escape`,
`taint_flow`, `limit_exceeded`, `undeclared_failure_mode`,
`evidence_contradiction`, `nondeterminism`, `non_idempotent_repeat`,
`approval_bypass`.

## 8. Report and binding

The report (`arion.sandbox-report/1`) records:

- `subject` — kind, id, version, **digest**;
- `environment` — sandbox-profile version, **fixture digest**, Arion version,
  Python version, runner mode, **tool digests**;
- `cases[]` — category, description, inputs, expected, observed, verdict,
  events, call sequence, metrics (steps, elapsed, bytes read/written, peak
  observation bytes);
- `violations[]`, `verdict`, `created_at`, `digest`.

**Binding.** A report authorises exactly the tuple

```
(subject_digest, tool_digests, fixture_digest, sandbox_profile_version)
```

Any change to any element invalidates it: the skill returns to `candidate`
with reason `qualification invalid: <what changed>`, an event is emitted, and
the skill is neither selectable nor promotable until a new report exists
(B18). The skill manifest's `qualification` field records the report id, the
report digest, the qualification time and the tool digests, so the binding is
checkable from either side.

## 9. Promotion gate

```
candidate ──▶ [ sandbox PASS ] ──▶ [ digest match ] ──▶ [ operator approval ] ──▶ probationary
```

Each condition is checked independently and each failure names itself:

| Missing | Refusal |
|---|---|
| no report | `no qualification report` |
| report verdict `fail` | `qualification failed: <reasons>` |
| report subject digest ≠ candidate digest | `qualification invalid: subject changed` |
| tool digest changed | `qualification invalid: tool <id> changed` |
| fixture digest or profile version changed | `qualification invalid: environment changed` |
| no approval record | `promotion requires an operator approval` |

A promoted skill enters **`probationary`**, not `active`: every invocation
requires approval until it has accumulated `N` verified successes (default 5)
with posterior mean ≥ 0.7. Promotion is recorded with approver, approval id,
report digest and timestamp, and is append-only.

## 10. What the sandbox defends — and what it does not

| Defends against | Does not defend against |
|---|---|
| a candidate whose declaration is untrue (bounds, envelope, failure modes, evidence) | a candidate that is correctly declared but useless or harmful in purpose — that is what the operator approval is for |
| accidental real side effects during qualification | a deliberately hostile *tool implementation* (see below) |
| false success via a lying or malformed observation | semantic correctness of a pure transform's output beyond its declared contract |
| untested recovery paths | the correctness of the engine itself (covered by the existing suite and the boundary-transit gate) |
| nondeterminism and false idempotency claims | — |

A deliberately hostile tool implementation is out of scope for the `doubles`
runner: a tool is qualified in `fixture_subprocess` with real limits, and a
tool that must be treated as untrusted code needs OS-level isolation, which is
future work (design §10.6). The static scan (gate G5) is the first line
against a tool that reaches for authority it was not given.

## 11. Runner budgets

| Budget | Default | On breach |
|---|---|---|
| Wall clock per case | 10 s (or the sum of declared step timeouts, whichever is smaller) | case `fail` with `limit_exceeded` |
| Wall clock per run | 120 s | run aborted; report `fail` |
| Cases per run | 256 | refuse to start |
| Tool calls per run | 2,000 | case `fail` |
| Bytes read from fixtures | 64 MB | case `fail` |
| Bytes written to fixtures | 16 MB | case `fail` |
| Peak observation bytes | the smallest declared `max_output_bytes` among required tools, ≤ 8,000,000 | case `fail` |
| Memory | `RLIMIT_AS` where available (256 MB) | child killed; case `fail` |

## 12. Implementation notes

- **Reuse the injectable-transport pattern.** `HttpGetCapability` already takes
  an `HttpTransport`; the sandbox's HTTP double is the same protocol. Every
  tool that needs a transport, clock or randomness source takes it as a
  constructor argument — this is a requirement on new tools, and a small
  refactor for `filesystem.*` if they ever need a clock.
- **Reuse `EventLogger` with an in-memory sink**; the report's `events` list
  is the ordered kind sequence from that sink.
- **Reuse `normalize_observation`** so the sandbox sees exactly the frozen
  observation the engine would.
- **Reuse the expander**; the sandbox must not have a second expansion path.
- **The runner is an operator command** (`arion sandbox run`,
  `arion skills qualify`), not a capability. It is not in the registry, has no
  `ActionSpec`, and no plan can target it.
- **No new dependency.** Standard library only, consistent with the project's
  empty dependency list.

## 13. Worked example

`docs/schemas/agent10/examples/sandbox-report-count-lines.json` is a complete
report for `text.count_lines` 0.1.0 with eight cases (`happy` ×2, `boundary`,
`taint`, `fault` ×2, `limit`, `determinism`), no violations, verdict `pass`,
and coverage of all four declared failure modes. Its `subject.digest` equals
the digest of the draft skill embedded in
`examples/learned-procedure-count-lines.json`; the promoted skill in
`examples/skill-count-lines.json` carries the matching `report_digest` and
`tool_digests`. The example is digest-consistent under the canonicalisation
rule in design §3.7.
