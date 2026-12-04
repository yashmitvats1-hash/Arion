# Arion

Autonomous personal computing system (JARVIS/FRIDAY-class). Agentic spine with
persistent state, planning, capabilities, verification and long-running goals
— not a chatbot.

## Status

Vertical slice (v0.1) — see [`docs/architecture.md`](docs/architecture.md) and
[`docs/adr/`](docs/adr/).

- **Autonomous initiative (Agent 6, ADR-064):** bounded task discovery from
  user-approved goals — sensors, ranked backlog, autonomy levels (L0–L3),
  session budgets. See [`docs/agent6-autonomous-initiative.md`](docs/agent6-autonomous-initiative.md).
  `arion initiative list|propose|rank|promote|run-session|detect`
- **Persistent identity & continuity (Agent 7, ADR-065):** durable identity
  manifest, hash-chained continuity, versioned migrations, verified
  backups. See [`docs/agent7-persistent-identity-continuity.md`](docs/agent7-persistent-identity-continuity.md).
  `arion identity show|verify|boot|backup`

## Quick start

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/arion run "summarize this repository"
.venv/bin/python -m pytest
```
