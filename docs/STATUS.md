# Status

Building the claims pilot, to `docs/PLAN.md`.

## Built

- Phase 1: the claims database, filled from `data/`, and the API for reading it
- Phase 2: working a claim, with payment blocked until sign-off over $1,000
- Phase 3: the UnderCover Agent, run from the command line
- Phase 4: the dashboard with the queue, claim and instructions pages
- Phase 5: live agent steps, sign-off and end-to-end tests

## Commands

| Command | What it does |
|---|---|
| `uv sync` and `npm install` | Install everything |
| `npm run dev` | Start the backend (port 8000) and the dashboard (port 5173) |
| `uv run -m backend.reset` | Start the claims queue over |
| `uv run -m agent` | Work every waiting claim in queue order |
| `uv run -m agent CLM-1001` | Work one claim |
| `npm run check` | Run every check |

The agent needs the backend running and `OPENROUTER_API_KEY` in `.env`. Set `MODEL_NAME`, such as `openrouter/free`, to use another model.
