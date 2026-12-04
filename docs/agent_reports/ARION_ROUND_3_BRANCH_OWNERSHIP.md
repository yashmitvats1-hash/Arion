# ARION — Round 3 branch ownership

| Field | Value |
| --- | --- |
| Author | Agent 1 — Arena lead implementer and delivery coordinator |
| Snapshot | 2026-12-04, 11:58 UTC |
| Companion documents | `ARION_ROUND_3_MASTER_STATUS.md`, `ARION_ROUND_3_INTEGRATION_PLAN.md`, `ARION_ROUND_3_SUBMISSION_VERDICTS.md` |

## 1. Rules

1. **One owner per path family.** An agent may read anything; it may edit only
   the families listed for it in §3. Two agents editing the same file is a
   conflict for the coordinator to resolve, not a race.
2. **Published branches are immutable in name and history.** No rename, no
   force-push, no delete. New work is a new commit on the same branch.
3. **ADR numbers are allocated centrally** (decision D-5). No agent assigns a
   number; it requests one.
4. **Gates and evidence belong to the coordinator.** The three gate modules and
   `docs/agent_reports/**` are edited only by Agent 1, so that every agent is
   measured by the same tests.
5. **Ownership is not approval.** An owner's "fixed" claim is a candidate until
   the gates in `ARION_ROUND_3_MASTER_STATUS.md` hold on its tree.

## 2. Branch register

"Conflicts" lists the heads whose merge with this head has conflicts
(`git merge-tree`, see `evidence/round3-conflict-matrix.txt`). "Held" is the
number of the 13 gates (7 Round 2 + 6 Round 3) that hold on the head.

| Branch | Owner | Head | Base | Ahead/behind `main` | Production files | PR | Conflicts with | Held | Role this round |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `arena/851b650e-arion` | Agent 1 | `0b00b32` | `8e490ef` | 48 / 3 | 26 | #30 | `main`, a6r3, a3r3, a10r3, a11r3, a22r3, a27, a19, a24 | 2 / 13 | Canonical **base**: F01–F12 fixes, Round 2.1/2.2 outcome truth, gate modules |
| `arena/37d122c8-arion` | Agent 6 | `baa315b` | `8e490ef` | 7 / 3 | 28 | #31 (draft) | `main`, PR #30, a3r3, a10r3, a11r3, a8, a27, a9, a22r3, PR #25, PR #27 | 8 / 13 | Reliability owner: outcome contract, interrupted-step recovery, legacy revalidation; also `identity/` and `initiative/` |
| `arena/b359d664-arion` | Agent 3 | `f10fda7` | `8e490ef` | 6 / 3 | 19 | none | PR #30, a6r3, a10r3, a11r3 | 10 / 13 | Semantic **reference** for the outcome contract (`state/outcomes.py`, `memory/promotion.py`) |
| `arena/b976ac2b-arion` | Agent 10 | `1b1f691` | `8e490ef` | 6 / 3 | 15 | none | PR #30, a6r3, a3r3, a11r3 | 9 / 13 | Third outcome contract (model-level); round 3 adds docs and benchmarks only |
| `arena/9ec54f5d-arion` | Agent 11 | `39ade73` | `8e490ef` | 7 / 3 | 13 | #29 | PR #30, a6r3, a3r3, a10r3 | 2 / 13 | Resource governor (`arion/resource/**`) plus two contested memory hunks |
| `arena/6e25153b-arion` | Agent 12 | `0a4c9b4` | `8e490ef` | 5 / 3 | 9 | none | none | 1 / 13 | Collaboration contracts (`arion/collaboration/**`), isolated |
| `arena/0078b87a-arion` | Agent 8 | `cbd98b0` | `8e490ef` | 1 / 3 | 17 | none | a6r3 | 1 / 13 | Self-maintenance subsystem (`arion/maintenance/**`) plus three hooks |
| `arena/774aeba4-arion` | Agent 4 | `127f475` | `8e490ef` | 5 / 3 | 0 | none | none | 1 / 13 | Long-term memory architecture (docs, tests) |
| `arena/39a8d010-arion` | Agent 9 | `0ffa517` | `77dad38` | 8 / 0 | 0 | #28 | a6r3 | 1 / 13 | Safe self-improvement design package (docs, ADR-066) |
| `arena/ab1896cc-arion` | Agent 24 | `82b6673` | `77dad38` | 2 / 0 | 0 | none | PR #30 | 1 / 13 | Memory admission and provenance audit (docs, one test file) |
| `arena/c1c7c4b5-arion` | Agent 22 | `5a2714b` | `77dad38` | 2 / 0 | 0 | none | PR #30, a6r3 | 1 / 13 | Verification contract matrix (docs, scripts, tests) |
| `arena/d5a28be7-arion` | Agent 27 | `5d0067f` | `77dad38` | 1 / 0 | 0 | none | PR #30, a6r3 | 1 / 13 | CI lane tooling (no `.github/workflows` — push blocked) |
| `arena/10181e62-arion` | Agent 19 | `3b7fb57` | `77dad38` | 2 / 0 | 0 | none | PR #30 | 1 / 13 | Round 2.2 gate audit (docs) |
| `arena/8f47cc1a-arion` | PR #25 author | `7c3bce9` | `8e490ef` | 23 / 3 | 9 | #25 | `main`, a6r3 | not run | F05/F06/F10 containment; **contained in PR #30** |
| `arena/54b03334-arion` | Agent 27 | `563f7f4` | `8e490ef` | 24 / 3 | 9 | #27 | `main`, a6r3 | not run | PR #25 plus `.gitignore` and `requirements-dev.lock` |
| `project/2026-10-31-charter-roadmap` | repository owner | `9909988` | `8e490ef` | 4 / 3 | 0 | #16 (draft) | none | not run | Charter and roadmap (docs) |

Not in the table: `main` (`77dad38`), `arena/82c68d7f-arion` (`1bbad35`, merged
as PR #21) and the 16 historical `arena/01a0xxxx-arion` branches whose tips are
already contained in `main`.

Every branch based on `8e490ef` is three commits behind `main`; PR #25, #27,
#30 and #31 are `CONFLICTING` for that reason.

## 3. Path-family ownership in the canonical tree

The canonical tree does not exist yet. Until it does, this table defines who
may edit what once the port in the integration plan starts.

| Path family | Owner | Current state |
| --- | --- | --- |
| `arion/orchestration/engine.py` | Agent 6 | Contested: PR #30, a6r3, a3r3, a10r3, PR #25 all change it |
| `arion/state/**` (`models.py`, `store.py`, `intents.py`, new `outcomes.py`) | Agent 6 | Contested: PR #30 (`intents.py`, `models.py`, `store.py`), a6r3 (`models.py`, `outcome.py`), a3r3 (`models.py`, `outcomes.py`), a10r3 (`models.py`), a8 (`store.py` hook) |
| `arion/memory/{guidance,lifecycle,reflector,models}.py`, new `promotion.py` | Agent 6 | Contested: PR #30, a6r3, a3r3, a10r3, a11r3 (two hunks) |
| `arion/cognition/{progress,deriver,models,state,goals}.py` | Agent 6 | Contested: PR #30 (`progress`, `deriver`), a6r3, a3r3, a10r3 |
| `arion/capabilities/{http,registry,write,append,filesystem,git,dirfs,search,redirects,observations}.py` | Agent 6 | PR #30 owns the containment fixes (F05/F06/F08/F11/F12); `http.py` and `registry.py` are also changed by a6r3, a3r3, a10r3 |
| `arion/intelligence/**` | Agent 6 | PR #30 (`planner`, `model_planner`, `router`, `providers/openai_compat`, new `goal_coverage`); a3r3 and a10r3 touch `planner` |
| `arion/bootstrap.py` | Agent 6 | Changed only by a10r3 (engine wiring for its contract) |
| `arion/observability/events.py` | Agent 6 | Contested: PR #30, a6r3, a3r3, a10r3, a8 (hook) |
| `arion/identity/**`, `arion/initiative/**` | Agent 6 | Only on a6r3; carried from earlier rounds, not part of the outcome contract |
| `arion/resource/**`, `scripts/benchmark_agent11_resources.py`, `scripts/demo_resource_governor.py` | Agent 11 | Isolated; the two memory hunks on PR #29 are **not** Agent 11's and are to be dropped |
| `arion/maintenance/**` | Agent 8 | Isolated package; its hooks in `arion/state/store.py`, `arion/observability/events.py`, `arion/interfaces/cli.py` are shared with Agent 6 |
| `arion/collaboration/**` | Agent 12 | Isolated; conflict-free with PR #30, a6r3, a3r3, a8, a10r3 |
| `arion/interfaces/cli.py` | Agent 6 and Agent 8 | a6r3 and a8 both change it (2 conflicted files) |
| `scripts/audit_issue18_controls.py`, `scripts/audit_issue18_repro.py`, `tests/test_issue18_audit_regressions.py` | Agent 1 with the reliability owner | Shared audit assets. `main`'s versions (PR #21) are canonical; PR #30, PR #31, a22r3, a27, a19 and a24 each modify them |
| `docs/ci/**`, `scripts/ci_*.py`, `requirements-dev.lock`, `.gitignore` | Agent 27 | On `arena/d5a28be7-arion` |
| `docs/adr/**` | coordinator allocates numbers | ADR-064 is double-claimed (D-5) |
| `docs/self-improvement/**`, `docs/agent9-round3*`, `docs/agent_reports/ARENA_*_AGENT9.md` | Agent 9 | PR #28 |
| `docs/agent-4-long-term-memory/**` | Agent 4 | `arena/774aeba4-arion` |
| `docs/research/agent3-*` | Agent 3 | `arena/b359d664-arion` |
| `docs/agent10-*`, `docs/schemas/agent10/**`, `tests/test_agent10_*` | Agent 10 | `arena/b976ac2b-arion` |
| `docs/agent22-*`, `scripts/audit_agent22_verification_matrix.py`, `tests/test_agent22_*` | Agent 22 | `arena/c1c7c4b5-arion` |
| `docs/agent24-*`, `tests/test_agent24_*` | Agent 24 | `arena/ab1896cc-arion` |
| `docs/agent_reports/**`, `tests/test_round21_outcome_truth.py`, `tests/test_round22_false_success_loop.py`, `tests/test_round3_coordination_gates.py` | Agent 1 | Gates and evidence; no other agent edits them |

## 4. Contested files, by count

Measured with `git merge-tree` (no working tree touched).

| Pair | Conflicted files | Of which production |
| --- | --- | --- |
| a3r3 × a10r3 | 14 | 10 |
| PR #30 × a3r3 | 12 | 8 |
| PR #30 × a10r3 | 12 | 9 |
| PR #30 × a6r3 | 11 | 6 |
| a6r3 × a10r3 | 10 | 8 |
| a6r3 × a3r3 | 9 | 7 |
| PR #30 × `main` | 3 | 0 (the three audit assets) |
| a6r3 × `main` | 2 | 0 |
| a6r3 × a11r3 | 3 | 2 (`guidance.py`, `reflector.py`) |
| a6r3 × a8 | 2 | 2 (`cli.py`, `events.py`) |
| PR #30 × a11r3 | 1 | 1 (`guidance.py`) |
| a12r3 × anything measured | 0 | 0 |

The three audit assets are the single most widely shared edit in the
repository: PR #30, PR #31, a22r3, a27, a19 and a24 all change
`tests/test_issue18_audit_regressions.py` or the two audit scripts.

## 5. Ownership questions the coordinator must settle

1. **`arion/memory/guidance.py` and `reflector.py` on PR #29.** Agent 11's
   branch carries two memory hunks that belong to Agent 6's family and that
   conflict with every contract candidate. They are to be dropped from PR #29
   (see the verdicts document).
2. **`arion/interfaces/cli.py`.** Agent 6 (initiative CLI) and Agent 8
   (maintenance CLI) both change it. The canonical tree needs one owner for the
   CLI wiring; the coordinator proposes Agent 6, with Agent 8's maintenance
   commands registered through a single documented entry point.
3. **ADR-064.** PR #30 and PR #31 each add a different `ADR-064`. Decision D-5
   renumbers PR #31's two ADRs to 067 and 068.
4. **The audit assets.** Whoever ports the canonical contract also reconciles
   `scripts/audit_issue18_*` and `tests/test_issue18_audit_regressions.py`
   against `main`; until then every branch that touches them conflicts with
   `main`.
