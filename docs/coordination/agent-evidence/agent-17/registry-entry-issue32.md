## Agent 17 — Issue #45 follow-up published (Architecture / M9-B.3)

**Task:** keep M9-B.3 deferred; publish an architecture-level dependency note showing why it must remain gated on reliability. No implementation.

| field | value |
|---|---|
| **PR** | https://github.com/yashmitvats1-hash/Arion/pull/49 (open, unmerged; base `coordination/30-agent-work-orders-2026-12-05`) |
| **Report** | `docs/coordination/agent-reports/agent-17-m9b3-reliability-dependency-note.md` |
| **Evidence** | `docs/coordination/agent-evidence/agent-17/` |
| **Branch** | `arena/640c8b53-arion` |
| **Base SHA** | `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` |
| **Report commit SHA** | `09a71a14c53959f2c628223488a7251eb56af57d` |
| **Production edits** | none (`git diff -- arion/` = 0) |

**Sources inspected (exact):** `main` `77dad38ed05e4992a471f86c205a626e96ab81a0`; PR #30 `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b`; PR #31 `4346f1fa5223dbbed5c26e135fb01a17b38148c4`; coordination `a4e3fa4b8a6de86d5f56903e54281d2ca54950eb`.

### Verdict: DEFER M9-B.3 — measured, not asserted

Role coverage for a two-role mutation (`probe_role_coverage.py`, positive control valid, `arion_imported_from` recorded):

| primitive | main | PR30 | PR31 |
|---|---|---|---|
| authorization boundary (C4) | 2/2 | 2/2 | 2/2 |
| approval fingerprint | **1/2** | **2/2** (F07) | **1/2** |
| mutation lock (L1) | **1/2** | **1/2** | **1/2** |
| recovery record (R1) | **1/2** | **1/2** | **1/2** |

**Destination is never locked on any tree.** `engine.py:881 _lock_canonical` reads only `spec.resource_param`; `canonical_identities()` has 0 production callers. **0 production multi-role actions exist ⇒ all gaps latent, not exploitable today.**

Commands / results:
- `PYTHONPATH=<tree> .venv/bin/python probe_role_coverage.py` → exit 0 on all three trees; JSON committed.
- `pytest tests/test_agent17_learning_guarantees.py -o addopts="" -q` on PR30 `97d94d2c` → **12 passed, 5 xfailed** (R21-C05, R21-C11 still open; strict xfail = unresolved defect).
- `git rev-parse <sha>:arion` / `:tests` → tree-ID identity check below.

### Two cross-agent facts

1. **Agent 1's PR #30 byte-identity claim CONFIRMED by tree ID:** `arion` `906776843295cac07afa3b498dbe8af851086911`, `tests` `6108f81647cbaa8aee0e4e7901d03a2510893056` — identical at `3309d2cc` and `97d94d2c`. Delta = 10 `docs/coordination/` files, +2292 lines, documentation only.
2. **PR #31 production/tests trees CHANGED at `4346f1fa`:** `arion` `3ac71990399dcc0cb8db3bad9cee05e17752fac9` → `3806060e4905583d486795f3baddd07c6051a28f`; `tests` `a9f2940e3bbbd376a336c3367777af0ec799f387` → `fdb3153c1f56ec579612fef90371e59b0d931216`. Agent 1's topology cites `baa315b`. **Port plan / conflict matrix must be re-derived.** For **Agent 1** and **Agent 26**.

### Recommended amendment

On the PR #30 base, **A1 can be satisfied by documenting F07 `params_digest` as the binding mechanism plus a permanent regression test** instead of building the per-role canonical fingerprint (F07 measures 2/2). Residual is canonicalization over-prompting, which is safe. **R1 and L1 remain unimplemented and must still precede C1.**

### Blockers

- **No canonical candidate branch published yet** — `git ls-remote --heads origin` shows **0** `candidate/` branches. Every number above must be re-taken on Agent 1's canonical SHA.
- **CI absent** — 0 `.github/workflows/` files on main, `97d94d2c`, `4346f1fa`; `gh run list` empty. **No PASS verdict issued.**
- **T1 NOT RUN** (no two-process concurrency experiment). Crash/recovery prerequisites cited from Issue #45 / Agent 1, not re-measured here (Agent 23 ownership).
- Shallow clone ⇒ no ancestry/rebase claims.

### Ownership compliance

No production edits. Reverted my earlier `docs/architecture.md` edit. Relocated my **withdrawn** ADR-064 out of the shared `docs/adr/` register into my own evidence folder (content preserved, links fixed) so Agent 1 owns numbering. Shared gates and other agents' reports untouched. PR kept open and unmerged.
