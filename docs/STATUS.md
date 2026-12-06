# Status

The claims pilot in `docs/PLAN.md` and the agent's harness in `docs/PLAN_HARNESS.md` are both built: all phases are done.

## Running it

- `npm run dev` starts the backend on port 8000 and the dashboard on http://localhost:5173.
- `uv run -m backend.seed` rebuilds the database from `data/`, putting every claim back in the queue. Run it after pulling a change to the database, and before a live run.
- `uv run -m agent --limit 5` starts the queue agent on at most five waiting claims and leaves the rest waiting. `uv run -m agent` works every waiting claim. `uv run -m agent CLM-1001` works one claim. All three use the real model through OpenRouter. For a trial, reseed first and keep the cap at five.

## Built

- `backend/`: SQLite database seeded from `data/` (never the answer key), at `undercover.db` or the path in `UNDERCOVER_DB`, created on startup when missing.
  - Claims: `list_claims`, `get_claim`, `get_policy`, `get_claim_history`, `list_handlers`, `list_steps`, and the workflow `start_claim`, `record_step`, `record_decision`, `pay_claim`, `sign_off_claim`. A claim moves from waiting to in progress to decided, or to waiting for sign-off when an approval pays over the limit in `company.json`. `pay_claim` refuses such a payout with a 403 until a handler signs off.
  - Documents: the policy wording and the claims manual are stored by section. `list_sections` gives the contents and `read_section` returns a section for a claim in progress and records that the claim's agent read it. `get_claim` lists `sections_read`.
  - Runs: `start_run` with a cap (0 for none), `update_todos`, `finish_run` and `get_latest_run`. A run holds its to-do list, whose items are to do, in progress, done or left for a handler, and its summary.
  - Recovery: `fail_claim` puts a failed in-progress claim back to waiting, and the second failure leaves it as needs handler. It refuses a claim that is not in progress, so a decided claim is never reopened.
  - `get_instructions` serves the queue instructions and the claim instructions, in `backend/instructions_queue.md` and `backend/instructions_claim.md`. A test checks that every operation follows the API rules.
- `agent/`: a queue agent and a claim agent.
  - `agent/queue.py`: the queue agent has `list_claims`, `write_todos`, `work_claim` and `finish_run`. It plans a to-do list, chooses the order, and calls `work_claim` for each claim, which runs a fresh claim agent and returns one line. The cap is enforced in `work_claim`. `finish_run` refuses while a waiting claim is missed within the cap. A claim that fails, or ends without a decision, is put right with `fail_claim` and goes back in the queue. If the model stops without finishing, the harness finishes the run with its last message.
  - `agent/claim.py`: the claim agent works one claim and records every tool call, tool result and message as a step. Its tools are `get_claim`, `get_policy`, `get_claim_history`, `list_sections`, `read_section`, `record_decision` and `pay_claim`. Model and tool calls are retried twice, and a run is stopped after 60 steps.
  - The default model is `deepseek/deepseek-v4.1-flash` with low reasoning effort. `MODEL_NAME` overrides it.
- `dashboard/`: the queue (`/`) with the latest run's to-do list and summary, counts by state including claims left for a handler, and a line per claim. A claim in full (`/claims/:claimId`), with its policy, earlier claims, the decision and payment, the agent's steps as it works, the sections it read, failed attempts, and a sign-off form for a held payout. The instructions (`/instructions`), read only, for working the queue and for working a claim. The queue and a claim page refresh every two seconds. Styled to `BRAND.md` in light and dark mode.
- `e2e/`: tests of the three pages, the agent's steps appearing on a claim page, a handler signing off a held payout, the to-do list updating, the sections read, and a claim left for a handler. Playwright runs its own backend on port 8001 with `e2e/undercover.db`, and its own dashboard on port 5174, so it can run next to `npm run dev`.

## Last live run

On December 6, 2026, `uv run -m agent --limit 5` on `deepseek/deepseek-v4.1-flash`, after reseeding, worked five claims in about 2 minutes: CLM-1001, CLM-1004 and CLM-1005 approved and paid ($420.00, $186.00 and $243.00), and CLM-1013 and CLM-1016 declined. The other 20 claims stayed waiting. The to-do list ended with every item done, each claim listed the sections it read, and the summary matched the backend. No claim failed in this run, so the failure handling has been tested only with a stub model. The decisions have not been scored against the handlers' decisions.
