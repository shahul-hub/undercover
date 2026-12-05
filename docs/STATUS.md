# Status

The claims pilot is built to `docs/PLAN.md`. The full run of the queue with a real model is not finished.

## Built

- `backend/`: the claims database filled from `data/`, the API, claim states, payment, and the block on any payout over $1,000 until a handler signs off
- `agent/`: the UnderCover Agent, which reads, decides and pays claims through the API and records each step
- `dashboard/`: the queue, each claim in full with the agent's live steps, sign-off, and the agent's instructions
- `e2e/`: Playwright tests on their own servers (ports 8100 and 5174) and database

## Running it

You need Python 3.12, uv and Node 24.15 or later (the project targets 26), with `OPENROUTER_API_KEY` in `.env`.

| Command | What it does |
|---|---|
| `uv sync` and `npm install` | Install everything |
| `npm run dev` | Start the backend (port 8000) and the dashboard (http://localhost:5173) |
| `uv run -m agent` | Work every waiting claim in queue order |
| `uv run -m agent CLM-1001` | Work one claim |
| `uv run -m backend.reset` | Start the claims queue over |
| `npm run check` | Run every check |

The agent needs the backend running. It uses `openai/gpt-6-luna` unless `MODEL_NAME` is set. For the free route, set it first: `export MODEL_NAME=openrouter/free` on a Mac, or `$env:MODEL_NAME="openrouter/free"` in PowerShell.

## Still to check

- The run of 2026-12-05 on `openrouter/free` decided 10 of 25 claims, then hit the free daily limit. The default model has not worked a claim through: the OpenRouter account has no credit
- Five of those 10 reasons ran past three sentences. The instructions were tightened afterwards and have not been tried on a model
- No claim has yet been referred by a real model
- No decision has been compared with the handlers' decisions

## Limits of the pilot

- The agent works from the policy wording alone, without the claims manual
- A handler can sign off a payment but cannot reject or change a decision
- No sign-in, real payments or messages to customers
