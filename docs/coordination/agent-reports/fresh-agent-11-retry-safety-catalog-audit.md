# Fresh-11 — Retry-Safety and Capability-Catalog Declaration Audit

**Assignment:** Issue #77 §4, `Fresh-11 — Retry-safety and capability-catalog declaration audit`
**Coordinate with:** existing Agent 11 (resource compatibility, PR #56) and Agent 23 (crash/recovery, PR #35)
**Report owner:** Fresh-11 (PR #69, branch `arena/5cbf3b71-arion`). Report-only. **Do not merge.**
**Issued:** 2026-12-06
**Status of this deliverable:** declaration inventory + runtime reproducer + test-only proposal. **NOT** a candidate release verdict.

> **SUPERSEDED IN PART (2026-12-06T06:25Z).** Agent 1 designated the canonical validation pin
> `candidate/reliability-2026-12-05` = `5c505a413de867d485a53ad8d66da5bd097cb9c2`. §5's candidate column
> was labelled *non-canonical* and is now superseded by the canonical rerun in
> **`fresh-agent-11-canonical-pin-rerun.md`**. The baseline (`main` @ `77dad38`) results in this document
> still stand unchanged; the findings F11-1…F11-5 are re-scored there against the pin.

---

## 0. Executive summary

| Question from Issue #77 §4 | Answer |
|---|---|
| Is any **shipped** ActionSpec defaulted/omitted/None/string-valued on `retry_safe`, `idempotent`, `side_effects`, `reversible`? | **No.** All 8 shipped action specs declare all four explicitly with correctly typed values (verified at runtime, both trees). |
| Is the **declaration contract** safe against a malformed/omitted declaration? | **No on the baseline** (`main` @ `77dad38`). **Mostly yes on the PR #62 candidate tree** (`5c505a4`, non-canonical), with two residual gaps. |
| Can a bad declaration cause a **repeated real mutation**? | **Yes, reproduced on baseline**: `retry_safe="false"` (string) or an *omitted* `retry_safe` retries a mutating, non-idempotent append — file content went `"hello world"` → `"hello world world"` on the second attempt. |
| Do catalog fingerprints include all authorization/retry-relevant declarations? | **No.** The per-request authorization/approval fingerprint covers `risk` + `side_effects`, but **not** `retry_safe`, `idempotent` or `reversible` (same on both trees). The only catalog hash in the tree (`arion/resource/cache.py::catalog_fingerprint`, PR #56 branch, **not** in the candidate) is structural-only. |
| Candidate rerun | **BLOCKED** — Agent 1 has published no canonical branch/immutable SHA. All candidate figures below are labelled **baseline / interim / non-canonical**. |

**Recommendation to Agent 6 / Agent 1 (advisory only, no production edit made):** keep the candidate's `UNDECLARED` sentinel + `replay_declared` conjunction and the closed-taxonomy validation (they close the reproduction I built), and additionally (a) bind `retry_safe`/`idempotent`/`reversible` into the authorization fingerprint, and (b) expose `*_declared` provenance in `capabilities_summary()` so planners/CLI can tell a declaration from a default.

---

## 1. Exact SHAs

| Role | Ref | Commit SHA | Tree state |
|---|---|---|---|
| **Tested source (baseline)** | `main` | `77dad38ed05e4992a471f86c205a626e96ab81a0` | audited tree |
| **Tested source (inspection only, non-canonical)** | PR #62 head `arena/59278080-arion` | `5c505a413de867d485a53ad8d66da5bd097cb9c2` | extracted read-only to `/tmp`, not fetched into the branch |
| Report branch head (this report) | `arena/5cbf3b71-arion` | head commit that contains this file — `git rev-parse origin/arena/5cbf3b71-arion`; **audit/evidence commit** `a58f3374e20be73e017a34126fd07df7d303da35` (the commit that first added the report and all evidence) | report/evidence/tests only |
| PR base | `coordination/30-agent-work-orders-2026-12-05` | `a4e3fa4b8a6de86d5f56903e54281d2ca54950eb` | — |
| Coordinate: Agent 11 | PR #56 head `arena/9ec54f5d-arion` | `4d818da40532a7185e4e9c7f34d8797f71340a31` (OPEN) | `arion/resource/**` |
| Coordinate: Agent 23 | PR #35 head `arena/ef6bf8d5-arion` | `6d9020013b2027d0dea2734cc5870cd701072615` (OPEN) | crash/recovery validation |
| **Canonical candidate** | **NOT DESIGNATED** | — | `git ls-remote --heads origin candidate/reliability-2026-12-05` → empty (re-checked 2026-12-06T05:10Z) |

Verified: `git diff --stat 77dad38 416514a -- arion/ tests/ pyproject.toml docs/adr/` is **empty**. Blob identity for the four load-bearing files is identical on `main` and this branch:

```
arion/capabilities/registry.py  8c32920f8650e18a2f8e0d3756b581f644a99f79
arion/orchestration/engine.py   a888a3fd74e43fec24b30d20cbcad1d7d4debe4f
arion/orchestration/authz.py    55c3f56dbbf103412228757ca7853a3e5b189183
arion/state/models.py           a7866a9c25774fc36edb036ad66c10954f1318c8
```

Consequence: the baseline results in §5 are **reproducible against this report branch too**, without any checkout of `main`.

CI status: `gh run list` → **empty**. There is **no GitHub Actions run** for any SHA above. Everything in §5 is local pytest. **Local pytest is not CI.**

---

## 2. Files and paths inspected

Production (read-only, never modified):

| Path | What was audited |
|---|---|
| `arion/capabilities/registry.py` | `ActionSpec` dataclass + defaults (118–121 baseline; 175–216 candidate `UNDECLARED` sentinel), `validate_capability_declaration` (229 baseline; 399 candidate), `validate_action_declaration` (candidate only), `is_mutating` (396), `resolve_verification_policy` (405), `capabilities_summary`, `to_dict`, `replay_declared` (candidate) |
| `arion/capabilities/filesystem.py` | 2 specs (`read`, `list`) |
| `arion/capabilities/git.py` | 2 specs (`log`, `branches`) |
| `arion/capabilities/http.py` | 1 spec (`get`) |
| `arion/capabilities/write.py` | 1 mutating spec (`write`) |
| `arion/capabilities/append.py` | 1 mutating spec (`append`) |
| `arion/capabilities/search.py` | 1 spec (`search`) |
| `arion/orchestration/authz.py` | `AuthorizationRequest` defaults (112–113: `idempotent: bool = True`, `retry_safe: bool = True`), `decide()` inputs |
| `arion/orchestration/engine.py` | `_build_authz_request` (1375), `_authz_fingerprint_base` (4646), `_authz_fingerprint` (4667), `_legacy_authz_fingerprint`, `_fingerprint_matches`, `_execute_step` (4315), `_execute_with_retries` (4719), `_execute_attempts` (4828), retry/recovery gates 4816 / 4901 / 4923 / 4948 / 4960 / 4989 |
| `arion/state/models.py` | `PlanStep.attempts` (105), `max_attempts: int = 2` (106) |
| `arion/intelligence/plan_schema.py` | `FORBIDDEN_STEP_FIELDS` (must-not-be-model-set set) |
| `arion/intelligence/model_planner.py` | catalog handed to model: `registry.capabilities_summary()` |
| `arion/bootstrap.py` | 6 capability registrations (74–85) |
| `arion/resource/cache.py` (PR #56 branch only, **absent from candidate**) | `catalog_fingerprint` (228) |
| `docs/adr/ADR-010-execution-semantics.md` | "Retry safety is declared, not assumed"; engine retry rule |

Evidence/test files created by Fresh-11 (uniquely owned, see §3):

```
docs/coordination/agent-evidence/fresh-agent-11/audit_retry_safety.py
docs/coordination/agent-evidence/fresh-agent-11/audit-77dad38-output.txt
docs/coordination/agent-evidence/fresh-agent-11/audit-5c505a4-output-NONCANONICAL.txt
docs/coordination/agent-evidence/fresh-agent-11/pytest-baseline-77dad38-all.txt
docs/coordination/agent-evidence/fresh-agent-11/pytest-noncanonical-5c505a4-all.txt
docs/coordination/agent-evidence/fresh-agent-11/pytest-existing-control-77dad38.txt
docs/coordination/agent-evidence/fresh-agent-11/pytest-existing-semantics-77dad38.txt
docs/coordination/agent-evidence/fresh-agent-11/pytest-runtime-77dad38.txt
tests/independent/fresh-agent-11/test_retry_safety_declaration_audit.py
tests/independent/fresh-agent-11/test_retry_safety_runtime.py
```

---

## 3. Ownership and overlap boundary

| Party | Owes | Fresh-11 does **not** touch |
|---|---|---|
| **Agent 6** | sole production writer for the reliability candidate | no `arion/**` change; no fix proposed as a patch, only as a test + recommendation |
| **Agent 1** | integration lead; designates the canonical branch + immutable SHA | no branch creation, no merge/rebase, no candidate claim |
| **Existing Agent 11** (PR #56) | resource-governor compatibility; C-RG-1/2/3 gaps; owns `arion/resource/**` | no `arion/resource/**` audit beyond reading `catalog_fingerprint` for the fingerprint question; **`arion/resource/**` is explicitly OUT of the current candidate** (confirmed: `git ls-tree 5c505a4 | grep -c '^arion/resource/'` → `0`) |
| **Agent 23** (PR #35) | crash/recovery matrix (W0–W9), C08 subprocess tests, in-doubt/recovery semantics | no crash injection, no subprocess recovery tests, no `IN_DOUBT` block re-derivation — Fresh-11's runtime reproducer uses **in-process** capability failure (`CapabilityError`), not process death |
| **Agent 24 / 19 / 14** | memory, approval-boundary, approval-lifecycle | untouched |
| **Everyone** | `tests/independent/fresh-agent-11/**` and `docs/coordination/agent-evidence/fresh-agent-11/**` are Fresh-11's unique paths | no shared fixture, no `conftest.py`, no gate module, no CI file, no ADR modified |

`tests/independent/` did not exist before this work; the new directory is additive and collects **nothing** unless invoked explicitly (§5 commands). No shared test file was edited.

---

## 4. Declaration inventory (every registered ActionSpec)

Built at runtime from `build_engine(...)` on `main` @ `77dad38` (`audit-77dad38-output.txt` §A). All eight carry explicit, boolean-typed values.

| # | Capability.action | Scope | risk | side_effects | reversible | idempotent | retry_safe | `is_mutating` | default_verification | security_relevant_params |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | `filesystem.read.read` | `filesystem:read` | low | read_only | True | True | True | False | schema_keys(content) | — |
| 2 | `filesystem.read.list` | `filesystem:read` | low | read_only | True | True | True | False | non_empty | — |
| 3 | `filesystem.search.search` | `filesystem:read` | low | read_only | True | True | True | False | schema_keys(results,count) | — |
| 4 | `git.log.log` | `git:read` | low | read_only | True | True | True | False | schema_keys(commits) | — |
| 5 | `git.log.branches` | `git:read` | low | read_only | True | True | True | False | schema_keys(branches) | — |
| 6 | `http.get.get` | `http:get` | low | read_only | True | True | True | False | schema_keys(status,body) *(candidate: http_status_ok 200–299)* | — |
| 7 | `filesystem.write.write` | `filesystem:write` | high | mutating | False | False | False | **True** | write_verified | `overwrite` |
| 8 | `filesystem.append.append` | `filesystem:write` | high | mutating | False | False | False | **True** | append_verified | `create` |

**Consistency checks against ADR-010 and ADR-006**

- `retry_safe ⇒ idempotent` holds for all 8 (a retry-safe action is always declared idempotent here).
- `side_effects == "mutating" ⇒ reversible is False` holds for both mutating specs.
- Both mutating specs are non-retry-safe, which is the ADR-010 "attempt once, then require human/agent intervention" shape.
- **No** `none`/`irreversible` action is registered. `is_mutating()` covers `mutating` + `irreversible` — correct — but only `mutating` is exercised by the shipped catalog, so the `irreversible` branch has **no live coverage** in this catalog (NOT RUN at catalog level; see §7 T-13).

**Inventory verdict:** the shipped catalog is **clean**. The defects in §5 are in the *declaration contract and the decision paths*, not in the declarations that happen to ship today.

---

## 5. Cases: command, environment, exit code, counts

### 5.0 Environment (identical for every row)

| Item | Value |
|---|---|
| Runtime | CPython 3.11.2 (`GCC 12.2.0`), Linux 6.1.158+ x86_64 (`e2b` sandbox) |
| pytest | 9.2.0 (installed with `pip install --break-system-packages pytest`; `pyproject.toml` declares `dev = ["pytest>=8.0"]`) |
| Invocation | `python3 -m pytest ... -p no:cacheprovider -o addopts=""` (`-o addopts=""` overrides `addopts = "-q"` so per-node PASSED/FAILED lines are visible) |
| Tree guard | every test asserts `arion.__file__` is under the repository under test, and fails on a foreign/installed tree |
| Install mode | **not** installed: tests prepend the checkout to `sys.path` (editable-style). Not a wheel-install run. |
| CI | none. `gh run list` empty. |

### 5.1 Case matrix (baseline `main` @ `77dad38`)

Command `C1`:

```
python3 -m pytest tests/independent/fresh-agent-11 \
  -p no:cacheprovider -o addopts="" -v
```

exit code **1** — `7 failed, 6 passed in 0.45s` (`pytest-baseline-77dad38-all.txt`)

| ID | Case | Exact pytest node ID | Baseline | Candidate `5c505a4` (non-canonical) |
|---|---|---|---|:--|
| T-01 | Shipped catalog: all 8 specs explicit + typed + in closed taxonomies (count == 8) | `tests/independent/fresh-agent-11/test_retry_safety_declaration_audit.py::test_shipped_catalog_all_explicit_and_valid` | **PASS** | **PASS** |
| T-02 | Omitted `retry_safe`/`idempotent`/`reversible` on a bare `ActionSpec` must resolve fail-closed, not `True` | `...::test_minimal_actionspec_defaults_are_fail_closed` | **FAIL** (defaults `True`, captured: `retry_safe=True`) | **FAIL** (resolved value still `True`; provenance now recorded in `retry_safe_declared`) |
| T-03 | `retry_safe="false"` (string) refused at registration | `...::test_string_retry_safe_false_is_refused` | **FAIL** (registered silently) | **PASS** (`ActionDeclarationError`) |
| T-04 | `retry_safe=None` refused at registration | `...::test_none_retry_safe_is_refused` | **FAIL** (registered silently) | **PASS** (`ActionDeclarationError`) |
| T-05 | `side_effects="Mutating"` (case mismatch) refused | `...::test_case_mismatched_side_effects_is_refused` | **FAIL** (registered, `is_mutating=False` → no lock) | **PASS** (`ActionDeclarationError`) |
| T-06 | Authz fingerprint changes when `retry_safe` changes | `...::test_authz_fingerprint_sensitive_to_retry_safe` | **FAIL** (identical fingerprint) | **FAIL** (identical fingerprint) |
| T-07 | Authz fingerprint changes when `side_effects` changes (**positive control**) | `...::test_authz_fingerprint_sensitive_to_side_effects` | **PASS** | **PASS** |
| T-08 | `capabilities_summary()` exposes `retry_safe`/`idempotent`/`side_effects` (**positive control**) | `...::test_capabilities_summary_exposes_retry_fields` | **PASS** | **PASS** |
| T-09 | Model plan schema forbids model-set retry fields (**positive control**) | `...::test_plan_schema_forbids_model_setting_retry_fields` | **PASS** | **PASS** |
| T-10 | `PlanStep` retry loop bounded (`max_attempts == 2`, `attempts == 0`) (**positive control**) | `...::test_planstep_max_attempts_bounded` | **PASS** | **PASS** |
| R-01 | **Well-declared** mutating append: 1 attempt + recovery required (**positive control**) | `tests/independent/fresh-agent-11/test_retry_safety_runtime.py::test_control_well_declared_mutation_is_attempted_once_with_recovery` | **PASS** | **PASS** |
| R-02 | `retry_safe="false"` mutating append retried repeatedly (integrity) | `...::test_string_retry_safe_false_causes_retry_of_mutation` | **FAIL** — `attempted 2x`, `notes.txt='hello world world'` | **FAIL** — blocked by registration refusal (§6.3), so the retry never runs: *safer, not fixed* |
| R-03 | **Omitted** `retry_safe` on a mutating append retried repeatedly | `...::test_omitted_retry_safe_on_mutation_causes_retry` | **FAIL** — `attempted 2x`, `notes.txt='hello world world'` | **FAIL** — `attempted 2x`, `notes.txt='hello world world'` |

Candidate command (`C1C`, identical flags, run in `/tmp/cand59278080` = `git archive 5c505a4`):
exit code **1** — `4 failed, 9 passed in 0.39s` (`pytest-noncanonical-5c505a4-all.txt`).
**These candidate numbers are baseline/interim/non-canonical and must never be pooled with the baseline numbers** (Issue #77 §3.6).

### 5.2 Independent audit script (not pytest)

`python3 docs/coordination/agent-evidence/fresh-agent-11/audit_retry_safety.py`

| Tree | exit | Evidence file |
|---|---|---|
| `77dad38` | 0 | `audit-77dad38-output.txt` |
| `5c505a4` (non-canonical; script adapted only for its own path depth) | 0 | `audit-5c505a4-output-NONCANONICAL.txt` |

Key captured facts:

- **Baseline §B:** `retry_safe` `"yes"` / `"false"` / `None` / `1`, `side_effects` `"Mutating"` / `"mutating "` / `None`, `idempotent` `"yes"`, `risk` `"critical"` — **all 9 malformed declarations REGISTERED with no error**, and `is_mutating` returned `False` for every mis-cased/unknown `side_effects`.
- **Candidate §B:** **all 9 REFUSED** with `ActionDeclarationError` naming the offending value.
- **Both §C:** `bool("false") is True` ⇒ the engine's `if not spec.retry_safe` gates read a non-bool as *retry-safe*.
- **Both §D:** authorization fingerprint keys on baseline = `action, capability, resource, resource_fingerprint, resource_kind, resource_redacted, risk, scope, security_relevant_params, side_effects`; candidate adds `params_digest`. `retry_safe` identity change ⇒ **fingerprint unchanged on both**. `side_effects` change ⇒ fingerprint changes on both.
- **Both §E:** `capabilities_summary()` **does** carry all retry fields (candidate adds `trusted_verification`) — the planning catalog is not lossy; the *approval* fingerprint is.
- **Both §F:** hand-built `AuthorizationRequest` still defaults `retry_safe=True`, `idempotent=True`, `side_effects="read_only"`, `risk="low"`.

### 5.3 Existing-test positive controls (baseline, no new assertions)

| Command | Result | Evidence |
|---|---|---|
| `python3 -m pytest tests/test_authz.py tests/test_authz_resource_set.py tests/test_capability_declaration_contract.py tests/test_resource_declaration.py tests/test_api_authz_unification.py -p no:cacheprovider` | exit 0 — **116 passed in 10.89s** | `pytest-existing-control-77dad38.txt` |
| `python3 -m pytest tests/test_semantics.py tests/test_capabilities.py tests/test_write_capability.py tests/test_append_capability.py -p no:cacheprovider -o addopts=""` | exit 0 — **34 passed, 1 skipped in 0.28s** | `pytest-existing-semantics-77dad38.txt` |
| `python3 -m pytest "tests/test_append_execution.py::test_append_failure_recovery_required_restart_no_retry" -p no:cacheprovider -o addopts="" -v` | exit 0 — **1 passed in 0.13s** | inline |

The single skip is `tests/test_capabilities.py::test_escape_via_symlink_blocked` (SKIPPED) — the known false-symlink-skip class (Agent 19 F19-10 / Fresh-07). **A skip is not a pass.**

These controls show the repo's own declaration/retry suites are green on the baseline, i.e. the gaps in §5.1 are **uncovered** by shipped tests, not a broken checkout.

---

## 6. Findings

### 6.1 F11-1 (HIGH, baseline) — permissive defaults: an omitted declaration means "safe"

`arion/capabilities/registry.py:118–121` (`main@77dad38`):

```python
side_effects: str = "read_only"
reversible: bool = True
idempotent: bool = True
retry_safe: bool = True
```

An author who simply forgets `retry_safe=False` on a mutation gets a retry-safe action. This directly contradicts ADR-010 ("Retry safety is **declared**, not assumed") and Issue #45 D-12 / Issue #77 §3.8 ("Unknown retry-safety metadata stays UNKNOWN/unsafe"). `arion/orchestration/authz.py:112–113` repeats the same permissive defaults for hand-constructed requests.

Impact: **proved**, not theoretical — R-03 retried a real append and duplicated the file content.

### 6.2 F11-2 (HIGH, baseline) — registration does not type- or vocabulary-check retry metadata

`validate_capability_declaration` (`registry.py:229` on `77dad38`) checks name, description, `execute`, non-empty `actions`, per-action `ActionSpec`/`name`/duplicate/`required_scope`. It **never** inspects `retry_safe`, `idempotent`, `side_effects`, `reversible` or `risk` values. A `None` or string declaration therefore passes registration and is then read by truthiness at six engine gates (`engine.py:4816, 4901, 4923, 4948, 4960, 4989`).

Impact: `retry_safe="false"` means **retry** (`bool("false") is True`), and `side_effects="Mutating"` means `is_mutating() is False` — the mutation skips the lock, the FIFO waiter, the post-wait re-auth, `mutation.attempted`, and the durable recovery record. R-02 shows the retry consequence end-to-end.

### 6.3 F11-3 (MEDIUM, both trees) — the approval fingerprint does not bind retry/idempotency metadata

`_authz_fingerprint_base` (`engine.py:4646`) hashes `capability, action, scope, risk, side_effects, resource_kind, security_relevant_params (+ resource presentation, + candidate's params_digest)`. `retry_safe`, `idempotent`, `reversible` are **absent**. Proven by T-06 on both trees.

Consequence: an approval granted while an action was declared `retry_safe=True` still matches after the declaration is tightened to `False` (or vice versa), and `_fingerprint_matches` accepts it. `side_effects` **is** bound (T-07 PASS), so the taxonomy drift that matters most for the mutation lock is covered; the retry dimension is not. This is the same class as existing Agent 11 gap **C-RG-3** but located in the *live* authorization path, not only in the deferred `arion/resource/cache.py::catalog_fingerprint`.

### 6.4 F11-4 (MEDIUM, deferred code) — the only catalog hash is structural-only

`arion/resource/cache.py::catalog_fingerprint` (PR #56 branch `4d818da`, **not**) is `sha256(name + action:param_keys)`. It omits `required_scope`, `risk`, `side_effects`, `default_verification`, `retry_safe`, `idempotent`, `reversible` — so two catalogs differing only in authorization/retry semantics hash identically and would share cached plans.

Status: **NOT REPRODUCED in the candidate** because `arion/resource/**` is absent from `5c505a4` (`git ls-tree` → 0 files) and from `main`. It remains a **pre-condition** for wiring PR #56 into any candidate (Issue #77 §3.3 / existing Agent 11 C-RG-3). Fresh-11 did not implement or "fix" it.

### 6.5 F11-5 (resolved on candidate, residual on baseline) — missing vs. explicit-unsafe is indistinguishable

Candidate `5c505a4` adds a sentinel (`UNDECLARED`) plus `side_effects_declared` / `idempotent_declared` / `retry_safe_declared`, and `replay_declared` = all three declared **and** permissive. That is the right shape: an interrupted attempt is fenced unless replay is *declared*. Two residuals:

1. `to_dict()` / `capabilities_summary()` on the candidate expose the resolved value but **not** the `*_declared` flags, so the model planner and `arion capabilities` still cannot distinguish "declared read-only" from "defaulted read-only". (See §8 recommendation R2 — advisory, not applied.)
2. The **resolved** value is still the permissive one (T-02 FAIL on both trees), so any *new* reader that forgets to consult `replay_declared`/`*_declared` inherits `True`. A fail-closed *resolved* value would make the safe behavior the default rather than a discipline.

---

## 7. Test/reproducer proposal against the candidate

`tests/independent/fresh-agent-11/` is the deliverable. It is **test-only**, uses no shared fixture, no `conftest.py`, and no network. Both files carry a tree-attestation assert so a foreign/installed `arion` cannot produce a false green.

| Case | Intent | Baseline | Candidate (non-canonical) | Gate it would protect |
|---|---|---|---|---|
| T-01 | shipped catalog completeness | PASS | PASS | catalog drift |
| T-02 | fail-closed defaults | FAIL | FAIL | ADR-010 "declared not assumed" |
| T-03 | string `retry_safe` refused | FAIL | PASS | registration contract |
| T-04 | `None` `retry_safe` refused | FAIL | PASS | registration contract |
| T-05 | mis-cased `side_effects` refused | FAIL | PASS | mutation-lock bypass |
| T-06 | fingerprint binds `retry_safe` | FAIL | FAIL | stale approval after metadata change |
| T-07 | fingerprint binds `side_effects` | PASS | PASS | positive control |
| T-08 | catalog exposes retry fields | PASS | PASS | planner/CLI visibility |
| T-09 | model cannot set retry fields | PASS | PASS | plan forgery |
| T-10 | retry loop bounded | PASS | PASS | unbounded attempts |
| R-01 | correct declaration ⇒ 1 attempt + recovery | PASS | PASS | positive control |
| R-02 | string declaration cannot retry a mutation | FAIL | FAIL* | duplicate effect |
| R-03 | omitted declaration cannot retry a mutation | FAIL | FAIL | duplicate effect |

\* R-02 on the candidate fails **for a good reason**: registration now refuses the malformed declaration, so the assertion `cap.calls == 1` never becomes true and pytest reports the setup error as a failure. The candidate is safer here, but the test as written does not credit it — see limitations L-3.

**Proposed dispositions for Agent 6 (advisory only):**

1. Adopt T-03/T-04/T-05 style refusals (candidate already does).
2. Make the resolved value fail-closed (`retry_safe=False`, `idempotent=False`) unless declared, or keep permissive resolution **and** assert that every reader path consults `*_declared` (then T-02 becomes the enforcement test).
3. Add `retry_safe`/`idempotent`/`reversible` to the authorization fingerprint base so T-06 goes green.
4. Expose `retry_safe_declared` / `idempotent_declared` / `side_effects_declared` in `to_dict()`.

**Nothing above is a production change by Fresh-11.** No patch to `arion/**` is proposed for direct application; Agent 6 owns implementation.

---

## 8. Limitations and blockers

**L-1 — No canonical candidate (blocking the assignment's "against the candidate" leg).** Agent 1 has not designated one canonical remote branch + immutable SHA. `candidate/reliability-2026-12-05` is absent (re-checked 2026-12-06T05:10:46Z, `git ls-remote` empty). Every `5c505a4` figure above is **baseline / interim / non-canonical** and does not describe the release candidate. **Candidate rerun: NOT RUN — blocked.**

**L-2 — PR #63 tree unavailable.** `15a3dd0f2ea6c25288635bbdee08b47f3f089f09` (Agent 1 addendum) is not fetchable from `origin` (only `arena/59278080-arion` carries `5c505a4`), so the 11-file conflict matrix could not be re-derived here. Agent 1 / Fresh-10 own that.

**L-3 — Two R-cases fail on the candidate for a "safe" reason.** R-02's harness assumes the malformed declaration reaches execution. On the candidate it is refused at registration, so the test fails on setup rather than proving the retry is blocked. A future revision should assert `pytest.raises(ActionDeclarationError)` on the candidate *and* the no-retry behavior on the baseline, split into two node IDs, so a strict improvement does not read as a regression. Documented rather than silently rewritten to keep the baseline evidence comparable.

**L-4 — Editable-style, not wheel.** Tests prepend the checkout to `sys.path`; no clean-wheel run, no `PYTHONPATH` variation. Fresh-07 owns the hermetic-environment matrix; no claim here about install-mode sensitivity.

**L-5 — In-process only.** The runtime reproducer fails the capability in-process (`CapabilityError`); it does **not** kill the process. Crash/restart replay (`replay_declared`, `IN_DOUBT`, recovery fencing) is Agent 23's matrix (PR #35) and was read, not re-derived.

**L-6 — Not CI.** pytest 9.2.0 local, single platform, single interpreter. `gh run list` empty. Counts in §5 must not be quoted as CI evidence.

**L-7 — `irreversible` / `none` branches.** No shipped spec uses them; T-01 only asserts the *declared* value is in the closed taxonomy. Runtime behavior for `side_effects="irreversible"` (`is_mutating` True, but verification/recovery paths) is **NOT RUN**.

**L-8 — Agent 23 coordination is read-only.** No shared channel existed with PR #35 beyond reading its report; Fresh-11's overlap boundary is "no crash tests, no `IN_DOUBT` re-derivation". Recorded in PR #69 conversation.

---

## 9. Explicit statement

**No production code was changed.** No file under `arion/`, `tests/` (other than the new `tests/independent/fresh-agent-11/`), `.github/`, `docs/adr/`, or any other agent's paths was modified. No shared fixture, `conftest.py`, gate module, manifest or CI workflow was edited. No branch was created, no merge/rebase/force-push occurred, no `arion/resource/**` work was done, and no candidate or release claim is made. `git diff --stat 77dad38 416514a -- arion/ tests/ pyproject.toml docs/adr/` is empty (verified §1); every file added by this work is listed in §2.

---

## 10. SHA pin for this report

| Artifact | SHA-256 |
|---|---|
| `tests/independent/fresh-agent-11/test_retry_safety_declaration_audit.py` | `ad10b6e2de235d32c8aafe5bb9a2075433149639b86d16c2c63368435f95f7c0` |
| `tests/independent/fresh-agent-11/test_retry_safety_runtime.py` | `64ebef846526ec01e6411a4f28e22e170a210ec125d554d8370c4fe2ee7a711c` |
| `docs/coordination/agent-evidence/fresh-agent-11/audit_retry_safety.py` | `b1b661fbb7379c1a3e75ed3770a7393f91642ee4ad419ef5d9d93807a50fa778` |
| `docs/coordination/agent-evidence/fresh-agent-11/audit-77dad38-output.txt` | `01c2283e60beeba9a481fbfb09ade3c544d4be3a8f55c256cdb1229e7f91a8dc` |
| `docs/coordination/agent-evidence/fresh-agent-11/pytest-baseline-77dad38-all.txt` | `4f4c70e414064c6fcde0f574e5a8e2f21043cb5c161299fc44c11fc3375f543a` |
| `docs/coordination/agent-evidence/fresh-agent-11/pytest-noncanonical-5c505a4-all.txt` | `1a75ffa8aa83d3a521bbb3392d12c75f11ebc222721b298ffde6cf8d4576f0fb` |
| `docs/coordination/agent-evidence/fresh-agent-11/pytest-existing-control-77dad38.txt` | `542406277ea93e699823d7a930eeb53178b47308c7f85a54664aa2f98476619e` |
| `docs/coordination/agent-evidence/fresh-agent-11/pytest-existing-semantics-77dad38.txt` | `bf06d4b252ca78ca74e375d64bcb56f22f33e5fadbb1edbec3b63595436311ad` |
| `docs/coordination/agent-evidence/fresh-agent-11/pytest-runtime-77dad38.txt` | `c14593b92472e916bb685a28d8251414ae2826b7551124ea0679184e3ea7dfa1` |
| `docs/coordination/agent-evidence/fresh-agent-11/audit-5c505a4-output-NONCANONICAL.txt` | `4a4a17b6ba381a7be554441625ddd3c1f4ecd85480a393467d7ae3b2ae545aae` |
| **Audit/evidence commit (stable pin for the results above)** | `a58f3374e20be73e017a34126fd07df7d303da35` |
| Report-pin commits | docs-only follow-ups on `arena/5cbf3b71-arion` (later commits change no evidence byte; verify with `git diff --stat a58f337 HEAD -- docs/coordination/agent-evidence tests` — empty) |

**Pin-churn note:** a report cannot contain its own commit SHA. The stable, checkable pin is therefore the **audit/evidence commit** `a58f337…`; every later commit on this branch is docs-only, and `git diff --stat a58f3374e20be73e017a34126fd07df7d303da35 HEAD -- docs/coordination/agent-evidence tests/independent` is empty. The branch head is reported separately (PR #69).

## 11. Publication record and exact permission errors

| Action | Target | Result |
|---|---|---|
| Push report/evidence/tests (audit commit `a58f337…`, docs-only pins after) | `origin/arena/5cbf3b71-arion` | **pushed**; PR #69 head advanced, PR remains **OPEN / unmerged**, base `coordination/30-agent-work-orders-2026-12-05` |
| Publish full follow-on summary | PR #69 conversation | **success** — https://github.com/yashmitvats1-hash/Arion/pull/69#issuecomment-7452089248 |
| Post assignment-registry entry | Issue **#77** comment | **BLOCKED** — `gh issue comment 77` returned `Message: Resource not accessible by integration, Locations: [{Line:1 Column:49}]` (2026-12-06) |
| Post onboarding-registry entry | Issue **#64** comment | **BLOCKED** — same error (`Resource not accessible by integration`), recorded in `fresh-agent-11-onboarding.md` §5 |

Per Issue #77 §3.9, the blocked issue-comment content is published in full in the PR #69 conversation instead. No other channel (chat, external site, repo owner) was used as a relay.

**Final state of this deliverable:** report + evidence + test-only proposal published, PR open and unmerged, no production change, candidate rerun **NOT RUN** pending Agent 1's canonical branch + immutable SHA.
