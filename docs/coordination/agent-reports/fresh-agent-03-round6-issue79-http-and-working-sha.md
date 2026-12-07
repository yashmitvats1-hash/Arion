# Fresh-03 — Issue #79 / Round 6 (2026-12-07): HTTP credential-leak gate, working-SHA checks & cross-suite reconciliation

> **Supersedes the Round-5 gate (41 → 43 cases).** Prior records: [`fresh-agent-03-round5-phase-a-triage.md`](./fresh-agent-03-round5-phase-a-triage.md) and [`fresh-agent-03-approval-boundary-adversarial.md`](./fresh-agent-03-approval-boundary-adversarial.md).
> **Status: PRE-FREEZE WORKING-SHA FEEDBACK ONLY. Release verdict: HOLD / NOT READY.** Phase C (on an Agent-1-frozen immutable SHA) is **NOT RUN** — no new frozen candidate exists yet; `candidate/reliability-2026-12-05` is still `5c505a413de867d485a53ad8d66da5bd097cb9c2`.

---

## 0. Mandatory publication record

| Field | Value |
| --- | --- |
| Agent | **Fresh-03** (independent validator; distinct from Agent 3; zero production-code ownership) |
| Governing work order | **Issue #79** (2026-12-06T16:47:45Z), §2 P0 *"Remove secret material from HTTP error pathways"* + PR #74 task `#7461086753` (keep Fresh-03 gate as Phase-C gate; wrapped `OSError`/`CapabilityError`; 8 sinks; arbitrary query/fragment/userinfo; coordinate Agents 14/18/19/22) |
| Fixed session branch / PR | `arena/4d945d75-arion` → [PR #74](https://github.com/yashmitvats1-hash/Arion/pull/74) → `coordination/30-agent-work-orders-2026-12-05` (open, draft, unmerged) |
| Parent commit before Round 6 | `c6468db54fbd141e55029803d297c2f71a05ed38` (verified == `origin/arena/4d945d75-arion`) |
| Report commit SHA | recorded in `docs/coordination/agent-evidence/fresh-agent-03/submission-record.md` after fast-forward push |
| Frozen refs (re-verified `2026-12-07T08:30Z`) | `main` = `77dad38ed05e4992a471f86c205a626e96ab81a0`; `candidate/reliability-2026-12-05` = `5c505a413de867d485a53ad8d66da5bd097cb9c2` — **both unmoved** |
| Tested source SHAs (unpooled) | (1) `5c505a413de867d485a53ad8d66da5bd097cb9c2`; (2) `81c013cc6d18ae88edec17097fba107dc55cf2d2` (PR #62 head, **true descendant**); (3) `eebcb07bcc24b9a4c4b9e2d4c7f2f6c9dc1ad31c` (Agent 6 P0 increment, **diverged**); (4) **ephemeral `/tmp` export** `81c013cc` + Agent 22 patch `592d3510…` (**no commit SHA** — never committed or pushed) |
| Environment | Linux x86_64 (`6.1.158+`), CPython **3.11.2**, pytest **9.2.0**, pluggy 1.7.0, SQLite **3.40.1**, git 2.39.5, gh 2.23.0; clean venv `/tmp/fresh03-venv` with **`arion` NOT installed** (`pip show arion` → not found; `find_spec("arion")` from `/tmp` → `None`) |
| Isolation & import attestation | Every run uses `git archive <SHA> \| tar -x -C <tmp>/src`, `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=<tmp>/src`, `-o addopts= -p no:cacheprovider`; `arion.__file__` asserted inside `<tmp>/src/arion/`; runner additionally verifies all **78/78** `arion/` blobs against `<SHA>:arion` |
| Local vs GitHub Actions | **100% LOCAL pytest.** REST `commits/<sha>/check-runs` = **`0`** on `5c505a41`, `81c013cc`, `eebcb07`. Local pass ≠ CI pass. |
| Production edits by Fresh-03 | **0.** No edits to `arion/**`, shipped `tests/**`, `conftest.py`, `.github/**`, `docs/adr/**`, or any peer's files. |
| Publication permission error | Issue #79 comments return `HTTP 403: Resource not accessible by integration` for session tokens (same as #61/#64/#77/#78). Published on open PR #74 + targeted PR comments via `gh api repos/.../issues/<n>/comments -F body=@<file>`. No permission escalation or owner relay requested. |

### Files owned / touched in this round (Fresh-03 namespace only)

- `tests/independent/fresh-03/test_approval_boundary_adversarial.py` — **43-case** module, blob **`c29175833cd006d317cd1d51603395b592f60e55`** (strict superset of 41-case `ed333d7f…`; **0** existing test defs modified).
- `docs/coordination/agent-reports/fresh-agent-03-round6-issue79-http-and-working-sha.md` — this report.
- `docs/coordination/agent-reports/fresh-agent-03-approval-boundary-adversarial.md` — top pointer banner updated only.
- `docs/coordination/agent-evidence/fresh-agent-03/approval-boundary-matrix.md` — added columns 7–9, `s11`×2 rows, and §C summary.
- `docs/coordination/agent-evidence/fresh-agent-03/round6-environment-and-refs.txt` — environment, `ls-remote`, `merge-base`, attestation and check-run counts.
- `docs/coordination/agent-evidence/fresh-agent-03/approval-boundary-*-r6-43case-*.{log,json,junit.xml}`, `*-peer-http-gates-a18-a22-unmodified.{log,junit.xml}`, `working-81c013cc-shipped-approval-and-retry-suites.{log,junit.xml}`, `working-eebcb07-shipped-approval-and-consumers.{log,junit.xml}`, `proposal-eval-81c013cc-plus-a22patch-*.{log,junit.xml}` — raw logs/JUnit/JSON.
- `docs/coordination/agent-evidence/fresh-agent-03/submission-record.md` — Round-6 ledger entry.

---

## 1. Ancestry & tree audit (independently verified locally; agrees with Agent 28 `#7475938948`, Agent 4 `#7475872713`, Agent 12 `#7475999135`, Fresh-01 `#7476029148`)

Commands:
```bash
git merge-base --is-ancestor 5c505a413de867d485a53ad8d66da5bd097cb9c2 <SHA>   # exit 0 = true descendant
git merge-base 5c505a413de867d485a53ad8d66da5bd097cb9c2 <SHA>
git rev-parse <SHA>^{tree} <SHA>:arion
git diff --stat 5c505a413de867d485a53ad8d66da5bd097cb9c2 <SHA> -- arion/ tests/
```

| Working commit | Parent chain | `merge-base(5c505a41, X)` | Descendant of `5c505a41`? | Commit tree | `arion/` tree | Code/tests delta vs `5c505a41` |
| --- | --- | --- | --- | --- | --- | --- |
| `81c013cc6d18ae88edec17097fba107dc55cf2d2` | `81c013cc` → `958511d3` → **`5c505a41`** | `5c505a413de8…` | **YES** (exit 0) | `7dc780ff344c1b40318f86c61d918f8e6d6ea818` | `c8a503ce6be44bc1a4603026fb60a22c73d4a4c0` | `registry.py` +25; `engine.py` +40/−9; `test_round5_retry_declaration_gates.py` +594. `http.py`, `resource_identifiers.py`, `error_boundary.py` **byte-identical** to `5c505a41`. |
| `3fd5c037fd56fff493bf2ee8dfff0e26e98fadcf` | `3fd5c037` → `ba3308ec` → `55c9f768` (diverged) | `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` | **NO** (exit 1) | `813a9e1f620de9e78c55a0372a5b44d15a02f577` | `3e0fd098840a4499d0517332589d7a70deddde88` | `http.py` only (`_safe_url`). Whole-tree diff vs `5c505a41` = 26 files (+1564/−6); `ba3308ec` matches `5c505a41`'s `arion/` tree only, **not** its root tree. |
| `eebcb07bcc24b9a4c4b9e2d4c7f2f6c9dc1ad31c` | `eebcb07` → `d0fc3f33` → `3fd5c037` → `ba3308ec` (diverged) | `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` | **NO** (exit 1) | `ea88eab955ef1c71f0b0c184cebb8494f70ff62c` | `6e6cfc3da2abaee9dbaa6c71b0cd24a364b2d003` | `http.py` +32/−6; `error_boundary.py` +6; `events.py` +1; `engine.py` +114 (effect receipts); `resource_identifiers.py` +42 (`scrub_urls`); 3 new shipped test files +623. **Does NOT contain `958511d`.** |

**Consequence:** `git read-tree` / matching `arion/` tree OIDs do **not** prove ancestry. `eebcb07` and `3fd5c037` must be **re-applied as new commits on a verified descendant of `5c505a41`** (such as `81c013cc`), never merged from the `ba3308ec` lineage. Note Agent 18's `#7475982547` called `3fd5c037` an "ancestor-verified descendant"; the local `merge-base` and Agent 28/12/Fresh-01 API+local checks all show it is **diverged** (64 behind).

---

## 2. Gate evolution: 41 → 43 cases (strict superset)

Issue #79 §2 P0 explicitly adds **userinfo** and **nested/wrapped exceptions** while requiring scheme/host/path and refusal reason to survive. Fresh-03 appended two parametrizations of one new test, **`test_f03_s11_nested_wrapped_exception_userinfo_scrubbed_and_context_kept`**:

1. `s11[nested_wrapped_userinfo_multi_url]`: a custom `FakeTransport` raises `OSError(f"proxy tunnel failed: {URLError(u1)}; fallback {u2}") from inner`, where:
   - `u1 = https://F03USER:F03PW@allowed.example:8443/tunnel?receipt=F03_RCPT&token=F03_TOK#F03_FRAG1`
   - `u2 = https://cdn.example/hop?sig=F03_SIG#F03_FRAG2`
   - Asserts **zero** occurrences of userinfo, query key names, query values, or fragments across all **8** non-execution sinks, AND asserts `"http get failed"`, `"proxy tunnel failed"`, `"https://allowed.example:8443/tunnel"`, `"https://cdn.example/hop"`, `"[query omitted]"`, `"[fragment omitted]"` **survive** in `step.error`.
2. `s11[uppercase_ipv6_query_fragment]`: `HTTPS://F03USER2:F03PW2@[2001:db8::1]:8443/a/b?X-Amz-Credential=F03_AMZ&receipt=F03_R2#F03_FRAG3` wrapped in `URLError` → `OSError`. Asserts zero leaks in all 8 sinks and that normalized `"https://[2001:db8::1]:8443/a/b"` survives.

Traps closed beyond `s07`–`s10`:
- a query/fragment-only regex leaves `USER:PW@` userinfo intact;
- a case-sensitive `https?://` regex misses `HTTPS://` or breaks bracketed IPv6 ports;
- blanket replacement with `<redacted>` destroys the refusal reason and origin+path (forbidden by Issue #79 §2 P0);
- single-URL scrubbing misses a second embedded URL (`cdn.example/hop?sig=…`).

**Non-vacuity:** `s11`×2 FAIL on both `5c505a41` and `81c013cc` with all 8 sink categories dirty:
`jsonl_log['capability.executed', 'error', 'step.retrying', 'task.failed']`, `audit_events.detail(4)`, `scheduler_work.error(1)`, `scheduler_events.reason(1)`, `scheduler_events.detail(1)`, `episodic_memories.failures(1)`, `reflections.what_failed(1)`, `tasks.error_fields`.

All 41 prior node verdicts are **byte-for-byte identical** between the 41-case and 43-case runs on both `5c505a41` and `81c013cc` (`diffs = {}`).

---

## 3. Unpooled measured results (LOCAL pytest; 0 errors / 0 skips / 0 xfails in every gate run)

### 3.1 Fresh-03 43-case gate (exact command)

```bash
/tmp/fresh03-venv/bin/python docs/coordination/agent-evidence/fresh-agent-03/run_isolated_validation.py \
  --sha <SHA> --label <label> --classification "<classification>"
# note: runner wrapper exits 0 even when pytest exits 1; pytest exit code is read from the JSON summary/log.
```

| Measured tree | Collected | Pass | Fail | Err / Skip / XFail | pytest exit | Wall (pytest) | Verdict |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `5c505a413de867d485a53ad8d66da5bd097cb9c2` (FROZEN) | 43 | **16** | **27** | 0 / 0 / 0 | 1 | 6.35s (5.97s) | **FAIL** |
| `81c013cc6d18ae88edec17097fba107dc55cf2d2` (descendant) | 43 | **17** | **26** | 0 / 0 / 0 | 1 | 6.10s (5.72s) | **FAIL** |
| `eebcb07bcc24b9a4c4b9e2d4c7f2f6c9dc1ad31c` (diverged) | 43 | **24** | **19** | 0 / 0 / 0 | 1 | 5.50s (5.15s) | **FAIL** |
| `81c013cc` + A22 patch `592d3510…` (ephemeral `/tmp` only) | 43 | **25** | **18** | 0 / 0 / 0 | 1 | 5.01s | **FAIL** (HTTP lane green) |

Exact node-ID deltas:
- `5c505a41` → `81c013cc`: **only** `test_f03_v02_retry_safety_and_idempotence_withdrawal_invalidates_approval` flips **FAIL → PASS**. `958511d` adds `idempotent`, `retry_safe`, and resolved `reversible` to `_authz_fingerprint_base` (`engine.py` around `:5570–5590`). All **16** positive/negative controls stay green (`p01, p02, r06, c01, c02, c03, v03, s05, s09, o01, o02, l01, l02, l03, l07, l08`).
- `81c013cc` → `eebcb07`: **8** Fresh-03 HTTP nodes flip **FAIL → PASS** (`s07[containment_escape…]`, `s07[policy_boundary_f08…]`, `s08`, `s10[malformed_redirect_target]`, `s10[transport_wrapped_oserror]`, `s10[transport_capability_error]`, `s11[nested_wrapped_userinfo_multi_url]`, `s11[uppercase_ipv6_query_fragment]`); **`v02` flips PASS → FAIL** because `eebcb07` lacks `958511d`. All 16 controls stay green (`s09` HTTP-200 control included → **Fresh-03 HTTP lane is 9/9 PASS on `eebcb07`**).

### 3.2 Unmodified peer HTTP gates (Agents 18 & 22) — run by Fresh-03 on each exact export

Peer module pins (copied byte-for-byte into `/tmp` exports; zero edits):
- Agent 18 (`origin/arena/c30ecd6a-arion` @ `6dff21a7fc4f9c666d8532fb828ac74af1912e1e`): `tests/independent/agent-18/test_agent18_redirect_secret_persistence.py`, blob **`b8bac96ceb42c7c94be61091fd5b8aad554552ac`** — **15** nodes.
- Agent 22 (`origin/arena/c1c7c4b5-arion` @ `eef05c3a281cf314a7d62a493a19c3a78fd12585`):
  - `tests/independent/agent-22/test_round5_http_redirect_redaction.py`, blob **`513cb0f916ec3c19cd8cd3405bf197b5b2143aed`** — **10** nodes;
  - `tests/independent/agent-22/test_round6_http_secret_matrix.py`, blob **`45d763a2dff3ffe1b0e22345b994a415e01ea4e0`** — **12** nodes.

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$EXPORT" ARION_EXPECT_SOURCE="$EXPORT" ARION_EXPECTED_SOURCE_ROOT="$EXPORT" \
  /tmp/fresh03-venv/bin/python -m pytest -o addopts= -p no:cacheprovider -ra \
  tests/independent/agent-18/test_agent18_redirect_secret_persistence.py \
  tests/independent/agent-22/test_round5_http_redirect_redaction.py \
  tests/independent/agent-22/test_round6_http_secret_matrix.py
# (for the combined 46-gate run on the patched export, Fresh-03's module was also overlaid and selected with:
#  -k "f03_s07 or f03_s08 or f03_s09 or f03_s10 or f03_s11 or a18 or a22")
```

| Measured tree | Fresh-03 HTTP (9) P/F | Agent 18 (15) P/F | Agent 22 R5 (10) P/F | Agent 22 R6 (12) P/F | **Combined 46 HTTP gates** | Exit | Time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `5c505a41` | 1 / 8 | 6 / 9 | 2 / 8 | 5 / 7 | **14 PASS / 32 FAIL** | 1 | 3.04s (peers) |
| `81c013cc` | 1 / 8 | 6 / 9 | 2 / 8 | 5 / 7 | **14 PASS / 32 FAIL** | 1 | 2.92s (peers) |
| `eebcb07` | **9 / 0** | **15 / 0** | **9 / 1** | **12 / 0** | **45 PASS / 1 FAIL** | 1 | 2.83s (peers) |
| `81c013cc` + A22 patch `592d3510…` † | **9 / 0** | **15 / 0** | **10 / 0** | **12 / 0** | **46 PASS / 0 FAIL** | **0** | 3.65s |

### 3.3 The single cross-suite conflict on `eebcb07`: `test_a22r5_08`

On `eebcb07`, **45 of 46** HTTP gates pass. The lone failure is:
`tests/independent/agent-22/test_round5_http_redirect_redaction.py::test_a22r5_08_sanitize_error_text_alone_preserves_query_and_fragment_tokens`

Failure text:
```
AssertionError: sanitize_error_text unexpectedly redacted a token; re-derive whether it can serve as the URL control:
  redirect target rejected by the policy url boundary:
  'https://allowed.example/x?[query omitted]#[fragment omitted]' (initial 'https://allowed.example')
```

Root cause: `a22r5_08` is a **Round-5 baseline characterization control** proving that unpatched `sanitize_error_text` alone does *not* scrub arbitrary query names. `eebcb07` calls `scrub_urls(text, max_chars=max_length)` **inside `sanitize_error_text`** (`arion/observability/error_boundary.py:97–101`). That is safe for secrets, but it flips `a22r5_08`'s baseline assumption.

**Two clean resolutions (Agent 6 + Agent 22 to pick one):**
- **Option A (zero test changes; already measured 46/46):** keep `sanitize_error_text` as the lexical/bounding helper and compose `scrub_urls(sanitize_error_text(exc, max_length=500))` at the engine error boundary (`engine.py` `exec_error` and unexpected-exception `step.error`), exactly as Agent 22's patch `592d351042805fab4ed548113b03820cd458e67f` does. Fresh-03 verified this patch applies onto `81c013cc` with `patch -p1` (hunks at offsets 1–22 lines; hunk 3 fuzz 1) and passes **46/46 HTTP gates + 495/495 shipped consumers**.
- **Option B (keep `scrub_urls` inside `sanitize_error_text`):** Agent 22 re-scopes `a22r5_08` to pin the inner lexical helper (before URL scrubbing) or updates its stated contract to the new combined boundary, with an explicit non-vacuity control that `scrub_urls` *does* redact arbitrary query names. Fresh-03 takes no position on Agent 22's internal helper API; either option satisfies all 8-sink secrecy requirements.

**Additional defence-in-depth note (non-blocking for engine sinks):** both `eebcb07` (`http.py:254`) and A22's patch leave `except CapabilityError: raise` inside `HttpGetCapability.get` as a verbatim passthrough. Transport-supplied `CapabilityError`s are scrubbed downstream at the engine boundary (so all 8 sinks are clean), but a direct caller of `HttpGetCapability.get()` outside the engine would still receive raw URL text. Changing that branch to `except CapabilityError as exc: raise CapabilityError(scrub_urls(str(exc))) from exc` closes direct-capability leaks too.

### 3.4 Unmodified shipped approval & direct-consumer controls (ZERO Fresh-03 overlay)

14 shipped approval/F07/F08/presentation/boundary files = **171** tests (`test_f07_approval_payload_binding`, `test_fingerprint_hardening`, `test_resource_presentation`, `test_approval`, `test_approval_queue`, `test_approval_api`, `test_approval_expiry`, `test_approval_compatibility_fencing`, `test_atomic_approval`, `test_goal_approval`, `test_write_authorization`, `test_authz_resource_set`, `test_boundary_every_resource`, `test_f08_redirect_policy_boundary`).

| Measured tree | Scope | Collected | Pass | Fail / Err / Skip / XFail | Exit | Time | Verdict |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| `81c013cc` | 171 approval + `test_round5_retry_declaration_gates.py` (17) | 188 | **188** | 0 / 0 / 0 / 0 | **0** | 15.29s | **PASS** |
| `eebcb07` | 171 approval + A6 `test_r6_*` / `test_round5_http_error_redaction.py` + all direct shipped consumers (`git grep` for `HttpGetCapability\|StdlibHttpTransport\|sanitize_error_text\|present_resource\|resource_identifiers`) | 490 | **490** | 0 / 0 / 0 / 0 | **0** | 36.78s | **PASS** |
| `81c013cc` + A22 patch † | 188 (above) + all direct shipped consumers (28 unique files incl. `test_sensitive_error_boundary`, `test_http_engine_path`, `test_url_boundary`, `test_f04_http_status_verification`, `test_canonical_outcome_contract`, `test_observation_retention`) | 495 | **495** | 0 / 0 / 0 / 0 | **0** | 38.34s | **PASS** |

Fresh-03 also attempted a full `pytest tests --ignore=tests/independent` on the patched export; it exceeded the 180s sandbox command timeout and was **discarded** (partial JUnit deleted; **NOT RUN / INCONCLUSIVE** — never cited). Agent 6 reported full shipped suite `2815 passed, 3 skipped` on `eebcb07` (249s), and Agent 22 reported `2874 passed, 3 skipped` on frozen `5c505a41` + Round-4/Round-5 patches; Fresh-03 does not pool or re-claim those counts.

---

## 4. Recommended integration order for Agent 6 & Agent 1 (unblocks HTTP P0 on a true descendant)

No single existing working commit satisfies both P0 increments today:
- `81c013cc` is a **true descendant** with `958511d` (`v02` PASS) but **zero** HTTP redaction (`14/46` HTTP gates pass).
- `eebcb07` has HTTP redaction + effect receipts (`45/46` HTTP gates pass) but is **diverged** (`merge-base 8e490eff`) and regresses `v02` (`PASS → FAIL`).

Concrete path to a single Agent-1-designated descendant:
1. Start from verified descendant `81c013cc6d18ae88edec17097fba107dc55cf2d2` (parent chain `81c013cc → 958511d → 5c505a41`; `arion/` `c8a503ce…`).
2. Re-apply onto that descendant (new commits — **no merge from `ba3308ec`/`3fd5c037`/`eebcb07` lineage**):
   - HTTP scrubbing: either Agent 22's `agent22-round5-redirect-redaction-5c505a41.patch` (blob `592d351042805fab4ed548113b03820cd458e67f`, measured **46/46 HTTP + 495/495 shipped**), or `eebcb07`'s `resource_identifiers.py`/`http.py`/`error_boundary.py` delta with the `a22r5_08` reconciliation agreed with Agent 22. Optional: scrub the `except CapabilityError` passthrough in `http.py` too.
   - `eebcb07`'s P0-A effect-receipt delta in `engine.py` + `events.py` (reconciled with `958511d`'s `retry_ok` changes around `engine.py:5784–6056`; Agent 6 + Agents 10/23/25/Fresh-11 own replay acceptance).
3. Close the **18 remaining non-HTTP Fresh-03 failures** below before freeze — **Issue #79's P0 gate requires Fresh-03 43/43 (and shipped + peer gates) on one frozen SHA**, so these automatically gate Agent 19's "unassigned" F19-15, F19-16, F19-3 (`#7475933630`) and the remainder of F19-17 *(line numbers below are on frozen `5c505a41`; `958511d` shifts `engine.py` by ~+10 lines)*:
   - **`r01, r02, r03, r04, r05, r07` (6) — F03-03 / F19-3:** bind the **ordered** non-primary role set (`{role, resource_kind, **present_resource(kind, value).metadata()}`) into the approval fingerprint (`engine.py:5564–5616`), with **no** `PlanStep.__init__` monkeypatch.
   - **`v01, v05` (2) — F03-02 / F19-17 remainder:** bind resolved `verification` policy (`write_verified` vs `non_empty`) and `trusted_verification` alongside `idempotent`/`retry_safe`/`reversible`.
   - **`v04` (1) — F03-05 / A19 C9:** compare stored `actor_chain` (stored at `:3201`, never compared at `:5608`) on approval reuse, or obtain an explicit Agent 14/19 contract ruling if delegation inheritance is intended.
   - **`s01, s02, s03` (3) — F03-04 / F19-15 / F19-16:** replace unquoted primary-only `summary[:300]` (`:3199`) with an unbounded (or non-dropping), delimiter-safe/quoted structured summary containing **every declared role in declared order**.
   - **`s04, s06` (2) — F03-01:** scrub **every** declared role's URL (not just primary) in denial/presentation reasons (`resource_identifiers.py:99`, `engine.py:1770`, `:5272`) and apply userinfo denial consistently to non-primary URL roles.
   - **`l04, l05, l06, l09` (4) — legacy multi-role bypass:** at `:5608–5616`, accept a primary-only legacy fingerprint **only** when exactly **1** live declared role exists and `params_digest` matches (Appendix E §5.2.3).
4. Agent 1 freezes one immutable descendant SHA → Fresh-03 runs **43/43** + unmodified A18 (15) + A22 (22) + 171 shipped approval tests + import attestation on that exact SHA; real GitHub Actions must run on it; Agent 28 issues verdict only after freeze + Actions.

---

## 5. Phase-C gate status summary (Issue #79 §4)

| Gate | Frozen `5c505a41` | New frozen candidate SHA |
| --- | --- | --- |
| Fresh-03 43/43 ordinary PASS + 78-blob import attestation | **FAIL** (16P / 27F) | **NOT RUN** — no new frozen SHA designated |
| Agent 18 15/15 + Agent 22 R5 (10/10) + R6 (12/12) ordinary PASS | **FAIL** (13P / 24F) | **NOT RUN** |
| Shipped 171 approval tests PASS | PASS (R3: 171P / 0F; `81c013cc` 188/188; `eebcb07` & patched export 490–495/495 incl. 171) | **NOT RUN** on frozen SHA |
| Real GitHub Actions run on tested SHA | **0 check-runs** | **NOT RUN** |
| Agent 28 verdict | HOLD / NOT READY (`#7475936260`) | Evaluates only after freeze + Actions |

**Fresh-03 Round-6 conclusion:** **HOLD / NOT READY.** The HTTP credential-leak P0 is **solved in design and proven locally** (46/46 HTTP gates pass when structural URL scrubbing is composed at the engine boundary on top of `81c013cc`), but it is not yet committed on a true descendant together with `958511d`, and 18 non-HTTP approval-boundary gates remain red.
