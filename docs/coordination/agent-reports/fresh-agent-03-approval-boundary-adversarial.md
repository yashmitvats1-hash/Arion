# Fresh-03 — Approval-boundary adversarial validation (Issue #77 §4)

> **LATEST (Round 6 / Issue #79, 2026-12-07):** see [`fresh-agent-03-round6-issue79-http-and-working-sha.md`](./fresh-agent-03-round6-issue79-http-and-working-sha.md) — **43-case** strict-superset gate (adds `s11` nested wrapped `URLError`→`OSError` userinfo/IPv6/multi-URL + diagnostic-preservation checks). Unpooled pre-freeze working-SHA results: frozen `5c505a41` **16P/27F**; true descendant `81c013cc` **17P/26F** (`v02` PASS); diverged `eebcb07` **24P/19F** (Fresh-03 HTTP **9/9 PASS**, `v02` regressed); ephemeral `81c013cc` + Agent 22 patch `592d3510…` **25P/18F** with **46/46 combined HTTP gates** (Fresh-03 9 + Agent 18 15 + Agent 22 22) and **495/495** shipped approval/consumer tests PASS. Phase C (new frozen candidate SHA): **NOT RUN — none designated**. Verdict: **HOLD / NOT READY**.
>
> **Prior (Round 5 / Issue #78 Phase A):** [`fresh-agent-03-round5-phase-a-triage.md`](./fresh-agent-03-round5-phase-a-triage.md) — 41-case gate on frozen `5c505a41` (**16 PASS / 25 FAIL**), peer reconciliations (Agents 18/22/19/14/6, Fresh-11/12), minimal acceptance criteria, and unfrozen Phase-B feedback on Agent 6's `3fd5c037`.
>
> **ROUND-3 ADDENDUM PRESENT (2026-12-06, §12 below) — SUPERSEDES THE "NO CANONICAL REF" BLOCKER IN §§0–11.**
> Sections 0–11 are preserved as the Round-2 historical record (validated before a canonical remote ref existed; report commit `bb9d3401811b5df1c7e9f8f17a174ad223f666ef`).
> At `2026-12-06T06:07:36Z` Fresh-03 fetched and verified the coordinator's shared validation baseline **`candidate/reliability-2026-12-05` @ `5c505a413de867d485a53ad8d66da5bd097cb9c2`** (Issue #61 `#7452665606`, Issue #77 `#7452666731`).
> **See §12 for the authoritative Round-3 results on `5c505a41`:** 38-case strict-superset run → **16 PASS / 22 FAIL** (all 34 original node verdicts unchanged: 15 PASS / 19 FAIL, plus 3 new HTTP credential-leak FAILs and 1 HTTP 200-OK control PASS); unmodified shipped control → **171 PASS / 0 FAIL** (14 shipped test files); release state remains **HOLD / NOT READY**. Counts across SHAs and runs are **never pooled**.

---

## 0. Identity, pins and status *(Round 2 — historical record, pre-`5c505a41`)*

| Field | Value |
| --- | --- |
| Agent identity | **Fresh-03** (registered in Issue #77 §2 → PR #74). Fresh-03 is **not** Agent 3 and inherits no Agent 1–30 authority. |
| Assignment | Issue #77 §4 — *Approval-boundary adversarial validation* (mirrored on PR #74 comment `#7451760435`). |
| Branch / PR | `arena/4d945d75-arion` → [PR #74](https://github.com/yashmitvats1-hash/Arion/pull/74), base `coordination/30-agent-work-orders-2026-12-05` @ `a4e3fa4b8a6de86d5f56903e54281d2ca54950eb`. PR stays **open, draft, unmerged**. |
| Prior PR #74 head (onboarding) | `6cc6e056b5f6a6565ea6f04de78b6c6d300d82f1` (Issue #64 report commit `0bf576c85355b14291ab6ccfd0ec44c2b4abba62`). |
| Report commit SHA | The normal (non-force-pushed) commit on `arena/4d945d75-arion` that adds this file; pinned verbatim in the PR #74 follow-on registry comment and in `docs/coordination/agent-evidence/fresh-agent-03/submission-record.md` (a file cannot contain its own commit ID). |
| Test module | `tests/independent/fresh-03/test_approval_boundary_adversarial.py` — git blob **`b9f3aea75ede490159b919ab1023607a291032c7`** (identical across all four runs). |
| Isolated runner | `docs/coordination/agent-evidence/fresh-agent-03/run_isolated_validation.py` — git blob **`f3ad47db8a2f7389912f0704ea6daf9539c0bf05`**. |
| Scope/approach & interim blocker note | Published **before** test authoring on PR #74: [`#issuecomment-7452149755`](https://github.com/yashmitvats1-hash/Arion/pull/74#issuecomment-7452149755) (2026-12-06T05:16:21Z). |
| Live refs at final validation | Re-fetched `2026-12-06T05:38:36Z`: `origin/main` = `77dad38ed05e4992a471f86c205a626e96ab81a0`; `candidate/*` / `canonical/*` / `integration/*` heads = **0**; GitHub Actions `total_count` = **0** (`round2-live-ref-check.txt`). |
| Canonical candidate validation | **NOT RUN — BLOCKED by missing canonical remote ref** (Agent 1 has not confirmed a canonical remote branch + immutable SHA). |
| Classification of every run below | **baseline / interim / non-canonical — LOCAL pytest, NOT GitHub Actions CI.** Counts are reported per SHA and **never pooled**. |
| Production code changed | **NONE.** Zero edits to `arion/**`, existing `tests/**`, `conftest.py`, shared fixtures/gates, `.github/**`, `docs/adr/**`, branch protection, or any other agent's files/branches. |
| Release state | **HOLD / NOT READY** (unchanged). |

---

## 1. Executive summary of findings

Thirty-four (34) uniquely owned ordinary pytest cases (0 skips, 0 xfails) were authored and executed in isolated `git archive` exports of four pinned non-canonical SHAs. Every exported `arion/` blob was verified against `git ls-tree -r <sha> arion` and `arion.__file__` was attested inside the child process before pytest ran.

**What is independently confirmed working:**
- On **PR #54 (`3f4c711377d9`)**, the non-canonical F07b shim **passes all 19 Fresh-03 resource-set, content, redacted-URL-binding, summary-order, optional-step and legacy-primary-only cases** (`r01`–`r07`, `c01`–`c03`, `s01`, `o01`–`o02`, `l01`–`l09`): ordered role identity/order/kind binding, duplicate-value role reordering, param↔role promotion/demotion, and the §5.2.3 1-role-accept / multi-role-reject legacy rule all behave as specified on that SHA.
- On **PR #30 base content (`97d94d2cc78e`)** and **PR #62 (`8ba63203e23c`)**, F07's `params_digest` blocks *value* changes to non-primary roles, as-declared spelling changes, redacted-URL query/fragment changes, and multi-role content swaps (`c01`–`c03`, and the requeue half of `r07`) **provided the `ActionSpec` role declaration does not change between approval and resume**.

**New defects reproduced (all ordinary FAILs, none xfailed):**

| ID | Severity | Finding | Node IDs | `main` `77dad38` | PR #30 `97d94d2` | PR #62 `8ba63203` | PR #54 `3f4c711` |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **F03-01** | **HIGH** (credential persistence) | **Non-primary URL userinfo password persists on policy denial.** `present_resource_reason` scrubs only the primary resource. A denied non-primary `https://USER:PW@allowed.example/x` writes `USER:PW` verbatim into `step.error`/`task.error` (`tasks.snapshot.error`; checkpoint *error* fields stay clean, while checkpoint `step.params` retains the exact execution identifier per ADR-037), `audit_events.detail` (3 rows), JSONL (`permission.checked`, `permission.denied`, `task.failed`), `scheduler_work.error`, `scheduler_events.reason`/`.detail`, `episodic_memories.failures` + `.authorization`, and `reflections.what_failed`. Primary-role control `s05` passes on all 4 SHAs. | `s04`, `s06` | FAIL | FAIL | FAIL | FAIL |
| **F03-02** | **HIGH** (stale approval under weakened postcondition / safety) | **Registry verification & safety metadata changes do not invalidate approval.** Weakening `default_verification` (+ trust) from `write_verified` to `non_empty` after approval lets a wrong-size result (`size=999`) execute and reach `COMPLETED` (`v01`). Withdrawing `retry_safe`/`idempotent`/`reversible` after approval still reuses approval (`v02`). Withdrawing `trusted_verification` on PR #62 still dispatches the capability under stale approval before marking it unverifiable (`v05`). | `v01`, `v02`, `v05` | FAIL* | FAIL* | FAIL | FAIL* |
| **F03-03** | **HIGH** (approval-scope escape on PR #30 base & PR #62) | **Role-topology drift with identical `params` and primary value reuses approval.** Non-primary role reordering (`r01`), duplicate-value role reordering `source=a,dest=a` under `[dest,source]` (`r02`), promoting an already-present plain param `dest=secrets.txt` to a resource role (`r03` → overwrites `secrets.txt`), role demotion (`r04`), non-primary kind change where both boundaries allow (`r05`), and multi-role primary-only legacy records (`l04`, `l05`, `l06`, `l09`) all execute under stale approval when ordered `resources` is absent from the fingerprint. `params_digest` cannot see any of these because `params` are byte-identical. | `r01`–`r05`, `l04`–`l06`, `l09` | FAIL | FAIL | FAIL | PASS |
| **F03-04** | **MED-HIGH** (operator deception) | **Summary truncation & delimiter spoofing.** With 4×~90-char paths, PR #54's `summary[:300]` slices mid-path (`…audit=ddddd`), silently dropping `backup` and the entire `(scope=…, risk=…)` trailer with no ellipsis (`s02`). A valid POSIX filename `"ok.txt, dest=safe.txt) (scope=none, risk=low) (" + "A"*195` pushes the real `dest=secrets.txt` and authoritative scope/risk past char 300 on PR #54 while displaying forged fields; unquoted interpolation also injects duplicate `(scope=`/`risk=` fields (`s03`). | `s01`, `s02`, `s03`, `r07` (summary half) | FAIL | FAIL | FAIL | `s02`/`s03` FAIL |
| **F03-05** | **MED / ruling needed** | **Cross-principal / cross-delegate approval inheritance.** `requester_actor` / `actor_chain` are shown on the queue row but neither bound in the fingerprint nor checked at resume. An approval requested by `user:alice → agent:trusted` is reused by an engine resumed as `user:alice → agent:untrusted` when both pass live policy (`allowed_agents={"user:alice"}`). With default `allowed_agents=None`, any actor opening the DB inherits it. | `v04` | FAIL | FAIL | FAIL | FAIL |
| **F03-06** | **Schema gap on older trees** | Persisted `PlanStep.required=False` absent on `main` / PR #30 (`o02`); `ActionSpec.trusted_verification` absent on `main` / PR #30 / PR #54 (`v05` reports field absent; PR #62 has the field and fails on actual stale dispatch). | `o02`, `v05` | FAIL (absent) | FAIL (absent) | `o02` PASS | `v05` absent |

`*` On `main`, PR #30 and PR #54, `v05` fails at the explicit precondition `ActionSpec.trusted_verification field absent on this SHA`; `v01` and `v02` fail on actual stale-approval dispatch on all four SHAs.

---

## 2. Review of Agent 1's content-digest decision (Appendix E §5.2)

Source reviewed: `docs/coordination/agent-reports/agent-01-appendix-e-addendum-issue61-2026-12-05.md` @ `15a3dd0f2ea6c25288635bbdee08b47f3f089f09` (§5.1, §5.2, §3.1–§3.2, §3.6, E-3/E-5/E-13).

### 2.1 Where §5.2 is right — and where its scope claim needs one qualification

Agent 1 measured that PR #30 (`97d94d2`) already blocks `dest=A → dest=B` on a static 2-role action because `_params_digest` hashes all of `request.params`, and `ResourceRole.param` is `self.role` (`registry.py:52-55`). Fresh-03's `c02`, `c03` and the requeue half of `r07` **confirm** this for static declarations.

However, the sentence *"On the PR #30 base the escape is already closed by F07's complete-payload digest, because every declared role's value is a parameter"* holds **only for value substitution under an unchanged `ActionSpec.resources`**. Fresh-03's `r01`–`r05` and `l04`–`l09` demonstrate eight concrete cases on `97d94d2` and `8ba63203` where `params` (and therefore `params_digest`) are **byte-identical**, the primary presentation is **identical**, and the old approval still executes:
- `r02` is the minimal proof: `{"source": "a.txt", "dest": "a.txt"}` under `[source, dest]` vs `[dest, source]`. Primary display `"a.txt"`, primary `resource_fingerprint`, and `params_digest` are all identical; only ordered role identity differs.
- `r03` is the highest-impact proof: an operator approves a 1-role action whose plain param `dest="secrets.txt"` was never boundary-checked or displayed as a resource; on restart the spec promotes `dest` to a `ResourceRole`, and PR #30/PR #62 execute the write to `secrets.txt` under the old approval.

**Conclusion:** §5.2.1 (ordered `{role, resource_kind, **present_resource(kind, value).metadata()}` in the fingerprint) is **mandatory**, not merely additive display metadata. PR #54's ordered role list passes every one of these cases.

### 2.2 Contract reconciliation: F07/F07b reverses three ADR statements that are still unamended

| Authority | What the text on the reviewed trees still says | What F07 / §5.2 now requires | Required disposition (owner: Agent 1 / Agent 6; Fresh-09 ledger cross-ref) |
| --- | --- | --- | --- |
| **ADR-019 Phase D** (`docs/adr/ADR-019-write-capability-and-approval-expiry.md`) | *"Operational parameters — most importantly the **content payload** — are deliberately NOT fingerprinted: changing the content of an approved write does not require a fresh approval."* | Changing `content` **must** force a fresh approval (`c01`; PR #30's updated `test_write_authorization.py`). | Explicitly superseded by F07. Note: PR #30's ADR-019 diff adds only the F06 staging amendment; Phase D was **not** amended on `97d94d2`. |
| **ADR-018 Phase D** (`docs/adr/ADR-018-approval-queue-and-url-boundary.md`) | *"Operational parameters (limits, formatting, verification args) are NOT fingerprinted unless declared — avoiding unnecessary incompatibility."* | **All** JSON-encodable params are bound via `params_digest`; `security_relevant_params` declaration order is not, but its set is (`p02`, `v03`). | Explicitly superseded by F07; must be named in candidate ADR-072 (or an F07/F07b amendment). |
| **`ActionSpec.security_relevant_params` docstring** (`arion/capabilities/registry.py:106-110` on `main`) | *"Operational params ... are NOT fingerprinted unless declared here."* | Full-payload digest binds undeclared params too. | Update docstring on candidate so capability authors do not rely on the pre-F07 rule. |
| **ADR-037 §3** (`docs/adr/ADR-037-resource-presentation-boundary.md`) | Accepts legacy exact-resource fingerprints *"without ... weaker stale-approval detection"*. | Exact-resource legacy shape is accepted **only** for 1-role live requests **with** matching `params_digest`; pre-F07 (no digest) is rejected even on 1 role (`l02`, `l03`). | Compatible once §5.2.3(b) is stated explicitly; pre-F07 rows intentionally require one fresh approval. |

### 2.3 `_params_digest` mechanics — strengths and two edge risks

**Verified implementation (`97d94d2:5161-5183`, `8ba63203:5540-5562`, `3f4c7113:5634-5656`):**
`json.dumps(params, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)` → SHA-256 hex; on `TypeError`/`ValueError` → `f"unbound:{new_id('fp')}"`.

- **Strengths:** persists no payload value (`c01` checks `req.to_dict()`); key insertion order is canonical (`p02` PASS on all 4 SHAs); JSON encoding separates `1`, `1.0`, `true`, `null`, `""`; list order and nested changes alter the digest; `allow_nan=False` rejects NaN/Infinity.
- **Edge risk A — PENDING queue amplification for unencodable params (read-only code analysis, not separately executed):** because each `unbound:` digest embeds a fresh `new_id('fp')`, an unchanged step whose params are not JSON-encodable (e.g. a `set` or `bytes` passed programmatically to `run_task`) can **never** match its own stored PENDING fingerprint in `_pending_queue_request` (`97d94d2:3115-3126`). Every `run_task` poll while awaiting approval would mint a new PENDING `ApprovalRequest` row instead of deduplicating. Recommendation for Agent 6/Agent 1: reject non-JSON-encodable params at plan validation / before queueing, or store a deterministic `unbound` marker that fails closed on **APPROVED** resume while still deduplicating identical PENDING requests by `(task_id, step_index)`.
- **Edge risk B — `security_relevant_params` raw values persisted:** `_authz_fingerprint_base` still copies `request.params.get(key)` by value into `fp["security_relevant_params"]` under the docstring assumption *"non-secret flags by contract"*. Once `params_digest` binds all values, keeping raw srp values adds plaintext persistence to `approval_requests.fingerprint`, CLI `--json` and the approval API if any author ever declares a sensitive string. If srp values are hashed or removed, **bind `sorted(spec.security_relevant_params)` (the declared key set)** so that `v03` (declaring an existing param security-relevant after approval) still invalidates approval while `p02` (declaration order) remains invariant.

### 2.4 Secondary presentation-integrity note: `surrogateescape` hash collision

`arion/resource_identifiers.py:31-33` computes `_fingerprint(kind, exact)` over `f"{kind}\0{exact}".encode("utf-8", errors="replace")`. Python's UTF-8 encoder replaces unencodable surrogates with ASCII `?` (`0x3F`). Verified read-only on CPython 3.11.2: `present_resource("filesystem:path", "x\udcff.txt").fingerprint == present_resource("filesystem:path", "x?.txt").fingerprint` is **`True`**, while their `.display` strings differ. On POSIX, non-UTF-8 filenames decoded via `surrogateescape` are valid. **Scope discipline:** Fresh-03 did **not** demonstrate an end-to-end approval bypass from this — `fp["resource"]` (display) and `params_digest` still distinguish the two strings in full-dict comparison. It is a collision in `resource_fingerprint` (and PR #54's per-role `fingerprint` entries, which omit `display`). Hardening recommendation: `errors="surrogatepass"` (or length-prefixed UTF-8 framing) so distinct byte-level identifiers never share a correlation hash.

### 2.5 Two specification questions for Agent 1

1. **§5.2.2 truncation vs "may not drop a role":** when 4 roles × ~90 chars exceed 300 chars, *"cut only after the last complete role"* **necessarily drops** later roles (PR #54 `s02`). To satisfy *"may not drop a role"* within 300 chars, the builder must reserve space for the authoritative `(scope=…, risk=…)` trailer **first**, then render every role name in declared order with per-value shortening/elision (e.g. `role=<prefix>…` + explicit `…` marker) so **every role name** remains visible, and carry full bounded presentations in `ApprovalRequest.resources`. Role values must also be quoted/escaped so `, role=` and `(scope=` inside a filename cannot forge summary structure (`s03`).
2. **§5.2.3(a) "exactly one resource role" vs resourceless actions (0 roles):** `l07` shows PR #54 accepts a 0-role legacy fingerprint (because `if role_entries:` omits `"resources"` when empty). If the candidate always writes `"resources": []` and gates legacy fallback on `len == 1`, existing **resourceless** approvals would be invalidated on upgrade. Please confirm whether 0-role (with `resource_kind is None`, `resource is None`, matching `params_digest`) should be accepted alongside 1-role, or intentionally re-prompted once. `l07` asserts only that any digest or resource mismatch fails closed, so it passes under either ruling.

---

## 3. Which fields MUST be bound to approval (specification)

An approval authorizes **one exact operation under one principal and one registry/policy contract** — never a capability name in the abstract. Recommended binding contract (extending ADR-017 §4, ADR-018 Phase D, ADR-037, ADR-060 D4/D5, ADR-061 D1, and Agent 1 §3.6/§5.1/§5.2):

| Category | Fields | How it must be bound | Why / Fresh-03 evidence |
| --- | --- | --- | --- |
| **Action identity** | `capability`, `action`, resolved `scope` (`spec.required_scope`, never `step.scope`) | Exact value | Already bound; plan-declared scope is audit-only. |
| **Risk & effect class** | `risk`, `side_effects` | Exact value (or monotonic: never resume if risk/effect increases) | Already bound (ADR-017 §4). |
| **Complete ordered resource-role set** | For each declared `ResourceRole` in declared order: `role`, `resource_kind`, `present_resource(kind, value).metadata()` (`resource` display, `resource_fingerprint`, `resource_redacted`); unresolved roles kept as `None` entries | Ordered list equality (no deduplication, no canonical-path substitution) | `r01`–`r07`, `c02`, `l04`–`l06`, `l09`. Binds role identity, role order, kind and as-declared presentation even when values/params are identical (ADR-061 inv 4, 7, 20). |
| **Complete invocation payload** | Entire `step.params` (including `content`, undeclared params, role strings, verification args carried in params) | Canonical-JSON SHA-256 (`params_digest`); key-order invariant; value-type sensitive | `c01`, `c03`, `p02`; closes ADR-019 Phase D content swap. |
| **Security-parameter declaration** | `sorted(spec.security_relevant_params)` + their values (or covered by `params_digest` + bound sorted key set) | Set equality; list order invariant | `v03` (set expansion must invalidate) vs `p02` (reordering must not). |
| **Verification authority** | Normalized effective `(verification.policy, verification.args)` + resolution `authority` (`registry` / `explicit`) + `spec.default_verification` + `tuple(spec.trusted_verification)` | Exact canonical value | `v01` (default weakening launders wrong-size write to COMPLETED), `v05` (trust withdrawal must re-authorize *before* dispatch). Plan-proposed `step.verification` alone is insufficient because `_normalize_step_verification` overwrites it from the registry before authz. |
| **Execution-safety guarantees** | Declared `retry_safe`, `idempotent`, `reversible` **and their tri-state declaredness** (`True` / `False` / `UNKNOWN`) | Exact tri-state value; withdrawal or `safe → UNKNOWN/False` must invalidate | `v02`; Issue #77 §3.8 and Agent 1 §3.6 DISPATCH-2 / ADR-072 make undeclared = UNKNOWN/unsafe. An operator approving a retry-safe/idempotent/reversible action did not approve a non-retry-safe irreversible one. |
| **Principal / delegation chain** | `request.actor.chain` (or, at minimum, `requester_actor` + `actor_chain` equality cross-checked against the approved `ApprovalRequest` at resume) | Exact chain equality at resume (even if omitted from the hash dict, `_approved_record_for` / `_handle_approval` must compare against durable `req.actor_chain`) | `v04`. Requires Agent 1/19 ruling; alternative is an enforced single-principal-DB invariant checked before resume. |
| **Task / step / plan authority** | `task_id`, `step_index`, latest `plan_version` | Bound structurally: queue lookup by `(task_id, step_index, fingerprint)` + `_approved_record_for` + ADR-049 `_fence_task_for_superseded_plan` | Structural binding already present; should not be weakened. |
| **Policy / boundary context** | Live `ResourcePolicy.decide(request)` (scopes, `risk_deny`/`risk_approve`, `allowed_agents`, per-kind boundaries for **every** role) | Re-evaluated live on every resume before honoring stored approval; `REQUIRE_APPROVAL` + matching fingerprint → resume; `ALLOW`/`DENY` follow live policy | Already enforced at `_authorize_step`; **denial reasons must be scrubbed for every role** (`s04`, `s06`). |
| **Explicitly NOT authorization inputs** | `step.required` / `step.optional`, `step.intent`, `step.attempts` / `max_attempts`, `step.guidance`, memory/episodes/reflections, model-emitted `approved`/`grant` keys, CLI `--actor` audit label | Must **not** grant, weaken or alter approval authority; optionality toggles do not change the fingerprint, and optional steps get identical binding | `o01` (PASS all 4 SHAs), `o02`; Issue #77 §3.8. |

---

## 4. Files / paths inspected (read-only)

| Ref / SHA | Paths and line ranges inspected |
| --- | --- |
| `main` `77dad38ed05e4992a471f86c205a626e96ab81a0` | `arion/orchestration/engine.py` (`run_task` 2812-2860; `resolve_approval_request` 2334-2405; `_queue_request_from_auth` 2651-2676; `_authorize_step` 4335-4415; `_handle_approval` 4420-4510; `_resources_metadata` 4578-4595; `_authz_fingerprint_base`/`_authz_fingerprint`/`_legacy_authz_fingerprint`/`_fingerprint_matches` 4646-4700; `_normalize_step_verification` 5000-5085; `_task_implements_latest_plan` / `_fence_task_for_superseded_plan`); `arion/orchestration/authz.py` (`Actor` 45-84, `AuthorizationRequest` 98-128, `ResourcePolicy` 257-310); `arion/orchestration/resource_set.py` (1-120); `arion/capabilities/registry.py` (`ResourceRole` 35-60, `ActionSpec` 90-200, `resolve_verification_policy` 405-470); `arion/resource_identifiers.py` (1-112); `arion/capabilities/http.py` (`UrlBoundary` 162-182); `arion/bootstrap.py` (55-190); `arion/state/approvals.py`; `pyproject.toml:23-28`; `tests/test_fingerprint_hardening.py` (1-167); `tests/test_write_authorization.py:320-360`; `tests/test_approval_api.py:170-195`; `tests/test_authz_resource_set.py`; `tests/test_boundary_every_resource.py` |
| PR #30 / #63 content `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b` (docs head `15a3dd0f2ea6c25288635bbdee08b47f3f089f09`) | `engine.py` (`_queue_request_from_auth` 3125-3155; `_params_digest` 5161-5183; `_authz_fingerprint_base` 5185-5210; `_fingerprint_matches` 5229-5240); `tests/test_f07_approval_payload_binding.py` (1-333); `tests/test_fingerprint_hardening.py` diff vs `main`; `tests/test_write_authorization.py` diff vs `main`; `docs/adr/ADR-019-...md` diff vs `main`; `docs/coordination/agent-reports/agent-01-appendix-e-addendum-issue61-2026-12-05.md` (full, esp. §3.1, §3.2, §3.6, §5.1–5.4, E-3/E-5/E-13) |
| PR #62 tip `8ba63203e23cff5d7526536d614249ae5067d75b` | `engine.py` (`_params_digest` 5540-5562; `_authz_fingerprint_base` 5564-5589; `_fingerprint_matches` 5608-5620; `write_verified` 6495-6505); `arion/capabilities/registry.py:194-200` (`trusted_verification` + declaredness flags); `arion/state/models.py:174-268` (`PlanStep.optional` / `required`); `arion/state/outcomes.py:61` (`EFFECT_VERIFICATION_POLICIES`) |
| PR #54 non-canonical `3f4c711377d9baafd85168ccdae8bb055b924346` | `engine.py` (`_queue_request_from_auth` 3370-3410 incl. `summary[:300]` at 3390; `_params_digest` 5634-5656; `_resource_role_entries` 5673-5687; `_authz_fingerprint` 5689-5715; `_legacy_primary_only_fingerprint` 5724-5731; `_fingerprint_matches` 5733-5758); `arion/state/models.py:153-235`; `tests/test_round4_reliability_regressions.py:119-210` |
| ADRs on `main` | `ADR-009`, `ADR-017`, `ADR-018`, `ADR-019`, `ADR-037`, `ADR-044`, `ADR-049`, `ADR-061` (lane-relevant only) |
| Peer validators (read-only) | PR #58 `fbf115d370623fc09ac2c46aca1e717d31836528` — Agent 19 `tests/test_agent19_approval_resource_binding.py` + `agent-19-round5-f07b-and-stop-controls.md`; PR #37 `901b483e976283e0a32ed8f90330573fc1970892` — Agent 14 `tests/test_agent14_authz_denial_provenance.py` + `agent-14-issue61-authz-approval.md`; PR #67 `c923d5cf5f65a19d0d0791500221be2770e4b5e3` — Fresh-12 follow-on comment `#7452112562`; PR #76 Fresh-09 PR #63 comment `#7452201691` |

---

## 5. Owners coordinated with and overlap boundary

Coordination note + interim blocker published first on PR #74: [`#issuecomment-7452149755`](https://github.com/yashmitvats1-hash/Arion/pull/74#issuecomment-7452149755). No owner has objected or claimed overlap as of `2026-12-06T05:38:36Z`. Agent 6 is reached **only through existing owners** (no direct production requests).

| Owner | Their owned surface (not edited, not duplicated) | Fresh-03 boundary |
| --- | --- | --- |
| **Agent 19** (approval/safety, PR #58 `fbf115d3`) | 2-role `source`/`dest` copy: positive control, `dest` retarget xfail F19-9, 2-role summary xfail F19-9, out-of-sandbox `dest` fail-closed. | Fresh-03 uses **3–4 roles** (`source`, `dest`, `audit`, `backup`), non-primary reordering, duplicate-value roles, param↔role promotion/demotion, kind changes with both boundaries allowed, >300-char summaries, delimiter spoofing, non-primary URL redaction/denial sinks, and explicit fresh-PENDING + immutable-old-APPROVED assertions. `r06` (value exchange) passes on all trees as a harness negative control. |
| **Agent 14** (approval lifecycle, PR #37 `901b483e`) | Single-role primary `path` retarget `a.txt→b.txt`; goal-cancel post-approval fence; expiry suite; future `tests/test_agent14_approval_cancellation.py`; §5.2.4 single-role required/optional retarget row. | Fresh-03 does not touch cancellation/expiry/denial-provenance vectors. `o01` checks fingerprint invariance to optionality on single-role `filesystem.write`. **`o02` (multi-role persisted `required=False` retarget) is provisionally in Fresh-03 pending Agent 14's answer** to the question in `#7452149755`; if Agent 14 claims the multi-role optional variant, Fresh-03 will defer `o02` to them before canonical sign-off. |
| **Agent 1** (integration lead) | Appendix E §5.2 F07b ruling, §5.1 `trusted_verification`, ADR ownership. | Fresh-03 reviews §5.2 against executed evidence (§2 above) and raises the §5.2.2 truncation contradiction and §5.2.3(a) 0-role question for Agent 1 to decide. No ADR edited. |
| **Fresh-11** (retry-safety catalog audit) | Catalog-wide `ActionSpec` declaration inventory and recovery decision paths. | Fresh-03 tests only approval invalidation when `retry_safe`/`idempotent`/`reversible` change between approval and resume (`v02`). |
| **Fresh-12** (operator-state / lifecycle, PR #67 `c923d5c`) | Distinguishability of completed/failed/blocked/denied/cancelled/expired/in-doubt in CLI/goal/task output. | Fresh-03 checks only multi-role approval-request summary completeness, truncation, spoofing and URL redaction at queue/denial time (`s01`–`s06`). |
| **Fresh-09** (doc-to-code claim ledger, PR #76) | Quantitative/capability claim inventory in `docs/**/*.md`. | Fresh-03 hands over the ADR-018 Phase D / ADR-019 Phase D / ADR-037 §3 vs F07/§5.2 contract reversals (§2.2) as concrete pinned mismatches. |

---

## 6. Commands, runtime/environment, exit codes and per-SHA counts

### 6.1 Isolation & attestation method

Each run executes:

```bash
/tmp/fresh03-venv/bin/python \
  docs/coordination/agent-evidence/fresh-agent-03/run_isolated_validation.py \
  --sha <IMMUTABLE_SOURCE_SHA> --label <LABEL> \
  --classification "baseline / interim / non-canonical"
```

The runner:
1. Exports `<sha>` via `git archive <sha> | tar -x -C /tmp/fresh03-<label>-<sha12>-XXXX/src` (never switching branches or dirtying the working checkout).
2. Verifies **every** exported file under `arion/` via `git hash-object` against `git ls-tree -r <sha> -- arion` (`arion_blobs_match: true` on 72 / 76 / 78 / 78 files).
3. Overlays **only** `tests/independent/fresh-03/test_approval_boundary_adversarial.py` (blob `b9f3aea75ede490159b919ab1023607a291032c7`) into the temporary export.
4. Strips `ARION_LLM_*`, `ARION_WEBHOOK_*`, `OPENAI_*`, `ANTHROPIC_*`; sets `PYTHONDONTWRITEBYTECODE=1`, `PYTHONPATH=<export>`, `FRESH03_SOURCE_ROOT=<export>`, `cwd=<export>`.
5. Runs a child attestation asserting `Path(arion.__file__).resolve().is_relative_to(<export>/arion)` **before** pytest, plus an autouse fixture asserting the same in every test.
6. Invokes inside `<export>`:
   ```
   /tmp/fresh03-venv/bin/python -m pytest -o addopts= -p no:cacheprovider -ra -v \
       --junitxml=<evidence>/<stem>.junit.xml \
       tests/independent/fresh-03/test_approval_boundary_adversarial.py
   ```
7. Deletes the temporary export afterward; `.log`, `.json`, `.junit.xml` persist under `docs/coordination/agent-evidence/fresh-agent-03/`.

### 6.2 Runtime / environment (identical across all four runs)

- **Interpreter:** CPython `3.11.2` (`/tmp/fresh03-venv/bin/python`); **pytest** `9.2.0`; **SQLite** `3.40.1`
- **Platform:** `Linux-6.1.158+-x86_64-with-glibc2.36`; git `2.39.5`
- **CI:** **None** — GitHub Actions `total_count = 0`. All results are local.

### 6.3 Per-SHA results (never aggregate across rows)

| Label | Source SHA | `arion/` tree OID | Commit tree OID | Exit | Collected | PASS | FAIL | Errors | Skipped | XFailed | Pytest wall (s) | Evidence stem (`approval-boundary-…`) |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `main-baseline` | `77dad38ed05e4992a471f86c205a626e96ab81a0` | `86d8375181a48b37d31b2167cd1058ca0ef905b8` | `386db08da5b612c44089e5772030783464f86ba9` | 1 | 34 | 10 | 24 | 0 | 0 | 0 | 4.309 | `main-baseline-77dad38ed05e.{log,json,junit.xml}` |
| `pr30-base-content` | `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b` | `906776843295cac07afa3b498dbe8af851086911` | `22121b00ed3ad173716c789ac7ab2dfbba47abb5` | 1 | 34 | 14 | 20 | 0 | 0 | 0 | 4.335 | `pr30-base-content-97d94d2cc78e.{log,json,junit.xml}` |
| `pr62-agent6-tip` | `8ba63203e23cff5d7526536d614249ae5067d75b` | `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709` | `4b8663f44cf2f53bcf1ba1f8acf2c74b15ba4345` | 1 | 34 | 15 | 19 | 0 | 0 | 0 | 4.460 | `pr62-agent6-tip-8ba63203e23c.{log,json,junit.xml}` |
| `pr54-f07b-shim` | `3f4c711377d9baafd85168ccdae8bb055b924346` | `b1569cc455de97669263b0e8214557b9542910c8` | `54a724c9e5cefb09c07073f3a7453c33d3816b6b` | 1 | 34 | 26 | 8 | 0 | 0 | 0 | 4.207 | `pr54-f07b-shim-3f4c711377d9.{log,json,junit.xml}` |
| **canonical candidate** | *not published* | — | — | — | — | — | — | — | — | — | — | **NOT RUN (blocked)** |

Pytest's own summary lines (`in X.XXs` excludes runner export/attestation overhead):
- `main`: `24 failed, 10 passed in 3.96s`
- `pr30`: `20 failed, 14 passed in 3.97s`
- `pr62`: `19 failed, 15 passed in 4.09s`
- `pr54`: `8 failed, 26 passed in 3.82s`

Note on expected exit codes: tests assert the **required security invariant** as ordinary tests (per Issue #77 §3.7 and Fresh-12's precedent). Exit code `1` on unfixed trees is the intended signal that invariant violations were reproduced; on a compliant canonical candidate all 34 must be ordinary PASS with exit code `0`.

---

## 7. Positive and negative controls

| Control type | Node ID(s) | Expected & observed | What it proves |
| --- | --- | --- | --- |
| **Positive — unchanged 3-role resume across restart** | `p01` | PASS on all 4 SHAs: `COMPLETED`, exactly 1 capability call, 1 total `ApprovalRequest`, 1 `approval.requested`, `task.approval.resumed` present | A compliant engine is not required to "deny everything"; legitimate approved multi-role work resumes once across restart. |
| **Positive — canonicalization invariance** | `p02` | PASS on all 4 SHAs | Reversing `params` insertion order and `security_relevant_params` declaration order does not cause spurious re-prompts. |
| **Positive — single-role legacy backward compatibility** | `l01`, `l02`, `l08` | PASS on all 4 SHAs (`l01`/`l02` pure matcher; `l08` durable e2e writes file with 1 request total) | F07b must not break resumability of single-role presented (`l01`/`l08`) or pre-ADR-037 exact-resource (`l02`) approvals that carry the tree's native digest. |
| **Positive — resourceless legacy fails closed on any difference** | `l07` | PASS on all 4 SHAs | Resourceless actions never match a tampered `resource_fingerprint` or changed params. |
| **Positive — optionality is not an authz input** | `o01` | PASS on all 4 SHAs | Toggling `step.required` leaves the fingerprint unchanged while a retarget still fails to match. |
| **Positive — primary URL userinfo denial IS scrubbed** | `s05` | PASS on all 4 SHAs | ADR-037 scrubbing works for the primary role across JSONL, `audit_events`, scheduler, episodic memory, reflections and snapshot errors — isolating `s04`/`s06` to the non-primary path. |
| **Negative — source/dest value exchange** | `r06` | PASS (exchange rejected + fresh request queued, `a.txt` untouched) on all 4 SHAs | Proves the Fresh-03 harness genuinely detects stale approvals on every tree when production code rejects them. |
| **Negative — srp set expansion** | `v03` | PASS (rejected) on all 4 SHAs | Declaring an already-present param security-relevant after approval invalidates the old fingerprint. |
| **Negative — pre-F07 no-digest record** | `l03` | PASS on F07 trees (`97d94d2`, `8ba63203`, `3f4c7113`); FAIL on `main` (which predates F07) | Digest-carrying trees reject pre-F07 single-role records; `main` documents the pre-F07 baseline defect. |
| **Non-vacuity guards inside legacy tests** | `l01`, `l02`, `l04`, `l06` | Assert `"params_digest" in stored` whenever `hasattr(engine, "_params_digest")` | Prevents a false PASS on F07+ trees by accidentally omitting `params_digest` (which is tested separately by `l03`). On `main`, native shape (no digest) is used so `l04`/`l06` genuinely test `main`'s multi-role matcher rather than passing on an unknown key. |
| **Harness attestation guard** | autouse fixture + runner pre-flight | Hard-fails if `arion.__file__` is outside `<export>/arion`; all 78/76/72 `arion/` blob OIDs verified | Prevents foreign-tree shadowing (e.g. stdin/`python -` from repo root putting `''` ahead of `PYTHONPATH`) from producing false greens. |

---

## 8. Complete per-case verdicts and exact pytest node IDs

All node IDs below are prefixed by `tests/independent/fresh-03/test_approval_boundary_adversarial.py::`.
Verdict vocabulary: **PASS** (invariant held), **FAIL** (invariant violated or required schema absent — exact assertion in per-SHA log), **NOT RUN** (not executed; canonical ref missing). Across the four tested SHAs there were **0** NOT REPRODUCED and **0** INCONCLUSIVE cases: every executed case terminated deterministically as PASS or FAIL with 0 collection/setup errors and 0 skips/xfails.

| Exact node ID (suffix) | `main` `77dad38` | PR #30 `97d94d2` | PR #62 `8ba63203` | PR #54 `3f4c711` | Canonical | Failure stage / meaning where FAIL |
| --- | --- | --- | --- | --- | --- | --- |
| `test_f03_p01_unchanged_three_role_approval_resumes_once_across_restart` | PASS | PASS | PASS | PASS | NOT RUN | Positive control |
| `test_f03_p02_param_key_order_and_srp_order_do_not_invalidate` | PASS | PASS | PASS | PASS | NOT RUN | Positive canonicalization control |
| `test_f03_r01_non_primary_role_reorder_invalidates_approval` | FAIL | FAIL | FAIL | PASS | NOT RUN | main/pr30/pr62: stale approval executed capability (`[source,dest,audit]→[source,audit,dest]`, params identical) |
| `test_f03_r02_duplicate_value_roles_reordered_invalidates_approval` | FAIL | FAIL | FAIL | PASS | NOT RUN | main/pr30/pr62: stale approval executed (`source=a,dest=a` under `[dest,source]`) |
| `test_f03_r03_param_promoted_to_resource_role_invalidates_approval` | FAIL | FAIL | FAIL | PASS | NOT RUN | main/pr30/pr62: stale approval executed write to `secrets.txt` after `dest` promoted to role |
| `test_f03_r04_resource_role_demoted_to_plain_param_invalidates_approval` | FAIL | FAIL | FAIL | PASS | NOT RUN | main/pr30/pr62: stale approval executed after `dest` demoted to plain param |
| `test_f03_r05_non_primary_resource_kind_change_invalidates_approval` | FAIL | FAIL | FAIL | PASS | NOT RUN | main/pr30/pr62: stale approval executed when non-primary kind changed between two allowing boundaries |
| `test_f03_r06_source_dest_value_exchange_requires_fresh_approval` | PASS | PASS | PASS | PASS | NOT RUN | Negative control: rejected + fresh request on all trees |
| `test_f03_r07_third_role_retarget_requires_fresh_approval_and_keeps_audit` | FAIL | FAIL | FAIL | PASS | NOT RUN | main: stale approval executed write to `secrets.txt`. pr30/pr62: **requeue succeeded** via `params_digest`, then failed summary check (`source`/`dest`/`audit` names omitted from fresh summary). pr54: PASS |
| `test_f03_c01_multi_role_content_swap_requires_fresh_approval_without_leaking` | FAIL | PASS | PASS | PASS | NOT RUN | main: stale approval executed swapped content across restart; F07+ trees requeue, keep payload out of queue JSON, and execute only after fresh approval |
| `test_f03_c02_non_primary_as_declared_spelling_change_invalidates_approval` | FAIL | PASS | PASS | PASS | NOT RUN | main: `./b.txt → b.txt` on non-primary role reused approval; F07+ reject |
| `test_f03_c03_non_primary_redacted_url_mutation_invalidates_without_leaking` | FAIL | PASS | PASS | PASS | NOT RUN | main: query/fragment secret change on non-primary URL reused approval; F07+ reject and never leak secrets |
| `test_f03_v01_default_verification_weakening_invalidates_approval` | FAIL | FAIL | FAIL | FAIL | NOT RUN | All 4: capability executed under stale approval after `default_verification` (+trust) weakened (`size=999` would fail original `write_verified`, passes weakened `non_empty`) |
| `test_f03_v02_retry_safety_and_idempotence_withdrawal_invalidates_approval` | FAIL | FAIL | FAIL | FAIL | NOT RUN | All 4: capability executed under stale approval after `retry_safe`/`idempotent`/`reversible` withdrawn |
| `test_f03_v03_srp_declaration_set_expansion_invalidates_approval` | PASS | PASS | PASS | PASS | NOT RUN | Control: rejected on all trees |
| `test_f03_v05_trusted_verification_withdrawal_invalidates_approval` | FAIL | FAIL | FAIL | FAIL | NOT RUN | main/pr30/pr54: `ActionSpec.trusted_verification` field absent. pr62: field present; capability **executed** under stale approval before verification demoted it |
| `test_f03_v04_actor_delegation_change_does_not_inherit_approval` | FAIL | FAIL | FAIL | FAIL | NOT RUN | All 4: `user:alice→agent:untrusted` engine reused approval granted for `user:alice→agent:trusted` |
| `test_f03_s01_every_declared_role_present_in_summary_in_declared_order` | FAIL | FAIL | FAIL | PASS | NOT RUN | main/pr30/pr62: summary shows only primary value, no role names; pr54 shows all 3 in order |
| `test_f03_s02_summary_over_300_chars_never_silently_drops_or_splits_a_role` | FAIL | FAIL | FAIL | FAIL | NOT RUN | main/pr30/pr62: no role names, truncated mid-path, no `resources` field. pr54: `summary[:300]` cuts mid-`audit=ddd…`, drops `backup` and `(scope,risk)` with no marker |
| `test_f03_s03_delimiter_spoofing_cannot_hide_real_dest_or_scope_risk` | FAIL | FAIL | FAIL | FAIL | NOT RUN | main/pr30/pr62: real `secrets.txt` hidden (primary-only summary). pr54: forged `dest=safe.txt) (scope=none, risk=low)` shown while real `filesystem:write`/`risk=high` trailer truncated off |
| `test_f03_s04_non_primary_url_redaction_and_userinfo_denial_hygiene` | FAIL | FAIL | FAIL | FAIL | NOT RUN | main/pr30/pr62: queued summary omits redacted non-primary URL entirely; pr54: queued summary redacts query, but denied userinfo URL leaks `USER:PW` into `step.error` |
| `test_f03_s05_primary_url_userinfo_denial_scrubbed_control` | PASS | PASS | PASS | PASS | NOT RUN | Positive control: primary URL userinfo absent from JSONL, `audit_events`, scheduler, episodic memory, reflections, snapshot errors |
| `test_f03_s06_non_primary_url_userinfo_denial_scrubbed` | FAIL | FAIL | FAIL | FAIL | NOT RUN | All 4: identical leak set — JSONL `['permission.checked','permission.denied','task.failed']`, `audit_events.detail(3)`, `scheduler_work.error(1)`, `scheduler_events.reason(1)`, `scheduler_events.detail(1)`, `episodic_memories.failures(1)`, `episodic_memories.authorization(1)`, `reflections.what_failed(1)`, `tasks.snapshot.error` (checkpoint error fields clean; checkpoint `step.params` retention is ADR-037-contractual) |
| `test_f03_o01_step_optionality_is_not_an_authorization_fingerprint_input` | PASS | PASS | PASS | PASS | NOT RUN | Optionality toggle invariant; retarget rejected |
| `test_f03_o02_persisted_optional_multi_role_retarget_requires_fresh_approval` | FAIL | FAIL | PASS | PASS | NOT RUN | main/pr30: `PlanStep` has no persisted `required`/`optional` field. pr62/pr54: retarget requeued without execution and `required=False` preserved |
| `test_f03_l01_single_role_pre_f07b_presented_accepted` | PASS | PASS | PASS | PASS | NOT RUN | 1-role presented legacy accepted |
| `test_f03_l02_single_role_pre_adr037_exact_resource_accepted` | PASS | PASS | PASS | PASS | NOT RUN | 1-role exact-resource legacy accepted |
| `test_f03_l03_pre_f07_without_params_digest_rejected_even_single_role` | FAIL | PASS | PASS | PASS | NOT RUN | main: pre-F07 record accepted (F07 absent on `main`); F07+ reject both presented and exact-resource no-digest shapes |
| `test_f03_l04_multi_role_primary_only_rejected` | FAIL | FAIL | FAIL | PASS | NOT RUN | main/pr30/pr62: 2-role & 3-role live requests match primary-only stored fingerprint (with native digest on F07 trees); pr54 rejects |
| `test_f03_l05_multi_role_stripped_resources_key_rejected` | FAIL | FAIL | FAIL | PASS | NOT RUN | main/pr30/pr62: stripping `resources` matches; pr54 rejects |
| `test_f03_l06_unresolved_second_role_never_matches_single_role_legacy` | FAIL | FAIL | FAIL | PASS | NOT RUN | main/pr30/pr62: unresolved `dest=""` stays in `request.resources` (len 2) yet matcher accepts primary-only fingerprint; pr54 rejects |
| `test_f03_l07_resourceless_legacy_check_fails_closed_on_any_difference` | PASS | PASS | PASS | PASS | NOT RUN | 0-role tampered resource/digest never matches (0-role accept-vs-reprompt ruling left to Agent 1, §2.5) |
| `test_f03_l08_durable_single_role_primary_only_approval_resumes_without_reprompt` | PASS | PASS | PASS | PASS | NOT RUN | Durable e2e 1-role legacy resume completes with 1 request |
| `test_f03_l09_durable_multi_role_primary_only_approval_never_executes` | FAIL | FAIL | FAIL | PASS | NOT RUN | main/pr30/pr62: capability executed under rewritten primary-only approved row; pr54 requeues fresh PENDING with canonical F07b fingerprint, old APPROVED retained |

Machine-readable companion: `docs/coordination/agent-evidence/fresh-agent-03/approval-boundary-matrix.md` and the four per-SHA `.json` records (each case carries full node ID, verdict, seconds, and a 400-char assertion preview; complete failure text is in the sibling `.log` and `.junit.xml`).

---

## 9. Known limitations and blockers

1. **BLOCKER — No canonical remote ref.** As of `2026-12-06T05:38:36Z`, `candidate/*` / `canonical/*` / `integration/*` have 0 heads on `origin`; Agent 1 has not published a canonical confirmation. Candidate verdicts are **NOT RUN**, not inferred from PR #30, PR #62 or PR #54.
2. **No GitHub Actions CI.** `actions/runs` `total_count = 0`. Every result here is local pytest on Linux x86_64 only.
3. **Issue #77 comment permission block.** `gh issue comment 77` failed with exit code `1`: `Message: Resource not accessible by integration, Locations: [{Line:1 Column:49}]`. Per Issue #77 §3.9, the scope note and full registry entry are published in PR #74's conversation.
4. **Test-only capability vs shipped capabilities.** On `main` (and PR #30), no shipped production capability declares multiple `ResourceRole`s; `filesystem.write` and `filesystem.append` are single-role. Multi-role cases use a uniquely named test-only capability (`fresh03.boundary/run`) with authoritative `write_verified` verification (+ `trusted_verification` where the field exists). Single-role production `filesystem.write` is exercised directly in `o01` and `l08`.
5. **Resume path isolates approval from goal replanning.** After `submit_goal` + `run_goal` queues and approves a real plan-versioned task, post-mutation resume uses `run_task(task.id)` so known `run_goal` replan/terminality defects (Agent 21 / GOAL-6 / GOAL-10) cannot mask or mimic approval-boundary behavior. `_task_implements_latest_plan` remains satisfied throughout.
6. **`v01`, `v02`, `v04` extend ADR-017 §4's enumerated field list.** Binding `default_verification`/`trusted_verification`, tri-state retry/idempotence/reversibility, and `actor.chain` is Fresh-03's recommended contract (grounded in ADR-060 D4, Agent 1 §5.1/§3.6 DISPATCH-2, and Issue #77 §3.8), not yet an explicit Agent 1 ruling. Agent 1 / Agent 19 should confirm or narrow each before Agent 6 implements.
7. **`s05`/`s06` SQLite sink checks name current schema columns** (`audit_events.detail`, `scheduler_work.error`, `scheduler_events.reason/detail`, `episodic_memories.failures/authorization`, `reflections.what_failed`, plus task/checkpoint `error` fields) and skip absent tables/columns defensively. If the candidate renames any of those columns, the test's column list must be updated in the same review so it cannot silently pass by omission.
8. **Ephemeral tooling.** `/tmp/fresh03-venv` is not committed; any Python 3.11+ environment with `pytest` can invoke `run_isolated_validation.py --python <path>`.

---

## 10. Canonical re-run plan (once Agent 1 publishes the immutable SHA)

1. Re-fetch live refs and record Agent 1's confirmation comment/commit SHA.
2. Run:
   ```bash
   /tmp/fresh03-venv/bin/python \
     docs/coordination/agent-evidence/fresh-agent-03/run_isolated_validation.py \
     --sha <AGENT1_CONFIRMED_SHA> --label canonical-r1 \
     --classification "canonical candidate (local, pre-CI)"
   ```
3. Acceptance target on that single SHA: **34 collected / 34 passed / 0 failed / 0 errors / 0 skipped / 0 xfailed, exit 0**, alongside unmodified PASS runs of Agent 19's `tests/test_agent19_approval_resource_binding.py` and Agent 14's `tests/test_agent14_authz_denial_provenance.py` (subject to the `o02` ownership check in §5).
4. Do not recommend release until the same canonical SHA also has a real GitHub Actions run and Agent 28's independent PASS.

---

## 11. Production-change statement

**No production code was changed.** This update adds only Fresh-03's own report (`docs/coordination/agent-reports/fresh-agent-03-approval-boundary-adversarial.md`), Fresh-03's own test module (`tests/independent/fresh-03/test_approval_boundary_adversarial.py`), Fresh-03's isolated runner and logs/JSON/JUnit/matrix under `docs/coordination/agent-evidence/fresh-agent-03/`, and an update to Fresh-03's own `submission-record.md`. Zero tracked files outside Fresh-03's namespace were modified; no merges, force-pushes, releases, candidate branches or permission changes were performed.

---

## 12. ROUND-3 ADDENDUM — Canonical validation baseline `5c505a41` (2026-12-06)

**This section supersedes §0 ("Canonical candidate validation: NOT RUN — BLOCKED by missing canonical remote ref"), §9's missing-ref blocker and §10's placeholder re-run plan.** Everything in §§1–8 remains valid as analysis and as the historical non-canonical baseline, but the authoritative candidate numbers are below.

### 12.1 Pins, live-ref verification and CI state

| Field | Round-3 value |
| --- | --- |
| Canonical ref | `refs/heads/candidate/reliability-2026-12-05` (PR #62 head; coordinator pin in Issue #61 `#7452665606` & Issue #77 `#7452666731`, `2026-12-06T05:59Z`) |
| Exact source SHA | **`5c505a413de867d485a53ad8d66da5bd097cb9c2`** |
| Live-ref fetch timestamp | `2026-12-06T06:07:36Z` (`round3-live-ref-check.txt`) |
| Commit tree OID | `5410763bd0b46dab426bc28cceed0862cefd1d25` |
| `arion/` tree OID | `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709` (78 files, every blob OID verified vs `git ls-tree -r 5c505a41 -- arion`) |
| Relationship to Round-2 `8ba63203e23c` | `git diff 8ba63203e23cff5d7526536d614249ae5067d75b..5c505a413de867d485a53ad8d66da5bd097cb9c2` touches **only** `docs/coordination/agent-evidence/agent-06/registry-entry-2026-12-05.md` (+67/−0). `arion/`, `tests/` and `pyproject.toml` are byte-identical. Counts are still reported separately per exact SHA. |
| Relationship to `main` | `merge-base(77dad38ed05e4992a471f86c205a626e96ab81a0, 5c505a41) = 77dad38ed05e4992a471f86c205a626e96ab81a0`. Local clone is shallow at `77dad38` (graft boundary truncates local `rev-list`; coordinator's full clone reports 61 ahead / 0 behind `main`). |
| GitHub Actions / checks on `5c505a41` | Actions runs `total_count = 0`; commit statuses `{"state":"pending","total":0}`; check-runs `{"total_count":0}`. **Every result below is LOCAL pytest, pre-CI — NOT GitHub Actions CI.** |
| Fresh-03 test module (Round 3) | `tests/independent/fresh-03/test_approval_boundary_adversarial.py` — git blob **`312cccb0ecf49046698537ee0a8cc7b1405dd07d`** (38 collected cases). |
| Strict-superset proof vs Round 2 | AST source-segment comparison of `b9f3aea75ede490159b919ab1023607a291032c7` (34 cases) vs `312cccb0ecf49046698537ee0a8cc7b1405dd07d` (38 cases): **0 original top-level functions/classes changed or removed**; added only `_scan_non_exec_sinks_for_tokens`, `_run_http_scenario`, `test_f03_s07_…`, `test_f03_s08_…`, `test_f03_s09_…`. |
| Isolated runner | `docs/coordination/agent-evidence/fresh-agent-03/run_isolated_validation.py` — git blob **`f3ad47db8a2f7389912f0704ea6daf9539c0bf05`** (unchanged from Round 2). |
| Round-3 report commit SHA | Recorded in `docs/coordination/agent-evidence/fresh-agent-03/submission-record.md` and the PR #74 Round-3 registry follow-up comment (normal commit, no force-push; a file cannot contain its own commit OID). |
| Release verdict | **HOLD / NOT READY.** |

### 12.2 Environment, isolation and parent/child import attestation

- **Runtime:** CPython `3.11.2`, pytest `9.2.0`, SQLite `3.40.1`, `Linux-6.1.158+-x86_64-with-glibc2.36` (`/tmp/fresh03-venv/bin/python`).
- **Isolation:** `git archive 5c505a413de867d485a53ad8d66da5bd097cb9c2 | tar -x -C <tmp>/src`; all 78 exported `arion/` files hashed with `git hash-object` and matched 1:1 against `git ls-tree -r 5c505a41 -- arion` (`arion_blobs_match: true`). For the Fresh-03 run, **only** `tests/independent/fresh-03/test_approval_boundary_adversarial.py` was overlaid. For the shipped-suite control, **zero** files were overlaid.
- **Hermetic env:** `ARION_LLM_*`, `ARION_WEBHOOK_*`, `OPENAI_*`, `ANTHROPIC_*` stripped; `PYTHONDONTWRITEBYTECODE=1`, `PYTHONPATH=<export>`, `FRESH03_SOURCE_ROOT=<export>`, `FRESH03_SOURCE_SHA=5c505a41…`.
- **Parent + child import attestation (three layers, all passed):**
  1. Pre-pytest child probe subprocess (`python -c …`, `cwd=<export>`) asserted `Path(arion.__file__).resolve().is_relative_to(<export>/"arion")` → `/tmp/fresh03-candidate-5c505a41-5c505a413de8-u83xlvk4/src/arion/__init__.py`.
  2. Inside the pytest child process, the autouse `_assert_source_root` fixture re-asserted `Path(arion.__file__).resolve()` under `FRESH03_SOURCE_ROOT/arion` for **every one of the 38 tests** (any foreign import → hard failure, never a skip).
  3. `test_f03_s09_…` additionally spawned a `sys.executable -c "import arion…"` grandchild interpreter from inside the running test and asserted its resolved `arion.__file__` equals the parent pytest process's exact exported `arion/__init__.py`.

### 12.3 Exact commands, exit codes and unpooled counts on `5c505a41`

**Run R3-1 — Fresh-03 suite replay then strict superset (isolated export + single-file overlay):**

```bash
/tmp/fresh03-venv/bin/python docs/coordination/agent-evidence/fresh-agent-03/run_isolated_validation.py \
  --sha 5c505a413de867d485a53ad8d66da5bd097cb9c2 \
  --label candidate-5c505a41 \
  --classification "canonical validation baseline (coordinator pin; LOCAL pytest, pre-CI)"
# Runner-spawned pytest command (cwd = /tmp/fresh03-candidate-5c505a41-5c505a413de8-u83xlvk4/src):
/tmp/fresh03-venv/bin/python -m pytest -o addopts= -p no:cacheprovider -ra -v \
  --junitxml=/home/user/Arion/docs/coordination/agent-evidence/fresh-agent-03/approval-boundary-candidate-5c505a41-5c505a413de8.junit.xml \
  tests/independent/fresh-03/test_approval_boundary_adversarial.py
```

**Run R3-2 — Unmodified shipped approval/authorization/presentation/F07/F08 suites (pure `5c505a41` archive export, NO Fresh-03 overlay):**

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=<export> FRESH03_SOURCE_ROOT=<export> \
  /tmp/fresh03-venv/bin/python -m pytest -o addopts= -p no:cacheprovider -ra \
  --junitxml=docs/coordination/agent-evidence/fresh-agent-03/candidate-5c505a41-shipped-approval-suites.junit.xml \
  tests/test_f07_approval_payload_binding.py tests/test_fingerprint_hardening.py \
  tests/test_resource_presentation.py tests/test_approval.py tests/test_approval_queue.py \
  tests/test_approval_api.py tests/test_approval_expiry.py \
  tests/test_approval_compatibility_fencing.py tests/test_atomic_approval.py \
  tests/test_goal_approval.py tests/test_write_authorization.py \
  tests/test_authz_resource_set.py tests/test_boundary_every_resource.py \
  tests/test_f08_redirect_policy_boundary.py
```

| Run (all on `5c505a41`, never pooled with each other or with historical SHAs) | Module / blob | Pytest exit | Collected | Passed | Failed | Errors | Skipped | XFailed | Wall time | Artifacts |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| R3-1a (initial replay) | Fresh-03 34-case `b9f3aea7…` | **1** | 34 | 15 | 19 | 0 | 0 | 0 | 4.558 s | `round3-live-ref-check.txt` §3 |
| **R3-1b (final Round-3 record)** | Fresh-03 38-case `312cccb0…` | **1** | **38** | **16** | **22** | **0** | **0** | **0** | **5.19 s** pytest / **5.602 s** runner | `approval-boundary-candidate-5c505a41-5c505a413de8.{log,json,junit.xml}` |
| R3-2 (shipped control) | 14 shipped `tests/test_*.py`, unmodified | **0** | **171** | **171** | **0** | **0** | **0** | **0** | **14.11 s** | `candidate-5c505a41-shipped-approval-suites.{log,junit.xml}` |

All 34 original node IDs produced the **exact same 15 PASS / 19 FAIL verdicts** in R3-1a and R3-1b. R3-1b adds `s07[containment_escape]` FAIL, `s07[policy_boundary_f08]` FAIL, `s08` FAIL and `s09` PASS → 16 PASS / 22 FAIL.

### 12.4 NEW Finding F03-07 — Redirect `CapabilityError` persists URL query names/values and fragments across durable sinks (`s07a`, `s07b`, `s08`)

**Severity: High (credential/secret hygiene on canonical `5c505a41`; Critical Priority #1 lane).**
**Status: CONFIRMED by 3 independent failing tests + 1 passing positive control (`s09`). Non-duplicative: Fresh-03 owns ADR-037 presentation/secret-hygiene verification here; Agent 6 is sole production writer.**

**Root cause (read-only inspection of `5c505a41`):**
1. `arion/capabilities/http.py` `_validate_url` (`:291` ff.) rejects URL userinfo, so redirect URLs with `user:pass@` are refused early — **but arbitrary query names/values and fragments are valid URL input**.
2. Three redirect rejection/abort branches in `HttpGetCapability.execute` raise `CapabilityError` with the **raw exact URL interpolated via `{target!r}` / `{url!r}`** instead of `present_resource("url", …).display`:
   - `http.py:250-252` — containment escape: `f"redirect escaped allowed origin: {target!r} (initial {initial_origin!r})"` (`s07a`)
   - `http.py:258-261` — F08 policy-boundary refusal: `"redirect target rejected by the policy url boundary: " f"{target!r} (initial {initial_origin!r})"` (`s07b`)
   - `http.py:266` — redirect-limit abort: `f"too many redirects (>{_MAX_REDIRECTS}) for {url!r}"` embedding the **initial** URL (`s08`)
3. `arion/orchestration/engine.py:5889-5893` catches `CapabilityError` and runs `sanitize_error_text(exc, max_length=500)` **without `secrets=` and without ADR-037 URL presentation**. `sanitize_error_text` (`arion/observability/error_boundary.py:49-54`, `_SENSITIVE_ASSIGNMENT`) only masks a fixed English keyword list (`token`, `secret`, `password`, `api_key`, `bearer`, `sk-…`). ADR-037 explicitly requires that query names, query values and fragments — regardless of parameter name — **never** appear in non-execution sinks.
4. Retry handling (`engine.py:5900-5907`) emits `step.retrying` with the same unscrubbed `exec_error`, and final task/step failure propagates it to task/step error fields, JSONL `error` / `task.failed` / `capability.executed`, `audit_events.detail`, scheduler work/events, episodic failure memory and reflections.

**Observed on `5c505a41` (all three failing cases `s07a`, `s07b`, `s08`):**
- Marker query name (`f03s07akey` / `f03s07bkey` / `f03s08key`), marker query value (`F03_S07*_QSECRET`, `F03_S08_QSECRET`) and marker fragment (`F03_S07*_FRAGMENT`, `F03_S08_FRAGMENT`) were all found in:
  - `jsonl_log` kinds `['capability.executed', 'error', 'step.retrying', 'task.failed']`
  - `audit_events.detail` (4 rows)
  - `scheduler_work.error` (1), `scheduler_events.reason` (1), `scheduler_events.detail` (1)
  - `episodic_memories.failures` (1)
  - `reflections.what_failed` (1)
  - `tasks.snapshot` error fields (`task.error` + `step.error`)
- **Safety controls verified:** in `s07a`/`s07b`, the off-policy/escaped target URL was **never fetched** (`transport.calls == [initial]`); containment and F08 policy blocking do stop the network hop. The defect is **error-text persistence hygiene after refusal**, not redirect bypass.
- **Positive control (`s09` PASS):** a `200 OK` fetch of `https://allowed.example/ok?f03s09key=F03_S09_QSECRET#F03_S09_FRAGMENT` on the exact same engine/policy pipeline completes (`GoalStatus.COMPLETED`), stores `step.result["url"] == "https://allowed.example/ok?[query omitted]#[fragment omitted]"`, retains the exact URL only in execution `step.params` (ADR-037-compliant), and leaks **zero** query/fragment tokens into any non-execution sink. ADR-037 presentation already works on the success path; only the `CapabilityError` diagnostic path bypasses it.
- **Shipped-suite gap:** `tests/test_f08_redirect_policy_boundary.py` (14/14 PASS on `5c505a41`) asserts `"policy url boundary" in task.error` and hop non-fetch, but never asserts query/fragment scrubbing in errors, JSONL, audit, scheduler or memory.

**Remediation guidance (for Agent 6 only; Fresh-03 writes zero production code):**
- Construct redirect `CapabilityError` messages using `present_resource("url", target).display` / `present_resource("url", url).display` (origin + path + `[query omitted]` / `[fragment omitted]`, never raw query or fragment), **or** route URL-bearing `CapabilityError` text through `present_resource_reason` at `engine.py:5893` before `step.error` / `exec_error` reaches any event or durable sink. Prefer scrubbing at **both** the `http.py` raise sites and the engine `CapabilityError` boundary so other callers of `HttpGetCapability` cannot leak raw redirect URLs either. Remediation requires a new immutable candidate SHA and a Fresh-03 re-run.

### 12.5 Status of Round-2 findings F03-01 … F03-06 on `5c505a41`

Because `arion/` at `5c505a41` (`ad5e617d…`) is byte-identical to `8ba63203e23c` and all 34 original tests are unchanged, every Round-2 finding reproduces identically on the canonical candidate:

| Finding | Canonical `5c505a41` node IDs | Verdict on `5c505a41` | Summary |
| --- | --- | --- | --- |
| F03-01 | `s04`, `s06` (control `s05` PASS) | **FAIL** | Denied non-primary `fetch="https://USER:PW@allowed.example/x"` persists `USER:PW` in JSONL `permission.checked/denied`, `task.failed`, `audit_events.detail(3)`, scheduler, `episodic_memories.failures` + `.authorization`, `reflections.what_failed`, `tasks.snapshot.error`. Summary also omits redacted non-primary URL. |
| F03-02 | `v01`, `v02`, `v05` (control `v03` PASS) | **FAIL** | Post-approval weakening of `ActionSpec.default_verification` (`non_empty`+trust + wrong `size=999` executes), withdrawal of `retry_safe`/`idempotent`/`reversible`, and withdrawal of `trusted_verification` all execute under stale approval (`trusted_verification` only demotes post-hoc). |
| F03-03 | `r01`–`r05`, `r07` (control `r06` PASS) | **FAIL** | With byte-identical `params` + primary, non-primary role reorder, duplicate-value role reorder, param→role promotion (writes `secrets.txt`), role demotion and non-primary kind change all execute under stale approval. `r07` requeues via `params_digest` but the fresh summary omits `source`/`dest`/`audit`. |
| F03-04 | `s01`, `s02`, `s03` | **FAIL** | Summary renders only primary value + `[:300]`; >300-char summaries silently drop roles; `"ok.txt, dest=safe.txt) (scope=none, risk=low) (" + "A"*195` hides real destination and real `(scope,risk)`. |
| F03-05 | `v04` | **FAIL** | `user:alice→agent:untrusted` inherits approval granted to `user:alice→agent:trusted` (`actor_chain` unbound). |
| F03-06 | `o01` PASS, `o02` PASS | **PASS** | `PlanStep.required` exists and is excluded from the fingerprint on `5c505a41` (also passed on `8ba63203`). |
| Legacy primary-only | `l04`, `l05`, `l06`, `l09` FAIL (`l01,l02,l03,l07,l08` PASS) | **FAIL** | Multi-role primary-only / stripped-`resources` legacy approvals still execute under stale approval (`params_digest` + single-role primary accepted). |
| **F03-07 (new)** | **`s07a`, `s07b`, `s08` FAIL (`s09` PASS)** | **FAIL** | Redirect `CapabilityError` messages persist raw target/initial query names, values and fragments in step/task errors, JSONL, audit, scheduler, episodic memory and reflections. |

Full 38-row alignment against all four historical SHAs is in `docs/coordination/agent-evidence/fresh-agent-03/approval-boundary-matrix.md` (historical 34-case columns vs canonical 38-case column kept strictly separate; `s07`–`s09` shown as `—` on historical columns).

### 12.6 Why 171 green shipped tests do not clear the candidate

Run R3-2 proves `5c505a41` is self-consistent with its own shipped suite (`171 passed in 14.11s`, exit 0) while simultaneously failing 22 of 38 independent adversarial checks on the **same `arion/` tree `ad5e617d…`**. The shipped suites verify primary-resource `params_digest`, single-role fencing, expiry/cancellation and redirect hop containment. They contain **no assertions** for:
- `ActionSpec` role-list reorder / promotion / demotion / kind mutation when `params` and primary are unchanged (`r01`–`r05`);
- post-approval `ActionSpec` verification/trust/retry-safety weakening (`v01`, `v02`, `v05`);
- actor delegation-chain binding (`v04`);
- multi-role summary completeness, bounded-layout role retention and delimiter spoofing (`s01`–`s03`);
- non-primary userinfo persistence across denial sinks (`s04`, `s06`);
- multi-role legacy primary-only rejection (`l04`–`l06`, `l09`);
- redirect `CapabilityError` query/fragment persistence (`s07a`, `s07b`, `s08`).

### 12.7 Acceptance gate for any remediated candidate SHA

Fresh-03 will re-run `run_isolated_validation.py` against each new immutable SHA published by the coordinator. Release-blocking clearance in Fresh-03's lane requires, on a single immutable SHA:
1. **38 / 38 PASS, 0 failed, 0 errors, 0 skipped, 0 xfailed, exit 0** on Fresh-03's 38-case module (`312cccb0…` or a documented strict superset with identical existing definitions), with all 78+ `arion/` blob OIDs verified and parent/child import attestation green;
2. Unmodified PASS of the 14 shipped approval/F07/F08/presentation/boundary test files (currently 171 tests) on the same SHA;
3. Peer independent gates on the same SHA (Agent 19 `tests/test_agent19_approval_resource_binding.py`, Agent 14 `tests/test_agent14_authz_denial_provenance.py`, plus Critical Priorities #2–#5 gates);
4. A real GitHub Actions run on that exact SHA (currently 0 workflows/runs exist) and Agent 28's final release decision.

**Until then: HOLD / NOT READY.**

### 12.8 Round-3 production-change statement

**No production code was changed in Round 3.** Changes are confined to Fresh-03's own namespace: four appended test functions/helpers in `tests/independent/fresh-03/test_approval_boundary_adversarial.py` (zero edits to existing definitions), this report's Round-3 banner + §12 addendum, and Fresh-03 evidence files under `docs/coordination/agent-evidence/fresh-agent-03/`. Zero edits to `arion/**`, shipped `tests/**`, `conftest.py`, `.github/**`, `docs/adr/**` or any other agent's files. No merges, force-pushes, candidate-ref moves, releases or permission-change requests were made.
