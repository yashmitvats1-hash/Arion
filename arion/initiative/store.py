"""Durable initiative backlog store (ADR-064 §4, Agent 6).

SQLite tables (same DB file as core state, WAL, thread-safe):
  initiative_candidates - ranked proposals with CAS versioning
  initiative_sessions   - bounded autonomous session records

Authority model: the backlog is COORDINATION. A queued candidate says
nothing about whether its steps may touch the world; execution still
passes live authorization. The store enforces: parent-goal requirement,
fingerprint dedup, transition legality, and caps. It never invents work.
"""

from __future__ import annotations

import functools
import json
import sqlite3
import threading
from pathlib import Path
from typing import Any

from arion.initiative.models import (
    CANDIDATE_TRANSITIONS, CandidateStatus, InitiativeCandidate,
    InitiativeStateError, candidate_fingerprint)
from arion.state.models import new_id, utcnow

SCHEMA = """
CREATE TABLE IF NOT EXISTS initiative_candidates (
    candidate_id   TEXT PRIMARY KEY,
    description    TEXT NOT NULL,
    goal_id        TEXT NOT NULL,
    origin         TEXT NOT NULL DEFAULT 'approved_parent',
    status         TEXT NOT NULL DEFAULT 'proposed',
    usefulness     REAL NOT NULL DEFAULT 0.5,
    urgency        REAL NOT NULL DEFAULT 0.5,
    risk           REAL NOT NULL DEFAULT 0.5,
    cost           REAL NOT NULL DEFAULT 0.5,
    confidence     REAL NOT NULL DEFAULT 0.5,
    score          REAL,
    score_breakdown TEXT NOT NULL DEFAULT '{}',
    capabilities   TEXT NOT NULL DEFAULT '[]',
    resources      TEXT NOT NULL DEFAULT '[]',
    depends_on     TEXT NOT NULL DEFAULT '[]',
    fingerprint    TEXT NOT NULL,
    rationale      TEXT NOT NULL DEFAULT '',
    opportunity_id TEXT,
    attempts       INTEGER NOT NULL DEFAULT 0,
    last_attempt_at TEXT,
    created_at     TEXT NOT NULL,
    updated_at     TEXT NOT NULL,
    version        INTEGER NOT NULL DEFAULT 1
);
CREATE INDEX IF NOT EXISTS idx_init_cand_status ON initiative_candidates(status, score);
CREATE INDEX IF NOT EXISTS idx_init_cand_goal ON initiative_candidates(goal_id, status);
CREATE INDEX IF NOT EXISTS idx_init_cand_fingerprint ON initiative_candidates(fingerprint, status);
CREATE TABLE IF NOT EXISTS initiative_sessions (
    session_id   TEXT PRIMARY KEY,
    started_at   TEXT NOT NULL,
    completed_at TEXT,
    status       TEXT NOT NULL DEFAULT 'running',
    reason       TEXT NOT NULL DEFAULT '',
    candidate_ids TEXT NOT NULL DEFAULT '[]',
    tasks_run    INTEGER NOT NULL DEFAULT 0,
    mutations    INTEGER NOT NULL DEFAULT 0,
    total_cost   REAL NOT NULL DEFAULT 0,
    detail       TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS idx_init_sessions_started ON initiative_sessions(started_at);
"""

_CANDIDATE_COLS = [
    "candidate_id", "description", "goal_id", "origin", "status",
    "usefulness", "urgency", "risk", "cost", "confidence", "score",
    "score_breakdown", "capabilities", "resources", "depends_on",
    "fingerprint", "rationale", "opportunity_id", "attempts",
    "last_attempt_at", "created_at", "updated_at", "version",
]


def _threadsafe(method):
    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        with self._sql_lock:
            return method(self, *args, **kwargs)
    return wrapper


def _candidate_from_row(row: tuple) -> InitiativeCandidate:
    d = dict(zip(_CANDIDATE_COLS, row))
    return InitiativeCandidate.from_dict({
        **d,
        "score_breakdown": json.loads(d["score_breakdown"] or "{}"),
        "capabilities": json.loads(d["capabilities"] or "[]"),
        "resources": json.loads(d["resources"] or "[]"),
        "depends_on": json.loads(d["depends_on"] or "[]"),
    })


class InitiativeStore:
    """Durable backlog + session registry (coordination, never auth)."""

    def __init__(self, db_path: str | Path):
        self.db_path = str(db_path)
        self._sql_lock = threading.RLock()
        self._conn = sqlite3.connect(self.db_path, timeout=10, check_same_thread=False)
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA busy_timeout=10000")
        self._conn.executescript(SCHEMA)
        self._conn.commit()

    # -- candidates ----------------------------------------------------- #

    @_threadsafe
    def propose(self, candidate: InitiativeCandidate) -> InitiativeCandidate:
        """Persist a new candidate (fail closed on missing parent/dup)."""
        if not candidate.goal_id or not str(candidate.goal_id).strip():
            raise InitiativeStateError(
                "candidate requires a parent goal_id (fail closed)")
        # Exact-fingerprint dedup against live work: same fingerprint +
        # live status = same work already proposed. Fail closed.
        existing = self._conn.execute(
            "SELECT candidate_id, status FROM initiative_candidates "
            "WHERE fingerprint=? AND status NOT IN ('completed','failed','dropped','superseded')",
            (candidate.fingerprint,)).fetchall()
        if existing:
            raise InitiativeStateError(
                f"duplicate candidate: fingerprint already live as {existing[0][0]} "
                f"({existing[0][1]}); fail closed")
        cols = ", ".join(_CANDIDATE_COLS)
        placeholders = ", ".join("?" for _ in _CANDIDATE_COLS)
        self._conn.execute(
            f"INSERT INTO initiative_candidates ({cols}) VALUES ({placeholders})",
            (candidate.candidate_id, candidate.description, candidate.goal_id,
             candidate.origin, candidate.status.value, float(candidate.usefulness),
             float(candidate.urgency), float(candidate.risk), float(candidate.cost),
             float(candidate.confidence), candidate.score,
             json.dumps(candidate.score_breakdown or {}),
             json.dumps(list(candidate.capabilities)),
             json.dumps(list(candidate.resources)),
             json.dumps(list(candidate.depends_on)),
             candidate.fingerprint, candidate.rationale or "",
             candidate.opportunity_id, int(candidate.attempts),
             candidate.last_attempt_at, candidate.created_at,
             candidate.updated_at, int(candidate.version)))
        self._conn.commit()
        return candidate

    @_threadsafe
    def get_candidate(self, candidate_id: str) -> InitiativeCandidate | None:
        row = self._conn.execute(
            f"SELECT {', '.join(_CANDIDATE_COLS)} FROM initiative_candidates "
            "WHERE candidate_id=?", (candidate_id,)).fetchone()
        return _candidate_from_row(row) if row else None

    @_threadsafe
    def list_candidates(self, status: str | None = None, goal_id: str | None = None,
                        limit: int = 200) -> list[InitiativeCandidate]:
        query = f"SELECT {', '.join(_CANDIDATE_COLS)} FROM initiative_candidates WHERE 1=1"
        params: list[Any] = []
        if status:
            query += " AND status=?"
            params.append(status)
        if goal_id:
            query += " AND goal_id=?"
            params.append(goal_id)
        query += " ORDER BY created_at ASC, candidate_id ASC LIMIT ?"
        params.append(max(1, min(1000, int(limit))))
        return [_candidate_from_row(r) for r in self._conn.execute(query, params).fetchall()]

    @_threadsafe
    def list_queued(self, limit: int = 50) -> list[InitiativeCandidate]:
        """Queued candidates in promotion order (score desc, FIFO tie-break)."""
        rows = self._conn.execute(
            f"SELECT {', '.join(_CANDIDATE_COLS)} FROM initiative_candidates "
            "WHERE status IN ('queued','ranked') "
            "ORDER BY COALESCE(score, 0) DESC, created_at ASC, candidate_id ASC LIMIT ?",
            (max(1, min(500, int(limit))),)).fetchall()
        return [_candidate_from_row(r) for r in rows]

    @_threadsafe
    def transition(self, candidate_id: str, to_status: str,
                   expected_version: int | None = None) -> InitiativeCandidate:
        """Validated, CAS-guarded status transition (fail closed)."""
        to = CandidateStatus(to_status)
        current = self.get_candidate(candidate_id)
        if current is None:
            raise KeyError(f"candidate not found: {candidate_id}")
        if to not in CANDIDATE_TRANSITIONS[current.status]:
            raise InitiativeStateError(
                f"invalid candidate transition {current.status.value!r} -> {to.value!r}")
        expected = expected_version if expected_version is not None else current.version
        new_version = expected + 1
        now = utcnow()
        cur = self._conn.execute(
            "UPDATE initiative_candidates SET status=?, version=?, updated_at=? "
            "WHERE candidate_id=? AND version=?",
            (to.value, new_version, now, candidate_id, expected))
        self._conn.commit()
        if cur.rowcount != 1:
            raise InitiativeStateError(
                f"candidate {candidate_id} version conflict (expected {expected}); fail closed")
        updated = self.get_candidate(candidate_id)
        assert updated is not None
        return updated

    @_threadsafe
    def record_score(self, candidate_id: str, score: float,
                     breakdown: dict[str, Any]) -> InitiativeCandidate:
        current = self.get_candidate(candidate_id)
        if current is None:
            raise KeyError(f"candidate not found: {candidate_id}")
        now = utcnow()
        cur = self._conn.execute(
            "UPDATE initiative_candidates SET score=?, score_breakdown=?, "
            "version=version+1, updated_at=? WHERE candidate_id=? AND version=?",
            (float(score), json.dumps(breakdown or {}), now,
             candidate_id, current.version))
        self._conn.commit()
        if cur.rowcount != 1:
            raise InitiativeStateError(f"candidate {candidate_id} version conflict")
        updated = self.get_candidate(candidate_id)
        assert updated is not None
        return updated

    @_threadsafe
    def record_attempt(self, candidate_id: str) -> InitiativeCandidate:
        current = self.get_candidate(candidate_id)
        if current is None:
            raise KeyError(f"candidate not found: {candidate_id}")
        now = utcnow()
        cur = self._conn.execute(
            "UPDATE initiative_candidates SET attempts=attempts+1, "
            "last_attempt_at=?, version=version+1, updated_at=? "
            "WHERE candidate_id=? AND version=?",
            (now, now, candidate_id, current.version))
        self._conn.commit()
        if cur.rowcount != 1:
            raise InitiativeStateError(f"candidate {candidate_id} version conflict")
        updated = self.get_candidate(candidate_id)
        assert updated is not None
        return updated

    @_threadsafe
    def count_live(self) -> int:
        row = self._conn.execute(
            "SELECT COUNT(*) FROM initiative_candidates "
            "WHERE status NOT IN ('completed','failed','dropped','superseded')"
        ).fetchone()
        return int(row[0]) if row else 0

    @_threadsafe
    def count_by_fingerprint(self, fingerprint: str) -> int:
        row = self._conn.execute(
            "SELECT COUNT(*) FROM initiative_candidates WHERE fingerprint=?",
            (fingerprint,)).fetchone()
        return int(row[0]) if row else 0

    # -- sessions ------------------------------------------------------- #

    @_threadsafe
    def start_session(self, session_id: str, candidate_ids: list[str],
                      reason: str = "") -> dict[str, Any]:
        now = utcnow()
        self._conn.execute(
            "INSERT INTO initiative_sessions (session_id, started_at, status, reason, candidate_ids) "
            "VALUES (?,?,?,?,?)",
            (session_id, now, "running", reason[:300], json.dumps(list(candidate_ids))))
        self._conn.commit()
        return {"session_id": session_id, "started_at": now, "status": "running"}

    @_threadsafe
    def complete_session(self, session_id: str, status: str = "completed",
                         tasks_run: int = 0, mutations: int = 0,
                         total_cost: float = 0.0,
                         detail: dict[str, Any] | None = None) -> dict[str, Any]:
        if status not in ("completed", "interrupted", "failed"):
            raise InitiativeStateError(f"unknown session status {status!r}")
        now = utcnow()
        cur = self._conn.execute(
            "UPDATE initiative_sessions SET completed_at=?, status=?, tasks_run=?, "
            "mutations=?, total_cost=?, detail=? WHERE session_id=? AND status='running'",
            (now, status, int(tasks_run), int(mutations), float(total_cost),
             json.dumps(detail or {}), session_id))
        self._conn.commit()
        if cur.rowcount != 1:
            raise InitiativeStateError(f"session {session_id} not running (fail closed)")
        return {"session_id": session_id, "status": status, "completed_at": now}

    @_threadsafe
    def list_sessions(self, limit: int = 50) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT session_id, started_at, completed_at, status, reason, "
            "candidate_ids, tasks_run, mutations, total_cost, detail "
            "FROM initiative_sessions ORDER BY started_at DESC LIMIT ?",
            (max(1, min(500, int(limit))),)).fetchall()
        out = []
        for r in rows:
            out.append({
                "session_id": r[0], "started_at": r[1], "completed_at": r[2],
                "status": r[3], "reason": r[4],
                "candidate_ids": json.loads(r[5] or "[]"),
                "tasks_run": r[6], "mutations": r[7], "total_cost": r[8],
                "detail": json.loads(r[9] or "{}"),
            })
        return out

    @_threadsafe
    def sessions_today(self, today: str) -> int:
        row = self._conn.execute(
            "SELECT COUNT(*) FROM initiative_sessions WHERE substr(started_at,1,10)=?",
            (today,)).fetchone()
        return int(row[0]) if row else 0

    def close(self) -> None:
        with self._sql_lock:
            try:
                self._conn.close()
            except Exception:
                pass
