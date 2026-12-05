"""Turns database rows into API shapes."""

import json
import sqlite3
from typing import Any

from fastapi import HTTPException

from backend import db
from backend.models import Claim, Decision, Payment, SignOff


def cents(dollars: float) -> int:
    """Convert dollars to whole cents."""
    return round(dollars * 100)


def dollars(amount: int | None) -> float | None:
    """Convert whole cents to dollars."""
    return None if amount is None else amount / 100


def claim_row(conn: sqlite3.Connection, claim_id: str) -> sqlite3.Row:
    """Return a claim's row, or raise 404."""
    row = conn.execute(
        "SELECT * FROM claims WHERE claim_id = ?", (claim_id,)
    ).fetchone()
    if row is None:
        raise HTTPException(404, f"There is no claim {claim_id}")
    return row


def claim_data(row: sqlite3.Row) -> dict[str, Any]:
    """Return a claim as the customer filed it, without the source's status."""
    data = json.loads(row["data"])
    del data["status"]
    return data


def _decision(row: sqlite3.Row) -> Decision | None:
    if row["decision"] is None:
        return None
    return Decision(
        decision=row["decision"],
        payout=row["payout_cents"] / 100,
        section=row["section"],
        reason=row["reason"],
        decided_at=row["decided_at"],
    )


def _sign_off(conn: sqlite3.Connection, row: sqlite3.Row) -> SignOff | None:
    if row["signed_off_by"] is None:
        return None
    names = {h["handler_id"]: h["name"] for h in db.reference(conn, "handlers")}
    return SignOff(
        handler_id=row["signed_off_by"],
        handler_name=names[row["signed_off_by"]],
        signed_off_at=row["signed_off_at"],
    )


def claim(conn: sqlite3.Connection, claim_id: str) -> Claim:
    """Return a claim in full, with where it stands."""
    row = claim_row(conn, claim_id)
    payment = None
    if row["paid_cents"] is not None:
        payment = Payment(amount=row["paid_cents"] / 100, paid_at=row["paid_at"])
    return Claim(
        **claim_data(row),
        status=row["status"],
        decision=_decision(row),
        payment=payment,
        sign_off=_sign_off(conn, row),
    )
