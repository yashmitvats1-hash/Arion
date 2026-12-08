# Agent 10 round 6 - prior-effect preservation challenge

| case | timeline | required decision | proposed rule | text | subject | index | global_identity | approval_in_identity | raw_digest | replay_safe_dispatch | receipts_only | plan_is_truth | predicate_only |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| C01 | the plan legitimately appends the same line twice | dispatch | dispatch | preserve **!** | preserve **!** | dispatch | dispatch | dispatch | n/a | dispatch | dispatch | n/a | n/a |
| C02 | same file, different content | dispatch | dispatch | preserve **!** | preserve **!** | preserve | dispatch | dispatch | n/a | dispatch | dispatch | n/a | n/a |
| C03 | a second goal appends the same line | dispatch | dispatch | preserve | preserve | preserve | preserve **!** | dispatch | n/a | dispatch | dispatch | n/a | n/a |
| C04 | the replan reorders the plan | preserve | preserve | preserve | preserve | dispatch **!** | preserve | preserve | n/a | preserve | preserve | n/a | n/a |
| C05 | the replan renames the step | preserve | preserve | dispatch **!** | preserve | preserve | preserve | preserve | n/a | preserve | preserve | n/a | n/a |
| C06 | the Agent 25 shape: verified append, later step fails, restart, replan | preserve | preserve | preserve | preserve | preserve | preserve | preserve | n/a | preserve | preserve | n/a | n/a |
| C07 | the earlier attempt may or may not have applied | fence | fence | fence | fence | fence | fence | fence | n/a | fence | fence | n/a | n/a |
| C07b | the same in-doubt attempt, declared idempotent and retry-safe | dispatch | dispatch | dispatch | dispatch | dispatch | dispatch | dispatch | n/a | dispatch | dispatch | n/a | n/a |
| C08 | crash after the effect, before any receipt was written | fence | fence | fence | fence | fence | fence | fence | n/a | fence | dispatch **!** | n/a | n/a |
| C09 | the same params recorded with a different key order | preserve | preserve | preserve | preserve | preserve | preserve | preserve | dispatch **!** | preserve | preserve | n/a | n/a |
| C10 | the approval binding changed but the effect identity did not | preserve | preserve | preserve | preserve | preserve | preserve | dispatch **!** | n/a | preserve | preserve | n/a | n/a |
| C11 | two sandboxes with the same relative path | dispatch | dispatch | preserve **!** | preserve **!** | preserve | dispatch | dispatch | n/a | dispatch | dispatch | n/a | n/a |
| C12 | a verified attempt 1, then attempt 2 in doubt | fence | fence | fence | fence | fence | fence | fence | n/a | fence | fence | n/a | n/a |
| C13 | a preserved step and a freshly dispatched success in one task | achieved | achieved | preserve | preserve | preserve | preserve | preserve | n/a | preserve | preserve | n/a | n/a |
| C14 | the effect is declared idempotent and retry-safe, and already verified | preserve | preserve | preserve | preserve | preserve | preserve | preserve | n/a | dispatch **!** | preserve | n/a | n/a |
| C15 | the replan silently drops a step whose effect already exists | verify_postcondition | verify_postcondition | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | complete **!** | n/a |
| C16 | the literal predicate reading: a verified non-idempotent effect, re-dispatch forbidden, nothing preserved | complete | complete | preserve | preserve | preserve | preserve | preserve | n/a | preserve | preserve | n/a | blocked **!** |

* cases: 17 | proposed rule correct: 17 | shortcut observations: 15 misleading, 0 that happened to agree |
