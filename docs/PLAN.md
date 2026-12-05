# Plan: the claims pilot

Builds `docs/SPEC.md` on the current skeleton, to `docs/TECH_STACK.md`, `docs/CODE_STANDARDS.md` and `docs/BRAND.md`. Baseline on 2026-12-05: `npm run check` passes.

## How it fits together

```
dashboard (5173) --/api--> backend (8000) --> SQLite
                              ^
agent (command line) ---------+----> OpenRouter
```

The backend owns the claims and enforces the rules. The agent and the dashboard reach them only through its API.

## Key decisions

| Decision | Why |
|---|---|
| The sign-off limit is enforced in the backend's payment operation | A prompt cannot guarantee it. Whatever the agent does, an unsigned payout over $1,000 is refused |
| The backend loads only the files it names from `data/` | `data/evals/` and `data/security/` can never reach the database, so the agent cannot see them |
| The claims manual and `knowledge.json` are not loaded | The manual is out of scope. The spec does not list `knowledge.json` among the records |
| SQLite through the standard library, money stored as whole cents | A few tables need no ORM, and cents avoid rounding errors. The API speaks dollars |
| Each of the agent's tools is bound to the claim it is working | It cannot read, decide or pay a different claim |
| The agent gets claim history, not the customer record | It needs no contact details, date of birth or address |
| The policy wording goes into the system prompt | It is short, and every decision needs it |
| The dashboard's queue and claim pages poll every 2 seconds | Simpler than streaming, and enough to follow each step |
| The database is built from `data/` when it is empty | `uv run -m backend.reset` starts the queue over |

## Claim states

| State | Meaning | Moves to |
|---|---|---|
| `waiting` | In the queue | `in_progress` when the agent starts |
| `in_progress` | The agent is working it | `decided`, `awaiting_signoff`, or back to `waiting` if the run ends with no decision |
| `awaiting_signoff` | Approved over $1,000, not paid | `decided` when a handler signs off |
| `decided` | Approved, declined or referred | final |

Payment is recorded apart from the state, so an approved claim shows as paid or not paid.

## API

| Operation | Route | Notes |
|---|---|---|
| `health` | GET `/api/health` | exists |
| `list_claims` | GET `/api/claims` | queue order is claim id |
| `get_claim` | GET `/api/claims/{claim_id}` | claim, state, decision, payment, sign-off |
| `get_claim_policy` | GET `/api/claims/{claim_id}/policy` | policy with its plan limits and add-ons |
| `get_claim_history` | GET `/api/claims/{claim_id}/history` | earlier claims, and the customer's other claims in the queue |
| `get_policy_wording` | GET `/api/policy-wording` | |
| `get_instructions` | GET `/api/agent/instructions` | from `backend/instructions.md` |
| `list_handlers` | GET `/api/handlers` | |
| `start_claim` | POST `/api/claims/{claim_id}/start` | `thread_id`; 409 unless waiting |
| `add_step` | POST `/api/claims/{claim_id}/steps` | `thread_id`, `kind`, `title`, `detail` |
| `list_steps` | GET `/api/claims/{claim_id}/steps` | steps of the latest run |
| `release_claim` | POST `/api/claims/{claim_id}/release` | `thread_id`; back to waiting |
| `record_decision` | POST `/api/claims/{claim_id}/decision` | `thread_id`, `decision`, `payout`, `section`, `reason` |
| `pay_claim` | POST `/api/claims/{claim_id}/payment` | `amount` |
| `sign_off_claim` | POST `/api/claims/{claim_id}/sign-off` | `handler_id`; records the sign-off and releases the payment |

All inputs are required. A decline or referral has a payout of 0.

- `record_decision` is refused unless the claim is in progress on that thread. An approval needs a payout above 0 and no more than the amount claimed
- `pay_claim` is refused unless the claim is approved and unpaid, the amount equals the payout, and any payout over $1,000 has a sign-off
- `sign_off_claim` is refused unless the claim is awaiting sign-off and the handler may approve over the limit

## Phases

### Phase 1: claims data and read API

Backend: `db.py` (schema and seeding), `models.py`, routers for claims and reference data, a thin `main.py`, `reset.py`, `instructions.md`. The database path comes from `UNDERCOVER_DB`, defaulting to `backend/undercover.db`, so tests use their own.

- [x] `uv run pytest -q backend` passes, with coverage of at least 80%
- [x] `curl localhost:8000/api/claims` returns 25 claims, CLM-1001 to CLM-1025, all `waiting`
- [x] `curl localhost:8000/api/claims/CLM-1001/policy` returns POL-2001 on Premium with a delay maximum of 800
- [x] `curl localhost:8000/api/claims/CLM-1006/history` includes CLM-1005
- [x] `curl -i localhost:8000/api/claims/CLM-9999` returns 404
- [x] A test shows the seeded database holds no CLM-1901 and no text from the answer key's folder is read
- [x] A test shows every operation has an `operation_id` and a one-line docstring, and no optional inputs
- [x] `uv run -m backend.reset` restores the queue

### Phase 2: working a claim, payment and sign-off

Backend: the state changes, steps, decisions, payment and sign-off, with the rules above.

- [x] Tests cover every state change and every refusal listed under API
- [x] A $1,000.00 payout can be paid without sign-off; $1,000.01 returns 409
- [x] An over-limit claim pays only after `sign_off_claim`, and records the handler and the time
- [x] A second payment of the same claim returns 409
- [x] The same sequence, run with `curl` against the running backend, gives those responses. Then reset

### Phase 3: the agent

Agent: `client.py` (API calls), `tools.py`, `main.py` (`run(claim_id, thread_id)`), `__main__.py` (command line). The skeleton's `check_backend` goes.

- Tools: `read_claim`, `read_policy`, `read_claim_history`, `record_decision`, `pay_claim`
- The system prompt is the instructions plus the wording, both fetched from the API
- The instructions cover the order of work, when to approve, decline or refer, the payout order in section 10 of the wording, a reason of two or three sentences with its section, and paying after every approval
- A refused call comes back to the model as the tool's result, so it can correct itself
- Each model reply, tool call and result is posted as a step while the run goes
- A run that ends with no decision, by error or interruption, releases the claim
- `uv run -m agent` works every waiting claim in queue order and carries on past a claim that fails. `uv run -m agent CLM-1001` works one

Criteria:

- [x] `uv run pytest -q agent` passes with a stub model and no network
- [x] Tests cover: approve and pay under the limit; approve over the limit, where payment is refused and the claim awaits sign-off; decline; refer; a model that records nothing, which leaves the claim waiting; a failed claim not stopping the queue
- [x] A test shows the steps of a run are stored in order
- [x] With the real model, `uv run -m agent CLM-1001` records a decision with a section and reason, visible at `/api/claims/CLM-1001` (checked with `MODEL_NAME=openrouter/free`: the OpenRouter account has no credit for the default model)

### Phase 4: dashboard screens

Three pages with hash routes (adds `react-router`):

- **Queue**: claim, type, summary, amount claimed, state, decision and payout, with a count for each state
- **Claim**: story, items, documents, policy, history, the agent's decision, section and reason, and payment
- **Instructions**: the agent's instructions, read only

Styling is plain CSS with variables from `docs/BRAND.md`: the three fonts, light and dark following the system setting, rounded panels without outlines. Money shows as $1,250.00.

- [x] `npm run check:ts` passes, with no `any`
- [x] In the browser (Playwright MCP): the queue lists 25 claims; opening CLM-1002 shows its story, 6 items and documents; the instructions page shows them with no way to edit
- [x] Screenshots in light and dark match the brand, with readable text, and no console errors

### Phase 5: live steps, sign-off and end-to-end tests

- The claim page and the queue refresh every 2 seconds, and the claim page lists the agent's steps as they arrive
- A claim awaiting sign-off shows the payout, a handler picker and a "Sign off and pay" button
- Playwright runs its own backend and dashboard on ports 8100 and 5174 with a fresh database, so tests never touch the working queue. Its tests drive claims through the API in place of a model

Criteria:

- [x] vitest covers the steps list and the sign-off panel, including a refused sign-off
- [x] End-to-end test: a claim goes from waiting to in progress, its steps appear, and it is decided without reloading the page
- [x] End-to-end test: a $1,150 approval shows as awaiting sign-off, the handler signs off, and it shows as paid with the handler's name
- [x] `npm run e2e` passes and leaves `backend/undercover.db` unchanged
- [x] In the browser (Playwright MCP), with the real agent running one claim, its steps appear as it works (checked with `openrouter/free`)

### Phase 6: the full queue and handover

Reset, run `uv run -m agent` over all 25 claims with the real model (a few cents of API spend), and fix any fault in the product. Update `docs/STATUS.md` with what is built and every command, and keep the README short.

- [ ] All 25 claims end `decided` or `awaiting_signoff` (open: 10 done on `openrouter/free` before its daily limit)
- [ ] Every decision has a section and a reason of two or three sentences (open: 5 of 10 reasons ran long; instructions tightened, not yet rerun)
- [x] No payment over $1,000 exists without a sign-off
- [ ] In the browser, one claim of each decision type reads correctly, and one sign-off completes (open: approve, decline and sign-off checked; no refer yet)
- [ ] Following `docs/STATUS.md` from a reset database works as written (open: reset checked; the agent cannot run until the model limit lifts)
- [x] `npm run check` passes

## Limits of the pilot

- The agent works from the wording alone, so it will miss claims that turn on the claims manual, such as a customer's third claim in 12 months
- A handler can sign off a payment but cannot reject or change a decision
- No sign-in: the handler on a sign-off is whoever is picked
- The agent starts from the command line, not the dashboard

## Questions for review

1. Is sign-off alone enough, or should a handler also be able to reject an over-limit approval? The spec asks only for sign-off, so the plan stops there.
2. Should phase 6 also score the 25 decisions against `data/evals/decisions.json`? It means a small script that reads the answer key, kept apart from the agent and the backend. The plan leaves it out unless you ask.
