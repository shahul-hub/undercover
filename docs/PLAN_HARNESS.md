# Plan: the agent's harness

This plan builds `HARNESS.md` on top of the finished pilot (`PLAN.md`), in six phases. Each phase leaves `npm run check` green and is committed before the next one starts.

When it's done, one run of the UnderCover Agent works the queue on its own. It plans its work as a to-do list that the backend stores and the queue page shows. It hands each claim to a fresh subagent, which looks up the sections of the policy wording and the claims manual it needs. Failures are put right without a person stepping in.

## Design

### What changes, and what doesn't

- Our own agent, our own tools. The harness is built from `create_agent` and the middleware that ships inside `langchain` (already a dependency). `deepagents` is in `pyproject.toml` for the labs, and we do not use it.
- The backend still enforces every rule: the $1,000 sign-off, one decision and one payment per claim. The agent can't weaken them, and the new failure handling relies on them.
- Anything the run must guarantee is enforced in code, not in the instructions: the cap, the retry limit and the check for missed claims.

### How a run works

```
uv run -m agent [--limit N]     the queue agent (new)
   |  list_claims, write_todos, work_claim, finish_run
   |
   +-- work_claim(CLM-1001) --> a fresh claim agent, clean context
          get_claim, get_policy, get_claim_history,
          list_sections, read_section, record_decision, pay_claim
          returns one line: "CLM-1001 approve $420.00" or "CLM-1001 failed: ..."
```

- **Queue agent.** Its tools are `list_claims` (the queue, a line per claim), `write_todos`, `work_claim` and `finish_run`. It reads the queue, writes the to-do list, chooses the order, calls `work_claim` for each claim, updates the list after each one, then calls `finish_run` with a short summary for the handlers.
- **Subagent.** `work_claim(claim_id)` is a tool of the queue agent. It runs the existing claim agent from a clean start with a new thread id, records every step on the claim as the pilot does, and returns one line. The queue agent never sees the claim's steps, so its context stays small however long the run is.
- **Cap.** `--limit N` is stored on the run. `work_claim` counts the distinct claims worked in this run and refuses a new claim once it is at N, with a message the agent can read. A retry of a claim already worked does not count. Without `--limit` there is no cap.
- **One named claim.** `uv run -m agent CLM-1001` still runs the claim agent directly, with no queue agent and no run record, as in the pilot.

### Claim states

The four pilot states stay, and one is added.

| State | Meaning | Label on screen |
| --- | --- | --- |
| `needs_handler` | The agent failed on it twice. A handler must take it | Left for a handler |

A claim has an `attempts` count that goes up each time a run fails on it.

### Problems put right automatically

- A new operation, `fail_claim`, takes a claim that is `in_progress` and records why it failed. It adds 1 to `attempts`. With 1 attempt the claim goes back to `waiting`. With 2 it becomes `needs_handler`. On any other state it returns 409, so a claim that already has a decision is never put back in the queue, decided again or paid again.
- `work_claim` calls `fail_claim` when the claim agent raises an error (a timeout, the provider refusing, a backend error) or ends without recording a decision. It then returns the "failed" line to the queue agent, which carries on with the next claim. One bad claim never stops the run or stays in progress.
- Retries cover two levels. Inside a claim, `ModelRetryMiddleware` and `ToolRetryMiddleware` from LangChain retry a flaky model call or tool call twice, with a short backoff. If the claim still fails, `fail_claim` puts it back in the queue for a second attempt later in the run.
- The claim agent runs with a step limit, so a model that loops ends as a failure and does not run forever.
- `finish_run` is the check for missed claims. It refuses with a list of the claims still `waiting` if the run has worked fewer than its cap, and otherwise accepts. A requeued claim is `waiting`, so the same check sends the agent back to try it again. If the model stops without calling `finish_run`, the harness finishes the run itself using the model's last message as the summary.
- A claim that fails after its decision was recorded, such as a failed payment, keeps its decision. The summary names it. See "Decisions for you" below.

### The to-do list

- Stored in the backend, so the dashboard can show it. The queue agent's `write_todos` replaces the whole list each time. Each item has a text and a state: `to_do`, `in_progress`, `done` or `left_for_handler`.
- LangChain's `TodoListMiddleware` keeps the list only in the agent's own state, so we write a small tool of our own that sends it to the backend.

### Runs

A run is one start of the queue agent. The backend keeps a table of runs with its id, cap, state (`running` or `finished`), start and end times, to-do list and summary.

### API

New operations. Every one has an `operation_id`, a one-line docstring and no optional inputs.

| Operation | Route | What it does |
| --- | --- | --- |
| `list_sections` | `GET /api/sections` | The contents of the policy wording and the claims manual: document, section number and title |
| `read_section` | `POST /api/claims/{claim_id}/reads` | Body `{document, section}`. Returns the section's text and records that this claim's agent read it |
| `start_run` | `POST /api/runs` | Body `{cap}`, with `cap` 0 for no cap. Starts a run |
| `update_todos` | `PUT /api/runs/{run_id}/todos` | Body `{items}`. Replaces the run's to-do list |
| `finish_run` | `POST /api/runs/{run_id}/finish` | Body `{summary}`. Ends the run |
| `get_latest_run` | `GET /api/runs/latest` | The most recent run, or 404 when there is none |
| `fail_claim` | `POST /api/claims/{claim_id}/fail` | Body `{reason}`. Puts a failed in-progress claim back in the queue, or leaves it for a handler on the second failure |

Changes to existing operations:

- `get_claim` also returns `attempts` and `sections_read`, a list of `{document, section, title}`.
- `get_instructions` returns the two sets of instructions, `queue` and `claim`, in place of one text. It no longer appends the policy wording, because the agent now looks sections up.
- `record_step` accepts a new step kind, `problem`, which the agent uses to record a failure on the claim.

### Documents in the database

The policy wording and the manual are stored by section, one row each, split on the `## ` headings in `data/policy_wording.md` and `data/claims_manual.md`. Seeding reads both files, and still never reads `data/evals/`.

### The claim agent

- Tools: `get_claim`, `get_policy`, `get_claim_history`, `list_sections`, `read_section`, `record_decision` and `pay_claim`. Each is named after the backend operation it calls.
- It is given instructions only, with no documents. It reads the claim, reads the contents with `list_sections`, then reads the sections it needs with `read_section`, from the wording and the manual. This is how a handler works: find the section, read it, apply it.
- Instructions are written from the policy wording and the claims manual only.

### The model

Default `deepseek/deepseek-v4.1-flash` with low reasoning effort. `MODEL_NAME` still overrides it, and then no reasoning effort is sent, as in the pilot.

### Layout

`agent/main.py` is 120 lines and would grow past a reasonable size, so the agent is split by job:

- `agent/main.py`: the model, the backend calls and the entry points
- `agent/claim.py`: the claim agent (`run`)
- `agent/queue.py`: the queue agent, the run's cap and the tools `work_claim`, `write_todos` and `finish_run`
- `agent/tools.py`: the claim agent's backend tools

### Stub model tests

Tests never call a model. They reuse the pilot's `StubModel` from `agent/tests/test_agent.py`. One stub shared by the queue agent and its subagents works, because they run one after the other and the stub's replies are in that order. The retry middleware gets a zero delay in tests.

### The dashboard

- **Queue page.** A panel above the table for the latest run: the cap, whether it is running or finished, the to-do list with a chip for each item's state, and the summary once it finishes. A fifth tile counts claims left for a handler.
- **Claim page.** A panel "What the agent read" listing the sections of the wording and the manual, with their titles. A failed attempt shows as a step, and the attempt count is shown.
- **Instructions page.** Two parts: running the queue, and working a claim.
- Colors from `BRAND.md`. To-do items: To do in Cerulean, In progress in Marigold, Done in Sea Green, Left for a handler in Raspberry. The claim state Left for a handler is also Raspberry.
- Both pages refresh every two seconds, as in the pilot.

### How the criteria are checked

API calls run against `npm run dev` on a freshly seeded database (`uv run -m backend.seed`). Pages are checked in the browser with the Playwright MCP server at `http://localhost:5173`. Tests never call a model. Only the criteria marked "Live" use the real model through OpenRouter, always on a freshly seeded database and always capped at five claims.

## Phase 1: The claims manual, looked up by section

Store the policy wording and the claims manual by section. Add `list_sections` and `read_section`, and show what a claim's agent read in `get_claim`. Reseed on a new schema.

- [x] `uv run -m backend.seed` prints the same counts as before, and the `documents` table holds the sections of both files
- [x] `curl -s localhost:8000/api/sections` returns the sections of both documents, each with document, number and title, including the manual's "Repeat claims" and "Meals without receipts" and the wording's "How we work out your payment"
- [x] `read_section` on a started claim for the manual's repeat claims section returns its text, and `get_claim` then lists it under `sections_read`
- [x] Reading the same section twice lists it once
- [x] `read_section` returns 409 on a claim that is not in progress, and 404 for an unknown claim, document or section
- [x] pytest covers the seeding of both documents and each case above
- [x] The OpenAPI test passes with the new operations
- [x] `grep -rn evals backend agent dashboard/src` finds nothing
- [x] `npm run check` passes

## Phase 2: Runs, the to-do list and failed claims

Add the runs table, `start_run`, `update_todos`, `finish_run`, `get_latest_run`, `fail_claim`, the `needs_handler` state and the `attempts` count.

- [x] `start_run` with a cap of 5 returns a run in state `running`, and `get_latest_run` returns it with an empty to-do list
- [x] `update_todos` with three items replaces the list, and a second call with two items leaves exactly those two. An item state of `maybe` returns 422. An unknown run returns 404
- [x] `finish_run` stores the summary and ends the run, and a second call returns 409
- [x] `get_latest_run` returns 404 before any run, and the newest run after two
- [x] `fail_claim` on an in-progress claim returns it as `waiting` with `attempts` 1, and `start_claim` then works on it
- [x] A second `fail_claim` after it is started again returns `needs_handler` with `attempts` 2, and `start_claim` on it returns 409
- [x] `fail_claim` on a waiting claim, a decided claim and a claim waiting for sign-off returns 409 each, and `record_decision` and `pay_claim` on a requeued claim behave as before: a claim is never decided or paid twice
- [x] `record_step` accepts the kind `problem`
- [x] pytest covers every rule above, with its 404, 409 and 422
- [x] The OpenAPI test passes with the new operations
- [x] `npm run check` passes

## Phase 3: The claim agent looks things up

Split the agent into `agent/claim.py` and `agent/tools.py`. Give the claim agent `list_sections` and `read_section`. Write the claim instructions from the wording and the manual. Make DeepSeek V4.1 Flash the default and add the retry middleware and the step limit.

- [x] A pytest test checks that the claim agent's tools are exactly `get_claim`, `get_policy`, `get_claim_history`, `list_sections`, `read_section`, `record_decision` and `pay_claim`, each named after a backend operation
- [x] `curl -s localhost:8000/api/instructions` returns `queue` and `claim`, and neither contains the policy wording or the manual
- [x] A stub model test: the system prompt the model receives is the claim instructions, with no policy wording in it
- [x] Stub model test: the stub reads the contents, reads one section of the wording and one of the manual, and decides. `get_claim` lists both sections under `sections_read`, and the steps include the `read_section` calls and their results
- [x] Stub model tests from the pilot still pass: within the limit, over the limit, decline, referral
- [x] A model error on the first try and a good reply on the second is retried and the claim is decided, with no delay in tests
- [x] A stub that never stops calling tools ends in an error at the step limit and does not hang
- [x] A test checks that the default model is `deepseek/deepseek-v4.1-flash` with low reasoning effort, and that `MODEL_NAME` replaces it with no reasoning effort
- [x] `grep -rn "data/" agent` finds nothing
- [x] Live: after `uv run -m backend.seed`, `uv run -m agent CLM-1001` on the default model decides the claim, and `curl -s localhost:8000/api/claims/CLM-1001` shows a decision, a section named in the decision and at least one entry in `sections_read`
- [x] `npm run check` passes

## Phase 4: The queue agent

Add `agent/queue.py`: the queue agent, its run record, the cap, the to-do list, the subagent, the failure handling and the check for missed claims. Add `--limit` to the command line.

- [x] `uv run -m agent --limit 5` and `uv run -m agent` start the queue agent, and `uv run -m agent CLM-1001` still runs one claim with no run record
- [x] Stub test, the whole queue: with three waiting claims the stub writes a to-do list, works each claim and ends with a summary. All three are worked once, the run is `finished` with that summary, and the to-do list stored is the last one the stub wrote
- [x] Stub test, the cap: with five waiting claims and a cap of 2, only 2 claims are worked, the other 3 stay `waiting`, and a third `work_claim` gets a refusal that mentions the cap
- [x] Stub test, a failed claim does not stop the run: the claim agent raises on the first claim, which goes back to `waiting` with `attempts` 1, the second claim is worked, and the run finishes
- [x] Stub test, a failed claim is tried again: the first claim fails once, is worked again later in the run and is `decided`, with exactly one decision and at most one payment
- [x] Stub test, a claim that fails twice: it ends `needs_handler` with `attempts` 2, is not tried a third time, and the summary run still finishes
- [x] Stub test, a claim that ends without a decision counts as a failure and is put back in the queue
- [x] Stub test, the check for missed claims: with two waiting claims and a cap of 5 the stub calls `finish_run` after working one. It is refused with the other claim's id in the message, and the run is still `running` until that claim is worked
- [x] Stub test, no finish call: the stub replies in plain text without `finish_run`, and the harness finishes the run with that reply as the summary
- [x] Stub test: a failure after the decision, such as a failed payment, leaves the decision, does not requeue the claim and does not decide it again
- [x] Each claim's steps are recorded on that claim, and none appear on another claim
- [x] Stub test: the queue agent's prompt contains the one-line result of each `work_claim` and none of the claim's steps
- [x] `npm run check` passes

## Phase 5: Dashboard: the run, the to-do list and what was read

Add the latest run and its to-do list to the queue page, the left-for-a-handler state, what the agent read on the claim page and the two sets of instructions.

- [x] vitest covers the run panel (running with a to-do list, finished with a summary, and no run yet), the fifth state tile, the claim page's list of sections read, and the two-part instructions page, against a stubbed `fetch`
- [x] e2e, the to-do list: the test starts a run through the API and writes a list of three items. The queue page shows them. After the test marks the first item `done` and the second `in_progress`, the page shows the new states without a reload. After `finish_run` the page shows Finished and the summary
- [x] e2e, what was read: the test starts `CLM-1004`, reads a section of the manual through the API, and the claim page lists it without a reload
- [x] e2e, left for a handler: the test fails `CLM-1005` twice through the API. The queue shows it as Left for a handler and the tile count is 1
- [x] e2e: the instructions page shows both the queue instructions and the claim instructions
- [x] Browser, `/` on a freshly seeded database: the run panel says no run yet, and there are five state tiles
- [x] Browser, with `browser_evaluate`: each to-do chip and the Left for a handler state have the background color from the design
- [x] Browser: screenshots of the queue with a run and of a claim, in light and dark mode, show rounded panels with no outlines and no one-edge borders
- [x] Browser: `browser_console_messages` shows no errors on any page, apart from the 404 for `/api/runs/latest` that the queue polls until a run exists
- [x] `npm run check` passes

## Phase 6: A capped live run, and the documents

Write both sets of instructions in final form, update `SPEC.md`, `TECH_STACK.md` and `STATUS.md`, and run the harness live on the default model, capped at five claims.

- [ ] `docs/SPEC.md`: the manual is no longer under "Not for now", the rules say decisions follow the policy wording and the claims manual, and it describes one run working the queue with a cap, the to-do list and the automatic recovery
- [ ] `docs/TECH_STACK.md`: the default model is `deepseek/deepseek-v4.1-flash` with low reasoning effort, and it describes the queue agent, the claim subagent and the lookup tools
- [ ] `docs/STATUS.md`: describes the product as it now is, with the commands `uv run -m agent`, `uv run -m agent --limit 5` and `uv run -m agent CLM-1001`
- [ ] The instructions were written from the policy wording and the manual only: `grep -rn evals backend agent dashboard/src docs/STATUS.md` finds nothing, and `data/evals/` was never opened
- [ ] Live: after `uv run -m backend.seed` and with `npm run dev` running, `uv run -m agent --limit 5` works exactly five claims and prints a summary
- [ ] Live: `curl -s localhost:8000/api/claims` shows five claims decided or waiting for sign-off, and the other twenty `waiting`
- [ ] Live: `curl -s localhost:8000/api/runs/latest` shows a finished run, a to-do list with every item done or left for a handler, and the summary
- [ ] Live: every decision has a section and a reason of two or three sentences, and each claim lists the sections it read
- [ ] Live: every approval over $1,000 is `waiting_for_sign_off` with no payment, and every other approval is paid exactly its payout
- [ ] Live, in the browser, during the run: snapshots of `/` show the to-do list filling in and being ticked off, and a claim page shows its steps and the sections read
- [ ] `npm run check` passes, and the results are reported

## Decisions for you

1. **A payment that fails after the decision.** The decision is recorded, so the claim can't be requeued without deciding it again. The plan leaves it as it is and names it in the run's summary, and a handler pays it. The alternative is a `pay_claim` retry for approvals within the limit. It costs more code, and the retry middleware already covers a flaky payment call, so I'd start without it.
2. **The default model's behavior is unproven.** DeepSeek V4.1 Flash has not been run on this code. If the live run shows it ignoring the manual or misusing the lookup tools, the instructions are where to fix it.
3. **Reseeding.** The new tables mean the existing `undercover.db` must be rebuilt with `uv run -m backend.seed`. The old copies in the repo folder, `undercover-before-reset.db` and `undercover-before-signoff.db`, are not touched.

## Not in this plan

- Scoring the agent against the handlers' decisions in `data/evals/`. That is its own step.
- Starting the agent from the dashboard. The queue is still worked from the command line.
- Sign-in, real payments and messages to customers, as `SPEC.md` says.
- Running several claims at once. The queue agent works one claim at a time.
