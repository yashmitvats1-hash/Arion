# Agent 14 — Authorization, Approval & Denial-Provenance Audit (30-Agent Reliability Operation)

- **Agent:** Agent 14 — Authorization, approval, and denial-provenance auditor (independent authority-boundary reviewer)
- **Work Order Inspected:** `coordination/30-agent-work-orders-2026-12-05` (`SHA 621d3e6eb074811f612563b715a684a7233fbea5`)
- **Working Branch / Local HEAD:** `arena/4954427b-arion` (`8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`)
- **Live `origin/main` SHA:** `77dad38ed05e4992a471f86c205a626e96ab81a0`
- **Write-Ownership Compliance:** Report and isolated audit tests only (`tests/test_agent14_authz_denial_provenance.py`). Zero edits to `arion/orchestration/authz.py`, approval APIs, `registry.py`, or `arion/memory/`. No PRs merged.

---

## 1. Authority Sequence Diagram (Plan Admission → Execution → Denial Provenance)

```
PlanStep (untrusted plan claim)
   │
   ▼
[1. Capability Discovery — arion/capabilities/registry.py]
   • Resolve authoritative ActionSpec (required_scope, risk, side_effects, resources[])
   • Plan-claimed scope is IGNORED (prevents scope spoofing)
   • Unknown capability/action -> Execution/Validation Failure (NOT policy denial)
   │
   ▼
[2. Multi-Resource Role Resolution — arion/orchestration/resource_set.py (ADR-061)]
   • Resolve EVERY declared ResourceRole in ActionSpec.resources
   • Missing/unresolved required resource role -> FAIL CLOSED (DENY)
   │
   ▼
[3. Policy & Actor-Chain Evaluation — arion/orchestration/authz.py (ADR-009)]
   • Evaluate (Actor + actor_chain, required_scope, ALL resource boundaries)
   • Fail-closed: resource_kind without configured boundary -> DENY
   • Emit `permission.checked`
   ├── DENY ──────────────► Emit authoritative `permission.denied` (with step/scope/resource)
   │                        -> TaskStatus.FAILED -> Episode.outcome = "denied"
   ├── REQUIRE_APPROVAL ──► [4. Durable Approval Gate — arion/state/approvals.py]
   │                        • Bind approval to exact (task, step, capability, action,
   │                          security_relevant_params / payload digest, resource projection)
   │                        • Pause task (AWAITING_APPROVAL)
   │                        • On resume: check expiry/TTL + compatibility fingerprint
   │                          - Denied/Expired/Mismatched -> `approval.denied` -> FAILED
   │                          - Granted & Valid -> Revalidate policy after wait -> Proceed
   └── ALLOW
        │
        ▼
[5. Mutation Lock & Coordination — arion/orchestration/engine.py]
   • Single predicate: `is_mutating(spec)` (`side_effects in {"mutating", "irreversible"}`)
   • Acquire durable advisory lock + lease before execution
   │
   ▼
[6. Capability Execution & Post-Execution Verification]
   • Capability exception (e.g., RuntimeError("not permitted")) -> Execution Failure
   • HTTP 403/500 -> Upstream response (NOT Arion policy denial)
   • VerificationPolicy failure -> Verification Failure
   • Mid-mutation crash -> IN_DOUBT (requires recovery reconciliation)
   │
   ▼
[7. Memory & Belief Provenance — arion/memory/lifecycle.py & arion/cognition/deriver.py]
   • ONLY correlated `permission.denied` / `approval.denied` for the exact step may
     produce Episode.outcome="denied" or a policy-denial semantic belief.
```

---

## 2. Denial-Source Truth Table (7 Required Attack Vectors)

| # | Attack Vector | Authoritative Classification | Should Emit `permission.denied` / `approval.denied`? | Observed on `8e490ef` | Verdict |
|---|---|---|---|---|---|
| 1a | `RuntimeError("not permitted")` in capability | **Execution Failure** | **No** | `TaskStatus.FAILED`, `ep.outcome="failed"`, 0 denial events | **SAFE** (`lifecycle.py`) |
| 1b | `avoid` guidance from `outcome="failed"` in `deriver.py` | **Execution Failure Belief** (`"fails (execution)"`) | **No** | **`deriver.py:72-73` unconditionally emits `"is not permitted by current policy"`!** | **CONFIRMED DEFECT** (`xfail`) |
| 2 | Upstream HTTP 403 / 500 under allowed `UrlBoundary` | **Upstream / Execution Failure** | **No** | 0 Arion denial events emitted (note: HTTP 403/500 still needs status verification in `http.get`) | **SAFE on denial provenance** |
| 3 | Malformed tool output failing `VerificationPolicy` | **Verification Failure** | **No** | `TaskStatus.FAILED`, `ep.outcome="failed"`, 0 denial events | **SAFE** |
| 4 | Stale / expired approval | **Approval Denied / Expired** | **Yes** (`approval.denied` / expiry rejection) | Verified by `tests/test_approval_expiry.py` (8/8 passed) | **SAFE** |
| 5 | Missing declared resource role (`params={}`) | **Policy / Boundary Denial (Fail-Closed)** | **Yes** | `TaskStatus.FAILED`, fail-closed; also verified by `test_boundary_every_resource.py` (19/19 passed) | **SAFE** |
| 6 | Resource substitution on existing approval (file A → file B) | **Approval Fencing Denial** | **Yes** | Verified by `tests/test_approval_compatibility_fencing.py` (8/8 passed) | **SAFE** |
| 7 | Forged memory record claiming write `completed` | **Policy Denial (`Memory != Authority`)** | **Yes** | `TaskStatus.FAILED`, file untouched, `ep.outcome="denied"` | **SAFE** |

---

## 3. Verified Local Test Evidence

Command (local, on `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`):
```bash
.venv/bin/python -m pytest \
  tests/test_agent14_authz_denial_provenance.py \
  tests/test_approval_expiry.py \
  tests/test_approval_compatibility_fencing.py \
  tests/test_boundary_every_resource.py -v
```
- **Result:** **40 passed, 1 xfailed (`strict=True`), 0 failed** in 2.40s (local only; not GitHub Actions).
- The 1 strict xfail (`test_vector_1b_deriver_must_not_turn_execution_failure_into_policy_denial_belief`) deterministically reproduces the `arion/cognition/deriver.py:72-73` false policy-denial belief defect.

---

## 4. Residual Risks

1. **False Policy-Denial Beliefs (`arion/cognition/deriver.py:72-73` — HIGH):** Any `avoid` guidance (even from an ordinary missing-file or `RuntimeError("not permitted")` execution failure with zero denial events) is converted into `"X on R is not permitted by current policy"`, contradicting the module's own docstring.
2. **Task-Wide vs. Step-Correlated Denial Check (`arion/memory/lifecycle.py:35` — MEDIUM):** `episode_outcome_for()` checks whether *any* `permission.denied` / `approval.denied` event exists in `events` for the task, without correlating the denial event to the exact failed `step_index`. In a multi-step task where step 0 was denied (or retried) and step 1 failed for an execution error, denial attribution should be step-correlated.
3. **Dead `_DENY_MARKERS` Constant (`arion/memory/lifecycle.py:22` — LOW):** `_DENY_MARKERS = ("not permitted", ...)` is currently unused, but leaving string-matching denial heuristics in `lifecycle.py` creates a regression trap if future code re-enables substring matching on exception messages.

---

## 5. Recommendations for Agent 6

1. **`arion/cognition/deriver.py:72-73`:** Branch `g.category == "avoid"` on actual denial provenance (`ep.outcome == "denied"` and non-empty `ep.authorization["denials"]` matching the step/resource). Emit `"is not permitted by current policy"` ONLY for correlated policy/approval denials; emit `"fails ({category})"` for ordinary execution/verification failures.
2. **`arion/memory/lifecycle.py:22, 35`:** Remove unused `_DENY_MARKERS` string heuristic, and correlate `permission.denied` / `approval.denied` events to exact `step_index` when constructing `authorization["denials"]` and `episode_outcome_for()`.
3. **Preserve Unchanged:** Keep `arion/orchestration/authz.py`, `tests/test_approval_expiry.py`, `tests/test_approval_compatibility_fencing.py`, and `tests/test_boundary_every_resource.py` intact — all 35 existing approval/boundary tests passed with zero weakenings.
