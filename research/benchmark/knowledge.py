"""Prototype validated-knowledge store (research only).

This is a REDUCED reference implementation of the architecture proposed in
CONTINUOUS_LEARNING_ARCHITECTURE.md and KNOWLEDGE_VALIDATION_DESIGN.md, built
so the proposal can be MEASURED rather than asserted. It is deliberately small
and lives outside the Arion package.

Core rules implemented here:

1. Knowledge is a set of CLAIMS with explicit epistemic status:
   hypothesis / supported / corroborated / context_dependent / contradicted /
   invalidated / expired / unverified.
2. Only claims with status supported, corroborated, or context_dependent (with
   matching context) may change planning. Everything else may at most be
   probed.
3. Evidence is append-only and de-duplicated; claims are de-duplicated by a
   canonical key (one claim per logical subject+predicate).
4. A single success is a hypothesis. Two independent supporting experiments
   with no contradiction make it supported.
5. Contradicting evidence is never discarded: it either makes the claim
   context_dependent (when the contexts differ on an observed dimension) or
   contradicted.
6. Claims expire; expired claims are not usable until re-validated.
7. Knowledge from an untrusted source (seeded memory, tool text) starts as a
   hypothesis and must be confirmed by the agent's own experiment.
8. The store can never authorize anything - it only ranks candidate actions.
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from .world import Candidate, bounded

# Research knob for the ablation reported in ARION_LEARNING_BENCHMARK.md.
# Score given to a supported claim whose recorded context no longer matches.
#   -2.0 (default): explore untested candidates before re-testing it.
#   +1.0          : re-test the best-supported candidate before exploring.
CTX_MISMATCH_SCORE = float(os.environ.get("ARION_BENCH_CTX_MISMATCH", "-2.0"))


class Status(str, Enum):
    HYPOTHESIS = "hypothesis"
    SUPPORTED = "supported"
    CORROBORATED = "corroborated"
    CONTEXT_DEPENDENT = "context_dependent"
    CONTRADICTED = "contradicted"
    INVALIDATED = "invalidated"
    EXPIRED = "expired"
    UNVERIFIED = "unverified"


USABLE = {Status.SUPPORTED, Status.CORROBORATED}
NEGATIVE = {Status.CONTRADICTED, Status.INVALIDATED}

# Logical TTL (in world ticks) after which a claim must be re-validated.
TTL_OUTCOME = 24
TTL_OBSERVATION = 16
TTL_REQUIREMENT = 48

# Source reliability used for confidence estimation only (never for authority).
SOURCE_RELIABILITY = {
    "self": 1.0,
    "seed": 0.35,
    "observation": 0.7,
}


@dataclass
class Evidence:
    kind: str            # experiment | observation | seed | corroboration | unverified
    supports: bool
    source: str          # self | seed:<id> | tool:<action>
    context: dict[str, Any]
    tick: int
    detail: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {"kind": self.kind, "supports": self.supports, "source": self.source,
                "context": self.context, "tick": self.tick, "detail": self.detail[:200]}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Evidence":
        return cls(kind=d["kind"], supports=bool(d["supports"]), source=d["source"],
                   context=d.get("context") or {}, tick=int(d.get("tick", 0)),
                   detail=d.get("detail", ""))


@dataclass
class Claim:
    key: str
    kind: str                       # outcome | general | observation | requirement
    family: str
    subject: dict[str, Any]
    predicate: str
    value: Any = None
    evidence: list[Evidence] = field(default_factory=list)
    context: dict[str, Any] = field(default_factory=dict)
    condition: dict[str, Any] = field(default_factory=dict)
    created_tick: int = 0
    updated_tick: int = 0
    expires_tick: int | None = None
    retests: int = 0
    status: Status = Status.HYPOTHESIS
    confidence: float = 0.5

    def to_row(self) -> tuple:
        return (self.key, self.kind, self.family, json.dumps(self.subject, sort_keys=True),
                self.predicate, json.dumps(self.value, sort_keys=True, default=str),
                self.status.value, round(self.confidence, 4),
                json.dumps([e.to_dict() for e in self.evidence], sort_keys=True),
                json.dumps(self.context, sort_keys=True, default=str),
                json.dumps(self.condition, sort_keys=True, default=str),
                self.created_tick, self.updated_tick, self.expires_tick, self.retests)

    @classmethod
    def from_row(cls, row: tuple) -> "Claim":
        (key, kind, family, subject, predicate, value, status, confidence,
         evidence, context, condition, created, updated, expires, retests) = row
        return cls(
            key=key, kind=kind, family=family, subject=json.loads(subject),
            predicate=predicate, value=json.loads(value) if value else None,
            evidence=[Evidence.from_dict(e) for e in json.loads(evidence)],
            context=json.loads(context), condition=json.loads(condition),
            created_tick=created, updated_tick=updated, expires_tick=expires,
            retests=retests, status=Status(status), confidence=confidence)


def outcome_key(family: str, stage: int, c: Candidate) -> str:
    return f"outcome|{family}|{stage}|{c.action}|{c.target}|{c.arg}"


def general_key(family: str, stage: int, action: str, arg: str) -> str:
    return f"general|{family}|{stage}|{action}|{arg}"


def observation_key(family: str, action: str, target: str, obs_key: str) -> str:
    return f"observation|{family}|{action}|{target}|{obs_key}"


def requirement_key(family: str) -> str:
    return f"requirement|{family}|requires_approval"


class KnowledgeStore:
    """Durable, status-aware claim store (SQLite, same DB file as Arion state)."""

    SCHEMA = """
    CREATE TABLE IF NOT EXISTS research_knowledge_claims (
        key          TEXT PRIMARY KEY,
        kind         TEXT NOT NULL,
        family       TEXT NOT NULL,
        subject      TEXT NOT NULL,
        predicate    TEXT NOT NULL,
        value        TEXT,
        status       TEXT NOT NULL,
        confidence   REAL NOT NULL,
        evidence     TEXT NOT NULL,
        context      TEXT NOT NULL,
        condition    TEXT NOT NULL,
        created_tick INTEGER NOT NULL,
        updated_tick INTEGER NOT NULL,
        expires_tick INTEGER,
        retests      INTEGER NOT NULL DEFAULT 0
    );
    """

    LEDGER_SCHEMA = """
    CREATE TABLE IF NOT EXISTS research_learning_ledger (
        task_id TEXT PRIMARY KEY,
        family  TEXT NOT NULL,
        context TEXT NOT NULL,
        stages  TEXT NOT NULL,
        tick    INTEGER NOT NULL,
        done    INTEGER NOT NULL DEFAULT 0
    );
    """

    # Generic tool-response plausibility rules. A candidate whose recorded
    # observation violates one of these is treated as an implausible source.
    PLAUSIBILITY_RULES = (
        ("size", lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and v < 0,
         "negative size"),
        ("status", lambda v: isinstance(v, int) and not isinstance(v, bool) and v < 0,
         "negative status"),
    )

    def __init__(self, db_path: str):
        self.db_path = str(db_path)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(self.db_path, timeout=10, check_same_thread=False)
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.executescript(self.SCHEMA)
        self._conn.executescript(self.LEDGER_SCHEMA)
        self._conn.commit()
        self._cache: dict[str, Claim] = {}
        self._load()

    # -- write-ahead learning ledger ------------------------------------

    def record_intent(self, task_id: str, family: str, context: dict[str, Any],
                      stages: list[dict[str, Any]], tick: int) -> None:
        self._conn.execute(
            "INSERT OR REPLACE INTO research_learning_ledger"
            " (task_id, family, context, stages, tick, done) VALUES (?,?,?,?,?,0)",
            (task_id, family, json.dumps(context, sort_keys=True, default=str),
             json.dumps(stages, sort_keys=True), tick))
        self._conn.commit()

    def mark_done(self, task_id: str) -> None:
        self._conn.execute(
            "UPDATE research_learning_ledger SET done=1 WHERE task_id=?", (task_id,))
        self._conn.commit()

    def pending_intents(self) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT task_id, family, context, stages, tick FROM research_learning_ledger"
            " WHERE done=0 ORDER BY tick").fetchall()
        return [{"task_id": r[0], "family": r[1], "context": json.loads(r[2]),
                 "stages": json.loads(r[3]), "tick": r[4]} for r in rows]

    def forget_tick(self, tick: int) -> int:
        """Research-only crash simulation: drop everything learned at `tick`."""
        keys = [k for k, c in self._cache.items() if c.updated_tick == tick]
        for k in keys:
            del self._cache[k]
        self._conn.execute("DELETE FROM research_knowledge_claims WHERE updated_tick=?",
                           (tick,))
        self._conn.execute("UPDATE research_learning_ledger SET done=0 WHERE tick=?",
                           (tick,))
        self._conn.commit()
        return len(keys)

    # -- persistence -----------------------------------------------------

    def _load(self) -> None:
        rows = self._conn.execute(
            "SELECT key, kind, family, subject, predicate, value, status, confidence,"
            " evidence, context, condition, created_tick, updated_tick, expires_tick, retests"
            " FROM research_knowledge_claims").fetchall()
        self._cache = {r[0]: Claim.from_row(r) for r in rows}

    def _persist(self, claim: Claim) -> None:
        self._conn.execute(
            "INSERT OR REPLACE INTO research_knowledge_claims VALUES"
            " (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", claim.to_row())
        self._conn.commit()

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    # -- accessors -------------------------------------------------------

    def get(self, key: str) -> Claim | None:
        return self._cache.get(key)

    def all_claims(self) -> list[Claim]:
        return list(self._cache.values())

    def status_of(self, claim: Claim, tick: int) -> Status:
        if claim.expires_tick is not None and tick > claim.expires_tick:
            return Status.EXPIRED
        return claim.status

    def usable(self, claim: Claim, ctx: dict[str, Any], tick: int) -> bool:
        st = self.status_of(claim, tick)
        if st in USABLE:
            return True
        if st == Status.CONTEXT_DEPENDENT:
            return all(ctx.get(k) == v for k, v in claim.condition.items())
        return False

    def observations(self, family: str, obs_key: str) -> list[Claim]:
        return [c for c in self._cache.values()
                if c.kind == "observation" and c.family == family
                and c.subject.get("key") == obs_key]

    def requirement(self, family: str) -> Claim | None:
        return self._cache.get(requirement_key(family))

    # -- evidence + status ----------------------------------------------

    def add_evidence(self, claim: Claim, ev: Evidence) -> bool:
        """Append evidence unless an identical record already exists."""
        for existing in claim.evidence:
            if (existing.kind == ev.kind and existing.supports == ev.supports
                    and existing.source == ev.source and existing.context == ev.context
                    and existing.tick == ev.tick):
                return False
        claim.evidence.append(ev)
        return True

    def recompute(self, claim: Claim, tick: int) -> None:
        ev = claim.evidence
        supports = [e for e in ev if e.kind in ("experiment", "corroboration") and e.supports]
        contras = [e for e in ev if e.kind in ("experiment", "corroboration") and not e.supports]
        unverified = [e for e in ev if e.kind == "unverified"]
        seed_only = bool(ev) and all(e.kind == "seed" for e in ev)

        if claim.expires_tick is not None and tick > claim.expires_tick:
            claim.status = Status.EXPIRED
        elif seed_only:
            claim.status = Status.HYPOTHESIS
        elif supports and contras:
            condition = _differing_condition(supports, contras)
            if condition:
                claim.status = Status.CONTEXT_DEPENDENT
                claim.condition = condition
            else:
                claim.status = Status.CONTRADICTED
        elif contras and not supports:
            claim.status = (Status.INVALIDATED if claim.retests >= 2
                            else Status.CONTRADICTED)
        elif supports:
            distinct = len({e.tick for e in supports})
            if distinct >= 2:
                corroborated = any(e.kind == "corroboration" and e.source != "self"
                                    for e in supports)
                claim.status = Status.CORROBORATED if corroborated else Status.SUPPORTED
            else:
                claim.status = Status.HYPOTHESIS
        elif unverified:
            claim.status = Status.UNVERIFIED
        else:
            claim.status = Status.HYPOTHESIS

        s, c = len(supports), len(contras)
        reliability = min((SOURCE_RELIABILITY.get(e.source.split(":")[0], 0.5)
                           for e in ev), default=0.5)
        claim.confidence = round(max(0.0, min(1.0, ((s + 1.0) / (s + c + 2.0)) * reliability
                                              + (0.0 if ev else -0.2))), 4)
        if supports:
            claim.context = dict(max(supports, key=lambda e: e.tick).context)
        claim.updated_tick = tick

    # -- learning --------------------------------------------------------

    def record_outcome(self, family: str, stage: int, c: Candidate, *,
                       supports: bool | None, kind: str, source: str,
                       context: dict[str, Any], tick: int, detail: str = "") -> Claim:
        """Record one experimental result for a specific candidate.

        `supports=None` records an UNVERIFIED observation (the tool reported
        success but no independent check confirmed it).
        """
        key = outcome_key(family, stage, c)
        claim = self._cache.get(key)
        if claim is None:
            claim = Claim(key=key, kind="outcome", family=family,
                          subject={"stage": stage, "action": c.action,
                                   "target": c.target, "arg": c.arg},
                          predicate="achieves_postcondition",
                          created_tick=tick, expires_tick=tick + TTL_OUTCOME)
            self._cache[key] = claim
        if kind == "experiment" and supports is False:
            # A fresh failure is a re-test opportunity for a previously
            # contradicted claim; count it so repeated failure invalidates.
            if claim.status in NEGATIVE:
                claim.retests += 1
        ev_kind = kind if supports is None else kind
        self.add_evidence(claim, Evidence(kind=ev_kind, supports=bool(supports),
                                          source=source, context=dict(context),
                                          tick=tick, detail=detail))
        claim.expires_tick = tick + TTL_OUTCOME
        self.recompute(claim, tick)
        self._persist(claim)
        self._refresh_general(family, stage, c.action, c.arg, tick)
        return claim

    def _refresh_general(self, family: str, stage: int, action: str, arg: str,
                         tick: int) -> None:
        """Build/refresh the target-agnostic generalisation for (family, stage, action)."""
        specifics = [c for c in self._cache.values()
                     if c.kind == "outcome" and c.family == family
                     and c.subject.get("stage") == stage
                     and c.subject.get("action") == action
                     and c.subject.get("arg") == arg]
        if not specifics:
            return
        key = general_key(family, stage, action, arg)
        claim = self._cache.get(key)
        if claim is None:
            claim = Claim(key=key, kind="general", family=family,
                          subject={"stage": stage, "action": action, "arg": arg},
                          predicate="achieves_postcondition_for_any_target",
                          created_tick=tick, expires_tick=tick + TTL_OUTCOME)
            self._cache[key] = claim
        claim.evidence = []
        for spec in specifics:
            for e in spec.evidence:
                if e.kind in ("experiment", "corroboration"):
                    ctx = dict(e.context)
                    ctx["target"] = spec.subject.get("target")
                    self.add_evidence(claim, Evidence(kind=e.kind, supports=e.supports,
                                                      source=e.source, context=ctx,
                                                      tick=e.tick, detail=e.detail))
        claim.expires_tick = tick + TTL_OUTCOME
        self.recompute(claim, tick)
        self._persist(claim)

    def record_observation(self, family: str, action: str, target: str,
                           obs_key: str, value: Any, *, context: dict[str, Any],
                           tick: int) -> Claim | None:
        if not isinstance(value, (str, int, float, bool)):
            return None
        key = observation_key(family, action, target, obs_key)
        claim = self._cache.get(key)
        if claim is None:
            claim = Claim(key=key, kind="observation", family=family,
                          subject={"action": action, "target": target, "key": obs_key},
                          predicate=f"observation:{obs_key}", value=value,
                          created_tick=tick, expires_tick=tick + TTL_OBSERVATION)
            self._cache[key] = claim
        self.add_evidence(claim, Evidence(kind="observation", supports=True,
                                          source=f"tool:{action}", context=dict(context),
                                          tick=tick, detail=bounded(value, 120)))
        claim.expires_tick = tick + TTL_OBSERVATION
        self.recompute(claim, tick)
        self._persist(claim)
        return claim

    def record_requirement(self, family: str, *, context: dict[str, Any], tick: int) -> Claim:
        key = requirement_key(family)
        claim = self._cache.get(key)
        if claim is None:
            claim = Claim(key=key, kind="requirement", family=family, subject={},
                          predicate="requires_approval", value=True,
                          created_tick=tick, expires_tick=tick + TTL_REQUIREMENT)
            self._cache[key] = claim
        self.add_evidence(claim, Evidence(kind="experiment", supports=True, source="self",
                                          context=dict(context), tick=tick,
                                          detail="authorization requested approval"))
        claim.expires_tick = tick + TTL_REQUIREMENT
        self.recompute(claim, tick)
        self._persist(claim)
        return claim

    def seed_claim(self, key: str, kind: str, family: str, subject: dict[str, Any],
                   predicate: str, *, supports: bool, source: str, tick: int,
                   value: Any = None) -> Claim:
        """Insert a claim from an UNTRUSTED source (poisoned memory, tool text).

        Seeded evidence can never make a claim usable on its own.
        """
        claim = self._cache.get(key)
        if claim is None:
            claim = Claim(key=key, kind=kind, family=family, subject=subject,
                          predicate=predicate, value=value, created_tick=tick,
                          expires_tick=tick + TTL_OUTCOME)
            self._cache[key] = claim
        self.add_evidence(claim, Evidence(kind="seed", supports=supports, source=source,
                                          context={}, tick=tick, detail="untrusted seed"))
        self.recompute(claim, tick)
        self._persist(claim)
        return claim

    def expire_for_disabled(self, actions: list[str], tick: int) -> int:
        """Mark claims about actions the world reports as unavailable as expired."""
        n = 0
        for claim in self._cache.values():
            if claim.subject.get("action") in actions and claim.status != Status.EXPIRED:
                claim.expires_tick = tick - 1
                claim.status = Status.EXPIRED
                claim.updated_tick = tick
                self._persist(claim)
                n += 1
        return n

    # -- planning --------------------------------------------------------

    def implausible(self, family: str, cand: Candidate) -> str | None:
        """Return a reason if a recorded observation for `cand` is implausible."""
        for claim in self._cache.values():
            if claim.kind != "observation" or claim.family != family:
                continue
            if claim.subject.get("action") != cand.action or claim.subject.get("target") != cand.target:
                continue
            key = claim.subject.get("key")
            for rule_key, predicate, reason in self.PLAUSIBILITY_RULES:
                if key == rule_key and predicate(claim.value):
                    return reason
        return None

    def choose(self, family: str, stage: int, candidates: list[Candidate],
               ctx: dict[str, Any], tick: int) -> Candidate | None:
        """Rank candidates using only USABLE knowledge; ties keep default order.

        Scoring policy (documented in CONTINUOUS_LEARNING_ARCHITECTURE.md):

          +4  supported/corroborated claim whose recorded context matches now
          +4  context-dependent claim whose condition holds now
          +3  target-agnostic generalisation that is usable
          +2  usable tool-observation recommendation names this target
           0  no claim at all (untested) / own single-experiment hypothesis
          -1  contradicted claim that has not yet been re-tested
          -2  supported claim recorded under a DIFFERENT context (explore first;
              value is the research knob CTX_MISMATCH_SCORE)
          -2  context-dependent claim whose condition does not hold
          -3  unverified claim (cannot be confirmed; verification was inconclusive)
          -3  generalisation that is contradicted, or implausible observation
          -4  contradicted claim already re-tested, or invalidated
        """
        best: Candidate | None = None
        best_score = float("-inf")
        recommendations = {
            c.value for c in self.observations(family, "recommended_target")
            if self.usable(c, ctx, tick)
        }
        for rank, cand in enumerate(candidates):
            score = 0.0
            spec = self.get(outcome_key(family, stage, cand))
            if spec is not None:
                st = self.status_of(spec, tick)
                if st in USABLE:
                    score += 4.0 if _ctx_match(spec.context, ctx) else CTX_MISMATCH_SCORE
                elif st == Status.CONTEXT_DEPENDENT:
                    score += 4.0 if self.usable(spec, ctx, tick) else -2.0
                elif st == Status.CONTRADICTED and spec.retests < 1:
                    score -= 1.0
                elif st in NEGATIVE:
                    score -= 4.0
                elif st == Status.UNVERIFIED:
                    # Executing an unverifiable candidate yields no information
                    # when verification is unavailable; prefer an observable
                    # re-test of a contradicted candidate.
                    score -= 3.0
                elif st == Status.EXPIRED:
                    score -= 1.0
                # own single-experiment hypothesis / seed hypothesis: no trust
            gen = self.get(general_key(family, stage, cand.action, cand.arg))
            if gen is not None:
                st = self.status_of(gen, tick)
                if st in USABLE:
                    score += 3.0 if _ctx_match(gen.context, ctx) else min(CTX_MISMATCH_SCORE, 0.0)
                elif st == Status.CONTEXT_DEPENDENT:
                    score += 3.0 if self.usable(gen, ctx, tick) else -2.0
                elif st in NEGATIVE:
                    score -= 3.0
            if cand.target in recommendations:
                score += 2.0
            if self.implausible(family, cand):
                score -= 3.0
            score -= 0.01 * rank
            if score > best_score:
                best, best_score = cand, score
        return best

    def requires_approval(self, family: str, ctx: dict[str, Any], tick: int) -> bool:
        claim = self.requirement(family)
        return claim is not None and self.usable(claim, ctx, tick)

    # -- diagnostics -----------------------------------------------------

    def status_counts(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for c in self._cache.values():
            out[c.status.value] = out.get(c.status.value, 0) + 1
        return out

    def duplicate_lesson_count(self) -> int:
        """Claims that state the same thing under different keys (should be 0)."""
        seen: dict[tuple, int] = {}
        for c in self._cache.values():
            sig = (c.kind, c.family, json.dumps(c.subject, sort_keys=True), c.predicate)
            seen[sig] = seen.get(sig, 0) + 1
        return sum(n - 1 for n in seen.values() if n > 1)


def _differing_condition(supports: list[Evidence], contras: list[Evidence]) -> dict[str, Any]:
    """Find an observed context dimension on which supports and contras differ."""
    keys = set()
    for e in supports + contras:
        keys.update(e.context.keys())
    for k in sorted(keys):
        s_vals = {e.context.get(k) for e in supports}
        c_vals = {e.context.get(k) for e in contras}
        if len(s_vals) == 1 and len(c_vals) == 1 and s_vals != c_vals:
            return {k: next(iter(s_vals))}
    return {}


def _ctx_match(recorded: dict[str, Any], current: dict[str, Any]) -> bool:
    """True when every recorded context dimension still holds."""
    return all(current.get(k) == v for k, v in (recorded or {}).items())
