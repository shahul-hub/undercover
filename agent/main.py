"""The UnderCover Agent."""

import os

import httpx
from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.language_models import BaseChatModel
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

from agent.client import backend, get, post
from agent.steps import add_step, steps_in
from agent.tools import claim_tools

load_dotenv(override=True)

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "openai/gpt-6-luna"
RECURSION_LIMIT = 30


def model() -> ChatOpenAI:
    """Return the model named in MODEL_NAME, or GPT-6 Luna by default."""
    name = os.getenv("MODEL_NAME")
    return ChatOpenAI(
        model=name or DEFAULT_MODEL,
        base_url=OPENROUTER_BASE_URL,
        api_key=SecretStr(os.environ["OPENROUTER_API_KEY"]),
        reasoning_effort=None if name else "low",
    )


def system_prompt(client: httpx.Client) -> str:
    """Return the agent's instructions followed by the policy wording."""
    instructions = get(client, "/api/agent/instructions")["text"]
    wording = get(client, "/api/policy-wording")["text"]
    return f"{instructions}\n\n{wording}"


def _work(
    client: httpx.Client, claim_id: str, thread_id: str, llm: BaseChatModel
) -> str:
    agent = create_agent(
        llm,
        tools=claim_tools(client, claim_id, thread_id),
        system_prompt=system_prompt(client),
    )
    reply = ""
    for update in agent.stream(
        {"messages": [{"role": "user", "content": f"Decide claim {claim_id}."}]},
        config={
            "configurable": {"thread_id": thread_id},
            "recursion_limit": RECURSION_LIMIT,
        },
        stream_mode="updates",
    ):
        for node in update.values():
            for message in node["messages"]:
                reply = message.text
                for step in steps_in(message):
                    add_step(client, claim_id, thread_id, step)
    return reply


def _release(client: httpx.Client, claim_id: str, thread_id: str) -> None:
    """Put the claim back in the queue if the run left it without a decision."""
    path = f"/api/claims/{claim_id}"
    if get(client, path)["status"] == "in_progress":
        step = ("error", "No decision", "The claim has gone back to the queue.")
        add_step(client, claim_id, thread_id, step)
        post(client, f"{path}/release", {"thread_id": thread_id})


def run(claim_id: str, thread_id: str, llm: BaseChatModel | None = None) -> str:
    """Run the agent on one claim and return its final reply."""
    llm = llm or model()
    with backend() as client:
        post(client, f"/api/claims/{claim_id}/start", {"thread_id": thread_id})
        try:
            return _work(client, claim_id, thread_id, llm)
        except Exception as error:
            add_step(client, claim_id, thread_id, ("error", "Run failed", str(error)))
            raise
        finally:
            _release(client, claim_id, thread_id)
