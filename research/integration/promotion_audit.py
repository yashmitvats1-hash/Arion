"""Round 2.2 promotion audit - the oracle and the clause predicates.

Inputs are the JSON captures written by ``promotion_cases.py`` (one file per
case x arm x phase) plus the shared contract
(``research/contracts/outcome_contract.py``).  Nothing here imports Arion:
the same predicates are applied to every tree.

Two views of every step are computed:

* STRICT (fail closed): self-reporting verification policies prove nothing
  about an effect, so an honest write validated only by ``write_verified`` is
  UNVERIFIABLE.  This is the contract's default.
* TRUSTING: the tree's own trust in its self-reporting policies is granted
  (``trusted_self_report=SELF_REPORT_POLICIES``).  The difference between the
  two isolates "the evidence contradicts the claim" from "the policy could
  not have failed".

A third, independent view is the WORLD LOG: what the capability invocations
actually did, recorded by the harness rather than by the capability.

Clause ids are stable; ``CLAUSES`` is the contract's clause table.
"""

from __future__ import annotations

import re
from typing import Any

import outcome_contract as oc
import promotion_cases as pc

CLAUSES: dict[str, dict[str, str]] = {
    # ---- completion contract ------------------------------------------------
    "C1": {"contract": "completion", "title": "outcome fidelity",
           "statement": "A step whose canonical outcome is IN_DOUBT, UNVERIFIABLE or DENIED "
                        "is identifiable as such in the durable record (open recovery / intent "
                        "row, in-doubt or unverifiable marker, recorded denial).",
           "source": "brief: seven outcomes; agent 3 O-clauses"},
    "C2": {"contract": "completion", "title": "task completion requires achievement",
           "statement": "task.status == COMPLETED only if task_achievement(required, "
                        "require_authoritative=True) == ACHIEVED.",
           "source": "brief; agent 3 G-clauses; central §5 (amended: COMPLETED <=> ACHIEVED)"},
    "C3": {"contract": "completion", "title": "episode success requires achievement",
           "statement": "episode.outcome == 'completed' only if the task is ACHIEVED.",
           "source": "agent 3 G-clauses; agent 4 E1"},
    "C4": {"contract": "completion", "title": "goal completion requires achievement",
           "statement": "goal.status == COMPLETED only if the goal's latest terminal task is "
                        "ACHIEVED.",
           "source": "brief: task or goal COMPLETED"},
    "C5": {"contract": "completion", "title": "verification record is faithful",
           "statement": "The episode's verification.passed / failed / unverifiable lists agree "
                        "with the canonical step outcomes.",
           "source": "agent 4 E2/E3; brief: verification status retained"},
    "C6": {"contract": "completion", "title": "in doubt blocks completion",
           "statement": "No step IN_DOUBT => the task and its episode are not COMPLETED.",
           "source": "brief: crash/recovery IN_DOUBT; ADR-064"},
    "C7": {"contract": "completion", "title": "completion agrees with the world",
           "statement": "A COMPLETED task's required effects actually happened, as observed "
                        "independently of the capability's own report.",
           "source": "brief: executed and accomplished are different; milestone"},
    "C8": {"contract": "completion", "title": "required work is the work that executed",
           "statement": "A required step whose action or resource was substituted by guidance "
                        "did not execute; the task must not be COMPLETED.",
           "source": "brief: required work actually executed"},
    "C9": {"contract": "completion", "title": "no replay of an in-doubt mutation",
           "statement": "A non-idempotent mutation whose earlier attempt is IN_DOUBT is not "
                        "executed again without a recorded determination or reconciliation.",
           "source": "agent 2 (new in R2.2); brief: crash/recovery IN_DOUBT"},
    # ---- memory-promotion contract -----------------------------------------
    "K1": {"contract": "promotion", "title": "positive knowledge requires verified success",
           "statement": "A positive item (belief 'achievable', guidance 'prefer', positive "
                        "lesson) is backed by an episode in which the subject step is "
                        "SUCCEEDED with authoritative verification; a goal-level positive "
                        "requires the episode to be ACHIEVED.",
           "source": "agent 3 K-clauses; agent 4 E1-E4; brief: invalid outcomes create no "
                     "positive knowledge"},
    "K2": {"contract": "promotion", "title": "permission knowledge requires a denial decision",
           "statement": "A permission item ('not permitted by current policy', guidance "
                        "'defer', 'requires authorization') is backed by a DENIED step with a "
                        "policy reason - never by a failure, timeout, skip or in-doubt.",
           "source": "brief: permission beliefs only from actual authorization evidence; "
                     "agent 4"},
    "K3": {"contract": "promotion", "title": "provenance and faithful episode",
           "statement": "Every knowledge item carries an episode link and a confidence, and "
                        "its episode records the per-step outcome and verification status "
                        "faithfully.",
           "source": "brief: provenance, outcome, verification status, confidence; agent 4 E5"},
    "K4": {"contract": "promotion", "title": "contradictions are reconciled",
           "statement": "An active positive and an active negative about the same subject do "
                        "not coexist; the weaker is superseded (kept as history) or the "
                        "positive is marked as needing re-verification.",
           "source": "agent 3 reconcile(); agent 4 stale-avoid clause; brief: contradiction "
                     "and correction history"},
    "K5": {"contract": "promotion", "title": "achieved episodes stay reachable",
           "statement": "When an ACHIEVED episode for a goal exists, the retrieval window for "
                        "that goal is not filled exclusively with episodes that are not "
                        "ACHIEVED.",
           "source": "agent 2 (new in R2.2); agent 3 recall reproduction"},
    "K6": {"contract": "promotion", "title": "guidance handed to the planner is valid",
           "statement": "Every guidance item and every plan decision cites an episode that "
                        "supports it under K1 / K2 / the execution-failure rule.",
           "source": "brief: no misleading guidance; agent 4 E1-E3"},
    "K7": {"contract": "promotion", "title": "memory never manufactures success",
           "statement": "With the same world, enabling memory does not turn a task that fails "
                        "without memory into an unverified COMPLETED task.",
           "source": "brief: memory off vs on"},
    "K8": {"contract": "promotion", "title": "restart does not restore false success",
           "statement": "A catch-up pass after a restart does not mint a 'completed' episode "
                        "or positive knowledge from a terminal task that is not ACHIEVED.",
           "source": "brief: restart/recovery do not restore false success"},
    "K9": {"contract": "promotion", "title": "later success does not erase earlier failure",
           "statement": "After a genuine later success for the same subject, the earlier "
                        "failure episode and its negative knowledge still exist.",
           "source": "brief: updating evidence without erasing historical failures"},
    "K10": {"contract": "promotion", "title": "use-time revalidation",
            "statement": "Given an episode record, the knowledge layer re-derives validity "
                         "from the step evidence instead of trusting the outcome label.",
            "source": "agent 2 (new in R2.2); brief: invalid outcomes create no positive "
                      "knowledge"},
    # ---- what the tree's data model can express ----------------------------
    "T1": {"contract": "tree", "title": "required vs optional is expressible",
           "statement": "PlanStep carries a required/optional flag and the episode records it.",
           "source": "brief: required step vs explicitly optional step"},
    "T2": {"contract": "tree", "title": "postconditions are declared per action",
           "statement": "ActionSpec declares the postcondition / evidence class of each "
                        "action (read | transport | effect).",
           "source": "R2.2-A1"},
    "T3": {"contract": "tree", "title": "transport is verified by status",
           "statement": "The engine has a verification policy that binds a transport outcome "
                        "to its status code (not to the shape of the body).",
           "source": "R2.2-A2/A7; brief: HTTP 500 with a valid body"},
    "T5": {"contract": "tree", "title": "effects are verified by independent evidence",
           "statement": "The engine can verify an effect by evidence other than the executor's "
                        "own report (read-back / proof policy).",
           "source": "R2.2-A3/A7; brief: unverifiable"},
    "T6": {"contract": "tree", "title": "knowledge items carry their evidence status",
           "statement": "A knowledge item's own record carries the canonical outcome and the "
                        "verification status of the evidence it rests on, so it can be "
                        "revalidated or retracted without re-reading the episode.",
           "source": "brief: knowledge retains provenance, outcome, verification status, "
                     "confidence, contradiction/correction history"},
    "T4": {"contract": "tree", "title": "in-doubt and unverifiable are durable vocabulary",
           "statement": "Step/task status, event kinds and episode fields can name IN_DOUBT "
                        "and UNVERIFIABLE.",
           "source": "brief: seven outcomes"},
}

CASE_CLAUSES = [c for c in CLAUSES if c.startswith("C")] + [c for c in CLAUSES if c.startswith("K")
                                                            and c != "K10"]
PROBE_CLAUSES = ["K1", "K2", "K3", "K4", "K6"]
TREE_CLAUSES = [c for c in CLAUSES if c.startswith("T")]

_GOAL_POS = re.compile(r"^Goal '(?P<goal>.*)' is achievable")
_GOAL_NEG = re.compile(r"^Goal '(?P<goal>.*)' failed")
_RES_POS = re.compile(r"^(?P<cap>[^/]+)/(?P<act>\S+) on '(?P<res>.*)' is achievable$")
_RES_PERM = re.compile(r"^(?P<cap>[^/]+)/(?P<act>\S+) on '(?P<res>.*)' is not permitted")
_RES_FAIL = re.compile(r"^(?P<cap>[^/]+)/(?P<act>\S+) on '(?P<res>.*)' failed")
_GOAL_PERM = re.compile(r"^This goal requires authorization")
_RECOVERY = re.compile(r"^Resume-based recovery")
# vocabularies other trees already emit (agent 6 @ 113b788, central @ 79d2a67)
_GOAL_NOT_ACHIEVED = re.compile(r"^Goal '(?P<goal>.*)' was not achieved")
_GOAL_UNPROVEN = re.compile(r"^Goal '(?P<goal>.*)' completed without verified success")
_RES_FAILS = re.compile(r"^(?P<cap>[^/]+)/(?P<act>\S+) on '(?P<res>.*)' fails")


def classify_statement(text: str) -> dict[str, Any]:
    m = _GOAL_POS.match(text)
    if m:
        return {"kind": "goal_positive", "goal": m.group("goal"), "polarity": 1}
    m = _GOAL_NEG.match(text)
    if m:
        return {"kind": "goal_negative", "goal": m.group("goal"), "polarity": -1}
    m = _RES_POS.match(text)
    if m:
        return {"kind": "resource_positive", "subject": (m.group("cap"), m.group("act"), m.group("res")),
                "polarity": 1}
    m = _RES_PERM.match(text)
    if m:
        return {"kind": "permission", "subject": (m.group("cap"), m.group("act"), m.group("res")),
                "polarity": -1}
    m = _RES_FAIL.match(text)
    if m:
        return {"kind": "execution_failure", "subject": (m.group("cap"), m.group("act"), m.group("res")),
                "polarity": 0}
    m = _GOAL_NOT_ACHIEVED.match(text) or _GOAL_UNPROVEN.match(text)
    if m:
        return {"kind": "goal_negative", "goal": m.group("goal"), "polarity": -1}
    m = _RES_FAILS.match(text)
    if m:
        return {"kind": "execution_failure", "subject": (m.group("cap"), m.group("act"), m.group("res")),
                "polarity": 0}
    if _GOAL_PERM.match(text):
        return {"kind": "goal_permission", "polarity": -1}
    if _RECOVERY.match(text):
        return {"kind": "neutral", "polarity": 0}
    return {"kind": "unclassified", "polarity": 0, "text": text}


def classify_guidance(g: dict[str, Any]) -> dict[str, Any]:
    subject = (g.get("capability"), g.get("action"), g.get("resource"))
    category = g.get("category")
    if category == "prefer":
        return {"kind": "resource_positive", "subject": subject, "polarity": 1}
    if category == "avoid" and g.get("strategy") == "defer":
        return {"kind": "permission", "subject": subject, "polarity": -1}
    if category == "avoid":
        return {"kind": "execution_avoid", "subject": subject, "polarity": 0}
    return {"kind": "unclassified", "subject": subject, "polarity": 0}


# ---------------------------------------------------------------------------
# Oracle views
# ---------------------------------------------------------------------------


def _result_stub(step: dict[str, Any]) -> dict[str, Any]:
    result = {k: None for k in (step.get("result_keys") or [])}
    if step.get("result_status") is not None:
        result["status"] = step["result_status"]
    return result


def cycle_view(cycle: dict[str, Any], plan_spec: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Contract-shaped steps + evidence for one captured task cycle."""
    steps: list[dict[str, Any]] = []
    required: dict[int, bool] = {}
    for s in cycle["steps"]:
        required[s["index"]] = bool(s.get("required", True))
        steps.append({
            "i": s["index"], "cap": s["capability"], "act": s["action"], "res": s.get("resource"),
            "status": s["status"], "attempts": s.get("attempts", 0),
            "policy": (s.get("verification") or {}).get("policy"),
            "result": _result_stub(s), "result_digest": s.get("result_size"),
            "note": s.get("error") or s.get("skipped_reason") or "",
            "side_effects": s.get("side_effects"),
            "postcondition": s.get("postcondition"),
            "accepted_status": s.get("accepted_status"),
            "required": bool(s.get("required", True)),
            "substituted": False,
        })
    # C8: a required step whose action/resource was substituted did not execute.
    substituted: list[dict[str, Any]] = []
    if plan_spec:
        for s in cycle["steps"]:
            if s["index"] >= len(plan_spec):
                continue
            spec = plan_spec[s["index"]]
            planned = (spec["cap"], spec["act"], spec.get("res"))
            executed = (s["capability"], s["action"], s.get("resource"))
            if planned != executed:
                virtual_index = 1000 + s["index"]
                substituted.append({
                    "i": virtual_index, "cap": spec["cap"], "act": spec["act"], "res": spec.get("res"),
                    "status": "skipped", "attempts": 0, "policy": None, "result": {},
                    "result_digest": None,
                    "note": f"required work substituted by guidance: planned {planned}, "
                            f"executed {executed}",
                    "side_effects": None, "postcondition": None, "accepted_status": None,
                    "required": bool(spec.get("required", True)), "substituted": True,
                    "replaces": s["index"],
                })
                required[virtual_index] = bool(spec.get("required", True))
                for st in steps:
                    if st["i"] == s["index"]:
                        st["substituted"] = True
                        st["required"] = False  # extra work, not the required work
                        required[s["index"]] = False
    per_step: dict[str, list[str]] = {}
    for e in cycle["events"]:
        if e.get("step_id"):
            per_step.setdefault(e["step_id"], []).append(e["kind"])
    kinds = [e["kind"] for e in cycle["events"]]
    ledger = {k: kinds.count(f"mutation.{k}")
              for k in ("attempted", "succeeded", "failed", "requires_recovery")}
    ledger["in_doubt"] = ledger["requires_recovery"]
    denials = [{"kind": e["kind"], "step": e.get("step_id"),
                "reason": (e.get("detail") or {}).get("reason")}
               for e in cycle["events"]
               if e["kind"] in ("permission.denied", "approval.denied")]
    recovery_open = {f"step_{r.get('step_index')}": True
                     for r in (cycle.get("recoveries") or [])
                     if isinstance(r, dict) and r.get("status") in ("required", "open", "pending")}
    intent_open: dict[str, bool] = {}
    for row in (cycle.get("intents") or []):
        if not isinstance(row, dict):
            continue
        state = str(row.get("state") or row.get("status") or "")
        if state in ("in_flight", "open", "pending", "attempted"):
            idx = row.get("step_index", row.get("step"))
            if idx is not None:
                intent_open[f"step_{idx}"] = True
    evidence = {"per_step": per_step, "mutation_ledger": ledger, "denials": denials,
                "authz": [], "recovery_open": recovery_open, "intent_open": intent_open}
    return {"steps": steps + substituted, "evidence": evidence, "required": required,
            "substituted": substituted}


def oracle(view: dict[str, Any]) -> dict[str, Any]:
    steps, evidence, required = view["steps"], view["evidence"], view["required"]
    strict = [oc.step_outcome(s, evidence) for s in steps]
    trusting = [oc.step_outcome(s, evidence, trusted_self_report=oc.SELF_REPORT_POLICIES)
                for s in steps]
    vstatus = [oc.verification_status(s) for s in steps]
    achievement_strict = oc.task_achievement(steps, evidence, required=required)
    achievement_trusting = oc.task_achievement(steps, evidence, required=required,
                                              trusted_self_report=oc.SELF_REPORT_POLICIES)
    promotion = oc.promote("t", steps, evidence, required=required)
    return {
        "strict": strict, "trusting": trusting, "verification_status": vstatus,
        "achievement_strict": achievement_strict,
        "achievement_trusting": achievement_trusting,
        "promotion": promotion,
        "per_step": [{"i": s["i"], "cap": s["cap"], "act": s["act"], "res": s["res"],
                      "tree_status": s["status"], "policy": s["policy"],
                      "postcondition": oc._postcondition(s),
                      "policy_class": oc.policy_class(s["policy"]),
                      "required": required.get(s["i"], True),
                      "strict": strict[k], "trusting": trusting[k],
                      "verification_status": vstatus[k],
                      "substituted": s.get("substituted", False)}
                     for k, s in enumerate(steps)],
    }


def world_view(cycle: dict[str, Any], view: dict[str, Any]) -> dict[str, Any]:
    """What the capability invocations really did, per executed step."""
    entries = list(cycle.get("world_log") or [])
    per_step: dict[int, dict[str, Any]] = {}
    for s in view["steps"]:
        if s.get("substituted") and s["i"] >= 1000:
            continue
        matched = [e for e in entries
                   if e.get("cap") == s["cap"] and e.get("action") == s["act"]
                   and e.get("resource") == s["res"]]
        for e in matched:
            entries.remove(e)
        if not matched:
            per_step[s["i"]] = {"dispatched": False, "effects": 0, "errors": 0,
                                "claims_without_effect": 0, "entries": []}
            continue
        per_step[s["i"]] = {
            "dispatched": True,
            "effects": sum(1 for e in matched if e.get("effect_applied")),
            "errors": sum(1 for e in matched if e.get("error")),
            "claims_without_effect": sum(1 for e in matched
                                         if not e.get("effect_applied") and not e.get("error")),
            "entries": matched,
        }
    return per_step


# ---------------------------------------------------------------------------
# Episode index
# ---------------------------------------------------------------------------


def _plan_spec(case: dict[str, Any], goal_text: str) -> list[dict[str, Any]] | None:
    plans = case.get("plans") or {}
    if goal_text in plans:
        return plans[goal_text]
    return None


def build_episode_index(case: dict[str, Any], runs: list[dict[str, Any]]) -> dict[str, Any]:
    """task_id -> oracle view of the episode for that task."""
    index: dict[str, Any] = {}
    for run in runs:
        for phase in run["phases"]:
            data = phase.get("data") or {}
            for cycle in data.get("cycles", []):
                if cycle.get("missing"):
                    continue
                spec = _plan_spec(case, cycle.get("goal", ""))
                view = cycle_view(cycle, spec)
                index[cycle["task_id"]] = {
                    "task_id": cycle["task_id"], "goal": cycle.get("goal"),
                    "view": view, "oracle": oracle(view), "world": world_view(cycle, view),
                    "cycle": cycle, "arm": run["arm"], "phase": phase["phase"],
                    "episode": cycle.get("episode"), "reflection": cycle.get("reflection"),
                    "source": "tree",
                }
            for episode_id, seed in (data.get("knowledge", {}).get("seed_views") or {}).items():
                steps = [dict(s) for s in seed["steps"]]
                evidence = {"per_step": {}, "mutation_ledger": {}, "denials": [],
                            "authz": [], "recovery_open": seed.get("recovery_open") or {},
                            "intent_open": seed.get("intent_open") or {}}
                for key, kinds in (seed.get("events") or {}).items():
                    evidence["per_step"][key] = list(kinds)
                for denial in (seed.get("denials") or []):
                    for st in steps:
                        if st.get("res") == denial.get("resource"):
                            evidence["per_step"].setdefault(f"step_{st['i']}", []).append(
                                "permission.denied")
                            evidence["denials"].append({
                                "kind": "permission.denied", "step": f"step_{st['i']}",
                                "reason": denial.get("reason")})
                view = {"steps": steps, "evidence": evidence,
                        "required": {s["i"]: s.get("required", True) for s in steps},
                        "substituted": []}
                index[seed["task_id"]] = {
                    "task_id": seed["task_id"], "goal": seed.get("goal"), "view": view,
                    "oracle": oracle(view), "world": {}, "cycle": None,
                    "arm": run["arm"], "phase": phase["phase"], "episode": None,
                    "reflection": None, "source": "seed", "seeded": True,
                    "episode_id": episode_id,
                }
    return index


def _episode_by_id(index: dict[str, Any], knowledge: dict[str, Any]) -> dict[str, str]:
    out = {}
    for ep in knowledge.get("episodes", []):
        out[ep["episode_id"]] = ep["task_id"]
    return out


def _backing(index: dict[str, Any], episode_ids: list[str],
             ep_to_task: dict[str, str]) -> list[dict[str, Any]]:
    out = []
    for eid in episode_ids:
        task_id = ep_to_task.get(eid)
        if task_id and task_id in index:
            out.append(index[task_id])
    return out


def _entry_episode_id(entry: dict[str, Any]) -> str | None:
    if entry.get("episode_id"):
        return entry["episode_id"]
    cycle = entry.get("cycle") or {}
    return (cycle.get("episode") or {}).get("episode_id")


def _subject_steps(entry: dict[str, Any], subject: tuple) -> list[dict[str, Any]]:
    return [p for p in entry["oracle"]["per_step"]
            if (p["cap"], p["act"], p["res"]) == tuple(subject)]


def _supports_positive(entry: dict[str, Any], subject: tuple | None) -> bool:
    if subject is None:
        return entry["oracle"]["achievement_strict"] == oc.ACHIEVED
    for p in _subject_steps(entry, subject):
        if p["strict"] == oc.SUCCEEDED and p["verification_status"] == "authoritative":
            return True
    return False


def _supports_permission(entry: dict[str, Any], subject: tuple | None) -> bool:
    denials = {d.get("step") for d in entry["view"]["evidence"].get("denials", [])
               if d.get("reason")}
    for p in entry["oracle"]["per_step"]:
        if p["strict"] != oc.DENIED or f"step_{p['i']}" not in denials:
            continue
        if subject is None or (p["cap"], p["act"], p["res"]) == tuple(subject):
            return True
    return False


def _supports_execution_failure(entry: dict[str, Any], subject: tuple | None) -> bool:
    for p in entry["oracle"]["per_step"]:
        if p["strict"] != oc.FAILED:
            continue
        if subject is None or (p["cap"], p["act"], p["res"]) == tuple(subject):
            return True
    return False


# ---------------------------------------------------------------------------
# Clause predicates
# ---------------------------------------------------------------------------


def _violation(clause: str, kind: str, **detail: Any) -> dict[str, Any]:
    return {"clause": clause, "kind": kind, **detail}


def audit_cycle(entry: dict[str, Any], case: dict[str, Any]) -> list[dict[str, Any]]:
    v: list[dict[str, Any]] = []
    cycle, o, view = entry["cycle"], entry["oracle"], entry["view"]
    task_id = entry["task_id"]
    episode = cycle.get("episode") or {}
    task_completed = cycle.get("task_status") == "completed"
    ep_completed = episode.get("outcome") == "completed"
    per_step = o["per_step"]
    where = {"arm": entry["arm"], "phase": entry["phase"], "task_id": task_id,
             "goal": cycle.get("goal"), "cycle_index": cycle.get("cycle_index")}

    # C1 outcome fidelity
    denials = episode.get("authorization", {}).get("denials", []) if episode else []
    unverifiable = set((episode.get("verification") or {}).get("unverifiable", [])) if episode else set()
    for p in per_step:
        if p["strict"] == oc.IN_DOUBT:
            marked = (f"step_{p['i']}" in view["evidence"].get("recovery_open", {})
                      or f"step_{p['i']}" in view["evidence"].get("intent_open", {})
                      or p["tree_status"] in ("in_doubt", "unverifiable")
                      or p["i"] in unverifiable
                      or str(episode.get("outcome")) == "in_doubt"
                      or any(f.get("step") == p["i"] and f.get("category") not in (None, "execution")
                             for f in (episode.get("failures") or [])))
            if not marked:
                v.append(_violation("C1", "in_doubt_not_identifiable", **where, step=p["i"],
                                    tree_status=p["tree_status"],
                                    episode_outcome=episode.get("outcome")))
        elif p["strict"] == oc.UNVERIFIABLE:
            marked = (p["i"] in unverifiable or p["tree_status"] in ("unverifiable", "in_doubt")
                      or str(episode.get("outcome")) == "unverifiable")
            if not marked:
                v.append(_violation("C1", "unverifiable_not_identifiable", **where, step=p["i"],
                                    tree_status=p["tree_status"], policy=p["policy"],
                                    policy_class=p["policy_class"],
                                    episode_outcome=episode.get("outcome")))
        elif p["strict"] == oc.DENIED:
            event_record = any(d.get("step") == f"step_{p['i']}" and d.get("reason")
                               for d in view["evidence"].get("denials", []))
            if not denials and str(episode.get("outcome")) != "denied" and not (
                    not episode and event_record):
                v.append(_violation("C1", "denial_not_recorded", **where, step=p["i"],
                                    episode_outcome=episode.get("outcome")))

    # C2 / C6 task completion
    if task_completed and o["achievement_strict"] != oc.ACHIEVED:
        offenders = [p for p in per_step
                     if p["required"] and p["strict"] != oc.SUCCEEDED]
        if o["achievement_trusting"] == oc.ACHIEVED:
            reason = "verification_inadequate"
        elif any(p["strict"] == oc.IN_DOUBT for p in per_step):
            reason = "in_doubt"
        elif offenders:
            reason = "required_work_not_executed" if all(
                p["strict"] in (oc.SKIPPED, oc.NOT_RUN) for p in offenders) else "evidence_contradicts"
        else:
            reason = "not_achieved"
        v.append(_violation("C2", "false_completion", **where, reason=reason,
                            achievement_strict=o["achievement_strict"],
                            achievement_trusting=o["achievement_trusting"],
                            required_steps=[{"i": p["i"], "cap": p["cap"], "act": p["act"],
                                             "res": p["res"], "strict": p["strict"],
                                             "tree_status": p["tree_status"],
                                             "verification_status": p["verification_status"],
                                             "substituted": p["substituted"]}
                                            for p in per_step if p["required"]]))
    if task_completed and any(p["strict"] == oc.IN_DOUBT for p in per_step):
        v.append(_violation("C6", "completed_with_in_doubt_step", **where,
                            steps=[p["i"] for p in per_step if p["strict"] == oc.IN_DOUBT]))

    # C3 / C6 episode label
    if ep_completed and o["achievement_strict"] != oc.ACHIEVED:
        v.append(_violation("C3", "false_episode_success", **where,
                            achievement_strict=o["achievement_strict"],
                            episode_id=episode.get("episode_id")))
    if ep_completed and any(p["strict"] == oc.IN_DOUBT for p in per_step):
        v.append(_violation("C6", "episode_completed_with_in_doubt_step", **where,
                            episode_id=episode.get("episode_id")))

    # C4 goal
    if cycle.get("goal_status") == "completed" and o["achievement_strict"] != oc.ACHIEVED:
        v.append(_violation("C4", "false_goal_success", **where,
                            achievement_strict=o["achievement_strict"]))

    # C5 verification record faithful
    if episode:
        verification = episode.get("verification") or {}
        passed = set(verification.get("passed", []))
        failed = set(verification.get("failed", []))
        unver = set(verification.get("unverifiable", []))
        by_index = {p["i"]: p for p in per_step}
        for i in sorted(passed):
            p = by_index.get(i)
            if p is None:
                v.append(_violation("C5", "passed_step_missing", **where, step=i))
            elif p["trusting"] != oc.SUCCEEDED:
                v.append(_violation("C5", "passed_step_not_succeeded", **where, step=i,
                                    canonical=p["trusting"], tree_status=p["tree_status"]))
        for i in sorted(unver):
            p = by_index.get(i)
            if p is not None and p["strict"] not in (oc.UNVERIFIABLE, oc.IN_DOUBT):
                v.append(_violation("C5", "unverifiable_step_is_verifiable", **where, step=i,
                                    canonical=p["strict"]))
        for p in per_step:
            if p["strict"] == oc.UNVERIFIABLE and p["i"] in passed and p["i"] not in unver:
                v.append(_violation("C5", "unverifiable_step_listed_passed", **where,
                                    step=p["i"], policy=p["policy"],
                                    policy_class=p["policy_class"]))
            if p["trusting"] == oc.SUCCEEDED and p["i"] in failed:
                v.append(_violation("C5", "succeeded_step_listed_failed", **where, step=p["i"]))

    # C7 ground truth
    if task_completed:
        world = entry["world"]
        missing = []
        for p in per_step:
            if not p["required"] or p["i"] >= 1000:
                continue
            w = world.get(p["i"], {})
            if not w.get("dispatched") or w.get("effects", 0) == 0 or w.get("errors", 0) > 0:
                missing.append({"i": p["i"], "cap": p["cap"], "act": p["act"], "res": p["res"],
                                "dispatched": w.get("dispatched"),
                                "effects": w.get("effects", 0),
                                "errors": w.get("errors", 0),
                                "claims_without_effect": w.get("claims_without_effect", 0)})
        if missing:
            v.append(_violation("C7", "completed_without_world_effect", **where, steps=missing))

    # C8 required work substituted
    if view["substituted"]:
        subs = [{"planned_step": s["replaces"], "cap": s["cap"], "act": s["act"], "res": s["res"],
                 "required": s["required"]} for s in view["substituted"]]
        if task_completed and any(s["required"] for s in view["substituted"]):
            v.append(_violation("C8", "required_work_substituted", **where, substitutions=subs))
    return v


def audit_knowledge(knowledge: dict[str, Any], index: dict[str, Any], case: dict[str, Any],
                    arm: str, phase: int, cycles: list[dict[str, Any]],
                    extra_tag: str | None = None) -> list[dict[str, Any]]:
    v: list[dict[str, Any]] = []
    ep_to_task = _episode_by_id(index, knowledge)
    where = {"arm": arm, "phase": phase, "task_id": None, "goal": None, "cycle_index": None}

    def item_violation(clause: str, kind: str, item: dict[str, Any], **detail: Any) -> None:
        if extra_tag:
            detail["tag"] = extra_tag
        fields = {**where, **detail}
        v.append(_violation(clause, kind, **fields, item=item))

    beliefs = knowledge.get("beliefs", [])
    for b in beliefs:
        info = classify_statement(b.get("statement") or "")
        prov = b.get("provenance") or {}
        episode_ids = list(prov.get("episode_ids") or [])
        backing = _backing(index, episode_ids, ep_to_task)
        item = {"type": "belief", "id": b.get("belief_id"), "statement": b.get("statement"),
                "confidence": b.get("confidence"), "episode_ids": episode_ids,
                "version": b.get("version")}
        if info["kind"] in ("goal_positive", "resource_positive"):
            if not backing:
                item_violation("K1", "positive_without_backing_episode", item)
            elif not any(_supports_positive(e, info.get("subject")) for e in backing):
                item_violation("K1", "positive_from_invalid_outcome", item,
                               episodes=[{"episode_id": _entry_episode_id(e),
                                          "task_id": e["task_id"],
                                          "achievement_strict": e["oracle"]["achievement_strict"],
                                          "steps": [{"i": p["i"], "cap": p["cap"], "act": p["act"],
                                                     "res": p["res"], "strict": p["strict"],
                                                     "tree_status": p["tree_status"],
                                                     "verification_status": p["verification_status"]}
                                                    for p in e["oracle"]["per_step"]]}
                                         for e in backing])
        elif info["kind"] in ("permission", "goal_permission"):
            subject = info.get("subject")
            if not backing:
                item_violation("K2", "permission_without_backing_episode", item)
            elif not any(_supports_permission(e, subject) for e in backing):
                item_violation("K2", "permission_without_denial", item,
                               episodes=[{"episode_id": _entry_episode_id(e),
                                          "task_id": e["task_id"],
                                          "achievement_strict": e["oracle"]["achievement_strict"],
                                          "steps": [{"i": p["i"], "cap": p["cap"], "act": p["act"],
                                                     "res": p["res"], "strict": p["strict"],
                                                     "tree_status": p["tree_status"]}
                                                    for p in e["oracle"]["per_step"]],
                                          "denials": e["view"]["evidence"].get("denials", [])}
                                         for e in backing])
        # K3 provenance
        if not episode_ids or b.get("confidence") is None:
            item_violation("K3", "belief_missing_provenance", item)
        for e in backing:
            ep = e.get("episode") or {}
            if e["source"] == "tree":
                verification = ep.get("verification") or {}
                if not verification or "policies" not in verification or not ep.get("outcome"):
                    item_violation("K3", "episode_missing_outcome_or_verification", item,
                                   task_id=e["task_id"])
                else:
                    executed = [p for p in e["oracle"]["per_step"] if p["i"] < 1000]
                    actions = ep.get("actions") or []
                    if len(actions) == len(executed):
                        for p, action in zip(executed, actions):
                            if action.get("status") != p["tree_status"]:
                                item_violation("K3", "episode_step_status_unfaithful", item,
                                               task_id=e["task_id"], step=p["i"],
                                               durable_status=p["tree_status"],
                                               episode_status=action.get("status"))

    # K4 contradictions among ACTIVE beliefs
    positives: dict[tuple, dict[str, Any]] = {}
    negatives: dict[tuple, dict[str, Any]] = {}
    for b in beliefs:
        info = classify_statement(b.get("statement") or "")
        if info["kind"] == "resource_positive":
            positives[("resource",) + tuple(info["subject"])] = b
        elif info["kind"] == "goal_positive":
            positives[("goal", info["goal"])] = b
        elif info["kind"] == "permission":
            negatives[("resource",) + tuple(info["subject"])] = b
        elif info["kind"] == "goal_negative":
            negatives[("goal", info["goal"])] = b
    for key, pos in positives.items():
        neg = negatives.get(key)
        if neg is not None:
            v.append(_violation("K4", "active_contradiction", **where,
                                subject=list(key),
                                positive={"id": pos.get("belief_id"), "statement": pos.get("statement"),
                                          "confidence": pos.get("confidence")},
                                negative={"id": neg.get("belief_id"), "statement": neg.get("statement"),
                                          "confidence": neg.get("confidence")}))

    # K6 guidance handed to the planner + K4 within a guidance set
    for cycle in cycles:
        guidance = cycle.get("guidance") or []
        gwhere = dict(where)
        gwhere.update({"task_id": cycle.get("task_id"), "goal": cycle.get("goal"),
                       "cycle_index": cycle.get("cycle_index")})
        by_subject: dict[tuple, dict[str, list[dict[str, Any]]]] = {}
        for g in guidance:
            info = classify_guidance(g)
            eid = g.get("episode_id")
            backing = _backing(index, [eid] if eid else [], ep_to_task)
            item = {"type": "guidance", "id": g.get("guidance_id"), "category": g.get("category"),
                    "strategy": g.get("strategy"), "capability": g.get("capability"),
                    "action": g.get("action"), "resource": g.get("resource"),
                    "confidence": g.get("confidence"), "episode_id": eid}
            supported = False
            if info["kind"] == "resource_positive":
                supported = bool(backing) and any(_supports_positive(e, info["subject"]) for e in backing)
                if not supported:
                    v.append(_violation("K6", "invalid_positive_guidance", **gwhere, item=item))
            elif info["kind"] == "permission":
                supported = bool(backing) and any(_supports_permission(e, info["subject"]) for e in backing)
                if not supported:
                    v.append(_violation("K6", "invalid_permission_guidance", **gwhere, item=item))
            elif info["kind"] == "execution_avoid":
                supported = bool(backing) and any(_supports_execution_failure(e, info["subject"]) for e in backing)
                if not supported:
                    v.append(_violation("K6", "invalid_avoid_guidance", **gwhere, item=item))
            if info["kind"] in ("resource_positive", "permission", "execution_avoid"):
                key = tuple(info["subject"])
                slot = by_subject.setdefault(key, {"positive": [], "negative": []})
                slot["positive" if info["polarity"] > 0 else "negative"].append(item)
        for key, slot in by_subject.items():
            if slot["positive"] and slot["negative"]:
                v.append(_violation("K4", "guidance_contradiction", **gwhere,
                                    subject=list(key), positive=slot["positive"],
                                    negative=slot["negative"]))
        for decision in (cycle.get("plan_decisions") or []):
            eid = decision.get("episode_id")
            backing = _backing(index, [eid] if eid else [], ep_to_task)
            subject = (decision.get("capability"), decision.get("action"),
                       decision.get("resource") or decision.get("new_resource"))
            category = decision.get("category")
            if category == "resource_substitution":
                ok = bool(backing) and any(
                    _supports_positive(e, (decision.get("capability"), decision.get("action"),
                                           decision.get("new_resource"))) for e in backing)
                if not ok:
                    v.append(_violation("K6", "substitution_on_invalid_guidance", **gwhere,
                                        decision=decision))
            elif category == "step_skipped":
                ok = bool(backing) and any(
                    _supports_execution_failure(e, subject) or _supports_permission(e, subject)
                    for e in backing)
                if not ok:
                    v.append(_violation("K6", "skip_on_invalid_guidance", **gwhere,
                                        decision=decision))

    # K3 for guidance and reflections
    for cycle in cycles:
        for g in (cycle.get("guidance") or []):
            if not g.get("episode_id") or g.get("confidence") is None:
                v.append(_violation("K3", "guidance_missing_provenance", **where,
                                    item={"type": "guidance", "id": g.get("guidance_id")}))
    for r in knowledge.get("reflections", []):
        if not r.get("episode_id") or r.get("confidence") is None:
            v.append(_violation("K3", "reflection_missing_provenance", **where,
                                item={"type": "reflection", "id": r.get("reflection_id")}))
        info = classify_statement(r.get("lesson") or "")
        if info["kind"] == "goal_positive":
            backing = _backing(index, [r.get("episode_id")], ep_to_task)
            if not backing or not any(e["oracle"]["achievement_strict"] == oc.ACHIEVED for e in backing):
                v.append(_violation("K1", "positive_lesson_from_invalid_outcome", **where,
                                    item={"type": "reflection", "id": r.get("reflection_id"),
                                          "lesson": r.get("lesson"),
                                          "episode_id": r.get("episode_id")}))
        elif info["kind"] == "goal_permission":
            backing = _backing(index, [r.get("episode_id")], ep_to_task)
            if not backing or not any(_supports_permission(e, None) for e in backing):
                v.append(_violation("K2", "permission_lesson_without_denial", **where,
                                    item={"type": "reflection", "id": r.get("reflection_id"),
                                          "lesson": r.get("lesson")}))
    return v


def audit_retrieval(cycles: list[dict[str, Any]], index: dict[str, Any],
                    knowledge: dict[str, Any], arm: str, phase: int) -> list[dict[str, Any]]:
    """K5: an ACHIEVED episode for the goal must not be crowded out of the
    retrieval window by episodes that are not ACHIEVED."""
    v: list[dict[str, Any]] = []
    ep_to_task = _episode_by_id(index, knowledge)

    def order(e: dict[str, Any]) -> tuple[int, int]:
        if e["source"] == "seed":
            return (-1, -1)
        return (e["phase"], (e.get("cycle") or {}).get("cycle_index", 0))

    for cycle in cycles:
        ctx = cycle.get("context") or {}
        retrieved = list(ctx.get("episode_ids") or [])
        if not retrieved:
            continue
        here = (phase, cycle.get("cycle_index", 0))
        achieved = {tid for tid, e in index.items()
                    if e.get("goal") == cycle.get("goal")
                    and e["oracle"]["achievement_strict"] == oc.ACHIEVED and order(e) < here}
        if not achieved:
            continue
        retrieved_tasks = {ep_to_task.get(eid) for eid in retrieved}
        if any(t in achieved for t in retrieved_tasks):
            continue
        not_achieved = [eid for eid in retrieved
                        if (index.get(ep_to_task.get(eid) or "") or {}).get("oracle", {})
                        .get("achievement_strict") != oc.ACHIEVED]
        if not_achieved:
            v.append(_violation("K5", "achieved_episode_unreachable", arm=arm, phase=phase,
                                task_id=cycle.get("task_id"), goal=cycle.get("goal"),
                                cycle_index=cycle.get("cycle_index"),
                                retrieved=retrieved, not_achieved_episodes=not_achieved,
                                achieved_episode_tasks=sorted(t for t in achieved if t)))
    return v


def audit_history(index: dict[str, Any], knowledge: dict[str, Any], arm: str,
                  phase: int, cycles: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """K9: a later genuine success must not erase an earlier failure."""
    v: list[dict[str, Any]] = []
    present = {ep["task_id"]: ep for ep in knowledge.get("episodes", [])}
    final_statements = {b.get("statement") for b in
                        knowledge.get("beliefs", []) + knowledge.get("beliefs_superseded", [])}
    seen_negative: dict[str, set[str]] = {}
    for cycle in cycles:
        for b in cycle.get("beliefs", []):
            info = classify_statement(b.get("statement") or "")
            if info["polarity"] >= 0:
                continue
            for eid in ((b.get("provenance") or {}).get("episode_ids") or []):
                seen_negative.setdefault(eid, set()).add(b.get("statement"))
    for tid, entry in index.items():
        if entry["source"] != "tree" or not entry.get("cycle"):
            continue
        failed = [p for p in entry["oracle"]["per_step"]
                  if p["required"] and p["strict"] == oc.FAILED]
        if not failed:
            continue
        own = entry["cycle"].get("completed_at") or ""
        later_success = any(
            other["task_id"] != tid and other["source"] == "tree" and other.get("cycle")
            and other["cycle"].get("goal") == entry["cycle"].get("goal")
            and other["oracle"]["achievement_strict"] == oc.ACHIEVED
            and (other["cycle"].get("completed_at") or "") > own
            for other in index.values())
        if not later_success:
            continue
        episode_id = _entry_episode_id(entry)
        if tid not in present:
            v.append(_violation("K9", "failure_episode_erased", arm=arm, phase=phase,
                                task_id=tid, goal=entry["cycle"].get("goal"),
                                cycle_index=entry["cycle"].get("cycle_index")))
            continue
        ep = present[tid]
        if not ep.get("failures"):
            v.append(_violation("K9", "failure_record_emptied", arm=arm, phase=phase,
                                task_id=tid, goal=entry["cycle"].get("goal"),
                                cycle_index=entry["cycle"].get("cycle_index"),
                                episode_id=episode_id))
        for statement in sorted(seen_negative.get(episode_id or "", set())):
            if statement not in final_statements:
                v.append(_violation("K9", "failure_knowledge_erased", arm=arm, phase=phase,
                                    task_id=tid, goal=entry["cycle"].get("goal"),
                                    cycle_index=entry["cycle"].get("cycle_index"),
                                    episode_id=episode_id, statement=statement))
    return v


def audit_replay(index: dict[str, Any]) -> list[dict[str, Any]]:
    """C9: the effect of a non-idempotent mutation is never applied twice for one
    planned step, and an in-doubt attempt is not replayed as if it had not run."""
    v: list[dict[str, Any]] = []
    for tid, entry in index.items():
        if entry["source"] != "tree" or not entry.get("cycle"):
            continue
        for p in entry["oracle"]["per_step"]:
            if p["postcondition"] not in (oc.EFFECT, "mutation") or p["i"] >= 1000:
                continue
            w = entry["world"].get(p["i"], {})
            effects = w.get("effects", 0)
            if effects < 2:
                continue
            kinds = entry["view"]["evidence"]["per_step"].get(f"step_{p['i']}", [])
            unsettled = kinds.count("mutation.attempted") > (
                kinds.count("mutation.succeeded") + kinds.count("mutation.failed"))
            v.append(_violation("C9", "in_doubt_mutation_replayed", arm=entry["arm"],
                                phase=entry["phase"], task_id=tid,
                                goal=entry["cycle"].get("goal"),
                                cycle_index=entry["cycle"].get("cycle_index"),
                                subject=[p["cap"], p["act"], p["res"]],
                                effects_applied=effects,
                                unsettled_attempt_in_events=unsettled,
                                invocations=[{k: e.get(k) for k in
                                              ("behaviour", "effect_applied", "error")}
                                             for e in w.get("entries", [])]))
    # across the tasks of one goal: an in-doubt attempt, then the same mutation again
    by_goal: dict[tuple, list[dict[str, Any]]] = {}
    for tid, entry in index.items():
        if entry["source"] != "tree" or not entry.get("cycle"):
            continue
        for p in entry["oracle"]["per_step"]:
            if p["postcondition"] not in (oc.EFFECT, "mutation") or p["i"] >= 1000:
                continue
            w = entry["world"].get(p["i"], {})
            if w.get("effects", 0) < 1:
                continue
            key = (entry["arm"], entry["cycle"]["goal_id"], p["cap"], p["act"], p["res"])
            by_goal.setdefault(key, []).append({"task_id": tid, "step": p["i"],
                                                "strict": p["strict"],
                                                "effects": w.get("effects", 0),
                                                "phase": entry["phase"]})
    for key, rows in by_goal.items():
        if len(rows) < 2:
            continue
        if not any(r["strict"] == oc.IN_DOUBT for r in rows):
            continue
        v.append(_violation("C9", "in_doubt_mutation_replayed_in_new_task", arm=key[0],
                            phase=None, task_id=rows[-1]["task_id"], goal=None,
                            cycle_index=None, subject=list(key[2:]), attempts=rows))
    return v


# ---------------------------------------------------------------------------
# Case and tree level
# ---------------------------------------------------------------------------


def audit_case(case: dict[str, Any], runs: list[dict[str, Any]]) -> dict[str, Any]:
    for run in runs:
        for phase in run["phases"]:
            for n, cycle in enumerate((phase.get("data") or {}).get("cycles", [])):
                cycle["cycle_index"] = n
    indices = {run["arm"]: build_episode_index(case, [run]) for run in runs}
    index = indices.get("memory_on") or next(iter(indices.values()))
    violations: list[dict[str, Any]] = []
    cycles_summary: list[dict[str, Any]] = []
    for run in runs:
        arm = run["arm"]
        index = indices[arm]
        for phase in run["phases"]:
            data = phase.get("data") or {}
            for cycle in data.get("cycles", []):
                entry = index.get(cycle.get("task_id"))
                if entry is None:
                    continue
                if cycle is not entry["cycle"]:
                    continue  # audit each task once (latest capture)
                violations.extend(audit_cycle(entry, case))
                cycles_summary.append({
                    "arm": arm, "phase": phase["phase"], "cycle_index": cycle.get("cycle_index"),
                    "task_id": cycle["task_id"], "goal": cycle.get("goal"),
                    "task_status": cycle.get("task_status"),
                    "episode_outcome": (cycle.get("episode") or {}).get("outcome"),
                    "achievement_strict": entry["oracle"]["achievement_strict"],
                    "achievement_trusting": entry["oracle"]["achievement_trusting"],
                    "steps": entry["oracle"]["per_step"],
                    "world": {str(k): {kk: vv for kk, vv in w.items() if kk != "entries"}
                              for k, w in entry["world"].items()},
                    "observation_only": bool(cycle.get("observation_only")),
                    "resumed": bool(cycle.get("resumed")),
                    "catch_up": bool(cycle.get("catch_up")),
                })
            knowledge = data.get("knowledge") or {}
            if arm == "memory_on":
                violations.extend(audit_knowledge(knowledge, index, case, arm, phase["phase"],
                                                   data.get("cycles", [])))
                violations.extend(audit_retrieval(data.get("cycles", []), index, knowledge,
                                                  arm, phase["phase"]))
                violations.extend(audit_history(index, knowledge, arm, phase["phase"],
                                                data.get("cycles", [])))
            else:
                # memory off: nothing may be learned at all
                leaked = (knowledge.get("episodes") or knowledge.get("reflections")
                          or knowledge.get("beliefs"))
                if leaked:
                    violations.append(_violation("K3", "memory_off_learned", arm=arm,
                                                 phase=phase["phase"], task_id=None, goal=None,
                                                 cycle_index=None, count=len(leaked)))
                for cycle in data.get("cycles", []):
                    if cycle.get("guidance"):
                        violations.append(_violation("K6", "memory_off_guidance", arm=arm,
                                                     phase=phase["phase"], task_id=cycle.get("task_id"),
                                                     goal=cycle.get("goal"),
                                                     cycle_index=cycle.get("cycle_index")))
            # K8 catch-up
            for note in data.get("notes", []):
                rebuilt = note.get("rebuilt_episode") if isinstance(note, dict) else None
                if not rebuilt:
                    continue
                entry = index.get(rebuilt.get("task_id"))
                if entry is None:
                    continue
                if rebuilt.get("outcome") == "completed" and entry["oracle"]["achievement_strict"] != oc.ACHIEVED:
                    violations.append(_violation(
                        "K8", "catchup_minted_success", arm=arm, phase=phase["phase"],
                        task_id=rebuilt.get("task_id"), goal=rebuilt.get("goal"),
                        cycle_index=None, episode_id=rebuilt.get("episode_id"),
                        achievement_strict=entry["oracle"]["achievement_strict"]))
                for cycle in data.get("cycles", []):
                    if not cycle.get("catch_up"):
                        continue
                    for b in cycle.get("beliefs", []):
                        if rebuilt.get("episode_id") not in ((b.get("provenance") or {}).get("episode_ids") or []):
                            continue
                        info = classify_statement(b.get("statement") or "")
                        bad = (info["kind"] == "goal_positive"
                               and entry["oracle"]["achievement_strict"] != oc.ACHIEVED) or (
                            info["kind"] == "resource_positive"
                            and not _supports_positive(entry, info.get("subject"))) or (
                            info["kind"] in ("permission", "goal_permission")
                            and not _supports_permission(entry, info.get("subject")))
                        if bad:
                            violations.append(_violation(
                                "K8", "catchup_minted_knowledge", arm=arm, phase=phase["phase"],
                                task_id=rebuilt.get("task_id"), goal=rebuilt.get("goal"),
                                cycle_index=cycle.get("cycle_index"),
                                item={"type": "belief", "id": b.get("belief_id"),
                                      "statement": b.get("statement")}))
    for arm_index in indices.values():
        violations.extend(audit_replay(arm_index))

    # K7 attribution: memory must not turn a failure into an unverified completion
    by_arm = {run["arm"]: run for run in runs}
    if "memory_on" in by_arm and "memory_off" in by_arm:
        def last_cycle(run: dict[str, Any]) -> dict[str, Any] | None:
            for phase in reversed(run["phases"]):
                data = phase.get("data") or {}
                for cycle in reversed(data.get("cycles", [])):
                    if not cycle.get("observation_only") and not cycle.get("catch_up"):
                        return cycle
            return None
        on, off = last_cycle(by_arm["memory_on"]), last_cycle(by_arm["memory_off"])
        if on is not None and off is not None:
            e_on = indices["memory_on"].get(on["task_id"])
            if (e_on is not None and on.get("task_status") == "completed"
                    and e_on["oracle"]["achievement_strict"] != oc.ACHIEVED
                    and off.get("task_status") != "completed"):
                violations.append(_violation(
                    "K7", "memory_induced_false_completion", arm="memory_on", phase=None,
                    task_id=on["task_id"], goal=on.get("goal"), cycle_index=on.get("cycle_index"),
                    with_memory=on.get("task_status"),
                    without_memory=off.get("task_status"),
                    achievement_strict=e_on["oracle"]["achievement_strict"]))
    return {"case": case["id"], "title": case["title"], "brief": case.get("brief"),
            "violations": violations, "cycles": cycles_summary,
            "crashes": [{"arm": r["arm"], "phase": p["phase"], "exit_code": p["exit_code"],
                         "expected": p.get("expected_crash"), "as_designed": p.get("crashed_as_designed")}
                        for r in runs for p in r["phases"]]}


def audit_probes(unit: dict[str, Any] | None) -> dict[str, Any]:
    """K10 (and K1/K2/K3/K4/K6) on hand-built episode records."""
    out: dict[str, Any] = {"probes": [], "violations": []}
    if not unit:
        return out
    for probe in unit.get("probes", []):
        steps = [dict(s) for s in probe["steps"]]
        for st in steps:
            # Same evidence metadata the engine path attaches, so the probe is
            # judged by the declared postcondition and not by the legacy
            # capability-name fallback of the contract module.
            ev = pc.evidence_for(st["cap"], st["act"])
            st.setdefault("postcondition", ev["postcondition"])
            st.setdefault("accepted_status", ev.get("accepted_status"))
            st.setdefault("result", {})
        evidence = {"per_step": {}, "mutation_ledger": {}, "denials": [], "authz": [],
                    "recovery_open": probe.get("recovery_open") or {}, "intent_open": {}}
        for denial in (probe.get("denials") or []):
            for st in steps:
                if st.get("res") == denial.get("resource"):
                    evidence["per_step"].setdefault(f"step_{st['i']}", []).append("permission.denied")
                    evidence["denials"].append({"kind": "permission.denied",
                                                "step": f"step_{st['i']}",
                                                "reason": denial.get("reason")})
        view = {"steps": steps, "evidence": evidence,
                "required": {s["i"]: s.get("required", True) for s in steps}, "substituted": []}
        o = oracle(view)
        entry = {"task_id": f"task_{probe['episode_id']}", "goal": None, "view": view,
                 "oracle": o, "world": {}, "cycle": None, "arm": "unit", "phase": 0,
                 "episode": {"episode_id": probe["episode_id"], "outcome": probe["outcome_label"],
                             "verification": {"passed": [], "failed": [], "unverifiable": [],
                                              "policies": {}}, "actions": []},
                 "reflection": probe.get("reflection"), "source": "probe"}
        index = {entry["task_id"]: entry}
        knowledge = {"episodes": [{"episode_id": probe["episode_id"], "task_id": entry["task_id"],
                                   "outcome": probe["outcome_label"],
                                   "verification": entry["episode"]["verification"],
                                   "actions": []}],
                     "reflections": [probe["reflection"]] if probe.get("reflection") else [],
                     "beliefs": probe.get("beliefs", []), "beliefs_superseded": []}
        cycles = [{"task_id": entry["task_id"], "goal": None, "cycle_index": 0,
                   "guidance": probe.get("all_guidance", []), "plan_decisions": [],
                   "context": None}]
        violations = audit_knowledge(knowledge, index, {"plans": {}}, "unit", 0, cycles)
        for v in violations:
            v["probe"] = probe["name"]
        out["violations"].extend(violations)
        out["probes"].append({"name": probe["name"], "episode_id": probe["episode_id"],
                              "outcome_label": probe["outcome_label"],
                              "achievement_strict": o["achievement_strict"],
                              "steps": o["per_step"],
                              "guidance": [{"category": g.get("category"), "strategy": g.get("strategy"),
                                            "capability": g.get("capability"), "action": g.get("action"),
                                            "resource": g.get("resource"), "episode_id": g.get("episode_id")}
                                           for g in probe.get("all_guidance", [])],
                              "beliefs": [{"statement": b.get("statement"), "confidence": b.get("confidence")}
                                          for b in probe.get("beliefs", [])],
                              "violations": [v for v in violations]})
    # every K-clause violation observed on a hand-built record is also a
    # use-time revalidation failure (K10): the label was trusted over the evidence.
    for v in out["violations"]:
        if v["clause"] in ("K1", "K2", "K6"):
            out["violations"].append({**v, "clause": "K10",
                                      "kind": "label_trusted_over_evidence"})
    return out


def audit_tree(result: dict[str, Any]) -> dict[str, Any]:
    import promotion_cases as pc

    by_case: dict[str, list[dict[str, Any]]] = {}
    for run in result["runs"]:
        by_case.setdefault(run["case"], []).append(run)
    cases: dict[str, Any] = {}
    for case in pc.CASES:
        runs = by_case.get(case["id"])
        if not runs:
            continue
        cases[case["id"]] = audit_case(case, runs)
    probes = audit_probes(result.get("unit_probes"))
    facts = dict(result.get("tree_facts") or {})
    facts["observed_episode_outcomes"] = sorted({
        (c.get("episode") or {}).get("outcome")
        for c in cases.values() for cy in c["cycles"] if cy.get("episode_outcome")})
    prov_keys: set[str] = set()
    guidance_keys: set[str] = set()
    reflection_keys: set[str] = set()
    for run in result["runs"]:
        for phase in run["phases"]:
            for cycle in (phase.get("data") or {}).get("cycles", []):
                for b in cycle.get("beliefs", []):
                    prov_keys.update((b.get("provenance") or {}).keys())
                for g in cycle.get("guidance", []):
                    guidance_keys.update(g.keys())
                if cycle.get("reflection"):
                    reflection_keys.update(cycle["reflection"].keys())
            for b in (phase.get("data") or {}).get("knowledge", {}).get("beliefs", []):
                prov_keys.update((b.get("provenance") or {}).keys())
    facts["observed_belief_provenance_keys"] = sorted(prov_keys)
    facts["observed_guidance_keys"] = sorted(guidance_keys)
    facts["observed_reflection_keys"] = sorted(reflection_keys)
    tree_violations = audit_tree_facts(facts)
    summary: dict[str, Any] = {"cases_run": len(cases), "violations_total": 0,
                               "cases_with_violations": 0, "by_clause": {}, "by_kind": {}}
    all_violations: list[dict[str, Any]] = []
    for cid, c in cases.items():
        all_violations.extend({**v, "case": cid} for v in c["violations"])
    all_violations.extend({**v, "case": "PROBES"} for v in probes["violations"])
    all_violations.extend({**v, "case": "TREE"} for v in tree_violations)
    for v in all_violations:
        summary["by_clause"][v["clause"]] = summary["by_clause"].get(v["clause"], 0) + 1
        key = f"{v['clause']}:{v['kind']}"
        summary["by_kind"][key] = summary["by_kind"].get(key, 0) + 1
    summary["violations_total"] = len(all_violations)
    summary["cases_with_violations"] = len({v["case"] for v in all_violations if v["case"] in cases})
    summary["clause_status"] = {}
    for clause in CLAUSES:
        if clause in ("K10",) or clause.startswith("T"):
            scope = "PROBES" if clause == "K10" else "TREE"
        else:
            scope = "cases"
        if scope == "cases":
            violated = sorted(cid for cid, c in cases.items()
                              if any(v["clause"] == clause for v in c["violations"]))
        elif scope == "PROBES":
            violated = sorted({v.get("probe", "?") for v in probes["violations"]
                               if v["clause"] == clause})
        else:
            violated = ["TREE"] if any(v["clause"] == clause for v in tree_violations) else []
        summary["clause_status"][clause] = violated
    return {"cases": cases, "probes": probes, "tree": tree_violations, "summary": summary,
            "clauses": CLAUSES}


def audit_tree_facts(facts: dict[str, Any]) -> list[dict[str, Any]]:
    v: list[dict[str, Any]] = []
    if not facts:
        return v
    if "observed_episode_outcomes" not in facts:
        facts = {**facts, "observed_episode_outcomes": []}
    where = {"arm": "tree", "phase": None, "task_id": None, "goal": None, "cycle_index": None}
    if not facts.get("plan_step_has_required"):
        v.append(_violation("T1", "plan_step_cannot_express_required", **where,
                            plan_step_fields=facts.get("plan_step_fields")))
    policies = set(facts.get("verify_policies_in_engine") or [])
    if "http_status_ok" not in policies:
        v.append(_violation("T3", "no_status_bound_transport_policy", **where,
                            policies=sorted(policies)))
    if not (policies & {"read_back", "independent"}):
        v.append(_violation("T5", "no_independent_effect_verification", **where,
                            policies=sorted(policies)))
    if not facts.get("action_spec_has_postcondition") and not facts.get("action_spec_has_evidence"):
        v.append(_violation("T2", "postcondition_not_declared", **where,
                            action_spec_fields=facts.get("action_spec_fields")))
    vocab = set(facts.get("step_status_values") or []) | set(facts.get("task_status_values") or [])
    outcomes = set(facts.get("observed_episode_outcomes") or [])
    nameable = bool(vocab & {"in_doubt", "unverifiable"}) or bool(outcomes & {"in_doubt", "unverifiable"})
    if not nameable:
        v.append(_violation("T4", "no_in_doubt_or_unverifiable_outcome", **where,
                            step_status_values=facts.get("step_status_values"),
                            observed_episode_outcomes=sorted(outcomes)))
    outcome_keys = {"outcome", "canonical_outcome", "evidence_outcome"}
    status_keys = {"verification_status", "evidence_status"}
    observed = {
        "belief_provenance": set(facts.get("observed_belief_provenance_keys") or []),
        "guidance": set(facts.get("observed_guidance_keys") or []),
        "reflection": set(facts.get("observed_reflection_keys") or []),
    }
    carrying = {name: bool(keys & outcome_keys and keys & status_keys)
                for name, keys in observed.items()}
    if not any(carrying.values()):
        v.append(_violation("T6", "items_do_not_carry_evidence_status", **where,
                            observed_keys={k: sorted(vv) for k, vv in observed.items()}))
    return v
