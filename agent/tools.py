"""The agent's tools, each bound to the claim it is working."""

import json
from typing import Any, Literal

import httpx
from langchain_core.tools import BaseTool, tool

from agent.client import get

CLAIM_FIELDS = (
    "claim_id",
    "claim_type",
    "submitted_on",
    "incident_date",
    "incident_location",
    "summary",
    "story",
    "items",
    "amount_claimed",
    "documents",
)


def _send(client: httpx.Client, path: str, body: dict[str, Any]) -> str:
    """Send a change, and hand a refusal back to the model to act on."""
    response = client.post(path, json=body)
    if response.is_client_error:
        return f"Refused: {response.json()['detail']}"
    response.raise_for_status()
    claim = response.json()
    return f"Done. The claim is now {claim['status']}."


def claim_tools(client: httpx.Client, claim_id: str, thread_id: str) -> list[BaseTool]:
    """Return the tools for one claim."""
    path = f"/api/claims/{claim_id}"

    @tool
    def read_claim() -> str:
        """Read the claim: the story, the items claimed and the documents."""
        claim = get(client, path)
        return json.dumps({field: claim[field] for field in CLAIM_FIELDS})

    @tool
    def read_policy() -> str:
        """Read the customer's policy, with its plan limits and add-ons."""
        return json.dumps(get(client, f"{path}/policy"))

    @tool
    def read_claim_history() -> str:
        """Read the customer's earlier claims and other claims in the queue."""
        return json.dumps(get(client, f"{path}/history"))

    @tool
    def record_decision(
        decision: Literal["approve", "decline", "refer"],
        payout: float,
        section: str,
        reason: str,
    ) -> str:
        """Record your decision. The payout is 0 unless you approve.

        Args:
            decision: approve, decline or refer
            payout: the amount to pay in US dollars
            section: the section of the policy wording you relied on
            reason: two or three short sentences, never more, explaining the decision
        """
        body = {
            "thread_id": thread_id,
            "decision": decision,
            "payout": payout,
            "section": section,
            "reason": reason,
        }
        return _send(client, f"{path}/decision", body)

    @tool
    def pay_claim(amount: float) -> str:
        """Pay the claim after you have recorded an approval.

        Args:
            amount: the approved payout in US dollars
        """
        return _send(client, f"{path}/payment", {"amount": amount})

    return [read_claim, read_policy, read_claim_history, record_decision, pay_claim]
