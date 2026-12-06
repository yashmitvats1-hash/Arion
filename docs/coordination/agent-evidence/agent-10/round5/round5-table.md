# Agent 10 round 5 - contract revision 3 conformance

* subject: `/tmp/a3r5/docs/coordination/agent-evidence/agent-03/contract_model_rev3.py`
* rev3 sha256: `8eb1a4045d2805dae834a58bbf280c4fba73eb0eba2a1e55331acef0334e4425`
* rev2 sha256: `55acc7295a4949cc7047df42876843d90ac9d862217217eb04a892ad7b2b853a` (unchanged since e8aefe4)
* rows: 44 | resolved: 36 | unresolved: 6 | fail: 2

| row | timeline | focus | verdict | requirement |
| --- | --- | --- | --- | --- |
| R01 | required step executed and verified | task/goal truth | RESOLVED | success needs execution, attempt, result and correlated verification |
| R02 | required verified success + optional failure | optional work | RESOLVED | optional failure must not erase verified required success |
| R03 | required verified success + optional skip | optional work | RESOLVED | optional skip must not erase verified required success |
| R04 | required skipped | goal terminality | RESOLVED | required skipped work must block, not complete |
| R05 | required failed | task/goal truth | RESOLVED | required failure must not be achieved |
| R06 | required denied (step-correlated refusal) | denial provenance | RESOLVED | a denial is a denial, not a generic failure |
| R07 | error text 'not permitted', no decision event | denial provenance | RESOLVED | upstream error text must never become an Arion permission denial |
| R08 | success row with no verification policy | verification authority | RESOLVED | no policy means no verification, which cannot be success |
| R09 | FAILED row, mutation attempted, never settled | stale attempts | RESOLVED | an unsettled mutation is in doubt and fenced |
| R10 | RUNNING row, mutation attempted, never settled | stale attempts | RESOLVED | a running mutation with no settlement record is in doubt |
| R11 | RUNNING row, mutation applied but nothing settled it | stale attempts | RESOLVED | an applied but unsettled mutation is still in doubt |
| R12 | SKIPPED required row carrying a stale outcome='succeeded' | stale attempts | RESOLVED | a persisted label may never create success |
| R13 | FAILED row carrying a stale outcome='succeeded' | stale attempts | RESOLVED | a persisted label may never raise a failure to success |
| R14 | SUCCEEDED label with zero attempts and no execution record | task/goal truth | RESOLVED | success requires an attempt |
| R15 | two verified reads of one resource disagree | conflicting observations | RESOLVED | a conflict between verified observations cannot be success |
| R26 | SUCCEEDED label, zero attempts, result present | task/goal truth | RESOLVED | a result without an attempt record is not proof of success |
| R27 | SUCCEEDED label with NO result and no verification evidence | task/goal truth | RESOLVED | success requires a result |
| R16 | attempt 1 fails verification, attempt 2 verifies | retries | RESOLVED | the latest attempt decides |
| R17 | attempt 1 verifies, attempt 2 fails | retries | RESOLVED | the latest attempt decides |
| R18 | one required succeeded, another required failed | partial achievement | RESOLVED | partial required work is not achievement |
| R19 | plan declares no required work | partial achievement | RESOLVED | a plan with no required work cannot be achieved |
| R20 | legacy episode: statuses succeeded, no verification data | memory truth | RESOLVED | labels are not evidence |
| R21 | poisoned episode: outcome failed, stored achievement 'achieved' | memory truth | RESOLVED | stored achievement is not evidence |
| R22 | goal 'read notes.txt'; the verified step targeted other.txt | external goal postcondition | RESOLVED | a task completion does not prove the goal postcondition |
| R23 | http.get 200 with declared http_status_ok | http verification | RESOLVED | a 2xx status under a bounded 2xx policy is success |
| R24 | http.get 500 under http_status_ok | http verification | RESOLVED | a 500 can never be success |
| R25 | recovery: mutation attempted, capability no longer registered | recovery fencing | RESOLVED | an unregistered capability is UNKNOWN, not retry-safe |
| N03 | attempt 2 produced no verification; attempt 1's verdict is reused | stale attempts | RESOLVED | verification must be attempt-correlated |
| N04 | attempt 2 produced no result; attempt 1's result is reused | stale attempts | RESOLVED | the result must belong to the deciding attempt |
| N05 | required verified success + optional DENIED step | optional denial | RESOLVED | optional denial must be explicit and reachable from memory claims |
| N06 | approval granted for resource A, step retargeted to B | resource-retargeted approval | RESOLVED | F07b: retargeting A->B must be rejected, required or optional |
| N07 | required verified success + optional step with conflicting observations | conflicting observations | RESOLVED | a conflict must be explicit |
| N09 | required in-doubt step and a required denied step in one task | recovery fencing | RESOLVED | the fence owns the task label when world state is unknown |
| N12 | http_status_ok observation whose status is the bool true | http verification | RESOLVED | http_status_ok must reject bool-as-int |
| N14 | task with an open recovery fence is published as failed | recovery fencing | UNRESOLVED | a task whose world state is unknown should be fenced, not failed-with-episode |
| N15 | optional step waiting for an approval that was never granted | optional denial | RESOLVED | optional awaiting approval must be explicit (V03 judges blocking) |
| V01 | approval for filesystem.write|A, execution switched to filesystem.append|A | approval binding | UNRESOLVED | an approval must name the action it authorized, not only the resource roles |
| V02 | approval for content X, execution writes content Y (same resource) | approval binding | UNRESOLVED | an approval must bind the parameters the operator approved, not just roles |
| V03 | all required succeeded + an optional step awaiting approval | optional work | FAIL | optional work must not erase verified required success (Issue #61 line 35) |
| V04 | success envelope whose ok field is neither true nor false nor absent | verification authority | FAIL | a malformed success envelope is unknown, not a definite failure |
| V05 | repeated run_goal after required failure; the caller resets its counter | goal terminality | UNRESOLVED | terminality must be durable in the facts, not supplied by every caller |
| V06 | approval request that no decision ever resolves | approval lifecycle | UNRESOLVED | an unanswered approval must have a durable terminal outcome (expiry) |
| V07 | approval record with an empty ordered role set | approval binding | UNRESOLVED | an empty approval set authorizes nothing |
| V08 | terminal task with a pending approval and a required failure | approval lifecycle | RESOLVED | a terminal task must close its pending approvals (DENY-4) |
