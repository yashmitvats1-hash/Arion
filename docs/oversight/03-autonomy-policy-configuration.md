# 03 — Autonomy policy configuration

- **Date:** 2026-12-03 · **Status:** **[PROPOSAL]** unless marked **[FACT]**
- Assignment task 3 · **Schema:** [`schemas/autonomy-policy.schema.json`](schemas/autonomy-policy.schema.json)
- **Examples:** [`examples/policy-A1-read.json`](examples/policy-A1-read.json),
  [`policy-A2-approved-action.json`](examples/policy-A2-approved-action.json),
  [`policy-A3-verified-workflow.json`](examples/policy-A3-verified-workflow.json)

## 1. Why a policy document

**[FACT]** Today the policy is a Python object constructed in `bootstrap.py:126-131` or passed by an
embedding application. It has no version, no digest, no change record, no operator-visible form, and no
place to express anything beyond scope lists and two risk sets ([01 §4](01-control-audit.md)).

**[PROPOSAL]** A single declarative document, owned by the human, is the only source of the ceiling. It is
loaded fail-closed, identified by digest, versioned on every change, and recorded in the audit trail before
it takes effect.

### 1.1 Format decision: JSON only

| Option | Verdict |
|---|---|
| **JSON (chosen)** | Parsed by the standard library; one canonical form; validates directly against the JSON Schema; deterministic digest; unknown keys are easy to reject. Cost: no comments — `description` and the version history's `reason` carry the human context. |
| TOML | `tomllib` is in the standard library and comments are welcome, but it would add a second authoring surface whose normalization must be proven identical before hashing. Rejected for v1. |
| YAML | Not in the standard library; a parser would be a new dependency in a zero-dependency project. Rejected. |
| Environment variables | The existing style for webhooks and the model provider, but a ceiling with nested boundaries and budgets does not fit, and a long env var is not reviewable. Rejected. |

### 1.2 Location and loading

```bash
export ARION_AUTONOMY_POLICY=/path/to/policy.json     # optional
```

- **Unset** → the engine uses the built-in default, which is the A1 example document above. The default is
  compiled in and its digest is recorded at startup, so "no policy file" is still a *known* policy version.
- **Set** → the file is read once at engine construction. A missing, unreadable, malformed or invalid file is
  a **startup failure**. Arion never falls back to the default when a policy was explicitly configured,
  because a silent fallback would be a silent permission change in either direction.
- The file is never written by Arion. Applying a change is an explicit human command (§6).

## 2. Document structure

Every property is required unless marked optional; `additionalProperties` is `false` at every level, so a
typo is a load error rather than a silently permissive default.

| Section | Purpose | Key rules |
|---|---|---|
| `schema_version` | Format version | `const 1`. An unknown version is refused |
| `policy_id` | Stable name | `^[a-z0-9][a-z0-9._-]{1,63}$` |
| `description` | Human note | ≤ 500 chars |
| `principal` | Who owns and who acts | `owner` must be `user:…`; `agents` non-empty; `require_human_principal_for_consequences` is `const true` |
| `autonomy` | Preset + mode | `level ∈ A0…A4`; `execution_mode` must match the preset |
| `ceiling.classes` | Class ceiling | Admitted `side_effects`, `risk`, `egress` values. Evaluated **before** any scope list |
| `ceiling.scopes` | Optional narrowing | `allow` (possibly empty) and `deny`, disjoint |
| `ceiling.risk`, `ceiling.side_effects` | Approval / deny rules | `approve ⊆ *_allow`; `approve ∩ deny = ∅`; `deny` may name values outside the ceiling (harmless) |
| `ceiling.egress` | Network rules | `approve` lists egress classes that always need approval; `first_use_approval` forces approval for an origin not yet seen under this policy version |
| `ceiling.boundaries` | One per resource kind | `relative_path`, `path_prefix`, `url_origin` (https only). A kind with no boundary is denied |
| `ceiling.sensitive` | Glob patterns per kind | A match always requires approval, is never grant-eligible, and requires typed confirmation |
| `approvals` | Queue rules | TTL, grace for approved-but-unconsumed, pending cap, per-goal rate limit, `decision_actor_kinds = ["user"]`, `forbid_self_approval = true`, `require_fingerprint_echo = true` |
| `grants` | Grant rules | `enabled` only at A3/A4; `allow_irreversible = false`; `suspend_on_uncertainty = true` |
| `budgets` | Effect budgets | `soft` → approval; `hard` → deny; `soft ≤ hard` |
| `controls` | Stop controls | Sentinel path, poll interval, `fail_closed_on_control_read_error = true`, optional human liveness lease (required at A4) |
| `uncertainty` | Uncertainty rules | `suspend_grants = true`, `force_approval_for_mutations = true`, shape-only completion policy, world staleness |
| `denial_memory` | Re-request suppression | `scope ∈ goal|installation`, cooldown |
| `notifications` | Severity and escalation | Per-class severity, escalation delay, "unacknowledged attention pauses the goal", digest interval |

Nine fields are `const` in the schema rather than configurable. They are invariants of this design, not
preferences: `principal.require_human_principal_for_consequences`, `approvals.decision_actor_kinds`,
`approvals.forbid_self_approval`, `approvals.require_fingerprint_echo`, `grants.allow_irreversible`,
`grants.suspend_on_uncertainty`, `controls.fail_closed_on_control_read_error`,
`uncertainty.suspend_grants` and `uncertainty.force_approval_for_mutations`. Changing any of them requires a
new `schema_version` and a recorded decision. (`schema_version` is a tenth `const`, and not a preference
either.)

## 3. Presets and the subset rule

The level names a preset. The preset defines the **maximum** ceiling for that level; the explicit lists may
only narrow it. A document whose explicit lists exceed the preset is a load error, so a file labelled `A1`
can never carry A2 permissions.

| Preset | `execution_mode` | `side_effects_allow` | `risk_allow` | `egress_allow` | `grants.enabled` | Budgets | Liveness lease |
|---|---|---|---|---|---|---|---|
| A0 | `explain` | ∅ | ∅ | ∅ | false | not evaluated | not required |
| A1 | `execute` | `none`, `read_only` | `none`, `low`, `medium` | `none` | false | not evaluated | not required |
| A2 | `execute` | all four | all four | all three | **false** | required, `hard ≥ 1` for mutations | not required |
| A3 | `execute` | all four | all four | all three | true | required | optional |
| A4 | `execute` | all four | all four | all three | true | required | **required** |

Why A1 admits `medium` risk: a medium-risk *read* (for example a read of a path that is sensitive by policy)
should be approvable at A1 rather than denied outright. It still requires approval, so the level's promise —
"no world change, nothing consequential without a human" — holds.

**Preset defaults for the approval rules** (an explicit list may narrow them):

| Preset | `risk.approve` | `side_effects.approve` | `egress.approve` |
|---|---|---|---|
| A1 | `medium` | ∅ | ∅ |
| A2–A4 | `medium`, `high` | `mutating`, `irreversible` | `metadata`, `content` |

## 4. Loading and validation

The loader is a pure function `load_policy(bytes) -> CompiledPolicy` and must be deterministic and
side-effect free. It collects **all** errors and reports them together; it never repairs a document.

1. **Decode.** UTF-8, no BOM. Reject duplicate object keys (a custom `object_pairs_hook`), `NaN`, `Infinity`.
2. **Schema.** Validate against `autonomy-policy.schema.json`. Unknown properties are errors.
3. **Preset subset.** For each of `side_effects_allow`, `risk_allow`, `egress_allow`: explicit ⊆ preset.
   `execution_mode` equals the preset's. `grants.enabled` is permitted by the preset.
4. **Set algebra.** `scopes.allow ∩ scopes.deny = ∅`; `risk.approve ∩ risk.deny = ∅`; same for
   `side_effects`; `risk.approve ⊆ risk_allow`; `side_effects.approve ⊆ side_effects_allow`;
   `egress.approve ⊆ egress_allow`.
5. **Boundaries.** `path_prefix` prefixes are relative, non-empty, contain no `..` segment and do not end in
   a bare `/` unless they are a directory prefix (the existing `PathPrefixBoundary` normalizes with
   `os.path.normpath`, `authz.py:191-210`). `url_origin` entries are `https://host[:port]` with no path,
   query, fragment or userinfo. A `url` boundary may not be `relative_path`.
6. **Sensitive patterns.** Relative, no `..`, ≤ 200 chars; only `*`, `**`, `?` and literal characters are
   special. Patterns are compiled by one matcher (no regular expressions from the document).
7. **Budgets.** Integers; `soft ≤ hard`; at A2+ `mutations_per_hour.hard ≥ 1`.
8. **Approvals.** `ttl_seconds ≥ 60`; `approved_grace_seconds ≥ 60`; `max_pending ≥ 1`.
9. **Controls.** The sentinel path is relative, non-traversing and inside the data directory. The poll
   interval is within `[100, 60000]` ms. At A4 `human_liveness_lease_seconds` is non-null.
10. **Principal.** `owner` is a `user` principal; no agent id equals the owner id.
11. **Normalize.** Sort every set-like array (allow/deny lists, agents, prefixes, origins, patterns,
    `reason_required_on`). Normalization exists so that two documents that mean the same thing hash the same.
12. **Digest.**
    `policy_digest = sha256(b"arion-policy-v1\0" + canonical_json(normalized))` where `canonical_json` is
    UTF-8 JSON with sorted keys, `(",", ":")` separators, `ensure_ascii=False`, and no floats (the schema
    permits only integers, strings, booleans, arrays, objects and `null`).

### 4.1 What the loader refuses

| Input | Result |
|---|---|
| Unknown property anywhere | error `unknown_property` (never ignored) |
| Unknown `risk` / `side_effects` / `egress` value | error `unknown_taxonomy_value` |
| Explicit ceiling wider than the preset | error `policy_exceeds_preset` |
| Boundary for a kind that no registered capability uses | warning only (a capability may be added later) |
| A resource kind used by a registered capability with **no** boundary | not a load error; the action is **denied at authorization** (fail closed, unchanged from today) |
| `allow_irreversible: true`, `forbid_self_approval: false`, … | schema error (`const` violation) |
| Absolute or traversing prefix / pattern / sentinel path | error `unsafe_path` |
| `http://` origin | error `insecure_origin` |
| `soft > hard` | error `budget_inverted` |
| File unreadable, or `schema_version` unknown | startup failure |

## 5. Compilation to the decision pipeline

`CompiledPolicy` implements the existing `PermissionPolicy` protocol (`authz.py:152-155`), so the engine
does not change shape. It reuses the existing boundary implementations (`RelativePathBoundary`,
`PathPrefixBoundary`, `authz.py:174-210`) and `UrlBoundary` (ADR-018 Phase C) rather than introducing a
second boundary vocabulary.

**[PROPOSAL]** There must be exactly **one** `decide()` implementation. The v2 pipeline
([02 §5.6](02-autonomy-levels-and-permission-model.md)) is a superset of the current one: every
configuration expressible as today's `ResourcePolicy` must compile to a v2 document, and a
characterization test must assert decision equality across a matrix of requests for each such configuration.
Two authorization implementations is the failure mode ADR-062 documented in a different layer.

The decision returns `PolicyDecision` plus the additive `obligations` context described in
[02 §5.8](02-autonomy-levels-and-permission-model.md).

## 6. Versioning and change control

| Concept | Rule |
|---|---|
| `policy_version` | Monotonic integer assigned by the control store when a **different** digest is applied. Never authored in the file |
| `policy_digest` | `sha256:…` over the normalized document (§4 step 12) |
| Identity | `(policy_id, policy_version, policy_digest)`; the digest alone identifies the content |
| Applying | `arion policy apply <file> --reason "…"` — owner only. The command prints the diff, refuses a widening unless `--allow-widening` is given, and records the change |
| No-op | Applying a file whose digest equals the active version changes nothing and emits nothing |
| Effect on approvals | **Any** policy change supersedes every PENDING and every APPROVED-but-unconsumed request. The human approved under a specific policy; a changed policy invalidates that |
| Effect on grants | **Any** policy change invalidates all grants (they were issued under a policy version) |
| Effect on running work | A running step is re-authorized at its next boundary under the new policy; a step whose authorization no longer holds stops before invoking its capability |
| History | Every version is retained with `applied_at`, `applied_by`, `reason`, `superseded_at` and the full normalized document |
| Audit | `policy.loaded` at engine start; `policy.changed` on apply, with old/new version and digest and a bounded diff summary |

### 6.1 Operator commands

```text
arion policy show                 # active version, digest, effective ceiling, preset comparison
arion policy diff <file>          # what would change, classified as narrowing / widening / neutral
arion policy apply <file> --reason "..."   # owner only; --allow-widening required for a widening
arion policy history              # every version with actor, reason and timestamps
arion policy explain <capability>/<action> # which rule would decide a hypothetical request
```

`arion policy diff` is the safety-critical command: it must classify every changed rule, show the set of
registered actions whose decision would change, and refuse to apply a widening without an explicit flag.

### 6.2 What "widening" means

A change is a **widening** if, for any request that the old policy decided as `deny` or `require_approval`,
the new policy could decide `allow` or `require_approval` respectively; or if any boundary, budget,
sensitive pattern, TTL or obligation is relaxed. Everything else is narrowing or neutral. The classifier is
a pure function over the two compiled policies and a finite set of probe requests derived from the registry
(the Cartesian product of registered actions × a small set of resource shapes: in-prefix, out-of-prefix,
sensitive, traversing, unresolved role). It is a **soundness aid, not a proof**; the engine's live
re-authorization remains the enforcement.

## 7. Worked example: from today's default to A2

The A1 example is behaviourally equivalent to the shipped default: five read actions allowed; writes,
appends and `http.get` denied. The differences are that the denial now comes from the class ceiling
(`mutating` and `content` egress are not admitted) rather than from scope names, and that sensitive paths
would require approval if a read action ever targeted them.

The A2 example adds `filesystem:write` and `http:get` with three changes an operator must consciously make:

1. `ceiling.classes.side_effects_allow` gains `mutating`, `irreversible`; `risk_allow` gains `high`;
   `egress_allow` gains `metadata`, `content`.
2. `ceiling.scopes.allow` gains `filesystem:write`, `http:get`.
3. `ceiling.boundaries` becomes a **narrower** `path_prefix` boundary (`drafts/`, `notes/`, `reports/`) and
   gains a `url` origin allowlist. Narrowing the filesystem boundary also narrows reads; this is deliberate
   — an A2 policy that can write anywhere the agent can read is a weaker boundary than it looks.

Under A2, a `filesystem.write` to `notes/todo.md` is denied by the class ceiling unless the action's class
is admitted (it is), passes the scope list, passes the prefix boundary, is not sensitive, is within budget,
and then **requires an approval bound to the exact payload**. A write to `secrets/key.pem` matches the
sensitive list and requires typed confirmation; no grant can ever cover it.

## 8. Failure modes

| Situation | Behaviour |
|---|---|
| Policy file deleted while running | The compiled policy in memory remains in force; the next engine start fails. No silent default |
| Policy file edited while running | Ignored until the next start or an explicit `arion policy apply`. The active version is what the control store holds, not what the file says |
| Two processes start with different policy files | Refused: the control store records the active version; a process whose compiled digest differs from the active version refuses to execute and reports `policy.mismatch` |
| Control store unavailable at startup | The engine may start in `explain` mode only; execution is refused |
| Digest collision or corrupted store | Treated as `policy.mismatch`; fail closed |

## 9. Open questions

1. **[OPEN] Where the file lives and who can edit it.** A file under the repository is convenient and
   reviewable; a path outside the sandbox is safer. The design assumes the control store holds the active
   version and the file is only an input.
2. **[OPEN] Multiple policy documents.** One active policy per installation is assumed. Per-goal policy
   selection would need a rule for which policy governs a goal submitted by a non-owner.
3. **[OPEN] Signed policies.** A digest proves identity, not authenticity. If policy files are distributed
   or stored in a shared location, a signature (and a key-distribution story) becomes necessary.
4. **[OPEN] Budget granularity.** Per-installation and per-goal budgets are proposed; per-resource budgets
   (for example bytes written to one directory) may be more useful and are not designed here.
