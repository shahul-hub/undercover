# Status

Building the claims pilot, to `docs/PLAN.md`.

## Built

- Phase 1: the claims database, filled from `data/`, and the API for reading it
- Phase 2: working a claim, with payment blocked until sign-off over $1,000

## Commands

| Command | What it does |
|---|---|
| `uv sync` and `npm install` | Install everything |
| `npm run dev` | Start the backend (port 8000) and the dashboard (port 5173) |
| `uv run -m backend.reset` | Start the claims queue over |
| `npm run check` | Run every check |
