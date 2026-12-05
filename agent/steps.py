"""Records what the agent does on a claim, step by step."""

import json

import httpx
from langchain_core.messages import AIMessage, BaseMessage, ToolMessage

from agent.client import post


def add_step(
    client: httpx.Client, claim_id: str, thread_id: str, step: tuple[str, str, str]
) -> None:
    """Post one step, given as its kind, title and detail."""
    kind, title, detail = step
    body = {"thread_id": thread_id, "kind": kind, "title": title, "detail": detail}
    post(client, f"/api/claims/{claim_id}/steps", body)


def steps_in(message: BaseMessage) -> list[tuple[str, str, str]]:
    """Return the steps a message from the model or a tool stands for."""
    if isinstance(message, ToolMessage):
        return [("tool_result", message.name or "tool", message.text)]
    steps = []
    if message.text:
        steps.append(("message", "Agent", message.text))
    if isinstance(message, AIMessage):
        steps += [
            ("tool_call", call["name"], json.dumps(call["args"], indent=2))
            for call in message.tool_calls
        ]
    return steps
