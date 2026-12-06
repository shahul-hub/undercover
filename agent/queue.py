"""The queue agent: plans a run and hands each claim to a fresh claim agent."""

import uuid
from dataclasses import dataclass, field
from typing import Literal

from langchain.agents import create_agent
from langchain.agents.middleware import ModelRetryMiddleware, ToolRetryMiddleware
from langchain_core.language_models import BaseChatModel
from langchain_core.tools import BaseTool, tool
from langgraph.checkpoint.memory import InMemorySaver
from pydantic import BaseModel

from agent import claim
from agent.main import call_backend, model
from agent.tools import list_claims

STEP_LIMIT = 500


class Todo(BaseModel):
    text: str
    state: Literal["to_do", "in_progress", "done", "left_for_handler"]


@dataclass
class QueueRun:
    """One run of the queue agent: its cap and the claims it has worked."""

    run_id: str
    cap: int
    llm: BaseChatModel | None
    worked: list[str] = field(default_factory=list)
    finished: bool = False


def result_line(claim_id: str) -> str:
    """Say in one line how a claim ended up."""
    found = call_backend("GET", f"/api/claims/{claim_id}")
    decision = found["decision"]
    if decision is None:
        return f"{claim_id} is {found['status']}"
    line = f"{claim_id} {decision['decision']} ${decision['payout']:,.2f}"
    if found["status"] == "waiting_for_sign_off":
        return f"{line} (payment waits for a handler's sign-off)"
    if decision["decision"] != "approve":
        return line
    return f"{line}, paid" if found["payment"] else f"{line} (not paid)"


def put_right(claim_id: str, reason: str) -> str:
    """Put a claim the agent failed on back in the queue, and say what happened."""
    found = call_backend("GET", f"/api/claims/{claim_id}")
    if found["decision"] is not None:
        return f"{result_line(claim_id)}: failed after the decision. {reason}"
    if found["status"] != "in_progress":
        return f"{claim_id} could not be worked: {reason}"
    failed = call_backend("POST", f"/api/claims/{claim_id}/fail", {"reason": reason})
    outcome = "back in the queue"
    if failed["status"] != "waiting":
        outcome = "left for a handler"
    return f"{claim_id} failed ({outcome}): {reason}"


def work(state: QueueRun, claim_id: str) -> str:
    """Work one claim with a fresh claim agent and return its result in one line."""
    if claim_id not in state.worked:
        if state.cap and len(state.worked) >= state.cap:
            return f"Refused: this run is capped at {state.cap} claims, all worked."
        state.worked.append(claim_id)
    try:
        claim.run(claim_id, str(uuid.uuid4()), state.llm)
    except Exception as error:  # one failed claim must not stop the run
        return put_right(claim_id, str(error) or type(error).__name__)
    if call_backend("GET", f"/api/claims/{claim_id}")["decision"] is None:
        return put_right(claim_id, "The agent finished without recording a decision.")
    return result_line(claim_id)


def missed(state: QueueRun) -> list[str]:
    """List the waiting claims this run still has to work."""
    room = not state.cap or len(state.worked) < state.cap
    return [
        c["claim_id"]
        for c in call_backend("GET", "/api/claims")
        if c["status"] == "waiting" and (room or c["claim_id"] in state.worked)
    ]


def queue_tools(state: QueueRun) -> list[BaseTool]:
    """Build the queue agent's tools for one run."""

    @tool
    def write_todos(items: list[Todo]) -> str:
        """Replace the run's whole to-do list, one item for each claim, in order."""
        body = {"items": [item.model_dump() for item in items]}
        call_backend("PUT", f"/api/runs/{state.run_id}/todos", body)
        return "To-do list saved."

    @tool
    def work_claim(claim_id: str) -> str:
        """Hand one claim to a fresh helper, which works it and reports in one line."""
        line = work(state, claim_id)
        print(line, flush=True)
        return line

    @tool
    def finish_run(summary: str) -> str:
        """Finish the run with a short summary, unless a waiting claim was missed."""
        left = missed(state)
        if left:
            return f"Not finished: {', '.join(left)} still waiting. Work them first."
        call_backend("POST", f"/api/runs/{state.run_id}/finish", {"summary": summary})
        state.finished = True
        return "Run finished."

    return [write_todos, work_claim, finish_run]


def work_queue(limit: int = 0, llm: BaseChatModel | None = None) -> None:
    """Start the queue agent on the waiting claims, with a cap or 0 for none."""
    started = call_backend("POST", "/api/runs", {"cap": limit})
    state = QueueRun(started["run_id"], limit, llm)
    instructions = call_backend("GET", "/api/instructions")["queue"]
    agent = create_agent(
        llm or model(),
        tools=[list_claims, *queue_tools(state)],
        system_prompt=instructions,
        checkpointer=InMemorySaver(),
        middleware=[
            ModelRetryMiddleware(
                max_retries=claim.RETRIES,
                initial_delay=claim.RETRY_DELAY,
                on_failure="error",
            ),
            ToolRetryMiddleware(
                max_retries=claim.RETRIES, initial_delay=claim.RETRY_DELAY
            ),
        ],
    )
    cap = f"Work at most {limit} claims." if limit else "There is no cap."
    try:
        result = agent.invoke(
            {"messages": [{"role": "user", "content": f"Work the queue. {cap}"}]},
            config={
                "configurable": {"thread_id": state.run_id},
                "recursion_limit": STEP_LIMIT,
            },
        )
    except Exception as error:
        call_backend(
            "POST",
            f"/api/runs/{state.run_id}/finish",
            {"summary": f"The run stopped early: {error}"},
        )
        raise
    if not state.finished:
        call_backend(
            "POST",
            f"/api/runs/{state.run_id}/finish",
            {"summary": result["messages"][-1].text or "The agent gave no summary."},
        )
    print(call_backend("GET", "/api/runs/latest")["summary"])
