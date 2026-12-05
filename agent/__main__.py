"""Work the claims queue: uv run -m agent [CLAIM_ID]"""

import sys
import uuid

from agent.client import backend, get
from agent.main import run


def waiting_claims() -> list[str]:
    """Return the ids of the waiting claims in queue order."""
    with backend() as client:
        claims = get(client, "/api/claims")
    return [c["claim_id"] for c in claims if c["status"] == "waiting"]


def work(claim_id: str) -> None:
    """Run the agent on one claim and print where it ended up."""
    run(claim_id, str(uuid.uuid4()))
    with backend() as client:
        claim = get(client, f"/api/claims/{claim_id}")
    decision = claim["decision"]
    outcome = (
        f"{decision['decision']} ${decision['payout']:,.2f}"
        if decision
        else "no decision"
    )
    print(f"{claim_id}: {outcome} ({claim['status']})", flush=True)


def main(args: list[str]) -> int:
    """Work the claim named, or every waiting claim. Return the exit code."""
    failed = 0
    for claim_id in args or waiting_claims():
        try:
            work(claim_id)
        except Exception as error:  # one claim must not stop the queue
            failed += 1
            print(f"{claim_id}: failed: {error}", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
