# CLAUDE.md

Follow [AGENTS.md](AGENTS.md) — it contains the universal rules. Session start: read [PROJECT_STATE.md](PROJECT_STATE.md) and [HANDOFF.md](HANDOFF.md), then the task in [TASKS.md](TASKS.md).

Claude-specific notes:
- Use `uv run …` for all Python commands (system Python is 3.9 and must not be used). Use `pnpm` for the web app.
- Long Monte Carlo suites: run `pytest -m "mc and fast"` during development; full `-m mc` only when the task requires it (run in background).
- Local machine has ~10 GB free RAM in practice and limited disk (~120 GB free): stream/batch large data; never write multiple uncompressed copies of Criteo.
- Do not use subagents unless the owner asks.
- Before ending a session, update HANDOFF.md, PROJECT_STATE.md, TASKS.md and CHANGELOG.md.
