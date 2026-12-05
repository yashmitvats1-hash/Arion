# Agent 10 round 4 - contract model conformance

* subject: `/tmp/a3r4/docs/coordination/agent-evidence/agent-03/contract_model.py`
* subject sha256: `55acc7295a4949cc7047df42876843d90ac9d862217217eb04a892ad7b2b853a`
* rows: 48 | resolved: 39 | fail: 0 | unresolved: 9

| row | timeline | focus | verdict | requirement it is judged against |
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
| R24 | http.get 500 under a plan-requested shape policy | http verification | RESOLVED | a 500 can never be success |
| R25 | recovery: mutation attempted, capability no longer registered | recovery fencing | RESOLVED | an unregistered capability is UNKNOWN, not retry-safe |
| N01 | achieved task, external postcondition unsatisfied | external goal postcondition | RESOLVED | an achieved task whose goal postcondition is unsatisfied blocks |
| N02 | postcondition satisfied but required work failed | external goal postcondition | RESOLVED | a satisfied postcondition cannot rescue failed required work |
| N03 | attempt 2 produced no verification; attempt 1's verdict is reused | stale attempts | UNRESOLVED | verification must be attempt-correlated (Issue #61, task/goal truth) |
| N04 | attempt 2 produced no result; attempt 1's result is reused | stale attempts | UNRESOLVED | the result must belong to the attempt that decides the step |
| N05 | required verified success + optional DENIED step | optional denial | UNRESOLVED | 'optional denial/awaiting approval must be explicit' (Issue #61) |
| N06 | approval granted for resource A, step retargeted to B | resource-retargeted approval | UNRESOLVED | F07b: approving A then retargeting to B must be rejected, required or optional |
| N07 | required verified success + optional step with conflicting observations | conflicting observations | UNRESOLVED | a conflict must be explicit, not silently downgraded for optional work |
| N08 | running step, capability explicitly declared replay-safe | recovery fencing | RESOLVED | a declared replay-safe step may be repeated; an undeclared one may not |
| N09 | required in-doubt step and a required denied step in one task | recovery fencing | UNRESOLVED | when two blockers are true, the durable labels must agree on the dominant one |
| N10 | persisted label 'denied' on a step that was never authorized away | denial provenance | RESOLVED | a label may never manufacture a denial |
| N11 | schema_keys policy with an empty keys list, and an unknown policy | verification authority | RESOLVED | a policy that checks nothing is not verification |
| N12 | http_status_ok observation whose status is the bool true | http verification | UNRESOLVED | http_status_ok must reject bool-as-int (Issue #61, HTTP verification) |
| N13 | repeated run_goal after required failure, budget exhausted | goal terminality | RESOLVED | a repeated run_goal must not mint a fresh failed task |
| N14 | task with an open recovery fence is published as failed | recovery fencing | UNRESOLVED | a task whose world state is unknown should be fenced, not failed-with-episode |
| N15 | optional step waiting for an approval that was never granted | optional denial | UNRESOLVED | 'optional ... awaiting approval must be explicit' (Issue #61) |
| N16 | older avoid, newer verified success | memory truth | RESOLVED | a later verified success corrects prior avoid guidance (MEM-5) |
| N17 | denial after a verified success | memory truth | RESOLVED | a denial governs permission without erasing the achievability slot (MEM-5b) |
| N18 | equal timestamps, avoid then prefer | memory truth | RESOLVED | equal timestamps resolve deterministically to the verified success |
| N19 | achieved task, postcondition still unknown on every repeat | external goal postcondition | RESOLVED | an unverified postcondition keeps the goal active without minting tasks |
| N20 | mutating step whose verification policy is not author-declared | verification authority | RESOLVED | a mutation cannot be verified by a policy the author never declared (V-AUTH-3) |
| N21 | verification authority taken from a historical default | verification authority | RESOLVED | a historical default is not an authoritative declaration (V-AUTH-4) |

## Indistinguishability probes

| probe | name | timeline A | timeline B | step outcome differs | downstream decision identical |
| --- | --- | --- | --- | --- | --- |
| P01 | stale verification verdict | attempt 1 verified, attempt 2 ran and verified nothing | attempt 1 failed, attempt 2 verified | False | True |
| P02 | stale result | attempt 2 produced no result; attempt 1's result is still stored | attempt 2 produced the stored result | False | True |
| P03 | optional denial | optional step was refused by authorization | optional step was skipped before dispatch | True | True |
| P04 | resource-retargeted approval | approval granted for resource A, step executed against A | approval granted for resource A, step retargeted to B | False | True |
| P05 | optional conflicting observation | optional step observed twice with disagreeing results | optional step was skipped before dispatch | True | True |
| P06 | bool status under http_status_ok | http observation whose status is the bool true | http observation with a verified 200 | False | True |
