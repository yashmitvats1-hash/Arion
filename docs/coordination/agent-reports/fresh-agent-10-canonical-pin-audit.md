# Fresh-10 — canonical validation-pin audit (Issue #77 follow-on)

**Canonical validation ref:** `candidate/reliability-2026-12-05`
**Immutable source pin:** `5c505a413de867d485a53ad8d66da5bd097cb9c2`
**Role:** independent integration-lineage/conflict shadow audit; no canonical designation authority and no conflict resolution.
**Date:** 2026-12-06

## 1. Pin and ancestry verification

The previously blocked audit is now executable. A fresh remote query returned:

```text
5c505a413de867d485a53ad8d66da5bd097cb9c2 refs/heads/candidate/reliability-2026-12-05
```

| Check | Command/result | Verdict |
|---|---|---|
| Remote ref resolves to announced pin | `git ls-remote origin candidate/reliability-2026-12-05` → `5c505a4…`, exit 0 | **PASS** |
| Pin is a commit | `git rev-parse 5c505a4^{commit}` → same SHA, exit 0 | **PASS** |
| Pin tree | `git rev-parse 5c505a4^{tree}` → `5410763bd0b46dab426bc28cceed0862cefd1d25` | **PASS** |
| Main ancestry | `git merge-base main pin` → `77dad38ed05e4992a471f86c205a626e96ab81a0`; `--is-ancestor` exit 0 | **PASS** |
| Rebased-base ancestry | `git merge-base --is-ancestor d03f4b02 pin`, exit 0 | **PASS** |
| GitHub compare from main | API: `ahead_by=61`, `behind_by=0`, `total_commits=61`, merge base `77dad38…` | **PASS** |
| GitHub compare from rebased base | API: `ahead_by=13`, `behind_by=0`, `total_commits=13`, merge base `d03f4b02…` | **PASS** |
| Candidate-tip parent | Pin parent 2 = `8ba63203e23cff5d7526536d614249ae5067d75b` | **PASS** |
| Candidate production/test subtrees | `arion/` = `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709`; `tests/` = `bba9a3b9de9310f3cd79cc826ae6cd0d73ce9335` | **PASS** |
| Pin vs candidate tip (`arion/`, `tests/`) | `git diff --exit-code 8ba6320 5c505a4 -- arion/ tests/`, exit 0 | **PASS** |
| Pin vs candidate tip (whole tree) | one path only: `docs/coordination/agent-evidence/agent-06/registry-entry-2026-12-05.md` | informational |

### Commit-count interpretation

Raw `git rev-list --left-right --count main...pin` reports `0/159`, and raw `git rev-list --count d03f4b02..pin` reports 111 because those graph traversals include commits reachable through merged side histories. The published 61/13 values are GitHub compare counts. They were independently reproduced through the GitHub compare API with the exact merge bases above. These measures must not be mixed or presented as if they use the same counting algorithm.

## 2. Actual canonical six-area blob audit

The canonical pin's six semantic-conflict blobs are byte-identical to candidate tip `8ba6320` and differ from every pinned source side:

| Path | Canonical blob | Equals candidate tip | Equals PR #30 / PR #31 / PR #54 / main |
|---|---|---:|---:|
| `arion/state/models.py` | `5110bc5d95757af752ce027821e19a72cd72c243` | yes | none |
| `arion/capabilities/write.py` | `272913c9e4806cef2ae4f2130cfef4423d87c3a3` | yes | none |
| `arion/capabilities/append.py` | `019cfa37312a333643874f5ab50ef00748845b06` | yes | none |
| `arion/capabilities/http.py` | `0845090736a89cd862e452c6a7eec1bf39f22529` | yes | none |
| `arion/memory/reflector.py` | `e519ea4d7dd01d8f33a68b279365fe06f75bd015` | yes | none |
| `arion/observability/events.py` | `b62321073d25c240873a7f4e30314357644fd2c7` | yes | none |

**Verdict: FAIL / unresolved review requirement.** The canonical designation confirms these are the actual blobs requiring review; it does not resolve the prior Fresh-10 finding. All six are Agent 6 port outputs, not a selection of the PR #30 or PR #31 blob. Agent 1/3/26 must therefore record semantic review of these exact blobs. Any matrix that records only “choose PR #30” or “choose PR #31” is insufficient for this pin.

Detailed full-SHA evidence is in `docs/coordination/agent-evidence/fresh-agent-10/canonical-six-areas.txt`.

## 3. Trustworthy-test prerequisite

| Control | Result | Verdict |
|---|---|---|
| Commit status checks at pin | status API: `total_count=0`, empty statuses | **NOT RUN / absent** |
| `.github/workflows/ci.yml` at pin | `git cat-file -e pin:.github/workflows/ci.yml`, exit 128 (absent) | **FAIL (CI prerequisite absent)** |
| Fresh-10 candidate tests | No pytest command executed; this lane is lineage/blob audit only | **NOT RUN** |
| Reported Agent 2 full suite | `2,794 passed, 3 skipped, 0 xfailed`, attributed only; not independently executed here | **NOT REPRODUCED** |

The validation ref provides one trustworthy **source identity**, but not yet a trustworthy CI execution mechanism. Local test cleanliness is not release evidence. Release remains **HOLD / NOT READY**.

## 4. Final verdicts and coordination

| Case | Verdict |
|---|---|
| Canonical remote ref and immutable source pin established | **PASS** |
| Pin descends from `main@77dad38` and `d03f4b02` | **PASS** |
| Published GitHub compare counts 61/0 and 13/0 | **PASS** |
| Pin preserves candidate tip's production and test subtrees | **PASS** |
| Six canonical semantic-conflict blobs are covered by the old two-side resolution matrix | **FAIL** |
| Same-SHA GitHub Actions evidence exists | **NOT RUN / absent** |
| Release readiness | **FAIL — HOLD / NOT READY** |

**Owners/overlap:** Agent 1 owns the integration record and must record the canonical ref/tree plus semantic disposition; Agent 26 owns the conflict/ADR resolver matrix; Agent 2 owns exact-node release-gate traceability; Agent 28 owns the final release decision. Fresh-10 supplies only independent tree/blob evidence and does not resolve their decisions.

**Controls:** positive control — canonical `arion/` and `tests/` equal candidate tip exactly. Negative control — each canonical six-area blob differs from PR #30, PR #31, PR #54, and main, demonstrating the comparison catches non-identical inputs.

**Limitations:** no tests were run; no runtime node IDs apply. The GitHub compare count and raw git reachability count use different algorithms and are separately labeled. This audit verifies source identity and blob lineage, not behavioral correctness.

## 5. No-production-change statement

This update changes only Fresh-10's uniquely owned report/evidence paths. It does not modify production code, shared tests, CI workflows, ADRs, branch protections, the canonical ref, or another agent's branch. No branch was created, moved, merged, rebased, or force-pushed; no conflict was resolved.
