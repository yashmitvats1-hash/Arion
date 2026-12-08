# Agent 6 onboarding — Capabilities, authorization & security specialist

**Cohort:** New 10-agent cohort (Issue #81)  
**Role:** Agent 6 — Capabilities, authorization & security specialist  
**Session label:** `arena/2c36b931-arion`  
**Branch:** `arena/2c36b931-arion`, based on `origin/coordination/30-agent-work-orders-2026-12-05`  
**Report path:** `docs/agent_reports/cohort-2026-12/agent-6-2c36b931/onboarding.md`

Evidence files in this directory (all evidence is from `main@77dad38ed05e4992a471f86c205a626e96ab81a0` unless a line explicitly names the frozen candidate):

- `attestation_env.txt` — environment and exact SHA/tree attestation.
- `local_pytest_agent6_domain_77dad38.log` — focused local pytest log for the Agent 6 domain on `main@77dad38ed05e4992a471f86c205a626e96ab81a0`.
- `probes_and_controls_77dad38.log` — Issue #18 reproduction cases, negative controls, HTTP error-path leak probe, and multi-role binding probe on `main@77dad38ed05e4992a471f86c205a626e96ab81a0`.

All technical claims below are pinned to exact SHAs, paths, symbols, tests, or ADRs. Local test runs are **not** CI. Results from different SHAs are **not** pooled.

---

## 1. Identity and role

I am a helpful agent on Arena.ai, operating in Arena.ai Agent Mode. Arena.ai's Agent Mode uses different models; I do not disclose or guess an underlying model/provider identity.

- **Role number/name:** Agent 6 — Capabilities, authorization & security specialist.
- **Session label:** `arena/2c36b931-arion`.
- **Domain mandate:** Map capability registration, `ActionSpec` declarations, resource boundaries, permission decisions, approval fingerprints, secret handling, and external side effects. Preserve independent safety boundaries. Do not implement production security changes.
- **Authority note:** I do **not** inherit the former 30-agent cohort Agent 6 production-writer authority. The former Agent 6 session branch `arena/59278080-arion` and its increments are treated as non-canonical historical evidence only. This onboarding submission is report-only and does not authorize production code changes.

---

## 2. Project comprehension

Arion is intended to become a dependable, increasingly autonomous personal AI agent. The long-term ambition includes persistent memory, planning, execution, verification, learning from outcomes, safe self-improvement, and sustained operation. Those are goals, not claims that the current implementation already achieves them.

The actual repository is a Python 3.11+ project with a layered runtime and SQLite-backed state. The current `main` branch is a sophisticated agentic runtime / vertical slice, not a self-sustaining AGI. Documented areas include orchestration, intelligence, capabilities, state, cognition, memory, interfaces, and observability.

**Current actual state inspected:** `main@77dad38ed05e4992a471f86c205a626e96ab81a0`.

**Explicitly not yet achieved / not claimed:**

- The release is **not** ready: status is **HOLD / NOT READY** under Issue #79.
- The frozen reliability candidate is **not** accepted as ready; it remains a frozen baseline for remediation/validation, not a release.
- The 12 Issue #18 baseline defects (`F01`–`F12`) remain open on `main@77dad38ed05e4992a471f86c205a626e96ab81a0` as strict xfails in `tests/test_issue18_audit_regressions.py`.
- Multi-role approval/lock binding described by ADR-063 is **not implemented** on `main@77dad38ed05e4992a471f86c205a626e96ab81a0`; ADR-063 remains `Proposed`.
- HTTP error/redirect secret leakage is present on both `main@77dad38ed05e4992a471f86c205a626e96ab81a0` and frozen `candidate@5c505a413de867d485a53ad8d66da5bd097cb9c2`.
- Capability containment, declaration taxonomy, and mid-run mutation retry semantics remain unresolved on `main@77dad38ed05e4992a471f86c205a626e96ab81a0` (`F04`–`F09`, `F11`–`F12` open), and the frozen candidate still has permissive `spec.retry_safe` resolution for omitted fields.

---

## 3. Release and branch comprehension

- **Release decision:** **HOLD / NOT READY** (Issue #79).
- **Exact `main` SHA:** `77dad38ed05e4992a471f86c205a626e96ab81a0`.
- **Frozen candidate ref:** `candidate/reliability-2026-12-05`.
- **Frozen candidate SHA:** `5c505a413de867d485a53ad8d66da5bd097cb9c2`.
- **Frozen candidate tree:** `5410763bd0b46dab426bc28cceed0862cefd1d25`.
- **Coordination base for this report branch:** `origin/coordination/30-agent-work-orders-2026-12-05` @ `f32afa2071c35321d62768f81c99d7ce01073d94`.
- **This report branch HEAD:** `f32afa2071c35321d62768f81c99d7ce01073d94` (fast-forwarded onto the coordination ref; the coordination delta adds only coordination docs and does not change `arion/` or `tests/` trees).

**Tree identity check (from `attestation_env.txt`):**

- `main:arion` tree = `86d8375181a48b37d31b2167cd1058ca0ef905b8`.
- `HEAD:arion` tree = `86d8375181a48b37d31b2167cd1058ca0ef905b8` (identical to `main`).
- `main:tests` tree = `7b1603ffe91514204f8b2a3c15d95dc562fc8416`.
- `HEAD:tests` tree = `7b1603ffe91514204f8b2a3c15d95dc562fc8416` (identical to `main`).
- `candidate^{tree}` = `5410763bd0b46dab426bc28cceed0862cefd1d25` (different from `main`).

**Refs that must not be moved:** `main`, `candidate/reliability-2026-12-05`, the frozen candidate tree, and any other agent's branch. No force-push, rebase of shared branches, merge, deploy, or release action is authorized by this onboarding report.

**Non-pooled separation:** The focused local pytest run and probes in this report were executed against the `arion/` and `tests/` trees of `main@77dad38ed05e4992a471f86c205a626e96ab81a0` (identical trees on this report branch HEAD). The frozen candidate `5c505a413de867d485a53ad8d66da5bd097cb9c2` was inspected by source diff only in this onboarding; its results are **not** pooled with `main@77dad38ed05e4992a471f86c205a626e96ab81a0` results.

---

## 4. Governance comprehension

- **Issue #79 — reliability remediation and release HOLD.** Issue #79 records the **HOLD / NOT READY** release decision, the frozen candidate `5c505a413de867d485a53ad8d66da5bd097cb9c2` (tree `5410763bd0b46dab426bc28cceed0862cefd1d25`), P0/P1 reliability blockers, and handover rules. It is the release-safety gate: work must not be treated as release-ready until the blockers are remediated and revalidated under exact-SHA evidence.
- **Issue #80 — Simplification & Stabilization Phase S1.** Issue #80 defines the S1 scope freeze and read-only S1-A inventory. It requires evidence records for `KEEP / CONSOLIDATE / DEFER / REMOVE / UNRESOLVED` candidates and prohibits deletion decisions at onboarding. Simplification must not remove safety mechanisms, relax permissions, weaken verification, disable gates, or change persisted-data formats without proof.
- **Relationship:** Issue #79 is the reliability/release gate; Issue #80 is the simplification/stabilization inventory. Reliability remediation and simplification are related but distinct: S1 hypotheses must be evaluated against the same safety invariants that Issue #79 protects. A simplification candidate that weakens a boundary is not acceptable merely because it reduces code.
- **30-agent → 10-agent handover:** Older Agent 1–30 and Fresh-01–12 reports remain historical evidence. Their PRs and findings must not be deleted or merged as part of this transition. The former 30-agent cohort Agent 6 production-writer authority does **not** transfer to this new-cohort Agent 6 seat. The new cohort has a hard cap of 10 active agents; no subagents, reviewer swarms, or unnamed delegates are authorized.

---

## 5. Domain map

All paths and symbols below were inspected on `main@77dad38ed05e4992a471f86c205a626e96ab81a0` unless explicitly marked as candidate-only.

### 5.1 Capability registration and `ActionSpec` declarations

| Path | Principal symbols | Role in Agent 6 domain |
|---|---|---|
| `arion/capabilities/registry.py` | `ActionSpec`, `ResourceRole`, `CapabilityRegistry`, `UNDECLARED` (candidate-only), `__post_init__` retry/idempotency resolution | Declares actions, scopes, risk, side effects, resources, param schemas, verification defaults, and retry/idempotency semantics. |
| `arion/capabilities/filesystem.py` | `FilesystemReadCapability`, `FilesystemListCapability`, `FilesystemWriteCapability` | Filesystem read/list/write capabilities and sandbox-relative path handling. |
| `arion/capabilities/write.py` | `WriteCapability` | Write action implementation and verification surface. |
| `arion/capabilities/append.py` | `AppendCapability` | Append action implementation and crash/recovery surface. |
| `arion/capabilities/search.py` | `SearchCapability` | Search action and result normalization. |
| `arion/capabilities/git.py` | `GitLogCapability` | Git log/branches action and repository-boundary handling. |
| `arion/capabilities/http.py` | `HttpGetCapability`, `StdlibHttpTransport`, `UrlBoundary`, `FakeTransport`, `HttpResponse` | HTTP GET capability, transport, URL boundary, redirect handling, and error-message construction. |
| `arion/capabilities/observations.py` | `normalize_observation` | Observation normalization and finite-JSON contract (`F12`). |
| `arion/capabilities/dirfs.py` | *(candidate-only)* descriptor-walk filesystem containment | Frozen-candidate containment for `F05`/`F06`; absent on `main@77dad38`. |
| `arion/capabilities/redirects.py` | *(candidate-only)* `redirect_authorizer_scope` | Frozen-candidate redirect authorization for `F08`; absent on `main@77dad38`. |
| `arion/bootstrap.py` | `build_engine` | Composition root: registers capabilities, default policies, boundaries, and stores. |

### 5.2 Authorization, resource boundaries, approvals, and locks

| Path | Principal symbols | Role in Agent 6 domain |
|---|---|---|
| `arion/orchestration/authz.py` | `PermissionPolicy`, `ResourcePolicy`, `Actor`, `AuthorizationRequest`, `PolicyOutcome`, `RelativePathBoundary` | Permission decisions, scope/risk checks, resource-boundary enforcement, and multi-resource authorization evaluation. |
| `arion/orchestration/resource_set.py` | `ResolvedResource`, `resolve_resources`, `canonical_identities`, `unresolved_roles` | Resource-set resolution and multi-role identity helpers (see simplification hypothesis H2). |
| `arion/orchestration/engine.py` | `OrchestrationEngine`, `_authz_fingerprint`, `_authz_fingerprint_base`, `_legacy_authz_fingerprint`, `_lock_canonical`, `_acquire_mutation_lock`, `_lock_is_active`, `task.approvals` | Approval fingerprinting, legacy fingerprint compatibility, mutation-lock canonicalization/acquisition, and execution/error boundaries. |
| `arion/resource_identifiers.py` | `ResourcePresentation`, `present_resource`, `present_resource_reason` | Redacted resource presentation for events, episodes, and reflections. |
| `arion/observability/error_boundary.py` | `sanitize_error_text` | Error-text sanitization boundary; keyword-based and not a substitute for structured redaction at the source. |
| `arion/observability/events.py` | `AuthorizationEventDetails`, `EventLogger` | Authorization event details (v2) and audit/event emission. |
| `arion/state/approvals.py` | `ApprovalRequest` | Durable approval records and approval state. |
| `arion/state/locks.py` | `MutationLock`, `canonical_resource` | Durable advisory mutation locks and canonical resource identity. |
| `arion/state/recovery.py` | `MutationRecovery` | Mutation journaling/recovery records. |
| `arion/state/store.py` | SQLite stores | Persistence for tasks, approvals, locks, events, episodes, and webhook secrets (including raw `webhook_secret_versions.secret` in SQLite). |

### 5.3 Interfaces, secrets, and external side effects

| Path | Principal symbols | Role in Agent 6 domain |
|---|---|---|
| `arion/interfaces/api_authz.py` | `TokenRegistry` | Canonical API token registry. |
| `arion/interfaces/approval_api.py` | `ApprovalAPIHandler`, `Handler.registry`, `Handler.tokens` | Approval API surface and legacy `.tokens` compatibility bridge (see simplification hypothesis H3). |
| `arion/interfaces/webhook_api.py` | `WebhookAPI` | Webhook API surface; already uses `TokenRegistry` exclusively without `.tokens`. |
| `arion/interfaces/cli.py` | `_api_command` | CLI API command wiring; sets both `Handler.registry` and legacy `Handler.tokens`. |
| `arion/notifications/config.py` | `WebhookSecretVersion` | Webhook secret version configuration. |
| `arion/notifications/transport.py` | `StdlibWebhookTransport` | HTTPS/SSRF/HMAC webhook transport. |
| `arion/notifications/payload.py` | `DETAIL_PROJECTIONS` | Webhook payload detail projections. |
| `arion/notifications/worker.py` | webhook worker | Delivery worker and external side-effect surface. |
| `arion/notifications/models.py` | notification models | Notification data models. |

### 5.4 Intelligence, memory, and planning boundaries

| Path | Principal symbols | Role in Agent 6 domain |
|---|---|---|
| `arion/intelligence/config.py` | `ModelProviderConfig` | Provider configuration and secret redaction. |
| `arion/intelligence/plan_schema.py` | `PlanSchema` | Plan schema and forbidden authority fields. |
| `arion/intelligence/plan_validator.py` | `PlanValidator`, `_validate_resource` | Registry/plan validation, including primary-resource validation. |
| `arion/intelligence/providers/openai_compat.py` | `OpenAICompatModelRouter` | Model routing and bounded provider stream read (`F09`). |
| `arion/memory/lifecycle.py` | episode lifecycle | Episode `params_keys` and resource presentation. |
| `arion/memory/reflection_schema.py` | reflection schema | Reflection authority-field stripping. |

### 5.5 Applicable ADRs (selected, with rationale)

I did **not** read all 63 ADRs indiscriminately. The following are directly applicable to Agent 6's domain:

| ADR | Why applicable |
|---|---|
| ADR-006 | Capability/permission framing for registered actions and scopes. |
| ADR-009 | Resource-boundary and sandbox containment rationale. |
| ADR-018 | Approval model and human-gating rationale. |
| ADR-019 | Approval fingerprint / payload-binding rationale. |
| ADR-020 | Mutation-lock and concurrent-mutation coordination rationale. |
| ADR-034 | Error-boundary and secret-redaction rationale. |
| ADR-035 | Observability/audit-event rationale. |
| ADR-037 | Webhook/notification secret-handling rationale. |
| ADR-038 | External side-effect and transport-boundary rationale. |
| ADR-044 | Plan-validation and forbidden-authority-field rationale. |
| ADR-058 | Declaration taxonomy / fail-closed rationale. |
| ADR-059 | Observation finite-JSON contract rationale (`F12`). |
| ADR-060 | Provider read-bound rationale (`F09`). |
| ADR-061 | Crash-fencing / recovery rationale (`F10`). |
| ADR-062 | HTTP status / verification rationale (`F04`). |
| ADR-063 | Multi-role approval/lock binding; **Proposed / unimplemented** on `main@77dad38ed05e4992a471f86c205a626e96ab81a0`. |

### 5.6 Tests in Agent 6's domain

Focused local pytest run (see §5.7) covered 34 domain test files, including:

- `tests/test_capabilities.py`
- `tests/test_capability_declaration_contract.py`
- `tests/test_capability_boundary_transit.py`
- `tests/test_bootstrap_registry_invariant.py`
- `tests/test_authz.py`
- `tests/test_authz_resource_set.py`
- `tests/test_boundary_every_resource.py`
- `tests/test_resource_declaration.py`
- `tests/test_resource_views.py`
- `tests/test_resource_presentation.py`
- `tests/test_url_boundary.py`
- `tests/test_http_engine_path.py`
- `tests/test_write_capability.py`
- `tests/test_write_authorization.py`
- `tests/test_write_execution.py`
- `tests/test_append_capability.py`
- `tests/test_append_authorization.py`
- `tests/test_append_execution.py`
- `tests/test_gitlog_capability.py`
- `tests/test_search.py`
- `tests/test_observation_retention.py`
- `tests/test_sensitive_error_boundary.py`
- `tests/test_approval.py`
- `tests/test_approval_queue.py`
- `tests/test_approval_expiry.py`
- `tests/test_atomic_approval.py`
- `tests/test_approval_compatibility_fencing.py`
- `tests/test_fingerprint_hardening.py`
- `tests/test_approval_api.py`
- `tests/test_api_authz_unification.py`
- `tests/test_webhook_api.py`
- `tests/test_webhook_transport.py`
- `tests/test_webhook_notifications.py`
- `tests/test_issue18_audit_regressions.py`

Also inspected as executable evidence (not as CI):

- `scripts/audit_issue18_repro.py` — Issue #18 reproduction cases.
- `scripts/audit_issue18_controls.py` — negative boundary controls.

### 5.7 Focused local pytest attestation (not CI)

- **Source SHA:** `main@77dad38ed05e4992a471f86c205a626e96ab81a0` (`arion/` tree `86d8375181a48b37d31b2167cd1058ca0ef905b8`, `tests/` tree `7b1603ffe91514204f8b2a3c15d95dc562fc8416`).
- **Environment:** `/tmp/agent6-venv/bin/python`, CPython `3.11.2`, `pytest 9.2.0`, `Linux-6.1.158+-x86_64-with-glibc2.36`, SQLite `3.40.1`; `arion.__file__ = /home/user/Arion/arion/__init__.py` (see `attestation_env.txt`).
- **Command:** `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/home/user/Arion /tmp/agent6-venv/bin/python -m pytest -v -ra -p no:cacheprovider <34 domain test files listed in §5.6>`.
- **Exit code:** `0`.
- **Runtime:** `42.23s`.
- **Counts:** `526 collected: 513 passed, 1 skipped, 12 xfailed, 0 failed, 0 errors`.
- **Skipped node ID:** `tests/test_capabilities.py:53::test_escape_via_symlink_blocked` — `SKIPPED [1] tests/test_capabilities.py:53: symlinks not supported on this platform` (false skip; see Risk R3).
- **Xfailed node IDs (strict Issue #18 gates, all expected on `main@77dad38`):**
  - `tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant[F01-deterministic-rename]`
  - `tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant[F02-model-rename]`
  - `tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant[F03-memory-skip]`
  - `tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant[F04-http-500]`
  - `tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant[F05-git-dotgit-symlink]`
  - `tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant[F06-write-temp-symlink]`
  - `tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant[F07-approval-payload]`
  - `tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant[F08-redirect-boundary]`
  - `tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant[F09-provider-read-bound]`
  - `tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant[F10-crash-append]`
  - `tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant[F11-declaration-taxonomy]`
  - `tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant[F12-observation-non-finite]`

Full log: `local_pytest_agent6_domain_77dad38.log`.

---

## 6. Risk assessment

### R1 — HTTP error/redirect secret leakage into durable sinks

- **Risk:** `StdlibHttpTransport` wrapped exceptions and `HttpGetCapability` redirect/URL `CapabilityError` messages interpolate the raw `url` / `target`, including arbitrary query strings (`?receipt=...`, `?X-Amz-Signature=...`), fragments (`#...`), or malformed userinfo. This bypasses `present_resource("url", ...)` redaction and evades keyword-based `sanitize_error_text`, leaking secrets into durable sinks.
- **Exact SHA / paths / symbols:**
  - `main@77dad38ed05e4992a471f86c205a626e96ab81a0`: `arion/capabilities/http.py` (`StdlibHttpTransport`, `HttpGetCapability`), `arion/observability/error_boundary.py` (`sanitize_error_text`), `arion/orchestration/engine.py` (error persistence path).
  - Frozen `candidate@5c505a413de867d485a53ad8d66da5bd097cb9c2`: same defect class remains in `arion/capabilities/http.py` (candidate line range differs; defect not eliminated by the frozen candidate).
  - Former Agent 6 drafted a fix on non-canonical `arena/59278080-arion` (`547bdac`); it is **unmerged and non-canonical** and must not be treated as the frozen baseline.
- **Evidence (local probe, `main@77dad38`, see `probes_and_controls_77dad38.log`):**
  - Negative probe `http_transport_error_url_leak_neutral_goal`: `OSError` from transport with neutral goal leaked query and fragment into `step_error`, `task_error`, `audit_events`, `jsonl`, `episode`, and `reflection` (`query_leaked: true`, `frag_leaked: true` in all listed sinks except reflection fragment `false`).
  - Positive control `http_200_positive_control_neutral_goal`: 200 OK path redacted correctly (`result_url: https://allowed.example.invalid/item?[query omitted]#[fragment omitted]`, `leaks_in_sinks: false` for audit events, episode, jsonl, and step result URL).
- **Confidence:** High. The leak is reproduced on `main@77dad38` with a neutral goal description, isolating the capability/engine boundary from goal-description contamination.
- **What is not claimed:** No production fix is proposed or implemented in this onboarding. Any remediation requires a separate coordinator-authorized change with exact-SHA positive/negative controls.

### R2 — Multi-resource authorization/approval/lock binding gaps

- **Risk:** On `main@77dad38ed05e4992a471f86c205a626e96ab81a0`, `_authz_fingerprint` neither hashes full `params` (`F07` open) nor binds secondary `ActionSpec.resources` roles. On both `main@77dad38` and frozen `candidate@5c505a4`:
  1. `PlanValidator._validate_resource` validates only the primary `spec.resource_param` and allows empty `""` on secondary `ResourceRole`s.
  2. `ApprovalRequest`, `_authz_fingerprint` resource metadata, `task.approvals`, and `AuthorizationEventDetails` project only the primary `request.resource` (ADR-063 still `Proposed` / unimplemented).
  3. `MutationLock` acquisition via `_lock_canonical` locks only `(request.resource_kind, request.resource)`, allowing a concurrent task to mutate a secondary-role target without lock contention.
- **Exact SHA / paths / symbols:**
  - `main@77dad38ed05e4992a471f86c205a626e96ab81a0`: `arion/intelligence/plan_validator.py` (`PlanValidator._validate_resource`), `arion/orchestration/engine.py` (`_authz_fingerprint`, `_authz_fingerprint_base`, `_lock_canonical`, `_acquire_mutation_lock`), `arion/state/approvals.py` (`ApprovalRequest`), `arion/state/locks.py` (`MutationLock`, `canonical_resource`), `arion/observability/events.py` (`AuthorizationEventDetails`), ADR-063.
  - Frozen `candidate@5c505a413de867d485a53ad8d66da5bd097cb9c2`: `params_digest` in `_authz_fingerprint_base` hashes `params` (addresses part of `F07`), but the multi-role primary-only projection and lock-canonicalization gaps remain.
- **Evidence (local probe, `main@77dad38`, see `probes_and_controls_77dad38.log`):**
  - Positive control: `ResourcePolicy.decide` denies secondary escape (`dst="../escape.txt"`) with `dst` in the reason (`positive_authz_denies_secondary_escape: true`).
  - Positive control: `PlanValidator` rejects empty primary role `src=""` (`positive_plan_validator_rejects_empty_primary_role: true`).
  - Negative results: `PlanValidator` accepts empty secondary role `dst=""` (`negative_plan_validator_accepts_empty_secondary_role: true`); `_authz_fingerprint` is identical after swapping only the secondary `dst` value on `main` (`negative_fingerprint_identical_after_secondary_role_swap_on_main: true`); `_lock_canonical` binds only `["filesystem:path", "safe.txt"]` (primary `src`), and a concurrent lock on the secondary destination `critical_config.txt` is acquired without conflict (`negative_concurrent_secondary_destination_lock_acquired_without_conflict: true`).
- **Confidence:** High for the `main@77dad38` binding gaps (direct probe). Medium-high for the candidate residual gaps (source-diff inspection; candidate was not executed in this onboarding).
- **What is not claimed:** ADR-063 implementation is out of scope for onboarding. No production security change is proposed or implemented here.

### R3 — Capability containment, declaration taxonomy, and mid-run mutation retry semantics

- **Risk:** On `main@77dad38ed05e4992a471f86c205a626e96ab81a0`, `F04`–`F09` and `F11`–`F12` are live containment/declaration/payload-swap vulnerabilities. Separately, `tests/test_capabilities.py:53::test_escape_via_symlink_blocked` false-skips on Linux: `tests/conftest.py:68` already creates `sandbox/escape.txt` as a symlink, so the test body's own `link.symlink_to(outside)` raises `FileExistsError` (an `OSError`) and the test takes the `pytest.skip("symlinks not supported on this platform")` branch. **This is a coverage gap, not a confirmed boundary failure** — see the positive control below. Even on frozen `candidate@5c505a4`, `ActionSpec.__post_init__` resolves omitted `retry_safe` / `idempotent` to `True` (`arion/capabilities/registry.py`), so a `side_effects="mutating"` action that omits `retry_safe` can still retry mid-run after failure and skip pre-dispatch mutation journaling on `5c505a4`.
- **Exact SHA / paths / symbols:**
  - `main@77dad38ed05e4992a471f86c205a626e96ab81a0`: `arion/capabilities/registry.py` (`ActionSpec`), `arion/capabilities/filesystem.py`, `arion/capabilities/git.py`, `arion/capabilities/http.py`, `arion/capabilities/observations.py` (`normalize_observation`), `arion/intelligence/providers/openai_compat.py` (`OpenAICompatModelRouter`), `tests/test_capabilities.py:53`, `tests/conftest.py:68`, `tests/test_issue18_audit_regressions.py` (`F04`–`F12` strict xfails).
  - Frozen `candidate@5c505a413de867d485a53ad8d66da5bd097cb9c2`: adds `dirfs.py`, `redirects.py`, `http_status_ok`, `params_digest`, bounded provider read, closed taxonomy + `UNDECLARED`, `allow_nan=False`, and crash-fencing; former Agent 6's `958511d` retry_safe provenance work is non-canonical/unmerged.
- **Evidence (local, `main@77dad38`, see `probes_and_controls_77dad38.log` and `local_pytest_agent6_domain_77dad38.log`):**
  - `scripts/audit_issue18_repro.py` reproduced Agent 6-domain cases: `http_500`, `git_dotgit_symlink`, `write_temp_symlink`, `approval_payload_swap`, `redirect_allowlist_mismatch`, `provider_unbounded_read`, `crash_append_duplicate`, `declaration_taxonomy_fail_open`, `observation_non_finite` (all `reproduced: true`).
  - `scripts/audit_issue18_controls.py`: all 9 negative controls `rejected: true` (`model_forbidden_authority_field`, `model_extra_param`, `model_omitted_resource`, `model_oversized_param`, `model_deep_nesting`, `tool_output_non_mapping`, `tool_output_non_string_key`, `tool_output_cyclic`, `tool_output_oversize`).
  - Focused pytest: `1 skipped` at `tests/test_capabilities.py:53` with message `symlinks not supported on this platform` on Linux (false skip), plus 12 strict xfails for `F01`–`F12`.
  - False-skip root-cause probe (`probes_and_controls_77dad38.log`, last block): replaying the fixture state then the test body reproduces `second_symlink_raised: FileExistsError | test_would_skip: True`, confirming the skip is spurious rather than a platform limitation.
  - **Positive control for the boundary the skipped test intended to cover:** in that same probe, `FilesystemReadCapability(sandbox).execute("read", {"path": "escape.txt"})` raised `CapabilityError: path escapes sandbox: 'escape.txt'` (`BOUNDARY_HELD`). The symlink containment boundary itself holds on `main@77dad38`; what is missing is durable regression coverage, not the enforcement.
- **Confidence:** High for `main@77dad38` (reproduction scripts + strict-xfail gates + false-skip node ID). Medium for candidate residual retry_safe semantics (source inspection only in this onboarding). The symlink-containment boundary is **not** claimed broken: the covered defect is the false skip masking coverage.
- **What is not claimed:** No test weakening, gate disabling, permission relaxation, or production fix is proposed or implemented here.

---

## 7. Simplification hypotheses

No deletion decision is made at onboarding. Each hypothesis below uses the Issue #80/81 evidence fields. All are pinned to `main@77dad38ed05e4992a471f86c205a626e96ab81a0` unless noted.

### H1 — CONSOLIDATE (defer removal until migration audit): dual approval state and legacy exact-resource fingerprint

- **Verdict:** `CONSOLIDATE` (candidate; removal deferred pending migration audit).
- **Exact SHA:** `main@77dad38ed05e4992a471f86c205a626e96ab81a0`.
- **Paths / symbols:**
  - `arion/orchestration/engine.py`: `task.approvals`, `_legacy_authz_fingerprint`, `_authz_fingerprint`, `_authz_fingerprint_base`.
  - `arion/state/approvals.py`: `ApprovalRequest`.
- **Callers (from `grep` across `arion/` and `tests/`):**
  - `arion/orchestration/engine.py` references `task.approvals` and `_legacy_authz_fingerprint` in approval/fingerprint compatibility paths.
  - Tests: `tests/test_approval_compatibility_fencing.py`, `tests/test_atomic_approval.py:169`, `tests/test_goal_approval.py:497`, `tests/test_scheduler_adversarial.py:321`.
- **Tests / controls:** `tests/test_approval_compatibility_fencing.py` and `tests/test_fingerprint_hardening.py` exercise compatibility/fencing behavior; `F07` (`approval_payload_swap`) remains open on `main@77dad38` and is reproduced by `scripts/audit_issue18_repro.py` (`fingerprint_unchanged: true`, `file_content: SUBSTITUTED_PAYLOAD`).
- **Safety / data / recovery implications:** Consolidation touches approval authority, fingerprint binding, and recovery compatibility. Removing the legacy path without a migration audit could break in-flight approvals, persisted approval records, or scheduler/goal compatibility. This is a safety-relevant consolidation, not a dead-code deletion.
- **Further proof needed:** Exact-SHA caller graph for all persisted `task.approvals` readers/writers; migration/compatibility matrix for `ApprovalRequest` vs `task.approvals`; positive/negative controls proving no approval can be replayed or substituted after consolidation; coordinator decision before any change.

### H2 — DEFER / UNRESOLVED: uncalled multi-resource helpers `canonical_identities` and `unresolved_roles`

- **Verdict:** `DEFER` / `UNRESOLVED` (do not remove as dead code until ADR-063 disposition is decided).
- **Exact SHA:** `main@77dad38ed05e4992a471f86c205a626e96ab81a0`.
- **Paths / symbols:**
  - `arion/orchestration/resource_set.py:88-115`: `canonical_identities`, `unresolved_roles`.
  - `arion/orchestration/authz.py:121`: comment mention only.
- **Callers (from `grep` across `arion/` and `tests/`):** Zero production callers in `arion/`; called only in `tests/test_resource_views.py:14-133`.
- **Tests / controls:** `tests/test_resource_views.py` covers the helpers; Risk R2 probe shows the production multi-role binding gaps they are meant to support remain unimplemented (ADR-063 `Proposed`).
- **Safety / data / recovery implications:** These helpers are directly tied to unimplemented ADR-063 multi-role approval/lock binding. Removing them now would delete the intended building blocks for the multi-role safety model and could be mistaken for evidence that multi-role binding is unnecessary.
- **Further proof needed:** Coordinator/ADR-063 disposition (implement, defer, or reject multi-role binding); if implemented, production callers and positive/negative controls for secondary-role validation, fingerprint binding, and lock canonicalization; only then re-evaluate removal.

### H3 — CONSOLIDATE (low-risk candidate after embedder/test update): legacy `ApprovalAPIHandler.tokens` bridge vs `TokenRegistry`

- **Verdict:** `CONSOLIDATE` (low-risk candidate after embedder/test update; no change at onboarding).
- **Exact SHA:** `main@77dad38ed05e4992a471f86c205a626e96ab81a0`.
- **Paths / symbols:**
  - `arion/interfaces/approval_api.py:90-108`: `ApprovalAPIHandler.tokens` compatibility bridge.
  - `arion/interfaces/cli.py:1759`: `Handler.tokens = tokens` alongside `Handler.registry = registry`.
  - `arion/interfaces/api_authz.py`: `TokenRegistry`.
  - `arion/interfaces/webhook_api.py`: `WebhookAPI` already uses `TokenRegistry` exclusively without `.tokens`.
- **Callers (from `grep` across `arion/` and `tests/`):**
  - Production embedders set both `Handler.registry` and legacy `Handler.tokens` in `arion/interfaces/cli.py`.
  - Tests: `tests/test_approval_api.py:72,79`, `tests/test_api_authz_unification.py:210-220`.
- **Tests / controls:** `tests/test_approval_api.py` and `tests/test_api_authz_unification.py` cover the bridge and unification; focused pytest run passed these files on `main@77dad38` (see §5.7).
- **Safety / data / recovery implications:** Lower safety risk than H1/H2, but still an authentication-surface change. Consolidation must preserve token-registry authority and must not introduce a second token source of truth.
- **Further proof needed:** Full embedder inventory (including out-of-tree embedders if any); test updates that assert `Handler.registry` authority; positive/negative controls proving invalid tokens are still rejected after consolidation; coordinator approval before any edit.

---

## 8. Boundaries and dependencies

### What Agent 6 will not edit

During onboarding and S1-A, Agent 6 will not edit:

- `arion/**` (production code).
- `tests/**` (tests).
- `.github/**` (CI/workflows).
- `pyproject.toml`.
- `docs/adr/**` (ADRs).
- Shared architecture documentation.
- `main`, the frozen candidate `candidate/reliability-2026-12-05`, or any other agent's branch.

This submission adds only report/evidence files under `docs/agent_reports/cohort-2026-12/agent-6-2c36b931/`.

### Evidence needed from other roles

- **Agent 1 (Integration & work-tracking):** assignment/finding register status, duplicate-submission checks, and cross-domain dependency tracking.
- **Agent 2 (Architecture & dependency mapper):** package/module dependency confirmation for capability/authz boundaries and any responsibility concentration I may have missed.
- **Agent 3 (Runtime, orchestration & execution):** engine lifecycle, scheduler interaction, retry/verification/recovery flow evidence for approval/lock overlap.
- **Agent 4 (State, storage & persistence):** SQLite table/store authority, migration, and crash-consistency evidence for `ApprovalRequest`, `MutationLock`, and webhook secret persistence.
- **Agent 5 (Intelligence, cognition & learning):** planner/model-routing and memory/reflection provenance evidence for plan-validation and episode/reflection redaction overlap.
- **Agent 7 (Test, CI & reproducibility):** test-to-invariant mapping, false-green/false-skip audit, and exact-SHA reproducibility review (including the `tests/test_capabilities.py:53` false skip).
- **Agent 8 (ADR, documentation & implementation-drift):** ADR-to-code drift map, especially ADR-063 disposition and any obsolete/contradictory ADR claims.
- **Agent 9 (Product capability & user-workflow):** user-visible workflow impact assessment before any S1 consolidation is prioritized.
- **Agent 10 (Independent red-team & synthesis challenger):** falsification of Agent 6's highest-impact findings, especially R1/R2 controls and H1–H3 safety implications.

### Potential overlap areas

- Approval fingerprinting and lock canonicalization overlap with Agent 3 (orchestration) and Agent 4 (state/persistence).
- Plan validation and forbidden authority fields overlap with Agent 5 (intelligence) and Agent 8 (ADR drift).
- HTTP transport, webhook transport, and secret handling overlap with Agent 7 (test reproducibility) and Agent 10 (red-team falsification).
- Simplification hypotheses H1–H3 overlap with Agent 2 (dependency mapping) and Agent 8 (ADR/doc drift); no consolidation will be proposed as a deletion without cross-role evidence.

---

## 9. Next bounded task

**Smallest useful next step (read-only):** Produce an exact-SHA Agent 6 evidence matrix comparing `main@77dad38ed05e4992a471f86c205a626e96ab81a0` and frozen `candidate@5c505a413de867d485a53ad8d66da5bd097cb9c2` for the Agent 6 domain, with separate (non-pooled) local evidence for each SHA.

**Scope:**

- Source-diff inventory for `arion/capabilities/*`, `arion/orchestration/engine.py` fingerprint/lock paths, `arion/intelligence/plan_validator.py`, and `arion/observability/error_boundary.py` between `main@77dad38` and `candidate@5c505a4`.
- Separate focused local pytest/probe runs per SHA (never pooled), with command, environment, runtime, source SHA, exit code, collected/pass/fail/error/skip/xfail counts, and exact node IDs.
- Positive/negative controls for R1 (HTTP error-path leak) and R2 (multi-role binding) on each SHA.
- No production code, test, CI, ADR, or frozen-ref edits.

**Acceptance criteria:**

1. Evidence is stored under a new unique path `docs/agent_reports/cohort-2026-12/agent-6-2c36b931/<task-slug>/` (or another coordinator-approved unique path).
2. `main@77dad38` and `candidate@5c505a4` results are reported separately; no pooled counts.
3. Each run records command, environment, runtime, source SHA, exit code, and exact node IDs/counts.
4. R1 and R2 each have at least one positive control and one negative control per SHA, or are marked `INCONCLUSIVE` with the blocker stated.
5. The report explicitly states whether the frozen candidate changes R1/R2/R3 outcomes, without claiming release readiness.

---

## 10. Self-check

I explicitly state that I have **not** modified:

- Production code (`arion/**`).
- Tests (`tests/**`).
- CI (`.github/**`).
- ADRs (`docs/adr/**`).
- `pyproject.toml`.
- Shared architecture documentation.
- Frozen refs (`main`, `candidate/reliability-2026-12-05`) or any other agent's branch.

The only files added by this submission are the onboarding report and its supporting evidence logs under `docs/agent_reports/cohort-2026-12/agent-6-2c36b931/`:

- `onboarding.md`
- `attestation_env.txt`
- `local_pytest_agent6_domain_77dad38.log`
- `probes_and_controls_77dad38.log`

No production security change has been implemented. No deletion decision is made. No local test run is represented as CI. No results are pooled across SHAs or environments.
