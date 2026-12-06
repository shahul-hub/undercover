# Tech stack

- `backend/`: FastAPI and SQLite. It also stores the policy wording and the claims manual by section, and the runs of the queue agent with their to-do lists. Every API operation has an `operation_id`, a one-line docstring and no optional inputs. Paying a claim is a separate operation that takes the amount.
- `agent/`: LangChain's `create_agent` on OpenRouter, built on LangChain's own middleware with no other agent framework. A queue agent plans a run as a to-do list and hands each claim to a claim agent, a fresh subagent that works that one claim. The claim agent looks up sections of the policy wording and the claims manual. Both reach claims, documents and instructions only through the backend's API. The command line starts the queue agent, with a cap on claims if given, or one claim agent on a named claim. The default model is `deepseek/deepseek-v4.1-flash` with low reasoning effort, or the model in the environment variable `MODEL_NAME` if set, such as `openrouter/free`.
- `dashboard/`: React, Vite and TypeScript.
- `e2e/`: Playwright tests.
- `data/`: the business data the backend starts from. The agent never sees `data/evals/`, which holds the answer key.

Python 3.12 with uv, all in the root `pyproject.toml`. Node 26. The OpenRouter key is `OPENROUTER_API_KEY` in `.env`.
