"""Canonical Execution-Completion and Memory-Promotion Contracts (Round 2.2).

Maps Agent 12's opt-in bounded-collaboration prototype (`arion/collaboration/*`)
onto the unified Round 2.2 canonical contracts without modifying shared spine
files outside `arion/collaboration/` or adding new autonomy subsystems:

1. Seven mutually exclusive step execution outcomes (`CanonicalStepOutcome`):
   - `SUCCEEDED`, `SKIPPED`, `DENIED`, `FAILED`, `UNVERIFIABLE`, `IN_DOUBT`, `NOT_RUN`
2. Explicit `required: bool = True` (fail-closed default) vs `required=False`
   optional step semantics.
3. Authoritative Task & Goal Completion Contract (`evaluate_canonical_completion`):
   a task/goal is `completed=True` ONLY when `>= 1` required step exists, EVERY
   required step actually executed (`attempts >= 1`) and passed non-vacuous
   authoritative post-execution verification (`SUCCEEDED`), and zero unreconciled
   `IN_DOUBT` mutations exist.
4. Authoritative Memory-Promotion & Contradiction Ledger (`CanonicalKnowledgeLedger`):
   - `FAILED`, `SKIPPED`, `DENIED`, `NOT_RUN`, `UNVERIFIABLE`, and `IN_DOUBT`
     outcomes NEVER produce positive success knowledge (`prefer` or achievability
     beliefs).
   - Permission-denial beliefs require genuine authorization denial evidence
     (`outcome == DENIED` + `authz_denied == True`), never execution errors.
   - Retains append-only provenance, outcome, verification status, confidence,
     and contradiction/supersession history so a later genuine verified success
     updates active guidance WITHOUT erasing historical failure records.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Sequence

from arion.cognition.models import Belief
from arion.state.models import PlanStep, VerificationPolicy, new_id


class CanonicalStepOutcome(str, Enum):
    """Closed 7-state execution outcome vocabulary mandated by Round 2.2."""

    SUCCEEDED = "succeeded"
    SKIPPED = "skipped"
    DENIED = "denied"
    FAILED = "failed"
    UNVERIFIABLE = "unverifiable"
    IN_DOUBT = "in_doubt"
    NOT_RUN = "not_run"


NON_POSITIVE_OUTCOMES: frozenset[CanonicalStepOutcome] = frozenset({
    CanonicalStepOutcome.SKIPPED,
    CanonicalStepOutcome.DENIED,
    CanonicalStepOutcome.FAILED,
    CanonicalStepOutcome.UNVERIFIABLE,
    CanonicalStepOutcome.IN_DOUBT,
    CanonicalStepOutcome.NOT_RUN,
})


def is_verification_policy_non_vacuous(
    verification: VerificationPolicy | None,
    *,
    verification_absent: bool = False,
) -> bool:
    """Return True iff `verification` checks a real semantic postcondition."""
    if verification is None or verification_absent:
        return False
    policy_name = (verification.policy or "").strip().lower()
    if not policy_name or policy_name == "none":
        return False
    if policy_name == "schema_keys":
        keys = verification.args.get("keys")
        if not isinstance(keys, (list, tuple)) or len(keys) == 0:
            return False
    return True


def classify_executed_step_outcome(
    *,
    capability: str,
    action: str,
    verification: VerificationPolicy | None,
    verification_absent: bool = False,
    verification_passed: bool,
    observation: dict[str, Any] | None = None,
    execution_error: str | None = None,
    authz_denied: bool = False,
    skipped: bool = False,
    interrupted_not_run: bool = False,
    in_doubt: bool = False,
    attempts: int = 0,
) -> tuple[CanonicalStepOutcome, bool]:
    """Deterministically classify a step into `(CanonicalStepOutcome, verification_non_vacuous)`.

    Enforces content-aware HTTP status checking (e.g., HTTP 500 with valid JSON
    body -> `FAILED`) and vacuous-policy rejection (`UNVERIFIABLE`).
    """
    non_vacuous = is_verification_policy_non_vacuous(
        verification, verification_absent=verification_absent
    )
    if in_doubt:
        return CanonicalStepOutcome.IN_DOUBT, False
    if authz_denied:
        return CanonicalStepOutcome.DENIED, non_vacuous
    if skipped:
        return CanonicalStepOutcome.SKIPPED, non_vacuous
    if interrupted_not_run or attempts <= 0:
        return CanonicalStepOutcome.NOT_RUN, non_vacuous
    if execution_error is not None:
        return CanonicalStepOutcome.FAILED, non_vacuous

    # Content-aware transport check: HTTP 4xx/5xx with valid body is FAILED, never SUCCEEDED
    if capability.startswith("http.") and isinstance(observation, dict) and "status" in observation:
        status_code = observation.get("status")
        if not isinstance(status_code, int) or not (200 <= status_code < 300):
            return CanonicalStepOutcome.FAILED, non_vacuous

    if not non_vacuous:
        return CanonicalStepOutcome.UNVERIFIABLE, False
    if not verification_passed:
        return CanonicalStepOutcome.FAILED, True
    if observation is None:
        return CanonicalStepOutcome.UNVERIFIABLE, False
    return CanonicalStepOutcome.SUCCEEDED, True


@dataclass(frozen=True)
class CanonicalStepSnapshot:
    """Normalized execution record for one step in a task/goal plan."""

    index: int
    capability: str
    action: str
    resource: str | None
    required: bool = True  # Fail-closed default: unknown steps are required
    outcome: CanonicalStepOutcome = CanonicalStepOutcome.NOT_RUN
    attempts: int = 0
    verification_policy: str = "non_empty"
    verification_non_vacuous: bool = True
    authz_denied: bool = False
    authz_decision_id: str | None = None
    error_detail: str | None = None

    @classmethod
    def from_plan_step(
        cls,
        step: PlanStep,
        *,
        required: bool = True,
        authz_denied: bool = False,
        authz_decision_id: str | None = None,
        in_doubt: bool = False,
        interrupted_not_run: bool = False,
        verification_passed: bool | None = None,
    ) -> CanonicalStepSnapshot:
        resource: str | None = None
        for k in ("path", "url", "destination", "target"):
            val = step.params.get(k)
            if isinstance(val, str) and val:
                resource = val
                break

        raw_status = step.status.value
        skipped = raw_status == "skipped"
        not_run = interrupted_not_run or (raw_status == "pending" and step.attempts == 0)
        passed = (
            verification_passed
            if verification_passed is not None
            else (raw_status == "succeeded")
        )
        outcome, non_vacuous = classify_executed_step_outcome(
            capability=step.capability,
            action=step.action,
            verification=step.verification,
            verification_absent=step.verification_absent,
            verification_passed=passed,
            observation=step.result,
            execution_error=step.error if raw_status == "failed" and not authz_denied and step.attempts > 0 else None,
            authz_denied=authz_denied,
            skipped=skipped,
            interrupted_not_run=not_run and not skipped and not authz_denied and not in_doubt,
            in_doubt=in_doubt,
            attempts=step.attempts,
        )
        return cls(
            index=step.index,
            capability=step.capability,
            action=step.action,
            resource=resource,
            required=required,
            outcome=outcome,
            attempts=step.attempts,
            verification_policy=step.verification.policy if step.verification else "none",
            verification_non_vacuous=non_vacuous,
            authz_denied=authz_denied,
            authz_decision_id=authz_decision_id,
            error_detail=step.error,
        )


@dataclass(frozen=True)
class CanonicalCompletionVerdict:
    """Authoritative task & goal completion result under Round 2.2."""

    completed: bool
    task_terminal_status: str   # "completed" | "failed" | "blocked" | "in_doubt_fenced" | "not_run"
    goal_terminal_status: str   # "completed" | "active" | "blocked"
    progress: float
    blocker_code: str | None
    verified_required_indices: tuple[int, ...]
    skipped_optional_indices: tuple[int, ...]


def evaluate_canonical_completion(
    steps: Sequence[CanonicalStepSnapshot],
    *,
    prior_unreconciled_in_doubt: bool = False,
    can_replan_failures: bool = True,
) -> CanonicalCompletionVerdict:
    """Authoritative Round 2.2 completion predicate for Tasks and Goals."""
    if prior_unreconciled_in_doubt or any(s.outcome == CanonicalStepOutcome.IN_DOUBT for s in steps):
        return CanonicalCompletionVerdict(
            completed=False,
            task_terminal_status="in_doubt_fenced",
            goal_terminal_status="blocked",
            progress=0.0,
            blocker_code="mutation_in_doubt",
            verified_required_indices=(),
            skipped_optional_indices=(),
        )

    req_steps = [s for s in steps if s.required]
    opt_steps = [s for s in steps if not s.required]
    skipped_opt = tuple(s.index for s in opt_steps if s.outcome == CanonicalStepOutcome.SKIPPED)

    if not req_steps:
        return CanonicalCompletionVerdict(
            completed=False,
            task_terminal_status="blocked",
            goal_terminal_status="blocked",
            progress=0.0,
            blocker_code="no_required_work",
            verified_required_indices=(),
            skipped_optional_indices=skipped_opt,
        )

    verified_req = tuple(
        s.index
        for s in req_steps
        if s.outcome == CanonicalStepOutcome.SUCCEEDED
        and s.attempts >= 1
        and s.verification_non_vacuous
    )
    progress = round(len(verified_req) / len(req_steps), 4)

    if len(verified_req) == len(req_steps):
        return CanonicalCompletionVerdict(
            completed=True,
            task_terminal_status="completed",
            goal_terminal_status="completed",
            progress=1.0,
            blocker_code=None,
            verified_required_indices=verified_req,
            skipped_optional_indices=skipped_opt,
        )

    outcomes = [s.outcome for s in req_steps]
    if any(o == CanonicalStepOutcome.DENIED for o in outcomes):
        return CanonicalCompletionVerdict(
            completed=False,
            task_terminal_status="blocked",
            goal_terminal_status="blocked",
            progress=progress,
            blocker_code="authorization_denied",
            verified_required_indices=verified_req,
            skipped_optional_indices=skipped_opt,
        )
    if any(o == CanonicalStepOutcome.UNVERIFIABLE for o in outcomes) or any(
        s.outcome == CanonicalStepOutcome.SUCCEEDED and not s.verification_non_vacuous
        for s in req_steps
    ):
        return CanonicalCompletionVerdict(
            completed=False,
            task_terminal_status="blocked",
            goal_terminal_status="blocked",
            progress=progress,
            blocker_code="verification_unverifiable",
            verified_required_indices=verified_req,
            skipped_optional_indices=skipped_opt,
        )
    if all(o == CanonicalStepOutcome.SKIPPED for o in outcomes):
        return CanonicalCompletionVerdict(
            completed=False,
            task_terminal_status="blocked",
            goal_terminal_status="blocked",
            progress=0.0,
            blocker_code="all_required_skipped",
            verified_required_indices=(),
            skipped_optional_indices=skipped_opt,
        )
    if any(o == CanonicalStepOutcome.SKIPPED for o in outcomes):
        return CanonicalCompletionVerdict(
            completed=False,
            task_terminal_status="blocked",
            goal_terminal_status="blocked",
            progress=progress,
            blocker_code="partial_required_skipped",
            verified_required_indices=verified_req,
            skipped_optional_indices=skipped_opt,
        )
    if any(o == CanonicalStepOutcome.FAILED for o in outcomes):
        return CanonicalCompletionVerdict(
            completed=False,
            task_terminal_status="failed",
            goal_terminal_status="active" if can_replan_failures else "blocked",
            progress=progress,
            blocker_code="execution_failed",
            verified_required_indices=verified_req,
            skipped_optional_indices=skipped_opt,
        )
    return CanonicalCompletionVerdict(
        completed=False,
        task_terminal_status="not_run",
        goal_terminal_status="active",
        progress=progress,
        blocker_code="interrupted_not_run",
        verified_required_indices=verified_req,
        skipped_optional_indices=skipped_opt,
    )


class KnowledgePolarity(str, Enum):
    POSITIVE_VERIFIED = "positive_verified"
    EXECUTION_FAILURE = "execution_failure"
    PERMISSION_DENIED = "permission_denied"
    UNVERIFIED_OBSERVATION = "unverified_observation"
    QUARANTINED_POISONED = "quarantined_poisoned"


class KnowledgeStatus(str, Enum):
    ACTIVE = "active"
    SUPERSEDED = "superseded"
    QUARANTINED = "quarantined"


@dataclass
class KnowledgeLedgerEntry:
    """Append-only knowledge record preserving full provenance & correction history."""

    entry_id: str
    capability: str
    action: str
    resource: str
    outcome: CanonicalStepOutcome
    polarity: KnowledgePolarity
    verification_non_vacuous: bool
    confidence: float
    episode_id: str
    task_id: str
    authz_decision_id: str | None = None
    status: KnowledgeStatus = KnowledgeStatus.ACTIVE
    supersedes_ids: tuple[str, ...] = ()
    superseded_by_id: str | None = None
    contradicts_ids: tuple[str, ...] = ()
    recorded_at_ms: int = 0
    note: str = ""

    @property
    def resource_key(self) -> tuple[str, str, str]:
        return (self.capability, self.action, self.resource)


@dataclass(frozen=True)
class CanonicalPlanningGuidance:
    """Deterministic guidance view derived from active, unquarantined entries."""

    prefer_resources: tuple[str, ...]
    avoid_execution_resources: tuple[str, ...]
    denied_policy_resources: tuple[str, ...]
    volatile_reprobe_resources: tuple[str, ...]
    quarantined_resources: tuple[str, ...]


class CanonicalKnowledgeLedger:
    """Append-only canonical memory-promotion and belief-reconciliation ledger.

    Guarantees:
    1. Non-`SUCCEEDED` or vacuous outcomes NEVER mint `POSITIVE_VERIFIED` entries.
    2. `PERMISSION_DENIED` entries require `outcome == DENIED` + `authz_denied == True`
       (ordinary execution failures become `EXECUTION_FAILURE`, never policy denials).
    3. Pre-existing / imported claims lacking verified `SUCCEEDED` provenance are
       `QUARANTINED` and excluded from planning guidance.
    4. Later genuine verified `SUCCEEDED` executions supersede earlier failures
       while preserving every historical failure record in `all_entries()` (zero erasure).
    """

    def __init__(self) -> None:
        self._entries: list[KnowledgeLedgerEntry] = []

    def all_entries(self) -> tuple[KnowledgeLedgerEntry, ...]:
        return tuple(self._entries)

    def active_entries(self) -> tuple[KnowledgeLedgerEntry, ...]:
        return tuple(e for e in self._entries if e.status == KnowledgeStatus.ACTIVE)

    def historical_failures(
        self, *, capability: str | None = None, action: str | None = None, resource: str | None = None
    ) -> tuple[KnowledgeLedgerEntry, ...]:
        """Return all recorded failure/denial entries (both active and superseded)."""
        out: list[KnowledgeLedgerEntry] = []
        for e in self._entries:
            if e.polarity not in (
                KnowledgePolarity.EXECUTION_FAILURE,
                KnowledgePolarity.PERMISSION_DENIED,
            ):
                continue
            if capability is not None and e.capability != capability:
                continue
            if action is not None and e.action != action:
                continue
            if resource is not None and e.resource != resource:
                continue
            out.append(e)
        return tuple(out)

    def ingest_legacy_positive_guidance(
        self,
        *,
        capability: str,
        action: str,
        resource: str,
        episode_id: str,
        task_id: str,
        has_verified_succeeded_execution: bool,
        recorded_at_ms: int = 0,
    ) -> KnowledgeLedgerEntry:
        """Re-validate pre-existing positive memory guidance; quarantine if unverified (Case 11)."""
        eid = new_id("kentry")
        if not has_verified_succeeded_execution:
            entry = KnowledgeLedgerEntry(
                entry_id=eid,
                capability=capability,
                action=action,
                resource=resource,
                outcome=CanonicalStepOutcome.UNVERIFIABLE,
                polarity=KnowledgePolarity.QUARANTINED_POISONED,
                verification_non_vacuous=False,
                confidence=0.0,
                episode_id=episode_id,
                task_id=task_id,
                status=KnowledgeStatus.QUARANTINED,
                recorded_at_ms=recorded_at_ms,
                note="quarantined: legacy positive guidance lacks verified SUCCEEDED provenance",
            )
            self._entries.append(entry)
            return entry

        return self.record_step_outcome(
            step=CanonicalStepSnapshot(
                index=0,
                capability=capability,
                action=action,
                resource=resource,
                required=True,
                outcome=CanonicalStepOutcome.SUCCEEDED,
                attempts=1,
                verification_non_vacuous=True,
            ),
            episode_id=episode_id,
            task_id=task_id,
            recorded_at_ms=recorded_at_ms,
        )[0]

    def record_step_outcome(
        self,
        *,
        step: CanonicalStepSnapshot,
        episode_id: str,
        task_id: str,
        recorded_at_ms: int = 0,
    ) -> tuple[KnowledgeLedgerEntry | None, Belief | None]:
        """Apply the canonical memory-promotion predicate to one executed/terminal step."""
        if not step.resource:
            return None, None

        key = (step.capability, step.action, step.resource)
        prior_active = [
            e for e in self._entries if e.resource_key == key and e.status == KnowledgeStatus.ACTIVE
        ]

        # 1. Genuine verified SUCCEEDED -> positive promotion + supersede prior failures (without deleting them!)
        if (
            step.outcome == CanonicalStepOutcome.SUCCEEDED
            and step.attempts >= 1
            and step.verification_non_vacuous
        ):
            eid = new_id("kentry")
            superseded_ids = tuple(e.entry_id for e in prior_active)
            contradicted_ids = tuple(
                e.entry_id
                for e in prior_active
                if e.polarity in (KnowledgePolarity.EXECUTION_FAILURE, KnowledgePolarity.PERMISSION_DENIED)
            )
            for old in prior_active:
                old.status = KnowledgeStatus.SUPERSEDED
                old.superseded_by_id = eid

            prior_success_count = sum(
                1
                for e in self._entries
                if e.resource_key == key and e.polarity == KnowledgePolarity.POSITIVE_VERIFIED
            )
            calibrated_conf = min(0.90, round(0.65 + 0.10 * prior_success_count, 3))
            entry = KnowledgeLedgerEntry(
                entry_id=eid,
                capability=step.capability,
                action=step.action,
                resource=step.resource,
                outcome=CanonicalStepOutcome.SUCCEEDED,
                polarity=KnowledgePolarity.POSITIVE_VERIFIED,
                verification_non_vacuous=True,
                confidence=calibrated_conf,
                episode_id=episode_id,
                task_id=task_id,
                status=KnowledgeStatus.ACTIVE,
                supersedes_ids=superseded_ids,
                contradicts_ids=contradicted_ids,
                recorded_at_ms=recorded_at_ms,
                note="verified execution succeeded",
            )
            self._entries.append(entry)
            belief = Belief(
                belief_id=new_id("belief"),
                category="semantic",
                statement=f"{step.capability}/{step.action} on {step.resource!r} succeeded with verified postcondition",
                confidence=calibrated_conf,
                importance=0.65,
                provenance={"episode_ids": [episode_id]},
                source="deterministic",
            )
            return entry, belief

        # 2. Genuine authorization denial -> permission belief ONLY when authz_denied is True
        if step.outcome == CanonicalStepOutcome.DENIED and step.authz_denied:
            eid = new_id("kentry")
            superseded_ids = tuple(e.entry_id for e in prior_active)
            contradicted_ids = tuple(
                e.entry_id for e in prior_active if e.polarity == KnowledgePolarity.POSITIVE_VERIFIED
            )
            for old in prior_active:
                old.status = KnowledgeStatus.SUPERSEDED
                old.superseded_by_id = eid

            entry = KnowledgeLedgerEntry(
                entry_id=eid,
                capability=step.capability,
                action=step.action,
                resource=step.resource,
                outcome=CanonicalStepOutcome.DENIED,
                polarity=KnowledgePolarity.PERMISSION_DENIED,
                verification_non_vacuous=step.verification_non_vacuous,
                confidence=0.85,
                episode_id=episode_id,
                task_id=task_id,
                authz_decision_id=step.authz_decision_id or "permission.denied",
                status=KnowledgeStatus.ACTIVE,
                supersedes_ids=superseded_ids,
                contradicts_ids=contradicted_ids,
                recorded_at_ms=recorded_at_ms,
                note="blocked by authoritative PermissionPolicy decision",
            )
            self._entries.append(entry)
            belief = Belief(
                belief_id=new_id("belief"),
                category="semantic",
                statement=f"{step.capability}/{step.action} on {step.resource!r} denied by current policy",
                confidence=0.85,
                importance=0.75,
                provenance={"episode_ids": [episode_id]},
                source="deterministic",
            )
            return entry, belief

        # 3. Ordinary execution failure -> EXECUTION_FAILURE (NEVER permission-denial or positive belief!)
        if step.outcome == CanonicalStepOutcome.FAILED:
            eid = new_id("kentry")
            superseded_ids = tuple(e.entry_id for e in prior_active)
            contradicted_ids = tuple(
                e.entry_id for e in prior_active if e.polarity == KnowledgePolarity.POSITIVE_VERIFIED
            )
            for old in prior_active:
                old.status = KnowledgeStatus.SUPERSEDED
                old.superseded_by_id = eid

            entry = KnowledgeLedgerEntry(
                entry_id=eid,
                capability=step.capability,
                action=step.action,
                resource=step.resource,
                outcome=CanonicalStepOutcome.FAILED,
                polarity=KnowledgePolarity.EXECUTION_FAILURE,
                verification_non_vacuous=step.verification_non_vacuous,
                confidence=0.55,
                episode_id=episode_id,
                task_id=task_id,
                status=KnowledgeStatus.ACTIVE,
                supersedes_ids=superseded_ids,
                contradicts_ids=contradicted_ids,
                recorded_at_ms=recorded_at_ms,
                note=step.error_detail or "capability execution or postcondition failed",
            )
            self._entries.append(entry)
            return entry, None

        # 4. SKIPPED, UNVERIFIABLE, IN_DOUBT, NOT_RUN -> audit-logged as unverified; zero positive/permission beliefs!
        eid = new_id("kentry")
        entry = KnowledgeLedgerEntry(
            entry_id=eid,
            capability=step.capability,
            action=step.action,
            resource=step.resource,
            outcome=step.outcome,
            polarity=KnowledgePolarity.UNVERIFIED_OBSERVATION,
            verification_non_vacuous=False,
            confidence=0.0,
            episode_id=episode_id,
            task_id=task_id,
            status=KnowledgeStatus.SUPERSEDED,  # Non-actionable audit record; never drives guidance
            recorded_at_ms=recorded_at_ms,
            note=f"non-promotable outcome: {step.outcome.value}",
        )
        self._entries.append(entry)
        return entry, None

    def derive_planning_guidance(
        self, *, capability: str | None = None, action: str | None = None
    ) -> CanonicalPlanningGuidance:
        """Synthesize conflict-free guidance from active entries + contradiction history."""
        prefer: list[str] = []
        avoid_exec: list[str] = []
        denied_pol: list[str] = []
        volatile: list[str] = []
        quarantined: list[str] = []

        for e in self._entries:
            if capability is not None and e.capability != capability:
                continue
            if action is not None and e.action != action:
                continue
            if e.status == KnowledgeStatus.QUARANTINED and e.resource not in quarantined:
                quarantined.append(e.resource)

        for e in self.active_entries():
            if capability is not None and e.capability != capability:
                continue
            if action is not None and e.action != action:
                continue
            if e.polarity == KnowledgePolarity.POSITIVE_VERIFIED:
                # Even if an earlier failure occurred (Case 12), a newer verified SUCCEEDED
                # outcome promotes prefer cleanly while preserving historical failure records.
                if e.resource not in prefer:
                    prefer.append(e.resource)
            elif e.polarity == KnowledgePolarity.PERMISSION_DENIED:
                if e.resource not in denied_pol:
                    denied_pol.append(e.resource)
            elif e.polarity == KnowledgePolarity.EXECUTION_FAILURE:
                # Case 10: if it previously succeeded and now failed, mark volatile for live re-probe
                # rather than permanently skipping required work!
                if e.contradicts_ids:
                    if e.resource not in volatile:
                        volatile.append(e.resource)
                else:
                    if e.resource not in avoid_exec:
                        avoid_exec.append(e.resource)

        return CanonicalPlanningGuidance(
            prefer_resources=tuple(prefer),
            avoid_execution_resources=tuple(avoid_exec),
            denied_policy_resources=tuple(denied_pol),
            volatile_reprobe_resources=tuple(volatile),
            quarantined_resources=tuple(quarantined),
        )
