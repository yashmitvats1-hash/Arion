# 08 — Approval fatigue

- **Date:** 2026-12-03 · **Status:** **[PROPOSAL]** unless marked **[FACT]** or **[EVIDENCE]**
- Assignment task 10 (investigate how to prevent approval fatigue)
- Labels: **[EVIDENCE]** = external research, cited in §10 with its limits; it is not a measurement of Arion

## 1. The problem, stated precisely

The approval queue is the last gate before a change to the world. Every other control in this package —
policy, boundaries, budgets, grants, the audit chain — assumes that a human who says "approve" has
understood what they are approving. If the queue becomes a rubber stamp, every other control is decorative.

Approval fatigue is the degradation of that understanding under repeated requests. The literature
distinguishes two mechanisms, and they have different fixes:

| Mechanism | What it is | What reverses it |
|---|---|---|
| **Habituation** | A response decrement to a repeated stimulus; it does not require tiredness or loss of interest, and it generalizes to stimuli that look similar | Rest (the response recovers when the stimulus is withheld) and genuine novelty |
| **Fatigue** (security fatigue) | Weariness toward the decisions themselves; shows up as reluctance, avoidance and exception-seeking, not only as fast clicks | Lowering the number of decisions a person is asked to make |
| **Automation bias** | Deferring to a system's output or its confident framing even when one knows better | Removing the system's recommendation; showing raw facts |

The design consequence is the same in all three cases: **reduce the number of prompts structurally, make
each prompt carry the facts, and never let the system persuade.** Training the human to "pay attention" is
not a control.

## 2. What the evidence says

No study has been run on Arion. The following is external evidence, summarized with its limits.

| Finding | Source | Limit |
|---|---|---|
| In 11,429 reviews of agent-authored pull requests by 400 repeat reviewers over seven months, the approval rate rose from 30.1 % to 36.8 % (paired Wilcoxon p < 10⁻⁶); pooled by within-reviewer experience decile the first-to-tenth gap is +14.5 pp. Review latency rose (median 3.9 h → 13.5 h) while inline comments per review fell 22 % (p = 0.0014). The authors read the combination as most consistent with habituation under growing workload rather than rational trust calibration alone | Yu et al., *Habituation at the Gate*, arXiv:2606.22721 (KDD 2026 SE 3.0 workshop) | Observational; cannot establish causality. The authors state three accounts remain possible (trust calibration, deliberation under workload, reflexive habituation). Approval-rate change alone proves neither fatigue nor safety |
| Repeated security warnings produce a measurable drop in visual processing after a single repetition and a large drop after 13; the effect is largely obligatory, not carelessness | Anderson et al., CHI 2015 fMRI study (as reported by Ars Technica, 2015) | Laboratory stimuli; 25 participants |
| Over three weeks, adherence to permission warnings fell from 87 % to 55 % with a static warning and from 87 % to 76 % with a polymorphic one; attention recovered after 24 hours without warnings, but not enough to offset the decline across the workweek | BYU Neurosecurity Lab longitudinal study (fMRI, eye tracking, field experiment; 102 participants, 7,248 warnings) | Mobile app warnings, not agent approvals. Polymorphism is an attention intervention, not a fix for volume |
| Habituation to a frequent non-security notification carried over to a one-time security warning: click-through odds ratio 2.60 at position 15 versus position 1 (p = 0.008). A visually novel stimulus restored the response, which the authors use to argue the effect is generalization, not fatigue | *The Fog of Warnings* (NSF PAR 10176924) | Laboratory; the generalization is to *similar-looking* prompts |
| Clinicians override drug-safety alerts in 49–96 % of cases | van der Sijs et al., JAMIA 2006, as cited by a secondary source | Not fetched in primary form; a different domain |
| Users of a coding agent approve 93 % of permission prompts; the vendor names this "approval fatigue". Its classifier had a 0.4 % false-positive rate and a 17 % false-negative rate on real overeager actions; sandboxing reduced prompts by 84 % | Vendor engineering posts (Anthropic, Oct 2025 and Mar 2026), as summarized by secondary sources | Vendor-reported; the vendor sells the classifier it compares against |
| Oversight measures must make people "aware of the possible tendency of automatically relying or over-relying on the output" (automation bias), and must provide a stop procedure | EU AI Act Article 14(4)(b) and (e) | A legal requirement for high-risk systems; Arion's classification is not assessed here |

**What can be concluded for design.** (1) Volume and similarity are the drivers, so the fix is fewer, more
meaningful prompts — not better wording. (2) Rest restores attention, so routine activity belongs in a
digest. (3) A rising approval rate is a *signal to investigate*, not proof of anything. (4) Confident
system framing increases acceptance, so the brief must contain no recommendation. (5) Similar-looking
low-stakes prompts train the response that then applies to high-stakes ones, so low-stakes prompts should
not exist at all.

## 3. Fatigue in Arion's terms

The following are computable from records this package already specifies; none needs new telemetry.

| Quantity | Definition | Source |
|---|---|---|
| Request rate | Requests per hour, per human, per class | `approval_requests` |
| Decision time | `decided_at − brief first rendered`; p10, median, p90 per class | approval record + `approval.brief.generated` |
| Approve rate | Approved / decided, per class, over a sliding window of ≥ 50 decisions | approval record |
| Streak | Consecutive approvals without a deny or revoke, per class | approval record |
| Deny and revoke rate | Per class | approval record |
| Suppression count | `denial.suppressed` per goal | audit |
| Review disagreement | Share of sampled executed actions the reviewer would not have approved | `oversight.review.*` |
| Rest | Time since the last request in a class | approval record |

Indicators that warrant a look (thresholds are **proposed, not validated** — see §9):

| Indicator | Reading |
|---|---|
| Approve rate > 95 % over ≥ 50 decisions in a class | The gate is either catching nothing worth catching, or is not being read |
| Median decision time < 5 s for a mutating action | The brief is not being read |
| Streak ≥ 30 | The last 30 consequential actions were all waved through |
| Review disagreement > 5 % | The gate is letting through actions the human would not endorse on reflection |
| Suppression count rising | The agent is re-asking for denied things under different spellings |

## 4. Structural prevention

### 4.1 Ask less, because the policy says so

Only consequential actions reach the gate at all ([02 §6](02-autonomy-levels-and-permission-model.md)):
mutating, irreversible, egress (first use of an origin), sensitive targets, medium-or-higher risk reads,
and soft-budget overruns. Read-only, low-risk, in-boundary work never prompts. This is the single largest
lever, and it is a property of the level, not a tuning knob.

| Level | Prompts per consequential action | Why the volume is what it is |
|---|---|---|
| A1 | 0 for mutations (they are denied); approvals only for medium-risk or sensitive reads | No world change is possible |
| A2 | exactly 1 per mutating / egress / sensitive action | No grant exists; the human sees everything |
| A3 | 1 unless a human-created grant covers it | The human pre-authorized a bounded class |
| A4 | 1 unless a grant or an approved template covers it | The human approved a recurring envelope |

Volume falls as levels rise *only because a human authorized a narrower or wider envelope in advance*. The
system never decides on its own to ask less.

### 4.2 Make each "yes" mean something

Exact binding ([04 §3](04-action-brief-and-approval-binding.md)) does not reduce the number of prompts. It
reduces the cost of a wrong "yes" and makes "no" cheap:

- A "yes" authorizes one execution of one payload on one resource set, once, under one policy version.
- A wrong "yes" can be revoked until the moment of consumption.
- Timeout denies. Silence is never consent.
- A "no" is remembered (next section), so a denial is not a cost the agent can retry away.

### 4.3 Never re-ask for what was denied

This is the anti-manipulation core of fatigue control, and it is a hard rule, not a heuristic.

| Rule | Mechanism |
|---|---|
| A denial is remembered against the **canonical** identity `(capability, action, sorted canonical role identities)` for `denial_memory.cooldown_seconds` | [02 §5.5](02-autonomy-levels-and-permission-model.md) |
| A canonical-equivalent re-request (for example `./notes.txt` after `notes.txt`, which the approval identity deliberately treats as different) is **suppressed**: denied with reason "equivalent to a prior denial", emitting `denial.suppressed` | Denied without a prompt |
| A near-equivalent re-request that *does* reach the queue shows the prior denial and a field-by-field diff in its brief | [04 §7](04-action-brief-and-approval-binding.md) |
| One notification per request, plus one escalation at the configured delay | [07 §5](07-notifications.md) |
| No bundling: one approval authorizes one action. No "approve all", no "approve and remember" | [04 §6](04-action-brief-and-approval-binding.md) |
| The agent may state, **in plan review only**, that a grant would remove N prompts — as a neutral fact, never as a precondition for doing what it is already permitted to do | [02 §6](02-autonomy-levels-and-permission-model.md) |
| Rate limit: beyond `max_requests_per_goal_per_hour` the goal **pauses** with reason "approval rate limit" | A runaway prompt loop stops instead of filling the queue |

### 4.4 Make the prompt readable in seconds

A prompt that takes two minutes to read is a prompt that will be skimmed. The brief is a fixed template
with the decision-relevant facts first: what happens, where, with what (digest, size, bounded preview),
why approval is required, what "done" means, what each choice causes, and warnings in plain words. It
contains no prose the human must interpret and no model text except the labelled intent and the labelled
payload preview.

### 4.5 Rest, and what is rejected

- **Digest, not stream.** Routine activity is summarized at `digest_interval_seconds`
  ([07 §4.3](07-notifications.md)). At A1 it is the only routine notification.
- **No attention hacks.** Polymorphic prompts, colour changes, countdowns and "urgent" framing are
  rejected. They are attempts to re-engage attention without reducing volume, they conflict with the
  fixed-template and no-urgency rules, and they are a form of manipulation even when well meant.
- **No batching.** "Approve these five" is bundling. Plan review at A3 is different in kind: the human
  reviews a plan once, and each consequential step is still gated individually unless a grant covers it.

## 5. Adaptive friction: rise automatically, fall only by a human act

**Principle.** Friction may rise automatically; it may never fall automatically. Every raised state is
durable, visible in `arion control status`, and cleared only by an explicit, audited human command.
`oversight.friction.lowered` is emitted only with a `user` actor.

| Trigger (engine-observed) | Automatic effect | Cleared by |
|---|---|---|
| Approve rate > 95 % over ≥ 50 decisions in a class | **Pause** new work in that class; open one `oversight_quality` item asking for a review of the last 10 executed actions in that class | Human completes the review and resumes |
| Streak ≥ 30 in a class | Sample the next 5 executed actions in that class for review | Human completes the review |
| Median decision time < 5 s for mutating approvals over ≥ 20 decisions | Grants in that class → SUSPENDED; class paused pending review | Human re-enables the grant |
| Review disagreement > 5 % | Grants suspended; plan review required for the next goal in that class | Human act |
| Any uncertainty signal | Grants suspended for the goal; mutations require approval | Human act ([02 §7](02-autonomy-levels-and-permission-model.md)) |
| Liveness lease lapse | Installation paused | Human renews and resumes |
| Any policy change | Grants invalidated; pending and approved-unconsumed approvals superseded | Human re-issues |
| Control state unreadable | Work stops | Human fixes the store |

**Why the breaker pauses instead of prompting more.** When a human is rubber-stamping, the tempting
response is to remove the gate; the naive response is to add prompts. Both are wrong. Removing the gate
removes the last check. Adding prompts increases the very volume that caused the habituation. The
proposed response is to stop producing new consequential work in that class and ask for a review of what
was already approved — a pause, which is the one action that cannot be waved through by clicking.

## 6. Measuring decision quality without deceiving the human

| Method | Deception? | What it measures | Cost |
|---|---|---|---|
| Approve rate, streaks, decision time | No | Behavioural correlates | None |
| **Sampled post-hoc review** of executed consequential actions (5 % by default, 100 % of the 5 after a streak) | No — the human knows they are reviewing | Whether the human, with full context and no time pressure, endorses what was approved | Human time |
| Seeded drills (known-bad requests inserted into the queue) | **Yes, if unlabelled** | Whether the human catches a bad request in the live queue | Trust |

**Seeded drills are off by default.** Inserting requests that look real but are not is deception toward the
user, whatever the motive, and this package's restrictions forbid manipulating users. If an owner opts in,
drills are labelled as drills at the time, are never executable, and their results are reported. A
labelled drill measures attention, not habituation to real prompts, so it is a weak instrument; the
sampled review is the primary quality measure. **[OPEN]** Whether to offer drills at all.

A measurement that becomes a target stops being a measurement: if the sampling rule is public, a human can
be careful only when sampled. That is a reason to sample unpredictably, not to hide the practice.

## 7. What this design deliberately does not do

- No auto-approval on timeout, no "approve all", no "trust this kind of action from now on" as a side
  effect of an approval. A grant is a separate artifact, created by the owner, bounded, counted, expiring
  and revocable ([05 §4](05-approval-and-audit-schema.md)).
- No risk score that silently overrides the policy. The policy is the human's; a score may inform a
  review, never a decision.
- No model-authored persuasion: no "this is safe", no confidence numbers, no recommendation, no
  reassurance. The brief states reversibility, retry behaviour and sensitivity as facts.
- No silent move of a class from approval to sampling. That is a policy change, which is a human act.
- No unlabelled seeded requests.

## 8. Invariants

| # | Invariant |
|---|---|
| F1 | A denied action is never re-requested under a canonical-equivalent identity inside the cooldown |
| F2 | One notification per request plus the configured escalation; no nag |
| F3 | No approval authorizes more than one action; there is no "approve all" |
| F4 | Timeout never approves |
| F5 | Friction rises automatically and falls only by an explicit, audited human command |
| F6 | The oversight breaker pauses and asks for review; it never responds to a rubber stamp by adding prompts |
| F7 | No prompt contains model text, a recommendation or urgency framing |
| F8 | Approve rate, streaks and decision time are recorded per class and are never used to reduce friction |
| F9 | Sampled review covers executed actions and is disclosed; unlabelled seeded requests are never inserted by default |
| F10 | The agent may not request a grant as a precondition; it may state the fact in plan review only |
| F11 | A grant is never created as a side effect of an approval |
| F12 | A request-rate overrun pauses the goal instead of queueing more prompts |
| F13 | The approval identity never uses cosmetic variation to re-engage attention |

## 9. Open questions

1. **[OPEN] Thresholds.** 95 %, 5 seconds, 30 approvals, 5 % disagreement are guesses. They need a
   baseline from a real deployment, and a deployment at A2 in the shipped configuration produces no
   approvals at all ([01 §2](01-control-audit.md)), so there is no data to fit them to yet.
2. **[OPEN] Who reviews.** With one owner, sampled review is self-review, which is weak evidence. A second
   human is the multi-principal question left open in [02 §10](02-autonomy-levels-and-permission-model.md).
3. **[OPEN] The digest echo.** Requiring the human to echo the fingerprint digest is the strongest defence
   against approving the wrong thing, and it adds seconds to every decision. Measure decision time with
   and without it before making it mandatory on interactive channels.
4. **[OPEN] Does the breaker itself cause fatigue?** Pausing and asking for review adds a prompt at exactly
   the moment the human is least attentive. It is still the least bad option, but the review prompt should
   be visually and structurally distinct from an approval prompt — a difference of *kind*, not of colour.
5. **[OPEN] A4 schedules.** A recurring template that produces one approval per run can be a slow drip of
   identical prompts. The template's approval should be the unit of consent, with per-run reports in the
   digest; whether a run may ever prompt is a policy question.

## 10. Sources

- Yu, H., Liu, L., Jiang, X., Jia, Y., Wang, S., Qian, P., Chen, Y. *Habituation at the Gate: Rising
  Approval and Declining Scrutiny in Human Review of AI Agent Code.* arXiv:2606.22721v1, 21 Jun 2026.
  <https://arxiv.org/abs/2606.22721v1> (abstract fetched and verified; the approval-rate, decile and
  comment-volume figures in §2 are from the abstract, the latency medians from the indexed full text).
- BYU Neurosecurity Lab, *Tuning Out Security Warnings: A Longitudinal Examination of Habituation Through
  fMRI, Eye Tracking, and Field Experiments.* <https://neurosecurity.byu.edu/misq-longitudinal-2018/>
  (summary page; the field-experiment figures are from that summary).
- Vance, A. et al., *How People Habituate to Mobile Security Warnings in Daily Life: A Longitudinal Field
  Study.* <https://www.cl.cam.ac.uk/events/shb/2017/vance2.pdf> (PDF; figures as indexed).
- *The Fog of Warnings: How Non-essential Notifications Blur with Security.* NSF PAR 10176924.
  <https://par.nsf.gov/servlets/purl/10176924> (figures as indexed).
- Ars Technica, *MRIs show our brains shutting down when we see security prompts*, 20 Mar 2015.
  <https://arstechnica.com/information-technology/2015/03/mris-show-our-brains-shutting-down-when-we-see-security-prompts/>
- European Commission, AI Act Service Desk, *Article 14: Human oversight* (consolidated text as at
  27 Jul 2026). <https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-14>
- Secondary summaries used for the vendor-reported and clinical figures, which were **not** verified
  against primary sources: <https://fintekcafe.com/agent-human-approval-design-guide/>,
  <https://www.beri.net/article/human-in-the-loop-agent-approval-gates-buyers-guide-reviewer-cost-kill-switch>.
  Treat the 93 % approval rate, the 84 % prompt reduction, the 17 % false-negative rate and the 49–96 %
  alert-override range as reported claims, not as established facts.
