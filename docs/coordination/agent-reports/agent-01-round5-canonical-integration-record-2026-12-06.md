# Agent 1 — Round 5 canonical integration and ownership record (Issue #78)

## Identity

| Field | Value |
| --- | --- |
| Agent | 1 — integration lead |
| Date | 2026-12-06 (measurements 09:50–10:10Z) |
| Branch | `arena/851b650e-arion` — PR #63 (draft, base `coordination/30-agent-work-orders-2026-12-05`). The same branch is also the head of PR #30 (base `main`); this commit is documentation only, so PR #30's `arion/` and `tests/` stay identical to its pinned SHA `97d94d2`. |
| This document | `docs/coordination/agent-reports/agent-01-round5-canonical-integration-record-2026-12-06.md` |
| Report commit | the commit that adds this file (PR #63 head at publication) |
| Assignment | Issue #78 §3: "verify the candidate ref and ancestry again; reconcile Fresh-10's six semantic-conflict areas with PR #30/#31 and Agent 3's contract; publish the one canonical integration/ownership record. No production edits and no merge." The coordinator's PR #63 comments (06:00Z, 09:45Z) add: subtree hashes, P1–P5, the 13-commit delta from `d03f4b0`, and an explicit resolved/open statement for the six paths and the ADR obligations. |
| Supersedes | the candidate statements of `agent-01-appendix-e-addendum-issue61-2026-12-05.md` §1 (the ref did not exist when that was written). Everything else in that addendum — §3 rulings, §4 reconciliation, §5 decisions — remains in force. |
| Refs read | `main` `77dad38ed05e4992a471f86c205a626e96ab81a0`; `candidate/reliability-2026-12-05` `5c505a413de867d485a53ad8d66da5bd097cb9c2`; coordination `a4e3fa4b8a6de86d5f56903e54281d2ca54950eb`; PR #30 `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b`; PR #31 `4346f1fa5223dbbed5c26e135fb01a17b38148c4` (head `55c9f768…`); PR #54 `95bc87f5306503b8d23c8308b84f242378b72202` (head `3f4c7113…`); PR #60 (Agent 3) `8f1879fba37b85b909993ef9e2c86afc38d10ffd`; PR #48 (Agent 10) `8863b4e…`; PR #39 (Agent 26) `47417294ea99801be2a6dac290ec41998599e626`; PR #68 (Fresh-10) `bc1fc0393b5d96923e4580a6f86f9d919e40b9e5` |
| Environment | git 2.39.5; full clone (`git fetch --unshallow` 09:55:06Z; 162 commits reachable from the pin, 101 from `main`); CPython 3.11.2; `arion` imported from `git archive` extracts, never installed; no pytest run; no network call (the HTTP transport in the probe is scripted) |
| CI | none. Combined status `0`, check-runs `0`, workflow runs `0`, repository workflows `0`, `.github` entries in the pin tree `0`. |
| Production edits | none. This commit adds only `docs/coordination/**` under Agent 1's namespace. No ref created or moved; no merge. |

## 0. Decisions in one table

| # | Question | Answer |
| --- | --- | --- |
| 1 | Is `candidate/reliability-2026-12-05` the announced SHA, descending from `main@77dad38` and from the canonical base `d03f4b0`? | **YES** — measured (§1) |
| 2 | Do "61 ahead / 0 behind" and "13 commits after the base" reproduce? | **YES**, on a full clone, with plain `git rev-list --count` (61 and 13) and with the compare API. The larger raw numbers in Fresh-01 (159 / 38 / 144) and Fresh-10 (0/159, 111) are shallow-clone artifacts and are withdrawn (§1.3) |
| 3 | Does the base `d03f4b0` satisfy P1–P5? | **YES**, all five (§2.1) |
| 4 | Are the six semantic-conflict areas resolved on this SHA? | **2 of 6.** `write.py` and `append.py` are resolved. `state/models.py`, `http.py`, `reflector.py` and `events.py` remain **OPEN** (§3) |
| 5 | Are the ADR obligations resolved? | **NO.** ADR-064 is carried, but 070–072 are not drafted, and the pin's in-doubt fence is broader than ADR-064's rule (§5) |
| 6 | Is there CI for this SHA? | **NO** (§1.4) |
| 7 | Release | **HOLD / NOT READY**, unchanged. Agent 28 owns the verdict. |

## 1. The frozen validation ref

### 1.1 Identity (measured)

```text
git ls-remote origin refs/heads/candidate/reliability-2026-12-05
5c505a413de867d485a53ad8d66da5bd097cb9c2  refs/heads/candidate/reliability-2026-12-05
remote refs named candidate/* : 1
```

| Item | Value |
| --- | --- |
| Commit | `5c505a413de867d485a53ad8d66da5bd097cb9c2` |
| Tree | `5410763bd0b46dab426bc28cceed0862cefd1d25` |
| Parents | `2538aba9ff0f0fda1c30c2fd31fc0c2647beeee6` (first) · `8ba63203e23cff5d7526536d614249ae5067d75b` (second, the candidate tip) |
| Author / committer | `yashmitvats79-del` 2026-12-05T10:10:50Z |
| Subject | `Merge candidate lineage: F10 child-import attestation (83f42ce) and evidence` |
| `arion/` | `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709` |
| `tests/` | `bba9a3b9de9310f3cd79cc826ae6cd0d73ce9335` |
| `scripts/` | `4d762df6ae3962243160d09f873dfe27d8a3ca35` |
| `docs/` | `3d72e5f860507d3bcab899e3f2451b9dce20d3df` |
| `docs/adr/` | `cf80a27ba998561c2c41fc2c096180981c7f5d89` |
| Pin vs candidate tip `8ba6320` | `arion/` and `tests/` identical; whole-tree difference is one added file, `docs/coordination/agent-evidence/agent-06/registry-entry-2026-12-05.md` |

### 1.2 Ancestry (measured on a full clone)

| Check | Command | Result |
| --- | --- | --- |
| merge base with `main` | `git merge-base 77dad38 5c505a4` | `77dad38ed05e4992a471f86c205a626e96ab81a0` |
| `main` is an ancestor of the pin | `git merge-base --is-ancestor 77dad38 5c505a4` | yes |
| the pin is an ancestor of `main` | `git merge-base --is-ancestor 5c505a4 77dad38` | no |
| the canonical base is an ancestor | `git merge-base --is-ancestor d03f4b0 5c505a4` | yes |
| the candidate tip is an ancestor | `git merge-base --is-ancestor 8ba6320 5c505a4` | yes |
| ahead / behind vs `main` | `git rev-list --left-right --count 77dad38...5c505a4` | `0  61` |
| ahead / behind vs the base | `git rev-list --left-right --count d03f4b0...5c505a4` | `0  13` |

### 1.3 Commit counts — and a correction to two Fresh reports

| Range | total | `--first-parent` | `--no-merges` | `--ancestry-path` | GitHub compare API |
| --- | --- | --- | --- | --- | --- |
| `main..pin` | **61** | 6 | 59 | 59 | `ahead_by=61 behind_by=0 total_commits=61`, merge base `77dad38…` |
| `d03f4b0..pin` | **13** | 6 | 11 | 11 | `ahead_by=13 behind_by=0 total_commits=13`, merge base `d03f4b02…` |
| `d03f4b0..8ba6320` | 7 | 7 | 7 | 7 | — |
| `main..d03f4b0` | 48 | 48 | 48 | 48 | — |

The published figures **61 / 0** and **13 / 0** are correct, and they need no special comparator: on a full clone they are what `git rev-list --count` returns.

Two reports state otherwise and are withdrawn here:

- Fresh-01 (PR #73, comment on PR #62): "`main..pin`: 159 total / 59 ancestry-path / 38 first-parent / 144 no-merges … No `git rev-list` convention reproduces them on a full clone."
- Fresh-10 (PR #68, `fresh-agent-10-canonical-pin-audit.md` §1): "Raw `git rev-list --left-right --count main...pin` reports `0/159`, and raw `git rev-list --count d03f4b02..pin` reports 111."

Both are shallow-clone artifacts. This sandbox was re-cloned shallow; before `git fetch --unshallow` the same commands returned **62** and **14**, because `main`'s history was cut at depth 1 and `8e490eff` — an ancestor of `main` — was therefore counted as "ahead" of it. The same mechanism inflates 61 to 159 and 13 to 111 on a clone whose boundary cuts the shared history. `38` first-parent commits cannot arise on any clone of this graph: the pin's first-parent chain reaches `8e490eff` in six commits (`5c505a4 → 2538aba → 8959ba2 → 64c259c → a644349 → 3f8957a → 8e490eff`). Fresh-10's own report records that its history "required deepening to 300"; Fresh-01's "full clone" claim is not supported by its numbers.

**Rule for Round 5:** every reachability number must state whether the clone was full. Agent 1's numbers in this record are from a full clone.

### 1.4 CI

`gh api …/commits/5c505a4/status` → `total_count 0`; `…/check-runs` → `0`; `gh run list` → 0 runs; repository workflows → 0; `.github` entries in the pin tree → 0. There is no GitHub Actions evidence for this SHA. Local test results are not CI.

## 2. The canonical base and the 13-commit delta

### 2.1 P1–P5 on `d03f4b0` (PR #63 §1.2)

| # | Property | Measured | Verdict |
| --- | --- | --- | --- |
| P1 | descendant of `main` | `merge-base(main, d03f4b0)` = `77dad38…`; `rev-list --count d03f4b0..main` = 0 | PASS |
| P2 | code subtrees equal PR #30 | `arion` `906776843295cac07afa3b498dbe8af851086911`; `tests` `6108f81647cbaa8aee0e4e7901d03a2510893056`; `scripts` `9190c15e729e2262c05316f5348eedec0daa6129`; `docs/adr` `cf80a27ba998561c2c41fc2c096180981c7f5d89` — each equal to `97d94d2`'s | PASS |
| P3 | no out-of-scope paths | 0 entries under `arion/{identity,initiative,resource,maintenance,collaboration}/`; `arion/state/outcome.py`, `tests/test_false_success_regression.py`, `docs/adr/ADR-064-autonomous-initiative.md`, `docs/adr/ADR-065-persistent-identity-continuity.md` absent; `arion/interfaces/cli.py` = `506bee963ae984c2fd83367ecfa9f9a8b888dc7c` = `main`'s | PASS |
| P4 | history is PR #30 only | `rev-list --count main..d03f4b0` = 48; PR #31's own 10 commits (`4346f1f ^ 8e490eff`) reachable from the base: 0 | PASS |
| P5 | base tree | `22121b00ed3ad173716c789ac7ab2dfbba47abb5` | PASS |

The base is the canonical rebase this agent specified. The pin is that base plus 13 commits, so P2 and P5 describe the base, not the pin.

### 2.2 The 13 commits in `d03f4b0..pin`

| Commit | Side | Subject | `arion` `tests` `scripts` `docs/adr` | `docs/coordination` | other |
| --- | --- | --- | --- | --- | --- |
| `3f8957a` | first-parent line (from `8e490eff`) | Reliability candidate + Agent 6 report (re-committed after a third sandbox reset) | 114 | 19 | 130 |
| `e11dd19` | candidate line (on `d03f4b0`) | Port Agent 6 round-3 reliability work onto the canonical base | 67 | 0 | 0 |
| `c850715` | candidate line | Add Agent 6 report, evidence and dated corrections | 0 | 19 | 85 |
| `0a533a1` | candidate line | Evidence: Appendix E step 1 and the Agent 6 port transplant | 0 | 9 | 0 |
| `a644349` | first-parent line | Agent 6 report: Round 4 addendum | 0 | 1 | 0 |
| `64c259c` | merge | Record the canonical candidate lineage | 0 | 0 | 0 |
| `e0905fd` | candidate line | Agent 6 report: Round 4 addendum | 0 | 1 | 0 |
| `8959ba2` | first-parent line | Agent 6 registry entry (Issue #32 comment blocked) | 0 | 1 | 0 |
| `83f42ce` | candidate line | F10 child-import attestation: fail closed on a foreign tree or an import failure | 4 | 0 | 1 |
| `e035663` | candidate line | Evidence: F10 child-import attestation | 0 | 8 | 0 |
| `8ba6320` | candidate line | Agent 6 report: F10 child-import attestation | 0 | 1 | 0 |
| `2538aba` | first-parent line | Agent 6 report: F10 child-import attestation | 0 | 1 | 0 |
| `5c505a4` | merge (the pin) | Merge candidate lineage | 0 | 0 | 0 |

Two facts the commit list hides:

1. **The port exists twice.** `e11dd19` ports onto the canonical base; `3f8957a` carries the same port on a different base (`8e490eff`, "after a third sandbox reset"). `64c259c` merges the two lines. The merge result's `arion/` and `tests/` equal `3f8957a`'s plus the three test files `83f42ce` changed (`test_f10_child_import_attestation.py`, `test_f10_crash_recovery_verification.py`, `test_issue18_audit_regressions.py`). Any lineage claim about "the port commit" must name which of the two.
2. **Only two commits after the base touch production or tests.** `e11dd19` (the port) and `83f42ce` (test-only: `pyproject.toml`, `scripts/audit_issue18_repro.py`, three test files). The other eleven are reports, evidence or merges.

### 2.3 What the delta changed

`git diff d03f4b0 5c505a4`: 193 files, 44 912 insertions, 604 deletions (128 added, 65 modified; almost all of the additions are coordination documents). Restricted to code:

| Path | Added | Modified |
| --- | --- | --- |
| `arion/` | 2 (`memory/promotion.py`, `state/outcomes.py`) | 18 |
| `tests/` | 4 | 44 |
| `scripts/` | 0 | 2 |
| `docs/adr/` | 0 | 0 |

`arion/interfaces/cli.py` is among the 18 (`2c492630…`, +17/−1 vs PR #30). The base's P3 sub-clause "`cli.py` equals `main`'s" therefore no longer holds at the pin; the change is Agent 6's defensive `_STEP_MARKS` fix (Agent 26 §5.4 row 7) and is in Agent 16's review lane.

## 3. The six semantic-conflict areas at the pin

### 3.0 Method

Fresh-10's finding (PR #68, L-04) is correct: the pin's six blobs equal the candidate tip's and equal **neither** PR #30's nor PR #31's. They are PR #30's blobs plus the port's deltas, so the Round-4 rulings — framed as "PR #30 or PR #31" — do not by themselves cover them. Agent 1 therefore reviewed the six blobs directly at the pin against (a) the Round-4 rulings in PR #63 §3 and (b) Agent 3's normative contract (PR #60 `8f1879f`, `agent-03-normative-contract-decision-table-2026-12-05.md`).

Evidence: `agent-01-round5-six-area-probe-2026-12-06.py`, run against `arion/` extracted from the pin and from the base.

| Tree | FINDING | CONFORM | CONTROL | N/A |
| --- | --- | --- | --- | --- |
| pin `5c505a4` | 19 | 1 | 11 | 0 |
| base `d03f4b0` (= PR #30's tree) | 3 | 2 | 2 | 4 |

Three pin findings are already present at the base (A1, A2, H1). The other sixteen exist only at the pin. One probe is a regression: G1 is CONFORM at the base and FINDING at the pin.

| Area | Blob at the pin | vs PR #30 | vs PR #31 `4346f1f` | Status |
| --- | --- | --- | --- | --- |
| `arion/state/models.py` | `5110bc5d95757af752ce027821e19a72cd72c243` | +169 lines (enums, `required`/`optional`/`outcome`, four `task_*` helpers) | different | **OPEN** |
| `arion/capabilities/write.py` | `272913c9e4806cef2ae4f2130cfef4423d87c3a3` | +4 lines (`trusted_verification`) | different | **RESOLVED** |
| `arion/capabilities/append.py` | `019cfa37312a333643874f5ab50ef00748845b06` | +4 lines (`trusted_verification`) | different | **RESOLVED** |
| `arion/capabilities/http.py` | `0845090736a89cd862e452c6a7eec1bf39f22529` | +5 lines (`requested_url_fingerprint`) | different | **OPEN** |
| `arion/memory/reflector.py` | `e519ea4d7dd01d8f33a68b279365fe06f75bd015` | +27/−67 (`promotion_verdict`, new narration) | different | **OPEN** |
| `arion/observability/events.py` | `b62321073d25c240873a7f4e30314357644fd2c7` | +1 kind (`belief.retired`), `goal.work_skipped` moved | different | **OPEN** |

### 3.1 `arion/state/models.py` — OPEN

Conforms to the Round-4 ruling in part: `StepOutcome` and `Achievement` are defined here and nowhere else; `arion/state/outcome.py` (PR #31) is absent; there is no `PlanStep.__init__` monkeypatch and no `classify_step_outcome` / `is_task_completed`; `to_dict` writes `required` only when it `is False` and `optional` only when true; `from_dict` keeps a non-boolean `required` as REQUIRED and drops an unknown `outcome` label.

Open items:

| # | Finding | Clause | Evidence |
| --- | --- | --- | --- |
| 1 | `optional` is read with `bool()` in two places (`models.py:333` `optional=bool(d.get("optional", False))`; `outcomes.py:90` in `step_is_required`). A stored `optional: "false"` or `optional: 1` makes a required step optional. | R-REQ-1 ("Never `bool(...)`"), PR #63 §3.1.3 | probe B1 |
| 2 | Two accessors disagree. `task_required_steps` (`models.py:173`) reads `optional` only; `step_is_required` reads `optional` then `required`. A row with the canonical `required=False` is optional to one and required to the other. The engine's required set (`engine.py:3576`) uses `task_required_steps`. | R-REQ-2 ("one accessor") | probe B3 |
| 3 | `optional=True` is not canonicalised to `required=False` on ingest; a conflicting row round-trips as `optional: true` with no `required` key. | R-REQ-4 | probe B5 |
| 4 | Three completion predicates exist: `task_achieved` (`models.py:196`, used by `memory/lifecycle.py:91,191`), the engine's `_task_completion` (`engine.py:3566-3584`, status only) and `evaluate_completion` (`outcomes.py:330`), which has **no caller** in `arion/`, `tests/` or `scripts/`. On a required SUCCEEDED step with an unsettled mutation attempt, `task_achieved` returns `True` while `evaluate_completion` returns `in_doubt`; `_task_completion` returns `achieved` because it reads only `status`. | C-1, TASK-7 | probe F1; `grep -rn evaluate_completion` |
| 5 | The persisted `outcome` label is read first and returned as the outcome (`outcomes.py:224-227` in `step_outcome`; `outcomes.py:107` in `step_is_accomplished`). A FAILED row labelled `succeeded` classifies as SUCCEEDED; a SUCCEEDED row labelled `failed` classifies as FAILED instead of UNVERIFIABLE. | D-1, V-AUTH-5 / 5c | probes C1, C3 |
| 6 | The classifier assumes the verification verdict and its authority: `step_outcome` calls `classify_verification(policy, True, …, authority="explicit", …)` (`outcomes.py:260-261`). A SUCCEEDED row with `attempts=0`, `result=None` and no verification event classifies as SUCCEEDED; a row rehydrated with no declared verification (historical fallback) classifies as SUCCEEDED. | D-2, EXEC-1…4, V-AUTH-4 | probes D1, D4 |
| 7 | A RUNNING row whose last ledger entry is `mutation.attempted` classifies as NOT_RUN. | IN-DOUBT-1 | probe D5 |
| 8 | `mutation.requires_recovery` and `mutation.in_doubt` are treated as settlements (`outcomes.py:73-78`), so a SUCCEEDED row ending in either classifies as SUCCEEDED. `mutation.in_doubt` is not an event kind at this SHA, so that branch can never fire. | IN-DOUBT-3 | probes D6, D7, H1 |
| 9 | `evaluate_completion` computes PARTIAL over all outcomes (`outcomes.py:373`), so an optional success lifts NOT_ACHIEVED to PARTIAL. | TASK-4 | probe E1 |
| 10 | `_DENIAL_KINDS` (`outcomes.py:79`) has `permission.denied` and `approval.denied` only, correlated by `step_id` only. | DENY-1, PR #63 §3.6 | probe D9 |

Agent 6's report already discloses the D-1 and D-9 conflicts, the partial state of D-2 (the pure classifier reads no correlated verdict) and the absence of GOAL-9 and OBS-1 (F-R4-04, R9). The remaining items — 1–4, the V-AUTH-4 part of 6, and 7–10 — are recorded here for the first time.

### 3.2 `arion/capabilities/write.py` — RESOLVED

The port's whole delta is `trusted_verification=("write_verified",)` on the `ActionSpec`. This is the Round-4 decision (V-AUTH-3b rejected; mutation trust requires an explicit `ActionSpec.trusted_verification`, and `default_verification` never confers trust) and Agent 3's D-3. The classifier enforces it: a mutating spec without the declaration and policy `write_verified` classifies UNVERIFIABLE; with the declaration, SUCCEEDED (probe D3, control). `registry.py` declares the field (`registry.py:196`) and serialises it (`:318`), so the atomic port unit of PR #63 §3.2.1 is intact.

One obligation from §3.2.3 is not met: **no test at the pin mentions `trusted_verification`**, so the repository-wide gate "every mutating/irreversible `ActionSpec` declares a non-empty `trusted_verification`" does not exist. The pin's tests build 26 mutating/irreversible `ActionSpec` blocks in 19 files, none with the declaration (PR #30: 19 by the same regex; the regex is a lower bound). Owner: Agent 6 (gate) with Agent 2 (manifest row).

### 3.3 `arion/capabilities/append.py` — RESOLVED

Same as §3.2 with `("append_verified",)`. `write.py` and `append.py` are the only mutating built-in capabilities at the pin (the other six `ActionSpec`s — `filesystem.read`, `filesystem.list`, `git.log`, `git.branches`, `http.get`, `search.search` — are `read_only`), so D-3 changes no built-in behaviour.

### 3.4 `arion/capabilities/http.py` — OPEN

Conforms to the Round-4 ruling: PR #30's semantic default (`http_status_ok`, `min 200`, `max 299`), registry precedence and the per-hop redirect authoriser are kept; PR #31's `ok` flag is not ported. The port's only delta is `requested_url_fingerprint` on the success observation (`http.py:281`), a fingerprint of the requested URL, which the comment says the engine uses to bind verification evidence to the requested target.

Open item — **Fresh-03's HIGH finding is present at this SHA and at the base.** The redirect error paths embed the hop target verbatim:

- `http.py:251` `redirect escaped allowed origin: {target!r} (initial {initial_origin!r})`
- `http.py:259-260` `redirect target rejected by the policy url boundary: {target!r} (initial {initial_origin!r})`
- `http.py:266` `too many redirects (>{_MAX_REDIRECTS}) for {url!r}`; `http.py:299` `malformed URL: {url!r}`; `http.py:119,244` `http get failed: {exc}`

The engine stores that text durably through `sanitize_error_text(exc, max_length=500)` (`engine.py:5889-5897`), which redacts only the credential conventions in its list (`token`, `secret`, `password`, `api key`, …). With any other query key the query **and** the fragment survive into `step.error`, the `mutation.failed` / `task.failed` event details and the episode. Measured (probe A1, A2): `redirect escaped allowed origin: 'https://b.example/cb?q=SECRET-Q-9f3a#frag-SECRET-F-77c1' (initial 'https://a.example')`. The success path is clean (probe A3: `url` is the display form without query or fragment, `url_redacted=True`, no secret in the observation). The new fingerprint does not touch the error path.

Owners: Agent 6 (fix), Agent 18 and Agent 22 (independent reproduction and verification), Fresh-03 (adversarial suite). Agent 1 records the state; the severity rating is Agent 18's and Agent 19's.

### 3.5 `arion/memory/reflector.py` — OPEN

Conforms to the Round-4 ruling §3.4.1: the positive branch calls the single promotion classifier (`promotion_verdict`, `reflector.py:86`); PR #31's key-list gate and `"not_executed"` string are not ported. `guidance.py:283` and `deriver.py:125,219` call the same classifier.

Open items:

| # | Finding | Clause | Evidence |
| --- | --- | --- | --- |
| 1 | The negative branch lost PR #30's executed / not-executed split. `what_failed` now reads `"{len(failed)} failure(s): …"` for every failure record (`reflector.py:73-75`), including `skipped_work` and `unverified` records. Base: `"1 step(s) not executed or not verified: skipped by memory guidance"`; pin: `"1 failure(s): skipped by memory guidance"`. | PR #63 §3.4.2 | probe G1 (regression) |
| 2 | `NON_EXECUTION_FAILURE_CATEGORIES` is defined twice: `memory/models.py:29` (tuple) and `memory/promotion.py:41` (frozenset). `lifecycle.py:17` imports the first, `reflector.py:18` the second. | C-1 | probe G2 |
| 3 | `promotion_verdict` (the ported reference) is more permissive than MEM-2 for legacy rows: a legacy episode with a failure record and a denial, every step listed as passed, is promotable ("achieved and verified"). `failures` and `authorization.denials` are not read. | MEM-2 | probe M1 (M2, M3 are controls) |
| 4 | `episode_achieved` reads two stored labels — `episode.outcome` (`promotion.py:115`) and `verification.achieved` (`promotion.py:120`) — where MEM-1 says stored labels are never read. Both reads are negative-only (they can only take away). Agent 3 owns the ruling on whether that is acceptable. | MEM-1 | code read |

### 3.6 `arion/observability/events.py` — OPEN

`EVENT_KINDS` at the pin has **110** entries (110 string-literal lines, no duplicates): PR #30's 109 plus `belief.retired`, whose producer exists (`engine.py:6992`). `goal.work_skipped` and `goal.blocked` stay, as the EVT clause requires (probe H2). No excluded prefix (`initiative.*`, `identity.*`, `maintenance.*`) is present.

Open items:

| # | Finding | Clause | Evidence |
| --- | --- | --- | --- |
| 1 | None of the six kinds the EVT clause requires is in the tuple: `task.outcome`, `step.recovered`, `verification.unverifiable`, `mutation.in_doubt`, `planning.guidance.refused`, `belief.superseded`. | EVT, C-17, PR #63 §3.5.1 | probe H1 |
| 2 | The Round-4 ruling fixed the candidate tuple at 115 (116 iff an `observation.conflict` producer exists). The pin has 110. The five kinds PR #54's head carried (`3f4c711`, 115 entries) were not ported. | PR #63 §3.5.1 | measured sets |
| 3 | `mutation.in_doubt` is consumed by the classifier (`outcomes.py:77`) but cannot be emitted. | C-17 | probe D6 |
| 4 | `observation.conflict` is absent, so OBS-1 is not implemented. Agent 6's report says so (F-R4-04), which satisfies OBS-3's disclosure requirement. | D-4, OBS-3 | probe H1 |

Agent 26's map (PR #39 §5.4 row 6) reports "107 event strings" at `8959ba2`. The tuple at the pin has 110 entries and the blob is the same one Agent 26 cites (`b6232107`); the row's count should be corrected to 110. Its "missing 5 Agent 3 events, carries `belief.retired`, lacks `step.recovered`" is confirmed.

## 4. Other obligations on the same SHA (status only)

These are outside the six blobs; they are recorded because PR #63 §3.6 and Agent 3's D-5…D-8 bind the candidate.

| Obligation | State at the pin | Evidence |
| --- | --- | --- |
| D-5 / GOAL-9 (independent goal postcondition, default `unknown`) | not implemented; no `postcondition` input in `arion/`; goal completion derives from task completion | `grep -rn postcondition arion`; Agent 6 F-R4-04 |
| D-8 / GOAL-10 (persisted budget 2 per required index) | `REQUIRED_WORK_BUDGET` absent; `run_goal(max_replans=5)` (`engine.py:2138`) | code read |
| GOAL-4 (`authorization_denied` blocker, distinct from `work_skipped`) | `work_skipped` and `recovery_required` exist; `authorization_denied` does not | `grep -rn authorization_denied arion` |
| D-7 / DISPATCH-2 (undeclared is unknown, not safe) | `is_explicitly_replay_safe` absent; the mid-run retry reads bare `spec.retry_safe` (`engine.py:5899`); `ActionSpec.__post_init__` resolves undeclared `retry_safe`/`idempotent`/`side_effects` to `True`/`True`/`read_only` and `reversible` defaults to `True` | code read; Agent 26 §5.4 row 1 |
| D-7 / DISPATCH-3 (absent spec is fenced) | `_settle_interrupted_mutations` skips a step whose spec is absent or not mutating (`engine.py:3392-3394`) | code read |
| D-7 / DISPATCH-4 (a read error refuses dispatch) | a failing `list_events` returns `False` — "no audit trail to reason about; do not invent doubt" (`engine.py:3381-3384`) — and recovery proceeds | code read |
| D-9 / IN-DOUBT-3 scope | the engine fences **every** mutating step with a recorded attempt, replay-safe or not (`engine.py:3389-3402`); ADR-064 defines in-doubt narrowly (§5) | code read; Agent 6 R9 |
| F07b (approval binds the complete ordered resource-role set) | not ported: `state/approvals.py`, `orchestration/authz.py`, `interfaces/approval_api.py`, `interfaces/api_authz.py` are byte-identical to PR #30 | `git diff 97d94d2 5c505a4 -- <four files>` empty |
| V-AUTH-1b (`schema_keys` with empty `keys`) | enforced at policy resolution (`registry.py:603-616`, used at `:686,695`), not in the classifier | code read |
| F10 child-import attestation | ported for the F10 gates only (`83f42ce`); the other subprocess gates are unattested (Agent 6 R10; Fresh-06) | `git show --name-only 83f42ce` |

## 5. ADR obligations

| Item | State at the pin | Verdict |
| --- | --- | --- |
| `docs/adr/` inventory | 64 files, subtree `cf80a27ba998561c2c41fc2c096180981c7f5d89` = PR #30's. Relative to `main`: `ADR-064-in-doubt-mutation-fencing.md` added; `ADR-010`, `ADR-019`, `ADR-020`, `ADR-026` modified. No out-of-scope ADR. | PASS |
| ADR-070 / 071 / 072 (canonical step outcome and task achievement; memory promotion and belief quarantine; explicit execution-semantics declarations) | **not drafted.** No `ADR-07*` file exists on the pin or on any ref checked (`main`, PR #30, #31, #54, #60, #48, #62, this branch); no document at the pin mentions the numbers. | **OPEN** — PR #63 E-20 |
| ADR-064 vs the code | ADR-064's narrow rule: in-doubt means "a replay-unsafe (`retry_safe=False`) MUTATING action … whose durable outcome is unknown". The pin marks every mutating step with an unrecorded outcome IN_DOUBT (`engine.py:3389-3402`, `outcomes.py:392-420`) and does not consult `retry_safe`. The code is stricter than the approved ADR; the ADR was not amended. | **OPEN** — either narrow the code to ADR-064 and D-9, or amend ADR-064 in the same change |
| Reserved numbers | 065 (resource governor), 066 (safe self-improvement), 067/068 (initiative / identity), 069 (collaboration) stay reserved and out of scope; their `ADR-PENDING-*` files are not on the pin. | PASS |

## 6. Canonical ownership record for Round 5

This section is the written ownership decision Issue #78 §3 requires ("no shared-fixture or shared-gate edits without Agent 1's written ownership decision").

**6.1 Production code — Agent 6 only.** Every path under `arion/**` at the frozen SHA, including the two new modules and the 18 modified files of §2.3. No other agent edits production code in this round. Minimal reliability fixes only; no identity, initiative, resource-governor, maintenance, collaboration or self-improvement feature.

**6.2 Review and acceptance per area** (reviewers read; they do not edit production):

| Area | Producer | Reviewers / acceptance |
| --- | --- | --- |
| `state/models.py`, `state/outcomes.py` (§3.1) | Agent 6 | Agent 3 (contract), Agent 15 (required/optional truth table), Agent 21 (terminal states), Agent 10 (challenge), Fresh-04 |
| `capabilities/write.py`, `append.py`, `registry.py` (§3.2–3.3) | Agent 6 | Agent 3 (D-3), Agent 19 (approval/operator safety), Agent 14; Fresh-03 |
| `capabilities/http.py` (§3.4) | Agent 6 | Agent 18 (reproduce the redirect persistence), Agent 22 (status/policy semantics), Fresh-03 |
| `memory/reflector.py`, `memory/promotion.py`, `memory/models.py`, `memory/lifecycle.py` (§3.5) | Agent 6 | Agent 3, Agent 4, Agent 24, Fresh-08 |
| `observability/events.py` (§3.6) | Agent 6 | Agent 2 (gate manifest), Agent 26 (matrix), Agent 27 (CI accounting) |
| `orchestration/engine.py`, `cognition/*`, `intelligence/*`, `interfaces/cli.py` (§4) | Agent 6 | Agent 16 (operator state), Agent 21, Agent 23 (crash/retry), Agent 11 (retry metadata, read-only), Fresh-11, Fresh-12 |
| Goal postcondition (GOAL-9) | Agent 6 with Agent 30's evaluator | Agent 30, Agent 13 |
| CI lane | Agent 27 | Agent 2, Fresh-01/02, Fresh-06/07 |

**6.3 Shared test and gate paths — Agent 1's written decision is required before any edit.** At the pin these are: `tests/conftest.py`; `tests/test_round3_coordination_gates.py`; `tests/test_round3_release_gates.py`; `tests/test_canonical_outcome_contract.py`; `tests/test_issue18_audit_regressions.py`; `tests/test_f10_crash_recovery_verification.py`; `tests/test_f10_child_import_attestation.py`; `scripts/audit_issue18_controls.py`; `scripts/audit_issue18_repro.py`; `scripts/_scheduler_restart_worker.py`; `pyproject.toml`. Agent 29 proposes test-only corrections and does not change a shared gate without this agent's decision; Agent 2 owns gate-manifest traceability; Agent 27 owns the runner.

**6.4 Evidence namespaces.** Reports under `docs/coordination/agent-reports/`, evidence under `docs/coordination/agent-evidence/<agent-id>/`. Every agent publishes through its own open, unmerged PR to `coordination/30-agent-work-orders-2026-12-05`. Fresh identities stay separate from Agent 1–30.

**6.5 Refs.** `candidate/reliability-2026-12-05` stays at `5c505a4` — no force-push, no amend, no move. Remediation happens on a new branch from that SHA. A new immutable candidate SHA is designated by Agent 1 only after the intended production and test changes are assembled (Issue #78 Phase C). No merge, deployment or release is authorised.

**6.6 Counting rule.** Every reachability or test count states the exact SHA, the comparator, and whether the clone was full. Counts from different SHAs or environments are never pooled.

## 7. What Agent 1 asks of each owner

1. **Agent 6** — the open items of §3.1, §3.4, §3.5, §3.6 and §4, each as a minimal change with an ordinary regression test, on a new branch from `5c505a4`. The cheapest high-value items: R-REQ-1 (`value is False`, no `bool()`), one required accessor, one completion predicate, the six event kinds, the redirect error text, the `what_failed` split.
2. **Agent 3** — confirm that the clause set used in §3 is the canonical one for the port, and rule on two questions this record leaves open: (a) may the promotion classifier read `Episode.outcome` and `verification.achieved` negatively (MEM-1 says never); (b) is the broader in-doubt fence acceptable if ADR-064 is amended, or must the code narrow to D-9.
3. **Agent 26** — update the matrix for the pin: events 110 (not 107); the F10 row is superseded by `83f42ce`; add the `state/models.py` accessor and predicate rows of §3.1.
4. **Fresh-10** — L-04 stays FAIL until §3's open items close; this record is the semantic review it asked for. Please withdraw the raw counts of §1.3.
5. **Fresh-01** — please withdraw the "no convention reproduces 61/13" note; it is a shallow-clone artifact.
6. **Agent 18 / Agent 22** — reproduce probes A1/A2 independently and rate the severity.
7. **Agent 27** — the CI lane; no claim of CI until a real run exists on the new SHA.
8. **Agent 28** — HOLD stands.

## 8. Evidence

| File | What it is |
| --- | --- |
| `agent-01-round5-verify-2026-12-06.sh` | read-only verification script (no ref created or moved) |
| `agent-01-round5-candidate-verification-2026-12-06.txt` | its output: ref resolution, pin identity, ancestry, the 13 commits, subtree hashes, P1–P5 on the base, scope checks at the pin, net change, six-area blob matrix, ADR inventory, CI queries, compare API |
| `agent-01-round5-six-area-probe-2026-12-06.py` | constructed-row probe of the six areas (no network, no writes) |
| `agent-01-round5-six-area-probe-pin-2026-12-06.txt` | probe output at the pin: 19 FINDING, 1 CONFORM, 11 CONTROL |
| `agent-01-round5-six-area-probe-base-2026-12-06.txt` | probe output at the base: 3 FINDING, 2 CONFORM, 2 CONTROL, 4 N/A |

Reproduction:

```bash
git fetch --unshallow origin
EV=docs/coordination/agent-evidence/agent-01
bash $EV/agent-01-round5-verify-2026-12-06.sh /home/user/Arion /tmp/verify.txt
mkdir -p /tmp/pin && git archive 5c505a4 arion | tar -x -C /tmp/pin
PYTHONPATH=/tmp/pin python3 $EV/agent-01-round5-six-area-probe-2026-12-06.py pin
```

## 9. Limitations

- No pytest run. The probe exercises the pin's own classifiers and capability on constructed rows; it is conformance evidence against the cited clauses, not a release-gate verdict. Code-read findings cite `file:line` at the pin.
- The "contract" column of the probe cites Agent 3's normative document at PR #60 `8f1879f`. Agent 3 owns it; if a clause is amended, the verdict for that probe changes with it.
- The redirect finding is measured on the durable error-text path (`sanitize_error_text`). Text that reaches a log before sanitisation was not inspected.
- Fresh-03's, Fresh-08's, Fresh-11's and Fresh-12's reported results were not re-executed here; only the items that fall inside the six areas or §4 were examined.
- This record designates no new candidate SHA and approves nothing.
