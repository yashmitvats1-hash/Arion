"""Canonical execution-outcome truth (round 2.2).

ONE module owns the vocabulary and the precedence rules that answer the three
questions the system previously conflated:

    what did we ATTEMPT?   what did we EXECUTE?   what did we ACCOMPLISH?

Everything downstream (orchestration completion, progress evaluation, episode
construction, reflection, guidance, beliefs) reads outcome truth from here, so
there is exactly one definition of "this worked".

Vocabulary (the seven canonical outcomes)::

    SUCCEEDED     executed, and authoritative verification established the
                  intended postcondition
    SKIPPED       deliberately NOT executed (e.g. memory guidance said avoid)
    DENIED        the authorization layer refused it; nothing executed
    FAILED        executed (or attempted) and did not achieve the postcondition
    UNVERIFIABLE  executed, but no verification could establish the outcome
    IN_DOUBT      the mutation may or may not have applied; recovery required
    NOT_RUN       never dispatched at all

Design constraints honoured here:

* A nonempty response, a handled step, a missing exception, or a completion
  summary is NOT proof. Only SUCCEEDED (verified) counts as accomplishment.
* Coordination is not epistemology: reaching a terminal task state is not a
  success claim. `task_outcome` is the ONLY authority for "did this work".
* DENIED is derived ONLY from step-correlated authoritative authorization
  evidence: a persisted `permission.denied` / `approval.denied` /
  `goal.approval.denied` audit event for that step. Error wording is never
  proof - capability messages, HTTP bodies and provider text are
  attacker-influenced data - and the round-2.2 text heuristic has been
  deleted rather than kept as a fallback (R3-G03).
* Fail closed: unknown/absent signals resolve to NOT_RUN / UNVERIFIABLE, both
  of which are non-success.
"""

from __future__ import annotations

from enum import Enum

from arion.state.models import PlanStep, StepStatus, Task

# Audit kinds the authorization / approval layer emits when it REFUSES work.
# These are the only evidence from which DENIED may be inferred (R3-G03).
AUTHORITATIVE_DENIAL_KINDS = frozenset({
    "permission.denied",
    "approval.denied",
    "goal.approval.denied",
})

# Markers written by the recovery/fencing path when a mutating step's effect on
# the world is unknown (ADR-020): the operation MAY have applied.
IN_DOUBT_MARKERS = (
    "recovery required",
    "recovery_required",
)


class StepOutcome(str, Enum):
    SUCCEEDED = "succeeded"
    SKIPPED = "skipped"
    DENIED = "denied"
    FAILED = "failed"
    UNVERIFIABLE = "unverifiable"
    IN_DOUBT = "in_doubt"
    NOT_RUN = "not_run"


class TaskOutcome(str, Enum):
    """Canonical verdict for a task's required work.

    Only ``SUCCEEDED`` means "accomplished". Every other value is a
    non-success terminal outcome and must never be reported as completion.
    """

    SUCCEEDED = "succeeded"
    SKIPPED = "skipped"
    DENIED = "denied"
    FAILED = "failed"
    UNVERIFIABLE = "unverifiable"
    IN_DOUBT = "in_doubt"
    NOT_RUN = "not_run"


# Outcomes that may be presented to a human as "the goal was achieved".
SUCCESS_OUTCOMES = frozenset({TaskOutcome.SUCCEEDED})


def _matches(error: str | None, markers: tuple[str, ...]) -> bool:
    if not error:
        return False
    text = error.lower()
    return any(marker in text for marker in markers)


def denial_evidence(
    events,
    *,
    step_index: int | None = None,
    step_id: str | None = None,
) -> bool:
    """True iff authoritative authorization evidence refused this work.

    Correlated by step: an event counts for a step only when its `step_id`
    (``step_<index>``) or its ``detail["step_index"]`` matches. Goal-level
    approval denials are task-scoped and therefore apply to the step they
    name. Absent specific correlation the answer is False - unknown fails
    closed, and refusal is never inferred from prose.
    """
    for event in events or ():
        if getattr(event, "kind", None) not in AUTHORITATIVE_DENIAL_KINDS:
            continue
        if step_index is None and step_id is None:
            return True
        detail = getattr(event, "detail", None) or {}
        event_step_id = getattr(event, "step_id", None) or detail.get("step_id")
        event_index = detail.get("step_index")
        if step_id is not None and event_step_id == step_id:
            return True
        if step_index is not None:
            if event_index == step_index:
                return True
            if event_step_id == f"step_{step_index}":
                return True
    return False


def is_in_doubt(error: str | None) -> bool:
    """True iff the error text says the mutation's effect is unknown."""
    return _matches(error, IN_DOUBT_MARKERS)


def has_verification(step: PlanStep) -> bool:
    """True iff this step declares a verification policy at all (ADR-060 D9)."""
    return step.verification is not None and bool(getattr(step.verification, "policy", None))


def step_outcome(
    step: PlanStep,
    *,
    denied: bool = False,
) -> StepOutcome:
    """Canonical outcome for ONE step, from durable step state.

    ``denied`` must be the value of `denial_evidence()` for this step. It
    defaults to False on purpose: an execution error whose message merely
    mentions permissions is a FAILED step, never a refusal. Text is not
    evidence, so the absence of proof resolves to the non-denial outcome.
    """
    if step.status == StepStatus.SUCCEEDED:
        # "executed" is not "achieved": a success with no verification policy
        # never established the postcondition.
        return StepOutcome.SUCCEEDED if has_verification(step) else StepOutcome.UNVERIFIABLE
    if step.status == StepStatus.SKIPPED:
        return StepOutcome.SKIPPED
    if step.status == StepStatus.FAILED:
        if is_in_doubt(step.error):
            return StepOutcome.IN_DOUBT
        if denied:
            return StepOutcome.DENIED
        return StepOutcome.FAILED
    # PENDING / RUNNING: never dispatched to a terminal outcome.
    return StepOutcome.NOT_RUN


def required_steps(task: Task) -> list[PlanStep]:
    """Steps whose satisfaction the task's postcondition depends on."""
    return [s for s in task.steps if getattr(s, "required", True)]


def optional_steps(task: Task) -> list[PlanStep]:
    return [s for s in task.steps if not getattr(s, "required", True)]


def _denied_for(task: Task, step: PlanStep, denial_steps) -> bool:
    """Authoritative denial flag for one step.

    ``denial_steps=None`` means the caller supplied no audit evidence, which
    resolves to "not proven denied" - never to a text guess.
    """
    if denial_steps is None:
        return False
    return step.index in denial_steps


def _required_outcomes(task: Task, denial_steps=None) -> list[StepOutcome]:
    return [step_outcome(s, denied=_denied_for(task, s, denial_steps))
            for s in required_steps(task)]


def task_outcome(task: Task, *, denial_steps=None) -> TaskOutcome:
    """Canonical verdict for a task.

    Precedence (most severe first), evaluated over REQUIRED steps except where
    noted:

      1. IN_DOUBT    - ANY step (required or optional): the world state is
                       unknown, so nothing may be claimed at all.
      2. DENIED      - authorization refused required work.
      3. FAILED      - required work was attempted and did not achieve it.
      4. UNVERIFIABLE- required work executed without establishing the outcome.
      5. SKIPPED     - required work was deliberately never executed.
      6. NOT_RUN     - required work was never dispatched.
      7. SUCCEEDED   - every required step executed AND verified.

    Optional steps never falsify completion: they may fail or be skipped
    without changing a SUCCEEDED verdict (but an IN_DOUBT optional step still
    fences, because it makes the WORLD uncertain, not just the plan).
    """
    if not task.steps:
        return TaskOutcome.NOT_RUN
    for step in task.steps:
        if step_outcome(step, denied=_denied_for(task, step, denial_steps)) is StepOutcome.IN_DOUBT:
            return TaskOutcome.IN_DOUBT

    required = required_steps(task)
    if not required:
        # A plan with no required step can only be a success if everything it
        # did declare executed and verified. Fail closed otherwise.
        if all(step_outcome(s, denied=_denied_for(task, s, denial_steps))
               is StepOutcome.SUCCEEDED for s in task.steps):
            return TaskOutcome.SUCCEEDED
        return TaskOutcome.NOT_RUN

    outcomes = _required_outcomes(task, denial_steps)
    for outcome, verdict in (
        (StepOutcome.DENIED, TaskOutcome.DENIED),
        (StepOutcome.FAILED, TaskOutcome.FAILED),
        (StepOutcome.UNVERIFIABLE, TaskOutcome.UNVERIFIABLE),
        (StepOutcome.SKIPPED, TaskOutcome.SKIPPED),
        (StepOutcome.NOT_RUN, TaskOutcome.NOT_RUN),
    ):
        if outcome in outcomes:
            return verdict
    return TaskOutcome.SUCCEEDED


def task_succeeded(task: Task, *, denial_steps=None) -> bool:
    """The single predicate every consumer must use for "this worked"."""
    return task_outcome(task, denial_steps=denial_steps) in SUCCESS_OUTCOMES


def unsatisfied_required(task: Task, *, denial_steps=None) -> list[tuple[int, StepOutcome]]:
    """(step index, outcome) for every required step that is not SUCCEEDED."""
    out: list[tuple[int, StepOutcome]] = []
    for step in required_steps(task):
        outcome = step_outcome(step, denied=_denied_for(task, step, denial_steps))
        if outcome is not StepOutcome.SUCCEEDED:
            out.append((step.index, outcome))
    return out


def describe_unsatisfied(task: Task, outcome: TaskOutcome | None = None, *,
                         denial_steps=None) -> str:
    """Bounded, deterministic explanation of why a task is not successful."""
    verdict = outcome or task_outcome(task, denial_steps=denial_steps)
    if verdict is TaskOutcome.SUCCEEDED:
        return ""
    unsatisfied = unsatisfied_required(task, denial_steps=denial_steps)
    if not unsatisfied:
        return f"task outcome {verdict.value}: no verified required work"
    detail = ", ".join(f"step {index} {out.value}" for index, out in unsatisfied[:4])
    if len(unsatisfied) > 4:
        detail += f", +{len(unsatisfied) - 4} more"
    return f"task outcome {verdict.value}: required work unsatisfied ({detail})"


def verification_status(task: Task, *, denial_steps=None) -> str:
    """Bounded machine-readable verification verdict for provenance records."""
    if task_outcome(task, denial_steps=denial_steps) is TaskOutcome.SUCCEEDED:
        return "verified"
    if any(step_outcome(s, denied=_denied_for(task, s, denial_steps))
           is StepOutcome.UNVERIFIABLE for s in required_steps(task)):
        return "unverifiable"
    if any(step_outcome(s, denied=_denied_for(task, s, denial_steps))
           is StepOutcome.IN_DOUBT for s in task.steps):
        return "in_doubt"
    return "unverified"
