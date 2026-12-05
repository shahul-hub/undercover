"""Reading claims, with their policies and history."""

import json
import sqlite3
from typing import Annotated

from fastapi import APIRouter, Depends

from backend import db, records
from backend.models import Claim, ClaimSummary, History, Policy, QueueClaim

router = APIRouter(prefix="/api/claims")
Db = Annotated[sqlite3.Connection, Depends(db.get_db)]


@router.get("", operation_id="list_claims")
def list_claims(conn: Db) -> list[ClaimSummary]:
    """List the claims queue in order."""
    rows = conn.execute("SELECT * FROM claims ORDER BY claim_id").fetchall()
    return [
        ClaimSummary.model_validate(
            records.claim_data(row)
            | {
                "status": row["status"],
                "decision": row["decision"],
                "payout": records.dollars(row["payout_cents"]),
                "paid": row["paid_cents"] is not None,
            }
        )
        for row in rows
    ]


@router.get("/{claim_id}", operation_id="get_claim")
def get_claim(claim_id: str, conn: Db) -> Claim:
    """Get one claim in full, with its state, decision and payment."""
    return records.claim(conn, claim_id)


@router.get("/{claim_id}/policy", operation_id="get_claim_policy")
def get_claim_policy(claim_id: str, conn: Db) -> Policy:
    """Get the policy behind a claim, with its plan limits and add-ons."""
    policy_id = records.claim_data(records.claim_row(conn, claim_id))["policy_id"]
    row = conn.execute(
        "SELECT data FROM policies WHERE policy_id = ?", (policy_id,)
    ).fetchone()
    policy = json.loads(row["data"])
    plans = db.reference(conn, "plans")
    plan = next(p for p in plans["plans"] if p["plan"] == policy["plan"])
    add_ons = [
        {"electronics_per_item_limit": None} | a
        for a in plans["add_ons"]
        if a["add_on"] in policy["add_ons"]
    ]
    return Policy.model_validate(
        policy
        | {
            "plan": plan,
            "add_ons": add_ons,
            "deductible_applies_to": plans["deductible_applies_to"],
        }
    )


@router.get("/{claim_id}/history", operation_id="get_claim_history")
def get_claim_history(claim_id: str, conn: Db) -> History:
    """Get the customer's earlier claims and their other claims in the queue."""
    customer_id = records.claim_data(records.claim_row(conn, claim_id))["customer_id"]
    customer = conn.execute(
        "SELECT data FROM customers WHERE customer_id = ?", (customer_id,)
    ).fetchone()
    rows = conn.execute(
        "SELECT * FROM claims WHERE claim_id != ? ORDER BY claim_id", (claim_id,)
    ).fetchall()
    others = [
        QueueClaim.model_validate(
            data
            | {
                "status": row["status"],
                "decision": row["decision"],
                "payout": records.dollars(row["payout_cents"]),
            }
        )
        for row in rows
        if (data := records.claim_data(row))["customer_id"] == customer_id
    ]
    return History(
        earlier_claims=json.loads(customer["data"])["previous_claims"],
        queue_claims=others,
    )
