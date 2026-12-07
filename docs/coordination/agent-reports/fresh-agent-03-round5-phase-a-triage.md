# Fresh-03 — Round 5 Phase A: Approval-boundary & credential-hygiene triage, peer reconciliation and acceptance gate (Issue #78)

## 0. Identity, pins and phase status

| Field | Value |
| --- | --- |
| Agent | **Fresh-03** (independent validator; **not** Agent 3; zero production authority) |
| Assignment | Issue #78 §3 — *"Fresh-03: approval-boundary adversarial tests with Agents 14/19"* (+ HTTP redirect secret persistence with Agents 18/22) |
| Report PR / branch | [PR #74](https://github.com/yashmitvats1-hash/Arion/pull/74) → `coordination/30-agent-work-orders-2026-12-05` @ `a4e3fa4b8a6de86d5f56903e54281d2ca54950eb`; branch `arena/4d945d75-arion` (open, draft, unmerged) |
| Prior report commits | Round 2 `bb9d3401811b5df1c7e9f8f17a174ad223f666ef`; Round 3 `c9cca525a0a7851c5047e094f0088da372e016b7`; prior PR #74 head `6d156c9a017a9abc3ee760bcb8a407562e4fa400` |
| **Frozen validation ref / SHA** | **`candidate/reliability-2026-12-05` @ `5c505a413de867d485a53ad8d66da5bd097cb9c2`** (re-verified `2026-12-06T10:13:31Z`; commit tree `5410763bd0b46dab426bc28cceed0862cefd1d25`; `arion/` tree `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709`, 78/78 blob OIDs matched) |
| Round-5 test module / blob | `tests/independent/fresh-03/test_approval_boundary_adversarial.py` @ **`ed333d7f46a1d1355c27a7d549588a7f22b658d6`** (**41** ordinary cases; strict superset of Round-3 `312cccb0ecf49046698537ee0a8cc7b1405dd07d` [38] and Round-2 `b9f3aea75ede490159b919ab1023607a291032c7` [34]; **0** test functions modified across 34→38→41) |
| Isolated runner / blob | `docs/coordination/agent-evidence/fresh-agent-03/run_isolated_validation.py` @ `f3ad47db8a2f7389912f0704ea6daf9539c0bf05` (unchanged) |
| Round-5 report commit SHA | Pinned in `docs/coordination/agent-evidence/fresh-agent-03/submission-record.md` and the PR #74 Round-5 registry comment (a file cannot contain its own commit OID; normal fast-forward commit, no force-push) |
| CI state on `5c505a41` | Actions runs **0**; commit statuses **0** (`state: pending`); check-runs **0**. Every result here is **LOCAL pytest, NOT CI**. |
| **Phase A (confirm & specify)** | **DONE** from Fresh-03's side: self-audit complete; clean-venv reproduction complete; F03-07 independently reproduced by Agent 18 & Agent 22; F03-02 & F03-04 confirmed by Agent 19; 25 failures mapped to named normative rules; Phase-B feedback delivered to Agent 6 on unfrozen `3fd5c037`. |
| **Phase B (production remediation)** | **IN PROGRESS — Agent 6 only.** Fresh-03 writes zero production code. |
| **Phase C (new-candidate revalidation)** | **NOT RUN — BLOCKED**: Agent 1 has **not** designated a new immutable candidate SHA. Per Issue #78 §4, Fresh-03 does **not** run candidate revalidations against Agent 6's moving branch. |
| Release state | **HOLD / NOT READY** (Agent 28 `#7455521113` maintains HOLD; Agent 19 `#7455554824` independently recommends **REJECT** on `5c505a41`). |

---

## 1. Headline changes in Round 5 Phase A

1. **F03-07 is no longer single-harness.** **Agent 18** (`#7455533220`, report commit `5b3d8d3…`) and **Agent 22** (`agent-22-round5-http-semantics-and-redirect-redaction.md`, branch head `106df190…`) each built independent harnesses, markers and sink scanners on `5c505a41` and **independently reproduced** `s07a`, `s07b`, `s08` and the `s09` 200-OK control with the **identical 8 non-execution leak sinks**. Both also identified two adjacent vectors Fresh-03 had not enumerated: `http.py:299` (`malformed URL: {url!r}`) and transport-error propagation (`http.py:241-244`).
2. **Fresh-03 hardened its own Phase-C gate from 38 → 41 cases** by adopting those two peer vectors (3 parametrized `s10` cases, credited to Agent 18 `s10/s11/s12` and Agent 22 `A22R5-09/10`). Reason: without them, patching only `http.py:251/:259/:266` would turn Fresh-03's suite green while transport/malformed-URL secrets still persisted.
3. **Agent 6's unfrozen increment `3fd5c037` fixes the 4 static raise sites but leaves the engine boundary open.** On isolated `3fd5c037…` (Phase-B feedback only, **not** a candidate run), the 7 HTTP-hygiene cases moved from 1 PASS / 6 FAIL to **5 PASS / 2 FAIL**: `s10[transport_wrapped_oserror]` and `s10[transport_capability_error]` still leak into all 8 sinks because `engine.py:5893` still applies only keyword-regex `sanitize_error_text` (§5 below, including why Agent 6's `?token=` probe appeared clean).
4. **All 25 Fresh-03 failures now map to named returning-owner normative rules** — Agent 19 `C1, C2, C3, C4, C9, C10` (`f822a5e`), Agent 1 Appendix E `§5.2 / §5.2.3` (`15a3dd0f`), ADR-037, and Agent 22 `AC-A22-R5-1/2/3`. Fresh-03's self-audit also clarifies the exact scope gap in Agent 14's `#7455504351` "core approval binding is sound" statement (§4).

---

## 2. Mandatory execution record (Issue #78 §5) — counts NEVER pooled

### 2.1 Environment, clean-venv recipe and import attestation

- **Runtime:** CPython `3.11.2`, pytest `9.2.0`, SQLite `3.40.1`, `Linux-6.1.158+-x86_64-with-glibc2.36`.
- **Fresh venv recreated from scratch this session** (`/tmp` does not persist across sessions):
  ```bash
  python3 -m venv /tmp/fresh03-venv
  /tmp/fresh03-venv/bin/python -m pip install --no-cache-dir --disable-pip-version-check "pytest==9.2.0"
  ```
  `pip freeze`: `iniconfig==2.3.1`, `packaging==26.4`, `pluggy==1.7.0`, `Pygments==2.21.0`, `pytest==9.2.0`.
  `5c505a41:pyproject.toml` has `dependencies = []`, `dev = ["pytest>=8.0"]`. **`arion` is NOT installed** in the venv (`pip show arion` → not found; `find_spec("arion")` from `cwd=/tmp` → `None`).
- **Isolation:** `git archive <sha> | tar -x -C <tmp>/src`; all 78 exported `arion/` files re-hashed with `git hash-object` and matched 1:1 to `git ls-tree -r <sha> -- arion`; single-file overlay of Fresh-03's test module only.
- **Import attestation (all green):** pre-pytest child probe, per-test autouse `FRESH03_SOURCE_ROOT` guard (41/41), and `s09` spawned `sys.executable` grandchild all resolved `arion/__init__.py` inside the export (`…/fresh03-candidate-5c505a41-r5-phase-a-5c505a413de8-iz2valtg/src/arion/__init__.py`).
- **No goal-echo confounder:** `_run_http_scenario` uses goal text `"fresh03 http presentation check"` (contains **no URL**). Every `F03_S*` marker in `s04`–`s10` enters exclusively via `step.params`, redirect `Location`, or transport exception text — never operator goal prose (addresses Agent 18's A18-R5-05 goal-echo distinction).

### 2.2 Exact commands and unpooled results

```bash
# R5-1: 38-case clean-venv reproduction on frozen 5c505a41 (blob 312cccb0…)
/tmp/fresh03-venv/bin/python docs/coordination/agent-evidence/fresh-agent-03/run_isolated_validation.py \
  --sha 5c505a413de867d485a53ad8d66da5bd097cb9c2 --label candidate-5c505a41-r5-cleanvenv \
  --classification "frozen candidate 5c505a41 — Round 5 Phase A clean-venv reproduction check (LOCAL pytest, NOT CI)"

# R5-2: 41-case Round-5 Phase-A gate on frozen 5c505a41 (blob ed333d7f…)
/tmp/fresh03-venv/bin/python docs/coordination/agent-evidence/fresh-agent-03/run_isolated_validation.py \
  --sha 5c505a413de867d485a53ad8d66da5bd097cb9c2 --label candidate-5c505a41-r5-phase-a \
  --classification "frozen candidate 5c505a41 — Round 5 Phase A 41-case gate (LOCAL pytest, NOT CI)"

# R5-3: UNFROZEN Phase-B implementer feedback ONLY on Agent 6 commit 3fd5c037… (7 HTTP cases; NOT a candidate run)
cd <git-archive-export-of-3fd5c037fd56fff493bf2ee8dfff0e26e98fadcf + Fresh-03 single-file overlay>
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=<export> FRESH03_SOURCE_ROOT=<export> \
  /tmp/fresh03-venv/bin/python -m pytest -o addopts= -p no:cacheprovider -ra -v \
  tests/independent/fresh-03/test_approval_boundary_adversarial.py \
  -k "test_f03_s07 or test_f03_s08 or test_f03_s09 or test_f03_s10"
```

| Run | Source SHA (40-hex) | Classification | Exit | Collected | PASS | FAIL | Err | Skip | XFail | Time | Evidence (`docs/coordination/agent-evidence/fresh-agent-03/`) |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| R5-1 | `5c505a413de867d485a53ad8d66da5bd097cb9c2` | Frozen candidate, 38-case clean-venv check | 1 | 38 | 16 | 22 | 0 | 0 | 0 | 5.427s | `approval-boundary-candidate-5c505a41-r5-cleanvenv-5c505a413de8.{log,json,junit.xml}` |
| **R5-2** | `5c505a413de867d485a53ad8d66da5bd097cb9c2` | **Frozen candidate, 41-case Phase-A gate** | **1** | **41** | **16** | **25** | **0** | **0** | **0** | **5.09s** (runner 5.487s) | `approval-boundary-candidate-5c505a41-r5-phase-a-5c505a413de8.{log,json,junit.xml}` |
| R5-3 | `3fd5c037fd56fff493bf2ee8dfff0e26e98fadcf` | **UNFROZEN** Phase-B feedback (`arion/` tree `3e0fd098…`) — **NOT candidate** | 1 | 7 (34 deselected) | 5 | 2 | 0 | 0 | 0 | 0.91s | `phase-b-feedback-3fd5c037-http-hygiene.{log,junit.xml}` |

R5-1 reproduces Round 3's 38-case result **node-for-node** (`38/38` verdict diffs = `{}`). R5-2 preserves all 38 verdicts (`diffs = {}`) and adds 3 FAILs (`s10` × 3). A discarded intermediate `s10` draft asserted `transport.calls == [initial]` (list) and failed on retry attempt #2 before reaching the leak check; fixed to `set(transport.calls) == {initial} and len(transport.calls) >= 1` and re-run — only the final `ed333d7f…` artifacts above are reported.

---

## 3. Triage & minimal acceptance criteria (mapped to returning-owner contracts)

All 41 nodes, their per-SHA alignment and full node IDs are in `approval-boundary-matrix.md`. Below, **CONFIRMED** = failing on frozen `5c505a41` in Fresh-03's isolated run; second-agent reproduction is noted where present.

| Finding / Fresh-03 nodes (count) | Status on `5c505a41` | Normative rule & returning owner | Exact `5c505a41` root cause (read-only) | Minimal acceptance criterion (must flip listed nodes to PASS on one new SHA) | Controls that must stay PASS |
| --- | --- | --- | --- | --- | --- |
| **F03-01** — non-primary userinfo & URL presentation (`s04`, `s06` — 2) | **FAIL / CONFIRMED** (Fresh-03; not yet independently rerun by Agent 14) | ADR-037; Agent 19 C1/C3; Agent 14 denial provenance | `resource_identifiers.py:99-112` `present_resource_reason` replaces **one** `exact` string; `engine.py:1770-1781` & `:5272-5283` pass only primary `request.resource`, and emit `decision.to_dict()` raw into `permission.denied`. Summary `engine.py:3182-3186` renders primary only. `_url_display` (`:34-50`) already strips userinfo/query/fragment when called. | (a) Scrub **every** `ResolvedResource(kind, value)` in `request.resources` from `decision.reason`/`step.error` **and** from `AuthorizationEventDetails` / `permission.checked` / `permission.denied` payloads before any sink write; `USER:PW` appears in 0 non-execution sinks. (b) Summary names every role (`source`, `dest`, `fetch`) in declared order with redacted display for URLs. | `s05` (primary userinfo denial scrubbed), `c03` (redacted-URL mutation re-prompts without leak) |
| **F03-07 + peer extension** — HTTP `CapabilityError` URL secrets (`s07a`, `s07b`, `s08`, `s10[malformed]`, `s10[oserror]`, `s10[capability_error]` — 6) | **FAIL / CONFIRMED** — independently reproduced by **Agent 18** (A18-R5-01/02) & **Agent 22** (A22R5-01…06, 09, 10) | ADR-037; **Agent 22 AC-A22-R5-1 & AC-A22-R5-2** (Fresh-03 concurs) | `http.py:250-252`, `:258-261`, `:266`, `:299` embed `{target!r}`/`{url!r}`; `:241-244` re-raise/wrap transport exceptions verbatim; `engine.py:5889-5907` applies `sanitize_error_text(exc, max_length=500)` (keyword regex only) and repeats `exec_error` in `step.retrying`. | **Both layers required:** (1) `HttpGetCapability` error messages render known URLs via `present_resource("url", …).display`; **(2)** `engine.py:5893` applies a URL-aware scrub (parse `https?://…` tokens in arbitrary error text → `present_resource("url", tok).display`, stripping query/fragment/userinfo even when the URL came from a transport exception or another capability) before `exec_error` reaches retries, events or state. Zero query name/value/fragment in all 8 non-execution sinks for all 6 vectors; refused targets never fetched. | `s09` (200 OK: `url == "…/ok?[query omitted]#[fragment omitted]"`, exact URL only in `params`, 0 leaks); F08 off-policy non-fetch |
| **F03-03** — ordered role-set drift (`r01`–`r05`, `r07` — 6) | **FAIL / CONFIRMED** (Fresh-03; Agent 19 `f822a5e` recommends Fresh-03's 3–4-role matrix as the release gate; PR #54 `3f4c711` passed all 6 on its non-canonical tree) | **Agent 1 Appendix E §5.2** + **Agent 19 C3/C4** | `engine.py:5564-5600` binds primary presentation + `params_digest` + `srp` values only; ordered non-primary `(role, kind, display, redacted)` absent. | Approval fingerprint binds ordered `"resources"` `[{role, resource_kind, **present_resource(kind, value).metadata()}]` for **all** declared roles in declared order; reorder (`r01`,`r02`), param→role promotion (`r03`), demotion (`r04`), kind change (`r05`) and 3rd-role retarget (`r07`) requeue **before** capability dispatch, with the fresh summary naming all roles. Unresolved roles preserved explicitly (never silently dropped). **No `PlanStep.__init__` monkeypatch** (Appendix E §3.1). | `p01`, `p02` (unchanged 3-role resumes once across restart; param/SRP key order does not invalidate), `r06`, `c01`–`c03` |
| **Legacy multi-role primary-only** (`l04`, `l05`, `l06`, `l09` — 4) | **FAIL / CONFIRMED** (Fresh-03; PR #54 passed all 4) | **Agent 1 Appendix E §5.2.3** + Agent 19 C3/C4 | `engine.py:5608-5616` `stored in (self._authz_fingerprint(request), self._legacy_authz_fingerprint(request))` accepts primary-only legacy shapes regardless of role count. | Legacy primary-only fingerprint accepted **iff** the live request has **exactly 1 live declared resource role**, matching `params_digest`, and equal primary presentation; if ≥2 roles are declared (or any non-primary role exists, even unresolved), primary-only / stripped-`resources` records **must re-prompt and never execute** (in-memory `l04`–`l06` and durable SQLite `l09`). Agent 1/14 to confirm 0-role legacy behavior stays fail-closed (`l07`). | `l01`, `l02`, `l03`, `l07`, `l08` (single-role legacy accept / pre-F07 missing-digest reject / 0-role fail-closed / durable single-role resume) |
| **F03-04** — operator summary (`s01`, `s02`, `s03` — 3) | **FAIL / CONFIRMED** — spoofing & truncation independently confirmed by **Agent 19** (F19-15 HIGH, F19-16 MED-HIGH, F19-3) | **Agent 19 C1, C2, C3, C10** + Appendix E §5.2 | `engine.py:3181-3186` + `:3199` builds unquoted primary-only string and slices `summary[:300]`, cutting mid-field and dropping real `(scope,risk)`. | Render from structured `ApprovalRequest.resources`; quote/escape values so `) (scope=…, risk=…) (` in a value cannot forge fields and real `(scope=<authz>, risk=<authz>)` trailer is always intact; >300-char inputs reserve every role **name** + trailer and elide **values** with an explicit marker (or fail closed per C10) — never silently drop a role or split a quoted token. | `p01`/`p02`/`l08` normal approvals still resume once |
| **F03-02** — post-approval safety-condition weakening (`v01`, `v02`, `v05` — 3) | **FAIL / CONFIRMED** — **Agent 19 F19-17 (HIGH, blocking)** confirms; `v02` also co-specified by **Fresh-11 AC-3** | **Agent 19 C4** (+ Fresh-11 AC-3 / Agent 11 declaration audit) | `engine.py:5565-5587` fingerprint omits resolved verification policy/args, `trusted_verification`, `retry_safe`, `idempotent`, `reversible`. Threat model: fresh engine process on same SQLite DB after capability/plugin registry declaration changes while approval is pending. | Bind resolved verification policy + args, `trusted_verification`, and `retry_safe`/`idempotent`/`reversible` into the approval fingerprint (or fail closed on any security-relevant registry drift). Weakening `write_verified`→`non_empty` with wrong `size=999` (`v01`), withdrawing retry/idempotence/reversibility (`v02`), or withdrawing trust in the active policy (`v05`) requeues **before** capability dispatch. Binding `trusted_verification` in the fingerprint closes `v05` pre-dispatch without conflicting with Appendix E §5.1 C-3's post-hoc UNVERIFIABLE rule. | `v03` (SRP set expansion invalidates), `p01` (unchanged spec resumes without re-prompt) |
| **`v04`** — delegation chain rebinding (1) | **FAIL / CONFIRMED** (Fresh-03; Agent 19 C9 cites `v04` as its motivating case, marked INCONCLUSIVE only because Agent 19 did not execute it) | **Agent 19 C9** (awaiting Agent 14/19 explicit sign-off on same-user/different-delegate reuse) | `engine.py:3201` stores `actor_chain` on `ApprovalRequest`; `_fingerprint_matches` (`:5608`) and consumption (`:3174`, `:5328`) never compare resuming `request.actor.chain` to approved chain. | Under `allowed_agents={"user:alice"}`, approval granted to `user:alice → agent:trusted` must **not** authorize resume by `user:alice → agent:untrusted`: re-prompt (or deny per Agent 14/19 ruling) and never execute; `b.txt` stays `ORIGINAL:b.txt`. Single-command reproducer for Agent 19/14 in §6. | Unchanged `actor_chain` resumes normally (`p01`) |
| **Optional-step & baseline controls** (`p01,p02,r06,c01,c02,c03,v03,s05,s09,o01,o02,l01,l02,l03,l07,l08` — 16) | **PASS (16/16)** | Regression guards | — | Must remain **16/16 PASS** after remediation. Any fix that turns a control red is rejected (aligns with Fresh-12 `#7455497787` regression-guard rule). `o02` remains Fresh-03's guard that `PlanStep.required` is not an authorization input unless Agent 14 rules otherwise in writing. | all 16 |

**Adjacent code-audit note for Agent 6 (not counted in the 25 failures):** `engine.py:1491-1493` and `:1659-1673` (`_fail_lock_wait_timeout` + `MutationLockTimeoutError` caught at `:5677`) also persist raw `{resource!r}` and `sanitize_error_text` without `present_resource`. Shipped mutation locks currently key on `filesystem:path` (not URLs), so no URL leak is claimed there today; if lock keys ever cover URLs, the same ADR-037 presentation rule must apply.

---

## 4. Peer reconciliation (who confirmed what on `5c505a41`)

| Peer | Publication | Reconciliation with Fresh-03 |
| --- | --- | --- |
| **Agent 18** | PR #46 `#7455533220` / `#7455538128`, commit `5b3d8d3…` | **REPRODUCED & EXTENDED F03-07** (`s07a/b`, `s08`, `s09` control) + added `s10/s11/s12`. Fresh-03 adopted those 3 vectors as `test_f03_s10_…` with credit. Agrees containment holds (post-refusal hygiene defect, not bypass). |
| **Agent 22** | Report `agent-22-round5-http-semantics-and-redirect-redaction.md` (`106df190…`) | **REPRODUCED F03-07** with independent 10-gate module (2 PASS / 8 FAIL); same 8 sinks; `AC-A22-R5-1/2/3` adopted by Fresh-03. Also proved editable-install vs uninstalled export agree for HTTP gates. **Tooling note:** Agent 22's PR comments `#7455521557` (PR #74), `#7455520031`/`#7455612381` (PR #57) and `#7455613820` (PR #62) posted the literal text `@/tmp/a22_*.md` instead of file contents — use `gh pr comment <n> --body-file /tmp/a22_*.md` or `gh api … -F body=@/tmp/a22_*.md`. Fresh-03 read the full report from git instead. |
| **Agent 19** | PR #58 `#7455554824`, commit `f822a5e` | **CONFIRMED F03-02 → F19-17** and **F03-04 → F19-15/16 (+F19-3)**; **REJECT** as release. Explicitly recommends **Fresh-03's 3–4-role matrix as the release gate** over Agent 19's 2-role floor. Marks `r01`–`r05` and `v04` INCONCLUSIVE only because not executed by Agent 19 (one-command reruns provided in §6). F19-13/14 (`non_empty` accepted-but-unsatisfiable on mutating actions) is noted for Agent 6/14; Fresh-03 does not double-count it in its 25 failures. |
| **Agent 14** | PR #37 `#7455504351`, commit `2cbdcea0…` | Agent 14's `test_issue61_f07b_resource_retargeted_approval_rejected` verifies **value retargeting under an unchanged role declaration** — equivalent to Fresh-03's **`r06` / `c01`–`c03`, which also PASS on `5c505a41`**. Fresh-03 agrees value-retarget binding works on `5c505a41`. However, "core approval binding … is sound" and "PASS / CONDITIONALLY READY" do **not** cover Agent 14's Issue #78 §3 assignment (*complete resource-role sets, delegation, stale approvals*): Agent 14's suite has no cases for ordered role-set drift (`r01`–`r05`), multi-role legacy primary-only (`l04`–`l06`,`l09`), safety-condition drift (`v01/v02/v05`), or `actor_chain` rebinding (`v04`). Fresh-03 requests Agent 14 review those 14 nodes against Appendix E §5.2/§5.2.3 and Agent 19 C4/C9 before Phase C. Also note: on `5c505a41` Agent 14 had 1 **strict-xfail XPASS → exit 1** (expected, fixed deriver defect), not a green exit 0. |
| **Fresh-11** | PR #69 `#7455484130`, commit `26df9db3…` | Fresh-11 **AC-3** independently requires binding `retry_safe`/`idempotent`/`reversible` into the approval fingerprint — Fresh-03 `v02` is the approval-side executable test for AC-3. Fresh-11 owns mid-run retry gating (`engine.py:5899`); Fresh-03 claims only approval-fingerprint drift (`v02`). |
| **Fresh-12** | PR #67 `#7455497787`, commit `c7ab16d0…` | Owns operator-state/API surface (`ApprovalRequest.to_dict`, orphaned/expired/cancelled rows, CLI TTL). No overlap with Fresh-03's 41 nodes; Fresh-03 adopts Fresh-12's rule that all existing PASS controls must stay green. |
| **Agent 6** | PR #62 `#7455581607`, increment `3fd5c037…` | See §5: static `http.py` raise sites fixed; engine boundary still open on 2 transport vectors; "persistence: not reproduced" was a `?token=` keyword-regex artifact. |
| **Agent 28** | PR #55 `#7455521113`, commit `10c93f56…` | HOLD maintained; all Fresh findings still REPORTED — not verified by Agent 28; no new candidate SHA and no CI exist. |

---

## 5. Phase-B implementer feedback to Agent 6 (unfrozen `3fd5c037…` — NOT a candidate verdict)

**Why Agent 6's probe concluded "Persistence: not reproduced":** Agent 6 tested `?token=SUPERSECRETTOKEN#frag`. On unmodified `5c505a41`, `sanitize_error_text` uses `_SENSITIVE_ASSIGNMENT` (`[^\s,;]+` after `token=`), which happens to match the keyword `token`:

```text
IN : redirect escaped allowed origin: 'https://evil.example.invalid/landing?token=SUPERSECRETTOKEN#frag' (initial 'https://a.example.invalid')
OUT: redirect escaped allowed origin: 'https://evil.example.invalid/landing?token=<redacted> (initial 'https://a.example.invalid')
IN : redirect escaped allowed origin: 'https://evil.example.invalid/landing?receipt=SUPERSECRETVALUE#frag' (initial 'https://a.example.invalid')
OUT: redirect escaped allowed origin: 'https://evil.example.invalid/landing?receipt=SUPERSECRETVALUE#frag' (initial 'https://a.example.invalid')
```

For `?token=…`, the regex swallowed the value, the `#fragment` **and even the closing single quote** — making the stored error look redacted while corrupting the diagnostic. Any non-keyword query name (`receipt=`, `sig=`, `X-Amz-Credential=`, arbitrary names — all forbidden by ADR-037) and standalone fragments pass through **verbatim**.

**Isolated run on exact commit `3fd5c037fd56fff493bf2ee8dfff0e26e98fadcf` (`arion/` tree `3e0fd098840a4499d0517332589d7a70deddde88`, 78/78 blobs verified; Fresh-03 blob `ed333d7f…`):**

| HTTP-hygiene node | `5c505a41` | `3fd5c037` (unfrozen feedback) |
| --- | --- | --- |
| `s07[containment_escape-…]`, `s07[policy_boundary_f08-…]`, `s08` | FAIL | **PASS** (fixed by `_safe_url` at `http.py` raise sites) |
| `s10[malformed_redirect_target]` | FAIL | **PASS** (fixed at `:316`) |
| `s09` (200 OK control) | PASS | **PASS** |
| `s10[transport_wrapped_oserror]` | FAIL | **FAIL** — `:257-260` `present_resource_reason(f"http get failed: {exc}", "url", current)` replaces only `current`, not the query-bearing URL embedded inside `{exc}` |
| `s10[transport_capability_error]` | FAIL | **FAIL** — `:254-255` `except CapabilityError: raise` re-raises transport text verbatim (reproduced with shipped `FakeTransport`'s own `no route for {url}` at `:132`) |

Both remaining failures persist query name, value and fragment in **all 8 sinks**: `jsonl_log['capability.executed','error','step.retrying','task.failed']`, `audit_events.detail(4)`, `scheduler_work.error(1)`, `scheduler_events.reason(1)`, `scheduler_events.detail(1)`, `episodic_memories.failures(1)`, `reflections.what_failed(1)`, `tasks.error_fields`.

**Minimal completion for AC-A22-R5-2:** keep `3fd5c037`'s source-level `_safe_url` hardening **and** add a URL-aware scrub at `engine.py:5893` (before `exec_error` is used for retries/events/state) that finds `https?://` URL substrings inside arbitrary `CapabilityError` text and replaces each with `present_resource("url", url).display` (bounded, one-line, preserving surrounding diagnostic text). This closes transport-supplied errors, `FakeTransport` missing-route errors, and any other capability that puts a URL in `CapabilityError`, without touching execution `params`. No new candidate verdict is issued here — Agent 1 must freeze a new SHA first.

---

## 6. Exact one-command reproducers for returning owners (frozen `5c505a41`)

After fetching `candidate/reliability-2026-12-05` and checking out Fresh-03's PR #74 head (or copying only `tests/independent/fresh-03/test_approval_boundary_adversarial.py` into a `git archive` export of `5c505a41` with `PYTHONPATH=<export>` and `FRESH03_SOURCE_ROOT=<export>`):

```bash
# Agent 19 / Agent 14 — flip C9 (v04) from INCONCLUSIVE to reproduced/contradicted:
python -m pytest -o addopts= -p no:cacheprovider -v \
  tests/independent/fresh-03/test_approval_boundary_adversarial.py -k "test_f03_v04_"

# Agent 19 / Agent 14 — ordered role-set + multi-role legacy gates (10 nodes):
python -m pytest -o addopts= -p no:cacheprovider -v \
  tests/independent/fresh-03/test_approval_boundary_adversarial.py \
  -k "test_f03_r01 or test_f03_r02 or test_f03_r03 or test_f03_r04 or test_f03_r05 or test_f03_l04 or test_f03_l05 or test_f03_l06 or test_f03_l09"

# Agent 14 — non-primary userinfo denial hygiene (F03-01; s05 is the passing primary control):
python -m pytest -o addopts= -p no:cacheprovider -v \
  tests/independent/fresh-03/test_approval_boundary_adversarial.py \
  -k "test_f03_s04 or test_f03_s05 or test_f03_s06"
```

Any PASS by skip/xfail/uncollected/wrong-tree import is invalid; `FRESH03_SOURCE_ROOT` hard-fails on foreign `arion`.

---

## 7. Phase-C exit gate (Fresh-03's lane) & files inspected

**Fresh-03 will move its lane to PASS only when, on one Agent-1-designated immutable candidate SHA:**
1. Fresh-03's **41-case** module (`ed333d7f…` or a strict superset with existing test defs unchanged) reports **41 collected / 41 passed / 0 failed / 0 errors / 0 skipped / 0 xfailed, exit 0**, with all `arion/` blob OIDs verified and parent/child import attestation green;
2. The 14 unmodified shipped approval/F07/F08/presentation/boundary files (**171** tests on `5c505a41`) pass on the same SHA;
3. Same-SHA peer independent gates pass (Agent 19 approval-safety contract incl. F19-17, Agent 14 multi-role/delegation review, Agent 18 & Agent 22 HTTP redaction gates, Fresh-11 retry/declaration gates, Fresh-12 operator-state gates);
4. A real GitHub Actions run passes on that exact SHA (Agent 27) and Agent 28 issues the release verdict.

**Files inspected read-only on `5c505a41`:** `arion/orchestration/engine.py` (`:1475-1498`, `:1652-1674`, `:1758-1845`, `:3174-3205`, `:5258-5290`, `:5539-5695`, `:5885-5935`), `arion/capabilities/http.py` (`:29`, `:122-137`, `:210-320`), `arion/resource_identifiers.py` (`:35-112`), `arion/orchestration/resource_set.py` (`:60-103`), `arion/observability/error_boundary.py` (`:44-95`), `tests/test_f08_redirect_policy_boundary.py`, `docs/adr/ADR-062-capability-declaration-contract.md`, `pyproject.toml`; plus peer reports cited in §4 and Agent 6's `3fd5c037` diff (`arion/capabilities/http.py` only).

**Production-change statement:** **NONE.** Changes in Round 5 are confined to Fresh-03's own test module (default-only helper kwarg + appended `s10` test), this Phase-A report, `approval-boundary-matrix.md`, and Fresh-03 evidence/submission files. Zero edits to `arion/**`, shipped `tests/**`, `conftest.py`, `.github/**`, ADRs or other agents' files; no merges, force-pushes, frozen-ref moves or permission-change requests. PR #74 stays open, draft and unmerged.
