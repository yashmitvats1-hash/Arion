"""Guarded repair execution (ADR-TBD (Agent 8) D6).

The executor is the only component that may change production state on behalf
of the maintenance subsystem, and every attempt passes the SAME ordered
guards.  A guard that denies never "retries with fewer checks": it records the
refusal and stops.

Guard order (first denial wins):

1. **Journal integrity** - the repair row must be PROPOSED, its recorded tier
   and parameter fingerprint must match the catalog, and its incident must
   exist.
2. **Catalog / self-reference** - a FORBIDDEN playbook is refused by name; a
   self-referential signature (``maintenance.*``) is never repaired.
3. **Policy** - ``MaintenancePolicy.enabled`` must be true, and an AUTO or
   POLICY playbook must be listed in the matching allowlist.  HUMAN tier is
   never answered by policy: it requires a live APPROVED authorization bound to
   this repair AND this parameter fingerprint.
4. **Single flight** - no other repair may be APPLYING.
5. **Breakers + cooldown** - one attempt per scope is claimed; an OPEN breaker
   inside its cooldown, or a HALF_OPEN breaker with an attempt already in
   flight, denies.
6. **Budgets** - per-incident, per-signature, per-playbook and global windowed
   budgets are charged together or not at all.  A consumed unit is never
   refunded: a failed attempt costs exactly as much as a successful one.
7. **Dry run** - a read-only projection must show something to change.
8. **Rehearsal** - when the playbook is rehearsable, the real apply + verify
   must succeed on a disposable copy of the database first.

Only then does the executor commit ``AUTHORIZED -> APPLYING`` (durable intent),
apply, and verify with a fresh read.  A failed verification runs the rollback
path for the playbook's reversibility class.

The journal is not authority: a row in ``maintenance_repairs`` never grants
permission.  Every decision above is re-derived from the live policy, the live
catalog and durable loop-containment state on each attempt.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from arion.maintenance.detectors import SELF_REFERENCE_SIGNATURES
from arion.maintenance.models import (
    AuthorizationStatus,
    BreakerState,
    Incident,
    IncidentStatus,
    MaintenanceAuthorization,
    MaintenanceError,
    MaintenanceStateError,
    RepairPlan,
    RepairRecord,
    RepairState,
    RepairTier,
    Reversibility,
    bound_text,
    digest,
)
from arion.maintenance.playbooks import (
    Playbook,
    RepairContext,
    VerificationResult,
    catalog_tiers,
    get_playbook,
)
from arion.maintenance.policy import MaintenancePolicy
from arion.maintenance.rehearsal import RehearsalHarness, rehearsal_required
from arion.observability.events import AuditEvent, EventLogger
from arion.state.models import utcnow

GLOBAL_BREAKER_SCOPE = "maintenance:global"
GLOBAL_BUDGET_SCOPE = "window:global"

#: One automatic attempt per incident per budget window.  Hard-coded: it is
#: the innermost loop guard and is not operator-tunable.
INCIDENT_ATTEMPTS_PER_WINDOW = 1


def signature_breaker_scope(signature: str) -> str:
    return f"signature:{signature}"


def playbook_breaker_scope(playbook_id: str) -> str:
    return f"playbook:{playbook_id}"


def signature_budget_scope(signature: str) -> str:
    return f"window:signature:{signature}"


def playbook_budget_scope(playbook_id: str) -> str:
    return f"window:playbook:{playbook_id}"


def incident_budget_scope(incident_key: str) -> str:
    return f"window:incident:{incident_key}"


def _iso(value: str) -> datetime:
    dt = datetime.fromisoformat(value)
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


@dataclass
class RepairEnvironment:
    """How the executor reaches live state and a rehearsal copy.

    The executor never constructs a storage or engine itself: the composition
    root supplies these callables, which keeps the executor free of wiring and
    lets a test bind it to a temporary database.
    """

    context_factory: Callable[[Playbook, dict[str, Any], str], RepairContext]
    store_factory: Callable[[str], Any] | None = None
    engine_factory: Callable[[Any], Any] | None = None


@dataclass(frozen=True)
class ExecutionOutcome:
    """The bounded result of one pass through the guards."""

    repair_id: str
    incident_id: str
    playbook_id: str
    tier: RepairTier
    state: RepairState
    applied: bool = False
    verified: bool = False
    reason: str = ""
    awaiting_authorization: bool = False
    authorization_id: str | None = None
    dry_run: dict[str, Any] = field(default_factory=dict)
    rehearsal: dict[str, Any] = field(default_factory=dict)
    warnings: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "repair_id": self.repair_id,
            "incident_id": self.incident_id,
            "playbook_id": self.playbook_id,
            "tier": self.tier.value,
            "state": self.state.value,
            "applied": self.applied,
            "verified": self.verified,
            "reason": bound_text(self.reason, 300),
            "awaiting_authorization": self.awaiting_authorization,
            "authorization_id": self.authorization_id,
            "dry_run": dict(self.dry_run),
            "rehearsal": dict(self.rehearsal),
            "warnings": list(self.warnings),
        }


class RepairExecutor:
    """Runs one proposed repair through every guard, then applies it."""

    def __init__(
        self,
        *,
        store: Any,
        policy: MaintenancePolicy,
        environment: RepairEnvironment,
        events: EventLogger | None = None,
        harness: RehearsalHarness | None = None,
        clock: Callable[[], str] = utcnow,
    ) -> None:
        # Fail closed at construction when the policy names a playbook that is
        # unknown, forbidden or human-tier.
        policy.validate_against(catalog_tiers())
        self._store = store
        self._policy = policy
        self._env = environment
        self._events = events
        self._harness = harness or RehearsalHarness()
        self._now = clock
        self._warnings: list[str] = []

    # ------------------------------------------------------------------ #
    # events
    # ------------------------------------------------------------------ #

    def _emit(self, kind: str, *, success: bool = True, **detail: Any) -> None:
        if self._events is None:
            return
        try:
            self._events.emit(AuditEvent(
                kind=kind,
                success=success,
                actor="maintenance",
                detail={k: v for k, v in detail.items() if v is not None},
            ))
        except Exception as exc:
            # The durable maintenance journal is the authoritative record of a
            # repair; an event-sink failure is surfaced, never silently
            # ignored, and never changes the repair outcome.
            self._warnings.append(
                f"event {kind} could not be emitted: {type(exc).__name__}")

    # ------------------------------------------------------------------ #
    # proposal
    # ------------------------------------------------------------------ #

    def propose(self, incident: Incident, plan: RepairPlan, *,
                now: str | None = None) -> RepairRecord:
        """Journal one repair proposal.  Proposing is not authorizing."""
        now = now or self._now()
        playbook = get_playbook(plan.playbook_id)
        if playbook.tier is RepairTier.FORBIDDEN:
            raise MaintenanceError(
                f"{playbook.playbook_id} is FORBIDDEN: {playbook.guidance}")
        if playbook.tier is not plan.tier:
            raise MaintenanceError(
                f"plan tier {plan.tier.value} does not match catalog tier "
                f"{playbook.tier.value} for {playbook.playbook_id}")
        if incident.signature in SELF_REFERENCE_SIGNATURES:
            raise MaintenanceError(
                f"{incident.signature} is self-referential and may never be repaired")
        record = self._store.create_repair(
            incident_id=incident.incident_id,
            playbook_id=plan.playbook_id,
            tier=playbook.tier,
            params=dict(plan.params),
            params_fingerprint=plan.fingerprint,
            now=now,
            hypothesis_id=plan.hypothesis_id,
        )
        self._store.attach_repair(incident.incident_id, record.repair_id, now=now)
        self._emit(
            "maintenance.repair.proposed",
            repair_id=record.repair_id, incident_id=incident.incident_id,
            playbook_id=plan.playbook_id, tier=playbook.tier.value,
            signature=incident.signature,
            params_fingerprint=plan.fingerprint,
        )
        return record

    # ------------------------------------------------------------------ #
    # human authorization
    # ------------------------------------------------------------------ #

    def request_authorization(self, repair_id: str, *, requested_by: str = "maintenance",
                              now: str | None = None) -> MaintenanceAuthorization:
        now = now or self._now()
        repair = self._require_repair(repair_id)
        expires_at = (
            _iso(now) + timedelta(seconds=self._policy.human_authorization_ttl_seconds)
        ).isoformat()
        authorization = self._store.request_authorization(
            repair_id=repair.repair_id,
            playbook_id=repair.playbook_id,
            params_fingerprint=repair.params_fingerprint,
            requested_by=bound_text(requested_by, 120),
            expires_at=expires_at,
            now=now,
        )
        self._emit(
            "maintenance.authorization.requested",
            authorization_id=authorization.authorization_id,
            repair_id=repair.repair_id, playbook_id=repair.playbook_id,
            expires_at=expires_at,
        )
        return authorization

    def decide_authorization(self, authorization_id: str, *, approve: bool,
                             actor: str, now: str | None = None) -> MaintenanceAuthorization:
        """Record one human decision.  Single-winner; an expired request is refused."""
        now = now or self._now()
        status = AuthorizationStatus.APPROVED if approve else AuthorizationStatus.DENIED
        authorization = self._store.decide_authorization(
            authorization_id, status, actor=actor, now=now)
        kind = {
            AuthorizationStatus.APPROVED: "maintenance.authorization.approved",
            AuthorizationStatus.DENIED: "maintenance.authorization.denied",
            AuthorizationStatus.EXPIRED: "maintenance.authorization.expired",
        }[authorization.status]
        self._emit(
            kind, success=authorization.status is AuthorizationStatus.APPROVED,
            authorization_id=authorization.authorization_id,
            repair_id=authorization.repair_id,
            playbook_id=authorization.playbook_id, actor=actor,
        )
        return authorization

    # ------------------------------------------------------------------ #
    # execution
    # ------------------------------------------------------------------ #

    def execute(self, repair_id: str, *, now: str | None = None) -> ExecutionOutcome:
        now = now or self._now()
        self._warnings = []
        repair = self._require_repair(repair_id)
        playbook = get_playbook(repair.playbook_id)

        def refuse(reason: str, *, terminal: bool = True,
                   state: RepairState | None = None,
                   dry_run: dict[str, Any] | None = None,
                   rehearsal: dict[str, Any] | None = None) -> ExecutionOutcome:
            if terminal and repair.state is RepairState.PROPOSED:
                if dry_run is not None or rehearsal is not None:
                    # Keep the projection that justified the refusal.
                    self._store.annotate_repair(
                        repair.repair_id, now=now, dry_run=dry_run or {},
                        rehearsal=rehearsal or {})
                record = self._store.transition_repair(
                    repair.repair_id, RepairState.REFUSED, now=now,
                    expected_state=RepairState.PROPOSED, error=bound_text(reason, 300))
                self._emit("maintenance.repair.refused", success=False,
                           repair_id=record.repair_id,
                           incident_id=record.incident_id,
                           playbook_id=record.playbook_id, reason=reason)
                return self._outcome(record, reason=reason)
            return self._outcome(repair, reason=reason, state=state)

        # -- guard 1: journal integrity --------------------------------- #
        if repair.state is not RepairState.PROPOSED:
            return refuse(f"repair is {repair.state.value}; only a PROPOSED repair "
                          "may be executed", terminal=False)
        expected = digest({"playbook_id": repair.playbook_id, "params": repair.params})
        if expected != repair.params_fingerprint:
            return refuse("parameter fingerprint does not match the journaled params")
        if playbook.tier is not repair.tier:
            return refuse(f"journal tier {repair.tier.value} does not match catalog "
                          f"tier {playbook.tier.value}")
        incident = self._store.get_incident(repair.incident_id)
        if incident is None:
            return refuse("the repair's incident no longer exists")
        if incident.status is not IncidentStatus.OPEN:
            return refuse(f"incident is {incident.status.value}; only an OPEN incident "
                          "may be repaired")

        # -- guard 2: catalog and self-reference ------------------------ #
        if playbook.tier is RepairTier.FORBIDDEN:
            return refuse(f"{playbook.playbook_id} is FORBIDDEN: {playbook.guidance}")
        if incident.signature in SELF_REFERENCE_SIGNATURES:
            return refuse(f"{incident.signature} is self-referential: the maintenance "
                          "subsystem may never repair its own diagnostics")

        # -- guard 3: policy -------------------------------------------- #
        if not self._policy.enabled:
            return refuse("maintenance policy is disabled; no repair may be applied")
        automatic = playbook.tier in (RepairTier.AUTO, RepairTier.POLICY)
        authorization: MaintenanceAuthorization | None = None
        if automatic:
            decision = self._policy.decide(playbook.playbook_id, playbook.tier)
            if not decision.allowed:
                return refuse(f"policy: {decision.reason}")
        else:
            authorization = self._store.approved_authorization_for(
                repair.repair_id, repair.params_fingerprint, now=now)
            if authorization is None and any(
                    a.status is AuthorizationStatus.DENIED
                    for a in self._store.list_authorizations(repair_id=repair.repair_id)):
                # A denial is a human decision, not a timeout: never re-ask.
                return refuse("a human denied this repair; it is not re-requested")

        # -- guard 4: single flight ------------------------------------- #
        applying = [r for r in self._store.inflight_repairs()
                    if r.state is RepairState.APPLYING]
        if applying:
            return refuse(f"another repair ({applying[0].repair_id}) is in flight",
                          terminal=False)

        # -- guard 5: breakers ------------------------------------------ #
        breaker_scopes = (
            signature_breaker_scope(incident.signature),
            playbook_breaker_scope(playbook.playbook_id),
            GLOBAL_BREAKER_SCOPE,
        ) if automatic else ()
        claimed: list[str] = []
        if automatic:
            for scope in breaker_scopes:
                granted, reason = self._store.breaker_claim(scope, now=now)
                if not granted:
                    self._release_claims(claimed, now=now)
                    return refuse(f"breaker {scope}: {reason}", terminal=False)
                claimed.append(scope)
                if "half-open" in reason:
                    self._emit("maintenance.breaker.half_open", scope=scope)

        # -- guard 6: budgets ------------------------------------------- #
        if automatic:
            granted, reason = self._store.consume_budgets(
                (
                    (incident_budget_scope(incident.incident_key),
                     INCIDENT_ATTEMPTS_PER_WINDOW),
                    (signature_budget_scope(incident.signature),
                     self._policy.max_attempts_per_signature),
                    (playbook_budget_scope(playbook.playbook_id),
                     self._policy.limit_for(playbook.playbook_id)),
                    (GLOBAL_BUDGET_SCOPE, self._policy.max_repairs_per_window),
                ),
                window_seconds=self._policy.window_seconds, now=now,
            )
            if not granted:
                self._release_claims(claimed, now=now)
                self._emit("maintenance.budget.denied", success=False,
                           repair_id=repair.repair_id, reason=reason)
                return refuse(f"budget: {reason}", terminal=False)

        # -- guard 7: dry run ------------------------------------------- #
        try:
            ctx = self._env.context_factory(playbook, dict(repair.params), now)
        except Exception as exc:
            return self._refuse_after_claims(
                refuse, claimed, now,
                f"repair context could not be built: {type(exc).__name__}: "
                f"{bound_text(exc, 200)}")
        if authorization is not None:
            ctx.authorized_by = authorization.decided_by
        dry_run_payload: dict[str, Any] = {}
        if playbook.dry_run is None:
            return self._refuse_after_claims(
                refuse, claimed, now,
                f"{playbook.playbook_id} has no dry run; it cannot be projected")
        try:
            projection = playbook.dry_run(ctx)
        except Exception as exc:
            self._record_outcomes(breaker_scopes, success=False, now=now,
                                  reason=f"dry run raised {type(exc).__name__}")
            return self._refuse_after_claims(
                refuse, claimed, now,
                f"dry run raised {type(exc).__name__}: {bound_text(exc, 200)}")
        dry_run_payload = projection.to_dict()
        if not projection.would_change:
            self._release_claims(claimed, now=now)
            return refuse(f"dry run found nothing to change: {projection.reason}",
                          dry_run=dry_run_payload)

        # -- human tier: an operator must see the projection first ------- #
        if not automatic and authorization is None:
            pending = self._store.pending_authorization_for(repair.repair_id)
            if pending is None:
                pending = self.request_authorization(
                    repair.repair_id, now=now)
            record = self._store.annotate_repair(
                repair.repair_id, now=now, dry_run=dry_run_payload)
            return self._outcome(
                record, reason="awaiting a human authorization decision",
                awaiting_authorization=True,
                authorization_id=pending.authorization_id,
                dry_run=dry_run_payload)

        # -- guard 8: rehearsal ----------------------------------------- #
        rehearsal_payload: dict[str, Any] = {}
        if rehearsal_required(playbook, self._policy):
            result = self._harness.rehearse(
                playbook, ctx,
                store_factory=self._env.store_factory,
                engine_factory=self._env.engine_factory,
            )
            rehearsal_payload = result.to_dict()
            if result.performed and not result.passed:
                self._record_outcomes(breaker_scopes, success=False, now=now,
                                      reason=f"rehearsal failed: {result.reason}")
                self._release_claims(claimed, now=now)
                return refuse(f"rehearsal failed: {result.reason}",
                              dry_run=dry_run_payload, rehearsal=rehearsal_payload)
            self._emit("maintenance.rehearsal.completed",
                       success=result.passed, repair_id=repair.repair_id,
                       performed=result.performed, reason=result.reason)

        # -- durable intent --------------------------------------------- #
        try:
            record = self._store.transition_repair(
                repair.repair_id, RepairState.ISOLATED, now=now,
                expected_state=RepairState.PROPOSED,
                dry_run=dry_run_payload, rehearsal=rehearsal_payload,
                pre_state={"dry_run": dry_run_payload})
            record = self._store.transition_repair(
                repair.repair_id, RepairState.AUTHORIZED, now=now,
                expected_state=RepairState.ISOLATED,
                authorization_id=(authorization.authorization_id
                                  if authorization else None),
                authorized_by=(authorization.decided_by if authorization
                               else "policy:maintenance"))
        except MaintenanceStateError as exc:
            self._release_claims(claimed, now=now)
            current = self._require_repair(repair.repair_id)
            return self._outcome(current, reason=f"lost the authorization race: {exc}")
        self._emit("maintenance.repair.authorized", repair_id=record.repair_id,
                   incident_id=record.incident_id, playbook_id=record.playbook_id,
                   tier=record.tier.value,
                   authorization_id=record.authorization_id)

        return self._apply_and_verify(record, playbook, ctx, breaker_scopes, now)

    # ------------------------------------------------------------------ #
    # apply / verify / rollback
    # ------------------------------------------------------------------ #

    def _apply_and_verify(self, record: RepairRecord, playbook: Playbook,
                          ctx: RepairContext, breaker_scopes: tuple[str, ...],
                          now: str) -> ExecutionOutcome:
        try:
            record = self._store.transition_repair(
                record.repair_id, RepairState.APPLYING, now=now,
                expected_state=RepairState.AUTHORIZED)
        except MaintenanceStateError as exc:
            self._release_claims(list(breaker_scopes), now=now)
            current = self._require_repair(record.repair_id)
            return self._outcome(current, reason=f"lost the apply race: {exc}")
        self._emit("maintenance.repair.applying", repair_id=record.repair_id,
                   incident_id=record.incident_id, playbook_id=record.playbook_id)

        try:
            applied = playbook.invoke_apply(ctx)
        except Exception as exc:
            record = self._store.transition_repair(
                record.repair_id, RepairState.FAILED, now=now,
                expected_state=RepairState.APPLYING,
                error=bound_text(f"apply raised {type(exc).__name__}: {exc}", 300))
            self._emit("maintenance.repair.failed", success=False,
                       repair_id=record.repair_id, playbook_id=record.playbook_id,
                       reason=record.error)
            return self._after_failure(record, playbook, ctx, breaker_scopes, now)

        undo = {
            "strategy": playbook.reversibility.value,
            "compensatable": playbook.compensate is not None,
            **{k: v for k, v in applied.undo.items()},
        }
        record = self._store.transition_repair(
            record.repair_id, RepairState.APPLIED, now=now,
            expected_state=RepairState.APPLYING,
            post_state={"applied": applied.to_dict()}, undo=undo)
        self._emit("maintenance.repair.applied", repair_id=record.repair_id,
                   playbook_id=record.playbook_id,
                   changed=len(applied.changed))

        try:
            verification: VerificationResult = playbook.verify(ctx)
        except Exception as exc:
            verification = VerificationResult(
                False, f"verification raised {type(exc).__name__}: {bound_text(exc, 200)}")
        post_state = {"applied": applied.to_dict(), "verified": verification.to_dict()}
        if verification.verified:
            record = self._store.transition_repair(
                record.repair_id, RepairState.VERIFIED, now=now,
                expected_state=RepairState.APPLIED, post_state=post_state)
            self._record_outcomes(breaker_scopes, success=True, now=now,
                                  reason="verified")
            self._emit("maintenance.repair.verified", repair_id=record.repair_id,
                       playbook_id=record.playbook_id, reason=verification.reason)
            return self._outcome(record, reason=verification.reason, applied=True,
                                 verified=True)
        record = self._store.transition_repair(
            record.repair_id, RepairState.FAILED, now=now,
            expected_state=RepairState.APPLIED, post_state=post_state,
            error=bound_text(f"verification failed: {verification.reason}", 300))
        self._emit("maintenance.repair.failed", success=False,
                   repair_id=record.repair_id, playbook_id=record.playbook_id,
                   reason=record.error)
        return self._after_failure(record, playbook, ctx, breaker_scopes, now)

    def _after_failure(self, record: RepairRecord, playbook: Playbook,
                       ctx: RepairContext, breaker_scopes: tuple[str, ...],
                       now: str) -> ExecutionOutcome:
        """Roll back what can be rolled back, then record the failed attempt."""
        self._record_outcomes(breaker_scopes, success=False, now=now,
                              reason=record.error or "repair failed")
        record = self._rollback(record, playbook, ctx, now)
        return self._outcome(record, reason=record.error or "repair failed")

    def _rollback(self, record: RepairRecord, playbook: Playbook, ctx: RepairContext,
                  now: str, *, error: str | None = None) -> RepairRecord:
        """Undo what can be undone, from FAILED, APPLIED or VERIFIED.

        Every branch is a legal transition from the record's CURRENT state, so
        the rollback is conditional on the durable state and cannot race a
        concurrent transition.
        """
        reversibility = playbook.reversibility
        source = record.state
        note: dict[str, Any] = {} if error is None else {"error": error}
        if reversibility is Reversibility.SELF_REVERTING:
            return self._store.transition_repair(
                record.repair_id, RepairState.ROLLED_BACK, now=now,
                expected_state=source, **note,
                undo={"strategy": "self_reverting", "compensated": False,
                      "reason": "the change is atomic; nothing partial to undo"})
        if reversibility is Reversibility.COMPENSATABLE and playbook.compensate is not None:
            try:
                compensation = playbook.compensate(ctx)
            except Exception as exc:
                return self._store.transition_repair(
                    record.repair_id, RepairState.ESCALATED, now=now,
                    expected_state=source, **note,
                    undo={"strategy": "compensation", "compensated": False,
                          "error": bound_text(f"{type(exc).__name__}: {exc}", 200)})
            if compensation.compensated:
                rolled = self._store.transition_repair(
                    record.repair_id, RepairState.ROLLED_BACK, now=now,
                    expected_state=source, **note,
                    undo={"strategy": "compensation", "compensated": True,
                          "detail": compensation.to_dict()})
                self._emit("maintenance.repair.rolled_back",
                           repair_id=rolled.repair_id, playbook_id=playbook.playbook_id,
                           reason=compensation.reason)
                return rolled
            return self._store.transition_repair(
                record.repair_id, RepairState.ESCALATED, now=now,
                expected_state=source, **note,
                undo={"strategy": "compensation", "compensated": False,
                      "detail": compensation.to_dict()})
        # IRREVERSIBLE / IRREVERSIBLE_FAIL_CLOSED: there is no inverse, and
        # inventing one (re-granting a dead lease, resurrecting a stale
        # approval) would move the system toward the unsafe direction.
        return self._store.transition_repair(
            record.repair_id, RepairState.ESCALATED, now=now,
            expected_state=source, **note,
            undo={"strategy": "none", "compensated": False,
                  "reason": f"{reversibility.value}: no inverse exists; a human must "
                            "reconcile the residual state"})

    def rollback(self, repair_id: str, *, actor: str, reason: str = "",
                 now: str | None = None) -> ExecutionOutcome:
        """Operator-initiated rollback of an applied/verified/failed repair."""
        now = now or self._now()
        self._warnings = []
        if not isinstance(actor, str) or not actor.strip():
            raise MaintenanceError("rollback requires a non-empty actor")
        record = self._require_repair(repair_id)
        playbook = get_playbook(record.playbook_id)
        if record.state not in (RepairState.VERIFIED, RepairState.APPLIED,
                                RepairState.FAILED):
            raise MaintenanceStateError(
                f"repair {repair_id} is {record.state.value}; only an APPLIED, "
                "VERIFIED or FAILED repair can be rolled back")
        if playbook.compensate is None:
            raise MaintenanceError(
                f"{playbook.playbook_id} is {playbook.reversibility.value}: it has no "
                "compensation, so it cannot be rolled back")
        ctx = self._env.context_factory(playbook, dict(record.params), now)
        ctx.authorized_by = actor
        record = self._rollback(
            record, playbook, ctx, now,
            error=bound_text(f"operator rollback requested by {actor}: {reason}", 300))
        self._emit("maintenance.repair.rolled_back", repair_id=record.repair_id,
                   playbook_id=playbook.playbook_id, actor=actor, reason=reason)
        return self._outcome(record, reason=f"rolled back by {actor}")

    # ------------------------------------------------------------------ #
    # crash consistency
    # ------------------------------------------------------------------ #

    def reconcile(self, *, now: str | None = None) -> list[ExecutionOutcome]:
        """Resolve repairs whose outcome is unknown (process died mid-attempt).

        APPLYING means the apply may or may not have committed, so the honest
        outcome is ESCALATED with the uncertainty recorded - never a guess.
        APPLIED is re-verified from durable state.
        """
        now = now or self._now()
        self._warnings = []
        outcomes: list[ExecutionOutcome] = []
        for pre_state in (RepairState.ISOLATED, RepairState.AUTHORIZED):
            for record in self._store.list_repairs(state=pre_state):
                playbook = get_playbook(record.playbook_id)
                automatic = playbook.tier in (RepairTier.AUTO, RepairTier.POLICY)
                scopes = self._scopes_for(record, playbook) if automatic else ()
                if scopes:
                    self._release_claims(list(scopes), now=now)
                record = self._store.transition_repair(
                    record.repair_id, RepairState.ESCALATED, now=now,
                    expected_state=pre_state,
                    error=bound_text(
                        f"the process stopped while the repair was {pre_state.value} "
                        "before apply began; no change was applied", 300),
                    undo={"strategy": "none", "compensated": False,
                          "reason": "interrupted before apply"})
                self._emit("maintenance.repair.escalated", success=False,
                           repair_id=record.repair_id,
                           playbook_id=record.playbook_id, reason=record.error)
                outcomes.append(self._outcome(record, reason=record.error))
        for record in self._store.inflight_repairs():
            playbook = get_playbook(record.playbook_id)
            automatic = playbook.tier in (RepairTier.AUTO, RepairTier.POLICY)
            scopes = self._scopes_for(record, playbook) if automatic else ()
            if record.state is RepairState.APPLYING:
                record = self._store.transition_repair(
                    record.repair_id, RepairState.ESCALATED, now=now,
                    expected_state=RepairState.APPLYING,
                    error=bound_text(
                        "the process stopped while the repair was APPLYING; the "
                        "outcome is unknown and a human must reconcile it", 300),
                    undo={"strategy": "none", "compensated": False,
                          "reason": "unknown outcome"})
                self._record_outcomes(scopes, success=False, now=now,
                                      reason="unknown outcome after interruption")
                self._emit("maintenance.repair.escalated", success=False,
                           repair_id=record.repair_id,
                           playbook_id=record.playbook_id, reason=record.error)
                outcomes.append(self._outcome(record, reason=record.error))
                continue
            ctx = self._env.context_factory(playbook, dict(record.params), now)
            try:
                verification = playbook.verify(ctx)
            except Exception as exc:
                verification = VerificationResult(
                    False, f"verification raised {type(exc).__name__}: "
                           f"{bound_text(exc, 200)}")
            if verification.verified:
                record = self._store.transition_repair(
                    record.repair_id, RepairState.VERIFIED, now=now,
                    expected_state=RepairState.APPLIED,
                    post_state={"verified": verification.to_dict(),
                                "reconciled": True})
                self._record_outcomes(scopes, success=True, now=now, reason="verified")
                self._emit("maintenance.repair.verified", repair_id=record.repair_id,
                           playbook_id=record.playbook_id, reconciled=True)
                outcomes.append(self._outcome(record, reason=verification.reason,
                                              applied=True, verified=True))
                continue
            record = self._store.transition_repair(
                record.repair_id, RepairState.FAILED, now=now,
                expected_state=RepairState.APPLIED,
                post_state={"verified": verification.to_dict(), "reconciled": True},
                error=bound_text(f"verification failed: {verification.reason}", 300))
            self._record_outcomes(scopes, success=False, now=now, reason=record.error)
            record = self._rollback(record, playbook, ctx, now)
            outcomes.append(self._outcome(record, reason=record.error))
        return outcomes

    # ------------------------------------------------------------------ #
    # operator surfaces
    # ------------------------------------------------------------------ #

    def reset_breaker(self, scope: str, *, actor: str, now: str | None = None) -> None:
        """Human reset of one breaker.  Never automatic."""
        now = now or self._now()
        if not isinstance(actor, str) or not actor.strip():
            raise MaintenanceError("a breaker reset requires a non-empty actor")
        self._store.reset_breaker(scope, now=now)
        self._emit("maintenance.breaker.reset", scope=scope, actor=actor)

    # ------------------------------------------------------------------ #
    # helpers
    # ------------------------------------------------------------------ #

    def _require_repair(self, repair_id: str) -> RepairRecord:
        record = self._store.get_repair(repair_id)
        if record is None:
            raise MaintenanceStateError(f"unknown repair id: {repair_id}")
        return record

    def _scopes_for(self, record: RepairRecord, playbook: Playbook) -> tuple[str, ...]:
        incident = self._store.get_incident(record.incident_id)
        signature = incident.signature if incident else "unknown"
        return (signature_breaker_scope(signature),
                playbook_breaker_scope(playbook.playbook_id),
                GLOBAL_BREAKER_SCOPE)

    def _release_claims(self, scopes: list[str], *, now: str) -> None:
        for scope in scopes:
            self._store.release_breaker_claim(scope, now=now)

    def _refuse_after_claims(self, refuse: Callable[..., ExecutionOutcome],
                             claimed: list[str], now: str, reason: str,
                             **payload: Any) -> ExecutionOutcome:
        self._release_claims(claimed, now=now)
        return refuse(reason, **payload)

    def _record_outcomes(self, scopes: tuple[str, ...], *, success: bool, now: str,
                         reason: str) -> None:
        for scope in scopes:
            before = self._store.breaker(scope)
            previous = before["state"] if before else BreakerState.CLOSED.value
            state = self._store.record_breaker_outcome(
                scope, success=success, now=now,
                failure_threshold=self._policy.breaker_failure_threshold,
                cooldown_seconds=self._policy.cooldown_seconds,
                reset_seconds=self._policy.breaker_reset_seconds,
                reason=bound_text(reason, 200),
            )
            if state != previous:
                kind = {
                    BreakerState.OPEN.value: "maintenance.breaker.opened",
                    BreakerState.HALF_OPEN.value: "maintenance.breaker.half_open",
                    BreakerState.CLOSED.value: "maintenance.breaker.closed",
                }[state]
                self._emit(kind, success=state == BreakerState.CLOSED.value,
                           scope=scope, reason=reason)

    def _outcome(self, record: RepairRecord, *, reason: str,
                 state: RepairState | None = None, applied: bool = False,
                 verified: bool = False, awaiting_authorization: bool = False,
                 authorization_id: str | None = None,
                 dry_run: dict[str, Any] | None = None,
                 rehearsal: dict[str, Any] | None = None) -> ExecutionOutcome:
        return ExecutionOutcome(
            repair_id=record.repair_id,
            incident_id=record.incident_id,
            playbook_id=record.playbook_id,
            tier=record.tier,
            state=state or record.state,
            applied=applied,
            verified=verified,
            reason=bound_text(reason, 300),
            awaiting_authorization=awaiting_authorization,
            authorization_id=authorization_id or record.authorization_id,
            dry_run=dry_run if dry_run is not None else record.dry_run,
            rehearsal=rehearsal if rehearsal is not None else record.rehearsal,
            warnings=tuple(self._warnings),
        )
