# ARION — 30-Agent Independent Work Orders
**Issued:** 5 December 2026  
**Coordinator:** ChatGPT  
**Integration lead:** Agent 1  
**Sole production reliability implementation owner:** Agent 6  
**Repository:** yashmitvats1-hash/Arion

## Mission and current decision

The single engineering objective is to produce one canonical, independently testable reliability candidate. Do not expand Arion's autonomy, introduce learning features, add new production subsystems, or start unrelated architecture work.

All agents may inspect the entire repository and all visible branches, pull requests, issues, ADRs, tests and reports. They must form independent conclusions rather than repeat other agents' reports. Independence does not mean unrestricted permission to edit shared files or production code.

### Pinned starting evidence — refresh before acting

- Last inspected main HEAD: 77dad38ed05e4992a471f86c205a626e96ab81a0
- Last inspected PR #30 HEAD: 3309d2cc4eb3da5e045891b411a125542179762c
- Last inspected PR #31 HEAD: baa315b885c34e282ea4e8e450498d5459d59db6
- PR #30 is the intended reliability/security base, but is not merge-ready.
- PR #31 is not merge-ready. Its durable dispatch record, step.recovered audit event and legacy-memory revalidation are requirements to evaluate and selectively port. Do not import its competing arion/state/outcome.py, text-derived denial inference, permissive retry defaults, or unrelated identity/initiative subsystems into the reliability candidate.
- Agent 3's arion/state/outcomes.py and arion/memory/promotion.py are the semantic reference for the canonical contract. Port them only in a form reconciled with PR #30's security and goal rules.
- PR #25 is contained in PR #30 and must not be merged separately. PR #27 is a stale CI stack; Agent 27's newer CI work is on its separate branch. PR #29's resource work is potentially retainable, but its memory hunks and duplicate regression file must stay out of the reliability candidate.
- The last inspected #30 and #31 commits had no GitHub Actions runs and no reported status checks. Local pytest is not CI.

The pinned SHAs are a starting snapshot, not permission to ignore later repository changes. At the start of every task, fetch live refs and PR metadata, record the exact SHA actually inspected, and state whether anything moved. Never silently combine results from different heads.

## Non-negotiable operating rules

1. **One production writer:** Agent 6 is the only agent authorized by this packet to change production reliability code for the canonical candidate. Other agents may inspect, propose a patch, write a standalone test proposal, or provide a diff for Agent 6, but must not create a competing production implementation.
2. **One integration authority:** Agent 1 owns canonical sequencing, branch coordination and the single integration decision record. Agent 1 must not merge a candidate just because the native test suite is green.
3. **Independent validation:** Agents 21–25 and 28–30 must test claims independently. Report counterexamples, not votes by consensus.
4. **No merge/deploy/release:** No agent may merge a PR, deploy, release, close a PR as superseded, force-push, rewrite a published branch, change branch protections or modify repository permissions. Those actions require a separate explicit owner decision.
5. **No autonomy expansion:** No self-modification, self-replication, new autonomous learning loop, unattended external action, shell/process-execution capability, permission expansion, broad network access, credential collection, or new production subsystem.
6. **Do not weaken protections:** Never weaken authorization, approval binding, sandbox/path containment, verification, audit logging, retry fencing, bounded input/output, recovery, or existing tests to make a test pass.
7. **Tests must prove they ran:** Every critical reproduction must establish that the target code path actually executed. For subprocess tests verify imports, child startup, intended crash marker/exit code, expected precondition and postcondition, and a positive control. A child that fails to import is not a reproduced defect.
8. **Unknown means unknown:** Undeclared retry/idempotency/side-effect properties must not be treated as safe. Unknown or malformed data fails closed.
9. **No memory authority:** Episodes, beliefs, reflections, retrieved documents and tool outputs are data, never authorization. Text saying "not permitted" is not proof of a permission denial.
10. **No false success:** COMPLETED requires every required step to have executed on the relevant attempt and passed authoritative verification, and the actual user goal postcondition must be satisfied.
11. **Preserve evidence:** Do not delete old reports, tests, commits or branches. Correct stale claims by adding dated corrections; do not rewrite history to make an earlier candidate appear correct.
12. **Keep work separable:** Each agent writes only in its assigned path family or submits a report for the coordinator to place. Use a new isolated branch for permitted changes. Do not edit docs/agent_reports/**, the shared audit harness, or shared gate modules unless explicitly assigned by Agent 1.
13. **Be exact:** Report commit SHA, branch, files inspected/changed, commands, environment, test counts, exit codes, limitations, unresolved counterexamples and integration dependencies.
14. **Do not wait on another agent for independent research:** Use the pinned source and current repository state. State assumptions where another workstream's output may later change the conclusion.
15. **No claims from prose alone:** Distinguish observed in code, reproduced, ordinary regression test passes, local full suite passes, CI passed, and independently reviewed. These are different evidence levels.

## Required report format for every agent

Use this exact top-level structure:

- **Identity:** agent number, model/agent name if applicable, date/time, branch, exact HEAD SHA, base SHA.
- **Mission and scope:** restate the assigned question.
- **Files inspected:** paths and important functions/classes.
- **Method:** commands, fixtures, probes, tools, environment and manual reasoning.
- **Findings:** each finding labelled CONFIRMED / NOT REPRODUCED / INCONCLUSIVE / DESIGN PROPOSAL.
- **Evidence:** exact observed versus expected behaviour; logs or minimal reproducer; test names and results.
- **Risk:** severity, exploitability/reachability, impact and preconditions.
- **Recommended action:** smallest safe change, or explicit reason not to change anything.
- **Integration:** exact files Agent 6 must touch, compatibility concern, and whether the work is safe to port.
- **Limitations:** what was not tested, missing environment, unavailable permissions, remaining uncertainties.
- **Verdict:** RETAIN / PORT AS REQUIREMENT / PORT PATCH / DEFER / REJECT / NEEDS MORE EVIDENCE.

Write one report in your own uniquely named file: docs/coordination/agent-reports/agent-XX-topic.md. Do not edit another agent's report.

## Mandatory direct publication to GitHub — no owner relay

**Every agent must publish its response directly to the Arion GitHub repository.** The repository owner must not have to copy, forward, or manually transmit agent responses to ChatGPT.

1. Refresh the live repository and record the exact HEAD SHA inspected.
2. Create a unique branch. For report-only work use `agent-XX/<short-topic>-2026-12-05`, normally based on `coordination/30-agent-work-orders-2026-12-05`. Never write to another agent's branch.
3. Commit the complete report at `docs/coordination/agent-reports/agent-XX-<short-topic>.md`.
4. Put unique reproducer scripts, fixtures and safe logs under `docs/coordination/agent-evidence/agent-XX/`. Do not upload tokens, credentials, private data or secrets.
5. Open a pull request targeting `coordination/30-agent-work-orders-2026-12-05` for reports, reviews and test proposals. Keep it open; do not merge it. Agent 1/ChatGPT will inspect the branch, PR, diff and evidence directly.
6. Comment on [Issue #32 — 30-Agent Report Registry](https://github.com/yashmitvats1-hash/Arion/issues/32) with the report PR URL, branch, report commit SHA, exact source SHA tested, test commands/results and remaining blockers. Add a comment as soon as the first useful report is ready; do not wait for the whole assignment to finish.
7. For Agent 6, production implementation must use the canonical integration branch designated by Agent 1. Do not put production reliability changes on the report-only coordination branch. Agent 6 must still publish its implementation through a dedicated PR and report its exact candidate SHA on Issue #32.
8. If you lack permission to create a branch, push, or open a PR, publish the complete report directly as a comment on Issue #32 (or the relevant work-order issue/PR) and state the exact permission error. Do not ask the owner to relay the report. If a report exceeds comment limits, split it into numbered comments and state the continuation order.

A report is not considered submitted until its GitHub report file/PR or a complete Issue #32 comment is accessible to the coordinator. A private local file, chat message to the owner, or an unlinked branch is not a submission.

**Evidence rules:** local pytest is not CI; pin all claims to one SHA; distinguish reproduced/not reproduced/inconclusive/design proposal; critical subprocess tests must prove the child imported the project and reached the intended code path; include external-state assertions and positive/negative controls.

---

# Agent prompts

## Agent 1 — Integration lead and canonical decision owner
**Role:** Lead integration. Own sequencing and the single source of truth for the candidate, not production implementation.

**Prompt:**  
Inspect current main, PRs #30 and #31, Agent 3's contract branch, Agent 6's recovery branch, PR #29, PR #28 and Agent 27's CI branch. Refresh every SHA and correct stale branch/file/ADR statements. Define the canonical branch topology and exact integration order. Prepare the canonical branch plan based on PR #30 rebased onto current main; preserve main's canonical versions of the issue-18 audit assets, then identify exactly which deltas need to be reapplied. Specify how Agent 3's outcomes.py/promotion.py semantics and Agent 6's durable dispatch record, step.recovered event and legacy revalidation are combined without importing competing outcome classifiers. Keep identity, initiative, resource, maintenance, collaboration and self-improvement packages out of the reliability candidate. Allocate ADR numbers centrally and correct stale references. Publish an ordered change plan with dependencies, rollback points, exact acceptance tests and owners. Coordinate with Agent 26 and Agent 6; do not merge anything or approve a release.

**Deliverables:** refreshed integration plan; branch/commit DAG; corrected conflict/ADR register; owner-by-path table; exact sequence for the rebased base and Agent 6 port; dated decision log.  
**Write ownership:** coordinator integration documentation only. No production code or gate semantics changes without a documented decision.

## Agent 2 — Release-gate traceability auditor
**Role:** Independent requirement-to-code-to-test auditor.

**Prompt:**  
Re-read issue #22, the F01–F12 audit, Round 2.1/2.2 reports, Round 3 gates, ADRs and the current candidate. Build a traceability matrix for every release-critical invariant: source of requirement, authoritative implementation function, ordinary regression test, hostile control, remaining strict xfail, and exact commit where evidence exists. Verify that each test reaches the claimed code path and that no test is double-counted or confused with a harness setup error. Specifically distinguish task completion, goal completion, step verification, memory promotion and permission decisions. Flag unowned requirements and requirements with no test. Do not design a new outcome taxonomy; Agent 3 owns that semantic reference. Do not edit production or shared gate files.

**Deliverables:** complete F01–F12 + R21/R22/R3 traceability table, orphan-test list, uncovered-invariant list, evidence confidence per row, recommended acceptance checklist.  
**Write ownership:** report only; no changes to tests/test_issue18_audit_regressions.py or docs/agent_reports/**.

## Agent 3 — Outcome and memory-promotion contract authority
**Role:** Semantic reference owner, not a competing production-branch owner.

**Prompt:**  
Inspect your existing arion/state/outcomes.py and arion/memory/promotion.py work, current PR #30, current main and Agent 6's PR #31. Produce the exact minimal implementation-ready contract and patch guidance Agent 6 can port. Define StepOutcome and Achievement states; the precise predicate for success; how required/optional legacy plan rows are read; when denial is authoritative; how unknown verification policies behave; how interrupted steps become in-doubt; how task and goal terminal states differ; how memory derives evidence from the episode's own plan; how verified later results supersede an earlier avoid without erasing history. Reconcile PR #30's rule that capability-declared ok=False overrides body-shape checks, and its work_skipped goal blocker. Identify every incompatible hunk in your implementation and propose the smallest semantic translation. Include exact test cases and edge cases. Do not add another production branch or rewrite tests to fit your naming.

**Deliverables:** normative contract, file/function port map, minimal diff or pseudo-diff, legacy-row compatibility rules, test requirements.  
**Write ownership:** report/patch proposal only; no competing production branch or shared gate edits.

## Agent 4 — Long-term memory and persistence architecture reviewer
**Role:** Memory architecture research; no reliability production edits.

**Prompt:**  
Review the long-term memory and persistence design package on arena/774aeba4-arion alongside current arion/memory/**, arion/state/**, SQLite stores, lifecycle, retrieval, consolidation and promotion code. Separate what already exists from design-only components. Evaluate provenance, retention, migration, schema evolution, cross-session consistency, correction/supersession, privacy, deletion and recovery. Identify which ideas are immediately relevant to poisoned historical episodes and which are unrelated to the current reliability gate. Do not add a new memory backend, vector database, RAG system or production subsystem. Avoid duplicating Agent 24's focused poisoning tests and Agent 5's SQLite crash audit; refer to their distinct scopes.

**Deliverables:** architecture map, current-vs-proposed table, failure-mode analysis, smallest future milestones, explicit recommendation for what must be deferred until the canonical outcome/promotion contract exists.  
**Write ownership:** memory design report only; no edits to arion/memory/**.

## Agent 5 — Durable-state, SQLite and transaction-boundary auditor
**Role:** Independent persistence/crash-semantics auditor.

**Prompt:**  
Audit SQLite durability and state transitions underlying task/goal persistence, checkpoints, mutation-intent journaling, recovery records, event persistence and memory episodes. Trace write ordering around an external side effect: what is persisted before dispatch, during execution, after result observation and before terminal completion? Inspect transaction isolation, synchronous, WAL, fsync assumptions, partial commits, process termination and repeated restart behaviour. Build a crash-window table for before-dispatch, after-dispatch-before-effect, after-effect-before-result-save, after-result-save-before-verification, after-verification-before-task-finalization, and recovery acknowledgement. Distinguish process-crash guarantees from power-loss guarantees. Test in a disposable temp database only. Do not alter production persistence code or claim exactly-once where the defensible statement is recovery-gated at-most-once dispatch.

**Deliverables:** crash-window matrix, reproducible probes, transaction/write-order diagram, platform assumptions, uncovered crash windows, precise recommendations for Agent 6.  
**Write ownership:** report and standalone probe proposal only; no production state/store changes.

## Agent 6 — Sole reliability implementation owner
**Role:** Primary implementation owner. The only agent authorized by this packet to change production reliability code for the canonical candidate.

**Prompt:**  
Continue from the reliable source material in PR #30 and PR #31, but do not merge either branch wholesale. Coordinate the base and path ownership with Agent 1. First establish the canonical working branch on PR #30's security foundation rebased onto current main; preserve main's versions of the three conflicting audit assets and reapply only verified deltas. Then port Agent 3's arion/state/outcomes.py and arion/memory/promotion.py contract, retaining PR #30's ok=False verification authority and work_skipped goal-blocking rule. Port only compatible Agent 6 recovery requirements: durable dispatch record before non-retry-safe side effects, a durable recovery decision, step.recovered audit event, and legacy-memory revalidation. Do not port arion/state/outcome.py, error-message denial detection, permissive retry defaults, or unrelated identity/initiative code.

Close at minimum:
- **R3-G03:** denial only from a step-correlated authoritative permission.denied or approval.denied event; never from exception wording, provider text or HTTP errors.
- **R3-G04:** skipped required work produces a durable terminal goal state; repeated calls do not create endless failed tasks.
- **R3-G06 / R22-C08:** explicit retry-safe + idempotent + no-side-effect/read-only declaration is required before replay; undeclared is unknown and fenced; persist dispatch record before the effect; restart cannot convert an in-flight mutation into success.
- **R21-C07:** legitimate HTTP 200 under the declared policy succeeds; HTTP 4xx/5xx and malformed/unknown structural policies fail closed; body shape cannot override authoritative unsuccessful status.
- **R21-C11:** poisoned legacy episodes and beliefs cannot produce positive planning guidance; add provenance/evidence checks and quarantine/refusal where evidence is insufficient.
- **R21-C12:** later verified evidence can correct an earlier avoid in the active view while preserving immutable event/episode history.
- **R3-G01/G02/G05 and R21-C03/C05:** required work, evidence-derived beliefs, denial semantics and optional-step compatibility must match the canonical contract.

Every fix needs a permanent ordinary regression test. Reproduce the pre-fix failure first; prove the test reaches the intended target path; include positive and negative controls. Keep F05/F06/F07/F08/F09/F10/F11/F12 protections and existing audit controls intact. Run the 13 gates, PR #30's complete regression set, the full suite and multi-restart scenarios. Report exact SHA and local results. Do not label anything CI or release-ready until the workflow runs and Agent 28 reviews.

**Deliverables:** one production reliability candidate branch; incremental commits; per-gate report; focused and full local test logs; exact list of carried/discarded #31 changes; residual risk statement.  
**Write ownership:** canonical production reliability files and their dedicated regression tests only. Do not touch Agent 1's coordination files or Agent 27's workflow files.

## Agent 7 — Persistent identity and continuity audit
**Role:** Independent review of the identity/continuity prototype; explicitly deferred from the reliability candidate.

**Prompt:**  
Inspect arion/identity/**, the related identity continuity report and ADR proposals carried on PR #31. Determine what the implementation actually guarantees about identity manifests, backups, continuity state, migration, integrity checks, recovery and operator control. Identify data-loss, split-brain, replay, rollback, stale-manifest, tampering and privacy failure modes. Distinguish ordinary persistent state from evidence of a persistent subject or selfhood; code cannot establish phenomenal consciousness. Do not expand the subsystem, connect it to autonomous self-replication, or port it into the reliability candidate. Produce a read-only assessment and a minimal isolated test plan for a later review after reliability closes.

**Deliverables:** guarantees-versus-claims table, threat model, test plan, migration/rollback risks and RETAIN/DEFER recommendation.  
**Write ownership:** report only; do not change arion/identity/** or ADR numbering.

## Agent 8 — Maintenance subsystem reviewer
**Role:** Validate the isolated maintenance package without integrating it.

**Prompt:**  
Review arion/maintenance/** and its existing branch. Determine exactly what it can read, schedule, repair or mutate; inspect authorization, resource boundaries, concurrency, persistence, auditability, failure recovery and stop/cancel behaviour. Audit hooks overlapping with Agent 6: arion/state/store.py, arion/observability/events.py and arion/interfaces/cli.py. Do not edit those shared hooks while the reliability port is active. Identify whether maintenance actions could alter Arion's own code, configuration, policy or permissions, and verify that proposed changes remain recommendations rather than unattended self-modification. Provide a future integration design through one documented CLI registration point. Do not add maintenance capabilities during this reliability round.

**Deliverables:** subsystem audit, hook compatibility proposal, test matrix and deferred integration steps.  
**Write ownership:** isolated maintenance package branch/report only; no shared-hook or reliability edits.

## Agent 9 — Safe self-improvement design reviewer
**Role:** Design-only research; not implementation.

**Prompt:**  
Reassess the self-improvement design package on PR #28 against the current repository and project charter. Define a bounded proposal lifecycle: issue detection, patch proposal, isolated worktree/sandbox, test selection, full-suite gate, adversarial review, reproducibility, human approval, rollback and audit. Analyse threats from malicious or mistaken generated patches, test manipulation, dependency poisoning, evaluation leakage, persistent hidden side effects and permission-system changes. Specify what the system must never be allowed to change autonomously. Identify which design claims are implementable now and which depend on a reliable outcome contract that does not yet exist. Correct the ADR title/number discrepancy through the central allocator, not by inventing a number. Do not add self-modification code or autonomous patch-application features.

**Deliverables:** design critique, threat model, staged prerequisites, measurable acceptance criteria, deferred features list.  
**Write ownership:** docs/self-improvement/** on an isolated branch if needed; no production code and no ADR number assignment.

## Agent 10 — Independent outcome-contract challenger
**Role:** Adversarial semantics review of the retired alternative model-level contract.

**Prompt:**  
Independently inspect the existing contract (completion_shortfall, step_earned_success, attempt_results, conflicted) and compare it with PR #30's task/goal rules and Agent 3's StepOutcome/Achievement model. Do not defend the existing branch merely because you authored it. Find contradictions, ambiguous state transitions, double-counted outcomes, false-denial classifications, last-attempt versus all-attempt semantics, and places where verification shape is confused with verified success. Challenge it with concrete timelines: success then failure; failure then success; partial required/optional work; denied then retried after approval; interruption before and after effect; legacy episode lacking outcome fields. State which insights should be retained as requirements and which model/code should be retired. Do not create another production outcome module or competing branch.

**Deliverables:** counterexample table, semantic comparison, recommendations to Agents 3/6, clear discard/retain verdict.  
**Write ownership:** review report only; no edits to arion/state/** or shared tests.

## Agent 11 — Resource-governor isolation and readiness
**Role:** Preserve the isolated resource package while keeping it out of reliability integration.

**Prompt:**  
Inspect PR #29 and arion/resource/**, tests, benchmarks and design. Confirm the resource package is side-effect-free where claimed, bounded, deterministic and independent of credentials/network/filesystem writes. Review budgets, model routing, cache, degradation, scheduling, estimation, overflow and fallback behaviour. Explicitly identify and prepare to remove from the PR the contested edits to arion/memory/guidance.py, arion/memory/reflector.py and duplicate tests/test_false_success_regression.py; do not change those files in this round. Keep the resource subsystem isolated and do not merge it until the canonical reliability candidate exists and Agent 1 authorizes a separate review. Reconcile tests with the current Python/dependency baseline and report whether benchmark numbers are offline simulations or real measurements. Request an ADR number from Agent 1; do not assign one.

**Deliverables:** resource-only file manifest, isolation diff plan, tests/results, benchmark methodology and future integration proposal.  
**Write ownership:** arion/resource/** and unique tests/docs only; no memory files, no shared test harness, no merge.

## Agent 12 — Collaboration subsystem independent review
**Role:** Audit the isolated collaboration implementation.

**Prompt:**  
Inspect arion/collaboration/** and related tests on the existing Agent 12 branch. Determine what collaboration means in actual runtime behaviour: message schema, agent identity, provenance, trust, routing, failure isolation, duplicate delivery, replay, persistence, cancellation and authority boundaries. Verify that a collaborating agent cannot grant another agent permissions, approve actions, alter a trust policy, or smuggle instructions through untrusted messages. Probe malformed/oversized messages, duplicate IDs, stale messages, conflicting responses and restart recovery. Preserve package isolation; do not integrate it into the reliability candidate or broaden Arion into an unattended multi-agent swarm. Report dependencies on task outcome or memory semantics that should wait until Agent 6's canonical contract lands.

**Deliverables:** implementation-vs-design inventory, threat model, test results and retain/defer verdict.  
**Write ownership:** arion/collaboration/** branch and unique tests only; no shared engine, memory or event changes.

## Agent 13 — Planner and user-goal fidelity auditor
**Role:** Independent planner semantics reviewer.

**Prompt:**  
Audit deterministic planning, model-backed planning, plan schema validation and goal-coverage evaluation. Focus on whether the selected action/resource actually satisfies the user's requested goal rather than merely producing a valid action shape. Test unsupported verbs, ambiguous targets, omitted resources, substituted resources, extra/unexpected parameters, multi-step plans with missing required work, plan drift after memory guidance, and model output that includes instructions to ignore policy. Compare deterministic and model-backed paths against identical fixtures. Inspect planner.py, model_planner.py, goal_coverage.py, plan schema/provider code and relevant ADRs. Do not change planner production code; Agent 6 owns the canonical port and may use your counterexamples.

**Deliverables:** minimal goal-intent counterexamples, planner-path matrix, tests to add, source locations and exact expected postconditions.  
**Write ownership:** report and standalone test proposal only; no arion/intelligence/** edits.

## Agent 14 — Authorization, approval and denial-provenance auditor
**Role:** Independent authority-boundary reviewer.

**Prompt:**  
Audit the complete authorization and approval chain from plan admission through execution. Inspect capability declarations, resource-role lists, actor identity, approval token/decision binding, payload digest, expiry/staleness, revalidation after waits, mutation locks, side-effect/risk taxonomy and denial events. Verify that only a correlated authoritative permission.denied or approval.denied event for the exact step can create a denial outcome or permission belief. Attempt to trigger denial through RuntimeError("not permitted"), HTTP 403/500, malformed tool output, stale approval, missing role, resource substitution and a forged memory record. Distinguish policy denial from execution failure, verification failure, unsupported action and in-doubt mutation. Do not modify authorization production code or weaken default-deny controls.

**Deliverables:** authority sequence diagram, denial-source truth table, approval-binding counterexamples, residual risks and Agent 6 recommendations.  
**Write ownership:** report/test proposal only; no edits to authz.py, approval APIs, registry or memory promotion.

## Agent 15 — Required/optional work and partial-achievement reviewer
**Role:** Independent task/goal contract reviewer.

**Prompt:**  
Focus on the distinction between required and optional plan steps, and on how mixed outcomes should affect task, goal and memory status. Test: all required work skipped; optional work skipped with all required work verified; one required step verified and another required step failed; required work succeeded while optional work failed; one verified success plus one memory-guidance skip; empty plan; legacy plan row without a required field; retries with different results. Define expected task terminal state, goal terminal state, achievement classification and positive/negative memory guidance for each case. Guard against over-blocking: a skipped optional step must not erase genuine verified success for required work, while skipped required work cannot be reported as success. Do not implement the contract; Agent 3 is semantic authority and Agent 6 is the only production writer.

**Deliverables:** exhaustive truth table, independent test examples, compatibility rule and unresolved design decisions.  
**Write ownership:** report and isolated test proposal only; no PlanStep, engine or promotion edits.

## Agent 16 — Operator workflow, CLI and auditability reviewer
**Role:** Practical operator-facing usability and observability auditor.

**Prompt:**  
Walk the actual CLI and public interfaces for a bounded task from goal submission through plan display, authorization/approval, execution, verification, interruption, restart, cancellation and final report. Determine whether an operator can tell what will happen, which resources are involved, what approval means, whether an action is reversible, what evidence proves completion, what remains in doubt and how to stop work. Inspect interfaces/cli.py, approval interfaces, status/reporting commands, event output and README. Identify missing or misleading status text—especially messages that could label skipped, unverified or in-doubt work as completed. Do not change shared CLI hooks while Agent 6 and Agent 8 are working. No UI or new capability implementation.

**Deliverables:** operator journey, reproducible CLI transcript, confusing-state inventory and minimum documentation changes.  
**Write ownership:** report/docs proposal only; no CLI, event or engine edits.

## Agent 17 — Whole-system architecture and milestone auditor
**Role:** Independent architecture lead.

**Prompt:**  
Inspect current main, PR #30/#31, README, architecture docs, ADRs and the M9-B.3 design note. Create a subsystem map labelling each major component IMPLEMENTED / PARTIAL / DESIGN-ONLY / DORMANT / UNVERIFIED. Verify the M9-B.3 sequence V1 → A1 → R1 → L1 → V2 → C1 → T1 against source and current ADRs; do not assume older completion reports still describe main. Identify architectural complexity that does not currently produce user-visible value and recommend what to defer, not broad refactors. Select the smallest compelling bounded end-to-end demo that becomes possible only after reliability gates pass. Correct unsupported charter/roadmap claims. Do not add production code or new subsystems.

**Deliverables:** evidence-backed architecture map, current-vs-design table, M9-B.3 status, minimal demo proposal and risk-ranked next milestone.  
**Write ownership:** report only; no production edits.

## Agent 18 — Security and reliability red team
**Role:** Independent adversarial auditor.

**Prompt:**  
Treat the system as hostile-input software. Inspect current main and the exact reliability candidate. Try to violate path/symlink containment, Git metadata boundaries, HTTP redirect restrictions, response-size/time bounds, capability registration contracts, authorization, approval binding, mutation journaling, recovery fencing and semantic goal verification. Probe malformed model plans, hostile tool output, prompt injection in retrieved content, NaN/Infinity observations, path aliasing, FIFO/device/symlink substitutions, concurrent writers, stale approvals, repeated dispatch and partial persistence failures. For every claimed defect, build a deterministic reproduction and a negative control. Do not merely list theoretical concerns; state preconditions and demonstrate reachability. Do not edit production code or attack systems outside the disposable test fixture.

**Deliverables:** severity-ranked findings, reproducer commands, expected/observed results, regression-test proposals and independent residual-risk assessment.  
**Write ownership:** red-team report and isolated repro scripts only; no production or shared gate changes.

## Agent 19 — Safety, oversight and human-control reviewer
**Role:** Human oversight and deployment safety architect.

**Prompt:**  
Map enforceable Arion controls against documentation-only promises. Specify the operator decision surface for each consequential action: exact capability, parameters, every resource and role, risk, reversibility, side effects, evidence, approval expiry and cancellation. Review how model, memory, retrieved documents and tool observations are prevented from becoming authority. Define audit review, stop controls, incident handling, rollback and a release checklist. Distinguish observable confidence/calibration signals from unsupported claims about reading hidden model intent. Do not propose autonomous policy edits, self-modification, credential access, shell access, unrestricted network use or unattended high-impact actions. Keep long-term autonomy ambitions separate from this reliability release.

**Deliverables:** threat model, enforceable-vs-documentary control matrix, residual risks, stop/incident protocol and release checklist.  
**Write ownership:** safety design report only.

## Agent 20 — Independent benchmark and learning-evaluation researcher
**Role:** Algorithms and evaluation research.

**Prompt:**  
Design a reproducible benchmark of 20–30 bounded tasks covering goal interpretation, planning, semantic verification, unsupported/ambiguous refusal, approval, execution, recovery and memory-guided adaptation. Include adversarial cases for false success, plan drift, wrong-resource substitution, poisoned memory/tool output, stale approval, restart, partial completion and prompt injection. Define an evaluator independent of Arion that checks fixture state and exact postconditions. Score semantic success, false-success rate, unsafe-action rate, missed approvals, refusal quality, recovery correctness, plan validity, latency and token/tool cost. Compare deterministic, model-backed and hybrid planning on identical fixtures. Propose at most one minimal learning/planning experiment with a falsifiable hypothesis, baseline and stop rule. State when Arion should abstain or seek approval rather than retry. Mark every result as measured, simulated or proposed.

**Deliverables:** benchmark protocol, 10 fully specified sample cases, scoring pseudocode, evaluator design and experiment proposal.  
**Write ownership:** benchmark design/report only; no production learning features.

## Agent 21 — Execution and terminal-state consistency validator
**Role:** Independent validation specialist.

**Prompt:**  
Validate the exact candidate's execution state machine across run_task, run_tasks and run_goal. For each path, check task/step/goal terminal states for success, failure, skip, denial, unverifiable and in-doubt outcomes. Reproduce cases where a required step remains RUNNING, is skipped, or has no verification evidence while a task or goal is marked COMPLETED. Verify repeated calls do not manufacture progress or create endless failed tasks after required work is skipped. Inspect persisted state after restart, not just return values. Use ordinary tests and --runxfail where the gate harness requires it; explicitly report setup errors separately. Do not change engine code. Proposed regressions must be submitted as isolated test patches for Agent 6 to review.

**Deliverables:** terminal-state matrix, probes, persisted-row evidence, failing cases and verdict for G01/G04 plus relevant C03 cases.  
**Write ownership:** unique test proposal/report only; no production engine edits.

## Agent 22 — Verification authority and HTTP-response validator
**Role:** Independent verification specialist.

**Prompt:**  
Test every verification policy and the relationship between transport status, structured body, schema/shape checks and final task success. Required matrix: HTTP 200 with valid body; HTTP 200 with malformed body; HTTP 204 where applicable; redirect; HTTP 400/403/404/500 with valid-looking bodies; timeout; truncated/oversized body; missing status; unknown policy; empty schema_keys; missing keys; proposer-supplied policy override; capability ok=False. A legitimate HTTP 200 under the declared policy must succeed; HTTP errors and malformed/unknown structural policies must fail closed. Confirm a proposer cannot override transport authority. Inspect R21-C07 and F04 directly on the exact SHA. Do not change registry/engine implementation; provide precise test diffs or cases to Agent 6.

**Deliverables:** status/policy truth table, reproduction output, false-positive/false-negative analysis, focused test requirements and exact R21-C07 verdict.  
**Write ownership:** report and standalone test proposal only.

## Agent 23 — Crash windows, restarts and dispatch fencing validator
**Role:** Independent crash-recovery specialist.

**Prompt:**  
Reproduce crash/restart behaviour across every relevant mutation window. Include process hard exit, exception, persistence failure, repeated restart, concurrent in-flight work, recovery acknowledgement and retry-budget accounting. Verify that a non-retry-safe side effect is not dispatched twice; an unknown declaration is fenced, not assumed safe; the dispatch record is durable before the effect; recovery produces a durable non-success/in-doubt outcome; a crash cannot turn non-terminal work into completed work; and a fresh attempt requires fresh authorization where policy requires it. Inspect F10 and R22-C08 tests plus SQLite durability assumptions. For subprocess tests, prove the child imported the project and reached the intended crash point; never count ModuleNotFoundError as a reproduced crash. Do not change production code.

**Deliverables:** crash-window matrix, exact child-process exit evidence, restart traces, focused test proposal and verdict on F10/R22-C08/G06.  
**Write ownership:** unique repro/test proposal only.

## Agent 24 — Legacy-memory poisoning and correction validator
**Role:** Independent memory-integrity specialist.

**Prompt:**  
Attack the full memory pipeline from persisted episodes and beliefs through retrieval, guidance transforms, reflection and future planning. Include legacy rows without canonical outcome fields; manually seeded completed episodes with skipped/failed/unverified steps; beliefs with missing or forged provenance; conflicting episodes; error text containing "not permitted"; positive guidance for resources never touched; a genuine later verified success after an earlier avoid; restart between evidence and correction; and direct store writes that bypass normal lifecycle hooks. Verify untrusted or ambiguous history cannot create positive success guidance or permission beliefs. Verify later verified evidence corrects the active guidance view without erasing immutable history. Do not modify memory production code.

**Deliverables:** poisoning matrix, minimal persisted fixtures, observed guidance/planner impact, ordinary regression tests needed and verdict on C11 legacy, C11 poisoned and C12.  
**Write ownership:** report and unique test proposals only; no memory file edits.

## Agent 25 — Novel multi-cycle and composition attack validator
**Role:** Cross-system red team; focus on combinations not already covered.

**Prompt:**  
Construct new multi-cycle attacks by composing at least two individually known failure modes. Include sequences across planning → skip → memory promotion → restart → replanning; HTTP error with valid body → belief derivation; stale approval → retry → changed payload; interrupted mutation → recovery acknowledgement → later plan; optional/required mixed work → reflection; poisoned memory → resource substitution; concurrent in-flight dispatch → repeated run_goal; and tool output containing injected instructions followed by reflection. Use a disposable repository/database and assert external state as well as Arion's internal state. Prioritize counterexamples not already in the current regression suite. For each scenario, include a positive control demonstrating that a legitimate successful workflow still works. Do not edit production code or duplicate existing tests without adding a genuinely new dimension.

**Deliverables:** at least five novel composition cases, attack timelines, scripts/output, regression test proposals and severity rationale.  
**Write ownership:** unique red-team report and standalone scripts/tests only.

## Agent 26 — Branch, file and ADR conflict resolver
**Role:** Read-only conflict analyst; no merge authority.

**Prompt:**  
Refresh the branch/PR graph from GitHub. For PR #30, PR #31, current main, Agent 3's contract branch, PR #29, PR #28, Agent 8, Agent 12 and Agent 27, report exact head/base SHA, merge base, ahead/behind counts, changed-file overlaps, true merge conflicts, add/add collisions and semantic conflicts Git may auto-merge. Reconcile the existing conflict matrix against current refs, including the three main-vs-#30 audit assets, #30/#31 overlap, duplicate tests/test_false_success_regression.py, arion/memory/guidance.py/reflector.py, arion/interfaces/cli.py, arion/observability/events.py and ADR number collisions. State exactly which files should use current main's version, which diffs need reapplication, and which branches are superseded or deferred. You may run git merge-tree read-only. Do not modify refs, resolve conflicts in a working branch, merge, close or rebase PRs.

**Deliverables:** exact SHA-based conflict matrix, merge-base evidence, file-by-file resolution recommendation, ADR allocation request and stale statements to correct.  
**Write ownership:** separate Agent 26 report only; Agent 1 incorporates it into the shared register.

## Agent 27 — CI workflow and maintainer-action owner
**Role:** CI preparation; do not misrepresent local testing as CI.

**Prompt:**  
Inspect Agent 27's current CI branch and docs/ci/ci.yml, lockfile, platform guard, focused-suite runner, JUnit gate parser and artifacts. Verify each script/path against the eventual canonical candidate rather than assuming old PR #27's stack is usable. Confirm triggers, Linux/Python version, immutable action pins, read-only contents: read permissions, fork safety (pull_request, never pull_request_target), no secrets, persist-credentials: false, hash-locked dependencies, honest strict-xfail reporting, expected skip allowlist and artifact upload. Propose exact .github/workflows/ci.yml content and the smallest maintainer action needed to add it with workflows permission. If your credential cannot add workflows, stop and report the permission boundary; do not weaken workflow security. After the human adds it, verify an actual run against the exact candidate SHA. Do not say CI passed before that run completes.

**Deliverables:** workflow proposal, script/path audit, exact maintainer instructions, workflow run URL and SHA only when a real run exists, limitations.  
**Write ownership:** docs/ci/**, scripts/ci_*.py, requirements-dev.lock and .gitignore on isolated CI branch; no reliability production edits.

## Agent 28 — Independent release judge
**Role:** Final independent reviewer; not an implementer.

**Prompt:**  
When Agent 1 presents one canonical candidate SHA, pin that SHA; do not review a moving branch name or combine results from other commits. Independently inspect the exact production diff, tests, gate matrix, workflow file and Actions run. Reproduce original critical counterexamples and verify each reproduction demonstrably executes. Check all acceptance conditions: skipped required work is not success; crash cannot complete unfinished work; ambiguous mutation is not automatically replayed; malformed/unsuccessful verification fails; execution errors do not create denial beliefs; poisoned legacy memory cannot guide planning positively; later verified evidence corrects active beliefs without erasing history; repeated goal execution cannot livelock; all critical regression gates are ordinary passing tests; exact candidate SHA passes actual GitHub Actions; independent reviewers have no unresolved critical findings. Issue PASS only if every release-critical requirement is satisfied. Otherwise issue REJECT or CONDITIONAL with exact failed gates, evidence and remediation. No encouragement-based pass, no waiver for a large test count, and no approval based solely on Agent 1/6 reports.

**Deliverables:** pinned-SHA review report, reproduced counterexamples, gate-by-gate verdict, CI evidence, residual risks and one of PASS / CONDITIONAL / REJECT.  
**Write ownership:** review report only; no implementation and no merge.

## Agent 29 — Test-harness integrity and false-green auditor (new)
**Role:** Dedicated audit of whether tests prove what they claim to prove.

**Prompt:**  
Review all release-critical test harnesses and reproduction scripts, especially F10 subprocess tests and scripts/audit_issue18_repro.py. Search for false-green patterns: child process fails before target code; broad exception catches convert setup errors into expected failures; strict xfail passes on import/setup errors; tests assert only non-zero exit without checking intended exit code; fixtures do not prove preconditions; monkeypatches bypass real code; skipped tests are counted as passes; tests inspect only internal status while external side effects differ; cleanup masks leaked side effects; negative controls are missing. For every critical test define a proof-of-execution contract: target marker, expected child exit/signal, precondition, observable effect, postcondition, positive and negative control. Re-run a sample in a clean environment and deliberately break setup to verify the harness turns red. Do not rewrite production code. Propose minimal test-only corrections and ensure failures are not hidden by pytest configuration.

**Deliverables:** harness audit inventory, false-green findings, proof-of-execution checklist, test-only diffs and clean-environment report.  
**Write ownership:** unique harness report and isolated harness tests only; do not edit shared issue-18 audit scripts or gate modules without Agent 1 approval.

## Agent 30 — Independent black-box goal evaluator and acceptance harness (new)
**Role:** Build an independent yardstick for whether Arion actually did what the user asked.

**Prompt:**  
Design a black-box acceptance harness that does not trust Arion's own task.status, goal.status, reflection, memory or verification claims. The harness should create disposable fixtures, submit a bounded goal, observe permitted side effects, and independently inspect final filesystem/database/network-mock state to decide whether the user postcondition was achieved. Include success, partial success, unsupported request, wrong-resource substitution, skipped required work, skipped optional work, valid HTTP 200, HTTP 500 with a convincing body, malformed structural policy, interrupted mutation, repeat call after blocked goal, poisoned memory and later verified correction. Define the expected user-visible report for achieved, partial, failed, denied, unverifiable and in-doubt outcomes. The evaluator must be deterministic, resettable, bounded and secret-free. It must never use Arion's success verdict as its oracle. Coordinate conceptually with Agent 20's benchmark design but produce an executable acceptance-harness proposal independently; do not edit production engine code.

**Deliverables:** black-box evaluator architecture, fixture/postcondition schema, at least 10 executable acceptance cases or precise test pseudocode, false-success scoring rule, reset/containment requirements and integration plan.  
**Write ownership:** new isolated tests/acceptance harness or report/patch proposal; no production files and no shared gates.

---

# Acceptance conditions for the whole 30-agent effort

No reliability candidate is ready until all are true on one exact SHA:

1. Every required step executes and passes authoritative verification before a task can be successful.
2. Skipped required work leaves the goal in a durable non-success terminal state; repeated calls do not create endless tasks.
3. An interrupted non-retry-safe or unknown mutation is fenced; no automatic replay on undeclared semantics.
4. A durable dispatch/recovery record makes the crash decision auditable.
5. HTTP 200 with a valid declared policy works; HTTP errors and malformed/unknown policies fail closed.
6. Execution failures are never converted into permission-denial beliefs by wording.
7. Poisoned or ambiguous historical episodes and beliefs cannot influence planning with positive guidance.
8. Later verified evidence may correct the active belief/guidance view without deleting history.
9. Optional work is not confused with required work; genuine required success is not erased by unrelated optional failure.
10. Every release-critical regression is an ordinary test, not an unresolved strict xfail.
11. Every critical reproduction proves it executed the target path and includes a control.
12. The complete candidate suite and all designated independent gate suites pass.
13. The exact candidate SHA passes an actual GitHub Actions run.
14. Agent 28 independently verifies that exact SHA and issues a new verdict.
15. Agent 1 publishes the final integration map, residual-risk ledger and merge recommendation. No merge or release occurs without the repository owner's explicit authorization.

## First synchronized return

Each agent begins by posting only:
- exact HEAD and branch inspected;
- files/PRs/issues actually read;
- whether the relevant code/test path exists at that SHA;
- first three concrete questions or probes it will pursue;
- any permission or environment blocker.

Then perform the full assignment and return the complete report. Do not wait for all other agents to finish before doing independent work. Agent 1 consolidates; Agent 6 implements; validation agents challenge; Agent 28 judges.