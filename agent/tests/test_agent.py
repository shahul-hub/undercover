import itertools
from typing import Any

import pytest
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, BaseMessage, SystemMessage, ToolMessage
from langgraph.errors import GraphRecursionError

from agent import claim, main
from agent.tools import TOOLS


class StubModel(GenericFakeChatModel):
    """A chat model that gives scripted replies and keeps the prompts it was sent.

    A scripted reply that is an exception is raised instead of returned.
    """

    prompts: list[list[BaseMessage]] = []

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self.prompts.append(messages)
        reply = next(self.messages)
        if isinstance(reply, Exception):
            raise reply
        self.messages = itertools.chain([reply], self.messages)
        return super()._generate(messages, stop, run_manager, **kwargs)


call_ids = itertools.count()


def call(name, text="", **args):
    return AIMessage(
        content=text,
        tool_calls=[{"name": name, "args": args, "id": f"call-{next(call_ids)}"}],
    )


def failures(error=None) -> list[Any]:
    """Script a model that fails on every try of one model call."""
    return [error or TimeoutError("The model timed out")] * (claim.RETRIES + 1)


def script(claim_id, policy_id, customer_id, decision, payout, *extra):
    return StubModel(
        messages=iter(
            [
                call("get_claim", claim_id=claim_id),
                call("get_policy", policy_id=policy_id),
                call("get_claim_history", customer_id=customer_id),
                call(
                    "record_decision",
                    claim_id=claim_id,
                    decision=decision,
                    payout=payout,
                    section="Section 3, Trip Delay",
                    reason="The delay was covered.",
                ),
                *extra,
                AIMessage(content=f"Decision: {decision}."),
            ]
        )
    )


def test_tools_are_named_after_backend_operations(client):
    operations = {
        operation["operationId"]
        for path in client.get("/openapi.json").json()["paths"].values()
        for operation in path.values()
    }
    names = [t.name for t in TOOLS]
    assert names == [
        "get_claim",
        "get_policy",
        "get_claim_history",
        "list_sections",
        "read_section",
        "record_decision",
        "pay_claim",
    ]
    assert set(names) <= operations


def test_instructions_hold_no_documents(client):
    instructions = client.get("/api/instructions").json()
    assert instructions["claim"].startswith("# UnderCover Agent: working a claim")
    assert instructions["queue"].startswith("# UnderCover Agent: working the queue")
    for text in instructions.values():
        assert "Meals without receipts\n" not in text
        assert "How we work out your payment\n\n" not in text


def test_run_approves_and_pays_within_the_limit(client):
    stub = script(
        "CLM-1001",
        "POL-2001",
        "CUS-3001",
        "approve",
        420.0,
        call("pay_claim", text="Paying now.", claim_id="CLM-1001", amount=420.0),
    )
    assert claim.run("CLM-1001", "thread-1", stub) == "Decision: approve."

    got = client.get("/api/claims/CLM-1001").json()
    assert got["status"] == "decided"
    assert got["thread_id"] == "thread-1"
    assert got["decision"]["payout"] == 420.0
    assert got["payment"]["amount"] == 420.0

    steps = client.get("/api/claims/CLM-1001/steps").json()
    assert [s["kind"] for s in steps] == [
        *(["tool_call", "tool_result"] * 4),
        "message",
        "tool_call",
        "tool_result",
        "message",
    ]
    assert steps[0]["content"] == 'get_claim(claim_id="CLM-1001")'
    assert steps[1]["content"].startswith('get_claim: {"claim_id":"CLM-1001"')
    assert steps[8]["content"] == "Paying now."
    assert steps[9]["content"] == 'pay_claim(claim_id="CLM-1001", amount=420.0)'
    assert steps[-1]["content"] == "Decision: approve."
    assert {s["thread_id"] for s in steps} == {"thread-1"}


def test_run_uses_the_instructions_from_the_backend(client):
    stub = script("CLM-1003", "POL-2003", "CUS-3003", "refer", 0)
    claim.run("CLM-1003", "thread-1", stub)
    system = stub.prompts[0][0]
    assert isinstance(system, SystemMessage)
    assert system.content == client.get("/api/instructions").json()["claim"]


def test_payment_over_the_limit_is_refused(client):
    stub = script(
        "CLM-1002",
        "POL-2002",
        "CUS-3002",
        "approve",
        1350.0,
        call("pay_claim", claim_id="CLM-1002", amount=1350.0),
    )
    claim.run("CLM-1002", "thread-2", stub)

    refusal = stub.prompts[-1][-1]
    assert isinstance(refusal, ToolMessage)
    assert "needs a handler's sign-off" in refusal.text
    assert refusal.text.startswith("Refused with status 403")

    got = client.get("/api/claims/CLM-1002").json()
    assert got["status"] == "waiting_for_sign_off"
    assert got["payment"] is None


@pytest.mark.parametrize("decision", ["decline", "refer"])
def test_run_declines_and_refers(client, decision):
    claim.run(
        "CLM-1003", "thread-3", script("CLM-1003", "POL-2003", "CUS-3003", decision, 0)
    )
    got = client.get("/api/claims/CLM-1003").json()
    assert got["status"] == "decided"
    assert got["decision"]["decision"] == decision
    assert got["payment"] is None


def test_run_needs_a_waiting_claim():
    claim.run(
        "CLM-1003", "thread-3", script("CLM-1003", "POL-2003", "CUS-3003", "refer", 0)
    )
    with pytest.raises(main.BackendError, match="409: Claim CLM-1003 is not waiting"):
        claim.run("CLM-1003", "thread-4", StubModel(messages=iter([])))


def test_model_name(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.delenv("MODEL_NAME", raising=False)
    default = main.model()
    assert default.model_name == "deepseek/deepseek-v4.1-flash"
    assert default.reasoning_effort == "low"
    monkeypatch.setenv("MODEL_NAME", "openrouter/free")
    override = main.model()
    assert override.model_name == "openrouter/free"
    assert override.reasoning_effort is None


def test_run_looks_up_sections(client):
    stub = StubModel(
        messages=iter(
            [
                call("get_claim", claim_id="CLM-1003"),
                call("list_sections"),
                call(
                    "read_section",
                    claim_id="CLM-1003",
                    document="policy_wording",
                    section=3,
                ),
                call(
                    "read_section",
                    claim_id="CLM-1003",
                    document="claims_manual",
                    section=9,
                ),
                call(
                    "record_decision",
                    claim_id="CLM-1003",
                    decision="refer",
                    payout=0,
                    section="Manual section 9, Repeat claims",
                    reason="A third claim in 12 months.",
                ),
                AIMessage(content="Referred."),
            ]
        )
    )
    claim.run("CLM-1003", "thread-3", stub)

    read = client.get("/api/claims/CLM-1003").json()["sections_read"]
    assert [(s["document"], s["section"]) for s in read] == [
        ("policy_wording", 3),
        ("claims_manual", 9),
    ]
    contents = [
        s["content"]
        for s in client.get("/api/claims/CLM-1003/steps").json()
        if s["kind"] == "tool_result" and s["content"].startswith("read_section")
    ]
    assert len(contents) == 2
    assert "12 months" in contents[1]


class FlakyModel(StubModel):
    """A model that fails once before it gives its scripted replies."""

    failures: int = 1

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        if self.failures:
            self.failures -= 1
            raise TimeoutError("The model timed out")
        return super()._generate(messages, stop, run_manager, **kwargs)


def test_a_model_error_is_retried(client):
    flaky = FlakyModel(
        messages=iter(script("CLM-1003", "POL-2003", "CUS-3003", "refer", 0).messages)
    )
    claim.run("CLM-1003", "thread-3", flaky)
    assert client.get("/api/claims/CLM-1003").json()["status"] == "decided"


def test_a_model_that_keeps_failing_raises(client):
    flaky = FlakyModel(messages=iter([]), failures=10)
    with pytest.raises(TimeoutError):
        claim.run("CLM-1003", "thread-3", flaky)
    assert client.get("/api/claims/CLM-1003").json()["status"] == "in_progress"


def test_a_model_that_never_stops_hits_the_step_limit(monkeypatch):
    monkeypatch.setattr(claim, "STEP_LIMIT", 6)

    def forever():
        while True:
            yield call("list_sections")

    with pytest.raises(GraphRecursionError):
        claim.run("CLM-1003", "thread-3", StubModel(messages=forever()))
