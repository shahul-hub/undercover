"""A stub model and the replies it is scripted with."""

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage


class StubModel(GenericFakeChatModel):
    """A chat model that gives scripted replies in place of a real model."""

    def bind_tools(self, tools, **kwargs):
        return self


def call(name, **args):
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": name}])


def stub(*replies):
    return StubModel(messages=iter([*replies, AIMessage(content="Finished.")]))


def decide(decision, payout):
    return call(
        "record_decision",
        decision=decision,
        payout=payout,
        section="3. Trip Delay",
        reason="The delay is covered. Receipts are attached.",
    )
